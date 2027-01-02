//! The pachinko library: the board of a deployment.
//!
//! The specification under `docs/specs/` defines what it does. It performs no effect itself.

mod board;
mod clock;
mod config;
mod publish;
mod record_name;

pub use board::Board;
pub use clock::{Clock, FakeClock, Timestamp, earliest_timestamp};
pub use config::{Config, ConfigBound, ConfigError};
pub use pocket::ShedReason;
pub use publish::{Discard, Payload, PublishOutcome, Refusal, TraceContext};
pub use record_name::{InvalidRecordName, valid_record_name};

/// Returns the version of this crate.
///
/// ```
/// assert!(!libpachinko::version().is_empty());
/// ```
#[must_use]
pub const fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[cfg(test)]
mod tests {
    #[test]
    fn version_is_the_manifest_version() {
        assert_eq!(super::version(), env!("CARGO_PKG_VERSION"));
    }
}
