---
id: QM15
title: "The pass runs as shards the helper cuts, with the partition guard"
status: done
depends_on: [QM14]
parallel_with: []
branch: ticket/qm15-pass-shards
estimated_size: M
---

# QM15: The pass runs as shards the helper cuts, with the partition guard

## Context

`just verify-quint` (`Justfile` lines 491 to 502) runs `scripts/verify-quint.sh`, which
verifies `quint/pachinko.qnt` in one process: the static checks, then for each instance
the canary run, one pass over every property and one run per witness, then one run per
mutant (`scripts/verify-quint.sh` lines 7 to 18). CI's `quint` job runs it once, with
`timeout-minutes: 20` (`.github/workflows/ci.yml` lines 183 to 205). QM03 built both,
and its point 8 set the rule on time: a ticket whose additions bring the whole job over
15 of its 20 minutes stops and asks, and it does not shrink a domain, lower a bound,
drop a run or raise the timeout on its own
(`.scratch/quint-model/QM03-verify-recipe-and-ci.md`, point 8; shared rule 5).

QM05 widened the model's step and reached that line: one pass over its forty
properties is most of the recipe. On 2026-12-03 the maintainer ruled the lever: the
recipe is split across CI jobs, the pass by property with nothing left out, and QM05
does not merge before it. The maintainer's note on the same day applies to every
ticket of the split: "make sure, that we are not losing fidelity or safety" and "where
we are not violating our intent, missing our goals, faster is generally better". Six
tickets carry the ruling out, and this is the second:

- QM14 landed the report of a server that could not bind: `run_verify` now reads each
  run's log with a check of its own, which QM14 proposed as `server_up`, called before
  the wait for the port, and its hand-back names as ruled, so a run that never started
  names that cause.
- This ticket cuts the pass into shards and runs them, in one process.
- QM16 adds parts, receipts and the join, and the recipes that run one part.
- QM17 runs the mutants in shards.
- QM18 gives each part a CI job.
- QM19 sizes QM05's shards from measured times and rebases QM05.

Every figure below is of one arm64 Mac unless it says CI.

