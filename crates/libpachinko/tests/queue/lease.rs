//! Renew, release, revive, fencing and the consumer's view: `Renew`,
//! `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`, `ReviveIdlePocket`, and the
//! guard order every lease action shares; and the lease's end, by release or by
//! lapse, through the six rules that answer `Freed`, one per row of the
//! reconciliation table, with the pocket's fate and the order of the entries one
//! end creates.

use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

use libpachinko::clock::FakeClock;
use libpachinko::lease_ids::{LeaseIds, next_uuid_v7};
use libpachinko::records::{MemoryRecords, Position, RecordStatus};
use libpachinko::testing::{PocketStatus, ShedReason};
use libpachinko::{
    LeaseActionError, LeaseId, LeaseIdError, Mark, Payload, PocketFate, PocketKey, Publication,
    PublishOutcome, PullError, PullOutcome, Queue, Rank, RecordKey, Timestamp, Version,
};

use crate::fixture::{
    DEAD_LETTER_TTL, Fixture, LEASE_TTL, SUPERSEDED_TTL, T0, config, consumer, held_as, invariants,
    keys, letter_rows, marked_keys, shed_rows, text,
};

/// `T0` plus `millis`.
const fn at(millis: u64) -> Timestamp {
    T0.saturating_add_millis(millis)
}

/// Pocket `a` with `a1` and `a2`, then pocket `b` with `b1`.
fn two_pockets() -> Fixture {
    let mut fixture = Fixture::new();
    fixture.publish("a", "a1", 1, "a1").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    fixture.publish("b", "b1", 1, "b1").unwrap();
    fixture
}

/// A fixture with a 10 ms lease and one held record under `c1`'s lease, pulled at
/// `T0`.
fn short_lease() -> (Fixture, LeaseId) {
    let mut short = config();
    short.lease_ttl = Duration::from_millis(10);
    let mut fixture = Fixture::with_config(short);
    fixture.publish("pk", "k", 1, "v").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    (fixture, lease)
}

// scenario: S023
// obligation: rule-success.PublishNewKey
// obligation: rule-success.ReviveIdlePocket
// obligation: transition-edge.Pocket.idle.queued
// obligation: rule-failure.ReviveIdlePocket.2
// obligation: when-set.ReviveIdlePocket.Pocket.position
#[test]
fn a_publish_revives_an_idle_pocket_at_the_back() {
    let mut fixture = two_pockets();
    let lease = fixture.pull("c1", 10).lease;
    fixture.ack("c1", lease, "a", "a1").unwrap();
    fixture.ack("c1", lease, "a", "a2").unwrap();
    fixture.release("c1", lease).unwrap();
    let idle = fixture.pocket("a");
    assert_eq!((idle.status, idle.position), (PocketStatus::Idle, None));
    fixture.publish("c", "c1", 1, "c").unwrap();
    let next = fixture.snapshot().next_position;
    assert_eq!(
        fixture.publish("a", "a3", 1, "a3"),
        Ok(PublishOutcome::NewKey)
    );
    let pocket = fixture.pocket("a");
    assert_eq!(pocket.status, PocketStatus::Queued);
    assert_eq!(
        fixture.record("a", "a3").position,
        next,
        "PublishNewKey takes its position first"
    );
    assert_eq!(
        pocket.position,
        Some(next.next()),
        "then the revive: the back"
    );
    assert_eq!(pocket.consecutive_expiries, 0);
    assert_eq!(fixture.order(), ["b", "c", "a"]);
    fixture.publish("a", "a4", 1, "a4").unwrap();
    assert_eq!(
        fixture.pocket("a").position,
        Some(next.next()),
        "a queued pocket stays put"
    );
    invariants::all(&fixture.snapshot());
}

// Revive corner 1: publishing a key an idle pocket held and lost answers NewKey too.
// scenario: S109
// obligation: rule-success.PublishNewKey
// obligation: rule-success.ReviveIdlePocket
#[test]
fn a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it() {
    let mut fixture = two_pockets();
    let a_lease = fixture.pull("c1", 10).lease;
    fixture.ack("c1", a_lease, "a", "a1").unwrap();
    fixture.ack("c1", a_lease, "a", "a2").unwrap();
    fixture.release("c1", a_lease).unwrap();
    assert_eq!(fixture.pocket("a").status, PocketStatus::Idle);
    assert_eq!(
        fixture.publish("a", "a1", 1, "a1"),
        Ok(PublishOutcome::NewKey)
    );
    assert_eq!(fixture.pocket("a").status, PocketStatus::Queued);
    assert_eq!(fixture.order(), ["b", "a"]);
    invariants::all(&fixture.snapshot());
}

// scenario: S035
// obligation: rule-success.PullWithinLease
// obligation: rule-failure.PullClaimsFrontPocket.1
// obligation: rule-failure.PullFindsNoPocket.1
#[test]
fn a_consumer_with_a_lease_never_gets_no_pocket_available_or_another_pocket() {
    let mut fixture = two_pockets();
    let lease = fixture.pull("c1", 1).lease;
    let again = fixture.pull("c1", 1);
    assert_eq!((again.lease, again.pocket_key.as_str()), (lease, "a"));
    let theirs = fixture.pull("c2", 10).lease;
    assert!(fixture.order().is_empty(), "no pocket is queued");
    let empty = fixture.pull("c1", 10);
    assert_eq!((empty.lease, empty.pocket_key.as_str()), (lease, "a"));
    assert_eq!(empty.records.len(), 0);
    fixture.release("c2", theirs).unwrap();
    let still = fixture.pull("c1", 10);
    assert_eq!((still.lease, still.pocket_key.as_str()), (lease, "a"));
    fixture.release("c1", lease).unwrap();
    let other = fixture.pull("c1", 10);
    assert_ne!(other.lease, lease);
    assert_eq!(other.pocket_key.as_str(), "b");
}

