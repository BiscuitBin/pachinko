---
title: "Decision 0021: A project-managed Quint CLI"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_quint_cli]
requires: []
---

# Decision 0021: A project-managed Quint CLI

## Status

Superseded by [decision 0037](0037-clean-slate.md).

## Context

We needed the Quint specification CLI pinned inside the worktree. conda-forge lacked
Quint, so pixi could not pin it.

## Decision

We pinned Node in pixi, installed the Quint CLI with npm, and pinned Apalache and the Rust
evaluator separately by checksum.

## Consequences

Pinning the Quint CLI alone pins neither its evaluator nor Apalache, which it downloads
without a checksum. Any return to Quint must pin both binaries.
