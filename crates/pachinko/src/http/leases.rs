//! The four lease routes: ack, nack, renew and release, each naming the lease it
//! acts under in its path. The lease id is parsed here, before anything reaches the
//! owner; every other guard is the library's, in `LeaseActionRefusals` order
//! (decision 0025).

use axum::Json;
use axum::extract::rejection::PathRejection;
use axum::extract::{Path, State};
use libpachinko::{ConsumerId, LeaseId, PocketFate, PocketKey, RecordKey};
use serde::{Deserialize, Serialize};

use super::{AppState, BoundedJson, Refusal, unmapped};

/// The body of `POST /leases/{lease_id}/ack` and `.../nack`.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SettleBody {
    consumer_id: String,
    pocket_key: String,
    record_key: String,
}

/// The body of `POST /leases/{lease_id}/renew` and `.../release`.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct LeaseBody {
    consumer_id: String,
}

/// An ack's or nack's reply: the lease's new `expires_at`, in milliseconds since the
/// Unix epoch.
#[derive(Debug, Serialize)]
pub(super) struct MarkReply {
    expires_at: u64,
}

/// A renew's reply: the lease's new `expires_at`, in milliseconds since the Unix
/// epoch.
#[derive(Debug, Serialize)]
pub(super) struct RenewReply {
    expires_at: u64,
}

/// A release's reply: where the pocket went and the ended lease's id.
#[derive(Debug, Serialize)]
pub(super) struct ReleaseReply {
    pocket: &'static str,
    lease_id: String,
}

/// The pocket fate's name on the wire.
fn pocket_fate(fate: PocketFate) -> Result<&'static str, Refusal> {
    match fate {
        PocketFate::Queued => Ok("queued"),
        PocketFate::Idle => Ok("idle"),
        other => Err(unmapped(&other)),
    }
}

/// The path's lease id: a 36-character hyphenated lower-case UUID (`8-4-4-4-12`),
/// or 400 `bad_request` before anything reaches the owner.
fn lease_id(path: Result<Path<String>, PathRejection>) -> Result<LeaseId, Refusal> {
    let Path(text) = path?;
    text.parse()
        .map_err(|error| Refusal::BadRequest(format!("lease id {text:?}: {error}")))
}

/// `POST /leases/{lease_id}/ack`: 200 with the new `expires_at`, for a first ack and
/// a repeat alike.
pub(super) async fn ack(
    State(state): State<AppState>,
    path: Result<Path<String>, PathRejection>,
    BoundedJson(body): BoundedJson<SettleBody>,
) -> Result<Json<MarkReply>, Refusal> {
    let lease = lease_id(path)?;
    let consumer = ConsumerId::new(body.consumer_id);
    let pocket = PocketKey::new(body.pocket_key);
    let key = RecordKey::new(body.record_key);
    let expires_at = state.queue.ack(consumer, lease, pocket, key).await??;
    Ok(Json(MarkReply {
        expires_at: expires_at.as_millis(),
    }))
}

/// `POST /leases/{lease_id}/nack`: 200 with the new `expires_at`, for a first nack
/// and a repeat alike.
pub(super) async fn nack(
    State(state): State<AppState>,
    path: Result<Path<String>, PathRejection>,
    BoundedJson(body): BoundedJson<SettleBody>,
) -> Result<Json<MarkReply>, Refusal> {
    let lease = lease_id(path)?;
    let consumer = ConsumerId::new(body.consumer_id);
    let pocket = PocketKey::new(body.pocket_key);
    let key = RecordKey::new(body.record_key);
    let expires_at = state.queue.nack(consumer, lease, pocket, key).await??;
    Ok(Json(MarkReply {
        expires_at: expires_at.as_millis(),
    }))
}

/// `POST /leases/{lease_id}/renew`: 200 with the new `expires_at`.
pub(super) async fn renew(
    State(state): State<AppState>,
    path: Result<Path<String>, PathRejection>,
    BoundedJson(body): BoundedJson<LeaseBody>,
) -> Result<Json<RenewReply>, Refusal> {
    let lease = lease_id(path)?;
    let consumer = ConsumerId::new(body.consumer_id);
    let expires_at = state.queue.renew(consumer, lease).await??;
    Ok(Json(RenewReply {
        expires_at: expires_at.as_millis(),
    }))
}

/// `POST /leases/{lease_id}/release`: 200 with `queued` or `idle` and `lease_id`.
pub(super) async fn release(
    State(state): State<AppState>,
    path: Result<Path<String>, PathRejection>,
    BoundedJson(body): BoundedJson<LeaseBody>,
) -> Result<Json<ReleaseReply>, Refusal> {
    let lease = lease_id(path)?;
    let consumer = ConsumerId::new(body.consumer_id);
    let (fate, ended) = state.queue.release(consumer, lease).await??;
    Ok(Json(ReleaseReply {
        pocket: pocket_fate(fate)?,
        lease_id: ended.to_string(),
    }))
}

#[cfg(test)]
mod tests {
    use libpachinko::PocketFate;

    #[test]
    fn every_pocket_fate_has_its_name() {
        let names = [PocketFate::Queued, PocketFate::Idle].map(super::pocket_fate);
        assert_eq!(names, [Ok("queued"), Ok("idle")]);
    }
}
