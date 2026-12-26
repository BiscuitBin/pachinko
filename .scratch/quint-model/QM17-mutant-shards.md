---
id: QM17
title: "Mutants as parts, in shards"
status: done
depends_on: [QM16]
parallel_with: []
branch: ticket/qm17-mutant-shards
estimated_size: S
---

# QM17: Mutants as parts, in shards

## Context

**Completed in T56 (2026-12-12).** Under T56 Stop 1 and Stop 2 (`tickets/T56-ci-run-what-changed.md`),
the maintainer ruled to implement this design inside T56 with `pachinko_walk mutant-shards=3`
(26 legs and 26 receipts in CI, 10/9/9 patches across the 28 mutants). See T56's hand-back
notes for the rulings, implementation, verification controls and review record. On
2026-12-15, [QM23](QM23-two-lease-mutant-on-walk.md) kept `pachinko_walk mutant-shards=4`
(R10, 27 legs and 27 receipts) and added input digest rechecks and gate 21's helper tests
(R11).

**Deferred (2026-12-08).** The maintainer deferred this ticket: the 18 mutants fit one CI
job, so QM18 runs them as one part. Pick it up when that job passes 20 minutes. Its counts
are of an older model and need a recount. QM18 will have landed by then, so this ticket
also edits the matrix of `quint-part` in `.github/workflows/ci.yml`, in the same change as
the `mutant-shards` line: the join is red until the two agree.

`just verify-quint` runs `scripts/verify-quint.sh`, which verifies
`quint/pachinko.qnt`: the static checks, then for each instance the canary run, the
pass over every property and one run per witness, then one run per mutant, each mutant
on a copy of the model its patch changed (`scripts/verify-quint.sh` lines 7 to 18 and
606 to 850). QM03 built it. The line numbers in this ticket are of `0774928`, QM04's
tip, before QM14 to QM16 changed the two scripts; find each sentence with `rg` at the
base.

On 2026-12-03 the maintainer ruled that the recipe is split across CI jobs, the pass
by property with nothing left out, with the witnesses and the mutants in jobs of their
own, and that QM05 does not merge before it. The maintainer's note of the same day
applies to every ticket of the split: "make sure, that we are not losing fidelity or
safety" and "where we are not violating our intent, missing our goals, faster is
generally better". The maintainer cut the work into six tickets:

| Ticket | What it lands |
| --- | --- |
| QM14 | A server that could not bind is reported as `did not start` |
| QM15 | The pass runs as shards the helper cuts, inside one process: the `pass-shards=<n>` line of `quint/verify.txt`, the partition guard, and the count check of each shard's run |
| QM16 | A part of the recipe can run in a process of its own and writes a receipt, and the join reads the receipts: `just verify-quint-part` and `just verify-quint-join`. The parts are the pass shards, the witnesses, and the mutants of an instance as one part |
| QM17 | This ticket: the mutants' one part cut into shards |
| QM18 | CI: one job per part, and the job `quint` becomes the join |
| QM19 | QM05's shard counts, sized from measured times, and QM05 rebased onto the sharded recipe |

This ticket builds on QM16 and changes no CI file: until QM18, CI's `quint` job still
runs the whole recipe, `just verify-quint`, in one job. After QM16 every run of the
recipe belongs to a part: the pass shards, each with the whole canary before it, the
witnesses, and the mutants of each instance as one part, `<instance>.mutants-1of1`,
which holds and checks every patch of the instance. The six parts of the base run by
hand, and then the join, give the whole run's verdict, in 27 runs and 6 receipts.

The line between the two tickets is the count. QM16 owns the mutants' part, its
receipt, its name and what the join asks of a `mutant` line. This ticket owns the
`mutant-shards=<n>` line of `quint/verify.txt`, the cut of an instance's sorted slugs
into that many parts, the patch checks of one shard, and the controls that two
mutants receipts make possible.

Why the mutants are cut and not left as one part: they grow with every ticket of the
series. The figures, each of one arm64 Mac unless it says CI:

| What | Figure | Kind, and where it is recorded |
| --- | --- | --- |
| The base's model (QM04's tip, `0774928`): the whole recipe, before QM15 | 280 s: 28 properties, 9 witnesses, 10 mutants, 21 runs | measured; QM05's hand-back, Baseline |
| QM05's model (`5aba6f6`): the nineteen mutants, each in the recipe's own run | 263 s together | the nineteen `caught by` lines are measured (QM05's hand-back, "Verification"); the sum was made for this ticket. A draft of that model gave 269 s, each mutant alone (measured on 2026-12-02 or 2026-12-03 by QM05's builder; not on file) |
| The same nineteen in two shards by this ticket's rule | 145 s and 118 s | computed from those nineteen measured times; no shard was run on its own |
| The same nineteen in one CI job | 5.7 to 12.7 minutes | estimate: 263 s times 1.2 and 2.1, the recipe's two ratios of CI to that machine in QM04's two CI runs, and times 2.5, the pass's own ratio in the slower run, plus 29 s and 102 s of checkout, setup and installs, the least and the most measured (QM04's hand-back, "In CI"); no CI run of that model exists |

QM05's hand-back is in `.scratch/quint-model/QM05-pull-and-held-set.md` on QM05's
branch, pull request 65, which the base does not hold; its figures are restated here
so that this ticket stands without it.

QM06 and the tickets after it add mutants to the same list. Later tickets add to this
one, and the builder does not build ahead of them: QM18 runs one part per CI job and
turns `quint` into the join, and QM19 sets the counts QM05 needs.

Read these:

- `.scratch/quint-model/README.md`: rulings 2 and 4; "Names every ticket uses"; "Claims
  the tickets check", rows 7, 8, 10 and 12; shared rules 5, 6, 10, 11 and 12.
- `.scratch/quint-model/QM03-verify-recipe-and-ci.md`: points 2, 4, 5 and 7; the
  hand-back's "Design rulings" (5, 6 and 15 above all); Open points, "Two worktrees"
  and "A deleted mutant".
