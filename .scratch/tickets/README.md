# Work-order tickets for `pachinko`

This directory holds the active, deferred and still-relevant work orders for
`BiscuitBin/pachinko`, a Rust workspace of a library, `libpachinko`, and a service built
around it, `pachinko`. `CONVENTIONS.md` is the shared design every ticket obeys and cites
by section; read it first, then the ticket.

The finished and superseded work orders from the bootstrap, first implementation, Python
double, Apalache, Quint model and Quint Studio series were removed for the clean slate
(decision 0037) and can still be read at commit `2ea0c5f`. New tickets will be written
here when the new implementation is planned.

Pushing, opening pull requests, tagging, filing these as GitHub issues, changing
repository or organisation settings, installing a GitHub App and editing any other
repository are separately authorised actions.

Records written before the move on 2026-12-17 (decision 0036) cite `tickets/<file>`,
which is now `.scratch/tickets/<file>`.

## Index

The `status:` field in each ticket's frontmatter is authoritative; this table is a
snapshot.

| Id | Title | File | Depends on | Parallel with | Status |
| --- | --- | --- | --- | --- | --- |
| T32 | Specification follow-up: expiry count on ack, empty pulls, and two new open questions | `T32-spec-follow-up.md` | T31 | T33, T34 | done |
| T38 | Slow-client spike: the unbounded connection, and existing ways to bound it | `T38-slow-client-spike.md` | T33 | none | deferred |
| T39 | Land the operator listing of the shed queues (question 2) and new-pocket-first (question 6), both ruled | `T39-decide-q2-q6.md` | T35, T40, T49 | none | deferred |
| T50 | Land the lease's id through every layer: a UUIDv7 whose ids only rise, behind LeaseIds handed now, hyphenated lower case on the wire (decision 0025, ruled) | `T50-lease-id.md` | T43 | none | done |
| T70 | Land per-version trace_context carry-through across the specification, library, double, service, catalog and handbook (decision 0033) | `T70-trace-context-propagation.md` | T60, T71 | none | todo |

## Dependency graph

None of the five surviving tickets depends on another surviving ticket; every ticket
named in their `Depends on` cells (`T31`, `T33`, `T35`, `T40`, `T43`, `T49`, `T60`,
`T71`) is `done` and archived at commit `2ea0c5f`.

- **`T70`** (`todo`) stays open to land decision 0033 (`trace_context` carry-through) on
  the new implementation.
- **`T38`** and **`T39`** (`deferred`) stay held for post-MVP work or a maintainer
  decision on moving their rulings.
- **`T32`** and **`T50`** (`done`) stay until the maintainer decides on the unrecorded
  ruling notes they carry (`QueuedHasRecords` in `T32`, and decision 0025's `at`
  amendment note in `T50`).

## How to pick up a ticket

1. Create a worktree on the branch the ticket's `branch:` field names, from `main`,
   after every ticket it depends on has merged:

   ```sh
   branch=ticket/t05-agent-contract
   id=T05
   supacode repo worktree-new --branch "$branch" --base main --name "$id"
   ```

   Outside a Supacode terminal:

   ```sh
   branch=ticket/t05-agent-contract
   id=T05
   git worktree add ../"$id" -b "$branch" main
   ```

   `branch` is the ticket's `branch:` field (`ticket/t05-agent-contract`) and `id` is
   the ticket id (`T05`).

   Then run `just initialize` in the new worktree (network, authorised), except in T00,
   which creates the `Justfile`. The `Justfile` puts the worktree's own gitignored
   `.pixi/` and `.tools/` on `PATH`, so a new worktree has no tools until it runs.
   L `scripts/initialize.sh` skips `install-hooks` in a secondary worktree, so
   `just initialize` runs once in the primary checkout, on an up-to-date `main`, before
   its first worktree. Only that run installs the shared hook shim and prepares the hook
   environments. The bootstrap's primary checkout ran it for T18 item 1, at `7dbed57`.

   Except in T00, run `just check` before changing anything, and quote its last line in
   the hand-back notes as the baseline. If it is red, stop: `main` is broken, and the fix
   is a `main` pull request, not part of this lane (`CONVENTIONS.md` §11).

2. Read `CONVENTIONS.md`, then the ticket. Read the L, B and T files the ticket names at
   the commits `CONVENTIONS.md` §0 pins, with `git -C <clone> show <commit>:<path>`.
   Never modify a clone.
3. Edit only the files the ticket lists, plus the `status:` line and hand-back notes of
   the ticket itself. A change needed elsewhere is handed back, not made.
4. Run the ticket's verification commands and quote their output in the hand-back notes,
   each headed by the commit it ran at and showing its exit status. A check that passes by
   printing nothing is preceded by its positive control, whether or not the ticket writes
   one out (`CONVENTIONS.md` §11).
5. At each **Adversarial review** the ticket marks, follow `CONVENTIONS.md` §14 before
   going on.
6. Commit on the ticket branch. Before asking to push, `git fetch origin` (network,
   authorised), rebase onto, or merge, `origin/main`, rerun `just check`, and rerun the
   ticket's verification commands, replacing each quote with one headed by the resulting
   commit (`CONVENTIONS.md` §11). If it goes red only after the rebase or merge, hand the
   conflict back instead of editing another lane's files.
7. Pushing and opening the pull request are separately authorised: stop and ask.

## Definition of done

`just check` is green in this repository, on the ticket branch rebased onto, or merged
with, the current `main`: its output ends with
`All checks passed and the worktree is unchanged.`, and `git status --short` prints
nothing after the ticket's commit. The ticket's acceptance
criteria are met, its verification commands ran with the output quoted in the hand-back
notes, the adversarial reviews the ticket names have run (`CONVENTIONS.md` §14) and every
valid finding is fixed or handed back, every open point is answered or explicitly
carried forward, and the ticket's `status:` is `done` in the same pull request. A
ticket is done when its gate passes, not when its files exist.

## Ticket format

Every ticket carries frontmatter (`id`, `title`, `status`, `depends_on`, `parallel_with`,
`branch`, `estimated_size`) and these sections in this order: Context, Goal, Non-goals,
Files touched, Steps, Acceptance criteria, Verification, Hand-back notes, Open points.
Files touched is a table whose first cell is the path as a code span. Steps mark each
review checkpoint with a bold **Adversarial review** paragraph that cites
`CONVENTIONS.md` §14. Repository paths and URLs are written as code spans, never as
links, because the hook gate runs lychee offline over this directory. A source file is
cited as its letter and a code span, L `Justfile`, so that every citation can be checked
against its pinned commit.
