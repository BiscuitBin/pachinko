---
id: QM19
title: "Size QM05's shards from measured times, and rebase QM05 onto the sharded recipe"
status: closed
depends_on: [QM18, QM05]
parallel_with: []
branch: ticket/qm19-shard-qm05-and-rebase
estimated_size: M
---

# QM19: Size QM05's shards from measured times, and rebase QM05 onto the sharded recipe

## Context

**Closed (2026-12-08), not built.** QM05 merged without it, so there is no branch to
rebase, and QM18 sizes the shards itself, from times measured on T45's model. The edits to
QM06 to QM13 that this ticket planned are not made: each of those tickets reads the recipe
at its own base, and QM10 and QM13 carry a note on what the split asks of them.

QM05 is landed on its branch and not merged. It is open as pull request 65, head
`ticket/qm05-pull-and-held-set`, base `ticket/qm04-publish`, stacked on pull request 61
(QM04): commit `5aba6f6` is the work, and `f0e049d` and `8ce53e2` are the record. At
`5aba6f6` the recipe verified 1 instance, 40 properties, 12 witnesses and 19 mutants in
33 runs in 1172 s on one arm64 Mac, 696 s of it the pass (QM05's hand-back,
"Verification"). That recipe is one process, and CI's `quint` job ran it as one job
with `timeout-minutes: 20`. QM05's hand-back estimates that job at about 23 min 35 s to
about 40 min 30 s ("Claims", 12): an estimate, and over the timeout either way.

