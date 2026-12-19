---
title: "Decision 0036: Work orders live under .scratch/"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_work_orders_under_scratch]
requires: []
---

# Decision 0036: Work orders live under .scratch/

> **Status: accepted (ruled 2026-12-17 under `.scratch/tickets/T87-move-tickets-under-scratch.md`).**
> Amends [decision 0028](0028-ci-quint-exempt-paths.md)'s sentence on the `shell-fences`
> hook's scope; everything else of 0028 stands.

## Context

Work orders lived in two places: the numbered T tickets, their `README.md` and
`CONVENTIONS.md` sat in `tickets/` at the repository root, while every other ticket
series (`apalache/`, `python-double/`, `quint-model/` and `quint-studio/`) sat under
`.scratch/`. Neither `AGENTS.md` nor [Repository map](../project/repository-map.md)
listed `.scratch/`.

Tools treated the two trees differently in three places and the same in one:

- The `shell-fences` hook (`.pre-commit-config.yaml`, `scripts/shell_fences.py`) keyed on
  `^tickets/.*\.md$`. Run over `.scratch/` before the move, it reported 48 findings in 16
  files, so it never covered the series.
- The `trailing-whitespace` fixer in `.pre-commit-fix.yaml` skipped `tickets/.*\.md`
  (because ticket hand-backs quote command output verbatim) and fixed `.scratch/`.
- `.dockerignore` excluded `tickets/` and not `.scratch/` (affecting build-context size
  only, since `Dockerfile` copies only named paths).
- `scripts/quint-exempt-paths.txt` exempted both `tickets/**` and `.scratch/**` from CI's
  Quint jobs ([decision 0028](0028-ci-quint-exempt-paths.md)).

On 2026-12-17 the maintainer ruled to give every work order one home under `.scratch/`
without changing which files the lint and fix hooks cover and without rewriting
historical records.

## Decision

1. **One home under `.scratch/`.** `tickets/` moves whole to `.scratch/tickets/`
   (`README.md` and `CONVENTIONS.md` included) in a pure `git mv` commit so Git history
   follows every file. `.scratch/` is tracked in Git and holds all work orders:
   `.scratch/tickets/` and one sibling directory per series (`apalache/`,
   `python-double/`, `quint-model/` and `quint-studio/`). It is not the untracked scratch
   space (`ai_tmp/` and a session's scratch directory) that `CONVENTIONS.md` §11 bars
   from ticket citations.
2. **Tool scope stays unchanged.**
   - `.pre-commit-config.yaml`'s `shell-fences` hook keys on `^\.scratch/tickets/.*\.md$`.
     The other series under `.scratch/` remain outside it. This amends
     [decision 0028](0028-ci-quint-exempt-paths.md#amendment-of-2026-12-15-local-quint-verification)'s
     sentence on the hook's scope.
   - `.pre-commit-fix.yaml`'s `trailing-whitespace` fixer excludes
     `^(\.scratch/tickets/.*\.md|quint/mutants/.*\.patch)$`; the other series remain
     outside the skip.
   - `scripts/quint-exempt-paths.txt` drops the now-dead `tickets/**` entry; `.scratch/**`
     already covers `.scratch/tickets/`.
   - `.dockerignore` lists `.scratch/` in place of `tickets/`, since none of `.scratch/`
     is a build input.
3. **Live paths move; historical records stay as written.** Every tool-keyed path, every
   Markdown link, all live prose (`AGENTS.md`, skills, handbook pages, root `README.md`,
   `double/README.md`, `.scratch/tickets/README.md`, `.scratch/tickets/CONVENTIONS.md`
   and the series READMEs) and citations in open tickets (`T38`, `T39`, `T70`, `T71` and
   `QM06` to `QM13`) move to `.scratch/tickets/`. Merged decision records (except the
   dated note in decision 0028), existing `CHANGELOG.md` entries, `double/SPEC-NOTES.md`,
   `done` or `closed` tickets and series items, and the two comment lines in
   `docs/specs/pachinko.allium` stay as written. Quoted command output and quoted
   commands as they ran are never rewritten. `.scratch/tickets/README.md` carries a
   redirect note explaining that pre-move records cite `tickets/<file>`, which is now
   `.scratch/tickets/<file>`.

## Consequences

- Every work order sits under `.scratch/`, removing a root directory and bringing the
  repository map and `AGENTS.md` in line with what the tree actually holds.
- Historical records continue to name `tickets/<file>`, resolved by the redirect note in
  `.scratch/tickets/README.md` rather than by editing settled records.
- The sibling series under `.scratch/` stay outside `shell-fences` and outside the
  trailing-whitespace skip, so no existing series ticket is disturbed; widening either
  rule to them later requires addressing their existing fence findings or ruling
  separately.
- `AGENTS.md`'s ticket block continues to name `.scratch/tickets/`; widening it to all of
  `.scratch/` is a separate ruling (recorded under Open points in
  `.scratch/tickets/T87-move-tickets-under-scratch.md`).
- Dropping `tickets/**` keeps `scripts/quint-exempt-paths.txt` free of dead entries while
  `.scratch/**` keeps `.scratch/tickets/` exempt from CI's Quint jobs. Because decision
  0028 diffs with `--no-renames`, a comparison from a pre-move base sees the old
  `tickets/` paths as unclassified and `just quint-needed` prints `verify-quint=true`, so
  T87 owes one local `just verify-quint` (ruled 2026-12-17, T87 Stop 1, option B); bases
  after the move are unaffected, and a recreated top-level `tickets/` is not exempt under
  decision 0028's fail-closed rule.

## What would reopen this

A ruling to widen `shell-fences`, the trailing-whitespace skip or `AGENTS.md`'s ticket
block to the other series under `.scratch/`, or a decision to move work orders out of
`.scratch/` into another layout or an external tracker.

## Related pages

- [Repository map](../project/repository-map.md)
- [Quality gates](../reference/quality-gates.md)
- [Configuration](../reference/configuration.md)
- [Agent contract](../reference/agent-contract.md)
- [Decision 0028: Skip CI's Quint jobs only when every changed path is exempt](0028-ci-quint-exempt-paths.md)
