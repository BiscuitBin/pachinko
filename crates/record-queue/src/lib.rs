//! The single-pocket record queue. The specifications under `crates/record-queue/specs/`
//! will define what it does.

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
