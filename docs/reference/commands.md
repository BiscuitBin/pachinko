---
title: "Commands"
kind: "reference"
audience: [contributor, maintainer, operator, agent]
canonical_for: [command_reference]
requires: []
---

# Commands

[`Justfile`](../../Justfile) is the sole supported command interface. Each of the 21 gates
in [Quality gates](quality-gates.md) is also a `just` recipe.

In the tables below, `no` under Network means the recipe asks for no network. Cargo may
still fetch on a cold cache unless a recipe passes `--offline`, so run `just sync` first.
`just check` runs offline once `just initialize` has run in the worktree and
`just install-hooks` in the primary checkout.

## Setup and dependencies

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just` | List recipes | no |
| `just initialize` | Set up clone or worktree; hooks install in primary checkout only | yes |
| `just sync` | Install committed lockfiles; run after pulling | yes |
| `just install-toolchain` | Install pinned Rust toolchain | yes |
| `just install-tools` | Install non-conda-forge tools into `.tools/bin` | yes |
| `just install-allium` | Install pinned Allium checker into `.tools/bin` | yes |
| `just install-hooks` | Install pre-commit hook and environments; primary checkout only | yes |
| `just lock` | Relock after editing a manifest | yes |
| `just lock-upgrade` | Move dependencies to newest allowed versions | yes |

See [Maintain dependencies](../how-to/maintain-dependencies.md) for how `lock` and
`lock-upgrade` differ.

## Develop and repair

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just build` | Compile workspace with every feature | no |
| `just test` | Run unit, integration and doc tests | no |
| `just format` | Format Rust and TOML files | no |
| `just fix` | Apply automatic repairs, then run `lint` | no |
| `just snapshots-review` | Review pending snapshots at a terminal | no |
| `just snapshots-accept` | Accept pending snapshots; delete unused `.snap` files | no |

## Documents and specifications

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just diagrams` | Redraw handbook SVGs from `scripts/diagrams.py` | no |
| `just plan-spec <module>` | Print one specification module's test obligations as JSON | no |
| `just site` | Build API reference as GitHub Pages serves it | no |
| `just check-links-online` | Follow external links | yes |

## Reports and full gate

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just semver [baseline]` | Report breaking library API changes; advisory | no |
| `just mutants [args]` | Report code changes no test catches; slow | no |
| `just bench [args]` | Run benchmarks; none exist today | no |
| `just audit` | Check dependencies for advisories | yes |
| `just image` | Build container image; needs Docker | yes |
| `just check` | Run all 21 gates | no |

## Writers and side effects

Six recipes modify tracked files: `format`, `fix`, `lock`, `lock-upgrade`,
`snapshots-accept` and `diagrams`. Every recipe in `just check` is read-only.

Read the diff after `just snapshots-accept` before committing. `just check-clean` alone
requires a clean `git status`; inside `just check` it compares with the run's start.
`just mutants` writes `mutants.out/` and exits 2 if a mutant survives.