| What | Figure | Kind, and where it is recorded |
| --- | --- | --- |
| The base (QM04's tip, `0774928`): the whole recipe | 280 s: 28 properties, 9 witnesses, 10 mutants, 21 runs | measured; QM05's hand-back, Baseline |
| The base: the pass, 28 properties at 6 steps | 78 s | measured; the same |
| The base in CI, two runs of one tree | the recipe 342 s and 600 s; the pass 100 s and 194 s; the job 6 min 15 s and 11 min 50 s | measured; QM04's hand-back, "In CI" |
| QM05's model at `5aba6f6`: the whole recipe | 1172 s: 40 properties, 12 witnesses, 19 mutants, 33 runs; the pass 696 s | measured, 2026-12-03; QM05's hand-back, Verification |
| A draft of QM05's model: the pass at 6 steps, whole | 735 s | measured, 2026-12-03; QM05's hand-back, Claims, 12 |
| The same draft: the pass at 6 steps cut four ways, every fourth property of the roster, each shard alone on port 8822 | 136 s, 156 s, 156 s and 355 s, exit 0 each; 803 s as a sum | measured, 2026-12-03, by QM05's builder; QM05's hand-back, Design rulings, "Ruling 2" |

QM05's hand-back is in `.scratch/quint-model/QM05-pull-and-held-set.md` on QM05's
branch, pull request 65, which the base does not hold; its figures are restated here
so that this ticket stands without it.

Two things the recipe guarantees today are in the lines this ticket rewrites:

- **Every property is named in the pass.** One command line carries the helper's whole
  list, and Apalache's `State 0: Checking <k> state invariants` must equal the count,
  `p + 1` for the canary run and `p` for the pass (`scripts/verify-quint.sh` lines 494
  to 513, 771 and 796).
- **The run count.** The last line is printed only if the process made
  `i * (2 + w) + m` runs (lines 854 to 855), so a witness or a mutant that never ran
  fails the recipe.

A third does not change here: a mutant's catch rests on the pass, which runs before
any mutant on the unchanged model at the same bound (lines 24 to 31; shared rule 6).
With one process that order still holds, since every pass shard of every instance runs
before the first mutant.

A split loses nothing in what is checked. A bounded check from `init` that reports no
violation of a state invariant says the invariant holds in every state reachable
within the bound, whatever else the run was asked, and the recipe already trusts a run
that names one property: every mutant's run does (line 837). What a split can lose is
bookkeeping: a shard list kept by hand, a per-run count dropped, a property that falls
between two shards. QM05's hand-back carries four requirements for the split, written
when its last review was triaged (its Open points, "CI time is open until the sharding
ticket lands"): the shards are cut from the list the helper writes, never by hand; the
recipe fails unless they are pairwise disjoint and their union is that list; each
shard's run is counted; and the canary keeps every property. This ticket meets all
four.

Read these:

- `.scratch/quint-model/README.md`: rulings 2 and 4; "Names every ticket uses"; "Claims
  the tickets check", rows 7 and 12; shared rules 5, 6, 10 and 12.
- `.scratch/quint-model/QM03-verify-recipe-and-ci.md`: points 2, 5, 6, 7, 8 and 10;
  step 6, its table and its two lists of branches without a control; in the hand-back,
  "Design rulings" (5, 9, 14 and 16 above all), "Time budget" and Verification, "The
  control builder"; Open points, "Branches without a control" and "The state-invariant
  count".
- `.scratch/quint-model/QM04-publish.md`: the hand-back's "In CI".
- `.scratch/quint-model/QM14-bind-failure-report.md`: "Design proposed" and the
  hand-back's "Design rulings".
- `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, whole.
- `Justfile`: `verify-quint` and `quint`.
- `docs/decisions/0022-quint-model-of-the-queue.md`, "The recipe";
  `docs/reference/configuration.md` and `docs/reference/commands.md` where they name
  `quint/verify.txt` or the recipe.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

The pass runs as several `verify` runs, each over one shard of the properties. The
helper cuts the shards from the list it wrote, by position, into as many as the
instance's `pass-shards=<n>` line in `quint/verify.txt` says. A second subcommand of the
helper, the partition guard, refuses the cut unless every property is in exactly one
shard, and the runner calls it after every cut. Each shard's run must check exactly as
many state invariants as it names. The canary stays whole and runs once per instance,
before the first pass shard.

`just verify-quint` stays one command that does all of it in one process, in sequence,
and CI's `quint` job runs it as it does today. The witnesses and the mutants run as
they did.

The change is built and verified on the base's model. `quint/verify.txt` lands with
`pachinko_walk pass-shards=1` (ruled at step 4), so the recipe makes the 33 runs it
made: one canary, one pass run, twelve witnesses and nineteen mutants. On a scratch
copy with `pass-shards=4` its 40 properties run as four shards of ten, in 36 runs. At
the end a reader runs `just verify-quint` on that copy and sees four lines
`pass <k> of 4: 10 properties hold for 6 steps`, the line
`40 properties hold for 6 steps, in 4 pass runs`, and a last line with 36 runs; and
runs Verification's guard block and sees a dropped, a repeated and a foreign name each
refused.

### Owns

| Kind | Names |
| --- | --- |
| Rules | none |
| Invariants | none |
| Guarantees | none |
| Partial or extended, not counted | none. The recipe runs every property, witness and mutant the base has; it adds no definition to the model |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** in step 4,
with checkpoint 1's findings in hand, and the hand-back records the ruling. After that
the builder does not reopen them. Each point gives the recommended answer, the
alternative, and what each gives up. QM03's rulings stand unless a point says it
changes one. Three things are named here for the first time, and QM16 and QM17 cite
them: the two subcommands of points 2 and 5, and the lines of point 8.

1. **Locally, in sequence.** Recommended: `just verify-quint` runs every shard in one
   process, one after another. One command still runs everything and ends with the one
   green line. It gives up wall time on a machine with cores to spare: by the one
   measurement, four shards one after another took 803 s against 735 s for the pass
   whole.
   - *Alternative: local shards in parallel*, behind an argument. It gives up the plain
     order of the output, needs background jobs and a cancel in POSIX `sh` where the
     recipe never kills a process, and runs under load: on the same machine the base's
     pass took 78 s alone and 111 s with three verifies at once, and the mutants 1.4 to
     1.8 times as long eight at once as alone (measured on 2026-12-02 or 2026-12-03 by
     QM05's builder; the machine's core count is not recorded). Runs side by side on
     one machine also share one range of OS-assigned ports, which widens the race QM14
     reports.
   - Where the split lives in CI, one part per job, is QM18's point. QM16 adds the way
     to run one part by hand.
2. **The cut.** The helper cuts. A new subcommand of `scripts/verify-quint-model.py`
   takes a list of plain names, one per line, whatever they name, and a count, and
   writes one file per shard: the item at position `j` of the list, counting from 1,
   goes to shard `((j - 1) mod N) + 1`. For the pass the list is the properties in
   source order, as `lists` wrote them (`scripts/verify-quint-model.py` line 220).
   Nothing lists a shard's members by hand, and a new property lands wherever its
   place in the source puts it. Adding one in the middle moves the later ones to other
   shards, which changes times and nothing else. The subcommand is named here:
   `cut <list> <n> <dir>`, which writes `<dir>/1` to `<dir>/<n>`. A refused count or
   list writes nothing; after a write error the helper removes what it wrote, as far as
   it can, and the runner stops either way. The runner cuts in the static checks, once
   per instance, so a bad count fails in seconds.
3. **The counts.** `quint/verify.txt` gains one kind of line, read by its kind as QM03's
   point 5 planned (`scripts/verify-quint.sh` lines 582 to 586):
   `<module> pass-shards=<n>`. It is optional and means 1 when absent. A count of 0, a
   count given twice, a count for a module the model lacks and a count larger than the
   list (an empty shard) each fail. Ruled at step 4:
   `pachinko_walk pass-shards=1` until QM18 gives each part a CI job, with 4 exercised
   on a scratch copy. The count the sharded jobs need is not known. A second kind, `mutant-shards`, is coming in QM17, and
   until then the recipe refuses it as a kind it does not know, as it refuses any
   other.
   - *Alternative: the count as an argument CI passes.* The file then says nothing of
     it, and a local run and a CI run cut differently.
   - *Alternative: 2 at the base.* It exercises the cut with one run fewer. It gives
     up a cut whose shards differ in more than parity, and CI's one job pays for
     either until QM18 (claim 12).
4. **Balance by count, not by cost.** Balance changes time and never membership, so no
   choice here can drop a property. By count the rule needs no second input. It gives
   up evenness: the one measured cut gave 136 s, 156 s, 156 s and 355 s, because the
   dear properties fell together. The answer to an uneven cut is a larger count.
   - *Alternative: a tracked file of weights*, which moves a property between shards
     and never out of them. It gives up the rule "no hand-kept list": the weights go
     stale with every model change, and a property missing from the file still needs a
     default. Offered for a later ticket if a larger count stops helping.
5. **The partition guard.** A second helper subcommand takes the list and the shard
   files and refuses unless the shards are pairwise disjoint, every name is in the
   list, and their union is the list. It is apart from the cutter, and the runner calls
   it after every cut, on the files its pass runs then read. Because it reads files, a
   control can hand it a dropped, a repeated or a foreign name; no test hook is added
   to the runner, as QM03 ruled (its Open points, "Branches without a control"). The
   subcommand is named here: `partition <list> <shard>...`.
6. **Each run's count.** A pass shard of `s` properties passes through `checked` with
   `s`, the canary with `p + 1`, as today. The equality stays exact (QM03's ruling 14).
   Three more counts follow from the cut, each this ticket's own and each a branch only
   a bug in the script reaches:
   - before a shard's run, the arguments built from its file number `s`, as line 784
     requires `p` of the pass today;
   - after an instance's last shard, the sizes of its shards as run sum to `p`;
   - the run count: the last line is printed only if the process made, for each
     instance, one canary run, its `N` pass runs and its `w` witness runs, and then the
     `m` mutant runs. At the base that is 1 + 1 + 12 + 19 = 33, and 36 with four shards.

   *The names the runs carried* (added at step 4). Each pass run that holds leaves the
   names on its command line in a file of its own, and after the instance's last shard
   `partition` reads those files against the list. So every property was named in
   exactly one pass run that held, as the loop passed the names to `run_verify`. A
   stubbed control runs the extracted loop with a run's names taken from another shard,
   which leaves some property out, and must be refused. The check does not see two
   shards exchanged whole, which loses no property and mislabels two runs, nor a fault
   inside `run_verify` that swaps a name.

   *Which names a run carries.* No count tells one shard from another of its size, and
   at the base all four of a cut in four have ten names: a runner that printed four right shards and
   gave every run the first shard's names would pass each count above. So this is
   fixed as well. A pass run's arguments are read from its shard's file, the file the
   guard read and the roster's line for that shard was printed from, and from nowhere
   else. Step 6 runs it through the recipe: a property that fails late is put in the
   last shard, and the recipe must fail under that shard's label after the three
   before it held, which a runner that gave every run one shard's names, or took each
   run's names from a neighbouring file, does not do. *Alternative: a stand-in `just`
   first on `PATH` that records the arguments of each `quint verify`*, compared name
   by name with the shard files (QM14's Open points, "A control through the recipe").
   It is exact for every name of every run. It gives up a control made by the pinned
   tool itself: a stand-in for the tool under test is its own thing to review, and
   none is built.
7. **The canary stays whole.** Every canary run names every property of the instance
   and `Canary`, and must check `p + 1` (`scripts/verify-quint.sh` line 771). No run
   names a shard and `Canary`. It runs once per instance, before the first pass shard
   of that instance, so no pass run is trusted before the install reported a violation
   through that instance (README, claim 7). Where it runs once the recipe is several
   processes is QM16's point, and in CI QM18's.
8. **What the recipe prints.** The fragments are what Verification matches, so they
   are part of the proposal.
   - *The roster.* The instance's line stays as it is,
     `verify-quint: <instance>: max-steps <n>; properties: <names>`, and one line per
     shard follows it, before the canary run:
     `verify-quint: <instance>: pass <k> of <N>: properties: <names>`.
   - *A pass run* prints
     `verify-quint: <instance>: pass <k> of <N>: <s> properties hold for <n> steps (<secs> s, port <P>)`,
     and every failure of that run carries the label `<instance>: pass <k> of <N>`
     where the pass carries `<instance>` today.
   - *One count.* An instance with no `pass-shards` line prints the same lines with
     `pass 1 of 1`. *Alternative: today's line when the count is 1.* It leaves every
     quoted pass line true of a file without the new line. It gives up one form for
     one thing, and adds a branch of the printing that only an unsharded instance
     reaches.
   - *The closing lines.* After the mutants, one line per instance:
     `verify-quint: <instance>: <p> properties hold for <n> steps, in <N> pass runs`,
     with `run` when `<N>` is 1, as the first line has `instance`. Then the
     `not mutation-tested:` line, unchanged, and the last line, in today's form:
     `verify-quint: <dir>: verified in <secs> s: <counts>, <r> runs`. QM16 changes the
     last line again when receipts come, so Verification here matches what this ticket
     prints and no more.
   - *New failures*, each on the `verify-quint: FAILED:` line:

     | Failure | The message holds |
     | --- | --- |
     | A shard count of 0, or given twice | the line of `verify.txt`, with its number and its text, as a bad bound is quoted today |
     | A shard count for no instance | `which the model does not have` |
     | More shards than items | `more shards than` |
     | A shard file with a dropped, repeated or foreign name (the guard) | `is in no shard`, `is in two shards`, `is not in the list` |

## Claims this ticket checks

Row 12 is the README's; the letters are the ones these claims carry in the tickets QM14
to QM19. Each is settled by a run and quoted. An answer that differs from the one
stated is a design change: stop and bring it to the maintainer.

| # | Claim | Check |
| --- | --- | --- |
| 12 | Ruled at step 4: no slower than the base. The committed recipe makes no more `verify` runs than at the base and takes no measurably longer, and the `quint` job finishes inside its 60-minute timeout. A limit per job is QM18's | step 7, locally: three totals beside the baseline's; step 10, in CI, the job's duration with the run's URL |
| F | The pass in shards agrees with the pass whole on the base's model, and its cost: the four shards' seconds against the pass's 78 s, and the static checks' seconds, which nothing prints today | step 2: by hand on port 8822; step 5: the recipe's own lines |
| H | A property whose body is a top-level conjunction makes Apalache check one state invariant more than was named (QM03's ruling 14, run then; QM05's builder saw the same on a `forall` over an `and`) | step 2: one shard by hand on port 8822; step 6: the control "a property Apalache splits" |

## Non-goals

- No change to what the model says: `quint/pachinko.qnt` and every patch under
  `quint/mutants/` are not edited.
- No domain is shrunk, no bound lowered, no instance, property, witness or mutant
  dropped (shared rule 5). The canary is not cut.
- The witnesses and the mutants run exactly as they do: the same runs, in the same
  order, with the same lines. Mutant shards and the `mutant-shards` line are QM17's.
- No part of the recipe runs in a process of its own. Parts, receipts, the join and the
  recipes `verify-quint-part` and `verify-quint-join` are QM16's, and so is what the
  last line says of receipts.
- No change to `.github/workflows/ci.yml`. The job per part, the job names, the
  timeouts and what `check` needs are QM18's.
- No count for QM05's model, no `--apalache-config`, `--backend` or
  `--random-transitions`, and nothing about the order with QM05: QM19's.
- No change to what `checked` compares: each run's count equals the names on its
  command line (QM03's ruling 14 stands, and the first ticket that adds a conjunctive
  property still replaces the check).
- Nothing about how a run gets its port changes, no run joins a server another run
  started, and the check QM14 added to `run_verify` is not edited.
- No retry of a run, no watchdog, no process is killed, and no test hook in the runner.
- No change to `just check`'s recipe list in `pyproject.toml`, and none to the `quint`
  recipe's guard or to an installer.
- No edit to another ticket. Step 2 lists each sentence of a `todo` ticket that names
  the pass line or the run count, and the list is handed back.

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

`<id>` is `QM15`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm15/plan.md`: step 3, with the `conformance` and
  `breakage` lenses, before any tracked file changes. The **Stop** for the ruling on
  "Design proposed" follows it, in step 4.
- Checkpoint 2, the diff: step 9, with the same two lenses, before the final commit.

## Files touched

Find each sentence with `rg` at the base. The line numbers in this ticket are of QM04's
tip, `0774928`, where the two scripts, the `Justfile` and `quint/verify.txt` read as
they do at QM05's tip, `8ce53e2`. QM14 adds lines to `scripts/verify-quint.sh` at and
above line 427, so every later line of that file has moved by as many.

| Path | Class | Content |
| --- | --- | --- |
| `scripts/verify-quint.sh` | shared, own lines | the `pass-shards` kind of `verify.txt`; the cut and the guard in the static checks; the pass as one run per shard, each through `checked` with its own size; the lines of point 8; the run count; and the header comment, which states points 2, 5, 6 and 7 |
| `scripts/verify-quint-model.py` | shared, own lines | the cutter and the partition guard; the docstring and `USAGE` |
| `quint/verify.txt` | shared, own lines | the line `pachinko_walk pass-shards=1`, and the comment that says what it is and that it changes time only |
| `Justfile` | shared, own lines | the `verify-quint` comment, where it says "the pass over every property" |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | "The recipe": the cut by position, the count line, the guard, each shard's count, and that the canary stays whole |
| `docs/reference/configuration.md` | shared, own lines | the `quint/verify.txt` row, which gains the second kind of line; and the helper's row, which gains the cut and the guard |
| `docs/reference/commands.md` | shared, own lines | the `just verify-quint` row, where it says "the pass over every property" |
| `docs/project/repository-map.md` | shared, own lines | the tree's line for `verify.txt`; the `quint/` row's sentence that `verify.txt` gives each instance its bound; and the `scripts/` row if what it says of the helper is no longer whole |
| `docs/how-to/develop-locally.md` | shared, own lines | "Quint": what the recipe runs |
| `docs/how-to/work-with-the-specs.md`, `docs/reference/quality-gates.md`, `docs/reference/testing.md` | shared, own lines | only a sentence that the change makes false; step 8 reads each and says so if none. The green line that "Verify the Quint model" quotes keeps its form, and `quality-gates.md` has no sentence on `verify.txt` |
| `.scratch/quint-model/QM15-pass-shards.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a control shows is needed, and the lines step 4's ruling replaces, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | this ticket's `status` in the index |

`.github/workflows/ci.yml` is not touched: the comment above the `quint` job (lines 183
to 189) stays true.

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm15-pass-shards` from the
   series base the maintainer names, once QM14 has merged there, and record its full
   commit id as `base`. The base must hold QM14: `git merge-base --is-ancestor` of
   QM14's merge, quoted with its exit status, and `run_verify` calls the check its
   hand-back names, where that hand-back says. `git ls-files .scratch/quint-model/`
   must list the README and this ticket. Run `just initialize` (network, authorised).
   Run `just check` on the untouched worktree and quote its last line, headed by the
   commit. With port 8822 shown free, after the probe's positive control, run
   `just verify-quint` and keep its whole output as `ai_tmp/qm15/baseline.log`, with
   its exit status: it is the baseline every later run is compared with. Its first
   line must name 28 properties, 9 witnesses and 10 mutants, and its last 21 runs. If
   the counts differ, a ticket landed in between: name it, and have the plan recompute
   every count this ticket states.
2. **Read and probe before writing.** No tracked file changes in this step. Work in
   `ai_tmp/qm15/`. Read everything under "Read these".
   - For claim F, cut the baseline's roster by the rule of point 2 by hand, run each
     of the four shards alone at the base's bound on port 8822 with the recipe's
     command less its `--server-endpoint`, each after the port probe, and quote each
     exit status, seconds and `State 0: Checking` line beside the whole pass's. Time
     the static checks of the baseline's run as well, the seconds before its first
     run starts, which nothing prints today, and say how they were measured.
   - For claim H, on a scratch copy of the model with `val ScratchSplit`, a top-level
     `and` of two conditions that hold, run by hand the one shard of the copy's 41
     properties that holds it, and quote its `State 0: Checking` line: one more than
     the names on the command line. This is the line a shard's own count would read.
   - Search QM06 to QM13 for each sentence, acceptance bullet and Verification line
     that names the pass line or the run count, and list each with the words that
     would replace it. A search of those files at `8ce53e2` for `properties hold for`,
     `verified in` and a run count found none; the list may be empty.
   - Read QM03's control builder in its hand-back (Verification, "The control
     builder"), and list each control's adaptation to this base: it was written for
     two mutants and a bound of 8, and no later ticket reran it.

   Write `ai_tmp/qm15/plan.md`:
   - the cutter's rule and the guard, with the four shard files for the base;
   - the outline of the runner's change against points 2, 3 and 5 to 8, and where in
     the static checks the cut and the guard run;
   - every line the recipe prints today beside the line it will print, the messages
     for a bad line of `verify.txt` among them;
   - each control of step 6 and how it is built;
   - the edit to each page in Files touched.
3. **Adversarial review** (checkpoint 1: `conformance` and `breakage`, per
   `tickets/CONVENTIONS.md` §14, over `ai_tmp/qm15/plan.md` with step 2's output,
   before any tracked file changes). Questions:
   - Can the recipe print the last line when a property was named in no pass run, or
     a pass run checked another number of state invariants than it named?
   - Is any member of a shard read from anywhere but the files the cutter wrote from
     the helper's list, and are the files the guard reads the files the runs read?
   - Can a pass run be made before the canary was violated through that instance?
   - Does any guarantee in the header of `scripts/verify-quint.sh` at the base have no
     counterpart in the plan?
   - Does anything lower a bound, shrink a domain, drop a run, edit the model, or
     change a witness's or a mutant's run?
   - Does the plan build anything of QM16 to QM19: a part, a receipt, a second
     recipe, a mutant shard, a CI job?
4. **Stop for the ruling.** **Stop** and put "Design proposed" to the maintainer, with
   the checkpoint's verdicts, step 2's measurements and any claim whose answer
   differed. Record the ruling on each of the eight points. Where it changes a
   recommended answer, edit the sentences it changes here, Verification's lines among
   them, and quote each under Departures.
5. **The recipe, green.** Add the helper's two subcommands, the runner's change and
   the line of `quint/verify.txt`. With port 8822 shown free, run `just verify-quint`
   and quote its whole output and exit status, headed by the commit and "with
   uncommitted changes". Compare with step 1's baseline: the same 40 names in the same
   order in the roster, the same twelve witnesses reached, each of the nineteen mutants
   caught by the property the baseline names, and the same `not mutation-tested:`
   line. Quote the four shards' seconds, from the copy with `pass-shards=4`, beside the
   baseline's pass, and the static
   checks' seconds, with the cut and the guard in them, beside step 2's (claim F). Run
   `sh -n scripts/verify-quint.sh`. The script uses no array, no `local` and no `[[`,
   as its header says, and the recipe runs once under `/bin/sh` on macOS, which is
   bash 3.2.
6. **Red: every new branch that fails closed.** Write `ai_tmp/qm15/make-controls.sh`,
   which takes a directory and builds in it each control marked "script" from `quint/`
   as step 5 left it. `quint/` is never edited. A control that trips an earlier check
   does not pass: its row's message is missing from the FAILED line, and that is a
   control to rebuild.

   | Control | Built how | The recipe must print |
   | --- | --- | --- |
   | A shard count of 0 | `pass-shards=0` in a copy's `verify.txt` | a message quoting the line |
   | A count given twice | a second `pass-shards` line | a message quoting the second line |
   | A count for no instance | `pachinko_none pass-shards=2` | `which the model does not have` |
   | More shards than items | `pass-shards=41` with 40 properties | `more shards than` |
   | A kind of line the recipe does not know | `pachinko_walk mutant-shards=2`, QM17's kind | `is of a kind this recipe does not know`, quoting the line |
   | A dropped name (the guard) | the guard run by hand on four shard files the cutter wrote from the helper's list, one name removed from one. Positive control: the untouched files pass | `is in no shard`, naming it |
   | A repeated name (the guard) | that name copied into a second file | `is in two shards`, naming it |
   | A foreign name (the guard) | `NoSuchProperty` added to one file | `is not in the list`, naming it |
   | No count | a copy whose `verify.txt` has no `pass-shards` line and a bound of 2 | `pass 1 of 1: 40 properties hold for 2 steps`, and then a witness `was not reached within 2 steps` |
   | A property that fails late | script: QM03's `ScratchLate`, adapted to the base's model as the plan lists, on a copy, `late-property`. QM03's builder defines it just before `Canary`, so it is the copy's last property, position 41, which the cut sends to shard 1 | `Canary violated`, then `violated on the unchanged model` under the label of the one shard that holds it, naming it, and no `verified in` line |
   | The same property in the last shard | script: a second copy, `late-last`, in which `ScratchLate` is defined where the cut puts it in shard 4, at a position of the roster that is a multiple of 4. The copy's roster line for shard 4 names it | `Canary violated`, then `pass 1 of 4`, `pass 2 of 4` and `pass 3 of 4` each holding, then `violated on the unchanged model` under the label `pass 4 of 4`, naming it, and no `verified in` line |
   | A property Apalache splits | script: `val ScratchSplit`, a top-level `and` of two conditions that hold, added to `pachinko` | `Apalache checked 43 state invariants, not 42`, from the canary, which names the copy's 41 properties and `Canary` |

   The last row shows what fires first. The canary names every property, so a split
   property fails the recipe before any shard's own count is read: no control reaches
   the per-shard `checked` through the recipe, and step 2's run by hand for claim H is
   what shows the line it would read. The two late rows show which names a run
   carries (point 6): the property is in the first shard on one copy and in the last
   on the other, and each copy must fail under its own shard's label, the one its
   roster names. The rows on the guard show that the guard refuses; that the runner
   calls it after every cut, on the files its runs read, is read at checkpoint 2. The
   branches without a row, each read at checkpoint 2:
   - in the runner: the per-shard count; the three counts of point 6; its call of the
     guard on the cut; a `pass-shards` line the loop lost, and an instance with no row in
     the count's file; a helper exit other than 0 and 1; a directory for the cut or for
     the runs' names that cannot be made; and a run's names that cannot be written;
   - in the helper, which the runner never gives such input: a count such as `04`; a
     list or a shard file that cannot be read, is empty, lacks its last newline or holds
     a line that is not a plain name; a list with a repeat; a name twice in one shard; a
     cut directory that is not empty; and a write error;
   - each of QM03's own lists, which this change keeps, with QM14's branch.

   Then rebuild QM03's red controls on the changed recipe (its ticket, step 6's table;
   its hand-back, Verification), since every one of them passes through the changed
   reading of `verify.txt` and those from the canary on run behind the rewritten pass.
   The plan lists each one's adaptation to this base: `mutants-empty` removes every
   patch the base has, and `nul-bound` uses the base's bound. Quote each: every one
   must still fail with its own message.
7. **Clean and timed.** Show that a run writes nothing in the worktree outside
   `_apalache-out/`: every file and directory whose change time is later than the run's start, since `git status` does not see a write inside an ignored directory (ruled at step 4).
   The shard files live in the recipe's temporary directory and go with it. Run the
   whole recipe three times and quote each total and each shard's seconds beside step
   1's baseline. If the recipe is measurably slower than the baseline, **stop** and ask;
   do not lower the bound or a domain on your own.
8. **Words.** Edit the script's header, the helper's docstring, the comment in
   `quint/verify.txt`, the `Justfile` comment and each page in Files touched, then run
   `just check-docs`. Decision 0022 gains what a green run now shows of the pass: every
   property named in exactly one of the instance's pass runs, by the guard on the cut
   and by each run's count; and that the count changes time and never what is
   checked.
9. **Adversarial review** (checkpoint 2: `conformance` and `breakage`, per
   `tickets/CONVENTIONS.md` §14, over `git diff "$base"...HEAD` plus the uncommitted
   changes, with `ai_tmp/qm15/make-controls.sh` and the output of steps 5 to 7, before
   the final commit). Questions:
   - For each row of step 6, does the recipe fail for the stated reason?
   - Is there a failing branch with no row and no line in the list of those read?
   - Does the runner call the guard after every cut, before any run, and do the pass
     runs read the very files the guard read? Could the cutter and the guard share a
     fault that drops a name from both?
   - Can a command in the new code fail and the script go on, or the helper write a
     shard file on a refusal?
   - Is any line the recipe printed before, which a `todo` ticket or a page matches,
     changed without being listed in the plan? Do the witnesses' and the mutants'
     lines differ from the baseline in anything but seconds and ports?
   - Does the new code reach the network, write outside the temporary directory, or
     start a process other than the helper and `just quint`?
   - Would the script behave the same under dash on the runner as under bash 3.2?
   - Does every page agree on what `quint/verify.txt` holds and what the pass is?
10. **Commit, hand back, and the CI figure.** Commit the work. Rerun Verification and
    quote it, headed by the full commit id. Set `status: done` here and in the README's
    index, write the hand-back notes, and commit the record. Then run `just check` once
    more, on the record's commit, and show its last line and an empty
    `git status --short`. Before asking to push, run `git fetch origin` (network,
    authorised), merge or rebase onto the series base, rerun `just check` and
    Verification, and requote both (`tickets/CONVENTIONS.md` §11, "Green"; shared rule
    13). If the merge or rebase changed a file under Files touched, checkpoint 2 did
    not see that change: show its diff and ask whether it is reviewed first. **Stop**
    before pushing or opening a pull request: both need authorisation
    (`tickets/CONVENTIONS.md` §11, "Separately authorised actions"), and claim 12's CI
    half needs them. Once a push is authorised and the `quint` job has run, record
    under "In CI" its URL, the commit it tested, the job's duration and the recipe's
    last line. If the job ran into its 60-minute timeout, or failed for a reason the local
    runs did not show, **stop**.

## Acceptance criteria

- `just verify-quint` exits 0 on the committed `quint/`. Its quoted output shows the
  bound; the roster, which holds the baseline's 40 names in the baseline's order;
  `Canary` violated once; one pass run; the line
  `40 properties hold for 6 steps, in 1 pass run`; the twelve witnesses reached; the
  nineteen mutants each caught by the property the baseline names; and the last line
  with 33 runs. On a copy that differs only in `pass-shards=4` it shows four shard
  lines, each holding every fourth name of the roster from its own position; four pass
  runs of ten properties each; `40 properties hold for 6 steps, in 4 pass runs`; and 36
  runs.
- The stubbed control refuses a pass loop that gives a run names from another shard and
  so leaves a property out. Every property is named in exactly one pass run that held,
  as the loop passed the names. Two shards exchanged whole are not refused: no property
  is lost, and two labels are wrong.
- A dropped property fails the guard on a shard file, quoted with its exit status and
  the property's name on the FAILED line, after the untouched files passed; and so do
  a repeated and a foreign name.
- A property Apalache splits in two fails the recipe at the canary's count, quoted;
  step 2's run by hand shows the count a shard holding it would be checked against;
  and the hand-back says that the per-shard count is read and not run through the
  recipe.
- A property that fails late fails the recipe under the label of the shard that holds
  it, after `Canary violated`, with no `verified in` line. On the second copy that
  shard is the last, `pass 4 of 4`, and the three shards before it are printed as
  holding.
- Each other row of step 6 makes the recipe exit 1 with its message, quoted with its
  exit status, and each of QM03's controls, rebuilt on this base as the plan lists,
  still fails with its own.
- Every `verify` the recipe ran used a port the OS had just assigned, and no line of
  any log names port 8822.
- `quint/pachinko.qnt`, every patch, `pyproject.toml` and `.github/workflows/ci.yml` are
  unchanged, and the bound in `quint/verify.txt` is the base's: the diff of
  `quint/verify.txt` adds one line and comment lines only.
- The whole recipe's local total is quoted three times beside the baseline's, with
  each shard's seconds on the copy. The
  job's duration in CI is recorded with its URL and commit, or the hand-back says the
  push was not authorised and that claim 12's CI half is open.
- Decision 0022 and every page in Files touched describe the count line, the cut and
  the guard, and `just check-docs` passes.
- Each of claims 12, F and H has its outcome recorded with what settled it.
- The ruling on each of the eight design points is recorded, with every sentence it
  changed here, and the sentences of `todo` tickets that step 2 listed are under
  "Handed back".
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` first on `PATH`, with `base` set to the commit step 1
recorded, or after a merge of the series base to the tip merged, and with port 8822
free. `ai_tmp/qm15/baseline.log` is step 1's and
`ai_tmp/qm15/make-controls.sh` is step 6's. The counts are the base's as step 1
recounted them, and the subcommands' names and the lines are points 2, 5 and 8's; where
step 1's recount or step 4's ruling changed one, the plan lists the replacement and
Departures quotes it.

```sh
# QM15's Verification, for a committed quint/verify.txt that holds
# `pachinko_walk pass-shards=1`.
# Two green runs: quint/ in one shard, and a scratch copy in four, on which the shards
# are checked and from which every control is built.
# Run it as `base=<step 1's commit> sh ai_tmp/qm15/verification-1.sh`, from the
# repository's root, with .pixi/envs/default/bin first on PATH and port 8822 free.
# QM15_BEFORE_COMMIT=1 runs it before the commit: it skips the two clean-tree checks
# and the block that reads the committed diff, and nothing else, and says so.
# After a merge of the series base, set base to the tip merged: the committed diff
# would otherwise hold what that merge brought.
set -eu
before=${QM15_BEFORE_COMMIT:-0}
case $before in 0 | 1) ;; *) echo "QM15_BEFORE_COMMIT is '$before', not 0 or 1"; exit 2 ;; esac
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
git merge-base --is-ancestor "$base" HEAD
# clean: the tree holds no change; skipped, out loud, before the commit.
clean() {
    status=$(git status --short)
    if [ "$before" -eq 1 ]; then
        printf 'SKIPPED before the commit: the clean-tree check. Uncommitted changes:\n%s\n' "$status"
    else
        test -z "$status"
    fi
}
clean
command -v python
test -f ai_tmp/qm15/baseline.log
test -f ai_tmp/qm15/make-controls.sh
test -f ai_tmp/qm15/miswire-control.sh
grep -Fx 'pachinko_walk pass-shards=1' quint/verify.txt
grep -Fx 'pachinko_walk max-steps=6' quint/verify.txt
out=ai_tmp/qm15/verify
controls=$out/controls
g=$out/guard
rm -rf "${out:?}"
mkdir -p "$controls" "$g/cut" "$g/cut41"
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 40 properties, 12 witnesses, 19 mutants'

