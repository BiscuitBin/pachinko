//! The pachinko service. It serves nothing yet.

mod clock;

use std::io::{self, Write};

pub use clock::{ClockError, SystemClock};

/// Writes the library version to `out`.
///
/// ```
/// let mut out = Vec::new();
/// assert!(pachinko::run(&mut out).is_ok());
/// assert_eq!(
///     out,
///     format!("pachinko {}\n", libpachinko::version()).into_bytes()
/// );
/// ```
///
/// # Errors
///
/// Returns the error `out` gives when it cannot be written.
pub fn run(out: &mut impl Write) -> io::Result<()> {
    writeln!(out, "pachinko {}", libpachinko::version())
}

#[cfg(test)]
mod tests {
    #[test]
    fn run_writes_the_version() {
        let mut out = Vec::new();
        assert!(super::run(&mut out).is_ok());
        assert_eq!(
            out,
            format!("pachinko {}\n", libpachinko::version()).into_bytes()
        );
    }
}
