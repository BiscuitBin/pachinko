---
title: "Architecture"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [system_architecture]
requires: []
---

# Architecture

The workspace holds six crates
([decision 0001](../decisions/0001-library-and-service.md),
[decision 0041](../decisions/0041-record-queue-crate-and-python-bindings.md),
[decision 0043](../decisions/0043-pocket-crate-and-libpachinko-py.md)).
`libpachinko` holds the board, its leases and the pocket queue, and performs no effect;
`pachinko` is the service and supplies real effects; `pocket` holds one pocket with no
effects; `record-queue` (working placeholder name) holds the queue within a single pocket
with no effects; `record-queue-py` exposes `record-queue` to Python via PyO3; and
`libpachinko-py` exposes the pocket and the board in the same way. `pachinko` and
`libpachinko-py` depend on `libpachinko`, `libpachinko` and `libpachinko-py` on `pocket`, and
`pocket` and `record-queue-py` on `record-queue`, never the reverse. The specifications in
`docs/specs/` and `crates/*/specs/` decide behaviour.

Today `libpachinko` starts a board, publishes to it, and keeps the versions that lose as
discards. Leases, pulls and the tick are still to come. The binary of `pachinko` only prints
`pachinko <version>` and exits. `pocket` creates a pocket, publishes to it, holds and marks its
records, and places it when a hold ends. `libpachinko-py` has the calls of both. `record-queue`
and `record-queue-py` create queues, publish versions and inspect which keys have a record.

![The library holds the domain code, the effect trait it calls and a fake for tests; the service holds the real implementation, the only code that performs an effect.](../decisions/0003/effects-boundary.svg)

## The effects boundary

Six effects are named: clock, randomness, filesystem, network, environment and threads.
For each one the domain needs, `libpachinko` defines a trait with a working fake beside
it, and `pachinko` supplies the real implementation. All three land together with the
specification change that names the effect
([decision 0003](../decisions/0003-effects-behind-traits.md)). One exists: the trait `Clock`
with `FakeClock` in the library, and `SystemClock` in the service.

Standard input and output are not effects. The library may write to a writer handed to it,
while [`Cargo.toml`](../../Cargo.toml) still lints direct printing to standard output or
standard error.

Tests inject fakes through the traits and never stub a global. A stubbed global leaks
state between tests and hides external reach.

`libpachinko`, `pocket` and `record-queue` use the standard library, and `just effects`
enforces the boundary ([decision 0008](../decisions/0008-std-library.md)).
[`scripts/check-effects.sh`](../../scripts/check-effects.sh) owns the crate bans,
[`crates/libpachinko/clippy.toml`](../../crates/libpachinko/clippy.toml) owns the
standard-library bans, and [Quality gates](../reference/quality-gates.md) lists the gate
steps.

## Dependency direction

Rust modules follow the direction of the crates
([decision 0043](../decisions/0043-pocket-crate-and-libpachinko-py.md)), not the imports of
the specifications. The board calls a pocket, and never the reverse, but its specification
imports nothing; the [Specification layer map](../reference/spec-layer-map.md) matches the
two. Inside `libpachinko` the module `board` uses the others, and none of them uses it. `rustc`
allows such a cycle, so `just metrics` refuses the usual ways to write one, with an
`[[architecture.pattern]]` entry in [`rustqual.toml`](../../rustqual.toml) that a fixture proves
([decision 0012](../decisions/0012-metrics-gate.md)). The entry matches the text of a path, so
code review looks for the unusual ways.

`lib.rs` re-exports the public interface at the crate root. Code inside `libpachinko` still
names each item by its module path, such as `crate::clock::Timestamp` and never
`crate::Timestamp`, so that such entries can match it. Code review enforces this.

## Rulings that bind the rebuild

> **Design, not yet built.** The [specification](../specs/pachinko.allium) wins where they
> differ.

The rulings below stand for the rebuild
([decision 0037](../decisions/0037-clean-slate.md)). Each row points to its owner. See
[HTTP API](../reference/http-api.md) for routes, error codes and shutdown, and
[Configuration](../reference/configuration.md) for flags.

| Ruling | Owner |
| --- | --- |
| Behaviour: leases, refusals and the tick; one pocket; records and marks | [board](../specs/pachinko.allium), [pocket](../../crates/pocket/specs/pocket.allium), [record queue](../../crates/record-queue/specs/record-queue.allium) |
| One Kameo actor owns the board, with no mutex; handlers send commands to its inbox; ticks go first | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| A crashed board is started again, and commands that wait in its inbox can still apply, on the new board; repeated failures stop the service. When the inbox is full, a command waits briefly for a place and is refused if none opens. The specification and the HTTP API do not say this yet | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| A late action applied before the lapse succeeds; tests cover both orders | [specification](../specs/pachinko.allium), [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Records stay in memory, with no trait for the store until there is a second one; a restart is meant to rebuild the board from a write-ahead log, and starts empty until there is one | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Runtime uses tokio, axum and HTTP/1.1 with JSON; no authentication or TLS; binds loopback by default | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Request limits bound shape, never capacity | [specification](../specs/pachinko.allium), [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Pocket position rules; O(log N) target at 100,000 pockets | [pocket](../../crates/pocket/specs/pocket.allium), [pocket queue](../specs/pachinko.allium), [decision 0023](../decisions/0023-pocket-order.md) |
| Answers, refusal order, transport and domain refusals; rising UUIDv7 lease ids from a `LeaseIds` trait | [specification](../specs/pachinko.allium), [decision 0025](../decisions/0025-caller-contract.md) |
| Wall clock read once at start plus monotonic elapsed time; a lapse applies whole | [decision 0026](../decisions/0026-clock-model.md) |
| Consumer ids accepted on first use; publishers send none | [specification](../specs/pachinko.allium), [decision 0027](../decisions/0027-no-joining.md) |
| Record names, name-check refusal order and `PUT /records/{*name}` | [specification](../specs/pachinko.allium), [decision 0030](../decisions/0030-record-names-and-put-route.md) |
| Trace context carried untouched, with no service spans | [specification](../specs/pachinko.allium), [decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) |
| Read-only shed listing and new pocket first: after the MVP, with open points to ask the maintainer first. The library and Python show the discards already | [decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md) |
| Earlier public API, as a starting point and not a ruling | `git show 2ea0c5f:crates/libpachinko/src/lib.rs` |