# order <log>: the shards' roster lines (their names cut), Canary, the pass runs and
# the FAILED line, in the order printed, seconds and ports aside.
order() {
    grep -E '^verify-quint: (FAILED: |pachinko_walk: (Canary |pass [0-9]+ of [0-9]+: ))' "$1" |
        sed -E "s/(: properties: ).*/\1.../; s/ $run\$//"
}
# in_order <shards> <size>...: what `order` prints when the first runs held, one a size.
in_order() {
    io_n=$1
    shift
    io_j=1
    while [ "$io_j" -le "$io_n" ]; do
        echo "verify-quint: pachinko_walk: pass $io_j of $io_n: properties: ..."
        io_j=$((io_j + 1))
    done
    echo 'verify-quint: pachinko_walk: Canary violated'
    io_j=1
    for io_s do
        echo "verify-quint: pachinko_walk: pass $io_j of $io_n: $io_s properties hold for 6 steps"
        io_j=$((io_j + 1))
    done
}
# same <log> <dir>: the counts, the roster, the witnesses, the mutants and the untested
# list, seconds and ports aside, with <dir> read as quint.
same() {
    sed -E 's/ \([0-9]+ s, port [0-9]+\)$//' "$1" | sed "s|^verify-quint: $2: 1 instance|verify-quint: quint: 1 instance|" |
        grep -E ' reached$|: caught by |; properties: |: not mutation-tested: |^verify-quint: quint: 1 instance'
}
same ai_tmp/qm15/baseline.log quint >| "$out/same.baseline"
test "$(wc -l < "$out/same.baseline")" -eq 34

# whole <dir> <shards> <size> <runs> <word>: one green run of the whole recipe on <dir>,
# its pass in <shards> runs of <size> properties, <runs> runs in all. Files: $out/<shards>.*
whole() {
    o=$out/$2
    if just verify-quint "$1" >| "$o.log" 2>&1; then st=0; else st=$?; fi
    echo "whole, $1, $2 pass $5: exit $st"
    test "$st" -eq 0
    cat "$o.log"
    logged "$@"
}
# logged <the same>: what that run's log must hold.
logged() {
    o=$out/$2
    head -n 1 "$o.log" | grep -Fx "verify-quint: $1: $counts"
    grep '^verify-quint: pachinko_walk: max-steps 6; properties: ' "$o.log" >| "$o.roster"
    test "$(wc -l < "$o.roster")" -eq 1
    sed 's/^.*; properties: //' "$o.roster" | tr ' ' '\n' >| "$o.names"
    test "$(wc -l < "$o.names")" -eq 40
    sizes=''
    k=1
    while [ "$k" -le "$2" ]; do
        # The shard as the roster's positions give it, beside the shard as printed.
        awk -v k="$k" -v n="$2" '(NR - 1) % n + 1 == k' "$o.names" >| "$o.shard.$k"
        test "$(wc -l < "$o.shard.$k")" -eq "$3"
        grep "^verify-quint: pachinko_walk: pass $k of $2: properties: " "$o.log" >| "$o.line.$k"
        test "$(wc -l < "$o.line.$k")" -eq 1
        sed 's/^.*: properties: //' "$o.line.$k" | tr ' ' '\n' | cmp - "$o.shard.$k"
        grep -Ex "verify-quint: pachinko_walk: pass $k of $2: $3 properties hold for 6 steps $run" "$o.log"
        sizes="$sizes $3"
        k=$((k + 1))
    done
    # Each label once, in order: the shards' roster lines, Canary, then the pass runs.
    in_order "$2" $sizes >| "$o.in_order"
    order "$o.log" >| "$o.order"
    cmp "$o.order" "$o.in_order"
    grep -Fx "verify-quint: pachinko_walk: 40 properties hold for 6 steps, in $2 pass $5" "$o.log"
    test "$(grep -Ec " reached $run\$" "$o.log")" -eq 12
    test "$(grep -Ec ": caught by [A-Za-z0-9_]+ $run\$" "$o.log")" -eq 19
    test "$(grep -Ec ", port [0-9]+\)\$" "$o.log")" -eq "$4"
    if grep -F ', port 8822)' "$o.log"; then exit 1; else test "$?" -eq 1; fi
    tail -n 1 "$o.log" | grep -Ex "verify-quint: $1: verified in [0-9]+ s: $counts, $4 runs"
    same "$o.log" "$1" >| "$o.same"
    cmp "$out/same.baseline" "$o.same"
}

# Green, and nothing beside it.
just check-quint
whole quint 1 40 33 run
# Four shards, on a scratch copy of quint/ whose only difference is the count's row. The
# Justfile says only a run on quint is evidence, so this shows the cut, not the model.
src=$out/four
cp -R quint "$src"
sed 's/^pachinko_walk pass-shards=1$/pachinko_walk pass-shards=4/' quint/verify.txt >| "$src/verify.txt"
if diff -r quint "$src" >| "$out/four.diff"; then exit 1; else test "$?" -eq 1; fi
# The whole diff, so that no second difference, a binary file's included, goes unseen.
tr '\n' '|' < "$out/four.diff" | grep -Ex "diff -r quint/verify.txt $src/verify.txt\|[0-9]+c[0-9]+\|< pachinko_walk pass-shards=1\|---\|> pachinko_walk pass-shards=4\|"
whole "$src" 4 10 36 runs

