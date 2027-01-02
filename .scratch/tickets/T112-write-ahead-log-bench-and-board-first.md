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

## Hand-back notes

**Prototype commit: `cac2d3d`** on the unmerged local branch `prototype/write-ahead-log`. The branch starts at `5375700`, the last commit of `T111`, as this ticket's branch does. `T111` still waited for the maintainer's answer to its four proposed changes when this ticket started; the team started anyway; that was the team's decision and not the maintainer's. What was built for those proposals is marked **extra** and is not chosen by the maintainer.

### Result in short

**Form B (board first, answers held) did not leak and lost nothing in any trial,** and it gave 1.5 to 3.4 times the records/s of the same form that saves on the board's own thread. This says nothing about A or C; `T116` compares.

- **Throughput:** about 840,000 to 900,000 records/s with no delay and no sync, 612,000 to 615,000 with a real sync, and 493,000 to 494,000 when each save takes 150 ms longer. Without any log the same board reaches 1.33 to 1.35 million. On the board's thread it is 570,000, 342,000 and 146,000.
- **Waiting time** follows the size of the groups: half of the answers within 1.3 ms at 0 ms without sync, and within about 310 ms at 150 ms with the largest load.
- **Restart:** 0.02 to 0.12 s for a small board, 0.17 to 0.25 s for a large one.
- **A lease can be lost although it was renewed in time,** and a consumer can receive a lease that has already ended, when saves stand still for longer than a lease (trial 3).

### What was built

| Part | Where in `prototype/wal/src/` |
| --- | --- |
| Stand-in board, 38 tests from the specification written without reading the board | `board.rs`, `board_tests.rs` |
| Byte log: segments, checksums, generations as a fence, snapshots | `log.rs`, `disk.rs` |
| Writer threads, gate for answers, host on the board's thread | `writer.rs`, `gate.rs`, `host.rs` |
| Form B, and `late`, a test form that runs inputs after their save (**extra**) | `forms/b.rs`, `forms/late.rs` |
| Order of events, audit with its own reader of the files, power cut | `recorder.rs`, `audit.rs` |
| Crash rows and planted faults; load run; restart trial | `crash.rs`, `faults.rs`, `load.rs`, `bench.rs`, `restart.rs` |

### How a lie is caught

