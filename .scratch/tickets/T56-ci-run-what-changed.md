---
id: T56
title: "CI runs only what a pull request touches: no Quint job for a pull request that changes nothing the Quint jobs read, and a finding on the timed-out part (decision 0028)"
status: done
depends_on: []
parallel_with: []
branch: ticket/t56-ci-run-what-changed
estimated_size: M
---

# T56: CI runs only what a pull request touches: no Quint job for a pull request that changes nothing the Quint jobs read, and a finding on the timed-out part (decision 0028)

## Context

Pull request #89 (T50) merged into `quint-spec` at `0cfb2db` with CI red. This ticket
investigates why, makes CI faster and less flaky, and starts with the step the maintainer
named. A pull request that changes nothing the Quint jobs read runs none of them. As a
stretch, it assesses whether a pull request that does change one could run only the parts
it affects. Every fact below was read at `0cfb2db`; the CI facts were read with `gh` on
2026-12-10, and their times are UTC.

### The red run

CI run `48697478673` started at 2026-12-11T02:21Z. It tested the merge of #89's head
`e92e934` into `quint-spec` (the run's head SHA is `e92e934`). Every other gate job
passed, and so did every `quint-part` leg except `quint-pachinko_walk.pass-2of10`. That
job's annotation reads "The job has exceeded the maximum execution time of 30m0s", and the
job is `cancelled`. As a result, `quint` is `skipped` and `check` is `failure`. The
run's other eleven Quint legs took from 3m39s (`pass-8of10`) to 15m08s (`pass-9of10`).
The maintainer chose not to rerun the failed part, so the model at `0cfb2db` has no green
`quint` job: the join never ran on it.

On #88 (T55, run `48626006766`, head `bc8df73`, merged at `947fa52`), the same part took
9m44s, the twelve legs 4m33s to 14m38s, and `quint` 47 s. The T50 tree at `ffa0a2f` ran
`just verify-quint` once on a Mac in 2412 s. The ten pass runs took 242, 292, 289, 324,
91, 131, 234, 84, 283 and 43 s for passes 1 to 10. Those figures are the pass runs alone.
Each pass leg in CI also runs the whole canary first, while the witnesses and mutants legs
run none (`scripts/verify-quint.sh`, the part dispatch). Every leg runs the setup and
installs first. Decision 0022 sets "a ceiling of under 20 minutes per job: a change that
brings any job to 20 minutes or more stops and reports", inside the 30-minute timeout.
T50 added properties and mutants, so the cut of the properties into ten passes may have
moved between `947fa52` and `0cfb2db`. A per-part comparison across those commits
compares the property lists each pass ran, not only the part names. One run cannot say
whether #89's timeout was runner variance or a real slowdown.

### `.github/workflows/ci.yml` today

- It triggers on `pull_request` (every base branch), on `push` to `main` only, and on
  `workflow_dispatch`. Its `concurrency` group, `ci-${{ github.workflow }}-${{ github.ref }}`,
  cancels a run in progress.
- `quint-part` is a 12-leg matrix: ten pass shards, `pachinko_walk.witnesses` and
  `pachinko_walk.mutants-1of1` (superseded: T48 raised this to 24 legs with
  `pass-shards=22`, and T56 Part A to 26 legs with `mutant-shards=3`). It has
  `fail-fast: false` and `timeout-minutes: 30`, "ruled on 2026-12-08, with each finishing
  under 20". Each leg runs `just install-quint`, `just install-apalache`,
  `just install-quint-evaluator`, `just verify-quint-part` and `just check-clean`, then
  uploads its receipt.
- `quint` is the join: `needs: [quint-part]`, `just install-quint`,
  `just verify-quint-join`. Its comment reads "No `if:`, so a failed or cancelled leg
  skips this job, which `check` reads as a failure".
- `check` is the one required check (`CONVENTIONS.md` §10). It needs `rust`, `coverage`,
  `deny`, `documents`, `image`, `loadgen`, `quint-part` and `quint`, has `if: always()`,
  and runs `exit 1` when `needs.*.result` contains `failure`, `cancelled` or `skipped`.
  It puts no `${{ }}` inside a shell line.
- `documents` also runs `just install-quint` and `just check-quint` (gate 21, the
  typecheck). This ticket leaves that job unconditional.
- Only `semver`, which runs on `pull_request` alone, checks out with `fetch-depth: 0`.
  Every other job that checks out takes the checkout action's default depth of one
  commit. `check` checks out nothing.

In this ticket, "the Quint jobs" means `quint-part` and `quint` alone.

### What the Quint jobs read, as far as read so far

- The `Justfile` recipes `install-quint`, `install-apalache`, `install-quint-evaluator`,
  `verify-quint-part`, `verify-quint-join` and `check-clean`, and the `quint` recipe they
  run.
- `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`. Each receipt records
  `model`, `bounds`, `runner` and `helper` digests, and the join refuses a receipt whose
  digests are not this tree's.
- `scripts/install-apalache.sh` and `scripts/install-quint-evaluator.sh`.
- `tools/quint/**`: the npm manifest, lockfile and `.npmrc`, and the Apalache and
  evaluator pins.
- `quint/**`: the model, `quint/verify.txt` and the patches under `quint/mutants/`.
- `pyproject.toml` and `pixi.lock`. Pixi pins the node (`nodejs`) and the Java
  (`openjdk`) the Quint jobs run on, and the `quint` recipe puts pixi's JVM first on
  `PATH`.
- `.gitignore` and `.gitattributes`. Each leg's `check-clean` fails if Apalache's
  `_apalache-out/` stops being ignored, and no unconditional job runs `verify`. The
  attributes decide the bytes the verifier and the receipt digests read.
- `.github/actions/setup/**`, which installs pixi and runs `just install-toolchain`,
  `just install-tools` and `just sync`. Every unconditional gate job runs the same
  action.
- `.github/workflows/ci.yml` itself.
- Once this ticket lands, its own classifier, its pattern file and its tests.

A path belongs in the trigger set when a change to it can alter a Quint job's result
while every unconditional gate job stays green. A path that only the shared setup action
reads, such as the Cargo manifests `just sync` fetches for, is out of the set, because
`rust`, `coverage`, `deny`, `documents` and `loadgen` run that action too, and a change
that breaks it there turns `check` red. Step 3 completes and proves this list against
that rule.

### QM18 and the guarantee this ticket must keep

`.scratch/quint-model/QM18-ci-one-job-per-part.md` split the walk across CI jobs. Its
Non-goals list "No `timeout-minutes` over 30, no path filter on the jobs, and no nightly
job in place of the pull request's", and "no run is moved off the pull request (shared
rule 5)". Its red controls are the evidence that "skipped means red" is deliberate:

- Run `48279626754`, with a leg omitted from the matrix: every listed leg passed, `quint`
  failed for the missing receipt, and `check` failed.
- Run `48282085744`, with a foreign leg that fails: that leg failed, `quint` was
  `skipped`, and `check` failed. QM18 notes that "this run does not show `check` red by
  the skip alone; that path rests on `ci.yml`'s `check` step text": the leg's own
  failure was in `needs` too.

This ticket reverses the path-filter non-goal at the maintainer's request, for pull
requests only. Decision 0028 records the reversal. The guarantee it keeps is that a
pull request that changes anything the Quint jobs read runs every leg and the join, and
`check` is red unless all of them pass.

### Risks (`CONVENTIONS.md` §13)

- **A trigger set that misses a path.** A pull request that changes a file the Quint
  jobs read, but that the set leaves out, merges green with its model unverified.
- **A `check` that reads every skip as fine.** It passes when an `if:` skips a job it
  should not have, or when `changes` itself is skipped. A failed or cancelled leg would
  still be red, through its own result in `needs`, so no control that carries a failure
  proves the skip rule.
- **A classifier that judges its own change.** A pull request that edits the classifier
  or its patterns is classified by the edited copy, and can loosen its own filter.
- **A filter that fails open in the wrong direction.** An empty output, a failed diff, a
  shallow checkout or a missing base that reads as "nothing changed" skips the
  verification it was meant to run.
- **Pushes to `quint-spec` run no CI.** A pull request's run is the only verification
  that branch's model gets, so a skipped Quint job there is a model nobody verified in CI.
- **The base is itself unverified.** At `0cfb2db` part 2 never passed and the join never
  ran. Once the filter lands, every pull request that changes no Quint path goes green
  over that model. The first pull request that runs all twelve legs is this ticket's own,
  which no filter can skip (step 7).
- **The `changes` job sits on the critical path.** The Quint legs wait for it, so its
  setup time adds to every run that does run them.

## Goal

- A pull request whose every changed path is on the exempt list
  (`scripts/quint-exempt-paths.txt`) runs neither `quint-part` nor `quint`, and `check` is
  green when every other gate job passes.
- A pull request that changes any path off the exempt list runs every leg of the 26-leg
  matrix (22 pass shards, witnesses, and 3 mutant shards per Stop 1 and Stop 2) and the
  join, and `check` stays red on any failed, cancelled or skipped leg or join.
- A push to `main` and a `workflow_dispatch` always run every gate job.
- Where it is unclear whether a path is exempt, or whether the change set or exempt list
  was read cleanly, the Quint jobs run. When `changes` itself fails or is skipped, the
  Quint jobs are skipped by their `needs`, and `check` is red.
- The timeout of #89's part 2 has a measured finding and a ruling. Running only the parts
  a change affects has an assessment, and a drafted follow-up under Open points if it is
  worth doing.

## Non-goals

- No change to the model, the bounds, the mutants, `scripts/verify-quint.sh`,
  `scripts/verify-quint-model.py` or `quint/verify.txt`, except `quint/verify.txt`'s
  `pass-shards` line if Stop 1 so rules. Stop 1 ruled on 2026-12-12 that the mutants part
  is split into shards here, by QM17's design, which changes the two scripts and adds a
  `mutant-shards` line.
- No change to `timeout-minutes` or to the shard count without Stop 1's ruling. A change
  that ruling asks for is made in this ticket only if the ruling says so. A rebalance that
  needs a new cut in `scripts/verify-quint-model.py`, which cuts the shards by position,
  is out of scope: it becomes a finding for a follow-up.
- No third-party paths-filter action: that would be one more remote `uses:` to pin. The
  change set is computed in the repository, through a `just` recipe, as `AGENTS.md`
  requires ("the `Justfile` is the only interface to the checks").
- No gating of `rust`, `coverage`, `deny`, `documents`, `image` or `loadgen`. Their times
  are measured and reported, and gating any of them is left to a follow-up, numbered when
  the maintainer asks for it.
- No change to branch protection, to any repository setting, or to `check`'s name.
- No nightly or scheduled run in place of a pull request's.

## Files touched

The builder confirms each path in step 0, and hands back any path this list lacks.

| Path | Owner | Change |
| --- | --- | --- |
| `scripts/verify-quint.sh`, `scripts/verify-quint-model.py` | shared, own lines | Part A (Stop 1 & Stop 2, QM17): `<module> mutant-shards=<n>` parsing and pre-cut patch-count checks in whole, part and join modes; `--slugs` on `cut` and `partition`; `<instance>.mutants-<k>of<M>` parts, shared header/NUL checks and shard-only patch checks; join Check 7 per mutant shard |
| `quint/verify.txt` | shared, own lines | Part A: `pachinko_walk mutant-shards=3` with rationale comment |
| `.github/workflows/ci.yml` | shared, own lines | Part A: replace `mutants-1of1` with `mutants-1of3`..`3of3` (26 legs) and update comment; Part B: `on.pull_request.types` (`edited`), `changes` job running `HEAD^1`'s detached worktree recipe/script/list, `pixi-only: 'true'` on `changes`/`quint-part`/`quint`, `needs: changes` and `if:` on Quint jobs, `changes` and updated skip rule on `check`, classifier test step in `documents`, comments on all four |
| `.github/actions/setup/action.yml` | shared, own lines | Part B: `pixi-only` input (string, default `'false'`), guarding every step after `setup-pixi` |
| `Justfile` | shared, own lines | Part A: `verify-quint*` comments for mutant shards; Part B: `ci-changes` recipe and its test recipe |
| `scripts/ci_quint_exempt.py` and `scripts/quint-exempt-paths.txt` | new | Part B: the exempt-list classifier, standard library only, and the exempt directories and root files in one file |
| `scripts/tests/test_ci_quint_exempt.py` | new | Part B: the classifier's unit tests (`unittest`, run explicitly with `python -B`) |
| `pyproject.toml` | shared, own lines | Part B: the test recipe in `just check`'s recipe list |
| `docs/decisions/0028-ci-quint-exempt-paths.md` | new | Part B: decision 0028 |
| `docs/decisions/README.md` | shared, own lines | Part B: decision 0028's row, numbering note, and "The next decision is 0036" listing reservations and noting 0032 is free |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | Part A: dated note of 2026-12-12 and live recipe text for mutant shards; Part B: dated note pointing at decision 0028 |
| `docs/manifest.yml` | shared, own lines | Part B: decision 0028's entry |
| `docs/reference/quality-gates.md` | shared, own lines | Part A: `quint-part` 26 legs (3 mutant shards); Part B: `changes` job, Quint jobs' condition, `pixi-only` setup, `edited` trigger, `check`'s rule, test recipe in `just check` and `documents`, "On `main`" sentence |
| `docs/reference/commands.md` | shared, own lines | Part A: `verify-quint*` rows for mutant shards; Part B: new recipes' rows and gate count |
| `docs/reference/configuration.md` | shared, own lines | Part A: `quint/verify.txt` and `scripts/verify-quint-model.py` rows for mutant shards; Part B: `scripts/quint-exempt-paths.txt` and `scripts/ci_quint_exempt.py` rows |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | Part A: 26 parts, 26 receipts, `<instance>.mutants-<k>of<M>` and 3-shard loop |
| `docs/project/repository-map.md` | shared, own lines | Part A: `quint/verify.txt` and `scripts/verify-quint-model.py` descriptions for mutant shards; Part B: `scripts/` row updated with `ci_quint_exempt.py`, `quint-exempt-paths.txt` and `tests/test_ci_quint_exempt.py` |
| `.scratch/quint-model/QM17-mutant-shards.md`, `.scratch/quint-model/README.md` | shared, own lines | Part A: QM17 `status: done` and README row pointing at T56 |
| `tickets/CONVENTIONS.md` | shared, own lines | Part B: §10: `check`, skipped Quint jobs, and adding a new gate job to both `needs` and `check`'s expression |
| `tickets/README.md` | shared, own lines | T56's Status cell (at completion), and a follow-up's row only if the maintainer asks for that ticket |
| `tickets/T56-ci-run-what-changed.md` | ticket | `status:`, recast for Stop 1 and Stop 2 rulings, Verification controls, and hand-back notes |