# The guard, by hand, on shard files the cutter wrote from the helper's own list.
h=scripts/verify-quint-model.py
just quint parse quint/pachinko.qnt --out="$g/model.json"
python -I -B "$h" lists "$g/model.json" "$g/lists"
sed -n 's/^property //p' "$g/lists" >| "$g/properties"
cmp "$g/properties" "$out/4.names"
python -I -B "$h" cut "$g/properties" 4 "$g/cut"
/bin/ls "$g/cut" | tr '\n' ' ' | grep -Fx '1 2 3 4 '
for k in 1 2 3 4; do
    cmp "$g/cut/$k" "$out/4.shard.$k"
done
python -I -B "$h" partition "$g/properties" "$g/cut/1" "$g/cut/2" "$g/cut/3" "$g/cut/4"
echo "partition, untouched: exit $?"
# guard <name> <text> <shard files>: the guard refuses the files and says <text>.
guard() {
    gd_name=$1
    gd_text=$2
    shift 2
    if python -I -B "$h" partition "$g/properties" "$@" >| "$g/$gd_name.out" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$gd_name" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$g/$gd_name.out" >| "$g/$gd_name.failed"
    grep -F -- "$gd_text" "$g/$gd_name.failed"
}
IFS= read -r dropped < "$g/cut/2"
sed 1d "$g/cut/2" >| "$g/dropped.2"
if cmp -s "$g/cut/2" "$g/dropped.2"; then exit 1; else test "$?" -eq 1; fi
guard dropped 'is in no shard' "$g/cut/1" "$g/dropped.2" "$g/cut/3" "$g/cut/4"
grep -Fw -- "$dropped" "$g/dropped.failed"
{ cat "$g/cut/3"; printf '%s\n' "$dropped"; } >| "$g/twice.3"
guard twice 'is in two shards' "$g/cut/1" "$g/cut/2" "$g/twice.3" "$g/cut/4"
grep -Fw -- "$dropped" "$g/twice.failed"
{ cat "$g/cut/4"; printf 'NoSuchProperty\n'; } >| "$g/foreign.4"
guard foreign 'is not in the list' "$g/cut/1" "$g/cut/2" "$g/cut/3" "$g/foreign.4"
grep -Fw 'NoSuchProperty' "$g/foreign.failed"
if python -I -B "$h" cut "$g/properties" 41 "$g/cut41" >| "$g/cut41.out" 2>&1; then st=0; else st=$?; fi
echo "cut 41: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$g/cut41.out" | grep -F 'more shards than'
/bin/ls -A "$g/cut41" >| "$g/cut41.ls"
test ! -s "$g/cut41.ls"

# The pass loop, taken out of the runner, with a run given the wrong names. Only with
# the addition to point 6: without that ruling these two lines go.
sh ai_tmp/qm15/miswire-control.sh scripts
echo "miswire-control: exit $?"

# Red, through the recipe. red <name>: runs it on the copy and keeps its exit status.
red() {
    if just verify-quint "$controls/$1" >| "$controls/$1.log" 2>&1; then rd_st=0; else rd_st=$?; fi
    echo "$rd_st" >| "$controls/$1.st"
}
# refused <name> <text>: that run exited 1 with one FAILED line, which says <text>.
refused() {
    st=$(cat "$controls/$1.st")
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    test "$(wc -l < "$controls/$1.failed")" -eq 1
    grep -F -- "$2" "$controls/$1.failed"
}
# line_of <name> <row>: the number of the one line of the copy's verify.txt that is <row>.
line_of() {
    grep -nFx -- "$2" "$controls/$1/verify.txt" >| "$controls/$1.row"
    test "$(wc -l < "$controls/$1.row")" -eq 1
    num=$(cut -d: -f1 "$controls/$1.row")
}

cp -R "$src" "$controls/zero-shards"
sed 's/^pachinko_walk pass-shards=4$/pachinko_walk pass-shards=0/' "$src/verify.txt" >| "$controls/zero-shards/verify.txt"
line_of zero-shards 'pachinko_walk pass-shards=0'
red zero-shards
refused zero-shards "verify.txt line $num gives pachinko_walk a count of 0 pass shards: 'pachinko_walk pass-shards=0'"

cp -R "$src" "$controls/twice-shards"
printf 'pachinko_walk pass-shards=2\n' >> "$controls/twice-shards/verify.txt"
line_of twice-shards 'pachinko_walk pass-shards=2'
red twice-shards
refused twice-shards "verify.txt line $num gives pachinko_walk a second count of pass shards: 'pachinko_walk pass-shards=2'"

cp -R "$src" "$controls/none-shards"
printf 'pachinko_none pass-shards=2\n' >> "$controls/none-shards/verify.txt"
red none-shards
refused none-shards 'pachinko_none, which the model does not have'

cp -R "$src" "$controls/more-shards"
sed 's/^pachinko_walk pass-shards=4$/pachinko_walk pass-shards=41/' "$src/verify.txt" >| "$controls/more-shards/verify.txt"
line_of more-shards 'pachinko_walk pass-shards=41'
red more-shards
refused more-shards '41 is more shards than the 40 names in'

# QM17's kind of line, which this recipe does not know yet.
cp -R "$src" "$controls/mutant-shards"
printf 'pachinko_walk mutant-shards=2\n' >> "$controls/mutant-shards/verify.txt"
line_of mutant-shards 'pachinko_walk mutant-shards=2'
red mutant-shards
refused mutant-shards "verify.txt line $num is of a kind this recipe does not know, 'mutant-shards': 'pachinko_walk mutant-shards=2'"

# ordered <name>: `order` of that run's log is what standard input says.
ordered() {
    cat >| "$controls/$1.in_order"
    order "$controls/$1.log" >| "$controls/$1.order"
    cmp "$controls/$1.order" "$controls/$1.in_order"
}
# No count means one shard. The bound of 2 is the copy's alone: it stops the run at
# the first witness deeper than two steps, after the one pass run has printed.
cp -R "$src" "$controls/no-count"
grep -v '^pachinko_walk pass-shards=' "$src/verify.txt" |
    sed 's/^pachinko_walk max-steps=6$/pachinko_walk max-steps=2/' >| "$controls/no-count/verify.txt"
grep -Fx 'pachinko_walk max-steps=2' "$controls/no-count/verify.txt"
if grep '^pachinko_walk pass-shards=' "$controls/no-count/verify.txt"; then exit 1; else test "$?" -eq 1; fi
red no-count
refused no-count 'was not reached within 2 steps'
grep -Ex "verify-quint: pachinko_walk: pass 1 of 1: 40 properties hold for 2 steps $run" "$controls/no-count.log"
{ in_order 1 40 | sed 's/ for 6 steps$/ for 2 steps/'; cat "$controls/no-count.failed"; } | ordered no-count

# The slow ones side by side: none of their seconds is quoted. Each leaves its status
# in a file, and `refused` needs the file; a worker that could not write it fails here.
sh ai_tmp/qm15/make-controls.sh "$controls" "$src"
pids=''
for name in late-property late-last split-property; do
    red "$name" &
    pids="$pids $!"
done
for pid in $pids; do
    wait "$pid"
done
# late <name> <k> <size>...: ScratchLate is in shard k of the copy's roster, and the log
# holds, in this order and nothing more: the roster's four labels, Canary, each shard
# before k held, with its size, and the FAILED line under k's label.
late() {
    lt=$1
    k=$2
    shift 2
    violated="FAILED: pachinko_walk: pass $k of 4: violated on the unchanged model: ScratchLate"
    refused "$lt" "$violated"
    grep -E '^verify-quint: pachinko_walk: pass [0-9]+ of [0-9]+: properties: (.* )?ScratchLate( |$)' "$controls/$lt.log" >| "$controls/$lt.shard"
    test "$(wc -l < "$controls/$lt.shard")" -eq 1
    grep "^verify-quint: pachinko_walk: pass $k of 4: " "$controls/$lt.shard"
    { in_order 4 "$@"; echo "verify-quint: $violated"; } >| "$controls/$lt.in_order"
    order "$controls/$lt.log" >| "$controls/$lt.order"
    cmp "$controls/$lt.order" "$controls/$lt.in_order"
    if grep -F 'verified in' "$controls/$lt.log"; then exit 1; else test "$?" -eq 1; fi
}
# 41 names in four shards: 11, 10, 10 and 10.
late late-property 1
late late-last 4 11 10 10
refused split-property 'pachinko_walk: Apalache checked 43 state invariants, not 42'
# At the canary: no Canary line and no pass run before it.
{ in_order 4 | sed '$d'; cat "$controls/split-property.failed"; } | ordered split-property

# added_only <old> <new>: <new> is <old> with the one row and comment lines added.
added_only() {
    if diff "$1" "$2" >| "$out/verify.txt.diff"; then exit 1; else test "$?" -eq 1; fi
    test "$(grep -cFx '> pachinko_walk pass-shards=1' "$out/verify.txt.diff")" -eq 1
    if grep -Ev '^[0-9]+a[0-9,]+$|^> #|^> pachinko_walk pass-shards=1$' "$out/verify.txt.diff"; then exit 1; else test "$?" -eq 1; fi
}
if [ "$before" -eq 1 ]; then
    echo 'SKIPPED before the commit: the committed diff of quint/, pyproject.toml and .github'
else
    # The model, the patches, the gate's list and CI are as the base has them.
    if git diff --quiet "$base"...HEAD -- quint/verify.txt; then exit 1; else test "$?" -eq 1; fi
    from=$(git merge-base "$base" HEAD)
    git show "$from:quint/verify.txt" >| "$out/verify.txt.old"
    git show HEAD:quint/verify.txt >| "$out/verify.txt.new"
    added_only "$out/verify.txt.old" "$out/verify.txt.new"
    git diff --quiet "$base"...HEAD -- quint/pachinko.qnt quint/mutants pyproject.toml .github
fi

just check-docs
just check
clean
if [ "$before" -eq 1 ]; then
    echo 'verification-1: passed BEFORE THE COMMIT, without the clean-tree checks and the committed diff'
else
    echo 'verification-1: passed in full'
fi
```

Each `if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and
each follows its positive control: the `verified in` line and the port lines are
matched in the whole run's log first, and the `pass-shards` line is matched in
`quint/verify.txt` before the copy without it is searched. The first `git diff --quiet`
shows that the comparison sees a changed file before the second passes on the
unchanged ones. `refused` and `guard` look for their text on the recipe's or the
helper's own `verify-quint: FAILED:` line, as QM03's `refuses` does, and print the exit
status. The `cmp` of `dropped.2` shows that the doctored file is not the original, so a
`sed` that removed nothing is not read as a control. The loop over the shards compares
the printed shard with every fourth name of the printed roster, so it checks the rule
of point 2 on the recipe's own output, and the guard block then shows that the helper's
list and its cut are those same names. `late`
pins the shard that holds `ScratchLate`, requires the FAILED line to carry that shard's
label, and compares the order of the roster, the canary line, each earlier shard's line
and the failure. The rest of QM03's controls, the timings and the CI run are quoted in
steps 6, 7 and 10 and not rerun here. The script replaced the ticket's own at step 4,
for the recount, the ruled count and checkpoint 1's findings (Departures).

## Hand-back notes

### Base and branch

- Branch `ticket/qm15-pass-shards`, in its own worktree.
- `base`, step 1's commit: `e3744d18f36b3c07fb3d1b4ca8a4979b67735f5e`, the tip of
  `origin/quint-spec` the maintainer named. It holds QM14's merge, `fc239f2`:
  `git merge-base --is-ancestor fc239f2 HEAD`, exit 0. `run_verify` calls `server_up`
  where QM14's hand-back says.
- QM05 landed in between (pull request 65, merged 2026-12-05), so the counts are 40
  properties, 12 witnesses, 19 mutants and 33 runs, not 28, 9, 10 and 21. The plan
  recomputed every count.
- Commits: `633326b`, the work; `deba405`, the merge of `origin/quint-spec` at
  `a964e7a91f54cf7aa8a0b48a2f4cb841f06c528f`, which brought T49's change to the model and
  pull request 74; `8df0e06`, a clause that merge dropped; `5cc904d`, three corrections
  from the code review. The record's commit follows.

### Baseline

At `e3744d18f36b3c07fb3d1b4ca8a4979b67735f5e`, untouched:

- `just check`: exit 0, last line `All checks passed and the worktree is unchanged.`
- The probe: `positive control (port 60062 bound): busy`, then `port 8822: free`.
- `just verify-quint`: exit 0, 33 runs, 1276 s, 737 s of it the pass. The machine's load
  rose to about 29 for part of it, and the witnesses took 208 s, against 135 s to 141 s
  in five later runs.

```text
verify-quint: quint: 1 instance, 40 properties, 12 witnesses, 19 mutants
verify-quint: pachinko_walk: 40 properties hold for 6 steps (737 s, port 60141)
verify-quint: quint: verified in 1276 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs
```

### Claims

- **12, locally: holds, as far as these runs can show.** The committed recipe makes the
  33 runs it made, and its one pass run names the same 40 properties in the same order.
  Its time lies on both sides of the baseline's on the same model, and at or under T49's
  two runs of the old recipe on the merged model ("Time budget"). One baseline run cannot
  settle a few per cent (checkpoint 2, C07). **In CI: holds in one run**, 53 of the job's 60
  minutes; see "In CI".
- **F: the shards agree with the whole pass, and cost more.** By hand at `e3744d1` on port
  8822, each of four shards of ten exited 0 with `State 0: Checking 10 state invariants`,
  in 136, 159, 206 and 440 s. Another worktree's verify ran beside the last two; run again
  without one they took 214 and 448 s. That is 957 s against 737 s whole, 30% more; light
  scratch work overlapped part of the second timing. Through the recipe, on the copy:
  147, 147, 174 and 399 s, 867 s in all, on the merged model, where the
  pass whole took 780 s in the run just before. The static checks took 37.5 s to the first printed
  line at the base, and 40.2 s and 42.6 s with the cut and the guard, by stamping each
  line of output as it came.
