---
title: "Decision 0028: Skip CI's Quint jobs only when every changed path is exempt"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_ci_quint_exempt]
requires: []
---

# Decision 0028: Skip CI's Quint jobs only when every changed path is exempt

> **Status: accepted (ruled 2026-12-12 under `tickets/T56-ci-run-what-changed.md`, Stop 1
> and Stop 2).** Amends [decision 0022](0022-quint-model-of-the-queue.md)'s CI paragraph
> and reverses QM18's non-goal against conditional Quint jobs on pull requests.
>
> **Amended 2026-12-15 (`tickets/T68-quint-verify-only-for-quint-work.md`, Stop 0 and
> Stop 1):** adds local classification (`just quint-needed`), direct-comparison reuse of a
> quoted `just verify-quint` run and the `scripts/shell_fences.py` guard. See
> [Amendment of 2026-12-15: local Quint verification](#amendment-of-2026-12-15-local-quint-verification).

**Note, 2026-12-26 (amended by [decision 0037](0037-one-crate-one-queue.md)).** The rule
stands. `src/**` took the place of `crates/**`, `fuzz/**` and `tests/**` on the exempt list.
`proptest-regressions/**` joined it: a failing property test writes its seed there, only
`cargo` reads the seed back, and no Quint job runs `cargo test`. `just test-ci-changes`,
gate 22 below, is now gate 17.

## Context

CI verifies the Quint model across the `quint-part` matrix (26 legs at this ruling: 22 pass
shards, the witnesses and 3 mutant shards, after T56 landed QM17's) joined by `quint`
([decision 0022](0022-quint-model-of-the-queue.md)). Over the 30 CI runs sampled in T56
step 1, on successful `pull_request` runs the slowest `quint-part` leg took 808 to 1119 s
(across the 12-leg and 24-leg matrices; on the 24-leg matrix the 22 pass shards took up
to 903 s and the unsharded mutants leg took up to 1028 s before splitting into 3 shards).
By contrast, every other gate job finished far sooner: `rust` had a median of 185 s
(142 to 258 s), `coverage` 110 s, `documents` 99 s, `image` 94 s, `loadgen` 43 s, `quint`
41 s and `deny` 36 s.

Under QM18's non-goal ("no path filter on the jobs"), every pull request — even one that
edited only Rust code, tests, a ticket or a handbook page — waited 12 to 18 minutes on
Apalache runners whose result did not depend on its changed files.

Two base-branch facts were verified at T56's base rather than assumed:

- **The base model is verified green.** The model that pull request #89 (`0cfb2db`,
  `quint/` tree `bdee4c1`) left without a green `quint` job passed `quint` in run
  `48704182110` (head `555c4ed`, merge `8dbc2ef`, same `quint/` tree `bdee4c1`, with an
  empty diff from `e92e934` to `6778e9b` over `quint/`, `scripts/`, `tools/`, `Justfile`,
  `.github/`, `pixi.lock` and `pyproject.toml`). The base this change merges into,
  `5d4b9fb`, has `quint/` tree `0bf44a2`, which passed `check` with its join in run
  `49025380247` (head `5732a76`, merge `3b9deab`, with an empty diff from `5732a76` to
  `5d4b9fb` over the same paths).
  The lost runner on #89 (`48697478673`) is an inference from its missing log and step
  timestamps rather than a direct observation.
- **Pushes to `quint-spec` while pull request #54 is open (as of 2026-12-12).**
  `.github/workflows/ci.yml` triggers `on.push` only for `main`, not `quint-spec`.
  However, while pull request #54 (`quint-spec` into `build-python-double`) remains open,
  a push to `quint-spec` runs CI as that pull request's `synchronize` event, over
  `quint-spec`'s whole diff against `build-python-double`, which touches `quint/` and
  therefore runs the Quint jobs. A push that leaves #54 in conflict runs none. Once pull request #54 closes, pushes to `quint-spec` will run no CI at all unless
  `quint-spec` is added to `on.push` (merging `quint-spec` into `main` is a `main` push
  once, not a fix for pushes to `quint-spec`).

## Decision

**Exempt list, not a trigger list.** Pull requests skip `quint-part` and `quint` cleanly
(with `check` green) only when every changed path is listed as exempt in
`scripts/quint-exempt-paths.txt` (12 exempt directories by whole path components `dir/**`
and 19 exact root files). Any path not listed — including any new top-level file or
directory, `scripts/.gitattributes`, a tracked `.quint`, `.apalache.json`, `.config/**`,
`.github/**`, `quint/**`, `scripts/**`, `tools/**`, `Justfile`, `pyproject.toml`,
`pixi.lock`, `.gitignore`, `.gitattributes`, `.editorconfig`, `rust-toolchain.toml`,
`.pre-commit-config.yaml`, `.pre-commit-fix.yaml`, `tools.txt` and `tools-source.txt` —
is non-exempt and runs the Quint jobs.

Why an exempt list rather than a trigger list: a trigger list fails open whenever an
unanticipated path begins affecting a Quint job (for example a root `.apalache.json`, a
tracked `.quint` directory, or `scripts/.gitattributes` altering checkout line endings).
An exempt list fails closed on every unknown path while producing the same skip set on
recent history as the broad directory-based trigger list (17 of the 30 first-parent merges
on `quint-spec` ending at `5d4b9fb` run Quint under either rule; step 3's narrow
named-file trigger list ran Quint on 15 of the 30). `docs/specs/**` is exempt alongside
the rest of `docs/`: neither `scripts/verify-quint.sh` nor `scripts/verify-quint-model.py`
reads `docs/specs/`, and keeping `quint/pachinko.qnt` aligned with
`docs/specs/pachinko.allium` remains an authoring and review rule (`AGENTS.md`), with
`documents` still running `check-specs`, `analyse-specs` and `check-quint`
unconditionally.

**The classifier, the recipe and `changes`.**

- `scripts/quint-exempt-paths.txt` lists one exempt entry per line, split on LF (`\n`)
  only (`#` comments and blank lines allowed), each either an exact repository-relative
  path or `dir/**` matching by whole leading path components. Any control character or
  other line separator anywhere in the file (comments included, such as CR, TAB, VT, FF,
  NEL, U+2028 or U+2029), any other entry syntax (such as bare `**`, `*`, `?`, `[...]`,
  `..`, leading or trailing `/`, leading or trailing whitespace), an unreadable file or an
  empty list falls back to `quint=true`.
- `just ci-changes <event> <base> <head> [list]` runs `scripts/ci_quint_exempt.py`
  (standard library only, `python -B`). It prints strictly `quint=true` or `quint=false`
  on stdout, prints strictly one reason line on stderr with line separators escaped
  centrally (`ci-changes: not exempt <path>`, `ci-changes: all <N> paths exempt`, or
  `ci-changes: fallback: <why>`), and exits 0. It prints `quint=false` only when `<event>`
  is `pull_request`, both commits resolve, the exempt list is valid and non-empty,
  `git diff -z --no-renames --ignore-submodules=none --name-only <base> <head>` succeeds
  with at least one changed path (an empty diff falls back to `quint=true`), and every
  changed path is exempt.
- `just test-ci-changes` runs `python -B -m unittest scripts/tests/test_ci_quint_exempt.py`
  (explicit file, no discovery), covering every fallback and non-exempt case plus an exact
  pin of `scripts/quint-exempt-paths.txt` and a depth-2 shallow merge clone. It is gate 22
  in `just check` and runs unconditionally in CI's `documents` job.
- CI's `changes` job checks out at `fetch-depth: 2` and runs `.github/actions/setup` with
  `pixi-only: 'true'`. On `pull_request`, it requires `git rev-parse HEAD` to equal
  `GITHUB_SHA` and `HEAD` to have exactly two parents, else publishes `quint=true` with a
  fallback reason. Otherwise it adds a detached git worktree of `HEAD^1` under
  `$RUNNER_TEMP` and runs `HEAD^1`'s own `just ci-changes`, `scripts/ci_quint_exempt.py`
  and `scripts/quint-exempt-paths.txt` through
  `just --justfile "$wt/Justfile" --working-directory "$wt"` (so no `JUST_*` environment
  variable picks another `Justfile`) on `HEAD^1` and `HEAD` (falling back to `quint=true`
  if `HEAD^1` lacks the `Justfile`, recipe or script), then removes the worktree. For any
  event other than `pull_request`, it runs `just ci-changes` in the checkout, publishing
  `quint=true`. Before writing `$GITHUB_OUTPUT`, it requires exit 0 and compares the
  output file's exact bytes against `quint=true\n` or `quint=false\n` with `cmp`, failing
  the job otherwise, and ends with `just check-clean`.

**Retargeted pull requests (`edited`).** `.github/workflows/ci.yml` sets
`on.pull_request.types: [opened, synchronize, reopened, edited]`, so a change of base
branch starts a run. That run cannot be trusted with a verdict on the new base, because
GitHub may hand it the merge commit from before the change. On 2026-12-13 it did so in one
of two trials: in run `49080264677` a pull request moved to `quint-spec` was still tested as
merge `039a828` into its old base and read as exempt, while run `49100566173` was given the
new merge, `06bcecc`. So the first step of `changes` fails whenever the event carries a base
change, whichever merge the run has, which turns `check` red. A push, or closing and
reopening the pull request, starts a run on the new merge. Running the failed run again does
not, since it keeps its event and its commit. Three cases stay open, each needing an unusual
act: a title edit in the seconds before GitHub's next event carries the new merge, a person
running an older green run again, and a pull request whose old base still has a workflow
without this step.

**Pixi-only setup.** `.github/actions/setup/action.yml` gains a string input `pixi-only`
(default `'false'`), guarding every step after `prefix-dev/setup-pixi` — `install-toolchain`,
`Swatinem/rust-cache`, `.tools` cache, `install-tools`, `just sync`, `PREK_HOME`, `prek`
cache and `install-hooks`. `changes`, `quint-part` and `quint` pass `pixi-only: 'true'`,
since reading their recipes and scripts proves none needs Rust, `.tools` or `prek`. That
removes Cargo manifests, hook configs and `lychee.toml`/`README.md` from those jobs' setup
inputs and keeps `changes` fast on the critical path.

**`quint-part`, `quint` and `check` (reversing QM18's non-goal).** `quint-part`
(`needs: [changes]`) and `quint` (`needs: [changes, quint-part]`) carry
an `if:` on the expression
`!(github.event_name == 'pull_request' && needs.changes.outputs.quint == 'false')`.
Because neither calls `always()` or `failure()`, GitHub Actions keeps its implicit
`success()` check over `needs`, so a failed, cancelled or skipped `changes` or
`quint-part` still skips downstream jobs and fails `check`. `check` adds `changes` to
`needs` and fails unless every unconditional gate job (`changes`, `rust`, `coverage`,
`deny`, `documents`, `image`, `loadgen`) has `result == 'success'` and either both
`quint-part` and `quint` have `result == 'success'` or `github.event_name == 'pull_request'`,
`needs.changes.outputs.quint == 'false'`, and both `quint-part` and `quint` are `skipped`.
Any future gate job must both join `check`'s `needs` and add its own `!= 'success'` line
to `check`'s expression (`tickets/CONVENTIONS.md` §10).

**Maintenance rule.** A path joins `scripts/quint-exempt-paths.txt` only with evidence
from reading the workflow, setup action, `Justfile` and scripts that neither `changes`,
`quint-part`, `quint` nor their `pixi-only` setup reads it in a way that can change the
job's result (`just check-clean` opens every tracked file, so "reads it" without that qualification would hold for no tracked file), together with an
update to the exact-pin test in `scripts/tests/test_ci_quint_exempt.py`. Conversely, any
change that makes `changes`, `quint-part`, `quint` or their `pixi-only` setup read an
exempt path in a way that can change the job's result removes that path from
`scripts/quint-exempt-paths.txt` (and updates the pin test) in the same change. Because
`.github/workflows/ci.yml` calls the base commit's `ci-changes` recipe, any change to
`ci-changes`'s arguments must keep the old call working until that change has merged.

## Consequences

- **Guards against mistakes, not a hostile pull request.** A pull request that edits
  `.github/workflows/ci.yml` runs its own workflow definition on GitHub Actions and can
  rewrite `changes`, `quint-part`, `quint` or `check` directly. Running the classifier
  from `HEAD^1` prevents an accidental edit to the exempt list or classifier script from
  silently skipping Quint on the same pull request, not a hostile contributor; GitHub's
  workflow-approval and repository-permission controls remain the security boundary.
- **A green `check` on an exempt pull request says nothing about the model or its base.**
  It proves only that the unconditional gate jobs passed (including `just check-quint`
  typechecking and `just test-ci-changes` in `documents`) and that every changed path was
  exempt. It does not re-verify the Quint model and does not prove that the base branch's
  model is green.
- **A green `check` is about the merge it tested.** When the base branch moves on, GitHub
  starts no new run, and `main`'s protection does not require a branch to be up to date
  ([Quality gates](../reference/quality-gates.md#on-main)). A verdict of "exempt" can
  therefore be old: a base that has since moved a file into `quint/` can make the same pull
  request change a Quint input. That was already true of every other gate job. Merging the
  base into the branch, or requiring branches to be up to date, gives a fresh verdict.
- **Exempt pull requests finish in a few minutes instead of waiting on Apalache.** On
  `push` to `main` and `workflow_dispatch`, and on any pull request touching a non-exempt
  path, every `quint-part` leg and `quint` still run in full.
- **`changes` sits on the critical path of non-exempt runs.** Every run that does run
  Quint waits for `changes`'s checkout, `pixi-only` setup, worktree diff and `check-clean`
  before `quint-part` starts.
- **New gate jobs have two lines to update in `check`.** Naming each unconditional job in
  `check`'s `if:` expression prevents a `needs.*.result` wildcard from masking a
  non-exempt skip, at the cost of requiring a new gate job to update both `needs` and the
  `if:` expression.
- **`edited` re-runs CI on pull-request title or body edits.** On exempt pull requests
  those runs still skip Quint.
- **A retargeted pull request is red until it is pushed to, or closed and reopened.**

## What would reopen this

- A Quint job or its `pixi-only` setup reading an exempt path in a way that can change the
  job's result without that path being removed from `scripts/quint-exempt-paths.txt` in
  the same change.
- `changes`'s `pixi-only` setup adding enough wall time to non-exempt runs to outweigh the
  savings on exempt pull requests.
- A maintainer decision to gate the remaining CI jobs (`rust`, `coverage`, `deny`,
  `documents`, `image`, `loadgen`) or to run only subsets of the Quint matrix.

## Amendment of 2026-12-15: local Quint verification

> **Ruled 2026-12-15 under `tickets/T68-quint-verify-only-for-quint-work.md` (Stop 0 and
> Stop 1).** Amends [decision 0022](0022-quint-model-of-the-queue.md)'s "A specification
> change carries the model" rule for local runs without changing `scripts/quint-exempt-paths.txt`,
> `scripts/ci_quint_exempt.py`, `just ci-changes`, or CI's `changes`, `quint-part`, `quint`
> and `check` jobs.

**When a local `just verify-quint` run is owed.** A local `just verify-quint` is owed
exactly when `just quint-needed` prints `verify-quint=true`, and not owed when it prints
`verify-quint=false`. Comment-only and whitespace-only edits under `quint/` remain in
`[run-local]` (`verify-quint=true`): verification receipts digest raw bytes, CI reruns on
them anyway, and path-only classification adds no Quint parser to trust.

**Three classes across two files, fail-closed on unclassified paths.**

- **Class 1 (`ci-exempt`):** read verbatim from untouched `scripts/quint-exempt-paths.txt`.
  A change covered by these paths alone (`docs/specs/**` included) owes no local run, and CI
  skips its Quint jobs on the pull request when `changes` classifies it with the base
  commit's list; a push to `main` still runs them.
- **Class 2 (`[defer-to-ci]`)** and **Class 3 (`[run-local]`):** held in
  `scripts/quint-local-paths.txt` under the same strict LF-only, no-control-character,
  exact-or-`dir/**` grammar as `scripts/quint-exempt-paths.txt`.
  - `[run-local]` holds the eight model-input entries: `quint/**`,
    `scripts/check-apalache-pin.sh`, `scripts/check-quint-evaluator-pin.sh`,
    `scripts/install-apalache.sh`, `scripts/install-quint-evaluator.sh`,
    `scripts/verify-quint-model.py`, `scripts/verify-quint.sh` and `tools/quint/**`.
  - `[defer-to-ci]` holds CI-only and non-verifier paths plus all seven shared-infrastructure
    files (`Justfile`, `pyproject.toml`, `pixi.lock`, `.gitattributes`, `.gitignore`,
    `tools.txt` and `tools-source.txt`) for both modes.
- **Unclassified paths** (any path no rule in the three classes covers — for example
  `.apalache.json`, a tracked `.quint/**`, `scripts/.gitattributes`, `tools/.gitattributes`
  or a new file under `scripts/` outside `scripts/tests/**`, whereas new files under a
  covered directory such as `scripts/tests/x.py` or `quint/x.qnt` are classified by their
  `dir/**` rule) fail closed to `verify-quint=true` (`unclassified <path>`).
- **Mechanical alignment and pin tests (gate 22).** `just test-ci-changes` runs
  `scripts/tests/test_ci_quint_exempt.py`, `scripts/tests/test_quint_needed.py` and
  `scripts/tests/test_shell_fences.py` explicitly (no discovery). `test_quint_needed.py`
  pins `scripts/quint-local-paths.txt` exactly, proves pairwise whole-path-component
  disjointness across all three classes (so outside error fallbacks, every path that prints
  `verify-quint=true` locally also prints `quint=true` in CI), fails if any tracked file in
  `git ls-files` belongs to none of the three classes, and pins the whole recipe blocks
  (comment directly above header through the next non-indented non-blank line) of both
  `Justfile`'s `verify-quint` (`verify-quint dir="quint":` /
  `@sh scripts/verify-quint.sh --whole "$1"`, because CI runs only `verify-quint-part` and
  `verify-quint-join`) and `quint-needed` (because the unit tests invoke
  `scripts/quint_needed.py` directly).

**Two modes, change set and canonical caller form.**

- `just quint-needed branch <base>` checks that the repository is not shallow, resolves
  `<base>` and `HEAD`, requires `git merge-base --all` to return exactly one commit, and
  diffs from that merge base.
- `just quint-needed tree <commit>` resolves `<commit>` and `HEAD` and compares `<commit>`'s
  tree directly against `HEAD`, the index, working tree and untracked files, with no merge
  base and no ancestry test.
- A missing or unknown mode word prints `verify-quint=true` with a fallback reason.
- Both modes run `python -B scripts/quint_needed.py`, which strips every `GIT_*` variable
  from `os.environ` once at startup (git hooks export `GIT_DIR` and `GIT_INDEX_FILE`), sets
  `GIT_OPTIONAL_LOCKS=0` and `LC_ALL=C` (so imported `ci_quint_exempt` helpers are safe
  unmodified and `git diff` never refreshes or writes `.git/index`), requires running from
  the repository root, and reads strictly four NUL-delimited Git sources:
  1. `git -c diff.renames=false -c diff.autorefreshindex=false diff -z --no-renames --ignore-submodules=none --name-only <ref> HEAD`,
  2. `git -c diff.renames=false -c diff.autorefreshindex=false diff -z --no-renames --ignore-submodules=none --name-only --cached <ref>`,
  3. `git -c diff.renames=false -c diff.autorefreshindex=false diff -z --no-renames --ignore-submodules=none --name-only <ref>`, and
  4. `git ls-files -z --others --exclude-standard`.
- Stdout is strictly `verify-quint=true\n` or `verify-quint=false\n`, stderr is strictly
  one line-separator-escaped reason line, and exit status is 0.
- Every rule and ticket uses ONE canonical one-line conditional so empty output, a crash
  or a non-zero exit never reads as a skip and the exit status quoted is `just verify-quint`'s
  real exit status (replace `origin/main` below with your base branch):

```bash
if v=$(just quint-needed branch origin/main) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
```

(or `tree <commit>` for reuse, with the suffix strictly omitted, `; echo "exit $?"`, or
`; rc=$?; echo "verify-quint: exit $rc"` as literal text). `scripts/shell_fences.py`
enforces this one-line form on every non-comment line running the exact recipe
`just verify-quint` (not `-part`, not `-join`, not inside a single-quoted argument;
double-quoted text such as `log="$(just verify-quint)"` is refused) inside in-scope
`tickets/*.md` `sh` and `bash` fences (`.scratch/` sits outside the hook's
`^tickets/.*\.md$` scope; in-flight `T60` is temporarily exempted by filename until it
updates or marks `status: done`). Note of 2026-12-16: T60 is `done`, and its hand-back removed
that exemption (`tickets/T60-record-names-and-put-route.md`), so no open ticket is exempt.
Note of 2026-12-17 (amended by [decision 0036](0036-work-orders-under-scratch.md)):
`tickets/` moved to `.scratch/tickets/`, so the `shell-fences` hook's `files:` key in
`.pre-commit-config.yaml` now matches `^\.scratch/tickets/.*\.md$` while the other series
under `.scratch/` stay outside it (`scripts/shell_fences.py` checks whatever paths it is
passed), and `tickets/**` was dropped from `scripts/quint-exempt-paths.txt` since
`.scratch/**` already covers `.scratch/tickets/`. Because this decision diffs with
`--no-renames`, a comparison from a pre-move base sees the old `tickets/` paths as
unclassified and `just quint-needed` prints `verify-quint=true`, so T87 owes one local
`just verify-quint` (ruled 2026-12-17, T87 Stop 1, option B); bases after the move are
unaffected, and a recreated top-level `tickets/` is not exempt under this decision's
fail-closed rule.

**When a quoted green run stands.** A quoted green `just verify-quint` run at commit `C`
stands for a later tree (on a descendant, a rebase or a sibling — no ancestry check) when
two verdicts are quoted: `just quint-needed tree HEAD` printed `verify-quint=false` beside
the run at `C` (and no Quint input was edited while `verify-quint` ran), and
`just quint-needed tree <C>` prints `verify-quint=false` on the later tree.

**Accepted limits.**

- Ignored files (including `.DS_Store`, global ignores and `.git/info/exclude`) and
  gitignored tool trees (`tools/quint/node_modules/`, `.quint/`, `.pixi/`, `.tools/`) are
  outside the classifier's view.
- A root `.apalache.json` hidden by an ignore rule, and `~/.tlaplus/apalache.json`, which
  the pinned Apalache also reads, are outside the classifier's view.
- Caller environment overrides `NODE_PATH` and `JUST_JUSTFILE` are outside the classifier's
  view.
- Working-tree byte differences that Git normalises or is configured to ignore (`CRLF`
  line-ending normalisation, `assume-unchanged` / `skip-worktree`) are outside the
  classifier's view.
- Binaries installed into `.tools/bin` from `tools.txt` and `tools-source.txt` sit ahead of
  `/usr/bin` on local `PATH` and are not installed by CI's `pixi-only` Quint jobs, so
  changes to those two files are left to review.
- `verify-quint=false` proves only that this tree's (and `HEAD`'s) `[run-local]` inputs
  match the merge base of `<base>` and `HEAD` (in `branch` mode) or `<commit>` (in `tree`
  mode), not that the merge base or `<base>` was verified green and not that
  `[defer-to-ci]` shared infrastructure is unchanged since that reference (which CI, gate 2
  `just lock-check`, the `Justfile` recipe pin tests and review cover).

**Local maintenance rule.** Adding a tracked file covered by no rule in the three classes
(`scripts/quint-exempt-paths.txt`, `[defer-to-ci]` or `[run-local]` — whereas a new file
under a covered directory such as `scripts/tests/x.py` or `quint/x.qnt` is already
classified), or removing a path from `scripts/quint-exempt-paths.txt` when no rule in
`scripts/quint-local-paths.txt` covers it, drops it into unclassified (`verify-quint=true`)
and fails gate 22's tracked-file completeness test until it is placed in `[run-local]` or
`[defer-to-ci]` in `scripts/quint-local-paths.txt` with an updated exact pin in
`scripts/tests/test_quint_needed.py`.

## Related pages

- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Quality gates](../reference/quality-gates.md)
- [Commands](../reference/commands.md)
- [Configuration](../reference/configuration.md)
