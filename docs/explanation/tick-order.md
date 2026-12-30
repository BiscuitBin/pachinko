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

```mermaid
flowchart TD
    clock["Read clock once: at = max(now, latest)"]
    lapses["Lapse due leases: earliest expires_at, then grant order"]
    superseded["Decay due superseded records: earliest expires_at, then creation order"]
    letters["Decay due dead letters: earliest expires_at, then creation order"]
    report["Report lapsed leases in order and two decay counts"]
    clock --> lapses --> superseded --> letters --> report
```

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

Category beats deadline during decay: a superseded record due at 53 is removed before a
dead letter due at 13.

Renewal order never breaks a lapse tie. Suppose consumers pull A then B, and later renew
B then A to the same deadline. A still lapses first because it was granted first.

The tick report lists lapsed leases in order and returns only two counts for decays.
Because decay order appears on no public surface, only an inspection seam can test it.
Shed creation order will become visible if a listing reads entries in that order.
Listing order stays open under
[decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md), and tick order
never breaks ties for capacity removal.

## Ties

Equal-expiry lapse ties break by grant order. Two other tie-breaks were rejected for
their extra cost:

| Tie-break | Cost |
| --- | --- |
| Pocket position | Reads positions or stores them in the lease index |
| Renewal order | Stores a renewal sequence and needs a rule for leases never renewed |
