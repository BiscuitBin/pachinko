//! The pachinko library: the domain `docs/specs/pachinko.allium` defines, one queue
//! of pockets that publishers publish records into and consumers lease, pull, ack
//! and nack.
//!
//! The crate has three readers, and each has its own surface:
//!
//! | Reader | Surface | What it holds |
//! | --- | --- | --- |
//! | The caller, who drives a queue | the crate root | [`Queue`], [`Config`], and every value an operation takes, returns or refuses with |
//! | The seam author, who supplies an effect or a store | [`clock`], [`lease_ids`], [`records`] | one trait per seam, with its fake or its one implementation beside it |
//! | The test author, who checks the queue from outside | `testing`, behind the `testing` feature | the inspection seam, the tick's cost counts and the records contract |
//!
//! # The caller
//!
//! One `use libpachinko::{…}` names everything a caller touches. A [`Queue`] is the
//! specification's `Queue` entity with its pockets, records, leases and shed queue,
//! and one method per trigger:
//!
//! | Surface | Call | Takes | `Ok` | Refusals, in contract order |
//! | --- | --- | --- | --- | --- |
//! | `Deployment` | [`Queue::new`] | a [`Config`], a clock, a lease-id source | the queue | [`ConfigError::ConfigRefused`] ([`ConfigViolations`] of [`ConfigBound`]) |
//! | `Publishing` | [`Queue::publish`] | a [`Publication`] | [`PublishOutcome`]: `Created`, `NewKey`, `Superseded`, `Stale` | [`PublishError`]: `InvalidRecordName`, `EqualRank` |
//! | `Consuming` | [`Queue::pull`] | the consumer id and a limit | [`PullOutcome`]: `Batch { lease, pocket_key, expires_at, records }`, `NoPocketAvailable`, `NothingClaimed` | none in the contract; [`PullError::LeaseId`] ([`LeaseIdError`]: `Exhausted`, `TimestampOutOfRange`, `NotAboveLast`, `NotUuidV7`) reports a deployment or source defect |
//! | `Consuming` | [`Queue::lease_view`] | the consumer id | `Some` [`LeaseView`] (`lease_id`, `pocket_key`, `expires_at`, `records`) or `None` | none |
//! | `Consuming` | [`Queue::ack`] | the consumer id, its [`LeaseId`], a [`PocketKey`] and a [`RecordKey`] | the new `expires_at`, a [`Timestamp`] | [`LeaseActionError`]: `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict` |
//! | `Consuming` | [`Queue::nack`] | the consumer id, its [`LeaseId`], a [`PocketKey`] and a [`RecordKey`] | the new `expires_at`, a [`Timestamp`] | [`LeaseActionError`]: `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict` |
//! | `Consuming` | [`Queue::renew`] | the consumer id and its [`LeaseId`] | the new `expires_at`, a [`Timestamp`] | [`LeaseActionError`]: `LeaseNotActive`, `LeaseNotYours` |
//! | `Consuming` | [`Queue::release`] | the consumer id and its [`LeaseId`] | a [`PocketFate`], `Queued` or `Idle`, and the ended [`LeaseId`] | [`LeaseActionError`]: `LeaseNotActive`, `LeaseNotYours` |
//! | timeout | [`Queue::tick`] | nothing | a [`TickReport`]: `lapsed`, `decayed_superseded`, `decayed_dead_letters` | none |
//!
//! A refusal changes nothing, and each is one variant of a `thiserror` enum, one
//! enum per operation (invariant 10). `NoPocketAvailable` and `NothingClaimed`
//! are outcomes, not errors, and `Pull` has no named refusal in the contract (decision 0025):
//! [`PullError::LeaseId`] reports a defect of the deployment or lease-id source and
//! leaves the queue and its held time unchanged. `InvalidRecordName` answers a
//! publish whose `(pocket_key, record_key)` pair breaks [`validate_record_name`]
//! (checked before `EqualRank` and without reading the clock, decision 0030);
//! `EqualRank` answers a publish at the stored rank, which no rule covers
//! (`PublishRefusals`). An ack or a nack names the `(pocket_key, record_key)` pair
//! it settles, marks a held record and removes nothing; the lease's end, by
//! release or lapse, acts on the mark. Under the caller's own active lease, a
//! repeat on a record held under its own pocket extends the lease too and answers
//! the new `expires_at`, and the other mark is `MarkConflict`
//! (`LeaseActionRefusals`).
//!
//! A publish names no publisher. A consumer id is the caller's: it is sent with
//! each pull, ack, nack, renew and release, nothing registers it, and a pull is
//! accepted from an id the first time it is sent. An id with no active lease
//! reads `None`, sent before or not, and a lease action sent with it is judged by
//! the lease it names. One id holds at most one active lease, so two callers that
//! send the same id share that lease, and nothing detects it (the specification's
//! `ConsumerIdAcceptedOnFirstUse`). The queue's index from a consumer id to its
//! lease holds an id only while that id has an active lease. A dead letter still
//! names the consumer that nacked it, in `nacked_by`, until it decays.
//!
//! The names and values are the specification's: the id a consumer sends
//! ([`ConsumerId`]), which pocket and key a record has
//! ([`PocketKey`], [`RecordKey`], checked by [`validate_record_name`] and
//! [`validate_pocket_key`] against [`MAX_RECORD_NAME_BYTES`], reporting
//! [`RecordNameError`]), its [`Rank`], [`Payload`] and optional
//! [`TraceContext`] (validated against [`MAX_TRACEPARENT_BYTES`] and
//! [`MAX_TRACESTATE_BYTES`], reporting [`TraceContextError`]) grouped as a
//! [`Version`], a held record as a batch carries it ([`HeldRecord`]), and as
//! the lease read shows it, with its [`Mark`] ([`MarkedRecord`]). [`Config`]
//! is the specification's `config` block: five values a deployment sets, with
//! the specification's defaults, checked once at start against
//! `StartDeployment`'s five bounds (shared with [`ConfigBuilder`]).
//!
//! `Queue` is plain data with `&mut self` methods, and it has one owner. Whoever
//! owns it applies one operation at a time, so a lapse, which [`Queue::tick`]
//! processes, and a consumer's action meet in one stream, as decision 0019
//! requires: a tick runs between two actions, never inside one. A release processed
//! first ends the lease, and a renewal, ack, nack or pull processed first moves the
//! lease's `expires_at` to `now + lease_ttl`, so the lapse stops at its guards
//! unless that new `expires_at` has passed too, as it always has when `lease_ttl`
//! is zero. A lapse processed first refuses the action.
//!
//! ```
//! use libpachinko::clock::FakeClock;
//! use libpachinko::lease_ids::CountingLeaseIds;
//! use libpachinko::records::MemoryRecords;
//! use libpachinko::{
//!     Config, ConsumerId, Payload, PocketFate, PocketKey, Publication, PublishOutcome,
//!     PullOutcome, Queue, Rank, RecordKey, Timestamp, Version,
//! };
//!
//! let config = Config::default();
//! let expected = Timestamp::from_millis(0) + config.lease_ttl;
//! let mut queue: Queue<MemoryRecords, _, _> =
//!     Queue::new(config, FakeClock::default(), CountingLeaseIds::default()).unwrap();
//! let consumer = ConsumerId::new("c");
//! let pocket = PocketKey::new("orders");
//! let version = Version::new(Rank::new(1), Payload::default(), None);
//! let publication = Publication::new(pocket.clone(), RecordKey::new("o-1"), version);
//! assert_eq!(queue.publish(publication), Ok(PublishOutcome::Created));
//! let Ok(PullOutcome::Batch { lease, pocket_key, records, .. }) = queue.pull(&consumer, 10) else { panic!() };
//! assert_eq!(pocket_key, pocket);
//! assert_eq!(queue.ack(&consumer, lease, &pocket_key, &records[0].key), Ok(expected));
//! assert_eq!(queue.lease_view(&consumer).unwrap().lease_id, lease);
//! assert_eq!(queue.lease_view(&consumer).unwrap().records.len(), 1);
//! assert_eq!(queue.release(&consumer, lease), Ok((PocketFate::Idle, lease)));
//! assert!(queue.tick().is_empty());
//! ```
//!
//! # The seam author
//!
//! The library performs no effect itself (decision 0008). A queue reads the time
//! only through its [`clock::Clock`] and obtains lease ids, which are version 7
//! UUIDs seeded at start from randomness in the service, only from its
//! [`lease_ids::LeaseIds`]; [`clock::FakeClock`] and
//! [`lease_ids::CountingLeaseIds`] are the fakes beside them, and the `pachinko`
//! service supplies the real implementations. A claim reads the clock once, takes
//! the held time `at = max(clock.now(), queue.latest)` (`granted_at`), and passes
//! `(at, last_lease_id)` to [`lease_ids::LeaseIds::next`]; if the source
//! returns an error ([`LeaseIdError::Exhausted`] or
//! [`LeaseIdError::TimestampOutOfRange`]), or returns an id not above
//! `last_lease_id` ([`LeaseIdError::NotAboveLast`]) or not a version 7 UUID
//! ([`LeaseIdError::NotUuidV7`]), the claim fails with [`PullError::LeaseId`]
//! (a defect, not a contract refusal) and changes nothing, `Queue.latest` included;
//! a pull within a lease, a pull with `limit < 1` and no lease, and a pull that
//! finds no pocket never draw.
//! [`records::PocketRecords`] is the store seam, the record-level steps the
//! specification's rules take, with [`records::MemoryRecords`] its one
//! implementation (decision 0019).
//!
//! # The test author
//!
//! The `testing` feature adds one module, `testing`, and nothing it adds changes
//! what the other two surfaces hold: the inspection seam (`Queue::snapshot` and
//! the `Snapshot` it returns), the tick's cost counts (`Queue::tick_with_cost` and
//! `TickCost`), and the records contract (`check_contract`, over a store that also
//! implements `InspectRecords`). The pocket's status, the superseded records and
//! the dead letters are values only that module exports: no surface exposes them,
//! and who reads the shed queue is the specification's second open question.
//!
//! See `docs/explanation/architecture.md`.

