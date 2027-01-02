//! The real clock.

use std::time::{Instant, SystemTime};

use libpachinko::{Clock, Timestamp, earliest_timestamp};

/// The clock of the service: the wall time at its start, and the time that has passed since.
///
/// So it never goes back, and setting the machine's clock does not move it (decision 0026).
///
/// ```
/// use libpachinko::Clock;
/// use pachinko::SystemClock;
///
/// let clock = SystemClock::start()?;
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
    /// Starts a clock. This is the only time that it reads the wall time.
    ///
    /// # Errors
    ///
    /// [`ClockError::BeforeUnixEpoch`] if the machine's clock stands before 1970.
    ///
    /// ```
    /// assert!(pachinko::SystemClock::start().is_ok());
    /// ```
    pub fn start() -> Result<Self, ClockError> {
        Self::start_at(SystemTime::now())
    }

    fn start_at(wall_time: SystemTime) -> Result<Self, ClockError> {
        let started = Instant::now();
        let since_epoch = wall_time.duration_since(SystemTime::UNIX_EPOCH);
        let since_epoch = since_epoch.map_err(|_| ClockError::BeforeUnixEpoch)?;
        let wall_time = earliest_timestamp().saturating_add(since_epoch);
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
/// assert_eq!(text, "the machine's clock stands before 1970-01-01 00:00 UTC");
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ClockError {
    /// The machine's clock stands before 1970.
    #[error("the machine's clock stands before 1970-01-01 00:00 UTC")]
    BeforeUnixEpoch,
}

#[cfg(test)]
mod tests {
    use std::time::{Duration, SystemTime};

    use libpachinko::Clock;

    use super::{ClockError, SystemClock};

    #[test]
    fn it_goes_on_from_the_wall_time_at_its_start() -> Result<(), ClockError> {
        let wall_time = SystemTime::UNIX_EPOCH + Duration::from_secs(1_000);
        let clock = SystemClock::start_at(wall_time)?;
        std::thread::sleep(Duration::from_millis(5));
        let now = clock.now().as_unix_millis();
        // The upper limit is wide, because a busy machine can wake a test up late.
        assert!((1_000_005..1_600_000).contains(&now), "{now}");
        Ok(())
    }

    #[test]
    fn it_does_not_start_before_1970() {
        let wall_time = SystemTime::UNIX_EPOCH - Duration::from_millis(1);
        let refused = SystemClock::start_at(wall_time).map(|_| ());
        assert_eq!(refused, Err(ClockError::BeforeUnixEpoch));
    }
}