- `.scratch/quint-model/QM15-pass-shards.md` and
  `.scratch/quint-model/QM16-parts-receipts-join.md`: "Design proposed in this ticket",
  and in their hand-back notes "Design rulings" and "Departures". They settle the cut,
  the guard, how a shard count is read from `quint/verify.txt`, the parts' names, the
  receipt's format, and the join's checks and their order. Where a ruling there
  differs from what this ticket assumes, the ruling wins and the plan says what
  changes.
- `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, whole, as QM16 left
  them, and `quint/verify.txt`.
- `Justfile`: `verify-quint`, `verify-quint-part` and `verify-quint-join`.
- `docs/decisions/0022-quint-model-of-the-queue.md`, "The recipe";
  `docs/reference/commands.md` and `docs/reference/configuration.md` where they name
  the recipes or `quint/verify.txt`; `docs/how-to/work-with-the-specs.md`, "Verify the
  Quint model".
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

The mutants of each instance are cut into shards by the helper, and each shard is a
part: `<instance>.mutants-<k>of<M>` runs in a process of its own, checks and runs the
patches of its shard, and writes a receipt. `quint/verify.txt` gives the count, in a
line `<module> mutant-shards=<n>`, and without the line the one part is QM16's
`<instance>.mutants-1of1`, unchanged. `just verify-quint` still runs every mutant in
one process, now shard by shard, and its verdict is unchanged.

What a reader can run at the end, on the base's model with
`pachinko_walk mutant-shards=2`:

- `just verify-quint`, which ends as it did after QM16:
  `verify-quint: quint: verified in <secs> s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 24 runs, 1 receipt`;
- `just verify-quint-part pachinko_walk.mutants-1of2 <receipts>`, which runs five
  mutants and ends `5 runs; a receipt, not a verdict`;
- the seven parts, one after another, into one receipts directory, and then
  `just verify-quint-join <receipts>`, which ends `27 runs, 7 receipts`: the 27 runs
  of QM16's six parts, in one receipt more.

A mutant's catch still rests on the unchanged model's pass: a mutants part that is
green beside a missing pass receipt is a receipt and not a verdict, and the join
fails.

### Owns

| Kind | Names |
| --- | --- |
| Rules | none |
| Invariants | none |
| Guarantees | none |
| Partial or extended, not counted | none. The recipe runs every property, witness and mutant the base has; it adds no definition to the model and no patch |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** in step 4,
with checkpoint 1's findings in hand, and the hand-back records the ruling. After that
the builder does not reopen them. Each point gives the recommended answer and, where
there is one, the alternative and what each gives up. QM03's rulings, and those of QM14
to QM16, stand unless a point says it changes one.

1. **The count.** `quint/verify.txt` gains one more kind of line, read by its kind as
   QM15's `pass-shards` is: `<module> mutant-shards=<n>`. It is optional and means 1
   when absent, which is QM16's one part. Until this ticket the recipe refuses the
   line as a kind it does not know (QM15). A count of 0, a count given twice, a
   count for a module the model lacks and a count larger than its list (an empty
   shard) each fail, with the messages QM15 gave the same failures of `pass-shards`.
   An instance that no patch names has no mutants part, which is QM16's point and
   its ruling (QM16, "The witnesses and the mutants"), so a `mutant-shards` line for
   such an instance fails as more shards than patches. Recommended at the base:
   `pachinko_walk mutant-shards=2`, enough to exercise the cut. The count QM05 needs
   is QM19's to set. *Alternative: the count as an argument the caller passes.* The
   file then says nothing of it, and a local run and a CI run cut differently.
   *Alternative: no count, the mutants as one part.* It saves a line here and, in
   QM18, one job's setup. It gives up room: in one CI job QM05's nineteen are an
   estimated 5.7 to 12.7 minutes of the 15 a job may take (Context), which leaves
   QM06's further mutants none.
2. **The cut.** QM15's cutter, `cut`, cuts, by QM15's rule: the item at position `j` of
   the list, counting from 1, goes to shard `((j - 1) mod M) + 1`. For the mutants the
   list is the sorted slugs of one instance's patches, as the helper's `mutants`
   subcommand sorts them (`scripts/verify-quint-model.py` line 366) and each patch's
   header names its instance. Nothing lists a shard's members by hand, and a new patch
   lands wherever its name sorts. Adding one in the middle moves the later ones to other
   shards, which changes times and nothing else. The runner calls QM15's partition
   guard, `partition`, after the cut, in every process, as it does for the pass. Balance
   is by count, not by cost, for QM15's reasons: balance changes time and never
   membership, so no choice here can drop a mutant. At the base the ten patches fall
   five and five:

   | Shard | Patches, in order |
   | --- | --- |
   | 1 of 2 | `qm03-claim-ignores-held-lease`, `qm04-equal-rank-publish-replaces-payload`, `qm04-identical-stale-publish-lost`, `qm04-new-pocket-counter-short`, `qm04-supersede-moves-position` |
   | 2 of 2 | `qm03-claim-leaves-pocket-queued`, `qm04-higher-rank-on-leased-pocket-shed-as-stale`, `qm04-new-key-reuses-position`, `qm04-stale-publish-dropped-silently`, `qm04-unjoined-publisher-opens-pocket` |

3. **The parts.** QM16's one part becomes `M`: for each instance,
   `<instance>.mutants-<k>of<M>` is the mutants of shard `k` of the `M` that
   `mutant-shards` gives, each on its patched copy, one run each as today. It runs
   no canary and no pass, as QM16's part does not. A name carries its count, so a
   name written for another count fails by name: with `mutant-shards=2` at the
   base, `pachinko_walk.mutants-1of1` is refused. The whole run runs the mutants'
   parts in order after the witnesses, so its `caught by` lines come shard by shard
   and no longer in the sorted order of the slugs, and its receipt holds one `part`
   line for each. QM05's nineteen, in two shards by the rule, are 145 s and 118 s
   (computed; Context).
4. **The patch checks.** QM16's one part checks every patch of the directory before
   its first run. Once there are shards, a mutants part reads every patch's header,
   since the cut needs each patch's instance, and applies, compares and typechecks
   the patches of its own shard. A broken patch fails the part that holds it. So a
   header no part can read fails every mutants part, and a patch that does not
   apply, changes nothing, does not typecheck or changes the property it names
   fails the one part whose shard it is in, before that part makes a run. The whole
   run checks every patch before its first run, as today. The join reads every
   header and takes each patch's SHA-256, as QM16 has it, and applies none. A pass
   part and the witnesses part read no patch. *Alternative: every mutants part
   checks every patch, as QM16's one part does.* Nothing changes in the checks. It
   gives up time in every part, a typecheck and a parse for each patch of the other
   shards, and a broken patch would fail every mutants job in QM18, which says no
   more than one failure does.
5. **A mutant's catch.** QM16's point "A mutant's catch" stands and is not repeated:
   across processes the catch rests on the join, whose check 2 shows the property a
   patch names held in a pass on this model at the instance's bound, and whose check
   4 shows the mutant was run on this patch. QM16's check 7 holds each part to what
   is its own, and from this ticket on a mutants part's own is its shard: one
   `mutant` line for each patch the cut gives shard `k`, and none of another shard's.
   QM16 runs three controls on its one mutants receipt: a patch in two receipts, a
   receipt's `mutant` line that is not of the directory's patch, and a patch dropped
   from the directory after a receipt was written. This ticket runs them again
   across two mutants receipts, and adds the one that needs two: the two mutants
   parts under each other's names, where every patch is still in exactly one receipt
   and only check 7 can refuse. It runs again, beside the mutants' receipts, the one
   that matters most: a mutants part that is green beside a missing pass receipt is
   not a verdict. The alternative QM16 names and
   rejects, that a process which runs mutants first passes the properties they
   name, is not reopened here.
6. **The port rule does not change.** Every run still picks a port the OS assigns,
   probes it, refuses 8822, and must log its own launch (QM03's ruling 6; shared
   rule 10). Two recipes at once on one machine are already allowed, each on its
   own ports (QM03's Open points, "Two worktrees"), and parts run by hand side by
   side fall under that. In QM18 each CI job is a runner of its own, so jobs share
   no port range. No run joins a server another run started: reuse would remove the
   launch lines the recipe requires, to save about 2.2 s a run and the JVM's start
   before it (the 2.2 s was read in the logs of QM05's runs on 2026-12-03; no log
   times the JVM's start).
7. **What the recipe prints.** The fragments are what Verification matches, so they
   are part of the proposal. A mutant's line is unchanged:
   `verify-quint: <slug>: caught by <property> (<secs> s, port <P>)`. A mutants part
   ends as every part does (QM16, "What the recipe prints"). The join's lines are
   QM16's. At the base, with four pass shards and two of mutants: 24 runs and 1
   receipt for the whole run, as before; each mutants part makes 5 runs; and the
   seven parts run alone make 27 runs, the canary in each of four pass processes,
   and write 7 receipts.
8. **New failures**, each on the `verify-quint: FAILED:` line:

   | Failure | The message holds |
   | --- | --- |
   | A `mutant-shards` count of 0, or given twice | the line of `verify.txt`, as for `pass-shards` |
   | A `mutant-shards` count for no instance | `which the model does not have`, as for `pass-shards` |
   | More mutant shards than patches | `more shards than` |
   | A mutants part the bounds do not give | `is not a part of` |
   | The join: a patch in two receipts | the slug, and `two receipts` |
   | The join: a `mutant` line whose instance, property or SHA-256 is not the patch's | the slug, and `was made on another` |
   | The join: a `mutant` line of a slug the directory does not hold | the slug, and `is not a patch of` |
   | The join: a mutants part that holds another shard's patches | the part, a slug, and `belongs to another part` |

   The first four are QM15's and QM16's messages on a new line and a new count.
   The last four are rows of QM16's table. QM16 runs the first three of them on one
   mutants receipt and this ticket across two, and the fourth is run here for the
   first time on mutants; where QM16 landed other words for one, those stand and
   the plan lists the change to Verification.

## Claims this ticket checks

Row 12 is the README's, and the letters are those the six tickets of the split share;
L is this ticket's own. Each is settled by a run or a read and quoted. An answer that
differs from the one stated is a design change: stop and bring it to the maintainer.
L was read at the lines cited and not run for this ticket's text.

| # | Claim | Check |
| --- | --- | --- |
| 12 | The local half only: each mutants part's seconds at the base, and the whole recipe's total beside the baseline's. The whole run makes the 24 runs it made before, so the one `quint` job's time does not move by a run. Whether every CI job of the split finishes inside 15 of its 20 minutes is QM18's | step 5 |
| L | The cut of the mutants is the same on every machine: the helper sorts the slugs with Python's `sorted`, by code point and not by locale (`scripts/verify-quint-model.py` line 366), a slug is lower-case ASCII letters, digits and `-` (line 41), and the runner sets `LC_ALL=C` (`scripts/verify-quint.sh` lines 58 to 59). A cut that differed between two machines would fail the join, not pass it: QM16's check 7 compares each mutants part with the shard the join's own cut gives it | step 2: the three places, quoted; step 5: the two shard lists beside point 2's table; step 6: the control "two mutants parts under each other's names" |

## Non-goals

- No change to what the model says: `quint/pachinko.qnt` is not edited, and no patch
  under `quint/mutants/` is added, re-cut, renamed or dropped.
- No domain is shrunk, no bound lowered, no instance, property, witness or mutant
  dropped (shared rule 5).
- The bind failure's report is QM14's. The cutter, the partition guard, the
  `pass-shards` line and the count check of each shard's run are QM15's. The
  receipt's format, the join's checks and their order, the two recipes and the pass
  and witnesses parts, and the mutants' part as the one shard of one, are QM16's.
  This ticket calls them and changes only how many mutants parts an instance has
  and which patches each checks.
- No change to what counts as a mutant caught (QM03's point 2), to what a mutant may
  edit (its ruling 15) or to what the set of mutants is (its ruling 5: the directory,
  and zero fails). A part's run of a mutant reads its log exactly as the whole run's
  does.
- Nothing in `.github/workflows/ci.yml`: no job, no job name, no matrix, no upload or
  download of a receipt, and no timeout. QM18's.
- No sizing of QM05's shards, no `--apalache-config`, `--backend` or
  `--random-transitions`, and nothing about the order with QM05: QM19's.
- No run joins a server another run started, and nothing about how a run gets its
  port changes (point 6).
- No weights and no hand-kept list of which patch is in which shard.
- No retry of a run, no watchdog, and no process is killed. Parts are not run in
  parallel by the recipe.
- No change to `just check`'s recipe list in `pyproject.toml`, and none to the `quint`
  recipe's guard or to an installer.
- No second instance and no inductive run: QM21's, QM09's and QM13's. The cut is per
  instance, so a second instance gets its own mutants parts.
- No edit to another ticket. Step 2 lists each sentence of a `todo` ticket that says
  the mutants run in the sorted order of their slugs or in one process only, or
  that a ruling of step 4 makes false, and the list is handed back, as QM15's is.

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

`<id>` is `QM17`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm17/plan.md`: step 3, with the `conformance` and
  `breakage` lenses, before any tracked file changes. The **Stop** for the ruling on
  "Design proposed" follows it, in step 4.
