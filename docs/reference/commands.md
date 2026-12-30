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
`just install-hooks` has run in the primary checkout.

## Setup and dependencies

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just` | List the recipes | no |
| `just initialize` | Set up a clone or worktree; hooks install from the primary checkout only | yes |
| `just sync` | Install both lockfiles as committed; run after pulling | yes |
| `just install-toolchain` | Install the pinned Rust toolchain | yes |
| `just install-tools` | Install the tools conda-forge lacks into `.tools/bin` | yes |
| `just install-allium` | Install the pinned Allium checker into `.tools/bin` | yes |
| `just install-hooks` | Install the pre-commit hook and its environments; primary checkout only | yes |
| `just lock` | Relock both lockfiles after you edit a manifest | yes |
| `just lock-upgrade` | Move dependencies to the newest versions the manifests allow | yes |

See [Maintain dependencies](../how-to/maintain-dependencies.md) for how `lock` and
`lock-upgrade` differ.

## Develop and repair

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just build` | Compile the workspace with every feature | no |
| `just test` | Run the unit, integration and doc tests | no |
| `just format` | Format Rust and TOML files | no |
| `just fix` | Apply every automatic repair, then run `lint` | no |
| `just snapshots-review` | Review pending snapshots at a terminal | no |
| `just snapshots-accept` | Accept every pending snapshot and delete unused `.snap` files | no |

## Documents and specifications

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just diagrams` | Redraw the handbook SVGs from `scripts/diagrams.py` | no |
| `just plan-spec <module>` | Print the test obligations of one specification module as JSON | no |
| `just site` | Build the API reference as GitHub Pages serves it | no |
| `just check-links-online` | Follow the external links | yes |

## Reports and full gate

| Recipe | Purpose | Network |
| --- | --- | --- |
| `just semver [baseline]` | Report breaking changes to the library API; advisory | no |
| `just mutants [args]` | Report code changes that no test catches; slow | no |
| `just bench [args]` | Run the workspace benchmarks; there are none today | no |
| `just audit` | Check dependencies for security advisories | yes |
| `just image` | Build the container image; needs Docker | yes |
| `just check` | Run all 21 gates | no |

## Writers and side effects

Seven recipes modify tracked files: `format`, `fix`, `lock`, `lock-upgrade`,
`snapshots-review`, `snapshots-accept` and `diagrams`. Every recipe in `just check` is
read-only.

Read the diff after `just snapshots-accept` before committing. `just check-clean` alone
requires a clean `git status`; inside `just check` it compares with the run's start.
`just mutants` writes `mutants.out/` and exits 2 if a mutant survives.
