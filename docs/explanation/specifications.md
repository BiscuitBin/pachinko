---
title: "Specifications"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [specification_model]
requires: []
---

# Specifications

The Allium specifications decide what the crates do, and they win whenever code, handbook
or tests disagree with them
([decision 0002](../decisions/0002-specs-are-the-source-of-truth.md)). Each one imports the
ones below it and does not repeat their rules:

```mermaid
flowchart TD
    B["Board and leases: pachinko.allium"] --> Q["Pocket queue: pocket-queue.allium"]
    B --> P["One pocket: pocket.allium"]
    Q --> P
    P --> R["Records in a pocket: record-queue.allium"]
    B --> R
    Y["Python interface: record-queue-py.allium"] --> R
```

```mermaid
flowchart LR
    Q["Open question"] --> D["Maintainer decision"]
    D --> S["Specification"]
    S --> T["Tests from clauses"]
    T --> C["Code"]
    Q --x|never answer in code| C
```

A clean checker run confirms only that a module is well formed. Tests derived from its
clauses and code review verify that the code matches it
([decision 0025](../decisions/0025-caller-contract.md)).

## Open questions

An `open question` marks a product decision absent from the specification. Leave it
unanswered in code; a change that uncovers a new gap adds an `open question`.

Three questions remain open in [`pachinko.allium`](../specs/pachinko.allium): question 2
on reading the discard and dead-letter queues, question 6 on new pockets going first, and
question 12 on whether the remembered ranks of a pocket outlast it, if a later rule
removes pockets. The maintainer has ruled on questions 2 and 6 in [decision
0038](../decisions/0038-shed-listing-and-new-pocket-first.md), with details still
undecided, and those lines stay until their code lands. The rest of question 12 is ruled
and in the specifications.

Two more are open in [`pocket.allium`](../../crates/pocket/specs/pocket.allium): how someone
would see a parked pocket, and how a pocket is deleted, if at all. The maintainer left both
open on purpose on 2027-01-01.

## Boundaries

A specification leaves out programming language, framework, storage, transport and
layout. [Decisions](../decisions/README.md) and [Quality gates](../reference/quality-gates.md)
govern how this repository builds the code.
Behaviour outside a module's scope belongs in another module. A module imports one whose
rules it uses; see [Work with the specifications](../how-to/work-with-the-specs.md).
