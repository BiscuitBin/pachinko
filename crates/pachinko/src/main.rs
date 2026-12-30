//! The `pachinko` binary.

use std::io;

fn main() -> io::Result<()> {
    pachinko::run(&mut io::stdout())
}
