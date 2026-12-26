---
title: "Architecture"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [system_architecture]
requires: []
---

# Architecture

`pachinko` is one binary crate with one deep object in it. `Queue` holds the domain
`docs/specs/pachinko.allium` defines: its state, its lock, its clock and the lapse of its
leases sit behind a handful of messages. Everything else is thin. `http` turns requests
into those messages and replies into JSON, and `main` reads the flags, binds the listener
and starts the ticker.

It was a library and a service, with the clock, the lease ids and the store behind traits
the library defined and one task owning the queue.
[Decision 0037](../decisions/0037-one-crate-one-queue.md) records why that went and what
the change cost.

## The three modules

| Module | Holds | Knows |
| --- | --- | --- |
| `src/main.rs` | The flags, the listener, the signals and the ticker | `http` and `queue` |
| `src/http.rs` | The routes, the bodies, base64, the raw-path decoding and the error codes | `queue` |
| `src/queue.rs` and `src/queue/` | Every rule of the specification | neither of the others |

[Layering and dependency direction](layering.md) says what holds that direction.

Inside the queue, `queue.rs` holds the messages, the pocket order and the leases;
`pocket.rs` one pocket's records and what a lease's end makes of each held one;
`shed.rs` the superseded records and the dead letters with their decay; `clock.rs` the
queue's time; and `config.rs`, `record.rs` and `refusal.rs` the bounds, the record names
and the named refusals. The code keeps the specification's names, so a rule is found by
searching for it: `State::pull_claims_front_pocket` is `PullClaimsFrontPocket`.

## The queue

A `Queue` answers ten messages: `start`, `publish`, `publish_batch`, `pull`, `ack`,
`nack`, `renew`, `release`, `lease` and `tick`. No caller sees its state.

**One lock.** The state sits behind one mutex, and a message holds it from start to end,
so messages are applied whole and one at a time, in the order they take the lock. A batch
publish is one message, so nothing comes between two of its rows. No message waits for
anything while it holds the lock.

**Refusals change nothing.** Each message decides whether it is refused before it changes
anything, the queue's latest time included. The refusals are one `thiserror` enum,
`Refusal`, and `http` maps each to its status and code.

**Leases.** The queue keeps the active leases by id. An ended lease is forgotten, so one
refusal covers a lease that ended and one that never was, and an action for an old lease
cannot land on a new one over the same pocket, because the new lease has a new id. No
action compares `expires_at` with the clock: a lease lasts until a tick ends it, so a late
ack or renew that reaches the queue before the tick still counts
([decision 0019](../decisions/0019-service-runtime-tokio-and-http.md)). Lease ids are
version 7 UUIDs from the `uuid` crate's `ContextV7`, stamped with the claim's time and
above every id before them ([decision 0025](../decisions/0025-caller-contract.md)). A
restart keeps nothing, so ids across one are told apart by their time and their random
bits alone.

**Held records.** A pull moves records from the pocket's queued set to its held set, where
they stay until the lease ends, each unsettled, acked or nacked. A newer version of a held
record waits behind it. When the lease ends, by release or by lapse, `Pocket::end_lease`
settles each held record in position order, one arm of a `match` for each of the
specification's six rules ([decision 0020](../decisions/0020-held-set-until-lease-ends.md)).

**Time.** `Clock` reads the wall clock once, at the start, and adds the monotonic time
elapsed since. It never answers a time before the latest one an accepted message used
([decision 0026](../decisions/0026-clock-model.md)). It reads Tokio's clock, which a test
can pause and move.

**The tick.** `tick` is the only message that acts on time having passed: it lapses every
lease due and then drops every shed entry due, all at one time.
[Tick order](tick-order.md) explains the order. It reads every active lease to find those
due, and a pull or a lease read does the same to find a consumer's; decision 0037 gives
the measured cost and the index that would replace the scan.

**What it keeps.** The queue is in memory and nothing bounds it. An idle pocket is kept
for ever, as the specification has it.

## The service

`pachinko serve` runs axum on a multi-thread Tokio runtime.

- **Requests.** A handler parses its request, sends the queue one message and writes the
  reply. It never waits on the queue for more than the lock.
  [HTTP API](../reference/http-api.md) owns the routes, bodies and codes.
- **The ticker.** One task sleeps `--sweep-ms`, sends `tick` and sleeps again, so ticks
  never overlap. It runs until the process exits.
- **Shutdown.** SIGTERM or SIGINT stops the listener accepting; the process exits 0 once
  the open requests have been answered. There is no deadline: a client that never finishes
  its request holds the process until it goes away, or until whatever started the process
  kills it ([HTTP API](../reference/http-api.md#shutdown)).
- **Panics.** A panic could leave the queue half changed, so `panic = "abort"` ends the
  process, and whatever supervises it starts a new, empty queue.
- **Output.** The service prints `listening on <address>` and nothing more. It keeps no
  log, and it reads no environment variable of its own.

## What is built around it

The container image's entrypoint is the `pachinko` binary, built in CI on every pull
request without pushing it ([decision 0015](../decisions/0015-container-image.md)). A
release tags the crate and cuts a GitHub Release
([decision 0016](../decisions/0016-release-process.md)). `loadgen/` is a crate of its own
that speaks only HTTP to a running service. [Testing](../reference/testing.md) says how
the tests drive the queue, and [Purpose and scope](../project/purpose-and-scope.md)
records what this repository deliberately does not do.

## Related pages

- [Layering and dependency direction](layering.md)
- [Specifications](specifications.md)
- [Security model](security-model.md)
- [Tick order](tick-order.md)
- [Repository map](../project/repository-map.md)
- [HTTP API](../reference/http-api.md)
- [Testing](../reference/testing.md)
- [Decision 0037](../decisions/0037-one-crate-one-queue.md)
