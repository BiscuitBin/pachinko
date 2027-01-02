//! The pachinko library: the board, which performs no effect itself.
//!
//! The specification under `docs/specs/` defines what it does.

mod answer;
mod board;
mod clock;
mod config;
mod discard;
mod payload;
mod record_name;

pub use answer::{PublishOutcome, Refusal};
pub use board::Board;
pub use clock::{Clock, FakeClock, Timestamp, earliest_timestamp};
pub use config::{Config, ConfigBound, ConfigError};
pub use discard::Discard;
pub use payload::{Payload, TraceContext};
pub use pocket::ShedReason;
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
