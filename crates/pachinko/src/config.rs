//! The `serve` command's flags: where to listen and the specification's five config
//! values, each with its default; then T27's request-shape limits and T29's log
//! level, request timeout and shutdown grace; and T26's sweep interval.

use std::num::{IntErrorKind, NonZeroUsize};
use std::time::Duration;

use libpachinko::{Config, ConfigBound, ConfigBuilder};
use tracing::Level;

use crate::ServeError;

/// Where `serve` listens unless `--listen` says otherwise: loopback only.
const DEFAULT_LISTEN: &str = "127.0.0.1:8080";

/// The most rows one batch publish may carry unless `--max-batch-rows` says otherwise.
const DEFAULT_MAX_BATCH_ROWS: usize = 1000;
/// The largest decoded payload one row may carry unless `--max-payload-bytes` says
/// otherwise: 1 MiB.
const DEFAULT_MAX_PAYLOAD_BYTES: usize = 1 << 20;
/// The largest request body unless `--max-body-bytes` says otherwise: 16 MiB.
const DEFAULT_MAX_BODY_BYTES: usize = 16 << 20;
/// The shortest valid batch body around one row with the shortest valid names
/// (`"a"`, `"k"`) and the longest rank literal, less its payload:
/// `{"records":[{"pocket_key":"a","record_key":"k","rank":-9223372036854775808,"payload":""}]}`.
/// The single `PUT`'s envelope is shorter, so this covers both.
const BATCH_ENVELOPE_BYTES: usize = 90;

/// The most detailed log level written unless `--log-level` says otherwise.
const DEFAULT_LOG_LEVEL: Level = Level::INFO;

/// How long a handler may run unless `--request-timeout-ms` says otherwise.
const DEFAULT_REQUEST_TIMEOUT: Duration = Duration::from_secs(30);

/// How long shutdown waits before it stops waiting for open connections, and again
/// before it aborts its own tasks still running, unless `--shutdown-grace-ms` says
/// otherwise.
const DEFAULT_SHUTDOWN_GRACE: Duration = Duration::from_secs(5);

/// How often the ticker sweeps for lapsed leases and decayed entries unless
/// `--sweep-ms` says otherwise.
const DEFAULT_SWEEP: Duration = Duration::from_secs(1);

/// The configuration `serve` runs with: the address to listen on and the queue's
/// [`Config`], checked.
///
/// ```
/// use std::time::Duration;
///
/// let config = pachinko::ServeConfig::parse(["--listen", "127.0.0.1:0", "--lease-ttl-ms", "250"])?;
/// assert_eq!(config.listen(), "127.0.0.1:0");
/// assert_eq!(config.queue().lease_ttl, Duration::from_millis(250));
/// assert_eq!(config.queue().max_pull_batch, 100);
/// # Ok::<(), pachinko::ServeError>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct ServeConfig {
    listen: String,
    queue: Config,
    max_batch_rows: usize,
    max_payload_bytes: usize,
    max_body_bytes: usize,
    log_level: Level,
    request_timeout: Duration,
    shutdown_grace: Duration,
    sweep: Duration,
}

