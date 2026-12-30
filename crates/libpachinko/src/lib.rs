//! The pachinko library. The specification under `docs/specs/` defines what it will do.

/// Returns the version of this crate, as its manifest states it.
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
