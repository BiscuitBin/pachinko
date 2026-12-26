---
id: T89
title: "Rebuild the server as one binary crate, and bring the gates and the handbook round it (decision 0037)"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t89-rebuild-one-crate
estimated_size: L
---

# T89: Rebuild the server as one binary crate, and bring the gates and the handbook round it (decision 0037)

## Context

This ticket was written on 2026-12-26, after most of its work, to give the rebuild a work
order and to say what is still owed.

At `2ea0c5f` the repository held a library, `libpachinko`, a service, `pachinko`, and a
fuzz crate. The maintainer asked for the server to be rebuilt to the specification, small
and simple, with the repository's support structures kept around it. Three commits carry
the start of it: `56a2492` removes the old implementation and its scaffolding, `1ea5825`
puts a small crate in its place, and `208952a` restores the support structures. `963c67c`
rebuilds the server to `docs/specs/pachinko.allium`.

`docs/decisions/0037-one-crate-one-queue.md` records the design, what each removed piece
cost, and the choices a maintainer may want to overrule.

## Goal

One binary crate at the root implements the specification behind one deep object, `Queue`.
Every gate whose subject still exists runs and is green, and every handbook page, the
agent contract and the skills describe the code that is there.

## Non-goals

- Changing `docs/specs/`, `quint/`, `double/` or `allium-skill-reference/`.
- Rewriting records: earlier tickets, and the bodies of earlier decisions.
- Building `trace_context` (T70), or anything T38 and T39 defer.

## Files touched

| Path | Owner | Change |
| --- | --- | --- |
| `src/` | this ticket | The rebuilt server and its unit tests |
| `crates/`, `fuzz/` | this ticket | Deleted |
| `Cargo.toml`, `Cargo.lock`, `Dockerfile`, `.dockerignore` | shared, own lines | One package at the root |
| `loadgen/` | shared, own lines | Comments and the manifest follow the single crate |
| `Justfile`, `pyproject.toml`, `pixi.lock`, `tools.txt`, `.pre-commit-config.yaml`, `.pre-commit-fix.yaml` | shared, own lines | Gates and recipes whose subject is gone are removed; the rest point at `src/` |
| `clippy.toml`, `deny.toml`, `rustfmt.toml`, `rustqual.toml`, `taplo.toml`, `renovate.json`, `.gitignore` | shared, own lines | Paths and comments |
| `.github/` | shared, own lines | `fuzz.yml` and `pages.yml` deleted; jobs follow the recipes |
| `scripts/` | shared, own lines | `check-effects.sh` deleted; path lists and their tests follow |
| `docs/decisions/0037-one-crate-one-queue.md` | this ticket, `new` | The record |
| `docs/` | shared, own lines | Every page made true; dated notes on the decisions 0037 supersedes or amends; `docs/reference/api.md` and `docs/how-to/deploy-to-github-pages.md` deleted |
| `README.md`, `CHANGELOG.md`, `SECURITY.md`, `AGENTS.md`, `.agents/skills/` | shared, own lines | The same; frontmatter untouched |
| `.scratch/tickets/README.md` | shared, own lines | This ticket's index row |

## Steps

1. Rebuild the server to the specification, one test for each rule and guarantee at least.
2. **Adversarial review T89-1**, over `src/` (`CONVENTIONS.md` §14): conformance to the
   specification, and the wire and simplicity.
3. Bring the recipes, hooks, workflows and scripts round the one crate. Remove a gate only
   where its subject no longer exists; lower no threshold.
4. Write decision 0037, mark the decisions it touches, and make every page, the agent
   contract and the skills true.
5. **Adversarial review T89-2**, over the whole diff (`CONVENTIONS.md` §14). The lens: a
   page that still describes the old crates; a gate that passes because it no longer looks;
   an authority rule weakened in passing.
6. Commit, run the verification at that commit, settle the open points and set
   `status: done`.

## Acceptance criteria

- `just check` ends `All checks passed and the worktree is unchanged.` at the commit that
  holds the work, and `git status --short` prints nothing.
- The specification, the Quint model, the double and the vendored reference are unchanged
  from `2ea0c5f`.
- `just verify-quint` has run where it is owed.

## Verification

```bash
set -o pipefail
base=2ea0c5f
git diff --quiet "${base}" -- docs/specs quint double allium-skill-reference; echo "exit $?"
if v=$(just quint-needed branch "${base}") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Hand-back notes

These notes were written at `963c67c` with uncommitted changes. No baseline `just check`
was recorded for this ticket.

### Reviews

- **T89-1** (step 2): two reviewers read `src/`, one against the specification and one for
  the wire and simplicity, a fixer settled their findings, and a verifier read the result.
  Their reports were scratch files and are not in the repository. Decision 0037 records
  the behaviour they left standing.
- **T89-2** (step 5): not run.

### Gates

`just check`, at `963c67c` with uncommitted changes, passes gates 1 to 16 and stops at
gate 17:

```text
AssertionError: Lists differ: ['scripts/check-effects.sh'] != []
error: recipe `test-ci-changes` failed on line 622 with exit code 1
exit 1
```

The test lists files with `git ls-files`, and the deletion of `scripts/check-effects.sh`
was not staged. The same tree, but for these notes, committed in a scratch copy, passes:

```text
     Summary [   0.290s] 73 tests run: 73 passed, 0 skipped
All checks passed and the worktree is unchanged.
exit 0
```

That commit is not in this repository, so the run at the real commit is still owed.

### `just verify-quint`

`just quint-needed branch 2ea0c5f` printed `quint-needed: fallback: shallow repository`
and `verify-quint=true`, so a local run is owed. It has not run: the machine could not
download Apalache or the Rust evaluator. `docs/specs/`, `quint/` and `double/` do not
differ from `2ea0c5f`.

## Open points

- **The status stays `todo`** until step 5 has run, the work is committed and the
  verification is quoted at that commit.
- **`just verify-quint` is owed and has not run.** See the notes above.
- **Decision 0037's choices** are in force but unruled; its "Choices to overrule" lists
  them for the maintainer.
- **The `rust-change` skill's description is stale.** It still says "either crate with the
  effects boundary". Skill frontmatter is frozen, so changing it, its two bridges and the
  quotation in `docs/reference/agent-contract.md` needs a ruling.
- **T70 names library paths that are gone.** Its behaviour stands (decision 0033) and now
  lands in `src/queue/` and `src/http.rs`; its Files touched needs rewriting before it is
  picked up. The deferred T38 and T39 cite the old crates too.
- **GitHub settings.** The Pages site last deployed may still be served, and turning it off
  is the maintainer's.