- Checkpoint 2, the diff, with the controls' output: step 8, with the `conformance`
  and `breakage` lenses, before the final commit.

## Files touched

Find each sentence with `rg` at the base; the line numbers in this ticket are of
`0774928`, and QM14 to QM16 have moved those of the two scripts since.

| Path | Class | Content |
| --- | --- | --- |
| `scripts/verify-quint.sh` | shared, own lines | the `mutant-shards` line of `verify.txt`, the cut of each instance's patches and the guard on it, the mutants part as one shard of several, the patch checks of one shard, the whole run's mutants shard by shard with their `part` lines, and the header comment, which states points 2 to 4 |
| `scripts/verify-quint-model.py` | shared, own lines | only what the mutants need of QM15's `cut` and `partition` and of QM16's reading of receipts: a slug holds `-`, which a property's name does not; the docstring |
| `quint/verify.txt` | shared, own lines | the line `pachinko_walk mutant-shards=2`, and the comment that says what it is and that it changes time only |
| `Justfile` | shared, own lines | the comments of `verify-quint` and `verify-quint-part`, where they list the parts |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | "The recipe": the mutants in shards, the count's line, and which process checks a patch |
| `docs/reference/commands.md` | shared, own lines | the `just verify-quint-part` row: the mutants' parts and their count |
| `docs/reference/configuration.md` | shared, own lines | the `quint/verify.txt` row: the new kind of line |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | "Verify the Quint model": the parts QM16 listed, now with the mutants' shards; and, where it says how to cut a mutant, that a new patch needs no list and may move others between shards |
| `docs/how-to/develop-locally.md`, `docs/reference/quality-gates.md`, `docs/project/repository-map.md` | shared, own lines | only a sentence that the change makes false; step 7 reads each and says so if none |
| `.scratch/quint-model/QM17-mutant-shards.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a control shows is needed, and the lines step 4's ruling replaces, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | QM17's Status cell |

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm17-mutant-shards` from
   the series base the maintainer names, and record its full commit id as `base`.
   The base must hold QM16: `git merge-base --is-ancestor` of QM16's merge, quoted
   with its exit status, and `just verify-quint`'s first line naming 28 properties,
   9 witnesses and 10 mutants and its last line `24 runs, 1 receipt`. If a count
   differs, a ticket landed in between or a ruling changed a count: name it, and
   have the plan recompute every count this ticket states, the table of point 2
   included. `git ls-files .scratch/quint-model/` must list the README and this
   ticket. Run `just initialize` (network, authorised). Run `just check` on the
   untouched worktree and quote its last line, headed by the commit. With port 8822
   shown free, after the probe's positive control, run `just verify-quint` and keep
   its whole output with its exit status: it is the baseline every later run is
   compared with.
