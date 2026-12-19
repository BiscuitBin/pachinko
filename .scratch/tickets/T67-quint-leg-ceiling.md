---
id: T67
title: "Keep every Quint CI leg under decision 0022's 20-minute ceiling without a hand check"
status: done
depends_on: [T56]
parallel_with: []
branch: ticket/t67-quint-leg-ceiling
estimated_size: M
---

# T67: Keep every Quint CI leg under decision 0022's 20-minute ceiling without a hand check

## Context

Drafted by T48 on 2026-12-11 at the maintainer's request (T48's Stop 2). Facts as of
`origin/quint-spec` at `6778e9b` plus T48's branch:

- Decision 0022 sets "a ceiling of under 20 minutes per job: a change that brings any job
  to 20 minutes or more stops and reports rather than lowering a bound, dropping a run or
  raising the limit". `.github/workflows/ci.yml`'s `quint-part` job has
  `timeout-minutes: 30`, "ruled on 2026-12-08, with each finishing under 20".
- Nothing enforces the 20 minutes. A leg of 20 to 30 minutes is green, and only a leg
  past 30 is cancelled, which turns `check` red with no finding.
- The cut is by position. `scripts/verify-quint-model.py`'s `cut` deals property `j` to
  shard `((j - 1) mod n) + 1`, and decision 0022 keeps it that way "so nobody lists a
  shard by hand". A change that inserts a property moves every later property's shard.
- What happened:
  - T48 added four properties. At 10 shards, four of the dearest properties landed in
    `pass-5of10`.
  - The `workflow_dispatch` run `48870564840` at T48's `23c0935` took 1663 s for that leg:
    88 s of setup and 1558 s of `just verify-quint-part`. All ten pass legs together took
    only 17% longer than at the base.
  - The run was green. T48 found the overrun only because its ticket measured the leg.
  - T48's hand-back notes hold every leg's time, and each of the 43 properties' times
    alone on one Mac at `23c0935`, from 40 to 291 s ("STOP 2 rulings").
  - The maintainer ruled `pass-shards=16`. After T46 added a property and widened the
    step, a 16-shard leg took 1228 s (20.5 minutes) on run `48904092337`, and the
    maintainer ruled to re-time every property and re-shard. T48's manager, an agent,
    picked `pass-shards=22` from those times: 397 s for the slowest shard, against 374 s
    at 26 for four more legs ("STOP 3").
- The base was already close. On run `48709424095` (`docs/t53-after-t50`), `pass-2of10`
  took 1048 s and `pass-3of10` 1038 s. T56 records #89's `pass-2of10` cancelled at 30
  minutes.
- Each receipt already records its part's `seconds`, and the join reads them:
  `scripts/verify-quint-model.py`, `write-receipt` and `join`.
- T56 (`todo`) changes the same jobs. It adds a `changes` job, gates the Quint jobs on
  it, and at its Stop 1 rules on "rebalance the shards by measured cost, or raise
  `pass-shards`". This ticket starts from what T56 merged and leaves the shard count to
  it.

## Goal

- A `quint-part` leg that reaches the ceiling cannot pass silently. Either the leg or the
  join fails, or it reports the finding where `check` reads it, as Stop 1 rules. The time
  that counts is the one decision 0022 means: the whole job, or the verify step plus a
  stated allowance for setup.
- A change that would move the slowest leg past the ceiling is caught in the pull request
  that makes it, not by a later measurement.
- Optional, if Stop 1 asks for it: the shards are balanced by measured cost, not by
  position, still without anyone listing a shard by hand.

## Non-goals

- No change to `timeout-minutes: 30`, `max-steps` or the model's domains without a
  ruling. Decision 0022 forbids each of them as a way to make a leg fit.
- No hand-listed shards.
- No change to what is checked. Every property, witness and mutant still runs once, and
  the join's checks stay as they are, apart from what Q3's ruling added: the `costs`
  digest, receipt version 2 and the check of the cost cut.
- No change to T56's change-set logic.

## Files touched

The builder confirms each path in step 0 against what T56 merged, and hands back any path
this list lacks.

| Path | Owner | Change |
| --- | --- | --- |
| `.github/workflows/ci.yml` | shared, own lines | The ceiling where Stop 1 puts it: a step timeout, a start-time step plus post-upload ceiling step (with `overwrite: true` on `upload-artifact`), or the join's input; plus a test step in `documents` if Stop 1 adds a new gate |
| `Justfile` | shared, own lines | Any new recipe the ceiling check or test gate runs, and updated `verify-quint*` comments |
| `quint/verify.txt` | shared, own lines, comments only | The comments on how pass and mutant shards are cut, which decision 0031 made false; no bound or shard count changes |
| `scripts/verify-quint-model.py` | shared, own lines | A tested elapsed-time ceiling subcommand (option (c)) or the join's single-part ceiling check (option (b)); cost-aware pass and mutant cuts under decision 0031 |
| `scripts/verify-quint.sh` | shared, own lines | Wire `quint/costs.txt`, cost-aware pass and mutant cuts, early digest hashing, rechecks and `join --costs` |
| `scripts/check-quint.sh` | shared, own lines | Run `scripts/tests/test_verify_quint*.py` under gate 21, if Stop 1 puts the helper tests in gate 21 before QM23 merges |
| `pyproject.toml` | shared, own lines, only if Stop 1 adds a new gate recipe | Add the new test recipe to `[tool.biscuit-games-tooling].recipes` |
| `quint/costs.txt` | new (renamed from `quint/property-costs.txt` on 2026-12-16) | Measured per-property and per-mutant cost table read by the helper under decision 0031 |
| `scripts/tests/test_verify_quint_ceiling.py` | new | Red, then green, tests for the ceiling (at the limit and over it refused, a second under it accepted, fail-closed edge cases, and `ci.yml` wiring), cost-aware pass and mutant cuts, receipt v2 and gate 21 discovery |
| `scripts/tests/test_verify_quint_model.py` | shared, own lines (QM23 merge; 2026-12-16 amendment) | Move QM23's fixtures to `verify-quint-receipt 2` with `costs` digest, give scratch models `costs.txt` (`property`/`mutant` rows), pass `cut --slugs --costs` and `join --costs`, update gate 21 guard tests for both required suites, and add the mid-run `costs.txt` recheck test |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | Dated notes: how the ceiling is enforced and how pass and mutant shards are cut by cost |
| `docs/decisions/0031-*.md`, `docs/decisions/README.md`, `docs/manifest.yml` | new / own lines | Decision 0031 (reserved by T48 for T67), which supersedes 0022's positional cut for pass shards and (amended 2026-12-16) mutant shards |
| `docs/reference/quality-gates.md`, `docs/reference/commands.md`, `docs/reference/configuration.md`, `docs/project/repository-map.md` | shared, own lines | The ceiling's row (`quint-part`'s `(finishing under twenty)` text), any new recipe or gate, the helper/cost-table descriptions, and the new test file in the map |
| `docs/how-to/develop-locally.md` | shared, own lines (T67-3; 2026-12-16 amendment) | What the join checks each receipt against |
| `docs/decisions/0028-ci-quint-exempt-paths.md` | shared, own lines (T67-3) | The matrix's leg count, dated to its ruling or dropped |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | Document `quint/costs.txt` upkeep for properties and mutants, scratch copies and cost-cut shards |
| `.agents/skills/fix-quality/SKILL.md`, `.agents/skills/spec-change/SKILL.md` | shared, own lines | Update the gate failure dispatch and `check-quint` description |
| `.scratch/quint-model/README.md` | shared, own lines (QM23 merge; 2026-12-16 amendment) | Update the receipt row (`verify-quint-receipt 2` with `costs`), the bounds/costs row (`quint/costs.txt`), and the QM15 and QM17 rows (cost-aware cuts under decision 0031) |
| `tickets/README.md` | shared, own lines | T67's Status cell |
| `tickets/T67-quint-leg-ceiling.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial reviews follow `CONVENTIONS.md` §14. Every CI run reaches the network and
shows on GitHub, so each push, pull request or `workflow_dispatch` is asked for by name
before it starts. Read-only `gh` calls are authorised by the steps that name them.

0. **The worktree and the baseline.** After T56 merges, create the branch from
   `origin/quint-spec` and run `just initialize` (network, authorised). Quote
   `just check`'s last line. Re-read Context against the base. A fact that moved is a
   Stop.
1. **Measure (read-only `gh`).**
   - For the last 20 or so CI runs into `quint-spec`, record each `quint-part` leg's
     whole-job time and its verify step's time, with `gh run view --json jobs`.
   - Record the `seconds` the receipts report, where the run kept its artefacts.
   - Make one table that sets the setup allowance against the verify time.
2. **Stop 1: where the ceiling lives, and the cut.** Put one row per option to the
   maintainer, with the recommendation first:
   - **Ceiling.**
     - A last step in each job (in `quint-part`, after the receipt upload) that checks the
       time since the job's first step (option 1C, ruled).
     - A step-level `timeout-minutes` on the verify step, set to 20 minus the measured
       setup.
     - The join refuses any receipt whose `seconds` reach the ceiling less the setup
       allowance (`seconds >= 1200 - allowance`: decision 0022 stops at 20 minutes or
       more).
     - A report in the job summary only. `check` reads job results alone, so this
       option meets neither the Goal nor the acceptance criterion unless Stop 1 also
       amends them.
   - **Cut.** Keep the positional cut, and stop and report when the ceiling trips. Or
     deal the shards by measured cost, from a cost table the helper reads, which needs
     decision 0031.
3. **Red, then green (`tdd` skill).** Write the tests for the ruled ceiling first. Then
   implement it, and update 0022 or write 0031, plus the reference pages.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses.
4. **Prove it in CI.** Ask for each run first.
   - A dispatch on the branch shows every leg green under the ceiling. Record each leg's
     whole-job time, the run's URL and its commit, and set the slowest leg beside the
     positional cut's `pass-17of22` in step 1 (637 s least, 814 s median, 1018 s largest
     over eleven runs). Under 637 s the slowest leg beat every one of those runs, and Q3's
     condition is met. At 637 s or more one run does not settle it, and the figures go to
     the maintainer, who rules whether the cut stays.
   - A negative control shows the ceiling fail. One throwaway commit lowers
     `LEG_CEILING_SECONDS` in `scripts/verify-quint-model.py` and
     `EXPECTED_CEILING_SECONDS` in `scripts/tests/test_verify_quint_ceiling.py` to the same
     value, between the fastest and slowest legs of the first dispatch and above 51 (a
     test needs 51 s to pass), so `documents` stays green. Record the URL, the commit,
     `documents` and every other gate job green, at least one leg failed at
     `Check job elapsed ceiling` with its `FAILED` line, `quint` skipped and `check`
     failed. Say in the hand-back that the commit was reverted.
5. **Close.** Set `status: done` here and in `tickets/README.md`, and write the hand-back
   notes. Before the closing review, fetch and merge `origin/quint-spec`, and run
   `just check`, plus `just verify-quint` unless `just quint-needed tree <C>` prints
   `verify-quint=false`, where `<C>` is the commit of the last quoted green local run
   ([decision 0028](../../docs/decisions/0028-ci-quint-exempt-paths.md)).

## Acceptance criteria

- Stop 1's ruling is quoted.
- In CI, a leg over the ceiling turns `check` red, or reports the finding where the
  ruling put it, and the negative control shows it.
- The helper's tests cover the ceiling on both sides of the limit and at the limit itself,
  which is refused.
- Decision 0022, and decision 0031 if ruled, say what the code does.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing.

## Verification

```bash
set -o pipefail
just check-docs; echo "exit $?"
just check; echo "exit $?"
if v=$(just quint-needed tree 96b7939) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

