---
id: QM15
title: "The pass runs as shards the helper cuts, with the partition guard"
status: todo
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

The change is built and verified on the base's model. With `pachinko_walk pass-shards=4`
its 28 properties run as four shards of seven, and the recipe makes 24 runs where it
made 21: one canary, four pass runs, nine witnesses and ten mutants. At the end a
reader runs `just verify-quint` and sees four lines
`pass <k> of 4: 7 properties hold for 6 steps`, the line
`28 properties hold for 6 steps, in 4 pass runs`, and a last line with 24 runs; and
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
   `cut <list> <n> <dir>`, which writes `<dir>/1` to `<dir>/<n>` and nothing on a
   refusal. The runner cuts in the static checks, once per instance, so a bad count
   fails in seconds.
3. **The counts.** `quint/verify.txt` gains one kind of line, read by its kind as QM03's
   point 5 planned (`scripts/verify-quint.sh` lines 582 to 586):
   `<module> pass-shards=<n>`. It is optional and means 1 when absent. A count of 0, a
   count given twice, a count for a module the model lacks and a count larger than the
   list (an empty shard) each fail. Recommended at the base:
   `pachinko_walk pass-shards=4`, enough to exercise the cut. The count QM05 needs is
   not known; QM19 measures it. A second kind, `mutant-shards`, is coming in QM17, and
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
     `m` mutant runs. At the base that is 1 + 4 + 9 + 10 = 24.

   *Which names a run carries.* No count tells one shard from another of its size, and
   at the base all four have seven names: a runner that printed four right shards and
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
| 12 | The `quint` job, which still runs the whole recipe in one job, finishes inside 15 of its 20 minutes with the pass in four runs. At the base it took 6 min 15 s and 11 min 50 s (measured), and this ticket adds three runs | step 7, locally: three totals beside the baseline's, and the estimate for CI; step 10, in CI, the job's duration with the run's URL |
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
| `quint/verify.txt` | shared, own lines | the line `pachinko_walk pass-shards=4`, and the comment that says what it is and that it changes time only |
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
     `and` of two conditions that hold, run by hand the one shard of the copy's 29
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
   uncommitted changes". Compare with step 1's baseline: the same 28 names in the same
   order in the roster, the same nine witnesses reached, each of the ten mutants
   caught by the property the baseline names, and the same `not mutation-tested:`
   line. Quote the four shards' seconds beside the baseline's pass, and the static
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
   | More shards than items | `pass-shards=29` with 28 properties | `more shards than` |
   | A dropped name (the guard) | the guard run by hand on four shard files the cutter wrote from the helper's list, one name removed from one. Positive control: the untouched files pass | `is in no shard`, naming it |
   | A repeated name (the guard) | that name copied into a second file | `is in two shards`, naming it |
   | A foreign name (the guard) | `NoSuchProperty` added to one file | `is not in the list`, naming it |
   | No count | a copy whose `verify.txt` has no `pass-shards` line and a bound of 2 | `pass 1 of 1: 28 properties hold for 2 steps`, and then a witness `was not reached within 2 steps` |
   | A property that fails late | script: QM03's `ScratchLate`, adapted to the base's model as the plan lists, on a copy, `late-property`. QM03's builder defines it just before `Canary`, so it is the copy's last property, position 29, which the cut sends to shard 1 | `Canary violated`, then `violated on the unchanged model` under the label of the one shard that holds it, naming it, and no `verified in` line |
   | The same property in the last shard | script: a second copy, `late-last`, in which `ScratchLate` is defined where the cut puts it in shard 4, at a position of the roster that is a multiple of 4. The copy's roster line for shard 4 names it | `Canary violated`, then `pass 1 of 4`, `pass 2 of 4` and `pass 3 of 4` each holding, then `violated on the unchanged model` under the label `pass 4 of 4`, naming it, and no `verified in` line |
   | A property Apalache splits | script: `val ScratchSplit`, a top-level `and` of two conditions that hold, added to `pachinko` | `Apalache checked 31 state invariants, not 30`, from the canary, which names the copy's 29 properties and `Canary` |

   The last row shows what fires first. The canary names every property, so a split
   property fails the recipe before any shard's own count is read: no control reaches
   the per-shard `checked` through the recipe, and step 2's run by hand for claim H is
   what shows the line it would read. The two late rows show which names a run
   carries (point 6): the property is in the first shard on one copy and in the last
   on the other, and each copy must fail under its own shard's label, the one its
   roster names. The rows on the guard show that the guard refuses; that the runner
   calls it after every cut, on the files its runs read, is read at checkpoint 2. The
   branches without a row, each read at checkpoint 2: the per-shard count; the three
   counts of point 6; the runner's call of the guard; and each of QM03's own lists,
   which this change keeps, with QM14's branch.

   Then rebuild QM03's red controls on the changed recipe (its ticket, step 6's table;
   its hand-back, Verification), since every one of them passes through the changed
   reading of `verify.txt` and those from the canary on run behind the rewritten pass.
   The plan lists each one's adaptation to this base: `mutants-empty` removes every
   patch the base has, and `nul-bound` uses the base's bound. Quote each: every one
   must still fail with its own message.