On 2026-12-03 the maintainer ruled the lever: "Shard across CI jobs". The recipe is
split across CI jobs, the pass by property with nothing left out, and QM05 does not
merge before it (QM05's hand-back, "Design rulings", answer 1). The maintainer's note of
the same day applies here too: "make sure, that we are not losing fidelity or safety"
and "where we are not violating our intent, missing our goals, faster is generally
better" (the same section, answer 2).

QM14 to QM18 built the split, on the series base, on the base's model of 28 properties,
9 witnesses and 10 mutants:

- **QM14**: a server that could not bind is reported as `did not start`. It happened
  twice in QM05's work, the second time in the pass's own run during Verification at
  `5aba6f6` (QM05's hand-back, "Departures", 17).
- **QM15**: the pass runs as shards the helper cuts by position. The property at
  position `j` of the list the helper writes, counting from 1, goes to shard
  `((j - 1) mod N) + 1`, and `N` is `<module> pass-shards=<n>` in `quint/verify.txt`. A
  partition guard refuses a cut that drops, repeats or adds a name.
- **QM16**: parts, receipts and the join. A part is `<instance>.pass-<k>of<N>`, with
  the whole canary before the pass over shard `k`, or `<instance>.witnesses`, or
  `<instance>.mutants-1of1`, the mutants of an instance as one part.
  `just verify-quint-part <part> <receipts> [dir]` runs one part and writes a receipt,
  and `just verify-quint-join <receipts> [dir]` prints the green line only if the
  receipts hold every run the model needs exactly once.
- **QM17**: the mutants' one part in shards, `<instance>.mutants-<k>of<M>`, cut the
  same way from the sorted slugs, by `<module> mutant-shards=<n>`.
- **QM18**: CI runs one part per job. The matrix job `quint-part` lists the parts in
  `.github/workflows/ci.yml`, one entry each; `quint` is the join; `check` needs both;
  and QM03's line is read per job: each job inside 15 of its 20 minutes.

Those names are the recommended answers of QM15 to QM18. Where the maintainer ruled
otherwise, the ticket's hand-back says so under "Design rulings", and this ticket reads
the name there (step 1).

None of that is on QM05's branch, and none of it was sized for QM05's model. This is
what was measured on QM05's model before this ticket, each on QM05's builder's machine,
by hand, on port 8822, one run at a time unless it says otherwise:

| What | Figure | Kind, and where it is recorded |
| --- | --- | --- |
| The pass at 6 steps cut four ways by the rule, each shard alone | 136 s, 156 s, 156 s and 355 s, exit 0 each | measured on 2026-12-03, on a draft of the model; QM05's hand-back, "Design rulings" |
| The fourth shard, which holds the properties at positions 4, 8 and so on to 40 | `HeldCopiesAgree`, `OnePocketPerKey`, `OutstandingOnlyWhileLeased`, `RecordPositionsBelowNext`, `effect_PublishNewKey`, `effect_PullClaimsFrontPocket`, `effect_RequeueUnsettledRecord`, `AnsweredStepIsByJoinedParty`, `ShedVersionIsQueued`, `HeldSetStableUntilLeaseEnds` | the names measured on 2026-12-03 by QM05's builder; the positions read in `quint/pachinko.qnt` at `8ce53e2` for this ticket, by source order, not through the helper |
| The same shard again, on the model as step 6 of QM05 ran it | 349 s | measured on 2026-12-03, three reviewer processes beside it; QM05's hand-back, "Design rulings" |
| `HeldSetStableUntilLeaseEnds` alone at 6 steps | 142 s and 138 s | measured on 2026-12-03, on a draft; QM05's hand-back, "Design rulings", item 14 |
| The canary | 16 s | measured, in the recipe at `5aba6f6`; QM05's hand-back, "Verification" |
| The nineteen mutants, each in the recipe at `5aba6f6` | 263 s together; by the rule on the sorted slugs, 145 s and 118 s in two shards | the nineteen `caught by` lines are measured (QM05's hand-back, "Verification"); the sums and the cut were made for this ticket and no shard was run on its own |
| The twelve witnesses, each in the recipe at `5aba6f6` | 131 s together | the twelve `reached` lines are measured (QM05's hand-back, "Verification"); the sum was made for this ticket and the part was not run on its own |
| Alone at 7 steps, one step past the bound | `ExclusivePocket` 159 s, `OneVisitPerKeyPerLease` 192 s, `effect_ReleaseRequeuesPocket` 393 s, `OldestFirst` 479 s, `HeldSetStableUntilLeaseEnds` 2126 s | measured on 2026-12-03; QM05's hand-back, "Coverage later tickets add". They say which properties are dear, not what a shard costs at 6 |
| CI against that machine | the pass 1.3 and 2.5 times; checkout, setup and installs 29 s and 102 s | measured as two CI runs of QM04's tree; QM04's hand-back, "In CI" |

By QM18's table (its "Design proposed in this ticket", "Timeouts and head-room", an
estimate), four pass shards by count do not leave QM05's model the head-room: the
355 s shard with its canary is at the line at 2.1 times and over it at 2.5. Which count
does was not measured. This ticket measures it.

What comes after this ticket, and is not built here: QM20 to QM22, the seeded start,
which depend on this ticket; and QM06, which cannot land before the recipe fits its
job and which the maintainer ruled, on 2026-12-03, lands after QM22: its `depends_on`
is `[QM05, QM22]`, which holds this ticket through QM20 and QM21 (point 5).

Read these:

- `.scratch/quint-model/README.md`: rulings 2 and 4; "Claims the tickets check", row
  12; shared rules 5, 6, 10, 11, 12 and 13; the index and "Dependencies".
- `.scratch/quint-model/QM05-pull-and-held-set.md`: Verification as the ticket has it;
  in the hand-back, "Claims", 12, "Design rulings", "Departures", 15, 17 and 20,
  "Verification" with the script it quotes whole, and Open points.
- `.scratch/quint-model/QM15-pass-shards.md`, `QM16-parts-receipts-join.md`,
  `QM17-mutant-shards.md` and `QM18-ci-one-job-per-part.md`: each one's "Design proposed
  in this ticket" and, in its hand-back, "Design rulings", "Departures" and
  "Verification"; QM18's "In CI".
- `.scratch/quint-model/QM06-ack-nack-renew-lease-end.md` to
  `QM13-inductive-exclusivity.md`, where each names the pass line, the run count or the
  `quint` job's time (step 2 lists them).
- `scripts/verify-quint.sh`, its header, and `scripts/verify-quint-model.py`, its
  docstring; `quint/verify.txt`; `.github/workflows/ci.yml`, the jobs `quint-part`,
  `quint` and `check`.
- `docs/decisions/0022-quint-model-of-the-queue.md`, "The recipe", on QM05's branch and
  on the series base.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

QM05's branch holds the sharded recipe and QM05's model together. `quint/verify.txt`
gives `pachinko_walk` a `pass-shards` and a `mutant-shards` sized from times measured on
that model, and the matrix list in `.github/workflows/ci.yml` names exactly the parts
those counts give. `just verify-quint` verifies the 40 properties, the 12 witnesses and
the 19 mutants, nothing left out, in `32 + N` runs with 1 receipt, where `N` is the
pass's count. On pull request 65 one CI run is recorded in which every leg of
`quint-part` and the join finish inside 15 of their 20 minutes and `check` is green.
That is the run that shows claim 12 for QM05, and from it QM05 is mergeable.

QM05's hand-back gains a dated section that says what changed: the merge, the counts,
the run count, the lines of its Verification that match other text now, and the CI run.
The tickets QM06 to QM13 read the sharded recipe wherever they name the pass line, the
run count or the job's time.

What a reader can run at the end to see it: Verification below, which runs QM05's own
Verification in its corrected form, checks the matrix against the counts, and runs
every entry of the matrix as its leg runs it and then the join; and the CI run on pull
request 65, by its URL in the hand-back.

### Owns

| Kind | Names |
| --- | --- |
| Rules | none |
| Invariants | none |
| Guarantees | none |
| Partial or extended, not counted | none. The model and every patch stay as QM05 landed them; this ticket sets two counts and one list |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** in step 4,
with checkpoint 1's findings and step 2's timings in hand, and the hand-back records the
ruling. After that the builder does not reopen them. Each point gives the recommended
answer, the alternative, and what each gives up. The rulings of QM03 and of QM14 to
QM18 stand.

1. **The order with QM05, and where the commits land.** QM05 is `done` on its branch,
   so it does not rebase itself: this ticket depends on QM18 and on QM05 and does the
   work. The README has a worktree start from the series base once every ticket in
   `depends_on` has merged there. QM05 cannot merge there before this ticket, by the
   ruling, so this ticket starts from QM05's branch instead, and the title's "rebase"
   names the aim, QM05 on the sharded recipe, and not the Git command. Recommended:
   - *The worktree starts at QM05's head.* This ticket's branch,
     `ticket/qm19-shard-qm05-and-rebase`, is cut from the head of pull request 65, and
     the series base, which holds QM14 to QM18, is merged into it.
   - *A merge, not a rebase.* QM05's hand-back heads its evidence with `5aba6f6` and
     its record is `f0e049d` and `8ce53e2`. A rebase would give each a new id, so the
     committed quotes would name commits no branch holds, and it would need a forced
     push to a branch under an open pull request. A merge keeps the ids and pushes as a
     fast-forward. It gives up a linear history.
   - *The push goes to QM05's branch.* When the work is verified, this branch's head is
     pushed to `ticket/qm05-pull-and-held-set` as a fast-forward, so pull request 65
     gains these commits and its CI runs on them. No second pull request is opened. If
     the pull request's base is not the series base by then, moving it is an edit of
     the pull request. Each of those is separately authorised. The base is moved
     first and the push follows it. `ci.yml` runs on a bare `pull_request` (lines 3
     to 9), which by GitHub's default starts a run when a pull request is opened,
     reopened or pushed to and not when its base is edited (claim R). A push made
     first would be tested against the old base, and the edit after it would start
     no run.
   - *The model does not move.* The series base has not changed `quint/pachinko.qnt` or
     a patch since QM04, so the merged tree holds QM05's model and its nineteen patches
     byte for byte (claim M), and shared rule 11 has nothing to re-cut.
   - *What the merge has to resolve* is words: decision 0022's "The recipe", which
     QM05 and QM15 to QM18 each edited, and the README's index. That is inferred from
     the tickets' Files touched and was not run; step 1 lists the conflicts.

   *Alternative: a pull request of this ticket's own*, stacked on 65. The sizing is
   then reviewed apart. It gives up a pull request 65 that can pass `check`: its
   `quint` job would stay over its time, and it would merge red or be closed.
   *Alternative: rebase QM05's branch onto the series base.* A linear history; it
   gives up the commit ids QM05's record quotes, and needs the forced push.
   *Alternative: build the split inside QM05.* Ruled out on 2026-12-03, and QM05's
   Non-goal on the script stands.
2. **Who sizes QM05's shards, and how.** This ticket does, on QM05's model. The builders
   of QM15 to QM18 had the base's model only, and the one cut measured on QM05's model
   is the four-way one. Recommended:
   - *The pass is timed by hand, cut by the rule.* The helper's list of the 40
     properties is cut at each candidate count by QM15's rule ("The cut"), and each
     shard is run alone at 6 steps on port 8822, one run at a time, with nothing else
     heavy on the machine. A run counts when it exits 0 with `[ok] No violation found`
     and its `State 0: Checking <s> state invariants` line carries the shard's size.
     The canary is timed once the same way.
   - *The four-way cut first.* It is the control that the method and the machine give
     figures of the kind QM05's builder measured: the fourth shard is the heavy one
     (claim N).
   - *The estimate of a leg* is its shard's seconds plus the canary's, times 2.5, plus
     102 s: the pass's ratio in the slower of the two CI runs on record, and the longest
     checkout, setup and installs measured. A count leaves the head-room when every
     leg's estimate is at most 900 s, which is a shard and its canary of at most 319 s
     here. The 355 s shard with a 16 s canary is 371 s, so four does not.
   - *The counts tried* are five to ten, in ascending order, and the first that leaves
     the head-room is proposed. More shards do not always make the heaviest lighter:
     the rule sends positions 8, 16, 24, 32 and 40 to one shard at eight, five of the
     heavy shard's ten. Each count costs about one pass and a little more: four shards
     one after another took 803 s against 735 s for the pass whole (measured on
     2026-12-03 by QM05's builder, on a draft).
   - *The mutants and the witnesses* are not timed by hand. Two mutant shards are
     estimated at 145 s and 118 s (Context), 7.7 minutes in CI for the heavier by the
     same sum, and the twelve witnesses at 131 s, 7.2 minutes. `mutant-shards` stays at
     the base's 2 unless Verification's own seconds say otherwise. The witnesses are
     one part and cannot be cut.
   - *Then the recipe, then CI.* For the count chosen, Verification runs every part
     through the recipe and prints its seconds, and one CI run of the legs is the
     measure that counts. The local estimate only chooses what to push. One CI run is
     one run: the two on record, of one tree, took 342 s and 600 s.

   It gives up: an hour or more of runs before any file changes, and a count that is
   the smallest that fits, with no room kept for QM06. *Alternative: a larger count
   than the first that fits*, for room. Each further shard is one more job, with its
   setup (24 s to 96 s measured in CI) and its canary. QM06 re-times the legs when it
   adds its properties, and may raise the count itself (point 5).
   *Alternative: time the candidates through the recipe*, each part of a scratch copy
   of `quint/` whose `verify.txt` holds the candidate count. It times what a leg runs,
   canary included, on ports of its own. It gives up figures of the same kind as the
   four on record, and the merged recipe before the Stop: the parts exist only once
   the series base is merged. *Alternative: balance by cost*, a tracked file of
   weights. QM15 leaves it to a later ticket, for when a larger count stops helping
   ("Balance by count, not by cost").
3. **If no count leaves the head-room.** Stop and ask, with the table of every cut
   timed. The builder never shrinks a domain, lowers the bound, drops an instance, a
   property, a witness or a mutant, moves a run off the pull request, or raises a
   timeout (shared rule 5; QM18's reading of QM03's rule per job). The same holds if
   the CI run puts a leg or the join over 15 minutes when the estimate did not: stop,
   with the run's figures, and propose the next count; a new count is a new commit, a
   new Verification and a new push, each authorised again. By the one figure on record a
   count should exist: the dearest property known, alone, is 142 s, and with the canary
   that is 8.3 minutes by the estimate (inferred; claim P). What a large count costs in
   jobs waiting for a runner was not read (Open points).
4. **`--apalache-config`.** Recommended: not taken, here or in QM15 to QM18. The recipe
   passes no `--apalache-config`, as QM03's point 4 fixed. The two settings that
   ruling 8 of 2026-12-03 allowed to be timed were timed, once each, by hand on port
   8822, on the heavy shard at 6 steps (QM05's hand-back, "Design rulings", ruling 8):

   | Setting | Result |
   | --- | --- |
   | none | exit 0, 349 s |
   | `checker.smt-encoding: arrays` | exit 1 after 12 s, `error: assertion failed` at state 0 |
   | `rewriter.shortCircuit: true` | exit 0, 327 s |

   The first cannot be used on this model. The second is 22 s in 349 s, one run each
   and not like for like, since reviewer processes ran beside the first run: no gain
   that can be told from noise. By the ruling a figure counts only after the canary is
   violated and the mutants are still reported under the same file, and that was not
   run, since neither figure was worth it. A config file is also a surface the recipe
   does not check: `no-deadlock`, `timeout-smt`, `discard-disabled`,
   `search.invariantFilter` and `search.transitionFilter` pass through it, and by their
   names some could make a pass check less than it names while `Canary` is still
   violated (read in Apalache's bytecode on 2026-12-03 for QM05's Neon review; what
   they do was not read). *Alternative: take a setting here.* It would be a tracked
   file whose every key the recipe checks against a list it carries, with the canary,
   every witness and every mutant shown under the same file. It gives up this ticket's
   size and one more thing a green run rests on, for a gain nobody has measured.
5. **The sentences of QM05 to QM13.** The recipe's lines changed under tickets written
   before the split. QM15 and QM17 list what a `todo` ticket says of the pass line, the
   run count, the mutants' order and their one process, edit none of it, and leave to
   the maintainer which ticket edits them once (their Open points, "Sentences in later
   tickets"). This ticket is the last to change a count, so it is proposed here.
   Recommended:
   - *QM05 is `done`, and its text stays.* Its Verification and its hand-back are a
     record of the recipe as it was. This ticket adds one dated section at the foot of
     its hand-back notes, "After the sharded recipe (QM19)", and a dated line under
     its Open point "CI time is open until the sharding ticket lands". Nothing above
     either changes.
   - *QM06 to QM13 are `todo`, and are edited.* Each sentence, acceptance bullet and
     Verification line that names the pass line, the run count, the mutants' order or
     the `quint` job's time is replaced. "The whole recipe's wall time beside the
     `quint` job's `timeout-minutes`" becomes each part's seconds from the recipe's
     own lines, the estimate of point 2 for the heaviest leg, and, after the push,
     each job's duration in CI against 15 of its 20 minutes. The pass line and the
     last line are matched as the recipe prints them now (QM15 and QM16, "What the
     recipe prints"). The hand-back lists each edit.
   - *A later ticket may raise a count itself.* A count changes time and never
     membership (QM15, "Balance by count, not by cost"), so a ticket whose additions
     put a leg's estimate over the line
     raises `pass-shards` or `mutant-shards` and the matrix list together, re-times,
     and says so in its hand-back. It stops and asks only when no count leaves the
     head-room, as point 3 has it. Each of QM06 to QM13 that adds a property, a
     witness, a mutant or an instance gains `quint/verify.txt` and
     `.github/workflows/ci.yml` in its Files touched as `shared, own lines`, the
     matrix list alone.
   - *`depends_on`.* Ruled, and not proposed here. On 2026-12-03 the maintainer ruled
     "QM06 after QM22", and QM06's `depends_on` is `[QM05, QM22]` (the README,
     "Dependencies"). That holds this ticket through QM20 and QM21, so QM06 starts
     with a recipe that fits CI, with the joined start that its seven-step witness
     needs, since `pachinko_walk`'s six steps from the empty start do not reach it,
     and after QM22 has counted the model QM06 changes. This ticket edits none of
     it: not QM06's front matter, not the README's "Blocked by" cell and not its
     graph. It still lists and corrects QM06's stale sentences with the rest, as the
     bullets above have it. Step 2 reads all three on the series base, and a line
     that differs from the ruling is handed back. If QM21's Stop gives the line for
     a witness an instance does not reach to a follow-up ticket, QM06 waits for that
     ticket too, by that Stop's ruling. QM07 to QM13 reach it through QM06 and gain
     nothing.
   - *A check a later ticket adds runs in a job `check` needs.* Two `todo` tickets
     put a new check inside the whole runner, and were written when CI ran it whole.
     QM10 makes `just quint-traces diff` the last step of `scripts/verify-quint.sh`,
     after every instance, witness and mutant (its "Design proposed"). QM13 puts its
     inductive run inside `just verify-quint` and means it never to leave the
     required job. Since QM18, CI runs the parts and the join and never the whole
     runner, so either check, built as its ticket says, would fail a local
     `just verify-quint` and leave `check` green. Recommended: this ticket edits
     those sentences so that each of the two tickets says which job of the split
     makes its check, a part with a receipt the join requires or a step of `quint`,
     and asks for a red control that goes through `check`. Which of the two it is
     stays that ticket's own proposal, for its own Stop. *Alternative: hand both
     back* and let QM10 and QM13 find it at their step 1. It gives up tickets that
     say what the builder will find.

   *Alternative: leave the later tickets and let each correct itself at its step 1.*
   It saves this ticket the edits. It gives up tickets that say what the builder will
   find, and each would rediscover the same replacements.

## Claims this ticket checks

Row 12 is the README's. Lettered rows are this ticket's own, and take the letters after
those QM14 to QM18 use. Each is settled by a run or a read and quoted. An answer that
differs from the one stated is a design change: stop and bring it to the maintainer.
None of M to R was run when this ticket was written.

| # | Claim | Check |
| --- | --- | --- |
| 12 | Every job of the split finishes inside 15 of its 20 minutes on QM05's model | step 2: each leg's estimate; step 4: each part's seconds through the recipe; step 8: in CI, each job's duration with the run's URL |
| M | The series base has not changed `quint/pachinko.qnt` or a file under `quint/mutants/` since QM04, so the merged tree holds QM05's model and patches byte for byte | step 1: `git diff --stat` of the two paths between the merge base and the series base, which prints nothing, after the same command over `scripts/`, which prints; step 4 and Verification: `git diff --exit-code` between QM05's head and the merged tree |
| N | Cut four ways by the rule and timed by hand on this machine, the fourth shard is the heavy one, as QM05's builder measured (136 s, 156 s, 156 s and 355 s) | step 2 |
| O | The shards timed by hand in step 2 are the shards the recipe runs on the merged tree | step 4 and Verification: each `pass <k> of <N>: properties:` line of the recipe's roster names the names of step 2's shard file `k`, in order |
| P | Some count from five to ten leaves the head-room, since the dearest property known fits a leg alone (inferred from one property's two runs) | step 2: the table; step 8: the CI run |
| Q | The installed Git prints a merge's resolution with `git show --remerge-diff` | step 2: on any merge commit of the series base |
| R | A workflow whose `pull_request` trigger names no activity type runs when a pull request is opened, reopened or pushed to, and not when its base is edited | step 2: GitHub's page on the events that trigger workflows (network, authorised), quoted; step 8: the run's event, and the base its checkout merged into |

## Non-goals

- No change to how the recipe works. The report of a server that could not bind is
  QM14's. The cut, the partition guard and what a `pass-shards` line means are QM15's.
  The parts, the receipts, the join and the recipes `verify-quint-part` and
  `verify-quint-join` are QM16's. The mutants in shards and what a `mutant-shards` line
  means are QM17's. The CI jobs, their names, the artefacts, the timeouts and `check`'s
  `needs` are QM18's. This ticket changes two numbers in `quint/verify.txt` and the
  matrix list in `ci.yml`, and no script. A fault in any of the five that this work
  shows is handed back, not fixed here (shared rule 12).
- No seeded start and no second instance: QM20 to QM22.
- No change to what the model says: `quint/pachinko.qnt` and every patch under
  `quint/mutants/` stay as QM05 landed them, and no mutant is added. Whether one of
  QM05's four hand controls becomes a committed mutant now that the recipe is sharded
  is the maintainer's (QM05's Open points, "Four effects with no mutant").
- No domain is shrunk, no bound lowered, no instance, property, witness or mutant
  dropped, no run is moved off the pull request, and no `timeout-minutes` is raised
  (shared rule 5). The canary is not cut.
- No `--apalache-config`, `--backend` or `--random-transitions` (point 4), and no file
  of weights (point 2).
- No edit to QM05's ticket above the dated section, and none to a ticket that is
  `done`.
- No rebase of a pushed branch and no forced push. No pull request is merged, marked
  ready or closed.
- No change to `main`'s protection or to any repository setting.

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

`<id>` is `QM19`. Checkpoints:

- 1, in step 3: the plan, `ai_tmp/qm19/plan.md`, with step 2's timings, before any
  tracked file changes. The **Stop** for the ruling on "Design proposed" and on the
  counts follows it, in step 4.
- 2, in step 6: the merge's resolution and the diff after it, before the final commit
  and before any push.

## Files touched

Find each sentence with `rg` on the merged tree. A line number in this ticket is of
`8ce53e2`, QM05's head as this ticket was written, and only says where to look.

| Path | Class | Content |
| --- | --- | --- |
| `quint/verify.txt` | shared, own lines | the values of `pachinko_walk pass-shards=` and `pachinko_walk mutant-shards=`, and, in the comment QM15 and QM17 wrote above them, the date and the model they were sized on |
| `.github/workflows/ci.yml` | shared, own lines | the matrix list of `quint-part`, one entry for each part the counts give, in the recipe's order. Nothing else of the job |
| Any file the merge of the series base leaves in conflict | merge | resolved so that both sides' changes stand, and nothing else. Each is named in the plan and in the hand-back. Expected, by inference: `docs/decisions/0022-quint-model-of-the-queue.md` and `.scratch/quint-model/README.md` |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | in "The recipe": QM05's sentences that the job "is expected to overrun" and that the split is still to come, brought up to date with the counts, the parts' local seconds and the CI run. No sentence on what a green run shows |
| `docs/reference/quality-gates.md`, `docs/reference/configuration.md`, `docs/how-to/work-with-the-specs.md`, `docs/how-to/develop-locally.md` | shared, own lines | only a sentence that states the number of legs, a shard count or a green line's counts and that this change makes false; step 5 reads each and says so if none |
| `.scratch/quint-model/QM05-pull-and-held-set.md` | shared, own lines | the dated section "After the sharded recipe (QM19)" at the foot of the hand-back notes, and one dated line under the Open point "CI time is open until the sharding ticket lands". Nothing above either |
| `.scratch/quint-model/QM06-*.md` to `QM13-*.md` | shared, own lines | only in a ticket still `todo`: each sentence, acceptance bullet and Verification line that names the pass line, the run count or the `quint` job's time; in QM10 and QM13, the sentences that say where the trace diff and the inductive run are made, as point 5's last bullet has it; and `quint/verify.txt` and `.github/workflows/ci.yml` in Files touched, as point 5 says. Not QM06's `depends_on`, which is ruled and already `[QM05, QM22]`, and not the shared rules or the review deltas a ticket carries. Each edit is listed in the hand-back |
| `.scratch/quint-model/README.md` | shared, own lines | QM19's Status cell in the index. QM06's "Blocked by" cell and the dependency graph already hold the ruled edge and are not edited |
| `.scratch/quint-model/QM19-shard-qm05-and-rebase.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a run shows is needed, and the lines step 4's ruling replaces, each recorded under Departures |

## Steps

1. **Worktree and baseline.** Run `git fetch origin` (network, authorised). Read pull
   request 65 with one `gh pr view 65 --json state,headRefName,headRefOid,baseRefName`
   (network, authorised) and quote it: it must be open, with head
   `ticket/qm05-pull-and-held-set`. Create the worktree on
   `ticket/qm19-shard-qm05-and-rebase` from that head and record its full commit id as
   `qm05`. This departs from `tickets/CONVENTIONS.md` §11, "Worktrees and branches",
   which has a worktree created after every ticket it depends on has merged. By the
   maintainer's ruling of 2026-12-03 QM05 does not merge before the split, so the two
   tickets in `depends_on` are met in two ways: QM18 is merged in the series base,
   and QM05 supplies its head on the open pull request 65, through which this ticket
   lands. Do not wait for QM05 to merge. The head was `8ce53e2` when this ticket was
   written; if it differs, name each commit since. Record the series base's full
   commit id as `base`, and show that it holds QM18:
   `git merge-base --is-ancestor` of QM18's merge, quoted with its exit
   status. This ticket's file is on the series base and not on QM05's branch, so until
   step 4's merge read it, and the tickets QM14 to QM18, with
   `git show "$base":.scratch/quint-model/<file>`. Read the hand-backs of QM15 to QM18
   there, "Design rulings" and "Departures": where a ruling changed a part's name, a
   recipe's arguments, a line the recipe prints or a count this ticket states, the
   plan lists the replacement. Run `just initialize` (network, authorised). Run
   `just check` on the untouched worktree and quote its last line, headed by the
   commit. The recipe's baseline is QM05's hand-back, "Verification": 33 runs in
   1172 s at `5aba6f6`. It is not run again: the merged tree's first run is step 4's.
   Settle claim M. List what the merge will leave in conflict, without touching the
   worktree: `git merge-tree --write-tree --name-only HEAD "$base"`, quoted with its
   exit status, and `git status --short` empty after it.
2. **Read, probe and plan.** No tracked file changes in this step. Work in
   `ai_tmp/qm19/`. One `verify` at a time, and none while another worktree runs one by
   hand (shared rule 10).
   - *The list.* Parse the model and have the helper list it, both offline:

     ```sh
     just quint parse --out=ai_tmp/qm19/model.json quint/pachinko.qnt
     python -I -B scripts/verify-quint-model.py lists \
       ai_tmp/qm19/model.json ai_tmp/qm19/lists.txt
     ```

     The `property` lines, in order, are the list; there must be 40.
   - *A cut.* For a count `N`, shard `k` is the lines of the list whose number `j`
     has `(j - 1) mod N = k - 1`, one name a line, in the file
     `ai_tmp/qm19/cuts/<N>/<k>`. The cutter itself is on the series base and not yet in
     this worktree, so the cut is made by the rule, and step 4 compares it with the
     recipe's.
   - *A run.* Show port 8822 free, with the probe and its positive control from QM05's
     Verification, then run the shard and time it:

     ```sh
     FORCE_COLOR=0 just quint verify quint/pachinko.qnt --main=pachinko_walk \
       --init=init --step=step --max-steps=6 --verbosity=4 \
       --invariants $(cat "$shard")
     ```

     The model goes first, since `--invariants` takes every word after it. Keep the
     log. A run counts when it exits 0, its log holds `[ok] No violation found`, its
     `State 0: Checking <s> state invariants` line has the file's count of names, and
     it holds the four launch lines for `localhost:8822` once each and no
     `Connecting with existing Apalache server`. The canary is the same command with
     all 40 names and `Canary`: it must exit 1 with the cross-mark line for `Canary`
     alone.
   - *The order.* The canary; the four-way cut (claim N); then five, six and so on to
     ten, stopping at the first count whose every shard, with the canary, is at most
     319 s. Write each cut's row as it ends: the count, each shard's size, exit status
     and seconds, the heaviest with the canary, and its estimate in CI.
   - *The later tickets.* List, with
     `rg -n 'properties hold|[0-9]+ runs|verified in|timeout-minutes|15 of|quint. job'`
     over QM06 to QM13, every sentence point 5 replaces, with its replacement. List
     as well, with `rg -n 'verify-quint\.sh|just verify-quint|required job'` over the
     same files, every sentence that puts a new check inside the whole runner, with
     the job of the split that would make it (point 5's last bullet). Quote, from
     the series base with `git show "$base":<file>`, QM06's `depends_on` line, the
     README's "Blocked by" cell for QM06 and the graph's line that ends in QM06: the
     first is `[QM05, QM22]`, and the other two put QM06 after QM05 and QM22.
   - *The pull request's trigger.* Settle claim R by reading GitHub's page and quoting
     it (network, authorised), beside lines 3 to 9 of `.github/workflows/ci.yml`.
   - *QM05's Verification.* Copy the script QM05's hand-back quotes whole under
     "Verification" to `ai_tmp/qm19/qm05-verification.sh`. Mark each line that the
     sharded recipe changes with a comment `CHANGED BY QM19` and write its
     replacement: at least the pass line, which becomes one line a shard and the
     join's line, and the last line, whose run count becomes `32 + N` with `1 receipt`.
   - Write `ai_tmp/qm19/plan.md`: the table of cuts; the proposed `pass-shards` and
     `mutant-shards` with each leg's estimate; the matrix list they give; each file
     the merge leaves in conflict and how it is resolved; the changed lines of QM05's
     Verification; the outline of QM05's dated section; and the edits to QM06 to QM13
     and to the README.
3. **Adversarial review** (checkpoint 1: conformance and breakage, per
   `tickets/CONVENTIONS.md` §14, over `ai_tmp/qm19/plan.md` with step 2's logs).
   Questions:
   - Is each shard that was timed the shard the rule gives, and did every timed run
     check as many state invariants as its shard has names?
   - Does the proposed count leave every leg's estimate inside 15 minutes, and is the
     estimate's arithmetic right?
   - Does anything in the plan shrink a domain, lower the bound, drop a property, a
     witness or a mutant, raise a timeout, or edit the model or a patch?
   - Does the resolution of each conflict keep both sides, or does it drop a sentence
     QM05 or QM15 to QM18 wrote?
   - Is any line of QM05's Verification weakened by its replacement: does the
     corrected script still fail if a property, a witness or a mutant is missing?
   - Is a figure in the plan given as measured that was estimated or inferred?
4. **Stop for the ruling, then the merge, red and green.** **Stop** and put "Design
   proposed" and the table of cuts to the maintainer, with the checkpoint's verdicts,
   and ask whether checkpoint 2's artefact may be the one step 6 names (Open points).
   Record the ruling on each of the five points and on the two counts. Where it
   changes a recommended answer, edit the sentences it changes here, and quote each
   under Departures. If no count from five to ten left the head-room, that is point
   3: the Stop asks, and nothing below runs until the maintainer answers. Then:
   - *The merge.* Merge `base` into the branch, resolve each conflict as the plan
     says, and commit the merge. Quote the two comparisons that open Verification:
     `git diff --exit-code` between `qm05` and `HEAD` over the model and the patches,
     which prints nothing, after the `--stat` of the same two commits over `scripts`,
     which prints. Run `just check` and quote its last line.
   - *Red.* Set the two counts in `quint/verify.txt` and leave `ci.yml` as the base
     has it. Run Verification's block "The matrix is the parts" and quote its failure:
     `cmp` exits 1, since the workflow still lists the base's parts.
   - *Green.* Write the matrix list. The count set is one step 2 timed, and its shard
     files are `ai_tmp/qm19/cuts/<N>/1` to `<N>`; a count ruled that was not timed is
     timed by hand first, as step 2 has it. Commit the two files: QM05's Verification
     ends with `just check` and a clean-tree test, so it cannot pass on uncommitted
     changes. With port 8822 shown free, run Verification whole on that commit and
     quote it, headed by the commit: QM05's Verification in its corrected form, the
     recipe's lines, the roster against step 2's shards (claim O), every entry of the
     matrix run as its leg runs it, and the join. If any part's seconds
     put its leg's estimate over 900 s, **stop**: the count is wrong, and point 3
     applies.
5. **Words.** Bring decision 0022's sentences up to date. Read each page in Files
   touched and edit a sentence only if this change makes it false. Write QM05's dated
   section: the merge's commit; the two counts and what they were sized from; the run
   count, 33 before and `32 + N` with 1 receipt now; each line of its Verification
   that changed, as it was and as it is; the corrected run's output, headed by its
   commit; and a place for the CI run. Edit QM06 to QM13 and the README as the plan
   lists. Run `just check-docs` and `just check-agents`.
6. **Adversarial review** (checkpoint 2: conformance and breakage, per
   `tickets/CONVENTIONS.md` §14, before the final commit). The artefact is the merge's
   resolution, `git show --remerge-diff` of the merge commit, with the diff from the
   merge commit to `HEAD` and the uncommitted changes; not `git diff "$base"...HEAD`,
   which holds all of QM05. That departs from the review deltas' "Brief", and stands
   only as step 4's Stop confirmed it. Questions:
   - Does the merged tree verify everything QM05 verified at `5aba6f6`: the same 40
     properties, 12 witnesses and 19 mutants, each mutant caught by the same property?
   - Is the matrix list exactly the parts the counts give, and can `check` be green
     with a part of QM05's model unrun?
   - Did the merge's resolution drop or change a sentence of either side, and is the
     model the same file byte for byte?
   - Does QM05's dated section say only what a quoted run shows, and is its earlier
     text untouched?
   - Does any edited sentence in QM06 to QM13 ask for less than the sentence it
     replaces? Does a check QM10 or QM13 adds still run in a job `check` needs?
   - Is each figure labelled measured, estimated or inferred, with where it was read?
7. **Commit, then stop for the push.** Commit the work. Run `git fetch origin`
   (network, authorised). If the series base or QM05's branch has moved, merge it,
   rerun `just check`, and show the diff of anything it changed under Files touched:
   checkpoint 2 did not see it, so ask whether it is reviewed. Rerun Verification and
   quote it, headed by the full commit id. **Stop**: claim 12 needs one CI run on pull
   request 65, against the series base. Read the pull request again with
   `gh pr view 65 --json baseRefName,baseRefOid,headRefOid` (network, authorised). If
   its base is not the series base, ask first for the edit that moves it, make the
   edit once it is authorised, and read the pull request again to show the base
   moved: the edit starts no run (claim R), so it comes before the push. Then show
   that the remote head of `ticket/qm05-pull-and-held-set` is an ancestor of this
   branch's head, with `git merge-base --is-ancestor` and its exit status, and ask
   for the push of this branch's head to that branch, a fast-forward and never
   forced. Each is separately authorised (`tickets/CONVENTIONS.md` §11, "Separately
   authorised actions"); ask for one at a time, in that order, and wait.
8. **The CI measurement.** After the run has ended, read it with
   `gh run view <id> --json jobs` and `gh run view <id> --log` (network, authorised).
   Record its URL, its event, the pull request's head and base as step 7 last read
   them, the commit a job checked out and the two it merged, from the checkout
   step's log, every job's conclusion and duration, the join's last line, and every
   leg and `quint` against 15 minutes, the longest named, beside its local seconds
   and its estimate. If the event is not `pull_request`, or the base the checkout
   merged into is not the series base, the run is not the one claim 12 asks for:
   **stop**. If any job of the split, a leg or the join, took more than 15 minutes,
   or a job failed for a reason the local runs did not show, **stop** and bring the
   figures to the maintainer, as point 3 says. A change after that is a new commit that
   checkpoint 2 did not see: show its diff and ask whether it is reviewed, then a new
   Verification and a new run, whose push is authorised again.
9. **Hand back.** Put the CI run into QM05's dated section. Set `status: done` here and
   in the README's index, write the hand-back notes, and commit the record. Then run
   `just check` once more, on the record's commit, and show its last line and an empty
   `git status --short`. If it fails, fix the notes, commit and run it again; never
   amend an earlier commit. **Stop** before any further push, the record's included,
   before marking the pull request ready and before a merge: each needs authorisation.

## Acceptance criteria

- The branch holds QM05's head and the series base: `git merge-base --is-ancestor` of
  each, quoted with its exit status. No commit of QM05's was rewritten.
- `quint/pachinko.qnt` and every file under `quint/mutants/` are as QM05 landed them,
  and the bound is 6: `git diff --exit-code` against `qm05`, quoted after its positive
  control.
- The table of cuts is in the hand-back: for each count timed, each shard's size, exit
  status and seconds, the canary's seconds, the heaviest leg and its estimate in CI,
  each figure labelled.
- `quint/verify.txt` holds the two counts as ruled, and the matrix list in `ci.yml`
  holds exactly the parts they give, in the recipe's order. Step 4's red is quoted: the
  comparison failed before the list was written.
- `just verify-quint` exits 0 on the committed tree. Its quoted output shows 1 instance,
  40 properties, 12 witnesses and 19 mutants; `Canary` violated once; one pass line for
  each of the `N` shards; the join's line for 40 properties in `N` pass runs; the
  twelve witnesses reached; each of the nineteen mutants caught by the property QM05's
  hand-back names; and the last line with `32 + N` runs and 1 receipt.
- QM05's Verification passes in its corrected form, quoted whole with its changed lines
  marked, and the two lines it matched before the split are shown to match nothing now.
- Every entry of the matrix, run as its leg runs it, exits 0 and writes one receipt,
  and the join over them exits 0 with `31 + 2N` runs and `N + 1 + M` receipts. Each
  part's seconds are quoted.
- One CI run on pull request 65 is recorded with its URL, its event, the head and the
  base it tested and the commit a job checked out: a `pull_request` run against the
  series base, every leg of `quint-part` and `quint` inside 15 of its 20 minutes, the
  longest named, and `check` green.
- No domain is shrunk, the bound is not lowered, no property, witness or mutant is
  dropped, and every `timeout-minutes` in `ci.yml` is as the series base has it. Quoted.
- QM05's ticket differs from `qm05` only by the dated section and the dated line under
  its Open point: its diff shows added lines alone.
- QM06's `depends_on` is `[QM05, QM22]`, as ruled on 2026-12-03, and the README's
  index and graph say the same, each quoted from step 2. The merged tree holds all
  three as the series base has them.
- QM10 and QM13 each say which job of the split makes the check it adds and that
  `check` needs that job, or the hand-back says those sentences were handed back as
  ruled. The hand-back lists every sentence edited in QM06 to QM13.
- Decision 0022 says what the counts are and that the job fits, with the figures, and
  `just check-docs` and `just check-agents` pass.
- Each claim, 12 and M to R, has its outcome recorded with what settled it, and each of
  the five design points its ruling.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` first on `PATH`, `qm05` set to the commit step 1 records, and
port 8822 free. `set -eu` stops it at the first command that fails. No other worktree
may verify by hand while it runs. `ai_tmp/qm19/qm05-verification.sh` is step 2's: the
script QM05's hand-back quotes, with the lines the sharded recipe changes replaced and
marked. The part names, the recipes' arguments and the lines matched are the
recommended answers of QM15 to QM18; where step 1's reads or step 4's ruling changed
one, the plan lists the replacement and Departures quotes it.

```sh
set -eu
git rev-parse HEAD
: "${qm05:?set qm05 to the commit step 1 records}"
status=$(git status --short)
test -z "$status"
out=ai_tmp/qm19/verify
r=$out/receipts
mkdir -p "$out"
rm -rf "${r:?}"
mkdir "$r"
ci=.github/workflows/ci.yml
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 40 properties, 12 witnesses, 19 mutants'
witnesses=12
mutants=19

# The branch holds QM05's head, and the model and the patches are QM05's.
git merge-base --is-ancestor "$qm05" HEAD
git diff --stat "$qm05" HEAD -- scripts | grep -F 'scripts/verify-quint.sh'
git diff --exit-code "$qm05" HEAD -- quint/pachinko.qnt quint/mutants
grep -Fx 'pachinko_walk max-steps=6' quint/verify.txt
test "$(ls quint/mutants | wc -l | tr -d ' ')" -eq "$mutants"

# The shard counts, read from quint/verify.txt. Each grep prints its line.
grep -E '^pachinko_walk pass-shards=[0-9]+$' quint/verify.txt
grep -E '^pachinko_walk mutant-shards=[0-9]+$' quint/verify.txt
n=$(sed -n 's/^pachinko_walk pass-shards=\([0-9][0-9]*\)$/\1/p' quint/verify.txt)
m=$(sed -n 's/^pachinko_walk mutant-shards=\([0-9][0-9]*\)$/\1/p' quint/verify.txt)
echo "pass-shards $n, mutant-shards $m"

# The matrix is the parts: every part the counts give, once, in the recipe's order.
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
grep -n 'timeout-minutes' "$ci"

# QM05's Verification, corrected: the whole recipe once, into ai_tmp/qm05/verify.log.
grep -c 'CHANGED BY QM19' ai_tmp/qm19/qm05-verification.sh
if steps=6 sh ai_tmp/qm19/qm05-verification.sh >| "$out/qm05-verification.out" 2>&1; then st=0; else st=$?; fi
echo "qm05-verification: exit $st"
test "$st" -eq 0
tail -n 1 "$out/qm05-verification.out" | grep -Fx 'verification: every line passed'

# The recipe's own lines, whole, in one process.
log=ai_tmp/qm05/verify.log
head -n 1 "$log" | grep -Fx "verify-quint: quint: $counts"
test "$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$log")" -eq 1
k=1
while test "$k" -le "$n"; do
    grep -E "^verify-quint: pachinko_walk: pass $k of $n: [0-9]+ properties hold for 6 steps $run\$" "$log"
    k=$((k + 1))
done
grep -Fx "verify-quint: pachinko_walk: 40 properties hold for 6 steps, in $n pass runs" "$log"
test "$(grep -Ec " reached $run\$" "$log")" -eq "$witnesses"
test "$(grep -Ec ": caught by [A-Za-z0-9_]+ $run\$" "$log")" -eq "$mutants"
whole=$((1 + n + witnesses + mutants))
test "$(grep -Ec ", port [0-9]+\)\$" "$log")" -eq "$whole"
tail -n 1 "$log" | grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, $whole runs, 1 receipt"
# The shards step 2 timed by hand are the shards the recipe ran (claim O).
k=1
while test "$k" -le "$n"; do
    names=$(tr '\n' ' ' < "ai_tmp/qm19/cuts/$n/$k" | sed 's/ $//')
    grep -c -Fx "verify-quint: pachinko_walk: pass $k of $n: properties: $names" "$log"
    k=$((k + 1))
done
if grep -F ', port 8822)' "$log"; then exit 1; else test "$?" -eq 1; fi
# The two lines QM05's Verification matched before the split match nothing now.
if grep -E "^verify-quint: pachinko_walk: 40 properties hold for 6 steps $run\$" "$log"; then exit 1; else test "$?" -eq 1; fi
if grep -E ', 33 runs$' "$log"; then exit 1; else test "$?" -eq 1; fi

# The rehearsal: each entry of the matrix as its leg runs it, then the join.
for p in $(cat "$out/parts.matrix"); do
    if just verify-quint-part "$p" "$r" >| "$out/$p.log" 2>&1; then st=0; else st=$?; fi
    echo "$p: exit $st"
    test "$st" -eq 0
    test -s "$r/$p.receipt"
    tail -n 1 "$out/$p.log" | grep -E "^verify-quint: quint: part $p done in [0-9]+ s: [0-9]+ runs; a receipt, not a verdict\$"
done
if just verify-quint-join "$r" >| "$out/join.log" 2>&1; then st=0; else st=$?; fi
echo "join: exit $st"
test "$st" -eq 0
legs=$((2 * n + witnesses + mutants))
receipts=$((n + 1 + m))
tail -n 1 "$out/join.log" | grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, $legs runs, $receipts receipts"

just check-docs
just check-agents
just check
status=$(git status --short)
test -z "$status"
```

`git diff --exit-code` prints nothing when the model and the patches are QM05's; the
line before it is its positive control, the same comparison over `scripts/`, which the
merge changed. `matrix_parts` reads the entries under `part:` of the `quint-part` job,
each whole, and `cmp` compares that list with the list the counts give, in order, so
an entry dropped, repeated, misspelt, out of order or commented out fails. It is
QM18's block, whose controls on doctored copies are QM18's, and step 4's red is its
failure on the base's list. Each
`if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and each
follows its positive control over the same log: the port lines counted just before,
the join's line for 40 properties, and the last line with its new run count. The
roster's lines are matched whole against the files step 2 timed, and each `grep -c`
prints 1 or fails on 0. QM05's
script prints `verification: every line passed` only after its own last check, its
`just check` included, so the `tail` shows it ran to its end; `grep -c` on the marker
shows the copy is the corrected one and fails on a count of 0. Each part's last line is
printed with its seconds, which are the local figures the hand-back sets beside the CI
run's. What this script does not hold: step 2's timings by hand, step 4's red and the
CI run of step 8, each quoted in the hand-back. It reaches no network.

## Hand-back notes

### Base and branch

### Baseline

### Claims

### The cuts timed

### Design rulings

### Checkpoint 1

### Checkpoint 2

### The merge

### Time budget

### In CI

### Sentences edited in QM06 to QM13

### Departures

### Handed back

### Verification

## Open points

- **The series base, and pull request 61.** The maintainer names the base at step 1.
  It must hold QM18, and so QM04. Pull request 65 was opened against
  `ticket/qm04-publish`; whether its base has moved to the series base by the time
  this ticket runs was not read. Step 1 reads it, and step 7 reads it again and asks
  before changing it, ahead of the push.
- **Checkpoint 2's artefact.** The review deltas give a diff checkpoint
  `git diff "$base"...HEAD`. Here `base` is the series base and the branch holds all
  of QM05, which was reviewed in QM05, so that diff is QM05's work again and hides
  this ticket's. Recommended: the merge's resolution and the diff from the merge
  commit to `HEAD`, as step 6 has it. The maintainer confirms at step 4's Stop, and
  the hand-back records it under Departures.
- **The title says "rebase".** Point 1 recommends a merge, for the commit ids QM05's
  record quotes. If the maintainer rules a rebase, QM05's dated section also maps each
  old id to its new one, and the push is forced, which is authorised on its own.
- **One CI run.** The acceptance is one run with every job inside 15 minutes. Two runs
  of one tree took 342 s and 600 s at QM04, so a second run of the same legs could
  cross the line. The hand-back gives the margin of the one run and the estimate at
  2.5 times beside it. Whether one run is enough is the maintainer's.
- **Room for QM06.** The count proposed is the smallest that fits. QM06 adds nine
  rules' effects and more, and will re-time. Recommended: no room is kept here, and
  QM06 raises the count if it must (point 5). The maintainer may rule a larger count
  at the Stop.
- **How many legs is too many.** Each leg is a job with a setup and a canary. How many
  jobs of this repository run at once, and what waiting costs past that, was not read.
  It matters only if the count ruled is large.
- **Local time.** A whole `just verify-quint` in shards takes longer on one machine
  than the pass whole did: 803 s against 735 s for four shards (measured on 2026-12-03
  by QM05's builder), and more at a larger count. Nothing here shortens the local
  run. Nobody is assigned.
- **The estimate's two ratios.** 2.5 times and 102 s come from two CI runs of QM04's
  tree. The CI run of step 8 is the first of QM05's model in parts; the hand-back
  says what its ratio was, and a later ticket's estimate should use the worse of the
  two.
- **The T tickets.** T39 says it stops and asks if its instance "does not fit the
  verify job's timeout". The T tickets are outside this series' files. Their
  sentences on the job's time are handed back, not edited.
- **How many state invariants a property yields.** QM05's Neon review asked whether
  `HeldSetStableUntilLeaseEnds` is cheaper as two properties. Not this ticket's: no
  property is split, and QM03's ruling 14 stands. The maintainer's, with QM05.
