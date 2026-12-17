//! Record names, `PUT /records/{*name}`, whole-batch `InvalidRecordName` precheck,
//! raw-URI rules and `pocket_key` on `ack` and `nack` end to end over HTTP
//! (decision 0030; scenarios S116 and S117).

// Test-only from the root, so clippy treats the helpers here as test code.
#![cfg(test)]

use std::fmt::Write as _;
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::time::Duration;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use pachinko::ServeConfig;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tokio::sync::watch;

const REQUEST_BOUND: Duration = Duration::from_secs(10);
const STOP_BOUND: Duration = Duration::from_secs(10);

fn agent() -> ureq::Agent {
    ureq::Agent::config_builder()
        .http_status_as_error(false)
        .timeout_global(Some(REQUEST_BOUND))
        .build()
        .into()
}

struct Client {
    agent: ureq::Agent,
    address: SocketAddr,
}

impl Client {
    fn new(address: SocketAddr) -> Self {
        Self {
            agent: agent(),
            address,
        }
    }

    fn send(&self, method: &str, path: &str, body: Option<&str>) -> (u16, Value) {
        let url = format!("http://{}{path}", self.address);
        let response = match (method, body) {
            ("GET", None) => self.agent.get(&url).call(),
            ("POST", Some(body)) => self
                .agent
                .post(&url)
                .header("content-type", "application/json")
                .send(body),
            ("PUT", Some(body)) => self
                .agent
                .put(&url)
                .header("content-type", "application/json")
                .send(body),
            other => panic!("unexpected request {other:?}"),
        };
        let mut response = response.unwrap();
        let status = response.status().as_u16();
        let text = response.body_mut().read_to_string().unwrap();
        let value = if text.is_empty() {
            Value::Null
        } else {
            serde_json::from_str(&text).unwrap_or(Value::String(text))
        };
        (status, value)
    }

    fn json(&self, method: &str, path: &str, body: &Value) -> (u16, Value) {
        self.send(method, path, Some(&body.to_string()))
    }

    /// Sends a raw HTTP/1.1 request over `TcpStream` so no HTTP client normalises
    /// `/./`, `/../`, `%2F` or malformed percent escapes before the server sees them.
    fn raw_put(&self, target: &str, content_type: &str, body: &str) -> (u16, Value) {
        let mut stream = TcpStream::connect(self.address).unwrap();
        stream.set_read_timeout(Some(REQUEST_BOUND)).unwrap();
        let request = format!(
            "PUT {target} HTTP/1.1\r\nhost: test\r\ncontent-type: {content_type}\r\n\
            content-length: {}\r\nconnection: close\r\n\r\n{body}",
            body.len()
        );
        stream.write_all(request.as_bytes()).unwrap();
        let mut reply = String::new();
        stream.read_to_string(&mut reply).unwrap();
        let (head, body_text) = reply.split_once("\r\n\r\n").unwrap();
        let status: u16 = head
            .lines()
            .next()
            .unwrap()
            .split_whitespace()
            .nth(1)
            .unwrap()
            .parse()
            .unwrap();
        let value = if body_text.is_empty() {
            Value::Null
        } else {
            serde_json::from_str(body_text).unwrap_or_else(|_| Value::String(body_text.to_owned()))
        };
        (status, value)
    }

    fn put_record(&self, pocket: &str, key: &str, rank: i64, payload: &[u8]) -> (u16, Value) {
        let path = encode_record_path(pocket, key);
        let body = json!({"rank": rank, "payload": STANDARD.encode(payload)});
        self.json("PUT", &path, &body)
    }

    fn pull(&self, consumer: &str, limit: i64) -> (u16, Value) {
        self.json(
            "POST",
            &format!("/consumers/{consumer}/pull"),
            &json!({"limit": limit}),
        )
    }

    fn lease(&self, consumer: &str) -> (u16, Value) {
        self.send("GET", &format!("/consumers/{consumer}/lease"), None)
    }

    fn settle(
        &self,
        lease: &str,
        action: &str,
        consumer: &str,
        (pocket, key): (&str, &str),
    ) -> (u16, Value) {
        self.json(
            "POST",
            &format!("/leases/{lease}/{action}"),
            &json!({"consumer_id": consumer, "pocket_key": pocket, "record_key": key}),
        )
    }
}

