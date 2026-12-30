---
title: "Decision 0007: Dependency policy: caret ranges and `Cargo.lock`"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_dependency_policy]
requires: []
---

# Decision 0007: Dependency policy: caret ranges and `Cargo.lock`

## Status

Accepted.

## Context

An exact dependency pin in a library manifest forces every downstream consumer to resolve
that exact patch version, so two libraries pinning different patch versions cannot share a
dependency tree. At the same time, reproducible builds require pinning one exact graph in
this repository.

## Decision

We will write full `x.y.z` caret ranges in Cargo manifests and commit `Cargo.lock` as the
pin. Every new crate, development dependencies included, requires a decision-0007 note
explaining what it is for and why the crate cannot do without it. Write that note directly
above the dependency in the manifest and in the pull request; the `dependency-policy` hook
([`scripts/check_manifests.py`](../../scripts/check_manifests.py)) enforces the bare
`x.y.z` format and the rationale comment, and a new version of a crate already present
needs no new note.

Recipes that build, test, lint, or document the workspace pass `--locked`, as do
`just sync`, `just effects`, `just deny`, `just deps-unused`, and `just audit`. Because
snapshot recipes cannot pass `--locked`, they run `just lock-check` first and then run
offline. We will keep no `.cargo/config.toml`.

## Consequences

| Consequence | Kind |
| --- | --- |
| Downstream consumers can unify versions across caret ranges | Good |
| We test one locked resolution while consumers may resolve another | Bad |
| Every `cargo update` is a real lockfile change to review | Neutral |
| Avoiding `.cargo/config.toml` prevents build fingerprint thrash with editors | Good |

A first publication to crates.io will raise a minimal-versions check; a native dependency
requiring an exact pin will be a per-crate exception rather than changing this policy.
