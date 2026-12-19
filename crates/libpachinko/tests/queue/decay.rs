//! Decay: `SupersededRecordDecays` and `DeadLetterDecays`, each at its own
//! `expires_at`, not before and once. A dead letter is created when its lease
//! ends, and its `expires_at` is measured from that end. The entries a lease's end
//! creates are stamped from the one `ended_at` the release or the lapse wrote, and
//! a lapse's entries can decay in the tick that made them.

use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use libpachinko::clock::Clock;
use libpachinko::lease_ids::CountingLeaseIds;
use libpachinko::records::MemoryRecords;
use libpachinko::testing::ShedReason;
use libpachinko::{
    LeaseId, LeaseStatus, Payload, PocketFate, PocketKey, Publication, PullOutcome, Queue, Rank,
    RecordKey, Timestamp, Version,
};

use crate::fixture::{DEAD_LETTER_TTL, Fixture, SUPERSEDED_TTL, T0, config, consumer, letter_rows};

/// Milliseconds of a TTL.
fn millis(ttl: Duration) -> u64 {
    u64::try_from(ttl.as_millis()).unwrap()
}

// scenario: S007
// obligation: rule-success.SupersededRecordDecays
// obligation: rule-success.DeadLetterDecays
#[test]
fn zero_superseded_and_dead_letter_ttls_decay_at_once() {
    let mut zero = config();
    zero.superseded_ttl = Duration::ZERO;
    zero.dead_letter_ttl = Duration::ZERO;
    let mut fixture = Fixture::with_config(zero);
    fixture.publish("a", "a1", 1, "old").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    fixture.publish("a", "a1", 2, "new").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.nack("c1", lease, "a", "a2").unwrap();
    assert_eq!(
        fixture.snapshot().dead_letters.len(),
        0,
        "not before the end"
    );
    fixture.release("c1", lease).unwrap();
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.superseded[0].expires_at, T0);
    assert_eq!(snapshot.dead_letters[0].expires_at, T0);
    let report = fixture.tick();
    assert_eq!(
        (report.decayed_superseded, report.decayed_dead_letters),
        (1, 1)
    );
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.superseded.len(), 0);
    assert_eq!(snapshot.dead_letters.len(), 0);
}

// scenario: S073
// obligation: rule-success.SupersededRecordDecays
#[test]
fn superseded_entries_decay_at_shed_at_plus_superseded_ttl() {
    let mut fixture = Fixture::new();
    fixture.publish("a", "a1", 2, "kept").unwrap();
    fixture.advance(3);
    fixture.publish("a", "a1", 1, "stale").unwrap();
    fixture.advance(1);
    fixture.publish("a", "a1", 3, "newer").unwrap();
    let shed = fixture.snapshot().superseded;
    assert_eq!(shed[0].reason, ShedReason::Stale);
    assert_eq!(shed[0].shed_at, T0.saturating_add_millis(3));
    let ttl = millis(SUPERSEDED_TTL);
    fixture.at(3 + ttl - 1);
    assert_eq!(fixture.tick().decayed_superseded, 0);
    assert_eq!(fixture.snapshot().superseded.len(), 2);
    fixture.at(3 + ttl);
    assert_eq!(fixture.tick().decayed_superseded, 1);
    let left = fixture.snapshot().superseded;
    assert_eq!(left.len(), 1);
    assert_eq!(left[0].reason, ShedReason::Superseded);
    fixture.at(4 + ttl);
    assert_eq!(fixture.tick().decayed_superseded, 1);
    assert_eq!(fixture.tick().decayed_superseded, 0, "a decay fires once");
    assert_eq!(fixture.snapshot().superseded.len(), 0);
}

// scenario: S074
// obligation: rule-success.DeadLetterDecays
// obligation: rule-success.DeadLetterNackedRecord
// obligation: invariant.DeadLetter.NackedBeforeExpiry
#[test]
fn dead_letters_decay_at_the_lease_end_plus_dead_letter_ttl() {
    let mut fixture = Fixture::new();
    fixture.publish("a", "a1", 1, "a1").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.at(2);
    fixture.nack("c1", lease, "a", "a1").unwrap();
    fixture.at(3);
    fixture.nack("c1", lease, "a", "a2").unwrap();
    assert_eq!(
        fixture.snapshot().dead_letters.len(),
        0,
        "not before the end"
    );
    fixture.at(10);
    fixture.release("c1", lease).unwrap();
    let ttl = millis(DEAD_LETTER_TTL);
    let expires_at = T0.saturating_add_millis(10 + ttl);
    let (two, three) = (T0.saturating_add_millis(2), T0.saturating_add_millis(3));
    assert_eq!(
        letter_rows(&fixture.snapshot()),
        [
            ("a", "a1", 1, "a1", "c1", two, expires_at),
            ("a", "a2", 1, "a2", "c1", three, expires_at)
        ],
        "each keeps its nack's time and expires from the lease's end"
    );
    fixture.at(3 + ttl);
    assert_eq!(
        fixture.tick().decayed_dead_letters,
        0,
        "not at nacked_at plus the TTL"
    );
    fixture.at(10 + ttl - 1);
    assert_eq!(fixture.tick().decayed_dead_letters, 0);
    fixture.at(10 + ttl);
    let report = fixture.tick();
    assert_eq!(
        (report.decayed_dead_letters, report.decayed_superseded),
        (2, 0)
    );
    assert_eq!(fixture.tick().decayed_dead_letters, 0, "a decay fires once");
    assert_eq!(fixture.snapshot().dead_letters.len(), 0);
}

