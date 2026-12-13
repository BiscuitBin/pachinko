---
title: "Documentation map"
kind: "project"
audience: [user, contributor, maintainer, operator, agent]
canonical_for: [documentation_navigation]
requires: []
---

# Documentation map

Every page below is registered in `manifest.yml`, owns at least one topic, and is
reachable from here. That is the whole of the arrangement; the rules behind it are in
the documentation contract, listed under Look up.

This repository is a Cargo workspace of two crates: `crates/libpachinko`, a std library
holding one queue of pockets consumed under exclusive leases, and `crates/pachinko`, the
service that serves it over HTTP/JSON. The handbook describes both and the machinery
around them.

Behaviour is specified separately, in Allium, under `docs/specs/`. There is one module,
the root [`pachinko.allium`](specs/pachinko.allium), which states the queue's entities,
rules, surfaces and invariants; each behaviour arrives there as a specification change
before any code implements it. That file is not part of this handbook; it is its subject. Start at
Specifications, under Understand, to see how the two relate.

## Start here

- [Purpose and scope](project/purpose-and-scope.md) — what the workspace is for, and what it is not.
- [Repository map](project/repository-map.md) — where everything lives.
- [Terminology](project/terminology.md) — the words this repository uses precisely.
- [Make your first change](tutorials/first-change.md) — clone to green gate, through one small change and its tests.

## How to

- [Develop locally](how-to/develop-locally.md)
- [Run Quint Studio](how-to/run-quint-studio.md)
- [Test and debug](how-to/test-and-debug.md)
- [Work with the specifications](how-to/work-with-the-specs.md)
- [Maintain dependencies](how-to/maintain-dependencies.md)
- [Build the container image](how-to/build-the-container-image.md)
- [Deploy to GitHub Pages](how-to/deploy-to-github-pages.md)

## Understand

- [Architecture](explanation/architecture.md) — how a library and the service around it are put together, and where effects live.
- [Tick order](explanation/tick-order.md) — how one tick processes leases and shed entries, and what callers can see.
- [Layering and dependency direction](explanation/layering.md) — which crate and module may depend on which.
- [Specifications](explanation/specifications.md) — why behaviour is written down before it is built.
- [Prior art](explanation/prior-art.md) — what comparable queues and databases do, as evidence for the open questions.
- [Distributed tracing](explanation/distributed-tracing.md) — options and design analysis for propagating trace context through the queue.
- [Security model](explanation/security-model.md) — what the library and the HTTP service do and do not defend.
- [Quality philosophy](explanation/quality-philosophy.md) — why each gate exists.

## Look up

- [Commands](reference/commands.md)
- [Configuration](reference/configuration.md)
- [Testing](reference/testing.md)
- [Quality gates](reference/quality-gates.md)
- [Documentation contract](reference/documentation-contract.md)
- [Agent contract](reference/agent-contract.md)
- [API reference](reference/api.md)
- [HTTP API](reference/http-api.md) — the service's routes, bodies and error codes.

## Run it

- [Maintenance](operations/maintenance.md)
- [Troubleshooting](operations/troubleshooting.md)

## Decisions

- [Architecture decisions](decisions/README.md) — the record of what was chosen and why.
- [Decision 0015: The container image](decisions/0015-container-image.md)
- [Decision 0016: The release process](decisions/0016-release-process.md)
- [Decision 0017: Mutation testing, benchmarks and fuzzing](decisions/0017-mutation-bench-and-fuzz.md)
- [Decision 0018: Dependency updates through Renovate](decisions/0018-renovate.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](decisions/0019-service-runtime-tokio-and-http.md)
- [Decision 0026: The clock model](decisions/0026-clock-model.md)
- [Decision 0033: Distributed tracing: per-version W3C trace context, no service spans](decisions/0033-distributed-tracing-context-propagation.md)
