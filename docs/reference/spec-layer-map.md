---
title: "Specification layer map"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [specification_layer_map]
requires: []
---

# Specification layer map

[`pachinko.allium`](../specs/pachinko.allium) stands alone and imports no other
specification. This page matches what the board needs and promises against
[`pocket.allium`](../../crates/pocket/specs/pocket.allium) and
[`record-queue.allium`](../../crates/record-queue/specs/record-queue.allium) so a change in
one layer shows what it affects in the other. No rule is restated here; where layers differ,
the difference or gap is marked.

## 1. Board needs (`PocketWork`) to lower-layer rules

| Board construct (`pachinko.allium`) | Lower-layer match (`pocket.allium` / `record-queue.allium`) | Differences and gaps |
| --- | --- | --- |
| `PocketWork.create`, `PocketWork.CreateResult` | `pocket.allium`: `CreatePocket`, `MovesOnlyWhenTold`; `record-queue.allium`: `CreateQueue`, `QueueCreatedAnswer`, `PublishNewKey` | Board calls `CreatePocket` with `rank_memory` null, which `CreateQueue` defaults to `RankMemoryKind.every_key`. Any other rank memory that may forget a key breaks `PublishResult` and `MonotonicKeyRanks`. |
| `PocketWork.publish`, `PocketWork.PublishResult` | `pocket.allium`: `PublishKeepsPlace`, `PublishRevivesPocket`, `PublishRefusedByRecordQueue`, `MovesOnlyWhenTold`; `record-queue.allium`: `PublishNewKey`, `Supersede`, `DeferBehindHeldVersion`, `DropStalePublish`, `RefusePublishEqualRank`, `RememberLeavingKey`, `RaiseRememberedRank`, `RecordAboveRememberedRank`, `RankMemory.ExactKeyOrNone`, `RankMemory.StrictlyIncreasing` | Board returns one `PublishAnswer`; `pocket.allium` emits `PocketPublished` or delegates `Refused` to `record-queue.allium`. Unbounded every-key `highest` relies on `RankMemoryKind.every_key`; any bounded or expiring memory fails `PublishResult`. |
| `PocketWork.pull`, `PocketWork.PullResult` | `pocket.allium`: `PullOpensHold`, `PullAddsToHold`, `HeldRecordsOldestFirst`; `record-queue.allium`: `PullOpensHeldSet`, `PullIntoHeldSet`, `HoldRecord`, `HeldRecordsOrderedByPosition`, `OnlyNackedHasNackNote` | Board caps `limit` before calling and receives `records` and full `held_records` in one `PullAnswer`; `pocket.allium` exposes held records separately on `PocketAccess`. `record-queue.allium` breaks equal-position ties by key; under `BoardPromises.NumbersRise` record positions are unique so ties do not occur. |
| `PocketWork.ack`, `PocketWork.nack`, `PocketWork.AckAndNackResult` | `pocket.allium`: `AckHeldRecord`, `NackHeldRecord`, `HeldRecordsOldestFirst`; `record-queue.allium`: `AckMarksRecord`, `AckRepeats`, `RefuseAckNotHeld`, `RefuseAckMarkConflict`, `NackMarksRecord`, `NackRepeats`, `RefuseNackNotHeld`, `RefuseNackMarkConflict`, `OnlyNackedHasNackNote` | Board receives updated `held_records` in `MarkAnswer` (`pocket.allium` exposes `key`, `held_rank`, `held_payload`, `mark` on `PocketAccess`). No lower surface exposes a held record's `nack_note`; `pocket.allium` forwards `note?` (a time on the board, an opaque text in `record-queue.allium`) unread and it comes back only in `ShedVersion.note`. |
| `PocketWork.end_hold`, `PocketWork.EndHoldResult` | `pocket.allium`: `EndHoldKeepsPlace`, `EndHoldMovesPocket`, `EndHoldIdlesEmptyPocket`, `EndHoldParksPocket`, `HeldRecordsOldestFirst`, `MovesOnlyWhenTold`; `record-queue.allium`: `EndHeldSet`, `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion`, `ConsumeAckedRecord`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedRecord`, `DeadLetterNackedVersionQueueDeferred`, `RememberLeavingKey`, `RaiseRememberedRank`, `EndReportsShedInOrder`, `NothingLostWhileHeld` | Board receives `fate` and `shed` in one `EndHoldAnswer`; `pocket.allium` emits `HoldEnded` and `record-queue.allium` emits `Ended` (code returns one value). Exact on normal return, and every `end_hold` of the board returns normally; see `PocketWork.NoSilentDropOnNormalReturn` below. |
| `PocketWork.Deterministic` | `pocket.allium`: `NoEffects`; `record-queue.allium`: `NoEffects`, `RankMemory.PureReads` | Exact match. |
| `PocketWork.HeldViewStability` | `pocket.allium`: `PocketAccess`; `record-queue.allium`: `HoldRecord`, `DeferBehindHeldVersion`, `Supersede`, `AckMarksRecord`, `NackMarksRecord`, `HeldSetAccess`, `HeldCopiesAgree`, `HeldVersionNotNewer` | Exact match. |
| `PocketWork.PerPocketNamesAndRanks` | `pocket.allium`: `OneRecordQueuePerPocket`; `record-queue.allium`: `OneRecordPerKey`, `OneRememberedRankPerKey`, `RecordRankInRange`, `HeldRankInRange`, `RememberedRankInRange` | Lower layers treat keys as opaque text; name validity relies on board pre-validation on every `create` and `publish`. |
| `PocketWork.ContiguousPrefixAllocation` | `pocket.allium`: `CreatePocket`, `PublishKeepsPlace`, `PublishRevivesPocket`, `EndHoldMovesPocket`, `MovesOnlyWhenTold`; `record-queue.allium`: `PublishNewKey`, `DeferBehindHeldVersion`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedVersionQueueDeferred` | Joint with `BoardPromises.NumbersRise`; lower layers accept any integer arrival and rely on the board's rising counter for cross-pocket uniqueness. |
| `PocketWork.MonotonicKeyRanks` | `record-queue.allium`: `StrictlyIncreasingKeyRanks`, `RememberLeavingKey`, `RaiseRememberedRank`, `RecordAboveRememberedRank`, `RankMemory.StrictlyIncreasing`, `RankMemoryKind.every_key`, and its Excludes section (unbounded records and remembered keys) | Any rank memory that forgets a key breaks this invariant. |
| `PocketWork.NoSilentDropOnNormalReturn` | `pocket.allium`: `HoldEndsWhole`; `record-queue.allium`: `EveryShedVersionReturned`, `EndReportsShedInOrder` | **No gap on the board.** The lower layers take any payload, so `HoldEndsWhole` and `EndReportsShedInOrder` allow shed versions and fate to be lost if dropping an acked payload panics. A board's payload is plain bytes with an optional trace context (decided by the maintainer on 2027-01-01), and dropping it cannot panic. So this contract is enough for `EveryDropIsVisible`. The exception stands for every other caller of a pocket. |

