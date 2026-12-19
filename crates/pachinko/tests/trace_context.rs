//! End-to-end HTTP tests for per-version `trace_context` carry-through
//! (decision 0033; scenarios S118 to S125, K05, K10, K14, K17).

// Test-only from the root, so clippy treats the helpers here as test code.
#![cfg(test)]

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use pachinko::ServeConfig;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tokio::sync::watch;

const REQUEST_BOUND: Duration = Duration::from_secs(10);
const STOP_BOUND: Duration = Duration::from_secs(10);
const LAPSE_BOUND: Duration = Duration::from_secs(5);

const CTX_A_TP: &str = "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01";
const CTX_B_TP: &str = "00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01";
const CTX_C_TP: &str = "00-cccccccccccccccccccccccccccccccc-3333333333333333-01";

const ERR_EMPTY_TP: &str = "trace_context.traceparent must not be empty";
const ERR_INVALID_TP: &str =
    "trace_context.traceparent must contain only printable ASCII bytes (0x20-0x7E)";
const ERR_INVALID_TS: &str = "trace_context.tracestate must contain only printable ASCII bytes (0x20-0x7E) or horizontal tab (0x09)";

fn ctx_json(tp: &str, ts: Option<&str>) -> Value {
    match ts {
        Some(state) => json!({"traceparent": tp, "tracestate": state}),
        None => json!({"traceparent": tp}),
    }
}

fn b64(bytes: &[u8]) -> String {
    STANDARD.encode(bytes)
}

fn row_json(pocket: &str, key: &str, rank: i64, payload: &[u8], tc: Option<Value>) -> Value {
    let mut obj = json!({
        "pocket_key": pocket,
        "record_key": key,
        "rank": rank,
        "payload": b64(payload),
    });
    if let Some(ctx) = tc {
        obj["trace_context"] = ctx;
    }
    obj
}

struct Client {
    agent: ureq::Agent,
    address: SocketAddr,
}

impl Client {
    fn new(address: SocketAddr) -> Self {
        let agent = ureq::Agent::config_builder()
            .http_status_as_error(false)
            .proxy(None)
            .timeout_global(Some(REQUEST_BOUND))
            .build()
            .into();
        Self { agent, address }
    }

