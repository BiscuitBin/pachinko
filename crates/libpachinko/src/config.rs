//! The specification's `config` block: five values a deployment sets, with the
//! specification's defaults, checked once at start against `StartDeployment`'s
//! five bounds.

use std::time::Duration;

use crate::error::{ConfigBound, ConfigError, ConfigViolations};

/// The deployment's configuration.
///
/// [`Config::default`] is the specification's five defaults, which decision 0019
/// confirms for the MVP. The fields are public so a deployment changes the ones it
/// sets; [`Config::check`], which [`Queue::new`](crate::Queue::new) calls,
/// refuses what `ExpiryLimitPositive` and `PullBatchPositive` exclude and reports
/// every broken bound in declared order. `LeaseTtlNonNegative`,
/// `SupersededTtlNonNegative` and `DeadLetterTtlNonNegative` hold by type on
/// [`Config`], since a [`Duration`] is never negative, and negative limits are
/// excluded by `u32` as well. Boundaries that parse signed inputs (such as the
/// `pachinko` service's CLI flags) construct a [`Config`] through
/// [`ConfigBuilder`] so well-formed negative values go through the same
/// `StartDeployment` refusal (`ConfigRefused`).
///
/// ```
/// use std::time::Duration;
/// use libpachinko::Config;
///
/// let config = Config::default();
/// assert_eq!(config.lease_ttl, Duration::from_secs(5 * 60));
/// assert_eq!(config.max_consecutive_expiries, 3);
/// assert_eq!(config.max_pull_batch, 100);
/// assert_eq!(config.superseded_ttl, Duration::from_secs(12 * 60 * 60));
/// assert_eq!(config.dead_letter_ttl, Duration::from_secs(12 * 60 * 60));
/// assert_eq!(config.check(), Ok(()));
/// ```
///
/// A TTL is a [`Duration`], which is never negative:
///
/// ```
/// // obligation: invariant.LeaseTtlNonNegative
/// // obligation: invariant.SupersededTtlNonNegative
/// // obligation: invariant.DeadLetterTtlNonNegative
/// use std::time::Duration;
/// let config = libpachinko::Config::default();
/// let ttls: [Duration; 3] = [config.lease_ttl, config.superseded_ttl, config.dead_letter_ttl];
/// assert!(ttls.iter().all(|ttl| *ttl >= Duration::ZERO));
/// ```
///
/// A negative TTL does not compile, for each of the three:
///
/// ```compile_fail,E0600
/// // scenario: S005
/// // obligation: invariant.LeaseTtlNonNegative
/// // obligation: rule-failure.StartDeployment.4
/// let mut config = libpachinko::Config::default();
/// config.lease_ttl = -config.lease_ttl;
/// ```
///
/// ```compile_fail,E0600
/// // obligation: invariant.SupersededTtlNonNegative
/// // obligation: rule-failure.StartDeployment.5
/// let mut config = libpachinko::Config::default();
/// config.superseded_ttl = -config.superseded_ttl;
/// ```
///
/// ```compile_fail,E0600
/// // obligation: invariant.DeadLetterTtlNonNegative
/// // obligation: rule-failure.StartDeployment.6
/// let mut config = libpachinko::Config::default();
/// config.dead_letter_ttl = -config.dead_letter_ttl;
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Config {
    /// How long a lease lasts after its claim or its consumer's last pull, ack, nack
    /// or renewal. Zero is admitted.
    pub lease_ttl: Duration,
    /// How many lease expiries, with no ack, nack, release or revive between them,
    /// park a pocket; at least 1.
    pub max_consecutive_expiries: u32,
    /// The most records one pull hands out; at least 1.
    pub max_pull_batch: u32,
    /// How long a superseded or stale payload is kept before it decays.
    pub superseded_ttl: Duration,
    /// How long a dead letter is kept before it decays.
    pub dead_letter_ttl: Duration,
}

impl Config {
    /// The specification's five defaults as a constant, shared by [`Self::default`]
    /// and [`ConfigBuilder::new`].
    const DEFAULT: Self = Self {
        lease_ttl: Duration::from_mins(5),
        max_consecutive_expiries: 3,
        max_pull_batch: 100,
        superseded_ttl: Duration::from_hours(12),
        dead_letter_ttl: Duration::from_hours(12),
    };

