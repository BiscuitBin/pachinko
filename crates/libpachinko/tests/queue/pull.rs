//! Pull: `PullClaimsFrontPocket`, `PullWithinLease`, `HoldRecord`,
//! `PullFindsNoPocket` and `PullClaimsNothing`, the lease view, and the lease invariants.

use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};

use libpachinko::clock::{Clock, FakeClock};
use libpachinko::lease_ids::{CountingLeaseIds, LeaseIds, next_uuid_v7};
use libpachinko::records::{MemoryRecords, RecordStatus};
use libpachinko::testing::PocketStatus;
use libpachinko::{
    LeaseId, LeaseIdError, LeaseStatus, Mark, Payload, PocketKey, Publication, PullError,
    PullOutcome, Queue, Rank, RecordKey, Timestamp, Version,
};

use crate::fixture::{Fixture, LEASE_TTL, T0, config, consumer, invariants, keys, marked_keys};

/// A fixture with `count` records `r0`, `r1`, ... published into pocket `pk`.
fn pocket_of(count: usize) -> Fixture {
    let mut fixture = Fixture::new();
    for index in 0..count {
        let key = format!("r{index}");
        fixture.publish("pk", &key, 1, &key).unwrap();
    }
    fixture
}

fn assert_v7_stamped(id: LeaseId, at: Timestamp) {
    let bits = id.as_u128();
    assert!(id.is_uuid_v7(), "version 7 UUID: {id}");
    assert_eq!((bits >> 76) & 0xf, 7, "version 7 UUID: {id}");
    assert_eq!((bits >> 62) & 0x3, 2, "variant 0b10: {id}");
    assert_eq!(
        u64::try_from(bits >> 80).unwrap(),
        at.as_millis(),
        "timestamp equals claim now"
    );
}

// scenario: S027
// obligation: rule-success.PullClaimsFrontPocket
// obligation: rule-entity-creation.PullClaimsFrontPocket.1
// obligation: rule-success.HoldRecord
// obligation: entity-fields.Lease
// obligation: transition-edge.Pocket.queued.leased
// obligation: transition-edge.Record.queued.held
// obligation: when-set.HoldRecord.Record.held_rank
// obligation: when-set.HoldRecord.Record.held_payload
// obligation: when-set.HoldRecord.Record.mark
// obligation: when-set.HoldRecord.Record.nacked_at
// obligation: when-set.HoldRecord.Record.deferred_position
// obligation: when-presence.Record.held_rank
// obligation: when-presence.Record.held_payload
// obligation: projection.Pocket.held_records
// obligation: entity-relationship.Pocket.leases
// obligation: projection.Pocket.active_leases
#[test]
fn a_pull_claims_the_front_pocket_leases_it_and_holds_the_batch() {
    let mut fixture = pocket_of(2);
    fixture.advance(5);
    let batch = fixture.pull("c1", 10);
    let now = T0.saturating_add_millis(5);
    assert_v7_stamped(batch.lease, now);
    assert_eq!(batch.pocket_key.as_str(), "pk");
    assert_eq!(batch.expires_at, now + LEASE_TTL);
    assert_eq!(keys(&batch.records), ["r0", "r1"]);
    assert_eq!(
        batch.records[0].version.payload,
        Payload::from(b"r0".as_slice())
    );
    assert_eq!(fixture.pocket("pk").status, PocketStatus::Leased);
    assert_eq!(fixture.order().len(), 0);
    let record = fixture.record("pk", "r0");
    assert_eq!(
        record.status,
        RecordStatus::Held {
            version: Version::new(Rank::new(1), Payload::from(b"r0".as_slice()), None),
            mark: Mark::Unsettled,
            nacked_at: None,
            deferred_position: None,
        }
    );
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.last_lease_id, batch.lease);
    assert_eq!(fixture.lease_view("c1").unwrap().lease_id, batch.lease);
    let [lease] = snapshot.leases.as_slice() else {
        panic!("one lease")
    };
    assert_eq!(
        (
            lease.id,
            lease.consumer_id.as_str(),
            lease.pocket_key.as_str()
        ),
        (batch.lease, "c1", "pk")
    );
    assert_eq!(
        (lease.status, lease.granted_at, lease.expires_at),
        (LeaseStatus::Active, now, now + LEASE_TTL)
    );
}

// scenario: S028
// obligation: guarantee.OldestFirst
#[test]
fn a_positive_limit_returns_at_most_that_many_oldest_first_and_later_pulls_continue() {
    let mut fixture = pocket_of(5);
    assert_eq!(keys(&fixture.pull("c1", 2).records), ["r0", "r1"]);
    assert_eq!(keys(&fixture.pull("c1", 2).records), ["r2", "r3"]);
    assert_eq!(keys(&fixture.pull("c1", 2).records), ["r4"]);
}

// scenario: S029
// obligation: guarantee.OldestFirst
#[test]
fn a_limit_above_max_pull_batch_is_capped() {
    let mut config = config();
    config.max_pull_batch = 3;
    let mut fixture = Fixture::with_config(config);
    for index in 0..5 {
        let key = format!("r{index}");
        fixture.publish("pk", &key, 1, &key).unwrap();
    }
    assert_eq!(keys(&fixture.pull("c1", 1_000).records), ["r0", "r1", "r2"]);
}

// scenario: S030
#[test]
fn a_limit_above_the_queued_count_returns_every_queued_record() {
    let mut fixture = pocket_of(3);
    assert_eq!(keys(&fixture.pull("c1", 50).records), ["r0", "r1", "r2"]);
    assert_eq!(fixture.pull("c1", 50).records.len(), 0);
}

