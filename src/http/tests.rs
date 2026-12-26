//! The wire, route by route: each status, each reply's whole body.

use axum::body::to_bytes;
use axum::http::header::CONTENT_TYPE;
use tower::ServiceExt;

use super::*;
use crate::queue::Config;

const MAX_BODY_BYTES: usize = 1_000;
const NO_LEASE: &str = "00000000-0000-4000-8000-000000000001";

struct Wire(Router);

impl Wire {
    fn new() -> Self {
        let queue = Queue::start(Config::default()).unwrap();
        Self(router(Arc::new(queue), MAX_BODY_BYTES))
    }

    /// Sends a request and returns its status and body. An empty body is `null`.
    async fn send(&self, request: Request) -> (u16, Value) {
        let response = self.0.clone().oneshot(request).await.unwrap();
        let status = response.status().as_u16();
        let body = to_bytes(response.into_body(), usize::MAX).await.unwrap();
        if body.is_empty() {
            return (status, Value::Null);
        }
        (status, serde_json::from_slice(&body).unwrap())
    }

    async fn get(&self, path: &str) -> (u16, Value) {
        self.send(Request::get(path).body(().into()).unwrap()).await
    }

    async fn send_text(&self, method: &str, path: &str, body: String) -> (u16, Value) {
        let request = Request::builder()
            .method(method)
            .uri(path)
            .header(CONTENT_TYPE, "application/json")
            .body(body.into());
        self.send(request.unwrap()).await
    }

    async fn post(&self, path: &str, body: Value) -> (u16, Value) {
        self.send_text("POST", path, body.to_string()).await
    }

    async fn put(&self, path: &str, body: Value) -> (u16, Value) {
        self.send_text("PUT", path, body.to_string()).await
    }

    /// Publishes a record at rank 1 with the payload `hello`.
    async fn publish(&self, name: &str) -> (u16, Value) {
        let body = json!({"rank": 1, "payload": "aGVsbG8="});
        self.put(&format!("/records/{name}"), body).await
    }

    /// Pulls a batch as `c1` and returns it.
    async fn pull(&self, limit: i64) -> Value {
        let body = json!({ "limit": limit });
        let (status, batch) = self.post("/consumers/c1/pull", body).await;
        assert_eq!(status, 200);
        batch
    }

    /// Asserts that a request is refused with 400 `bad_request` and a message.
    async fn assert_bad(&self, method: &str, path: &str, body: &str, says: &str) {
        let (status, answer) = self.send_text(method, path, body.to_owned()).await;
        assert_eq!(
            (status, &answer["error"]),
            (400, &json!("bad_request")),
            "{path} {body}"
        );
        let message = answer["message"].as_str().unwrap();
        assert!(message.contains(says), "{message:?} does not say {says:?}");
    }
}

fn error(code: &str, message: &str) -> Value {
    json!({"error": code, "message": message})
}

#[tokio::test]
async fn the_probes_answer() {
    let wire = Wire::new();
    let request: Request = Request::get("/healthz").body(().into()).unwrap();
    let response = wire.0.clone().oneshot(request).await.unwrap();
    assert_eq!(response.status(), StatusCode::OK);
    let body = to_bytes(response.into_body(), usize::MAX).await.unwrap();
    assert_eq!(body, "ok");
    assert_eq!(wire.get("/readyz").await, (204, Value::Null));
}

#[tokio::test]
async fn a_publish_answers_its_outcome_or_equal_rank() {
    let wire = Wire::new();
    for (name, rank, outcome) in [
        ("a/k1", 2, "created"),
        ("a/k2", i64::MIN, "new_key"),
        ("a/k1", i64::MAX, "superseded"),
        ("a/k1", 1, "stale"),
    ] {
        let body = json!({"rank": rank, "payload": ""});
        let answer = wire.put(&format!("/records/{name}"), body).await;
        assert_eq!(answer, (200, json!({ "outcome": outcome })));
    }
    wire.publish("a/b/k1").await;
    let message = "rank 1 equals the stored rank of record \"k1\" in pocket \"a/b\"; a publish at \
                   the stored rank is rejected and changes nothing";
    let refused = (409, error("equal_rank", message));
    assert_eq!(wire.publish("a/b/k1").await, refused);
}

