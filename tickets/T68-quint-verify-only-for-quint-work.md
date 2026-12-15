---
id: T68
title: "Run the Quint verification locally only for Quint work: one recipe decides, and the agent rules and tickets use it (decision 0028 amended)"
status: todo
depends_on: [T56]
parallel_with: []
branch: ticket/t68-quint-verify-only-for-quint-work
estimated_size: M
---

# T68: Run the Quint verification locally only for Quint work: one recipe decides, and the agent rules and tickets use it (decision 0028 amended)

## Context

The maintainer asked on 2026-12-11 that, in local testing and runs, neither the
developer tools nor agents run the Quint verification unless Quint work is actually
being done: "don't run these slow compute-intensive things unless necessary in CI or
locally". T56 makes CI skip the Quint jobs for a pull request that changes nothing they
read. This ticket does the same for local runs and for the instructions agents follow,
from the same pattern file, so that local runs and CI agree. Every fact below was read
on 2026-12-11 at `a6101ef` (T48's branch, after it merged `origin/quint-spec` at
`2df967e`) unless it names another commit.

### The tooling already keeps the slow checks out

- `just check` runs the recipes in `pyproject.toml`'s `[tool.biscuit-games-tooling]`
  list (`pyproject.toml:53-75`). That list holds `check-quint` (`pyproject.toml:74`), and
  neither `verify-quint`, `verify-quint-part` nor any `quint verify`.
- `check-quint` is a typecheck and runs no `verify` (`Justfile:518-524`,
  `scripts/check-quint.sh:1-4`). Measured on 2026-12-11 at `4192adb`, on a Mac with no
  other Apalache running (`pgrep -x java` exited 1), `just check-quint` took 2.90 s
  real.
- The `verify-quint` comment says "Slow, so not a gate in `just check`"
  (`Justfile:536`). `docs/reference/quality-gates.md:104-106` and `:159` list it, with
  `verify-quint-part` and `verify-quint-join`, among the recipes `just check` does not
  run.
- No hook in `.pre-commit-config.yaml` runs Quint. Its hook entries are `just fmt-check`,
  `just toml-check`, `just deps-unused`, the validators, `bg-run-allium check` and
  `analyse`, the generic file checks, markdownlint, typos, lychee, shellcheck and the
  shell fences, actionlint and ripsecrets (`.pre-commit-config.yaml:23-193`). The page
  says so: "gate 21 is no hook" (`docs/reference/quality-gates.md:97`).
- No other recipe, script or workflow calls `verify` outside the Quint jobs. A search of
  `Justfile`, `scripts/`, `double/` and `.github/` for `just quint`, `quint run`,
  `quint test` and `quint-traces` finds the Quint scripts' own calls and otherwise
  comments: `just quint typecheck` in `scripts/check-quint.sh:71` (gate 21, no
  `verify`), and `just quint` at `scripts/verify-quint.sh:340` (`typecheck` and `parse`)
  and `just quint verify` at `:599`, which only the `verify-quint`, `verify-quint-part`
  and `verify-quint-join` recipes reach (`Justfile:540-563`). The comments are
  `Justfile:623`, `scripts/initialize.sh:47`, `scripts/install-apalache.sh:307` and
  `scripts/verify-quint.sh:24`, `:136` and `:334`. CI runs `verify-quint-part` in
  `quint-part` and `verify-quint-join` in `quint` alone
  (`.github/workflows/ci.yml:192-267`). `documents` and `release.yml` run `check-quint`
  alone.

So no tool runs the slow check by itself. The waste comes from the rules that tell
agents and contributors to run it.

### What the slow check costs

Recent quoted runs of the whole `just verify-quint` took 4397 s
(`tickets/T48-bound-rank-to-signed-64-bit.md`, "Manager gates at `23c0935`"), 2840 s
(`tickets/T55-land-clock-model.md:1938`), 2412 s
(`tickets/T56-ci-run-what-changed.md:34-35`) and 1519 s
(`tickets/T49-pocket-position-when-active.md:436`). That is 25 to 73 minutes of one
machine, run once per green quote.

### The rules that make agents run it

Each of these says "run `just verify-quint`" on a trigger that is broader than Quint
work, or that has no defined end:

- **`AGENTS.md:59`** (the `docs/specs/` block): a change to `docs/specs/pachinko.allium`
  that touches a modelled rule updates the model, "and that change, like any change to
  the model, runs `just check-quint` and `just verify-quint`". It sits in the block for
  `docs/specs/`, so a model-only change (a mutant, `quint/verify.txt`) has no block that
  names it.
- **`.agents/skills/spec-change/SKILL.md:17`** (step 8): the same rule, then "Run both
  after any change to the model too."
- **`docs/how-to/work-with-the-specs.md:36-41`** (step 6) and **`:53`**: "Run
  `just verify-quint` after every change to `quint/pachinko.qnt`, `quint/verify.txt` or
  a mutant." A comment-only edit counts.
- **`docs/decisions/0022-quint-model-of-the-queue.md:93-96`**: "A specification change
  carries the model", stated as a rule, with `AGENTS.md` and the skill named as where it
  is stated.
- **`tickets/CONVENTIONS.md` §11** (`:754-776`): "Definition of done" requires each
  verification command to run with its output quoted, and "Quoted evidence names its
  commit" makes a quote stale after "a rebase, a merge of `main` or a §14 fix round".
  A ticket whose Verification block holds `just verify-quint` therefore reruns the whole
  verification after every fix round and every base merge, even when nothing the model
  checker reads has moved.
- **Ticket Verification blocks.** Each ticket writes its own trigger:
  - `tickets/T60-record-names-and-put-route.md:601` runs `just verify-quint` without a
    condition;
  - `tickets/T52-refusals.md:1039-1050` runs it whenever `quint/pachinko.qnt` exists and
    the recipe is listed;
  - `tickets/T67-quint-leg-ceiling.md:120` and `:139` run it "if `quint/` or the Quint
    scripts changed", a condition nobody defines;
  - `tickets/T48-bound-rank-to-signed-64-bit.md` ("Manager gates at `4192adb`") reasons
    by hand that "`4192adb` changes no file under `quint/`, so the `just verify-quint`
    run at `23c0935` stands for it".

  - `tickets/T46-no-claim-without-records.md:434`, `tickets/T47-start-rule-and-config-bounds.md:484`
    and `tickets/T39-decide-q2-q6.md:309` run it "if the recipe exists". T46 and T47 are
    `todo` with branches of their own, and T39 is `deferred`.

  These tickets write five different rules, and only T48's names a commit.
- **Agent briefs**, which copy these rules. Briefs are not in the tree. They follow the
  rules above, and this ticket fixes those rules.

### What the model checker reads, and what it does not

- `scripts/verify-quint.sh` reads the model (`:1119`), the bounds (`:1139`), its own
  text and its helper (`:212-213`), and the patches under `<dir>/mutants/` (`:786-798`).
  Each receipt records the `model`, `bounds`, `runner` and `helper` digests (`:63-64`,
  `:1241`). The `quint` recipe runs the pinned CLI, the Apalache and evaluator that
  `tools/quint/` pins, and pixi's Java (`Justfile:626-629`).
- Neither `scripts/verify-quint.sh` nor `scripts/verify-quint-model.py` reads
  `docs/specs/` or anything under `docs/`: a search of both for `docs/` and `allium`
  finds nothing. A run after a specification-only change checks the model the change
  left alone. It cannot see drift between the Allium and the model, so it adds nothing
  there.

### T56, and why its classifier is not enough here

- T56 computes the change set in the repository, through a `just` recipe, never a
  third-party action (`tickets/T56-ci-run-what-changed.md:165-167`). Its recipe is
  `just ci-changes <event> <base> <head> [patterns]`, from commit to commit, printing
  `quint=true` or `quint=false` and `true` on any doubt (`:316-332`). The patterns live
  in one file.
- Its rule for the set is CI's: "in the trigger set when a change to it can alter a
  Quint job's result while every unconditional gate job stays green" (`:95-100`). Its
  Stop 2 recommends keeping `docs/specs/**` out of the set (`:268-270`), and putting the
  whole `Justfile`, `pyproject.toml` and `pixi.lock` in it (`:271-274`). `ci.yml`, the
  setup action and the classifier are among the inputs it traced (`:89-93`), though by
  that rule a path only the setup action reads is out; its Stop 2 rules the set, and
  step 0 here reads what it ruled.
