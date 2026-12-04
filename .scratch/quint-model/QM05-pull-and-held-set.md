---
id: QM05
title: "Pull and the held set"
status: done
depends_on: [QM04]
parallel_with: []
branch: ticket/qm05-pull-and-held-set
estimated_size: L
---

# QM05: Pull and the held set

## Context

After QM04 the Quint model, `quint/pachinko.qnt`, starts from an empty deployment.
Publishers and consumers join, four publish rules build pockets and records, a consumer
claims the front pocket and releases it. Nothing is ever handed out: a pull's limit
ranges over -1 and 0, so `PullClaimsFrontPocket` creates a lease and an empty batch,
which is what `docs/specs/pachinko.allium` says of a limit that is not positive. A
consumer that pulls again while it holds a lease is answered by no rule, because
`PullWithinLease` is not in the model. Every record is queued.

This ticket lands the full pull. The limit ranges over -1 to 3, the walk's domain. A
pull hands out the oldest queued records of the pocket, at most `max_pull_batch` of
them, and each becomes held at the rank and payload it was handed out with. A release
ends the lease and requeues every held record. The held set, "the records handed out
under a lease" in the Allium's Vocabulary (lines 76 to 78), exists in the model from
here on, and so do the four guarantees a consumer relies on while it holds a lease.

Marks arrive in QM06, so every held record is unsettled and a release requeues all of
them. Deferral arrives in QM07, and that leaves one gap this ticket must name: once a
record can be held, a publish of a higher rank onto a held key is a reachable step, and
the only rule that answers it, `DeferBehindHeldVersion`, is not in the model.

Two tickets outside this series touch what this ticket models. Each carries its own step
for the model (`.scratch/quint-model/README.md`, "The T tickets that touch the model").

- `tickets/T46-no-claim-without-records.md` adds `requires: limit >= 1` to
  `PullClaimsFrontPocket`. The README places it after this ticket. This ticket is
  written so that T46 changes one definition, `guard_PullClaimsFrontPocket`; design
  point 8 says how.
- `tickets/T47-start-rule-and-config-bounds.md` turns the five config bounds, of which
  `PullBatchPositive` is one, into the requirements of a start rule.

Read these:

- `.scratch/quint-model/README.md`, whole. "Design fixed before QM01" is fixed for this
  ticket, both blocks. "Coverage a later ticket adds" names the paths QM06, QM07 and
  QM08 add to the properties this ticket owns.
- `docs/specs/pachinko.allium` at the base: the Vocabulary entries for Batch, Position,
  the record's states, Held set and Deferred (lines 59 to 83); the `Pocket` entity with
  `queued_records`, `held_records` and `ending_records` (lines 124 to 164); the `Record`
  entity with its comment and all seven invariants (lines 166 to 223); the config (lines
  292 to 298); the Publish comment on the stored rank (lines 324 to 335),
  `DeferBehindHeldVersion` (lines 415 to 436) and `DropStalePublish` (lines 438 to 454);
  the Pull section with both comments and all four rules (lines 486 to 575);
  `ReleaseRequeuesPocket` (lines 668 to 687); the Lease end comment with its table
  (lines 794 to 829) and `RequeueUnsettledRecord` (lines 831 to 844);
  `PullBatchPositive` (lines 976 to 981) and `OutstandingOnlyWhileLeased` (lines 1042 to
  1045); and the `Consuming` surface, with `ExclusivePocket`, `OldestFirst`,
  `OneVisitPerKeyPerLease` and `HeldSetStableUntilLeaseEnds` (lines 1150 to 1213).
- `crates/libpachinko/tests/queue/walk.rs`, for names and domains only: the walk's
  configuration at lines 59 to 67, `WalkStep::Pull` at lines 91 to 94, and the limit's
  domain at line 134.
- `quint/pachinko.qnt`, `quint/verify.txt`, `scripts/verify-quint.sh` and every patch
  under `quint/mutants/`, as QM02 to QM04 left them at the base.
- `.scratch/quint-model/QM02-tracer-claim-and-release.md`,
  `.scratch/quint-model/QM03-verify-recipe-and-ci.md` and
  `.scratch/quint-model/QM04-publish.md`: "Design proposed in this ticket", and in their
  hand-back notes "Design rulings". They settle how a lease is identified, how the
  pocket order is written, how a witness is run, what counts as a mutant caught, a
  patch's header, how the recipe reads the model's properties, the time budget, what a
  step by a party that has not joined does, and how a record is keyed. Where a ruling
  there differs from what this ticket assumes, the ruling wins and the plan says what
  changes.
- In the installed CLI, under
  `tools/quint/node_modules/@informalsystems/quint/dist/src/`: `parsing/ToIrListener.js`
  lines 230 to 242, `cliHelpers.js` lines 91 to 96 and 117 to 125, and `builtin.qnt`
  lines 192, 240 to 257, 496 and 522.
- Decision 0022 under `docs/decisions/`, created by QM02.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`pull(consumer, limit)` is the Allium's whole pull, in one action: the limit ranges over
-1 to 3, the batch is the Allium's `oldest` of the pocket's queued records, at most
`min(limit, config.max_pull_batch)` of them, each record of it is held by `HoldRecord`
in the same step, and `answer` carries the batch in order. A consumer that holds a
lease is answered by `PullWithinLease`. `release` requeues every held record by
`RequeueUnsettledRecord` in the same step. `max_pull_batch` is a constant, 2 in
`pachinko_walk`, and `PullBatchPositive` bounds it. Three rules have their `guard_`,
`effect_` and `witness_`, four invariants and four guarantees are checked properties
under their Allium names, and `just verify-quint` is green at the walk's domains with
the mutants below each caught by the property it names.

Owning a guarantee here does not mean it is checked in full. Each of the four is stated
in the form it keeps, and checked over every path the model has after this ticket: pull,
publish and release, with every held record unsettled. QM06 adds marks, QM07 deferral
and QM08 the lapse, and each of those tickets shows the property catches a mutant on its
new path. The properties are written so that none of those tickets edits their text.

### Owns

| Kind | Names |
| --- | --- |
| Rules | `PullWithinLease`, `HoldRecord`, `RequeueUnsettledRecord` |
| Invariants | `OutstandingOnlyWhileLeased`, `HeldVersionNotNewer`, `HeldCopiesAgree`, `PullBatchPositive` |
| Guarantees | `ExclusivePocket`, `OldestFirst`, `OneVisitPerKeyPerLease`, `HeldSetStableUntilLeaseEnds` |
| Partial or extended, not counted | `PullClaimsFrontPocket`, QM02's, extended with its `Handed` chain and the positive limits, in its action and in `effect_PullClaimsFrontPocket`. `ReleaseRequeuesPocket`, QM02's, extended with its `Freed` chain, in its action and in `effect_ReleaseRequeuesPocket`. QM04's `PublishAnsweredByOneRule` gains one named exception, which QM07 removes. `ExclusivePocket` was partial in QM02, at the lease's level. |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them after checkpoint 1 and
before step 4, and the hand-back records the ruling. After that the builder does not
reopen them. Point 1 is the README's design point for this ticket; later tickets assume
its recommended answer.

1. **A config bound is an invariant over the constants.** The Allium writes
   `PullBatchPositive` as an invariant, `config.max_pull_batch >= 1` (lines 976 to 981).
   - Recommended: a property named `PullBatchPositive` that reads only the constant,
     named on the `verify` command line like every other property. An instance that
     sets `max_pull_batch` to 0 then fails in its first state. The control is a
     committed mutant that sets it to 0 in `pachinko_walk` and names `PullBatchPositive`.
     The property is a `val` of `pachinko`, beside the constant, and not of the
     instance module: QM03's helper takes its properties from `pachinko` and refuses a
     definition with an upper-case name inside an instance.
   - Alternative: `assume PullBatchPositive = max_pull_batch >= 1`. Read in the
     installed CLI, not run: an `assume` is a declaration of its own kind
     (`parsing/ToIrListener.js`, lines 230 to 242), `declaredProperties` collects only
     definitions (`cliHelpers.js`, lines 91 to 96), and `getInvariants` checks what the
     command line names (lines 117 to 125). So a `verify` does not select an `assume`,
     and the README's claim 13 adds that a false one can leave no start state, which
     passes every property vacuously. Step 2 runs it.
   - QM08 and QM09 own the other four config bounds and write them the same way. T47
     later makes all five the start rule's requirements.
2. **The three black boxes.** The Allium calls `oldest`, `min_by` and `min` black boxes
   (lines 487 to 490).
   - `min` is a conditional on two integers.
   - `min_by(free, p => p.position)` is QM02's, inside the section it landed for the
     pocket order, unchanged. It is
     deterministic because `UniquePocketPosition` holds, so one queued pocket has the
     smallest position.
   - `oldest(records, r => r.position, n)` is one definition that the two pull rules'
     action reads. Recommended form: a record's index is the number of queued records of
     the pocket with a smaller position; the batch is the list, for each index from 0
     up to the batch's length less one, of the one record with that index; the length
     is 0 when `n` is not positive and otherwise the smaller of `n` and the count. It is
     deterministic because `UniqueRecordPosition` holds: no two records share an index,
     so "the one record" is one record. `builtin.qnt` has `getOnlyElement`, whose
     comment says "If the size of `s` is not 1, this operator has undefined behavior"
     (line 240), and `chooseSome`, "deterministically, one element" (line 249); read,
     not run. The plan says which the model uses and why a mutant that breaks
     `UniqueRecordPosition` is still reported as a violation and not as an error.
   - Alternative: a fold over the set that keeps the record with the smaller position.
     A fold's order over a set is not stated, so it is deterministic for the same
     reason and no other.
3. **`OldestFirst` never reads `oldest`.** A property that called the action's own
   definition would be mutated with it and would pass. `OldestFirst`, and the batch
   clause of `effect_PullWithinLease` and `effect_PullClaimsFrontPocket`, read one
   declarative definition over `prev` and `answer` instead: with Q the queued records of
   the batch's pocket in `prev`, the batch is empty when the limit is not positive, and
   otherwise has as many records as the least of the limit, `max_pull_batch` and the
   count of Q; each is a record of Q, at the rank and payload it had in `prev`;
   positions rise strictly along the batch; and every record of Q outside the batch has
   a position greater than every record in it.

   That definition says what a batch holds, not that there is one. The two pull rules'
   effects say that. When `fired` holds `PullWithinLease` or `PullClaimsFrontPocket`,
   `answer` is a batch: it names the consumer `last` names, the lease the rule extended
   or created, and that lease's pocket. The Allium ensures `Batch(...)` in both rules
   whatever the batch holds, an empty one included (line 524, and lines 548 to 553). So
   a pull within a lease that finds nothing queued, or a claim at a limit that is not
   positive, hands back an empty batch and never nothing. The mutant
   `qm05-empty-batch-not-answered` is the control. No property says that a pull by a
   consumer with no lease is answered by a rule at all; design point 8 says why.
4. **A held record.** The Allium gives a record `held_rank`, `held_payload`, `mark`,
   `nacked_at` and `deferred_position` "when status = held" (lines 183 to 187).
   - Recommended: a record's status, which so far is only queued, gains a held value
     that carries `held_rank`, `held_payload`, `mark` and `deferred_position`. A queued
     record has none of the four, and `RequeueUnsettledRecord`'s five `= null` lines are
     the move back to queued. The type of `mark` has all three of the Allium's values,
     although only `unsettled` is written before QM06. `deferred_position` is optional
     and always absent before QM07. Both are read now, by
     `guard_RequeueUnsettledRecord` and `HeldCopiesAgree`, each transcribed whole as the
     README asks. `ending_records` stays QM02's one definition, empty until QM06, which
     first writes a mark it counts. `nacked_at` is a timestamp and waits for QM09
     (shared rule 7).
   - Alternative: flat optional fields on every record. It lets a queued record carry a
     held rank, which the Allium's `when` clause does not allow.
   - An element of the batch in `answer` holds the record's key and the rank and payload
     it was handed out with, which is what the `Consuming` surface exposes of a held
     record (lines 1160 to 1164).
5. **The four guarantees as properties.** Each reads ghosts, not history.

   | Property | Says | Reads |
   | --- | --- | --- |
   | `ExclusivePocket` | If `answer` is a batch with at least one record, for the consumer `last` names: no lease that is active in `prev` on the batch's pocket has another consumer, and the lease the batch names is active in the state, on that pocket, and that consumer's | `answer`, `last`, `prev` |
   | `OldestFirst` | If `answer` is a batch, design point 3's definition holds of it, with the limit `last` names | `answer`, `last`, `prev` |
   | `OneVisitPerKeyPerLease` | If `answer` is a batch, no record in it was held in `prev` | `answer`, `prev` |
   | `HeldSetStableUntilLeaseEnds` | For every lease active in `prev` and in the state, each record held in `prev` in its pocket is held in the state with the same held rank and held payload; its mark is the same unless `ownMark` holds of the step; and `heldVersionShed` does not hold of it. For every lease active in the state, each record of its pocket held in the state and not in `prev` is in the batch of `answer`, which names that lease, and `last` is a pull by its consumer | `last`, `answer`, `prev` |

   - `OneVisitPerKeyPerLease` is a property of one step. The guarantee is about a whole
     lease, and it follows by this argument, which decision 0022 records: a key handed
     out under a lease is held; by `HeldSetStableUntilLeaseEnds` it stays held while the
     lease is active; and a batch never holds a record that was held before the step.
     The alternative is a fifth ghost, the set of lease and key pairs handed out so far,
     which the README's four ghosts do not include.
   - `ownMark(step, lease, key)` says the step is an ack or a nack by the lease's
     consumer, naming that lease and that key. `Step` has no such variant yet, so it is
     false here. QM06 adds the variants to `Step` and completes this one definition.
   - `heldVersionShed` says the step appended, to a shed queue, an entry for that pocket
     and key at the held rank and held payload as a loser: here, an entry of the
     superseded queue with reason `superseded`. A stale publish at the held rank makes
     an entry with reason `stale`, which is a different version. QM06 adds the
     dead-letter queue to this one definition.
   - Later paths, none of which edits a property's text: an acked or nacked key stays
     held, so `OneVisitPerKeyPerLease` covers it (QM06). A deferred version leaves the
     record held, so it is never in a batch under the same lease, and the version queued
     at its arrival position is read by `OldestFirst` like any queued record (QM07). A
     publish onto a held key must leave the held rank and payload alone (QM07). A lapse
     ends the lease, so `HeldSetStableUntilLeaseEnds` asks nothing about the ended
     lease on that step and
     `ExclusivePocket` reads the lease as ended in `prev` at the next pull (QM08).
6. **The gap: a higher rank onto a held key.** `DropStalePublish` reads `record.rank`
   whatever the record's state (lines 324 to 330), so a stale publish onto a held key is
   modelled now, and an equal rank is rejected as before. A higher rank onto a held key
   with nothing deferred is answered only by `DeferBehindHeldVersion`, QM07's.
   The README's "Every step is total" and shared rule 8 fix what the model does until
   then: the step is taken, no rule answers it, the state is unchanged and `fired` is
   empty, so `UnansweredStepChangesNothing` holds of it. The model's header lists it
   under "Not yet modelled", naming QM07 and saying the model drops that version where
   the Allium defers it. `PublishAnsweredByOneRule` carries it as one named exception, a
   definition of its own with a lower-case name, which QM07 deletes with the header's
   line.
7. **Chained rules.** `HoldRecord` answers `Handed` and `RequeueUnsettledRecord` answers
   `Freed`; neither trigger is in `last`. `guard_HoldRecord` takes a state, a pocket and
   a record key, and `guard_RequeueUnsettledRecord` a state, a lease and a record key,
   as the Allium's triggers do. The README has `FiredMatchesGuards` read the guard of
   a rule later in a chain "in the state the chain had reached". Here that is: a chained
   rule is in `fired` exactly when the outer rule that emits its trigger is there and
   the inner guard holds for at least one argument the outer rule emits, a record of
   the batch that design point 3's definition gives, or a held record of the released
   lease's pocket. Each such record is as it was in `prev` when its turn comes, because
   the chain's earlier links wrote only other records, so the guard is read in `prev`.
   `effect_HoldRecord` says every record of the batch is held in the state at the rank
   and payload it had in `prev`, unsettled, with nothing deferred.
   `effect_RequeueUnsettledRecord` says every record that was held, unsettled and with
   nothing deferred in `prev`, in the released lease's pocket, is queued in the state
   with its key, rank, payload and position unchanged, the first row of the Allium's
   table (line 804). A pull whose batch is empty leaves `HoldRecord` out of `fired`,
   and its pull rule's effect still asks for the empty batch in `answer` (design
   point 3).
8. **T46 changes one guard.** The limit's domain keeps -1 and 0. A claim at such a limit
   still creates a lease and an empty batch. No property says a pull by a consumer
   with no lease is always answered, and none says a leased pocket has a held record.
   That a pull rule in
   `fired` hands back a batch is a different statement, conditional on the rule, and
   T46 leaves it true. T46 then adds one
   conjunct to `guard_PullClaimsFrontPocket` and re-cuts what that breaks.
9. **The lease's extension waits.** `PullWithinLease` writes only
   `lease.expires_at`, the batch and its `Handed`. With no clock (shared rule 7), a pull
   within a lease whose batch is empty changes `fired`, `last` and `answer` and nothing
   else. No mutant can catch a broken extension before QM09, and the model's header says
   so on its line for the clock.
10. **The bound follows the deepest trace.** The plan writes the shortest trace for
    every witness and every mutant in the model and counts its steps after `init`.
    QM03's ticket proposes a bound of 10 for `pachinko_walk` and a floor of the deepest
    witness's depth plus two. If the bound in `quint/verify.txt` is below the longest
    trace here plus two, this ticket raises it. It never lowers it.
11. **A pull by a consumer that holds a lease, read from `prev`.** QM03's hand-back
    ("Neon review") records a gap in the model QM02 landed, shown by a run at
    `64268e0`: with the condition `consumer_active_leases(s, consumer).size() == 0`
    deleted from `guard_PullFindsNoPocket`, all twelve properties hold on `pachinko_walk`
    for 8 steps, while a consumer that holds a lease is told `NoPocketAvailable` within
    three. `FiredMatchesGuards` reads the same guard, and `effect_PullFindsNoPocket`
    reads no lease of `prev`, so nothing compares the guard with the Allium's
    `requires`. This ticket rewrites that path: once `PullWithinLease` is in the model,
    it alone answers a pull by a consumer that holds a lease.
    - Recommended: a property read from `prev` through no `guard_` definition, as
      `ActionsNameTheirLease_release` is: where `last` is a pull by a consumer with an
      active lease in `prev`, `fired` holds neither `PullClaimsFrontPocket` nor
      `PullFindsNoPocket`, and, by the ruling of 2026-12-03, it holds `PullWithinLease`.
      The plan names it under the README's naming, and adds a
      committed mutant that names it and that its trace reaches. Dropping the condition
      from the pull's test for `PullFindsNoPocket` is not enough once `PullWithinLease`
      is tested first, since a pull by a lease holder never comes to that test: the
      mutant is an edit to the action that lets the wrong branch win, such as that
      test, written inline without the condition as QM03's second mutant writes the
      claim's, put before `PullWithinLease`'s. The ruling at step 4 then adds the
      patch to Files touched and to the mutants table, with its shortest trace, and
      changes this ticket's counts of eight mutants and Verification's roster to nine,
      so that the scope guard covers them.
    - Alternative: the plan shows, by a run on a scratch copy, that a property this
      ticket already adds fails on that edit within the bound, and names it.

The mutants. A mutant names one property, which may be any property the recipe checks
(shared rule 6): an Allium name, an `effect_<Rule>`, a part of a guarantee, or a label
check. Seven of the nine here name an Allium invariant or guarantee, one names an
effect, and the ninth, which the ruling on design point 11 added, names a property read
from `prev`. Each names it in the
header QM03 landed (its ticket proposes three lines, `# mutant:`, `# instance:` and
`# property:`), and is cut as QM03's ticket says a patch is cut. The unchanged model's
pass on `pachinko_walk` is the evidence that each named property holds at the same
bound; no mutant has a run of its own for that.