    /// Checks the configuration against `StartDeployment`'s five bounds, returning
    /// every broken bound in the order `docs/specs/pachinko.allium` declares them.
    ///
    /// Shares one checked construction path with [`ConfigBuilder::build`]. Because
    /// [`Duration`] and `u32` cannot be negative, a [`Config`] value can break only
    /// [`ConfigBound::ExpiryLimitPositive`] and [`ConfigBound::PullBatchPositive`].
    ///
    /// # Errors
    ///
    /// [`ConfigError::ConfigRefused`] carrying every broken bound in declared order.
    ///
    /// ```
    /// use libpachinko::{Config, ConfigBound, ConfigError};
    ///
    /// let mut config = Config::default();
    /// config.max_consecutive_expiries = 0;
    /// config.max_pull_batch = 0;
    /// let ConfigError::ConfigRefused(violations) = config.check().unwrap_err() else {
    ///     panic!();
    /// };
    /// assert_eq!(
    ///     violations.bounds(),
    ///     &[ConfigBound::ExpiryLimitPositive, ConfigBound::PullBatchPositive]
    /// );
    /// ```
    pub const fn check(&self) -> Result<(), ConfigError> {
        match ConfigBuilder::from_config(self).build() {
            Ok(_) => Ok(()),
            Err(error) => Err(error),
        }
    }
}

impl Default for Config {
    fn default() -> Self {
        Self::DEFAULT
    }
}

/// Checked construction of a [`Config`] from values that may still be negative or
/// zero, sharing `StartDeployment`'s five-bound check and declared order with
/// [`Config::check`].
///
/// Starts at [`Config::default`]. Boundaries that parse signed inputs (such as
/// `pachinko serve`'s flags) record each parsed value or negative marker here and
/// finish with [`build`](Self::build); setting a field again replaces any earlier
/// value or negative marker for that field.
///
/// ```
/// use libpachinko::{ConfigBound, ConfigBuilder, ConfigError};
///
/// let mut builder = ConfigBuilder::new();
/// builder.max_pull_batch(0);
/// builder.negative(ConfigBound::LeaseTtlNonNegative);
/// let ConfigError::ConfigRefused(violations) = builder.build().unwrap_err() else {
///     panic!();
/// };
/// assert_eq!(
///     violations.bounds(),
///     &[ConfigBound::PullBatchPositive, ConfigBound::LeaseTtlNonNegative]
/// );
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct ConfigBuilder {
    config: Config,
    negatives: u8,
}

impl ConfigBuilder {
    /// A builder starting from [`Config::default`].
    ///
    /// ```
    /// use libpachinko::{Config, ConfigBuilder};
    ///
    /// assert_eq!(ConfigBuilder::new().build(), Ok(Config::default()));
    /// ```
    #[must_use]
    pub const fn new() -> Self {
        Self::from_config(&Config::DEFAULT)
    }

    /// A builder seeded from an existing [`Config`], used by [`Config::check`] so
    /// library checks and signed-boundary construction share one path.
    const fn from_config(config: &Config) -> Self {
        Self {
            config: Config {
                lease_ttl: config.lease_ttl,
                max_consecutive_expiries: config.max_consecutive_expiries,
                max_pull_batch: config.max_pull_batch,
                superseded_ttl: config.superseded_ttl,
                dead_letter_ttl: config.dead_letter_ttl,
            },
            negatives: 0,
        }
    }

    /// Sets `lease_ttl`, clearing any earlier negative marker for it.
    ///
    /// ```
    /// use std::time::Duration;
    /// use libpachinko::ConfigBuilder;
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.lease_ttl(Duration::ZERO);
    /// assert_eq!(builder.build().unwrap().lease_ttl, Duration::ZERO);
    /// ```
    pub const fn lease_ttl(&mut self, value: Duration) {
        self.config.lease_ttl = value;
        self.negatives &= !bound_bit(ConfigBound::LeaseTtlNonNegative);
    }

    /// Sets `max_consecutive_expiries`, clearing any earlier negative marker for it.
    ///
    /// ```
    /// use libpachinko::ConfigBuilder;
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.max_consecutive_expiries(1);
    /// assert_eq!(builder.build().unwrap().max_consecutive_expiries, 1);
    /// ```
    pub const fn max_consecutive_expiries(&mut self, value: u32) {
        self.config.max_consecutive_expiries = value;
        self.negatives &= !bound_bit(ConfigBound::ExpiryLimitPositive);
    }