// scenario: S050
// obligation: rule-success.Renew
#[test]
fn a_renew_extends_the_lease_to_now_plus_lease_ttl() {
    let (mut fixture, lease) = short_lease();
    fixture.advance(6);
    assert_eq!(fixture.renew("c1", lease), Ok(T0.saturating_add_millis(16)));
    let snapshot = fixture.snapshot();
    let [active] = snapshot.leases.as_slice() else {
        panic!("one lease")
    };
    assert_eq!(active.expires_at, T0.saturating_add_millis(16));
    assert_eq!(active.granted_at, T0, "a renew is not a new grant");
    invariants::granted_before_expiry(&snapshot);
}

// scenario: S051
// obligation: rule-success.Renew
#[test]
fn renewals_do_not_stack() {
    let (mut fixture, lease) = short_lease();
    fixture.advance(4);
    fixture.ack("c1", lease, "pk", "k").unwrap();
    assert_eq!(
        fixture.lease_view("c1").unwrap().expires_at,
        T0.saturating_add_millis(14)
    );
    fixture.advance(2);
    let first = fixture.renew("c1", lease).unwrap();
    let second = fixture.renew("c1", lease).unwrap();
    assert_eq!((first, second), (T0.saturating_add_millis(16), first));
    assert_eq!(fixture.snapshot().leases.len(), 1);
}

// scenario: S052
// obligation: rule-failure.Renew.2
// obligation: transition-terminal.Lease.status
// obligation: guarantee.LeaseActionRefusals
#[test]
fn a_renew_of_an_ended_lease_is_rejected_and_moves_nothing() {
    let (mut fixture, lease) = short_lease();
    fixture.release("c1", lease).unwrap();
    fixture.advance(3);
    let ended = LeaseActionError::LeaseNotActive(lease);
    fixture.refused(&ended, |f| f.renew("c1", lease));
    fixture.pull("c1", 10);
    fixture.refused(&ended, |f| f.renew("c1", lease));
}

// scenario: S053
// obligation: rule-success.ReleaseRequeuesPocket
// obligation: rule-success.RequeueUnsettledRecord
// obligation: rule-success.ConsumeAckedRecord
// obligation: rule-failure.ReleaseIdlesEmptyPocket.5
// obligation: transition-edge.Pocket.leased.queued
// obligation: transition-edge.Record.held.queued
#[test]
fn a_release_requeues_the_pocket_at_the_back_and_its_held_records_in_place() {
    let mut fixture = two_pockets();
    let a2 = fixture.record("a", "a2").position;
    let lease = fixture.pull("c1", 10).lease;
    fixture.ack("c1", lease, "a", "a1").unwrap();
    assert_eq!(
        fixture.record("a", "a1").status,
        held_as(1, "a1", Mark::Acked, None, None),
        "an acked record stays until the lease ends"
    );
    fixture.advance(7);
    let next = fixture.snapshot().next_position;
    let (fate, ended_id) = fixture.release("c1", lease).unwrap();
    assert_eq!((fate, ended_id), (PocketFate::Queued, lease));
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Queued, Some(next), 0)
    );
    let record = fixture.record("a", "a2");
    assert_eq!((record.status, record.position), (RecordStatus::Queued, a2));
    assert_eq!(pocket.records.len(), 1, "the acked a1 is consumed");
    assert_eq!(fixture.order(), ["b", "a"]);
    let snapshot = fixture.snapshot();
    assert!(
        snapshot.leases.is_empty(),
        "an ended lease leaves the registry"
    );
    invariants::all(&snapshot);
    assert_eq!(fixture.pull("c1", 10).pocket_key.as_str(), "b");
}

// scenario: S054
// obligation: rule-success.ReleaseRequeuesPocket
// obligation: rule-success.ConsumeAckedVersionQueueDeferred
// obligation: rule-failure.ReleaseIdlesEmptyPocket.5
// obligation: projection.Pocket.ending_records
#[test]
fn a_release_with_only_an_acked_record_and_its_deferred_version_requeues_the_pocket() {
    let (mut fixture, lease) = short_lease();
    fixture.publish("pk", "k", 2, "v2").unwrap();
    fixture.ack("c1", lease, "pk", "k").unwrap();
    assert_eq!(
        fixture.record("pk", "k").status,
        held_as(1, "v", Mark::Acked, None, Some(2)),
        "acked, with v2 deferred: not one of the ending records"
    );
    let (fate, ended_id) = fixture.release("c1", lease).unwrap();
    assert_eq!((fate, ended_id), (PocketFate::Queued, lease));
    assert_eq!(fixture.pocket("pk").status, PocketStatus::Queued);
    let record = fixture.record("pk", "k");
    assert_eq!(
        (record.status, record.version.rank, record.position),
        (RecordStatus::Queued, Rank::new(2), Position::new(2))
    );
    invariants::all(&fixture.snapshot());
}

