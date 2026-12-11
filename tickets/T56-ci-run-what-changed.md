---
id: T56
title: "CI runs only what a pull request touches: no Quint job for a pull request that changes nothing the Quint jobs read, and a finding on the timed-out part (decision 0028)"
status: todo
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
  `pachinko_walk.mutants-1of1`. It has `fail-fast: false` and `timeout-minutes: 30`,
  "ruled on 2026-12-08, with each finishing under 20". Each leg runs `just install-quint`,
  `just install-apalache`, `just install-quint-evaluator`, `just verify-quint-part` and
  `just check-clean`, then uploads its receipt.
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

- A pull request that changes none of the paths the Quint jobs read runs neither
  `quint-part` nor `quint`, and `check` is green when every other job passes.
- A pull request that changes any of them runs every leg of the matrix and the join, as
  today, and `check` stays red on any failed, cancelled or skipped leg or join.
- A push to `main` and a `workflow_dispatch` always run every gate job.
- Where it is unclear whether a path counts, or whether the change set was read at all,
  the Quint jobs run. When `changes` itself fails or is skipped, the Quint jobs are
  skipped by their `needs`, and `check` is red.
- The timeout of #89's part 2 has a measured finding and a ruling. Running only the parts
  a change affects has an assessment, and a drafted follow-up if it is worth doing.

## Non-goals

- No change to the model, the bounds, the mutants, `scripts/verify-quint.sh`,
  `scripts/verify-quint-model.py` or `quint/verify.txt`, except `quint/verify.txt`'s
  `pass-shards` line if Stop 1 so rules.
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
| `.github/workflows/ci.yml` | shared, own lines | A `changes` job; `needs: changes` and an `if:` on `quint-part` and `quint`; `changes` in `check`'s `needs` and the new skip rule; the classifier's test step in `documents`; the comments on all four; the matrix, only if Stop 1 rules a new shard count |
| `Justfile` | shared, own lines | The recipe that prints the change set's verdict, and the recipe that runs its tests |
| `scripts/ci_changes.py` and its pattern file (names settled in step 6) | new | The change-set script, standard library only, and the trigger set's patterns in one file |
| `scripts/tests/test_ci_changes.py` (location settled in step 6) | new | The script's unit tests |
| `pyproject.toml` | shared, own lines | The test recipe in `just check`'s recipe list |
| `quint/verify.txt`, `docs/reference/configuration.md` | shared, own lines, only if Stop 1 rules a new shard count | The `pass-shards` line, and the page's record of it |
| `docs/decisions/0028-*.md` | new | Decision 0028 |
| `docs/decisions/README.md` | shared, own lines | Decision 0028's row, and "The next decision is 0029." |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | One dated sentence in its CI paragraph, pointing at decision 0028; its shard-count sentence, only if Stop 1 rules a new count |
| `docs/manifest.yml` | shared, own lines | Decision 0028's entry |
| `docs/reference/quality-gates.md` | shared, own lines | The CI section: the `changes` job's row, the Quint jobs' rows, `check`'s row, and the list of recipes `just check` does not run; the "On `main`" section's sentence on what `check` fails on |
| `docs/reference/commands.md` | shared, own lines | The new recipes' rows |
| `tickets/CONVENTIONS.md` | shared, own lines | §10: `check` and the skipped Quint jobs |
| `tickets/README.md` | shared, own lines | T56's Status cell, and a follow-up's row only if the maintainer asks for that ticket |
| `tickets/T57-*.md` | new, only if the maintainer asks for step 8's follow-up as a ticket | The drafted follow-up |
| `tickets/T56-ci-run-what-changed.md` | ticket | `status:` and hand-back notes |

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
5. **Decision 0028.** Write `docs/decisions/0028-*.md` in the form the other records use.
   - It rules that on a pull request the Quint jobs run only when the change set touches
     the trigger set, and that `main`, `workflow_dispatch` and any doubt run everything.
   - It lists the trigger set, or names the one file that holds it.
   - It amends decision 0022's CI paragraph, with a dated sentence in 0022 pointing here.
   - It records the reversal of QM18's non-goal, and states plainly that a green `check`
     on a pull request that ran no Quint job says nothing about the model. At `0cfb2db`
     the base's join never ran.
   - It states the maintenance rule: a change that makes a Quint job read a new path adds
     that path to the trigger set in the same change.
   - Register it in `docs/decisions/README.md` and `docs/manifest.yml`.
