---
title: "Decision 0031: Cut Quint pass and mutant shards by measured cost and enforce the 20-minute ceiling in CI"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_quint_cost_cut]
requires: []
---

# Decision 0031: Cut Quint pass and mutant shards by measured cost and enforce the 20-minute ceiling in CI

> **Status: accepted (ruled 2026-12-15 under `tickets/T67-quint-leg-ceiling.md`, Stop 1).**
> Supersedes [decision 0022](0022-quint-model-of-the-queue.md)'s positional cut for pass
> shards and records how decision 0022's 20-minute per-job ceiling is enforced in CI.
>
> **Amended 2026-12-16 (`tickets/T67-quint-leg-ceiling.md`, pull request #112):**
> supersedes decision 0022's positional cut for mutant shards too, renames
> `quint/property-costs.txt` to `quint/costs.txt` holding both `property` and `mutant`
> rows under the same `costs` digest key, and records the 140 s setup reading seen in CI
> run `49948644133`. Ruling: `"Cut mutants by cost in #112 (Recommended)"`.
>
> **Amended 2026-12-18 (`.scratch/tickets/T81-qm23-mutant-margin.md`, Step 2 Stop):**
> puts `release` first in `action step`'s `any` in `quint/pachinko.qnt` (the same
> non-deterministic choice, reaching `qm23-release-frees-other-leases`'s step-5 fault
> before Apalache proves ten healthy transitions), updates its `quint/costs.txt` row
> from 339 to 80 s (measured locally at `6bde9f7` in 65, 76 and 80 s against 325 and
> 386 s before, dearest kept; 42 mutants now sum to 676 s across shards of 169, 166, 176
> and 165 s, no longer alone), pins `release` as arm 0 of `step`'s `any` in gate 21
> (`scripts/tests/test_verify_quint_ceiling.py`), and opens
> `.scratch/tickets/T88-apalache-invariant-mode-after.md` to evaluate
> `search.invariant.mode=after` through `--apalache-config`. Rulings:
> `"F: release first in step (Recommended)"`, `"Gate 21 pin and a comment (Recommended)"`,
> `"Write ticket T88 (Recommended)"`.

## Context

[Decision 0022](0022-quint-model-of-the-queue.md) set "a ceiling of under 20 minutes per
job: a change that brings any job to 20 minutes or more stops and reports rather than
lowering a bound, dropping a run or raising the limit", inside `timeout-minutes: 30` on
CI's `quint-part` and `quint` jobs. Until T67, nothing enforced the 20-minute limit: three
of the four legs of 1200 s or more across the 60 CI runs sampled on 2026-12-15 finished
green (`48870564840` `pass-5of10` at 1663 s job / 1558 s verify; `48904092337` `pass-6of16`
at 1228 s job / 1183 s verify; and `49665307573` `mutants-1of1` at 1343 s job / 1240 s
verify, before T56 split mutants into three shards). Only a leg past 30 minutes was
cancelled (`48697478673` `pass-2of10` at 2100 s), with no receipt and no finding.

Across those 60 runs (807 green legs), whole-job overhead (job `completedAt - startedAt`
less the `just verify-quint-part` step) had median 38 s and maximum 116 s; across the 285
legs on T56's `pixi-only` setup (ten commits), overhead had median 17 s and maximum 25 s
in that sample. Later, on 2026-12-16, pull request #112 run `49948644133` leg
`pass-17of22` spent 140 s in setup, so 25 s is no longer the largest setup time seen, and
the last-step ceiling measured that leg whole (which is the reason for measuring the job
from its first step before checkout rather than only the verify step). A receipt's
`seconds` matched its verify step within 1 s across 103 receipts. On eleven runs using
T56's setup, the slowest leg of a run took 695 to 1018 s whole-job (median 814 s). It was
`pass-17of22` (637 to 1018 s, median 814 s) in seven of them, that leg varying by up to
1.6 times from run to run, and `pass-22of22` (468 to 812 s, median 615 s) or `pass-3of22`
in the rest. Mutant shards took at most 389 s before QM23 landed, witnesses at most
330 s, and the `quint` join job at most 51 s.

