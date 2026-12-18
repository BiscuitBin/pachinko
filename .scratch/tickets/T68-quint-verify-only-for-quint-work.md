---
id: T68
title: "Run the Quint verification locally only for Quint work: one recipe decides, and the agent rules and tickets use it (decision 0028 amended)"
status: done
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
just quint-needed tree HEAD 2>&1; echo "exit $?"
# positive control: prints verify-quint=true and a match under quint/ (exit 0)
just quint-needed branch 4192adb 2>&1; echo "exit $?"
# a commit that does not exist: prints verify-quint=true and a fallback (exit 0)
just quint-needed branch 0000000000000000000000000000000000000000 2>&1; echo "exit $?"
# this ticket's own change: prints verify-quint=false (exit 0) and skips verify-quint
just quint-needed branch origin/quint-spec 2>&1; echo "exit $?"
if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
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

#### Base commit, sandbox capability and positive controls (`9fd59fc`)

- Branch `ticket/t68-quint-verify-only-for-quint-work` starts at `9fd59fc` (the `quint-spec`
  base after merging T46, T47, T48, T52, T56 and T36; `origin/quint-spec` has since moved
  to `8d88f5c` via PR #106, PR #107 and PR #108).
- **Manager baseline at `9fd59fc` (before any edit):**
  - `just initialize`: exit `0`
  - `just check`: exit `0`, last line `All checks passed and the worktree is unchanged.`
- **Sandbox capability:** `python3` (`Python 3.12.16`), `git` and `rg` are available;
  `just`, `pixi`, `prek`, `shellcheck` and `actionlint` are absent in this sandbox, so
  `just check`, `just lint`, `just check-docs`, `just check-agents` and `just test-ci-changes`
  cannot run through `just` here and are run by the manager.
- **Classifier unit tests at `9fd59fc`:**

```text
$ python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py
......................
----------------------------------------------------------------------
Ran 22 tests in 7.700s

OK
exit 0
```

- **Positive control `4192adb` at `9fd59fc`:** `git merge-base --is-ancestor 4192adb HEAD`
  exited `0`, and `git diff --name-only 4192adb HEAD -- quint/ scripts/verify-quint*`
  lists 23 paths (`quint/pachinko.qnt`, `quint/verify.txt`, 19 patches under
  `quint/mutants/`, `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`).
  `4192adb` stands as the Verification positive control.
- **Open-ticket branch check at `9fd59fc`:** after `git fetch origin`, positive control
  `git branch -a --list "*ticket/t68-quint-verify-only-for-quint-work"` listed both
  `ticket/t68-quint-verify-only-for-quint-work` and
  `remotes/origin/ticket/t68-quint-verify-only-for-quint-work`. Checking every non-`done`
  ticket that names `just verify-quint`:
  - `T46`, `T47` and `T52` are now `status: done`: do not edit.
  - `T60` (`status: todo`, `remotes/origin/ticket/t60-record-names-and-put-route` at
    `9fd59fc`) and `T67` (`status: todo`, `remotes/origin/ticket/t67-quint-leg-ceiling` at
    `9fd59fc`): branches exist, so hand back and do not edit.
  - `T39` (`status: deferred`): `git branch -a --list "*ticket/t39-decide-q2-q6"` printed
    nothing (no local or remote branch).
  - `.scratch/quint-model/` `todo` tickets (`QM06` to `QM13` and `QM23`, plus
    `.scratch/quint-model/README.md`): `QM23` has an active branch
    `remotes/origin/ticket/qm23-two-lease-mutant-on-walk` (at `7cb143e`); `QM06` to `QM13`
    have no branch on `origin`. `QM06` to `QM11` and `QM13` invoke `just verify-quint`
    unconditionally in their Verification fences (and `QM10`, `QM11` and `QM13` also run
    it as a baseline on the untouched worktree); `QM12` cites it only in prose and shared
    rules (not in its Verification fence); `QM23` runs `just verify-quint-part` in its
    Verification fence and cites `just verify-quint` only in shared rules. Put to the
    maintainer at Stop 0.

#### Context facts that moved at `9fd59fc`

Every Context citation in this ticket was re-read at `9fd59fc` (against the `a6101ef`
readings of 2026-12-11):

| Ticket citation | What Context said at `a6101ef` | What is true at `9fd59fc` |
| --- | --- | --- |
| `T68:18-22`, `:125-136` | Base `a6101ef`; T56 lands a trigger pattern file (`scripts/ci_changes.py`, `scripts/ci-changes-patterns.txt`), `just ci-changes <event> <base> <head> [patterns]`, and T68 adds a `local` tag to a subset of CI's trigger patterns | Base is `9fd59fc`. T56 inverted the mechanism at Stop 2 into an **exempt list** (`docs/decisions/0028-ci-quint-exempt-paths.md:54-62`): `scripts/ci_quint_exempt.py`, `scripts/quint-exempt-paths.txt` (12 `dir/**` directories including `docs/**`, 19 exact root files), `scripts/tests/test_ci_quint_exempt.py` (`just test-ci-changes`, gate 22). `scripts/quint-exempt-paths.txt` has strict syntax (exact path or `dir/**`, LF-only, no control characters or tags) and is pinned exactly (`scripts/tests/test_ci_quint_exempt.py:139-156`); any tag inside it makes CI fall back to `quint=true` (`scripts/ci_quint_exempt.py:55-106`). CI's `changes` job runs `HEAD^1`'s `ci-changes` recipe from a detached worktree, so its arguments and output stay unchanged. `.github/actions/setup/action.yml:15-21,35-111` gained `pixi-only: 'true'` for `changes`, `quint-part` and `quint`. Line citations into `tickets/T56-ci-run-what-changed.md` shifted: no third-party action is `:172`, trigger-set rule `:97-102`, Stop 2 `:278-311`, Decision 0028 `:316-336` |
| `T68:26-28` (`pyproject.toml:53-75`, `:74`) | `recipes` list at `pyproject.toml:53-75`, holding `check-quint` at `:74` | `recipes` list is now `pyproject.toml:53-76` (22 gates): `check-quint` stays at `:74` and T56 added gate 22 `test-ci-changes` at `:75`. Still holds no `verify-quint*` or `quint verify` |
| `T68:29-30` (`Justfile:518-524`) | `check-quint` at `Justfile:518-524` | Moved to `Justfile:519-525` (`scripts/check-quint.sh:1-4` unchanged) |
| `T68:33-36` (`Justfile:536`, `docs/reference/quality-gates.md:104-106`, `:159`) | `verify-quint` comment at `Justfile:536`; `quality-gates.md:104-106` and `:159` | Comment is now `Justfile:538-539`; `docs/reference/quality-gates.md` shifted to `:105-107` and `:159-160` (plus `:177-182`) |
| `T68:37-41` (`.pre-commit-config.yaml:23-193`, `docs/reference/quality-gates.md:97`) | Hook entries at `.pre-commit-config.yaml:23-193`; "gate 21 is no hook" at `quality-gates.md:97` | T36 added the `diagrams` hook (`.pre-commit-config.yaml:55-60`), so hooks span `.pre-commit-config.yaml:23-205` (also listing `editorconfig-checker` at `:132-134`; still no Quint hook). "gate 21 is no hook" moved to `docs/reference/quality-gates.md:98` |
| `T68:45-53` (`scripts/verify-quint.sh`, `Justfile`, `.github/workflows/ci.yml`) | `scripts/verify-quint.sh:340`, `:599`, comments `:24`, `:136`, `:334`; `Justfile:540-563`, `:623`; `.github/workflows/ci.yml:192-267` | `scripts/verify-quint.sh`: `just quint "$@"` moved to `:351`, `just quint verify` to `:610`, comments to `:27`, `:147`, `:345` (`scripts/check-quint.sh:15` is also a `just quint` comment). `Justfile`: `verify-quint*` moved to `:542-570`, comment to `:630`. `.github/workflows/ci.yml`: T56 added `changes` (`:198-276`) and expanded `quint-part` to 26 legs (`:290-349`) and `quint` (`:360-381`), spanning `:278-381`. `documents` (`:146`) and `release.yml` (`:32-35`) still run `check-quint` alone |
| `T68:60-65` (slow-check cost) | Quoted runs 1519 s to 4397 s (25 to 73 min) | Original four quotes remain at `T48:324`, `T55:1938`, `T56:35` and `T49:436`. Newer runs are slower still: 4442 s in `tickets/T56-ci-run-what-changed.md:1544` and 4955 s (~83 min, 47 properties, 32 mutants) in `tickets/T52-refusals.md:1839` |
| `T68:79-81` (`docs/how-to/work-with-the-specs.md:36-41`, `:53`) | Step 6 at `:36-41` and `:53` | Step 6 is `:37-42` (`:36` ends step 5); `:53` is unchanged |
| `T68:82-84` (`docs/decisions/0022-quint-model-of-the-queue.md:93-96`) | "A specification change carries the model" at `:93-96` | Moved to `docs/decisions/0022-quint-model-of-the-queue.md:177-180` after dated notes for T47, T56 and T52 were prepended |
| `T68:85-90` (`tickets/CONVENTIONS.md:754-776`) | §11 Definition of done and Quoted evidence at `:754-776` | Shifted to `tickets/CONVENTIONS.md:759-781` after T56 expanded §10 (`:701-706`) |
| `T68:91-106` (Ticket Verification blocks) | `T46:434` (`todo`), `T47:484` (`todo`), `T52:1039-1050` (`todo`), `T60:601` (`todo`), `T67:120` & `:139` (`todo`), `T39:309` (`deferred`), `T48` (`4192adb`) | `T46` (`:442`), `T47` (`:485`), `T48` (`:376-391`) and `T52` (`:1037-1053`) are now `done` (do not edit). `T60` (`:472`, `:574`, `:601`) and `T67` (moved to `:127`, `:146-147`) are `todo` with existing branches (hand back). `T39` (`:281`, `:293`, `:309` in step 7; none in its Verification fence `:363-384`) is `deferred` with no branch. Nine `.scratch/quint-model/` `todo` tickets (`QM06` to `QM13`, `QM23`) were unlisted (see above) |
| `T68:112-116` (`scripts/verify-quint.sh` and `Justfile:626-629`) | `model` `:1119`, `bounds` `:1139`, `runner`/`helper` `:212-213`, `mutants/` `:786-798`, receipts `:63-64`, `:1241`; `Justfile:626-629` | Shifted after T56's mutant shards: `runner`/`helper` `:223-224`, receipt header `:72-73`, `mutants/` `:741`, `:914`, `:935-936`, `model` `:1233`, `bounds` `:1253`, `helper digests` `:1370`; `Justfile`'s `quint` recipe is `:633-636` |
| `T68:149-151` (Risks: subset test) | "The subset test proves that CI flags everything the local set flags" | With CI using an exempt list rather than a trigger list, the equivalent invariant ("whenever local prints `true` for a path, CI prints `true`") becomes whole-path-component containment (`E_CI` subset of `E_local`) or whole-path-component disjointness (`local_triggers` disjoint from `E_CI`, and in three classes, pairwise disjointness across all three) |
| `T68:334-336` (Decision numbering) | "at `a6101ef` no record past 0027 exists, but 0028 to 0031 are each claimed" | `docs/decisions/README.md:101-102` records `0028` landed (T56), `0029` and `0032` free, `0030`/`0031`/`0033`/`0034`/`0035` reserved, and next free number **`0036`** (reserved for T68 if a record of its own is ruled; `T83` and `T84` reserved for follow-ups) |

Citations verified unchanged at `9fd59fc`: `AGENTS.md:39` and `:59`;
`.agents/skills/spec-change/SKILL.md:17`; `scripts/check-quint.sh:1-4` and `:71`;
`scripts/initialize.sh:47-57`; `scripts/install-apalache.sh:307`;
`docs/how-to/work-with-the-specs.md:53`; `tickets/T49-pocket-position-when-active.md:432`
and `:436`; and zero matches for `docs/` or `allium` in `scripts/verify-quint.sh` and
`scripts/verify-quint-model.py`.

One of these facts moved again when QM23 merged (`5b9d347`), as QM23's hand-back says: gate
21 (`T68:29-32`) is no longer a typecheck alone. `just check-quint` now also runs the
offline helper tests in `scripts/tests/test_verify_quint_model.py`. It still runs no
`verify`, so this ticket's reasoning stands.

#### Re-plan (pending Stop 0 ruling)

##### Which goals still stand

- **Stands:** One repository-owned recipe (`just quint-needed <since>`) decides whether
  the local change — committed, staged, unstaged and untracked non-ignored files — owes
  `just verify-quint`, printing strictly `verify-quint=true` or `verify-quint=false` on
  stdout and strictly one line-separator-escaped reason line on stderr, exiting `0`, and
  failing closed to `verify-quint=true` on any error or doubt.
- **Stands (clarified for empty diff and reuse):** Unlike CI's `ci-changes` (where a 0-file
  PR diff is a fallback), locally a 0-file diff after all reads succeed is the normal
  `verify-quint=false` case (`HEAD` on a clean committed tree). Reusing a quoted green run
  at commit `C` compares `C`'s tree directly with the index, working tree and untracked
  non-ignored files (no ancestry check: the same inputs stand across a descendant, a rebase
  or a sibling), while branch mode keeps `git merge-base` (so base-only commits drop out
  and shallow repositories fall back to `true`).