## Steps

Adversarial reviews follow `CONVENTIONS.md` §14, in the harness the builder is not:
Codex with `-m gpt-6.2-sol`, read-only, with `< /dev/null` and `-o`, if the builder is
Claude; Claude with `--model claude-opus-5-5` if the builder is Codex. Confirm the flags
with `--help` on the day.

Every CI run in this ticket reaches the network and shows on GitHub, so each one is asked
for, by name, before it starts. That includes a push, a draft pull request and a
`workflow_dispatch`. Read-only `gh` calls (`gh run view`, `gh run list`, `gh api` GETs)
are authorised by the steps that name them.

0. **The worktree and the baseline.** Create the branch `ticket/t56-ci-run-what-changed`
   and its worktree from `origin/quint-spec`, not from `main`: `quint-spec` holds the
   Quint jobs, and `tickets/README.md`'s instruction to start from `main` does not apply.
   Run `just initialize` (network, authorised by this step). Run `just check` before any
   edit and quote its last line as the baseline. Confirm each path in Files touched, and
   read `.github/workflows/ci.yml`, `docs/decisions/0022-quint-model-of-the-queue.md` and
   QM18's Non-goals at the base, quoting any line that no longer says what Context says.
1. **Measure (read-only `gh`, network authorised; the local runs need no network after
   the installs).**
   - Per-leg durations, from `startedAt` to `completedAt`, for every `quint-part` leg and
     `quint`, over the last 20 or so CI runs of pull requests into `quint-spec`, with
     `gh run list` and `gh run view --json jobs`. For each run, record its base branch,
     its attempt (count attempt 1 only, unless noted), the head commit, the merge commit
     it tested, and whether that tree changed the model. Note also `rust`, `coverage`,
     `deny`, `documents`, `image` and `loadgen`, for the open point on gating them.
   - Locally, one at a time, `just verify-quint-part pachinko_walk.pass-2of10` at
     `0cfb2db`, then at `947fa52`, the tree before T50. Install the Quint tools once
     first (`just install-quint`, `just install-apalache` and
     `just install-quint-evaluator`, network, authorised by this step). Give each run a
     fresh receipts directory from `mktemp -d`. Run the `947fa52` model with today's
     runner, from an export of its `quint/` directory (`git archive 947fa52 quint`,
     extracted under `ai_tmp/t56/`), passed as the recipe's `dir`. A run on a copy is
     timing evidence, not verification evidence. Before each run, quote
     `pgrep -x java; echo "exit $?"`, which must print `exit 1` and nothing else, so no
     other Apalache shares the machine. Any other status stops the step. Record from each
     receipt the properties the pass ran.
   - One table: part, properties, CI time on #88, CI time on #89 and the median over the
     sampled runs, and local time at each commit.
2. **Stop 1: the timeout and the flakiness.** Put the finding to the maintainer with one
   row per option, the recommendation first:
   - rebalance the shards by measured cost, or raise `pass-shards`;
   - leave them, treating #89's timeout as runner variance;
   - change the ruling of 2026-12-08 on `timeout-minutes: 30`, which is the maintainer's
     call alone.

   Any CI sampling run is asked for here first, naming each action: for example, pushing
   the ticket branch, then `gh workflow run ci.yml --ref ticket/t56-ci-run-what-changed`.
   Quote the ruling in the hand-back notes. A shard or timeout change the ruling asks for
   lands in this ticket, as its own commit, with `just verify-quint` rerun locally and
   quoted.
3. **Trace what the Quint jobs read.** Start from Context's list and read, at the base:
   - the six recipes, `check-clean` among them, and the `quint` recipe in the
     `Justfile`;
   - every script those recipes call, and every file those scripts open;
   - `quint/**`;
   - the pins the installs read;
   - `.github/actions/setup/**`, and the files it hashes or installs from;
   - `.github/workflows/ci.yml`.

   Apply Context's rule to each path found: in the set when a change to it can alter a
   Quint job's result while every unconditional gate job stays green. List the paths only
   the shared setup action reads as a class of their own, each with the unconditional job
   that would catch a change that breaks it (for example, `just sync` reads the Cargo
   manifests, and `rust` runs it too). Confirm, by reading the code and not by
   inference, that nothing past the setup action reads `crates/**`, `double/**`,
   `docs/**` or `loadgen/**`. The output is the trigger set: one line per pattern, each
   with the line of evidence that puts it there.
4. **Stop 2: the trigger set and the skip rule.** Put to the maintainer:
   - **The trigger set**, as step 3 wrote it.
   - **`docs/specs/**`.** Recommended: out of the set. `AGENTS.md` already makes a change
     to a rule, invariant or guarantee that the model has carry `quint/pachinko.qnt` in
     the same change, and that change is in the set.
   - **The `Justfile`.** Recommended: in the set, whole. Only some of its recipes are
     read, but a narrower pattern needs a parser.
   - **`pyproject.toml` and `pixi.lock`.** In the set: pixi supplies the node and the Java
     the Quint jobs run on.
   - **The setup-only class.** The paths only the shared setup action reads, out of the
     set by Context's rule, each with the unconditional job that would catch it.
   - **Where the classifier's patterns are read from.** Recommended: on a pull request,
     `changes` reads the pattern file (and, if the maintainer prefers, the script) from
     the base commit, `HEAD^1`, which a depth-2 checkout holds, and prints `quint=true`
     when the base lacks them. A pull request then cannot loosen its own filter. Only the
     `changes` job reads the base's copy: the recipe takes the pattern file as an
     argument, and a local run over a history range passes the worktree's copy. Under
     this ruling, a pull request into a base that holds no pattern file yet, this
     ticket's own into `quint-spec` among them, runs everything through the fallback.
   - **A retargeted pull request.** Confirm on the day which `pull_request` activity
     types start a run by default, quoting GitHub's page (network, authorised by this
     step). If a change of base starts none, the maintainer rules between adding the
     `edited` type and documenting that a retargeted pull request needs a new push.
   - **`check`'s skip rule**, as step 6 will implement it.
   - **Where the script's tests live.** No test suite covers `scripts/` today:
     `scripts/check-effects.sh` checks its own matchers against a fixture inside its gate,
     and `double/tests/` is the double's, run by its own recipe. Recommended:
     `scripts/tests/`, standard-library `unittest`, run by a new recipe. Wherever they
     live, step 6 runs them in `just check`'s list in `pyproject.toml` and in CI's
     `documents` job.
   - **How the `changes` job gets `just`.** Recommended: the setup action, as every other
     job that runs a recipe. A lighter path is the maintainer's call, weighed against the
     setup time step 6 measures.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T56-1, before the questions
   go to the maintainer, over the trigger set with its evidence and the skip rule. The
   lens: can any path, or any failure of the `changes` job, leave `check` green while a
   change the Quint jobs read goes unverified?
5. **Decision 0028.** Write `docs/decisions/0028-ci-quint-exempt-paths.md` in the form
   the other records use.
   - It rules that on a pull request the Quint jobs skip cleanly (with `check` green) only
     when every changed path is on the exempt list (`scripts/quint-exempt-paths.txt`), why
     it is an exempt list and not a trigger list, and that `main`, `workflow_dispatch` and
     any doubt run everything.
   - It states that the filter guards against mistakes and not a hostile pull request
     (since editing `ci.yml` can rewrite any gate), and that a green `check` on an exempt
     pull request says nothing about the model or its base.
   - It amends decision 0022's CI paragraph, with a dated sentence in 0022 pointing here,
     records the reversal of QM18's non-goal ("no path filter on the jobs"), and states
     the exact facts on pull request #54 (dated 2026-12-12) and on the verified runs
     (`48704182110` head `555c4ed` / merge `8dbc2ef` on `quint/` tree `bdee4c1`, and
     `49023755298` head `f965553` / merge `6090551` on `quint/` tree `01403f2`).
   - It states the maintenance rule turned round: a path joins
     `scripts/quint-exempt-paths.txt` only with evidence that no Quint job or its
     `pixi-only` setup reads it in a way that can change the job's result, a change that
     makes a Quint job read an exempt path in a way that can change its result removes it
     in the same change, and because `ci.yml` calls the base commit's `ci-changes` recipe,
     any change to `ci-changes`'s arguments must keep the old call working until it has
     merged.
   - Register it in `docs/decisions/README.md` (with next decision `0036`, listing
     reservations `0029` to `0031` and `0033` to `0035`, and noting `0032` is free) and
     `docs/manifest.yml`.
6. **Implement it, test first.** Write the tests red, then make them green.
   - **The script and its recipe**, `just ci-changes <event> <base> <head> [list]`, where
     `list` is the exempt list file (`scripts/quint-exempt-paths.txt` by default) and the
     script is `scripts/ci_quint_exempt.py` (standard library only, run with `python -B`).
     The file is split on LF (`\n`) only, refusing any control character or other line
     separator anywhere in the file (comments included). Each non-blank, non-`#` line in
     `list` is an exact repository path or `dir/**` matching by whole path components. It
     prints strictly one line on stdout, `quint=true` or `quint=false`, and exits 0. It
     prints `quint=false` only when:
     - `<event>` is `pull_request`;
     - both commits resolve;
     - `list` is readable, valid and non-empty;
     - `git diff -z --no-renames --ignore-submodules=none --name-only <base> <head>`
       succeeds and lists at least one path (an empty diff is a fallback to `quint=true`);
     - every changed path is exempt.

     Any other form, control character or non-LF line separator, unreadable/empty/comments-only
     list, missing commit, empty diff or git failure falls back to `quint=true`. It prints
     strictly one reason line on stderr (escaping line separators centrally):
     `ci-changes: not exempt <path>`, `ci-changes: all <N> paths exempt`, or
     `ci-changes: fallback: <why>`. It takes no `${{ }}`; the workflow passes values
     through `env:`.
   - **The tests** (`scripts/tests/test_ci_quint_exempt.py`, `unittest`, run explicitly by
     `just test-ci-changes` with `python -B -m unittest scripts/tests/test_ci_quint_exempt.py`)
     cover:
     - every `true` fallback case above (non-`pull_request` event, missing/option-like
       commits, empty diff, git failure outside a repo, git diff nonzero exit after two
       commits resolve via a stub `git` first on `PATH` that also verifies
       `--ignore-submodules=none`, missing/empty/comments-only/malformed lists, and control
       characters / non-LF line separators inside comments such as `# comment<VT>quint/**`)
       and `false` exempt cases;
     - single-line stderr escaping across event, base, head and list arguments;
     - unlisted new top-level paths and `scripts/.gitattributes` (`true`);
     - every non-exempt root/config path staying off the list (`true`);
     - a rename from an exempt directory into `quint/` and out of `quint/`, and a deleted
       file in `quint/` (`true`);
     - prefix near-misses such as `docs-x/a` and `docsfoo` (`true`);
     - a non-ASCII name and a name with a tab under `quint/` (`true`) and under `docs/`
       (`false`);
     - an exact pin of `scripts/quint-exempt-paths.txt` against the exempt list Stop 2
       ruled, parsed on LF only with control-character rejection matching `load_exempt_list`;
     - a merge commit cloned with `--depth 2` over `file://`, in which the base renamed a
       file into `quint/mutants/` and the pull request edited its old path, evaluated from
       inside a detached worktree of `HEAD^1`: must be `true` with
       `ci-changes: not exempt quint/mutants/...` and not a fallback.

     They build their own repositories in a temporary directory, because CI's checkout is
     shallow. `test-ci-changes` runs in CI's unconditional `documents` job and in
     `just check` (gate 22).
   - **Setup `pixi-only` mode.** `.github/actions/setup/action.yml` gains a string input
     `pixi-only` (default `'false'`), guarding every step after `prefix-dev/setup-pixi`,
     including `PREK_HOME`. `changes`, `quint-part` and `quint` pass `pixi-only: 'true'`.
   - **A `changes` job.** Checks out at `fetch-depth: 2`, runs setup with
     `cache-key: changes` and `pixi-only: 'true'`. On `pull_request`, requires
     `git rev-parse HEAD` to equal `GITHUB_SHA` and `HEAD` to have two parents, else
     publishes `quint=true` with a fallback reason. Prints both SHAs, creates a detached
     git worktree of `HEAD^1` under `$RUNNER_TEMP`, and runs `HEAD^1`'s own
     `just ci-changes`, script and exempt list through
     `just --justfile "$wt/Justfile" --working-directory "$wt"` (for both `--show` and
     the recipe call, so no `JUST_*` environment variable picks another `Justfile`) on the
     two SHAs (falling back to `quint=true` if `HEAD^1` lacks the `Justfile`, recipe or
     script), then removes the worktree. On any other event, publishes `quint=true` through
     `just ci-changes` in the checkout. Captures stdout to a file, requires exit 0,
     compares the exact bytes against `quint=true\n` or `quint=false\n` with `cmp` before
     writing `$GITHUB_OUTPUT` (failing otherwise), and ends with `just check-clean`
     (`CONVENTIONS.md` §10).
   - **Retargeting.** `on.pull_request.types: [opened, synchronize, reopened, edited]`
     with a comment saying why. The first step of `changes` fails a run that a change of
     base branch started, since GitHub may give it the merge with the old base (ruled on
     2026-12-13 after control 8).
   - **The Quint jobs.** `quint-part` (`needs: [changes]`) and `quint`
     (`needs: [changes, quint-part]`) carry
     `if: ${{ !(github.event_name == 'pull_request' && needs.changes.outputs.quint == 'false') }}`,
     keeping the implicit `success()` over `needs`.
   - **`check`** gains `changes` in its `needs`. It fails unless `changes`, `rust`,
     `coverage`, `deny`, `documents`, `image` and `loadgen` each have `result == 'success'`
     AND either (`quint-part` and `quint` both have `result == 'success'`) or (`event_name`
     is `pull_request`, `needs.changes.outputs.quint == 'false'`, and both `quint-part`
     and `quint` are `skipped`). `check`'s comment and `CONVENTIONS.md` §10 state that a
     new gate job both joins `needs` and adds its own `!= 'success'` line here.
   - **The comments in `ci.yml`** that this change makes false, updated before any CI run.
   - Run `just lint` (actionlint), `just test-ci-changes` and `just check`.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T56-2, over the
   implementation as Stop 2 ruled it, before step 7's first push. The lens: can any path,
   any event, any output spelling or any failure of `changes` leave `check` green while a
   change off the exempt list goes unverified?