| Patch | Mutation | Property that must catch it | Shortest trace, steps after `init` |
| --- | --- | --- | --- |
| `quint/mutants/qm05-batch-exceeds-cap.patch` | A pull hands out `limit` records, ignoring `max_pull_batch` | `OldestFirst` | two joins, three publishes into one pocket, a pull at 3: 6 |
| `quint/mutants/qm05-held-key-handed-again.patch` | `PullWithinLease` takes its batch from all the pocket's records, not the queued ones | `OneVisitPerKeyPerLease` | two joins, a publish, two pulls at 1: 5 |
| `quint/mutants/qm05-batch-skips-oldest.patch` | `oldest` starts at the second smallest position where more are queued than the batch takes | `OldestFirst` | two joins, two publishes into one pocket, a pull at 1: 5 |
| `quint/mutants/qm05-second-consumer-handed-leased-pocket.patch` | `PullClaimsFrontPocket` counts a leased pocket as free | `ExclusivePocket` | three joins, a publish, a pull at 0, another consumer's pull at 1: 6 |
| `quint/mutants/qm05-release-leaves-record-held.patch` | A release ends the lease and sends no `Freed` | `OutstandingOnlyWhileLeased` | two joins, a publish, a pull at 1, a release: 5 |
| `quint/mutants/qm05-stale-publish-requeues-held-record.patch` | `DropStalePublish` onto a held record makes it queued | `HeldSetStableUntilLeaseEnds` | two joins, a publish, a pull at 1, a publish at a lower rank: 5 |
| `quint/mutants/qm05-zero-pull-batch.patch` | `pachinko_walk` sets `max_pull_batch` to 0 | `PullBatchPositive` | none: the first state |
| `quint/mutants/qm05-empty-batch-not-answered.patch` | `PullWithinLease` hands back nothing when its batch is empty | `effect_PullWithinLease` | two joins, a publish, two pulls at 1, the second with nothing left queued: 5 |
| `quint/mutants/qm05-lease-holder-told-no-pocket.patch` | A pull by a consumer that holds a lease is told no pocket is available when none is queued (design point 11, ruled) | `LeaseHolderPullsWithinLease` | two joins, a publish, a pull at 1, the holder's second pull with no pocket queued: 5 |

`qm05-empty-batch-not-answered` cuts in `PullWithinLease` and not in the claim, because
T46 removes the claim at a limit that is not positive and would leave a mutant there
with no trace.

`qm05-zero-pull-batch` stands only while the bound is a property over the constants. If
`tickets/T47-start-rule-and-config-bounds.md` has landed and made the bounds the start
rule's requirements, the patch is expected to leave the model no start state, so that
nothing is violated, a check over no states passes, and `PullBatchPositive` cannot catch
it. That is expected and not shown: it is the README's claim 17, not read and not run,
and T47 checks it. T47's own step stops for the maintainer on exactly this, quotes the
run, and its hand-back names the control that was ruled: the bound kept as a property
beside the start rule, or a control that shows the start rule refuses the value. This
ticket then uses that control in the patch's place, and takes the checker's answer from
the run T47 quotes, not from this paragraph. A T47 that landed before this ticket had no
such patch to run and may have ruled no control. Then step 2 repeats claim 13's runs on
a second scratch module, with the bound as a requirement of `init` in place of the
`assume`, quoted the same way, and the question of which control this ticket uses goes
to the maintainer at the **Stop** that opens step 4, with that output.

Every line of this ticket that names the patch, or counts it among the nine, changes
with the ruled control, whichever section holds it: design point 1 and the mutants
table above, claim 12, the Non-goals line on the zero-batch control, the row of Files
touched, steps 6 and 8, the acceptance bullets on the nine mutants and on the
zero-batch control, and in Verification the `ls`, the name loop and the first of the
two hand-run pairs. A ruled control that shows no property violated cannot meet "caught
by the property it names" in step 6 and in acceptance; those lines then say what the
ruled control shows. Each line is brought to the ruled control before step 4 changes a
tracked file and recorded under Departures; none is dropped without its replacement.
QM08's and QM09's config-bound mutants say the same.

`HeldVersionNotNewer` and `HeldCopiesAgree` have no mutant here. Before deferral
`HoldRecord` writes the only held states, with the held copy equal to the record's, and
`effect_HoldRecord` checks that write. The hand-back reports both as checked and not
mutation-tested; the README has QM07 add the path that makes them more than that.

## Claims this ticket checks

Rows 12 and 13 are the README's. The others are claims this ticket rests on that nobody
has run.

| # | Claim | Check |
| --- | --- | --- |
| 13 | An `assume` over a `const` is not among the properties a `verify` selects, and one that is false can leave no start state, which passes vacuously | step 2, on a scratch module under `ai_tmp/qm05/`: two instances of one module, one that makes an `assume` false and a twin that makes it true, each verified with the same property that is false on purpose. The twin must report it. Read in `parsing/ToIrListener.js` and `cliHelpers.js`, not run |
| 12 | The whole of `verify-quint` finishes inside the CI job's timeout after this ticket's three witnesses, nine mutants, wider limit and deeper bound are added | steps 1 and 6: the wall time before and after, against `timeout-minutes` of the `quint` job in `.github/workflows/ci.yml`. Not read, not run |
| D | `quint verify` accepts the definition that picks the one element of a set, `getOnlyElement` or `chooseSome`, and reports a violation, not an error, when a mutant makes that set hold two | step 2, on a scratch module, then step 6 with QM04's `qm04-new-key-reuses-position` mutant re-run. Read in `builtin.qnt`, not run |
| E | `quint verify` accepts a pure definition that builds a list with `foldl` over `range` | step 2, on a scratch module. Read in `builtin.qnt`, not run |

An answer to claim 13 that differs from the README's is a design change: stop and bring
it to the maintainer. A failure of D or E changes design point 2: stop and bring the
alternative.

## Non-goals

- No ack, no nack, no renew and no mark other than unsettled; QM06.
- No `DeferBehindHeldVersion`, no second case of `Supersede`, and no other row of the
  lease's end than the first; QM07.
- No lapse; QM08. No `expires_at`, no `nacked_at` and no clock; QM09.
- No property that says a pull by a consumer with no lease is always answered, and
  none that says a leased pocket has a held record. T46 depends on their absence. By
  the ruling of 2026-12-03, `LeaseHolderPullsWithinLease` does say that a pull by a
  consumer that holds a lease is answered by `PullWithinLease`, which T46 leaves alone.
- No guard on a claim's limit. That is T46's change to the Allium, not this ticket's.
- No fifth ghost.
- No new instance module. The zero-batch control is a mutant, because `verify-quint`
  verifies every instance at the foot of the model and that one must fail.
- No change to `scripts/verify-quint.sh`, to the CI job or to any page of the handbook
  other than decision 0022.
- No smaller domain.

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
   nothing and leaves `fired` empty; from QM09, `advance` and a `tick` with nothing due
   move only the clock. No guard and no effect on the state reads a ghost.
5. **The domains are a ruling.** `pachinko_walk` has the walk's domains and
   configuration: 2 publishers, 3 consumers, 3 pockets, 3 record keys, ranks 0 to 3,
   pull limits -1 to 3 (-1 and 0 until QM05), `max_pull_batch` 2 and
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
    (`tickets/CONVENTIONS.md` §11, "Network"). `just check` reaches none. No step lets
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
    the property it names, and runs `just verify-quint` once QM03 has landed that recipe.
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
    `just verify-quint` if the recipe exists.
12. **Files.** Edit only the files the ticket lists, plus its own `status:` line and
    hand-back notes. A shared file is listed as `shared, own lines`. A change needed
    elsewhere is handed back, not made (`tickets/CONVENTIONS.md` §11). Scratch goes in
    `ai_tmp/<ticket>/` and is never committed.
13. **Evidence, and the series base.** Each quoted output is headed by the commit it ran
    at and shows its exit status. A check that passes by printing nothing follows its
    positive control (`tickets/CONVENTIONS.md` §11, "Quoted evidence names its commit"
    and "Checks fail closed"). Where §11 says `main`, read the series base the
    maintainer named: for the worktree's start, for the closing fetch and merge, and
    for the evidence quoted afterwards. Pushing and opening a pull request are
    separately authorised.

## Adversarial review

This ticket runs `tickets/CONVENTIONS.md` §14 at each checkpoint it marks: its phases,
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
- **Brief.** It gives the ticket's path, `tickets/CONVENTIONS.md`,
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

`<id>` is `QM05`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm05/plan.md`: step 3, with the `conformance` and
  `breakage` lenses, before any tracked file changes.
- Checkpoint 2, the diff, with a design lens: step 8, before the final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/pachinko.qnt` | shared, own lines | Created by QM02. `max_pull_batch` as a constant, 2 in `pachinko_walk`; the limit over -1 to 3; the held value of a record's status; `oldest` and the declarative batch definition; the pull and release actions extended; `PullWithinLease`, `HoldRecord` and `RequeueUnsettledRecord` in `Rule`, with `guard_`, `effect_` and `witness_`; `effect_PullClaimsFrontPocket` extended; `FiredMatchesGuards` over the chained rules; four invariants; four guarantees with `ownMark` and `heldVersionShed`; the exception in `PublishAnsweredByOneRule`; the header's "Not yet modelled" |
| `quint/mutants/qm05-batch-exceeds-cap.patch` | new | names `OldestFirst` |
| `quint/mutants/qm05-held-key-handed-again.patch` | new | names `OneVisitPerKeyPerLease` |
| `quint/mutants/qm05-batch-skips-oldest.patch` | new | names `OldestFirst` |
| `quint/mutants/qm05-second-consumer-handed-leased-pocket.patch` | new | names `ExclusivePocket` |
| `quint/mutants/qm05-release-leaves-record-held.patch` | new | names `OutstandingOnlyWhileLeased` |
| `quint/mutants/qm05-stale-publish-requeues-held-record.patch` | new | names `HeldSetStableUntilLeaseEnds` |
| `quint/mutants/qm05-zero-pull-batch.patch` | new | names `PullBatchPositive` |
| `quint/mutants/qm05-empty-batch-not-answered.patch` | new | names `effect_PullWithinLease` |
| `quint/mutants/qm05-lease-holder-told-no-pocket.patch` | new | names `LeaseHolderPullsWithinLease`; added by the ruling on design point 11 |
| `quint/mutants/*.patch` | shared, own lines | Created by QM03 and QM04. Each patch the model's change breaks, re-cut with its mutation and its named property kept (shared rule 11) |
| `quint/verify.txt` | shared, own lines | Created by QM03. `pachinko_walk`'s `--max-steps`, only if design point 10 raises it; whatever else the recipe needs to list a new witness or mutant, in QM03's format |
| `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines | Created by QM10, and the last by QM12, so absent when this ticket runs in series order. If the tree holds them: the fixtures regenerated by `just quint-traces`, never by hand, before any gate runs, since `just check-quint` and `just verify-quint` both read them; the generator's witness list brought up to the rules this ticket adds; and each replay kept green, each new field mapped or added to that replay's list of what it does not compare, and a new step listed there only with the maintainer's answer on which ticket maps it (shared rule 11). A change under `crates/` follows `AGENTS.md`'s block for Rust |
| `docs/decisions/0022-*.md` | shared, own lines | Decision 0022, created by QM02; the file name is the one QM02 landed. The ruling that a config bound is an invariant over the constants; the argument that carries `OneVisitPerKeyPerLease` from one step to a lease; the gap of design point 6 |
| `.scratch/quint-model/QM05-pull-and-held-set.md` | ticket | `status:` and the hand-back notes; and, only if a ruling replaced the config-bound control, T47's or the maintainer's at the Stop that opens step 4, every line of this ticket that names `qm05-zero-pull-batch` or counts it among the nine mutants, in whichever section, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | QM05's Status cell; the sentences a ruling on design point 1 changes, if it differs from the recommended answer |
| `.scratch/quint-model/QM*.md` | shared, own lines | Only if the ruling on design point 1 differs from the recommended answer: the sentences it changes in the later tickets the README's index names |

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm05-pull-and-held-set`
   from the series base the maintainer names, once QM04 has merged there, and record the
   base's full commit id as `base`. `git ls-files .scratch/quint-model/` must list the
   README and this ticket. Run `just initialize` (network, authorised). Run `just check`
   on the untouched worktree and quote its last line, headed by the commit. Then show
   that nothing listens on `localhost:8822`, with the port probe and its positive
   control from Verification below, and run `just verify-quint` on the untouched
   worktree. Quote its closing lines, its exit status and its wall time. That time is
   the baseline for claim 12.
2. **Read before writing, the probes, and the plan.** Read everything under "Read
   these". Compare each Allium line this ticket quotes with the Allium at `base`. If a
   rule, an invariant or a guarantee this ticket owns or extends reads differently,
   **stop** and ask: T46 or T47 may have merged. Count the variants of
   `Rule` in the base's model: 9, as this ticket counts them. If the count differs,
   name the T ticket behind the difference (README, "The T tickets that touch the
   model"), and have the plan recompute each trace, each step count and the bound,
   which is still never lowered.
   Then run the probes, each through
   `just quint` on a scratch module under `ai_tmp/qm05/`, with port 8822 shown free
   before each `verify`, quoting each output and exit status:
   - claim 13: a module with a constant, an `assume` over it, and two instances, one
     that makes the `assume` false and a twin that makes it true and differs in nothing
     else. `typecheck` it. On the twin first, `verify` naming a property that is true,
     and again naming one that is false on purpose: the false one must be reported, or
     the probe shows nothing and the step stops. That run is the control: it shows the
     property is selected and can fail. Then the same two runs on the instance whose
     `assume` is false. Record whether the false property is reported there, and what
     the CLI says when the `assume` itself is named as an invariant;
   - claims D and E: a module with a set of records with distinct positions and the
     recommended `oldest`. `typecheck` it. `verify` a
     property that says the batch is in position order, and one that is false on
     purpose, which must be reported as a violation. Then give two records one position
     and record what `verify` reports.

   Write `ai_tmp/qm05/plan.md` with:
   - for each of the three owned rules and the two extended ones, the Allium's text
     beside the planned action, its `guard_` and its `effect_`;
   - each of the four invariants and four guarantees, with the ghost it reads, and for
     each guarantee the paths QM06, QM07 and QM08 add and why its text does not change;
   - `oldest` as it will be written beside the declarative definition, and the reason
     neither reads the other;
   - each mutant, the one property that must catch it, and its shortest trace;
   - the shortest trace from the empty start for every witness and every mutant in the
     model, its length, and the `--max-steps` that follows against `quint/verify.txt`;
   - each "Not yet modelled" line added or removed: the line for a pull with a positive
     limit goes; the line for `DeferBehindHeldVersion` now says the step is reachable
     and changes nothing; lines for marks (QM06) and the clock (QM09) are there
     afterwards;
   - each patch at the base that the change will break.
3. **Adversarial review** (checkpoint 1: `conformance` and `breakage`, over
   `ai_tmp/qm05/plan.md` with the probes' output, before any tracked file changes;
   `tickets/CONVENTIONS.md` §14). Questions:
   - Does `OldestFirst` read anything the pull action also reads to choose its batch?
     Would the mutant that skips the oldest record, or the one that ignores the cap,
     also change the property?
   - Does each of the four guarantees, as written, already constrain a step QM06, QM07
     or QM08 will add, or will one of those tickets have to edit it? Are `ownMark` and
     `heldVersionShed` the only definitions that grow?
   - Is the step from `OneVisitPerKeyPerLease` over one step to the guarantee over a
     lease sound? Name a trace, in the full Allium, that satisfies both step properties
     and hands a key out twice under one lease.
   - Could `HeldSetStableUntilLeaseEnds` or `ExclusivePocket` hold because nothing
     satisfies its premise: no lease active in both states, or no batch with a record?
   - Does the planned `FiredMatchesGuards` line for a chained rule hold `HoldRecord` in
     `fired` on a pull with an empty batch, or leave it out on one with a record?
   - Is the gap of design point 6 the only publish the model answers differently from
     the Allium once a record is held?
4. **Red: the properties before the behaviour.** **Stop** first for the maintainer's
   ruling on "Design proposed", with the checkpoint's findings and the probes in hand,
   and record it. Then, in `quint/pachinko.qnt`: add `max_pull_batch`, widen the limit
   to -1 to 3, add the held value of a record's status with its four fields, and add
   the three rules' guards, effects and witnesses, the extended effects, the four
   invariants and the four guarantees. Leave the pull and release actions as they are,
   so that a claim still hands out nothing and a pull within a lease is still
   unanswered. QM03's ticket proposes a recipe that reads the rules, witnesses and
   properties from the model itself, so that nothing is listed by hand; if its ruling
   differs, list them where the recipe reads them. A helper such as `ownMark` starts
   with a lower-case letter, as the README's naming rule has every definition that is
   not a property.
   `just check-quint` passes. QM03's ticket also proposes that the recipe applies every
   patch before it verifies anything. If that landed, a patch these additions break
   stops the run at "does not apply": re-cut
   each such patch first (shared rule 11) and run again. Then, with port 8822 shown
   free, `just verify-quint` fails. Quote what it reports, with its exit status. It must
   fail on `OldestFirst`, on `FiredMatchesGuards` or on a witness that is not reached,
   and the hand-back says which it met first.
5. **Green: the pull and the release.** Write `oldest`, the `Handed` chain in both pull
   rules, `PullWithinLease`, and the `Freed` chain in the release. Add the exception to
   `PublishAnsweredByOneRule`. Re-cut each patch under `quint/mutants/` that no longer
   applies, keeping its mutation and its named property, and list each in the hand-back
   with those of step 4. Raise `--max-steps` in `quint/verify.txt` if the plan says so.
   With port 8822 shown free, `just verify-quint` passes: quote `Canary` violated on
   `pachinko_walk`, every property named, and the three owned witnesses and every earlier
   one reached.
6. **The mutants.** Add the nine patches. With port 8822 shown free, `just verify-quint`
   passes and reports each of the nine caught by the property it names, and every
   earlier mutant still caught by its own, QM04's `qm04-new-key-reuses-position` among
   them (claim D). Quote those lines. Quote the run's wall time beside step 1's and
   beside the CI job's `timeout-minutes` (claim 12). The head-room QM03's ruling set is
   the whole job's (its ticket proposes that a job over 15 of its 20 minutes stops and
   asks), and this run is the recipe alone, on another machine. So add the durations of
   the setup and the installs that QM03's hand-back quotes from CI, and say in the
   hand-back that the sum is an estimate until the job runs. If the sum does not leave
   that head-room, **stop** and ask; do not shrink a domain, lower the bound or drop a
   mutant.
7. **Words.** Bring the model's header to the "Not yet modelled" list of the plan. Add
   this ticket's lines to decision 0022. If the ruling on design point 1 differs from
   the recommended answer, edit the sentences it changes in
   `.scratch/quint-model/README.md` and in the later tickets its index names, and list
   them in the hand-back. Run
   `just check-docs`.
8. **Adversarial review** (checkpoint 2: `conformance`, `breakage` and `design`, over
   `git diff "$base"...HEAD` plus the uncommitted changes, with the output of steps 2
   and 4 to 6, before the final commit; `tickets/CONVENTIONS.md` §14). Questions:
   - Does the model say what the Allium says of a pull at each limit from -1 to 3, with
     and without a lease, and of a release with records held? Is anything the Allium
     allows missing and not listed under "Not yet modelled"?
   - Could any of the four guarantees hold for a reason other than the one claimed: a
     premise nothing satisfies, a definition shared with the action, or a ghost that a
     guard or an effect on the state reads?
   - Does any property say that a pull by a consumer with no lease is answered, or that
     a leased pocket has a held record? Would T46 need to change more than
     `guard_PullClaimsFrontPocket`?
   - Does each pull rule's effect fail when the rule is in `fired` and `answer` is not
     a batch, for an empty batch as for a full one?
   - Does `step` offer `pull` for every consumer and every limit from -1 to 3, and
     `release` for every consumer and every lease it may name, whatever the state
     holds, or is a choice made only when the state allows it?
   - Is a publish of a higher rank onto a held key the only step the exception in
     `PublishAnsweredByOneRule` excuses, and does the header say what the model does
     with it?
   - Is the body of each `witness_<Rule>` this ticket adds `fired.contains(<Rule>)` and
     nothing else? The helper of `just verify-quint` refuses any other body (QM03,
     ruling 4); the question is whether each rule has its witness.
   - Could Verification pass with `max_pull_batch` at 0, with a mutant surviving, or
     with a server on port 8822 that the run did not start?
   - Is every domain of `pachinko_walk` the walk's, is `max_pull_batch` 2, and is the
     bound at least the deepest trace?
9. **Commit and hand back.** Commit the work. Rerun Verification and quote it, headed by
   the full commit id. Set `status: done` here and in `.scratch/quint-model/README.md`,
   write the hand-back notes, and commit the record. Then run `just check` once more,
   on the record's commit, and show its last line and an empty `git status --short`. If
   it fails, fix the notes, commit again and run it again; never amend the work's
   commit. Before asking to push, fetch
   (network, authorised), merge or rebase onto the series base, rerun `just check` and
   Verification, and requote both (`tickets/CONVENTIONS.md` §11, "Green"; shared rule
   13). If the base had moved, the quotes already committed are stale
   (§11, "Quoted evidence names its commit"): put the fresh ones in the hand-back,
   headed by the merged commit, commit that record, and run `just check` on it once
   more, with an empty `git status --short`, as after the first record.
   If the merge or rebase changed a file under Files touched, checkpoint 2 did not
   see that change: show its diff at the stop and ask whether it is reviewed before the
   push. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- `just check-quint` is green, quoted.
- Step 2's probes are quoted, the twin instance's run among them, and claim 13's
  outcome is recorded beside the README's.
- `effect_PullWithinLease` and `effect_PullClaimsFrontPocket` each ask for a batch in
  `answer` whenever their rule is in `fired`, shown by quoting the clause.
