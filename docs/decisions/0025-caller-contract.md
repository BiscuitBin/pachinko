---
title: "Decision 0025: The caller contract"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_caller_contract]
requires: []
---

# Decision 0025: The caller contract

## Context

Callers need one contract across the library and the HTTP wire. It must say what each
action answers, which refusals it can meet and in what order, and what a lease id looks
like. Allium 3 has no construct for a named rejection or an order of checks.

## Decision

We will emit answers from accepting rules and name specification refusals in order inside
surface `@guarantee` clauses with no firing rule. We will issue strictly rising RFC 9562
UUID version 7 lease ids through the library's `LeaseIds` trait.

| Action | Answers | Refusals in order checked |
| --- | --- | --- |
| Start deployment | Nothing | `ConfigRefused` (lists every broken bound) |
| Publish | `created`, `new_key`, `superseded` (includes deferral), or `stale` | `RankOutOfRange`, `InvalidRecordName`, `EqualRank` |
| Pull | Batch, `NoPocketAvailable` (limit at least 1), or `NothingClaimed` (limit below 1, no lease) | None |
| Renew | New `expires_at` | `LeaseNotActive`, `LeaseNotYours` |
| Ack or nack | New `expires_at` (repeats answer like the first) | `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict` |
| Release | Pocket fate (`queued` or `idle`) and lease id | `LeaseNotActive`, `LeaseNotYours` |

`NoPocketAvailable` and `NothingClaimed` are normal outcomes rather than refusals. The
queue will return the first refusal that applies and change nothing. Besides its result,
an answer or a refusal carries only the arguments that identify what it is about. A
refusal reveals nothing about another consumer's lease beyond that it is active.

| What decides the refusal | Layer that owns it |
| --- | --- |
| The request's encoding, size, or timing, or the service's readiness | Transport |
| The queue's state, its config, or the action's own values | The specification, which names it |

The two layers' checks interleave; [HTTP API](../reference/http-api.md) holds their order.

On the wire, each lease id will be a 36-character hyphenated lower-case UUID version 7.
Its timestamp is the claim's held time (`at`), stepped ahead when needed so ids only rise
and never repeat. Storing only the last id avoids unbounded history, whereas checking
every past id grows forever and random ids alone cannot prevent reuse. An ended lease may
be forgotten, so ended and never-issued ids both answer `LeaseNotActive`. A source that
breaks rising ids is a defect rather than a refusal.

The service's id source will draw 64 random bits once at start, and the service will
refuse to start if the operating system's random source fails. The figure shows the bits.

![A lease id has 48 bits of milliseconds and 74 counter bits. A new millisecond starts from a zero guard bit, 64 random bits and nine zero bits; within one millisecond each id adds one.](0025/lease-id.svg)

We rejected a `deferred` publish outcome because it would reveal that a consumer holds the
key. We also rejected one merged lease refusal because callers sending the wrong consumer
id can be told so.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| A lease id is neither a secret nor a permission | Neutral |
| Until a log restores the last id, a restart makes a repeated lease id unlikely, not impossible | Bad |
| A future log must guarantee that no lease id repeats across restarts; how is open | Neutral |
| Allium 3.6.1 reads no `@guarantee`, so tests must verify every guarantee and refusal order | Bad |
| Allium 3.6.1 misses overlapping guards, dead rules, omitted `created()` fields, and missing fields; review and tests must check them | Bad |
| Allium defines no clause order, so tests must show an unknown lease id is refused rather than an error | Bad |

Revisit this decision when callers are authenticated, a write-ahead log or second
transport arrives, or Allium adds named rejections.
