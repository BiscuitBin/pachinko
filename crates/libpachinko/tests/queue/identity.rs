//! Identity and config: a consumer id is the caller's and nothing registers it
//! (`ConsumerIdAcceptedOnFirstUse`), so what an id never seen before is answered;
//! the defaults and the config load checks.

use std::time::Duration;

use libpachinko::clock::FakeClock;
use libpachinko::lease_ids::{CountingLeaseIds, next_uuid_v7};
use libpachinko::records::MemoryRecords;
use libpachinko::testing::PocketStatus;
use libpachinko::{
    Config, ConfigError, HeldRecord, LeaseActionError, LeaseId, LeaseStatus, Payload, PocketFate,
    PocketKey, PullOutcome, Queue, Rank, RecordKey,
};

use crate::fixture::{Fixture, LEASE_TTL, T0, config, consumer, invariants, keys};

fn build(config: Config) -> Result<Queue<MemoryRecords, FakeClock, CountingLeaseIds>, ConfigError> {
    Queue::new(config, FakeClock::default(), CountingLeaseIds::default())
}

// scenario: S001
// obligation: config-default.lease_ttl
// obligation: config-default.max_pull_batch
#[test]
fn the_default_lease_ttl_and_pull_batch_apply() {
    let queue = build(Config::default()).unwrap();
    assert_eq!(queue.config().lease_ttl, Duration::from_mins(5));
    assert_eq!(queue.config().max_pull_batch, 100);
}

// scenario: S002
// obligation: config-default.max_consecutive_expiries
// obligation: config-default.superseded_ttl
// obligation: config-default.dead_letter_ttl
#[test]
fn the_default_parking_threshold_and_decay_ttls_apply() {
    let queue = build(Config::default()).unwrap();
    assert_eq!(queue.config().max_consecutive_expiries, 3);
    assert_eq!(queue.config().superseded_ttl, Duration::from_hours(12));
    assert_eq!(queue.config().dead_letter_ttl, Duration::from_hours(12));
}

// scenario: S003
// obligation: invariant.ExpiryLimitPositive
#[test]
fn a_zero_expiry_limit_is_refused() {
    let mut config = Config::default();
    config.max_consecutive_expiries = 0;
    assert_eq!(
        build(config.clone()).err(),
        Some(ConfigError::MaxConsecutiveExpiriesZero)
    );
    config.max_consecutive_expiries = 1;
    assert!(build(config).is_ok());
}

// scenario: S004
// obligation: invariant.PullBatchPositive
#[test]
fn a_zero_pull_batch_is_refused() {
    let mut config = Config::default();
    config.max_pull_batch = 0;
    assert_eq!(
        build(config.clone()).err(),
        Some(ConfigError::MaxPullBatchZero)
    );
    config.max_pull_batch = 1;
    assert!(build(config).is_ok());
}

// scenario: S008
// obligation: guarantee.OldestFirst
#[test]
fn a_pull_batch_of_one_caps_every_pull_at_one_record() {
    let mut config = config();
    config.max_pull_batch = 1;
    let mut fixture = Fixture::with_config(config);
    for key in ["a", "b", "c"] {
        fixture.publish("pk", key, 1, key).unwrap();
    }
    assert_eq!(keys(&fixture.pull("c1", 100).records), ["a"]);
    assert_eq!(keys(&fixture.pull("c1", 2).records), ["b"]);
    assert_eq!(keys(&fixture.pull("c1", 1).records), ["c"]);
}

