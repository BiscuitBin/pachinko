//! The HTTP API end to end: `serve` started in-process on port 0, driven by a
//! blocking HTTP client as publishers and consumers would drive it, then stopped.
//! Every assertion reads a reply the server wrote; every wait is bounded.

// Test-only from the root, so clippy treats the helpers here as test code, as it
// treats the tests: the unwrap, expect and panic allowances of clippy.toml cover them.
#![cfg(test)]

use std::fmt::Write as _;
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

/// A blocking agent whose every request is bounded and whose refusals are replies.
fn agent() -> ureq::Agent {
    ureq::Agent::config_builder()
        .http_status_as_error(false)
        .timeout_global(Some(REQUEST_BOUND))
        .build()
        .into()
}

/// A blocking client against one server.
struct Client {
    agent: ureq::Agent,
    base: String,
}

impl Client {
    fn new(address: std::net::SocketAddr) -> Self {
        Self {
            agent: agent(),
            base: format!("http://{address}"),
        }
    }

    /// A second caller of the same server, on a connection of its own.
    fn another(&self) -> Self {
        Self {
            agent: agent(),
            base: self.base.clone(),
        }
    }

    /// Sends one request with a raw body and returns the status and the body: JSON
    /// when it parses, a string when it does not, `Null` when empty.
    fn send(&self, method: &str, path: &str, body: Option<&str>) -> (u16, Value) {
        let url = format!("{}{path}", self.base);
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

    fn json(&self, method: &str, path: &str, body: &Value) -> (u16, Value) {
        self.send(method, path, Some(&body.to_string()))
    }

    /// Publishes `payload` into `pocket` under `key`, each segment percent-encoded.
    fn publish(&self, pocket: &str, key: &str, rank: i64, payload: &[u8]) -> (u16, Value) {
        let body = json!({"rank": rank, "payload": STANDARD.encode(payload)});
        let encoded_pocket = pocket.split('/').map(encode).collect::<Vec<_>>().join("/");
        let path = format!("/records/{encoded_pocket}/{}", encode(key));
        self.json("PUT", &path, &body)
    }

    fn pull(&self, consumer: &str, limit: i64) -> (u16, Value) {
        let path = format!("/consumers/{consumer}/pull");
        self.json("POST", &path, &json!({"limit": limit}))
    }

    fn lease(&self, consumer: &str) -> (u16, Value) {
        self.send("GET", &format!("/consumers/{consumer}/lease"), None)
    }

    /// `POST /leases/{lease}/{action}` with `body`.
    fn act(&self, lease: &str, action: &str, body: &Value) -> (u16, Value) {
        self.json("POST", &format!("/leases/{lease}/{action}"), body)
    }

    fn ack(&self, consumer: &str, lease: &str, pocket: &str, key: &str) -> (u16, Value) {
        let body = json!({"consumer_id": consumer, "pocket_key": pocket, "record_key": key});
        self.act(lease, "ack", &body)
    }

    fn nack(&self, consumer: &str, lease: &str, pocket: &str, key: &str) -> (u16, Value) {
        let body = json!({"consumer_id": consumer, "pocket_key": pocket, "record_key": key});
        self.act(lease, "nack", &body)
    }

    fn renew(&self, consumer: &str, lease: &str) -> (u16, Value) {
        self.act(lease, "renew", &json!({"consumer_id": consumer}))
    }

    fn release(&self, consumer: &str, lease: &str) -> (u16, Value) {
        self.act(lease, "release", &json!({"consumer_id": consumer}))
    }
}

/// `text` with every byte outside the URL's unreserved set percent-encoded.
fn encode(text: &str) -> String {
    text.bytes().fold(String::new(), |mut encoded, byte| {
        if byte.is_ascii_alphanumeric() || b"-._~".contains(&byte) {
            encoded.push(char::from(byte));
        } else {
            write!(encoded, "%{byte:02X}").unwrap();
        }
        encoded
    })
}

/// The `(record_key, rank, payload bytes)` of each record in a batch or lease.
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

fn record(key: &str, rank: i64, payload: &[u8]) -> (String, i64, Vec<u8>) {
    (key.to_owned(), rank, payload.to_vec())
}

/// Serves on port 0 while `drive` runs against it, then stops the server through
/// the stop channel and checks that it returned `Ok` in time.
async fn serve_while(drive: fn(&Client)) {
    serve_with_while(&[], drive).await;
}

/// [`serve_while`], with `flags` added to the server's command line.
async fn serve_with_while(flags: &[&str], drive: fn(&Client)) {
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

// scenario: S019
// obligation: rule-success.Supersede
// obligation: rule-success.DropStalePublish
fn large_ranks(client: &Client) {
    let (max, min) = (i64::MAX, i64::MIN);
    assert_eq!(
        client.publish("big", "k", min, b"min").1,
        json!({"outcome": "created"})
    );
    assert_eq!(
        client.publish("big", "k", min + 1, b"min+1").1,
        json!({"outcome": "superseded"})
    );
    assert_eq!(
        client.publish("big", "k", max, b"max").1,
        json!({"outcome": "superseded"})
    );
    assert_eq!(
        client.publish("big", "k", min, b"late").1,
        json!({"outcome": "stale"})
    );
    assert_eq!(
        client.publish("big", "j", max - 1, b"j1").1,
        json!({"outcome": "new_key"})
    );
    assert_eq!(
        client.publish("big", "j", max, b"j2").1,
        json!({"outcome": "superseded"})
    );
    assert_eq!(
        client.publish("big", "m", min, b"floor").1,
        json!({"outcome": "new_key"})
    );
    // The neighbours stay live until the pull, so the pull reads their exact ranks.
    assert_eq!(
        client.publish("big", "lo1", min + 1, b"lo1").1,
        json!({"outcome": "new_key"})
    );
    assert_eq!(
        client.publish("big", "hi1", max - 1, b"hi1").1,
        json!({"outcome": "new_key"})
    );
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(status, 200);
    assert_eq!(
        records(&batch),
        [
            record("k", max, b"max"),
            record("j", max, b"j2"),
            record("m", min, b"floor"),
            record("lo1", min + 1, b"lo1"),
            record("hi1", max - 1, b"hi1"),
        ]
    );
    let text = batch.to_string();
    assert!(text.contains("9223372036854775807"), "{batch}");
    assert!(text.contains("-9223372036854775808"), "{batch}");
    batch_endpoints(client);
}

/// The batch route accepts both endpoints too (S019's wire half on `POST /records`).
fn batch_endpoints(client: &Client) {
    let (max, min) = (i64::MAX, i64::MIN);
    let edges = client.send(
        "POST",
        "/records",
        Some(
            r#"{"records": [
                {"pocket_key": "edge", "record_key": "lo", "rank": -9223372036854775808, "payload": "bG8="},
                {"pocket_key": "edge", "record_key": "hi", "rank": 9223372036854775807, "payload": "aGk="}
            ]}"#,
        ),
    );
    assert_eq!(edges, (200, json!({"outcomes": ["created", "new_key"]})));
    let (status, batch) = client.pull("c2", 10);
    assert_eq!(status, 200);
    assert_eq!(
        records(&batch),
        [record("lo", min, b"lo"), record("hi", max, b"hi")]
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn large_ranks_keep_full_precision_across_supersede_and_stale() {
    serve_while(large_ranks).await;
}

// scenario: S020
// obligation: rule-success.PublishIntoNewPocket
// obligation: rule-success.PublishNewKey
fn round_trip(client: &Client) {
    let bytes: Vec<u8> = (0..=u8::MAX).collect();
    let (p, k1, k2) = (
        "tenant a/b ünïcode",
        "key with spaces and é?x#y",
        "k2 %2F+;",
    );
    assert_eq!(client.publish(p, k1, 1, &bytes).1["outcome"], "created");
    assert_eq!(client.publish(p, k2, 2, b"v2").1["outcome"], "new_key");
    let (status, batch) = client.pull("c1", 10);
    assert_eq!((status, &batch["pocket_key"]), (200, &json!(p)));
    assert_eq!(
        records(&batch),
        [record(k1, 1, &bytes), record(k2, 2, b"v2")]
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn payload_bytes_and_keys_round_trip_unchanged() {
    serve_while(round_trip).await;
}

// scenario: S028
// obligation: rule-success.PullClaimsFrontPocket
// obligation: guarantee.OldestFirst
fn limit_pages(client: &Client) {
    for (key, payload) in [("k1", b"1st"), ("k2", b"2nd"), ("k3", b"3rd")] {
        assert_eq!(client.publish("pk", key, 1, payload).0, 200);
    }
    let (status, first) = client.pull("c1", 2);
    assert_eq!(status, 200);
    assert_eq!(first["outcome"], json!("batch"));
    assert_eq!(
        records(&first),
        [record("k1", 1, b"1st"), record("k2", 1, b"2nd")]
    );
    let (_, second) = client.pull("c1", 2);
    assert_eq!(second["lease_id"], first["lease_id"], "the same lease");
    assert_eq!(records(&second), [record("k3", 1, b"3rd")]);
    let lease_id = first["lease_id"].as_str().unwrap();
    assert_eq!(lease_id.len(), 36, "{lease_id}");
    assert!(
        lease_id.parse::<libpachinko::LeaseId>().is_ok()
            && lease_id.as_bytes()[14] == b'7'
            && matches!(lease_id.as_bytes()[19], b'8' | b'9' | b'a' | b'b'),
        "UUIDv7 wire form: {lease_id}"
    );
    assert!(first["expires_at"].as_u64().unwrap() > 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_positive_limit_returns_at_most_that_many_oldest_first_and_later_pulls_continue() {
    serve_while(limit_pages).await;
}

// scenario: S031
// obligation: rule-success.PullClaimsNothing
fn limit_zero_no_lease(client: &Client) {
    assert_eq!(client.publish("pk", "k1", 1, b"x").0, 200);
    assert_eq!(
        client.pull("c1", 0),
        (200, json!({"outcome": "nothing_claimed"}))
    );
    assert_eq!(client.lease("c1"), (204, Value::Null));
    let (status, batch) = client.pull("c2", 1);
    assert_eq!((status, &batch["outcome"]), (200, &json!("batch")));
    assert_eq!(batch["pocket_key"], json!("pk"));
    assert_eq!(records(&batch), [record("k1", 1, b"x")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_over_http() {
    serve_while(limit_zero_no_lease).await;
}

/// A negative limit with no lease claims nothing over the wire as well. S032 pins it in
/// the library; this driver is untagged because S032 is not a wire scenario.
fn negative_limit_no_lease(client: &Client) {
    assert_eq!(client.publish("pk", "k1", 1, b"x").0, 200);
    for limit in [-1, i64::MIN] {
        assert_eq!(
            client.pull("c1", limit),
            (200, json!({"outcome": "nothing_claimed"})),
            "limit {limit}"
        );
        assert_eq!(client.lease("c1"), (204, Value::Null), "limit {limit}");
    }
    let (status, batch) = client.pull("c2", 1);
    assert_eq!((status, &batch["outcome"]), (200, &json!("batch")));
    assert_eq!(batch["pocket_key"], json!("pk"));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed_over_http() {
    serve_while(negative_limit_no_lease).await;
}

// scenario: S033
// obligation: rule-success.PullFindsNoPocket
fn no_pocket(client: &Client) {
    assert_eq!(
        client.pull("c1", 10),
        (200, json!({"outcome": "no_pocket"}))
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_pull_with_no_queued_pocket_returns_no_pocket_not_an_error() {
    serve_while(no_pocket).await;
}

/// The error code of a refusal, after checking its status and that it carries a
/// message.
fn refused(reply: (u16, Value), status: u16) -> String {
    let (got, body) = reply;
    assert_eq!(got, status, "{body}");
    assert!(
        body["message"]
            .as_str()
            .is_some_and(|message| !message.is_empty()),
        "{body}"
    );
    body["error"].as_str().unwrap().to_owned()
}

// obligation: guarantee.PublishRefusals
fn equal_rank_refused(client: &Client) {
    assert_eq!(client.send("GET", "/healthz", None), (200, json!("ok")));
    assert_eq!(client.lease("c1"), (204, Value::Null));
    assert_eq!(client.publish("pk", "k", 5, b"x").0, 200);
    let (status, body) = client.publish("pk", "k", 5, b"y");
    assert_eq!(refused((status, body.clone()), 409), "equal_rank");
    assert_eq!(
        body["message"],
        "rank 5 equals the stored rank of record \"k\" in pocket \"pk\"; a publish at the stored rank is \
        rejected and changes nothing",
        "an equal rank is rejected by decision: {body}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_equal_rank_publish_is_409_equal_rank_and_says_it_is_rejected() {
    serve_while(equal_rank_refused).await;
}

fn bad_requests(client: &Client) {
    let put = |body: &str| client.send("PUT", "/records/pk/k", Some(body));
    assert_eq!(refused(put("{not json"), 400), "bad_request");
    let not_base64 = json!({"rank": 1, "payload": "***"}).to_string();
    assert_eq!(refused(put(&not_base64), 400), "bad_request");
    let missing = json!({"payload": ""}).to_string();
    assert_eq!(refused(put(&missing), 400), "bad_request");
    let pull = |body: &str| client.send("POST", "/consumers/c1/pull", Some(body));
    assert_eq!(refused(pull("{}"), 400), "bad_request");
    assert_eq!(refused(pull(r#"{"limit": "ten"}"#), 400), "bad_request");
    assert_eq!(
        client.lease("c1"),
        (204, Value::Null),
        "nothing was claimed"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_request_that_cannot_be_read_is_bad_request() {
    serve_while(bad_requests).await;
}

/// The lease id a batch reply names.
fn lease_of(batch: &Value) -> String {
    batch["lease_id"].as_str().unwrap().to_owned()
}

/// A well-formed lease id no pull has handed out.
const UNKNOWN_LEASE: &str = "017f22e2-79b0-7cc3-98c4-dc0c0c07398f";

/// The lease read's records: `(record_key, mark)` for each, in order.
fn marks(client: &Client, consumer: &str) -> Vec<(String, String)> {
    let (status, lease) = client.lease(consumer);
    assert_eq!(status, 200, "{lease}");
    lease["records"]
        .as_array()
        .unwrap()
        .iter()
        .map(|record| {
            (
                record["record_key"].as_str().unwrap().to_owned(),
                record["mark"].as_str().unwrap().to_owned(),
            )
        })
        .collect()
}

fn marked(key: &str, mark: &str) -> (String, String) {
    (key.to_owned(), mark.to_owned())
}

// An ack marks the held record, which stays on the lease read, acked, until the
// lease ends; a second ack repeats the first and answers as it did.
// scenario: S040 (exercised over HTTP; the library test owns it)
// obligation: rule-success.AckMarksRecord
// obligation: rule-success.AckRepeats
fn ack_marks(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(status, 200);
    assert_eq!(
        batch["records"],
        json!([{"record_key": "k", "rank": 1, "payload": "dg=="}]),
        "a batch record carries no mark: the batch wire is unchanged"
    );
    let lease = lease_of(&batch);
    assert_eq!(
        client.lease("c1").1["records"],
        json!([{"record_key": "k", "rank": 1, "payload": "dg==", "mark": "unsettled"}]),
        "the lease read shows each held record's mark"
    );
    let first = client.ack("c1", &lease, "pk", "k");
    assert_eq!(first.0, 200, "{}", first.1);
    let first_expiry = client.lease("c1").1["expires_at"].as_u64().unwrap();
    assert_eq!(first, (200, json!({"expires_at": first_expiry})));
    let acked = json!([{"record_key": "k", "rank": 1, "payload": "dg==", "mark": "acked"}]);
    assert_eq!(client.lease("c1").1["records"], acked, "held until the end");
    // Step past the first ack's millisecond so a stale cached expiry would fail.
    std::thread::sleep(Duration::from_millis(5));
    let repeat = client.ack("c1", &lease, "pk", "k");
    assert_eq!(repeat.0, 200, "{}", repeat.1);
    let repeat_expiry = client.lease("c1").1["expires_at"].as_u64().unwrap();
    assert!(
        repeat_expiry > first_expiry,
        "the repeat advances expires_at: {first_expiry} -> {repeat_expiry}"
    );
    assert_eq!(
        repeat,
        (200, json!({"expires_at": repeat_expiry})),
        "a repeat answers as the first ack did"
    );
    assert_eq!(client.lease("c1").1["records"], acked);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_ack_marks_a_held_record_and_a_repeat_answers_the_same_over_http() {
    serve_while(ack_marks).await;
}

// A nack marks the held record: it is not redelivered under the lease, and it
// stays on the lease read, nacked; a second nack repeats the first.
// scenario: S047 (exercised over HTTP; the library test owns it)
// obligation: rule-success.NackMarksRecord
// obligation: rule-success.NackRepeats
fn nack_marks(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let lease = lease_of(&client.pull("c1", 10).1);
    assert_eq!(marks(client, "c1"), [marked("k", "unsettled")]);
    let first = client.nack("c1", &lease, "pk", "k");
    assert_eq!(first.0, 200, "{}", first.1);
    let first_expiry = client.lease("c1").1["expires_at"].as_u64().unwrap();
    assert_eq!(first, (200, json!({"expires_at": first_expiry})));
    let (status, again) = client.pull("c1", 10);
    assert_eq!((status, lease_of(&again)), (200, lease.clone()));
    assert_eq!(again["records"], json!([]), "no redelivery");
    let after_pull_expiry = client.lease("c1").1["expires_at"].as_u64().unwrap();
    assert_eq!(again["expires_at"].as_u64().unwrap(), after_pull_expiry);
    assert!(after_pull_expiry >= first_expiry);
    assert_eq!(marks(client, "c1"), [marked("k", "nacked")]);
    std::thread::sleep(Duration::from_millis(5));
    let repeat = client.nack("c1", &lease, "pk", "k");
    assert_eq!(repeat.0, 200, "{}", repeat.1);
    let repeat_expiry = client.lease("c1").1["expires_at"].as_u64().unwrap();
    assert!(
        repeat_expiry > after_pull_expiry,
        "the repeat advances expires_at: {after_pull_expiry} -> {repeat_expiry}"
    );
    assert_eq!(
        repeat,
        (200, json!({"expires_at": repeat_expiry})),
        "a repeat answers as the first nack did"
    );
    assert_eq!(marks(client, "c1"), [marked("k", "nacked")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_nack_marks_a_held_record_without_redelivery_over_http() {
    serve_while(nack_marks).await;
}

// Under the caller's own active lease, an unheld key is refused 404
// `record_not_held`, and a mark never changes: an ack of a nacked record and a
// nack of an acked one are refused 409 `mark_conflict`; each refusal changes
// nothing, not even the lease's expiry. The first marks are checked by status
// only, so that this test fails on the refusal and S040 and S047 own the reply body.
// obligation: rule-failure.AckMarksRecord.7
// obligation: rule-failure.AckRepeats.7
// obligation: rule-failure.NackMarksRecord.7
// obligation: rule-failure.NackRepeats.7
// obligation: guarantee.LeaseActionRefusals
fn changed_mark_refused(client: &Client) {
    for key in ["k1", "k2"] {
        assert_eq!(client.publish("pk", key, 1, key.as_bytes()).0, 200);
    }
    let lease = lease_of(&client.pull("c1", 10).1);
    assert_eq!(client.nack("c1", &lease, "pk", "k1").0, 200);
    assert_eq!(client.ack("c1", &lease, "pk", "k2").0, 200);
    let (status, before) = client.lease("c1");
    assert_eq!(status, 200, "{before}");
    // The server reads a real millisecond clock: step past the marks' millisecond,
    // so a refusal that extended the lease would show.
    std::thread::sleep(Duration::from_millis(5));
    for (reply, status, code) in [
        (
            client.ack("c1", &lease, "pk", "absent"),
            404,
            "record_not_held",
        ),
        (
            client.nack("c1", &lease, "pk", "absent"),
            404,
            "record_not_held",
        ),
        (client.ack("c1", &lease, "pk", "k1"), 409, "mark_conflict"),
        (client.nack("c1", &lease, "pk", "k2"), 409, "mark_conflict"),
    ] {
        assert_eq!(refused(reply, status), code);
    }
    assert_eq!(
        client.lease("c1"),
        (200, before),
        "the refusals change nothing"
    );
    assert_eq!(
        marks(client, "c1"),
        [marked("k1", "nacked"), marked("k2", "acked")]
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_changed_mark_is_refused_as_mark_conflict_and_changes_nothing_over_http() {
    serve_while(changed_mark_refused).await;
}

// scenario: S050 (exercised over HTTP; the library test owns it)
// obligation: rule-success.Renew
fn renew_extends(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let batch = client.pull("c1", 10).1;
    let lease = lease_of(&batch);
    // The server reads a real millisecond clock: step past the pull's millisecond.
    std::thread::sleep(Duration::from_millis(5));
    let (status, renewed) = client.renew("c1", &lease);
    assert_eq!(status, 200);
    let expires_at = renewed["expires_at"].as_u64().unwrap();
    assert!(
        expires_at > batch["expires_at"].as_u64().unwrap(),
        "renew extends the lease"
    );
    assert_eq!(client.lease("c1").1["expires_at"], json!(expires_at));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_renew_answers_the_new_expiry_over_http() {
    serve_while(renew_extends).await;
}

// scenario: S053 (exercised over HTTP; the library test owns it)
// obligation: rule-success.ReleaseRequeuesPocket
// obligation: rule-success.ReleaseIdlesEmptyPocket
fn release_requeues(client: &Client) {
    for (pocket, key) in [("a", "a1"), ("a", "a2"), ("b", "b1")] {
        assert_eq!(client.publish(pocket, key, 1, key.as_bytes()).0, 200);
    }
    let lease = lease_of(&client.pull("c1", 10).1);
    assert_eq!(client.ack("c1", &lease, "a", "a1").0, 200);
    assert_eq!(
        client.release("c1", &lease),
        (200, json!({"pocket": "queued", "lease_id": lease}))
    );
    assert_eq!(client.lease("c1"), (204, Value::Null));
    let (_, next) = client.pull("c1", 10);
    assert_eq!(next["pocket_key"], json!("b"));
    let b = lease_of(&next);
    assert_eq!(client.ack("c1", &b, "b", "b1").0, 200);
    assert_eq!(
        client.release("c1", &b),
        (200, json!({"pocket": "idle", "lease_id": b}))
    );
    let (_, again) = client.pull("c1", 10);
    assert_eq!(again["pocket_key"], json!("a"));
    assert_eq!(records(&again), [record("a2", 1, b"a2")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_release_requeues_or_idles_the_pocket_over_http() {
    serve_while(release_requeues).await;
}

// scenario: S068 (exercised over HTTP; the library test owns it)
// obligation: guarantee.ActionsNameTheirLease
// obligation: guarantee.LeaseActionRefusals
fn old_lease_fenced(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v1").0, 200);
    let old = lease_of(&client.pull("c1", 10).1);
    assert_eq!(client.release("c1", &old).0, 200);
    let new = lease_of(&client.pull("c1", 10).1);
    assert_ne!(new, old);
    assert_eq!(
        refused(client.ack("c1", &old, "pk", "k"), 409),
        "lease_not_active"
    );
    assert_eq!(
        refused(client.nack("c1", &old, "pk", "k"), 409),
        "lease_not_active"
    );
    assert_eq!(refused(client.renew("c1", &old), 409), "lease_not_active");
    assert_eq!(refused(client.release("c1", &old), 409), "lease_not_active");
    assert_eq!(
        refused(client.ack("c2", &new, "pk", "k"), 403),
        "lease_not_yours"
    );
    let acked = client.ack("c1", &new, "pk", "k");
    assert_eq!(
        acked,
        (
            200,
            json!({"expires_at": client.lease("c1").1["expires_at"]})
        )
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_old_lease_is_refused_after_the_pocket_is_claimed_again_over_http() {
    serve_while(old_lease_fenced).await;
}

/// A reply's status and its error code, `Null` where it carries none.
fn answer((status, mut body): (u16, Value)) -> (u16, Value) {
    let code = body.get_mut("error").map_or(Value::Null, Value::take);
    (status, code)
}

// A consumer id is accepted on first use: nothing registers it, and the first pull
// it sends claims a pocket.
// scenario: S094 (exercised over HTTP; the library test owns it)
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
fn first_use_claims(client: &Client) {
    assert_eq!(
        client.publish("pk", "k", 1, b"v"),
        (200, json!({"outcome": "created"}))
    );
    let (status, batch) = client.pull("stranger", 10);
    assert_eq!(
        (status, &batch["outcome"], &batch["pocket_key"]),
        (200, &json!("batch"), &json!("pk")),
        "the first pull an id sends claims: {batch}"
    );
    assert_eq!(records(&batch), [record("k", 1, b"v")]);
    let (status, lease) = client.lease("stranger");
    assert_eq!(
        (
            status,
            &lease["lease_id"],
            &lease["pocket_key"],
            &lease["expires_at"]
        ),
        (200, &batch["lease_id"], &json!("pk"), &batch["expires_at"]),
        "the lease is the id's: {lease}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_pull_by_a_consumer_id_never_seen_before_claims_a_pocket_over_http() {
    serve_while(first_use_claims).await;
}

// Two callers that send one consumer id share one lease, and nothing detects it:
// the second caller's pull is a pull within the first's lease and extends it, either
// acks what the other was handed, and a release by one ends the lease for both.
// scenario: S095 (exercised over HTTP; the library test owns it)
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
// obligation: invariant.OneActiveLeasePerConsumer
fn shared_id(client: &Client) {
    let other = client.another();
    for (pocket, key) in [("a", "a1"), ("a", "a2"), ("b", "b1")] {
        assert_eq!(client.publish(pocket, key, 1, key.as_bytes()).0, 200);
    }
    let (status, first) = client.pull("shared", 1);
    assert_eq!(
        (status, &first["pocket_key"]),
        (200, &json!("a")),
        "the first pull an id sends claims a pocket: {first}"
    );
    assert_eq!(records(&first), [record("a1", 1, b"a1")]);
    // The server reads a real millisecond clock: step past the first pull's
    // millisecond, so a second pull that left the lease's expiry alone would show.
    std::thread::sleep(Duration::from_millis(5));
    let (status, second) = other.pull("shared", 1);
    assert_eq!(
        (status, &second["lease_id"], &second["pocket_key"]),
        (200, &first["lease_id"], &json!("a")),
        "the second caller is handed its batch under the first's lease: {second}"
    );
    assert_eq!(records(&second), [record("a2", 1, b"a2")]);
    assert!(
        second["expires_at"].as_u64().unwrap() > first["expires_at"].as_u64().unwrap(),
        "the second caller's pull extends the lease: {first} then {second}"
    );
    assert_eq!(
        client.lease("shared").1["expires_at"],
        second["expires_at"],
        "the lease both callers read expires when the second pull said"
    );
    let lease = lease_of(&first);
    assert_eq!(
        other.ack("shared", &lease, "a", "a1"),
        (
            200,
            json!({"expires_at": client.lease("shared").1["expires_at"]})
        ),
        "either caller acks what the other was handed"
    );
    assert_eq!(
        client.release("shared", &lease),
        (200, json!({"pocket": "queued", "lease_id": lease}))
    );
    let after = vec![
        answer(other.ack("shared", &lease, "a", "a2")),
        answer(other.nack("shared", &lease, "a", "a2")),
        answer(other.renew("shared", &lease)),
        answer(other.release("shared", &lease)),
    ];
    assert_eq!(
        after,
        vec![(409, json!("lease_not_active")); 4],
        "the release by one caller ended the lease for the other"
    );
    assert_eq!(other.lease("shared"), (204, Value::Null));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn two_callers_with_one_consumer_id_share_one_lease_over_http() {
    serve_while(shared_id).await;
}

// The lease read refuses no consumer id: one never sent before holds no lease, on
// an empty queue and beside another id's lease alike.
// scenario: S096 (exercised over HTTP; the library test owns it)
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
// obligation: surface-exposure.Consuming
fn first_use_lease_read(client: &Client) {
    assert_eq!(client.lease("stranger"), (204, Value::Null));
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    assert_eq!(client.pull("c1", 10).0, 200);
    assert_eq!(
        client.lease("stranger"),
        (204, Value::Null),
        "another id's lease is not the stranger's"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn the_lease_read_by_a_consumer_id_never_seen_before_answers_204() {
    serve_while(first_use_lease_read).await;
}

// A lease action by a consumer id never sent before gets no check of its own: the
// lease checks answer it, 409 `lease_not_active` for a lease that is not active and
// 403 `lease_not_yours` for another id's active lease, and the refusals change
// nothing, not even that lease's expiry.
// scenario: S097 (exercised over HTTP; the library test owns it)
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
// obligation: guarantee.ActionsNameTheirLease
// obligation: guarantee.LeaseActionRefusals
fn first_use_lease_actions(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let theirs = lease_of(&client.pull("c1", 10).1);
    let before = client.lease("c1");
    assert_eq!(before.0, 200, "{before:?}");
    // The server reads a real millisecond clock: step past the pull's millisecond,
    // so a refusal that extended the lease would show.
    std::thread::sleep(Duration::from_millis(5));
    let mut answers = Vec::new();
    for lease in [UNKNOWN_LEASE, theirs.as_str()] {
        answers.push(answer(client.ack("stranger", lease, "pk", "k")));
        answers.push(answer(client.ack("stranger", lease, "pk", "absent")));
        answers.push(answer(client.nack("stranger", lease, "pk", "k")));
        answers.push(answer(client.nack("stranger", lease, "pk", "absent")));
        answers.push(answer(client.renew("stranger", lease)));
        answers.push(answer(client.release("stranger", lease)));
    }
    let expected = [
        vec![(409, json!("lease_not_active")); 6],
        vec![(403, json!("lease_not_yours")); 6],
    ]
    .concat();
    assert_eq!(answers, expected, "ack, nack (held/absent), renew, release");
    assert_eq!(client.lease("c1"), before, "the refusals change nothing");
    assert_eq!(client.lease("stranger"), (204, Value::Null));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn each_lease_action_by_a_consumer_id_never_seen_before_is_answered_by_the_lease_refusals() {
    serve_while(first_use_lease_actions).await;
}

// A consumer holding its own active lease sends a well-formed lease id never
// issued across every lease route, including ack and nack on both a held key and
// an unheld key: every request is refused 409 `lease_not_active`, and the
// consumer's own lease and held record stay unchanged after each request.
// scenario: S115 (exercised over HTTP; the library test owns it)
// obligation: guarantee.LeaseActionRefusals
fn never_issued_lease_id(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    assert_ne!(lease_of(&client.pull("c1", 10).1), UNKNOWN_LEASE);
    let before = client.lease("c1");
    assert_eq!(before.0, 200, "{before:?}");
    // Step past the pull's millisecond so a request that extended the lease would show.
    std::thread::sleep(Duration::from_millis(5));
    let refused_alone = |reply| {
        assert_eq!(refused(reply, 409), "lease_not_active");
        assert_eq!(client.lease("c1"), before, "the refusal changes nothing");
    };
    refused_alone(client.ack("c1", UNKNOWN_LEASE, "pk", "k"));
    refused_alone(client.ack("c1", UNKNOWN_LEASE, "pk", "absent"));
    refused_alone(client.nack("c1", UNKNOWN_LEASE, "pk", "k"));
    refused_alone(client.nack("c1", UNKNOWN_LEASE, "pk", "absent"));
    refused_alone(client.renew("c1", UNKNOWN_LEASE));
    refused_alone(client.release("c1", UNKNOWN_LEASE));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_over_http() {
    serve_while(never_issued_lease_id).await;
}

/// Asserts `reply` is the refusal `status` with code `code`, its message
/// containing `says`.
fn assert_refused(reply: &(u16, Value), status: u16, code: &str, says: &str) {
    assert_eq!(
        (reply.0, &reply.1["error"]),
        (status, &json!(code)),
        "{reply:?}"
    );
    let message = reply.1["message"].as_str().unwrap();
    assert!(message.contains(says), "{message:?} lacks {says:?}");
}

// A publish names no publisher, and every request body refuses any field its route
// does not read (T54): a publish that still sends `publisher_id` answers 400
// `bad_request` naming the field, and nothing lands.
fn publish_unknown_field(client: &Client) {
    let reply = client.json(
        "PUT",
        "/records/pk/k",
        &json!({"publisher_id": "nobody", "rank": 1, "payload": "dg=="}),
    );
    assert_refused(&reply, 400, "bad_request", "unknown field `publisher_id`");
    assert_eq!(
        client.pull("c1", 10),
        (200, json!({"outcome": "no_pocket"})),
        "nothing landed"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_publish_with_an_unknown_field_is_bad_request_and_lands_nothing() {
    serve_while(publish_unknown_field).await;
}

// A pull body with a field the route does not read answers 400 `bad_request`
// naming the field and claims nothing (T54).
fn pull_unknown_field(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let reply = client.json(
        "POST",
        "/consumers/c1/pull",
        &json!({"limit": 10, "extra": true}),
    );
    assert_refused(&reply, 400, "bad_request", "unknown field `extra`");
    assert_eq!(client.lease("c1"), (204, Value::Null), "nothing claimed");
    let (status, batch) = client.pull("c2", 10);
    assert_eq!((status, &batch["pocket_key"]), (200, &json!("pk")));
    assert_eq!(records(&batch), [record("k", 1, b"v")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_pull_with_an_unknown_field_is_bad_request_and_claims_nothing() {
    serve_while(pull_unknown_field).await;
}

/// Publishes one record, claims it under `c1`, steps past the pull's millisecond,
/// sends `body` to `POST /leases/{lease}/{action}`, and checks that it answers 400
/// `bad_request` naming `extra` without changing the lease or its held record.
fn lease_action_unknown_field(client: &Client, action: &str, body: &Value) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let lease = lease_of(&client.pull("c1", 10).1);
    let before = client.lease("c1");
    assert_eq!(before.0, 200, "{before:?}");
    // The server reads a real millisecond clock: step past the pull's millisecond,
    // so a request that extended the lease would show.
    std::thread::sleep(Duration::from_millis(5));
    assert_refused(
        &client.act(&lease, action, body),
        400,
        "bad_request",
        "unknown field `extra`",
    );
    assert_eq!(client.lease("c1"), before, "the refusal changes nothing");
}

fn ack_unknown_field(client: &Client) {
    lease_action_unknown_field(
        client,
        "ack",
        &json!({"consumer_id": "c1", "pocket_key": "pk", "record_key": "k", "extra": 1}),
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_ack_with_an_unknown_field_is_bad_request_and_changes_nothing() {
    serve_while(ack_unknown_field).await;
}

fn nack_unknown_field(client: &Client) {
    lease_action_unknown_field(
        client,
        "nack",
        &json!({"consumer_id": "c1", "pocket_key": "pk", "record_key": "k", "extra": 1}),
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_nack_with_an_unknown_field_is_bad_request_and_changes_nothing() {
    serve_while(nack_unknown_field).await;
}

fn renew_unknown_field(client: &Client) {
    lease_action_unknown_field(client, "renew", &json!({"consumer_id": "c1", "extra": 1}));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_renew_with_an_unknown_field_is_bad_request_and_changes_nothing() {
    serve_while(renew_unknown_field).await;
}

fn release_unknown_field(client: &Client) {
    lease_action_unknown_field(client, "release", &json!({"consumer_id": "c1", "extra": 1}));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_release_with_an_unknown_field_is_bad_request_and_changes_nothing() {
    serve_while(release_unknown_field).await;
}

// The join routes are gone (T45): a client that still joins is answered as for any
// path the router does not know, 404 with no body.
fn join_routes_gone(client: &Client) {
    let joins = [
        client.send("POST", "/publishers/p1", None),
        client.send("POST", "/consumers/c1", None),
    ];
    assert_eq!(joins, [(404, Value::Null), (404, Value::Null)]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn the_join_routes_no_longer_exist() {
    serve_while(join_routes_gone).await;
}

fn malformed_lease_ids(client: &Client) {
    let upper = UNKNOWN_LEASE.to_uppercase();
    for lease in [
        "xyz",
        &upper,
        "017f22e2-79b0-7CC3-98c4-dc0c0c07398f",
        "017f22e279b07cc398c4dc0c0c07398f",
        "017f22e-279b0-7cc3-98c4-dc0c0c07398f",
        "017f22e2-79b0-7cc3-98c4-dc0c0c07398",
        "017f22e2-79b0-7cc3-98c4-dc0c0c07398f0",
        "017f22e2-79b0-7cc3-98c4-dc0c0c07398g",
    ] {
        for reply in [
            client.renew("c1", lease),
            client.ack("nobody", lease, "pk", "k"),
            client.nack("nobody", lease, "pk", "k"),
            client.release("nobody", lease),
        ] {
            assert_eq!(refused(reply, 400), "bad_request", "{lease}");
        }
    }
    // Wire row 8: a well-formed lease id whose version is not 7 is looked up and
    // answered 409 `lease_not_active` on every lease route.
    let non_v7 = "01234567-89ab-4def-8123-456789abcdef";
    for reply in [
        client.ack("c1", non_v7, "pk", "k"),
        client.nack("c1", non_v7, "pk", "k"),
        client.renew("c1", non_v7),
        client.release("c1", non_v7),
    ] {
        assert_eq!(refused(reply, 409), "lease_not_active", "{non_v7}");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_malformed_lease_id_is_bad_request() {
    serve_while(malformed_lease_ids).await;
}

/// Polls `GET /readyz` until it answers 204, failing on a deadline or on any
/// answer but 503 `not_ready` `starting` before it.
fn wait_until_ready(client: &Client) {
    let deadline = Instant::now() + REQUEST_BOUND;
    loop {
        match client.send("GET", "/readyz", None) {
            (204, Value::Null) => return,
            (503, body) => assert_eq!(body, json!({"error": "not_ready", "message": "starting"})),
            other => panic!("readyz answered {other:?}"),
        }
        assert!(Instant::now() < deadline, "never ready");
        std::thread::sleep(Duration::from_millis(5));
    }
}

fn ready_then_publish(client: &Client) {
    wait_until_ready(client);
    assert_eq!(client.send("GET", "/readyz", None), (204, Value::Null));
    // The positive control for the request timeout: under the default bound a
    // publish answers as it always has.
    assert_eq!(
        client.publish("pk", "k", 1, b"x"),
        (200, json!({"outcome": "created"}))
    );
    assert_eq!(client.send("GET", "/healthz", None), (200, json!("ok")));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn readyz_answers_204_while_serving_and_a_publish_answers_under_the_default_timeout() {
    serve_while(ready_then_publish).await;
}

/// Polls `GET /consumers/{consumer}/lease` until it answers 204: the sweep has
/// lapsed the consumer's lease and decided its pocket. An answer other than that
/// 204 and the 200 of a lease still active fails as itself, and so does one read
/// after the deadline, the 204 included.
fn wait_for_lapse(client: &Client, consumer: &str) {
    let deadline = Instant::now() + REQUEST_BOUND;
    loop {
        let lapsed = match client.lease(consumer) {
            (204, Value::Null) => true,
            (200, _) => false,
            other => panic!("the lease read answered {other:?}"),
        };
        let in_time = Instant::now() < deadline;
        if lapsed {
            assert!(in_time, "the lease lapsed, but after the deadline");
            return;
        }
        assert!(in_time, "the lease never lapsed");
        std::thread::sleep(Duration::from_millis(5));
    }
}

// The sweep lapses a lease nobody renews: the consumer's lease view turns 204
// within the deadline, which is the assertion, and a second consumer receives the
// record. No elapsed-time bound is asserted.
// obligation: guarantee.ExpiryRecoversWithinTtl
fn lapse_over_http(client: &Client) {
    assert_eq!(client.publish("pk", "k", 1, b"v").0, 200);
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(status, 200);
    assert_eq!(records(&batch), [record("k", 1, b"v")]);
    wait_for_lapse(client, "c1");
    let (status, batch) = client.pull("c2", 10);
    assert_eq!(status, 200);
    assert_eq!(batch["pocket_key"], json!("pk"));
    assert_eq!(records(&batch), [record("k", 1, b"v")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_lease_nobody_renews_lapses_and_its_record_goes_to_another_consumer() {
    serve_with_while(
        &["--lease-ttl-ms", "50", "--sweep-ms", "10"],
        lapse_over_http,
    )
    .await;
}

/// The flags of the two expiry-count tests: a pocket parks at its second lapse
/// with no ack, nack, release or revive since its first. The one real-time race the
/// tests run is the lease's: the ack or nack must be applied before the sweep
/// applies the lapse of the lease it names, which is no sooner than
/// `--lease-ttl-ms` after the pull before it. One that loses is refused
/// `lease_not_active` and the test fails, with no defect in the queue; one
/// applied past that time but ahead of the lapse succeeds, as the rules allow.
/// The lease is long so that only a stall of its length loses, and each test
/// waits it out twice.
const PARK_AT_TWO: [&str; 6] = [
    "--max-consecutive-expiries",
    "2",
    "--lease-ttl-ms",
    "1000",
    "--sweep-ms",
    "10",
];

/// Publishes `k1` and `k2` into `pk`, lets `c1`'s lease on it lapse
/// and claims it again: the pocket has lapsed once, and the lease id returned is
/// the second lease's, with both records held under it.
fn claimed_after_one_lapse(client: &Client) -> String {
    for key in ["k1", "k2"] {
        assert_eq!(client.publish("pk", key, 1, key.as_bytes()).0, 200);
    }
    let both = [record("k1", 1, b"k1"), record("k2", 1, b"k2")];
    let (status, first) = client.pull("c1", 10);
    assert_eq!(status, 200);
    assert_eq!(records(&first), both);
    wait_for_lapse(client, "c1");
    let (status, second) = client.pull("c1", 10);
    assert_eq!(status, 200);
    assert_eq!(records(&second), both);
    assert_ne!(lease_of(&second), lease_of(&first), "a new lease");
    lease_of(&second)
}

// An ack between two lapses resets the pocket's expiry count: at a limit of 2
// the second lapse leaves the pocket queued, where a count left at 1 would park
// it, so the next pull claims it again and receives the record the ack left.
// scenario: S077 (exercised over HTTP; the library test owns it)
// obligation: rule-success.AckMarksRecord
// obligation: rule-success.LeaseExpiryKeepsPocketAtFront
fn ack_resets_count(client: &Client) {
    let lease = claimed_after_one_lapse(client);
    assert_eq!(
        client.ack("c1", &lease, "pk", "k1"),
        (
            200,
            json!({"expires_at": client.lease("c1").1["expires_at"]})
        )
    );
    wait_for_lapse(client, "c1");
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(
        (status, &batch["pocket_key"]),
        (200, &json!("pk")),
        "the pocket is still queued after its second lapse: {batch}"
    );
    assert_ne!(lease_of(&batch), lease, "a third lease");
    assert_eq!(records(&batch), [record("k2", 1, b"k2")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn an_ack_resets_the_expiry_count_over_http() {
    serve_with_while(&PARK_AT_TWO, ack_resets_count).await;
}

// A nack between two lapses resets the pocket's expiry count, as an ack does: at
// a limit of 2 the second lapse leaves the pocket queued, where a count left at
// 1 would park it, so the next pull claims it again and receives the record the
// nack left. The nack is checked by status only, so that this test fails on the
// reset and S047 owns the reply body.
// scenario: S064 (exercised over HTTP; the library test owns it)
// obligation: rule-success.NackMarksRecord
// obligation: rule-success.LeaseExpiryKeepsPocketAtFront
fn nack_resets_count(client: &Client) {
    let lease = claimed_after_one_lapse(client);
    assert_eq!(client.nack("c1", &lease, "pk", "k1").0, 200);
    wait_for_lapse(client, "c1");
    let (status, batch) = client.pull("c1", 10);
    assert_eq!(
        (status, &batch["pocket_key"]),
        (200, &json!("pk")),
        "the pocket is still queued after its second lapse: {batch}"
    );
    assert_ne!(lease_of(&batch), lease, "a third lease");
    assert_eq!(records(&batch), [record("k2", 1, b"k2")]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_nack_resets_the_expiry_count_over_http() {
    serve_with_while(&PARK_AT_TWO, nack_resets_count).await;
}