// A lapse runs before the decay in one tick, with one `now`, so with both TTLs at
// zero the entries the lapse creates are due at once and decay in that same tick.
// obligation: rule-success.SupersedeUnsettledHeldVersion
// obligation: rule-success.DeadLetterNackedRecord
// obligation: rule-success.SupersededRecordDecays
// obligation: rule-success.DeadLetterDecays
#[test]
fn with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them() {
    let mut zero = config();
    zero.superseded_ttl = Duration::ZERO;
    zero.dead_letter_ttl = Duration::ZERO;
    let mut fixture = Fixture::with_config(zero);
    fixture.publish("a", "a1", 1, "a1").unwrap();
    fixture.publish("a", "a2", 1, "a2").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.publish("a", "a1", 2, "newer").unwrap();
    fixture.nack("c1", lease, "a", "a2").unwrap();
    let snapshot = fixture.snapshot();
    assert!(snapshot.superseded.is_empty() && snapshot.dead_letters.is_empty());
    fixture.advance(u64::try_from(config().lease_ttl.as_millis()).unwrap());
    let report = fixture.tick();
    assert_eq!(report.lapsed.len(), 1, "the lease lapsed");
    assert_eq!(
        (report.decayed_superseded, report.decayed_dead_letters),
        (1, 1),
        "the shed held version and the dead letter decay in the lapse's tick"
    );
    let snapshot = fixture.snapshot();
    assert!(snapshot.superseded.is_empty() && snapshot.dead_letters.is_empty());
    assert_eq!(fixture.record("a", "a1").version.rank, Rank::new(2));
    assert_eq!(fixture.tick().decayed_superseded, 0, "a decay fires once");
}

/// A clock that moves one millisecond on every read, so two reads never agree.
#[derive(Clone, Debug)]
struct SteppingClock(Arc<AtomicU64>);

impl SteppingClock {
    fn peek(&self) -> Timestamp {
        Timestamp::from_millis(self.0.load(Ordering::SeqCst))
    }
}

impl Clock for SteppingClock {
    fn now(&self) -> Timestamp {
        Timestamp::from_millis(self.0.fetch_add(1, Ordering::SeqCst))
    }
}

type SteppingQueue = Queue<MemoryRecords, SteppingClock, CountingLeaseIds>;

/// A queue over a stepping clock whose pocket `a` is leased by `c1`, holding `a1`
/// unsettled with a newer version deferred behind it and `a2` nacked, so its
/// lease's end makes one superseded record and one dead letter.
fn stepping(lease_ttl: Duration) -> (SteppingQueue, SteppingClock, LeaseId) {
    let mut settings = config();
    settings.lease_ttl = lease_ttl;
    let clock = SteppingClock(Arc::new(AtomicU64::new(1_000)));
    let mut queue = Queue::new(settings, clock.clone(), CountingLeaseIds::default()).unwrap();
    let publish = |key: &str, rank| {
        Publication::new(
            PocketKey::new("a"),
            RecordKey::new(key),
            Version::new(Rank::new(rank), Payload::from(key.as_bytes()), None),
        )
    };
    queue.publish(publish("a1", 1)).unwrap();
    queue.publish(publish("a2", 1)).unwrap();
    let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&consumer("c1"), 10) else {
        panic!("expected a batch")
    };
    queue.publish(publish("a1", 2)).unwrap();
    queue
        .nack(
            &consumer("c1"),
            lease,
            &PocketKey::new("a"),
            &RecordKey::new("a2"),
        )
        .unwrap();
    (queue, clock, lease)
}

