---
id: T37
title: "Review and ticket hygiene: §14's Codex command, triage at size S, a shell lint over ticket fences, and short shas in typos"
status: done
depends_on: [T35]
parallel_with: [T33, T36]
branch: ticket/t37-review-and-ticket-shell
estimated_size: S
---

# T37: Review and ticket hygiene: §14's Codex command, triage at size S, a shell lint over ticket fences, and short shas in typos

## Context

A retrospective on the session that redrew decision 0020 and wrote T36 found four defects
in how tickets are written and reviewed. None of them is in the crates. Line numbers are
as of `a482609c14d0a98887d2a74eb54dc2cd6a5a747c`, the head of `ticket/t35-decide-q1-q2`
when this ticket was written.

**1. §14 prints a Codex command that hangs and one that loses its findings.** The command
block in `tickets/CONVENTIONS.md` §14 (lines 882 to 887) runs
`codex exec … -o ai_tmp/review/<id>-<n>/findings-<lens>.md "<brief>"`.

- It does not close stdin. Run in the background, `codex exec` prints
  `Reading additional input from stdin...` and waits forever, with no error and no
  findings file. T17's second review sat idle for over an hour this way.
- `-o` writes the agent's last chat message to the path it names, after the run. When the
  brief also tells the reviewer to write its findings there, the findings are overwritten
  by a one-line message. Recovering them from the log cost two passes in the T22 to T31
  review.
- The fix so far lived only in one maintainer's local agent notes, so any other agent or
  contributor who follows §14 as printed repeats both failures. `rg -n 'dev/null'
  tickets/CONVENTIONS.md` prints nothing today.

**2. §14's triage and apply phases were skipped at size S.** §14 Phase 2 (lines 911 to
915) has separate subagents triage each finding into `ai_tmp/review/<id>-<n>/verdicts.md`.
Phase 3 (lines 916 to 918) has them apply the valid fixes one writer at a time. T36's two
review rounds, eleven and then three findings, were triaged and applied by the
executing agent itself, at commits `a9de4f2` and `a482609`, and no `verdicts.md` was
written. That is a deviation from the convention as written. For a size-S ticket that
changes only documents, the convention may also cost more than it protects. The
maintainer settled it as decision A, below.

**3. Shell in tickets is never linted.** T36's second round found
`test -z "$(git status --short)"`, which passes when `git` fails, and a `git show | rg`
pipeline that hides a failed `git` the same way. §14's breakage lens (lines 897 to 903)
lists this class by hand, so it recurs.

- `tickets/*.md` holds 40 fences tagged `sh`: `rg -c '^\s*```sh' tickets/*.md`, summed.
- The `shellcheck` hook (`.pre-commit-config.yaml` lines 170 to 173, shellcheck-py
  `v0.11.0.1`, shellcheck 0.11.0) checks shell files only, so no fence reaches it.
  `shellcheck` is not on `PATH` and not in the pixi environment; it exists only in prek's
  environment for that hook.
- `shellcheck -o check-extra-masked-returns` reports the command-substitution case as
  SC2312. It does not report a pipeline whose first command fails; that stays a review
  question.
- `just lint`, gate 3 of `just check`, runs `prek run --all-files` (`Justfile` lines 294
  to 296), so a new hook in `.pre-commit-config.yaml` runs in `just check` and in CI
  without a recipe edit.

A baseline, taken by writing each `sh` fence to its own file, with a list item's
three-space indent removed, and running
`shellcheck -s sh -o check-extra-masked-returns` on each: 12 of the 40 fail.

