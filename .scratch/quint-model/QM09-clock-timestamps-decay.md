---
id: QM09
title: "The clock, timestamps and decay"
status: todo
depends_on: [QM08, T41, T55]
parallel_with: [QM10, QM12, QM13]
branch: ticket/qm09-clock-timestamps-decay
estimated_size: L
---

# QM09: The clock, timestamps and decay

## Context

**Note of 2026-12-09.** T45 removed joining (decision 0027) and landed before this
ticket. A count below of steps from the empty start that includes `publisherJoins` or
`consumerJoins` is one step too many for each join it names, and a sentence that names a
join, a joined set or a publisher id speaks of a model that no longer has one. The plan
recounts every trace against the model at its base, where `pachinko_walk`'s bound is 5
(`quint/verify.txt`).

**Note of 2026-12-12.** T47 landed and gave `Queue.latest` its first value:
`StartDeployment` sets it to `earliest_timestamp()`, a floor at or before every clock
reading, taken with no clock read. The Rust holds it as `Timestamp::default()`, 0 ms,
and the double as `None`. The recommendation below, a model that starts `latest` at 0,
agrees with the Rust and is still this ticket's to settle.

The control for a config-bound mutant is ruled (T47, stop 3, 2026-12-11): `init`
requires the bound, as it requires `max_pull_batch >= 1` today, and the patch both sets
the constant out of its bound and drops that conjunct from `init`. It models a start
rule that forgets the bound, and the property over the constant catches it in state 0.
`quint/mutants/qm05-zero-pull-batch.patch` is the pattern. The three TTL mutants here
take it, each with its own `init` conjunct (`lease_ttl >= 0` and its two siblings). The
probe need not be run again: T47's hand-back quotes its four runs
(`.scratch/tickets/T47-start-rule-and-config-bounds.md`, step 7). With the constant broken and
the conjunct kept, Apalache ends in `error: reached a deadlock` at an empty `[State 0]`
and exits 1, and the recipe refuses that as a catch, even beside a cross mark on the
property's name.

**`T55` has replaced `T42` in `depends_on` (`[QM08, T41, T55]`).** `T55` landed the ruled
clock model and tick order (`docs/decisions/0026-clock-model.md`) across
`docs/specs/pachinko.allium`, the Rust crates, and the Python double, and updated
`quint/pachinko.qnt`'s comments and `// Not yet modelled` header.

After QM08 (and `T45`, which removed `PublisherJoins` and `ConsumerJoins`), the Allium
has 31 rules (`TickMovesTimeOn`, `SupersededRecordDecays`, and `DeadLetterDecays` are
owned here, `QM09`: 3 rules, 14 invariants, and 5 guarantees per `STOP 1 Q1`,
2026-12-09). This ticket adds the clock (`clock` and `latest`), every timestamp field,
the three TTLs, `TickMovesTimeOn`, both decay rules, the five `...NotAfterLatest`
invariants, the four `Timekeeping` guarantees, `ExpiryRecoversWithinTtl`, and the
Allium's time condition on lapses in place of QM08's untimed one.

**Settled by `T41`, decision 0026, and `T55`.** At commit `cf1f3f3` the Allium read
`now` without stating what `now` was or what one tick did. Both blocking `T` tickets
(`T41` and `T42`) and the implementation ticket `T55` have now landed:

- `.scratch/tickets/T41-tick-order-investigation.md` investigated the order of work inside one
  tick (`docs/explanation/tick-order.md`).
- `.scratch/tickets/T42-clock-model.md` (`docs/decisions/0026-clock-model.md`, ruled on
  2026-12-07 and 2026-12-08) and `.scratch/tickets/T55-land-clock-model.md` settled every point:
  `"Form (a), held"` (`Queue.latest` clamped with `at = max(now, queue.latest)` on
  `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`, and the eleven action
  rules, plus `TickMovesTimeOn`, with the three expiry rules consuming
  `LeaseLapsed(lease, at)`), `"State only (Recommended)"` on refusals (plus
  `T55-1` rulings on id-source claim defects and stepped id timestamps), `"Yes"` with
  `TickMovesTimeOn` on an empty tick, `"Several outcomes"`, `TickDrains`,
  `TickAppliesInOrder` (earliest `expires_at`, grant order for ties, shed entries in
  lapse order, decays superseded then dead letters by `expires_at` then creation order),
  `TickReportsLeasesAndCounts`, repeated `requires` as restatements, no change to lapse
  intent, and anchored monotonic `SystemClock`. (`T55-1` finding B3 on standalone
  `lapse`/`decaySuperseded`/`decayDeadLetter` actions vs tick-only stages sits under
  `Open points` below.)

QM10, QM12 and QM13 may run in parallel with this ticket. Each shares
`quint/pachinko.qnt` or what is generated from it, and whichever merges second rebases
and applies shared rule 11 to what the rebase changed.

- **QM10 and QM12** own the two replays. This ticket changes every earlier rule and
  adds state and steps, so if either has merged the fixtures are regenerated and that
  replay is kept green in this change. `advance` and `tick` are not in `replayStep`
  until QM11, so no fixture holds one.
- **QM13**, `.scratch/quint-model/QM13-inductive-exclusivity.md`, adds an inductive
  invariant, `LeaseExclusivityInductive`, with a `StateInRange` clause for every `var`,
  and says that whichever of QM13 and this ticket merges second extends it. If it is in
  the base, this ticket adds the clauses for the clock and the timestamps.

Step 2 reads the specification and `docs/decisions/0026-clock-model.md` at the base.
The standalone lapse/decay question (`Open points`, `T55-1` finding B3) and any
model-specific constants/properties go to step 3 without redesigning them here.

What the Allium says today, at `cf1f3f3`. Read each at the ticket's base (shared rule
1):

- **The entities.** `Lease` has `granted_at`, `expires_at` and, once ended, `ended_at`.
  `Record` has `nacked_at` while held. `SupersededRecord` has `shed_at` and
  `expires_at`. `DeadLetter` has `nacked_at` and `expires_at`.
- **The rules that stamp.** `Supersede` and `DropStalePublish` write `shed_at: now` and
  `expires_at: now + config.superseded_ttl`. `PullClaimsFrontPocket` writes
  `granted_at: now` and `expires_at: now + config.lease_ttl`. `PullWithinLease`,
  `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats` and `Renew` write
  `lease.expires_at = now + config.lease_ttl`. `NackMarksRecord` writes
  `record.nacked_at = now`, and `HoldRecord` and the four lease-end rules that queue a
  record write it null. Both release rules and the three expiry rules write
  `lease.ended_at = now` and pass it on in `Freed`. `SupersedeUnsettledHeldVersion`
  stamps `shed_at: ended_at` and `expires_at: ended_at + config.superseded_ttl`. The two
  dead-letter rules keep the record's `nacked_at` and stamp
  `expires_at: ended_at + config.dead_letter_ttl`.
- **The Lease end comment**: the three rules that create an entry "stamp it from that,
  not from their own now", where "that" is the `ended_at` their `Freed` carries.
- **Decay.** `SupersededRecordDecays` is `when: shed: SupersededRecord.expires_at <= now`,
  `ensures: not exists shed`. `DeadLetterDecays` is the same for a `DeadLetter`.
- **The config.** `lease_ttl`, `superseded_ttl` and `dead_letter_ttl`, with the comment
  above `LeaseTtlNonNegative`: "A zero TTL is admitted".
- **The Lease expiry comment**, and the guarantee `ExpiryRecoversWithinTtl`.

Read these:

- `.scratch/quint-model/README.md`: ruling 4, both blocks of "Design fixed before QM01",
  "Coverage a later ticket adds" (its last four rows), "Design points a ticket settles"
  (the row for QM09), and claim 12.
- `docs/specs/pachinko.allium` at the base, in full for every item above, and whatever
  T42's specification ticket added about `now` and a tick. The decision record T42
  wrote, under `docs/decisions/`, and `docs/explanation/tick-order.md` (created by T41).
- `.scratch/tickets/T41-tick-order-investigation.md` and `.scratch/tickets/T42-clock-model.md`, Context
  and Goal, and the hand-back of each.
- `quint/pachinko.qnt`, `quint/verify.txt` and `scripts/verify-quint.sh` (created by
  QM03), every patch under `quint/mutants/`, and the record QM02 wrote as decision 0022.
- `.scratch/quint-model/QM03-verify-recipe-and-ci.md` ("Design proposed", points 1 to 3
  and 5 to 7), `.scratch/quint-model/QM06-ack-nack-renew-lease-end.md` (the parts of a
  guarantee, and "the entries a step added"),
  `.scratch/quint-model/QM08-untimed-lapse-and-parking.md` (the untimed lapse and what
  it left for this ticket), each with its hand-back. For what the replays need,
  `.scratch/quint-model/QM10-rust-replay.md`, with its hand-back if QM10 has merged at
  the base, and `.scratch/quint-model/QM11-replay-lapses-and-time.md`, whose text is all
  there is: QM11 depends on this ticket and has not run.
- `crates/libpachinko/tests/queue/walk.rs`, for values and names only: `START` (line 46
  at `cf1f3f3`), `FORWARD_MILLIS` and `BACKWARD_MILLIS` (lines 50 and 54), `config()`
  (lines 59 to 67), `WalkStep::Advance` and `WalkStep::Tick` (lines 113 to 116), and the
  comment on `Walk::now` (lines 168 to 173).
- `crates/libpachinko/src/queue/expiry.rs`, `tick_counting` (lines 127 to 142), and
  `crates/libpachinko/src/queue.rs`, `fn now` (lines 276 to 279), only to say what QM11
  will need from the model. They decide nothing here (shared rule 1).
- `.scratch/tickets/CONVENTIONS.md` §11 and §14.

## Goal

The model has a clock that moves as the landed Allium says (`Form (a), held`: `clock`
and `Queue.latest`). Every rule that reads or writes a timestamp uses `at = max(now,
queue.latest)` and commits `queue.latest = at`, `TickMovesTimeOn` advances `latest` on
every tick, a lease lapses only when its `expires_at` has passed (`expires_at <= at`),
shed entries decay and nothing else removes one, and `advance` and `tick` are steps of
`step`. The nine timing invariants, the five `...NotAfterLatest` invariants,
`ExpiryRecoversWithinTtl`, and the four `Timekeeping` guarantees are checked properties on
`pachinko_walk` with the walk's TTLs and on a second instance with every TTL at zero. Each
of the 31 rules has its witness reached under the clock, the eleven mutants are caught,
and no line under "Not yet modelled" names QM09 any more.

`ExpiryRecoversWithinTtl` is checked as safety fragments only. That a lapse is ever
processed, and how long after `lease_ttl`, is liveness and stays excluded (decision
0022).

### Owns

