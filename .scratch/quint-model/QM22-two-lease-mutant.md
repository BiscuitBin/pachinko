---
id: QM22
title: "A mutant only two leases catch: a release that frees another lease's records"
status: closed
depends_on: [QM21]
parallel_with: []
branch: ticket/qm22-two-lease-mutant
estimated_size: M
---

# QM22: A mutant only two leases catch: a release that frees another lease's records

## Context

**Closed (2026-12-09), not built.** T45 removed joining (decision 0027) and landed
first, as its answer X1 ruled, so there is no `pachinko_joined` for the mutant to name.
On 2026-12-09 the maintainer ruled that what is still of value here moves to a new
ticket: QM23 carries the mutant and the cap within a lease against `pachinko_walk`, from
the empty start, with the runs that this ticket counted measured. "The fault, and why a
narrower one changes nothing" below is the reading QM23 rests on.

After QM21 the Quint model, `quint/pachinko.qnt`, has two instances. `pachinko_walk`
starts from the empty deployment and is checked for 6 steps. `pachinko_joined` starts
where the proptest walk starts, after `p0`, `c0` and `c1` have joined, and differs in
nothing else. Its bound is the one QM21's stop ruled; QM21 proposed 5. Every one of the
nineteen mutants names `pachinko_walk`.

From the empty start no state within six steps has two active leases, so the pass on
`pachinko_walk` reaches no legal interleaving of two leases (QM05's hand-back, "Coverage
later tickets add"; QM21, Context, "What six steps do not reach"). Three of that table's
rows matter here. All are counted, not run:

| Reached state or step | Steps from the empty start | Steps from the joined start |
| --- | --- | --- |
| A release while another lease is active | 8 | 5 |
| `PullWithinLease` with three records queued, the only place `max_pull_batch` binds there | 7: two joins, three publishes, a claim at a limit below 1, the pull | 5 |
| A second consumer claiming a released pocket | 7: two joins, a publish, a claim, a release, a third join, a claim | 4 |

At a bound of 5, which QM21 proposed, the pass on `pachinko_joined` reaches these
states. At 3, QM21's alternative, it reaches none of them until this ticket raises the
bound (design point 2). Either way, when QM21 lands no fault shows that it does: the
three mutants that reach two active leases at six steps "do so because their fault
removes a step" (QM05's hand-back, the same section), and the pass on `pachinko_joined`
is green with no fault shown only there. This ticket adds the fault:
one mutant that a legal trace reaches only with two leases active, caught from the
joined start and not from the empty one.

### The fault, and why a narrower one changes nothing

A release ends one lease and sends `Freed` for each record that lease's pocket held. In
the model at `8ce53e2`, `release` calls `freed(state, atBack(ended, pocket), lease)`.
`freed` folds over `held_records(s, s.leases[lease].pocket)`, and for each record asks
`guard_RequeueUnsettledRecord(chain.reached, lease, r._2)` and writes
`requeueUnsettledRecord(chain.reached, lease, r._2)`. Both take the pocket from the
lease and only the key from the record.

So a patch that only widens the fold to every pocket's held records changes nothing at
any bound: the guard and the write still look for the key in the lease's own pocket, and
only a key is carried over from another pocket's record. QM05's review triage found this
of the mutation as a reviewer first wrote it, and concluded: "A real cross-lease fault
also has to write by the record's own pocket." The guard has to be asked of the
record's own pocket as well: asked of the releasing lease's pocket, it lets another
lease's record through only when that pocket holds the same key, still held when the
fold reaches the record. The triage is in no tracked file, so its finding is restated
here and step 2 reads it again in the model. The patch here widens the fold, and asks
the guard and writes by the record's own pocket, as one fault (design point 1).

The model's properties state the case. A release that requeued another lease's held
record fails `HeldSetStableUntilLeaseEnds` for that lease, through `heldSetKept`, and
also the frame of `effect_ReleaseRequeuesPocket`. That is the same triage's reading, not
a run. `FiredMatchesGuards` may report it too, where the releasing lease holds nothing
and the chain still answers for another lease's record; whether it does depends on how
the patch sets `answered`. That is by reading as well.

### The cap within a lease

`qm05-batch-exceeds-cap` cuts `min(limit, max_pull_batch)` to `limit` in the claim and
in the pull within a lease, and is caught through the claim. Its second hunk, the cap
within a lease, changes nothing a six-step run from the empty start can see (QM05's
hand-back, "Coverage later tickets add"). Observed once by hand on a draft of QM05's
model, with that hunk alone: `OldestFirst` held at 6 steps in 62 s and was reported at
state 7 at 7 steps in 407 s. From the joined start the same fault is 5 steps away.

### The tickets around this one

Landed before this one, and built on here:

- QM20 made the start two constants, and QM21 added `pachinko_joined`, its bound in
  `quint/verify.txt`, its pass and witnesses parts in CI's matrix list, and decision
  0022's paragraph "Two starts". In the paragraph "It is bounds, not proof" QM21 left
  which start the pass it speaks of has, and the seven cases with their counted depths
  from the joined start and which of them the ruled bound reaches, each as counted and
  shown by no fault (QM21, "Design proposed", point 9).
- QM14 to QM19 split the recipe. As their tickets propose it, and step 2 reads what
  landed: the mutants of one instance are cut into shards from the sorted slugs of that
  instance's patches, the patch at position `j` going to shard `((j - 1) mod M) + 1`; a
  shard is a part named `<instance>.mutants-<k>of<M>` and a CI job of its own; `<module>
  mutant-shards=<n>` in `quint/verify.txt` means 1 when absent; and the join asks for
  every patch of the directory in exactly one receipt (QM16, QM17, QM18).
- QM16's ticket proposes that "An instance that no patch names has no mutants part", and
  QM17's that with no `mutant-shards` line the one part is `<instance>.mutants-1of1`.
  QM21's claim K checked the first on the landed recipe. So at this ticket's base
  `pachinko_joined` has no mutants part, and this ticket's patch creates it.

Nothing in this chain comes after this ticket. QM06 writes the next mutants.

Two rulings and two tickets outside the chain bear on it:

- The maintainer's ruling of 2026-12-03 on QM05's design ends "No new committed mutant
  beyond the ninth while CI time is open" (QM05's hand-back, "Design rulings"). By the
  same day's ruling on CI time QM05 does not merge before the recipe is split, and QM19
  is where it became mergeable. This ticket reads the ruling on mutants as lifted from
  then and commits one; the **Stop** asks (Open points).
- `tickets/T46-no-claim-without-records.md` adds `limit >= 1` to the claim. The mutant's
  trace claims at a limit of 1 and is unaffected. The cap control's trace opens a lease
  with a claim at a limit below 1, which T46 removes (design point 3).
- `tickets/T45-drop-joining.md` removes `pachinko_joined` and moves the header of each
  patch that names it to `pachinko_walk` (QM21, "Design proposed", point 8).

### Figures, and where each comes from

| Figure | Kind | Source |
| --- | --- | --- |
| Nineteen mutants at QM05's work's commit, `5aba6f6`: 9 to 29 s each, 263 s together, each stopping at its first counterexample | measured once, on one arm64 Mac | QM05's hand-back, "Verification" |
| `HeldSetStableUntilLeaseEnds` alone on the unchanged model, through `pachinko_walk`: about 140 s at 6 steps, 2126 s at 7 | measured by hand | decision 0022, "It is bounds, not proof" |
| The second hunk of `qm05-batch-exceeds-cap` alone, `OldestFirst`, through `pachinko_walk`: holds at 6 in 62 s, reported at state 7 at 7 steps in 407 s | measured once, by hand, on a draft of QM05's model | QM05's hand-back, "Coverage later tickets add" |
| The new mutant's trace: 5 steps from the joined start, 8 from the empty one | counted | no run; claims F and H |
| The cap within a lease from the joined start: 5 steps | counted | no run; claim L |
| One CI leg's checkout, setup and installs: 29 s to 102 s. CI against that Mac: 1.2 to 2.5 times | measured, two CI runs of QM04's recipe | QM04's hand-back, "In CI"; QM18's ticket |
| The new mutant's run: about 20 s locally | estimated from the nineteen | not run |

Read these:

- `.scratch/quint-model/README.md`: shared rules 5, 6 and 11, and "Names every ticket
  uses".
- Decision 0022 under `docs/decisions/`: "What 'verified' means", "The recipe", "Two
  starts", and under "Consequences" the paragraph "It is bounds, not proof".
- `quint/pachinko.qnt` at the base: `release`, `guard_RequeueUnsettledRecord`,
  `requeueUnsettledRecord`, `freed`, `held_records`, `holds`,
  `effect_ReleaseRequeuesPocket`, `effect_RequeueUnsettledRecord`,
  `OutstandingOnlyWhileLeased`, `heldSetKept`, `heldSetGrowsByPull`,
  `HeldSetStableUntilLeaseEnds`, `pull`, `OldestFirst`, and the two instances at the
  foot.
- `docs/specs/pachinko.allium` at the base: `ReleaseRequeuesPocket`,
  `RequeueUnsettledRecord` and the guarantee `HeldSetStableUntilLeaseEnds`.
- Every patch under `quint/mutants/`, `qm05-batch-exceeds-cap` and
  `qm05-release-leaves-record-held` above all.
- `scripts/verify-quint.sh`, where it reads a patch's header, applies and compares a
  patch and runs a mutant; `scripts/verify-quint-model.py`, `same`.
- `quint/verify.txt`, and the matrix list in `.github/workflows/ci.yml`.
- `.scratch/quint-model/QM21-joined-instance.md`: "Ruled before this ticket", design
  points 4, 5 and 9, and the hand-back's "Design rulings", "Claims" (K) and "In CI".
  `.scratch/quint-model/QM16-parts-receipts-join.md` and `QM17-mutant-shards.md`: in
  each, "Design proposed" and the hand-back's "Design rulings".
- `.scratch/quint-model/QM05-pull-and-held-set.md`: the hand-back's "Coverage later
  tickets add" and, under Open points, "Four effects with no mutant" and "The Context's
  sentence on T46".
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`quint/mutants/qm22-release-frees-other-leases.patch` is one fault: a release requeues
the held records of every leased pocket, each in its own pocket, where it requeues only
its own lease's. It names `pachinko_joined` and `HeldSetStableUntilLeaseEnds`. `just
verify-quint` is green with twenty mutants and reports this one caught by the property
it names. By hand, on patched copies, the fault is reported through `pachinko_joined` at
5 steps and not at 4, and it holds through `pachinko_walk` at 6: that last run is the
red that shows what six steps from the empty start do not see.

The cap within a lease is shown the same way by a scratch patch that is never committed:
reported from the joined start, holding from the empty one. Decision 0022 says what a
fault now shows from the joined start, what one run by hand showed, and what is still
only counted.

At the end a reader runs `just verify-quint` and sees `qm22-release-frees-other-leases:
caught by HeldSetStableUntilLeaseEnds` and twenty mutants in the last line, and runs
Verification for the runs by hand.

### Owns

| Kind | Names |
| --- | --- |
| Rules, invariants, guarantees, definitions | none |
| A mutant | `quint/mutants/qm22-release-frees-other-leases.patch`, and its part in CI's matrix list |
| A control by hand, never committed | `ai_tmp/qm22/cap-within-lease.patch`, the second hunk of `qm05-batch-exceeds-cap` alone |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** that opens
step 4, with step 2's runs in hand, and the hand-back records each ruling. After that
the builder does not reopen them.

1. **The mutant is one fault, and its description says what it does.**
   `qm22-release-frees-other-leases`: a release whose `Freed` chain runs over the held
   records of every leased pocket, each requeued in its own pocket.
   - Its header, recommended:

     ```text
     # mutant: a release requeues the held records of every leased pocket, each in its own pocket, where it requeues only its own lease's
     # instance: pachinko_joined
     # property: HeldSetStableUntilLeaseEnds
     ```

   - The patch widens what the chain runs over, and asks the guard and writes by the
     record's own pocket, in one edit. Widening the fold alone changes nothing, and
     writing by the record's pocket while the guard is asked of the releasing lease's
     is a narrower fault that the order of a fold decides (Context). Recommended: the
     edit is inside `freed` alone, so that `guard_RequeueUnsettledRecord` stays as
     `FiredMatchesGuards` reads it and `requeueUnsettledRecord` stays the rule's write,
     and the fault is the chain's and not a rule's. The plan writes the patch and says
     why it is one fault.
   - The patch takes its leases and their held records from the state before the
     release. `release` marks the lease released and its pocket queued in `ended`, and
     then calls `freed(state, atBack(ended, pocket), lease)`; `freed` takes the held
     set from its first argument, `s`, and asks the guard and writes in
     `chain.reached`, which starts as `ended`. Recommended: the patched fold runs over
     each lease that is active in `s`, the releasing lease among them, and the held
     records of that lease's pocket in `s`, and gives the unchanged guard and the
     unchanged write, in `chain.reached`, that lease's index in place of `lease`. Both
     take the pocket from the lease they are given, so that is "by the record's own
     pocket" with neither definition touched. The alternative reads the active leases
     or the leased pockets from `ended` or from `chain.reached`. The releasing lease is
     not active there and its pocket is not leased, so the fold would pass over the
     release's own records and leave them held: a second fault, which one lease
     reaches, in a patch whose header names one. Step 2 runs every property on the
     patched copy at 4 steps from the joined start, where no release has another lease
     beside it, and all must hold.
   - The fault is one that a legal trace reaches only with two leases active. With one
     lease active the only held records are its own pocket's, by
     `OutstandingOnlyWhileLeased` and `LeasedHasOneActiveLease`, so the patched release
     writes what the unchanged one writes, as long as the patch reads them from the
     state before the release (the bullet above). That is by reading; the runs of
     design point 2 show it at the bounds.
   - It is caught for the Allium's reason: `HeldSetStableUntilLeaseEnds` says "A record
     handed out under a lease stays in it, at the rank and payload it was handed out
     with, until that lease ends", and the patched release requeues a record of a lease
     that has not ended.
   - Alternative: the patch names `effect_ReleaseRequeuesPocket`, whose frame is read to
     report the same step and which no mutant names (QM05's hand-back, Open points,
     "Four effects with no mutant"). It would shorten the `not mutation-tested:` line by
     one. It gives up the guarantee as the property a cross-lease fault is caught by.
     Step 2 runs the patched copy against every property at once and then against each
     candidate alone, and reports which ones are violated, so the ruling has both.
2. **Where it is caught, and where it is not.** Its shortest trace from the joined start
   is 5 steps: two publishes into two pockets, a pull at 1 by `c0`, a pull at 1 by `c1`,
   a release by `c0`. From the empty start it needs 8.
   - On `pachinko_joined` the recipe runs it at that instance's bound and it is caught.
     By hand it is reported at 5 steps and holds at 4, one step short, with the
     unchanged model holding at 5. At 4 the patched copy holds for every property, not
     for the named one alone: two leases are active after the fourth step at the
     earliest, so no release within four steps has another lease beside it, and a patch
     with one fault is the unchanged model there.
   - On `pachinko_walk`, by hand, at that instance's bound of 6, the same patched copy
     holds. No gate repeats that run, and the mutant's header never names
     `pachinko_walk`, where the recipe would report it as surviving.
   - So a bound of 5 for `pachinko_joined` has no step to spare once this mutant names
     it. If QM21's stop ruled a bound below 5 for `pachinko_joined`, this ticket raises
     it to 5, which shared rule 5 allows: step 2 times the canary run and the pass at 5
     as QM21's design point 6 has it, step 4 writes the line before its red for the
     part, or step 5 where there is no such red, and step 6 corrects decision 0022's
     sentence on which of the seven cases the bound reaches (design point 6). If it
     ruled more than
     5, the runs by hand stay at 5 and 4, and decision 0022 gives the mutant's depth
     beside the bound and does not say the bound has no step to spare.
3. **The cap within a lease stays a control by hand.** The second hunk of
   `qm05-batch-exceeds-cap` alone is caught only from the seed, at 5 steps: three
   publishes into one pocket, a claim at a limit below 1, and a pull at 3 within the
   lease, which `OldestFirst` reports.
   - Recommended: Verification runs that hunk alone, as
     `ai_tmp/qm22/cap-within-lease.patch`, on `pachinko_joined` at its bound, where
     `OldestFirst` must be reported, and on `pachinko_walk` at its bound, where it must
     hold. No patch is committed for it, because T46 makes a claim hold at least one
     record, and with three record keys a pull within a lease then never sees three
     queued. That is an inference of QM05's reviews, not run.
   - Alternative: a second committed patch that holds the hunk alone and names
     `pachinko_joined`, and a sentence in T46 on what becomes of it.
   - If the Allium at `base` already has `limit >= 1` on `PullClaimsFrontPocket`, T46
     has landed and the control's trace is gone. Step 2 then runs the scratch patch once
     on `pachinko_joined`, reports what it prints, and the control leaves Verification,
     recorded under Departures.
4. **A case with no mutant.** A second consumer claiming a released pocket is 4 steps
   from the joined start. A property too strong for it fails the pass on
   `pachinko_joined`; no fault found for this ticket shows only there. It stays reached
   by count and shown by no fault, and decision 0022 says so.
5. **The part it lands in, and what the counts become.** It is the first patch that
   names `pachinko_joined`, so among that instance's sorted slugs it is at position 1,
   and with no `mutant-shards` line for the instance it lands in shard 1 of 1: the part
   `pachinko_joined.mutants-1of1`.
   - The recipe's counts become 2 instances, 40 properties, 12 witnesses and 20 mutants.
     A local whole run makes one run more than at the base.
   - The base has no mutants part for `pachinko_joined` (QM16's ticket; QM21's claim K),
     so this ticket adds `pachinko_joined.mutants-1of1` to the matrix list in
     `.github/workflows/ci.yml`, "in the order the recipe runs them" (QM18, "The matrix
     list"), which is after `pachinko_walk`'s last mutants part, and CI has one job and
     one receipt more. A part the list lacks fails the join for want of a receipt, so
     the patch and the entry land together. If QM21's hand-back records that the base's
     list already holds that part, the list does not change.
   - The cut is per instance, so `pachinko_walk`'s mutant shards hold the patches they
     held.
   - `quint/verify.txt` gains no line: an absent shard count means 1.
   - The job is one checkout, setup and installs, 29 s to 102 s measured, for a run of
     an estimated 20 s. Recommended: accept it; the part is where QM06's mutants on
     `pachinko_joined` land. The alternative, instances sharing legs, is QM21's design
     point 6 and not reopened here.
   - `HeldSetStableUntilLeaseEnds` is already named by
     `qm05-stale-publish-requeues-held-record`, so the `not mutation-tested:` line does
     not change.
6. **The words.** Decision 0022 changes in two places.
   - Under "The recipe", where it says of `pachinko_walk` that "the bound has no step to
     spare": the same of `pachinko_joined`, whose bound of 5 is the depth of the one
     mutant that names it, which on a patched copy was not caught at 4. That is where
     the bound is 5; design point 2 says what the decision holds where it is more.
   - Under "Consequences", in the paragraph "It is bounds, not proof". It keeps every
     sentence on what six steps from the empty start do not reach, and the record of the
     runs by hand at seven steps: those are still true of `pachinko_walk`. It keeps
     QM21's sentences on the seven cases, their depths from the joined start and which
     of them the bound reaches, corrected where this ticket makes one false: the bound
     and the cases it reaches, if this ticket raised the bound; and that no fault shows
     a case, for the cases a fault now shows. It gains, after them:

     > From the joined start the recipe shows one of these by a fault.
     > `qm22-release-frees-other-leases`, a release that requeues the held records of
     > every leased pocket, is caught by `HeldSetStableUntilLeaseEnds` through
     > `pachinko_joined` at five steps. On patched copies, by hand, it was not caught at
     > four steps from the joined start, and not at six from the empty one. A pull
     > within a lease that ignores the cap was reported by `OldestFirst` from the joined
     > start and held at six steps from the empty one, once and by hand; no patch is
     > committed for it and no gate repeats it. A second consumer claiming a released
     > pocket is reached from the joined start by count, and no fault shows it.

     It loses nothing that records a run. A sentence of QM21's saying that no fault is
     shown from the joined start is cut down to the cases that still have none.
   - A page of the handbook that gives the number of mutants says twenty; step 2 lists
     the sentences.

## Claims this ticket checks

Row 12 is the README's. The lettered rows are claims this ticket rests on. The letters
run across QM20 to QM22, which share one list of claims: QM20 holds A, C, J and the half
of B that needs one instance; QM21 holds the rest of B, D, E, G, I, K and the counts of
F; QM22 holds the mutant's half of F, H, L and M.

| # | Claim | Check |
| --- | --- | --- |
| 12 | Every job of `verify-quint` finishes inside the time QM18 sets for a job, with one more mutant, one more job if the part is new, and `pachinko_joined`'s pass at 5 if this ticket raises its bound | steps 1, 2 and 5: the times before and after; step 8 for CI. Estimated, not run |
| F | The new mutant is reported by `HeldSetStableUntilLeaseEnds` through `pachinko_joined` at 5 steps and not at 4, and at 4 the patched copy holds for every property, so the patch holds no fault that one lease reaches | step 2, on a patched scratch copy at 5 and at 4, with the unchanged model at 5, and every property at once on the patched copy at 4. Counted, not run |
| H | `qm22-release-frees-other-leases` survives on `pachinko_walk` at 6 steps | step 4, by hand. Counted, 8 steps, not run |
| L | The second hunk of `qm05-batch-exceeds-cap` alone is reported by `OldestFirst` through `pachinko_joined` within its bound, and holds through `pachinko_walk` at 6 | steps 2 and 5, by hand. From the joined start: counted, 5 steps, not run. From the empty start: observed once on a draft of QM05's model |
| M | The patch applies with `git apply`, the patched model typechecks, and the helper's `same` accepts it: it changes `pachinko` alone and not the property it names | step 2, through the recipe's own checks on a scratch directory. Not run |

A failure of F or H stops the ticket: the fault is not the one the Goal describes, and
the plan is redone before the **Stop**. A failure of L is reported at the **Stop** and
changes design point 3 only.

## Non-goals

- No change to `quint/pachinko.qnt`: no rule, guard, effect, property, definition or
  instance. If the base's bound for `pachinko_joined` is below 5, the one line of
  `quint/verify.txt` is raised; nothing else there changes.
- No second committed mutant, and none for the cap within a lease, unless design point
  3's alternative is ruled.
- No mutant moves, and no earlier patch is re-cut: the model's bytes do not change.
- The start's constants and construction are QM20's. `pachinko_joined`, `emptyInit`,
  `startReached`, the bound's ruling, the paragraph "Two starts", the `not-reached` line
  and the sentences in T45 and in QM06 to QM10 are QM21's.
- No change to `scripts/verify-quint.sh` or its helper, and none to how the recipe is
  cut into shards and parts, to the receipts, to the join or to the CI jobs; QM14 to
  QM19. This ticket adds at most one entry to the matrix list.
- No change to the Allium, the Rust or the double. T45's own change, and T46's, are
  theirs.
- Nothing for the four effects no mutant names (QM05's hand-back, Open points); the
  maintainer's.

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

`<id>` is `QM22`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm22/plan.md`, with a design lens: step 3, before the
  **Stop** on the design and before any tracked file changes.
- Checkpoint 2, the diff: step 7, before the final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/mutants/qm22-release-frees-other-leases.patch` | new | names `pachinko_joined` and `HeldSetStableUntilLeaseEnds`; its `# mutant:` line says what the fault does |
| `.github/workflows/ci.yml` | shared, own lines | Created before the series; the matrix list is QM18's. The entry `pachinko_joined.mutants-1of1`, unless the base's list already holds it, and nothing else |
| `quint/verify.txt` | shared, own lines | Only if the base gives `pachinko_joined` a bound below 5: that line, raised to 5 |
| `docs/decisions/0022-*.md` | shared, own lines | Decision 0022: under "The recipe", that `pachinko_joined`'s bound has no step to spare, where it is 5; in "It is bounds, not proof", the sentences of design point 6, and QM21's sentences on the seven cases corrected for the bound, if raised, and for the fault |
| `docs/reference/commands.md`, `docs/reference/quality-gates.md`, `docs/how-to/work-with-the-specs.md` | shared, own lines | Each sentence that gives the number of mutants or the list of the `quint` jobs, where the change makes it false. Step 2 lists them; none may be found |
| `.scratch/quint-model/README.md` | shared, own lines | This ticket's row in the index and in "What each ticket delivers" |
| `.scratch/quint-model/QM22-two-lease-mutant.md` | ticket | `status:` and the hand-back notes |

## Steps

1. **Worktree and baseline.** Create the worktree on this ticket's branch from the
   series base the maintainer names, once every ticket in `depends_on` has merged there,
   and record the base's full commit id as `base`. `git ls-files .scratch/quint-model/`
   must list the README and this ticket. Run `just initialize` (network, authorised).
   Run `just check` on the untouched worktree and quote its last line, headed by the
   commit. Show that nothing listens on `localhost:8822`, with the port probe and its
   positive control from Verification, and run `just verify-quint` on the untouched
   worktree. Quote its closing lines, its exit status and its time, and each mutant's
   seconds as the recipe prints them. That is the baseline for claim 12.
2. **Read, probe, and plan.** Read everything under "Read these". No tracked file
   changes in this step.
   - If the model at `base` has no `pachinko_joined`, T45 has landed or QM21 was ruled
     otherwise: **stop** and ask. If the Allium at `base` has `limit >= 1` on
     `PullClaimsFrontPocket`, T46 has landed: design point 3's last bullet applies.
   - Read what QM16, QM17 and QM21 landed: how a mutants part is named and cut, whether
     `pachinko_joined` has one at `base`, where the matrix lists it, and the bound
     QM21's stop ruled. Count the instances, the witnesses, the properties and the
     patches, and name the ticket behind any difference from 2, 12, 40 and 19.
   - Recompute, from the guards at `base`, the new mutant's shortest trace from each
     start and the cap's from each start.
   - Write the patch under `ai_tmp/qm22/`, cut against the model at `base`, with the
     header of design point 1. Copy `quint/` to a scratch directory under
     `ai_tmp/qm22/`, add the patch to its `mutants/`, and show claim M there through the
     recipe's own checks. Quote each output and exit status.
   - Then, with port 8822 shown free before each `verify` by hand and one run at a time,
     on a patched copy of the model: `HeldSetStableUntilLeaseEnds` alone through
     `pachinko_joined` at 5, which must be reported, and at 4, which must hold; the
     unchanged model at 5, which must hold (claim F); every property at once through
     `pachinko_joined` at 4, which must hold, since a violation there is a second fault
     that one lease reaches (design point 1); and every property at once through
     `pachinko_joined` at 5, to list which are violated (design point 1's alternative).
     One counterexample lists only the properties its last state violates, so then run
     `effect_ReleaseRequeuesPocket` alone and `FiredMatchesGuards` alone on the same
     copy at 5. Quote each run's result line, exit status and seconds.
   - If the base's bound for `pachinko_joined` is below 5: on the unchanged model, the
     canary run and the pass through `pachinko_joined` at 5, each timed, for claim 12
     and the raise of design point 2.
   - Cut `ai_tmp/qm22/cap-within-lease.patch` against the model at `base`: the second
     hunk of `qm05-batch-exceeds-cap` alone. Run `OldestFirst` alone on its patched copy
     through `pachinko_joined` at 5 steps, or at the base's bound if that is more (claim
     L's first half).
   - List the handbook sentences the change makes false, with `rg -n 'mutant|quint-part'
     docs`.

   Write `ai_tmp/qm22/plan.md` with: the base's differences; the recomputed traces; the
   patch, whole, and why it is one fault that only two leases reach; each probe's
   output; which properties report the patched model; the part the mutant lands in and
   whether the matrix list changes; the estimate for its job beside QM18's line; and the
   sentences of decision 0022 and the handbook that change.
3. **Adversarial review** (checkpoint 1: `conformance`, `breakage` and `design`, over
   `ai_tmp/qm22/plan.md` with the probes' output, before any tracked file changes;
   `tickets/CONVENTIONS.md` §14). Questions:
   - Is the new mutant's fault one edit that a legal trace reaches only with two leases
     active? Name a trace with one lease active on which the patched release writes
     something the unchanged one does not.
   - Does the patch ask the guard and write by the record's own pocket? Or does it only
     widen what the chain runs over, which changes nothing, or write by that pocket
     while the guard is still asked of the releasing lease's, which requeues another
     lease's record only where both pockets hold its key?
   - Does the patch read the active leases and their held records from the state before
     the release? Read from the state in which the lease has ended, does it still
     requeue the release's own records?
   - Is each count the shortest: 5 from the joined start, 8 from the empty one?
   - Is the mutant caught for the Allium's reason, by the property it names? Which other
     properties report it, and does the header's `# mutant:` line say what the patch
     does?
   - Could the run at 4 steps hold for a reason other than depth, such as a premise that
     is never satisfied on `pachinko_joined`?
   - Does the patch change the property it names, a definition that property reads, or
     anything outside `pachinko`?
4. **Stop, then red.** **Stop** for the maintainer's ruling on "Design proposed", with
   the checkpoint's findings and the probes of step 2, and with the question of Open
   points on the ruling of 2026-12-03 about new mutants. Record each ruling. Nothing
   tracked changes before it. If the estimate for the mutant's job is over 15 of its 20
   minutes, the question says so and asks.

   Then the red run, on the unchanged tree, by hand, port 8822 shown free: the patched
   copy, `--main=pachinko_walk`, `HeldSetStableUntilLeaseEnds` alone, at
   `pachinko_walk`'s bound. It must print `[ok] No violation found` (claim H). That is
   the fault six steps from the empty start do not see. Quote it, with its seconds.

   Then the red for the part, which shows that the patch needs its entry in the matrix
   list. If the base's list already holds `pachinko_joined.mutants-1of1` (design point
   5), there is no such red: say so. Otherwise add the patch to `quint/mutants/`, as
   ruled, raise `pachinko_joined`'s line of `quint/verify.txt` to 5 if the base's bound
   is below it (design point 2), so that the receipts are of the bounds this ticket
   lands, and leave `.github/workflows/ci.yml` as it is.
   - Run the lines of Verification that read the matrix list and compare it with the
     parts the bounds and the patches give, down to their `cmp`. Every line before the
     `cmp` must pass, and the `cmp` must exit 1: the list lacks that one part.
   - Run each part the list names as its leg runs it, `just verify-quint-part <part>
     ai_tmp/qm22/receipts`, into that directory, new and empty, one at a time. Each
     must pass. Then run `just verify-quint-join ai_tmp/qm22/receipts`. It must exit 1
     and its `verify-quint: FAILED:` line must say `no receipt for
     pachinko_joined.mutants-1of1`, as QM16's ticket words it, and give no other
     reason. That is what CI does with the patch and the base's list.

   Quote the `cmp`, the join's line and both exit statuses, and keep the directory.
5. **Green.** Add `quint/mutants/qm22-release-frees-other-leases.patch`, as ruled, if
   step 4's red has not added it. Add the part to the matrix list, as design point 5 has
   it. If the base's bound for `pachinko_joined` is below 5, raise that one line of
   `quint/verify.txt` to 5 (design point 2), if step 4's red has not. `just check-quint`
   passes. The comparison of the matrix list that failed in step 4 passes. Run `just
   verify-quint-part pachinko_joined.mutants-1of1 ai_tmp/qm22/receipts`, and the join
   over that directory again: it must pass, with one receipt more and twenty mutants in
   its last line. If step 4 had no red for the part, run every part of the list into
   that directory here, since Verification reads it.
   With port 8822 shown free, `just verify-quint` passes: quote the counts, the new
   mutant caught by `HeldSetStableUntilLeaseEnds`, every earlier mutant caught, and the
   last line. Quote the time beside step 1's and the job's estimate beside QM18's line
   (claim 12). Then the runs by hand of Verification: the new mutant at its depth and
   one short of it, and the cap within a lease from each start.
6. **Words.** Decision 0022, as design point 6 has it and as the ruling changed it. The
   handbook sentences step 2 listed, with the `review-docs` skill. The README's rows.
   Run `just check-docs`.
7. **Adversarial review** (checkpoint 2: `conformance` and `breakage`, over `git diff
   "$base"...HEAD` plus the uncommitted changes, with the output of steps 2, 4 and 5,
   before the final commit; `tickets/CONVENTIONS.md` §14). Questions:
   - Is the new mutant caught for the Allium's reason, by the property it names, and
     would any other property the patch leaves alone have caught it first?
   - Could Verification pass with a patch that changes nothing, with the mutant caught
     on another instance, or with a server on port 8822 the run did not start?
   - Does the join count the new patch in exactly one receipt, and would a missing
     `pachinko_joined.mutants-1of1` leg turn `quint` red?
   - Does decision 0022 say what the recipe shows, what one run by hand showed and what
     is only counted, and nothing more?
   - Is anything tracked under `ai_tmp/`, and is the cap's patch committed anywhere?
8. **Commit, hand back, and the job in CI.** Commit the work. Rerun Verification and
   quote it, headed by the full commit id. Set `status: done` here and in
   `.scratch/quint-model/README.md`, write the hand-back notes, and commit the record.
   Then run `just check` once more, on the record's commit, and show its last line and
   an empty `git status --short`. If it fails, fix the notes, commit again and run it
   again; never amend the work's commit. Before asking to push, fetch (network,
   authorised), merge or rebase onto the series base, rerun `just check` and
   Verification, and requote both (`tickets/CONVENTIONS.md` §11, "Green"; shared rule
   13). If the merge or rebase changed a file under Files touched, checkpoint 2 did not
   see that change: show its diff at the stop and ask whether it is reviewed before the
   push. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions"). Once a push is
   authorised and CI has run, record under "In CI" the run's URL, the commit it tested,
   and the duration of the job that ran the new mutant.

