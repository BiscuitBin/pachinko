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
entries. A wall clock can step forward or backward during adjustments. A monotonic clock
advances steadily, ignores calendar time, and resets on restart.

[The specification](../specs/pachinko.allium) governs clock rules and leaves the clock
source to the service.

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

We rejected five alternatives:

| Option | Why rejected |
| --- | --- |
| Wall clock plus hold | Backward steps stretch leases; forward steps cut them short |
| Monotonic alone | Stamps lose meaning after restart and lack Unix milliseconds |
| Refusing actions while behind | Stops clock-reading actions and ticks until the clock catches up |
| Tick as one all-or-nothing outcome | Needs rollback across multiple lapses and decays |
| Guard skipping time behind latest | Silently drops a due lapse or decay |

## Status

Accepted.

## Consequences

Timestamps use Unix milliseconds for UUID version 7. They look like calendar time, keep
the wall clock's error at start until restart, and do not guarantee true calendar time.

We accept suspend behaviour on Linux and on macOS under Rust, where the monotonic clock
pauses during suspend. Leases last their awake time there, and stamps fall behind until
restart. We have not established behaviour on Windows, in a frozen container, or in a
paused virtual machine.

One process stamps one queue. Durable state must store `queue.latest`, because a restart
takes a new anchor that can precede stored stamps.

`just plan-spec` listed no deadline tests for the three tick-driven rules on an earlier
specification text, so write those tests without waiting for the planner.

Revisit this decision for true calendar time, a second stamping process, a Windows
deployment, or suspends where leases must lapse on wall time.