2. **Read and plan.** No tracked file changes in this step. Work in `ai_tmp/qm17/`. Read
   QM15's and QM16's hand-backs for the helper's subcommands, the messages of a bad
   shard count, the receipt as it landed, and the join's order. Settle claim L. List
   each sentence of a `todo` ticket the change makes false, with its replacement;
   the list is handed back and not applied. Write `ai_tmp/qm17/plan.md`:
   - the cut of the base's ten patches beside point 2's table;
   - the outline of the runner's change against points 1 to 4, and which static
     check each kind of process makes;
   - every line the recipe prints at the base beside the line it will print;
   - each control of step 6 and how it is built;
   - the edit to each page in Files touched.
3. **Adversarial review** (checkpoint 1: conformance and breakage, per
   `tickets/CONVENTIONS.md` §14, over `ai_tmp/qm17/plan.md` with step 2's output).
   Questions:
   - Can the join print the last line when a mutant never ran, ran on another
     patch, is counted from two receipts, or stands in the receipt of a part whose
     shard does not hold it?
   - Is any member of a shard read from a receipt or from a list kept by hand,
     instead of derived from the directory?
   - Can a patch be run by a part that did not apply, compare and typecheck it?
   - Can a mutants part's green end be read as a catch when no pass on this model
     held the property it names?
   - Does anything lower a bound, shrink a domain, drop a run or edit the model or
     a patch?
   - Does the plan build anything that is QM18's or QM19's?
4. **Stop for the ruling.** **Stop** and put "Design proposed" to the maintainer,
   with the checkpoint's verdicts and any claim whose answer differed. Record the
   ruling on each of the eight points. Where it changes a recommended answer, edit
   the sentences it changes here, and quote each under Departures.
5. **Red, then the recipe, green.** First the red this ticket starts from, on the
   untouched base, each quoted with its exit status:
   `just verify-quint-part pachinko_walk.mutants-1of2 <receipts>` is refused with
   `is not a part of`, and `just verify-quint` on a copy of `quint/` whose
   `verify.txt` gains the line `pachinko_walk mutant-shards=2` fails on that line as
   a kind it does not know. Then add the line to `quint/verify.txt`, and the cut,
   the parts and the patch checks to the runner. With the port probe green, run
   `just verify-quint` and quote its whole output and exit status, headed by the
   commit and "with uncommitted changes". Then run each of the seven parts in a
   process of its own, one after another, into one receipts directory under
   `ai_tmp/qm17/`, then the join over that directory, and quote each with its exit
   status and the two mutants receipts whole. Every one exits 0, and the join ends
   `27 runs, 7 receipts`. Compare with step 1's baseline: the same roster, the same
   nine witnesses reached, and each of the ten mutants caught by the property the
   baseline names, in the whole run and across the two mutants parts. Quote the
   whole recipe's total and each part's seconds beside the baseline's: the local
   half of claim 12. Run `sh -n scripts/verify-quint.sh`, and the recipe once under
   `/bin/sh` on macOS, which is bash 3.2: no array, no `local`, no `[[`.
6. **Red: every new branch that fails closed.** Each control is built from `quint/`
   as step 5 left it, on a copy under `ai_tmp/qm17/`. `quint/` is never edited. A
   control that trips an earlier check does not pass: its row's message is missing
   from the FAILED line, and that is a control to rebuild.

   | Control | Built how | The recipe must print |
   | --- | --- | --- |
   | A shard count of 0 | `mutant-shards=0` in a copy's `verify.txt` | a message naming the line |
   | A count given twice | a second `mutant-shards` line | a message naming the line |
   | A count for no instance | `pachinko_none mutant-shards=2` | `which the model does not have` |
   | More shards than patches | `mutant-shards=11` with ten patches | `more shards than` |
   | A count for an instance that no patch names | a copy whose model gains a second instance, `pachinko_scratch`, as QM16's control builds it, with its bound and the line `pachinko_scratch mutant-shards=1` | `more shards than`, with no run made |
   | A dropped patch (the guard) | QM15's `partition` run by hand on step 5's two shard files of slugs, one slug removed from one. Positive control: the untouched files pass | `is in no shard`, naming it |
   | A mutants part the bounds do not give | `just verify-quint-part pachinko_walk.mutants-3of2` | `is not a part of`, with no run made and no receipt written |
   | A mutants part of another count | `pachinko_walk.mutants-1of3`, and QM16's `pachinko_walk.mutants-1of1` | `is not a part of` |
   | A broken patch fails only the part that holds it | a copy of `quint/` in which the first patch of shard 1 has one context line no model holds, its header untouched | on the copy, `mutants-1of2`: `does not apply`, with no run made and no receipt written; `mutants-2of2` exits 0 with its receipt; the whole run fails the same way before its first run |
   | A header no part can read | a copy in which that patch gains a header line of an unknown kind | on the copy, each mutants part: `is of a kind this recipe does not know` |
   | The join: a patch in two receipts | that line added to the other mutants part's receipt | the slug, and `two receipts` |
   | The join: a receipt of another patch | a copy whose one `mutant` line ends in 64 zeros | the slug, and `was made on another` |
   | The join: a patch dropped from the directory after a receipt was written | the join run on a copy of `quint/` without one patch, with step 5's receipts | the slug, and `is not a patch of` |
   | The join: two mutants parts under each other's names | a copy in which the `part` lines of the two mutants receipts are exchanged, every other line as it was | `belongs to another part`, naming one of the two parts |
   | The join: a mutants part green beside a missing pass receipt | a copy of step 5's receipts, one pass receipt removed | `no receipt for pachinko_walk.pass-4of4`; both mutants parts' logs end `a receipt, not a verdict` |

   The branches without a row, each read at checkpoint 2: a `mutant` line whose
   instance or property is not the patch's, which shares its branch with the digest;
   a patch added to the directory after the receipts were written, which is QM16's
   control "a mutant missing" from the other side; a mutant that survives, is caught
   by another property or whose run is an error or a deadlock, in one shard of two,
   which is QM16's code unchanged; and each of QM16's lists, which this change
   keeps. Then rerun QM16's red controls of the join (its Verification, from
   `missing-part` to `unknown-kind`) and its survivor on step 5's tree and its seven
   receipts: each must still fail with its own message.