// scenario: S031
// obligation: rule-success.PullClaimsNothing
// obligation: rule-failure.PullClaimsFrontPocket.2
// obligation: guarantee.OldestFirst
#[test]
fn a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued() {
    let clock = CountingClock::fixed(T0);
    let source = OneId::default();
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), source.clone()).unwrap();
    publish_into(&mut queue, "pk", "r0");
    publish_into(&mut queue, "pk", "r1");
    let _ = queue.tick();
    clock.set(T0.saturating_add_millis(50));
    let before = queue.snapshot();
    assert_eq!(before.latest, T0);
    assert!(before.latest < clock.now());
    let reads_before = clock.reads();
    assert_eq!(
        queue.pull(&consumer("c1"), 0),
        Ok(PullOutcome::NothingClaimed)
    );
    assert_eq!(queue.snapshot(), before);
    assert_eq!(source.draws(), 0);
    assert_eq!(clock.reads(), reads_before);
    assert_eq!(queue.lease_view(&consumer("c1")), None);
    let Ok(PullOutcome::Batch {
        pocket_key,
        records,
        ..
    }) = queue.pull(&consumer("c2"), 2)
    else {
        panic!("c2 claims the pocket c1 left queued");
    };
    assert_eq!(
        (pocket_key.as_str(), keys(&records)),
        ("pk", vec!["r0", "r1"])
    );
    assert_eq!(source.draws(), 1);
}

// scenario: S032
// obligation: rule-success.PullClaimsNothing
// obligation: rule-failure.PullClaimsFrontPocket.2
// obligation: guarantee.OldestFirst
#[test]
fn a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed() {
    let clock = CountingClock::fixed(T0);
    let source = OneId::default();
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), source.clone()).unwrap();
    publish_into(&mut queue, "pk", "r0");
    publish_into(&mut queue, "pk", "r1");
    let _ = queue.tick();
    clock.set(T0.saturating_add_millis(50));
    for limit in [-1, i64::MIN] {
        let before = queue.snapshot();
        assert_eq!(before.latest, T0, "limit {limit}");
        assert!(before.latest < clock.now(), "limit {limit}");
        let reads_before = clock.reads();
        assert_eq!(
            queue.pull(&consumer("c1"), limit),
            Ok(PullOutcome::NothingClaimed),
            "limit {limit}"
        );
        assert_eq!(queue.snapshot(), before, "limit {limit}");
        assert_eq!(source.draws(), 0, "limit {limit}");
        assert_eq!(clock.reads(), reads_before, "limit {limit}");
        assert_eq!(queue.lease_view(&consumer("c1")), None, "limit {limit}");
    }
    let Ok(PullOutcome::Batch {
        pocket_key,
        records,
        ..
    }) = queue.pull(&consumer("c2"), 10)
    else {
        panic!("c2 claims the pocket after negative-limit pulls");
    };
    assert_eq!(
        (pocket_key.as_str(), keys(&records)),
        ("pk", vec!["r0", "r1"])
    );
}

// scenario: S110
// obligation: rule-success.PullClaimsNothing
// obligation: rule-failure.PullFindsNoPocket.2
// obligation: guarantee.OldestFirst
#[test]
fn a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued() {
    let clock = CountingClock::fixed(T0);
    let source = OneId::default();
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), source.clone()).unwrap();
    let _ = queue.tick();
    clock.set(T0.saturating_add_millis(50));
    for limit in [0, -1, i64::MIN] {
        let before = queue.snapshot();
        assert_eq!(before.latest, T0, "empty queue, limit {limit}");
        assert!(before.latest < clock.now(), "empty queue, limit {limit}");
        let reads_before = clock.reads();
        assert_eq!(
            queue.pull(&consumer("c1"), limit),
            Ok(PullOutcome::NothingClaimed),
            "empty queue, limit {limit}"
        );
        assert_eq!(queue.snapshot(), before);
        assert_eq!(source.draws(), 0);
        assert_eq!(clock.reads(), reads_before);
    }
    publish_into(&mut queue, "pk", "r0");
    let _ = claim_batch(&mut queue, "c1");
    clock.set(T0.saturating_add_millis(100));
    for limit in [0, -1, i64::MIN] {
        let before = queue.snapshot();
        assert_eq!(
            before.latest,
            T0.saturating_add_millis(50),
            "all pockets leased, limit {limit}"
        );
        assert!(
            before.latest < clock.now(),
            "all pockets leased, limit {limit}"
        );
        let reads_before = clock.reads();
        assert_eq!(
            queue.pull(&consumer("c2"), limit),
            Ok(PullOutcome::NothingClaimed),
            "all pockets leased, limit {limit}"
        );
        assert_eq!(queue.snapshot(), before);
        assert_eq!(source.draws(), 1);
        assert_eq!(clock.reads(), reads_before);
    }
}

