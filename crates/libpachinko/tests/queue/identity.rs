//! Identity and config: a consumer id is the caller's and nothing registers it
//! (`ConsumerIdAcceptedOnFirstUse`), so what an id never seen before is answered;
//! the defaults and the config load checks.

use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

use libpachinko::clock::{Clock, FakeClock};
use libpachinko::lease_ids::{CountingLeaseIds, next_uuid_v7};
use libpachinko::records::{MemoryRecords, Position};
use libpachinko::testing::PocketStatus;
use libpachinko::{
    Config, ConfigBound, ConfigBuilder, ConfigError, HeldRecord, LeaseActionError, LeaseId,
    LeaseStatus, Payload, PocketFate, PocketKey, Publication, PublishOutcome, PullOutcome, Queue,
    Rank, RecordKey, Timestamp, Version,
};

use crate::fixture::{Fixture, LEASE_TTL, T0, config, consumer, invariants, keys};

#[derive(Clone, Debug)]
struct CountingClock {
    now: Timestamp,
    reads: Arc<AtomicUsize>,
}

impl CountingClock {
    fn new(now: Timestamp) -> (Self, Arc<AtomicUsize>) {
        let reads = Arc::new(AtomicUsize::new(0));
        let clock = Self {
            now,
            reads: Arc::clone(&reads),
        };
        (clock, reads)
    }
}

impl Clock for CountingClock {
    fn now(&self) -> Timestamp {
        self.reads.fetch_add(1, Ordering::SeqCst);
        self.now
    }
}

fn build(config: Config) -> Result<Queue<MemoryRecords, FakeClock, CountingLeaseIds>, ConfigError> {
    Queue::new(config, FakeClock::default(), CountingLeaseIds::default())
}

