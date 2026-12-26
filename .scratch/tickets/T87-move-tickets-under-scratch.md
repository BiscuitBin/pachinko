---
id: T87
title: "Move the tickets under .scratch/: one home for every work order (decision 0036)"
status: done
depends_on: []
parallel_with: []
branch: move-tickets-under-scratch
estimated_size: M
---

# T87: Move the tickets under .scratch/: one home for every work order (decision 0036)

## Context

The T tickets, their `README.md` and `CONVENTIONS.md` sat in `tickets/` at the repository
root. Every other ticket series sat under `.scratch/`: `apalache/`, `python-double/`,
`quint-model/` and `quint-studio/`, each a directory of a `README.md` and its tickets. The
maintainer asked for `tickets/` to move under `.scratch/`, so that every work order has one
home. Neither `AGENTS.md` nor `docs/project/repository-map.md` listed `.scratch/`.

Before the move, tools treated the two locations differently in three places, and the
same in one:

- The `shell-fences` hook (`.pre-commit-config.yaml`, `scripts/shell_fences.py`, T37)
  keyed on `^tickets/.*\.md$`. Run over `.scratch/` on the base, it reports 48 findings in
  16 files, so it never covered the series.
- The trailing-whitespace fixer in `.pre-commit-fix.yaml` skipped `tickets/` and fixed
  `.scratch/`.
- `.dockerignore` listed `tickets/` and not `.scratch/`. The `Dockerfile` copies only
  named paths, so this affected the build context's size, not the image.
- `scripts/quint-exempt-paths.txt` exempted both `tickets/**` and `.scratch/**` from CI's
  Quint jobs (decision 0028).

`docs/decisions/0028-ci-quint-exempt-paths.md` and `CONVENTIONS.md` §11 each state the
hook's scope by path. The validators in `biscuit_games_tooling`, the `Justfile` and the CI
workflows name neither directory.

The maintainer ruled on 2026-12-17:

1. Everything in `tickets/` moves to `.scratch/tickets/`, `README.md` and
   `CONVENTIONS.md` included, unchanged in the move commit.
2. The following are rewritten to the new path:
   - every path a tool keys on, and every Markdown link;
   - the live prose: `AGENTS.md`, the skills, the handbook pages, the root `README.md`,
     `double/README.md`, this directory's `README.md` and `CONVENTIONS.md`, and the
     series READMEs;
   - the open tickets: T38, T39, T70, T71 and QM06 to QM13.

   Records stay as written: merged decision records, `CHANGELOG.md`'s existing entries,
   `double/SPEC-NOTES.md`, every `done` or `closed` ticket and series item, and the two
   comment lines in `docs/specs/pachinko.allium`. Quoted command output and quoted
   commands are never rewritten.
3. Tools treat the same files as before. The rest of `.scratch/` does not join the fence
   lint or the fixer's skip.
4. Decision 0036 records the layout and amends 0028's sentence on the hook's scope.
5. T67 merges first. This ticket then merges `origin/quint-spec` and carries T67's ticket
   to the new path with T67's content.
6. Stop 1 (option B): keep `tickets/**` dropped from `scripts/quint-exempt-paths.txt`.
   Because decision 0028 diffs with `--no-renames`, a comparison from a pre-move base sees
   the old `tickets/` paths as unclassified and `just quint-needed` prints
   `verify-quint=true`, so T87 owes one local `just verify-quint`; bases after the move
   are unaffected, and a recreated top-level `tickets/` is not exempt under decision
   0028's fail-closed rule.

## Goal

The tickets live under `.scratch/tickets/` with their history, and every live path and
link resolves. The fence lint and the whitespace fixer cover exactly the files they
covered before. Decision 0036 records the layout, and `just check` is green.

## Non-goals

- Widening the fence lint or the fixer's skip to the other series under `.scratch/`.
- Rewriting records, or quoted evidence anywhere.
- Changing `quint/`, `docs/specs/` or any crate.
- Editing T67's ticket beyond carrying it to the new path at the merge.

## Files touched

