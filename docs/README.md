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

This repository is a Cargo workspace of six crates: `crates/libpachinko` (a std library
holding one board of pockets consumed under exclusive leases), `crates/libpachinko-py`
(PyO3 Python bindings for the pocket, and later the board), `crates/pachinko` (the service
that serves the board over HTTP/JSON), `crates/pocket` (a std library for one pocket),
`crates/record-queue` (a std library for the queue within a single pocket, working
placeholder name), and `crates/record-queue-py` (its PyO3 Python bindings). The handbook
describes them and the machinery around them.

Behaviour is specified separately, in Allium, under `docs/specs/` (the board and its
pocket queue, [`pachinko.allium`](specs/pachinko.allium)), `crates/pocket/specs/`,
`crates/record-queue/specs/`, and `crates/libpachinko-py/specs/` and
`crates/record-queue-py/specs/` (what the Python interfaces add). Each behaviour arrives
in its specification before any code implements it. Specification files are not part of
this handbook; they are its subject. Start at Specifications, under Understand, to see how
the two relate.

## Start here

- [Repository map](project/repository-map.md) — where everything lives.
- [Terminology](project/terminology.md) — the words this repository uses precisely.

## How to

- [Work with the specifications](how-to/work-with-the-specs.md)
- [Maintain dependencies](how-to/maintain-dependencies.md)

## Understand

- [Architecture](explanation/architecture.md) — the workspace crates, which may depend on which, and where effects live.
- [Tick order](explanation/tick-order.md) — what one tick does, in order, and what callers can see.
- [Specifications](explanation/specifications.md) — why behaviour is written down before it is built.
- [Prior art](explanation/prior-art.md) — the nearest queues and stores, and what each lacks.
- [Security model](explanation/security-model.md) — what the library and the HTTP service do and do not defend.

## Look up

- [Configuration](reference/configuration.md)
- [Specification layer map](reference/spec-layer-map.md) — what the board needs from a pocket, and the rules that meet it.
- [Testing](reference/testing.md)
- [Quality gates](reference/quality-gates.md)
- [Documentation contract](reference/documentation-contract.md)
- [Agent contract](reference/agent-contract.md)
- [HTTP API](reference/http-api.md) — the service's routes, bodies and error codes.

## Run it

- [Maintenance](operations/maintenance.md)

## Decisions

- [Architecture decisions](decisions/README.md) — the record of what was chosen and why.
- [Decision 0015: The container image](decisions/0015-container-image.md)
- [Decision 0016: The release process](decisions/0016-release-process.md)
- [Decision 0017: Mutation testing and benchmarks](decisions/0017-mutation-bench-and-fuzz.md)
- [Decision 0018: Dependency updates through Renovate](decisions/0018-renovate.md)
- [Decision 0019: Service runtime: tokio, a Kameo board actor and HTTP/JSON](decisions/0019-service-runtime-tokio-and-http.md)
- [Decision 0026: The clock model](decisions/0026-clock-model.md)
- [Decision 0033: Trace context carried untouched](decisions/0033-distributed-tracing-context-propagation.md)
- [Decision 0037: A clean slate before the MVP](decisions/0037-clean-slate.md)
