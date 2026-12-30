---
title: "Decision 0023: Pocket order held on the pocket"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_pocket_order]
requires: []
---

# Decision 0023: Pocket order held on the pocket

## Context

Queued pockets need a claim order, and lapsed pockets must keep their place. Unconditional
positions on every pocket went stale when pockets idled or parked.

## Decision

We will keep `position` on `Pocket` only while `queued` or `leased`, sharing one rising
counter between pockets and records.

| Event | Pocket becomes | Position |
| --- | --- | --- |
| A publish creates or revives the pocket | `queued` | New, at the back |
| A pull claims it | `leased` | Kept |
| A release leaves records | `queued` | New, at the back |
| A lapse below the expiry limit leaves records | `queued` | Kept |
| A release, or a lapse below the limit, leaves no records | `idle` | Cleared |
| A lapse reaches the expiry limit | `parked` | Cleared |

Keeping `position` while leased restores a lapsed pocket's place, so two lapses in either
order leave pocket order unchanged. Test inspection will match
[the specification](../specs/pachinko.allium): pocket position is optional, and listed
order covers queued pockets only.

| Rejected option | Why rejected |
| --- | --- |
| Position in every state | Stale on idle and parked pockets |
| Queue-owned queued list | Two lapses can swap the order |
| Queue-owned queued-and-leased list | Needs black-box list functions Allium cannot check |
| Position saved on the lease | Every lease-ending rule must clear it |

## Status

Accepted.

## Consequences

Claim, release, idle, and park target O(log N) at 100,000 pockets (a `BTreeSet` by
position then pocket key meets this). Replaying a raw command log is non-deterministic
because the queue reads the clock, draws lease ids, and depends on tick timing. A future
log must record those inputs or state transitions.

Revisit if Allium gains ordered relationships, recovery needs a separate order, or one
queue needs priority classes.