| Path | Owner | Change |
| --- | --- | --- |
| `tickets/` to `.scratch/tickets/` | this ticket | `git mv`, content unchanged |
| `.pre-commit-config.yaml` | shared, own lines | The `shell-fences` hook's `files:` key |
| `.pre-commit-fix.yaml` | shared, own lines | The trailing-whitespace fixer's `exclude:` and its comment |
| `scripts/shell_fences.py` | shared, own lines | The module docstring's scope paths |
| `scripts/quint-exempt-paths.txt` | shared, own lines | Drop `tickets/**` |
| `scripts/tests/test_ci_quint_exempt.py` | shared, own lines | The pinned entries, their count and the ticket fixture path |
| `scripts/tests/test_quint_needed.py` | shared, own lines | The ticket fixture path |
| `.dockerignore` | shared, own lines | `.scratch/` in place of `tickets/` |
| `AGENTS.md` | shared, own lines | The project map, the ticket block's condition and its citations |
| `.agents/skills/spec-change/SKILL.md` | shared, own lines | One citation in the body; the frontmatter is frozen |
| `README.md` | shared, own lines | One path |
| `docs/project/repository-map.md`, `docs/project/purpose-and-scope.md` | shared, own lines | The tree, the table and one citation |
| `docs/reference/{agent-contract,commands,configuration,quality-gates}.md` | shared, own lines | Paths and the hook's scope |
| `docs/explanation/{tick-order,specifications,prior-art}.md`, `docs/how-to/work-with-the-specs.md` | shared, own lines | Links and citations |
| `double/README.md` | shared, own lines | One citation |
| `.scratch/*/README.md` | shared, own lines | Citations of the conventions and of tickets |
| `.scratch/tickets/README.md`, `.scratch/tickets/CONVENTIONS.md` | shared, own lines | Paths, a redirect note, and dated notes in §3 and §11 |
| `.scratch/tickets/T29-operability.md` | this ticket | Its one relative link, now one level deeper |
| Open tickets T38, T39, T70, T71 and `.scratch/quint-model/QM06` to `QM13` | shared, own lines | Citations only |
| `docs/decisions/0036-work-orders-under-scratch.md` | this ticket, `new` | The record |
| `docs/decisions/0028-ci-quint-exempt-paths.md`, `docs/decisions/README.md`, `docs/manifest.yml` | shared, own lines | A dated note; the index row and the reservation line; registration |
| `CHANGELOG.md` | shared, own lines | One new entry under `pachinko [Unreleased]` |

## Steps

0. Run `just check` on the untouched worktree and quote its last line as the baseline,
   together with its `shell-fences:` summary line.
1. Make the pure rename, `git mv tickets .scratch/tickets`, as one commit with nothing
   else in it. `git show --stat -M HEAD` lists only renames.
2. Commit this ticket and its row in the `.scratch/tickets/README.md` index.
3. Rewrite the tool-keyed paths and their tests, as listed in Files touched.
4. Rewrite the links and the live prose, and the citations in the open tickets. Each edit
   is made by reading the line; nothing is rewritten by a sweep over the tree. Add the
   redirect note to `.scratch/tickets/README.md`: records written before the move cite
   `tickets/<file>`, which is now `.scratch/tickets/<file>`.
5. Write decision 0036 and register it. Add the dated note to 0028, the index row and the
   reservation line to `docs/decisions/README.md`, and the `CHANGELOG.md` entry.
6. After T67 has merged into `quint-spec`, fetch `origin` and merge `origin/quint-spec`.
   T67's ticket sits at `.scratch/tickets/T67-quint-leg-ceiling.md` with T67's content, and
   no `tickets/` directory remains. Any ticket that arrived under `tickets/` moves too.
7. **Adversarial review T87-1**, over the whole diff (`CONVENTIONS.md` §14). The lens:
   - a live path left pointing at `tickets/`;
   - a tool or CI rule whose behaviour changed silently, above all the Quint CI exemption
     and the fence lint's scope;
   - a link check that passes only because it no longer looks;
   - a record rewritten against ruling 2.
8. Run the verification, set `status: done` and write the hand-back notes.

## Acceptance criteria

- `tickets/` does not exist. Every file it held is under `.scratch/tickets/`, and the
  first commit is a pure rename.
- The `shell-fences` hook's in-scope and skipped counts match the baseline, plus one
  in-scope file for this ticket.
- A planted bad `sh` fence and a planted broken relative link in a moved open ticket each
  turn `just check` red. The plants are reverted.
- Every remaining hit of the two stale-path sweeps is a record, the redirect note, a dated
  note or this ticket's own account of the move, and the hand-back names each one.
- `git diff --quiet origin/quint-spec...HEAD -- quint docs/specs` exits 0.
- `just check` ends `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed").

```bash
set -o pipefail
base=origin/quint-spec
ls -d tickets; echo "exit $?"  # expect a non-zero exit: no tickets/ directory
git ls-files .scratch/tickets | grep -c -F 'CONVENTIONS.md'; echo "exit $?"
git diff --quiet "${base}...HEAD" -- quint docs/specs; echo "exit $?"
git grep -n -E '(^|[^.a-zA-Z_/-])tickets/'; echo "exit $?"
git grep -n '/tickets/' | grep -v -F '.scratch/tickets/'; echo "exit $?"
if v=$(just quint-needed branch "${base}") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Hand-back notes

