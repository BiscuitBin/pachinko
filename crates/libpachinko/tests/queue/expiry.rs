//! Lease expiry: `LeaseLapses` and the three rules that process `LeaseLapsed`,
//! parking and `ReviveParkedPocket`, fencing after a lapse, the branch-A order of a
//! lapse and a late action in both directions, the clock's clamp, the cost of a
//! tick, and the one strict order. Every tick goes through the fixture, which
//! checks every state invariant and `ExpiriesWithinLimit` after it.

use std::time::Duration;

use libpachinko::clock::FakeClock;
use libpachinko::lease_ids::{CountingLeaseIds, next_uuid_v7};
use libpachinko::records::{MemoryRecords, Position, RecordStatus};
use libpachinko::testing::{PocketStatus, ShedReason};
use libpachinko::{
    ConsumerId, LeaseActionError, LeaseId, LeaseStatus, Mark, Payload, PocketFate, PocketKey,
    Publication, PublishError, PublishOutcome, PullOutcome, Queue, Rank, RecordKey, TickReport,
    Timestamp,
};

use crate::counting::{Counting, recording};
use crate::fixture::{
    DEAD_LETTER_TTL, Fixture, SUPERSEDED_TTL, T0, config, consumer, held_as, invariants, keys,
    letter_rows, shed_rows, short_lease,
};

/// The lease every test here uses, in milliseconds.
const TTL: u64 = 10;

/// `T0` plus `millis`.
const fn at(millis: u64) -> Timestamp {
    T0.saturating_add_millis(millis)
}

/// A fixture with a 10 ms lease.
fn fixture() -> Fixture {
    Fixture::with_config(short_lease(TTL))
}

/// A fixture with a 10 ms lease and pocket `a` holding `a1` and `a2`, then pocket
/// `b` holding `b1`.
fn two_pockets() -> Fixture {
    let mut fixture = fixture();
    fixture.publish("a", "a1", 1, "a1").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    fixture.publish("b", "b1", 1, "b1").unwrap();
    fixture
}

impl Fixture {
    /// Moves the clock one lease on and ticks: the lease pulled at the previous
    /// instant lapses, and nothing else is due.
    fn lapse(&mut self) -> TickReport {
        self.advance(TTL);
        let report = self.tick();
        assert_eq!(report.lapsed.len(), 1, "one lease lapsed");
        report
    }

    /// `c1` claims the front pocket, which must be `pocket`, and lets the lease
    /// lapse.
    fn claim_and_lapse(&mut self, pocket: &str) -> TickReport {
        let batch = self.pull("c1", 10);
        assert_eq!(batch.pocket_key.as_str(), pocket);
        self.lapse()
    }

    /// A second queue forked from this one; the clock is shared.
    fn fork(&self) -> Self {
        Self {
            queue: self.queue.clone(),
            clock: self.clock.clone(),
            sent: self.sent.clone(),
        }
    }
}

/// Pocket `a` parked by three lapses in a row, with `b` queued behind it.
fn parked() -> Fixture {
    let mut fixture = two_pockets();
    for _ in 0..3 {
        fixture.claim_and_lapse("a");
    }
    assert_eq!(fixture.pocket("a").status, PocketStatus::Parked);
    fixture
}

// scenario: S006
// obligation: rule-success.LeaseLapses
#[test]
fn a_zero_lease_ttl_lapses_at_the_instant_of_grant() {
    let mut fixture = Fixture::with_config(short_lease(0));
    fixture.publish("a", "a1", 1, "a1").unwrap();
    let batch = fixture.pull("c1", 10);
    assert_eq!(batch.expires_at, T0);
    let report = fixture.tick();
    assert_eq!(report.lapsed.len(), 1);
    assert_eq!(report.lapsed[0].id, batch.lease);
    assert_eq!(
        report.lapsed[0].status,
        LeaseStatus::Expired { ended_at: T0 }
    );
    assert_eq!(fixture.lease_view("c1"), None);
}

// scenario: S059
// obligation: rule-success.LeaseLapses
// obligation: rule-failure.LeaseExpiryKeepsPocketAtFront.2
// obligation: rule-failure.LeaseExpiryParksPocket.2
// obligation: rule-failure.LeaseExpiryIdlesEmptyPocket.2
// obligation: transition-edge.Lease.active.expired
// obligation: when-set.LeaseExpiryKeepsPocketAtFront.Lease.ended_at
#[test]
fn a_lease_lapses_exactly_at_expires_at() {
    let mut fixture = two_pockets();
    let batch = fixture.pull("c1", 10);
    assert_eq!(batch.expires_at, at(10));
    fixture.at(9);
    let mut expected = fixture.snapshot();
    expected.latest = at(9);
    assert_eq!(fixture.tick().lapsed.len(), 0);
    assert_eq!(
        fixture.snapshot(),
        expected,
        "a tick before expiry changed only the latest time"
    );
    fixture.at(10);
    let report = fixture.tick();
    assert_eq!(report.lapsed.len(), 1);
    let lapsed = &report.lapsed[0];
    assert_eq!(lapsed.id, batch.lease);
    assert_eq!(lapsed.status, LeaseStatus::Expired { ended_at: at(10) });
    assert_eq!(lapsed.expires_at, at(10));
    invariants::ended_after_grant(lapsed);
    invariants::ended_not_after_latest(lapsed, fixture.snapshot().latest);
}

// scenario: S065
// obligation: rule-failure.LeaseLapses.1
// obligation: rule-failure.LeaseExpiryParksPocket.1
// obligation: rule-failure.LeaseExpiryKeepsPocketAtFront.1
// obligation: rule-failure.LeaseExpiryIdlesEmptyPocket.1
// obligation: transition-terminal.Lease.status
#[test]
fn a_lapse_fires_once_per_lease() {
    let mut fixture = two_pockets();
    fixture.pull("c1", 10);
    fixture.lapse();
    let mut after = fixture.snapshot();
    for later in [10, 20, 1_000] {
        fixture.at(later);
        assert!(fixture.tick().lapsed.is_empty(), "a lease lapsed twice");
        after.latest = at(later);
    }
    assert_eq!(fixture.snapshot(), after);
    assert_eq!(fixture.pocket("a").consecutive_expiries, 1);
}

