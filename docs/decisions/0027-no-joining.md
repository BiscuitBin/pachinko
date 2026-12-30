---
title: "Decision 0027: No joining"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_no_joining]
requires: []
---

# Decision 0027: No joining

## Context

Earlier specifications required publishers and consumers to join before acting, adding
routes and refusals nobody planned to use. The first use is one consumer with many workers
and one or a few publishers, and joining can arrive later with intent.

## Decision

We will drop joining for publishers and consumers. A consumer is the id it sends, accepted
on first use, a publisher sends no id, and the batch publish route is `POST /records`.

`Publishing` has no `facing` clause on purpose. Because an Allium surface cannot face a
`String`, [the specification](../specs/pachinko.allium) declares `external entity Consumer`
under its one waiver (`missingSourceHint`) without claiming id uniqueness.

| Rejected option | Why rejected |
| --- | --- |
| `Consumer` entity on first use | Keeps one entity per id ever sent with no removal rule |
| Surface showing every active lease | Loses the caller's consumer id |
| Context on an active lease | Surface vanishes for a party with no lease that must pull |

## Status

Accepted.

## Consequences

Two workers sending the same consumer id will share one lease, and nothing catches that
mistake. Tests must pin that a consumer's lease index entry goes on release and expiry.
Drop the `missingSourceHint` waiver when a second module governs consumers or the checker
stops asking.

Revisit when two clients must be told apart, a taken id refused, or a publisher
identified.
