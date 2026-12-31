//! The single-pocket record queue. The specification under `crates/record-queue/specs/`
//! defines what it does.

mod answer;
mod queue;

pub use answer::{PublishOutcome, PublishResult, Refusal, ShedReason, ShedVersion};
pub use queue::RecordQueue;

/// Returns the version of this crate.
///
/// ```
/// assert!(!record_queue::version().is_empty());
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