// scenario: S055
// obligation: rule-success.ReleaseIdlesEmptyPocket
// obligation: rule-failure.ReleaseRequeuesPocket.5
// obligation: transition-edge.Pocket.leased.idle
// obligation: when-presence.Pocket.position
// obligation: invariant.Pocket.IdleHasNoRecords
#[test]
fn a_release_idles_an_empty_pocket() {
    let mut fixture = two_pockets();
    let lease = fixture.pull("c1", 10).lease;
    for key in ["a1", "a2"] {
        fixture.ack("c1", lease, "a", key).unwrap();
    }
    let leased = fixture.pocket("a");
    assert_eq!(
        (leased.status, leased.position),
        (PocketStatus::Leased, Some(Position::new(0))),
        "a leased pocket keeps the position it was claimed from"
    );
    let next = fixture.snapshot().next_position;
    let (fate, ended_id) = fixture.release("c1", lease).unwrap();
    assert_eq!((fate, ended_id), (PocketFate::Idle, lease));
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.consecutive_expiries, pocket.position),
        (PocketStatus::Idle, 0, None),
        "an idle pocket has no position"
    );
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.next_position, next, "and the release allots none");
    invariants::idle_has_no_records(&snapshot);
    invariants::all(&snapshot);
    assert_eq!(fixture.order(), ["b"]);
    assert_eq!(fixture.pull("c1", 10).pocket_key.as_str(), "b");
    assert_eq!(
        fixture.try_pull("c2", 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
}

// scenario: S057
// obligation: rule-failure.ReleaseRequeuesPocket.2
// obligation: rule-failure.ReleaseIdlesEmptyPocket.2
// obligation: transition-terminal.Lease.status
// obligation: guarantee.LeaseActionRefusals
#[test]
fn a_second_release_is_rejected_and_a_release_at_the_grant_instant_is_legal() {
    let (mut fixture, lease) = short_lease();
    let (fate, ended_id) = fixture.release("c1", lease).unwrap();
    assert_eq!((fate, ended_id), (PocketFate::Queued, lease));
    let again = LeaseActionError::LeaseNotActive(lease);
    fixture.refused(&again, |f| f.release("c1", lease));
}

// scenario: S068
// obligation: guarantee.ActionsNameTheirLease
// obligation: guarantee.LeaseActionRefusals
// obligation: rule-failure.AckMarksRecord.2
// obligation: rule-failure.AckRepeats.2
// obligation: rule-failure.NackMarksRecord.2
// obligation: rule-failure.NackRepeats.2
// obligation: rule-failure.Renew.2
// obligation: rule-failure.ReleaseRequeuesPocket.2
// obligation: rule-failure.ReleaseIdlesEmptyPocket.2
#[test]
fn a_consumer_that_re_claims_the_same_pocket_cannot_use_its_old_lease() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "k", 1, "v1").unwrap();
    let old = fixture.pull("c1", 10).lease;
    fixture.release("c1", old).unwrap();
    fixture.publish("pk", "k", 2, "v2").unwrap();
    let new = fixture.pull("c1", 10);
    assert_ne!(new.lease, old);
    assert_eq!(new.pocket_key.as_str(), "pk");
    assert_eq!(new.records[0].version.rank, Rank::new(2));
    fixture.advance(5);
    let ended = LeaseActionError::LeaseNotActive(old);
    fixture.refused(&ended, |f| f.renew("c1", old));
    fixture.refused(&ended, |f| f.ack("c1", old, "pk", "k"));
    fixture.refused(&ended, |f| f.nack("c1", old, "pk", "k"));
    fixture.refused(&ended, |f| f.release("c1", old));
    let expires_at = fixture.ack("c1", new.lease, "pk", "k");
    assert_eq!(expires_at, Ok(at(5) + LEASE_TTL));
    assert_eq!(expires_at, Ok(fixture.lease_view("c1").unwrap().expires_at));
}

// scenario: S070
// obligation: rule-failure.AckMarksRecord.3
// obligation: rule-failure.NackMarksRecord.3
// obligation: rule-failure.Renew.3
// obligation: rule-failure.ReleaseRequeuesPocket.3
// obligation: rule-failure.ReleaseIdlesEmptyPocket.3
// obligation: guarantee.ExclusivePocket
// obligation: guarantee.LeaseActionRefusals
#[test]
fn a_consumer_cannot_act_on_another_consumers_lease() {
    let mut fixture = two_pockets();
    let mine = fixture.pull("c1", 10).lease;
    fixture.pull("c2", 10);
    let not_yours = LeaseActionError::LeaseNotYours(mine);
    fixture.refused(&not_yours, |f| f.ack("c2", mine, "a", "a1"));
    fixture.refused(&not_yours, |f| f.nack("c2", mine, "a", "a1"));
    fixture.refused(&not_yours, |f| f.renew("c2", mine));
    fixture.refused(&not_yours, |f| f.release("c2", mine));
    fixture.refused(&not_yours, |f| f.ack("c3", mine, "a", "absent"));
    fixture.refused(&not_yours, |f| f.nack("c3", mine, "a", "absent"));
    fixture.release("c1", mine).unwrap();
    let ended = LeaseActionError::LeaseNotActive(mine);
    fixture.refused(&ended, |f| f.ack("c2", mine, "a", "a1"));
    fixture.refused(&ended, |f| f.nack("c2", mine, "a", "a1"));
    fixture.refused(&ended, |f| f.renew("c2", mine));
    fixture.refused(&ended, |f| f.release("c2", mine));
}

// scenario: S076
// obligation: surface-exposure.Consuming
// obligation: projection.Pocket.held_records
#[test]
fn the_consumer_view_exposes_only_the_active_lease_and_its_held_versions() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "k", 1, "v1").unwrap();
    fixture.publish("pk", "queued", 1, "q").unwrap();
    fixture.publish("other", "x", 1, "x").unwrap();
    let lease = fixture.pull("c1", 1).lease;
    let other_lease = fixture.pull("c2", 10).lease;
    fixture.publish("pk", "k", 3, "v3").unwrap();
    assert_eq!(
        fixture.snapshot().superseded.len(),
        0,
        "v1 is held, not shed"
    );
    let view = fixture.lease_view("c1").unwrap();
    assert_eq!(view.lease_id, lease);
    assert_eq!(view.pocket_key.as_str(), "pk");
    assert_eq!(view.expires_at, T0 + LEASE_TTL);
    assert_eq!(marked_keys(&view.records), ["k"], "only the held records");
    assert_eq!(
        (
            view.records[0].version.rank,
            &view.records[0].version.payload
        ),
        (Rank::new(1), &Payload::from(b"v1".as_slice())),
        "the held version, not the latest"
    );
    assert_eq!(view.records[0].mark, Mark::Unsettled);
    fixture.release("c1", lease).unwrap();
    assert_eq!(fixture.lease_view("c1"), None);
    let other_view = fixture.lease_view("c2").unwrap();
    assert_eq!(other_view.lease_id, other_lease);
    assert_eq!(marked_keys(&other_view.records), ["x"]);
}

/// How a test ends `c1`'s lease: released at 50 ms, or lapsed by a tick at
/// 2,000 ms, past every expiry these tests reach and before any entry they shed
/// decays.
#[derive(Clone, Copy, Debug)]
enum Ending {
    Release,
    Lapse,
}

const ENDINGS: [Ending; 2] = [Ending::Release, Ending::Lapse];