### Who did what

The manager (Claude Code, on the maintainer's machine) planned the change, asked the
rulings, gated each push locally, ran the review and made the merge. The builder, a remote
Gemini agent (Neon), wrote commits `a596207` to `ed425d9` from the approved plan. The
manager wrote merge `0a6eed7` and these notes.

### Baseline (step 0)

The branch was created from `origin/quint-spec` at `9b03cbe`. `just initialize` ran with
`~/.cargo/bin` first on `PATH`, because pixi's cargo otherwise resolves first and
`check-toolchain` refuses it. Then `just check` ran on the untouched worktree, at `9b03cbe`:

```text
  shell-fences: checked 9 fences across 7 in-scope files (54 done skipped)
All checks passed and the worktree is unchanged.
exit 0
```

### The move (step 1)

`a596207` is a pure rename: `git show --stat -M a596207` lists 61 renames, every one
100%, with 0 insertions and 0 deletions.

### Gates

At `449317d`, after steps 2 to 5:

```text
  shell-fences: checked 10 fences across 8 in-scope files (54 done skipped)
All checks passed and the worktree is unchanged.
exit 0
```

The count is the baseline plus one in-scope file and one fence, both from this ticket.

At `ed425d9`, after the review's fixes, the result was the same: the same `shell-fences:`
line, `All checks passed and the worktree is unchanged.`, exit 0.

At `0a6eed7`, after the merge of `origin/quint-spec` (step 6):

```text
  shell-fences: checked 10 fences across 8 in-scope files (55 done skipped)
All checks passed and the worktree is unchanged.
exit 0
```

T67 is now `done`, so it moves from in scope to skipped. T81 arrived `todo`, so it joins
the in-scope files.

`git status --short` printed nothing after each run.

### Planted-fault control

The plant was made at `449317d`, left uncommitted and reverted with `git checkout`;
`git status --short` was empty afterwards. A link `[x](../no-such-file.md)` and an `sh`
fence holding `echo $(date)` were appended to the open ticket
`.scratch/tickets/T70-trace-context-propagation.md`. `just lint` then failed on both (excerpt):

```text
lychee...................................................................Failed
  [ERROR] file:///Users/scutting/.supacode/repos/pachinko/move-tickets-under-scratch/.scratch/no-such-file.md (at 1151:14) | File not found. Check if file exists and path is correct
Shell fences in tickets..................................................Failed
  .scratch/tickets/T70-trace-context-propagation.md:1154:6: warning: Quote this to prevent word splitting. [SC2046] (fence at line 1153, dialect sh)
error: recipe `lint` failed on line 403 with exit code 1
```

### The T67 merge (step 6)

`0a6eed7` merges `origin/quint-spec` at `9219138` (pull request #112, T67). git's rename
detection placed T67's edits on `.scratch/tickets/T67-quint-leg-ceiling.md`. It placed
T67's new `T81-qm23-mutant-margin.md` beside it. Both tickets were byte-identical (`cmp`) to
their `origin/quint-spec` versions before the resolution, and no `tickets/` directory
remains.

The conflicts were all on neighbouring lines, and each kept both sides:

- **`.scratch/tickets/README.md`:** the T81 and T87 rows.
- **`docs/decisions/README.md`:** the 0031 and 0036 rows and paragraphs. The reservation
  line drops "0031 is reserved by T67", and 0037 is next.
- **`docs/manifest.yml`:** the two decision entries.
- **`docs/project/repository-map.md`:** T67's `quint/` and `scripts/` rows sit beside this
  ticket's `.scratch/` row, and the `tickets/` row is gone.

The merge made three more edits:

- T81 is open, so its three path cells move to `.scratch/tickets/`, as its Context said
  they would. Its line 20, which describes this move, stays as written.
- T67 is a record. Its one relative link
  (`../docs/decisions/0028-ci-quint-exempt-paths.md`, line 154) gains a `../`, as T29's did
  in `3927a1f`, because lychee refused the commit while the link did not resolve.
- Decision 0031 and the comments in `quint/costs.txt` are records, and `quint/` is outside
  this ticket's scope, so both keep their `tickets/` paths.

### Stale-path sweeps

At `0a6eed7`, `git grep -n -E '(^|[^.a-zA-Z_/-])tickets/'` hits 107 files. Every hit is
one of the following:

- **Records.** 83 `done` and 4 `closed` tickets and series items. Decisions 0019, 0022,
  0023, 0025, 0026, 0027, 0030 and 0031. `CHANGELOG.md`'s earlier entries.
  `double/SPEC-NOTES.md`. The two comments in `docs/specs/pachinko.allium`. Three
  provenance comments in `quint/costs.txt`.
- **Dated notes.** The 2026-12-17 note in decision 0028, the dated notes in
  `CONVENTIONS.md` (§0 fact 6 and the §3 tree row), and the redirect note at
  `.scratch/tickets/README.md:24`.
- **libpawdoku paths.** `CONVENTIONS.md`'s L `tickets/...` paths name libpawdoku's own
  tickets.
- **Accounts of the move.** Decision 0036, `docs/decisions/README.md:124`, this ticket, and
  T81's line 20.
- **A false match.** `docs/project/repository-map.md:85` is the `tickets/` row of the
  `.scratch/` tree, which the regex matches after the tree's box-drawing characters.

`git grep -n '/tickets/' | grep -v -F '.scratch/tickets/'` hits only
`.scratch/quint-model/QM05-pull-and-held-set.md:2578,2584`. Those lines name
`ai_tmp/tickets/...` scratch files in a done record.

`git diff --quiet origin/quint-spec...HEAD -- quint docs/specs` exits 0 at `0a6eed7`.

### Adversarial review T87-1 (step 7)

Codex Sol (`gpt-6.2-sol`, read-only) reviewed the whole diff `git diff -M 9b03cbe 449317d`
against the lens of step 7. It returned three findings, quoted:

- **Medium — The move triggers unnecessary local Quint verification.** `just quint-needed
  branch 9b03cbe` prints `verify-quint=true` because the classifier sees
  `tickets/CONVENTIONS.md` as an unclassified deletion. The same comparison with the base
  exemption list prints `verify-quint=false`. PR CI already reads the base list.
- **Medium — The required T67 integration is pending.**
- **Low — The dated conventions note assigns the directory filter to the wrong
  component.**

Verdict: "Hold the merge until the local Quint regression is fixed and T67 is
integrated."

How each was settled:

- **First finding: Stop 1.** Before ruling, the maintainer had an outside read from Neon,
  which recommended B; its citations of decision 0028 were checked. The options were:
  - A: keep `tickets/**` in the exempt list;
  - B: drop it and owe one local `just verify-quint`;
  - C: change the classifier.

  The maintainer ruled on 2026-12-17: `"B: drop it, verify once (Recommended)"`.
  `ed425d9` records the ruling as Context ruling 6, in the 0028 note and in 0036's
  Consequences.
- **Second finding:** settled by `0a6eed7`.
- **Third finding:** fixed in `ed425d9`. The scope is now attributed to the hook's
  `files:` key.

A second Sol pass over the merge was started and then stopped part way, with the
maintainer's leave. The merge's checks above cover it, and its partial notes raised no
finding.

### Owed `just verify-quint` (Stop 1, option B)

At `0a6eed7`, `just quint-needed branch origin/quint-spec` printed
`quint-needed: unclassified tickets/CONVENTIONS.md` and `verify-quint=true`, as ruling 6
expects. The canonical conditional then ran `just verify-quint`, from 18:50 to 20:10
(excerpt):

```text
verify-quint: quint: 1 instance, 51 properties, 11 witnesses, 42 mutants
verify-quint: pachinko_walk: Canary violated (24 s, port 57215)
verify-quint: pachinko_walk: pass 22 of 22: 3 properties hold for 5 steps (83 s, port 63231)
verify-quint: FAILED: qm03-claim-ignores-held-lease: did not start: the Apalache server Quint launched on localhost:64877 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:64877: Address already in use E@20:10:41.122
verify-quint:   run the recipe again
exit 1
```

Before the failure, the run had confirmed the following:

- The canary was violated, as designed.
- All 22 pass shards held for 5 steps.
- All 11 witnesses were reached.
- 29 of the 42 mutants were caught, each by the property its header names, among them
  `qm23-release-frees-other-leases` (307 s).

The 30th mutant never started. The free port the recipe had picked was taken before
Apalache could bind it. That is a port race, not a finding, and no other Apalache or Java
process was running.

A rerun began at 20:11. On 2026-12-17 the maintainer stopped it ("don't run here, just
push") and asked for the pull request, so CI's Quint jobs verify the branch. They run
because `scripts/` and `.pre-commit-config.yaml` change. No complete local
`just verify-quint` is quoted here.

### The last gate

The last full `just check` ran at `0a6eed7` (quoted above). The commit that adds these
notes changes only this ticket and its index row, and its pre-commit hooks lint both:
lychee, markdownlint, typos and shell-fences.

## Open points

- **The agent block's scope.** `AGENTS.md`'s ticket block now reads "under
  `.scratch/tickets/`". The series tickets under `.scratch/` follow the same conventions,
  and widening the block to `.scratch/` is a separate ruling.
