//! Runs the built `pachinko` binary.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::io;
use std::process::Command;

#[test]
fn binary_prints_the_version() -> io::Result<()> {
    let output = Command::new(env!("CARGO_BIN_EXE_pachinko")).output()?;
    assert!(output.status.success());
    assert_eq!(
        output.stdout,
        format!("pachinko {}\n", libpachinko::version()).into_bytes()
    );
    Ok(())
}
