# Specification notes from the Python double

The Python double under `double/` is derived from `docs/specs/pachinko.allium` alone.
This file records every place where the specification was silent or ambiguous, or
forced an interpretation, and every catalog row the double ports although it asserts
more than the specification states (labelled `impl-choice`). It is the deliverable the
maintainer uses to judge the specification: each note ends with the question it leaves.

Each note gives its id, the ticket that wrote it, the rule, invariant, entity or comment
it concerns, what the specification says, what the double does, and the question.

The findings come first. The 38 notes follow, each under one of four headings and in id
order within it, keeping the id it was written with. By the ticket that wrote it:

| Ticket | [A ported scenario disagreed](#where-a-ported-scenario-disagreed-with-the-specification) | [Ambiguous](#where-the-specification-is-ambiguous) | [Silent](#where-the-specification-is-silent) | [The `impl-choice` rows](#the-impl-choice-rows) |
| --- | --- | --- | --- | --- |
| PD01 | — | [N02](#n02-a-payload-is-bytes)†, [N06](#n06-a-reference-to-an-entity-is-that-entitys-key)†, [N07](#n07-a--b-in-an-invariant-compares-entities-not-their-fields), [N08](#n08-a-field-declared-when-status---is-the-entitys-shape-not-an-invariant)†, [N12](#n12-nothing-joins-so-no-join-names-an-id-already-taken) | [N01](#n01-timestamps-and-durations-are-whole-milliseconds), [N03](#n03-a-rank-is-a-signed-64-bit-integer-a-position-unbounded), [N05](#n05-a-lease-has-an-id-which-the-specification-declares), [N11](#n11-the-equal-rank-publish-is-the-publish-tables-refusal-equalrank) | [N04](#n04-the-queues-first-position-is-0), [N09](#n09-a-config-that-breaks-a-bound-is-refused-at-start-with-configrefused), [N10](#n10-a-publish-names-no-publisher) |
| PD02 | [N13](#n13-batch-expiry-and-renew-answers-before-t51-a-batch-carried-no-expiry) | [N14](#n14-the-pull-tables-refusal-is-unreachable) | [N15](#n15-a-pull-draws-a-lease-id-only-when-it-creates-a-lease)†, [N17](#n17-s019s-large-ranks-are-the-signed-64-bit-extremes-the-doubles-too), [N19](#n19-a-pull-whose-limit-is-not-positive-claims-no-pocket-without-a-lease), [N20](#n20-renews-refusals-are-leasenotactive-and-leasenotyours-and-an-unknown-lease-id-meets-leasenotactive) | [N16](#n16-s012-s015-and-s022-assert-absolute-positions-from-0), [N18](#n18-a-pull-by-a-consumer-id-never-sent-before-is-accepted-and-a-renew-is-judged-by-its-lease) |
| PD03 | [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing) | [N21](#n21-the-refusals-of-a-mark-follow-leaseactionrefusals-leasenotactive-leasenotyours-recordnotheld-markconflict), [N26](#n26-the-release-tables-refusal-past-fencing-is-unreachable), [N28](#n28-a-refused-action-reads-no-clock-s085) | [N25](#n25-one-lease-end-sends-freed-smallest-held-position-first), [N27](#n27-an-idle-or-parked-pocket-has-no-position) | [N22](#n22-an-ack-nack-or-release-by-a-consumer-id-never-sent-before-is-judged-by-its-lease-and-the-lease-read-answers-none), [N23](#n23-s090s-lease-view-lists-the-held-records-smallest-position-first) |
| PD04 | [N31](#n31-s091s-record-order-is-the-rusts-inspection-shape-not-behaviour), [N32](#n32-a-deferral-answers-superseded-as-the-rust-does-before-t51-answered-nothing) | — | [N30](#n30-a-deferred-version-shed-by-a-later-publish-takes-the-publishs-now) | [N29](#n29-s091-pins-the-order-of-the-entries-one-lease-end-creates) |
| PD05 | [N38](#n38-pd05s-ports-of-the-rusts-inspection-shapes) | [N35](#n35-an-entry-a-lapse-creates-with-a-zero-ttl-decays-in-the-same-tick), [N37](#n37-the-expiry-rules-answer-when-no-guard-holds-is-unreachable-through-tick) | [N33](#n33-tick-is-the-doubles-only-clock-and-it-reports-what-it-did), [N34](#n34-one-tick-lapses-in-expires_at-order-then-decays-in-queue-order), [N36](#n36-only-a-publish-revives-a-parked-pocket-open-question-7-closed) | — |

† records a reading and leaves no question of its own.

[`README.md`](README.md) maps the specification's entities, rules and invariants to the
double's classes, tables and checker entries.

## Findings

Each finding is a question for the maintainer, with the notes that hold its evidence.
The maintainer has ruled on all fifteen: finding 1 on 2026-11-20 and the other fourteen
on 2026-11-24. Four of those rulings change no behaviour and are in the specification:
findings 15 and 8, and the parts of findings 6 and 7 that a tick does not decide.
Finding 12 went to a ticket, was ruled on 2026-12-05 and 2026-12-06, and is in the
specification too. So is finding 4, with the second join of finding 5: its ticket, T45,
landed the ruling, and decision 0027 records it. Findings 9, 10 and 13's time part, and
the clock parts of findings 2, 6 and 7, are answered too: T41 investigated the tick's
order, T42 designed the clock model (ruled on 2026-12-07 and 2026-12-08 in decision 0026),
and `tickets/T55-land-clock-model.md` landed them. The rest of finding 2 (what each
action answers and `Batch`'s `expires_at`) is in the specification and the double too:
ruled on 2026-12-07 and 2026-12-10 in decision 0025 and `tickets/T51-answers.md`. Finding
3 is answered in `tickets/T50-lease-id.md`, and finding 11 in
`tickets/T46-no-claim-without-records.md` (both under decision 0025). Finding 13's rank
part is answered too: T44 researched the width, the maintainer ruled on 2026-12-05 to
bound a rank to signed 64-bit integers (with `RankOutOfRange` in decision 0025), and
`tickets/T48-bound-rank-to-signed-64-bit.md` landed it. So are finding 14 and the
first-position part of finding 13: `tickets/T47-start-rule-and-config-bounds.md` landed
`StartDeployment`, `Deployment`, `ConfigRefused` and `next_position: 0` (ruled on
2026-12-10 and 2026-12-11). Finding 5 (the refusal names, their order, and what they
carry) is answered and landed too: ruled on 2026-12-07 and 2026-12-10 in decision 0025
and `tickets/T51-answers.md`, with the Quint model's refusal answer ruled on 2026-12-12,
and landed in `tickets/T52-refusals.md`. All fifteen findings are now answered and
landed. None of the findings answers one of the specification's open questions. A note
whose question is "none" is not a finding; it records a reading, and is listed at the
end of this section.

### The maintainer's rulings so far

The maintainer first accepted three sets of ports for now. Each keeps the specification
as it stands and treats the Rust's assertion as its inspection shape, not as behaviour.
None of the three settled a question about the specification. The fourth and fifth, and
what the fifth leaves, are drawn below; the fifth rests on
`.scratch/python-double/PD07-inspection-contract.md`. On 2026-11-24 the maintainer
walked the fourteen findings then open, smallest change first, and ruled on each or
sent it to a ticket; the rows dated 2026-11-24 below record them.

```mermaid
flowchart LR
    r1["2026-11-18<br/>S053 accepted (N24),<br/>S091 for now (N31)"]
    r2["2026-11-19<br/>S066's release half,<br/>S093, S075 (N38)<br/>join PD07's scope"]
    pd07[["PD07's investigation"]]
    r5["2026-11-20<br/>finding 1 answered:<br/>the ports stand"]
    left["left: the letter keeps<br/>every ended lease, so<br/>the Open points propose<br/>it say one may be<br/>forgotten, and that a<br/>lease's identity is<br/>never reused"]
    f3["finding 3"]
    f7["not answered then: orders that<br/>reach a caller (finding 7)"]
    r3["2026-11-19, PD06's review<br/>a publish answered nothing then<br/>(N32, replaced)"]
    f2["finding 2: what triggers answer"]
    r6["2026-11-24<br/>findings 2 to 15 ruled"]
    now["in the specification:<br/>findings 15 and 8, and 6 and 7<br/>but for a tick's part"]
    tix[["tickets T40 to T55"]]
    r1 --> pd07
    r2 --> pd07
    pd07 --> r5
    r5 --> left
    left -- "identity never reused" --> f3
    r5 --> f7
    r3 --> f2
    f2 --> r6
    f3 --> r6
    f7 --> r6
    r6 --> now
    r6 --> tix
    tix -- "T40, then T49" --> r7["2026-12-06, decision 0023<br/>finding 12 answered:<br/>an idle or parked pocket<br/>has no position"]
    tix -- "T45" --> r8["2026-12-08, decision 0027<br/>finding 4 answered:<br/>nothing joins, and a consumer id<br/>is accepted on first use"]
    tix -- "T41, T42, then T55" --> r9["2026-12-08, decision 0026<br/>findings 9, 10, 13 (time), and the<br/>clock parts of 2, 6, 7 answered:<br/>held clock, Tick, order, report"]
    tix -- "T43, then T50" --> r10["2026-12-09 and 2026-12-10, decision 0025<br/>finding 3 answered:<br/>a lease has a rising UUIDv7 id,<br/>exposed in Batch and lease view"]
    tix -- "T43, then T51" --> r11["2026-12-07 and 2026-12-10, decision 0025<br/>finding 2 answered:<br/>PublishOutcome, Batch/mark/renew expires_at,<br/>Release answers fate and lease id"]
    tix -- "T43, then T46" --> r12["2026-12-10, decision 0025<br/>finding 11 answered:<br/>limit below 1 with no lease<br/>answers NothingClaimed"]
    tix -- "T44, then T48" --> r13["2026-12-05 and 2026-12-10, decision 0025<br/>finding 13 (rank) answered:<br/>rank bounded to signed 64-bit,<br/>refused as RankOutOfRange"]
    tix -- "T47" --> r14["2026-12-10 and 2026-12-11<br/>findings 14 and 13 (position) answered:<br/>StartDeployment, ConfigRefused, position 0"]
    tix -- "T43, then T52" --> r15["2026-12-07, 2026-12-10 and 2026-12-12, decision 0025<br/>finding 5 answered:<br/>PublishRefusals and LeaseActionRefusals,<br/>lease lookup by id, MarkConflict carries no mark"]
```

| Date | Ruling | Rows | Note |
| --- | --- | --- | --- |
| 2026-11-18 | The Rust's empty lease registry after a release is its inspection shape. The double keeps the ended lease and ports the specification's facts. | S053 | [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing) |
| 2026-11-18 | The port that compares S091's kept positions by key is accepted for now, with further investigation asked for. | S091 | [N31](#n31-s091s-record-order-is-the-rusts-inspection-shape-not-behaviour) |
| 2026-11-19 | The three ports stand as the Rust's inspection shape, and PD07's scope gains them. | S066's release half, S093, S075's stored pocket order | [N38](#n38-pd05s-ports-of-the-rusts-inspection-shapes) |
| 2026-11-19 | **Replaced (2026-12-07, decision 0025):** a publish answered nothing, as the specification then stated. The ported rows kept asserting that answer until `tickets/T51-answers.md` landed `PublishOutcome`. | Every ported publish row the Rust checks for an outcome | [N32](#n32-a-deferral-answers-superseded-as-the-rust-does-before-t51-answered-nothing) |
| 2026-11-20 | The three inspection shapes are the implementation's, not the specification's. An implementation may keep an ended lease or forget it. A pocket's records are a set, read by key. The pocket order is only derived from positions. The ports stand. | S053, S066's release half, S075, S091, S093 | [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing), [N31](#n31-s091s-record-order-is-the-rusts-inspection-shape-not-behaviour), [N38](#n38-pd05s-ports-of-the-rusts-inspection-shapes) |
| 2026-11-24 | Finding 15, applied. `ArrivalPositionUnoccupied` gains `a != b`, so a record paired with itself is `DeferredArrivedAfterHeld`'s alone. | none | N07 |
| 2026-11-24 | Finding 8, applied. A comment on `SupersededRecord` says `shed_at` does not order a key's versions and `rank` does. | S045, S082, S091 | N30 |
| 2026-11-24 | Finding 6, applied in part. The `requires` that restate a selection or `UnleasedHasNoActiveLease` stay, each labelled as a restatement that cannot fail in a valid state. The expiry rules' guards waited on T42 and are applied below. | none | N14, N26, N37 |
| 2026-11-24 | Finding 7, applied in part. The lease view lists held records smallest position first, and one lease end creates its entries smallest held position first: the `HeldRecordsOldestFirst` guarantee. S090 and S091 lose `impl-choice` for those orders. One tick's order waited on T41 and T42 and is applied below. | S090, S091 | N23, N25, N29, N34 |
| 2026-11-24 | Finding 12, not ruled as asked. The maintainer asks instead whether the pocket order belongs on the Pocket or on the Queue; T40 explores it. If position stays on the Pocket, the leaning is to clear it on idling. | S055 | N27 |
| 2026-11-24 | Findings 9 and 10, and finding 13's time question. The specification is to model the clock: `now` never decreases, a refusal does not advance it, and a tick drains everything due at its `now`. T42 designs the model, applied below. | S007, S085 | N01, N28, N33, N35 |
| 2026-11-24 | Findings 2 and 5 (ruled; findings 2, 3 and 5 applied below). Pull, renew, ack and nack answer the lease's `expires_at`, and the specification names its refusals and fixes their order; T43 worked out the caller contract in decision 0025, and T51 and T52 landed those two parts below. | S053, S070 and the rows that read an answer | N11, N13, N20, N21, N24, N32 |
| 2026-11-24 | Finding 4, and finding 5's second join, applied. Joining is dropped for publishers and consumers; a caller-supplied consumer id stays, accepted on first use. T45 landed it, with what the ruling left open answered on 2026-12-07 and 2026-12-08, and decision 0027 records it. | S009 and S010, which went; S042, S049; S094 to S097, which are new | N10, N12, N18, N22 |
| 2026-11-24 | Finding 11 (ruled; applied below). No claim without records: a pull with a limit below 1 by a consumer with no lease claims no pocket. T46 landed it below. | S031, S032 | N19 |
| 2026-11-24 | Finding 14, and finding 13's first position. Starting a deployment becomes a rule whose `requires` are the config bounds. T47 lands it, and settles the first position after T40, applied below. | S003, S004, S005, S011, S012, S014, S015, S016, S022 | N04, N09, N16 |
| 2026-11-24 | Finding 13's rank. A rank is to be bounded, after T44 researches the width against primary sources. Applied below. | S019 | N03, N17 |
| 2026-12-06 | Finding 12, applied, by decision 0023 (ruled 2026-12-05 and 2026-12-06). `Pocket.position` is `Integer when status = queued \| leased`: an idle or parked pocket has none. The claim order and `Queue.next_position` do not change. | S055, S061, S062, S092 | N27 |
| 2026-12-07 | Finding 2, answered and applied, by decision 0025 (`tickets/T51-answers.md`, step 3 rulings 2026-12-07 and 2026-12-10). `PublishOutcome` (`created`, `new_key`, `superseded`, `stale`) answers every `Publish` rule (`DeferBehindHeldVersion` included); `Batch` adds `expires_at: at + config.lease_ttl`; `Marked` (`Ack*`/`Nack*`) and `Renewed` answer `expires_at` (same on first mark and repeat); `Released` answers `PocketFate` (`queued` or `idle`) with the lease, returning `(PocketFate, lease_id)` in the Rust and double. Revive corners added under S108 and S109. | S011–S023, S027, S036, S040, S043–S047, S050, S053–S055, S066–S067, S077, S082, S084, S086, S095, S101, S108, S109 | [N13](#n13-batch-expiry-and-renew-answers-before-t51-a-batch-carried-no-expiry), [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing), [N32](#n32-a-deferral-answers-superseded-as-the-rust-does-before-t51-answered-nothing) |
| 2026-12-08 | Findings 9, 10, 13 (time), and the clock parts of findings 2, 6 and 7, applied, by decision 0026 (ruled 2026-12-07 and 2026-12-08) in `tickets/T55-land-clock-model.md`. `Queue.latest` holds readings behind it (`at = max(now, queue.latest)`); refusals leave `latest` alone ("State only (Recommended)", 2026-12-08); `TickMovesTimeOn` advances `latest` even with nothing due; `LeaseLapses` emits `LeaseLapsed(lease, at)`; `Timekeeping` names `TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder` (grant order ties; decay order) and `TickReportsLeasesAndCounts` (lapsed leases and two counts). | S007, S058, S059, S065, S085; S098 to S103, which are new | N01, N28, N33, N34, N35, N37 |
| 2026-12-09 | Finding 3, applied, by decision 0025 (ruled 2026-12-07; T50 stops answered 2026-12-09 and 2026-12-10). `Lease.id: Integer` and `Queue.last_lease_id: Integer` are in the specification, with `new_lease_id(at, queue.last_lease_id)` (where `at = max(now, queue.latest)`), `UniqueLeaseId`, `LeaseIdsBelowLast`, `LeaseIdsNeverReused`, `lease.id` exposed on the `Consuming` surface, and ended leases explicitly allowed to be forgotten. T50 landed it in the specification, the Quint model, the Rust crates and the double. | S027, S028, S076, S090; S104 to S107, which are new | N05, N15, N23, N24 |
| 2026-12-10 | Finding 11, applied, by decision 0025 (ruled 2026-12-07; T46 stops answered 2026-12-10). `PullClaimsFrontPocket` and `PullFindsNoPocket` gain `requires: limit >= 1`, and a fourth Pull rule, `PullClaimsNothing`, answers `NothingClaimed(consumer)` (HTTP 200 `{"outcome": "nothing_claimed"}`) without claiming a pocket, reading a clock or drawing a lease id. Inside a held lease, `PullWithinLease` still extends the lease with an empty batch. The four Pull guards stay disjoint and cover every state, so `PullRefused` is still met only on a hand-built state. T46 landed it in the specification, the Quint model, the Rust crates, loadgen and the double. | S031, S032; S110 and S111, which are new | N14, N15, N19 |
| 2026-12-10 | Finding 13's rank, applied, by T44's 2026-12-05 ruling and decision 0025 (T48 stop answered 2026-12-10). `valid_rank(rank)` bounds every rank to signed 64-bit integers (`-2^63` to `2^63 - 1`, `-9223372036854775808` to `9223372036854775807`), required first on all five `Publish` rules, held by `RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange` and `DeadLetterRankInRange`, and refused first as `RankOutOfRange` (`PublishRefusals`). Positions stay unbounded. T48 landed it in the specification, the Quint model, the Rust crates and the double. | S019; S112, which is new | N03 (rank half), N17 |
| 2026-12-11 | Finding 14 and finding 13's first-position part, applied (ruled 2026-12-10 and 2026-12-11 in `tickets/T47-start-rule-and-config-bounds.md`). `StartDeployment` on `surface Deployment` (no `facing`) checks `Queues.count = 0` and the five config bounds in declared order, creates `Queue(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)` with no clock read and answers nothing, and `StartRefusals` refuses a broken config with `ConfigRefused` naming every broken bound in module order without creating a queue. The five config invariants stay, scoped `Queues.count > 0 implies`. Negative TTLs (`S005`) are excluded by type in the Rust library and refused with `ConfigRefused` in the service CLI and the double. `S005`, `S011`, `S012`, `S014`, `S015`, `S016` and `S022` lose `impl-choice`. | S003, S004, S005, S011, S012, S014, S015, S016, S022; S113 and S114, which are new | N04, N09, N16 |
| 2026-12-12 | Finding 5, answered and applied, by decision 0025 (ruled 2026-12-07; T51 step 3 Q3/Q8/Q9 ruled 2026-12-10; T52 Stop 1 ruled 2026-12-12 in `tickets/T52-refusals.md`). The seven lease rules take `lease_id: Integer`, bind `let lease = Lease{id: lease_id}` and require `exists lease` first; `Consuming` provides the four actions with `lease_id` outside any loop; `PublishRefusals` orders `RankOutOfRange` then `EqualRank`; `LeaseActionRefusals` orders `LeaseNotActive` (covering ended and never-issued ids alike), `LeaseNotYours`, `RecordNotHeld` and `MarkConflict`; each refusal tells the caller its name and the arguments that identify what it refused, and nothing else. The Quint model carries `RankOutOfRange`, `EqualRank`, `LeaseNotActive` and `LeaseNotYours` in `Answer` (`QM10` and `QM12` compare names). The double splits `LeaseFenced` into `LeaseNotActive` and `LeaseNotYours`, renames `EqualRankRefused` to `EqualRank`, and drops the standing mark from `MarkConflict`. `S115` pins an id never issued across all four lease actions. | S017, S025, S042, S049, S052, S057, S068, S069, S070, S082, S083, S085, S095, S097, S100; S115, which is new | [N11](#n11-the-equal-rank-publish-is-the-publish-tables-refusal-equalrank), [N20](#n20-renews-refusals-are-leasenotactive-and-leasenotyours-and-an-unknown-lease-id-meets-leasenotactive), [N21](#n21-the-refusals-of-a-mark-follow-leaseactionrefusals-leasenotactive-leasenotyours-recordnotheld-markconflict), [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing), [N26](#n26-the-release-tables-refusal-past-fencing-is-unreachable) |
| 2026-12-15 | Record names, `InvalidRecordName`, and `pocket_key` on `Ack` and `Nack`, applied, by decision 0030 (T53 ruled 2026-12-10; T60 Stop 1 ruled 2026-12-15 in `tickets/T60-record-names-and-put-route.md`, amending decisions 0025 and 0027). `valid_record_name(pocket_key, record_key)` and `valid_pocket_key(pocket_key)` (defined as `valid_record_name(pocket_key, "x")`) bound keys to non-empty `/` segments (one segment for `record_key`, one or more for `pocket_key`), at most 1,024 UTF-8 bytes combined, no NUL/CR/LF, no `.` or `..` segment, no normalisation, and false when a key has no UTF-8 encoding. All five `Publish` rules require `valid_record_name` second (after `valid_rank`); four invariants (`PocketKeyValid`, `RecordNameValid`, `SupersededRecordNameValid`, `DeadLetterRecordNameValid`) raise the invariant count from 44 to 48; `PublishRefusals` orders `RankOutOfRange`, then `InvalidRecordName(pocket_key, record_key)`, then `EqualRank`. `Ack` and `Nack` gain `pocket_key`, requiring `pocket.key = pocket_key` after the lease checks; a wrong or malformed `pocket_key` answers `RecordNotHeld` after `LeaseNotActive` and `LeaseNotYours`, and `RecordNotHeld` and `MarkConflict` carry both `pocket_key` and `record_key` (quoted separately, never joined with `/`). `S020` round-trips valid multi-segment Unicode keys without normalisation; `S116` and `S117` pin `InvalidRecordName` and `pocket_key` on settle. | S020; S116 and S117, which are new | [N09](#n09-a-config-that-breaks-a-bound-is-refused-at-start-with-configrefused), [N11](#n11-the-equal-rank-publish-is-the-publish-tables-refusal-equalrank), [N21](#n21-the-refusals-of-a-mark-follow-leaseactionrefusals-leasenotactive-leasenotyours-recordnotheld-markconflict) |
| 2026-12-15 | No finding; item B1 of T47's late review, ruled and applied in `tickets/T78-config-whole-numbers.md`. All five config fields must be whole numbers in the double: an `int`, not a `bool`, with no conversion, so `1.5`, `2.0`, `True`, `inf`, `nan`, `None`, `"5"` and a `timedelta` each break their field's bound. `ConfigRefused` still names the broken bounds in `invariants`, and its message also names each such field and its value; the field and value are arguments that identify what it refused, under the 2026-12-12 row's rule. The invariant checker applies the same rule, and `ExpiriesWithinLimit` compares nothing with a limit that is not a whole number. The specification does not change: it types the limits `Integer` and the TTLs `Duration` already. | none | [N01](#n01-timestamps-and-durations-are-whole-milliseconds), [N09](#n09-a-config-that-breaks-a-bound-is-refused-at-start-with-configrefused) |

### Questions for the maintainer

The first two weigh most: they decide what an implementation must show a caller. Each
question stands as it was asked, with what the maintainer ruled under it. "Answered"
marks a ruling that is in the specification; "Ruled" marks one that a ticket lands.

The matrix shows which notes each finding rests on.

![A matrix of the 15 findings against the 38 notes, grouped by heading. Finding 1 (answered): N24, N31, N38. Finding 2 (answered): N13, N24, N32, N33. Finding 3 (answered): N05, N15, N23. Finding 4 (answered): N10, N18, N22. Finding 5 (answered): N11, N12, N20, N21. Finding 6 (answered): N14, N26, N37. Finding 7 (answered): N23, N25, N29, N34. Finding 8 (answered): N30. Finding 9 (answered): N33, N35. Finding 10 (answered): N28. Finding 11 (answered): N19. Finding 12 (answered): N27. Finding 13 (answered): N01, N03, N04, N16, N17. Finding 14 (answered): N09. Finding 15 (answered): N07. No finding cites N02, N06, N08 or N36. Every note a finding cites carries a ruling.](diagrams/findings-notes.svg)

1. **Is the inspection shape part of the contract?** Five Rust tests assert facts about
   the Rust's snapshot that the specification does not state. S053's and S066's empty
   lease registry and S091's and S093's record order fail when ported literally against a
   double that follows the specification. S075's stored pocket order has nothing in the
   double to assert, since the double derives that order from positions. PD07 asked the
   three questions this leaves. Is an ended lease part of the observable state, and what does
   fencing by lease id need kept? Is the order in which a pocket's records are listed part
   of the contract, and if so which order? Is the order of the queued pockets stored, or
   only derived from their positions? (N24, N31, N38; S053, S066, S075, S091, S093.)
   - **Answered (2026-11-20):** no, for all three. An ended lease is an implementation
     detail, a pocket's records are a set read by key, and the pocket order is only
     derived. `.scratch/python-double/PD07-inspection-contract.md` holds the evidence.
   - **What it leaves:** answered under finding 3 below by decision 0025 and
     `tickets/T50-lease-id.md`: `entity Lease` now states that an ended lease may be
     forgotten, and `LeaseIdsNeverReused`, `UniqueLeaseId` and `LeaseIdsBelowLast` state
     that a lease's id is never reused.
   - **What it does not answer:** the orders that reach a caller or behaviour, which are
     finding 7's, ruled on 2026-11-24.
2. **Should the surfaces name what each trigger answers?** *(As asked before `T51`
   answered it:)* the specification's rules then answered a pull with `Batch` or
   `NoPocketAvailable` and every other trigger with nothing. `Batch` then carried no
   `expires_at`, which a consumer needed in order to renew in time (N13); a publish then
   answered nothing, where decision 0020 gave a deferral the answer `superseded` (N32);
   and a release and a mark then answered nothing (N24). What a tick reports was the
   implementation's choice (N33).
   - **Answered (2026-12-07 and 2026-12-10), by decision 0025 (`tickets/T51-answers.md`):**
     yes. Every action answers what the specification now emits: the five Publish rules
     emit `Published(pocket_key, record_key, outcome: PublishOutcome)` (`created`,
     `new_key`, `superseded` including deferral, `stale`); `Batch` adds
     `expires_at: at + config.lease_ttl`; `AckMarksRecord`, `AckRepeats`,
     `NackMarksRecord` and `NackRepeats` emit `Marked(consumer, lease, record_key, expires_at)`
     without telling a first mark from a repeat; `Renew` emits
     `Renewed(consumer, lease, expires_at)`; and `ReleaseRequeuesPocket` and
     `ReleaseIdlesEmptyPocket` emit `Released(consumer, lease, pocket: PocketFate)`
     (`queued` or `idle`), returned by the Rust and double as `(PocketFate, lease_id)`.
     Refused actions and internal revivals/frees still answer nothing. Decision 0026
     (`tickets/T55-land-clock-model.md`) had already answered the tick's report
     (`TickReportsLeasesAndCounts`).
3. **Should a lease have an identity in the specification, and should the `Consuming`
   surface expose it?** Every action names its lease, and fencing has to tell an ended
   lease from its successor over the same pocket and consumer. The double adds `Lease.id`,
   and the surface's lease view exposes no id (N05, N15, N23).
   - **Ruled (2026-11-24):** yes. A lease has an id in the specification: unique for the
     deployment's life, never reused, and exposed in the `Batch` and the lease view. The
     id is a UUIDv7. An implementation may forget an ended lease, since an id that matches
     no active lease is refused either way; this is what finding 1 left.
   - **Answered (2026-12-07, 2026-12-09 and 2026-12-10), by decision 0025:** applied in
     `tickets/T50-lease-id.md`. `Lease.id: Integer` and `Queue.last_lease_id: Integer`
     are declared in the specification, `PullClaimsFrontPocket` calls
     `new_lease_id(at, queue.last_lease_id)` (where `at = max(now, queue.latest)` is the
     claim's held time, ruled 2026-12-10), requires `lease_id > queue.last_lease_id`
     and records `queue.last_lease_id = lease_id`, `Consuming` exposes `lease.id` and
     guarantees `LeaseIdsNeverReused`, `UniqueLeaseId` and `LeaseIdsBelowLast` hold, and
     the comment on `entity Lease` states that an ended lease may be forgotten. On
     2026-12-09 the maintainer also ruled the two boundary cases (fail as `Exhausted` /
     `TimestampOutOfRange`, `Defect` in the double), that `Queue` checks `ver = 7` and
     `var = 0b10` (and not the timestamp), and layout L4 (`r = 64, z = 9`, zero-seeded in
     the fakes). T50 applied this to the specification, the Quint model, the Rust crates
     and the double, and S104 to S107 assert it.
4. **Should a publish, a pull, a renew, an ack, a nack and a release require a joined
   publisher or consumer?** Each trigger took a `Publisher` or a `Consumer` entity, which
   only a join created, and nothing said what an id that never joined did. No Publish
   rule read the publisher at all. The consumer rules compared it with a lease's
   consumer, which said nothing of a consumer that never joined. The double refused such
   an id before any rule ran, and every such test was `impl-choice` (N10, N18, N22).
   - **Ruled (2026-11-24):** joining is dropped, for publishers and for consumers. The
     maintainer's reason: it was never wanted, nothing plans to use it, the first use is
     one consumer with many workers and one or a few publishers, and it can be added later
     with intent. A caller-supplied consumer id stays on pull, renew, ack, nack and
     release, accepted on first use. Two workers that send the same id then share one
     lease, and nothing catches that mistake.
   - **Answered (2026-12-07 and 2026-12-08), by decision 0027:** what the ruling left
     open. A consumer is a plain id: `Lease.consumer` and `DeadLetter.nacked_by` are
     strings, and `external entity Consumer` is only the party the `Consuming` surface
     faces. `Publish` takes no publisher, and the `Publishing` surface faces no one. A
     pull by an id never sent before is accepted. The lease read answers no lease for an
     id that holds none. An ack, nack, renew or release by such an id gets no new check:
     the lease refusals answer it (`LeaseNotActive` and `LeaseNotYours`, formerly the
     double's single `LeaseFenced` until `tickets/T52-refusals.md`).
     `OneActiveLeasePerConsumer` is written pairwise over the leases, and the
     `ConsumerIdAcceptedOnFirstUse` guarantee states all of it, the shared lease
     included. `tickets/T45-drop-joining.md` applied it to the specification, the Rust
     and the double, and S094 to S097 assert it. It applied to the Quint model what the
     model has a step for: a pull is accepted from an id on first use, one id holds at
     most one active lease, and a release is judged by the lease it names. The model
     has no step that reads a lease and none for an ack, a nack or a renew, so it says
     nothing of those. The double's two join refusals, its `UnknownPublisher` and its
     `UnknownConsumer` are gone.
5. **Should the specification name its refusals, and the order in which an action's
   `requires` are checked?** *(As asked before `T52` answered it:)* the specification
   named none of its rejections, so the double's `EqualRankRefused`, `LeaseFenced`,
   `RecordNotHeld`, `MarkConflict` and the rest were its own; decision 0020 named
   `MarkConflict` for the Rust. S070's ack by another consumer of a key its lease did not
   hold was fenced, not "not held", only because the double checked the lease first
   (N11, N20, N21). And should a second join with a taken id be refused, as the double
   and the Rust did, or succeed and change nothing, which the words also allowed (N12)?
   - **Ruled (2026-11-24):** yes. The specification names its refusals and fixes the order
     in which they are checked. The second join (N12) is moot once joining is dropped
     (finding 4).
   - **Applied, for N12:** `tickets/T45-drop-joining.md` dropped joining, by decision
     0027, so there is no second join to rule on.
   - **Answered (2026-12-07, 2026-12-10 and 2026-12-12), by decision 0025 (`tickets/T52-refusals.md`):**
     the names, their order, and what they carry are ruled and landed. In
     `docs/specs/pachinko.allium`, the seven lease rules take `lease_id: Integer` and look
     the lease up (`let lease = Lease{id: lease_id}`, `requires: exists lease` first),
     `Consuming` provides the four actions with `lease_id` outside any loop,
     `@guarantee PublishRefusals` on `Publishing` orders `RankOutOfRange` then `EqualRank`,
     and `@guarantee LeaseActionRefusals` on `Consuming` orders `LeaseNotActive` (covering
     an ended lease and an id never issued alike), `LeaseNotYours`, `RecordNotHeld` and
     `MarkConflict`. Each refusal tells the caller its name and the arguments that identify
     what it refused, and nothing else (T51 step 3 Q3 and Q9, 2026-12-10). The Quint model
     carries the four refusals in its reach (`RankOutOfRange`, `EqualRank`,
     `LeaseNotActive`, `LeaseNotYours`) in `Answer` (Stop 1, 2026-12-12; `QM10` and `QM12`
     compare names). The double splits `LeaseFenced` into `LeaseNotActive` and
     `LeaseNotYours`, renames `EqualRankRefused` to `EqualRank`, and removes the standing
     mark from `MarkConflict`'s fields and message. Row `S115` pins an id never issued
     across all four lease actions in the library, over HTTP and in the double.
6. **Is a `requires` that restates an invariant a guard in its own right, or a
   restatement?** Pull's and Release's `requires: pocket.status = ...` cannot fail in a
   state that holds `UnleasedHasNoActiveLease`, so the Pull and Release refusals left
   past fencing are reached only by a hand-built dispatch. If they are restatements, the
   specification could say so or drop them (N14, N26). The expiry rules'
   `lease.status = active` and `lease.expires_at <= now` restate `LeaseLapses`, not an
   invariant, and the Lease expiry comment gives them a job: a lapse processed after a
   release, or after an action that moved `expires_at` on, stops at them. They cannot
   fail in the double only because `tick()` offers only due active leases and applies
   each lapse in the outcome that found it due, so the `LeaseLapsed` table's answer when
   no guard holds is reached only by a hand-built dispatch too. N37 asks whether, in that
   chain, they are guards in their own right or restatements of `LeaseLapses`.
   - **Answered (2026-11-24), for N14 and N26:** they are restatements, and they stay.
     `PullClaimsFrontPocket`'s `pocket.status = queued` restates its selection, and
     `pocket.status = leased` in `PullWithinLease` and the two Release rules restates
     `UnleasedHasNoActiveLease`. Each now carries a comment that says what it restates and
     that it cannot fail in a valid state. Only comments changed; the double's
     `PullRefused` and `ReleaseRefused` and their hand-built tests stay.
   - **Answered (2026-12-07 and 2026-12-08), for N37, by decision 0026 (`tickets/T55-land-clock-model.md`):**
     `LeaseLapses` emits `LeaseLapsed(lease, at)` at one time `at = max(now, queue.latest)`
     and each expiry rule answers it in the same outcome at that time `at`, so
     `lease.status = active` and `lease.expires_at <= at` restate `LeaseLapses` and carry
     comments saying so.
7. **Should the specification order the entries one lease end, or one tick, creates, or
   say that their order is not observable?** The double sends one lease end's `Freed`
   smallest held position first, and S091 pins that order as `impl-choice`; decision 0020
   says the specification leaves the order of one lease end's entries open (N25, N29).
   One tick lapses in `expires_at` order, which a test with no scenario tag pins (N34).
   The lease view's order of held records, smallest position first in S090, is the same
   kind of question (N23).
   - **Answered (2026-11-24), for N23, N25 and N29:** by position. The held records a
     lease view lists are smallest position first, and one lease end sends `Freed`
     smallest held position first, so the entries it creates are created in that order.
     The specification states both as the `Consuming` guarantee `HeldRecordsOldestFirst`
     and in the Lease end comment. Both implementations already did this, so S090 and S091
     lose `impl-choice` for these orders and nothing else moves. The positions S091's kept
     records hold are still read by key, under finding 1.
   - **Answered (2026-12-07 and 2026-12-08), for N34, by decision 0026 (`tickets/T55-land-clock-model.md`):**
     investigated in `tickets/T41-tick-order-investigation.md`, ruled on 2026-12-08, and
     stated by `TickAppliesInOrder`: a tick lapses due leases earliest `expires_at` first
     with ties in grant order (creating their shed entries and dead letters lapse by lapse),
     then decays `SupersededRecord`s then `DeadLetter`s, each earliest `expires_at` first
     with ties in creation order. [Tick order](../docs/explanation/tick-order.md) gives the
     worked examples.
8. **Should a reader of the superseded queue be told that `shed_at` does not order a
   key's versions?** A deferred version shed by a publish takes the publish's `now`, and a
   held version shed at the lease's end takes `ended_at`, so a key's lowest rank can be
   shed last (N30).
   - **Answered (2026-11-24):** yes. A comment on `entity SupersededRecord` says that
     `shed_at` is the time the version was shed and does not order a key's versions, and
     that `rank` does. The operator listing of T39 must not present `shed_at` order as
     version order.
9. **How are the temporal triggers processed?** The specification names no process that
   notices a due trigger (N33). Is "nothing is due once a tick returns" intended, so that
   an entry a lapse creates with a zero TTL decays in the same tick (N35)? PD05's
   hand-back also asks whether a tick should be atomic as a whole; the double commits each
   lapse and each decay as it goes.
   - **Answered (2026-12-07 and 2026-12-08), by decision 0026 (`tickets/T55-land-clock-model.md`):**
     a tick drains (`TickDrains`): `Tick()` holds one `at = max(now, queue.latest)`, fires
     `TickMovesTimeOn` (so a tick with nothing due still moves `queue.latest` to `at`),
     applies every due lapse as its own checked outcome, and then applies every due decay
     read from the state the lapses left as its own checked outcome (so zero-TTL entries
     created by a lapse decay in the same tick, as before). `Timekeeping` states
     `TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder` and `TickReportsLeasesAndCounts`.
10. **Does a rejected action have a `now`?** When raised, S085 described a changed mark
    as reading no clock (revised to "leaves the latest time alone" under decision 0026).
    The double reads the clock at most once per outcome and only when a rule reads `now`,
    so a refusal reads none. Is that behaviour the specification should state, or a
    property of the Rust's clock (N28)?
    - **Answered (2026-12-07 and 2026-12-08), by decision 0026 (`tickets/T55-land-clock-model.md`):**
      `Queue.latest` models the latest time; rules that read the clock hold readings behind it
      at `at = max(now, queue.latest)` and write `queue.latest = at` back ("Form (a), held").
      Ruled "State only (Recommended)" on 2026-12-08: a refused action (and a rule that reads
      no clock) leaves `queue.latest` alone (`TimeNeverDecreases`), while an implementation is
      free to read its clock and discard the reading. Five `...NotAfterLatest` invariants pin
      every stamp below `queue.latest`. The service's clock stays `SystemTime::now()` anchored
      once at start plus `Instant::elapsed()`.
11. **Is a claim that hands nothing intended?** A pull with a limit that is not positive
    claims the front pocket and hands an empty batch, so a consumer probing with
    `limit = 0` takes the pocket from every other consumer until its lease ends (N19).
    - **Ruled (2026-11-24):** no. A pull with a limit below 1 by a consumer with no lease
      claims no pocket and hands nothing. Inside a held lease it still extends the lease
      with an empty batch, as today. What the pull answers in the first case is settled
      with findings 2 and 5.
    - **Answered (2026-12-07 and 2026-12-10), by decision 0025 (`tickets/T46-no-claim-without-records.md`):**
      `PullClaimsFrontPocket` and `PullFindsNoPocket` gain `requires: limit >= 1`, and a
      fourth Pull rule, `PullClaimsNothing`, answers `NothingClaimed(consumer)` (HTTP 200
      `{"outcome": "nothing_claimed"}`) whether or not a pocket is queued, reading no
      clock and drawing no lease id. Inside a held lease, `PullWithinLease` still extends
      the lease with an empty batch. Landed in the specification, the Quint model, the
      Rust crates, loadgen and the double; S031 and S032 moved and S110 and S111 were
      added.
12. **Does an idle pocket's position mean anything?** An idle pocket kept the position
    it had, which no rule read and a revival replaced (N27).
    - **Not ruled as asked (2026-11-24):** the maintainer asks a wider question: should
      `position` be a property of the Pocket at all, or a concern of the Queue the pockets
      sit in? If it stays on the Pocket, the leaning is to clear it on idling, so that it
      is null while the pocket is idle. `tickets/T40-pocket-order-model.md` explored the
      two models, for pockets only.
    - **Answered (2026-12-05 and 2026-12-06), by decision 0023:** `position` stays on the
      Pocket, as `Integer when status = queued | leased`. An idle or a parked pocket has
      none, a leased one keeps its own so that a lapse can restore its place, and the
      claim order and `Queue.next_position` are as they were.
      `tickets/T49-pocket-position-when-active.md` applied it to the specification, the
      Quint model, the Rust and the double, and S055 asserts it.
13. **Should the specification fix its numeric domains?** Is the queue's first position
    meant to be unspecified, given that six rows assert absolute positions that hold only
    because the double starts at 0 (N04, N16)? Should a rank be bounded, so that S019's
    64-bit extremes are every implementation's boundary (N03, N17)? Does any rule depend
    on a time resolution finer than a millisecond, or on two events never sharing a
    timestamp (N01)?
    - **Answered (2026-12-11), the first position (`tickets/T47-start-rule-and-config-bounds.md`):**
      `StartDeployment` gives `Queue.next_position` the fresh-start value `0` (restoring
      the counter and `last_lease_id`, and making leases and other state durable across
      restarts, belongs to the future write-ahead log ticket). S011, S012, S014, S015,
      S016 and S022 are now the specification's and lose `impl-choice` (N04, N16).
    - **Answered (2026-12-05 and 2026-12-10), a rank, by T44's ruling and decision 0025 (`tickets/T48-bound-rank-to-signed-64-bit.md`):**
      researched in `tickets/T44-rank-width-research.md` and ruled on 2026-12-05.
      `valid_rank(rank)` bounds every rank to signed 64-bit integers (`-2^63` to `2^63 - 1`,
      `-9223372036854775808` to `9223372036854775807`), required first on all five `Publish`
      rules and held by `RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange` and
      `DeadLetterRankInRange`; an out-of-range publish is refused first as `RankOutOfRange`
      (`PublishRefusals`) and changes nothing (S019, S112). Positions stay unbounded.
    - **Answered (2026-12-07 and 2026-12-08), time, by decision 0026 (`tickets/T55-land-clock-model.md`):**
      `queue.latest` never decreases and timestamps may repeat (`<=` on every guard and
      invariant, including equal `expires_at` tie-break in `TickAppliesInOrder`); no rule
      depends on a sub-millisecond resolution, and milliseconds stays each implementation's
      choice (N01).
14. **Is "refused at configuration" the intended reading of "the model is defined
    for"?** The double refuses a config that breaks a config invariant when it is made,
    and S005's compile-time refusal becomes a run-time one (N09).
    - **Ruled (2026-11-24):** the refusal becomes a rule. Starting a deployment is a
      trigger whose `requires` are the five config bounds, and it creates the Queue.
    - **Answered (2026-12-10 and 2026-12-11), by `tickets/T47-start-rule-and-config-bounds.md`:**
      `StartDeployment` on `surface Deployment` (no `facing`) requires `Queues.count = 0`
      and the five config bounds in declared order, creates
      `Queue(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)` with no
      clock read and answers nothing, and `StartRefusals` refuses a broken config with
      `ConfigRefused` naming every broken bound in module order without creating a queue.
      The five config invariants stay, scoped `Queues.count > 0 implies`. Negative TTLs
      (S005) are excluded by type in the Rust library and refused with `ConfigRefused` in
      the service CLI and the double; S005 loses `impl-choice` (N09).
15. **Is `ArrivalPositionUnoccupied` meant to range over a record paired with itself?**
    It has no `a != b`, so it overlaps `DeferredArrivedAfterHeld`. That is harmless, but
    the two then name the same state (N07).
    - **Answered (2026-11-24):** no. `ArrivalPositionUnoccupied` gains `a != b`, so a
      record paired with itself is `DeferredArrivedAfterHeld`'s alone. The double's
      checker and the Rust's test fixture changed with it; no reachable state is judged
      differently.

What each trigger answers, the subject of finding 2, as the notes record it. Decisions
0025 (`tickets/T51-answers.md`) and 0026 (`tickets/T55-land-clock-model.md`) answered
every row across all three columns, and T47 added start:

| Trigger | The specification | The double | The Rust | Note |
| --- | --- | --- | --- | --- |
| start | nothing; creates the Queue or refuses with `ConfigRefused` (`StartRefusals`) | nothing; `Queue(...)` runs `StartDeployment` | `Queue::new` returns `Result<Queue, ConfigError>` | [N09](#n09-a-config-that-breaks-a-bound-is-refused-at-start-with-configrefused) |
| publish | `Published(pocket_key, record_key, outcome: PublishOutcome)` (`created`, `new_key`, `superseded` including deferral, `stale`) | `PublishOutcome` (`StrEnum`) | `PublishOutcome` | [N32](#n32-a-deferral-answers-superseded-as-the-rust-does-before-t51-answered-nothing) |
| pull | `Batch(consumer, lease, pocket, expires_at, records)`, `NoPocketAvailable` or `NothingClaimed` | `Batch` (consumer, lease id, pocket key, `expires_at`, records), `NoPocketAvailable` or `NothingClaimed` | `PullOutcome::Batch` (lease, pocket key, `expires_at`, records), `NoPocketAvailable` or `NothingClaimed` | [N13](#n13-batch-expiry-and-renew-answers-before-t51-a-batch-carried-no-expiry) |
| renew | `Renewed(consumer, lease, expires_at)` | `expires_at` (`Timestamp`, `at + lease_ttl`) | `Timestamp` | [N13](#n13-batch-expiry-and-renew-answers-before-t51-a-batch-carried-no-expiry) |
| ack, nack | `Marked(consumer, lease, record_key, expires_at)` (first and repeat alike) | `expires_at` (`Timestamp`, `at + lease_ttl`) | `Timestamp` | [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing) |
| release | `Released(consumer, lease, pocket: PocketFate)` (`queued` or `idle`) | `(PocketFate, lease_id)` | `(PocketFate, LeaseId)` | [N24](#n24-an-ended-lease-stays-in-state-and-release-and-marks-answer-now-before-t51-answered-nothing) |
| the clock | `Tick(queue)`: `lapsed` leases in lapse order and two decay counts (`TickReportsLeasesAndCounts`) | `TickReport`: the lapsed leases and two counts | the lapsed leases and two counts | [N33](#n33-tick-is-the-doubles-only-clock-and-it-reports-what-it-did) |

### Open questions left untouched

The specification has two open questions left, numbered as
`docs/how-to/work-with-the-specs.md` numbers them. No note answers either, and the
double adds no rule for either:

- Question 2: "Who reads the superseded and dead-letter queues, and what can they do: an
  operator listing, a replay action back into the pocket, or a consumable stream under
  the lease model? The answer also fixes what an entry must carry; reason and nacked_by
  are kept on that assumption."
- Question 6: "Should a newly created pocket be able to jump to the front of the queue,
  opt-in, for fast first service?"

The maintainer has ruled on both, and `tickets/T39-decide-q2-q6.md` records the rulings.
Each adds behaviour, so its line stays in the specification until that ticket lands it,
and the double changes with it then.

The maintainer closed the other four, and none of the closures changes the double:

| Question | Closed | Ruling | The double |
| --- | --- | --- | --- |
| 3, capacity beyond shedding the decaying queues | 2026-11-24 | Superseded records are removed first, oldest `shed_at` first, and dead letters only when none is left, oldest `nacked_at` first. No record is removed or bounded, and no publish is refused. | It reclaims no space, so it removes nothing early. |
| 4, routing by worker pool or priority | 2026-11-24 | Worker pools and priority classes run as separate deployments. | One `Queue` is one deployment. |
| 5, an adaptive lease TTL | 2026-11-23 | `lease_ttl` stays one fixed config value. | `Config.lease_ttl` is fixed. |
| 7, reviving a parked pocket other than by a publish | 2026-11-23 | Only a publish revives a parked pocket. | N36: the rules already read so, and S026 pins it. |

The catalog has no `oq:N` row. S026 carried `oq:7` until question 7 closed; its test is
unchanged, and N36 records the closure.

### Notes that record a reading, with no question

N02 (a payload is `bytes`), N06 (a reference is the entity's key), N08 (a field declared
`when status = ...` is the entity's shape) and N15 (a pull draws a lease id only when it
creates a lease) leave no question of their own. N11 and N20 leave none on the
behaviour; the names of their refusals belong to finding 5.

## Where a ported scenario disagreed with the specification

A note sits here when a ported Rust test asserts a fact the specification does not hold,
so that its literal assertion fails against a double that follows the specification: an
ended lease gone from the state, a listing order, a stored pocket order, or a value in an
answer the specification's rules do not give. The double ports the specification's facts
instead. A row whose port only named a refusal or a report the specification originally left
unnamed kept its place under the heading it was written under: N21 (where the double
held one lease refusal against the Rust's two until T52 landed `LeaseActionRefusals`)
sits under Ambiguous, and N33 (until T55 landed `TickReportsLeasesAndCounts`) sits under
Silent.

### N13: Batch expiry and Renew answers (before T51, a batch carried no expiry)

- **Ticket:** PD02.
- **Concerns:** the `Batch` answer of `PullWithinLease` and `PullClaimsFrontPocket`,
  the Batch vocabulary entry, the Pull comment ("Batch names the lease the records were
  handed under"), and the `Renew` rule.
- **The specification then said (before `T51`):**
  - `Batch(consumer, lease, pocket, records: batch)`, where `batch` is
    `oldest(pocket.queued_records, …)`;
  - the vocabulary calls it "the lease, the pocket key and zero or more records";
  - `PullClaimsFrontPocket` names the lease as `Lease{pocket: pocket, consumer: consumer,
    status: active}`, read in the resulting state;
  - `Renew` ensures only the new `expires_at`, and answers nothing.
- **The specification and double now do (since `T51`):**
  - `Batch` now has five fields: `consumer`, `lease` (N05), `pocket`, `expires_at`
    (`at + config.lease_ttl`), and `records`, a tuple of the `Record` entities read before
    the pull, oldest first.
  - The batch is still computed before `Handed` is emitted, so its records carry their
    queued status (`HoldRecord` then copies rank and payload into `held_rank` and
    `held_payload`).
  - `PullClaimsFrontPocket` names the lease id it just drew.
  - `Queue.renew` returns the lease's `expires_at` (`at + lease_ttl`), matching
    `Renewed(consumer, lease, expires_at)`.
  - S027, S036, S050, S067 and S101 assert `Batch.expires_at` and `renew`'s return value
    directly alongside the snapshot.
- **Question:** should `Batch` carry the lease's `expires_at`? A consumer needs it to
  know when to renew, and the `Consuming` surface exposes it only through the lease.
- **Ruling (2026-11-24):** under finding 2, yes: a pull answers the lease's `expires_at`,
  and so do a renew, an ack and a nack, since each works under the lease and extends it.
- **Ruling (2026-12-07 and 2026-12-10), applied (`tickets/T51-answers.md`, decision 0025):**
  landed in the specification and the double: `Batch` adds `expires_at: at + config.lease_ttl`,
  and `Renew` emits `Renewed(consumer, lease, expires_at)` returned as that `expires_at`.

### N24: an ended lease stays in state, and release and marks answer now (before T51, answered nothing)

- **Ticket:** PD03.
- **Concerns:** the `Lease` entity's `transitions status { ... terminal: released, expired
  }`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`, the four mark rules, and
  scenarios S053, S055 and S057.
- **The specification says (before `T51` on answers; updated by `T50` on identity and `T52` on refusals):**
  - a lease ends `released` or `expired`, both terminal, with `ended_at`; no rule removes
    a lease, though an implementation may forget an ended lease once the ending outcome is
    over;
  - before `T51`, the release and mark rules ensured no answer to the caller.
- **The double now does (since `T50`, `T51` and `T52`):**
  - An ended lease still stays in the double's snapshot with its status and `ended_at`
    (N24/PD07 inspection shape; an implementation may forget released leases once ended).
    Since `T52`, fencing follows `LeaseActionRefusals` (decision 0025): `LeaseNotActive`
    for an ended lease or an id never issued (without depending on telling them apart),
    and `LeaseNotYours` for another consumer's active lease (S052, S068, S070, S115;
    formerly the double's single `LeaseFenced`). S053 still checks the ended lease in the
    double's snapshot while the Rust checks that it left the active registry and verifies
    `Release` in private unit tests.
  - `Queue.ack` and `Queue.nack` return the lease's `expires_at` (`at + lease_ttl`, which
    equals `Marked` and may repeat the previous timestamp in the same millisecond or
    behind `latest`), and `Queue.release` returns `(PocketFate, lease_id)` (`Released`,
    `queued` or `idle` and the ended lease's id).
- **Question:** none on the behaviour. If the specification means an ended lease to be
  forgotten, it does not say so. Fencing by lease needs a lease's identity never to be
  given to another lease; it does not need the ended lease kept.
- **Ruling (2026-11-18):** the maintainer accepted this port of S053: the empty lease
  registry is the Rust's inspection shape, not behaviour, and the double keeps the ended
  lease. The question stayed open until the ruling below, on
  `.scratch/python-double/PD07-inspection-contract.md`.
- **Ruling (2026-11-20):** on PD07's investigation the maintainer ruled that an ended
  lease is an implementation detail. An implementation may keep it, as the double does,
  or forget it once the outcome that ends it is over, as the Rust does. The port of S053
  stands. This note first said that fencing needs the ended lease's identity kept; PD07
  showed it does not, and the two lines above now say so. The specification's letter
  still keeps every ended lease, so the ticket's Open points propose that it say one may
  be forgotten, and, with N05, that a lease's identity is never reused.
- **Ruling (2026-11-24):** under finding 2, an ack and a nack are to answer the lease's
  `expires_at`. What a release answers, and whether a mark tells a first from a repeat,
  are put to the maintainer by `tickets/T43-caller-contract.md` (decision 0025; T51 lands
  the answers). Under finding 3, applied by `tickets/T50-lease-id.md` (2026-12-10), the
  specification's comment on `entity Lease` now states that an ended lease may be
  forgotten, and `LeaseIdsNeverReused`, `UniqueLeaseId` and `LeaseIdsBelowLast` state
  that a lease's id is never reused.
- **Ruling (2026-12-07 and 2026-12-10), applied (`tickets/T51-answers.md` and `tickets/T52-refusals.md`, decision 0025):**
  `Marked` (`Ack*`/`Nack*`) emits `expires_at: at + config.lease_ttl` without distinguishing
  a repeat from a first mark; `Released` emits `PocketFate` (`queued` or `idle`) with the
  ended lease, and both the Rust and the double return `(PocketFate, lease_id)`. Under
  `T52`, the double keeps looking a lease id up among every lease it stores while
  answering `LeaseNotActive` for an ended lease and an id never issued alike, so nothing
  depends on telling them apart.

### N31: S091's record order is the Rust's inspection shape, not behaviour

- **Ticket:** PD04.
- **Concerns:** the `Record` comment ("One record per key per pocket. Queued records are
  ordered by position, smallest first."), `OldestSlotNewestPayload`, which says which
  positions S091's kept records hold, the inspection seam, which no surface of the
  specification names, and scenario S091.
- **The specification says:** a pocket's records are a set. Queued records are ordered
  by position, which no rule asks to be listed.
- **The double does:** the Rust's S091 lists the pocket's records in its own snapshot
  order, `[("b", 3), ("z", 1)]`. The double's snapshot keeps records in insertion order,
  which is not behaviour, so the test compares the kept positions as a map from key to
  position. The positions themselves are compared relative to the state before rather than
  as absolute values (written before T47 fixed the first position at 0 under N04; the
  relative assertions stay valid and independent of setup allotments).
  - The literal list fails against the double. Records are kept in the order they were
    created, and replacing one keeps its place, so the double lists `[("z", 1), ("b", 3)]`.
  - This is the builder's reading, not a ruling. The maintainer's ruling under N24
    covered S053's empty lease registry only. This note applies the same reasoning to a
    second row and is put to the maintainer.

```mermaid
flowchart LR
    r["the Rust's S091 lists<br/>[(b, 3), (z, 1)]"] --> port{"compare as a map<br/>key → position"}
    d["the double lists<br/>[(z, 1), (b, 3)]<br/>insertion order"] --> port
    port --> eq(["{b: 3, z: 1} on both sides"])
```

- **Question:** is the order in which a snapshot lists a pocket's records part of the
  inspection contract? If so, which order: by key, by position, or another? If not, may
  S091's last assertion be ported as a comparison by key, as the double does?
- **Ruling (2026-11-18):** the maintainer accepted the port by key for now and asked for
  further investigation. `.scratch/python-double/PD07-inspection-contract.md` took this
  question up together with N24's kept ended lease (S053), and the ruling below answers
  it.
- **Ruling (2026-11-20):** on PD07's investigation the maintainer ruled that the order
  in which a pocket's records are listed is not part of the contract. They are a set,
  read by key, and the by-key port of S091 stands. The Rust's key order is a promise of
  its own `testing` API. The order of the lease view's held records is a different
  question, and stays with N23.
- **Ruling (2026-11-24):** the ruling of 2026-11-20 stands. Finding 7's ruling makes the
  order of the entries S091's lease end creates the specification's (N29); the positions
  its kept records hold are still read by key.

### N32: a deferral answers superseded as the Rust does (before T51, answered nothing)

- **Ticket:** PD04.
- **Concerns:** `DeferBehindHeldVersion`, `Supersede`, the Publishing surface, and
  scenarios S021, S043, S045, S071, S072 and S082.
- **The specification then said (before `T51`):** the Publish rules ensured state and
  emitted `PocketTouched`; no rule answered the publisher, and the surface named no
  outcome.
- **The specification and double now do (since `T51`):** `Publishing` now exposes
  `PublishOutcome` (`created`, `new_key`, `superseded`, `stale`), and all five `Publish`
  rules emit `Published(pocket_key, record_key, outcome)`. In particular,
  `DeferBehindHeldVersion` and `Supersede` both answer `PublishOutcome.SUPERSEDED`
  (`superseded`). `fixtures.publish_answers_nothing` is removed, and every publish test
  in the double asserts the `PublishOutcome` value directly.
- **Question:** decision 0020 fixed the answer, and PD06 asked whether the Publishing
  surface should name what a publish answers so a double or second implementation could
  port it.
- **Ruling (2026-11-19):** at PD06's review the maintainer chose to keep the
  specification's behaviour then (every ported publish row asserted `None` through
  `fixtures.publish_answers_nothing`). Replaced below.
- **Ruling (2026-11-24):** under finding 2, what a publish answers was put to the
  maintainer by `tickets/T43-caller-contract.md`.
- **Ruling (2026-12-07 and 2026-12-10), applied (`tickets/T51-answers.md`, decision 0025):**
  `PublishOutcome` (`created`, `new_key`, `superseded`, `stale`) is in `Publishing`,
  all five Publish rules emit `Published`, and `Queue.publish` answers `PublishOutcome`
  in both the Rust and the double.

### N38: PD05's ports of the Rust's inspection shapes

- **Ticket:** PD05.
- **Concerns:** for S075, the Pocket comment ("Queued pockets are ordered by position,
  smallest first. That order is the pocket order; nothing else positions a pocket."),
  `UniquePocketPosition`, `UniqueRecordPosition`, `PocketPositionsBelowNext` and
  `RecordPositionsBelowNext`; for S066's release half, `ReleaseRequeuesPocket` and the
  `Lease` entity's `transitions status { ... terminal: released, expired }` (N24); for
  S093, the `Record` comment ("One record per key per pocket. Queued records are ordered
  by position, smallest first.") and `OldestSlotNewestPayload` (N31); for S067's pull
  half, the `Batch` answer of `PullWithinLease` (N13); for S077's publish,
  `DeferBehindHeldVersion` and the Publishing surface (N32); for the relative positions,
  `Queue.next_position` and the `Position` vocabulary entry (N04); the inspection seam,
  which no surface of the specification names; and scenarios S064, S066, S067, S075,
  S077 and S093.
- **The specification says:** nothing of the Rust's snapshot shape or of its outcomes'
  internal representations.
- **The double does:** it ports each row's behaviour and leaves the shape, under the
  existing notes and rulings:
  - S066's release half asserts that the released lease leaves the Rust's registry. The
    double keeps it, `released` with its `ended_at`, and asserts that the pocket has no
    active lease (N24's ruling).
  - S093 lists the pocket's records in the Rust's snapshot order. The double compares
    them by key (N31's ruling).
  - S075 checks, at each step, that the Rust's stored pocket order is the queued pockets
    sorted by position. The double stores no pocket order, since it is the queued pockets
    by position, so the test asserts the rest of that step: the four position invariants
    from the snapshot, distinct record positions per pocket, and an empty `check`.
  - Since `T51`, both the Rust and the double read `expires_at` off `Batch` in S067's
    pull half (N13) and assert `PublishOutcome::Superseded` (`superseded`) on S077's
    deferral (N32).
  - S064 and S077 are `wire` rows. Only their library halves are ported.
  - Positions are compared with the state before the step, not as the Rust's absolute
    values (written before T47 settled N04 at 0; the relative assertions still hold):
    S048's and S088's arrival positions, S078 to S081's kept positions.
- **Question:** none beyond those notes. The list says where PD05 leaned on them.
- **Ruling (2026-11-19):** the maintainer accepted the ports of S066's release half, S093
  and S075 as the Rust's inspection shape, and added them to the scope of
  `.scratch/python-double/PD07-inspection-contract.md`. The questions stayed open until
  the ruling below.
- **Ruling (2026-11-20):** on PD07's investigation the maintainer ruled on all three, and
  the ports stand. An ended lease is an implementation detail (N24). The order of a
  pocket's records is not part of the contract (N31). The pocket order is only derived
  from positions: the Rust's stored order is the index its claim takes from, and checking
  that index is a test of the Rust, with no counterpart in the double.
- **Ruling (2026-11-24):** the rulings of 2026-11-20 stand. Whether the pocket order
  belongs on the Pocket or on the Queue is now asked under finding 12, which
  `tickets/T40-pocket-order-model.md` explores; S075's port is unchanged until it is
  ruled.
- **Ruling (2026-12-06):** decision 0023 keeps the position on the Pocket, so the pocket
  order is still only derived from positions and the port stands. An idle or a parked
  pocket has no position, so S075's step reads those of the queued and leased pockets.

## Where the specification is ambiguous

The specification's words allow more than one reading, or its notation forced one. N14
and N26 each also label one hand-built test `impl-choice`.

### N02: a payload is `bytes`

- **Ticket:** PD01 (updated by T70 under decision 0033).
- **Concerns:** `Record.payload`, `Record.held_payload`, `Record.trace_context`,
  `Record.held_trace_context`, `SupersededRecord.payload`,
  `SupersededRecord.trace_context`, `DeadLetter.payload`, `DeadLetter.trace_context` and
  the vocabulary entry for Payload.
- **The specification says:** the fields are typed `String`, "because Allium 3 has no
  byte type; the `String` stands for the whole content", where a version's opaque content
  is "the payload bytes plus the optional trace context sent with them", carried as one
  unit across every rule, including on `Record`, `SupersededRecord` and `DeadLetter` (each
  shed entry keeps its payload and trace context for as long as the entry exists).
- **The double does:** every payload field is `bytes`, paired with required keyword-only
  `trace_context: TraceContext | None` (and `held_trace_context: TraceContext | None` on
  `Record`, required to be `None` while `QUEUED` and copied on hold / cleared on requeue
  or promotion) with no defaults, so a constructor call cannot omit one.
  `dataclasses.replace` keeps any field it is not given, so every rule that changes a
  version sets `trace_context` explicitly, to `None` when the publish carries none.
  Nothing in the double interprets payload bytes or W3C trace syntax; it only compares
  both `payload` and `trace_context` against `held_payload` and `held_trace_context` for
  equality in `HeldCopiesAgree`.
- **Question:** none, unless the maintainer wants the double to follow the `String` typing
  instead.

### N06: a reference to an entity is that entity's key

- **Ticket:** PD01.
- **Concerns:** `Record.pocket`, `Lease.pocket`, `Lease.consumer`,
  `SupersededRecord.pocket`, `DeadLetter.pocket` and `DeadLetter.nacked_by`.
- **The specification says:** each pocket field is a reference to a `Pocket`, and every
  lookup is by key, such as `Pocket{key: pocket_key}`. `Lease.consumer` and
  `DeadLetter.nacked_by` were references to a `Consumer` when this note was written.
  Since decision 0027 each is a `String`, the consumer id itself, and no reference.
- **The double does:** each holds the pocket's key or the consumer id.
  `OnePocketPerKey` makes the key an identity in every reachable state. In a hand-built
  snapshot that breaks it, the checker reads a reference as naming every pocket with
  that key. Until decision 0027 removed it, `UniqueConsumerId` did the same for a
  consumer's id.
- **Question:** none; recorded so the reader knows why `Record.pocket` is a string.

### N07: `a != b` in an invariant compares entities, not their fields

- **Ticket:** PD01.
- **Concerns:** the invariants of the form `for a in X: for b in X: a != b implies …`,
  such as `OnePocketPerKey` and `UniqueRecordPosition`, and, until decision 0027 removed
  them, `UniquePublisherId` and `UniqueConsumerId`; and `ArrivalPositionUnoccupied`,
  which had no `a != b` until the ruling below.
- **The specification says:** `a != b` between two entities of one collection.
- **The double does:** it reads `a != b` as two distinct members of the collection, so
  two pockets with equal fields still count as two and break `OnePocketPerKey`. The test
  of that was two equal publishers breaking `UniquePublisherId` until decision 0027
  removed both; it is now two equal idle pockets.
  Until the ruling below, `ArrivalPositionUnoccupied` ranged over every pair, a record
  paired with itself included, so a held record whose `deferred_position` equals its own
  `position` broke it as well as `DeferredArrivedAfterHeld`. It now ranges over distinct
  pairs like the others, and that state breaks `DeferredArrivedAfterHeld` alone.
- **Question:** was `ArrivalPositionUnoccupied` meant to include `b = a`? It was
  harmless, since `DeferredArrivedAfterHeld` already rules that state out, but it meant
  the two overlapped.
- **Ruling (2026-11-24):** under finding 15, no. The invariant gains `a != b`, and the
  double's checker reads it over distinct pairs. A record that defers to its own position
  breaks `DeferredArrivedAfterHeld` alone, and the test asserts that one name.

### N08: a field declared `when status = …` is the entity's shape, not an invariant

- **Ticket:** PD01.
- **Concerns:** `Record.held_rank`, `held_payload`, `mark`, `nacked_at` and
  `deferred_position`, declared `when status = held`; `Lease.ended_at`, declared
  `when status = released | expired`; and, since decision 0023, `Pocket.position`,
  declared `when status = queued | leased`.
- **The specification says:** `held_rank`, `held_payload` and `mark` are present when
  the record is held, `nacked_at` and `deferred_position` are optional (`?`) then, and
  the rules that queue a record set all five to null. `ended_at` is present once a lease
  has ended. `position` is present while a pocket is queued or leased, and the rules that
  idle or park it set it to null.
- **The double does:** constructing a record, a lease or a pocket that breaks those
  declarations raises `ValueError`, so the checker never meets a held record with no
  `held_rank` or `mark`, or a queued pocket with no `position`. The checker compares `nacked_at` and `deferred_position` with null exactly as
  each invariant does. `held_trace_context` is the double's own field, which the module
  folds into `held_payload`: it is `None` while queued and may be `None` while held.

| Field | Entity | When the field is declared | Otherwise |
| --- | --- | --- | --- |
| `held_rank`, `held_payload`, `mark` | `Record` | required while `held` | absent; queuing sets it to null |
| `nacked_at`, `deferred_position` | `Record` | optional (`?`) while `held` | absent; queuing sets it to null |
| `ended_at` | `Lease` | required once `released` or `expired` | absent while `active` |
| `position` | `Pocket` | required while `queued` or `leased` | absent; idling or parking sets it to null |

- **Question:** none; recorded because an invariant such as `HeldVersionNotNewer` would
  otherwise have to say what `null <= rank` means.

### N12: nothing joins, so no join names an id already taken

- **Ticket:** PD01.
- **Concerns:** `PublisherJoins` and `ConsumerJoins`, scenarios S009 and S010. All four
  went with decision 0027.
- **The specification said, until the ruling below:** each join `requires: not exists
  Publisher{id: publisher_id}` (or `Consumer`), and nothing more about a join whose id
  is taken. It now has no join rule.
- **The double did, until then:**
  - Each join's table answered a refusal when its one guard did not hold:
    `PublisherAlreadyJoined` and `ConsumerAlreadyJoined`. The refusal changed nothing.
  - A publisher and a consumer could share an id, since each guard read its own entity
    only.
- **The double does:** nothing joins. `Queue` has no join method, the module
  `identity.py` and the two refusals are gone, and so are the tests of S009 and S010,
  whose ids the catalog leaves unused.
- **Question (moot):** should a second join with the same id be refused, as it was
  here, or succeed and change nothing, which the specification's words also allowed? The
  Rust refused it (`JoinError::PublisherExists`), and the catalog rows S009 and S010 said
  "joins once".
- **Ruling (2026-11-24), applied:** under findings 4 and 5, the question is moot: joining
  is dropped, and with it both join rules and S009 and S010.
  `tickets/T45-drop-joining.md` applied it, and decision 0027 records it.

### N14: the Pull table's refusal is unreachable

- **Ticket:** PD02 (updated in `tickets/T46-no-claim-without-records.md`).
- **Concerns:** `PullWithinLease`'s `requires: pocket.status = leased`,
  `PullClaimsFrontPocket`'s `requires: pocket.status = queued`, `PullClaimsNothing`, and
  the invariant `UnleasedHasNoActiveLease`.
- **The specification says:**
  - `PullWithinLease` needs an active lease of the consumer and its pocket leased;
  - `PullClaimsFrontPocket` and `PullFindsNoPocket` need no active lease and
    `limit >= 1`, splitting on whether a pocket is queued;
  - `PullClaimsNothing` needs no active lease and `limit < 1`;
  - `UnleasedHasNoActiveLease`: a pocket that is not leased has no active lease.
- **The double does:**
  - The four guards are disjoint, and a test shows exactly one holds in each state PD02
    reaches.
  - In any state that holds `UnleasedHasNoActiveLease`, an active lease's pocket is
    leased, so `PullWithinLease`'s second `requires` cannot fail once its first holds.
  - `PullClaimsFrontPocket`'s `requires: pocket.status = queued` cannot fail either,
    since `pocket` is chosen from `Pockets where status = queued`.
  - So one of the four always holds, and the Pull table's answer when none holds is
    never reached through `Queue`. Shared rule 4 still asks every action's table for a
    refusal, so the table has one, `PullRefused`.
  - One test (`impl-choice`) builds a state that breaks the invariant, an active lease
    on a queued pocket, and shows that no guard holds there and the dispatch refuses
    without writing anything.

![Three answers no state reached through Queue meets: PullRefused, ReleaseRefused past fencing, and the LeaseLapsed table's nothing happens. Pull (N14): PullWithinLease needs its pocket leased, which UnleasedHasNoActiveLease gives an active lease; with no active lease, PullClaimsNothing takes limit < 1, while PullClaimsFrontPocket and PullFindsNoPocket split limit >= 1 on whether a pocket is queued (and PullClaimsFrontPocket chooses its pocket from the queued pockets); so one of the four Pull rows always holds and PullRefused is met only on a hand-built state. Release (N26): a lease id with no active lease (ended or never issued) is LeaseNotActive and another consumer's active lease is LeaseNotYours (LeaseActionRefusals); past both, UnleasedHasNoActiveLease makes the pocket leased and the two rows' record counts cover every pocket, so ReleaseRefused is met only on a hand-built state. LeaseLapsed (N37): tick() holds at = max(now, queue.latest) and offers only active leases whose expires_at <= at, and LeaseLapses emits LeaseLapsed(lease, at) so it and its expiry rule are one outcome at one time, at; the status and expires_at guards hold by tick()'s filter and that held at, and the pocket-leased guard by UnleasedHasNoActiveLease; nothing happens is met only by a hand-built dispatch.](diagrams/unreachable-answers.svg)

- **Question:** are the two `requires` meant as guards, or as restatements of what the
  invariants already give? If restatements, the specification could say so, or drop
  them.
- **Ruling (2026-11-24; updated 2026-12-10 in `tickets/T46-no-claim-without-records.md`):**
  under finding 6, the two `requires` are restatements and stay. Each carries a comment
  in the specification that names what it restates, the selection or
  `UnleasedHasNoActiveLease`, and says it cannot fail in a valid state. Under decision
  0025 and T46, `PullClaimsFrontPocket` and `PullFindsNoPocket` gained
  `requires: limit >= 1`, and a fourth Pull rule, `PullClaimsNothing`, covers `limit < 1`
  with no active lease. The four guards stay disjoint and cover every valid state, so one
  of the four Pull rules still always holds and `PullRefused` and its hand-built test
  stay.

### N21: the refusals of a mark follow `LeaseActionRefusals`: `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`

- **Ticket:** PD03.
- **Concerns:** `AckMarksRecord`, `AckRepeats`, `NackMarksRecord` and `NackRepeats`; the
  Ack and nack comment; the `ActionsNameTheirLease`, `MarksStandHoweverLeaseEnds` and
  `LeaseActionRefusals` guarantees; scenarios S042, S049, S068, S070, S085, S115 and S117.
- **The specification then said (before `T52`):**
  - the four mark rules bound `lease: Lease` directly and required the lease to be active
    and the consumer's, then `exists Record{pocket: lease.pocket, key: record_key}`, held,
    with the mark the rule names;
  - it named no rejection and fixed no order when more than one `requires` failed.
- **The specification now says (since `T52` and `T60`):**
  - each of the seven lease rules takes `lease_id: Integer`, binds
    `let lease = Lease{id: lease_id}`, and requires `exists lease` before
    `lease.status = active` and `lease.consumer = consumer`, while `Consuming` provides
    the four actions with `lease_id` outside any loop;
  - since `T60` (decision 0030), `Ack` and `Nack` also take `pocket_key: String`, and all
    four mark rules require `pocket.key = pocket_key` right after the lease checks;
  - `@guarantee LeaseActionRefusals` on `Consuming` names the four refusals in order:
    `LeaseNotActive` (when no active lease has `lease_id`, whether ended or never issued),
    `LeaseNotYours` (when an active lease with `lease_id` belongs to another consumer),
    `RecordNotHeld` (for ack or nack, when the lease holds no record for the submitted
    `(pocket_key, record_key)` pair in its held set, including when `pocket_key` names
    another pocket or is malformed), and
    `MarkConflict` (for ack or nack, when the record is held under the caller's own active
    lease and already carries the other mark);
  - a refusal tells the caller its name and the arguments that identify what it refused,
    and nothing else (never the standing mark on `MarkConflict`, never who holds a foreign
    lease, and never whether a non-active id ended or was never issued).
- **The double does:**
  - Each action's table refuses when no row holds, and its refusal builder reads the view
    and the trigger (`rules.Table.refusal`) to follow `LeaseActionRefusals`; like a guard,
    it reads and writes nothing else.
  - Until `T52`, the double raised one `LeaseFenced` for any lease check failure and
    carried the standing mark on `MarkConflict` (`conflict.mark` and `"is already {mark}"`).
  - Since `T52` and `T60`, the double splits `LeaseFenced` into `LeaseNotActive` and
    `LeaseNotYours` (shared across ack, nack, renew and release, N20), followed for a mark
    by `RecordNotHeld` and `MarkConflict` carrying only `(action, consumer_id, lease_id,
    pocket_key, record_key)` (with the two keys quoted separately, never joined with `/`)
    and no `mark` attribute or mark named in the message, as the flowchart below shows.
    The lookup `_lease` still searches every lease the double stores, without anything
    depending on telling an ended lease from an id never issued.
  - Every one of these refusals changes nothing, and each test compares the complete
    snapshot before and after.

```mermaid
flowchart TD
    t["Ack or Nack(queue, consumer, lease_id, pocket_key, record_key)"] --> g{"a row's guard holds?"}
    g -- yes --> rule["AckMarksRecord, AckRepeats,<br/>NackMarksRecord or NackRepeats"]
    g -- "no: LeaseActionRefusals order" --> a{"active lease with<br/>id = lease_id?"}
    a -- "no: ended or<br/>never issued" --> lna(["LeaseNotActive<br/>whatever keys it names"])
    a -- yes --> o{"lease.consumer =<br/>consumer?"}
    o -- no --> lny(["LeaseNotYours<br/>whatever keys it names"])
    o -- yes --> h{"lease.pocket.key = pocket_key and<br/>Record{pocket: lease.pocket,<br/>key: record_key} held?"}
    h -- "no: wrong or malformed pocket_key,<br/>absent, queued, or held in another pocket" --> rn(["RecordNotHeld"])
    h -- "yes: so its mark<br/>is the other one" --> mc(["MarkConflict<br/>carrying only what the caller sent, no mark"])
```

- **Question (answered):** is a refusal's kind the specification's to name at all? If so,
  should it name these, and the order in which they are checked (S070's `ack` by `c3` of
  a key the lease does not hold is `LeaseNotYours`, not `RecordNotHeld`)?
- **Ruling (2026-11-24):** under finding 5, yes: a refusal's kind is the specification's
  to name, with the order in which the refusals are checked.
  `tickets/T43-caller-contract.md` put the names and the order to the maintainer.
- **Ruling (2026-12-07 and 2026-12-10), applied (2026-12-12, `tickets/T52-refusals.md`, decision 0025; amended 2026-12-15, `tickets/T60-record-names-and-put-route.md`, decision 0030):**
  `@guarantee LeaseActionRefusals` lands in `docs/specs/pachinko.allium` with the four
  names in order (`LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`) and
  identifying arguments only (T51 step 3 Q3 and Q9). Decision 0030 adds `pocket_key` to
  `Ack` and `Nack`, rewords `RecordNotHeld` over `(pocket_key, record_key)`, and keeps
  the four-refusal order intact (`S117`). Closed.

### N26: the Release table's refusal past fencing is unreachable

- **Ticket:** PD03.
- **Concerns:** `ReleaseRequeuesPocket`'s and `ReleaseIdlesEmptyPocket`'s
  `requires: pocket.status = leased`, and the invariant `UnleasedHasNoActiveLease`.
- **The specification says:** both release rules look up `let lease = Lease{id: lease_id}`,
  require `exists lease`, `lease.status = active` and `lease.consumer = consumer`, then
  the pocket leased, and between them `records.count >` or `= ending_records.count`,
  which covers every pocket, since the ending records are some of its records.
- **The double does:**
  - A release whose lease id names no active lease (ended or never issued) is
    `LeaseNotActive`, and one naming another consumer's active lease is `LeaseNotYours`
    (`LeaseActionRefusals`, N20 and N21; formerly `LeaseFenced` until `T52`).
  - Once the lease is good, `UnleasedHasNoActiveLease` makes the pocket leased, so one
    row always holds. The refusal left, `ReleaseRefused`, is unreachable through `Queue`,
    as `PullRefused` is (N14). Its one test dispatches the Release table on a hand-built
    state that breaks the invariant, labelled `impl-choice (N26)`.

The figure under [N14](#n14-the-pull-tables-refusal-is-unreachable) sets this table beside the Pull and the LeaseLapsed tables.

- **Question:** as N14: is `requires: pocket.status = leased` a guard, or a restatement of
  `UnleasedHasNoActiveLease`?
- **Ruling (2026-11-24):** as N14: a restatement, labelled in both Release rules.
  `ReleaseRefused` and its hand-built test stay unchanged under `T52`.

### N28: a refused action reads no clock (S085)

- **Ticket:** PD03.
- **Concerns:** `Queue.latest`, `at = max(now, queue.latest)`, the rules that read the
  clock, the four mark rules, and scenarios S085, S098, S099, S100 and S101.
- **The specification says:** `Queue.latest` holds the latest time. Every rule that
  takes `at` evaluates `let at = max(now, queue.latest)` and ensures `queue.latest = at`.
  Under `TimeNeverDecreases` (ruled "State only (Recommended)" on 2026-12-08), a rejected
  action (or a rule that reads no clock) leaves `queue.latest` alone; an implementation may
  read its clock and discard the reading. S085 asserts that a changed mark leaves
  `queue.latest` and the lease's expiry alone.
- **The double does:**
  - `Snapshot.latest` starts at `None`, strictly before every integer reading; `_Now` reads
    the injected clock at most once per outcome, the first time an effect or guard reads
    `view.now`, holds the reading at `max(now, latest)`, and writes `latest` back when the
    outcome commits.
  - No guard or refusal table reads `view.now`, so a refused action neither moves
    `queue.latest` nor reads `FakeClock`. S085 (and S097, S098, S100) assert
    `Snapshot.latest` unchanged (the specification's contract) alongside
    `FakeClock.reads` unchanged (the double's own check, not an obligation of the
    specification), and keep S085's renew at `T0 + 100` (ahead of `latest = T0 + 10`).
  - A committed outcome whose rules read no clock, such as `PublishIntoNewPocket`,
    `PublishNewKey` or `DeferBehindHeldVersion`, leaves `latest` alone and reads no clock
    (S099).
- **Answered (2026-12-07 and 2026-12-08), under finding 10, by decision 0026 (`tickets/T55-land-clock-model.md`):**
  ruled "Form (a), held" (`queue.latest` and `at = max(now, queue.latest)`) and, for
  refusals, "State only (Recommended)" on 2026-12-08. Closed.

### N35: an entry a lapse creates with a zero TTL decays in the same tick

- **Ticket:** PD05.
- **Concerns:** `SupersedeUnsettledHeldVersion`, `DeadLetterNackedRecord`,
  `DeadLetterNackedVersionQueueDeferred`, the two decays, `SupersededTtlNonNegative`,
  `DeadLetterTtlNonNegative`, `TickDrains`, and scenarios S007 and S102.
- **The specification says:** a zero TTL is admitted, and then `expires_at` equals the
  timestamp `at` it is measured from. An entry a lapse creates at `at` therefore has
  `expires_at = at <= at`, and `TickDrains` requires that once a tick ends nothing is due
  at `at`.
- **The double does:**
  - `tick()` holds `at = max(now, latest)` once, runs `TickMovesTimeOn` and every due
    lapse at `at`, and reads the decays due from the state the lapses left at the same
    `at`. So any zero-TTL entry created during a lapse decays in that tick, even when a
    backward clock reading is held at `latest` (S102), and `TickReport` reports the count.
  - S007 itself makes its entries by a release, and they decay at the next tick at `at`.

```mermaid
sequenceDiagram
    participant T as Queue.tick()
    participant S as state
    T->>T: read clock once, hold at = max(now, latest)
    T->>S: dispatch Tick() -> TickMovesTimeOn (latest = at)
    T->>S: lapse each due lease at at (one outcome each)
    Note over S: an entry created at at,<br/>expires_at = at + 0 = at
    T->>S: a fresh snapshot of the state the lapses left
    T->>S: each due decay at at, expires_at <= at
    Note over S: the new entry is due, and decays
    S-->>T: TickReport lists lapsed leases and decay counts
    Note over T: once a tick returns, nothing is due at at
```

- **Answered (2026-12-07 and 2026-12-08), under finding 9, by decision 0026 (`tickets/T55-land-clock-model.md`):**
  `TickDrains` specifies this draining pass directly. Closed.

### N37: the expiry rules' answer when no guard holds is unreachable through `tick()`

- **Ticket:** PD05.
- **Concerns:** `LeaseLapses`, `TickMovesTimeOn`, the three expiry rules'
  `requires: lease.status = active`, `requires: lease.expires_at <= at` and
  `requires: pocket.status = leased`, the two decays, the Lease expiry comments, and N14
  and N26.
- **The specification says:** `LeaseLapses` matches `lease: Lease.expires_at <= max(now, queue.latest)`,
  binds `let at = max(now, queue.latest)`, writes `queue.latest = at`, and emits
  `LeaseLapsed(lease, at)`. Each expiry rule states in its comments that
  `lease.status = active` and `lease.expires_at <= at` restate `LeaseLapses` because
  they run in the same outcome at one time `at`, and that `pocket.status = leased`
  restates `UnleasedHasNoActiveLease`.
- **The double does:**
  - `tick()` holds `at = max(now, latest)` once, runs `Tick()`, and passes `at` to
    `due_lapses`, `due_superseded` and `due_dead_letters`, offering only active leases
    with `expires_at <= at` and due entries to their trigger tables.
  - `LeaseLapses` reads `view.now` (= `at`) and emits `LeaseLapsed(lease, at)`. Each
    expiry rule checks `lease.expires_at <= event.at` and stamps `ended_at` and `Freed`
    from `event.at`. Because `LeaseLapses` and its expiry rule are one outcome at `at`, the
    `LeaseLapsed` table's answer when none holds (`Nothing`) is reached only by hand-built
    dispatch.

The figure under [N14](#n14-the-pull-tables-refusal-is-unreachable) sets this table beside the Pull and the Release tables.

- **Answered (2026-12-07 and 2026-12-08), under finding 6, by decision 0026 (`tickets/T55-land-clock-model.md`):**
  noticing and applying a lapse are one outcome at one `at` in `LeaseLapses` ->
  `LeaseLapsed(lease, at)`, so `lease.status = active` and `lease.expires_at <= at` are
  restatements and carry comments saying so. Closed.

## Where the specification is silent

The specification says nothing about the point, and the double had to choose. N04, the
queue's first position, was silent until T47 settled it at 0 in `StartDeployment`, and
keeps its place under the `impl-choice` rows with the scenarios that rested on it.

### N01: timestamps and durations are whole milliseconds

- **Ticket:** PD01.
- **Concerns:** `Queue.latest`, the `Timestamp` and `Duration` types; `config.lease_ttl`,
  `config.superseded_ttl` and `config.dead_letter_ttl`; every `at + config.…` sum.
- **The specification says:** fields are typed `Timestamp` and `Duration`, defaults
  are written `5.minutes` and `12.hours`, and the TTL invariants compare with
  `0.seconds`. It names no resolution; `StartDeployment` sets `Queue.latest` to
  `earliest_timestamp()`, a floor at or before every clock reading, with no clock read
  at start (ruled 2026-12-10 in T47).
- **The double does:** both are Python `int` counts of milliseconds, with the named
  constants `MILLISECOND`, `SECOND`, `MINUTE` and `HOUR` in `model.py`. Arithmetic is
  exact, so `expires_at = at + ttl` never rounds. The fake clock starts at 0 by default,
  while `Snapshot.latest` starts at `None` (strictly before any integer clock reading, so
  even negative test readings are not held back, whereas Rust uses `Timestamp::default()` = `0`
  since `SystemTime` is non-negative from the Unix epoch). The constructor reads no clock.
  `Config(...)` and `start.START` enforce the whole milliseconds on the three TTLs: one
  that is not an `int`, or is a `bool`, is refused with `ConfigRefused` and never
  converted (ruled 2026-12-15 in `tickets/T78-config-whole-numbers.md`; N09).
- **Answered (2026-12-07 and 2026-12-08), under finding 13, by decision 0026 (`tickets/T55-land-clock-model.md`):**
  `queue.latest` never decreases and timestamps may repeat (`<=` everywhere, and
  `TickAppliesInOrder` orders ties on `expires_at`); milliseconds stays each
  implementation's choice. Closed.

### N03: a rank is a signed 64-bit integer, a position unbounded

- **Ticket:** PD01.
- **Concerns:** `Record.rank`, `Record.held_rank`, the ranks of `SupersededRecord` and
  `DeadLetter`, and the Publish rules' comparisons `rank > record.rank` and
  `rank < record.rank`.
- **The specification said, until the ruling below:** a rank was an `Integer`, with no
  bound stated. It now defines `valid_rank(rank)` as a signed 64-bit integer (`-2^63` to
  `2^63 - 1`, `-9223372036854775808` to `9223372036854775807`), requires `valid_rank(rank)`
  first on all five `Publish` rules, holds `RecordRankInRange`, `HeldRankInRange`,
  `SupersededRankInRange` and `DeadLetterRankInRange`, and refuses an out-of-range publish
  first as `RankOutOfRange` (`PublishRefusals`). Positions stay unbounded.
- **The double does:** `model.valid_rank` enforces `-2**63 <= rank <= 2**63 - 1` on every
  Publish guard and on the four rank-in-range invariants; out-of-range publishes raise
  `RankOutOfRange` and leave the state and clock alone (S112). Positions stay unbounded
  `int`.
- **Question (answered, for ranks):** should the specification bound a rank? Until the
  ruling, an implementation with a fixed-width integer refused or wrapped a rank the
  double accepted.
- **Ruling (2026-11-24; T44 ruled 2026-12-05; decision 0025), applied (2026-12-10):**
  under finding 13, `tickets/T44-rank-width-research.md` researched the width, the
  maintainer ruled on 2026-12-05 to bound ranks to signed 64-bit integers, and
  `tickets/T48-bound-rank-to-signed-64-bit.md` landed it in the specification, the Quint
  model, the Rust crates and the double. N03's position note is outside that ruling and
  stays open.

### N05: a lease has an id, which the specification declares

- **Ticket:** PD01.
- **Concerns:** the `Lease` entity, and the `lease` that `Ack`, `Nack`, `Renew` and
  `Release` carry.
- **The specification said, until the ruling below:** `Lease` had `pocket`, `consumer`,
  `status`, `granted_at`, `expires_at` and `ended_at`. Actions named their lease as an
  entity, and the `ActionsNameTheirLease` guarantee said an action naming an ended lease
  is rejected rather than landing on a successor lease over the same pocket.
- **The double does:** `Lease.id` is now the specification's field, an `int` (`Integer`
  in the specification) holding a rising 128-bit RFC 9562 version 7 UUID drawn from the
  injected `LeaseIds` source (`SequentialLeaseIds` in tests, zero-seeded layout L4 with
  no random draw). `Queue` keeps `last_lease_id` from `0` (on `Snapshot.last_lease_id`),
  hands `(at, last_lease_id)` (where `at = max(now, queue.latest)`) to `LeaseIds.next_id`,
  and rejects any id that is not strictly above `last_lease_id` or not version 7 / variant
  `0b10` as a `Defect`.
- **Question (answered):** should the specification declare a lease's identity, since a
  caller has to be able to name one lease apart from a successor with the same pocket and
  consumer?
- **Ruling (2026-11-24; decision 0025 ruled 2026-12-07, 2026-12-09 and 2026-12-10), applied (2026-12-10):** under finding 3 and decision 0025, yes.
  `tickets/T50-lease-id.md` added `Lease.id: Integer`, `Queue.last_lease_id: Integer`,
  `new_lease_id(at, queue.last_lease_id)`, `UniqueLeaseId`, `LeaseIdsBelowLast`,
  `LeaseIdsNeverReused`, and `lease.id` on `Consuming` to the specification, the Quint
  model, the Rust crates and the double. The `impl-choice` and "the double's" labels on
  comments citing N05 for the id are gone.

### N11: the equal-rank publish is the Publish table's refusal, `EqualRank`

- **Ticket:** PD01.
- **Concerns:** the Publish comment, `@guarantee PublishRefusals` on `Publishing`, and
  scenarios S017, S025, S082, S083, S098 and S116.
- **The specification then said (before `T48` and `T52`):**
  - five rules shared the trigger, with disjoint guards;
  - an equal rank matched none of them, and was "rejected" with no refusal name.
- **The specification now says (since `T48`, `T52` and `T60`):**
  - `@guarantee PublishRefusals` on `Publishing` orders the three publish refusals:
    `RankOutOfRange` first (`T48`), then `InvalidRecordName` (`T60`, decision 0030) when
    `valid_record_name(pocket_key, record_key)` fails, then `EqualRank` (`T52`) when
    `rank = record.rank`, whatever the payload;
  - a refusal tells the caller its name and the arguments that identify what it refused,
    and nothing else (never the payload).
- **The double does:**
  - The Publish table's answer when no guard holds is `RankOutOfRange` when
    `valid_rank(rank)` fails (`T48`), `InvalidRecordName` when
    `valid_record_name(pocket_key, record_key)` fails (`T60`, carrying `(pocket_key,
    record_key)`), and `EqualRank` otherwise (`T52`; formerly `EqualRankRefused`),
    carrying `(pocket_key, record_key, rank)` and not the payload.
    Each changes nothing, reads no clock and leaves the payload unread.
  - Once all five rows exist, an out-of-range rank, an invalid record name and a publish
    at the stored rank are the only inputs no guard holds for, as the tree below shows.
  - Until PD04 landed `DeferBehindHeldVersion`, a higher rank published onto a held record
    with nothing deferred would also have reached that refusal.
  - A test checks the claimed disjointness over every state PD01 reaches: at most one
    guard holds, and it is the expected rule.

```mermaid
flowchart TD
    p["Publish(queue, pocket_key, record_key, rank, payload)"] --> q0{"valid_rank(rank)?"}
    q0 -- no --> oor(["RankOutOfRange<br/>no guard holds: refused,<br/>changes nothing, payload unread"])
    q0 -- yes --> qn{"valid_record_name(<br/>pocket_key, record_key)?"}
    qn -- no --> irn(["InvalidRecordName<br/>no guard holds: refused,<br/>changes nothing, payload unread"])
    qn -- yes --> q1{"Pocket{key: pocket_key}<br/>exists?"}
    q1 -- no --> a["PublishIntoNewPocket"]
    q1 -- yes --> q2{"Record{pocket, key: record_key}<br/>exists?"}
    q2 -- no --> b["PublishNewKey"]
    q2 -- yes --> q3{"rank against<br/>record.rank"}
    q3 -- "higher" --> q4{"record queued, or held<br/>with a version deferred?"}
    q4 -- yes --> c["Supersede"]
    q4 -- "no: held,<br/>nothing deferred" --> d["DeferBehindHeldVersion"]
    q3 -- "lower" --> e["DropStalePublish"]
    q3 -- "equal" --> f(["EqualRank<br/>no guard holds: refused,<br/>changes nothing, payload unread"])
```

- **Question (answered):** none on the behaviour, which open question 1's closure
  decided. Until `T52`, the refusal's name (`EqualRankRefused`) was the double's.
- **Ruling (2026-11-24):** under finding 5, the specification is to name its refusals.
  `tickets/T43-caller-contract.md` put the names to the maintainer.
- **Ruling (2026-12-07 and 2026-12-10), applied (2026-12-12, `tickets/T52-refusals.md`, decision 0025; amended 2026-12-15, `tickets/T60-record-names-and-put-route.md`, decision 0030):**
  `PublishRefusals` names `RankOutOfRange` (`T48`), then `InvalidRecordName` (`T60`,
  carrying `pocket_key` and `record_key`), then `EqualRank` (`T52`, carrying `pocket_key`,
  `record_key` and `rank`), with identifying arguments only (T51 step 3 Q3 and Q9).
  Closed.

### N15: a pull draws a lease id only when it creates a lease

- **Ticket:** PD02.
- **Concerns:** `PullClaimsFrontPocket`'s `new_lease_id(at, queue.last_lease_id)` and
  `Lease.created`, and N05's lease id.
- **The specification says:** `Lease.id` is the specification's (N05). Only
  `PullClaimsFrontPocket` calls `new_lease_id(at, queue.last_lease_id)` (where
  `at = max(now, queue.latest)`) and creates a lease.
- **The double does:**
  - The lease-id source is called only in `PullClaimsFrontPocket`'s effect, which runs
    only once dispatch has chosen that row, so only a pull that creates a lease draws an
    id.
  - `Outcome.draw_lease_id(at)` hands `(at, last_lease_id)` (where `at` is the claim's
    held time `max(now, queue.latest)`, its `granted_at`) to `LeaseIds.next_id`, checks
    `lease_id > last_lease_id` and `is_uuid_v7(lease_id)` (raising `Defect` on a broken
    source or out-of-range/exhausted boundary), and records `last_lease_id` on the working
    copy, so an uncommitted outcome leaves `last_lease_id` and `latest` unchanged (closing
    PD01's open point).
  - Every other path draws none, as the flowchart below shows.
  - The tests count draws (S027, S033, S036, and S094's first pull by an id never sent
    before) and assert the UUIDv7 properties (S027, S028, S104 to S107).

```mermaid
flowchart LR
    pull["Queue.pull,<br/>by any consumer id (N18)"] --> t{"which Pull row<br/>holds?"}
    t --> w["PullWithinLease"]
    t --> c["PullClaimsFrontPocket"]
    t --> n["PullFindsNoPocket:<br/>NoPocketAvailable"]
    t --> z["PullClaimsNothing:<br/>NothingClaimed"]
    t -- "none: hand-built<br/>state only (N14)" --> r(["PullRefused"])
    c ==> draw[["draws a lease id:<br/>outcome.draw_lease_id(at)"]]
    w & n & z & r -.- nodraw["draws none"]
```

Until decision 0027 the figure began with a gate, "consumer joined?", whose "no" was
`UnknownConsumer` and drew none either.

- **Question (answered):** as N05.
- **Ruling (2026-11-24; decision 0025 ruled 2026-12-07, 2026-12-09 and 2026-12-10), applied (2026-12-10):** under finding 3 and decision 0025,
  `tickets/T50-lease-id.md` specified `new_lease_id(at, queue.last_lease_id)` and
  updated both the Rust crates (`LeaseIds::next(at, last)`) and the double
  (`LeaseIds.next_id(at, last)`).

### N17: S019's large ranks are the signed 64-bit extremes, the double's too

- **Ticket:** PD02.
- **Concerns:** `Record.rank`, N03, and scenarios S019 and S112.
- **The specification said, until the ruling below:** a rank was an unbounded `Integer`.
  It now bounds ranks via `valid_rank(rank)` to signed 64-bit integers (`-2^63` to
  `2^63 - 1`), so S019's values are the specification's own extremes.
- **The double does:**
  - It ports S019 with the signed 64-bit extremes, `MIN_RANK` (`-(2**63)`),
    `MIN_RANK + 1`, `MAX_RANK - 1` and `MAX_RANK` (`2**63 - 1`), and asserts every
    supersede, the stale publish, and the pull handing out `MAX_RANK`.
  - It refuses `MIN_RANK - 1` and `MAX_RANK + 1` with `RankOutOfRange` on fresh pockets,
    existing pockets, queued records, held records and parked pockets, leaving the state
    and clock unchanged (S112).
- **Question (answered):** as N03: should the specification bound a rank, so that S019's
  values become the boundary for every implementation?
- **Ruling (2026-11-24; T44 ruled 2026-12-05; decision 0025), applied (2026-12-10):** as N03. Closed.

### N19: a pull whose limit is not positive claims no pocket without a lease

- **Ticket:** PD02 (applied in `tickets/T46-no-claim-without-records.md`).
- **Concerns:** `PullClaimsFrontPocket`, `PullFindsNoPocket`, `PullClaimsNothing`, the
  `OldestFirst` guarantee, the `PullBatchPositive` comment, and scenarios S031, S032,
  S110 and S111.
- **The specification says:** `PullClaimsFrontPocket` and `PullFindsNoPocket` both
  require `limit >= 1`, and `PullClaimsNothing` answers `NothingClaimed(consumer)` for
  any pull with `limit < 1` by a consumer with no active lease, whether or not a pocket
  is queued, reading no clock and drawing no lease id. Inside a held lease,
  `PullWithinLease` still yields an empty batch and extends the lease, and `OldestFirst`
  states both cases.
- **The double does:**
  - A pull with limit 0 or below, by a consumer with no lease, matches
    `PullClaimsNothing` and answers `NothingClaimed(consumer)`. It creates no lease,
    draws no lease id, reads no clock and leaves every pocket unchanged, so another
    consumer's pull with a positive limit claims the queued pocket.
  - Inside a held lease, a pull with limit 0, -1 or `-(2**63)` matches
    `PullWithinLease`, extends the lease to `at + lease_ttl` and answers an empty batch
    naming that lease (S111).

```mermaid
sequenceDiagram
    participant c1 as consumer c1
    participant Q as Queue
    participant c2 as consumer c2
    Note over c1,c2: neither holds a lease,<br/>and p is the only queued pocket
    c1->>Q: pull(c1, limit=0)
    Note over Q: PullClaimsNothing: no lease,<br/>no clock read, no id drawn,<br/>p stays queued
    Q-->>c1: NothingClaimed(c1)
    c2->>Q: pull(c2, limit=5)
    Note over Q: PullClaimsFrontPocket: a lease on p,<br/>p leased and oldest records held
    Q-->>c2: Batch of p's oldest records
```

- **Question (answered):** is a claim that hands nothing intended? When this note was
  written, `PullClaimsFrontPocket` had no `requires` on `limit`, so a consumer probing
  with `limit = 0` claimed the front pocket with an empty batch and took it away from
  every other consumer until its lease ended.
- **Ruling (2026-11-24; decision 0025 ruled 2026-12-07; T46 stops answered 2026-12-10), applied (2026-12-10):**
  under finding 11 and decision 0025, a claim that hands nothing is not intended.
  `PullClaimsFrontPocket` and `PullFindsNoPocket` gained `requires: limit >= 1`, and
  `PullClaimsNothing` answers `NothingClaimed(consumer)` (HTTP 200
  `{"outcome": "nothing_claimed"}`) whether or not a pocket is queued. Inside a held
  lease, a pull with a limit below 1 still extends the lease with an empty batch.
  `tickets/T46-no-claim-without-records.md` landed it across the specification, the Quint
  model, the Rust crates, loadgen and the double, updating S031 and S032 and adding S110
  and S111.

### N20: Renew's refusals are `LeaseNotActive` and `LeaseNotYours`, and an unknown lease id meets `LeaseNotActive`

- **Ticket:** PD02.
- **Concerns:** the `Renew` rule, `ActionsNameTheirLease`, `LeaseActionRefusals`, and
  scenarios S052, S070, S097 and S115.
- **The specification then said (before `T52`):** `Renew` bound `lease: Lease` directly
  and required `lease.status = active` and `lease.consumer = consumer`. Neither the rule,
  the `Consuming` surface nor `ActionsNameTheirLease` named the rejection, and no catalog
  row covered a lease id that was never issued.
- **The specification now says (since `T52`):** `Renew(queue, consumer, lease_id)` binds
  `let lease = Lease{id: lease_id}` and requires `exists lease`, `lease.status = active`
  and `lease.consumer = consumer`, while `Consuming` provides `Renew` with `lease_id`
  outside any loop. `@guarantee LeaseActionRefusals` orders `LeaseNotActive` (when no
  active lease has `lease_id`, whether ended or never issued) before `LeaseNotYours`
  (when another consumer holds that active lease).
- **The double does:**
  - Until `T52`, the Renew table raised one `LeaseFenced` for any lease check failure,
    and PD02's untagged renew test pinned a never-issued id against it.
  - Since `T52`, the Renew table refuses in `LeaseActionRefusals` order: `LeaseNotActive`
    when no active lease has `lease_id` (covering an ended lease and an id never issued
    alike, without depending on telling them apart) and `LeaseNotYours` when another
    consumer holds it, each carrying `(action, consumer_id, lease_id)`. Ack, nack and
    release share the same two lease refusals (N21).
  - A consumer id never sent before holds no lease, so its renew is judged by the lease
    it names: `LeaseNotActive` for a non-active or never-issued id, `LeaseNotYours` for
    another id's active lease (S097, N18). When this note was written an unknown consumer
    was refused before the outcome and an unknown lease id was not, because a lease id,
    unlike a consumer id, was the double's own (N05).
  - PD02 tests the guard in full on a hand-built state; catalog row `S115` now pins an id
    never issued across ack, nack, renew and release in the library, over HTTP and in the
    double (replacing PD02's earlier untagged renew test), beside S052 and S070.

The refusal order of a mark, which shares `LeaseNotActive` and `LeaseNotYours`, is drawn under [N21](#n21-the-refusals-of-a-mark-follow-leaseactionrefusals-leasenotactive-leasenotyours-recordnotheld-markconflict).

- **Question (answered):** none on the behaviour. Until `T52`, the refusal's name was the
  double's, and whether an unknown lease was a distinct refusal was left to PD03.
- **Ruling (2026-11-24):** under finding 5, the specification is to name its refusals;
  whether a lease that is not active and a lease that is another consumer's are one
  refusal or two was put to the maintainer by `tickets/T43-caller-contract.md`. Under
  finding 3 an implementation may forget an ended lease, so an id never issued and an
  ended one are refused alike.
- **Ruling (2026-12-07, 2026-12-10 and 2026-12-12), applied (`tickets/T52-refusals.md`, decision 0025):**
  `LeaseActionRefusals` names `LeaseNotActive` (covering an ended lease and an id never
  issued alike) before `LeaseNotYours`, and `S115` pins an id never issued across all
  four lease actions. Closed.

### N25: one lease end sends `Freed` smallest held position first

- **Ticket:** PD03.
- **Concerns:** the `Freed(lease, record_key, ended_at)` event, the five rules that end a
  lease (`for record in pocket.held_records: Freed(...)`), and the Lease end comment.
- **The specification said, until the ruling below:** the ending rule sends one `Freed` per held record. A set has
  no order, and `Freed` names the lease as an entity.
- **The double does:**
  - `lease_end.end_lease` sends `Freed` in order of the held records' positions, smallest
    first. The order decides the order of the dead letters, and in PD04 of the superseded
    records, that one end creates. PD04's S091 pins that order, as `impl-choice` until the
    ruling below.
  - `Freed.lease` is the lease's id (N05, N06). Each row reads the ended lease from the
    state, for its pocket and consumer.
  - With nothing deferred no scenario can tell the order: S047's and S086's ends create
    one dead letter each. A hand-built test pins it (`test_lease_end.py`).

The figure under [N34](#n34-one-tick-lapses-in-expires_at-order-then-decays-in-queue-order) draws this order beside one tick's.

- **Question:** should the specification order the entries one lease end creates, or say
  that their order is not observable?
- **Ruling (2026-11-24):** under finding 7, the specification orders them: one lease end
  sends `Freed` smallest held position first. The Lease end comment and the
  `HeldRecordsOldestFirst` guarantee state it, and the double already did it.

### N27: an idle or parked pocket has no position

- **Ticket:** PD03.
- **Concerns:** `ReleaseIdlesEmptyPocket`, `ReviveIdlePocket`, the Pocket comment ("Queued
  pockets are ordered by position"), `UniquePocketPosition`, `PocketPositionsBelowNext`
  and scenario S055.
- **The specification says:** `position` is an `Integer when status = queued | leased`.
  `ReleaseIdlesEmptyPocket`, `LeaseExpiryIdlesEmptyPocket` and `LeaseExpiryParksPocket`
  ensure `position = null`, and `ReviveIdlePocket` and `ReviveParkedPocket` give a revived
  pocket a fresh one. Only queued pockets are in the pocket order. When this note was
  written, `position` was unconditional and those three rules left it alone.
- **The double does:** the rules that idle or park a pocket clear its position, and the
  release allots none (S055 asserts both for an idle pocket, S062 and S092 the absence
  for a parked one). Both position invariants read the queued and leased pockets only.
  Until decision 0023 an idle or parked pocket kept a stale position that no rule read.

```mermaid
flowchart TD
    q["queued at position p<br/>(in the pocket order)"] -- "a pull claims it" --> l["leased, position p"]
    l -- "LeaseExpiryKeepsPocketAtFront:<br/>position kept" --> q
    l -- "ReleaseIdlesEmptyPocket,<br/>LeaseExpiryIdlesEmptyPocket:<br/>position = null" --> i["idle, no position"]
    l -- "LeaseExpiryParksPocket:<br/>position = null" --> k["parked, no position"]
    i -- "ReviveIdlePocket:<br/>a fresh next_position" --> q2["queued at position p′"]
    k -- "ReviveParkedPocket:<br/>a fresh next_position" --> q2
```

- **Question (answered):** does an idle pocket's position mean anything? If not, the
  specification might say so, so that no reader orders idle pockets by it.
- **Ruling (2026-11-24):** under finding 12, not ruled as asked. The maintainer asks
  whether `position` belongs on the Pocket at all or is the Queue's concern, and
  `tickets/T40-pocket-order-model.md` explores it. If it stays on the Pocket, the leaning
  is to make it optional and null while the pocket is idle.
- **Ruling (2026-12-05 and 2026-12-06), applied:** decision 0023 keeps `position` on the
  Pocket and clears it while the pocket is idle or parked.
  `tickets/T49-pocket-position-when-active.md` applied it.

### N30: a deferred version shed by a later publish takes the publish's `now`

- **Ticket:** PD04.
- **Concerns:** `Supersede`'s held branch, `SupersedeUnsettledHeldVersion`, the Lease end
  comment ("a superseded record made here has shed_at at the lease's end"), and
  scenarios S045, S082 and S091.
- **The specification says:**
  - `Supersede` sheds the loser with `shed_at: now` and `expires_at: now +
    config.superseded_ttl`, whether the record is queued or held with a version
    deferred.
  - `SupersedeUnsettledHeldVersion` sheds the held version with `shed_at: ended_at`.
- **The double does:**
  - A deferred version that a still higher rank supersedes is shed with the publish's
    `now` (S045, S082). It is the time the publish is processed, not the lease's time:
    the lease has not ended, and the rule reads no lease.
  - A held version shed at the lease's end takes `ended_at` from `Freed` (S091, and
    hand-built tests in `test_lease_end.py` whose `now` differs from `ended_at`).
  - So the entries of one key's superseded versions can carry stamps from two clocks
    in the same lease, the publish's and the end's. Through `Queue` they coincide only
    when the publish and the end are processed at the same instant.

![A held key: v1 is held; v3 is published at 10 ms and deferred; v5 is published at 20 ms and Supersede sheds v3 with shed_at 20 ms; v1 is shed only when the lease ends, with shed_at its ended_at. The superseded queue holds v3 before v1, though v1 has the lowest rank. A queued key at rank 10: stale publishes of 5, 3 and 4 are shed by DropStalePublish as they arrive, in the order 5, 3, 4, not by rank.](diagrams/shed-order.svg)

- **Question:** none on the stamps, which the rules state. One consequence may be worth
  stating. While one record of a key stays queued, the entries `Supersede` sheds for it,
  with reason `superseded`, are ordered by rank as well as by `shed_at`, since each
  publish it accepts outranks the last. The stale entries `DropStalePublish` sheds follow
  no rank order: with the record queued at rank 10, publishes of 5, 3 and 4 are shed in
  that order. For a held key even the `superseded` entries need not be ordered by rank.
  With `v1` held, `v3` deferred at 10 ms and `v5` published at 20 ms, `v3` is shed at
  20 ms, but `v1`, the lowest rank, is shed only when the lease ends, later. Is that
  intended, and should a reader of the superseded queue be told that `shed_at` does not
  order a key's versions?
- **Ruling (2026-11-24):** under finding 8, yes. A comment on `entity SupersededRecord`
  says that `shed_at` is the time the version was shed and does not order a key's
  versions, and that `rank` does. `tickets/T39-decide-q2-q6.md` carries the same line for
  the operator listing.

### N33: `tick()` is the double's only clock, and it reports what it did

- **Ticket:** PD05.
- **Concerns:** `Tick(queue)`, `TickMovesTimeOn`, `Timekeeping`, the three clock triggers
  (`LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`), `TimeNeverDecreases`,
  `TickDrains`, `TickReportsLeasesAndCounts`, N28, and scenarios S006, S058, S059, S065,
  S073, S074, S101, S102 and S103.
- **The specification says:** `Timekeeping` provides `Tick(queue)`. Each tick holds
  `at = max(now, queue.latest)` once, advances `queue.latest` to `at` even when nothing
  is due (`TickMovesTimeOn`), drains all due lapses then all due decays at `at`
  (`TickDrains`), and reports the lapsed leases in lapse order and the counts of
  removed superseded records and dead letters (`TickReportsLeasesAndCounts`).
- **The double does:**
  - It has no background time. A lease lapses and an entry decays only in `Queue.tick()`.
    Tests move the fake clock and call it.
  - `tick()` reads the injected clock once (`FakeClock.reads` rising by 1), computes
    `at = max(reading, latest)`, dispatches `Tick()` -> `TickMovesTimeOn`, and passes
    that one `at` to `due_lapses`, `due_superseded`, `due_dead_letters`, and every
    outcome of the tick.
  - Each due lapse is its own outcome: `LeaseLapses`, the expiry rule that answers its
    `LeaseLapsed(lease, at)`, and every `Freed`, checked once. Each due decay is its own
    outcome, checked once. A test counts the checker's calls (`4` for `TickMovesTimeOn`,
    two lapses and one decay).
  - An action never lapses a lease, so an action after `expires_at` but before the tick
    succeeds (branch A, decision 0019, S066 and S067).
  - `tick()` answers a `TickReport`: `lapsed` (the leases it lapsed in lapse order, as
    the state keeps them once ended) and `decayed_superseded` and `decayed_dead_letters`
    as counts, matching `TickReportsLeasesAndCounts` and the Rust.
- **Answered (2026-12-07 and 2026-12-08), under findings 2, 9 and 10, by decision 0026 (`tickets/T55-land-clock-model.md`):**
  `Tick()`, `TickMovesTimeOn`, `TimeNeverDecreases`, `TickDrains` and
  `TickReportsLeasesAndCounts` specify this contract in the specification. Closed.

### N34: one tick lapses in `expires_at` order, then decays in queue order

- **Ticket:** PD05.
- **Concerns:** `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`,
  `TickAppliesInOrder`, N25 and N29.
- **The specification says:** `TickAppliesInOrder` orders one tick: due lapses first,
  smallest `expires_at` first and ties in grant order (creating their entries lapse by
  lapse, each lapse smallest held position first per `HeldRecordsOldestFirst`); then due
  superseded records, then due dead letters, each smallest `expires_at` first and ties in
  creation order.
- **The double does:**
  - It applies `TickMovesTimeOn`, then the lapses (`expiry.due_lapses`, sorting by
    `expires_at` with Python's stable sort so ties follow grant order), then the
    superseded records (`decay.due_superseded`), then the dead letters
    (`decay.due_dead_letters`), each sorted by `expires_at` with stable tie-breaking to
    creation order (pinned on hand-built snapshots because fixed TTLs and non-decreasing
    `at` keep creation order aligned in reachable `Queue` runs). The README's
    [`tick()` flowchart](README.md#what-stands-in-for-time-and-for-the-implementation)
    draws the whole tick.
  - No expiry rule allots a position, and each active lease has its own pocket.
    When both lapses succeed, their order fixes `TickReport.lapsed` and the shed entry
    order while the pockets and live records end in the same state. If an outcome fails,
    the double keeps the earlier committed outcomes.

![Two orders, both stated by the specification. One lease end (N25, N29), stated by HeldRecordsOldestFirst since 2026-11-24: end_lease sends Freed for the held records smallest position first, so any entries that one end creates are added to the shed queues in that order; in S091 the superseded queue gains z then b, and the dead letters y then a, the reverse of key order. One tick (N34), stated by TickAppliesInOrder since 2026-12-08: the due lapses run smallest expires_at first, equal ones in the order the leases were granted; then each due superseded record, smallest expires_at first and ties in creation order; then each due dead letter, smallest expires_at first and ties in creation order; TickMovesTimeOn and each lapse and each decay is its own checked outcome.](diagrams/ordering.svg)

- **Answered (2026-12-07 and 2026-12-08), under finding 7, by decision 0026 (`tickets/T55-land-clock-model.md`):**
  investigated in `tickets/T41-tick-order-investigation.md`, ruled on 2026-12-08 and landed
  as `TickAppliesInOrder` (`expiry.py`, `decay.py`, S103). [Tick order](../docs/explanation/tick-order.md)
  gives the worked examples. Closed.

### N36: only a publish revives a parked pocket (open question 7, closed)

- **Ticket:** PD05.
- **Concerns:** `ReviveParkedPocket`, the closed open question 7 ("Can anything other
  than a publish revive a parked pocket, such as an operator action or a cooldown?"), the
  comments above `PublishNewKey` and `ReviveIdlePocket`, and scenarios S024, S025, S026 and S092.
- **The specification says:** `ReviveParkedPocket` answers `PocketTouched`, which only
  `PublishNewKey`, `Supersede` and `DeferBehindHeldVersion` emit. `DropStalePublish` emits
  `Published(pocket_key, record_key, PublishOutcome.stale)` and no `PocketTouched`; a
  publish at the stored rank is refused (`EqualRank`, `PublishRefusals`) and emits
  nothing.
- **The double does:**
  - `ReviveParkedPocket` is the second row of the `PocketTouched` table, beside
    `ReviveIdlePocket`, and nothing else emits `PocketTouched`.
  - S026 pins it. Time, ticks, and
    another pocket's lease, publish and release leave a parked pocket parked with its
    count. S025 and S092 show that a refused equal-rank publish and a stale publish do
    the same.
  - The double adds no cooldown and no operator action, and the specification now
    rules both out.

```mermaid
flowchart LR
    nk["PublishNewKey"] --> pt(["PocketTouched"])
    sup["Supersede"] --> pt
    def["DeferBehindHeldVersion"] --> pt
    pt --> ri["ReviveIdlePocket"]
    pt --> rp["ReviveParkedPocket"]
    stale["DropStalePublish"] -. "emits Published(stale),<br/>no PocketTouched" .-> x["parked pocket<br/>stays parked"]
    eq["EqualRank"] -. "refused,<br/>emits nothing" .-> x
    other["time, ticks, and another<br/>pocket's lease, publish<br/>or release (S026)"] -.-> x
```

- **Question:** none. The maintainer closed open question 7 on 2026-11-23: only a
  publish revives a parked pocket, with no operator action and no cooldown. S026 lost
  its `oq:7` label and its test is unchanged.

## The `impl-choice` rows

A catalog row the double ports although it asserts more than the specification states.
Each such test carries the `impl-choice` label and names its note. N23 and N29 were two
of them until 2026-11-24, when the maintainer's ruling on finding 7 made their orders the
specification's. They keep their place here and their tests lose the label. N10, N18 and
N22 were three more, each for a refusal of an id that never joined. T45 landed the
ruling on finding 4, the refusals are gone, and no test or note labels one `impl-choice`
any longer. N04, N09 and N16 were the last three catalog-row notes here until T47 landed
`StartDeployment`, `ConfigRefused` and `next_position: 0`: S005, S011, S012, S014, S015,
S016 and S022 lost the `impl-choice` label and the three notes keep their place here
(leaving only the two hand-built unreachable-refusal tests under N14 and N26 carrying
`impl-choice`).

### N04: the queue's first position is 0

- **Ticket:** PD01.
- **Concerns:** `Queue.next_position`, `StartDeployment`, and the `Position` vocabulary
  entry; scenarios S011, S014 and S016.
- **The specification said, until the ruling below:** every rule that allots a position
  takes `next_position` and advances it, and the invariants keep every position below it.
  It declared `given { queue: Queue }` and gave no initial value.
- **The specification says:** `StartDeployment` creates the `Queue` with
  `next_position: 0` (the fresh-start value; restoring counters and making leases and
  other state durable across restarts belongs to the future write-ahead log ticket).
- **The double does:** `StartDeployment` (`start.START`) initializes a new queue's
  `next_position` to 0, so the first pocket takes position 0 and its first record
  position 1. S011, S014 and S016 assert those exact positions from the specification and
  no longer carry `impl-choice`.
- **Question (answered):** is the starting value meant to be unspecified? Only order and
  uniqueness are observable through the rules, so any start satisfies them.
- **Ruling (2026-11-24), applied (2026-12-11):** under finding 13, `tickets/T47-start-rule-and-config-bounds.md`
  settled the fresh-start first position at `0` in `StartDeployment` (with the recovery
  and durability note beside the rule). S011, S014 and S016 lose `impl-choice`.

### N09: a config that breaks a bound is refused at start with `ConfigRefused`

- **Ticket:** PD01.
- **Concerns:** `StartDeployment`, `surface Deployment` (`StartRefusals`),
  `ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`,
  `SupersededTtlNonNegative` and `DeadLetterTtlNonNegative`; scenarios S003, S004, S005,
  S113 and S114.
- **The specification said, until the ruling below:** the comments above these invariants
  said "the model is defined for" `max_consecutive_expiries >= 1`, `max_pull_batch >= 1`
  and non-negative TTLs, and did not say what happened to a deployment configured outside
  that range.
- **The specification says:** `StartDeployment` on `surface Deployment` (no `facing`)
  requires `Queues.count = 0` and then the five config bounds in declared order before
  creating `Queue(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)`,
  and answers nothing. `StartRefusals` refuses a broken config with `ConfigRefused`,
  listing every broken bound in declared order and creating no `Queue`. The five config
  invariants stay, scoped `Queues.count > 0 implies`.
- **The double does:**
  - `Config(...)` and `start.START` (`StartDeployment`) share `broken_bounds` and raise
    `ConfigRefused` naming every broken bound in declared order, so no queue is made from
    an invalid config. `Queue(...)` dispatches `start.START` without reading the clock or
    drawing a lease id, and checks the 48 invariants on the initial snapshot.
  - Each of the five fields must hold a whole number, an `int` that is not a `bool`
    (`is_whole_int` in `model.py`). Any other value breaks its field's bound, with no
    conversion: a fraction, an integral float such as `2.0`, `True`, `inf`, `nan`, `None`,
    `"5"` or a `timedelta`. `ConfigRefused.invariants` holds only the broken bounds' names,
    and the message then names each such field and its value too (its `repr`, or its type
    when `repr` raises), such as
    `the config breaks PullBatchPositive (max_pull_batch is 1.5, not a whole number)`.
    When every value is a whole number the message names the bounds alone.
  - The message therefore says more than `StartRefusals`, which lists the broken bounds
    only. The field and the value are arguments that identify what was refused, which a
    refusal may tell its caller under the 2026-12-12 row of the rulings table (T52).
  - The invariant checker applies the same rule to a hand-built snapshot's `ConfigValues`,
    which takes any value. `ExpiriesWithinLimit` compares no pocket with a limit that is
    not a whole number, because `ExpiryLimitPositive` already reports that config.
  - The boundary values, 1 for the two limits and 0 for each TTL, are admitted together
    and individually (S113).
  - Because no queue exists before a refused start, the config refusal tests assert the
    refusal and its bound list (`ConfigRefused.invariants`) and that the boundary value
    starts a queue (plus `start.START` creating no queue on refusal).
  - S005 is no longer `impl-choice`: on 2026-12-11 the maintainer ruled that the Rust
    library excludes negative TTLs by type (`Duration` / `u32` `compile_fail` doctests)
    while the service CLI and the double refuse them at start with `ConfigRefused`.
- **Question (answered):** is "refused at configuration" the intended reading of "the
  model is defined for", or should the specification state the refusal itself?
- **Ruling (2026-11-24), applied (2026-12-11):** under finding 14,
  `tickets/T47-start-rule-and-config-bounds.md` landed `StartDeployment`, `Deployment`,
  `ConfigRefused` (`ConfigError::ConfigRefused(ConfigViolations)` in `libpachinko`,
  signed spec-flag parsing in `pachinko`, and `start.START` in the double) and settled
  S005 (by type in the Rust library, `ConfigRefused` in the CLI and double). S005 loses
  `impl-choice`.
- **Ruling (2026-12-15), applied:** `tickets/T78-config-whole-numbers.md` answered item B1
  of T47's late review, in which `Config(max_pull_batch=1.5)` was admitted and a later pull
  raised `TypeError`. The maintainer ruled that a value that is not a whole number is
  refused on all five fields, that `bool` and integral floats are refused too, that the
  refusal names the bound and the value, and that the checker applies the same rule. The
  specification does not change: it types the two limits `Integer`, and the TTLs
  `Duration`, whose resolution each implementation chooses (N01).

### N10: a publish names no publisher

- **Ticket:** PD01.
- **Concerns:** the `Publish` trigger and the `Publishing` surface. When this note was
  written: the `Publish(publisher, …)` trigger, the surface's
  `facing publisher: Publisher`, and `PublisherJoins`.
- **The specification said, until the ruling below:** `Publish` took a `Publisher`
  entity, and only `PublisherJoins` created one. No rule's guard read the publisher, and
  nothing said what a publish naming an id that never joined did.
- **The specification says:** `Publish(queue, pocket_key, record_key, rank, payload)` takes no
  publisher. There is no `Publisher` entity and no join, and the `Publishing` surface has
  no `facing` clause.
- **The double did, until then:**
  - `Queue.publish` took a publisher id and raised `UnknownPublisher` when no publisher
    with that id had joined, before the outcome started.
  - The reading was that such a trigger could not be formed, since there was no
    `Publisher` to pass it.
  - That was `impl-choice`, because the specification stated no such refusal. The Rust
    had the same refusal, `PublishError::UnknownPublisher`, in a test the catalog did
    not list.
- **The double does:**
  - `Queue.publish(pocket_key, record_key, rank, payload)` takes no publisher and hands
    its trigger straight to the Publish table.
  - `UnknownPublisher` and its test are gone, so nothing under this note is
    `impl-choice`.
  - No `Queue` method refuses anything before its outcome starts, as the figure below
    shows for every method it names.

```mermaid
flowchart LR
    pub["Queue.publish<br/>(no publisher)"] --> apply["the outcome starts:<br/>the trigger's table decides"]
    pull["Queue.pull<br/>(any consumer id)"] --> apply
    act["Queue.renew, ack,<br/>nack, release<br/>(any consumer id)"] --> apply
    apply -- "a pull by an id<br/>with no active lease" --> claim["PullClaimsFrontPocket,<br/>PullFindsNoPocket or<br/>PullClaimsNothing (N18)"]
    apply -- "a lease action naming a lease<br/>that is not active or not the id's" --> fenced(["LeaseNotActive or<br/>LeaseNotYours (N18, N22)"])
    view["Queue.lease_view<br/>(any consumer id)"] --> read["a read of the committed<br/>snapshot, not an outcome:<br/>None for an id that holds<br/>no active lease (N22)"]
```

Until decision 0027 a gate stood before each of these: "publisher joined?" before a
publish, with `UnknownPublisher` for no, and "consumer joined?" before a pull, a lease
action and the lease read, with `UnknownConsumer` for no. Either was raised before any
outcome, with no clock read, no table consulted, no lease id drawn and the snapshot
unchanged.

- **Question (answered):** should the specification say that a publish requires a joined
  publisher, for example as a `requires` on each Publish rule or as a surface
  guarantee? As written then, the guard of every Publish rule ignored the publisher.
- **Ruling (2026-11-24), applied:** under finding 4, joining is dropped, so no publish
  requires a joined publisher: `entity Publisher`, `PublisherJoins` and the publisher
  argument of `Publish` go. `tickets/T45-drop-joining.md` applied it, and decision 0027
  records it.

### N16: S012, S015 and S022 assert absolute positions from 0

- **Ticket:** PD02.
- **Concerns:** `Queue.next_position`, `StartDeployment`, N04, and scenarios S012, S015
  and S022.
- **The specification said, until the ruling below:** no initial value for
  `next_position` (N04).
- **The specification says:** `StartDeployment` initializes `Queue.next_position` to 0
  (N04).
- **The double does:** its tests assert the exact positions from `next_position: 0`,
  matching the specification and the Rust tests, and no longer carry `impl-choice`:
  - S012: the pocket at 0, the new key's record at 2, and `next_position` 3;
  - S015: the superseded key keeps position 1;
  - S022: the pocket stays at 0.

The six rows that assert absolute positions, with N04's, all now follow from
`StartDeployment`'s `next_position: 0` (kept below with the historical 10-start column
from when `next_position` was unspecified):

| Row | Asserts, starting at 0 | Starting at 10 (historical) | Note |
| --- | --- | --- | --- |
| S011 | `next_position` 0, then pocket 0, record 1, `next_position` 2 | 10, then 10, 11, 12 | [N04](#n04-the-queues-first-position-is-0) |
| S014 | the kept record at 1, `next_position` 3 | 11, 13 | [N04](#n04-the-queues-first-position-is-0) |
| S016 | `next_position` 2 | 12 | [N04](#n04-the-queues-first-position-is-0) |
| S012 | pocket 0, the new key's record 2, `next_position` 3 | 10, 12, 13 | N16 |
| S015 | the superseded key keeps 1 | 11 | N16 |
| S022 | the pocket stays at 0 | 10 | N16 |

- **Question (answered):** as N04.
- **Ruling (2026-11-24), applied (2026-12-11):** as N04. S012, S015 and S022 lose
  `impl-choice`.

### N18: a pull by a consumer id never sent before is accepted, and a renew is judged by its lease

- **Ticket:** PD02.
- **Concerns:** the `Pull(queue, consumer, limit)` and `Renew(queue, consumer, lease_id)` triggers, the
  `Consuming` surface and its `ConsumerIdAcceptedOnFirstUse` guarantee,
  `OneActiveLeasePerConsumer`, and scenarios S094, S095 and S097. When this note was
  written: the surface's `facing consumer: Consumer`, and `ConsumerJoins`.
- **The specification said, until the ruling below:** both triggers took a `Consumer`
  entity, and only `ConsumerJoins` created one. Nothing said what a pull or renew naming
  an id that never joined did.
- **The specification says:**
  - A consumer id is a string its caller sends: `Lease.consumer: String`.
    `external entity Consumer` is only the party the `Consuming` surface faces.
  - `ConsumerIdAcceptedOnFirstUse`: nothing registers an id, a pull is accepted from an
    id the first time it is sent, and no rule asks whether an id was sent before.
  - One id holds at most one active lease (`OneActiveLeasePerConsumer`, pairwise over
    the leases), so two workers that send one id share one lease, and nothing detects
    that.
- **The double did, until then:**
  - `Queue.pull` and `Queue.renew` raised `UnknownConsumer` when no consumer with that
    id had joined. They did so before the outcome started: the clock was not read, no
    lease id was drawn, no table was consulted, and the snapshot was unchanged.
  - Without the check, such a pull would have claimed a pocket under a lease naming a
    consumer the state did not hold, which the snapshot refused as a dangling reference.
  - That was `impl-choice`, because the specification stated no such refusal.
- **The double does:**
  - `Queue.pull` hands any id to the Pull table. An id with no active lease and a limit
    of 1 or more claims the front pocket, or is answered `NoPocketAvailable` when none
    is queued (S094); at a limit below 1 it is answered `NothingClaimed` (N19).
  - A second caller that sends the same id pulls within the first's lease: it extends
    it and is handed its batch under it, and either caller can ack or release (S095).
  - `Queue.renew` hands any id to the Renew table, whose one guard reads the lease. An
    id never sent before holds no lease, so its renew is refused with `LeaseNotActive`
    for a lease id never issued or ended and `LeaseNotYours` for another id's active
    lease (`LeaseActionRefusals`, S097, N20; formerly `LeaseFenced` until `T52`).
  - The queue keeps nothing for a consumer id. The snapshot holds no list of consumers
    and refuses no lease or dead letter for the id it carries. An id is found only in
    the leases, the ended ones the double keeps included (N24), and in a dead letter's
    `nacked_by`.
  - Nothing under this note is `impl-choice`.

The figure under [N10](#n10-a-publish-names-no-publisher) draws it.

- **Question (answered):** should the specification say that a pull and a renew require
  a joined consumer, as N10 asks for a publish?
- **Ruling (2026-11-24), applied:** under finding 4, no: joining is dropped. A consumer
  id is supplied by the caller and accepted on first use, with no registration. On
  2026-12-07 the maintainer answered what that left open: a consumer is a plain id, and
  a lease action by an id never sent before gets no new check; and on 2026-12-08, that
  the snapshot's list of consumers goes. `tickets/T45-drop-joining.md` applied it, and
  decision 0027 records it.

### N22: an ack, nack or release by a consumer id never sent before is judged by its lease, and the lease read answers none

- **Ticket:** PD03.
- **Concerns:** the `Ack`, `Nack` and `Release` triggers, the `Consuming` surface's
  exposure and its `ConsumerIdAcceptedOnFirstUse` guarantee, N18, and scenarios S042,
  S049, S096 and S097.
- **The specification said, until the ruling below:** each trigger took a `Consumer`
  entity, which only `ConsumerJoins` created. It said nothing of an id that never joined.
- **The specification says:** as N18. In the guarantee's words, "an id that holds no
  active lease is shown no lease, and an ack, nack, renew or release sent with it is
  judged by the lease it names".
- **The double did, until then:** as N18 did for a pull and a renew. `Queue.ack`,
  `Queue.nack`, `Queue.release` and `Queue.lease_view` raised `UnknownConsumer` before
  any outcome started. S042 and S049 ported the Rust's `"nobody"` case that way, marked
  `impl-choice`.
- **The double does:**
  - `Queue.ack`, `Queue.nack` and `Queue.release` hand any id to their tables, which
    refuse in `LeaseActionRefusals` order (N21, landed in `tickets/T52-refusals.md`):
    `LeaseNotActive` when no active lease has the id and `LeaseNotYours` when another
    consumer holds it (formerly the double's single `LeaseFenced` until `T52`). S097
    asserts both for each action; in S042 and S049, `"nobody"` acting on `c1`'s active
    lease meets `LeaseNotYours`, and `c1` sending a never-issued id meets
    `LeaseNotActive`.
  - `Queue.lease_view` answers None for an id that holds no active lease, whether or
    not it was ever sent before (S096).
  - No such refusal reads the clock or changes the snapshot (N28).
  - Nothing under this note is `impl-choice`.

The figure under [N10](#n10-a-publish-names-no-publisher) draws it.

- **Question (answered):** as N18.
- **Ruling (2026-11-24), applied:** as N18. That the lease read answers no lease is the
  maintainer's answer of 2026-12-07 too.

### N23: S090's lease view lists the held records smallest position first

- **Ticket:** PD03.
- **Concerns:** the `Consuming` surface's `exposes` block and scenario S090.
- **The specification said, until the rulings below:** for the consumer's active lease,
  the surface exposed `lease.pocket.key`, `lease.expires_at`, and for each record of
  `lease.pocket.held_records` its key, `held_rank`, `held_payload` and `mark`. A set had
  no order. The block exposed no lease identity.
- **The double does:**
  - `Queue.lease_view(consumer_id)` returns a `LeaseView` (`lease_id`, the pocket's key,
    `expires_at`, and one `HeldRecordView` per held record), or None when the consumer has
    no active lease. It reads the committed snapshot only, and no clock.
  - The records are listed smallest position first, which is the order a pull handed
    them out in. S090 publishes `z`, `a` and `m` in that order and pins that order, not
    key order. That was more than the surface stated, so the row was `impl-choice` until
    the ruling below.
  - `LeaseView.lease_id` carries `lease.id`, matching the `Consuming` surface's
    `exposes` block (N05), and S076 and S090 assert it.
- **Question (answered):** should the surface state an order for the held records? And
  should it expose the lease's identity, which every action it provides takes?
- **Ruling (2026-11-24), applied:** under finding 7, yes to the order: the `Consuming`
  surface's `HeldRecordsOldestFirst` guarantee lists the held records smallest position
  first, so S090 is the specification's and its test loses the `impl-choice` label. Under
  finding 3 and decision 0025, applied by `tickets/T50-lease-id.md` (2026-12-10), yes to
  the identity too: `Consuming` exposes `lease.id`, and `LeaseView` in the library, the
  double and over HTTP now carries it.

### N29: S091 pins the order of the entries one lease end creates

- **Ticket:** PD04.
- **Concerns:** the five rules that end a lease (`for record in pocket.held_records:
  Freed(...)`), `SupersedeUnsettledHeldVersion`, `DeadLetterNackedRecord`, the Lease end
  comment, and scenario S091.
- **The specification said, until the ruling below:** the ending rule sends one `Freed` for each held record, a
  set with no order. Each `SupersededRecord.created` and `DeadLetter.created` adds an
  entry to a queue the specification lists in no order either.
- **The double does:**
  - `end_lease` sends `Freed` smallest held position first (N25), so the superseded
    records and the dead letters one end creates are added in that order too. S091
    asserts it through `Queue`: `z` then `b` in the superseded queue, `y` then `a` in
    the dead letters, against a key order that is the reverse.
  - The test carried the `impl-choice` label until the ruling below. The entries
    themselves, their `shed_at` and `expires_at` at the lease's end, and the kept
    positions were the specification's already.
  - S091 is the first scenario that can tell the order, so N25's "no scenario can tell"
    holds only for PD03's rows.
  - Decision 0020's Consequences said the same: the specification left this order
    open, and the library pins smallest held position first. The record now carries a
    dated line on the ruling below.

The figure under [N34](#n34-one-tick-lapses-in-expires_at-order-then-decays-in-queue-order) draws this order beside one tick's.

- **Question:** as N25: should the specification order the entries one lease end
  creates, or say that their order is not observable?
- **Ruling (2026-11-24):** as N25. S091's order of entries is the specification's, and its
  test loses the `impl-choice` label. The positions its kept records hold are still read
  by key (N31).