### Baseline (step 0)

Branch created from `origin/quint-spec` at `9fd59fc`. `just initialize`, then
`just check`, run by the manager on the untouched worktree at `9fd59fc`:

```text
All checks passed and the worktree is unchanged.
```

Context re-read against `9fd59fc`. What moved:

- T56 landed decision 0028 and the mutant shards: `quint/verify.txt` holds
  `pass-shards=22` and `mutant-shards=3`, and the matrix has 26 legs. There is no
  `mutants-1of1` leg any more, which answers the drafted open point on its shard count.
- `quint-part` and `quint` pass `pixi-only: 'true'`, which cut a leg's setup (step 1).
- **No test of `scripts/verify-quint-model.py` exists at the base.** `scripts/tests/`
  holds `test_ci_quint_exempt.py` alone, and `just test-ci-changes` (gate 22) runs that
  one file by name. A helper test file, and gate 21 running it, exist only on QM23's
  unmerged branch (`scripts/tests/test_verify_quint_model.py`, at `a6cb50c`). That
  branch also sets `mutant-shards=4` and rewrites much of the helper and the runner.
  Where this ticket's tests live, and which gate runs them, goes to Stop 1.
- **Files touched confirmed against `9fd59fc`.** Every existing path named in the table
  is present (`scripts/tests/` holds only `test_ci_quint_exempt.py` at `9fd59fc`, and
  `docs/decisions/README.md` reserves `0031` for T67). Added missing paths that Stop 1's
  options can touch: `Justfile`, `scripts/check-quint.sh`, `pyproject.toml`,
  `quint/property-costs.txt`, `docs/reference/configuration.md`,
  `docs/project/repository-map.md`, `docs/how-to/work-with-the-specs.md`,
  `.agents/skills/fix-quality/SKILL.md` and `.agents/skills/spec-change/SKILL.md`. On
  `origin/ticket/qm23-two-lease-mutant-on-walk` (`7cb143e`), gate 21
  (`scripts/check-quint.sh`) discovers `scripts/tests/test_verify_quint*.py` (excluding
  `test_ci_quint_exempt.py`) and checks `[ -f scripts/tests/test_verify_quint_model.py ]`.

### The measurements (step 1)

Read with `gh` by the manager on 2026-12-15, over the last 60 `ci.yml` runs (the repository's
runs, not only those into `quint-spec`). A job's time is `completedAt` less `startedAt`, and the
verify step's is the same for the step that runs `just verify-quint-part`. Overhead is
the job less that step: setup, the installs, `check-clean`, the upload and the post steps.

| Legs | Count | Median overhead (s) | Largest overhead (s) |
| --- | --- | --- | --- |
| Every green leg of the 60 runs | 807 | 38 | 116 |
| Legs on T56's `pixi-only` setup (ten commits) | 285 | 17 | 25 |

A receipt's `seconds` matches its verify step within 1 s: 103 receipts of runs
`49675910377`, `49665307573`, `49661685796` and `49655053161`.

**Every leg of 1200 s or more in those runs.** Three of the four were green:

| Run | Commit | Leg | Job (s) | Verify step (s) | Leg's result |
| --- | --- | --- | --- | --- | --- |
| `49665307573` | `6f81732` (T52, 2026-12-15) | `mutants-1of1` | 1343 | 1240 | success |
| `48904092337` | `328b143` (T48) | `pass-6of16` | 1228 | 1183 | success |
| `48870564840` | `23c0935` (T48) | `pass-5of10` | 1663 | 1558 | success |
| `48697478673` | `e92e934` (T50) | `pass-2of10` | 2100 | no end time | cancelled |

The first is new since this ticket was drafted: that branch had not merged T56's mutant
shards, and nothing reported the overrun.

A run's page is `https://github.com/BiscuitBin/pachinko/actions/runs/<run>`.

**Today's legs**, the six slowest over eleven runs on T56's setup (whole job, s):

| Leg | Least | Median | Largest |
| --- | --- | --- | --- |
| `pass-17of22` | 637 | 814 | 1018 |
| `pass-22of22` | 468 | 615 | 812 |
| `pass-3of22` | 411 | 603 | 772 |
| `pass-15of22` | 257 | 412 | 675 |
| `pass-9of22` | 396 | 492 | 632 |
| `pass-16of22` | 372 | 457 | 600 |

The mutant shards took 389 s at most and `witnesses` 330 s. The same leg differs by up to
2.6 times from run to run (`pass-15of22`), and `pass-17of22` by 1.6. The join job took 51 s
at most.

**The eleven runs**, with `pass-17of22`'s whole-job time in each. "Commit tested" is the one
the checkout step logged: for a pull request, its merge commit.

