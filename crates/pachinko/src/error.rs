//! Why the service stopped or could not start.

use libpachinko::{ConfigError, LeaseIdError};

/// A failure of the service: a command line it does not read, a configuration the
/// library refuses, an I/O failure, a task that failed, or an effect that cannot be
/// supplied.
///
/// ```
/// use pachinko::ServeError;
///
/// let error = ServeError::Usage(String::from("unknown flag --bogus"));
/// assert_eq!(error.to_string(), "usage: unknown flag --bogus");
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ServeError {
    /// The command line is not one the binary reads; the text says why.
    ///
    /// ```
    /// let error = pachinko::ServeError::Usage(String::from("x"));
    /// assert_eq!(error.to_string(), "usage: x");
    /// ```
    #[error("usage: {0}")]
    Usage(String),
    /// The flags set a configuration the library's config check refuses.
    ///
    /// ```
    /// use libpachinko::Config;
    /// let mut config = Config::default();
    /// config.max_pull_batch = 0;
    /// let error = pachinko::ServeError::from(config.check().unwrap_err());
    /// assert_eq!(
    ///     error.to_string(),
    ///     "invalid configuration: the config breaks PullBatchPositive"
    /// );
    /// ```
    #[error("invalid configuration: {0}")]
    Config(#[from] ConfigError),
    /// An I/O operation failed: what the service was doing, and the error's text.
    ///
    /// ```
    /// let error = pachinko::ServeError::Io { what: "binding", message: String::from("in use") };
    /// assert_eq!(error.to_string(), "binding: in use");
    /// ```
    #[error("{what}: {message}")]
    Io {
        /// What the service was doing.
        what: &'static str,
        /// The I/O error as text: `std::io::Error` is not `Clone`, so it travels as
        /// text to keep this type `Clone`.
        message: String,
    },
    /// One of the server's tasks panicked or was cancelled.
    ///
    /// ```
    /// let error = pachinko::ServeError::Task(String::from("the owner panicked"));
    /// assert_eq!(error.to_string(), "server task: the owner panicked");
    /// ```
    #[error("server task: {0}")]
    Task(String),
    /// The system clock reads a time before the Unix epoch.
    ///
    /// ```
    /// let error = pachinko::ServeError::ClockBeforeEpoch;
    /// assert_eq!(error.to_string(), "the system clock is before the Unix epoch");
    /// ```
    #[error("the system clock is before the Unix epoch")]
    ClockBeforeEpoch,
    /// The operating system's random source failed; the text is its error.
    ///
    /// ```
    /// let error = pachinko::ServeError::RandomSource(String::from("no entropy"));
    /// assert_eq!(error.to_string(), "the random source failed: no entropy");
    /// ```
    #[error("the random source failed: {0}")]
    RandomSource(String),
    /// The queue's owner stopped at a pull that needed a lease id and got none the
    /// queue could grant ([`libpachinko::LeaseIdError`]): no version 7 UUID
    /// remained above the last, the claim timestamp did not fit 48 bits, or the
    /// source broke its contract.
    ///
    /// ```
    /// use libpachinko::LeaseIdError;
    /// let error = pachinko::ServeError::from(LeaseIdError::Exhausted);
    /// assert!(error.to_string().contains("exhausted"));
    /// ```
    #[error("lease id defect; stopping owner: {0}")]
    LeaseId(#[from] LeaseIdError),
}

impl ServeError {
    /// A builder of [`ServeError::Io`] with `what`, for `map_err`.
    pub(crate) fn io(what: &'static str) -> impl Fn(std::io::Error) -> Self {
        move |error| Self::Io {
            what,
            message: error.to_string(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ServeError;
    use libpachinko::{Config, ConfigBound, ConfigBuilder, LeaseIdError};

    #[test]
    fn io_carries_what_was_being_done_and_the_errors_text() {
        let error = ServeError::io("binding")(std::io::Error::other("address in use"));
        assert_eq!(
            error,
            ServeError::Io {
                what: "binding",
                message: String::from("address in use")
            }
        );
        assert_eq!(error.to_string(), "binding: address in use");
    }

    #[test]
    fn a_config_refusal_names_every_broken_bound() {
        let mut config = Config::default();
        config.max_consecutive_expiries = 0;
        let single = ServeError::from(config.check().unwrap_err());
        assert_eq!(
            single.to_string(),
            "invalid configuration: the config breaks ExpiryLimitPositive"
        );

        let mut builder = ConfigBuilder::new();
        builder.max_pull_batch(0);
        builder.negative(ConfigBound::LeaseTtlNonNegative);
        let multiple = ServeError::from(builder.build().unwrap_err());
        assert_eq!(
            multiple.to_string(),
            "invalid configuration: the config breaks PullBatchPositive, LeaseTtlNonNegative"
        );
    }

    #[test]
    fn a_lease_id_defect_carries_its_inner_error() {
        let error = ServeError::from(LeaseIdError::Exhausted);
        assert_eq!(
            error.to_string(),
            "lease id defect; stopping owner: the lease-id source is exhausted: \
            no version 7 UUID exists above the last lease id"
        );
    }
}