6. **Implement it, test first.** Write the tests red, then make them green.
   - **The script and its recipe**, such as
     `just ci-changes <event> <base> <head> [patterns]`, where `patterns` is the pattern
     file and defaults to the worktree's copy. It prints exactly one line on stdout,
     `quint=true` or `quint=false`, and exits 0. It prints `quint=true`:
     - for any event other than `pull_request`;
     - when either commit is missing;
     - when the pattern file is missing or cannot be read;
     - when the diff fails or its output cannot be read;
     - when any changed path matches the trigger set.

     It prints `quint=false` only when the diff succeeded and no changed path matches.
     It reads the change set with `git diff -z --no-renames --name-only <base> <head>`,
     split on NUL, so that a quoted spelling of an unusual name or a rename's lost source
     path cannot miss the set. It prints one reason line on stderr, such as
     `ci-changes: match quint/pachinko.qnt`, `ci-changes: no match (N paths)` or
     `ci-changes: fallback: <why>`, so that a run shows why it said `true`. It takes no
     `${{ }}`; the workflow passes values through `env:`. The patterns live in one file.
   - **The tests** cover:
     - each `true` case above, and a `false` case;
     - a rename into and out of the set, and a deleted file in the set;
     - a non-ASCII name and a name with a tab under `quint/`;
     - a pin of the pattern list against the trigger set Stop 2 ruled, so that a pull
       request that drops a pattern fails its own tests unless it also edits the pin;
     - a merge commit cloned with `--depth 2` over `file://`, in which the base renamed a
       file into `quint/mutants/` and the pull request edited its old path. The verdict
       compares the merge with its first parent and must be `true`.

     They build their own repositories in a temporary directory, because CI's checkout
     is shallow. Whatever Stop 2 rules on their location, they run in CI's unconditional
     `documents` job and in `just check`.
   - **A `changes` job.** It gets `just` as Stop 2 ruled, checks out at
     `fetch-depth: 2`, and passes `HEAD^1` and `HEAD` of the merge checkout to the
     recipe, never `github.event.pull_request.base.sha` or `head.sha`. It prints both
     SHAs to the log. It passes the pattern file from where Stop 2 ruled: under the
     recommended ruling, the base's copy, written by `git show HEAD^1:<file>` to a file
     under `$RUNNER_TEMP`, or a path that does not exist when the base has none.
     Confirm on the day that a `pull_request` checkout is the merge commit with the
     base's tip as its first parent, quoting GitHub's `pull_request` event page or the
     pinned `actions/checkout` README (network, authorised by this step). It checks the
     recipe's exit status and that stdout is exactly `quint=true` or `quint=false`, with
     a shell `case`, before it writes `$GITHUB_OUTPUT`, and fails otherwise. It ends
     with `just check-clean` (`CONVENTIONS.md` §10). Time its setup, which is the risk
     Context names.
   - **The Quint jobs.** `quint-part` and `quint` gain `changes` in `needs` and an `if:`
     that runs them unless the event is `pull_request` and the output is `false`. An
     empty or missing output runs them. Expression comparisons ignore case (as
     `.github/workflows/pages.yml` notes), which is why the job validates its output
     before publishing it. `quint` keeps the implicit `success()`, so a failed or
     cancelled leg still skips it.
   - **`check`** gains `changes` in its `needs`. It stays red on any `failure` or
     `cancelled` in `needs`, `changes` included, and on any `skipped` job except one
     case: on a `pull_request`, `quint-part` or `quint` skipped while `changes` is
     `success` with output `false`. A skipped `changes` is red. The rule stays in `if:`
     expressions, with no `${{ }}` inside a shell line.
   - **The comments in `ci.yml`** that this change makes false, before any CI run: "No
     `if:`" on both Quint jobs, and "fails if any of them failed, was cancelled or was
     skipped" on `check`.
   - Run `just lint` (actionlint), the new test recipe and `just check`.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T56-2, over the
   implementation as Stop 2 ruled it, before step 7's first push. The lens: can any path,
   any event, any output spelling or any failure of `changes` leave `check` green while a
   change the Quint jobs read goes unverified?