// scenario: S111
// obligation: rule-success.PullWithinLease
// obligation: rule-failure.PullClaimsNothing.1
// obligation: guarantee.OldestFirst
#[test]
fn a_pull_with_limit_below_one_inside_a_held_lease_extends_the_lease_with_an_empty_batch() {
    let clock = CountingClock::fixed(T0);
    let source = OneId::default();
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), source.clone()).unwrap();
    for key in ["r0", "r1", "r2"] {
        publish_into(&mut queue, "pk", key);
    }
    let (lease, _) = claim_batch(&mut queue, "c1");
    for (offset, limit) in [(300_u64, 0_i64), (500, -1), (600, i64::MIN)] {
        let now = T0.saturating_add_millis(offset);
        clock.set(now);
        let expected_expiry = now + LEASE_TTL;
        assert_eq!(
            queue.pull(&consumer("c1"), limit),
            Ok(PullOutcome::Batch {
                lease,
                pocket_key: PocketKey::new("pk"),
                expires_at: expected_expiry,
                records: Vec::new(),
            }),
            "limit {limit}"
        );
        assert_eq!(
            queue.lease_view(&consumer("c1")).unwrap().expires_at,
            expected_expiry
        );
        assert_eq!(source.draws(), 1);
    }
    let Ok(PullOutcome::Batch { records, .. }) = queue.pull(&consumer("c1"), 10) else {
        panic!("c1 still holds pk");
    };
    assert_eq!(keys(&records), ["r1", "r2"]);
}

