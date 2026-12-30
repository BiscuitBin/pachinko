---
title: "Decision 0011: Tool manager"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_tool_manager]
requires: []
---

# Decision 0011: Tool manager

## Context

The repository needs pinned Rust CLI tools, `just`, `prek`, Python, and the compiler.
Managing separate installers left tool versions unhashed, while conda-forge's Rust lacks
llvm coverage tools and bypasses `rust-toolchain.toml`.

## Decision

We will manage Python and the gate's tools through `pixi` in one hashed lockfile
(`pixi.lock`), while keeping the Rust compiler under `rustup`. Recipes call tools by name
on `PATH` and never through `pixi run`.

| Owner | Pins managed |
| --- | --- |
| `pixi` (`pyproject.toml`, `pixi.lock`) | Python, `biscuit-games-tooling`, and conda-forge tool binaries |
| `rustup` (`rust-toolchain.toml`) | Rust compiler and components |
| `tools.txt` | Release binaries conda-forge lacks |
| `tools-source.txt` | Tools that must be compiled from source |
| `.pre-commit-config.yaml` and `.pre-commit-fix.yaml` | Tools that only a hook runs |
| `biscuit-games-tooling` | The Allium binary |

We rejected `uv` with `cargo-binstall` because it added installers and unhashed versions,
and conda-forge's Rust because it lacks llvm coverage tools and ignores
`rust-toolchain.toml`. A tool arriving on conda-forge is a pin move rather than a new
decision.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| One hashed lockfile pins Python and most developer tools | Good |
| Contributors must install `pixi`, which most Rust projects omit | Bad |
| Each worktree keeps its own environment, and conda-forge versions can lag | Bad |

Revisit if conda-forge's Rust gains llvm tools and honours `rust-toolchain.toml`, or if
`pixi` cannot resolve `biscuit-games-tooling` from Git.