## Acceptance criteria

- `just check-quint` is green, quoted.
- Step 2's probes are quoted with their exit statuses, and each of claims 12, F, H, L
  and M has its outcome recorded.
- Each design point has its ruling recorded, with the maintainer's answer on the ruling
  of 2026-12-03 about new mutants, and the commit that adds the patch comes after it.
- Step 4's red runs are quoted. The new mutant holds on `pachinko_walk` at its bound.
  With the patch added and the matrix list still the base's, the comparison of the list
  fails and the join refuses the list's receipts with `no receipt for
  pachinko_joined.mutants-1of1`; then, with the entry added and that part run, the join
  passes. Or the hand-back says that the base's list already held the part.
- `just verify-quint` is green, quoted: two instances, 40 properties, 12 witnesses and
  20 mutants; every earlier mutant caught by its property;
  `qm22-release-frees-other-leases` caught by `HeldSetStableUntilLeaseEnds`. No earlier
  patch differs from the base's by a byte, and the one path added under `quint/mutants/`
  is the new patch, shown by the comparison Verification runs.
- The new mutant is shown by hand at its depth: reported at 5 steps on `pachinko_joined`
  and holding at 4, with the unchanged model holding at 5. On the patched copy every
  property holds at 4, and the plan shows that the patch reads the active leases and
  their held records from the state before the release.
- The cap within a lease is shown by hand, as Verification says: reported from the
  joined start, holding from the empty one. No patch for it is tracked.
- The patch's `# mutant:` line says that the release requeues other leases' held
  records, each in its own pocket, and the plan shows that the patch asks the guard
  and writes by the record's own pocket, and that widening the chain alone would change
  nothing.
