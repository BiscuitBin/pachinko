---
id: T112
title: "Write-ahead log spike: shared test bench and form B (board first)"
status: todo
depends_on: [T111]
parallel_with: []
branch: ticket/t112-write-ahead-log-bench-and-board-first
estimated_size: L
---

# T112: Write-ahead log spike: shared test bench and form B (board first)

## Context

`T111` surveyed prior art on write-ahead logs. This ticket builds the shared throwaway test
bench and runs form **B** (board first, replies wait) from request to restart. `T113` (form A)
and `T114` (form C) branch from this ticket's prototype commit, `T115` tests SlateDB with B and
C, and `T116` compares all three on one commit for the maintainer's decision. Standing rules
come from `docs/specs/pachinko.allium`, decisions `0019`, `0020`, `0025`, and `0026`,
`docs/reference/http-api.md`, `.scratch/research/storage-durability/options-and-gcp-costs.md`
(`39e5d65`), and `.scratch/tickets/T110-board-actor-spike.md` (`origin/main`, `a5600a0`).
Follow `.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-02

- **Two rules:** a client gets a reply only after its change is in the log; no client sees
  another request's change before that change is in the log.
- **Unsaved work:** a request may use an unsaved change if no client sees it before the save.
  Every answer waits, including refusals, reads, and `NoPocketAvailable`. Service logs and
  metrics may run ahead. (B drops the board and reloads saved state after a failed save: a
  proposal of the team.)
- **Separate log writer:** log writes do not run on the board's thread. Repeating a save on
  the board's thread is allowed (used here as a comparison yardstick — proposed by the team).
- **Forms and priority:** A, B, and C in groups are all built and compared on one log and set
  delays. Throughput comes first after correctness and durability; waiting time above 200 ms
  alone does not rule a form out. No limit is set yet; measure both.
- **Restart and memory:** kill at many points and verify every caller promise still holds
  (leases, rising lease IDs, remembered ranks including left keys), plus measure restart time
  for small and large boards. Keep the whole board in memory for the spike.
- **Outcome and authority:** throwaway code on an unmerged branch, measured evidence, and a
  decision by the maintainer after `T116`.

### The three forms in plain words (proposed by the team; referenced by `T113`–`T116`)

| Form | What one save holds | Order | Failed save | Restart on our log |
| --- | --- | --- | --- | --- |
| **A, log first** | The request plus outside inputs (clock reading, ID seed, ticks, settings, rule version) | Save group, change board, reply | Unapplied requests fail (check log tail if unclear); board stays | Load snapshot and run saved requests again |
| **B, board first** | The whole outcome (pockets, records, remembered ranks, leases, lapse counts, shed queues, counters, `latest`, `last_lease_id`) | Change board, save group off-thread, hold every reply until saved | Fail held replies past last good save, drop board, reload saved state | Load snapshot and put saved changes back; no request is judged again |
| **C, plan first** | The whole outcome, as in B | Plan group without changing committed board, save off-thread, apply, reply | Drop unapplied plans (check log tail if unclear); committed board stays | Load snapshot and put saved changes back, as in B |

## Goal and non-goals

**Goal:** On unmerged branch `prototype/write-ahead-log` (branch name proposed by the team),
build the shared stand-in board, off-thread writer, delayed byte log, load driver, crash
harness, form **B**, and two non-candidate yardsticks (no log, and grouped save on the board
thread). Record all figures and the prototype commit in hand-back notes.
**Non-goals:** No product code under `crates/`; no SlateDB or Docker (`T115`); no edits to
`docs/`, `Justfile`, or `scripts/` on the ticket branch; no decision made here.

## Shared bench design (proposed by the team)

- **Stand-in board:** supports `publish` (single and batch `POST /records`, up to 1,000 rows),
  `pull`, `ack`, `nack`, `renew`, `release`, `get_lease` read (`GET /consumers/{id}/lease`),
  `ticks` (lapses and decays), `EqualRank`, `LeaseNotActive`, `NoPocketAvailable`,
  `NothingClaimed`, dead letters, discards, remembered ranks (kept after a key leaves),
  `next_position`, `latest`, and `last_lease_id`. Drops `MarkConflict`, `LeaseNotYours`, and
  `RecordNotHeld` (proposed by the team). Uses 1 KiB–64 KiB payloads, 1,000+ pockets, and
  lease ends with 100 held records so saving whole outcomes does real work.
- **Off-thread writer, yardsticks, and shared byte log:** log writer runs off the board thread
  behind a bounded channel. One log keeps checksums, torn-tail trimming, a write-time
  generation fence, and one snapshot rule reused by A, B, and C: a snapshot names the last
  change it holds, and counts only once the log is saved up to there; until then the older
  snapshot and its log stay. Set artificial delays (**0, 5, 50, 150 ms**) added once per
  flushed group (verify flush count equals group count). State for each run whether real disk
  `sync_data` is on. Yardsticks (not candidates): (a) **no log** (run once in its own row, with
  its bottleneck named, delay and grouping marked inapplicable), (b) **save on the board
  thread** using the same groups.
- **What `T113` and `T114` get:**
  1. The log stores raw bytes and does not know their meaning.
  2. One plug-in point for a form: take a request, hear "saved up to n", hear "failed after n",
     give a snapshot, and restart.
  3. Crash, fault, and load trials take the form's name as an argument; B and both yardsticks
     already run that way.
  4. Hand-back notes record the seed, load, list of group limits tried, snapshot rule, board
     sizes, commands, and prototype commit. `T113` and `T114` may add to the shared part and
     try larger group limits (`T116` then tries them for all forms); any change to delays,
     load, or what is counted stops the ticket.

## Trials and measures (all proposed parameters marked)

1. **Throughput and wait (ranking trial):** fix one seeded load in rounds that leave the board
   as large as it was: publish 100 records (single and in batches) from a fixed set of keys
   with rising ranks, pull them, mark all 100 (90 acks, 10 nacks), renew and read the lease
   once, release; 8% refusals beside them; ticks every 100 ms; most payloads 1 KiB, a few
   64 KiB; short times for discards and dead letters; 5 s warm-up, 30 s measured (all
   proposed). A run whose memory still grows does not count. Drive requests at a set arrival
   rate or from far more callers than one group holds. Allow a small fixed number of saves at
   once (the same for all forms) and state what the group limit counts (track counted commands
   and total replies). For each delay (0, 5, 50, 150 ms), raise both load and group limit until
   throughput stops growing. The bench records the order in which requests and ticks ran. For
   every run with a log, an answer counts only if it is true at its own place in that order and
   **the log itself** had saved everything up to that place when the answer left (the form's
   own number is not trusted). Report **requests/s and records/s first**, then p50/p99 wait
   (ms), and beside each figure name what stopped it (group limit, inbox, board thread, bytes,
   or load driver). A figure capped by a limit or driver does not rank the forms.
2. **Crash and leak proof (with three planted faults):**
   - Kill at **named points** while delay is at least 50 ms so the board stands ahead of the
     log: changed but not sent; during save; saved but not answered; a tick ended a lease and
     an ack was refused while the tick is not saved yet (working out the refusal early is
     allowed; letting it out early is the fault); mid-tick with several lapses; mid-end of a
     100-record lease; while a snapshot is taken; and **during a restart**. Plus 20 seeded
     random `SIGKILL` runs (proposed).
   - Record every answer that left — writes, refusals, `NoPocketAvailable`, and `get_lease`
     reads — and check each by trial 1's rule (true at its own place in the recorded order, and
     saved up to that place by **the log itself** when the answer left; the form's own number
     is not trusted), plus restored leases, rising `last_lease_id`, `board.latest`, counters,
     and remembered ranks (for a departed key, lower rank is stale and equal rank is refused).
   - Prove the test fails on three planted faults: (a) an answer sent before its save, (b) a
     refusal (`EqualRank` or `LeaseNotActive`) that skips waiting, (c) a `get_lease` read that
     skips waiting.
   - Because `SIGKILL` keeps the OS page cache and does not test a power cut, run a storage
     wrapper that drops all un-fsynced bytes on crash; assert `> 0` unsynced bytes were dropped
     and prove leaving out `sync_data` on purpose makes the check fail.
3. **Failure, stall, clock, fence, and handover trials (run once here when shared):**
   - **Failed save:** B fails parked replies past the last good save, drops the board, reloads
     saved state, and resumes cleanly.
   - **Hung save and full writer inbox:** confirm bounded backpressure and no hole in B
     (reserve inbox slot before mutating the board).
   - **Clock behind saved time:** restart with the clock stepped back before `board.latest`;
     confirm `board.latest` never moves back (decision `0026`).
   - **Writer dies while board lives:** kill the log writer while the board runs; confirm both
     stop and rebuild together with zero lost or split state.
   - **Board dies while old writer finishes + write-time fence:** panic the board while the old
     writer finishes flushing; confirm **no success goes to a caller for a change the new board
     lacks**. Pause the old writer between its generation check and its write, then resume it;
     confirm the log rejects the write at commit time and leaves saved data intact.
   - **Long stall (two cases in one fixture, run here for B):** stall saves past `lease_ttl`,
     polling ticks first (decision `0019`). With a full writer inbox, check for lease loss
     while renewals wait. With free inbox places, a deliverable record left, and one lapse
     below the parking limit, submit `Pull(c1)`, advance past expiry, then submit `Pull(c2)`
     before releasing the stalled save. Record what runs and whether `c1` receives an expired
     lease. `T116` repeats both cases for all forms.
   - **Actor handover (team extension of `T110`):** verify (a) the next command runs on the
     board while an earlier save waits, (b) a waiting caller gets a clear error when the board
     fails (reply sender lives outside the actor), and (c) record whether the caller's inbox
     place is held or freed while the save runs.
4. **Restart time and snapshot cost:** using the shared snapshot rule, measure cold restart
   time for **two board sizes** (small: 100 pockets, 1,000 live records, 1,000 remembered
   ranks, 10 leases; large: 10,000 pockets, 100,000 live records, 500,000 remembered ranks,
   1,000 leases — proposed) crossed with **two history lengths since the last snapshot** (short:
   1,000 changes; long: 50,000 changes — proposed). Measure once what taking a snapshot costs
   (throughput drop and longest pause).

## Files touched

- `ticket/t112-write-ahead-log-bench-and-board-first`:
  `.scratch/tickets/T112-write-ahead-log-bench-and-board-first.md` (`status:` and hand-back
  notes naming the prototype commit, exact load/limits, and figures).
- `prototype/write-ahead-log` (unmerged): `prototype/wal/` (own `[workspace]` and `Cargo.lock`)
  and `Justfile` (prototype-only recipes `prototype-wal-crash` and `prototype-wal-bench`).
  Merging this ticket authorises fetching `tokio` and its dependencies from crates.io for this
  prototype. Any other crate needs a question.

## Steps

1. Pick up per `CONVENTIONS.md` §11 (`just initialize`, baseline `just check`), check `T111`'s
   approved updates, and create `prototype/write-ahead-log` in a second worktree from the same
   base commit.
2. Build `prototype/wal/` (stand-in board, off-thread writer, byte log, snapshot rule, form B,
   yardsticks, plug-in seam) and prototype-only `just` recipes.
3. Run trials 2, 3, 4, and 1 in order (crash/leak + planted faults + power-cut drop, shared
   fault/handover trials, restart/snapshot times, then saturated throughput).
4. Run `just check` on both branches. Run one `CONVENTIONS.md` §14 review checkpoint (both
   reviewers receive the same commit pair and both diffs). Record the commit pair, load
   settings, outputs, and verdicts in hand-back notes, commit `status: done`, and ask before
   pushing (downstream tickets need this ticket merged and this prototype commit at hand;
   pushing the unmerged prototype branch is a separate question).

## Acceptance criteria

- All four trial groups pass through prototype-only `just` recipes on
  `prototype/write-ahead-log`, with all three planted leak faults and the skipped-sync fault
  quoted failing non-zero, and the power-cut wrapper dropping `> 0` unsynced bytes.
- Throughput (requests/s and records/s first) and wait (p50, p99) are quoted with each
  bottleneck named, `no log` in its own row, and restart times quoted for both board sizes and
  both history lengths plus snapshot cost.
- All four items in "What `T113` and `T114` get" hold so A and C plug in without altering the
  shared byte log, delays, load, or counting rules.
- Only this ticket changes on the ticket branch, one `CONVENTIONS.md` §14 review ran on the
  exact commit pair, `just check` passes, and `git status --short` is empty.
