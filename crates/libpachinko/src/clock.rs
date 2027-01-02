//! Times, and the clock that a board reads them from.
//!
//! A time is a whole number of milliseconds, without a sign, since 1970-01-01 00:00 UTC. That is how
//! a `UUIDv7` has it. A length of time is a [`Duration`], and loses its part of a millisecond when it
//! is added to a time.

use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

/// A time, in whole milliseconds since 1970-01-01 00:00 UTC.
///
/// ```
/// use libpachinko::Timestamp;
///
/// assert!(Timestamp::from_unix_millis(1) < Timestamp::from_unix_millis(2));
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Timestamp(u64);

impl Timestamp {
    /// Makes a time from its milliseconds since 1970-01-01 00:00 UTC.
    ///
    /// ```
    /// assert_eq!(libpachinko::Timestamp::from_unix_millis(7).as_unix_millis(), 7);
    /// ```
    #[must_use]
    pub const fn from_unix_millis(millis: u64) -> Self {
        Self(millis)
    }

    /// Returns the milliseconds since 1970-01-01 00:00 UTC.
    ///
    /// ```
    /// assert_eq!(libpachinko::earliest_timestamp().as_unix_millis(), 0);
    /// ```
    #[must_use]
    pub const fn as_unix_millis(self) -> u64 {
        self.0
    }

    /// Returns the time `length` later, or the largest time if that one does not fit.
    ///
    /// ```
    /// use std::time::Duration;
    ///
    /// let time = libpachinko::Timestamp::from_unix_millis(7);
    /// assert_eq!(time.saturating_add(Duration::from_micros(1_999)).as_unix_millis(), 8);
    /// assert_eq!(time.saturating_add(Duration::MAX).as_unix_millis(), u64::MAX);
    /// ```
    #[must_use]
    pub fn saturating_add(self, length: Duration) -> Self {
        let millis = u64::try_from(length.as_millis()).unwrap_or(u64::MAX);
        Self(self.0.saturating_add(millis))
    }
}

/// Returns 1970-01-01 00:00 UTC. No clock reads an earlier time.
///
/// ```
/// assert_eq!(libpachinko::earliest_timestamp().as_unix_millis(), 0);
/// ```
#[must_use]
pub const fn earliest_timestamp() -> Timestamp {
    Timestamp(0)
}

/// What a board reads the time from.
///
/// ```
/// use libpachinko::{Clock, Timestamp};
///
/// struct Noon;
///
/// impl Clock for Noon {
///     fn now(&self) -> Timestamp {
///         Timestamp::from_unix_millis(43_200_000)
///     }
/// }
///
/// assert_eq!(Noon.now().as_unix_millis(), 43_200_000);
/// ```
pub trait Clock {
    /// Returns the time. It can be earlier than the one before. A clock that panics is a defect.
    ///
    /// ```
    /// use libpachinko::{Clock, FakeClock, earliest_timestamp};
    ///
    /// assert_eq!(FakeClock::new().now(), earliest_timestamp());
    /// ```
    fn now(&self) -> Timestamp;
}

/// A clock that stands still until someone moves it. A clone is the same clock.
///
/// ```
/// use std::time::Duration;
///
/// use libpachinko::{Clock, FakeClock};
///
/// let clock = FakeClock::new();
/// let same = clock.clone();
/// clock.advance(Duration::from_secs(1));
/// assert_eq!(same.now().as_unix_millis(), 1_000);
/// ```
#[derive(Clone, Debug, Default)]
pub struct FakeClock {
    millis: Arc<AtomicU64>,
}

impl FakeClock {
    /// Makes a clock that stands at [`earliest_timestamp`].
    ///
    /// ```
    /// use libpachinko::{Clock, FakeClock, earliest_timestamp};
    ///
    /// assert_eq!(FakeClock::new().now(), earliest_timestamp());
    /// ```
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Moves the clock forward by `length`, as far as the largest time.
    ///
    /// ```
    /// use std::time::Duration;
    ///
    /// use libpachinko::{Clock, FakeClock};
    ///
    /// let clock = FakeClock::new();
    /// clock.advance(Duration::from_millis(7));
    /// assert_eq!(clock.now().as_unix_millis(), 7);
    /// ```
    pub fn advance(&self, length: Duration) {
        let later = |millis| Timestamp(millis).saturating_add(length).0;
        self.millis
            .update(Ordering::Relaxed, Ordering::Relaxed, later);
    }

    /// Moves the clock to `time`, forward or back.
    ///
    /// ```
    /// use libpachinko::{Clock, FakeClock, Timestamp};
    ///
    /// let clock = FakeClock::new();
    /// clock.set(Timestamp::from_unix_millis(7));
    /// assert_eq!(clock.now().as_unix_millis(), 7);
    /// ```
    pub fn set(&self, time: Timestamp) {
        self.millis.store(time.0, Ordering::Relaxed);
    }
}

impl Clock for FakeClock {
    fn now(&self) -> Timestamp {
        Timestamp(self.millis.load(Ordering::Relaxed))
    }
}
