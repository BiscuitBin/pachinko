---
title: "Test and debug"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [test_workflow]
requires: []
---

# Test and debug

`just test` runs unit and integration tests, then doc tests. It stops at the first failure
([`.config/nextest.toml`](../../.config/nextest.toml) sets `fail-fast`), and then the doc
tests do not run.

## Run tests

A plain shell has no `nextest`, so `pixi run --frozen` supplies it.

| To do this | Run this |
| --- | --- |
| Run all tests | `just test` |
| Test one crate | `pixi run --frozen cargo nextest run -p pachinko --all-features --locked` |
| Run one test | `pixi run --frozen cargo nextest run -p pachinko --all-features --locked -E 'test(run_writes)'` |
| See every failure | `pixi run --frozen cargo nextest run --workspace --all-features --locked --no-fail-fast` |
| Run one crate's doc tests | `cargo test --doc -p libpachinko --all-features --locked` |

Put `RUST_BACKTRACE=1` before any command to print a backtrace. See
[Commands](../reference/commands.md) for all recipes and
[Testing](../reference/testing.md) for what to test.

## Narrow down a failing test

1. Run the test alone. If it passes alone and fails in the suite, look for shared state,
   such as a stubbed global.
2. Work the expected result out by hand from
   [`docs/specs/pachinko.allium`](../specs/pachinko.allium), which decides behaviour, and
   never weaken an assertion to pass.
3. If the specification is wrong, change it first
   ([Work with the specifications](work-with-the-specs.md)).

If only `binary_prints_the_version` fails, the fault is in `crates/pachinko/src/main.rs`
or the exit status, because the unit test covers the text.

For a failing gate, see [Quality gates](../reference/quality-gates.md) for what it proves
and [Troubleshooting](../operations/troubleshooting.md) for its message.

## Debug a coverage failure

After `just coverage`, reuse the profile data it left:

```console
pixi run --frozen cargo llvm-cov report --html
pixi run --frozen cargo llvm-cov report --show-missing-lines
```

The first writes `target/llvm-cov/html/index.html`; the second lists missing lines in the
terminal. Add a test for untested behaviour. Remove a line no input can reach, or make the
types rule it out. Doc tests do not count towards coverage.

## Check and accept snapshots

No test takes a snapshot today. When one does:

1. Run `just snapshots-check`. On a mismatch, it fails and prints both texts.
2. Decide whether you meant the change. If so, run `just snapshots-accept`, which accepts
   it and deletes any `.snap` file no test uses.
3. Read `git diff -- crates/`.
4. Run `just snapshots-check` again, and explain the change in the pull request.

Run `just snapshots-review` to review pending snapshots at a terminal; outside a recipe,
set `INSTA_UPDATE=no`, or a mismatch may write a pending file.
