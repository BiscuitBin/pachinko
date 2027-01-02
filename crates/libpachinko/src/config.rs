//! The settings of a deployment.

use std::time::Duration;

const LEASE_TTL: Duration = Duration::from_mins(5);
const MAX_CONSECUTIVE_EXPIRIES: i64 = 3;
const MAX_PULL_BATCH: i64 = 100;
const DISCARD_TTL: Duration = Duration::from_hours(12);
const DEAD_LETTER_TTL: Duration = Duration::from_hours(12);

/// The settings of a deployment. Change the defaults where you need to.
///
/// ```
/// let mut config = libpachinko::Config::default();
/// config.max_pull_batch = 10;
/// assert_eq!((config.max_pull_batch, config.max_consecutive_expiries), (10, 3));
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Config {
    /// How long a lease lasts if nothing extends it. Nothing reads this yet.
    pub lease_ttl: Duration,
    /// How many leases in a row lapse on a pocket before it parks. Nothing reads this yet.
    pub max_consecutive_expiries: i64,
    /// The most records that one pull hands out. Nothing reads this yet.
    pub max_pull_batch: i64,
    /// How long a discard is kept.
    pub discard_ttl: Duration,
    /// How long a dead letter is kept. Nothing reads this yet.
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
    /// Checks the limits. The lengths of time keep their bounds, because a [`Duration`] has no sign.
    pub(crate) fn check(&self) -> Result<(), ConfigError> {
        let expiries = self.max_consecutive_expiries < 1;
        let batch = self.max_pull_batch < 1;
        let broken_bounds: Vec<_> = [
            expiries.then_some(ConfigBound::ExpiryLimitPositive),
            batch.then_some(ConfigBound::PullBatchPositive),
        ]
        .into_iter()
        .flatten()
        .collect();
        if broken_bounds.is_empty() {
            return Ok(());
        }
        Err(ConfigError::ConfigRefused { broken_bounds })
    }
}

/// A bound that a [`Config`] can break.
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
///     _ => vec![],
/// };
/// assert_eq!(broken_bounds, [ConfigBound::PullBatchPositive]);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ConfigError {
    /// The config breaks a bound.
    #[error("the config breaks {broken_bounds:?}")]
    ConfigRefused {
        /// Every bound that it breaks, in the order of [`ConfigBound`].
        broken_bounds: Vec<ConfigBound>,
    },
}
