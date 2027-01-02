//! Which keys name a record.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use libpachinko::valid_record_name;

/// `PocketKeyValid` rests on this.
#[test]
fn a_pocket_key_that_goes_with_any_record_key_goes_with_x() {
    let longest = "p".repeat(1_022);
    for (pocket_key, record_key) in [
        ("p", "k"),
        ("tenant/a", "a longer key"),
        ("...", ".k"),
        ("a b/é/%2F", "\t"),
        (longest.as_str(), "k"),
    ] {
        assert!(valid_record_name(pocket_key, record_key), "{pocket_key:?}");
        assert!(valid_record_name(pocket_key, "x"), "{pocket_key:?}");
    }
}