// scenario: S033
// obligation: rule-success.PullFindsNoPocket
// obligation: rule-failure.PullClaimsFrontPocket.3
// obligation: rule-failure.PullClaimsNothing.2
#[test]
fn a_pull_with_no_queued_pocket_returns_no_pocket_available_not_an_error() {
    let mut fixture = Fixture::new();
    assert_eq!(
        fixture.try_pull("c1", 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
    assert_eq!(fixture.snapshot().leases.len(), 0);
    fixture.publish("pk", "a", 1, "a").unwrap();
    fixture.pull("c1", 10);
    assert_eq!(
        fixture.try_pull("c2", 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
    assert_eq!(fixture.lease_view("c2"), None);
}

// scenario: S036
// obligation: rule-success.PullWithinLease
// obligation: rule-failure.PullClaimsFrontPocket.1
// obligation: rule-failure.PullWithinLease.1
// obligation: surface-exposure.Consuming
#[test]
fn a_pull_under_a_lease_extends_the_lease() {
    let mut fixture = pocket_of(3);
    assert_eq!(fixture.lease_view("c1"), None);
    let first = fixture.pull("c1", 1);
    let before = fixture.lease_view("c1").unwrap();
    assert_eq!(before.expires_at, T0 + LEASE_TTL);
    assert_eq!(before.pocket_key.as_str(), "pk");
    assert_eq!(marked_keys(&before.records), ["r0"]);
    fixture.advance(400);
    let second = fixture.pull("c1", 1);
    let after = fixture.lease_view("c1").unwrap();
    let extended = T0.saturating_add_millis(400) + LEASE_TTL;
    assert_eq!(after.expires_at, extended);
    assert_eq!(second.expires_at, extended);
    assert_eq!(second.lease, first.lease);
    assert_eq!(marked_keys(&after.records), ["r0", "r1"]);
    let lease = &fixture.snapshot().leases[0];
    assert_eq!((lease.granted_at, lease.expires_at), (T0, extended));
}

// scenario: S037
// obligation: rule-failure.HoldRecord.2
// obligation: rule-failure.HoldRecord.1
#[test]
fn a_held_record_is_not_handed_out_again_under_the_same_lease() {
    let mut fixture = pocket_of(2);
    let first = fixture.pull("c1", 1);
    fixture.publish("pk", "r0", 2, "r0-v2").unwrap();
    let second = fixture.pull("c1", 10);
    assert_eq!(second.lease, first.lease);
    assert_eq!(keys(&second.records), ["r1"]);
    assert_eq!(fixture.pull("c1", 10).records.len(), 0);
    let view = fixture.lease_view("c1").unwrap();
    assert_eq!(view.records[0].version.rank, Rank::new(1));
}

// scenario: S038
// obligation: guarantee.OldestFirst
#[test]
fn pockets_are_claimed_in_the_order_they_entered() {
    let mut fixture = Fixture::new();
    for pocket in ["b", "c", "a"] {
        fixture.publish(pocket, "k", 1, "v").unwrap();
    }
    assert_eq!(fixture.pull("c1", 1).pocket_key.as_str(), "b");
    assert_eq!(fixture.pull("c2", 1).pocket_key.as_str(), "c");
    assert_eq!(fixture.pull("c3", 1).pocket_key.as_str(), "a");
}

// scenario: S039
// obligation: guarantee.ExclusivePocket
// obligation: rule-failure.PullFindsNoPocket.3
#[test]
fn a_second_consumer_never_receives_records_from_a_leased_pocket() {
    let mut fixture = pocket_of(3);
    fixture.publish("other", "o", 1, "o").unwrap();
    fixture.pull("c1", 1);
    let second = fixture.pull("c2", 10);
    assert_eq!(second.pocket_key.as_str(), "other");
    assert_eq!(keys(&second.records), ["o"]);
    assert_eq!(
        fixture.try_pull("c3", 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
    assert_eq!(keys(&fixture.pull("c2", 10).records), Vec::<&str>::new());
    assert_eq!(keys(&fixture.pull("c1", 10).records), ["r1", "r2"]);
}

/// Three pockets, three consumers: two leased, one pocket left queued, records
/// held, a newer version deferred behind each of two, and pulled again.
fn leases_in_play() -> Fixture {
    let mut fixture = Fixture::new();
    for pocket in ["x", "y", "z"] {
        for key in ["a", "b"] {
            fixture.publish(pocket, key, 1, "v").unwrap();
        }
    }
    fixture.pull("c1", 1);
    fixture.advance(10);
    fixture.pull("c2", 2);
    fixture.publish("x", "a", 5, "v5").unwrap();
    fixture.publish("y", "b", 5, "v5").unwrap();
    fixture.pull("c1", 5);
    fixture
}

// obligation: invariant.Pocket.LeasedHasOneActiveLease
// obligation: invariant.Pocket.UnleasedHasNoActiveLease
// obligation: rule-failure.PullWithinLease.2
// obligation: rule-failure.PullClaimsFrontPocket.4
#[test]
fn a_leased_pocket_has_exactly_one_active_lease_and_no_other_pocket_has_one() {
    let snapshot = leases_in_play().snapshot();
    assert_eq!(snapshot.leases.len(), 2);
    invariants::leased_has_one_active_lease(&snapshot);
    invariants::unleased_has_no_active_lease(&snapshot);
    invariants::order_is_the_queued_pockets(&snapshot);
}

// obligation: invariant.OneActiveLeasePerPocket
// obligation: invariant.OneActiveLeasePerConsumer
#[test]
fn each_pocket_and_each_consumer_has_at_most_one_active_lease() {
    let snapshot = leases_in_play().snapshot();
    invariants::one_active_lease_per_pocket(&snapshot);
    invariants::one_active_lease_per_consumer(&snapshot);
}

// obligation: invariant.Lease.GrantedBeforeExpiry
#[test]
fn every_lease_is_granted_before_it_expires() {
    let snapshot = leases_in_play().snapshot();
    invariants::granted_before_expiry(&snapshot);
}

// obligation: invariant.Record.HeldVersionNotNewer
#[test]
fn a_held_version_is_never_newer_than_the_record() {
    let fixture = leases_in_play();
    let record = fixture.record("x", "a");
    assert_eq!(record.version.rank, Rank::new(5));
    assert!(matches!(
        record.status,
        RecordStatus::Held { ref version, .. } if version.rank == Rank::new(1)
    ));
    invariants::held_version_not_newer(&fixture.snapshot());
}

// obligation: invariant.OutstandingOnlyWhileLeased
#[test]
fn held_records_exist_only_in_leased_pockets() {
    let snapshot = leases_in_play().snapshot();
    assert!(
        snapshot
            .pockets
            .iter()
            .any(|p| p.status == PocketStatus::Queued)
    );
    invariants::outstanding_only_while_leased(&snapshot);
}

/// A lease-id source with one `UUIDv7` to give; every draw after it is
/// [`LeaseIdError::Exhausted`], until `refill()` gives it one more. `spent()` is a
/// source with none to give. It counts every draw, failed ones included, in
/// `draws()`.
#[derive(Clone, Debug, Default)]
struct OneId {
    spent: Arc<AtomicBool>,
    draws: Arc<AtomicUsize>,
}

impl OneId {
    fn spent() -> Self {
        Self {
            spent: Arc::new(AtomicBool::new(true)),
            draws: Arc::default(),
        }
    }

    fn draws(&self) -> usize {
        self.draws.load(Ordering::SeqCst)
    }

    /// Gives the source one more id to give.
    fn refill(&self) {
        self.spent.store(false, Ordering::SeqCst);
    }
}

impl LeaseIds for OneId {
    fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError> {
        self.draws.fetch_add(1, Ordering::SeqCst);
        if self.spent.swap(true, Ordering::SeqCst) {
            Err(LeaseIdError::Exhausted)
        } else {
            next_uuid_v7(now, last, 0)
        }
    }
}

/// A clock that counts every `now()` read and optionally steps forward by 1 ms on
/// each read, so tests can verify exact read counts and one-read identity.
#[derive(Clone, Debug)]
struct CountingClock {
    millis: Arc<AtomicU64>,
    step_per_read: u64,
    reads: Arc<AtomicUsize>,
}

impl CountingClock {
    fn fixed(at: Timestamp) -> Self {
        Self {
            millis: Arc::new(AtomicU64::new(at.as_millis())),
            step_per_read: 0,
            reads: Arc::default(),
        }
    }

    fn stepping(start: Timestamp) -> Self {
        Self {
            millis: Arc::new(AtomicU64::new(start.as_millis())),
            step_per_read: 1,
            reads: Arc::default(),
        }
    }

    fn set(&self, at: Timestamp) {
        self.millis.store(at.as_millis(), Ordering::SeqCst);
    }

    fn reads(&self) -> usize {
        self.reads.load(Ordering::SeqCst)
    }
}

impl Clock for CountingClock {
    fn now(&self) -> Timestamp {
        self.reads.fetch_add(1, Ordering::SeqCst);
        let reading = self.millis.fetch_add(self.step_per_read, Ordering::SeqCst);
        Timestamp::from_millis(reading)
    }
}

/// A lease-id source that returns a scripted list of ids (falling back to
/// `next_uuid_v7(..., 0)`) and records every `now` it was handed.
#[derive(Clone, Debug)]
struct ScriptedIds {
    script: Vec<LeaseId>,
    index: Arc<AtomicUsize>,
    seen_now: Arc<Mutex<Vec<Timestamp>>>,
}

impl ScriptedIds {
    fn of(script: &[LeaseId]) -> Self {
        Self {
            script: script.to_vec(),
            index: Arc::default(),
            seen_now: Arc::default(),
        }
    }

    fn seen_now(&self) -> Vec<Timestamp> {
        self.seen_now.lock().unwrap().clone()
    }
}

impl LeaseIds for ScriptedIds {
    fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError> {
        self.seen_now.lock().unwrap().push(now);
        let i = self.index.fetch_add(1, Ordering::SeqCst);
        match self.script.get(i).copied() {
            Some(id) => Ok(id),
            None => next_uuid_v7(now, last, 0),
        }
    }
}

const MAX_TS_48: u64 = (1u64 << 48) - 1;

fn v7(ts_ms: u64, counter: u128) -> LeaseId {
    LeaseId::from_u128(
        (u128::from(ts_ms) << 80)
            | (7u128 << 76)
            | (((counter >> 62) & 0xfff) << 64)
            | (2u128 << 62)
            | (counter & ((1u128 << 62) - 1)),
    )
}

fn max_v7_at(ts_ms: u64) -> LeaseId {
    v7(ts_ms, (1u128 << 74) - 1)
}

fn id_ts(id: LeaseId) -> u64 {
    u64::try_from(id.as_u128() >> 80).unwrap()
}

/// A queue over `ids` with the fixture's configuration and clock.
fn queue_over<L: LeaseIds>(ids: L) -> Queue<MemoryRecords, FakeClock, L> {
    Queue::new(config(), FakeClock::new(T0), ids).unwrap()
}

/// A queue over `ids` with `start` as its initial clock reading, returning the
/// clock handle so tests can move it before a call.
fn clocked_queue_over<L: LeaseIds>(
    start: Timestamp,
    ids: L,
) -> (Queue<MemoryRecords, FakeClock, L>, FakeClock) {
    let clock = FakeClock::new(start);
    let queue = Queue::new(config(), clock.clone(), ids).unwrap();
    (queue, clock)
}

fn publish_into<C: Clock, L: LeaseIds>(
    queue: &mut Queue<MemoryRecords, C, L>,
    pocket_key: &str,
    key: &str,
) {
    let publication = Publication::new(
        PocketKey::new(pocket_key),
        RecordKey::new(key),
        Version::new(Rank::new(1), Payload::default(), None),
    );
    queue.publish(publication).unwrap();
}

// obligation: rule-success.PullWithinLease
#[test]
fn an_exhausted_source_refuses_only_a_claim_and_the_refusal_changes_nothing() {
    let (t100, t500) = (Timestamp::from_millis(100), Timestamp::from_millis(500));
    let source = OneId::default();
    let (mut queue, clock) = clocked_queue_over(t100, source.clone());
    for (pocket_key, key) in [("a", "r0"), ("a", "r1"), ("b", "r0")] {
        publish_into(&mut queue, pocket_key, key);
    }
    assert_eq!(queue.snapshot().latest, Timestamp::default());
    let Ok(PullOutcome::Batch {
        lease, pocket_key, ..
    }) = queue.pull(&consumer("c1"), 1)
    else {
        panic!("c1 claims a under the source's one id");
    };
    assert_eq!((lease, pocket_key.as_str()), (v7(t100.as_millis(), 0), "a"));
    assert_eq!(queue.snapshot().latest, t100);
    let Ok(PullOutcome::Batch {
        lease: within,
        records,
        ..
    }) = queue.pull(&consumer("c1"), 1)
    else {
        panic!("a pull within the lease draws no id");
    };
    assert_eq!((within, keys(&records)), (lease, vec!["r1"]));
    assert_eq!(source.draws(), 1, "the pull within the lease drew no id");
    clock.set(t500);
    let before = queue.snapshot();
    assert_eq!(before.latest, t100);
    assert_eq!(
        queue.pull(&consumer("c2"), 1),
        Err(PullError::LeaseId(LeaseIdError::Exhausted))
    );
    assert_eq!(queue.snapshot(), before, "a refused claim changes nothing");
    assert_eq!(queue.snapshot().latest, t100);
    // The snapshot does not show the index from consumer id to active lease. The
    // refused id reads no lease, and its next pull, once the source has an id to
    // give, claims the pocket still queued: the refusal left nothing behind for it.
    assert_eq!(queue.lease_view(&consumer("c2")), None);
    source.refill();
    let Ok(PullOutcome::Batch {
        lease: later,
        pocket_key,
        ..
    }) = queue.pull(&consumer("c2"), 1)
    else {
        panic!("c2 claims b once the source has an id to give");
    };
    assert_eq!((later, pocket_key.as_str()), (v7(t500.as_millis(), 0), "b"));
    assert_eq!(queue.snapshot().latest, t500);
}

// obligation: rule-success.PullFindsNoPocket
#[test]
fn a_pull_that_finds_no_pocket_draws_no_lease_id() {
    let source = OneId::spent();
    let mut queue = queue_over(source.clone());
    assert_eq!(
        queue.pull(&consumer("c1"), 10),
        Ok(PullOutcome::NoPocketAvailable)
    );
    assert_eq!(source.draws(), 0, "a pull that finds no pocket draws no id");
}

#[test]
fn a_claim_refused_for_a_still_active_id_changes_nothing() {
    let (t100, t500) = (Timestamp::from_millis(100), Timestamp::from_millis(500));
    let id = v7(t100.as_millis(), 0);
    let (mut queue, clock) = clocked_queue_over(t100, ScriptedIds::of(&[id, id]));
    for pocket_key in ["a", "b"] {
        publish_into(&mut queue, pocket_key, "r0");
    }
    let Ok(PullOutcome::Batch {
        lease, pocket_key, ..
    }) = queue.pull(&consumer("c1"), 1)
    else {
        panic!("c1 claims a under id");
    };
    assert_eq!((lease, pocket_key.as_str()), (id, "a"));
    clock.set(t500);
    let before = queue.snapshot();
    assert_eq!(before.latest, t100);
    assert_eq!(
        queue.pull(&consumer("c2"), 1),
        Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
            given: lease,
            last: lease,
        }))
    );
    assert_eq!(queue.snapshot(), before, "a refused claim changes nothing");
    assert_eq!(queue.snapshot().latest, t100);
}

fn claim_batch<C: Clock, L: LeaseIds>(
    queue: &mut Queue<MemoryRecords, C, L>,
    who: &str,
) -> (LeaseId, Timestamp) {
    let Ok(PullOutcome::Batch {
        lease, expires_at, ..
    }) = queue.pull(&consumer(who), 1)
    else {
        panic!("expected a batch for {who}");
    };
    (lease, expires_at)
}

fn assert_rollover_keeps_queue_now() {
    // Counter rollover at `max_v7_at(T0)` steps the id to `T0 + 1` while the
    // queue's `latest` stays `T0` (decision 0026). The next claim then runs
    // with `at_ms < last_ts`.
    let rollover = ScriptedIds::of(&[max_v7_at(T0.as_millis())]);
    let clock = CountingClock::fixed(T0);
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), rollover.clone()).unwrap();
    for pocket in ["p1", "p2", "p3"] {
        publish_into(&mut queue, pocket, "r0");
    }
    let (full, _) = claim_batch(&mut queue, "c1");
    let reads_before = clock.reads();
    let (stepped, stepped_exp) = claim_batch(&mut queue, "c2");
    assert_eq!(
        clock.reads() - reads_before,
        1,
        "the stepped claim reads the clock once"
    );
    assert!(stepped > full);
    assert_eq!(id_ts(stepped), T0.as_millis() + 1);
    assert_eq!(stepped_exp, T0 + LEASE_TTL, "expires_at comes from at (T0)");
    let snapshot = queue.snapshot();
    assert_eq!(
        snapshot.latest, T0,
        "a stepped id leaves queue.latest alone"
    );
    let stored = snapshot
        .leases
        .iter()
        .find(|lease| lease.id == stepped)
        .expect("the stepped lease is kept");
    assert_eq!(
        (stored.granted_at, stored.expires_at),
        (T0, T0 + LEASE_TTL),
        "granted_at stays at (T0)"
    );

    let (after_step, after_exp) = claim_batch(&mut queue, "c3");
    assert!(after_step > stepped);
    assert_eq!(id_ts(after_step), T0.as_millis() + 1);
    assert_eq!(after_exp, T0 + LEASE_TTL, "queue.latest stayed T0");
    assert_eq!(queue.snapshot().latest, T0);
    assert_eq!(rollover.seen_now(), [T0, T0, T0]);
}

// scenario: S104
// obligation: guarantee.LeaseIdsNeverReused
#[test]
fn lease_ids_only_rise_and_a_stepped_id_does_not_move_the_queues_time() {
    // Two claims at one `at`, then a set-back clock through `Queue` hands the
    // source the held time `at = max(now, latest)` rather than the lower reading.
    let clock = FakeClock::new(T0);
    let source = ScriptedIds::of(&[]);
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), source.clone()).unwrap();
    for pocket in ["a", "b", "c", "d"] {
        publish_into(&mut queue, pocket, "r0");
    }
    let (first, _) = claim_batch(&mut queue, "c1");
    let (second, _) = claim_batch(&mut queue, "c2");
    assert!(second > first);
    assert_eq!(
        (id_ts(first), id_ts(second)),
        (T0.as_millis(), T0.as_millis())
    );

    let t1 = T0.saturating_add_millis(100);
    clock.set(t1);
    let (third, _) = claim_batch(&mut queue, "c3");
    assert_eq!(id_ts(third), t1.as_millis());

    clock.set(T0.saturating_add_millis(50));
    let (fourth, expires_at) = claim_batch(&mut queue, "c4");
    assert!(fourth > third);
    assert_eq!(id_ts(fourth), t1.as_millis());
    assert_eq!(expires_at, t1 + LEASE_TTL);
    assert_eq!(source.seen_now()[3], t1, "Queue hands source the held time");

    assert_rollover_keeps_queue_now();
}

