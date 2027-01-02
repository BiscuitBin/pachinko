---
id: T114
title: "Write-ahead log spike: form C (plan first, in groups) on the shared bench"
status: todo
depends_on: [T112]
parallel_with: [T113]
branch: ticket/t114-write-ahead-log-plan-first
estimated_size: L
---

# T114: Write-ahead log spike: form C (plan first, in groups) on the shared bench

## Context

`T112` built the shared test bench, byte log, snapshot rule, and crash and load tests on
`prototype/write-ahead-log`, and holds the full table of forms A, B, and C. This ticket adds
grouped form **C (plan, save, then change)** on that bench, beside `T113`; `T115` then tests
SlateDB with B and C from here, before `T116` compares all three. Follow
`.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-02

Two rules hold: no reply before the change is logged, and no client sees another's unlogged
change. Form C in groups runs on the same off-thread log and delays as A and B so only the form
differs. Throughput comes first after correctness and durability; waiting time above 200 ms
alone does not rule a form out. Kill/restart proves leases, rising lease IDs, and remembered
ranks (including left keys) survive, plus restart time for small and large boards. Throwaway
code stays unmerged; the maintainer decides after `T116`.

### Added on 2027-01-02

A reading of the whole plan found steps that no ticket covered. The maintainer allowed adding them
to `T113` to `T116`. How each one is done is proposed by the team.

- Trial 4 below: three rows in the shared crash tests, for every form on this branch.
- From `T111`'s report: the place of the draft and trials 1 and 2.
  The maintainer's answer on all four of its proposed changes: "All four (Recommended)".

## What differs from `T112` for form C (proposed by the team)

- **What is saved:** the exact same whole-outcome changes that B saves (`T112`), using `T112`'s
  shared snapshot rule.
- **When the board changes:** the board plans each request in a group against the committed
  board plus earlier pending plans, sends the planned outcomes to the off-thread writer, and
  applies them to the committed board only after the save succeeds.
- **Where the draft lives:** choose and document one draft design—a change overlay reaching
  inside pockets, a working copy beside the committed board, or collections that keep a saved
  view and a newer view side by side—and measure its **lines of code, pocket-boundary
  complexity, and peak extra memory**.
- **Failed save and restart:** restart loads the snapshot and puts saved changes back, as in B.
  On a definite save failure, discard all unapplied plans (including dependent ones) while
  leaving the committed board untouched without reloading; on an unclear save, check the log
  tail before planning again. (SlateDB's closed-handle behaviour is tested separately in `T115`.)

## Trials (only what depends on form C)

1. **Draft cost and failed-plan cleanup:** measure peak extra memory (under 100-record lease
   ends and 64 KiB payloads) and code footprint of the draft. Prove a failed group drops
   dependent plans cleanly and leaves the committed board unchanged. If the bench allows more
   than one save at once, run the failed save with a later save already under way, and prove
   nothing from the later save counts or is answered.
2. **Planted early-answer faults:** prove the crash/leak harness fails if an **answer** (write,
   refusal via an early error return, `get_lease` read, or `NoPocketAvailable`) leaves to a
   caller before its plan is saved — and include a
   passing run where the same answer is worked out privately on pending plans and sent only
   after the save.
3. **Form-dependent shared trials from `T112`:** run `T112`'s exact **throughput and wait**
   (with bottlenecks named and records/s beside requests/s), **crash and leak** (including
   unsynced-drop power cut), **full writer inbox**, and **restart time** (both board sizes x
   both history lengths, plus snapshot cost). Other `T112` trials stay in `T112` (`T116` runs
   the long-stall trial once for A, B, and C).
4. **Three added rows in the shared crash tests (B and C here; A in `T113` or `T116`).** They
   record behaviour, and each has a planted fault that it catches:
   - **Requests lost in one crash:** crash the board while several groups wait for their save.
     Count the requests that were taken and lost, taken and found saved after the restart, and
     still waiting in the inbox, and record what each caller hears. Name the upper bound that
     follows from the group limit and the number of saves at once.
   - **An ordinary stop with a save under way:** stop the service in the normal way. Every
     request it had accepted is answered after its save, and a restart shows all of it. Record
     how long the stop waits.
   - **A disk that hangs:** one save never returns. Record how many requests the board still
     takes, how many callers wait, what they hear, and whether anything ends the stall or the
     stop. Add no time limit of your own; the limits are the maintainer's decision.

**Rule on shared bench code:** follows `T112`'s rule (`T114` may add to the shared bench and
try larger group limits; any change to delays, load, or what is counted stops the ticket).

## Files touched

- `ticket/t114-write-ahead-log-plan-first`: `.scratch/tickets/T114-write-ahead-log-plan-first.md`
  (`status:` and hand-back notes).
- `prototype/write-ahead-log-c` (unmerged, from `T112`'s prototype commit; name proposed by the
  team): `prototype/wal/` and `Justfile` (`prototype-wal-c-crash`, `prototype-wal-c-bench`).
  No new crates or Docker images fetched; SlateDB and Docker wait for `T115`.

## Steps

1. Pick up after `T112` merges to `main` with `T112`'s named prototype commit at hand
   (`CONVENTIONS.md` §11: `just initialize`, baseline `just check`). Branch
   `prototype/write-ahead-log-c` in a second worktree from `T112`'s prototype commit.
2. Plug grouped form C (reusing B's saved format and `T112`'s seam) and draft-cost checks
   behind the two `just` recipes, then run trials 1–3.
3. Run `just check` on both branches and one §14 review (same commit pair and both diffs).
   Record commit pair, figures, outputs, and verdicts in hand-back notes, commit `status: done`,
   and ask before pushing (pushing the unmerged prototype branch is a separate question).

## Acceptance criteria

- `just prototype-wal-c-crash` and `just prototype-wal-c-bench` pass on `T112`'s unchanged log,
  delays, load, and counting rules (following `T112`'s group-limit rule); draft cost,
  failed-plan cleanup, planted early-answer failures, and private-plan pass are quoted.
- Requests/s, records/s, what stopped each run, wait (p50, p99), full-inbox result, and restart
  times (2 sizes x 2 histories + snapshot cost) are recorded.
- The three added rows ran for B and C, each with its planted fault caught, and the counts and the
  upper bound of requests lost in one crash are recorded.
- Only this ticket changes on the ticket branch, one §14 review ran on the commit pair,
  `just check` passes, and `git status --short` is empty.
