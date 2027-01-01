//! The single-pocket record queue. The specification under `crates/record-queue/specs/`
//! defines what it does.

mod answer;
mod held_set;
mod queue;
mod rank_memory;

pub use answer::{
    HeldView, Mark, PublishOutcome, PublishResult, PullOutcome, Refusal, ShedReason, ShedVersion,
};
pub use held_set::HeldSet;
pub use queue::RecordQueue;
pub use rank_memory::{LentRanks, RankMemory, RankMemoryKind};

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