/// Timestamps for the 3-reading held-time probe on a failed claim.
struct HeldTimeProbes {
    held: Timestamp,
    high: Timestamp,
    mid: Timestamp,
    low: Timestamp,
}

/// Checks the 3-reading held-time invariant on a failed claim (decision 0026:
/// a failed claim leaves `queue.latest` alone): holding `held`, failing at
/// `high`, then setting the clock to `mid` (between them) stamps the next claim
/// `mid`, and setting the clock to `low < mid` after another failure stamps `mid`.
fn assert_failed_claim_keeps_held_time<L: LeaseIds>(
    queue: &mut Queue<MemoryRecords, CountingClock, L>,
    clock: &CountingClock,
    probes: &HeldTimeProbes,
    expected_err: &LeaseIdError,
) {
    clock.set(probes.high);
    let before = queue.snapshot();
    let reads_before = clock.reads();
    assert_eq!(
        queue.pull(&consumer("fail_a"), 1),
        Err(PullError::LeaseId(expected_err.clone()))
    );
    assert_eq!(clock.reads() - reads_before, 1, "failed claim reads once");
    assert_eq!(queue.snapshot(), before, "failed claim changes nothing");

    // Clock between `held` and `high`: next action sees `mid`, not `high`.
    clock.set(probes.mid);
    let (_, expires_at) = claim_batch(queue, "ok_mid");
    assert!(probes.held < probes.mid && probes.mid < probes.high);
    assert_eq!(expires_at, probes.mid + LEASE_TTL, "held time was not high");

    // Second failure at even higher clock, then clock set below `mid`: held time
    // stays `mid` and never runs back to `low`.
    clock.set(probes.high.saturating_add_millis(500));
    assert!(queue.pull(&consumer("fail_b"), 1).is_err());
    clock.set(probes.low);
    let (_, expires_at) = claim_batch(queue, "ok_low");
    assert_eq!(
        expires_at,
        probes.mid + LEASE_TTL,
        "held time never runs back"
    );
}

