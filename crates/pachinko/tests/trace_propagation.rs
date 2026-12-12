//! T69 Option C end-to-end distributed trace propagation spike.
//!
//! Runs the real `pachinko::serve` HTTP (`axum`) + owner-task (`actor.rs`) +
//! `libpachinko` path with independently scoped publisher and consumer clients
//! (separate `ureq::Agent`s, separate `SdkTracerProvider`s, separate
//! `InMemorySpanExporter`s). The consumer never receives trace or span IDs from
//! the publisher in memory: it extracts context strictly from the HTTP JSON
//! pull and lease replies via `TraceContextPropagator`.

#![cfg(test)]

use std::collections::BTreeMap;
use std::fmt::Write as _;
use std::net::SocketAddr;
use std::time::{Duration, Instant};

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use opentelemetry::propagation::{Extractor, Injector, TextMapPropagator};
use opentelemetry::trace::{
    Link, Span, SpanContext, SpanId, SpanKind, TraceContextExt, TraceState, Tracer, TracerProvider,
};
use opentelemetry::{Context, KeyValue};
use opentelemetry_sdk::propagation::TraceContextPropagator;
use opentelemetry_sdk::trace::{InMemorySpanExporter, Sampler, SdkTracerProvider, SpanData};
use pachinko::ServeConfig;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tokio::sync::watch;

const REQUEST_BOUND: Duration = Duration::from_secs(10);
const STOP_BOUND: Duration = Duration::from_secs(10);

#[derive(Clone, Copy)]
struct RecordSpec<'a> {
    pocket: &'a str,
    key: &'a str,
    rank: i64,
    payload: &'a [u8],
}

struct MapCarrier(BTreeMap<String, String>);

impl Injector for MapCarrier {
    fn set(&mut self, key: &str, value: String) {
        self.0.insert(key.to_ascii_lowercase(), value);
    }
}

impl Extractor for MapCarrier {
    fn get(&self, key: &str) -> Option<&str> {
        self.0.get(&key.to_ascii_lowercase()).map(String::as_str)
    }

    fn keys(&self) -> Vec<&str> {
        self.0.keys().map(String::as_str).collect()
    }
}

fn agent() -> ureq::Agent {
    ureq::Agent::config_builder()
        .http_status_as_error(false)
        .timeout_global(Some(REQUEST_BOUND))
        .proxy(None)
        .build()
        .into()
}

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

fn find_span<'a>(spans: &'a [SpanData], name: &str) -> &'a SpanData {
    spans
        .iter()
        .find(|s| s.name == name)
        .unwrap_or_else(|| panic!("missing span {name:?}"))
}

fn assert_single_link(span: &SpanData, expected: &SpanContext, expected_ts: &str) {
    assert_eq!(
        span.links.links.len(),
        1,
        "expected 1 link on {}",
        span.name
    );
    let linked = &span.links.links[0].span_context;
    assert_eq!(linked.trace_id(), expected.trace_id());
    assert_eq!(linked.span_id(), expected.span_id());
    assert_eq!(linked.trace_flags(), expected.trace_flags());
    assert_eq!(linked.trace_state().header(), expected_ts);
}

/// Asserts the contracted span kind of every exported span, by span name.
fn assert_kinds(spans: &[SpanData]) {
    for span in spans {
        let expected = if span.name.starts_with("publish") {
            SpanKind::Producer
        } else if span.name.starts_with("process") {
            SpanKind::Consumer
        } else if span.name.starts_with("http.put")
            || span.name.starts_with("receive")
            || span.name.starts_with("settle")
        {
            SpanKind::Client
        } else {
            panic!("unexpected span {:?}", span.name)
        };
        assert_eq!(span.span_kind, expected, "kind of {}", span.name);
    }
}

/// Asserts a span's links point at exactly `expected`, in order, and never at
/// `forbidden`.
fn assert_link_ids(span: &SpanData, expected: &[SpanId], forbidden: SpanId) {
    let linked: Vec<SpanId> = span
        .links
        .links
        .iter()
        .map(|link| link.span_context.span_id())
        .collect();
    assert_eq!(linked, expected, "links on {}", span.name);
    assert!(
        !linked.contains(&forbidden),
        "forbidden link on {}",
        span.name
    );
}

fn assert_no_links(span: &SpanData) {
    assert_eq!(
        span.links.links.len(),
        0,
        "expected 0 links on {}",
        span.name
    );
}

/// Independently scoped publisher client with its own HTTP agent, tracer
/// provider and in-memory span exporter.
struct PublisherApp {
    agent: ureq::Agent,
    base: String,
    provider: SdkTracerProvider,
    exporter: InMemorySpanExporter,
    propagator: TraceContextPropagator,
}

impl PublisherApp {
    fn new(address: SocketAddr) -> Self {
        let exporter = InMemorySpanExporter::default();
        let provider = SdkTracerProvider::builder()
            .with_sampler(Sampler::AlwaysOn)
            .with_max_links_per_span(128)
            .with_simple_exporter(exporter.clone())
            .build();
        Self {
            agent: agent(),
            base: format!("http://{address}"),
            provider,
            exporter,
            propagator: TraceContextPropagator::new(),
        }
    }

