//! The HTTP API: one route per action, JSON bodies with base64 payloads, and one
//! exhaustive map from a refusal to its status and code. `docs/reference/http-api.md`
//! owns the route table.
//!
//! Every handler reads its request, sends one command through the
//! [`QueueHandle`] and turns the answer into a reply. A handler holds nothing the
//! owner needs across an `.await`: the handle is a channel sender.
//!
//! Every route but `/healthz` and `/readyz` runs under [`bounded`], which answers
//! 408 `request_timeout` once its handler has run for `--request-timeout-ms`.

use std::marker::PhantomData;
use std::time::{Duration, Instant};

use axum::body::{Body, Bytes};
use axum::extract::rejection::{BytesRejection, FailedToBufferBody, JsonRejection, PathRejection};
use axum::extract::{DefaultBodyLimit, FromRequest, Path, Request, State};
use axum::http::header::CONTENT_LENGTH;
use axum::http::{StatusCode, Uri};
use axum::middleware::{self, Next};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use libpachinko::{
    ConsumerId, HeldRecord, LeaseActionError, LeaseId, Payload, PocketKey, Publication,
    PublishError, PublishOutcome, PullError, PullOutcome, Rank, RecordKey, Version,
};
use serde::de::value::MapAccessDeserializer;
use serde::de::{DeserializeOwned, Deserializer, MapAccess, Visitor};
use serde::{Deserialize, Serialize};
use tokio::sync::watch;

use crate::ServeConfig;
use crate::actor::{QueueHandle, Readiness, Stopped};

mod batch;
mod lease_read;
mod leases;
mod record_name;
mod trace_context;

/// What every handler shares: the handle to the queue's owner, the readiness
/// `GET /readyz` reports and the request-shape limits.
#[derive(Clone, Debug)]
struct AppState {
    queue: QueueHandle,
    readiness: watch::Receiver<Readiness>,
    limits: Limits,
}
/// The request-shape limits (T27): a request over one is refused for its shape
/// before any row applies, never for want of room.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct Limits {
    /// `--max-batch-rows`: the most rows one batch publish carries.
    batch_rows: usize,
    /// `--max-payload-bytes`: the largest decoded payload of one row or one publish.
    payload_bytes: usize,
    /// `--max-body-bytes`: the largest request body any route reads.
    body_bytes: usize,
}

impl From<&ServeConfig> for Limits {
    fn from(config: &ServeConfig) -> Self {
        Self {
            batch_rows: config.max_batch_rows(),
            payload_bytes: config.max_payload_bytes(),
            body_bytes: config.max_body_bytes(),
        }
    }
}

/// The router over `queue` under `limits`, each request logged at `debug`. Every
/// route but `/healthz` and `/readyz` is bounded at `request_timeout`. The body limit
/// replaces axum's default of 2 MiB on every route.
pub(crate) fn router(
    queue: QueueHandle,
    readiness: watch::Receiver<Readiness>,
    request_timeout: Duration,
    limits: Limits,
) -> Router {
    bounded(api(), request_timeout)
        .route("/healthz", get(healthz))
        .route("/readyz", get(readyz))
        .layer(DefaultBodyLimit::max(limits.body_bytes))
        .layer(middleware::from_fn(log_request))
        .with_state(AppState {
            queue,
            readiness,
            limits,
        })
}

/// The API's routes, each one action. Every route added here runs under the request
/// timeout; `router` adds the unbounded probes after the bound is applied.
fn api() -> Router<AppState> {
    Router::new()
        .route("/records/", put(publish))
        .route("/records/{*name}", put(publish))
        .route("/records", post(batch::publish_batch))
        .route("/consumers/{consumer_id}/pull", post(pull))
        .route("/consumers/{consumer_id}/lease", get(lease_read::lease))
        .route("/leases/{lease_id}/ack", post(leases::ack))
        .route("/leases/{lease_id}/nack", post(leases::nack))
        .route("/leases/{lease_id}/renew", post(leases::renew))
        .route("/leases/{lease_id}/release", post(leases::release))
}

/// `routes` with each handler bounded at `bound`: one that runs longer is dropped
/// and answered 408 `request_timeout`. A command it already sent to the owner is
/// not withdrawn; the owner still applies it.
fn bounded<S>(routes: Router<S>, bound: Duration) -> Router<S>
where
    S: Clone + Send + Sync + 'static,
{
    routes.layer(middleware::from_fn(move |request: Request, next: Next| {
        run_bounded(bound, request, next)
    }))
}

/// Runs `next` on `request` for at most `bound`.
async fn run_bounded(bound: Duration, request: Request, next: Next) -> Response {
    tokio::time::timeout(bound, next.run(request))
        .await
        .unwrap_or_else(|_| Refusal::RequestTimeout(bound).into_response())
}

