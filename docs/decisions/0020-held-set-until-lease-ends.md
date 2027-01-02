---
title: "Decision 0020: Held records kept until the lease ends"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_held_set]
requires: []
---

# Decision 0020: Held records kept until the lease ends

## Status

Accepted.

## Context

Consumers mark held records while publishers publish newer versions of the same keys.
Earlier rules settled a record as soon as it was marked and let a newer version replace a
held one. That caused two faults:

![Two timelines. In one, a version is superseded while held and then dead-lettered too. In the other, a key is acked, published again, and handed out twice under one lease.](0020/defect.svg)

## Decision

We will keep every held record in the lease's held set until the lease ends.
[The record queue's specification](../../crates/record-queue/specs/record-queue.allium)
holds the rules for each record, and [the board's](../specs/pachinko.allium) says when a
lease ends.

![Held record lifecycle: pulled into the held set, marked acked or nacked, with newer versions deferred until lease end.](0020/held-record.svg)

![Six lease-end outcomes by mark and deferral: unsettled requeues or supersedes, acked consumes, nacked dead-letters, and deferred versions queue.](0020/lease-end.svg)

A key nobody marked keeps its place in the pocket. Behind a marked version, the newer
version is a new arrival:

![A newer version of an unsettled key takes the held position, 11. Behind an acked or nacked version it is queued where it arrived, at 14.](0020/positions.svg)

Consumers work on a stable set, and marks survive lapses so finished work stays done and
retries are safe. Each leaving version ends in one place, and one stored rank judges every
publish. We rejected removing records at ack or nack because of the two faults above.

## Consequences

A pocket can hold two versions of one key. A consumer pulling continuously without
releasing keeps acked records stored and holds back dead letters.

Revisit if marks must act before lease end or be retractable, if records are bounded, or
if a durable store cannot reconcile a held set in one step.
