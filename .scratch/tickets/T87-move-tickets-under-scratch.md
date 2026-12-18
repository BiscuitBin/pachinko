---
id: T87
title: "Move the tickets under .scratch/: one home for every work order (decision 0036)"
status: todo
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

## Open points

- **The agent block's scope.** `AGENTS.md`'s ticket block now reads "under
  `.scratch/tickets/`". The series tickets under `.scratch/` follow the same conventions,
  and widening the block to `.scratch/` is a separate ruling.