    /// Sets `max_pull_batch`, clearing any earlier negative marker for it.
    ///
    /// ```
    /// use libpachinko::ConfigBuilder;
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.max_pull_batch(1);
    /// assert_eq!(builder.build().unwrap().max_pull_batch, 1);
    /// ```
    pub const fn max_pull_batch(&mut self, value: u32) {
        self.config.max_pull_batch = value;
        self.negatives &= !bound_bit(ConfigBound::PullBatchPositive);
    }

    /// Sets `superseded_ttl`, clearing any earlier negative marker for it.
    ///
    /// ```
    /// use std::time::Duration;
    /// use libpachinko::ConfigBuilder;
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.superseded_ttl(Duration::ZERO);
    /// assert_eq!(builder.build().unwrap().superseded_ttl, Duration::ZERO);
    /// ```
    pub const fn superseded_ttl(&mut self, value: Duration) {
        self.config.superseded_ttl = value;
        self.negatives &= !bound_bit(ConfigBound::SupersededTtlNonNegative);
    }

    /// Sets `dead_letter_ttl`, clearing any earlier negative marker for it.
    ///
    /// ```
    /// use std::time::Duration;
    /// use libpachinko::ConfigBuilder;
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.dead_letter_ttl(Duration::ZERO);
    /// assert_eq!(builder.build().unwrap().dead_letter_ttl, Duration::ZERO);
    /// ```
    pub const fn dead_letter_ttl(&mut self, value: Duration) {
        self.config.dead_letter_ttl = value;
        self.negatives &= !bound_bit(ConfigBound::DeadLetterTtlNonNegative);
    }

    /// Records that the setting guarded by `bound` was given a negative value at a
    /// signed boundary, so [`build`](Self::build) refuses with `bound` unless a
    /// later call sets that field to a non-negative value.
    ///
    /// ```
    /// use libpachinko::{ConfigBound, ConfigBuilder, ConfigError};
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.negative(ConfigBound::DeadLetterTtlNonNegative);
    /// let ConfigError::ConfigRefused(violations) = builder.build().unwrap_err() else {
    ///     panic!();
    /// };
    /// assert_eq!(violations.bounds(), &[ConfigBound::DeadLetterTtlNonNegative]);
    /// ```
    pub const fn negative(&mut self, bound: ConfigBound) {
        self.negatives |= bound_bit(bound);
    }

    /// Whether `bound` has not been marked negative.
    const fn non_negative(&self, bound: ConfigBound) -> bool {
        self.negatives & bound_bit(bound) == 0
    }

    /// Checks all five `StartDeployment` bounds and returns the validated [`Config`].
    ///
    /// # Errors
    ///
    /// [`ConfigError::ConfigRefused`] carrying every broken bound in
    /// `docs/specs/pachinko.allium`'s declared order.
    ///
    /// ```
    /// use std::time::Duration;
    /// use libpachinko::ConfigBuilder;
    ///
    /// let mut builder = ConfigBuilder::new();
    /// builder.lease_ttl(Duration::ZERO);
    /// builder.max_consecutive_expiries(1);
    /// builder.max_pull_batch(1);
    /// builder.superseded_ttl(Duration::ZERO);
    /// builder.dead_letter_ttl(Duration::ZERO);
    /// let config = builder.build().unwrap();
    /// assert_eq!(config.check(), Ok(()));
    /// ```
    pub const fn build(self) -> Result<Config, ConfigError> {
        match check_bounds(self.bound_checks()) {
            Ok(()) => Ok(self.config),
            Err(error) => Err(error),
        }
    }

    /// Evaluates the five `StartDeployment` bounds in declared order.
    const fn bound_checks(&self) -> [(ConfigBound, bool); 5] {
        [
            (
                ConfigBound::ExpiryLimitPositive,
                self.non_negative(ConfigBound::ExpiryLimitPositive)
                    && self.config.max_consecutive_expiries >= 1,
            ),
            (
                ConfigBound::PullBatchPositive,
                self.non_negative(ConfigBound::PullBatchPositive)
                    && self.config.max_pull_batch >= 1,
            ),
            (
                ConfigBound::LeaseTtlNonNegative,
                self.non_negative(ConfigBound::LeaseTtlNonNegative),
            ),
            (
                ConfigBound::SupersededTtlNonNegative,
                self.non_negative(ConfigBound::SupersededTtlNonNegative),
            ),
            (
                ConfigBound::DeadLetterTtlNonNegative,
                self.non_negative(ConfigBound::DeadLetterTtlNonNegative),
            ),
        ]
    }
}