- Step 4's red run is quoted: `just verify-quint` failed before the actions changed.
- `just verify-quint` is green, quoted: `Canary` violated on `pachinko_walk`; every
  property named; `witness_PullWithinLease`, `witness_HoldRecord` and
  `witness_RequeueUnsettledRecord` reached, and every earlier witness still reached;
  each of the nine mutants caught by the property it names; every earlier mutant still
  caught.
- The zero-batch control is shown twice: by the recipe, and by hand in Verification,
  where `PullBatchPositive` is violated on the patched copy and holds on the model.
- The run's wall time is quoted against step 1's baseline and against the CI job's
  `timeout-minutes`, with the setup and install durations from QM03's hand-back added.
- The model's "Not yet modelled" list has no line for a pull with a positive limit, and
  has a line for a higher rank onto a held key that names QM07 and says the step changes
  nothing. Quoted.
- No domain is shrunk: `pachinko_walk` has publishers `p0` and `p1`, consumers `c0` to
  `c2`, pockets `a`, `b` and `c`, record keys `k0` to `k2`, ranks 0 to 3, pull limits -1
  to 3 and `max_pull_batch` 2, and `--max-steps` is not below the base's. Quoted.
- No property says a pull by a consumer with no lease is always answered or that a
  leased pocket has a held record, shown by the design reviewer's answer at
  checkpoint 2.
- Decision 0022 has this ticket's three lines.
- The hand-back lists each patch re-cut, reports `HeldVersionNotNewer` and
  `HeldCopiesAgree` as checked and not mutation-tested, and says for each of the four
  guarantees which later ticket adds a path.
- Each of claims 12, 13, D and E has its outcome recorded, and each design point its
  ruling.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with `steps` set to the
`--max-steps` that `quint/verify.txt` gives `pachinko_walk`. `set -eu` stops it at the
first command that fails. No other worktree may verify while it runs.

```sh
set -eu
git rev-parse HEAD
: "${steps:?set steps to the --max-steps quint/verify.txt gives pachinko_walk}"
mkdir -p ai_tmp/qm05

# Every owned rule and property is in the model. grep -c exits 1 on a count of 0.
for rule in PullWithinLease HoldRecord RequeueUnsettledRecord; do
  for prefix in guard_ effect_ witness_; do
    grep -c "${prefix}${rule}" quint/pachinko.qnt
  done
done
for name in OutstandingOnlyWhileLeased HeldVersionNotNewer HeldCopiesAgree PullBatchPositive \
  ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds; do
  grep -c "$name" quint/pachinko.qnt
done
ls quint/mutants/qm05-batch-exceeds-cap.patch \
  quint/mutants/qm05-held-key-handed-again.patch \
  quint/mutants/qm05-batch-skips-oldest.patch \
  quint/mutants/qm05-second-consumer-handed-leased-pocket.patch \
  quint/mutants/qm05-release-leaves-record-held.patch \
  quint/mutants/qm05-stale-publish-requeues-held-record.patch \
  quint/mutants/qm05-zero-pull-batch.patch \
  quint/mutants/qm05-empty-batch-not-answered.patch \
  quint/mutants/qm05-lease-holder-told-no-pocket.patch

just check-quint

# The port probe, as AP01 wrote it. lsof exits 1 when nothing matches.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

# The whole recipe, timed, and what it named.
start=$(date +%s)
just verify-quint >| ai_tmp/qm05/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -n 'timeout-minutes' .github/workflows/ci.yml
for name in witness_PullWithinLease witness_HoldRecord witness_RequeueUnsettledRecord \
  witness_PullClaimsFrontPocket witness_ReleaseRequeuesPocket \
  qm05-batch-exceeds-cap qm05-held-key-handed-again qm05-batch-skips-oldest \
  qm05-second-consumer-handed-leased-pocket qm05-release-leaves-record-held \
  qm05-stale-publish-requeues-held-record qm05-zero-pull-batch \
  qm05-empty-batch-not-answered qm05-lease-holder-told-no-pocket \
  qm04-new-key-reuses-position Canary ExclusivePocket OldestFirst \
  OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds; do
  grep -c -F "$name" ai_tmp/qm05/verify.log
done

# Two mutants by hand: red on the patched copy, green on the model, same command.
for pair in "qm05-zero-pull-batch PullBatchPositive" "qm05-batch-skips-oldest OldestFirst"; do
  slug=${pair% *}
  property=${pair#* }
  copy="ai_tmp/qm05/$slug.qnt"
  patch -o "$copy" -i "quint/mutants/$slug.patch" quint/pachinko.qnt
  just quint typecheck "$copy"
  if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
  if FORCE_COLOR=0 just quint verify --main=pachinko_walk --invariant="$property" --max-steps="$steps" "$copy" >| "ai_tmp/qm05/$slug.red.log" 2>&1; then exit 1; else test "$?" -eq 1; fi
  grep -F '[violation] Found an issue' "ai_tmp/qm05/$slug.red.log"
  grep -F 'found a counterexample' "ai_tmp/qm05/$slug.red.log"
  if grep -F 'reached a deadlock' "ai_tmp/qm05/$slug.red.log"; then exit 1; else test "$?" -eq 1; fi
  mark=$(printf '\342\235\214')
  grep -Fx "  ${mark} ${property}" "ai_tmp/qm05/$slug.red.log"
  test "$(grep -c -F "$mark" "ai_tmp/qm05/$slug.red.log")" -eq 1
  if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
  just quint verify --main=pachinko_walk --invariant="$property" --max-steps="$steps" quint/pachinko.qnt >| "ai_tmp/qm05/$slug.green.log" 2>&1
  grep -F '[ok] No violation found' "ai_tmp/qm05/$slug.green.log"
done
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

just check
status=$(git status --short)
test -z "$status"
```

The red tests are the two `verify` runs on patched copies. Each must exit non-zero and
print the violation line, after `typecheck` has shown the copy is well typed, so the
failure is not a type error. The violation line alone is not enough: the CLI prints it
for a deadlock too (`cliReporting.js`, line 246, with the two explanations at
`apalache.js`, lines 144 and 146). So each log must also hold `found a counterexample`
and must not hold `reached a deadlock`. That a run names one invariant is not taken as
proof of which one failed: each log must hold the reporter's own line for it, two
spaces, the cross mark U+274C, a space and the property's name, and no other cross-mark
line, and each run must exit 1. That is the evidence QM03's ticket proposes for a mutant
(its point 2); if the reporter cannot evaluate the trace it prints a warning and no such
line, and the check fails. The search for the deadlock line passes by
printing nothing, and the search before it, over the same log, is its positive control.
The first is the control design point 1 asks for: an
instance with `max_pull_batch` at 0 fails. The green tests are the same commands on the
unchanged model. Each pair stands in for the canary on its property: the same `--main`,
the same bound, one result each way. `just verify-quint` is the green test for
everything else, and step 4 holds its red run. The recipe itself runs no
unchanged-model run for a mutant: its pass on the instance is that evidence (shared
rule 6). The two result lines are the ones AP01's
Verification greps for with the pinned CLI. Each `grep -c` prints a count and fails on
zero, so none passes by printing nothing. The listener's `lsof` line is the positive
control for the silent `lsof` probes, one before each `verify` and one after the last:
the same command, matching something.
`git status --short` is silent on a clean tree; `git rev-parse HEAD` and the commit of
step 9 show there was a tree to read. Three things here were written without being run.
The loop over names assumes the recipe's log prints each witness's and each mutant's
name, as QM03's ticket proposes. `patch -o` is not the recipe's way to apply a patch:
QM03's ticket proposes `git apply`, which takes no fuzz. The two explanation lines and
the cross-mark line were read in the installed source (`apalache.js`, lines 144 and 146;
`cliReporting.js`, line 171); QM03's step 2 runs them. If any does not hold at the base,
correct the line to what QM03 landed and record it under Departures.

## Hand-back notes

### Base and branch

- The series base is `quint-spec`. `base` is `07749286fd35bff444b59ce988b68d4f7794be75`
  (`ai_tmp/qm05/base.txt`), the tip of QM04's branch, "Correct two stale lines in QM04's
  hand-back notes". It is not a commit of `quint-spec`: QM04's pull request 61 was
  unmerged when this ticket started, and step 1 says to start "once QM04 has merged
  there". The maintainer ruled it the base at the start, by the record of
  `ai_tmp/qm05/plan.md` (lines 7 and 8) and `ai_tmp/qm05/findings.md` (line 4). The
  ruling was the maintainer's choice of "QM04's tip (Recommended)" when the executing
  agent asked which base to start from, before step 1; that is the agent's record, since
  `ai_tmp/qm05/rulings.md` begins at the Stop that opens step 4. Step 9's fetch was made
  at the work's commit: `origin/quint-spec` still reads
  `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, QM03's merge, and
  `origin/ticket/qm04-publish` still reads `base`; both are ancestors of the work's
  commit, so there was nothing to merge or rebase onto (the reads below were made before
  the fetch, which moved neither ref). Departures, 1.
- On 2026-12-03, while step 8 ran, the maintainer authorised the push and the pull
  request, in these words: "when you are done i want you to push then /change-viz open a
  pr." The branch is pushed as `ticket/qm05-pull-and-held-set`, and the pull request is
  opened against `ticket/qm04-publish`, stacked on pull request 61, so that it shows
  this ticket's commits alone.
- The worktree is on `ticket/QM05-pull-and-held-set`; the ticket's `branch:` and its
  step 1 say `ticket/qm05-pull-and-held-set`. The local name stays and a push goes to
  the lower-case name, as QM04's did. QM04's ruling C.7 names only QM04's branch, and
  `ai_tmp/qm05/rulings.md` names no ruling on this one: it was item 11 of the list
  carried to the Stop (`ai_tmp/qm05/plan.md`, section 8). Departures, 2.
- The work is commit `5aba6f6ba0a21d87052525c2e19a37b759ff1b07`, "Hand out batches under a
  lease and track the held set (QM05)": 14 files changed, 965 insertions and 116
  deletions against `base` (`git diff --shortstat`, below). Steps 2 to 8 ran before it,
  on the working tree at `base`; Verification ran at it.
- `python` is run with `.pixi/envs/default/bin` first on `PATH`, as QM03's and QM04's
  Verification were: `ai_tmp/qm05/baseline-verify.sh` sets it, and the head of
  `ai_tmp/qm05/verification.sh` says so.
- In the outputs quoted in these notes the account name in an `lsof` line is written
  `<user>`, and spaces at the end of a quoted line are dropped. The recipe's
  `properties:` line and its `not mutation-tested:` line are cut after their third
  name, with `...`, except where each is quoted whole, once: the first under
  Verification, the second under "Invariants checked and not mutation-tested". A line
  holding only `...` marks a gap. No other character of a quote is changed.
- "Draft e2", "n1" and "n2" in these notes are scratch copies of the planned model under
  `ai_tmp/qm05/draft/`. e2 is the plan's draft as amended after checkpoint 1. n1 is e2
  with the three property fixes of the Neon review. n2 is n1 with item 6's conjunct,
  item 20's two comments and a reworded comment above `oldest`
  (`ai_tmp/qm05/rulings.md`, "Steps 4 and 5, as they ran"). n2 is the model steps 5 and
  6 ran on: `ai_tmp/qm05/draft/n2/pachinko.qnt` and `ai_tmp/qm05/draft/final/pachinko.qnt`
  have the SHA-256 `72d89396...` that `ai_tmp/qm05/logs/step5-green.meta` and
  `step6-mutants.meta` give `quint/pachinko.qnt`.

`just initialize`, which step 1 authorises and which reaches the network, ran first, at
`base`, `07749286fd35bff444b59ce988b68d4f7794be75`, on the untouched worktree. Its log
does not print the commit, and its exit status is not on file
(`ai_tmp/qm05/findings.md`, line 16: "seen as 0 in the session"). The last six lines of
`ai_tmp/qm05/initialize.log`:

```text
✔ The default environment has been installed.
Secondary worktree: skipping install-hooks.
Run just install-hooks once from the primary checkout.

Ready. Next: just check.
Nothing has been formatted, staged, committed, tagged, or pushed.
```

Reads made at the work's commit on a clean tree (`ai_tmp/qm05/logs/reads-5aba6f6.txt`).
`git status --short` prints nothing on a clean tree, and `test -e` prints nothing and
exits 1 for a path that does not exist:

```text
$ git rev-parse HEAD
5aba6f6ba0a21d87052525c2e19a37b759ff1b07
$ git branch --show-current
ticket/QM05-pull-and-held-set
$ git rev-parse origin/quint-spec
7cfd453b1d8fac56a2950b4ecccc6e109755ebd4
$ git rev-parse origin/ticket/qm04-publish
07749286fd35bff444b59ce988b68d4f7794be75
$ git ls-files .scratch/quint-model/README.md .scratch/quint-model/QM05-pull-and-held-set.md
.scratch/quint-model/QM05-pull-and-held-set.md
.scratch/quint-model/README.md
$ uname -sm
Darwin arm64
$ git diff --shortstat 07749286fd35bff444b59ce988b68d4f7794be75 HEAD
 14 files changed, 965 insertions(+), 116 deletions(-)
$ git status --short
$ test -e quint/traces
exit 1
$ sed -n 190,193p .github/workflows/ci.yml
  quint:
    name: quint
    runs-on: ubuntu-latest
    timeout-minutes: 20
```

### Baseline

At `base`, `07749286fd35bff444b59ce988b68d4f7794be75`, on the untouched worktree, before
any tracked file changed. `just check`: its log, `ai_tmp/qm05/baseline-check.log`, does
not print the commit, and neither its exit status nor its wall time is on file
(`ai_tmp/qm05/findings.md`, lines 17 to 19). Its last five lines (the last is line
1427), the output before them left out for length:

```text
...
==> just check-clean
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
```

No output of `git status --short` from the baseline is on file. What is on file is the
gate's own `check-clean` line above.

Then `just verify-quint`, at `07749286fd35bff444b59ce988b68d4f7794be75` on the same
untouched worktree, through `ai_tmp/qm05/baseline-verify.sh`, which runs the port probe
with its positive control first. The launcher printed the commit, the listener's `lsof`
line, `port 8822 free`, the recipe's exit status and the wall time to the session only:
none of that is on file (checkpoint 1, B08; its second round, R2-7, still open). What
is on file is the recipe's own output, which ends in its `verified in` line, a line the
recipe prints only on a pass. `ai_tmp/qm05/baseline-verify.log`, whole, 25 lines:

```text
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: pachinko_walk: Canary violated (12 s, port 53978)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (78 s, port 53992)
verify-quint: pachinko_walk: witness_PublisherJoins reached (7 s, port 54094)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (7 s, port 54107)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (8 s, port 54119)
verify-quint: pachinko_walk: witness_PublishNewKey reached (7 s, port 54132)
verify-quint: pachinko_walk: witness_Supersede reached (8 s, port 54144)
verify-quint: pachinko_walk: witness_DropStalePublish reached (8 s, port 54157)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (8 s, port 54177)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (8 s, port 54232)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (8 s, port 54249)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (10 s, port 54262)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (10 s, port 54274)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (9 s, port 54286)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (10 s, port 54303)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (9 s, port 54355)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (7 s, port 54369)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (8 s, port 54384)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (8 s, port 54396)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (8 s, port 54409)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (7 s, port 54425)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: quint: verified in 280 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

280 s, the recipe's own figure, is the baseline for claim 12. The pass took 78 s of it.

### Claims

Step 2's probes ran at `07749286fd35bff444b59ce988b68d4f7794be75` on scratch modules
under `ai_tmp/qm05/probes/`, with nothing tracked changed; their logs print no commit.
The runs of steps 4 to 6 were made before the work commit, at
`07749286fd35bff444b59ce988b68d4f7794be75` on the worktree with uncommitted changes.
Steps 5 and 6 each have a `.meta` file that holds the count of listeners on 8822 before
and after, the commit, the SHA-256 of the model, of each patch and of
`quint/verify.txt`, the exit status and the seconds. Step 4 has none.

Steps 5 and 6 ran on the model as it stood then (`72d89396...`, draft n2). The model as
committed differs from it in four places, every changed line a comment, and eleven
patches differ from step 6's in their hunk headers alone
(`ai_tmp/review/QM05-2/applied.md`, "Checksums"). By the same file no
`just verify-quint` ran with checkpoint 2's fixes, and none was on file when these notes
were drafted, so Verification's run is the first of the recipe on the model as
committed.

**Claim 12: not shown, and expected to fail in CI, by estimate. The recipe alone takes
1180 s here, twenty seconds short of the job's twenty minutes before any setup, and the
maintainer ruled the lever.** The whole recipe; steps 5 and 6 exit 0 by their `.meta`
files:

| Run | Commit and tree | Properties | Mutants | Total | The pass |
| --- | --- | --- | --- | --- | --- |
| step 1, the baseline (`ai_tmp/qm05/baseline-verify.log`, lines 25 and 4) | `07749286fd35bff444b59ce988b68d4f7794be75`, untouched | 28 | 10 | 280 s | 78 s |
| step 5, the first green run (`ai_tmp/qm05/logs/step5-green.log`, lines 28 and 4; `step5-green.meta`) | `07749286fd35bff444b59ce988b68d4f7794be75`, uncommitted changes | 40 | 10 | 1031 s | 711 s |
| step 6, with the nine new patches (`ai_tmp/qm05/logs/step6-mutants.log`, lines 37 and 4; `step6-mutants.meta`) | `07749286fd35bff444b59ce988b68d4f7794be75`, uncommitted changes | 40 | 19 | 1180 s | 702 s |

The baseline's exit status is not on file (Baseline); its `verified in` line is. Two
runs of the recipe on a scratch directory came before these, on draft e2 with 19
patches: 1287 s with other work beside it, and 1207 s with the pass at 735 s
(`ai_tmp/qm05/logs/recipe-scratch-e2-run2.log` and `-run3.log`, each one's last line and
line 4). The 1207 s is the figure put to the maintainer at the Stop.

`timeout-minutes` of the `quint` job is 20 (`.github/workflows/ci.yml`, line 193), and
step 6 stops where the job would pass 15 of them. 1180 s is 19 min 40 s. QM03's
hand-back quotes 66 s for the setup action and 1 s, 3 s and under 1 s for the three
installs in CI (`.scratch/quint-model/QM03-verify-recipe-and-ci.md`, "Time budget", the
table under "In CI"): about 70 s. QM04's hand-back ("In CI") has its recipe at 600 s and
342 s in CI against 299 s on this machine, 2.0 and 1.14 times. So the job is estimated
at about 1415 s (70 s plus 1180 s × 1.14, 23 min 35 s) to about 2430 s (70 s plus
1180 s × 2.0, 40 min 30 s), over the timeout either way. Both figures are estimates
until the job runs: this recipe has not run in CI. `ai_tmp/qm05/findings.md` (lines 420
to 424) made the same estimate on the scratch sum of 1173 s, at 1.2 and 2.1 times
against QM04's 286 s, and had 23 to 41 minutes before setup.

The ruling (`ai_tmp/qm05/rulings.md`, answer 1, at the Stop that opens step 4, on the
scratch figures): "Shard across CI jobs". A ticket of its own changes
`scripts/verify-quint.sh` and `ci.yml` so that the pass is split by property into
several parallel CI jobs, with witnesses and mutants in jobs of their own, and QM05
does not merge until that ticket lands. Step 6's run on the tracked model gave the same
answer as the scratch runs. No further ruling at step 6 is on file. No domain was
shrunk, the bound was not lowered and no mutant was dropped. Departures, 20.

Step 6's green run, at `07749286fd35bff444b59ce988b68d4f7794be75` with uncommitted
changes, before checkpoint 2's fixes. `ai_tmp/qm05/logs/step6-mutants.meta`, less its
21 checksum lines, then `ai_tmp/qm05/logs/step6-mutants.log`, whole, 37 lines:

```text
port 8822 listeners before: 0
07749286fd35bff444b59ce988b68d4f7794be75
...
exit 0, 1180 s
port 8822 listeners after: 0
verify-quint: quint: 1 instance, 40 properties, 12 witnesses, 19 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer ...
verify-quint: pachinko_walk: Canary violated (17 s, port 62728)
verify-quint: pachinko_walk: 40 properties hold for 6 steps (702 s, port 62740)
verify-quint: pachinko_walk: witness_PublisherJoins reached (10 s, port 63369)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (10 s, port 63382)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (10 s, port 63395)
verify-quint: pachinko_walk: witness_PublishNewKey reached (11 s, port 63443)
verify-quint: pachinko_walk: witness_Supersede reached (10 s, port 63461)
verify-quint: pachinko_walk: witness_DropStalePublish reached (10 s, port 63478)
verify-quint: pachinko_walk: witness_PullWithinLease reached (12 s, port 63492)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (12 s, port 63503)
verify-quint: pachinko_walk: witness_HoldRecord reached (12 s, port 63551)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (9 s, port 63570)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (11 s, port 63586)
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (13 s, port 63601)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (20 s, port 63612)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (18 s, port 63659)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (11 s, port 63679)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (14 s, port 63694)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (11 s, port 63710)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (11 s, port 63757)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (10 s, port 63775)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (10 s, port 63789)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (11 s, port 63804)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (10 s, port 63816)
verify-quint: qm05-batch-exceeds-cap: caught by OldestFirst (28 s, port 63861)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (14 s, port 63895)
verify-quint: qm05-empty-batch-not-answered: caught by effect_PullWithinLease (16 s, port 63909)
verify-quint: qm05-held-key-handed-again: caught by OneVisitPerKeyPerLease (14 s, port 63952)
verify-quint: qm05-lease-holder-told-no-pocket: caught by LeaseHolderPullsWithinLease (11 s, port 63973)
verify-quint: qm05-release-leaves-record-held: caught by OutstandingOnlyWhileLeased (13 s, port 63990)
verify-quint: qm05-second-consumer-handed-leased-pocket: caught by ExclusivePocket (17 s, port 64004)
verify-quint: qm05-stale-publish-requeues-held-record: caught by HeldSetStableUntilLeaseEnds (15 s, port 64050)
verify-quint: qm05-zero-pull-batch: caught by PullBatchPositive (10 s, port 64072)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer ...
verify-quint: quint: verified in 1180 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs
```

