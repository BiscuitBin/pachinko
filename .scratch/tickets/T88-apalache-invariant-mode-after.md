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
(Recommended)"` and `"Write ticket T88 (Recommended)"`. T81 solved
`qm23-release-frees-other-leases`'s margin under CI's 1170 s ceiling by moving `release`
first in `action step`'s `any`, while step 1's hand measurements also showed that
Apalache's `search.invariant.mode=after` cut the unchanged pass of
`HeldSetStableUntilLeaseEnds` from 302, 283 and 305 s to 182 s. Using
`search.invariant.mode=after` in the verification recipe requires passing
`--apalache-config` to `just quint verify`, which reverses two earlier rulings and adds a
new configuration surface that the recipe and receipts must guard.

This ticket runs from and lands in `quint-spec`, not `main`, as T67 and T81 do: wherever
`.scratch/tickets/CONVENTIONS.md` says `main`, read `quint-spec`.

### What exists today

Checked on T81's branch over `6bde9f7`, on 2026-12-18.

- **T81's baseline measurements at `6bde9f7`.** Locally on one arm64 Mac,
  `search.invariant.mode=after` run by hand took 185 s on
  `qm23-release-frees-other-leases` (against 325 and 386 s before T81, and 65, 76 and 80 s
  through the recipe with `release` first in Apalache's default mode) and 182 s on the
  unchanged pass of `HeldSetStableUntilLeaseEnds` (against 302, 283 and 305 s in default
  mode, and 354, 276 and 264 s with `release` first). No other pass shard, witness,
  canary or mutant was timed under `search.invariant.mode=after`, and peak memory on an
  `ubuntu-latest` CI runner was not measured.
- **Step order and gate 21 pin (T81).** In `quint/pachinko.qnt`, `action step` places
  `release` as the first arm of its `any`, and
  `scripts/tests/test_verify_quint_ceiling.py` pins arm 0 of `step`'s `any` in gate 21
  (`just check-quint`) by reading `just quint parse` JSON. Both stay in place unless the
  maintainer rules otherwise.
- **The two rulings this ticket would reverse.**
  - **QM03 point 4** (`.scratch/quint-model/QM03-verify-recipe-and-ci.md`):
    `scripts/verify-quint.sh`'s `run_verify` passes `--server-endpoint=localhost:<P>` and
    never `--apalache-config`, `--backend` or `--random-transitions`.
  - **QM19 point 4** (`.scratch/quint-model/QM19-shard-qm05-and-rebase.md`): kept no
    `--apalache-config`, noting that `no-deadlock`, `timeout-smt`, `discard-disabled`,
    `search.invariantFilter` and `search.transitionFilter` pass through a config file and
    could weaken what a pass checks while `Canary` is still violated unless every key is
    checked against an allowlist the recipe carries and the canary, every witness and
    every mutant are shown under the same file.
- **Model, shards and ceiling.** `quint/verify.txt` sets `pachinko_walk max-steps=5`,
  `pass-shards=22` and `mutant-shards=4` (51 properties, 11 witnesses, 42 mutants, 27
  `quint-part` legs in `.github/workflows/ci.yml` on `ubuntu-latest`, `timeout-minutes: 30`,
  `LEG_CEILING_SECONDS = 1170` in `scripts/verify-quint-model.py`). In `quint/costs.txt`,
  `HeldSetStableUntilLeaseEnds` is the dearest property (298 s row, alone in
  `pachinko_walk.pass-1of22`), and `qm23-release-frees-other-leases` sits at 80 s sharing
  `pachinko_walk.mutants-1of4` (42 mutants summing to 676 s across shards of 169, 166,
  176 and 165 s).
- **Receipts and digests.** `scripts/verify-quint-model.py` defines `RECEIPT_VERSION = "2"`
  and `DIGEST_KEYS = ("model", "bounds", "costs", "runner", "helper")`.
  `scripts/verify-quint.sh` computes all five digests before `quint parse` and before
  reading `verify.txt` or `costs.txt`, and `recheck_inputs` re-checks them right before
  every `write-receipt` and before `finish_join` prints its verdict.
- **Rules.** `quint/` is derived from `docs/specs/pachinko.allium` and never leads it
  (`docs/decisions/0022-quint-model-of-the-queue.md`). `.scratch/quint-model/README.md`
  shared rule 5 forbids lowering a bound or shrinking a domain; shared rule 6 requires
  every property to pass, every witness to be reached, `Canary` to be violated, and every
  mutant to be caught by the one property its header names.

## Goal

- Measure `search.invariant.mode=after` through `--apalache-config` against Apalache's
  default mode across **every pass** (all 51 properties / 22 pass shards), **every
  witness** (all 11 witnesses), **the canary** (`Canary`), and **every mutant** (all 42
  mutants), and measure **peak memory on a CI runner** (`ubuntu-latest`), so the
  maintainer has complete wall-time, soundness and memory evidence before any tracked
  file changes.
- Decide at the Stop whether to adopt `search.invariant.mode=after`, whether it should
  apply to **the passes (and their canary) only** or to every `verify` run, and the exact
  config contract.
- If adopted, commit the Apalache config file under `quint/`, hash it in the receipts
  (`DIGEST_KEYS`, bumping `RECEIPT_VERSION` from `2` to `3`, hashed early before
  `quint parse` and re-checked by `recheck_inputs`), and strictly allowlist its keys and
  values in `scripts/verify-quint-model.py` so no unsafe setting — including
  `search.invariantFilter`, `search.transitionFilter`, `no-deadlock`,
  `checker.no-deadlock`, `timeout-smt` or `discard-disabled` — can enter.
- Keep `release` first in `action step` and its gate 21 pin in
  `scripts/tests/test_verify_quint_ceiling.py` unless the maintainer rules otherwise.

## Non-goals

- No tracked change before the maintainer's ruling at step 2's Stop.
- No change to decision 0022's 20-minute ceiling, `LEG_CEILING_SECONDS` (1170 s) or
  `timeout-minutes: 30`.
- No bound lowered, no domain shrunk, no mutant dropped, and no change to `quint/pachinko.qnt`
  or `docs/specs/pachinko.allium` (unless the maintainer rules at the Stop to revisit
  `release` first).
- No `--backend` or `--random-transitions`, and no config key outside the explicit
  allowlist.

## Files touched

The builder confirms each path in step 0 and hands back any path this list lacks. Rows
marked "If adopted" apply only if step 2's Stop rules adoption (option A or B); under
option C (close without adopting), only this ticket and `.scratch/tickets/README.md`
change.

| Path | Owner | Change |
| --- | --- | --- |
| `quint/apalache.json` | new | If adopted: the committed Apalache config file (exact path confirmed at Stop 2) |
| `scripts/verify-quint.sh` | shared, own lines | If adopted: early hash, `recheck_inputs`, allowlist check and `--apalache-config` wiring for the ruled run kinds |
| `scripts/verify-quint-model.py` | shared, own lines | If adopted: strict config allowlist validator, new digest key in `DIGEST_KEYS`, `RECEIPT_VERSION = "3"`, and join checks |
| `scripts/tests/test_verify_quint_model.py` | shared, own lines | If adopted: version-3 receipt fixtures, mid-run config edit rechecks, and runner wiring tests |
| `scripts/tests/test_verify_quint_ceiling.py` | shared, own lines | If adopted: allowlist positive/negative controls (refusing `search.invariantFilter`, `search.transitionFilter`, `no-deadlock`, `timeout-smt`, `discard-disabled`, unknown keys, duplicate keys, symlinks) and version-3 receipt checks; keep `TestStepReleaseFirstPin` unless ruled otherwise |
| `quint/costs.txt` | shared, own lines | If adopted: re-measured property rows (and mutant rows if option B) with provenance |
| `quint/verify.txt` | shared, own lines, comments only | If adopted: comments recording the re-measured shard sums |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | Dated note recording the ruling, any reversal of QM03 point 4 / QM19 point 4, and what a green run checks |
| `docs/decisions/0031-quint-cost-cut-and-ceiling.md` | shared, own lines | Dated amendment recording the config contract, receipt version 3, and measured local/CI times and memory |
| `docs/how-to/work-with-the-specs.md`, `docs/reference/commands.md`, `docs/reference/configuration.md`, `docs/reference/quality-gates.md` | shared, own lines | If adopted: document the committed config file, allowlist, receipt version 3 and scratch-copy requirement |
| `.scratch/tickets/README.md` | shared, own lines | T88's Status cell |
| `.scratch/tickets/T88-apalache-invariant-mode-after.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial reviews follow `.scratch/tickets/CONVENTIONS.md` §14. Every CI run reaches the
network and shows on GitHub, so each push, pull request, `workflow_dispatch` or rerun is
asked for by name before it starts. Read-only `gh` calls are authorised by the steps that
name them.

0. **The worktree and the baseline (`plan-change` skill).** After T81 merges, branch
   `ticket/t88-apalache-invariant-mode-after` from `origin/quint-spec`, run
   `just initialize` and the three Quint installs `AGENTS.md` names (network, authorised).
   Quote `just check`'s last line. Re-read Context and `Files touched` against the base;
   any fact that moved is a Stop.
1. **Measure (local runs on scratch copies under `ai_tmp/t88/`; authorised CI memory
   probe).** Keep the tracked tree untouched.
   - Inspect the installed Quint 0.34.0 / Apalache 0.62.4 CLI (`just quint verify --help`
     and the installed `verify.js` / `apalache.js`) to confirm the exact JSON schema
     `--apalache-config` expects for `search.invariant.mode=after` and whether Apalache
     rejects or silently ignores unknown keys (probe with a scratch config holding one
     unknown key and quote the output).
   - On a scratch copy of `quint/` under `ai_tmp/t88/`, each run alone on its own free
     loopback port, measure both default mode (no `--apalache-config`) and
     `search.invariant.mode=after` (via `--apalache-config`):
     - the canary (`Canary`, verifying it is still violated on the expected step and
       checks `p + 1` state invariants);
     - every pass (all 51 properties across the 22 pass shards, plus
       `HeldSetStableUntilLeaseEnds` alone);
     - every witness (all 11 witnesses, verifying every one is still reached);
     - every mutant (all 42 mutants, verifying every one is still caught by its header's
       named property, and QM23's narrower control still survives);
     - local peak RSS (e.g. `/usr/bin/time -l` on macOS or `/usr/bin/time -v` on Linux)
       for the heaviest pass shard (`pass-1of22`) and `qm23-release-frees-other-leases`.
   - Measure **peak memory on a CI runner (`ubuntu-latest`)** for `search.invariant.mode=after`
     against default mode on the heaviest pass shard (`pass-1of22`) and a multi-property
     shard (and a mutant shard if option B is under consideration), asking for explicit
     authorisation before any push or `workflow_dispatch`.
   - Put one commit-headed table (times, pass/catch/reach outcomes, and local + CI peak
     RSS) in `ai_tmp/t88/` and paste it in full at step 2's Stop.
2. **Stop before any tracked change: whether and how to adopt
   `search.invariant.mode=after`.** Put these questions to the maintainer with step 1's
   table and peak-memory figures, recommending one answer for each:
   - **Q1. Adoption and scope (reversing QM03 point 4 and QM19 point 4 if A or B):**
     - **A. Apply `search.invariant.mode=after` to passes (and their canary) only.**
       Mutants and witnesses stay in default mode (where `release` first already catches
       `qm23-release-frees-other-leases` in 65 to 80 s against 185 s under `after`). State
       explicitly whether running passes under `after` and mutants under `before` keeps
       decision 0022's "What 'verified' means" intact (both check bounded safety for
       `0..max-steps`, and each pass shard's canary runs under the same config as its
       pass).
     - **B. Apply `search.invariant.mode=after` to every `verify` run (passes, canary,
       witnesses and mutants).** One mode everywhere; viable only if step 1 shows every
       mutant shard keeps wide margin under 1170 s and within runner RAM.
     - **C. Do not adopt; close T88 as evidence.** Keep QM03 point 4 and QM19 point 4 as
       ruled if the CI pass speedup is modest, `ubuntu-latest` peak memory is tight, or
       any soundness check weakens.
   - **Q2. Config file, allowlist and receipt format (if A or B):**
     - Commit the config file under `quint/` (e.g. `quint/apalache.json`), refusing a
       missing file, symlink, non-regular file, NUL bytes or CR;
     - Validate it in `scripts/verify-quint-model.py` against a strict key and value
       allowlist (permitting only `search.invariant.mode` equal to `"after"`, refusing
       duplicate JSON keys, any unlisted key, and explicitly refusing
       `search.invariantFilter`, `search.transitionFilter`, `no-deadlock`,
       `checker.no-deadlock`, `timeout-smt` and `discard-disabled`);
     - Add its digest key to `DIGEST_KEYS`, bump `RECEIPT_VERSION` from `"2"` to `"3"`,
       hash it early before `quint parse` alongside the five existing fixed inputs, and
       re-check it in `recheck_inputs` before every `write-receipt` and before
       `finish_join` prints its verdict.
   - **Q3. `release` first in `action step` and its gate 21 pin:** keep both unchanged
     (recommended) unless the maintainer rules otherwise.
3. **Red, then green (`tdd` skill; only if Q1 rules A or B; under C skip to step 5).**
   - Red first: add offline gate 21 unit tests in
     `scripts/tests/test_verify_quint_ceiling.py` and
     `scripts/tests/test_verify_quint_model.py` covering:
     - every allowlist refusal (`search.invariantFilter`, `search.transitionFilter`,
       `no-deadlock`, `checker.no-deadlock`, `timeout-smt`, `discard-disabled`, unknown
       top-level or nested keys, duplicate JSON keys, wrong value or type, symlink, NUL
       or CR);
     - version-2 receipts refused, mismatched config digest refused, and mid-run config
       edit between early hash and `recheck_inputs` refused with no receipt or verdict;
     - runner wiring passing `--apalache-config` on the ruled run kinds only and never
       passing `--backend` or `--random-transitions`;
     - `TestStepReleaseFirstPin` kept green (unless Q3 ruled otherwise).
   - Implement the committed config file, `scripts/verify-quint-model.py`, and
     `scripts/verify-quint.sh`. Re-time affected rows in `quint/costs.txt`, update the
     comments in `quint/verify.txt`, write the dated notes in decisions 0022 and 0031
     (naming the reversal of QM03 point 4 and QM19 point 4), and update the handbook
     pages in `Files touched`.

   **Adversarial review** (`.scratch/tickets/CONVENTIONS.md` §14): the whole diff, both
   lenses (`conformance` and `breakage`).
4. **Prove it in CI (if Q1 rules A or B).** Ask for each push, pull request or
   `workflow_dispatch` first. Run the ruled number of full green CI runs on the branch
   and record for each: the run URL, the tested commit (checkout merge commit for a pull
   request), the slowest pass leg, the slowest mutant leg, peak runner memory observed on
   `ubuntu-latest`, and the `quint` join line (`97 runs, 27 receipts`). Every leg must
   stay comfortably under 1170 s and within runner RAM.
5. **Close.** Fetch and merge `origin/quint-spec`, run `just check` and the
   `## Verification` block, set `status: done` here and in `.scratch/tickets/README.md`,
   and write the hand-back notes quoting step 1's table, the Stop ruling verbatim, and
   each verification and CI result headed by its commit.

   **Adversarial review** (`.scratch/tickets/CONVENTIONS.md` §14), the closing checkpoint:
   the whole diff against `origin/quint-spec`, both lenses, before the final commit.

## Acceptance criteria

- Step 1's table (all 51 properties / 22 pass shards, 11 witnesses, `Canary`, 42 mutants,
  and local + `ubuntu-latest` CI peak memory) and step 2's Stop ruling are quoted
  verbatim.
- QM03 point 4 and QM19 point 4 are explicitly addressed in decisions 0022 and 0031 if
  adopted (or confirmed still standing if option C is ruled).
- If adopted: the committed config file is hashed in `DIGEST_KEYS` (receipt format
  version 3, hashed early and re-checked by `recheck_inputs`), its allowlist is pinned by
  offline gate 21 tests that refuse `search.invariantFilter`, `search.transitionFilter`,
  `no-deadlock`, `timeout-smt`, `discard-disabled`, unknown keys and duplicate keys, and
  every pass, witness, canary and mutant holds locally and in CI under the 1170 s ceiling
  with peak memory recorded.
- `release` remains first in `action step` and pinned by gate 21 unless step 2's Stop
  explicitly ruled otherwise.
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