Under decision 0022's positional cut (`((j - 1) mod n) + 1`), inserting a property in
Allium section order shifted every following property's shard and stacked expensive
properties together (which happened in T48 at 10 shards and again after T46 at 16 shards,
and led T52 to append its three new properties at the end of `quint/pachinko.qnt` to avoid
reshuffling the existing 44). Across all 47 measured properties (44 timed on one arm64 Mac
at `328b143` in T48, plus T52's three new properties timed at `1d46a5f`), the slowest
shard at `pass-shards=22` sums to 431 s by position against 298 s by greedy cost-aware
dealing (`HeldSetStableUntilLeaseEnds` alone).

During Stop 1, an outside review (Codex Sol, `gpt-6.2-sol`) agreed on the ceiling
placement, the 1170 s limit and gate 21's test file, and advised keeping the positional
cut until repeated CI runs show a gain. The maintainer ruled for the cost-aware cut on
condition that CI proves it: if T67's CI run does not make the slowest leg faster, the cut
goes back to the maintainer. In T67's run `49710397010` the slowest leg (`pass-1of22`) took
648 s, under the slowest leg of every one of the eleven positional runs, and on 2026-12-15
the maintainer ruled: "Keep the cost cut (Recommended)". A second full matrix under the
cost cut, the first attempt of the negative control `49725454507`, had a slowest leg of
713 s (`pass-2of22`): under the positional median, though not under the best positional run
(695 s).

After QM23 merged into `quint-spec` (`394122c`), the positional mutant cut developed the
same skew: on CI, `mutants-3of4` took 720 to 1354 s (`943 s` on pull request #112, `1354 s`
on `quint-spec` run `49737579334`). One mutant, `qm23-release-frees-other-leases`, took
506 to 1046 s of that leg while the other seven mutants in its positional shard added 200
to 290 s. Measured locally in the whole run at `98acde5` (one arm64 Mac, one run), the 33
mutants ran from 11 to 339 s (781 s in all), with `qm23-release-frees-other-leases` at
339 s and every other mutant at 11 to 21 s. Dealing mutants by cost at `mutant-shards=4`
put `qm23-release-frees-other-leases` alone (`339 s`) and split the remaining 32 into
shards summing to 151, 140 and 151 s. On 2026-12-16 the maintainer ruled: `"Cut mutants
by cost in #112 (Recommended)"`.

Isolating `qm23-release-frees-other-leases` could not split one run: across six CI runs
alone, the mutant took 493, 536, 685, 736, 935 and 1011 s (while CI over local for the
other 41 mutants had median 1.8 and worst 3.0), leaving little margin under 1170 s.
Profiling under `.scratch/tickets/T81-qm23-mutant-margin.md` at `6bde9f7` found the
cause: Apalache checks each invariant after each symbolic transition in the order of
`action step`'s `any`. `release` was transition 11, the last of 12, so on the mutant the
checker first proved `HeldSetStableUntilLeaseEnds` for the ten healthy transitions at
step 5 and only then checked `release` and found the fault. Moving `release` first in
`step`'s `any` (a non-deterministic choice, semantically identical in any order) cut the
mutant locally through the recipe from 325 and 386 s to 65, 76 and 80 s while keeping
`HeldSetStableUntilLeaseEnds` and the bound of 5 unchanged (against 135, 137 and 140 s
naming `effect_ReleaseRequeuesPocket`, and 363 and 417 s for two re-encodings run by hand
on the patched copy). Running `search.invariant.mode=after` by hand took 185 s on the
mutant and cut the unchanged pass of `HeldSetStableUntilLeaseEnds` from 302, 283 and
305 s to 182 s; that option requires `--apalache-config` and is evaluated separately
under `.scratch/tickets/T88-apalache-invariant-mode-after.md`. On 2026-12-18 the
maintainer ruled: `"F: release first in step (Recommended)"`, `"Gate 21 pin and a comment
(Recommended)"` and `"Write ticket T88 (Recommended)"`.

## Decision

**Job elapsed-time ceiling (1170 s) as the last step of both Quint CI jobs.**

- The first step of both `quint-part` and `quint` in `.github/workflows/ci.yml`, before
  `actions/checkout`, writes `date +%s` to `$RUNNER_TEMP/quint-job-start`.
- In `quint-part`, `actions/upload-artifact` sets `overwrite: true` so "Re-run failed
  jobs" replaces an attempt-1 receipt cleanly when a noisy runner trips the ceiling, and
  the ceiling step runs after the receipt upload so the receipt and its `seconds` survive a
  ceiling failure.
- The last step of both `quint-part` and `quint` runs
  `just check-quint-ceiling <name> "$RUNNER_TEMP/quint-job-start"`, which invokes
  `scripts/verify-quint-model.py ceiling`. The helper holds the limit as a named constant,
  `LEG_CEILING_SECONDS = 1170` (1200 s less a 30 s buffer for GitHub's own job setup and
  post steps; a buffer, not a guarantee that GitHub's setup and post steps cannot exceed
  30 s — setup inside the job itself already reached 140 s on `#112` run `49948644133`
  `pass-17of22`, which the step measured whole). It refuses a missing, symlinked,
  non-regular, empty, malformed or future start time and any elapsed time `>= 1170`, and
  prints the part or job name, elapsed seconds and limit when it passes and when the
  elapsed time is refused (an unusable start-time file is refused with its own reason).
- Neither the start-time step nor the ceiling step carries `if:` or `continue-on-error`.
  `scripts/tests/test_verify_quint_ceiling.py`, run by gate 21 (`just check-quint`), pins
  both steps, their order, `overwrite: true` and the absence of `if:` and
  `continue-on-error` on `.github/workflows/ci.yml`, closing silent removal in `just check`
  and CI's `documents` job.
- Local runs (`just verify-quint`, `just verify-quint-part` and `just verify-quint-join`)
  never run the CI ceiling check and are unaffected.

**Cost-aware pass and mutant cuts from `quint/costs.txt`.**

- `quint/costs.txt` (renamed from `quint/property-costs.txt` on 2026-12-16) sits beside
  `quint/verify.txt` and lists `property <name> <seconds>` and `mutant <slug> <seconds>`
  rows, exactly one space between fields, positive whole numbers from 1 up, no duplicates
  within a kind (`#` comments and blank lines allowed). It was seeded with all 47
  properties (44 from T48 at `328b143`, keeping T48's figures for
  `PublishRefusals_RankOutOfRange` at 56 s and `HeldSetStableUntilLeaseEnds` at 298 s,
  plus T52's three appended properties at `1d46a5f`: `PublishRefusals_EqualRank` 140 s,
  `LeaseActionRefusals_LeaseNotActive` 75 s and `LeaseActionRefusals_LeaseNotYours` 69 s)
  and all 33 mutants measured locally in the whole run at `98acde5` (one arm64 Mac, one
  run; `qm23-release-frees-other-leases` at 339 s and the remaining 32 from 11 to 21 s).
  On 2026-12-17, after T60's merge, T67 added rows for T60's four properties (69 to
  122 s) and nine mutants (12 to 23 s), each timed alone on the merged model at `cf32c8a`,
  so the table measures all 51 properties and 42 mutants. On 2026-12-18, under T81, after
  putting `release` first in `action step`'s `any`, `qm23-release-frees-other-leases` was
  re-timed through the recipe at `6bde9f7` (65, 76 and 80 s; dearest kept) and its row
  moved from 339 to 80 s, so the 42 mutants sum to 676 s and deal across `mutant-shards=4`
  into shards summing to 169, 166, 176 and 165 s (8, 11, 12 and 11 patches, with
  `qm23-release-frees-other-leases` sharing `mutants-1of4` rather than sitting alone).
- `scripts/verify-quint-model.py cut --costs <costs-file>` (for properties) and
  `cut --slugs --costs <costs-file> [--all-slugs <all-slugs-file>]` (for mutants) read and
  validate the file — refusing a missing file, a symlink or non-regular file, NUL bytes,
  carriage returns, an empty or comments-only file, a malformed line, a cost that is not a
  whole number from 1 up, a duplicate within a kind, a `property` row that names no checked
  property of `pachinko` (including `Canary`), or (in the whole run, every mutants part,
  the join, and gate 21's test over the real tree) a `mutant` row that names no patch in
  `mutants/`. Pass and witnesses parts read no patch and need not check `mutant` rows
  against `mutants/`.
- Both cuts use the same deterministic `cost_cut` function: any checked property absent
  from `costs.txt` counts as the dearest `property` row, and any mutant slug absent from
  `costs.txt` counts as the dearest `mutant` row of that instance (or 1 if that instance
  has no measured mutant row). Items are sorted by cost descending then input order (source
  order for properties, sorted slug order for mutants), each is dealt to the shard with the
  smallest running total then lowest shard number (`1..n`), and each shard file is written
  in input order. Because every weight is at least 1 and `n` is at most the item count, no
  shard is ever empty.
- Every mode of `scripts/verify-quint.sh` uses `cut --costs` for pass shards, and the
  whole run, the join and every mutants part also use `cut --slugs --costs` for mutant
  shards (pass and witnesses parts cut no mutants), and `join --costs` (the only `join`
  form the helper accepts) independently verifies every pass shard and every mutant shard
  in the cut directories matches the cost cut. `pass-shards` stays `22` and
  `mutant-shards` stays `4`.
- Two decision 0022 properties stay intact: nobody lists a shard by hand (the table records
  per-item measured weights, never shard assignments, and moving `pass-shards` or
  `mutant-shards` re-packs automatically), and `partition` remains completely independent
  of `cut` (it reads only the full list and the shard files; the join proves from the
  receipts that every property and every mutant ran once).

**Release first in `action step`, pinned by gate 21 (2026-12-18).**

- In `quint/pachinko.qnt`, `action step` places `release` as the first arm of its `any`,
  with a comment above `step` explaining why: Apalache proves each property transition by
  transition in `any` order, `qm23-release-frees-other-leases` is reached only at the
  bound of 5 via a release, the non-deterministic choice is unchanged in any order, and
  gate 21 pins the order. Locally at `6bde9f7` under this order, the unchanged pass of
  `HeldSetStableUntilLeaseEnds` took 354, 276 and 264 s (against 302, 283 and 305 s
  before), QM23's narrower control still survived (458 s), and the patched copy still
  held at 4 steps (46 s).
- `scripts/tests/test_verify_quint_ceiling.py` reads `quint/pachinko.qnt` via
  `just quint parse` JSON (sharing the parse helper with `read_model_lists`, never
  matching source text) and pins that the first arm of the unique dispatch `any` in
  `action step` of module `pachinko` directly calls `release`. Only arm 0 is pinned, so
  later tickets can append or reorder later actions; missing `step`, missing `any`,
  multiple `any` blocks at the dispatch level, a first arm naming `release` only inside
  another call or nested `any`, or any unreadable AST shape fails closed.
- Further margin on pass legs through Apalache's `search.invariant.mode=after` and an
  allowlisted, receipt-hashed `--apalache-config` is deferred to
  `.scratch/tickets/T88-apalache-invariant-mode-after.md`; `release` first and its gate 21
  pin stay unless the maintainer rules otherwise there.

**Receipt format version 2 and `costs` digest.**

- `DIGEST_KEYS` keeps `costs` beside `bounds` (`model`, `bounds`, `costs`, `runner`,
  `helper`), so every receipt carries the SHA-256 of `<dir>/costs.txt` (one file and one
  digest key for both property and mutant costs) and the join refuses receipts made under
  a different cost table. All five fixed inputs are hashed early before `quint parse` and
  before reading `verify.txt` or `costs.txt`, and `recheck_inputs` re-checks all five
  digests before every `write-receipt` (part and whole) and before the join prints its
  verdict, refusing a cost table that changed between its first hash and that recheck (an
  edit made after the last recheck is not seen, as the header of `scripts/verify-quint.sh`
  records).
- Receipt format version stays `verify-quint-receipt 2` (bumped from version 1 when `costs`
  joined `DIGEST_KEYS`), so version-1 receipts are refused cleanly at line 1.
- Scratch copies of `quint/` passed as `<dir>` to `just verify-quint`,
  `just verify-quint-part` or `just verify-quint-join` must include `costs.txt` beside
  `verify.txt`.

**Helper unit tests under gate 21 (`just check-quint`).**

- `scripts/tests/test_verify_quint_ceiling.py` holds the offline standard-library unit
  tests for the ceiling subcommand, `.github/workflows/ci.yml`'s wiring (the ceiling
  steps, and the `check` job's failure path, which a failed Quint job turns red), the cost-aware
  pass and mutant cuts, cost-file refusals, the real tree's property and mutant tables
  (the properties read as the runner reads them, through `just quint parse` and the
  helper's `lists`, and cut and partitioned for each instance's `pass-shards`, 1 when
  `quint/verify.txt` gives none; each instance's patches cut and partitioned as the runner
  cuts them; the dearest mutant is checked alone only where the table measures every slug
  and the cut guarantees it, and a fixed fixture proves that a dominant mutant sits
  alone), the `action step` first-arm pin (`release` first in `any`, read from
  `just quint parse` JSON), version-2 receipts with the
  `costs` digest, and gate 21's discovery, beside
  `scripts/tests/test_verify_quint_model.py` (added by QM23 for mutant shards, join
  checks, mid-run digest rechecks and gate 21's test runner guards).
- `scripts/check-quint.sh` (gate 21) runs `scripts/tests/test_verify_quint*.py` with
  `TMPDIR="${TMPDIR:-/tmp}" python -I -B`, failing on a non-writable or worktree `TMPDIR`,
  a symlink or non-regular test file, a non-module filename, either
  `scripts/tests/test_verify_quint_ceiling.py` or
  `scripts/tests/test_verify_quint_model.py` missing or yielding no test, zero tests run,
  or any failure, error, skip, expected failure or unexpected success, while leaving
  `test_ci_quint_exempt.py` to gate 22 (`just test-ci-changes`).

## Consequences

- A `quint-part` leg or `quint` join job that gets to its last step at 1170 s or more fails
  there and turns `check` red, naming the job or part, elapsed seconds and limit. The check
  does not interrupt a run: a solver still going at 1170 s runs on until it returns or the
  30-minute timeout cancels the job, and a step that fails earlier fails the job before the
  check. A leg the check fails keeps its uploaded receipt intact, and "Re-run failed jobs"
  re-runs only the failed leg.
- New properties can be placed in Allium section order in `quint/pachinko.qnt` and new
  mutants added under `quint/mutants/` without triggering positional collisions; an
  unmeasured new property defaults conservatively to the dearest listed property cost, and
  an unmeasured new mutant defaults conservatively to the dearest listed mutant cost of
  its instance (or 1 if that instance has no measured `mutant` row), until measured.
- The 30 s buffer is not a guarantee: if GitHub's own job setup and post steps outside the
  job's steps ever take more than 30 s on a leg that finishes just below 1170 s measured,
  whole-job time can still cross 1200 s. Setup time inside the job's steps (such as the
  140 s seen on `#112` run `49948644133` `pass-17of22`) is measured by the ceiling step.
- `quint/costs.txt` can grow stale as the model changes, and single-item Mac timings only
  approximate multi-item CI shard runtimes (pass shards share transition-system encoding
  and include `Canary`; mutant runtimes vary across CI runners). Staleness never affects
  soundness (the partition guard holds every property and every mutant to run once); if
  drift ever pushes a leg to 1170 s, the ceiling catches it before merge.
- Receipts carry a fifth digest line under format version 2, refusing version-1 receipts,
  and every scratch `<dir>` copy must carry `costs.txt`.
- Codex Sol (`gpt-6.2-sol`) dissented on moving off the positional pass cut before repeated
  CI runs proved a gain. T67 has two CI readings for pass legs, 648 and 713 s, against a
  positional median of 814 s: a gain, from few runs. For mutants, CI already showed the
  positional cut crossing 1200 s (`mutants-3of4` at up to 1354 s, with
  `qm23-release-frees-other-leases` alone taking 506 to 1046 s).

## What would reopen this

- Later CI runs on a comparable model whose slowest `quint-part` pass leg is no faster than
  the positional cut's (695 to 1018 s, median 814 s), or whose slowest mutant leg still
  reaches 1170 s under the mutant cost cut.
- GitHub's own setup and post steps routinely exceeding the 30 s buffer and letting jobs
  finish at 1200 s or more despite passing the 1170 s step.
- A single property's or single mutant's CI leg approaching 1170 s on its own (before T81,
  `qm23-release-frees-other-leases` reached 493 to 1011 s alone across six CI runs and up
  to 1046 s inside a positional shard), where re-sharding cannot help without a ruling
  under decision 0022.
- A later mutant reached only at the bound whose fault lies in another action than
  `release` (which putting `release` first cannot bring forward), or an Apalache version
  that orders symbolic transitions otherwise than `action step`'s `any`.
- A maintainer ruling under `.scratch/tickets/T88-apalache-invariant-mode-after.md` to
  adopt `search.invariant.mode=after` through an allowlisted, receipt-hashed
  `--apalache-config`, or to change `pass-shards` from 22 or `mutant-shards` from 4.

## Related pages

- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Decision 0028: Skip CI's Quint jobs only when every changed path is exempt](0028-ci-quint-exempt-paths.md)
- [Quality gates](../reference/quality-gates.md)
- [Commands](../reference/commands.md)
- [Configuration](../reference/configuration.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
