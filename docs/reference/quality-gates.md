---
title: "Quality gates"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [quality_gate_reference]
requires: []
---

# Quality gates

`just check` runs all 24 read-only gates in order. It hashes every unignored file before
starting and after each recipe; a recipe that writes files is a defect. Success prints
`All checks passed and the worktree is unchanged.`

On failure, `just check` stops at the failing gate. Rerun that recipe alone and read its
first error.

## Gates in order

| Order | Recipe | Proves | First move when it fails |
| --- | --- | --- | --- |
| 1 | `check-toolchain` | `cargo` is rustup's proxy on `rust-toolchain.toml` | Put `~/.cargo/bin` first on `PATH`; unset `RUSTUP_TOOLCHAIN` |
| 2 | `lock-check` | Both lockfiles agree with their manifests | `just lock`; on a cold cache, `just sync` |
| 3 | `lint` | Pre-commit hooks pass on tracked and unignored untracked files | `just fix`, then fix the named hook |
| 4 | `fmt-check` | Rust files match `rustfmt` output | `just fix` |
| 5 | `toml-check` | TOML files are formatted and pass `taplo` lint | `just fix` |
| 6 | `clippy` | No lint warnings in any target, with every feature | Fix the code |
| 7 | `metrics` | Complexity, cohesion, coupling and size fit `rustqual.toml` | Split the item; on a version mismatch, `just install-tools` |
| 8 | `effects` | `libpachinko` and `record-queue` use no banned crate or `std` API, and every ban fires | Move the effect behind a trait |
| 9 | `features` | Every combination of features compiles | Fix the named combination; on a version mismatch, `just install-tools` |
| 10 | `test-doc` | Every doc example passes with all features | Fix the example or the item |
| 11 | `coverage` | Unit and integration tests pass, covering at least 90% of lines | Test the line, or delete it if nothing can reach it |
| 12 | `doc` | The API reference builds without warnings | Document the item or repair the link |
| 13 | `public-api` | Public types are `Send`, `Sync`, `Clone` with no lifetime; `Error` types are enums; public items have asserting doc examples | Add the trait impl, convert to an enum, or add an asserting doc example |
| 14 | `deny` | Shipped dependencies pass licence, source and ban checks | Replace the dependency |
| 15 | `deps-unused` | No crate declares an unused dependency | Remove it |
| 16 | `check-docs` | Markdown, spelling, local links, the doc contract and SVGs pass | [Documentation contract](documentation-contract.md); for an SVG, `just diagrams` |
| 17 | `check-agents` | The agent contract, Justfile metadata, recipe links and script unit tests pass | [Agent contract](agent-contract.md) |
| 18 | `check-specs` | `alliumpy gate` reports no diagnostic of any severity, no finding and no unreadable file across `docs/specs/` and `crates/record-queue/specs/`, and `scripts/check_specs.py` rejects stale or malformed waivers and bad config references | Fix the module, waiver, or config reference |
| 19 | `snapshots-check` | Every snapshot matches, and a test uses each `.snap` file | Fix the code; if you meant the change, `just snapshots-accept`, then read the diff |
| 20 | `test-doc-default` | Every doc example passes with default features, without `testing` | Guard the lines with `# #[cfg(feature = "testing")]` |
| 21 | `py-lint` | Python bindings and tests pass `ruff` lint and format checks | `just fix` |
| 22 | `py-typecheck` | Python bindings, tests, and `.pyi` stubs pass `ty check` | Fix the types or stubs |
| 23 | `py-test` | PyO3 wheel builds offline into `target/` and `pytest` passes | Fix the bindings or tests |
| 24 | `check-clean` | The run changed nothing in the worktree | Fix the recipe that wrote |

## Gate principles

- A gate must be able to fail; an untested ban proves nothing, as gates 8 and 13 show.
- Fix the cause; never lower a threshold. Suppress one lint with
  `#[expect(lint, reason = "...")]`, or adjust a wrong rule in config with a comment.
- A secret found by `ripsecrets` is removed, never allowlisted.
- Delete unreachable lines instead of writing contrived tests.
- The binary's `main()` function counts towards coverage, because
  `crates/pachinko/tests/binary.rs` runs the built binary.
- Every gate should trace to a decision. If one does not, ask the maintainer; never remove
  it yourself.

## Lockfile exceptions and gate setup

Gates that resolve Cargo dependencies pass `--locked`, with one exception: the snapshot
recipes, because `cargo-insta` cannot forward `--locked`; they run `lock-check` first and
run offline.

Gates 7 and 9 need per-worktree binaries in `.tools/bin`; a missing tool fails the gate
rather than skipping.

Gates 4, 5, 15 to 18, 21, and 22 also run in gate 3 so each names its own failure. Gate 3
also runs `dependency-policy` (decision 0007, crate direction, and mirrored lint parity),
`check-pins` (workflow, hook, pixi and nextest pins), `no-allow-attributes` (all `allow`
forms in `crates/`), `no-expect-unsafe-code` (no `expect(unsafe_code)` bypass in
`crates/`), `thiserror-error-enum` (no hand-written `Error` impls), and
`allium-bare-created` (no `let`-bound `Entity.created(` in `docs/specs/` or
`crates/*/specs/`). Clippy stays out of hooks because a cold build blocks commits for
minutes. Untracked files outside `ai_tmp/` can fail gate 3. Under `prek`, `actionlint`
cannot see `shellcheck`, so run `shellcheck` by hand on multi-line `run:` blocks.

