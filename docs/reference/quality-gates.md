---
title: "Quality gates"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [quality_gate_reference]
requires: []
---

# Quality gates

`just check` runs the gates in the order below and snapshots the worktree between each
one. A recipe that modifies a file Git does not ignore fails the run, because checks are
read-only; an ignored path is outside the snapshot, which is why every build output below
is ignored. The order is the `recipes` list under `[tool.biscuit-games-tooling]` in
`pyproject.toml`, and `check-clean` follows it.

| Order | Gate | Runs | Proves |
| --- | --- | --- | --- |
| 1 | `check-toolchain` | `rustup show active-toolchain` | `cargo` is rustup's proxy, and the active toolchain is `rust-toolchain.toml`'s channel, selected by that file rather than by `RUSTUP_TOOLCHAIN` or a `rustup override`; the run log names it. A `+toolchain` on a direct cargo call is out of the recipe's sight, and no recipe passes one. |
| 2 | `lock-check` | `cargo update --workspace --locked --offline`, the same over `fuzz/Cargo.toml` and `loadgen/Cargo.toml`, `pixi lock --check --offline --dry-run`, `npm ci --dry-run --offline --prefix tools/quint`, `scripts/check-apalache-pin.sh`, `scripts/check-quint-evaluator-pin.sh`, `scripts/check-smolvm-pin.sh`, `scripts/check-quint-studio-pin.sh` | `Cargo.toml` agrees with `Cargo.lock`, `fuzz/Cargo.toml` with `fuzz/Cargo.lock`, `loadgen/Cargo.toml` with `loadgen/Cargo.lock`, `pyproject.toml` with `pixi.lock`, and `tools/quint/package.json` with `tools/quint/package-lock.json`; and the `quint=` line of `tools/quint/apalache.txt`, the Apalache pin, is the Quint CLI version both npm files pin, and so is the `quint=` line of `tools/quint/evaluator.txt`, the Rust evaluator's pin, which also holds one `sha256.<platform>=` for each platform `pyproject.toml` lists and no other; each records that the pin was reviewed against that CLI, not that the review happened or was right. npm's check needs no cache, installs no package, fetches nothing and rewrites no lockfile; it does create npm's cache and log directories if they are missing and writes its log there, wherever npm's configuration puts them (by default `~/.npm`, outside the worktree). The Quint pin checks read those files, and `pyproject.toml`, as they are in the checkout, never `node_modules/` or `.quint/`, and write nothing. And `tools/smolvm/smolvm.txt`, the smolvm pin, holds exactly a `version=` of the form `x.y.z`, an `asset=` naming that version's darwin-arm64 tarball and a `sha256=` of 64 lowercase hex digits; that check reads the pin file alone, so it fires in CI, where nothing is installed, and proves the pin's form, not that the hash is the release's, which `just install-smolvm` checks. And `tools/quint-studio/studio.txt`, Quint Studio's pin, holds no byte but printable ASCII, tabs and newlines, and exactly a `url=` of `https://` with no whitespace, control character, `[`, `]`, `{` or `}`, a `version=` of the form `x.y.z`, a `sha256=` of 64 lowercase hex digits and a `reviewed=` that is a calendar date, `YYYY-MM-DD`; that check too reads the pin file alone, never the clock, so its answer does not change from day to day, and proves the pin's form, not that the hash is any build's, which `just install-quint-studio` checks against the download. |
| 3 | `lint` | `prek run --all-files`, then `prek run --files` over every untracked file Git does not ignore | The whole hook gate passes over every tracked file, and every hook that reads the files it is given passes over every untracked file Git does not ignore. |
| 4 | `fmt-check` | `cargo fmt --all --check`, and the same over `fuzz/Cargo.toml` and `loadgen/Cargo.toml` | Every Rust file, the fuzz and loadgen crates' included, is as rustfmt would write it. |
| 5 | `toml-check` | `taplo fmt --check`, `taplo lint` | Every TOML file is as taplo would write it, and passes taplo's lint. |
| 6 | `clippy` | `cargo clippy -- -D warnings`, then the same over `fuzz/Cargo.toml` and `loadgen/Cargo.toml` | Every lint in the workspace table is clean over every crate target and feature, and every lint in the fuzz and loadgen crates' copies of it over their targets, for the host platform, with warnings as errors. |
| 7 | `metrics` | rustqual, once per crate | Every function is within the complexity, length, nesting and parameter thresholds and none that holds logic calls itself, every struct within the cohesion and size thresholds, every file within the length threshold, and every module within the coupling thresholds, in `crates/libpachinko` and in `crates/pachinko`. |
| 8 | `effects` | `scripts/check-effects.sh` | libpachinko's normal dependency tree, on every target, names no banned crate; libpachinko calls no banned std API in what clippy compiles for the host with every feature, with none, and with every feature in the release profile; and the probe fixture trips every ban once while pachinko trips none. |
| 9 | `features` | `cargo hack check --feature-powerset` | Every feature combination compiles. |
| 10 | `test-doc` | `cargo test --doc` | Every doc example compiles and passes. |
| 11 | `coverage` | `cargo llvm-cov nextest` | Every unit and integration test passes, and line coverage over `crates/*/src/**` is at or above the floor of 90%. Doctests are gate 10's. |
| 12 | `doc` | `cargo doc` with `-D warnings --cfg docsrs` | rustdoc is warning-free under `--cfg docsrs`, intra-doc links and missing docs included. |
| 13 | `deny` | `cargo deny check licenses bans sources` | Every dependency that ships has an allowed licence, no banned crate is in that graph, and every source is crates.io. Development dependencies are outside the graph. |
| 14 | `deps-unused` | `cargo shear` | No crate declares a dependency it does not use. |
| 15 | `check-docs` | markdownlint, typos, lychee, `bg-validate-docs`, `scripts/diagrams.py --check` | The documentation contract holds, and every SVG under `docs/` is a regular file byte for byte what `scripts/diagrams.py` draws, none is missing and none is extra; it does not prove that a drawing is true. |
| 16 | `check-agents` | `bg-validate-agents` | The agent contract holds. |
| 17 | `check-specs` | `bg-run-allium check` | Every specification reports an empty `diagnostics` array. |
| 18 | `analyse-specs` | `bg-run-allium analyse` | Every specification reports an empty `findings` array too. |
| 19 | `snapshots-check` | `cargo insta test --check` | Every snapshot matches, and no `.snap` file is unreferenced. Runs `lock-check` first, then all tests through cargo-insta and nextest, offline, with every feature, without writing snapshots or pending files. |
| 20 | `test-doc-default` | `cargo tree --edges features` per package, then `cargo test --doc` with default features, once per package | Every doc example compiles and passes without the `testing` feature, the build a user of the crate gets. |
| 21 | `check-quint` | `scripts/check-quint.sh`, which runs `just quint typecheck` once per file and `test_verify_quint*.py` under `scripts/tests/` with `python -I -B` | The Quint CLI installed under `tools/quint/node_modules/` records the version `tools/quint/package.json` pins, and none of the six paths the script tests, from `tools/quint/node_modules` down to the entry point the `quint` recipe runs, is a symlink; `quint/` holds at least one `.qnt` file, no symlink, and no `*.qnt` entry that is not a regular file; every module in each of those files typechecks, an instance module at a file's foot included; and the offline Quint helper unit tests (`test_verify_quint*.py`, requiring `test_verify_quint_ceiling.py` and `test_verify_quint_model.py` to exist and yield tests and excluding `test_ci_quint_exempt.py`, which runs under gate 22) for `scripts/verify-quint-model.py` and `scripts/verify-quint.sh` under `scripts/tests/` pass (with a writable `TMPDIR` outside any Git worktree, no symlink, non-regular `test_verify_quint*.py` file, or `test_verify_quint*.py` whose name is not a Python module name, a whole-number test count from 1 up, and no skipped, expected-failure or unexpected-success test). It proves that and nothing more: it runs no `quint verify`, so it says nothing about what the Quint model checks ([decision 0022](../decisions/0022-quint-model-of-the-queue.md), [decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)). |
| 22 | `test-ci-changes` | `python -B -m unittest scripts/tests/test_ci_quint_exempt.py scripts/tests/test_quint_needed.py scripts/tests/test_shell_fences.py` | The CI Quint exempt-list classifier (`scripts/ci_quint_exempt.py`) and local classifier (`scripts/quint_needed.py`) classify renames, prefix near-misses and unusual filenames accurately and fail closed on errors (the local one also on a shallow repository in `branch` mode), and the local one ignores inherited `GIT_*` variables and leaves the index unchanged; `scripts/quint-exempt-paths.txt` and `scripts/quint-local-paths.txt` match their exact pins, are pairwise disjoint by whole path components and partition every tracked file in `git ls-files`; `Justfile`'s `verify-quint` and `quint-needed` whole recipe blocks match their exact pins; and `scripts/shell_fences.py` enforces the canonical one-line `just verify-quint` conditional ([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)). |
| 23 | `check-clean` | `bg-project-check clean` | The run changed nothing. |

