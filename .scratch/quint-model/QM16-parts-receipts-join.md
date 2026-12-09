---
id: QM16
title: "Parts, receipts and the join"
status: done
depends_on: [QM15]
parallel_with: []
branch: ticket/qm16-parts-receipts-join
estimated_size: L
---

# QM16: Parts, receipts and the join

## Revised on 2026-12-08

This section wins over anything below that disagrees with it. The Context, the shared
rules and the review text keep their history: figures of 28 or 40 properties, a job of 20
or 60 minutes and "QM05 does not merge before it" describe the recipe as it was. QM05 has
merged, and so has T45, which dropped joining.

**What the base holds.** QM15 and T45: 36 properties, 10 witnesses and 18 mutants, with
`pachinko_walk max-steps=5` and `pachinko_walk pass-shards=1`. QM18 sets the count of
shards that CI needs. This ticket edits nothing under `quint/`.

**Rulings, the maintainer's, of 2026-12-08:**

1. The recommended answer stands on each of the nine design points, and on the Open points
   "Shared rule 10 and the new recipes" and "Shared rule 6". None of the three further
   bindings of point 1 is added. So step 4 is not a Stop. Stop only if a claim comes out
   differently, or a point cannot be built as written.
2. Both checkpoints are replaced by one review by Codex Sol of the finished pull request.
   The lead runs it, on the maintainer's Mac. The builder runs no Codex, writes no plan
   for review, and answers the questions of steps 3 and 9 for itself before it pushes.
3. The builder pushes `ticket/qm16-parts-receipts-join` and opens one pull request into
   `quint-spec`. The maintainer merges it. The builder does not merge, force-push, change
   a setting or touch another branch or repository.
4. QM17 is deferred, so the mutants stay one part. QM19 is closed.

**The bound of the controls.** A pass at 5 steps takes about 40 minutes on the Mac, and no
control here is about the bound. So Verification runs on two scratch copies of `quint/`:

| Copy | `verify.txt` | Mutants | What it is for |
| --- | --- | --- | --- |
| `low` | `max-steps=4`, `pass-shards=4` | all 18 | the green runs. No mutant needs more than four steps, and no witness more than three |
| `tiny` | `max-steps=3`, `pass-shards=4` | `qm04-new-pocket-counter-short` alone | the controls that need a whole run or a whole set of parts to pass |

On the Mac the whole recipe on `low` took 713 s with another run beside it. The committed
`quint/`, at 5 steps, is the lead's to run on the Mac and QM18's to run in CI.

**The copy with two instances.** Appended to the model as it stands,
`pachinko_scratch` would take `qm05-zero-pull-batch`'s edit: the patch finds the same
lines in both modules and takes the place nearer its line number, which is now the new
module's. That mutant of `pachinko_walk` would then survive. So the copy is built from
`tiny`, which does not hold that patch.

**In a Linux sandbox**, where the builder works:

- `/bin/sh` is dash there, or bash of a current version. Run Verification under dash. The
  run under bash 3.2 is the lead's.
- The offline run of step 7 uses `unshare -n` as root, or `unshare -rn`, with `lo` brought
  up inside it. If the sandbox refuses a namespace, say so in the hand-back; the lead runs
  it on the Mac.
- As root an unreadable directory is readable, so a control that rests on `chmod` proves
  nothing. The lead reruns QM03's 47 controls on the Mac, as another user.
- Run anything longer than a few minutes in the background, its output to a file, and
  read the exit status from a file too.
- A run that ends in `did not start: ... could not bind` lost a port race. Run it again,
  and record it.

## Context

`just verify-quint` (`Justfile` lines 491 to 502) runs `scripts/verify-quint.sh`, which
verifies `quint/pachinko.qnt` in one process: the static checks, then for each instance
the canary run, the pass over every property and one run per witness, then one run per
mutant (`scripts/verify-quint.sh` lines 7 to 18). CI's `quint` job runs it once, with
`timeout-minutes: 20` (`.github/workflows/ci.yml` lines 183 to 205), and the one
required check, `check`, needs that job (lines 223 to 238). QM03 built both. The line
numbers in this ticket are of `0774928`, QM04's tip, before QM14 and QM15 changed the
two scripts; find each sentence with `rg` at the base.

QM05 widens the model's step, and its recipe no longer fits that job: one run of the
whole recipe took 1172 s on one arm64 Mac, the pass 696 s of it (measured on 2026-12-03
by QM05's builder; QM05's hand-back, Verification), and CI's two runs of QM04's recipe
took 342 s and 600 s, 1.2 and 2.1 times a local run of 286 s on that machine (measured;
QM04's hand-back, "In CI", has the two CI runs, and 2.0 and 1.14 against another local
run, of 299 s). On 2026-12-03 the maintainer ruled the lever: "Shard
across CI jobs". The recipe is split across CI jobs, the pass by property with nothing
left out, with the witnesses and the mutants in jobs of their own, and QM05 does not
merge before it. The maintainer's note of the same day applies to every ticket of the
split: "make sure, that we are not losing fidelity or safety" and "where we are not
violating our intent, missing our goals, faster is generally better". The maintainer
cut the work into six tickets:

| Ticket | What it lands |
| --- | --- |
| QM14 | A server that could not bind is reported as `did not start` |
| QM15 | The pass runs as shards the helper cuts, inside one process: the `pass-shards=<n>` line of `quint/verify.txt`, the partition guard, and the count check of each shard's run |
| QM16 | This ticket: a part of the recipe can run in a process of its own and writes a receipt, and the join reads the receipts. The parts are the pass shards, the witnesses, and the mutants of an instance as one part |
| QM17 | The mutants' one part cut into shards: the `mutant-shards=<n>` line, the cut of the sorted slugs, and the patch checks of one shard |
| QM18 | CI: one job per part, and the job `quint` becomes the join |
| QM19 | QM05's shard counts, sized from measured times, and QM05 rebased onto the sharded recipe |

This ticket builds on QM14 and QM15 and changes no CI file: until QM18, CI's `quint`
job still runs the whole recipe, `just verify-quint`, in one job. After QM15 the whole
recipe is still one process, and three things it guarantees rest on that:

- **Every property is named in the pass.** QM15 carried this across the shards of one
  process: the helper cuts the list, the guard refuses a cut that is not a partition of
  it, each shard's run must check as many state invariants as it named, and the canary
  run still names every property and `Canary`.
- **A mutant's catch rests on the pass.** The pass runs before any mutant, on the
  unchanged model at the same bound, and held for every property
  (`scripts/verify-quint.sh` lines 24 to 31; shared rule 6). In separate processes no
  order holds.
- **The run count.** The last line is printed only if the process made every run the
  counts need (lines 854 to 855, and QM15's point "Each run's count"), so a witness
  or a mutant that never ran fails the recipe. No single process of a split sees
  every run.

A split loses nothing in what is checked. A bounded check from `init` that reports no
violation of a state invariant says the invariant holds in every state reachable
within the bound, whatever else the run was asked, and the recipe already trusts a run
that names one property: every mutant's run does (line 837). What a split can lose is
bookkeeping: a per-run count dropped, a process that never ran, a result carried over
from another tree. This ticket adds the bookkeeping that crosses processes. It is
built and verified on the base's model, where every figure is small:

| What | Figure | Kind, and where it is recorded |
| --- | --- | --- |
| The base's model (QM04's tip, `0774928`): the whole recipe, before QM15 | 280 s: 28 properties, 9 witnesses, 10 mutants, 21 runs | measured; QM05's hand-back, Baseline |
| The base's model: the pass, 28 properties at 6 steps, one run | 78 s | measured; the same |
| The base's model in CI, two runs of one tree: the canary run | 14 s and 23 s | measured; QM04's hand-back, "In CI" |
| QM05's planned model: the canary run | 19 s | measured on 2026-12-03 by QM05's builder; QM05's hand-back, "Checkpoint 1: the plan" |
| QM05's planned model: the twelve witnesses | 136 s | measured on 2026-12-02 or 2026-12-03 by QM05's builder, on a draft of that model before its last amendments |

QM05's hand-back is in `.scratch/quint-model/QM05-pull-and-held-set.md` on QM05's
branch, pull request 65, which the base does not hold; its figures are restated here
so that this ticket stands without it.

Later tickets add to this one, and the builder does not build ahead of them. The line
with QM17 is the count: here the mutants of an instance are one part, which holds and
checks every patch of that instance, and QM17 adds the `mutant-shards=<n>` line, cuts
that part into shards and gives each shard its own patch checks. QM18 runs one part
per CI job, uploads and downloads the receipts, and turns `quint` into the join. QM19
sizes QM05's shards.

Read these:

- `.scratch/quint-model/README.md`: rulings 2 and 4; "Names every ticket uses"; "Claims
  the tickets check", rows 7, 8 and 12; shared rules 5, 6, 10 and 12.
- `.scratch/quint-model/QM03-verify-recipe-and-ci.md`: points 2, 4, 7, 9 and 10; step 6
  and its two lists of branches without a control; step 7; the hand-back's "Design
  rulings" (5, 6, 9, 14 and 17 above all); Open points, "Branches without a control"
  and "Two worktrees".
- `.scratch/quint-model/QM14-bind-failure-report.md` and
  `.scratch/quint-model/QM15-pass-shards.md`: "Design proposed in this ticket", and in
  their hand-back notes "Design rulings" and "Departures". They say what the recipe
  prints at the base and how the helper cuts and guards. Where a ruling there differs
  from what this ticket assumes, the ruling wins and the plan says what changes.
