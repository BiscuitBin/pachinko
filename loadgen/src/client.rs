//! One blocking client per load-generator thread: its own `ureq` agent, so its own
//! keep-alive connection, sending one request at a time and reading each reply whole.
//!
//! A reply counts only when its status is the one the route answers on success and
//! its body parses and carries the outcome the caller expects; every other reply,
//! and every transport error, is an `Err` naming what came back. Nothing here
//! retries or ignores a reply.

use std::time::Duration;

use serde_json::{Value, json};

/// How long one request may take, connection included, before it is an error.
const REQUEST_BOUND: Duration = Duration::from_secs(30);

/// The publish outcomes a reply may carry for a row that was applied.
const APPLIED: [&str; 4] = ["created", "new_key", "superseded", "stale"];

/// One hexadecimal digit for a 4-bit nibble.
const fn hex_digit(nibble: u8) -> char {
    match nibble {
        0..=9 => (b'0' + nibble) as char,
        _ => (b'A' + nibble - 10) as char,
    }
}

/// `segment` with every byte outside RFC 3986's unreserved set percent-encoded.
fn encode_segment(segment: &str) -> String {
    let mut encoded = String::with_capacity(segment.len());
    for byte in segment.bytes() {
        if byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'.' | b'_' | b'~') {
            encoded.push(char::from(byte));
        } else {
            encoded.push('%');
            encoded.push(hex_digit(byte >> 4));
            encoded.push(hex_digit(byte & 0x0f));
        }
    }
    encoded
}

/// The single publish as the service takes it: `PUT /records/{*name}` with each
/// segment of `pocket_key` and `record_key` percent-encoded individually, and a
/// body of a rank and a payload. Nothing names a publisher.
fn publish_request(pocket_key: &str, record_key: &str, payload: &str) -> (String, Value) {
    let encoded_pocket = pocket_key
        .split('/')
        .map(encode_segment)
        .collect::<Vec<_>>()
        .join("/");
    let path = format!("/records/{encoded_pocket}/{}", encode_segment(record_key));
    (path, json!({"rank": 1, "payload": payload}))
}

/// The ack request as the service takes it: `POST /leases/{lease_id}/ack` with
/// `consumer_id`, `pocket_key` and `record_key`.
fn ack_request(
    lease_id: &str,
    consumer_id: &str,
    pocket_key: &str,
    record_key: &str,
) -> (String, Value) {
    let path = format!("/leases/{lease_id}/ack");
    let body = json!({
        "consumer_id": consumer_id,
        "pocket_key": pocket_key,
        "record_key": record_key,
    });
    (path, body)
}

/// The batch publish as the service takes it: `POST /records`, whose body is the
/// rows, each naming its pocket and its record. Nothing names a publisher.
fn batch_request(rows: &[(String, String)], payload: &str) -> (&'static str, Value) {
    let records: Vec<Value> = rows
        .iter()
        .map(|(pocket_key, record_key)| {
            json!({"pocket_key": pocket_key, "record_key": record_key, "rank": 1, "payload": payload})
        })
        .collect();
    ("/records", json!({"records": records}))
}

/// What a pull handed back.
#[derive(Debug)]
pub(crate) enum Pull {
    /// A batch under `lease_id` from `pocket_key`, the lease lapsing at
    /// `expires_at` (milliseconds since the Unix epoch), with these record keys.
    Batch {
        lease_id: String,
        pocket_key: String,
        expires_at: u64,
        record_keys: Vec<String>,
    },
    /// No pocket was queued.
    NoPocket,
    /// `limit < 1` with no active lease: no pocket was claimed.
    NothingClaimed,
}

/// A client on its own connection to one service.
#[derive(Debug)]
pub(crate) struct Client {
    agent: ureq::Agent,
    base_url: String,
}

impl Client {
    /// A client for the service at `base_url`, such as `http://127.0.0.1:8080`.
    pub(crate) fn new(base_url: &str) -> Self {
        let agent = ureq::Agent::config_builder()
            .http_status_as_error(false)
            .max_redirects(0)
            .timeout_global(Some(REQUEST_BOUND))
            .max_idle_connections(1)
            .max_idle_connections_per_host(1)
            .build()
            .into();
        Self {
            agent,
            base_url: base_url.trim_end_matches('/').to_owned(),
        }
    }

