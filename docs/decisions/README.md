---
title: "Architecture decisions"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_index]
requires: []
---

# Architecture decisions

These records capture how we build and operate `pachinko`, why we chose each design, and
what costs it brings. Decisions about queue behaviour belong in
[the specifications](../explanation/specifications.md) under `docs/specs/`.

## The record

| Number | Decision | Status |
| --- | --- | --- |
| [0001](0001-library-and-service.md) | A library and a service in one workspace | Accepted |
| [0002](0002-specs-are-the-source-of-truth.md) | Specifications as the source of truth | Accepted |
| [0003](0003-effects-behind-traits.md) | Effects behind traits | Accepted |
| [0004](0004-hook-runner-and-checkers.md) | Hook runner and checkers | Accepted |
| [0005](0005-project-managed-allium-cli.md) | A project-managed Allium binary | Superseded by 0040 |
| [0006](0006-apache-2-0.md) | Apache-2.0 | Accepted |
| [0007](0007-dependency-policy.md) | Dependency policy: caret ranges and `Cargo.lock` | Accepted |
| [0008](0008-std-library.md) | A std library with effects banned by a gate | Accepted |
| [0009](0009-rust-quality-gate.md) | The Rust quality gate | Accepted |
| [0010](0010-skill-reference-material.md) | Skill reference material beside the skills | Accepted |
| [0011](0011-tool-manager.md) | Tool manager | Accepted |
| [0012](0012-metrics-gate.md) | The metrics gate | Accepted |
| [0013](0013-api-reference-on-github-pages.md) | The API reference on GitHub Pages | Accepted |
| [0014](0014-service-runtime-deferred.md) | Service runtime deferred | Superseded by 0019 |
| [0015](0015-container-image.md) | The container image | Accepted |
| [0016](0016-release-process.md) | The release process | Accepted |
| [0017](0017-mutation-bench-and-fuzz.md) | Mutation testing and benchmarks | Accepted |
| [0018](0018-renovate.md) | Dependency updates through Renovate | Accepted |
| [0019](0019-service-runtime-tokio-and-http.md) | Service runtime: tokio, one owner task and HTTP/JSON | Accepted |
| [0020](0020-held-set-until-lease-ends.md) | Held records kept until the lease ends | Accepted |
| [0021](0021-project-managed-quint-cli.md) | A project-managed Quint CLI | Superseded by 0037 |
| [0022](0022-quint-model-of-the-queue.md) | A Quint model of the queue | Superseded by 0037 |
| [0023](0023-pocket-order.md) | Pocket order held on the pocket | Accepted |
| [0024](0024-quint-studio-machine.md) | A project-managed machine for Quint Studio | Superseded by 0037 |
| [0025](0025-caller-contract.md) | The caller contract | Accepted |
| [0026](0026-clock-model.md) | The clock model | Accepted |
| [0027](0027-no-joining.md) | No joining | Accepted |
| [0028](0028-ci-quint-exempt-paths.md) | Skipping Quint jobs in CI | Superseded in part |
| [0030](0030-record-names-and-put-route.md) | Record names and the publish route | Accepted |
| [0031](0031-quint-cost-cut-and-ceiling.md) | Sharding Quint runs by cost | Superseded by 0037 |
| [0033](0033-distributed-tracing-context-propagation.md) | Trace context carried untouched | Accepted |
| [0036](0036-work-orders-under-scratch.md) | Work orders under .scratch/ | Accepted |
| [0037](0037-clean-slate.md) | A clean slate before the MVP | Accepted |
| [0038](0038-shed-listing-and-new-pocket-first.md) | Shed-queue listing and new pocket first | Accepted |
| [0039](0039-rules-live-in-checks.md) | Rules live in checks, not prose | Accepted |
| [0040](0040-alliumpy-as-the-allium-checker.md) | Use alliumpy as the Allium checker | Accepted |
| [0041](0041-record-queue-crate-and-python-bindings.md) | Single-pocket record queue crate and PyO3 bindings | Accepted |
| [0042](0042-plain-ci-jobs.md) | Plain CI jobs over custom speed code | Accepted |
| [0043](0043-pocket-crate-and-libpachinko-py.md) | A crate for one pocket, and one Python package for pocket and board | Accepted |
| [0044](0044-gleam-toolchain-and-packages.md) | The Gleam toolchain, packages and gates | Accepted |

Numbers are never reused, and a superseded record is marked, never deleted. Keep a
record's file name and `canonical_for` value, because other repositories cite them.
Numbers `0029`, `0032`, `0034`, and `0035` were never used, and the next number is `0045`.
The earlier, longer texts remain in Git at commit `73e7e2e`.

## Writing a new one

Keep each record to one or two pages with four level-two sections in order: `Status`,
`Context`, `Decision`, and `Consequences`. The status comes first so that a reader sees it
at once. Use a table or a diagram whenever it says something faster than prose, and state
only what a developer needs today. Use Mermaid for a short chain of boxes. Where position,
time or a boundary carries the meaning, draw an SVG in `scripts/diagrams.py`, which gives
it light and dark colours. Register the new file in `docs/manifest.yml` and add its row to
the table above.

## Related pages

- [Documentation map](../README.md)
- [Architecture](../explanation/architecture.md)
- [Specifications](../explanation/specifications.md)
