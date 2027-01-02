---
id: T113
title: "Write-ahead log spike: form A (log first) on the shared bench"
status: todo
depends_on: [T112]
parallel_with: [T114, T115]
branch: ticket/t113-write-ahead-log-log-first
estimated_size: M
---

# T113: Write-ahead log spike: form A (log first) on the shared bench

## Context

`T112` built the shared test bench, byte log, snapshot rule, and crash and load tests on
`prototype/write-ahead-log`, and holds the full table of forms A, B, and C. This ticket adds
grouped form **A (log first)** on that bench, beside `T114` and `T115`, before `T116` compares
all three. Follow `.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-02

Two rules hold: no reply before the change is logged, and no client sees another's unlogged
change. Form A in groups runs on the same off-thread log and delays as B and C so only the form
differs. Throughput comes first after correctness and durability; waiting time above 200 ms
alone does not rule a form out. Kill/restart proves leases, rising lease IDs, and remembered
ranks (including left keys) survive, plus restart time for small and large boards. Throwaway
code stays unmerged; the maintainer decides after `T116`.

### Added on 2027-01-02

A reading of the whole plan found steps that no ticket covered. The maintainer allowed adding them
to `T113` to `T116`. How each one is done is proposed by the team.

- Trial 4 below. Its rows are built in `T114`, in the shared crash tests, and run here for form A.
- Trial 2 says more exactly what to record when a saved request panics in replay.
- From `T111`'s report: trials 2 and 3 and the acceptance criteria.
  The maintainer's answer on all four of its proposed changes: "All four (Recommended)".

## What differs from `T112` for form A (proposed by the team)

- **What is saved:** each incoming request plus every outside input needed for exact replay —
  the plain clock reading (`now`) for each request, the lease-ID seed (decision `0025`), every
  tick with its timestamp and order, the five board settings in force, and a rule/format
  version. Uses `T112`'s shared snapshot rule.
- **When the board changes and restart:** the board changes only *after* the off-thread writer
  confirms the group is saved. Either the board or the writer may own admission. Log raw time;
  derive `latest` and lease IDs during ordered apply. No tick bypasses the log (decision
  `0019`). On restart, load the latest snapshot and replay only entries after its recorded
  position, in order.
- **No SlateDB run here:** per the 2027-01-02 ruling, SlateDB runs with B and C in `T115`.

## Trials (only what depends on form A)

1. **Exact replay check (with two planted faults):** run a seeded mixed workload (including
   ticks, clock step-backs, and 100-record releases), replay from scratch, and assert exact
   board equality (pockets, positions, held sets, marks, remembered ranks, shed order,
   `next_position`, `latest`, `last_lease_id`, active leases). Assert ticks cannot bypass the
   log. Prove the replay check fails on two planted faults: (a) leaving out a tick, and (b)
   leaving out a board setting. (Early answers are caught by the shared crash test below.)
2. **Failed save and ambiguous tail:** prove a definite pre-write failure leaves the board
   unchanged without reloading, while an unclear write checks the log tail before answering
   later requests. If the bench allows more than one save at once, run the failed save with a
   later save already under way, and prove nothing from the later save counts or is answered.
   Record what happens if a saved request panics during replay: whether the form
   can start again at all, what it takes to start it, and whether an answered change is lost by
   that. Do not add a rule for skipping such a request; whether one may be skipped is the
   maintainer's decision.
3. **Form-dependent shared trials from `T112`:** run `T112`'s exact **throughput and wait**
   (with bottlenecks named and records/s beside requests/s), **crash and leak**, **full writer
   inbox**, and **restart time** (both board sizes x both history lengths, plus snapshot cost).
   Run all planted faults of `T112` through the shared crash test (plus the unsynced-drop power
   cut). Other `T112` trials stay in `T112` (`T116` runs the long-stall trial once for A, B,
   and C).
4. **The three added rows, for form A:** requests lost in one crash, an ordinary stop with a save
   under way, and a disk that hangs (`T114`, trial 4). If `T114` is not ready, `T116` runs them
   for form A and the hand-back notes say so.

**Rule on shared bench code:** follows `T112`'s rule (`T113` may add to the shared bench and
try larger group limits; any change to delays, load, or what is counted stops the ticket).

## Files touched

- `ticket/t113-write-ahead-log-log-first`: `.scratch/tickets/T113-write-ahead-log-log-first.md`
  (`status:` and hand-back notes).
- `prototype/write-ahead-log-a` (unmerged, from `T112`'s prototype commit; name proposed by the
  team): `prototype/wal/` and `Justfile` (`prototype-wal-a-crash`, `prototype-wal-a-bench`).
  No new crates or Docker images fetched.

## Steps

1. Pick up after `T112` merges to `main` with `T112`'s named prototype commit at hand
   (`CONVENTIONS.md` §11: `just initialize`, baseline `just check`). Branch
   `prototype/write-ahead-log-a` in a second worktree from `T112`'s prototype commit.
2. Plug grouped form A and its replay check into `T112`'s seam behind the two `just` recipes,
   then run all three trial groups (quoting both replay planted faults).
3. Run `just check` on both branches and one §14 review (same commit pair and both diffs).
   Record commit pair, figures, outputs, and verdicts in hand-back notes, commit `status: done`,
   and ask before pushing (pushing the unmerged prototype branch is a separate question).

## Acceptance criteria

- `just prototype-wal-a-crash` and `just prototype-wal-a-bench` pass on `T112`'s unchanged log,
  delays, load, and counting rules (following `T112`'s group-limit rule); missing-tick,
  missing-setting, and early-answer planted faults are quoted failing non-zero. All planted
  faults of `T112` ran through the shared crash test (plus the unsynced-drop power cut).
- Requests/s, records/s, what stopped each run, wait (p50, p99), failed-save/full-inbox
  results, and restart times (2 sizes x 2 histories + snapshot cost) are recorded.
- The result of a saved request that panics in replay is recorded, and trial 4 is recorded or
  handed to `T116` by name.
- Only this ticket changes on the ticket branch, one §14 review ran on the commit pair,
  `just check` passes, and `git status --short` is empty.