    /// Sends one request and reads the whole reply: its status and its body, parsed
    /// as JSON, or `Null` when empty. A body that does not parse is an error.
    fn send(&self, method: &str, path: &str, body: Option<&Value>) -> Result<(u16, Value), String> {
        let url = format!("{}{path}", self.base_url);
        let sent = match (method, body) {
            ("GET", None) => self.agent.get(&url).call(),
            ("POST", Some(body)) => self
                .agent
                .post(&url)
                .header("content-type", "application/json")
                .send(body.to_string()),
            ("PUT", Some(body)) => self
                .agent
                .put(&url)
                .header("content-type", "application/json")
                .send(body.to_string()),
            _ => return Err(format!("{method} {path}: not a request this client sends")),
        };
        let mut response = sent.map_err(|error| format!("{method} {path}: {error}"))?;
        let status = response.status().as_u16();
        let text = response
            .body_mut()
            .read_to_string()
            .map_err(|error| format!("{method} {path}: reading the reply: {error}"))?;
        if text.is_empty() {
            return Ok((status, Value::Null));
        }
        let value = serde_json::from_str(&text)
            .map_err(|error| format!("{method} {path}: {status} {text:?} is not JSON: {error}"))?;
        Ok((status, value))
    }

    /// Sends one request and returns its body when its status is `expected`.
    fn expect(
        &self,
        method: &str,
        path: &str,
        body: Option<&Value>,
        expected: u16,
    ) -> Result<Value, String> {
        let (status, value) = self.send(method, path, body)?;
        if status == expected {
            Ok(value)
        } else {
            Err(format!("{method} {path}: {status} {value}, not {expected}"))
        }
    }

    /// `PUT /records/{*name}`: 200 carrying an applied outcome.
    pub(crate) fn publish(
        &self,
        pocket_key: &str,
        record_key: &str,
        payload: &str,
    ) -> Result<(), String> {
        let (path, body) = publish_request(pocket_key, record_key, payload);
        let reply = self.expect("PUT", &path, Some(&body), 200)?;
        match reply.get("outcome").and_then(Value::as_str) {
            Some(outcome) if APPLIED.contains(&outcome) => Ok(()),
            _ => Err(format!(
                "PUT {path}: 200 {reply} carries no applied outcome"
            )),
        }
    }

    /// `POST /records` with `rows`, each `(pocket_key, record_key)` at rank 1 with
    /// `payload`: 200 carrying one applied outcome per row, in order.
    /// Returns the rows the reply carried an applied outcome for, which is every
    /// row, or the whole reply is an error.
    pub(crate) fn publish_batch(
        &self,
        rows: &[(String, String)],
        payload: &str,
    ) -> Result<usize, String> {
        let (path, body) = batch_request(rows, payload);
        let reply = self.expect("POST", path, Some(&body), 200)?;
        let outcomes = reply
            .get("outcomes")
            .and_then(Value::as_array)
            .ok_or_else(|| format!("POST {path}: 200 carries no outcomes"))?;
        if outcomes.len() != rows.len() {
            return Err(format!(
                "POST {path}: {} outcomes for {} rows",
                outcomes.len(),
                rows.len()
            ));
        }
        let applied = outcomes
            .iter()
            .filter(|outcome| outcome.as_str().is_some_and(|name| APPLIED.contains(&name)))
            .count();
        if applied == rows.len() {
            Ok(applied)
        } else {
            Err(format!(
                "POST {path}: outcomes {outcomes:?} are not all applied"
            ))
        }
    }

    /// `POST /consumers/{id}/pull` with `limit`: 200 carrying a batch, `no_pocket`,
    /// or `nothing_claimed`.
    pub(crate) fn pull(&self, consumer_id: &str, limit: usize) -> Result<Pull, String> {
        let path = format!("/consumers/{consumer_id}/pull");
        let reply = self.expect("POST", &path, Some(&json!({"limit": limit})), 200)?;
        parse_pull(&path, &reply)
    }

    /// `GET /consumers/{id}/lease`: 200 carrying `expires_at`.
    pub(crate) fn lease_expires_at(&self, consumer_id: &str) -> Result<u64, String> {
        let path = format!("/consumers/{consumer_id}/lease");
        let reply = self.expect("GET", &path, None, 200)?;
        reply
            .get("expires_at")
            .and_then(Value::as_u64)
            .ok_or_else(|| format!("GET {path}: 200 {reply} carries no expires_at"))
    }

