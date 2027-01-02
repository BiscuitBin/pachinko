//! Times, and the clock that a caller moves.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::time::Duration;

use libpachinko::{Clock, FakeClock, Timestamp, earliest_timestamp};

const fn at(millis: u64) -> Timestamp {
    Timestamp::from_unix_millis(millis)
}

#[test]
fn a_fake_clock_stands_at_the_earliest_time_until_it_is_moved() {
    let clock = FakeClock::new();
    assert_eq!(clock.now(), earliest_timestamp());
    assert_eq!(earliest_timestamp().as_unix_millis(), 0);
}

#[test]
fn a_fake_clock_goes_forward_and_back_for_all_who_hold_it() {
    let clock = FakeClock::new();
    let same = clock.clone();
    clock.advance(Duration::from_millis(30));
    assert_eq!(same.now(), at(30));
    same.set(at(20));
    assert_eq!(clock.now(), at(20));
}

#[test]
fn a_step_drops_its_part_of_a_millisecond() {
    let clock = FakeClock::new();
    clock.advance(Duration::from_micros(500));
    clock.advance(Duration::from_micros(500));
    assert_eq!(clock.now(), at(0));
    clock.advance(Duration::from_micros(1_999));
    assert_eq!(clock.now(), at(1));
}

#[test]
fn a_time_stops_at_the_largest_one() {
    let clock = FakeClock::new();
    clock.set(at(u64::MAX - 1));
    clock.advance(Duration::from_millis(1));
    assert_eq!(clock.now(), at(u64::MAX));
    clock.advance(Duration::from_millis(1));
    assert_eq!(clock.now(), at(u64::MAX));
    // This length has more milliseconds than a `u64` holds.
    assert_eq!(at(1).saturating_add(Duration::MAX), at(u64::MAX));
}