impl Ending {
    /// Ends `lease` this way (expecting `expected_fate` when released) and returns
    /// the instant it ended.
    fn end(self, fixture: &mut Fixture, lease: LeaseId, expected_fate: PocketFate) -> Timestamp {
        match self {
            Self::Release => {
                fixture.at(50);
                assert_eq!(fixture.release("c1", lease), Ok((expected_fate, lease)));
                at(50)
            }
            Self::Lapse => {
                fixture.at(2_000);
                let report = fixture.tick();
                let lapsed: Vec<LeaseId> = report.lapsed.iter().map(|l| l.id).collect();
                assert_eq!(lapsed, [lease], "the lease lapsed");
                at(2_000)
            }
        }
    }

    /// The pocket's consecutive-expiry count after this end of a lease that
    /// started at 0: a release resets it and a lapse counts one.
    const fn count(self) -> u32 {
        match self {
            Self::Release => 0,
            Self::Lapse => 1,
        }
    }
}

/// `pk` with `k` at rank 1, payload `v1`, at position 1 and `early` at 2; `c1`
/// pulls `k` alone at `T0`, and `v3` arrives at 10 ms, deferred behind `v1` at
/// arrival position 3.
fn v3_deferred_behind_v1() -> (Fixture, LeaseId) {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "k", 1, "v1").unwrap();
    fixture.publish("pk", "early", 1, "e").unwrap();
    let lease = fixture.pull("c1", 1).lease;
    fixture.at(10);
    assert_eq!(
        fixture.publish("pk", "k", 3, "v3"),
        Ok(PublishOutcome::Superseded)
    );
    let record = fixture.record("pk", "k");
    assert_eq!(
        (record.status, record.version.rank),
        (
            held_as(1, "v1", Mark::Unsettled, None, Some(3)),
            Rank::new(3)
        ),
        "v3 is deferred behind the held v1"
    );
    (fixture, lease)
}

/// Checks that `pk` is queued with the count `ending` leaves, that `k` is queued
/// at `rank` and `position`, and that `c2` is handed `order`.
fn after_the_end(
    fixture: &mut Fixture,
    ending: Ending,
    (rank, position): (i64, u64),
    order: &[&str],
) {
    let pocket = fixture.pocket("pk");
    assert_eq!(
        (pocket.status, pocket.consecutive_expiries),
        (PocketStatus::Queued, ending.count()),
        "{ending:?}"
    );
    let record = fixture.record("pk", "k");
    assert_eq!(
        (record.status, record.version.rank, record.position),
        (
            RecordStatus::Queued,
            Rank::new(rank),
            Position::new(position)
        ),
        "{ending:?}"
    );
    assert_eq!(keys(&fixture.pull("c2", 10).records), order, "{ending:?}");
}

// scenario: S078
// obligation: rule-success.ConsumeAckedVersionQueueDeferred
// obligation: rule-failure.ConsumeAckedRecord.4
// obligation: guarantee.MarksStandHoweverLeaseEnds
// obligation: guarantee.EveryDropIsVisible
// obligation: guarantee.OldestSlotNewestPayload
#[test]
fn scenario_a_an_acked_version_is_consumed_and_the_deferred_one_queued_at_its_arrival() {
    for ending in ENDINGS {
        let (mut fixture, lease) = v3_deferred_behind_v1();
        fixture.at(20);
        fixture.ack("c1", lease, "pk", "k").unwrap();
        ending.end(&mut fixture, lease, PocketFate::Queued);
        let snapshot = fixture.snapshot();
        assert_eq!(
            shed_rows(&snapshot),
            [],
            "{ending:?}: v1 is recorded nowhere"
        );
        assert_eq!(letter_rows(&snapshot), [], "{ending:?}");
        after_the_end(&mut fixture, ending, (3, 3), &["early", "k"]);
    }
}

// scenario: S079
// obligation: rule-success.DeadLetterNackedVersionQueueDeferred
// obligation: rule-entity-creation.DeadLetterNackedVersionQueueDeferred.1
// obligation: rule-failure.DeadLetterNackedRecord.4
// obligation: guarantee.MarksStandHoweverLeaseEnds
#[test]
fn scenario_b_a_nacked_version_is_dead_lettered_and_the_deferred_one_queued_at_its_arrival() {
    for ending in ENDINGS {
        let (mut fixture, lease) = v3_deferred_behind_v1();
        fixture.at(20);
        fixture.nack("c1", lease, "pk", "k").unwrap();
        assert_eq!(fixture.snapshot().dead_letters.len(), 0, "{ending:?}");
        let ended = ending.end(&mut fixture, lease, PocketFate::Queued);
        let snapshot = fixture.snapshot();
        let letter = ("pk", "k", 1, "v1", "c1", at(20), ended + DEAD_LETTER_TTL);
        assert_eq!(letter_rows(&snapshot), [letter], "{ending:?}");
        assert_eq!(shed_rows(&snapshot), [], "{ending:?}");
        after_the_end(&mut fixture, ending, (3, 3), &["early", "k"]);
    }
}

// scenario: S080
// obligation: rule-success.Supersede
// obligation: rule-success.DeadLetterNackedVersionQueueDeferred
// obligation: guarantee.NothingLostWhileHeld
// obligation: guarantee.OldestSlotNewestPayload
#[test]
fn scenario_c_v3_is_shed_when_v5_arrives_and_v5_takes_v3s_arrival_position() {
    for ending in ENDINGS {
        let (mut fixture, lease) = v3_deferred_behind_v1();
        fixture.at(15);
        fixture.publish("pk", "between", 1, "b").unwrap();
        fixture.at(18);
        fixture.publish("pk", "k", 5, "v5").unwrap();
        let v3 = (
            "pk",
            "k",
            3,
            "v3",
            ShedReason::Superseded,
            at(18),
            at(18) + SUPERSEDED_TTL,
        );
        assert_eq!(shed_rows(&fixture.snapshot()), [v3], "{ending:?}: at once");
        fixture.at(20);
        fixture.nack("c1", lease, "pk", "k").unwrap();
        let ended = ending.end(&mut fixture, lease, PocketFate::Queued);
        let snapshot = fixture.snapshot();
        assert_eq!(shed_rows(&snapshot), [v3], "{ending:?}");
        let letter = ("pk", "k", 1, "v1", "c1", at(20), ended + DEAD_LETTER_TTL);
        assert_eq!(letter_rows(&snapshot), [letter], "{ending:?}");
        after_the_end(&mut fixture, ending, (5, 3), &["early", "k", "between"]);
    }
}