fn assert_single_clock_read_on_success() {
    let stepping = CountingClock::stepping(T0);
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), stepping.clone(), CountingLeaseIds::default()).unwrap();
    publish_into(&mut queue, "p", "r0");
    let reads_before = stepping.reads();
    let (lease, expires_at) = claim_batch(&mut queue, "c1");
    assert_eq!(
        stepping.reads() - reads_before,
        1,
        "one clock read per claim"
    );
    assert_eq!(
        Timestamp::from_millis(id_ts(lease)) + LEASE_TTL,
        expires_at,
        "id timestamp and granted_at are the same reading"
    );
}

fn assert_zero_id_rejected() {
    let clock = CountingClock::fixed(T0);
    let mut queue: Queue<MemoryRecords, _, _> = Queue::new(
        config(),
        clock.clone(),
        ScriptedIds::of(&[LeaseId::from_u128(0)]),
    )
    .unwrap();
    publish_into(&mut queue, "a", "r0");
    let before = queue.snapshot();
    let reads_before = clock.reads();
    assert_eq!(
        queue.pull(&consumer("c1"), 1),
        Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
            given: LeaseId::from_u128(0),
            last: LeaseId::from_u128(0),
        }))
    );
    assert_eq!(clock.reads() - reads_before, 1);
    assert_eq!(queue.snapshot(), before);
}