- Used locally, that set is too broad. Any ticket that adds a recipe, bumps a lock or
  edits `ci.yml`, T56 and this ticket included, would read as needing 25 to 73 minutes
  of local verification, which CI then runs anyway. And a commit-to-commit diff misses
  what a local run must see: the staged, unstaged and untracked files.
- Pushing needs explicit authorisation for each action (`AGENTS.md:39`). An agent cannot
  get CI's verdict on a model change by itself, so for real Quint work the local run is
  the only feedback it has before it asks to push.

### Risks (`CONVENTIONS.md` §13)

- **A local set that misses a path.** A change to something the model checker reads
  goes unverified locally. CI catches it only if T56's trace put that path in CI's set,
  and only if the pull request runs CI. The subset test proves that CI flags everything
  the local set flags. It cannot prove that either set is complete. Only the trace in
  step 1, and T56's own trace, can do that.
- **A verdict that fails open.** A missing base, a failed `git` call, a shallow clone,
  an unreadable pattern file or an empty diff that reads as "nothing changed" would skip
  verification that was owed. Every doubt prints `true`.
- **A rule that regresses.** The next ticket written by hand puts a blanket `just
  verify-quint` back. Stop 1 rules on a mechanical guard.
- **A quote that stands for a tree it never ran on.** §11 allows a run quoted "at `C`
  with uncommitted changes" (`tickets/T49-pocket-position-when-active.md:432` is one).
  That run verified a model that is not `C`'s, yet `just quint-needed C` can print
  `false` later. A run stands only if `just quint-needed HEAD`, quoted beside it, printed
  `false` when it ran. It also stands only while `C` is an ancestor of the later `HEAD`:
  on a rebased or sibling tree the merge base predates `C`, so `just quint-needed C` can
  print `false` for a model `C` never verified.
- **The specification moves while the model does not.** No path pattern can tell
  whether a change to `docs/specs/pachinko.allium` touched a modelled rule. That rule
  stays a reviewer's judgement, as `AGENTS.md:59` has it today, and this ticket must not
  claim otherwise.
- **Other lanes' tickets.** The open tickets whose Verification blocks change belong to
  other lanes. One that is in flight in its own worktree is handed back, not edited.

## Goal

- One repository-owned recipe, such as `just quint-needed <since>`, says whether the
  current change, including uncommitted and untracked files, needs the Quint
  verification. It prints exactly `verify-quint=true` or `verify-quint=false` on stdout
  and one reason line on stderr. It prints `true` on any doubt.
- The paths it matches are a tagged subset of T56's trigger set, in T56's one pattern
  file. A test proves the local set is a subset of CI's.
- `AGENTS.md`, the `spec-change` skill, the handbook, decision 0022 (and 0028),
  `tickets/CONVENTIONS.md` §11 and every open ticket's Verification block call that
  recipe instead of running `just verify-quint` on a trigger of their own.
- A quoted green run at commit `C` stands for a later tree when `C` is an ancestor of
  that tree's `HEAD` and two verdicts are quoted. `just quint-needed HEAD` printed
  `false` beside the run, so nothing the checker reads was uncommitted.
  `just quint-needed C` prints `false` on the later tree. A fix round or a base merge
  that touches nothing the checker reads then reruns nothing. A rebase or a switch that
  drops `C` from the history reruns.
- A change that is not Quint work, this ticket's own among them, runs no
  `verify-quint`, locally or in its Verification block.

## Non-goals

- No change to `just check`'s recipe list beyond the test recipe the classifier's tests
  already have from T56. `check-quint` stays in `just check`: it took 2.90 s.
- No change to CI's trigger set, the `changes` job, `check`'s skip rule or anything
  else T56 rules on, beyond adding the local tag to the pattern file. No change to the
  per-leg ceiling, the shard count or the cut, which belong to T67.
- No change to the model, the bounds, the mutants, `scripts/verify-quint.sh` or
  `scripts/verify-quint-model.py`.
- No semantic diff of the Allium or of Quint: the verdict is by path alone. Whether a
  specification change touched a modelled rule stays the author's and the reviewer's
  call.
- No change to what `just initialize` installs. It still installs Apalache and the
  evaluator for everyone (`scripts/initialize.sh:47-57`), an Open point.
- No edit to a `done` ticket. Their quoted evidence stays as written.

## Files touched

The builder confirms each path in step 0 against what T56 merged, and hands back any path
this list lacks.