7. **Prove it in CI (run by the manager).** Ask for each action separately, by name, before
   it starts: each push, each draft pull request, each `workflow_dispatch`, and each
   clean-up (closing a pull request, deleting a branch). A push to a branch other than
   `main` starts no CI by itself (except pushes to `quint-spec` while pull request #54 is
   open, as of 2026-12-12).
   - **Control 1: missing-base-recipe fallback (the true path).** Push the ticket branch
     and open its pull request into `quint-spec`. Because `quint-spec` holds no
     `ci-changes` recipe yet (`HEAD^1` lacks it), `changes` takes the missing-base-recipe
     fallback, prints `quint=true`, and all 26 legs of the matrix and `quint` run and pass,
     with `check` green.
   - **Control 2: the false path.** A throwaway draft pull request whose base is this
     ticket's branch, not `quint-spec`, and whose one commit edits one line of a handbook
     page. `changes` runs this branch's recipe and exempt list from `HEAD^1`, prints
     `quint=false` with `ci-changes: all 1 paths exempt`, both Quint jobs are `skipped`,
     and `check` is green.
   - **Control 3: a red leg.** On a throwaway branch, run by
     `gh workflow run ci.yml --ref <branch>`, which `changes` reads as `quint=true`
     (fallback: event is `workflow_dispatch`): a leg forced to fail in QM18's pattern,
     with a foreign part `pachinko_walk.pass-23of22` added to the matrix. `quint` is
     skipped and `check` is red.
   - **Control 4: a missing mutant shard leg.** On a throwaway branch, run the same way,
     the matrix without `pachinko_walk.mutants-3of3`: every listed leg passes, `quint`
     fails for the missing part (`no receipt for pachinko_walk.mutants-3of3`), and `check`
     is red.
   - **Control 5: `changes` fails.** On a throwaway branch, run the same way, `changes`
     forced to fail with `exit 1`. `quint-part` and `quint` are skipped, and `check` is
     red.
   - **Control 6: a skipped `changes`.** On a throwaway branch, run the same way, `changes`
     given a condition that is never true (`github.event_name == 'never'`; actionlint
     refuses a bare `if: false`, which would turn `documents` red), so that `changes` and both Quint jobs are skipped and nothing
     fails. `check` is red.
   - **Control 7: a Quint skip that is not exempt (pull request, not dispatch).** A
     throwaway draft pull request whose base is this ticket's branch and whose one commit
     BOTH gives `quint-part` that same never-true condition AND loosens the pull request's own
     `scripts/quint-exempt-paths.txt` with `.github/**` and `scripts/**`, editing
     `scripts/tests/test_ci_quint_exempt.py`'s pin test to match so `documents` stays
     green. `changes` runs `HEAD^1`'s exempt list (not the pull request's loosened list)
     and still prints `quint=true` with `ci-changes: not exempt .github/workflows/ci.yml`,
     so `quint-part` and `quint` are skipped with every unconditional job (including
     `documents`) green, and `check` is red by the skip alone. This proves both that
     `HEAD^1`'s list was used and that the exemption is narrower than "any skipped Quint
     job". The `not exempt` verdict on `quint/` alone is shown locally, on #89's range.
   - **Control 8: a retargeted pull request (added on 2026-12-13).** A throwaway draft pull
     request with one handbook line, opened into this branch, so Quint is skipped and
     `check` is green. Its base is then changed to `quint-spec`. The run that starts fails
     in `changes`, and `check` is red.

   Close each throwaway pull request unmerged and delete each throwaway branch. Quote
   each run by its URL and attempt number, with the merge commit it tested (from the
   operands `changes` printed), `changes`'s verdict and reason lines, and each job's
   conclusion. If any leg or `quint` takes 20 minutes or more, or times out, stop and put
   it to the maintainer with step 1's table. Do not rerun it in a loop.
8. **The stretch: run only the parts a change affects.** Assess, with step 1's figures:
   - the mutants legs only when `quint/mutants/**` or the model changes;
   - the witnesses leg separately from the passes;
   - per-property selection. This is likely infeasible, since every property reads the
     whole state machine; say why, or show otherwise.

   Write a finding with a recommendation. If it is worth doing, draft a follow-up under
   Open points (numbered `T74` or `T75`, never `T57`), and write a ticket file with its
   row in `tickets/README.md` only if the maintainer asks for it. Do not implement it here.
9. **The handbook.**
   - `docs/reference/quality-gates.md`'s gate table, CI section (`changes`, `quint-part`,
     `quint`, `pixi-only`, `edited`, `check`), and "On `main`" section.
   - `docs/reference/commands.md`'s rows for `ci-changes`, `test-ci-changes`, and the
     updated `verify-quint*` rows.
   - `docs/reference/configuration.md` and `docs/project/repository-map.md` for
     `scripts/quint-exempt-paths.txt`, `scripts/ci_quint_exempt.py` and mutant shards.
   - `tickets/CONVENTIONS.md` §10, on `check`, skipped Quint jobs, and adding a new gate
     job to both `needs` and `check`'s expression.

   Run `just check-docs`.
10. **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T56-3, before the final
    commit, over the whole diff and the CI runs of step 7. The lens: can any path leave
    `check` green while a change that affects the Quint jobs goes unverified? Also: is
    every claim in decision 0028 and the handbook true of the code?
11. **Hand-back.** Fetch `origin/quint-spec` and merge it, then rerun `just check` and
    the Verification commands, and requote each one under the resulting commit. If any
    path off the exempt list (`scripts/quint-exempt-paths.txt`) moved after step 7's runs,
    the base merge included, ask for the true-path run again on the final head and
    requote it. Set `status: done` and write the hand-back notes, each quoted output
    headed by its commit, and stop with `git status --short` printing nothing. Pushing
    the final commits to the open pull request is separately authorised: stop and ask.

## Acceptance criteria

- The script's tests pass (`just test-ci-changes`), and every case step 6 lists has a test.
- Run against this repository's history, the recipe prints:
  - `quint=false` (`ci-changes: all 10 paths exempt`) for #86's range, `b35537a` to
    `ddb3de0` (T54, all paths exempt);
  - `quint=true` (`ci-changes: not exempt quint/...`) for #89's range, `947fa52` to
    `0cfb2db`, which changes `quint/`;
  - `quint=true` (`ci-changes: not exempt .github/workflows/ci.yml`) for `13d172b^` to
    `13d172b`, which changes only `ci.yml`;
  - `quint=true` (`ci-changes: fallback: ...`) for #86's range under an event other than
    `pull_request`;
  - `quint=true` (`ci-changes: fallback: ...`) for a base that does not exist.
- `ci.yml` and `.github/actions/setup/action.yml` match step 6. `changes` runs `HEAD^1`'s
  detached worktree recipe, script and exempt list on `pull_request` and publishes only
  `cmp`-validated `quint=true\n` or `quint=false\n`. `quint-part` and `quint` skip only
  on a `pull_request` whose output is `false`, and `check` is red on every skip except
  when both Quint jobs are skipped on an exempt `pull_request`.
- Part A's mutant shards (`pachinko_walk mutant-shards=3`, 26 legs, 26 receipts) pass
  `just verify-quint`, all 26 parts, `just verify-quint-join` and the recomputed QM17 red
  controls.
- The seven CI runs of step 7 are quoted by URL and attempt, each with its tested merge
  commit, `changes`'s verdict and reason, and each job's conclusion, and each ended as
  step 7 says.
- Decision 0028 is registered (next decision `0036`, noting `0032` is free), and 0022,
  `CONVENTIONS.md` §10, QM17 and the handbook pages say what the code does.
- Stop 1's and Stop 2's rulings are quoted.
- The stretch has a written finding with step 1's figures and a recommendation.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing.

## Verification

Each command fails closed (`CONVENTIONS.md` §11, "Checks fail closed"), enforcing every
exit status, stdout verdict byte-for-byte, single-line stderr reason text, and an empty
`git status --short`. The history ranges are run in this worktree, which has the full
history, never in CI's shallow checkout. #89's range is the positive control for #86's:
it must print `quint=true` with a `not exempt` reason under `quint/`, not a fallback,
with the same recipe and event.

### Part B: change filter and full gate (run by the manager)

```bash
set -euo pipefail
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT

assert_case() {
  local name=$1 event=$2 base=$3 head=$4 want_out=$5 want_err_prefix=$6
  local err_lines err_line
  just ci-changes "$event" "$base" "$head" > "$out/$name.out" 2> "$out/$name.err"
  printf '%s\n' "$want_out" > "$out/$name.want"
  cmp -s "$out/$name.out" "$out/$name.want"
  err_lines=$(wc -l < "$out/$name.err")
  test "$err_lines" -eq 1
  IFS= read -r err_line < "$out/$name.err"
  printf 'case %s: %s | %s\n' "$name" "$want_out" "$err_line"
  case "$err_line" in
    "$want_err_prefix"*) ;;
    *)
      printf 'unexpected stderr for %s: %s\n' "$name" "$err_line" >&2
      exit 1
      ;;
  esac
}

just test-ci-changes
assert_case pr-quint pull_request 947fa52 0cfb2db 'quint=true' 'ci-changes: not exempt quint/'
assert_case pr-exempt pull_request b35537a ddb3de0 'quint=false' 'ci-changes: all 10 paths exempt'
assert_case pr-ciyml pull_request '13d172b^' 13d172b 'quint=true' 'ci-changes: not exempt .github/workflows/ci.yml'
assert_case push-event push b35537a ddb3de0 'quint=true' 'ci-changes: fallback: event is push, not pull_request'
assert_case missing-base pull_request 0000000000000000000000000000000000000000 ddb3de0 'quint=true' 'ci-changes: fallback: base commit '
just lint
just check-docs
just check
status=$(git status --short)
test -z "$status"
```

### Part A: mutant shards (QM17 controls, run by the manager)

Recounted on the merged model (`5d4b9fb` / `7dfb09d`): `1 instance, 44 properties, 11 witnesses, 28 mutants`; `pachinko_walk max-steps=5`, `pass-shards=22`, `mutant-shards=3` (10, 9 and 9 patches); whole run `62 runs, 1 receipt`; parts and join `83 runs, 26 receipts`. Run locally on a Mac with `.pixi/envs/default/bin` first on `PATH`, the Quint tools installed and port 8822 free (`MANAGER TO RUN`):