    /// `vendor_tag: None` keeps the SDK's default empty vendor state, which the
    /// SDK injects as `"tracestate": ""`.
    fn inject_origin(&self, span_context: &SpanContext, vendor_tag: Option<&str>) -> Value {
        let state = vendor_tag.map_or_else(TraceState::default, |tag| {
            TraceState::from_key_value([("pub", tag)]).unwrap()
        });
        let with_state = SpanContext::new(
            span_context.trace_id(),
            span_context.span_id(),
            span_context.trace_flags(),
            false,
            state,
        );
        let cx = Context::new().with_remote_span_context(with_state);
        let mut carrier = MapCarrier(BTreeMap::new());
        self.propagator.inject_context(&cx, &mut carrier);
        let traceparent = carrier.0.remove("traceparent").unwrap();
        let tracestate = carrier.0.remove("tracestate");
        match tracestate {
            Some(ts) => json!({ "traceparent": traceparent, "tracestate": ts }),
            None => json!({ "traceparent": traceparent }),
        }
    }

    /// Creates a fresh root `Producer` span (`publish`), injects its W3C origin
    /// into JSON `trace_context`, and sends a separate HTTP hop `traceparent`
    /// header from a distinct HTTP client span to prove pachinko stores the
    /// JSON origin rather than the transport header.
    fn publish_traced(
        &self,
        spec: RecordSpec<'_>,
        vendor_tag: Option<&str>,
    ) -> (u16, Value, SpanContext) {
        let tracer = self.provider.tracer("publisher-service");
        let empty = Context::new();

        let mut send_span = tracer
            .span_builder(format!(
                "publish {}/{}@{}",
                spec.pocket, spec.key, spec.rank
            ))
            .with_kind(SpanKind::Producer)
            .with_attributes([
                KeyValue::new("pachinko.pocket", spec.pocket.to_owned()),
                KeyValue::new("pachinko.record_key", spec.key.to_owned()),
                KeyValue::new("pachinko.rank", spec.rank),
            ])
            .start_with_context(&tracer, &empty);
        let origin_sc = send_span.span_context().clone();
        let trace_json = self.inject_origin(&origin_sc, vendor_tag);

        let mut hop_span = tracer
            .span_builder(format!(
                "http.put {}/{}@{}",
                spec.pocket, spec.key, spec.rank
            ))
            .with_kind(SpanKind::Client)
            .start_with_context(&tracer, &empty);
        let hop_sc = hop_span.span_context().clone();
        assert_ne!(
            hop_sc.trace_id(),
            origin_sc.trace_id(),
            "HTTP hop trace must be independent of origin trace"
        );
        let hop_cx = Context::new().with_remote_span_context(hop_sc);
        let mut hop_headers = MapCarrier(BTreeMap::new());
        self.propagator.inject_context(&hop_cx, &mut hop_headers);
        let hop_traceparent = hop_headers.0.remove("traceparent").unwrap();

        let body = json!({
            "rank": spec.rank,
            "payload": STANDARD.encode(spec.payload),
            "trace_context": trace_json,
        });
        let path = format!(
            "/pockets/{}/records/{}",
            encode(spec.pocket),
            encode(spec.key)
        );
        let (status, reply) = self.send_json(
            "PUT",
            &path,
            &body,
            Some(("traceparent", hop_traceparent.as_str())),
        );
        hop_span.end();
        send_span.end();
        (status, reply, origin_sc)
    }

    fn publish_without_json_context(
        &self,
        spec: RecordSpec<'_>,
        http_traceparent: Option<&str>,
    ) -> (u16, Value) {
        let body = json!({
            "rank": spec.rank,
            "payload": STANDARD.encode(spec.payload),
        });
        let path = format!(
            "/pockets/{}/records/{}",
            encode(spec.pocket),
            encode(spec.key)
        );
        self.send_json(
            "PUT",
            &path,
            &body,
            http_traceparent.map(|tp| ("traceparent", tp)),
        )
    }

    fn publish_raw(&self, method: &str, path: &str, body: &Value) -> (u16, Value) {
        self.send_json(method, path, body, None)
    }

    fn make_batch_row_origin(&self, label: &str, vendor_tag: &str) -> (Value, SpanContext) {
        let tracer = self.provider.tracer("publisher-service");
        let empty = Context::new();
        let mut span = tracer
            .span_builder(format!("publish.row {label}"))
            .with_kind(SpanKind::Producer)
            .start_with_context(&tracer, &empty);
        let sc = span.span_context().clone();
        let wire = self.inject_origin(&sc, Some(vendor_tag));
        span.end();
        (wire, sc)
    }