7. **Clean and timed.** Show that a run writes nothing in the worktree outside
   `_apalache-out/`: `git status --short --ignored` before and after one run, compared.
   The shard files live in the recipe's temporary directory and go with it. Run the
   whole recipe three times and quote each total and each shard's seconds beside step
   1's baseline. Then the estimate for claim 12, as QM04's step 6 made it: to the
   slower CI run of the base, 11 min 50 s for the job, add the seconds the recipe
   gained here times 2.5, the pass's ratio in that run, and say that the sum is an
   estimate until the job runs. If it does not leave the job inside 15 of its 20
   minutes, **stop** and ask; do not lower the count, the bound or a domain on your
   own.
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
    last line. If the job took more than 15 minutes, or failed for a reason the local
    runs did not show, **stop**.

## Acceptance criteria

- `just verify-quint` exits 0 on the committed `quint/`. Its quoted output shows the
  bound; the roster, which holds the baseline's 28 names in the baseline's order; four
  shard lines, each holding every fourth name of the roster from its own position;
  `Canary` violated once; four pass runs of seven properties each; the line
  `28 properties hold for 6 steps, in 4 pass runs`; the nine witnesses reached; the ten
  mutants each caught by the property the baseline names; and the last line with 24
  runs.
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
  each shard's seconds, and the estimate for the `quint` job beside 15 minutes. The
  job's duration in CI is recorded with its URL and commit, or the hand-back says the
  push was not authorised and that claim 12 stays an estimate.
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
recorded, and with port 8822 free. `ai_tmp/qm15/baseline.log` is step 1's and
`ai_tmp/qm15/make-controls.sh` is step 6's. The counts are the base's as this ticket
was written, and the subcommands' names and the lines are points 2, 5 and 8's; where
step 1's recount or step 4's ruling changed one, the plan lists the replacement and
Departures quotes it.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
status=$(git status --short)
test -z "$status"
out=ai_tmp/qm15/verify
controls=$out/controls
g=$out/guard
mkdir -p "$out"
rm -rf "${controls:?}" "${g:?}"
mkdir "$controls" "$g" "$g/cut" "$g/cut29"
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 28 properties, 9 witnesses, 10 mutants'

# Green: one process, the canary, four pass runs, the witnesses, the mutants.
just check-quint
if just verify-quint >| "$out/whole.log" 2>&1; then st=0; else st=$?; fi
echo "whole: exit $st"
test "$st" -eq 0
head -n 1 "$out/whole.log" | grep -Fx "verify-quint: quint: $counts"
grep '^verify-quint: pachinko_walk: max-steps 6; properties: ' "$out/whole.log" >| "$out/roster"
test "$(wc -l < "$out/roster")" -eq 1
sed 's/^.*; properties: //' "$out/roster" | tr ' ' '\n' >| "$out/roster.names"
test "$(wc -l < "$out/roster.names")" -eq 28
test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$out/whole.log")" -eq 1
for k in 1 2 3 4; do
    # The shard as the roster's positions give it, beside the shard as printed.
    awk -v k="$k" '(NR - 1) % 4 + 1 == k' "$out/roster.names" >| "$out/shard.$k.expected"
    test "$(wc -l < "$out/shard.$k.expected")" -eq 7
    grep "^verify-quint: pachinko_walk: pass $k of 4: properties: " "$out/whole.log" >| "$out/shard.$k.line"
    test "$(wc -l < "$out/shard.$k.line")" -eq 1
    sed 's/^.*: properties: //' "$out/shard.$k.line" | tr ' ' '\n' | cmp - "$out/shard.$k.expected"
    grep -Ex "verify-quint: pachinko_walk: pass $k of 4: 7 properties hold for 6 steps $run" "$out/whole.log"