The table leaves out `--locked`, which the recipes
[decision 0007](../decisions/0007-dependency-policy.md) names pass; `deps-unused` does
not, and `snapshots-check` cannot pass it through cargo-insta, which is why it runs
`lock-check` first.

`fuzz/` and `loadgen/` are each a workspace of their own, so gates 2, 4 and 6 name their
manifests beside the root one. The fuzz crate's clippy pass stays inside `just check` by
the maintainer's choice on 2026-10-24: it costs 7.87 s on a cold cache and about 0.06 s
warm. The loadgen crate is checked the same way (T30); running it, by `just loadgen`, and its
unit tests, by `just test-loadgen`, stay outside the gate, and CI's `loadgen` job runs
the unit tests.

Gates 4, 5 and 14 to 18 also run inside `lint`, as its hooks.
The duplication is deliberate: a regression names itself in the list of gates rather than
being one line inside `lint`.

Gates 17 and 18 cost the gate something real: the pinned `allium` binary lives in the
gitignored `.tools/bin/`, which is a per-worktree install, so a worktree that has never
run `just initialize` fails `just lint` and `just check` until `just install-allium`
puts one there. The alternative was a gate that skipped itself whenever its tool was
absent, which asserts nothing.
[Decision 0005](../decisions/0005-project-managed-allium-cli.md) is the record.