/// Every stamp the lease's end made is measured from the lease's one `ended_at`.
fn stamped_from_the_end(queue: &SteppingQueue, ended_at: Timestamp) {
    let snapshot = queue.snapshot();
    assert_eq!(snapshot.latest, ended_at);
    let shed = &snapshot.superseded;
    assert_eq!(shed.len(), 1);
    assert_eq!(
        (shed[0].shed_at, shed[0].expires_at),
        (ended_at, ended_at + SUPERSEDED_TTL),
        "the superseded record is stamped from ended_at"
    );
    let letters = &snapshot.dead_letters;
    assert_eq!(letters.len(), 1);
    assert_eq!(
        letters[0].expires_at,
        ended_at + DEAD_LETTER_TTL,
        "the dead letter expires from ended_at"
    );
    assert!(
        letters[0].nacked_at < ended_at,
        "it keeps its nack's own time"
    );
}

// With a clock that moves on every read, a release and a lapse each stamp every
// entry their lease's end makes from the one `now` they wrote as `ended_at`.
// obligation: rule-success.SupersedeUnsettledHeldVersion
// obligation: rule-success.DeadLetterNackedRecord
#[test]
fn a_lease_ends_entries_are_stamped_from_its_one_ended_at() {
    let (mut released, release_clock, lease) = stepping(Duration::from_millis(1_000));
    let release_ended_at = release_clock.peek();
    let (fate, ended_id) = released.release(&consumer("c1"), lease).unwrap();
    assert_eq!(fate, PocketFate::Queued);
    assert_eq!(ended_id, lease);
    assert_eq!(
        release_clock.peek(),
        Timestamp::from_millis(release_ended_at.as_millis() + 1)
    );
    stamped_from_the_end(&released, release_ended_at);
    let (mut lapsed, lapse_clock, _) = stepping(Duration::ZERO);
    let expected_lapse_ended_at = lapse_clock.peek();
    let report = lapsed.tick();
    assert_eq!(report.lapsed.len(), 1, "the lease lapsed");
    assert_eq!(
        lapse_clock.peek(),
        Timestamp::from_millis(expected_lapse_ended_at.as_millis() + 1)
    );
    assert_eq!(
        report.lapsed[0].status,
        LeaseStatus::Expired {
            ended_at: expected_lapse_ended_at,
        }
    );
    stamped_from_the_end(&lapsed, expected_lapse_ended_at);
}

// With a clock that steps by 1 ms on every read, a tick held at 100 removes only
// entries due at or before 100 and leaves entries due at 101 in both shed queues.
// obligation: guarantee.TickDrains
// obligation: guarantee.TimeNeverDecreases
#[test]
fn a_tick_with_a_stepping_clock_uses_one_held_time_for_all_decays() {
    let mut settings = config();
    settings.lease_ttl = Duration::from_millis(100);
    settings.superseded_ttl = Duration::from_millis(3);
    settings.dead_letter_ttl = Duration::from_millis(5);
    let clock = SteppingClock(Arc::new(AtomicU64::new(91)));
    let mut queue = Queue::new(settings, clock, CountingLeaseIds::default()).unwrap();
    let publish = |pocket: &str, key: &str, rank| {
        Publication::new(
            PocketKey::new(pocket),
            RecordKey::new(key),
            Version::new(Rank::new(rank), Payload::from(key.as_bytes()), None),
        )
    };
    let pull_and_nack = |queue: &mut SteppingQueue, who: &str, pocket: &str| {
        let PullOutcome::Batch { lease, .. } = queue.pull(&consumer(who), 10).unwrap() else {
            panic!("expected a batch")
        };
        let (pk, rk) = (PocketKey::new(pocket), RecordKey::new("k"));
        queue.nack(&consumer(who), lease, &pk, &rk).unwrap();
        lease
    };
    queue.publish(publish("d1", "k", 1)).unwrap();
    let l1 = pull_and_nack(&mut queue, "c1", "d1"); // reads 91, 92
    queue.publish(publish("d2", "k", 1)).unwrap();
    let l2 = pull_and_nack(&mut queue, "c2", "d2"); // reads 93, 94
    queue.release(&consumer("c1"), l1).unwrap(); // read 95 -> dead letter d1 expires at 100
    queue.release(&consumer("c2"), l2).unwrap(); // read 96 -> dead letter d2 expires at 101
    queue.publish(publish("s", "k1", 2)).unwrap();
    queue.publish(publish("s", "k1", 1)).unwrap(); // read 97 -> superseded k1 expires at 100
    queue.publish(publish("s", "k2", 2)).unwrap();
    queue.publish(publish("s", "k2", 1)).unwrap(); // read 98 -> superseded k2 expires at 101

    assert!(queue.tick().is_empty()); // read 99 -> latest = 99
    let report = queue.tick(); // read 100 -> latest = 100 (a second read would read 101)
    assert_eq!(report.lapsed.len(), 0);
    assert_eq!(
        (report.decayed_superseded, report.decayed_dead_letters),
        (1, 1),
        "only the entries due at 100 decay"
    );
    let snapshot = queue.snapshot();
    assert_eq!(snapshot.latest, Timestamp::from_millis(100));
    assert_eq!(snapshot.superseded.len(), 1);
    assert_eq!(snapshot.superseded[0].key.as_str(), "k2");
    assert_eq!(
        snapshot.superseded[0].expires_at,
        Timestamp::from_millis(101)
    );
    assert_eq!(snapshot.dead_letters.len(), 1);
    assert_eq!(snapshot.dead_letters[0].pocket_key.as_str(), "d2");
    assert_eq!(
        snapshot.dead_letters[0].expires_at,
        Timestamp::from_millis(101)
    );
}