fn encode_segment(segment: &str) -> String {
    segment.bytes().fold(String::new(), |mut out, byte| {
        if byte.is_ascii_alphanumeric() || b"-._~".contains(&byte) {
            out.push(char::from(byte));
        } else {
            write!(out, "%{byte:02X}").unwrap();
        }
        out
    })
}

fn encode_record_path(pocket: &str, key: &str) -> String {
    let encoded_pocket = pocket
        .split('/')
        .map(encode_segment)
        .collect::<Vec<_>>()
        .join("/");
    format!("/records/{encoded_pocket}/{}", encode_segment(key))
}

async fn serve_with_while(flags: &[&str], drive: impl FnOnce(&Client) + Send) {
    let mut args = vec!["--listen", "127.0.0.1:0"];
    args.extend_from_slice(flags);
    let config = ServeConfig::parse(args).unwrap();
    let listener = TcpListener::bind(config.listen()).await.unwrap();
    let address = listener.local_addr().unwrap();
    let (stop, stopped) = watch::channel(());
    let server = tokio::spawn(async move { pachinko::serve(listener, &config, stopped).await });
    let client = Client::new(address);
    tokio::task::block_in_place(|| drive(&client));
    drop(stop);
    tokio::time::timeout(STOP_BOUND, server)
        .await
        .expect("serve did not stop in time")
        .unwrap()
        .unwrap();
}

fn assert_bad_request(reply: &(u16, Value), needle: &str) {
    assert_eq!(
        (reply.0, &reply.1["error"]),
        (400, &json!("bad_request")),
        "{reply:?}"
    );
    let message = reply.1["message"].as_str().unwrap_or("");
    assert!(
        message.contains(needle),
        "expected {needle:?} in {message:?}"
    );
}

fn valid_names_and_cross_route_equivalence(client: &Client) {
    let ok_body = r#"{"rank": 1, "payload": "b2s="}"#;
    // Multi-segment pocket with reserved characters, literal "%2F", dot-prefixed segments,
    // `;`, `+`, and query string (excluded from the record name).
    assert_eq!(
        client.raw_put(
            "/records/my-bucket/2026/.hidden/a+b;v=1%20%23%3F%25/receipt.v1.pdf?ignore=1",
            "application/json",
            ok_body
        ),
        (200, json!({"outcome": "created"}))
    );
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(status, 200);
    assert_eq!(
        batch["pocket_key"],
        json!("my-bucket/2026/.hidden/a+b;v=1 #?%")
    );
    assert_eq!(batch["records"][0]["record_key"], json!("receipt.v1.pdf"));

    // Cross-route equivalence (B09): publish via PUT then supersede via POST,
    // and publish via POST then supersede via PUT.
    let (pocket1, key1) = ("org/team #1", "item?%2F+;");
    assert_eq!(
        client.put_record(pocket1, key1, 1, b"v1"),
        (200, json!({"outcome": "created"}))
    );
    assert_eq!(
        client.json(
            "POST",
            "/records",
            &json!({"records": [{"pocket_key": pocket1, "record_key": key1, "rank": 2, "payload": "djI="}]})
        ),
        (200, json!({"outcomes": ["superseded"]}))
    );
    let (pocket2, key2) = ("org/team #2", "item2?%2F+;");
    assert_eq!(
        client.json(
            "POST",
            "/records",
            &json!({"records": [{"pocket_key": pocket2, "record_key": key2, "rank": 1, "payload": "djE="}]})
        ),
        (200, json!({"outcomes": ["created"]}))
    );
    assert_eq!(
        client.put_record(pocket2, key2, 2, b"v2"),
        (200, json!({"outcome": "superseded"}))
    );
    boundary_and_dot_names_over_put_and_batch(client);
}