/// Why a request was refused: one variant per code on the wire.
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
pub(crate) enum Refusal {
    /// A publish carried the stored record's rank, which no publish rule covers:
    /// the specification rejects it, and it changes nothing.
    #[error(
        "rank {rank} equals the stored rank of record {} in pocket {}; a publish at the \
        stored rank is rejected and changes nothing",
        record_name::bounded_key(record_key.as_str()),
        record_name::bounded_key(pocket_key.as_str())
    )]
    EqualRank {
        /// The pocket published into.
        pocket_key: PocketKey,
        /// The record key published.
        record_key: RecordKey,
        /// The rank both the stored record and the publish carry.
        rank: Rank,
    },
    /// A lease action named a lease that has ended or never existed.
    #[error("lease {0} is not active")]
    LeaseNotActive(LeaseId),
    /// A lease action named another consumer's active lease.
    #[error("lease {0} is not this consumer's")]
    LeaseNotYours(LeaseId),
    /// An ack or nack named a `(pocket_key, record_key)` pair the lease does not hold.
    #[error(
        "record {} in pocket {} is not held under this lease",
        record_name::bounded_key(record_key.as_str()),
        record_name::bounded_key(pocket_key.as_str())
    )]
    RecordNotHeld {
        /// The submitted pocket key.
        pocket_key: PocketKey,
        /// The submitted record key.
        record_key: RecordKey,
    },
    /// An ack named a record already nacked under the lease, or a nack one already
    /// acked.
    #[error(
        "record {} in pocket {} is already marked the other way under this lease",
        record_name::bounded_key(record_key.as_str()),
        record_name::bounded_key(pocket_key.as_str())
    )]
    MarkConflict {
        /// The pocket key holding the record.
        pocket_key: PocketKey,
        /// The record key already marked the other way.
        record_key: RecordKey,
    },
    /// The request could not be read: a malformed body, path, record name or payload.
    #[error("{0}")]
    BadRequest(String),
    /// The service is starting or stopping, the queue's owner has stopped, or the
    /// library refused with a variant this map does not know.
    #[error("{0}")]
    NotReady(String),
    /// A batch publish carried more rows than `--max-batch-rows`.
    #[error("the batch has {rows} rows, over the limit of {max} (--max-batch-rows)")]
    TooManyRows {
        /// The rows the batch carried.
        rows: usize,
        /// `--max-batch-rows`.
        max: usize,
    },
    /// A payload decoded to more bytes than `--max-payload-bytes`. The single `PUT`
    /// is row 1.
    #[error(
        "the payload of row {row} is {bytes} bytes, over the limit of {max} \
        (--max-payload-bytes)"
    )]
    PayloadTooLarge {
        /// The row, counted from 1.
        row: usize,
        /// The decoded payload's length.
        bytes: usize,
        /// `--max-payload-bytes`.
        max: usize,
    },
    /// The request body was longer than `--max-body-bytes`, by its `Content-Length`
    /// or as read.
    #[error("the request body is over the limit of {max} bytes (--max-body-bytes)")]
    BodyTooLarge {
        /// `--max-body-bytes`.
        max: usize,
    },
    /// The handler ran past `--request-timeout-ms`; a command it sent may still be
    /// applied.
    #[error(
        "the request took longer than {}ms; a command it sent may still be applied",
        .0.as_millis()
    )]
    RequestTimeout(Duration),
}

impl Refusal {
    /// The status the refusal is answered with.
    pub(crate) const fn status(&self) -> StatusCode {
        match self {
            Self::EqualRank { .. } | Self::LeaseNotActive(_) | Self::MarkConflict { .. } => {
                StatusCode::CONFLICT
            }
            Self::RecordNotHeld { .. } => StatusCode::NOT_FOUND,
            Self::LeaseNotYours(_) => StatusCode::FORBIDDEN,
            Self::BadRequest(_) => StatusCode::BAD_REQUEST,
            Self::NotReady(_) => StatusCode::SERVICE_UNAVAILABLE,
            Self::TooManyRows { .. } | Self::PayloadTooLarge { .. } | Self::BodyTooLarge { .. } => {
                StatusCode::PAYLOAD_TOO_LARGE
            }
            Self::RequestTimeout(_) => StatusCode::REQUEST_TIMEOUT,
        }
    }

    /// The refusal's code on the wire.
    pub(crate) const fn code(&self) -> &'static str {
        match self {
            Self::EqualRank { .. } => "equal_rank",
            Self::LeaseNotActive(_) => "lease_not_active",
            Self::LeaseNotYours(_) => "lease_not_yours",
            Self::RecordNotHeld { .. } => "record_not_held",
            Self::MarkConflict { .. } => "mark_conflict",
            Self::BadRequest(_) => "bad_request",
            Self::NotReady(_) => "not_ready",
            Self::TooManyRows { .. } => "too_many_rows",
            Self::PayloadTooLarge { .. } => "payload_too_large",
            Self::BodyTooLarge { .. } => "body_too_large",
            Self::RequestTimeout(_) => "request_timeout",
        }
    }
}

/// The arm `#[non_exhaustive]` forces on every conversion from a library error:
/// a variant this map does not know answers 503 `not_ready` and logs an error.
fn unmapped(error: &impl std::fmt::Debug) -> Refusal {
    tracing::error!(?error, "a library refusal has no mapping");
    Refusal::NotReady(format!("unmapped library refusal {error:?}"))
}

impl Refusal {
    /// The refusal for a publish error from the library.
    pub(crate) fn from_publish(error: PublishError) -> Self {
        match error {
            PublishError::InvalidRecordName {
                pocket_key,
                record_key,
            } => Self::BadRequest(record_name::invalid_record_name_message(
                pocket_key.as_str(),
                record_key.as_str(),
            )),
            PublishError::EqualRank {
                pocket_key,
                key,
                rank,
            } => Self::EqualRank {
                pocket_key,
                record_key: key,
                rank,
            },
            other => unmapped(&other),
        }
    }
}

/// No pull refusal has a code on the wire. The library's one refusal,
/// [`PullError::LeaseId`], never reaches a handler: the owner stops on it and
/// leaves the pull unanswered. Any that does reach one is the forced arm's.
impl From<PullError> for Refusal {
    fn from(error: PullError) -> Self {
        unmapped(&error)
    }
}

impl From<LeaseActionError> for Refusal {
    fn from(error: LeaseActionError) -> Self {
        match error {
            LeaseActionError::LeaseNotActive(id) => Self::LeaseNotActive(id),
            LeaseActionError::LeaseNotYours(id) => Self::LeaseNotYours(id),
            LeaseActionError::RecordNotHeld {
                pocket_key,
                record_key,
            } => Self::RecordNotHeld {
                pocket_key,
                record_key,
            },
            LeaseActionError::MarkConflict {
                pocket_key,
                record_key,
            } => Self::MarkConflict {
                pocket_key,
                record_key,
            },
            other => unmapped(&other),
        }
    }
}