// scenario: S058
// obligation: transition-rejected.Lease.status
#[test]
fn a_released_lease_never_lapses_afterwards() {
    let mut fixture = two_pockets();
    let lease = fixture.pull("c1", 10).lease;
    fixture.release("c1", lease).unwrap();
    let mut after = fixture.snapshot();
    for later in [10, 11, 1_000] {
        fixture.at(later);
        assert!(fixture.tick().lapsed.is_empty(), "a released lease lapsed");
        after.latest = at(later);
    }
    assert_eq!(fixture.snapshot(), after);
    assert_eq!(fixture.pocket("a").consecutive_expiries, 0);
}

// scenario: S060
// obligation: rule-success.LeaseExpiryKeepsPocketAtFront
// obligation: rule-failure.LeaseExpiryParksPocket.4
// obligation: rule-failure.LeaseExpiryIdlesEmptyPocket.5
// obligation: rule-success.RequeueUnsettledRecord
// obligation: when-set.PullClaimsFrontPocket.Pocket.position
// obligation: guarantee.ExpiryRecoversWithinTtl
#[test]
fn a_lapse_keeps_the_pocket_at_the_front_and_requeues_its_records() {
    let mut fixture = two_pockets();
    let positions: Vec<_> = ["a1", "a2"]
        .map(|key| fixture.record("a", key).position)
        .to_vec();
    let position = fixture.pocket("a").position;
    assert_eq!(position, Some(Position::new(0)));
    let first = fixture.pull("c1", 10);
    assert_eq!(keys(&first.records), ["a1", "a2"]);
    let leased = fixture.pocket("a");
    assert_eq!(
        (leased.status, leased.position),
        (PocketStatus::Leased, position),
        "a claim leaves the position"
    );
    fixture.lapse();
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Queued, position, 1)
    );
    assert_eq!(fixture.order(), ["a", "b"]);
    for (key, position) in ["a1", "a2"].into_iter().zip(positions) {
        let record = fixture.record("a", key);
        assert_eq!(
            (record.status, record.position),
            (RecordStatus::Queued, position)
        );
    }
    let second = fixture.pull("c2", 10);
    assert_eq!(
        second.pocket_key.as_str(),
        "a",
        "the lapsed pocket kept the front"
    );
    assert_ne!(second.lease, first.lease);
    assert_eq!(keys(&second.records), ["a1", "a2"]);
}

// obligation: rule-success.LeaseExpiryKeepsPocketAtFront
#[test]
fn two_lapsed_pockets_are_claimed_in_their_old_order_whichever_lapses_first() {
    for (first, lapses) in [("a", [10, 11]), ("b", [11, 12])] {
        let mut fixture = two_pockets();
        fixture.publish("c", "c1", 1, "c1").unwrap();
        let lease = fixture.pull("c1", 10).lease;
        fixture.at(1);
        assert_eq!(fixture.pull("c2", 10).pocket_key.as_str(), "b");
        if first == "b" {
            // Renewed at 2, `a`'s lease outlives `b`'s by 1 ms.
            fixture.at(2);
            fixture.renew("c1", lease).unwrap();
        }
        let orders = [vec![first, "c"], vec!["a", "b", "c"]];
        for (later, order) in lapses.into_iter().zip(orders) {
            fixture.at(later);
            assert_eq!(fixture.tick().lapsed.len(), 1, "{first} first");
            assert_eq!(fixture.order(), order, "{first} first");
        }
        let claims = ["c1", "c2", "c3"].map(|consumer| fixture.pull(consumer, 10).pocket_key);
        assert_eq!(claims, ["a", "b", "c"].map(PocketKey::new), "{first} first");
    }
}

// scenario: S061
// obligation: rule-success.LeaseExpiryIdlesEmptyPocket
// obligation: rule-failure.LeaseExpiryKeepsPocketAtFront.5
// obligation: when-set.LeaseExpiryIdlesEmptyPocket.Lease.ended_at
#[test]
fn a_lapse_with_no_records_idles_the_pocket() {
    let mut fixture = two_pockets();
    let lease = fixture.pull("c1", 10).lease;
    fixture.ack("c1", lease, "a", "a1").unwrap();
    fixture.ack("c1", lease, "a", "a2").unwrap();
    let report = fixture.lapse();
    assert!(matches!(
        report.lapsed[0].status,
        LeaseStatus::Expired { ended_at } if ended_at == at(10)
    ));
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Idle, None, 1)
    );
    assert_eq!(fixture.order(), ["b"]);
}

// scenario: S062
// obligation: rule-success.LeaseExpiryParksPocket
// obligation: rule-failure.LeaseExpiryKeepsPocketAtFront.4
// obligation: transition-edge.Pocket.leased.parked
// obligation: when-set.LeaseExpiryParksPocket.Lease.ended_at
// obligation: invariant.Pocket.ExpiriesWithinLimit
// obligation: rule-success.ReviveParkedPocket
// obligation: when-set.ReviveParkedPocket.Pocket.position
// obligation: transition-edge.Pocket.parked.queued
#[test]
fn three_consecutive_lapses_park_the_pocket_and_a_publish_revives_it() {
    let mut fixture = two_pockets();
    for count in 1..=2 {
        fixture.claim_and_lapse("a");
        let pocket = fixture.pocket("a");
        assert_eq!(
            (pocket.status, pocket.consecutive_expiries),
            (PocketStatus::Queued, count)
        );
    }
    let report = fixture.claim_and_lapse("a");
    assert!(matches!(
        report.lapsed[0].status,
        LeaseStatus::Expired { .. }
    ));
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Parked, None, 3)
    );
    assert_eq!(fixture.record("a", "a1").status, RecordStatus::Queued);
    assert_eq!(fixture.pull("c2", 10).pocket_key.as_str(), "b");
    let next = fixture.snapshot().next_position;
    assert_eq!(
        fixture.publish("a", "a3", 1, "a3"),
        Ok(PublishOutcome::NewKey)
    );
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Queued, Some(next.next()), 0),
        "revived at the back, after a3's own position, with the count reset"
    );
    fixture.check();
}

