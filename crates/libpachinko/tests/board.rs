//! The calls of a board: what each answers, and what it leaves behind.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::time::Duration;

use libpachinko::{
    Board, Clock, Config, ConfigBound, ConfigError, Discard, FakeClock, Payload, PublishOutcome,
    Refusal, ShedReason, Timestamp, TraceContext, earliest_timestamp,
};

/// A clock that no one may read.
#[derive(Clone, Debug)]
struct Unread;

impl Clock for Unread {
    #[expect(clippy::panic, reason = "a test must fail if this is read")]
    fn now(&self) -> Timestamp {
        panic!("the clock was read")
    }
}

const fn at(millis: u64) -> Timestamp {
    Timestamp::from_unix_millis(millis)
}

fn bytes(text: &str) -> Payload {
    Payload::new(text.as_bytes().to_vec(), None)
}

fn start<C: Clock>(clock: C) -> Result<Board<C>, ConfigError> {
    Board::start(Config::default(), clock)
}

/// Every discard of a board with this time to live, after one publish that sheds at 1,000.
fn deadline(discard_ttl: Duration) -> Result<Vec<(Timestamp, Timestamp)>, ConfigError> {
    let mut config = Config::default();
    config.discard_ttl = discard_ttl;
    let clock = FakeClock::new();
    clock.set(at(1_000));
    let mut board = Board::start(config, clock)?;
    for rank in [1, 0] {
        assert!(board.publish("p", "k", rank, bytes("")).is_ok());
    }
    Ok(times(&board))
}

fn times<C: Clock>(board: &Board<C>) -> Vec<(Timestamp, Timestamp)> {
    let times = board.discards().map(|it| (it.shed_at, it.expires_at));
    times.collect()
}

#[test]
fn the_defaults_are_those_of_the_specification() {
    let config = Config::default();
    assert_eq!(config.lease_ttl, Duration::from_mins(5));
    assert_eq!(config.max_consecutive_expiries, 3);
    assert_eq!(config.max_pull_batch, 100);
    assert_eq!(config.discard_ttl, Duration::from_hours(12));
    assert_eq!(config.dead_letter_ttl, Duration::from_hours(12));
}

#[test]
fn a_config_at_its_bounds_starts_and_reads_no_clock() -> Result<(), ConfigError> {
    let mut config = Config::default();
    config.max_consecutive_expiries = 1;
    config.max_pull_batch = 1;
    config.lease_ttl = Duration::ZERO;
    config.discard_ttl = Duration::ZERO;
    config.dead_letter_ttl = Duration::ZERO;
    let board = Board::start(config, Unread)?;
    assert_eq!(board.latest(), earliest_timestamp());
    assert_eq!(board.discards().count(), 0);
    Ok(())
}

#[test]
fn a_refused_start_lists_every_broken_bound_in_declared_order() {
    use ConfigBound::{ExpiryLimitPositive, PullBatchPositive};
    for (expiries, batch, broken) in [
        (0, 1, vec![ExpiryLimitPositive]),
        (1, 0, vec![PullBatchPositive]),
        (i64::MIN, -1, vec![ExpiryLimitPositive, PullBatchPositive]),
    ] {
        let mut config = Config::default();
        config.max_consecutive_expiries = expiries;
        config.max_pull_batch = batch;
        let refused = Board::start(config, Unread).map(|_| ());
        let broken_bounds = broken;
        assert_eq!(refused, Err(ConfigError::ConfigRefused { broken_bounds }));
    }
}