fn setup_shed_and_dead_letter_trace_fixture() -> (Fixture, [libpachinko::TraceContext; 6]) {
    use crate::fixture::{LEASE_TTL, trace_ctx, version};

    let ctxs = [
        trace_ctx(
            "00-11111111111111111111111111111111-0000000000000001-01",
            Some("src=queued"),
        ),
        trace_ctx(
            "00-22222222222222222222222222222222-0000000000000002-01",
            Some("src=stale"),
        ),
        trace_ctx(
            "00-33333333333333333333333333333333-0000000000000003-01",
            Some("src=deferred"),
        ),
        trace_ctx(
            "00-44444444444444444444444444444444-0000000000000004-01",
            Some("src=unsettled-rel"),
        ),
        trace_ctx(
            "00-55555555555555555555555555555555-0000000000000005-01",
            Some("src=unsettled-lap"),
        ),
        trace_ctx(
            "00-66666666666666666666666666666666-0000000000000006-01",
            Some("src=dead-letter"),
        ),
    ];
    let mut fixture = Fixture::new();
    for (pk, key, rank, body, ctx) in [
        ("s", "q", 1, "q1", Some(ctxs[0].clone())),
        ("s", "q", 2, "q2", None),
        ("s", "q", 1, "stale", Some(ctxs[1].clone())),
        ("r", "rel", 1, "rel1", Some(ctxs[3].clone())),
        ("r", "dl", 1, "dl1", Some(ctxs[5].clone())),
        ("l", "lap", 1, "lap1", Some(ctxs[4].clone())),
    ] {
        fixture
            .publish_version(pk, key, version(rank, body, ctx))
            .unwrap();
    }
    fixture.pull("c1", 10);
    let lease_r = fixture.pull("c2", 10).lease;
    fixture.pull("c3", 10);
    fixture
        .publish_version("r", "rel", version(2, "rel2", Some(ctxs[2].clone())))
        .unwrap();
    fixture
        .publish_version("r", "rel", version(3, "rel3", None))
        .unwrap();
    fixture.nack("c2", lease_r, "r", "dl").unwrap();
    fixture.release("c2", lease_r).unwrap();
    fixture
        .publish_version("l", "lap", version(2, "lap2", None))
        .unwrap();
    fixture.advance(millis(LEASE_TTL));
    fixture.tick();
    (fixture, ctxs)
}

// scenario: S127
#[test]
fn shed_and_dead_letter_entries_retain_trace_context_until_decay() {
    let (mut fixture, [queued, stale, def_b, rel, lap, dl]) =
        setup_shed_and_dead_letter_trace_fixture();

    let snap = fixture.snapshot();
    let shed: Vec<_> = snap
        .superseded
        .iter()
        .map(|s| (s.key.as_str(), s.reason, s.version.trace_context.clone()))
        .collect();
    assert_eq!(
        shed,
        [
            ("q", ShedReason::Superseded, Some(queued)),
            ("q", ShedReason::Stale, Some(stale)),
            ("rel", ShedReason::Superseded, Some(def_b)),
            ("rel", ShedReason::Superseded, Some(rel)),
            ("lap", ShedReason::Superseded, Some(lap)),
        ]
    );
    assert_eq!(snap.dead_letters.len(), 1);
    assert_eq!(snap.dead_letters[0].version.trace_context, Some(dl));

    for (at, shed_left, letters_left) in [
        (4_999, 5, 1),
        (5_000, 1, 1),
        (5_999, 1, 1),
        (6_000, 0, 1),
        (6_999, 0, 1),
        (7_000, 0, 0),
    ] {
        fixture.at(at);
        fixture.tick();
        let after = fixture.snapshot();
        assert_eq!(after.superseded, snap.superseded[5 - shed_left..]);
        assert_eq!(after.dead_letters, snap.dead_letters[1 - letters_left..]);
    }
}
