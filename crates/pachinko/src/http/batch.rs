//! The batch publish route (T27): `POST /records`, its bodies and its
//! whole-request checks. Every check runs over every row before the
//! rows reach the owner, which applies them in order as one command.

use axum::Json;
use axum::extract::State;
use libpachinko::{PocketKey, Publication, Rank, RecordKey, Version, validate_record_name};
use serde::{Deserialize, Serialize};

use super::record_name::bounded_key;
use super::trace_context::{self, WireTraceContext};
use super::{
    AppState, BoundedJson, JsonObject, Limits, Refusal, payload, publish_outcome, unmapped, within,
};
use crate::actor::RowOutcome;

/// The body of `POST /records`.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct BatchBody {
    records: Vec<JsonObject<BatchRow>>,
}

/// One row of a batch publish.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct BatchRow {
    pocket_key: String,
    record_key: String,
    rank: i64,
    /// The payload bytes, base64 with the standard alphabet and padding.
    payload: String,
    #[serde(default)]
    trace_context: Option<JsonObject<WireTraceContext>>,
}

/// A batch publish's reply: one outcome per row, in row order.
#[derive(Debug, Serialize)]
pub(super) struct BatchReply {
    outcomes: Vec<&'static str>,
}

/// A batch row's outcome on the wire.
fn row_outcome(outcome: RowOutcome) -> Result<&'static str, Refusal> {
    match outcome {
        RowOutcome::Applied(outcome) => publish_outcome(outcome),
        RowOutcome::EqualRank => Ok("equal_rank"),
    }
}

/// The rows of a batch publish, checked in the order `http-api.md` gives, every
/// check over every row before any row reaches the owner: at least one row, at most
/// `--max-batch-rows`, every record name valid (`valid_record_name`, decision 0030),
/// every payload base64, every payload within `--max-payload-bytes`, then every
/// `trace_context` within its byte and ASCII bounds (decision 0033).
fn batch_rows(records: Vec<BatchRow>, limits: Limits) -> Result<Vec<Publication>, Refusal> {
    if records.is_empty() {
        return Err(Refusal::BadRequest(String::from(
            "records is empty: a batch carries at least one row",
        )));
    }
    if records.len() > limits.batch_rows {
        return Err(Refusal::TooManyRows {
            rows: records.len(),
            max: limits.batch_rows,
        });
    }
    records.iter().zip(1..).try_for_each(|(record, row)| {
        validate_record_name(&record.pocket_key, &record.record_key).map_err(|error| {
            Refusal::BadRequest(format!(
                "row {row}: invalid record name (pocket {}, record {}): {error}",
                bounded_key(&record.pocket_key),
                bounded_key(&record.record_key),
            ))
        })
    })?;
    let payloads = records
        .iter()
        .zip(1..)
        .map(|(record, row)| {
            payload(&record.payload)
                .map_err(|refusal| Refusal::BadRequest(format!("row {row}: {refusal}")))
        })
        .collect::<Result<Vec<_>, _>>()?;
    let payloads = payloads
        .into_iter()
        .zip(1..)
        .map(|(decoded, row)| within(row, decoded, limits.payload_bytes))
        .collect::<Result<Vec<_>, _>>()?;
    records
        .into_iter()
        .zip(payloads)
        .zip(1..)
        .map(|((record, payload), row)| {
            let trace = trace_context::parse(record.trace_context)
                .map_err(|error| Refusal::BadRequest(format!("row {row}: {error}")))?;
            Ok(Publication::new(
                PocketKey::new(record.pocket_key),
                RecordKey::new(record.record_key),
                Version::new(Rank::new(record.rank), payload, trace),
            ))
        })
        .collect()
}

/// `POST /records`: 200 with one outcome per row, in row order. Every
/// whole-request refusal is decided before the rows reach the owner, which applies
/// them as one command. Record names are checked over every row above and the owner
/// keeps an equal rank to its row, so any other refusal from the library is the
/// forced arm's.
pub(super) async fn publish_batch(
    State(state): State<AppState>,
    BoundedJson(body): BoundedJson<BatchBody>,
) -> Result<Json<BatchReply>, Refusal> {
    let records = body
        .records
        .into_iter()
        .map(|JsonObject(row)| row)
        .collect();
    let rows = batch_rows(records, state.limits)?;
    let outcomes = state
        .queue
        .publish_batch(rows)
        .await?
        .map_err(|error| unmapped(&error))?;
    Ok(Json(BatchReply {
        outcomes: outcomes
            .into_iter()
            .map(row_outcome)
            .collect::<Result<_, _>>()?,
    }))
}