impl ServeConfig {
    /// Reads `serve`'s flags, each a `--name value` pair: `--listen <address>`
    /// (default `127.0.0.1:8080`), `--lease-ttl-ms` (300000),
    /// `--max-consecutive-expiries` (3), `--max-pull-batch` (100),
    /// `--superseded-ttl-ms` (43200000) and `--dead-letter-ttl-ms` (43200000); the
    /// request-shape limits `--max-batch-rows` (1000), `--max-payload-bytes`
    /// (1048576) and `--max-body-bytes` (16777216); `--log-level` (`info`),
    /// `--request-timeout-ms` (30000) and `--shutdown-grace-ms` (5000); and
    /// `--sweep-ms` (1000).
    ///
    /// # Errors
    ///
    /// [`ServeError::Usage`], naming the flag, for an unknown flag, a flag without a
    /// value, a malformed or unrepresentable value, a service limit of 0, a
    /// `--max-body-bytes` below the base64 size of one maximum payload plus the batch
    /// envelope, a log level that is not one of `error`, `warn`, `info`, `debug` and
    /// `trace`, a request timeout of zero, which would time every request out, or a
    /// sweep of zero, which would tick without pause;
    /// [`ServeError::Config`] (`ConfigRefused`) when any of the five specification
    /// flags breaks a `StartDeployment` bound (zero or negative limits, or negative
    /// TTLs), listing every broken bound in `docs/specs/pachinko.allium`'s declared
    /// order.
    ///
    /// ```
    /// use libpachinko::{ConfigBound, ConfigError};
    /// use pachinko::{ServeConfig, ServeError};
    ///
    /// assert!(matches!(ServeConfig::parse(["--bogus", "1"]), Err(ServeError::Usage(_))));
    /// let Err(ServeError::Config(ConfigError::ConfigRefused(violations))) =
    ///     ServeConfig::parse(["--max-pull-batch", "0", "--lease-ttl-ms", "-1"])
    /// else {
    ///     panic!();
    /// };
    /// assert_eq!(
    ///     violations.bounds(),
    ///     &[ConfigBound::PullBatchPositive, ConfigBound::LeaseTtlNonNegative]
    /// );
    /// ```
    pub fn parse<I>(args: I) -> Result<Self, ServeError>
    where
        I: IntoIterator,
        I::Item: AsRef<str>,
    {
        let mut queue = ConfigBuilder::new();
        let mut config = Self {
            listen: String::from(DEFAULT_LISTEN),
            queue: Config::default(),
            max_batch_rows: DEFAULT_MAX_BATCH_ROWS,
            max_payload_bytes: DEFAULT_MAX_PAYLOAD_BYTES,
            max_body_bytes: DEFAULT_MAX_BODY_BYTES,
            log_level: DEFAULT_LOG_LEVEL,
            request_timeout: DEFAULT_REQUEST_TIMEOUT,
            shutdown_grace: DEFAULT_SHUTDOWN_GRACE,
            sweep: DEFAULT_SWEEP,
        };
        let mut args = args.into_iter();
        while let Some(name) = args.next() {
            let value = args
                .next()
                .ok_or_else(|| ServeError::Usage(format!("{} needs a value", name.as_ref())))?;
            config.set(&mut queue, name.as_ref(), value.as_ref())?;
        }
        config.queue = queue.build()?;
        config.check_body_limit()?;
        Ok(config)
    }

    /// The load check: one maximum payload, base64-encoded in the shortest batch
    /// body, fits under `--max-body-bytes`.
    fn check_body_limit(&self) -> Result<(), ServeError> {
        let Some(minimum) = min_body_bytes(self.max_payload_bytes) else {
            return Err(ServeError::Usage(format!(
                "--max-payload-bytes {} is too large for any body cap: its batch body \
                exceeds the largest representable size",
                self.max_payload_bytes
            )));
        };
        if self.max_body_bytes < minimum {
            return Err(ServeError::Usage(format!(
                "--max-body-bytes must be at least {minimum} to fit one payload of \
                --max-payload-bytes {} in a batch, not {}",
                self.max_payload_bytes, self.max_body_bytes
            )));
        }
        Ok(())
    }

    /// The address to listen on.
    ///
    /// ```
    /// let config = pachinko::ServeConfig::parse(Vec::<String>::new())?;
    /// assert_eq!(config.listen(), "127.0.0.1:8080");
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub fn listen(&self) -> &str {
        &self.listen
    }

    /// The queue's configuration.
    ///
    /// ```
    /// let config = pachinko::ServeConfig::parse(["--max-pull-batch", "7"])?;
    /// assert_eq!(config.queue().max_pull_batch, 7);
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn queue(&self) -> &Config {
        &self.queue
    }

