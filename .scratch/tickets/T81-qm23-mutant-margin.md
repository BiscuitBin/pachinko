---
id: T81
title: "Catch qm23-release-frees-other-leases cheaply enough that its CI leg keeps a margin under the 1170 s ceiling"
status: done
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

Worked on 2026-12-17 and 2026-12-18 by a manager (Claude Code, `claude-opus-5-5`), which ran
every gate, Apalache run and review, with a remote builder and a remote advisor (both
Antigravity, `gemini-4-neon-xhigh`). The advisor never wrote to the branch.

### Baseline (step 0)

Branched from `origin/quint-spec` at `6bde9f7`. `just initialize` and the three Quint
installs, then `just check` on the untouched worktree at `6bde9f7`:

```text
All checks passed and the worktree is unchanged.
```

Context re-read against `6bde9f7`. What moved, none of it a reason to stop: T87 has landed, so
the tickets are under `.scratch/tickets/`; T67 closed at `14c97ec` and merged as `9219138`; and
neither `quint/`, the two verify scripts nor `ci.yml` changed after `e8e72cc`.

### The measurements (step 1)

At `6bde9f7`, on one arm64 Mac, each run alone on its own port, on scratch copies under
`ai_tmp/t81/`. "Recipe" rows give the seconds of the `caught by` line or, for a run that
survives, of the whole part; "by hand" rows are the wall time of one `just quint verify`.

| Run, at 5 steps unless it says | How | Result | Seconds |
| --- | --- | --- | --- |
| The mutant as it stands, `HeldSetStableUntilLeaseEnds` | recipe | caught | 325, 386 |
| The mutant naming `effect_ReleaseRequeuesPocket` | recipe | caught | 135, 137, 140 |
| **The mutant as it stands, `release` first in `step`** | recipe | caught | **65, 76, 80** |
| The mutant naming `effect_ReleaseRequeuesPocket`, `release` first | recipe | caught | 58 |
| QM23's narrower patch, `effect_ReleaseRequeuesPocket` | recipe | survives, exit 1 | 156 |
| QM23's narrower patch, `HeldSetStableUntilLeaseEnds` | recipe | survives, exit 1 | 366 |
| QM23's narrower patch, `HeldSetStableUntilLeaseEnds`, `release` first | recipe | survives, exit 1 | 458 |
| Red control: the mutant naming `PullBatchPositive` | recipe | survives, exit 1 | 113 |
| Patched copy, two re-encodings of `HeldSetStableUntilLeaseEnds` | by hand | reported | 363, 417 |
| Patched copy, `search.invariant.mode=after`, `HeldSetStableUntilLeaseEnds` | by hand | reported | 185 |
| Patched copy, `search.invariant.mode=after`, `effect_ReleaseRequeuesPocket` | by hand | reported | 114 |
| Patched copy at 4 steps, `HeldSetStableUntilLeaseEnds`, then with `release` first | by hand | held | 40, 46 |
| Patched copy at 4 steps, `effect_ReleaseRequeuesPocket` | by hand | held | 28 |
| Unchanged model, `HeldSetStableUntilLeaseEnds` | by hand | held | 302, 283, 305 |
| The same with `release` first | by hand | held | 354, 276, 264 |
| The same, old order, `search.invariant.mode=after` | by hand | held | 182 |
| The same, old order, the advisor's re-encoding | by hand | held | 369 |
| Unchanged model, `effect_ReleaseRequeuesPocket` | by hand | held | 111 |

**Every property alone on the patched copy.** Two of the 51 report the fault:
`HeldSetStableUntilLeaseEnds` (391 s) and `effect_ReleaseRequeuesPocket` (136 s). The other 49
held, in 61 s (`LeaseIdsNeverReused`) to 332 s (`ConsumerIdAcceptedOnFirstUse`). Three of those
rows overlapped another session's short Apalache run and were rerun alone. So QM23's finding
stands on the model after T52 and T60. This sweep was still running when the Stop was put to
the maintainer, and the question said so.

**Why the mutant was slow.** From the logs' timestamps, steps 0 to 4 cost about 30 s and step 5
the rest. Apalache checks the property after each transition in turn, in the order of `step`'s
arms. At step 5, 11 of the 12 transitions were enabled. The branch of `release` that requeues was
the last, so the run first showed the property to hold after ten healthy transitions and then
found the fault in 20 to 60 s.

**On CI before the change**, the mutant alone in `mutants-1of4`:

