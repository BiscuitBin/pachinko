---
title: "Decision 0001: A library and a service in one workspace"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_library_and_service]
requires: []
---

# Decision 0001: A library and a service in one workspace

## Context

The domain must run as deterministic computation in tests while a service process provides
real clocks, storage, and networking. Today the service is the only consumer, and most
changes cross both sides.

| Force | Pulls towards |
| --- | --- |
| Keeping effect crates out of the domain | Separate crate manifests |
| Changing library and service together | One repository, lockfile, and gate |

## Decision

We will structure the repository as one Cargo workspace with two crates, one `Cargo.lock`,
and one gate. `libpachinko` will hold the domain and perform no effects; `pachinko` will
depend on `libpachinko`, never the reverse, and supply real effect implementations.

```mermaid
flowchart LR
    S["pachinko (service)"] -->|"depends on"| L["libpachinko (library)"]
    S -->|"implements"| T["Effect traits"]
    L -->|"defines"| T
```

We rejected one crate with a binary target because sharing one dependency table would give
the library the service's effect crates. We rejected two repositories because most changes
cross the seam.

## Status

Accepted.

## Consequences

Cargo enforces the direction for normal dependencies, review covers development
dependencies, and changes across the seam land in one commit. A slow test in either crate
slows every gate run.

Revisit when a second consumer of `libpachinko` needs its own release cadence.