    /// `POST /leases/{lease}/ack`: 200 carrying `expires_at`.
    pub(crate) fn ack(
        &self,
        lease_id: &str,
        consumer_id: &str,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<(), String> {
        let (path, body) = ack_request(lease_id, consumer_id, pocket_key, record_key);
        let reply = self.expect("POST", &path, Some(&body), 200)?;
        ack_expires_at(&reply)
            .map(|_| ())
            .ok_or_else(|| format!("POST {path}: 200 {reply} carries no expires_at"))
    }

    /// `POST /leases/{lease}/release`: 200 carrying `queued` or `idle` and `lease_id`.
    pub(crate) fn release(&self, lease_id: &str, consumer_id: &str) -> Result<(), String> {
        let path = format!("/leases/{lease_id}/release");
        let reply = self.expect(
            "POST",
            &path,
            Some(&json!({"consumer_id": consumer_id})),
            200,
        )?;
        if release_matches(&reply, lease_id) {
            Ok(())
        } else {
            Err(format!(
                "POST {path}: 200 {reply} carries no queued/idle pocket and matching lease_id"
            ))
        }
    }
}

/// Parses a 200 pull reply into a [`Pull`] outcome.
fn parse_pull(path: &str, reply: &Value) -> Result<Pull, String> {
    match reply.get("outcome").and_then(Value::as_str) {
        Some("no_pocket") => Ok(Pull::NoPocket),
        Some("nothing_claimed") => Ok(Pull::NothingClaimed),
        Some("batch") => {
            batch(reply).ok_or_else(|| format!("POST {path}: 200 {reply} is not a whole batch"))
        }
        _ => Err(format!(
            "POST {path}: 200 {reply} is not a batch, no_pocket, or nothing_claimed"
        )),
    }
}

/// An ack reply's `expires_at`, or `None` when missing, non-integer, or still carrying `outcome`.
fn ack_expires_at(reply: &Value) -> Option<u64> {
    if reply.get("outcome").is_some() {
        return None;
    }
    reply.get("expires_at")?.as_u64()
}

/// Whether a release reply names `queued` or `idle` and the released `lease_id`.
fn release_matches(reply: &Value, expected_lease_id: &str) -> bool {
    let pocket = reply.get("pocket").and_then(Value::as_str);
    let lease_id = reply.get("lease_id").and_then(Value::as_str);
    matches!(pocket, Some("queued" | "idle")) && lease_id == Some(expected_lease_id)
}

/// A batch reply's parts, or `None` when one is missing or of the wrong type.
fn batch(reply: &Value) -> Option<Pull> {
    let text = |name: &str| reply.get(name).and_then(Value::as_str).map(str::to_owned);
    let record_keys = reply
        .get("records")?
        .as_array()?
        .iter()
        .map(|record| {
            record
                .get("record_key")
                .and_then(Value::as_str)
                .map(str::to_owned)
        })
        .collect::<Option<Vec<_>>>()?;
    Some(Pull::Batch {
        lease_id: text("lease_id")?,
        pocket_key: text("pocket_key")?,
        expires_at: reply.get("expires_at")?.as_u64()?,
        record_keys,
    })
}

/// The standard base64 of `bytes` zero bytes, built without an encoder: every three
/// zero bytes are `AAAA`, and the padding takes the remainder.
pub(crate) fn zero_payload(bytes: usize) -> String {
    let mut text = "AAAA".repeat(bytes / 3);
    match bytes % 3 {
        1 => text.push_str("AA=="),
        2 => text.push_str("AAA="),
        _ => {}
    }
    text
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        Pull, ack_expires_at, ack_request, batch, batch_request, parse_pull, publish_request,
        release_matches, zero_payload,
    };

    #[test]
    fn the_zero_payload_is_padded_base64_of_its_length() {
        assert_eq!(zero_payload(0), "");
        assert_eq!(zero_payload(1), "AA==");
        assert_eq!(zero_payload(2), "AAA=");
        assert_eq!(zero_payload(3), "AAAA");
        assert_eq!(zero_payload(64).len(), 88);
    }

    // The whole request is compared, so a path the service no longer routes, or a
    // field it no longer takes, such as `publisher_id`, fails here: nothing else
    // in this crate's tests sends a request.
    #[test]
    fn a_publish_is_put_to_the_record_with_a_rank_and_a_payload_and_no_publisher() {
        assert_eq!(
            publish_request("p", "k", "AA=="),
            (
                String::from("/records/p/k"),
                json!({"rank": 1, "payload": "AA=="})
            )
        );
    }

    #[test]
    fn publish_request_percent_encodes_each_segment_leaving_pocket_slashes_literal() {
        assert_eq!(
            publish_request("my-bucket/2026/a b+c/ün", "k?x#y%2F 1", "AA=="),
            (
                String::from("/records/my-bucket/2026/a%20b%2Bc/%C3%BCn/k%3Fx%23y%252F%201"),
                json!({"rank": 1, "payload": "AA=="})
            )
        );
    }

    #[test]
    fn an_ack_request_posts_consumer_pocket_and_record_keys() {
        assert_eq!(
            ack_request("00000000-0000-7000-8000-000000000001", "c1", "a/b", "k1"),
            (
                String::from("/leases/00000000-0000-7000-8000-000000000001/ack"),
                json!({"consumer_id": "c1", "pocket_key": "a/b", "record_key": "k1"})
            )
        );
    }

