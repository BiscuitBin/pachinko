---
title: "Decision 0019: Service runtime: tokio, one owner task and HTTP/JSON"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_service_runtime]
requires: []
---

# Decision 0019: Service runtime: tokio, one owner task and HTTP/JSON

## Context

[The specification](../specs/pachinko.allium) defines queue behaviour and leaves runtime,
transport, concurrency, and storage to `pachinko`. Three forces pull against each other:

| Force | Pulls towards |
| --- | --- |
| A lapse and a late action can race | Single owner applying actions and ticks in one order |
| Many clients connect at once | Concurrent HTTP handlers and a bounded command channel |
| The queue never refuses for capacity | In-memory storage and separate request-shape limits |

## Decision

We will run `pachinko` on `tokio`, serve HTTP/1.1 with JSON through the `axum` HTTP
router, and own the queue in one task without a mutex. We will store records in memory
behind `PocketRecords`, a library trait with one shared contract check.

```mermaid
flowchart LR
    P["Publishers and consumers"] -->|"HTTP/1.1 JSON"| H["axum handlers"]
    H -->|"bounded command channel"| O["Single tokio owner task (Queue)"]
    O -->|"reply to awaiting handler"| H
    T["Sweep timer"] -->|"separate tick channel (polled first)"| O
    O -->|"PocketRecords trait"| S["In-memory store"]
```

[HTTP API](../reference/http-api.md) holds the routes. We confirm the five `config`
defaults in [the specification](../specs/pachinko.allium).

One owner task gives every action and tick one total order and avoids mutex lock
poisoning (a panic making a lock unusable). Queueing ticks behind commands made lapses
seconds late (median p50 2,038 ms under batch load), so ticks will use a separate channel
polled first.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant O as Owner task
    participant T as Sweep timer

    Note over C,T: Lease expires_at has passed
    alt Action applied before tick
        C->>O: Late action (pull, ack, nack, renew, or release)
        O-->>C: Action succeeds (extends or ends lease)
        T->>O: Tick
        O-->>T: Lease stays active or already ended
    else Tick polled before action
        T->>O: Tick (polled first)
        O-->>T: Lease lapses
        C->>O: Late action
        O-->>C: LeaseNotActive (or fresh pull)
    end
```

Tests must pin both orders.

The service will bound request rows, bytes, and time, and will listen on local loopback by
default with no authentication or TLS. Batch limits compare with similar services:

| System | Limits |
| --- | --- |
| Pachinko | 1,000 rows, 1 MiB payload, 16 MiB body |
| Pub/Sub | 1,000 messages, 10 MB |
| SQS | 10 messages, 1 MiB |
| Kafka and NATS | About 1 MiB per message |
| RabbitMQ 4.x | 16 MiB per message |

Rejected alternatives:

| Option | Why rejected | Reconsider when |
| --- | --- | --- |
| Global mutex | Lock poisoning; no single order | Owner task p50 at low concurrency is the limiting cost |
| Partitioning by pocket key | Pocket order needs linearizable (globally consistent) order first | One owner task limits throughput |
| Arrow Flight over gRPC | No reason recorded | Columnar publishers are needed |
| Arrow-backed store | 14.7 times slower on in-process publish | Never |

A log-backed store remains open for durability and must pass the same contract check.

## Status

Accepted. Supersedes [decision 0014](0014-service-runtime-deferred.md).

## Consequences

| Consequence | Kind |
| --- | --- |
| Recovery after a dead consumer will take `lease_ttl`, plus up to one sweep interval, plus work in progress | Bad |
| Memory will stay unbounded because records will live in memory without capacity refusals | Bad |
| Anyone reaching the listening address will be able to use the queue without authentication or TLS | Bad |
| `deny.toml` bans `openssl-sys`, so native TLS will need a decision lifting that ban | Neutral |
| No reason is recorded for choosing `tokio` or HTTP/JSON | Neutral |