// scenario: S094
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
#[test]
fn a_pull_by_an_id_never_seen_before_claims_a_pocket() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 1, "a").unwrap();
    let got = fixture.try_pull("stranger", 10);
    let held = HeldRecord::new(
        RecordKey::new("a"),
        Rank::new(1),
        Payload::from(b"a".as_slice()),
    );
    let expected_lease = next_uuid_v7(T0, LeaseId::from_u128(0), 0).unwrap();
    let batch = PullOutcome::Batch {
        lease: expected_lease,
        pocket_key: PocketKey::new("pk"),
        expires_at: T0 + LEASE_TTL,
        records: vec![held],
    };
    assert_eq!(got, Ok(batch), "the first pull an id sends claims");
    let snapshot = fixture.snapshot();
    let [lease] = snapshot.leases.as_slice() else {
        panic!("one lease")
    };
    assert_eq!(
        (lease.id, lease.consumer_id.as_str(), lease.status),
        (expected_lease, "stranger", LeaseStatus::Active)
    );
    assert_eq!(fixture.pocket("pk").status, PocketStatus::Leased);
    fixture.check();
}

// The library cannot tell two callers apart, which is the point: the two are two
// calls that send one id.
// scenario: S095
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
// obligation: invariant.OneActiveLeasePerConsumer
#[test]
fn two_callers_with_one_id_share_one_lease() {
    let mut fixture = Fixture::new();
    for (pocket, key) in [("a", "a1"), ("a", "a2"), ("b", "b1")] {
        fixture.publish(pocket, key, 1, key).unwrap();
    }
    let first = fixture.try_pull("shared", 1);
    let Ok(PullOutcome::Batch {
        lease, pocket_key, ..
    }) = &first
    else {
        panic!("the first pull an id sends claims a pocket, got {first:?}")
    };
    let lease = *lease;
    assert_eq!(pocket_key.as_str(), "a");
    fixture.advance(400);
    let second = fixture.pull("shared", 1);
    let extended = T0.saturating_add_millis(400) + LEASE_TTL;
    assert_eq!(
        (second.lease, second.pocket_key.as_str(), second.expires_at),
        (lease, "a", extended),
        "the second caller is handed its batch under the first's lease and extends it"
    );
    assert_eq!(keys(&second.records), ["a2"]);
    assert_eq!(fixture.order(), ["b"], "the second caller claimed nothing");
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.leases.len(), 1);
    invariants::one_active_lease_per_consumer(&snapshot);
    assert_eq!(
        fixture.ack("shared", lease, "a1"),
        Ok(extended),
        "either caller acks what the other was handed"
    );
    let (fate, ended_id) = fixture.release("shared", lease).unwrap();
    assert_eq!((fate, ended_id), (PocketFate::Queued, lease));
    assert_eq!(fixture.lease_view("shared"), None);
    let ended = LeaseActionError::LeaseNotActive(lease);
    fixture.refused(&ended, |f| f.renew("shared", lease));
    fixture.check();
}

// scenario: S096
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
// obligation: surface-exposure.Consuming
#[test]
fn the_lease_read_by_an_id_never_seen_before_answers_no_lease() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 1, "a").unwrap();
    fixture.pull("c1", 10);
    assert_eq!(fixture.queue.lease_view(&consumer("stranger")), None);
}

// scenario: S097
// obligation: guarantee.ConsumerIdAcceptedOnFirstUse
// obligation: guarantee.ActionsNameTheirLease
#[test]
fn each_lease_action_by_an_id_never_seen_before_is_answered_by_the_lease_refusals() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "k", 1, "v").unwrap();
    let theirs = fixture.pull("c1", 10).lease;
    let never = LeaseId::from_u128(42);
    let before = fixture.snapshot();
    let mut answers = Vec::new();
    for lease in [never, theirs] {
        answers.push(("ack", fixture.ack("stranger", lease, "k").err()));
        answers.push(("nack", fixture.nack("stranger", lease, "k").err()));
        answers.push(("renew", fixture.renew("stranger", lease).err()));
        answers.push(("release", fixture.release("stranger", lease).err()));
    }
    let refused = |refusal: &LeaseActionError| {
        ["ack", "nack", "renew", "release"].map(|action| (action, Some(refusal.clone())))
    };
    let expected = [
        refused(&LeaseActionError::LeaseNotActive(never)),
        refused(&LeaseActionError::LeaseNotYours(theirs)),
    ]
    .concat();
    assert_eq!(answers, expected);
    assert_eq!(
        fixture.snapshot(),
        before,
        "a refused action changed the queue"
    );
}
