//! The real clock.

use std::time::{Instant, SystemTime};

use libpachinko::{Clock, Timestamp, earliest_timestamp};

/// The service's clock: the wall time when it started, and the time that has passed since.
///
/// It never goes back, and it does not follow the machine's clock when someone sets that
/// (decision 0026).
///
/// ```
/// use libpachinko::Clock;
///
/// let clock = pachinko::SystemClock::start()?;
/// let first = clock.now();
/// assert!(first <= clock.now());
/// # Ok::<(), pachinko::ClockError>(())
/// ```
#[derive(Clone, Copy, Debug)]
pub struct SystemClock {
    wall_time: Timestamp,
    started: Instant,
}

impl SystemClock {
    /// Starts the clock. It reads the wall time only here.
    ///
    /// # Errors
    ///
    /// [`ClockError::BeforeUnixEpoch`] if the wall time is before 1970.
    ///
    /// ```
    /// assert!(pachinko::SystemClock::start().is_ok());
    /// ```
    pub fn start() -> Result<Self, ClockError> {
        Self::start_at(SystemTime::now())
    }

    fn start_at(wall_time: SystemTime) -> Result<Self, ClockError> {
        let started = Instant::now();
        let since_1970 = wall_time.duration_since(SystemTime::UNIX_EPOCH);
        let since_1970 = since_1970.map_err(|_| ClockError::BeforeUnixEpoch)?;
        let wall_time = earliest_timestamp().saturating_add(since_1970);
        Ok(Self { wall_time, started })
    }
}

impl Clock for SystemClock {
    fn now(&self) -> Timestamp {
        self.wall_time.saturating_add(self.started.elapsed())
    }
}

/// Why the clock did not start.
///
/// ```
/// let text = pachinko::ClockError::BeforeUnixEpoch.to_string();
/// assert_eq!(text, "the machine's clock is before 1970-01-01 00:00 UTC");
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ClockError {
    /// The machine's clock is before 1970.
    #[error("the machine's clock is before 1970-01-01 00:00 UTC")]
    BeforeUnixEpoch,
}

#[cfg(test)]
mod tests {
    use std::time::{Duration, SystemTime};

    use libpachinko::Clock;

    use super::{ClockError, SystemClock};

    #[test]
    fn it_adds_the_time_that_passes_to_the_wall_time_at_its_start() -> Result<(), ClockError> {
        let clock = SystemClock::start_at(SystemTime::UNIX_EPOCH + Duration::from_hours(1))?;
        std::thread::sleep(Duration::from_millis(5));
        let now = clock.now().as_unix_millis();
        // A busy machine can wake the test up much later.
        assert!((3_600_005..7_200_000).contains(&now), "{now}");
        Ok(())
    }

    #[test]
    fn it_starts_at_the_wall_time() -> Result<(), ClockError> {
        let clock = SystemClock::start()?;
        let now = SystemTime::UNIX_EPOCH + Duration::from_millis(clock.now().as_unix_millis());
        // An hour either way: someone can set the machine's clock while this runs.
        let an_hour_ago = SystemTime::now() - Duration::from_hours(1);
        assert!((an_hour_ago..an_hour_ago + Duration::from_hours(2)).contains(&now));
        Ok(())
    }

    #[test]
    fn it_does_not_start_before_1970() {
        let started = SystemClock::start_at(SystemTime::UNIX_EPOCH - Duration::from_millis(1));
        assert_eq!(started.map(|_| ()), Err(ClockError::BeforeUnixEpoch));
    }
}