- `quint/pachinko.qnt` is the base's, byte for byte, shown by the diff Verification
  runs.
- The matrix list holds a mutants part for `pachinko_joined` and is otherwise the
  base's, whole and in order, shown by Verification's comparison of the whole list. The
  job's time is quoted: the estimate before the push, and the duration in CI once a push
  is authorised, beside QM18's line.
- Decision 0022 has the sentences of design point 6, says of no case that a fault shows
  it where only a count does, and gives `pachinko_joined`'s bound and the cases it
  reaches as they are after this ticket.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and `git
  status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with `base` set to the
commit step 1 recorded. `set -eu` stops it at the first command that fails. No other
worktree may verify while it runs. It reads `ai_tmp/qm22/cap-within-lease.patch`, which
step 2 cut, and the receipts in `ai_tmp/qm22/receipts`, which steps 4 and 5 left.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
mkdir -p ai_tmp/qm22
ci=.github/workflows/ci.yml
walk=$(sed -n 's/^pachinko_walk max-steps=//p' quint/verify.txt)
joined=$(sed -n 's/^pachinko_joined max-steps=//p' quint/verify.txt)
test -n "$walk"
test "$joined" -ge 5
slug=qm22-release-frees-other-leases
property=HeldSetStableUntilLeaseEnds

# The patch, its header, and the one instance it names. grep -c exits 1 on a count of 0.
ls "quint/mutants/$slug.patch"
grep -c '^# mutant: a release ' "quint/mutants/$slug.patch"
grep -Fx '# instance: pachinko_joined' "quint/mutants/$slug.patch"
grep -Fx "# property: $property" "quint/mutants/$slug.patch"
test "$(grep -l -Fx '# instance: pachinko_joined' quint/mutants/*.patch | wc -l | tr -d ' ')" -eq 1
test "$(ls quint/mutants/*.patch | wc -l | tr -d ' ')" -eq 20

# One path is added under quint/mutants, the new patch, and no earlier patch differs
# from the base's; the model is the base's.
git diff --name-status "$base" -- quint/mutants >| ai_tmp/qm22/mutants.status
cat ai_tmp/qm22/mutants.status
printf 'A\tquint/mutants/%s.patch\n' "$slug" | cmp - ai_tmp/qm22/mutants.status
git diff --exit-code "$base" -- quint/pachinko.qnt

# CI's matrix is the parts, whole: every part the bounds and the patches give the two
# instances, once, in the recipe's order, and nothing else. That order is each
# instance's pass shards and its witnesses, then each instance's mutants parts; an
# instance that no patch names has none.
# The matrix axis of quint-part: each entry of its `part:` list, whole, in order.
matrix_parts() {
    awk '
        $0 == "  quint-part:" { p = 1; next }
        p && /^  [a-z]/ { exit }
        p && /^ *#/ { next }
        p && /^ *part: *$/ { l = 1; next }
        l && /^ *- / { sub(/^ *- */, ""); sub(/ *$/, ""); print; next }
        l { exit }
    ' "$1"
}
# shards <instance> <key>: that count of quint/verify.txt, 1 when the line is absent.
shards() {
  c=$(sed -n "s/^$1 $2=\([0-9][0-9]*\)\$/\1/p" quint/verify.txt)
  echo "${c:-1}"
}
sed -n 's/^\(pachinko_[a-z0-9_]*\) max-steps=[0-9][0-9]*$/\1/p' quint/verify.txt >| ai_tmp/qm22/instances
printf 'pachinko_walk\npachinko_joined\n' | cmp - ai_tmp/qm22/instances
: >| ai_tmp/qm22/parts.expected
for inst in pachinko_walk pachinko_joined; do
  n=$(shards "$inst" pass-shards)
  k=1
  while test "$k" -le "$n"; do
    echo "$inst.pass-${k}of${n}" >> ai_tmp/qm22/parts.expected
    k=$((k + 1))
  done
  echo "$inst.witnesses" >> ai_tmp/qm22/parts.expected
done
for inst in pachinko_walk pachinko_joined; do
  if grep -q -Fx "# instance: $inst" quint/mutants/*.patch; then
    m=$(shards "$inst" mutant-shards)
    k=1
    while test "$k" -le "$m"; do
      echo "$inst.mutants-${k}of${m}" >> ai_tmp/qm22/parts.expected
      k=$((k + 1))
    done
  fi
done
cat ai_tmp/qm22/parts.expected
matrix_parts "$ci" >| ai_tmp/qm22/parts.matrix
grep -c '^pachinko_walk\.mutants-' ai_tmp/qm22/parts.matrix
cmp ai_tmp/qm22/parts.expected ai_tmp/qm22/parts.matrix
tail -n 1 ai_tmp/qm22/parts.matrix | grep -Fx pachinko_joined.mutants-1of1

# Red: the base's list fails that comparison, and is this list less the new part alone.
git show "$base:$ci" >| ai_tmp/qm22/ci.base.yml
matrix_parts ai_tmp/qm22/ci.base.yml >| ai_tmp/qm22/parts.base
test -s ai_tmp/qm22/parts.base
if cmp ai_tmp/qm22/parts.expected ai_tmp/qm22/parts.base; then exit 1; else test "$?" -eq 1; fi
if diff ai_tmp/qm22/parts.base ai_tmp/qm22/parts.matrix >| ai_tmp/qm22/parts.diff; then exit 1; else test "$?" -eq 1; fi
cat ai_tmp/qm22/parts.diff
test "$(grep -c '^[<>]' ai_tmp/qm22/parts.diff)" -eq 1
grep -Fx '> pachinko_joined.mutants-1of1' ai_tmp/qm22/parts.diff

# The legs' receipts, as steps 4 and 5 left them: the join passes over them, and fails
# for want of the new part's receipt alone. The join runs no verify.
r=ai_tmp/qm22/receipts
test -s "$r/pachinko_joined.mutants-1of1.receipt"
if just verify-quint-join "$r" >| ai_tmp/qm22/join.log 2>&1; then st=0; else st=$?; fi
echo "join: exit $st"
test "$st" -eq 0
tail -n 1 ai_tmp/qm22/join.log |
  grep -E '^verify-quint: quint: verified in [0-9]+ s: 2 instances, 40 properties, 12 witnesses, 20 mutants, '
rm -rf ai_tmp/qm22/receipts.missing
cp -R "$r" ai_tmp/qm22/receipts.missing
rm ai_tmp/qm22/receipts.missing/pachinko_joined.mutants-1of1.receipt
if just verify-quint-join ai_tmp/qm22/receipts.missing >| ai_tmp/qm22/join.missing.log 2>&1; then st=0; else st=$?; fi
echo "missing: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' ai_tmp/qm22/join.missing.log |
  grep -F 'no receipt for pachinko_joined.mutants-1of1'

just check-quint

# The port probe, as AP01 wrote it. lsof exits 1 when nothing matches.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
port_free() { if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi; }
port_free

# The whole recipe, timed, and what it named.
start=$(date +%s)
just verify-quint >| ai_tmp/qm22/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -n 'timeout-minutes' "$ci"
grep -E "^verify-quint: $slug: caught by $property \(" ai_tmp/qm22/verify.log
test "$(grep -c -E '^verify-quint: [a-z0-9-]+: caught by ' ai_tmp/qm22/verify.log)" -eq 20
grep -E '^verify-quint: quint: verified in [0-9]+ s: 2 instances, 40 properties, 12 witnesses, 20 mutants, ' ai_tmp/qm22/verify.log
if grep -F 'verify-quint: FAILED' ai_tmp/qm22/verify.log; then exit 1; else test "$?" -eq 1; fi

# One property on one file, through one instance, for a number of steps.
one() {
  FORCE_COLOR=0 just quint verify "$1" --main="$2" --init=init --step=step \
    --max-steps="$3" --verbosity=4 --invariant="$4"
}
# red <log> <property>: a counterexample to that property alone, not a deadlock.
mark=$(printf '\342\235\214')
red() {
  grep -F '[violation] Found an issue' "$1"
  grep -F 'found a counterexample' "$1"
  if grep -F 'reached a deadlock' "$1"; then exit 1; else test "$?" -eq 1; fi
  grep -Fx "  ${mark} $2" "$1"
  test "$(grep -c -F "$mark" "$1")" -eq 1
}

# The new mutant: red on the seed at its five-step depth, holding one step short,
# holding from the empty start at its bound, and the unchanged model green.
copy="ai_tmp/qm22/$slug.qnt"
patch -o "$copy" -i "quint/mutants/$slug.patch" quint/pachinko.qnt
just quint typecheck "$copy"
port_free
if one "$copy" pachinko_joined 5 "$property" >| "ai_tmp/qm22/$slug.red.log" 2>&1; then exit 1; else test "$?" -eq 1; fi
red "ai_tmp/qm22/$slug.red.log" "$property"
port_free
one "$copy" pachinko_joined 4 "$property" >| "ai_tmp/qm22/$slug.short.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm22/$slug.short.log"
port_free
# No second fault that one lease reaches: the patched release still requeues its own
# records. A release that leaves them held is what OutstandingOnlyWhileLeased reports,
# three steps from the seed, as the header of qm05-release-leaves-record-held says.
grep -Fx '# property: OutstandingOnlyWhileLeased' quint/mutants/qm05-release-leaves-record-held.patch
one "$copy" pachinko_joined 4 OutstandingOnlyWhileLeased >| "ai_tmp/qm22/$slug.own.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm22/$slug.own.log"
port_free
one "$copy" pachinko_walk "$walk" "$property" >| "ai_tmp/qm22/$slug.walk.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm22/$slug.walk.log"
port_free
one quint/pachinko.qnt pachinko_joined 5 "$property" >| "ai_tmp/qm22/$slug.green.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm22/$slug.green.log"

# The cap within a lease: ai_tmp/qm22/cap-within-lease.patch is the second hunk of
# qm05-batch-exceeds-cap alone, cut in step 2. Red from the seed, holding from the
# empty start.
test -s ai_tmp/qm22/cap-within-lease.patch
test "$(grep -c '^@@ ' ai_tmp/qm22/cap-within-lease.patch)" -eq 1
copy=ai_tmp/qm22/cap-within-lease.qnt
patch -o "$copy" -i ai_tmp/qm22/cap-within-lease.patch quint/pachinko.qnt
just quint typecheck "$copy"
port_free
if one "$copy" pachinko_joined "$joined" OldestFirst >| ai_tmp/qm22/cap.red.log 2>&1; then exit 1; else test "$?" -eq 1; fi
red ai_tmp/qm22/cap.red.log OldestFirst
port_free
one "$copy" pachinko_walk "$walk" OldestFirst >| ai_tmp/qm22/cap.walk.log 2>&1
grep -F '[ok] No violation found' ai_tmp/qm22/cap.walk.log
port_free

just check
status=$(git status --short)
test -z "$status"
```