#[test]
fn a_publish_has_four_outcomes_and_keeps_the_loser() -> Result<(), ConfigError> {
    let clock = FakeClock::new();
    let mut board = start(clock.clone())?;
    let trace_context = TraceContext::new("parent".to_owned(), Some("state".to_owned()));
    let first = Payload::new(b"v2".to_vec(), Some(trace_context));
    let created = board.publish("p", "k", 2, first.clone());
    assert_eq!(created, Ok(PublishOutcome::Created));
    let new_key = board.publish("p", "other", 2, bytes("other"));
    assert_eq!(new_key, Ok(PublishOutcome::NewKey));
    assert_eq!(board.discards().count(), 0);

    clock.set(at(7));
    let superseded = board.publish("p", "k", 5, bytes("v5"));
    assert_eq!(superseded, Ok(PublishOutcome::Superseded));
    let stale = board.publish("p", "k", 1, bytes("v1"));
    assert_eq!(stale, Ok(PublishOutcome::Stale));
    let superseded = board.publish("p", "k", 6, bytes("v6"));
    assert_eq!(superseded, Ok(PublishOutcome::Superseded));

    let discards: Vec<&Discard> = board.discards().collect();
    for discard in &discards {
        assert_eq!(
            (discard.pocket_key.as_str(), discard.key.as_str()),
            ("p", "k")
        );
    }
    let shown: Vec<_> = discards.iter().map(|it| (it.rank, it.reason)).collect();
    let expected = [
        (2, ShedReason::Superseded),
        (1, ShedReason::Stale),
        (5, ShedReason::Superseded),
    ];
    assert_eq!(shown, expected);
    // The trace context stays with its version, and no other version takes it.
    let payloads: Vec<_> = discards.iter().map(|it| it.payload.clone()).collect();
    assert_eq!(payloads, [first, bytes("v1"), bytes("v5")]);
    Ok(())
}

#[test]
fn a_stamp_is_the_reading_or_the_latest_time_if_that_is_later() -> Result<(), ConfigError> {
    let clock = FakeClock::new();
    let mut board = start(clock.clone())?;
    assert!(board.publish("p", "k", 0, bytes("")).is_ok());
    for (rank, reading, stamp) in [(1, 30, 30), (2, 20, 30), (3, 40, 40)] {
        clock.set(at(reading));
        assert!(board.publish("p", "k", rank, bytes("")).is_ok());
        assert_eq!(board.latest(), at(stamp));
        assert_eq!(times(&board).last().map(|it| it.0), Some(at(stamp)));
    }
    Ok(())
}

#[test]
fn a_publish_that_sheds_nothing_leaves_the_latest_time() -> Result<(), ConfigError> {
    let clock = FakeClock::new();
    let mut board = start(clock.clone())?;
    assert!(board.publish("p", "k", 1, bytes("")).is_ok());
    clock.set(at(30));
    assert!(board.publish("p", "k", 2, bytes("")).is_ok());
    clock.set(at(50));
    let created = board.publish("q", "k", 1, bytes(""));
    assert_eq!(created, Ok(PublishOutcome::Created));
    let new_key = board.publish("p", "new", 1, bytes(""));
    assert_eq!(new_key, Ok(PublishOutcome::NewKey));
    let refused = board.publish("p", "k", 2, bytes(""));
    assert_eq!(refused, Err(Refusal::EqualRank));
    assert!(board.publish("", "k", 3, bytes("")).is_err());
    assert_eq!((board.latest(), board.discards().count()), (at(30), 1));
    Ok(())
}

#[test]
fn only_a_shed_version_reads_the_clock() -> Result<(), ConfigError> {
    let mut board = start(Unread)?;
    let created = board.publish("p", "k", 1, bytes(""));
    assert_eq!(created, Ok(PublishOutcome::Created));
    let new_key = board.publish("p", "new", 1, bytes(""));
    assert_eq!(new_key, Ok(PublishOutcome::NewKey));
    let refused = board.publish("p", "a/b", 1, bytes(""));
    assert!(matches!(refused, Err(Refusal::InvalidRecordName(_))));
    Ok(())
}

#[test]
fn a_discard_expires_its_ttl_after_it_was_shed() -> Result<(), ConfigError> {
    let hour = Duration::from_hours(1);
    assert_eq!(deadline(hour)?, [(at(1_000), at(3_601_000))]);
    assert_eq!(deadline(Duration::ZERO)?, [(at(1_000), at(1_000))]);
    let less_than_a_millisecond = Duration::from_micros(999);
    assert_eq!(deadline(less_than_a_millisecond)?, [(at(1_000), at(1_000))]);
    assert_eq!(deadline(Duration::MAX)?, [(at(1_000), at(u64::MAX))]);
    Ok(())
}