7. **Words.** Edit each page in Files touched, then run `just check-docs`.
8. **Adversarial review** (checkpoint 2: conformance and breakage, per
   `tickets/CONVENTIONS.md` §14, over `git diff "$base"...HEAD` plus the uncommitted
   changes, with the output of steps 5 and 6, before the final commit). Questions:
   - For each row of step 6, does the recipe fail for the stated reason?
   - Is there a failing branch with no row and no line in the list of those read?
   - Can a mutants part write a receipt when one of its runs failed, was skipped or
     was interrupted, or hold a `mutant` line for a patch it did not run?
   - Do the whole run, a mutants part and the join derive the shards by the same
     code, and could that code drop a patch from all three without any noticing?
   - Is any line the recipe printed before, which a `todo` ticket or a page
     matches, changed without being listed in the plan?
   - Would the cut be the same under dash on a CI runner as under bash 3.2 on
     macOS?
   - Do `just check` and its length stay as they were?
9. **Commit and hand back.** Commit the work. Rerun Verification and quote it,
   headed by the full commit id. Set `status: done` here and in the README's index,
   write the hand-back notes, and commit the record. Then run `just check` once
   more, on the record's commit, and show its last line and an empty
   `git status --short`. Before asking to push, run `git fetch origin` (network,
   authorised), merge or rebase onto the series base, rerun `just check` and
   Verification, and requote both, headed by the resulting commit. Show the diff of
   anything the merge changed under Files touched and ask whether checkpoint 2 runs
   over it. **Stop** before any push, before opening a pull request and before a
   merge: each is separately authorised.

## Acceptance criteria

- Step 5's red is quoted: at the base a mutants part of two is refused by name, and
  the `mutant-shards` line as a kind the recipe does not know.
- `just verify-quint` exits 0 on the committed `quint/`. Its quoted output shows the
  baseline's roster; `Canary` violated once; the nine witnesses reached; the ten
  mutants each caught by the property the baseline names; and the last line with 24
  runs and 1 receipt.
- The seven parts, each run in a process of its own, exit 0 and write one receipt
  each. Each mutants part made five runs, holds the five patches of point 2's
  table, prints no `verified in` and ends `a receipt, not a verdict`.
