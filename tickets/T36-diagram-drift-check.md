---
id: T36
title: "Diagram drift: a check that the committed SVGs match the script that draws them, and where that script lives"
status: done
depends_on: [T35]
parallel_with: [T33]
branch: ticket/t36-diagram-drift-check
estimated_size: S
---

# T36: Diagram drift: a check that the committed SVGs match the script that draws them, and where that script lives

## Context

T35 redrew decision 0020 at the maintainer's request (`tickets/T35-decide-q1-q2.md`,
hand-back, "Decision 0020 redrawn"). Four of its diagrams are SVG files that a script
draws, and nothing checks that the files and the script agree. This ticket picks a check,
lands it, and settles where the script lives. Line numbers are as of `be7caf3e03bfd8a4dd360470af150a697663e094`, the head
of pull request 49, T35's.

What exists at `be7caf3e03bfd8a4dd360470af150a697663e094`:

- `scripts/diagrams.py` draws `defect.svg`, `held-record.svg`, `lease-end.svg` and
  `positions.svg` into `docs/decisions/0020/`. It is standard-library Python, it owns
  each diagram's layout and words, and it writes every file on every run. It takes no
  arguments. Its output is deterministic: no timestamp, a fixed file order and fixed
  number formatting. `pyproject.toml` pins the interpreter to `python = "3.14.*"`.
- `just diagrams` (`Justfile` lines 420 to 424) runs `python scripts/diagrams.py`. The
  `Justfile`'s `PATH` puts the pixi environment's `python` first. The recipe writes, so
  it sits outside `just check`.
- `docs/reference/commands.md` line 100 is the recipe's row, and it says "nothing
  checks that the files match the script".
- `docs/decisions/0020-held-set-until-lease-ends.md` embeds the four files as
  `0020/<name>.svg`, and each image's alt text restates its diagram.

The gap: someone edits the script and does not rerun it, or edits an SVG by hand, and
`just check` stays green while the page and its source disagree. The reverse also goes
unseen: a stale SVG left behind when the script stops drawing it.

Facts that bear on the choice, checked at `be7caf3e03bfd8a4dd360470af150a697663e094`:

- `bg-validate-docs` registers and checks `docs/**/*.md` pages only (`validate_docs.py`
  line 279, in the installed `biscuit_games_tooling` package under
  `.pixi/envs/default/lib/python3.14/site-packages/`), and it checks that each link a
  page makes, the four SVG images included, names a file that exists, with exact case.
  No check reads an SVG's content against the script, and a `.py` or `.svg` under
  `docs/` needs no manifest entry. editorconfig-checker and typos read both through
  `just lint`.
- `just check` runs the `recipes` list in `pyproject.toml` (lines 45 onwards), twenty
  gates, then `check-clean`. A new gate would be gate 21, gates 1 to 20 keep their
  numbers, and `check-clean`, row 21 of the table in `docs/reference/quality-gates.md`
  (line 39), would become row 22. `docs/reference/commands.md` line 112 states the count.
- CI's `documents` job (`.github/workflows/ci.yml` lines 106 to 133) runs `just lint`,
  `just check-docs`, `just check-agents` and the two spec recipes, then
  `just check-clean`.
- Checks are read-only, and `just check` fails a recipe that changes the worktree
  (`AGENTS.md`; `tickets/CONVENTIONS.md` §11, "Green"). It compares each tracked file's
  mode and content hash before and after a recipe (`run_project_check.py` lines 49 to
  67), so a recipe that rewrites a file with the same bytes passes it. "Writes nothing"
  therefore needs its own evidence.
- `scripts/diagrams.py` derives its output folder from its own path (`ROOT` and `OUT`,
  near the top), writes with `Path.write_text`, and prints each path it writes.

## Goal

`just check` and CI fail when a committed SVG under `docs/decisions/` differs from what
its script draws, when a file a script draws is missing, when a folder holds an SVG its
script no longer draws, when an SVG under `docs/decisions/` has no script that draws
into its folder, and when no script is found at all. Each failure names the file and says
to run `just diagrams`. The check writes nothing. Generation and the check find their
scripts the same way, so a later decision's diagrams are checked without a new recipe.
The script lives where the maintainer chooses at step 2, and the four SVGs stay
byte-identical through any move. The handbook says what the check proves and where it
runs.