    fn send(&self, method: &str, path: &str, body: Option<&str>) -> (u16, Value) {
        let url = format!("http://{}{path}", self.address);
        let response = match (method, body) {
            ("GET", None) => self.agent.get(&url).call(),
            ("POST", Some(b)) => self
                .agent
                .post(&url)
                .header("content-type", "application/json")
                .send(b),
            ("PUT", Some(b)) => self
                .agent
                .put(&url)
                .header("content-type", "application/json")
                .send(b),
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

    fn raw_request(
        &self,
        method: &str,
        path: &str,
        extra_headers: &str,
        body: &str,
    ) -> (u16, Value) {
        let mut stream = TcpStream::connect(self.address).unwrap();
        stream.set_read_timeout(Some(REQUEST_BOUND)).unwrap();
        let request = format!(
            "{method} {path} HTTP/1.1\r\nhost: test\r\ncontent-type: application/json\r\n\
            {extra_headers}content-length: {}\r\nconnection: close\r\n\r\n{body}",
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

    fn put_raw(&self, pocket: &str, key: &str, body: &str) -> (u16, Value) {
        self.send("PUT", &format!("/records/{pocket}/{key}"), Some(body))
    }

    fn put(&self, pocket: &str, key: &str, rank: i64, tc: Option<Value>) -> (u16, Value) {
        let mut body = json!({"rank": rank, "payload": b64(key.as_bytes())});
        if let Some(ctx) = tc {
            body["trace_context"] = ctx;
        }
        self.put_raw(pocket, key, &body.to_string())
    }

    fn batch_raw(&self, body: &str) -> (u16, Value) {
        self.send("POST", "/records", Some(body))
    }

    fn batch(&self, rows: &[Value]) -> (u16, Value) {
        self.batch_raw(&json!({"records": rows}).to_string())
    }

    fn pull(&self, consumer: &str, limit: i64) -> (u16, Value) {
        let body = json!({"limit": limit}).to_string();
        self.send("POST", &format!("/consumers/{consumer}/pull"), Some(&body))
    }

    fn lease(&self, consumer: &str) -> (u16, Value) {
        self.send("GET", &format!("/consumers/{consumer}/lease"), None)
    }

    fn ack(&self, consumer: &str, lease: &str, pocket: &str, key: &str) -> (u16, Value) {
        let body = json!({"consumer_id": consumer, "pocket_key": pocket, "record_key": key});
        self.send(
            "POST",
            &format!("/leases/{lease}/ack"),
            Some(&body.to_string()),
        )
    }

    fn nack(&self, consumer: &str, lease: &str, pocket: &str, key: &str) -> (u16, Value) {
        let body = json!({"consumer_id": consumer, "pocket_key": pocket, "record_key": key});
        self.send(
            "POST",
            &format!("/leases/{lease}/nack"),
            Some(&body.to_string()),
        )
    }

    fn release(&self, consumer: &str, lease: &str) -> (u16, Value) {
        let body = json!({"consumer_id": consumer}).to_string();
        self.send("POST", &format!("/leases/{lease}/release"), Some(&body))
    }
}

fn assert_refused(reply: &(u16, Value), status: u16, code: &str, says: &str) {
    assert_eq!(
        (reply.0, &reply.1["error"]),
        (status, &json!(code)),
        "{reply:?}"
    );
    let message = reply.1["message"].as_str().unwrap();
    assert!(message.contains(says), "{message:?} lacks {says:?}");
}

fn assert_nothing_landed(client: &Client) {
    assert_eq!(
        client.pull("nobody", 10),
        (200, json!({"outcome": "no_pocket"}))
    );
}

fn wait_for_lapse(client: &Client, consumer: &str) {
    let deadline = Instant::now() + LAPSE_BOUND;
    while Instant::now() < deadline {
        if client.lease(consumer).0 == 204 {
            return;
        }
        thread::sleep(Duration::from_millis(10));
    }
    panic!("lease for {consumer} did not lapse in time");
}

fn lease_id_of(reply: &Value) -> String {
    reply["lease_id"].as_str().unwrap().to_owned()
}

fn trace_of(record: &Value) -> Option<&Value> {
    record.as_object().unwrap().get("trace_context")
}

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

fn ack_and_release(client: &Client, consumer: &str, lease: &str, pocket: &str, key: &str) {
    assert_eq!(client.ack(consumer, lease, pocket, key).0, 200);
    assert_eq!(client.release(consumer, lease).0, 200);
}

fn assert_round_trip_lease_view(client: &Client, ctx_full: &Value, ctx_min: &Value) {
    let (sl, view) = client.lease("c1");
    assert_eq!(sl, 200);
    let held = view["records"].as_array().unwrap();
    assert_eq!(held.len(), 5);
    assert_eq!(trace_of(&held[0]), Some(ctx_full));
    assert_eq!(trace_of(&held[1]), Some(ctx_min));
    assert!(
        !trace_of(&held[1])
            .unwrap()
            .as_object()
            .unwrap()
            .contains_key("tracestate")
    );
    assert_eq!(trace_of(&held[2]), None);
    assert_eq!(trace_of(&held[3]), None);
    assert_eq!(trace_of(&held[4]), Some(ctx_full));
}

fn finish_round_trip_pocket(client: &Client, lease: &str, k2_tc: &Value, ctx_min: &Value) {
    // Re-publish the returned trace_context unchanged onto a fresh key.
    assert_eq!(client.put("repub", "r", 1, Some(k2_tc.clone())).0, 200);
    let (_, repub_pull) = client.pull("c2", 10);
    assert_eq!(trace_of(&repub_pull["records"][0]), Some(ctx_min));

    // Ack all records on pk and release: pocket idles.
    for key in ["k1", "k2", "k3", "k4", "k5"] {
        assert_eq!(client.ack("c1", lease, "pk", key).0, 200);
    }
    assert_eq!(
        client.release("c1", lease),
        (200, json!({"pocket": "idle", "lease_id": lease}))
    );
}

// scenario: S118
fn drive_round_trip(client: &Client) {
    let ctx_full = ctx_json(CTX_A_TP, Some("rojo=00f067aa0ba902b7\tk=v"));
    let ctx_min = ctx_json(CTX_B_TP, None);
    assert_eq!(client.put("pk", "k1", 1, Some(ctx_full.clone())).0, 200);
    assert_eq!(
        client
            .batch(&[
                row_json("pk", "k2", 2, b"k2", Some(ctx_min.clone())),
                row_json("pk", "k3", 3, b"k3", Some(Value::Null)),
                row_json("pk", "k4", 4, b"k4", None),
                row_json("pk", "k5", 5, b"k5", Some(ctx_full.clone())),
            ])
            .0,
        200
    );

    // PullClaimsFrontPocket (k1), then PullWithinLease (k2..k5).
    let (s1, p1) = client.pull("c1", 1);
    assert_eq!(s1, 200);
    let lease = lease_id_of(&p1);
    assert_eq!(trace_of(&p1["records"][0]), Some(&ctx_full));

    let (s2, p2) = client.pull("c1", 10);
    assert_eq!((s2, lease_id_of(&p2)), (200, lease.clone()));
    let k2_tc = trace_of(&p2["records"][0]).unwrap();
    assert_eq!(k2_tc, &ctx_min);
    assert!(
        !k2_tc.as_object().unwrap().contains_key("tracestate"),
        "absent tracestate must be omitted, never null"
    );
    assert_eq!(trace_of(&p2["records"][1]), None);
    assert_eq!(trace_of(&p2["records"][2]), None);
    assert_eq!(trace_of(&p2["records"][3]), Some(&ctx_full));

    // Lease read agrees byte-for-byte on all five held records.
    assert_round_trip_lease_view(client, &ctx_full, &ctx_min);
    finish_round_trip_pocket(client, &lease, k2_tc, &ctx_min);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_round_trips_byte_for_byte_through_pull_and_lease_read() {
    serve_while(&[], drive_round_trip).await;
}

// scenario: S119
fn drive_queued_supersede(client: &Client) {
    let old = ctx_json(CTX_A_TP, Some("old=1"));
    let new = ctx_json(CTX_B_TP, Some("new=2"));
    assert_eq!(client.put("pk", "k", 1, Some(old)).0, 200);
    assert_eq!(
        client.put("pk", "k", 2, Some(new.clone())),
        (200, json!({"outcome": "superseded"}))
    );
    let (_, pulled) = client.pull("c1", 10);
    assert_eq!(pulled["records"][0]["rank"], json!(2));
    assert_eq!(trace_of(&pulled["records"][0]), Some(&new));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_queued_supersede_returns_winning_context() {
    serve_while(&[], drive_queued_supersede).await;
}

const S120_CASES: [(&str, bool); 6] = [
    ("unsettled", true),
    ("unsettled", false),
    ("acked", true),
    ("acked", false),
    ("nacked", true),
    ("nacked", false),
];

fn apply_mark(client: &Client, consumer: &str, lease: &str, pocket: &str, mark: &str) {
    match mark {
        "acked" => assert_eq!(client.ack(consumer, lease, pocket, "k").0, 200),
        "nacked" => assert_eq!(client.nack(consumer, lease, pocket, "k").0, 200),
        "unsettled" => {}
        other => panic!("unexpected mark {other}"),
    }
}

fn setup_s120_case(client: &Client, pocket: &str, consumer: &str, case: (&str, bool)) -> String {
    let (mark, defer_before) = case;
    let (ctx_a, ctx_b) = (
        ctx_json(CTX_A_TP, Some("a=1")),
        ctx_json(CTX_B_TP, Some("b=2")),
    );
    assert_eq!(client.put(pocket, "k", 1, Some(ctx_a.clone())).0, 200);
    let lease = lease_id_of(&client.pull(consumer, 10).1);
    if defer_before {
        assert_eq!(client.put(pocket, "k", 2, Some(ctx_b)).0, 200);
        apply_mark(client, consumer, &lease, pocket, mark);
    } else {
        apply_mark(client, consumer, &lease, pocket, mark);
        assert_eq!(client.put(pocket, "k", 2, Some(ctx_b)).0, 200);
    }
    let (sl, view) = client.lease(consumer);
    assert_eq!(sl, 200);
    let held = view["records"].as_array().unwrap();
    assert_eq!(held.len(), 1);
    assert_eq!(
        (&held[0]["rank"], &held[0]["mark"], trace_of(&held[0])),
        (&json!(1), &json!(mark), Some(&ctx_a))
    );
    lease
}

fn assert_s120_promoted(pulled: &Value) {
    let ctx_b = ctx_json(CTX_B_TP, Some("b=2"));
    let recs = pulled["records"].as_array().unwrap();
    assert_eq!(recs.len(), 1);
    assert_eq!(
        (&recs[0]["rank"], trace_of(&recs[0])),
        (&json!(2), Some(&ctx_b))
    );
}

// scenario: S120
fn drive_deferral_release_matrix(client: &Client) {
    for (idx, &case) in S120_CASES.iter().enumerate() {
        let (pocket, consumer, next) = (
            format!("rel{idx}"),
            format!("c_rel_{idx}"),
            format!("n_rel_{idx}"),
        );
        let lease = setup_s120_case(client, &pocket, &consumer, case);
        assert_eq!(client.release(&consumer, &lease).0, 200);
        let (sp, promoted) = client.pull(&next, 10);
        assert_eq!((sp, &promoted["pocket_key"]), (200, &json!(pocket)));
        assert_s120_promoted(&promoted);
        ack_and_release(client, &next, &lease_id_of(&promoted), &pocket, "k");
    }
}

fn drive_deferral_lapse_matrix(client: &Client) {
    for (idx, &case) in S120_CASES.iter().enumerate() {
        let _ = setup_s120_case(client, &format!("lap{idx}"), &format!("c_lap_{idx}"), case);
    }
    for idx in 0..S120_CASES.len() {
        wait_for_lapse(client, &format!("c_lap_{idx}"));
    }
    let mut pockets: Vec<String> = (0..S120_CASES.len())
        .map(|idx| {
            let (sp, promoted) = client.pull(&format!("n_lap_{idx}"), 10);
            assert_eq!(sp, 200);
            assert_s120_promoted(&promoted);
            promoted["pocket_key"].as_str().unwrap().to_owned()
        })
        .collect();
    pockets.sort();
    assert_eq!(pockets, ["lap0", "lap1", "lap2", "lap3", "lap4", "lap5"]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_deferral_preserves_held_context_and_promotes_deferred() {
    serve_while(&[], drive_deferral_release_matrix).await;
    serve_while(
        &["--lease-ttl-ms", "1000", "--sweep-ms", "10"],
        drive_deferral_lapse_matrix,
    )
    .await;
}

// scenario: S121
fn drive_held_a_deferred_b_replaced_by_c(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    let ctx_b = ctx_json(CTX_B_TP, Some("b=2"));
    let ctx_c = ctx_json(CTX_C_TP, Some("c=3"));

    for (pocket, c_ctx) in [("p_traced", Some(ctx_c)), ("p_untraced", None)] {
        assert_eq!(client.put(pocket, "k", 1, Some(ctx_a.clone())).0, 200);
        let lease = lease_id_of(&client.pull("c1", 10).1);
        assert_eq!(client.put(pocket, "k", 2, Some(ctx_b.clone())).0, 200);
        assert_eq!(client.put(pocket, "k", 3, c_ctx.clone()).0, 200);
        assert_eq!(trace_of(&client.lease("c1").1["records"][0]), Some(&ctx_a));
        ack_and_release(client, "c1", &lease, pocket, "k");
        let (_, pulled) = client.pull("c2", 10);
        assert_eq!(pulled["records"][0]["rank"], json!(3));
        assert_eq!(trace_of(&pulled["records"][0]), c_ctx.as_ref());
        ack_and_release(client, "c2", &lease_id_of(&pulled), pocket, "k");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_held_a_deferred_b_replaced_by_c_promotes_c() {
    serve_while(&[], drive_held_a_deferred_b_replaced_by_c).await;
}

fn drive_untraced_deferred_winners(client: &Client, ctx_a: &Value) {
    let ctx_b = ctx_json(CTX_B_TP, Some("b=2"));

    // (b) Deferred replacement through promotion.
    assert_eq!(client.put("d", "k", 1, Some(ctx_a.clone())).0, 200);
    let l2 = lease_id_of(&client.pull("c1", 10).1);
    assert_eq!(client.put("d", "k", 2, Some(ctx_b)).0, 200);
    assert_eq!(client.put("d", "k", 3, None).0, 200);
    ack_and_release(client, "c1", &l2, "d", "k");
    let (_, p2) = client.pull("c2", 10);
    assert_eq!(trace_of(&p2["records"][0]), None);
    ack_and_release(client, "c2", &lease_id_of(&p2), "d", "k");

    // (c) First deferral behind traced held A.
    assert_eq!(client.put("f", "k", 1, Some(ctx_a.clone())).0, 200);
    let l3 = lease_id_of(&client.pull("c1", 10).1);
    assert_eq!(client.put("f", "k", 2, None).0, 200);
    assert_eq!(trace_of(&client.lease("c1").1["records"][0]), Some(ctx_a));
    ack_and_release(client, "c1", &l3, "f", "k");
    let (_, p3) = client.pull("c2", 10);
    assert_eq!(trace_of(&p3["records"][0]), None);
}

// scenario: S122
fn drive_untraced_winner(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));

    // (a) Queued replacement.
    assert_eq!(client.put("q", "k", 1, Some(ctx_a.clone())).0, 200);
    assert_eq!(client.put("q", "k", 2, None).0, 200);
    let (_, p) = client.pull("c1", 10);
    assert_eq!(trace_of(&p["records"][0]), None);
    ack_and_release(client, "c1", &lease_id_of(&p), "q", "k");

    drive_untraced_deferred_winners(client, &ctx_a);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_untraced_winner_never_inherits_replaced_or_held_context() {
    serve_while(&[], drive_untraced_winner).await;
}

// scenario: S123
fn drive_stale_arrival(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    let ctx_b = ctx_json(CTX_B_TP, Some("b=2"));
    let ctx_stale = ctx_json(CTX_C_TP, Some("stale=1"));
    assert_eq!(client.put("pk", "k", 2, Some(ctx_a.clone())).0, 200);
    assert_eq!(
        client.put("pk", "k", 1, Some(ctx_stale.clone())),
        (200, json!({"outcome": "stale"}))
    );
    let lease = lease_id_of(&client.pull("c1", 10).1);
    assert_eq!(trace_of(&client.lease("c1").1["records"][0]), Some(&ctx_a));
    assert_eq!(client.put("pk", "k", 4, Some(ctx_b.clone())).0, 200);
    assert_eq!(
        client.put("pk", "k", 2, Some(ctx_stale)),
        (200, json!({"outcome": "stale"}))
    );
    assert_eq!(trace_of(&client.lease("c1").1["records"][0]), Some(&ctx_a));
    ack_and_release(client, "c1", &lease, "pk", "k");
    assert_eq!(
        trace_of(&client.pull("c2", 10).1["records"][0]),
        Some(&ctx_b)
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_stale_arrival_leaves_stored_context_unchanged() {
    serve_while(&[], drive_stale_arrival).await;
}

// scenario: S124
fn drive_equal_rank(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    let ctx_b = ctx_json(CTX_B_TP, Some("b=2"));
    let ctx_tie = ctx_json(CTX_C_TP, Some("tie=1"));

    assert_eq!(client.put("pk", "k", 2, Some(ctx_a.clone())).0, 200);
    assert_refused(
        &client.put("pk", "k", 2, Some(ctx_tie.clone())),
        409,
        "equal_rank",
        "rank",
    );
    assert_eq!(
        client.batch(&[row_json("pk", "k", 2, b"tie", Some(ctx_tie.clone()))]),
        (200, json!({"outcomes": ["equal_rank"]}))
    );
    let lease = lease_id_of(&client.pull("c1", 10).1);
    assert_eq!(trace_of(&client.lease("c1").1["records"][0]), Some(&ctx_a));

    assert_eq!(client.put("pk", "k", 5, Some(ctx_b.clone())).0, 200);
    assert_refused(
        &client.put("pk", "k", 5, Some(ctx_tie.clone())),
        409,
        "equal_rank",
        "rank",
    );
    assert_eq!(
        client.batch(&[row_json("pk", "k", 5, b"tie", Some(ctx_tie))]),
        (200, json!({"outcomes": ["equal_rank"]}))
    );
    assert_eq!(trace_of(&client.lease("c1").1["records"][0]), Some(&ctx_a));
    ack_and_release(client, "c1", &lease, "pk", "k");
    assert_eq!(
        trace_of(&client.pull("c2", 10).1["records"][0]),
        Some(&ctx_b)
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_equal_rank_discards_incoming_context() {
    serve_while(&[], drive_equal_rank).await;
}

fn drive_ordinary_lapse_redelivery(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    assert_eq!(client.put("ord", "k", 1, Some(ctx_a.clone())).0, 200);
    let (s1, p1) = client.pull("c1", 10);
    assert_eq!((s1, trace_of(&p1["records"][0])), (200, Some(&ctx_a)));
    let l1 = lease_id_of(&p1);
    wait_for_lapse(client, "c1");
    let (s2, p2) = client.pull("c2", 10);
    assert_eq!(s2, 200);
    assert_ne!(lease_id_of(&p2), l1);
    assert_eq!(p2["records"], p1["records"]);
}

fn drive_parked_same_key_revival(client: &Client, ctx_a: &Value) {
    let ctx_win = ctx_json(CTX_C_TP, Some("w=1"));
    // Parking then same-key higher-rank revival (traced and untraced).
    for (pocket, win_ctx) in [("p2", Some(ctx_win)), ("p3", None)] {
        assert_eq!(client.put(pocket, "k", 1, Some(ctx_a.clone())).0, 200);
        let (_, first) = client.pull("c1", 10);
        assert_eq!(trace_of(&first["records"][0]), Some(ctx_a));
        wait_for_lapse(client, "c1");
        assert_nothing_landed(client);
        assert_eq!(client.put(pocket, "k", 2, win_ctx.clone()).0, 200);
        let (_, pulled) = client.pull("c2", 10);
        assert_eq!(pulled["records"][0]["rank"], json!(2));
        assert_eq!(trace_of(&pulled["records"][0]), win_ctx.as_ref());
        ack_and_release(client, "c2", &lease_id_of(&pulled), pocket, "k");
    }
}

// scenario: S125
fn drive_redelivery_and_parked_revival(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    let ctx_other = ctx_json(CTX_B_TP, Some("o=1"));

    // Release preserves O_A, then lapse parks (threshold 1), then another key revives.
    assert_eq!(client.put("p1", "k", 1, Some(ctx_a.clone())).0, 200);
    let l1 = lease_id_of(&client.pull("c1", 10).1);
    assert_eq!(client.release("c1", &l1).0, 200);
    let (_, p2) = client.pull("c2", 10);
    assert_eq!(trace_of(&p2["records"][0]), Some(&ctx_a));
    wait_for_lapse(client, "c2");
    assert_eq!(
        client.pull("c3", 10),
        (200, json!({"outcome": "no_pocket"}))
    );
    assert_eq!(client.put("p1", "other", 1, Some(ctx_other.clone())).0, 200);
    let (_, revived) = client.pull("c3", 10);
    assert_eq!(trace_of(&revived["records"][0]), Some(&ctx_a));
    assert_eq!(trace_of(&revived["records"][1]), Some(&ctx_other));
    let l3 = lease_id_of(&revived);
    assert_eq!(client.ack("c3", &l3, "p1", "k").0, 200);
    ack_and_release(client, "c3", &l3, "p1", "other");

    drive_parked_same_key_revival(client, &ctx_a);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_survives_release_lapse_and_parked_revival() {
    serve_while(
        &["--lease-ttl-ms", "200", "--sweep-ms", "10"],
        drive_ordinary_lapse_redelivery,
    )
    .await;
    serve_while(
        &[
            "--max-consecutive-expiries",
            "1",
            "--lease-ttl-ms",
            "200",
            "--sweep-ms",
            "10",
        ],
        drive_redelivery_and_parked_revival,
    )
    .await;
}

fn drive_bounds_refusal_batch(client: &Client) {
    let bad_state = row_json("a", "k1", 1, b"x", Some(ctx_json("ok", Some("a\nb"))));
    let bad_empty = row_json("b", "k2", 1, b"y", Some(ctx_json("", None)));
    let cases = [
        (
            [
                row_json("a", "k1", 1, b"ok", Some(ctx_json(CTX_A_TP, None))),
                row_json("b", "k2", 1, b"bad", Some(ctx_json("", None))),
            ],
            format!("row 2: {ERR_EMPTY_TP}"),
        ),
        (
            [
                row_json("a", "k1", 1, b"x", Some(ctx_json("a\tb", None))),
                row_json("b", "k2", 1, b"y", Some(ctx_json("", None))),
            ],
            format!("row 1: {ERR_INVALID_TP}"),
        ),
        (
            [bad_state.clone(), bad_empty.clone()],
            format!("row 1: {ERR_INVALID_TS}"),
        ),
        ([bad_empty, bad_state], format!("row 1: {ERR_EMPTY_TP}")),
    ];
    for (rows, expected) in cases {
        assert_refused(&client.batch(&rows), 400, "bad_request", &expected);
        assert_nothing_landed(client);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_bounds_refusal_leaves_batch_unapplied() {
    serve_while(&[], drive_bounds_refusal_batch).await;
}

fn drive_k05_accepted(client: &Client) {
    let full_parent = "A".repeat(128);
    let full_state = format!("\t{}", "B".repeat(511));
    let many_members = (0..33)
        .map(|i| format!("k{i}=v"))
        .collect::<Vec<_>>()
        .join(",");
    let accepted = [
        (
            "k0",
            json!({"traceparent": "not-a-traceparent", "tracestate": ""}),
        ),
        (
            "k1",
            json!({"traceparent": "00-4AF92F3577A34DA6A3CE929D0E0E4736-00F067AA0AA902A7-FF", "tracestate": "   "}),
        ),
        ("k2", json!({"traceparent": "x", "tracestate": "a=1\tb=2"})),
        (
            "k3",
            json!({"traceparent": full_parent, "tracestate": full_state}),
        ),
        (
            "k4",
            json!({"traceparent": "t", "tracestate": many_members}),
        ),
    ];
    for (key, tc) in &accepted {
        assert_eq!(client.put("ok", key, 1, Some(tc.clone())).0, 200, "{key}");
    }
    // 128 JSON `\u0041` escapes count as 128 decoded bytes and are accepted verbatim.
    let esc_128 = "\\u0041".repeat(128);
    let body_128 =
        format!(r#"{{"rank":1,"payload":"AA==","trace_context":{{"traceparent":"{esc_128}"}}}}"#);
    assert_eq!(client.put_raw("ok", "k5", &body_128).0, 200);

    let (_, pulled) = client.pull("c1", 10);
    let recs = pulled["records"].as_array().unwrap();
    for (idx, (_, expected_tc)) in accepted.iter().enumerate() {
        assert_eq!(trace_of(&recs[idx]), Some(expected_tc));
    }
    assert_eq!(
        trace_of(&recs[accepted.len()]),
        Some(&json!({"traceparent": "A".repeat(128)}))
    );
}

fn drive_k05_rejected(client: &Client) {
    // Failing controls: all five error texts on single PUT and decoded 129 `\u0041`.
    let esc_129 = "\\u0041".repeat(129);
    let body_129 =
        format!(r#"{{"rank":1,"payload":"AA==","trace_context":{{"traceparent":"{esc_129}"}}}}"#);
    let parent_over_limit = "trace_context.traceparent is 129 bytes, exceeding the 128-byte limit";
    let state_over_limit = "trace_context.tracestate is 513 bytes, exceeding the 512-byte limit";
    assert_refused(
        &client.put_raw("bad", "e", &body_129),
        400,
        "bad_request",
        parent_over_limit,
    );
    assert_refused(
        &client.put("bad", "k", 1, Some(ctx_json("", None))),
        400,
        "bad_request",
        ERR_EMPTY_TP,
    );
    assert_refused(
        &client.put("bad", "k", 1, Some(ctx_json(&"a".repeat(129), None))),
        400,
        "bad_request",
        parent_over_limit,
    );
    assert_refused(
        &client.put("bad", "k", 1, Some(ctx_json("ok", Some(&"b".repeat(513))))),
        400,
        "bad_request",
        state_over_limit,
    );
    for bad_tp in ["a\tb", "a\0b", "a\rb", "a\nb", "a\x7fb", "é"] {
        assert_refused(
            &client.put("bad", "k", 1, Some(ctx_json(bad_tp, None))),
            400,
            "bad_request",
            ERR_INVALID_TP,
        );
    }
    for bad_ts in ["a\0b", "a\rb", "a\nb", "a\x7fb", "é"] {
        assert_refused(
            &client.put("bad", "k", 1, Some(ctx_json("ok", Some(bad_ts)))),
            400,
            "bad_request",
            ERR_INVALID_TS,
        );
    }
}

fn drive_k05_verbatim_and_decoded_bounds(client: &Client) {
    drive_k05_accepted(client);
    drive_k05_rejected(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_k05_verbatim_values_and_decoded_byte_bounds() {
    serve_while(&[], drive_k05_verbatim_and_decoded_bounds).await;
}

fn drive_shape_refusals(client: &Client) {
    let bad_tcs = [
        "123",
        r#""str""#,
        "[]",
        r#"["tp"]"#,
        "{}",
        r#"{"traceparent":1}"#,
        r#"{"traceparent":"ok","tracestate":null}"#,
        r#"{"traceparent":"ok","extra":"no"}"#,
        r#"{"traceparent":"a","traceparent":"b"}"#,
        r#"{"traceparent":"a","tracestate":"x","tracestate":"y"}"#,
    ];
    for raw_tc in bad_tcs {
        let put_body = format!(r#"{{"rank":1,"payload":"AA==","trace_context":{raw_tc}}}"#);
        let put_reply = client.put_raw("p", "k", &put_body);
        assert_refused(&put_reply, 400, "bad_request", "");
        assert!(
            !put_reply.1["message"]
                .as_str()
                .unwrap()
                .contains("unknown field `trace_context`")
        );
        let batch_body = format!(
            r#"{{"records":[{{"pocket_key":"p","record_key":"k1","rank":1,"payload":"AA=="}},{{"pocket_key":"p","record_key":"k2","rank":1,"payload":"AA==","trace_context":{raw_tc}}}]}}"#
        );
        let batch_reply = client.batch_raw(&batch_body);
        assert_refused(&batch_reply, 400, "bad_request", "records[1]");
        assert!(
            !batch_reply.1["message"]
                .as_str()
                .unwrap()
                .contains("unknown field `trace_context`")
        );
    }
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_shape_refusals_and_batch_records_path() {
    serve_while(&[], drive_shape_refusals).await;
}

fn drive_single_put_precedence(client: &Client, big_payload: &str, bad_tc: &Value) {
    // Single PUT: payload_too_large beats trace bounds; shape 400 beats payload_too_large.
    let put_big_bad_tc = json!({"rank": 1, "payload": big_payload, "trace_context": bad_tc});
    assert_refused(
        &client.put_raw("p", "k", &put_big_bad_tc.to_string()),
        413,
        "payload_too_large",
        "",
    );
    let put_shape_and_big = format!(
        r#"{{"rank":1,"payload":"{big_payload}","trace_context":{{"traceparent":"ok","tracestate":null}}}}"#
    );
    assert_refused(
        &client.put_raw("p", "k", &put_shape_and_big),
        400,
        "bad_request",
        "",
    );
}

fn drive_batch_precedence(client: &Client, big_payload: &str, bad_tc: &Value) {
    // Batch: too_many_rows (3 > 2) beats trace bounds on row 1.
    let too_many = client.batch(&[
        row_json("p", "k1", 1, b"a", Some(bad_tc.clone())),
        row_json("p", "k2", 1, b"a", None),
        row_json("p", "k3", 1, b"a", None),
    ]);
    assert_refused(&too_many, 413, "too_many_rows", "");

    // Batch: paired conflicting rows in BOTH orders -> payload_too_large always beats trace bounds.
    let r_bad_tc = row_json("p", "k1", 1, b"ok", Some(bad_tc.clone()));
    let r_big = row_json("p", "k2", 1, &[0u8; 17], None);
    assert_refused(
        &client.batch(&[r_bad_tc.clone(), r_big.clone()]),
        413,
        "payload_too_large",
        "row 2",
    );
    assert_refused(
        &client.batch(&[r_big, r_bad_tc.clone()]),
        413,
        "payload_too_large",
        "row 1",
    );

    // Batch: row 1 fails trace bounds, row 2 fails earlier check (invalid record name / base64).
    let r_bad_name = row_json("p", "a/b", 1, b"ok", None);
    assert_refused(
        &client.batch(&[r_bad_tc.clone(), r_bad_name]),
        400,
        "bad_request",
        "row 2",
    );
    let bad_b64_batch = json!({
        "records": [
            r_bad_tc,
            {"pocket_key": "p", "record_key": "k2", "rank": 1, "payload": "!!!not-base64!!!"}
        ]
    });
    assert_refused(
        &client.batch_raw(&bad_b64_batch.to_string()),
        400,
        "bad_request",
        "row 2",
    );

    // Batch: malformed shape on row 2 beats oversized payload on row 1.
    let shape_vs_big = format!(
        r#"{{"records":[{{"pocket_key":"p","record_key":"k1","rank":1,"payload":"{big_payload}"}},{{"pocket_key":"p","record_key":"k2","rank":1,"payload":"AA==","trace_context":[]}}]}}"#
    );
    assert_refused(
        &client.batch_raw(&shape_vs_big),
        400,
        "bad_request",
        "records[1]",
    );
}

fn drive_check_order_and_precedence(client: &Client) {
    let big_payload = b64(&[0u8; 17]);
    let bad_tc = ctx_json("", None);
    drive_single_put_precedence(client, &big_payload, &bad_tc);
    drive_batch_precedence(client, &big_payload, &bad_tc);
    assert_nothing_landed(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_check_order_and_batch_precedence() {
    serve_while(
        &[
            "--max-batch-rows",
            "2",
            "--max-payload-bytes",
            "16",
            "--max-body-bytes",
            "1024",
        ],
        drive_check_order_and_precedence,
    )
    .await;
}

fn drive_ignored_http_headers(client: &Client) {
    let valid = concat!(
        "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01\r\n",
        "tracestate: vendor=1\r\n",
        "baggage: k=v\r\n",
    );
    let duplicated = format!("{valid}{valid}");
    let invalid = "traceparent: bad\r\ntracestate: bad\r\nbaggage: bad\r\n";
    for (idx, headers) in [valid, duplicated.as_str(), invalid].iter().enumerate() {
        let pocket = format!("hdr{idx}");
        let json_ctx = ctx_json(CTX_C_TP, Some(&format!("json={idx}")));
        let put_none = json!({"rank": 1, "payload": b64(b"k1")}).to_string();
        let put_some =
            json!({"rank": 1, "payload": b64(b"k2"), "trace_context": json_ctx}).to_string();
        let batch_body = json!({"records": [
            row_json(&pocket, "k3", 1, b"k3", None),
            row_json(&pocket, "k4", 1, b"k4", Some(json_ctx.clone())),
        ]})
        .to_string();
        assert_eq!(
            client
                .raw_request("PUT", &format!("/records/{pocket}/k1"), headers, &put_none)
                .0,
            200
        );
        assert_eq!(
            client
                .raw_request("PUT", &format!("/records/{pocket}/k2"), headers, &put_some)
                .0,
            200
        );
        assert_eq!(
            client
                .raw_request("POST", "/records", headers, &batch_body)
                .0,
            200
        );
        let (sp, pulled) = client.pull(&format!("ch{idx}"), 10);
        assert_eq!(sp, 200);
        let got: Vec<_> = pulled["records"]
            .as_array()
            .unwrap()
            .iter()
            .map(trace_of)
            .collect();
        assert_eq!(got, [None, Some(&json_ctx), None, Some(&json_ctx)]);
    }
}

fn drive_large_mixed_batch(client: &Client) {
    // Mixed-context batch: supersede within batch, equal_rank, untraced row.
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    let ctx_b = ctx_json(CTX_B_TP, None);
    let mixed = client.batch(&[
        row_json("mix", "k1", 1, b"1", Some(ctx_a.clone())),
        row_json("mix", "k1", 2, b"2", Some(ctx_b.clone())),
        row_json("mix", "k1", 2, b"tie", Some(ctx_a)),
        row_json("mix", "k2", 1, b"u", None),
    ]);
    assert_eq!(
        mixed,
        (
            200,
            json!({"outcomes": ["created", "superseded", "equal_rank", "new_key"]})
        )
    );
    let (_, mix_pull) = client.pull("c_mix", 10);
    assert_eq!(trace_of(&mix_pull["records"][0]), Some(&ctx_b));
    assert_eq!(trace_of(&mix_pull["records"][1]), None);

    // > 128 distinct origins in one batch, pulled whole with --max-pull-batch 150.
    let rows: Vec<Value> = (0..130)
        .map(|i| {
            let tp = format!("00-4bf92f3577b34da6a3ce929d0e0e4736-{i:016x}-01");
            let ts = format!("row={i}");
            row_json(
                "big",
                &format!("r{i:03}"),
                1,
                b"x",
                Some(ctx_json(&tp, Some(&ts))),
            )
        })
        .collect();
    assert_eq!(client.batch(&rows).0, 200);
    let (_, big_pull) = client.pull("c_big", 150);
    let got = big_pull["records"].as_array().unwrap();
    assert_eq!(got.len(), 130);
    for (i, rec) in got.iter().enumerate() {
        let expected = ctx_json(
            &format!("00-4bf92f3577b34da6a3ce929d0e0e4736-{i:016x}-01"),
            Some(&format!("row={i}")),
        );
        assert_eq!(trace_of(rec), Some(&expected), "row {i}");
    }
}

fn drive_headers_and_large_mixed_batch(client: &Client) {
    drive_ignored_http_headers(client);
    drive_large_mixed_batch(client);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_ignores_http_headers_and_handles_large_mixed_batches() {
    serve_while(
        &["--max-pull-batch", "150"],
        drive_headers_and_large_mixed_batch,
    )
    .await;
}

fn assert_uncapped_lease_records(client: &Client, expected: &[(&str, Option<&Value>)]) {
    let (sl, view) = client.lease("c1");
    assert_eq!(sl, 200);
    let held = view["records"].as_array().unwrap();
    assert_eq!(held.len(), expected.len());
    for (rec, (mark, trace)) in held.iter().zip(expected) {
        assert_eq!((&rec["mark"], trace_of(rec)), (&json!(mark), *trace));
    }
}

fn drive_uncapped_lease_returns_every_held_context(client: &Client) {
    let ctx_a = ctx_json(CTX_A_TP, Some("a=1"));
    let ctx_b = ctx_json(CTX_B_TP, None);
    let ctx_c = ctx_json(CTX_C_TP, Some("c=3"));
    for (key, ctx) in [
        ("k1", Some(ctx_a.clone())),
        ("k2", Some(ctx_b.clone())),
        ("k3", None),
        ("k4", Some(ctx_c.clone())),
    ] {
        assert_eq!(client.put("pk", key, 1, ctx).0, 200);
    }

    // Pull k1 alone (limit capped at 1); lease read returns 200 with ONLY k1.
    let (_, p1) = client.pull("c1", 10);
    assert_eq!(p1["records"].as_array().unwrap().len(), 1);
    let lease = lease_id_of(&p1);
    assert_uncapped_lease_records(client, &[("unsettled", Some(&ctx_a))]);

    // Pull the remaining three records one by one, mark k1 acked and k2 nacked.
    for _ in 0..3 {
        assert_eq!(
            client.pull("c1", 10).1["records"].as_array().unwrap().len(),
            1
        );
    }
    assert_eq!(client.ack("c1", &lease, "pk", "k1").0, 200);
    assert_eq!(client.nack("c1", &lease, "pk", "k2").0, 200);

    // Lease read is uncapped despite --max-pull-batch 1 and returns all four with exact contexts & marks.
    assert_uncapped_lease_records(
        client,
        &[
            ("acked", Some(&ctx_a)),
            ("nacked", Some(&ctx_b)),
            ("unsettled", None),
            ("unsettled", Some(&ctx_c)),
        ],
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn trace_context_uncapped_lease_read_returns_every_held_context() {
    serve_while(
        &["--max-pull-batch", "1"],
        drive_uncapped_lease_returns_every_held_context,
    )
    .await;
}