- `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, whole, as QM15 left
  them.
- `Justfile`: `verify-quint`, `quint` with its comment on the two guards, and
  `check-clean`.
- `docs/decisions/0022-quint-model-of-the-queue.md`, "The recipe";
  `docs/reference/commands.md`, `docs/reference/quality-gates.md` and
  `docs/reference/configuration.md` where they name the recipe or its two scripts;
  `docs/how-to/work-with-the-specs.md`, "Verify the Quint model"; `AGENTS.md`, the
  block on `docs/specs/`.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

The recipe can run one part of its work in a process of its own: one pass shard with
the whole canary before it, the witnesses of one instance, or the mutants of one
instance. Each such process writes a receipt of what it ran. A last step, the join,
reads the model again, derives every run the model needs, and prints the recipe's
green line only if the receipts hold every one of them exactly once, made on this
model at its bounds.

`just verify-quint` stays one command that does all of it in one process, in sequence,
and now ends in the join over its own receipt. Every guarantee of the recipe today
holds through the join: every property named, counted and passed; `Canary` violated
through the instance before a pass is trusted; every witness reached; every mutant
caught by the property it names, which the unchanged model's pass shows to hold at the
same bound; and a failed, missing, repeated or foreign receipt fails the whole.

Every run the recipe makes belongs to a part, so the parts run by hand, one after
another, and then the join give the whole run's verdict and its counts. The mutants
of an instance are one part here, unsharded; cutting it is QM17's.

What a reader can run at the end:

- `just verify-quint`, which ends
  `verify-quint: quint: verified in <secs> s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 30 runs, 1 receipt`;
- on a copy of `quint/` with four shards, `just verify-quint-part
  pachinko_walk.pass-2of4 <receipts> <copy>`, which runs the canary and one pass shard
  and ends `a receipt, not a verdict`;
- the copy's six parts, one after another, into one receipts directory, and then
  `just verify-quint-join <receipts> <copy>`, which ends `36 runs, 6 receipts`: the
  whole run's 33 and the canary three times more, once in each pass process. The join
  fails on anything the directory lacks, holds twice or holds from another tree.

The change is built and verified on the base's model: 36 properties, 10 witnesses and 18
mutants, in four pass shards of nine on the copies.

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
the builder does not reopen them. Each point gives the recommended answer and, where
there is one, the alternative and what each gives up. QM03's rulings, and QM14's and
QM15's, stand unless a point says it changes one.

1. **What shows every part ran: receipts and a join.** Once a part runs in a process
   of its own, a process that never ran prints nothing, and no process that did run
   can see that it is missing. So the guard across processes is a check of its own.
   Recommended: **receipts and a join.** Each process writes one receipt when, and
   only when, every run it was asked for passed. The join runs the static checks of
   the model, the bounds and each patch's header itself, derives every run the model
   needs from them and never from a receipt, and fails unless:
   1. each receipt was made on this model and these bounds, by the SHA-256 of
      `pachinko.qnt` and of `verify.txt`, and by these two scripts, by the SHA-256 of
      `scripts/verify-quint.sh` and of `scripts/verify-quint-model.py`, and names its
      instance's bound;
   2. for each instance, the pass lines of the receipts, taken together, pass the rule
      of QM15's partition guard against the helper's list: every property in exactly
      one. The guard's `partition` reads shard files and its messages are the guard's;
      the join reads receipts and its messages are its own, those of point 9. Whether
      it calls that subcommand with other words or reads by the same rule itself is
      the plan's to say;
   3. each receipt that holds a pass line for an instance holds the canary line for
      that instance, with `p + 1` checked;
   4. every witness of every instance is in exactly one receipt, and every patch of
      the directory in exactly one, with the instance and the property its header
      names and the patch's own SHA-256;
   5. no receipt is of a part the bounds do not give, none is missing, and none is
      there twice;
   6. the runs in the receipts number what the counts need: for each instance one
      canary for each receipt with a pass line, its pass shards and its witnesses,
      and then the mutants. This is QM15's run count of the one process, now counted
      from the receipts' lines;
   7. each part holds what is its own, and nothing else. From the model, the bounds
      and the patches the join derives, for each part the bounds give, exactly what
      that part must hold: a pass part one `pass` line with the names of its shard as
      QM15's cut gives them, in order, beside the `canary` line check 3 reads; a
      witnesses part one `witness` line for each witness of its instance; a mutants
      part one `mutant` line for each patch whose header names its instance. It
      compares the lines under each `part` line of each receipt (point 7) with the
      part that line names, the whole run's receipt included. Checks 2 and 4 read
      the receipts taken together, so two receipts that exchanged their `part` lines
      would pass them: every property, witness and patch is still in exactly one.
      This check ties a result to the part, and so to the process and the CI job,
      that claims it.

   Then it prints the join's lines and the last line (point 8). The whole run writes
   one receipt and joins it, through the same code, so the local command and a join
   over several receipts cannot drift apart. It gives up a new format, and a second
   command to run after parts run by hand. A receipt is the recipe's own statement,
   as its green line is today; it is evidence of nothing if written by hand, and the
   digests keep out one from another tree or from another version of the two scripts,
   not a forger.

   *What a receipt binds.* Recommended: the four digests of check 1 and each patch's
   own, and no more. The two scripts are bound because they decide what a run must
   show: a receipt written before a change to `checked`, or to how a log is read,
   would otherwise join after it, with the model, the bounds and the patches as they
   were. The helper takes each digest in the static checks, before the process's
   first run. Three further bindings are named and not proposed, and the Stop rules
   on each:
   - *The pinned tools*: the pins of the CLI, of Apalache and of the evaluator, and
     the `Justfile`'s `quint` recipe that guards them (lines 524 to 568). A receipt
     made under other pins would then fail the join. It gives up a short list, since
     the pins live in several files, for a difference the recipe already refuses:
     every `just quint` passes the two guards first, and they pass only on the
     stamped installs.
   - *The commit.* A `commit` line compared with `HEAD` at the join ties every
     receipt to one checkout, and in CI the legs and the join of one run share one.
     It gives up receipts on a tree with uncommitted changes and on a copy of
     `quint/` outside the repository, which is how every control here is built, so
     the join could read the line only when told to.
   - *The inputs read once.* The runner parses the model at one point and gives the
     same path to each `verify` after it (lines 538, 761 and 786). A file edited
     while a part runs can so leave a receipt whose digest is of bytes that some run
     did not read. Taking the digests again after the last run, and writing no
     receipt if one moved, closes that for an edit still there at the end. Running
     every `verify` on a private copy made before the parse closes it whole, as
     each mutant already runs on a copy of its own. Each gives up a little time, and
     the second a change to what every run is given. A CI leg's checkout is not
     edited under it, so this bears on parts run by hand.

   *The order of the checks.* The join stops at the first check that fails, and makes
   them in this order: a line of an unknown kind; check 1; check 5, in the order of
   its sentence; check 2; check 3; the witnesses of check 4; the patches of check 4;
   check 7; check 6. So its FAILED line says which checks passed before it, and a
   missing part is named as a part before its properties, witnesses or patches are
   named one by one. Check 7 comes after checks 2 to 4, so a property, a witness or
   a patch that is missing or there twice is named as that, and check 7's own
   message is left for receipts that hold everything once and a part that holds
   another's. *Alternative: every
   failure reported in one run.* It saves a second run when two things are wrong. It
   gives up the one FAILED line the recipe prints today, and controls that fail for
   exactly one stated reason.

   *Alternative to the whole: no receipt, and the run count of one process, as
   today.* It adds no format. It holds only while one process makes every run: a part
   run alone would say nothing that can be added to another's, and QM18's jobs are
   several processes.
2. **Where the canary runs.** QM15 keeps the canary whole: every canary run names
   every property of the instance and `Canary`, and must check `p + 1`
   (`scripts/verify-quint.sh` line 771). No run names a shard and `Canary`.
   Recommended: the canary runs once per process, before the first pass run of each
   instance in that process. In the whole run that is once per instance, as today. A
   process that runs one pass shard runs the whole canary first, so no pass is
   trusted on a machine whose install never reported a violation through that
   instance (README, claim 7). It costs one short run per pass process: 19 s on
   QM05's planned model, and 14 s and 23 s in CI at the base (measured; Context).
   The join's check 3 holds a process to it. *Alternative: once for all the
   processes, in one of them.* It saves those runs and gives up the canary on the
   pass's own machine; the pins on each install would be what ties the two.
3. **A mutant's catch.** Today it rests on the pass by order in one process. Across
   processes it rests on the join: check 2 shows that every property the model has,
   and so the one a patch names, held in a pass on this model at the instance's
   bound, and check 4 shows the mutant was run on this patch. A mutants part that is
   green beside a failed or missing pass part is not a catch: the join fails, and a
   part's last line says it is a receipt and not a verdict (point 8). In the whole
   run both hold at once, the order in the one process and the join over its
   receipt. *Alternative: a process that runs mutants first passes the properties
   its mutants name.* It needs no join for this and gives up time: on QM05's planned
   model four such properties, each alone at 6 steps, took 38 s to 60 s (measured on
   2026-12-02 or 2026-12-03 by QM05's builder, four runs at once), and its nineteen
   mutants name seventeen properties.
4. **The witnesses and the mutants.** The witnesses are one part per instance, every
   witness of the instance in turn, one run each as today. The part runs no canary:
   a witness's run names no property (`--no-invariant`, line 811), and the witness
   is reached or the run fails. QM05's planned model has twelve, which took 136 s
   (measured; Context). The mutants are one part per instance too: every patch
   whose header names the instance, in the sorted order of the slugs, each on its
   patched copy, one run each as today. It runs no canary and no pass (point 3). It
   makes the static checks of the patches the whole run makes today, on every patch
   of the directory, before its first run: the header, the files, the apply, the
   comparison, the typecheck and the named property. A pass part and the witnesses
   part read no patch. The line with QM17: this part is the only shard of one. The
   roster of parts is this ticket's, so the next sentence is proposed here and QM17
   inherits its ruling. An instance that no patch names has no mutants part. The
   bounds give it its pass shards and its witnesses part and no third,
   `<instance>.mutants-1of1` is refused for it as a part the bounds do not give, and
   the join asks no receipt of one. The base has one instance and patches that name
   it, so step 6 probes this on a scratch copy with a second instance. *Alternative:
   an empty mutants part*, whose receipt holds no `mutant` line, so that every
   instance has the same three kinds of part. It gives up a process, and in QM18 a
   CI job, that runs nothing, and a receipt that says nothing was caught.
   `quint/verify.txt` gains no line here, and a `mutant-shards` line is still
   refused as a kind the recipe does not know, as QM15 left it. QM17 adds the line,
   the cut, and the patch checks of one shard.
5. **Parts and their names.** For each instance: `<instance>.pass-<k>of<N>`, the whole
   canary if the process has not run it for that instance, then the pass over shard
   `k` of the `N` that `pass-shards` gives; `<instance>.witnesses`; and
   `<instance>.mutants-<k>of<M>`, the mutants of the instance, with `M` and `k` both
   1 until QM17 reads a count, so QM17 renames nothing. A name carries its count, so
   a name written for another count fails by name. With four shards the six parts are
   `pachinko_walk.pass-1of4` to `pachinko_walk.pass-4of4`, `pachinko_walk.witnesses`
   and `pachinko_walk.mutants-1of1`.
6. **The recipes.** `just verify-quint [dir]` is unchanged in meaning: the static
   checks, every part in order (for each instance the canary, the pass shards and
   the witnesses, then each instance's mutants), then the join over its own receipt.
   `just verify-quint-part <part> <receipts> [dir]` runs the static checks the part
   needs, the part, and writes `<receipts>/<part>.receipt`; it refuses a part the
   bounds do not give and a receipt that is already there, each before any run.
   `just verify-quint-join <receipts> [dir]` is the join; it runs no `verify`, so it
   needs the Quint CLI and neither Apalache nor the evaluator (claim K). Both are
   offline, and `<receipts>` is a directory the caller names outside the tracked
   tree. *Alternative: no new recipe*, the part and the receipts directory as
   further arguments of `just verify-quint`. Shared rule 10 and `AGENTS.md` name
   that recipe as the one that picks its own port, and stay true word for word. It
   gives up a recipe whose name says what it proves: one command would print a
   verdict or only a receipt by its arguments (Open points, "Shared rule 10 and the
   new recipes").
7. **A receipt** is a text file, written last and whole, the record of one process. A
   part's is `<receipts>/<part>.receipt`; the whole run's is `whole.receipt` in its
   temporary directory, which goes with that directory. It holds one `part` line for
   each part its process ran, so the whole run's names every part, and the join's
   check 5 reads `part` lines across the receipts, never file names. Its lines, one
   kind each:
   `verify-quint-receipt 1`; `model <sha256>`; `bounds <sha256>`; `runner <sha256>`;
   `helper <sha256>`; `part <name>`;
   `canary <instance> <bound> <count>`; `pass <instance> <bound> <names>`;
   `witness <instance> <bound> <name>`;
   `mutant <slug> <instance> <bound> <property> <sha256>`; `seconds <n>`. The first
   five come first, once each, and `seconds` comes last. Between them each `part`
   line is followed by the lines of the runs that part made, up to the next `part`
   line, so every result stands under the part that made it, and check 7 reads it
   there; the canary a pass part ran stands under that part. A `pass` line's names
   are the arguments its run was given, written from the same list (QM15, "Each
   run's count"). *Alternative: the part's name as a field of every result line.*
   It needs no rule of position. It gives up the lines as they are, which the
   controls here and in QM17 match. The join fails on a kind it does not know, as
   the other two formats do (`quint/verify.txt` and a patch's header). The helper
   computes the digests and reads the receipts for the join, so the runner stays
   POSIX `sh`. A process that fails, or is stopped, leaves no receipt.
8. **What the recipe prints.** The fragments are what Verification matches, so they are
   part of the proposal. The first line, the roster (the instance's line and one line
   for each shard) and each run's line are QM15's and do not change. A part prints the
   first line, the instance's roster line, the line of its own shard if it is a pass
   part, each run's line, and ends
   `verify-quint: <dir>: part <name> done in <secs> s: <r> runs; a receipt, not a verdict`.
   The join prints the first line and the whole roster as soon as its static checks
   pass, before it reads a receipt. Once every check has passed it prints QM15's
   closing lines, which move into it: for each instance
   `verify-quint: <instance>: <p> properties hold for <n> steps, in <N> pass runs`,
   then the `not mutation-tested:` line, and the last line, which gains a count:
   `verify-quint: <dir>: verified in <secs> s: <counts>, <r> runs, <q> receipts`,
   where `<secs>` is the receipts' seconds summed and `<r>` their runs, and the last
   word is `receipt` when `<q>` is 1, as the first line has `instance`. In the whole
   run the first line and the roster are printed once, before the first run, as
   today, and the join adds only the closing lines. With four pass
   shards: 33 runs and 1 receipt for the whole run. The six parts run alone make 36
   runs, the canary in each of four pass processes, and write 6 receipts, and the
   join over them is green. The one page that quotes the last line changes with it
   (Files touched).
9. **New failures**, each on the `verify-quint: FAILED:` line:

   | Failure | The message holds |
   | --- | --- |
   | A part the bounds do not give | `is not a part of` |
   | A receipt already there | `already holds` |
   | The join: a part with no receipt | `no receipt for <part>` |
   | The join: a receipt of another model or other bounds, or made by another runner or helper | `was made on another` |
   | The join: a receipt of a part the bounds do not give | `is not a part of` |
   | The join: a part in two receipts | `two receipts for <part>` |
   | The join: a property in no pass line, or in two | `is in no pass receipt`, `is in two pass receipts` |
   | The join: a pass line without its canary | `holds a pass and no canary` |
   | The join: a witness or a mutant missing or twice | its name, and `no receipt` or `two receipts` |
   | The join: a `mutant` line whose instance, property or SHA-256 is not the patch's | the slug, and `was made on another` |
   | The join: a `mutant` line of a slug the directory does not hold | the slug, and `is not a patch of` |
   | The join: a result under a part that is not its own (check 7) | the part, the result's name, and `belongs to another part` |
   | The join: a receipt line of an unknown kind | the kind |

   The failures of a shard count and of the guard are QM15's, and
   `did not start` is QM14's.

## Claims this ticket checks

Row 12 is the README's, and the letters are those the six tickets of the split share,
so one claim has one letter from QM14 to QM19. Each is settled by a run or a read and
quoted. An answer that differs from the one stated is a design change: stop and bring
it to the maintainer. Neither H nor K was run for this ticket's text.

| # | Claim | Check |
| --- | --- | --- |
| 12 | The local half only: each part's seconds at the base, and the whole recipe's total beside the baseline's. The whole run makes the 30 runs it makes at the base, so the one `quint` job's time moves by the join's static checks alone. Whether every CI job of the split finishes in its time is QM18's | step 7 |
| H | A property whose body is a top-level conjunction makes Apalache check one state invariant more than was named (QM03's ruling 14, run then; QM05 saw the same on a `forall` over an `and`). The canary names every property, so it fails every process that runs a pass before any shard's own count is read | step 6: the control "a property Apalache splits", on each pass part alone |
| K | The join needs the Quint CLI alone: `just quint parse` passes both guards of the `quint` recipe with neither Apalache nor the evaluator installed (read in the `Justfile`'s comment, lines 524 to 550; not run) | step 2: the comment and the guard's two lines, quoted; step 5: the join's log, which holds no run's line and no port. The first run on a machine without the two installs is QM18's join job |

## Non-goals

- No change to what the model says: `quint/pachinko.qnt` and every patch under
  `quint/mutants/` are not edited.
- No domain is shrunk, no bound lowered, no instance, property, witness or mutant
  dropped (shared rule 5). The canary is not cut.
- The bind failure's report is QM14's. The cut, the partition guard, the
  `pass-shards` line and the count check of each shard's run are QM15's: this ticket
  calls them and changes none.
- No `mutant-shards` line, no cut of the patches, and no patch checked by one shard
  and not another: QM17's. The one mutants part holds and checks every patch of its
  instance. `quint/verify.txt` is not edited here.
- Nothing in `.github/workflows/ci.yml`: no job, no job name, no matrix, no upload or
  download of a receipt, and no timeout. QM18's. The job table of
  `docs/reference/quality-gates.md` is QM18's with them.
- No sizing of QM05's shards, no `--apalache-config`, `--backend` or
  `--random-transitions`, and nothing about the order with QM05: QM19's.
- No run joins a server another run started, and nothing about how a run gets its
  port changes: a part's runs pick, probe and log as the whole run's do (QM03's
  ruling 6). Whether shared rule 10's words must name the new recipes is an open
  point.
- No change to what `checked` compares: each run's count equals the names on its
  command line (QM03's ruling 14 stands).
- No retry of a run, no watchdog, and no process is killed. Parts are not run in
  parallel by the recipe; a developer may run them by hand in several terminals.
- No change to `just check`'s recipe list in `pyproject.toml`, and none to the `quint`
  recipe's guard or to an installer.
- No second instance and no inductive run: QM21's, QM09's and QM13's. The part names
  and the receipt's kinds leave room for both.
- No edit to another ticket. Step 2 lists each sentence of a `todo` ticket that
  quotes the recipe's last line or that a ruling of step 4 makes false, and the
  list is handed back, as QM15's is.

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

`<id>` is `QM16`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm16/plan.md`: step 3, with the `conformance` and
  `breakage` lenses, before any tracked file changes. The **Stop** for the ruling on
  "Design proposed" follows it, in step 4.
- Checkpoint 2, the diff, with the controls' output: step 9, with the `conformance`
  and `breakage` lenses, before the final commit.

## Files touched

Find each sentence with `rg` at the base; the line numbers in this ticket are of
`0774928`, and QM14 and QM15 have moved those of the two scripts since.