impl From<Stopped> for Refusal {
    fn from(stopped: Stopped) -> Self {
        Self::NotReady(stopped.to_string())
    }
}

impl Refusal {
    /// The refusal for a body the `Json` extractor rejected: over `max` bytes as
    /// read, told apart by the rejection's type, is 413 `body_too_large`; any other
    /// rejection is 400 `bad_request`.
    fn from_json(rejection: JsonRejection, max: usize) -> Self {
        match rejection {
            JsonRejection::BytesRejection(BytesRejection::FailedToBufferBody(
                FailedToBufferBody::LengthLimitError(_),
            )) => Self::BodyTooLarge { max },
            other => Self::BadRequest(other.body_text()),
        }
    }
}

impl From<PathRejection> for Refusal {
    fn from(rejection: PathRejection) -> Self {
        Self::BadRequest(rejection.body_text())
    }
}

/// A JSON value that must deserialize from a JSON object (map), refusing
/// positional arrays and every other non-object value. `BoundedJson` applies it
/// to every body, and a struct nested inside a body needs it of its own. A
/// newtype around a body needs `#[serde(transparent)]`, because a derived
/// newtype refuses a map.
#[derive(Debug)]
struct JsonObject<T>(T);

/// Visitor for [`JsonObject`]: accepts only a map and hands it to `T`.
struct ObjectVisitor<T>(PhantomData<T>);

impl<'de, T> Visitor<'de> for ObjectVisitor<T>
where
    T: Deserialize<'de>,
{
    type Value = JsonObject<T>;

    fn expecting(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("a JSON object")
    }

    fn visit_map<A>(self, map: A) -> Result<Self::Value, A::Error>
    where
        A: MapAccess<'de>,
    {
        T::deserialize(MapAccessDeserializer::new(map)).map(JsonObject)
    }
}

impl<'de, T> Deserialize<'de> for JsonObject<T>
where
    T: Deserialize<'de>,
{
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        deserializer.deserialize_map(ObjectVisitor(PhantomData))
    }
}

/// A JSON object body no longer than `--max-body-bytes`. A `Content-Length` over
/// the limit is refused before the body is read; a body without one is read up to
/// the limit.
#[derive(Debug)]
struct BoundedJson<T>(T);

impl<T> FromRequest<AppState> for BoundedJson<T>
where
    T: DeserializeOwned + Send,
{
    type Rejection = Refusal;

    async fn from_request(request: Request, state: &AppState) -> Result<Self, Refusal> {
        let max = state.limits.body_bytes;
        let declared = request
            .headers()
            .get(CONTENT_LENGTH)
            .and_then(|length| length.to_str().ok()?.parse::<u64>().ok());
        if declared.is_some_and(|length| length > u64::try_from(max).unwrap_or(u64::MAX)) {
            return Err(Refusal::BodyTooLarge { max });
        }
        // The body is read before its content type is checked, so a body over the
        // limit is 413 whatever it claims to be. The content type is then axum's own
        // decision, made on the request rebuilt around the bytes already read.
        let (parts, body) = request.into_parts();
        let mut body_only = Request::new(body);
        *body_only.extensions_mut() = parts.extensions.clone();
        let bytes = Bytes::from_request(body_only, state)
            .await
            .map_err(|rejection| Refusal::from_json(JsonRejection::from(rejection), max))?;
        Json::<JsonObject<T>>::from_request(Request::from_parts(parts, Body::from(bytes)), state)
            .await
            .map(|Json(JsonObject(body))| Self(body))
            .map_err(|rejection| Refusal::from_json(rejection, max))
    }
}

/// The error body every refusal is answered with.
#[derive(Debug, Serialize)]
struct ErrorBody {
    error: &'static str,
    message: String,
}

impl IntoResponse for Refusal {
    fn into_response(self) -> Response {
        let body = ErrorBody {
            error: self.code(),
            message: self.to_string(),
        };
        (self.status(), Json(body)).into_response()
    }
}

/// The body of `PUT /records/{*name}`. It names no publisher; any unknown field,
/// including the `publisher_id` it once required, is refused with 400 `bad_request`.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct PublishBody {
    rank: i64,
    /// The payload bytes, base64 with the standard alphabet and padding.
    payload: String,
    #[serde(default)]
    trace_context: Option<JsonObject<trace_context::WireTraceContext>>,
}

/// The body of `POST /consumers/{consumer_id}/pull`.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct PullBody {
    limit: i64,
}

/// A publish's reply: the rule that took it.
#[derive(Debug, Serialize)]
struct PublishReply {
    outcome: &'static str,
}

/// One held record on the wire.
#[derive(Debug, Serialize)]
struct RecordReply {
    record_key: String,
    rank: i64,
    payload: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    trace_context: Option<trace_context::TraceContextReply>,
}

impl From<HeldRecord> for RecordReply {
    fn from(record: HeldRecord) -> Self {
        Self {
            record_key: record.key.as_str().to_owned(),
            rank: record.version.rank.get(),
            payload: STANDARD.encode(record.version.payload.as_ref()),
            trace_context: record
                .version
                .trace_context
                .map(trace_context::TraceContextReply::from),
        }
    }
}

/// A pull's reply: a batch under a lease, no pocket, or nothing claimed.
#[derive(Debug, Serialize)]
#[serde(tag = "outcome", rename_all = "snake_case")]
enum PullReply {
    /// The records handed out, oldest first, possibly none.
    Batch {
        lease_id: String,
        pocket_key: String,
        expires_at: u64,
        records: Vec<RecordReply>,
    },
    /// No pocket was queued: data, not an error.
    NoPocket,
    /// `limit < 1` with no active lease: no pocket claimed, data, not an error.
    NothingClaimed,
}