- **H: holds.** By hand at `e3744d1`, a shard of 11 names with `ScratchSplit` among them
  printed `State 0: Checking 12 state invariants`, exit 0, 150 s. Through the recipe the
  canary's count fails first, so no control reaches a shard's own count: it was read, not
  run.

### Design rulings

The maintainer, 2026-12-07, at step 4's Stop, by question dialog, with no tracked file
changed:

1. `pass-shards=1` lands and stays until QM18; four shards run on a scratch copy.
2. Claim 12 becomes "no slower than the base": no added `verify` run and no measurable
   time in the committed recipe, and the CI job inside its 60-minute timeout. A limit per
   job is QM18's.
3. Point 6 gains a check by name after an instance's last shard, with its stubbed control.
4. Points 1 to 8 are accepted as recommended, apart from point 3's count (ruling 1) and
   point 6's addition (ruling 3), with the counts updated for QM05. Step 7 uses the
   stricter check of written files.

### Checkpoint 1: the plan

Codex, `codex exec -m gpt-6.2-sol -s read-only`, over `ai_tmp/qm15/plan.md`, the drafts and
step 2's output, at `e3744d1`. Both lenses exit 0. Triage by a fresh subagent. 18 findings,
all valid, none high, so one round. All were applied to the plan, the drafts and the
control scripts, apart from what the table says.

| Findings | Severity | Outcome |
| --- | --- | --- |
| B01, C01: the guard approves files the runs open later | medium | the check by name (ruling 3) |
| B02: a run given another shard's names passes every count | medium | the same, and `miswire-control.sh` |
| B03, C06: a refused cut can remove a file it did not make | low | a path is recorded once its exclusive open succeeded |
| B04, B05: two drivers hide a failed command | medium | both check every status |
| B06, C02: the timings cannot settle the CI claim | medium | shards timed again; rulings 1 and 2. The merge commits CI tested are not recorded |
| B07, C03: one shard needs its own Verification | medium | written |
| B08, C07: controls that match too little | low | the message, the line's number and the whole diff are matched |
| B09: `git status` misses a write in an ignored directory | low | `written.sh` |
| C04, C05: the late controls' order, and running before the commit | medium | `late` compares the order; `QM15_BEFORE_COMMIT` |
| C08, C09: the list for `todo` tickets; labels on port messages | low | handed back below; the plan's wording |

### Checkpoint 2: the diff

Codex, `codex exec -m gpt-6.2-sol -s read-only`, over the uncommitted diff at `e3744d1` with
the controls' output, before `633326b`. Both lenses complete. Triage and fixes by a fresh
subagent. 21 findings, none high, so one round.

| Findings | Severity | Verdict | Outcome |
| --- | --- | --- | --- |
| B01, C02: a failed read of the count becomes 1 | medium | valid | `shard_count` starts empty and fails without a row; a lost `pass-shards` line fails. Run on extracted functions, not through the recipe |
| B02, C01: two shards exchanged whole pass | medium | valid in part: no property is lost, two labels are wrong | point 6 and the acceptance bullet say so |
| B03, C06: the audit of written files failed on its own stamp | medium | valid | fixed, and rerun at `deba405` |
| B04: the base may not be an ancestor | medium | valid in part | checked |
| B05, C03: a failed cut can leave a file | low, medium | valid | the docstring and point 2 say so; the runner stops either way |
| B06, C05: branches missing from the list | low | valid | listed; a control for `mutant-shards=2` |
| B07, B08, B09: loose checks in Verification | low | valid | tightened |
| B10, C08: pages that disagree on the pass | medium, low | valid | reworded |
| B11, C09: stale text in this ticket | low | valid | reworded |
| B12: Verification needs scripts a clone lacks | low | valid | both scripts are quoted whole below |
| C04: a Python that fails to start leaves no FAILED line | low | valid, the same at the base | handed back |
| C07: one baseline run is a weak comparison | medium | valid in part | claim 12 says so |

Not seen by this checkpoint: the merge's resolutions in `repository-map.md` and
`commands.md`, `8df0e06` and `5cc904d`. A Claude Code review of the branch at `deba405`
found no correctness bug. It gave five findings: three are `5cc904d`, one is handed back (`quality-gates.md`),
and one was that this record was not written yet.

### Time budget

Whole runs of the recipe on `quint/`, each exit 0 and 33 runs. "Old" is the recipe without
QM15. The last two old rows are quoted from T49's hand-back, whose cargo gates ran beside
the first.

| Recipe | Model | Commit | Total | Pass |
| --- | --- | --- | --- | --- |
| old | QM05's | `e3744d1`, the baseline | 1276 s | 737 s |
| new | QM05's | `e3744d1` with uncommitted changes | 1318 s | 841 s |
| new | QM05's | the same | 1260 s | 773 s |
| new | QM05's | the same | 1298 s | 833 s |
| new | QM05's | the same, in Verification before the commit | 1201 s | 731 s |
| old | T49's | `e3744d1` with T49's changes | 1519 s | 1008 s |
| old | T49's | T49's second run | 1515 s | 1026 s |
| new | T49's | `deba405`, the audit | 1497 s | 1006 s |
| new | T49's | `deba405`, Verification's first try | 1317 s | 849 s |
| new | T49's | `5cc904d`, Verification | 1237 s | 780 s |

The same pass run on the same model took from 731 s to 841 s, and on
T49's from 780 s to 1026 s, so a few per cent cannot be read from these. The baseline's pass is
near the fast end, and its witnesses are about 70 s slower than any other run's, under load. Other
agents used the machine throughout.

The copy with `pass-shards=4`, at `5cc904d`: shards 147, 147, 174, 399 s, 1321 s in all, 36 runs.
Before the commit, on QM05's model: 156, 169, 242 and 413 s, 1549 s in all.

### In CI

The maintainer authorised the push and the pull request, number 78, on 2026-12-08, with no
further round of checkpoint 2. `quint-spec` had moved to `05f891d` by then: T43's documents
and tickets alone, which merge cleanly, so nothing was merged or rerun here.

- Run: <https://github.com/BiscuitBin/pachinko/actions/runs/48138073188>, every job green.
- Tested: `bd82d116d278ba11d63e248bd4dc5a47a00c3e75`, the merge of
  `fae1bb8ea9d50cfb630ee58be9c94509225148a9` into
  `05f891da77eff90a3e8b919ddbbc95bda1aa9da0`.
- The `quint` job: success in 3186 s, 53 minutes 6 seconds of its 60. Its pass and its
  last line:

```text
verify-quint: pachinko_walk: pass 1 of 1: 40 properties hold for 6 steps (2175 s, port 39545)
verify-quint: quint: verified in 3093 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs
```

That leaves 414 s, and the next job may not fit. With T49's model and the recipe without
QM15, four `quint` jobs on 2026-12-08 took 2204 s (run 48131516789), 2889 s (48137173065),
3368 s (47992282390) and the whole 60 minutes: run 47987824449, on T49's branch, was
stopped in its mutants by `The job has exceeded the maximum execution time of 1h0m0s`. So
QM15's job is inside the range the old recipe gives, and the timeout is too near for this
model with or without QM15. Handed back with ruling 1.

Before QM15, ten successful `quint` jobs since QM05 merged took 1831, 2324, 2351, 2585, 2599,
2790, 2850, 2866, 3087 and 3418 s (30.5 to 57 minutes of the 60). The slowest is
<https://github.com/BiscuitBin/pachinko/actions/runs/47745240190>, 2250 s of it the pass. The
merge commits those runs tested were not recorded. All ten started before T49 merged.

### After the hand-back: the timeout, and T45's model

At `21f0a4e0f5002f3d5689998bc3d059fe45a029f2`, which added the section above, CI's `quint`
job did not finish. Run 48177370219 was cancelled at its 60-minute limit on 2026-12-08, in
the mutants: the 40 properties had held for 6 steps in 2638 s, the 12 witnesses were
reached and 12 of the 19 mutants caught. No run had failed. Every other job `check` needs
was green. On the same day the maintainer ruled that pull request 78 merges despite it.

T45 had merged into `quint-spec` by then, so the pull request conflicted in
`quint/verify.txt`. At `fa8a9af`, the merge of `a4c07fe`, the file holds T45's
`max-steps=5` and its comment, and this ticket's `pass-shards=1`. The lines this ticket
adds and removes are the same against the new base as against the old one, sorted and
compared. The merged model has 36 properties, 10 witnesses and 18 mutants, so the recipe
makes 30 runs, and 33 with four shards. Every other count in this ticket is of the model
it was built on.

Verification was not run again, and `make-controls.sh` cannot run on this model: it pins
`max-steps=6`, the joins and 40 names. In its place the whole recipe ran on two scratch
copies of `quint/` at 4 steps, side by side, one with one shard and one with four. Each
exited 0, and the two logs name the same catches:

```text
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 1 pass run
verify-quint: ai_tmp/qm15/low/s1: verified in 662 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 30 runs
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
verify-quint: ai_tmp/qm15/low/s4: verified in 713 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 33 runs
```

The recipe did not run on `quint/` at 5 steps here. T45's hand-back has that run, with the
recipe as it was before this ticket.

The commit that adds this section also corrects three lines. Decision 0022's "Today the
bound is" and the `quint/verify.txt` row of `docs/reference/configuration.md` said 6, and
the job table of `docs/reference/quality-gates.md` gave the `quint` job twenty minutes,
where it has 90. All three were false on `quint-spec` before the merge.

### Departures

1. **PATH.** `just initialize` failed at `check-toolchain` until `~/.cargo/bin` came before
   pixi's `cargo`, and once more on a dropped Apalache download; the next try passed.
2. **This ticket's text, for step 4's rulings and the recount.** Point 3 and the Goal:
   `pass-shards=4` became 1, with four on a copy. Point 6: 24 runs became 33, and 36 with
   four shards; shards of seven became ten; "The names the runs carried" is new. Claim 12
   became ruling 2. Step 6: 29, 28 and position 29 became 41, 40 and 41, and
   `checked 31 state invariants, not 30` became `43, not 42`. Step 7:
   `git status --short --ignored` became every file by its change time, and the estimate
   for CI became a stop if the recipe is measurably slower. Step 10: 15 minutes became the
   60-minute timeout. Acceptance: 28 became 40, and the estimate for CI went.
3. **This ticket's text, for checkpoint 2.** Point 2 (what a write error leaves); point 6
   and an acceptance bullet (what the check by name does not see); steps 2 and 5 (counts);
   step 6 (the `mutant-shards=2` row, and the branches without a row); the Open
   point on the count and CI's one job (settled).
4. **Verification's block is replaced whole**, for one committed shard, four on a copy and
   the findings above.
5. **The merge came before the final Verification**, not after a first one, so
   Verification ran in full on the merged tree only. `base` was `a964e7a` there.
   `baseline.log` is still `e3744d1`'s: its names, catches and lines are compared, and T49
   changed none.
6. **`make-controls.sh` after the merge.** Its self-check of `edits-property` compared hunk
   line numbers, which T49's longer model moved; it now ignores them.
7. **Two failed starts of the final Verification.** At `deba405` it exited 1: on the copy,
   after all four shards had held, the third witness run printed
   `did not start: the Apalache server Quint launched on localhost:64299 could not bind`.
   That is the port race QM14 reports, with its advice to run the recipe again. The second
   start lacked pixi's `PATH` and stopped before any run. The run quoted below is the
   third, whole.
8. **After `deba405`** one detail line of `scripts/verify-quint.sh`, printed after a failed
   cut, changed. The audit and QM03's controls were not run again for it.
9. **`develop-locally.md`** now says the recipe takes twenty minutes or more, not a few: QM05
   made the old words false, in a sentence this ticket was already editing.

### Handed back

For the maintainer. None of these files was edited.

Rulings owed:

1. What replaces "15 of 20 minutes" per job, once QM18 splits the job.
2. Where the shards are sized: before or inside QM18, or in QM19 after QM18 lands with
   longer jobs. By QM18's own table the heaviest of four takes 14.8 to 17.3 minutes.
3. What QM19 is now that QM05 has merged.
4. Whether "No new committed mutant ... while CI time is open" (QM22, lines 102 to 106)
   still binds.

**QM16 to QM22 and the README**, read at `e3744d1`. `n:m` is ticket `n`, line `m`.

| Ticket | What is stale | Needs |
| --- | --- | --- |
| QM16 | The counts: 28/9/10 is 40/12/19; shards of seven are ten; 24 runs are 36; the join's 27 are 39; `canary pachinko_walk 6 29` is 41; `31, not 30` is `43, not 42`; 35 runs are 50 | a recount, which 16:639 already asks for |
| QM16 | 16:734 to 736, "No patch of the base has a hunk at the file's end": `qm05-zero-pull-batch` has one. QM17's 815 to 821 builds the same copy | one control redesigned |
| QM16 | 18 to 32, 68 to 81, 401: the 20-minute job, QM05 unmerged, the base's small model. Its Verification is about 1.6 hours by estimate | rewording |
| QM17 | The same counts; mutant shards of five and five are ten and nine, with a new table at 159 to 165 and 718 to 725 | a recount |
| QM17 | 703 and 713 use one value, 5, for both parts; 550, 802 and 811 expect `mutant-shards=11` to be refused, and 19 patches allow it | two controls changed; 20 or more |
| QM18 | 248 to 259, 338, 370, 688 to 691, 727, 748 to 750, 885: every job "keeps" `timeout-minutes: 20` and fits 15 | rulings 1 and 2 |
| QM18 | 357 to 361, 1011 to 1016: no shard count may change. QM15 landed 1, so QM18 sets the count its jobs need | ruling 2 |
| QM18 | 15 to 43, 73, 121, 281, 359, 549, 586, 735, 796: counts, and QM05 unmerged | rewording |
| QM19 | Step 1 fails at its first check, since pull request 65 must be open. The Goal, point 1, the merge, the push to QM05's branch and the CI evidence all go. The timed cuts and the edits to QM06 to QM13 survive | a redesign, ruling 3 |
| QM20 to QM22 | 20:74, 115 and 134; 21:106, 145, 149, 422, 440, 784, 845 and 925; 22:102, 623 and 1020 lean on QM19's hand-back or on 15 of 20 | rulings 1, 3 and 4 |
| README | 275, 297 to 307 and 357: the overrun, "QM05 does not merge before it", the model the split is built on, QM19 | a rewrite after ruling 3 |