Step 5's first green run, at `07749286fd35bff444b59ce988b68d4f7794be75` with
uncommitted changes, before step 6's patches: twelve witnesses reached, the three this
ticket owns among them, and the ten earlier mutants caught, QM03's two re-cut.
`ai_tmp/qm05/logs/step5-green.meta`, less its 12 checksum lines, then lines 1, 3, 4, 11,
13, 16 and 28 of `ai_tmp/qm05/logs/step5-green.log`; the lines left out are nine
`reached` lines and ten `caught by` lines, each for the witness or the mutant and the
property that step 6's log has on the same line, and the two long lines:

```text
port 8822 listeners before: 0
07749286fd35bff444b59ce988b68d4f7794be75
...
exit 0, 1031 s
port 8822 listeners after: 0
verify-quint: quint: 1 instance, 40 properties, 12 witnesses, 10 mutants
...
verify-quint: pachinko_walk: Canary violated (18 s, port 61464)
verify-quint: pachinko_walk: 40 properties hold for 6 steps (711 s, port 61497)
...
verify-quint: pachinko_walk: witness_PullWithinLease reached (13 s, port 62283)
...
verify-quint: pachinko_walk: witness_HoldRecord reached (11 s, port 62312)
...
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (13 s, port 62396)
...
verify-quint: quint: verified in 1031 s: 1 instance, 40 properties, 12 witnesses, 10 mutants, 24 runs
```

Step 4's red run, at `07749286fd35bff444b59ce988b68d4f7794be75` with uncommitted
changes: `just verify-quint` failed before the actions changed. It met `OldestFirst`
first, with `effect_PullClaimsFrontPocket`, in the pass, after the canary, at a claim
that hands out nothing: a state where `c0` holds a lease on pocket `b` and the pocket's one record is
still queued. What the red model was is under Departures, 14. By the executing agent's
record (`ai_tmp/qm05/rulings.md`, "Steps 4 and 5, as they ran") the run exited 1 after
63 s, port 8822 had been shown free, and `just check-quint` had printed `check-quint: 1
.qnt file(s) typecheck with Quint 0.34.0` on that tree; none of those three is in a
file, and step 4 has no `.meta` (checkpoint 2, breakage B04). The log's last line holds
the exit status. `ai_tmp/qm05/logs/step4-red.log`, lines 1 to 7 and 41 to 48 of 48; the
lines left out are the counterexample's last state:

```text
verify-quint: quint: 1 instance, 40 properties, 12 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer ...
verify-quint: pachinko_walk: Canary violated (18 s, port 60806)
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: effect_PullClaimsFrontPocket OldestFirst
verify-quint:   ❌ effect_PullClaimsFrontPocket
verify-quint:   ❌ OldestFirst
verify-quint:   the last 40 lines of its output:
...
verify-quint: | [violation] Found an issue (20844ms).
verify-quint: | Starting Rust evaluator with command: evaluate-at-state-from-stdin
verify-quint: |   ❌ effect_PullClaimsFrontPocket
verify-quint: |   ❌ OldestFirst
verify-quint: | error: found a counterexample
verify-quint: | Shutting down Apalache server
verify-quint: | error: recipe `quint` failed on line 568 with exit code 1
error: recipe `verify-quint` failed on line 502 with exit code 1
```

**Claim 13: the outcome differs from the README's sentence.** The README's row 13
(`.scratch/quint-model/README.md`, line 457) says a false `assume` "can leave no start
state, which passes vacuously". Run on the pinned CLI, a false `assume` changes
nothing. The probe module is `ai_tmp/qm05/probes/probe13.qnt`: one module with `const
cap`, `assume capPositive = cap >= 1`, a property that is true, one that is false on
purpose and `CapPositive = cap >= 1`, and two instances, `probe13_true` (`cap = 1`, the
twin) and `probe13_false` (`cap = 0`).

| Run | Instance | Named | Result | Log, under `ai_tmp/qm05/logs/` |
| --- | --- | --- | --- | --- |
| the control | the twin | `TrueProp` | `[ok] No violation found (2981ms).` | `p13-probe13_true-TrueProp.log`, line 87 |
| the control | the twin | `FalseProp` | `[violation] Found an issue (3038ms).`, `❌ FalseProp`, `error: found a counterexample` | `p13-probe13_true-FalseProp.log`, lines 90 to 93 |
| the probe | `assume` false | `TrueProp` | `[ok] No violation found (2996ms).` | `p13-probe13_false-TrueProp.log`, line 87 |
| the probe | `assume` false | `FalseProp` | `[violation] Found an issue (3149ms).`, `❌ FalseProp`, `error: found a counterexample` | `p13-probe13_false-FalseProp.log`, lines 90 to 93 |
| the `assume` named as an invariant | each | `capPositive` | exit 1, `Error: Couldn't find any result for id 6 while Inferring effect for capPositive`, on both | `p8822-p13-true-assume-named.log`, `p8822-p13-false-assume-named.log`; `probes-8822.txt` |
| the bound as a property | the twin | `CapPositive` | `[ok] No violation found (2959ms).` | `p13-probe13_true-capPositive.log`, line 79 |
| the bound as a property | `cap = 0` | `CapPositive` | `[violation] Found an issue (3011ms).`, `❌ CapPositive`, `error: found a counterexample` | `p13-probe13_false-capPositive.log`, lines 80 to 83 |

So the twin reports the false property, which is the control, and the instance whose
`assume` is false reports it too and still passes the true one: a `verify` neither
selects an `assume` nor is stopped by a false one. Naming one as an invariant is an
internal error of the CLI whether it is true or false. The runs of every row but the
fifth were by hand on port 8822 through `ai_tmp/qm05/v.sh`, which refuses to run with a
listener there; the wrapper's own output was not kept for them, and each log shows
`Launching Apalache server on localhost:8822`. Each of the three logs that reports a violation
ends with the recipe's `exit code 1` line; the exit status of the three passing runs is
not in their logs. The two logs named `...-capPositive.log` hold the runs of the
property `CapPositive`: the first run that named the `assume`, whose log name differed
only in case, left no log on this file system, and was made again into the two
`p8822-` logs after checkpoint 1 (checkpoint 1, B06). `just quint typecheck
ai_tmp/qm05/probes/probe13.qnt`: exit 0, recorded after checkpoint 1
(`ai_tmp/qm05/logs/probes-8822.txt`).

The difference went to the maintainer at the Stop (item 2 of the carried list). Design
point 1's recommended answer does not rest on it and was ruled as recommended. Decision
0022 records the outcome. The README's sentence is unchanged: Open points.

**Claim D: fails as worded; what it is for holds of the form used.** Neither operator
the claim names can be used. `getOnlyElement` stops in Apalache's conversion before any
state is checked, with a collision and without one: `error: internal error: while
parsing in Apalache:` (`ai_tmp/qm05/logs/old-g-walk-InOrder.log` and
`old-g-collide-InOrder.log`, line 22 of each). `chooseSome` was not run here: it is
QM02's result that the pinned Rust evaluator does not support it. With form d of
`oldest` (claim E), two records at one position are reported as a violation and not as
an error: `[violation] Found an issue`, `❌ InOrder`, `error: found a counterexample`
(`ai_tmp/qm05/logs/old-d-collide-InOrder.log`, lines 121 to 124, on port 19803; and
again on port 8822, exit 1, `ai_tmp/qm05/logs/probes-8822.txt`). The second half of the
claim's check is step 6's: `qm04-new-key-reuses-position` is still `caught by
UniqueRecordPosition` (`ai_tmp/qm05/logs/step6-mutants.log`, line 22, above).

**Claim E: fails for the recommended form of `oldest`; holds for form d, which is
used.** Apalache refuses a list built over `range(0, <length>)` where the length depends
on the state: `error: <unknown>: Input error (see the manual): Expected a constant
integer expression.` (`ai_tmp/qm05/logs/old-a-walk-InOrder.log`, line 76). Form d is the
ticket's stated alternative, a fold over the set that keeps the record with the smaller
position, taken `recordKeys.size()` times by `foldl` over a `range` of that constant
length (`quint/pachinko.qnt`, lines 481 to 490). Its three probes on port 8822, each
through `just quint verify` on `ai_tmp/qm05/probes/probe_oldest_d.qnt`, six steps, with
the typecheck of the module (exit 0) and the port probe's positive control in the same
file, whose first line gives the commit, `07749286fd35bff444b59ce988b68d4f7794be75`.
`ai_tmp/qm05/logs/probes-8822.txt`, its lines for the three runs, less the two lines of
Apalache's own that follow each:

```text
== p8822-old-d-walk-InOrder: exit 0, 4 s (probe_oldest_d_walk, max-steps 6, --invariants InOrder)
[ok] No violation found (3969ms).
== p8822-old-d-walk-Short: exit 1, 4 s (probe_oldest_d_walk, max-steps 6, --invariants Short)
  ❌ Short
[violation] Found an issue (3298ms).
error: found a counterexample
== p8822-old-d-collide-InOrder: exit 1, 5 s (probe_oldest_d_collide, max-steps 6, --invariants InOrder)
  ❌ InOrder
[violation] Found an issue (3416ms).
error: found a counterexample
```

The file records one `lsof` check before the three runs and the positive control after
them, not a check before each run (checkpoint 1, second round, R2-3, open). Forms b and
c also verified, and form g is the `getOnlyElement` of claim D
(`ai_tmp/qm05/findings.md`, "Claims D and E"). The `typecheck` of the four probe modules
other than `probe_oldest_d.qnt` and `probe13.qnt` is not on file (the same file, lines
28 to 31). `oldest` takes at most `recordKeys.size()` records, which is enough because a
pocket never has more records than `recordKeys` has keys; no property states that, and a
ticket that adds a record another way revisits it (the same file, lines 100 to 103).

### Design rulings

The maintainer ruled on 2026-12-03 in two dialogs, which together are the Stop that
opens step 4 (`ai_tmp/qm05/rulings.md`, verbatim; the page put to the maintainer is
`ai_tmp/qm05/show-me-qm05-stop.html`). Both were at `base`,
`07749286fd35bff444b59ce988b68d4f7794be75`, before any tracked file changed, with
checkpoint 1's verdicts and the probes in hand. The second followed the Neon review the
first asked for. The numbers are those of `rulings.md`. The base was ruled earlier
(Base and branch).

| Ruling | What was ruled | Against the ticket |
| --- | --- | --- |
| 1, CI time | "Shard across CI jobs": a ticket of its own splits the pass by property into parallel CI jobs, with witnesses and mutants in jobs of their own. QM05 cannot merge until it lands | step 6 would stop and ask; asked and ruled before step 4, on the scratch figures (Claims, 12) |
| 2, next step | "Cheap rewrites, then step 4": the rewrites that change no design point, on scratch, each timed on the heavy shard on port 8822. With the note: "make sure, that we are not losing fidelity or safety. We still want to emphasize correctness and utility of the models. We want to make sure we're following best practices generally, but also specific to this tool. That said, where we are not violating our intent, missing our goals, faster is generally better." | not in the ticket; none was adopted (below) |
| 3, design | not ruled in the first dialog: "Also, request another review this time from Neon (via `agy`)." | a review the ticket did not plan (Departures, 12) |
| 4, shared rule 10 | "They stand; record it": the 167 own-port runs are kept as measurements of time and of which property reports each mutant; anything a step quotes as evidence comes from port 8822 or the recipe | Departures, 3 |
| 5, a lease holder's pull | "Take it, reword the Non-goal": `LeaseHolderPullsWithinLease` also requires `fired.contains(PullWithinLease)` | against the letter of the Non-goal as it stood; Departures, 7 |
| 6, what six steps do not reach | "Disclose + hand runs + ticket": the words go in the plan, the hand-back and decision 0022; four properties alone at 7 steps, once, on port 8822, recorded as observed once by hand; a seeded-start ticket drafted for review. With the note: "Should seeded start be the only start?" | Coverage later tickets add; Open points |
| 7, design | "Accept all recommended": design points 1 to 11 as the plan takes them; departures a to f; g and h; section 8's recommended answers. No new committed mutant beyond the ninth while CI time is open | the tables below |
| 8, beside QM05 | both: draft the sharding ticket, a file, uncommitted until the maintainer says; time `checker.smt-encoding: arrays` and `rewriter.shortCircuit: true` by hand on port 8822, a figure counting only after the canary is violated and the mutants are still reported under the same file | Open points |

**The design points, as ruled by answers 5 and 7.** Line numbers are those of
`quint/pachinko.qnt` as these notes were drafted, 1621 lines, SHA-256 `8d89ea86...`
(`ai_tmp/review/QM05-2/applied.md`).

| Point | Ruling | Where the model shows it |
| --- | --- | --- |
| 1, a config bound | recommended: a property over the constant, with a mutant that sets it to 0. No `assume` | `max_pull_batch` (line 55), `PullBatchPositive` (702 and 703), 2 in `pachinko_walk` (1618); `qm05-zero-pull-batch` |
| 2, the black boxes | `min` and `min_by` as recommended; `oldest` in the ticket's alternative form (departure a). The model uses neither `getOnlyElement` nor `chooseSome` | `min` (473), `frontPocket`, QM02's and unchanged (214), `oldest` (481 to 490) |
| 3, `OldestFirst` never reads `oldest` | as written, with clause b beside it in the two effects | `isOldestBatch` (951), read by `OldestFirst` (1465) and by both pull effects (1011, 1056) |
| 4, a held record | recommended: the status carries the held rank, the held payload, the mark and the deferred position. An element of the batch leaves the mark out (item 19) | `Mark`, `DeferredPosition`, `Held`, `RecordStatus` (80 to 83); `HandedRecord` (135 and 136) |
| 5, the four guarantees | as the table; no fifth ghost. `ownMark` takes a lease and a record key and no step. `ExclusivePocket` gains h | `ExclusivePocket` (1441), `OldestFirst` (1465), `OneVisitPerKeyPerLease` (1480), `ownMark` (1489), `heldVersionShed` (1498), `heldSetKept` (1520), `heldSetGrowsByPull` (1542), `HeldSetStableUntilLeaseEnds` (1560) |
| 6, the gap | as written: the step is unanswered, and `PublishAnsweredByOneRule` carries one named exception that QM07 deletes | `awaitsDeferBehindHeldVersion` (1334), read at 1359; the header's line 33 |
| 7, chained rules | as written, reading the batch in `answer` (item 15) | `guard_HoldRecord` (453), `guard_RequeueUnsettledRecord` (612), `chained` (1244), `FiredMatchesGuards` (1273 and 1274) |
| 8, T46 | as written; item 18 left to T46 | `guard_PullClaimsFrontPocket` (440) reads no limit; `pullLimits` is -1 to 3 (1617) |
| 9, the lease's extension | as written: it waits for the clock | the header's line 39; the comment in `effect_PullWithinLease` (1018 and 1019) |
| 10, the bound | stays 6 (departure f) | `quint/verify.txt`, unchanged: `pachinko_walk max-steps=6` |
| 11, a lease holder's pull | recommended, the property and the ninth mutant (departure c), and by ruling 5 the property also says `PullWithinLease` answers it | `LeaseHolderPullsWithinLease` (1308 to 1317); `qm05-lease-holder-told-no-pocket` |

The ticket's open point on a fifth ghost is ruled with point 5: none.

**The departures a to h**, as the Stop's page letters them; a to f were also put to the
Neon reviewers (`ai_tmp/review/QM05-neon/brief-common.md`).

| | Departure | Ruling 7 | Where |
| --- | --- | --- | --- |
| a | `oldest` in the ticket's alternative form: the record with the smallest position is taken `recordKeys.size()` times. Apalache refuses the recommended form (Claims, E) | accepted | lines 481 to 490 |
| b | one clause in `effect_PullWithinLease` and `effect_PullClaimsFrontPocket`: a batch with a record has `HoldRecord` in `fired` (checkpoint 1, B01) | accepted; no tenth mutant (item 13) | lines 1016 and 1061 |
| c | a ninth mutant, `qm05-lease-holder-told-no-pocket`, and its property (design point 11) | accepted; with ruling 5's clause | lines 1308 to 1317 |
| d | `qm05-batch-skips-oldest` re-cut so that the batch keeps its length (checkpoint 1, B02) | accepted; its description reworded (item 16) | the patch, lines 1 and 12 to 14 |
| e | the two pull effects name the pocket and the lease from the batch in `answer`, with bounds checks, where the first draft quantified over both | accepted | lines 1002 to 1009 and 1050 to 1054 |
| f | the bound stays 6: design point 10's "plus two" is stale since QM04's ruling T | accepted | `quint/verify.txt` |
| g | the release's twin of b: a held, unsettled record with nothing deferred in the released pocket in `prev` has `RequeueUnsettledRecord` in `fired` (Neon, NF1 and NS-02) | accepted | `effect_ReleaseRequeuesPocket`, lines 1149 to 1159 |
| h | `batch.consumer == taken.consumer` in `ExclusivePocket` (Neon, NF2) | accepted | line 1446 |

**Section 8's items** (`ai_tmp/qm05/plan.md`, section 8), as ruled by answers 4 and 7.
Items 1 to 5 and 7 to 11 are the design points, the claims, the counts, decision 0022's
lines, the bound, time and the branch, each under its own heading in these notes.

| Item | Question | Ruling | Where |
| --- | --- | --- | --- |
| 6 | QM04's handed-back D04: `effect_PullFindsNoPocket` did not say from `prev` that no pocket was queued | one conjunct, no new mutant | line 1114; controlled once (below) |
| 12 | the 167 own-port runs | answer 4: they stand | Departures, 3 |
| 13 | clause b: keep it, and commit its control as a mutant? | kept; no mutant | departure b |
| 14 | a conjunct on `HeldSetStableUntilLeaseEnds` for a version handed out and shed in one step | only if its time is unchanged; it was not, so it is not added and the words carry it | decision 0022, "The four guarantees of a pull"; the timing below |
| 15 | `FiredMatchesGuards` reads the batch in `answer` | accepted | `chained`, line 1244 |
| 16 | the re-cut skip mutant's description; a mutant for "in that order" | the description gains "where more are queued than the batch takes"; no new mutant | the patch's line 1; the ticket's row |
| 17 | the ticket's sentence on a lapse | reworded: "asks nothing about the ended lease on that step" | the ticket, design point 5 |
| 18 | T46 would push one mutant to seven steps | left to T46 | Open points |
| 19 | an element of the batch does not carry `record.mark` | stays; the comment says the mark is left out | lines 135 and 136 |
| 20 | two lines of `ReleaseRequeuesPocket` with no comment | the two comments added | lines 1130 and 1136 |

**Item 6, the control.** By hand on port 8822, one at a time, at
`07749286fd35bff444b59ce988b68d4f7794be75` on scratch copies, with a `queued_pockets`
that leaves out pocket `a`. Without the conjunct (n1) all 40 properties hold for 4
steps; with it (n2) `effect_PullFindsNoPocket` alone is reported.
`ai_tmp/qm05/logs/controls-n2.txt`, its first two runs, the first line cut:

```text
== ctl-n-n1-Q-all40-4: exit 0, 26 s (pachinko_walk, max-steps 4, --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer ...
[ok] No violation found (24120ms).
State 0: Checking 40 state invariants                             I@15:06:20.476
The outcome is: NoError                                           I@15:06:29.719
== ctl-n-n2-Q-nopocket-4: exit 1, 12 s (pachinko_walk, max-steps 4, --invariants effect_PullFindsNoPocket)
  ❌ effect_PullFindsNoPocket
[violation] Found an issue (9548ms).
error: found a counterexample
State 0: Checking 1 state invariants                              I@15:06:40.775
The outcome is: Error                                             I@15:06:41.876
```

**Item 14, the timing.** `HeldSetStableUntilLeaseEnds` alone at 6 steps on port 8822,
one run at a time: 142 s and 138 s without the conjunct (n2, twice) and 159 s with it
(`ai_tmp/qm05/draft/n2b/`), each exit 0 (the same file, its last three runs). The
ruling adds the conjunct only if the time is unchanged, so it is not in the model.
Decision 0022 says what carries it: that the step sheds none of the version it hands
out is said by the pull effects' frame.

