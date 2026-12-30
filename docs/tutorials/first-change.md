---
title: "Make your first change"
kind: "tutorial"
audience: [contributor, agent]
canonical_for: [first_change_tutorial]
requires: []
---

# Make your first change

Complete [Develop locally](../how-to/develop-locally.md) first. Confirm your worktree is
clean before editing, because the final `git restore` discards any edits in the two files
this exercise touches:

```console
git status --short
just check
```

`git status --short` must print nothing, and `just check` must end with:

```text
All checks passed and the worktree is unchanged.
```

Two tests check the version line that `run` writes:

```mermaid
flowchart LR
    Run["run in crates/pachinko/src/lib.rs"] -- "writes to buffer" --> Unit["run_writes_the_version in lib.rs"]
    Main["main in crates/pachinko/src/main.rs"] -- "calls" --> Run
    Main -- "prints stdout" --> Bin["binary_prints_the_version in tests/binary.rs"]
```

## Change the version line

In `crates/pachinko/src/lib.rs`, change the line inside `run`:

```diff
-    writeln!(out, "pachinko {}", libpachinko::version())
+    writeln!(out, "pachinko version {}", libpachinko::version())
```

Run `just test`. Both tests normally fail, though `nextest` stops starting tests after the
first failure so you may see only one. The assertion prints byte lists: `left` is what the
code wrote, and `right` is what the test expects. The `left` list is longer by the bytes
of `"version "`.

## Update both tests

Make this same one-line change in `run_writes_the_version` inside
`crates/pachinko/src/lib.rs` and in `binary_prints_the_version` inside
`crates/pachinko/tests/binary.rs`:

```diff
-    format!("pachinko {}\n", libpachinko::version()).into_bytes()
+    format!("pachinko version {}\n", libpachinko::version()).into_bytes()
```

Run `just test` again. All three tests pass, followed by `libpachinko`'s doc test.

## Run the full gate

Run `just check`. It ends with the same line as at the start:

```text
All checks passed and the worktree is unchanged.
```

## Undo the exercise

Restore both files and confirm `git status --short` prints nothing:

```console
git restore crates/pachinko/src/lib.rs crates/pachinko/tests/binary.rs
git status --short
```

## Next steps

In a real change, code, tests and docs land in one commit. Any change to queue behaviour
starts in the specification
([Work with the specifications](../how-to/work-with-the-specs.md)). See
[Contributing](../../CONTRIBUTING.md) for the pull request workflow.