Neither gate trusts the tool's exit code, because neither exit code means what this
project means by clean. `allium check` exits 0 on an `info` diagnostic —
`allium.field.unused` is one — and `allium analyse` keys its status on findings alone and
ignores diagnostics entirely, so a module that does not parse passes it with the `error`
sitting in the JSON it has just printed. `bg-run-allium` runs the subcommand,
prints its output whole, and asserts what the contract actually says: every module reports
an empty `diagnostics` array and an empty `findings` array. A diagnostic may be waived
only on the terms in
[Work with the specifications](../how-to/work-with-the-specs.md), which also names the one
waiver the modules carry; a finding cannot be waived at all.

Gate 7 does not trust a green run either. rustqual skips its architecture section without
a word when the section is switched off or misconfigured, and exits 0 over a directory that
does not exist; either way it reports every boundary as met. And its version decides what
it reports, so
`just metrics` first fails unless `rustqual --version` matches the pin in
`tools-source.txt`, rather than let a missing `.tools/bin/rustqual` fall through to
another on `PATH`. Then it runs rustqual twice against `rustqual.toml`, over
`crates/libpachinko` and over `crates/pachinko`, each with warnings as failures. The
module-boundary rules wait for there to be modules to order, as
[Layering](../explanation/layering.md) records, so there is no rule to probe yet; the
effect bans, which are boundary rules of a kind, are gate 8's, with a probe of their
own.
Nothing proves the complexity, cohesion and coupling sections are running with the numbers
written, and [Decision 0012](../decisions/0012-metrics-gate.md) records that as a risk it
accepted. Like gates 17 and 18, gate 7 needs a per-worktree binary: `just install-tools`
builds `.tools/bin/rustqual` from source, and a worktree without it fails the gate.

Gate 21 costs what gates 17 and 18 cost. The Quint CLI is an npm package in the gitignored
`tools/quint/node_modules/`, a per-worktree install that `just sync` leaves alone, so a
worktree that has never run `just initialize`, or last ran it before it installed the
CLI, fails `just check` until `just install-quint` puts the CLI there. `just lint` is
not affected, because gate 21 is no hook. The gate does not trust the install either.
Neither guard of the `quint` recipe checks the CLI for a `typecheck`, so
`scripts/check-quint.sh` does it first: it holds the version the installed package
records to the pin in `tools/quint/package.json`, and refuses a symlink at any of six
paths, from `tools/quint/node_modules` down to the entry point the recipe runs. It reads
that recorded version and does not hash the installed files. It also fails when `quint/`
holds no `.qnt` file, because a gate over zero files asserts nothing, and runs the offline
standard-library Quint helper unit tests (`test_verify_quint*.py` under `scripts/tests/`,
requiring `test_verify_quint_ceiling.py` and `test_verify_quint_model.py` to exist and
yield tests and excluding `test_ci_quint_exempt.py`, which runs under gate 22; failing on
a temporary directory that is not a writable directory or is inside a Git worktree, where
the runner they start refuses to work, a symlink, a non-regular `test_verify_quint*.py`
file, a `test_verify_quint*.py` whose name is not a Python module name, a test count that
is not a whole number from 1 up, or any failing, errored, skipped, expected-failure or
unexpected-success test). What it proves
stops at the types and those helper tests. No gate in `just check` runs `quint verify`, so a green `just check`
says nothing about what the Quint model verifies; in CI, the `quint-part` matrix runs
`just verify-quint-part` per part and `quint` runs `just verify-quint-join`, below:
[decision 0022](../decisions/0022-quint-model-of-the-queue.md) says what the model is for
and what a green run of that recipe shows,
[decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md) how pass and mutant
shards are cut by cost and how CI enforces the 20-minute ceiling, and
[decision 0021](../decisions/0021-project-managed-quint-cli.md) how the CLI is pinned.

## Gate 8: the effects bans