- **Stands (inverted to match T56's exempt list):** Local and CI stay mechanically
  aligned — for every path `p`, if local prints `verify-quint=true` then CI prints
  `quint=true` — proved by whole-path-component tests rather than string equality. What
  **drops** is adding a `local` tag inside `scripts/quint-exempt-paths.txt`: that file's
  strict syntax forbids tags, CI runs `HEAD^1`'s copy, and T68 leaves
  `scripts/quint-exempt-paths.txt`'s entries untouched.
- **Stands:** Rewriting `AGENTS.md`, `.agents/skills/spec-change/SKILL.md`, the handbook,
  decisions `0022` and `0028` (or `0036` if ruled), `tickets/CONVENTIONS.md` §11, and
  unbranched non-`done` tickets (`T39` has no branch; `T60` and `T67` are handed back;
  `T46`, `T47` and `T52` are `done`; `.scratch/quint-model/` `QM06` to `QM13` and `QM23`
  put to Stop 0).
- **Stands:** This ticket's own diff prints `verify-quint=false` under the recommended
  model-inputs-only policy (or `verify-quint=true` only if Stop 1 keeps `Justfile` in the
  local set), so no `just verify-quint` runs for T68.

##### Comparison of classifier shapes

All containment and disjointness checks compare by **whole path components** (splitting on
`/` into tuples of components, never string equality or raw string prefix):

- `exact(P1)` overlaps `exact(P2)` iff `P1 == P2`.
- `dir(D)` overlaps `exact(P)` iff `len(P) > len(D)` and `P[:len(D)] == D`.
- `dir(D1)` overlaps `dir(D2)` iff `D1[:m] == D2[:m]` where `m = min(len(D1), len(D2))`
  (one is a component prefix of the other, or they are equal).
- `dir(D)` contains `exact(P)` under the same `len(P) > len(D) and P[:len(D)] == D` test;
  `dir(D1)` contains `dir(D2)` iff `len(D2) >= len(D1)` and `D2[:len(D1)] == D1`;
  `exact(P)` contains only `exact(P)`.

Three shapes compared on their merits (showing outputs under Stop 1's recommended
model-inputs-only policy, where shared infrastructure such as `Justfile` and `pixi.lock`
is deferred to CI; parenthetical notes show the outcome if Stop 1 keeps shared
infrastructure local):

1. **(a) Local-exempt list that is a superset of CI's exempt list; anything unlisted
   prints `verify-quint=true`.**
   - Two sub-variants:
     - **(a1) Standalone full file** (`scripts/local-quint-exempt-paths.txt`) duplicating
       CI's 31 exempt entries plus local-only skips, with a whole-component test proving
       every CI exempt rule is contained in the local exempt set. *Weakness:* duplicates
       all 31 CI entries, and if a path is later **removed** from
       `scripts/quint-exempt-paths.txt` (because CI's Quint jobs started reading it), the
       superset test `E_CI ⊆ E_local` still passes while leaving that path silently exempt
       locally.
     - **(a2) Delta file** (`scripts/quint-local-extra-exempt.txt`) unioned at runtime
       with untouched `scripts/quint-exempt-paths.txt` (`E_local = E_CI ∪ E_extra`), with
       a whole-component test proving `E_extra` is disjoint from `E_CI`. Removing a path
       from `E_CI` automatically stops exempting it locally (no silent drift).
   - *Merits of (a2):* Fails closed on every path nobody thought of; leaves
     `scripts/quint-exempt-paths.txt` untouched; guarantees `local true => CI true` by
     construction.
   - *Costs of (a):* Because `scripts/` mixes Quint verifier scripts with unrelated
     scripts, every non-Quint file in `scripts/` must be enumerated individually in
     `E_extra` (~15 exact paths plus `scripts/tests/**`). Worse, the known model inputs
     (`quint/**`, `tools/quint/**`, `scripts/verify-quint.sh`, ...) are never written down
     in data — only defined by absence — so a reviewer cannot read the local model-input
     list directly, and stderr cannot distinguish a known model input (`quint/pachinko.qnt`)
     from an unclassified new file (`.apalache.json`).

2. **(b) Narrow local trigger list (`scripts/quint-local-triggers.txt`), proved by a
   whole-component test to be disjoint from `scripts/quint-exempt-paths.txt`; anything
   unlisted prints `verify-quint=false`.**
   - *Merits:* Short, directly readable (~8 entries for model inputs alone); adding a new
     unrelated script under `scripts/` or a new root file needs no list update; whole-component
     disjointness against `scripts/quint-exempt-paths.txt` proves `local true => CI true`.
   - *Critical defect:* **Fails open on every path nobody thought of.** Even if known
     implicit paths (`.apalache.json`, `.quint/**`, `scripts/.gitattributes`) were
     pre-listed by hand, any unanticipated path — a tracked `.pixi/**` or `.tools/**`,
     `tools/.gitattributes`, `tools/node_modules/**`, or a new Quint
     helper script such as QM10's `scripts/quint-traces.py` forgotten from the trigger
     list — prints `verify-quint=false` locally. That repeats the exact fail-open defect
     T56 Stop 2 rejected for CI, pushing discovery back to after the author asks to push
     and waits on CI.

3. **(c) Three explicit classes, with any unclassified path printing `verify-quint=true`
   (Recommended).**
   - **Class 1 (`ci-exempt`)**: read verbatim from untouched `scripts/quint-exempt-paths.txt`
     (neither CI nor local runs Quint; local prints `verify-quint=false`).
   - **Class 2 (`[defer-to-ci]`)** and **Class 3 (`[run-local]`)**: held in one new
     strict-syntax file `scripts/quint-local-paths.txt` beside CI's list, using the same
     LF-only, no-control-character, exact-or-`dir/**` grammar. `[defer-to-ci]` lists the
     CI-only paths (and whichever shared-infrastructure paths Stop 1 defers to CI; local
     prints `verify-quint=false`). `[run-local]` lists the model inputs (and any shared
     infrastructure Stop 1 keeps local; local prints `verify-quint=true`, stderr
     `quint-needed: model input <path>`).
   - **Unclassified (in none of the three classes)**: fails closed to `verify-quint=true`
     with stderr `quint-needed: unclassified <path>`.
   - *Merits:* Combines the strengths of both `(a2)` and `(b)` without either's main flaw:
     - Fails closed on every unanticipated path (`.apalache.json`, tracked `.quint/`,
       `scripts/.gitattributes`, `tools/.gitattributes`, tracked `.tools/` or `.pixi/`,
       a forgotten new Quint script) — unlike `(b)`.
     - Never edits or duplicates `scripts/quint-exempt-paths.txt`, and if a path is later
       removed from `scripts/quint-exempt-paths.txt` it drops into **unclassified**
       (`verify-quint=true`) rather than staying silently exempt — unlike `(a1)`.
     - Makes `[run-local]` explicitly readable, auditable against `scripts/verify-quint.sh`
       and pinned by test, and lets stderr distinguish `model input <path>` from
       `unclassified <path>` and `ci-exempt` from `deferred to CI` — unlike `(a2)`.
     - Pairwise whole-component disjointness across all three classes proves
       `ci-exempt ∩ (run-local ∪ unclassified) = ∅`, so `local true => CI true` holds
       mechanically (outside error fallbacks).
     - Enables an optional tracked-file completeness test (`git ls-files`) in
       `just test-ci-changes` so any newly committed unclassified file under `scripts/`,
       `tools/` or the repo root fails gate 22 in ~8 s rather than silently triggering an
       80-minute local verification later.
   - *Costs:* One new two-section file (`scripts/quint-local-paths.txt`) and enumerating
     the ~15 non-verifier files under `scripts/` (plus `scripts/tests/**`,
     `tools/smolvm/**`, `tools/quint-studio/**`, `.github/**`, `.config/**`, and non-model
     root files) in `[defer-to-ci]` — the same `scripts/` enumeration cost as `(a)`, plus
     ~8 explicit `[run-local]` entries. A new unrelated script under `scripts/` or a new
     root file prints `verify-quint=true` (`unclassified`) until added to `[defer-to-ci]`
     or `scripts/quint-exempt-paths.txt`.

| Test path / diff | (a) Local-exempt superset (`E_CI ∪ E_extra`) | (b) Narrow local trigger list | (c) Three classes + unclassified → `true` (Recommended) |
| --- | --- | --- | --- |
| Path nobody thought of (`.apalache.json`, tracked `.quint/x`, `scripts/.gitattributes`, `scripts/new-helper.py`, `new-top-level.txt`) | `verify-quint=true` (`not exempt <path>`, same as known model inputs) | `verify-quint=false` (fails **open** unless pre-listed) | `verify-quint=true` (`unclassified <path>`, distinct from `model input`) |
| `Justfile` | `verify-quint=false` if deferred to CI (`true` if kept local) | `verify-quint=false` if off trigger list (`true` if added) | `verify-quint=false` if in `[defer-to-ci]` (`true` if in `[run-local]`) |
| `scripts/ci_quint_exempt.py` | `verify-quint=false` (listed in `E_extra`) | `verify-quint=false` (unlisted) | `verify-quint=false` (listed in `[defer-to-ci]`) |
| `pixi.lock` | `verify-quint=false` if deferred to CI (`true` if kept local) | `verify-quint=false` if off trigger list (`true` if added) | `verify-quint=false` if in `[defer-to-ci]` (`true` if in `[run-local]`) |
| `crates/**` | `verify-quint=false` (in `E_CI`) | `verify-quint=false` (unlisted; disjoint from `E_CI`) | `verify-quint=false` (in `ci-exempt`) |
| This ticket's own diff (`Justfile`, local classifier script/list, `scripts/tests/**`, optional `scripts/shell_fences.py`, `AGENTS.md`, `.agents/**`, `docs/**`, `tickets/**`) | `verify-quint=false` under recommended policy (`true` if `Justfile` kept local) | `verify-quint=false` under recommended policy (`true` if `Justfile` added) | `verify-quint=false` under recommended policy (`true` if `Justfile` in `[run-local]`) |

##### Proposed new design (under recommended Shape (c), refined after T68-1)

- **Scripts and data files:**
  - `scripts/quint-exempt-paths.txt` and `scripts/ci_quint_exempt.py` stay **untouched**,
    keeping `just ci-changes <event> <base> <head> [list]` and CI's `changes` job at zero
    regression risk.
  - New file `scripts/quint-local-paths.txt`: LF-only UTF-8, no control characters or
    other line separators anywhere (comments included), requiring exactly two non-empty
    sections `[run-local]` and `[defer-to-ci]`, each holding exact repository-relative
    paths or `dir/**` whole-component entries under the same component validation as
    `scripts/ci_quint_exempt.py`.
  - New script `scripts/quint_needed.py` (standard library only, run via `python -B`,
    importing `escape_line_separators`, `validate_component`, `load_exempt_list`,
    `git_env`, `resolve_commit` and `is_exempt` from sibling `ci_quint_exempt`). At startup,
    strips every `GIT_*` variable from `os.environ` once (git hooks export `GIT_DIR` and
    `GIT_INDEX_FILE`), then sets `GIT_OPTIONAL_LOCKS=0` and `LC_ALL=C`, so the helpers
    imported from `ci_quint_exempt` (which copy `os.environ`) are safe unmodified and
    `git diff` does not refresh or write `.git/index`. Loads both files, rejects any
    runtime overlap across the three classes (fallback `true`), and classifies the local
    change set.
- **Recipe, two modes and change set:**
  - Two explicit forms (final spelling put to Stop 1 Q7; recommended:
    `just quint-needed branch <base>` and `just quint-needed tree <commit>`, with optional
    CI-list and local-list path arguments for tests):
    - **Branch mode:** checks `git rev-parse --is-shallow-repository` (falling back to
      `verify-quint=true` in a shallow repository or on error), resolves `<base>` and
      `HEAD` as commits (rejecting empty or `-`-prefixed revisions), computes
      `git merge-base --all <base_sha> <head_sha>` (requiring exactly 1 merge base), and
      compares `<merge-base>` against the index, working tree and untracked files.
    - **Direct tree-comparison (reuse) mode:** resolves `<commit>` as a commit (no merge
      base, no ancestry check) and compares `<commit>`'s tree directly against the index,
      working tree and untracked files: the same inputs are the same inputs on a
      descendant, a rebase or a sibling.
  - Change set is strictly the union of three NUL-delimited Git reads (with `LC_ALL=C`,
    `GIT_OPTIONAL_LOCKS=0`, `-c diff.renames=false --no-renames --ignore-submodules=none`),
    and nothing else:
    1. `git diff -z --no-renames --ignore-submodules=none --name-only --cached <ref>`
       (committed + staged changes from `<ref>` to index, catching files staged and then
       reverted or removed in the working tree),
    2. `git diff -z --no-renames --ignore-submodules=none --name-only <ref>`
       (committed + unstaged working-tree changes), and
    3. `git ls-files -z --others --exclude-standard` (untracked non-ignored files, leaving
       gitignored `.quint/`, `_apalache-out/`, `.DS_Store` and personal global ignores out
       while seeing non-ignored untracked files under `quint/` or root `.apalache.json`).
  - Prints strictly `verify-quint=true\n` or `verify-quint=false\n` on stdout, strictly one
    line-separator-escaped reason line on stderr (`quint-needed: model input <path>`,
    `quint-needed: unclassified <path>`, `quint-needed: fallback: <why>`,
    `quint-needed: no changed paths`, or
    `quint-needed: all <N> paths skipped (<C> ci-exempt, <D> deferred to CI)`), and exits
    `0`.
- **Canonical caller conditional (one form across every rule and ticket):**
  Empty output, a crash or a non-zero exit must never read as a skip. Every rule and ticket
  uses the single canonical conditional (keeping exit status quoted as `CONVENTIONS.md` §11
  wants):
  `if v=$(just quint-needed <mode> <rev>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi`
- **Gate integration:** `just test-ci-changes` (gate 22, also run in CI's `documents` job)
  runs `python -B -m unittest scripts/tests/test_ci_quint_exempt.py scripts/tests/test_quint_needed.py`
  (explicit files, no discovery).

##### Updated Files touched (under recommended Shape (c))

| Path | Owner | Change |
| --- | --- | --- |
| `scripts/quint_needed.py` | new | Local Quint-verification classifier reusing `ci_quint_exempt` helpers (standard library only) |
| `scripts/quint-local-paths.txt` | new | `[run-local]` and `[defer-to-ci]` path lists (strict LF-only exact / `dir/**` grammar) |
| `scripts/tests/test_quint_needed.py` | new | Unit tests for local classifier, exact pin of `scripts/quint-local-paths.txt`, whole-component disjointness across all three classes, and tracked-file completeness |
| `Justfile` | shared, own lines | New `quint-needed` recipe (branch and direct-tree forms), and adding `scripts/tests/test_quint_needed.py` explicitly to `test-ci-changes`; `ci-changes` untouched |
| `AGENTS.md` | shared, own lines | Rewrite the `docs/specs/` Quint sentence and add a Quint-work conditional block if Stop 1 rules one |
| `.agents/skills/spec-change/SKILL.md` | shared, own lines | Step 8 body; frontmatter frozen |
| `scripts/shell_fences.py` and its tests | shared, own lines (only if Stop 1 rules the guard) | Accept `just verify-quint` in non-`done` `tickets/*.md` fences only inside the canonical conditional, with passing/failing fixtures and temporary exemptions for handed-back `T60` (and `T67` if comments are checked) |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | Step 6 of "Change behaviour" and first paragraph of "Verify the Quint model" |
| `docs/how-to/develop-locally.md` | shared, own lines | `verify-quint` paragraph: when to run it |
| `docs/reference/commands.md` | shared, own lines | New `just quint-needed` row, updated `test-ci-changes` row and outside-the-gate list |
| `docs/reference/quality-gates.md` | shared, own lines | Gate 22 row and "Outside the gate" section |
| `docs/reference/configuration.md` | shared, own lines | Document `scripts/quint-local-paths.txt` and `scripts/quint_needed.py` beside `scripts/quint-exempt-paths.txt` |
| `docs/project/repository-map.md` | shared, own lines | `scripts/` row naming the new files |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | Dated note on "A specification change carries the model" pointing at `0028` |
| `docs/decisions/0028-ci-quint-exempt-paths.md` | shared, own lines | Dated section recording Stop 0 and Stop 1 rulings and accepted limits; update `docs/decisions/README.md` summary (`0036` stays unused) |
| `tickets/CONVENTIONS.md` | shared, own lines | §11: "**The Quint verification.**" bullet (canonical conditional) and direct-comparison commit-quote reuse carve-out |
| `tickets/T39-decide-q2-q6.md`, `.scratch/quint-model/QM06-*.md` to `QM13-*.md`, and `tickets/T70-trace-context-propagation.md` after base merge (if unbranched) | other lanes, own Quint-run lines only | Rewrite Quint-run lines per Stop 0 Q4 and T68-1 fix 7; hand back `T60`, `T67`, `QM23` and `.scratch/quint-model/README.md`; leave `done` tickets untouched |
| `tickets/README.md` | shared, own lines | T68's Status cell (at close) |
| `tickets/T68-quint-verify-only-for-quint-work.md` | ticket | Hand-back notes (`status:` and final verification/review sections left to manager) |

##### Tests needed (`scripts/tests/test_quint_needed.py`, run via `just test-ci-changes`)

- Exact pin of `scripts/quint-local-paths.txt` (`[run-local]` and `[defer-to-ci]` entries,
  trailing LF, no control or line-separator characters).
- Whole-path-component disjointness tests proving no overlap between any pair of
  `scripts/quint-exempt-paths.txt`, `[defer-to-ci]` and `[run-local]`, plus direct unit
  tests of the component-overlap/containment helper (`dir/**` vs exact inside, outside and
  prefix near-misses like `docs-x/a` and `docs`; `dir/**` vs nested `dir/sub/**`; exact vs
  exact).
- Tracked-file completeness test over `git ls-files` failing if any tracked file belongs
  to none of the three classes (Stop 0 Q2).
- Environment and read-only safety:
  - polluted `GIT_DIR` (and `GIT_INDEX_FILE`) in caller's environment stripped before any
    `git` call (including helpers imported from `ci_quint_exempt`);
  - `.git/index` file bytes strictly unchanged before and after running `quint_needed.py`
    (even when a tracked file's mtime changes, verifying `GIT_OPTIONAL_LOCKS=0`);
  - exact stdout bytes (`b"verify-quint=true\n"` or `b"verify-quint=false\n"`) and exit `0`.
- Every fail-closed fallback (`verify-quint=true` with `fallback:`): missing/invalid/option-like
  `<rev>`, bad mode, missing `HEAD`, shallow repository in branch mode (even when
  `merge-base` would succeed inside shallow history), criss-cross merge with multiple merge
  bases, missing/unreadable/empty/malformed CI or local list, missing/duplicate/unknown
  section header, empty section, control chars or Unicode line separators in comments or
  entries, overlapping rules between CI and local lists at runtime, stub-`git` non-zero exit
  for `diff` and `ls-files` (verifying `--ignore-submodules=none`), running outside a Git
  repository or in a subdirectory, and stderr line-separator escaping.
- Clean committed tree (`HEAD` → `verify-quint=false`, `no changed paths`), gitignored
  `.quint/` and `_apalache-out/` staying `false`, and all local dirty states: staged,
  unstaged and untracked files under `quint/`; staged-then-reverted and staged-then-removed
  files under `quint/`; deleted file under `quint/mutants/`; rename into and out of `quint/`;
  mixed skipped + model-input (`true`); mixed skipped + unclassified (`true`).
- Specific path checks matching Stop 1's rulings: `Justfile`, `pyproject.toml`, `pixi.lock`,
  `scripts/ci_quint_exempt.py`, `.github/workflows/ci.yml`, `docs/specs/pachinko.allium`,
  `crates/**`, `.apalache.json`, tracked `.quint/foo`, `scripts/.gitattributes`,
  `tools/.gitattributes`, `scripts/new-helper.py`, `new-top-level.txt`, prefix near-misses
  (`quint2/a`, `tools/quint2/a`, `scripts/tests_extra/a`), and non-ASCII and tab filenames
  under `quint/` and under skipped directories.
- Merge-base (branch mode) and direct-comparison (reuse mode) cases: base branch gains a
  `quint/` commit absent from branch (`false` in branch mode); branch merges a `quint/`
  commit since `<since>` (`true`); `HEAD` with uncommitted `quint/` edit (`true`); direct
  comparison against `C` when `C` is an ancestor, a pre-rebase commit, or a sibling —
  `false` when all local Quint inputs match `C`'s tree (only skipped paths differ), `true`
  when any local Quint input differs from `C`'s tree (including `C` having a `quint/verify.txt`
  change that a sibling lacks); and shared-infrastructure change since `C` (per Stop 1 Q2).
- Guard tests for `scripts/shell_fences.py` (passing canonical conditional, rejecting bare
  `just verify-quint`, rejecting "print verdict then run anyway", rejecting inverted/fail-open
  conditionals, ignoring `just verify-quint-part`/`-join` and quoted `rg` patterns, and
  testing the `T60`/`T67` exemption behaviour) if Stop 1 rules the guard.

### Stop 0's rulings

Ruled by the maintainer on 2026-12-15 (Q3 accepted by the manager without needing to go to
the maintainer):

- **Q1 (classifier shape and file layout):** "option 1, three classes (`ci-exempt` read
  unchanged, `[defer-to-ci]`, `[run-local]`, unclassified prints `true`)."
- **Q2 (tracked-file completeness test):** "option 1, yes, the test fails on any tracked
  file in none of the three classes."
- **Q3 (script and test file placement):** accepted by the manager — "a sibling
  `scripts/quint_needed.py` with its own test file" (`scripts/tests/test_quint_needed.py`),
  named explicitly in `just test-ci-changes` alongside
  `scripts/tests/test_ci_quint_exempt.py`.
- **Q4 (`.scratch/quint-model/` `todo` tickets and deferred `T39`):** NOT the builder's
  recommendation. "Rewrite the Quint-run lines of the unbranched todo tickets `QM06` to
  `QM13` in T68 (step 5), changing no other line; hand back `QM23` and
  `.scratch/quint-model/README.md` (`QM23`'s branch edits both), `T60` and `T67`; rewrite
  `T39`. Keep `QM11`'s deliberate red-control runs: only an unconditional whole run or an
  untouched-tree baseline goes through the recipe."
- **Q5 (decision record):** "option 1, amend decision `0028` with a dated section and a
  pointer from `0022`. `0036` stays unused."

#### Reconciled Goal wording, Non-goals and Files touched (per Stop 0 and T68-1 triage)

Rather than editing the original ticket sections above, the effective contract after Stop 0
and T68-1 is:

- **Goal (reconciled):**
  - One repository-owned recipe with two forms (branch mode via `git merge-base`, falling
    back in a shallow repository; direct tree-comparison mode against commit `C` with no
    ancestry check; spelling put to Stop 1 Q7) decides whether the local repository change —
    strictly `git diff --cached`, `git diff` against the working tree, and
    `git ls-files --others --exclude-standard` — needs `just verify-quint`, printing
    strictly `verify-quint=true\n` or `verify-quint=false\n` on stdout and strictly one
    line-separator-escaped reason line on stderr, exiting `0`, and printing `true` on any
    doubt.
  - Every rule and ticket uses ONE canonical conditional so empty output, a crash or a
    non-zero exit never reads as a skip (keeping exit status quoted as `CONVENTIONS.md` §11
    wants):
    `if v=$(just quint-needed <args>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi`
  - Classification uses three explicit classes: Class 1 (`ci-exempt`) is read verbatim from
    untouched `scripts/quint-exempt-paths.txt`, and Classes 2 (`[defer-to-ci]`) and 3
    (`[run-local]`) live in `scripts/quint-local-paths.txt`. Any unclassified path fails
    closed to `verify-quint=true`. Whole-path-component tests in
    `scripts/tests/test_quint_needed.py` (run by `just test-ci-changes`, gate 22) prove
    pairwise disjointness across all three classes (guaranteeing `local true => CI true`
    for every classified or unclassified path outside error fallbacks), pin
    `scripts/quint-local-paths.txt` exactly, and fail if any tracked file in `git ls-files`
    belongs to none of the three classes.
  - `AGENTS.md`, `.agents/skills/spec-change/SKILL.md`, the handbook, decision `0022`,
    decision `0028` (dated amendment stating the policy and accepted limits; `0036` unused),
    `tickets/CONVENTIONS.md` §11, and the unbranched non-`done` tickets (`T39`, `QM06` to
    `QM13`, and `T70` once `origin/quint-spec` is merged if still unbranched) use the
    recipe; `T60`, `T67`, `QM23` and `.scratch/quint-model/README.md` are handed back;
    `T46`, `T47`, `T52`, `T69` and `T72` are `done` and untouched.
  - A quoted green run at commit `C` stands for a later tree under the direct-comparison
    reuse rule Stop 1 chooses (with the `HEAD` clean verdict quoted beside the run and no
    edits to inputs while it runs), and a non-Quint change (including T68's own diff under
    Stop 1's recommended model-inputs-only policy) runs no `just verify-quint`.
- **Non-goals (reconciled):**
  - `scripts/quint-exempt-paths.txt`, `scripts/ci_quint_exempt.py` and the `ci-changes`
    recipe's arguments and output are completely unchanged (no local tag in CI's list, no
    change to `changes`, `quint-part`, `quint` or `check`).
  - No new gate added to `pyproject.toml`; `scripts/tests/test_quint_needed.py` joins the
    existing gate 22 recipe `just test-ci-changes` explicitly (no discovery).
  - No change to `quint/`, `scripts/verify-quint.sh`, `scripts/verify-quint-model.py`,
    `.github/workflows/ci.yml`, `scripts/initialize.sh` or any `done` ticket; no edit to
    `T60`, `T67`, `QM23` or `.scratch/quint-model/README.md`; no edit to `QM11`'s
    deliberate red-control runs or to non-Quint lines of `QM06` to `QM13` and `T39`.
- **Files touched (reconciled):**
  - **New:** `scripts/quint_needed.py`, `scripts/quint-local-paths.txt`,
    `scripts/tests/test_quint_needed.py`.
  - **Untouched (dropped from original table):** `scripts/ci_quint_exempt.py`,
    `scripts/quint-exempt-paths.txt`, `scripts/tests/test_ci_quint_exempt.py`,
    `docs/manifest.yml` (since `0028` is amended rather than adding `0036`).
  - **Shared, own lines:** `Justfile` (`quint-needed` and adding
    `scripts/tests/test_quint_needed.py` to `test-ci-changes`), `AGENTS.md`,
    `.agents/skills/spec-change/SKILL.md`, `scripts/shell_fences.py` and its tests (only if
    Stop 1 rules the guard), `docs/how-to/work-with-the-specs.md`,
    `docs/how-to/develop-locally.md`, `docs/reference/commands.md`,
    `docs/reference/quality-gates.md`, `docs/reference/configuration.md`,
    `docs/project/repository-map.md`, `docs/decisions/0022-quint-model-of-the-queue.md`,
    `docs/decisions/0028-ci-quint-exempt-paths.md`, `docs/decisions/README.md` (0028 summary
    sentence), `tickets/CONVENTIONS.md`, `tickets/README.md` (status cell at close),
    `tickets/T68-quint-verify-only-for-quint-work.md`.
  - **Other lanes, own Quint-run lines only (unbranched):**
    `tickets/T39-decide-q2-q6.md`, `.scratch/quint-model/QM06-ack-nack-renew-lease-end.md`,
    `.scratch/quint-model/QM07-deferral.md`,
    `.scratch/quint-model/QM08-untimed-lapse-and-parking.md`,
    `.scratch/quint-model/QM09-clock-timestamps-decay.md`,
    `.scratch/quint-model/QM10-rust-replay.md`,
    `.scratch/quint-model/QM11-replay-lapses-and-time.md`,
    `.scratch/quint-model/QM12-double-replay.md`,
    `.scratch/quint-model/QM13-inductive-exclusivity.md`, and
    `tickets/T70-trace-context-propagation.md` once `origin/quint-spec` merges (if still
    unbranched).
  - **Handed back (not edited):** `tickets/T60-record-names-and-put-route.md`,
    `tickets/T67-quint-leg-ceiling.md`,
    `.scratch/quint-model/QM23-two-lease-mutant-on-walk.md`,
    `.scratch/quint-model/README.md`.

#### Open-ticket re-check on `origin/quint-spec` (`8d88f5c`, read via `git show`, not merged)

`git diff --name-status 9fd59fc origin/quint-spec` shows eleven files, all in `ci-exempt`:
`CHANGELOG.md`, `crates/pachinko/src/http.rs`, `crates/pachinko/src/http/batch.rs`,
`crates/pachinko/tests/batch_publish.rs`, `docs/explanation/prior-art.md`,
`docs/reference/http-api.md`, `tickets/README.md` (all modified), and four new tickets:

| Ticket | Status on `origin/quint-spec` | Branch on `origin` | `verify-quint` hits and action |
| --- | --- | --- | --- |
| `tickets/T69-distributed-tracing-research.md` | `done` | none (merged) | `done`: do not edit |
| `tickets/T70-trace-context-propagation.md` | `todo` | none (`ticket/t70-trace-context-propagation` absent on `origin`) | Unconditional `just verify-quint; rc=$?; echo "verify-quint: exit $rc"` in Verification bash fence at `:915`, plus prose anticipating T68 at `:596-597`, `:813-815` and `:875-877`. Because `T70` is `todo` and unbranched (and will enter `tickets/` under `shell-fences` when `origin/quint-spec` merges), rewrite its Quint-run lines to the canonical conditional after the base merge if still unbranched (or hand back and exempt if a branch appears before merge) |
| `tickets/T71-review-tracing-research.md` | `todo` | none | Zero hits on `verify-quint` |
| `tickets/T72-object-only-bodies.md` | `done` | `origin/ticket/t72-object-only-bodies` (merged in `8d88f5c`) | `done`, zero hits on `verify-quint`: do not edit |

Inventory of `QM06` to `QM13` lines for step 5 (only Quint-run lines touched, changing no
other line):

- **Untouched-tree baselines (`QM06:575-577`, `QM07:508-510`, `QM08:702`, `QM09:780`,
  `QM10:717-720`, `QM11:547`, `QM13:625-627`):** `QM06` and `QM13` (as well as `QM07`,
  `QM08` and `QM09`) need a baseline wall time (and `QM10`/`QM11` need baseline last lines),
  so skipping outright would lose the baseline figure. **Rule:** use the quoted run that
  stands for the base (checked via the direct-comparison reuse form against that quoted
  run's commit); run `just verify-quint` only where no standing quoted run exists.
- **Unconditional whole `just verify-quint` runs in Verification fences, steps and shared
  rule 11 to route through the canonical conditional:**
  - Verification fences: `QM06:812`, `QM07:746`, `QM08:952`, `QM09:1109`, `QM10:1023`,
    `QM11:827`, `QM13:1035`;
  - Whole-run steps (including bound-adjustment reruns and the four runs added after
    T68-1): `QM06:663` and bound-adjustment rerun `QM06:665-667`; `QM07:598` and
    bound-adjustment rerun `QM07:600-602`; `QM08:753` and mutant whole run `QM08:761-765`;
    `QM09:877,886` and mutant whole run `QM09:890-895`; `QM10:789` and whole-run timing
    `QM10:821-824`; `QM11:609`; `QM13:198-203` (Context shared rule 11), `QM13:811` and
    `QM13:859`;
  - Shared rule 11: `QM06:459,471`, `QM07:393,405`, `QM08:563,575`, `QM09:638,650`,
    `QM10:566,578`, `QM11:426,438`, `QM12:483,495`, `QM13:504,516`.
- **Deliberate red-control runs preserved untouched:** `QM11:594-600` (hash-check red
  control on `just check-quint`) and `QM11:790-805` (fixture expiry red control on
  `just test`), plus deliberate red-failure step runs in `QM06:635`, `QM07:566`, `QM08:745`
  and `QM09:864` (kept as deliberate red controls, not rewritten).

### The local set (step 1)

Traced at `9fd59fc` by reading `Justfile` (`install-quint`, `install-apalache`,
`install-quint-evaluator`, `verify-quint`, `verify-quint-part`, `verify-quint-join`,
`quint`, `ci-changes`, `test-ci-changes`, `check-clean`), `scripts/verify-quint.sh`,
`scripts/verify-quint-model.py`, `scripts/install-apalache.sh`,
`scripts/install-quint-evaluator.sh`, `scripts/check-apalache-pin.sh`,
`scripts/check-quint-evaluator-pin.sh`, `scripts/ci_quint_exempt.py`,
`scripts/quint-exempt-paths.txt`, `tools/quint/**`, `quint/**`, `pyproject.toml`,
`pixi.lock`, `.gitignore`, `.gitattributes`, `.editorconfig`, `tools.txt`,
`tools-source.txt`, `.github/workflows/ci.yml` and `.github/actions/setup/action.yml`.

**Complete partition of tracked files at `9fd59fc`:** checked programmatically against
`git ls-files` — all **480** tracked files fall into exactly one of four disjoint sets
(`ci-exempt` in untouched `scripts/quint-exempt-paths.txt`, plus the three non-exempt
categories below: **Model inputs**, **Shared infrastructure**, and **CI-only and
non-verifier paths**), with **0 uncovered** and **0 overlaps**. None of the 31 entries in
`scripts/quint-exempt-paths.txt` (12 `dir/**` directories and 19 exact root files) is
opened by `verify-quint`, `verify-quint-part`, `verify-quint-join`, `quint`, or the Quint
install/pin scripts (`docs/specs/pachinko.allium` sits under `docs/**` and has zero
references in `scripts/verify-quint.sh` or `scripts/verify-quint-model.py`). All eleven
files changed on `origin/quint-spec` (`8d88f5c`) lie under `ci-exempt`.

Under Stop 0's three-class layout (`scripts/quint-exempt-paths.txt` untouched +
`scripts/quint-local-paths.txt` holding `[run-local]` and `[defer-to-ci]`):

- **Model inputs** go into `[run-local]`.
- **CI-only and non-verifier paths** go into `[defer-to-ci]`.
- **Shared infrastructure** goes into `[defer-to-ci]` or `[run-local]` as Stop 1 rules
  (see Case (1) below, including its interaction with the reuse check).
- **Everything else** (including the paths that do not exist yet below) is **unclassified**
  and fails closed to `verify-quint=true` (`unclassified <path>`).

#### Model inputs (can alter local `just verify-quint`, specific to Quint work; `[run-local]`)

- `quint/**` (`quint/pachinko.qnt`, `quint/verify.txt`, `quint/mutants/*.patch`) —
  `scripts/verify-quint.sh:1233-1239` opens `$dir/pachinko.qnt`, runs `helper files "$dir"`
  (checking every entry of `quint/`, hidden included, at
  `scripts/verify-quint-model.py:357-378`) and parses via `just quint parse`;
  `scripts/verify-quint.sh:1253-1367` reads `$dir/verify.txt` for `max-steps`,
  `pass-shards` and `mutant-shards`; `scripts/verify-quint.sh:741,914,935-999,1139-1155`
  and `scripts/verify-quint-model.py:381-415` require every entry in `$dir/mutants/` to be
  a regular `*.patch` file, read headers, hash and apply each patch via `git apply`, check
  ASTs and run `just quint verify`; `scripts/verify-quint.sh:1370` digests `model` and
  `bounds` into every receipt.
- `scripts/verify-quint.sh` — `Justfile:542-543,556-557,569-570` executes it for
  `verify-quint`, `verify-quint-part` and `verify-quint-join`;
  `scripts/verify-quint.sh:223,1370` hashes its own bytes as `runner` in every receipt.
- `scripts/verify-quint-model.py` — `scripts/verify-quint.sh:224,335,861,999,1370` runs
  `python -I -B scripts/verify-quint-model.py` for `files`, `lists`, `mutants`, `cut`,
  `partition`, `same`, `digests`, `patch-digests`, `write-receipt` and `join`, and hashes
  its bytes as `helper` in every receipt.
- `scripts/install-apalache.sh` — `Justfile:95-96` runs it for `install-apalache`, and
  `Justfile:634` runs `sh scripts/install-apalache.sh --check -- "$@"` on every
  `just quint` call (called by `scripts/verify-quint.sh:351,610`). For `verify`,
  `check_mode` (`scripts/install-apalache.sh:272-310`) checks options, `QUINT_HOME`,
  `tools/quint/apalache.txt`, the installed CLI version and `DEFAULT_APALACHE_VERSION_TAG`,
  `.quint/apalache-dist-<v>/apalache` stamp/tree digest, pixi's `java` and exported bash
  functions.
- `scripts/install-quint-evaluator.sh` — `Justfile:106-107` runs it for
  `install-quint-evaluator`, and `Justfile:635` runs
  `sh scripts/install-quint-evaluator.sh --check -- "$@"` on every `just quint` call. For
  `verify`, `check_mode` (`scripts/install-quint-evaluator.sh:431-460`) checks `QUINT_HOME`,
  `tools/quint/evaluator.txt`, pixi's `node` platform, the installed CLI version,
  `QUINT_EVALUATOR_VERSION`, `config.js`/`binaryManager.js` lookup lines, and
  `.quint/rust-evaluator-<v>/` stamp and binary.
- `scripts/check-apalache-pin.sh` — called by `scripts/install-apalache.sh:82` inside
  `read_pin()`, which runs during `install-apalache` and on every `just quint verify`
  through `install-apalache.sh --check` (`scripts/install-apalache.sh:298`).
- `scripts/check-quint-evaluator-pin.sh` — called by `scripts/install-quint-evaluator.sh:99`
  inside `read_pin()`, which runs during `install-quint-evaluator` and on every
  `just quint verify` through `install-quint-evaluator.sh --check`
  (`scripts/install-quint-evaluator.sh:453`).
- `tools/quint/**` (`tools/quint/.npmrc`, `tools/quint/apalache.txt`,
  `tools/quint/evaluator.txt`, `tools/quint/package.json`, `tools/quint/package-lock.json`)
  — `Justfile:85-86` runs `npm ci --prefix tools/quint` reading `package.json`,
  `package-lock.json` and `.npmrc` into `tools/quint/node_modules/`; `Justfile:636`
  executes `tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js`;
  `scripts/install-apalache.sh:41,82-85`, `scripts/check-apalache-pin.sh:24,59,61`,
  `scripts/install-quint-evaluator.sh:47,99-101,139,143` and
  `scripts/check-quint-evaluator-pin.sh:28,137` read `apalache.txt`, `evaluator.txt`,
  `package.json` and `package-lock.json` on every `verify`.

#### Shared infrastructure (can alter local `just verify-quint`, shared with non-Quint work, verified by CI under T56; Stop 1 decides placement)

- `Justfile` — `Justfile:11` sets `PATH`, `:29` exports `QUINT_HOME := ".quint"`,
  `:85-86,95-96,106-107` define the Quint installers, `:542-570` define `verify-quint`,
  `verify-quint-part` and `verify-quint-join`, and `:633-636` define `quint` (both guards,
  cleared environment variables, prepending `.pixi/envs/default/lib/jvm/bin` to `PATH`,
  invoking `cli.js`). CI runs `verify-quint-part` and `verify-quint-join`
  (`.github/workflows/ci.yml:290-381`), never `verify-quint`, so nothing in CI runs the
  whole-run recipe's own `--whole` wiring at `Justfile:542-543`. Whole file: non-Quint
  recipe edits touch the same file (5 of the last 30 first-parent merges on
  `origin/quint-spec`, 2 of them without any model input).
- `pyproject.toml` — `pyproject.toml:16,21-22,40,45` pins `platforms`, `python`, `just`,
  `nodejs` and `openjdk` (Apalache's JVM via `Justfile:636`); furthermore
  `scripts/check-quint-evaluator-pin.sh:82-98` directly opens and parses `pyproject.toml`
  on every `just quint verify` via `scripts/install-quint-evaluator.sh:99,453` (lines
  `:110-121` of `check-quint-evaluator-pin.sh` read `$pin`, the evaluator pin file,
  against those platforms). Gate 2 (`just lock-check`, `Justfile:197`) already runs
  `scripts/check-quint-evaluator-pin.sh` offline inside `just check`, catching
  platform-list mismatches without `verify-quint`, while an `openjdk` or `nodejs` bump
  passes `just check` and reaches `verify-quint` (and CI's Quint jobs). Shared with every
  pixi tool pin and `[tool.biscuit-games-tooling].recipes` (1 of the last 30 first-parent
  merges, alongside model inputs).
- `pixi.lock` — `Justfile:11,149,636`; after `just sync` or `just initialize`, installs
  the exact `python`, `just`, `nodejs` (`.pixi/envs/default/bin/node`, checked at
  `scripts/install-quint-evaluator.sh:113-127`) and `openjdk`
  (`.pixi/envs/default/lib/jvm/bin/java`, checked at `scripts/install-apalache.sh:43,224,303`).
  Changes on any non-Quint pixi dependency bump too (0 of the last 30 first-parent merges).
- `.gitattributes` — `.gitattributes:1` (`* text=auto eol=lf`) governs checkout line
  endings of `quint/**` and `scripts/verify-quint*`, affecting file digests and exact-context
  `git apply` of mutant patches (`scripts/verify-quint.sh:228-232,967-995`; 0 of the last
  30 first-parent merges).
- `.gitignore` — `.gitignore:76-81` ignores `/tools/quint/node_modules/`, `/.quint/` and
  `/_apalache-out/`. `verify-quint` writes `_apalache-out/` (`Justfile:537`); dropping
  those entries leaves a worktree dirty for `just check-clean` and `git ls-files --others`
  after a local verification run (0 of the last 30 first-parent merges).
- `tools.txt` and `tools-source.txt` — `Justfile:11` puts `.tools/bin` ahead of `/usr/bin`
  on `PATH`, and `Justfile:71-72` installs crates from both files into `.tools/bin` during
  `just initialize` / `just install-tools`. Unlike CI's `pixi-only` Quint jobs, a local
  worktree populates `.tools/bin`, so an entry installing a binary that shadows a bare
  command the Quint scripts invoke (`git`, `cmp`, `sed`, `awk`, `grep`, `tr`, `wc`,
  `mktemp`, `date`, `tail`, `lsof`, `tar`, `curl`, `sha256sum`/`shasum`, `find`) could
  alter a local run. Today's pins (`cargo-hack`, `cargo-release`, `cargo-fuzz`, `rustqual`)
  shadow none of them (0 of the last 30 first-parent merges).

#### CI-only and non-verifier paths (non-exempt in CI, cannot alter local `just verify-quint`; `[defer-to-ci]`)

- `.github/**` (`.github/workflows/ci.yml`, `.github/actions/setup/action.yml`, other
  workflows and `.github/copilot-instructions.md`) — zero references in any local Quint
  recipe (`Justfile:85-108,542-570,633-636`) or Quint script; executed only by GitHub
  Actions.
- Classifier, its lists and its tests: `scripts/ci_quint_exempt.py`,
  `scripts/quint-exempt-paths.txt`, `scripts/quint_needed.py`,
  `scripts/quint-local-paths.txt` and `scripts/tests/**` — read only by `just ci-changes`,
  `just quint-needed` and `just test-ci-changes` (`Justfile:696-703`); never opened by
  `verify-quint*`, `quint` or the Quint installers.
- Other scripts in `scripts/` never invoked by `verify-quint*`, `quint` or the Quint
  installers:
  - `scripts/check-effects.sh` (`Justfile:447`, gate 8 only);
  - `scripts/check-quint.sh` (`Justfile:525`, gate 21 `typecheck` only; never called by
    `verify-quint*`);
  - `scripts/check-smolvm-pin.sh`, `scripts/install-smolvm.sh`, `scripts/smolvm.sh`
    (`Justfile:128,198,648,656`, macOS smolvm only);
  - `scripts/check-quint-studio-pin.sh`, `scripts/install-quint-studio.sh`,
    `scripts/studio.sh` (`Justfile:141,199,672`, macOS Quint Studio only);
  - `scripts/diagrams.py` (`Justfile:505,680`, `.pre-commit-config.yaml:57`, handbook SVGs
    only);
  - `scripts/shell_fences.py` (`.pre-commit-config.yaml:188`, ticket shell fences only);
  - `scripts/initialize.sh` (`Justfile:42`, first-run bootstrap calling `just install-quint`,
    `just install-apalache` and `just install-quint-evaluator` at `:45,51,57`; never called
    by `verify-quint*` or `quint`, whose own guards at `Justfile:634-635` refuse to run
    `verify` without matching stamped installs).
- `tools/smolvm/**` (`tools/smolvm/smolvm.txt`) and `tools/quint-studio/**` (`Smolfile`,
  `git-wrapper.sh`, `provision.sh`, `snapshot.txt`, `studio.txt`) — read only by the
  smolvm and Quint Studio recipes (`Justfile:128,141,198-199,648,672`); never read by
  `verify-quint*`, `quint` or the Quint installers.
- Non-Quint root configs left non-exempt in CI:
  - `.config/**` (`.config/nextest.toml`) — cargo-nextest config only;
  - `.editorconfig` — editor and `editorconfig-checker` config (`.pre-commit-config.yaml:132-134`;
    `.editorconfig:34` notes `editorconfig-checker` skips `*.patch`, and no runtime Quint
    tool reads `.editorconfig`);
  - `.pre-commit-config.yaml` and `.pre-commit-fix.yaml` — prek hook configs only
    (`Justfile:211-212,334-335,403-404`);
  - `rust-toolchain.toml` — rustup Rust compiler pin (`Justfile:52,56`; Quint's Rust
    evaluator is a prebuilt archive installed by `scripts/install-quint-evaluator.sh`, not
    compiled locally).

#### Paths that do not exist yet but a local tool would read (unclassified → `verify-quint=true`)

Under Stop 0's three-class design, every path below belongs to none of `ci-exempt`,
`[defer-to-ci]` or `[run-local]`, so it automatically prints `verify-quint=true`
(`unclassified <path>`) — and if tracked in Git, also fails gate 22's tracked-file
completeness test until classified:

- **`.apalache.json`:** root configuration file Apalache reads when `just quint verify`
  starts from the repository root (`docs/decisions/0028-ci-quint-exempt-paths.md:58,65`).
  (Apalache also reads `~/.tlaplus/apalache.json` outside the repository, which decision
  0028 states as a limit.)
- **A tracked `.quint` or `.quint/**`:** `Justfile:29` exports `QUINT_HOME := ".quint"`,
  and `scripts/install-apalache.sh:77,112-123` and
  `scripts/install-quint-evaluator.sh:94,234-245` read and validate Apalache, the Rust
  evaluator and their `.pachinko-stamp` files directly inside `.quint/`. (Gitignored
  local installs under `.quint/` are outside `git ls-files --others --exclude-standard`;
  a tracked or force-staged `.quint` entry appears in `git diff` and fails closed.)
- **A tracked `_apalache-out/**`:** Apalache writes run output under `_apalache-out/` in
  the repository root (`Justfile:537`, `.gitignore:81`); a tracked entry under
  `_apalache-out/` is simply unclassified (`verify-quint=true`; a collision is not
  certain).
- **`scripts/.gitattributes` and `tools/.gitattributes`:** Git applies per-directory
  `.gitattributes` to checked-out bytes of `scripts/verify-quint*`,
  `scripts/install-*.sh` and `tools/quint/**` (whereas `quint/.gitattributes` and
  `tools/quint/.gitattributes` are already covered by `quint/**` and `tools/quint/**`).
- **A bare file or symlink replacing `quint` or `tools/quint`:** `dir/**` rules match
  strictly deeper paths (`len(parts) > len(prefix)`), so a path literally named `quint` or
  `tools/quint` is unclassified and fails closed to `verify-quint=true`.
- **A tracked `.tools/**` or `.pixi/**`:** `Justfile:11,636` prepends
  `.pixi/envs/default/lib/jvm/bin`, `.pixi/envs/default/bin` and `.tools/bin` ahead of
  system `PATH`, so any tracked binary or wrapper under `.pixi/` or `.tools/` could shadow
  `java`, `node`, `python`, `just` or POSIX utilities invoked by `verify-quint`.
- **Root `package.json`, `node_modules/**` or `tools/node_modules/**`:** Node's module
  resolution walks parent directories upward from
  `tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js` (`Justfile:636`) if a
  package is absent beneath `tools/quint/node_modules/`. (Root `.npmrc` was confirmed not
  read by `npm ci --prefix tools/quint` in T56 at `T56:1190-1193`, though as an
  unclassified root file it also fails closed.)
- **`.justfile` or `justfile`:** alternate filenames `just` searches alongside `Justfile`.
- **`.gitmodules` or any new Quint helper script under `scripts/` (such as QM10's planned
  `scripts/quint-traces.py`):** unclassified until explicitly placed in `[run-local]` or
  `[defer-to-ci]`.

#### Where the recipe could print `false` although something the local run reads changed

Four edge cases checked directly against the code:

1. **Shared infrastructure deferred to CI, including in the reuse form (`pyproject.toml`
   parsed on every `verify` by `scripts/check-quint-evaluator-pin.sh`) — Question for
   Stop 1 (and, if deferred, an accepted limit decision 0028 must state).**
   `scripts/check-quint-evaluator-pin.sh:82-98` directly opens and parses `pyproject.toml`
   on every `just quint verify` (via `Justfile:635` and
   `scripts/install-quint-evaluator.sh:99,453`), and `Justfile`, `pixi.lock`,
   `.gitattributes`, `.gitignore`, `tools.txt` and `tools-source.txt` can also alter a
   local `just verify-quint` run. In particular, CI runs `verify-quint-part` and
   `verify-quint-join`, never `verify-quint`, so nothing in CI runs the whole-run recipe's
   own `--whole` wiring at `Justfile:542-543`, and CI's `pixi-only` Quint jobs do not
   install `tools.txt` or `tools-source.txt`. Over the last 30 first-parent merges on
   `origin/quint-spec` (`8d88f5c`, identical at `9fd59fc`), shared infrastructure moved in
   5/30 (`Justfile`: 5/30; `pyproject.toml`: 1/30; the other five: 0/30), and only 2/30
   without a model input (`9fd59fc` T36 and `7d99a4e` Quint Studio smolmachine, both
   `Justfile`-only). If Stop 1 places shared infrastructure in `[defer-to-ci]`, both branch
   mode and direct-comparison reuse skip those seven paths (gate 2 `just lock-check`
   catches `pyproject.toml` platform-list drift offline, and CI checks `Justfile`,
   `pyproject.toml`, `pixi.lock`, `.gitattributes` and `.gitignore` under T56), and
   decision 0028 states the limit plainly.

2. **An untracked file under `quint/` hidden by a gitignore (`.DS_Store`, a global ignore,
   or `.git/info/exclude`) or an empty directory under `quint/mutants/` — Accepted as a
   limit decision 0028 states.**
   `scripts/verify-quint-model.py:357-415` rejects unexpected entries in `quint/` and
   `quint/mutants/` (including `.DS_Store`, ignored files and empty subdirectories), while
   `git ls-files -z --others --exclude-standard` intentionally skips ignored files and
   empty directories. Per T68-1 triage, the verdict is about repository content (what is
   committed or could be): a gap that can only make a local run fail when nobody is making
   a run is a limit to state in decision 0028, not a hole to close, and overriding
   `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_NOSYSTEM` would turn a personal, globally ignored
   scratch file into an 80-minute run. `scripts/quint_needed.py` therefore drops any
   `os.scandir`/`os.lstat` walk of `quint/`, any second `git ls-files` over `quint/`, and
   any `GIT_CONFIG_NOSYSTEM`/`GIT_CONFIG_GLOBAL` overrides.

3. **Edits inside gitignored tool trees that local `verify-quint` executes
   (`tools/quint/node_modules/`, `.quint/`, `.pixi/`, `.tools/`) — Accepted as a limit
   decision 0028 states.**
   All four directories are gitignored (`.gitignore:36,42,76-77`), so Git diff and
   `git ls-files --others --exclude-standard` intentionally skip them. Checking what the
   runtime guards actually catch:
   - `.quint/`: `scripts/install-apalache.sh:186-219` (called at `:301-302`) and
     `scripts/install-quint-evaluator.sh:310-351` (called at `:457-458`) recompute the
     SHA-256 tree digest against `.pachinko-stamp` on every `just quint verify`, catching
     a lone in-place edit once `verify-quint` runs, but not a simultaneous tree+stamp
     rewrite (`docs/decisions/0021-project-managed-quint-cli.md:152-153,164-165`), and
     `quint-needed` itself does not inspect `.quint/`.
   - `tools/quint/node_modules/`: `scripts/install-apalache.sh:92-108` and
     `scripts/install-quint-evaluator.sh:156-220` check symlinks, `package.json` `version`,
     and specific lookup lines, not all loaded JS modules (`0021:166-171`, `Justfile:622-625`);
     an untracked in-place JS edit without editing `tools/quint/package-lock.json` is
     unseen by `quint-needed`.
   - `.pixi/` and `.tools/`: `install-apalache.sh:223-226` checks only that pixi's `java`
     is executable, `install-quint-evaluator.sh:113-128` checks only `node` path and
     platform, and nothing hashes `.pixi/` or `.tools/bin` (which `Justfile:11` puts on
     `PATH`). An untracked binary dropped in `.tools/bin/` or a stale local install after
     pulling a lockfile bump without re-running `just sync` / `just install-*` is invisible
     to `quint-needed`.
   (Conversely, any *tracked* or force-staged file inside `.quint/`, `.pixi/` or `.tools/`
   appears in `git diff` and fails closed as `unclassified`, and any tracked change under
   `tools/quint/**` is in `[run-local]`.) Decision 0028 states explicitly that
   `just quint-needed` classifies repository content visible to Git, not the contents or
   freshness of gitignored tool installs, whose integrity stays owned by decision 0021's
   runtime guards and CI's fresh-runner installs.

4. **Merging the base moves the merge base past the base's own `quint/` commits — Closed by
   design for branch+base combined models (via direct-comparison reuse against `C` and
   branch-mode diffing), and accepted as a limit decision 0028 states for an unverified
   base.**
   Suppose branch `B` forked from `<base>` at `M0`, `<base>` advances to `M1` with a
   `quint/` commit, and `B` merges `M1` into `M2`:
   - *What `verify-quint=false` from branch mode means after the merge:*
     `merge-base(M1, M2)` moves to `M1`, dropping `M0..M1` from the diff. Printing
     `verify-quint=false` means **only** that `M2` has the same local Quint inputs as `M1`
     (`B` adds no local Quint change on top of `<base>`); it does **not** prove that `M1`
     itself was ever verified green.
   - *When a branch+base combined model IS caught (closed by design):* if `B` itself edited
     a local Quint input (say at commit `C`, verified before the merge) and then merges
     `M1` (which also edited `quint/`), forming a combined model at `M2`: branch mode
     diffs `M1..M2` and still sees `B`'s Quint change (`true`, unless `B`'s edit became
     byte-identical to `M1`'s, in which case `M2` equals `M1`), **and** direct tree
     comparison against `C` diffs `C`'s tree directly against `M2` and sees `M1`'s Quint
     change (`true`), invalidating `C`'s quote so the combined model must be re-verified.
   - *When nobody has verified the combined model (accepted limit decision 0028 states):*
     if two earlier PRs with Quint changes each passed CI against `M0` and merged
     sequentially into `<base>` without requiring branches to be up to date
     (`docs/reference/quality-gates.md:374`, `docs/decisions/0028-ci-quint-exempt-paths.md:173-178`),
     or a Quint edit was pushed directly to `quint-spec` (which has no `on.push` CI trigger
     in `.github/workflows/ci.yml:9-12` once PR #54 closes, `0028:43-50`), then `<base>`
     (`M1`) itself holds an unverified combined model. Any non-Quint branch `B` that merges
     `M1` sees `verify-quint=false` locally (and `quint=false` in CI) because `B` adds no
     Quint change over `M1`. Decision 0028 states that `verify-quint=false` proves only
     that this branch's local Quint inputs match `<base>`, never that `<base>`'s model is
     verified green (mirroring 0028's existing CI consequence at `:168-178`).

#### Limits decision 0028 will state (one sentence each)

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
- `verify-quint=false` in branch mode proves only that the branch's local Quint inputs
  match the base branch, not that the base branch itself was verified green (plus, if
  Stop 1 Q2 defers shared infrastructure to CI, that shared-infrastructure changes —
  including `Justfile:542-543`'s `--whole` wiring and local `.tools/bin` — are left to CI
  or review).

#### Fail-closed mechanics of `scripts/quint_needed.py` (simplified after T68-1)

Every failure or ambiguity prints `verify-quint=true\n` on stdout, one
line-separator-escaped `quint-needed: fallback: <why>\n` line on stderr, and exits `0`:

- Environment sanitisation: at startup, strips every `GIT_*` variable from `os.environ`
  once (git hooks export `GIT_DIR` and `GIT_INDEX_FILE`), then sets `GIT_OPTIONAL_LOCKS=0`
  and `LC_ALL=C`, so the helpers imported from `ci_quint_exempt` (which copy `os.environ`)
  are safe unmodified and `git diff` never refreshes or alters `.git/index`.
- Working directory check: verifies `git rev-parse --show-toplevel` succeeds and matches
  `os.path.realpath(os.getcwd())`, preventing a subdirectory invocation from mis-resolving
  `scripts/quint-exempt-paths.txt` or `scripts/quint-local-paths.txt`.
- Strict list validation: loads `scripts/quint-exempt-paths.txt` via
  `ci_quint_exempt.load_exempt_list` and `scripts/quint-local-paths.txt` under identical
  NUL/UTF-8/Unicode `Cc`/`Zl`/`Zp`/LF-only/exact-or-`dir/**` rules, requiring both sections
  present and non-empty and verifying pairwise whole-component disjointness across all
  three classes at runtime (any overlap falls back to `verify-quint=true`).
- Two modes:
  - **Branch mode:** checks `git rev-parse --is-shallow-repository` and falls back to
    `verify-quint=true` if exit code is non-zero or stdout is not `false`; rejects empty
    or `-`-prefixed revisions; resolves `<base>` and `HEAD` with
    `git rev-parse --verify --quiet <rev>^{commit}`; runs
    `git merge-base --all <base_sha> <head_sha>` and falls back if exit code is non-zero
    or the count of merge bases is not exactly 1; uses that merge base as `<ref>`.
  - **Direct tree-comparison (reuse) mode:** rejects empty or `-`-prefixed revisions;
    resolves `<commit>` with `git rev-parse --verify --quiet <commit>^{commit}`; uses
    `<commit_sha>` directly as `<ref>` with no merge base and no ancestry test.
- Change-set union: strictly three NUL-delimited Git reads (requiring exit `0`, trailing
  NUL when non-empty, non-empty chunks, valid UTF-8), and nothing else:
  1. `git -c diff.renames=false diff -z --no-renames --ignore-submodules=none --name-only --cached <ref>`,
  2. `git -c diff.renames=false diff -z --no-renames --ignore-submodules=none --name-only <ref>`,
  3. `git ls-files -z --others --exclude-standard`.
- Only when every check succeeds and every changed path is in `ci-exempt` or
  `[defer-to-ci]` (or 0 paths changed) does it print `verify-quint=false\n`. Any unexpected
  exception in `main()` is caught and emits `verify-quint=true\n` with a fallback reason.
- Callers use ONE canonical conditional so empty output, a crash or a non-zero exit never
  reads as a skip:
  `if v=$(just quint-needed <mode> <rev>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi`

#### Policy options queued for Stop 1 (seven questions)

Stop 0 settled `docs/specs/**` (untouched `scripts/quint-exempt-paths.txt` skips it, so
neither the `docs/specs` question nor a three-valued verdict is put). Stop 1 puts seven
questions to the maintainer: (Q1) whether a local run is owed exactly when the recipe says
so; (Q2) shared infrastructure (`Justfile`, `pyproject.toml`, `pixi.lock`,
`.gitattributes`, `.gitignore`, `tools.txt`, `tools-source.txt`), including that CI never
runs `Justfile:542-543`'s `--whole` wiring, its effect on reuse, and the 30-merge counts;
(Q3) comment- and whitespace-only edits to the model; (Q4) when a quoted run stands, with
direct tree comparison; (Q5) the structural `scripts/shell_fences.py` guard (canonical
conditional only, cannot see `.scratch/`, and handling of `T60:601` and `T67:147`);
(Q6) the Quint-work `<important>` block in `AGENTS.md`; and (Q7) the spelling of both
forms and the stdout verdict.

- **T68-1 review outcome:** Reviewed by Codex (`gpt-6.2-sol`, two lenses) and triaged by
  the manager; all accepted findings are folded into the simplified plan and trace above
  (full review record written by the manager under Adversarial reviews).

### Stop 1's rulings (step 2)

Ruled by the maintainer on 2026-12-15 (after merging `origin/quint-spec` at `8d88f5c` into
this branch as `4513121`, bringing `T70`, `T71` and `T72` into the tree):

- **Q1 (local runs owed):** "owed exactly when the recipe prints `true`."
- **Q2 (shared infrastructure):** "option 1 (all seven shared files in `[defer-to-ci]`, for
  both modes) PLUS a pin test: a test in `test_quint_needed.py` that fails if the
  `Justfile`'s `verify-quint` recipe no longer has its exact header and body line,
  `sh scripts/verify-quint.sh --whole "$1"`, since CI runs only the parts and the join.
  `0028` states what is left to review: `tools.txt` and `tools-source.txt` binaries on
  `PATH`, which CI's `pixi-only` jobs do not install."
- **Q3 (comment/whitespace edits under `quint/`):** "yes, a comment or whitespace edit
  under `quint/` is in."
- **Q4 (when a quoted run stands):** "option 1, direct comparison with `C`'s tree, no
  ancestry test."
- **Q5 (regression guard):** "a simpler guard than option 1. In `scripts/shell_fences.py`,
  in an in-scope `sh` or `bash` fence, a non-comment line that runs the exact recipe
  `just verify-quint` (not `-part`, not `-join`, not inside a quoted argument such as an
  `rg` pattern) must be the canonical ONE-LINE conditional, matched as text:
  `if v=$(just quint-needed branch|tree REV) && [ "$v" = "verify-quint=false" ]; then echo ...; else just verify-quint; fi`,
  optionally followed by `; echo "exit $?"` or an `rc` form. No multi-line form, no comment
  check, no structural parser. Make sure the exit status printed is the real one of
  `just verify-quint`. `T60` alone is exempt, by file name, and only while it is not `done`,
  with a comment saying to remove it; `T67` passes as it is. Tests for it go in a new
  `scripts/tests/test_shell_fences.py`, run by `just test-ci-changes` or wherever you can
  justify; pass and fail fixtures."
- **Q6 (`AGENTS.md` block):** "a block of its own in `AGENTS.md`."
- **Q7 (spelling of both forms):** "option 1: `just quint-needed branch BASE` and
  `just quint-needed tree COMMIT`; a missing or unknown word prints `true`."
- **`T70`:** "rewrite its Quint-run lines (line 915 and the prose that anticipates T68) if
  it still has no branch; none was listed just now." Confirmed after `git fetch origin`: no
  branch for `T70` exists on `origin`.

### Decision (step 3)

- Amended `docs/decisions/0028-ci-quint-exempt-paths.md` with a dated 2026-12-15 section
  ("Amendment of 2026-12-15: local Quint verification") recording Stop 0 and Stop 1's
  rulings, the three-class layout, both modes, the canonical one-line conditional and
  `scripts/shell_fences.py` guard, direct-comparison reuse, all accepted limits (one
  sentence each, including `tools.txt`/`tools-source.txt` on local `PATH`), the `Justfile`
  `verify-quint` pin test and the local maintenance rule. `0036` stays unused.
- Added a dated 2026-12-15 note under "A specification change carries the model." in
  `docs/decisions/0022-quint-model-of-the-queue.md` pointing to decision `0028`'s amendment.
- Updated decision `0028`'s summary sentences in `docs/decisions/README.md`.

### Red tests, then green (step 4)

#### Red tests at `d81e1212dc56aefcf6d9e216632bb50bcbd6617d`

Added `scripts/tests/test_quint_needed.py` (26 tests covering exact pin of
`scripts/quint-local-paths.txt`, whole-path-component disjointness across all three classes,
tracked-file completeness over `git ls-files`, `Justfile` `verify-quint` header and body
pin, polluted `GIT_DIR`/`GIT_INDEX_FILE` stripping, `.git/index` byte invariance, exact
stdout bytes, every fail-closed fallback including shallow repos, clean/dirty/untracked/renamed
states, prefix near-misses, non-ASCII/tab filenames, `branch` merge-base mode and `tree`
direct-comparison reuse mode) and `scripts/tests/test_shell_fences.py` (8 tests covering
canonical one-line pass fixtures, `verify-quint-part`/`-join` and quoted-arg/comment pass
fixtures, `done`-ticket skip, temporary `T60` exemption, bare and broken conditional fail
fixtures, `CONVENTIONS.md` guard, and real `sh`/`bash` exit-status propagation).

Before implementing `scripts/quint_needed.py`, `scripts/quint-local-paths.txt` or the guard
in `scripts/shell_fences.py`, running the new tests at
`d81e1212dc56aefcf6d9e216632bb50bcbd6617d`:

- `python3 -B -m unittest scripts/tests/test_quint_needed.py`: `Ran 26 tests in 3.702s`,
  `FAILED (failures=65, errors=3)`, `exit 1` (missing `scripts/quint_needed.py`, missing
  `scripts/quint-local-paths.txt`, `ModuleNotFoundError: No module named 'quint_needed'`).
- `python3 -B -m unittest scripts/tests/test_shell_fences.py`: `Ran 8 tests in 2.384s`,
  `FAILED (failures=14)`, `exit 1` (missing `check_verify_quint` and guard).
- Combined `python3 -B -m unittest scripts/tests/test_quint_needed.py scripts/tests/test_shell_fences.py`:
  `Ran 34 tests in 6.156s`, `FAILED (failures=79, errors=3)`, `exit 1`.

#### Green implementation at `4fda8bdc8cccc535d5aa79e9dc18cbc37de8fefa` and `414e82e2baa75fbba2a8b876617e4c160f29c2b3`

Implemented:

- `scripts/quint-local-paths.txt`: 8 `[run-local]` entries and 31 `[defer-to-ci]` entries,
  pairwise disjoint from untouched `scripts/quint-exempt-paths.txt` and partitioning every
  tracked file in `git ls-files`.
- `scripts/quint_needed.py`: 226 lines (comparable to `scripts/ci_quint_exempt.py`'s 220
  lines), standard library only, reusing `ci_quint_exempt` helpers. On the first green run,
  `test_index_file_bytes_unchanged_after_run` caught that Git 2.56.1's `git diff --name-only`
  refreshes `.git/index` after a tracked file's mtime changes even under
  `GIT_OPTIONAL_LOCKS=0`; adding `-c diff.autorefreshindex=false` alongside
  `GIT_OPTIONAL_LOCKS=0` keeps `.git/index` strictly byte-for-byte unchanged in both `branch`
  and `tree` modes (recorded in decision `0028`).
- `scripts/shell_fences.py`: added `VERIFY_QUINT_EXEMPT_TICKETS` (`T60` only, with removal
  comment), `EXACT_VERIFY_QUINT_RE`, `CANONICAL_VERIFY_QUINT_RE` (hardened in
  `414e82e2baa75fbba2a8b876617e4c160f29c2b3` to reject command-substitution parentheses inside
  double-quoted `REV`), `unquoted_code` and `check_verify_quint`.
- `Justfile`: added `quint-needed mode="" rev="" ci_list=... local_list=...` and updated
  `test-ci-changes` to name all three test files explicitly with `python -B -m unittest`
  (`ci-changes` untouched).

Green run at `4fda8bdc8cccc535d5aa79e9dc18cbc37de8fefa`:
`python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py scripts/tests/test_quint_needed.py scripts/tests/test_shell_fences.py`
-> `Ran 56 tests in 21.238s`, `OK`, `exit 0`.

Green run after step 5 at `f386e0fb854487609a97e06e5d2b0c2985919871`:

```text
........................................................
----------------------------------------------------------------------
Ran 56 tests in 22.154s

OK
exit 0
```

### The rules (step 5)

Updated in `f386e0fb854487609a97e06e5d2b0c2985919871`:

- `AGENTS.md`: updated the `docs/specs/` block to point to the Quint block, and added the
  dedicated `<important if="you are changing anything under quint/, the Quint scripts or the Quint pins">`
  block with the canonical one-line conditional and `tree <commit>` reuse rule (Stop 1 Q6).
- `.agents/skills/spec-change/SKILL.md`: rewrote step 8 body to route local
  `just verify-quint` through `just quint-needed` and the canonical conditional; frontmatter
  unchanged and still identical to `.claude/skills/spec-change/SKILL.md` and
  `.codex/skills/spec-change/SKILL.md`.
- Handbook: `docs/how-to/work-with-the-specs.md` (step 6 and "Verify the Quint model"),
  `docs/how-to/develop-locally.md` (`verify-quint` paragraph), `docs/reference/commands.md`
  (outside-the-gate list, new `just quint-needed` row, updated `just test-ci-changes` row),
  `docs/reference/quality-gates.md` (gate 22 row, "Outside the gate", "When a gate fails",
  and `shell-fences` hook row), `docs/reference/configuration.md`
  (`scripts/quint-local-paths.txt` and `scripts/quint_needed.py` rows), and
  `docs/project/repository-map.md` (`scripts/` row).
- `tickets/CONVENTIONS.md` §11: added the `**The Quint verification.**` bullet (canonical
  one-line conditional, `scripts/shell_fences.py` guard, direct-comparison reuse via
  `just quint-needed tree HEAD` and `just quint-needed tree <C>`) and its carve-out note in
  `**Quoted evidence names its commit.**`.
- Open unbranched tickets (Quint-run lines only):
  - `tickets/T39-decide-q2-q6.md`: step 7 (`:308-312`).
  - `tickets/T70-trace-context-propagation.md`: step 3 (`:596-599`), Acceptance criteria
    (`:816-822`), Verification prose (`:878-882`) and Verification bash fence (`:920`,
    canonical one-line conditional with `; rc=$?; echo "verify-quint: exit $rc"`).
  - `.scratch/quint-model/QM06-*.md` to `QM13-*.md`: shared rule 11 (all eight, plus
    `QM13` Context shared rule 11), untouched-tree baselines (reusing a standing quoted base
    run via `just quint-needed tree <commit>` so baseline wall time / last lines are
    preserved, running only where none stands), whole-run steps (including `QM06`/`QM07`
    bound-adjustment reruns, `QM08` step 6, `QM09` step 7, `QM10` step 5, `QM13` steps 8
    and 11), and Verification fences (`QM06`–`QM11`, `QM13`). Preserved untouched:
    `QM11`'s deliberate red controls (`QM11:599-605`, `QM11:797-812`) and `QM06`–`QM09`'s
    deliberate red-failure step runs.

#### Step 5 ripgrep audit

The search's output is quoted once, at `4bfc121`, under "Verification output (step 7)".

Classification of all 16 hits (zero hits carry a trigger of their own):

| Location | Class | Reason |
| --- | --- | --- |
| `tickets/CONVENTIONS.md:780` | Rule (names `quint-needed` below) | Points to the `**The Quint verification.**` reuse carve-out |
| `tickets/CONVENTIONS.md:783` | Rule (names `quint-needed`) | States local `just verify-quint` is owed only when `just quint-needed` prints `verify-quint=true` |
| `tickets/CONVENTIONS.md:787` | Rule (names `quint-needed`) | Describes the `scripts/shell_fences.py` guard requiring the canonical conditional |
| `tickets/CONVENTIONS.md:789` | Rule (names `quint-needed`) | Explains fail-closed exit status of the canonical conditional |
| `tickets/CONVENTIONS.md:793` | Rule (names `quint-needed`) | The canonical one-line conditional itself |
| `tickets/CONVENTIONS.md:796` | Rule (names `quint-needed`) | Direct-comparison reuse rule (`just quint-needed tree HEAD` and `tree <C>`) |
| `AGENTS.md:65` | Rule (names `quint-needed`) + descriptive | Routes local `just verify-quint` through `just quint-needed` (canonical conditional + `tree <commit>` reuse), then states install prerequisites and per-run free port |
| `.agents/skills/spec-change/SKILL.md:17` | Rule (names `quint-needed`) + descriptive | Routes local `just verify-quint` through `just quint-needed` (canonical conditional + `tree <commit>` reuse), then describes what it checks and its install prerequisites |
| `docs/how-to/develop-locally.md:190` | Descriptive | Describes what `just verify-quint` runs |
| `docs/how-to/develop-locally.md:199` | Descriptive | States install prerequisites (`install-apalache`, `install-quint-evaluator`) |
| `docs/how-to/develop-locally.md:204` | Rule (names `quint-needed`) | States local `just verify-quint` is owed only when `just quint-needed` prints `verify-quint=true` |
| `docs/how-to/work-with-the-specs.md:39` | Rule (names `quint-needed`) | Step 6: run `just verify-quint` only when `just quint-needed` prints `verify-quint=true` |
| `docs/how-to/work-with-the-specs.md:55` | Rule (names `quint-needed`) | States local `just verify-quint` is owed exactly when `just quint-needed` prints `verify-quint=true` |
| `docs/how-to/work-with-the-specs.md:61` | Rule (names `quint-needed`) | The canonical one-line conditional itself |
| `docs/how-to/work-with-the-specs.md:118` | Descriptive | Explains that `just verify-quint` (whole) produces a verdict rather than a part receipt |
| `docs/how-to/work-with-the-specs.md:122` | Descriptive | Explains free-port allocation per `verify` run |

#### Live classifier and `shell_fences.py` checks at `f386e0fb854487609a97e06e5d2b0c2985919871`

Run directly through `python3 -B` (`just`, `pixi`, `prek`, `shellcheck` and `actionlint`
are absent in this cloud sandbox; `just test-ci-changes`, `just check-agents`,
`just check-docs`, `just lint` and `just check` wait for the manager):

```text
# tree HEAD (clean committed tree)
quint-needed: no changed paths
verify-quint=false
exit 0
# branch 4192adb (positive control: Quint diff)
quint-needed: model input quint/mutants/qm03-claim-ignores-held-lease.patch
verify-quint=true
exit 0
# branch 0000000000000000000000000000000000000000 (missing commit fallback)
quint-needed: fallback: base commit 0000000000000000000000000000000000000000 does not resolve
verify-quint=true
exit 0
# branch origin/quint-spec (T68's own diff)
quint-needed: all 29 paths skipped (23 ci-exempt, 6 deferred to CI)
verify-quint=false
exit 0
# missing mode fallback
quint-needed: fallback: unknown mode <empty> (expected 'branch' or 'tree')
verify-quint=true
exit 0
# canonical conditional on branch origin/quint-spec
quint-needed: all 29 paths skipped (23 ci-exempt, 6 deferred to CI)
verify-quint: not owed
exit 0
# scripts/shell_fences.py over all 60 tickets/*.md (with temporary stub shellcheck)
shell-fences: checked 11 fences across 9 in-scope files (51 done skipped)
exit 0
```

### Adversarial reviews (T68-1, T68-2)

Run by the manager with Codex `gpt-6.2-sol` (`codex exec -s read-only`), the model the
maintainer named for this ticket and the one §14 prints, one reviewer for conformance and
one for breakage at each checkpoint. The manager, who wrote neither the change nor the
reviews, triaged. The builder was a remote Gemini agent (`gemini-4-neon-xhigh`).

- **T68-1**, over the plan and the trace at `e2092bf`: 22 findings. Accepted: drop the
  filesystem walk of `quint/` and the Git configuration overrides; strip inherited `GIT_*`;
  fall back in a shallow repository; one conditional that never reads a crash as a skip;
  compare a quoted run with its commit directly, with no ancestry test; keep a baseline
  time in QM06 and QM13; add the whole runs the inventory missed. Put to Stop 1: CI never
  runs the `--whole` line. Rejected: bytes Git normalises or is told to ignore, symlinked
  inputs, and demoting a path in the pinned list. The first cannot change what is
  committed, and the other two are visible, reviewed edits.
- **T68-2**, over the diff at `581ddb4`: 22 findings. One was a hole: a model edit in
  `HEAD` whose reversal is staged was read as no change. `754f866` adds the comparison with
  `HEAD`, with a test in each mode. Also accepted: the guard read nothing inside double
  quotes and passed a wrong exit report; the `Justfile` pins missed extra lines; QM fences
  could read an old log; several sentences in 0028 and the handbook. Rejected: this
  ticket's Verification block ends 0 (it prints each status, as §11 asks), the QM fences do
  not print a failing status (`set -e` ends them with it), and the QM baselines as a
  trigger of their own (they run only where `quint-needed tree` finds no run that stands).
- **T68-2, second round**, over the fixes at `ab91166`: 7 findings, the last round §14
  allows. Accepted in `bfb3e88`: an unset `base` in QM09, QM10 and QM13 started the whole
  run, and two sentences. Rejected: a demoted list entry (as above), a second recipe
  definition under `allow-duplicate-recipes`, and a `#` inside nested quotes that hides a
  call from the guard, each needing an edit no honest author would make by accident.
- **Separate triage of the rejections.** The manager had designed the guard and the pin, so
  a fresh Claude subagent judged every rejection and reviewed `bfb3e88`, which the manager
  wrote. It upheld 12, found no error in `bfb3e88`, and overturned one: the QM06 to QM09
  fences could not pass when a standing run is reused. `00364d1` adds the reuse form beside
  each; the two lines, against a stub `just`, exit 0 on `false` and 1 on `true` or an unset
  `standing`. No reviewer has read `00364d1`.
- The verdicts are in `ai_tmp/review/T68-1/verdicts.md`, `ai_tmp/review/T68-2/verdicts.md`
  and `ai_tmp/review/T68-2/triage-rejections.md`.

### Verification output (step 7)

Red, then green, for the T68-2 fixes. At `119f6b4`, the new tests without the fixes:

```text
Ran 39 tests in 20.433s

FAILED (failures=10)
exit 1
```

The ten are the staged rollback in both modes, an unborn `HEAD` in `tree` mode, and seven
guard cases. All pass below.

The Verification block, run by the manager at `4bfc121`, the merge of `origin/quint-spec`
at `394122c` (QM23's closing notes). As printed, except that the long outputs of `check-agents`,
`check-docs`, `lint` and `check` are cut to their last lines, marked `[...]`:

```text
python -B -m unittest scripts/tests/test_ci_quint_exempt.py scripts/tests/test_quint_needed.py scripts/tests/test_shell_fences.py
.............................................................
----------------------------------------------------------------------
Ran 61 tests in 35.754s

OK
exit 0
quint-needed: no changed paths
verify-quint=false
exit 0
quint-needed: model input quint/mutants/qm03-claim-ignores-held-lease.patch
verify-quint=true
exit 0
quint-needed: fallback: base commit 0000000000000000000000000000000000000000 does not resolve
verify-quint=true
exit 0
quint-needed: all 31 paths skipped (25 ci-exempt, 6 deferred to CI)
verify-quint=false
exit 0
quint-needed: all 31 paths skipped (25 ci-exempt, 6 deferred to CI)
verify-quint: not owed
exit 0
AGENTS.md:65:Run `just check-quint` (gate 21, offline, typechecks every `.qnt` module). Local `just verify-quint` is owed exactly when `just quint-needed` prints `verify-quint=true` (decision 0028, amended 2026-12-15); use the canonical one-line conditional so empty output, a crash or a non-zero exit never reads as a skip: `if v=$(just quint-needed branch <base>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"` (or `tree <commit>` when reusing a quoted green run whose `just quint-needed tree HEAD` printed `verify-quint=false` beside the run and whose inputs were not edited while it ran; `tickets/CONVENTIONS.md` §11). In a fresh worktree `just check-quint` needs `just install-quint`, and `just verify-quint` also needs `just install-apalache` and `just install-quint-evaluator`, network recipes too. A `just quint verify` run by hand uses port 8822, so never run one in two worktrees at once; `just verify-quint` and `just verify-quint-part` each pick a free port of their own for each run.
tickets/CONVENTIONS.md:780:  replace it, with one carve-out for `just verify-quint` (below). CI evidence names the run
tickets/CONVENTIONS.md:783:- **The Quint verification.** Local `just verify-quint` is owed in a ticket's steps and
tickets/CONVENTIONS.md:787:  `just verify-quint` (not `-part`, not `-join`, not inside a single-quoted argument) must
tickets/CONVENTIONS.md:789:  reads as a skip and the exit status printed is `just verify-quint`'s real one (enforced by
tickets/CONVENTIONS.md:793:  `if v=$(just quint-needed branch <base>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"`
tickets/CONVENTIONS.md:796:  `just verify-quint` run at commit `C` stands for a later tree (across a §14 fix round,
docs/how-to/develop-locally.md:190:`just verify-quint` runs the model's checks in full: for each instance at the bound
docs/how-to/develop-locally.md:199:`verify` (needing `just install-quint` alone). `just verify-quint` and
docs/how-to/develop-locally.md:204:`scripts/quint-exempt-paths.txt`), and `just check` runs none of them. Locally, `just verify-quint` is owed only when `just quint-needed` prints
.agents/skills/spec-change/SKILL.md:17:8. If the change touches a rule, an invariant or a guarantee the Quint model has, update `quint/pachinko.qnt` in the same change. The model is derived from the specification and never leads it; its header lists what it does not model yet, and `docs/decisions/0022-quint-model-of-the-queue.md` holds the rules it moves under. Then run `just check-quint`, which typechecks every module under `quint/` with the pinned Quint CLI, runs the offline helper unit tests under `scripts/tests/`, and runs no `verify`; it is a gate inside `just check` and not a hook. Local `just verify-quint` (which verifies the model at the bounds in `quint/verify.txt`, reaches each rule's witness and checks that each mutant under `quint/mutants/` is caught; outside `just check`) is owed only when `just quint-needed` prints `verify-quint=true` (`docs/decisions/0028-ci-quint-exempt-paths.md`): run `if v=$(just quint-needed branch <base>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"` (or `tree <commit>` when reusing a standing quoted run under `tickets/CONVENTIONS.md` §11). In CI, when any changed path sits outside `scripts/quint-exempt-paths.txt`, the `quint-part` matrix runs each part with `just verify-quint-part` and the `quint` job joins their receipts with `just verify-quint-join`, and the required `check` job needs both. In a fresh worktree `just check-quint` needs `just install-quint`, and `just verify-quint` also needs `just install-apalache` and `just install-quint-evaluator`, each of which reaches the network.
docs/how-to/work-with-the-specs.md:39:   `just verify-quint` only when `just quint-needed` prints `verify-quint=true`
docs/how-to/work-with-the-specs.md:55:Local `just verify-quint` is owed exactly when `just quint-needed` prints
docs/how-to/work-with-the-specs.md:61:if v=$(just quint-needed branch origin/main) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
docs/how-to/work-with-the-specs.md:118:`just verify-quint-join` — or `just verify-quint`, which writes `whole.receipt` in its
docs/how-to/work-with-the-specs.md:122:Each `verify` that `just verify-quint` or `just verify-quint-part` makes runs on a free
exit 0
[...] just check-agents
exit 0
[...] just check-docs
exit 0
[...] just lint
exit 0
[...] just check
All checks passed and the worktree is unchanged.
exit 0
exit 0 (must print nothing)
```

No `just verify-quint` ran for this ticket, and none was owed. The commit after `4bfc121`
changes only this file.

### Handed back

None of the following files were edited by T68 because active branches or other lanes own
them (line numbers verified at `f386e0fb854487609a97e06e5d2b0c2985919871`, merged with
`origin/quint-spec` `8d88f5c`):

- **`tickets/T60-record-names-and-put-route.md`** (active branch exists; temporarily
  exempted by filename in `scripts/shell_fences.py` while not `done`):
  - line `472`: route `just verify-quint` through `just quint-needed` (decision `0028`,
    amended 2026-12-15);
  - line `574`: note `just verify-quint` is gated by `just quint-needed` (with any `tree`
    reuse verdicts quoted per `CONVENTIONS.md` §11);
  - line `601`: replace bare `just verify-quint; echo "exit $?"` in the Verification bash
    fence with the canonical one-line conditional
    `if v=$(just quint-needed branch <base>) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"`;
  - once line `601` is updated or `T60` marks `status: done`, remove
    `"T60-record-names-and-put-route.md"` from `VERIFY_QUINT_EXEMPT_TICKETS` in
    `scripts/shell_fences.py` (line `53`) and update or remove
    `test_t60_temporary_exemption_passes_and_other_ticket_fails` in
    `scripts/tests/test_shell_fences.py` (lines `122-131`).
- **`tickets/T67-quint-leg-ceiling.md`** (active branch exists; passes
  `scripts/shell_fences.py` as-is because line `147` is commented):
  - line `127`: replace "`just verify-quint` if `quint/` or the Quint scripts changed"
    with routing through `just quint-needed` (decision `0028`);
  - lines `146-147`: replace the commented `# If quint/ or the Quint scripts changed:` and
    `# just verify-quint; echo "exit $?"` lines in the Verification bash fence with the
    canonical one-line conditional on `just quint-needed branch <base>`.
- **In-flight branches that add a tracked file** under `scripts/` (outside `scripts/tests/`),
  `tools/` or the root: `just test-ci-changes` fails after the merge until the file is in
  `scripts/quint-local-paths.txt` and its pin test.

- **Line numbers that have moved on the owners' branches.** On T67's branch at
  `86e7c88` its lines are `148` and `167-168`, with a new mention at `388`.
- **`tickets/T70-trace-context-propagation.md`** (on hold; for whoever picks it up): lines
  `233-234`, `307`, `347` and `556` still give `mutant-shards=3` and 26 legs. QM23 made
  them 4 and 27. `origin/quint-spec` at `394122c` has the same stale text, and T68 changes
  only T70's Quint-run lines.

Two files Stop 0 handed back are closed. QM23 merged as `done` (pull requests #103 and #111), so its
ticket stays as it is. Nothing else was editing `.scratch/quint-model/README.md`, so the
merge `e5d5951` gave its shared rule 11 the wording `QM06` to `QM13` already have.

Note: `T46`, `T47`, `T52`, `T69`, `T72` and `QM23` are `done` and were left
untouched; `T71` has zero `verify-quint` references.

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