done
grep -Fx 'verify-quint: pachinko_walk: 28 properties hold for 6 steps, in 4 pass runs' "$out/whole.log"
test "$(grep -Ec " reached $run\$" "$out/whole.log")" -eq 9
test "$(grep -Ec ": caught by [A-Za-z0-9_]+ $run\$" "$out/whole.log")" -eq 10
test "$(grep -Ec ", port [0-9]+\)\$" "$out/whole.log")" -eq 24
if grep -F ', port 8822)' "$out/whole.log"; then exit 1; else test "$?" -eq 1; fi
tail -n 1 "$out/whole.log" | grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, 24 runs"

# The counts, the roster, the witnesses, the mutants and the untested list are the
# baseline's, seconds and ports aside.
same() {
    sed -E 's/ \([0-9]+ s, port [0-9]+\)$//' "$1" |
        grep -E ' reached$|: caught by |; properties: |: not mutation-tested: |^verify-quint: quint: 1 instance'
}
same ai_tmp/qm15/baseline.log >| "$out/same.baseline"
same "$out/whole.log" >| "$out/same.whole"
test "$(wc -l < "$out/same.baseline")" -eq 22
cmp "$out/same.baseline" "$out/same.whole"

# The guard, by hand, on shard files the cutter wrote from the helper's own list.
h=scripts/verify-quint-model.py
just quint parse quint/pachinko.qnt --out="$g/model.json"
python -I -B "$h" lists "$g/model.json" "$g/lists"
sed -n 's/^property //p' "$g/lists" >| "$g/properties"
cmp "$g/properties" "$out/roster.names"
python -I -B "$h" cut "$g/properties" 4 "$g/cut"
/bin/ls "$g/cut" | tr '\n' ' ' | grep -Fx '1 2 3 4 '
for k in 1 2 3 4; do
    cmp "$g/cut/$k" "$out/shard.$k.expected"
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
if python -I -B "$h" cut "$g/properties" 29 "$g/cut29" >| "$g/cut29.out" 2>&1; then st=0; else st=$?; fi
echo "cut 29: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$g/cut29.out" | grep -F 'more shards than'
/bin/ls -A "$g/cut29" >| "$g/cut29.ls"
test ! -s "$g/cut29.ls"

# Red, through the recipe. refuses <name> <text>: it fails on the copy and says <text>.
refuses() {
    if just verify-quint "$controls/$1" >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
}
grep -Fx 'pachinko_walk pass-shards=4' quint/verify.txt
grep -Fx 'pachinko_walk max-steps=6' quint/verify.txt

cp -R quint "$controls/zero-shards"
sed 's/^pachinko_walk pass-shards=4$/pachinko_walk pass-shards=0/' quint/verify.txt >| "$controls/zero-shards/verify.txt"
refuses zero-shards "'pachinko_walk pass-shards=0'"

cp -R quint "$controls/twice-shards"
printf 'pachinko_walk pass-shards=2\n' >> "$controls/twice-shards/verify.txt"
refuses twice-shards "'pachinko_walk pass-shards=2'"

cp -R quint "$controls/none-shards"
printf 'pachinko_none pass-shards=2\n' >> "$controls/none-shards/verify.txt"
refuses none-shards 'pachinko_none, which the model does not have'

cp -R quint "$controls/more-shards"
sed 's/^pachinko_walk pass-shards=4$/pachinko_walk pass-shards=29/' quint/verify.txt >| "$controls/more-shards/verify.txt"
refuses more-shards 'more shards than'

# No count means one shard. The bound of 2 is the copy's alone: it stops the run at
# the first witness deeper than two steps, after the one pass run has printed.
cp -R quint "$controls/no-count"
grep -v '^pachinko_walk pass-shards=' quint/verify.txt |
    sed 's/^pachinko_walk max-steps=6$/pachinko_walk max-steps=2/' >| "$controls/no-count/verify.txt"
grep -Fx 'pachinko_walk max-steps=2' "$controls/no-count/verify.txt"
if grep '^pachinko_walk pass-shards=' "$controls/no-count/verify.txt"; then exit 1; else test "$?" -eq 1; fi
refuses no-count 'was not reached within 2 steps'
grep -Ex "verify-quint: pachinko_walk: pass 1 of 1: 28 properties hold for 2 steps $run" "$controls/no-count.log"