// scenario: S081
// obligation: rule-success.SupersedeUnsettledHeldVersion
// obligation: rule-entity-creation.SupersedeUnsettledHeldVersion.1
// obligation: rule-failure.RequeueUnsettledRecord.4
// obligation: guarantee.EveryDropIsVisible
// obligation: guarantee.HeldSetStableUntilLeaseEnds
// obligation: guarantee.ExpiryRecoversWithinTtl
#[test]
fn scenario_d_an_unsettled_version_is_superseded_at_the_end_and_v3_takes_its_position() {
    for ending in ENDINGS {
        let (mut fixture, lease) = v3_deferred_behind_v1();
        assert_eq!(fixture.snapshot().superseded.len(), 0, "{ending:?}");
        let ended = ending.end(&mut fixture, lease, PocketFate::Queued);
        let snapshot = fixture.snapshot();
        let v1 = (
            "pk",
            "k",
            1,
            "v1",
            ShedReason::Superseded,
            ended,
            ended + SUPERSEDED_TTL,
        );
        assert_eq!(shed_rows(&snapshot), [v1], "{ending:?}: shed at the end");
        assert_eq!(letter_rows(&snapshot), [], "{ending:?}");
        after_the_end(&mut fixture, ending, (3, 1), &["k", "early"]);
    }
}

// scenario: S087
// obligation: rule-success.ReleaseIdlesEmptyPocket
// obligation: rule-success.LeaseExpiryIdlesEmptyPocket
// obligation: rule-success.ConsumeAckedRecord
// obligation: rule-success.DeadLetterNackedRecord
// obligation: rule-failure.ReleaseRequeuesPocket.5
// obligation: rule-failure.LeaseExpiryKeepsPocketAtFront.5
// obligation: projection.Pocket.ending_records
#[test]
fn a_pocket_whose_records_were_all_acked_or_nacked_idles_on_release_and_on_lapse() {
    for ending in ENDINGS {
        let mut fixture = two_pockets();
        let lease = fixture.pull("c1", 10).lease;
        fixture.at(20);
        fixture.ack("c1", lease, "a", "a1").unwrap();
        fixture.nack("c1", lease, "a", "a2").unwrap();
        assert_eq!(fixture.snapshot().dead_letters.len(), 0, "{ending:?}");
        let ended = ending.end(&mut fixture, lease, PocketFate::Idle);
        let pocket = fixture.pocket("a");
        assert_eq!(
            (
                pocket.status,
                pocket.position,
                pocket.consecutive_expiries,
                pocket.records.len()
            ),
            (PocketStatus::Idle, None, ending.count(), 0),
            "{ending:?}"
        );
        let letter = ("a", "a2", 1, "a2", "c1", at(20), ended + DEAD_LETTER_TTL);
        assert_eq!(letter_rows(&fixture.snapshot()), [letter], "{ending:?}");
        assert_eq!(fixture.order(), ["b"], "{ending:?}");
    }
}

// scenario: S088
// obligation: rule-success.ReleaseRequeuesPocket
// obligation: rule-success.LeaseExpiryKeepsPocketAtFront
// obligation: rule-success.ConsumeAckedRecord
// obligation: rule-success.ConsumeAckedVersionQueueDeferred
// obligation: rule-failure.ReleaseIdlesEmptyPocket.5
// obligation: rule-failure.LeaseExpiryIdlesEmptyPocket.5
#[test]
fn a_pocket_whose_records_were_all_acked_with_one_deferred_version_is_queued() {
    for ending in ENDINGS {
        let mut fixture = two_pockets();
        let lease = fixture.pull("c1", 10).lease;
        fixture.at(10);
        fixture.publish("a", "a2", 2, "newer").unwrap();
        assert_eq!(
            fixture.record("a", "a2").status,
            held_as(1, "a2", Mark::Unsettled, None, Some(5)),
            "{ending:?}"
        );
        fixture.at(20);
        for key in ["a1", "a2"] {
            fixture.ack("c1", lease, "a", key).unwrap();
        }
        ending.end(&mut fixture, lease, PocketFate::Queued);
        let pocket = fixture.pocket("a");
        assert_eq!(
            (pocket.status, pocket.consecutive_expiries),
            (PocketStatus::Queued, ending.count()),
            "{ending:?}"
        );
        let [record] = pocket.records.as_slice() else {
            panic!("{ending:?}: only a2's newer version is left")
        };
        assert_eq!(
            (
                record.key.as_str(),
                record.status.clone(),
                record.version.rank
            ),
            ("a2", RecordStatus::Queued, Rank::new(2)),
            "{ending:?}"
        );
        assert_eq!(record.position, Position::new(5), "{ending:?}");
        let snapshot = fixture.snapshot();
        assert_eq!(
            (shed_rows(&snapshot), letter_rows(&snapshot)),
            (vec![], vec![])
        );
    }
}

// scenario: S089
// obligation: rule-success.LeaseExpiryParksPocket
// obligation: rule-success.DeadLetterNackedRecord
// obligation: rule-entity-creation.DeadLetterNackedRecord.1
// obligation: rule-failure.LeaseExpiryIdlesEmptyPocket.4
#[test]
fn at_an_expiry_limit_of_one_a_pocket_of_nacks_parks_with_no_records_and_its_dead_letters() {
    let mut limit_one = config();
    limit_one.max_consecutive_expiries = 1;
    let mut fixture = Fixture::with_config(limit_one);
    fixture.publish("a", "a1", 1, "a1").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.at(20);
    for key in ["a1", "a2"] {
        fixture.nack("c1", lease, "a", key).unwrap();
    }
    assert_eq!(
        fixture.snapshot().dead_letters.len(),
        0,
        "not before the lapse"
    );
    let ended = Ending::Lapse.end(&mut fixture, lease, PocketFate::Idle);
    let pocket = fixture.pocket("a");
    assert_eq!(
        (
            pocket.status,
            pocket.position,
            pocket.consecutive_expiries,
            pocket.records.len()
        ),
        (PocketStatus::Parked, None, 1, 0)
    );
    let expires_at = ended + DEAD_LETTER_TTL;
    assert_eq!(
        letter_rows(&fixture.snapshot()),
        [
            ("a", "a1", 1, "a1", "c1", at(20), expires_at),
            ("a", "a2", 1, "a2", "c1", at(20), expires_at)
        ]
    );
}

