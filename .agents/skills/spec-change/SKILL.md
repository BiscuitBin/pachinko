---
name: spec-change
description: Change an Allium specification and carry the change through the tests and the implementation.
---

# Change a specification

The specifications under `docs/specs/` decide behaviour. Code that disagrees with one is wrong until the specification is changed to say otherwise, so the specification moves first and the implementation follows.

1. Read `AGENTS.md` and `docs/explanation/specifications.md`. Identify which module under `docs/specs/` owns the behaviour; each module's header states its Scope, Includes and Excludes. Today there is one, `docs/specs/pachinko.allium`, the root, which holds the queue domain.
2. Read the whole module before editing, including its `Scope`, `Excludes` and `open question` blocks. A change that belongs in another module's scope goes there instead.
3. Read the `allium` skill for the language, then edit the specification: state the rule as a trigger, its guards and its outcomes. Record what you could not decide as a new `open question` rather than guessing at a product decision.
4. Check that dependent modules still hold. A module others import is depended on by each of them, so a change to a trigger or an entity ripples.
5. Derive the tests from the changed clauses before writing implementation, and confirm they fail first. A test that is already green proves nothing about the new behaviour.
6. Implement until the tests pass. Never weaken a test to make it pass — fix the specification and re-derive instead.
7. Run `just check-specs`. It asserts that every module reports an empty `diagnostics` array — it reads the JSON rather than the exit code, so an `info` diagnostic fails it too — and an untouched checkout is clean, so anything it reports is a regression your change introduced. Fix it at the root; only a construct the pinned checker is verifiably wrong about, or the one further case the handbook admits, may be waived, as a whole-line `-- allium-ignore <code>` comment directly above the diagnosed line with its reason on the comment line above it — the terms are in `docs/how-to/work-with-the-specs.md`. Then run `just analyse-specs`, which asserts the `findings` array is empty as well; a finding cannot be waived, so any finding is a regression to fix at the root. Both are gates now: they run as pre-commit hooks and inside `just check`, and both need `just install-allium` in a fresh worktree.
8. If the change touches a rule, an invariant or a guarantee the Quint model has, update `quint/pachinko.qnt` in the same change. The model is derived from the specification and never leads it; its header lists what it does not model yet, and `docs/decisions/0022-quint-model-of-the-queue.md` holds the rules it moves under. Then run `just check-quint`, which typechecks every module under `quint/` with the pinned Quint CLI and runs no `verify`; it is a gate inside `just check` and not a hook. Then run `just verify-quint`, which verifies the model at the bounds in `quint/verify.txt`, reaches each rule's witness and checks that each mutant under `quint/mutants/` is caught; it is outside `just check`; in CI, the `quint-part` matrix runs each of its parts with `just verify-quint-part` and the `quint` job joins their receipts with `just verify-quint-join`, and the required `check` job needs both. Run both after any change to the model too. In a fresh worktree both need `just install-quint`, and `just verify-quint` also `just install-apalache` and `just install-quint-evaluator`, each of which reaches the network.
9. Run `just test`, then `just check` before handoff.
