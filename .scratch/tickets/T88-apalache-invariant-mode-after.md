---
id: T88
title: "Evaluate search.invariant.mode=after through an allowlisted, receipt-hashed --apalache-config"
status: todo
depends_on: [T81]
parallel_with: []
branch: ticket/t88-apalache-invariant-mode-after
estimated_size: M
---

# T88: Evaluate search.invariant.mode=after through an allowlisted, receipt-hashed --apalache-config

## Context

On 2026-12-18, at T81's Step 2 Stop (`.scratch/tickets/T81-qm23-mutant-margin.md`), the
maintainer ruled `"F: release first in step (Recommended)"`, `"Gate 21 pin and a comment
(Recommended)"` and `"Write ticket T88 (Recommended)"`. Step 1's hand timings showed
Apalache's `search.invariant.mode=after` cutting the unchanged pass of
`HeldSetStableUntilLeaseEnds` from 302, 283 and 305 s to 182 s, which requires passing
`--apalache-config` to `just quint verify`. QM03 point 4 forbids that, and it opens a
config surface that the recipe and receipts must guard.

This ticket runs from and lands in `quint-spec`, not `main`: wherever
`.scratch/tickets/CONVENTIONS.md` says `main`, read `quint-spec`.

### What exists today

Checked on T81's branch over `6bde9f7`, on 2026-12-18.

- **T81 measurements (one arm64 Mac).** Run by hand at `6bde9f7`,
  `search.invariant.mode=after` took 182 s on the unchanged pass of
  `HeldSetStableUntilLeaseEnds` (against 302, 283 and 305 s in default mode, and 354,
  276 and 264 s on a scratch copy with `release` first — a single-property swing from 264
  to 354 s) and 185 s on `qm23-release-frees-other-leases` in the **old step order**
  (`release` last, against 325 and 386 s before; with `release` first in default mode it
  took 65, 76 and 80 s). No other pass, witness, canary or mutant was timed under
  `mode=after`, and runner peak memory was not measured.
- **Step order and gate 21 pin (T81).** `action step` in `quint/pachinko.qnt` lists
  `release` first in `any`, pinned by `TestStepReleaseFirstPin` in
  `scripts/tests/test_verify_quint_ceiling.py`. Both stay unless ruled otherwise.
- **What stands against a config.**
  - **QM03 point 4** (`.scratch/quint-model/QM03-verify-recipe-and-ci.md`): `run_verify`
    passes `--server-endpoint=localhost:<P>` and never `--apalache-config`, `--backend`
    or `--random-transitions`.
  - **QM19 point 4** (`.scratch/quint-model/QM19-shard-qm05-and-rebase.md`, closed
    unbuilt) recommended no `--apalache-config`: `no-deadlock`, `timeout-smt`,
    `discard-disabled`, `search.invariantFilter` and `search.transitionFilter` could, by
    their names, weaken a pass while `Canary` still fails. Its alternative was a tracked
    file whose every key the recipe checks against a list, with the canary, every witness
    and every mutant shown under the same file.
- **Model, shards, receipts and rules.** `quint/verify.txt` sets `pachinko_walk`
  `max-steps=5`, `pass-shards=22` and `mutant-shards=4` (51 properties, 11 witnesses, 42
  mutants, 27 `quint-part` legs on `ubuntu-latest`, `timeout-minutes: 30`,
  `LEG_CEILING_SECONDS = 1170`). `HeldSetStableUntilLeaseEnds` sits alone at 298 s
  (`pass-1of22`); `qm23-release-frees-other-leases` sits at 80 s sharing `mutants-1of4`
  (676 s across 169, 166, 176 and 165 s). `RECEIPT_VERSION = "2"` and
  `DIGEST_KEYS = ("model", "bounds", "costs", "runner", "helper")`, hashed before
  `quint parse` and re-checked by `recheck_inputs`. Shared rules 5 and 6
  (`.scratch/quint-model/README.md`) forbid lowering bounds or domains and require every
  property, witness, canary and mutant check to hold.

## Goal

- Measure `search.invariant.mode=after` via `--apalache-config` against default mode over
  every pass, witness, canary and mutant, plus soundness/override probes and peak memory
  (whole process tree or runner cgroup `memory.peak` beside `MemTotal` and JVM `-Xmx`).
- Decide at Step 2's Stop whether to adopt `mode=after` for passes only, for all runs,
  or not at all.
- If adopted, commit the config under `quint/`, hash it in `DIGEST_KEYS`
  (`RECEIPT_VERSION = "3"`, hashed early and re-checked by `recheck_inputs`), and strictly
  allowlist its keys and values in `scripts/verify-quint-model.py`.
- Keep `release` first in `action step` and its gate 21 pin unless ruled otherwise.

## Non-goals