// scenario: S024
// obligation: rule-success.ReviveParkedPocket
#[test]
fn a_supersede_revives_a_parked_pocket() {
    let fixture = parked();
    let mut fork = fixture.fork();
    let next = fork.snapshot().next_position;
    assert_eq!(
        fork.publish("a", "a1", 2, "x"),
        Ok(PublishOutcome::Superseded)
    );
    let pocket = fork.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Queued, Some(next), 0),
        "a supersede revives at the back"
    );
    assert_eq!(fork.order(), ["b", "a"]);
    fork.check();
    // A publish into a pocket that does not exist creates it; nothing is revived.
    let mut fork = fixture.fork();
    assert_eq!(fork.publish("z", "z1", 1, "z"), Ok(PublishOutcome::Created));
    assert_eq!(fork.pocket("a").status, PocketStatus::Parked);
}

// scenario: S092
// obligation: rule-success.DropStalePublish
// obligation: rule-entity-creation.DropStalePublish.1
#[test]
fn a_stale_publish_into_a_parked_pocket_leaves_it_parked_with_its_count() {
    let mut fixture = parked();
    let before = fixture.snapshot();
    let now = at(3 * TTL);
    assert_eq!(
        fixture.publish("a", "a1", 0, "x"),
        Ok(PublishOutcome::Stale)
    );
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.position, pocket.consecutive_expiries),
        (PocketStatus::Parked, None, 3),
        "a stale publish touches nothing"
    );
    assert_eq!(fixture.order(), ["b"]);
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.next_position, before.next_position);
    let stale = (
        "a",
        "a1",
        0,
        "x",
        ShedReason::Stale,
        now,
        now + SUPERSEDED_TTL,
    );
    assert_eq!(
        shed_rows(&snapshot),
        [stale],
        "the arrival is recorded as stale"
    );
    fixture.check();
}

// scenario: S025
// obligation: rule-failure.Supersede.5
// obligation: rule-failure.DropStalePublish.5
#[test]
fn an_equal_rank_publish_does_not_revive_a_parked_pocket() {
    let mut fixture = parked();
    let before = fixture.snapshot();
    assert!(matches!(
        fixture.publish("a", "a1", 1, "x"),
        Err(PublishError::EqualRank { .. })
    ));
    assert_eq!(fixture.snapshot(), before);
    assert_eq!(fixture.pocket("a").status, PocketStatus::Parked);
}

