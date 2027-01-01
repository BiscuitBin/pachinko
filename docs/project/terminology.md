---
title: "Terminology"
kind: "project"
audience: [contributor, maintainer, operator, agent]
canonical_for: [project_terminology]
requires: []
---

# Terminology

Two specifications define every domain word, each in its Vocabulary section. Add a new word
to the one that owns the thing it names.

| Specification | Defines |
| --- | --- |
| [`record-queue.allium`](../../crates/record-queue/specs/record-queue.allium) | What happens inside one pocket: record, version, rank, payload, position, mark, held set, supersede, stale, deferred, shed, discard, dead letter, remembered rank, rank memory |
| [`pachinko.allium`](../specs/pachinko.allium) | Everything around it: queue, pocket, lease, consumer, publisher, tick, shed queues |

Refusals are the exception: each specification, `record-queue-py.allium` included, defines
its own.

## Domain words

![One queue. Each pocket has a record queue, and one pocket is leased. Beside the pockets, the deployment keeps two shed queues: the discard queue and the dead-letter queue.](terminology/queue.svg)

"Queue" alone means the deployment's one queue. Name the others in full. Only inside the
`record-queue` and `record-queue-py` specifications does "queue" alone mean a record queue.

A version leaves its record queue acked or shed. A shed version is a discard or a dead
letter, and stays visible until it decays or its space is needed:

![An accepted publish joins the record queue, or goes to the discard queue if it is stale. From the record queue an acked version is consumed, a nacked one becomes a dead letter, and a superseded one becomes a discard.](terminology/shed.svg)

Avoid the synonyms below in addition to the words the specifications already ban.

| Say | Avoid |
| --- | --- |
| pocket | group, partition |
| record | item, event |
| record queue (one per pocket) | inner queue, pocket queue |
| supersede | dedupe, upsert |
| shed | drop, evict; "discard" as a verb |
| discard (a version shed as superseded or stale) | superseded record, outranked version |
| dead letter (a version shed as nacked) | poison message |
| arrival (the number a caller gives `record-queue` with a publish) | position (what the record queue makes of it), timestamp |
| lease | lock |
| payload | body, value |
| held set | transaction |
| deployment (one queue each) | topic |

## Repository terms

| Say | Means | Avoid |
| --- | --- | --- |
| the library | `libpachinko` | "the crate" (there are four), core, engine, SDK |
| `record-queue`, `record-queue-py` | The single-pocket crate and its Python bindings, always by name | the library, the queue |
| the service | `pachinko`; bare `pachinko` means the service, never the repository | server, daemon, app |
| caller | Code that calls `libpachinko`, `record-queue` or `record-queue-py` | consumer (a domain word) |
| client | A program that calls the service over HTTP | caller, user |
| effect | Clock, randomness, filesystem, network, environment or threads ([Architecture](../explanation/architecture.md)) | I/O (standard input and output are not effects) |
| effect trait, fake | The library's trait for one effect; its working in-memory implementation for tests | port, adapter; mock, stub (a fake behaves and records no calls) |
| specification module | One `.allium` file without its extension, as `just plan-spec <module>` takes | module alone, where a Rust module could be meant |
| recipe | A `Justfile` target, the only interface to the checks | script, task |
| workspace | The four Cargo crates only, never the whole repository | |
| gate | Any check that can fail the build ([Quality gates](../reference/quality-gates.md)) | `lint` or `test` (`lint` is one recipe; `test` runs outside `just check`) |