libpachinko performs no effect itself;
[Architecture](../explanation/architecture.md#gate-8-how-the-boundary-is-enforced) lists
the bans and explains the boundary, and
[Decision 0008](../decisions/0008-std-library.md) why a gate holds it. `just effects`
runs `scripts/check-effects.sh`, which applies to libpachinko alone.

The crate bans are a list at the top of the script, read against
`cargo tree -p libpachinko -e normal --all-features --target all --prefix none --locked
--offline`, which covers transitive and optional dependencies on every target. The
std-API bans are clippy's `disallowed-methods` and `disallowed-types` entries in
`crates/libpachinko/clippy.toml` whose reason begins `effect:`. The script runs offline,
in four checks:

0. `crates/libpachinko/clippy.toml`, less comments and its effect entries, still reads
   line for line as the root `clippy.toml`, which it shadows, and the root file holds no
   effect entry.
1. libpachinko names no banned crate, after a positive control that fails unless the
   tree names libpachinko itself, and uses no banned std API in three clippy passes:
   every feature, no default features, and every feature in the release profile.
2. The fixture under `tests/fixtures/effects-violation/` trips every ban exactly once,
   read by the same matchers checks 1 and 3 decide with, and its path dependencies under
   `deps/` and the `// ban:` tags on its breaks name exactly the two ban lists, so a ban
   deleted from one list but not the other fails the gate.
3. pachinko, linted with the root file, trips no std-API ban.

The script pins cargo's colour, progress bar, warnings level and debug assertions, so
the caller's settings cannot hide a finding. A lint cap in the caller's `RUSTFLAGS` or a
cargo config's `rustflags` is not overridden: the probe then sees nothing fire, fails,
and names that cause. Clippy lints only what its three passes compile, so the following
are left to review: code behind another target's `cfg`, such as `cfg(windows)`; code
under a mix of features none of the passes sets; code under `cfg(not(clippy))` or a
custom `cfg`; and a std item added after the inventory. By the maintainer's choice on
2026-10-24, another target's `cfg` stays review's, `std::env::consts` stays reachable,
because its items are compile-time constants rather than effects, and the crate bans
stay a denylist of eight names, not an allowlist.

A failure names the banned crate or std path and where it was found. Move the effect
behind a trait libpachinko defines, with the real implementation in `pachinko` and a fake
beside the trait; a banned crate a test needs belongs in the development dependencies.
The bans apply to libpachinko's own unit and integration tests too, by the maintainer's
choice on 2026-10-24, so a test that needs a real effect belongs under
`crates/pachinko/tests/`.

## Outside the gate

`test`, `build`, `audit`, `mutants`, `bench`, `loadgen`, `test-loadgen`, `fuzz`, `semver`,
`image`, `site`, `plan-spec`, `verify-quint`, `verify-quint-part`, `verify-quint-join`, `check-quint-ceiling`, `ci-changes`, `quint-needed` and `check-links-online` are recipes that `just check` does not run. `test` runs nextest
and the doctests in one go, which `coverage` and `test-doc` already cover between them;
`test-loadgen` runs the excluded crate's unit tests in CI's `loadgen` job, which keeps
the local gate's length;
`build` compiles what `clippy` and `features` already compile; `site` builds the API
reference that `doc` has proved, for
[Deploy to GitHub Pages](../how-to/deploy-to-github-pages.md); and `plan-spec` prints a
suggestion list for tests, which nothing asserts on. `check-links-online` needs the
network, and a check that can fail because a third party is down is not a gate. `audit`
is missing for the same reason: it reads the RustSec advisory database, and runs in a
workflow of its own. Mutation testing is a report because runtime grows with the
workspace and survivors require judgement; there is no score threshold. Benchmarks and the
load generator run by hand, because machine load makes a timing no gate, and fuzzing runs weekly in a
workflow of its own ([decision 0017](../decisions/0017-mutation-bench-and-fuzz.md));
`semver` is advisory before 1.0 ([decision 0016](../decisions/0016-release-process.md));
`image` needs Docker, which the source gate does not, so CI's `image` job builds the
image instead ([decision 0015](../decisions/0015-container-image.md)); `ci-changes` and
`quint-needed` are classifiers (`changes` runs `ci-changes` in CI, and local runs owe
`verify-quint` only when `just quint-needed` prints `verify-quint=true`,
[decision 0028](../decisions/0028-ci-quint-exempt-paths.md#amendment-of-2026-12-15-local-quint-verification)); and
`verify-quint` and `verify-quint-part` take minutes and need Apalache and the Rust
evaluator, whose installs reach the network, while `verify-quint-join` needs the Quint
CLI alone to verify receipts that `verify-quint-part` wrote, so CI runs each part in
`quint-part` and the join in `quint` (when non-exempt paths changed) and the local gate
keeps its length and needs no further install
([decision 0022](../decisions/0022-quint-model-of-the-queue.md)).
[Commands](commands.md) lists every recipe.

## When a gate fails

`just check` stops at the first gate that fails, so the last recipe it ran is the one
that failed. Rerun that one recipe on its own and read its first failure; fix the cause,
not the finding. Never disable a gate or lower a threshold to make a run green: a
suppression is one lint on one line, as
`#[expect(lint, reason = "...")]`. The `fix-quality` skill is the agent's procedure, and
[Troubleshooting](../operations/troubleshooting.md) has the messages that come up most.

| Gate | First move |
| --- | --- |
| `check-toolchain` | Put rustup's cargo first on `PATH`; `just install-toolchain` installs the pinned toolchain; unset `RUSTUP_TOOLCHAIN` or run `rustup override unset`. |
| `lock-check` | A manifest changed without its lockfile: `just lock`, then commit both. A moved Quint CLI also needs the Apalache pin and the evaluator pin reviewed and each `quint=` edited, as [Moving the Apalache pin](../how-to/maintain-dependencies.md#moving-the-apalache-pin) and [Moving the evaluator pin](../how-to/maintain-dependencies.md#moving-the-evaluator-pin) describe; a platform added to pixi needs its evaluator hash, and the installer a mapping from that platform's `node` platform and architecture to its asset. A line naming `tools/smolvm/smolvm.txt` names the key to fix, as [Moving the smolvm pin](../how-to/maintain-dependencies.md#moving-the-smolvm-pin) writes it, and a line naming `tools/quint-studio/studio.txt` the same, as [Quint Studio](../how-to/maintain-dependencies.md#quint-studio) writes it. A cold Cargo cache fails too: `just sync` fills it. |
| `lint` | Read which hook failed. `just fix` repairs what the mutating configuration can. |
| `fmt-check`, `toml-check` | `just fix`, or `just format` for these two alone. |
| `clippy` | Fix the code. `just fix` applies clippy's own suggestions, then the rest is by hand. |
| `metrics` | Split the function, type or module that crossed a threshold. A version mismatch: `just install-tools`. |
| `effects` | Move the effect behind a trait libpachinko defines, with the real implementation in `pachinko` and a fake beside the trait. |
| `features` | Fix the combination the output names. |
| `test-doc`, `coverage` | Fix the failing test or example; below the floor, test the uncovered lines or remove them. |
| `test-doc-default` | A doc example that passes under `test-doc` but fails here uses the `testing` feature: guard those lines with `# #[cfg(feature = "testing")] {` and `# }`. If it fails before any doctest runs, a dependency or dev-dependency of the named package enables libpachinko's `testing` feature: remove it, because a doctest built with it no longer proves the default build. |
| `doc` | Document the item, or repair the link rustdoc names. |
| `deny` | Replace the dependency whose licence, source or name is refused. |
| `deps-unused` | Remove the dependency; `just fix` runs `cargo shear --fix`. |
| `check-docs`, `check-agents` | The [Documentation contract](documentation-contract.md) or the [Agent contract](agent-contract.md) names the rule; a diagram mismatch or missing SVG is fixed by `just diagrams`, and an extra SVG under `docs/` by adding it to `scripts/diagrams.py` or removing it. |
| `check-specs`, `analyse-specs` | `just install-allium` if the binary is missing; otherwise fix the module. |
| `snapshots-check` | `just snapshots-review`, or `just snapshots-accept` and read the diff before committing. |
| `check-quint` | Read the gate's own line, which starts `check-quint:`. One that ends `run just install-quint`: the Quint CLI is missing, linked or not the pinned version, so run that recipe, after removing the link itself where the line names a symlink. `<file> does not typecheck`: `just quint typecheck <file>` failed, and the output above the line says why. Fix the module where Quint reports an error in it; where the CLI itself did not start, the module is not at fault, and [Troubleshooting](../operations/troubleshooting.md), which has the messages, says what to repair. `the temporary directory <dir> is not a writable directory` or `the temporary directory <dir> is inside a Git worktree`: set `TMPDIR` to a writable directory outside any worktree. `helper unit tests under scripts/tests/ failed`: read the `unittest` output above the line and fix `scripts/verify-quint-model.py`, `scripts/verify-quint.sh`, `.github/workflows/ci.yml`, `quint/costs.txt` or the test. |
| `test-ci-changes` | Fix `scripts/ci_quint_exempt.py`, `scripts/quint_needed.py` or `scripts/shell_fences.py`, or classify a new tracked file in `scripts/quint-exempt-paths.txt` or `scripts/quint-local-paths.txt` and update its pin test in `scripts/tests/test_ci_quint_exempt.py` or `scripts/tests/test_quint_needed.py` together under [decision 0028](../decisions/0028-ci-quint-exempt-paths.md)'s maintenance rules. |
| `check-clean` | Find the recipe that wrote the file. A recipe that changes the worktree is a defect in that recipe. |

`just lock`, `just sync`, `just install-toolchain`, `just install-tools`,
`just install-allium`, `just install-quint`, `just install-apalache`,
`just install-quint-evaluator`, `just install-smolvm`, `just install-quint-studio`,
`just smolvm` and `just studio` reach the network, and an agent runs them only when its
task authorises it. No gate runs smolvm or its installer, or Studio or its installer; of
Studio, gate 2 reads only its pin file.

## What the hook gate contains

`just lint` runs `.pre-commit-config.yaml` over every tracked file, then again over every
untracked file Git does not ignore, because prek's `--all-files` reads tracked files only.
This is the read-only configuration, and it is the one installed as the pre-commit hook.

The second run reads the untracked list from a file outside the worktree, so a failing
`git ls-files` fails the recipe, and it stages nothing: `git add -N` would make
`--all-files` see the file, but it changes the index `just check` snapshots. The
trade-off is that an untracked scratch file outside `ai_tmp/`, such as notes at the
repository root, is linted too, so a fault in it fails `just lint` and `just check` until
it moves under `ai_tmp/` or into `.git/info/exclude`. A hook that takes no file names
whose `files` pattern matches an untracked path runs twice. prek hands paths to its hooks
without `--`, so an untracked path that begins with `-`, such as `--help`, would reach a
hook as an option: the second run names it and fails rather than check it, and still
checks the other untracked files. The second run reaches every hook that reads the files
it is given, but `check-added-large-files` reads staged files only, whatever files it is
given, so an untracked file over its limit passes `just lint` and fails at the commit
that stages it. A fresh checkout in CI has no
untracked file, so the second run never happens there.

| Hook | Checks |
| --- | --- |
| `fmt-check`, `toml-check`, `deps-unused` | Gates 4, 5 and 14, when a Rust file, a TOML file or a manifest is among the files. Each runs through its `just` recipe: a git hook does not inherit the `Justfile`'s `PATH`, so routing through the recipe is what lets it find the environment's tools, and it keeps each tool's arguments in one place. |
| `validate-docs`, `validate-agents` | The two contracts, so a hook catches them before the aggregate does. |
| `diagrams` | The SVG half of gate 15. Runs on every commit (`always_run`) because a commit that only deletes an SVG passes a `files` filter nothing; it reads the worktree, not the index, so an up-to-date SVG left out of the commit but still on disk passes here and fails in CI. |
| `check-specs`, `analyse-specs` | The specifications, through `allium`. Needs the pinned binary; see above. |
| `editorconfig-checker` | Whitespace, line endings, final newlines. |
| `markdownlint-cli2` | Markdown structure. |
| `typos` | Spelling, excluding the lockfiles and commit ids (lowercase hex tokens containing a digit). |
| `lychee` | Link targets, offline. |
| `shellcheck` | The shell scripts under `scripts/`. |
| `shell-fences` | The `sh` and `bash` fences (taking the first word of the info string as the language, failing closed on unknown or untagged fences) in `.scratch/tickets/CONVENTIONS.md`, `.scratch/tickets/README.md` and every ticket under `.scratch/tickets/` whose frontmatter `status:` is not `done`, through `scripts/shell_fences.py` (which checks whatever paths it is passed; the hook's `files:` key in `.pre-commit-config.yaml` scopes it to `.scratch/tickets/` and leaves the other series under `.scratch/` outside it), using the `shellcheck` hook's pinned binary with `-o check-extra-masked-returns`, and enforcing the canonical one-line `just quint-needed` conditional on any non-comment line running the exact recipe `just verify-quint` ([decision 0028](../decisions/0028-ci-quint-exempt-paths.md#amendment-of-2026-12-15-local-quint-verification)). |
| `actionlint` | Every GitHub Actions workflow, its structure only — see below. |
| `ripsecrets` | Credential material, with its output suppressed so a match is never logged. |
| Builtin `check-*` | Large files, case conflicts, merge markers, JSON, TOML, YAML, private keys, shebangs. |

The four contract and specification hooks run their `bg-*` scripts through
`pixi run --frozen`, because a git hook does not inherit the `Justfile`'s `PATH`, and a
bare `pixi run` could rewrite `pixi.lock` from inside a commit. Clippy is deliberately not
a hook: a cold build over every target blocks a commit for minutes, so it is gate 6 and a
CI step instead.

Third-party hooks are pinned to commit SHAs with a version comment beside each.

One gap is worth knowing about rather than being surprised by. `actionlint` analyses a
`run:` block by handing it to `shellcheck`, and it reports nothing at all when it cannot
find `shellcheck` on its own `PATH`. Under `prek` each hook gets its own environment, so
the `shellcheck` hook above is not the one `actionlint` can see, and the shell
embedded in a workflow goes unread. Every `run:` in this repository's workflows and its
setup action is a single line, nearly all of them one `just` recipe, except the two blocks
in `release.yml`: its `verify` job's tag check and its `publish` job's recheck. Both
passed `shellcheck -s bash` by hand on 2026-10-24. A block of more than a line added to a
workflow, or a change to those two, deserves `shellcheck` by hand until the gap is closed.

## The mutating counterpart

`.pre-commit-fix.yaml` holds the hooks that write: `cargo fmt`, `taplo fmt`,
`cargo shear --fix`, end-of-file and trailing-whitespace repair, and
`markdownlint --fix`. It is never installed as a hook and runs only from `just fix`, which
runs it twice over every tracked file and twice over every untracked file Git does not
ignore, as `lint` reads them; an untracked path that begins with `-` stops it there, named, as
it fails `lint`. The trailing-whitespace fixer skips the Markdown under
`.scratch/tickets/`: a hand-back quotes command output verbatim, trailing spaces included.
`.editorconfig` already leaves Markdown's trailing whitespace alone, and markdownlint's
MD009 still reports, and `markdownlint --fix` still repairs, a trailing space in ticket
prose.
`cargo clippy --fix` is not among them: it needs a full build and permission to touch a
dirty tree, so it is a line in the `fix` recipe itself.

## In continuous integration

`.github/workflows/ci.yml` runs the same recipes in eight gate jobs on Ubuntu, on pull
requests (`opened`, `synchronize`, `reopened` and `edited`, so that a change of
a pull request's base branch turns `check` red until a push, or until it is closed and reopened), pushes to `main` and
`workflow_dispatch`. Each starts with the repository's composite setup action, which
installs the pixi environment and, unless passed `pixi-only: 'true'`, the toolchain, the
tools `tools.txt` and `tools-source.txt` pin, the cargo caches, `just sync` and the hook
environments. `changes`, `quint-part` and `quint` pass `pixi-only: 'true'` because none
needs Rust, `.tools` or `prek` ([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)).

| Job | Runs |
| --- | --- |
| `changes` | `fetch-depth: 2`, `pixi-only: 'true'`: fails a run that a change of base branch started, since GitHub may give it the merge with the old base (push, or close and reopen, for a run on the new one); on `pull_request`, requires `HEAD == GITHUB_SHA` with two parents, adds a detached git worktree of `HEAD^1` under `$RUNNER_TEMP`, and runs `HEAD^1`'s `just ci-changes` (`scripts/ci_quint_exempt.py` and `scripts/quint-exempt-paths.txt`) via `just --justfile "$wt/Justfile" --working-directory "$wt"` on `HEAD^1` and `HEAD`, falling back to `quint=true` if `HEAD^1` lacks the `Justfile`, recipe or script; on any other event, runs `just ci-changes` in the checkout (`quint=true`); checks exact output bytes with `cmp` before writing `$GITHUB_OUTPUT`, removes the worktree, and runs `check-clean` |
| `rust` | `check-toolchain`, `lock-check`, `fmt-check`, `toml-check`, `clippy`, `metrics`, `effects`, `features`, `test`, `test-doc-default`, `snapshots-check`, `doc`, `deps-unused` |
| `coverage` | `coverage`, then uploads `lcov.info` as an artifact kept for seven days |
| `deny` | `deny` |
| `documents` | `install-allium`, `install-quint`, `lint`, `check-docs`, `check-agents`, `check-specs`, `analyse-specs`, `check-quint`, `test-ci-changes` |
| `loadgen` | `test-loadgen`, the excluded `loadgen/` crate's unit tests; the setup action's Rust cache does not save `loadgen/target/`, so it compiles loadgen's dependencies cold |
| `quint-part` | needs `changes`, `pixi-only: 'true'`, skipped cleanly on a `pull_request` where `changes` succeeded with `quint=false` (and also skipped, turning `check` red, when `changes` fails, is cancelled or is skipped): matrix listing every part `quint/verify.txt` gives, one leg each (today 27 legs: 22 pass shards and 4 mutant shards cut by measured cost from `quint/costs.txt`, and the witnesses), `fail-fast: false`, thirty-minute timeout per leg: first records the job start epoch in `$RUNNER_TEMP/quint-job-start` before checkout, then runs `install-quint`, `install-apalache`, `install-quint-evaluator`, `verify-quint-part` (runs `verify`), `check-clean`, uploads that part's version-2 receipt artifact with `overwrite: true` (kept for seven days), and last runs `check-quint-ceiling` to fail the leg if elapsed time reaches 1170 s (decision 0022's 1200 s ceiling less a 30 s buffer for GitHub's own job setup and post steps; [decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)); no cache holds the installs, and each checks what it downloads against its pin |
| `quint` | needs `changes` and `quint-part`, `pixi-only: 'true'`, skipped cleanly on a `pull_request` where `changes` succeeded with `quint=false` (and also skipped, turning `check` red, when `changes` or `quint-part` fails, is cancelled or is skipped), thirty-minute timeout: first records the job start epoch in `$RUNNER_TEMP/quint-job-start` before checkout, runs `install-quint` alone (runs no `verify` and installs neither Apalache nor the evaluator), downloads the `quint-receipt-*` artifacts into one directory, runs `verify-quint-join` (checking both pass and mutant cost cuts, five fixed digests and version-2 receipts) and `check-clean`, and last runs `check-quint-ceiling` at the same 1170 s limit ([decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)) |

A ninth gate job, `image`, runs no recipe and no setup action: it builds the container
image with Docker, loads it without pushing it, and runs it once
([decision 0015](../decisions/0015-container-image.md)). A tenth job, `check`, needs all
nine and runs no recipe: it fails unless `changes`, `rust`, `coverage`, `deny`,
`documents`, `image` and `loadgen` all succeeded AND either both `quint-part` and `quint`
succeeded or, on a `pull_request` where `changes` output `quint=false`, both `quint-part`
and `quint` were skipped ([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)).
A leg left out of `quint-part`'s matrix has no result in `needs`, so it is caught by
`quint` (the join) failing for the missing receipt, not by `check`'s `needs`.
`check` exists so that branch protection can name one check that never changes. A gate job
added later both joins `check`'s `needs` and adds its own `!= 'success'` line to `check`'s
expression, and protection stays as it is. An eleventh, `semver`, runs
`just semver` on pull requests only; it is advisory before 1.0 and is not among `check`'s
`needs` ([decision 0016](../decisions/0016-release-process.md)).

A newer run of `ci.yml` on the same ref cancels the one still in progress, on `main` as on
a branch, by the maintainer's choice on 2026-10-24.

The mapping is not one to one. `rust` runs `test`, where the gate runs `test-doc` and
`coverage`, and runs `test-doc-default` as the gate does; `lint` and `test-ci-changes` run
in `documents`; `changes` runs `ci-changes`,
`loadgen` runs `test-loadgen`, `quint-part` runs `verify-quint-part` (running `verify`)
and `check-quint-ceiling`, and `quint` runs `verify-quint-join` (running no `verify`) and
`check-quint-ceiling`, none of which `just check`
runs; and each gate job that runs recipes runs `check-clean` after them (a `quint-part`
leg then uploads its receipt and runs `check-quint-ceiling`, and `quint` runs
`check-quint-ceiling`), so a recipe that leaves a change `git status` shows, or an untracked
file, fails in CI (except `check-quint-ceiling`, which is ruled the last step, comes after
`check-clean` and writes nothing); `just check` also compares each file's bytes before and after. Past the composite
setup action, `changes`'s git worktree and `cmp` check, `quint-part`'s and `quint`'s
pre-checkout `date +%s` start-time step, and `image`'s Docker
steps, nothing in `ci.yml` runs a command that does not exist in the `Justfile`.
`fuzz.yml` is described in [Testing](testing.md#fuzzing), and `release.yml`, whose jobs
run git, an inline check and `gh release create` as well as `just check`, in
[decision 0016](../decisions/0016-release-process.md).

`.github/workflows/audit.yml` runs `just audit` on every pull request, weekly, and by
hand. It is never a required check: a fetch of the advisory database can fail for reasons
that have nothing to do with the diff.

`.github/workflows/mutants.yml` runs `just mutants` every Monday at 07:00 UTC and by
hand, with a thirty-minute timeout. It uploads `mutants.out/` even after a failure unless
cancelled, retaining reports for 28 days. It runs on no pull request, is never required,
and is never among `check`'s `needs`. Raise the timeout when the mutation step takes
more than half of it.

`.github/workflows/pages.yml` runs on every push to `main`, and by hand. Its `build` job
runs `check-toolchain` and `site` after the same setup action and uploads `target/doc`;
its `deploy` job publishes that to GitHub Pages, and only from `main`. It is not a gate:
neither job is among `check`'s `needs`, so it is never a required check, and a
deployment that fails blocks no merge.
[Deploy to GitHub Pages](../how-to/deploy-to-github-pages.md) has the procedure.

## On `main`

`main` is protected, and one check, `check`, must pass before a branch merges into it.
That is the aggregate job above, which fails unless `changes`, `rust`, `coverage`, `deny`,
`documents`, `image` and `loadgen` all succeeded and either `quint-part` and `quint` both
succeeded or, on an exempt pull request where `changes` output `quint=false`, both were
skipped ([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)); a new gate job
both joins its `needs` and adds its own `!= 'success'` line to `check`'s expression, so
the protection itself never changes. `audit`, `mutants` and `semver` are never required.

The branch is not required to be up to date with `main` first, and no review is required —
neither earns its cost on a repository with one author. Force pushes and deletion are
refused. Administrators are not bound by the rule, so the direct push remains available
when it is genuinely wanted; the protection is there to stop an unproved merge, not to stop
the author.

A push to `main` publishes the API reference through `pages.yml`. That deployment is not
a gate and not a required check.

## Related pages

- [Commands](commands.md)
- [Architecture](../explanation/architecture.md)
- [Quality philosophy](../explanation/quality-philosophy.md)
- [Documentation contract](documentation-contract.md)
- [Agent contract](agent-contract.md)
- [Troubleshooting](../operations/troubleshooting.md)
- [Decision 0008](../decisions/0008-std-library.md)
- [Decision 0009](../decisions/0009-rust-quality-gate.md)
- [Decision 0012](../decisions/0012-metrics-gate.md)
- [Decision 0028](../decisions/0028-ci-quint-exempt-paths.md)
- [Decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)
