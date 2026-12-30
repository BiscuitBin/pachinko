---
title: "Decision 0003: Effects behind traits"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_ports_and_fakes]
requires: []
---

# Decision 0003: Effects behind traits

## Context

Direct calls to the clock, randomness, the filesystem, the network, the environment, or
threads make a result depend on the machine and the moment. Because `pachinko` depends on
`libpachinko` and never the reverse, the library must define what it needs without naming
the service.

## Decision

We will isolate all six named effects (clock, randomness, filesystem, network,
environment, and threads) behind effect traits defined by `libpachinko`.

```mermaid
flowchart LR
    T["Effect trait (in libpachinko)"]
    F["In-memory fake (in libpachinko)"] -->|"implements for tests"| T
    R["Real implementation (in pachinko)"] -->|"implements for service"| T
    Q["Domain code (in libpachinko)"] -->|"calls"| T
```

Each trait, its in-memory fake in `libpachinko`, and its real implementation in `pachinko`
will arrive together with the specification change that names the effect. Adding another
trait for a named effect applies this decision; adding a new kind of effect requires a
decision record first. Cancelling a long computation fits this pattern as a trait the
computation polls.

## Status

Accepted.

## Consequences

Tests reproduce every effect-dependent path deterministically by supplying fakes. Callers
must pass effect implementations through the library API, and each fake's behaviour is
part of the public contract.

Revisit if an effect cannot be passed as a trait.