| Path | Owner | Change |
| --- | --- | --- |
| T56's change-set script (`scripts/ci_changes.py` or the name T56 settled) | shared, own lines | A local mode: the change set from the merge base of `<since>` and `HEAD` to the working tree, plus untracked files, matched against the patterns tagged local |
| T56's pattern file | shared, own lines | A local tag on each pattern Stop 1 rules into the local set |
| T56's test file (`scripts/tests/test_ci_changes.py` or where T56 put it) | shared, own lines | The local mode's tests, and the pin of the local set as a subset of the CI set |
| `Justfile` | shared, own lines | The `quint-needed` recipe and its comment |
| `AGENTS.md` | shared, own lines | The `docs/specs/` block's Quint sentence, and a conditional block for Quint work if Stop 1 rules one |
| `.agents/skills/spec-change/SKILL.md` | shared, own lines | Step 8's body; the frontmatter is frozen |
| `scripts/shell_fences.py` and its tests | shared, own lines, only if Stop 1 rules the guard | The rule that a ticket fence running `just verify-quint` also runs `just quint-needed` |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | Step 6 of "Change behaviour" and the first paragraph of "Verify the Quint model" |
| `docs/how-to/develop-locally.md` | shared, own lines | The `verify-quint` paragraph: when to run it |
| `docs/reference/commands.md` | shared, own lines | The new recipe's row |
| `docs/reference/quality-gates.md` | shared, own lines | "Outside the gate": when the recipes `just check` does not run are owed |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | A dated note on "A specification change carries the model", pointing at 0028 |
| `docs/decisions/0028-*.md` | shared, own lines | A dated section: the local verdict, its set as a subset of CI's, and when a quoted run stands |
| `tickets/CONVENTIONS.md` | shared, own lines | §11: a bullet on the Quint verification in a ticket, and the carve-out in "Quoted evidence names its commit" |
| Each ticket that is not `done` and whose Verification block or steps run `just verify-quint` (at `a6101ef`: `T39` deferred; `T46`, `T47`, `T52`, `T60` and `T67` todo) | other lanes, own lines | The Quint lines, rewritten to the recipe form; handed back instead if the ticket's branch exists (`T46` and `T47` had branches at `a6101ef`) |
| `tickets/README.md` | shared, own lines | T68's Status cell |
| `tickets/T68-quint-verify-only-for-quint-work.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial reviews follow `CONVENTIONS.md` §14, in the harness the builder is not:
Codex with `-m gpt-6.2-sol`, read-only, with `< /dev/null` and `-o`, if the builder is
Claude; Claude with `--model claude-opus-5-5` if the builder is Codex. Confirm the flags
with `--help` on the day. This ticket runs no CI by itself. A push or a pull request is
asked for by name before it starts.

0. **The worktree and the baseline.** After T56 merges, create the branch
   `ticket/t68-quint-verify-only-for-quint-work` and its worktree from
   `origin/quint-spec`, not `main`: `quint-spec` holds the model and the Quint jobs. Run
   `just initialize` (network, authorised by this step). Run `just check` before any
   edit and quote its last line as the baseline. Re-read every Context citation at the
   base and quote any that moved. In particular, read what T56 merged: the script's and
   pattern file's names, the pattern syntax, the trigger set Stop 2 ruled, and where the
   tests live. A ruling that changes this ticket's premise, such as T56 putting
   `docs/specs/**` in the CI set, or T56 leaving out of the CI set a path this ticket's
   step 1 would class as CI-only, is a Stop. Confirm `4192adb` is an ancestor of the
   base for the Verification block, or pick another commit whose child changes a file
   under `quint/`, and say so.
1. **Trace the local set.** Start from T56's ruled trigger set. For each pattern, decide
   whether a change to it can alter the result of a local `just verify-quint` on this
   machine. Read it from the code, not by inference: the recipes `quint`,
   `verify-quint`, `verify-quint-part`, `verify-quint-join`, `install-quint`,
   `install-apalache` and `install-quint-evaluator`; every script they call and every
   file those scripts open; `tools/quint/**`; `quint/**`. Write three lists, each line
   with its evidence:
   - **model inputs**: a change can alter the local result, such as `quint/**`,
     `scripts/verify-quint.sh`, `scripts/verify-quint-model.py`, `tools/quint/**` and the
     install scripts the `quint` recipe checks;
   - **shared infrastructure**: a change can alter the result, but it also changes most
     other work, and CI runs the Quint jobs on it, such as the `Justfile`,
     `pyproject.toml`, `pixi.lock`, `.gitattributes` and `.gitignore`;
   - **CI-only**: a change cannot alter a local result, such as `.github/workflows/ci.yml`,
     `.github/actions/setup/**` and the classifier, its pattern file and its tests.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T68-1, before Stop 1, over
   the three lists with their evidence and the policy options below. The lens: can a
   change that alters what `verify-quint` checks, or how it runs, read as `false`
   locally? Can any failure of the recipe read as `false`?
2. **Stop 1: what counts as Quint work.** Put each question to the maintainer, one row
   per option, the recommendation first:
   - **Local runs at all.**
     - Recommended: a local `just verify-quint` is owed exactly when the recipe prints
       `true`. An agent cannot push without asking, so for real Quint work the local
       run is its only feedback.
     - A local run is never owed, and CI's run on the pull request is the evidence.
     - Keep today's rules.
   - **The local set.**
     - Recommended: model inputs alone. Shared infrastructure and CI-only paths are
       left to CI, which runs the Quint jobs on them under T56.
     - Model inputs and shared infrastructure.
   - **`docs/specs/pachinko.allium`.**
     - Recommended: out, as T56 recommends for CI. The checker reads no file under
       `docs/`, so a run after a specification-only change cannot find drift.
       `AGENTS.md`'s rule that a modelled change carries the model stays, and the model
       change it requires is in the set.
     - In, so that every specification change also runs the model.
     - A third verdict, `verify-quint=judge`, when the specification changed and the
       model did not, telling the author to decide and record why. This makes the
       verdict line three-valued.
   - **Comment-only and whitespace-only edits to the model.** Recommended: in. The
     receipts digest the bytes, so CI reruns on them anyway, and a classifier that
     parses Quint comments is one more parser to trust. The alternative is to let the
     author skip with a stated reason.
   - **When a quoted run stands.** Recommended: a quoted green `just verify-quint` at
     commit `C` stands for a later tree when `C` is an ancestor of that tree's `HEAD`
     and both verdicts print `false`. `just quint-needed HEAD` is quoted beside the
     run, which rules out a run on uncommitted model inputs. `just quint-needed C` is
     quoted on the later tree. The ancestor test matters because the recipe diffs from
     the merge base: on a rebased or sibling tree the merge base predates `C`, and
     `false` there says nothing of what `C` verified. Step 4 names how the ancestor
     test is made (a reuse form of the recipe that prints `true` otherwise, or a
     separate line). If the local set leaves the `Justfile` or the pixi files to CI, a
     change there since `C` can change how the verifier runs and still print `false`:
     say so with this option, or have the reuse check match those paths too. T48's
     hand reasoning then becomes mechanical. The alternative keeps §11 as it is: every
     fix round and base merge reruns.
   - **A mechanical guard against regressions.**
     - Recommended: `scripts/shell_fences.py`, which already parses the `sh` and `bash`
       fences of every ticket that is not `done`, deferred ones included, fails a fence
       that runs the exact recipe `just verify-quint` (not `-part` or `-join`) without
       also running `just quint-needed`. Every such ticket is rewritten in step 5 or
       handed back, so the guard must land with them or exempt the handed-back ones by
       name.
     - A text check over `AGENTS.md` and the skills alone.
     - No guard, with review alone.
   - **A conditional block in `AGENTS.md` for Quint work.** Recommended: a block of its
     own, `<important if="you are changing anything under quint/, the Quint scripts or
     the Quint pins">`, that holds the Quint sentence now in the `docs/specs/` block.
     Then a model-only change has a block that names it. The alternative keeps the
     sentence where it is.
   - **The verdict's spelling.** Recommended: `verify-quint=true` or
     `verify-quint=false`, beside T56's `quint=true` or `quint=false`, so the two
     verdicts cannot be mistaken for each other.

   Quote each ruling in the hand-back notes. A ruling that asks for a change to T56's CI
   set is handed back as a follow-up, not made here.
3. **Decision 0028's amendment.** Add a dated section to `docs/decisions/0028-*.md`
   that rules what Stop 1 ruled: the local verdict, its set as a tagged subset of the
   CI set in the same file, and when a quoted run stands. Add a dated note to decision
   0022's "A specification change carries the model" that points at it. If the
   maintainer prefers a record of its own, ask for its number: at `a6101ef` no record
   past 0027 exists, but 0028 to 0031 are each claimed by a ticket or a lane's
   reservation (0028 by T56, 0029 by T47, 0030 by T60 and T46, 0031 by T48 for T67).
   Register it in `docs/decisions/README.md` and `docs/manifest.yml`.
4. **Implement it, test first (`tdd` skill).** Write the tests red, then make them
   green.
   - **The recipe**, `just quint-needed <since>`. It prints exactly one line on stdout,
     `verify-quint=true` or `verify-quint=false`, and exits 0. It prints `true`:
     - when `<since>` or `HEAD` does not name a commit, or they have no merge base (a
       shallow clone);
     - when the pattern file is missing or unreadable, or has no pattern tagged local;
     - when any `git` call fails or its output cannot be read;
     - when any changed path matches a pattern tagged local.

     It prints `false` only when every read succeeded and no changed path matches. The
     change set is the union of `git diff -z --no-renames --name-only <merge-base>`
     against the working tree (staged and unstaged, deletions included) and
     `git ls-files -z --others --exclude-standard`, each split on NUL. The merge base
     makes a base branch's own new commits drop out, and makes the commit of a quoted
     run diff against itself. It prints one reason line on stderr, such as
     `quint-needed: match quint/pachinko.qnt`, `quint-needed: no match (N paths)` or
     `quint-needed: fallback: <why>`. It reads the worktree's pattern file, because a
     local verdict has no base to defend against.
   - **The tests** cover:
     - each `true` case above, and a `false` case;
     - a staged, an unstaged and an untracked file under `quint/`, each `true`;
     - a deleted file under `quint/mutants/`, and a rename out of `quint/`, each `true`;
     - a change to the `Justfile` alone, and one to `.github/workflows/ci.yml` alone,
       each as Stop 1 ruled;
     - a change to `docs/specs/pachinko.allium` alone, as Stop 1 ruled;
     - a non-ASCII name and a name with a tab under `quint/`;
     - `<since>` the base branch after the base gained a commit under `quint/` that the
       branch lacks: `false`, because the merge base drops it;
     - `<since>` a commit before a merge of the base that brought a change under
       `quint/`: `true`;
     - `<since>` `HEAD` with an uncommitted edit under `quint/`: `true`, which is the
       verdict the quote carve-out reads at run time;
     - reuse: `C` changes `quint/verify.txt`; a sibling of `C` without that change is
       not reused (`true`, or the reuse form refuses), and a descendant of `C` that
       touches nothing the checker reads is reused (`false`);
     - a pin of the local patterns against Stop 1's ruling, and a test that every
       pattern tagged local is also in the CI set.

     They build their own repositories in a temporary directory, as T56's tests do, and
     run in T56's test recipe, in `just check` and in CI's `documents` job.
   - **The guard**, if Stop 1 ruled one, with a passing and a failing fixture of its
     own.
   - Run T56's test recipe, `just lint` and `just check`.
5. **The rules.** Rewrite each trigger Context lists to call the recipe, in the form
   the Verification block below uses:
   - `AGENTS.md`, in the block Stop 1 ruled;
   - the `spec-change` skill's step 8;
   - `docs/how-to/work-with-the-specs.md` and `docs/how-to/develop-locally.md`;
   - `docs/reference/quality-gates.md`'s "Outside the gate" and
     `docs/reference/commands.md`'s new row;
   - `tickets/CONVENTIONS.md` §11, with a bullet "**The Quint verification.**" that
     says when a ticket owes it and how its quote stands for a later commit.

   For each ticket that is not `done` at the base and whose Verification block or steps
   run `just verify-quint` (at `a6101ef`: `T39`, `T46`, `T47`, `T52`, `T60` and `T67`),
   read its `branch:` value and list `git branch -a --list "*<branch>"` after
   `git fetch origin` (network, authorised by this step). This ticket's own branch, run
   through the same command first, is the positive control: it must list. Rewrite the
   ticket's Quint lines if no branch is listed, and hand them back if one is. Change no
   other line of that ticket. Run `just check-agents`,
   `just check-docs` and `just lint`.
6. **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T68-2, before the final
   commit, over the whole diff. The lens: can the recipe print `false` while a change
   that alters what `verify-quint` checks goes unverified, locally or because the local
   set left CI's? Is any rule left that runs `just verify-quint` on a trigger of its own?
   Is every claim in the decision, the handbook and the agent rules true of the code?
7. **Hand-back.** Fetch `origin/quint-spec` and merge it, then rerun `just check` and
   the Verification commands, and requote each one under the resulting commit. Set
   `status: done` here and in `tickets/README.md`, write the hand-back notes, each quoted
   output headed by its commit, and stop with `git status --short` printing nothing.
   Pushing is separately authorised: stop and ask.

## Acceptance criteria

- The recipe's tests pass, and each case step 4 lists has a test.
- In this worktree:
  - `just quint-needed HEAD` on the clean committed tree prints `verify-quint=false`
    with a no-match reason;
  - `just quint-needed 4192adb` (or the commit step 0 chose) prints
    `verify-quint=true` with a match under `quint/`;
  - a commit that does not exist prints `verify-quint=true` with a fallback reason;
  - `just quint-needed origin/quint-spec` on this ticket's final tree prints
    `verify-quint=false`, unless Stop 1 put a path this ticket touches in the local
    set. No `just verify-quint` ran for this ticket.
- The hand-back quotes the search for the exact recipe `just verify-quint` (not `-part`
  or `-join`) over `AGENTS.md`, `.agents/skills`, `tickets/CONVENTIONS.md` and
  `docs/how-to`, and classifies every hit. A hit is either descriptive (what the recipe
  does or needs) or a rule that runs it only after `just quint-needed` prints `true`. No
  hit is a rule with a trigger of its own.
- Every open ticket Context names has its Verification block rewritten or handed back.
- Decision 0028 (or the record Stop 1 chose) and decision 0022 say what the code does.
- Stop 1's rulings are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). The
`HEAD` line is the negative case, and the `4192adb` line is its positive control: same
recipe, a `match` reason, not a fallback. Each recipe line merges stderr, so the reason
line is quoted beside the verdict. Rename the recipes if step 4 named them otherwise,
and say so in the hand-back. This ticket owes no `just verify-quint` unless its own
`quint-needed` line below prints `true`.

```bash
set -o pipefail
just test-ci-changes; echo "exit $?"
# clean committed tree: prints verify-quint=false and a no-match reason (exit 0)
just quint-needed HEAD 2>&1; echo "exit $?"
# positive control: prints verify-quint=true and a match under quint/ (exit 0)
just quint-needed 4192adb 2>&1; echo "exit $?"
# a commit that does not exist: prints verify-quint=true and a fallback (exit 0)
just quint-needed 0000000000000000000000000000000000000000 2>&1; echo "exit $?"
# this ticket's own change: prints verify-quint=false (exit 0), or true if Stop 1 put
# the Justfile in the local set
just quint-needed origin/quint-spec 2>&1; echo "exit $?"
# If the line above printed verify-quint=true:
# just verify-quint; echo "exit $?"
# every hit is classified in the hand-back: descriptive, or a rule that names quint-needed
rg -n 'just verify-quint([^-]|$)' AGENTS.md .agents/skills tickets/CONVENTIONS.md docs/how-to; echo "exit $?"
just check-agents; echo "exit $?"
just check-docs; echo "exit $?"
just lint; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

### Baseline (step 0)

### The local set (step 1)

### Stop 1's rulings (step 2)

### Decision (step 3)

### Red tests, then green (step 4)

### The rules (step 5)

### Adversarial reviews (T68-1, T68-2)

### Verification output (step 7)

### Handed back

## Open points

- **The order against T56.** This ticket starts from what T56 merged, so that one
  pattern file carries both sets. If the maintainer wants the local half first, this
  ticket creates the pattern file and the classifier with the local tag, and T56
  starts from it instead. Either way there is one file.
- **`just initialize` installs Apalache and the evaluator for everyone.** That is
  network time and disk, not compute, and it is out of scope here. Whether a worktree
  that does no Quint work should skip those installs is a follow-up, numbered when the
  maintainer asks for it.
- **Running only the affected parts locally.** T56's step 8 assesses this for CI. If it
  finds a safe cut, the same cut could narrow a local run. Not here.
- **T67 runs beside this.** Both start from T56, and both add a dated note to decision
  0022. Whichever merges second merges the first and keeps both notes.