The red tests are the two runs on patched copies from the seed. Each patched copy
typechecks first, so its failure is not a type error. A violation line alone is not
enough, since the CLI prints it for a deadlock too; `red` asks for the counterexample
line, no deadlock line, and the reporter's own line for the property, two spaces, the
cross mark U+274C, a space and the name, with no other cross-mark line. The search for
the deadlock line passes by printing nothing, and the search before it, over the same
log, is its positive control. The green tests are the same commands where the fault
cannot show or is absent: one step short, from the empty start, and on the unchanged
model. `just verify-quint` is the green test for the recipe's catch, and step 4 holds
the run that is red in the sense of the Goal: the fault holding from the empty start.
Each `grep -c` prints a count and fails on zero. `git diff --exit-code` over the model
is silent when it passes, and the `--name-status` before it, over the patches, which
must print its one line, is its positive control. The listener's `lsof` line is the
positive control for the silent `port_free`
probes, one before each `verify` by hand and one after the last. `git status --short` is
silent on a clean tree; `git rev-parse HEAD` and step 8's commit show there was a tree
to read.

That one line is the whole difference of `quint/mutants/` from the base: one path
added, the new patch. An earlier patch changed by a byte, or a second patch added,
prints another line and fails the `cmp`. With the model the base's too, every earlier
mutant is the base's mutant, which a count of twenty `caught by` lines alone does not
show: a patch with a hunk cut out can still be caught.