sh ai_tmp/qm15/make-controls.sh "$controls"
# late <name>: the copy fails late under the label of the shard whose roster line names
# ScratchLate, after every shard before it held; sets k to that shard.
late() {
    refuses "$1" 'violated on the unchanged model'
    grep -Fw 'ScratchLate' "$controls/$1.failed"
    grep -E '^verify-quint: pachinko_walk: pass [1-4] of 4: properties: (.* )?ScratchLate( |$)' "$controls/$1.log" >| "$controls/$1.shard"
    test "$(wc -l < "$controls/$1.shard")" -eq 1
    k=$(sed 's/^verify-quint: pachinko_walk: pass \([1-4]\) of 4: .*/\1/' "$controls/$1.shard")
    printf '%s: ScratchLate is in shard %s\n' "$1" "$k"
    grep -F "pachinko_walk: pass $k of 4: violated" "$controls/$1.failed"
    test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$controls/$1.log")" -eq 1
    test "$(grep -Ec "^verify-quint: pachinko_walk: pass [1-4] of 4: [0-9]+ properties hold for 6 steps $run\$" "$controls/$1.log")" -eq "$((k - 1))"
    if grep -F 'verified in' "$controls/$1.log"; then exit 1; else test "$?" -eq 1; fi
}
late late-property
late late-last
test "$k" -eq 4
refuses split-property 'Apalache checked 31 state invariants, not 30'

# The model, the patches, the gate's list and CI are as the base has them.
if git diff --quiet "$base"...HEAD -- quint/verify.txt; then exit 1; else test "$?" -eq 1; fi
git diff --quiet "$base"...HEAD -- quint/pachinko.qnt quint/mutants pyproject.toml .github

just check-docs
just check
status=$(git status --short)
test -z "$status"
```

Each `if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and
each follows its positive control: the `verified in` line and the 24 port lines are
matched in the whole run's log first, and the `pass-shards` line is matched in
`quint/verify.txt` before the copy without it is searched. The first `git diff --quiet`
shows that the comparison sees a changed file before the second passes on the
unchanged ones. `refuses` and `guard` look for their text on the recipe's or the
helper's own `verify-quint: FAILED:` line, as QM03's `refuses` does, and print the exit
status. The `cmp` of `dropped.2` shows that the doctored file is not the original, so a
`sed` that removed nothing is not read as a control. The loop over the shards compares
the printed shard with every fourth name of the printed roster, so it checks the rule
of point 2 on the recipe's own output, and the guard block then shows that the helper's
list and its cut are those same names. `late` reads the shard that holds `ScratchLate`
from the copy's own roster, requires the FAILED line to carry that shard's label, and
counts the pass lines printed before it, one for each earlier shard; the last line of
that block requires the second copy's shard to be the fourth, so a run that carried
another shard's names fails there. The rest of QM03's controls, the timings and
the CI run are quoted in steps 6, 7 and 10 and not rerun here.

Two blocks were run on 2026-12-03, as written here, under `/bin/sh` on macOS: the guard
block from `python -I -B "$h" cut` to the listing of `cut29`, against a scratch copy of
the helper that held prototypes of `cut` and `partition`, on a list of 28 made-up
names; and the checks of the whole run's log, from the roster to the comparison with
the baseline, on a made-up log in the form of point 8. Every line that runs `just` was
written without being run. Three things are inferred and not run: that the first
witness deeper than two steps fails the no-count copy after its pass run prints, from
the witnesses' order and depths at the base; that a bad `pass-shards` line is quoted
between single quotes, as today's messages for a bad bound quote theirs
(`scripts/verify-quint.sh` lines 570 to 596); and that `ScratchLate`'s FAILED line
carries its shard's label before `violated`. A fourth is read in QM03's control
builder and not run: that `ScratchLate`, defined just before `Canary`, is the copy's
last property and so falls in shard 1; `late` takes the shard from the copy's roster
either way. `late` was run the same day on two made-up logs in the form of point 8,
one for each copy. If any does not hold, correct the line and record the correction
under Departures.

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

### Handed back

### Verification

## Open points

- **The series base.** QM04's tip, `0774928`, is not an ancestor of the local
  `quint-spec` (`7cfd453`), read on 2026-12-03 with no fetch. The maintainer names the
  base at step 1, and it must hold QM14.
- **The count at the base, and CI's one job.** Until QM18 the `quint` job still runs
  the whole recipe, now with three more runs. The base's job took 6 min 15 s and 11
  min 50 s (measured), so the head-room in the slower run is about three minutes, and
  what four pass runs cost against one at the base is not measured: the one figure,
  803 s against 735 s, is of another model. Step 7 estimates and step 10 measures. If
  the estimate crosses 15 minutes the maintainer chooses: a count of 2 or 1 at the
  base until QM18, or QM18 before this ticket's push.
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
