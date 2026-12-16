//! The batch publish route, the request-shape limits and the rank's signed 64-bit
//! range end to end: `serve` started in-process on port 0 with the flags each test
//! names, driven by a blocking HTTP client, then stopped. Every assertion reads a
//! reply the server wrote; every wait is bounded. The client here duplicates the one
//! in `tests/http.rs` on purpose, so the two lanes that wrote them stay apart (T27,
//! Open points).

// Test-only from the root, so clippy treats the helpers here as test code, as it
// treats the tests: the unwrap, expect and panic allowances of clippy.toml cover them.
#![cfg(test)]

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::time::{Duration, Instant};

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use pachinko::ServeConfig;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tokio::sync::watch;

/// How long one request may take before the test fails.
const REQUEST_BOUND: Duration = Duration::from_secs(10);
/// How long `serve` may take to stop once asked before the test fails.
const STOP_BOUND: Duration = Duration::from_secs(10);

/// The limits server: four rows, 16-byte payloads, and the body cap at the load
/// check's minimum for them (112) plus 256.
const LIMITS: [&str; 6] = [
    "--max-batch-rows",
    "4",
    "--max-payload-bytes",
    "16",
    "--max-body-bytes",
    "368",
];
/// The body cap `LIMITS` sets.
const BODY_CAP: usize = 368;

/// A blocking client against one server.
struct Client {
    agent: ureq::Agent,
    address: SocketAddr,
}

impl Client {
    fn new(address: SocketAddr) -> Self {
        let agent = ureq::Agent::config_builder()
            .http_status_as_error(false)
            .timeout_global(Some(REQUEST_BOUND))
            .build()
            .into();
        Self { agent, address }
    }