| File | Fences failing | Codes | Status |
| --- | --- | --- | --- |
| `tickets/CONVENTIONS.md` | 1 (§14's block) | SC2261 | not a ticket |
| `tickets/README.md` | 2 ("How to pick up a ticket") | SC1009, SC1072, SC1073, SC2261 | not a ticket |
| `T18`, `T28`, `T29`, `T31` (2), `T32` (2), `T34`, `T35` | 9 | SC2312, SC3040, SC3001, SC3052, SC2034, SC2154, SC2016, SC2260 | done |

- SC2261, SC1009, SC1072 and SC1073 come from `<id>`-style placeholders, which the shell
  reads as redirections. The rewrite in item 1 adds more of them unless it uses
  variables.
- SC3040, SC3001 and SC3052 are `set -o pipefail`, process substitution and similar:
  those fences are bash tagged `sh`.
- SC2312 hits sit in T28, T31, T32 and T35, all `done`, whose hand-back notes quote the
  output of those commands.

**4. typos is patched one commit id at a time.** `_typos.toml` lines 24 to 25 add one
word so that T10's citation of `097ede1` passes. A seven-character prefix of
`be7caf3e03bfd8a4dd360470af150a697663e094` fails typos 1.51.1 today (exit 2), so T36
cites the full id, which passes. `rg -n '\b[0-9a-f]{7}\b' tickets/` matches 801 lines. In
a scratch configuration holding only
`[default] extend-ignore-re = ["\\b[0-9a-f]{7,40}\\b"]`, both short ids pass and a real
misspelling on the same line still fails. The pattern also exempts any all-hex word of
seven letters or more, such as "defaced"; a misspelling made only of the letters a to f
would slip through.

## Goal

§14 prints a Codex command that closes stdin, logs stdout and stderr, and points `-o` at
a file other than the findings, whose path the brief names. §14 lets the executing agent
triage a size-S ticket's findings inline but sends any rejection to a separate triage
subagent, and every review leaves a `verdicts.md` the hand-back cites. A prek hook lints
the shell fences of every ticket not `done`, and of `CONVENTIONS.md` and `README.md`, in
the dialect each fence's tag names, using the shellcheck the existing hook pins.
`just check` fails a fence that masks a return in a command
substitution, and every fence in scope passes. Short commit ids pass typos without a word
list, and real misspellings still fail. The handbook's hook table names the new hook.

## Non-goals

- No change under `crates/`, `loadgen/` or `docs/specs/`.
- No new dependency: standard-library Python and the pinned interpreter, and the
  shellcheck that the existing hook already pins (decision 0007; `AGENTS.md`, invariant
  9). If that pin cannot be reused, the agent stops rather than add a second one (step 3).
- No rewrite of a `done` ticket's quoted output. A done ticket's commands are a record of
  what ran.
- No pipeline-masking lint. It stays in §14's breakage lens.
- No Python linter for `scripts/*.py`. It is a new dependency, which is not worth adding
  for one script.

## The decisions

The maintainer decided all three on 2026-11-17, before the ticket was picked up, each
time taking the recommended option: A (c), B (ii) and C (α). The options weighed are kept
below as the record. Only C carries a condition left for the day (step 3).

**A. Triage at size S** (item 2). Decided: (c).

| Option | Rule |
| --- | --- |
| (a) Keep §14 as written | Separate triage subagents at every size. The Record bullet (line 929) and the hand-back cite `verdicts.md`, so a review that skipped triage shows. |
| (b) Scale it | At size S the executing agent may triage and apply inline. It still writes `verdicts.md`, and the hand-back cites it. |
| **(c) Scale it, except rejections (decided)** | As (b), except that any finding the executing agent would mark invalid goes to a separate triage subagent. An author who rejects a finding is the case §14's independence exists for, and accepting one costs nothing to audit. |

**B. Which fences the hook lints** (item 3). Decided: (ii).

| Option | Scope | Cost |
| --- | --- | --- |
| (i) Every `sh` fence | All 40 | The nine failing fences in done tickets are edited, and their quoted output no longer matches the command above it. |
| **(ii) Every fence except in `done` tickets (decided)** | Tickets whose frontmatter `status:` is not `done`, plus `CONVENTIONS.md` and `README.md` | The three template fences are rewritten. A ticket leaves the lint when it is closed, and its commands are frozen with it. |
| (iii) SC2312 only, every fence | All 40, `--include=SC2312` | Narrowest, but it still fails four done tickets, so it needs (ii)'s exclusion anyway. |

A fence's tag picks the dialect: `sh` is checked with `-s sh` and `bash` with `-s bash`.
A bash fence in a ticket still in scope is retagged `bash`. The template fences replace `<id>`-style placeholders with shell variables (`"$id"`,
`"$branch"`, `"$lens"`). A variable that is never assigned fails SC2154, so each template
fence opens with example assignments (`id=T05 n=1 lens=conformance …`), and the prose
under it says what each variable holds. Probed on a scratch file: §14's rewritten command
and the two README commands fail with SC2154 bare and pass with the assignments.

**C. Where the hook gets shellcheck.** Decided: (α), on the condition step 3 checks.

| Option | How | Cost |
| --- | --- | --- |
| **(α) A second hook under the shellcheck-py repository (decided)** | Same `repo:` and `rev:`, an `alias`, and `entry` overridden to run the extractor in that hook's Python environment, where `shellcheck` is on `PATH` | One pin. Step 3 confirms that prek honours an `entry` override on a remote hook, and stops if it does not. |
| (β) A local hook, `language: python` | `additional_dependencies: [shellcheck-py==0.11.0.1]` | A second pin of the same tool, kept in step with the `rev:` by hand or by Renovate |
| (γ) shellcheck in the pixi environment | `pixi run --frozen`, as the other script hooks do | A new dependency in `pyproject.toml` and `pixi.lock`, with the decision-0007 note |

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `tickets/CONVENTIONS.md` | shared, own lines | §14: the command block (lines 882 to 887) and the sentence after it; Phase 2, Phase 3 and Record (lines 911 to 932), for decision A |
| `tickets/README.md` | shared, own lines | The two fences in "How to pick up a ticket" (lines 208 to 216); T37's Status cell |
| `scripts/shell_fences.py` | new | Standard-library Python. It reads the Markdown files it is given, skips those out of scope, writes each `sh` or `bash` fence to a temporary file with the list indent removed, runs shellcheck on each, and names the file and line of each failing fence |
| `.pre-commit-config.yaml` | shared, own lines | The `shell-fences` hook, on `^tickets/.*\.md$`, under the shellcheck-py `repo:` and `rev:` (decision C) |
| `_typos.toml` | shared, own lines | Lines 24 to 25 replaced by `[default] extend-ignore-re`, with a comment |
| `docs/reference/quality-gates.md` | shared, own lines | The hook table (lines 212 to 225): a `shell-fences` row, and "and commit ids" in the `typos` row |
| `tickets/T*.md` with status not `done` | shared, own lines | Only fences that fail: retagged or rewritten. T36's fence passes today. |
| `tickets/T37-review-command-and-ticket-shell.md` | ticket | `status:` and hand-back notes |

Every scratch break below is reverted before the next step and never committed.

## Steps

1. Create the worktree on `branch:`, from `main` once T35 has reached it, or from the base
   the maintainer names. Record the base in the hand-back. Run `just initialize` there
   (network, authorised by this step). Run `just check` on the untouched worktree and
   quote its last line, headed by its commit, as the baseline.
2. **The plan.** Use the `plan-change` skill. Confirm the facts in Context at the new
   base: rerun the fence baseline and the typos probe, and record any count that moved.
   "The decisions" are settled; if a moved fact undermines one, **stop** and put it to
   the maintainer rather than re-decide it.
3. **Red first.** Make each scratch break below and quote the gate's result before
   changing anything.
   - Put a seven-character commit id that typos reads as a misspelling into one line of
     this ticket, for example the output of
     `git rev-parse --short=7 be7caf3e03bfd8a4dd360470af150a697663e094`. Quote
     `prek run typos --files <this ticket>` failing on it. Keep the break.
   - Add a fence tagged `sh` to this ticket holding `set -eu` and a `test -z` over a
     command substitution of `false`. Quote `just lint` passing, which is the gap. Keep
     the break.
   - Confirm on the day that prek runs a remote hook with an overridden `entry`
     (decision C). If it does not, **stop** and put (β) and (γ) to the maintainer.
4. **The command.** Rewrite §14's block in the form below, with the brief naming
   `findings-"$lens".md` as the file the reviewer writes, and the fence opening with
   example assignments (decision B):
   `codex exec -m gpt-6-astra -s read-only -C "$worktree" -o ai_tmp/review/"$id"-"$n"/last-"$lens".md "$brief" < /dev/null >| ai_tmp/review/"$id"-"$n"/log-"$lens".txt 2>&1`.
   Say in the prose that `-o` holds only the last message, that the log is what recovers a
   lost findings file, and that `>|` is for shells with `noclobber`. Leave the `claude -p`
   line's redirection to the findings file as it is, since its stdout is the findings.
   Confirm `codex exec --help` on the day, as §14 already asks.
5. **Triage.** Edit Phase 2, Phase 3 and Record for decision A: at size S the executing
   agent may triage and apply inline, any finding it would mark invalid goes to a separate
   triage subagent, and `verdicts.md` is written at every size and cited by the Record.
6. **typos.** Replace lines 24 to 25 of `_typos.toml`. Quote the break from step 3 now
   passing `prek run typos`. Then quote a scratch line holding a short id and a real
   misspelling failing on the misspelling only. Revert both.
7. **The hook.** Use the `fix-quality` skill. Write `scripts/shell_fences.py` and the
   hook. Fix or retag the fences in scope that fail. Quote each probe with its output and
   exit status:
   - The break from step 3 fails the hook with SC2312 and names the file and line. Revert
     it.
   - A bash-only line (`set -o pipefail`) in a fence tagged `sh` fails. Retagged `bash`,
     it passes. Revert both.
   - The same SC2312 fence added to a `done` ticket passes the hook, which shows the
     exclusion. Revert it.
   - A file with no fence passes, and the hook says it checked nothing in that file, not
     that it checked everything.
   - The clean tree: `prek run --all-files shell-fences` exits 0 and prints how many
     fences it checked.
8. **The handbook.** Use the `review-docs` skill. Edit the two rows in
   `docs/reference/quality-gates.md`. Run `just check-docs`.
9. **Adversarial review** (`tickets/CONVENTIONS.md` §14), conformance and breakage, a
   first round, and a second over the fix diff if any high-severity finding is valid. Use
   the command as step 4 rewrote it, and triage as step 5 decided. The breakage lens asks
   whether the hook can pass while a fence in scope masks a return: whether it finds every
   fence, indented ones included, whether a fence it cannot parse passes, whether an
   unknown tag is skipped silently, and whether the out-of-scope test can drop a ticket
   that is not done.
10. Commit. Run `git fetch origin` (network, authorised by this step), merge the base
    branch and `origin/main`, rerun `just check`, and rerun and requote Verification,
    each headed by its commit (§11, "Green" and "Quoted evidence names its commit"). Set
    `status: done` here and in `tickets/README.md`, and write the hand-back. **Stop**
    before pushing or opening a pull request; both need authorisation.

## Acceptance criteria

- §14's Codex command closes stdin, logs its output, and points `-o` away from the
  findings file the brief names.
- §14 states decision A's triage rule, and the Record bullet cites `verdicts.md`.
- The step 3 and step 7 probes are quoted with their output and exit status: the short
  id failing typos before step 6 and passing after it; the SC2312 fence passing
  `just lint` before the hook and failing it after; the dialect probe; the exclusion
  probe; the clean tree's fence count.
- Every fence in decision B's scope passes the hook.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.
- The hand-back records whether step 3 confirmed decision C's condition, with the probe.

## Verification

Run as one `sh` script; `set -eu` stops it at the first command that fails. This fence
passes `shellcheck -s sh -o check-extra-masked-returns` as written.

```sh
set -eu
old=a482609c14d0a98887d2a74eb54dc2cd6a5a747c
before=$(git show "$old":tickets/CONVENTIONS.md)
printf '%s\n' "$before" | rg -q -- '-o ai_tmp/review/[^ ]*findings'   # positive control
if rg -q -- '-o ai_tmp/review/[^ ]*findings' tickets/CONVENTIONS.md; then exit 1; else test "$?" -eq 1; fi
if rg -q -- '--output-last-message' tickets/CONVENTIONS.md; then exit 1; else test "$?" -eq 1; fi
cmd='^\s*codex exec -m gpt-6\.2-sol -s read-only -C "[$]worktree" \\\n\s*-o ai_tmp/review/"[$]id"-"[$]n"/last-"[$]lens"\.md "[$]brief" \\\n\s*< /dev/null >\| ai_tmp/review/"[$]id"-"[$]n"/log-"[$]lens"\.txt 2>&1$'
if printf '%s\n' "$before" | rg -qU -- "$cmd"; then exit 1; else test "$?" -eq 1; fi
rg -nU -- "$cmd" tickets/CONVENTIONS.md
prek run --all-files shell-fences                                      # prints the count
prek run --all-files typos
just check
status=$(git status --short)
test -z "$status"
```

## Hand-back notes

### Step 1: Base and baseline (manager-run, at `1fe682d`)

- Base: `origin/quint-spec` at `1fe682d`.
- Baseline `just check`, run by the manager at `1fe682d`: ended with
  `All checks passed and the worktree is unchanged.` (exit 0).

### Step 2 and Stop 1: Context recheck at `1fe682d`

Moved facts at `1fe682d` (vs `a482609c` when the ticket was written):

- `rg -c '^\s*```sh' tickets/*.md` summed: **61** fences across 52 files (was 40), and 0
  `bash` fences.
- `rg -n '\b[0-9a-f]{7}\b' tickets/` matched **1077** lines (was 801).
- Line numbers moved: `Justfile` `lint:` is lines 402 to 404 (was 294 to 296, and now also
  runs `just _prek-untracked .pre-commit-config.yaml`); `tickets/README.md` "How to pick up
  a ticket" fences moved to lines 285 to 293 (was 208 to 216); `_typos.toml` had `ede = "ede"`
  at lines 27 to 28 (was 24 to 25) and already carried `[default]` with
  `extend-ignore-re = ['\]\(#[a-z0-9_-]+\)']` at lines 30 to 33;
  `docs/reference/quality-gates.md` hook table moved to lines 242 to 255 (was 212 to 225).
  `tickets/CONVENTIONS.md` §14 and `.pre-commit-config.yaml` did not move.
- In-scope files and failing fences: 15 in-scope files (`CONVENTIONS.md`, `README.md`, 2
  `deferred` tickets `T38` and `T39`, and 11 `todo` tickets `T36`, `T37`, `T46`–`T48`,
  `T50`–`T55`) holding 17 fences, of which **14** failed (the 3 template fences plus 11
  non-done ticket fences, vs 3 failing template fences and 0 failing open tickets at
  `a482609c`).

Manager-run probes at `1fe682d` (with uncommitted scratch changes, each reverted; worktree
clean after):

- Fence baseline (`shellcheck 0.11.0 -s <tag> -o check-extra-masked-returns` over all 61
  fences): in-scope results — `CONVENTIONS.md:882` SC2261; `README.md:285` SC1009 SC1072
  SC1073; `README.md:291` SC2261; `T36:231` ok; `T37:247` ok; `T50:770` ok; SC3040 only in
  `T38:419`, `T39:363`, `T46:522`, `T47:544`, `T48:150`, `T51:1168`, `T52:970`, `T54:120`;
  `T50:1315` SC2319 SC3040; `T53:728` SC2260 SC2261 SC2319 SC3040; `T55:1444` SC2015 SC3040.
  Rechecked as `-s bash`: only the 3 templates, `T50:1315` (SC2319), `T53:728` (SC2260,
  SC2261, SC2319) and `T55:1444` (SC2015) still failed.
- `typos 1.51.1` probe: with a bare configuration, `"commit be7caf3 and 097ede1 landed"`
  failed on the 3-letter letter runs in both short ids (`calf` and `edge`, exit 2). With
  scratch configuration `[default] extend-ignore-re = ["\\b[0-9a-f]{7,40}\\b"]`,
  `"commit be7caf3 and 097ede1 landed"` exited 0, and a line holding `be7caf3` alongside a
  real misspelling of "the" failed on the misspelling only (exit 2).

#### Stop 1 rulings (maintainer, 2026-12-09)

- Q1: `deferred` tickets stay in scope (`status != done` is linted, decision B literally);
  retag `T38` and `T39` fences to `bash`.
- Q2: T37 edits all 9 failing open tickets (`T46`, `T47`, `T48`, `T50`, `T51`, `T52`, `T53`,
  `T54`, `T55`), only the failing fence lines, own lines, leaving everything else in those
  files untouched.
- Q3: Rewrite every failing command, with no shellcheck directives and no hook-level
  exclude: retag SC3040 fences to `bash`; rewrite `T50:1315` and `T53:728` SC2319 lines to
  `if`/`else` keeping the printed exit line; replace `T53`'s `<base>` placeholders with
  `"${base}...HEAD"` and an example `base=origin/quint-spec` assignment at the fence top
  with prose stating what `base` holds; split `T55:1444`'s SC2015 line into two lines, each
  with `|| stop ...`.

### Step 3: Red-first probes and decision-C confirmation (manager-run, at `1fe682d`)

All run by the manager at `1fe682d` with uncommitted scratch breaks, each reverted after:

- Short commit id failing typos: appending `Scratch break: commit be7caf3.` to
  `tickets/T37-review-command-and-ticket-shell.md` and running
  `prek run typos --files tickets/T37-review-command-and-ticket-shell.md` failed (exit 1),
  flagging the 3-letter substring of `be7caf3` at line 269 column 26 as `calf`.
- Masked return passing `just lint` (the gap): appending a `sh` fence holding `set -eu` and
  `test -z "$(false)"` to this ticket and running `just lint` exited 0 (`typos` Passed,
  `shellcheck` Passed). With both breaks kept together, `just lint` failed on `typos` only.
- Decision C (α) condition, with prek 0.5.7: a hook under the `shellcheck-py` repo (rev
  `745eface02aef23e168a8afb6b5737818efbea95 # v0.11.0.1`) with an `alias` and an overridden
  `entry` ran the overridden entry, and `shutil.which('shellcheck')` inside it found
  shellcheck 0.11.0 in that hook's prek environment. Decision C (α) holds; no Stop needed.

The outputs, headed `1fe682d` with uncommitted changes (the letters typos flags are elided
so this file passes typos; the decision C probe ran in a scratch repository outside the
worktree, whose entry printed `shutil.which('shellcheck')` and its version, then exited 3):

```text
$ prek run typos --files tickets/T37-review-command-and-ticket-shell.md   # + "Scratch break: commit be7caf3."
typos....................................................................Failed
- hook id: typos
- exit code: 2
  error: `[the letters after "be7", elided]` should be `calf`
      ╭▸ tickets/T37-review-command-and-ticket-shell.md:269:26
exit 1
$ just lint   # + ```sh / set -eu / test -z "$(false)" / ```
...
typos....................................................................Passed
lychee...................................................................Passed
shellcheck...............................................................Passed
Lint GitHub Actions workflow files.......................................Passed
ripsecrets...............................................................Passed
exit 0
$ prek run --all-files probe-entry   # scratch repo: shellcheck-py rev 745eface…, alias probe-entry, entry overridden
probe entry override.....................................................Failed
- hook id: shellcheck
- hook alias: probe-entry
- exit code: 3
  PROBE shellcheck at /Users/scutting/.cache/prek/hooks/python-tEyY1hFF5MAVnVkl5ZEE/bin/shellcheck
  ShellCheck - shell script analysis tool
  version: 0.11.0
exit 1
```

### Step 4 and Step 5: `tickets/CONVENTIONS.md` §14 (at `8d40cc6`)

Deltas from step 4's text per maintainer rulings of 2026-12-09:

- Codex model: §14 prints Codex Sol, `-m gpt-6.2-sol`, in both "Who reviews" and the
  command block (instead of `gpt-6-astra`).
- Findings file under `-s read-only`: because Codex cannot write any file under
  `-s read-only`, §14 keeps `-s read-only`, states in the prose and Phase 1 that the Codex
  brief tells the reviewer it cannot write files and must put its complete findings in its
  final message, points `-o` at `ai_tmp/review/"$id"-"$n"/last-"$lens".md`, copies
  `last-"$lens".md` to `findings-"$lens".md` prefixed with `Source: last-message` in the
  template fence, and records that `log-"$lens".txt` recovers a lost message.

Manager-run `codex exec --help` confirmation at `1fe682d` (`codex-cli 0.175.0`): confirmed
`-m, --model <MODEL>`, `-C, --cd <DIR>`,
`-s, --sandbox read-only|workspace-write|danger-full-access`,
`-o, --output-last-message <FILE>` ("Specifies file where the last message from the agent
should be written"), and `PROMPT` ("If not provided as an argument (or if - is used),
instructions are read from stdin. If stdin is piped and a prompt is also provided, stdin is
appended as a `<stdin>` block").

Phase 2, Phase 3 and Record updated for decision A (c): size-S tickets may be triaged and
applied inline by the executing agent, any finding it would mark invalid goes to a separate
triage subagent, `ai_tmp/review/<id>-<n>/verdicts.md` is written at every size, and the
Record bullet cites it and records whether triage was inline or by separate subagent.

Review rounds 1 and 2 changed the fence further: it opens with `set -eu`, makes the review
directory, removes the previous `last-` and `findings-` files before the run, and copies
only a non-empty last message; the Claude Code command sits in a fence of its own (C1 to
C4, C2-4). The sandbox verification first quoted here at `8d40cc6` matched the prose
(`rg -n 'dev/null'`), which review round 1 found (C6, B4); it is superseded by the
Verification quoted under step 10.

### Step 6: `_typos.toml` (at `8d40cc6`, updated for B10)

- Appended `'\b[0-9a-f]*[0-9][0-9a-f]*\b'` (requiring at least one digit, per review
  round 1 finding B10) to the existing `[default] extend-ignore-re` array in `_typos.toml`
  (keeping the heading-slug pattern already there).
- Delta from step 6's text (confirmed justified in review round 1, C7): kept `ede = "ede"`
  under `[default.extend-words]` with a historical comment (matching `als = "als"` directly
  above it), because `tickets/T10-metrics-and-effects.md:817`,
  `tickets/T11-integration.md:221`, `tickets/CONVENTIONS.md:408`,
  `tickets/CONVENTIONS.md:726` and `docs/reference/configuration.md:126` still cite the bare
  3-letter word `ede` and are either `done` tickets or outside Files touched. Commit ids now
  pass through `extend-ignore-re` without adding words.
- Verified `_typos.toml` parses with Python `tomllib`.
- Probes, run by the manager at `0f1424f` with uncommitted scratch lines appended to this
  ticket (then `status: todo`), each reverted; `git status --short` printed nothing after:

```text
$ prek run typos --files tickets/T37-review-command-and-ticket-shell.md   # + "Scratch break: commit be7caf3."
typos....................................................................Passed
exit 0
$ prek run typos --files tickets/T37-review-command-and-ticket-shell.md   # + "Scratch break: commit be7caf3 has a [misspelling of the] misspelling."
typos....................................................................Failed
- hook id: typos
- exit code: 2
  error: `[the misspelling, elided so this file passes typos]` should be `the`
exit 1
```

### Step 7: `scripts/shell_fences.py`, `.pre-commit-config.yaml`, and in-scope fences (`8d40cc6` to `0f1424f`)

- Created `scripts/shell_fences.py` (standard-library Python, non-executable, no shebang)
  and added the `shell-fences` hook under `shellcheck-py` in `.pre-commit-config.yaml`
  (`alias: shell-fences`, `entry: python3 scripts/shell_fences.py`, `types: [markdown]`,
  `files: ^tickets/.*\.md$`, `require_serial: true`, `verbose: true`).
- Rewrote the two template fences in `tickets/README.md` with example assignments
  (`branch=ticket/t05-agent-contract`, `id=T05`) and prose underneath.
- Retagged the eight SC3040-only fences (`T38`, `T39`, `T46`, `T47`, `T48`, `T51`, `T52`,
  `T54`) from `sh` to `bash`.
- Retagged and rewrote `T50:1315` (SC2319 lines to `if`/`else`), `T53:728` (`<base>` to
  `base=origin/quint-spec` and `"${base}...HEAD"` with updated prose, SC2319 lines to
  `if`/`else`), and `T55:1444` (SC2015 split into two `|| stop` lines).
- Review round 1 fixes (F1–F10): split §14 into separate Codex and Claude Code fences
  (bringing in-scope fences from 17 to 18), closed container fences implicitly per
  CommonMark and failed closed on unsupported container prefixes (F7/B1), counted all YAML
  spellings of `status` in `is_done_ticket` (F8/B2), and took the first word of the info
  string as the fence language (F9/B9).
- Review round 2 fixes (R1–R6): a fence opened in a blockquote nested in a list item fails
  closed, and a quoted fence closes when the quote's leading whitespace changes (R1); a
  ticket is exempt as done only when every frontmatter line is a plain `key: value` with a
  bare key and exactly one `status: done` (R2); `from __future__ import annotations` (R3);
  quote markers are consumed in a linear loop (R6).
- Probes, run by the manager at `0f1424f` with uncommitted scratch changes (this ticket was
  then `status: todo`), each reverted; `git status --short` printed nothing after. Hook
  output lines are trimmed to the findings and the count.

```text
$ prek run shell-fences --files tickets/T37-review-command-and-ticket-shell.md   # + the step 3 fence: set -eu / test -z "$(false)"
Shell fences in tickets..................................................Failed
  tickets/T37-review-command-and-ticket-shell.md:455:12: note: Consider invoking this command separately to avoid masking its return value (or use '|| true' to ignore). [SC2312] (fence at line 453, dialect sh)
  shell-fences: 1 finding(s) in 2 fences across 1 in-scope file (0 done skipped)
exit 1
$ just lint   # same scratch fence; before the hook, at 1fe682d, this exited 0 (step 3)
Shell fences in tickets..................................................Failed
  tickets/T37-review-command-and-ticket-shell.md:455:12: note: ... [SC2312] (fence at line 453, dialect sh)
  shell-fences: 1 finding(s) in 19 fences across 15 in-scope files (37 done skipped)
error: recipe `lint` failed on line 403 with exit code 1
exit 1
$ prek run shell-fences --files tickets/T37-review-command-and-ticket-shell.md   # + ```sh / set -o pipefail
Shell fences in tickets..................................................Failed
  tickets/T37-review-command-and-ticket-shell.md:454:8: warning: In POSIX sh, set option pipefail is undefined. [SC3040] (fence at line 453, dialect sh)
  shell-fences: 1 finding(s) in 2 fences across 1 in-scope file (0 done skipped)
exit 1
$ prek run shell-fences --files tickets/T37-review-command-and-ticket-shell.md   # same line, fence retagged ```bash
Shell fences in tickets..................................................Passed
  shell-fences: checked 2 fences across 1 in-scope file (0 done skipped)
exit 0
$ prek run shell-fences --files tickets/T35-decide-q1-q2.md   # status: done, + the step 3 fence
Shell fences in tickets..................................................Passed
  shell-fences: checked 0 fences across 0 in-scope files (1 done skipped)
exit 0
$ prek run shell-fences --files tickets/T99-scratch-no-fence.md   # untracked, status: todo, no fence
Shell fences in tickets..................................................Passed
  shell-fences: tickets/T99-scratch-no-fence.md: 0 shell fences (nothing checked)
  shell-fences: checked 0 fences across 1 in-scope file (0 done skipped)
exit 0
$ prek run --all-files shell-fences   # clean tree
Shell fences in tickets..................................................Passed
  shell-fences: checked 18 fences across 15 in-scope files (37 done skipped)
exit 0
```

- The review findings replayed at `0f1424f` (scratch changes to this ticket, each reverted),
  every one failing closed: a `text` fence in a blockquote followed by a `sh` fence, the
  same in a list item, a quote nested in a list followed by a column-0 quote (`unsupported
  indented blockquote prefix before code fence`, then the SC2312), ```` ```sh title ````,
  an escaped `"sta\x74us": todo` beside `status: done`, and a flow mapping spanning the
  frontmatter: each exit 1 with SC2312. `"> " * 23 + "quoted text"` took 0.09 s, and
  `/usr/bin/python3` 3.9.6 imports the script.

### Step 8: `docs/reference/quality-gates.md` (at `8d40cc6`, updated for F9–F10)

- Updated the `typos` row ("and commit ids (lowercase hex tokens containing a digit)"),
  added the `shell-fences` row under `shellcheck` (naming first-word language parsing and
  fail-closed behaviour), and updated "the `shellcheck` hook one row up" to "the
  `shellcheck` hook above".
- `just check-docs`, run by the manager at `0f1424f`: `Validated 57 pages and 58 canonical
  topics.`, exit 0.

### Step 9: Adversarial review (manager-run)

- Harness: Codex, `codex exec -m gpt-6.2-sol -s read-only` (codex-cli 0.175.0), in the
  form §14 now prints, lenses conformance and breakage in parallel. This is Codex Sol in
  place of the `gpt-6-astra` that step 4's text and §14 printed when the ticket was
  written, by the maintainer's choice. Triage was inline (size S, decision A (c)); no
  finding was marked invalid, so no separate triage subagent ran. The verdicts are in
  `ai_tmp/review/T37-1/verdicts.md` and `ai_tmp/review/T37-2/verdicts.md` (not committed).
- Round 1, at `5b2e3d2` (`just check` green there): 7 conformance and 10 breakage findings,
  all valid.
  - Applied at `fae2a74`: C1 (the fence made no review directory), C2/B3 (a failed run
    republished stale findings), C3 (one fence ran both harnesses into one file), C4 (the
    sample brief lacked the final-message instruction), C5 (§14's intro contradicted
    inline triage), C6/B4 (Verification matched the prose), B1 high (a fence in a
    blockquote or list item swallowed a later `sh` fence), B2 (a quoted `status` key
    exempted an open ticket), B9 (```` ```sh title ```` failed as unknown), B10 (letter-only
    misspellings hid behind the hex pattern; the pattern now needs a digit).
  - C7: keeping `ede` is a justified delta (step 6); no change.
  - Handed back, not applied (§14 scope guard: pre-existing, on lines T37 did not change,
    in lanes running elsewhere): B5, T55 line 1457 (`if git cat-file -e …` reads a lookup
    error as absence); B6, T55 lines 1519 and 1577 (the rightmost `rg` status hides a
    failed `git` under `pipefail`); B7, T50 lines 1365 and 1374 (the status of
    `n=$(sort -u … | wc -l)` is discarded); B8, T53 line 741 (`[ ! -s file ]` passes when
    the file was never written, and the block exits 0 after a failed `just check`).
- Round 2, over `5b2e3d2..fae2a74` (B1 was high; `just check` green at `fae2a74`): 7
  conformance and 5 breakage findings, all valid. Applied at `0f1424f` without a third
  round (§14, "Rounds"): C2-1/B2-1 high (a quote nested in a list item), C2-2/B2-2
  (escaped keys and flow mappings in the frontmatter), C2-3 (Python 3.9 import), C2-4 (a
  failed retry left the old findings), C2-5/B2-3 (Verification accepted a comment or
  `--output-last-message`), B2-4 (exponential backtracking on quote prefixes). C2-7 (the
  stale step 4 quote) is fixed by this hand-back. C2-6/B2-5 is in Open points.
- Re-run: the probes under steps 6 and 7 at `0f1424f`, and Verification under step 10.

### Step 10: Fetch, merge and verification

- `git fetch origin` at `0f1424f`: `origin/quint-spec` was still `1fe682d`, already an
  ancestor of the branch, so nothing was merged. The ticket says `origin/main` too; this
  branch's base is `quint-spec` by the maintainer's setup, so `origin/main` was not merged.
- A second `git fetch origin` on 2026-12-09, after the hand-back and before the pull
  request, found `origin/quint-spec` at `ddb3de0` (T54 and the QM work merged). It merged
  cleanly as `f13c0ba`, which brings no change under `quint/` or `docs/specs/`. `just check`
  at `f13c0ba` ended with `All checks passed and the worktree is unchanged.`, its hook
  printing `shell-fences: checked 16 fences across 13 in-scope files (39 done skipped)`.
- Verification, run by the manager at `5f93f0b` as one script
  (`sh -x`, with `.pixi/envs/default/bin` and `~/.cargo/bin` first on `PATH`), exit 0.
  The `-x` trace is trimmed to the checks; `before` (the old `tickets/CONVENTIONS.md`) is elided.
  Each `test … -eq 1` is the status of the `rg` above it. This ticket is now `done`, so the
  hook counts one fewer in-scope file than at `0f1424f`.

```text
+ old=a482609c14d0a98887d2a74eb54dc2cd6a5a747c
+ before=…
+ printf '%s\n' … | rg -q -- '-o ai_tmp/review/[^ ]*findings'      (positive control; set -eu continued)
+ rg -q -- '-o ai_tmp/review/[^ ]*findings' tickets/CONVENTIONS.md
+ test 1 -eq 1
+ rg -q -- --output-last-message tickets/CONVENTIONS.md
+ test 1 -eq 1
+ printf '%s\n' … | rg -qU -- "$cmd"                                 (the old command does not match)
+ test 1 -eq 1
+ rg -nU -- "$cmd" tickets/CONVENTIONS.md
892:  codex exec -m gpt-6.2-sol -s read-only -C "$worktree" \
893:    -o ai_tmp/review/"$id"-"$n"/last-"$lens".md "$brief" \
894:    < /dev/null >| ai_tmp/review/"$id"-"$n"/log-"$lens".txt 2>&1
+ prek run --all-files shell-fences
Shell fences in tickets..................................................Passed
  shell-fences: checked 17 fences across 14 in-scope files (38 done skipped)
+ prek run --all-files typos
typos....................................................................Passed
+ just check
…
All checks passed and the worktree is unchanged.
+ status=
+ test -z ''
exit 0
```

- This commit adds only the quote above; `just check` at it is in the final report, not
  here, since quoting it would need another commit.

## Open points

- The `_typos.toml` commit-id pattern `\b[0-9a-f]*[0-9][0-9a-f]*\b` (adopted in review
  round 1 for B10 so all-letter hex words such as "defaced" are not exempted) drops the
  7-to-40 character length bound, so any shorter lowercase hex token containing a digit is
  also ignored (review round 2, C2-6/B2-5). Rust's regex has no lookahead, so "7 to 40 hex
  digits, one a digit" needs a long alternation; the breakage review's scan found no
  diagnostic the change suppresses today. The pattern is the ticket's own Open-point
  variant, adopted on review B10; on 2026-12-09, after the hand-back, the maintainer ruled
  to keep it over the step 2 probe's `\b[0-9a-f]{7,40}\b`, which exempts letter-only
  misspellings (review B10's examples) and passes letter-only short ids.
- The round 2 fixes to `scripts/shell_fences.py` (R1, R2, R6 rewrote the parser) had no
  third review (§14 allows two rounds). They were checked by the probes under step 7, and
  over every ticket file, done ones included, the extractor found 62 shell fences, the
  number of `sh` and `bash` openers `rg` counts, with no parse error.
- Outside Files touched, changed on the maintainer's ruling of 2026-12-09:
  `docs/reference/configuration.md` line 126, which described `_typos.toml` without its
  `extend-ignore-re` patterns, now names them; `tickets/CONVENTIONS.md` §5, which records
  the hooks' and dotfiles' deltas, now names `shell-fences` and the `_typos.toml` change.
- Handed back from step 9 to the lanes that own the lines (pre-existing, not changed by
  T37): B5 and B6 in `tickets/T55-land-clock-model.md`, B7 in `tickets/T50-lease-id.md`, B8
  in `tickets/T53-pockets-as-object-storage.md`, each described under step 9. On
  2026-12-09, on the maintainer's ruling, each was sent to that lane's manager session.
- T50, T53, T54 and T55 ran on live branches; T54 has since merged into the base (step 10).
  T37 changed only their failing fence lines (Stop 1, Q2). On 2026-12-09, after the last fix, `git merge-tree --write-tree HEAD
  origin/ticket/<branch>` exited 0 for all four (T50 at `7a60b22`, T53 at `1fe682d`, T54 at
  `df8e6b4`, T55 at `2a6313a`), T54 is `done` there, and the merged T50, T53 and T55
  ticket files passed `scripts/shell_fences.py` (4 fences, exit 0). Once T37 lands, a `sh`
  or `bash` fence any open ticket adds must pass `shell-fences` before `just check` passes.
