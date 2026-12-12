---
id: QM18
title: "CI: one job per part, and `quint` is the join"
status: done
depends_on: [QM16]
parallel_with: []
branch: ticket/qm18-ci-one-job-per-part
estimated_size: M
---

# QM18: CI: one job per part, and `quint` is the join

## Revised on 2026-12-08

This section wins over anything below that disagrees with it. The Context, the table of
point 6, the shared rules and the review text keep their history. QM05 and T45 have
merged, QM17 is deferred and QM19 is closed.

**What the base holds.** QM16's branch, which holds QM15 and T45: 36 properties, 10
witnesses and 18 mutants, with `pachinko_walk max-steps=5` and
`pachinko_walk pass-shards=1`. There is no `mutant-shards` line, and the mutants are one
part, `pachinko_walk.mutants-1of1`.

**Rulings, the maintainer's, of 2026-12-08:**

1. The recommended answer stands on each design point but 6, and on each Open point that
   recommends one. So step 4 is not a Stop. Stop only if a claim comes out differently, or
   a point cannot be built as written.
2. Point 6 becomes: `timeout-minutes: 30` on every leg and on the join, and every one of
   them finishes in under 20 minutes. If one does not, stop and report each job's time;
   never lower a bound, drop a run or raise the limit.
3. This ticket sets the count: `pachinko_walk pass-shards=10`, from the times below. It is
   the one value it changes under `quint/`, with the comment above it, which says the
   count stays 1 until this ticket. So the matrix has 12 entries: 10 pass shards, the
   witnesses and the mutants.
4. Both checkpoints are replaced by one review by Codex Sol of the finished pull request.
   The lead runs it, on the maintainer's Mac. The builder runs no Codex, and answers the
   questions of steps 3 and 7 for itself before it pushes.
5. The builder pushes `ticket/qm18-ci-one-job-per-part`, the two throwaway commits of
   point 7 and the one that restores the file included, and opens one pull request into
   `quint-spec`. It need not ask before each of those pushes. The maintainer merges it.
   The builder does not merge, force-push, change a setting or touch another branch or
   repository. If GitHub refuses the push because it changes a workflow file, stop and
   say so; do not look for another way in.

**Where the bound runs.** CI runs the parts at 5 steps, on the committed `quint/`: that
run is the evidence. Verification rehearses the same matrix on a scratch copy at 4 steps,
which every witness and mutant fits.

**The shard count.** Measured on 2026-12-08 on the Mac, on T45's model at 5 steps. Each
property alone, four at once, took from 61 s to 350 s (`PublishAnsweredByOneRule`), so no property
is too dear for a job of its own. QM15's cut is by position, so more shards do not always
make the heaviest lighter. From those times, ten is the best count up to 13. All ten
shards held. Run alone, the heaviest took 344 s (shard 10), then 318 s (4), 277 s (9),
267 s (1) and 222 s (2). The other five, two at a time, took from 76 s to 306 s.

The whole pass took 2294 s on the Mac in T45's run. In CI it took 3732 s in run
48195270491, 1.6 times as long, whose `quint` job was green in 71 minutes. In run
48188902473 it was still running after 5238 s, more than 2.28 times, when the job was
cancelled at 90 minutes. At 1.6 to 2.3 times, with two to four minutes of setup, installs
and canary, the heaviest shard's job takes 12 to 17 minutes (estimate). The 18 mutants
took 285 s in the green run and the ten witnesses 151 s. A runner slower than any
measured on this model could still miss the 20-minute line. If one does, stop and report;
the next count worth trying is 18, whose heaviest shard is estimated at about 70% of
ten's.

**Also stale once this lands**, beside the pages in Files touched: the note on the bound in
decision 0022 ("until the recipe is split across CI jobs"), which gains a dated sentence;
the comment of the `quint` job on its 90 minutes; and the `quint/verify.txt` row of
`docs/reference/configuration.md`, which quotes the count.

**In a Linux sandbox**, where the builder works: run anything longer than a few minutes in
the background, its output and its exit status to files. A run that ends in
`did not start: ... could not bind` lost a port race; run it again, and record it. In CI
that fails a leg: use "Re-run failed jobs" once, which also settles claim E, and record
it.

## Context

`just verify-quint` verifies `quint/pachinko.qnt`, and since QM03 CI's `quint` job runs
it once, in one job with `timeout-minutes: 20` (`.github/workflows/ci.yml` lines 183 to
205). The one required check, `check`, needs that job (lines 223 to 238). QM03's point 8
set the rule on time: a ticket whose additions bring the whole job over 15 of its 20
minutes stops and asks, and it does not shrink a domain, lower a bound, drop a run or
raise the timeout on its own (`.scratch/quint-model/QM03-verify-recipe-and-ci.md`,
"Design proposed in this ticket", point 8; shared rule 5). The same point names the
levers as the maintainer's, a matrix among them.

QM05 widened the model's step and reached that line. Every figure below is of one arm64
Mac unless it says CI.

| What | Figure | Kind, and where it is recorded |
| --- | --- | --- |
| The base's model (QM04's tip, `0774928`): the whole recipe | 280 s: 28 properties, 9 witnesses, 10 mutants, 21 runs; the pass 78 s | measured; QM05's hand-back, "Baseline" |
| The base's model in CI, two runs of one tree | the recipe 342 s and 600 s; the pass 100 s and 194 s; the canary 14 s and 23 s; checkout and setup 24 s and 96 s; the three installs 5 s and 6 s; the job 6 min 15 s and 11 min 50 s | measured; QM04's hand-back, "In CI" |
| CI against that machine, for the recipe | 1.2 and 2.1 times, against a local run of 286 s | measured as those two runs, on 2026-12-02 or 2026-12-03 by QM05's builder; QM04's hand-back, "In CI", has 1.14 and 2.0 against another local run, of 299 s |
| CI against that machine, for the pass alone | 1.3 and 2.5 times (100 s and 194 s against 79 s) | measured as the same two runs; QM04's hand-back, "In CI" |
| QM05's model (`5aba6f6`): the whole recipe | 1172 s: 40 properties, 12 witnesses, 19 mutants, 33 runs; the pass 696 s; the canary 16 s | measured; QM05's hand-back, "Verification" |
| A draft of QM05's model: the pass at 6 steps cut four ways, every fourth property of the roster, each shard alone on port 8822 | 136 s, 156 s, 156 s and 355 s | measured on 2026-12-03 by QM05's builder; QM05's hand-back, "Design rulings" |
| QM05's recipe in CI, as the one job it is today | about 23 min 35 s to about 40 min 30 s | estimate; QM05's hand-back, "Claims", 12. No CI run of it is on record there |

QM05's hand-back is in `.scratch/quint-model/QM05-pull-and-held-set.md` on QM05's
branch, pull request 65, which the base does not hold; its figures are restated here
so that this ticket stands without it.

On 2026-12-03 the maintainer ruled the lever: "Shard across CI jobs". The recipe is
split across CI jobs, the pass by property with nothing left out, with the witnesses and
the mutants in jobs of their own, and QM05 does not merge before it (QM05's hand-back,
"Claims", 12, and "Design rulings", answer 1). The maintainer's note of the same day
applies to this ticket: "make sure, that we are not losing fidelity or safety" and
"where we are not violating our intent, missing our goals, faster is generally better"
(the same section, answer 2).

Four tickets built the split locally, and this one carries it into CI.

- **QM14** made the recipe report a server that could not bind as `did not start`.
- **QM15** made the pass run as shards. The helper cuts them by position from the list
  it writes, `quint/verify.txt` holds `<module> pass-shards=<n>`, and a partition guard
  refuses a shard file with a dropped, a repeated or a foreign name.
- **QM16** gave the recipe parts, receipts and a join. A part is
  `<instance>.pass-<k>of<N>`, which runs the whole canary and then the pass over shard
  `k`, or `<instance>.witnesses`, or `<instance>.mutants-1of1`, the mutants of an
  instance as one part. `just verify-quint-part <part> <receipts> [dir]` runs
  one part in a process of its own and writes `<receipts>/<part>.receipt` when, and
  only when, every run it was asked for passed. The join,
  `just verify-quint-join <receipts> [dir]`, runs no `verify`: it reads the model
  again, derives every run the model needs, and prints the recipe's green line only if
  the receipts hold every one of them exactly once, made on this model at its bounds.
- **QM17** cut the mutants' one part into shards, `<instance>.mutants-<k>of<M>`, by
  `<module> mutant-shards=<n>` in `quint/verify.txt`.

After QM17 all of that runs on a developer's machine, and CI still runs
`just verify-quint` whole in the one `quint` job. Those names are the recommended
answers of QM15 to QM17. Where the maintainer ruled otherwise at one of their Stops,
that ticket's hand-back says so under "Design rulings", and this ticket reads the name
there (step 1).

What comes after this ticket, and is not built here: QM19 sizes the shards of QM05's
model from measured times and brings QM05's branch onto the sharded recipe; QM20 to QM22
are the seeded start, and QM21 adds the parts of a second instance to the matrix this
ticket writes.

One fact shapes the CI half. `check` fails when a job it needs failed, was cancelled or
was skipped (`.github/workflows/ci.yml` line 237). A leg that the matrix does not list
is none of those: it is absent, and nothing in `needs` shows it (claim B). So what shows
that every part ran is not the matrix. It is the join, which fails for a part with no
receipt, and which this ticket makes the `quint` job.

Read these:

- `.scratch/quint-model/README.md`: rulings 2 and 4; "Names every ticket uses", the row
  "The verify CI job"; "Claims the tickets check", row 12; shared rules 5, 6, 10, 12
  and 13.
- `.scratch/quint-model/QM03-verify-recipe-and-ci.md`: points 8 and 13; steps 9, 12 and
  13; the hand-back's "Design rulings", ruling 17, and "Time budget"; the Open point
  "What the required check proves at merge".
- `.scratch/quint-model/QM04-publish.md`: the hand-back's "In CI".
- `.scratch/quint-model/QM14-bind-failure-report.md`, `QM15-pass-shards.md`,
  `QM16-parts-receipts-join.md` and `QM17-mutant-shards.md`: each one's "Design proposed
  in this ticket" and, in its hand-back, "Design rulings", "Departures" and
  "Verification".
- `.github/workflows/ci.yml`, whole, and `.github/actions/setup/action.yml`;
  `.github/workflows/fuzz.yml` for the one matrix the repository has.
- `scripts/verify-quint.sh`, its header, and `quint/verify.txt`.
- `Justfile`: `verify-quint`, `verify-quint-part`, `verify-quint-join`, `quint` and
  `check-clean`.
- `docs/decisions/0022-quint-model-of-the-queue.md`, "The recipe";
  `docs/reference/quality-gates.md`, "In continuous integration" and "On `main`".
- `tickets/CONVENTIONS.md` §10, §11 and §14.

## Goal

In CI a matrix job, `quint-part`, runs one part of the recipe per runner: each pass
shard with the whole canary before it, the witnesses, and each shard of the mutants.
Each leg uploads the receipt its part wrote. The job named `quint` downloads the
receipts and runs the join, so it is green only when every run the model needs is in
exactly one receipt made on this tree. `check` still needs `quint`, and now needs
`quint-part` as well. A failed, cancelled, missing or foreign leg leaves `check` red.

Every guarantee of the recipe holds across the jobs as it holds in one process: every
property named, counted and passed; `Canary` violated through the instance, on the same
runner, before a pass is trusted; every witness reached; every mutant caught by the
property it names, which the unchanged model's pass shows to hold at the same bound.

`just verify-quint` is unchanged and still verifies everything in one process. The
change is built and verified on the base's model: 36 properties, 10 witnesses and 18
mutants, in 10 pass shards, one witnesses part and one mutants part.

What a reader can run at the end to see it: locally, Verification below, which reads the
matrix out of `ci.yml`, runs each entry as its leg does and then the join; and in CI,
the three runs the hand-back quotes with their URLs: one green, with every leg and the
join; one red because a leg was taken out of the matrix; and one red because a leg
failed.

### Owns