// scenario: S093
// obligation: rule-success.LeaseExpiryParksPocket
// obligation: rule-success.ConsumeAckedVersionQueueDeferred
// obligation: rule-success.DeadLetterNackedVersionQueueDeferred
// obligation: rule-entity-creation.DeadLetterNackedVersionQueueDeferred.1
// obligation: rule-failure.LeaseExpiryKeepsPocketAtFront.4
#[test]
fn at_an_expiry_limit_of_one_a_marked_version_with_a_deferred_one_parks_with_it_queued() {
    for mark in [Mark::Acked, Mark::Nacked] {
        let mut limit_one = config();
        limit_one.max_consecutive_expiries = 1;
        let mut fixture = Fixture::with_config(limit_one);
        fixture.publish("pk", "k", 1, "v1").unwrap();
        fixture.publish("pk", "early", 1, "e").unwrap();
        fixture.publish("other", "o", 1, "o").unwrap();
        let lease = fixture.pull("c1", 1).lease;
        fixture.at(10);
        fixture.publish("pk", "k", 3, "v3").unwrap();
        let held = held_as(1, "v1", Mark::Unsettled, None, Some(5));
        assert_eq!(fixture.record("pk", "k").status, held, "{mark:?}");
        fixture.at(20);
        fixture.mark_as("c1", lease, ("pk", "k"), mark);
        let ended = Ending::Lapse.end(&mut fixture, lease, PocketFate::Queued);
        let pocket = fixture.pocket("pk");
        assert_eq!(
            (pocket.status, pocket.position, pocket.consecutive_expiries),
            (PocketStatus::Parked, None, 1),
            "{mark:?}"
        );
        assert_eq!(fixture.order(), ["other"], "{mark:?}");
        let records: Vec<_> = (pocket.records.iter())
            .map(|r| {
                (
                    r.key.as_str(),
                    r.status.clone(),
                    r.version.rank.get(),
                    text(&r.version.payload),
                )
            })
            .collect();
        let queued = RecordStatus::Queued;
        let expected = [("early", queued.clone(), 1, "e"), ("k", queued, 3, "v3")];
        assert_eq!(records, expected, "{mark:?}: v3 is kept, queued");
        let positions: Vec<u64> = (pocket.records.iter())
            .map(|record| record.position.get())
            .collect();
        assert_eq!(positions, [2, 5], "{mark:?}: v3 at its arrival position");
        let snapshot = fixture.snapshot();
        assert_eq!(shed_rows(&snapshot), [], "{mark:?}");
        let letters = match mark {
            Mark::Nacked => vec![("pk", "k", 1, "v1", "c1", at(20), ended + DEAD_LETTER_TTL)],
            _ => vec![],
        };
        assert_eq!(letter_rows(&snapshot), letters, "{mark:?}");
    }
}

// scenario: S091
// obligation: rule-success.SupersedeUnsettledHeldVersion
// obligation: rule-success.DeadLetterNackedRecord
// obligation: guarantee.HeldSetStableUntilLeaseEnds
// obligation: guarantee.HeldRecordsOldestFirst
#[test]
fn the_entries_one_lease_end_creates_come_out_smallest_held_position_first() {
    let mut fixture = Fixture::new();
    // Positions 1 to 4; the key order is the reverse of the position order.
    for key in ["z", "y", "b", "a"] {
        fixture.publish("pk", key, 1, key).unwrap();
    }
    let lease = fixture.pull("c1", 10).lease;
    fixture.at(10);
    for key in ["b", "z"] {
        fixture.publish("pk", key, 2, "newer").unwrap();
    }
    assert_eq!(
        fixture.snapshot().superseded.len(),
        0,
        "nothing is shed while held"
    );
    fixture.at(20);
    for key in ["a", "y"] {
        fixture.nack("c1", lease, "pk", key).unwrap();
    }
    fixture.at(50);
    fixture.release("c1", lease).unwrap();
    let snapshot = fixture.snapshot();
    let (shed_at, shed_expiry) = (at(50), at(50) + SUPERSEDED_TTL);
    assert_eq!(
        shed_rows(&snapshot),
        [
            (
                "pk",
                "z",
                1,
                "z",
                ShedReason::Superseded,
                shed_at,
                shed_expiry
            ),
            (
                "pk",
                "b",
                1,
                "b",
                ShedReason::Superseded,
                shed_at,
                shed_expiry
            )
        ]
    );
    let letter_expiry = at(50) + DEAD_LETTER_TTL;
    assert_eq!(
        letter_rows(&snapshot),
        [
            ("pk", "y", 1, "y", "c1", at(20), letter_expiry),
            ("pk", "a", 1, "a", "c1", at(20), letter_expiry)
        ]
    );
    let positions: Vec<(&str, u64)> = (snapshot.pockets[0].records.iter())
        .map(|record| (record.key.as_str(), record.position.get()))
        .collect();
    assert_eq!(positions, [("b", 3), ("z", 1)], "held positions kept");
}

#[derive(Clone, Debug, Default)]
struct OneOrExhausted(Arc<AtomicBool>);

impl LeaseIds for OneOrExhausted {
    fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError> {
        if self.0.swap(true, Ordering::SeqCst) {
            Err(LeaseIdError::Exhausted)
        } else {
            next_uuid_v7(now, last, 0)
        }
    }
}

#[derive(Clone, Copy, Debug)]
struct FixedOne;

impl LeaseIds for FixedOne {
    fn next(&self, _now: Timestamp, _last: LeaseId) -> Result<LeaseId, LeaseIdError> {
        next_uuid_v7(Timestamp::from_millis(100), LeaseId::from_u128(0), 0)
    }
}