| Kind | Names |
| --- | --- |
| Rules | `TickMovesTimeOn`, `SupersededRecordDecays`, `DeadLetterDecays` |
| Invariants | `NackedHasItsTime`, `OnlyNackedHasNackTime`, `ShedBeforeExpiry`, `NackedBeforeExpiry`, `GrantedBeforeExpiry`, `EndedAfterGrant`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`, `GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest` |
| Guarantees | `ExpiryRecoversWithinTtl` (as safety fragments), `TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts` |
| Partial or extended, not counted | `latest` and `at = max(now, queue.latest)` in `LeaseLapses` and the eleven action rules (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket`, `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`) beside owned `TickMovesTimeOn`, `SupersededRecordDecays`, and `DeadLetterDecays`; `at` on `LeaseLapsed(lease, at)` consumed by the three expiry rules (`LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront`, `LeaseExpiryIdlesEmptyPocket`). `MarksStandHoweverLeaseEnds` (QM08's) and `EveryDropIsVisible` (QM07's), each completed by one clause. `FiredMatchesGuards` (QM02's), for a tick. `UnansweredStepChangesNothing` (QM02's), for `advance`. Every `effect_`, read stage by stage on a tick |

## Design proposed in this ticket

Decision 0026 (ruled 2026-12-07 and 2026-12-08) and `T55` settled the clock model,
tick order, and report contract in `docs/specs/pachinko.allium`; `STOP 1 Q1` (`2026-12-09`)
settled ownership of `TickMovesTimeOn`, the five `...NotAfterLatest` invariants, and
the four `Timekeeping` guarantees; and `T55-1` (`2026-12-09`, finding B3) added the
Open point on standalone `lapse`/`decaySuperseded`/`decayDeadLetter` actions vs tick-only
stages for step 3. The proposals below remain for the maintainer at step 3 where they
go beyond what the Allium fixes (such as `pachinko_zero_ttl`, stage vs tick-only
structure, initial `latest`, and `clock` floor). They are written against the recommended
answers of QM02, QM03, QM05, QM06 and QM08.

### How the clock moves

Decision 0026 ruled `"Form (a), held"`, landed in `T55`. Neither the refusing clock nor
the one-value clock applies.

- **Time is an integer count of milliseconds.** `pachinko_walk` starts the clock at
  1,000, the walk's `START`, so an instant in a fixture is the instant the Rust stamps.
- **Two values: `clock` and `latest` (`Form (a), held`).** `clock` is what
  `advance(millis)` moves by any amount in the walk's range (`-120`..`120`), back as
  well as forwards. `latest` (`queue.latest`) is the queue's monotonic held time:
  `TickMovesTimeOn` and the fourteen rules taking `at = max(clock, latest)` (`LeaseLapses`,
  `SupersededRecordDecays`, `DeadLetterDecays`, and the eleven action rules `Supersede`,
  `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket`, `AckMarksRecord`,
  `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`,
  `ReleaseIdlesEmptyPocket`) write `queue.latest = at` and stamp from `at`, while the
  three expiry rules (`LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront`,
  `LeaseExpiryIdlesEmptyPocket`) consume `LeaseLapsed(lease, at)` without reading the
  clock. Refused actions (including equal-rank `publish` and claim-id refusals/defects) and
  the three non-clock publish rules leave `latest` untouched (`"State only (Recommended)"`,
  `2026-12-08`; `T55-1`, `2026-12-09`).