| Kind | Names |
| --- | --- |
| Rules | none |
| Invariants | none |
| Guarantees | none |
| Partial or extended, not counted | none. CI runs every property, witness and mutant the base has; the ticket adds no definition to the model |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** in step 4,
with checkpoint 1's findings in hand, and the hand-back records the ruling. After that
the builder does not reopen them. Each point gives the recommended answer, the
alternative, and what each gives up. QM03's rulings, and those of QM14 to QM17, stand
unless a point says it changes one.

1. **Where the split lives.** Recommended: a CI matrix, one part per job and so per
   runner. The local `just verify-quint` already runs every part in one process, in
   sequence, over the same partition (QM15, "Locally, in sequence"), and that does not
   change here.
   - *Alternative: parallel processes on one runner.* It keeps one job and one log. It
     gives up the time it was meant to save. On QM05's builder's machine the base's pass
     took 78 s alone and 111 s with three verifies at once, and the mutants 1.4 to 1.8
     times as long eight at once as alone (measured on 2026-12-02 or 2026-12-03 by
     QM05's builder; the machine's core count is not recorded). A hosted runner's core
     count was not read for this ticket (claim G). On QM05's model the 32 runs other
     than the pass take 476 s there, with the static checks (1172 s less 696 s; QM05's
     hand-back, "Verification"). That is 9.5 to 16.7 minutes in CI at the recipe's two
     ratios (estimate), which is over the line at the slower ratio before the pass is
     counted at all. A review by Neon on 2026-12-03 ranked the alternative the same
     way; its figures were not measured. Runs side by side on one machine also share
     one range of OS-assigned ports, which widens the race whose report QM14 fixed; a
     matrix leg is a machine of its own.
   - The matrix sets `fail-fast: false`, so every leg reports and one red leg can be
     run again alone (claim C). It gives up the minutes the other legs would have
     saved.
2. **The matrix list.** Recommended: written out in `ci.yml`, one entry per part, in the
   order the recipe runs them. A part the list lacks fails the join, which has no
   receipt for it; an entry the bounds do not give fails its own leg, since
   `just verify-quint-part` refuses it (QM16, "The recipes"). The shard counts live in
   `quint/verify.txt` (QM15, "The counts"; QM17, "The count"), so what CI runs is what
   a developer runs. It gives up one-file changes: a ticket that changes a count edits
   `quint/verify.txt` and the matrix together, and a mismatch is red until it does.
   Verification compares the two before any push. It reads the matrix axis itself,
   the entries under `part:` of the `quint-part` job, whole and in order, and not
   every word of the file that looks like a part. So the list is a block sequence
   under `part:`, one entry a line, with no comment on an entry's line: that is the
   form the check reads, and an entry commented out, mistyped or out of place fails
   the comparison.
   - *Alternative: a first job derives the matrix from the helper* and the legs read it
     with `fromJSON`. The count then lives in one file. It gives up a serial job before
     every leg, which is one more setup (24 s to 96 s measured in CI); the legs' names
     in the workflow's text; and, if taken without the join, the whole guard:
     completeness would rest on that job's output and on how GitHub reports a matrix
     (claims A and B). The join is recommended with either.
3. **The canary in CI.** Recommended: every job that runs a pass shard runs the whole
   canary first, so no pass is trusted on a runner whose install never reported a
   violation through that instance (README, claim 7). That is what a pass part already
   does in a process of its own (QM16, "Where the canary runs"), so the leg adds
   nothing: it runs the part, and the join holds each receipt with a pass line to its
   canary line. The canary stays whole: it names every property of the instance and
   `Canary` (QM15, "The canary stays whole"). It costs
   one short run per pass leg: 16 s on QM05's model on the builder's machine, and 14 s
   and 23 s in CI at the base (measured).
   - *Alternative: once in CI, in one job.* It saves those runs and gives up the canary
     on the pass's own runner; the pins on each install would be what ties the two. It
     would also need a part that runs a pass shard and no canary, which QM16 does not
     have, and this ticket cannot add one: it changes the two scripts and the
     `Justfile` in comments only (Non-goals). If the maintainer takes this alternative
     at the Stop, the ticket stops there for a rescope: that part is a change to the
     recipe, ruled and built in a ticket of its own before this one goes on.
4. **The job names, and `check`'s `needs`.** `main`'s protection names one check,
   `check`, by the pages (`tickets/CONVENTIONS.md` §10;
   `docs/reference/quality-gates.md`, "On `main`"); the live setting was not read for
   this ticket, and step 1 reads it. What must stay stable is that name. Recommended:
   - the job with id and name `quint` stays, and becomes the join. Every page and every
     later ticket that says "the `quint` job" stays true of the job whose success means
     the model is verified;
   - the matrix job has id `quint-part`, and each leg an explicit `name: quint-<part>`,
     since a matrix's default name carries a space and parentheses, which
     `.github/workflows/ci.yml` lines 30 to 31 forbid;
   - `check`'s `needs` gains `quint-part` beside `quint`, as §10 asks of a new gate
     job. `quint` needs `quint-part` and has no `if:`, so a failed or cancelled leg
     leaves it skipped, which `check` reads as a failure (claim A);
   - no leg has an `if:`, an `exclude` or `continue-on-error`;
   - `check`'s own two lines stay as they are: `if: always()`, and the one step whose
     `if:` names a failed, a cancelled and a skipped job and whose body is `exit 1`
     (lines 233 and 237 to 238). Everything above rests on that step, so Verification
     matches both lines whole and shows, on copies of the job, that the match fails
     when any of the three results or the body is gone.

   *Alternative: `check` needs only `quint`.* One line fewer; it gives up `check`'s own
   view of the legs. If protection anywhere names `quint`, that name still exists and
   still means the whole; if it names anything else of this job, stop.
