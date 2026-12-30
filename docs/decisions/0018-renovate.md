---
title: "Decision 0018: Dependency updates through Renovate"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_dependency_updates]
requires: []
---

# Decision 0018: Dependency updates through Renovate

## Context

Moving Cargo, pixi, toolchain, container, and hook pins by hand falls behind. Automated
updates must cover one-line pins and pixi lockfiles while keeping merge control with the
maintainer.

## Decision

We will update dependencies using Renovate through the Mend app, installed across the
`BiscuitBin` organisation with write access accepted by the maintainer. Every update waits
for approval on the dependency dashboard, except vulnerability fixes, which open unasked
once alerts are enabled; nothing merges automatically.

The Rust toolchain, `rust-version`, and `Dockerfile` build image move together following
the image's tags, because a Rust release without an image would fail CI. The native
`pre-commit` manager stays off because it cannot read our revision comments. We rejected
Dependabot because it cannot read a `pixi` manifest or our one-line pins.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| Lockfiles and grouped pins stay current with human review | Good |
| Mend holds organisation-wide write permissions listed in [Security model](../explanation/security-model.md) | Bad |
| Three pins stay manual; [Maintain dependencies](../how-to/maintain-dependencies.md) lists them | Neutral |

Revisit if the app's permissions change, Mend's service ends, Renovate stops relocking
`pixi.lock`, or the Rust Docker image tags stop.