- The join over those seven receipts exits 0 with the whole run's roster and a last
  line with 27 runs and 7 receipts, and ran no `verify`.
- A patch in two receipts, changed since its receipt, and dropped from the
  directory since another part's receipt was written each fail the join, quoted
  with the exit status and the slug on the FAILED line.
- The two mutants receipts with their `part` lines exchanged fail the join with
  `belongs to another part`, quoted.
- A broken patch fails the part that holds it and not the other, and a part that
  failed wrote no receipt. The whole run on the same copy fails with the same
  message, naming the patch, before its first run.
- A `mutant-shards` line for an instance that no patch names fails before any run.
- A mutants part that is green beside a missing pass receipt is not a verdict: the
  join fails for that receipt, quoted.
- Each other row of step 6 makes the recipe exit 1 with its message, quoted with its
  exit status, and QM16's controls of the join still fail with their own.
- Every `verify` the recipe ran used a port the OS had just assigned, and no line
  of any log names port 8822.
- `quint/pachinko.qnt`, every patch, `pyproject.toml` and
  `.github/workflows/ci.yml` are unchanged, and the bound in `quint/verify.txt` is
  the base's: `git diff "$base"...HEAD --stat` names none of the first four, and the
  diff of `quint/verify.txt` adds one line and comment lines only.
- The whole recipe's local total is quoted beside the baseline's, with each part's
  seconds.
- Decision 0022 and every page in Files touched describe the mutants' parts and the
  count's line, and `just check-docs` passes.
- Claim 12 in its local half and claim L have their outcomes recorded with what
  settled them.
- The ruling on each of the eight design points is recorded, with every sentence it
  changed here and in the README, and the list of sentences in `todo` tickets is
  handed back.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` first on `PATH`, and with port 8822 free. The counts and the
slugs are the base's as this ticket was written, and the part names, the receipt's
lines and the join's messages are QM16's and points 3 and 8's; where step 1's recount
or step 4's ruling changed one, the plan lists the replacement and Departures quotes
it.

```sh
set -eu
git rev-parse HEAD
status=$(git status --short)
test -z "$status"
out=ai_tmp/qm17/verify
r=$out/receipts
controls=$out/controls
mkdir -p "$out"
rm -rf "${r:?}" "${controls:?}"
mkdir "$r" "$controls"
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 28 properties, 9 witnesses, 10 mutants'
mutant_parts='pachinko_walk.mutants-1of2 pachinko_walk.mutants-2of2'
parts="pachinko_walk.pass-1of4 pachinko_walk.pass-2of4 pachinko_walk.pass-3of4 pachinko_walk.pass-4of4 pachinko_walk.witnesses $mutant_parts"
grep -Fx 'pachinko_walk mutant-shards=2' quint/verify.txt

# caught <log> <out>: the log's `caught by` lines, less seconds and port, sorted.
caught() {
    grep -E ": caught by [A-Za-z0-9_]+ $run\$" "$1" >| "$2.lines"
    sed 's/ ([0-9][0-9]* s, port [0-9][0-9]*)$//' "$2.lines" >| "$2.cut"
    sort "$2.cut" >| "$2"
}

# Green, whole: one process, every part, then the join over its one receipt.
just check-quint
if just verify-quint >| "$out/whole.log" 2>&1; then st=0; else st=$?; fi
echo "whole: exit $st"
test "$st" -eq 0
head -n 1 "$out/whole.log" | grep -Fx "verify-quint: quint: $counts"
test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$out/whole.log")" -eq 1
test "$(grep -Ec " reached $run\$" "$out/whole.log")" -eq 9
test "$(grep -Ec ", port [0-9]+\)\$" "$out/whole.log")" -eq 24
if grep -F ', port 8822)' "$out/whole.log"; then exit 1; else test "$?" -eq 1; fi
tail -n 1 "$out/whole.log" | grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, 24 runs, 1 receipt"
grep '^verify-quint: pachinko_walk: max-steps 6; properties: ' "$out/whole.log" >| "$out/roster.whole"
test "$(wc -l < "$out/roster.whole")" -eq 1
grep '^verify-quint: not mutation-tested: ' "$out/whole.log" >| "$out/untested.whole"
test "$(wc -l < "$out/untested.whole")" -eq 1
caught "$out/whole.log" "$out/caught.whole"
test "$(wc -l < "$out/caught.whole")" -eq 10

# Green, in parts: a process a part, then the join, green over parts alone.
for p in $parts; do
    if just verify-quint-part "$p" "$r" >| "$out/$p.log" 2>&1; then st=0; else st=$?; fi
    echo "$p: exit $st"
    test "$st" -eq 0
    test -s "$r/$p.receipt"
    case $p in
        *.witnesses) made=9 ;;
        *.mutants-*) made=5 ;;
        *) made=2 ;;
    esac
    tail -n 1 "$out/$p.log" | grep -E "^verify-quint: quint: part $p done in [0-9]+ s: $made runs; a receipt, not a verdict\$"
    test "$(grep -Ec ", port [0-9]+\)\$" "$out/$p.log")" -eq "$made"
    if grep -F ', port 8822)' "$out/$p.log"; then exit 1; else test "$?" -eq 1; fi
    if grep -F 'verified in' "$out/$p.log"; then exit 1; else test "$?" -eq 1; fi
done
grep -E '^(canary|pass) ' "$r/pachinko_walk.pass-1of4.receipt"
for p in $mutant_parts; do
    test "$(grep -c '^mutant ' "$r/$p.receipt")" -eq 5
    if grep -E '^(canary|pass|witness) ' "$r/$p.receipt"; then exit 1; else test "$?" -eq 1; fi
    sed -n 's/^mutant \([a-z0-9-]*\) .*/\1/p' "$r/$p.receipt" >| "$out/$p.slugs"
    sort "$out/$p.slugs" >| "$out/$p.sorted"
done
printf '%s\n' qm03-claim-ignores-held-lease qm04-equal-rank-publish-replaces-payload \
    qm04-identical-stale-publish-lost qm04-new-pocket-counter-short \
    qm04-supersede-moves-position >| "$out/shard1.expected"