    /// Sends one request with a raw JSON body, or none, and returns the status and
    /// the body: JSON when it parses, a string when it does not, `Null` when empty.
    fn send(&self, method: &str, path: &str, body: Option<&str>) -> (u16, Value) {
        let url = format!("http://{}{path}", self.address);
        let response = match (method, body) {
            ("GET", None) => self.agent.get(&url).call(),
            ("POST", None) => self.agent.post(&url).send_empty(),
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
            other => panic!("no such request in this test: {other:?}"),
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

    /// A batch publish of the raw body `body`.
    fn batch_raw(&self, body: &str) -> (u16, Value) {
        self.send("POST", "/records", Some(body))
    }

    /// A batch publish of `rows`, each `(pocket, key, rank, payload)`.
    fn batch(&self, rows: &[(&str, &str, i64, &[u8])]) -> (u16, Value) {
        self.batch_raw(&batch_body(rows))
    }

    /// A single `PUT` of `payload` into pocket `a` under `key` at rank 1.
    fn publish(&self, key: &str, payload: &[u8]) -> (u16, Value) {
        let body = json!({"rank": 1, "payload": STANDARD.encode(payload)});
        self.send(
            "PUT",
            &format!("/pockets/a/records/{key}"),
            Some(&body.to_string()),
        )
    }

    fn pull(&self, consumer: &str) -> (u16, Value) {
        let path = format!("/consumers/{consumer}/pull");
        self.send("POST", &path, Some(&json!({"limit": 100}).to_string()))
    }

    fn lease(&self, consumer: &str) -> (u16, Value) {
        self.send("GET", &format!("/consumers/{consumer}/lease"), None)
    }

    /// `POST /leases/{lease}/{action}` with `body`.
    fn act(&self, lease: &str, action: &str, body: &Value) -> (u16, Value) {
        self.send(
            "POST",
            &format!("/leases/{lease}/{action}"),
            Some(&body.to_string()),
        )
    }

    /// Sends `head`, then `body` in one chunk with chunked framing, so the request
    /// carries no `Content-Length`, and returns the reply's raw text.
    fn chunked(&self, head: &str, body: &[u8]) -> String {
        let mut stream = TcpStream::connect(self.address).unwrap();
        stream.set_read_timeout(Some(REQUEST_BOUND)).unwrap();
        let mut request = format!(
            "{head}\r\nhost: test\r\ntransfer-encoding: chunked\r\nconnection: close\r\n\r\n{:x}\r\n",
            body.len()
        )
        .into_bytes();
        request.extend(body);
        request.extend(b"\r\n0\r\n\r\n");
        // The server may answer and close before it reads the whole body.
        stream.write_all(&request).ok();
        let mut reply = String::new();
        stream.read_to_string(&mut reply).unwrap();
        reply
    }
}

/// The compact JSON body of a batch of `rows`.
fn batch_body(rows: &[(&str, &str, i64, &[u8])]) -> String {
    let records: Vec<Value> = rows
        .iter()
        .map(|&(pocket, key, rank, payload)| {
            json!({
                "pocket_key": pocket,
                "record_key": key,
                "rank": rank,
                "payload": STANDARD.encode(payload),
            })
        })
        .collect();
    json!({ "records": records }).to_string()
}

/// `body` padded with JSON whitespace to exactly `length` bytes.
fn padded(body: &str, length: usize) -> String {
    assert!(body.len() <= length, "{} bytes already", body.len());
    format!("{body}{}", " ".repeat(length - body.len()))
}

/// Asserts `reply` is the refusal `status` with code `code`, its message containing
/// `says`.
fn assert_refused(reply: &(u16, Value), status: u16, code: &str, says: &str) {
    assert_eq!(
        (reply.0, &reply.1["error"]),
        (status, &json!(code)),
        "{reply:?}"
    );
    let message = reply.1["message"].as_str().unwrap();
    assert!(message.contains(says), "{message:?} lacks {says:?}");
}

/// The `(record_key, rank, payload bytes)` of each record in a pull's batch.
fn records(reply: &Value) -> Vec<(String, i64, Vec<u8>)> {
    reply["records"]
        .as_array()
        .unwrap()
        .iter()
        .map(|record| {
            (
                record["record_key"].as_str().unwrap().to_owned(),
                record["rank"].as_i64().unwrap(),
                STANDARD
                    .decode(record["payload"].as_str().unwrap())
                    .unwrap(),
            )
        })
        .collect()
}

/// Asserts that `c1` pulls no pocket: nothing landed.
fn assert_nothing_landed(client: &Client) {
    assert_eq!(client.pull("c1"), (200, json!({"outcome": "no_pocket"})));
}

/// Serves on port 0 with `flags` while `drive` runs against it, then stops the
/// server through the stop channel and checks that it returned `Ok` in time.
async fn serve_while(flags: &[&str], drive: fn(&Client)) {
    let mut args = vec!["--listen", "127.0.0.1:0"];
    args.extend_from_slice(flags);
    let config = ServeConfig::parse(args).unwrap();
    let listener = TcpListener::bind(config.listen()).await.unwrap();
    let address = listener.local_addr().unwrap();
    let (stop, stopped) = watch::channel(());
    let client = async move {
        tokio::task::block_in_place(|| drive(&Client::new(address)));
        drop(stop);
        Instant::now()
    };
    let server = tokio::time::timeout(STOP_BOUND * 3, pachinko::serve(listener, &config, stopped));
    let (outcome, stop_sent) = tokio::join!(server, client);
    assert_eq!(outcome.expect("serve did not stop in time"), Ok(()));
    assert!(stop_sent.elapsed() < STOP_BOUND, "stopped in time");
}

// obligation: surface-provides.Publishing
// obligation: rule-success.PublishIntoNewPocket
// obligation: rule-success.PublishNewKey
// obligation: rule-success.Supersede
// obligation: rule-success.DropStalePublish
fn per_row_outcomes(client: &Client) {
    let rows: [(&str, &str, i64, &[u8]); 6] = [
        ("a", "k1", 1, b"first"),
        ("a", "k2", 1, b"other"),
        ("a", "k1", 2, b"second"),
        ("a", "k1", 1, b"late"),
        ("a", "k1", 2, b"tie"),
        ("b", "k1", 1, b"b"),
    ];
    assert_eq!(
        client.batch(&rows),
        (
            200,
            json!({"outcomes": ["created", "new_key", "superseded", "stale", "equal_rank", "created"]})
        )
    );
    let (status, batch) = client.pull("c1");
    assert_eq!((status, &batch["pocket_key"]), (200, &json!("a")));
    assert_eq!(
        records(&batch),
        [
            (String::from("k1"), 2, b"second".to_vec()),
            (String::from("k2"), 1, b"other".to_vec()),
        ]
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_batch_answers_one_outcome_per_row_in_order_and_applies_rows_independently() {
    serve_while(&[], per_row_outcomes).await;
}

// guarantee: NeverRefusedForCapacity
// obligation: rule-success.PublishIntoNewPocket
fn maximum_requests(client: &Client) {
    let payload = vec![0xa5; 65_536];
    assert_eq!(
        client.publish("single", &payload),
        (200, json!({"outcome": "created"}))
    );
    let pockets: Vec<String> = (0..64).map(|pocket| format!("pocket-{pocket}")).collect();
    let rows: Vec<(&str, &str, i64, &[u8])> = pockets
        .iter()
        .map(|pocket| (pocket.as_str(), "k", 1, payload.as_slice()))
        .collect();
    let (status, reply) = client.batch(&rows);
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply, json!({"outcomes": vec!["created"; 64]}));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn the_largest_single_publish_and_the_largest_batch_the_caps_allow_are_accepted() {
    let flags = [
        "--max-batch-rows",
        "64",
        "--max-payload-bytes",
        "65536",
        "--max-body-bytes",
        "8388608",
    ];
    serve_while(&flags, maximum_requests).await;
}

// obligation: surface-provides.Publishing
fn row_limit(client: &Client) {
    let row: (&str, &str, i64, &[u8]) = ("a", "k", 1, b"");
    assert_refused(
        &client.batch(&[row; 5]),
        413,
        "too_many_rows",
        "5 rows, over the limit of 4",
    );
    assert_nothing_landed(client);
    let (status, reply) = client.batch(&[row; 4]);
    assert_eq!(
        (status, reply["outcomes"].as_array().unwrap().len()),
        (200, 4)
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn more_rows_than_the_limit_are_too_many_rows_and_the_limit_itself_is_accepted() {
    serve_while(&LIMITS, row_limit).await;
}

// obligation: surface-provides.Publishing
fn payload_limit(client: &Client) {
    let (over, at) = ([7; 17], [7; 16]);
    assert_refused(
        &client.batch(&[("a", "k", 1, &over)]),
        413,
        "payload_too_large",
        "row 1 is 17 bytes",
    );
    assert_refused(
        &client.publish("k", &over),
        413,
        "payload_too_large",
        "row 1 is 17 bytes",
    );
    assert_nothing_landed(client);
    assert_eq!(
        client.batch(&[("a", "k", 1, &at)]),
        (200, json!({"outcomes": ["created"]}))
    );
    assert_eq!(
        client.publish("j", &at),
        (200, json!({"outcome": "new_key"}))
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_payload_over_the_limit_is_payload_too_large_on_both_routes_and_the_limit_is_accepted() {
    serve_while(&LIMITS, payload_limit).await;
}

// obligation: surface-provides.Publishing
fn body_limit(client: &Client) {
    let body = batch_body(&[("a", "k", 1, b"x")]);
    assert_refused(
        &client.batch_raw(&padded(&body, BODY_CAP + 1)),
        413,
        "body_too_large",
        "limit of 368 bytes",
    );
    let put = json!({"rank": 1, "payload": "eA=="}).to_string();
    let (status, reply) = client.send(
        "PUT",
        "/pockets/a/records/k",
        Some(&padded(&put, BODY_CAP + 1)),
    );
    assert_eq!((status, &reply["error"]), (413, &json!("body_too_large")));
    assert_nothing_landed(client);
    assert_eq!(
        client.batch_raw(&padded(&body, BODY_CAP)),
        (200, json!({"outcomes": ["created"]}))
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_body_over_the_cap_is_body_too_large_and_a_body_at_the_cap_is_accepted() {
    serve_while(&LIMITS, body_limit).await;
}

// obligation: surface-provides.Publishing
fn streamed_body(client: &Client) {
    let head = "POST /records HTTP/1.1\r\ncontent-type: text/plain";
    let reply = client.chunked(head, &[b' '; BODY_CAP + 32]);
    assert!(reply.starts_with("HTTP/1.1 413"), "{reply}");
    assert!(reply.contains(r#""error":"body_too_large""#), "{reply}");
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_chunked_body_over_the_cap_is_body_too_large_whatever_its_content_type() {
    serve_while(&LIMITS, streamed_body).await;
}

// The batch route is `POST /records` (T45): the body names its rows' pockets and no
// publisher, and the rows land.
// obligation: surface-provides.Publishing
fn records_route(client: &Client) {
    let body = batch_body(&[("a", "k1", 1, b"x"), ("b", "k1", 1, b"y")]);
    assert_eq!(
        client.send("POST", "/records", Some(&body)),
        (200, json!({"outcomes": ["created", "created"]}))
    );
    let (status, batch) = client.pull("c1");
    assert_eq!((status, &batch["pocket_key"]), (200, &json!("a")));
    assert_eq!(records(&batch), [(String::from("k1"), 1, b"x".to_vec())]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_batch_is_published_at_post_records() {
    serve_while(&[], records_route).await;
}

// A batch names no publisher, and every request body refuses any field its route
// does not read (T54): a batch body with an unknown field answers 400 `bad_request`
// naming the field, and applies no row.
// obligation: surface-provides.Publishing
fn batch_body_unknown_field(client: &Client) {
    let body = json!({
        "publisher_id": "nobody",
        "records": [
            {"pocket_key": "a", "record_key": "k", "rank": 1, "payload": "dg=="},
        ],
    });
    assert_refused(
        &client.batch_raw(&body.to_string()),
        400,
        "bad_request",
        "unknown field `publisher_id`",
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_batch_body_with_an_unknown_field_is_bad_request_and_applies_no_row() {
    serve_while(&[], batch_body_unknown_field).await;
}

// A batch row with an unknown field answers 400 `bad_request` naming the row by
// serde's 0-based path and the field, and leaves an earlier valid row unapplied
// (T54).
// obligation: surface-provides.Publishing
fn batch_row_unknown_field(client: &Client) {
    let body = json!({
        "records": [
            {"pocket_key": "a", "record_key": "k1", "rank": 1, "payload": "dg=="},
            {
                "pocket_key": "b",
                "record_key": "k2",
                "rank": 1,
                "payload": "dg==",
                "publisher_id": "nobody",
            },
        ],
    });
    assert_refused(
        &client.batch_raw(&body.to_string()),
        400,
        "bad_request",
        "the target type: records[1].publisher_id: unknown field `publisher_id`",
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_batch_row_with_an_unknown_field_is_bad_request_naming_the_row_and_applies_no_row() {
    serve_while(&[], batch_row_unknown_field).await;
}

// The batch route's old path is gone with the publisher it named (T45): a client
// that still sends to it is answered as for any path the router does not know, 404
// with no body, and nothing lands.
fn old_batch_path_gone(client: &Client) {
    let body = batch_body(&[("a", "k1", 1, b"x")]);
    assert_eq!(
        client.send("POST", "/publishers/p1/publish", Some(&body)),
        (404, Value::Null)
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn the_batch_routes_old_path_no_longer_exists() {
    serve_while(&[], old_batch_path_gone).await;
}

// obligation: surface-provides.Publishing
fn late_row_refusals(client: &Client) {
    let not_base64 = json!({"records": [
        {"pocket_key": "a", "record_key": "k", "rank": 1, "payload": "eA=="},
        {"pocket_key": "b", "record_key": "k", "rank": 1, "payload": "not base64!"},
    ]});
    assert_refused(
        &client.batch_raw(&not_base64.to_string()),
        400,
        "bad_request",
        "row 2: payload is not base64",
    );
    assert_nothing_landed(client);
    assert_refused(
        &client.batch(&[("a", "k", 1, b"x"), ("b", "k", 1, &[7; 17])]),
        413,
        "payload_too_large",
        "row 2 is 17 bytes",
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_refusal_of_a_later_row_leaves_the_valid_first_row_unapplied() {
    serve_while(&LIMITS, late_row_refusals).await;
}

// Every row is checked for base64 before any row's size is checked: a first row
// that decodes and is over the limit does not answer before a later row that does
// not decode (`docs/reference/http-api.md`, "Batch publish").
// obligation: surface-provides.Publishing
fn base64_before_size(client: &Client) {
    let body = json!({"records": [
        {"pocket_key": "a", "record_key": "k", "rank": 1, "payload": STANDARD.encode([7; 17])},
        {"pocket_key": "b", "record_key": "k", "rank": 1, "payload": "not base64!"},
    ]});
    assert_refused(
        &client.batch_raw(&body.to_string()),
        400,
        "bad_request",
        "row 2: payload is not base64",
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_row_that_is_not_base64_is_refused_before_an_earlier_row_over_the_payload_limit() {
    serve_while(&LIMITS, base64_before_size).await;
}

// obligation: surface-provides.Publishing
fn malformed(client: &Client) {
    for body in [
        String::from("{"),
        String::from(r#"{"records": []}"#),
        String::from(r#"{"rows": []}"#),
        json!({"records": [{"pocket_key": "a", "record_key": "k", "rank": 1, "payload": "%%"}]})
            .to_string(),
    ] {
        let (status, reply) = client.batch_raw(&body);
        assert_eq!(
            (status, &reply["error"]),
            (400, &json!("bad_request")),
            "{body}"
        );
    }
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn malformed_json_an_empty_batch_and_a_non_base64_payload_are_bad_requests() {
    serve_while(&[], malformed).await;
}

// obligation: surface-provides.Publishing
fn malformed_content_type(client: &Client) {
    let url = format!("http://{}/records", client.address);
    let mut response = client
        .agent
        .post(&url)
        .header("content-type", "application/invalid subtype+json")
        .send(batch_body(&[("a", "k", 1, b"x")]))
        .unwrap();
    let status = response.status().as_u16();
    let reply: Value =
        serde_json::from_str(&response.body_mut().read_to_string().unwrap()).unwrap();
    assert_refused(&(status, reply), 400, "bad_request", "Content-Type");
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_malformed_json_content_type_is_a_bad_request() {
    serve_while(&[], malformed_content_type).await;
}

// obligation: surface-provides.Consuming
fn lease_body_limit(client: &Client) {
    let path = "/leases/00000000-0000-0000-0000-000000000001/ack";
    let body = json!({"consumer_id": "c1", "record_key": "k"}).to_string();
    let (status, reply) = client.send("POST", path, Some(&padded(&body, BODY_CAP + 1)));
    assert_eq!(
        (status, &reply["error"]),
        (413, &json!("body_too_large")),
        "{reply}"
    );
    let (status, reply) = client.send("POST", path, Some(&padded(&body, BODY_CAP)));
    assert_eq!(
        (status, &reply["error"]),
        (409, &json!("lease_not_active")),
        "{reply}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_lease_action_body_over_the_cap_is_body_too_large() {
    serve_while(&LIMITS, lease_body_limit).await;
}

/// Asserts that a raw publish with an invalid rank is refused with 400 `bad_request`.
fn assert_bad_rank(reply: &(u16, Value)) {
    assert_eq!((reply.0, &reply.1["error"]), (400, &json!("bad_request")));
}

/// Invalid JSON rank tokens: outside signed 64-bit range, quoted, fractional,
/// exponent, and `-0`, which `serde_json` reads as a float.
const BAD_RANKS: [&str; 6] = [
    "9223372036854775808",
    "-9223372036854775809",
    "\"9223372036854775807\"",
    "1.5",
    "1e3",
    "-0",
];

// scenario: S112
// obligation: guarantee.PublishRefusals
fn out_of_range_ranks(client: &Client) {
    // Fresh pocket: every invalid rank is refused and creates nothing.
    for raw in BAD_RANKS {
        let body = format!(r#"{{"rank": {raw}, "payload": "b2s="}}"#);
        assert_bad_rank(&client.send("PUT", "/pockets/a/records/k", Some(&body)));
    }
    assert_nothing_landed(client);

    // Batch publish: one invalid rank refuses the whole batch; valid first row does not land.
    for raw in BAD_RANKS {
        let body = format!(
            r#"{{"records": [
                {{"pocket_key": "bp", "record_key": "good", "rank": 1, "payload": "b2s="}},
                {{"pocket_key": "bp", "record_key": "bad", "rank": {raw}, "payload": "b2s="}}
            ]}}"#
        );
        assert_bad_rank(&client.batch_raw(&body));
    }
    assert_nothing_landed(client);

    // Precedence: rank deserialization runs before base64 validation on both routes.
    let put_prec = client.send(
        "PUT",
        "/pockets/a/records/k",
        Some(r#"{"rank": 9223372036854775808, "payload": "not-base64!!!"}"#),
    );
    assert_bad_rank(&put_prec);
    assert!(
        put_prec.1["message"].as_str().unwrap().contains("i64"),
        "{put_prec:?}"
    );
    let batch_prec = client.batch_raw(
        r#"{"records": [
            {"pocket_key": "bp", "record_key": "k1", "rank": 1, "payload": "not-base64!!!"},
            {"pocket_key": "bp", "record_key": "k2", "rank": 9223372036854775808, "payload": "b2s="}
        ]}"#,
    );
    assert_bad_rank(&batch_prec);
    let msg = batch_prec.1["message"].as_str().unwrap();
    assert!(msg.contains("records[1]") && msg.contains("i64"), "{msg:?}");

    // Existing record: out-of-range ranks neither supersede nor drop as stale.
    assert_eq!(
        client.publish("k", b"kept").1,
        json!({"outcome": "created"})
    );
    for raw in BAD_RANKS {
        let body = format!(r#"{{"rank": {raw}, "payload": "bmV3"}}"#);
        assert_bad_rank(&client.send("PUT", "/pockets/a/records/k", Some(&body)));
    }
    let (status, batch) = client.pull("c1");
    assert_eq!(status, 200);
    assert_eq!(records(&batch), [("k".to_owned(), 1, b"kept".to_vec())]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn out_of_range_and_non_integer_ranks_are_refused_with_bad_request() {
    serve_while(&[], out_of_range_ranks).await;
}

// Every request body is a JSON object (T72): a positional array form of a valid
// publish body answers 400 `bad_request` and stores nothing.
fn publish_array_body(client: &Client) {
    let reply = client.send("PUT", "/pockets/a/records/k", Some(r#"[1, "dg=="]"#));
    assert_refused(&reply, 400, "bad_request", "expected a JSON object");
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_publish_with_an_array_body_is_bad_request_and_lands_nothing() {
    serve_while(&[], publish_array_body).await;
}

// A batch whose whole body is a positional array answers 400 `bad_request` and
// applies no row (T72), whether its row is an object or an array.
fn batch_array_body(client: &Client) {
    let object_row =
        json!([[{"pocket_key": "a", "record_key": "k1", "rank": 1, "payload": "dg=="}]]);
    assert_refused(
        &client.batch_raw(&object_row.to_string()),
        400,
        "bad_request",
        "expected a JSON object",
    );
    let array_row = json!([[["a", "k2", 1, "dg=="]]]);
    assert_refused(
        &client.batch_raw(&array_row.to_string()),
        400,
        "bad_request",
        "expected a JSON object",
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_batch_with_an_array_body_is_bad_request_and_applies_no_row() {
    serve_while(&[], batch_array_body).await;
}

// A batch whose second row is a positional array answers 400 `bad_request` naming
// `records[1]` and leaves the valid first row unapplied (T72).
fn batch_row_array(client: &Client) {
    let body = json!({
        "records": [
            {"pocket_key": "a", "record_key": "k1", "rank": 1, "payload": "dg=="},
            ["b", "k2", 1, "dg=="],
        ],
    });
    let reply = client.batch_raw(&body.to_string());
    assert_refused(&reply, 400, "bad_request", "records[1]");
    assert_refused(&reply, 400, "bad_request", "expected a JSON object");
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_batch_row_as_an_array_is_bad_request_naming_the_row_and_applies_no_row() {
    serve_while(&[], batch_row_array).await;
}

// A pull with a positional array body answers 400 `bad_request`, claims no pocket
// when the consumer holds no lease, and leaves an active lease's `expires_at` and
// held records unchanged when it already holds one (T72).
fn pull_array_body(client: &Client) {
    assert_eq!(client.publish("k", b"v").0, 200);
    let reply = client.send("POST", "/consumers/c1/pull", Some("[10]"));
    assert_refused(&reply, 400, "bad_request", "expected a JSON object");
    assert_eq!(client.lease("c1"), (204, Value::Null), "nothing claimed");
    let (status, batch) = client.pull("c2");
    assert_eq!((status, &batch["pocket_key"]), (200, &json!("a")));
    assert_eq!(records(&batch), [(String::from("k"), 1, b"v".to_vec())]);
    let before = client.lease("c2");
    assert_eq!(before.0, 200, "{before:?}");
    assert_eq!(client.publish("k2", b"v2").0, 200);
    // Step past the pull's millisecond so a refusal that extended the lease would show.
    std::thread::sleep(Duration::from_millis(5));
    let within = client.send("POST", "/consumers/c2/pull", Some("[10]"));
    assert_refused(&within, 400, "bad_request", "expected a JSON object");
    assert_eq!(client.lease("c2"), before, "the refusal changes nothing");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_pull_with_an_array_body_is_bad_request_and_claims_nothing() {
    serve_while(&[], pull_array_body).await;
}

/// Publishes one record, claims it under `c1`, steps past the pull's millisecond,
/// sends the positional array `body` to `POST /leases/{lease}/{action}`, and checks
/// that it answers 400 `bad_request` without changing the lease, its `expires_at`
/// or its held record.
fn lease_action_array_body(client: &Client, action: &str, body: &Value) {
    assert_eq!(client.publish("k", b"v").0, 200);
    let (status, batch) = client.pull("c1");
    assert_eq!(status, 200, "{batch}");
    let lease = batch["lease_id"].as_str().unwrap().to_owned();
    let before = client.lease("c1");
    assert_eq!(before.0, 200, "{before:?}");
    // Step past the pull's millisecond so a refusal that extended the lease would show.
    std::thread::sleep(Duration::from_millis(5));
    assert_refused(
        &client.act(&lease, action, body),
        400,
        "bad_request",
        "expected a JSON object",
    );
    assert_eq!(client.lease("c1"), before, "the refusal changes nothing");
}

fn ack_array_body(client: &Client) {
    lease_action_array_body(client, "ack", &json!(["c1", "k"]));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_ack_with_an_array_body_is_bad_request_and_changes_nothing() {
    serve_while(&[], ack_array_body).await;
}

fn nack_array_body(client: &Client) {
    lease_action_array_body(client, "nack", &json!(["c1", "k"]));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_nack_with_an_array_body_is_bad_request_and_changes_nothing() {
    serve_while(&[], nack_array_body).await;
}

fn renew_array_body(client: &Client) {
    lease_action_array_body(client, "renew", &json!(["c1"]));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_renew_with_an_array_body_is_bad_request_and_changes_nothing() {
    serve_while(&[], renew_array_body).await;
}

fn release_array_body(client: &Client) {
    lease_action_array_body(client, "release", &json!(["c1"]));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_release_with_an_array_body_is_bad_request_and_changes_nothing() {
    serve_while(&[], release_array_body).await;
}

// An array body over `--max-body-bytes` is still refused 413 `body_too_large`
// before deserialization runs, while one at the cap is refused 400 `bad_request`
// (T72).
fn array_body_over_cap(client: &Client) {
    let put = r#"[1,"eA=="]"#;
    assert_refused(
        &client.send(
            "PUT",
            "/pockets/a/records/k",
            Some(&padded(put, BODY_CAP + 1)),
        ),
        413,
        "body_too_large",
        "limit of 368 bytes",
    );
    let batch = r#"[[["a","k",1,"eA=="]]]"#;
    assert_refused(
        &client.batch_raw(&padded(batch, BODY_CAP + 1)),
        413,
        "body_too_large",
        "limit of 368 bytes",
    );
    let head = "POST /records HTTP/1.1\r\ncontent-type: application/json";
    let reply = client.chunked(head, padded(batch, BODY_CAP + 32).as_bytes());
    assert!(reply.starts_with("HTTP/1.1 413"), "{reply}");
    assert!(reply.contains(r#""error":"body_too_large""#), "{reply}");
    assert_refused(
        &client.send("PUT", "/pockets/a/records/k", Some(&padded(put, BODY_CAP))),
        400,
        "bad_request",
        "expected a JSON object",
    );
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_array_body_over_the_cap_is_still_body_too_large() {
    serve_while(&LIMITS, array_body_over_cap).await;
}

// JSON object decoding rejects duplicate fields (naming the field and, on a batch
// row, its 0-based `records[n]` path) and trailing tokens after an object with 400
// `bad_request`, and lands nothing.
fn object_body_strictness(client: &Client) {
    let dup_publish = client.send(
        "PUT",
        "/pockets/a/records/k",
        Some(r#"{"rank":1,"rank":2,"payload":"dg=="}"#),
    );
    assert_refused(&dup_publish, 400, "bad_request", "duplicate field `rank`");
    let dup_batch = client.batch_raw(
        r#"{"records":[{"pocket_key":"a","record_key":"k1","rank":1,"payload":"dg=="},{"pocket_key":"b","record_key":"k2","rank":1,"rank":2,"payload":"dg=="}]}"#,
    );
    assert_refused(&dup_batch, 400, "bad_request", "records[1]");
    assert_refused(&dup_batch, 400, "bad_request", "duplicate field `rank`");
    let trailing = client.send(
        "PUT",
        "/pockets/a/records/k",
        Some(r#"{"rank":1,"payload":"dg=="} true"#),
    );
    assert_refused(&trailing, 400, "bad_request", "trailing characters");
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn duplicate_fields_and_trailing_tokens_are_bad_request_and_land_nothing() {
    serve_while(&[], object_body_strictness).await;
}
