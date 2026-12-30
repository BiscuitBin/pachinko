---
title: "Terminology"
kind: "project"
audience: [contributor, maintainer, operator, agent]
canonical_for: [project_terminology]
requires: []
---

# Terminology

The Vocabulary section of [`pachinko.allium`](../specs/pachinko.allium) defines every
domain word, state, position, tick, outcome, latest time, publish outcome and pocket
fate. Add any new domain word there. Caller answers live in
[decision 0025](../decisions/0025-caller-contract.md), and Allium terms such as surface
and guarantee live in `allium-skill-reference/allium/language-reference.md`.

## Domain entities and banned synonyms

```mermaid
erDiagram
    QUEUE ||--o{ POCKET : "orders"
    POCKET ||--o{ RECORD : "one per record key"
    POCKET ||--o| LEASE : "at most one active"
    CONSUMER ||--o| LEASE : "at most one active"
    LEASE ||--o{ RECORD : "holds until it ends"
    POCKET ||--o{ SUPERSEDED_RECORD : "lost to a higher rank"
    POCKET ||--o{ DEAD_LETTER : "nacked"
```

Avoid the synonyms below in addition to the words the specification already bans.

| Say | Avoid |
| --- | --- |
| pocket | group, partition |
| record | item, event |
| supersede | dedupe, upsert |
| dead letter | poison message |
| lease | lock |
| payload | body, value |
| held set | transaction |
| deployment (one queue each) | topic |

## Repository terms

| Say | Means | Avoid |
| --- | --- | --- |
| the library | `libpachinko` | "the crate" (there are two), core, engine, SDK |
| the service | `pachinko`; bare `pachinko` means the service, never the repository | server, daemon, app |
| caller | Code that calls `libpachinko` | consumer (a domain word) |
| effect | Clock, randomness, filesystem, network, environment or threads ([Architecture](../explanation/architecture.md)) | I/O (standard input and output are not effects) |
| effect trait, fake | The library's trait for one effect; its working in-memory implementation for tests | port, adapter; mock, stub (a fake behaves and records no calls) |
| specification module | One `.allium` file without its extension, as `just plan-spec <module>` takes | module alone, where a Rust module could be meant |
| recipe | A `Justfile` target, the only interface to the checks | script, task |
| workspace | The two Cargo crates only, never the whole repository | |
| gate | Any check that can fail the build ([Quality gates](../reference/quality-gates.md)) | `lint` or `test` (`lint` is one recipe; `test` runs outside `just check`) |