    /// The most rows one batch publish may carry.
    ///
    /// ```
    /// let config = pachinko::ServeConfig::parse(Vec::<String>::new())?;
    /// assert_eq!(config.max_batch_rows(), 1000);
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn max_batch_rows(&self) -> usize {
        self.max_batch_rows
    }

    /// The largest decoded payload one row, or one single publish, may carry.
    ///
    /// ```
    /// let config = pachinko::ServeConfig::parse(Vec::<String>::new())?;
    /// assert_eq!(config.max_payload_bytes(), 1_048_576);
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn max_payload_bytes(&self) -> usize {
        self.max_payload_bytes
    }

    /// The largest request body any route reads.
    ///
    /// ```
    /// let config = pachinko::ServeConfig::parse(Vec::<String>::new())?;
    /// assert_eq!(config.max_body_bytes(), 16_777_216);
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn max_body_bytes(&self) -> usize {
        self.max_body_bytes
    }

    /// The most detailed level the log writer writes.
    ///
    /// ```
    /// let config = pachinko::ServeConfig::parse(["--log-level", "debug"])?;
    /// assert_eq!(config.log_level(), tracing::Level::DEBUG);
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn log_level(&self) -> Level {
        self.log_level
    }

    /// How long a request's handler may run before it is given up.
    ///
    /// ```
    /// use std::time::Duration;
    ///
    /// let config = pachinko::ServeConfig::parse(["--request-timeout-ms", "250"])?;
    /// assert_eq!(config.request_timeout(), Duration::from_millis(250));
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn request_timeout(&self) -> Duration {
        self.request_timeout
    }

    /// How long shutdown lets in-flight requests finish before it stops waiting for
    /// the open connections, and how long it then waits before it aborts the server's
    /// own tasks still running. A connection still open is not one of them:
    /// [`serve`](crate::serve()) says what becomes of it.
    ///
    /// ```
    /// use std::time::Duration;
    ///
    /// let config = pachinko::ServeConfig::parse(["--shutdown-grace-ms", "0"])?;
    /// assert_eq!(config.shutdown_grace(), Duration::ZERO);
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn shutdown_grace(&self) -> Duration {
        self.shutdown_grace
    }

    /// How long the ticker sleeps after each tick's answer before it sends the
    /// next: the sweep for lapsed leases and decayed entries.
    ///
    /// ```
    /// use std::time::Duration;
    ///
    /// assert_eq!(pachinko::ServeConfig::parse(Vec::<String>::new())?.sweep(), Duration::from_secs(1));
    /// let config = pachinko::ServeConfig::parse(["--sweep-ms", "10"])?;
    /// assert_eq!(config.sweep(), Duration::from_millis(10));
    /// assert!(pachinko::ServeConfig::parse(["--sweep-ms", "0"]).is_err());
    /// # Ok::<(), pachinko::ServeError>(())
    /// ```
    #[must_use]
    pub const fn sweep(&self) -> Duration {
        self.sweep
    }

    /// Sets the flag `name` to `value`.
    fn set(
        &mut self,
        queue: &mut ConfigBuilder,
        name: &str,
        value: &str,
    ) -> Result<(), ServeError> {
        let flag = (name, value);
        match name {
            "--listen" => value.clone_into(&mut self.listen),
            "--lease-ttl-ms" => set_spec_ttl(
                queue,
                flag,
                ConfigBound::LeaseTtlNonNegative,
                ConfigBuilder::lease_ttl,
            )?,
            "--max-consecutive-expiries" => set_spec_limit(
                queue,
                flag,
                ConfigBound::ExpiryLimitPositive,
                ConfigBuilder::max_consecutive_expiries,
            )?,
            "--max-pull-batch" => set_spec_limit(
                queue,
                flag,
                ConfigBound::PullBatchPositive,
                ConfigBuilder::max_pull_batch,
            )?,
            "--superseded-ttl-ms" => set_spec_ttl(
                queue,
                flag,
                ConfigBound::SupersededTtlNonNegative,
                ConfigBuilder::superseded_ttl,
            )?,
            "--dead-letter-ttl-ms" => set_spec_ttl(
                queue,
                flag,
                ConfigBound::DeadLetterTtlNonNegative,
                ConfigBuilder::dead_letter_ttl,
            )?,
            _ => self.set_service(name, value)?,
        }
        Ok(())
    }

