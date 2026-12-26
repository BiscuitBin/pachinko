---
title: "Layering and dependency direction"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [dependency_boundaries]
requires: []
---

# Layering and dependency direction

The module graph runs one way: `main` uses `http` and `queue`, `http` uses `queue`, and
`queue` uses neither. A rule of the specification lives in `queue` and nowhere else.

| Module | Uses | Used by |
| --- | --- | --- |
| `main` | `http`, `queue` | nothing |
| `http` | `queue` | `main` |
| `queue` | nothing in the crate | `main`, `http` |

The two used to be crates, a library that performed no effect and a service that supplied
them. [Decision 0037](../decisions/0037-one-crate-one-queue.md) made them modules of one
crate, and the direction stayed.

Today there is one specification module, `pachinko.allium`, and `queue` implements it. When
a specification change splits the domain into modules, the code's modules follow it;
[Work with the specifications](../how-to/work-with-the-specs.md#add-a-module)
shows how a module states its imports.

## Why the direction matters

**The queue is testable without the wire.** Because `queue` names nothing of `http`, a
test sends it the same messages the service does, and no socket, body or status code is in
the way. The other half holds too: `http` can state no rule of its own, so a question
about behaviour has one place to look for its answer.

**Nobody reaches into the queue.** Its state, its lock and its clock are private, so the
only way to change a pocket is to send the queue a message, and each message leaves every
invariant standing.

## Where a side effect goes

The queue reads the clock in `src/queue/clock.rs`, through Tokio, and draws the random
bits of its lease ids through the `uuid` crate. Those are its only effects. Sockets,
signals, flags and standard output belong to `main` and `http`.

The rule that follows: **a test moves time by pausing Tokio's clock, never by waiting and
never by stubbing a global.** [Testing](../reference/testing.md) shows how.

## Enforcement

Privacy enforces most of it. `queue`'s submodules are private to it, and it re-exports
only the values its messages take and return. `unreachable_pub` in the crate's lint table
keeps anything below the crate root from being `pub` by accident. It does not fire in
`src/main.rs`, where a documented `pub` item can pass `just clippy`, so review keeps `pub`
out of that file.

rustc does not enforce the direction: it allows a cycle between modules of one crate, so
nothing mechanical stops `queue` from naming `crate::http`. Review does, through the
`rust-change` and `review-change` skills. Gate 7, `just metrics`, could: `rustqual.toml` has its
architecture section on and holds no `[[architecture.pattern]]` rule yet, and the first
one arrives with a fixture that breaks it
([decision 0012](../decisions/0012-metrics-gate.md)).

`mod_module_files` bans `mod.rs`, so every module is the file named after it and the
graph can be read from the file tree.

## Related pages

- [Architecture](architecture.md)
- [Specifications](specifications.md)
- [Testing](../reference/testing.md)
- [Quality gates](../reference/quality-gates.md)
- [Decision 0012](../decisions/0012-metrics-gate.md)
- [Decision 0037](../decisions/0037-one-crate-one-queue.md)