| Run | Head | The mutant (s) | Verify step (s) | Whole job (s) | Slowest other leg (s) |
| --- | --- | --- | --- | --- | --- |
| `50187377968` | `96b7939` | 685 | 693 | 708 | 618 |
| `50201255625` | `44ac089` | 1011 | 1021 | 1044 | 675 |
| `50208874901` | `14c97ec` | 736 | 746 | 769 | 761 |
| `50211708292` (T67 merged) | `9219138` | 493 | 500 | 521 | 630 |
| `50223651590` | `48e7aa9` | 935 | 945 | 967 | 606 |
| `50225866265` | `6bde9f7` | 536 | 542 | 559 | 619 |

Over the same six runs, the other 41 mutants took a median of 1.8 and at most 3.0 times their
`quint/costs.txt` rows. At 3.0, a catch under 390 s on CI needs about 130 s locally, which is
stricter than the ticket's "under half the present time".

### The ruling (step 2's Stop, 2026-12-18)

Put to the maintainer with a page of diagrams and the advisor's ranking. Option F is not in the
ticket; step 1's profile found it, and G (`search.invariant.mode=after`) came from the advisor.
The answers, verbatim:

- How the mutant gets cheaper: `"F: release first in step (Recommended)"`.
- How the order is protected: `"Gate 21 pin and a comment (Recommended)"`.
- What happens to G: `"Write ticket T88 (Recommended)"`.

Not taken: A (135 to 140 s, about 420 s on CI at the worst ratio, and no mutant would then test
the guarantee with two active leases, since `qm05-stale-publish-requeues-held-record` has one);
B (no gain in two drafts); C (a product-text change for a checker's speed); D (the mutant
survives at 4 steps); E (the cost unchanged, and billing).

**The advisor's part.** Accepted: that A loses the guarantee's only two-lease test; that G should
be measured and, once measured, be its own ticket; the gate 21 pin over a comment alone, which
changed the manager's lean; and the limits on what the notes claim about Apalache's order
(default mode, observed on the pinned version, helps a fault and not a pass). Not taken: its
re-encoding of the property (369 s on the unchanged model and 363 s on the mutant), and a full
check of `step`'s shape in the pin, which the review's triage then removed.

### The change (step 3)

- **Red, then green.** The pin, run against the model at `6bde9f7`, failed with
  `- ['publish']` against `+ ['release']` (`FAILED (failures=1)`). At `2631786` it passes.
  Carried control: QM23's narrower patch still survives (the table above).
- `quint/pachinko.qnt` has the `release` arm moved to the top and a comment; nothing else.
- The mutant's row is 80 s, so `scripts/verify-quint-model.py cut` deals the 42 mutants into
  169, 166, 176 and 165 s (8, 11, 12 and 11 patches), with the mutant in `mutants-1of4`.
- No property or other mutant row was re-timed for the table.

**Adversarial review, checkpoint 1**, over `6bde9f7...c50188d`: Codex, `gpt-6.2-sol`, both
lenses. (The kickoff asked for Sol "in place of the model §14 prints"; §14 already prints it, so
nothing was substituted.) Triage by a separate subagent, in `ai_tmp/review/T81-1/verdicts.md`:
16 findings, none high, 10 valid and 6 invalid, all valid ones applied at `2631786`.

| Finding | Verdict | Reason, or what was applied |
| --- | --- | --- |
| C01 T88 names no way to read memory on CI | valid | a throwaway branch, never merged |
| C02 T88 reads QM19 point 4 as a standing rule | valid | reworded: QM19 closed unbuilt |
| C03 the pin's controls constrain later arms | valid | the pin is one reader and one assertion |
| C04 `verify.txt` gives 506 to 1046 s for the mutant alone | valid | 493 to 1011 s |
| C05 older notes still say the mutant sits alone | invalid | dated records, superseded by later notes |
| C06 decision 0022's "What the recipe shows" was edited | valid | base text restored |
| C07 T88's Q3 could need a file it does not list | valid | a conditional row, and Q3 only under A or B |
| C08 T88 has no review before its first authorisation stop | invalid | §14 applies where a ticket marks it |
| B1 the pin accepts a first arm that can only refuse | invalid | not an accident anyone makes; 0031 says the pin covers order only |
| B2 the runner could select another step | invalid | a deliberate rewrite, and older than T81 |
| B3 a local `val` in the second arm breaks the pin | valid | as C03 |
| B4 renaming the test method drops the pin | invalid | true of every test here |
| B5 CI stays green past 390 s and 780 s | invalid | acceptance figures for step 4; 1170 s is the standing limit |
| B6 decision 0022 overstates the search order | valid | removed with C06 |
| B7 T88 could measure the wrong mode | valid | the mode is read from every measured run's log |
| B8 T88 probes one mutant shard on CI | valid | all four, if option B is live |