### Lower-layer refusals the board never meets

| Lower-layer refusal | Lower-layer rules | Why the board rules it out |
| --- | --- | --- |
| `pocket.allium`: `Refusal.pocket_not_claimable` | `pocket.allium`: `RefusePullNotClaimable` | `PullClaimsFrontPocket` selects only `Pockets where is_queued`; `PullWithinLease` acts only on an active lease's pocket (`LeasedPocketIsHeld`). |
| `pocket.allium`: `Refusal.not_held` | `pocket.allium`: `RefuseAckWithoutHold`, `RefuseNackWithoutHold`, `RefuseEndHoldWithoutHold` | `AckMarksRecord`, `RefuseAckNotHeld`, `RefuseAckMarkConflict`, `NackMarksRecord`, `RefuseNackNotHeld`, `RefuseNackMarkConflict`, `ReleaseEndsLease`, `LeaseExpiryParksPocket` and `LeaseExpiryKeepsPlace` act only on an active lease's pocket (`LeasedPocketIsHeld`). |
| `pocket.allium`: `Refusal.number_out_of_range` | `pocket.allium`: `RefuseCreatePocketNumberOutOfRange`, `RefusePublishNumberOutOfRange` | While `board.next_position` is at most `2^63 - 3` before a publish or a release ("Calls to a pocket"), `is_last_number` never holds; beyond that limit the board promises nothing. |
| `record-queue.allium`: `Refusal.already_held`, `Refusal.wrong_queue`, `Refusal.held_set_ended` | `record-queue.allium`: `RefusePullAlreadyHeld`, `RefusePullMoreWrongQueue`, `RefusePullMoreEnded`, `RefuseAckWrongQueue`, `RefuseAckEnded`, `RefuseNackWrongQueue`, `RefuseNackEnded`, `RefuseEndWrongQueue`, `RefuseEndEnded` | Ruled out inside `pocket.allium` by `PullOpensHold`/`PullAddsToHold`, `OneRecordQueuePerPocket` and at most one open `HeldSet` per pocket. |

## 2. Board types to lower-layer types