| Run | Event | Head | Commit tested | `pass-17of22` (s) |
| --- | --- | --- | --- | --- |
| `49066014486` | `pull_request` | `b3d2888` | merge `78f2491` | 814 |
| `49067259730` | `workflow_dispatch` | `7a88ae0` | the head | 695 |
| `49068277573` | `workflow_dispatch` | `e0ef70b` | the head | 865 |
| `49069784853` | `pull_request` | `f2302d0` | merge `6b8aec8` | 729 |
| `49100169023` | `pull_request` | `4a99bad` | merge `e8c1cc8` | 651 |
| `49101536950` | `pull_request` | `fbbd2ad` | merge `3904057` | 1000 |
| `49661685796` | `pull_request` | `fbbd2ad` | merge `a140bd0` | 1018 |
| `49669348897` | `pull_request` | `23f2ebb` | merge `25e11e2` | 830 |
| `49670131570` | `pull_request` | `169dba5` | merge `b92ea22` | 689 |
| `49672180618` | `pull_request` | `c43f9ec` | merge `4134e57` | 637 |
| `49675910377` | `pull_request` | `9fd59fc` | merge `3c13b3f` | 884 |

**What a cost-aware cut would give**, from T48's 44 single-property times at `328b143`
(one Mac, 5197 s in all, the dearest 298 s), summing each shard:

| `pass-shards` | 16 | 18 | 20 | 22 | 24 | 26 |
| --- | --- | --- | --- | --- | --- | --- |
| Positional cut, slowest shard (s) | 520 | 528 | 612 | 397 | 446 | 374 |
| Dearest first, each to the lightest shard, slowest shard (s) | 354 | 319 | 298 | 298 | 298 | 298 |

`pass-17of22` is the positional cut's slowest shard there (397 s), and was the slowest leg in
seven of the eleven CI runs. These are sums of times alone, not shard runs.

### Stop 1's ruling (step 2)

Ruled by the maintainer on 2026-12-15:

- **Q1 (where the ceiling lives):** `"Last step of each job (Recommended)"` — option 1C,
  on every `quint-part` leg and on the `quint` join job.
- **Q2 (the number):** `"1170 s (Recommended)"` — `elapsed >= 1170` fails. The 30 s
  difference from 1200 s is a buffer for GitHub's own job setup and post steps (25 s is
  an observed maximum across 285 `pixi-only` legs, not a hard upper bound).
- **Q3 (the cut):** `"By cost, proved in CI (Recommended)"` — decision 0031, dearest
  first, each to the lightest shard, with an unmeasured property counting as the dearest
  listed cost; if the CI run does not make the slowest leg faster, the cut returns to the
  maintainer. `pass-shards` stays `22`. Mutant slugs stay cut by position.
- **Q4 (where the tests live and which gate runs them):** `"Own file, run by gate 21
  (Recommended)"` — `scripts/tests/test_verify_quint_ceiling.py`, run by
  `scripts/check-quint.sh`.

**Outside read dissent.** Codex Sol (`gpt-6.2-sol`) agreed on Q1, Q2 and Q4, and advised
keeping the positional cut in Q3 until repeated CI runs show a gain.

**Correction to Stop 1's draft cost count.** All 47 properties have a measured cost: 44 in
`tickets/T48-bound-rank-to-signed-64-bit.md` (Stop 3 ruling, at `328b143`), plus three in
`tickets/T52-refusals.md` (at `1d46a5f`): `PublishRefusals_EqualRank` (140 s),
`LeaseActionRefusals_LeaseNotActive` (75 s) and `LeaseActionRefusals_LeaseNotYours`
(69 s). `quint/property-costs.txt` is seeded with all 47 (keeping T48's figures for the
two properties T52 timed again, `PublishRefusals_RankOutOfRange` at 56 s and
`HeldSetStableUntilLeaseEnds` at 298 s) and states in its header that the times come from
one Mac at two trees. With all 47 at `pass-shards=22`, the slowest shard sums to 431 s by
position against 298 s by cost.

### Red tests, then green (step 3)

**Red commit (`91c1f1e`).** Added `scripts/tests/test_verify_quint_ceiling.py` before
implementing the ceiling subcommand, cost-aware cut, receipt v2 `costs` digest, gate 21
runner discovery or `.github/workflows/ci.yml` wiring. Run at `91c1f1e`:

```text
$ python3 -I -B -m unittest discover -s scripts/tests -t scripts/tests -p 'test_verify_quint*.py'
...
Ran 14 tests in 0.651s

FAILED (failures=13)
exit 1
```

(The single passing test at `91c1f1e` was `test_ci_wiring_validator_catches_regressions`,
which checks that the workflow validator itself catches synthetic mutations.)

**Green implementation (`a69c4b2`).**

- `scripts/verify-quint-model.py`: added `LEG_CEILING_SECONDS = 1170`, `cmd_ceiling`
  (`ceiling <name> <start_file> [--now <epoch>]`), `read_property_costs`, `cost_cut`,
  `cmd_cut(..., costs_file=...)` (`cut --costs`), and `check_join_cost_cut`
  (`join --costs`), keeping `partition` independent of `cut` and leaving existing
  positional arguments of `cmd_join` and `cut --slugs` unchanged for QM23 merge hygiene.
- **Receipt format version bump (`verify-quint-receipt 1` -> `verify-quint-receipt 2`).**
  Added `costs <sha256>` to `DIGEST_KEYS` (`model`, `bounds`, `costs`, `runner`,
  `helper`) and bumped `RECEIPT_VERSION` from `"1"` to `"2"`. Any version-1 receipt is
  refused at receipt syntax parsing, and any version-2 receipt produced under another
  `property-costs.txt` is refused by the `costs` digest check (and `check_join_cost_cut`
  in the join verifies every pass shard matches the cost cut).
- `quint/property-costs.txt`: seeded with all 47 measured properties and provenance header.
- `scripts/verify-quint.sh`: refuses missing/symlinked `property-costs.txt`, cuts pass
  shards with `cut --costs`, hashes `costs` into `digests`, and passes `--costs` to
  `join`. Mutant shards stay positional via `cut --slugs`.
- `scripts/check-quint.sh`: runs `scripts/tests/test_verify_quint*.py` under `python -I -B`
  (matching QM23 `7cb143e`), failing by name if
  `scripts/tests/test_verify_quint_ceiling.py` is missing.
- `Justfile` and `.github/workflows/ci.yml`: added `check-quint-ceiling name start_file:`,
  wired `Record job start time` as step 0 (before `actions/checkout`) and
  `Check job elapsed ceiling` as the last step on both `quint-part` (after receipt upload)
  and `quint`, and set `overwrite: true` on `upload-artifact`.
- Docs and skills: added `docs/decisions/0031-quint-cost-cut-and-ceiling.md`, registered it
  in `docs/manifest.yml` and `docs/decisions/README.md` (clearing the 0031 reservation),
  added the 2026-12-15 note to `docs/decisions/0022-quint-model-of-the-queue.md`, updated
  `docs/reference/quality-gates.md`, `docs/reference/commands.md`,
  `docs/reference/configuration.md`, `docs/project/repository-map.md`,
  `docs/how-to/work-with-the-specs.md`, `quint/verify.txt`,
  `.agents/skills/fix-quality/SKILL.md` and `.agents/skills/spec-change/SKILL.md`.

Local verification run by the builder at `a69c4b2` (sandbox has Python 3.12 and `git`, no
`just`, `pixi`, `prek`, `shellcheck`, `actionlint`, Quint or Apalache):

```text
$ python3 -W error -I -B -m unittest discover -s scripts/tests -t scripts/tests -p 'test_verify_quint*.py'
..............
----------------------------------------------------------------------
Ran 14 tests in 4.655s

OK
exit 0

$ python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py
......................
----------------------------------------------------------------------
Ran 22 tests in 7.546s

OK
exit 0

$ sh -n scripts/verify-quint.sh && sh -n scripts/check-quint.sh
exit 0
```

The manager ran the gate on this step: `just check` exit 0 at `3efabd3`, with 14 helper tests
under gate 21. The later runs are under step 5.

### Adversarial review (T67-1)

- **Reviewers.** Codex with `-m gpt-6.2-sol`, read-only, one run for each lens
  (conformance and breakage), over `origin/quint-spec...c1f231d`.
- **Triage and fixes.** One separate subagent, neither a reviewer nor the builder, triaged
  every finding and then applied the fixes as the only writer. The verdicts are in
  `ai_tmp/review/T67-1/verdicts.md`.