```sh
set -eu
git rev-parse HEAD
status=$(git status --short)
test -z "$status"
out=ai_tmp/t56/verify-part-a
r=$out/receipts
controls=$out/controls
mkdir -p "$out"
rm -rf "${r:?}" "${controls:?}"
mkdir "$r" "$controls"
run='\([0-9]+ s, port [0-9]+\)'
counts='1 instance, 44 properties, 11 witnesses, 28 mutants'
mutant_parts='pachinko_walk.mutants-1of3 pachinko_walk.mutants-2of3 pachinko_walk.mutants-3of3'
parts=''
k=1
while [ "$k" -le 22 ]; do
    parts="$parts${parts:+ }pachinko_walk.pass-${k}of22"
    k=$((k + 1))
done
parts="$parts pachinko_walk.witnesses $mutant_parts"
grep -Fx 'pachinko_walk mutant-shards=3' quint/verify.txt

# caught <log> <out>: the log's `caught by` lines, less seconds and port, sorted.
caught() {
    grep -E ": caught by [A-Za-z0-9_]+ $run\$" "$1" >| "$2.lines"
    sed 's/ ([0-9][0-9]* s, port [0-9][0-9]*)$//' "$2.lines" >| "$2.cut"
    sort "$2.cut" >| "$2"
}

# absent <grep-flag> <pattern> <file>: fails unless grep finds 0 matches (status 1).
absent() {
    ab_st=0
    grep "$1" -e "$2" -- "$3" || ab_st=$?
    test "$ab_st" -eq 1
}

# Green, whole: one process, 62 runs, 1 receipt.
just check-quint
st=0
just verify-quint >| "$out/whole.log" 2>&1 || st=$?
echo "whole: exit $st"
test "$st" -eq 0
head -n 1 "$out/whole.log" >| "$out/whole.head"
grep -Fx "verify-quint: quint: $counts" "$out/whole.head"
c=$(grep -Ec "^verify-quint: pachinko_walk: Canary violated $run\$" "$out/whole.log")
test "$c" -eq 1
c=$(grep -Ec " reached $run\$" "$out/whole.log")
test "$c" -eq 11
c=$(grep -Ec ", port [0-9]+\)\$" "$out/whole.log")
test "$c" -eq 62
absent -F ', port 8822)' "$out/whole.log"
tail -n 1 "$out/whole.log" >| "$out/whole.tail"
grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, 62 runs, 1 receipt" "$out/whole.tail"
grep '^verify-quint: pachinko_walk: max-steps 5; properties: ' "$out/whole.log" >| "$out/roster.whole"
c=$(wc -l < "$out/roster.whole")
test "$c" -eq 1
grep '^verify-quint: not mutation-tested: ' "$out/whole.log" >| "$out/untested.whole"
c=$(wc -l < "$out/untested.whole")
test "$c" -eq 1
caught "$out/whole.log" "$out/caught.whole"
c=$(wc -l < "$out/caught.whole")
test "$c" -eq 28

# Green, in parts: 26 parts, then join -> 83 runs, 26 receipts.
for p in $parts; do
    st=0
    just verify-quint-part "$p" "$r" >| "$out/$p.log" 2>&1 || st=$?
    echo "$p: exit $st"
    test "$st" -eq 0
    test -s "$r/$p.receipt"
    case $p in
        *.witnesses) made=11 ;;
        *.mutants-1of3) made=10 ;;
        *.mutants-2of3 | *.mutants-3of3) made=9 ;;
        *) made=2 ;;
    esac
    tail -n 1 "$out/$p.log" >| "$out/$p.tail"
    grep -E "^verify-quint: quint: part $p done in [0-9]+ s: $made runs; a receipt, not a verdict\$" "$out/$p.tail"
    c=$(grep -Ec ", port [0-9]+\)\$" "$out/$p.log")
    test "$c" -eq "$made"
    absent -F ', port 8822)' "$out/$p.log"
    absent -F 'verified in' "$out/$p.log"
done
grep -E '^(canary|pass) ' "$r/pachinko_walk.pass-1of22.receipt"
for p in $mutant_parts; do
    case $p in
        *.mutants-1of3) want_m=10 ;;
        *) want_m=9 ;;
    esac
    c=$(grep -c '^mutant ' "$r/$p.receipt")
    test "$c" -eq "$want_m"
    absent -E '^(canary|pass|witness) ' "$r/$p.receipt"
    sed -n 's/^mutant \([a-z0-9-]*\) .*/\1/p' "$r/$p.receipt" >| "$out/$p.slugs"
    sort "$out/$p.slugs" >| "$out/$p.sorted"
done
printf '%s\n' \
    qm03-claim-ignores-held-lease \
    qm04-higher-rank-on-leased-pocket-shed-as-stale \
    qm04-new-pocket-counter-short \
    qm05-batch-exceeds-cap \
    qm05-held-key-handed-again \
    qm05-second-consumer-handed-leased-pocket \
    t46-pull-below-one-claims-pocket \
    t48-held-record-keeps-out-of-range-rank \
    t48-valid-rank-refuses-lower-endpoint \
    t50-claim-skips-last-lease-id >| "$out/shard1.expected"
printf '%s\n' \
    qm03-claim-leaves-pocket-queued \
    qm04-identical-stale-publish-lost \
    qm04-stale-publish-dropped-silently \
    qm05-batch-skips-oldest \
    qm05-lease-holder-told-no-pocket \
    qm05-stale-publish-requeues-held-record \
    t46-pull-claims-nothing-answers-no-pocket \
    t48-publish-accepts-out-of-range-rank \
    t50-claim-gives-lower-lease-id >| "$out/shard2.expected"
printf '%s\n' \
    qm04-equal-rank-publish-replaces-payload \
    qm04-new-key-reuses-position \
    qm04-supersede-moves-position \
    qm05-empty-batch-not-answered \
    qm05-release-leaves-record-held \
    qm05-zero-pull-batch \
    t48-drop-stale-accepts-out-of-range-rank \
    t48-supersede-accepts-out-of-range-rank \
    t50-claim-reuses-last-lease-id >| "$out/shard3.expected"
cmp "$out/shard1.expected" "$out/pachinko_walk.mutants-1of3.sorted"
cmp "$out/shard2.expected" "$out/pachinko_walk.mutants-2of3.sorted"
cmp "$out/shard3.expected" "$out/pachinko_walk.mutants-3of3.sorted"
cat "$out/pachinko_walk.mutants-1of3.log" \
    "$out/pachinko_walk.mutants-2of3.log" \
    "$out/pachinko_walk.mutants-3of3.log" >| "$out/mutants.log"
caught "$out/mutants.log" "$out/caught.parts"
cmp "$out/caught.whole" "$out/caught.parts"

st=0
just verify-quint-join "$r" >| "$out/join.log" 2>&1 || st=$?
echo "join: exit $st"
test "$st" -eq 0
tail -n 1 "$out/join.log" >| "$out/join.tail"
grep -Ex "verify-quint: quint: verified in [0-9]+ s: $counts, 83 runs, 26 receipts" "$out/join.tail"
grep '^verify-quint: pachinko_walk: max-steps 5; properties: ' "$out/join.log" >| "$out/roster.join"
cmp "$out/roster.whole" "$out/roster.join"
grep '^verify-quint: not mutation-tested: ' "$out/join.log" >| "$out/untested.join"
cmp "$out/untested.whole" "$out/untested.join"
absent -F ', port ' "$out/join.log"

# Guard control: partition --slugs passes untouched and fails on a dropped slug.
.pixi/envs/default/bin/python -I -B scripts/verify-quint-model.py mutants quint/mutants "$out/all.slugs"
.pixi/envs/default/bin/python -I -B scripts/verify-quint-model.py partition --slugs "$out/all.slugs" \
    "$out/shard1.expected" "$out/shard2.expected" "$out/shard3.expected"
tail -n +2 "$out/shard1.expected" >| "$out/shard1.dropped"
st=0
.pixi/envs/default/bin/python -I -B scripts/verify-quint-model.py partition --slugs "$out/all.slugs" \
    "$out/shard1.dropped" "$out/shard2.expected" "$out/shard3.expected" \
    >| "$controls/partition-drop.log" 2>&1 || st=$?
echo "partition-drop: exit $st"
test "$st" -eq 1
grep -F 'is in no shard' "$controls/partition-drop.log"
grep -F 'qm03-claim-ignores-held-lease' "$controls/partition-drop.log"

# Red, the join.
refuses_join() {
    st=0
    just verify-quint-join "$controls/$1" ${3:+"$3"} >| "$controls/$1.log" 2>&1 || st=$?
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
}
differs() {
    st=0
    cmp -s "$r/$2" "$controls/$1/$2" || st=$?
    test "$st" -eq 1
}
one=pachinko_walk.mutants-1of3.receipt
two=pachinko_walk.mutants-2of3.receipt
tail -n 1 "$out/pachinko_walk.mutants-2of3.slugs" >| "$out/slug"
IFS= read -r slug < "$out/slug"
grep "^mutant $slug " "$r/$two" >| "$out/mutant.line"
c=$(wc -l < "$out/mutant.line")
test "$c" -eq 1
IFS= read -r line < "$out/mutant.line"

cp -R "$r" "$controls/no-pass"
rm "$controls/no-pass/pachinko_walk.pass-22of22.receipt"
refuses_join no-pass 'no receipt for pachinko_walk.pass-22of22'

cp -R "$r" "$controls/no-mutants-3"
rm "$controls/no-mutants-3/pachinko_walk.mutants-3of3.receipt"
refuses_join no-mutants-3 'no receipt for pachinko_walk.mutants-3of3'

cp -R "$r" "$controls/mutant-twice"
awk -v line="$line" '/^seconds / { print line } { print }' "$r/$one" >| "$controls/mutant-twice/$one"
differs mutant-twice "$one"
refuses_join mutant-twice 'two receipts'
grep -F -- "$slug" "$controls/mutant-twice.failed"

cp -R "$r" "$controls/other-patch"
zeros=0000000000000000000000000000000000000000000000000000000000000000
sed "/^mutant $slug /s/ [0-9a-f]*\$/ $zeros/" "$r/$two" >| "$controls/other-patch/$two"
differs other-patch "$two"
refuses_join other-patch 'was made on another'
grep -F -- "$slug" "$controls/other-patch.failed"

cp -R "$r" "$controls/patch-dropped"
cp -R quint "$controls/quint-dropped"
rm "$controls/quint-dropped/mutants/$slug.patch"
refuses_join patch-dropped 'is not a patch of' "$controls/quint-dropped"
grep -F -- "$slug" "$controls/patch-dropped.failed"

# Swap the part labels of mutants-1of3 and mutants-2of3; only Check 7 catches it.
cp -R "$r" "$controls/swapped"
sed 's/^part pachinko_walk\.mutants-1of3$/part pachinko_walk.mutants-2of3/' "$r/$one" >| "$controls/swapped/$one"
sed 's/^part pachinko_walk\.mutants-2of3$/part pachinko_walk.mutants-1of3/' "$r/$two" >| "$controls/swapped/$two"
differs swapped "$one"
differs swapped "$two"
refuses_join swapped 'belongs to another part'
grep -E 'pachinko_walk\.mutants-[12]of3' "$controls/swapped.failed"

# Red, the whole run on a copy (before any run).
refuses() {
    st=0
    just verify-quint "$controls/$1" >| "$controls/$1.log" 2>&1 || st=$?
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
    absent -F ', port ' "$controls/$1.log"
}
for name in count-zero count-twice count-none count-twenty-nine; do
    cp -R quint "$controls/$name"
done
sed 's/^pachinko_walk mutant-shards=3$/pachinko_walk mutant-shards=0/' quint/verify.txt >| "$controls/count-zero/verify.txt"
refuses count-zero 'mutant-shards=0'
printf 'pachinko_walk mutant-shards=4\n' >> "$controls/count-twice/verify.txt"
refuses count-twice 'mutant-shards=4'
printf 'pachinko_none mutant-shards=3\n' >> "$controls/count-none/verify.txt"
refuses count-none 'which the model does not have'
sed 's/^pachinko_walk mutant-shards=3$/pachinko_walk mutant-shards=29/' quint/verify.txt >| "$controls/count-twenty-nine/verify.txt"
refuses count-twenty-nine 'more shards than'

# Explicit mutant-shards for an instance with 0 patches fails in whole, mutants part and join.
cp -R quint "$controls/count-no-patch"
grep -c -Fx 'module pachinko_walk {' quint/pachinko.qnt
sed -n '/^module pachinko_walk {$/,$p' quint/pachinko.qnt >| "$controls/scratch.qnt"
sed '1s/pachinko_walk/pachinko_scratch/' "$controls/scratch.qnt" >> "$controls/count-no-patch/pachinko.qnt"
grep -Fx 'module pachinko_scratch {' "$controls/count-no-patch/pachinko.qnt"
printf 'pachinko_scratch max-steps=5\npachinko_scratch mutant-shards=1\n' >> "$controls/count-no-patch/verify.txt"
refuses count-no-patch 'more shards than'
cp -R "$r" "$controls/join-no-patch"
refuses_join join-no-patch 'more shards than' "$controls/count-no-patch"

# Red, through a part (no receipt written, no port).
refuses_part() {
    mkdir "$controls/$1.receipts"
    st=0
    just verify-quint-part "$2" "$controls/$1.receipts" ${4:+"$4"} >| "$controls/$1.log" 2>&1 || st=$?
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$3" "$controls/$1.failed"
    /bin/ls -A "$controls/$1.receipts" >| "$controls/$1.ls"
    test ! -s "$controls/$1.ls"
    absent -F ', port ' "$controls/$1.log"
}
refuses_part part-no-patch pachinko_scratch.mutants-1of1 'more shards than' "$controls/count-no-patch"
refuses_part part-4of3 pachinko_walk.mutants-4of3 'is not a part of'
refuses_part part-1of2 pachinko_walk.mutants-1of2 'is not a part of'
refuses_part part-1of1 pachinko_walk.mutants-1of1 'is not a part of'

broken=qm03-claim-ignores-held-lease
cp -R quint "$controls/broken-patch"
awk '!done && /^ / { print " a line no model holds"; done = 1; next } { print }' \
    "quint/mutants/$broken.patch" >| "$controls/broken-patch/mutants/$broken.patch"
st=0
cmp -s "quint/mutants/$broken.patch" "$controls/broken-patch/mutants/$broken.patch" || st=$?
test "$st" -eq 1
refuses_part broken-1 pachinko_walk.mutants-1of3 'does not apply' "$controls/broken-patch"
grep -F -- "$broken" "$controls/broken-1.failed"
for other in pachinko_walk.mutants-2of3 pachinko_walk.mutants-3of3; do
    mkdir "$controls/broken-$other.receipts"
    st=0
    just verify-quint-part "$other" "$controls/broken-$other.receipts" "$controls/broken-patch" \
        >| "$controls/broken-$other.log" 2>&1 || st=$?
    echo "broken-$other: exit $st"
    test "$st" -eq 0
    test -s "$controls/broken-$other.receipts/$other.receipt"
done
refuses broken-patch 'does not apply'
grep -F -- "$broken" "$controls/broken-patch.failed"

cp -R quint "$controls/broken-header"
awk 'NR == 1 { print "# colour: red" } { print }' \
    "quint/mutants/$broken.patch" >| "$controls/broken-header/mutants/$broken.patch"
refuses_part header-1 pachinko_walk.mutants-1of3 'is of a kind this recipe does not know' "$controls/broken-header"
refuses_part header-2 pachinko_walk.mutants-2of3 'is of a kind this recipe does not know' "$controls/broken-header"
refuses_part header-3 pachinko_walk.mutants-3of3 'is of a kind this recipe does not know' "$controls/broken-header"

# Shared NUL check in read_mutant_headers fails every mutants part.
cp -R quint "$controls/nul-patch"
printf '\000' >> "$controls/nul-patch/mutants/$broken.patch"
refuses_part nul-1 pachinko_walk.mutants-1of3 'holds a NUL byte' "$controls/nul-patch"
refuses_part nul-2 pachinko_walk.mutants-2of3 'holds a NUL byte' "$controls/nul-patch"
refuses_part nul-3 pachinko_walk.mutants-3of3 'holds a NUL byte' "$controls/nul-patch"
```

## Hand-back notes

### Baseline (step 0)

At `f965553`, the untouched worktree, by the manager on an arm64 Mac:

```text
All checks passed and the worktree is unchanged.
```

Facts in Context that have moved since `0cfb2db`, read at `f965553`:

- The `quint-part` matrix has 24 legs, not 12: T48 raised `pachinko_walk pass-shards` from
  10 to 16, then to 22. `pass-2of10` no longer exists, and step 7's foreign part becomes
  `pachinko_walk.pass-23of22`.
- The model #89 left without a green `quint` got one later. Run `48704182110`, at
  `555c4ed`, has the same `quint/` tree, and its join passed.
- Pull request #54 (`quint-spec` into `build-python-double`) is open, so each push to
  `quint-spec` runs CI as a `pull_request` event over that branch's whole diff. Run
  `49023755298`, at `f965553`, is green with its join.
- This round reserves T74 and T75 for this ticket's follow-ups, so a follow-up is not T57.

### The measurements (step 1)

Read with `gh` on 2026-12-12 by the manager. Every run is attempt 1. A job's time is
`completedAt` less `startedAt`. "Merge tested" is the commit the checkout step logged. The
`quint/` tree is the head's, which is not always the merge's: a branch behind its base can
differ.

