---
title: "Decision 0019: Service runtime: tokio, a Kameo board actor and HTTP/JSON"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_service_runtime]
requires: []
---

# Decision 0019: Service runtime: tokio, a Kameo board actor and HTTP/JSON

## Status

Accepted. Supersedes [decision 0014](0014-service-runtime-deferred.md). The specification
and [HTTP API](../reference/http-api.md) do not hold the rulings of 2027-01-02 yet.

## Context

[The specification](../specs/pachinko.allium) defines queue behaviour and leaves runtime,
transport, concurrency, and storage to `pachinko`. Four forces pull against each other:

| Force | Pulls towards |
| --- | --- |
| A lapse and a late action can race | One order for every action and tick |
| Many clients connect at once | Concurrent HTTP handlers |
| No publish is refused because the deployment is full | Limits on the shape of a request, not on what is stored |
| Commands can arrive faster than one owner applies them | An inbox with a limit |

## Decision

We will run `pachinko` on `tokio`, serve HTTP/1.1 with JSON through the `axum` HTTP
router, and let one Kameo actor own the board without a mutex. We will store records in
memory. There is no trait for the record store until there is a second store (ruled by the
maintainer on 2027-01-01).

> **Changed on 2027-01-02.** The maintainer chose Kameo, an actor library for `tokio`.
> Before that, a plain `tokio` task behind a bounded channel was to own the board.

![Handlers send commands to the limited inbox of one Kameo actor, which owns the board, applies ticks first and keeps the records in memory.](0019/owner-task.svg)

**Ruled by the maintainer on 2027-01-02:**

| Point | Ruling |
| --- | --- |
| Crash | A crashed board is started again. Commands that wait in its inbox can still apply, on the new board. The command that was running fails with a clear error |
| State after a crash | A restart is meant to rebuild the board from a write-ahead log. Until that log exists, the new board starts empty. Once it exists, a restart must not lose the remembered ranks, and every saved lease gets its full time again |
| Visibility | `/readyz` answers `503` until the new board is ready, and an error is logged. After several failures in a short time, the service stops |
| Full inbox | Every command, a publish included, waits about 3 seconds for a place. If none opens, it gets a clear "not accepted, nothing was applied". A full inbox is not a full deployment in the ruling of 2026-11-24 (`NeverRefusedForCapacity`) |
| Choice of parts | Keep it simple, and use well tested, mature packages where possible |

The team's reading, not a ruling: Kameo's own supervision does the restart.

**Undecided, ask the maintainer before building:**

| Area | Open question |
| --- | --- |
| Thread | Whether the board gets a thread of its own |
| Full inbox | The exact setting of the wait, the error code and the HTTP status |
| Command that was running | The error code and the HTTP status |
| Repeated failures | How many, in how long, stop the service |
| Write-ahead log | Its form and its engine |

[HTTP API](../reference/http-api.md) holds the routes. We confirm the five `config`
defaults in [the specification](../specs/pachinko.allium).

One owner gives every action and tick one total order. Ticks go first, ahead of the
commands that wait. A prototype that queued them behind commands applied lapses late under
batch load: p50 was 2,038 ms with an Arrow-backed store and 439 ms with an in-memory one.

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
| Plain `tokio` task, or the Ractor library | The maintainer chose Kameo | No condition recorded |
| Global mutex | Lock poisoning (a panic makes the lock unusable); one owner already orders lapses and actions | The owner's p50 at low concurrency is the limiting cost |
| Partitioning by pocket key | Pocket order needs linearizable (globally consistent) order first | One owner limits throughput |
| Arrow Flight over gRPC | No reason recorded | Columnar publishers are needed |
| Arrow-backed store | 14.7 times slower on in-process publish | Never |

In the forms under trial, the board stays in memory and the write-ahead log stands beside
it, so the log is not a second store.

## Consequences

| Consequence | Kind |
| --- | --- |
| Recovery after a dead consumer will take `lease_ttl`, plus up to one sweep interval, plus work in progress | Bad |
| Until the log exists, a crash of the board loses its records, leases and remembered ranks. A publish that waited can then be accepted at a lower rank than one before the crash | Bad |
| When the inbox is full, part of a burst is refused, acks too, and clients must try again | Bad |
| Memory will stay unbounded because nothing limits how many records it holds | Bad |
| Anyone reaching the listening address will be able to use the queue without authentication or TLS | Bad |
| `deny.toml` bans `openssl-sys`, so native TLS will need a decision lifting that ban | Neutral |
| No reason is recorded for choosing `tokio` or HTTP/JSON | Neutral |