| Board type (`pachinko.allium`) | Lower-layer counterpart | Differences |
| --- | --- | --- |
| `PublishOutcome` (`created \| new_key \| superseded \| stale`) | `record-queue.allium`: `PublishOutcome` (`new_key \| superseded \| stale`) | `created` belongs to the board (`PublishIntoNewPocket`). |
| `Refusal` | `record-queue.allium`: `Refusal` (`equal_rank`, `record_not_held`, `mark_conflict`) | Other five board reasons are deployment-level; pocket-only refusals are listed above. |
| `ShedReason` (`superseded \| stale \| nacked`) | `record-queue.allium`: `ShedReason` | Exact match. |
| `Mark` (`unsettled \| acked \| nacked`) | `record-queue.allium`: `Mark` | Exact match. |
| `Place` (`keep \| move \| park`) | `pocket.allium`: `Place` | Exact match. |
| `PocketFate` (`queued \| idle \| parked`) | `pocket.allium`: `PocketFate` | Exact match. |
| `ConfigBound` | None | Board-only (`StartDeployment`, `RefuseStartInvalidConfig`). |
| `BatchRecord` | `record-queue.allium`: `HeldView` | Exact match (`key`, `rank`, `payload`, `mark`). |
| `HeldRecord` | `pocket.allium`: `PocketAccess`, which shows part of each held record; `record-queue.allium`: `Record` | Maps `held_rank` to `rank` and `held_payload` to `payload`; `Consuming` exposes `key`, `rank`, `payload` and `mark` only. No lower surface exposes a held record's `nack_note`: `nacked_at` is the board's own time from `NackMarksRecord` and comes back only in `ShedVersion.note`. |
| `ShedVersion` | `record-queue.allium`: `ShedVersion` | Board types `note` as `Timestamp?`; `record-queue.allium` types `note` as opaque `String?`. |
| `CreateAnswer`, `PublishAnswer`, `PullAnswer`, `MarkAnswer`, `EndHoldAnswer` | `pocket.allium`: `PocketCreated`, `PocketPublished`, `HoldEnded`, `PocketAccess`; `record-queue.allium`: `Held`, `Batch`, `Marked`, `Ended`, `Refused` | Board bundles trigger arguments and updated `held_records` projection into one return value per operation. |
| `Pocket` (`state: queued \| held \| idle \| parked`, `position`, `held_records`) | `pocket.allium`: `Pocket` (`parked`, `position`, `is_queued`, `is_held`, `is_idle`, and the States table) | Board models the four states as one enum field with `transitions state`; `pocket.allium` stores only `parked` and works out `is_queued`, `is_held` and `is_idle` from `record_queue`. |

## 3. Reverse direction (`BoardPromises.NumbersRise`)

| Pocket demand (`pocket.allium`) | Board contract and rules (`pachinko.allium`) | Verification |
| --- | --- | --- |
| `BoardPromises.NumbersRise` demanded by `PocketCreation` and `PocketAccess` | `BoardPromises.NumbersRise` fulfilled on `PocketBoundary`, conditional on `board.next_position` being at most `2^63 - 3` before a publish or a release ("Calls to a pocket"), and kept by `StartDeployment` (starts `board.next_position` at `0`), `PublishIntoNewPocket`, `PublishShedsNothing`, `PublishShedsVersion`, `RefusePublishEqualRank` (`0` spent), `ReleaseEndsLease` (`1` spent iff `PocketFate.queued`), `LeaseExpiryParksPocket` (`0`), `LeaseExpiryKeepsPlace` (`0`), and `TickMovesTimeOn`/`DiscardDecays`/`DeadLetterDecays` (`0`) | Separate Allium modules give same-named contracts distinct identities, so proof rests on this map plus rising-allocation tests across `Board` and `Pocket` in Board slices 1–4. |

## 4. Cross-layer invariants and test owners

| Property | Where kept | Tested in |
| --- | --- | --- |
| Every record position is unique across all pockets and below `board.next_position` | `pachinko.allium`: `BoardPromises.NumbersRise`, `PocketWork.ContiguousPrefixAllocation`; `pocket.allium`: `CreatePocket`, `PublishKeepsPlace`, `PublishRevivesPocket`; `record-queue.allium`: `PublishNewKey` | Board slices 1–3. No call shows a record's position. Slice 1 checks that pocket positions are unique, and checks them and `board.next_position` against a model; slices 2 and 3 check pull order and the exact counter against the model |
| Every deferred arrival position is unoccupied by any record in any pocket, strictly above its held record's position, unique across all pockets, and below `board.next_position` | `pachinko.allium`: `BoardPromises.NumbersRise`, `PocketWork.ContiguousPrefixAllocation`; `record-queue.allium`: `DeferBehindHeldVersion`, `DeferredHasArrivalPosition`, `OnlyDeferredHasArrivalPosition`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedVersionQueueDeferred` | Board slices 2–3 (deferred arrival invariants in slice 2; post-mark promotion across pockets in slice 3) |
| Every unheld, deferred, or remembered key in a pocket is a valid record name for that pocket and in signed 64-bit rank range | `pachinko.allium`: `PocketWork.PerPocketNamesAndRanks` + `valid_record_name` / `valid_rank` guards in `PublishIntoNewPocket`, `PublishShedsNothing`, `PublishShedsVersion` (held records stay expression-bearing in `HeldRecordNameValid` and `HeldRecordRankInRange`; shed entries in `DiscardRecordNameValid` and `DeadLetterRecordNameValid`) | Board slice 1 (publish pre-checks) and Board slice 3 (remembered keys after leaving and idling) |
| `HeldNackNotAfterLatest` | Expression-bearing in `pachinko.allium` over `Pocket.held_records`; held by the time the board gives in `NackMarksRecord` (`at = max(now, board.latest)`) and the pocket keeping the first note (`record-queue.allium`: `NackMarksRecord`, `NackRepeats`). No lower surface exposes `nack_note` (it comes back only in `ShedVersion.note`); `OnlyNackedHasNackNote` says only that non-nacked records have no note | Board slice 3 |