| Run | Event | Head | Merge tested | Into | `quint/` tree of the head | Legs | Slowest leg (s) | `quint` (s) | Slowest other gate job (s) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `49025380247` | `pull_request` | `5732a76` | `3b9deab` | `f965553` | `0bf44a2` | 24 | 896 (`mutants-1of1`) | 37 | 178 (`rust`) | success |
| `49023755298` | `pull_request` | `f965553` | `6090551` | `35268ec` | `01403f2` | 24 | 1028 (`mutants-1of1`) | 47 | 192 (`rust`) | success |
| `49021297117` | `pull_request` | `24c9a7e` | `9e149e2` | `6229110` | `01403f2` | 24 | 903 (`pass-22of22`) | 35 | 172 (`rust`) | success |
| `49020674753` | `pull_request` | `a1b00a2` | `16178f2` | `6229110` | `01403f2` | 24 | 330 (`pass-14of22`) | - | 167 (`rust`) | cancelled |
| `48918015677` | `workflow_dispatch` | `b6a2a25` | the head | - | `01403f2` | 24 | 766 (`mutants-1of1`) | 43 | 146 (`rust`) | success |
| `48912063850` | `pull_request` | `bafe14d` | `0cb6162` | `6229110` | `ba56896` | 12 | 1010 (`pass-10of10`) | 36 | 173 (`rust`) | success |
| `48904168069` | `pull_request` | `179c093` | `31392e7` | `6229110` | `ba56896` | 12 | 1119 (`pass-10of10`) | 42 | 188 (`rust`) | success |
| `48904092337` | `workflow_dispatch` | `328b143` | the head | - | `2879cea` | 18 | 1228 (`pass-6of16`) | 45 | 157 (`rust`) | success |
| `48902953565` | `pull_request` | `6229110` | `a72f622` | `35268ec` | `05582fc` | 12 | 963 (`pass-10of10`) | 41 | 146 (`rust`) | success |
| `48900956561` | `pull_request` | `ba7d452` | `1d9e488` | `2df967e` | `05582fc` | 12 | 831 (`mutants-1of1`) | 44 | 188 (`rust`) | success |
| `48890635306` | `workflow_dispatch` | `a6101ef` | the head | - | `11e91e9` | 18 | 712 (`pass-9of16`) | 30 | 172 (`rust`) | success |
| `48889460511` | `workflow_dispatch` | `4540e49` | the head | - | `3f4f1d7` | 18 | 0 (`none`) | - | 94 (`coverage`) | cancelled |
| `48888607252` | `pull_request` | `2df967e` | `0435bd1` | `35268ec` | `9a85c6f` | 12 | 1045 (`pass-3of10`) | 42 | 153 (`rust`) | success |
| `48870917588` | `pull_request` | `ecfa0fc` | `c5ff8d1` | `6778e9b` | `f90defc` | 12 | 831 (`pass-8of10`) | 51 | 221 (`rust`) | success |
| `48870899971` | `pull_request` | `5be48a4` | `aec3310` | `6778e9b` | `25f4527` | 12 | 840 (`pass-4of10`) | 40 | 235 (`rust`) | success |
| `48870564840` | `workflow_dispatch` | `23c0935` | the head | - | `632041d` | 12 | 1663 (`pass-5of10`) | 34 | 210 (`rust`) | success |
| `48869898118` | `pull_request` | `9c83bf0` | `f9589f5` | `6778e9b` | `9a85c6f` | 12 | 1098 (`pass-4of10`) | 39 | 190 (`rust`) | success |
| `48710059120` | `pull_request` | `6778e9b` | `149b251` | `35268ec` | `bdee4c1` | 12 | 870 (`pass-7of10`) | 37 | 182 (`rust`) | success |
| `48710018541` | `pull_request` | `d8eda40` | `c634ca1` | `35268ec` | `bdee4c1` | 12 | 0 (`none`) | - | 0 (`none`) | cancelled |
| `48709424095` | `pull_request` | `951ecad` | `8b24ddb` | `555c4ed` | `bdee4c1` | 12 | 1048 (`pass-2of10`) | 46 | 252 (`rust`) | success |
| `48708272582` | `pull_request` | `a22e164` | `1a47f19` | `555c4ed` | `bdee4c1` | 12 | 1104 (`pass-9of10`) | 46 | 257 (`rust`) | success |
| `48704182110` | `pull_request` | `555c4ed` | `8dbc2ef` | `35268ec` | `bdee4c1` | 12 | 821 (`pass-2of10`) | 34 | 163 (`rust`) | success |
| `48702145556` | `pull_request` | `0cfb2db` | `b4cedc1` | `35268ec` | `bdee4c1` | 12 | 922 (`pass-4of10`) | - | 163 (`rust`) | cancelled |
| `48699343760` | `pull_request` | `42f12e2` | `a0e4dd1` | `947fa52` | `3721a8a` | 12 | 808 (`pass-9of10`) | 45 | 221 (`rust`) | success |
| `48697478673` | `pull_request` | `e92e934` | `bd51cb8` | `947fa52` | `bdee4c1` | 12 | 908 (`pass-9of10`) | - | 237 (`rust`) | cancelled |
| `48647124862` | `pull_request` | `947fa52` | `1e7a8f7` | `35268ec` | `3721a8a` | 12 | 811 (`pass-4of10`) | 35 | 142 (`rust`) | success |
| `48626006766` | `pull_request` | `bc8df73` | `07214fc` | `fe3f5d3` | `3721a8a` | 12 | 878 (`pass-9of10`) | 47 | 258 (`rust`) | success |
| `48488120335` | `pull_request` | `fe3f5d3` | `6d048f1` | `35268ec` | `c47efe4` | 12 | 902 (`pass-6of10`) | 39 | 232 (`rust`) | success |
| `48481262716` | `pull_request` | `403a669` | `c7ecc8c` | `ddb3de0` | `c47efe4` | 12 | 1086 (`pass-4of10`) | 44 | 255 (`rust`) | success |
| `48478264752` | `pull_request` | `ddb3de0` | `f55fff3` | `35268ec` | `c47efe4` | 12 | 870 (`pass-10of10`) | 34 | 171 (`rust`) | success |

What each pass ran, and its time, for the 10-shard cut. The properties were read from each
commit's model with the helper's `lists`. T50 moved the cut, so a part's name does not mean
the same work at both commits.

| Part | Properties at `947fa52` | Properties at `0cfb2db` | #88 (s) | #89 (s) | Median of the five later runs of #89's tree (s) |
| --- | --- | --- | --- | --- | --- |
| `pass-1of10` | `LeasedHasOneActiveLease`, `UniquePocketPosition`, `effect_HoldRecord`, `ShedVersionIsQueued` | `LeasedHasOneActiveLease`, `OneActiveLeasePerConsumer`, `effect_PullWithinLease`, `PublishAnsweredByOneRule` | 507 | 796 | 714 (657 to 869) |
| `pass-2of10` | `UnleasedHasNoActiveLease`, `UniqueRecordPosition`, `effect_PullFindsNoPocket`, `ConsumerIdAcceptedOnFirstUse` | `UnleasedHasNoActiveLease`, `OutstandingOnlyWhileLeased`, `effect_PullClaimsFrontPocket`, `QueuedRecordKeepsPosition` | 584 | cancelled at 2100 | 821 (648 to 1048) |
| `pass-3of10` | `HeldVersionNotNewer`, `PocketPositionsBelowNext`, `effect_ReleaseRequeuesPocket`, `ExclusivePocket` | `HeldVersionNotNewer`, `UniquePocketPosition`, `effect_HoldRecord`, `ShedVersionIsQueued` | 552 | 840 | 837 (700 to 1080) |
| `pass-4of10` | `HeldCopiesAgree`, `RecordPositionsBelowNext`, `effect_RequeueUnsettledRecord`, `OldestFirst` | `HeldCopiesAgree`, `UniqueRecordPosition`, `effect_PullFindsNoPocket`, `ConsumerIdAcceptedOnFirstUse` | 724 | 778 | 922 (595 to 1096) |
| `pass-5of10` | `PullBatchPositive`, `effect_PublishIntoNewPocket`, `FiredMatchesGuards`, `OneVisitPerKeyPerLease` | `PullBatchPositive`, `PocketPositionsBelowNext`, `effect_ReleaseRequeuesPocket`, `ExclusivePocket` | 488 | 339 | 295 (290 to 393) |
| `pass-6of10` | `OnePocketPerKey`, `effect_PublishNewKey`, `UnansweredStepChangesNothing`, `HeldSetStableUntilLeaseEnds` | `UniqueLeaseId`, `RecordPositionsBelowNext`, `effect_RequeueUnsettledRecord`, `LeaseIdsNeverReused` | 833 | 405 | 350 (298 to 425) |
| `pass-7of10` | `OneRecordPerKeyPerPocket`, `effect_Supersede`, `ActionsNameTheirLease_release` | `LeaseIdsBelowLast`, `effect_PublishIntoNewPocket`, `FiredMatchesGuards`, `OldestFirst` | 273 | 714 | 701 (460 to 889) |
| `pass-8of10` | `OneActiveLeasePerPocket`, `effect_DropStalePublish`, `LeaseHolderPullsWithinLease` | `OnePocketPerKey`, `effect_PublishNewKey`, `UnansweredStepChangesNothing`, `OneVisitPerKeyPerLease` | 282 | 219 | 230 (200 to 360) |
| `pass-9of10` | `OneActiveLeasePerConsumer`, `effect_PullWithinLease`, `PublishAnsweredByOneRule` | `OneRecordPerKeyPerPocket`, `effect_Supersede`, `ActionsNameTheirLease_release`, `HeldSetStableUntilLeaseEnds` | 878 | 908 | 695 (669 to 1104) |
| `pass-10of10` | `OutstandingOnlyWhileLeased`, `effect_PullClaimsFrontPocket`, `QueuedRecordKeepsPosition` | `OneActiveLeasePerPocket`, `effect_DropStalePublish`, `LeaseHolderPullsWithinLease` | 834 | 250 | 194 (130 to 243) |
| `witnesses` | - | - | 345 | 235 | 290 (283 to 355) |
| `mutants-1of1` | - | - | 701 | 620 | 607 (567 to 764) |

The other jobs, over the same runs, for the open point on gating them:

| Job | Median (s) | Range (s) |
| --- | --- | --- |
| `rust` | 185 | 142 to 258 |
| `coverage` | 110 | 75 to 177 |
| `deny` | 36 | 29 to 103 |
| `documents` | 99 | 65 to 157 |
| `image` | 94 | 16 to 113 |
| `loadgen` | 43 | 27 to 102 |
| `quint` | 41 | 30 to 51 |

**The finding: #89's timeout was the runner, not the proof.**

- The same model tree, scripts and pins passed `pass-2of10` in all five later runs that
  finished it, in 648 to 1048 s (`git diff e92e934 6778e9b` over `quint/`, `scripts/`,
  `tools/`, `Justfile`, `.github/`, `pixi.lock` and `pyproject.toml` is empty).
- The job's verify step started at 02:22:46Z and has no end time. Its later steps and its
  post steps never started. The job ended at 02:56:32Z, 35 minutes after it began, under a
  30-minute limit. Its log answers HTTP 404.
- Two legs that a newer run cancelled have an end time on every step, ran their post
  steps and kept their logs. No other job in the sampled runs has a started step with no
  end.

That the runner stopped responding is an inference from those facts. The log that would
prove it does not exist.

**The ceiling today.** At 22 shards the slowest legs took 766, 903 and 1028 s in the three
finished runs on the base's model, under decision 0022's 1200 s. `mutants-1of1` was the
slowest in two of them, and more pass shards cannot shorten it. Its 28 mutants took 23 to
50 s each in run `49023755298`.

**The two local runs**, on an arm64 Mac on 2026-12-12, today's runner (the branch at
`77b4c80`) over an export of each commit's `quint/`, so timing evidence and not
verification evidence. The maintainer ruled that they still run: "Run when the Mac is
free". `pgrep -x java` printed nothing and exited 1 before each.

| Model | Part | Canary (s) | Pass (s) | Part (s) |
| --- | --- | --- | --- | --- |
| `0cfb2db` | `pass-2of10` | 24 | 451 | 476 |
| `947fa52` | `pass-2of10` | 17 | 305 | 323 |

The receipts name the same four properties as the table above. T50's cut gave part 2 about
47% more work. At the 1.9 times CI ratio decision 0022 records, 476 s is about 15 minutes,
which agrees with the five later runs and not with a 30-minute timeout.

### Stop 1's ruling (step 2)

