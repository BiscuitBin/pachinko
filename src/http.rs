//! The wire: requests become messages to the queue, and its answers become JSON.

use std::fmt;
use std::marker::PhantomData;
use std::sync::Arc;

use axum::body::Bytes;
use axum::extract::rejection::{BytesRejection, FailedToBufferBody, JsonRejection, PathRejection};
use axum::extract::{DefaultBodyLimit, FromRequest, Path, Request, State};
use axum::http::{StatusCode, Uri};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use percent_encoding::percent_decode_str;
use serde::Deserialize;
use serde::de::value::MapAccessDeserializer;
use serde::de::{DeserializeOwned, Deserializer, MapAccess, Visitor};
use serde_json::{Value, json};
use uuid::Uuid;

use crate::queue::{Batch, LeaseView, PullOutcome, Queue, RecordName, Refusal, Version};

type Reply = Result<Json<Value>, Rejection>;
type PathText = Result<Path<String>, PathRejection>;

pub(crate) fn router(queue: Arc<Queue>, max_body_bytes: usize) -> Router {
    Router::new()
        // Without its own route an empty name would be a bare 404.
        .route("/records/", put(publish))
        .route("/records/{*name}", put(publish))
        .route("/records", post(publish_batch))
        .route("/consumers/{consumer_id}/pull", post(pull))
        .route("/consumers/{consumer_id}/lease", get(lease))
        .route("/leases/{lease_id}/ack", post(ack))
        .route("/leases/{lease_id}/nack", post(nack))
        .route("/leases/{lease_id}/renew", post(renew))
        .route("/leases/{lease_id}/release", post(release))
        .route("/healthz", get("ok"))
        .route("/readyz", get(StatusCode::NO_CONTENT))
        .layer(DefaultBodyLimit::max(max_body_bytes))
        .with_state(queue)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PublishBody {
    rank: i64,
    payload: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct BatchBody {
    records: Vec<Object<BatchRow>>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct BatchRow {
    pocket_key: String,
    record_key: String,
    rank: i64,
    payload: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PullBody {
    limit: i64,
}

/// The body of an ack and of a nack.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SettleBody {
    consumer_id: String,
    pocket_key: String,
    record_key: String,
}

/// The body of a renew and of a release.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct LeaseBody {
    consumer_id: String,
}

async fn publish(
    State(queue): State<Arc<Queue>>,
    uri: Uri,
    JsonBody(body): JsonBody<PublishBody>,
) -> Reply {
    let name = record_name(uri.path())?;
    let outcome = queue.publish(name, body.rank, decode_payload(&body.payload)?)?;
    Ok(Json(json!({ "outcome": outcome })))
}

/// Publishes the rows in order, once every one of them is found well formed.
async fn publish_batch(
    State(queue): State<Arc<Queue>>,
    JsonBody(body): JsonBody<BatchBody>,
) -> Reply {
    if body.records.is_empty() {
        let message = "records is empty: a batch carries at least one row";
        return Err(Rejection::BadRequest(message.to_owned()));
    }
    let mut named = Vec::new();
    for (row, Object(record)) in (1..).zip(body.records) {
        let name = RecordName::new(record.pocket_key, record.record_key)
            .map_err(|refusal| in_row(row, &refusal.into()))?;
        named.push((name, record.rank, record.payload));
    }
    let mut rows = Vec::new();
    for (row, (name, rank, payload)) in (1..).zip(named) {
        let payload = decode_payload(&payload).map_err(|rejection| in_row(row, &rejection))?;
        rows.push((name, rank, payload));
    }
    let outcomes: Vec<Value> = queue
        .publish_batch(rows)
        .into_iter()
        .map(|answer| match answer {
            Ok(outcome) => json!(outcome),
            Err(refusal) => json!(Rejection::from(refusal).status_and_code().1),
        })
        .collect();
    Ok(Json(json!({ "outcomes": outcomes })))
}

async fn pull(
    State(queue): State<Arc<Queue>>,
    consumer_id: PathText,
    JsonBody(body): JsonBody<PullBody>,
) -> Reply {
    let Path(consumer_id) = consumer_id?;
    Ok(Json(match queue.pull(&consumer_id, body.limit) {
        PullOutcome::Batch(batch) => batch_json(&batch),
        PullOutcome::NoPocketAvailable => json!({ "outcome": "no_pocket" }),
        PullOutcome::NothingClaimed => json!({ "outcome": "nothing_claimed" }),
    }))
}

async fn lease(
    State(queue): State<Arc<Queue>>,
    consumer_id: PathText,
) -> Result<Response, Rejection> {
    let Path(consumer_id) = consumer_id?;
    Ok(match queue.lease(&consumer_id) {
        Some(lease) => Json(lease_json(&lease)).into_response(),
        None => StatusCode::NO_CONTENT.into_response(),
    })
}

async fn ack(
    State(queue): State<Arc<Queue>>,
    lease_id: PathText,
    JsonBody(body): JsonBody<SettleBody>,
) -> Reply {
    let lease_id = parse_lease_id(lease_id)?;
    let expires_at = queue.ack(
        &body.consumer_id,
        lease_id,
        &body.pocket_key,
        &body.record_key,
    )?;
    Ok(Json(json!({ "expires_at": expires_at })))
}

async fn nack(
    State(queue): State<Arc<Queue>>,
    lease_id: PathText,
    JsonBody(body): JsonBody<SettleBody>,
) -> Reply {
    let lease_id = parse_lease_id(lease_id)?;
    let expires_at = queue.nack(
        &body.consumer_id,
        lease_id,
        &body.pocket_key,
        &body.record_key,
    )?;
    Ok(Json(json!({ "expires_at": expires_at })))
}

async fn renew(
    State(queue): State<Arc<Queue>>,
    lease_id: PathText,
    JsonBody(body): JsonBody<LeaseBody>,
) -> Reply {
    let expires_at = queue.renew(&body.consumer_id, parse_lease_id(lease_id)?)?;
    Ok(Json(json!({ "expires_at": expires_at })))
}

async fn release(
    State(queue): State<Arc<Queue>>,
    lease_id: PathText,
    JsonBody(body): JsonBody<LeaseBody>,
) -> Reply {
    let lease_id = parse_lease_id(lease_id)?;
    let pocket = queue.release(&body.consumer_id, lease_id)?;
    Ok(Json(
        json!({ "pocket": pocket, "lease_id": lease_id.to_string() }),
    ))
}

fn batch_json(batch: &Batch) -> Value {
    let records: Vec<Value> = batch
        .records
        .iter()
        .map(|record| record_json(record))
        .collect();
    json!({
        "outcome": "batch",
        "lease_id": batch.lease_id.to_string(),
        "pocket_key": batch.pocket_key,
        "expires_at": batch.expires_at,
        "records": records,
    })
}

fn lease_json(lease: &LeaseView) -> Value {
    let records: Vec<Value> = lease
        .records
        .iter()
        .map(|(version, mark)| {
            let mut record = record_json(version);
            record["mark"] = json!(mark);
            record
        })
        .collect();
    json!({
        "lease_id": lease.lease_id.to_string(),
        "pocket_key": lease.pocket_key,
        "expires_at": lease.expires_at,
        "records": records,
    })
}

fn record_json(version: &Version) -> Value {
    json!({
        "record_key": version.record_key,
        "rank": version.rank,
        "payload": STANDARD.encode(&version.payload),
    })
}

fn decode_payload(text: &str) -> Result<Vec<u8>, Rejection> {
    STANDARD
        .decode(text)
        .map_err(|error| Rejection::BadRequest(format!("payload is not base64: {error}")))
}

/// A lease id as the wire writes it: 36 characters, hyphenated, lower case.
fn parse_lease_id(text: PathText) -> Result<Uuid, Rejection> {
    let Path(text) = text?;
    text.parse()
        .ok()
        .filter(|lease_id: &Uuid| lease_id.to_string() == text)
        .ok_or_else(|| {
            let message = "the lease id is not a hyphenated lower-case UUID";
            Rejection::BadRequest(message.to_owned())
        })
}

/// The record a `PUT` path names (decision 0030): its segments are split on the literal `/`
/// before any is decoded, and the last one is the record key.
fn record_name(path: &str) -> Result<RecordName, Rejection> {
    let bad = |message: &str| Rejection::BadRequest(message.to_owned());
    let name = path.strip_prefix("/records/").unwrap_or_default();
    let Some((pocket_key, record_key)) = name.rsplit_once('/') else {
        return Err(bad(
            "the path names no record: expected /records/{pocket_key}/{record_key}",
        ));
    };
    let pocket_key: Vec<_> = pocket_key
        .split('/')
        .map(decode_segment)
        .collect::<Result<_, _>>()
        .map_err(bad)?;
    let record_key = decode_segment(record_key).map_err(bad)?;
    Ok(RecordName::new(pocket_key.join("/"), record_key)?)
}

/// Percent-decodes one path segment. The crate passes a malformed escape through as text, which
/// would let two paths name one record, so escapes are checked first.
fn decode_segment(segment: &str) -> Result<String, &'static str> {
    let mut escapes = segment.split('%').skip(1);
    let well_formed = |escape: &str| {
        let digits = escape.as_bytes().first_chunk::<2>();
        digits.is_some_and(|digits| digits.iter().all(u8::is_ascii_hexdigit))
    };
    if !escapes.all(well_formed) {
        return Err("malformed percent-encoding in the record name");
    }
    if segment.to_ascii_lowercase().contains("%2f") {
        return Err("percent-encoded '/' (%2F) is not allowed in the record name");
    }
    percent_decode_str(segment)
        .decode_utf8()
        .map(Into::into)
        .map_err(|_| "the record name is not valid UTF-8")
}

/// Why a request was not answered with a success.
#[derive(Debug, thiserror::Error)]
enum Rejection {
    #[error(transparent)]
    Refused(#[from] Refusal),
    #[error("{0}")]
    BadRequest(String),
    #[error("the request body is over the limit (--max-body-bytes)")]
    BodyTooLarge,
}

impl Rejection {
    const fn status_and_code(&self) -> (StatusCode, &'static str) {
        match self {
            Self::Refused(Refusal::EqualRank { .. }) => (StatusCode::CONFLICT, "equal_rank"),
            Self::Refused(Refusal::LeaseNotActive(_)) => (StatusCode::CONFLICT, "lease_not_active"),
            Self::Refused(Refusal::LeaseNotYours(_)) => (StatusCode::FORBIDDEN, "lease_not_yours"),
            Self::Refused(Refusal::RecordNotHeld { .. }) => {
                (StatusCode::NOT_FOUND, "record_not_held")
            }
            Self::Refused(Refusal::MarkConflict { .. }) => (StatusCode::CONFLICT, "mark_conflict"),
            Self::Refused(Refusal::InvalidRecordName { .. }) | Self::BadRequest(_) => {
                (StatusCode::BAD_REQUEST, "bad_request")
            }
            Self::BodyTooLarge => (StatusCode::PAYLOAD_TOO_LARGE, "body_too_large"),
        }
    }
}

impl IntoResponse for Rejection {
    fn into_response(self) -> Response {
        let (status, code) = self.status_and_code();
        let body = json!({ "error": code, "message": self.to_string() });
        (status, Json(body)).into_response()
    }
}

/// Names the batch row, counted from 1, that a request was rejected for.
fn in_row(row: usize, rejection: &Rejection) -> Rejection {
    Rejection::BadRequest(format!("row {row}: {rejection}"))
}

impl From<PathRejection> for Rejection {
    fn from(rejection: PathRejection) -> Self {
        Self::BadRequest(rejection.body_text())
    }
}

impl From<JsonRejection> for Rejection {
    fn from(rejection: JsonRejection) -> Self {
        match rejection {
            JsonRejection::BytesRejection(BytesRejection::FailedToBufferBody(
                FailedToBufferBody::LengthLimitError(_),
            )) => Self::BodyTooLarge,
            other => Self::BadRequest(other.body_text()),
        }
    }
}

/// A JSON object as the request body. It is read before its content type is looked at, so a body
/// over the limit is 413 whatever it claims to be.
struct JsonBody<T>(T);

impl<S, T> FromRequest<S> for JsonBody<T>
where
    S: Send + Sync,
    T: DeserializeOwned,
{
    type Rejection = Rejection;

    async fn from_request(request: Request, state: &S) -> Result<Self, Rejection> {
        let (parts, body) = request.into_parts();
        let bytes = Bytes::from_request(Request::from_parts(parts.clone(), body), state)
            .await
            .map_err(JsonRejection::from)?;
        let request = Request::from_parts(parts, bytes.into());
        let Json(Object(body)) = Json::from_request(request, state).await?;
        Ok(Self(body))
    }
}

/// A `T` written as a JSON object. Serde alone would also take its fields as an array.
struct Object<T>(T);

impl<'de, T: Deserialize<'de>> Deserialize<'de> for Object<T> {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        deserializer.deserialize_map(ObjectVisitor(PhantomData))
    }
}

struct ObjectVisitor<T>(PhantomData<T>);

impl<'de, T: Deserialize<'de>> Visitor<'de> for ObjectVisitor<T> {
    type Value = Object<T>;

    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a JSON object")
    }

    fn visit_map<A: MapAccess<'de>>(self, map: A) -> Result<Self::Value, A::Error> {
        T::deserialize(MapAccessDeserializer::new(map)).map(Object)
    }
}

#[cfg(test)]
mod tests;