fn publish_two_pockets<L: LeaseIds>(queue: &mut Queue<MemoryRecords, FakeClock, L>) {
    for pk in ["a", "b"] {
        queue
            .publish(Publication::new(
                PocketKey::new(pk),
                RecordKey::new("k"),
                Version::new(Rank::new(1), Payload::default(), None),
            ))
            .unwrap();
    }
}

fn check_active_lease_refusals(fixture: &mut Fixture, lease: LeaseId, theirs: LeaseId) {
    fixture.at(500);
    let before = fixture.snapshot();
    let unknown = LeaseId::from_u128(99);
    for (who, target, expected) in [
        ("c1", unknown, LeaseActionError::LeaseNotActive(unknown)),
        ("c1", theirs, LeaseActionError::LeaseNotYours(theirs)),
        ("nobody", lease, LeaseActionError::LeaseNotYours(lease)),
    ] {
        assert_eq!(
            fixture.ack(who, target, "pk", "held"),
            Err(expected.clone())
        );
        assert_eq!(fixture.snapshot(), before);
        assert_eq!(
            fixture.nack(who, target, "pk", "held"),
            Err(expected.clone())
        );
        assert_eq!(fixture.snapshot(), before);
        assert_eq!(fixture.renew(who, target), Err(expected.clone()));
        assert_eq!(fixture.snapshot(), before);
        assert_eq!(fixture.release(who, target), Err(expected));
        assert_eq!(fixture.snapshot(), before);
    }
    check_record_not_held_refusals(fixture, lease, &before);
}

fn check_record_not_held_refusals(
    fixture: &mut Fixture,
    lease: LeaseId,
    before: &libpachinko::testing::Snapshot,
) {
    for key in ["absent", "queued", "x"] {
        let not_held = LeaseActionError::RecordNotHeld {
            pocket_key: PocketKey::new("pk"),
            record_key: RecordKey::new(key),
        };
        assert_eq!(fixture.ack("c1", lease, "pk", key), Err(not_held.clone()));
        assert_eq!(fixture.snapshot(), *before);
        assert_eq!(fixture.nack("c1", lease, "pk", key), Err(not_held));
        assert_eq!(fixture.snapshot(), *before);
    }
}

fn check_ended_lease_refusals(fixture: &mut Fixture, lease: LeaseId) {
    fixture.at(150);
    fixture.release("c1", lease).unwrap();
    fixture.at(500);
    let after_release = fixture.snapshot();
    assert_eq!(after_release.latest, at(150));
    let ended = LeaseActionError::LeaseNotActive(lease);
    assert_eq!(fixture.ack("c1", lease, "pk", "held"), Err(ended.clone()));
    assert_eq!(fixture.nack("c1", lease, "pk", "held"), Err(ended.clone()));
    assert_eq!(fixture.renew("c1", lease), Err(ended.clone()));
    assert_eq!(fixture.release("c1", lease), Err(ended));
    assert_eq!(fixture.snapshot(), after_release);
}

fn check_claim_id_refusals() {
    let (t100, t500) = (Timestamp::from_millis(100), Timestamp::from_millis(500));

    let clock = FakeClock::new(t100);
    let mut exhausted = Queue::new(config(), clock.clone(), OneOrExhausted::default()).unwrap();
    publish_two_pockets(&mut exhausted);
    assert!(matches!(
        exhausted.pull(&consumer("c1"), 1),
        Ok(PullOutcome::Batch { .. })
    ));
    clock.set(t500);
    let before = exhausted.snapshot();
    assert_eq!(before.latest, t100);
    assert_eq!(
        exhausted.pull(&consumer("c2"), 1),
        Err(PullError::LeaseId(LeaseIdError::Exhausted))
    );
    assert_eq!(exhausted.snapshot(), before);

    let clock = FakeClock::new(t100);
    let mut repeated = Queue::new(config(), clock.clone(), FixedOne).unwrap();
    publish_two_pockets(&mut repeated);
    let Ok(PullOutcome::Batch { lease: active, .. }) = repeated.pull(&consumer("c1"), 1) else {
        panic!("c1 claims pocket a");
    };
    clock.set(t500);
    let before = repeated.snapshot();
    assert_eq!(before.latest, t100);
    assert_eq!(
        repeated.pull(&consumer("c2"), 1),
        Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
            given: active,
            last: active,
        }))
    );
    assert_eq!(repeated.snapshot(), before);
}

// scenario: S100
// obligation: rule-failure.AckMarksRecord.1
// obligation: rule-failure.AckRepeats.1
// obligation: rule-failure.NackMarksRecord.1
// obligation: rule-failure.NackRepeats.1
// obligation: rule-failure.Renew.1
// obligation: rule-failure.ReleaseRequeuesPocket.1
// obligation: rule-failure.ReleaseIdlesEmptyPocket.1
// obligation: guarantee.LeaseActionRefusals
#[test]
fn every_remaining_lease_action_and_claim_id_refusal_leaves_the_latest_time_alone() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "held", 1, "h").unwrap();
    fixture.publish("pk", "queued", 1, "q").unwrap();
    fixture.publish("other", "x", 1, "x").unwrap();
    fixture.at(100);
    let lease = fixture.pull("c1", 1).lease;
    let theirs = fixture.pull("c2", 1).lease;
    assert_eq!(fixture.snapshot().latest, at(100));

    check_active_lease_refusals(&mut fixture, lease, theirs);
    check_ended_lease_refusals(&mut fixture, lease);
    check_claim_id_refusals();
}