    /// Sets the service's own flag `name`, one that is not the listen address or a
    /// queue value, to `value`.
    fn set_service(&mut self, name: &str, value: &str) -> Result<(), ServeError> {
        match name {
            "--max-batch-rows" => self.max_batch_rows = at_least_one(name, value)?,
            "--max-payload-bytes" => self.max_payload_bytes = at_least_one(name, value)?,
            "--max-body-bytes" => self.max_body_bytes = at_least_one(name, value)?,
            "--log-level" => self.log_level = level(name, value)?,
            "--request-timeout-ms" => self.request_timeout = positive_millis(name, value)?,
            "--shutdown-grace-ms" => self.shutdown_grace = millis(name, value)?,
            "--sweep-ms" => self.sweep = positive_millis(name, value)?,
            _ => return Err(ServeError::Usage(format!("unknown flag {name}"))),
        }
        Ok(())
    }
}

/// One parsed specification flag value: either a representable non-negative
/// value, or a well-formed negative integer that `StartDeployment` refuses.
enum SignedValue<T> {
    NonNegative(T),
    Negative,
}

/// Applies one specification millisecond flag to `queue`, turning well-formed
/// negatives into a bound marker rather than a usage error.
fn set_spec_ttl(
    queue: &mut ConfigBuilder,
    (name, value): (&str, &str),
    bound: ConfigBound,
    apply: fn(&mut ConfigBuilder, Duration),
) -> Result<(), ServeError> {
    match signed_millis(name, value)? {
        SignedValue::NonNegative(duration) => apply(queue, duration),
        SignedValue::Negative => queue.negative(bound),
    }
    Ok(())
}

/// Applies one specification count flag to `queue`, turning well-formed
/// negatives into a bound marker rather than a usage error.
fn set_spec_limit(
    queue: &mut ConfigBuilder,
    (name, value): (&str, &str),
    bound: ConfigBound,
    apply: fn(&mut ConfigBuilder, u32),
) -> Result<(), ServeError> {
    match signed_count(name, value)? {
        SignedValue::NonNegative(n) => apply(queue, n),
        SignedValue::Negative => queue.negative(bound),
    }
    Ok(())
}

/// Whether `value` is a `-` followed by one or more ASCII digits.
///
/// `i128::from_str` returns `NegOverflow` as soon as the accumulator overflows,
/// before scanning trailing characters; guarding the overflow arm with this keeps
/// malformed inputs such as `"-170141183460469231731687303715884105729x"` as
/// usage errors rather than negative integers.
fn is_negative_integer(value: &str) -> bool {
    value
        .strip_prefix('-')
        .is_some_and(|digits| !digits.is_empty() && digits.bytes().all(|b| b.is_ascii_digit()))
}

/// `value` as a signed millisecond specification flag: `0..=u64::MAX` is
/// non-negative, any well-formed negative integer (`"-"` followed by one or more
/// ASCII digits, of any size) is `Negative`, and anything malformed or above
/// `u64::MAX` is a usage error naming `name`.
fn signed_millis(name: &str, value: &str) -> Result<SignedValue<Duration>, ServeError> {
    match value.parse::<i128>() {
        Ok(n) if n < 0 => Ok(SignedValue::Negative),
        Ok(n) => u64::try_from(n)
            .map(|ms| SignedValue::NonNegative(Duration::from_millis(ms)))
            .map_err(|_| ServeError::Usage(format!("{name} takes milliseconds, not {value:?}"))),
        Err(err) if *err.kind() == IntErrorKind::NegOverflow && is_negative_integer(value) => {
            Ok(SignedValue::Negative)
        }
        Err(_) => Err(ServeError::Usage(format!(
            "{name} takes milliseconds, not {value:?}"
        ))),
    }
}

