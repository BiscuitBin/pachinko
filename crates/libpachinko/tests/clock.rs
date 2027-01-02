//! Times, and the clock that a caller moves.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::time::Duration;

use libpachinko::{Clock, FakeClock, Timestamp};

const fn at(millis: u64) -> Timestamp {
    Timestamp::from_unix_millis(millis)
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
    // More milliseconds than a `u64` holds. `Duration::MAX` would not show that they are cut off,
    // because its milliseconds end in the same 64 bits as `u64::MAX`.
    let length = Duration::from_secs(u64::MAX);
    assert_eq!(at(1).saturating_add(length), at(u64::MAX));
}