| Rules | Owner |
| --- | --- |
| Clippy lints | [`Cargo.toml`](../../Cargo.toml) |
| Metric limits | [`rustqual.toml`](../../rustqual.toml) and [decision 0012](../decisions/0012-metrics-gate.md) |
| Pre-commit hooks | [`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) |
| Licences, sources and bans | [`deny.toml`](../../deny.toml) |
| Effects bans and test placement | [decision 0008](../decisions/0008-std-library.md) |
| Public API checks | [`scripts/check_public_api.py`](../../scripts/check_public_api.py) and [decision 0039](../decisions/0039-rules-live-in-checks.md) |
| Specification waivers and config references | [`scripts/check_specs.py`](../../scripts/check_specs.py) and [decision 0040](../decisions/0040-alliumpy-as-the-allium-checker.md) |
| Python bindings and gates | [`crates/record-queue-py/pyproject.toml`](../../crates/record-queue-py/pyproject.toml) and [decision 0041](../decisions/0041-record-queue-crate-and-python-bindings.md) |

A new gate 8 ban needs a list entry and one break in `tests/fixtures/effects-violation/`,
or gate 8 fails. Gate 13 proves each of its rules once against
`tests/fixtures/public-api-violation/`.

## Continuous integration

Three gate jobs start together with no `needs`
([decision 0042](../decisions/0042-parallel-ci-check-watchers.md)):

| Job | Runs | Blocks a merge |
| --- | --- | --- |
| `check` | Base-change guard, gates 1, 2, 4, 6 to 9, 11 to 15, 19, 20, 23, 24, `test` instead of `test-doc`, `lcov.info` upload, and the sibling-job waiter | yes, sole required check |
| `lint` | `lint-no-rust` (gate 3 minus `fmt-check` and `deps-unused`, covering gates 5, 16 to 18 except script unit tests, 21 and 22), script unit tests (`tests/scripts`), and `check-clean` | via `check` |
| `image` | Builds and runs the Docker image | via `check` |
| `semver` | `just semver` on pull requests | no |
| `audit` | `just audit` on pull requests and weekly | no |
| `mutants` | `just mutants` weekly | no |

`check` runs its own gates first, uploads `lcov.info`, runs `just check-clean`, and then
runs [`scripts/wait_ci_jobs.py`](../../scripts/wait_ci_jobs.py). That script polls this run
attempt's jobs from the GitHub Actions API and fails closed unless every job in
`REQUIRED_JOBS` (`lint` and `image`) is present and every job entry listed in the attempt
except `check` and `semver` finishes with conclusion `success`. Any other conclusion fails
at once; API errors, truncated pages, wrong attempt numbers, or missing jobs retry until
the deadline and then fail.
[`tests/scripts/test_wait_ci_jobs.py`](../../tests/scripts/test_wait_ci_jobs.py) fails
unless every job in [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) is listed
in `REQUIRED_JOBS` or `EXEMPT_JOBS` and no gate job uses `needs`. Always use "Re-run
failed jobs" or "Re-run all jobs", never a single job: because `check` has no `needs`,
re-running one sibling job alone is expected not to re-run `check` (not triggered in
testing).

`check` runs `Swatinem/rust-cache` and `cargo fetch --locked` only when `Cargo.lock`
contains a `source =` line, which means the workspace has an external dependency.

CI splits gate 3 (`just lint`) across two jobs so `lint` needs no Rust toolchain. `lint`
runs `just lint` with `PREK_SKIP` set to `fmt-check,deps-unused` alongside the
`tests/scripts` unit tests; `check` runs `just fmt-check` and `just deps-unused`. One list
in [`scripts/ci-gates.sh`](../../scripts/ci-gates.sh) owns the skipped hooks, and
[`tests/scripts/test_ci_gates.py`](../../tests/scripts/test_ci_gates.py) verifies that
every skipped hook runs in `check`.

Changing a pull request's base branch fails `check` before checkout until you push, or
close and reopen ([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)).

## Adding a gate

Every recipe listed under `recipes` in [`pyproject.toml`](../../pyproject.toml) must run in
CI; [`tests/scripts/test_ci_gates.py`](../../tests/scripts/test_ci_gates.py) fails
`script-tests` if a recipe is forgotten. To add a gate:

1. Add the recipe to [`Justfile`](../../Justfile).
2. Add it to `recipes` in [`pyproject.toml`](../../pyproject.toml).
3. Add it to a gate track in [`scripts/ci-gates.sh`](../../scripts/ci-gates.sh) and
   [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) (or as a named step there).
   If you add a new gate job in `ci.yml`, keep it free of `needs` and add its name to
   `REQUIRED_JOBS` in [`scripts/wait_ci_jobs.py`](../../scripts/wait_ci_jobs.py).