/// `value` as a signed count specification flag: `0..=u32::MAX` is non-negative,
/// any well-formed negative integer (`"-"` followed by one or more ASCII digits,
/// of any size) is `Negative`, and anything malformed or above `u32::MAX` is a
/// usage error naming `name`.
fn signed_count(name: &str, value: &str) -> Result<SignedValue<u32>, ServeError> {
    match value.parse::<i128>() {
        Ok(n) if n < 0 => Ok(SignedValue::Negative),
        Ok(n) => u32::try_from(n)
            .map(SignedValue::NonNegative)
            .map_err(|_| ServeError::Usage(format!("{name} takes a count, not {value:?}"))),
        Err(err) if *err.kind() == IntErrorKind::NegOverflow && is_negative_integer(value) => {
            Ok(SignedValue::Negative)
        }
        Err(_) => Err(ServeError::Usage(format!(
            "{name} takes a count, not {value:?}"
        ))),
    }
}

/// `value` as a duration in milliseconds.
fn millis(name: &str, value: &str) -> Result<Duration, ServeError> {
    value
        .parse()
        .map(Duration::from_millis)
        .map_err(|_| ServeError::Usage(format!("{name} takes milliseconds, not {value:?}")))
}

/// `value` as a duration in milliseconds, refusing zero.
fn positive_millis(name: &str, value: &str) -> Result<Duration, ServeError> {
    let duration = millis(name, value)?;
    if duration.is_zero() {
        return Err(ServeError::Usage(format!("{name} must be at least 1")));
    }
    Ok(duration)
}

/// `value` as a log level: one of the five names, lower case. `Level`'s own parser
/// also reads digits and any case, which the flag does not promise.
fn level(name: &str, value: &str) -> Result<Level, ServeError> {
    match value {
        "error" => Ok(Level::ERROR),
        "warn" => Ok(Level::WARN),
        "info" => Ok(Level::INFO),
        "debug" => Ok(Level::DEBUG),
        "trace" => Ok(Level::TRACE),
        _ => Err(ServeError::Usage(format!(
            "{name} takes one of error, warn, info, debug and trace, not {value:?}"
        ))),
    }
}

/// `value` as a limit of at least 1.
fn at_least_one(name: &str, value: &str) -> Result<usize, ServeError> {
    value.parse().map(NonZeroUsize::get).map_err(|_| {
        ServeError::Usage(format!("{name} takes a count of at least 1, not {value:?}"))
    })
}