mod config;
mod error;
mod ids;
mod queue;
mod timestamp;
mod trace_context;

pub mod clock;
pub mod lease_ids;
pub mod records;
#[cfg(feature = "testing")]
pub mod testing;

// Each re-export is written from `crate::`, never relative: rustqual counts a module's
// importers by `crate::` paths alone, so `pub use queue::…` would hide this file's edge
// to `queue` and `just metrics` would report `queue` over the instability cap.
pub use crate::config::{Config, ConfigBuilder};
pub use crate::error::{
    ConfigBound, ConfigError, ConfigViolations, LeaseActionError, LeaseIdError, PublishError,
    PullError,
};
pub use crate::ids::{
    ConsumerId, HeldRecord, LeaseId, MAX_RECORD_NAME_BYTES, Mark, MarkedRecord, ParseLeaseIdError,
    Payload, PocketKey, Rank, RecordKey, RecordNameError, Version, validate_pocket_key,
    validate_record_name,
};
pub use crate::queue::{
    Lease, LeaseStatus, LeaseView, PocketFate, Publication, PublishOutcome, PullOutcome, Queue,
    TickReport,
};
pub use crate::timestamp::Timestamp;
pub use crate::trace_context::{
    MAX_TRACEPARENT_BYTES, MAX_TRACESTATE_BYTES, TraceContext, TraceContextError,
};

/// The version of this crate, as its manifest states it.
///
/// ```
/// assert_eq!(libpachinko::version(), env!("CARGO_PKG_VERSION"));
/// ```
#[must_use]
pub const fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[cfg(test)]
mod tests {
    use super::version;

    #[test]
    fn the_version_is_the_manifests() {
        assert_eq!(version(), env!("CARGO_PKG_VERSION"));
    }
}
