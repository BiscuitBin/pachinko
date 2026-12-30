---
title: "Decision 0024: A project-managed machine for Quint Studio"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_quint_studio_machine]
requires: []
---

# Decision 0024: A project-managed machine for Quint Studio

## Context

Quint Studio shipped only through an unpinned installer. We wanted to run it isolated
inside a project-managed virtual machine.

## Decision

We pinned `smolvm` and the Quint Studio binary by checksum and ran Studio inside a
per-worktree virtual machine with the worktree mounted read-only.

## Status

Superseded by [decision 0037](0037-clean-slate.md).

## Consequences

A read-only mount stops writes while still allowing disclosure: the guest could read the
worktree and send it out over the network.
