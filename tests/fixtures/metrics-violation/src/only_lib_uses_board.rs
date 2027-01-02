//! Breaks the rule `only_lib_uses_board` of `rustqual.toml`, once in each form that it forbids.
//! `just metrics` reads the tag on each break, and never compiles this.

use crate::board::Board as _; // breaks: only_lib_uses_board
use crate::Board as _; // breaks: only_lib_uses_board
use super::board::Board as _; // breaks: only_lib_uses_board
use super::Board as _; // breaks: only_lib_uses_board
