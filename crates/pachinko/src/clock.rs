//! The real clock: the service's anchored monotonic [`Clock`] (decisions 0008,
//! 0019 and 0026).

use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use libpachinko::Timestamp;
use libpachinko::clock::Clock;

use crate::ServeError;

/// The service's clock, anchored once to [`SystemTime`] and driven forward by
/// [`Instant`], in milliseconds since the Unix epoch (decisions 0008, 0019 and
/// 0026).
///
/// [`SystemClock::new`] reads the wall clock once alongside [`Instant::now`] and
/// keeps both; every subsequent [`Clock::now`] adds the monotonic elapsed time to
/// that anchor, while the queue's `latest` hold stays in front of it. Its stamps
/// are calendar-shaped time, as right as the wall clock was at the anchor reading
/// and as the monotonic clock has run since, which a later correction of the
/// system clock no longer moves; `Timestamp` still counts milliseconds since the
/// Unix epoch.
///
/// Because [`Instant`] pauses across a suspend on hosts where the monotonic clock
/// does not count suspend time, "where the monotonic clock does not count a
/// suspend a lease lasts its awake time and the stamps fall behind true time by
/// the time suspended" (decision 0026, Consequences). A lease's deadline is
/// counted on this clock, so the recovery bound of decision 0019's branch A
/// ("`lease_ttl`, plus up to one sweep interval, plus the application of the tick
/// in progress and of the command the owner is applying") is counted on the
/// service's clock and not on true time.
///
/// [`SystemClock::new`] refuses a system clock that reads before the Unix epoch
/// ([`ServeError::ClockBeforeEpoch`]).
///
/// ```
/// use libpachinko::clock::Clock;
///
/// let clock = pachinko::SystemClock::new()?;
/// assert!(clock.now().as_millis() > 0);
/// # Ok::<(), pachinko::ServeError>(())
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct SystemClock {
    anchor: Timestamp,
    start: Instant,
}

impl SystemClock {
    /// Anchors the clock by reading the system time and monotonic clock once.
    ///
    /// # Errors
    ///
    /// [`ServeError::ClockBeforeEpoch`] when the system time is before the Unix
    /// epoch.
    ///
    /// ```
    /// assert!(pachinko::SystemClock::new().is_ok());
    /// ```
    pub fn new() -> Result<Self, ServeError> {
        Self::reading(SystemTime::now(), Instant::now())
    }

    /// The clock, given that the system time read `time` at monotonic instant `start`.
    fn reading(time: SystemTime, start: Instant) -> Result<Self, ServeError> {
        let anchor = since_epoch(time).ok_or(ServeError::ClockBeforeEpoch)?;
        Ok(Self { anchor, start })
    }
}

impl Clock for SystemClock {
    fn now(&self) -> Timestamp {
        at_elapsed(self.anchor, self.start.elapsed())
    }
}

/// Adds the whole milliseconds of `elapsed` to `anchor`, truncating any
/// sub-millisecond remainder toward zero and saturating at `u64::MAX`.
fn at_elapsed(anchor: Timestamp, elapsed: Duration) -> Timestamp {
    let millis = u64::try_from(elapsed.as_millis()).unwrap_or(u64::MAX);
    anchor.saturating_add_millis(millis)
}

/// `time` in milliseconds since the Unix epoch, or `None` before it. A time past
/// `u64::MAX` milliseconds saturates.
fn since_epoch(time: SystemTime) -> Option<Timestamp> {
    let elapsed = time.duration_since(UNIX_EPOCH).ok()?;
    Some(Timestamp::from_millis(
        u64::try_from(elapsed.as_millis()).unwrap_or(u64::MAX),
    ))
}

#[cfg(test)]
mod tests {
    use std::time::{Duration, Instant, UNIX_EPOCH};

    use libpachinko::Timestamp;
    use libpachinko::clock::Clock;

    use super::{SystemClock, at_elapsed, since_epoch};

    #[test]
    fn now_is_after_the_epoch_and_does_not_go_back() {
        let clock = SystemClock::new().unwrap();
        let first = clock.now();
        let second = clock.now();
        assert!(first >= clock.anchor);
        assert!(first > Timestamp::from_millis(0));
        assert!(second >= first);
    }

    #[test]
    fn at_elapsed_adds_whole_milliseconds_to_anchor_and_saturates() {
        assert_eq!(
            at_elapsed(Timestamp::from_millis(1_000), Duration::from_millis(250)),
            Timestamp::from_millis(1_250)
        );
        assert_eq!(
            at_elapsed(Timestamp::from_millis(1_000), Duration::new(0, 1_999_999)),
            Timestamp::from_millis(1_001)
        );
        assert_eq!(
            at_elapsed(
                Timestamp::from_millis(u64::MAX - 5),
                Duration::from_millis(10)
            ),
            Timestamp::from_millis(u64::MAX)
        );
        assert_eq!(
            at_elapsed(Timestamp::from_millis(10), Duration::MAX),
            Timestamp::from_millis(u64::MAX)
        );
    }

    #[test]
    fn a_time_before_the_epoch_has_no_timestamp_and_an_anchor_stands_apart_from_wall_time() {
        let before = UNIX_EPOCH.checked_sub(Duration::from_secs(1)).unwrap();
        assert_eq!(since_epoch(before), None);
        assert_eq!(
            SystemClock::reading(before, Instant::now()),
            Err(crate::ServeError::ClockBeforeEpoch)
        );
        assert_eq!(since_epoch(UNIX_EPOCH), Some(Timestamp::from_millis(0)));
        assert_eq!(
            since_epoch(UNIX_EPOCH + Duration::from_millis(1_762_500_000_123)),
            Some(Timestamp::from_millis(1_762_500_000_123))
        );

        let anchored =
            SystemClock::reading(UNIX_EPOCH + Duration::from_millis(5_000), Instant::now())
                .unwrap();
        assert_eq!(anchored.anchor, Timestamp::from_millis(5_000));
        assert!(anchored.now() >= Timestamp::from_millis(5_000));
    }

    #[test]
    fn now_adds_elapsed_monotonic_time_to_anchor() {
        let past = Instant::now()
            .checked_sub(Duration::from_secs(5))
            .expect("host uptime should exceed 5 seconds");
        let clock = SystemClock::reading(UNIX_EPOCH + Duration::from_millis(10_000), past).unwrap();
        let reading = clock.now();
        assert!(
            reading >= Timestamp::from_millis(15_000) && reading <= Timestamp::from_millis(20_000),
            "expected Clock::now to add ~5000 ms to 10000 ms anchor, got {reading:?}"
        );
    }
}