QM16 to QM18 also expect four committed shards; `pass-shards=1` landed, so each runs its
four on a copy or sets the count.

**Sentences of `todo` tickets that QM15's output makes false** (step 2's list):

| Where | Now | Becomes |
| --- | --- | --- |
| 06:709 and 07:647, acceptance | "The instance's pass run, in the same output, shows each of those properties holding" | "The instance's pass runs, in the same output, show each of those properties holding", each named on one `pass <k> of <N>: properties:` line |
| 06:833 and 07:775 | "the instance's pass run shows that property holding" | "one of the instance's pass runs shows that property holding" |
| 13:317 | "knows one kind of line in `quint/verify.txt`" | two kinds, and three once QM17 lands |
| 13:326, 593, 595, 1086 and 1088 | "a second kind of line", "has one kind of line" | "a further kind of line", "has no kind of line for it" |
| 20:50 | `expected=$((i * (2 + w) + m))` | per instance one canary run, its `N` pass runs and its `w` witness runs, then the `m` mutant runs |
| 21:1165 | "ends `steps, in <N> pass runs`" | add "or `steps, in 1 pass run`" |

06:654, 07:594, 08:410, 09:600 and 13:804 and 917 quote the 20-minute job or a share of it.

Pages that were false before QM15, left alone:

- `docs/reference/quality-gates.md` line 300: "a twenty-minute timeout". It is 60 since
  `6e1b246`.
- `docs/how-to/work-with-the-specs.md`, "Verify the Quint model": "a few minutes", with a
  sample of 149 s and 7 runs.
- Decision 0022, "The recipe": the job is expected to overrun its twenty minutes, has not
  run in CI, and QM05 does not merge before the split.

The recipe:

- C04: if Python itself fails to start with exit 1, the runner exits 1 without a FAILED
  line, as at the base.
- The port race ended one run in this ticket (Departures, 7). Every extra run is one more
  chance of it, and CI has no retry.
- T49 asked QM15 to time the merged model: "Time budget" has it.

### Verification

#### At `5cc904db1821c300aa1810dd7c811563d7ec5dff`

`base=a964e7a91f54cf7aa8a0b48a2f4cb841f06c528f sh ai_tmp/qm15/verification-1.sh`, exit 0, nothing
skipped. The committed `quint/`, `just verify-quint`, exit 0:

```text
verify-quint: quint: 1 instance, 40 properties, 12 witnesses, 19 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree PullBatchPositive UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer OutstandingOnlyWhileLeased UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullWithinLease effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release AnsweredStepIsByJoinedParty LeaseHolderPullsWithinLease PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: pass 1 of 1: properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree PullBatchPositive UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer OutstandingOnlyWhileLeased UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullWithinLease effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release AnsweredStepIsByJoinedParty LeaseHolderPullsWithinLease PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: Canary violated (17 s, port 52410)
verify-quint: pachinko_walk: pass 1 of 1: 40 properties hold for 6 steps (780 s, port 52445)
verify-quint: pachinko_walk: witness_PublisherJoins reached (11 s, port 53486)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (9 s, port 53509)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (10 s, port 53552)
verify-quint: pachinko_walk: witness_PublishNewKey reached (10 s, port 53565)
verify-quint: pachinko_walk: witness_Supersede reached (10 s, port 53581)
verify-quint: pachinko_walk: witness_DropStalePublish reached (10 s, port 53597)
verify-quint: pachinko_walk: witness_PullWithinLease reached (13 s, port 53608)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (11 s, port 53641)
verify-quint: pachinko_walk: witness_HoldRecord reached (11 s, port 53672)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (10 s, port 53683)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (12 s, port 53704)
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (13 s, port 53718)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (24 s, port 53741)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (17 s, port 53785)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (11 s, port 53814)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (14 s, port 53824)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (11 s, port 53853)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (11 s, port 53888)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (10 s, port 53902)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (10 s, port 53917)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (10 s, port 53927)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (11 s, port 53945)
verify-quint: qm05-batch-exceeds-cap: caught by OldestFirst (33 s, port 53990)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (14 s, port 54019)
verify-quint: qm05-empty-batch-not-answered: caught by effect_PullWithinLease (16 s, port 54039)
verify-quint: qm05-held-key-handed-again: caught by OneVisitPerKeyPerLease (12 s, port 54095)
verify-quint: qm05-lease-holder-told-no-pocket: caught by LeaseHolderPullsWithinLease (12 s, port 54106)
verify-quint: qm05-release-leaves-record-held: caught by OutstandingOnlyWhileLeased (12 s, port 54122)
verify-quint: qm05-second-consumer-handed-leased-pocket: caught by ExclusivePocket (15 s, port 54136)
verify-quint: qm05-stale-publish-requeues-held-record: caught by HeldSetStableUntilLeaseEnds (15 s, port 54164)
verify-quint: qm05-zero-pull-batch: caught by PullBatchPositive (10 s, port 54201)
verify-quint: pachinko_walk: 40 properties hold for 6 steps, in 1 pass run
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule
verify-quint: quint: verified in 1237 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs
```

The copy whose only difference is `pass-shards=4`, exit 0:

```text
verify-quint: ai_tmp/qm15/verify/four: 1 instance, 40 properties, 12 witnesses, 19 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree PullBatchPositive UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer OutstandingOnlyWhileLeased UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullWithinLease effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release AnsweredStepIsByJoinedParty LeaseHolderPullsWithinLease PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: pass 1 of 4: properties: LeasedHasOneActiveLease PullBatchPositive OneRecordPerKeyPerPocket UniquePocketPosition effect_PublisherJoins effect_Supersede effect_HoldRecord FiredMatchesGuards LeaseHolderPullsWithinLease ExclusivePocket
verify-quint: pachinko_walk: pass 2 of 4: properties: UnleasedHasNoActiveLease UniquePublisherId OneActiveLeasePerPocket UniqueRecordPosition effect_ConsumerJoins effect_DropStalePublish effect_PullFindsNoPocket UnansweredStepChangesNothing PublishAnsweredByOneRule OldestFirst
verify-quint: pachinko_walk: pass 3 of 4: properties: HeldVersionNotNewer UniqueConsumerId OneActiveLeasePerConsumer PocketPositionsBelowNext effect_PublishIntoNewPocket effect_PullWithinLease effect_ReleaseRequeuesPocket ActionsNameTheirLease_release QueuedRecordKeepsPosition OneVisitPerKeyPerLease
verify-quint: pachinko_walk: pass 4 of 4: properties: HeldCopiesAgree OnePocketPerKey OutstandingOnlyWhileLeased RecordPositionsBelowNext effect_PublishNewKey effect_PullClaimsFrontPocket effect_RequeueUnsettledRecord AnsweredStepIsByJoinedParty ShedVersionIsQueued HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: Canary violated (17 s, port 54240)
verify-quint: pachinko_walk: pass 1 of 4: 10 properties hold for 6 steps (147 s, port 54277)
verify-quint: pachinko_walk: pass 2 of 4: 10 properties hold for 6 steps (147 s, port 54449)
verify-quint: pachinko_walk: pass 3 of 4: 10 properties hold for 6 steps (174 s, port 54626)
verify-quint: pachinko_walk: pass 4 of 4: 10 properties hold for 6 steps (399 s, port 54828)
verify-quint: pachinko_walk: witness_PublisherJoins reached (10 s, port 55263)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (10 s, port 55279)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (10 s, port 55303)
verify-quint: pachinko_walk: witness_PublishNewKey reached (12 s, port 55340)
verify-quint: pachinko_walk: witness_Supersede reached (10 s, port 55358)
verify-quint: pachinko_walk: witness_DropStalePublish reached (10 s, port 55372)
verify-quint: pachinko_walk: witness_PullWithinLease reached (13 s, port 55390)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (11 s, port 55416)
verify-quint: pachinko_walk: witness_HoldRecord reached (11 s, port 55444)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (10 s, port 55514)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (13 s, port 55556)
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (13 s, port 55618)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (23 s, port 55669)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (16 s, port 55735)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (11 s, port 55765)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (14 s, port 55780)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (12 s, port 55818)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (10 s, port 55859)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (10 s, port 55880)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (11 s, port 55898)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (10 s, port 55914)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (10 s, port 55935)
verify-quint: qm05-batch-exceeds-cap: caught by OldestFirst (25 s, port 55963)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (14 s, port 56025)
verify-quint: qm05-empty-batch-not-answered: caught by effect_PullWithinLease (16 s, port 56057)
verify-quint: qm05-held-key-handed-again: caught by OneVisitPerKeyPerLease (13 s, port 56097)
verify-quint: qm05-lease-holder-told-no-pocket: caught by LeaseHolderPullsWithinLease (11 s, port 56143)
verify-quint: qm05-release-leaves-record-held: caught by OutstandingOnlyWhileLeased (14 s, port 56167)
verify-quint: qm05-second-consumer-handed-leased-pocket: caught by ExclusivePocket (15 s, port 56190)
verify-quint: qm05-stale-publish-requeues-held-record: caught by HeldSetStableUntilLeaseEnds (15 s, port 56228)
verify-quint: qm05-zero-pull-batch: caught by PullBatchPositive (10 s, port 56275)
verify-quint: pachinko_walk: 40 properties hold for 6 steps, in 4 pass runs
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule
verify-quint: ai_tmp/qm15/verify/four: verified in 1321 s: 1 instance, 40 properties, 12 witnesses, 19 mutants, 36 runs
```

The rest of the script's output, the guard by hand and every row of step 6 with its exit
status:

```text
partition, untouched: exit 0
dropped: exit 1
verify-quint: FAILED: UnleasedHasNoActiveLease is in no shard, of the list ai_tmp/qm15/verify/guard/properties
verify-quint: FAILED: UnleasedHasNoActiveLease is in no shard, of the list ai_tmp/qm15/verify/guard/properties
twice: exit 1
verify-quint: FAILED: UnleasedHasNoActiveLease is in two shards, ai_tmp/qm15/verify/guard/cut/2 and ai_tmp/qm15/verify/guard/twice.3
verify-quint: FAILED: UnleasedHasNoActiveLease is in two shards, ai_tmp/qm15/verify/guard/cut/2 and ai_tmp/qm15/verify/guard/twice.3
foreign: exit 1
verify-quint: FAILED: NoSuchProperty, in the shard ai_tmp/qm15/verify/guard/foreign.4, is not in the list ai_tmp/qm15/verify/guard/properties
verify-quint: FAILED: NoSuchProperty, in the shard ai_tmp/qm15/verify/guard/foreign.4, is not in the list ai_tmp/qm15/verify/guard/properties
cut 41: exit 1
verify-quint: FAILED: 41 is more shards than the 40 names in ai_tmp/qm15/verify/guard/properties
unedited: exit 0, 40 of 40 names carried: verify-quint: the loop ended, 4 runs
neighbour: exit 1, 30 of 40 names carried: verify-quint: FAILED: Name3 is in two shards, ran/made_up/2 and ran/made_up/3
first-only: exit 1, 10 of 40 names carried: verify-quint: FAILED: Name1 is in two shards, ran/made_up/1 and ran/made_up/2
replaced: exit 1, 39 of 40 names carried: verify-quint: FAILED: Name3 is in two shards, ran/made_up/2 and ran/made_up/3
counts-alone: exit 0, 30 of 40 names carried: verify-quint: the loop ended, 4 runs
exchanged: exit 0, 40 of 40 names carried: verify-quint: the loop ended, 4 runs
miswire: 3 refused; accepted: the loop as it is, the miswire without the guard, and the exchange
miswire-control: exit 0
zero-shards: exit 1
verify-quint: FAILED: ai_tmp/qm15/verify/controls/zero-shards/verify.txt line 14 gives pachinko_walk a count of 0 pass shards: 'pachinko_walk pass-shards=0'
twice-shards: exit 1
verify-quint: FAILED: ai_tmp/qm15/verify/controls/twice-shards/verify.txt line 15 gives pachinko_walk a second count of pass shards: 'pachinko_walk pass-shards=2'
none-shards: exit 1
verify-quint: FAILED: ai_tmp/qm15/verify/controls/none-shards/verify.txt line 15 names pachinko_none, which the model does not have
more-shards: exit 1
verify-quint: FAILED: 41 is more shards than the 40 names in /var/folders/x3/_1vnt8qn6t35q6gngl9fn3s00000gn/T//verify-quint.ZweOlf/properties
mutant-shards: exit 1
verify-quint: FAILED: ai_tmp/qm15/verify/controls/mutant-shards/verify.txt line 15 is of a kind this recipe does not know, 'mutant-shards': 'pachinko_walk mutant-shards=2'
pachinko_walk max-steps=2
no-count: exit 1
verify-quint: FAILED: pachinko_walk: witness_PublishNewKey was not reached within 2 steps
verify-quint: pachinko_walk: pass 1 of 1: 40 properties hold for 2 steps (19 s, port 56429)
         leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
-        pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
make-controls: built 18 controls in ai_tmp/qm15/verify/controls
late-property: exit 1
verify-quint: FAILED: pachinko_walk: pass 1 of 4: violated on the unchanged model: ScratchLate
verify-quint: pachinko_walk: pass 1 of 4: properties: LeasedHasOneActiveLease PullBatchPositive OneRecordPerKeyPerPocket UniquePocketPosition effect_PublisherJoins effect_Supersede effect_HoldRecord FiredMatchesGuards LeaseHolderPullsWithinLease ExclusivePocket ScratchLate
late-last: exit 1
verify-quint: FAILED: pachinko_walk: pass 4 of 4: violated on the unchanged model: ScratchLate
verify-quint: pachinko_walk: pass 4 of 4: properties: HeldCopiesAgree OnePocketPerKey OutstandingOnlyWhileLeased RecordPositionsBelowNext effect_PublishNewKey effect_PullClaimsFrontPocket effect_RequeueUnsettledRecord AnsweredStepIsByJoinedParty ShedVersionIsQueued ScratchLate
split-property: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 43 state invariants, not 42
```