**Ruling 2, the rewrites.** Four variants of the three rewrites were each timed once on
the slowest of four quarters of the properties (ten properties, 6 steps, port 8822):
405 s, 352 s, 362 s and 335 s (`ai_tmp/qm05/logs/heavy6-rewrites.txt`) against 355 s
for draft e2 (`ai_tmp/qm05/logs/pass6-quarters.txt`, `p8822-pass6-quarter-mod0`). Noise
between runs was not measured, three reviewer processes ran beside the 405 s run
(`ai_tmp/review/QM05-neon/applied.md`), and none was adopted. The four quarters took
136 s, 156 s, 156 s and 355 s; the last three are in `pass6-quarters.txt` with their
exit status, and the first is the executing agent's record
(`ai_tmp/qm05/rulings.md`, line 29): its log holds the checker's `[ok] No violation
found (133431ms).` and no wrapper line (checkpoint 2, breakage B04). So is the 75 s of
the pass at 5 steps that the Stop's page gives: its log,
`ai_tmp/qm05/logs/p8822-pass5-amended-awake2.log`, holds `[ok] No violation found
(72833ms).` and `State 0: Checking 40 state invariants`.

**Ruling 8, the two settings.** Each timed once by hand on port 8822 on the model of
step 6's run (`ai_tmp/qm05/draft/final/pachinko.qnt`), on the same ten properties at 6
steps, through `--apalache-config` (`ai_tmp/qm05/logs/settings-and-seven.txt`):

| Setting | Result |
| --- | --- |
| none | exit 0, 349 s |
| `checker.smt-encoding: arrays` | exit 1 after 12 s, `error: assertion failed` |
| `rewriter.shortCircuit: true` | exit 0, 327 s |

One run each, and not like for like: by the modification times of
`ai_tmp/review/QM05-2/pid-<lens>.txt` and `last-<lens>.md`, checkpoint 2's three
reviewers ran beside almost all of the first run and one of them beside part of the
last. By the ruling a figure counts only after the canary is violated and the mutants
are still reported under the same file, and no such run is on file, so 327 s against
349 s is not a gain. Neither setting is in the recipe. Open points.

### Checkpoint 1: the plan

**Harness and model.** Codex, Sol, read-only, once per lens. Each log's header reads
`OpenAI Codex v0.172.0`, `model: gpt-6.2-sol` and `sandbox: read-only`
(`ai_tmp/review/QM05-1/log-conformance.txt`, `log-breakage.txt`, `log-round2.txt`).
Codex was on `PATH`, so the fallback was not used. What is on file:
`findings-<lens>.md` is there for each under a first line `Source: last-message`; each
of the three logs ends with the reviewer's own `REVIEW COMPLETE`; and the only "usage
limit" text in any of them is in the reviewer's reads of files that carry the review
deltas, not an error. No file holds the exit status of a lens's process or the command
line that started it, and that `codex exec --help` was read on the day is not on file
(looked for under `ai_tmp/qm05/` and `ai_tmp/review/QM05-1/`; the briefs are there).

**What was reviewed.** `ai_tmp/qm05/plan.md` with `ai_tmp/qm05/findings.md`, the
round-1 draft of the model and the 19 round-1 patches, kept as they were read under
`ai_tmp/qm05/round1/`, at `base`, `07749286fd35bff444b59ce988b68d4f7794be75`, before any
tracked file changed. The raw files are under `ai_tmp/review/QM05-1/`.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 9160 | 9: C01 to C09 |
| `breakage` | 11420 | 11: B01 to B11 |
| second round, over the fix diff | 6731 | 7: R2-1 to R2-7 |

**Findings and verdicts.** 20 findings, one high: 16 valid, 4 valid in part, none
invalid (`verdicts.md`, which holds `verdicts-conformance.md` and
`verdicts-breakage.md` whole). Triage was by two fresh subagents, one per lens, by
reading only. The severity is the triage's; where the reviewer's was higher the cell
says so. "Item N" is an item of the plan's section 8, ruled under Design rulings.

| Id | Sev | Verdict | Reason | What was done |
| --- | --- | --- | --- | --- |
| C01 | Low (found Med) | valid in part | of a record newly held, `HeldSetStableUntilLeaseEnds` says only who handed it out; a pull that sheds the version it hands out is refused by the pull effects' frame alone. The lease-end half is as the ticket intends | plan worded; the conjunct carried as item 14 |
| C02 | Med | valid in part | "asks nothing of that step" on a lapse holds of the lapsed lease only, and QM08 names a mutant on that path with this property | plan worded; with B03, item 17 |
| C03 | Low (found Med) | valid | `chained` takes the batch from `answer`, so `FiredMatchesGuards` alone does not refuse a batch that wrongly lacks records; `isOldestBatch` does | plan worded; item 15 |
| C04 | Med | valid | `effect_PullFindsNoPocket` says nothing of `prev`'s pockets, and the action and the label check share `queued_pockets` (QM04's D04) | item 6 |
| C05 | Med | valid | 167 verifies by hand passed a `--server-endpoint` of their own, against shared rule 10 | `findings.md` worded; the three form-d probes run again on 8822; item 12 |
| C06 | Low | valid in part | the plan compared a publish onto a held key by the record's state and not by history: after the gap publish the Allium's stored rank is the higher one | plan worded, in B05's text; the header ending it offers not applied |
| C07 | Low | valid | the header listed "a record's mark" as not modelled while the draft writes one, and said nothing of the order of a lease's held records | two header lines reworded on the draft |
| C08 | Low | valid | the plan put a claim at a limit that is not positive after T46's conjunct, which removes it | plan worded |
| C09 | Low | valid | the recipe makes its checks of a patch for all 19 before its first verify; the plan said only two went through it | plan and `findings.md` worded, in B11's text |
| B01 | High | valid | `handed` and `chained` read one guard, so a `guard_HoldRecord` that wrongly refused handed one key out twice under a lease with all 40 properties holding | clause b in both pull effects, with its control; item 13 |
| B02 | Med | valid | round 1's skip mutant was caught by the exact-length clause on an empty batch, with both ordering clauses vacuous | the patch re-cut, with its control and a reverse-order control; item 16 |
| B03 | Med | valid | the same sentence as C02: the property quantifies over every lease | plan worded, in C02's text; item 17 |
| B04 | Med | valid | the same gap as C04 | item 6 |
| B05 | Med | valid | the plan's table of publishes stops at one publish from a shared state; after the gap publish the Allium and the model share none | plan worded |
| B06 | Med | valid | no log held the error quoted for the `assume` named as an invariant | the run made again on port 8822, into logs of its own |
| B07 | Low | valid | claim D names two operators, and neither can be used | plan worded |
| B08 | Low | valid | the baseline launcher's output went to no file | `findings.md` says so; the exit statuses stay unrecorded (Baseline) |
| B09 | Med | valid in part | the step times given for the planned draft were another draft's, and "alone" could be read as the machine's load | plan and `findings.md` worded |
| B10 | Med | valid | the timing conclusions outran the runs: the reduced runs were cut off, and the file built for a cap of 1 is byte for byte the unreduced draft | worded; the row for a lower cap removed |
| B11 | Low | valid | the mutant and witness runs "one at a time" were launched together, eight at once | plan and `findings.md` worded |

**Applied.** By the lead, on scratch (`ai_tmp/review/QM05-1/applied.md`, which says so):
clause b (B01), the two header lines (C07) and the re-cut skip patch (B02), twelve
changed or added lines of the draft in all, and the wording in the plan and in
`findings.md`. No tracked file changed. **Put to the maintainer:** items 12 to 17 and
the question that ends item 6. **Handed back:** nothing; the recipe's port clash
(Departures, 17) was carried to the Stop as an observation.

**The controls**, by hand on port 8822 at
`07749286fd35bff444b59ce988b68d4f7794be75` on scratch copies. The file records one
`lsof` check before each group of runs, not one before each run (R2-3).
`ai_tmp/qm05/logs/controls-round2.txt`, its five control runs, the first line cut and
Apalache's own two lines after each left out:

```text
== ctl-hold-r1-all40-5: exit 0, 66 s (pachinko_walk, max-steps 5, --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer ...
[ok] No violation found (64062ms).
== ctl-hold-r2-claim: exit 1, 13 s (pachinko_walk, max-steps 6, --invariants effect_PullClaimsFrontPocket)
  ❌ effect_PullClaimsFrontPocket
[violation] Found an issue (10442ms).
error: found a counterexample
== ctl-skip-OldestFirst: exit 1, 15 s (pachinko_walk, max-steps 6, --invariants OldestFirst)
  ❌ OldestFirst
[violation] Found an issue (12159ms).
error: found a counterexample
== ctl-reverse-OldestFirst: exit 1, 15 s (pachinko_walk, max-steps 6, --invariants OldestFirst)
  ❌ OldestFirst
[violation] Found an issue (12927ms).
error: found a counterexample
== ctl-hold-r2-within: exit 1, 17 s (pachinko_walk, max-steps 6, --invariants effect_PullWithinLease)
  ❌ effect_PullWithinLease
[violation] Found an issue (14600ms).
error: found a counterexample
```

The first is B01's broken guard on the round-1 draft, where all 40 properties hold for
5 steps (`State 0: Checking 40 state invariants`): the gap was real. The second and the
fifth are the same guard on draft e2, reported by each pull effect, at states 4 and 5.
The third is the re-cut skip patch, at state 5. The fourth is a batch handed out in
reverse order, a scratch control and not a patch, at state 5.

**The second round.** B01 was high and valid, so one more review ran over the fix diff
(`fix-diff.txt`, `fix-diff-model.txt`). A first attempt was stopped after its log had
been silent for 30 minutes (`log-round2-stalled.txt`) and run again with a brief that
put the model and patch diff first (`ai_tmp/qm05/plan.md`, 11.6). It found no defect in
the model or the patches: "B01's fix closes the reported hole. The re-cut skip mutant
tests the intended ordering clause." Its seven findings are about wording and the
record of evidence. They were not triaged by a separate subagent (Departures, 19). This
was the second and last round, so what is open goes to Open points:

| Id | Sev | What it says | State |
| --- | --- | --- | --- |
| R2-1 | Low | the skip patch's `# mutant:` line gives no condition | closed by ruling 7, item 16: the line now says where |
| R2-2 | Med | two sentences of the plan said the amended draft had no recorded times | corrected by the lead in the plan |
| R2-3 | Med | "made by the ticket's procedure" overstates the port evidence: one check per group of runs is recorded, not one per run | these notes say so where they quote those runs; `findings.md` is unchanged |
| R2-4 | Low | item 12 should name the probes run again on 8822 and say no exception is sought | the lead's answer: none is sought; later runs by hand use 8822, one at a time |
| R2-5 | Low | item 15's "wrongly lacks records" should read "returns a `Batch` with too few records" | open; the plan's wording stands |
| R2-6 | Med | the ablations do not show that no one part of the action is most of the time | decision 0022 now says the parts were not measured apart (checkpoint 2, C04) |
| R2-7 | Low | still to record: the baseline launcher's port control, and the typechecks of four probe modules | open; neither is on file (Baseline; Claims, E) |

**Re-run.** Checkpoint 1 reviews a plan, so no gate's output belongs to it. What ran
after its fixes was the whole recipe on the scratch directory, on draft e2 and the 19
patches, at `07749286fd35bff444b59ce988b68d4f7794be75` with nothing tracked changed:
exit 0 by the plan's record (11.5), each of the 19 mutants caught by the property it
names. Lines 1, 3, 4, 28 and 37 of `ai_tmp/qm05/logs/recipe-scratch-e2-run3.log`; the
log does not print the commit:

```text
verify-quint: ai_tmp/qm05/scratch-e2: 1 instance, 40 properties, 12 witnesses, 19 mutants
verify-quint: pachinko_walk: Canary violated (19 s, port 52453)
verify-quint: pachinko_walk: 40 properties hold for 6 steps (735 s, port 52499)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (14 s, port 53728)
verify-quint: ai_tmp/qm05/scratch-e2: verified in 1207 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs
```

**A further review at the same Stop: Neon.** Not a checkpoint of this ticket: the
maintainer asked for it in ruling 3 (Departures, 12). All of it is in
`ai_tmp/review/QM05-neon/applied.md`.

- Harness and model: `agy --model gemini-4-neon-high --mode plan`, headless, file reads
  only, which is the lead's reading of "Neon". Three lenses, one process each:
  fidelity, safety and practice. Each `findings-<lens>.md` ends `REVIEW COMPLETE`, and
  each `stderr-<lens>.log` is empty.
- Reviewed: draft e2, the 19 scratch patches, the plan and `model.diff`, at
  `07749286fd35bff444b59ce988b68d4f7794be75` with nothing tracked changed.
- 19 findings, NF1 to NF7, NS-01 to NS-06 and NP01 to NP06, with judgements of four
  rewrites and five settings. Triage by two fresh subagents, by reading:
  `verdicts-fs.md`, 13 ids, 7 valid, 6 valid in part, none invalid, none high once
  checked and two medium; `verdicts-practice.md`, 16 items, 5 valid, 11 valid in part,
  none invalid.

| Id | Sev (triage) | Verdict | Reason | What was done |
| --- | --- | --- | --- | --- |
| NF1, NS-02 | Low (found High) | valid in part | the release had no twin of clause b; all 40 pass only with two faults at once | g, on n1, with its controls |
| NF2, NS-05 part 2 | Low | valid in part | true of `ExclusivePocket` alone; a pull effect reports it in the full pass | h, on n1, with its control |
| NS-05 part 1 | Low | valid | `step` writes `prev` and `last`, and the properties trust them | one sentence in decision 0022 |
| NF3 | Low | valid in part | `heldSetGrowsByPull` does not tie the held copy to the batch; `effect_HoldRecord` reports it | words in decision 0022; the conjunct is item 14's |
| NF4 | Low | valid | the argument from one step to a lease needs four more premises | decision 0022's argument names them |
| NF5, NS-01 | Med | valid | no state within six steps has two active leases | ruling 6; Coverage later tickets add |
| NF6 | Low | valid in part | `OldestFirst` says nothing where a pull hands back no batch: design point 3 for one case, NS-03 for the other | no change of its own |
| NS-03, NF7 | Med (NF7 Low) | valid | `limit >= 1` wrongly added to `guard_PullWithinLease` passed everything, at any bound | ruling 5: the positive clause; the comment "less its mark" |
| NS-04 | Low (found Med) | valid | 23 of the 40 properties are named by no mutant | decision 0022's count; "Invariants checked and not mutation-tested" |
| NS-06 | Low | valid | nothing is lost by checking the properties in separate runs; the recipe's counts could be | four requirements, carried by the sharding ticket's draft |
| NP01 to NP06, G | not rated by the triage (found: one High, four Med, one Low) | NP06 and G valid, the rest valid in part | the form of `step`, form d of `oldest`, the folds, the `if ... else false` idiom and the single `state` each stand as landed or ruled | the comment above `oldest` reworded (n2). The triage calls two small rewrites worth timing, `np03-activeLease` and `np05-isOldestBatch`; no log of either is on file and neither rewrite is in the model |
| R1 to R4, S1 to S5 | not rated | R4, S3 and S4 valid, the rest valid in part | four rewrites and five settings judged | R1 to R3 timed and not adopted (ruling 2); R4 not tried: it changes design point 4's shape; S1's key is `checker.smt-encoding` (ruling 8) |

The controls of g, h and ruling 5's clause, by hand on port 8822, one at a time, each
on a scratch copy that typechecks. Each fault passes on draft e2 and is reported on n1.
The exit status, the seconds and the count of invariants are the lines of
`ai_tmp/qm05/logs/controls-neon.txt`; the cross-mark line and the state are each log's
own:

| Control | On | Named, steps | Result | Log, under `ai_tmp/qm05/logs/` |
| --- | --- | --- | --- | --- |
| D1: `guard_RequeueUnsettledRecord` refuses pocket `a`, and `release` writes that pocket's held records queued at rank + 1 | e2 | all 40, 5 | exit 0, 68 s, `[ok] No violation found`, 40 state invariants | `ctl-n-e2-D1-all40-5.log` |
| D1 | n1 | `effect_ReleaseRequeuesPocket`, 5 | exit 1, `❌ effect_ReleaseRequeuesPocket`, state 5 | `ctl-n-n1-D1-release-5.log` |
| M1: the refusing guard alone | n1 | `effect_ReleaseRequeuesPocket`, 5 | exit 1, `❌ effect_ReleaseRequeuesPocket`, state 5 | `ctl-n-n1-M1-release-5.log` |
| M2: a claim's batch is addressed to `c1` | e2 | `ExclusivePocket`, 4 | exit 0, `[ok] No violation found` | `ctl-n-e2-M2-exclusive-4.log` |
| M2 | n1 | `ExclusivePocket`, 4 | exit 1, `❌ ExclusivePocket`, state 4 | `ctl-n-n1-M2-exclusive-4.log` |
| M4: `limit >= 1` added to `guard_PullWithinLease` | e2 | all 40, 5 | exit 0, 70 s, `[ok] No violation found`, 40 state invariants | `ctl-n-e2-M4-all40-5.log` |
| M4 | n1 | `LeaseHolderPullsWithinLease`, 5 | exit 1, `❌ LeaseHolderPullsWithinLease`, state 5 | `ctl-n-n1-M4-holder-5.log` |
| none | n1 | all 40, 5 | exit 0, 69 s, `[ok] No violation found`, 40 state invariants | `p8822-pass5-n1.log` |

M4's two runs are on two drafts, so no run shows the tightened guard against the landed
form of the other two changed properties (checkpoint 2, C07). On n1 at 6 steps, the
three properties whose text changed hold together (exit 0, 54 s, against 35 s on e2),
and the two mutants whose named property changed are still reported by it:
`❌ LeaseHolderPullsWithinLease` at state 5 and `❌ ExclusivePocket` at state 6
(`ai_tmp/qm05/logs/n1-six-steps.txt`, `mut-n1-lease-holder-6.log`,
`mut-n1-second-consumer-6.log`). The whole recipe was not run on n1.

Before the first dialog the same model was asked for advice on time
(`ai_tmp/review/QM05-advice/brief-neon.md`, `advice-neon.md`). It ranked the levers
and put sharding across parallel CI jobs first. Its estimates are its own and were not
measured.

### Checkpoint 2: the diff

**Harness and model.** As checkpoint 1, with three lenses: conformance, breakage and
design. The same holds of what is on file: the three `findings-<lens>.md` files are
there under `Source: last-message`, each log has the same header and ends with the
reviewer's `REVIEW COMPLETE`, and the only "usage limit" text is in the reviewer's reads
of files that carry the review deltas. Each lens's process id is on file
(`pid-<lens>.txt`); its exit status is not, nor that `codex exec --help` was read on the
day. The `code-review` skill, at medium, ran beside the checkpoint, not in its place.

**What was reviewed.** The uncommitted diff against `base`,
`07749286fd35bff444b59ce988b68d4f7794be75`, new files included
(`ai_tmp/review/QM05-2/change.diff`), with the outputs of steps 2 and 4 to 6, the
rulings and the controls, before the work commit. The briefs told the reviewers to read
files only, because a run by hand was in progress on port 8822. The raw files are under
`ai_tmp/review/QM05-2/`.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 8244 | 8: C01 to C08 |
| `breakage` | 8834 | 4: B01 to B04 |
| `design` | 9176 | 7: D01 to D07 |

**Findings and verdicts.** 19 ids, none high: 16 valid, 2 valid in part and 1 invalid
(`verdicts.md`). One fresh subagent triaged all three lenses; it started no Apalache
and changed no tracked file. Several ids are one finding under two or three lenses, so
14 distinct findings: 11 valid, 2 in part, 1 invalid. The severity is the reviewer's;
where the triage read it lower the cell says so.

| Id | Sev | Verdict | Reason | What was done |
| --- | --- | --- | --- | --- |
| C01, B01, D04 (the roster) | Med | valid | Verification's `ls` and its loop named eight of this ticket's mutants, and the recipe takes the directory as the set, so a missing ninth patch left every check green. Shown on a copy of step 6's log less its line 31 | the ticket's Verification names the ninth, as design point 11 says the ruling does, and one count of eight became nine; the script's other corrections are Departures, 15 |
| B02 | Low (found Med) | valid | the two runs by hand could accept an answer from a server on 8822 they did not start | record only: the script as run asks for the launch lines; Departures, 15 |
| C02, D02 | Low | valid | design points 3 and 8 still said no property requires a pull to be answered, against `LeaseHolderPullsWithinLease` | both qualified with "by a consumer with no lease": a consequence of ruling 5 |
| C03, D04 | Low | valid | "The last cuts in `PullWithinLease`" pointed at the ninth row once it was appended | the sentence names `qm05-empty-batch-not-answered` |
| C04, B03, D07 | Low | valid | decision 0022 stated an estimate of CI as a result, a comparison with noise that was not measured, and a cause that no run isolates | the paragraph on time replaced with what the logs show |
| C05 | Low | valid | "Every property trusts those two ghosts" overstates: some read neither | "Every property that reads one of those two ghosts trusts it" |
| C06 | Low | valid | the lease argument said a batch beside another rule fails "that rule's effect"; beside a chained rule alone it is `FiredMatchesGuards` that fails | decision 0022 names the three cases (C06-1). A second edit the triage offered, C06-2, is not applied |
| C07 | Low | valid | the sentence on the tightened `guard_PullWithinLease` read as one run on one copy; it is two runs on two drafts | decision 0022 names the two runs |
| C08 | Low | valid | the header of `qm05-batch-exceeds-cap` says the mutant hands out `limit` records; it hands out the smaller of `limit` and the count queued | held: the ticket's row says the same and no ruling covers it. Open points |
| B04 | Low | valid in part | `rulings.md` cites logs for figures the logs do not hold; the named red log does hold the exit status | record only: these notes quote what each log holds and name the rest as the executing agent's record |
| D01 | Med | valid | QM07's planned trace for `OldestFirst` ends in a pull at 2 with two records queued, where the landed skip mutant hands out the same batch as the model. Read, not run | outside Files touched. Open points |
| D03 | Low | valid | the Context says T46 changes one definition; T46's own text and the README's row name more | the maintainer's: no ruling changed the sentence. Open points |
| D05 | Low | invalid | the header's line on the order of a lease's held records names QM06 on purpose, settled at checkpoint 1 (its C07): QM06 adds all three things the line names | nothing |
| D06 | Low | valid in part | the header's line on the clock dropped the `Handed` from what a pull within a lease writes | the line reworded, on one physical line |

The `code-review` skill's five findings (`ai_tmp/review/QM05-2/code-review.md`). It
reviewed the uncommitted change, ran `just check-quint` and `git apply --check` on all
19 patches and no `just verify-quint`, and found "no logic defect in the model's
actions, effects or the four guarantees":

| # | Finding | What was done |
| --- | --- | --- |
| 1 | the `quint` job will time out on this change (`.github/workflows/ci.yml`, line 193) | known and ruled (ruling 1); no change here |
| 2 | after T46 the shortest trace of `qm05-second-consumer-handed-leased-pocket` is seven steps | item 18, left to T46. Open points |
| 3 | decision 0022 said "the two pull guards" | "three pull guards" |
| 4 | the header said every rule is an action branch; the two chained rules are not | the header says so, in two added lines |
| 5 | the branch's case, and `status:` still `todo` | Departures, 2; the status is set with these notes |

**Applied.** By a fresh subagent that wrote neither the change, the review nor the
triage, one writer (`ai_tmp/review/QM05-2/applied.md`): 13 fixes, none skipped. Six
edits to this ticket (C01-1 to C01-3, C02-1, C02-2, C03-1), five to decision 0022
(C04-1, C05-1, C06-1, C07-1 and the code review's 3), two to the model's header (D06-1
and the code review's 4). The ticket grew by 3 lines, the decision by 10 and the model
by 2, from 1619 to 1621. Every changed line of the model is a comment. Because two
lines were added above them, the eleven scripted patches were re-cut, hunk headers only
(Patches re-cut). **Not applied:** C06-2; C08-1 and C08-2, held. **Handed on:** D01 and
D03 (Open points). **No second round:** no valid finding was high.

**The design reviewer's answer on T46 and on what no property says**, which the
acceptance criteria ask for. Its lens answer 1, from
`ai_tmp/review/QM05-2/findings-design.md`, its first paragraph word for word, less its
list marker and wrapped here:

> **T46.** No property requires every pull by a consumer without a lease to receive an
> answer, or every leased pocket to hold a record. `FiredMatchesGuards` follows the
> guard, the pull effects require a batch when their rule fires, and `OldestFirst` tests
> a batch when one exists. `OutstandingOnlyWhileLeased` goes from held record to leased
> pocket. `LeaseHolderPullsWithinLease` applies only to an active lease holder. T46
> needs to reword the `OldestFirst` comment and the quotation in `isOldestBatch` at
> lines 1459–1462 and 953–955. The batch predicate can stay. A new answer rule would
> update the three-rule comment at line 522 and the rule machinery. A refusal
> represented by an answer with empty `fired` would need a corresponding change to
> `UnansweredStepChangesNothing` at lines 1274–1276. The T43 ruling determines which
> case applies.

Its line numbers are those of the model before checkpoint 2's fixes; each is two more
now. Its second paragraph, on the patches T46 touches, is under Open points.

The three quotes of the model that follow, and the header's lines, are of the working
tree as these notes were drafted, at `07749286fd35bff444b59ce988b68d4f7794be75` with
uncommitted changes, where `quint/pachinko.qnt` has the SHA-256 `8d89ea86...`.

**That each pull rule's effect asks for a batch**, which the acceptance criteria ask to
be shown by quoting the clause. In `effect_PullWithinLease` and in
`effect_PullClaimsFrontPocket` alike the body is a `match` on `answer` with one arm for
a batch and one for everything else (`quint/pachinko.qnt`, lines 998 to 1001 and 1028,
and 1036 to 1039 and 1070):

```text
          match answer {
            // ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
            // Whatever the batch holds, an empty one included.
            | Batch(batch) => and {
...
            | _ => false
```

The first comment line and the arm's opening are `effect_PullWithinLease`'s. The
claim's comment reads `// ensures: Batch(consumer, lease: Lease{pocket, consumer,
status: active}, pocket, records: batch)` and its arm opens `| Batch(batch) => {`. The breakage reviewer's answer 2 says the same: "Their wildcard branch is
`false` for every other answer, including `NoAnswer` in place of an empty batch."

**The header's "Not yet modelled"**, which the acceptance criteria ask to be quoted.
The base's three lines that named this ticket are gone, the first of them the line for
a pull with a positive limit, and the line for a higher rank onto a held key, now line
33, names QM07 and says the step changes nothing. Every line of the list that the
change removes or adds, whole:

```text
$ git diff 07749286fd35bff444b59ce988b68d4f7794be75 -- quint/pachinko.qnt | grep '^[-+]// - '
-// - A pull with a positive limit, `oldest` and `max_pull_batch`: `pullLimits` holds no positive limit, so every batch is empty (QM05)
-// - PullWithinLease: a pull by a consumer that holds a lease is a step no rule answers (QM05)
-// - HoldRecord, the held set, the `Handed` chain of a pull, and the `Freed` chain of a release with RequeueUnsettledRecord, which answers it for an unsettled record (QM05)
-// - Ack, nack and renew, a record's mark, the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)
+// - Ack, nack and renew, the marks acked and nacked (a held record's mark is only ever unsettled), the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)
-// - DeferBehindHeldVersion, and the held case of Supersede, a held record with a version already deferred: no record is held, so Supersede has its queued case only (QM07)
+// - DeferBehindHeldVersion: a publish above the stored rank onto a held key with nothing deferred is a step no rule answers, so it changes nothing; the model drops that version where the Allium defers it (QM07)
+// - The held case of Supersede, a held record with a version already deferred: nothing is deferred, so Supersede has its queued case only (QM07)
-// - The clock, every timestamp, the TTLs and decay (QM09)
+// - The order of a lease's held records, smallest position first: `held_records` is a set, so nothing lists them in order and a lease end's `Freed` is sent in no stated order; no rule that answers `Freed` creates an entry yet, so the order shows nowhere (QM06)
+// - The clock, every timestamp, the TTLs and decay; beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at`, which the model does not write, so a pull within a lease extends nothing yet and no mutant can catch a broken extension (QM09)
```

The lines for marks (QM06) and the clock (QM09) are there afterwards, as step 2 asks.

**Decision 0022 has this ticket's three lines**
(`docs/decisions/0022-quint-model-of-the-queue.md`, as drafted): the ruling that a
config bound is an invariant over the constants, the bullet that begins "A bound the
Allium puts on the configuration, as a property over the constants under its Allium
name" (line 78); the argument from one step to a lease, the paragraph that begins
"`OneVisitPerKeyPerLease` is a property of one step" (line 238), under "The four
guarantees of a pull"; and the gap of design point 6, in the bullet on
`NeverRefusedForCapacity`, from "It carries one named exception" (line 278). What else
the decision gained is Departures, 13.

**The domains**, which the acceptance criteria ask to be quoted: lines 1610 to 1621 of
`quint/pachinko.qnt`, and the last line of `quint/verify.txt`, which this change does
not touch:

```text
module pachinko_walk {
  import pachinko(
    publisherIds = Set("p0", "p1"),
    consumerIds = Set("c0", "c1", "c2"),
    pocketKeys = Set("a", "b", "c"),
    recordKeys = Set("k0", "k1", "k2"),
    ranks = Set(0, 1, 2, 3),
    pullLimits = Set(-1, 0, 1, 2, 3),
    max_pull_batch = 2,
    firstPosition = 0
  ).*
}
pachinko_walk max-steps=6
```

**Re-run after the fixes**, at `07749286fd35bff444b59ce988b68d4f7794be75` with
uncommitted changes, by the applier, after the patches were copied: `just check-quint`,
exit 0, and `just check-docs`, exit 0; `git status --short` was the same before and
after the two. Their last lines, as `ai_tmp/review/QM05-2/applied.md` quotes them:

```text
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 50 pages and 51 canonical topics.
```

The same file shows all 19 patches applying to the model, each to a copy in a fresh
directory outside any worktree under a neutral Git configuration, and each copy changed
by its patch (Patches re-cut). `ai_tmp/qm05/logs/check-precommit.log` holds a run of
`just check` that ends `All checks passed and the worktree is unchanged.`; the log
prints neither the commit nor the tree's status, and its exit status is not in it.
That run was on the working tree at `base` with the work uncommitted, after checkpoint
2's fixes and before the decision's sentence on the seven-step runs was added; its exit
status, 0, and its 26 s are the executing agent's record. No
`just verify-quint` ran after the fixes and before the work commit: Verification's is
that run.

### Patches re-cut

Ten patches existed at `base`. The two QM03 patches were re-cut, because their context
is the pull. QM04's eight are untouched.

| Patch | When | What changed | Mutation and property kept |
| --- | --- | --- | --- |
| `quint/mutants/qm03-claim-ignores-held-lease.patch` | step 4 | it no longer applied to the red model and was re-cut, by the executing agent's record (`ai_tmp/qm05/rulings.md`); that cut was overwritten at step 5 and its hunk header is not on file | the changed line is the base's: the claim's test written inline without the active-lease conjunct. `OneActiveLeasePerConsumer` |
| the same | step 5 | `@@ -417,7 +417,7 @@` became `@@ -522,7 +522,7 @@`, with the context of the green model: the comment above `pull` before, and `val batch = oldest(...)` and `val claimed = {` after | the same |
| the same | after checkpoint 2 | `@@ -524,7 +524,7 @@`; hunk header only | the same |
| `quint/mutants/qm03-claim-leaves-pocket-queued.patch` | step 5 | `@@ -423,7 +423,6 @@` became `@@ -528,7 +528,6 @@`. The deleted line is the same write, which now sits in `claimed`, two columns to the left, with that definition's lines as context. At step 4 it still applied | the claim leaves the pocket queued. `OneActiveLeasePerPocket` |
| the same | after checkpoint 2 | `@@ -530,7 +530,6 @@`; hunk header only | the same |
| the eight `quint/mutants/qm04-*.patch` | never | byte for byte the base's: `git status --short` does not list them, and their SHA-256 sums in `step5-green.meta`, in `step6-mutants.meta` and now are the same. `git apply` places each at an offset of 29 lines (27 before checkpoint 2's fixes) | each caught by its own property at step 6 |

The nine `qm05-*` patches are new. After checkpoint 2's two added header lines they
were cut again by the script that cut them (`ai_tmp/qm05/mk_mutants.py`), with the two
above: eleven patches, each differing from its copy of step 6 in its `@@` lines alone,
each start two more than before and both lengths the same. From
`ai_tmp/review/QM05-2/applied.md`, the script's output, at
`07749286fd35bff444b59ce988b68d4f7794be75` with uncommitted changes:

```text
qm03-claim-ignores-held-lease.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -522,7 +522,7 @@
    new: @@ -524,7 +524,7 @@
qm03-claim-leaves-pocket-queued.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -528,7 +528,6 @@
    new: @@ -530,7 +530,6 @@
qm05-batch-exceeds-cap.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -524,7 +524,7 @@ @@ -548,7 +548,7 @@
    new: @@ -526,7 +526,7 @@ @@ -550,7 +550,7 @@
qm05-batch-skips-oldest.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -483,8 +483,9 @@
    new: @@ -485,8 +485,9 @@
qm05-empty-batch-not-answered.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -555,7 +555,7 @@
    new: @@ -557,7 +557,7 @@
qm05-held-key-handed-again.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -548,7 +548,7 @@
    new: @@ -550,7 +550,7 @@
qm05-lease-holder-told-no-pocket.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -541,7 +541,7 @@
    new: @@ -543,7 +543,7 @@
qm05-release-leaves-record-held.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -592,7 +592,7 @@
    new: @@ -594,7 +594,7 @@
qm05-second-consumer-handed-leased-pocket.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -193,7 +193,7 @@ @@ -445,7 +445,6 @@
    new: @@ -195,7 +195,7 @@ @@ -447,7 +447,6 @@
qm05-stale-publish-requeues-held-record.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -405,7 +405,11 @@
    new: @@ -407,7 +407,11 @@
qm05-zero-pull-batch.patch: non-@@ lines same; file differs; starts+2,lengths-same
    old: @@ -1613,7 +1613,7 @@
    new: @@ -1615,7 +1615,7 @@
...
qm03-claim-ignores-held-lease: git apply exit 0; copy changed
qm03-claim-leaves-pocket-queued: git apply exit 0; copy changed
...
failures: 0
```

The lines left out are the copy and the comparison of the eight `qm04` files, a line
naming the work directory, and the other seventeen `git apply exit 0; copy changed`
lines, one for each patch. The "old" of each line is the patch as step 6 ran it: all 19
pre-fix patches have the sums `step6-mutants.meta` gives. One of the nine was also
re-cut on scratch before it was ever tracked: `qm05-batch-skips-oldest`, after
checkpoint 1 (departure d). Every one of the 19 was caught by the property it names at
step 6, before the last re-cut; Verification's run is the first with the patches as
committed.

The two QM03 patches, between `base` and the work's commit
(`ai_tmp/qm05/logs/qm03-patch-diff-5aba6f6.txt`):

```text
$ git diff 07749286fd35bff444b59ce988b68d4f7794be75 5aba6f6ba0a21d87052525c2e19a37b759ff1b07 -- quint/mutants/qm03-claim-ignores-held-lease.patch quint/mutants/qm03-claim-leaves-pocket-queued.patch
diff --git a/quint/mutants/qm03-claim-ignores-held-lease.patch b/quint/mutants/qm03-claim-ignores-held-lease.patch
index d2ac485..d5d0fa5 100644
--- a/quint/mutants/qm03-claim-ignores-held-lease.patch
+++ b/quint/mutants/qm03-claim-ignores-held-lease.patch
@@ -3,12 +3,12 @@
 # property: OneActiveLeasePerConsumer
 --- a/quint/pachinko.qnt
 +++ b/quint/pachinko.qnt
-@@ -417,7 +417,7 @@
-     List()
- 
+@@ -524,7 +524,7 @@
+   // The three pull rules have disjoint guards, so the order they are tried in
+   // says nothing.
    action pull(consumer: str, limit: int): bool =
 -    if (guard_PullClaimsFrontPocket(state, consumer, limit)) {
 +    if (and { consumerHasJoined(state, consumer), queued_pockets(state).size() > 0, state.pockets.get(frontPocket(state)).status == PocketQueued }) {
        val pocket = frontPocket(state)
-       all {
-         state' = {
+       val batch = oldest(state, queued_records(state, pocket), min(limit, max_pull_batch))
+       val claimed = {
diff --git a/quint/mutants/qm03-claim-leaves-pocket-queued.patch b/quint/mutants/qm03-claim-leaves-pocket-queued.patch
index 8c33501..9e51b4f 100644
--- a/quint/mutants/qm03-claim-leaves-pocket-queued.patch
+++ b/quint/mutants/qm03-claim-leaves-pocket-queued.patch
@@ -3,11 +3,11 @@
 # property: OneActiveLeasePerPocket
 --- a/quint/pachinko.qnt
 +++ b/quint/pachinko.qnt
-@@ -423,7 +423,6 @@
-         state' = {
-           ...state,
-           leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
--          pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
-         },
-         fired' = Set(PullClaimsFrontPocket),
-         answer' = Batch({
+@@ -530,7 +530,6 @@
+       val claimed = {
+         ...state,
+         leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
+-        pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
+       }
+       val chain = handed(claimed, pocket, batch)
+       all {
```

### Invariants checked and not mutation-tested

`HeldVersionNotNewer` and `HeldCopiesAgree` are checked and not mutation-tested, as the
ticket says they would be. Before deferral `HoldRecord` writes the only held states,
with the held copy equal to the record's, and `effect_HoldRecord` checks that write
(`quint/pachinko.qnt`, lines 684 to 696 and 1075). The README has QM07 add the path
that makes them more than that. By the triage's reading, not a run, `HeldCopiesAgree`
would report a wrong held payload (`ai_tmp/review/QM05-neon/verdicts-fs.md`, NS-04).

The recipe's own line, from Verification's run at
`5aba6f6ba0a21d87052525c2e19a37b759ff1b07` (`ai_tmp/qm05/verify.log`, line 36 of 37; the
run exited 0), whole. It names 23 of the 40 properties, and step 6's run printed the
same line:

```text
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule
```

- Of this ticket's four invariants, two: `HeldVersionNotNewer` and `HeldCopiesAgree`.
- Of the four guarantees, none.
- Four effects this ticket writes or extends, which no mutant names
  (`ai_tmp/review/QM05-neon/verdicts-fs.md`, NS-04): the table below.
- `effect_PullFindsNoPocket`, QM02's, gained one conjunct here (item 6), controlled once
  by hand (Design rulings, "Item 6, the control").
- The other sixteen are QM02's to QM04's, and QM04's hand-back lists each. Fourteen are
  unchanged here: `LeasedHasOneActiveLease`, `UnleasedHasNoActiveLease`,
  `UniquePublisherId`, `UniqueConsumerId`, `OnePocketPerKey`, `OneRecordPerKeyPerPocket`,
  `UniquePocketPosition`, `PocketPositionsBelowNext`, `effect_PublisherJoins`,
  `effect_ConsumerJoins`, `effect_PublishIntoNewPocket`, `effect_PublishNewKey`,
  `effect_Supersede` and `ActionsNameTheirLease_release`. Two this ticket changes:
  `FiredMatchesGuards`, extended with `chained`, and `PublishAnsweredByOneRule`, which
  gains its exception.

The four effects no mutant names:

| Effect | Controlled once by hand | Log, under `ai_tmp/qm05/logs/` |
| --- | --- | --- |
| `effect_PullClaimsFrontPocket`, extended | clause b: a `guard_HoldRecord` that refuses pocket `a`, on draft e2, 6 steps: `❌ effect_PullClaimsFrontPocket`, exit 1, at state 4 | `ctl-hold-r2-claim.log`; `controls-round2.txt` |
| `effect_ReleaseRequeuesPocket`, extended | clause g: a `guard_RequeueUnsettledRecord` that refuses pocket `a`, alone (M1) and with a second fault (D1), on n1, 5 steps: `❌ effect_ReleaseRequeuesPocket`, exit 1, at state 5 | `ctl-n-n1-M1-release-5.log`, `ctl-n-n1-D1-release-5.log`; `controls-neon.txt` |
| `effect_HoldRecord`, new | the triage's control, a `holdRecord` that writes the mark acked, on the committed model, the effect alone, 5 steps, port 8822: `❌ effect_HoldRecord`, exit 1, at state 4 | `ctl-f-hold-mark-effect_HoldRecord-5.log`; `controls-final.txt` |
| `effect_RequeueUnsettledRecord`, new | the triage's control, a requeue that also raises the rank by one, on the committed model, the effect alone, 5 steps, port 8822: `❌ effect_RequeueUnsettledRecord`, exit 1, at state 5 | `ctl-f-requeue-rank-effect_Requeue-5.log`; `controls-final.txt` |

Clauses of properties a mutant does name, controlled once by hand and not by a mutant:
clause b in `effect_PullWithinLease` (`ctl-hold-r2-within.log`, state 5); "in that
order" of `OldestFirst`, by a batch handed out in reverse (`ctl-reverse-OldestFirst.log`,
state 5); h in `ExclusivePocket` (`ctl-n-n1-M2-exclusive-4.log`, state 4); the positive
clause of `LeaseHolderPullsWithinLease` (`ctl-n-n1-M4-holder-5.log`, state 5); and the
cap within a lease, which six steps do not reach (Coverage later tickets add).

Aimed at by a mutant, each caught by the property it names in step 6's run:

| Property | Mutant |
| --- | --- |
| `OutstandingOnlyWhileLeased` | `qm05-release-leaves-record-held` |
| `PullBatchPositive` | `qm05-zero-pull-batch` |
| `ExclusivePocket` | `qm05-second-consumer-handed-leased-pocket` |
| `OldestFirst` | `qm05-batch-exceeds-cap` and `qm05-batch-skips-oldest` |
| `OneVisitPerKeyPerLease` | `qm05-held-key-handed-again` |
| `HeldSetStableUntilLeaseEnds` | `qm05-stale-publish-requeues-held-record` |
| `effect_PullWithinLease` | `qm05-empty-batch-not-answered` |
| `LeaseHolderPullsWithinLease` | `qm05-lease-holder-told-no-pocket` |
| `OneActiveLeasePerConsumer` | `qm03-claim-ignores-held-lease`, re-cut |
| `OneActiveLeasePerPocket` | `qm03-claim-leaves-pocket-queued`, re-cut |
| QM04's seven | QM04's eight, untouched |

As a property of one step `OneVisitPerKeyPerLease` follows from `OldestFirst`, which
already says every record of a batch was queued in `prev`; its mutant is caught because
the run names it alone (the ticket's first open point, which ruling 7 settles with no
fifth ghost).

### Coverage later tickets add

Each of the four guarantees is one property under its Allium name, checked over the
paths the model has: pull, publish and release, with every held record unsettled. The
later paths are the README's ("Coverage a later ticket adds"), and the design
reviewer's answer 2 at checkpoint 2 reads the landed text against them: "The four
property bodies can stay as written for QM06–QM08." Readings, not runs.

| Guarantee | Later ticket, and the path it adds | What grows, and what does not |
| --- | --- | --- |
| `ExclusivePocket` | QM08: a lapse frees the pocket for another consumer | nothing in the property: it reads the lapsed lease as ended in `prev` at the next pull |
| `OldestFirst` | QM07: a version queued at its arrival position is pulled in position order | nothing: `isOldestBatch` reads it like any queued record. QM07's planned control on that path does not make the landed skip mutant differ from the model (checkpoint 2, D01; Open points) |
| `OneVisitPerKeyPerLease` | QM06: an acked or nacked key is not handed out again. QM07: a deferred version is not handed out under the same lease | nothing: both leave the record held, and the property reads that it was held in `prev` |
| `HeldSetStableUntilLeaseEnds` | QM06: only the consumer's own ack or nack sets a mark. QM07: a publish onto a held key leaves the held version alone. QM08: a lapse ends one lease and leaves another lease's held set under the check | two definitions, as the ticket says: QM06 completes `ownMark` and adds the dead-letter queue to `heldVersionShed`. The property's text does not change; what it means does |
| `HeldVersionNotNewer`, `HeldCopiesAgree` | QM07: with deferral, neither is trivially true any more | no mutant here (Invariants checked and not mutation-tested) |

Outside the four guarantees' text, later tickets edit the lease-end checks (checkpoint
1, C02 and B03, item 17; the design reviewer's answer 2). QM06 completes
`ending_records`, extends `freed` and `chained`, and relaxes the frame on the record
keys in `effect_ReleaseRequeuesPocket` for the records a release consumes or dead
letters. QM07 adds the deferred cases of `Freed` and removes
`awaitsDeferBehindHeldVersion` from `PublishAnsweredByOneRule` with the header's line.
QM08 adds a lapse to `chained` and to `effect_RequeueUnsettledRecord`, which match a
release alone today. By the breakage reviewer's answer 6 the clauses this ticket added
beyond its text (b, g, h, the positive clause and item 6's conjunct) stay true through
QM06 to QM08.

**What six steps do not reach**, by counting the guards and not by a run (Neon, NF5 and
NS-01; `ai_tmp/review/QM05-neon/verdicts-fs.md`, which found no shorter trace). From
the empty start two leases are active at once only after seven steps: one publisher's
join, two consumers' joins, two first publishes and two claims. So the unchanged model
has no state with two active leases inside the bound.

| Not reached at 6 | Steps | Why no fewer |
| --- | --- | --- |
| two leases active at once; a claim while another pocket is leased | 7 | two pockets (one publisher's join, two publishes), two consumers' joins, two claims |
| a release while another lease is active, where a release that touched another lease's records would show | 8 | the above, then the release |
| a second consumer claiming a released pocket | 7 | two joins, a publish, a claim, a release, a third join, a claim |
| a pull within a lease with three records queued, the only place the cap of 2 binds there | 7 | two joins, three publishes, a claim at a limit below 1, the pull |
| a pull within a lease ordering two queued records while one is held | 7 | two joins, three publishes, a claim at 1, the pull |
| a release of a held set that grew across two pulls | 7 | two joins, two publishes, a claim at 1, a pull at 1, a release |

The properties state each of these; the bound does not reach them. The three mutants
that reach two active leases at six steps (`qm03-claim-ignores-held-lease`,
`qm03-claim-leaves-pocket-queued`, `qm05-second-consumer-handed-leased-pocket`) do so
because their fault removes a step. The second hunk of `qm05-batch-exceeds-cap`, the cap
within a lease, changes nothing a six-step run can see; the mutant is caught through
its first hunk, the claim's. Decision 0022 has the disclosure.

**Observed once by hand at seven steps** (ruling 6), on port 8822, one run at a time,
at `07749286fd35bff444b59ce988b68d4f7794be75` on scratch copies. No gate runs any of
these, and nothing was run at eight.

| Run | Model | Named, steps | Result | Source, under `ai_tmp/qm05/logs/` |
| --- | --- | --- | --- | --- |
| a pull within a lease that ignores the cap (the second hunk alone) | n1 with that edit | `OldestFirst`, 6 | exit 0, 62 s, `[ok] No violation found` | `n1-six-steps.txt`; `ctl-n-n1-H2-OldestFirst-6.log` |
| the same | the same | `OldestFirst`, 7 | exit 1, 407 s, `❌ OldestFirst` at state 7 | `controls-neon.txt`; `ctl-n-n1-H2-OldestFirst-7.log` |
| unchanged | n1 | `OldestFirst`, 7 | exit 0, 479 s, `[ok] No violation found` | `controls-neon.txt`; `p8822-n1-OldestFirst-7.log` |
| unchanged | the model of step 6's run | `ExclusivePocket`, 7 | exit 0, 159 s, `[ok] No violation found (156474ms).` | `settings-and-seven.txt` |
| unchanged | the same | `OneVisitPerKeyPerLease`, 7 | exit 0, 192 s, `[ok] No violation found (189477ms).` | `settings-and-seven.txt` |
| unchanged | the same | `effect_ReleaseRequeuesPocket`, 7 | exit 0, 393 s, `[ok] No violation found (390527ms).` | `settings-and-seven.txt` |
| unchanged | the same | `HeldSetStableUntilLeaseEnds`, 7 | exit 0, 2126 s, `[ok] No violation found (2123411ms).` | `settings-and-seven.txt` |

The model of step 6's run is `ai_tmp/qm05/draft/final/pachinko.qnt`, the same bytes as
draft n2; the committed model differs from it by comments alone (Claims). Decision 0022
names the first two rows, and, in one sentence added after checkpoint 2's triage noted
its absence (`ai_tmp/review/QM05-2/verdicts.md`, "Seen while checking"), the five
properties run alone at seven steps with the last one's time, as ruling 6 asked.

An inference, not run, for whoever orders the tickets
(`ai_tmp/review/QM05-neon/verdicts-fs.md`): T45 removes the three joins, which would
bring two active leases to 4 steps and a release beside another lease to 5, inside the
bound as it stands.

### Departures

1. The base is QM04's branch tip, `07749286fd35bff444b59ce988b68d4f7794be75`, with pull
   request 61 unmerged, where step 1 says "once QM04 has merged there". Ruled at the
   start (Base and branch). Step 9's fetch found nothing to merge.
2. The branch is `ticket/QM05-pull-and-held-set` locally, where the ticket's `branch:`
   has the lower case. A push goes to the lower-case name. No ruling of this ticket's
   names it (Base and branch).
3. Shared rule 10 was broken at step 2, and step 2's "port 8822 shown free before each
   `verify`" with it. 167 runs by hand, which are every timing, profile, mutant and
   witness run of the plan and the first runs of the three form-d probes, passed
   `--server-endpoint=localhost:<port>` on ports of their own, several side by side,
   through `ai_tmp/qm05/vp.sh`. Each of those logs holds `No running Apalache server
   found, launching...`, by `ai_tmp/qm05/findings.md`'s count, and checkpoint 2's
   breakage reviewer reconciles the count to 166 run logs and the smoke run. The wrapper
   is no longer used, and the probes the plan rests on were made again on 8822. Ruled
   (answer 4): they stand as measurements of time and of which property reports each
   mutant. Nothing these notes quote as a step's evidence rests on one of them alone:
   the timing tables of the plan do, and say so. The other 27 runs of step 2 were on
   8822 through `ai_tmp/qm05/v.sh`, which refuses to run with a listener there, and
   kept no output of that check.
4. `oldest` is written in the ticket's alternative form and not its recommended one,
   which Apalache refuses (Claims, E; departure a, ruled).
5. Both pull effects carry a clause that design points 3 and 7 do not list: a batch
   with a record has `HoldRecord` in `fired` (checkpoint 1, B01; departure b, ruled).
   Its control is not a committed mutant.
6. `effect_ReleaseRequeuesPocket` carries the twin of that clause, and `ExclusivePocket`
   reads who the batch is addressed to, beyond design point 5's table (Neon; departures
   g and h, ruled).
7. `LeaseHolderPullsWithinLease` also says that `PullWithinLease` answers a lease
   holder's pull, against the letter of the Non-goal as the ticket had it. Ruled
   (answer 5), and the Non-goal, an acceptance bullet, design point 11 and decision 0022
   were reworded.
8. `effect_PullFindsNoPocket`, QM02's, gained one conjunct read from `prev` (item 6,
   ruled): QM04 handed it back "for the next ticket that changes the pull". No mutant
   aims at it.
9. The model has 40 properties, twelve of them new, where the ticket names eleven, and
   this ticket has nine mutants where it listed eight: `LeaseHolderPullsWithinLease` and
   `quint/mutants/qm05-lease-holder-told-no-pocket.patch` (design point 11, ruled). The
   ruling added the patch to Files touched and to the mutants table.
10. `qm05-batch-skips-oldest` is not the mutation the ticket's row first described. It
    skips the oldest record only where more are queued than the batch takes, so that the
    batch keeps its length and an ordering clause catches it (checkpoint 1, B02;
    departure d). Its `# mutant:` line and the ticket's row gained "where more are
    queued than the batch takes" (item 16, ruled).
11. This ticket's own lines were edited beyond its `status:` and these notes, which is
    all its row of Files touched allows unless a ruling replaced the config-bound
    control. Each edit rests on a ruling or follows from one (`git diff` of the ticket
    against `base`):
    - by ruling 5: the Non-goal on "a pull is always answered"; the acceptance bullet
      that cites the design reviewer; and design point 11's "and, by the ruling of
      2026-12-03, it holds `PullWithinLease`";
    - as consequences of ruling 5, which does not name them: step 8's question, "by a
      consumer with no lease", by the builder; and, at checkpoint 2 (C02, D02), the
      sentences of design points 3 and 8 that said no property requires a pull to be
      answered;
    - by ruling 7 through design point 11: the paragraph that counts the mutants ("Seven
      of the nine ..."); the ninth row of the mutants table and of Files touched; "eight"
      to "nine" in the paragraph on the ruled control (twice), in claim 12's row, in step
      6 (twice), in the acceptance bullet and in the ticket's row of Files touched; and
      the ninth slug in Verification's `ls` and name loop (checkpoint 2, C01, B01, D04);
    - by ruling 7, item 16: the description in the skip mutant's row;
    - by ruling 7, item 17: design point 5's "asks nothing about the ended lease on that
      step";
    - as a consequence of the ninth row, at checkpoint 2 (C03, D04): "The last cuts in
      `PullWithinLease`" names `qm05-empty-batch-not-answered`.
12. Three things were asked for at the Stop that the ticket did not plan: the Neon
    review (ruling 3; under Checkpoint 1), with a note of advice on time from the same
    model before it; four runs by hand at seven steps (ruling 6); and the timing of two
    Apalache settings (ruling 8). Two tickets were drafted beside this one (rulings 6
    and 8), as scratch files outside Files touched, uncommitted: Open points.
13. Decision 0022 was edited beyond the three lines the ticket's Files touched gives
    this ticket there: the count ("twenty-three of the forty"), the paragraph on time,
    the lines on `ExclusivePocket` and on the three parts that stood "with nothing
    held", the sentences on `last` and `prev`, on the chained rules, on what holds a
    guard to the Allium, and on what six steps do not reach (`git diff` of the decision
    against `base`). The plan carried the count, the lines on `ExclusivePocket` and the
    three parts to the Stop as item 7. Ruling 5 names the sentence on what must be
    answered, and ruling 6 the words on six steps. No ruling's words on the rest are on
    file. The model's header also
    has one line the ticket's step 2 does not list, the order of a lease's held records
    (checkpoint 1, C07).
14. Step 4's red model was cut down from the green draft and not built up from the
    base. It was `ai_tmp/qm05/draft/red/pachinko.qnt`, 1509 lines: the green draft with
    `pull` and `release` as the base has them, and without `min`, `oldest`,
    `holdRecord`, `handed`, `handedOut`, `requeueUnsettledRecord`, `freed` and the
    exception in `PublishAnsweredByOneRule` (`ai_tmp/qm05/rulings.md`). The whole planned
    model had been drafted on scratch at step 2, for the plan and its timings, before
    step 4 changed a tracked file. Step 4's `just check-quint` on the red model passed
    by the executing agent's record; its output was not saved, and the red model is no
    longer in the tree.
15. Verification's script was run corrected, from `ai_tmp/qm05/verification.sh`, which
    is given whole under Verification with each corrected line marked `CORRECTED`. The
    marked lines:
    - the loop over property names also greps the model for
      `LeaseHolderPullsWithinLease`;
    - the `ls` names all nineteen patches, the ten earlier ones included, and a test
      asks that `quint/mutants` holds nineteen entries. The ticket's text now names the
      ninth itself;
    - each of the twelve witnesses, the nine earlier ones included, is asked for by the
      recipe's own `reached` line, where the ticket's loop counted a name anywhere in
      the log;
    - each of the nineteen mutants is asked for by its own `caught by <property>` line,
      and the recipe's closing line by `19 mutants, 33 runs`;
    - the red run by hand passes `--verbosity=4`;
    - the green run by hand passes `FORCE_COLOR=0` and `--verbosity=4`;
    - added: each of the four by-hand logs must hold the four launch lines for
      `localhost:8822` once each and no `Connecting with existing Apalache server`.

    Not marked in the file: the six-line comment at its head; the two `grep -E` lines
    for `Canary violated` and `40 properties hold for 6 steps`;
    `LeaseHolderPullsWithinLease` in the loop over the log; the function `once`; `mark=`
    moved above the loop; one more `lsof` probe after each green run; and the last line,
    `echo "verification: every line passed"`. The script ran with
    `.pixi/envs/default/bin` first on `PATH` and `steps=6`. The two sentences the triage
    wrote for this entry follow the list.
16. Every run by hand after checkpoint 1, the controls, the timings of the rewrites and
    of the two settings and the runs at seven steps, was made on port 8822, one at a
    time (`ai_tmp/qm05/findings.md`, lines 47 and 48; `ai_tmp/review/QM05-neon/applied.md`;
    `ai_tmp/qm05/logs/settings-and-seven.txt`). The files record an `lsof` check before
    each group of runs or a count of listeners at the end of a chain, not a check
    before each run (checkpoint 1, R2-3). A chain of them was stopped by the lead to
    free the port for step 4's red run and started again after step 6.
17. In an early run of the recipe on the scratch directory, Apalache could not bind the
    port the recipe had picked for its sixteenth run, and the recipe reported the mutant
    as "not a counterexample" (`ai_tmp/qm05/logs/recipe-scratch-e2.log`: `Failed to bind
    to address 0.0.0.0/0.0.0.0:65357: Address already in use`). Nothing else ran beside
    it. The next two runs on that directory and the two on the tracked model ran to
    their end. It happened once more, in the first attempt at Verification at the work's
    commit: the pass's server could not bind port 51695, the recipe reported "the pass is
    not '[ok] No violation found'" and exited 1 after 63 s
    (`ai_tmp/qm05/logs/verify-5aba6f6-attempt1-bind-failure.log`). The script was run
    again whole, and that run is the one quoted. The recipe is QM03's and outside this ticket's files; the sharding
    ticket's draft takes it up (its design point 9).
18. Evidence the ticket asks for that is not on file: the baseline launcher's output,
    with its port control, exit status and wall time (Baseline); the exit status of the
    baseline's `just check` and of `just initialize`; the `typecheck` of four of the six
    probe modules (Claims, E); and for step 4 the seconds, the port check and the
    `just check-quint` line (Claims). Each is the executing agent's record.
19. Checkpoint 1's second round: the first attempt stalled and was run again on a
    narrower brief, and its seven findings were not triaged by a separate subagent, as
    the review deltas ask. The machine slept through most of the hour that followed and
    the triage subagent was stopped before it wrote anything
    (`ai_tmp/qm05/plan.md`, 11.6). The lead recorded their state.
20. Step 6's time does not leave the head-room: the recipe alone is 1180 s here. Step 6
    says to stop and ask. The maintainer had ruled the lever at the Stop before step 4
    (answer 1), so the work went on and the ticket is handed back with the `quint` job
    expected to overrun its timeout in CI until the sharding ticket lands. That is an
    estimate (Claims, 12). QM05 does not merge before it.
21. Checkpoint 1's fixes to the scratch draft and patches were applied by the lead and
    not by the triage subagents. Checkpoint 2's were applied by a fresh subagent, one
    writer, and its three lenses were triaged by one subagent.
22. `quint/traces/` does not exist (`test -e`, exit 1, under Base and branch), so that
    row of Files touched did not apply. `quint/verify.txt` is unchanged: design point 10
    raises nothing. The ruling on design point 1 is the recommended answer, so the
    README's sentences and the later tickets' are not edited for it.
23. The ticket's sentences on the bound are stale and were not edited: design point 10's
    "the deepest witness's depth plus two" and "QM03's ticket proposes a bound of 10".
    QM04's ruling T set 6 as the deepest trace with no margin, and the deepest trace
    here is still 6 (departure f, ruled).

The two sentences for item 15, from `ai_tmp/review/QM05-2/verdicts.md`:

> Verification's `ls` and its loop over the log named eight of this ticket's mutants.
> The ticket's text now names the ninth in both, as design point 11 says the ruling
> does. The script as run names all nineteen, the two QM03 re-cuts and QM04's eight
> included, each with the property that catches it, tests that `quint/mutants` holds
> nineteen entries, and reads the recipe's closing line for `19 mutants, 33 runs`: the
> recipe takes the directory as the set, so a missing patch would otherwise leave a
> green run (checkpoint 2, conformance C01, breakage B01 and design D04).

And the second, which is QM04's sentence for the same gap:

> Verification's two by-hand runs now pass `--verbosity=4`, and the script requires each
> of the four logs to hold Quint's and Apalache's four launch lines for `localhost:8822`
> once each and no `Connecting with existing Apalache server`, as the recipe requires of
> its own runs (checkpoint 2, breakage B02). This narrows the gap and does not close it:
> a listener that takes the port between Quint's check and the spawned server's bind can
> still answer, which decision 0021 leaves open.

### Verification

The script is the ticket's, with the corrections listed under Departures, 15, run from
`ai_tmp/qm05/verification.sh` at the work's commit on a clean tree, with
`.pixi/envs/default/bin` first on `PATH` and `steps=6`. Its first attempt stopped after
63 s on the recipe's failure to bind a port (Departures, 17); it was run again whole,
and this is that run: exit 0 after 1293 s, by the launcher's line at the end of
`ai_tmp/qm05/verification-5aba6f6.out`. The script, whole, since `ai_tmp/` is not
committed:

```sh
# The ticket's Verification, run from this file as one sh script from the
# repository's root, with .pixi/envs/default/bin first on PATH (so that `python`
# is pixi's, as QM03's and QM04's Verification were run) and steps=6, the bound
# quint/verify.txt gives pachinko_walk. Lines corrected from the ticket's text
# are marked CORRECTED; the hand-back lists each under Departures. No other
# worktree may verify while it runs.
set -eu
git rev-parse HEAD
: "${steps:?set steps to the --max-steps quint/verify.txt gives pachinko_walk}"
mkdir -p ai_tmp/qm05

# Every owned rule and property is in the model. grep -c exits 1 on a count of 0.
for rule in PullWithinLease HoldRecord RequeueUnsettledRecord; do
  for prefix in guard_ effect_ witness_; do
    grep -c "${prefix}${rule}" quint/pachinko.qnt
  done
done
# CORRECTED: LeaseHolderPullsWithinLease, the property the ruling on design point 11 added.
for name in OutstandingOnlyWhileLeased HeldVersionNotNewer HeldCopiesAgree PullBatchPositive \
  ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds \
  LeaseHolderPullsWithinLease; do
  grep -c "$name" quint/pachinko.qnt
done
# CORRECTED: all nineteen patches, the ten earlier ones included, and their count.
ls quint/mutants/qm03-claim-ignores-held-lease.patch \
  quint/mutants/qm03-claim-leaves-pocket-queued.patch \
  quint/mutants/qm04-supersede-moves-position.patch \
  quint/mutants/qm04-stale-publish-dropped-silently.patch \
  quint/mutants/qm04-identical-stale-publish-lost.patch \
  quint/mutants/qm04-new-pocket-counter-short.patch \
  quint/mutants/qm04-new-key-reuses-position.patch \
  quint/mutants/qm04-equal-rank-publish-replaces-payload.patch \
  quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch \
  quint/mutants/qm04-unjoined-publisher-opens-pocket.patch \
  quint/mutants/qm05-batch-exceeds-cap.patch \
  quint/mutants/qm05-held-key-handed-again.patch \
  quint/mutants/qm05-batch-skips-oldest.patch \
  quint/mutants/qm05-second-consumer-handed-leased-pocket.patch \
  quint/mutants/qm05-release-leaves-record-held.patch \
  quint/mutants/qm05-stale-publish-requeues-held-record.patch \
  quint/mutants/qm05-zero-pull-batch.patch \
  quint/mutants/qm05-empty-batch-not-answered.patch \
  quint/mutants/qm05-lease-holder-told-no-pocket.patch
test "$(ls quint/mutants | wc -l | tr -d ' ')" -eq 19

just check-quint

# The port probe, as AP01 wrote it. lsof exits 1 when nothing matches.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

# The whole recipe, timed, and what it named.
start=$(date +%s)
just verify-quint >| ai_tmp/qm05/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -n 'timeout-minutes' .github/workflows/ci.yml
# CORRECTED: every witness, the nine earlier ones included, each by the recipe's own line.
for name in witness_PublisherJoins witness_ConsumerJoins witness_PublishIntoNewPocket \
  witness_PublishNewKey witness_Supersede witness_DropStalePublish witness_PullWithinLease \
  witness_PullClaimsFrontPocket witness_HoldRecord witness_PullFindsNoPocket \
  witness_ReleaseRequeuesPocket witness_RequeueUnsettledRecord; do
  grep -E "^verify-quint: pachinko_walk: ${name} reached \([0-9]+ s, port [0-9]+\)\$" ai_tmp/qm05/verify.log
done
for name in Canary ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds \
  LeaseHolderPullsWithinLease; do
  grep -c -F "$name" ai_tmp/qm05/verify.log
done
grep -E '^verify-quint: pachinko_walk: Canary violated \([0-9]+ s, port [0-9]+\)$' ai_tmp/qm05/verify.log
grep -E '^verify-quint: pachinko_walk: 40 properties hold for 6 steps \([0-9]+ s, port [0-9]+\)$' ai_tmp/qm05/verify.log
# CORRECTED: each of the nineteen mutants, caught by the property its header names,
# and the recipe's own count of them.
for pair in qm03-claim-ignores-held-lease=OneActiveLeasePerConsumer \
  qm03-claim-leaves-pocket-queued=OneActiveLeasePerPocket \
  qm04-supersede-moves-position=QueuedRecordKeepsPosition \
  qm04-stale-publish-dropped-silently=ShedVersionIsQueued \
  qm04-identical-stale-publish-lost=effect_DropStalePublish \
  qm04-new-pocket-counter-short=RecordPositionsBelowNext \
  qm04-new-key-reuses-position=UniqueRecordPosition \
  qm04-equal-rank-publish-replaces-payload=UnansweredStepChangesNothing \
  qm04-higher-rank-on-leased-pocket-shed-as-stale=ShedVersionIsQueued \
  qm04-unjoined-publisher-opens-pocket=AnsweredStepIsByJoinedParty \
  qm05-batch-exceeds-cap=OldestFirst \
  qm05-held-key-handed-again=OneVisitPerKeyPerLease \
  qm05-batch-skips-oldest=OldestFirst \
  qm05-second-consumer-handed-leased-pocket=ExclusivePocket \
  qm05-release-leaves-record-held=OutstandingOnlyWhileLeased \
  qm05-stale-publish-requeues-held-record=HeldSetStableUntilLeaseEnds \
  qm05-zero-pull-batch=PullBatchPositive \
  qm05-empty-batch-not-answered=effect_PullWithinLease \
  qm05-lease-holder-told-no-pocket=LeaseHolderPullsWithinLease; do
  grep -E "^verify-quint: ${pair%%=*}: caught by ${pair#*=} \([0-9]+ s, port [0-9]+\)\$" ai_tmp/qm05/verify.log
done
grep -E '^verify-quint: quint: verified in [0-9]+ s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs$' ai_tmp/qm05/verify.log

# Two mutants by hand: red on the patched copy, green on the model, same command.
# once <grep option> <pattern> <log>: prints the matching line; fails unless
# there is exactly one.
once() { grep "$1" -- "$2" "$3"; test "$(grep -c "$1" -- "$2" "$3")" -eq 1; }
mark=$(printf '\342\235\214')
for pair in "qm05-zero-pull-batch PullBatchPositive" "qm05-batch-skips-oldest OldestFirst"; do
  slug=${pair% *}
  property=${pair#* }
  copy="ai_tmp/qm05/$slug.qnt"
  patch -o "$copy" -i "quint/mutants/$slug.patch" quint/pachinko.qnt
  just quint typecheck "$copy"
  if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
  # CORRECTED: --verbosity=4, so that the log holds the CLI's launch lines.
  if FORCE_COLOR=0 just quint verify --main=pachinko_walk --invariant="$property" --max-steps="$steps" --verbosity=4 "$copy" >| "ai_tmp/qm05/$slug.red.log" 2>&1; then exit 1; else test "$?" -eq 1; fi
  grep -F '[violation] Found an issue' "ai_tmp/qm05/$slug.red.log"
  grep -F 'found a counterexample' "ai_tmp/qm05/$slug.red.log"
  if grep -F 'reached a deadlock' "ai_tmp/qm05/$slug.red.log"; then exit 1; else test "$?" -eq 1; fi
  grep -Fx "  ${mark} ${property}" "ai_tmp/qm05/$slug.red.log"
  test "$(grep -c -F "$mark" "ai_tmp/qm05/$slug.red.log")" -eq 1
  if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
  # CORRECTED: FORCE_COLOR=0 and --verbosity=4.
  FORCE_COLOR=0 just quint verify --main=pachinko_walk --invariant="$property" --max-steps="$steps" --verbosity=4 quint/pachinko.qnt >| "ai_tmp/qm05/$slug.green.log" 2>&1
  grep -F '[ok] No violation found' "ai_tmp/qm05/$slug.green.log"
  if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
  # CORRECTED (added): each by-hand run started its own server on 8822 and joined
  # none, as the recipe asks of its own runs.
  for log in "ai_tmp/qm05/$slug.red.log" "ai_tmp/qm05/$slug.green.log"; do
    once -Fx 'No running Apalache server found, launching...' "$log"
    once -Fx 'Launching Apalache server on localhost:8822' "$log"
    once -E '^Started Apalache server on pid=[0-9][0-9]*$' "$log"
    once -Fx 'The Apalache server is running on port 8822. Press Ctrl-C to stop.' "$log"
    if grep -F 'Connecting with existing Apalache server' "$log"; then exit 1; else test "$?" -eq 1; fi
  done
done
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

just check
status=$(git status --short)
test -z "$status"
echo "verification: every line passed"
```

The output at `5aba6f6ba0a21d87052525c2e19a37b759ff1b07`, from its first line up to the
output of `just check`: lines 1 to 128 of the file, less the 10 lines `just` echoes of
its recipes. In order: the commit; nine counts, one for each of `guard_`, `effect_` and
`witness_` of the three rules; nine counts for the owned properties and
`LeaseHolderPullsWithinLease`; the nineteen patches; `just check-quint`'s line; the
probe's positive control, a listener on 8822, and the shell's line for killing it; the
recipe's wall time; the `timeout-minutes` lines, of which line 193 is the `quint`
job's; the twelve witnesses, each by the recipe's own line; six counts over the
recipe's log; the canary's line and the pass's; each of the nineteen mutants with the
property that caught it; the recipe's closing line; and for each of the two mutants run
by hand, the red run on the patched copy, the green run on the model, and the four
launch lines of each of the two logs. A probe that finds nothing on 8822 prints
nothing, and so do the search for a deadlock and the search for a joined server; each
follows its positive control, and `set -eu` would have stopped the script at any that
failed:

```text
5aba6f6ba0a21d87052525c2e19a37b759ff1b07
3
1
1
3
1
1
3
1
1
1
1
1
2
2
3
2
3
1
quint/mutants/qm03-claim-ignores-held-lease.patch
quint/mutants/qm03-claim-leaves-pocket-queued.patch
quint/mutants/qm04-equal-rank-publish-replaces-payload.patch
quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch
quint/mutants/qm04-identical-stale-publish-lost.patch
quint/mutants/qm04-new-key-reuses-position.patch
quint/mutants/qm04-new-pocket-counter-short.patch
quint/mutants/qm04-stale-publish-dropped-silently.patch
quint/mutants/qm04-supersede-moves-position.patch
quint/mutants/qm04-unjoined-publisher-opens-pocket.patch
quint/mutants/qm05-batch-exceeds-cap.patch
quint/mutants/qm05-batch-skips-oldest.patch
quint/mutants/qm05-empty-batch-not-answered.patch
quint/mutants/qm05-held-key-handed-again.patch
quint/mutants/qm05-lease-holder-told-no-pocket.patch
quint/mutants/qm05-release-leaves-record-held.patch
quint/mutants/qm05-second-consumer-handed-leased-pocket.patch
quint/mutants/qm05-stale-publish-requeues-held-record.patch
quint/mutants/qm05-zero-pull-batch.patch
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 60753 <user>    3u  IPv4 0x34ad0c249b89a86f      0t0  TCP 127.0.0.1:8822 (LISTEN)
ai_tmp/qm05/verification.sh: line 54: 60753 Terminated: 15          python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)'
verify-quint: 1172 seconds
36:    timeout-minutes: 20
68:    timeout-minutes: 20
92:    timeout-minutes: 10
109:    timeout-minutes: 15
147:    timeout-minutes: 20
172:    timeout-minutes: 15
193:    timeout-minutes: 20
212:    timeout-minutes: 15
235:    timeout-minutes: 5
verify-quint: pachinko_walk: witness_PublisherJoins reached (10 s, port 52412)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (10 s, port 52429)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (10 s, port 52445)
verify-quint: pachinko_walk: witness_PublishNewKey reached (11 s, port 52457)
verify-quint: pachinko_walk: witness_Supersede reached (10 s, port 52484)
verify-quint: pachinko_walk: witness_DropStalePublish reached (11 s, port 52522)
verify-quint: pachinko_walk: witness_PullWithinLease reached (12 s, port 52535)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (10 s, port 52553)
verify-quint: pachinko_walk: witness_HoldRecord reached (11 s, port 52566)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (10 s, port 52581)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (13 s, port 52625)
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (13 s, port 52641)
1
2
3
2
2
2
verify-quint: pachinko_walk: Canary violated (16 s, port 51783)
verify-quint: pachinko_walk: 40 properties hold for 6 steps (696 s, port 51799)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (18 s, port 52659)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (18 s, port 52673)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (11 s, port 52851)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (11 s, port 52834)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (11 s, port 52755)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (10 s, port 52799)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (11 s, port 52772)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (12 s, port 52724)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (13 s, port 52739)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (9 s, port 52867)
verify-quint: qm05-batch-exceeds-cap: caught by OldestFirst (29 s, port 52881)
verify-quint: qm05-held-key-handed-again: caught by OneVisitPerKeyPerLease (13 s, port 52967)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (15 s, port 52932)
verify-quint: qm05-second-consumer-handed-leased-pocket: caught by ExclusivePocket (16 s, port 53055)
verify-quint: qm05-release-leaves-record-held: caught by OutstandingOnlyWhileLeased (13 s, port 53034)
verify-quint: qm05-stale-publish-requeues-held-record: caught by HeldSetStableUntilLeaseEnds (15 s, port 53069)
verify-quint: qm05-zero-pull-batch: caught by PullBatchPositive (10 s, port 53092)
verify-quint: qm05-empty-batch-not-answered: caught by effect_PullWithinLease (15 s, port 52953)
verify-quint: qm05-lease-holder-told-no-pocket: caught by LeaseHolderPullsWithinLease (13 s, port 52996)
verify-quint: quint: verified in 1172 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs
patching file 'quint/pachinko.qnt'
[violation] Found an issue (7868ms).
error: found a counterexample
  ❌ PullBatchPositive
[ok] No violation found (19711ms).
No running Apalache server found, launching...
Launching Apalache server on localhost:8822
Started Apalache server on pid=81888
The Apalache server is running on port 8822. Press Ctrl-C to stop.
No running Apalache server found, launching...
Launching Apalache server on localhost:8822
Started Apalache server on pid=82099
The Apalache server is running on port 8822. Press Ctrl-C to stop.
patching file 'quint/pachinko.qnt'
[violation] Found an issue (12295ms).
error: found a counterexample
  ❌ OldestFirst
[ok] No violation found (42748ms).
No running Apalache server found, launching...
Launching Apalache server on localhost:8822
Started Apalache server on pid=82299
The Apalache server is running on port 8822. Press Ctrl-C to stop.
No running Apalache server found, launching...
Launching Apalache server on localhost:8822
Started Apalache server on pid=82926
The Apalache server is running on port 8822. Press Ctrl-C to stop.
```

Then `just check`'s own output, which ends, with the script's last line after it:

```text
All checks passed and the worktree is unchanged.
verification: every line passed
```

`git status --short` printed nothing before the script's last line, or `test -z` would
have stopped it.

## Open points

The ticket's four, with what became of each:

- **`OneVisitPerKeyPerLease` over a lease.** Ruled with design point 5: no fifth ghost.
  The model checks one step, and decision 0022 carries the argument for the lease, with
  the premises it rests on named (Neon, NF4; checkpoint 2, C06). One sentence of it,
  "every effect says what the step did to the list of leases", is true of the ten
  effects of rules that answer a step and not of the two chained ones; the triage wrote
  an edit for it, C06-2, which was not applied and can be applied as written
  (`ai_tmp/review/QM05-2/applied.md`).
- **Two definitions grow.** As the ticket has it: QM06 completes `ownMark` and
  `heldVersionShed`. Later tickets also edit the lease-end checks outside the four
  guarantees' text (Coverage later tickets add).
- **T46 before this ticket.** It had not landed: the Allium at `base` has no `limit >=
  1` on `PullClaimsFrontPocket`, and `PullBatchPositive` is an invariant, so T47 had not
  landed either (`ai_tmp/qm05/plan.md`, lines 24 to 27).
- **How deep a pass reaches.** The bound stays 6, the deepest trace, with no step to
  spare. What six steps do not reach is under Coverage later tickets add and in
  decision 0022. Whether to spend more on depth is still the maintainer's: the pass at
  7 was not run, one property alone at 7 took 159 s to 479 s here, and a seeded start is
  drafted (below).

New here:

- **CI time is open until the sharding ticket lands.** The `quint` job is expected to
  overrun its twenty minutes on this change (Claims, 12; an estimate). By ruling 1 QM05
  does not merge before the ticket that splits the recipe across CI jobs. Its draft is
  `ai_tmp/tickets/QM-shard-verify-recipe.md`, a scratch file, uncommitted until the
  maintainer says. It carries the four requirements the Neon triage wrote for it
  (NS-06): the shards are cut from the list the helper writes, never by hand; the
  recipe fails unless they are pairwise disjoint and their union is that list; each
  shard's run is counted; and the canary keeps every property.
- **A seeded start, and "Should seeded start be the only start?"** The draft is
  `ai_tmp/tickets/QM-seeded-start.md`, scratch and uncommitted, for the maintainer's
  review (ruling 6). Its design point 1 answers the question: no, while the Allium has
  joining. A deployment starts with nobody joined, a pass from a seed shows something
  only if the three joins reach exactly the seed, which no run could show with the seed
  as the only start, and the states with fewer parties joined, the empty one among them,
  would never be checked. It recommends a second instance beside `pachinko_walk`, and it
  is the maintainer's to rule.
- **The two Apalache settings.** `checker.smt-encoding: arrays` fails on this model
  with `error: assertion failed` after 12 s. `rewriter.shortCircuit: true` took 327 s
  against 349 s on the slowest quarter, one run each, and by ruling 8 the figure does
  not count until the canary is violated and the mutants are still reported under the
  same file, which was not run (Design rulings). Neither is in the recipe. A config
  file is also a way to make a pass check less than it names, so the recipe would have
  to check its keys (`ai_tmp/review/QM05-neon/verdicts-practice.md`, S1).
- **The description of `qm05-batch-exceeds-cap`** (checkpoint 2, C08; held). The patch's
  line 1 and the ticket's row say the mutant hands out `limit` records; it hands out the
  smaller of `limit` and the count queued. The two must say the same, and no ruling
  covers the ticket's row. The texts as they are, then as proposed:

  ```text
  # mutant: a pull hands out `limit` records, ignoring max_pull_batch
  | A pull hands out `limit` records, ignoring `max_pull_batch` |
  # mutant: a pull hands out up to `limit` records, ignoring max_pull_batch
  | A pull hands out up to `limit` records, ignoring `max_pull_batch` |
  ```

- **QM07's trace for `OldestFirst`** (checkpoint 2, design D01; outside Files touched).
  The triage's words:

  > `.scratch/quint-model/QM07-deferral.md`, lines 262 to 264: the trace for `OldestFirst`
  > ends in `pull(c0, 2)` with two records queued. `qm05-batch-skips-oldest` as landed
  > skips the oldest only where more are queued than the batch takes, so on that trace
  > the patched `oldest` hands out the same batch as the model, `k1` then `k0`, and the
  > path has no control. Proposed: "`release(c0, L1)` and `pull(c0, 1)`, whose batch is
  > `k1`", still nine steps; the patch then hands out `k0` and `OldestFirst` fails
  > (checkpoint 2, design D01; read from the patch and the model, not run).

- **The Context's sentence on T46** (checkpoint 2, design D03; the maintainer's). The
  ticket says it "is written so that T46 changes one definition,
  `guard_PullClaimsFrontPocket`". T46's own text and the README's row name the claim's
  guard, the answer T43 decided for the gap, and the wording of `OldestFirst`. Proposed
  for lines 39 to 41: "This ticket is written so that T46 changes one guard,
  `guard_PullClaimsFrontPocket`, beside the answer for the gap and the wording of
  `OldestFirst` that the README's row for T46 names; design point 8 says how." What T46
  touches in the landed model, by the design reviewer's reading and not by a run: the
  comment above `OldestFirst` and the quotation in `isOldestBatch`; the comment above
  `pull` on three rules with disjoint guards, if T43's answer is a rule;
  `UnansweredStepChangesNothing`, if it is a refusal with an empty `fired`;
  `qm03-claim-ignores-held-lease`, which writes the claim's guard inline; the in-lease
  hunk of `qm05-batch-exceeds-cap`, which loses its path in `pachinko_walk`; and the two
  traces of the next point.
- **T46 and the bound** (the plan's item 18, left to T46 by ruling 7; the code review's
  finding 2). Two traces rest on a claim at a limit that is not positive:
  `qm05-second-consumer-handed-leased-pocket` and
  `qm04-higher-rank-on-leased-pocket-shed-as-stale`. Once T46 requires `limit >= 1` of a
  claim, the first reads as needing seven steps, one over the bound, and the second as
  needing six. Inferred from the guards, not run. T46 re-cuts what it breaks (design
  point 8); whoever rules on the bound then has this.
- **The README's sentence on an `assume`** (claim 13). Row 13 of the README's claims
  still says a false `assume` "can leave no start state, which passes vacuously". The
  pinned CLI ignores a false `assume` (Claims, 13). The README is outside this ticket's
  own lines there, so the sentence is handed back.
- **Checkpoint 1's second round**, what is still open of its seven points: R2-3, the
  port check is on file once for each group of runs by hand, not once for each run, and
  `ai_tmp/qm05/findings.md` still says "made by the ticket's procedure"; R2-5, the
  plan's item 15 says "wrongly lacks records" where "returns a `Batch` with too few
  records" is exact; R2-7, the baseline launcher's port control and the typechecks of
  four probe modules were never recorded (Departures, 18).
- **The recipe's report of a server that could not bind** (Departures, 17): a failure
  to start is reported as "not a counterexample". For the ticket that next changes
  `scripts/verify-quint.sh`.
- **Four effects with no mutant.** `effect_HoldRecord`, `effect_RequeueUnsettledRecord`,
  `effect_PullClaimsFrontPocket` and `effect_ReleaseRequeuesPocket` are named by no
  mutant. Each was controlled once by hand (Invariants checked and not
  mutation-tested), the first two at the work's commit after Verification. By ruling 7
  no mutant is added beyond the ninth while CI time is open; whether any control becomes
  a committed mutant once the recipe is sharded is the maintainer's.
