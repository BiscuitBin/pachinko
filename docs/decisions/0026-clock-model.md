---
title: "Decision 0026: The clock model"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_clock_model]
requires: []
---

# Decision 0026: The clock model

## Context

The queue timestamps leases, nacks, and shed entries, and ticks end due leases and
entries. [The specification](../specs/pachinko.allium) governs clock rules and leaves the
clock source to the service.

| Force | Pulls towards |
| --- | --- |
| Wall clock steps forward or backward during time adjustments | A monotonic clock |
| A monotonic reading has an arbitrary origin and means nothing outside the running process | A wall clock |
| UUID version 7 lease ids require Unix millisecond timestamps | Calendar-shaped stamps |

## Decision

We will build the service's clock by reading the wall clock once at start and adding
monotonic elapsed time.

```mermaid
flowchart LR
    W["Wall clock (read once at start)"] -->|"initial anchor"| R["Clock reading (now)"]
    M["Monotonic clock (elapsed since start)"] -->|"added to anchor"| R
    R -->|"reading"| H["Hold: at = max(now, queue.latest)"]
    L["queue.latest"] -->|"previous value"| H
    H -->|"updates"| L
    H -->|"stamps"| S["Outcome timestamps"]
```

[The specification](../specs/pachinko.allium) owns the clock behaviour and names no
source. The queue keeps `queue.latest` and treats earlier readings as that time. An
outcome uses one time, while refusals and clockless rules leave `queue.latest` alone.
Every tick moves time on, applies due lapses before due decays, and drains due entries,
including zero-lifetime entries. Shed entries appear in lapse order;
[Tick order](../explanation/tick-order.md) explains the full order.

A refusal may read the clock and discard the reading, except that the library must refuse
an invalid record name before reading the clock. Tests must assert `queue.latest` rather
than read counts. The library must apply each lapse whole, even if the store fails inside
it.

Rejected alternatives:

| Option | Why rejected |
| --- | --- |
| Wall clock plus hold | Backward steps stretch leases; forward steps cut them short |
| Monotonic alone | Arbitrary origin; stamps mean nothing after restart or across processes |
| Refusing actions while behind | Stops clock-reading actions and ticks until the clock catches up |
| Tick as one all-or-nothing outcome | Needs rollback across multiple lapses and decays |
| Guard skipping time behind latest | Silently drops a due lapse or decay |

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| On Linux and macOS, wall-clock steps after start will never stretch or shorten active leases | Good |
| Stamps will look like calendar time, carry the start error until restart, and give no guarantee of true calendar time | Neutral |
| On Linux and macOS under Rust, monotonic clocks pause during suspend; leases will last awake time and stamps will fall behind | Bad |
| Behaviour on Windows, in frozen containers, and in paused virtual machines is unestablished | Bad |
| One process stamps one queue; durable state must store `queue.latest` because a new anchor can precede stored stamps | Neutral |
| `just plan-spec` lists no deadline tests for the three tick-driven rules, so write them without waiting for it | Bad |

Revisit for true calendar time, a second stamping process, a Windows deployment, or
suspends where leases must lapse on wall time.
