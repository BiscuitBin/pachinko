---
title: "Decision 0008: A std library with effects banned by a gate"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_std_library]
requires: []
---

# Decision 0008: A std library with effects banned by a gate

## Status

Accepted.

## Context

[Decision 0003](0003-effects-behind-traits.md) keeps effects out of `libpachinko`. We
could enforce that by dropping `std` or by keeping `std` and banning effect crates and
APIs mechanically.

## Decision

We will build `libpachinko` as an ordinary `std` crate with no `#![no_std]` and no wasm
target, and ban effects in that crate alone through `just effects`.

```mermaid
flowchart LR
    G["just effects"] --> C["Crate denylist (scripts/check-effects.sh)"]
    G --> S["std API bans (crates/libpachinko/clippy.toml)"]
    C -->|"checked on"| L["libpachinko normal dependency tree"]
    S -->|"checked on"| LT["libpachinko code and tests"]
    G -->|"proves every ban fires once"| F["tests/fixtures/effects-violation/"]
```

The std API bans cover `libpachinko`'s own tests, so tests needing a real effect live
under `crates/pachinko/tests/`. The crate denylist skips development dependencies, so a
test may use a seeded random generator. Every new kind of effect requires a decision
record, a ban, and a fixture line. Because clippy merges nothing across configs,
`crates/libpachinko/clippy.toml` repeats the root file. We deliberately allow
`std::env::consts` and `Backtrace::capture`.

| Rejected option | Why rejected |
| --- | --- |
| `no_std` with a wasm target check | No consumer asks for it; costs ordinary collections and still needs crate bans |
| `cargo-deny` crate bans | Applies to the whole workspace, including `pachinko` |
| `rustqual` path rules | Matches text, so aliases, globs, and macros escape |

## Consequences

| Consequence | Kind |
| --- | --- |
| `libpachinko` uses ordinary `std` types while `just effects` proves bans fire | Good |
| Root `clippy.toml` changes must be mirrored in `crates/libpachinko/clippy.toml` | Neutral |
| Review must catch unlisted crates or `std` items and unbuilt target or feature mixes | Bad |

Revisit for a `no_std` consumer, or if a ban cannot be made to fire on the fixture.
