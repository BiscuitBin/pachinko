---
title: "Develop locally"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [local_development]
requires: []
---

# Develop locally

Local development supports Linux x86-64 and macOS on Apple silicon only.

## Prerequisites

| Tool | Requirement |
| --- | --- |
| `rustup` | Install from [rustup.rs](https://rustup.rs); it picks the toolchain from `rust-toolchain.toml` and needs no default |
| `pixi` | Version 0.83.0 or newer, from [pixi.sh](https://pixi.sh) |
| `just` | Run `pixi global install just` or use any installed `just`; without one, run `pixi run --frozen just <recipe>` |
| Docker | Needed only for [Build the container image](build-the-container-image.md) |
| `gh` | Needed only for [Maintain dependencies](maintain-dependencies.md), [Deploy to GitHub Pages](deploy-to-github-pages.md) and [Maintenance](../operations/maintenance.md) |
| `npx` | Needed only for [Maintain dependencies](maintain-dependencies.md) |

Put `~/.cargo/bin` first on `PATH` so `command -v cargo` prints `~/.cargo/bin/cargo`. See
[Troubleshooting](../operations/troubleshooting.md) for toolchain errors.

## Initialise a checkout

Run `just initialize` once in the primary checkout, then once in each new worktree. It
needs the network and may compile `rustqual` from source. It never formats, stages,
commits or pushes. Then run `just check`; the last line must read
`All checks passed and the worktree is unchanged.`

![Each worktree has its own .pixi, .tools and target. All worktrees share one hooks directory, written only from the primary checkout, and the user's rustup, Cargo and prek caches.](develop-locally/worktrees.svg)

Because `.pixi` and `.tools` live inside each worktree, every new worktree needs its own
`just initialize`.

## Routine commands

| When | Run |
| --- | --- |
| After pulling | `just sync` |
| `tools.txt` or `tools-source.txt` changed | `just install-tools` |
| The `biscuit-games-tooling` pin changed | `just sync`, then `just install-allium` |
| To read the API reference | `just doc`, then open `target/doc/pachinko/index.html` |
| Before handing work back | `just fix`, then `just check` |
| To run a pixi tool outside a recipe | `pixi run --frozen <command>` |

Your shell's `PATH` lacks `.pixi/envs/default/bin`, and neither your shell nor `pixi run`
includes `.tools/bin`. Put `"$PWD/.tools/bin"` on `PATH` to call `allium`, `cargo-hack`,
`cargo-release` or `rustqual` directly. See [Commands](../reference/commands.md) and
[Test and debug](test-and-debug.md).