    #[test]
    fn a_batch_is_posted_to_records_with_its_rows_and_no_publisher() {
        let rows = [
            (String::from("p"), String::from("k1")),
            (String::from("q"), String::from("k2")),
        ];
        let records = json!([
            {"pocket_key": "p", "record_key": "k1", "rank": 1, "payload": "AA=="},
            {"pocket_key": "q", "record_key": "k2", "rank": 1, "payload": "AA=="},
        ]);
        assert_eq!(
            batch_request(&rows, "AA=="),
            ("/records", json!({"records": records}))
        );
    }

    #[test]
    fn a_batch_without_every_part_is_not_a_batch() {
        let whole = json!({"outcome": "batch", "lease_id": "l", "pocket_key": "p", "expires_at": 5, "records": [{"record_key": "k"}]});
        assert!(matches!(
            batch(&whole),
            Some(Pull::Batch { expires_at: 5, .. })
        ));
        for missing in ["lease_id", "pocket_key", "expires_at", "records"] {
            let mut part = whole.clone();
            part.as_object_mut().unwrap().remove(missing);
            assert!(batch(&part).is_none(), "{missing}");
        }
        let keyless = json!({"lease_id": "l", "pocket_key": "p", "expires_at": 5, "records": [{}]});
        assert!(batch(&keyless).is_none());
    }

    #[test]
    fn parse_pull_accepts_no_pocket_nothing_claimed_and_batch_and_rejects_other_outcomes() {
        assert!(matches!(
            parse_pull("/consumers/c/pull", &json!({"outcome": "no_pocket"})),
            Ok(Pull::NoPocket)
        ));
        assert!(matches!(
            parse_pull("/consumers/c/pull", &json!({"outcome": "nothing_claimed"})),
            Ok(Pull::NothingClaimed)
        ));
        assert!(matches!(
            parse_pull(
                "/consumers/c/pull",
                &json!({"outcome": "batch", "lease_id": "l", "pocket_key": "p", "expires_at": 5, "records": []})
            ),
            Ok(Pull::Batch { ref lease_id, ref pocket_key, expires_at: 5, .. })
                if lease_id == "l" && pocket_key == "p"
        ));
        assert!(parse_pull("/consumers/c/pull", &json!({"outcome": "batch"})).is_err());
        assert!(parse_pull("/consumers/c/pull", &json!({"outcome": "other"})).is_err());
    }

    #[test]
    fn an_ack_reply_carries_expires_at_alone() {
        assert_eq!(ack_expires_at(&json!({"expires_at": 5})), Some(5));
        assert_eq!(ack_expires_at(&json!({"outcome": "acked"})), None);
        assert_eq!(
            ack_expires_at(&json!({"expires_at": 5, "outcome": "acked"})),
            None
        );
        assert_eq!(
            ack_expires_at(&json!({"expires_at": 5, "outcome": "nacked"})),
            None
        );
        assert_eq!(ack_expires_at(&json!({"expires_at": "5"})), None);
    }

    #[test]
    fn a_release_reply_carries_pocket_fate_and_lease_id() {
        assert!(release_matches(
            &json!({"pocket": "queued", "lease_id": "l1"}),
            "l1"
        ));
        assert!(release_matches(
            &json!({"pocket": "idle", "lease_id": "l1"}),
            "l1"
        ));
        assert!(!release_matches(
            &json!({"pocket": "queued", "lease_id": "other"}),
            "l1"
        ));
        assert!(!release_matches(&json!({"pocket": "queued"}), "l1"));
        assert!(!release_matches(
            &json!({"pocket": "parked", "lease_id": "l1"}),
            "l1"
        ));
    }

    #[test]
    fn parse_pull_accepts_batch_records_carrying_trace_context() {
        let reply = json!({
            "outcome": "batch",
            "lease_id": "00000000-0000-7000-8000-000000000001",
            "pocket_key": "p",
            "expires_at": 42,
            "records": [
                {
                    "record_key": "k1",
                    "rank": 1,
                    "payload": "AA==",
                    "trace_context": {
                        "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
                        "tracestate": "rojo=00f067aa0ba902b7"
                    }
                },
                {
                    "record_key": "k2",
                    "rank": 2,
                    "payload": "AQ==",
                    "trace_context": {
                        "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b8-01"
                    }
                },
                {
                    "record_key": "k3",
                    "rank": 3,
                    "payload": "Ag=="
                }
            ]
        });
        assert!(matches!(
            parse_pull("/consumers/c/pull", &reply),
            Ok(Pull::Batch {
                ref lease_id,
                ref pocket_key,
                expires_at: 42,
                ref record_keys,
            }) if lease_id == "00000000-0000-7000-8000-000000000001"
                && pocket_key == "p"
                && record_keys == &["k1", "k2", "k3"]
        ));
    }
}