- **Counts.** 24 findings: 23 valid (8 of them in part) and 1 invalid. 17 of the valid are
  fixed here and 6 are handed back. The breakage reviewer rated B01 and B02 high. Triage
  rated both medium: the tree enforces the limit, and a wrong QM23 merge refuses loudly.
  So no valid finding is high, and §14 asks for no second round.

| Finding | Verdict | Reason | Outcome |
| --- | --- | --- | --- |
| C01, B08 | valid, medium | The helper test pinned 47 properties, so an unmeasured one, which Q3 allows, failed gate 21. | Fixed in the test |
| C02, B01 | valid (B01 in part), medium | The workflow test accepted an appended `\|\| true`, an echoed command and a refreshed start time. The workflow itself is right. | Fixed: the test pins both steps exactly |
| C03 | valid, medium | Step 4 recorded nothing that could settle Q3's condition. | Fixed in step 4 |
| C04 | valid, medium | Lowering the helper's limit alone turned `documents` red too. | Fixed in the test and step 4 |
| C05 | valid, low | `quint/verify.txt`, comments only, was not in Files touched. | Fixed: row added |
| C06 | valid, low | The options, a non-goal and the open points were stale after Stop 1. | Fixed in this ticket |
| C07 | valid, low | The measurements lacked run links, and 1.6 times understated the spread. | Fixed here and in decision 0031 |
| C08 | valid, low | Decision 0031 overstated when the ceiling check runs and what it prints. | Fixed in decision 0031 |
| C09 | valid in part, low | A docstring left out `costs`, and decision 0031 said `partition` reads receipts. | Fixed in both |
| C10 | valid, low | The Quint series guide describes version-1 receipts and the positional cut. | Handed back |
| C11 | valid, low | QM06 and QM07 compare a local run with the `quint` job's timeout. | Handed back |
| C12 | valid in part, low | The how-to left out the cost table's upkeep, and the reference its exact format. | Fixed in both pages |
| C13, B11 | valid (B11 in part), low | Decision 0022 and the quality-gates page misstated what gate 21 and `check-clean` cover. | Fixed in both pages |
| B02 | valid, medium | QM23's branch conflicts with this one. A wrong resolution refuses loudly. | Handed back |
| B03 | invalid | Q2 ruled the 30 s buffer, and decision 0031 records this limit. | None |
| B04 | valid in part, low | Once a second suite exists, an empty ceiling suite would pass gate 21. | Handed back |
| B05 | valid in part, low | `join` without `--costs` skips the cost-cut check. Nothing in the tree calls it. | Handed back |
| B06 | valid in part, low | The cut reads the cost table before it is hashed, and nothing rechecks it. | Handed back |
| B07 | valid in part, low | `overwrite: true` hides a part listed twice in the matrix. | Fixed: the test refuses a repeat |
| B09 | valid, low | No test told source order from alphabetical order on equal costs. | Fixed: test added |
| B10 | valid, low | Python could use another temporary directory than the one the gate checks. | Fixed in `scripts/check-quint.sh` |

#### Handed back

- **QM23** (`ticket/qm23-two-lease-mutant-on-walk`; B02, B04, B05 and B06) — **done in
  this merge** (see "The merge of QM23", below). QM23 merged into `quint-spec` (`394122c`)
  first; this branch merged `origin/quint-spec` and resolved all eleven conflicts, kept
  five fixed digest keys (`model`, `bounds`, `costs`, `runner`, `helper`) in the early
  `digests` call (with the `property-costs.txt` checks above it) and in `recheck_inputs`,
  moved `scripts/tests/test_verify_quint_model.py` to `verify-quint-receipt 2` with
  `costs` and `property-costs.txt` plus a mid-run `property-costs.txt` recheck test,
  deleted the bare `join` form without `--costs`, and updated `scripts/check-quint.sh` to
  require both `test_verify_quint_ceiling.py` and `test_verify_quint_model.py` to exist
  and yield tests while keeping the writable `TMPDIR` check and `TMPDIR` assignment on
  the `python` line.