This ticket owns no specification rule and changes no file under `crates/`, `loadgen/`
or `docs/specs/`. It changes no diagram's content.

## Non-goals

- No change to what a diagram shows. Its words are T35's, checked against the
  specification there.
- No new dependency and no new tool: standard-library Python and the pinned interpreter
  only (decision 0007; `AGENTS.md`, invariant 9).
- No Mermaid conversion. The maintainer picked SVG for these four in T35.
- No generation at build or deploy time. GitHub renders committed files only, so the
  SVGs stay committed.
- No edit to decision 0020's page, whose image paths no option changes, nor to T35's
  hand-back, which records the script's path as it was.

## The choice for step 2

Two decisions are the maintainer's. The agent presents both, with the recommendations,
and stops for the answer.

**Where the script lives.**

| Option | For | Against |
| --- | --- | --- |
| (a) Stay at `scripts/diagrams.py` | The repository's tooling lives in `scripts/`; nothing moves | The drawings' source sits away from the SVGs it writes. A later decision's diagrams go in this file or in a second script under `scripts/`, either way named by hand |
| (b) Move to `docs/decisions/0020/diagrams.py` (recommended) | The source sits in the folder it writes, beside the SVGs and next to the decision page. A decision record is history, so the folder can be left alone as a unit. Scripts are found by the path `docs/decisions/*/diagrams.py`, with no list to keep | Python under `docs/`, which nothing else there is. A second decision with diagrams would copy the SVG helpers, so they move to a shared module then, not before |
| (c) Helpers in `scripts/`, drawings beside each record | No copied helpers | Two files to read for one diagram, and an import across the tree, for a second user that does not exist yet |

**The check.**

| Option | Where it runs | For | Against |
| --- | --- | --- | --- |
| (1) A `--check` mode, run by `check-docs` (recommended) | `just check` gate 15 and CI's `documents` job, both already | No new gate and no count to change; diagrams are documentation | `check-docs`'s rows in the two pages grow a clause |
| (2) A new recipe `diagrams-check` as gate 21 | `just check`; a new step in CI's `documents` job | The gate table names it on its own | `pyproject.toml`, the count and the `check-clean` row in two pages, and CI all change |
| (3) A local prek hook on the script and SVG paths | At commit, in `just lint` and CI | Fails before the commit lands | A third place names the paths. The hook needs `pixi run --frozen`, as the other script hooks do. In `just check` it adds nothing that (1) does not |
| (4) CI only | CI | Smallest change | Does not meet the Goal: a local `just check` stays green on a stale SVG. Choosing it hands the ticket back to the maintainer to rewrite the Goal and acceptance criteria first |

Under every option, the method is the same:

- **One discovery.** `just diagrams` and the check find their scripts through the same
  code: a glob under (b) or (c), the one script under (a). Finding no script is a
  failure, never an empty success; a shell glob that matches nothing stays literal, so
  the recipe tests for that.
- **One rendering.** Each diagram is drawn to bytes by one function, which the writer
  writes with `write_bytes` and the check compares with the file read in binary mode,
  so no newline or encoding conversion sits between them.
- **The comparison.** For each script, the check names every SVG in its folder that
  differs, is missing or is drawn by no diagram, and every SVG under `docs/decisions/`
  in a folder with no script. It opens nothing for writing, exits 1 if anything is named,
  and exits 0 only after comparing at least one file, printing how many.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `scripts/diagrams.py`, or `docs/decisions/0020/diagrams.py` after a move | shared, own lines | The `--check` mode, the shared rendering and discovery; the move only under (b) or (c), by `git mv`, with `ROOT` and `OUT` derived for the new place |
