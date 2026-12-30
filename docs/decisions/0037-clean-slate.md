---
title: "Decision 0037: A clean slate before the MVP"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_clean_slate]
requires: []
---

# Decision 0037: A clean slate before the MVP

> **Status: accepted (ruled 2026-12-29).** Supersedes
> [decision 0021](0021-project-managed-quint-cli.md),
> [decision 0022](0022-quint-model-of-the-queue.md),
> [decision 0024](0024-quint-studio-machine.md) and
> [decision 0031](0031-quint-cost-cut-and-ceiling.md); supersedes
> [decision 0028](0028-ci-quint-exempt-paths.md) except for the base-change guard and the
> `shell-fences` hook; and supersedes [decision 0017](0017-mutation-bench-and-fuzz.md) in
> part (removing fuzzing and load generation while mutation testing and `just bench`
> stand).

## Context

The branch carried three artefacts beside the Allium specification: the Rust
implementation of both crates with its tests, benches, fuzzer and load generator; the
Python double with its specification notes; and the Quint model with its Apalache, smolvm
and Quint Studio tooling. Before merging the Allium specifications and the rest of the
branch to `main` and building the MVP fresh from them, the maintainer ruled on 2026-12-29
to start from a clean slate rather than carry the old implementations forward.

## Decision

Remove the old implementations and the Quint machinery while keeping the specification,
the decisions, the handbook and the Rust and document gates intact:

- **Removed:** the Rust implementation of both crates with its tests and benches, the
  Python double with its specification notes, the Quint model with all its tooling
  (removed for now), `loadgen/`, `fuzz/`, every third-party crate dependency, the 104
  finished or superseded work orders under `.scratch/` (`apalache/`, `python-double/`,
  `quint-model/`, `quint-studio/` and 60 tickets under `.scratch/tickets/`), and the
  bootstrap sections of `.scratch/tickets/CONVENTIONS.md` (sections 0 to 10 and 12,
  keeping the live ticket rules in sections 11, 13 and 14).
- **Kept:** the Allium specification (`docs/specs/`), the decision records, the handbook,
  the research reports under `.scratch/research/`, the tickets under `.scratch/tickets/`
  that still matter (`T38` and `T70`, beside `CONVENTIONS.md` and `README.md`), all other
  tooling, `double/diagrams/`, and the effects gate's fixture
  (`tests/fixtures/effects-violation/`). Two stub crates (`libpachinko` with `version()`,
  and `pachinko`, whose binary prints `pachinko <version>` and exits) keep every Rust
  gate running.
- **History:** everything removed stays in Git history; commit `2ea0c5f` is the commit
  this branch started from and holds all of it.
- **Prior design rulings stand:** the rulings recorded in
  [decision 0019](0019-service-runtime-tokio-and-http.md),
  [decision 0020](0020-held-set-until-lease-ends.md),
  [decision 0023](0023-pocket-order.md),
  [decision 0025](0025-caller-contract.md),
  [decision 0026](0026-clock-model.md),
  [decision 0027](0027-no-joining.md),
  [decision 0030](0030-record-names-and-put-route.md),
  [decision 0033](0033-distributed-tracing-context-propagation.md) and
  [decision 0038](0038-shed-listing-and-new-pocket-first.md) still stand;
  `docs/specs/pachinko.allium` holds the behaviour already landed (while open questions 2
  and 6 wait on new tickets under decision 0038). Only their implementations are gone.

## Consequences

- Until the MVP is built, nothing is served: the `pachinko` binary prints its version and
  exits.
- The specification has no executable check beyond the Allium checker, since both the
  Quint model and the Python double are gone.
- The coverage, metrics and mutation figures run over the stub crates and say nothing
  about the domain yet.
- Handbook pages about the service and the library API describe a design, not running
  code, and carry a status note pointing to this record and to
  `docs/specs/pachinko.allium`.
- The open work orders for the Quint model (`QM06` to `QM13`) and `T88` had no subject
  once Quint was gone, so they were removed with the other superseded work orders and can
  still be read at commit `2ea0c5f`.

## What would reopen this

A question about the design that the Allium checker cannot answer, which would be the
reason to bring the Quint model back from commit `2ea0c5f`.

## Related pages

- [Architecture decisions](README.md)
- [Specifications](../explanation/specifications.md)
- [Repository map](../project/repository-map.md)
- [Quality gates](../reference/quality-gates.md)