`matrix_parts` reads the `part:` list of the job `quint-part`, each entry whole and in
order, with comment lines left out, as QM18's Verification reads it, and `cmp` compares
it with every part the bounds and the patches give the two instances. So an entry
dropped, repeated, misspelt, commented out or out of order fails, whichever instance it
is of. The red for the part has two halves here. The base's list fails the same
comparison, and differs from this list by the new part alone. And the join, which
passes over the receipts steps 4 and 5 left, fails with `no receipt for` the new part
once that one receipt is taken out of a copy. Step 4 holds the red in its order, before
the entry was added.

The run of `OutstandingOnlyWhileLeased` on the patched copy is green only: it shows that
the patched release still requeues its own records, so the patch holds no second fault
that one lease reaches (design point 1). Its positive control is the header of
`qm05-release-leaves-record-held`, which names that property for a release that leaves
them held. Step 2's run of every property at 4 steps is the wider form of it.

Written without being run: every `verify` line above. The recipe's lines are as
`scripts/verify-quint.sh` printed them at `8ce53e2` and as QM16's ticket proposes the
last line. The lines that compare the patches with the base's, read the matrix and
build the list of parts were run on files written for the purpose, not on the landed
ones; the two runs of the join were not run. They assume that QM18 landed the matrix
under the job `quint-part` as a list `part:`, one entry a line, and that the join is
`just verify-quint-join <receipts>` with QM16's words for a part that has no receipt. If
what landed prints otherwise, is laid out otherwise or is called otherwise, correct the
lines to it and record each under Departures. The join takes a receipt by the digests
of the model, the bounds, the two scripts and the patches, as QM16's ticket proposes
it, and this ticket's commit changes none of those after step 4. If it refuses the
receipts of steps 4 and 5, after a merge that changed one of those or because the
landed join asks more of a receipt, as a commit would be, run each part of the list
again into a new, empty directory and point `r` at it. If the base's list already held
the new part, the lines of the red over the base's list go. The counts 2, 40, 12, 19
and 20 are of a base without QM06, which lands after this ticket: on 2026-12-03 the
maintainer ruled "QM06 after QM22", and QM06's `depends_on` names QM22. If the base's
counts are others, step 2
named the ticket behind the difference, and the lines that hold them take the base's,
with one mutant more.
`patch -o` is QM05's way to cut a copy by hand and not the recipe's, which
uses `git apply`; claim M is the recipe's own check. The two runs from the empty start
at `pachinko_walk`'s bound take minutes: on the unchanged model
`HeldSetStableUntilLeaseEnds` alone took about 140 s at 6 steps, and `OldestFirst` with
the cap's hunk 62 s.