| `scripts/` (a helpers module) | new | Under (c) only |
| `docs/decisions/0020/*.svg` | shared, own lines | Unchanged in content; listed because the check reads them and the scratch breaks edit them |
| `Justfile` | shared, own lines | `diagrams` (lines 420 to 424) over the chosen discovery; under (1) a line in `check-docs`; under (2) a new `diagrams-check` |
| `pyproject.toml` | shared, own lines | Under (2) only, `"diagrams-check"` in `recipes` |
| `.pre-commit-config.yaml` | shared, own lines | Under (3) only, the local hook |
| `.github/workflows/ci.yml` | shared, own lines | Under (2), a step in the `documents` job; under (4), if the maintainer rewrites the Goal, the CI step |
| `docs/reference/commands.md` | shared, own lines | The `diagrams` row (line 100) loses "nothing checks"; the row of the recipe that runs the check; under (2), the count at line 112 |
| `docs/reference/quality-gates.md` | shared, own lines | What the check proves, in the row of the gate that runs it; under (2), a row 21 and `check-clean` as row 22 |
| `docs/project/repository-map.md` | shared, own lines | Added 2026-12-12: `diagrams.py` in the `scripts/` rows, which list every other script |
| `.agents/skills/fix-quality/SKILL.md` | shared, own lines | Added 2026-12-12: the `diagrams` hook and how to repair a mismatch |
| `tickets/README.md` | shared, own lines | T36's Status cell |
| `tickets/T36-diagram-drift-check.md` | ticket | `status:` and hand-back notes |

Every scratch break below, a second decision folder included, is reverted before the
next step and never committed.

## Steps

