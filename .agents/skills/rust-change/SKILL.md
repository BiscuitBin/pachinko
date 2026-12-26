---
name: rust-change
description: Implement or review a change to either crate with the effects boundary, tests and documentation evidence the invariants require.
---

# Change the code

1. Read `AGENTS.md` and `docs/explanation/architecture.md`. Identify where the change lands: `src/queue.rs` and `src/queue/` hold the domain, `src/http.rs` the wire and `src/main.rs` the flags, the listener and the ticker. `queue` never names `http`.
2. Find the clause. Every behaviour has an owning module under `docs/specs/`; read the rule, its guards and its outcomes before writing code. If no clause says what you need, this is a `spec-change` first, not a judgement call in code. The exception is what the specification leaves to the service, such as a route, a flag or a gate's harness: cite the ticket or the handbook page in place of the clause.
3. Keep `Queue` the one deep object. A rule goes behind an existing message where one fits; a new message must show that the behaviour is missing without it. Take the lock once per message, never hold it across an await, and refuse before changing anything, the latest time included. Read the clock only through `Clock`. A new kind of effect in `queue`, such as a file or a socket, needs a decision record before code.
4. Derive the test from the clause before implementing, and confirm it fails first. It lives under `#[cfg(test)]` beside the module, is named after the rule or guarantee, drives the queue through `Checked` so that every invariant is checked after each message, and moves time by advancing Tokio's paused clock. A wire test sends a request through the router. A test already green proves nothing about the new behaviour.
5. No item is `pub`. A refusal is a variant of the one `thiserror` enum, `Refusal`, and `http` maps it to a status and a code.
6. Silence a lint only with `#[expect(lint, reason = "...")]` on the item it names, never a blanket `allow`, and never write `unsafe`; the lint table forbids it. An inner `#![allow(lint, reason = "...")]` passes both attribute lints, so the gate cannot see it: reject it in review, and use `#![expect(...)]` instead (decision 0009).
7. Run `just fmt-check`, `just clippy`, `just metrics`, `just test` and `just coverage`, then `just check` before handoff.
8. Report by `file:line`: what changed, which clause it implements, and which test proves it.
