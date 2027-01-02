---
title: "Terminology"
kind: "project"
audience: [contributor, maintainer, operator, agent]
canonical_for: [project_terminology]
requires: []
---

# Terminology

Three specifications define every domain word, each in its Vocabulary section. Add a new
word to the one that owns the thing it names. The board's file imports nothing, so it also
defines each shared word that it uses, from the board's side. Keep the two entries in
agreement.

| Specification | Defines |
| --- | --- |
| [`record-queue.allium`](../../crates/record-queue/specs/record-queue.allium) | What happens inside one pocket: record, version, rank, payload, position, mark, held set, supersede, stale, deferred, shed, discard, dead letter, remembered rank, rank memory |
| [`pocket.allium`](../../crates/pocket/specs/pocket.allium) | One pocket: key, position in line, number, hold, and the states queued, held, idle and parked |
| [`pachinko.allium`](../specs/pachinko.allium) | Everything around the pockets: board, pocket queue, lease, lease facility, consumer, publisher, tick, shed queues |

Refusals are the exception: each specification, `record-queue-py.allium` included, defines
its own.

## Domain words

![One board. Each pocket has a record queue, and one pocket is held. Beside the pockets, the deployment keeps two shed queues: the discard queue and the dead-letter queue.](terminology/queue.svg)

Name each queue in full: record queue, pocket queue, discard queue, dead-letter queue. Only
inside the `record-queue` and `record-queue-py` specifications does "queue" alone mean a
record queue.

A version leaves its record queue acked or shed. A shed version is a discard or a dead
letter, and stays visible until it decays or its space is needed:

![An accepted publish joins the record queue, or goes to the discard queue if it is stale. From the record queue an acked version is consumed, a nacked one becomes a dead letter, and a superseded one becomes a discard.](terminology/shed.svg)

Avoid the synonyms below in addition to the words the specifications already ban.

| Say | Avoid |
| --- | --- |
| board (the layer above the pockets, one per deployment) | "queue" alone, outer queue |
| pocket | group, partition |
| record | item, event |
| record queue (one per pocket) | inner queue |
| pocket queue (the order of the queued pockets) | queue of pockets |
| supersede | dedupe, upsert |
| shed | drop, evict; "discard" as a verb |
| discard (a version shed as superseded or stale) | superseded record, outranked version |
| dead letter (a version shed as nacked) | poison message |
| arrival (the number a caller gives `record-queue` with a publish) | position (what the record queue makes of it), timestamp |
| lease | lock |
| payload | body, value |
| held set | transaction |
| deployment (one board each) | topic |

## Repository terms

| Say | Means | Avoid |
| --- | --- | --- |
| the library | `libpachinko` | "the crate" (there are six), core, engine, SDK |
| `pocket` | The crate for one pocket, always by name | the library |
| `record-queue`, `record-queue-py` | The crate for the queue inside a pocket and its Python bindings, always by name | the library, the queue |
| the service | `pachinko`; bare `pachinko` means the service, never the repository | server, daemon, app |
| caller | Code that calls `libpachinko`, `pocket`, `record-queue` or `record-queue-py` | consumer (a domain word) |
| client | A program that calls the service over HTTP | caller, user |
| effect | Clock, randomness, filesystem, network, environment or threads ([Architecture](../explanation/architecture.md)) | I/O (standard input and output are not effects) |
| effect trait, fake | The library's trait for one effect; its working in-memory implementation for tests | port, adapter; mock, stub (a fake behaves and records no calls) |
| specification module | One `.allium` file without its extension, as `just plan-spec <module>` takes | module alone, where a Rust module could be meant |
| recipe | A `Justfile` target, the only interface to the checks | script, task |
| workspace | The six Cargo crates only, never the whole repository | |
| gate | Any check that can fail the build ([Quality gates](../reference/quality-gates.md)) | `lint` or `test` (`lint` is one recipe; `test` runs outside `just check`) |
