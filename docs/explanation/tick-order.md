---
title: "Tick order"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [tick_order]
requires: []
---

# Tick order

> **Design, not yet built.** The [specification](../specs/pachinko.allium) wins where
> they differ.

![The five steps of one tick, the order inside each step, and a worked example.](tick-order/one-tick.svg)

The [specification](../specs/pachinko.allium) states these rules as `TickDrains`,
`TickAppliesInOrder` and `TickReportsLeasesAndCounts`. See
[decision 0026](../decisions/0026-clock-model.md) for the clock source and held time,
and [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) for actions
that race a tick.

## Why lapses run first

A lapse can create a shed entry that is already due when its TTL is zero. A decay
removes an entry and makes nothing due. Running all lapses before all decays therefore
drains every due lease and shed entry in one pass.

## Consequences

A tick reads the time once, so a lease that expires while a tick runs waits for the next
tick.

Renewal order never breaks a lapse tie. Suppose consumers pull A then B, and later renew
B then A to the same deadline. A still lapses first because it was granted first.

The tick report lists lapsed leases in order and returns only two counts for decays.
Because decay order appears on no public surface, only an inspection seam can test it.
The order in which discards were created is visible: code that holds the board reads them in
that order.

Two orders are still open under
[decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md): the order of a
dead-letter listing, and which entry goes first when space must be reclaimed and two entries
share a `shed_at`. Tick order does not settle the second.

## Ties

Equal-expiry lapse ties break by grant order. Two other tie-breaks were considered, each
with its own cost:

| Tie-break | Cost |
| --- | --- |
| Pocket position | Reads positions or stores them in the lease index |
| Renewal order | Stores a renewal sequence and needs a rule for leases never renewed |
