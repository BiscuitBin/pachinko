---
title: "Prior art"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [prior_art]
requires: []
---

# Prior art

No surveyed product reproduces pachinko's model. Every surveyed queue that keeps the
newest version uses arrival order, while only surveyed data stores compare a version.
Across the systems read, none lets a publisher-supplied rank replace a record inside a
pocket held under an exclusive lease.

In this model, a lease covers a whole pocket and storage keeps one ranked record per key.
A lower rank loses at publish even when it arrives last, and a higher rank waits out an
active lease.

## Closest systems

"Not found" means the pages read were silent.

| Nearest system | Shares | Lacks, or not found |
| --- | --- | --- |
| Azure Service Bus sessions | Exclusive, renewable lock on a whole session | Lacks supersede and parking a failing session. Not found: deferral |
| BullMQ with Pro groups | One at a time per group, round-robin, newest waits | Lacks rank (arrival order). Not found: lease across pulls, parking a group. Commercial licence |
| Hatchet concurrency keys | Fairness between groups; keeps newest queued | Lacks rank (arrival order). Not found: lease across pulls, parking |
| Kubernetes `client-go` workqueue | Defers a repeat while its key is held | Lacks lease, timeout, payload, rank and persistence; single process |
| PostgreSQL, hand-built | Every primitive, including replace-on-comparison | Lacks the queue itself. Not found: a library combining them |
| `leasedkeyq` | Keyed, leased, replaces a waiting value in place | Lacks rank, pocket-wide lease and persistence; alpha |
| Elasticsearch external versioning | Rejects a version that is not higher | Store with no queue or lease |

## Build or adopt

No surveyed system can be adopted as it stands. Every surveyed path still requires
building the rank rule, the held record with its deferred successor, and pocket parking.

The survey made no recommendation to build and costed no option. It inferred that
PostgreSQL alone would keep the rules in one system. Building a dedicated service is a
repository choice ([decision 0037](../decisions/0037-clean-slate.md)), separate from the
survey. See [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) for
rejected runtimes and stores.

## Survey limits and archive

Product claims rest on documentation and three source trees as read on 2026-11-12, mostly
by one reader. Nothing from another system was installed or run.

The [archived full survey](../../.scratch/research/prior-art.md) keeps the rank-width,
pocket-naming and tracing evidence used by
[decision 0025](../decisions/0025-caller-contract.md),
[decision 0030](../decisions/0030-record-names-and-put-route.md) and
[decision 0033](../decisions/0033-distributed-tracing-context-propagation.md). See
[`pachinko.allium`](../specs/pachinko.allium) and
[decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md) for the answers to
the questions it surveyed.