## Hand-back notes

### Base and branch

### Baseline

### Claims

### Design rulings

### Checkpoint 1: the plan

### Checkpoint 2: the diff

### Time budget

### In CI

### Departures

### Verification

## Open points

- **Whether the ruling on new mutants binds here.** "No new committed mutant beyond the
  ninth while CI time is open" was said of QM05 on 2026-12-03. This ticket reads it as
  lifted once QM19 landed the sharded recipe for QM05, and commits one mutant. If it
  still binds, the mutant is a run by hand like the cap's, Verification already holds
  its runs, and the patch stays under `ai_tmp/qm22/`.
- **Which property the patch names.** Design point 1 names the guarantee,
  `HeldSetStableUntilLeaseEnds`. `effect_ReleaseRequeuesPocket` is read to report the
  same step and is named by no mutant. Step 2's run over every property shows which
  report it; the maintainer rules.
- **T46 and the cap control.** Once T46 requires `limit >= 1` of a claim, the control's
  trace is gone and, by an inference that was not run, nothing reaches three queued
  records within a lease at these domains. Whether the cap within a lease then needs
  another control is T46's to say.
- **A second consumer claiming a released pocket.** No fault found for this ticket shows
  only there (design point 4). It stays counted, and decision 0022 says so.
- **A job for one mutant.** Until QM06 adds mutants that name `pachinko_joined`, the
  part `pachinko_joined.mutants-1of1` is one short run behind one whole setup. Sharing
  legs between instances would remove it and is QM21's design point 6, for a ticket of
  its own.
- **Written against the tickets, not the landed recipe.** The part's name, the cut and
  the last line are QM16's and QM17's as their tickets propose them. Step 2 reads what
  landed, and the plan says what moves.
