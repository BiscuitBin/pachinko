//! The specification's `config` block and the bounds a start checks.

/// The five figures a deployment sets. They are signed so that a value below its bound can be
/// written down, and refused by name.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Config {
    pub(crate) lease_ttl_ms: i64,
    pub(crate) max_consecutive_expiries: i64,
    pub(crate) max_pull_batch: i64,
    pub(crate) superseded_ttl_ms: i64,
    pub(crate) dead_letter_ttl_ms: i64,
}

/// A start whose config breaks its bounds, naming every one it breaks in declared order.
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[error("invalid configuration: the config breaks {}", .0.join(", "))]
pub(crate) struct ConfigRefused(pub(crate) Vec<&'static str>);

impl Default for Config {
    fn default() -> Self {
        Self {
            lease_ttl_ms: 5 * 60 * 1000,
            max_consecutive_expiries: 3,
            max_pull_batch: 100,
            superseded_ttl_ms: 12 * 60 * 60 * 1000,
            dead_letter_ttl_ms: 12 * 60 * 60 * 1000,
        }
    }
}

impl Config {
    /// The bounds `StartDeployment` requires (`StartRefusals`).
    pub(super) fn check(self) -> Result<Self, ConfigRefused> {
        let bounds = [
            ("ExpiryLimitPositive", self.max_consecutive_expiries >= 1),
            ("PullBatchPositive", self.max_pull_batch >= 1),
            ("LeaseTtlNonNegative", self.lease_ttl_ms >= 0),
            ("SupersededTtlNonNegative", self.superseded_ttl_ms >= 0),
            ("DeadLetterTtlNonNegative", self.dead_letter_ttl_ms >= 0),
        ];
        let broken: Vec<_> = bounds
            .into_iter()
            .filter_map(|(bound, holds)| (!holds).then_some(bound))
            .collect();
        if broken.is_empty() {
            Ok(self)
        } else {
            Err(ConfigRefused(broken))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn start_refusals_lists_every_broken_bound_in_declared_order() {
        let config = Config {
            lease_ttl_ms: -1,
            max_consecutive_expiries: 0,
            max_pull_batch: 0,
            superseded_ttl_ms: -1,
            dead_letter_ttl_ms: -1,
        };
        assert_eq!(
            config.check().unwrap_err().to_string(),
            "invalid configuration: the config breaks ExpiryLimitPositive, PullBatchPositive, \
             LeaseTtlNonNegative, SupersededTtlNonNegative, DeadLetterTtlNonNegative"
        );
        let one = Config {
            max_pull_batch: 0,
            ..Config::default()
        };
        assert_eq!(
            one.check().unwrap_err(),
            ConfigRefused(vec!["PullBatchPositive"])
        );
    }

    #[test]
    fn the_least_config_the_bounds_admit_starts() {
        let config = Config {
            lease_ttl_ms: 0,
            max_consecutive_expiries: 1,
            max_pull_batch: 1,
            superseded_ttl_ms: 0,
            dead_letter_ttl_ms: 0,
        };
        assert!(config.check().is_ok());
    }
}