- **What `latest` is before any step reads the clock.** Decision 0026 left the first value
  of `latest` to start rules such as `T47` (the Rust initializes `latest` to
  `Timestamp::default()` = `0` ms; the double uses `None`, below every integer reading).
  Recommended: `init` sets `latest` from a constant `pachinko_walk` sets to `0` (matching
  Rust's `Timestamp::default()`), with `clock` at `1,000`. The first step that reads the
  clock moves `latest` to `clock`, and nothing stamps before a read.
- **A clock that would go below 0.** `advance` has a `WalkStep` and no Allium rule, so
  what it does to the clock is the walk's, as its range is. Recommended: an instant is
  never negative, and `advance(millis)` moves `clock` to `max(0, clock + millis)`,
  matching `walk.rs`'s `saturating_add_signed`. Alternative: an unbounded signed `clock`,
  under which negative advances cannot replay in QM11 once a trace goes below `0`.
- **What the start/floor alternatives cost.** A model that starts `latest` at `1,000`,
  or lets `clock` go below `0`, cannot be replayed over a negative advance in QM11.
- **`advance` fires no rule.** It has a `WalkStep` and no Allium rule, so `fired` is
  empty after it and `last` records it with its amount.
- **So a step can change the state with `fired` empty (`advance` alone).** On 2026-12-08
  the maintainer ruled `"Yes"` with `TickMovesTimeOn` (`open point 3`): an empty tick
  fires `TickMovesTimeOn`, so `fired` is never empty after a tick. As the README's
  second design block states, when `fired` is empty the state equals `prev` and `answer`
  is nothing, with `advance` as the single exception: after `advance`, `clock` moves to
  `max(0, prev.clock + millis)` (with `latest == prev.latest` and everything else equal);
  after any other step with `fired` empty (including every refused action and a clockless
  noop), `clock`, `latest`, and every other state field equal `prev`. The mutant
  `qm09-refused-action-moves-clock` is the control.
- **The walk's range is kept whole**: `millis` from -120 to 120. It is the walk's value,
  as the TTLs are. If the range costs more than the timeout allows, **stop** and ask
  (ruling 4); the alternative to offer is a set of amounts that still crosses each TTL.

### The constants and the instances

- `lease_ttl`, `superseded_ttl` and `dead_letter_ttl` are `const`s of `pachinko`.
  `pachinko_walk` sets them to 100, 150 and 250, the walk's `config()`.
- The three TTL invariants are properties that read only a constant, the form QM05
  recommends for `PullBatchPositive`. Each is a `val` of `pachinko`, not of an instance
  module, where QM03's helper refuses an upper-case `val`. Each has a committed mutant
  that makes the constant negative in `pachinko_walk`. If
  `.scratch/tickets/T47-start-rule-and-config-bounds.md` has landed and made the bounds the
  start rule's requirements, such a patch is expected to leave the model no start
  state, so that nothing is violated and the property it names cannot catch it. That
  is expected and not shown: it is the README's claim 17, not read and not run, and
  T47 checks it on the patch it finds. Step 2 reads T47's hand-back,
  and the three mutants then take the control T47's ruling named, as QM05's
  `qm05-zero-pull-batch` does; the checker's answer is the run that hand-back quotes,
  not this bullet. If the hand-back quotes no such run, or names no control that covers
  a config-bound mutant written after it, step 2 runs the probe on its scratch module
  (an `init` that requires a constant's bound, an instance that breaks the bound and a
  twin that keeps it, each verified with a property that is false on purpose) and
  quotes it, and the question of which control the three take goes to the maintainer
  at the **Stop** in step 3. The lines here that name the three patches, or count them
  among the eleven, change with the ruled control, whichever section holds them: their
  rows in the mutants table and in Files touched, the count of eleven, and
  in Verification the count and the three header checks among them. Each is brought to
  the ruled control before step 4 and recorded under Departures; none is dropped
  without its replacement.
- **A second instance, `pachinko_zero_ttl`.** Recommended: equal to `pachinko_walk` but
  with all three TTLs at 0, which the Allium admits. At 0 a lease is due the moment it is
  granted and an entry the moment it is made, so this is where `TickDrains` and the
  equalities of `GrantedBeforeExpiry`, `ShedBeforeExpiry` and `NackedBeforeExpiry` are
  exercised. **The cost** is a second canary, pass and 31 witnesses, since QM03's recipe
  runs every witness on every instance; step 6 measures it. So every one of the 31 rules
  must be reachable on `pachinko_zero_ttl` too. Each should be (claim D). If one is not,
  **stop** and ask: the instance is not dropped, the rule's witness is not removed, and
  the recipe is not edited to excuse it. **Alternative:** no second instance, and a line
  in decision 0022 that a zero TTL is admitted by the Allium and checked on no instance.
  The README lists the second instance among what this ticket delivers, so that ruling
  also changes the README's row, as the paragraph at the head of this section says.
  Either way decision 0022 says that mixed settings, some TTLs zero and some not, are
  checked on no instance.

### The lapse, the decays and `tick`

*(See `Open points` for the `T55-1` finding B3 question on keeping standalone `lapse`,
`decaySuperseded`, and `decayDeadLetter` actions in `step` vs tick-only stages; the bullets
below record the pre-B3 design before step 3 rules on that Open point.)*

- **`lapse(lease)` keeps its place** in `step` alone (subject to the Open point above).
  `guard_LeaseLapses` and the three expiry guards gain `lease.expires_at <= at` (with
  `at = max(now, queue.latest)` in the tick), and QM08's "Not yet modelled" line for it
  goes. Every lease end writes `ended_at`.
- **Two more model-only actions, `decaySuperseded(entry)` and `decayDeadLetter(entry)`**,
  in `step` alone (subject to the Open point above), each removing one entry of its
  queue, named by its place in the list. A decay of an entry that is not due, or of no
  entry, changes nothing. `guard_SupersededRecordDecays` and `guard_DeadLetterDecays`
  carry `expires_at <= at`. Each effect says the entry is gone and every other entry of
  both queues is there, in its order.
- **`tick` is one action, in `step`,** that commits `TickMovesTimeOn` (`latest' =
  max(clock, latest)`) and then does at that `at` what `TickDrains` and
  `TickAppliesInOrder` say: every due lapse in earliest `expires_at` then grant order,
  then every due decay (superseded then dead letters, each by `expires_at` then creation
  order), until nothing is due at that `latest`. It applies the lapse and decay
  definitions, one stage after another, and transcribes no rule again.
- **How it is shown that a tick is a composition of steps.** One
  property, `TickIsItsStages`, over `prev`: when `last` is a tick, `TickMovesTimeOn`
  first sets `latest = max(clock, prev.latest)`; then walking the due stages in
  `TickAppliesInOrder` order, each stage's guard holds in the state the stage starts from,
  the state after the last stage is the state, and nothing is due in it at that `latest`.
  A tick that finds nothing due has zero lapse/decay stages after `TickMovesTimeOn`, so
  the state equals `prev` with `latest` advanced via `TickMovesTimeOn` (`fired =
  {TickMovesTimeOn}`). Every lapse stage comes before every decay stage, and the lapse
  stages are the leases of `prev` that are due at that `latest`, each once. The landed
  Allium fixes the order (`TickAppliesInOrder`), so `TickIsItsStages` states that order
  over the walk's stages from the Allium's text rather than taking order from `last`.
  The plan shows the walk is written with the same definitions the tick/stage actions use,
  and checkpoint 2 asks it again of the diff.
- **A tick against every property that compares `prev` with the state.** After a tick
  `fired` is the union of what its stages fired. A tick's stages do not share one
  `prev` and one state: at a zero TTL a lapse inside a tick creates a dead letter that
  the same tick decays, so the entry is in neither. That touches four kinds of
  property, and the plan lists every property of the model under one of them or as
  safe:
  1. `FiredMatchesGuards`. `DeadLetterDecays` fires for an entry that was not in
     `prev`. The README already says how this is read: `fired` holds the rules whose
     guard held "in `prev`, or, for a rule later in a chain, in the state the chain had
     reached". A tick is the longest chain the model has.
  2. Every `effect_`. `effect_DeadLetterNackedRecord` looks for an entry that is not in
     the state, and a decay's effect says every other entry is still there.
  3. Every property that counts what one step added to a shed queue:
     `MarksStandHoweverLeaseEnds` clause 4, QM06's `EveryDropIsVisible_marked` and
     `HeldRecordsOldestFirst_marked`, and QM07's `EveryDropIsVisible`,
     `HeldRecordsOldestFirst` and `NothingLostWhileHeld` where they read the entries a
     lease's end made.
  4. Any property that reads the one lease `last` names.

  Recommended, in three parts, all in `quint/pachinko.qnt`:
  - Kind 1: QM02's `FiredMatchesGuards` gains a case for a tick that reads each
    stage's guard in the state the walk of the stages had reached, as the README's
    sentence says. No exemption.
  - Kind 3: QM06's two definitions of "the entries a step added", one per queue, give
    for a tick what its lapse stages made, in order, read from the walk of the stages
    and not from the two lists. The properties that use them stand unchanged.
  - Kinds 2 and 4: no exemption either. The README has `effect_<Rule>` hold whenever
    `fired` holds the rule, and names no step it may skip. So the body of each
    `effect_`, and of any property of kind 4 the plan finds, becomes one definition
    over a pair of states and the stage's arguments. On every step but a tick the
    property applies it to `prev` and the state, which is what it says today. On a tick
    it applies it to each stage that fired the rule, between the states the walk gives
    before and after that stage. No `ensures` and no frame changes its text; what it is
    read between does. The hand-back lists every effect edited this way.

  **Alternative:** each `effect_`, and any property of kind 4, holds for every step but
  a tick, through one shared definition, on the argument that each stage is a step of
  `step`, where the property is checked, and that `TickIsItsStages` shows the tick is
  exactly those stages. It is less to write, and it checks less, in three ways.
  `TickIsItsStages` recomputes the stages with the definitions the action uses, so a
  fault those definitions share passes both. A tick of k stages taken as the bound's
  last step ends where single steps arrive only k - 1 steps past the bound, and no
  effect is checked there. And it departs from the README's second design block, which
  this ticket would then edit. If it is ruled, decision 0022 says all three.
- **The order inside a tick (ruled: `TickAppliesInOrder`, 2026-12-08, landed in `T55`).**
  `docs/specs/pachinko.allium` fixes both orders (`TickAppliesInOrder`): due lapses run
  earliest `expires_at` first with equal-expiry ties broken by grant order (`"Grant
  order (Recommended)"`), shed entries across several lease ends stand in lapse order
  (`"By lapse order (Recommended)"`), and due decays run superseded records before dead
  letters, each category ordered by `expires_at` then creation order (`"Category, then
  expiry"`). Both orders are computed directly from the state, and `last` records the
  decay stages as well. `TickIsItsStages` checks `TickAppliesInOrder` over the stages
  from the Allium's text rather than reading order from `last`.
- **Several outcomes per tick (`"Several outcomes"`, 2026-12-08).** The tick is not
  atomic as a whole: `TickMovesTimeOn` advances `latest`, and each due lapse and decay
  has its own outcome. Whether standalone `lapse`/`decaySuperseded`/`decayDeadLetter`
  actions remain in `step` or move to tick-only stages is carried under `Open points`
  (`T55-1` finding B3 ruling, 2026-12-09).
- **What `answer` holds after a tick (ruled: `TickReportsLeasesAndCounts`, 2026-12-08).**
  `answer` after a tick holds the lapsed leases, in `TickAppliesInOrder` order, and two
  decay counts (`decayed_superseded`, `decayed_dead_letters`), and `TickIsItsStages`
  states that report over the walk's stages.

### What QM11 needs, either way

The README gives `advance` and `tick` in `step` to this ticket and their place in
`replayStep` to QM11. This ticket adds neither to `replayStep`. It lands them so that
QM11 can:

- **A whole tick.** QM11 maps `WalkStep::Tick` only to `tick` above: `TickMovesTimeOn`
  followed by every due lapse then every due decay (`TickDrains`) at one held `latest`.
- **The Rust's order (`T55` aligned with `TickAppliesInOrder`).** `T55` updated
  `crates/libpachinko/src/queue/leases.rs` to index active leases by `(Timestamp, u128,
  LeaseId)` using a monotonic `u128` grant sequence, so both the Rust and the model break
  equal-`expires_at` ties in grant order regardless of `LeaseId`.
- **A held two-value clock (`"Form (a), held"`, landed in `T55`).** Decision 0026
  ruled the held clock (`clock` and `latest` held via `max(clock, latest)`); `T47` owns
  the first value of `latest` (`docs/decisions/0026-clock-model.md` leaves it unspecified).
  `QM09` recommends starting `latest` at `0` ms to match Rust's `Timestamp::default()`
  (while the double uses `None`), with `clock` starting at `1,000` and `advance`
  saturating `clock` at `0`. Neither one-`now` nor a refusing clock landed, so `QM11` can
  replay negative advances once step 2 confirms initial `latest` and floor at `0` match
  the Rust.
- **Which steps move `latest`.** `T55` aligned the Rust with the Allium (`"State only
  (Recommended)"`, `2026-12-08`, and `T55-1` rulings, `2026-12-09`): `latest` moves only
  on `TickMovesTimeOn` and the fourteen rules taking `at` — never on equal-rank
  publish refusals (`S098`), other refusals, stepped id timestamps, or id-source claim
  defects.

### `ExpiryRecoversWithinTtl`, as safety fragments

One property under the Allium's name, the conjunction of these. It reads `prev`,
`last`, `fired` and the state.

1. **No lapse before `expires_at`.** For every lease active in `prev` and `expired` in
   the state: its `expires_at` in `prev` is at or before the step's held `at` (`latest`),
   and its `ended_at` is that `at`.
2. **An extension is exact.** After a step whose `fired` holds `PullClaimsFrontPocket`,
   `PullWithinLease`, `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats` or
   `Renew`, the lease concerned has `expires_at` equal to `at + lease_ttl`. Not "later
   than before": two steps at one `latest` write the same value, and a zero TTL is
   allowed.
3. **Nothing else moves it.** An active lease's `expires_at` differs between `prev` and
   the state only in a step whose `fired` holds one of those seven for it, and its
   `granted_at` never changes.
4. **What a lapse leaves.** QM08's part, `ExpiryRecoversWithinTtl_untimed`, unchanged.

| Sentence of the guarantee (landed Allium) | Fragment |
| --- | --- |
| "A consumer id whose pulls, acks, nacks and renewals all stop loses its lease at the first tick whose time is at or after the lease's expires_at: lease_ttl after the last of them, plus the wait for that tick." | 1, 2 and 3 give the safety half: not before `lease_ttl` after the last of them. That a tick occurs and the wait for it are liveness and not checked |
| "A late pull, ack, nack or renew processed before that tick extends the lease instead, and the lease then lapses at the first tick at or after the extended expires_at." | 2, and 1 read against the extended value. That a late action is answered at all is `FiredMatchesGuards` with no guard reading `expires_at`, plus the observation below |
| "When that tick ends, the lease's unsettled records and the versions deferred behind its held ones are queued and, unless the lapse parks the pocket, are pullable again at once." | 4 |
| "A pocket left with no records has nothing to recover; it parks at the threshold like any other, and below it LeaseExpiryIdlesEmptyPocket says where it goes." | 4 |

**The late action, observed once by hand.** A definition `lateRenew`, true when `fired`
holds `Renew` and the lease's `expires_at` in `prev` was at or before `now`, is observed
on `pachinko_walk` at step 8 of this ticket. It is not a rule's witness, so the recipe
does not run it.

### The clauses this ticket adds to earlier properties

- **`MarksStandHoweverLeaseEnds`**, clause 2. QM08 wrote "the state equals `prev`" with
  a named exception. It becomes: the state equals `prev` but for the lease's
  `expires_at`, which is `now + lease_ttl`, and the clock. QM06's "Not yet modelled"
  line for the lease extension goes.
- **`EveryDropIsVisible`.** QM07 wrote "no step removes one" of a shed queue's entries
  and left that clause to this ticket (its Open points). This ticket replaces it. A
  clause added beside it would still fail the first legal decay. The new clause counts
  entries by their place in the list, never by value: two identical stale publishes at
  one instant make two equal entries, and `[E, E]` becoming `[E]` is one removal that a
  test of membership does not see. For each queue the clause tells two lists apart:
  the entries the step made, in the order made, and those of them that survive the
  step. The state's list is `prev`'s list with some places deleted and the rest in
  their order, followed by the made entries that survive, in their order. A place of
  `prev`'s list, or a made entry, is deleted only if `fired` holds that queue's decay
  rule, and every deleted entry had `expires_at` at or before `now`. On every step but
  a tick nothing made is deleted, and the two lists are one. The deleted places are
  read from `last` for `decaySuperseded` and `decayDeadLetter`, which name one, and
  from the walk of the stages for a tick. On a tick an entry can be made by a lapse
  stage and deleted by a decay stage, and so be in neither `prev` nor the state: with
  no dead letter in `prev`, a tick at a zero TTL that lapses a lease with a nacked
  record makes `E` and decays it, and the state's list is empty. The walk has `E`. It
  is among the entries made, which is what the properties of kind 3 count. It is not
  among the survivors, so nothing is appended for it. And the clause on deletion asks
  of it what it asks of a place of `prev`. QM06
  put "the entries a step added" behind one definition per queue so that this is one
  place.
- **Every lease extension** (README, last row of "Coverage a later ticket adds"). One
  definition moves an existing lease's `expires_at`, and the six extending rules all
  call it. `effect_PullWithinLease`, `effect_AckMarksRecord`, `effect_AckRepeats`,
  `effect_NackMarksRecord`, `effect_NackRepeats` and `effect_Renew` each gain
  `expires_at = now + lease_ttl`, written out in each. The mutant
  `qm09-extension-does-not-extend` cuts inside that definition and names `effect_Renew`;
  for the other five the plan names the definition, which that mutant breaks. The
  grant writes its own `expires_at`, `effect_PullClaimsFrontPocket` states it, and
  `qm09-expiry-before-grant` is its mutant.

### Mutants

Each is a patch with the header QM03's format asks. Steps are counted after `init`, on
`pachinko_walk`, with the clock at 1,000 and for the ruled held two-value clock (`"Form (a), held"`).
Note that under the Sol finding B3 Open point, any patch cutting `lapse` or `decaySuperseded`
moves to the tick stage if step 3 selects tick-only stages.

| Patch | Where it cuts | Property | Shortest trace | Steps |
| --- | --- | --- | --- | --- |
| `quint/mutants/qm09-expiry-before-grant.patch` | the grant in `PullClaimsFrontPocket` writes `expires_at` as `now - lease_ttl` | `GrantedBeforeExpiry` | a publish, a pull | 2 |
| `quint/mutants/qm09-extension-does-not-extend.patch` | the definition every extension calls hands the lease back with `expires_at` as it was | `effect_Renew` | a publish, a pull, advance 50, renew | 4 |
| `quint/mutants/qm09-ack-repeat-does-not-extend.patch` | `ack`, the `AckRepeats` outcome: the extension is not called | `MarksStandHoweverLeaseEnds` | a publish, a pull of limit 1, ack, advance 50, ack | 5 |
| `quint/mutants/qm09-dead-letter-expiry-from-nack.patch` | `DeadLetterNackedRecord`: `expires_at` is `nacked_at + dead_letter_ttl` | `effect_DeadLetterNackedRecord` | a publish, a pull of limit 1, nack, advance 50, release | 5 |
| `quint/mutants/qm09-decay-before-expiry.patch` | `tick` decay stage (and `decaySuperseded` if present): the due test is dropped | `EveryDropIsVisible` | publish `k0` at rank 1 and at rank 2, tick / decay | 3 |
| `quint/mutants/qm09-lapse-before-expiry.patch` | `tick` lapse stage (and `guard_LeaseLapses` / expiry guards): the time condition is dropped | `ExpiryRecoversWithinTtl` | a publish, a pull, lapse / tick | 3 |
| `quint/mutants/qm09-now-runs-back.patch` | where a step takes `at`: it reads `clock` and not `max(clock, latest)` | `EndedAfterGrant` | a publish, advance 100, a pull, advance -100, release | 5 |
| `quint/mutants/qm09-refused-action-moves-clock.patch` | `renew`, the outcome no rule answers: the step still updates `latest` from `clock` | `UnansweredStepChangesNothing` | advance 50, a renew that names a lease never granted | 2 |
| `quint/mutants/qm09-negative-lease-ttl.patch` | `pachinko_walk` sets `lease_ttl` to -1 | `LeaseTtlNonNegative` | none: the first state | 0 |
| `quint/mutants/qm09-negative-superseded-ttl.patch` | `pachinko_walk` sets `superseded_ttl` to -1 | `SupersededTtlNonNegative` | none: the first state | 0 |
| `quint/mutants/qm09-negative-dead-letter-ttl.patch` | `pachinko_walk` sets `dead_letter_ttl` to -1 | `DeadLetterTtlNonNegative` | none: the first state | 0 |

Notes on the table.

- **The fourth row is the README's third mutant**: a dead letter's expiry measured
  from `nacked_at` instead of its lease's end. It needs the clock to move between the
  nack and the lease's end. A mutant that stamped the entry from `now` instead of
  `ended_at` would have no trace, because a lease's end is one action at one `now`.
- **The second and third need the clock to move** between the grant and the extension.
  Without the advance the mutant writes the value the model writes.
- **Four invariants have no mutant here**: `NackedHasItsTime`, `OnlyNackedHasNackTime`,
  `ShedBeforeExpiry` and `NackedBeforeExpiry`. The hand-back reports them as checked
  and not mutation-tested (shared rule 6). Each has a one-line cut (a nack that does
  not stamp; an ack that does; a shed entry or a dead letter whose expiry subtracts the
  TTL) if the maintainer asks for them at step 3; each costs one more run.
- **The eighth row is the control for the clock's exception.** The property lets the
  clock move only after `advance` (since an empty tick fires `TickMovesTimeOn`), and
  after no other step with `fired` empty. A refused lease action that moves `latest`
  is the step it must still catch; `advance 50` puts `clock` ahead of `latest` (`0` ms)
  before the refused `renew`.
- **One more cut is offered at step 3 on the same terms as the four**, for the reading
  of effects on a tick. It cuts in the walk of the stages that `tick` and
  `TickIsItsStages` both read, after a lapse stage: the pocket's count is put back to
  what it was. `TickIsItsStages` cannot see it and no single step can show it; the
  expiry rule's effect, read on that stage, must catch it.

### `--max-steps`, and what it costs

- **Proposed: 12 for `pachinko_walk`.** Under a clock a lapse needs an advance of at
  least `lease_ttl` first, so QM08's deepest witness, `witness_ReviveParkedPocket`,
  goes from 8 steps to 10, and `witness_DeadLetterDecays` needs 10 too (two joins, a
  publish, a pull, a nack, a release, three advances to cover 250 ms, a decay). QM03's
  rule for the bound is the deepest witness's depth plus two. QM08's mutant
  `qm08-parking-skipped` needs 12 on this instance. `pachinko_zero_ttl` needs no
  advance and takes the same bound.
- **The cost** is not known and is the main risk of this ticket: two more steps of
  depth, a clock in every state, an `advance` with 241 amounts, four new actions, a
  second instance and eleven mutants. Step 2 measures the recipe before the change, step 5
  after the model, step 6 with the second instance and step 7 with the mutants. The
  budget is the whole job's, and these runs are the recipe alone, on another machine:
  each figure is quoted with the durations of the setup and the installs that QM03's
  hand-back quotes from CI added, against the head-room QM03's ruling set (its ticket
  proposes 15 of the job's 20 minutes), and the hand-back says the sum is an estimate
  until the job runs. If it does not fit, **stop** and ask
  (ruling 4). The domains are not shrunk and no instance is dropped to make it fit.
- **What to offer at that stop**, none of it chosen here: a bound per run in QM03's
  recipe; the deep lapse chains reached on `pachinko_zero_ttl` only; a longer timeout.

## Claims this ticket checks

| # | Claim | Check |
| --- | --- | --- |
| 12 | The whole of `verify-quint` (every instance, witness and mutant, with setup) finishes inside the CI job's timeout. Each run being fast is not enough | steps 2, 5, 6 and 7: the wall time of `just verify-quint`, with the setup and install durations from QM03's hand-back added, quoted beside the `quint` job's `timeout-minutes` and the head-room QM03's ruling set |
| A | A `verify` accepts a step that chooses an integer from a range of 241 values and compares sums of it with other integers. Not read, not run | step 2, on a scratch module under `ai_tmp/qm09/`; step 5 for the cost |
| B | A `verify` accepts a walk over a list whose order is computed from the state (the due leases, by `expires_at` and then by grant). Not read, not run | step 2, on the same scratch module |
| C | On `pachinko_zero_ttl` one tick can create a dead letter and decay it, so the entry is in neither `prev` nor the state. Reasoned from `TickDrains` (decision 0026, 2026-12-08, landed in `T55`), not run | step 2: the plan writes the trace; step 8: observed by hand on the instance, if step 3 kept it. If step 3 ruled against the instance, the outcome recorded is "not run" |
| D | Each of the 31 rules (`TickMovesTimeOn` included) is reachable with all three TTLs at 0. Reasoned, not run | step 6: 31 witnesses observed on `pachinko_zero_ttl`, if step 3 kept the instance. If it did not, the outcome recorded is "not run" |
| E | The step counts in the mutants table and under `--max-steps` are the shortest. Counted by hand, not run | steps 5 and 7: each witness and counterexample has its length. A shorter one is recorded; one outside the bound is a finding |
| F | Every witness QM02 to QM08 reached is still reached on `pachinko_walk` once a lapse must wait for its `expires_at`, plus `witness_TickMovesTimeOn` | step 5: all 31 observed |

## Non-goals

- No liveness: nothing here shows that a lapse or a decay ever happens (decision 0022).
- No removal for capacity. `NeverRefusedForCapacity`'s eviction order stays excluded,
  so in the model only a decay removes a shed entry.
- No redesign of standalone `lapse`/`decaySuperseded`/`decayDeadLetter` actions vs
  tick-only stages (`Open points` carries the `T55-1` finding B3 question to step 3).
  The clock model, tick order, report shape and non-atomicity are read from
  `docs/specs/pachinko.allium` as landed in `T55`.
- No `advance` or `tick` in `replayStep`. QM11 extends it and maps the two steps.
  Under `crates/` and `double/` only the conditional rows of Files touched change, and
  only to keep each replay green on the regenerated fixtures.
- No change to `scripts/verify-quint.sh`, to the format of `quint/verify.txt` or of a
  patch's header, or to the `quint` job in `.github/workflows/ci.yml`. A need there is
  handed back.
- No smaller domain, and no answer to either `open question` in the Allium.

## Shared rules (QM01 to QM13)

1. **The Allium decides.** `docs/specs/pachinko.allium` is the source of truth for
   behaviour (decision 0002). The model is derived from it and from nothing else. Read
   each rule and invariant in the Allium at the ticket's base, never from a ticket's
   summary of it, a page or a chat. No ticket reads the Rust or the double to decide
   what the model does. A ticket may read them for names, for the walk's domains and
   configuration, and, in QM10 to QM12, to map steps and state.
2. **The model never leads.** A counterexample has one of three causes. The model
   transcribes the Allium wrongly: fix the model. The property transcribes the Allium
   wrongly: fix the property, against the Allium's text. The Allium is wrong or silent:
   stop, write the trace and the question under Open points, and ask the maintainer. Never
   weaken an invariant, narrow a domain, drop a rule or add a guard the Allium does not
   have to make a run pass. Never settle either `open question` in the Allium.
3. **Names are fixed.** The model is `quint/pachinko.qnt`, module `pachinko`. An
   instance is a module `pachinko_<bound>` at its foot; the first is `pachinko_walk`.
   The sum type `Rule` has one variant for each Allium rule the model has so far, spelt
   as the Allium spells it.
   A rule has `guard_<Rule>`, `effect_<Rule>` and `witness_<Rule>`. An Allium invariant
   or guarantee is a property under its Allium name; `FiredMatchesGuards` and
   `UnansweredStepChangesNothing` check the labels. The ghosts are `fired`, `last`,
   `answer` and `prev`. A mutant is `quint/mutants/<ticket>-<slug>.patch`. Top-level
   actions carry `WalkStep`'s names (`crates/libpachinko/tests/queue/walk.rs`) in lower
   camel case. The gate is `just check-quint`, the verify recipe is `just verify-quint`,
   and the trace fixtures live in `quint/traces/`.
4. **One action per cascade, and every step is total.** A pull with its `HoldRecord`
   steps is one action. A lease's end with its `Freed` rules is one action. A publish
   with the revival it causes is one action. A step that no rule answers changes
   nothing and leaves `fired` empty; from QM09, only `advance` moves the clock with
   `fired` empty, because a `tick` with nothing due fires `TickMovesTimeOn`. No guard
   and no effect on the state reads a ghost.
5. **The domains are a ruling.** `pachinko_walk` has the walk's domains and
   configuration: 2 payload tags, 3 consumers, 3 pockets, 3 record keys, ranks 0 to
   3, pull limits -1 to 3 (-1 and 0 until QM05), `max_pull_batch` 2 and
   `max_consecutive_expiries` 2. A ticket
   that cannot verify at these inside the CI job's timeout stops and asks. It does not
   shrink a domain or drop an instance. QM03 sets each instance's `--max-steps`; a
   later ticket may raise it and never lowers it.
6. **Verified means this.** From QM03 on, `just verify-quint` shows all of it. `Canary`
   is violated on every instance. Every property passes on every instance, each named
   on the command line. Every rule the ticket owns has its witness reached. Every
   mutant the ticket lists typechecks and is caught by the one property it names, which
   may be any property the recipe checks, and which the unchanged model's pass on that
   instance shows to hold at the same bound. Each check fails closed: zero instances, a
   witness not reached, a patch that does not apply, a mutant that survives, a mutant
   caught by another property, and an error or a deadlock read as a catch are all
   failures. QM02 shows the same by hand for one witness and one mutant. An owned
   invariant that no listed mutant aims at is reported in the hand-back as checked and
   not mutation-tested.
7. **No clock before QM09.** QM02 to QM08 add no `now`, no timestamp field and no TTL.
   While the model has no clock, a specification change that only says when something
   is due changes nothing in the model, as long as the untimed lapse still covers it.
8. **What the model lacks is written down.** A behaviour the Allium allows and the
   model does not yet have is one line in the model's header comment, under "Not yet
   modelled", naming the ticket that adds it. That ticket deletes the line. A property
   that would fail only because of such a gap carries the gap as a named exception, and
   the same ticket removes the exception. A property is transcribed whole, conditions
   included, even where a condition is always true so far.
9. **Quint runs through the recipe.** Every Quint command is `just quint <args>`, run
   from the repository's root, never a bare `quint` on `PATH`. A claim about the CLI's
   behaviour is checked by running the pinned CLI and quoting its output, never from
   memory or from a page.
10. **The network is named, and the checker is the pinned one.** `just initialize`,
    `just install-quint`, `just install-apalache` and `just install-quint-evaluator`
    reach the network, and each is a named, authorised step in the ticket that runs it
    (`.scratch/tickets/CONVENTIONS.md` §11, "Network"). `just check` reaches none. No step lets
    Quint download anything itself. Before any `verify` run by hand, show that nothing
    is listening on `localhost:8822`; never pass a `--server-endpoint` other than
    `verify-quint`'s own `localhost:<free port>`; never run a `verify`, or any other
    `just quint` command that needs the evaluator, while `just install-apalache` or
    `just install-quint-evaluator` runs; and never run a `verify` by hand while another
    worktree runs one by hand. `just verify-quint` picks and probes a free port of its
    own for each run (QM03, ruling 6). A `verify` talks to an Apalache server over the
    loopback interface, so a network denial used as evidence for a `verify` denies the
    external network and allows loopback, and its negative controls are §11's two `curl`
    commands.
11. **One change carries the model and what depends on it.** A change to
    `quint/pachinko.qnt` re-cuts every mutant patch it breaks, keeping the mutation and
    the property it names, and runs `just verify-quint` when `just quint-needed` prints
    `verify-quint=true` (canonical one-line conditional; or reuses a standing quoted run
    via `just quint-needed tree <commit>`, decision 0028).
    Once `quint/traces/` exists it also regenerates the fixtures, before any gate runs,
    because `just check-quint` then compares the model's hash, and keeps both replays
    green: the Rust test in `just test` and, once QM12 has landed, `just python-double`. A
    field or a step the model gains is either mapped in each replay or added to that
    replay's list of what it does not compare, naming the ticket that will map it. A step
    on a replay's list ends that replay of every trace that holds it, so a ticket lists a
    step only with the maintainer's answer on which ticket maps it. The patches, the
    fixtures, their generator and the replays are in the Files touched of every ticket
    that changes the model, and the hand-back lists each patch re-cut. A change to
    `docs/specs/pachinko.allium` that touches a modelled rule, invariant or guarantee
    updates the model in the same change, runs `just check-quint`, and runs
    `just verify-quint` when `just quint-needed` prints `verify-quint=true` (decision 0028).
12. **Files.** Edit only the files the ticket lists, plus its own `status:` line and
    hand-back notes. A shared file is listed as `shared, own lines`. A change needed
    elsewhere is handed back, not made (`.scratch/tickets/CONVENTIONS.md` §11). Scratch goes in
    `ai_tmp/<ticket>/` and is never committed.
13. **Evidence, and the series base.** Each quoted output is headed by the commit it ran
    at and shows its exit status. A check that passes by printing nothing follows its
    positive control (`.scratch/tickets/CONVENTIONS.md` §11, "Quoted evidence names its commit"
    and "Checks fail closed"). Where §11 says `main`, read the series base the
    maintainer named: for the worktree's start, for the closing fetch and merge, and
    for the evidence quoted afterwards. Pushing and opening a pull request are
    separately authorised.

## Adversarial review

This ticket runs `.scratch/tickets/CONVENTIONS.md` §14 at each checkpoint it marks: its phases,
its two lenses, its two rounds at most, its scope guard and its record. These deltas
apply, and every ticket of the series carries them word for word.

- **Reviewer.** Codex, Sol, which is `codex exec -m gpt-6.2-sol`. The maintainer named
  Sol for this series on 2026-11-25, in place of the model §14 prints. Confirm
  `codex exec --help` on the day, as §14 asks. Fall back to a fresh-context
  `claude-opus-5-5` subagent only if `codex` is not on `PATH`, and say so in the
  hand-back notes.
- **A usage limit is not a clean review.** If a Codex log ends in a usage-limit error,
  the lens is incomplete. Stop and ask the maintainer whether to wait or to use the
  fallback. Never record it as "no findings".
- **Command.** Run this from the worktree, once per lens:

  ```sh
  dir="$PWD/ai_tmp/review/<id>-<n>"
  mkdir -p "$dir"
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
    -o "$dir/last-<lens>.md" "<brief>" \
    < /dev/null >| "$dir/log-<lens>.txt" 2>&1 &
  pid=$!
  wait "$pid"
  echo "exit $?"
  ```

  `<id>` is the ticket id, `<n>` the checkpoint's number, and `<lens>` the lens. A
  second round uses `<lens>-2` in all three names. `< /dev/null` closes stdin; without
  it the run waits forever. `-o` holds only the last message. `>|` is for a shell with
  `noclobber`. Under `-s read-only` Codex cannot write files, so the brief tells it to
  put its complete findings in its final message, and the runner copies
  `last-<lens>.md` to `findings-<lens>.md` under a first line `Source: last-message`.
  If §14 on the ticket's base already prints a command that redirects stdin from
  `/dev/null`, use §14's, with Sol's model.
- **Completion.** A lens is complete when its process, followed by the process id the
  command captured, has exited 0 and `last-<lens>.md` is not empty. Never wait on a
  file name or a `pgrep` pattern, which can match a run in another worktree. A lens
  that exits non-zero or leaves an empty file runs again, once; a second failure stops
  the ticket.
- **Lenses.** `conformance` and `breakage`, as §14 defines them. A checkpoint marked
  "with a design lens" adds a third reviewer, `design`: does the model say what the
  Allium says, is anything the Allium allows missing without being listed under "Not
  yet modelled", and could a property hold for a reason other than the one claimed.
- **Brief.** It gives the ticket's path, `.scratch/tickets/CONVENTIONS.md`,
  `docs/specs/pachinko.allium`, the checkpoint's questions, and the artefact. At a plan
  checkpoint the artefact is the plan file. At a checkpoint on a model or a recipe it
  is the files the ticket names there, with the output of the controls run so far. At
  a diff checkpoint it is `git diff "$base"...HEAD` plus the uncommitted changes.
  `base` is the commit step 1 records. The brief never gives the author's reasoning or
  the hand-back's conclusions.
- **Triage and apply.** Separate fresh subagents check each finding by a command or a
  read and write `ai_tmp/review/<id>-<n>/verdicts.md`. They apply valid fixes one
  writer at a time. Before the lead runs `just check` or `just verify-quint`, it
  confirms every writer has stopped.
- **After the last checkpoint.** A merge or a rebase onto the series base, or a fix made
  after the last checkpoint, as after a red CI run, that changes a file under the
  ticket's Files touched was not reviewed. The agent shows that diff
  at the push stop and asks whether the last checkpoint runs over it first.
- **Network.** Each checkpoint authorises its model call (§11, "Network").

`<id>` is `QM09`. Checkpoints:

1. The plan, `ai_tmp/qm09/plan.md`, with the conformance, breakage and design lenses,
   in step 3, before any earlier rule is changed. A **Stop** for the maintainer's
   ruling follows it.
2. The diff, with the conformance, breakage and design lenses, in step 10, before the
   final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/pachinko.qnt` | shared, own lines | if the tree this ticket lands on holds QM13's `StateInRange`, at the base or after the closing merge or rebase, its clauses for the new state; QM02's `FiredMatchesGuards`, which gains the tick's case; QM06's two definitions of the entries a step added, which gain the tick's reading; QM02's `UnansweredStepChangesNothing`, completed for `advance` alone; the body of every `effect_` as a definition over a pair of states, applied stage by stage on a tick; the clock (`clock` and `latest`), the timestamp fields and the three constants; the stamps and `at = max(now, queue.latest)` in every rule that reads or writes time, and their effects; `at` on `LeaseLapsed` and the lapse's time condition; three variants of `Rule` (`TickMovesTimeOn`, `SupersededRecordDecays`, `DeadLetterDecays`) and four of `Step`; `tick` (and any stage helpers resolved via Open points); `guard_`, `effect_` and `witness_` for the three owned rules; the nine timing invariants, the five `...NotAfterLatest` invariants, `ExpiryRecoversWithinTtl`, the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `TickIsItsStages`; the clauses added to earlier properties; `pachinko_zero_ttl`; every "Not yet modelled" line that names QM09 removed |
| `quint/mutants/qm09-expiry-before-grant.patch` | new | the mutant of that name |
| `quint/mutants/qm09-extension-does-not-extend.patch` | new | the mutant of that name |
| `quint/mutants/qm09-ack-repeat-does-not-extend.patch` | new | the mutant of that name |
| `quint/mutants/qm09-dead-letter-expiry-from-nack.patch` | new | the mutant of that name |
| `quint/mutants/qm09-decay-before-expiry.patch` | new | the mutant of that name |
| `quint/mutants/qm09-lapse-before-expiry.patch` | new | the mutant of that name |
| `quint/mutants/qm09-now-runs-back.patch` | new | the mutant of that name |
| `quint/mutants/qm09-refused-action-moves-clock.patch` | new | the mutant of that name |
| `quint/mutants/qm09-negative-lease-ttl.patch` | new | the mutant of that name |
| `quint/mutants/qm09-negative-superseded-ttl.patch` | new | the mutant of that name |
| `quint/mutants/qm09-negative-dead-letter-ttl.patch` | new | the mutant of that name |
| `quint/mutants/` | shared, own lines | every earlier patch, re-cut with its mutation and its property kept, since every earlier rule changes (shared rule 11) |
| `quint/verify.txt` | shared, own lines | `pachinko_walk`'s bound, and a line for `pachinko_zero_ttl` |
| `quint/traces/` | shared, own lines | only if the tree this ticket lands on holds `quint/traces/`, at the base or after the closing merge or rebase: the fixtures regenerated by `just quint-traces`, never by hand, before any gate runs (shared rule 11) |
| `scripts/quint-traces.py` | shared, own lines | the fixtures' generator, created by QM10; on the same condition, and only if a rule this ticket adds is one `replayStep` reaches, which neither decay rule nor `TickMovesTimeOn` is before QM11 adds `tick` to `replayStep`: no edit is expected; any edit made is recorded under Departures |
| `crates/libpachinko/tests/queue/walk/replay.rs` | shared, own lines | on the same condition: the model's `clock` and `latest` (`now`), added to the list of what is not read from the fixture, naming QM11; the timestamp rows stay, as QM10 wrote them. Created by QM10 |
| `crates/libpachinko/tests/queue/walk/model/trace.rs` | shared, own lines | on the same condition, and only if the decoder refuses a state with the new fields: the fields accepted and not read. Created by QM10 |
| `double/tests/test_replay.py` | shared, own lines | only if the tree this ticket lands on holds `double/tests/test_replay.py`, at the base or after the closing merge or rebase: the timestamps and `latest` leave its exclusion list and are compared (`Snapshot.latest`), and the double's `FakeClock` starts at the first state's `clock`. Created by QM12 |
| `docs/decisions/` | shared, own lines | in the record QM02 wrote as decision 0022 only: how the model's clock follows the landed Allium; `ExpiryRecoversWithinTtl`'s fragments and the sentences not checked; the zero-TTL instance and the mixed settings checked nowhere; how each kind of property is read on a tick, and for any exemption a ruling grants, what it leaves unchecked; how `UnansweredStepChangesNothing` reads `advance` |
| `.scratch/quint-model/QM09-clock-timestamps-decay.md` | ticket | `status:` and the hand-back notes; and, only if a ruling at step 3 differs from a recommended answer or T47's ruling replaced the config-bound control, the sentences of the Goal, "Design proposed", "Claims this ticket checks", Files touched, the steps, acceptance and Verification it changes, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | QM09's Status cell; and, only if a ruling at step 3 differs from a recommended answer, the sentences it changes |
| `.scratch/quint-model/QM*.md` | shared, own lines | Only if a ruling at step 3 differs from a recommended answer: the sentences it changes in the later tickets the README's index names |

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm09-clock-timestamps-decay`
   from the series base the maintainer names, once `QM08`, `T41` and `T55` have merged
   there, and record the base's full commit id as `base`. `git ls-files .scratch/quint-model/`
   must list the README and this ticket. Run `just initialize` (network, authorised).
   Run `just check` on the untouched worktree and quote its last line, headed by the commit.
2. **Read what landed, before writing.** Write `ai_tmp/qm09/landed.md`: confirm the ruled
   entries from `docs/decisions/0026-clock-model.md`, `T55`, and `docs/specs/pachinko.allium`
   (`Form (a), held` with `Queue.latest`, `LeaseLapses`, `SupersededRecordDecays`,
   `DeadLetterDecays`, and the eleven action rules taking `at` + `TickMovesTimeOn`, with the
   three expiry rules consuming `LeaseLapsed(lease, at)`, `TickDrains`,
   `TickAppliesInOrder`, `TickReportsLeasesAndCounts`, five `...NotAfterLatest`
   invariants, repeated `requires` as restatements, and no change to lapse intent). Then
   read the model and the hand-backs of QM03 and QM05 to QM08; record the bound, the
   lease-end definition, the "Not yet modelled" lines naming QM09 (including line 39
   added by `T55`), and whether `replayStep`, `quint/traces/`, `double/tests/test_replay.py`
   and `StateInRange` exist. Count the variants of `Rule` (expect 28 before adding QM09's
   3 rules `TickMovesTimeOn`, `SupersededRecordDecays`, and `DeadLetterDecays`, giving
   the landed module's 31 rules) and name any T ticket behind a difference. Obtain the
   baseline wall time: if a quoted green `just verify-quint` run on the series base
   stands for this tree (`just quint-needed tree <commit>` prints `verify-quint=false`,
   decision 0028), use its quoted wall time; otherwise show nothing listens on
   `localhost:8822`, run `just verify-quint` and quote its exit status and wall time. Here
   and in every later step, each `verify` run by hand follows a port probe of its own,
   the one Verification writes out (shared rule 10); `just verify-quint` picks and probes
   a port of its own for each run (QM03, ruling 6). Run claims A and B on a scratch module
   through `just quint`. Then write `ai_tmp/qm09/plan.md`:
   - the clock: `clock` and `latest` (`now`), `advance`, `TickMovesTimeOn`, and the
     fourteen rules taking `at = max(now, queue.latest)` (`LeaseLapses`,
     `SupersededRecordDecays`, `DeadLetterDecays`, and the eleven action rules) and writing
     `queue.latest = at`, each beside the Allium's line; what `latest` is before any
     step reads the clock (`0` ms matching Rust `Timestamp::default()`), and `advance`'s
     saturation at `0`; and `UnansweredStepChangesNothing` as the README words it (`advance`
     alone moves only `clock` with `fired` empty);
   - the property (or step 3 ruling) that fails when an answered step that reads the
     clock leaves `latest` as `prev` had it although `clock` was ahead of it, with its
     trace (a forward `advance`, then the step);
   - each of the three owned rules (`TickMovesTimeOn`, `SupersededRecordDecays`,
     `DeadLetterDecays`) and each rule that gains `at` or a stamp, the Allium's text
     beside the planned action, `guard_` and `effect_`;
   - `tick` (and how the Open point on standalone `lapse`/`decaySuperseded`/
     `decayDeadLetter` vs tick-only stages is proposed), its stages, `TickAppliesInOrder`,
     `TickReportsLeasesAndCounts`, and `TickIsItsStages` stating the Allium's order;
   - the five `...NotAfterLatest` invariants, `TimeNeverDecreases`, `TickDrains`,
     `TickAppliesInOrder`, `TickReportsLeasesAndCounts`, and the nine timing invariants
     with `ExpiryRecoversWithinTtl`, each with the ghosts it reads;
   - each mutant as a diff against the base's model, with its property, its instance
     and its trace;
   - each earlier patch and whether it must be re-cut;
   - every property of the model, marked safe under a tick or put under one of the
     four kinds of "Design proposed", with the trace at zero TTLs that decides it;
   - each "Not yet modelled" line removed;
   - the bound, with each witness's depth under the clock;
   - if the tree holds QM13's `StateInRange`, the clauses it gains.
3. **Adversarial review** (checkpoint 1, `.scratch/tickets/CONVENTIONS.md` §14: conformance,
   breakage and design, over `ai_tmp/qm09/plan.md` with `ai_tmp/qm09/landed.md`, before
   any earlier rule is changed). Questions:
   - Does `ai_tmp/qm09/landed.md` or the plan state anything about the clock that the
     Allium at the base does not say? Can `latest` decrease on any planned step, or a
     refused step (or claim failing on an id-source defect) move it?
   - With `clock` ahead of `latest` after a forward `advance`, would a pull, an ack, a
     nack or a renew that is answered and leaves `latest` at `prev`'s value fail a planned
     property, and which one?
   - Take a tick on `pachinko_zero_ttl` that lapses a lease with a nacked record. Which
     properties of the model read `prev`, the state, `last` or the entries a step
     added in a way that fails on it, and does the plan list every one?
   - Is every stamp in the plan the Allium's expression, and is every entry a lease's
     end makes stamped from `ended_at`?
   - Does `tick` commit `TickMovesTimeOn`, drain every due lapse and decay (`TickDrains`)
     at one `latest`, follow `TickAppliesInOrder` (earliest `expires_at`, grant order,
     shed entries in lapse order, decays by category and `(expires_at, creation_order)`),
     and set `answer` per `TickReportsLeasesAndCounts`? Would taking due leases in another
     order fail `TickIsItsStages`?
   - With `fired` empty, does `UnansweredStepChangesNothing` let only `advance` change
     `clock` (since an empty tick fires `TickMovesTimeOn` and no refused step moves
     `clock` or `latest`)?
   - Is any `effect_` planned to skip a tick, and if the ruling may allow it, does the
     plan say what is then left unchecked?
   - Could a fragment of `ExpiryRecoversWithinTtl` hold because no trace inside the
     bound moves the clock past a TTL?
   - Does each mutant have a trace on which it differs from the model?

   Then **stop** for the maintainer's ruling on "Design proposed" and on the Open point for
   standalone `lapse`/`decaySuperseded`/`decayDeadLetter` actions vs tick-only stages,
   with the findings in hand, and record it. No tracked file changes before the ruling.
   If it differs from a recommended answer, make the edits the head of "Design proposed"
   lists, to this ticket, the README and the later tickets, before step 4, and list each
   in the hand-back.
4. **Red.** Add the clock (`clock` and `latest`), the fields, the constants in
   `pachinko_walk`, every stamp, `advance`, `TickMovesTimeOn`, the five
   `...NotAfterLatest` invariants, `TimeNeverDecreases`, the nine timing invariants,
   `ExpiryRecoversWithinTtl`, and the decay rules' variants, guards, effects and
   witnesses, leaving the lapse untimed (pending step 3's Open point on standalone
   lapse/decay vs tick-only stages) and adding no decay action and no `tick`. Complete
   `UnansweredStepChangesNothing` for `advance` here, as ruled: left as it was, it fails
   on the first `advance` and the red run shows that instead of the lapse. Before either
   gate, bring what reads the model up to it (shared rule 11), here and after every later
   edit of the model. QM03's ticket proposes a recipe that applies every patch before it
   verifies anything, and every earlier rule changes: re-cut every earlier patch now, or
   the run stops at "does not apply". And if the tree holds `quint/traces/`, run
   `just quint-traces`, before any gate (shared rule 11): QM10 makes
   `just check-quint` refuse a model whose hash is not the manifest's, and ends
   `just verify-quint` on a diff of the regenerated fixtures. Bring each replay that
   exists up here too, before the next gate: `just test`, and `just python-double`
   where `double/tests/test_replay.py` exists, pass on the regenerated fixtures, with a
   field or a step the model gained mapped or listed as shared rule 11 says. Step 8
   then holds their controls. `just check-quint` passes. `just verify-quint` fails.
   By hand, in the shape of QM03's point 7 less `--server-endpoint` (shared rule 10: a
   run by hand uses 8822), each after the port probe, quote: `ExpiryRecoversWithinTtl`
   violated on a trace that lapses a lease before its `expires_at`, and both decay
   witnesses unreached. A recipe that passes here is a finding against it: stop.
5. **Green.** Give the lapse its time condition (`expires_at <= max(now, queue.latest)`).
   Add `tick` (and the decay actions/stages as step 3 rules the Open point),
   `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`, `TickIsItsStages`,
   the tick's case in `FiredMatchesGuards`, in
   `UnansweredStepChangesNothing` and in every `effect_`, and
   the tick's reading of "the entries a step added". Complete the two earlier
   properties. If the tree holds QM13's `StateInRange`, extend it. Re-cut every earlier
   patch this step breaks, and regenerate the fixtures if they exist, as at step 4.
   Set the bound. Show the port free, run `just verify-quint` through the canonical
   one-line conditional on `just quint-needed branch "$base"` (decision 0028) and quote it:
   `Canary` violated, every property passing, all 31 witnesses observed (claim F),
   every earlier mutant caught. Quote the wall time beside the `quint` job's
   `timeout-minutes`, counted as "`--max-steps`, and what it costs" says. If it does
   not fit, **stop** and ask.
6. **The second instance**, unless step 3 ruled against it, in which case this step is
   the line in decision 0022 and nothing else. Add `pachinko_zero_ttl` and its line in
   `quint/verify.txt`,
   and regenerate the fixtures if they exist: the model's file changed.
   Show the port free, run `just verify-quint` through the canonical one-line conditional
   on `just quint-needed branch "$base"` (decision 0028) and quote, for that instance: `Canary`
   violated, every
   property passing, 31 witnesses observed (claim D). Quote the wall time. If a rule is
   unreachable or the recipe no longer fits, **stop** and ask.
7. **Mutants.** Add the eleven patches. Show the port free. Run `just verify-quint`
   through the canonical one-line conditional on `just quint-needed branch "$base"`
   (decision 0028); for each, quote from its output: the
   patch applied, the mutant typechecked and the named property violated. The unchanged
   model's pass on the mutant's instance, quoted at steps 5 and 6, is what shows each
   named property holds at the same bound (shared rule 6). Record each
   counterexample's length (claim E). Quote the wall time.
8. **Controls.** By hand, through `just quint`, the port shown free first:
   - `lateRenew` is observed on `pachinko_walk`, and claim C's trace on
     `pachinko_zero_ttl` if step 3 kept that instance, each from a scratch copy that
     defines the observation.
   - **The replays** (shared rule 11). If the tree holds `quint/traces/`: `replayStep`
     is unchanged in the diff. Run `just quint-traces`, then `just quint-traces diff`,
     which QM10's ticket proposes as the read-only comparison of a fresh generation
     with the fixtures in the tree: it must exit 0. The control names no earlier run,
     so it holds when the fixtures first arrive in the closing merge and after the
     header's edit at step 9. The fixtures now carry `latest`/`now` and
     the timestamps, every stamp at the start instant or a TTL after it, since no step
     of `replayStep` moves the clock; no fixture holds an `advance`, a `tick`, a lapse
     or a decay. Keep the Rust replay green: add the new state to its list of what is
     not read from the fixture, naming QM11, which maps the timestamps and the two
     steps. This is a change to Rust under `crates/`, so `AGENTS.md`'s block for it
     applies: use the `rust-change` skill, and run `just fmt-check`, `just clippy` and
     `just test`. If the tree holds `double/tests/test_replay.py`: bring it
     to the case its ticket describes for "QM09 is in the base and QM11 is not", and
     run `just python-double`. Any other change a replay needs is handed back.
9. **Words.** Add the lines to decision 0022. Remove every "Not yet modelled" line that
   names QM09. The header is part of the model's file, so this is an edit of the model:
   if the tree holds `quint/traces/`, run `just quint-traces` after it and before the
   next gate, and re-cut any patch it moved. Run `just check-docs`.
10. **Adversarial review** (checkpoint 2, `.scratch/tickets/CONVENTIONS.md` §14: conformance,
    breakage and design, over `git diff "$base"...HEAD` plus the uncommitted changes,
    before the final commit). Questions:
    - Is there a rule in the Allium that stamps a time and has no stamp, or no clause
      in its effect, in the diff?
    - Is any `effect_`, or any other property, not checked on a stage of a tick, so
      that a broken `lapse` or decay could hide inside one? Does `TickIsItsStages` state
      `TickAppliesInOrder` directly without taking order from `last` alone? Are
      the tick's stages the definitions the single actions/stages call? Does `tick` apply
      its stages in `TickAppliesInOrder` order?
    - Does `step` offer `advance` for every amount from -120 to 120 and `tick` whatever
      the state holds?
    - Under the held two-value clock (`"Form (a), held"`), with `clock` ahead of `latest`
      in `prev`, does a property fail on an answered pull, ack, nack or renew that leaves
      `latest` as `prev` had it?
    - With `fired` empty, does `UnansweredStepChangesNothing` let anything change but
      the clock, and the clock by anything but the amount an `advance` names?
    - Does each re-cut patch still make the mutation its name says, against the
      property it named before?
    - Could `EndedAfterGrant` or `GrantedBeforeExpiry` hold only because no trace
      inside the bound steps the clock back?
    - Is any decay, eviction or other removal of a shed entry possible outside the two
      decay rules?
    - Does decision 0022 say which sentences of the guarantee are not checked, and
      which TTL settings no instance has?
    - Is the body of each `witness_<Rule>` this ticket adds `fired.contains(<Rule>)` and
      nothing else? The helper of `just verify-quint` refuses any other body (QM03,
      ruling 4); the question is whether each rule has its witness.
11. **Commit and hand back.** Commit the work. Rerun Verification and quote it, headed
    by the full commit id. Set `status: done` here and in
    `.scratch/quint-model/README.md`, write the hand-back notes, with each patch re-cut
    listed and each sentence step 3's ruling changed in this ticket, the README or a
    later ticket listed, and commit the record. Then run `just check` once more, on the
    record's commit, and show its last line and an empty `git status --short`. If it
    fails, fix the notes, commit again and run it again; never amend the work's commit.
    Before asking to push, fetch (network,
    authorised), merge or rebase onto the series base, and apply shared rule 11 to
    whatever that brought in (QM10, QM12 or QM13 may have merged meanwhile). Read again,
    against the merged tree, every condition here that turns on the tree holding
    `quint/traces/`, `double/tests/test_replay.py` or QM13's `StateInRange`. If the
    merge brought `StateInRange` in, add its clauses for the clock and every timestamp
    now, as step 5 does; that is an edit of the model, so re-cut and regenerate as at
    step 4. If it brought the fixtures or the double's replay in, do
    step 8's replay work now, regenerating the fixtures before any gate. Commit what
    these edits changed, as work and apart from the record, before the reruns:
    Verification runs after a commit and ends on an empty `git status --short`, which
    a tree holding those edits uncommitted fails. Then rerun
    `just check`
    and Verification, and requote both (`.scratch/tickets/CONVENTIONS.md` §11, "Green"; shared
    rule 13). If the base had moved, the quotes already committed are stale
    (§11, "Quoted evidence names its commit"): put the fresh ones in the hand-back,
    headed by the commit they ran at, which is the merged commit or the work committed
    on top of it, commit that record, and run `just check` on it once
    more, with an empty `git status --short`, as after the first record.
    If the merge or rebase changed a file under Files touched, or work was committed
    after it, checkpoint 2
    did not see that change: show its diff at the stop and ask whether it is reviewed
    before the push. **Stop** before pushing or opening a pull request: both need
    authorisation (`.scratch/tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- `ai_tmp/qm09/landed.md` is quoted in the hand-back: every ruling with the line that
  states it, and every point still open marked open.
- `just check-quint` passes, quoted.
- `just verify-quint` passes, quoted: on `pachinko_walk` and on `pachinko_zero_ttl`,
  `Canary` violated, every property named and passing (the nine invariants below, the five
  `...NotAfterLatest` invariants, `ExpiryRecoversWithinTtl`, and the four `Timekeeping`
  guarantees), and all 31 witnesses observed, `witness_TickMovesTimeOn`,
  `witness_SupersededRecordDecays` and `witness_DeadLetterDecays` among them.
- Each of the eleven mutants typechecks and is caught by the property the mutants table
  names, quoted, and every earlier mutant is still caught. The hand-back lists every
  patch re-cut.
- Step 4's red run is quoted: `ExpiryRecoversWithinTtl` was violated by the untimed
  lapse, and the decay witnesses were unreached.
- The wall time of `just verify-quint` before the change, after the model, with the
  second instance and with the mutants is quoted beside the `quint` job's
  `timeout-minutes`, each with the setup and install durations from QM03's hand-back
  added. No bound is lower than at `base`.
- No domain of `pachinko_walk` is smaller than at `base`, and `advance` ranges over
  -120 to 120, shown by the diff of the instance.
- The header's "Not yet modelled" list has no line naming QM09.
- Every lease extension's effect states `expires_at = now + lease_ttl`, and the
  hand-back names the one definition they call.
- `TickIsItsStages` passes on both instances, and quotes the clause stating
  `TickAppliesInOrder` (earliest `expires_at`, grant order for ties, shed entries in
  lapse order, decays superseded then dead letters by `expires_at` then creation order).
- The hand-back lists every property of the model as safe under a tick, read stage by
  stage on one, or reading the tick's own entries, as the plan did. A property exempt
  from a tick is there only by the ruling at step 3, with what that leaves unchecked.
- `UnansweredStepChangesNothing` is quoted as the README words it: with `fired` empty,
  nothing but the clock differs from `prev`, and only after `advance` (since an empty tick
  fires `TickMovesTimeOn`). `qm09-refused-action-moves-clock` is caught by it.
- The hand-back says what `latest` is before any step reads the clock and what `advance`
  does at 0, as ruled, and what that leaves QM11 able to replay.
- Under the held two-value clock (`"Form (a), held"`), the hand-back records the step 3
  ruling on the property that fails when an answered step leaves `latest` as `prev` had
  it although `clock` was ahead of it (or notes why none is required).
- `EveryDropIsVisible` no longer holds QM07's "no step removes one", and its clause on
  removal counts places, shown by quoting it.
- If the tree this ticket lands on holds QM13's `StateInRange`, at the base or after
  the closing merge or rebase, its inductive run passes inside `just verify-quint`,
  with the clauses this ticket added named in the hand-back.
- `lateRenew` is observed, quoted.
- The four invariants with no mutant are reported as checked and not mutation-tested.
- Decision 0022 holds the lines Files touched lists.
- Claims 12 and A to F each have an outcome recorded.
- Both checkpoints, and the ruling between them, are recorded as §14's Record asks. If
  the ruling differed from a recommended answer, the hand-back lists each sentence
  edited here, in the README and in a later ticket.
- If the tree this ticket lands on holds `quint/traces/`, at the base or after the
  closing merge or rebase, the fixtures were regenerated by `just quint-traces`,
  none holds an `advance`, a `tick`, a lapse or a decay, the Rust replay's list names
  QM11 for everything this ticket added, and `just test` passes, quoted.
- If that tree holds `double/tests/test_replay.py`, the double's replay compares the
  timestamps and `just python-double` passes, quoted.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, after the commit.

To reuse a quoted green run that still stands (shared rule 11, decision 0028), replace the
lines from `rm -f ai_tmp/qm09/verify.log` through the last `grep` of that log with the
two lines below. Quote that run's
commit, both verdicts, its wall time and its witness and mutant lines.

```sh
v=$(just quint-needed tree "${standing:?set standing to the commit the quoted run tested}")
test "$v" = "verify-quint=false"
```

The whole script, for a fresh run:

```sh
set -eu
git rev-parse HEAD
model=quint/pachinko.qnt
mkdir -p ai_tmp/qm09

for rule in TickMovesTimeOn SupersededRecordDecays DeadLetterDecays; do
  grep -qw "guard_${rule}" "$model"
  grep -qw "effect_${rule}" "$model"
  grep -qw "witness_${rule}" "$model"
done
for name in NackedHasItsTime OnlyNackedHasNackTime ShedBeforeExpiry NackedBeforeExpiry \
  GrantedBeforeExpiry EndedAfterGrant LeaseTtlNonNegative SupersededTtlNonNegative \
  DeadLetterTtlNonNegative GrantedNotAfterLatest EndedNotAfterLatest ShedNotAfterLatest \
  HeldNackNotAfterLatest DeadLetterNackNotAfterLatest TimeNeverDecreases TickDrains \
  TickAppliesInOrder TickReportsLeasesAndCounts ExpiryRecoversWithinTtl \
  ExpiryRecoversWithinTtl_untimed TickIsItsStages pachinko_zero_ttl; do
  grep -qw "$name" "$model"
done

# The clock is in the code lines, and nothing is left for QM09 in the header.
grep -v '^ *//' "$model" >| ai_tmp/qm09/code.txt
for word in now granted_at expires_at ended_at nacked_at shed_at lease_ttl \
  superseded_ttl dead_letter_ttl; do
  grep -qw "$word" ai_tmp/qm09/code.txt
done
grep -F 'Not yet modelled' "$model"
if grep -F '(QM09)' "$model"; then exit 1; else test "$?" -eq 1; fi

set -- quint/mutants/qm09-*.patch
test "$#" -eq 11
for patch in "$@"; do
  grep -q '^# instance: pachinko_' "$patch"
  grep -q '^# property: ' "$patch"
done
grep -Fx '# property: GrantedBeforeExpiry' quint/mutants/qm09-expiry-before-grant.patch
grep -Fx '# property: effect_Renew' quint/mutants/qm09-extension-does-not-extend.patch
grep -Fx '# property: MarksStandHoweverLeaseEnds' quint/mutants/qm09-ack-repeat-does-not-extend.patch
grep -Fx '# property: effect_DeadLetterNackedRecord' quint/mutants/qm09-dead-letter-expiry-from-nack.patch
grep -Fx '# property: EveryDropIsVisible' quint/mutants/qm09-decay-before-expiry.patch
grep -Fx '# property: ExpiryRecoversWithinTtl' quint/mutants/qm09-lapse-before-expiry.patch
grep -Fx '# property: EndedAfterGrant' quint/mutants/qm09-now-runs-back.patch
grep -Fx '# property: UnansweredStepChangesNothing' quint/mutants/qm09-refused-action-moves-clock.patch
grep -Fx '# property: LeaseTtlNonNegative' quint/mutants/qm09-negative-lease-ttl.patch
grep -Fx '# property: SupersededTtlNonNegative' quint/mutants/qm09-negative-superseded-ttl.patch
grep -Fx '# property: DeadLetterTtlNonNegative' quint/mutants/qm09-negative-dead-letter-ttl.patch

for instance in pachinko_walk pachinko_zero_ttl; do
  bound=$(sed -n "s/^${instance} max-steps=//p" quint/verify.txt)
  test "$bound" -ge 12
done

just check-quint

# The port probe, as .scratch/apalache/AP01-java-and-verify.md writes it.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

: "${base:?set base to the commit recorded at step 1}"
rm -f ai_tmp/qm09/verify.log
started=$(date +%s)
if v=$(just quint-needed branch "$base") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint >| ai_tmp/qm09/verify.log 2>&1; fi
echo "verify-quint: $(( $(date +%s) - started )) seconds"
grep -n 'timeout-minutes' .github/workflows/ci.yml
for name in witness_TickMovesTimeOn witness_SupersededRecordDecays \
  witness_DeadLetterDecays witness_ReviveParkedPocket NackedHasItsTime \
  OnlyNackedHasNackTime ShedBeforeExpiry NackedBeforeExpiry GrantedBeforeExpiry \
  EndedAfterGrant LeaseTtlNonNegative SupersededTtlNonNegative DeadLetterTtlNonNegative \
  GrantedNotAfterLatest EndedNotAfterLatest ShedNotAfterLatest HeldNackNotAfterLatest \
  DeadLetterNackNotAfterLatest TimeNeverDecreases TickDrains TickAppliesInOrder \
  TickReportsLeasesAndCounts ExpiryRecoversWithinTtl TickIsItsStages pachinko_walk \
  pachinko_zero_ttl Canary; do
  grep -qw "$name" ai_tmp/qm09/verify.log
done
for patch in "$@"; do grep -qF "$(basename "$patch" .patch)" ai_tmp/qm09/verify.log; done

if test -d quint/traces; then
  just quint-traces check
  grep -lw 'Pull' quint/traces/*.json
  if grep -lwiE 'advance|tick|lapse' quint/traces/*.json; then exit 1; else test "$?" -eq 1; fi
fi
if test -f double/tests/test_replay.py; then
  just python-double
fi

just check
status=$(git status --short)
test -z "$status"
```

The red tests are the eleven mutants, which `just verify-quint` passes only if each is caught
by the property its header names; the header checks pin each patch to the property this
ticket gives it, so a patch re-aimed at an easier property fails here. The green tests are
`just check-quint`, `just verify-quint` on both instances with the witnesses and the
canaries, `just quint-traces check` where the fixtures exist, `just python-double` where
the double's replay exists, and `just check`, which runs the Rust replay in `just test`.
Three probes pass by printing nothing, and each follows a positive control over the same
input: the search for a line naming QM09 follows a search of the same file for the header
that matches; the port probe follows the listener the script starts and then kills; and
the search for a clock step in the fixtures follows the search for a pull there.

The script assumes what earlier tickets fix, and a difference is recorded under Departures
with the corrected script kept in `ai_tmp/qm09/`: that the model's header comment uses
`//` lines; that `quint/verify.txt` and a patch's header have the form QM03 recommends;
that the bound ruled at step 3 is 12; that the log of `just verify-quint` names each
instance, property, witness and mutant it handles, a mutant by its patch's name without
`.patch`, as QM03's ticket proposes; and that a fixture names each step by
its `Step` variant. The script times the recipe alone; steps 5 to 7 hold the sum with
the job's setup. Step 4's red run and step 8's controls are quoted in the hand-back and
are not rerun here.

## Hand-back notes

### Base and branch

### Baseline

### What landed from T41 and T42

### Claims

### Design rulings

### Checkpoint 1: the plan

### Checkpoint 2: the diff

### Departures

### Verification

## Open points

- **Standalone `lapse`, `decaySuperseded`, and `decayDeadLetter` actions against `"Time acts on the queue only in a tick"` and `TickDrains` (added 2026-12-09 per `T55-1` ruling on Sol finding B3).**
  `QM09`'s proposal below keeps top-level `lapse(lease)`, `decaySuperseded(entry)`, and
  `decayDeadLetter(entry)` actions in `step`, which conflicts with the landed Allium's
  `"Time acts on the queue only in a tick"` (`Clock` comment) and `TickDrains` (due
  lapses and decays run only inside a tick at one `latest` time, draining everything due).
  Affected sections in this ticket: **The lapse, the decays and `tick`** (the `lapse`,
  `decaySuperseded`, `decayDeadLetter`, and `tick` actions), **`TickIsItsStages`**, the
  **Mutants** table (cuts referencing `decaySuperseded` and standalone `lapse`), and
  **Steps 4–5**. Per `docs/decisions/0022-quint-model-of-the-queue.md`, the default
  direction points to tick-only stages rather than standalone lapse/decay steps in `step`;
  resolve at `QM09` step 3 without redesigning it here.
- **The specification ticket's id (closed: `T55`).** `T55` is the specification ticket
  `T42` created, and its id sits in this frontmatter's `depends_on` (`[QM08, T41, T55]`)
  and in `.scratch/quint-model/README.md`.
- **Everything T41 and T42 leave open (closed by `docs/decisions/0026-clock-model.md`, landed in `T55`).**
  Ruled on 2026-12-07 and 2026-12-08: `"Form (a), held"` (`Queue.latest` clamped with
  `max(now, queue.latest)` on `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`,
  the eleven action rules taking `at`, and `TickMovesTimeOn`, with the three expiry rules
  consuming `LeaseLapsed(lease, at)`), `"Several outcomes"`, `"Yes"` with `TickMovesTimeOn` on an empty tick, `TickReportsLeasesAndCounts`
  (lapsed leases in order and two decay counts), `TickDrains`, `TickAppliesInOrder`
  (earliest `expires_at`, grant order for ties, shed entries in lapse order, then decays by
  category and expiry then creation order), repeated `requires` as restatements, and no
  change to lapse intent.
- **The tick and the two-state properties.** A tick that creates and decays an entry in
  one step touches `FiredMatchesGuards`, the effects and every property that counts
  what a step added. The recommended answer edits a property QM02 owns, two
  definitions QM06 owns and the body of every `effect_`. The maintainer rules on it at
  step 3. The alternative, an exemption for a tick, is less to write and checks less;
  "Design proposed" says what it leaves out.
- **A step that moves the clock and fires no rule (closed).** `advance` changes only the
  clock with `fired` empty. On 2026-12-08 the maintainer ruled `"Yes"` with
  `TickMovesTimeOn`: a tick with nothing due fires `TickMovesTimeOn`, so `fired` is
  never empty after a tick. Shared rule 4 and the README's exception carry this wording.
- **The clock's first values and its floor.** What `now` (`latest`) is before any step
  reads the clock (`Timestamp::default()` = `0` ms in Rust; `None` in the Python double),
  and whether the clock stops at 0 (`saturating_add_signed` in Rust `walk.rs`), are for
  step 2 to reconcile against the landed crates/Allium (the Allium leaves initial `latest`
  to start rules such as `T47`).
- **The clock that refuses, and the properties that say a step is answered (closed).**
  Decision 0026 ruled `"Form (a), held"`, landed in `T55`: a clock reading behind
  `latest` is held at `latest`, never refused. The refusing-clock row does not apply.
- **An answered step that does not read the clock.** Fragment 2 and each extension's
  effect compare `expires_at` with `latest`, and `UnansweredStepChangesNothing` covers
  `advance` and refused steps. Nothing written here automatically fails if one of the
  fourteen clock-reading rules or `TickMovesTimeOn` skips reading the clock and stamps from
  a stale `latest` after a forward `advance` (`effect_Renew` and none of the eleven
  mutants is that fault). What states the read (`latest' = max(clock, latest)` in each
  effect or a dedicated check) is confirmed at the **Stop** in step 3.
- **The order a tick records and the order it takes.** Ruled (`TickAppliesInOrder` and
  `TickReportsLeasesAndCounts`, `2026-12-08`): `Tick` orders due lapses by earliest
  `expires_at` then grant order, adds shed entries in lapse order, decays due superseded
  records before dead letters by `expires_at` then creation order, and returns `lapsed` in
  order plus two decay counts. Only intra-category decay order is unprinted in the two
  counts of `TickReport` (while `Decay` lists still reflect order in state).
- **A T ticket that lands first.** `T45` (dropping joining: `30` rules, `33` invariants,
  `13` guarantees) and `T55` (the clock model: `31` rules, `38` invariants, `17`
  guarantees) have both landed on the base (`T55` updated `.scratch/quint-model/README.md`
  and shared rule 4). Step 2 reconciles any further merged `T` ticket against the base.
- **Mixed TTL settings.** One zero TTL beside two that are not is checked on no
  instance. A third instance is the maintainer's to ask for, at step 3.
- **Cost.** If the walk's domains with a clock do not fit the timeout, the maintainer
  chooses among the options under `--max-steps` at the stop in step 5, 6 or 7.
- **The Rust and a refused publish (closed: `T55`).** `T55` landed the ruled clock in
  the Rust crates: a publish refused for `EqualRank` no longer moves `latest` (`S098`,
  `an_equal_rank_publish_leaves_the_latest_time_alone`), and `LeaseId` refusals
  (`Exhausted`, `StillActive`) also leave `latest` alone.
