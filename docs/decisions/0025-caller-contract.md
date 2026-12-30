---
title: "Decision 0025: The caller contract"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_caller_contract]
requires: []
---

# Decision 0025: The caller contract

## Context

[The specification](../specs/pachinko.allium) originally defined state transitions without
naming caller answers, refusal names, refusal order, or lease id form. Callers need one
consistent contract across the library and HTTP wire, while Allium 3 provides no construct
for named rejections or check ordering.

## Decision

We will emit answers from accepting rules and name specification refusals in order inside
surface `@guarantee` clauses with no firing rule. We will issue strictly rising RFC 9562
UUID version 7 lease ids through the library's `LeaseIds` trait.

| Action | Answers | Refusals in order checked |
| --- | --- | --- |
| Start deployment | Queue created | `ConfigRefused` (lists every broken bound) |
| Publish | `created`, `new_key`, `superseded` (includes deferral), or `stale` | `RankOutOfRange`, `InvalidRecordName`, `EqualRank` |
| Pull | Batch, `NoPocketAvailable` (limit at least 1), or `NothingClaimed` (limit below 1, no lease) | None |
| Renew | New `expires_at` | `LeaseNotActive`, `LeaseNotYours` |
| Ack or nack | New `expires_at` (repeats answer like the first) | `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict` |
| Release | Pocket fate (`queued` or `idle`) and lease id | `LeaseNotActive`, `LeaseNotYours` |

`NoPocketAvailable` and `NothingClaimed` are normal outcomes rather than refusals. The
queue will return the first refusal that applies and change nothing. Each answer or
refusal carries only identifying arguments, and a refusal reveals nothing about another
consumer's lease beyond that it is active.

```mermaid
flowchart LR
    R["Caller request"] --> T{"Encoding, size, timing, or readiness?"}
    T -->|"Yes"| TR["Transport refusal"]
    T -->|"No"| Q{"Queue state, config, or action values?"}
    Q -->|"Refused"| SR["Named specification refusal"]
    Q -->|"Accepted"| A["Rule fires and emits answer"]
```

On the wire, each lease id will be a 36-character hyphenated lower-case UUID version 7.
Its timestamp is the claim's held time (`at`), stepped ahead when needed so ids only rise
and never repeat. Storing only the last id avoids unbounded history, whereas checking
every past id grows forever and random ids alone cannot prevent reuse. An ended lease may
be forgotten, so ended and never-issued ids both answer `LeaseNotActive`. A source that
breaks rising ids is a defect rather than a refusal.

We rejected a `deferred` publish outcome because it would reveal that a consumer holds the
key. We also rejected one merged lease refusal because callers sending the wrong consumer
id can be told so.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| A lease id is neither a secret nor a permission | Neutral |
| Restarting a deployment must never reuse an earlier lease id; persistence remains open | Bad |
| Allium 3.6.1 reads no `@guarantee`, so tests must verify every guarantee and refusal order | Bad |
| Allium 3.6.1 misses overlapping guards, dead rules, omitted `created()` fields, and missing fields; review and tests must check them | Bad |
| Allium defines no clause order, so tests must show an unknown lease id is refused rather than an error | Bad |

Revisit this decision when callers are authenticated, a write-ahead log or second
transport arrives, or Allium adds named rejections.