printf '%s\n' qm03-claim-leaves-pocket-queued qm04-higher-rank-on-leased-pocket-shed-as-stale \
    qm04-new-key-reuses-position qm04-stale-publish-dropped-silently \
    qm04-unjoined-publisher-opens-pocket >| "$out/shard2.expected"
cmp "$out/shard1.expected" "$out/pachinko_walk.mutants-1of2.sorted"
cmp "$out/shard2.expected" "$out/pachinko_walk.mutants-2of2.sorted"
cat "$out/pachinko_walk.mutants-1of2.log" "$out/pachinko_walk.mutants-2of2.log" >| "$out/mutants.log"
caught "$out/mutants.log" "$out/caught.parts"
cmp "$out/caught.whole" "$out/caught.parts"

if just verify-quint-join "$r" >| "$out/join.log" 2>&1; then st=0; else st=$?; fi
echo "join: exit $st"
test "$st" -eq 0
tail -n 1 "$out/join.log" | grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, 27 runs, 7 receipts"
grep '^verify-quint: pachinko_walk: max-steps 6; properties: ' "$out/join.log" >| "$out/roster.join"
cmp "$out/roster.whole" "$out/roster.join"
grep '^verify-quint: not mutation-tested: ' "$out/join.log" >| "$out/untested.join"
cmp "$out/untested.whole" "$out/untested.join"
if grep -F ', port ' "$out/join.log"; then exit 1; else test "$?" -eq 1; fi

# Red, the join. refuses_join <name> <text> [dir]: it fails on the receipts and says <text>.
refuses_join() {
    if just verify-quint-join "$controls/$1" ${3:+"$3"} >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
}
# differs <name> <receipt>: the copy's receipt is not the original's.
differs() {
    if cmp -s "$r/$2" "$controls/$1/$2"; then exit 1; else test "$?" -eq 1; fi
}
one=pachinko_walk.mutants-1of2.receipt
two=pachinko_walk.mutants-2of2.receipt
tail -n 1 "$out/pachinko_walk.mutants-2of2.slugs" >| "$out/slug"
IFS= read -r slug < "$out/slug"
grep "^mutant $slug " "$r/$two" >| "$out/mutant.line"
test "$(wc -l < "$out/mutant.line")" -eq 1
IFS= read -r line < "$out/mutant.line"

cp -R "$r" "$controls/no-pass"
rm "$controls/no-pass/pachinko_walk.pass-4of4.receipt"
refuses_join no-pass 'no receipt for pachinko_walk.pass-4of4'

cp -R "$r" "$controls/mutant-twice"
awk -v line="$line" '/^seconds / { print line } { print }' "$r/$one" >| "$controls/mutant-twice/$one"
differs mutant-twice "$one"
refuses_join mutant-twice 'two receipts'
grep -F -- "$slug" "$controls/mutant-twice.failed"

cp -R "$r" "$controls/other-patch"
zeros=0000000000000000000000000000000000000000000000000000000000000000
sed "/^mutant $slug /s/ [0-9a-f]*\$/ $zeros/" "$r/$two" >| "$controls/other-patch/$two"
differs other-patch "$two"
refuses_join other-patch 'was made on another'
grep -F -- "$slug" "$controls/other-patch.failed"

cp -R "$r" "$controls/patch-dropped"
cp -R quint "$controls/quint-dropped"
rm "$controls/quint-dropped/mutants/$slug.patch"
refuses_join patch-dropped 'is not a patch of' "$controls/quint-dropped"
grep -F -- "$slug" "$controls/patch-dropped.failed"

# Two mutants parts under each other's names. Every patch is still in exactly one
# receipt, so only the comparison of each part with its own shard can fail.
cp -R "$r" "$controls/swapped"
sed 's/^part pachinko_walk\.mutants-1of2$/part pachinko_walk.mutants-2of2/' "$r/$one" >| "$controls/swapped/$one"
sed 's/^part pachinko_walk\.mutants-2of2$/part pachinko_walk.mutants-1of2/' "$r/$two" >| "$controls/swapped/$two"
differs swapped "$one"
differs swapped "$two"
refuses_join swapped 'belongs to another part'
grep -E 'pachinko_walk\.mutants-[12]of2' "$controls/swapped.failed"

# Red, the whole run on a copy. refuses <name> <text>: it fails before any run.
refuses() {
    if just verify-quint "$controls/$1" >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
    if grep -F ', port ' "$controls/$1.log"; then exit 1; else test "$?" -eq 1; fi
}
for name in count-zero count-twice count-none count-eleven; do
    cp -R quint "$controls/$name"
done
sed 's/^pachinko_walk mutant-shards=2$/pachinko_walk mutant-shards=0/' quint/verify.txt >| "$controls/count-zero/verify.txt"
refuses count-zero 'mutant-shards=0'
printf 'pachinko_walk mutant-shards=3\n' >> "$controls/count-twice/verify.txt"
refuses count-twice 'mutant-shards=3'
printf 'pachinko_none mutant-shards=2\n' >> "$controls/count-none/verify.txt"
refuses count-none 'which the model does not have'
sed 's/^pachinko_walk mutant-shards=2$/pachinko_walk mutant-shards=11/' quint/verify.txt >| "$controls/count-eleven/verify.txt"
refuses count-eleven 'more shards than'
# A count for an instance that no patch names. The copy's second instance is
# pachinko_walk's module under another name, as QM16's Verification builds it.
cp -R quint "$controls/count-no-patch"
grep -c -Fx 'module pachinko_walk {' quint/pachinko.qnt
sed -n '/^module pachinko_walk {$/,$p' quint/pachinko.qnt |
    sed '1s/pachinko_walk/pachinko_scratch/' >> "$controls/count-no-patch/pachinko.qnt"
grep -Fx 'module pachinko_scratch {' "$controls/count-no-patch/pachinko.qnt"
printf 'pachinko_scratch max-steps=6\npachinko_scratch mutant-shards=1\n' >> "$controls/count-no-patch/verify.txt"
refuses count-no-patch 'more shards than'

