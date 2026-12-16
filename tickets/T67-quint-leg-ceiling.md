---
id: T67
title: "Keep every Quint CI leg under decision 0022's 20-minute ceiling without a hand check"
status: todo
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
  the join's checks stay as they are, apart from the ceiling.
- No change to T56's change-set logic.

## Files touched

The builder confirms each path in step 0 against what T56 merged, and hands back any path
this list lacks.

| Path | Owner | Change |
| --- | --- | --- |
| `.github/workflows/ci.yml` | shared, own lines | The ceiling where Stop 1 puts it: a step timeout, a start-time step plus post-upload ceiling step (with `overwrite: true` on `upload-artifact`), or the join's input; plus a test step in `documents` if Stop 1 adds a new gate |
| `Justfile` | shared, own lines | Any new recipe the ceiling check or test gate runs, and updated `verify-quint*` comments |
| `scripts/verify-quint-model.py` | shared, own lines | A tested elapsed-time ceiling subcommand (option (c)) or the join's single-part ceiling check (option (b)); a cost-aware cut only if Stop 1 asks for one |
| `scripts/verify-quint.sh` | shared, own lines | Only if Stop 1 puts the ceiling in the join or rules a cost-aware cut |
| `scripts/check-quint.sh` | shared, own lines | Run `scripts/tests/test_verify_quint*.py` under gate 21, if Stop 1 puts the helper tests in gate 21 before QM23 merges |
| `pyproject.toml` | shared, own lines, only if Stop 1 adds a new gate recipe | Add the new test recipe to `[tool.biscuit-games-tooling].recipes` |
| `quint/property-costs.txt` | new, only if Stop 1 rules a cost-aware cut | Measured per-property cost table read by the helper under decision 0031 |
| `scripts/tests/test_verify_quint_ceiling.py` (or `scripts/tests/test_verify_quint_model.py`, per Stop 1) | new / shared | Red, then green, tests for the ceiling (at the limit and over it refused, a second under it accepted, fail-closed edge cases, and `ci.yml` wiring if option (c)) and cost-aware cut if ruled |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | A dated note: how the ceiling is enforced |
| `docs/decisions/0031-*.md`, `docs/decisions/README.md`, `docs/manifest.yml` | new / own lines, only if Stop 1 rules a cost-aware cut | Decision 0031 (reserved by T48 for T67), which supersedes 0022's positional cut |
| `docs/reference/quality-gates.md`, `docs/reference/commands.md`, `docs/reference/configuration.md`, `docs/project/repository-map.md` | shared, own lines | The ceiling's row (`quint-part`'s `(finishing under twenty)` text), any new recipe or gate, the helper/cost-table descriptions, and the new test file in the map |
| `docs/how-to/work-with-the-specs.md` | shared, own lines, only if Stop 1 puts the ceiling in `verify-quint-join` or adds a cost table | Document local-join ceiling behaviour or cost-table maintenance |
| `.agents/skills/fix-quality/SKILL.md`, `.agents/skills/spec-change/SKILL.md` | shared, own lines, only if Stop 1 expands gate 21 before QM23 merges or adds a new gate | Update the gate failure dispatch and `check-quint` description |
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
   - A dispatch on the branch shows every leg green under the ceiling.
   - A negative control shows the ceiling fail: lower the ceiling for one throwaway
     commit, and say in the hand-back that it was reverted.
5. **Close.** Set `status: done` here and in `tickets/README.md`, and write the hand-back
   notes. Before the closing review, fetch and merge `origin/quint-spec`, and run
   `just check`, plus `just verify-quint` if `quint/` or the Quint scripts changed.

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
# If quint/ or the Quint scripts changed:
# just verify-quint; echo "exit $?"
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
  `mutants-1of1` leg any more, so the second open point below is answered.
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
1.6 times from run to run. The join job took 51 s at most.

**What a cost-aware cut would give**, from T48's 44 single-property times at `328b143`
(one Mac, 5197 s in all, the dearest 298 s), summing each shard:

| `pass-shards` | 16 | 18 | 20 | 22 | 24 | 26 |
| --- | --- | --- | --- | --- | --- | --- |
| Positional cut, slowest shard (s) | 520 | 528 | 612 | 397 | 446 | 374 |
| Dearest first, each to the lightest shard, slowest shard (s) | 354 | 319 | 298 | 298 | 298 | 298 |

`pass-17of22` is the positional cut's slowest shard there (397 s) and CI's too. These are
sums of times alone, not shard runs.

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

**MANAGER TO RUN (step 3):**

- `just check-quint`
- `just check-docs`
- `just check-agents`
- `just check`
- `just verify-quint` (when gating the Quint script/cost-table change)
- Adversarial review `T67-1` (`CONVENTIONS.md` §14)

### Adversarial review (T67-1)

MANAGER TO RUN.

### The CI runs (step 4)

MANAGER TO RUN (positive dispatch and negative control, each after maintainer
authorisation).

### Verification output (step 5)

MANAGER TO RUN.

## Open points

- Whether T56's Stop 1 has already moved the shard count or the cut. Read what T56
  merged before step 1.
- The `mutants-1of1` leg took 977 s on T48's run, against 709 s at the base, and grows
  with every mutant. Whether it needs a shard count of its own is a question for Stop 1.
