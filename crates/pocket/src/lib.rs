//! One pocket: a key, a place in line and a record queue.
//!
//! The specification under `crates/pocket/specs/` defines what it does.

mod answer;
mod pocket;

pub use answer::{HoldEnded, NewRecord, Place, PocketFate, PocketPublished, Refusal};
pub use pocket::{Pocket, PocketCreated};
pub use record_queue::{HeldView, Mark, PublishOutcome, RankMemoryKind, ShedReason, ShedVersion};

/// Returns the version of this crate.
///
/// ```
/// assert!(!pocket::version().is_empty());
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