// scenario: S026 (only a publish revives a parked pocket; the specification rules
// out an operator action and a cooldown)
// obligation: rule-failure.ReviveParkedPocket.2
#[test]
fn only_a_publish_revives_a_parked_pocket() {
    let mut fixture = parked();
    let lease = fixture.pull("c2", 10).lease;
    assert_eq!(fixture.pocket("b").status, PocketStatus::Leased);
    // A publish into a pocket that is not parked leaves it where it is.
    assert_eq!(
        fixture.publish("b", "b2", 1, "b2"),
        Ok(PublishOutcome::NewKey)
    );
    assert_eq!(fixture.pocket("b").status, PocketStatus::Leased);
    fixture.release("c2", lease).unwrap();
    for later in [1_000, 1_000_000] {
        fixture.at(later);
        fixture.tick();
    }
    let lease = fixture.pull("c3", 10).lease;
    fixture.release("c3", lease).unwrap();
    assert_eq!(fixture.pull("c1", 10).pocket_key.as_str(), "b");
    assert_eq!(
        fixture.try_pull("c2", 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
    let pocket = fixture.pocket("a");
    assert_eq!(
        (pocket.status, pocket.consecutive_expiries),
        (PocketStatus::Parked, 3)
    );
}

// scenario: S034
// obligation: rule-failure.PullClaimsFrontPocket.3
#[test]
fn idle_parked_and_leased_pockets_are_never_claimed() {
    let mut fixture = parked();
    let lease = fixture.pull("c1", 10).lease;
    fixture.ack("c1", lease, "b", "b1").unwrap();
    fixture.release("c1", lease).unwrap();
    assert_eq!(fixture.pocket("b").status, PocketStatus::Idle);
    fixture.publish("c", "c1", 1, "c1").unwrap();
    fixture.publish("d", "d1", 1, "d1").unwrap();
    assert_eq!(fixture.pull("c2", 10).pocket_key.as_str(), "c");
    // Now `a` is parked, `b` idle and `c` leased: only `d` is claimable.
    assert_eq!(fixture.pull("c3", 10).pocket_key.as_str(), "d");
    assert_eq!(
        fixture.try_pull("c4", 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
    fixture.check();
}

// scenario: S048
// obligation: rule-success.DeadLetterNackedVersionQueueDeferred
// obligation: rule-success.LeaseExpiryKeepsPocketAtFront
// obligation: guarantee.MarksStandHoweverLeaseEnds
#[test]
fn a_version_deferred_behind_a_nacked_one_is_queued_at_its_arrival_position_by_the_lapse() {
    let mut fixture = two_pockets();
    let lease = fixture.pull("c1", 10).lease;
    fixture.publish("a", "a1", 2, "newer").unwrap();
    let arrival = Position::new(5);
    fixture.nack("c1", lease, "a", "a1").unwrap();
    let held = fixture.record("a", "a1");
    assert_eq!(
        (held.status, held.position),
        (
            held_as(1, "a1", Mark::Nacked, Some(T0), Some(5)),
            Position::new(1)
        ),
        "still held at its own position, the arrival position beside it"
    );
    assert_eq!(fixture.snapshot().dead_letters.len(), 0);
    fixture.lapse();
    let record = fixture.record("a", "a1");
    assert_eq!(
        (record.status, record.position),
        (RecordStatus::Queued, arrival),
        "queued at the arrival position the publish gave it"
    );
    let letter = ("a", "a1", 1, "a1", "c1", T0, at(TTL) + DEAD_LETTER_TTL);
    assert_eq!(
        letter_rows(&fixture.snapshot()),
        [letter],
        "dead-lettered at the lapse"
    );
    let batch = fixture.pull("c2", 10);
    assert_eq!(batch.pocket_key.as_str(), "a");
    assert_eq!(keys(&batch.records), ["a2", "a1"]);
    assert_eq!(batch.records[1].rank, Rank::new(2));
    assert_eq!(batch.records[1].payload, Payload::from(&b"newer"[..]));
}

/// Pocket `a` with three records, lapsed once.
fn lapsed_once() -> Fixture {
    let mut fixture = two_pockets();
    fixture.publish("a", "a3", 1, "a3").unwrap();
    fixture.claim_and_lapse("a");
    fixture
}

// scenario: S064
// obligation: rule-success.NackMarksRecord
// obligation: invariant.Pocket.ExpiriesWithinLimit
// obligation: invariant.MarkedPocketHasNoExpiries
#[test]
fn a_nack_resets_the_expiry_count_and_a_pull_or_a_renew_does_not() {
    let mut fixture = lapsed_once();
    let count = |fixture: &Fixture| fixture.pocket("a").consecutive_expiries;
    assert_eq!(count(&fixture), 1);
    let lease = fixture.pull("c1", 10).lease;
    assert_eq!(count(&fixture), 1, "after the pull");
    fixture.renew("c1", lease).unwrap();
    assert_eq!(count(&fixture), 1, "after the renew");
    let again = fixture.pull("c1", 10).lease;
    assert_eq!(again, lease, "a pull within the lease");
    assert_eq!(count(&fixture), 1, "after that pull");
    fixture.nack("c1", lease, "a", "a1").unwrap();
    assert_eq!(count(&fixture), 0, "after the nack");
    fixture.lapse();
    assert_eq!(count(&fixture), 1, "the lapse counts from the reset");
}

// scenario: S077
// obligation: rule-success.AckMarksRecord
// obligation: invariant.Pocket.ExpiriesWithinLimit
#[test]
fn an_ack_resets_the_consecutive_expiry_count() {
    let mut fixture = lapsed_once();
    let lease = fixture.pull("c1", 10).lease;
    let count = |fixture: &Fixture| {
        let pocket = fixture.pocket("a");
        (pocket.status, pocket.consecutive_expiries)
    };
    assert_eq!(count(&fixture), (PocketStatus::Leased, 1));
    let not_held = LeaseActionError::RecordNotHeld {
        pocket_key: PocketKey::new("a"),
        record_key: RecordKey::new("b1"),
    };
    fixture.refused(&not_held, |f| f.ack("c1", lease, "a", "b1"));
    assert_eq!(count(&fixture), (PocketStatus::Leased, 1), "a refused ack");
    let first_expiry = fixture.ack("c1", lease, "a", "a1");
    assert_eq!(first_expiry, Ok(at(20)));
    assert_eq!(
        first_expiry,
        Ok(fixture.lease_view("c1").unwrap().expires_at)
    );
    assert_eq!(count(&fixture), (PocketStatus::Leased, 0), "an ack");
    fixture.lapse();
    assert_eq!(count(&fixture), (PocketStatus::Queued, 1));
    assert_eq!(fixture.order(), ["a", "b"], "kept at the front");
    // An ack of a record with a newer version deferred behind it resets the
    // count too.
    let lease = fixture.pull("c1", 10).lease;
    assert_eq!(
        fixture.publish("a", "a2", 2, "newer"),
        Ok(PublishOutcome::Superseded)
    );
    let second_expiry = fixture.ack("c1", lease, "a", "a2");
    assert_eq!(second_expiry, Ok(at(30)));
    assert_eq!(
        second_expiry,
        Ok(fixture.lease_view("c1").unwrap().expires_at)
    );
    assert_eq!(
        count(&fixture),
        (PocketStatus::Leased, 0),
        "an ack with a version deferred"
    );
    // From there it parks on the third lapse, not the second.
    fixture.lapse();
    assert_eq!(count(&fixture), (PocketStatus::Queued, 1));
    fixture.claim_and_lapse("a");
    assert_eq!(count(&fixture), (PocketStatus::Queued, 2));
    fixture.claim_and_lapse("a");
    assert_eq!(count(&fixture), (PocketStatus::Parked, 3));
    fixture.check();
}

// scenario: S056
// obligation: rule-success.ReleaseRequeuesPocket
#[test]
fn a_release_resets_the_consecutive_expiry_count() {
    let mut fixture = lapsed_once();
    fixture.claim_and_lapse("a");
    assert_eq!(fixture.pocket("a").consecutive_expiries, 2);
    let lease = fixture.pull("c1", 10).lease;
    let (fate, _) = fixture.release("c1", lease).unwrap();
    assert_eq!(fate, PocketFate::Queued);
    assert_eq!(fixture.pocket("a").consecutive_expiries, 0);
    // `a` went to the back on release: `b` is claimed first, and released.
    let lease = fixture.pull("c1", 10).lease;
    fixture.release("c1", lease).unwrap();
    for count in 1..=2 {
        fixture.claim_and_lapse("a");
        let pocket = fixture.pocket("a");
        assert_eq!(
            (pocket.status, pocket.consecutive_expiries),
            (PocketStatus::Queued, count)
        );
    }
    fixture.claim_and_lapse("a");
    assert_eq!(fixture.pocket("a").status, PocketStatus::Parked);
}

// scenario: S063
// obligation: rule-failure.LeaseExpiryIdlesEmptyPocket.4
// obligation: rule-success.NackMarksRecord
#[test]
fn at_the_threshold_an_empty_pocket_parks_rather_than_idling() {
    let fate = |fixture: &Fixture| {
        let pocket = fixture.pocket("a");
        let count = pocket.consecutive_expiries;
        (pocket.status, count, pocket.records.len())
    };
    // At a limit of 1 every lapse is at the threshold, so even a pocket whose
    // one record was acked parks.
    let mut config = short_lease(TTL);
    config.max_consecutive_expiries = 1;
    let mut once = Fixture::with_config(config);
    once.publish("a", "a1", 1, "a1").unwrap();
    let lease = once.pull("c1", 10).lease;
    assert_eq!(once.ack("c1", lease, "a", "a1"), Ok(at(TTL)));
    once.lapse();
    assert_eq!(fate(&once), (PocketStatus::Parked, 1, 0), "limit 1, acked");
    // At the default 3: two lapses, then a third lease whose records are all
    // nacked or all acked. Either resets the count, so the lapse idles the pocket.
    let mut fixture = two_pockets();
    for _ in 0..2 {
        fixture.claim_and_lapse("a");
    }
    let lease = fixture.pull("c1", 10).lease;
    let mut acked = fixture.fork();
    for key in ["a1", "a2"] {
        fixture.nack("c1", lease, "a", key).unwrap();
        acked.ack("c1", lease, "a", key).unwrap();
    }
    fixture.lapse();
    assert_eq!(fate(&fixture), (PocketStatus::Idle, 1, 0), "nacked");
    assert_eq!(fixture.snapshot().dead_letters.len(), 2, "nacked");
    acked.lapse();
    assert_eq!(fate(&acked), (PocketStatus::Idle, 1, 0), "acked");
}

/// The branch-A fork: `k` published and pulled at `T0` under a 10 ms lease by
/// `c1`, the queue forked, and the clock set to 11, past `expires_at` but before
/// any tick. The first queue is ticked before the action, the second after it.
fn late() -> (Fixture, Fixture, LeaseId) {
    let mut fixture = fixture();
    fixture.publish("a", "k", 1, "k").unwrap();
    fixture.publish("b", "b1", 1, "b1").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    let fork = fixture.fork();
    fixture.at(11);
    (fixture, fork, lease)
}

/// Ticks `first`, which lapses `lease` and keeps `a` at the front with `k`
/// requeued, then checks that `action` naming the old lease is refused.
fn tick_then_refused<T: std::fmt::Debug>(
    first: &mut Fixture,
    lease: LeaseId,
    action: impl FnOnce(&mut Fixture) -> Result<T, LeaseActionError>,
) {
    let report = first.tick();
    assert_eq!(report.lapsed[0].id, lease);
    assert_eq!(first.pocket("a").status, PocketStatus::Queued);
    assert_eq!(first.order(), ["a", "b"]);
    assert_eq!(first.record("a", "k").status, RecordStatus::Queued);
    first.refused(&LeaseActionError::LeaseNotActive(lease), action);
}

/// Checks that `second`'s lease is active, expiring at 21, with `a` leased, and
/// that a tick now lapses nothing.
fn extended_and_survives(second: &mut Fixture, lease: LeaseId) {
    let view = second.lease_view("c1").unwrap();
    assert_eq!(view.expires_at, at(21));
    assert_eq!(second.snapshot().leases[0].id, lease);
    assert_eq!(second.pocket("a").status, PocketStatus::Leased);
    assert_eq!(second.tick().lapsed.len(), 0);
    assert_eq!(second.pocket("a").status, PocketStatus::Leased);
}

// scenario: S066
// (the renew half; a_release_after_expires_at_but_before_the_lapse_succeeds is the release half)
// obligation: guarantee.ExpiryRecoversWithinTtl
#[test]
fn a_renew_after_expires_at_but_before_the_lapse_succeeds() {
    let (mut first, mut second, lease) = late();
    tick_then_refused(&mut first, lease, |f| f.renew("c1", lease));
    assert_eq!(second.renew("c1", lease), Ok(at(21)));
    extended_and_survives(&mut second, lease);
}

// S066's release half; the tag is on a_renew_after_expires_at_but_before_the_lapse_succeeds
#[test]
fn a_release_after_expires_at_but_before_the_lapse_succeeds() {
    let (mut first, mut second, lease) = late();
    tick_then_refused(&mut first, lease, |f| f.release("c1", lease));
    let next = second.snapshot().next_position;
    let (fate, ended_id) = second.release("c1", lease).unwrap();
    assert_eq!((fate, ended_id), (PocketFate::Queued, lease));
    assert_eq!(second.snapshot().leases.len(), 0);
    assert_eq!(second.tick().lapsed.len(), 0);
    assert_eq!(second.pocket("a").position, Some(next), "a fresh position");
    assert_eq!(second.order(), ["b", "a"]);
}

// scenario: S067
// (the ack half; a_pull_after_expires_at_but_before_the_lapse_extends_the_lease is the pull half)
// obligation: rule-success.AckMarksRecord
#[test]
fn an_ack_after_expires_at_but_before_the_lapse_succeeds() {
    let (mut first, mut second, lease) = late();
    tick_then_refused(&mut first, lease, |f| f.ack("c1", lease, "a", "k"));
    assert_eq!(second.ack("c1", lease, "a", "k"), Ok(at(21)));
    extended_and_survives(&mut second, lease);
}

// S067's pull half; the tag is on an_ack_after_expires_at_but_before_the_lapse_succeeds
// obligation: rule-success.PullWithinLease
#[test]
fn a_pull_after_expires_at_but_before_the_lapse_extends_the_lease() {
    let (mut first, mut second, lease) = late();
    first.tick();
    let again = first.pull("c1", 10);
    assert_eq!(again.pocket_key.as_str(), "a");
    assert_ne!(again.lease, lease, "a new lease");
    assert_eq!(
        keys(&again.records),
        ["k"],
        "the record is handed out again"
    );
    first.check();
    let within = second.pull("c1", 10);
    assert_eq!(within.lease, lease);
    assert!(within.records.is_empty(), "the record is still held");
    assert_eq!(within.expires_at, at(21));
    extended_and_survives(&mut second, lease);
}

// scenario: S069
// obligation: rule-failure.Renew.2
// obligation: guarantee.LeaseActionRefusals
#[test]
fn after_a_lapse_the_old_lease_is_fenced_even_when_the_key_has_a_newer_rank() {
    let mut fixture = two_pockets();
    let old = fixture.pull("c1", 10).lease;
    fixture.lapse();
    fixture.publish("a", "a1", 2, "newer").unwrap();
    let new = fixture.pull("c2", 10);
    assert_eq!(new.pocket_key.as_str(), "a");
    assert_ne!(new.lease, old);
    let fenced = LeaseActionError::LeaseNotActive(old);
    fixture.refused(&fenced, |f| f.ack("c1", old, "a", "a1"));
    fixture.refused(&fenced, |f| f.renew("c1", old));
    fixture.refused(&fenced, |f| f.release("c1", old));
}

#[test]
fn a_backward_clock_step_never_lapses_a_lease_early_nor_stamps_backward() {
    let mut fixture = fixture();
    fixture.publish("a", "a1", 1, "a1").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    fixture.at(100);
    let lease = fixture.pull("c1", 1).lease;
    fixture.at(0);
    assert_eq!(fixture.tick().lapsed.len(), 0);
    assert_eq!(fixture.renew("c1", lease), Ok(at(100 + TTL)));
    // `a2` is still queued, so its supersede sheds its loser now.
    fixture.publish("a", "a2", 2, "newer").unwrap();
    assert_eq!(fixture.snapshot().superseded[0].shed_at, at(100));
    fixture.at(109);
    assert_eq!(fixture.tick().lapsed.len(), 0);
    fixture.at(110);
    assert_eq!(fixture.tick().lapsed.len(), 1);
}

// A tick costs what is due: three due leases among many active, and a shed
// backlog none of which is due.
#[test]
fn a_tick_examines_only_what_is_due() {
    const POCKETS: usize = 200;
    const SHED: usize = 500;
    let clock = FakeClock::new(T0);
    let config = short_lease(TTL);
    let mut queue: Queue<Counting, _, _> =
        Queue::new(config, clock.clone(), CountingLeaseIds::default()).unwrap();
    let publish = |queue: &mut Queue<Counting, _, _>, pocket: usize, rank| {
        let publication = Publication::new(
            PocketKey::new(format!("p{pocket:03}")),
            RecordKey::new(format!("r{pocket:03}")),
            Rank::new(rank),
            Payload::default(),
        );
        queue.publish(publication).unwrap();
    };
    for pocket in 0..POCKETS {
        publish(&mut queue, pocket, 1);
    }
    for rank in 2..SHED + 2 {
        publish(&mut queue, POCKETS - 1, rank.try_into().unwrap());
    }
    for consumer in 0..POCKETS {
        if consumer == 3 {
            clock.set(at(5));
        }
        let id = ConsumerId::new(format!("c{consumer}"));
        queue.pull(&id, 10).unwrap();
    }
    clock.set(at(TTL));
    let ((report, cost), calls) = recording(|| queue.tick_with_cost());
    assert_eq!(report.lapsed.len(), 3);
    assert_eq!(
        (report.decayed_superseded, report.decayed_dead_letters),
        (0, 0)
    );
    assert_eq!(
        cost.leases_examined, 4,
        "the three due and the one that stopped the walk"
    );
    assert_eq!(
        cost.shed_examined, 1,
        "the superseded backlog's one stopper; the dead letters are empty"
    );
    let due = ["r000", "r001", "r002"];
    let ended = calls
        .iter()
        .filter(|(step, _)| *step == "end_lease")
        .count();
    assert_eq!(ended, 3);
    for (step, keys) in &calls {
        assert!(
            keys.len() == 1 && due.contains(&keys[0].as_str()),
            "{step} ran on a pocket that was not due: {keys:?}"
        );
    }
}

// scenario: S075
// obligation: invariant.UniquePocketPosition
// obligation: invariant.UniqueRecordPosition
// obligation: invariant.PocketPositionsBelowNext
// obligation: invariant.RecordPositionsBelowNext
#[test]
fn pockets_and_records_form_one_strict_deterministic_order() {
    let mut fixture = two_pockets();
    let step = |fixture: &mut Fixture| invariants::one_strict_order(&fixture.snapshot());
    let lease = fixture.pull("c1", 1).lease;
    step(&mut fixture);
    fixture.ack("c1", lease, "a", "a1").unwrap();
    assert!(
        matches!(
            fixture.publish("a", "a1", 1, "again"),
            Err(PublishError::EqualRank { .. })
        ),
        "the acked a1 is still held at rank 1"
    );
    fixture.publish("a", "a1", 2, "again").unwrap();
    let batch = fixture.pull("c1", 10);
    step(&mut fixture);
    fixture.publish("a", "a2", 2, "newer").unwrap();
    assert_eq!(keys(&batch.records), ["a2"], "a1 waits for the lease's end");
    fixture.nack("c1", lease, "a", "a2").unwrap();
    step(&mut fixture);
    fixture.release("c1", lease).unwrap();
    step(&mut fixture);
    // `b` is now the front; it lapses, then `a` lapses three times and parks.
    fixture.claim_and_lapse("b");
    step(&mut fixture);
    for _ in 0..3 {
        let front = fixture.order()[0].clone();
        fixture.claim_and_lapse(&front);
        step(&mut fixture);
    }
    fixture.publish("a", "a9", 1, "revive").unwrap();
    fixture.publish("b", "b1", 2, "revive").unwrap();
    step(&mut fixture);
    let mut sorted = fixture.snapshot().pocket_order;
    sorted.sort();
    assert_eq!(fixture.snapshot().pocket_order, sorted);
    fixture.check();
}

fn assert_held_mark(
    fixture: &Fixture,
    key: &str,
    expected_mark: Mark,
    expected_nacked_at: Option<Timestamp>,
) {
    match fixture.record("pk", key).status {
        RecordStatus::Held {
            mark, nacked_at, ..
        } => assert_eq!((mark, nacked_at), (expected_mark, expected_nacked_at)),
        other => panic!("expected held record {key}, got {other:?}"),
    }
}

fn check_backward_clock_marks(fixture: &mut Fixture, lease: LeaseId) {
    let exp = at(50) + Duration::from_millis(TTL);
    for (is_ack, key) in [(true, "k"), (true, "k"), (false, "q"), (false, "q")] {
        let (res, mark, nacked_at) = if is_ack {
            (fixture.ack("c1", lease, "pk", key), Mark::Acked, None)
        } else {
            (
                fixture.nack("c1", lease, "pk", key),
                Mark::Nacked,
                Some(at(50)),
            )
        };
        let view_exp = fixture.lease_view("c1").unwrap().expires_at;
        assert_eq!(
            (res, view_exp, fixture.snapshot().latest),
            (Ok(exp), exp, at(50))
        );
        assert_held_mark(fixture, key, mark, nacked_at);
    }
}

fn check_backward_clock_settle_and_lease(fixture: &mut Fixture) {
    let batch = fixture.pull("c1", 1);
    let ttl = Duration::from_millis(TTL);
    assert_eq!(
        batch.lease,
        next_uuid_v7(at(50), LeaseId::from_u128(0), 0).unwrap()
    );
    assert_eq!(
        (
            fixture.snapshot().leases[0].granted_at,
            batch.expires_at,
            fixture.snapshot().latest
        ),
        (at(50), at(50) + ttl, at(50))
    );
    let within = fixture.pull("c1", 1);
    assert_eq!(within.expires_at, at(50) + ttl);
    check_backward_clock_marks(fixture, batch.lease);
    assert_eq!(fixture.renew("c1", batch.lease), Ok(at(50) + ttl));
    let (fate, released_id) = fixture.release("c1", batch.lease).unwrap();
    assert_eq!((fate, released_id), (PocketFate::Idle, batch.lease));
    assert_eq!(fixture.snapshot().latest, at(50));
}

fn check_backward_clock_lapse(fixture: &mut Fixture) {
    fixture.publish("pk", "r", 1, "r").unwrap();
    let lapse_lease = fixture.pull("c2", 1).lease;
    fixture.publish("aux", "x", 1, "x").unwrap();
    let aux_lease = fixture.pull("c3", 1).lease;
    fixture.at(70);
    fixture.renew("c3", aux_lease).unwrap();
    assert_eq!(fixture.snapshot().latest, at(70));
    fixture.at(20);
    let report = fixture.tick();
    assert_eq!(report.lapsed.len(), 1);
    assert_eq!(report.lapsed[0].id, lapse_lease);
    assert_eq!(
        report.lapsed[0].status,
        LeaseStatus::Expired { ended_at: at(70) }
    );
    assert_eq!(fixture.snapshot().latest, at(70));
}

// scenario: S101
// obligation: rule-success.TickMovesTimeOn
// obligation: surface-provides.Timekeeping
// obligation: guarantee.TimeNeverDecreases
#[test]
fn a_tick_with_nothing_due_moves_latest_and_every_clock_rule_holds_a_backward_clock() {
    let mut fixture = fixture();
    assert_eq!(fixture.snapshot().latest, Timestamp::default());

    fixture.at(50);
    assert!(fixture.tick().is_empty());
    assert_eq!(fixture.snapshot().latest, at(50));

    fixture.at(20);
    assert!(fixture.tick().is_empty());
    assert_eq!(fixture.snapshot().latest, at(50));

    fixture.publish("pk", "k", 2, "k2").unwrap();
    assert_eq!(fixture.snapshot().latest, at(50));
    fixture.publish("pk", "k", 1, "k-stale").unwrap();
    fixture.publish("pk", "k", 3, "k3").unwrap();
    fixture.publish("pk", "q", 1, "q1").unwrap();
    assert_eq!(fixture.snapshot().latest, at(50));

    check_backward_clock_settle_and_lease(&mut fixture);
    let snapshot = fixture.snapshot();
    assert_eq!(shed_rows(&snapshot)[0].5, at(50));
    assert_eq!(shed_rows(&snapshot)[1].5, at(50));
    assert_eq!(letter_rows(&snapshot)[0].5, at(50));
    assert_eq!(letter_rows(&snapshot)[0].6, at(50) + DEAD_LETTER_TTL);

    check_backward_clock_lapse(&mut fixture);
    invariants::all(&fixture.snapshot());
}

fn check_drain_at_held_time() {
    let mut cfg = config();
    cfg.lease_ttl = Duration::from_millis(10);
    cfg.superseded_ttl = Duration::from_millis(20);
    cfg.dead_letter_ttl = Duration::from_millis(30);
    let mut fixture = Fixture::with_config(cfg);

    fixture.publish("dl", "d", 1, "d").unwrap();
    fixture.at(60);
    let dl_lease = fixture.pull("c_dl", 10).lease;
    fixture.nack("c_dl", dl_lease, "dl", "d").unwrap();
    fixture.at(65);
    fixture.release("c_dl", dl_lease).unwrap();

    fixture.publish("sh", "s", 2, "s2").unwrap();
    fixture.at(75);
    fixture.publish("sh", "s", 1, "s1").unwrap();

    fixture.publish("lp", "l", 1, "l").unwrap();
    fixture.at(85);
    let l1 = fixture.pull("c_lp", 10).lease;

    fixture.publish("other", "o", 1, "o").unwrap();
    let other_lease = fixture.pull("c_other", 10).lease;
    fixture.at(100);
    fixture.renew("c_other", other_lease).unwrap();
    assert_eq!(fixture.snapshot().latest, at(100));

    fixture.at(90);
    let report = fixture.tick();
    assert_eq!(report.lapsed.len(), 1);
    assert_eq!(report.lapsed[0].id, l1);
    assert_eq!(
        report.lapsed[0].status,
        LeaseStatus::Expired { ended_at: at(100) }
    );
    assert_eq!(
        (report.decayed_superseded, report.decayed_dead_letters),
        (1, 1)
    );
    let after = fixture.snapshot();
    assert_eq!((after.superseded.len(), after.dead_letters.len()), (0, 0));
    assert_eq!(after.latest, at(100));
}

fn check_zero_ttl_drain_at_held_time() {
    let mut zero = config();
    zero.lease_ttl = Duration::from_millis(10);
    zero.superseded_ttl = Duration::ZERO;
    zero.dead_letter_ttl = Duration::ZERO;
    let mut zero_fix = Fixture::with_config(zero);
    zero_fix.publish("z", "u", 1, "u1").unwrap();
    zero_fix.publish("z", "n", 1, "n1").unwrap();
    zero_fix.at(90);
    let z_lease = zero_fix.pull("c1", 10).lease;
    zero_fix.publish("z", "u", 2, "u2").unwrap();
    zero_fix.nack("c1", z_lease, "z", "n").unwrap();
    zero_fix.publish("aux", "x", 1, "x").unwrap();
    let aux = zero_fix.pull("c2", 10).lease;
    zero_fix.at(100);
    zero_fix.renew("c2", aux).unwrap();
    zero_fix.at(90);
    let z_report = zero_fix.tick();
    assert_eq!(z_report.lapsed.len(), 1);
    assert_eq!(z_report.lapsed[0].id, z_lease);
    assert_eq!(
        (z_report.decayed_superseded, z_report.decayed_dead_letters),
        (1, 1)
    );
    let after = zero_fix.snapshot();
    assert_eq!((after.superseded.len(), after.dead_letters.len()), (0, 0));
}

// scenario: S102
// obligation: guarantee.TickDrains
#[test]
fn a_tick_judges_due_lapses_and_decays_at_latest_not_a_backward_clock_reading() {
    check_drain_at_held_time();
    check_zero_ttl_drain_at_held_time();
}

fn setup_tie_break_queue() -> (
    Queue<MemoryRecords, FakeClock, CountingLeaseIds>,
    FakeClock,
    LeaseId,
    LeaseId,
) {
    let mut cfg = config();
    cfg.lease_ttl = Duration::from_millis(10);
    cfg.superseded_ttl = Duration::from_millis(10);
    cfg.dead_letter_ttl = Duration::from_millis(10);
    let clock = FakeClock::new(T0);
    let mut queue = Queue::new(cfg, clock.clone(), CountingLeaseIds::default()).unwrap();

    for (pk, key) in [
        ("first", "u"),
        ("first", "n"),
        ("second", "u"),
        ("second", "n"),
    ] {
        queue
            .publish(Publication::new(
                PocketKey::new(pk),
                RecordKey::new(key),
                Rank::new(1),
                Payload::from(pk.as_bytes()),
            ))
            .unwrap();
    }

    let PullOutcome::Batch { lease: first, .. } = queue.pull(&consumer("c1"), 10).unwrap() else {
        panic!("c1 claims first");
    };
    let PullOutcome::Batch { lease: second, .. } = queue.pull(&consumer("c2"), 10).unwrap() else {
        panic!("c2 claims second");
    };
    assert!(first.is_uuid_v7() && second.is_uuid_v7() && second > first);

    for pk in ["first", "second"] {
        queue
            .publish(Publication::new(
                PocketKey::new(pk),
                RecordKey::new("u"),
                Rank::new(2),
                Payload::from(b"next".as_slice()),
            ))
            .unwrap();
    }
    clock.set(at(5));
    // Extend in the reverse of grant order so renewal order ([second, first])
    // differs from grant order ([first, second]) while both share the same expiry.
    let (p2, p1, rk) = (
        PocketKey::new("second"),
        PocketKey::new("first"),
        RecordKey::new("n"),
    );
    queue.nack(&consumer("c2"), second, &p2, &rk).unwrap();
    queue.nack(&consumer("c1"), first, &p1, &rk).unwrap();
    (queue, clock, first, second)
}

// scenario: S103
// obligation: guarantee.TickAppliesInOrder
// obligation: guarantee.TickReportsLeasesAndCounts
#[test]
fn equal_expiry_lapses_run_in_grant_order_and_report_leases_and_counts() {
    let (mut queue, clock, first, second) = setup_tie_break_queue();

    clock.set(at(15));
    let report = queue.tick();
    let lapsed_ids: Vec<LeaseId> = report.lapsed.iter().map(|l| l.id).collect();
    assert_eq!(
        lapsed_ids,
        vec![first, second],
        "equal-expiry lapses run in grant order, not renewal order"
    );
    assert_eq!(
        (report.decayed_superseded, report.decayed_dead_letters),
        (0, 0)
    );

    let snapshot = queue.snapshot();
    assert_eq!(
        shed_rows(&snapshot),
        [
            (
                "first",
                "u",
                1,
                "first",
                ShedReason::Superseded,
                at(15),
                at(25)
            ),
            (
                "second",
                "u",
                1,
                "second",
                ShedReason::Superseded,
                at(15),
                at(25)
            )
        ],
        "shed entries stand in lapse order"
    );
    assert_eq!(
        letter_rows(&snapshot),
        [
            ("first", "n", 1, "first", "c1", at(5), at(25)),
            ("second", "n", 1, "second", "c2", at(5), at(25))
        ],
        "dead letters stand in lapse order"
    );

    clock.set(at(25));
    let decay_report = queue.tick();
    assert_eq!(
        (
            decay_report.lapsed.len(),
            decay_report.decayed_superseded,
            decay_report.decayed_dead_letters
        ),
        (0, 2, 2)
    );
    let after = queue.snapshot();
    assert_eq!((after.superseded.len(), after.dead_letters.len()), (0, 0));
    invariants::all(&after);
}