5. **The receipts between jobs.** A leg and the join share no disk, so the receipt
   travels as an artefact. Recommended:
   - a leg writes its receipt into a directory under `$RUNNER_TEMP`, outside the tracked
     tree, and uploads that one file with `actions/upload-artifact` at the commit
     `.github/workflows/ci.yml` line 81 pins, under a name that holds the part, so no
     two legs share a name. The upload fails when the file is missing, as the `lcov`
     upload does (line 85), and it runs after `just check-clean`;
   - the join downloads every such artefact of its own run into one directory with the
     download action of the day, at a full SHA with its version in a comment (§10), and
     runs `just verify-quint-join` on that directory. A download that finds nothing
     fails or leaves the directory empty, and the join fails on either (claim D);
   - both work under the workflow's `permissions: contents: read` (lines 14 to 15). If
     either action needs more, that block is not this ticket's to widen: stop;
   - the artefacts are kept seven days, as `lcov` is. Nothing downstream reads them.

   It gives up: an upload and a download step, and a join job that pays a setup. A
   receipt is the recipe's own statement, as its green line is; the digests in it keep
   a receipt of another tree out, not a forger (QM16, "What shows every part ran:
   receipts and a join"). After "Re-run failed jobs" the
   join either sees the receipts of the legs that passed in the first attempt, or fails
   for a missing receipt, which is closed (claim E).
   - *Alternative: one job that runs every part and the join.* That is today's job, and
     the ruling of 2026-12-03 replaced it.
6. **Timeouts and head-room.** Replaced by ruling 2 above; the rest of this point is
   history. Recommended: every leg and the join keep
   `timeout-minutes: 20`, and QM03's rule is read per job: a ticket whose additions
   bring any one of these jobs over 15 of its 20 minutes stops and asks, and never
   shrinks a domain, lowers a bound, drops a run or raises a timeout on its own.
   QM03's five minutes for the recipe's step, a landing criterion QM04 ran over and
   left unruled, is retired, and the line per job is the one rule (Open points, "The
   five minutes"). *Alternative: a larger timeout on the legs.* It hides a slow runner
   and gives up the warning the line gives.

   At the base every job is far inside the line: the whole recipe, in one job, took
   342 s and 600 s in CI (measured). The table is an **estimate** for QM05's model, and
   it is here so that the maintainer rules on the timeouts knowing what QM19 will meet.
   Each row is a local figure times 1.2 and 2.1, the recipe's two CI ratios, and times
   2.5, the pass's own ratio in the slower run, plus 29 s and 102 s of checkout, setup
   and installs, the least and the most measured. The patch checks are not timed apart
   and are left out. The local figures are of two kinds. The pass shards and the
   canary's 19 s were measured on 2026-12-02 or 2026-12-03 by QM05's builder, each
   run alone, on drafts of QM05's model (QM05's hand-back, "Design rulings" and
   "Checkpoint 1: the plan"). The witnesses' and the mutants' figures are sums made
   for this ticket from the recipe's run at `5aba6f6`: its twelve `reached` lines and
   its nineteen `caught by` lines are each measured (QM05's hand-back,
   "Verification"), and the sums, and the cut of the nineteen into two shards by
   QM17's rule, are computed. No witnesses part and no mutants part was run on its
   own; QM19 runs each part through the recipe before it sets a count.

   | Job | Local | In CI, estimated: at 1.2, at 2.1, at 2.5 |
   | --- | --- | --- |
   | A pass shard, the heaviest of four by the rule, with the canary | 355 s + 19 s, measured | 8.0 min, 14.8 min, 17.3 min |
   | A pass shard, each of the other three, with the canary | 136 s to 156 s + 19 s, measured | 3.6 to 4.0 min, 7.1 to 7.8 min, 8.2 to 9.0 min |
   | The witnesses, twelve | 131 s, a sum of measured runs | 3.1 min, 6.3 min, 7.2 min |
   | The mutants, nineteen in one job | 263 s, a sum of measured runs | 5.7 min, 10.9 min, 12.7 min |
   | The mutants in two shards by the rule | 145 s and 118 s, computed | 3.4 min, 6.8 min, 7.7 min for the heavier |

   So four pass shards cut by count would not leave QM05's model the head-room: the
   heaviest is at the line at 2.1 and over it at 2.5. Which count does is QM19's to
   measure, on QM05's model. This ticket works on the base's model and sets no count.
7. **The red controls in CI.** A green run shows the jobs work. It does not show that
   `check` is red when a leg is missing or when a leg fails; a page read in step 2 says
   so (claims A, B and C), and one run of each shows it. Recommended: two throwaway
   commits on this ticket's branch, each touching `.github/workflows/ci.yml` alone, each
   pushed to the open draft pull request and then reverted by a commit, never by a
   forced push:
   - *a leg removed.* The matrix loses one entry, the last pass shard. Every other leg
     passes, `quint` runs and fails with `no receipt for` naming that part (QM16, "New
     failures"), and `check` fails;
   - *a leg that fails.* The matrix is whole again and gains one entry for a part the
     bounds do not give, a pass shard numbered one past the count. That leg fails in
     seconds with `is not a part of` (the same table) and uploads nothing, every other
     leg finishes and passes, `quint` is skipped, and `check` fails. Every real part
     has its receipt in that run, so the join is skipped for the failed leg and not
     for a missing receipt. `check` is red there by two paths at once, the leg's own
     `failure` in its `needs` and the skipped `quint`, and the run cannot tell them
     apart: that a skip alone turns `check` red rests on line 237's text;
   - then a commit that restores the file. `git diff` between the work's commit and the
     head prints nothing, and the green run the hand-back quotes for the head follows
     it.

   Neither commit edits `quint/`, so no pushed commit of this ticket changes the model.
   Nothing is merged: the pull request stays a draft until the maintainer says
   otherwise. `.github/workflows/ci.yml` lines 17 to 19 cancel a run in progress when a
   newer one starts on the same ref, so each run ends before the next push, and a
   cancelled run is evidence of nothing. Each push is separately authorised, and at
   each such Stop the commit's diff is shown beside the diff the plan gave for it
   (step 9). It gives up a clean history: three commits that net to nothing stay on
   the branch.
   - *Alternative: a scratch branch.* The same two commits go on a branch cut from the
     work's commit, each run is started by a dispatch of `ci.yml` on it, and the branch
     is deleted afterwards. The ticket's branch then holds no throwaway commit. It
     gives up runs made by the event that gates a merge, since a dispatch is not a pull
     request's run, and it needs three kinds of authorisation: the pushes, the
     dispatches and a deletion on the remote.
   - *Alternative: fail the leg with a real violation.* QM03's late property,
     `val ScratchLate`, added to `quint/pachinko.qnt` on the throwaway commit, fails the
     pass leg whose shard holds it. That shows a violated property all the way to a red
     `check`. It gives up minutes, and a pushed commit that edits the model. That a part
     exits 1 on a violated property is QM15's and QM16's control, run locally; what
     GitHub does with a step that exits 1 does not depend on why it did.
   - *Alternative: no red run.* Claims A, B and C then rest on GitHub's pages, and the
     hand-back says so.

## Claims this ticket checks

Row 12 is the README's. The lettered rows keep the letters of the draft the tickets
QM14 to QM19 were cut from, so the letters missing here are in those tickets. Each is
settled by a run or a read and quoted. An answer that differs from the one stated is a
design change: stop and bring it to the maintainer. None of them was read past the
lines cited or run when this ticket was written.

| # | Claim | Check |
| --- | --- | --- |
| 12 | Every job of the split finishes in under 20 minutes, at the bound of 5 | step 9, in CI, each job's duration with the run's URL |
| A | A job that needs a matrix job is skipped when any leg failed or was cancelled, and `needs.<id>.result` is then `failure` or `cancelled`; `check`'s test reads a skipped `quint` as red | step 2: GitHub's workflow syntax pages (network, authorised), quoted; step 9: the red run with a leg that fails, if authorised, which shows `quint` skipped. That run has the leg's failure in `check`'s `needs` as well, so the last clause stays read, in line 237 |
| B | A leg that the matrix does not list has no result anywhere, so nothing in `needs` shows it | step 2: the same pages; step 9: the red run with a leg removed, in which every listed leg is green and only the join is red |
| C | With `fail-fast: false` the other legs finish after one fails | step 2: the pages; step 9: the red run with a leg that fails |
| D | `actions/upload-artifact` at the commit `ci.yml` line 81 pins takes one artefact a leg under names that differ, and the download action of the day, at a full SHA, puts them in one directory; a download that finds none fails or leaves the directory empty, and the join fails on either. Both work under the workflow's `permissions: contents: read` | step 2: both actions' pages and the SHA (network, authorised); step 9: the green run |
| E | After "Re-run failed jobs" the join sees the receipts of the legs that passed in the first attempt; if it does not, it fails for a missing receipt, which is closed | step 2: the pages. Not run unless a leg fails by chance |
| G | A hosted runner's core count, which the rejected alternative of point 1 turns on | step 2: GitHub's page on hosted runners (network, authorised) |
| J | `just lint`'s `actionlint` accepts the matrix, the artefact steps and the join | step 5 |
| K | The join needs the Quint CLI alone: `just quint parse` passes both guards of the `quint` recipe with neither Apalache nor the evaluator installed (read in the `Justfile`'s comment above `quint`; not run) | step 9: the green run, whose join job installs only the CLI |

## Non-goals

- No change to what the recipe does. The report of a server that could not bind is
  QM14's. The cut, the partition guard and `pass-shards` are QM15's. The parts, the
  receipts, the join and the recipes `verify-quint-part` and `verify-quint-join` are
  QM16's. The mutant shards are QM17's. `scripts/verify-quint.sh` and
  `scripts/verify-quint-model.py` change here only in a comment that names the CI job.
  A fault in any of them that a CI run shows is handed back, not fixed here (shared
  rule 12).
- No other value under `quint/` changes than the count of ruling 3.
- No seeded start and no second instance: QM20 to QM22. QM21 adds its instance's parts
  to the matrix, and QM09 its own.
- No change to what the model says: `quint/pachinko.qnt` and every patch under
  `quint/mutants/` are not edited, in the work or in a throwaway commit.
- No domain is shrunk, no bound lowered, no instance, property, witness or mutant
  dropped, and no run is moved off the pull request (shared rule 5). The canary is
  not cut.
- No `--apalache-config`, `--backend` or `--random-transitions`.
- No `timeout-minutes` over 30, no path filter on the jobs, and no nightly job in place
  of the pull request's.
- No cache for the Quint installs, and no lighter setup for these jobs (Open points).
- No wider `permissions` in any workflow.
- No change to `just check`'s recipe list in `pyproject.toml`, and none to the `quint`
  recipe's guard or to an installer.
- No change to `main`'s protection or to any repository setting, and nothing is merged.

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

`<id>` is `QM18`. Checkpoints:

- 1, in step 3: the plan, `ai_tmp/qm18/plan.md`, before any tracked file changes. The
  **Stop** for the ruling on "Design proposed" follows it, in step 4.
- 2, in step 7: the diff, before the final commit and before any push.

## Files touched

Find each sentence with `rg` at the base. The line numbers of
`.github/workflows/ci.yml` in this ticket are of `8ce53e2`, where the file is as QM04
left it; QM14 to QM17 do not touch it. A line number given for any other file is of
the same commit and only says where to look.

| Path | Class | Content |
| --- | --- | --- |
| `.github/workflows/ci.yml` | shared, own lines | the `quint-part` matrix job; `quint` as the join; their comments, which name no part; `quint-part` in `check`'s `needs` |
| `Justfile` | shared, own lines | only the words on CI in the comments of `verify-quint` ("CI's `quint` job runs it", line 499), `verify-quint-part` and `verify-quint-join`. No recipe changes |
| `scripts/verify-quint.sh` | shared, own lines | only the header's sentence "CI's quint job runs it" (line 4). No code |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | the sentence that CI's `quint` job runs the recipe; in "The recipe", what a green `quint` job shows across jobs and what it does not; the five-minute sentence as ruled |
| `docs/decisions/0021-project-managed-quint-cli.md` | shared, own lines | the sentence "CI's `quint` job runs `verify` through `just verify-quint`", by a dated amendment as QM03 made its own: the legs of `quint-part` run `verify`, and `quint` runs none |
| `docs/reference/quality-gates.md` | shared, own lines | the two sentences that CI's `quint` job runs `just verify-quint` (lines 105 and 177); in "In continuous integration", the count of gate jobs (line 285), the table's `quint` row and a `quint-part` row, the paragraph that counts a seventh, an eighth and a ninth job, and the sentence "`quint` runs `verify-quint`" (line 313); in "On `main`", the jobs `check` needs (line 343) |
| `docs/reference/commands.md` | shared, own lines | the sentence on which CI job runs which recipe (line 34), and the words on CI in the rows of `verify-quint`, `verify-quint-part` and `verify-quint-join` |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | "Verify the Quint model": the sentence "CI's `quint` job runs it too, and `check` needs that job" |
| `docs/how-to/develop-locally.md` | shared, own lines | "Quint": the sentence "so CI's `quint` job runs it" |
| `docs/reference/testing.md` | shared, own lines | the sentence "which CI's `quint` job runs" |
| `docs/explanation/security-model.md` | shared, own lines | the sentence "by hand and in CI's `quint` job, which the required `check` job needs" |
| `docs/reference/configuration.md`, `docs/project/repository-map.md`, `docs/operations/troubleshooting.md` | shared, own lines | only a sentence that the change makes false; step 6 reads each and says so if none |
| `tickets/CONVENTIONS.md` | shared, own lines | §10, one sentence naming `quint-part` as a gate job that joined `needs`, only if the maintainer rules so at the Stop; QM03 added `quint` with no line there (Open points) |
| `.scratch/quint-model/QM18-ci-one-job-per-part.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a run shows is needed, and the lines step 4's ruling replaces, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | QM18's Status cell in the index; the row "The verify CI job" in "Names every ticket uses"; claim 12's row, as the ruling on point 6 reads it |

## Steps

1. **Worktree and baseline.** Start `ticket/qm18-ci-one-job-per-part` from the commit the
   brief names, QM16's reviewed head, and record its full id as `base`. `just --list` must
   name `verify-quint-part` and `verify-quint-join`, and `quint/verify.txt` must hold
   `pachinko_walk max-steps=5` and `pachinko_walk pass-shards=1`. Read QM16's hand-back,
   "Design rulings" and "Departures": where a part's name, a recipe's arguments, a
   receipt's file name or a message differs from this ticket, the hand-back's wins. Run
   `just initialize` (network, authorised), then `just check` on the untouched worktree,
   and quote its last line, headed by the commit. Protection: `quint-spec` has none, read
   on 2026-12-08. `main`'s is the lead's to read.
2. **Read, probe and plan.** No tracked file changes in this step. Work in
   `ai_tmp/qm18/`. Settle claims A to E and G by reading GitHub's pages and quoting
   them, and look up the download action's release and its full SHA, dereferencing an
   annotated tag as §10 says (network, authorised). Read the upload action's page for
   the inputs line 81's pin has. List every sentence the change makes false, with its
   replacement, from a read of each page in Files touched and from this search:

   ```sh
   rg -n 'quint. job|quint. runs|gate jobs|needs all|eighth|ninth' \
     docs Justfile scripts
   ```

   Write `ai_tmp/qm18/plan.md`:
   - the two jobs in full, as they will stand in `ci.yml`, each step beside the reason
     it is there;
   - the matrix list beside the parts the base's `quint/verify.txt` gives;
   - the artefact's name, the inputs of the upload and the download, and what each
     does when a file is missing;
   - each red control of point 7: the commit's diff, the run it should produce job by
     job, and how the hand-back will read each result;
   - the edit to each page in Files touched;
   - every claim's outcome so far, and each name read from QM14 to QM17's hand-backs
     that differs from this ticket's text.
3. **Read the plan against these questions** (ruling 4: no checkpoint).
   - Can `check` be green when a part never ran: a leg missing from the matrix,
     failed, cancelled, skipped, or one whose upload did not happen?
   - Can the join in CI read a receipt that this run's legs did not write: one from
     another run, another attempt or another tree?
   - Can a pass be counted on a runner where the canary was not violated?
   - Is each claim about GitHub's behaviour quoted from a page, or only believed?
   - Does any step run something that is not a `Justfile` recipe or an action at a full
     SHA, or put `${{ }}` inside a shell line?
   - Does anything lower a bound, shrink a domain, drop a run, raise a timeout, edit
     the model or widen `permissions`?
4. **Red.** The rulings are given (above). Before `ci.yml` changes, run Verification's
   block "The matrix is the parts" on the untouched file and quote its failure: the base's workflow has no
   `quint-part` job, so the list read from it is empty and `cmp` exits 1. That is the
   red this ticket turns green, and the positive control of every later read of the
   list.
5. **The CI jobs, green.** Add `quint-part` and turn `quint` into the join, in one
   commit with `check`'s `needs`. A leg runs the checkout, the setup action, the three
   installs, `just verify-quint-part` with the part from the matrix through `env:` and
   a receipts directory under `$RUNNER_TEMP`, `just check-clean`, and the upload, which
   fails if the receipt is missing. The join runs the checkout, the setup action,
   `just install-quint`, the download, `just verify-quint-join` and `just check-clean`.
   Neither job has a `${{ }}` inside a shell line. Run `just lint` (claim J). Run the
   blocks of Verification between its clean-tree test and its `just check-docs` line,
   and quote them, headed by the commit and "with uncommitted changes": the matrix
   equal to the parts, and unequal on the two doctored copies of the file; the two
   jobs' shape; `check`'s gate, and its refusal of the four doctored copies of the
   job; every entry of the matrix run as its leg runs it; the join over the
   receipts; and the local twins of the two red controls.
6. **Words.** Edit each page in Files touched as the plan lists, then run
   `just check-docs` and `just check-agents`. Decision 0022 gains what a green `quint`
   job now shows: the same as before, from several runners and one tree, joined by the
   receipts; and what it does not: that the receipts could not have been written by
   hand, or that a merge result is the tree the jobs ran on, which QM03's ruling 17
   left as it is. `docs/reference/quality-gates.md` says which jobs run a `verify` and
   which runs none, and that a leg the matrix lacks is caught by the join and not by
   `check`'s `needs`.
7. **Read the whole diff against these questions** (ruling 4: the lead's Sol review
   follows on the pull request).
   - Does `check` fail when any leg fails, is cancelled, is skipped, is missing from
     the matrix, or runs a part the bounds do not give?
   - Can a pull request merge with the model unverified while `check` is green?
   - Does any job run something that is not a `Justfile` recipe or a pinned action,
     and is every new action at a full SHA?
   - Is the matrix list equal to the parts the bounds give, and would Verification
     notice an entry dropped, repeated or misspelt?
   - Does every page agree on what the jobs are and what a green run shows? Does any
     page still describe one job that runs the whole recipe?
   - Do `just check` and its length stay as they were, and do the two scripts change
     in a comment alone?
8. **Commit and push.** Commit the work. Run `git fetch origin` (network, authorised). If
   QM16's branch or `quint-spec` moved in a way that touches a file under Files touched,
   merge it. Run `just check` and Verification, and quote both, headed by the full commit
   id. Push the branch and open the pull request into `quint-spec` (ruling 5).
9. **The CI measurement, and the red controls.** Read each run with
   `gh run view <id> --json jobs` and `gh run view <id> --log`, and only after it has
   ended: a newer push cancels a run in progress, and a cancelled run is evidence of
   nothing.
   - *Green.* Record the run's URL, its event, the commit it tested, every job's
     conclusion and duration, each step's duration for the slowest leg and for the
     join, the join's last line from the log, the count of `Canary violated` lines
     across the pass legs, the wall time of the whole split, and every leg and `quint`
     against 20 minutes, the longest named. If one took 20 minutes or more, or a job
     failed for a reason the local runs did not show, **stop** and report the figures.
   - *Red, a leg removed.* Push the first throwaway commit of point 7. After the run: its
     URL, that every listed leg succeeded, the join's `verify-quint: FAILED:` line with
     `no receipt for` and the part's name, and that `quint` and `check` failed.
   - *Red, a leg that fails.* Push the second. After the run: its URL, the
     failed leg's `verify-quint: FAILED:` line with `is not a part of`, that every other
     leg succeeded after it had failed, that `quint` was skipped, and that `check`
     failed, by the leg's failure and by the skip together.
   - *Restored.* Commit the restoring change, and quote `git diff --stat` between the
     work's commit and the head, which prints nothing, after the same command against
     the second throwaway commit, which names `ci.yml`. Push it together with step 10's
     record, and record its run as the green run of the head, as above, in the pull
     request's description.
10. **Hand back.** Set `status: done` here and in the README's index, write the
    hand-back notes, and commit the record. Run `just check` once more, on the
    record's commit, and show its last line and an empty `git status --short`. Push. The
    pull request must end green, with both throwaway commits undone.

## Acceptance criteria

- `.github/workflows/ci.yml` has the matrix job `quint-part` with one entry for each
  part the committed `quint/verify.txt` gives, 12 of them, in the
  recipe's order, with `fail-fast: false` and `timeout-minutes: 30`; `quint` as the
  join, which needs `quint-part`; and both in `check`'s `needs`, in one commit. Neither
  job has an `if:`, an `exclude` or `continue-on-error`, and no shell line holds
  `${{ }}`.
- Every remote action the two jobs use is at a full SHA with its version in a comment,
  and the workflow's `permissions` block is unchanged.
- Verification's rehearsal is quoted: each entry of the matrix, run as its leg runs it,
  exits 0 and writes one receipt; each pass leg's log holds the canary's line once;
  and the join over them exits 0 with a last line that has 48 runs and 12 receipts.
- The two local twins are quoted with their exit status: the join without the last pass
  shard's receipt prints `no receipt for` it, and a part one past the count is refused
  with `is not a part of` and writes nothing.
- Step 4's red is quoted: the same block failed on the base's `ci.yml`.
- The matrix list is read from the `part:` axis of `quint-part`, whole and in order.
  A copy of the workflow with one entry commented out, and one with an entry
  mistyped, each fail the comparison, quoted with the exit status.
- `check` has `if: always()` and its one step, whose `if:` names `failure`,
  `cancelled` and `skipped` and whose body is `exit 1`, both matched whole. A copy of
  the job without any one of the three results, and one without the body, each fail
  the same match, quoted.
- The green CI run is recorded with its URL and commit, each job's conclusion and
  duration, the join's last line, and every leg and `quint` against 20 minutes, the
  longest named. The join's last line has 36 properties, 10 witnesses, 18 mutants,
  48 runs and 12 receipts. The pull request's last run, on its head, is green too.
- The two red CI runs are recorded as step 9 says. The hand-back says that the run with a
  failed leg does not show `check` red by the skip alone.
- After the red controls, `git diff --stat` between the work's commit and the head
  prints nothing, quoted after its positive control.
- The model, every patch, both scripts' code, `pyproject.toml` and the recipes of the
  `Justfile` are unchanged: `git diff "$base"...HEAD --stat` names `quint/verify.txt`
  alone under `quint/` and not `pyproject.toml`, the diff of `quint/verify.txt` changes
  the count and comment lines only, and the diffs of the two scripts and of the
  `Justfile` change comment lines only. Quoted.
- Decision 0022, decision 0021 and every page in Files touched describe the two jobs,
  and `just check-docs` and `just check-agents` pass.
- Each claim, 12, A to E, G, J and K, has its outcome recorded with what settled it.
- Any point that could not be built as recommended is recorded, with the maintainer's
  answer.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` on `PATH`, after `~/.cargo/bin`, and `base` set to the commit step 1 records.
`set -eu` stops it at the first command that fails. The counts are the base's as this
ticket was written, and the part names, the recipes' arguments and the two messages are
the recommended answers of QM15 to QM17; where step 1's reads or step 4's ruling
changed one, the plan lists the replacement and Departures quotes it.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 records}"
status=$(git status --short)
test -z "$status"
out=ai_tmp/qm18/verify
r=$out/receipts
mkdir -p "$out"
rm -rf "${r:?}" "${out:?}/red"
mkdir "$r" "$out/red"
ci=.github/workflows/ci.yml
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 36 properties, 10 witnesses, 18 mutants'
witnesses=10
mutants=18

# The count of pass shards, read from quint/verify.txt. The mutants are one part.
grep -E '^pachinko_walk pass-shards=[0-9]+$' quint/verify.txt
if grep 'mutant-shards=[0-9]' quint/verify.txt; then exit 1; else test "$?" -eq 1; fi
n=$(sed -n 's/^pachinko_walk pass-shards=\([0-9][0-9]*\)$/\1/p' quint/verify.txt)
m=1
echo "pass-shards $n"
test "$n" -eq 10

# The rehearsal's copy: quint/ at 4 steps, with the committed count.
low=$out/low
rm -rf "${low:?}"
cp -R quint "$low"
sed 's/^pachinko_walk max-steps=5$/pachinko_walk max-steps=4/' quint/verify.txt >| "$low/verify.txt"
grep -Fx 'pachinko_walk max-steps=4' "$low/verify.txt"

# The matrix is the parts: every part the bounds give, once, in the recipe's order.
: >| "$out/parts.expected"
k=1
while test "$k" -le "$n"; do
    echo "pachinko_walk.pass-${k}of${n}" >> "$out/parts.expected"
    k=$((k + 1))
done
echo pachinko_walk.witnesses >> "$out/parts.expected"
k=1
while test "$k" -le "$m"; do
    echo "pachinko_walk.mutants-${k}of${m}" >> "$out/parts.expected"
    k=$((k + 1))
done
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
matrix_parts "$ci" >| "$out/parts.matrix"
cmp "$out/parts.expected" "$out/parts.matrix"
# Red, on copies of the workflow: an entry commented out, and an entry mistyped.
first=$(sed -n 1p "$out/parts.expected")
grep -Fx "$first" "$out/parts.matrix"
sed "s/^\( *\)- $first\$/\1# - $first/" "$ci" >| "$out/red/commented.yml"
sed "s/^\( *- $first\)\$/\1-typo/" "$ci" >| "$out/red/mistyped.yml"
for name in commented mistyped; do
    if cmp -s "$ci" "$out/red/$name.yml"; then exit 1; else test "$?" -eq 1; fi
    matrix_parts "$out/red/$name.yml" >| "$out/red/$name.parts"
    if cmp -s "$out/parts.expected" "$out/red/$name.parts"; then st=0; else st=$?; fi
    echo "$name: cmp exit $st"
    test "$st" -eq 1
done
if grep -Fx "$first" "$out/red/commented.parts"; then exit 1; else test "$?" -eq 1; fi
grep -Fx "$first-typo" "$out/red/mistyped.parts"

# The jobs' shape. job <id>: that job's lines of the workflow, comments left out.
job() {
    awk -v head="  $1:" '$0 == head { p = 1; next } p && /^  [a-z]/ { exit } p && !/^ *#/' "$ci"
}
job quint-part >| "$out/job.part"
job quint >| "$out/job.join"
job check >| "$out/job.check"
test -s "$out/job.part"
test -s "$out/job.join"
grep -Fx '    name: quint' "$out/job.join"
grep -Fx '    needs: [quint-part]' "$out/job.join"
grep -Fx '      fail-fast: false' "$out/job.part"
grep -E '^ *(- )?(if|continue-on-error|exclude):' "$out/job.check"
# check's own gate: the job runs always, and its one step exits 1 when a job it needs
# failed, was cancelled or was skipped. gate <file>: the job in <file> has both, whole.
gate_if="      - if: \${{ contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled') || contains(needs.*.result, 'skipped') }}"
gate() {
    awk -v want="$gate_if" '
        $0 == "    if: always()" { always = 1 }
        prev == want && $0 == "        run: exit 1" { step = 1 }
        { prev = $0 }
        END { exit !(always && step) }
    ' "$1"
}
gate "$out/job.check"
echo "gate: exit $?"
# Red, on copies of the job: each of the three results taken out, then the step's body.
for word in failure cancelled skipped; do
    sed "s/contains(needs\.\*\.result, '$word')/false/" "$out/job.check" >| "$out/red/gate-$word"
    if cmp -s "$out/job.check" "$out/red/gate-$word"; then exit 1; else test "$?" -eq 1; fi
    if gate "$out/red/gate-$word"; then exit 1; else test "$?" -eq 1; fi
done
grep -v -Fx '        run: exit 1' "$out/job.check" >| "$out/red/gate-body"
if cmp -s "$out/job.check" "$out/red/gate-body"; then exit 1; else test "$?" -eq 1; fi
if gate "$out/red/gate-body"; then exit 1; else test "$?" -eq 1; fi
grep -E '\$\{\{' "$out/job.part"
for f in "$out/job.part" "$out/job.join"; do
    grep -Fx '    timeout-minutes: 30' "$f"
    grep -F 'run: just check-clean' "$f"
    if grep -E '^ *(- )?(if|continue-on-error|exclude):' "$f"; then exit 1; else test "$?" -eq 1; fi
    if grep -E 'run: .*\$\{\{' "$f"; then exit 1; else test "$?" -eq 1; fi
done
for recipe in install-quint install-apalache install-quint-evaluator verify-quint-part; do
    grep -E "run: just $recipe( |\$)" "$out/job.part"
done
grep -Fx '      - run: just install-quint' "$out/job.join"
grep -E 'run: just verify-quint-join( |$)' "$out/job.join"
if grep -E 'install-apalache|install-quint-evaluator|verify-quint-part' "$out/job.join"; then exit 1; else test "$?" -eq 1; fi
cat "$out/job.part" "$out/job.join" | grep -F 'uses: ' | grep -v -F 'uses: ./.github/actions/setup' >| "$out/uses"
grep -c -E 'uses: [A-Za-z0-9_./-]+@[0-9a-f]{40} # v[0-9]' "$out/uses"
if grep -v -E 'uses: [A-Za-z0-9_./-]+@[0-9a-f]{40} # v[0-9]' "$out/uses"; then exit 1; else test "$?" -eq 1; fi
awk '$1 == "needs:"' "$out/job.check" | tr -d '[],' | tr ' ' '\n' >| "$out/check.needs"
grep -Fx quint "$out/check.needs"
grep -Fx quint-part "$out/check.needs"
# Under quint/ only verify.txt changes: its count, and comment lines.
git diff "$base"...HEAD -- quint/verify.txt | grep -E '^[-+]pachinko_walk ' >| "$out/rows"
printf '%s\n' '-pachinko_walk pass-shards=1' "+pachinko_walk pass-shards=$n" | cmp - "$out/rows"
git diff --exit-code "$base"...HEAD -- quint/pachinko.qnt quint/mutants pyproject.toml
grep -n -A 2 '^permissions:' "$ci"

# The rehearsal: each entry of the matrix as its leg runs it, then the join.
just check-quint
for p in $(cat "$out/parts.matrix"); do
    if just verify-quint-part "$p" "$r" "$low" >| "$out/$p.log" 2>&1; then st=0; else st=$?; fi
    echo "$p: exit $st"
    test "$st" -eq 0
    test -s "$r/$p.receipt"
done
k=1
while test "$k" -le "$n"; do
    test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$out/pachinko_walk.pass-${k}of${n}.log")" -eq 1
    k=$((k + 1))
done
if grep -F ', port 8822)' "$out"/pachinko_walk.*.log; then exit 1; else test "$?" -eq 1; fi
if just verify-quint-join "$r" "$low" >| "$out/join.log" 2>&1; then st=0; else st=$?; fi
echo "join: exit $st"
test "$st" -eq 0
runs=$((2 * n + witnesses + mutants))
receipts=$((n + 1 + m))
tail -n 1 "$out/join.log" | grep -Ex "verify-quint: $low: verified in [0-9]+ s: $counts, $runs runs, $receipts receipts"

# Red, the local twins of the two CI controls.
last="pachinko_walk.pass-${n}of${n}"
cp -R "$r" "$out/red/missing"
rm "$out/red/missing/$last.receipt"
if just verify-quint-join "$out/red/missing" "$low" >| "$out/red/missing.log" 2>&1; then st=0; else st=$?; fi
echo "missing: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$out/red/missing.log" | grep -F "no receipt for $last"
foreign="pachinko_walk.pass-$((n + 1))of${n}"
mkdir "$out/red/foreign"
if just verify-quint-part "$foreign" "$out/red/foreign" "$low" >| "$out/red/foreign.log" 2>&1; then st=0; else st=$?; fi
echo "foreign: exit $st"
test "$st" -eq 1
grep '^verify-quint: FAILED:' "$out/red/foreign.log" | grep -F 'is not a part of'
/bin/ls -A "$out/red/foreign" >| "$out/red/foreign.ls"
test ! -s "$out/red/foreign.ls"

just check-docs
just check-agents
just check
status=$(git status --short)
test -z "$status"
```

`matrix_parts` prints the entries under `part:` of the `quint-part` job, each whole,
and stops at the first line after them that is not an entry. `cmp` compares that list
with the list the counts give, in order, so an entry dropped, repeated, misspelt, out
of order or commented out fails, and a comment elsewhere in the workflow that names a
part changes nothing. On a file with no `quint-part` job the list is empty and `cmp`
exits 1, which is step 4's red. The two doctored copies show the same on a list that
is one edit from the right one: each is shown to differ from the workflow, the copy
with an entry commented out lacks it, and the copy with an entry mistyped holds the
mistyped word whole. `gate` matches `check`'s `if: always()` and its step, the `if:`
line whole with `run: exit 1` as the next line, and each of its four copies differs
from the job by one edit and fails the match. Each
`if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and each
follows its positive control: the search for `if:` prints the two lines of the `check`
job first, the search for `${{` prints the leg's own lines first, the search for an
action off a full SHA follows the count of those on one, and the search for port 8822
follows the canary lines, which matched `port` in the same logs. The search of the join
for the two installs and the part recipe follows the loop that found each of them in
the leg. `git diff --exit-code` prints nothing when the model, the patches and `pyproject.toml` are
as the base has them, and the first line of the output shows there was a tree to read.
The two red twins look for their text on the recipe's own `verify-quint: FAILED:` line
and print the exit status, and the listing that shows a refused part wrote nothing is
saved by a checked command. They are QM16's controls, run here on the list that CI
runs. The CI runs themselves are in step 9: this script reaches no network.

The lines from the shard counts to the `permissions` block were run on 2026-12-03, as
written here, under `/bin/sh` and under `dash` on macOS, on a scratch workflow that held
a `quint-part` matrix of the base's seven parts, a `quint` join and the base's own
`check` job, with `quint-part` added to its `needs`: they passed, and on the base's
own workflow they stopped at `cmp` with exit status 1. The `git` lines were left out
of that run, and the rehearsal and the twins after it were written without being run.
If a line does not hold on the built jobs, correct it and record the correction under
Departures.

## Hand-back notes

### Base and branch

- **Branch:** `ticket/qm18-ci-one-job-per-part`, branched from `origin/ticket/qm16-parts-receipts-join` (`7c2fc2bc60a2b5f27188ba1d0fbbfb8044e8003e`) and merged with `origin/mk-quint-split-tickets` (`35e488093c90e1f585a395e8a24bd0cf0673ce6f`) via `--no-ff`.
- **`base` commit:** `427d97a93214175ee9efc80d3b26c0a590f439ab`.
- **Work commit:** `ba756373eacab3968a4a1366be9f6228a24a36fd` (`Split CI quint verification into one job per part with join (QM18)`).
- **Throwaway red control commits (point 7):**
  - Red control 1 (omit `pachinko_walk.pass-10of10`): `63b2ae400472f499831dfe854de0d496ca950fa5`.
  - Red control 2 (restore `pass-10of10`, append foreign `pachinko_walk.pass-11of10`): `322b97cfef0c4aa0c55698174041891eef599c1b`.
- **Restoring commit:** `13d172b9b56073aa0159037c2ee6d58de546070b` (`Restore .github/workflows/ci.yml after QM18 red controls`).
- **Pull request:** draft [PR #84](https://github.com/BiscuitBin/pachinko/pull/84) (`ticket/qm18-ci-one-job-per-part` into `quint-spec`).
- **Pre-push fetch check:** `git fetch origin` confirmed neither `origin/quint-spec` (`cccf28028a193290284eab8f81bb12a5d219044d`) nor `origin/ticket/qm16-parts-receipts-join` (`7c2fc2bc60a2b5f27188ba1d0fbbfb8044e8003e`) moved.
- **Branch protection on `main` (live read via `gh api`):**
  - `gh api repos/BiscuitBin/pachinko/branches/main/protection` returned `required_status_checks: {"strict": false, "contexts": ["check"], "checks": [{"context": "check", "app_id": 15368}]}` (`enforce_admins: false`, `allow_force_pushes: false`, `allow_deletions: false`).
  - `gh api repos/BiscuitBin/pachinko/rulesets` returned `[]`.
  - This confirms `main` requires `check` alone and keeps `strict: false` (QM03 ruling 17).
- **Sandbox environment:** Ubuntu 24.04 x86_64, non-root user `antigravity`, 2 vCPUs, 7.8 GiB RAM, `/bin/sh -> dash`, no Codex. `pixi` 0.83.0 was bootstrapped into gitignored `ai_tmp/bin/pixi` (verified release SHA-256 `064f371e692aaa3400ac581c89da2843c91437f20c2d9155395a5d0037f33551`).

### Baseline

All baseline commands ran on untouched `base` (`427d97a93214175ee9efc80d3b26c0a590f439ab`):

- `sh scripts/initialize.sh` (network, authorised): exited `0`. `just --list` confirmed `verify-quint-part` and `verify-quint-join`; `quint/verify.txt` held `pachinko_walk max-steps=5` and `pachinko_walk pass-shards=1` (no `mutant-shards` line).
- Untouched `just check` at `427d97a93214175ee9efc80d3b26c0a590f439ab`: exited `0`, last line:

```text
All checks passed and the worktree is unchanged.
```

- **Step 4 red control** on untouched `.github/workflows/ci.yml` at `427d97a93214175ee9efc80d3b26c0a590f439ab` (Verification's `matrix_parts` block):
  - `parts.expected` held 3 lines (`pachinko_walk.pass-1of1`, `pachinko_walk.witnesses`, `pachinko_walk.mutants-1of1`).
  - `parts.matrix` was `0 bytes` (no `quint-part` job existed).
  - `cmp ai_tmp/qm18/step4-red/parts.expected ai_tmp/qm18/step4-red/parts.matrix` printed `cmp: EOF on ai_tmp/qm18/step4-red/parts.matrix which is empty` and exited `1`.

### Claims

| # | Outcome | Settled by |
| --- | --- | --- |
| 12 | **Confirmed** | CI run [48276187135](https://github.com/BiscuitBin/pachinko/actions/runs/48276187135) on `ba756373eacab3968a4a1366be9f6228a24a36fd`: every `quint-part` leg finished in `4m 19s` to `17m 07s` (longest: `quint-pachinko_walk.pass-6of10` at `17m 07s`), `quint` finished in `38 s`, all under 20 minutes inside `timeout-minutes: 30`. Warm-cache red-control runs [48279626754](https://github.com/BiscuitBin/pachinko/actions/runs/48279626754) (max `12m 17s`) and [48282085744](https://github.com/BiscuitBin/pachinko/actions/runs/48282085744) (max `12m 13s`) also finished well under 20 minutes. |
| A | **Confirmed** | Read in `github/docs` `data/reusables/actions/jobs/section-using-jobs-in-a-workflow-needs.md` (*"If a job fails or is skipped, all jobs that need it are skipped unless the jobs use a conditional expression that causes the job to continue."*) and `contexts.md` (*"`needs.<job_id>.result`: ... Possible values are `success`, `failure`, `cancelled`, or `skipped`."*). Confirmed in CI red control 2 ([48282085744](https://github.com/BiscuitBin/pachinko/actions/runs/48282085744)): `quint-pachinko_walk.pass-11of10` failed, `quint` was `skipped`, and `check` failed (note: `check` failed by both `quint-part` failure and `quint` skipped together; the skip-alone path rests on `ci.yml`'s `check` step text, verified by Verification's `gate` check). |
| B | **Confirmed** | Read in `github/docs` `run-job-variations.md` (*"A job will run for each possible combination of the variables."*): an omitted entry produces no job run and no failure in `needs.quint-part.result`. Confirmed in CI red control 1 ([48279626754](https://github.com/BiscuitBin/pachinko/actions/runs/48279626754)): all 11 listed legs succeeded, `quint` ran and failed with `verify-quint: FAILED: no receipt for pachinko_walk.pass-10of10`, and `check` failed. |
| C | **Confirmed** | Read in `github/docs` `section-using-a-build-matrix-for-your-jobs-failfast.md` (*"This property defaults to `true`."*). Confirmed in CI red control 2 ([48282085744](https://github.com/BiscuitBin/pachinko/actions/runs/48282085744)): `pass-11of10` failed at `10:32:47Z`, and all 12 real legs ran to completion afterwards (`10:35:29Z` to `10:44:14Z`) and succeeded. |
| D | **Confirmed** | Read in pinned `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9` (`v7.0.2`, `action.yml` and `src/shared/search.ts`: single-file upload places `<part>.receipt` at archive root, `if-no-files-found: error` fails on missing file) and `actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333` (`v8.0.2`, `action.yml`, `src/download-artifact.ts`, `@actions/artifact` `list-artifacts.ts`: default uses Actions runtime token scoped to the current run under `permissions: contents: read`, `digest-mismatch: error` is default, `pattern` + `merge-multiple: true` merges matched artifacts into `path`, and 0 matches leaves `path` uncreated/empty so `verify-quint-join` fails closed). Confirmed in CI run [48276187135](https://github.com/BiscuitBin/pachinko/actions/runs/48276187135) under unchanged `permissions: contents: read`. |
| E | **Read only (not triggered)** | Read in `github/docs` `re-run-workflows-and-jobs.md` (*"When you re-run failed jobs or a specific job, GitHub also re-runs the jobs that depend on them. Jobs that aren't included keep their outputs from the previous attempt, which the newly run jobs can use."*) and `@actions/artifact` `listArtifactsInternal(latest=true)` (lists run artifacts and keeps the highest-ID artifact per name). If an earlier-attempt receipt were ever missing, `verify-quint-join` fails closed with `no receipt for`. No leg failed by chance in CI, so "Re-run failed jobs" was not exercised. |
| G | **Read** | Read in GitHub's hosted runners reference (`docs.github.com/en/actions/reference/runners/github-hosted-runners`) and confirmed repository visibility `PUBLIC` via `gh repo view BiscuitBin/pachinko`: `ubuntu-latest` provides **4 CPUs and 16 GB RAM** on public repositories (2 CPUs, 8 GB RAM on private). |
| J | **Confirmed** | `just lint` (`prek run --all-files`) ran `Lint GitHub Actions workflow files` (`actionlint`) and passed on the built workflow in Step 5 and in committed `Verification` on `ba756373eacab3968a4a1366be9f6228a24a36fd`. |
| K | **Confirmed** | `quint` in `.github/workflows/ci.yml` runs `just install-quint` alone (no `install-apalache`, no `install-quint-evaluator`) and succeeded in CI run [48276187135](https://github.com/BiscuitBin/pachinko/actions/runs/48276187135) (`verify-quint-join` ran in `3 s`). |

### Design rulings

All rulings came from the maintainer's 2026-12-08 revision ("Revised on 2026-12-08"):

- Recommended answers stood on design points 1–5 and 7 and on every Open point with a recommendation:
  - QM03's five-minute landing criterion in decision 0022 is retired in favour of the per-job time rule.
  - `tickets/CONVENTIONS.md` §10 is unchanged (`docs/reference/quality-gates.md` owns the job list).
  - The stale `documents` job comment in `.github/workflows/ci.yml` (lines 124–127) is left untouched and handed back.
- Ruling 2 replaced point 6: `timeout-minutes: 30` on every `quint-part` leg and on `quint`, with every job finishing in under 20 minutes.
- Ruling 3 set `pachinko_walk pass-shards=10` and updated the comment above it in `quint/verify.txt` (12 matrix entries: 10 pass shards, witnesses, mutants).
- Ruling 4 replaced both builder checkpoints with one Codex Sol review of the finished pull request by the lead on Mac.
- Ruling 5 authorised all pushes on `ticket/qm18-ci-one-job-per-part` (including both throwaway commits and the restore) and opening draft PR #84 into `quint-spec`.

### Checkpoint 1

Plan written to `ai_tmp/qm18/plan.md`. Per ruling 4, no Codex review was run; the builder self-reviewed the plan against Step 3's six questions:

1. No missing, failed, cancelled, skipped, or un-uploaded part can leave `check` green (`quint` catches omitted matrix legs via `no receipt for`; `if-no-files-found: error` fails an upload without a file; `quint` has no `if:` so any failed/cancelled leg skips `quint`; `check` has `if: always()` and exits 1 on `failure`, `cancelled`, or `skipped` in `needs.*`).
2. `download-artifact` without `github-token` uses the run-scoped Actions runtime token (`digest-mismatch: error` default), and `verify-quint-join` checks SHA-256 digests of `pachinko.qnt`, `verify.txt`, both scripts, and every `*.patch` plus bounds.
3. Every `pass-<k>of10` leg runs the whole `Canary` on its own runner before its shard, and `verify-quint-join` requires a `canary` line on every receipt carrying a `pass` line.
4. Every GitHub behaviour claim (A, B, C, D, E, G) was quoted from `github/docs` or the pinned action source.
5. Every `run:` in `quint-part` and `quint` invokes one `Justfile` recipe with no `${{ }}` on any shell line; every remote `uses:` is pinned to a 40-hex commit SHA with its `# vX.Y.Z` version comment.
6. No bound was lowered, no domain shrunk, no run dropped, no timeout raised (lowered from 90 to 30 min), no model or patch edited, and `permissions: contents: read` was unchanged.

### Checkpoint 2

Per ruling 4, the builder self-reviewed the full diff of `ba756373eacab3968a4a1366be9f6228a24a36fd` against Step 7's six questions before pushing; Codex Sol review of PR #84 remains for the lead on Mac:

1. `check` fails on any failed, cancelled, skipped, omitted, or foreign leg (verified locally by Verification's `gate`, `matrix_parts`, and red twins, and in CI by runs `48279626754` and `48282085744`).
2. `check` still gates `main` alone (`strict: false`, QM03 ruling 17 unchanged and documented in decision 0022).
3. All `run:` steps are single `Justfile` recipes; `actions/download-artifact` is pinned to `9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2`.
4. `matrix_parts` equals `quint/verify.txt`'s 12 parts in order, and both doctored copies (`commented`, `mistyped`) fail `cmp` with exit `1`.
5. Every page in `Files touched` plus `docs/reference/configuration.md` agrees on the split jobs, counts (`39 runs` whole, `48 runs, 12 receipts` CI), and `pass-shards=10`; an `rg` sweep found no stale single-job claims; `just check-docs` (`57 pages and 58 canonical topics`) and `just check-agents` (`AGENTS.md, 2 adapters, and 14 skills`) passed.
6. `pyproject.toml` is unchanged; `Justfile` and `scripts/verify-quint.sh` changed in comments alone (`scripts/verify-quint-model.py` untouched).

### Time budget

- **Local 4-step rehearsal** (`ba756373eacab3968a4a1366be9f6228a24a36fd`, 2-vCPU Ubuntu sandbox, `ai_tmp/qm18/verify/low`, sequential):
  - `pass-1of10`..`pass-10of10`: `231 s`, `255 s`, `221 s`, `268 s`, `235 s`, `230 s`, `170 s`, `155 s`, `240 s`, `239 s` (each 2 runs; canaries `66–76 s`).
  - `witnesses`: `424 s` (10 runs).
  - `mutants-1of1`: `1036 s` (18 runs).
  - Join total: `3704 s` (`48 runs, 12 receipts`).
- **CI 5-step measurements** (`ba756373eacab3968a4a1366be9f6228a24a36fd`, run [48276187135](https://github.com/BiscuitBin/pachinko/actions/runs/48276187135), 4-vCPU `ubuntu-latest`):
  - Every `quint-part` leg finished in `4m 19s` (`pass-8of10`) to `17m 07s` (`pass-6of10`, the longest, `2m 53s` under the 20-minute ceiling and inside `timeout-minutes: 30`).
  - `quint` (join) finished in `38 s` (`verify-quint-join` step `3 s`).
  - Whole split wall time (`quint` completed minus earliest `quint-part` started): `17m 47s` (`1067 s`), down from 71–90+ minutes on the single job.
  - Warm-cache runs [48279626754](https://github.com/BiscuitBin/pachinko/actions/runs/48279626754) (11 legs, max `12m 17s`) and [48282085744](https://github.com/BiscuitBin/pachinko/actions/runs/48282085744) (12 real legs, max `12m 13s`) had even more headroom.

### In CI

#### Green run on work commit (`ba756373eacab3968a4a1366be9f6228a24a36fd`)

- **Run URL:** [48276187135](https://github.com/BiscuitBin/pachinko/actions/runs/48276187135)
- **Event:** `pull_request`
- **Branch head:** `ba756373eacab3968a4a1366be9f6228a24a36fd`
- **Commit tested (`refs/pull/84/merge`):** `a3932937d36184d612497be0a7c751fde0b8304e` (`Merge ba756373eacab3968a4a1366be9f6228a24a36fd into cccf28028a193290284eab8f81bb12a5d219044d`)
- **Result:** `completed / success` (`09:57:58Z` .. `10:15:53Z`, total run wall time `17m 55s`)
- **Whole split wall time** (`quint` completed `10:15:47Z` minus earliest `quint-part` started `09:58:00Z`): `17m 47s` (`1067 s`)
- **20-minute budget check:** every `quint-part` leg and `quint` finished in under 20 minutes; longest job was `quint-pachinko_walk.pass-6of10` at `17m 07s` (`1027 s`, `2m 53s` under 20 min); `quint` took `0m 38s` (`38 s`). Zero port 8822 lines and zero bind failures.

| Job | Conclusion | Duration | Part recipe time |
| --- | --- | --- | --- |
| `check` | `success` | `0m 03s` (`3 s`) | — |
| `coverage` | `success` | `2m 18s` (`138 s`) | — |
| `deny` | `success` | `1m 26s` (`86 s`) | — |
| `documents` | `success` | `1m 55s` (`115 s`) | — |
| `image` | `success` | `1m 23s` (`83 s`) | — |
| `loadgen` | `success` | `1m 20s` (`80 s`) | — |
| `quint` | `success` | `0m 38s` (`38 s`) | join step `3 s` |
| `quint-pachinko_walk.pass-1of10` | `success` | `9m 17s` (`557 s`) | `474 s` (2 runs) |
| `quint-pachinko_walk.pass-2of10` | `success` | `11m 38s` (`698 s`) | `598 s` (2 runs) |
| `quint-pachinko_walk.pass-3of10` | `success` | `10m 04s` (`604 s`) | `503 s` (2 runs) |
| `quint-pachinko_walk.pass-4of10` | `success` | `13m 11s` (`791 s`) | `706 s` (2 runs) |
| `quint-pachinko_walk.pass-5of10` | `success` | `9m 15s` (`555 s`) | `471 s` (2 runs) |
| `quint-pachinko_walk.pass-6of10` | `success` | `17m 07s` (`1027 s`) | `916 s` (2 runs) |
| `quint-pachinko_walk.pass-7of10` | `success` | `5m 03s` (`303 s`) | `193 s` (2 runs) |
| `quint-pachinko_walk.pass-8of10` | `success` | `4m 19s` (`259 s`) | `165 s` (2 runs) |
| `quint-pachinko_walk.pass-9of10` | `success` | `12m 56s` (`776 s`) | `674 s` (2 runs) |
| `quint-pachinko_walk.pass-10of10` | `success` | `15m 20s` (`920 s`) | `812 s` (2 runs) |
| `quint-pachinko_walk.witnesses` | `success` | `4m 25s` (`265 s`) | `181 s` (10 runs) |
| `quint-pachinko_walk.mutants-1of1` | `success` | `7m 15s` (`435 s`) | `357 s` (18 runs) |
| `rust` | `success` | `3m 21s` (`201 s`) | — |
| `semver` | `success` | `1m 23s` (`83 s`) | — |

Steps of the slowest leg (`quint-pachinko_walk.pass-6of10`):

| Step | Conclusion | Duration |
| --- | --- | --- |
| Set up job | `success` | `1 s` |
| `actions/checkout@3d3c42e5...` | `success` | `1 s` |
| `./.github/actions/setup` | `success` | `1m 35s` (`95 s`) |
| `just install-quint` | `success` | `2 s` |
| `just install-apalache` | `success` | `3 s` |
| `just install-quint-evaluator` | `success` | `0 s` |
| `just verify-quint-part "$PART" "$RUNNER_TEMP"` | `success` | `15m 16s` (`916 s`) |
| `just check-clean` | `success` | `0 s` |
| `actions/upload-artifact@cf430e03...` | `success` | `1 s` |
| Post `./.github/actions/setup` | `success` | `4 s` |
| Post `actions/checkout` + Complete job | `success` | `0 s` |

Steps of the join (`quint`):

| Step | Conclusion | Duration |
| --- | --- | --- |
| Set up job | `success` | `1 s` |
| `actions/checkout@3d3c42e5...` | `success` | `1 s` |
| `./.github/actions/setup` | `success` | `26 s` |
| `just install-quint` | `success` | `2 s` |
| `actions/download-artifact@9000827c...` | `success` | `1 s` |
| `just verify-quint-join "$RUNNER_TEMP/quint-receipts"` | `success` | `3 s` |
| `just check-clean` | `success` | `0 s` |
| Post `./.github/actions/setup` | `success` | `1 s` |
| Post `actions/checkout` + Complete job | `success` | `0 s` |

Join's last line from `quint`'s log:

```text
verify-quint: quint: verified in 6050 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 48 runs, 12 receipts
```

`Canary violated` lines across the 10 pass legs (count = 10, one per pass leg):

```text
quint-pachinko_walk.pass-1of10:  verify-quint: pachinko_walk: Canary violated (24 s, port 55467)
quint-pachinko_walk.pass-2of10:  verify-quint: pachinko_walk: Canary violated (37 s, port 57365)
quint-pachinko_walk.pass-3of10:  verify-quint: pachinko_walk: Canary violated (39 s, port 49067)
quint-pachinko_walk.pass-4of10:  verify-quint: pachinko_walk: Canary violated (29 s, port 51695)
quint-pachinko_walk.pass-5of10:  verify-quint: pachinko_walk: Canary violated (29 s, port 51181)
quint-pachinko_walk.pass-6of10:  verify-quint: pachinko_walk: Canary violated (41 s, port 39897)
quint-pachinko_walk.pass-7of10:  verify-quint: pachinko_walk: Canary violated (38 s, port 44191)
quint-pachinko_walk.pass-8of10:  verify-quint: pachinko_walk: Canary violated (31 s, port 43379)
quint-pachinko_walk.pass-9of10:  verify-quint: pachinko_walk: Canary violated (38 s, port 45341)
quint-pachinko_walk.pass-10of10: verify-quint: pachinko_walk: Canary violated (33 s, port 48351)
```

#### Red control 1: a leg removed (`63b2ae40`)

- **Run URL:** [48279626754](https://github.com/BiscuitBin/pachinko/actions/runs/48279626754)
- **Event:** `pull_request`
- **Branch head:** `63b2ae400472f499831dfe854de0d496ca950fa5` (deleted `- pachinko_walk.pass-10of10` from `.github/workflows/ci.yml` alone)
- **Commit tested (`refs/pull/84/merge`):** `ed02d2b333fe9dc5eba4cb16c43f1f8c24fa9cbc`
- **Result:** `completed / failure` (`12m 59s`). All 11 listed `quint-part` legs (`pass-1of10`..`pass-9of10`, `witnesses`, `mutants-1of1`, taking `2m 16s` to `12m 17s`) and all 7 other gate jobs **succeeded**. `quint` ran (`32 s`) and **failed** with:

```text
verify-quint: FAILED: no receipt for pachinko_walk.pass-10of10
```

- `check` **failed** (`4 s`).

#### Red control 2: a leg that fails (`322b97cf`)

- **Run URL:** [48282085744](https://github.com/BiscuitBin/pachinko/actions/runs/48282085744)
- **Event:** `pull_request`
- **Branch head:** `322b97cfef0c4aa0c55698174041891eef599c1b` (restored `- pachinko_walk.pass-10of10` and appended `- pachinko_walk.pass-11of10` in `.github/workflows/ci.yml` alone)
- **Commit tested (`refs/pull/84/merge`):** `0704ab48ee5081b1a5c70836c95217eb5fcec878`
- **Result:** `completed / failure` (`12m 21s`). `quint-pachinko_walk.pass-11of10` **failed** in `46 s` (`10:32:01Z` -> `10:32:47Z`) with:

```text
verify-quint: FAILED: pachinko_walk.pass-11of10 is not a part of quint
```

- No `quint-receipt-pachinko_walk.pass-11of10` artifact was uploaded; all 12 real `quint-part` legs finished after `10:32:47Z` (`10:35:29Z` to `10:44:14Z`, taking `3m 29s` to `12m 13s`) and **succeeded**, each uploading its receipt (proving `fail-fast: false`, Claim C).
- `quint` was **skipped** (for the failed leg, not for a missing receipt, since all 12 real receipts were uploaded).
- `check` **failed** (`3 s`). Because `check` sees both `quint-part`'s `failure` and `quint`'s `skipped` together in `needs.*`, this run does not show `check` red by the skip alone; that path rests on `ci.yml`'s `check` step text.

#### Restored workflow and non-goals diff proof (`13d172b9`)

At restored commit `13d172b9b56073aa0159037c2ee6d58de546070b`:

```text
$ git diff --stat 322b97cfef0c4aa0c55698174041891eef599c1b HEAD   # positive control (exit 0)
 .github/workflows/ci.yml | 1 -
 1 file changed, 1 deletion(-)

$ git diff --stat ba756373eacab3968a4a1366be9f6228a24a36fd HEAD   # empty diff against work commit (exit 0)
(empty)

$ git diff 427d97a93214175ee9efc80d3b26c0a590f439ab...HEAD --stat
 .github/workflows/ci.yml                         | 82 ++++++++++++++++++++----
 .scratch/quint-model/README.md                   |  4 +-
 Justfile                                         |  6 +-
 docs/decisions/0021-project-managed-quint-cli.md | 12 +++-
 docs/decisions/0022-quint-model-of-the-queue.md  | 57 ++++++++++------
 docs/explanation/security-model.md               |  6 +-
 docs/how-to/develop-locally.md                   |  5 +-
 docs/how-to/work-with-the-specs.md               | 14 ++--
 docs/project/repository-map.md                   |  2 +-
 docs/reference/commands.md                       |  9 +--
 docs/reference/configuration.md                  |  2 +-
 docs/reference/quality-gates.md                  | 30 +++++----
 docs/reference/testing.md                        |  5 +-
 quint/verify.txt                                 |  7 +-
 scripts/verify-quint.sh                          |  5 +-
 15 files changed, 174 insertions(+), 72 deletions(-)
```

Under `quint/`, only `quint/verify.txt` changed (count `1` -> `10` and its comment); `pyproject.toml` and `scripts/verify-quint-model.py` had zero diff; `Justfile` and `scripts/verify-quint.sh` changed in comments only:

```diff
diff --git a/Justfile b/Justfile
index 3c58e11..2e06254 100644
--- a/Justfile
+++ b/Justfile
@@ -533,8 +533,8 @@ check-quint:
 # starting `verify-quint:`. A <dir> other than quint is a scratch copy, and only
 # a run on quint is evidence. Offline; in the worktree it writes only Apalache's
 # ignored _apalache-out/, and its scratch copies go in a temporary directory
-# under $TMPDIR that it removes. Slow, so not a gate in `just check`: CI's
-# `quint` job runs it.
+# under $TMPDIR that it removes. Slow, so not a gate in `just check`: in CI,
+# `quint-part` runs each part and `quint` joins their receipts.
 # Needs `just install-quint`, `just install-apalache` and `just install-quint-evaluator`.
 verify-quint dir="quint":
     @sh scripts/verify-quint.sh --whole "$1"
@@ -546,6 +546,7 @@ verify-quint dir="quint":
 # only if every run passes, never overwriting an existing file, and ends
 # `a receipt, not a verdict`. Each `verify` runs on a free port the OS assigns,
 # never 8822. Offline; `<receipts>` is a directory outside the tracked tree.
+# CI's `quint-part` matrix job runs one leg per part and uploads each receipt.
 # Needs `just install-quint`, `just install-apalache` and `just install-quint-evaluator`.
 verify-quint-part part receipts dir="quint":
     @sh scripts/verify-quint.sh --part "$1" "$2" "$3"
@@ -556,6 +557,7 @@ verify-quint-part part receipts dir="quint":
 # prints `verified in` only if `<receipts>` proves every property, witness and
 # mutant ran once and each pass receipt ran its instance's whole canary first,
 # on this tree, bounds and scripts. Runs no `verify`.
+# CI's `quint` job downloads the receipts from `quint-part` and runs this join.
 # Offline; needs `just install-quint` alone (neither Apalache nor the evaluator).
 verify-quint-join receipts dir="quint":
     @sh scripts/verify-quint.sh --join "$1" "$2"
diff --git a/quint/verify.txt b/quint/verify.txt
index e1f8a99..5458812 100644
--- a/quint/verify.txt
+++ b/quint/verify.txt
@@ -17,6 +17,7 @@ pachinko_walk max-steps=5
 # The runs an instance's pass is cut into: the module's name, one space,
 # pass-shards=<n>. Optional, and 1 without a line. The recipe cuts the properties by
 # their position in the model, so this changes the time and never what is checked.
-# It stays 1 while one CI job runs the whole recipe: four runs, one after another,
-# took longer than one (ruled on 2026-12-07; QM18 gives each part a job).
-pachinko_walk pass-shards=1
+# Set to 10 on 2026-12-08 (QM18) from times measured on T45's model at 5 steps, so
+# each `quint-part` CI job finishes in under 20 minutes (decision 0022). Moving
+# this count moves the `quint-part` matrix in `.github/workflows/ci.yml` with it.
+pachinko_walk pass-shards=10
diff --git a/scripts/verify-quint.sh b/scripts/verify-quint.sh
index 18988e4..9fde641 100755
--- a/scripts/verify-quint.sh
+++ b/scripts/verify-quint.sh
@@ -2,8 +2,9 @@
 # just verify-quint [dir], just verify-quint-part <part> <receipts> [dir], and
 # just verify-quint-join <receipts> [dir]: verify the Quint model in <dir>
 # (default quint/), which holds pachinko.qnt, verify.txt and mutants/
-# (decision 0022). Not a gate in `just check`: CI's quint job runs
-# `just verify-quint`. `verify-quint` and `verify-quint-part` need
+# (decision 0022). Not a gate in `just check`: in CI, each leg of
+# `quint-part` runs `just verify-quint-part` and `quint` runs
+# `just verify-quint-join`. `verify-quint` and `verify-quint-part` need
 # `just install-quint`, `just install-apalache` and `just install-quint-evaluator`;
 # `verify-quint-join` runs no `verify` and needs `just install-quint` alone.
 # All three run offline.
```

#### Final green run on Sol review-fix commit (`d19a694e41aadf291ef2ffe67c23ac7ef4ceffbe`)

- **Run URL:** [48288223557](https://github.com/BiscuitBin/pachinko/actions/runs/48288223557)
- **Event:** `pull_request`
- **Branch head:** `d19a694e41aadf291ef2ffe67c23ac7ef4ceffbe` (`Correct the CI wording Sol's PR 84 review found stale (QM18)`)
- **Commit tested (`refs/pull/84/merge`):** `9127bf129a6b363bca7f154194aa20623da6413a` (`Merge d19a694e41aadf291ef2ffe67c23ac7ef4ceffbe into cccf28028a193290284eab8f81bb12a5d219044d`)
- **Result:** `completed / success` (`11:07:49Z` .. `11:22:22Z`, total run wall time `14m 33s` (`873 s`))
- **Whole split wall time** (`quint` completed `11:22:16Z` minus earliest `quint-part` started `11:08:14Z`): `14m 02s` (`842 s`)
- **20-minute budget check:** every `quint-part` leg and `quint` finished in under 20 minutes; longest job was `quint-pachinko_walk.pass-4of10` at `13m 20s` (`800 s`, `6m 40s` under 20 min); `quint` took `0m 38s` (`38 s`). Zero port 8822 lines and zero bind failures.

| Job | Conclusion | Duration | Part recipe time |
| --- | --- | --- | --- |
| `check` | `success` | `0m 04s` (`4 s`) | — |
| `coverage` | `success` | `1m 59s` (`119 s`) | — |
| `deny` | `success` | `0m 43s` (`43 s`) | — |
| `documents` | `success` | `1m 35s` (`95 s`) | — |
| `image` | `success` | `0m 20s` (`20 s`) | — |
| `loadgen` | `success` | `0m 41s` (`41 s`) | — |
| `quint` | `success` | `0m 38s` (`38 s`) | join step `2 s` |
| `quint-pachinko_walk.pass-1of10` | `success` | `13m 14s` (`794 s`) | `756 s` (2 runs) |
| `quint-pachinko_walk.pass-2of10` | `success` | `9m 19s` (`559 s`) | `511 s` (2 runs) |
| `quint-pachinko_walk.pass-3of10` | `success` | `9m 00s` (`540 s`) | `500 s` (2 runs) |
| `quint-pachinko_walk.pass-4of10` | `success` | `13m 20s` (`800 s`) | `757 s` (2 runs) |
| `quint-pachinko_walk.pass-5of10` | `success` | `9m 13s` (`553 s`) | `508 s` (2 runs) |
| `quint-pachinko_walk.pass-6of10` | `success` | `12m 36s` (`756 s`) | `717 s` (2 runs) |
| `quint-pachinko_walk.pass-7of10` | `success` | `3m 33s` (`213 s`) | `170 s` (2 runs) |
| `quint-pachinko_walk.pass-8of10` | `success` | `3m 46s` (`226 s`) | `186 s` (2 runs) |
| `quint-pachinko_walk.pass-9of10` | `success` | `7m 30s` (`450 s`) | `412 s` (2 runs) |
| `quint-pachinko_walk.pass-10of10` | `success` | `9m 57s` (`597 s`) | `562 s` (2 runs) |
| `quint-pachinko_walk.witnesses` | `success` | `4m 40s` (`280 s`) | `241 s` (10 runs) |
| `quint-pachinko_walk.mutants-1of1` | `success` | `10m 44s` (`644 s`) | `598 s` (18 runs) |
| `rust` | `success` | `2m 16s` (`136 s`) | — |
| `semver` | `success` | `0m 34s` (`34 s`) | — |

Steps of the slowest leg (`quint-pachinko_walk.pass-4of10`):

| Step | Conclusion | Duration |
| --- | --- | --- |
| Set up job | `success` | `1 s` |
| `actions/checkout@3d3c42e5...` | `success` | `1 s` |
| `./.github/actions/setup` | `success` | `29 s` |
| `just install-quint` | `success` | `2 s` |
| `just install-apalache` | `success` | `3 s` |
| `just install-quint-evaluator` | `success` | `0 s` |
| `just verify-quint-part "$PART" "$RUNNER_TEMP"` | `success` | `12m 37s` (`757 s`) |
| `just check-clean` | `success` | `1 s` |
| `actions/upload-artifact@cf430e03...` | `success` | `1 s` |
| Post `./.github/actions/setup` | `success` | `1 s` |
| Post `actions/checkout` + Complete job | `success` | `0 s` |

Steps of the join (`quint`):

| Step | Conclusion | Duration |
| --- | --- | --- |
| Set up job | `success` | `1 s` |
| `actions/checkout@3d3c42e5...` | `success` | `1 s` |
| `./.github/actions/setup` | `success` | `26 s` |
| `just install-quint` | `success` | `1 s` |
| `actions/download-artifact@9000827c...` | `success` | `1 s` |
| `just verify-quint-join "$RUNNER_TEMP/quint-receipts"` | `success` | `2 s` |
| `just check-clean` | `success` | `0 s` |
| Post `./.github/actions/setup` | `success` | `1 s` |
| Post `actions/checkout` + Complete job | `success` | `0 s` |

Join's last line from `quint`'s log:

```text
verify-quint: quint: verified in 5918 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 48 runs, 12 receipts
```

`Canary violated` lines across the 10 pass legs (count = 10, one per pass leg):

```text
quint-pachinko_walk.pass-1of10:  verify-quint: pachinko_walk: Canary violated (38 s, port 41031)
quint-pachinko_walk.pass-2of10:  verify-quint: pachinko_walk: Canary violated (30 s, port 33275)
quint-pachinko_walk.pass-3of10:  verify-quint: pachinko_walk: Canary violated (37 s, port 55835)
quint-pachinko_walk.pass-4of10:  verify-quint: pachinko_walk: Canary violated (38 s, port 36627)
quint-pachinko_walk.pass-5of10:  verify-quint: pachinko_walk: Canary violated (30 s, port 36321)
quint-pachinko_walk.pass-6of10:  verify-quint: pachinko_walk: Canary violated (36 s, port 43545)
quint-pachinko_walk.pass-7of10:  verify-quint: pachinko_walk: Canary violated (38 s, port 56061)
quint-pachinko_walk.pass-8of10:  verify-quint: pachinko_walk: Canary violated (38 s, port 52745)
quint-pachinko_walk.pass-9of10:  verify-quint: pachinko_walk: Canary violated (22 s, port 45627)
quint-pachinko_walk.pass-10of10: verify-quint: pachinko_walk: Canary violated (28 s, port 59127)
```

### Departures

1. **`$RUNNER_TEMP` passed directly in `quint-part`:** QM16's `scripts/verify-quint.sh` requires `<receipts>` to already exist (`[ -d "$receipts" ]`). Because QM18 adds no non-recipe shell step (`quality-gates.md`), edits no script code, and Verification checks `grep -E "run: just verify-quint-part( |\$)"`, `quint-part` invokes `just verify-quint-part "$PART" "$RUNNER_TEMP"` (which already exists outside the tracked tree on `ubuntu-latest`) and uploads only `${{ runner.temp }}/${{ matrix.part }}.receipt`. `quint` downloads into `${{ runner.temp }}/quint-receipts`, which `actions/download-artifact` creates automatically.
2. **Single 4-step local rehearsal:** In Step 5 (uncommitted), the fast static `Verification` checks, `just lint` (`actionlint`), `just check-docs`, and `just check-agents` were run first; the full ~64-minute 12-part 4-step `Verification` script was then run once verbatim on the work commit `ba756373eacab3968a4a1366be9f6228a24a36fd`.
3. **Linux sandbox, no macOS `bash 3.2` or Codex:** Built and verified under Ubuntu 24.04 x86_64 (`/bin/sh -> dash`, non-root `antigravity`). The macOS `bash 3.2` run and Codex Sol PR review remain for the lead on Mac.

### Handed back

- **Stale `documents` job comment in `.github/workflows/ci.yml` (lines 124–127):** still says `documents` is the only job in the workflow that runs a Quint gate; left untouched per Open points.
- **Setup overhead on `quint-part` and `quint`:** each leg and the join run `./.github/actions/setup` (26 s to 95 s measured, including Rust toolchain setup unused by Quint) with no cache for the Quint installs; outside this ticket per Open points.
- **Matrix-vs-counts drift check in `just check`:** Verification checks `matrix_parts` against `quint/verify.txt`, while `just check` does not; outside this ticket per Open points.
- **Branch protection `strict: false` on `main`:** unchanged per QM03 ruling 17 and documented in decision 0022.
- **Lead tasks on Mac:** macOS `bash 3.2` verification and Codex Sol review on PR #84.

### Verification

#### Step 5 static checks and `just lint` (`427d97a9` with uncommitted changes)

On `427d97a93214175ee9efc80d3b26c0a590f439ab` with uncommitted Step 5/6 edits:

- `just lint`: exited `0`, including `Lint GitHub Actions workflow files.......................................Passed` (Claim J).
- `just check-docs`: exited `0` (`Validated 57 pages and 58 canonical topics.`).
- `just check-agents`: exited `0` (`Validated AGENTS.md, 2 adapters, and 14 skills.`).
- Static `Verification` block (`matrix_parts`, `commented`/`mistyped` red copies, `job`/`gate` + 4 doctored red copies, `uses` SHA check, `check.needs`, `permissions`, `quint/verify.txt` row check): exited `0`.

#### Full verbatim `Verification` script (`ba756373eacab3968a4a1366be9f6228a24a36fd`)

Ran the verbatim `Verification` script from `ai_tmp/qm18/verify.sh` under `/bin/sh` (`dash`) with `base=427d97a93214175ee9efc80d3b26c0a590f439ab` on work commit `ba756373eacab3968a4a1366be9f6228a24a36fd`: **exited `0`** (zero edits to the script, zero port races):

```text
ba756373eacab3968a4a1366be9f6228a24a36fd
pachinko_walk pass-shards=10
pass-shards 10
pachinko_walk max-steps=4
pachinko_walk.pass-1of10
commented: cmp exit 1
mistyped: cmp exit 1
pachinko_walk.pass-1of10-typo
    name: quint
    needs: [quint-part]
      fail-fast: false
    if: always()
      - if: ${{ contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled') || contains(needs.*.result, 'skipped') }}
gate: exit 0
    name: quint-${{ matrix.part }}
          PART: ${{ matrix.part }}
          name: quint-receipt-${{ matrix.part }}
          path: ${{ runner.temp }}/${{ matrix.part }}.receipt
    timeout-minutes: 30
      - run: just check-clean
    timeout-minutes: 30
      - run: just check-clean
      - run: just install-quint
      - run: just install-apalache
      - run: just install-quint-evaluator
      - run: just verify-quint-part "$PART" "$RUNNER_TEMP"
      - run: just install-quint
      - run: just verify-quint-join "$RUNNER_TEMP/quint-receipts"
4
quint
quint-part
14:permissions:
15-  contents: read
16-
...
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
pachinko_walk.pass-1of10: exit 0
pachinko_walk.pass-2of10: exit 0
pachinko_walk.pass-3of10: exit 0
pachinko_walk.pass-4of10: exit 0
pachinko_walk.pass-5of10: exit 0
pachinko_walk.pass-6of10: exit 0
pachinko_walk.pass-7of10: exit 0
pachinko_walk.pass-8of10: exit 0
pachinko_walk.pass-9of10: exit 0
pachinko_walk.pass-10of10: exit 0
pachinko_walk.witnesses: exit 0
pachinko_walk.mutants-1of1: exit 0
join: exit 0
verify-quint: ai_tmp/qm18/verify/low: verified in 3704 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 48 runs, 12 receipts
missing: exit 1
verify-quint: FAILED: no receipt for pachinko_walk.pass-10of10
foreign: exit 1
verify-quint: FAILED: pachinko_walk.pass-11of10 is not a part of ai_tmp/qm18/verify/low
...
Validated 57 pages and 58 canonical topics.
bg-validate-agents
Validated AGENTS.md, 2 adapters, and 14 skills.
bg-project-check run
...
Lint GitHub Actions workflow files.......................................Passed
...
==> just check-clean
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
```

Per-part rehearsal canary and completion lines from `ai_tmp/qm18/verify/pachinko_walk.*.log` (`ba756373eacab3968a4a1366be9f6228a24a36fd`):

```text
verify-quint: pachinko_walk: Canary violated (66 s, port 33419)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-1of10 done in 231 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (76 s, port 39963)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-2of10 done in 255 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (72 s, port 58833)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-3of10 done in 221 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (73 s, port 45643)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-4of10 done in 268 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (72 s, port 53073)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-5of10 done in 235 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (72 s, port 35911)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-6of10 done in 230 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (74 s, port 37599)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-7of10 done in 170 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (69 s, port 43255)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-8of10 done in 155 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (71 s, port 47685)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-9of10 done in 240 s: 2 runs; a receipt, not a verdict
verify-quint: pachinko_walk: Canary violated (72 s, port 39733)
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.pass-10of10 done in 239 s: 2 runs; a receipt, not a verdict
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.witnesses done in 424 s: 10 runs; a receipt, not a verdict
verify-quint: ai_tmp/qm18/verify/low: part pachinko_walk.mutants-1of1 done in 1036 s: 18 runs; a receipt, not a verdict
```

`git status --short` after the run printed nothing. Final `just check` on the record commit is reported in PR #84's description.

## Open points

- **The series base.** The maintainer names it at step 1. It must hold QM16 and QM17,
  and so QM14 and QM15.
- **Branch protection.** The pages say protection names `check` alone; the live setting
  was not read for this ticket. Step 1 reads it. QM03's ruling 17 left the protection
  as it is: it does not require a branch to be up to date, so a merge result can differ
  from the tree the jobs ran on. That limit stays.
- **The five minutes.** Decision 0022 records five minutes for the recipe's step in CI
  as QM03's landing criterion; QM04 ran over it and left it unruled. Recommended: it is
  retired, and point 6's line per job is the one rule. The maintainer rules, and the
  decision's sentence follows.
- **The red CI runs.** Point 7 asks for two throwaway commits and four pushes in all.
  Without them claims A, B and C rest on GitHub's pages and on the local twins.
- **Re-running a leg.** Claim E is read and not run, unless a leg fails by chance. What
  the join sees after "Re-run failed jobs" is then known from a page alone.
- **The matrix and the counts are two files.** A ticket that changes a count and not
  the matrix learns it from a red CI run: this ticket's Verification compares the two,
  and nothing in `just check` does. A gate that reads the workflow would say so
  sooner. Not proposed here. Nobody is assigned.
- **`tickets/CONVENTIONS.md` §10.** It names the gate jobs wave 2 added to `needs` and
  has no line for `quint`, which QM03 added. Recommended: no line for `quint-part`
  either, since `docs/reference/quality-gates.md` owns the list of jobs. The maintainer
  confirms at the Stop.
- **The `documents` job's comment.** `.github/workflows/ci.yml` lines 124 to 127 say
  that job is the only one of the workflow that runs a Quint gate, and that no cache
  holds the install. QM03 handed the sentence back as stale. After this ticket the
  legs and the join install the CLI too. It is not among this ticket's lines unless
  the maintainer says so at the Stop.
- **Setup on every leg.** Each leg and the join run the composite setup action, 24 s
  to 96 s measured, most of it for a Rust toolchain these jobs never use. A lighter
  setup or a cache for the Quint installs would cut it. Outside this ticket.
- **A second instance.** QM21's `pachinko_joined` and QM09's `pachinko_zero_ttl` each
  add their own pass shards and witnesses part to the matrix, and a mutants part once a
  patch names the instance, which for `pachinko_joined` is QM22's. Whether two
  instances share legs is theirs to propose.