#[test]
fn discards_keep_the_order_they_were_made_in() -> Result<(), ConfigError> {
    // "q" comes before "p" here, so the order is not that of the keys. Every stamp is the same.
    let mut board = start(FakeClock::new())?;
    for (pocket_key, rank) in [("q", 5), ("p", 5), ("q", 4), ("p", 3), ("q", 2), ("p", 6)] {
        assert!(board.publish(pocket_key, "k", rank, bytes("")).is_ok());
    }
    let discards = board.discards().map(|it| (it.pocket_key.as_str(), it.rank));
    let discards: Vec<_> = discards.collect();
    assert_eq!(discards, [("q", 4), ("p", 3), ("q", 2), ("p", 5)]);
    Ok(())
}

#[test]
fn one_record_key_in_two_pockets_is_two_records() -> Result<(), ConfigError> {
    let mut board = start(FakeClock::new())?;
    for pocket_key in ["p", "q"] {
        let created = board.publish(pocket_key, "k", 1, bytes(""));
        assert_eq!(created, Ok(PublishOutcome::Created));
    }
    let superseded = board.publish("p", "k", 9, bytes(""));
    assert_eq!(superseded, Ok(PublishOutcome::Superseded));
    let superseded = board.publish("q", "k", 2, bytes(""));
    assert_eq!(superseded, Ok(PublishOutcome::Superseded));
    Ok(())
}

#[test]
fn nothing_normalises_a_record_key() -> Result<(), ConfigError> {
    // Both show as "é": one character of two bytes, or an "e" and an accent.
    let (composed, decomposed) = ("\u{e9}", "e\u{301}");
    let mut board = start(FakeClock::new())?;
    let created = board.publish("p", composed, 1, bytes(""));
    assert_eq!(created, Ok(PublishOutcome::Created));
    let new_key = board.publish("p", decomposed, 1, bytes(""));
    assert_eq!(new_key, Ok(PublishOutcome::NewKey));
    for key in [composed, decomposed] {
        assert!(board.publish("p", key, 2, bytes("")).is_ok());
    }
    let keys: Vec<_> = board.discards().map(|it| it.key.as_str()).collect();
    assert_eq!(keys, [composed, decomposed]);
    Ok(())
}

#[test]
fn ranks_are_compared_as_signed_64_bit_integers() -> Result<(), ConfigError> {
    let mut board = start(FakeClock::new())?;
    // The last two are equal as floats.
    let ranks = [
        i64::MIN,
        -1,
        0,
        9_007_199_254_740_992,
        9_007_199_254_740_993,
        i64::MAX,
    ];
    for rank in ranks {
        assert!(board.publish("p", "k", rank, bytes("")).is_ok());
        let again = board.publish("p", "k", rank, bytes(""));
        assert_eq!(again, Err(Refusal::EqualRank));
    }
    let discards: Vec<_> = board.discards().map(|it| it.rank).collect();
    assert_eq!(discards, ranks[..5]);
    Ok(())
}

#[test]
fn a_payload_keeps_every_byte() -> Result<(), ConfigError> {
    let mut board = start(FakeClock::new())?;
    let every_byte: Vec<u8> = (0..=u8::MAX).collect();
    let payload = Payload::new(every_byte.clone(), None);
    assert!(board.publish("p", "k", 1, payload).is_ok());
    assert!(board.publish("p", "k", 2, bytes("")).is_ok());
    let kept: Vec<_> = board
        .discards()
        .map(|it| it.payload.bytes.clone())
        .collect();
    assert_eq!(kept, [every_byte]);
    Ok(())
}

#[test]
fn a_clone_is_a_board_of_its_own_on_the_same_clock() -> Result<(), ConfigError> {
    let clock = FakeClock::new();
    let mut board = start(clock.clone())?;
    assert!(board.publish("p", "k", 1, bytes("")).is_ok());
    let mut fork = board.clone();
    clock.set(at(30));
    assert!(fork.publish("p", "k", 2, bytes("")).is_ok());
    assert_eq!((fork.latest(), fork.discards().count()), (at(30), 1));
    assert_eq!((board.latest(), board.discards().count()), (at(0), 0));
    // The board still has rank 1, so rank 2 is new to it.
    let superseded = board.publish("p", "k", 2, bytes(""));
    assert_eq!(superseded, Ok(PublishOutcome::Superseded));
    assert_eq!(board.latest(), at(30));
    Ok(())
}