1. Create the worktree from `main` once T35 has reached it; T35 merges first into
   `wave-2-tickets`, through pull request 49 (`tickets/README.md`, "How to pick up a
   ticket"). If the maintainer wants T36 sooner, base it on `wave-2-tickets` after T35
   has merged there, and record that base in the hand-back. Run `just initialize` there
   (network, authorised by this step). Run `just check` on the untouched worktree and
   quote its last line, headed by its commit, as the baseline.
2. **The plan and the choice.** Use the `plan-change` skill. Read the files in Context
   and confirm the facts at the new base; record any that moved. Present "The choice for
   step 2" to the maintainer with the recommendations, (b) and (1), and **stop** for the
   answer. Record it, quoted and dated, in the hand-back.
3. **The move,** under (b) or (c) only, before any probe, because the probes run the
   chosen discovery. Move the script with `git mv`, so history follows it, derive
   `ROOT` and `OUT` for its new place, and point the `diagrams` recipe at the new path;
   step 5 replaces that path with the discovery. Run `just diagrams`: `git status
   --short` shows the move and the recipe edit and no change to an SVG, no new folder
   appears, and `git diff --stat -M HEAD` shows the script as a rename. Point the
   script's docstring, the recipe comment and the pages at the new path.
4. **Red first.** On a scratch break, change one word in a label the script draws to
   another correctly spelled word, so that typos cannot fail first, without rerunning the
   script. `just check` still ends green, which is the gap. Quote its last line. Keep the
   break.
5. **The check.** Use the `fix-quality` skill. Add the shared discovery, rendering and
   `--check` mode, then wire the check in as step 2 chose. Each probe below runs the
   diagram check on its own, by the recipe or the script's `--check`, not only the
   aggregate, because a missing embedded SVG also fails lychee and the documentation
   contract, and that failure would not prove the new check fired. Each failing probe
   quotes the check's output and exit status, and then shows the break still in place,
   unrewritten, by `git diff --stat` or `git status --short`.
   - Under the break from step 4, the check exits 1 and names the SVG that holds the
     label. Revert the break.
   - A hand edit: change one colour value in one SVG. The check names that file.
     Revert it.
   - An extra file: copy one SVG to `extra.svg` in the same folder. The check names
     `extra.svg`. Remove it.
   - A missing file: delete one SVG. The check names it as missing. Restore it.
   - An orphan: create a scratch folder `docs/decisions/9999/` holding a copy of one SVG
     and no script. The check names the orphan. Remove the folder.
   - A second decision, under (b) or (c): create a scratch folder with a copy of the
     script that draws one diagram, run `just diagrams`, then hand-edit that SVG. The
     check names it, so a later decision is covered without a recipe edit. Remove the
     folder.
   - No script: with every script found by the discovery moved out of reach on a scratch
     break, the check fails and says it found none. Restore.
   - Nothing drawn: empty one script's list of diagrams on a scratch break. The check
     fails and says it compared nothing. Restore.
   - The clean tree: make the SVGs and their folder read-only (`chmod a-w`), run the
     check, and quote exit 0 with "compared 4" (or the count the discovery finds). Then
     restore the modes, and `git status --short` prints what it printed before the
     probe. A check that writes
     fails here. Also quote the check mode's lines, which open no file for writing.
6. **The handbook.** Use the `review-docs` skill. Edit the rows in Files touched. Run
   `just check-docs`.
7. **Adversarial review** (`tickets/CONVENTIONS.md` §14), conformance and breakage, a
   first round, and a second over the fix diff if any high-severity finding is valid.
   The breakage lens asks whether the check can pass while an SVG is stale: whether it
   compares at all, whether discovery can find nothing and pass, whether a script that
   draws nothing passes, whether `--check` can write, and whether a later decision's
   folder is found.
8. Commit. Run `git fetch origin` (network, authorised by this step), merge the base
   branch and `origin/main`, rerun `just check`, and rerun and requote Verification,
   each headed by its commit (§11, "Green" and "Quoted evidence names its commit").
   Set `status: done` here and in `tickets/README.md`, and write the hand-back.
   **Stop** before pushing or opening a pull request; both need authorisation.

## Acceptance criteria

- Each probe in step 5 is quoted with the check's output and exit status: exit 1 naming
  the file for the stale, hand-edited, extra, missing and orphan SVGs and the second
  decision's stale SVG; exit 1 for no script and for nothing drawn; exit 0 with the
  count on the clean, read-only tree. Each failing probe shows its break unrewritten.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.
- `just diagrams` leaves the tree clean after the change.
- The four SVGs are byte-identical to `be7caf3e03bfd8a4dd360470af150a697663e094`'s.
- No row in `docs/reference/commands.md` still says nothing checks the diagrams. The
  page that owns the gates says what the check proves.
- The step 2 choice is quoted in the hand-back with its date.

## Verification

Run as one `sh` script; `set -eu` stops it at the first command that fails, so it ends
at `just check-clean` only if every line held.

```sh
set -eu
just diagrams
status=$(git status --short)                          # fails the script if git fails
test -z "$status"                                     # regeneration changed nothing
git diff --exit-code be7caf3e03bfd8a4dd360470af150a697663e094 -- 'docs/decisions/0020/*.svg'   # T35's bytes
just check-docs                                       # or the chosen recipe; prints the count
before=$(git show be7caf3e03bfd8a4dd360470af150a697663e094:docs/reference/commands.md)
printf '%s\n' "$before" | rg -q 'nothing checks'      # positive control
if rg -q 'nothing checks' docs/reference/commands.md; then exit 1; else test "$?" -eq 1; fi
just check
just check-clean
```

## Hand-back notes

Managed by Claude Code (Opus 5.5), built by a remote Gemini agent (`gemini-4-neon-high`) on
the ticket branch. Base: `origin/quint-spec` at `f965553`; read `quint-spec` wherever the
ticket says `main`.

### Step 1: baseline

At `f965553`, `just check` exited 0 and ended:

```text
All checks passed and the worktree is unchanged.
```

`just diagrams` then left `git status --short` empty, so no committed SVG was stale.

### Step 2: what had moved, and the ruling

At `f965553` the facts in Context had changed:

- `scripts/diagrams.py` drew 13 SVGs into two folders, not four into one: T41 added nine
  under `docs/explanation/tick-order/`. All 13 share its helpers.
- So option (b) no longer worked as written, and option (c)'s objection, that a second user
  did not exist, no longer held. The Goal and the discovery named `docs/decisions/` only.
- `just check` ran 21 gates, so a new one would have been gate 22.
- `double/diagrams/` held four SVGs that are edited by hand and that no script draws.

The moved premise and the two choices went to the maintainer as three questions, with
advice from Codex (`gpt-6.2-sol`) and the builder. The maintainer's answers, 2026-12-12:

| Question | Answer |
| --- | --- |
| Which SVGs the check covers | "All of docs/ (Recommended)" |
| Where the drawing source lives | "Stay in scripts/ (Recommended)" |
| Where the check runs | "check-docs plus a hook (Recommended)" |

The second went against the builder's advice, which was option (c). The choices are options
(a) and (1) with (3). Step 3, the move, therefore did not apply, and the script's own list of
diagrams is the one discovery.

### Step 4: red first

At `f965553` with uncommitted changes (one label in `scripts/diagrams.py`, "both" changed to
"two", not redrawn), `just check` exited 0 and ended:

```text
All checks passed and the worktree is unchanged.
```

### Step 5: the probes

At `7355d29`, each probe with its own scratch break, reverted before the next. Probes 4, 8, 9
and 14 to 18 are beyond the ticket's list. Probe 10 stands for "a second decision": under
option (a) that is an entry in the script's list, and no recipe changed. Absolute paths are
shortened and repeated lines elided in brackets.

```text
## 1 stale, decision folder: a label changed, not redrawn
docs/decisions/0020/defect.svg: differs from scripts/diagrams.py (run `just diagrams`)
exit 1
still broken:
 M scripts/diagrams.py
 1 file changed, 1 insertion(+), 1 deletion(-)

## 2 stale, tick-order folder: a label changed, not redrawn
docs/explanation/tick-order/python-tick.svg: differs from scripts/diagrams.py (run `just diagrams`)
exit 1
still broken:
 M scripts/diagrams.py
 1 file changed, 1 insertion(+), 1 deletion(-)

## 3 hand edit: one colour value in one SVG
docs/decisions/0020/positions.svg: differs from scripts/diagrams.py (run `just diagrams`)
exit 1
still broken:
 M docs/decisions/0020/positions.svg
 1 file changed, 1 insertion(+), 1 deletion(-)

## 4 hand edit: one newline turned to CRLF
docs/explanation/tick-order/zero-ttl.svg: differs from scripts/diagrams.py (run `just diagrams`)
exit 1
still broken:
 M docs/explanation/tick-order/zero-ttl.svg
warning: in the working copy of 'docs/explanation/tick-order/zero-ttl.svg', CRLF will be replaced by LF the next time Git touches it

## 5 extra file
docs/decisions/0020/extra.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
exit 1
still broken:
?? docs/decisions/0020/extra.svg

## 6 missing file
docs/decisions/0020/lease-end.svg: missing (run `just diagrams`)
exit 1
still broken:
 D docs/decisions/0020/lease-end.svg
 1 file changed, 54 deletions(-)

## 7 orphan in a new decision folder
docs/decisions/9999/defect.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
exit 1
still broken:
?? docs/decisions/9999/

## 8 a symlink in place of a drawn SVG, its target's bytes correct
docs/decisions/0020/defect.svg: not a regular file (remove it and run `just diagrams`)
exit 1
still broken:
 T docs/decisions/0020/defect.svg
 1 file changed, 1 insertion(+), 86 deletions(-)

## 9 three faults at once are all named
docs/decisions/0020/extra.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
docs/decisions/0020/positions.svg: differs from scripts/diagrams.py (run `just diagrams`)
docs/explanation/tick-order/rust-tick.svg: missing (run `just diagrams`)
exit 1
still broken:
 M docs/decisions/0020/positions.svg
 D docs/explanation/tick-order/rust-tick.svg
?? docs/decisions/0020/extra.svg
 2 files changed, 1 insertion(+), 39 deletions(-)

## 10 a later decision, registered in the script, drawn, then hand-edited: no recipe edited
docs/decisions/9999/later.svg
compared 14 SVGs under docs/ with scripts/diagrams.py
exit 0
docs/decisions/9999/later.svg: differs from scripts/diagrams.py (run `just diagrams`)
exit 1
still broken:
 M scripts/diagrams.py
?? docs/decisions/9999/
 1 file changed, 1 insertion(+)

## 11 no script: moved out of reach, run as check-docs runs it
python scripts/diagrams.py --check
python: can't open file 'scripts/diagrams.py': [Errno 2] No such file or directory
error: recipe `check-docs` failed on line 505 with exit code 2
just check-docs exit 2

## 12 nothing drawn, SVGs present: the registry emptied
scripts/diagrams.py: compared nothing (no diagrams registered)
docs/decisions/0020/defect.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
docs/decisions/0020/held-record.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
[11 more lines, one per remaining SVG]
exit 1
still broken:
 M scripts/diagrams.py
 1 file changed, 1 insertion(+)
## 13 nothing drawn and no SVG under docs/
scripts/diagrams.py: compared nothing (no diagrams registered)
exit 1
still broken:
 D docs/decisions/0020/defect.svg
[12 more deletions]
 M scripts/diagrams.py
 14 files changed, 1 insertion(+), 617 deletions(-)

## 14 one path registered twice
diagrams: duplicate diagram registration: docs/decisions/0020/defect.svg
exit 1

## 15 a mistyped flag on a stale tree writes nothing
usage: python scripts/diagrams.py [--check]
[--checks] exit 2
usage: python scripts/diagrams.py [--check]
[-check] exit 2
usage: python scripts/diagrams.py [--check]
[check] exit 2
usage: python scripts/diagrams.py [--check]
[--check extra] exit 2
still broken:
 M docs/decisions/0020/positions.svg
 1 file changed, 1 insertion(+), 1 deletion(-)

## 16 an extra SVG in a folder that can be searched but not listed
Traceback (most recent call last): [frames elided]
PermissionError: [Errno 13] Permission denied: 'docs/decisions/0020'
exit 1
still broken:
?? docs/decisions/0020/extra.svg

## 17 a registered name in the wrong case
docs/decisions/0020/Defect.svg: missing (run `just diagrams`)
docs/decisions/0020/defect.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
exit 1
still broken:
 M scripts/diagrams.py
 1 file changed, 1 insertion(+), 1 deletion(-)

## 18 a file named only .svg
docs/decisions/0020/.svg: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)
exit 1
still broken:
?? docs/decisions/0020/.svg

## 19 the clean tree, SVGs and folders read-only
control: touch in docs/decisions/0020 refused
compared 13 SVGs under docs/ with scripts/diagrams.py
exit 0
git status unchanged
modes restored
```

The hook on its own, at `7355d29`, on a commit that only deletes an SVG:

```text
## deletion-only change, staged
D  docs/decisions/0020/defect.svg
Handbook diagrams........................................................Failed
- hook id: diagrams
- exit code: 1

  docs/decisions/0020/defect.svg: missing (run `just diagrams`)
exit 1
after: []
```

The check mode opens files only with `read_bytes`; `write_bytes` and `mkdir` are in
`write_diagrams` alone, which `--check` never calls.

```python
def check_diagrams():
    """Verify every SVG under docs/ matches scripts/diagrams.py without writing."""
    expected = render_diagrams()

    def fail(err):
        raise err

    found = set()
    for dirpath, dirnames, filenames in os.walk(DOCS, onerror=fail):
        base = Path(dirpath)
        for name in (*dirnames, *filenames):
            if name.lower().endswith(".svg"):
                found.add(base / name)
    problems = []
    if not expected:
        problems.append("scripts/diagrams.py: compared nothing (no diagrams registered)")
    for path in sorted(expected.keys() | found):
        rel = path.relative_to(ROOT)
        if path not in expected:
            problems.append(
                f"{rel}: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)"
            )
        elif path not in found:
            problems.append(f"{rel}: missing (run `just diagrams`)")
        elif path.is_symlink() or not path.is_file():
            problems.append(f"{rel}: not a regular file (remove it and run `just diagrams`)")
        elif path.read_bytes() != expected[path]:
            problems.append(f"{rel}: differs from scripts/diagrams.py (run `just diagrams`)")
    if problems:
        for line in problems:
            print(line, file=sys.stderr)
        return 1
    print(f"compared {len(expected)} SVGs under docs/ with scripts/diagrams.py")
    return 0
```

### Step 7: adversarial reviews

Codex CLI 0.175.0 with `-m gpt-6.2-sol`, read-only. Verdicts for both rounds:
`ai_tmp/review/T36-1/verdicts.md`. Triage was inline, except that the four findings the
manager doubted went to a separate subagent
(`ai_tmp/review/T36-1/triage-subagent.md`).

Round 1, two lenses, at `3254ebf`:

| Finding | Verdict | Outcome |
| --- | --- | --- |
| An extra SVG in a folder that cannot be listed passes (C02, B02) | valid, medium | Fixed: the scan raises |
| A registered name in the wrong case passes on a case-insensitive disk (B03) | valid, medium | Fixed: the listing decides what is missing |
| An `always_run` hook through `pixi run` can start an install on any commit (B04) | valid, low to medium | Fixed: the environment's Python by path, as `ripsecrets` does |
| The hook reads the worktree, not the index (B01, claimed high) | valid, low | Documented in the hook's row: `validate-docs` behaves the same, and a checkout without the file fails |
| A file named `.svg` is not seen (B06) | valid, low | Fixed |
| The line for an undrawn SVG omits `just diagrams` (C03) | valid in part, low | Fixed |
| Files outside Files touched (C05) | valid, low | `docs/reference/documentation-contract.md` restored; the other two listed in Files touched |
| A missing script exits 2, not 1 (C01, B07) | valid, low | Recorded below |
| "a regression names itself in the list of gates" is false (C04) | valid, pre-existing | Open point |
| Python may write bytecode (B05) | invalid | It lands only under the ignored `.pixi/` |

Round 2, over the fixes, at `73b3c01`: no high finding. One wording fix applied at
`7355d29`, the two unlisted files added to Files touched, and three low findings left as Open
points. It raised B05 again with a new argument, which no separate triage has judged; it is
an Open point.

### Step 8: merge and Verification

`origin/quint-spec` at `5d4b9fb` (T47) merged at `73b3c01`, with no conflict. This ticket
changes nothing under `quint/`, `docs/specs/`, `crates/`, `loadgen/` or `double/`, which
are identical to the base's, so `just verify-quint` was not run. `origin/main` was already
contained in the branch.

The Verification block, run whole at `7355d29`, printed these lines among the gates' output:

```text
compared 13 SVGs under docs/ with scripts/diagrams.py
compared 13 SVGs under docs/ with scripts/diagrams.py
The worktree matches the check baseline.
All checks passed and the worktree is unchanged.
verification exit 0
```

`origin/quint-spec` then moved to `23f2ebb` (T56) and merged at `c206632`. Two rows
conflicted and both sides were kept: the `scripts/` row of the repository map and the
`just diagrams` row of `docs/reference/commands.md`. `just check` now runs 22 gates; the
check is still gate 15, in `check-docs`, and CI's `documents` job still runs `just lint` and
`just check-docs`.

At `c206632`, `just check` printed:

```text
compared 13 SVGs under docs/ with scripts/diagrams.py
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
```

### Deviations from the ticket

- The acceptance criteria ask for exit 1 when no script is found. With one script at a fixed
  path, Python cannot open it and exits 2, and `just check-docs` fails with 2 (probe 11).
  The failure names the path, and no caller tells 1 from 2.
- The hook runs `.pixi/envs/default/bin/python` rather than the `pixi run --frozen` that
  option (3) expected, for the reason in round 1.
- The ticket's "compared 4" is "compared 13".
- CI has not run on this branch: it runs on a pull request, a push to `main` or by hand. That
  the `documents` job runs the check was read from the workflow, which runs `just lint` and
  `just check-docs`.

## Open points

- `docs/reference/quality-gates.md`, under the gate table, and the comment on the
  `documents` job in `.github/workflows/ci.yml` say that repeating a hook as a gate makes a
  regression name itself in the list of gates. `lint` is gate 3 and the run stops at the
  first failure, so it is reported under `lint`. That was so for every repeated gate before
  this ticket, so neither was changed here; T56 has since merged and left both as they were.
- Two faults can pass locally and fail in CI: `docs/` itself renamed in case only, on a
  case-insensitive disk, and a disk error while the scan classifies one directory entry,
  which hides what is inside it.
- A folder of SVGs renamed in case only is reported as missing and undrawn files, and the
  advice to run `just diagrams` does not repair the folder's name.
- Disputed (B05): Python may write bytecode for its own standard library on a cold cache.
  That lands under the ignored `.pixi/`, which round 1's separate triage ruled outside "the
  check writes nothing". Round 2 answered that `PYTHONPYCACHEPREFIX` can send it elsewhere
  and asked for `python -B` in both places the check runs.
- A hand-drawn SVG under `docs/` now fails. Adding one means drawing it in
  `scripts/diagrams.py` or changing the rule.