# Red, through a part. refuses_part <name> <part> <text> [dir]: the part fails, says
# <text>, and writes no receipt.
refuses_part() {
    mkdir "$controls/$1.receipts"
    if just verify-quint-part "$2" "$controls/$1.receipts" ${4:+"$4"} >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$3" "$controls/$1.failed"
    /bin/ls -A "$controls/$1.receipts" >| "$controls/$1.ls"
    test ! -s "$controls/$1.ls"
}
refuses_part part-3of2 pachinko_walk.mutants-3of2 'is not a part of'
refuses_part part-1of3 pachinko_walk.mutants-1of3 'is not a part of'
refuses_part part-1of1 pachinko_walk.mutants-1of1 'is not a part of'

broken=qm03-claim-ignores-held-lease
cp -R quint "$controls/broken-patch"
awk '!done && /^ / { print " a line no model holds"; done = 1; next } { print }' \
    "quint/mutants/$broken.patch" >| "$controls/broken-patch/mutants/$broken.patch"
if cmp -s "quint/mutants/$broken.patch" "$controls/broken-patch/mutants/$broken.patch"; then exit 1; else test "$?" -eq 1; fi
refuses_part broken-1 pachinko_walk.mutants-1of2 'does not apply' "$controls/broken-patch"
grep -F -- "$broken" "$controls/broken-1.failed"
mkdir "$controls/broken-2.receipts"
if just verify-quint-part pachinko_walk.mutants-2of2 "$controls/broken-2.receipts" "$controls/broken-patch" >| "$controls/broken-2.log" 2>&1; then st=0; else st=$?; fi
echo "broken-2: exit $st"
test "$st" -eq 0
test -s "$controls/broken-2.receipts/pachinko_walk.mutants-2of2.receipt"
# The whole run on the same copy fails the same way, before its first run.
refuses broken-patch 'does not apply'
grep -F -- "$broken" "$controls/broken-patch.failed"

cp -R quint "$controls/broken-header"
awk 'NR == 1 { print "# colour: red" } { print }' \
    "quint/mutants/$broken.patch" >| "$controls/broken-header/mutants/$broken.patch"
refuses_part header-1 pachinko_walk.mutants-1of2 'is of a kind this recipe does not know' "$controls/broken-header"
refuses_part header-2 pachinko_walk.mutants-2of2 'is of a kind this recipe does not know' "$controls/broken-header"
for name in part-3of2 part-1of3 part-1of1 broken-1 header-1 header-2; do
    if grep -F ', port ' "$controls/$name.log"; then exit 1; else test "$?" -eq 1; fi
done

just check-docs
just check
status=$(git status --short)
test -z "$status"
```

Each `if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and
each follows its positive control: the port lines and the `verified in` line are
matched in the whole run's log first, and a `canary` and a `pass` line in a pass
receipt before the mutants' receipts are shown to hold none. `caught` saves each stage
to a file by a checked command, so a `grep` that failed is not read as an empty list.
`refuses_join`, `refuses` and `refuses_part` look for their text on the recipe's own
`verify-quint: FAILED:` line, as QM03's `refuses` does, and print the exit status.
`differs` shows that a doctored receipt is not the original, so an edit that matched
nothing is not read as a control, and the `cmp` after the first `awk` does the same
for the broken patch. `refuses_part` also shows that a part that failed wrote no
receipt, with the listing saved by a checked command. `refuses` runs the whole
recipe on a copy and requires that no line of its log names a port. A run that passes
prints its port and a run that fails ends the recipe on its own FAILED line, so a
log whose one FAILED line is the patch's and which names no port made no run. The
swap leaves every `mutant` line as it was, so only QM16's check 7 can refuse it.
The guard's row is quoted in step 6 and not rerun here. The lines for the swap, for
the count of an instance that no patch names and for the whole run on the broken copy
were written without being run, against a join that is not built yet; they passed
`sh -n`. If one does not hold, correct it and record the correction under Departures.

## Hand-back notes

Implemented inside T56 (`tickets/T56-ci-run-what-changed.md`) on 2026-12-12 under Stop 1 and
Stop 2's rulings (`pachinko_walk mutant-shards=3`, 26 legs and 26 receipts). The rulings,
recounted shards, recomputed controls, verification output, review record and handed-back
sentences live in T56's hand-back notes.

- **Follow-on in [QM23](QM23-two-lease-mutant-on-walk.md) (2026-12-15, R10 and R11):**
  set `pachinko_walk mutant-shards=4` (27 legs and 27 receipts in CI, four mutant legs
  `pachinko_walk.mutants-1of4` to `4of4` in `.github/workflows/ci.yml`), ported hash-first
  input digests with pre-receipt and pre-verdict rechecks onto T56's runner and helper, and
  added offline `unittest` coverage in `scripts/tests/test_verify_quint_model.py` run by
  gate 21 (`scripts/check-quint.sh`).
- **Verification and reviews:** recorded in T56's and QM23's hand-back notes.

## Open points

- **The series base.** The maintainer names it at step 1. It must hold QM16, and so
  QM14, QM15 and QM04.
- **What QM15 and QM16 landed.** This ticket was written beside theirs, before any
  was built. It assumes QM15's `cut` and `partition` take any list of names, QM15's
  messages for a bad `pass-shards` count, and QM16's receipt and join as its ticket
  proposes them. Step 2 reads both hand-backs, and the plan lists each difference
  with its replacement here.
- **The order of the mutants' lines.** QM16's whole run and its one part print the
  `caught by` lines in the sorted order of the slugs; the whole run now prints them
  shard by shard. No page and no `todo` ticket was found to rely on the sorted
  order; step 2 looks again. *Alternative: the whole run keeps the sorted order and
  only a part follows its shard.* The lines stay where they were. It gives up one
  code path for the whole run and a part.
- **The count QM05 needs.** Two is enough to exercise the cut at the base. QM19 sets
  the count for QM05's nineteen, from measured times.
- **Sentences in later tickets.** A ticket already `done` keeps its text. Step 2 lists
  what a `todo` ticket says of the mutants' order or of their one process, and this
  ticket edits none of them. Which ticket of QM15 to QM19 edits them once is the
  maintainer's to say (QM15's Open points).
