//! Breaks each `[[architecture.pattern]]` rule of `rustqual.toml`, once in each form that it
//! forbids. `just metrics` reads the tag on each break, and never compiles this.

mod board;
mod by_crate_path;
mod by_crate_root;
mod by_super_path;
mod by_super_root;

pub use board::Board;
