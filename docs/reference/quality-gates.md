---
title: "Quality gates"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [quality_gate_reference]
requires: []
---

# Quality gates

`just check` runs all 31 read-only gates in order. It hashes every unignored file before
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
| 8 | `effects` | `libpachinko`, `pocket` and `record-queue` use no banned crate or `std` API, and every ban fires | Move the effect behind a trait |
| 9 | `features` | Every combination of features compiles | Fix the named combination; on a version mismatch, `just install-tools` |
| 10 | `test-doc` | Every doc example passes with all features | Fix the example or the item |
| 11 | `coverage` | Unit and integration tests pass, covering at least 90% of lines | Test the line, or delete it if nothing can reach it |
| 12 | `doc` | The API reference builds without warnings | Document the item or repair the link |
| 13 | `public-api` | Public types are `Send`, `Sync`, `Clone` with no lifetime; `Error` types are enums; public items have asserting doc examples | Add the trait impl, convert to an enum, or add an asserting doc example |
| 14 | `deny` | Shipped dependencies pass licence, source and ban checks | Replace the dependency |
| 15 | `deps-unused` | No crate declares an unused dependency | Remove it |
| 16 | `check-docs` | Markdown, spelling, local links, the doc contract and SVGs pass | [Documentation contract](documentation-contract.md); for an SVG, `just diagrams` |
| 17 | `check-agents` | The agent contract, Justfile metadata, recipe links and script unit tests pass | [Agent contract](agent-contract.md) |
| 18 | `check-specs` | `alliumpy gate` reports no diagnostic of any severity, no finding and no unreadable file across `docs/specs/` on its own, and `crates/libpachinko-py/specs/`, `crates/pocket/specs/`, `crates/record-queue/specs/` and `crates/record-queue-py/specs/`, and `scripts/check_specs.py` rejects stale or malformed waivers, bad config references, and bad names in `pachinko.allium` or the [layer map](spec-layer-map.md) | Fix the module, waiver, config reference, or map |
| 19 | `snapshots-check` | Every snapshot matches, and a test uses each `.snap` file | Fix the code; if you meant the change, `just snapshots-accept`, then read the diff |
| 20 | `test-doc-default` | Every doc example passes with default features, without `testing` | Guard the lines with `# #[cfg(feature = "testing")]` |
| 21 | `py-lint` | Python bindings and tests pass `ruff` lint and format checks | `just fix` |
| 22 | `py-typecheck` | Python bindings, tests, and `.pyi` stubs pass `ty check` | Fix the types or stubs |
| 23 | `py-test` | Both PyO3 wheels build offline into `target/`, and `pytest` passes for each package | Fix the bindings or tests |
| 24 | `gleam-fmt-check` | Gleam files match `gleam format` | `just gleam-format` |
| 25 | `gleam-manifest-check` | `gleam.toml`, `manifest.toml` and the fetched Hex packages agree | Do what the message says: relock, or `just sync` |
| 26 | `gleam-build` | The Gleam code compiles without a warning | Fix the code |
| 27 | `gleam-lint` | `glinter` reports nothing in `gleam/src` and `gleam/test`, and read every file | Fix the code |
| 28 | `gleam-test` | The Gleam tests pass | Fix the code or the test |
| 29 | `gleam-blackbox` | The started Gleam service answers over HTTP as the specification and the [HTTP API](http-api.md) say | Fix the code or the test |
| 30 | `gleam-spec-coverage` | Each rule, guarantee and invariant of `pachinko.allium` has a test in `gleam/SPEC_COVERAGE.md`, and each test named there runs | Cite the test, or write it |
| 31 | `check-clean` | The run changed nothing in the worktree | Fix the recipe that wrote |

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

Gleam has no locked mode: it rewrites a stale `manifest.toml` and fetches a missing
package, and exits 0. So gates 26 to 29 run gate 25 first, and fail if the file changed.

There is no floor for the coverage of the Gleam code. `just gleam-coverage` reports the
lines that its tests run, outside the gate
([decision 0044](../decisions/0044-gleam-toolchain-and-packages.md)).

Gates that resolve Cargo dependencies pass `--locked`, with one exception: the snapshot
recipes, because `cargo-insta` cannot forward `--locked`; they run `lock-check` first and
run offline.

Gates 7 and 9 and the Gleam gates need per-worktree binaries in `.tools/bin`; a missing tool fails the gate
rather than skipping.

Gates 4, 5, 15 to 18, 21, 22, 24, 25 and 30 also run in gate 3 so each names its own failure. Gate 3
also runs `dependency-policy` (decision 0007, crate direction, and mirrored lint parity),
`check-pins` (workflow, hook, pixi and nextest pins), `no-allow-attributes` (all `allow`
forms in `crates/`), `no-expect-unsafe-code` (no `expect(unsafe_code)` bypass in
`crates/`), `thiserror-error-enum` (no hand-written `Error` impls outside
`crates/record-queue/`), and `allium-bare-created` (no `let`-bound `Entity.created(` in
`docs/specs/` or `crates/*/specs/`). Clippy stays out of hooks because a cold build blocks commits for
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
| Specification waivers, config references, the board's names and the layer map | [`scripts/check_specs.py`](../../scripts/check_specs.py) and [decision 0040](../decisions/0040-alliumpy-as-the-allium-checker.md) |
| Gleam lints, packages and gates | [`gleam/gleam.toml`](../../gleam/gleam.toml) and [decision 0044](../decisions/0044-gleam-toolchain-and-packages.md) |
| Python bindings and gates | `pyproject.toml` in [`crates/record-queue-py`](../../crates/record-queue-py/pyproject.toml) and [`crates/libpachinko-py`](../../crates/libpachinko-py/pyproject.toml), and [decision 0041](../decisions/0041-record-queue-crate-and-python-bindings.md) |

A new gate 8 ban needs a list entry and one break in `tests/fixtures/effects-violation/`,
or gate 8 fails. Gate 13 proves each of its rules once against
`tests/fixtures/public-api-violation/`.

## Continuous integration

| Job | Runs | Blocks a merge |
| --- | --- | --- |
| `rust` | Gates 1, 2, 6 to 9, 12 to 14, 19, 20, 31, and `test` instead of `test-doc` | via `check` |
| `coverage` | Gate 11, `lcov.info` upload, and `check-clean` | via `check` |
| `lint` | Gate 3, which covers gates 4, 5, 15, 16, 18, 21, 22, 24, 25 and 30; gate 17, for the script unit tests; and `check-clean` | via `check` |
| `image` | Builds and runs the Docker image | via `check` |
| `python` | Gates 1, 23 and 31 | via `check` |
| `gleam` | Gates 26 to 29 and 31 | via `check` |
| `check` | Requires `rust`, `coverage`, `lint`, `image`, `python`, and `gleam` | yes, sole required check |
| `semver` | `just semver` on pull requests | no |
| `audit` | `just audit` on pull requests and weekly | no |
| `mutants` | `just mutants` weekly | no |

Changing a pull request's base branch fails `check` until you push, or close and reopen
([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)).
[Decision 0042](../decisions/0042-plain-ci-jobs.md) explains why the jobs use plain steps.

## Adding a gate

CI lists recipes manually, so omitted gates run locally only. To add one:

1. Add the recipe to [`Justfile`](../../Justfile).
2. Add it to `recipes` in [`pyproject.toml`](../../pyproject.toml).
3. Add a step to [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml).