/// The smallest `--max-body-bytes` that fits one payload of `max_payload_bytes`:
/// its base64 size, `ceil(max_payload_bytes / 3) * 4`, plus the batch envelope.
/// `None` when that size does not fit in a `usize`.
fn min_body_bytes(max_payload_bytes: usize) -> Option<usize> {
    max_payload_bytes
        .div_ceil(3)
        .checked_mul(4)
        .and_then(|encoded| encoded.checked_add(BATCH_ENVELOPE_BYTES))
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use libpachinko::{Config, ConfigBound, ConfigError};
    use tracing::Level;

    use super::ServeConfig;
    use crate::ServeError;

    fn refused(args: &[&str]) -> Vec<ConfigBound> {
        match ServeConfig::parse(args) {
            Err(ServeError::Config(ConfigError::ConfigRefused(violations))) => {
                violations.bounds().to_vec()
            }
            other => panic!("{args:?} gave {other:?}"),
        }
    }

    #[test]
    fn no_flags_give_the_defaults() {
        let config = ServeConfig::parse(Vec::<&str>::new()).unwrap();
        assert_eq!(config.listen(), "127.0.0.1:8080");
        assert_eq!(config.queue(), &Config::default());
        assert_eq!(config.max_batch_rows(), 1000);
        assert_eq!(config.max_payload_bytes(), 1_048_576);
        assert_eq!(config.max_body_bytes(), 16_777_216);
        assert_eq!(config.log_level(), Level::INFO);
        assert_eq!(config.request_timeout(), Duration::from_secs(30));
        assert_eq!(config.shutdown_grace(), Duration::from_millis(5_000));
    }

    #[test]
    fn each_limit_flag_sets_its_value() {
        let config = ServeConfig::parse([
            "--max-batch-rows",
            "7",
            "--max-payload-bytes",
            "16",
            "--max-body-bytes",
            "200",
        ])
        .unwrap();
        assert_eq!(config.max_batch_rows(), 7);
        assert_eq!(config.max_payload_bytes(), 16);
        assert_eq!(config.max_body_bytes(), 200);
    }

    #[test]
    fn a_bad_limit_is_a_usage_error_naming_the_flag() {
        for flag in [
            "--max-batch-rows",
            "--max-payload-bytes",
            "--max-body-bytes",
        ] {
            for value in ["0", "-1", "x"] {
                assert_eq!(
                    ServeConfig::parse([flag, value]),
                    Err(ServeError::Usage(format!(
                        "{flag} takes a count of at least 1, not {value:?}"
                    )))
                );
            }
            assert_eq!(
                ServeConfig::parse([flag]),
                Err(ServeError::Usage(format!("{flag} needs a value")))
            );
        }
    }

    #[test]
    fn the_default_body_limit_fits_one_maximum_payload() {
        assert_eq!(super::min_body_bytes(1_048_576), Some(1_398_194));
        assert_eq!(super::min_body_bytes(16), Some(114));
        assert_eq!(super::min_body_bytes(usize::MAX), None);
    }

    #[test]
    fn a_payload_limit_no_body_can_carry_is_a_usage_error() {
        let max = usize::MAX.to_string();
        assert_eq!(
            ServeConfig::parse(["--max-payload-bytes", &max, "--max-body-bytes", &max]),
            Err(ServeError::Usage(format!(
                "--max-payload-bytes {max} is too large for any body cap: its batch body \
                exceeds the largest representable size"
            )))
        );
    }

    #[test]
    fn a_body_limit_below_one_maximum_payload_is_refused() {
        let with_body = |body: &str| {
            ServeConfig::parse(["--max-payload-bytes", "16", "--max-body-bytes", body])
        };
        assert_eq!(
            with_body("113"),
            Err(ServeError::Usage(String::from(
                "--max-body-bytes must be at least 114 to fit one payload of \
                --max-payload-bytes 16 in a batch, not 113"
            )))
        );
        assert_eq!(with_body("114").unwrap().max_body_bytes(), 114);
        assert!(matches!(
            ServeConfig::parse(["--max-body-bytes", "1398193"]),
            Err(ServeError::Usage(text)) if text.contains("at least 1398194")
        ));
        let at_minimum = ServeConfig::parse(["--max-body-bytes", "1398194"]).unwrap();
        assert_eq!(at_minimum.max_body_bytes(), 1_398_194);
    }

    #[test]
    fn each_operability_flag_sets_its_value() {
        let config = ServeConfig::parse([
            "--log-level",
            "trace",
            "--request-timeout-ms",
            "1",
            "--shutdown-grace-ms",
            "0",
        ])
        .unwrap();
        assert_eq!(config.log_level(), Level::TRACE);
        assert_eq!(config.request_timeout(), Duration::from_millis(1));
        assert_eq!(config.shutdown_grace(), Duration::ZERO);
        for (name, level) in [
            ("error", Level::ERROR),
            ("warn", Level::WARN),
            ("info", Level::INFO),
            ("debug", Level::DEBUG),
        ] {
            let config = ServeConfig::parse(["--log-level", name]).unwrap();
            assert_eq!(config.log_level(), level, "{name}");
        }
    }

    #[test]
    fn every_flag_sets_its_value() {
        let config = ServeConfig::parse([
            "--listen",
            "0.0.0.0:9",
            "--lease-ttl-ms",
            "1",
            "--max-consecutive-expiries",
            "2",
            "--max-pull-batch",
            "3",
            "--superseded-ttl-ms",
            "4",
            "--dead-letter-ttl-ms",
            "5",
        ])
        .unwrap();
        assert_eq!(config.listen(), "0.0.0.0:9");
        let queue = config.queue();
        assert_eq!(queue.lease_ttl, Duration::from_millis(1));
        assert_eq!(queue.max_consecutive_expiries, 2);
        assert_eq!(queue.max_pull_batch, 3);
        assert_eq!(queue.superseded_ttl, Duration::from_millis(4));
        assert_eq!(queue.dead_letter_ttl, Duration::from_millis(5));
    }

    #[test]
    fn a_bad_command_line_is_a_usage_error_naming_the_flag() {
        let usage = |args: &[&str]| match ServeConfig::parse(args) {
            Err(ServeError::Usage(text)) => text,
            other => panic!("{args:?} gave {other:?}"),
        };
        assert_eq!(usage(&["--bogus", "1"]), "unknown flag --bogus");
        assert_eq!(usage(&["--listen"]), "--listen needs a value");
        assert_eq!(
            usage(&["--dead-letter-ttl-ms", "x"]),
            "--dead-letter-ttl-ms takes milliseconds, not \"x\""
        );
        assert_eq!(
            usage(&["--lease-ttl-ms", "18446744073709551616"]),
            "--lease-ttl-ms takes milliseconds, not \"18446744073709551616\""
        );
        assert_eq!(
            usage(&["--max-pull-batch", "x"]),
            "--max-pull-batch takes a count, not \"x\""
        );
        assert_eq!(
            usage(&["--max-consecutive-expiries", "4294967296"]),
            "--max-consecutive-expiries takes a count, not \"4294967296\""
        );
        let levels = "takes one of error, warn, info, debug and trace";
        for bad in ["bogus", "INFO", "2", ""] {
            assert_eq!(
                usage(&["--log-level", bad]),
                format!("--log-level {levels}, not {bad:?}")
            );
        }
        assert_eq!(usage(&["--log-level"]), "--log-level needs a value");
        assert_eq!(
            usage(&["--request-timeout-ms", "0"]),
            "--request-timeout-ms must be at least 1"
        );
        assert_eq!(
            usage(&["--request-timeout-ms", "-5"]),
            "--request-timeout-ms takes milliseconds, not \"-5\""
        );
        assert_eq!(
            usage(&["--shutdown-grace-ms", "soon"]),
            "--shutdown-grace-ms takes milliseconds, not \"soon\""
        );
        assert_eq!(
            usage(&["--shutdown-grace-ms"]),
            "--shutdown-grace-ms needs a value"
        );
    }

    #[test]
    fn each_out_of_bound_spec_flag_is_a_config_refusal() {
        let huge_neg = "-170141183460469231731687303715884105729";
        let cases = [
            (
                ["--max-consecutive-expiries", "0"],
                ConfigBound::ExpiryLimitPositive,
            ),
            (
                ["--max-consecutive-expiries", "-0"],
                ConfigBound::ExpiryLimitPositive,
            ),
            (
                ["--max-consecutive-expiries", "-1"],
                ConfigBound::ExpiryLimitPositive,
            ),
            (
                ["--max-consecutive-expiries", huge_neg],
                ConfigBound::ExpiryLimitPositive,
            ),
            (["--max-pull-batch", "0"], ConfigBound::PullBatchPositive),
            (["--max-pull-batch", "-1"], ConfigBound::PullBatchPositive),
            (["--lease-ttl-ms", "-1"], ConfigBound::LeaseTtlNonNegative),
            (
                ["--lease-ttl-ms", huge_neg],
                ConfigBound::LeaseTtlNonNegative,
            ),
            (
                ["--superseded-ttl-ms", "-1"],
                ConfigBound::SupersededTtlNonNegative,
            ),
            (
                ["--dead-letter-ttl-ms", "-1"],
                ConfigBound::DeadLetterTtlNonNegative,
            ),
        ];
        for (args, bound) in cases {
            assert_eq!(refused(&args), [bound], "{args:?}");
        }
    }

    #[test]
    fn several_broken_spec_flags_report_every_bound_in_declared_order() {
        assert_eq!(
            refused(&[
                "--max-pull-batch",
                "0",
                "--lease-ttl-ms",
                "-1",
                "--max-consecutive-expiries",
                "-2",
            ]),
            [
                ConfigBound::ExpiryLimitPositive,
                ConfigBound::PullBatchPositive,
                ConfigBound::LeaseTtlNonNegative,
            ]
        );
        assert_eq!(
            refused(&[
                "--dead-letter-ttl-ms",
                "-1",
                "--superseded-ttl-ms",
                "-2",
                "--lease-ttl-ms",
                "-3",
                "--max-pull-batch",
                "-4",
                "--max-consecutive-expiries",
                "0",
            ]),
            [
                ConfigBound::ExpiryLimitPositive,
                ConfigBound::PullBatchPositive,
                ConfigBound::LeaseTtlNonNegative,
                ConfigBound::SupersededTtlNonNegative,
                ConfigBound::DeadLetterTtlNonNegative,
            ]
        );
    }

    #[test]
    fn boundary_values_and_last_flag_wins_succeed() {
        let boundaries = ServeConfig::parse([
            "--lease-ttl-ms",
            "-1",
            "--lease-ttl-ms",
            "-0",
            "--max-consecutive-expiries",
            "-5",
            "--max-consecutive-expiries",
            "1",
            "--max-pull-batch",
            "0",
            "--max-pull-batch",
            "1",
            "--superseded-ttl-ms",
            "0",
            "--dead-letter-ttl-ms",
            "0",
        ])
        .unwrap();
        let queue = boundaries.queue();
        assert_eq!(queue.lease_ttl, Duration::ZERO);
        assert_eq!(queue.max_consecutive_expiries, 1);
        assert_eq!(queue.max_pull_batch, 1);
        assert_eq!(queue.superseded_ttl, Duration::ZERO);
        assert_eq!(queue.dead_letter_ttl, Duration::ZERO);

        assert_eq!(
            refused(&["--lease-ttl-ms", "10", "--lease-ttl-ms", "-1"]),
            [ConfigBound::LeaseTtlNonNegative]
        );
        let max_ttl = u64::MAX.to_string();
        let max_count = u32::MAX.to_string();
        let max_ok =
            ServeConfig::parse(["--lease-ttl-ms", &max_ttl, "--max-pull-batch", &max_count])
                .unwrap();
        assert_eq!(max_ok.queue().lease_ttl, Duration::from_millis(u64::MAX));
        assert_eq!(max_ok.queue().max_pull_batch, u32::MAX);
    }

    #[test]
    fn malformed_overflowing_negative_spec_flag_is_usage_even_when_overridden() {
        let bad_ttl = "-170141183460469231731687303715884105729x";
        assert!(matches!(
            ServeConfig::parse(["--lease-ttl-ms", bad_ttl, "--lease-ttl-ms", "0"]),
            Err(ServeError::Usage(_))
        ));
        let bad_batch = "-170141183460469231731687303715884105729 ";
        assert!(matches!(
            ServeConfig::parse(["--max-pull-batch", bad_batch, "--max-pull-batch", "1"]),
            Err(ServeError::Usage(_))
        ));
    }
}