`late-last`'s own log, its runs and its failure:

```text
verify-quint: pachinko_walk: Canary violated (21 s, port 56584)
verify-quint: pachinko_walk: pass 1 of 4: 11 properties hold for 6 steps (242 s, port 56658)
verify-quint: pachinko_walk: pass 2 of 4: 10 properties hold for 6 steps (157 s, port 57013)
verify-quint: pachinko_walk: pass 3 of 4: 10 properties hold for 6 steps (162 s, port 57151)
verify-quint: FAILED: pachinko_walk: pass 4 of 4: violated on the unchanged model: ScratchLate
```

Then `just check-docs` and `just check`, which end the script:

```text
Validated 54 pages and 55 canonical topics.
All checks passed and the worktree is unchanged.
verification-1: passed in full
```

#### At `deba4055cd07a8ede1af1d402df04c7126dd2a8b`

`sh ai_tmp/qm15/written.sh ai_tmp/qm15/audit.log just verify-quint`, exit 0. Beside
`_apalache-out/`, the run wrote its own log and nothing else:

```text
exit 0; written:
./ai_tmp/qm15/audit.log
```

`sh ai_tmp/qm15/qm03-controls.sh`, exit 0. QM03's 47 controls, rebuilt on this base:

```text
PASS empty: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/empty/pachinko.qnt: pachinko.qnt is missing
PASS no-instance: exit 1: verify-quint: FAILED: no instance module: the model has no module named pachinko_<name>
PASS second-file: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/second-file/other.qnt is a second .qnt file in ai_tmp/qm15/qm03-controls/second-file: the model is pachinko.qnt alone
PASS hidden-file: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/hidden-file/.extra.qnt is a second .qnt file in ai_tmp/qm15/qm03-controls/hidden-file: the model is pachinko.qnt alone
PASS dir-unreadable: exit 1: verify-quint: FAILED: cannot read ai_tmp/qm15/qm03-controls/dir-unreadable: [Errno 13] Permission denied: 'ai_tmp/qm15/qm03-controls/dir-unreadable'
PASS stray-module: exit 1: verify-quint: FAILED: module qm03_stray is neither pachinko nor an instance named pachinko_<name>
PASS linked: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/linked is a symbolic link: give the directory itself, not a link to it
PASS unlisted: exit 1: verify-quint: FAILED: pachinko_walk is not in ai_tmp/qm15/qm03-controls/unlisted/verify.txt
PASS stale-bound: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/stale-bound/verify.txt line 15 names pachinko_none, which the model does not have
PASS unterminated-bound: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/unterminated-bound/verify.txt line 15 names pachinko_none, which the model does not have
PASS nul-bound: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/nul-bound/verify.txt holds a NUL byte, which no row may hold
PASS malformed-bound: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/malformed-bound/verify.txt line 8 is not '<module> max-steps=<n>' or '<module> pass-shards=<n>': 'pachinko_walk max-steps=ten'
PASS linked-bounds: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/linked-bounds/verify.txt is a symbolic link: the bounds are a file of ai_tmp/qm15/qm03-controls/linked-bounds itself
PASS from-source: exit 1: verify-quint: FAILED: pachinko_walk takes pachinko from another file: ../ext/base
PASS no-mutants: exit 1: verify-quint: FAILED: no mutant in ai_tmp/qm15/qm03-controls/no-mutants/mutants: it does not exist
PASS mutants-empty: exit 1: verify-quint: FAILED: no mutant in ai_tmp/qm15/qm03-controls/mutants-empty/mutants: it holds no *.patch file
PASS mutants-file: exit 1: verify-quint: FAILED: cannot read ai_tmp/qm15/qm03-controls/mutants-file/mutants: it is not a directory
PASS mutants-unreadable: exit 1: verify-quint: FAILED: cannot read ai_tmp/qm15/qm03-controls/mutants-unreadable/mutants: [Errno 13] Permission denied: 'ai_tmp/qm15/qm03-controls/mutants-unreadable/mutants'
PASS patch-dir: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/patch-dir/mutants/qm03-dir.patch is not a regular file
PASS patch-subdir: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/patch-subdir/mutants/next-ticket is not a regular file
PASS not-patch: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/not-patch/mutants/qm03-extra.diff is not a *.patch file: the directory holds mutants and nothing else
PASS mutant-bad-name: exit 1: verify-quint: FAILED: 'extra\nqm03-claim-leaves-pocket-queued.patch' is not a valid name in ai_tmp/qm15/qm03-controls/mutant-bad-name/mutants
PASS nul-header: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/nul-header/mutants/qm03-claim-leaves-pocket-queued.patch holds a NUL byte, which no header line or hunk may hold
PASS blank-value: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/blank-value/mutants/qm03-claim-leaves-pocket-queued.patch: header line 1 gives '# mutant:' no value
PASS no-property: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/no-property/mutants/qm03-claim-leaves-pocket-queued.patch has no '# property:' header line
PASS no-such-property: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/no-such-property/mutants/qm03-claim-leaves-pocket-queued.patch names the property NoSuchProperty, which the recipe does not check
PASS other-file: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/other-file/mutants/qm03-control.patch names another file than quint/pachinko.qnt, on line 4: --- a/quint/verify.txt
PASS no-apply: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/no-apply/mutants/qm03-control.patch does not apply
PASS ill-typed: exit 1: verify-quint: FAILED: qm03-control does not typecheck: an error, not a catch
PASS mutant-from-source: exit 1: verify-quint: FAILED: pachinko_walk takes extra from another file: ../../../../../../../../../../../../../../../../../../../Users/scutting/.supacode/repos/pachinko/ticket/qm15-pass-shards/ai_tmp/qm15/qm03-controls/extra
make-controls: built 18 controls in ai_tmp/qm15/qm03-controls
PASS instance-property: exit 1: verify-quint: FAILED: ScratchInstance in an instance (pachinko_walk): an instance holds its import of pachinko and lower-case helpers only, and the lists are read from pachinko alone, so the recipe would never name it
PASS no-witness: exit 1: verify-quint: FAILED: ReleaseRequeuesPocket has no witness: the model lacks witness_ReleaseRequeuesPocket
PASS stray-witness: exit 1: verify-quint: FAILED: witness_Nothing names no rule: Rule has PublisherJoins ConsumerJoins PublishIntoNewPocket PublishNewKey Supersede DropStalePublish PullWithinLease PullClaimsFrontPocket HoldRecord PullFindsNoPocket ReleaseRequeuesPocket RequeueUnsettledRecord
PASS qualified: exit 1: verify-quint: FAILED: ScratchQualified uses the invariant qualifier, which the README forbids
PASS witness-true: exit 1: verify-quint: FAILED: witness_ReleaseRequeuesPocket is not fired.contains(ReleaseRequeuesPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
PASS witness-other-rule: exit 1: verify-quint: FAILED: witness_PullFindsNoPocket is not fired.contains(PullFindsNoPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
PASS drifted: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/drifted/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
drifted-ws positive control: plain git apply exit 0
PASS drifted-ws: exit 1: verify-quint: FAILED: ai_tmp/qm15/qm03-controls/drifted-ws/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
PASS edits-property: exit 1: verify-quint: FAILED: changes the property it names: OneActiveLeasePerPocket
PASS instance-replaced: exit 1: verify-quint: FAILED: changes the instance pachinko_walk: a mutant edits module pachinko and, in an instance, the values of its constants alone, so that the property it names is the one the pass checked
PASS canary-true: exit 1: verify-quint: FAILED: pachinko_walk: Canary was not violated
PASS canary-deadlock: exit 1: verify-quint: FAILED: pachinko_walk: the canary run is not a counterexample to Canary: reached a deadlock
PASS new-property: exit 1: verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchFalse
PASS unreachable: exit 1: verify-quint: FAILED: pachinko_walk: witness_PublishNewKey was not reached within 2 steps
PASS wrong-property: exit 1: verify-quint: FAILED: qm03-claim-leaves-pocket-queued: survives: UniquePocketPosition held for 6 steps
PASS deadlock: exit 1: verify-quint: FAILED: qm03-control: not a counterexample to OneActiveLeasePerPocket: reached a deadlock
PASS survivor: exit 1: verify-quint: FAILED: qm03-control: survives: OneActiveLeasePerPocket held for 6 steps
PASS 47, MISS 0, asked 47, wanted 47
qm03-controls: every control refused with its own message
```

#### The scripts Verification calls

`ai_tmp/qm15/make-controls.sh`:

<!-- markdownlint-disable MD010 -->