- **The Quint series guide** (C10) — **done in this merge**. Updated
  `.scratch/quint-model/README.md`'s verification receipt row (`verify-quint-receipt 2`
  with `costs` digest, plus `quint/property-costs.txt` beside `quint/verify.txt`) and
  QM15 row (noting decision 0031's cost-aware `cut --costs`).
- **QM06 and QM07** (C11). Claim 12 of
  `.scratch/quint-model/QM06-ack-nack-renew-lease-end.md` and of
  `.scratch/quint-model/QM07-deferral.md` compares the whole local recipe with the `quint`
  job's `timeout-minutes`. Compare each CI leg's whole-job time with the 1170 s ceiling
  instead (decision 0031).
- **T70** (`tickets/T70-trace-context-propagation.md`; T67-3-06). Its Context and step 1
  still give `mutant-shards=3` and 26 legs. Since QM23 the figures are `mutant-shards=4` and
  27 legs, and an `of3` part name is refused.

### The CI runs (step 4)

The maintainer approved each run by name on 2026-12-15: one dispatch on the ticket branch
("Start it now (Recommended)"), then the branch `t67-ctl-ceiling` with one dispatch, one
"Re-run failed jobs" and its deletion ("Yes, and delete the branch after (Recommended)").

| Run | Attempt | Commit tested | Limit (s) | Quint legs | `quint` | `check` |
| --- | --- | --- | --- | --- | --- | --- |
| `https://github.com/BiscuitBin/pachinko/actions/runs/49710397010` | 1 | `86e7c88` | 1170 | 26 success | success, 18 s | success |
| `https://github.com/BiscuitBin/pachinko/actions/runs/49725454507` | 1 | `8c2829e` | 500 | 3 failure, 23 success | skipped | failure |
| the same run | 2, failed jobs only | `8c2829e` | 500 | 1 failure, 2 success | skipped | failure |

**The positive run.** Every leg finished under the ceiling. The slowest, `pass-1of22`, took
648 s. Step 4 had set the line at 637 s, so the figures went to the maintainer. That line was
`pass-17of22`'s best time, not the slowest leg of any run: the slowest leg of the eleven
positional runs took 695 to 1018 s (median 814 s), and 648 s is under all of them. The 22 pass
legs' verify steps summed to 7889 s, against 7328 to 8308 s in those runs, so the run as a
whole was not a fast one; that does not rule out a fast runner on one leg. The ruling: "Keep the cost cut (Recommended)".

**A second reading, taken after that ruling.** The negative control ran the same model and cut.
Its slowest leg, `pass-2of22`, took 713 s: under the positional median, and not under the best
positional run. Two runs are few, and Codex Sol's dissent asked for repeated ones.

Whole-job seconds, with the first attempt of the control beside the positive run:

| Leg | `49710397010` | `49725454507`, attempt 1 |
| --- | --- | --- |
| `pass-1of22` | 648 | 352 |
| `pass-3of22` | 589 | 596 (failed at the ceiling step) |
| `pass-7of22` | 584 | 453 |
| `pass-2of22` | 491 | 713 (failed at the ceiling step) |
| `pass-19of22` | 479 | 543 (failed at the ceiling step) |
| `pass-4of22` | 456 | 388 |
| `pass-9of22` | 448 | 416 |
| `mutants-2of3` | 443 | 359 |
| `pass-14of22` | 412 | 281 |
| `pass-6of22` | 405 | 385 |
| `pass-16of22` | 386 | 282 |
| `pass-5of22` | 384 | 436 |
| `mutants-1of3` | 383 | 381 |
| `pass-18of22` | 381 | 393 |
| `pass-17of22` | 363 | 413 |
| `pass-20of22` | 360 | 383 |
| `witnesses` | 327 | 269 |
| `pass-10of22` | 319 | 416 |
| `pass-15of22` | 315 | 287 |
| `pass-11of22` | 302 | 327 |
| `mutants-3of3` | 284 | 311 |
| `pass-8of22` | 240 | 484 |
| `pass-12of22` | 212 | 350 |
| `pass-13of22` | 184 | 204 |
| `pass-22of22` | 175 | 223 |
| `pass-21of22` | 150 | 270 |

**The negative control.** `8c2829e` is `86e7c88` with two lines changed:
`LEG_CEILING_SECONDS` in the helper and `EXPECTED_CEILING_SECONDS` in its test, both to 500.
`changes`, `rust`, `coverage`, `deny`, `documents`, `image` and `loadgen` succeeded, so
`check` was red through the Quint jobs alone. The three failed legs failed at `Check job
elapsed ceiling` and nowhere else:

```text
verify-quint: FAILED: pachinko_walk.pass-2of22: elapsed 709 s reached the 500 s ceiling (decision 0022)
verify-quint: FAILED: pachinko_walk.pass-3of22: elapsed 589 s reached the 500 s ceiling (decision 0022)
verify-quint: FAILED: pachinko_walk.pass-19of22: elapsed 537 s reached the 500 s ceiling (decision 0022)
```

**The retry.** "Re-run failed jobs" ran those three legs and no other. `pass-3of22` (402 s) and
`pass-19of22` (463 s) came in under 500 s and succeeded; `pass-2of22` (679 s) failed again.
Each of the three replaced its own receipt artifact (a new id and time), and the artifact of
`pass-1of22`, which did not run again, kept its own.

**Not shown.** The join over receipts of two attempts did not run, since `pass-2of22` failed
twice. Nor has a real overrun of 1170 s been seen since the change.

The lowered limit never reached the ticket branch. `t67-ctl-ceiling` was deleted on GitHub
after the retry, which removes the throwaway commit in place of a revert.

### Closing review (T67-2)

- **Reviewer.** Codex with `-m gpt-6.2-sol`, read-only, both lenses in one run, over
  `c1f231d..4764104` less the T78 merge. A step 5 check of the fixes and of step 4's record,
  not a second §14 round: T67-1 had no valid high finding.
- **Triage and fixes.** By the manager inline, not by a separate subagent as §14 asks at size
  M. Nothing was rejected, and the tests it changed are the builder's. The findings are in
  `ai_tmp/review/T67-2/last-both.md`.
- **Counts.** 10 findings, all valid, none high.

| Finding | Severity | Reason | Outcome |
| --- | --- | --- | --- |
| B01 | medium | A block `run:` could rewrite the start time unseen by the workflow test. | Fixed: both jobs refuse a block `run:` |
| B02 | medium | The workflow test accepted `\|\| true` after the join. | Fixed: the part and join steps are pinned exactly |
| B03 | medium | The test read a property inside a block comment as part of the model. | Fixed: block comments are dropped |
| B04 | low | No test held the source order inside one shard. | Fixed: test added |
| B05 | low | A quoted or commented duplicate in the matrix passed. | Fixed: each entry must be a bare part name |
| B06 | low | An unusable `TMPDIR` let Python choose a directory the gate never checked. | Fixed in `scripts/check-quint.sh` |
| C01 | medium | The last gate was still to run. | Step 5, below |
| C02 | low | The record ruled out a fast runner, which a sum over runners cannot. | Fixed in step 4's notes |
| C03 | low | The pull requests' runs named heads, not the merges they tested. | Fixed: read from the checkout logs |
| C04 | low | Two sentences were stale. | Fixed |

B01 to B05 were each reproduced on a scratch copy after the fix, and each failed the suite.

### The merge of QM23

Merged `origin/quint-spec` (`394122c`, holding QM23) into `ticket/t67-quint-leg-ceiling`
(head `9726428`) as a merge commit.

**Conflicted files (11):** `scripts/verify-quint-model.py`, `scripts/verify-quint.sh`,
`scripts/check-quint.sh`, `Justfile`, `.agents/skills/fix-quality/SKILL.md`,
`docs/decisions/0022-quint-model-of-the-queue.md`, `docs/how-to/work-with-the-specs.md`,
`docs/project/repository-map.md`, `docs/reference/commands.md`,
`docs/reference/configuration.md` and `docs/reference/quality-gates.md`.
`.github/workflows/ci.yml` and `quint/verify.txt` auto-merged cleanly, keeping
`max-steps=5`, `pass-shards=22`, `mutant-shards=4` (27 legs, 33 mutants), T67's
pre-checkout start-time step, `overwrite: true` on `upload-artifact`, the last-step
`check-quint-ceiling` on both `quint-part` and `quint`, and QM23's four mutant matrix
entries.

**Resolutions (points 1 to 4):**

1. **Five fixed digests, early hashing and `recheck_inputs` (`scripts/verify-quint.sh`,
   `scripts/verify-quint-model.py`).** Kept QM23's hash-first input digests and pre-receipt
   / pre-verdict rechecks alongside T67's cost-aware cut, with five digest keys in exact
   order: `model`, `bounds`, `costs`, `runner`, `helper`. Moved the `property-costs.txt`
   missing and symlink checks above QM23's early `digests` call before `quint parse` so the
   cost table is hashed before `cut --costs` reads it, added `costs "$costs"` to
   `recheck_inputs` (`check-digests`), and removed the duplicate late `digests` call.
2. **Required `--costs` on `join` (`scripts/verify-quint-model.py`).** Deleted the bare
   13-argument `join` form without `--costs` from `main`, `USAGE`, `cmd_join` and the
   module docstring; `join --costs <costs-file>` is now the sole form accepted, and
   `scripts/tests/test_verify_quint_ceiling.py` asserts bare `join` is refused with
   `usage:`.
3. **Model helper test suite (`scripts/tests/test_verify_quint_model.py`).** Moved
   `make_receipt` and `JoinMutantShardsTests.build_fixture` to `verify-quint-receipt 2`
   with a `costs` digest line and `property-costs.txt`, passed `cut --costs` and
   `join --costs`, gave every scratch model in `RunnerHarnessMixin.make_workspace` a
   `property-costs.txt`, added `costs` to `test_check_digests_passes_and_fails_on_changed_or_missing_fixed_file`,
   updated `Gate21UnittestGuardTests` for the `TMPDIR` assignment and both required test
   files (including empty-file refusals by name), and added
   `test_runner_refuses_mid_run_property_costs_change` testing mid-run `property-costs.txt`
   edits in `--part` (during `quint parse` and `verify`), `--join` (during `quint parse`)
   and `--whole` (during `verify`). No existing test was deleted and no assertion's meaning
   changed.
4. **Gate 21 (`scripts/check-quint.sh`).** Kept one discovery block for
   `scripts/tests/test_verify_quint*.py`, kept the writable `TMPDIR` directory check and
   `TMPDIR="${TMPDIR:-/tmp}"` on the `python -I -B` invocation, and failed by name if
   either `scripts/tests/test_verify_quint_ceiling.py` or
   `scripts/tests/test_verify_quint_model.py` is missing or yields no test.

**Additional stale-wording fixes from the `rg` sweep:** updated
`docs/decisions/0031-quint-cost-cut-and-ceiling.md` (required `join --costs`, early
five-digest hashing and `recheck_inputs`, `mutant-shards=4`, and gate 21 requiring both
test files), updated `.scratch/quint-model/README.md` (receipt row bumped to
`verify-quint-receipt 2` with `costs` and `quint/property-costs.txt`; QM15 row noting
decision 0031's cost-aware cut), added `.scratch/quint-model/README.md` and
`scripts/tests/test_verify_quint_model.py` to `Files touched`, and marked T67-1's
handed-back items for QM23 and the Quint series guide as done in this merge. Dated history
and all other tickets (including QM06 and QM07) were left untouched.

**Local tests run in this sandbox (Python 3.12, `sh`, no `just`, `pixi`, Quint or
Apalache):**

- `python3 -W error -I -B -m unittest discover -s scripts/tests -t scripts/tests -p 'test_verify_quint*.py'`:
  **38 tests ran and passed (`OK`, exit 0)** — 16 in
  `scripts/tests/test_verify_quint_ceiling.py` and 22 in
  `scripts/tests/test_verify_quint_model.py`. None of the 38 tests required real `just` or
  the Quint CLI (`test_verify_quint_model.py` uses an in-test fake `just` shim).
- `python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py`: **22 tests ran and
  passed (`OK`, exit 0)**.
- `sh -n scripts/verify-quint.sh && sh -n scripts/check-quint.sh`: **exit 0**.

The manager ran `just check` at `67d05ee`: exit 0, its last line `All checks passed and the
worktree is unchanged.`, with 38 helper tests under gate 21. The local verification ran
after the review below.

### Review of the merge (T67-3)

- **Reviewer.** Codex with `-m gpt-6.2-sol`, read-only, both lenses in one run, over
  `67d05ee` against both parents (`9726428` and `394122c`).
- **Triage and fixes.** One separate subagent, neither the reviewer nor the builder, triaged
  every finding and then applied the fixes as the only writer. The findings are in
  `ai_tmp/review/T67-3/last-both.md` and the verdicts in `ai_tmp/review/T67-3/verdicts.md`.
- **Counts.** 7 findings: 6 valid and 1 invalid. All 6 are fixed, one of them in part handed
  back. None is high, so §14 asks for no second round.

| Finding | Verdict | Reason | Outcome |
| --- | --- | --- | --- |
| 01 | valid, medium | Gate 21 read the modules from the discovered suite, so a suite that ran nothing passed. | Fixed in `scripts/check-quint.sh`: the modules of the tests that ran; test case added |
| 02 | invalid | Only an unchecked-hash `.pyc` made on purpose hides an emptied file. A timestamp or checked-hash one does not, and a CI checkout holds none. | None |
| 03 | valid, low | Two comments in the runner claimed every lasting edit is caught. One made after a file's last recheck is not. | Fixed in both comments |
| 04 | valid, low | With the whole run's recheck before its receipt removed, the test still passed. | Fixed: the test refuses any `write-receipt` call |
| 05 | valid, low | The runner's header put both cuts before the patch checks and left out the hashes. | Fixed in the header |
| 06 | valid, low | Decision 0028 gave 26 legs in the present tense, and the Open points stopped at T56's split. T70 plans for three mutant shards. | Fixed in both; T70 handed back |
| 07 | valid, low | Gate 21's header named the helper alone, and the local guide's join left out the costs and the patches. | Fixed in both |

01 and 04 were each reproduced before the fix. After it, gate 21's Python block refused 01's
suite by name, and 04's altered runner failed the test.

### The merge of T68

Merged `origin/quint-spec` (`d20656a`) as `64588fb`. Five pages under `docs/` conflicted, each
where both sides had added text, and both additions stand. No file the verification reads
changed. T68's `just quint-needed` then decided whether the local run below still stood.

### Mutants cut by cost (after the pull request)

**Ruling (2026-12-16):** `"Cut mutants by cost in #112 (Recommended)"`.

**Why:** on CI, `mutants-3of4` took 720 to 1354 s since QM23 landed (`943 s` on pull
request #112, `1354 s` on `quint-spec` run `49737579334`). One mutant,
`qm23-release-frees-other-leases`, took 506 to 1046 s of it while the other seven mutants
in its positional shard added 200 to 290 s. In addition, pull request #112 run
`49948644133` leg `pass-17of22` spent 140 s in setup, so the 25 s `pixi-only` maximum from
the earlier sample is no longer the largest setup time seen, and the last-step ceiling
measured that leg whole (which is why option 1C records the start time before checkout).

**What changed:**

- Renamed `quint/property-costs.txt` to `quint/costs.txt` (one file and one digest key,
  still `costs`, keeping the five fixed digests `model`, `bounds`, `costs`, `runner`,
  `helper` and receipt format `verify-quint-receipt 2`). Rows are now
  `property <name> <seconds>` and `mutant <slug> <seconds>`, one space apart, positive
  whole numbers from 1 up, no duplicates within a kind. Kept all 47 property rows and
  seeded all 33 mutant rows from the whole local run at `98acde5` (one arm64 Mac, one run;
  11 to 339 s, 781 s in all). At `mutant-shards=4` (unchanged; `pass-shards=22`
  unchanged), `qm23-release-frees-other-leases` sits alone (`339 s`) and the other three
  shards sum to 151, 140 and 151 s.
- Updated `scripts/verify-quint-model.py` (`read_costs_file`, `read_property_costs`,
  `read_mutant_costs`, `cost_cut`, `cut --slugs --costs [--all-slugs]`, and
  `check_join_mutant_cost_cut` in `join --costs`) and `scripts/verify-quint.sh`
  (`costs=$dir/costs.txt`, `prepare_mutant_shards` passing
  `cut --slugs --costs "$costs" --all-slugs "$tmp/mutants.list"`). Both pass shards and
  mutant shards use the same deterministic `cost_cut` function (dearest first, then input
  order; lightest shard, then lowest number; each shard written in input order; an
  unmeasured mutant counts as the dearest mutant row of that instance, or 1 if that
  instance has no measured mutant row). A stale `mutant` row naming no patch in `mutants/`
  is refused in `--whole`, every mutants `--part`, `--join`, and gate 21's test over the
  real tree; pass and witnesses parts read no patch and need not check `mutant` rows
  against `mutants/`. `join --costs` refuses a mutant shard that differs from the cost
  cut in place of the earlier positional check.
- Amended `docs/decisions/0031-quint-cost-cut-and-ceiling.md` (dated 2026-12-16) and swept
  all live handbook pages, `docs/manifest.yml`, `docs/decisions/README.md`,
  `docs/decisions/0022-quint-model-of-the-queue.md`, `quint/verify.txt`, `Justfile`,
  `.github/workflows/ci.yml` comments, `.agents/skills/fix-quality/SKILL.md` and
  `.scratch/quint-model/README.md`, keeping dated history as written.
- Reset `status:` to `todo` in this ticket and in `tickets/README.md` until the manager
  verifies and closes it again.

**Red tests** at `7b2c542` (`scripts/tests/test_verify_quint_ceiling.py`, before the
implementation):

```text
python3 -I -B -m unittest discover -s scripts/tests -t scripts/tests -p 'test_verify_quint_ceiling.py'
Ran 18 tests in 4.860s

FAILED (failures=16)
exit 1
```

**Green tests** at `7a46f20` (after implementing the unified `quint/costs.txt`, helper,
runner, updated `scripts/tests/test_verify_quint_model.py` fixtures and docs):

```text
python3 -W error -I -B -m unittest discover -s scripts/tests -t scripts/tests -p 'test_verify_quint*.py'
........................................
----------------------------------------------------------------------
Ran 40 tests in 69.611s

OK
verify_quint exit 0

python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py scripts/tests/test_quint_needed.py scripts/tests/test_shell_fences.py
.............................................................
----------------------------------------------------------------------
Ran 61 tests in 25.152s

OK
ci_changes exit 0

sh -n scripts/verify-quint.sh && sh -n scripts/check-quint.sh
sh -n exit 0
```

That covers all 18 tests in `scripts/tests/test_verify_quint_ceiling.py`, all 22 tests in
`scripts/tests/test_verify_quint_model.py`, all 61 tests in the gate 22 scripts suite, and
POSIX shell syntax checks on both Quint scripts.

**Run by the manager** (not available in the builder sandbox):

- `just check-quint` (Quint CLI typecheck + gate 21 runner), `just check-docs`,
  `just check-agents` and `just check`. `just check` runs the other three among its
  recipes; its run at `e566519`, in the ticket's Verification block, is quoted under
  step 5, and `just check-docs` is quoted there too. Neither `just check-quint` nor
  `just check-agents` is quoted alone.
- `just verify-quint` (owed because `quint/costs.txt`, `scripts/verify-quint-model.py`
  and `scripts/verify-quint.sh` changed): the whole run at `96b7939`, quoted under step 5.
- Adversarial review: T67-4 and T67-5, below.
- CI on pull request #112: runs `50187377968` and `50201255625`, quoted under step 5. Then `status: done`
  again.

### The merge of T60

Merged `origin/quint-spec` (`9b03cbe`, pull request #113, holding T60) as `cf32c8a`. Eight
files, all under `docs/`, took changes from both sides (`git show --cc`). T60 takes the model to 51 properties, 11 witnesses and 42 mutants: 76 runs and
1 receipt whole, 97 runs and 27 receipts in the CI join.

**The CI run before the merge.** Run
<https://github.com/BiscuitBin/pachinko/actions/runs/50179084591>, at head `f37f7be`
(the checkout logged merge `0f3e14d`, of `f37f7be` into `quint-spec` at `d20656a`): every
leg green. `mutants-1of4`, the slow mutant alone, took 623 s; the slowest leg was
`pass-7of22` at 649 s.

**T60's rows.** At `cf32c8a` gate 21 failed, as review finding B01 below predicted: with
T60's 9 mutants unmeasured, each counted as the dearest `mutant` row (339 s), and two of
them shared `qm23-release-frees-other-leases`'s shard. The manager timed T60's 4 properties
and 9 mutants alone on 2026-12-17 on the merged model at `cf32c8a` (one Mac, one run, each
property in its own part after the canary), and `quint/costs.txt` now holds their rows:

| Row | Seconds |
| --- | --- |
| `property PublishRefusals_InvalidRecordName` | 69 |
| `property PocketKeyValid` | 86 |
| `property RecordNameValid` | 122 |
| `property SupersededRecordNameValid` | 91 |
| `mutant t60-publish-accepts-invalid-record-name` | 23 |
| `mutant t60-init-drops-valid-pocket-assumption` | 20 |
| `mutant t60-publish-new-key-accepts-invalid-record-name` | 19 |
| `mutant t60-valid-record-name-swaps-keys` | 19 |
| `mutant t60-valid-record-name-refuses-a-valid-name` | 16 |
| `mutant t60-invalid-name-checked-before-rank` | 16 |
| `mutant t60-supersede-stores-invalid-record-name` | 16 |
| `mutant t60-invalid-record-name-answers-no-answer` | 13 |
| `mutant t60-valid-record-name-judges-keys-separately` | 12 |

These rows replace the note, written on 2026-12-16 under step 5's output, that told T60 its
rows were not needed. In the same run `qm23-release-frees-other-leases` took 386 s against
its row's 339 s. T60 widened the model's state, and nothing in the cut turns on the
difference, so the row stays at 339 s. The helper's own `cut` over the table now gives:

- **Pass shards** (`pass-shards=22`): 51 properties, 5849 s in all. The slowest shard sums
  to 298 s by cost (`HeldSetStableUntilLeaseEnds` alone) against 431 s by position.
- **Mutant shards** (`mutant-shards=4`): 42 mutants, 935 s in all.
  `qm23-release-frees-other-leases` sits alone at 339 s, and the other three shards sum to
  203, 202 and 191 s (14, 14 and 13 mutants).

The provenance header of `quint/costs.txt`, the figures in `quint/verify.txt`, and
decision 0031's description of the table now say so.

### Review of the mutant cut (T67-4)

- **Reviewer.** Codex with `-m gpt-6.2-sol`, read-only, both lenses in one run, over
  `6b0f51b..f37f7be`.
- **Triage and fixes.** One separate subagent, neither the reviewer nor the builder, triaged
  every finding and then applied the fixes as the only writer. The findings are in
  `ai_tmp/review/T67-4/last-both.md`, the verdicts in `ai_tmp/review/T67-4/verdicts.md`.
- **Counts.** 6 findings: 5 valid and 1 invalid. All 5 are fixed. One is high: B01, a
  failing gate on a valid tree, which the merge of T60 showed.

| Finding | Verdict | Reason | Outcome |
| --- | --- | --- | --- |
| B01 | valid, high | Gate 21's live-tree test required QM23 alone. Decision 0031 allows unmeasured mutants, and at `cf32c8a` two of T60's, counted at 339 s, shared its shard. The test also put every patch in one roster. | Fixed: the live-tree test cuts each instance's patches by their `# instance:` header with `--all-slugs`, as the runner does. It checks that the dearest mutant sits alone only where every slug is measured and the cut guarantees it. A fixed fixture proves that a dominant mutant sits alone. Decision 0031 says so |
| B02 | valid, medium | Two mutations escaped. Passing the table-wide mutant costs to the join's cut, in place of the instance's, would refuse valid receipts once a second instance has an unmeasured mutant. Skipping the whole run's last recheck before its verdict escaped too. | Fixed: a two-instance join test and a whole-run test that appends to `costs.txt` after `whole.receipt` is written |
| B03 | invalid | Gate 21 can miss a test only if someone renames it away from `test_`. That is not a plausible accident, and pinning names or counts would make every new test edit the gate. | None |
| C01 | valid, low | Pass and witnesses parts parse every row, so a malformed `mutant` row fails them too. Decision 0031 said every part uses both cuts. | Fixed in the how-to and decision 0031 |
| C02 | valid, low | Several descriptions left out the 1 s weight of an instance with no measured `mutant` row. | Fixed in the handbook, decisions 0022 and 0031, `quint/costs.txt`, `quint/verify.txt` and both verifier headers |
| C03 | valid, low | Decision 0031 promised to refuse any edit made during a run. An edit after the last recheck is not seen, as the runner's header says. | Fixed in decision 0031, the how-to and the commands reference |

Each of B01 and B02's escapes was reproduced on a scratch copy before the fix. After it, the
new join test failed on the first mutation, the whole-run test on the second, and the
fixture and live-tree tests on a `cost_cut` that deals cheapest first. The live-tree test
still refuses a stale `mutant` row.

### Closing review (T67-5)

- **Reviewer.** Codex with `-m gpt-6.2-sol`, read-only, both lenses in one run, over
  `f37f7be..44ac089`.
- **Triage and fixes.** One separate subagent, neither the reviewer nor the builder, triaged
  every finding and then applied the fixes as the only writer. It changed only
  `scripts/tests/`, `docs/` and this ticket, none of them an input of the local
  verification at `96b7939`. The findings are in `ai_tmp/review/T67-5/last-both.md`, the
  verdicts in `ai_tmp/review/T67-5/verdicts.md`.
- **Counts.** 8 findings, all valid, none high. 6 are fixed and C04 in part (its
  commit-headed `just check` quote is the manager's); C03 waits on the maintainer.

| Finding | Verdict | Reason | Outcome |
| --- | --- | --- | --- |
| B01 | valid, medium | The live property test read the model by regex: it missed `val PocketKeyValid: bool = …` and so failed a valid tree, counted a local `val` as a property and so passed a stale row the runner refuses, and required a `pass-shards` line the runner defaults to 1. | Fixed: the test reads the model as the runner does, through `just quint parse` and the helper's `lists`, and cuts each instance at its `pass-shards`, 1 when none is given. A test holds that an annotated property counts and a local or commented `val` does not. The regex reader and its block-comment test are gone. Decision 0031 says so |
| B02 | valid, medium | Every runner fixture gave each mutant 10 s, where the cost cut and a cut by position agree, so a runner that ran each mutants shard by roster position passed every test. | Fixed: `make_workspace` takes mutant costs, and a runner test with skewed costs holds each mutants part, the join and the whole run to the helper's cut |
| B03 | valid, medium | A cap on property weights at 100 s, and a tie on equal load broken toward the shard with fewer items, passed every test; decision 0031 sends the tie to the lowest shard. | Fixed: a test cuts a 300 s item against three of 100 s, and 5, 4, 3, 1, 1, 1 into two shards, as properties and as mutants |
| B04 | valid, low | Both stale-row fixtures named slugs unrelated to any patch, so matching rows by prefix passed. | Fixed: both the `cut` and the `join` fixtures also refuse a row `m`, a prefix of every real slug |
| C01 | valid, low | Decision 0022's dated T60 note gives the positional cut's shard positions and 11/11/10/10 mutants, where the cost cut gives 1/14/14/13. | Fixed: a dated note of 2026-12-17 says what holds now; the T60 note stays as written |
| C02 | valid, low | Decision 0022's recipe section still promised to refuse any change made while the recipe ran, the wording T67-4 C03 fixed elsewhere. | Fixed: it names the window, as decision 0031 and the runner's header do |
| C03 | valid, medium | Failure propagation to `check` was shown by the negative control at 26 legs (`8c2829e`); at 27 legs only positive runs have been seen. The checked-in aggregate's `run: exit 1` propagates a failure; the reviewer showed that `exit 0` there would pass the workflow test. | Fixed by ruling, with no new run: a static test pins the `check` job's failure path (below) |
| C04 | valid, low | The pull request runs named heads, not the merges they tested; the open points gave `86e7c88` for both step-4 runs; step 5 claimed quotes it did not hold. | Fixed in part: both runs name their checkout merges, the open points name `8c2829e`, and the manager's list says where each item is quoted. The `just check` after these fixes is the manager's to quote |

Each of B01 to B04's escapes was reproduced on a scratch copy of `44ac089` before the fix.
The old live property test failed a model with `val PocketKeyValid: bool =` and a
`quint/verify.txt` with no `pass-shards` line, both valid, and passed a stale
`property Ghost` row hidden by a local `val Ghost`, which the runner's `cut` refuses. A runner
that ran each mutants shard by roster position, a helper that capped property weights at
100 s, one that broke equal loads toward the shard with fewer items, and prefix matching of
`mutant` rows in `cut` and in `join` each passed all 43 tests (a cap inside `cost_cut` on
both kinds was already caught by the live mutant test). After the fix the new property test
passes the two valid trees and fails the stale row, and each mutation fails a new or
tightened test. Gate 21 now runs 45 helper tests.

**Rulings (2026-12-17).** The manager put three points to the maintainer after T67-5:

- C03: `"Static test, no new run (Recommended)"`. `validate_check_aggregate` in
  `scripts/tests/test_verify_quint_ceiling.py` pins the `check` job's failure path. The job
  needs `changes`, `quint-part` and `quint`, runs `if: always()`, sets no
  `continue-on-error`, and has one step, which runs `exit 1` unless both Quint jobs
  succeeded or, on a pull request that owes no Quint run, both were skipped. Its test
  checks the real `ci.yml` and refuses eight mutations: no `always()`, `exit 0`, either
  Quint job dropped from `needs`, the negation dropped, a skipped join accepted,
  `continue-on-error`, and a second step. `check` reads the matrix's one result, so the
  test holds for any leg count. Gate 21 now runs 46 helper tests.
- The slow mutant's margin (below, and under Open points): `"Open point + write T81
  (Recommended)"`.
- The pull request's stale description: `"Yes, replace it (Recommended)"`.

### Verification output (step 5)

**The whole local verification**, at `96b7939` on 2026-12-17 (15:55 to 17:22), from a
clean worktree no one edited while it ran. It covers T60's model, the mutant cut and review
T67-4's fixes:

```text
verify-quint: qm23-release-frees-other-leases: caught by HeldSetStableUntilLeaseEnds (368 s, port 52177)
verify-quint: pachinko_walk: 51 properties hold for 5 steps, in 22 pass runs
verify-quint: quint: verified in 5228 s: 1 instance, 51 properties, 11 witnesses, 42 mutants, 76 runs, 1 receipt
exit 0
```

It replaces the whole run at `98acde5` on 2026-12-15 (47 properties, 33 mutants, 4577 s),
which the mutant cut and the merge of T60 made stale. Earlier starts the manager stopped,
when the base or a review changed the scripts under them, are not evidence.

`CONVENTIONS.md` §11's reuse rule: on the clean tree at `96b7939`, before the run,
`just quint-needed tree HEAD` printed:

```text
quint-needed: no changed paths
verify-quint=false
exit 0
```

The later commits change only this ticket and `tickets/README.md`, so the Verification
block's `just quint-needed tree 96b7939` stands for them.

**The pull request's CI at `96b7939`.** Run
<https://github.com/BiscuitBin/pachinko/actions/runs/50187377968>, at head `96b7939` (the
checkout logged merge `8a2303d`, of `96b7939` into `quint-spec` at `9b03cbe`): all 27 Quint legs, the
`quint` join and `check` green. The slowest leg was `mutants-1of4`, the slow mutant alone,
at 708 s (693 s in its verify step), 462 s under the 1170 s ceiling; before the mutant cut
its shard took 720 to 1354 s. The next were `pass-5of22` (618 s), `pass-3of22` (616 s) and
`pass-4of22` (604 s). The other mutant shards took 533, 413 and 402 s, and the join 19 s.

**The pull request's CI at `44ac089`.** Run
<https://github.com/BiscuitBin/pachinko/actions/runs/50201255625>, at head `44ac089` (the
checkout logged merge `4b8dc66`, of `44ac089` into `quint-spec` at `9b03cbe`): every job
green, all 27 Quint legs, the join and `check`. `mutants-1of4` took 1044 s, 126 s under the
ceiling: its verify step took 1021 s, of which `qm23-release-frees-other-leases` took
1011 s. The next were `pass-1of22` (675 s), `pass-3of22` (645 s), `pass-5of22` (579 s) and
`mutants-3of4` (571 s). The same mutant took 693 s one run earlier, so one run's runner sets
this leg's margin. Ticket T81 takes it on (Open points).

**The ticket's Verification block**, run as written at `e566519` on 2026-12-17. The lines that
carry its result, in order:

```text
Validated 60 pages and 61 canonical topics.
compared 13 SVGs under docs/ with scripts/diagrams.py
exit 0
All checks passed and the worktree is unchanged.
exit 0
quint-needed: all 7 paths skipped (5 ci-exempt, 2 deferred to CI)
verify-quint: not owed
exit 0
exit 0 (must print nothing)
```

`git status --short` printed nothing above its exit line; gate 21 reported
`check-quint: 46 helper test(s) passed`. The commits after `96b7939` change only this
ticket, T81 and `tickets/README.md`, `docs/`, and `scripts/tests/` (review T67-5's fixes and
the C03 test). `scripts/tests/**` is `defer-to-ci` in `scripts/quint-local-paths.txt`, and
`docs/**` and `tickets/**` are CI-exempt, so none is an input of the local verification.
The only later commit quotes this block, and `just check` ran on it before the push. The
same block ran at `f154bee` and at `e8e72cc` on 2026-12-17, and at
`d7821e6` on 2026-12-16, against the run at `98acde5`, and passed.

**One part on the merged scripts.** `just verify-quint-part pachinko_walk.mutants-4of4` ran at
`d7821e6` on 2026-12-16, under the positional mutant cut, before mutants were cut by cost.
It caught its 8 mutants and wrote a version-2 receipt with five digests. The join over
that one receipt refused, as it should: `no receipt for pachinko_walk.pass-1of22`.

```text
verify-quint: quint: part pachinko_walk.mutants-4of4 done in 172 s: 8 runs; a receipt, not a verdict
```

#### Departures from the ticket's text

- The base is `quint-spec`, wherever the ticket or `CONVENTIONS.md` says `main`.
- A remote Gemini agent (`gemini-4-neon-high`) built steps 2 and 3 and the merge of QM23. The
  manager (Claude) measured step 1, ran the gates and CI, applied T67-2's fixes, merged the
  base's other changes and wrote steps 4 and 5.
- The manager triaged T67-2 inline, where §14 asks for a separate subagent at size M. No finding
  was rejected.
- The tree for Apalache in this worktree was copied from a sibling worktree, since the download
  was slow. `just install-apalache` accepted it by its stamp and digest.

## Open points

T56 left `pass-shards=22` as it was and cut the mutants into three shards, which QM23
made four (27 legs), so there is no `mutants-1of1` leg; Stop 1 ruled the cut (Q3).

Step 4's CI runs, both dispatches, tested their heads: the positive run `86e7c88`, and the
negative control `8c2829e` (`86e7c88` with the limit lowered to 500 s), before QM23 and T68
were merged in. The pull request's runs are the first over the merged scripts and the 27
legs; runs `50187377968` and `50201255625` are quoted under step 5. A failing leg's
effect on `check` was run on CI at 26 legs only (the negative control). At 27 legs a static
gate 21 test pins the `check` job's failure path in its place, by ruling (review T67-5,
C03); no leg has been run red at 27.

`qm23-release-frees-other-leases` took 368 to 386 s locally on T60's model against its
339 s row. Nothing in today's cut turns on it; a later re-timing of `quint/costs.txt` may
raise the row.

**The slow mutant's margin.** The cost cut gives `qm23-release-frees-other-leases` a leg of
its own, but it cannot split one run, so that mutant sets the leg's floor. On CI its leg
took 623, 708 and 1044 s (runs `50179084591`, `50187377968` and `50201255625`), the mutant
itself 601 s in the first and 1011 s in the last; before the mutant cut it took 506 to
1046 s inside its shard. A slow runner can take `mutants-1of4` past 1170 s; the leg
then fails at `Check job elapsed ceiling`, `check` goes red, and "Re-run failed jobs" runs
that leg again. That would be a false red, not a fault in the model. By the maintainer's
ruling of 2026-12-17 (`"Open point + write T81 (Recommended)"`), ticket T81 makes the
mutant cheaper to catch without weakening what it proves.
