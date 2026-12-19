# The Python double: a reader's guide

The package under `pachinko_double/` is a small Python implementation of the domain that
[`docs/specs/pachinko.allium`](../docs/specs/pachinko.allium) defines: one queue of
pockets, leases, pull, ack, nack, renew, release, the lease's end, expiry, parking and
decay. It is derived from the specification alone, never from the Rust. It exists so that
a reader who knows Python can check whether the specification says what it means, with
the specification open beside this page.

Where the specification was silent or ambiguous, or a ported scenario asserts more than
it states, the double made a choice and wrote it down. Those notes, and the questions they
leave, are in [`SPEC-NOTES.md`](SPEC-NOTES.md), which opens with the findings.

The double is not a test oracle for the Rust and is no part of `just check` or CI.

## Running it

```sh
just python-double
```

The recipe checks that pixi's Python is 3.14 or newer, then runs the `unittest` suite
under `tests/`. It runs `python -B`, so it writes no `__pycache__/`. It prints the number
of tests run. The suite holds a tagged test for each of the 125 scenarios in the
[catalog](../docs/reference/testing.md#scenario-catalog), a positive control for each of
the 48 invariants, and the walkthrough at the end of this page, which
`tests/test_guide.py` runs as doctests. `tests/test_coverage.py`, which runs last, fails
the run if a scenario has no tagged test, a rule has no row or never fired, or an
invariant has no checker entry or control.

## How the package follows the specification

| The specification | The double |
| --- | --- |
| Entities | Frozen dataclasses in `model.py`, with the specification's field names |
| `config` | `Config` in `config.py`, with the five defaults; a rule reads the snapshot's copy of it, `view.config` |
| Each rule | A row `Rule(name, guard, effect)` of its trigger's table, named as the rule |
| The rules that share a trigger | One `Table`, registered in `rules.SPECIFICATION` |
| Invariants | One function each in `invariants.py`, registered in `REGISTRY` under the invariant's name |
| The state the rules read | `Snapshot` in `inspection.py`, immutable and complete |
| The surfaces' triggers | One method of `Queue` (`queue.py`) per trigger |

A guard is the rule's `requires` clauses. It reads its view and the trigger and
changes nothing. The view (`View` in `inspection.py`) holds the snapshot, the config
and `now`, and it is the only place a guard or an effect reads any of them. An effect
is the rule's `ensures`, and it writes through the outcome that the apply step hands
it; the outcome only writes. The rule modules follow the specification's sections:

| Section of the specification | Module |
| --- | --- |
| Deployment start | `start.py` |
| Publish, and the `PocketTouched` revivals | `publish.py` |
| Pull, and `HoldRecord` | `pull.py` |
| Ack and nack; Renew and release | `settle.py` |
| Lease expiry and timekeeping (`Tick`) | `expiry.py` |
| Lease end | `lease_end.py` |
| Decay | `decay.py` |
| The `Consuming` surface's exposure | `consuming.py` |

`Queue` has one apply step, `Queue._apply`, drawn below. It runs a trigger's table, then
each event the rules emit through that event's table, first in first out, then the
invariant checker once on the state after the whole chain. Only then does it commit.
Dispatch evaluates every guard of a table: if two hold, it raises `GuardOverlap`, which
would be a finding against the specification's claim that the guards are disjoint. When
no guard holds, the table's own answer applies, and the three edges out of "The table's
own answer" list every table by its answer. On `Handed` and `Freed` some guard always
holds, so reaching none is a `Defect`. No method refuses anything before `_apply`
starts: nothing joins, a consumer id is whatever its caller sends, and a pull or a lease
action by an id never sent before goes through its table like any other. "No commit"
leaves the queue as it was, `last_lease_id` and `latest` included.

```mermaid
flowchart TD
    method(["A Queue method:<br/>a publish, pull, ack, nack, renew, release,<br/>or each outcome of tick()"])
    method --> copy["_apply takes a working copy of the state"]
    copy -- "the trigger" --> dispatch{"dispatch through the table:<br/>how many guards hold?"}
    dispatch -- "one" --> effect["Run its effect,<br/>which may emit events"]
    dispatch -- "two or more" --> overlap["GuardOverlap<br/>no commit"]
    dispatch -- "none" --> answer{"The table's own answer"}
    answer -- "Publish, Pull,<br/>Ack, Nack, Renew, Release" --> refusal["A refusal from refusals.py<br/>no commit"]
    answer -- "PocketTouched, LeaseLapsed, Tick, Lease.expires_at,<br/>SupersededRecord.expires_at, DeadLetter.expires_at" --> nothing["Nothing happens"]
    answer -- "Handed, Freed" --> defect["Defect<br/>no commit"]
    effect --> fifo{"An event waiting<br/>in the FIFO?"}
    nothing --> fifo
    fifo -- "yes: take the oldest" --> route{"A table for<br/>its type?"}
    route -- "Handed, Freed,<br/>PocketTouched, LeaseLapsed" --> dispatch
    route -- "no" --> unrouted["Defect<br/>no commit"]
    fifo -- "no" --> check["check() on the state after the whole chain"]
    check -- "a violation" --> broken["InvariantsBroken<br/>no commit"]
    check -- "none" --> commit(["Commit the working copy<br/>and return the answer"])
    classDef stop fill:#fde8e8,stroke:#b42318,color:#000
    class overlap,refusal,defect,unrouted,broken stop
```

The package shows three interfaces, each in its own namespace, and the entities beside
them. `tests/test_interface.py` pins each namespace's list of names.

| Namespace | What it is for | Names |
| --- | --- | --- |
| `pachinko_double` | What a reader drives: the queue, its config and what it answers | `Queue`, `Config`, `TraceContext`, `PublishOutcome`, `PocketFate`, `Batch`, `NoPocketAvailable`, `NothingClaimed`, `TickReport`, `LeaseView`, `HeldRecordView`, `Snapshot` |
| `pachinko_double.harness` | What a test builds a queue with and checks its state by | `Clock`, `LeaseIds`, `FakeClock`, `SequentialLeaseIds`, `check`, `Violation`, `ConfigValues` |
| `pachinko_double.exceptions` | What the specification refuses, which a caller is meant to catch | `Refusal`, `ConfigRefused`, `RankOutOfRange`, `InvalidRecordName`, `EqualRank`, `PullRefused`, `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`, `ReleaseRefused` |
| `pachinko_double.exceptions` | What means the double itself is wrong | `Defect`, `GuardOverlap`, `InvariantsBroken` |
| `pachinko_double.model` | The entities, their enums and the durations | `Pocket`, `Record`, `Lease`, `TraceContext`, `Mark`, `MINUTE` and the rest of `model.py` |

A namespace only re-exports: each name is defined in its own module, such as
`refusals.py` or `effects.py`, and the tests import it from there. The rule modules are not listed at the top level;
each is imported as `pachinko_double.<module>`.

### Entities

Every entity is a frozen dataclass in `model.py`, with its enums beside it. The entity
`Queue` is the facade class `Queue` in `queue.py`; its three fields, `next_position`,
`last_lease_id` and `latest`, sit on `Snapshot` in `inspection.py`.

```mermaid
classDiagram
    direction LR
    class Snapshot {
        next_position: int
        last_lease_id: int
        latest: Timestamp | None
    }
    note for Snapshot "Queue's fields, next_position, last_lease_id<br/>and latest, sit on Snapshot"
    class Pocket {
        key: str
        status: PocketStatus
        position: int
        consecutive_expiries: int
    }
    note for Pocket "position: exactly while queued or leased."
    class Record {
        pocket: str
        key: str
        rank: int
        payload: bytes
        trace_context: TraceContext | None
        position: int
        status: RecordStatus
        held_rank: int
        held_payload: bytes
        held_trace_context: TraceContext | None
        mark: Mark
        nacked_at: Timestamp
        deferred_position: int
    }
    note for Record "held_rank, held_payload and mark: exactly while held.<br/>held_trace_context, nacked_at and deferred_position: only while held."
    class Lease {
        id: int
        pocket: str
        consumer: str
        status: LeaseStatus
        granted_at: Timestamp
        expires_at: Timestamp
        ended_at: Timestamp
    }
    note for Lease "id: rising 128-bit version 7 UUID (N05).<br/>ended_at: exactly once ended."
    class SupersededRecord {
        pocket: str
        key: str
        rank: int
        payload: bytes
        trace_context: TraceContext | None
        reason: ShedReason
        shed_at: Timestamp
        expires_at: Timestamp
    }
    class DeadLetter {
        pocket: str
        key: str
        rank: int
        payload: bytes
        trace_context: TraceContext | None
        nacked_by: str
        nacked_at: Timestamp
        expires_at: Timestamp
    }
    class PocketStatus {
        <<enumeration>>
        queued
        leased
        idle
        parked
    }
    class RecordStatus {
        <<enumeration>>
        queued
        held
    }
    class Mark {
        <<enumeration>>
        unsettled
        acked
        nacked
    }
    class ShedReason {
        <<enumeration>>
        superseded
        stale
    }
    class LeaseStatus {
        <<enumeration>>
        active
        released
        expired
    }
    Record "*" --> "1" Pocket : pocket
    Lease "*" --> "1" Pocket : pocket
    SupersededRecord "*" --> "1" Pocket : pocket
    DeadLetter "*" --> "1" Pocket : pocket
    Pocket ..> PocketStatus
    Record ..> RecordStatus
    Record ..> Mark
    SupersededRecord ..> ShedReason
    Lease ..> LeaseStatus
```

A reference to another entity is held as that entity's key: `Record.pocket` is a pocket
key (spec note N06). `Lease.consumer` and `DeadLetter.nacked_by` hold a consumer id,
which is a string in the specification too: a consumer is the id a caller sends, no
entity, and nothing registers it. `Lease.id` is the specification's lease id, an `int`
carrying a 128-bit version 7 UUID (`Integer` in the specification, N05). The derived
sets, such as a pocket's `held_records`, and each consumer id's active lease are computed
once, in the snapshot. A pocket has at most one active lease, and so has a consumer id,
but the double keeps ended leases too, so the `*` end of `Lease` counts them.

### Lifecycles

Each edge is labelled with the rules that take it, read from the rule modules. A pocket:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> queued: PublishIntoNewPocket<br/>new position, count 0
    queued --> leased: PullClaimsFrontPocket<br/>the queued pocket with the smallest position
    leased --> queued: ReleaseRequeuesPocket<br/>new position at the back, count 0
    leased --> queued: LeaseExpiryKeepsPocketAtFront<br/>same position, count + 1
    leased --> idle: ReleaseIdlesEmptyPocket, no position, count 0<br/>LeaseExpiryIdlesEmptyPocket, no position, count + 1
    leased --> parked: LeaseExpiryParksPocket, no position<br/>count + 1 reaches max_consecutive_expiries
    idle --> queued: ReviveIdlePocket<br/>new position, count 0
    parked --> queued: ReviveParkedPocket<br/>new position, count 0
    note right of parked
        No rule removes a pocket.
        An idle or parked pocket has no position (N27).
        AckMarksRecord and NackMarksRecord reset the count to 0 while leased.
    end note
```

A record. A thin edge is an action or a publish, a thick edge is the `Freed` that the
lease's end sends, and a dotted edge is a version shed into one of the two queues, which
`tick()` drains. Every thick edge back to `queued` clears `held_rank`, `held_payload`,
`held_trace_context`, `mark`, `nacked_at` and `deferred_position`. While held,
`DeferBehindHeldVersion` sets `deferred_position`, `Supersede` replaces the deferred
version (including its `trace_context`, `None` included) and `DropStalePublish` leaves
the record as it is; the held version and its mark never change. A record
outlasts its lease unless it is one of `pocket.ending_records`: held, marked acked or
nacked, with nothing deferred.

```mermaid
flowchart TB
    new(( )) -- "PublishIntoNewPocket<br/>PublishNewKey" --> queued["queued"]
    queued -- "Supersede<br/>DropStalePublish" --> queued
    queued -- "HoldRecord" --> unsettled
    subgraph held["held"]
        unsettled["mark unsettled"] -- "AckMarksRecord" --> acked["mark acked"]
        unsettled -- "NackMarksRecord" --> nacked["mark nacked"]
    end
    held -- "DeferBehindHeldVersion<br/>Supersede<br/>DropStalePublish" --> held
    unsettled == "RequeueUnsettledRecord<br/>SupersedeUnsettledHeldVersion<br/>same position" ==> queued
    acked == "ConsumeAckedVersionQueueDeferred<br/>at deferred_position" ==> queued
    nacked == "DeadLetterNackedVersionQueueDeferred<br/>at deferred_position" ==> queued
    acked == "ConsumeAckedRecord" ==> gone(("removed"))
    nacked == "DeadLetterNackedRecord" ==> gone
    queued -. "Supersede<br/>DropStalePublish" .-> SR[("SupersededRecord")]
    held -. "Supersede<br/>DropStalePublish" .-> SR
    unsettled -. "SupersedeUnsettledHeldVersion" .-> SR
    nacked -. "DeadLetterNackedRecord<br/>DeadLetterNackedVersionQueueDeferred" .-> DL[("DeadLetter")]
    SR -. "SupersededRecordDecays" .-> decayed(("decayed"))
    DL -. "DeadLetterDecays" .-> decayed
    classDef store fill:#fef3c7,stroke:#b45309,color:#000
    class SR,DL store
```

A lease. The self-loop only moves `expires_at`. Every edge into `released` or `expired`
ends it, writes `ended_at` and sends one `Freed` per held record:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> active: PullClaimsFrontPocket<br/>granted_at now, expires_at now + lease_ttl
    active --> active: expires_at = now + lease_ttl<br/>Renew, PullWithinLease, AckMarksRecord,<br/>AckRepeats, NackMarksRecord, NackRepeats
    active --> released: ReleaseRequeuesPocket<br/>ReleaseIdlesEmptyPocket
    active --> expired: LeaseExpiryParksPocket<br/>LeaseExpiryKeepsPocketAtFront<br/>LeaseExpiryIdlesEmptyPocket
    note right of expired
        Once max(now, queue.latest) >= expires_at,
        the next tick() fires LeaseLapses, which emits
        LeaseLapsed(lease, at); ended_at is at.
        Every end writes ended_at and sends
        one Freed per held record.
        The double keeps an ended lease;
        an implementation may forget it.
    end note
```

### Rules

The trigger is what the rule's `when:` names: an event, or for a clock trigger the
`Entity.field` it waits on (`Tick` for `Tick(queue)`). The double's own trigger objects
omit the specification's `queue` argument because each `Queue` method acts on its own
queue.

Each module is a box. A stadium is a trigger, blue for an action or a clock trigger and
amber for an internal event a rule emits; under its name is its table, the trigger in
UPPER_SNAKE, so `Lease.expires_at` is `LEASE_EXPIRES_AT`. A solid edge from a trigger
leads to each rule of its table, and a dotted edge from a rule to the internal event it
emits. `Handed` goes out once per record of the batch, so zero or more times. The five
rules that end a lease call `end_lease`, drawn as a subroutine, and it emits `Freed`.
Dotted edges draw only internal events, not the answers rules emit back to a caller
(`Published`, `Batch`, `NoPocketAvailable`, `NothingClaimed`, `Marked`, `Renewed`,
`Released`): rules with no dotted edge out emit no internal event, while `PublishIntoNewPocket` answers
`Published(created)` and `DropStalePublish` answers `Published(stale)`.

```mermaid
flowchart LR
    subgraph start["start.py"]
        t_start(["Start<br/>START"]) --> StartDeployment
    end
    subgraph publish["publish.py"]
        t_pub(["Publish<br/>PUBLISH"])
        t_pub --> PublishIntoNewPocket & PublishNewKey & Supersede & DeferBehindHeldVersion & DropStalePublish
        t_touch(["PocketTouched<br/>POCKET_TOUCHED"]) --> ReviveIdlePocket & ReviveParkedPocket
    end
    subgraph pull["pull.py"]
        t_pull(["Pull<br/>PULL"]) --> PullWithinLease & PullClaimsFrontPocket & PullFindsNoPocket & PullClaimsNothing
        t_handed(["Handed<br/>HANDED"]) --> HoldRecord
    end
    subgraph settle["settle.py"]
        t_ack(["Ack<br/>ACK"]) --> AckMarksRecord & AckRepeats
        t_nack(["Nack<br/>NACK"]) --> NackMarksRecord & NackRepeats
        t_renew(["Renew<br/>RENEW"]) --> r_renew["Renew"]
        t_release(["Release<br/>RELEASE"]) --> ReleaseRequeuesPocket & ReleaseIdlesEmptyPocket
    end
    subgraph expiry["expiry.py"]
        t_tick(["Tick<br/>TICK"]) --> TickMovesTimeOn
        t_lexp(["Lease.expires_at<br/>LEASE_EXPIRES_AT"]) --> LeaseLapses
        t_lapsed(["LeaseLapsed<br/>LEASE_LAPSED"]) --> LeaseExpiryParksPocket & LeaseExpiryKeepsPocketAtFront & LeaseExpiryIdlesEmptyPocket
    end
    subgraph lease_end["lease_end.py"]
        end_lease[["end_lease"]]
        end_lease -. "Freed, one per held record" .-> t_freed
        t_freed(["Freed<br/>FREED"]) --> RequeueUnsettledRecord & SupersedeUnsettledHeldVersion & ConsumeAckedRecord & ConsumeAckedVersionQueueDeferred & DeadLetterNackedRecord & DeadLetterNackedVersionQueueDeferred
    end
    subgraph decay["decay.py"]
        t_sexp(["SupersededRecord.expires_at<br/>SUPERSEDED_RECORD_EXPIRES_AT"]) --> SupersededRecordDecays
        t_dexp(["DeadLetter.expires_at<br/>DEAD_LETTER_EXPIRES_AT"]) --> DeadLetterDecays
    end
    PublishNewKey & Supersede & DeferBehindHeldVersion -.-> t_touch
    PullWithinLease -. "0..N" .-> t_handed
    PullClaimsFrontPocket -. "1..N" .-> t_handed
    LeaseLapses -.-> t_lapsed
    ReleaseRequeuesPocket & ReleaseIdlesEmptyPocket & LeaseExpiryParksPocket & LeaseExpiryKeepsPocketAtFront & LeaseExpiryIdlesEmptyPocket --> end_lease
    classDef trigger fill:#e8f0fe,stroke:#1a56db,color:#000
    classDef event fill:#fef3c7,stroke:#b45309,color:#000
    class t_start,t_pub,t_pull,t_ack,t_nack,t_renew,t_release,t_tick,t_lexp,t_sexp,t_dexp trigger
    class t_touch,t_handed,t_lapsed,t_freed event
```

In each module the row's guard and effect are the functions named after the rule, such
as `_supersede_guard` and `_supersede` in `publish.py`. The five rules that end a lease
share one entry, `lease_end.end_lease`, which ends the lease and sends one `Freed` per
held record.

### Invariants

Every invariant is checked by `invariants.check(snapshot)`, which returns a `Violation`
for each one a state breaks. Its checker entry is `invariants.REGISTRY` under the
invariant's name, and the function is the name in snake case. Twenty-three sit inside an
entity in the specification; the rest are top level.

| Invariant | Declared in | Checker function |
| --- | --- | --- |
| `PocketKeyValid` | `Pocket` | `_pocket_key_valid` |
| `LeasedHasOneActiveLease` | `Pocket` | `_leased_has_one_active_lease` |
| `UnleasedHasNoActiveLease` | `Pocket` | `_unleased_has_no_active_lease` |
| `IdleHasNoRecords` | `Pocket` | `_idle_has_no_records` |
| `ExpiriesWithinLimit` | `Pocket` | `_expiries_within_limit` |
| `RecordNameValid` | `Record` | `_record_name_valid` |
| `RecordRankInRange` | `Record` | `_record_rank_in_range` |
| `HeldRankInRange` | `Record` | `_held_rank_in_range` |
| `HeldVersionNotNewer` | `Record` | `_held_version_not_newer` |
| `NackedHasItsTime` | `Record` | `_nacked_has_its_time` |
| `OnlyNackedHasNackTime` | `Record` | `_only_nacked_has_nack_time` |
| `DeferredHasArrivalPosition` | `Record` | `_deferred_has_arrival_position` |
| `OnlyDeferredHasArrivalPosition` | `Record` | `_only_deferred_has_arrival_position` |
| `DeferredArrivedAfterHeld` | `Record` | `_deferred_arrived_after_held` |
| `HeldCopiesAgree` | `Record` | `_held_copies_agree` |
| `SupersededRecordNameValid` | `SupersededRecord` | `_superseded_record_name_valid` |
| `SupersededRankInRange` | `SupersededRecord` | `_superseded_rank_in_range` |
| `ShedBeforeExpiry` | `SupersededRecord` | `_shed_before_expiry` |
| `DeadLetterRecordNameValid` | `DeadLetter` | `_dead_letter_record_name_valid` |
| `DeadLetterRankInRange` | `DeadLetter` | `_dead_letter_rank_in_range` |
| `NackedBeforeExpiry` | `DeadLetter` | `_nacked_before_expiry` |
| `GrantedBeforeExpiry` | `Lease` | `_granted_before_expiry` |
| `EndedAfterGrant` | `Lease` | `_ended_after_grant` |
| `ExpiryLimitPositive` | top level | `_expiry_limit_positive` |
| `PullBatchPositive` | top level | `_pull_batch_positive` |
| `LeaseTtlNonNegative` | top level | `_lease_ttl_non_negative` |
| `SupersededTtlNonNegative` | top level | `_superseded_ttl_non_negative` |
| `DeadLetterTtlNonNegative` | top level | `_dead_letter_ttl_non_negative` |
| `UniqueLeaseId` | top level | `_unique_lease_id` |
| `LeaseIdsBelowLast` | top level | `_lease_ids_below_last` |
| `OnePocketPerKey` | top level | `_one_pocket_per_key` |
| `OneRecordPerKeyPerPocket` | top level | `_one_record_per_key_per_pocket` |
| `OneActiveLeasePerPocket` | top level | `_one_active_lease_per_pocket` |
| `OneActiveLeasePerConsumer` | top level | `_one_active_lease_per_consumer` |
| `OutstandingOnlyWhileLeased` | top level | `_outstanding_only_while_leased` |
| `MarkedPocketHasNoExpiries` | top level | `_marked_pocket_has_no_expiries` |
| `UniquePocketPosition` | top level | `_unique_pocket_position` |
| `UniqueRecordPosition` | top level | `_unique_record_position` |
| `PocketPositionsBelowNext` | top level | `_pocket_positions_below_next` |
| `RecordPositionsBelowNext` | top level | `_record_positions_below_next` |
| `ArrivalPositionUnoccupied` | top level | `_arrival_position_unoccupied` |
| `UniqueArrivalPosition` | top level | `_unique_arrival_position` |
| `ArrivalPositionsBelowNext` | top level | `_arrival_positions_below_next` |
| `GrantedNotAfterLatest` | top level | `_granted_not_after_latest` |
| `EndedNotAfterLatest` | top level | `_ended_not_after_latest` |
| `ShedNotAfterLatest` | top level | `_shed_not_after_latest` |
| `HeldNackNotAfterLatest` | top level | `_held_nack_not_after_latest` |
| `DeadLetterNackNotAfterLatest` | top level | `_dead_letter_nack_not_after_latest` |

The five config bounds are enforced by `StartDeployment` when starting a deployment
(and by `Config` when built): a config that breaks any bound raises `ConfigRefused`
naming every broken bound in declared order (`StartRefusals`). Each field must hold a
whole number, an `int` that is not a `bool`: any other value, such as `1.5`, `2.0` or
`None`, breaks its field's bound, and the message names the field and the value too
(N09). Each invariant's positive control, a hand-built state that breaks it, is in
`tests/test_invariants.py`.

## What stands in for time and for the implementation

The specification leaves some things to time and some to the implementation. The double
makes each of them explicit, so that every run is the same run:

```mermaid
flowchart LR
    subgraph given["Given to Queue(config, clock=..., lease_ids=...)"]
        clock["Clock<br/>FakeClock: set, advance,<br/>counts its reads"]
        ids["LeaseIds<br/>SequentialLeaseIds:<br/>zero-seeded UUIDv7s"]
    end
    clock -- "at = max(now, latest) when read;<br/>none for a refusal or clockless rule" --> queue["Queue"]
    ids -- "drawn only by<br/>PullClaimsFrontPocket" --> queue
    queue -- "tick()" --> t1
    subgraph tick["Queue.tick()"]
        direction TB
        t1["Read the clock once, hold at = max(now, latest);<br/>dispatch Tick() -> TickMovesTimeOn"] --> t2["Each due lapse, smallest expires_at first,<br/>ties in grant order: LeaseLapses, its expiry rule<br/>and each Freed, one checked outcome per lease"]
        t2 --> t3["A fresh snapshot of the state the lapses left"]
        t3 --> t4["Each due SupersededRecord decay,<br/>smallest expires_at first then creation order,<br/>one checked outcome each"]
        t4 --> t5["Each due DeadLetter decay,<br/>smallest expires_at first then creation order,<br/>one checked outcome each"]
        t5 --> t6(["TickReport: lapsed,<br/>decayed_superseded count, decayed_dead_letters count"])
    end
    queue -- "snapshot()" --> snap["Snapshot<br/>immutable, complete"]
    snap --> checker["check()"]
    snap --> readers["the tests and this page"]
```

- **The clock.** `Queue` reads time only through the `Clock` it is given (`effects.py`).
  Times are whole milliseconds, and a TTL that is not is refused at start (N01).
  `Snapshot.latest` starts at `None`, strictly below any integer reading, and the
  constructor reads no clock. One outcome reads the clock at most once, holding the
  reading at `queue.latest` (`at = max(now, latest)`) and writing `latest` back when
  committed; a refused action or a rule that reads no clock leaves `latest` alone, and
  `FakeClock.reads` counts the double's own clock reads (N28).
- **Lease ids.** `Lease.id` is the specification's rising 128-bit version 7 UUID, held
  as an `int` (`Integer` in the specification). `SequentialLeaseIds` computes zero-seeded
  version 7 UUIDs from `(at, last_lease_id)` (where `at = max(now, latest)` is the claim's
  held time, its `granted_at`) with no random draw, and `Queue` rejects any id that is not
  strictly above `last_lease_id` or not version 7 / variant `0b10` as a `Defect` before
  committing, leaving `last_lease_id` and `latest` unchanged (N05, N15).
- **`tick()`.** The double has no background time. A lease lapses, and a superseded record
  or a dead letter decays, only when a caller runs `Queue.tick()` (N33 to N35). Each tick
  reads the clock once, holds `at = max(now, latest)`, commits `TickMovesTimeOn`, lapses
  every lease with `expires_at <= at`, then decays every entry with `expires_at <= at` in
  `TickAppliesInOrder` order, returning a `TickReport` with the lapsed leases in lapse
  order and counts of decayed superseded records and dead letters. An
  action after a lease's `expires_at` but before the tick still succeeds, which is
  branch A of [decision 0019](../docs/decisions/0019-service-runtime-tokio-and-http.md).
  [Tick order](../docs/explanation/tick-order.md) compares the two implementations.
- **The inspection seam.** `Queue.snapshot()` returns the whole committed state as one
  immutable `Snapshot`. The checker and the tests read state only through `Snapshot`;
  `_apply` checks a snapshot of its working state before it commits. Every action returns
  its specification answer: `publish` a `PublishOutcome`, `pull` a `Batch` (with
  `expires_at`), `NoPocketAvailable` or `NothingClaimed`, `ack`, `nack` and `renew` the lease's
  `expires_at`, and `release` `(pocket, lease_id)` (`PocketFate` and the ended lease's
  id) (N13, N24, N32).
  `Queue.lease_view(consumer_id)` is the `Consuming` surface's exposure of the consumer's
  active lease, carrying `lease_id` beside `pocket`, `expires_at` and `records`.

The snapshot keeps ended leases, and lists entities in the order the double stored them.
Neither is a claim about the specification. On the investigation in
`.scratch/python-double/PD07-inspection-contract.md` the maintainer ruled on two of
these shapes: an implementation may forget an ended lease, and a pocket's records are a
set, read by key. On 2026-11-24 the maintainer ruled on a third order, which is not the
snapshot's: the lease view lists held records smallest position first, and one lease end
creates its entries in that order (the specification's `HeldRecordsOldestFirst`). On
2026-12-08 (`decision 0026`, landed in `.scratch/tickets/T55-land-clock-model.md`) the maintainer
also ruled the tick's order (`TickAppliesInOrder`), breaking equal-expiry lapse ties in
grant order (the order the snapshot lists active leases in) and ordering decays by
`(expires_at, creation order)`. The walkthrough below reads a pocket's records by key,
never by their place in the snapshot.

## Walkthrough: Scenarios A to D

Scenarios A to D are the catalog's S078 to S081: four cases of a lease's end under
[decision 0020](../docs/decisions/0020-held-set-until-lease-ends.md). In each, consumer `c1` holds key `k` at rank 1 (`v1`) while a
newer rank arrives and is deferred behind it; what happens when the lease ends depends on
`c1`'s mark. The tagged tests in `tests/test_endings.py` run each scenario both ways, by
release and by lapse. Here A and C end by release and B and D by lapse.

The positions printed below start from `StartDeployment`'s first position, 0; the lease
id `528914269453437118709760` is the zero-seeded version 7 UUID `SequentialLeaseIds`
produces at `now = 0` (`ver = 7`, `var = 2`, N05). Only the lease id's strict rise and
UUIDv7 shape are the specification's.

### The setting

A queue with short TTLs and a fake clock at 0. Nothing joins: `c1` and `c2` below are the
consumer ids the calls send, each accepted the first time it is sent. `show` prints the
queue's position counter, each pocket, the named records of pocket `pk` (looked up by
key), each lease, and the superseded and dead-letter queues, field by field in the
specification's names, leaving out fields that are null.

```pycon
>>> from dataclasses import fields
>>> from pachinko_double import Config, Queue
>>> from pachinko_double.harness import FakeClock, SequentialLeaseIds, check

>>> def setting():
...     clock = FakeClock(0)
...     config = Config(lease_ttl=1_000, superseded_ttl=5_000, dead_letter_ttl=7_000)
...     queue = Queue(config, clock=clock, lease_ids=SequentialLeaseIds())
...     return queue, clock

>>> def line(entity, *leave_out):
...     return ", ".join(
...         f"{field.name}={getattr(entity, field.name)}"
...         for field in fields(entity)
...         if field.name not in leave_out and getattr(entity, field.name) is not None
...     )

>>> def show(queue, *record_keys):
...     state = queue.snapshot()
...     print("next_position:", state.next_position)
...     for pocket in state.pockets:
...         print("pocket:", line(pocket))
...     for key in record_keys:
...         record = state.record("pk", key)
...         print(f"record {key}:", "none" if record is None else line(record, "pocket", "key"))
...     for lease in state.leases:
...         print("lease:", line(lease))
...     for entry in state.superseded:
...         print("superseded:", line(entry))
...     for entry in state.dead_letters:
...         print("dead letter:", line(entry))

```

### The common start

Every scenario starts the same way. `k` at rank 1 and then `early` are published into
pocket `pk`. `PublishIntoNewPocket` allots the pocket a position and then `k` one, and
`PublishNewKey` allots `early` the next:

```pycon
>>> queue, clock = setting()
>>> queue.publish("pk", "k", 1, b"v1")
<PublishOutcome.CREATED: 'created'>
>>> queue.publish("pk", "early", 1, b"e")
<PublishOutcome.NEW_KEY: 'new_key'>
>>> show(queue, "k", "early")
next_position: 3
pocket: key=pk, status=queued, position=0, consecutive_expiries=0
record k: rank=1, payload=b'v1', position=1, status=queued
record early: rank=1, payload=b'e', position=2, status=queued

```

`c1` pulls one record. `PullClaimsFrontPocket` leases the front pocket under a new lease
that expires `lease_ttl` later, and `HoldRecord` holds the oldest record, `k`, copying
its rank and payload into `held_rank` and `held_payload`:

```pycon
>>> batch = queue.pull("c1", 1)
>>> batch.lease, batch.expires_at, [record.key for record in batch.records]
(528914269453437118709760, 1000, ['k'])
>>> show(queue, "k")
next_position: 3
pocket: key=pk, status=leased, position=0, consecutive_expiries=0
record k: rank=1, payload=b'v1', position=1, status=held, held_rank=1, held_payload=b'v1', mark=unsettled
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=active, granted_at=0, expires_at=1000

```

At 10 ms, `k` is published at rank 3. The record is held with nothing deferred, so
`DeferBehindHeldVersion` applies: `rank` and `payload` take `v3`, the held version does
not change, and `deferred_position` takes the next position, where `v3` arrived:

```pycon
>>> clock.set(10)
>>> queue.publish("pk", "k", 3, b"v3")
<PublishOutcome.SUPERSEDED: 'superseded'>
>>> show(queue, "k")
next_position: 4
pocket: key=pk, status=leased, position=0, consecutive_expiries=0
record k: rank=3, payload=b'v3', position=1, status=held, held_rank=1, held_payload=b'v1', mark=unsettled, deferred_position=3
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=active, granted_at=0, expires_at=1000

```

The scenarios repeat that start through this function:

```pycon
>>> def v3_deferred_behind_v1():
...     queue, clock = setting()
...     queue.publish("pk", "k", 1, b"v1")
...     queue.publish("pk", "early", 1, b"e")
...     lease_id = queue.pull("c1", 1).lease
...     clock.set(10)
...     queue.publish("pk", "k", 3, b"v3")
...     return queue, clock, lease_id

```

The lease's end sends a `Freed` for `k`, and the `Freed` table picks one of six rules by
whether a newer version is deferred behind `v1` and by `c1`'s mark. Scenarios A to D take
the highlighted three:

```mermaid
flowchart TD
    freed(["The Freed for k"]) --> deferred{"A newer version<br/>deferred behind v1?"}
    deferred -- "no" --> plain{"c1's mark on k"}
    deferred -- "yes" --> behind{"c1's mark on k"}
    plain -- "unsettled" --> r1["RequeueUnsettledRecord<br/>v1 queued again at its position"]
    plain -- "acked" --> r2["ConsumeAckedRecord<br/>v1 consumed, the record removed"]
    plain -- "nacked" --> r3["DeadLetterNackedRecord<br/>v1 dead-lettered, the record removed"]
    behind -- "unsettled" --> r4["SupersedeUnsettledHeldVersion<br/>v1 superseded, the newer version<br/>queued at v1's position<br/>Scenario D"]
    behind -- "acked" --> r5["ConsumeAckedVersionQueueDeferred<br/>v1 consumed, the newer version<br/>queued at its arrival position<br/>Scenario A"]
    behind -- "nacked" --> r6["DeadLetterNackedVersionQueueDeferred<br/>v1 dead-lettered, the newer version<br/>queued at its arrival position<br/>Scenarios B and C"]
    classDef scenario fill:#e8f0fe,stroke:#1a56db,stroke-width:2px,color:#000
    class r4,r5,r6 scenario
```

### Scenario A: the acked version is consumed, and `v3` is queued where it arrived

```mermaid
sequenceDiagram
    participant p as Publisher
    participant Q as Queue
    participant c1
    participant c2
    Note over p,c1: 0 to 10 ms, the common start: c1 holds k v1 under L1, v3 deferred at 3
    c1->>Q: 20 ms ack(L1, pk, k)
    Note over Q: AckMarksRecord: mark acked, expires_at 1020
    c1->>Q: 50 ms release(L1)
    Note over Q: ReleaseRequeuesPocket: lease released, pocket queued at 4
    Note over Q: Freed k meets ConsumeAckedVersionQueueDeferred: v1 consumed, v3 queued at 3
    c2->>Q: pull(10)
    Q-->>c2: early, k
```

The records of `pk` in position order, and the order `c2` pulls them in after the end:

```mermaid
flowchart LR
    subgraph before["Before the lease ends: the records of pk by position"]
        direction LR
        b1["1: k, v1 held<br/>v3 deferred at 3"] --> b2["2: early"]
    end
    subgraph after["After, the order c2 pulls in"]
        direction LR
        a2["2: early"] --> a3["3: k, v3"]
    end
    before ==> after
```

At 20 ms `c1` acks `k`. `AckMarksRecord` marks it and extends the lease; nothing is
removed yet:

```pycon
>>> queue, clock, lease_id = v3_deferred_behind_v1()
>>> clock.set(20)
>>> queue.ack("c1", lease_id, "pk", "k")
1020
>>> show(queue, "k")
next_position: 4
pocket: key=pk, status=leased, position=0, consecutive_expiries=0
record k: rank=3, payload=b'v3', position=1, status=held, held_rank=1, held_payload=b'v1', mark=acked, deferred_position=3
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=active, granted_at=0, expires_at=1020

```

At 50 ms `c1` releases. `ReleaseRequeuesPocket` ends the lease and queues the pocket at
the next position, and the `Freed` for `k` meets `ConsumeAckedVersionQueueDeferred`: `v1`
is consumed and recorded nowhere, and `v3` is queued at its arrival position, 3, behind
`early`:

```pycon
>>> clock.set(50)
>>> queue.release("c1", lease_id)
(<PocketFate.QUEUED: 'queued'>, 528914269453437118709760)
>>> show(queue, "k")
next_position: 5
pocket: key=pk, status=queued, position=4, consecutive_expiries=0
record k: rank=3, payload=b'v3', position=3, status=queued
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=released, granted_at=0, expires_at=1020, ended_at=50
>>> [record.key for record in queue.pull("c2", 10).records]
['early', 'k']

```

### Scenario B: the nacked version is dead-lettered, and `v3` is queued where it arrived

```mermaid
sequenceDiagram
    participant p as Publisher
    participant Q as Queue
    participant c1
    participant c2
    participant T as caller
    Note over p,c1: 0 to 10 ms, the common start: c1 holds k v1 under L1, v3 deferred at 3
    c1->>Q: 20 ms nack(L1, pk, k)
    Note over Q: NackMarksRecord: mark nacked, nacked_at 20, expires_at 1020
    Note over c1: c1 goes silent
    T->>Q: 1020 ms tick()
    Note over Q: LeaseLapses emits LeaseLapsed, and LeaseExpiryKeepsPocketAtFront: lease expired, count 1, pocket queued at 0
    Note over Q: Freed k meets DeadLetterNackedVersionQueueDeferred: v1 dead letter, expires_at 8020, v3 queued at 3
    c2->>Q: pull(10)
    Q-->>c2: early, k
```

The records of `pk` in position order, and the order `c2` pulls them in after the end:

```mermaid
flowchart LR
    subgraph before["Before the lease ends: the records of pk by position"]
        direction LR
        b1["1: k, v1 held<br/>v3 deferred at 3"] --> b2["2: early"]
    end
    subgraph after["After, the order c2 pulls in"]
        direction LR
        a2["2: early"] --> a3["3: k, v3"]
    end
    before ==> after
```

At 20 ms `c1` nacks `k`. `NackMarksRecord` marks it with the nack's time and extends the
lease. No dead letter appears yet:

```pycon
>>> queue, clock, lease_id = v3_deferred_behind_v1()
>>> clock.set(20)
>>> queue.nack("c1", lease_id, "pk", "k")
1020
>>> show(queue, "k")
next_position: 4
pocket: key=pk, status=leased, position=0, consecutive_expiries=0
record k: rank=3, payload=b'v3', position=1, status=held, held_rank=1, held_payload=b'v1', mark=nacked, nacked_at=20, deferred_position=3
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=active, granted_at=0, expires_at=1020

```

`c1` then goes silent, and the clock reaches the lease's `expires_at`. The tick lapses
it: `LeaseLapses` emits `LeaseLapsed`, and below the parking threshold with a record that
outlasts the lease, `LeaseExpiryKeepsPocketAtFront` ends the lease `expired`, counts one
expiry and queues the pocket at its old position. The `Freed` for `k` meets
`DeadLetterNackedVersionQueueDeferred`: `v1` becomes a dead letter with its nack's time,
and `v3` is queued at its arrival position:

```pycon
>>> clock.set(1_020)
>>> [lease.id for lease in queue.tick().lapsed] == [lease_id]
True
>>> show(queue, "k")
next_position: 4
pocket: key=pk, status=queued, position=0, consecutive_expiries=1
record k: rank=3, payload=b'v3', position=3, status=queued
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=expired, granted_at=0, expires_at=1020, ended_at=1020
dead letter: pocket=pk, key=k, rank=1, payload=b'v1', nacked_by=c1, nacked_at=20, expires_at=8020
>>> [record.key for record in queue.pull("c2", 10).records]
['early', 'k']

```

### Scenario C: `v3` is shed when `v5` arrives, and `v5` takes `v3`'s arrival position

```mermaid
sequenceDiagram
    participant p as Publisher
    participant Q as Queue
    participant c1
    participant c2
    Note over p,c1: 0 to 10 ms, the common start: c1 holds k v1 under L1, v3 deferred at 3
    p->>Q: 15 ms publish(between, rank 1)
    Note over Q: PublishNewKey: between at 4
    p->>Q: 18 ms publish(k, rank 5)
    Note over Q: Supersede: v3 shed, expires_at 5018, v5 takes deferred_position 3
    c1->>Q: 20 ms nack(L1, pk, k)
    Note over Q: NackMarksRecord: mark nacked, nacked_at 20, expires_at 1020
    c1->>Q: 50 ms release(L1)
    Note over Q: ReleaseRequeuesPocket: lease released, pocket queued at 5
    Note over Q: Freed k meets DeadLetterNackedVersionQueueDeferred: v1 dead letter, expires_at 7050, v5 queued at 3
    c2->>Q: pull(10)
    Q-->>c2: early, k, between
```

The records of `pk` in position order, and the order `c2` pulls them in after the end:

```mermaid
flowchart LR
    subgraph before["Before the lease ends: the records of pk by position"]
        direction LR
        b1["1: k, v1 held<br/>v5 deferred at 3"] --> b2["2: early"] --> b4["4: between"]
    end
    subgraph after["After, the order c2 pulls in"]
        direction LR
        a2["2: early"] --> a3["3: k, v5"] --> a4["4: between"]
    end
    before ==> after
```

At 15 ms a new key, `between`, is published, and at 18 ms `k` at rank 5. A version is
already deferred, so `Supersede` applies: `v3`, which no consumer holds, is shed to the
superseded queue at once, and `v5` takes its place and its arrival position. The held
`v1` does not change:

```pycon
>>> queue, clock, lease_id = v3_deferred_behind_v1()
>>> clock.set(15)
>>> queue.publish("pk", "between", 1, b"b")
<PublishOutcome.NEW_KEY: 'new_key'>
>>> clock.set(18)
>>> queue.publish("pk", "k", 5, b"v5")
<PublishOutcome.SUPERSEDED: 'superseded'>
>>> show(queue, "k")
next_position: 5
pocket: key=pk, status=leased, position=0, consecutive_expiries=0
record k: rank=5, payload=b'v5', position=1, status=held, held_rank=1, held_payload=b'v1', mark=unsettled, deferred_position=3
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=active, granted_at=0, expires_at=1000
superseded: pocket=pk, key=k, rank=3, payload=b'v3', reason=superseded, shed_at=18, expires_at=5018

```

At 20 ms `c1` nacks `k`, and at 50 ms releases. `v1` becomes a dead letter, its expiry
measured from the lease's end, and `v5` is queued at 3, ahead of `between` at 4:

```pycon
>>> clock.set(20)
>>> queue.nack("c1", lease_id, "pk", "k")
1020
>>> clock.set(50)
>>> queue.release("c1", lease_id)
(<PocketFate.QUEUED: 'queued'>, 528914269453437118709760)
>>> show(queue, "k", "between")
next_position: 6
pocket: key=pk, status=queued, position=5, consecutive_expiries=0
record k: rank=5, payload=b'v5', position=3, status=queued
record between: rank=1, payload=b'b', position=4, status=queued
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=released, granted_at=0, expires_at=1020, ended_at=50
superseded: pocket=pk, key=k, rank=3, payload=b'v3', reason=superseded, shed_at=18, expires_at=5018
dead letter: pocket=pk, key=k, rank=1, payload=b'v1', nacked_by=c1, nacked_at=20, expires_at=7050
>>> [record.key for record in queue.pull("c2", 10).records]
['early', 'k', 'between']

```

### Scenario D: the unsettled version is superseded at the end, and `v3` takes its position

```mermaid
sequenceDiagram
    participant p as Publisher
    participant Q as Queue
    participant c1
    participant c2
    participant T as caller
    Note over p,c1: 0 to 10 ms, the common start: c1 holds k v1 under L1, v3 deferred at 3
    Note over c1: c1 never marks k
    T->>Q: 1000 ms tick()
    Note over Q: LeaseLapses emits LeaseLapsed, and LeaseExpiryKeepsPocketAtFront: lease expired, count 1, pocket queued at 0
    Note over Q: Freed k meets SupersedeUnsettledHeldVersion: v1 superseded, shed_at 1000, expires_at 6000, v3 queued at 1
    c2->>Q: pull(10)
    Q-->>c2: k, early
```

The records of `pk` in position order, and the order `c2` pulls them in after the end:

```mermaid
flowchart LR
    subgraph before["Before the lease ends: the records of pk by position"]
        direction LR
        b1["1: k, v1 held<br/>v3 deferred at 3"] --> b2["2: early"]
    end
    subgraph after["After, the order c2 pulls in"]
        direction LR
        a1["1: k, v3"] --> a2["2: early"]
    end
    before ==> after
```

`c1` never marks `k`, and the lease lapses at its `expires_at`. The `Freed` for `k` meets
`SupersedeUnsettledHeldVersion`: `v1` is shed to the superseded queue with the lease's
end as `shed_at`, and `v3` is queued at `v1`'s position, 1, ahead of `early`. No consumer
acked or nacked `k`, so it keeps its place:

```pycon
>>> queue, clock, lease_id = v3_deferred_behind_v1()
>>> clock.set(1_000)
>>> [lease.id for lease in queue.tick().lapsed] == [lease_id]
True
>>> show(queue, "k")
next_position: 4
pocket: key=pk, status=queued, position=0, consecutive_expiries=1
record k: rank=3, payload=b'v3', position=1, status=queued
lease: id=528914269453437118709760, pocket=pk, consumer=c1, status=expired, granted_at=0, expires_at=1000, ended_at=1000
superseded: pocket=pk, key=k, rank=1, payload=b'v1', reason=superseded, shed_at=1000, expires_at=6000
>>> [record.key for record in queue.pull("c2", 10).records]
['k', 'early']

```

Every state above passed the invariant checker when it was committed, and the last one
still does:

```pycon
>>> check(queue.snapshot())
()

```
