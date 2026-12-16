---
title: "Decision 0031: Cut Quint pass shards by measured cost and enforce the 20-minute ceiling in CI"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_quint_cost_cut]
requires: []
---

# Decision 0031: Cut Quint pass shards by measured cost and enforce the 20-minute ceiling in CI

> **Status: accepted (ruled 2026-12-15 under `tickets/T67-quint-leg-ceiling.md`, Stop 1).**
> Supersedes [decision 0022](0022-quint-model-of-the-queue.md)'s positional cut for pass
> shards (mutant shards stay cut by position) and records how decision 0022's 20-minute
> per-job ceiling is enforced in CI.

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
legs on T56's `pixi-only` setup (ten commits), overhead had median 17 s and maximum 25 s.
A receipt's `seconds` matched its verify step within 1 s across 103 receipts. On eleven
runs using T56's setup, the slowest leg of a run took 695 to 1018 s whole-job (median
814 s). It was `pass-17of22` (637 to 1018 s, median 814 s) in seven of them, that leg
varying by up to 1.6 times from run to run, and `pass-22of22` (468 to 812 s, median 615 s)
or `pass-3of22` in the rest. Mutant shards took at most 389 s, witnesses at most 330 s,
and the `quint` join job at most 51 s.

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
  post steps; a buffer informed by the 25 s observed `pixi-only` maximum, not a guarantee
  that GitHub's setup and post steps cannot exceed 30 s). It refuses a missing, symlinked,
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

**Cost-aware pass cut from `quint/property-costs.txt`.**

- `quint/property-costs.txt` sits beside `quint/verify.txt` and lists `<property> <seconds>`
  lines (positive whole numbers from 1 up; `#` comments and blank lines allowed). The
  initial table holds all 47 properties from one arm64 Mac at two trees: T48's 44
  properties at `328b143` (keeping T48's figures for `PublishRefusals_RankOutOfRange` at
  56 s and `HeldSetStableUntilLeaseEnds` at 298 s, which T52 timed again) and T52's three
  appended properties at `1d46a5f` (`PublishRefusals_EqualRank` 140 s,
  `LeaseActionRefusals_LeaseNotActive` 75 s and `LeaseActionRefusals_LeaseNotYours` 69 s).
- `scripts/verify-quint-model.py cut --costs <costs-file>` reads and validates the file —
  refusing a missing file, a symlink or non-regular file, NUL bytes, carriage returns, an
  empty or comments-only file, a malformed line, a cost that is not a whole number from 1
  up, a duplicate property name, or a name that is not a checked property of `pachinko`
  (including `Canary`).
- The cut is deterministic: any checked property absent from `property-costs.txt` counts as
  the dearest listed cost (`max(costs)`), properties are sorted by cost descending then
  source order, each is dealt to the shard with the smallest running total then lowest
  shard number (`1..n`), and each shard file is written in source order. Because every
  weight is at least 1 and `n` is at most the property count, no shard is ever empty.
- Whole, part and join modes in `scripts/verify-quint.sh` all use `cut --costs`, and
  `join --costs` (the only `join` form the helper accepts) independently verifies every
  pass shard in the cut directory matches the cost cut. `pass-shards` stays `22`. Mutant
  slugs stay cut by position (`cut --slugs`, `mutant-shards=4` after QM23).
- Two decision 0022 properties stay intact: nobody lists a shard by hand (the table records
  per-property measured weights, never shard assignments, and moving `pass-shards` re-packs
  automatically), and `partition` remains completely independent of `cut` (it reads only the
  full property list and the shard files; the join proves from the receipts that every
  property ran once).

**Receipt format version 2 and `costs` digest.**

- `DIGEST_KEYS` gains `costs` beside `bounds` (`model`, `bounds`, `costs`, `runner`,
  `helper`), so every receipt carries the SHA-256 of `<dir>/property-costs.txt` and the
  join refuses receipts made under a different cost table. All five fixed inputs are
  hashed early before `quint parse` and before reading `verify.txt` or
  `property-costs.txt`, and `recheck_inputs` re-checks all five digests before every
  `write-receipt` (part and whole) and before the join prints its verdict, refusing a
  cost table modified during a run.
- Because adding a fifth fixed digest line changes the receipt header layout, the receipt
  format version line bumps from `verify-quint-receipt 1` to `verify-quint-receipt 2`, so
  version-1 receipts are refused cleanly at line 1.
- Scratch copies of `quint/` passed as `<dir>` to `just verify-quint`,
  `just verify-quint-part` or `just verify-quint-join` must include `property-costs.txt`
  beside `verify.txt`.

**Helper unit tests under gate 21 (`just check-quint`).**

- `scripts/tests/test_verify_quint_ceiling.py` holds the offline standard-library unit
  tests for the ceiling subcommand, `.github/workflows/ci.yml`'s wiring, the cost-aware cut
  and cost-file refusals, version-2 receipts with the `costs` digest, and gate 21's
  discovery, beside `scripts/tests/test_verify_quint_model.py` (added by QM23 for mutant
  shards, join checks, mid-run digest rechecks and gate 21's test runner guards).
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
- New properties can be placed in Allium section order in `quint/pachinko.qnt` without
  triggering positional collisions; an unmeasured new property defaults conservatively to
  the dearest listed cost and lands in a light shard until measured.
- The 30 s buffer is not a guarantee: if GitHub's own job setup and post steps ever take
  more than 30 s on a leg that finishes just below 1170 s measured, whole-job time can
  still cross 1200 s.
- `quint/property-costs.txt` can grow stale as the model changes, and single-property Mac
  timings only approximate multi-property CI shard runtimes (which share transition-system
  encoding and include `Canary`). Staleness never affects soundness (the partition guard
  holds every property to run once); if drift ever pushes a leg to 1170 s, the ceiling
  catches it before merge.
- Receipts carry a fifth digest line under format version 2, refusing version-1 receipts,
  and every scratch `<dir>` copy must carry `property-costs.txt`.
- Codex Sol (`gpt-6.2-sol`) dissented on moving off the positional cut before repeated CI
  runs proved a gain. T67 has two CI readings, 648 and 713 s, against a positional median
  of 814 s: a gain, from few runs.

## What would reopen this

- Later CI runs on a comparable model whose slowest `quint-part` leg is no faster than the
  positional cut's (695 to 1018 s, median 814 s).
- GitHub's own setup and post steps routinely exceeding the 30 s buffer and letting jobs
  finish at 1200 s or more despite passing the 1170 s step.
- A single property's CI leg approaching 1170 s on its own, where re-sharding cannot help
  without a ruling under decision 0022.
- A maintainer ruling to change `pass-shards` from 22 or to move mutant shards off their
  positional cut.

## Related pages

- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Decision 0028: Skip CI's Quint jobs only when every changed path is exempt](0028-ci-quint-exempt-paths.md)
- [Quality gates](../reference/quality-gates.md)
- [Commands](../reference/commands.md)
- [Configuration](../reference/configuration.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
