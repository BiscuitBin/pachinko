---
title: "Decision 0038: Shed-queue listing and new pocket first"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_shed_listing_and_new_pocket_first]
requires: []
---

# Decision 0038: Shed-queue listing and new pocket first

## Status

Accepted. The specification lets the code that holds the board read its discards. The rest
is not in the specification yet; open questions 2 and 6 stay there until the work lands
after the MVP.

## Context

Two open questions remain in [the specification](../specs/pachinko.allium): reading the
shed queues, and letting newly created pockets jump ahead for fast first service. A newly
onboarded tenant has nothing to do until its first pass through the queue, so first
service decides its time to value.

## Decision

We will add an opt-in switch for first-service pocket priority and a read-only operator
listing for both shed queues after the MVP. Each feature will land with its specification,
code, and tests in one change, library and service together.

![Five queued pockets. With the switch off, position decides. With it on, new pockets go first. A released new pocket goes to the back; one whose lease lapses keeps its standing.](0038/claim-order.svg)

**Ruled, new pocket first.** `config.new_pocket_first: Boolean = false` sets one value per
deployment with no finer opt-in; off matches current behaviour exactly. Only a pocket
created by `PublishIntoNewPocket` goes first; a revived pocket goes to the back. New
pockets go oldest first ahead of all others, and ordinary pockets may starve without a
bound, which the specification must state. After its first lease, a new pocket follows
today's rules. A release with records left gives it a fresh position at the back. A lapse
keeps its standing and retries it, and it parks at the threshold. A lapsed ordinary pocket
keeps its position and waits behind every new pocket. Two texts in
[the specification](../specs/pachinko.allium) must be reworded: "the pocket keeps its
place at the front" and "pullable again at once".

**Ruled, listing.** An operator will list both shed queues read-only, with no replay,
consuming, or revival; listing changes no state. `Discard.reason` and
`DeadLetter.nacked_by` stay because the listing shows them. The listing will never present
`shed_at` order as version order. To put a shed payload back, publish it again; its rank
is judged against the stored rank like any other.

> **Changed on 2027-01-01.** Pachinko now remembers the rank at which a key last left its
> pocket. This replaces the last sentence above: a payload that is put back is judged
> against the key's stored rank or, when the key has no record, its remembered rank. To put
> it back, publish it at a higher rank than that one. A nacked version is never accepted again
> at its own rank. At the highest rank, `2^63 - 1`, there is no higher one, so that key accepts
> no new version in that pocket.
>
> **Also changed on 2027-01-01.** The maintainer decided that the library and its Python package
> show the discards now, before the MVP. `discards` is read-only, covers the whole board, gives
> the discards in the order they were created, and changes no state. Listing dead letters, the
> HTTP routes and their security, capacity eviction and `new_pocket_first` still wait.

**Suggested, confirm first.** Add a Boolean on `Pocket` for first-service standing,
preferred by `PullClaimsFrontPocket` in [the board specification](../specs/pachinko.allium)
and cleared by release, idling, or revival. Never call it a mark. The maintainer confirmed
on 2027-01-01 only that the design leaves room for it.

**Undecided, ask the maintainer before starting:**

| Area | Open question |
| --- | --- |
| Listing order | Discards are settled: creation order. Open: dead letters, and ties at equal `shed_at` when capacity eviction arrives |
| Listing scope | Discards in the library and in Python are settled: the whole board. Open: dead letters and the HTTP routes, whole deployment or one pocket |
| Operator kind | Specification `actor` or entity |
| Route security | Transport and authentication |
| Priority model | Whether the suggested `Pocket` Boolean stands, what clears it, and its name |
| Switch-on transition | Effect on pockets already existing when `new_pocket_first` turns on |
| Public names | The library and Python call is settled: `discards`. Open: the flag, the HTTP routes and the call for dead letters |

## Consequences

| Consequence | Kind |
| --- | --- |
| Ordinary pockets, including lapsed ones, can starve indefinitely while new pockets arrive | Bad |
| Any fairness check assuming every queued pocket is eventually claimed holds only with the switch off | Neutral |
| The change adding the operator route must record transport and authentication in [Security model](../explanation/security-model.md), because it can expose shed payloads and trace context | Bad |
| No reason is recorded for refusing replay | Neutral |

Revisit if starvation needs a bound, or if operators need replay or revival.
