---
title: "Troubleshooting"
kind: "operations"
audience: [contributor, maintainer, operator, agent]
canonical_for: [troubleshooting]
requires: []
---

# Troubleshooting

`just check` stops at the first failing gate; rerun that recipe alone and find its message
here. See [Quality gates](../reference/quality-gates.md) for what each gate proves and its
first move.

## Toolchain

| What you see | Cause | Fix |
| --- | --- | --- |
| `rustup is not installed` | No `rustup` on `PATH` | Install it ([Develop locally](../how-to/develop-locally.md)), then `just install-toolchain` |
| `cargo resolves to <path>, not rustup's proxy` | A `cargo` from pixi, Homebrew or a distribution comes first and ignores `rust-toolchain.toml` | Put `~/.cargo/bin` first on `PATH`, or remove that `cargo` (for pixi, `pixi global uninstall rust`); done when `command -v cargo` prints `~/.cargo/bin/cargo` |
| `the active toolchain is <x>; it must be <pin>, selected by rust-toolchain.toml` | `RUSTUP_TOOLCHAIN` or a rustup override outranks the file, even for the same release | Unset the variable or run `rustup override unset` in the checkout; if the pin is missing, `just install-toolchain` |

## Setup and worktrees

| What you see | Cause | Fix |
| --- | --- | --- |
| A recipe cannot find `allium`, `prek` or a `bg-` script | Each worktree has its own `.pixi` and `.tools`; a new one has neither | `just initialize` |
| Same after moving or renaming a worktree | The `bg-` scripts hold the old absolute path | `pixi install --frozen` |
| `Secondary worktree: skipping install-hooks.` | Expected; worktrees share one hooks directory, and the hook names the worktree that installed it | `just install-hooks` from the primary checkout only |
| Every commit fails because `prek` is not found | The hook points at a deleted worktree | `just install-hooks` from the primary checkout rewrites it |

## Lockfiles

| What you see | Cause | Fix |
| --- | --- | --- |
| `just lock-check` fails on `pixi.lock`, or `cargo` says `Cargo.lock` needs updating but `--locked` was passed | Manifest changed without relocking | `just lock`, read the diff, commit the lockfile with the manifest; a new crate first needs the note in [decision 0007](../decisions/0007-dependency-policy.md) |
| `just lock-check` or `just snapshots-check` fails offline on a new machine | Cold Cargo cache | `just sync` |

## Tools

| What you see | Cause | Fix |
| --- | --- | --- |
| `allium is not installed; this project pins <version>` or `allium <version> is installed; this project pins <version>` | Missing or wrong `.tools/bin/allium` | `just install-allium` (network); never use another `allium` from `PATH`, because the version decides what checks report |
| `metrics: rustqual <version or missing> on PATH, tools-source.txt pins <version>` | Missing or wrong `.tools/bin/rustqual` | `just install-tools` |
| `just install-tools` will not compile a tool from `tools.txt` | On purpose; `tools.txt` takes release binaries only | Pick a version with a binary for your platform; a tool with none belongs in `tools-source.txt`, which needs a decision record |
| Hand-run `cargo binstall` or `cargo install` of `rustqual` finds no toolchain | Outside the repository, `rustup` uses its default, which may not exist | `just install-tools` |

## The gate

| What you see | Cause | Fix |
| --- | --- | --- |
| `just lint` downloads or clones | Hook environments are missing | `just install-hooks` from the primary checkout |
| Hook still behaves as before its `rev` changed | Stale hook cache | `pixi run --frozen prek cache clean`, then `just install-hooks` from the primary checkout |
| `ripsecrets` hook fails to install because it sees a workspace | `PREK_HOME` points inside a Cargo workspace | Point `PREK_HOME` outside any checkout, then `just install-hooks` from the primary checkout |
| `just <recipe> changed the worktree; checks must be read-only.` | The recipe is at fault, rather than your change (`changed:` names the paths); a rewritten lockfile means it resolved dependencies instead of reading the lock | Move a writing hook to `.pre-commit-fix.yaml`, or ignore a generated path |
| `The Git worktree is not clean.` | `just check-clean` run alone needs an empty `git status` | Commit first, or run `just check`, which compares with its own start |
| Coverage fails | Below the coverage floor | [Debug a coverage failure](../how-to/test-and-debug.md#debug-a-coverage-failure) |

## Documents and agent files

| What you see | Cause | Fix |
| --- | --- | --- |
| `frontmatter <field> disagrees with the manifest` or `the level-one heading disagrees with the title` | Usually list order, or a `title` changed in one place | Copy the value, order included, from `docs/manifest.yml`; the level-one heading must equal the manifest's `title` |
| `not reachable from docs/README.md` | No link from `docs/README.md` reaches it | Link the page from `docs/README.md` or a page it reaches |
| `unexpected managed file` | File under `.agents/`, `.claude/` or `.codex/` is not a declared skill or `.claude/settings.json` | Ignore local tool state in `.gitignore`; put real content in `.agents/skills/` with its bridges |
| `must stay a thin pointer to the canonical skill` or `frontmatter must match the canonical skill` | Bridge body or frontmatter differs from the fixed form | Copy the canonical frontmatter and fixed body ([Agent contract](../reference/agent-contract.md)) |

## Effects

| What you see | Cause | Fix |
| --- | --- | --- |
| `effects: libpachinko depends on a banned crate` or `effects: clippy <flags> over libpachinko exited <status>, want 0` | `libpachinko` reaches an effect | Take it through a trait `libpachinko` defines, implemented in `pachinko` ([Architecture](../explanation/architecture.md)). Put tests needing a real effect under `crates/pachinko/tests/`. Never suppress it |
| `effects: crates/libpachinko/clippy.toml differs from clippy.toml beyond its effect entries.` | Drifted from root `clippy.toml` | Copy the change from root `clippy.toml` |
| `effects: the fixture's // ban: tags and the effect entries in crates/libpachinko/clippy.toml disagree` | Ban list and fixture differ | Add or remove the ban and its break under `tests/fixtures/effects-violation/` together |
| `nothing fired: a lint cap` | `RUSTFLAGS`, `CARGO_ENCODED_RUSTFLAGS` or a cargo config hides warnings | Remove the cap |