#[tokio::test]
async fn a_publish_body_is_checked_before_its_path() {
    let wire = Wire::new();
    for (body, says) in [
        (r#"{"rank": 9223372036854775808, "payload": ""}"#, "rank"),
        (r#"{"rank": 1.5, "payload": ""}"#, "rank"),
        (r#"{"rank": 1e3, "payload": ""}"#, "rank"),
        (r#"{"rank": -0, "payload": ""}"#, "rank"),
        (r#"{"rank": "1", "payload": ""}"#, "rank"),
        (r#"{"rank": 1}"#, "missing field `payload`"),
        (
            r#"{"rank": 1, "payload": "", "publisher_id": "p"}"#,
            "`publisher_id`",
        ),
        (r#"[1, ""]"#, "a JSON object"),
        ("null", "a JSON object"),
        ("{", "JSON"),
    ] {
        wire.assert_bad("PUT", "/records/", body, says).await;
    }
    let valid = r#"{"rank": 1, "payload": "?"}"#;
    let says = "the path names no record";
    wire.assert_bad("PUT", "/records/", valid, says).await;
    wire.assert_bad("PUT", "/records/a/k", valid, "payload is not base64")
        .await;
    assert_eq!(wire.publish("a/k").await.1, json!({"outcome": "created"}));

    let bare = Request::put("/records").body(().into()).unwrap();
    assert_eq!(wire.send(bare).await.0, 405);
}

#[tokio::test]
async fn a_content_type_that_is_not_json_is_bad_but_a_long_body_is_too_large_first() {
    let wire = Wire::new();
    let put = |bytes: usize| Request::put("/records/a/k").body("x".repeat(bytes).into());
    let (status, answer) = wire.send(put(MAX_BODY_BYTES).unwrap()).await;
    assert_eq!((status, &answer["error"]), (400, &json!("bad_request")));

    let message = "the request body is over the limit (--max-body-bytes)";
    let too_large = (413, error("body_too_large", message));
    assert_eq!(wire.send(put(MAX_BODY_BYTES + 1).unwrap()).await, too_large);
}

#[test]
fn a_path_names_a_record_by_its_literal_slashes() {
    for (path, pocket_key, record_key) in [
        ("/records/a/k", "a", "k"),
        ("/records/a/b/c/k", "a/b/c", "k"),
        ("/records/a/k%252F", "a", "k%2F"),
        ("/records/a/k%25GG", "a", "k%GG"),
        ("/records/a+b;1/k%3Fx%23y", "a+b;1", "k?x#y"),
        (
            "/records/.hidden/%C3%BCn%20i/r.pdf",
            ".hidden/ün i",
            "r.pdf",
        ),
        ("/records/records/k", "records", "k"),
    ] {
        let expected = RecordName::new(pocket_key.to_owned(), record_key.to_owned());
        assert_eq!(record_name(path).ok(), expected.ok(), "{path}");
    }
}

#[tokio::test]
async fn a_path_that_names_no_valid_record_is_bad() {
    let wire = Wire::new();
    for (name, says) in [
        ("only", "names no record"),
        ("/a/k", "invalid record name"),
        ("a//k", "invalid record name"),
        ("a/k/", "invalid record name"),
        ("a/../k", "invalid record name"),
        ("a/%2E%2e", "invalid record name"),
        (
            "a/k%00",
            "invalid record name (pocket \"a\", record \"k\\0\")",
        ),
        ("a%2Fb/k", "%2F"),
        ("a/b%2fc", "%2F"),
        ("a/%", "malformed percent-encoding"),
        ("a/%2", "malformed percent-encoding"),
        ("a/k%GG", "malformed percent-encoding"),
        ("a/%+1", "malformed percent-encoding"),
        ("a/%FF", "UTF-8"),
        ("a/%C0%AF", "UTF-8"),
    ] {
        let path = format!("/records/{name}");
        let body = r#"{"rank": 1, "payload": ""}"#;
        wire.assert_bad("PUT", &path, body, says).await;
    }
}

#[tokio::test]
async fn a_batch_publishes_its_rows_in_order_and_answers_one_outcome_each() {
    let wire = Wire::new();
    let row = |pocket_key: &str, record_key: &str, rank: i64| json!({"pocket_key": pocket_key, "record_key": record_key, "rank": rank, "payload": ""});
    let records = json!([
        row("a", "k1", 2),
        row("a", "k1", 2),
        row("a", "x%2Fy", 1),
        row("a", "k1", 3),
        row("a", "k1", 1)
    ]);
    let answer = wire.post("/records", json!({ "records": records })).await;
    let outcomes = json!(["created", "equal_rank", "new_key", "superseded", "stale"]);
    assert_eq!(answer, (200, json!({ "outcomes": outcomes })));
}

#[tokio::test]
async fn a_batch_with_one_bad_row_applies_none() {
    let wire = Wire::new();
    let good = r#"{"pocket_key": "a", "record_key": "k", "rank": 1, "payload": ""}"#;
    let not_base64 = good.replace(r#""payload": """#, r#""payload": "?""#);
    let bad_name = good.replace(r#""k""#, r#""b/c""#);
    let bad_rank = good.replace(": 1,", ": 9223372036854775808,");
    let extra = good.replace('}', r#", "publisher_id": "p"}"#);
    for (rows, says) in [
        (String::new(), "records is empty"),
        (format!("{good}, 1"), "records[1]"),
        (format!(r#"{good}, ["a", "k", 1, ""]"#), "records[1]"),
        (format!("{good}, {extra}"), "records[1].publisher_id"),
        (format!("{good}, {bad_rank}"), "records[1].rank"),
        (
            format!("{good}, {not_base64}"),
            "row 2: payload is not base64",
        ),
        // Every name is checked before any payload.
        (
            format!("{not_base64}, {bad_name}"),
            "row 2: invalid record name",
        ),
    ] {
        let body = format!(r#"{{"records": [{rows}]}}"#);
        wire.assert_bad("POST", "/records", &body, says).await;
    }
    assert_eq!(wire.pull(1).await, json!({"outcome": "no_pocket"}));
}

#[tokio::test]
async fn a_pull_answers_a_batch_no_pocket_or_nothing_claimed() {
    let wire = Wire::new();
    assert_eq!(wire.pull(1).await, json!({"outcome": "no_pocket"}));
    wire.publish("tenant/a/k1").await;
    assert_eq!(wire.pull(0).await, json!({"outcome": "nothing_claimed"}));

    let batch = wire.pull(10).await;
    let lease_id = batch["lease_id"].as_str().unwrap();
    assert_eq!(lease_id.len(), 36);
    assert!(batch["expires_at"].as_u64().unwrap() > 1_700_000_000_000);
    assert_eq!(
        batch,
        json!({
            "outcome": "batch",
            "lease_id": lease_id,
            "pocket_key": "tenant/a",
            "expires_at": batch["expires_at"],
            "records": [{"record_key": "k1", "rank": 1, "payload": "aGVsbG8="}],
        })
    );
    let path = "/consumers/c1/pull";
    wire.assert_bad("POST", path, r#"{"limit": "1"}"#, "limit")
        .await;
    wire.assert_bad("POST", path, r#"{"limit": 1, "x": 1}"#, "`x`")
        .await;
}

#[tokio::test]
async fn the_lease_read_shows_every_held_record_and_its_mark() {
    let wire = Wire::new();
    for name in ["a/k1", "a/k2", "a/k3"] {
        wire.publish(name).await;
    }
    assert_eq!(wire.get("/consumers/c1/lease").await, (204, Value::Null));
    let batch = wire.pull(3).await;
    let lease_id = batch["lease_id"].as_str().unwrap();
    let mut expires_at = Value::Null;
    for (action, record_key) in [("ack", "k1"), ("nack", "k2")] {
        let path = format!("/leases/{lease_id}/{action}");
        let body = json!({"consumer_id": "c1", "pocket_key": "a", "record_key": record_key});
        let (status, answer) = wire.post(&path, body).await;
        expires_at = answer["expires_at"].clone();
        assert!(expires_at.is_u64());
        assert_eq!((status, answer), (200, json!({ "expires_at": expires_at })));
    }
    let record = |record_key: &str, mark: &str| json!({"record_key": record_key, "rank": 1, "payload": "aGVsbG8=", "mark": mark});
    let view = json!({
        "lease_id": lease_id,
        "pocket_key": "a",
        "expires_at": expires_at,
        "records": [record("k1", "acked"), record("k2", "nacked"), record("k3", "unsettled")],
    });
    assert_eq!(wire.get("/consumers/c1/lease").await, (200, view));
}

#[tokio::test]
async fn renew_and_release_answer_their_shapes() {
    let wire = Wire::new();
    let consumer = json!({"consumer_id": "c1"});
    wire.publish("a/k1").await;
    for (settle, fate) in [(false, "queued"), (true, "idle")] {
        let batch = wire.pull(1).await;
        let lease_id = batch["lease_id"].as_str().unwrap();
        let act = |action: &str| format!("/leases/{lease_id}/{action}");
        let (status, renewed) = wire.post(&act("renew"), consumer.clone()).await;
        assert!(renewed["expires_at"].is_u64());
        assert_eq!((status, renewed.as_object().unwrap().len()), (200, 1));
        if settle {
            let body = json!({"consumer_id": "c1", "pocket_key": "a", "record_key": "k1"});
            wire.post(&act("ack"), body).await;
        }
        let released = wire.post(&act("release"), consumer.clone()).await;
        let expected = json!({"pocket": fate, "lease_id": lease_id});
        assert_eq!(released, (200, expected));
    }
}

#[tokio::test]
async fn each_refusal_of_a_lease_action_has_its_status_and_code() {
    let wire = Wire::new();
    wire.publish("a/k1").await;
    let batch = wire.pull(1).await;
    let lease_id = batch["lease_id"].as_str().unwrap();
    let settle = |consumer_id: &str, pocket_key: &str| json!({"consumer_id": consumer_id, "pocket_key": pocket_key, "record_key": "k1"});
    let nack = format!("/leases/{lease_id}/nack");
    let ack = format!("/leases/{lease_id}/ack");

    // Well formed, though not of version 7.
    let answer = wire
        .post(&format!("/leases/{NO_LEASE}/ack"), settle("c1", "a"))
        .await;
    let message = format!("lease {NO_LEASE} is not active");
    assert_eq!(answer, (409, error("lease_not_active", &message)));

    let message = format!("lease {lease_id} is not this consumer's");
    let not_yours = (403, error("lease_not_yours", &message));
    assert_eq!(wire.post(&ack, settle("c2", "a")).await, not_yours);

    let message = "record \"k1\" in pocket \"a/b\" is not held under this lease";
    let not_held = (404, error("record_not_held", message));
    assert_eq!(wire.post(&ack, settle("c1", "a/b")).await, not_held);

    assert_eq!(wire.post(&ack, settle("c1", "a")).await.0, 200);
    let message = "record \"k1\" in pocket \"a\" is already marked the other way under this lease";
    let conflict = (409, error("mark_conflict", message));
    assert_eq!(wire.post(&nack, settle("c1", "a")).await, conflict);

    let no_pocket_key = r#"{"consumer_id": "c1", "record_key": "k1"}"#;
    wire.assert_bad("POST", &ack, no_pocket_key, "missing field `pocket_key`")
        .await;
}

#[tokio::test]
async fn a_lease_id_is_a_hyphenated_lower_case_uuid() {
    let wire = Wire::new();
    let id = "019a5d3b-6c40-74c3-98c4-dc0c0c073800";
    let malformed = [
        id.to_uppercase(),
        id.replace('-', ""),
        format!("{{{id}}}").replace('{', "%7B").replace('}', "%7D"),
        "x".to_owned(),
    ];
    for lease_id in malformed {
        let path = format!("/leases/{lease_id}/renew");
        wire.assert_bad("POST", &path, r#"{"consumer_id": "c1"}"#, "lower-case UUID")
            .await;
    }
    let body = r#"{"consumer_id": "c1"}"#;
    wire.assert_bad("POST", "/leases/%FF/renew", body, "UTF-8")
        .await;
}
