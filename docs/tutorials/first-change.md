---
title: "Make your first change"
kind: "tutorial"
audience: [contributor, agent]
canonical_for: [first_change_tutorial]
requires: []
---

# Make your first change

From a fresh clone to a green gate, through one small change you then put back. The
first run downloads the pixi environment, a Rust toolchain, the tools `tools.txt` and
`tools-source.txt` name, the Allium checker and the hook environments, so it needs the
network, and it needs rustup, pixi, `just` and a C compiler installed first;
[Develop locally](../how-to/develop-locally.md) describes all four.
The change is small on purpose; what matters is that it passes through every layer the
repository has: the code, the test that states what it does, the page that documents it,
and the gate.

Start from a clean worktree: `git status --short` prints nothing. The last step puts the
two files it changes back with `git restore`, which would also throw away any edit of
yours already in `src/main.rs` or `docs/reference/configuration.md`.

## 1. Get the repository running

```console
just initialize
just check
```

`just initialize` installs every pinned tool and the pre-commit hook. It never formats,
stages, commits, tags or pushes. If it complains about a missing tool, read
[Develop locally](../how-to/develop-locally.md), which also says what it installs.

`just check` should end with this line. It is your baseline:

```text
All checks passed and the worktree is unchanged.
```

## 2. See the code

Open `src/main.rs`. It reads the flags of `pachinko serve`, starts the queue, binds the
listener and starts the ticker, the task that lapses leases and drops expired records.
`src/http.rs` turns each request into one message to the queue, and `src/queue.rs` holds
the queue itself. [Architecture](../explanation/architecture.md) tells the rest.

Your exercise changes how often the ticker runs when nobody says: the default of
`--sweep-ms`.

## 3. Read what decides the behaviour

Open `docs/specs/pachinko.allium`. It is the root module: it declares the queue's
entities, rules, surfaces and invariants, and every behaviour of the queue is stated there
before any code implements it. Its `config` block gives five defaults, and `--sweep-ms` is
not among them: how often a tick comes is the service's own choice, so no clause decides
it. Two places state it instead:

- `the_defaults_are_the_documented_ones`, a test at the foot of `src/main.rs`, compares
  every flag's default with a number.
- The table under
  [Service flags](../reference/configuration.md#service-flags) documents it.

## 4. Change something

In `src/main.rs`, halve the default:

```diff
-    #[arg(long, default_value = "1000")]
+    #[arg(long, default_value = "500")]
     sweep_ms: NonZeroU64,
```

Leave the test alone and run the suite. It should fail.

```console
just test
```

```text
    thread 'tests::the_defaults_are_the_documented_ones' (2366) panicked at src/main.rs:132:9:
    assertion `left == right` failed
      left: 500
     right: 1000
```

`left` is what the code says and `right` what the test expected. `.config/nextest.toml`
sets `fail-fast = true` for the default profile, so nextest starts no more tests after the
first failure. To see every failure at once, turn that off; `pixi run` puts the pinned
nextest on `PATH` as the `Justfile` does:

```console
pixi run --frozen cargo nextest run --locked --no-fail-fast
```

A change that no test notices is either already covered or untested. Here the failure is
the point: it shows that somebody promised the old value.

## 5. Change the test and the page to match

Update the number in the test:

```diff
-        assert_eq!(args.sweep_ms.get(), 1_000);
+        assert_eq!(args.sweep_ms.get(), 500);
```

and the row in `docs/reference/configuration.md`, from `1000` (1 second) to `500` (half a
second). No gate compares the page with the code, so this half is yours to remember: the
behaviour, its test and its documentation land together. For a behaviour the
specifications define, the clause moves first and the test is named for the clause it
proves.

Run `just test` again, and every test passes.

## 6. Run the whole gate

```console
just check
```

It runs every recipe in order and proves the run did not modify the worktree. It should
end, as your baseline did:

```text
All checks passed and the worktree is unchanged.
```

Read only the first failure; the later ones are often consequences. If a gate fails, do
not work around it — [Troubleshooting](../operations/troubleshooting.md) covers the
common causes.

## 7. Put it back

This was an exercise, so do not commit it. Restore the two files it changed and confirm
the worktree is clean again:

```console
git restore src/main.rs docs/reference/configuration.md
git status --short
```

For a real change you would commit instead. The pre-commit hook runs the fast,
read-only part of the gate again. It does not run clippy, the tests or coverage, which is
why `just check` comes first. Nothing is pushed until you ask for it.

## What you just touched

A line of code, the test that states what it does, the page that documents it, and the
gate. That is the whole loop; every change after this one is the same shape, and a change
to the queue's behaviour starts by changing a rule in the specification module.

## Related pages

- [Develop locally](../how-to/develop-locally.md)
- [Test and debug](../how-to/test-and-debug.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
