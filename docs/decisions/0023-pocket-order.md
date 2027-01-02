---
title: "Decision 0023: Pocket order held on the pocket"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_pocket_order]
requires: []
---

# Decision 0023: Pocket order held on the pocket

## Status

Accepted.

## Context

Queued pockets need a claim order, and lapsed pockets must keep their place. Unconditional
positions on every pocket went stale when pockets idled or parked.

## Decision

We will keep `position` on `Pocket` only while `queued` or `held`, sharing one rising
counter between pockets and records.

![Pocket states. Queued and held pockets have a position: a pull and a lapse keep it, a release gives a new one at the back. Idle and parked pockets have none.](0023/pocket-states.svg)

Keeping `position` while held restores a lapsed pocket's place, so two lapses in either
order leave pocket order unchanged. The position on the pocket is the truth.
[The pocket queue](../specs/pocket-queue.allium) covers queued pockets only. It may keep an
index, worked out from the positions, and a test will compare the two. Ruled by the
maintainer on 2027-01-01.

| Rejected option | Why rejected |
| --- | --- |
| Position in every state | Stale on idle and parked pockets |
| A list of queued pockets as the truth | Two lapses can swap the order |
| A list of queued and held pockets as the truth | Needs black-box list functions Allium cannot check |
| Position saved on the lease | Every lease-ending rule must clear it |

## Consequences

Claim, release, idle, and park target O(log N) at 100,000 pockets (a `BTreeSet` by
position then pocket key meets this). Replaying a raw command log is non-deterministic
because the board reads the clock, draws lease ids, and depends on tick timing. A future
log must record those inputs or state transitions.

Revisit if Allium gains ordered relationships, recovery needs a separate order, or one
queue needs priority classes.
