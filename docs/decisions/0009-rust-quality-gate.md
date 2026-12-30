---
title: "Decision 0009: The Rust quality gate"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_rust_gate]
requires: []
---

# Decision 0009: The Rust quality gate

## Status

Accepted.

## Context

The workspace needs consistent Rust lint, test, coverage, and documentation checks without
breaking local edits mid-change. [Quality gates](../reference/quality-gates.md) lists all
gate recipes.

## Decision

We will enable clippy's `pedantic` and `cargo` groups at `warn` locally and fail them in
the gate. Suppressions must use `#[expect(lint, reason = "...")]` alone; clippy rejects
outer `#[allow]` and the `no-allow-attributes` hook rejects every `allow` attribute in
`crates/**/*.rs`, including inner `#![allow]` with a reason and `cfg_attr(..., allow(...))`.

We will enforce a 90% line-coverage floor met by simplifying code and never by lowering
the threshold. Doctests run as their own gate outside coverage. We omit clippy from commit
hooks because a cold run is slow.

Unlike sibling repositories, unit tests live inside the module they test, with integration
tests under `tests/`, because only a module's own tests can reach private items.

## Consequences

| Consequence | Kind |
| --- | --- |
| Local builds warn without blocking mid-edit, while the gate enforces strictness | Good |
| Pedantic lints produce false positives requiring `#[expect]` with a reason | Bad |
| Each toolchain bump requires a clippy pass for new lints | Bad |
| The feature powerset doubles with each feature added, and a cold gate takes minutes | Bad |

If mutation testing or fuzzing joins the gate later, restate the coverage floor rather
than raising it.