### Local verification

At `2631786`, before the closing merge:

```text
All checks passed and the worktree is unchanged.
```

`just check` exit 0. `just quint-needed tree HEAD` printed `verify-quint=false` beside the run, and
`just quint-needed branch origin/quint-spec` printed `verify-quint=true`. The first
`just verify-quint` (02:49 to 04:01 on 2026-12-18) exited 1 on the port clash QM23's Open points
describe, at the 22nd mutant and with no verdict against the model:

```text
verify-quint: FAILED: qm05-batch-exceeds-cap: did not start: the Apalache server Quint launched on localhost:60663 could not bind
```

By then all 51 properties had held, all 11 witnesses were reached and 21 mutants were caught. The
second, at the same commit:

```text
verify-quint: qm23-release-frees-other-leases: caught by HeldSetStableUntilLeaseEnds (61 s, port 60164)
verify-quint: quint: verified in 3976 s: 1 instance, 51 properties, 11 witnesses, 42 mutants, 76 runs, 1 receipt
```

`verify-quint` exit 0.

### CI (step 4)

Each run was asked for by name. All three tested `2631786` and are green; for the pull request the
commit tested was the merge `ff0b69f` into `6bde9f7`.

| Run | Event | The mutant (s) | Its leg, whole job (s) | Verify step (s) | Slowest other leg, whole job (s) |
| --- | --- | --- | --- | --- | --- |
| `50380542240` | `pull_request` (#116) | 141 | 377 | 359 | `pass-4of22`, 598 |
| `50380537871` | `workflow_dispatch` | 98 | 277 | 260 | `pass-1of22`, 706 |
| `50382698285` | `workflow_dispatch` | 134 | 396 | 378 | `pass-5of22`, 875 (verify 488) |

The limits are 390 s for the mutant and 780 s for its leg. Each line reads
`qm23-release-frees-other-leases: caught by HeldSetStableUntilLeaseEnds`, and each join ends
`51 properties, 11 witnesses, 42 mutants, 97 runs, 27 receipts`. A run's page is
`https://github.com/BiscuitBin/pachinko/actions/runs/<run>`.

Two of the three were red at first, on runners whose connections to `github.com` timed out after
300 s: `documents`, `pass-3of22` and `pass-14of22` in `50380537871`, and `rust` in `50382698285`.
None had reached a check of this change. The maintainer authorised "Re-run failed jobs" on both,
and both passed at the second attempt. The mutant's leg passed at the first attempt each time, so
its figures are from attempt 1. The 875 s leg is the same trouble: 387 s of it lies outside its
verify step.

The join's `not mutation-tested:` line names 19 properties, as before: the mutant still names
`HeldSetStableUntilLeaseEnds`, so none was added.

### Close (step 5)

`origin/quint-spec` had moved to `0f88174` (T71); merged at `c26bdd2` with no conflict and no
Quint input touched. The green `just verify-quint` at `2631786` stands for the later tree:

```text
quint-needed: all 8 paths skipped (8 ci-exempt, 0 deferred to CI)
verify-quint=false
```

@@CLOSE@@

## Open points

- **The pass of the dearest property is now the floor.** `HeldSetStableUntilLeaseEnds` alone took
  706 s on CI in `50380537871`. `search.invariant.mode=after` cut its local pass from about 300 to
  182 s in one run. T88 measures it over the whole suite.
- **The order helps a fault in a release only.** A later mutant that needs the whole bound and whose
  fault is in another action would be slow again; decision 0031 lists it under what would reopen it.
  Nothing but the 1170 s ceiling would show a mutant creeping back up.
- **The port clash.** `scripts/verify-quint.sh` picks a free port and releases it before Apalache
  binds it, so another process can take it. It cost this ticket one whole local run. QM23's Open
  points describe it; no ticket owns it.
- **A stale count.** Decision 0022 says "today is twenty-one of the fifty-one" of the properties no
  mutant names. It was nineteen at the base and still is. Handed back, since the line is not T81's.
- **CI's network.** Four jobs in two of three runs timed out fetching from `github.com`. Nothing
  retries those fetches.