fn assert_refused(error: ConfigError, expected: &[ConfigBound], text: &str) {
    let ConfigError::ConfigRefused(violations) = error else {
        panic!("expected ConfigRefused, got {error:?}");
    };
    assert_eq!(violations.bounds(), expected);
    assert_eq!(error.to_string(), text);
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
// obligation: rule-failure.StartDeployment.2
// obligation: guarantee.StartRefusals
#[test]
fn a_zero_expiry_limit_is_refused() {
    let mut config = Config::default();
    config.max_consecutive_expiries = 0;
    assert_refused(
        build(config.clone()).unwrap_err(),
        &[ConfigBound::ExpiryLimitPositive],
        "the config breaks ExpiryLimitPositive",
    );
    config.max_consecutive_expiries = 1;
    assert!(build(config).is_ok());
}

// scenario: S004
// obligation: invariant.PullBatchPositive
// obligation: rule-failure.StartDeployment.3
// obligation: guarantee.StartRefusals
#[test]
fn a_zero_pull_batch_is_refused() {
    let mut config = Config::default();
    config.max_pull_batch = 0;
    assert_refused(
        build(config.clone()).unwrap_err(),
        &[ConfigBound::PullBatchPositive],
        "the config breaks PullBatchPositive",
    );
    config.max_pull_batch = 1;
    assert!(build(config).is_ok());
}

// scenario: S114
// obligation: guarantee.StartRefusals
// obligation: rule-failure.StartDeployment.2
// obligation: rule-failure.StartDeployment.3
// obligation: rule-failure.StartDeployment.4
// obligation: rule-failure.StartDeployment.5
// obligation: rule-failure.StartDeployment.6
#[test]
fn a_config_breaking_several_bounds_lists_every_broken_bound_in_order() {
    let mut both_zero = Config::default();
    both_zero.max_consecutive_expiries = 0;
    both_zero.max_pull_batch = 0;
    assert_refused(
        build(both_zero).unwrap_err(),
        &[
            ConfigBound::ExpiryLimitPositive,
            ConfigBound::PullBatchPositive,
        ],
        "the config breaks ExpiryLimitPositive, PullBatchPositive",
    );

    let mut three = ConfigBuilder::new();
    three.max_pull_batch(0);
    three.negative(ConfigBound::LeaseTtlNonNegative);
    three.negative(ConfigBound::ExpiryLimitPositive);
    assert_refused(
        three.build().unwrap_err(),
        &[
            ConfigBound::ExpiryLimitPositive,
            ConfigBound::PullBatchPositive,
            ConfigBound::LeaseTtlNonNegative,
        ],
        "the config breaks ExpiryLimitPositive, PullBatchPositive, LeaseTtlNonNegative",
    );

    let mut all_five = ConfigBuilder::new();
    all_five.negative(ConfigBound::DeadLetterTtlNonNegative);
    all_five.negative(ConfigBound::SupersededTtlNonNegative);
    all_five.negative(ConfigBound::LeaseTtlNonNegative);
    all_five.negative(ConfigBound::PullBatchPositive);
    all_five.negative(ConfigBound::ExpiryLimitPositive);
    assert_refused(
        all_five.build().unwrap_err(),
        &[
            ConfigBound::ExpiryLimitPositive,
            ConfigBound::PullBatchPositive,
            ConfigBound::LeaseTtlNonNegative,
            ConfigBound::SupersededTtlNonNegative,
            ConfigBound::DeadLetterTtlNonNegative,
        ],
        "the config breaks ExpiryLimitPositive, PullBatchPositive, \
        LeaseTtlNonNegative, SupersededTtlNonNegative, DeadLetterTtlNonNegative",
    );
}

// scenario: S113
// obligation: rule-success.StartDeployment
// obligation: rule-entity-creation.StartDeployment.1
// obligation: surface-actor.Deployment
// obligation: surface-provides.Deployment
#[test]
fn a_start_at_the_bounds_creates_the_queue_without_reading_the_clock() {
    let (clock, reads) = CountingClock::new(T0);
    let mut config = Config::default();
    config.max_consecutive_expiries = 1;
    config.max_pull_batch = 1;
    config.lease_ttl = Duration::ZERO;
    config.superseded_ttl = Duration::ZERO;
    config.dead_letter_ttl = Duration::ZERO;

    let mut queue: Queue<MemoryRecords, _, _> =
        Queue::new(config.clone(), clock, CountingLeaseIds::default()).unwrap();
    assert_eq!(reads.load(Ordering::SeqCst), 0, "start reads no clock");
    assert_eq!(queue.config(), &config);

    let snapshot = queue.snapshot();
    assert_eq!(
        (
            snapshot.next_position,
            snapshot.latest,
            snapshot.last_lease_id,
            snapshot.pockets.len(),
            snapshot.leases.len(),
            snapshot.superseded.len(),
            snapshot.dead_letters.len(),
        ),
        (
            Position::new(0),
            Timestamp::from_millis(0),
            LeaseId::from_u128(0),
            0,
            0,
            0,
            0,
        )
    );

    let publication = Publication::new(
        PocketKey::new("pk"),
        RecordKey::new("k"),
        Version::new(Rank::new(1), Payload::default(), None),
    );
    assert_eq!(queue.publish(publication), Ok(PublishOutcome::Created));
    assert_eq!(reads.load(Ordering::SeqCst), 0);
    assert_eq!(queue.snapshot().latest, Timestamp::from_millis(0));
    assert_eq!(queue.snapshot().next_position, Position::new(2));

    assert!(queue.tick().is_empty());
    assert_eq!(reads.load(Ordering::SeqCst), 1);
    assert_eq!(queue.snapshot().latest, T0);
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
        Version::new(Rank::new(1), Payload::from(b"a".as_slice()), None),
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
        fixture.ack("shared", lease, "a", "a1"),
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
        answers.push(("ack", fixture.ack("stranger", lease, "pk", "k").err()));
        answers.push(("nack", fixture.nack("stranger", lease, "pk", "k").err()));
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

fn assert_trace_context_errors() {
    use libpachinko::{TraceContext, TraceContextError};

    let empty = TraceContext::new("", None).unwrap_err();
    assert_eq!(empty, TraceContextError::EmptyTraceparent);
    assert_eq!(
        empty.to_string(),
        "trace_context.traceparent must not be empty"
    );

    let parent_long = TraceContext::new("a".repeat(129), None).unwrap_err();
    assert_eq!(
        parent_long,
        TraceContextError::TraceparentTooLong {
            bytes: 129,
            max: 128
        }
    );
    assert_eq!(
        parent_long.to_string(),
        "trace_context.traceparent is 129 bytes, exceeding the 128-byte limit"
    );

    for bad_parent in ["a\tb", "a\0b", "a\rb", "a\nb", "a\x7fb", "é"] {
        let err = TraceContext::new(bad_parent, None).unwrap_err();
        assert_eq!(err, TraceContextError::InvalidTraceparentChar);
        assert_eq!(
            err.to_string(),
            "trace_context.traceparent must contain only printable ASCII bytes (0x20-0x7E)"
        );
    }

    let state_long = TraceContext::new("ok", Some("b".repeat(513))).unwrap_err();
    assert_eq!(
        state_long,
        TraceContextError::TracestateTooLong {
            bytes: 513,
            max: 512
        }
    );
    assert_eq!(
        state_long.to_string(),
        "trace_context.tracestate is 513 bytes, exceeding the 512-byte limit"
    );

    for bad_state in ["a\0b", "a\rb", "a\nb", "a\x7fb", "é"] {
        let err = TraceContext::new("ok", Some(bad_state.to_owned())).unwrap_err();
        assert_eq!(err, TraceContextError::InvalidTracestateChar);
        assert_eq!(
            err.to_string(),
            "trace_context.tracestate must contain only printable ASCII bytes (0x20-0x7E) or horizontal tab (0x09)"
        );
    }
}

#[test]
fn trace_context_enforces_byte_and_ascii_bounds_with_stable_error_messages() {
    use libpachinko::{MAX_TRACEPARENT_BYTES, MAX_TRACESTATE_BYTES, TraceContext};

    assert_eq!(MAX_TRACEPARENT_BYTES, 128);
    assert_eq!(MAX_TRACESTATE_BYTES, 512);

    let min = TraceContext::new("a", Some(String::new())).unwrap();
    assert_eq!((min.traceparent(), min.tracestate()), ("a", Some("")));
    let full_parent = "A".repeat(MAX_TRACEPARENT_BYTES);
    let full_state = format!("\t{}", "B".repeat(MAX_TRACESTATE_BYTES - 1));
    let max = TraceContext::new(full_parent.clone(), Some(full_state.clone())).unwrap();
    assert_eq!(max.into_parts(), (full_parent, Some(full_state)));
    let space_only =
        TraceContext::new("not-a-w3c-traceparent ", Some("   \t ".to_owned())).unwrap();
    assert_eq!(space_only.tracestate(), Some("   \t "));

    assert_trace_context_errors();
}