| Path | Class | Content |
| --- | --- | --- |
| `scripts/verify-quint.sh` | shared, own lines | a part run in a process of its own (a pass shard with the canary; the witnesses; the mutants), the receipts, the join, the whole run ending in the join over its own receipt, and the header comment, which states points 1, 2, 3 and 7 |
| `scripts/verify-quint-model.py` | shared, own lines | the digests and the reading of receipts for the join; the docstring and the usage line |
| `Justfile` | shared, own lines | the `verify-quint` comment; `verify-quint-part` and `verify-quint-join`, each with a comment |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | "The recipe": the parts, the receipts and the join; what a green run shows, which is the same as before, now through the join; and what it does not: that a receipt could not have been written by hand |
| `docs/reference/commands.md` | shared, own lines | the `just verify-quint` row; rows for the two new recipes; the list of recipes outside `just check` (lines 31 to 34) |
| `docs/reference/quality-gates.md` | shared, own lines | "Outside the gate": the two new recipes in the list of recipes `just check` does not run, and the sentence on `verify-quint` there. The job table and "On `main`" are QM18's |
| `docs/reference/configuration.md` | shared, own lines | the two scripts' rows |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | "Verify the Quint model": the green line it quotes, what a receipt is, and how to run one part and the join by hand |
| `docs/how-to/develop-locally.md` | shared, own lines | "Quint": what the recipe runs |
| `AGENTS.md` | shared, own lines | the block on `docs/specs/`: its sentence on ports, as the ruling on "Shared rule 10 and the new recipes" has it. Its list of the recipes that reach the network is read and not changed: both new recipes are offline |
| `docs/decisions/0021-project-managed-quint-cli.md`, `docs/reference/testing.md`, `docs/explanation/security-model.md`, `docs/project/repository-map.md` | shared, own lines | only a sentence that the change makes false; step 8 reads each and says so if none |
| `.scratch/quint-model/QM16-parts-receipts-join.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a control shows is needed, and the lines step 4's ruling replaces, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | QM16's Status cell; rows in "Names every ticket uses" for the two recipes and a receipt; shared rule 10, only if the ruling amends it |

## Steps

1. **Worktree and baseline.** Start `ticket/qm16-parts-receipts-join` from the commit the
   brief names and record its full id as `base`. It must hold QM15 and T45:
   `quint/verify.txt` has the lines `pachinko_walk max-steps=5` and
   `pachinko_walk pass-shards=1`, matched whole with `grep -Fx`. Run `just initialize`
   (network, authorised), then `just check` on the untouched worktree, and quote its last
   line, headed by the commit. Build `low` as Verification does, run
   `just verify-quint <low>` with the base's scripts, and keep its whole output with its
   exit status: it is the baseline every later run is compared with. Its last line must
   say 36 properties, 10 witnesses, 18 mutants and 33 runs. If a count differs, stop and
   say so.
2. **Read and probe before writing.** No tracked file changes in this step. Work in
   `ai_tmp/qm16/`. Read QM14's and QM15's hand-backs for every line the recipe prints at
   the base and for the helper's subcommands. Settle claim K by reading and quoting.
   List every sentence in the pages of Files touched that the change makes false, with
   its replacement, and the same for the `todo` tickets, whose list is handed back and
   not applied. Write `ai_tmp/qm16/plan.md`, for the builder's own use:
   - the receipt's format and the join's seven checks, each beside the line of the
     base's script whose guarantee it carries, and the order the join makes them in;
   - the outline of the runner's change against points 1 to 8: how one script serves
     the whole run, a part and the join, and where each writes its receipt;
   - every line the recipe prints at the base beside the line it will print;
   - each control of step 6 and how it is built;
   - the edit to each page in Files touched.
3. **Read the plan against these questions** (ruling 2: no checkpoint).
   - Can the join print the last line when a property was named in no pass, a
     witness or a mutant never ran, or a receipt came from another model or bound?
   - Is any member of a shard, or any expected run, read from a receipt instead of
     derived from the model?
   - Can two receipts exchange their `part` lines, or a receipt outlive a change to
     either script, and the join still print the last line?
   - Can a pass be counted in a process where the canary was not violated?
   - Does any guarantee in the header of `scripts/verify-quint.sh` at the base have
     no counterpart in the plan?
   - Does anything lower a bound, shrink a domain, drop a run or edit the model?
   - Does the plan build anything that is QM17's, QM18's or QM19's?
4. **The ruling.** Given on 2026-12-08 (ruling 1): the recommended answers. Go on.
5. **Red, then the recipe, green.** First the red this ticket starts from, on the
   untouched base, each quoted with its exit status:
   `just verify-quint-part pachinko_walk.pass-1of4 <receipts>` and
   `just verify-quint-join <receipts>` fail because `just` has no such recipe, and
   the baseline's last line counts no receipt. Then add the helper's subcommands,
   the runner's parts, receipts and join, and the two `Justfile` recipes. Run
   `just verify-quint <low>` and quote its whole output and exit
   status, headed by the commit and "with uncommitted changes". Then run each of
   the six parts of `low` in a process of its own, one after another, into one receipts
   directory under `ai_tmp/qm16/`, then the join over that directory, and quote
   each with its exit status and each receipt whole. Every one exits 0, and the
   join ends `36 runs, 6 receipts`. Compare with step 1's baseline: the same 36
   names in the same order in the roster of the whole run and of the join, the same
   ten witnesses reached in the whole run and in the witnesses part, and each of
   the 18 mutants caught by the property the baseline names, in the whole run and
   in the mutants part. Run `sh -n scripts/verify-quint.sh`. The script must also run
   under macOS's `/bin/sh`, which is bash 3.2: no array, no `local`, no `[[`.
6. **Red: every new branch that fails closed.** Verification builds each control, from
   the copies `low` and `tiny`. `quint/` is never edited. A control that trips an
   earlier check does not pass: its row's message is missing from the FAILED line,
   and that is a control to rebuild.

   | Control | Built how | The recipe must print |
   | --- | --- | --- |
   | A part the bounds do not give | `just verify-quint-part pachinko_walk.pass-5of4` | `is not a part of`, with no run made and no receipt written |
   | A part of another count | `pachinko_walk.pass-1of5` | `is not a part of` |
   | A mutants part of another count | `pachinko_walk.mutants-1of2` | `is not a part of` |
   | A receipt already there | the same part run twice into one directory | `already holds`, with no run made and the first receipt unchanged |
   | The join: a part with no receipt | a copy of step 5's receipts, one pass receipt removed | `no receipt for pachinko_walk.pass-4of4` |
   | The join: a dropped property | a copy whose one pass line loses its last name. Positive control: `cmp` with the original exits 1 | `is in no pass receipt`, naming it |
   | The join: a property twice | that name added to another receipt's pass line | `is in two pass receipts` |
   | The join: another model | a copy whose every `model` line is 64 zeros | `was made on another` |
   | The join: other bounds | the join run on a copy of `low` whose bound is 5, with step 5's receipts | `was made on another` |
   | The join: another runner, and another helper | a copy whose every `runner` line is 64 zeros, and a second whose every `helper` line is | `was made on another`, each |
   | The join: a receipt of a part the bounds do not give | a copy in which one pass receipt's `part` line names `pachinko_walk.pass-5of4` | `is not a part of` |
   | The join: a part in two receipts | a copy that holds the witnesses receipt a second time, under another file name | `two receipts for pachinko_walk.witnesses` |
   | The join: two pass parts under each other's names | a copy in which the `part` lines of two pass receipts are exchanged, every other line as it was | `belongs to another part`, naming one of the two parts |
   | The join: a receipt of another version | a copy whose one receipt starts `verify-quint-receipt 2` | `is not 'verify-quint-receipt 1'` |
   | The join: a pass without its canary | a copy whose one receipt loses its `canary` line | `holds a pass and no canary` |
   | The join: a pass receipt with two canaries | a copy whose one pass receipt holds its `canary` line twice | `holds 2 canaries` |
   | The join: a canary with another count | a copy whose one `canary` line ends in `36` instead of `37` | `checked 36 state invariants, not 37` |
   | The join: a pass receipt with its canary after its pass | a copy in which one pass receipt's `canary` and `pass` lines are exchanged | `belongs to another part`, naming the part |
   | The join: a witness missing | a copy whose witnesses receipt loses one `witness` line | the witness's name, and `no receipt` |
   | The join: a witness twice | that line added to a pass part's receipt | the witness's name, and `two receipts` |
   | The join: a mutant missing | a copy whose mutants receipt loses one `mutant` line | the slug, and `no receipt` |
   | The join: a mutant twice | that line added to the witnesses part's receipt | the slug, and `two receipts` |
   | The join: a receipt of another patch | a copy whose one `mutant` line ends in 64 zeros | the slug, and `was made on another` |
   | The join: a patch dropped from the directory after its receipt was written | the join run on a copy of `low` without one patch, with step 5's receipts | the slug, and `is not a patch of` |
   | The join: an unknown kind | a line `extra 1` added to one receipt | `extra` |
   | A part stopped after writing its receipt | `pachinko_walk.mutants-1of1` on `tiny` whose stdout closes right after `caught by`, so the closing `say` fails after `write-receipt` publishes | exits 1 and leaves no receipt in the directory |
   | A survivor in the mutants part | a copy of `tiny` that gains a second patch, `qm05-control`, which appends a comment, as QM03's survivor does | on the copy, the mutants part: one `caught by` line, then `survives`, and no receipt |
   | A property that fails late, whole | QM03's `ScratchLate`, on a copy of `tiny` | `violated on the unchanged model`, naming it, after `Canary violated`, and no `verified in` line |
   | A property that fails late, in parts | the same copy: the pass part that holds it, read from the roster, run alone; then every other part; then the join | that part fails naming it and writes no receipt; the others pass; the join prints `no receipt for` that part |
   | A property Apalache splits | `val ScratchSplit`, a top-level `and` of two conditions that hold, added to `pachinko` on a copy of `tiny` | whole, and each pass part alone: `Apalache checked 39 state invariants, not 38`, from the canary, which names the copy's 37 properties and `Canary`; no receipt is written. The witnesses part passes |
   | An instance that no patch names | a copy of `tiny` whose model gains a second instance, `pachinko_scratch`, which is `pachinko_walk`'s module under that name at the file's end, with its own bound of 3 in the copy's `verify.txt`, no shard count and no patch | `just verify-quint-part pachinko_scratch.mutants-1of1` on the copy: `is not a part of`, with no run made and no receipt written. The whole run on the copy exits 0 with a last line of 2 instances, 28 runs and 1 receipt, so its join asked no mutants part of that instance |

   The split property's row shows what fires first. The canary names every property,
   so a split property fails every process that runs a pass before any shard's own
   count is read (claim H). The last row's 28 runs are the copy's 16 (one
   canary, four pass runs, ten witnesses and one mutant), and for the second instance one
   canary, one pass run, since it has no shard count, and ten witnesses. The branches without a row, each read in review:
   the join's run count, check 6; a part's own run-count refusal (when the runs a part
   made do not equal what the part needs); a `mutant` line whose instance or property is not
   the patch's, which shares its branch with the digest (and Check 1's mutant unknown-instance
   and wrong-bound messages, each naming the slug and `was made on another`); a canary under a
   later pass part of its instance in a multi-part receipt; a mutants part under
   another mutants part's name, which needs two and is QM17's control; a receipt
   whose digests match and whose line names another bound; a receipts directory
   that is missing, is empty or holds an entry that is not a receipt; and the
   post-publish failure branches that cannot be triggered reliably without fault injection
   (`HUP`/`INT`/`TERM` during or right after `write-receipt`, rollback `rm -f` failing on an
   unwritable receipts directory, and staging-file `os.unlink` failure in `cmd_write_receipt`).
   QM03's 47 red controls, which the whole run must still refuse each with its own message, are the
   lead's to rerun on the Mac.
7. **Offline, clean and timed.** Run the whole recipe on `tiny`, one part and the join
   under a denial that blocks the external network and allows loopback, as QM03's
   step 7 does, with the loopback control passing and §11's two `curl` controls
   failing inside the same denial. Show, as that step does, that a run writes
   nothing in the worktree outside `_apalache-out/`, a receipts directory outside
   the tree included. Quote the total of the whole run on `low` beside step 1's
   baseline, and each part's seconds: the local half of claim 12.
8. **Words.** Edit each page in Files touched, then run `just check-docs` and
   `just check-agents`. Decision 0022 gains what a green run now shows: the same as
   before, read from the receipts by the join; and what it does not: that a receipt
   could not have been written by hand. `docs/how-to/work-with-the-specs.md` says
   that a part ends in a receipt and only the join in a verdict.
9. **Read the whole diff against these questions** (ruling 2: the lead's Sol review
   follows on the pull request).
   - For each row of step 6, does the recipe fail for the stated reason?
   - Is there a failing branch with no row and no line in the list of those read?
   - Can a receipt be written when a run of its part failed, was skipped or was
     interrupted? Can a command in the new code fail and the script go on?
   - Does the join derive its expected runs by the same static code the parts use,
     and could that code drop a run from both without either noticing?
   - Is any line the recipe printed before, which a `todo` ticket or a page
     matches, changed without being listed in the plan?
   - Would the script behave the same under dash on a CI runner as under bash 3.2?
   - Does every page agree on what a part, a receipt and the join are? Does any
     page say a part's green end is a verdict?
   - Do `just check` and its length stay as they were?
10. **Commit and hand back.** Commit the work. Rerun Verification and quote it,
    headed by the full commit id. Set `status: done` here and in the README's index,
    write the hand-back notes, and commit the record. Then run `just check` once
    more, on the record's commit, and show its last line and an empty
    `git status --short`. Run `git fetch origin`; if `quint-spec` moved in a way that
    touches a file under Files touched, merge it, rerun `just check` and Verification,
    and requote both. Push the branch and open the pull request into `quint-spec`
    (ruling 3). Its `quint` check still runs the whole recipe in one job and may time out
    at 90 minutes; that is known and is not a reason to change anything.

## Acceptance criteria

- Step 5's red is quoted: at the base neither new recipe exists, and the last line
  counts no receipt.
- `just verify-quint <low>` exits 0. Its quoted output shows the
  bound; the roster, which holds the baseline's 36 names in the baseline's order;
  `Canary` violated once; four pass runs of nine properties each; the ten
  witnesses reached; the 18 mutants each caught by the property the baseline
  names; and the last line with 33 runs and 1 receipt. The run on the committed `quint/`
  is the lead's.
- The six parts of `low`, each run in a process of its own, exit 0 and write one receipt
  each, quoted whole. Each pass part made two runs, the canary first, the
  witnesses part ten and the mutants part 18. None prints `verified in`, and each
  ends `a receipt, not a verdict`.
- The join over those six receipts exits 0 with the whole run's first line, roster
  and `not mutation-tested:` line, and a last line with 36 runs and 6 receipts. It
  ran no `verify`. The mutants part caught each mutant by the property the whole
  run names.
- A dropped property and a mutant with no receipt each fail the join, quoted with
  the exit status and the name on the FAILED line.
- Two pass receipts that exchanged their `part` lines fail the join with
  `belongs to another part`, and a receipt whose `runner` or `helper` digest is not
  the script's fails it with `was made on another`, each quoted.
- A mutant in two receipts, a `mutant` line with another digest and a patch dropped
  from the directory each fail the join with the slug on the FAILED line, and so do
  a part in two receipts and a receipt of a part the bounds do not give, with the
  part.
- On the copy with a second instance that no patch names, a mutants part of that
  instance is refused by name, and the whole run is green in 28 runs.
- A property Apalache splits in two fails the whole run and every pass part at the
  canary's count, quoted, and a part that failed wrote no receipt.
- A failed shard fails the whole: the late property fails its part after that
  part's own canary, the part writes no receipt, every other part of the copy
  passes, the join over their receipts fails for that part's, and the whole run
  prints no `verified in` line.
- Each other row of step 6 makes the recipe exit 1 with its message, quoted with its
  exit status.
- Every `verify` the recipe ran used a port the OS had just assigned, and no line
  of any log names port 8822. The join's logs hold no run's line.
- `quint/pachinko.qnt`, every patch, `quint/verify.txt`, `pyproject.toml` and
  `.github/workflows/ci.yml` are unchanged: `git diff "$base"...HEAD --stat` names
  none of them.
- The whole recipe's local total is quoted beside the baseline's, with each part's
  seconds.
- Decision 0022 and every page in Files touched describe the parts, the receipts
  and the join, and `just check-docs` and `just check-agents` pass.
- Each claim, 12 in its local half, H and K, has its outcome recorded with what
  settled it.
- Any point that could not be built as recommended is recorded, with the maintainer's
  answer, and the list of sentences in `todo` tickets is handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` on `PATH`, after `~/.cargo/bin`. It builds its two copies and
every control itself. The part names and the receipt's lines are points 5 and 7's.

```sh
set -eu
git rev-parse HEAD
status=$(git status --short)
test -z "$status"
out=ai_tmp/qm16/verify
r=$out/receipts
controls=$out/controls
mkdir -p "$out"
rm -rf "${r:?}" "${controls:?}"
mkdir "$r" "$controls"
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 36 properties, 10 witnesses, 18 mutants'

# The two copies. low: every mutant, 4 steps, four shards. tiny: one mutant, 3 steps.
low=$out/low
tiny=$out/tiny
rm -rf "${low:?}" "${tiny:?}"
grep -Fx 'pachinko_walk max-steps=5' quint/verify.txt
grep -E '^pachinko_walk pass-shards=[0-9]+$' quint/verify.txt
for copy in low:4 tiny:3; do
    cp -R quint "$out/${copy%:*}"
    sed -e "s/^pachinko_walk max-steps=5\$/pachinko_walk max-steps=${copy#*:}/" \
        -e 's/^pachinko_walk pass-shards=.*/pachinko_walk pass-shards=4/' \
        quint/verify.txt >| "$out/${copy%:*}/verify.txt"
    grep -Fx "pachinko_walk max-steps=${copy#*:}" "$out/${copy%:*}/verify.txt"
    grep -Fx 'pachinko_walk pass-shards=4' "$out/${copy%:*}/verify.txt"
done
kept=qm04-new-pocket-counter-short
test -f "$tiny/mutants/$kept.patch"
for patch in "$tiny"/mutants/*.patch; do
    test "$patch" = "$tiny/mutants/$kept.patch" || rm "${patch:?}"
done
pass_parts='pachinko_walk.pass-1of4 pachinko_walk.pass-2of4 pachinko_walk.pass-3of4 pachinko_walk.pass-4of4'
parts="$pass_parts pachinko_walk.witnesses pachinko_walk.mutants-1of1"

# caught <log> <out>: the log's `caught by` lines, less seconds and port, sorted.
caught() {
    grep -E ": caught by [A-Za-z0-9_]+ $run\$" "$1" >| "$2.lines"
    sed 's/ ([0-9][0-9]* s, port [0-9][0-9]*)$//' "$2.lines" >| "$2.cut"
    sort "$2.cut" >| "$2"
}

# Green, whole: one process, every part, then the join over its one receipt.
just check-quint
if just verify-quint "$low" >| "$out/whole.log" 2>&1; then st=0; else st=$?; fi
echo "whole: exit $st"
test "$st" -eq 0
head -n 1 "$out/whole.log" | grep -Fx "verify-quint: $low: $counts"
test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$out/whole.log")" -eq 1
for k in 1 2 3 4; do
    grep -Ex "verify-quint: pachinko_walk: pass $k of 4: 9 properties hold for 4 steps $run" "$out/whole.log"
done
grep -Fx 'verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs' "$out/whole.log"
test "$(grep -Ec " reached $run\$" "$out/whole.log")" -eq 10
test "$(grep -Ec ": caught by [A-Za-z0-9_]+ $run\$" "$out/whole.log")" -eq 18
test "$(grep -Ec ", port [0-9]+\)\$" "$out/whole.log")" -eq 33
if grep -F ', port 8822)' "$out/whole.log"; then exit 1; else test "$?" -eq 1; fi
tail -n 1 "$out/whole.log" | grep -Ex "verify-quint: $low: verified in [0-9]+ s: $counts, 33 runs, 1 receipt"
grep '^verify-quint: pachinko_walk: max-steps 4; properties: ' "$out/whole.log" >| "$out/roster.whole"
test "$(wc -l < "$out/roster.whole")" -eq 1
grep '^verify-quint: not mutation-tested: ' "$out/whole.log" >| "$out/untested.whole"
test "$(wc -l < "$out/untested.whole")" -eq 1
caught "$out/whole.log" "$out/caught.whole"
test "$(wc -l < "$out/caught.whole")" -eq 18

# Green, in parts: a process a part, each ending in a receipt and none in a verdict,
# then the join, which gives the whole run's verdict and counts.
for p in $parts; do
    if just verify-quint-part "$p" "$r" "$low" >| "$out/$p.log" 2>&1; then st=0; else st=$?; fi
    echo "$p: exit $st"
    test "$st" -eq 0
    test -s "$r/$p.receipt"
    grep -Fx "part $p" "$r/$p.receipt"
    test "$(grep -Ec '^(model|bounds|runner|helper) [0-9a-f]{64}$' "$r/$p.receipt")" -eq 4
    case $p in
        *.witnesses) made=10 ;;
        *.mutants-*) made=18 ;;
        *) made=2 ;;
    esac
    tail -n 1 "$out/$p.log" | grep -E "^verify-quint: $low: part $p done in [0-9]+ s: $made runs; a receipt, not a verdict\$"
    test "$(grep -Ec ", port [0-9]+\)\$" "$out/$p.log")" -eq "$made"
    if grep -F ', port 8822)' "$out/$p.log"; then exit 1; else test "$?" -eq 1; fi
    if grep -F 'verified in' "$out/$p.log"; then exit 1; else test "$?" -eq 1; fi
done
for p in $pass_parts; do
    test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$out/$p.log")" -eq 1
    grep -Fx 'canary pachinko_walk 4 37' "$r/$p.receipt"
done
if grep '^canary ' "$r/pachinko_walk.witnesses.receipt"; then exit 1; else test "$?" -eq 1; fi
test "$(grep -c '^witness pachinko_walk 4 witness_' "$r/pachinko_walk.witnesses.receipt")" -eq 10

mutants=pachinko_walk.mutants-1of1
test "$(grep -c '^mutant ' "$r/$mutants.receipt")" -eq 18
if grep -E '^(canary|pass|witness) ' "$r/$mutants.receipt"; then exit 1; else test "$?" -eq 1; fi
caught "$out/$mutants.log" "$out/caught.part"
cmp "$out/caught.whole" "$out/caught.part"

if just verify-quint-join "$r" "$low" >| "$out/join.log" 2>&1; then st=0; else st=$?; fi
echo "join: exit $st"
test "$st" -eq 0
head -n 1 "$out/join.log" | grep -Fx "verify-quint: $low: $counts"
tail -n 1 "$out/join.log" | grep -Ex "verify-quint: $low: verified in [0-9]+ s: $counts, 36 runs, 6 receipts"
grep '^verify-quint: pachinko_walk: max-steps 4; properties: ' "$out/join.log" >| "$out/roster.join"
cmp "$out/roster.whole" "$out/roster.join"
grep -Fx 'verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs' "$out/join.log"
grep '^verify-quint: not mutation-tested: ' "$out/join.log" >| "$out/untested.join"
cmp "$out/untested.whole" "$out/untested.join"
if grep -F ', port ' "$out/join.log"; then exit 1; else test "$?" -eq 1; fi

# Red. refuses_join <name> <text> [dir]: the join fails on the receipts and says <text>.
# The directory is low unless one is given, here and in refuses_part.
refuses_join() {
    if just verify-quint-join "$controls/$1" "${3:-$low}" >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
}
# differs <name> <receipt>: the copy's receipt is not the original's.
differs() {
    if cmp -s "$r/$2" "$controls/$1/$2"; then exit 1; else test "$?" -eq 1; fi
}

cp -R "$r" "$controls/missing-part"
rm "$controls/missing-part/pachinko_walk.pass-4of4.receipt"
refuses_join missing-part 'no receipt for pachinko_walk.pass-4of4'

cp -R "$r" "$controls/dropped"
sed -n '/^pass /s/.* //p' "$r/pachinko_walk.pass-2of4.receipt" >| "$out/dropped.name"
test "$(wc -l < "$out/dropped.name")" -eq 1
IFS= read -r dropped < "$out/dropped.name"
sed '/^pass /s/ [A-Za-z_][A-Za-z0-9_]*$//' "$r/pachinko_walk.pass-2of4.receipt" >| "$controls/dropped/pachinko_walk.pass-2of4.receipt"
differs dropped pachinko_walk.pass-2of4.receipt
refuses_join dropped 'is in no pass receipt'
grep -F -- "$dropped" "$controls/dropped.failed"

cp -R "$r" "$controls/twice"
sed "/^pass /s/\$/ $dropped/" "$r/pachinko_walk.pass-3of4.receipt" >| "$controls/twice/pachinko_walk.pass-3of4.receipt"
differs twice pachinko_walk.pass-3of4.receipt
refuses_join twice 'is in two pass receipts'
grep -F -- "$dropped" "$controls/twice.failed"

cp -R "$r" "$controls/other-model"
zeros=0000000000000000000000000000000000000000000000000000000000000000
for p in $parts; do
    sed "s/^model .*/model $zeros/" "$r/$p.receipt" >| "$controls/other-model/$p.receipt"
    differs other-model "$p.receipt"
done
refuses_join other-model 'was made on another'

# Another runner, and another helper: a receipt does not outlive a change to a script.
for kind in runner helper; do
    cp -R "$r" "$controls/other-$kind"
    for p in $parts; do
        sed "s/^$kind .*/$kind $zeros/" "$r/$p.receipt" >| "$controls/other-$kind/$p.receipt"
        differs "other-$kind" "$p.receipt"
    done
    refuses_join "other-$kind" 'was made on another'
done

cp -R "$r" "$controls/foreign-part"
sed 's/^part pachinko_walk\.pass-4of4$/part pachinko_walk.pass-5of4/' \
    "$r/pachinko_walk.pass-4of4.receipt" >| "$controls/foreign-part/pachinko_walk.pass-4of4.receipt"
differs foreign-part pachinko_walk.pass-4of4.receipt
refuses_join foreign-part 'is not a part of'

cp -R "$r" "$controls/part-twice"
cp "$r/pachinko_walk.witnesses.receipt" "$controls/part-twice/again.receipt"
refuses_join part-twice 'two receipts for pachinko_walk.witnesses'

# Two pass parts under each other's names. Every property is still in exactly one
# receipt, so only the comparison of each part with its own shard can fail.
cp -R "$r" "$controls/swapped"
sed 's/^part pachinko_walk\.pass-1of4$/part pachinko_walk.pass-2of4/' \
    "$r/pachinko_walk.pass-1of4.receipt" >| "$controls/swapped/pachinko_walk.pass-1of4.receipt"
sed 's/^part pachinko_walk\.pass-2of4$/part pachinko_walk.pass-1of4/' \
    "$r/pachinko_walk.pass-2of4.receipt" >| "$controls/swapped/pachinko_walk.pass-2of4.receipt"
differs swapped pachinko_walk.pass-1of4.receipt
differs swapped pachinko_walk.pass-2of4.receipt
refuses_join swapped 'belongs to another part'
grep -E 'pachinko_walk\.pass-[12]of4' "$controls/swapped.failed"

cp -R "$r" "$controls/other-bound"
cp -R "$low" "$controls/low-5"
sed 's/^pachinko_walk max-steps=4$/pachinko_walk max-steps=5/' "$low/verify.txt" >| "$controls/low-5/verify.txt"
grep -Fx 'pachinko_walk max-steps=5' "$controls/low-5/verify.txt"
refuses_join other-bound 'was made on another' "$controls/low-5"

cp -R "$r" "$controls/receipt-version"
sed '1s/^verify-quint-receipt 1$/verify-quint-receipt 2/' \
    "$r/pachinko_walk.witnesses.receipt" >| "$controls/receipt-version/pachinko_walk.witnesses.receipt"
differs receipt-version pachinko_walk.witnesses.receipt
refuses_join receipt-version "is not 'verify-quint-receipt 1'"

cp -R "$r" "$controls/no-canary"
grep '^canary ' "$r/pachinko_walk.pass-1of4.receipt"
sed '/^canary /d' "$r/pachinko_walk.pass-1of4.receipt" >| "$controls/no-canary/pachinko_walk.pass-1of4.receipt"
refuses_join no-canary 'holds a pass and no canary'

cp -R "$r" "$controls/canary-twice"
awk '/^canary / { print; print; next } { print }' \
    "$r/pachinko_walk.pass-1of4.receipt" >| "$controls/canary-twice/pachinko_walk.pass-1of4.receipt"
differs canary-twice pachinko_walk.pass-1of4.receipt
refuses_join canary-twice 'holds 2 canaries'

cp -R "$r" "$controls/canary-count"
sed 's/^canary pachinko_walk 4 37$/canary pachinko_walk 4 36/' \
    "$r/pachinko_walk.pass-1of4.receipt" >| "$controls/canary-count/pachinko_walk.pass-1of4.receipt"
differs canary-count pachinko_walk.pass-1of4.receipt
refuses_join canary-count 'checked 36 state invariants, not 37'

cp -R "$r" "$controls/canary-after-pass"
awk '/^canary / { c = $0; next } /^pass / { print; print c; next } { print }' \
    "$r/pachinko_walk.pass-1of4.receipt" >| "$controls/canary-after-pass/pachinko_walk.pass-1of4.receipt"
differs canary-after-pass pachinko_walk.pass-1of4.receipt
refuses_join canary-after-pass 'belongs to another part'
grep -F 'pachinko_walk.pass-1of4' "$controls/canary-after-pass.failed"

sed -n '/^witness /s/.* //p' "$r/pachinko_walk.witnesses.receipt" >| "$out/witness.names"
tail -n 1 "$out/witness.names" >| "$out/witness.name"
IFS= read -r witness < "$out/witness.name"
cp -R "$r" "$controls/witness-missing"
grep -Fx "witness pachinko_walk 4 $witness" "$r/pachinko_walk.witnesses.receipt"
grep -Fxv "witness pachinko_walk 4 $witness" "$r/pachinko_walk.witnesses.receipt" >| "$controls/witness-missing/pachinko_walk.witnesses.receipt"
differs witness-missing pachinko_walk.witnesses.receipt
refuses_join witness-missing 'no receipt'
grep -F -- "$witness" "$controls/witness-missing.failed"

cp -R "$r" "$controls/witness-twice"
awk -v line="witness pachinko_walk 4 $witness" '/^seconds / { print line } { print }' \
    "$r/pachinko_walk.pass-1of4.receipt" >| "$controls/witness-twice/pachinko_walk.pass-1of4.receipt"
differs witness-twice pachinko_walk.pass-1of4.receipt
refuses_join witness-twice 'two receipts'
grep -F -- "$witness" "$controls/witness-twice.failed"

sed -n 's/^mutant \([a-z0-9-]*\) .*/\1/p' "$r/$mutants.receipt" >| "$out/slugs"
tail -n 1 "$out/slugs" >| "$out/slug"
IFS= read -r slug < "$out/slug"
cp -R "$r" "$controls/mutant-missing"
grep "^mutant $slug " "$r/$mutants.receipt"
grep -v "^mutant $slug " "$r/$mutants.receipt" >| "$controls/mutant-missing/$mutants.receipt"
differs mutant-missing "$mutants.receipt"
refuses_join mutant-missing 'no receipt'
grep -F -- "$slug" "$controls/mutant-missing.failed"

grep "^mutant $slug " "$r/$mutants.receipt" >| "$out/mutant.line"
test "$(wc -l < "$out/mutant.line")" -eq 1
IFS= read -r line < "$out/mutant.line"
cp -R "$r" "$controls/mutant-twice"
awk -v line="$line" '/^seconds / { print line } { print }' \
    "$r/pachinko_walk.witnesses.receipt" >| "$controls/mutant-twice/pachinko_walk.witnesses.receipt"
differs mutant-twice pachinko_walk.witnesses.receipt
refuses_join mutant-twice 'two receipts'
grep -F -- "$slug" "$controls/mutant-twice.failed"

cp -R "$r" "$controls/other-patch"
sed "/^mutant $slug /s/ [0-9a-f]*\$/ $zeros/" "$r/$mutants.receipt" >| "$controls/other-patch/$mutants.receipt"
differs other-patch "$mutants.receipt"
refuses_join other-patch 'was made on another'
grep -F -- "$slug" "$controls/other-patch.failed"

cp -R "$r" "$controls/patch-dropped"
cp -R "$low" "$controls/low-dropped"
rm "$controls/low-dropped/mutants/$slug.patch"
refuses_join patch-dropped 'is not a patch of' "$controls/low-dropped"
grep -F -- "$slug" "$controls/patch-dropped.failed"

cp -R "$r" "$controls/unknown-kind"
awk '/^seconds / { print "extra 1" } { print }' \
    "$r/pachinko_walk.witnesses.receipt" >| "$controls/unknown-kind/pachinko_walk.witnesses.receipt"
differs unknown-kind pachinko_walk.witnesses.receipt
refuses_join unknown-kind 'extra'

# Red, through a part. refuses_part <name> <part> <text> [dir]: the part fails, says
# <text>, and writes no receipt.
refuses_part() {
    mkdir "$controls/$1.receipts"
    if just verify-quint-part "$2" "$controls/$1.receipts" "${4:-$low}" >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$3" "$controls/$1.failed"
    /bin/ls -A "$controls/$1.receipts" >| "$controls/$1.ls"
    test ! -s "$controls/$1.ls"
}
refuses_part part-5of4 pachinko_walk.pass-5of4 'is not a part of'
refuses_part part-1of5 pachinko_walk.pass-1of5 'is not a part of'
refuses_part part-mutants pachinko_walk.mutants-1of2 'is not a part of'
for name in part-5of4 part-1of5 part-mutants; do
    if grep -F ', port ' "$controls/$name.log"; then exit 1; else test "$?" -eq 1; fi
done

cp "$r/pachinko_walk.witnesses.receipt" "$out/witnesses.before"
if just verify-quint-part pachinko_walk.witnesses "$r" "$low" >| "$controls/already-there.log" 2>&1; then st=0; else st=$?; fi
echo "already-there: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$controls/already-there.log" >| "$controls/already-there.failed"
grep -F 'already holds' "$controls/already-there.failed"
if grep -F ', port ' "$controls/already-there.log"; then exit 1; else test "$?" -eq 1; fi
cmp "$out/witnesses.before" "$r/pachinko_walk.witnesses.receipt"

# An instance that no patch names has no mutants part. The copy's second instance is
# pachinko_walk's module under another name, with a bound of its own and no count.
cp -R "$tiny" "$controls/two-instances"
test "$(grep -c -Fx 'module pachinko_walk {' quint/pachinko.qnt)" -eq 1
sed -n '/^module pachinko_walk {$/,$p' quint/pachinko.qnt |
    sed '1s/pachinko_walk/pachinko_scratch/' >> "$controls/two-instances/pachinko.qnt"
grep -Fx 'module pachinko_scratch {' "$controls/two-instances/pachinko.qnt"
printf 'pachinko_scratch max-steps=3\n' >> "$controls/two-instances/verify.txt"
refuses_part no-patch pachinko_scratch.mutants-1of1 'is not a part of' "$controls/two-instances"
if grep -F ', port ' "$controls/no-patch.log"; then exit 1; else test "$?" -eq 1; fi
if just verify-quint "$controls/two-instances" >| "$controls/two-instances.log" 2>&1; then st=0; else st=$?; fi
echo "two-instances: exit $st"
test "$st" -eq 0
tail -n 1 "$controls/two-instances.log" |
    grep -Ex 'verify-quint: [^ ]+: verified in [0-9]+ s: 2 instances, 36 properties, 10 witnesses, 1 mutants, 28 runs, 1 receipt'

# before_canary <name> <line>: a copy of tiny whose model has <line> just before Canary.
canary='  val Canary = last == StepInit'
test "$(grep -c -Fx -- "$canary" quint/pachinko.qnt)" -eq 1
before_canary() {
    cp -R "$tiny" "$controls/$1"
    awk -v add="$2" -v at="$canary" '$0 == at { print add } { print }' quint/pachinko.qnt >| "$controls/$1/pachinko.qnt"
    grep -Fx -- "$2" "$controls/$1/pachinko.qnt"
}
before_canary split-property '  val ScratchSplit = and { state.leases.length() >= 0, state.pockets.keys().size() >= 0 }'
# The first lease takes two steps, a publish and a pull, and the canary run stops at one.
before_canary late-property '  val ScratchLate = state.leases.length() < 1'
# A second patch, after the kept one in the sorted order, that only appends a comment.
cp -R "$tiny" "$controls/survivor"
cp quint/pachinko.qnt "$controls/survivor.qnt"
echo '// a comment changes nothing a property can see' >> "$controls/survivor.qnt"
if diff -u quint/pachinko.qnt "$controls/survivor.qnt" >| "$controls/survivor.diff"; then exit 1; else test "$?" -eq 1; fi
{
    printf '%s\n' '# mutant: a control, not a mutation of the queue' '# instance: pachinko_walk' \
        '# property: OneActiveLeasePerPocket' '--- a/quint/pachinko.qnt' '+++ b/quint/pachinko.qnt'
    sed '1,2d' "$controls/survivor.diff"
} >| "$controls/survivor/mutants/qm05-control.patch"

# A property Apalache splits fails the canary's count in the whole run and in every
# pass part, and no part writes a receipt. The witnesses part passes.
if just verify-quint "$controls/split-property" >| "$controls/split-whole.log" 2>&1; then st=0; else st=$?; fi
echo "split-whole: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$controls/split-whole.log" | grep -F 'Apalache checked 39 state invariants, not 38'
for k in 1 2 3 4; do
    refuses_part "split-$k" "pachinko_walk.pass-${k}of4" 'Apalache checked 39 state invariants, not 38' "$controls/split-property"
done
mkdir "$controls/split-witnesses.receipts"
if just verify-quint-part pachinko_walk.witnesses "$controls/split-witnesses.receipts" "$controls/split-property" >| "$controls/split-witnesses.log" 2>&1; then st=0; else st=$?; fi
echo "split-witnesses: exit $st"
test "$st" -eq 0
test -s "$controls/split-witnesses.receipts/pachinko_walk.witnesses.receipt"
tail -n 1 "$controls/split-witnesses.log" | grep -E "^verify-quint: $controls/split-property: part pachinko_walk\.witnesses done in [0-9]+ s: 10 runs; a receipt, not a verdict\$"

# after_canary <log>: the log's one FAILED line comes after its one canary line.
after_canary() {
    grep -n -E "^verify-quint: pachinko_walk: Canary violated $run\$" "$1" >| "$1.canary"
    grep -n '^verify-quint: FAILED:' "$1" >| "$1.at"
    test "$(wc -l < "$1.canary")" -eq 1
    test "$(wc -l < "$1.at")" -eq 1
    test "$(cut -d : -f 1 "$1.canary")" -lt "$(cut -d : -f 1 "$1.at")"
}
# A property that fails late, whole: after the canary, and no verdict.
if just verify-quint "$controls/late-property" >| "$controls/late-whole.log" 2>&1; then st=0; else st=$?; fi
echo "late-whole: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$controls/late-whole.log" >| "$controls/late-whole.failed"
grep -F 'violated on the unchanged model' "$controls/late-whole.failed"
grep -Fw 'ScratchLate' "$controls/late-whole.failed"
after_canary "$controls/late-whole.log"
if grep -F 'verified in' "$controls/late-whole.log"; then exit 1; else test "$?" -eq 1; fi
# In parts: the part whose shard the roster puts it in fails after its own canary and
# writes no receipt, every other part passes, and the join fails for that part.
grep -E '^verify-quint: pachinko_walk: pass [1-4] of 4: properties: (.* )?ScratchLate( |$)' \
    "$controls/late-whole.log" >| "$controls/late.shard"
test "$(wc -l < "$controls/late.shard")" -eq 1
k=$(sed 's/^verify-quint: pachinko_walk: pass \([1-4]\) of 4: .*/\1/' "$controls/late.shard")
owner="pachinko_walk.pass-${k}of4"
echo "ScratchLate is in $owner"
refuses_part late-owner "$owner" 'violated on the unchanged model' "$controls/late-property"
grep -Fw 'ScratchLate' "$controls/late-owner.failed"
after_canary "$controls/late-owner.log"
mkdir "$controls/late-others"
for p in $parts; do
    test "$p" != "$owner" || continue
    if just verify-quint-part "$p" "$controls/late-others" "$controls/late-property" >| "$controls/late-$p.log" 2>&1; then st=0; else st=$?; fi
    echo "late, $p: exit $st"
    test "$st" -eq 0
    test -s "$controls/late-others/$p.receipt"
done
/bin/ls "$controls/late-others" >| "$controls/late-others.ls"
test "$(wc -l < "$controls/late-others.ls")" -eq 5
refuses_join late-others "no receipt for $owner" "$controls/late-property"

refuses_part survivor "$mutants" 'survives' "$controls/survivor"
test "$(grep -Ec ": caught by [A-Za-z0-9_]+ $run\$" "$controls/survivor.log")" -eq 1

# A part stopped after write-receipt publishes (broken stdout pipe on its closing
# `say`) must fail and remove the receipt it published.
mkdir "$controls/post-publish.receipts"
(
    if just verify-quint-part "$mutants" "$controls/post-publish.receipts" "$tiny" 2>"$controls/post-publish.err"; then
        echo 0 >| "$controls/post-publish.exit"
    else
        echo $? >| "$controls/post-publish.exit"
    fi
) | while IFS= read -r line; do
    printf '%s\n' "$line"
    case $line in
        *'caught by'*) break ;;
    esac
done >| "$controls/post-publish.out"
IFS= read -r st < "$controls/post-publish.exit"
echo "post-publish: exit $st"
test "$st" -eq 1
grep -E ": caught by [A-Za-z0-9_]+ $run\$" "$controls/post-publish.out"
/bin/ls -A "$controls/post-publish.receipts" >| "$controls/post-publish.ls"
test ! -s "$controls/post-publish.ls"

just check-docs
just check-agents
just check
status=$(git status --short)
test -z "$status"
```

Each `if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and
each follows its positive control: the `verified in` line and the 33 port lines are
matched in the whole run's log first, and a `canary` line in every pass receipt before
the witnesses' and the mutants' receipts are shown to hold none. `caught` saves each
stage to a file by a checked command, so a `grep` that failed is not read as an empty
list. `refuses_join` and `refuses_part` look for their text on the recipe's own
`verify-quint: FAILED:` line, as QM03's `refuses` does, and print the exit status.
`differs` shows that a doctored receipt is not the original, so a `sed` or an `awk`
that matched nothing is not read as a control; the `grep` before each other edit is
its positive control. `refuses_part` also shows that a part that failed wrote no
receipt, with the listing saved by a checked command. The swap leaves every `pass`
line as it was, so checks 2 to 4 pass on it and only check 7 can refuse it; if the
join names another failure there, the order of the checks is not point 1's. The copy
with two instances is built from `tiny`, for the reason "Revised on 2026-12-08" gives. `after_canary` takes the line numbers of the one canary line and the
one FAILED line, so a late property reported before the canary fails. The late
property's owner is read from the copy's own roster, the five other parts of that
copy are run into one directory, and the join over them must name the owner's
receipt as the one it lacks. Step 7 holds the denial and the timings.

The lines this script gained for the swap, the two scripts' digests, the mutants'
three rows, the second instance and the late property in parts were written without
being run, as no prototype of the join exists. The copies
`two-instances`, `split-property`, `late-property` and `survivor` were run whole on the
Mac on 2026-12-08, with the base's recipe: each ended as its row says, receipts aside. If one does not
hold on the built recipe, correct it and record the correction under Departures.

## Hand-back notes

### Base and branch

- Base (`base`): `0a0dc61e512e59650abf3eb6fa5596159ef35894` (`origin/mk-quint-split-tickets`).
- Branch: `ticket/qm16-parts-receipts-join`, targeting pull request base `quint-spec`.
- Work commit: `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` (`Add parts, receipts and the join to verify-quint (QM16)`).
- Confirmed at base `0a0dc61e512e59650abf3eb6fa5596159ef35894`: `grep -Fx` matched `pachinko_walk max-steps=5` and `pachinko_walk pass-shards=1` in `quint/verify.txt`.

### Baseline

Host: Ubuntu 24.04 x86_64, 2 vCPUs, 7.8 GiB RAM, non-root user `antigravity`, `/bin/sh -> dash`.

#### Untouched `just check` at `0a0dc61e512e59650abf3eb6fa5596159ef35894` (exit 0)

```text
All checks passed and the worktree is unchanged.
```

#### Step 5 red checks at `0a0dc61e512e59650abf3eb6fa5596159ef35894`

```text
$ just verify-quint-part pachinko_walk.pass-1of4 ai_tmp/qm16/red-receipts
error: justfile does not contain recipe `verify-quint-part`
# exit 1

$ just verify-quint-join ai_tmp/qm16/red-receipts
error: justfile does not contain recipe `verify-quint-join`
# exit 1
```

#### Step 1 baseline `just verify-quint ai_tmp/qm16/baseline/low` at `0a0dc61e512e59650abf3eb6fa5596159ef35894` (exit 0)

```text
verify-quint: ai_tmp/qm16/baseline/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: pachinko_walk: max-steps 4; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree PullBatchPositive OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer OutstandingOnlyWhileLeased UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullWithinLease effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release LeaseHolderPullsWithinLease PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued ConsumerIdAcceptedOnFirstUse ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: pass 1 of 4: properties: LeasedHasOneActiveLease PullBatchPositive OneActiveLeasePerConsumer PocketPositionsBelowNext effect_Supersede effect_HoldRecord FiredMatchesGuards PublishAnsweredByOneRule ExclusivePocket
verify-quint: pachinko_walk: pass 2 of 4: properties: UnleasedHasNoActiveLease OnePocketPerKey OutstandingOnlyWhileLeased RecordPositionsBelowNext effect_DropStalePublish effect_PullFindsNoPocket UnansweredStepChangesNothing QueuedRecordKeepsPosition OldestFirst
verify-quint: pachinko_walk: pass 3 of 4: properties: HeldVersionNotNewer OneRecordPerKeyPerPocket UniquePocketPosition effect_PublishIntoNewPocket effect_PullWithinLease effect_ReleaseRequeuesPocket ActionsNameTheirLease_release ShedVersionIsQueued OneVisitPerKeyPerLease
verify-quint: pachinko_walk: pass 4 of 4: properties: HeldCopiesAgree OneActiveLeasePerPocket UniqueRecordPosition effect_PublishNewKey effect_PullClaimsFrontPocket effect_RequeueUnsettledRecord LeaseHolderPullsWithinLease ConsumerIdAcceptedOnFirstUse HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: Canary violated (70 s, port 47761)
verify-quint: pachinko_walk: pass 1 of 4: 9 properties hold for 4 steps (242 s, port 58989)
verify-quint: pachinko_walk: pass 2 of 4: 9 properties hold for 4 steps (167 s, port 51961)
verify-quint: pachinko_walk: pass 3 of 4: 9 properties hold for 4 steps (248 s, port 49677)
verify-quint: pachinko_walk: pass 4 of 4: 9 properties hold for 4 steps (343 s, port 38831)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (40 s, port 55509)
verify-quint: pachinko_walk: witness_PublishNewKey reached (41 s, port 39235)
verify-quint: pachinko_walk: witness_Supersede reached (41 s, port 52779)
verify-quint: pachinko_walk: witness_DropStalePublish reached (40 s, port 54323)
verify-quint: pachinko_walk: witness_PullWithinLease reached (47 s, port 58939)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (40 s, port 45711)
verify-quint: pachinko_walk: witness_HoldRecord reached (41 s, port 47723)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (40 s, port 37341)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (46 s, port 54059)
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (45 s, port 54689)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (59 s, port 59759)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (43 s, port 45615)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (44 s, port 45131)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (43 s, port 41957)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (43 s, port 46475)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (40 s, port 58501)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (38 s, port 37277)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (40 s, port 37895)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (40 s, port 33647)
verify-quint: qm05-batch-exceeds-cap: caught by OldestFirst (75 s, port 39223)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (49 s, port 51857)
verify-quint: qm05-empty-batch-not-answered: caught by effect_PullWithinLease (51 s, port 60127)
verify-quint: qm05-held-key-handed-again: caught by OneVisitPerKeyPerLease (45 s, port 37865)
verify-quint: qm05-lease-holder-told-no-pocket: caught by LeaseHolderPullsWithinLease (41 s, port 57625)
verify-quint: qm05-release-leaves-record-held: caught by OutstandingOnlyWhileLeased (45 s, port 33309)
verify-quint: qm05-second-consumer-handed-leased-pocket: caught by ExclusivePocket (43 s, port 60083)
verify-quint: qm05-stale-publish-requeues-held-record: caught by HeldSetStableUntilLeaseEnds (47 s, port 37107)
verify-quint: qm05-zero-pull-batch: caught by PullBatchPositive (39 s, port 43527)
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule ConsumerIdAcceptedOnFirstUse
verify-quint: ai_tmp/qm16/baseline/low: verified in 2501 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 33 runs
```

Note that the baseline's last line counts no receipt (`33 runs`).

### Claims

- **Claim 12 (local half):** confirmed on `low` (`max-steps=4`, `pass-shards=4`, all 18 mutants) at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` (see Time budget below). Whole run took `2530 s` (`33 runs, 1 receipt`) against the baseline's `2501 s` (`33 runs`, +29 s / +1.2% within normal run-to-run variance on 2 vCPUs). Each of the six parts ran in its own process (`293 s`, `259 s`, `321 s`, `433 s`, `420 s`, `1004 s`; sum `2730 s`, `36 runs, 6 receipts` with the three extra canary runs). The committed 5-step `quint/` run is the lead's on Mac and CI's in QM18.
- **Claim H:** confirmed at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` on `split-property`. Whole run and all four pass parts (`split-1` through `split-4`) each exited 1 at the canary's count (`verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38`) before any shard ran and wrote no receipt; the witnesses part passed (`exit 0`, `420 s: 10 runs; a receipt, not a verdict`).
- **Claim K:** confirmed by reading the source at `0a0dc61e512e59650abf3eb6fa5596159ef35894` and by the join log at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee`.
  - `Justfile` lines 557–565, 583–588 and 602–605 call `scripts/install-apalache.sh --check -- "$@"` and `scripts/install-quint-evaluator.sh --check -- "$@"` before invoking the Quint CLI.
  - `scripts/install-apalache.sh` lines 289–291:

    ```sh
    case $1 in
        parse | typecheck | run | test | repl | docs) exit 0 ;;
    esac
    ```

  - `scripts/install-quint-evaluator.sh` lines 436–438:

    ```sh
    case $1 in
        parse | typecheck | compile | docs) exit 0 ;;
    esac
    ```

  - `just verify-quint-join` calls only `just quint parse "$model" --out="$tmp/model.json"` (never `verify`, `typecheck`, `run`, `test`, `compile` or `repl`), and its log at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` contains zero run lines and zero port matches (`grep -F ', port ' ai_tmp/qm16/verify/join.log` exited 1).

### Design rulings

Maintainer rulings of 2026-12-08 (section "Revised on 2026-12-08"):

- Recommended answers stood on all nine design points and on both Open points ("Shared rule 10 and the new recipes" and "Shared rule 6").
- None of design point 1's three further bindings (pinned tools, commit, inputs read once) was added.
- Shared rule 10's text in `.scratch/quint-model/README.md` was kept unchanged; `AGENTS.md`'s port sentence in the `docs/specs/` block added `just verify-quint-part`; shared rule 6 stood unchanged.
- QM17 is deferred (mutants remain one part `<instance>.mutants-1of1`); QM19 is closed.
- Every design point was built as recommended with no changes.

### Checkpoint 1: the plan

Per maintainer ruling 2 of 2026-12-08, both checkpoints are replaced by one Codex Sol review of the finished pull request run by the lead on Mac; no Codex review was run here. The builder wrote `ai_tmp/qm16/plan.md` and answered Step 3's seven questions against it before editing tracked files:

1. *Missing property, witness, mutant, or foreign model/bound receipt:* no — Checks 1, 2, 4 (witnesses), 4 (patches), and 6 all fail closed before closing lines print.
2. *Any shard member or expected run read from a receipt:* no — the join runs `quint parse`, `lists`, `verify.txt`, `cut`, `partition`, `mutants`, patch headers, and SHA-256 digests itself and checks receipts strictly against those derived expectations.
3. *Swapped `part` lines or receipt outliving a script change:* no — Check 7 ties every line under `part <name>` to that part's expected shard (in order), witnesses, or instance mutants, and Check 1 compares `runner` and `helper` SHA-256 digests.
4. *Pass counted without canary violated in that process:* no — every pass part runs `run_canary` before `run_pass_shard` and Check 3 requires every receipt holding a `pass` line for an instance to hold one `canary` line with `p + 1` checked.
5. *Base header guarantee without counterpart:* none — all QM03/QM14/QM15 static, symlink/NUL, cut/partition, canary, per-run `checked`, witness, mutant, port/server, and run-count guarantees remain intact.
6. *Bounds lowered, domains shrunk, runs dropped, or model edited:* none — `quint/` is untouched.
7. *Anything belonging to QM17, QM18, or QM19:* none — `mutant-shards` remains refused as an unknown kind, mutants stay `<instance>.mutants-1of1`, `.github/workflows/` is untouched, and no shard sizing was changed.

### Checkpoint 2: the diff

Per maintainer ruling 2 of 2026-12-08, no Codex review was run here. The builder reviewed the complete diff (`git diff 0a0dc61e512e59650abf3eb6fa5596159ef35894...7aee96bb3d1f6e39f0a0020e78fc953a128271ee`) against Step 9's eight questions:

1. *Each row of Step 6 fails for the stated reason:* yes — verified across all 26 rows in Verification and `split-property` witnesses, plus unit tests in `ai_tmp/qm16/draft/test_helper.py` exercising exact check order (`unknown-kind` before digests, `foreign-part` before `missing-part`, Checks 2–4 before Check 7).
2. *Failing branches without a Step 6 row:* read and unit-tested where synthetic: Check 6 run-count mismatch (`scripts/verify-quint-model.py`), `mutant` line with wrong instance or property, two-mutants-parts ownership (QM17), matching-digest receipt with wrong run bound, empty/missing/symlink/non-`*.receipt` receipts directory, empty CLI paths, `write-receipt` atomic `os.link` race, and temp-dir cleanup failure unlinking `$receipt_out` before failing.
3. *Receipt written on failure/skip/interrupt or silent command failure:* no — `set -eu`, receipts are written atomically (`mkstemp` + `os.link` + `os.unlink`) only after all runs and the run-count assertion pass, failed `$tmp` removal unlinks `$receipt_out`, and all helper/runner helper functions avoid subshell `fail` calls.
4. *Join derives expected runs via the same static code:* yes — shared static block (`files`, `parse`, `lists`, `verify.txt`, `cut`, `partition`, `mutants`, `digests`) plus `read_mutant_headers` and `build_mutants_expected`, with `cmd_join` re-running `cmd_partition` over the cut shard files and `build_mutants_expected` asserting `lines == m`.
5. *Pre-existing output lines changed:* only the closing `verified in` line gained `, <q> receipt(s)` as planned; every other line matches base character for character.
6. *POSIX `sh` parity between `dash` and `bash 3.2`:* no arrays, no `local`, no `[[`, POSIX parameter expansions only; `sh -n`, `dash -n`, `bash -n`, and `shellcheck` all pass clean.
7. *Handbook consistency:* every edited page agrees on parts, receipts and the join and states that a part ends `a receipt, not a verdict` and only the join prints `verified in`. Read `docs/decisions/0021-project-managed-quint-cli.md`, `docs/reference/testing.md`, and `docs/explanation/security-model.md` in full: no sentence in any of those three pages was made false, so none was edited.
8. *`just check` unchanged:* `pyproject.toml` is untouched; `git diff 0a0dc61e512e59650abf3eb6fa5596159ef35894...7aee96bb3d1f6e39f0a0020e78fc953a128271ee --stat` names only files in `Files touched` (zero changes to `quint/`, `pyproject.toml`, or `.github/workflows/`):

```text
 .scratch/quint-model/README.md                  |   3 +
 AGENTS.md                                       |   2 +-
 Justfile                                        |  31 +-
 docs/decisions/0022-quint-model-of-the-queue.md |  46 +-
 docs/how-to/develop-locally.md                  |  20 +-
 docs/how-to/work-with-the-specs.md              |  43 +-
 docs/project/repository-map.md                  |   2 +-
 docs/reference/commands.md                      |   9 +-
 docs/reference/configuration.md                 |   4 +-
 docs/reference/quality-gates.md                 |  10 +-
 scripts/verify-quint-model.py                   | 763 +++++++++++++++++-
 scripts/verify-quint.sh                         | 982 ++++++++++++++++--------
 12 files changed, 1565 insertions(+), 350 deletions(-)
```

### Time budget

Measured on Ubuntu 24.04 x86_64, 2 vCPUs, 7.8 GiB RAM (`low`: `max-steps=4`, `pass-shards=4`, all 18 mutants; `tiny`: `max-steps=3`, `pass-shards=4`, 1 mutant):

| Run | Commit | Runs | Receipts | Seconds |
| --- | --- | --- | --- | --- |
| Baseline `just verify-quint` (`low`, whole) | `0a0dc61` | 33 | — | 2501 s |
| QM16 `just verify-quint` (`low`, whole) | `7aee96b` | 33 | 1 | 2530 s |
| `just verify-quint-part pachinko_walk.pass-1of4` (`low`) | `7aee96b` | 2 | 1 | 293 s |
| `just verify-quint-part pachinko_walk.pass-2of4` (`low`) | `7aee96b` | 2 | 1 | 259 s |
| `just verify-quint-part pachinko_walk.pass-3of4` (`low`) | `7aee96b` | 2 | 1 | 321 s |
| `just verify-quint-part pachinko_walk.pass-4of4` (`low`) | `7aee96b` | 2 | 1 | 433 s |
| `just verify-quint-part pachinko_walk.witnesses` (`low`) | `7aee96b` | 10 | 1 | 420 s |
| `just verify-quint-part pachinko_walk.mutants-1of1` (`low`) | `7aee96b` | 18 | 1 | 1004 s |
| `just verify-quint-join` (`low`, sum of 6 parts) | `7aee96b` | 36 | 6 | 2730 s |
| Offline `just verify-quint` (`tiny`, whole, `unshare -rn`) | `7aee96b` | 16 | 1 | 799 s |
| Offline `just verify-quint-part pachinko_walk.mutants-1of1` (`tiny`, `unshare -rn`) | `7aee96b` | 1 | 1 | 51 s |

### Departures

- **Pixi bootstrap:** the sandbox VM did not have `pixi` preinstalled. Downloaded `pixi` v0.83.0 (exact version from `.github/actions/setup/action.yml`), verified its release SHA-256 (`pixi-x86_64-unknown-linux-musl.tar.gz: OK`), unpacked it into gitignored `ai_tmp/bin/pixi`, and ran `just initialize` (through `scripts/initialize.sh`) with `ai_tmp/bin` on `PATH`.
- **Linux sandbox scope (per "Revised on 2026-12-08"):** ran under Ubuntu 24.04 x86_64 as non-root `antigravity` with `/bin/sh -> dash`. The `unshare -rn` network denial with `lo` up worked here and was run in full (Step 7 below). The macOS `bash 3.2` run, the committed 5-step `quint/` run, and QM03's 47 red controls were not run here and remain the lead's on Mac.
- **Single `low` Verification run on committed tree:** before committing, ran unit tests (`ai_tmp/qm16/draft/test_helper.py`) and a fast `tiny` smoke test (`bad part names`, `mutants-1of1`, `already holds`, incomplete `join`). Then committed at `7aee96b` and ran the full `low` whole + 6 parts + join + all controls once inside the verbatim `Verification` script rather than running `low` a second time uncommitted (~90 minutes on 2 vCPUs).
- **Verification script:** ran verbatim under `dash` with zero modifications and zero port races (`did not start: ... could not bind` did not occur).

### Handed back

Sentences in `todo` tickets that quote the recipe's last line or pre-QM16 structure (not edited by this ticket):

- `.scratch/quint-model/QM20-start-constants.md` line 51: cites pre-QM15/pre-QM16 `expected=$((i * (2 + w) + m))` (already noted by QM15; run counting now lives in `finish_join` / `cmd_join` over receipts).
- `.scratch/quint-model/QM20-start-constants.md` line 735: quotes `verified in <secs> s: <counts>, <r> runs, <q> receipts` without noting singular `1 receipt` for a whole run (its line 670 `grep` matches only through `19 mutants,`).
- `.scratch/quint-model/QM18-ci-one-job-per-part.md` lines 758 and 773: quote pre-T45/pre-QM17-deferral `48 runs and 12 receipts` (already covered by QM18's 2026-12-08 revision).
- `.scratch/quint-model/QM13-inductive-exclusivity.md` lines 369, 603 and 776: describe extending the pre-split script directly (already noted in QM13's 2026-12-08 note).
- None of `QM06` to `QM12` or `tickets/T*.md` quotes the recipe's last line.

### Verification

All outputs below ran at commit `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` under `dash` (`/bin/sh -> dash`).

#### Verbatim `Verification` script at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` (exit 0)

```text
7aee96bb3d1f6e39f0a0020e78fc953a128271ee
pachinko_walk max-steps=5
pachinko_walk pass-shards=1
pachinko_walk max-steps=4
pachinko_walk pass-shards=4
pachinko_walk max-steps=3
pachinko_walk pass-shards=4
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
whole: exit 0
verify-quint: ai_tmp/qm16/verify/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: pachinko_walk: pass 1 of 4: 9 properties hold for 4 steps (256 s, port 57765)
verify-quint: pachinko_walk: pass 2 of 4: 9 properties hold for 4 steps (182 s, port 54879)
verify-quint: pachinko_walk: pass 3 of 4: 9 properties hold for 4 steps (244 s, port 39829)
verify-quint: pachinko_walk: pass 4 of 4: 9 properties hold for 4 steps (355 s, port 45455)
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
verify-quint: ai_tmp/qm16/verify/low: verified in 2530 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 33 runs, 1 receipt
pachinko_walk.pass-1of4: exit 0
part pachinko_walk.pass-1of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-1of4 done in 293 s: 2 runs; a receipt, not a verdict
pachinko_walk.pass-2of4: exit 0
part pachinko_walk.pass-2of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-2of4 done in 259 s: 2 runs; a receipt, not a verdict
pachinko_walk.pass-3of4: exit 0
part pachinko_walk.pass-3of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-3of4 done in 321 s: 2 runs; a receipt, not a verdict
pachinko_walk.pass-4of4: exit 0
part pachinko_walk.pass-4of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-4of4 done in 433 s: 2 runs; a receipt, not a verdict
pachinko_walk.witnesses: exit 0
part pachinko_walk.witnesses
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.witnesses done in 420 s: 10 runs; a receipt, not a verdict
pachinko_walk.mutants-1of1: exit 0
part pachinko_walk.mutants-1of1
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.mutants-1of1 done in 1004 s: 18 runs; a receipt, not a verdict
canary pachinko_walk 4 37
canary pachinko_walk 4 37
canary pachinko_walk 4 37
canary pachinko_walk 4 37
join: exit 0
verify-quint: ai_tmp/qm16/verify/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: ai_tmp/qm16/verify/low: verified in 2730 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 36 runs, 6 receipts
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
missing-part: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-4of4
dropped: exit 1
verify-quint: FAILED: OldestFirst for pachinko_walk is in no pass receipt
twice: exit 1
verify-quint: FAILED: OldestFirst for pachinko_walk is in two pass receipts: ai_tmp/qm16/verify/controls/twice/pachinko_walk.pass-2of4.receipt and ai_tmp/qm16/verify/controls/twice/pachinko_walk.pass-3of4.receipt
other-model: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-model/pachinko_walk.mutants-1of1.receipt: model digest 0000000000000000000000000000000000000000000000000000000000000000 was made on another model
other-runner: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-runner/pachinko_walk.mutants-1of1.receipt: runner digest 0000000000000000000000000000000000000000000000000000000000000000 was made on another runner
other-helper: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-helper/pachinko_walk.mutants-1of1.receipt: helper digest 0000000000000000000000000000000000000000000000000000000000000000 was made on another helper
foreign-part: exit 1
verify-quint: FAILED: pachinko_walk.pass-5of4 (in ai_tmp/qm16/verify/controls/foreign-part/pachinko_walk.pass-4of4.receipt) is not a part of ai_tmp/qm16/verify/low
part-twice: exit 1
verify-quint: FAILED: two receipts for pachinko_walk.witnesses: ai_tmp/qm16/verify/controls/part-twice/again.receipt, ai_tmp/qm16/verify/controls/part-twice/pachinko_walk.witnesses.receipt
swapped: exit 1
verify-quint: FAILED: under pachinko_walk.pass-2of4 (in ai_tmp/qm16/verify/controls/swapped/pachinko_walk.pass-1of4.receipt), LeasedHasOneActiveLease belongs to another part
pachinko_walk max-steps=5
other-bound: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-bound/pachinko_walk.mutants-1of1.receipt: bounds digest b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590 was made on another bounds
canary pachinko_walk 4 37
no-canary: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/no-canary/pachinko_walk.pass-1of4.receipt holds a pass and no canary for pachinko_walk
witness pachinko_walk 4 witness_RequeueUnsettledRecord
witness-missing: exit 1
verify-quint: FAILED: no receipt for witness witness_RequeueUnsettledRecord on pachinko_walk
witness-twice: exit 1
verify-quint: FAILED: two receipts for witness witness_RequeueUnsettledRecord on pachinko_walk: ai_tmp/qm16/verify/controls/witness-twice/pachinko_walk.pass-1of4.receipt and ai_tmp/qm16/verify/controls/witness-twice/pachinko_walk.witnesses.receipt
mutant qm05-zero-pull-batch pachinko_walk 4 PullBatchPositive 0cc87c3a34a132021078ba4aef9cd7c6183db625340857872c95c008e1e0ab79
mutant-missing: exit 1
verify-quint: FAILED: no receipt for mutant qm05-zero-pull-batch
mutant-twice: exit 1
verify-quint: FAILED: two receipts for mutant qm05-zero-pull-batch: ai_tmp/qm16/verify/controls/mutant-twice/pachinko_walk.mutants-1of1.receipt and ai_tmp/qm16/verify/controls/mutant-twice/pachinko_walk.witnesses.receipt
other-patch: exit 1
verify-quint: FAILED: qm05-zero-pull-batch (in ai_tmp/qm16/verify/controls/other-patch/pachinko_walk.mutants-1of1.receipt) was made on another patch (got pachinko_walk PullBatchPositive 0000000000000000000000000000000000000000000000000000000000000000, expected pachinko_walk PullBatchPositive 0cc87c3a34a132021078ba4aef9cd7c6183db625340857872c95c008e1e0ab79)
patch-dropped: exit 1
verify-quint: FAILED: qm05-zero-pull-batch (in ai_tmp/qm16/verify/controls/patch-dropped/pachinko_walk.mutants-1of1.receipt) is not a patch of ai_tmp/qm16/verify/controls/low-dropped
unknown-kind: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/unknown-kind/pachinko_walk.witnesses.receipt line 17 is of a kind this recipe does not know, 'extra': 'extra 1'
part-5of4: exit 1
verify-quint: FAILED: pachinko_walk.pass-5of4 is not a part of ai_tmp/qm16/verify/low
part-1of5: exit 1
verify-quint: FAILED: pachinko_walk.pass-1of5 is not a part of ai_tmp/qm16/verify/low
part-mutants: exit 1
verify-quint: FAILED: pachinko_walk.mutants-1of2 is not a part of ai_tmp/qm16/verify/low
already-there: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/receipts already holds pachinko_walk.witnesses.receipt
module pachinko_scratch {
no-patch: exit 1
verify-quint: FAILED: pachinko_scratch.mutants-1of1 is not a part of ai_tmp/qm16/verify/controls/two-instances
two-instances: exit 0
verify-quint: ai_tmp/qm16/verify/controls/two-instances: verified in 1489 s: 2 instances, 36 properties, 10 witnesses, 1 mutants, 28 runs, 1 receipt
split-whole: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-1: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-2: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-3: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-4: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
late-whole: exit 1
verify-quint: FAILED: pachinko_walk: pass 1 of 4: violated on the unchanged model: ScratchLate
ScratchLate is in pachinko_walk.pass-1of4
late-owner: exit 1
verify-quint: FAILED: pachinko_walk: pass 1 of 4: violated on the unchanged model: ScratchLate
late, pachinko_walk.pass-2of4: exit 0
late, pachinko_walk.pass-3of4: exit 0
late, pachinko_walk.pass-4of4: exit 0
late, pachinko_walk.witnesses: exit 0
late, pachinko_walk.mutants-1of1: exit 0
late-others: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-1of4
survivor: exit 1
verify-quint: FAILED: qm05-control: survives: OneActiveLeasePerPocket held for 3 steps
Validated 56 pages and 57 canonical topics.
Validated AGENTS.md, 2 adapters, and 14 skills.
All checks passed and the worktree is unchanged.
```

#### Whole run on `low` at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` (exit 0)

```text
verify-quint: ai_tmp/qm16/verify/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: pachinko_walk: max-steps 4; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree PullBatchPositive OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer OutstandingOnlyWhileLeased UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullWithinLease effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release LeaseHolderPullsWithinLease PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued ConsumerIdAcceptedOnFirstUse ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: pass 1 of 4: properties: LeasedHasOneActiveLease PullBatchPositive OneActiveLeasePerConsumer PocketPositionsBelowNext effect_Supersede effect_HoldRecord FiredMatchesGuards PublishAnsweredByOneRule ExclusivePocket
verify-quint: pachinko_walk: pass 2 of 4: properties: UnleasedHasNoActiveLease OnePocketPerKey OutstandingOnlyWhileLeased RecordPositionsBelowNext effect_DropStalePublish effect_PullFindsNoPocket UnansweredStepChangesNothing QueuedRecordKeepsPosition OldestFirst
verify-quint: pachinko_walk: pass 3 of 4: properties: HeldVersionNotNewer OneRecordPerKeyPerPocket UniquePocketPosition effect_PublishIntoNewPocket effect_PullWithinLease effect_ReleaseRequeuesPocket ActionsNameTheirLease_release ShedVersionIsQueued OneVisitPerKeyPerLease
verify-quint: pachinko_walk: pass 4 of 4: properties: HeldCopiesAgree OneActiveLeasePerPocket UniqueRecordPosition effect_PublishNewKey effect_PullClaimsFrontPocket effect_RequeueUnsettledRecord LeaseHolderPullsWithinLease ConsumerIdAcceptedOnFirstUse HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: Canary violated (68 s, port 57499)
verify-quint: pachinko_walk: pass 1 of 4: 9 properties hold for 4 steps (256 s, port 57765)
verify-quint: pachinko_walk: pass 2 of 4: 9 properties hold for 4 steps (182 s, port 54879)
verify-quint: pachinko_walk: pass 3 of 4: 9 properties hold for 4 steps (244 s, port 39829)
verify-quint: pachinko_walk: pass 4 of 4: 9 properties hold for 4 steps (355 s, port 45455)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (38 s, port 33473)
verify-quint: pachinko_walk: witness_PublishNewKey reached (38 s, port 40103)
verify-quint: pachinko_walk: witness_Supersede reached (38 s, port 56639)
verify-quint: pachinko_walk: witness_DropStalePublish reached (39 s, port 56717)
verify-quint: pachinko_walk: witness_PullWithinLease reached (44 s, port 51775)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (40 s, port 59505)
verify-quint: pachinko_walk: witness_HoldRecord reached (39 s, port 43749)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (38 s, port 47681)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (45 s, port 38015)
verify-quint: pachinko_walk: witness_RequeueUnsettledRecord reached (45 s, port 40707)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (62 s, port 42283)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (44 s, port 59945)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (43 s, port 46119)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (44 s, port 58001)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (44 s, port 45509)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (39 s, port 54907)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (38 s, port 37715)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (39 s, port 56511)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (39 s, port 50643)
verify-quint: qm05-batch-exceeds-cap: caught by OldestFirst (81 s, port 51599)
verify-quint: qm05-batch-skips-oldest: caught by OldestFirst (48 s, port 39907)
verify-quint: qm05-empty-batch-not-answered: caught by effect_PullWithinLease (52 s, port 59437)
verify-quint: qm05-held-key-handed-again: caught by OneVisitPerKeyPerLease (44 s, port 49955)
verify-quint: qm05-lease-holder-told-no-pocket: caught by LeaseHolderPullsWithinLease (41 s, port 34483)
verify-quint: qm05-release-leaves-record-held: caught by OutstandingOnlyWhileLeased (45 s, port 43275)
verify-quint: qm05-second-consumer-handed-leased-pocket: caught by ExclusivePocket (44 s, port 56247)
verify-quint: qm05-stale-publish-requeues-held-record: caught by HeldSetStableUntilLeaseEnds (47 s, port 33743)
verify-quint: qm05-zero-pull-batch: caught by PullBatchPositive (36 s, port 34341)
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule ConsumerIdAcceptedOnFirstUse
verify-quint: ai_tmp/qm16/verify/low: verified in 2530 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 33 runs, 1 receipt
```

#### Six receipts of `low` and the join at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` (all exit 0)

All `cmp` checks against Step 1's baseline exited 0 (`roster whole == baseline`, `roster join == baseline`, `untested whole == baseline`, `untested join == baseline`, `witnesses whole == baseline`, `witnesses part == baseline`, `caught whole == baseline`, `caught part == baseline`).

```text
--- pachinko_walk.pass-1of4.receipt ---
verify-quint-receipt 1
model 4e8e9e2a10076a5471735d70c9dba41718485ef008edf1680db0d22bdc5ce584
bounds b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590
runner 2d017503cb49abbbaeac0b666c3d172d66ec8d76e9a3a4452faf3d68a8b0753e
helper f6c6eac791ecc2407956bef216f62728f2c6f89ccaa435210da898ef473b8663
part pachinko_walk.pass-1of4
canary pachinko_walk 4 37
pass pachinko_walk 4 LeasedHasOneActiveLease PullBatchPositive OneActiveLeasePerConsumer PocketPositionsBelowNext effect_Supersede effect_HoldRecord FiredMatchesGuards PublishAnsweredByOneRule ExclusivePocket
seconds 293

--- pachinko_walk.pass-2of4.receipt ---
verify-quint-receipt 1
model 4e8e9e2a10076a5471735d70c9dba41718485ef008edf1680db0d22bdc5ce584
bounds b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590
runner 2d017503cb49abbbaeac0b666c3d172d66ec8d76e9a3a4452faf3d68a8b0753e
helper f6c6eac791ecc2407956bef216f62728f2c6f89ccaa435210da898ef473b8663
part pachinko_walk.pass-2of4
canary pachinko_walk 4 37
pass pachinko_walk 4 UnleasedHasNoActiveLease OnePocketPerKey OutstandingOnlyWhileLeased RecordPositionsBelowNext effect_DropStalePublish effect_PullFindsNoPocket UnansweredStepChangesNothing QueuedRecordKeepsPosition OldestFirst
seconds 259

--- pachinko_walk.pass-3of4.receipt ---
verify-quint-receipt 1
model 4e8e9e2a10076a5471735d70c9dba41718485ef008edf1680db0d22bdc5ce584
bounds b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590
runner 2d017503cb49abbbaeac0b666c3d172d66ec8d76e9a3a4452faf3d68a8b0753e
helper f6c6eac791ecc2407956bef216f62728f2c6f89ccaa435210da898ef473b8663
part pachinko_walk.pass-3of4
canary pachinko_walk 4 37
pass pachinko_walk 4 HeldVersionNotNewer OneRecordPerKeyPerPocket UniquePocketPosition effect_PublishIntoNewPocket effect_PullWithinLease effect_ReleaseRequeuesPocket ActionsNameTheirLease_release ShedVersionIsQueued OneVisitPerKeyPerLease
seconds 321

--- pachinko_walk.pass-4of4.receipt ---
verify-quint-receipt 1
model 4e8e9e2a10076a5471735d70c9dba41718485ef008edf1680db0d22bdc5ce584
bounds b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590
runner 2d017503cb49abbbaeac0b666c3d172d66ec8d76e9a3a4452faf3d68a8b0753e
helper f6c6eac791ecc2407956bef216f62728f2c6f89ccaa435210da898ef473b8663
part pachinko_walk.pass-4of4
canary pachinko_walk 4 37
pass pachinko_walk 4 HeldCopiesAgree OneActiveLeasePerPocket UniqueRecordPosition effect_PublishNewKey effect_PullClaimsFrontPocket effect_RequeueUnsettledRecord LeaseHolderPullsWithinLease ConsumerIdAcceptedOnFirstUse HeldSetStableUntilLeaseEnds
seconds 433

--- pachinko_walk.witnesses.receipt ---
verify-quint-receipt 1
model 4e8e9e2a10076a5471735d70c9dba41718485ef008edf1680db0d22bdc5ce584
bounds b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590
runner 2d017503cb49abbbaeac0b666c3d172d66ec8d76e9a3a4452faf3d68a8b0753e
helper f6c6eac791ecc2407956bef216f62728f2c6f89ccaa435210da898ef473b8663
part pachinko_walk.witnesses
witness pachinko_walk 4 witness_PublishIntoNewPocket
witness pachinko_walk 4 witness_PublishNewKey
witness pachinko_walk 4 witness_Supersede
witness pachinko_walk 4 witness_DropStalePublish
witness pachinko_walk 4 witness_PullWithinLease
witness pachinko_walk 4 witness_PullClaimsFrontPocket
witness pachinko_walk 4 witness_HoldRecord
witness pachinko_walk 4 witness_PullFindsNoPocket
witness pachinko_walk 4 witness_ReleaseRequeuesPocket
witness pachinko_walk 4 witness_RequeueUnsettledRecord
seconds 420

--- pachinko_walk.mutants-1of1.receipt ---
verify-quint-receipt 1
model 4e8e9e2a10076a5471735d70c9dba41718485ef008edf1680db0d22bdc5ce584
bounds b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590
runner 2d017503cb49abbbaeac0b666c3d172d66ec8d76e9a3a4452faf3d68a8b0753e
helper f6c6eac791ecc2407956bef216f62728f2c6f89ccaa435210da898ef473b8663
part pachinko_walk.mutants-1of1
mutant qm03-claim-ignores-held-lease pachinko_walk 4 OneActiveLeasePerConsumer de6ced00e1461a399599013d0315d44b869297f607bda7ded6b1321e2ea94ad4
mutant qm03-claim-leaves-pocket-queued pachinko_walk 4 OneActiveLeasePerPocket 2380941e4a36cda6ead56b73b770ec8060c1945e83a28164dc308569c19ca987
mutant qm04-equal-rank-publish-replaces-payload pachinko_walk 4 UnansweredStepChangesNothing c51f8c479268dbd727f3d17c573d09c3e840d00826c8b62a1d05caa5692eef34
mutant qm04-higher-rank-on-leased-pocket-shed-as-stale pachinko_walk 4 ShedVersionIsQueued f50edd2d7035e3c017c39c34158301f7a7ccd948a5cd1ea8a487775b066b4918
mutant qm04-identical-stale-publish-lost pachinko_walk 4 effect_DropStalePublish 634c40c78c8416385704dc31f26de55ec4f89a4940d1c57bbba0d8d79b5e0dbd
mutant qm04-new-key-reuses-position pachinko_walk 4 UniqueRecordPosition c62b1cbc5d1dc53736f0577196747861b8b66cf435b6b30b13424bb45c825e54
mutant qm04-new-pocket-counter-short pachinko_walk 4 RecordPositionsBelowNext 8acd9a01ca0c99d23cb64517c9cb8d1c03e1caa504822b7c518b827b0cb8e3f8
mutant qm04-stale-publish-dropped-silently pachinko_walk 4 ShedVersionIsQueued 8f091620e040de6e90b8de5bf040d83fd858b410e82e834ea72fba73a715e3c4
mutant qm04-supersede-moves-position pachinko_walk 4 QueuedRecordKeepsPosition c49506912e729c1cd93e68bf52f1082fac6f9b2ea5f6c46775072fa874415362
mutant qm05-batch-exceeds-cap pachinko_walk 4 OldestFirst adbbac0e94e6e28ae0a59b4c5ec798b3a9ed54459798d6b4508ce2fcebb17544
mutant qm05-batch-skips-oldest pachinko_walk 4 OldestFirst 495a55e3bc6c2bd44c8731319ae0552e6a41ae8d307a1a39409ae99b13d52ed0
mutant qm05-empty-batch-not-answered pachinko_walk 4 effect_PullWithinLease 0fd5db620c1833c903f6d3ff2ce5ce6f07e16f726e6049607f0131cc9fa82a53
mutant qm05-held-key-handed-again pachinko_walk 4 OneVisitPerKeyPerLease 1a2a0c14bedeb756928ff17161986064cc7b99d4f65bb108bb6f81d47d7921fe
mutant qm05-lease-holder-told-no-pocket pachinko_walk 4 LeaseHolderPullsWithinLease 715e39f643ee6208249c3f60b5a18e83850a3c4602709e509d1d9fb3fec1714f
mutant qm05-release-leaves-record-held pachinko_walk 4 OutstandingOnlyWhileLeased 4ba0753dbe17d036eb079ab298645edd5b3b0304781491d3fbe0c7201a9fe5b1
mutant qm05-second-consumer-handed-leased-pocket pachinko_walk 4 ExclusivePocket a05c0dd075ba61ac63555c86d2526491861ebf5f3e5ec6ec2b29270feec3c121
mutant qm05-stale-publish-requeues-held-record pachinko_walk 4 HeldSetStableUntilLeaseEnds b3019c1ca645156c0b8de47d149a0d0ab22cbce137057f7893cf1f34e2eea61a
mutant qm05-zero-pull-batch pachinko_walk 4 PullBatchPositive 0cc87c3a34a132021078ba4aef9cd7c6183db625340857872c95c008e1e0ab79
seconds 1004

--- join.log (exit 0) ---
verify-quint: ai_tmp/qm16/verify/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: pachinko_walk: max-steps 4; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree PullBatchPositive OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer OutstandingOnlyWhileLeased UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullWithinLease effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release LeaseHolderPullsWithinLease PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued ConsumerIdAcceptedOnFirstUse ExclusivePocket OldestFirst OneVisitPerKeyPerLease HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: pass 1 of 4: properties: LeasedHasOneActiveLease PullBatchPositive OneActiveLeasePerConsumer PocketPositionsBelowNext effect_Supersede effect_HoldRecord FiredMatchesGuards PublishAnsweredByOneRule ExclusivePocket
verify-quint: pachinko_walk: pass 2 of 4: properties: UnleasedHasNoActiveLease OnePocketPerKey OutstandingOnlyWhileLeased RecordPositionsBelowNext effect_DropStalePublish effect_PullFindsNoPocket UnansweredStepChangesNothing QueuedRecordKeepsPosition OldestFirst
verify-quint: pachinko_walk: pass 3 of 4: properties: HeldVersionNotNewer OneRecordPerKeyPerPocket UniquePocketPosition effect_PublishIntoNewPocket effect_PullWithinLease effect_ReleaseRequeuesPocket ActionsNameTheirLease_release ShedVersionIsQueued OneVisitPerKeyPerLease
verify-quint: pachinko_walk: pass 4 of 4: properties: HeldCopiesAgree OneActiveLeasePerPocket UniqueRecordPosition effect_PublishNewKey effect_PullClaimsFrontPocket effect_RequeueUnsettledRecord LeaseHolderPullsWithinLease ConsumerIdAcceptedOnFirstUse HeldSetStableUntilLeaseEnds
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease HeldVersionNotNewer HeldCopiesAgree OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_HoldRecord effect_PullFindsNoPocket effect_ReleaseRequeuesPocket effect_RequeueUnsettledRecord FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule ConsumerIdAcceptedOnFirstUse
verify-quint: ai_tmp/qm16/verify/low: verified in 2730 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 36 runs, 6 receipts
```

#### Step 6 additional control (`split-property` witnesses part) and Step 7 offline and cleanliness proof at `7aee96bb3d1f6e39f0a0020e78fc953a128271ee` (exit 0)

```text
7aee96bb3d1f6e39f0a0020e78fc953a128271ee
=== STEP 6 EXTRA: split-property witnesses part ===
split-witnesses: exit 0
verify-quint: ai_tmp/qm16/verify/controls/split-property: part pachinko_walk.witnesses done in 420 s: 10 runs; a receipt, not a verdict
=== STEP 7 POSITIVE CONTROL: -cnewer vs -newer ===
cnewer positive control output:
./.quint/.qm16-cnewer-ctrl
newer control output (must be empty):
=== STEP 7 POSITIVE CONTROL: /bin/ls -A and git status ===
root-ctrl diff during: exit 1
status-ctrl diff during: exit 1
root-ctrl diff after: exit 0
status-ctrl diff after: exit 0
=== STEP 7 REAL OFFLINE & CLEAN PROBE (unshare -rn with lo up) ===
loopback control: exit 0
curl: (6) Could not resolve host: static.rust-lang.org
curl static.rust-lang.org: exit 6
curl: (7) Failed to connect to 1.1.1.1 port 443 after 0 ms: Couldn't connect to server
curl 1.1.1.1: exit 7
offline whole (tiny): exit 0
verify-quint: ai_tmp/qm16/verify/tiny: verified in 799 s: 1 instance, 36 properties, 10 witnesses, 1 mutants, 16 runs, 1 receipt
offline part (tiny mutants-1of1 -> /tmp/qm16-part-receipts.b206nb): exit 0
verify-quint: ai_tmp/qm16/verify/tiny: part pachinko_walk.mutants-1of1 done in 51 s: 1 runs; a receipt, not a verdict
offline join (low receipts in /tmp/qm16-join-receipts.fBKaIb): exit 0
verify-quint: ai_tmp/qm16/verify/low: verified in 2730 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 36 runs, 6 receipts
=== STEP 7 POST-RUN CLEANLINESS AUDIT ===
cnewer post-run output (must be empty):
cnewer check: exit 0 (0 paths)
root listing diff: exit 0
git status diff: exit 0
```

### Review fixes (PR #83, Sol review at `c0cb833`)

Addressed as new commits on `ticket/qm16-parts-receipts-join` (no force-push):

1. **M1 (stopped part leaves its receipt):** `scripts/verify-quint.sh` now traps `HUP`, `INT`, `TERM` and `PIPE` from just before `helper write-receipt` until exit (`publish_sig=yes`), records `published_receipt=$receipt_out` only after `helper write-receipt` returns 0 (so `already holds` leaves any pre-existing receipt untouched), and rolls back `$published_receipt` inside `on_exit` on any non-zero exit or caught signal without `|| true`, checking both `rm -f`'s exit status and post-removal existence and reporting if removal fails. `scripts/verify-quint-model.py` (`cmd_write_receipt`) defers `SIGHUP`, `SIGINT` and `SIGTERM` across staging, `os.link` and staging-file removal, keeps those handlers installed once published so interpreter teardown cannot exit non-zero after linking, and unlinks `dest` only when `linked` is `True` (reporting if rollback removal fails). Added Step 6 row and `Verification` control `post-publish` (closing stdout right after `caught by` on `tiny`'s `pachinko_walk.mutants-1of1`, failing the closing `say` after `write-receipt` publishes, verifying exit 1 and an empty receipts directory); listed the remaining fault-injection rollback branches in Step 6 as read and verified them under `dash`, `bash` and Python in `ai_tmp/qm16/test_review_fixes.py`.
2. **Staging-file cleanup (`cmd_write_receipt`):** removed `except OSError: pass` around `os.unlink(tmp_path)` in `scripts/verify-quint-model.py`; a staging-file unlink failure now raises `Refused("cannot remove staging file ...")`, triggering the `linked` rollback to remove `dest` (and reporting if removing `dest` also fails) so the part fails instead of leaving a stray `.verify-quint-receipt.*` entry behind. Listed in Step 6 as read and tested via monkeypatch in `ai_tmp/qm16/test_review_fixes.py`.
3. **M3 (canary placement in Check 7):** `check_join_part_ownership` in `scripts/verify-quint-model.py` now records each receipt's first pass part per instance and refuses with `belongs to another part` any `canary` line that is not under that first pass part, appears after that part's `pass` line, or is absent from that first pass part. Updated `scripts/verify-quint.sh` header and `docs/decisions/0022-quint-model-of-the-queue.md`. Added Step 6 row and `Verification` control `canary-after-pass` (a pass receipt with its `canary` and `pass` lines exchanged), plus multi-part receipt tests in `ai_tmp/qm16/test_review_fixes.py`.
4. **Conformance L3 (`mutant` slug in Check 1):** `check_join_digests_and_bounds` in `scripts/verify-quint-model.py` now labels `mutant` lines as `mutant <slug>` in both its unknown-instance and wrong-bound messages alongside `was made on another`. Tested in `ai_tmp/qm16/test_review_fixes.py` and through live `just verify-quint-join` (`mutant qm05-zero-pull-batch names pachinko_other, which was made on another model`).
5. **Unrow'd join controls and branches read:** added Step 6 rows and `Verification` controls for `receipt-version` (first line `verify-quint-receipt 2` -> `is not 'verify-quint-receipt 1'`), `canary-twice` (duplicate `canary` line -> `holds 2 canaries`) and `canary-count` (`canary` count `36` instead of `37` -> `checked 36 state invariants, not 37`). Added both Check 6's run count and a part's own run-count refusal (plus M1/staging-cleanup/M3 multi-part branches) to Step 6's list of branches read.
6. **`split-property` witnesses part in `Verification`:** added the `just verify-quint-part pachinko_walk.witnesses` run on `$controls/split-property` (`split-witnesses`, asserting exit 0, non-empty receipt and `10 runs; a receipt, not a verdict`) to `## Verification`.
7. **Checked `/bin/ls` in `Verification` (line 1245):** replaced `test "$(/bin/ls "$controls/late-others" | wc -l)" -eq 5` with saving `/bin/ls "$controls/late-others" >| "$controls/late-others.ls"` first and checking `test "$(wc -l < "$controls/late-others.ls")" -eq 5`.
8. **`docs/reference/commands.md` (`verify-quint-join` row):** reworded to agree with decision 0022 (every property, witness and mutant ran once and each pass receipt ran its instance's whole canary first), and aligned the `Justfile` comment on `verify-quint-join`.
9. **`docs/how-to/work-with-the-specs.md` (5-step green line):** updated the quoted `just verify-quint` line to the committed model's counts and T45's recorded five-step run (`verify-quint: quint: verified in 2668 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 30 runs, 1 receipt`).
10. **Merge `origin/quint-spec` (`cccf280`, PR #80, documents only):** merged cleanly into `ticket/qm16-parts-receipts-join` with merge commit `710cbca` (`Merge origin/quint-spec (cccf280) into ticket/qm16-parts-receipts-join`).

Pre-push targeted verification (commit `71712fa64b2f3d28d4f0a64f3753130d39e1a4d6`):

- `ai_tmp/qm16/test_review_fixes.py` (Python `cmd_write_receipt` staging-unlink/double-fail/race/signal tests; `dash` and `bash` `on_exit` rollback/chmod-555-error/SIGTERM/`already holds` harness; M3 single-part and whole-receipt canary placement; L3 mutant unknown-instance and wrong-bound slug checks; Item 5 version/duplicate-canary/wrong-canary-count): exit 0 (`ALL REVIEW FIX UNIT TESTS PASSED!`).
- Live `just verify-quint-join` controls against current scripts (`canary-after-pass`, `receipt-version`, `canary-twice`, `canary-count`, `mutant-unknown-inst`): all exited 1 with their expected `FAILED:` lines; green join exited 0 (`36 runs, 6 receipts`).
- Live `just verify-quint-part pachinko_walk.mutants-1of1` on `tiny`: green run exited 0 (`1 runs; a receipt, not a verdict`), repeat exited 1 (`already holds`, pre-existing receipt unchanged by `cmp`), and broken-pipe-after-`caught by` (`post-publish`) exited 1 and left an empty receipts directory.

#### Verbatim `Verification` script at `71712fa64b2f3d28d4f0a64f3753130d39e1a4d6` (exit 0)

Ran under `dash` (`/bin/sh -> dash`) with zero edits to the updated `## Verification` block (`just check` middle output elided to its validation and closing lines):

```text
71712fa64b2f3d28d4f0a64f3753130d39e1a4d6
pachinko_walk max-steps=5
pachinko_walk pass-shards=1
pachinko_walk max-steps=4
pachinko_walk pass-shards=4
pachinko_walk max-steps=3
pachinko_walk pass-shards=4
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
whole: exit 0
verify-quint: ai_tmp/qm16/verify/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: pachinko_walk: pass 1 of 4: 9 properties hold for 4 steps (208 s, port 54235)
verify-quint: pachinko_walk: pass 2 of 4: 9 properties hold for 4 steps (154 s, port 56663)
verify-quint: pachinko_walk: pass 3 of 4: 9 properties hold for 4 steps (216 s, port 42409)
verify-quint: pachinko_walk: pass 4 of 4: 9 properties hold for 4 steps (307 s, port 56715)
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
verify-quint: ai_tmp/qm16/verify/low: verified in 2373 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 33 runs, 1 receipt
pachinko_walk.pass-1of4: exit 0
part pachinko_walk.pass-1of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-1of4 done in 239 s: 2 runs; a receipt, not a verdict
pachinko_walk.pass-2of4: exit 0
part pachinko_walk.pass-2of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-2of4 done in 233 s: 2 runs; a receipt, not a verdict
pachinko_walk.pass-3of4: exit 0
part pachinko_walk.pass-3of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-3of4 done in 274 s: 2 runs; a receipt, not a verdict
pachinko_walk.pass-4of4: exit 0
part pachinko_walk.pass-4of4
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.pass-4of4 done in 359 s: 2 runs; a receipt, not a verdict
pachinko_walk.witnesses: exit 0
part pachinko_walk.witnesses
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.witnesses done in 407 s: 10 runs; a receipt, not a verdict
pachinko_walk.mutants-1of1: exit 0
part pachinko_walk.mutants-1of1
verify-quint: ai_tmp/qm16/verify/low: part pachinko_walk.mutants-1of1 done in 994 s: 18 runs; a receipt, not a verdict
canary pachinko_walk 4 37
canary pachinko_walk 4 37
canary pachinko_walk 4 37
canary pachinko_walk 4 37
join: exit 0
verify-quint: ai_tmp/qm16/verify/low: 1 instance, 36 properties, 10 witnesses, 18 mutants
verify-quint: ai_tmp/qm16/verify/low: verified in 2506 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 36 runs, 6 receipts
verify-quint: pachinko_walk: 36 properties hold for 4 steps, in 4 pass runs
missing-part: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-4of4
dropped: exit 1
verify-quint: FAILED: OldestFirst for pachinko_walk is in no pass receipt
twice: exit 1
verify-quint: FAILED: OldestFirst for pachinko_walk is in two pass receipts: ai_tmp/qm16/verify/controls/twice/pachinko_walk.pass-2of4.receipt and ai_tmp/qm16/verify/controls/twice/pachinko_walk.pass-3of4.receipt
other-model: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-model/pachinko_walk.mutants-1of1.receipt: model digest 0000000000000000000000000000000000000000000000000000000000000000 was made on another model
other-runner: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-runner/pachinko_walk.mutants-1of1.receipt: runner digest 0000000000000000000000000000000000000000000000000000000000000000 was made on another runner
other-helper: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-helper/pachinko_walk.mutants-1of1.receipt: helper digest 0000000000000000000000000000000000000000000000000000000000000000 was made on another helper
foreign-part: exit 1
verify-quint: FAILED: pachinko_walk.pass-5of4 (in ai_tmp/qm16/verify/controls/foreign-part/pachinko_walk.pass-4of4.receipt) is not a part of ai_tmp/qm16/verify/low
part-twice: exit 1
verify-quint: FAILED: two receipts for pachinko_walk.witnesses: ai_tmp/qm16/verify/controls/part-twice/again.receipt, ai_tmp/qm16/verify/controls/part-twice/pachinko_walk.witnesses.receipt
swapped: exit 1
verify-quint: FAILED: under pachinko_walk.pass-2of4 (in ai_tmp/qm16/verify/controls/swapped/pachinko_walk.pass-1of4.receipt), LeasedHasOneActiveLease belongs to another part
pachinko_walk max-steps=5
other-bound: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/other-bound/pachinko_walk.mutants-1of1.receipt: bounds digest b2f30ab2b0b302ff8e35fab29a88f746a7dba704b9b5b19b5443eb6b45d39590 was made on another bounds
receipt-version: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/receipt-version/pachinko_walk.witnesses.receipt line 1 is not 'verify-quint-receipt 1': 'verify-quint-receipt 2'
canary pachinko_walk 4 37
no-canary: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/no-canary/pachinko_walk.pass-1of4.receipt holds a pass and no canary for pachinko_walk
canary-twice: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/canary-twice/pachinko_walk.pass-1of4.receipt holds 2 canaries for pachinko_walk, not 1
canary-count: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/canary-count/pachinko_walk.pass-1of4.receipt: canary for pachinko_walk checked 36 state invariants, not 37
canary-after-pass: exit 1
verify-quint: FAILED: under pachinko_walk.pass-1of4 (in ai_tmp/qm16/verify/controls/canary-after-pass/pachinko_walk.pass-1of4.receipt), canary pachinko_walk follows pass (belongs to another part)
witness pachinko_walk 4 witness_RequeueUnsettledRecord
witness-missing: exit 1
verify-quint: FAILED: no receipt for witness witness_RequeueUnsettledRecord on pachinko_walk
witness-twice: exit 1
verify-quint: FAILED: two receipts for witness witness_RequeueUnsettledRecord on pachinko_walk: ai_tmp/qm16/verify/controls/witness-twice/pachinko_walk.pass-1of4.receipt and ai_tmp/qm16/verify/controls/witness-twice/pachinko_walk.witnesses.receipt
mutant qm05-zero-pull-batch pachinko_walk 4 PullBatchPositive 0cc87c3a34a132021078ba4aef9cd7c6183db625340857872c95c008e1e0ab79
mutant-missing: exit 1
verify-quint: FAILED: no receipt for mutant qm05-zero-pull-batch
mutant-twice: exit 1
verify-quint: FAILED: two receipts for mutant qm05-zero-pull-batch: ai_tmp/qm16/verify/controls/mutant-twice/pachinko_walk.mutants-1of1.receipt and ai_tmp/qm16/verify/controls/mutant-twice/pachinko_walk.witnesses.receipt
other-patch: exit 1
verify-quint: FAILED: qm05-zero-pull-batch (in ai_tmp/qm16/verify/controls/other-patch/pachinko_walk.mutants-1of1.receipt) was made on another patch (got pachinko_walk PullBatchPositive 0000000000000000000000000000000000000000000000000000000000000000, expected pachinko_walk PullBatchPositive 0cc87c3a34a132021078ba4aef9cd7c6183db625340857872c95c008e1e0ab79)
patch-dropped: exit 1
verify-quint: FAILED: qm05-zero-pull-batch (in ai_tmp/qm16/verify/controls/patch-dropped/pachinko_walk.mutants-1of1.receipt) is not a patch of ai_tmp/qm16/verify/controls/low-dropped
unknown-kind: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/controls/unknown-kind/pachinko_walk.witnesses.receipt line 17 is of a kind this recipe does not know, 'extra': 'extra 1'
part-5of4: exit 1
verify-quint: FAILED: pachinko_walk.pass-5of4 is not a part of ai_tmp/qm16/verify/low
part-1of5: exit 1
verify-quint: FAILED: pachinko_walk.pass-1of5 is not a part of ai_tmp/qm16/verify/low
part-mutants: exit 1
verify-quint: FAILED: pachinko_walk.mutants-1of2 is not a part of ai_tmp/qm16/verify/low
already-there: exit 1
verify-quint: FAILED: ai_tmp/qm16/verify/receipts already holds pachinko_walk.witnesses.receipt
module pachinko_scratch {
no-patch: exit 1
verify-quint: FAILED: pachinko_scratch.mutants-1of1 is not a part of ai_tmp/qm16/verify/controls/two-instances
two-instances: exit 0
verify-quint: ai_tmp/qm16/verify/controls/two-instances: verified in 1410 s: 2 instances, 36 properties, 10 witnesses, 1 mutants, 28 runs, 1 receipt
  val ScratchSplit = and { state.leases.length() >= 0, state.pockets.keys().size() >= 0 }
  val ScratchLate = state.leases.length() < 1
split-whole: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-1: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-2: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-3: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-4: exit 1
verify-quint: FAILED: pachinko_walk: Apalache checked 39 state invariants, not 38
split-witnesses: exit 0
verify-quint: ai_tmp/qm16/verify/controls/split-property: part pachinko_walk.witnesses done in 404 s: 10 runs; a receipt, not a verdict
late-whole: exit 1
verify-quint: FAILED: pachinko_walk: pass 1 of 4: violated on the unchanged model: ScratchLate
ScratchLate is in pachinko_walk.pass-1of4
late-owner: exit 1
verify-quint: FAILED: pachinko_walk: pass 1 of 4: violated on the unchanged model: ScratchLate
late, pachinko_walk.pass-2of4: exit 0
late, pachinko_walk.pass-3of4: exit 0
late, pachinko_walk.pass-4of4: exit 0
late, pachinko_walk.witnesses: exit 0
late, pachinko_walk.mutants-1of1: exit 0
late-others: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-1of4
survivor: exit 1
verify-quint: FAILED: qm05-control: survives: OneActiveLeasePerPocket held for 3 steps
post-publish: exit 1
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (36 s, port 42585)
Validated 57 pages and 58 canonical topics.
Validated AGENTS.md, 2 adapters, and 14 skills.
All checks passed and the worktree is unchanged.
```

In `post-publish`, `ai_tmp/qm16/verify/controls/post-publish.err` recorded `scripts/verify-quint.sh: 142: printf: printf: I/O error` on the closing `say` after `helper write-receipt` published, and `ai_tmp/qm16/verify/controls/post-publish.ls` was empty (0 bytes), confirming `on_exit` removed the published receipt.

## Open points

- **Shared rule 10 and the new recipes.** The rule allows no `--server-endpoint` other
  than "`verify-quint`'s own", and `AGENTS.md` says `just verify-quint` picks a port
  of its own. `verify-quint-part` runs the same script, which picks and probes the
  port the same way. Recommended reading: the endpoint is the script's, whichever
  recipe starts it, and the rule's words stand; `AGENTS.md`'s sentence gains the
  part recipe's name, since an agent reads that page and not the script. If the
  maintainer reads the rule by the recipe's name, either point 6's alternative is
  taken or the rule is amended in the README and in every ticket that carries it,
  as QM03's ruling 6 was.
- **Shared rule 6.** It says `just verify-quint` shows all of it, which stays true of
  the local command and of the join's last line. Recommended: no amendment to the
  rule's words, which every ticket carries. The maintainer confirms.
- **The series base.** The maintainer names it at step 1. It must hold QM15, and so
  QM14 and QM04.
- **What QM15 landed.** This ticket was written beside QM15's, before either was
  built, against what QM15's ticket proposes: the subcommands `cut` and `partition`,
  the roster's line for each shard, the pass run's line, the closing lines, a last
  line with 24 runs, and a `mutant-shards` line refused as a kind it does not know.
  Step 2 reads QM15's hand-back, and the plan lists each line that differs with its
  replacement here.
- **Where the receipts go.** The recipe takes the directory the caller names and
  does not ask where it is. One under an ignored path such as `ai_tmp/` leaves
  `git status` empty; one under a tracked path fails `just check-clean`. Whether the
  recipe should refuse a directory inside the worktree is not proposed. Nobody is
  assigned.
- **Sentences in later tickets.** A ticket already `done` keeps its text: its
  Verification is a record of the recipe as it was. Step 2 lists what a `todo`
  ticket says of the last line, and this ticket edits none of them. Which ticket of
  QM15 to QM19 edits them once is the maintainer's to say (QM15's Open points).
