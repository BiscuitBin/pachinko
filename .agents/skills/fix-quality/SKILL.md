---
name: fix-quality
description: Diagnose and repair a failing quality gate at its root instead of suppressing the finding.
---

# Fix a failing gate

1. Read `AGENTS.md`, then reproduce with the narrowest recipe rather than the whole gate. `just check` names the recipe that failed; run that one alone.
2. Dispatch on which gate failed:
   - `check-toolchain` — cargo is not rustup's proxy, or rustup is missing. Put `~/.cargo/bin` first on `PATH`; the pin in `rust-toolchain.toml` is honoured only through that proxy. If it says the active toolchain must be the pin, `RUSTUP_TOOLCHAIN` or a `rustup override` outranks the file, or the pin is missing: unset the variable or run `rustup override unset`, then `just install-toolchain`.
   - `lock-check` — run `just lock`, which reaches the network and so needs explicit authorization, and read the lockfile diff before accepting it.
   - `lint` — a pre-commit hook failed. A hook named after a gate (`fmt-check`, `toml-check`, `deps-unused`, `validate-docs` and `diagrams` for `check-docs`, `validate-agents` for `check-agents`, `check-specs`, `analyse-specs`) goes to that gate's line below. For the rest (Markdown, typos, links, shell, workflows, secrets, whitespace), run `just fix` for what a fixer can repair, then fix the remainder by hand; a secret found by `ripsecrets` is removed, never allowlisted.
   - `fmt-check` or `toml-check` — run `just fix`; never hand-format to match.
   - `clippy` — fix the code. A lint that is wrong for one item gets `#[expect(lint, reason = "...")]` on that item; a lint that is wrong for the crate is changed in the lint table in `Cargo.toml` with a comment saying why, never disabled at the call site with `allow`.
   - `metrics` — lower the complexity, cohesion or coupling rustqual reports. Never raise a threshold in `rustqual.toml`. A version mismatch means `just install-tools`, a network recipe that needs explicit authorization, has not run in this worktree.
   - `coverage` below the floor — add the missing test. Never lower `coverage_floor` in the `Justfile`.
   - `doc` — usually a broken intra-doc link; private items are documented too, and warnings are errors there.
   - `deny` or `deps-unused` — a licence, a ban or an unused dependency; a new dependency is a decision recorded per decision 0007, and `just fix` runs `cargo shear --fix`.
   - `check-docs` — a frontmatter list that disagrees with `docs/manifest.yml` is usually list order; the comparison is order-sensitive. A diagram mismatch or missing SVG from `scripts/diagrams.py --check` is fixed by running `just diagrams`; an SVG nothing draws is added to `scripts/diagrams.py` or removed.
   - `check-agents` — a bridge under `.claude/` or `.codex/` has grown content, or a managed file is missing from the inventory.
   - `check-specs` or `analyse-specs` — hand to the `spec-change` skill; a diagnostic is a regression and a finding cannot be waived.
   - `check-quint` — read the gate's own line, which starts `check-quint:`. One that ends `run just install-quint` means the Quint CLI under `tools/quint/node_modules/` is missing, linked or not the version `tools/quint/package.json` pins: run `just install-quint`, a network recipe that needs explicit authorization, and where the line names a symlink remove the link itself first, not its target, because the recipe installs through a linked `node_modules` and leaves the link. `<file> does not typecheck` means `just quint typecheck <file>` failed, for whatever reason, and the output above the line says why. Where Quint reports an error in the module, fix the module, keeping the model to the specification it is derived from (decision 0022), and hand a specification change to the `spec-change` skill. Where the CLI itself did not start or could not load one of its own files, the module is not at fault: `docs/operations/troubleshooting.md` says what to repair, by what the output above the line shows, and never edit a module to clear it. `no .qnt file` means `quint/` or its model is gone, and the gate never passes over zero files. `the temporary directory <dir> is not a writable directory` or `the temporary directory <dir> is inside a Git worktree` means the helper tests cannot run there: set `TMPDIR` to a writable directory outside any worktree, and change no file. `helper unit tests under scripts/tests/ failed` means the offline `unittest` suite for `scripts/verify-quint-model.py` and `scripts/verify-quint.sh` failed: read the output above the line and fix the helper, runner, `quint/costs.txt`, `.github/workflows/ci.yml` or test. The gate runs no `verify`, so a green one says nothing about what the model checks.
3. Distinguish an unreachable branch from an untested one. Defensive code no input can reach should be removed, not covered by a contrived test.
4. Never disable a gate to make a run green. A suppression is a last resort: one rule, one line, with a stated reason.
5. If a recipe changed the worktree, that is a defect in the recipe — checks are read-only. Fix the recipe.
6. Run the narrow recipe, then `just check` to confirm nothing else moved.