/// The publish outcome's name on the wire.
fn publish_outcome(outcome: PublishOutcome) -> Result<&'static str, Refusal> {
    match outcome {
        PublishOutcome::Created => Ok("created"),
        PublishOutcome::NewKey => Ok("new_key"),
        PublishOutcome::Superseded => Ok("superseded"),
        PublishOutcome::Stale => Ok("stale"),
        other => Err(unmapped(&other)),
    }
}

/// The pull reply for `outcome`, built from the one outcome the owner returned.
fn pull_reply(outcome: PullOutcome) -> Result<PullReply, Refusal> {
    match outcome {
        PullOutcome::Batch {
            lease,
            pocket_key,
            expires_at,
            records,
        } => Ok(PullReply::Batch {
            lease_id: lease.to_string(),
            pocket_key: pocket_key.as_str().to_owned(),
            expires_at: expires_at.as_millis(),
            records: records.into_iter().map(RecordReply::from).collect(),
        }),
        PullOutcome::NoPocketAvailable => Ok(PullReply::NoPocket),
        PullOutcome::NothingClaimed => Ok(PullReply::NothingClaimed),
        other => Err(unmapped(&other)),
    }
}

/// `text` decoded as a base64 payload.
fn payload(text: &str) -> Result<Payload, Refusal> {
    STANDARD
        .decode(text)
        .map(Payload::new)
        .map_err(|error| Refusal::BadRequest(format!("payload is not base64: {error}")))
}

/// `payload`, unless it is longer than `max` bytes: row `row`'s
/// `payload_too_large`.
fn within(row: usize, payload: Payload, max: usize) -> Result<Payload, Refusal> {
    let bytes = payload.as_ref().len();
    if bytes > max {
        return Err(Refusal::PayloadTooLarge { row, bytes, max });
    }
    Ok(payload)
}

/// `GET /healthz`: 200 `ok`.
async fn healthz() -> &'static str {
    "ok"
}

/// `GET /readyz`: 204 with no body while the owner is serving, 503 `not_ready`
/// naming the state before it has begun and from the moment shutdown starts.
async fn readyz(State(state): State<AppState>) -> Result<StatusCode, Refusal> {
    let current = *state.readiness.borrow();
    match current {
        Readiness::Serving => Ok(StatusCode::NO_CONTENT),
        other => Err(Refusal::NotReady(other.to_string())),
    }
}

/// `PUT /records/{*name}`: 200 with the outcome, after validating the body, raw
/// URI record name, decoded payload and optional `trace_context` (decisions 0030
/// and 0033). `PUT /records/` routes here so it runs the body checks first and
/// then always answers 400 `bad_request`, never 200.
async fn publish(
    State(state): State<AppState>,
    uri: Uri,
    BoundedJson(body): BoundedJson<PublishBody>,
) -> Result<Json<PublishReply>, Refusal> {
    let (pocket_key, record_key) = record_name::parse_put_record_name(uri.path())?;
    let payload = within(1, payload(&body.payload)?, state.limits.payload_bytes)?;
    let trace = trace_context::parse(body.trace_context)
        .map_err(|error| Refusal::BadRequest(error.to_string()))?;
    let publication = Publication::new(
        pocket_key,
        record_key,
        Version::new(Rank::new(body.rank), payload, trace),
    );
    let outcome = state
        .queue
        .publish(publication)
        .await?
        .map_err(Refusal::from_publish)?;
    Ok(Json(PublishReply {
        outcome: publish_outcome(outcome)?,
    }))
}

/// `POST /consumers/{consumer_id}/pull`: 200 with a batch, `no_pocket`, or
/// `nothing_claimed`. The consumer id is whatever the path carries: nothing
/// registers one, so an id sent for the first time is accepted.
async fn pull(
    State(state): State<AppState>,
    path: Result<Path<String>, PathRejection>,
    BoundedJson(body): BoundedJson<PullBody>,
) -> Result<Json<PullReply>, Refusal> {
    let Path(id) = path?;
    let outcome = state.queue.pull(ConsumerId::new(id), body.limit).await??;
    Ok(Json(pull_reply(outcome)?))
}