Put to the maintainer on 2026-12-12 with the finding above. The options were: leave the
shards and the timeout as they are (recommended), split the mutants leg too (offered as a
follow-up ticket, since this ticket's Non-goals exclude the Quint scripts), raise
`pass-shards` again, or change the 30-minute limit. The ruling, in the maintainer's words:
"option 2 but do the work now."

So the mutants part is split into shards in this ticket, by the design QM17
(`.scratch/quint-model/QM17-mutant-shards.md`, deferred until now) already holds.
`pass-shards=22` and `timeout-minutes: 30` stay. The ruling overrides this ticket's
Non-goal on `scripts/verify-quint.sh`, `scripts/verify-quint-model.py` and
`quint/verify.txt` for the mutant shards alone.

### The trigger set (step 3)

Traced at `d9ec3b6` (base `f965553`) by reading `.github/workflows/ci.yml`,
`.github/actions/setup/action.yml`, the `Justfile` (`install-quint`, `install-apalache`,
`install-quint-evaluator`, `verify-quint-part`, `verify-quint-join`, `quint`,
`check-clean`, `install-toolchain`, `install-tools`, `sync`, `install-hooks`),
`scripts/verify-quint.sh`, `scripts/verify-quint-model.py`, `scripts/install-apalache.sh`,
`scripts/install-quint-evaluator.sh`, `scripts/check-apalache-pin.sh`,
`scripts/check-quint-evaluator-pin.sh`, `tools/quint/**`, `quint/**`, `pyproject.toml`,
`pixi.lock`, `rust-toolchain.toml`, `tools.txt`, `tools-source.txt`,
`.pre-commit-config.yaml`, `.pre-commit-fix.yaml`, `.gitignore`, `.gitattributes`,
`.editorconfig`, `scripts/check-effects.sh`, `scripts/check-quint.sh`,
`scripts/check-smolvm-pin.sh`, `scripts/check-quint-studio-pin.sh` and `fuzz/.gitignore`.

Rule applied: a path is in the trigger set when a change to it can alter a Quint job's
(`quint-part` or `quint`) result while every unconditional gate job (`rust`, `coverage`,
`deny`, `documents`, `image`, `loadgen`) stays green. "Alter" includes altering it
silently so that it checks less.

#### Trigger set

One line per pattern, with `file:line` evidence (pending Stop 2 ruling on `tools.txt`,
`tools-source.txt`, the classifier's filenames and `scripts/tests/test_ci_changes.py`):

- `quint/**` — `scripts/verify-quint.sh:730,789,811,1119,1122,1139,1236,1241`,
  `scripts/verify-quint-model.py:354-412`. Holds `pachinko.qnt`, `verify.txt`, every
  `mutants/*.patch` and directory-entry checks; `documents` only typechecks `*.qnt`
  (`scripts/check-quint.sh:69-76`) and runs neither `verify`, `verify.txt` nor mutants.
- `scripts/verify-quint.sh` — `.github/workflows/ci.yml:236,273`, `Justfile:552,563`,
  `scripts/verify-quint.sh:212,1241`. Runner for `verify-quint-part` and
  `verify-quint-join`, digested into every receipt; no unconditional job runs it.
- `scripts/verify-quint-model.py` — `scripts/verify-quint.sh:213,324,875,1216,1241`.
  Model parser, shard cutter, partition guard, receipt writer and join verifier, digested
  into every receipt; no unconditional job runs it.
- `scripts/install-apalache.sh` — `.github/workflows/ci.yml:232`, `Justfile:96,627`.
  Installs Apalache in `quint-part` and runs `--check` on every `just quint` call;
  `documents` invokes only `just quint typecheck`, which exits at
  `scripts/install-apalache.sh:290` before checking the pin, CLI, stamp or Java.
- `scripts/install-quint-evaluator.sh` — `.github/workflows/ci.yml:233`, `Justfile:107,628`.
  Installs the Rust evaluator in `quint-part` and runs `--check` on every `just quint`
  call; `documents` invokes only `just quint typecheck`, which exits at
  `scripts/install-quint-evaluator.sh:437` before checking the pin, platform, CLI or stamp.
- `scripts/check-apalache-pin.sh` — `scripts/install-apalache.sh:82`. Called by
  `install-apalache` and by `install-apalache.sh --check` before every `just quint verify`.
  `rust` also calls it in `just lock-check` (`.github/workflows/ci.yml:48`,
  `Justfile:196`), but weakening it or branching on `.quint/` or `tools/quint/node_modules/`
  (absent in `rust`, present in `quint-part`) leaves `rust` green while silently making
  `quint-part` check less or fail.
- `scripts/check-quint-evaluator-pin.sh` — `scripts/install-quint-evaluator.sh:99`. Called
  by `install-quint-evaluator` and by `install-quint-evaluator.sh --check` before every
  `just quint verify`. `rust` also calls it in `just lock-check`
  (`.github/workflows/ci.yml:48`, `Justfile:197`), with the same silent-weakening and
  context-difference gap as `scripts/check-apalache-pin.sh`.
- `tools/quint/**` — `.github/workflows/ci.yml:231,267`, `Justfile:86`
  (`npm ci --prefix tools/quint` reads `tools/quint/package.json`,
  `tools/quint/package-lock.json` and `tools/quint/.npmrc`), `scripts/install-apalache.sh:41,83-85`,
  `scripts/check-apalache-pin.sh:24,59,61`, `scripts/install-quint-evaluator.sh:47,100-101,139,143`,
  `scripts/check-quint-evaluator-pin.sh:28,137`. `documents` runs only `check-quint`
  (`typecheck`) and `rust` runs only `lock-check`, so changes to `.npmrc` (such as
  `ignore-scripts=true` at `tools/quint/.npmrc:4`), transitive npm packages, or the
  Apalache and evaluator pins can alter `quint-part` or `quint` while every unconditional
  job stays green.
- `Justfile` — `.github/workflows/ci.yml:231-239,267-274`,
  `Justfile:11,29,85-86,95-96,106-107,551-563,626-629,688-689`. Sets `PATH` and
  `QUINT_HOME` and defines every recipe the Quint jobs call (`install-quint`,
  `install-apalache`, `install-quint-evaluator`, `verify-quint-part`, `verify-quint-join`,
  `quint`, `check-clean`). Whole file: narrowing requires a Justfile parser.
- `pyproject.toml` — `.github/actions/setup/action.yml:31`,
  `pyproject.toml:16,21-22,40,45,48`, `scripts/check-quint-evaluator-pin.sh:97,121`. Pins
  `python`, `just`, `nodejs`, `openjdk`, `biscuit-games-tooling` and pixi platforms. No
  unconditional job executes `openjdk` (`Justfile:629`, `scripts/install-apalache.sh:43,224,290`),
  so an `openjdk` or runtime change can alter `quint-part` while every unconditional job
  stays green.
- `pixi.lock` — `.github/actions/setup/action.yml:26,32`, `Justfile:149`. Locked solve for
  `python`, `just`, `nodejs`, `openjdk` and `biscuit-games-tooling`, including `openjdk`
  which no unconditional job runs.
- `tools.txt` — `.github/actions/setup/action.yml:64,71`, `Justfile:11,71`. `install-tools`
  puts binary crates in `.tools/bin`, which `Justfile:11` prepends ahead of `/usr/bin` on
  `PATH` for every recipe. Because `quint-part` and `quint` call bare-name utilities
  (`curl`, `tar`, `sha256sum`, `cmp`, `cut`, `tail`, `date`, `lsof`) that no unconditional
  job invokes via `PATH` (`scripts/check-smolvm-pin.sh` and
  `scripts/check-quint-studio-pin.sh` call `/usr/bin/*` by absolute path), a change here
  installing a shadowing binary can alter a Quint job (including silently) while every
  unconditional job stays green. Stop 2 confirms keeping it here versus moving it to the
  setup-only class.
- `tools-source.txt` — `.github/actions/setup/action.yml:64,71`, `Justfile:11,72`. Installs
  source-built crates into `.tools/bin` ahead of `/usr/bin` on `PATH`; same shadowing
  mechanism as `tools.txt` (`rust` also checks `rustqual`'s version at `Justfile:430`).
  Stop 2 confirms keeping it here versus moving it to the setup-only class.
- `.gitignore` — `.github/workflows/ci.yml:232-233,236,239,274`, `Justfile:29,688-689`,
  `.gitignore:76-81`. `just check-clean` reads git ignore rules; `/.quint/` and
  `/_apalache-out/` are created only by `quint-part`, so removing either leaves every
  unconditional job green while failing every `quint-part` leg.
- `.gitattributes` — `.github/workflows/ci.yml:225,261`, `.gitattributes:1`,
  `.editorconfig:34`. `actions/checkout` applies `.gitattributes` to checked-out bytes of
  `quint/**` and `scripts/**`; `.editorconfig:34` notes `editorconfig-checker` skips
  `*.patch` by default, so an attribute change affecting `quint/mutants/*.patch` or
  `quint/` can alter digests or break `verify-quint.sh` while every unconditional job stays
  green.
- `.github/actions/setup/**` — `.github/workflows/ci.yml:228-230,264-266`,
  `.github/actions/setup/action.yml:10-14,28-35`. Invoked with `cache-key: quint` by both
  Quint jobs; a change branching on `inputs.cache-key == 'quint'` or altering `pixi-version`
  or environment activation affecting `openjdk` or `QUINT_HOME` can alter a Quint job while
  every unconditional job stays green.
- `.github/workflows/ci.yml` — `.github/workflows/ci.yml:192-275,299-308`. Defines
  `changes`, `quint-part` and its matrix, `quint`, and `check`'s skip rule.
- `scripts/ci_changes.py` (draft name before Stop 2; superseded by
  `scripts/ci_quint_exempt.py`) — the classifier executed by `changes`. A change to it
  can alter whether `quint-part` and `quint` run while every unconditional job stays
  green.
- `scripts/ci-changes-patterns.txt` (draft name before Stop 2; superseded by
  `scripts/quint-exempt-paths.txt`) — the pattern file read by `changes`. A change to it
  can drop a trigger pattern and skip the Quint jobs while every unconditional job stays
  green.

#### Setup-only class (excluded from trigger set)

Paths read only by `.github/actions/setup/action.yml`, never read past setup by
`quint-part` or `quint`, and executed identically by unconditional gate jobs:

| Path | Where setup reads it | Unconditional job that catches a break |
| --- | --- | --- |
| `rust-toolchain.toml` | `.github/actions/setup/action.yml:40`, `Justfile:55-56` (`just install-toolchain`) | `rust` (`.github/workflows/ci.yml:41,47`, setup plus `check-toolchain` and builds), and `coverage`, `deny`, `documents`, `loadgen` (setup) |
| `Cargo.toml`, `Cargo.lock`, `crates/libpachinko/Cargo.toml`, `crates/pachinko/Cargo.toml`, `fuzz/Cargo.toml`, `fuzz/Cargo.lock`, `loadgen/Cargo.toml`, `loadgen/Cargo.lock` | `.github/actions/setup/action.yml:48,77`, `Justfile:146-148` (`Swatinem/rust-cache` and `cargo fetch --locked` in `just sync`) | `rust` (`.github/workflows/ci.yml:41,48`, setup plus `lock-check` and builds), `coverage`, `deny`, `loadgen`, and `documents` (setup) |
| `.pre-commit-config.yaml`, `.pre-commit-fix.yaml` | `.github/actions/setup/action.yml:90,95`, `Justfile:211-213` (`actions/cache` key and `just install-hooks`, writing only `$RUNNER_TEMP/prek` and `.git/hooks/pre-commit`) | `documents` (`.github/workflows/ci.yml:114,129-130`, setup plus `lint` and `check-docs`), and `rust`, `coverage`, `deny`, `loadgen` (setup) |
| `lychee.toml`, `README.md` | `.github/actions/setup/action.yml:95`, `Justfile:213`, `.pre-commit-config.yaml:157` (`just install-hooks` warms lychee against `README.md` with `--config lychee.toml`) | `documents` (`.github/workflows/ci.yml:129-130`, `lint` and `check-docs`), and `rust`, `coverage`, `deny`, `loadgen` (setup) |

#### Paths looked at and left out

Confirmed by reading the `Justfile`, `scripts/verify-quint.sh`,
`scripts/verify-quint-model.py`, `scripts/install-apalache.sh`,
`scripts/install-quint-evaluator.sh`, `scripts/check-apalache-pin.sh`,
`scripts/check-quint-evaluator-pin.sh` and `quint/pachinko.qnt`, not by inference:

- `crates/**` (sources, tests, benches, `crates/libpachinko/clippy.toml`, READMEs; Cargo
  manifests are in setup-only): zero references in any Quint recipe or script past setup.
- `double/**`: zero references in any Quint recipe or script.
- `docs/**` (including `docs/specs/**` and `docs/specs/pachinko.allium`): zero file reads
  in any Quint recipe or script (the only occurrences of `docs` are literal how-to strings
  in error messages and the Quint CLI subcommand word `docs`). `AGENTS.md:59` requires a
  change to a modelled rule, invariant or guarantee to update `quint/pachinko.qnt` in the
  same change (`quint/**`), and `documents` runs `check-specs` and `analyse-specs`
  unconditionally (`.github/workflows/ci.yml:136-137`).
- `loadgen/**` (sources and tests; `loadgen/Cargo.{toml,lock}` are in setup-only): zero
  references in any Quint recipe or script past setup.
- `fuzz/**` (sources and `fuzz/.gitignore`; `fuzz/Cargo.{toml,lock}` are in setup-only):
  zero references past setup, and the Quint jobs write nothing inside `fuzz/`.
- Root `.npmrc`: absent from the repository; `Justfile:86` runs
  `npm ci --prefix tools/quint`, which reads project config from `tools/quint/.npmrc`
  alone (covered by `tools/quint/**`), not from the repository root (confirmed with
  `npm config list --prefix`).
- `scripts/check-quint.sh`: run only by `just check-quint` in the unconditional
  `documents` job (`.github/workflows/ci.yml:141`), never by `quint-part` or `quint`.
- Other scripts in `scripts/` (`check-effects.sh`, `check-smolvm-pin.sh`,
  `check-quint-studio-pin.sh`, `diagrams.py`, `initialize.sh`, `install-smolvm.sh`,
  `install-quint-studio.sh`, `smolvm.sh`, `studio.sh`, `shell_fences.py`): never called
  by `quint-part`, `quint` or `.github/actions/setup`.
- `tools/smolvm/**` and `tools/quint-studio/**`: macOS smolvm and Quint Studio pins and
  provisioning scripts, never read by `quint-part` or `quint`.
- `.github/workflows/{audit,fuzz,mutants,pages,release}.yml` and
  `.github/copilot-instructions.md`: separate workflows and agent adapter, never read by
  `ci.yml`'s Quint jobs.
- `tests/**`, `tickets/**`, `.scratch/**`, `.agents/**`, `.claude/**`, `.codex/**`,
  `allium-skill-reference/**`, `.config/nextest.toml`, `AGENTS.md`, `CLAUDE.md`,
  `CHANGELOG.md`, `LICENSE`, `SECURITY.md`, `Dockerfile`, `.dockerignore`,
  `.editorconfig`, `.markdownlint-cli2.jsonc`, `_typos.toml`, `clippy.toml`, `deny.toml`,
  `renovate.json`, `rustfmt.toml`, `rustqual.toml`, `taplo.toml`: none is read by
  `quint-part`, `quint` or `.github/actions/setup` in a way that can change the job's
  result.
- `scripts/tests/test_ci_changes.py` (draft name before Stop 2; superseded by
  `scripts/tests/test_ci_quint_exempt.py`, which stays non-exempt under `scripts/`): run
  unconditionally by `documents` and never read by `changes`, `quint-part` or `quint`.

#### Result after Stop 2: the exempt list

Stop 2 ruled an **exempt list** (`scripts/quint-exempt-paths.txt`) instead of a trigger
list, together with `pixi-only: 'true'` on `.github/actions/setup/action.yml` for
`changes`, `quint-part` and `quint`. Re-reading `.github/actions/setup/action.yml`,
`.github/workflows/ci.yml`, `Justfile` (`install-quint`, `install-apalache`,
`install-quint-evaluator`, `verify-quint-part`, `verify-quint-join`, `quint`,
`ci-changes`, `check-clean`), `scripts/verify-quint.sh`, `scripts/verify-quint-model.py`,
`scripts/install-apalache.sh`, `scripts/install-quint-evaluator.sh`,
`scripts/check-apalache-pin.sh`, `scripts/check-quint-evaluator-pin.sh`,
`scripts/ci_quint_exempt.py` and `tools/quint/**` confirms that none of those three jobs
or their `pixi-only` setup reads `.tools`, `cargo`, `rustup`, `prek`, or any of the 12
exempt directories or 19 exempt root files in a way that can change the job's result
(`just check-clean` runs `bg-project-check clean` from `.pixi/envs/default/bin`, hashing
every tracked file to prove the run wrote nothing and reading `pyproject.toml`,
`.gitignore` and `.gitattributes`, all non-exempt). None of the ruled exempt entries needs
removal.

- **Exempt directories (`dir/**`, 12):** `.agents/**`, `.claude/**`, `.codex/**`,
  `.scratch/**`, `allium-skill-reference/**`, `crates/**`, `docs/**`, `double/**`,
  `fuzz/**`, `loadgen/**`, `tests/**`, `tickets/**`.
- **Exempt root files (exact path, 19):** `.dockerignore`, `.markdownlint-cli2.jsonc`,
  `AGENTS.md`, `CHANGELOG.md`, `CLAUDE.md`, `Cargo.lock`, `Cargo.toml`, `Dockerfile`,
  `LICENSE`, `README.md`, `SECURITY.md`, `_typos.toml`, `clippy.toml`, `deny.toml`,
  `lychee.toml`, `renovate.json`, `rustfmt.toml`, `rustqual.toml`, `taplo.toml`.
- **Tracked top-level entries that stay OFF the list (non-exempt, run Quint):**
  directories `.config/`, `.github/`, `quint/`, `scripts/`, `tools/`; root files
  `.editorconfig`, `.gitattributes`, `.gitignore`, `.pre-commit-config.yaml`,
  `.pre-commit-fix.yaml`, `Justfile`, `pixi.lock`, `pyproject.toml`, `rust-toolchain.toml`,
  `tools-source.txt`, `tools.txt`; plus any unlisted or newly added top-level file or
  directory (such as `.apalache.json`, `.quint`, or `scripts/.gitattributes`).

### Stop 2's ruling (step 4)

Ruled by the maintainer on 2026-12-12, through the question dialog, after checkpoint T56-1.
The quoted words are the options chosen.

- **The list.** "Safe directories skip". The trigger set becomes an exempt list: the Quint
  jobs are skipped only when every changed path is in a listed safe directory or is a listed
  safe root file. A path nobody listed runs them. The first dialog offered it by path; the
  maintainer asked "can't you just trigger based on the directory?", and chose this
  directory form over "Quint directories trigger" and "Only quint/ triggers". Over the 30
  first-parent merges of `quint-spec` ending at `5d4b9fb`, the first two run Quint on the
  same 17, and `quint/` alone on 12. `docs/specs/` is exempt with the rest of `docs/`.
- **The classifier.** "All from the base". `changes` runs the base commit's own recipe,
  script and list. A base that has none runs the Quint jobs.
- **A retargeted pull request.** "Run on edited". Ruled again on 2026-12-13, when control 8
  showed the run can test the merge with the old base: "Turn check red on a retarget".
- **Setup.** "changes and Quint jobs": the setup action gains a pixi-only mode, which
  `changes`, `quint-part` and `quint` use.
- **`check`.** "Both skipped or both green", with each gate job named.
- **The mutant shards.** "QM17's design, 3 shards": `pachinko_walk mutant-shards=3`, so 26
  legs.
- **The decision index.** "0036, noting 0032 is free".

Where the tests live (`scripts/tests/`, `unittest`, the file named in the recipe) was not
disputed by any reviewer and stands as the ticket recommends.

### Decision 0028 (step 5)

Landed at `bfe9fbb`, revised at `a49b438` after review T56-2:

- `docs/decisions/0028-ci-quint-exempt-paths.md` records the exempt-list rule, why it is an
  exempt list and not a trigger list (comparing with the broad directory-based trigger list
  at 17 of 30 first-parent merges and noting step 3's narrow named-file trigger list at 15
  of 30), the `changes` job and `HEAD^1` worktree execution via
  `just --justfile "$wt/Justfile" --working-directory "$wt"`, `on.pull_request.types`
  including `edited`, `pixi-only: 'true'` setup, the `check` expression and
  `CONVENTIONS.md` §10 rule, the reversal of QM18's non-goal ("no path filter on the
  jobs"), the maintenance rule turned round (including the `check-clean` qualification and
  base-recipe argument compatibility), that the filter guards against mistakes and not a
  hostile pull request, that a green `check` on an exempt pull request says nothing about
  the model or its base, the verified runs (`48704182110` head `555c4ed` / merge `8dbc2ef`
  on `quint/` tree `bdee4c1`, matching #89's tree; `49023755298` head `f965553` / merge
  `6090551` on `quint/` tree `01403f2`), that the lost runner on #89 is an inference, and
  the exact facts on pull request #54 as of 2026-12-12.
- `docs/decisions/0022-quint-model-of-the-queue.md` carries a dated `2026-12-12` note in
  its CI paragraph, an exemption note in its consequences and a Related pages link pointing
  at decision 0028.
- `docs/decisions/README.md` adds row `0028`, notes the amendment to `0022`, and sets the
  next decision to `0036` (`0029` reserved by T47, `0030` by T60, `0031` by T67, `0033` by
  T69, `0034` by T52, `0035` by T36; `0032` is free; T47 merged at `5d4b9fb` without
  landing `0029`).
- `docs/manifest.yml` registers `decisions/0028-ci-quint-exempt-paths.md` with
  `canonical_for: [decision_ci_quint_exempt]`, matching its frontmatter in the same field
  order.

### Red tests, then green (step 6)

**Initial red run** at `8d17657` (with uncommitted `scripts/tests/test_ci_quint_exempt.py`
before creating `scripts/ci_quint_exempt.py` and `scripts/quint-exempt-paths.txt`),
builder sandbox (`Python 3.12.16`):

```text
$ python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py
[unittest progress line and 49 subtest/test failure tracebacks shortened;
 19 test methods ran, 49 subtest/test failures, 0 errors]
Ran 19 tests in 4.060s

FAILED (failures=49)
exit 1
```

Zero errors; all 49 subtest/test failures were missing `scripts/ci_quint_exempt.py` or
missing `scripts/quint-exempt-paths.txt`.

**Review T56-2 red run** at `1f22e54` (with uncommitted new tests in
`scripts/tests/test_ci_quint_exempt.py` before fixing `scripts/ci_quint_exempt.py`),
builder sandbox (`Python 3.12.16`):

```text
...FFFFFFFF.FFFFFFFFFFFF.F..............
[21 failure tracebacks omitted: 8 emit line-separator cases produced 2-line stderr,
 12 exempt-list control/line-separator cases failed including comment_vt_injects_quint
 through entry_vt returning quint=false instead of quint=true, and the stub-git diff
 test reported '--ignore-submodules=none' missing from diff args]
----------------------------------------------------------------------
Ran 22 tests in 9.518s

FAILED (failures=21)
EXIT=1
```

**Green run and history checks** at `a49b438`, builder sandbox (`Python 3.12.16`):

```text
Python 3.12.16
......................
----------------------------------------------------------------------
Ran 22 tests in 9.302s

OK
EXIT=0
=== pull_request 947fa52 0cfb2db ===
ci-changes: not exempt quint/mutants/qm03-claim-ignores-held-lease.patch
quint=true
EXIT=0
=== pull_request b35537a ddb3de0 ===
ci-changes: all 10 paths exempt
quint=false
EXIT=0
=== pull_request 13d172b^ 13d172b ===
ci-changes: not exempt .github/workflows/ci.yml
quint=true
EXIT=0
=== push b35537a ddb3de0 ===
ci-changes: fallback: event is push, not pull_request
quint=true
EXIT=0
=== pull_request 0000000000000000000000000000000000000000 ddb3de0 ===
ci-changes: fallback: base commit 0000000000000000000000000000000000000000 does not resolve
quint=true
EXIT=0
```

The builder's sandbox had no `just`, `pixi`, `prek`, `actionlint` or `shellcheck`, so the
manager ran the recipes locally: see "Verification output".

### The CI runs (step 7)

The maintainer approved each push, pull request, dispatch and clean-up by name on
2026-12-12 and 2026-12-13, before it started. Controls 1 to 7 tested `b3d2888` or a
throwaway commit on it.

| Control | Run | Attempt | Commit tested | `changes` | Quint jobs | `check` |
| --- | --- | --- | --- | --- | --- | --- |
| 1. True path, pull request #97 | `https://github.com/BiscuitBin/pachinko/actions/runs/49066014486` | 1 | merge `78f2491` into `5d4b9fb` | `quint=true`, `fallback: base commit 5d4b9fb69e9b2b3c9f6cf9b88eaefbe0b44fa915 has no ci-changes recipe or script` | 26 legs and `quint` success | success |
| 2. Docs only, pull request #98 | `https://github.com/BiscuitBin/pachinko/actions/runs/49066123569` | 1 | merge `58a0145` into `b3d2888` | `quint=false`, `all 1 paths exempt` | both skipped | success |
| 3. Foreign part `pachinko_walk.pass-23of22` | `https://github.com/BiscuitBin/pachinko/actions/runs/49067259730` | 1 | `7a88ae0` | `quint=true`, `fallback: event is workflow_dispatch, not pull_request` | the foreign leg failure, 26 legs success, `quint` skipped | failure |
| 4. No `pachinko_walk.mutants-3of3` | `https://github.com/BiscuitBin/pachinko/actions/runs/49068277573` | 1 | `e0ef70b` | `quint=true`, `fallback: event is workflow_dispatch, not pull_request` | 25 legs success, `quint` failure (`no receipt for pachinko_walk.mutants-3of3`) | failure |
| 5. `changes` exits 1 | `https://github.com/BiscuitBin/pachinko/actions/runs/49066123596` | 1 | `fc83b17` | failure | both skipped | failure |
| 6. `changes` skipped | `https://github.com/BiscuitBin/pachinko/actions/runs/49066125615` | 1 | `c40d74d` | skipped | both skipped | failure |
| 7. `quint-part` skipped, own list loosened, pull request #99 | `https://github.com/BiscuitBin/pachinko/actions/runs/49066126142` | 2 | merge `c20fe0a` into `b3d2888` | `quint=true`, `not exempt .github/workflows/ci.yml` | both skipped | failure |
| 8, before the fix. Base changed, pull request #100 | `https://github.com/BiscuitBin/pachinko/actions/runs/49079926159`, then `https://github.com/BiscuitBin/pachinko/actions/runs/49080264677` | 1, 1 | merge `039a828` into `f2302d0`, both times | `quint=false`, `all 1 paths exempt`, both times | skipped, then none started | success, then cancelled by the manager |
| 8, with the fix. Base changed, pull request #102 | `https://github.com/BiscuitBin/pachinko/actions/runs/49100175632`, then `https://github.com/BiscuitBin/pachinko/actions/runs/49100566173` | 1, 1 | merge `7c273e9` into `4a99bad`, then merge `06bcecc` into `5d4b9fb` | `quint=false`, then failure (`The base branch changed, ...`) | both skipped, both times | success, then failure |
| 1 again, on `4a99bad`, pull request #97 | `https://github.com/BiscuitBin/pachinko/actions/runs/49100169023` | 1 | merge `e8c1cc8` into `5d4b9fb` | `quint=true`, the fallback of control 1 | 26 legs and `quint` success | success |

- In every completed run, each gate job the table does not name succeeded, so controls 6 and 7 are red
  by a skip alone.
- Control 7's first attempt also failed `documents`: GitHub's API answered 403 (rate limit)
  while prek installed lychee. Only the failed jobs were run again.
- Control 7 loosened the pull request's list with `.github/**` alone. Its classifier tests
  passed against that list, so the reason line shows the base's list decided.
- Controls 6 and 7 use `if: github.event_name == 'never'`, since actionlint refuses a bare
  `if: false`.
- Times in control 1: `changes` 8 s, the slowest leg 814 s (`pass-17of22`), the mutant
  shards 379, 258 and 201 s (one leg took up to 1028 s before), `quint` 16 s. Every job is
  under decision 0022's 20 minutes.
- Control 8 was added because decision 0028 claimed what no control had shown. It found that
  the run a base change starts may still test the old merge (it did for #100 and did not for
  #102), so `edited` alone could turn
  `check` green again. The maintainer ruled "Turn check red on a retarget".
- `Justfile`, `scripts/verify-quint.sh` (comments) and `.github/workflows/ci.yml` changed
  after control 1, so the true path ran again on `4a99bad` (the last row; its slowest leg
  took 724 s, `pass-22of22`). Run `49069784853` had passed the same way on `f2302d0`. The
  only later commit touches `docs/`, `tickets/`, and the words of one comment and one
  message in `ci.yml`.
- The throwaway pull requests #98, #99, #100 and #102 were closed unmerged, and the
  `t56-ctl-*` branches deleted.

### The stretch (step 8)

Assessed from step 1's CI measurements and the repository's verification architecture. All
saved-second numbers below are **projections** — no 26-leg CI run exists yet, and actual
wall-time savings depend on which leg finishes last under GitHub runner variance:

- **Mutants only when `quint/mutants/**` or `quint/pachinko.qnt` changes.**
  - *Projected savings:* On the 24-leg runs in step 1 (`49025380247`, `49023755298`,
    `49021297117`, `48918015677`), the slowest pass leg took up to 903 s and the 28
    mutants took 23 to 50 s each in `49023755298` (1028 s in one unsharded leg). After
    Part A splits the mutants into 3 shards (`10`, `9`, `9` patches), each mutant shard is
    projected to take roughly 250 to 500 s, well below the slowest pass shard (assuming a
    pass shard finishes last, which no 26-leg run has measured yet). Skipping the 3 mutant
    shards on a non-exempt infrastructure pull request (`Justfile`, `pixi.lock`,
    `tools/quint/**`, `scripts/verify-quint*`) is therefore projected to save **0 s of
    wall time** whenever a pass leg finishes last, and only 3 of 26 legs (~11.5% of Quint
    runner count), while risking silent mutant regressions if a runner, pin or Apalache
    change alters mutant execution. Conversely, skipping the 22 pass shards and witnesses
    on a `quint/mutants/**`-only pull request is projected to save 23 of 26 legs and cut
    wall time from ~900 s to ~500 s, but pure mutants-only pull requests are rare (almost
    every mutant change lands alongside a model change in `quint/pachinko.qnt`), and
    `verify-quint-join` requires every part's receipt to come from the same tree digests.
    Skipping passes would force the join to accept a partial-tree run or reuse an older
    commit's pass receipts, breaking decision 0022's single-tree join guarantee.
- **Witnesses separately.**
  - *Projected savings:* In step 1 (`947fa52` to `0cfb2db`), `pachinko_walk.witnesses`
    took 235 to 355 s (median 290 s) — 1 of 26 legs (~3.8% of runner count) and projected
    **0 s of wall time** whenever another leg finishes last. Any edit to
    `quint/pachinko.qnt` can make a rule unreachable and break a witness, so witnesses
    cannot safely be skipped on model changes either.
- **Per-property selection.**
  - *Feasibility:* Infeasible for this model. Every property in `quint/pachinko.qnt` is
    checked over the whole shared `init`/`step` state machine of module `pachinko`: editing
    any guard, rule, ghost (`prev`/`last`) or helper can violate any invariant, not only
    invariants syntactically mentioning one identifier. Furthermore, `verify-quint-join`
    Check 2 and Check 7 require the pass receipts to partition all 44 properties with each
    shard's pass names in shard order within that shard.

**Recommendation:** Do **not** implement per-part or per-property selection, and do not
open a follow-up ticket now. The exempt-list skip already removes all 26 legs on non-Quint
pull requests, and Part A's 3 mutant shards are projected to bring mutants well under the
pass ceiling. If mutants-only pull requests ever become frequent enough to justify a
separate partial-join mode, a narrow follow-up outline is held under Open points (as T74).

### The handbook (step 9)

Landed at `a49b438`, `bfe9fbb` (Part B) and `8d17657` (Part A):

- `docs/decisions/0028-ci-quint-exempt-paths.md`, `docs/decisions/README.md`,
  `docs/manifest.yml`, `docs/decisions/0022-quint-model-of-the-queue.md`.
- `docs/reference/quality-gates.md` (gate 22 `test-ci-changes`, gate 23 `check-clean`,
  failure table row, full CI table with `changes`, `pixi-only`, `quint-part`, `quint` and
  `check`, `On main`, Related pages).
- `docs/reference/commands.md` (`just ci-changes`, `just test-ci-changes`, updated
  `just check` gate count from twenty-one to twenty-two, plus Part A's mutant-shards rows).
- `docs/reference/configuration.md` (`scripts/quint-exempt-paths.txt`,
  `scripts/ci_quint_exempt.py`, plus Part A's `quint/verify.txt` and helper descriptions).
- `docs/project/repository-map.md` (`scripts/` row).
- `tickets/CONVENTIONS.md` §10 (`check`'s skip rule and two-line requirement for new gate
  jobs).

`just check-docs` and `just lint` pass inside `just check`: see "Verification output".

### Adversarial reviews (T56-1, T56-2, T56-3)

**T56-1**, over the plan at `77b4c80`, before Stop 2. Three Codex runs with
`-m gpt-6.2-sol`, read-only: conformance, breakage, and the mutant shards. The builder is a
remote Gemini agent, so the reviewers share neither its harness nor its model. The manager,
who wrote neither the plan nor a review, triaged the findings.

- Valid, and answered by a ruling: the trigger list missed `scripts/.gitattributes`, a
  tracked `.quint`, entries under `.tools/` and `.apalache.json` (B01, B02, B03, C01); the
  recipe still came from the pull request (B06, C02, MS-08); hooks, Cargo configuration and
  the shared `.tools` cache reached the Quint jobs through full setup (B04, B05).
- Valid, for the implementation: the checkout's identity (B07, C03), the meaning of a
  pattern and an empty list (B08, C04), exact output bytes (B09, C05), a gate job added
  later (B10, C07), unittest discovery (B14, C08), the composite action's inputs (B15, C09),
  QM17's old counts and missing files (B16, C12, MS-03, MS-06, MS-07), shard wording (C13,
  MS-02, MS-04, MS-05), and the rerun rule of step 11 (B13, C14).
- Valid as a limit that decision 0028 states: an exempt pull request says nothing about its
  base (B12).
- Rejected: the merge SHA in the concurrency group (B11), since each push makes a new merge
  commit and no run would cancel the one before it; and a patch edited while a run reads it
  (MS-01), which predates this ticket and needs a second writer in the checkout.

**T56-2**, over the filter at `1f22e54`, before the first push to a pull request. Two Codex
runs with `-m gpt-6.2-sol`, conformance and breakage. The builder fixed the valid findings
at `a49b438` and `b8b1e25`:

- a control character in the exempt list could turn the rest of a comment into an entry
  (B02, C01), the one real hole;
- the failed-diff test never reached the diff (C02), and the reason could span two lines
  (C06);
- submodule changes a Git setting could hide (B04), and a `JUST_*` variable that could pick
  another `Justfile` (B01);
- the Part B verification block passed when every command failed (C03);
- control 7 also loosens the pull request's own list, so it proves the base's list decides
  (C04, C05);
- wording, counts and citations (B05, C07 to C15).

Rejected: a Git graft that fakes a second parent (B03), since nothing in the workflow writes
one.

**T56-3**, the closing review, over `5d4b9fb...b3d2888` and the CI runs, by one Codex run
with `-m gpt-6.2-sol`, both questions in one brief. It found no way for a fresh run to pass
wrongly. The manager triaged its seven findings and applied them as wording: a green
`check` can be older than its base (stated in decision 0028, and already the ruling in
`docs/reference/quality-gates.md`), the run that proves the base's model, the never-true
condition of controls 6 and 7, what a receipt ties to the tree, where an explicit
mutant-shard count is checked, what `check-clean` sees in CI, and a push that leaves #54 in
conflict. `origin/quint-spec` had not moved since the merge at `6121ae2`.

All three used the model `CONVENTIONS.md` §14 prints. The manager did the triage, having
written neither the change nor a review at that point. After control 8, one more Codex run read `f2302d0..4a99bad` alone. It confirmed the step's
condition for every event and the red `check`. Its narrow cases are stated as limits in
decision 0028. T56-1's C06, which asked for a retarget control, is answered by control 8;
it had been left without a verdict. The fixes after T56-2 were the builder's; those after T56-3
were the manager's.

### Verification output (step 11)

By the manager, on an arm64 Mac.

**Part A, the whole run**, at `8d17657`. Later commits change only comments in
`scripts/verify-quint.sh` and `quint/verify.txt`, and nothing else the verifier reads.

```text
whole: exit 0
verify-quint: quint: verified in 4442 s: 1 instance, 44 properties, 11 witnesses, 28 mutants, 62 runs, 1 receipt
verify-quint: quint: part pachinko_walk.mutants-1of3 done in 181 s: 10 runs; a receipt, not a verdict
verify-quint: quint: part pachinko_walk.mutants-2of3 done in 131 s: 9 runs; a receipt, not a verdict
verify-quint: quint: part pachinko_walk.mutants-3of3 done in 131 s: 9 runs; a receipt, not a verdict
```

A departure from the Part A script: the other 23 parts were not run locally, to leave the
machine to the other tickets. CI ran all 26 at `78f2491` (control 1), and the join and its
controls ran locally over those 26 receipts, at `b3d2888`:

```text
join: exit 0
verify-quint: quint: verified in 8331 s: 1 instance, 44 properties, 11 witnesses, 28 mutants, 83 runs, 26 receipts
```

The order of each shard's slugs matches the lists written by hand in the Part A script, and
the mutants caught in the whole run are those caught in the three shards.

Each red control exited 1 with the message named:

- At `8d17657`, before any run: `count-zero`, `count-twice` (a second count), `count-none`
  (`which the model does not have`), `count-twenty-nine` and `count-no-patch` (`more shards
  than`), `part-no-patch`, `part-4of3`, `part-1of2` and `part-1of1` (`is not a part of`),
  `broken-patch` (`does not apply`, whole and shard 1), `header-1` to `header-3`, `nul-1` to
  `nul-3`, and `partition-drop` (`is in no shard`). With shard 1's patch broken, shards 2
  and 3 still wrote their receipts.
- At `b3d2888`, the join: `no-pass`, `no-mutants-3` (`no receipt for`), `mutant-twice`
  (`two receipts`), `other-patch` (`was made on another`), `patch-dropped` (`is not a patch
  of`), `swapped` (`belongs to another part`) and `join-no-patch` (`more shards than`).

**Part B**, the block under Verification run as written, at `f2302d0` (exit 0):

```text
Ran 22 tests in 10.072s
OK
case pr-quint: quint=true | ci-changes: not exempt quint/mutants/qm03-claim-ignores-held-lease.patch
case pr-exempt: quint=false | ci-changes: all 10 paths exempt
case pr-ciyml: quint=true | ci-changes: not exempt .github/workflows/ci.yml
case push-event: quint=true | ci-changes: fallback: event is push, not pull_request
case missing-base: quint=true | ci-changes: fallback: base commit 0000000000000000000000000000000000000000 does not resolve
Validated 58 pages and 59 canonical topics.
All checks passed and the worktree is unchanged.
block exit 0
```

`just check` ended the same way at `4a99bad`, with `git status --short` printing nothing.

### Handed back

For the maintainer:

- `.github/workflows/ci.yml` now starts a run when a pull request's title or description is
  edited, and that cancels one in progress. A change of its base branch turns `check` red
  until a push, or until it is closed and reopened.
- A `documents` job can fail on GitHub's API rate limit while prek downloads lychee
  (control 7, attempt 1). Running the failed job again cleared it. It predates this ticket.
- Whether `main` should require a branch to be up to date is open in the light of decision
  0028's stale-verdict consequence. The handbook's ruling is that it need not be.

Stale sentences in `todo` tickets and earlier records (not edited here, per convention):

- `.scratch/quint-model/QM23-two-lease-mutant-on-walk.md`:
  - Lines 27, 95, 134, 211–224, 457, 470, 497, 506, 511–513, 540–541, 551, 563–564,
    615–624, 706, 737–738 still describe every mutant as one part
    `pachinko_walk.mutants-1of1` (and count 18/19 mutants); with
    `pachinko_walk mutant-shards=3` landed in T56, mutants split across
    `pachinko_walk.mutants-1of3`, `2of3` and `3of3` (28 patches today, 29 once QM23 adds
    its patch, extending the roster and moving later patches to other shards).
  - Lines 126, 223–224, 263, 500, 738 still treat `QM17` as deferred or as a choice for
    QM23's Stop; QM17 is now `done` inside T56.
- `tickets/T36-diagram-drift-check.md`:
  - Lines 49–50 and 109 count 20 recipes in `pyproject.toml` and propose `diagrams-check`
    as gate 21; gate 21 is `check-quint` (decision 0022) and gate 22 is `test-ci-changes`
    (decision 0028), so a new gate added to `recipes` would be gate 23.
- `tickets/T52-refusals.md`:
  - Line 380 says `quint/mutants/` holds 19 patches (now 28, across 3 mutant shards).
  - Lines 461–462 and 749–751 speak of `just verify-quint` fitting "its CI job" as one job
    rather than `quint-part`'s 26 sharded legs (`22` pass shards, witnesses, `3` mutant
    shards) joined by `quint`.
- `tickets/T67-quint-leg-ceiling.md`:
  - Line 171 says `The mutants-1of1 leg took 977 s on T48's run, against 709 s at the base, and grows` — the single `mutants-1of1` leg is now split into `pachinko_walk.mutants-1of3`, `2of3` and `3of3` (26 legs total).
- `tickets/T68-quint-verify-only-for-quint-work.md`:
  - Written for T56's earlier trigger-list design (`scripts/ci_changes.py`, a trigger pattern
    file with a `local` tag on a subset of CI triggers — lines 20, 125–136, 177–178,
    195–196, 214–216, 245–249, 252, 344–346, 374–375). T56 landed an **exempt list**
    instead: `scripts/quint-exempt-paths.txt`, `scripts/ci_quint_exempt.py`,
    `scripts/tests/test_ci_quint_exempt.py` and `docs/decisions/0028-ci-quint-exempt-paths.md`.
  - T68 must invert its design to match the exempt list: either express the local skip set
    as a local-exempt list proved by test to be a superset of CI's exempt list (so CI runs
    whenever local runs), or keep a narrow local-trigger list proved by test to be disjoint
    from CI's exempt list (`scripts/quint-exempt-paths.txt`). It must also update its file
    references (`scripts/ci_quint_exempt.py`, `scripts/quint-exempt-paths.txt`,
    `scripts/tests/test_ci_quint_exempt.py`, `docs/decisions/0028-ci-quint-exempt-paths.md`)
    and note that `T46` and `T47` (listed at lines 102–103, 228, 393) are now `done`.
- `docs/decisions/0021-project-managed-quint-cli.md`:
  - Line 115 says `The setup action runs sync in every CI job`; under decision 0028,
    `changes`, `quint-part` and `quint` pass `pixi-only: 'true'` and skip `just sync`.

## Open points

- **Part 2's timeout (resolved).** Step 1 inferred from the missing log and step
  timestamps that #89's timeout (`48697478673`, `quint/` tree `bdee4c1`) was a lost runner
  rather than a proof regression. The same `quint/` tree (`bdee4c1`) passed `quint` in
  five later runs, including `48704182110` (head `555c4ed`, merge `8dbc2ef`), and T56's
  base (`quint/` tree `01403f2`) passed `check` with its join in run `49023755298` (head
  `f965553`, merge `6090551`). Stop 1 and Stop 2 kept `pass-shards=22` and
  `timeout-minutes: 30` and split the mutants into `pachinko_walk mutant-shards=3` (QM17)
  inside this ticket.
- **Gating the other jobs.** Whether `rust` (median 185 s), `coverage` (110 s),
  `documents` (99 s), `image` (94 s), `loadgen` (43 s) and `deny` (36 s) get an exempt
  list too, as a follow-up numbered `T74` or `T75` if the maintainer asks, or not at all.
- **Push CI on `quint-spec` (as of 2026-12-12).** `.github/workflows/ci.yml` triggers
  `on.push` only for `main`. While pull request #54 (`quint-spec` into
  `build-python-double`) remains open, a push to `quint-spec` that leaves #54 mergeable still runs CI as a
  `pull_request` event over `quint-spec`'s whole diff (which touches `quint/`). Once pull
  request #54 closes, pushes to `quint-spec` will run no CI at all unless `quint-spec` is
  added to `on.push` (merging `quint-spec` into `main` is a `main` push once, not a fix
  for pushes to `quint-spec`).
- **Running only the affected parts (draft outline if ever reopened, `T74`).** Step 8
  recommends **not** doing per-part or per-property selection: skipping mutants or
  witnesses is projected to save 0 s of wall time whenever a pass leg finishes last (no
  26-leg run exists yet), and per-property selection is unsound over a shared `init`/`step`
  model. Only if pure `quint/mutants/**`-only pull requests later become frequent should a
  follow-up (`T74`, never `T57`) design a narrow mutants-only CI mode with an explicit
  decision amending 0022's single-tree join rule.
