---
title: "Decision 0020: Held records kept until the lease ends"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_held_set]
requires: []
---

# Decision 0020: Held records kept until the lease ends

## Context

Consumers mark held records while publishers publish newer versions of the same keys.
Settling records immediately creates a conflict between active marks and incoming
supersedes.

## Decision

We will keep every held record in the lease's held set until the lease ends;
[the specification](../specs/pachinko.allium) holds all behaviour.

![Held record lifecycle: pulled into the held set, marked acked or nacked, with newer versions deferred until lease end.](0020/held-record.svg)

![Six lease-end outcomes by mark and deferral: unsettled requeues or supersedes, acked consumes, nacked dead-letters, and deferred versions queue.](0020/lease-end.svg)

Consumers work on a stable set, and marks survive lapses so finished work stays done and
retries are safe. Each leaving version ends in one place, and one stored rank judges every
publish. We rejected removing records at ack or nack because one version could be shed
twice and one key handed out twice under one lease.

## Status

Accepted.

## Consequences

A pocket can hold two versions of one key. A consumer pulling continuously without
releasing keeps acked records stored and holds back dead letters.

Revisit if marks must act before lease end or be retractable, if records are bounded, or
if a durable store cannot reconcile a held set in one step.