```sh
# ai_tmp/qm15/make-controls.sh <dir> [<source>]: QM03's control builder (its hand-back, "The
# control builder") adapted to QM15's base, with late-last and split-property
# added. Builds in <dir> each control marked "script", from <source>, quint/ by
# default, as it stands (the model, verify.txt and every patch). Run from the repository's root as
# `sh ai_tmp/qm15/make-controls.sh <dir> [<source>]`. It never edits quint/ and never runs
# just or quint. Every edit is followed by a cmp that must exit 1, so an edit
# that matched nothing stops the script; every line an edit aims at must occur
# exactly once in its source. Patches are cut with diff -u.
#
# The controls, one directory each (a full copy of <source>):
#   canary-true, new-property, late-property, instance-property, no-witness,
#   stray-witness, qualified, witness-true, witness-other-rule, unreachable,
#   drifted, drifted-ws (plus <dir>/drifted-ws.gitconfig), edits-property,
#   deadlock, canary-deadlock, instance-replaced (QM03-C01), late-last,
#   split-property.
# Model edits stay outside every patch's hunks, the drifted controls apart.
set -eu

[ "$#" -eq 1 ] || [ "$#" -eq 2 ] || { echo "usage: make-controls.sh <dir> [<source>]" >&2; exit 2; }
out=$1
src=${2:-quint}
model=$src/pachinko.qnt
first=$src/mutants/qm03-claim-leaves-pocket-queued.patch
test -d "$out"
test -f "$model"
test -f "$src/verify.txt"
test -f "$first"
test -f "$src/mutants/qm03-claim-ignores-held-lease.patch"

# once <line> <file>: the line occurs exactly once, whole, in the file.
once() {
    n=$(grep -cFx -- "$1" "$2" || true)
    if [ "$n" -ne 1 ]; then
        echo "make-controls: '$1' occurs $n times in $2, not once" >&2
        exit 1
    fi
}

# changed <a> <b>: cmp must exit 1 (the edit changed the file).
changed() {
    if cmp -s "$1" "$2"; then
        echo "make-controls: $2 is unchanged from $1: the edit matched nothing" >&2
        exit 1
    else
        cst=$?
        if [ "$cst" -ne 1 ]; then
            echo "make-controls: cmp $1 $2 exited $cst" >&2
            exit 1
        fi
    fi
}

# fresh <name>: a full copy of <source> at <out>/<name>, which must not exist yet.
fresh() {
    if [ -e "$out/$1" ]; then
        echo "make-controls: $out/$1 exists already" >&2
        exit 1
    fi
    cp -R "$src" "$out/$1"
}

# replace <name> <old line> <new line>: the copy's model with that one line replaced.
replace() {
    fresh "$1"
    once "$2" "$model"
    awk -v old="$2" -v new="$3" '$0 == old { print new; next } { print }' "$model" >| "$out/$1/pachinko.qnt"
    changed "$model" "$out/$1/pachinko.qnt"
}

# before_canary <name> <line>: the copy's model with <line> inserted in pachinko,
# just before `val Canary`.
canary_line='  val Canary = last == StepInit'
before_canary() {
    fresh "$1"
    once "$canary_line" "$model"
    awk -v add="$2" -v at="$canary_line" '$0 == at { print add } { print }' "$model" >| "$out/$1/pachinko.qnt"
    changed "$model" "$out/$1/pachinko.qnt"
}

# cut <from> <to> <patch>: a header naming OneActiveLeasePerPocket and the diff
# -u from <from> to <to>, its labels a/quint/pachinko.qnt and b/quint/pachinko.qnt.
# $1 is the header's mutant line.
cut_patch() {
    if diff -u "$2" "$3" >| "$4.diff"; then
        echo "make-controls: diff -u $2 $3 found no difference" >&2
        exit 1
    else
        dst=$?
        if [ "$dst" -ne 1 ]; then
            echo "make-controls: diff -u $2 $3 exited $dst" >&2
            exit 1
        fi
    fi
    {
        printf '%s\n' "# mutant: $1" '# instance: pachinko_walk' '# property: OneActiveLeasePerPocket' \
            '--- a/quint/pachinko.qnt' '+++ b/quint/pachinko.qnt'
        sed '1,2d' "$4.diff"
    } >| "$4"
    rm "$4.diff"
}

# step_stuck <in> <out>: `step`'s `any {` becomes `all { false, any {`, and its
# closing `    }` (the first after it) becomes `    } }`.
any_line='    any {'
step_stuck() {
    once "$any_line" "$1"
    awk -v at="$any_line" '
        $0 == at { print "    all { false, any {"; open = 1; next }
        open && $0 == "    }" { print "    } }"; open = 0; next }
        { print }
    ' "$1" >| "$2"
    changed "$1" "$2"
    # Exactly the two lines changed.
    if diff "$1" "$2" >| "$2.d"; then exit 1; else test "$?" -eq 1; fi
    test "$(grep -c '^[<>]' "$2.d")" -eq 4
    rm "$2.d"
}

# --- the canary and the properties ---------------------------------------------

replace canary-true "$canary_line" '  val Canary = true'
before_canary new-property '  val ScratchFalse = false'
# The first lease takes four steps from the empty start (a publisher and a consumer
# join, a publish, a pull), so the canary run, which stops at the first, never sees it.
late='  val ScratchLate = state.leases.length() < 1'
# Just before Canary: the copy's last property, position 41, shard 1 of 4.
before_canary late-property "$late"
# Just before the model's fortieth and last property: position 40, shard 4 of 4.
last_line='  val HeldSetStableUntilLeaseEnds ='
fresh late-last
once "$last_line" "$model"
awk -v add="$late" -v at="$last_line" '$0 == at { print add } { print }' "$model" >| "$out/late-last/pachinko.qnt"
changed "$model" "$out/late-last/pachinko.qnt"
# A top-level conjunction of two conditions that hold: two state invariants.
before_canary split-property '  val ScratchSplit = and { state.leases.length() >= 0, state.pockets.keys().size() >= 0 }'

# A property in an instance: before pachinko_walk's closing brace, the file's last line.
fresh instance-property
test "$(tail -n 1 "$model")" = '}'
once 'module pachinko_walk {' "$model"
sed '$d' "$model" >| "$out/instance-property/pachinko.qnt"
printf '%s\n' '  val ScratchInstance = false' '}' >> "$out/instance-property/pachinko.qnt"
changed "$model" "$out/instance-property/pachinko.qnt"

# --- the witnesses and the naming ------------------------------------------------

fresh no-witness
once '  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)' "$model"
awk '$0 != "  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)"' "$model" >| "$out/no-witness/pachinko.qnt"
changed "$model" "$out/no-witness/pachinko.qnt"

before_canary stray-witness '  val witness_Nothing = true'
before_canary qualified '  invariant ScratchQualified = true'
replace witness-true '  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)' \
    '  val witness_ReleaseRequeuesPocket = true'
replace witness-other-rule '  val witness_PullFindsNoPocket = fired.contains(PullFindsNoPocket)' \
    '  val witness_PullFindsNoPocket = fired.contains(PullClaimsFrontPocket)'

# An unreachable witness: the model untouched, the bound 2.
fresh unreachable
once 'pachinko_walk max-steps=6' "$src/verify.txt"
sed 's/^pachinko_walk max-steps=6$/pachinko_walk max-steps=2/' "$src/verify.txt" >| "$out/unreachable/verify.txt"
changed "$src/verify.txt" "$out/unreachable/verify.txt"
cmp "$model" "$out/unreachable/pachinko.qnt"

# --- drift ----------------------------------------------------------------------

# Context of the first patch's hunk, in no hunk of qm03-claim-ignores-held-lease,
# the one patch sorted before it.
lease_line='        leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),'
grep -Fx -- " $lease_line" "$first"
if grep -Fx -- " $lease_line" "$src/mutants/qm03-claim-ignores-held-lease.patch"; then exit 1; else test "$?" -eq 1; fi
replace drifted "$lease_line" "$lease_line // drift"
replace drifted-ws "$lease_line" '        leases:  state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),'
printf '%s\n' '[apply]' '	ignoreWhitespace = change' '	whitespace = fix' >| "$out/drifted-ws.gitconfig"

# --- mutants --------------------------------------------------------------------

# A mutant that edits its property: the first mutant's edit, plus
# OneActiveLeasePerPocket's three-line body replaced by `false`.
fresh edits-property
claim_line='        pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),'
prop_line='  val OneActiveLeasePerPocket ='
grep -Fx -- "-$claim_line" "$first"
once "$claim_line" "$model"
once "$prop_line" "$model"
awk -v gone="$claim_line" '$0 != gone' "$model" >| "$out/edits-property.once.qnt"
changed "$model" "$out/edits-property.once.qnt"
# The first edit alone is the first mutant: its diff equals the patch's hunks, line
# numbers aside, which a model that grew above them shifts.
cut_patch 'check' "$model" "$out/edits-property.once.qnt" "$out/edits-property.once.patch"
sed '1,5d; s/^@@ .* @@/@@/' "$out/edits-property.once.patch" >| "$out/edits-property.once.hunks"
sed '1,5d; s/^@@ .* @@/@@/' "$first" >| "$out/edits-property.first.hunks"
cmp "$out/edits-property.once.hunks" "$out/edits-property.first.hunks"
rm "$out/edits-property.once.patch" "$out/edits-property.once.hunks" "$out/edits-property.first.hunks"
awk -v at="$prop_line" '
    skip > 0 { skip--; next }
    $0 == at { print; print "    false"; skip = 3; next }
    { print }
' "$out/edits-property.once.qnt" >| "$out/edits-property.twice.qnt"
changed "$out/edits-property.once.qnt" "$out/edits-property.twice.qnt"
cut_patch 'a control, not a mutation of the queue' "$model" "$out/edits-property.twice.qnt" \
    "$out/edits-property/mutants/qm03-control.patch"
rm "$out/edits-property.once.qnt" "$out/edits-property.twice.qnt"

# A deadlock: a mutant whose `step` is never enabled.
fresh deadlock
step_stuck "$model" "$out/deadlock.qnt"
cut_patch 'a control, not a mutation of the queue' "$model" "$out/deadlock.qnt" \
    "$out/deadlock/mutants/qm03-control.patch"
rm "$out/deadlock.qnt"

# A canary run that deadlocks: the same edit in the model itself.
fresh canary-deadlock
step_stuck "$model" "$out/canary-deadlock/pachinko.qnt"

# A mutant that replaces its instance (checkpoint 2, QM03-C01): pachinko
# untouched, and pachinko_walk a module of its own, with its own init and step
# and a property of the name the header gives that is false from the start.
fresh instance-replaced
once 'module pachinko_walk {' "$model"
test "$(tail -n 1 "$model")" = '}'
sed '/^module pachinko_walk {$/,$d' "$model" >| "$out/instance-replaced.qnt"
printf '%s\n' 'module pachinko_walk {' '  var x: int' "  action init = x' = 0" "  action step = x' = x" \
    '  val OneActiveLeasePerPocket = false' '}' >> "$out/instance-replaced.qnt"
changed "$model" "$out/instance-replaced.qnt"
sed '/^module pachinko_walk {$/,$d' "$model" >| "$out/instance-replaced.head"
sed '/^module pachinko_walk {$/,$d' "$out/instance-replaced.qnt" >| "$out/instance-replaced.head2"
cmp "$out/instance-replaced.head" "$out/instance-replaced.head2"
rm "$out/instance-replaced.head" "$out/instance-replaced.head2"
cut_patch 'a control, not a mutation of the queue' "$model" "$out/instance-replaced.qnt" \
    "$out/instance-replaced/mutants/qm03-control.patch"
rm "$out/instance-replaced.qnt"

echo "make-controls: built 18 controls in $out"
```

<!-- markdownlint-enable MD010 -->

`ai_tmp/qm15/miswire-control.sh`:

```sh
# ai_tmp/qm15/miswire-control.sh [<scripts dir>]: is a runner that gives a pass run the
# wrong shard's names refused? Run from the repository's root with
# .pixi/envs/default/bin first on PATH. It takes the pass loop and the functions it
# calls out of <scripts dir>/verify-quint.sh (default: scripts), by their marker
# lines, and runs them on 40 made-up names in four shards the real helper cuts. Only
# run_verify is a stand-in: it starts nothing and writes the log of a run that held.
# So it shows what the loop does with its names, and nothing of Quint or Apalache.
set -eu
s=${1:-scripts}
r=$s/verify-quint.sh
w=$(mktemp -d "${TMPDIR:-/tmp}/qm15-miswire.XXXXXX")
trap 'rm -rf "${w:?}"' EXIT
once() { test "$(grep -cFx -- "$1" "$2")" -eq 1 || { echo "miswire: not once in $2: $1" >&2; exit 1; }; }

# The functions, then the loop: from `passed=0` to the witnesses' loop.
for f in say report fail show has_line has_match lines helper marks others checked deadlock; do
    once "$f() {" "$r"
    awk -v at="$f() {" '$0 == at { on = 1 } on { print } on && $0 == "}" { exit }' "$r"
done >| "$w/functions"
first='    passed=0'
after='    while IFS= read -r witness <&4; do'
reads='        shard=$tmp/cut/$inst/$k'
guard='    helper partition "$tmp/properties" "$@"'
once "$first" "$r"; once "$after" "$r"
awk -v a="$first" -v b="$after" '$0 == a { on = 1 } $0 == b { exit } on { print }' "$r" >| "$w/loop"
once "$reads" "$w/loop"; once "$guard" "$w/loop"

cat >| "$w/head" <<'EOF'
set -eu
LC_ALL=C; export LC_ALL
reported=''; runs=0; inst=made_up; bound=6; model=none; shards=4; p=40
mark=$(printf '\342\235\214')
run_verify() {
    rv_log=$2; shift 6
    runs=$((runs + 1)); st=0; secs=0; port=0
    printf '%s\n' "$@" >>"$tmp/carried"
    printf '%s\n' "State 0: Checking $# state invariants   I@00:00:00.000" '[ok] No violation found (1ms).' >"$rv_log"
}
EOF

# try <name> <loop> <exit> <carried>: runs the loop on a fresh cut (or the cut in
# $w/<name>.cut); <carried> is how many of the 40 names some run was given.
try() {
    t=$w/$1; mkdir -p "$t/cut/made_up" "$t/ran"
    awk 'BEGIN { for (j = 1; j <= 40; j++) print "Name" j }' >| "$t/properties"
    python -I -B "$s/verify-quint-model.py" cut "$t/properties" 4 "$t/cut/made_up"
    if [ "$1" = replaced ]; then
        # B01: after the guard's first call, shard 2's first name gives way to shard 3's.
        { sed -n 1p "$t/cut/made_up/3"; sed 1d "$t/cut/made_up/2"; } >| "$t/new"
        mv -f "$t/new" "$t/cut/made_up/2"
    fi
    { cat "$w/head"; printf 'helper=%s\ntmp=%s\n' "$s/verify-quint-model.py" "$t"; cat "$w/functions" "$2"; echo 'say "the loop ended, $runs runs"'; } >| "$t/run.sh"
    if sh "$t/run.sh" >| "$t/out" 2>&1; then st=0; else st=$?; fi
    c=$(sort -u "$t/carried" | wc -l)
    printf '%s: exit %s, %s of 40 names carried: %s\n' "$1" "$st" "$((c))" "$(tail -n 1 "$t/out" | sed "s|$t/||g")"
    test "$st" -eq "$3"; test "$((c))" -eq "$4"; test "$(wc -l < "$t/carried")" -eq 40
    if [ "$3" -eq 0 ]; then
        tail -n 1 "$t/out" | grep -qFx 'verify-quint: the loop ended, 4 runs'
    else
        test "$(grep -c '^verify-quint: FAILED:' "$t/out")" -eq 1
        grep '^verify-quint: FAILED:' "$t/out" | grep -qF 'is in two shards'
    fi
}
# edit <name> <line to put after the one that names the shard's file>
edit() {
    awk -v at="$reads" -v add="$2" '{ print } $0 == at { print add }' "$w/loop" >| "$w/loop.$1"
    once "$2" "$w/loop.$1"
}
try unedited "$w/loop" 0 40
edit neighbour '        [ "$k" -ne 2 ] || shard=$tmp/cut/$inst/3'
try neighbour "$w/loop.neighbour" 1 30
edit first-only '        shard=$tmp/cut/$inst/1'
try first-only "$w/loop.first-only" 1 10
try replaced "$w/loop" 1 39
# What the counts alone see: the same miswire without the last guard call goes through.
awk -v at="$guard" '$0 != at' "$w/loop.neighbour" >| "$w/loop.counts-alone"
try counts-alone "$w/loop.counts-alone" 0 30
# The limit: two whole shards exchanged. Every name is run; two labels are wrong.
edit exchanged '        case $k in 2) shard=$tmp/cut/$inst/3 ;; 3) shard=$tmp/cut/$inst/2 ;; esac'
try exchanged "$w/loop.exchanged" 0 40
echo 'miswire: 3 refused; accepted: the loop as it is, the miswire without the guard, and the exchange'
```

## Open points

- **The series base.** QM04's tip, `0774928`, is not an ancestor of the local
  `quint-spec` (`7cfd453`), read on 2026-12-03 with no fetch. The maintainer names the
  base at step 1, and it must hold QM14.
- **The count at the base, and CI's one job.** Settled at step 4, on 2026-12-07:
  `pass-shards=1` lands and stays until QM18, so the `quint` job makes the 33 runs it
  made. Claim 12 is now "no slower than the base", inside the job's 60-minute timeout.
  A limit per job is QM18's.
- **A control for the runner's call of the guard.** The guard is shown to refuse a bad
  cut, by hand. Nothing runs the runner's own call of it on a bad cut, since the
  runner cuts with the cutter and a correct cutter never drops a name. A cutter broken
  on purpose would show it, and that needs an edit to a tracked script or a second
  root for the two scripts; neither was tried. Read at checkpoint 2. Nobody is
  assigned.
- **The per-shard count has no control through the recipe.** The canary's count fails
  first on any property Apalache splits (step 6). Step 2's run by hand is the evidence
  for the line a shard's count reads.
- **How many state invariants a property yields.** QM05's last review asked whether
  the helper should say so, and whether a heavy property is cheaper as two. Not this
  ticket's: ruling 14 stands, and no property of the base is split. The maintainer's.
- **Sentences in later tickets.** A ticket already `done` keeps its text: its
  Verification is a record of the recipe as it was. Step 2 lists what a `todo` ticket
  says of the pass line or the run count, and this ticket edits none of them. QM16
  changes the last line and QM17 and QM18 the counts again, so which ticket of QM15 to
  QM19 edits them once is the maintainer's to say.
- **A second instance.** Each instance has its own `pass-shards` line, and one without
  a line runs its pass whole. QM21's `pachinko_joined` and QM09's `pachinko_zero_ttl`
  each choose their own count.