fn boundary_and_dot_names_over_put_and_batch(client: &Client) {
    let ok_body = r#"{"rank": 1, "payload": "b2s="}"#;
    // Literal "%2F" via PUT using %252F and exact 1,024-byte UTF-8 boundary on PUT.
    assert_eq!(
        client.raw_put("/records/lit/x%252Fy", "application/json", ok_body),
        (200, json!({"outcome": "created"}))
    );
    let max_put_pocket = "p".repeat(1_022);
    assert_eq!(
        client.put_record(&max_put_pocket, "k", 1, b"ok"),
        (200, json!({"outcome": "created"}))
    );
    // Exact 1,024-byte boundary, `.hidden` and `receipt.v1.pdf` also accepted by POST /records.
    let max_batch_pocket = "b".repeat(1_022);
    assert_eq!(
        client.json(
            "POST",
            "/records",
            &json!({"records": [
                {"pocket_key": max_batch_pocket, "record_key": "k", "rank": 1, "payload": "b2s="},
                {"pocket_key": "batch/.hidden", "record_key": "receipt.v1.pdf", "rank": 1, "payload": "b2s="}
            ]})
        ),
        (200, json!({"outcomes": ["created", "created"]}))
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn valid_multi_segment_and_reserved_record_names_work_across_put_and_batch() {
    serve_with_while(&[], valid_names_and_cross_route_equivalence).await;
}

fn raw_uri_refusals_and_route_edges(client: &Client) {
    let ok = r#"{"rank": 1, "payload": "b2s="}"#;
    let over_1025 = format!("/records/{}/k", "p".repeat(1_023));
    let bad_targets = [
        "/records/",
        "/records/receipt.pdf",
        "/records//k",
        "/records/a//k",
        "/records/a/k/",
        "/records/a/x%2Fy",
        "/records/a/x%2fy",
        "/records/a%2Fb/k",
        "/records/./k",
        "/records/../k",
        "/records/a/./k",
        "/records/a/../k",
        "/records/a/.",
        "/records/a/..",
        "/records/a/%2E",
        "/records/%2E%2E/k",
        "/records/a/%00",
        "/records/a/%0D",
        "/records/a/%0A",
        "/records/a/%C0%AF",
        "/records/a/%FF",
        "/records/a/k%",
        "/records/a/k%2",
        "/records/a/k%GG",
        over_1025.as_str(),
    ];
    for target in bad_targets {
        let reply = client.raw_put(target, "application/json", ok);
        assert_bad_request(&reply, "");
    }
    // k%GG never aliases k%25GG.
    assert_eq!(
        client.raw_put("/records/a/k%25GG", "application/json", ok),
        (200, json!({"outcome": "created"}))
    );
    let (_, batch) = client.pull("c1", 10);
    assert_eq!(batch["pocket_key"], json!("a"));
    assert_eq!(batch["records"][0]["record_key"], json!("k%GG"));
    assert_eq!(batch["records"].as_array().unwrap().len(), 1);

    // Old route is 404; PUT /records is 405 before body checks.
    assert_eq!(
        client
            .raw_put("/pockets/a/records/k", "application/json", ok)
            .0,
        404
    );
    assert_eq!(client.raw_put("/records", "text/plain", "not-json").0, 405);
}

// scenario: S116
// obligation: guarantee.PublishRefusals
// obligation: rule-failure.PublishIntoNewPocket.2
// obligation: rule-failure.PublishNewKey.2
// obligation: rule-failure.Supersede.2
// obligation: rule-failure.DeferBehindHeldVersion.2
// obligation: rule-failure.DropStalePublish.2
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn raw_uri_refusals_and_route_edges_answer_expected_statuses() {
    serve_with_while(&[], raw_uri_refusals_and_route_edges).await;
}

fn put_check_order_and_limits(client: &Client) {
    // 1. Body cap (413) beats invalid URI (%FF and /records/).
    let huge = format!(r#"{{"rank": 1, "payload": "{}"}}"#, "A".repeat(400));
    for target in ["/records/a/%FF", "/records/"] {
        let reply = client.raw_put(target, "application/json", &huge);
        assert_eq!(
            (reply.0, &reply.1["error"]),
            (413, &json!("body_too_large")),
            "{target}"
        );
    }
    // 2. Content-Type and RankOutOfRange beat URI / InvalidRecordName (including /records/).
    let wrong_ct = client.raw_put(
        "/records/a/%FF",
        "text/plain",
        r#"{"rank": 1, "payload": ""}"#,
    );
    assert_bad_request(&wrong_ct, "Content-Type");
    let bad_rank = r#"{"rank": 9223372036854775808, "payload": "b2s="}"#;
    for target in ["/records/a/%FF", "/records/receipt.pdf", "/records/"] {
        let reply = client.raw_put(target, "application/json", bad_rank);
        assert_bad_request(&reply, "i64");
    }
    // 3. InvalidRecordName / URI check beats base64 decode.
    let bad_b64 = r#"{"rank": 1, "payload": "not-base64!!!"}"#;
    let reply = client.raw_put("/records/a/.", "application/json", bad_b64);
    assert_bad_request(&reply, "record key");
    assert_eq!(
        client.pull("c1", 10),
        (200, json!({"outcome": "no_pocket"}))
    );
}

// scenario: S116
// obligation: guarantee.PublishRefusals
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn put_checks_body_cap_content_type_and_rank_before_record_name_and_base64() {
    serve_with_while(
        &["--max-payload-bytes", "16", "--max-body-bytes", "200"],
        put_check_order_and_limits,
    )
    .await;
}

fn batch_invalid_name_precheck(client: &Client) {
    // B01: row 1 valid, row 2 bad name -> 400 naming row 2, zero rows land.
    let bad_row2 = client.json(
        "POST",
        "/records",
        &json!({"records": [
            {"pocket_key": "a", "record_key": "good", "rank": 1, "payload": "b2s="},
            {"pocket_key": "a", "record_key": "bad/key", "rank": 1, "payload": "b2s="}
        ]}),
    );
    assert_bad_request(&bad_row2, "row 2:");
    assert_eq!(
        client.pull("c1", 10),
        (200, json!({"outcome": "no_pocket"}))
    );

    // B01: row 1 bad base64, row 2 bad name -> name pass runs across all rows first.
    let name_before_b64 = client.json(
        "POST",
        "/records",
        &json!({"records": [
            {"pocket_key": "a", "record_key": "k1", "rank": 1, "payload": "not-base64!!!"},
            {"pocket_key": "a//b", "record_key": "k2", "rank": 1, "payload": "b2s="}
        ]}),
    );
    assert_bad_request(&name_before_b64, "row 2:");

    // B01 & C05: equal_rank row 1 + bad-name row 2 refuses whole batch with 400.
    assert_eq!(client.put_record("a", "k1", 5, b"v1").0, 200);
    let eq_and_bad = client.json(
        "POST",
        "/records",
        &json!({"records": [
            {"pocket_key": "a", "record_key": "k1", "rank": 5, "payload": "djI="},
            {"pocket_key": "a", "record_key": "..", "rank": 1, "payload": "b2s="}
        ]}),
    );
    assert_bad_request(&eq_and_bad, "row 2:");

    // RankOutOfRange beats InvalidRecordName in a batch, on one row and across rows
    // (row 1 bad name + row 2 out-of-range rank reports row 2's rank error).
    let rank_and_bad = client.send(
        "POST",
        "/records",
        Some(r#"{"records": [{"pocket_key": "", "record_key": "", "rank": 9223372036854775808, "payload": "b2s="}]}"#),
    );
    assert_bad_request(&rank_and_bad, "i64");
    let row1_bad_name_row2_bad_rank = client.send(
        "POST",
        "/records",
        Some(
            r#"{"records": [{"pocket_key": "", "record_key": "k1", "rank": 1, "payload": "b2s="}, {"pocket_key": "a", "record_key": "k2", "rank": 9223372036854775808, "payload": "b2s="}]}"#,
        ),
    );
    assert_bad_request(&row1_bad_name_row2_bad_rank, "records[1]");
    assert_bad_request(&row1_bad_name_row2_bad_rank, "i64");
}

// scenario: S116
// obligation: guarantee.PublishRefusals
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn batch_publish_validates_every_record_name_before_base64_and_owner() {
    serve_with_while(&[], batch_invalid_name_precheck).await;
}

fn assert_wrong_pocket_refused(
    client: &Client,
    lease: &str,
    key: &str,
    expected_lease: &(u16, Value),
) {
    std::thread::sleep(Duration::from_millis(5));
    let quoted_key = format!("{key:?}");
    for action in ["ack", "nack"] {
        let wrong = client.settle(lease, action, "c1", ("other", key));
        assert_eq!(
            (wrong.0, &wrong.1["error"]),
            (404, &json!("record_not_held"))
        );
        let msg = wrong.1["message"].as_str().unwrap();
        assert!(
            msg.contains(r#""other""#) && msg.contains(&quoted_key),
            "{msg:?}"
        );
        assert_eq!(&client.lease("c1"), expected_lease);
    }
}

fn assert_malformed_settle_precedence(client: &Client, lease: &str) {
    let unknown = "00000000-0000-7000-8000-000000000099";
    for pair in [("a//b", "bad/key"), ("a/b", "bad/key")] {
        for (target_lease, consumer, expected_status, expected_code) in [
            (unknown, "c1", 409, "lease_not_active"),
            (lease, "c2", 403, "lease_not_yours"),
            (lease, "c1", 404, "record_not_held"),
        ] {
            for action in ["ack", "nack"] {
                let reply = client.settle(target_lease, action, consumer, pair);
                assert_eq!(
                    (reply.0, &reply.1["error"]),
                    (expected_status, &json!(expected_code)),
                    "{pair:?} {action} {consumer} {target_lease}: {reply:?}"
                );
            }
        }
    }
}

fn settle_pocket_key_wire(client: &Client) {
    assert_eq!(client.put_record("a/b", "c", 1, b"v1").0, 200);
    assert_eq!(client.put_record("a/b", "d", 1, b"v1").0, 200);
    assert_eq!(client.put_record("a", "b/c", 1, b"v2").0, 400);
    assert_eq!(client.put_record("other", "c", 1, b"v3").0, 200);
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(status, 200);
    let lease = batch["lease_id"].as_str().unwrap().to_owned();
    let before = client.lease("c1");
    assert_eq!(before.0, 200);

    for action in ["ack", "nack"] {
        let missing = client.json(
            "POST",
            &format!("/leases/{lease}/{action}"),
            &json!({"consumer_id": "c1", "record_key": "c"}),
        );
        assert_bad_request(&missing, "pocket_key");
    }

    assert_wrong_pocket_refused(client, &lease, "c", &before);

    // C04: ("a/b", "c") vs ("a", "b/c") never print alike in RecordNotHeld.
    let m1 = client.settle(&lease, "ack", "c1", ("a/b", "absent")).1["message"]
        .as_str()
        .unwrap()
        .to_owned();
    let m2 = client.settle(&lease, "ack", "c1", ("a", "b/absent")).1["message"]
        .as_str()
        .unwrap()
        .to_owned();
    assert_ne!(m1, m2);

    assert_eq!(client.settle(&lease, "ack", "c1", ("a/b", "c")).0, 200);
    let acked = client.lease("c1");
    assert_wrong_pocket_refused(client, &lease, "c", &acked);

    assert_eq!(client.settle(&lease, "nack", "c1", ("a/b", "d")).0, 200);
    let nacked = client.lease("c1");
    assert_wrong_pocket_refused(client, &lease, "d", &nacked);

    assert_malformed_settle_precedence(client, &lease);
}

// scenario: S117
// obligation: guarantee.LeaseActionRefusals
// obligation: guarantee.MarksStandHoweverLeaseEnds
// obligation: rule-failure.AckMarksRecord.4
// obligation: rule-failure.AckRepeats.4
// obligation: rule-failure.NackMarksRecord.4
// obligation: rule-failure.NackRepeats.4
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn ack_and_nack_check_pocket_key_after_lease_checks_over_http() {
    serve_with_while(&[], settle_pocket_key_wire).await;
}

/// Real worst-case upper bounds for a two-key error reply when each key is cut
/// at `MAX_RECORD_NAME_BYTES` (1,024 UTF-8 bytes):
/// - Rust `Debug` expands each byte to at most 6 bytes (`U+007F` -> `\u{7f}`),
///   giving at most `6 * 1_024 + 2 + 32 = 6_178` bytes per key in `message`
///   (`<= 12_612` bytes for two keys plus fixed prose).
/// - JSON serialization escapes `\` and `"` a second time, giving at most
///   `7 * 1_024 + 4 + 32 = 7_204` bytes per key (`<= 14_664` bytes for the
///   whole JSON reply body).
const MAX_TWO_KEY_MESSAGE_BYTES: usize = 2 * (6 * 1_024 + 2 + 32) + 256;
const MAX_TWO_KEY_JSON_BYTES: usize = 2 * (7 * 1_024 + 4 + 32) + 256;

fn assert_reply_message(
    reply: &(u16, Value),
    status: u16,
    code: &str,
    max_message_bytes: usize,
    needles: &[&str],
) {
    assert_eq!(
        (reply.0, &reply.1["error"]),
        (status, &json!(code)),
        "{reply:?}"
    );
    let message = reply.1["message"].as_str().unwrap();
    assert!(
        message.len() <= max_message_bytes,
        "expected message <= {max_message_bytes} bytes, got {}",
        message.len()
    );
    let wire_json = serde_json::to_string(&reply.1).unwrap();
    assert!(
        wire_json.len() <= MAX_TWO_KEY_JSON_BYTES,
        "expected JSON body <= {MAX_TWO_KEY_JSON_BYTES} bytes, got {}",
        wire_json.len()
    );
    for needle in needles {
        assert!(
            message.contains(needle),
            "expected {needle:?} in {message:?}"
        );
    }
}

fn bounded_publish_error_messages(client: &Client) {
    let huge_pocket = "p".repeat(100_000);
    let huge_record = "k".repeat(100_000);
    let prefix_p = format!(r#""{}"... (100000 bytes)"#, "p".repeat(1_024));
    let prefix_k = format!(r#""{}"... (100000 bytes)"#, "k".repeat(1_024));
    let batch_bad = client.json(
        "POST",
        "/records",
        &json!({"records": [{
            "pocket_key": huge_pocket,
            "record_key": huge_record,
            "rank": 1,
            "payload": "b2s="
        }]}),
    );
    assert_reply_message(
        &batch_bad,
        400,
        "bad_request",
        2_400,
        &["row 1:", &prefix_p, &prefix_k],
    );

    // Worst-case escape growth: 100 KiB of U+007F (`\u{7f}`, 6x in message, 7x in JSON).
    let huge_del = "\u{7f}".repeat(100_000);
    let prefix_del = format!("{:?}... (100000 bytes)", "\u{7f}".repeat(1_024));
    let batch_del = client.json(
        "POST",
        "/records",
        &json!({"records": [{
            "pocket_key": huge_del,
            "record_key": huge_del,
            "rank": 1,
            "payload": "b2s="
        }]}),
    );
    assert_reply_message(
        &batch_del,
        400,
        "bad_request",
        MAX_TWO_KEY_MESSAGE_BYTES,
        &["row 1:", &prefix_del],
    );

    let over_cap = "q".repeat(2_000);
    let put_bad = client.put_record(&over_cap, "k", 1, b"ok");
    let prefix_q = format!(r#""{}"... (2000 bytes)"#, "q".repeat(1_024));
    assert_reply_message(&put_bad, 400, "bad_request", 1_300, &[&prefix_q, r#""k""#]);
}

fn bounded_settle_error_messages(client: &Client) {
    // Valid long keys (<= 1,024 bytes) are quoted WHOLE, never truncated (ruling Q2).
    let long_pocket = "a".repeat(400);
    let long_key = "b".repeat(400);
    let whole_a = format!("{long_pocket:?}");
    let whole_b = format!("{long_key:?}");
    assert_eq!(client.put_record(&long_pocket, &long_key, 1, b"v1").0, 200);
    let eq = client.put_record(&long_pocket, &long_key, 1, b"v1");
    assert_reply_message(&eq, 409, "equal_rank", 1_100, &[&whole_a, &whole_b]);
    assert!(!eq.1["message"].as_str().unwrap().contains("... ("));

    let (status, batch) = client.pull("c1", 10);
    assert_eq!(status, 200);
    let lease = batch["lease_id"].as_str().unwrap().to_owned();

    let huge_pocket = "p".repeat(100_000);
    let huge_record = "k".repeat(100_000);
    let prefix_p = format!(r#""{}"... (100000 bytes)"#, "p".repeat(1_024));
    let prefix_k = format!(r#""{}"... (100000 bytes)"#, "k".repeat(1_024));
    let huge_del = "\u{7f}".repeat(100_000);
    let prefix_del = format!("{:?}... (100000 bytes)", "\u{7f}".repeat(1_024));
    for action in ["ack", "nack"] {
        let not_held = client.settle(&lease, action, "c1", (&huge_pocket, &huge_record));
        assert_reply_message(
            &not_held,
            404,
            "record_not_held",
            2_400,
            &[&prefix_p, &prefix_k],
        );
        let not_held_del = client.settle(&lease, action, "c1", (&huge_del, &huge_del));
        assert_reply_message(
            &not_held_del,
            404,
            "record_not_held",
            MAX_TWO_KEY_MESSAGE_BYTES,
            &[&prefix_del],
        );
    }

    assert_eq!(
        client
            .settle(&lease, "ack", "c1", (&long_pocket, &long_key))
            .0,
        200
    );
    let conflict = client.settle(&lease, "nack", "c1", (&long_pocket, &long_key));
    assert_reply_message(
        &conflict,
        409,
        "mark_conflict",
        1_100,
        &[&whole_a, &whole_b],
    );
    assert!(!conflict.1["message"].as_str().unwrap().contains("... ("));
}

fn bounded_error_messages_wire(client: &Client) {
    bounded_publish_error_messages(client);
    bounded_settle_error_messages(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn long_keys_in_service_error_messages_are_bounded_over_http() {
    serve_with_while(&[], bounded_error_messages_wire).await;
}
