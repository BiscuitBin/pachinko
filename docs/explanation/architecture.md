---
title: "Architecture"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [system_architecture]
requires: []
---

# Architecture

The workspace holds two crates
([decision 0001](../decisions/0001-library-and-service.md)). `libpachinko` holds the
domain and performs no effect. `pachinko` is the service and the only place an effect
happens. The service depends on `libpachinko`, never the reverse.

Both crates are stubs today. `libpachinko` exports `version()`, and the `pachinko` binary
prints `pachinko <version>` and exits.

```mermaid
flowchart LR
    Spec["docs/specs/pachinko.allium"] -- decides behaviour --> Lib
    subgraph Lib ["libpachinko: no effects"]
        D["Domain"] --> T["Effect traits"]
        F["Fakes, for tests"] -. implement .-> T
    end
    subgraph Svc ["pachinko: every effect"]
        R["Real implementations"]
    end
    R -. implement .-> T
    Svc == depends on ==> Lib
```

See [Repository map](../project/repository-map.md) for layout and root
[`Cargo.toml`](../../Cargo.toml) for workspace configuration, lints and profiles. See
[decision 0007](../decisions/0007-dependency-policy.md) for caret ranges and `Cargo.lock`,
[decision 0015](../decisions/0015-container-image.md) for the container image,
[decision 0016](../decisions/0016-release-process.md) for releases and
[decision 0013](../decisions/0013-api-reference-on-github-pages.md) for GitHub Pages.

## The effects boundary

Six effects are named: clock, randomness, filesystem, network, environment and threads.
For each one the domain needs, `libpachinko` defines a trait with a working fake beside
it, and `pachinko` supplies the real implementation. All three land together with the
specification change that names the effect
([decision 0003](../decisions/0003-effects-behind-traits.md)). None exists yet.

Standard input and output are not effects. The library may write to a writer handed to it,
while [`Cargo.toml`](../../Cargo.toml) still lints direct printing to standard output or
standard error.

Tests inject fakes through the traits and never stub a global. A stubbed global leaks
state between tests and hides external reach
([Test and debug](../how-to/test-and-debug.md)).

`libpachinko` uses the standard library and enforces the boundary through `just effects`
([decision 0008](../decisions/0008-std-library.md)).
[`scripts/check-effects.sh`](../../scripts/check-effects.sh) owns the crate bans,
[`crates/libpachinko/clippy.toml`](../../crates/libpachinko/clippy.toml) owns the
standard-library bans, and [Quality gates](../reference/quality-gates.md) lists the gate
steps.

## Dependency direction

Cargo refuses a normal dependency cycle between the two crates. Cargo still permits a
cycle through a development dependency, so code review enforces that edge.

Inside `libpachinko`, Rust modules follow the specification's import graph: a module may
use only what its specification module imports. Only one specification module exists
today, so there is no import order to enforce yet.

`rustc` allows cycles between modules in one crate. Once a second specification module
exists, `just metrics` will enforce module direction through one
`[[architecture.pattern]]` entry per module in [`rustqual.toml`](../../rustqual.toml).
That rule returns with a fixture ([decision 0012](../decisions/0012-metrics-gate.md));
none exists today.

Module pattern rules cannot see `super::super::` paths, crate aliases such as
`use crate as root` or root re-exports. Inside `libpachinko`, code names each item by its
module path and avoids root re-exports; code review enforces that rule.

## Rulings that bind the rebuild

> **Design, not yet built.** The [specification](../specs/pachinko.allium) wins where they
> differ.

The rulings below stand for the rebuild
([decision 0037](../decisions/0037-clean-slate.md)). Each row points to its owner. See
[HTTP API](../reference/http-api.md) for routes, error codes and shutdown, and
[Configuration](../reference/configuration.md) for flags.

| Ruling | Owner |
| --- | --- |
| Behaviour: pockets, leases, marks, refusals and the tick | [specification](../specs/pachinko.allium) |
| One task owns the queue; handlers send commands on a bounded channel with no mutex; the tick uses its own lane, polled first | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| A late action applied before the lapse succeeds; tests cover both orders | [specification](../specs/pachinko.allium), [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Records stay in memory behind a `PocketRecords` trait, with one contract check every store passes | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Runtime uses tokio, axum and HTTP/1.1 with JSON; no authentication or TLS; binds loopback by default | [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Request limits bound shape, never capacity | [specification](../specs/pachinko.allium), [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) |
| Pocket position rules; O(log N) target at 100,000 pockets | [specification](../specs/pachinko.allium), [decision 0023](../decisions/0023-pocket-order.md) |
| Answers, refusal order, transport and domain refusals; rising UUIDv7 lease ids from a `LeaseIds` trait | [specification](../specs/pachinko.allium), [decision 0025](../decisions/0025-caller-contract.md) |
| Wall clock read once at start plus monotonic elapsed time; a lapse applies whole | [decision 0026](../decisions/0026-clock-model.md) |
| Consumer ids accepted on first use; publishers send none | [specification](../specs/pachinko.allium), [decision 0027](../decisions/0027-no-joining.md) |
| Record names, name-check refusal order and `PUT /records/{*name}` | [specification](../specs/pachinko.allium), [decision 0030](../decisions/0030-record-names-and-put-route.md) |
| Trace context carried untouched, with no service spans | [specification](../specs/pachinko.allium), [decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) |
| Read-only shed listing and new pocket first (not in the specification yet) | [decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md) |
| Public types are `Send + Sync + 'static`, `Clone`, `Debug` and `#[non_exhaustive]`; errors are `thiserror` enums | [`AGENTS.md`](../../AGENTS.md) |
