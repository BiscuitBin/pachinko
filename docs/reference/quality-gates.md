---
title: "Quality gates"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [quality_gate_reference]
requires: []
---

# Quality gates

`just check` runs all 21 read-only gates in order. It hashes every unignored file before
starting and after each recipe; a recipe that writes files is a defect. Success prints
`All checks passed and the worktree is unchanged.`

On failure, `just check` stops at the failing gate. Rerun that recipe alone and read its
first error. See [`fix-quality`](../../.agents/skills/fix-quality/SKILL.md) and
[Troubleshooting](../operations/troubleshooting.md).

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
| 8 | `effects` | `libpachinko` uses no banned crate or `std` API, and every ban fires | Move the effect behind a trait |
| 9 | `features` | Every combination of features compiles | Fix the named combination |
| 10 | `test-doc` | Every doc example passes with all features | Fix the example or the item |
| 11 | `coverage` | Unit and integration tests pass, covering at least 90% of lines | Test the line, or delete it if nothing can reach it |
| 12 | `doc` | The API reference builds without warnings | Document the item or repair the link |
| 13 | `deny` | Shipped dependencies pass licence, source and ban checks | Replace the dependency |
| 14 | `deps-unused` | No crate declares an unused dependency | Remove it |
| 15 | `check-docs` | Markdown, spelling, local links, the doc contract and SVGs pass | [Documentation contract](documentation-contract.md); for an SVG, `just diagrams` |
| 16 | `check-agents` | The agent contract holds | [Agent contract](agent-contract.md) |
| 17 | `check-specs` | `allium check` reports no diagnostic and no finding | Fix the module; if missing, `just install-allium` |
| 18 | `analyse-specs` | `allium analyse` reports no diagnostic and no finding | Same as gate 17 |
| 19 | `snapshots-check` | Every snapshot matches, and a test uses each `.snap` file | `just snapshots-review` |
| 20 | `test-doc-default` | Every doc example passes with default features, without `testing` | Guard the lines with `# #[cfg(feature = "testing")]` |
| 21 | `check-clean` | The run changed nothing in the worktree | Fix the recipe that wrote |

## Gate principles

- A gate must be able to fail; an untested ban proves nothing, as gate 8 shows.
- Fix the cause; never lower a threshold. Suppress one lint with
  `#[expect(lint, reason = "...")]`, or adjust a wrong rule in config with a comment.
- Delete unreachable lines instead of writing contrived tests.
- `main` stays covered: `crates/pachinko/tests/binary.rs` runs the built binary.
- Remove any gate without a recorded decision.

## Lockfile exceptions and gate setup

Gates that resolve Cargo dependencies pass `--locked`, with two exceptions:

- `deps-unused`, because `cargo shear` takes no `--locked` flag.
- The snapshot recipes, because `cargo-insta` cannot forward `--locked`; they run
  `lock-check` first and run offline.

Gates 3, 7, 9, 17 and 18 need per-worktree binaries in `.tools/bin`; a missing tool fails
the gate rather than skipping.

Gates 4, 5 and 14 to 18 also run in gate 3 so each names its own failure. Clippy stays out
of hooks because a cold build blocks commits for minutes. Untracked files outside
`ai_tmp/` can fail gate 3. Under `prek`, `actionlint` cannot see `shellcheck`, so run
`shellcheck` by hand on multi-line `run:` blocks.

| Rules | Owner |
| --- | --- |
| Clippy lints | [`Cargo.toml`](../../Cargo.toml) |
| Metric limits | [`rustqual.toml`](../../rustqual.toml) and [decision 0012](../decisions/0012-metrics-gate.md) |
| Pre-commit hooks | [`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) |
| Licences, sources and bans | [`deny.toml`](../../deny.toml) |
| Effects bans and test placement | [decision 0008](../decisions/0008-std-library.md) |

A new gate 8 ban needs a list entry and one break in `tests/fixtures/effects-violation/`,
or gate 8 fails.

## Continuous integration

| Job | Runs | Blocks a merge |
| --- | --- | --- |
| `rust` | Gates 1, 2, 4 to 9, 12, 14, 19 to 21, and `test` instead of `test-doc` | via `check` |
| `coverage` | Gate 11, `lcov.info` upload, and `check-clean` | via `check` |
| `deny` | Gate 13 and `check-clean` | via `check` |
| `documents` | `install-allium`, gate 3, gates 15 to 18, and `check-clean` | via `check` |
| `image` | Builds and runs the Docker image | via `check` |
| `check` | Requires `rust`, `coverage`, `deny`, `documents` and `image` | yes, sole required check |
| `semver` | `just semver` on pull requests | no |
| `audit` | `just audit` on pull requests and weekly | no |
| `mutants` | `just mutants` weekly | no |

Changing a pull request's base branch fails `check` until you push, or close and reopen
([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)).

Outside-gate recipes sit in [Commands](commands.md);
[decision 0015](../decisions/0015-container-image.md),
[decision 0016](../decisions/0016-release-process.md) and
[decision 0017](../decisions/0017-mutation-bench-and-fuzz.md) explain why.

## Adding a gate

CI lists recipes manually, so omitted gates run locally only. To add one:

1. Add the recipe to [`Justfile`](../../Justfile).
2. Add it to `recipes` in [`pyproject.toml`](../../pyproject.toml).
3. Add a step to [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml).