- No tracked change on the ticket's branch before Step 2's Stop.
- No change to `LEG_CEILING_SECONDS` (1170 s), `timeout-minutes: 30`, bounds, domains,
  `docs/specs/pachinko.allium` or `quint/pachinko.qnt` (unless the Stop revisits `release`
  first).
- No `--backend`, no `--random-transitions`, and no config key outside the allowlist.

## Files touched

Confirm each path in step 0 and hand back any path this list lacks. Rows marked "If
adopted" apply only under Q1 option A or B; under C, only this ticket and
`.scratch/tickets/README.md` change.

| Path | Owner | Change |
| --- | --- | --- |
| `quint/apalache.json` | new | If adopted: committed Apalache config (path confirmed at Stop 2) |
| `quint/pachinko.qnt` | shared, own lines | Only if Q3 rules a change: the order of `step`'s arms and its comment |
| `scripts/verify-quint.sh` | shared, own lines | If adopted: early hash, `recheck_inputs`, allowlist check and `--apalache-config` wiring |
| `scripts/verify-quint-model.py` | shared, own lines | If adopted: strict config allowlist, new `DIGEST_KEYS` entry, `RECEIPT_VERSION = "3"`, join checks |
| `scripts/tests/test_verify_quint_model.py` | shared, own lines | If adopted: v3 receipt fixtures, mid-run config edit rechecks, runner wiring tests |
| `scripts/tests/test_verify_quint_ceiling.py` | shared, own lines | If adopted: allowlist refusals and v3 receipt checks; keep `TestStepReleaseFirstPin` unless ruled otherwise |
| `quint/costs.txt`, `quint/verify.txt` | shared, own lines | If adopted: re-timed rows with provenance (`costs.txt`) and shard comments (`verify.txt`) |
| `docs/decisions/0022-quint-model-of-the-queue.md`, `docs/decisions/0031-quint-cost-cut-and-ceiling.md` | shared, own lines | Dated notes: ruling, QM03 point 4, config contract, v3 receipts and timings/memory |
| `docs/how-to/work-with-the-specs.md`, `docs/reference/{commands,configuration,quality-gates}.md` | shared, own lines | If adopted: config file, allowlist, v3 receipts and scratch-copy requirement |
| `.scratch/tickets/README.md`, `.scratch/tickets/T88-apalache-invariant-mode-after.md` | shared / ticket | Status cell, `status:` and hand-back notes |

## Steps

Adversarial reviews follow `.scratch/tickets/CONVENTIONS.md` §14. Ask before every push,
PR, `workflow_dispatch` or CI rerun; read-only `gh` calls are authorised where named.

0. **Baseline (`plan-change` skill).** Branch `ticket/t88-apalache-invariant-mode-after`
   from `origin/quint-spec` after T81 merges, run `just initialize` and the Quint installs
   (network, authorised), quote `just check`'s last line, and confirm Context and
   `Files touched`.
