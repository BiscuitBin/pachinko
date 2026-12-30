---
title: "Decision 0005: A project-managed Allium binary"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_allium_cli]
requires: []
---

# Decision 0005: A project-managed Allium binary

## Status

Superseded by [decision 0040](0040-alliumpy-as-the-allium-checker.md).

## Context

The Allium checker from [juxt/allium-tools](https://github.com/juxt/allium-tools)
validates our specifications, yet neither `Cargo.lock` nor `pixi.lock` can pin its release
binary. Packages named `allium-cli` on PyPI, `allium` on npm, and `allium` on crates.io
are unrelated tools; the crates.io crate for this tool is `allium-cli`.

## Decision

We will install the prebuilt Allium binary pinned by version and SHA-256 checksum inside
`biscuit-games-tooling`. Because neither `allium check` nor `allium analyse` signals clean
status by exit code alone, the runner inspects the JSON output. A worktree missing the
binary fails the gate on purpose.

| Rejected option | Why rejected |
| --- | --- |
| `cargo install allium-cli` | Slow on every cold runner and proves nothing about the binary |
| `cargo-binstall` | Upstream publishes no checksums for platform binaries |

## Consequences

`just lock-check` cannot cover the binary because no lockfile names it. Maintainers must
compute platform checksums by hand for each Allium version bump.

Revisit when upstream publishes checksums for the platform binaries or a lockfile can name
the tool.