7. **Prove it in CI.** Ask for each action separately, by name, before it starts: each
   push, each draft pull request, each `workflow_dispatch`, and each clean-up (closing a
   pull request, deleting a branch). A push to a branch other than `main` starts no CI by
   itself.
   - **The true path.** Push the ticket branch and open its pull request into
     `quint-spec`. `changes` prints `quint=true`, and every leg of the matrix and `quint`
     run. Its reason is a fallback if `quint-spec` holds no pattern file yet, under Stop
     2's recommended ruling, or a `match` on `ci.yml` otherwise.
   - **The false path.** A throwaway draft pull request whose base is this ticket's
     branch, not `quint-spec`, and whose one commit edits one line of a handbook page.
     Against `quint-spec` its diff would include `ci.yml` and read `true`. `changes`
     prints `quint=false`, both Quint jobs are `skipped`, and `check` is green.
   - **A red leg.** On a throwaway branch, run by `gh workflow run ci.yml --ref <branch>`,
     which `changes` reads as `quint=true`: a leg forced to fail in QM18's pattern, such
     as a foreign part `pachinko_walk.pass-11of10` added to the matrix. `quint` is
     skipped and `check` is red.
   - **`changes` fails.** On a throwaway branch, run the same way, `changes` forced to
     fail with `exit 1`. `check` is red.
   - **A skipped `changes`.** On a throwaway branch, run the same way, `changes` given
     `if: false`, so that `changes` and both Quint jobs are skipped and nothing fails.
     `check` is red.
   - **A Quint skip that is not exempt.** A throwaway draft pull request whose base is
     this ticket's branch and whose one commit gives `quint-part` `if: false`. `changes`
     reads the ticket branch's pattern file and prints `quint=true` with a `match` on
     `ci.yml`, so `quint-part` and `quint` are skipped with no failure anywhere.
     `check` is red. With the skipped-`changes` control, these are the only runs in which
     a skip is the sole cause of red, and this one is the only one that shows the
     exemption is narrower than "any skipped Quint job". It is also the CI run that shows
     a `match` reason. The match on `quint/` alone is shown locally, on #89's range.

   Close each throwaway pull request unmerged and delete each throwaway branch. Quote
   each run by its URL and attempt number, with the merge commit it tested (from the
   operands `changes` printed), `changes`'s verdict and reason lines, and each job's
   conclusion. If any leg or `quint` takes 20 minutes or more, or times out, stop and put
   it to the maintainer with step 1's table. Do not rerun it in a loop.
8. **The stretch: run only the parts a change affects.** Assess, with step 1's figures:
   - the mutants leg only when `quint/mutants/**` or the model changes;
   - the witnesses leg separately from the passes;
   - per-property selection. This is likely infeasible, since every property reads the
     whole state machine; say why, or show otherwise.

   Write a finding with a recommendation. If it is worth doing, draft T57 under Open
   points, and write `tickets/T57-*.md` with its row in `tickets/README.md` only if the
   maintainer asks for the ticket. Do not implement it here.
9. **The handbook.**
   - `docs/reference/quality-gates.md`'s CI section, with the `changes` job, the Quint
     jobs' condition and `check`'s rule, and its "On `main`" section's sentence on what
     `check` fails on.
   - `docs/reference/commands.md`'s rows for the new recipes.
   - `tickets/CONVENTIONS.md` §10, on `check` and skipped jobs.

   Run `just check-docs`.
10. **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T56-3, before the final
    commit, over the whole diff and the CI runs of step 7. The lens: can any path leave
    `check` green while a change that affects the Quint jobs goes unverified? Also: is
    every claim in decision 0028 and the handbook true of the code?
