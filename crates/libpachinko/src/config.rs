//! What a deployment sets, and the bounds that it has to keep.

use std::time::Duration;

const LEASE_TTL: Duration = Duration::from_mins(5);
const MAX_CONSECUTIVE_EXPIRIES: i64 = 3;
const MAX_PULL_BATCH: i64 = 100;
const DISCARD_TTL: Duration = Duration::from_hours(12);
const DEAD_LETTER_TTL: Duration = Duration::from_hours(12);

/// What a deployment sets. Each field starts at its default.
///
/// A length of time counts in whole milliseconds, and its part of a millisecond is dropped.
///
/// ```
/// let mut config = libpachinko::Config::default();
/// config.max_pull_batch = 10;
/// assert_eq!((config.max_pull_batch, config.max_consecutive_expiries), (10, 3));
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Config {
    /// How long a lease lasts if it is not extended. Nothing reads it yet.
    pub lease_ttl: Duration,
    /// How many leases in a row may lapse on a pocket before it parks. Nothing reads it yet.
    pub max_consecutive_expiries: i64,
    /// The most records that one pull hands out. Nothing reads it yet.
    pub max_pull_batch: i64,
    /// How long a discard is kept.
    pub discard_ttl: Duration,
    /// How long a dead letter is kept. Nothing reads it yet.
    pub dead_letter_ttl: Duration,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            lease_ttl: LEASE_TTL,
            max_consecutive_expiries: MAX_CONSECUTIVE_EXPIRIES,
            max_pull_batch: MAX_PULL_BATCH,
            discard_ttl: DISCARD_TTL,
            dead_letter_ttl: DEAD_LETTER_TTL,
        }
    }
}

impl Config {
    /// Checks the two bounds that a `Config` can break. A `Duration` is never negative.
    pub(crate) fn check(&self) -> Result<(), ConfigError> {
        let bounds = [
            (
                ConfigBound::ExpiryLimitPositive,
                self.max_consecutive_expiries,
            ),
            (ConfigBound::PullBatchPositive, self.max_pull_batch),
        ];
        let broken = bounds.into_iter().filter(|(_, limit)| *limit < 1);
        let broken_bounds: Vec<_> = broken.map(|(bound, _)| bound).collect();
        if broken_bounds.is_empty() {
            Ok(())
        } else {
            Err(ConfigError::ConfigRefused { broken_bounds })
        }
    }
}

/// A bound that a [`Config`] has to keep.
///
/// ```
/// use libpachinko::ConfigBound;
///
/// assert_ne!(ConfigBound::ExpiryLimitPositive, ConfigBound::PullBatchPositive);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum ConfigBound {
    /// `max_consecutive_expiries` is at least 1.
    ExpiryLimitPositive,
    /// `max_pull_batch` is at least 1.
    PullBatchPositive,
}

/// Why a board did not start.
///
/// ```
/// use libpachinko::{Board, Config, ConfigBound, ConfigError, FakeClock};
///
/// let mut config = Config::default();
/// config.max_pull_batch = 0;
/// let broken_bounds = match Board::start(config, FakeClock::new()) {
///     Err(ConfigError::ConfigRefused { broken_bounds }) => broken_bounds,
///     _ => Vec::new(),
/// };
/// assert_eq!(broken_bounds, [ConfigBound::PullBatchPositive]);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ConfigError {
    /// The config breaks at least one bound.
    #[error("the config breaks these bounds: {broken_bounds:?}")]
    ConfigRefused {
        /// Every bound that it breaks, in the order of [`ConfigBound`].
        broken_bounds: Vec<ConfigBound>,
    },
}
