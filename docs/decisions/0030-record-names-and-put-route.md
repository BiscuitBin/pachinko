---
title: "Decision 0030: Record names and the publish route"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_record_names]
requires: []
---

# Decision 0030: Record names and the publish route

## Context

Callers use folder-style pocket keys with slashes, and the old route forced `%2F` for
every slash. The HTTP router allows a catch-all parameter only at the end of a route.
`axum`'s `Path` extractor percent-decodes first, which would let `%2F` move the boundary
between pocket and record keys.

## Decision

We will serve single publishes at `PUT /records/{*name}`, splitting the raw URI path at
the last literal `/` into `pocket_key` and `record_key` before decoding. Any encoded slash
(`%2F` or `%2f`) will be refused.

```mermaid
flowchart TB
    U["Raw path: /records/a/b/k"] --> C{"Contains %2F or %2f?"}
    C -->|"Yes"| E["Refuse 400 bad_request"]
    C -->|"No"| S["Split at last literal /"]
    S --> D["Decode segments: pocket_key = a/b, record_key = k"]
    D --> V["Check valid_record_name"]
```

We will never use `axum`'s `Path` extractor here.
[The specification](../specs/pachinko.allium) owns `valid_record_name`; nothing is
normalised. JSON will keep `pocket_key` and `record_key` apart with no `name` field. Ack
and nack will carry `pocket_key` to identify settled records safely as the service
evolves, answering `RecordNotHeld` for a wrong pocket. We rejected a fifth lease refusal
for wrong pockets because it would conflict with future multi-pocket leases.

The validator will report the first broken rule in order:

| Step | Checks applied |
| --- | --- |
| 1. `pocket_key` | Non-empty; each `/` segment left to right non-empty, no NUL/CR/LF, neither `.` nor `..` |
| 2. `record_key` | Non-empty; no `/`; no NUL/CR/LF; neither `.` nor `..` |
| 3. Total length | Combined UTF-8 byte length within the specification limit |

Storage will stay one flat queue with no listing of live pockets or records. `bucket`,
`object`, and `folder` are excluded as domain terms.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| Static routes under `/records/` can shadow valid names, so place none there; `GET` and `POST /records/` will answer `405` | Bad |
| Wrong `pocket_key` on ack or nack shares `RecordNotHeld` with unheld keys; only the message tells them apart | Neutral |
| Clients and proxies may collapse `/./` and `/../`, so callers validate first and tests use a raw socket | Bad |
| `InvalidRecordName` before `EqualRank` shows only across a batch, because no single publish breaks both | Neutral |
| The Allium checker skips arguments inside black-box calls, so tests must check them, including valid `(p, k)` implying valid `(p, "x")` | Bad |

Revisit for multi-pocket leases, prefix pulls, item routes under `/records/`, or a
different length limit.