// scenario: S105
// obligation: rule-failure.PullClaimsFrontPocket.5
// obligation: guarantee.LeaseIdsNeverReused
#[test]
fn a_claim_reads_the_clock_once_and_a_non_rising_lease_id_fails_without_changing_state() {
    assert_single_clock_read_on_success();
    assert_zero_id_rejected();

    // Repeating active id, lower id, forgotten lease's id, and 3-reading held time.
    let first = v7(T0.as_millis() + 100, 5);
    let lower = v7(T0.as_millis() + 100, 4);
    let mid_ok = v7(T0.as_millis() + 300, 0);
    let low_ok = v7(T0.as_millis() + 300, 1);
    let clock = CountingClock::fixed(T0.saturating_add_millis(100));
    let source = ScriptedIds::of(&[first, first, lower, first, first, mid_ok, lower, low_ok]);
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), source).unwrap();
    for pocket in ["a", "b", "c", "d"] {
        publish_into(&mut queue, pocket, "r0");
    }
    let (l1, _) = claim_batch(&mut queue, "c1");
    assert_eq!(l1, first);
    for (given, label) in [(first, "active repeat"), (lower, "lower id")] {
        let snap = queue.snapshot();
        let rb = clock.reads();
        assert_eq!(
            queue.pull(&consumer("c2"), 1),
            Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
                given,
                last: first,
            })),
            "{label}"
        );
        assert_eq!(clock.reads() - rb, 1, "{label} reads clock once");
        assert_eq!(queue.snapshot(), snap, "{label} changes nothing");
    }
    queue.release(&consumer("c1"), l1).unwrap();
    let snap = queue.snapshot();
    let rb = clock.reads();
    assert_eq!(
        queue.pull(&consumer("c2"), 1),
        Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
            given: first,
            last: first,
        })),
        "forgotten lease id repeat"
    );
    assert_eq!(clock.reads() - rb, 1);
    assert_eq!(queue.snapshot(), snap);

    let probes = HeldTimeProbes {
        held: T0.saturating_add_millis(100),
        high: T0.saturating_add_millis(500),
        mid: T0.saturating_add_millis(300),
        low: T0.saturating_add_millis(50),
    };
    assert_failed_claim_keeps_held_time(
        &mut queue,
        &clock,
        &probes,
        &LeaseIdError::NotAboveLast {
            given: first,
            last: first,
        },
    );
}

fn assert_non_v7_rejected() {
    let wrong_version = LeaseId::from_u128(
        (u128::from(T0.as_millis() + 200) << 80) | (4u128 << 76) | (2u128 << 62) | 1,
    );
    let wrong_variant = LeaseId::from_u128(
        (u128::from(T0.as_millis() + 200) << 80) | (7u128 << 76) | (3u128 << 62) | 1,
    );
    let probes = HeldTimeProbes {
        held: T0.saturating_add_millis(100),
        high: T0.saturating_add_millis(500),
        mid: T0.saturating_add_millis(300),
        low: T0.saturating_add_millis(50),
    };
    for bad in [wrong_version, wrong_variant] {
        let clock = CountingClock::fixed(probes.held);
        let source = ScriptedIds::of(&[
            v7(T0.as_millis() + 100, 0),
            bad,
            v7(T0.as_millis() + 300, 0),
            bad,
            v7(T0.as_millis() + 300, 1),
        ]);
        let mut queue: Queue<MemoryRecords, _, _> =
            Queue::new(config(), clock.clone(), source).unwrap();
        for pocket in ["a", "b", "c"] {
            publish_into(&mut queue, pocket, "r0");
        }
        queue.pull(&consumer("c1"), 1).unwrap();
        assert_failed_claim_keeps_held_time(
            &mut queue,
            &clock,
            &probes,
            &LeaseIdError::NotUuidV7(bad),
        );
    }
}

