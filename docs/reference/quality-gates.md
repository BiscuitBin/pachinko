---
title: "Quality gates"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [quality_gate_reference]
requires: []
---

# Quality gates

`just check` runs all 21 read-only gates in order, hashing every unignored file before
starting and after each recipe. A recipe that writes any file is a defect. A clean run
prints `All checks passed and the worktree is unchanged.` On failure, rerun the named
recipe alone and read its first error. Follow
[`fix-quality`](../../.agents/skills/fix-quality/SKILL.md) and
[Troubleshooting](../operations/troubleshooting.md).

```mermaid
flowchart LR
    Start["Snapshot worktree"] --> Run["Run next gate"]
    Run --> Pass{"Gate passed?"}
    Pass -- "no" --> Stop["Stop and name gate"]
    Pass -- "yes" --> Diff{"Worktree unchanged?"}
    Diff -- "no" --> Defect["Stop: recipe wrote files"]
    Diff -- "yes" --> More{"More gates?"}
    More -- "yes" --> Run
    More -- "no" --> Done["Print success"]
```

## Gates in order

| Order | Recipe | Proves | First move when it fails |
| --- | --- | --- | --- |
| 1 | `check-toolchain` | `cargo` is rustup's proxy on `rust-toolchain.toml` | Put `~/.cargo/bin` first on `PATH`; unset `RUSTUP_TOOLCHAIN` |
| 2 | `lock-check` | Both lockfiles match their manifests | `just lock`; cold cache: `just sync` |
| 3 | `lint` | Hooks pass on tracked and unignored untracked files | `just fix`, then fix named hook |
| 4 | `fmt-check` | Rust files match `rustfmt` | `just fix` |
| 5 | `toml-check` | TOML matches `taplo` formatting and lint | `just fix` |
| 6 | `clippy` | No warnings in any target, all features | Fix code |
| 7 | `metrics` | Complexity, cohesion, coupling and size fit `rustqual.toml` | Split item; version mismatch: `just install-tools` |
| 8 | `effects` | `libpachinko` uses no banned crate or `std` API; probes fire | Move effect behind a trait |
| 9 | `features` | Every feature combination compiles | Fix combination |
| 10 | `test-doc` | Doc examples pass, all features | Fix example |
| 11 | `coverage` | Unit and integration tests pass, 90% line coverage | Test or delete line |
| 12 | `doc` | API reference builds without warnings | Document item or fix link |
| 13 | `deny` | Shipped dependencies pass licence, source and ban checks | Replace dependency |
| 14 | `deps-unused` | No unused declared dependency | Remove it |
| 15 | `check-docs` | Markdown, spelling, links, doc contract and SVGs pass | [Documentation contract](documentation-contract.md); SVGs: `just diagrams` |
| 16 | `check-agents` | Agent contract holds | [Agent contract](agent-contract.md) |
| 17 | `check-specs` | `allium check` reports no diagnostic or finding | Fix module; missing: `just install-allium` |
| 18 | `analyse-specs` | `allium analyse` reports no diagnostic or finding | As gate 17 |
| 19 | `snapshots-check` | Snapshots match; each `.snap` has a test | `just snapshots-review` |
| 20 | `test-doc-default` | Doc examples pass with default features, without `testing` | Guard with `# #[cfg(feature = "testing")]` |
| 21 | `check-clean` | Run changed nothing in the worktree | Fix writing recipe |

## Lockfile exceptions and gate setup

Every Cargo gate passes `--locked` with two exceptions: `deps-unused`, because
`cargo shear` lacks the flag, and the snapshot recipes, because `cargo-insta` cannot
forward it. Snapshot recipes run `lock-check` first, then run offline.

Gates 3, 7, 9, 17 and 18 need per-worktree binaries in `.tools/bin`; missing tools fail
the gate rather than skipping.

Gates 4, 5 and 14 to 18 also run inside gate 3 so regressions name themselves in the gate
list. Clippy stays out of hooks because cold builds block commits for minutes. Untracked
scratch files outside `ai_tmp/` are linted too and can fail gate 3. Under `prek`,
`actionlint` cannot see `shellcheck`, so run `shellcheck` by hand on multi-line `run:`
blocks.

Rule owners: [`Cargo.toml`](../../Cargo.toml) for clippy lints,
[`rustqual.toml`](../../rustqual.toml) and
[decision 0012](../decisions/0012-metrics-gate.md) for metrics,
[`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) for hooks,
[`deny.toml`](../../deny.toml) for licences and bans, and
[decision 0008](../decisions/0008-std-library.md) for effects and test placement. A new
gate 8 ban needs a list entry and one break in `tests/fixtures/effects-violation/`, or
gate 8 fails.

## Continuous integration and adding gates

To add a gate, edit [`Justfile`](../../Justfile), `recipes` in
[`pyproject.toml`](../../pyproject.toml), and
[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml). CI lists recipes by hand, so
missing gates run locally only.

On GitHub, `check` is the sole required check, needing `rust`, `coverage`, `deny`,
`documents` and `image`; `semver`, `audit` and `mutants` never block. CI's `rust` job runs
`test` instead of `test-doc`; `coverage` runs separately. Changing a pull request's base
branch fails `check` until you push, or close and reopen
([decision 0028](../decisions/0028-ci-quint-exempt-paths.md)).

Outside-gate recipes sit in [Commands](commands.md);
[decision 0015](../decisions/0015-container-image.md),
[decision 0016](../decisions/0016-release-process.md) and
[decision 0017](../decisions/0017-mutation-bench-and-fuzz.md) explain why.

## Gate principles

- A gate must be able to fail; a ban with no breaking fixture proves nothing, as gate 8
  shows.
- Fix the cause and never lower a threshold. Suppress one lint on one item with
  `#[expect(lint, reason = "...")]`, or change a wrong rule in config with a comment.
- Delete unreachable lines instead of writing contrived tests.
- `main` stays under coverage: `crates/pachinko/tests/binary.rs` runs the built binary.
- Remove any gate without a recorded decision.

See [`AGENTS.md`](../../AGENTS.md) and
[decision 0002](../decisions/0002-specs-are-the-source-of-truth.md) for specifications,
[decision 0003](../decisions/0003-effects-behind-traits.md) for fakes, and
[decision 0017](../decisions/0017-mutation-bench-and-fuzz.md) for surviving mutants.
