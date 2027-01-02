---
title: "Decision 0019: Service runtime: tokio, one owner task and HTTP/JSON"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_service_runtime]
requires: []
---

# Decision 0019: Service runtime: tokio, one owner task and HTTP/JSON

## Status

Accepted. Supersedes [decision 0014](0014-service-runtime-deferred.md).

## Context

[The specification](../specs/pachinko.allium) defines queue behaviour and leaves runtime,
transport, concurrency, and storage to `pachinko`. Three forces pull against each other:

| Force | Pulls towards |
| --- | --- |
| A lapse and a late action can race | One order for every action and tick |
| Many clients connect at once | Concurrent HTTP handlers |
| The queue never refuses for capacity | Limits on the shape of a request only |

## Decision

We will run `pachinko` on `tokio`, serve HTTP/1.1 with JSON through the `axum` HTTP
router, and own the board in one task without a mutex. We will store records in memory.
There is no trait for the record store until there is a second store. Ruled by the
maintainer on 2027-01-01; before that, a `PocketRecords` trait was planned.

![Handlers send commands on a bounded channel to one owner task, which also takes ticks from their own lane, polled first, and keeps the records in memory.](0019/owner-task.svg)

[HTTP API](../reference/http-api.md) holds the routes. We confirm the five `config`
defaults in [the specification](../specs/pachinko.allium).

One owner task gives every action and tick one total order and avoids mutex lock poisoning
(a panic making a lock unusable). Ticks will use a separate channel, polled first. A
prototype that queued them behind commands applied lapses late under batch load: p50 was
2,038 ms with an Arrow-backed store and 439 ms with an in-memory one.

![Two timelines of a lease past expires_at. Applied before the tick, a late ack succeeds and extends the lease; applied after it, the ack is refused with LeaseNotActive.](0019/late-action.svg)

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
| Global mutex | Lock poisoning; one owner already orders lapses and actions | Owner task p50 at low concurrency is the limiting cost |
| Partitioning by pocket key | Pocket order needs linearizable (globally consistent) order first | One owner task limits throughput |
| Arrow Flight over gRPC | No reason recorded | Columnar publishers are needed |
| Arrow-backed store | 14.7 times slower on in-process publish | Never |

A log-backed store remains open for durability. It would be the second store, so it would
bring the trait, and one contract check that both stores pass.

## Consequences

| Consequence | Kind |
| --- | --- |
| Recovery after a dead consumer will take `lease_ttl`, plus up to one sweep interval, plus work in progress | Bad |
| Memory will stay unbounded because records will live in memory without capacity refusals | Bad |
| Anyone reaching the listening address will be able to use the queue without authentication or TLS | Bad |
| `deny.toml` bans `openssl-sys`, so native TLS will need a decision lifting that ban | Neutral |
| No reason is recorded for choosing `tokio` or HTTP/JSON | Neutral |