/// One `debug` line per request, after the reply: method, path, status and elapsed
/// milliseconds. At the default `info` level none is written: a per-request `info`
/// line cost PR 39 a third of its publish rate.
async fn log_request(request: Request, next: Next) -> Response {
    let started = Instant::now();
    let method = request.method().clone();
    let path = request.uri().path().to_owned();
    let response = next.run(request).await;
    tracing::debug!(
        %method,
        path,
        status = response.status().as_u16(),
        elapsed_ms = started.elapsed().as_millis(),
        "request"
    );
    response
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use axum::Router;
    use axum::body::to_bytes;
    use axum::http::StatusCode;
    use axum::response::IntoResponse;
    use axum::routing::get;
    use libpachinko::{
        Config, ConsumerId, LeaseActionError, LeaseId, LeaseIdError, Payload, PocketKey,
        Publication, PublishError, PullError, Queue, Rank, RecordKey, TraceContext, Version,
    };
    use serde_json::{Value, json};
    use tokio::net::TcpListener;
    use tokio::sync::watch;

    use axum::Json;
    use axum::body::Body;
    use axum::extract::rejection::JsonRejection;
    use axum::extract::{FromRequest, Request};
    use axum::http::header::CONTENT_TYPE;

    use super::{Limits, Refusal, bounded, router};
    use crate::actor::{self, Readiness, Stopped};
    use crate::{ServeConfig, SystemClock, UuidV7LeaseIds};

    /// How long one request may take before the test fails.
    const BOUND: Duration = Duration::from_secs(5);

    /// Serves `routes` on port 0 while `drive` runs against its base URL with a
    /// blocking client whose every request is bounded, then stops serving.
    async fn serve_while<T: Send>(routes: Router, drive: impl FnOnce(&Probe) -> T + Send) -> T {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let base = format!("http://{}", listener.local_addr().unwrap());
        let server = tokio::spawn(async move { axum::serve(listener, routes).await });
        let agent = ureq::Agent::config_builder()
            .http_status_as_error(false)
            .proxy(None)
            .timeout_global(Some(BOUND))
            .build()
            .into();
        let probe = Probe { agent, base };
        let driven = tokio::task::block_in_place(|| drive(&probe));
        server.abort();
        driven
    }

    /// A blocking client against one test server.
    struct Probe {
        agent: ureq::Agent,
        base: String,
    }

    impl Probe {
        /// The status and body text of `method` on `path`.
        fn send(&self, method: &str, path: &str) -> (u16, String) {
            let url = format!("{}{path}", self.base);
            let response = match method {
                "GET" => self.agent.get(&url).call(),
                "POST" => self.agent.post(&url).send_empty(),
                other => panic!("no such request in this test: {other}"),
            };
            Self::read(response)
        }

        /// The status and body text of `method` on `path` with the JSON `body`.
        fn send_json(&self, method: &str, path: &str, body: &str) -> (u16, String) {
            let url = format!("{}{path}", self.base);
            let response = match method {
                "POST" => self.agent.post(&url),
                "PUT" => self.agent.put(&url),
                other => panic!("no such request in this test: {other}"),
            }
            .header("content-type", "application/json")
            .send(body);
            Self::read(response)
        }

        /// The status and body text of `response`.
        fn read(response: Result<ureq::http::Response<ureq::Body>, ureq::Error>) -> (u16, String) {
            let mut response = response.unwrap();
            let status = response.status().as_u16();
            (status, response.body_mut().read_to_string().unwrap())
        }
    }

    /// The real router over an owner that is never run, so a command is sent and
    /// never answered, with the readiness `readiness` holds; and that owner, which
    /// the caller keeps so that its inbox stays open.
    fn unanswered_router(
        readiness: &watch::Sender<Readiness>,
        bound: Duration,
    ) -> (Router, impl Future + use<>) {
        let lease_ids = UuidV7LeaseIds::seeded(1);
        let queue = Queue::new(Config::default(), SystemClock::new().unwrap(), lease_ids).unwrap();
        let (_stop, stopping) = watch::channel(false);
        let ticks = actor::tick_lane().1;
        let (handle, owner) = actor::start(queue, readiness.clone(), stopping, ticks);
        let limits = Limits::from(&ServeConfig::parse(Vec::<&str>::new()).unwrap());
        (router(handle, readiness.subscribe(), bound, limits), owner)
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn readyz_is_503_until_serving_204_while_serving_and_503_once_stopping() {
        let (readiness, _) = watch::channel(Readiness::Starting);
        let (routes, _owner) = unanswered_router(&readiness, BOUND);
        let not_ready = |state: &str| {
            (
                503,
                json!({"error": "not_ready", "message": state}).to_string(),
            )
        };
        let seen = serve_while(routes, |probe| {
            let starting = probe.send("GET", "/readyz");
            readiness.send_replace(Readiness::Serving);
            let serving = probe.send("GET", "/readyz");
            readiness.send_replace(Readiness::Stopping);
            let stopping = probe.send("GET", "/readyz");
            [starting, serving, stopping]
        })
        .await;
        assert_eq!(
            seen,
            [
                not_ready("starting"),
                (204, String::new()),
                not_ready("stopping")
            ]
        );
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn a_handler_that_never_completes_answers_408_with_the_body() {
        let routes = bounded(
            Router::new().route("/never", get(std::future::pending::<()>)),
            Duration::from_millis(50),
        );
        let (status, body) = serve_while(routes, |probe| probe.send("GET", "/never")).await;
        assert_eq!(status, 408);
        let body: Value = serde_json::from_str(&body).unwrap();
        assert_eq!(
            body,
            json!({
                "error": "request_timeout",
                "message": "the request took longer than 50ms; a command it sent may still be applied"
            })
        );
    }

    /// One batch row, the bodies of the lease actions, and a lease action's path.
    const BATCH: &str =
        r#"{"records": [{"pocket_key": "a", "record_key": "k", "rank": 1, "payload": ""}]}"#;
    const SETTLE: &str = r#"{"consumer_id": "c", "pocket_key": "a", "record_key": "k"}"#;
    const CONSUMER: &str = r#"{"consumer_id": "c"}"#;
    fn lease(action: &str) -> String {
        format!("/leases/00000000-0000-7000-8000-000000000001/{action}")
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn the_api_routes_are_bounded_and_the_probes_answer_beside_them() {
        let (readiness, _) = watch::channel(Readiness::Serving);
        let (routes, _owner) = unanswered_router(&readiness, Duration::from_millis(50));
        let seen = serve_while(routes, |probe| {
            // One line per route in `api()`: a route added there gets a line here.
            [
                probe
                    .send_json("PUT", "/records/a/k", r#"{"rank": 1, "payload": ""}"#)
                    .0,
                probe
                    .send_json("POST", "/consumers/c/pull", r#"{"limit": 1}"#)
                    .0,
                probe.send("GET", "/consumers/c/lease").0,
                probe.send_json("POST", "/records", BATCH).0,
                probe.send_json("POST", &lease("ack"), SETTLE).0,
                probe.send_json("POST", &lease("nack"), SETTLE).0,
                probe.send_json("POST", &lease("renew"), CONSUMER).0,
                probe.send_json("POST", &lease("release"), CONSUMER).0,
                probe.send("GET", "/healthz").0,
                probe.send("GET", "/readyz").0,
            ]
        })
        .await;
        let mut bounded = [408; 10];
        bounded[8] = 200;
        bounded[9] = 204;
        assert_eq!(seen, bounded);
    }

    /// S112 at the owner: a rank outside signed 64-bit range, on either publish route,
    /// is refused before any command reaches the queue's owner. The control, a valid
    /// rank, does reach it, and its command is never answered.
    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn an_out_of_range_rank_never_reaches_the_owner() {
        let (readiness, _) = watch::channel(Readiness::Serving);
        let (handle, mut inbox) = actor::QueueHandle::unowned(1);
        let limits = Limits::from(&ServeConfig::parse(Vec::<&str>::new()).unwrap());
        // One second: a refusal needs far less, even on a loaded runner, and the
        // control's never-answered command answers 408 well inside the client's 5 s.
        let bound = Duration::from_secs(1);
        let routes = router(handle, readiness.subscribe(), bound, limits);
        // `BATCH` with its one row's rank 1 replaced by 2^63.
        let batch_body = BATCH.replace(": 1,", ": 9223372036854775808,");
        let seen = serve_while(routes, |probe| {
            let put = probe
                .send_json(
                    "PUT",
                    "/records/a/k",
                    r#"{"rank": -9223372036854775809, "payload": ""}"#,
                )
                .0;
            let batch = probe.send_json("POST", "/records", &batch_body).0;
            let reached_by_refused = inbox.try_recv().is_ok();
            let control = probe
                .send_json("PUT", "/records/a/k", r#"{"rank": 1, "payload": ""}"#)
                .0;
            let reached_by_control = inbox.try_recv().is_ok();
            (put, batch, reached_by_refused, control, reached_by_control)
        })
        .await;
        assert_eq!(seen, (400, 400, false, 408, true));
    }

    /// Builds a queue with `k1` and `k2` in pocket `a`, with `k1` already held
    /// by consumer `c`, returning the queue and that lease's initial view.
    fn queue_with_one_held_record() -> (actor::ServiceQueue, libpachinko::LeaseView) {
        let mut queue = Queue::new(
            Config::default(),
            SystemClock::new().unwrap(),
            UuidV7LeaseIds::seeded(1),
        )
        .unwrap();
        for key in ["k1", "k2"] {
            let trace = TraceContext::new(key, None).unwrap();
            let version = Version::new(Rank::new(1), Payload::default(), Some(trace));
            let publication = Publication::new(PocketKey::new("a"), RecordKey::new(key), version);
            queue.publish(publication).unwrap();
        }
        let consumer = ConsumerId::new("c");
        queue.pull(&consumer, 1).unwrap();
        let initial = queue.lease_view(&consumer).unwrap();
        (queue, initial)
    }

    /// Scenario 11 (decision 0033): a pull timed out while waiting in the inbox
    /// is skipped once the owner starts, so the lease read shows only the
    /// record already held and the next pull receives the remaining one.
    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn a_lease_read_after_a_lost_pull_shows_only_the_records_already_held() {
        let (queue, initial) = queue_with_one_held_record();
        let (readiness, _) = watch::channel(Readiness::Serving);
        let (_stop, stopping) = watch::channel(false);
        let ticks = actor::tick_lane().1;
        let (handle, owner) = actor::start(queue, readiness.clone(), stopping, ticks);
        let limits = Limits::from(&ServeConfig::parse(Vec::<&str>::new()).unwrap());
        let routes = router(
            handle,
            readiness.subscribe(),
            Duration::from_secs(1),
            limits,
        );
        let runtime = tokio::runtime::Handle::current();

        let (lost, lease_reply, pull_reply) = serve_while(routes, move |probe| {
            let lost = probe
                .send_json("POST", "/consumers/c/pull", r#"{"limit": 1}"#)
                .0;
            let _owner = runtime.spawn(owner);
            let lease_reply = probe.send("GET", "/consumers/c/lease");
            let pull_reply = probe.send_json("POST", "/consumers/c/pull", r#"{"limit": 1}"#);
            (lost, lease_reply, pull_reply)
        })
        .await;

        assert_eq!(lost, 408);
        assert_eq!(lease_reply.0, 200);
        let lease_json: Value = serde_json::from_str(&lease_reply.1).unwrap();
        assert_eq!(
            lease_json,
            json!({
                "lease_id": initial.lease_id.to_string(),
                "pocket_key": "a",
                "expires_at": initial.expires_at.as_millis(),
                "records": [{
                    "record_key": "k1",
                    "rank": 1,
                    "payload": "",
                    "trace_context": {"traceparent": "k1"},
                    "mark": "unsettled"
                }]
            })
        );
        assert_eq!(pull_reply.0, 200);
        let pull_json: Value = serde_json::from_str(&pull_reply.1).unwrap();
        assert_eq!(pull_json["outcome"], json!("batch"));
        assert_eq!(pull_json["lease_id"], json!(initial.lease_id.to_string()));
        assert_eq!(pull_json["pocket_key"], json!("a"));
        assert_eq!(
            pull_json["records"],
            json!([{
                "record_key": "k2",
                "rank": 1,
                "payload": "",
                "trace_context": {"traceparent": "k2"}
            }])
        );
    }

    /// The status and the parsed body `refusal` is answered with.
    async fn answered(refusal: Refusal) -> (StatusCode, Value) {
        let response = refusal.into_response();
        let status = response.status();
        let bytes = to_bytes(response.into_body(), usize::MAX).await.unwrap();
        (status, serde_json::from_slice(&bytes).unwrap())
    }

    async fn assert_answered(refusal: Refusal, status: StatusCode, code: &str) {
        let message = refusal.to_string();
        assert_eq!(
            answered(refusal).await,
            (status, json!({"error": code, "message": message}))
        );
    }

    #[tokio::test]
    async fn equal_rank_is_409_and_says_it_is_rejected() {
        let refusal = Refusal::EqualRank {
            pocket_key: PocketKey::new("pocket"),
            record_key: RecordKey::new("k"),
            rank: Rank::new(3),
        };
        assert_eq!(
            refusal.to_string(),
            "rank 3 equals the stored rank of record \"k\" in pocket \"pocket\"; a publish at the \
            stored rank is rejected and changes nothing"
        );
        assert_answered(refusal, StatusCode::CONFLICT, "equal_rank").await;
    }

    #[tokio::test]
    async fn lease_not_active_is_409() {
        let refusal = Refusal::LeaseNotActive(LeaseId::from_u128(1));
        assert_answered(refusal, StatusCode::CONFLICT, "lease_not_active").await;
    }

    #[tokio::test]
    async fn lease_not_yours_is_403() {
        let refusal = Refusal::LeaseNotYours(LeaseId::from_u128(1));
        assert_answered(refusal, StatusCode::FORBIDDEN, "lease_not_yours").await;
    }

    #[tokio::test]
    async fn record_not_held_is_404() {
        let refusal = Refusal::RecordNotHeld {
            pocket_key: PocketKey::new("a/b"),
            record_key: RecordKey::new("c"),
        };
        assert_eq!(
            refusal.to_string(),
            "record \"c\" in pocket \"a/b\" is not held under this lease"
        );
        assert_ne!(
            refusal.to_string(),
            Refusal::RecordNotHeld {
                pocket_key: PocketKey::new("a"),
                record_key: RecordKey::new("b/c"),
            }
            .to_string()
        );
        assert_answered(refusal, StatusCode::NOT_FOUND, "record_not_held").await;
    }

    #[tokio::test]
    async fn mark_conflict_is_409() {
        let refusal = Refusal::MarkConflict {
            pocket_key: PocketKey::new("pk"),
            record_key: RecordKey::new("k"),
        };
        assert_eq!(
            refusal.to_string(),
            "record \"k\" in pocket \"pk\" is already marked the other way under this lease"
        );
        assert_answered(refusal, StatusCode::CONFLICT, "mark_conflict").await;
    }

    #[tokio::test]
    async fn bad_request_is_400() {
        let refusal = Refusal::BadRequest(String::from("not JSON"));
        assert_answered(refusal, StatusCode::BAD_REQUEST, "bad_request").await;
    }

    #[tokio::test]
    async fn too_many_rows_is_413() {
        let refusal = Refusal::TooManyRows { rows: 5, max: 4 };
        assert_eq!(
            refusal.to_string(),
            "the batch has 5 rows, over the limit of 4 (--max-batch-rows)"
        );
        assert_answered(refusal, StatusCode::PAYLOAD_TOO_LARGE, "too_many_rows").await;
    }

    #[tokio::test]
    async fn payload_too_large_is_413_and_names_the_row() {
        let refusal = Refusal::PayloadTooLarge {
            row: 2,
            bytes: 17,
            max: 16,
        };
        assert_eq!(
            refusal.to_string(),
            "the payload of row 2 is 17 bytes, over the limit of 16 (--max-payload-bytes)"
        );
        assert_answered(refusal, StatusCode::PAYLOAD_TOO_LARGE, "payload_too_large").await;
    }

    #[tokio::test]
    async fn body_too_large_is_413() {
        let refusal = Refusal::BodyTooLarge { max: 128 };
        assert_eq!(
            refusal.to_string(),
            "the request body is over the limit of 128 bytes (--max-body-bytes)"
        );
        assert_answered(refusal, StatusCode::PAYLOAD_TOO_LARGE, "body_too_large").await;
    }

    /// The `Json` extractor's rejection of `body`, under axum's default limit of
    /// 2 MiB.
    async fn rejection(body: Vec<u8>) -> JsonRejection {
        let request = Request::builder()
            .header(CONTENT_TYPE, "application/json")
            .body(Body::from(body))
            .unwrap();
        Json::<Value>::from_request(request, &()).await.unwrap_err()
    }

    #[tokio::test]
    async fn the_length_limit_rejection_is_body_too_large_and_a_parse_one_bad_request() {
        let too_long = rejection(vec![b' '; 2 * 1024 * 1024 + 1]).await;
        assert_eq!(
            Refusal::from_json(too_long, 7),
            Refusal::BodyTooLarge { max: 7 }
        );
        let malformed = rejection(b"{".to_vec()).await;
        assert_eq!(Refusal::from_json(malformed, 7).code(), "bad_request");
    }

    #[tokio::test]
    async fn not_ready_is_503() {
        let refusal = Refusal::from(Stopped::Owner);
        assert_eq!(refusal.to_string(), "the queue's owner has stopped");
        assert_answered(refusal, StatusCode::SERVICE_UNAVAILABLE, "not_ready").await;
    }

    #[tokio::test]
    async fn request_timeout_is_408() {
        let refusal = Refusal::RequestTimeout(Duration::from_secs(30));
        assert_eq!(
            refusal.to_string(),
            "the request took longer than 30000ms; a command it sent may still be applied"
        );
        assert_answered(refusal, StatusCode::REQUEST_TIMEOUT, "request_timeout").await;
    }

    #[tokio::test]
    async fn a_state_other_than_serving_is_503_not_ready_naming_it() {
        let refusal = Refusal::NotReady(Readiness::Starting.to_string());
        assert_answered(refusal, StatusCode::SERVICE_UNAVAILABLE, "not_ready").await;
    }

    /// Each library refusal converted equals its expected refusal, and none hits
    /// the forced arm.
    fn assert_mapped(cases: impl IntoIterator<Item = (Refusal, Refusal)>) {
        for (converted, expected) in cases {
            assert_eq!(converted, expected);
            assert_ne!(
                converted.code(),
                "not_ready",
                "{converted:?} hit the forced arm"
            );
        }
    }

    #[test]
    fn every_publish_refusal_has_its_own_mapping() {
        let (pocket, key, rank) = (PocketKey::new("q"), RecordKey::new("k"), Rank::new(1));
        let invalid = PublishError::InvalidRecordName {
            pocket_key: PocketKey::new(""),
            record_key: RecordKey::new("k"),
        };
        let invalid_msg = invalid.to_string();
        assert_mapped([
            (
                Refusal::from_publish(invalid),
                Refusal::BadRequest(invalid_msg),
            ),
            (
                Refusal::from_publish(PublishError::EqualRank {
                    pocket_key: pocket.clone(),
                    key: key.clone(),
                    rank,
                }),
                Refusal::EqualRank {
                    pocket_key: pocket,
                    record_key: key,
                    rank,
                },
            ),
        ]);
    }

    #[test]
    fn from_publish_bounds_long_invalid_record_name_keys() {
        let huge = "p".repeat(100_000);
        let err = PublishError::InvalidRecordName {
            pocket_key: PocketKey::new(huge.clone()),
            record_key: RecordKey::new("k"),
        };
        assert!(err.to_string().contains(&huge));
        let refusal = Refusal::from_publish(err);
        let message = refusal.to_string();
        assert_eq!(refusal.code(), "bad_request");
        assert!(message.len() <= 1_200, "got {} bytes", message.len());
        assert!(message.contains("... (100000 bytes)"), "{message}");

        let del = "\u{7f}".repeat(100_000);
        let del_refusal = Refusal::from_publish(PublishError::InvalidRecordName {
            pocket_key: PocketKey::new(del.clone()),
            record_key: RecordKey::new(del),
        });
        let del_msg = del_refusal.to_string();
        // Each key's 1,024-byte U+007F prefix expands 6x under Debug (`\u{7f}`),
        // keeping a two-key message well under 13 KiB (vs 1.2 MB unbounded).
        assert!(del_msg.len() <= 12_600, "got {} bytes", del_msg.len());
        assert!(del_msg.contains("... (100000 bytes)"));
    }

    #[test]
    fn a_pull_refusal_that_reaches_a_handler_is_the_forced_arm() {
        let refusal = Refusal::from(PullError::LeaseId(LeaseIdError::Exhausted));
        assert_eq!(refusal.code(), "not_ready");
        assert!(refusal.to_string().contains("Exhausted"), "{refusal}");
    }

    #[test]
    fn every_lease_action_refusal_has_its_own_mapping() {
        let lease = LeaseId::from_u128(7);
        assert_mapped([
            (
                Refusal::from(LeaseActionError::LeaseNotActive(lease)),
                Refusal::LeaseNotActive(lease),
            ),
            (
                Refusal::from(LeaseActionError::LeaseNotYours(lease)),
                Refusal::LeaseNotYours(lease),
            ),
            (
                Refusal::from(LeaseActionError::RecordNotHeld {
                    pocket_key: PocketKey::new("p"),
                    record_key: RecordKey::new("h"),
                }),
                Refusal::RecordNotHeld {
                    pocket_key: PocketKey::new("p"),
                    record_key: RecordKey::new("h"),
                },
            ),
            (
                Refusal::from(LeaseActionError::MarkConflict {
                    pocket_key: PocketKey::new("p"),
                    record_key: RecordKey::new("m"),
                }),
                Refusal::MarkConflict {
                    pocket_key: PocketKey::new("p"),
                    record_key: RecordKey::new("m"),
                },
            ),
        ]);
    }

    /// Sends `request` to `address` and reads the reply until the server closes.
    fn exchange(address: std::net::SocketAddr, request: &[u8]) -> String {
        use std::io::{Read, Write};
        let mut stream = std::net::TcpStream::connect(address).unwrap();
        stream
            .set_read_timeout(Some(Duration::from_secs(5)))
            .unwrap();
        stream.write_all(request).unwrap();
        let mut reply = String::new();
        stream.read_to_string(&mut reply).unwrap();
        reply
    }

    #[tokio::test(flavor = "multi_thread")]
    async fn a_streamed_body_over_the_cap_is_413_before_its_content_type_is_checked() {
        let config = ServeConfig::parse([
            "--listen",
            "127.0.0.1:0",
            "--max-payload-bytes",
            "16",
            "--max-body-bytes",
            "128",
        ])
        .unwrap();
        let listener = TcpListener::bind(config.listen()).await.unwrap();
        let address = listener.local_addr().unwrap();
        let (stop, stopped) = watch::channel(());
        let server = tokio::spawn(async move { crate::serve(listener, &config, stopped).await });
        // Chunked, so no `Content-Length`, and no content type: 200 bytes over a
        // 128-byte cap.
        let mut request = b"POST /consumers/c/pull HTTP/1.1\r\nhost: test\r\n\
transfer-encoding: chunked\r\nconnection: close\r\n\r\nc8\r\n"
            .to_vec();
        request.extend([b'x'; 200]);
        request.extend(b"\r\n0\r\n\r\n");
        let reply = tokio::task::block_in_place(|| exchange(address, &request));
        drop(stop);
        tokio::time::timeout(Duration::from_secs(5), server)
            .await
            .expect("serve did not stop in time")
            .unwrap()
            .unwrap();
        assert!(reply.starts_with("HTTP/1.1 413"), "{reply}");
        assert!(reply.contains(r#""error":"body_too_large""#), "{reply}");
    }

    #[test]
    fn the_forced_arm_is_not_ready() {
        let refusal = super::unmapped(&"SomeNewVariant");
        assert_eq!(refusal.code(), "not_ready");
        assert!(refusal.to_string().contains("SomeNewVariant"));
    }
}
