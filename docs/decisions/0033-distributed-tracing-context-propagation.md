---
title: "Decision 0033: Trace context carried untouched"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_distributed_tracing]
requires: []
---

# Decision 0033: Trace context carried untouched

## Context

Distributed traces need to travel from publishers through the queue to consumers without
adding telemetry overhead or breaking publishes on strict header parsing.

| Force | Pulls towards |
| --- | --- |
| End-to-end trace links across queued work | Dedicated per-version trace field outside payload bytes |
| Unauthenticated API and small dependency tree | Shape and ASCII bounds only, with no service spans |

## Decision

We will carry an optional `trace_context` object per version on both publish routes and
return it on pull and lease reads, without parsing W3C syntax or emitting service spans.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue
    participant C as Consumer

    P->>Q: Publish with JSON trace_context (HTTP trace headers ignored)
    Note over Q: Checks JSON shape, byte length, and safe ASCII only
    Q-->>C: Pull or lease read returns verbatim trace_context
    Note over C: Attaches span link; failed extraction yields no origin
```

Each `trace_context` will hold `traceparent` (1 to 128 bytes) and optional `tracestate` (0
to 512 bytes), checked only for JSON shape, length, and safe ASCII.
[HTTP API](../reference/http-api.md) holds the wire details. In
[the specification](../specs/pachinko.allium), it is part of the version's opaque payload
and moves with it everywhere; a winning publish without one carries none.

The service will never read HTTP trace headers, emit spans, add an OpenTelemetry crate,
add an effect trait, or add a specification refusal. Any future spans require a separate
decision: opt-in, in `crates/pachinko`, behind a Cargo feature and runtime flag. A
consumer whose extraction fails must treat the record as having no origin and must never
fall back to its current span. It should attach valid origins as span links rather than
parents.

| Rejected option | Why rejected |
| --- | --- |
| Envelope inside payload | Uses up the payload limit and hides context |
| General metadata map | Opens an unauthenticated metadata surface |
| Strict W3C refusal | One optional field could refuse a whole batch |
| Silently dropping bad values | Alters caller data |
| Service spans now | Adds dependencies, hot-path work, and sampling denial-of-service risk |

## Status

Accepted. Not implemented yet; ticket T70 holds the work.

## Consequences

| Consequence | Kind |
| --- | --- |
| Malformed W3C values will surface only at the consumer | Bad |
| `just plan-spec` plans no trace tests, so test scenarios must cover every lifecycle case | Bad |
| Each version can add up to 640 raw bytes in unbounded memory | Bad |
| Values are caller claims on an unauthenticated API | Neutral |

Revisit on demand for service spans, for general metadata, or if malformed values break
real consumers.