    fn send_json(
        &self,
        method: &str,
        path: &str,
        body: &Value,
        extra_header: Option<(&str, &str)>,
    ) -> (u16, Value) {
        let url = format!("{}{path}", self.base);
        let raw = body.to_string();
        let response = match method {
            "PUT" => {
                let mut req = self
                    .agent
                    .put(&url)
                    .header("content-type", "application/json");
                if let Some((k, v)) = extra_header {
                    req = req.header(k, v);
                }
                req.send(&raw)
            }
            "POST" => {
                let mut req = self
                    .agent
                    .post(&url)
                    .header("content-type", "application/json");
                if let Some((k, v)) = extra_header {
                    req = req.header(k, v);
                }
                req.send(&raw)
            }
            other => panic!("unexpected method {other}"),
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

    fn finished_spans(&self) -> Vec<SpanData> {
        self.provider.force_flush().unwrap();
        self.exporter.get_finished_spans().unwrap()
    }
}

/// Independently scoped consumer client with its own HTTP agent, tracer
/// provider and in-memory span exporter. Extracts trace context strictly from
/// the HTTP JSON replies.
struct ConsumerApp {
    name: &'static str,
    agent: ureq::Agent,
    base: String,
    provider: SdkTracerProvider,
    exporter: InMemorySpanExporter,
    propagator: TraceContextPropagator,
}

impl ConsumerApp {
    fn new(name: &'static str, address: SocketAddr) -> Self {
        let exporter = InMemorySpanExporter::default();
        let provider = SdkTracerProvider::builder()
            .with_sampler(Sampler::AlwaysOn)
            .with_max_links_per_span(128)
            .with_simple_exporter(exporter.clone())
            .build();
        Self {
            name,
            agent: agent(),
            base: format!("http://{address}"),
            provider,
            exporter,
            propagator: TraceContextPropagator::new(),
        }
    }

    /// Extracts an OpenTelemetry `SpanContext` strictly from one record's JSON
    /// `trace_context` object using `TraceContextPropagator`.
    fn extract_from_record(&self, record: &Value) -> Option<SpanContext> {
        let tc = record.get("trace_context")?;
        let mut map = BTreeMap::new();
        if let Some(tp) = tc.get("traceparent").and_then(Value::as_str) {
            map.insert(String::from("traceparent"), tp.to_owned());
        }
        if let Some(ts) = tc.get("tracestate").and_then(Value::as_str) {
            map.insert(String::from("tracestate"), ts.to_owned());
        }
        // Extract against an empty context so a malformed reply can never fall
        // back to an ambient context.
        let extracted = self
            .propagator
            .extract_with_context(&Context::new(), &MapCarrier(map));
        let sc = extracted.span().span_context().clone();
        assert!(sc.is_valid(), "extracted SpanContext must be valid");
        assert!(sc.is_remote(), "extracted SpanContext must be remote");
        Some(sc)
    }

    fn post_json(&self, path: &str, body: &Value) -> (u16, Value) {
        let url = format!("{}{path}", self.base);
        let raw = body.to_string();
        let mut response = self
            .agent
            .post(&url)
            .header("content-type", "application/json")
            .send(&raw)
            .unwrap();
        let status = response.status().as_u16();
        let text = response.body_mut().read_to_string().unwrap();
        (status, serde_json::from_str(&text).unwrap())
    }

    fn pull(&self, consumer_id: &str, limit: i64) -> (u16, Value) {
        self.post_json(
            &format!("/consumers/{consumer_id}/pull"),
            &json!({ "limit": limit }),
        )
    }

    fn lease_read(&self, consumer_id: &str) -> (u16, Value) {
        let url = format!("{}/consumers/{consumer_id}/lease", self.base);
        let mut response = self.agent.get(&url).call().unwrap();
        let status = response.status().as_u16();
        let text = response.body_mut().read_to_string().unwrap();
        let value = if text.is_empty() {
            Value::Null
        } else {
            serde_json::from_str(&text).unwrap()
        };
        (status, value)
    }

    fn ack(&self, consumer_id: &str, lease_id: &str, key: &str) -> (u16, Value) {
        self.post_json(
            &format!("/leases/{lease_id}/ack"),
            &json!({ "consumer_id": consumer_id, "record_key": key }),
        )
    }

    fn release(&self, consumer_id: &str, lease_id: &str) -> (u16, Value) {
        self.post_json(
            &format!("/leases/{lease_id}/release"),
            &json!({ "consumer_id": consumer_id }),
        )
    }

    fn process_one_record(
        &self,
        (consumer_id, lease_id, pocket): (&str, &str, &str),
        rec: &Value,
        ack_each: bool,
    ) {
        let tracer = self.provider.tracer(self.name);
        let empty = Context::new();
        let key = rec["record_key"].as_str().unwrap();
        let rank = rec["rank"].as_i64().unwrap();
        let origin = self.extract_from_record(rec);
        let links = origin
            .clone()
            .map(|sc| vec![Link::new(sc, Vec::new(), 0)])
            .unwrap_or_default();

        let mut process_span = tracer
            .span_builder(format!("process {pocket}/{key}@{rank}"))
            .with_kind(SpanKind::Consumer)
            .with_links(links)
            .start_with_context(&tracer, &empty);
        let process_cx =
            Context::new().with_remote_span_context(process_span.span_context().clone());

        if ack_each {
            let settle_links = origin
                .map(|sc| vec![Link::new(sc, Vec::new(), 0)])
                .unwrap_or_default();
            let mut settle_span = tracer
                .span_builder(format!("settle.ack {pocket}/{key}@{rank}"))
                .with_kind(SpanKind::Client)
                .with_links(settle_links)
                .start_with_context(&tracer, &process_cx);
            let (ack_status, ack_reply) = self.ack(consumer_id, lease_id, key);
            assert_eq!((ack_status, &ack_reply["outcome"]), (200, &json!("acked")));
            settle_span.end();
        }
        process_span.end();
    }

    fn pull_and_process(
        &self,
        consumer_id: &str,
        limit: i64,
        ack_each: bool,
        release_after: bool,
    ) -> Value {
        let (status, batch) = self.pull(consumer_id, limit);
        assert_eq!(status, 200, "pull failed: {batch}");
        assert_eq!(batch["outcome"], "batch", "expected batch: {batch}");

        let lease_id = batch["lease_id"].as_str().unwrap();
        let pocket = batch["pocket_key"].as_str().unwrap();
        let records = batch["records"].as_array().unwrap();

        let tracer = self.provider.tracer(self.name);
        let empty = Context::new();
        let receive_links: Vec<Link> = records
            .iter()
            .filter_map(|rec| {
                let sc = self.extract_from_record(rec)?;
                let key = rec["record_key"].as_str().unwrap().to_owned();
                let rank = rec["rank"].as_i64().unwrap();
                Some(Link::new(
                    sc,
                    vec![
                        KeyValue::new("pachinko.record_key", key),
                        KeyValue::new("pachinko.rank", rank),
                    ],
                    0,
                ))
            })
            .collect();

        let mut receive_span = tracer
            .span_builder(format!("receive {pocket}"))
            .with_kind(SpanKind::Client)
            .with_links(receive_links)
            .start_with_context(&tracer, &empty);
        receive_span.end();

        for rec in records {
            self.process_one_record((consumer_id, lease_id, pocket), rec, ack_each);
        }
        if release_after {
            let (rel_status, _) = self.release(consumer_id, lease_id);
            assert_eq!(rel_status, 200);
        }
        batch
    }

    fn finished_spans(&self) -> Vec<SpanData> {
        self.provider.force_flush().unwrap();
        self.exporter.get_finished_spans().unwrap()
    }
}

fn dump_spans(out: &mut dyn std::io::Write, role: &str, spans: &[SpanData]) {
    assert_kinds(spans);
    for span in spans {
        let links: Vec<String> = span
            .links
            .links
            .iter()
            .map(|l| {
                format!(
                    "{}:{}[ts={}]",
                    l.span_context.trace_id(),
                    l.span_context.span_id(),
                    l.span_context.trace_state().header()
                )
            })
            .collect();
        let parent = if span.parent_span_id == SpanId::INVALID {
            String::from("none")
        } else {
            span.parent_span_id.to_string()
        };
        writeln!(
            out,
            "  [{role}] name={:?} kind={:?} trace={} span={} parent={} links=[{}]",
            span.name,
            span.span_kind,
            span.span_context.trace_id(),
            span.span_context.span_id(),
            parent,
            links.join(", ")
        )
        .unwrap();
    }
}

async fn with_server(flags: &[&str], drive: fn(SocketAddr, &mut dyn std::io::Write)) {
    let mut args = vec!["--listen", "127.0.0.1:0"];
    args.extend_from_slice(flags);
    let config = ServeConfig::parse(args).unwrap();
    let listener = TcpListener::bind(config.listen()).await.unwrap();
    let address = listener.local_addr().unwrap();
    let (stop, stopped) = watch::channel(());
    let client = async move {
        tokio::task::block_in_place(|| {
            let mut stdout = std::io::stdout().lock();
            drive(address, &mut stdout);
        });
        drop(stop);
        Instant::now()
    };
    let server = tokio::time::timeout(STOP_BOUND * 3, pachinko::serve(listener, &config, stopped));
    let (outcome, stop_sent) = tokio::join!(server, client);
    assert_eq!(outcome.expect("serve did not stop in time"), Ok(()));
    assert!(stop_sent.elapsed() < STOP_BOUND, "stopped in time");
}

fn scenario_1_publish_pull_ack(addr: SocketAddr, out: &mut dyn std::io::Write) {
    writeln!(out, "\n=== Scenario 1: publish -> pull -> ack ===").unwrap();
    let publisher = PublisherApp::new(addr);
    let consumer = ConsumerApp::new("consumer-1", addr);

    let spec = RecordSpec {
        pocket: "orders",
        key: "o-1",
        rank: 1,
        payload: b"v1",
    };
    let (status, reply, origin_sc) = publisher.publish_traced(spec, Some("s1"));
    assert_eq!((status, &reply["outcome"]), (200, &json!("created")));

    let batch = consumer.pull_and_process("c1", 10, true, true);
    assert_eq!(batch["records"][0]["trace_context"]["tracestate"], "pub=s1");

    let pub_spans = publisher.finished_spans();
    let con_spans = consumer.finished_spans();
    dump_spans(out, "publisher", &pub_spans);
    dump_spans(out, "consumer-1", &con_spans);

    let receive = find_span(&con_spans, "receive orders");
    let process = find_span(&con_spans, "process orders/o-1@1");
    let settle = find_span(&con_spans, "settle.ack orders/o-1@1");

    assert_ne!(process.span_context.trace_id(), origin_sc.trace_id());
    assert_eq!(receive.parent_span_id, SpanId::INVALID);
    assert_eq!(process.parent_span_id, SpanId::INVALID);
    assert_eq!(
        settle.span_context.trace_id(),
        process.span_context.trace_id()
    );
    assert_eq!(settle.parent_span_id, process.span_context.span_id());
    for span in [receive, process, settle] {
        assert_single_link(span, &origin_sc, "pub=s1");
    }
    let publish = find_span(&pub_spans, "publish orders/o-1@1");
    assert_eq!(
        (
            publish.span_context.trace_id(),
            publish.span_context.span_id()
        ),
        (origin_sc.trace_id(), origin_sc.span_id()),
        "the exported publisher span is the stored origin"
    );
    scenario_1b_sdk_default_empty_tracestate(&publisher, &consumer, spec);
    writeln!(
        out,
        "  ASSERT OK: publish origin {}:{} linked across receive/process/settle; settle parent = process {}",
        origin_sc.trace_id(),
        origin_sc.span_id(),
        process.span_context.span_id()
    )
    .unwrap();
}

/// SDK-default injection (no vendor state) sends `"tracestate": ""`, which
/// W3C requires a receiver to accept; it must round-trip.
fn scenario_1b_sdk_default_empty_tracestate(
    publisher: &PublisherApp,
    consumer: &ConsumerApp,
    spec: RecordSpec<'_>,
) {
    let plain = RecordSpec {
        key: "o-2",
        payload: b"v2",
        ..spec
    };
    let (status, reply, origin_plain) = publisher.publish_traced(plain, None);
    assert_eq!(status, 200, "empty tracestate refused: {reply}");
    let batch = consumer.pull_and_process("c1", 10, true, true);
    assert_eq!(batch["records"][0]["trace_context"]["tracestate"], "");
    let con_spans = consumer.finished_spans();
    assert_single_link(
        find_span(&con_spans, "process orders/o-2@1"),
        &origin_plain,
        "",
    );
}

fn scenario_2a_queued_supersede(publisher: &PublisherApp, consumer: &ConsumerApp) -> SpanContext {
    let q1 = RecordSpec {
        pocket: "p-queued",
        key: "k-q",
        rank: 1,
        payload: b"q1",
    };
    let q2 = RecordSpec {
        rank: 2,
        payload: b"q2",
        ..q1
    };
    let (s, r, origin_q1) = publisher.publish_traced(q1, Some("q1"));
    assert_eq!((s, &r["outcome"]), (200, &json!("created")));
    let (s, r, origin_q2) = publisher.publish_traced(q2, Some("q2"));
    assert_eq!((s, &r["outcome"]), (200, &json!("superseded")));
    assert_ne!(origin_q1.trace_id(), origin_q2.trace_id());

    let batch = consumer.pull_and_process("c-q", 10, true, true);
    assert_eq!(batch["records"].as_array().unwrap().len(), 1);
    assert_eq!(batch["records"][0]["rank"], 2);
    assert_eq!(batch["records"][0]["trace_context"]["tracestate"], "pub=q2");
    origin_q2
}

fn scenario_2b_defer_behind_held(
    publisher: &PublisherApp,
    consumer_1: &ConsumerApp,
    consumer_2: &ConsumerApp,
) -> (SpanContext, SpanContext) {
    let a = RecordSpec {
        pocket: "p-held",
        key: "k-h",
        rank: 1,
        payload: b"A",
    };
    let b = RecordSpec {
        rank: 2,
        payload: b"B",
        ..a
    };
    let (s, r, origin_a) = publisher.publish_traced(a, Some("a"));
    assert_eq!((s, &r["outcome"]), (200, &json!("created")));

    let batch_a = consumer_1.pull_and_process("c-held-1", 10, false, false);
    let lease_1 = batch_a["lease_id"].as_str().unwrap();
    assert_eq!(
        batch_a["records"][0]["trace_context"]["tracestate"],
        "pub=a"
    );

    let (s, r, origin_b) = publisher.publish_traced(b, Some("b"));
    assert_eq!((s, &r["outcome"]), (200, &json!("superseded")));
    assert_ne!(origin_a.trace_id(), origin_b.trace_id());

    // Lease-read isolation: held A must retain O_A while B is deferred.
    let (lr_status, lease_reply) = consumer_1.lease_read("c-held-1");
    assert_eq!(lr_status, 200);
    let lease_sc = consumer_1
        .extract_from_record(&lease_reply["records"][0])
        .unwrap();
    assert_eq!(
        (lease_sc.trace_id(), lease_sc.span_id()),
        (origin_a.trace_id(), origin_a.span_id())
    );
    assert_eq!(lease_sc.trace_flags(), origin_a.trace_flags());
    assert_eq!(lease_sc.trace_state().header(), "pub=a");
    assert_eq!(lease_reply["records"][0]["rank"], 1);

    assert_eq!(consumer_1.ack("c-held-1", lease_1, "k-h").0, 200);
    let (rel_s, rel_reply) = consumer_1.release("c-held-1", lease_1);
    assert_eq!((rel_s, &rel_reply["pocket"]), (200, &json!("queued")));

    let batch_b = consumer_2.pull_and_process("c-held-2", 10, true, true);
    assert_eq!(batch_b["records"][0]["rank"], 2);
    assert_eq!(
        batch_b["records"][0]["trace_context"]["tracestate"],
        "pub=b"
    );
    (origin_a, origin_b)
}

fn scenario_2_supersede_and_defer_behind_held(addr: SocketAddr, out: &mut dyn std::io::Write) {
    writeln!(
        out,
        "\n=== Scenario 2: supersede (queued) and defer-behind-held (distinct publish origins) ==="
    )
    .unwrap();
    let publisher = PublisherApp::new(addr);
    let consumer_1 = ConsumerApp::new("consumer-1", addr);
    let consumer_2 = ConsumerApp::new("consumer-2", addr);

    let origin_q2 = scenario_2a_queued_supersede(&publisher, &consumer_1);
    let (origin_a, origin_b) = scenario_2b_defer_behind_held(&publisher, &consumer_1, &consumer_2);

    let pub_spans = publisher.finished_spans();
    let c1_spans = consumer_1.finished_spans();
    let c2_spans = consumer_2.finished_spans();
    dump_spans(out, "publisher", &pub_spans);
    dump_spans(out, "consumer-1", &c1_spans);
    dump_spans(out, "consumer-2", &c2_spans);

    assert_single_link(
        find_span(&c1_spans, "process p-queued/k-q@2"),
        &origin_q2,
        "pub=q2",
    );
    assert_single_link(
        find_span(&c1_spans, "process p-held/k-h@1"),
        &origin_a,
        "pub=a",
    );
    assert_single_link(
        find_span(&c2_spans, "process p-held/k-h@2"),
        &origin_b,
        "pub=b",
    );

    writeln!(
        out,
        "  ASSERT OK: queued supersede won O_q2 ({}); held A kept O_A ({}) on lease-read while B deferred; promoted B linked only O_B ({})",
        origin_q2.trace_id(),
        origin_a.trace_id(),
        origin_b.trace_id(),
    )
    .unwrap();
}

fn scenario_3_release_redelivery(addr: SocketAddr, out: &mut dyn std::io::Write) {
    writeln!(
        out,
        "\n=== Scenario 3: release redelivery (one unchanged origin, two linked processing spans) ==="
    )
    .unwrap();
    let publisher = PublisherApp::new(addr);
    let consumer_1 = ConsumerApp::new("consumer-1", addr);
    let consumer_2 = ConsumerApp::new("consumer-2", addr);

    let spec = RecordSpec {
        pocket: "p-redel",
        key: "k-r",
        rank: 1,
        payload: b"retry-me",
    };
    let (s, r, origin_r) = publisher.publish_traced(spec, Some("r1"));
    assert_eq!((s, &r["outcome"]), (200, &json!("created")));

    let batch_1 = consumer_1.pull_and_process("c-r1", 10, false, true);
    let batch_2 = consumer_2.pull_and_process("c-r2", 10, true, true);
    assert_eq!(
        batch_1["records"][0]["trace_context"],
        batch_2["records"][0]["trace_context"]
    );

    let pub_spans = publisher.finished_spans();
    let c1_spans = consumer_1.finished_spans();
    let c2_spans = consumer_2.finished_spans();
    dump_spans(out, "publisher", &pub_spans);
    dump_spans(out, "consumer-1", &c1_spans);
    dump_spans(out, "consumer-2", &c2_spans);

    let p1 = find_span(&c1_spans, "process p-redel/k-r@1");
    let p2 = find_span(&c2_spans, "process p-redel/k-r@1");
    assert_ne!(p1.span_context.trace_id(), p2.span_context.trace_id());
    assert_ne!(p1.span_context.span_id(), p2.span_context.span_id());
    assert_ne!(p1.span_context.trace_id(), origin_r.trace_id());
    assert_ne!(p2.span_context.trace_id(), origin_r.trace_id());
    assert_single_link(p1, &origin_r, "pub=r1");
    assert_single_link(p2, &origin_r, "pub=r1");

    writeln!(
        out,
        "  ASSERT OK: attempt 1 ({}:{}) and attempt 2 ({}:{}) both link unchanged origin {}:{}",
        p1.span_context.trace_id(),
        p1.span_context.span_id(),
        p2.span_context.trace_id(),
        p2.span_context.span_id(),
        origin_r.trace_id(),
        origin_r.span_id(),
    )
    .unwrap();
}

/// Publishes scenario 4's mixed-context batch (two ranks of `k1`, an untraced
/// `k2` and a traced `k3`) with a separate HTTP transport `traceparent`, and
/// returns the winning `k1` origin, the `k3` origin and the transport hop.
fn send_mixed_batch(publisher: &PublisherApp) -> (SpanContext, SpanContext, SpanContext) {
    let (wire_o1, origin_1) = publisher.make_batch_row_origin("k1@1", "b1");
    let (wire_o2, origin_2) = publisher.make_batch_row_origin("k1@2", "b2");
    let (wire_o3, origin_3) = publisher.make_batch_row_origin("k3@1", "b3");
    let (hop_wire, hop_origin) = publisher.make_batch_row_origin("batch-hop", "hop");
    assert_ne!(origin_1.trace_id(), origin_2.trace_id());
    assert_ne!(origin_2.trace_id(), origin_3.trace_id());

    let body = json!({
        "records": [
            { "pocket_key": "p-batch", "record_key": "k1", "rank": 1, "payload": STANDARD.encode(b"r1"), "trace_context": wire_o1 },
            { "pocket_key": "p-batch", "record_key": "k1", "rank": 2, "payload": STANDARD.encode(b"r2"), "trace_context": wire_o2 },
            { "pocket_key": "p-batch", "record_key": "k2", "rank": 1, "payload": STANDARD.encode(b"no-ctx") },
            { "pocket_key": "p-batch", "record_key": "k3", "rank": 1, "payload": STANDARD.encode(b"r3"), "trace_context": wire_o3 },
        ]
    });
    // A batch transport header must never become any row's stored origin.
    let hop_traceparent = hop_wire["traceparent"].as_str().unwrap();
    let (status, reply) = publisher.send_json(
        "POST",
        "/records",
        &body,
        Some(("traceparent", hop_traceparent)),
    );
    assert_eq!(status, 200);
    assert_eq!(
        reply["outcomes"],
        json!(["created", "superseded", "new_key", "new_key"])
    );
    (origin_2, origin_3, hop_origin)
}

fn scenario_4_mixed_context_batch(addr: SocketAddr, out: &mut dyn std::io::Write) {
    writeln!(
        out,
        "\n=== Scenario 4: mixed-context batch publish (POST /records) and batch pull ==="
    )
    .unwrap();
    let publisher = PublisherApp::new(addr);
    let consumer = ConsumerApp::new("consumer-batch", addr);

    let (origin_2, origin_3, hop_origin) = send_mixed_batch(&publisher);

    let batch = consumer.pull_and_process("c-batch", 10, true, true);
    let recs = batch["records"].as_array().unwrap();
    assert_eq!(recs.len(), 3);
    assert_eq!(
        (&recs[0]["record_key"], &recs[0]["rank"]),
        (&json!("k1"), &json!(2))
    );
    assert!(recs[1].get("trace_context").is_none());
    assert_eq!(recs[2]["record_key"], "k3");
    assert_eq!(recs[2]["trace_context"]["tracestate"], "pub=b3");

    let pub_spans = publisher.finished_spans();
    let con_spans = consumer.finished_spans();
    dump_spans(out, "publisher", &pub_spans);
    dump_spans(out, "consumer-batch", &con_spans);

    assert_link_ids(
        find_span(&con_spans, "receive p-batch"),
        &[origin_2.span_id(), origin_3.span_id()],
        hop_origin.span_id(),
    );
    assert_single_link(
        find_span(&con_spans, "process p-batch/k3@1"),
        &origin_3,
        "pub=b3",
    );
    assert_single_link(
        find_span(&con_spans, "process p-batch/k1@2"),
        &origin_2,
        "pub=b2",
    );
    assert_no_links(find_span(&con_spans, "process p-batch/k2@1"));

    writeln!(
        out,
        "  ASSERT OK: batch pull kept winning k1 origin O_2 ({}) and 0 links for k2",
        origin_2.trace_id()
    )
    .unwrap();
}

fn scenario_5_no_context_control(addr: SocketAddr, out: &mut dyn std::io::Write) {
    writeln!(
        out,
        "\n=== Scenario 5: no-context control (HTTP traceparent header ignored as origin) ==="
    )
    .unwrap();
    let publisher = PublisherApp::new(addr);
    let consumer = ConsumerApp::new("consumer-control", addr);

    let spec = RecordSpec {
        pocket: "p-ctrl",
        key: "k-none",
        rank: 1,
        payload: b"plain",
    };
    let (status, reply) = publisher.publish_without_json_context(
        spec,
        Some("00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01"),
    );
    assert_eq!((status, &reply["outcome"]), (200, &json!("created")));

    let batch = consumer.pull_and_process("c-ctrl", 10, false, false);
    assert!(batch["records"][0].get("trace_context").is_none());

    let (lr_status, lease_reply) = consumer.lease_read("c-ctrl");
    assert_eq!(lr_status, 200);
    assert!(lease_reply["records"][0].get("trace_context").is_none());

    let lease_id = batch["lease_id"].as_str().unwrap();
    assert_eq!(consumer.ack("c-ctrl", lease_id, "k-none").0, 200);
    assert_eq!(consumer.release("c-ctrl", lease_id).0, 200);

    let con_spans = consumer.finished_spans();
    dump_spans(out, "consumer-control", &con_spans);

    assert_no_links(find_span(&con_spans, "receive p-ctrl"));
    assert_no_links(find_span(&con_spans, "process p-ctrl/k-none@1"));

    writeln!(
        out,
        "  ASSERT OK: HTTP traceparent header was not stored; pull/lease omitted trace_context; consumer spans have 0 links"
    )
    .unwrap();
}

fn scenario_6a_single_put_validation(publisher: &PublisherApp) {
    let valid_tp = "00-11111111111111111111111111111111-2222222222222222-01";
    let bad_traceparents = [
        "00-00000000000000000000000000000000-1111111111111111-01",
        "00-11111111111111111111111111111111-0000000000000000-01",
        "ff-11111111111111111111111111111111-2222222222222222-01",
        "00-1111111111111111111111111111111A-2222222222222222-01",
        "00-1234-5678-01",
    ];
    for bad_tp in bad_traceparents {
        let body = json!({
            "rank": 1,
            "payload": STANDARD.encode(b"x"),
            "trace_context": { "traceparent": bad_tp }
        });
        let (status, reply) = publisher.publish_raw("PUT", "/pockets/p-val/records/k", &body);
        assert_eq!((status, &reply["error"]), (400, &json!("bad_request")));
    }

    let oversized_ts = format!("v={}", "a".repeat(511));
    for bad_tc in [
        json!({ "traceparent": valid_tp, "tracestate": "Upper=1" }),
        json!({ "traceparent": valid_tp, "tracestate": "a=1,a=2" }),
        json!({ "traceparent": valid_tp, "tracestate": "noequals" }),
        json!({ "traceparent": valid_tp, "tracestate": format!("k=v{}", ",".repeat(32)) }),
        json!({ "tracestate": "foo=bar" }),
        json!({ "traceparent": valid_tp, "baggage": "secret=1" }),
        json!({ "traceparent": valid_tp, "tracestate": oversized_ts }),
    ] {
        let body = json!({
            "rank": 1,
            "payload": STANDARD.encode(b"x"),
            "trace_context": bad_tc
        });
        let (status, reply) = publisher.publish_raw("PUT", "/pockets/p-val/records/k", &body);
        assert_eq!((status, &reply["error"]), (400, &json!("bad_request")));
    }
}

fn scenario_6b_batch_validation_and_order(publisher: &PublisherApp, consumer: &ConsumerApp) {
    let valid_tp = "00-11111111111111111111111111111111-2222222222222222-01";
    let (status, reply) = publisher.publish_raw(
        "POST",
        "/records",
        &json!({
            "records": [
                { "pocket_key": "p-val", "record_key": "good", "rank": 1, "payload": STANDARD.encode(b"ok"), "trace_context": { "traceparent": valid_tp } },
                { "pocket_key": "p-val", "record_key": "bad", "rank": 1, "payload": STANDARD.encode(b"ok"), "trace_context": { "traceparent": "ff-11111111111111111111111111111111-2222222222222222-01" } }
            ]
        }),
    );
    assert_eq!((status, &reply["error"]), (400, &json!("bad_request")));
    assert!(reply["message"].as_str().unwrap().contains("row 2:"));

    // Row 1 payload_too_large (> 8 bytes) outranks row 2 W3C-invalid trace_context.
    let (status, reply) = publisher.publish_raw(
        "POST",
        "/records",
        &json!({
            "records": [
                { "pocket_key": "p-val", "record_key": "big", "rank": 1, "payload": STANDARD.encode(b"0123456789") },
                { "pocket_key": "p-val", "record_key": "bad", "rank": 1, "payload": STANDARD.encode(b"ok"), "trace_context": { "traceparent": "bad" } }
            ]
        }),
    );
    assert_eq!(
        (status, &reply["error"]),
        (413, &json!("payload_too_large"))
    );

    // Swapped rows: a row-by-row validator would answer 400 for row 1 here.
    let (status, reply) = publisher.publish_raw(
        "POST",
        "/records",
        &json!({
            "records": [
                { "pocket_key": "p-val", "record_key": "bad", "rank": 1, "payload": STANDARD.encode(b"ok"), "trace_context": { "traceparent": "bad" } },
                { "pocket_key": "p-val", "record_key": "big", "rank": 1, "payload": STANDARD.encode(b"0123456789") }
            ]
        }),
    );
    assert_eq!(
        (status, &reply["error"]),
        (413, &json!("payload_too_large"))
    );

    let (pull_s, pull_reply) = consumer.pull("c-val", 10);
    assert_eq!((pull_s, &pull_reply["outcome"]), (200, &json!("no_pocket")));
}

fn scenario_6_validation_edge_cases(addr: SocketAddr, out: &mut dyn std::io::Write) {
    writeln!(
        out,
        "\n=== Scenario 6: W3C validation and refusal-order edge cases ==="
    )
    .unwrap();
    let publisher = PublisherApp::new(addr);
    let consumer = ConsumerApp::new("consumer-val", addr);
    scenario_6a_single_put_validation(&publisher);
    scenario_6b_batch_validation_and_order(&publisher, &consumer);
    writeln!(
        out,
        "  ASSERT OK: all W3C-invalid traceparent/tracestate/baggage inputs refused 400; payload_too_large outranks trace_context (413); queue untouched (no_pocket)"
    )
    .unwrap();
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn t69_option_c_end_to_end_trace_propagation() {
    with_server(&[], scenario_1_publish_pull_ack).await;
    with_server(&[], scenario_2_supersede_and_defer_behind_held).await;
    with_server(&[], scenario_3_release_redelivery).await;
    with_server(&[], scenario_4_mixed_context_batch).await;
    with_server(&[], scenario_5_no_context_control).await;
    with_server(
        &["--max-payload-bytes", "8"],
        scenario_6_validation_edge_cases,
    )
    .await;
}
