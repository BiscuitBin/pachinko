---
title: "Specifications"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [specification_model]
requires: []
---

# Specifications

The Allium specification in [`docs/specs/pachinko.allium`](../specs/pachinko.allium)
decides what `libpachinko` and `pachinko` do, and it wins whenever code, handbook or tests
disagree with it ([decision 0002](../decisions/0002-specs-are-the-source-of-truth.md)).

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
question 12 on where the remembered ranks of keys that have left are kept, and whether they
outlast a removed pocket. The maintainer has ruled on questions 2 and 6 in
[decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md), with details
still undecided, and those lines stay until their code lands. The rules that question 12
first asked for are now in the specification.

## Boundaries

A specification leaves out programming language, framework, storage, transport and
layout. [Decisions](../decisions/README.md) and [Quality gates](../reference/quality-gates.md)
govern how this repository builds the code.
Behaviour outside the root module's scope belongs in a new module. The root imports a
module whose rules it uses. It may also refer to one for its words alone, as it does to
[`record-queue.allium`](../../crates/record-queue/specs/record-queue.allium); see
[Work with the specifications](../how-to/work-with-the-specs.md).