- The service runs in a child process. It writes one ordered stream: each input with its place, each save (written by the log itself), each answer (written by the caller's end), each event on the disk. The surviving parent reads it.
- **An answer whose place is not covered by an earlier save line is a leak.** After the kill the parent reads the files with its own reader, as they are and after a power cut, and then runs all inputs on a fresh board and compares every answer and the whole restored board.
- **Power cut:** the parent puts back what was last synced, for each file and each folder entry. So one kill is tried as a dead process and as a power cut.
- Limit: the audit uses the same `board.rs` as the forms. So it proves the form and not the board's rules. The tests from the specification do that; 18 wrong boards were planted, and all 18 are caught now.

### Trials 2 and 3: crash, leak, failure

Commit `cac2d3d`, built by itself, `wal crash --form FORM --jobs 4`:

| Form | Exit | Rows | Planted faults |
| --- | --- | --- | --- |
| `b` | 0 | 28 passed | 47 caught, 0 missed |
| `late` | 0 | 28 passed | 34 caught, 13 not applicable, 0 missed |
| `on-thread` | 0 | 24 passed, 4 not applicable | 38 caught, 9 not applicable, 0 missed |

Each planted fault is caught for a named reason; another reason fails the row. The ticket's own, for form B, each run ending with exit status 1:

| Planted fault | Row | Found as |
| --- | --- | --- |
| (a) an answer before its save | 2.1, 2.2, 2.3 | `leak_before_saved` |
| (b) a refusal that skips waiting | 2.4 | `leak_before_saved` |
| (c) a `get_lease` read that skips waiting | 2.9 | `leak_before_saved` |
| `sync_data` left out | 2.10 | `disk_or_power_cut_leak`, 88 bytes cut |
| **Extra:** an empty answer; a refusal by an early error return | 2.9, 2.4 | `leak_before_saved` |
| **Extra:** a later group reaches the file after a failed save | 3.1a | `place_gap_on_disk` |

The 20 random kills checked 2,920 answers for form B, with all 11 kinds of answer among them. In 20 of 20 a group was under way and not saved, and 8 of the 10 blind kills hit a snapshot while it was written.

**A fault in the log that these kills found.** At an earlier commit (`54a761b`) the random kills failed in 1 of 4 extra runs: a kill during the clean-up after a snapshot had left older log files in place while a younger one was gone. All of it was in the snapshot, so nothing was lost, but every reader refused the log. Now a file that the snapshot covers is left out of every check, and opening deletes only after all checks have passed. Row 2.17 kills after each single delete in turn. Since then the random kills passed in 30 of 30 runs (10 for each form).

**What trial 3 recorded** (the same for `b`, `late` and `on-thread`; for the maintainer's decision, not a pass or fail):

- **Stall with a full writer inbox:** a consumer renews in time, the renewal waits behind four hanging saves, the tick runs first, and the lease is lost. The renewal hears `LeaseNotActive`.
- **Stall with free places:** `c1` pulls, its answer waits for the save, and the lease ends before the answer leaves. `c1` receives a lease that has already ended. `c2` hears `NoPocketAvailable`.
- **Actor handover:** the next command runs while an earlier save waits. When the board dies, every waiting caller hears `Unknown`, sent by the reply thread. A caller's place in the inbox is free as soon as the board takes the request, so what limits waiting answers is 4 saves times the group limit, and not the inbox.
- **Outage longer than a lease:** the saved end stays as the specification says, so the first tick after the restart ends the lease.

### Trial 1: throughput and wait

Two passes in two quiet sessions, in opposite order; both are printed (first; second), no average. Log and load as at `54a761b`; the code that saves is byte for byte the same at the final commit. Each figure: 30 s measured after 5 s of warm-up, at 150 ms 60 s after 20 s. Up to 4 saves at once beside the board, 1 on the board's thread. The group limit counts requests and ticks.

| Form, added delay, sync | Group limit / callers | Requests/s | **Records/s** | p50 ms | p99 ms | MB for each save | What stopped it |
| --- | --- | --- | --- | --- | --- | --- | --- |
| No log | 256 / 64 | 2,231,615; 2,263,312 | **1,330,981; 1,349,890** | 0.9; 0.8 | 1.5; 1.5 | none | board 100% |
| **B**, 0 ms, no sync | 256 / 64 | 1,415,910; 1,515,697 | **844,481; 903,992** | 1.3; 1.2 | 3.5; 3.1 | 0.3 | file work 90% to 91% (checksums are two thirds of it) |
| **B**, 0 ms, sync | 32,768 / 4,096 † | 1,031,230; 1,025,281 | **615,028; 611,537** | 125.0; 127.7 | 216.5; 207.1 | 30.8 | file work 99% to 100% |
| **B**, 5 ms, no sync | 16,384 / 2,048 † | 1,294,766; 1,285,020 | **772,295; 766,373** | 48.1; 48.6 | 103.5; 90.4 | 17.1 | board 99% to 100%, file work 90% |
| **B**, 50 ms, no sync | 32,768 / 4,096 | 1,025,380; 1,001,960 | **611,437; 597,453** | 126.1; 128.7 | 207.1; 221.8 | 29.5 | nothing alone: board 82% to 84%, all 4 saves taken 16% to 18% of the time |
| **B**, 50 ms, sync | 65,536 / 8,192 † | 1,028,916; 1,073,530 | **613,505; 640,252** | 250.1; 238.6 | 454.0; 397.4 | 61.7 | file work 97% to 99%, board 88% to 91% |
| **B**, 150 ms, no sync | 65,536 / 8,192 † | 828,655; 826,706 | **493,875; 493,135** | 311.4; 311.4 | 500.2; 543.2 | 58.2 | the limits of this trial: board 71% to 74%, all 4 saves taken 27% to 29% |
| On the board's thread, 0 ms, no sync | 256 / 64 | 956,952; 954,631 | **570,746; 569,359** | 2.1; 2.1 | 5.3; 3.9 | 0.3 | that one thread: board 45%, saving 55% |
| On the board's thread, 0 ms, sync | 32,768 / 4,096 † | 575,615; 571,246 | **343,248; 340,740** | 224.9; 230.2 | 321.9; 374.3 | 34.4 | that one thread: board 48%, saving 52% |
| On the board's thread, 5 ms | 65,536 / 4,096 † | 639,990; 615,829 | **381,693; 367,338** | 194.5; 202.9 | 334.5; 349.2 | 68.7 | that one thread: board 56%, saving 44% |
| On the board's thread, 50 ms | 65,536 / 4,096 † | 435,480; 425,084 | **259,688; 253,624** | 294.6; 298.8 | 477.1; 504.4 | 68.5 | that one thread: board 37%, saving 63% |
| On the board's thread, 150 ms | 65,536 / 4,096 † | 247,153; 245,608 | **146,991; 145,969** | 525.3; 529.5 | 824.2; 841.0 | 67.0 | that one thread: board 22% to 23%, saving 77% to 78% |

† The largest load that gave a valid run was also the fastest, so **throughput may still grow with a larger group or more callers**. Such a figure does not rank a form. The steps went up to 65,536 requests in a group and 8,192 callers beside the board, and 4,096 callers on the board's thread without sync; 5 ms beside the board stopped at 16,384 / 2,048. Four steps failed the check for an even load and were not used: 65,536 / 8,192 at 0 ms with sync (beside the board and on its thread) and at 50 ms without sync (beside the board), and 32,768 / 4,096 at 5 ms on the board's thread.

- **The load** is the ticket's: 100 records published singly and in batches, pulled, 90 acked and 10 nacked, renewed, read, released, 8% refusals, ticks every 100 ms, 99% of payloads 1 KiB and 1% 64 KiB. Each caller waits for its answer before it asks again, so more callers also means longer waits.
- **Each answer was checked** against the recorded order and against the log's own mark when it left: 1,048,159,884 answers in 27 runs, none early. Three planted faults in the same load run each ended with exit status 1: an early write answer and an early `get_lease` answer (`LEAK`), and a dropped change (`RESTART MISMATCH`).
- **Repeated rows:** in the first session a program of the system took about two cores during `B`, 50 ms without sync, and during the board's thread, 0 ms without sync. Those runs gave 599,670 and 550,013 records/s; the table has the repeat. With the shorter warm-up, `B` at 150 ms gave 506,323.
- **How far the passes differ:** at most 4.4%, except for `B` at 0 ms without sync (7%).
- Other programs of this Mac took about 20% to 30% of it in all runs.

### Trial 4: restart time and snapshot cost

At the final commit, with `wal bench --form b --trial 4`, each restart in a new process.

| Board | Changes since the snapshot | **Restart, three runs, ms** | of it: opening the log | the snapshot | the changes |
| --- | --- | --- | --- | --- | --- |
| small: 100 pockets, 1,000 records | 1,000 | **17.2; 16.3; 19.7** | 16.4; 15.2; 18.6 | 0.3; 0.4; 0.7 | 0.5; 0.7; 0.4 |
| small: 100 pockets, 1,000 records | 50,000 | **98.3; 90.4; 122.4** | 67.4; 62.1; 75.8 | 0.2; 0.2; 0.2 | 30.8; 28.1; 46.5 |
| large: 10,000 pockets, 100,000 records, 500,000 remembered ranks | 1,000 | **168.9; 184.0; 172.0** | 138.8; 149.5; 139.3 | 29.4; 33.1; 31.2 | 0.8; 1.4; 1.5 |
| large: 10,000 pockets, 100,000 records, 500,000 remembered ranks | 50,000 | **243.1; 241.1; 250.3** | 183.6; 183.5; 185.9 | 30.5; 30.3; 23.9 | 28.9; 27.3; 40.5 |

- **"Cold" here means a new process.** The files were still in the memory of the system, so a restart after a power cut takes longer; that was not measured.
- Opening the log is most of the time. It reads and checks every byte and syncs the files.

**What a snapshot costs** (one run each, 64 callers, group limit 256, no added delay, written beside the log while saves go on):

| | Without sync | With sync |
| --- | --- | --- |
| The board stands still for the copy | 8.1 ms | 2.7 ms |
| Whole snapshot | 919 ms, 506 MB | 238 ms, 187 MB |
| Records/s before; during | 987,931; 416,318 (58% less) | 45,275; 31,813 (30% less) |
| Longest wait in an equal time before; during | 5.9 ms; 66.6 ms | 37.6 ms; 92.4 ms |

The two snapshots differ in size because the faster run holds more discarded records for their 2 s. An earlier build wrote the snapshot while it held the log's lock; saves then stood still for the whole snapshot.

### What `T113` and `T114` get

1. **The log stores raw bytes.** Format: header of 36 bytes (magic, length, generation, first and last place, CRC-32), then the bytes of the form. Every gap and every damage in the middle is refused; only a torn end is cut off.
2. **One plug-in point:** trait `Form` in `api.rs` (`restart`, `take`, `saved`, `failed`, `snapshot`, `inspect`). After a failed save the host opens the log again, calls `saved` for what turned out to be there, and then `failed`. `Store` is the plug-in point for another log (`T115`): `open`, `commit`, `mark`, `publish`. `commit` is called by 4 threads at once, and a group that comes early waits for the one before it.
3. **The form's name is an argument** of `just prototype-wal-crash --form …` and `just prototype-wal-bench --form …`. A new form adds a line to `FormKind` and to its table of what it can and cannot have. A flag that is wrongly `false` switches planted faults off without a word, so give a reason for each and let a reviewer check it.
4. **Settings:** sync on or off, added delay (0, 5, 50, 150 ms), group limit, number of callers, warm-up and measured time, the folder; saves at once are fixed (4, on the board's thread 1). The steps and the rule for choosing the load are the same for every form. Every row at 150 ms has 20 s of warm-up.

**Snapshot rule:** a snapshot is a frozen copy at the end of one group, with its place, generation and checksum. It is written and synced beside the log while saves go on. It counts only after the log has saved up to its place in the same generation, and after the rename and the sync of the folder. Older files go after that, and a segment only if its last place is covered. One snapshot at a time.

### Choices of the team that change what the figures mean

- Keys are numbers and not names, so requests, snapshots and restarts come out smaller than real ones, for every form.
- An op that moves a stored version names it and does not carry its bytes again. "Real work" at the end of a lease means the number of ops; bytes for each save stand beside each figure.
- Every group is written, also one that changes nothing, so that each answer has a place to wait for.
- Lease ids have no random part, unlike decision 0025.
- Collections are ordered maps, as the repository's lint asks of the real board.
- `sync_data` in Rust 1.99.1 on this Mac calls `fcntl` with command 51, `F_FULLFSYNC`, which asks the drive to flush (seen in the disassembly of a test program).

### Departures from this ticket

- Both branches were worked on in one folder, switched from a clean tree, and not in a second worktree. `just initialize` was not run, since the folder was set up before. No network was used: `tokio` 1.55.1 was on the disk already.
- Two recipes more than the two named: `prototype-wal-fetch` and `prototype-wal-test`.
- The measured time is 60 s and not 30 s for a delay of 150 ms. At 150 ms every run also warms up for 20 s and not for 2.5 or 5 s: on the board's thread with 4,096 callers, 3 of 3 runs failed the check for an even load after 2.5 s, and 3 of 3 passed after 20 s.

### Known limits

- Single host and single process; a second process is kept out by a file lock.
- The power cut is a model on recorded events. No machine was switched off.
- These guards of the log were removed on purpose in the first review and no unit test noticed. That test was not repeated on the final commit. They are named here and not guarded: the closing entry of an opening, its last folder sync, the wait and the check of a snapshot's place when only one of the two is missing, the checksum of a snapshot's body and of a generation entry, the cut back right after a failed append, a file name that differs from its header, the automatic new segment, the generation check while a snapshot waits, the check before the pause point, and the closed state during the first steps of an opening.
- A log that lost nothing can be refused: if a client's payload holds a whole copy of a log record, and a crash tears the group after that copy, opening takes the torn end for damage in the middle. Nothing is deleted.
- The random kills need one blind kill during a snapshot. In some of the 30 runs there was only one, so this row can fail by chance now and then; it then says so by name.

### Review

Recorded after the review of the commit pair.

### Verification

| Check | Result |
| --- | --- |
| `just check` on the prototype branch at `cac2d3d` | exit 0 |
| `just prototype-wal-test` (format, lint, tests), from a copy of that commit alone | exit 0, 114 tests |
| Crash trials from that copy: `b`, `late`, `on-thread` | exit 0 each |
| Row 2.9, 10 more runs for each form | 30 of 30 passed |
| Quoted load runs | 27 of 27 valid |
| `just check` on this branch | recorded at the last commit |
