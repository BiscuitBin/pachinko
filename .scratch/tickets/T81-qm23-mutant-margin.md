---
id: T81
title: "Catch qm23-release-frees-other-leases cheaply enough that its CI leg keeps a margin under the 1170 s ceiling"
status: todo
depends_on: [T67]
parallel_with: []
branch: ticket/t81-qm23-mutant-margin
estimated_size: M
---

# T81: Catch qm23-release-frees-other-leases cheaply enough that its CI leg keeps a margin under the 1170 s ceiling

## Context

T67 reserved this id. On 2026-12-17 the maintainer ruled `"Open point + write T81
(Recommended)"`: T67's Open points record the slow mutant's margin ("The slow mutant's
margin"), and this ticket makes the mutant cheaper to catch without weakening what it
proves. The ticket runs from and lands in `quint-spec`, not `main`, as T67 and T78 do:
wherever `CONVENTIONS.md` says `main`, read `quint-spec`. A session under T87 may move
`tickets/` under `.scratch/tickets/`; if it has, this file's paths move with it and
nothing else here changes.

### What exists today

Checked on T67's branch at `e8e72cc`, with T67's closing edits uncommitted, on 2026-12-17.

- **The ceiling.** Decision 0022: "a change that brings any job to 20 minutes or more
  stops and reports rather than lowering a bound, dropping a run or raising the limit".
  Decision 0031 enforces it in each `quint-part` leg's last step, `Check job elapsed
  ceiling`, which refuses an elapsed job time `>= LEG_CEILING_SECONDS` (1170 s, in
  `scripts/verify-quint-model.py`) and so turns `check` red; "Re-run failed jobs" reruns
  that leg. `quint-part` runs on `ubuntu-latest` with `timeout-minutes: 30`.
- **The mutant.** `quint/mutants/qm23-release-frees-other-leases.patch` widens `freed`'s
  fold to every active lease, so a release requeues another active lease's held records.
  Its header names `pachinko_walk` and `HeldSetStableUntilLeaseEnds`. `quint/verify.txt`
  gives `max-steps=5`, `pass-shards=22` and `mutant-shards=4` (51 properties, 42 mutants,
  27 legs), and decision 0031's cost cut puts the mutant, its `quint/costs.txt` row 339 s,
  alone in `pachinko_walk.mutants-1of4`.
- **How a mutant runs.** `scripts/verify-quint.sh`'s `read_mutant_headers` accepts exactly
  `# mutant:`, `# instance:` and `# property:`, each once, and fails on any other kind.
  `run_mutants_shard` runs each patched copy once, at the instance's bound, with
  `--invariants` naming only the header's property, and needs a counterexample to it. The
  join refuses a receipt line "made on another bound". The whole run prints
  `not mutation-tested:` with every property no header names, `effect_ReleaseRequeuesPocket`
  among them.
- **Its times.** Locally (one arm64 Mac): 368 s in the whole run at `96b7939`, 386 s alone
  at `cf32c8a`. On CI: 601 s for the mutant and 623 s leg in run `50179084591`; 693 s verify, 708 s leg in run `50187377968`; and in run `50201255625` at
  `44ac089` 1011 s for the mutant, 1021 s verify and 1044 s leg, 126 s under the ceiling.
  Inside a positional shard, before the cost cut, it took 506 to 1046 s. The cut cannot
  split one run, so this mutant sets the leg's floor.
- **Why it is slow.** QM23 (`.scratch/quint-model/QM23-two-lease-mutant-on-walk.md`) shows
  the fault needs two active leases (four steps from the empty start) and then a release:
  it is reported at 5 steps and held at 4 and at 3, and at 4 every property holds on the
  patched copy ("no step to spare"). At `5d4b9fb` the patched copy took 345 s to report
  `HeldSetStableUntilLeaseEnds` at 5 steps and 37 s to hold at 4, and the unchanged model
  302 s to hold at 5: the mutant costs about what its property's pass costs, and that
  property is the dearest (298 s row, alone in a pass shard).
- **Another property already catches it.** QM23 ran the patched copy against every
  property alone at 5 steps. `HeldSetStableUntilLeaseEnds` and
  `effect_ReleaseRequeuesPocket` reported it, and so did `FiredMatchesGuards` until T46
  (QM23 claim F). QM23's design point 1 offered `effect_ReleaseRequeuesPocket` as the
  alternative; the maintainer ruled `HeldSetStableUntilLeaseEnds` on 2026-12-12, as
  recommended. `effect_ReleaseRequeuesPocket`'s row is 90 s; its catch and time on the
  patched copy of today's model (after T52 and T60) are not measured.
  `HeldSetStableUntilLeaseEnds` is also named by `qm05-stale-publish-requeues-held-record`
  (14 s row), so it stays mutation-tested whatever this mutant names.
- **Rules.** `quint/` is derived from `docs/specs/pachinko.allium` and never leads it
  (decision 0022). `.scratch/quint-model/README.md` shared rule 5: a ticket may raise a
  bound and never lowers one; rule 6: a mutant is caught by "the one property it names,
  which may be any property the recipe checks". Decision 0031's "What would reopen this"
  lists a "single property's or single mutant's CI leg approaching 1170 s on its own".

## Goal

- On each of three CI runs, the mutant's own run (the seconds in its `caught by` line)
  takes under 390 s, a third of the 1170 s ceiling, against up to 1011 s today; and the
  leg that holds it takes under 780 s whole-job, two thirds of the ceiling. Once cheap the
  mutant may share a shard: the other mutant legs took 402 to 571 s and the pass legs up
  to 675 s in runs `50187377968` and `50201255625`, so 780 s leaves those room.
- The mutant is still caught at `pachinko_walk`'s bound of 5. The suite proves no less:
  every property mutation-tested at the base stays so, the roster keeps 42 mutants and
  every property, and the narrower QM23 control (the fold widened, the guard and the write
  still given `lease`) still survives the property the mutant names. Whether naming
  another property loses the guarantee's catch of a cross-lease fault is the Stop's to
  rule (option A).

## Non-goals

- No change to decision 0022's 20 minutes, `LEG_CEILING_SECONDS` or `timeout-minutes: 30`.
- No mutant dropped, no bound or domain lowered, and no shard count moved without a ruling.

## Files touched

The builder confirms each path in step 0 and hands back any path this list lacks. Rows
marked with an option apply only if the Stop rules that option. QM23's item and its row in
`.scratch/quint-model/README.md` are records of what QM23 did and stay as written.

| Path | Owner | Change |
| --- | --- | --- |
| `quint/mutants/qm23-release-frees-other-leases.patch` | shared, own lines | Option A: the `# property:` line; its hunk unchanged |
| `quint/pachinko.qnt` | shared, own lines | Option B: a cheaper, equivalent encoding of `HeldSetStableUntilLeaseEnds`; option C: the new property |
| `docs/specs/pachinko.allium` | shared, own lines | Option C only, first, under the `spec-change` skill |
| `quint/costs.txt` | shared, own lines | The re-measured `mutant` row (and the `property` row under B or C) and its provenance |
| `quint/verify.txt` | shared, own lines, comments only | The `mutant-shards` comment ("alone (339 s locally ...)") |
| `scripts/verify-quint.sh`, `scripts/verify-quint-model.py`, `scripts/tests/test_verify_quint_model.py` | shared, own lines | Option D only: a per-mutant bound in the header, the run and the join |
| `.github/workflows/ci.yml` | shared, own lines | Option E only: the leg's runner |
| `scripts/tests/test_verify_quint_ceiling.py` | shared, own lines | Option E: the gate 21 pin on the runner; any option: the comment that cites the mutant sitting alone, if it no longer does |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | A dated note: what the mutant names or how it runs, and why; under A, "What the recipe shows" (the property that catches the mutant) |
| `docs/decisions/0031-quint-cost-cut-and-ceiling.md` | shared, own lines | A dated amendment: the mutant's new cost and CI times |
| `.scratch/tickets/README.md` | shared, own lines | T81's Status cell |
| `.scratch/tickets/T81-qm23-mutant-margin.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial reviews follow `CONVENTIONS.md` §14. Every CI run reaches the network and
shows on GitHub, so each push, pull request, `workflow_dispatch` or rerun is asked for by
name before it starts. Read-only `gh` calls are authorised by the steps that name them.

0. **The worktree and the baseline (`plan-change` skill).** After T67 merges, branch from
   `origin/quint-spec`, run `just initialize` and the three Quint installs `AGENTS.md`
   names (network, authorised). Quote `just check`'s last line. Re-read Context against
   the base; a fact that moved is a Stop.
1. **Measure (local runs; read-only `gh`).** Each run alone on its own port, on scratch
   copies of `quint/` under `ai_tmp/t81/` (each with `verify.txt` and `costs.txt`), timed:
   - the mutant's mutants part through the recipe, as it stands;
   - the patched copy against every property alone at 5 steps, with
     `--server-endpoint=localhost:<port>`, recording which report it and in how long;
   - `HeldSetStableUntilLeaseEnds` and `effect_ReleaseRequeuesPocket` alone on the
     unchanged model at 5 steps;
   - through the recipe, the mutant with its header naming each cheaper catcher, and
     QM23's narrower patch under the same header, which must survive;
   - `mutants-1of4`'s whole-job and verify times on every CI run since T67 merged, with
     `gh run view --json jobs`.
   One table, headed by the commit, goes in the hand-back notes.
2. **Stop: how the mutant gets cheaper.** Put one row per option to the maintainer, the
   recommendation first, each with step 1's numbers:
   - **A. Name a cheaper catching property (recommended if step 1 shows one under half
     the present time).** For example `effect_ReleaseRequeuesPocket`, the one catcher on
     record. A one-line header change: no spec, model or tooling change, the fault and
     the bound unchanged, and the effect leaves the `not mutation-tested:` line. It
     reverses QM23's ruling on point 1: the guarantee is no longer the property shown to
     catch a cross-lease fault, though `qm05-stale-publish-requeues-held-record` still
     tests it. A change to the patch that kept the fault would still need two leases and
     5 steps, so it reduces to this option.
   - **B. Re-encode `HeldSetStableUntilLeaseEnds` in Quint, the Allium text unchanged.**
     Keeps the pairing QM23 ruled, and also cuts the dearest pass shard. The gain is
     unknown until a draft is timed, and the new encoding needs an equivalence argument
     (both encodings checked side by side on the unchanged model and on every mutant
     that names the property).
   - **C. A new, narrower property, spec first.** For example the guarantee's first half
     (a held record stays held) as a guarantee in `docs/specs/pachinko.allium`, then in
     the model. A product-text change, and the pass grows by the new property's cost.
   - **D. A smaller bound for this mutant.** Not viable: the fault holds at 4 steps (QM23
     claim F). It would also need a new header kind, a run and join change, and a ruling.
   - **E. A larger runner for the leg.** Leaves the mutant as costly and the variance as
     it is; needs a matrix change in `ci.yml`, and an organisation setting and billing,
     each separately authorised. Whether `BiscuitBin` can use one is not known.
3. **Red, then green (`tdd` skill; `spec-change` first under C; `rust-change` does not
   apply).** Red first, on a scratch copy: under A, a header naming a property step 1
   showed does not report the fault fails with `survives`; under B, a scratch invariant
   that the two encodings agree fails on a draft with one conjunct dropped; under C, the
   `plan-spec` obligations fail before the model has the property; under E, the gate 21
   pin fails on the old runner. QM23's narrower patch must survive the named property
   throughout, as a carried control. Then make the change, re-time the `costs.txt` rows,
   and write the dated notes in decisions 0022 and 0031 and the `verify.txt` comment.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses.
4. **Prove it in CI.** Ask for each run first. Three green runs on the branch (the pull
   request's and two `workflow_dispatch` runs, or as the maintainer names them). For each,
   record the URL, the commit it tested (the merge commit for a pull request), the
   mutant's `caught by` line, and the leg holding it whole-job and in its verify step,
   beside the run's slowest other leg. A mutant at 390 s or more, or its leg at 780 s or
   more, in any run goes to the maintainer with the figures.
5. **Close.** Fetch and merge `origin/quint-spec`, run `just check` and the Verification
   block, set `status: done` here and in `.scratch/tickets/README.md`, and write the notes.

   **Adversarial review** (`CONVENTIONS.md` §14), the closing checkpoint: the whole diff
   against `origin/quint-spec`, both lenses, before the final commit.

## Acceptance criteria

- Step 1's table and the Stop's ruling are quoted verbatim.
- Locally the mutant is caught at 5 steps by its header's property and QM23's narrower
  patch survives it, each quoted with its exit status. The whole run's
  `not mutation-tested:` line adds no property, and the join counts 42 mutants.
- Three CI runs, each green, each with the mutant's own run under 390 s and the leg
  holding it under 780 s whole-job.
- `quint/costs.txt`, `quint/verify.txt` and decisions 0022 and 0031 say what the code does.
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
