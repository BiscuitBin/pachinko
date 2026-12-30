---
title: "Decision 0037: A clean slate before the MVP"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_clean_slate]
requires: []
---

# Decision 0037: A clean slate before the MVP

## Context

Before building the MVP from [the specification](../specs/pachinko.allium), the repository
carried an earlier Rust implementation, a Python double, a Quint model with its tooling,
fuzzing, load generation, and third-party crates. The maintainer chose to start from a
clean slate; no further reason is recorded.

## Decision

We will remove the old implementations, Quint tooling, fuzzing, load generation, and every
third-party crate, and build the MVP fresh from
[the specification](../specs/pachinko.allium). Commit `2ea0c5f` preserves everything
removed.

| Removed | Kept |
| --- | --- |
| Rust implementation, tests, and benchmarks | Two stub crates so every Rust gate keeps running |
| Python double | Effects gate fixture, and the double's figures in `double/diagrams/` |
| Quint model and all Quint tooling | Allium specification and design rulings |
| Fuzzing, load generation, and third-party crates | Handbook and non-Quint gates |

The design rulings in decisions [0019](0019-service-runtime-tokio-and-http.md),
[0020](0020-held-set-until-lease-ends.md), [0023](0023-pocket-order.md),
[0025](0025-caller-contract.md), [0026](0026-clock-model.md), [0027](0027-no-joining.md),
[0030](0030-record-names-and-put-route.md),
[0033](0033-distributed-tracing-context-propagation.md), and
[0038](0038-shed-listing-and-new-pocket-first.md) stand; only their code is gone.

## Status

Accepted. Supersedes decisions [0021](0021-project-managed-quint-cli.md),
[0022](0022-quint-model-of-the-queue.md), [0024](0024-quint-studio-machine.md) and
[0031](0031-quint-cost-cut-and-ceiling.md), and parts of
[0017](0017-mutation-bench-and-fuzz.md) and [0028](0028-ci-quint-exempt-paths.md).

## Consequences

| Consequence | Kind |
| --- | --- |
| Nothing is served yet; `pachinko` prints its version and exits | Neutral |
| Only the Allium checker checks the specification | Bad |
| Coverage, metrics, and mutation figures say nothing about the domain yet | Bad |
| Handbook pages on the service describe a design rather than running code | Neutral |

Bring Quint back if a design question arises that the Allium checker cannot answer.