11. **Hand-back.** Fetch `origin/quint-spec` and merge it, then rerun `just check` and
    the Verification commands, and requote each one under the resulting commit. If
    `ci.yml`, the setup action, the classifier or its patterns changed after step 7's
    runs, the base merge included, ask for the true-path run again on the final head and
    requote it. Set `status: done` and write the hand-back notes, each quoted output
    headed by its commit, and stop with `git status --short` printing nothing. Pushing
    the final commits to the open pull request is separately authorised: stop and ask.

## Acceptance criteria

- The script's tests pass, and each case step 6 lists has a test.
- Run against this repository's history, the recipe prints:
  - `quint=false` for #86's range, `b35537a` to `ddb3de0` (T54, no Quint path);
  - `quint=true` for #89's range, `947fa52` to `0cfb2db`, which changes `quint/`;
  - `quint=true` for `13d172b^` to `13d172b`, which changes only `ci.yml`;
  - `quint=true` for #86's range under an event other than `pull_request`;
  - `quint=true` for a base that does not exist.
- `ci.yml` matches step 6. `changes` publishes only a validated `quint=true` or
  `quint=false`. `quint-part` and `quint` skip only on a `pull_request` whose output is
  `false`, and `check` is red on every skip except that one.
- The six CI runs of step 7 are quoted by URL and attempt, each with its tested merge
  commit, `changes`'s verdict and reason, and each job's conclusion, and each ended as
  step 7 says.
- Decision 0028 is registered, and 0022, `CONVENTIONS.md` §10 and both reference pages
  say what the code does.
- Stop 1's and Stop 2's rulings are quoted.
- The stretch has a written finding.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). The
history ranges are run in this worktree, which has the full history, never in CI's
shallow checkout. Rename the recipes if step 6 named them otherwise, and say so in the
hand-back. #89's range is the positive control for #86's: it must print `true` with a
`match` reason, not a fallback, with the same recipe and event. Each recipe line merges
stderr, so the reason line is quoted beside the verdict.

```bash
set -o pipefail
just test-ci-changes; echo "exit $?"
# positive control: prints quint=true and a match under quint/ (exit 0)
just ci-changes pull_request 947fa52 0cfb2db 2>&1; echo "exit $?"
# no Quint path: prints quint=false and a no-match reason (exit 0)
just ci-changes pull_request b35537a ddb3de0 2>&1; echo "exit $?"
# ci.yml alone: prints quint=true and a match on ci.yml (exit 0)
just ci-changes pull_request 13d172b^ 13d172b 2>&1; echo "exit $?"
# any other event: prints quint=true and a fallback reason naming the event (exit 0)
just ci-changes push b35537a ddb3de0 2>&1; echo "exit $?"
# a base that does not exist: prints quint=true and a fallback reason (exit 0)
just ci-changes pull_request 0000000000000000000000000000000000000000 ddb3de0 2>&1; echo "exit $?"
just lint; echo "exit $?"
just check-docs; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

### Baseline (step 0)

### The measurements (step 1)

### Stop 1's ruling (step 2)

### The trigger set (step 3)

### Stop 2's ruling (step 4)

### Decision 0028 (step 5)

### Red tests, then green (step 6)

### The CI runs (step 7)

### The stretch (step 8)

### The handbook (step 9)

### Adversarial reviews (T56-1, T56-2, T56-3)

### Verification output (step 11)

### Handed back

## Open points

- **Part 2's timeout.** Stop 1 rules on it. Until then, the model at `0cfb2db` has no
  green `quint` job.
- **Gating the other jobs.** Whether `rust`, `coverage`, `deny`, `documents`, `image`
  and `loadgen` get the same treatment, as a follow-up numbered when the maintainer asks
  for it, or not at all. Step 1's figures inform it.
- **Push CI on `quint-spec`.** Today a pull request's run is the only CI verification
  that branch gets. Whether it should also run on push is the maintainer's call.
- **Running only the affected parts.** Step 8's finding, and T57's draft if it is worth
  doing.