// scenario: S115
// obligation: rule-failure.AckMarksRecord.1
// obligation: rule-failure.AckRepeats.1
// obligation: rule-failure.NackMarksRecord.1
// obligation: rule-failure.NackRepeats.1
// obligation: rule-failure.Renew.1
// obligation: rule-failure.ReleaseRequeuesPocket.1
// obligation: rule-failure.ReleaseIdlesEmptyPocket.1
// obligation: guarantee.LeaseActionRefusals
#[test]
fn a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_and_changes_nothing() {
    let (mut fixture, own) = short_lease();
    fixture.advance(3);
    let never = next_uuid_v7(T0, own, 99).unwrap();
    assert!(never.is_uuid_v7());
    assert_ne!(never, own);
    let not_active = LeaseActionError::LeaseNotActive(never);
    // Key held by c1's own lease: the never-issued id is not passed over for `own`.
    fixture.refused(&not_active, |f| f.ack("c1", never, "pk", "k"));
    fixture.refused(&not_active, |f| f.nack("c1", never, "pk", "k"));
    // Key no lease holds: `LeaseNotActive`, not `RecordNotHeld` (lease before record).
    fixture.refused(&not_active, |f| f.ack("c1", never, "pk", "absent"));
    fixture.refused(&not_active, |f| f.nack("c1", never, "pk", "absent"));
    fixture.refused(&not_active, |f| f.renew("c1", never));
    fixture.refused(&not_active, |f| f.release("c1", never));
    assert_eq!(fixture.lease_view("c1").unwrap().lease_id, own);
}

// obligation: enum-comparable.PocketFate
#[test]
fn every_pocket_fate_is_distinct() {
    assert_ne!(PocketFate::Queued, PocketFate::Idle);
}

fn check_parked_revival_trace_context(ctx_a: &libpachinko::TraceContext) {
    use crate::fixture::{trace_ctx, version};

    let ctx_other = trace_ctx(
        "00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01",
        Some("o=1"),
    );
    let ctx_win = trace_ctx(
        "00-cccccccccccccccccccccccccccccccc-3333333333333333-01",
        Some("w=1"),
    );
    let mut park_cfg = config();
    park_cfg.lease_ttl = Duration::from_millis(10);
    park_cfg.max_consecutive_expiries = 1;
    let mut fixture = Fixture::with_config(park_cfg.clone());
    fixture
        .publish_version("pk", "k", version(1, "v1", Some(ctx_a.clone())))
        .unwrap();
    fixture.pull("c1", 10);
    fixture.advance(10);
    fixture.tick();
    assert_eq!(fixture.pocket("pk").status, PocketStatus::Parked);
    fixture
        .publish_version("pk", "other", version(1, "o", Some(ctx_other.clone())))
        .unwrap();
    let revived = fixture.pull("c2", 10);
    let pairs: Vec<_> = revived
        .records
        .iter()
        .map(|r| (r.key.as_str(), r.version.trace_context.clone()))
        .collect();
    assert_eq!(
        pairs,
        [("k", Some(ctx_a.clone())), ("other", Some(ctx_other))]
    );

    for winner_ctx in [Some(ctx_win), None] {
        let mut fixture = Fixture::with_config(park_cfg.clone());
        fixture
            .publish_version("pk", "k", version(1, "v1", Some(ctx_a.clone())))
            .unwrap();
        fixture.pull("c1", 10);
        fixture.advance(10);
        fixture.tick();
        assert_eq!(fixture.pocket("pk").status, PocketStatus::Parked);
        assert_eq!(
            fixture.publish_version("pk", "k", version(2, "v2", winner_ctx.clone())),
            Ok(PublishOutcome::Superseded)
        );
        assert_eq!(
            fixture.snapshot().superseded[0].version.trace_context,
            Some(ctx_a.clone())
        );
        assert_eq!(
            fixture.pull("c2", 10).records[0].version.trace_context,
            winner_ctx
        );
        fixture.check();
    }
}

// scenario: S125
#[test]
fn unsettled_trace_context_survives_release_lapse_and_parked_revival() {
    use crate::fixture::{trace_ctx, version};

    let ctx_a = trace_ctx(
        "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01",
        Some("a=1"),
    );
    let mut cfg = config();
    cfg.lease_ttl = Duration::from_millis(10);
    let mut fixture = Fixture::with_config(cfg);
    fixture
        .publish_version("pk", "k", version(1, "v1", Some(ctx_a.clone())))
        .unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.release("c1", lease).unwrap();
    assert_eq!(
        fixture.pull("c2", 10).records[0].version.trace_context,
        Some(ctx_a.clone())
    );
    fixture.advance(10);
    assert_eq!(fixture.tick().lapsed.len(), 1);
    assert_eq!(
        fixture.pull("c3", 10).records[0].version.trace_context,
        Some(ctx_a.clone())
    );
    check_parked_revival_trace_context(&ctx_a);
}

// scenario: S126
#[test]
fn dead_letter_retains_trace_context_across_release_and_lapse() {
    use crate::fixture::{trace_ctx, version};

    let ctx_a = trace_ctx(
        "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01",
        Some("a=1\tv=2"),
    );
    let ctx_b = trace_ctx(
        "00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01",
        Some("b=2"),
    );
    for by_release in [true, false] {
        for with_deferred in [false, true] {
            let mut fixture = Fixture::new();
            fixture
                .publish_version("pk", "k", version(1, "v1", Some(ctx_a.clone())))
                .unwrap();
            let lease = fixture.pull("c1", 10).lease;
            if with_deferred {
                fixture
                    .publish_version("pk", "k", version(2, "v2", Some(ctx_b.clone())))
                    .unwrap();
            }
            fixture.nack("c1", lease, "pk", "k").unwrap();
            if by_release {
                fixture.release("c1", lease).unwrap();
            } else {
                fixture.advance(2_000);
                fixture.tick();
            }
            let snap = fixture.snapshot();
            assert_eq!(snap.dead_letters.len(), 1);
            assert_eq!(
                snap.dead_letters[0].version.trace_context,
                Some(ctx_a.clone())
            );
            if with_deferred {
                assert_eq!(
                    fixture.pull("c2", 10).records[0].version.trace_context,
                    Some(ctx_b.clone())
                );
            } else {
                assert_eq!(snap.pockets[0].records.len(), 0);
            }
            fixture.advance(6_999);
            fixture.tick();
            assert_eq!(fixture.snapshot().dead_letters, snap.dead_letters);
            fixture.advance(1);
            assert_eq!(fixture.tick().decayed_dead_letters, 1);
            assert_eq!(fixture.snapshot().dead_letters, []);
            fixture.check();
        }
    }
}