1. **Measure (scratch copies under `ai_tmp/t88/`, tracked tree untouched; authorised CI
   memory probe).**
   - **Config, log and soundness probes (Quint 0.34.0 / Apalache 0.62.4):** confirm
     `--apalache-config`'s JSON schema from `just quint verify --help` and
     `verify.js`/`apalache.js`; confirm the mode from the log of every measured run, not
     from a probe alone (under `after`, `Step 0: picking a transition` comes before
     `State 0: Checking`; by default it comes after). The recipe's `run_verify` passes no
     config, so the scratch copies' must; confirm a **deadlock red control** (a scratch
     model with a deadlocking step) is still reported under `mode=after`; probe whether an
     unknown key is rejected or ignored and whether any config key can override
     `max-steps` (`checker.length`/`length`), `invariants` (`checker.inv`/`inv`), `init`
     (`checker.init`/`init`) or `step` (`checker.next`/`next`).
   - **Full local sweep (each run alone on a free loopback port, default vs `mode=after`):**
     - `Canary` (still violated on the expected step);
     - every pass (all 51 properties / 22 shards) and **three runs each** (default and
       `after`) for `HeldSetStableUntilLeaseEnds` (which swung from 264 to 354 s);
     - every witness (all 11 still reached);
     - **every mutant** (all 42 still caught by their header's named property, plus
       QM23's narrower control surviving) — required as evidence that `mode=after` finds
       faults regardless of which mode CI later uses — and **three runs each** (default
       and `after`) for `qm23-release-frees-other-leases` in the `release`-first order.
   - **Peak memory (local + `ubuntu-latest` CI):** measure peak memory of the **whole
     process tree** (JVM + Z3 children) locally and the runner's **cgroup `memory.peak`**
     on `ubuntu-latest` (never `time -l` or `-v` on `just`), beside the runner's
     **`MemTotal`** (`/proc/meminfo`) and the **JVM `-Xmx`** flag, on `pass-1of22` and a
     multi-property pass shard, plus all four mutant shards if option B is live. The
     checked-in workflow can neither pass the config nor read memory, so the CI probe is a
     throwaway branch, never merged, whose `run_verify` passes the config and whose
     `quint-part` job prints the readings. Ask before pushing it and before each dispatch.
   - Put one commit-headed table in `ai_tmp/t88/` and paste it in full at Step 2.
2. **Stop before any tracked change.** Put Step 1's table and three questions (one
   recommendation each) to the maintainer:
   - **Q1. Adoption and scope (A or B reverses QM03 point 4):**
     - **A. Passes (and their canary) in `mode=after`; mutants and witnesses in default
       `before`.** Step 1's sweep shows the canary, every witness and every mutant once
       under the same file; CI does not repeat that for witnesses and mutants, so one
       added later is not shown under `after`. Mutants in `before` stay cheap: `release`
       first catches `qm23-release-frees-other-leases` in 65 to 80 s.
     - **B. Every `verify` run in `mode=after`.** CI repeats that showing on every run;
       viable only if every mutant shard keeps wide margin under 1170 s and runner RAM.
     - **C. Close without adopting.** Keep QM03 point 4 standing.
   - **Q2. Config, allowlist and receipt v3 (if A or B):** commit `quint/apalache.json`
     (refusing missing, symlink, non-regular, NUL, CR); allowlist only
     `search.invariant.mode = "after"` in `scripts/verify-quint-model.py` (refusing
     unknown keys, duplicate JSON keys, `search.invariantFilter`,
     `search.transitionFilter`, `no-deadlock`, `checker.no-deadlock`, `timeout-smt`,
     `discard-disabled`, and any key that can override `max-steps`/`length`,
     `invariants`/`inv`, `init` or `next`/`step`); add its digest key to `DIGEST_KEYS`,
     bump `RECEIPT_VERSION` to `"3"`, hash early before `quint parse` and re-check in
     `recheck_inputs`.
   - **Q3. `release` first in `action step` and its gate 21 pin (if B):** keep both
     unchanged (recommended) unless ruled otherwise. Under A and C the mutants run in
     default mode, which needs the order. Under B, reverting it first needs
     `qm23-release-frees-other-leases` timed in the old order under `after`: T81 has one
     run, 185 s.
3. **Red, then green (`tdd` skill; under C skip to step 5).**
   - Red first: gate 21 tests in `scripts/tests/test_verify_quint_ceiling.py` and
     `scripts/tests/test_verify_quint_model.py` for every Q2 allowlist refusal (plus
     symlink, NUL, CR), v2 and mid-run config-edit refusals, runner `--apalache-config`
     wiring on ruled run kinds only (never `--backend` or `--random-transitions`), and
     `TestStepReleaseFirstPin` kept green.
   - Implement config, helper, runner, `costs.txt`, `verify.txt`, decisions 0022 and 0031
     (recording QM03 point 4's reversal), and handbook pages in `Files touched`.

   **Adversarial review** (`.scratch/tickets/CONVENTIONS.md` §14): whole diff, both lenses.
4. **Prove it in CI (if A or B).** Authorised branch runs recording URL, tested commit,
   slowest pass and mutant legs, and the `quint` join line (`97 runs, 27 receipts`). The
   memory readings are Step 1's probe's; the checked-in job prints none.
5. **Close.** Merge `origin/quint-spec`, run `just check` and `## Verification`, set
   `status: done` here and in `.scratch/tickets/README.md`, and write hand-back notes
   quoting Step 1's table, Step 2's ruling verbatim, and commit-headed verification/CI
   results.

   **Adversarial review** (`.scratch/tickets/CONVENTIONS.md` §14), closing checkpoint:
   whole diff against `origin/quint-spec`, both lenses, before the final commit.

## Acceptance criteria

- Step 1's table (51 properties, three runs each for `HeldSetStableUntilLeaseEnds` and
  `qm23-release-frees-other-leases`, 11 witnesses, `Canary`, all 42 mutants under
  `mode=after`, deadlock red control, log-mode/override probes, and process-tree / cgroup
  `memory.peak` beside `MemTotal` and `-Xmx`) and Step 2's ruling are quoted verbatim.
- QM03 point 4's reversal is recorded in decisions 0022 and 0031 if adopted, or the point
  is confirmed standing under C.
- If adopted: committed config hashed in `DIGEST_KEYS` (`RECEIPT_VERSION = "3"`, early
  hash + `recheck_inputs`), allowlist pinned in gate 21 refusing every Q2 key class, and
  all checks pass locally and in CI under 1170 s, with Step 1's CI memory readings under
  runner RAM.
- `release` stays first in `action step` and pinned by gate 21 unless Step 2 ruled
  otherwise.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing.

## Verification

```bash
set -o pipefail
just check-quint; echo "exit $?"
just check-docs; echo "exit $?"
just check; echo "exit $?"
if v=$(just quint-needed branch quint-spec) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

## Open points