/// Bit position for one [`ConfigBound`] in the negative-bound mask.
const fn bound_bit(bound: ConfigBound) -> u8 {
    match bound {
        ConfigBound::ExpiryLimitPositive => 1 << 0,
        ConfigBound::PullBatchPositive => 1 << 1,
        ConfigBound::LeaseTtlNonNegative => 1 << 2,
        ConfigBound::SupersededTtlNonNegative => 1 << 3,
        ConfigBound::DeadLetterTtlNonNegative => 1 << 4,
    }
}

impl Default for ConfigBuilder {
    fn default() -> Self {
        Self::new()
    }
}

/// Checks the five `StartDeployment` bounds in `docs/specs/pachinko.allium`'s
/// declared order and builds an opaque [`ConfigViolations`] report if any fails.
const fn check_bounds(checks: [(ConfigBound, bool); 5]) -> Result<(), ConfigError> {
    let mut slots = [ConfigBound::ExpiryLimitPositive; 5];
    let mut len = 0;
    let mut index = 0;
    while index < checks.len() {
        let (bound, holds) = checks[index];
        if !holds {
            slots[len] = bound;
            len += 1;
        }
        index += 1;
    }
    if len == 0 {
        Ok(())
    } else {
        Err(ConfigError::ConfigRefused(ConfigViolations::new(
            slots, len,
        )))
    }
}

#[cfg(test)]
mod tests {
    use std::fmt::Debug;
    use std::time::Duration;

    use super::{Config, ConfigBuilder};
    use crate::error::{ConfigBound, ConfigError};

    fn assert_invariant_3<T: Clone + Debug + Send + Sync + 'static>() {}

    #[test]
    fn default_builder_and_config_agree_and_pass_const_check() {
        assert_invariant_3::<Config>();
        assert_invariant_3::<ConfigBuilder>();
        const {
            assert!(Config::DEFAULT.check().is_ok());
        }
        assert_eq!(ConfigBuilder::default().build(), Ok(Config::default()));
    }

    #[test]
    fn check_reports_one_or_both_zero_limits_in_declared_order() {
        let mut config = Config {
            max_consecutive_expiries: 0,
            ..Config::default()
        };
        let ConfigError::ConfigRefused(one) = config.check().unwrap_err();
        assert_eq!(one.bounds(), &[ConfigBound::ExpiryLimitPositive]);

        config.max_pull_batch = 0;
        let ConfigError::ConfigRefused(both) = config.check().unwrap_err();
        assert_eq!(
            both.bounds(),
            &[
                ConfigBound::ExpiryLimitPositive,
                ConfigBound::PullBatchPositive,
            ]
        );
    }

    #[test]
    fn builder_checks_every_bound_and_later_valid_values_clear_negative_markers() {
        let mut builder = ConfigBuilder::new();
        builder.negative(ConfigBound::DeadLetterTtlNonNegative);
        builder.negative(ConfigBound::SupersededTtlNonNegative);
        builder.negative(ConfigBound::LeaseTtlNonNegative);
        builder.negative(ConfigBound::PullBatchPositive);
        builder.negative(ConfigBound::ExpiryLimitPositive);
        let ConfigError::ConfigRefused(all) = builder.clone().build().unwrap_err();
        assert_eq!(
            all.bounds(),
            &[
                ConfigBound::ExpiryLimitPositive,
                ConfigBound::PullBatchPositive,
                ConfigBound::LeaseTtlNonNegative,
                ConfigBound::SupersededTtlNonNegative,
                ConfigBound::DeadLetterTtlNonNegative,
            ]
        );

        builder.lease_ttl(Duration::ZERO);
        builder.max_consecutive_expiries(1);
        builder.max_pull_batch(1);
        builder.superseded_ttl(Duration::ZERO);
        builder.dead_letter_ttl(Duration::ZERO);
        let built = builder.build().unwrap();
        assert_eq!(built.lease_ttl, Duration::ZERO);
        assert_eq!(built.max_consecutive_expiries, 1);
        assert_eq!(built.max_pull_batch, 1);
        assert_eq!(built.superseded_ttl, Duration::ZERO);
        assert_eq!(built.dead_letter_ttl, Duration::ZERO);
    }
}
