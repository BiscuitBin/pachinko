---
id: QM23
title: "A mutant only two leases catch, from the empty start: a release that frees another lease's records"
status: done
depends_on: [QM18]
parallel_with: []
branch: ticket/qm23-two-lease-mutant-on-walk
estimated_size: S
---

# QM23: A mutant only two leases catch, from the empty start: a release that frees another lease's records

## Context

QM22 planned this mutant against a second instance, `pachinko_joined`, that QM20 and
QM21 were to add, because joining cost the empty start its first steps. T45 removed
joining (decision 0027) and landed first, as its answer X1 ruled. On 2026-12-09 the
maintainer closed QM20 to QM22 and ruled that what is still of value in them moves to a
new ticket. This is that ticket. It commits QM22's mutant against `pachinko_walk`, and
runs QM22's control for the cap within a lease by hand, both from the empty start.

At `quint-spec`'s `1fe682d` the model, `quint/pachinko.qnt`, has one instance,
`pachinko_walk`, which starts from the empty deployment and is checked for 5 steps
(`quint/verify.txt`). It has 10 rules, 36 properties, 10 witnesses and 18 mutants
(decision 0022's note of 2026-12-08). CI runs the recipe as QM18 split it: ten pass
shards, the witnesses and the mutants, one `quint-part` leg each, and the `quint` job
joins their receipts. Every mutant is in the one part `pachinko_walk.mutants-1of1`.

With no join, two leases are active four steps from the empty start: two publishes
into two pockets and a claim of each by two consumers. So a fault that a legal trace
reaches only with two leases active is now inside the bound, and no committed mutant is
one. The three mutants that reached two active leases at QM05's six steps did so
"because their fault removes a step" (QM05's hand-back, "Coverage later tickets add").

### The fault, and why a narrower one changes nothing

A release ends one lease and sends `Freed` for each record that lease's pocket held.
`release` calls `freed(state, atBack(ended, pocket), lease)`. `freed` folds over
`held_records(s, s.leases[lease].pocket)`, and for each record asks
`guard_RequeueUnsettledRecord(chain.reached, lease, r._2)` and writes
`requeueUnsettledRecord(chain.reached, lease, r._2)`. Both take the pocket from the
lease and only the key from the record.

So a patch that only widens the fold to every pocket's held records changes nothing at
any bound: the guard and the write still look for the key in the lease's own pocket.
QM05's review triage found this of the mutation as a reviewer first wrote it: "A real
cross-lease fault also has to write by the record's own pocket." The guard has to be
asked of the record's own pocket as well. The patch here widens the fold to every
active lease and gives the unchanged guard and write that lease's index, so both read
the record's own pocket, in one edit inside `freed` (QM22, "The fault, and why a
narrower one changes nothing", and its design point 1).

The fold reads the active leases and their held records from `s`, the state before the
release, where the releasing lease is still active. Read from `ended` or from
`chain.reached`, the releasing lease is no longer active, its own records would be left
held, and the patch would hold a second fault that one lease reaches.

With one lease active the only held records are its own pocket's, by
`OutstandingOnlyWhileLeased` and `LeasedHasOneActiveLease`, so the patched release
writes what the unchanged one writes. With two, it requeues the other lease's held
records while that lease is still active, which `HeldSetStableUntilLeaseEnds` states
for the Allium: "A record handed out under a lease stays in it, at the rank and payload
it was handed out with, until that lease ends".

### The cap within a lease

`qm05-batch-exceeds-cap` cuts `min(limit, max_pull_batch)` to `limit` in the claim and
in the pull within a lease, and is caught through the claim. Its second hunk alone, the
cap within a lease, needs a pull within a lease with three records queued in the
lease's pocket: three publishes into one pocket, a claim at a limit below 1, and a pull
at 3 within the lease, five steps. QM05's hand-back observed it once by hand at seven
steps from the empty start with the joins. `tickets/T46-no-claim-without-records.md`,
still `todo`, adds `limit >= 1` to the claim; after it, by an inference of QM05's
reviews that was not run, no trace at these domains reaches three queued records
within a lease. So the control stays a run by hand and no patch is committed for it
(QM22, design point 3).

### Measured before this ticket

On 2026-12-09, at `quint-spec`'s `1fe682d`, the planning session ran QM22's runs from
the empty start on one arm64 Mac with 18 cores, each run alone with its own port, up to
ten at a time. Seconds are under that load. The patches are design point 1's and
design point 3's; the scratch files are not kept.

| Run | Steps | Result | Seconds |
| --- | --- | --- | --- |
| The patched copy, `HeldSetStableUntilLeaseEnds` alone | 5 | reported at state 5 | 294 |
| The same | 3 | held | 15 |
| The patched copy, each of the 36 properties alone | 4 | every one held | 1656 together, 92 the most |
| The patched copy, each of the 36 properties alone | 5 | reported by `HeldSetStableUntilLeaseEnds`, `effect_ReleaseRequeuesPocket` and `FiredMatchesGuards`; the other 33 held | 456 the most |
| The unchanged model, `HeldSetStableUntilLeaseEnds` alone | 5 | held (measured on 2026-12-08 on the same model, for QM18) | 300 |
| The cap's patched copy, `OldestFirst` alone | 5 | reported at state 5 | 185 |
| The same | 4 | held | 46 |
| The unchanged model, `OldestFirst` alone | 5 | held | 192 |
| The mutants part through the recipe, with the new patch beside the eighteen, on a scratch copy of `quint/` | 5 | passed, 19 runs; the new mutant caught by `HeldSetStableUntilLeaseEnds` in 285 s, each of the eighteen in at most 19 s. Run alone, with nothing else verifying | 540 |
| The narrower patch alone, the fold widened with the guard and the write still given `lease`, through the recipe on a scratch copy | 5 | failed, exit 1: `verify-quint: FAILED: qm23-widened-fold-only: survives: HeldSetStableUntilLeaseEnds held for 5 steps`. Run alone | 315 |

The mutant's counterexample is the trace the Context gives: two publishes into two
pockets, a claim by `c2` at a limit of 1, a claim of the other pocket by `c1` at a limit
of -1, and the release of `c1`'s lease, which requeues the record `c2` still holds. The
second claim holds nothing; after T46 it would claim at a limit of 1, and the trace
keeps its five steps. The cap's counterexample is three publishes into one pocket, a
claim by `c2` at a limit of -1, and a pull at 3 within that lease.

Read these:

- `.scratch/quint-model/README.md`: shared rules 5, 6 and 11, and "Names every ticket
  uses".
- `.scratch/quint-model/QM22-two-lease-mutant.md`: "The fault, and why a narrower one
  changes nothing", "The cap within a lease", and design points 1 and 3. Its runs were
  counted for `pachinko_joined`; this ticket's are the measured ones above.
- Decision 0022 under `docs/decisions/`: "What 'verified' means", "The recipe", the
  note of 2026-12-08, and under "Consequences" the paragraph "It is bounds, not proof".
  Decision 0027, "The Quint model".
- `quint/pachinko.qnt` at the base: `release`, `guard_RequeueUnsettledRecord`,
  `requeueUnsettledRecord`, `freed`, `held_records`, `effect_ReleaseRequeuesPocket`,
  `OutstandingOnlyWhileLeased`, `HeldSetStableUntilLeaseEnds`, `pull`, `OldestFirst`,
  and the instance at the foot.
- `docs/specs/pachinko.allium` at the base: `ReleaseRequeuesPocket`,
  `RequeueUnsettledRecord` and the guarantee `HeldSetStableUntilLeaseEnds`.
- Every patch under `quint/mutants/`, `qm05-batch-exceeds-cap` and
  `qm05-release-leaves-record-held` above all.
- `scripts/verify-quint.sh`, where it reads a patch's header, applies and compares a
  patch and runs a mutant; `quint/verify.txt`; the job `quint-part` in
  `.github/workflows/ci.yml`.
- `.scratch/quint-model/QM17-mutant-shards.md`, "Design proposed", for design point 4.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`quint/mutants/qm23-release-frees-other-leases.patch` is one fault: a release requeues
the held records of every active lease, each in its own pocket, where it requeues only
its own lease's. It names `pachinko_walk` and `HeldSetStableUntilLeaseEnds`. `just
verify-quint-part pachinko_walk.mutants-1of1` reports it caught by that property, with
nineteen mutants, and CI's `quint` job joins 19 mutants. By hand, on patched copies, the
fault is reported at 5 steps and not at 4, and at 4 every property holds on the patched
copy. The narrower patch that only widens the fold survives the recipe: that is the red.

The cap within a lease is shown by a scratch patch that is never committed: reported by
`OldestFirst` at 5 steps and not at 4. Decision 0022 says what the recipe now shows from
the empty start, what the runs by hand showed, and what is still only counted.

### Owns

| Kind | Names |
| --- | --- |
| Rules, invariants, guarantees, definitions | none |
| A mutant | `quint/mutants/qm23-release-frees-other-leases.patch` |
| A control by hand, never committed | `ai_tmp/qm23/cap-within-lease.patch`, the second hunk of `qm05-batch-exceeds-cap` alone |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** that opens
step 4, with step 2's runs in hand, and the hand-back records each ruling. After that
the builder does not reopen them.

1. **The patch, whole.** Recommended, cut against `1fe682d`; step 2 cuts it again
   against the base and says if a byte differs:

   ```diff
   # mutant: a release requeues the held records of every active lease, each in its own pocket, where it requeues only its own lease's
   # instance: pachinko_walk
   # property: HeldSetStableUntilLeaseEnds
   --- a/quint/pachinko.qnt
   +++ b/quint/pachinko.qnt
   @@ -601,10 +601,11 @@
      // lease has ended: one Freed for each record of the held set the lease had
      // in `s`, each answered in the state the chain has reached.
      pure def freed(s: State, ended: State, lease: int): Chain =
   -    held_records(s, s.leases[lease].pocket).fold({ reached: ended, answered: false }, (chain, r) =>
   -      if (guard_RequeueUnsettledRecord(chain.reached, lease, r._2))
   -        { reached: requeueUnsettledRecord(chain.reached, lease, r._2), answered: true }
   -      else chain)
   +    s.leases.indices().filter(l => s.leases[l].status == LeaseActive).fold({ reached: ended, answered: false }, (outer, l) =>
   +      held_records(s, s.leases[l].pocket).fold(outer, (chain, r) =>
   +        if (guard_RequeueUnsettledRecord(chain.reached, l, r._2))
   +          { reached: requeueUnsettledRecord(chain.reached, l, r._2), answered: true }
   +        else chain))

      // ---------------------------------------------------------------------------
      // Steps
   ```

   - The edit is inside `freed` alone, so `guard_RequeueUnsettledRecord` stays as
     `FiredMatchesGuards` reads it and `requeueUnsettledRecord` stays the rule's
     write: the fault is the chain's, not a rule's.
   - The fold reads the active leases and their held records from `s`, the state
     before the release (Context). The argument `lease` is left unread.
   - Alternative: the header names `effect_ReleaseRequeuesPocket`. Measured: at 5
     steps three properties report the patched copy, each run alone,
     `HeldSetStableUntilLeaseEnds`, `effect_ReleaseRequeuesPocket` and
     `FiredMatchesGuards`, and the other 33 hold. No mutant names either of the other
     two today. Naming the effect would shorten the `not mutation-tested:` line by one,
     and give up the guarantee as the property a cross-lease fault is caught by.
2. **Where it is caught, and where it is not.** Measured: reported at 5 steps, the
   bound, and held at 4 and at 3. At 4 every property holds on the patched copy, each
   run alone: no release within four steps has another lease active beside it, and
   with one lease the patch is the unchanged model. So `pachinko_walk`'s bound of 5 has
   no step to spare for this mutant. A ticket that lowered the bound would lose it;
   shared rule 5 says none does.
3. **The cap within a lease stays a control by hand.** Measured: the second hunk of
   `qm05-batch-exceeds-cap` alone is reported by `OldestFirst` at 5 steps and holds at
   4, with the unchanged model holding at 5.
   - Recommended: Verification runs that hunk alone, as
     `ai_tmp/qm23/cap-within-lease.patch`, at 5, where `OldestFirst` must be reported,
     and at 4, where it must hold. No patch is committed for it, because T46 removes
     its trace (Context).
   - Alternative: a second committed patch that holds the hunk alone and names
     `OldestFirst`, with a sentence in T46 on what becomes of it.
4. **The part it lands in, and its time in CI.** The patch names `pachinko_walk`, so it
   lands in `pachinko_walk.mutants-1of1` with the other eighteen. The matrix list does
   not change, `quint/verify.txt` does not change, and the join counts 19 mutants.
   - The eighteen mutants each stop at a counterexample within a few steps, 9 s to
     19 s each on the Mac, and the part ran in 7 min 54 s in CI on `c0655a7` (run
     48409099334), setup included. This mutant's counterexample is at the bound, so
     its run costs about what `HeldSetStableUntilLeaseEnds` alone costs at 5 steps:
     285 s in the recipe on the Mac. At the 1.6 to 2.3 times QM18 measured for CI
     against this Mac, the part comes to about 15.5 to 18.8 minutes: the 7 min 54 s
     measured, plus the new mutant's 285 s at 1.6 to 2.3 times. That is an estimate,
     not a CI run, under QM18's line of 20 minutes and its limit of 30, with little
     head-room.
   - Recommended: the one part stands, and step 8 records the leg's time in CI. The
     estimate is over 15 minutes, so the **Stop** asks whether QM17 lands first
     instead, with the mutants cut into two shards. QM17 is deferred "until the mutants
     outgrow one job"; QM06's mutants will add to this part either way.
   - `HeldSetStableUntilLeaseEnds` is already named by
     `qm05-stale-publish-requeues-held-record`, so the `not mutation-tested:` line does
     not change.
5. **The words.** Decision 0022 changes in two places.
   - The note of 2026-12-08 counts 18 mutants; a line after it, dated, gives 19 and
     names this ticket.
   - "It is bounds, not proof" still speaks of six steps and of joins. Recommended: it
     is rewritten for the model after T45, keeping every run by hand it records as a
     record of the model it ran on. That five steps from the empty start reach two
     active leases, a release beside another active lease and a pull within a lease
     with three records queued, and what this ticket's runs showed of each: the
     mutant caught at 5 and not at 4; the cap within a lease reported at 5 and not
     at 4, by hand, with no patch committed and no gate repeating it. What five steps
     still do not reach is said as counted, not run.
   - `docs/how-to/work-with-the-specs.md` line 58 quotes the whole run's last line with
     18 mutants and 39 runs: 19 and 40. Step 2 lists any other sentence that gives the
     number with `rg -n 'mutant' docs`.

## Claims this ticket checks

| # | Claim | Check |
| --- | --- | --- |
| 12 | Every job of `verify-quint` finishes inside the time QM18 sets for a job, with one more mutant | step 2, the part timed locally; step 8 for CI. Estimated from the probe in the Context, not run in CI |
| F | The new mutant is reported by `HeldSetStableUntilLeaseEnds` at 5 steps and not at 4, and at 4 the patched copy holds for every property, so the patch holds no fault that one lease reaches | step 2 repeats the Context's runs; Verification runs the named property at 5 and 4 and the unchanged model at 5. Measured on 2026-12-09 |
| L | The second hunk of `qm05-batch-exceeds-cap` alone is reported by `OldestFirst` at 5 steps and holds at 4 | step 2 and Verification, by hand. Measured on 2026-12-09 |
| M | The patch applies with `git apply`, the patched model typechecks, and the recipe accepts it: it changes `pachinko` alone and not the property it names | step 2, through the recipe's own checks on a scratch directory |
| N | The narrower patch, the fold widened and the guard and write still given `lease`, survives the recipe | step 4, the red |

A failure of F stops the ticket: the fault is not the one the Goal describes, and the
plan is redone before the **Stop**. A failure of L is reported at the **Stop** and
changes design point 3 only.

## Non-goals

- No change to `quint/pachinko.qnt`, to `quint/verify.txt` or to any earlier patch.
- No committed patch for the cap within a lease, unless the **Stop** rules one.
- No change to `scripts/verify-quint.sh`, to how the recipe is cut into parts, to the
  receipts, to the join or to the CI jobs. If the **Stop** rules that QM17 lands first,
  this ticket waits for it and changes none of its files.
- No second instance and no second start: QM20 and QM21 are closed.
- No change to the Allium, the Rust or the double. T46's change is T46's.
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

`<id>` is `QM23`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm23/plan.md`, with a design lens: step 3, before the
  **Stop** on the design and before any tracked file changes.
- Checkpoint 2, the diff: step 7, before the final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/mutants/qm23-release-frees-other-leases.patch` | new | names `pachinko_walk` and `HeldSetStableUntilLeaseEnds`; its `# mutant:` line says what the fault does |
| `docs/decisions/0022-*.md` | shared, own lines | Decision 0022: the dated line after the note of 2026-12-08, and the paragraph "It is bounds, not proof", as design point 5 has them |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | The quoted last line's counts; any other sentence step 2 lists that gives the number of mutants |
| `.scratch/quint-model/README.md` | shared, own lines | This ticket's row in the index and in "What each ticket delivers" |
| `.scratch/quint-model/QM23-two-lease-mutant-on-walk.md` | ticket | `status:` and the hand-back notes |

## Steps

1. **Worktree and baseline.** Create the worktree on this ticket's branch from the
   series base the maintainer names, and record the base's full commit id as `base`.
   `git ls-files .scratch/quint-model/` must list the README and this ticket. Run
   `just initialize` (network, authorised). Run `just check` on the untouched worktree
   and quote its last line, headed by the commit. Show that nothing listens on
   `localhost:8822`, with the port probe and its positive control from Verification.
   Run `just verify-quint-part pachinko_walk.mutants-1of1 ai_tmp/qm23/receipts.base`
   on the untouched worktree, timed, and quote its lines: that is the baseline for
   claim 12.
2. **Read, probe, and plan.** Read everything under "Read these". No tracked file
   changes in this step.
   - If the model at `base` differs from `1fe682d`'s, say how, and recompute the
     mutant's shortest trace and the cap's from the guards at `base`. If it has two
     instances, or QM06 has landed, **stop** and ask.
   - If the Allium at `base` has `limit >= 1` on `PullClaimsFrontPocket`, T46 has
     landed: run the cap's patch once, report what it prints, and the control leaves
     Verification, recorded under Departures.
   - Cut the patch of design point 1 against the model at `base` under `ai_tmp/qm23/`.
     Copy `quint/` to a scratch directory under `ai_tmp/qm23/`, add the patch to its
     `mutants/`, and run `just verify-quint-part pachinko_walk.mutants-1of1
     ai_tmp/qm23/receipts.probe ai_tmp/qm23/probe` there, timed, which shows claim M
     through the recipe's own checks and times the part (claim 12).
   - Repeat the measured runs of the Context, each with its own port: the new mutant's
     property alone at 5 and at 4; every property alone at 4 on the patched copy; and
     the cap's `OldestFirst` alone at 5 and at 4. Quote each run's result line, exit
     status and seconds. Where one differs from the Context's, the plan says so.
   - List the handbook sentences the change makes false, with `rg -n 'mutant' docs`.

   Write `ai_tmp/qm23/plan.md` with the base's differences, the patch, whole, and why
   it is one fault that only two leases reach, each probe's output, the part's time and
   its CI estimate beside QM18's line, and the sentences of decision 0022 and the
   handbook that change.
3. **Adversarial review** (checkpoint 1: `conformance`, `breakage` and `design`, over
   `ai_tmp/qm23/plan.md` with the probes' output, before any tracked file changes;
   `tickets/CONVENTIONS.md` §14). Questions:
   - Is the new mutant's fault one edit that a legal trace reaches only with two leases
     active? Name a trace with one lease active on which the patched release writes
     something the unchanged one does not.
   - Does the patch ask the guard and write by the record's own pocket, and read the
     active leases and their held records from the state before the release?
   - Is 5 the shortest trace, and could the run at 4 steps hold for a reason other than
     depth?
   - Is the mutant caught for the Allium's reason, by the property it names, and does
     the header's `# mutant:` line say what the patch does?
   - Does the patch change the property it names, a definition that property reads, or
     anything outside `pachinko`?
   - Is the CI estimate for the mutants part sound, and is it under QM18's line?
4. **Stop, then red.** **Stop** for the maintainer's ruling on "Design proposed", with
   the checkpoint's findings and the probes of step 2. Record each ruling. Nothing
   tracked changes before it. If the ruling is that QM17 lands first, this ticket waits
   for it, and step 1's baseline is taken again on the new base.

   Then the red, by hand, port 8822 shown free: cut the narrower patch, the fold widened
   as in design point 1 with the guard and the write still given `lease`, under a
   header of its own naming `pachinko_walk` and `HeldSetStableUntilLeaseEnds`, into a scratch copy of `quint/` whose `mutants/` holds it
   alone, and run that copy's mutants part. The part must fail and name the patch as
   surviving: the widened fold alone is no fault, and the recipe says so (claim N).
   Quote the failing line and the exit status.
5. **Green.** Add `quint/mutants/qm23-release-frees-other-leases.patch`, as ruled. `just
   check-quint` passes. With port 8822 shown free, `just verify-quint-part
   pachinko_walk.mutants-1of1 ai_tmp/qm23/receipts` passes, timed: quote every `caught
   by` line, the new mutant caught by `HeldSetStableUntilLeaseEnds`, and the part's
   last line with 19 runs. The model and the bounds are the base's, so the pass and
   witnesses parts are the base's; CI runs them (step 8).
6. **Words.** Decision 0022 and the handbook sentences step 2 listed, as design point 5
   has them and as the ruling changed it, with the `review-docs` skill. The README's
   rows. Run `just check-docs`.
7. **Adversarial review** (checkpoint 2: `conformance` and `breakage`, over `git diff
   "$base"...HEAD` plus the uncommitted changes, with the output of steps 2, 4 and 5,
   before the final commit; `tickets/CONVENTIONS.md` §14). Questions:
   - Is the new mutant caught for the Allium's reason, by the property it names?
   - Could Verification pass with a patch that changes nothing, or with a server on
     port 8822 the run did not start?
   - Does decision 0022 say what the recipe shows, what the runs by hand showed and
     what is only counted, and nothing more?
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
   the duration of the `pachinko_walk.mutants-1of1` leg beside QM18's line, and the
   join's last line with 19 mutants.

## Acceptance criteria

- `just check-quint` is green, quoted.
- Step 2's probes are quoted with their exit statuses, and each of claims 12, F, L, M
  and N has its outcome recorded.
- Each design point has its ruling recorded, and the commit that adds the patch comes
  after it.
- Step 4's red is quoted: the narrower patch survives its part.
- `just verify-quint-part pachinko_walk.mutants-1of1` is green, quoted, with 19 runs,
  every earlier mutant caught by its property and `qm23-release-frees-other-leases`
  caught by `HeldSetStableUntilLeaseEnds`. No earlier patch differs from the base's by
  a byte, the one path added under `quint/mutants/` is the new patch, and
  `quint/pachinko.qnt` and `quint/verify.txt` are the base's, shown by the comparison
  Verification runs.
- The new mutant is shown by hand at its depth: reported at 5 steps and holding at 4,
  with the unchanged model holding at 5. On the patched copy every property holds at 4.
- The cap within a lease is shown by hand, as Verification says: reported at 5 steps,
  holding at 4. No patch for it is tracked.
- Decision 0022 has the sentences of design point 5 and says of no case that a fault
  shows it where only a count does.
- CI's green run is recorded: the mutants leg's duration beside QM18's line of 20
  minutes, and the join's last line with 19 mutants.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and `git
  status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with `base` set to the
commit step 1 recorded. `set -eu` stops it at the first command that fails. No other
worktree may verify while it runs. It reads `ai_tmp/qm23/cap-within-lease.patch`, which
step 2 cut.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
mkdir -p ai_tmp/qm23
slug=qm23-release-frees-other-leases
property=HeldSetStableUntilLeaseEnds
walk=$(sed -n 's/^pachinko_walk max-steps=//p' quint/verify.txt)
test "$walk" -eq 5

# The patch, its header, and the one instance it names. grep -c exits 1 on a count of 0.
ls "quint/mutants/$slug.patch"
grep -c '^# mutant: a release requeues the held records of every active lease' "quint/mutants/$slug.patch"
grep -Fx '# instance: pachinko_walk' "quint/mutants/$slug.patch"
grep -Fx "# property: $property" "quint/mutants/$slug.patch"
test "$(ls quint/mutants/*.patch | wc -l | tr -d ' ')" -eq 19

# One path is added under quint/mutants, the new patch, and no earlier patch differs
# from the base's; the model and the bounds are the base's.
git diff --name-status "$base" HEAD -- quint/mutants >| ai_tmp/qm23/mutants.diff
cat ai_tmp/qm23/mutants.diff
printf 'A\tquint/mutants/%s.patch\n' "$slug" | cmp - ai_tmp/qm23/mutants.diff
git diff --exit-code "$base" HEAD -- quint/pachinko.qnt quint/verify.txt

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

# The mutants part, timed, and what it named.
rm -rf ai_tmp/qm23/receipts.verify
mkdir ai_tmp/qm23/receipts.verify
start=$(date +%s)
just verify-quint-part pachinko_walk.mutants-1of1 ai_tmp/qm23/receipts.verify >| ai_tmp/qm23/part.log 2>&1
end=$(date +%s)
echo "mutants part: $((end - start)) seconds"
grep -E "^verify-quint: $slug: caught by $property \(" ai_tmp/qm23/part.log
test "$(grep -c -E '^verify-quint: [a-z0-9-]+: caught by ' ai_tmp/qm23/part.log)" -eq 19
grep -E '^verify-quint: .*part pachinko_walk\.mutants-1of1 done in [0-9]+ s: 19 runs' ai_tmp/qm23/part.log
if grep -F 'verify-quint: FAILED' ai_tmp/qm23/part.log; then exit 1; else test "$?" -eq 1; fi

# One property on one file, through one instance, for a number of steps.
one() {
  FORCE_COLOR=0 just quint verify "$1" --main=pachinko_walk --init=init --step=step \
    --max-steps="$2" --verbosity=4 --invariant="$3"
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

# The new mutant: red at its five-step depth, holding one step short, and the
# unchanged model green.
copy="ai_tmp/qm23/$slug.qnt"
patch -o "$copy" -i "quint/mutants/$slug.patch" quint/pachinko.qnt
just quint typecheck "$copy"
port_free
if one "$copy" 5 "$property" >| "ai_tmp/qm23/$slug.red.log" 2>&1; then exit 1; else test "$?" -eq 1; fi
red "ai_tmp/qm23/$slug.red.log" "$property"
port_free
one "$copy" 4 "$property" >| "ai_tmp/qm23/$slug.short.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm23/$slug.short.log"
port_free
# No second fault that one lease reaches: the patched release still requeues its own
# records, which OutstandingOnlyWhileLeased would report, as the header of
# qm05-release-leaves-record-held says.
grep -Fx '# property: OutstandingOnlyWhileLeased' quint/mutants/qm05-release-leaves-record-held.patch
one "$copy" 4 OutstandingOnlyWhileLeased >| "ai_tmp/qm23/$slug.own.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm23/$slug.own.log"
port_free
one quint/pachinko.qnt 5 "$property" >| "ai_tmp/qm23/$slug.green.log" 2>&1
grep -F '[ok] No violation found' "ai_tmp/qm23/$slug.green.log"

# The cap within a lease: ai_tmp/qm23/cap-within-lease.patch is the second hunk of
# qm05-batch-exceeds-cap alone, cut in step 2. Red at 5, holding at 4.
test -s ai_tmp/qm23/cap-within-lease.patch
test "$(grep -c '^@@ ' ai_tmp/qm23/cap-within-lease.patch)" -eq 1
copy=ai_tmp/qm23/cap-within-lease.qnt
patch -o "$copy" -i ai_tmp/qm23/cap-within-lease.patch quint/pachinko.qnt
just quint typecheck "$copy"
port_free
if one "$copy" 5 OldestFirst >| ai_tmp/qm23/cap.red.log 2>&1; then exit 1; else test "$?" -eq 1; fi
red ai_tmp/qm23/cap.red.log OldestFirst
port_free
one "$copy" 4 OldestFirst >| ai_tmp/qm23/cap.short.log 2>&1
grep -F '[ok] No violation found' ai_tmp/qm23/cap.short.log
port_free

just check
status=$(git status --short)
test -z "$status"
```

The red tests are the two runs on patched copies at 5 steps. Each patched copy
typechecks first, so its failure is not a type error. A violation line alone is not
enough, since the CLI prints it for a deadlock too; `red` asks for the counterexample
line, no deadlock line, and the reporter's own line for the property, two spaces, the
cross mark U+274C, a space and the name, with no other cross-mark line. The search for
the deadlock line passes by printing nothing, and the search before it, over the same
log, is its positive control. The green tests are the same commands one step short and
on the unchanged model. Step 4 holds the red for the recipe: the narrower patch
surviving its part. `git diff --exit-code` over the model and the bounds is silent when
it passes, and the `--name-status` before it, which must print its one line, is its
positive control. The listener's `lsof` line is the positive control for the silent
`port_free` probes. `git status --short` is silent on a clean tree; `git rev-parse
HEAD` and step 8's commit show there was a tree to read.

The run of `OutstandingOnlyWhileLeased` on the patched copy is green only: it shows that
the patched release still requeues its own records. Its positive control is the header
of `qm05-release-leaves-record-held`, which names that property for a release that
leaves them held. Step 2's run of every property at 4 steps is the wider form of it.

The recipe's lines are as `scripts/verify-quint.sh` printed them at `1fe682d`. `patch
-o` is QM05's way to cut a copy by hand and not the recipe's, which uses `git apply`;
claim M is the recipe's own check. On the Mac the Context measured on, the script
takes about 25 minutes, 9 of them the mutants part. Its lines were written from the
runs of the Context and have not been run as one script.

## Hand-back notes

Managed and gated in one session; a remote Gemini agent (`gemini-4-neon-high`) built it.
The raw files named here are under the gitignored `ai_tmp/qm23/` and
`ai_tmp/review/QM23-<n>/` and are not tracked.

### Base and branch

The worktree started from `quint-spec` at `f9655532c86f47209eb876d6725dc285e395dec5`. T47
merged during checkpoint 1, before any commit here, so the branch was fast-forwarded and
`base` is `5d4b9fb69e9b2b3c9f6cf9b88eaefbe0b44fa915`. The model, the
mutants and the two `verify-quint` scripts are final at
`9c64f1f4e652c3e3c91a36f4ae578450a40cfea8`; only gate 21 and its tests changed after it.
Against `1fe682d` the base has 11 rules, 44 properties, 11 witnesses, 28 mutants, 22 pass
shards and T46's `limit >= 1`. `freed`, `held_records`, `RequeueUnsettledRecord`'s guard and
write and `HeldSetStableUntilLeaseEnds` did not change, so design point 1's patch was cut
with another hunk header alone.

After the pull request was opened, `quint-spec` moved to
`9fd59fc2ea0d539300681f47bf717619d8dc1d7a`, with T56 (PR 97), T52 (PR 104), T36 (PR 105)
and the T47 follow-up (PR 101). The builder merged it in
`7cb143e58cd34a4938ee085188440ad0473fe72a` ("The closing merge"). The model and the other
mutants are the base's there, and the new patch applies to it unchanged. The model now
has 47 properties and 33 mutants.

### Baseline

At `5d4b9fb`, untouched: `just check` exit 0, `All checks passed and the worktree is
unchanged.` At `f965553`, untouched: `just verify-quint-part pachinko_walk.mutants-1of1`
exit 0, 28 mutants caught in 418 s; on a copy with the new patch, 29 in 703 s, the new one
in 280 s.

### Claims

| # | Outcome |
| --- | --- |
| 12 | Failed as the ticket had it, and ruled on. One job of 29 was estimated at 25.3, 20.6 and 21.3 minutes from three CI runs (28 mutants in 1028, 582 and 766 s with setup). With 4 shards every job is under 20 minutes ("In CI"), and again after the closing merge, at 33 mutants |
| F | Held. Reported at 5 steps, held at 4, and at 4 all 44 properties hold on the patched copy. `FiredMatchesGuards` no longer reports the fault at 5: T46 took the claim that held nothing. `effect_ReleaseRequeuesPocket` still does |
| L | Changed by T46, as step 2 foresaw. The hunk alone holds at 5 steps: a pocket has three keys, a claim holds one at least, and the cap is 2, so no depth shows it. With `max_pull_batch` cut to 1 on a scratch copy it is reported at 5, holds at 4, and the copy without the hunk holds at 5 |
| M | Held, through the recipe |
| N | Held: `qm23-widened-fold-only: survives: HeldSetStableUntilLeaseEnds held for 5 steps`, exit 1 |

Step 2's probes, each property alone on a free port of its own:

```text
== HEAD 5d4b9fb69e9b2b3c9f6cf9b88eaefbe0b44fa915
just check exit=0: All checks passed and the worktree is unchanged.
ai_tmp/qm23/cap1-unchanged.qnt:1
ai_tmp/qm23/cap1-patched.qnt:1
new5 steps=5 HeldSetStableUntilLeaseEnds exit=1 345s [violation] Found an issue (342066ms). error: found a counterexample [State 5: Checking 1 state invariants]
new4 steps=4 HeldSetStableUntilLeaseEnds exit=0 37s [ok] No violation found (34826ms). [State 4: Checking 1 state invariants]
green5 steps=5 HeldSetStableUntilLeaseEnds exit=0 302s [ok] No violation found (299700ms). [State 5: Checking 1 state invariants]
cap5 steps=5 OldestFirst exit=0 106s [ok] No violation found (103250ms). [State 5: Checking 1 state invariants]
cap1-patched-5 steps=5 OldestFirst exit=1 140s [violation] Found an issue (136879ms). error: found a counterexample [State 5: Checking 1 state invariants]
cap1-patched-4 steps=4 OldestFirst exit=0 23s [ok] No violation found (20989ms). [State 4: Checking 1 state invariants]
cap1-unchanged-5 steps=5 OldestFirst exit=0 135s [ok] No violation found (128481ms). [State 5: Checking 1 state invariants]
```

Every property alone at 4 steps on the patched copy: 44 of 44 held, 18 to 41 s
each. 43 were checked in every state to state 4; `PullBatchPositive` reads a constant and no
state, so Apalache checked it once, at state 0.

### Design rulings

The maintainer ruled on 2026-12-12 in three dialogs, the first before checkpoint 1, and on
2026-12-15 at Stop 2, after T56 and T52 merged ("The closing merge"). Every ruling but the
first was the recommended answer.

| Point | Ruling |
| --- | --- |
| 4, CI time | QM17 is folded into this ticket: one branch, one pull request. Against the recommendation, which was QM17 first |
| 1, the property | `HeldSetStableUntilLeaseEnds`, as recommended |
| QM17, the count | `pachinko_walk mutant-shards=4` |
| QM17, its other points | as recommended there: a part checks its own shard's patches, the whole run goes shard by shard, no line means one part |
| 3, the cap | The hand run at a cap of 1 is recorded in decision 0022. No patch and no follow-up ticket |
| The stale digest (checkpoint 1) | Fixed here: inputs hashed before they are read and again before a receipt. An edit made and undone during a run stays accepted |
| The helper's tests | Committed under `scripts/tests/` and run by gate 21 |
| The CI run | A dispatch on this branch, and its receipts for the join's controls |
| QM17's record | `done`, built here |
| Stop 2 (2026-12-15), the count | `pachinko_walk mutant-shards=4` with 33 mutants, kept over T56's 3 |
| Stop 2, the runner | Option A: T56's runner kept, with `--slugs` and the join's check of the positional cut; R5's input rechecks and R6's helper tests in gate 21 ported onto it, the tests rewritten to its interface, and gate 21's discovery narrowed so it does not rerun T56's `test_ci_quint_exempt.py` |

### Checkpoint 1: the plan

Codex Sol (`gpt-6.2-sol`), lenses `conformance`, `breakage` and `design`, each exit 0, over
`ai_tmp/qm23/plan.md`. Triage inline (size S), none rejected:
`ai_tmp/review/QM23-1/verdicts.md`. No finding against the patch. The plan gained a full set
of receipts for the join's controls, the sibling of a broken patch, the swap of two shards of
equal size, the count of the requested instance, and the digest fix. Neon
(`gemini-4-neon-high`) gave the maintainer a second read of the open points.

### Checkpoint 2: the diff

Codex Sol, `conformance` and `breakage`, then one round over the fixes, each exit 0. Triage
inline, none rejected: `ai_tmp/review/QM23-2/verdicts.md`. Round 1 led to hashing every input
before its first read, a second listing of `mutants/`, a gate that refuses skipped tests, and
tests that check which copy, instance and bound each run got. Round 2 found that the join no
longer saw an edit made while it ran, and cases lost when the tests were rewritten; both are
fixed, and the builder reports each new test red before its fix. §14 allows two rounds, so the fixes of round 2
(`88842c0` to `9c64f1f`) were read by the manager and not by Sol.

A last read of `origin/quint-spec...3573126` with Claude Code's `code-review` covered them
and found two faults, both in gate 21 and both reproduced and fixed by the manager. With
`TMPDIR` inside a Git worktree, 4 of the 21 tests failed and the gate blamed the tests; it
now names the directory and stops. With a directory named `m` above the temporary
directory, the tests' fake took an unpatched run for a mutant's and 2 failed; it now knows
the runner's own layout alone, and the join test runs under such a directory, red with the
old fake. No reviewer has read these two fixes. `just verify-quint` reads neither file, so
the runs below stand.

### Time budget

| Part, on one arm64 Mac | At `9c64f1f`, 29 mutants (s) | At `7cb143e`, 33 mutants (s) |
| --- | --- | --- |
| `pachinko_walk.mutants-1of4` | 120 | 150 |
| `pachinko_walk.mutants-2of4` | 100 | 250 |
| `pachinko_walk.mutants-3of4` | 396 | 631 |
| `pachinko_walk.mutants-4of4` | 116 | 156 |

At `7cb143e` the new mutant alone took 445 s of `mutants-3of4`'s 631 s, against 304 s at
`9c64f1f`. On the same merged model it took 361 s to 520 s from run to run here, so the
machine's load counts for as much as T52's model.

`just check` takes 64 to 67 s here, about 20 of it the new helper tests.

### In CI

Run `https://github.com/BiscuitBin/pachinko/actions/runs/49068013076`, dispatched on the
branch, tested `9c64f1f4e652c3e3c91a36f4ae578450a40cfea8`: green. The
slowest job was `mutants-3of4`, which holds the new mutant, at 845 s (14.1 minutes); the
other mutants jobs took 254, 273 and 176 s, and the slowest pass job 841 s. An earlier run
at `88842c0` gave 998 s for `mutants-3of4`. All are under decision 0022's 20 minutes. No CI
run before the closing merge covers the later change to gate 21. The join's last line:

```text
verify-quint: quint: verified in 9065 s: 1 instance, 44 properties, 11 witnesses, 29 mutants, 84 runs, 27 receipts
```

After the closing merge, the pull request's run
`https://github.com/BiscuitBin/pachinko/actions/runs/49683880142` tested
`7cb143e58cd34a4938ee085188440ad0473fe72a`: green, all 37 jobs. The mutants jobs took 290,
266, 855 (`mutants-3of4`, 14.3 minutes) and 346 s; the slowest job was `pass-17of22` at
897 s (15.0 minutes). Every job is under decision 0022's 20 minutes. The join's last line:

```text
verify-quint: quint: verified in 10112 s: 1 instance, 47 properties, 11 witnesses, 33 mutants, 88 runs, 27 receipts
```

### Departures

1. QM17's work was built in this branch, so `quint/verify.txt`, the two scripts, `ci.yml`, the
   `Justfile`, `scripts/check-quint.sh`, `scripts/tests/`, six handbook pages and decision 0022 changed,
   against this ticket's Non-goals and Files touched. T56 then landed QM17's design on
   `quint-spec` first, with 3 shards. At the closing merge, T56's runner was kept (R11),
   so what this branch adds to `quint-spec` is the patch, the count of 4, R5's
   rechecks, R6's helper tests and gate 21's refusal of a `TMPDIR` inside a worktree.
2. The cap control left Verification (claim L).
3. Two skills, `fix-quality` and `spec-change`, gained a clause each on gate 21's tests. No
   ruling named them; their sentences on the gate were incomplete without it.
4. Verification ran as `ai_tmp/qm23/verify.sh`: this ticket's script and QM17's, recounted
   for 29 mutants in 4 shards, and for 33 after the closing merge. The scripts printed in both tickets hold the old counts and
   fail on this branch.
5. The join's controls ran on the receipts CI made, not on 27 parts run here.
6. The builder ran no Quint and no `just`; every quoted run is the manager's.

### Handed back

Sentences of `todo` tickets this change makes false, not edited, as numbered at
`7cb143e`: T67 lines 169 to 172 (T56 set three mutant shards and this change four); T68
lines 29 to 53 (gate 21 also runs the helper's tests); QM10 lines 299 to 301; QM13 line
604. T56 and T52, named here before the closing merge, are `done`. Checkpoint 1 also found three lines missing from the model's "Not yet
modelled": a lease named by its index and an out-of-range publish answered with `NoAnswer`,
both T52's, and a payload that always differs between ranks.

### The closing merge

T52 and T56 merged into `quint-spec` while the pull request was open, and T56 had built
QM17's design with 3 shards, so the pull request conflicted in 13 files. Stop 2 put two questions to the maintainer, with a page of the
two runners side by side and Neon's (`gemini-4-neon-high`) read. Both answers were the
recommended ones (Design rulings):

- **The count.** 4. Measured on a scratch copy of the merged model, the shard holding the
  new mutant took 545 s at 3 shards, 493 s at 4 and 557 s at 5 (the mutant alone: 333,
  361 and 454 s). Neon recommended 5.
- **The runner.** T56's, with R5 and R6 ported onto it. Neon agreed. It also said that
  QM23's join accepted swapped shards. That was too strong: QM23's join refused a receipt
  from the wrong shard, and lacked only T56's second check, that each shard holds
  exactly the positional cut.

The builder merged in `7cb143e`. It reported each new test red before its fix, eight in
all: four `--slugs` refusals, the positional-cut mismatch, a foreign slug, gate 21
excluding `test_ci_quint_exempt.py`, and a bad module name. The ticket's hand-back was
left to the manager. At `7cb143e`, `just check` passed; the static, parts, join and hand
stages of `ai_tmp/qm23/verify.sh` passed, and no local whole run finished ("Verification");
and CI passed ("In CI"). PR 103 merged at `7cb143e` into `quint-spec` as
`5b9d347f98941caecc342d8dac4cca30417f75f9`. These notes on the closing merge followed it
in a pull request of their own.

### The gate

At `7cb143e58cd34a4938ee085188440ad0473fe72a`, the merge PR 103 landed, `just check` exit 0
and `git status --short` empty, as at `b7e0d06` before it. The commit that records these
notes changes this file alone, and was gated the same way before it was pushed:

```text
All checks passed and the worktree is unchanged.
```

### Verification

Before the closing merge, each stage of `ai_tmp/qm23/verify.sh` exit 0. The stages that run or join a `verify` ran
at `9c64f1f4e652c3e3c91a36f4ae578450a40cfea8`. What they read is the same at
`b7e0d0675a20d57566b0cb9be0cd55fb507e3853`:
`git diff --stat 9c64f1f b7e0d06 -- quint scripts/verify-quint.sh
scripts/verify-quint-model.py .github/workflows/ci.yml Justfile` prints nothing.

After the closing merge the stages ran again, at
`7cb143e58cd34a4938ee085188440ad0473fe72a`, recounted for 33 mutants and 47 properties;
each exit 0 but the whole run's. The statics and QM17's controls that need no `verify`:

```text
7cb143e58cd34a4938ee085188440ad0473fe72a
1
# instance: pachinko_walk
# property: HeldSetStableUntilLeaseEnds
A quint/mutants/qm23-release-frees-other-leases.patch
-pachinko_walk mutant-shards=3
+pachinko_walk mutant-shards=4
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
check-quint: 21 helper test(s) passed
count-zero: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/c0/verify.txt line 43 gives pachinko_walk a count of 0 mutant shards: 'pachinko_walk mutant-shards=0'
count-twice: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/c2/verify.txt line 44 gives pachinko_walk a second count of mutant shards: 'pachinko_walk mutant-shards=3'
count-none: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/cn/verify.txt line 44 names pachinko_none, which the model does not have
count-thirty-four: exit 1
verify-quint: FAILED: 34 is more shards than the 33 patches in ai_tmp/qm23/verify/controls/c34/mutants (for pachinko_walk in ai_tmp/qm23/verify/controls/c34/verify.txt)
module pachinko_scratch {
count-no-patch: exit 1
verify-quint: FAILED: 1 is more shards than the 0 patches for pachinko_scratch (in ai_tmp/qm23/verify/controls/cs/verify.txt)
part-5of4: exit 1
verify-quint: FAILED: pachinko_walk.mutants-5of4 is not a part of quint
part-1of3: exit 1
verify-quint: FAILED: pachinko_walk.mutants-1of3 is not a part of quint
part-1of1: exit 1
verify-quint: FAILED: pachinko_walk.mutants-1of1 is not a part of quint
broken-1: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/broken/mutants/qm03-claim-ignores-held-lease.patch does not apply
verify-quint: FAILED: ai_tmp/qm23/verify/controls/broken/mutants/qm03-claim-ignores-held-lease.patch does not apply
broken-whole: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/broken/mutants/qm03-claim-ignores-held-lease.patch does not apply
header-1: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
header-2: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
header-3: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
header-4: exit 1
verify-quint: FAILED: ai_tmp/qm23/verify/controls/header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
stage static: green
```

The four mutants parts, the new mutant's line, and the sibling of a broken patch's shard
(33 mutants caught):

```text
7cb143e58cd34a4938ee085188440ad0473fe72a
pachinko_walk.mutants-1of4: exit 0 150 s
verify-quint: quint: part pachinko_walk.mutants-1of4 done in 150 s: 9 runs; a receipt, not a verdict
pachinko_walk.mutants-2of4: exit 0 250 s
verify-quint: quint: part pachinko_walk.mutants-2of4 done in 250 s: 8 runs; a receipt, not a verdict
pachinko_walk.mutants-3of4: exit 0 631 s
verify-quint: quint: part pachinko_walk.mutants-3of4 done in 631 s: 8 runs; a receipt, not a verdict
verify-quint: qm23-release-frees-other-leases: caught by HeldSetStableUntilLeaseEnds (445 s, port 61697)
pachinko_walk.mutants-4of4: exit 0 156 s
verify-quint: quint: part pachinko_walk.mutants-4of4 done in 156 s: 8 runs; a receipt, not a verdict
broken-2: exit 0
stage parts: green
```

The join over the 27 receipts of CI run `49683880142`, and its controls:

```text
7cb143e58cd34a4938ee085188440ad0473fe72a
join: exit 0
verify-quint: quint: verified in 10112 s: 1 instance, 47 properties, 11 witnesses, 33 mutants, 88 runs, 27 receipts
no-pass: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-22of22
no-mutants: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.mutants-3of4
twice: exit 1
verify-quint: FAILED: two receipts for mutant qm23-release-frees-other-leases: ai_tmp/qm23/verify/controls/twice/pachinko_walk.mutants-2of4.receipt and ai_tmp/qm23/verify/controls/twice/pachinko_walk.mutants-3of4.receipt
other: exit 1
verify-quint: FAILED: qm23-release-frees-other-leases (in ai_tmp/qm23/verify/controls/other/pachinko_walk.mutants-3of4.receipt) was made on another patch (got pachinko_walk HeldSetStableUntilLeaseEnds 0000000000000000000000000000000000000000000000000000000000000000, expected pachinko_walk HeldSetStableUntilLeaseEnds f2441304c3640aeb445b6908bf5d5f5f4a6b5ea6412d5faf5f0fb1dec53baaa0)
dropped: exit 1
verify-quint: FAILED: qm23-release-frees-other-leases (in ai_tmp/qm23/verify/controls/dropped/pachinko_walk.mutants-3of4.receipt) is not a patch of ai_tmp/qm23/verify/controls/qd
swapped: exit 1
verify-quint: FAILED: under pachinko_walk.mutants-3of4 (in ai_tmp/qm23/verify/controls/swapped/pachinko_walk.mutants-2of4.receipt), qm03-claim-leaves-pocket-queued belongs to another part
stage join: green
```

No local whole run finished at `7cb143e`. Two failed before a verdict, at the 21st and the
31st mutant of 33, each after every pass and witness run, each because the Apalache server Quint launched could not bind
the port the runner picked (Open points). Both failures came before any receipt or verdict,
as the runner intends. The 31st mutant came after the new one, which was caught again:

```text
verify-quint: qm23-release-frees-other-leases: caught by HeldSetStableUntilLeaseEnds (505 s, port 60901)
verify-quint: FAILED: qm05-empty-batch-not-answered: did not start: the Apalache server Quint launched on localhost:63698 could not bind
```

PR 103 merged during a third attempt. The maintainer ruled to stop it and run the hand
runs only. CI's join over the same commit, quoted under "In CI", stands for the whole
run.

By hand, at `7cb143e` (`own` as before the merge):

```text
red steps=5 HeldSetStableUntilLeaseEnds exit=1 520s [violation] Found an issue (517116ms). error: found a counterexample [State 5: Checking 1 state invariants]
short steps=4 HeldSetStableUntilLeaseEnds exit=0 58s [ok] No violation found (54648ms). [State 4: Checking 1 state invariants]
own steps=4 OutstandingOnlyWhileLeased exit=0 37s [ok] No violation found (33291ms). [State 4: Checking 1 state invariants]
green steps=5 HeldSetStableUntilLeaseEnds exit=0 350s [ok] No violation found (346929ms). [State 5: Checking 1 state invariants]
```

At `7cb143e`, on T52's model, the new mutant is still reported at 5 steps and holds at 4,
and the unchanged model holds at 5.

The quotes that follow are from before the closing merge.

At `b7e0d0675a20d57566b0cb9be0cd55fb507e3853`, the statics and QM17's controls that need no
`verify`:

```text
b7e0d0675a20d57566b0cb9be0cd55fb507e3853
1
# instance: pachinko_walk
# property: HeldSetStableUntilLeaseEnds
A quint/mutants/qm23-release-frees-other-leases.patch
+pachinko_walk mutant-shards=4
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
check-quint: 21 helper test(s) passed
count-zero: exit 1
verify-quint: FAILED: c0/verify.txt line 40 gives pachinko_walk a count of 0 mutant shards: 'pachinko_walk mutant-shards=0'
count-twice: exit 1
verify-quint: FAILED: c2/verify.txt line 41 gives pachinko_walk a second count of mutant shards: 'pachinko_walk mutant-shards=3'
count-none: exit 1
verify-quint: FAILED: cn/verify.txt line 41 names pachinko_none, which the model does not have
count-thirty: exit 1
verify-quint: FAILED: 30 is more shards than the 29 names in verify-quint.eQ6waG/mcut/pachinko_walk.slugs
module pachinko_scratch {
count-no-patch: exit 1
verify-quint: FAILED: 1 is more shards than the 0 patches naming pachinko_scratch
part-5of4: exit 1
verify-quint: FAILED: pachinko_walk.mutants-5of4 is not a part of quint
part-1of3: exit 1
verify-quint: FAILED: pachinko_walk.mutants-1of3 is not a part of quint
part-1of1: exit 1
verify-quint: FAILED: pachinko_walk.mutants-1of1 is not a part of quint
broken-1: exit 1
verify-quint: FAILED: broken/mutants/qm03-claim-ignores-held-lease.patch does not apply
verify-quint: FAILED: broken/mutants/qm03-claim-ignores-held-lease.patch does not apply
broken-whole: exit 1
verify-quint: FAILED: broken/mutants/qm03-claim-ignores-held-lease.patch does not apply
header-1: exit 1
verify-quint: FAILED: header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
header-2: exit 1
verify-quint: FAILED: header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
header-3: exit 1
verify-quint: FAILED: header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
header-4: exit 1
verify-quint: FAILED: header/mutants/qm03-claim-ignores-held-lease.patch: header line 1 is of a kind this recipe does not know, 'colour': '# colour: red'
stage static: green
```

At the same commit, `just check-quint` with `TMPDIR` in this worktree (exit 1), then with
`TMPDIR` under a directory named `m` (exit 0):

```text
check-quint: the temporary directory <worktree>/ai_tmp/tmpdir-probe is inside a Git worktree, where the helper tests cannot run; set TMPDIR to a directory outside any worktree
check-quint: 21 helper test(s) passed
```

At `9c64f1f`, the four mutants parts, the new mutant's line, and the sibling of a broken
patch's shard:

```text
pachinko_walk.mutants-1of4: exit 0 120 s
verify-quint: quint: part pachinko_walk.mutants-1of4 done in 120 s: 8 runs; a receipt, not a verdict
pachinko_walk.mutants-2of4: exit 0 100 s
verify-quint: quint: part pachinko_walk.mutants-2of4 done in 100 s: 7 runs; a receipt, not a verdict
pachinko_walk.mutants-3of4: exit 0 396 s
verify-quint: quint: part pachinko_walk.mutants-3of4 done in 396 s: 7 runs; a receipt, not a verdict
pachinko_walk.mutants-4of4: exit 0 116 s
verify-quint: quint: part pachinko_walk.mutants-4of4 done in 116 s: 7 runs; a receipt, not a verdict
broken-2: exit 0
verify-quint: qm23-release-frees-other-leases: caught by HeldSetStableUntilLeaseEnds (304 s)
```

At `9c64f1f`, by hand (`own` is `OutstandingOnlyWhileLeased`, whose positive control is the
header of `qm05-release-leaves-record-held`):

```text
red steps=5 HeldSetStableUntilLeaseEnds exit=1 289s [violation] Found an issue (286372ms). error: found a counterexample [State 5: Checking 1 state invariants]
short steps=4 HeldSetStableUntilLeaseEnds exit=0 32s [ok] No violation found (30439ms). [State 4: Checking 1 state invariants]
own steps=4 OutstandingOnlyWhileLeased exit=0 22s [ok] No violation found (20067ms). [State 4: Checking 1 state invariants]
green steps=5 HeldSetStableUntilLeaseEnds exit=0 245s [ok] No violation found (242385ms). [State 5: Checking 1 state invariants]
```

The whole run, at `9c64f1f`:

```text
verify-quint: quint: verified in 4411 s: 1 instance, 44 properties, 11 witnesses, 29 mutants, 63 runs, 1 receipt
```

The join over CI's 27 receipts, and its controls, at `9c64f1f`:

```text
9c64f1f4e652c3e3c91a36f4ae578450a40cfea8
join: exit 0
verify-quint: quint: verified in 9065 s: 1 instance, 44 properties, 11 witnesses, 29 mutants, 84 runs, 27 receipts
no-pass: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-22of22
no-mutants: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.mutants-3of4
twice: exit 1
verify-quint: FAILED: two receipts for mutant qm23-release-frees-other-leases: twice/pachinko_walk.mutants-2of4.receipt and twice/pachinko_walk.mutants-3of4.receipt
other: exit 1
verify-quint: FAILED: qm23-release-frees-other-leases (in other/pachinko_walk.mutants-3of4.receipt) was made on another patch (got pachinko_walk HeldSetStableUntilLeaseEnds 0000000000000000000000000000000000000000000000000000000000000000, expected pachinko_walk HeldSetStableUntilLeaseEnds f2441304c3640aeb445b6908bf5d5f5f4a6b5ea6412d5faf5f0fb1dec53baaa0)
dropped: exit 1
verify-quint: FAILED: qm23-release-frees-other-leases (in dropped/pachinko_walk.mutants-3of4.receipt) is not a patch of qd
swapped: exit 1
verify-quint: FAILED: under pachinko_walk.mutants-3of4 (in swapped/pachinko_walk.mutants-2of4.receipt), qm03-claim-leaves-pocket-queued belongs to another part
stage join: green
```

## Open points

The ticket's four, with what became of each, and two new:

- **Which property the patch names.** Ruled: `HeldSetStableUntilLeaseEnds` (Design
  rulings). `effect_ReleaseRequeuesPocket` reports the same step and is named by no
  mutant; `FiredMatchesGuards` no longer reports it (claim F).
- **The mutants part's time.** Ruled: QM17 is folded in, with four shards (Design rulings).
  T56 landed QM17 first with three; Stop 2 kept four (R10).
- **T46 and the cap control.** T46 landed and took the control's trace, as foreseen (claim
  L). Ruled: the hand run at a cap of 1 is recorded, with no patch and no follow-up ticket.
- **A second consumer claiming a released pocket.** Four steps from the empty start: a
  publish, a claim, a release, a claim by another consumer. No fault found for QM22 or
  this ticket shows only there. It stays counted, and decision 0022 says so.
- **What round 2 left.** The runner hashes itself after it has started, and a patch added in
  the moment between the last listing and the receipt is not seen. T67 edits the same
  scripts and could close both by running from private copies.
- **A port taken between pick and bind.** Twice on 2026-12-15, at `7cb143e`, a local whole
  run failed with `did not start: the Apalache server Quint launched on localhost:<P>
  could not bind`, at the 21st and the 31st mutant of 33. The server's own line was
  `Failed to bind to address 0.0.0.0/0.0.0.0:<P>: Address already in use`. Read from
  `scripts/verify-quint.sh`: `pick` binds `127.0.0.1` port 0, prints the port and closes
  the socket, and Quint's server later binds the port on `0.0.0.0`. So another process
  can take the port in between, and a pick on `127.0.0.1` does not test the address
  the server binds. Which process took it is not known. The runner failed closed, with
  no receipt and no verdict. This branch did not change the port code. T67 edits the
  same scripts and could hold the port until the server binds, or retry the pick.