fn assert_out_of_range_rejected() {
    let over = Timestamp::from_millis(1u64 << 48);
    let probes = HeldTimeProbes {
        held: T0.saturating_add_millis(100),
        high: over,
        mid: T0.saturating_add_millis(300),
        low: T0.saturating_add_millis(50),
    };
    let clock = CountingClock::fixed(probes.held);
    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config(), clock.clone(), CountingLeaseIds::default()).unwrap();
    for pocket in ["a", "b", "c"] {
        publish_into(&mut queue, pocket, "r0");
    }
    queue.pull(&consumer("c1"), 1).unwrap();
    assert_failed_claim_keeps_held_time(
        &mut queue,
        &clock,
        &probes,
        &LeaseIdError::TimestampOutOfRange(over),
    );
}

fn assert_exhausted_rejected() {
    let clock = CountingClock::fixed(T0.saturating_add_millis(100));
    let mut queue: Queue<MemoryRecords, _, _> = Queue::new(
        config(),
        clock.clone(),
        ScriptedIds::of(&[max_v7_at(MAX_TS_48)]),
    )
    .unwrap();
    for pocket in ["a", "b"] {
        publish_into(&mut queue, pocket, "r0");
    }
    queue.pull(&consumer("c1"), 1).unwrap();
    clock.set(T0.saturating_add_millis(500));
    let before = queue.snapshot();
    let rb = clock.reads();
    assert_eq!(
        queue.pull(&consumer("c2"), 1),
        Err(PullError::LeaseId(LeaseIdError::Exhausted))
    );
    assert_eq!(clock.reads() - rb, 1);
    assert_eq!(queue.snapshot(), before);
    clock.set(T0.saturating_add_millis(300));
    assert_eq!(
        queue.renew(&consumer("c1"), max_v7_at(MAX_TS_48)),
        Ok(T0.saturating_add_millis(300) + LEASE_TTL)
    );
}

// scenario: S106
// obligation: guarantee.LeaseIdsNeverReused
#[test]
fn a_claim_fails_on_non_v7_out_of_range_or_exhausted_id_without_changing_state() {
    assert_non_v7_rejected();
    assert_out_of_range_rejected();
    assert_exhausted_rejected();
}

// scenario: S107
// obligation: invariant.UniqueLeaseId
// obligation: invariant.LeaseIdsBelowLast
#[test]
fn every_lease_has_a_unique_id_at_or_below_the_last_granted() {
    let snapshot = leases_in_play().snapshot();
    assert_eq!(snapshot.leases.len(), 2);
    invariants::unique_lease_id(&snapshot);
    invariants::lease_ids_below_last(&snapshot);
}

#[test]
#[should_panic(expected = "UniqueLeaseId")]
fn unique_lease_id_catches_a_duplicate_id() {
    let mut snapshot = leases_in_play().snapshot();
    let duplicate = snapshot.leases[0].id;
    snapshot.leases[1].id = duplicate;
    invariants::unique_lease_id(&snapshot);
}

#[test]
#[should_panic(expected = "LeaseIdsBelowLast")]
fn lease_ids_below_last_catches_an_id_above_last() {
    let mut snapshot = leases_in_play().snapshot();
    snapshot.last_lease_id = LeaseId::from_u128(0);
    invariants::lease_ids_below_last(&snapshot);
}

// scenario: S118
#[test]
fn both_pull_rules_project_trace_context_identically_and_ack_consumes_it() {
    use crate::fixture::{trace_ctx, version};

    let full = trace_ctx(
        "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
        Some("v=1\tk=v"),
    );
    let bare = trace_ctx("not-a-w3c-traceparent", None);
    let mut fixture = Fixture::new();
    for (k, r, p, c) in [
        ("r0", 1, "v0", Some(full.clone())),
        ("r1", 2, "v1", Some(bare.clone())),
        ("r2", 3, "v2", None),
        ("r3", 4, "v3", Some(full.clone())),
    ] {
        fixture.publish_version("pk", k, version(r, p, c)).unwrap();
    }

    let first = fixture.pull("c1", 1);
    assert_eq!(first.records[0].version.trace_context, Some(full.clone()));
    let second = fixture.pull("c1", 10);
    assert_eq!(second.lease, first.lease);
    assert_eq!(second.records[0].version.trace_context, Some(bare.clone()));
    assert_eq!(second.records[1].version.trace_context, None);
    assert_eq!(second.records[2].version.trace_context, Some(full.clone()));

    let seen: Vec<_> = fixture
        .lease_view("c1")
        .unwrap()
        .records
        .into_iter()
        .map(|r| (r.key.as_str().to_owned(), r.version.trace_context))
        .collect();
    assert_eq!(
        seen,
        [
            ("r0".into(), Some(full.clone())),
            ("r1".into(), Some(bare)),
            ("r2".into(), None),
            ("r3".into(), Some(full)),
        ]
    );
    for key in ["r0", "r1", "r2", "r3"] {
        fixture.ack("c1", first.lease, "pk", key).unwrap();
    }
    fixture.release("c1", first.lease).unwrap();
    let snap = fixture.snapshot();
    assert_eq!(snap.pockets[0].records.len(), 0);
    assert!(snap.superseded.is_empty() && snap.dead_letters.is_empty());
    fixture.check();
}
