#!/bin/sh
# Checks offline that the layouts which should compile do, and that they work.
set -eu
cd "$(dirname "$0")"
export CARGO_TERM_COLOR=never
cargo check --offline --locked --all-targets
cargo test --offline --locked --quiet
