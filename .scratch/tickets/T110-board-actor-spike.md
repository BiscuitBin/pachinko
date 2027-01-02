---
id: T110
title: "Board actor spike: Ractor, Kameo, and plain Tokio on a dedicated thread"
status: todo
depends_on: [T109]
parallel_with: []
branch: ticket/t110-board-actor-spike
estimated_size: L
---

# T110: Board actor spike: Ractor, Kameo, and plain Tokio on a dedicated thread

## Context

`crates/libpachinko` and `crates/pachinko` are stubs at `39e5d65` (`src/lib.rs` in each).
Runtime and threads live in `crates/pachinko` (`docs/decisions/0003-effects-behind-traits.md`,
`0008-std-library.md`). The real actor follows the board slices; the write-ahead log has a
spike of its own (no order is set). Follow `.scratch/tickets/CONVENTIONS.md`.

## Decided by the maintainer (2027-01-02)

- **Outcome:** throwaway programs, measured results, a short report, and proposed new text for
  `docs/decisions/0019-service-runtime-tokio-and-http.md` (do not edit decision 0019).
- **Candidates:** Ractor, Kameo, and plain Tokio (yardstick for decision 0007). Reason for a
  framework: reach the MVP fast with a mature framework.
- **Failure ("Restart, and make it visible"):** in-flight calls fail clearly, `/readyz` answers
  `503` until ready, an error is logged, and repeated failures stop the service. The restarted
  board is empty (no write-ahead log yet), and no old command runs on it. Losing the highest
  rank remembered for each key is fine until the write-ahead log is in place. After that, a
  restart must not lose it.
- **Dedicated thread:** **steady speed** (HTTP/JSON load on other threads cannot delay it) and
  **a clear boundary** (one owner; nothing touches the board outside the actor). The
  write-ahead log is not written on this thread.
- **Stand-in and full inbox:** use a small stand-in (real lapse lag is measured on the real
  actor). The maintainer chooses full-inbox behaviour after `T109`.

Versions, trials, settings, paths, and the stand-in are the team's proposal.

## Where this departs from main (39e5d65)

The maintainer ruled restart; these texts do not fit it yet.

| Source on `main` | What it says today | Departure |
| --- | --- | --- |
| `docs/decisions/0019-service-runtime-tokio-and-http.md` ("Decision") | One Tokio task, bounded channel, priority tick lane (FIFO gave 439 ms p50 lag) | Dedicated thread, restart supervisor, candidate framework |
| `.scratch/research/tokio-actors-and-supervisors/README.md` ("5. Fit Assessment for `pachinko`") | Recommends plain Tokio and fail-stop over silent empty restart | Visible restart on panic; compares Ractor and Kameo |
| `docs/reference/http-api.md` ("Readiness", "Error codes") | Ended task is `stopping` (`503` `not_ready`); other routes undecided on start; requests wait; no full code; no `500` | Restart window sets `not_ready`; full-inbox rule per `T109` |
| `docs/specs/pachinko.allium` (`Remembered rank`, `NeverRefusedForCapacity`) | Remembered ranks survive while empty and are never dropped for capacity | Until the write-ahead log is in place, an empty restart loses remembered ranks, and older versions can be accepted again |
| `docs/decisions/0025-caller-contract.md` ("Consequences") | Lease-id source seeded at service start; repeat risk across process restarts until a log exists | In-process owner restart must keep lease ids rising |

## Stand-in and boundary

Build one stand-in three times without `axum` or `libpachinko`: tiny state plus `write`, `pull`
(checks liveness), `slow`, and `panic` (cannot show real lapse lag or allocation). **Boundary
(read check):** only the actor's module names the state; callers hold a handle. Trials 1–3 give
`pass`/`fail`/`not conclusive` (without and with additions); Trial 4 its cells; Trial 5 its table.

### Trial 1: Inbox with a limit

- **Question:** does accepted unfinished work (`L`, running plus accepted waiting; callers
  waiting to be accepted do not count) stay `<= L` across load, timeouts, and restarts, with
  all `L` places reusable afterwards and disconnected pulls skipped?
- **Set-up:** Ractor 0.16.7 mailboxes are unbounded (`ractor/src/actor/actor_properties.rs`,
  `ractor/src/thread_local/inner.rs`; `factory` workers use `Actor::spawn_linked` in
  `ractor/src/factory/factoryimpl.rs`), so hold a permit until finished or discarded (never a
  bounded feeder into an unbounded inbox). Kameo 0.22.2 defaults to 64 slots (`src/actor.rs`,
  `src/mailbox.rs`) plus 1 active; Tokio uses bounded `mpsc`.
- **Disconnect and timeouts:** Ractor `RpcReplyPort::is_closed()` (`ractor/src/port.rs`);
  Kameo `ctx.reply_sender()` (`src/message.rs`) then `.boxed()` (`src/reply.rs`, `is_closed()`);
  Tokio `oneshot::Sender::is_closed()`. Send extra commands right after waiting callers time
  out while the active command stays blocked.
- **Full inbox:** [OPEN: The maintainer chooses after `T109`; `T109` writes the choice here.]
- **Pass:** accepted work stays `<= L`; all `L` places are reusable after timeouts and restart;
  disconnected pulls skip (`docs/reference/http-api.md`, "Timeout and lost pull replies").
- **Broken runs:** one per claim — permit freed on enqueue/timeout (Ractor) and channel `L` not
  `L - 1` (Kameo, Tokio); leak one slot on timeout; and omit the disconnect check.
- **What it changes:** Ractor's admission gate and Kameo's disconnect plumbing.

### Trial 2: Ticks first

- **Question:** when a tick becomes ready while the inbox is full (`L >= 3`, 1 running and
  `L - 1 >= 2` waiting), does it run before any waiting command starts?
- **Set-up:** hold 1 running command, fill to `L`, make a tick ready, release running, and log
  order. Ractor has one user lane (`ractor/src/actor/actor_cell.rs`); Kameo overrides
  `Actor::next` (`src/actor.rs`); Tokio uses `tokio::select! { biased; ... }`. State whether
  the library's own mailbox was bypassed.
- **Pass:** zero waiting commands start before the tick runs; running and waiting commands
  finish. Decision 0019's two late-action orders are tested with the real actor.
- **Broken runs:** send ticks on the FIFO command lane and prove a waiting command runs first.
- **What it changes:** shows whether Ractor needs a mailbox bypass or wrapper for ticks.

### Trial 3: Failure and restart

- **Question:** on a panic, do callers settle cleanly, does no old command run on the empty
  board, do threads stay bounded, and does a crash loop stop?
- **Set-up:** commit one `write`, hold the panicking call until a waiting call is in the inbox,
  hold replacement startup at a barrier, send a during-restart call, then release and send a
  post-restart call. A readiness value stands for `/readyz`; non-zero exit stands for stop;
  write one error line to standard error per panic (no logging crate).
- **Supervisors:** Ractor drops calls with a new address (`ractor/src/thread_local/inner.rs`,
  `actor/actor_cell.rs`, `rpc.rs`); try `ractor-supervisor 0.2.0` via `SpawnFn` (`src/core.rs`)
  and `ActorCell::spawn_local_linked` (`ractor/src/thread_local.rs`), writing our own only if it
  will not compile or needs more than the closure. Kameo reuses mailbox and `ActorId`
  (`src/actor/spawn.rs`, `src/supervision.rs`): show old commands run, then block them.
- **Pass:** within 500 ms watchdog, panicking and waiting calls return clear errors, and the
  during-restart call returns `not_ready` (team proposal) while readiness is `not_ready`. After
  release, readiness is ready, the new call reads an empty board, zero old commands ran, and each
  panic logged one error line.
- **Threads and stop:** only one thread ever runs commands on a board. Once a restart settles,
  the earlier actor has ended, one actor owns the board off service workers, and threads do not
  pile up (same thread is fine; in Kameo two threads may briefly overlap during cleanup,
  `src/actor/spawn.rs`). After 3 panics in 5 s, exit non-zero with no owner thread left.
- **Broken runs:** let one old command run; drop the 3-in-5 s cap; skip readiness/error checks.
- **What it changes:** supervisor, handle-rebinding, and Kameo empty-state guard design.

### Trial 4: The thread

- **Question:** does a dedicated thread keep commands and timed ticks steady while the service
  is busy with HTTP and JSON work?
- **Set-up:** multi-thread service runtime; workers fewer than available cores for four cells,
  plus one loaded run with workers equal to cores (Tokio's default). Each load task parses one
  JSON body (small up to 16 MiB, decision 0019) and ends, keeping a fixed count in flight above
  worker capacity.
- **Thread forms:** Tokio owns an OS thread with a current-thread runtime; Ractor's shared cell
  uses an ordinary `Actor`; Kameo uses `Handle::current()` (`src/actor/spawn.rs`), so timer
  sensitivity to busy workers is measured.
- **Output (no pass value):** four cells — (own thread, shared task) x (idle, loaded) — plus
  workers-equal-cores loaded. Time commands accepted-to-start, ticks due-to-run, and round
  trips beside them (p50, p99, max).
- **Control:** shared task under load must be slower than idle, else `not conclusive`.
- **What it changes:** recommends keeping or revisiting the thread for the maintainer to decide;
  if the thread does not help, say so plainly.

### Trial 5: The price

- **Question:** what does each candidate cost under `docs/decisions/0007-dependency-policy.md`?
- **Report:** one manifest (`Cargo.toml` + `Cargo.lock`) per candidate beside a Tokio-only
  baseline, all resolving the same `tokio` version: owned lines of code, new crates beyond
  Tokio, `deny.toml` (`licenses`, `bans`, `sources`; advisories need network), mailbox bypassed
  or not, and maturity from `.scratch/research/tokio-actors-and-supervisors/README.md` ("2.
  `gen_server`-Style Actor Frameworks on Tokio").
- **What it changes:** grounds adopting or rejecting a framework under decision 0007.

## Not tried

- HTTP routes, the real board, and two-step shutdown (`docs/reference/http-api.md`, "Shutdown").
- The write-ahead log and a reply that waits for a save (later spike of their own, team choice).
- An owner that hangs. A panic is caught, a hang is not: the report says so.

## Where the code goes (team proposal)

- Local branch `spike/t110-board-actor`, folder `spike/board-actor/` (never pushed/merged): one
  crate per candidate (own `[workspace]`, lock file) and a `justfile` with one recipe per trial.
- Exact versions: `ractor = "=0.16.7"`, `kameo = "=0.22.2"`, `ractor-supervisor = "=0.2.0"`.
- Network: by merging this ticket the maintainer allows its builder to fetch these crates,
  `tokio`, `serde_json`, and their dependencies from crates.io, for this branch only.

## The decision at the end

| Candidate | Speaks for it | Speaks against it |
| --- | --- | --- |
| Ractor | Its supervision and maturity save code, even with our limit and tick lane | Our additions replace most of what it gives |
| Kameo | Its limit, `next` hook and restart pass with few additions | Old commands cannot be kept off the empty board simply |
| Plain Tokio | The other two need about as much code of our own | We own the restart and its edge cases |

## Steps

1. Pick up by `.scratch/tickets/CONVENTIONS.md` §11. Check that `T109` has filled in trial 1.
2. On the spike branch, build the stand-ins and run all trials with their broken runs. Note
   commands, exit statuses, machine, and commit.
3. On the ticket branch, write `.scratch/research/board-actor-spike/README.md`: comparison,
   results, and proposed decision 0019 text (remembered ranks are lost only until the
   write-ahead log is in place; on an in-process owner restart, lease ids keep rising so
   pre-restart ids never act on a new lease).
4. Run one §14 review over both branches; ask the maintainer to choose, with all three side by
   side, and record the dated answer in the report.
5. Run `just check`, fill hand-back notes, commit `status: done`, and ask before pushing or
   opening a pull request.

## Done when

- [x] Trials 1 to 3 have results for each candidate (without and with additions), and every
      broken run was caught.
- [x] The report holds trial 4's four cells plus workers-equal-cores, trial 5's table, and the
      proposed decision 0019 text.
- [ ] The maintainer's choice is recorded. Decision 0019 is unchanged.
- [ ] The ticket branch changes only the report and this ticket, `just check` passes, and
      `git status --short` is empty.

## Hand-back notes

**Not done yet.** All trials have run and the report is written. The choices wait for the
maintainer, so the status stays `todo` and trial 1 keeps its `[OPEN]` mark.

| Waits for the maintainer | Where it stands |
| --- | --- |
| The candidate | Report, sections 1 and 2. Team proposal, not chosen: plain Tokio, a close call with Kameo |
| The board's own thread | Report, section 6. Team proposal, not chosen: keep it |
| The full inbox | Report, sections 4 and 9. Team proposal, not chosen: a short wait, then a clear refusal. It touches the ruling of 2026-11-24 on refusing a publish |

- **Outcome:** `.scratch/research/board-actor-spike/README.md`. Each candidate passes trials 1 to 3
  with our additions, and each of the 24 faults was caught on each of them.
- **Verification on `f0de0e8`** (spike branch). Each line is the candidate's own program, which the
  recipes `just trial N` and `just broken N` start for all three:

  | Command | Runs | Result |
  | --- | --- | --- |
  | `<candidate> trial N` and `broken N`, for N = 1, 1f, 1g, 2, 3 | 30 | 30 with exit 0 |
  | `plain-tokio-candidate broken 1g`, again | 20 | 20 with exit 0 |
  | `<candidate> trial N` with the clean version (`just clean-one`) | 15 | 15 with exit 0 |
  | `<candidate> trial4`, five rounds for each cell | 3 | 3 with exit 0 |

  Trial 4 ran from a frozen copy. Its driver and the candidates' `actor.rs` are those of `242e65a`
  and `f0de0e8`; only the clean versions beside them, which it does not use, changed afterwards.

  At `55f997a` it was 29 of 30: the fault `SingleTimerAsRefused` escaped once on plain Tokio,
  because it picked at random when two events were ready. It was repaired after that.
- **Baseline** on `40a13dc`: `just check`, exit 0, "All checks passed and the worktree is unchanged."
- **Final check** on `1e12a68`: `just check`, exit 0, "All checks passed and the worktree is
  unchanged." After it came this note and three small corrections to the report; the check ran again
  on the last commit.
- **Found on the way:** `ractor-supervisor` 0.2.0 does not compile with `ractor` 0.16.7, so the
  spike has a supervisor of its own, as the ticket allows. In Kameo 0.22.2,
  for a message type other than `()`, `try_enqueue` panics in the caller when the mailbox is full or
  closed, and `enqueue` when it is closed or its time limit ends.
- **The code** is on the local branch `spike/t110-board-actor`, last commit `1020f33`, not pushed.

Where this ticket's text was not followed:

| Asked | Done | Decided by |
| --- | --- | --- |
| Trial 1 runs the rule that the maintainer chose | No rule was chosen yet, so all four rules and kept places were run as team proposals | The team |
| Nothing more | Extra runs: clients that give up early, the race at the end of the wait, a workload under each rule, a lease id from before a restart, a middle load and calls from inside the service in trial 4 | The team |
| Start after `T109` has merged, with its choice filled in | The work began on the branch of `T109`, which merged during it. The choice is still open | The team |
| `cargo deny` with advisories | Not run: it needs the network | |

- **Review record:** two rounds of §14 over both branches. The report was written by Antigravity
  CLI with Gemini 4 Neon. Triage by a Claude Opus 5.6 session that had designed the trials and
  written section 1, so no finding was rejected, and each "valid in part" rests on another
  reviewer's words.
  - Round 1, `ai_tmp/review/T110-1/verdicts.md`: conformance by Codex CLI with gpt-6.2-sol, 11
    findings; breakage by Claude Code with Claude Opus 5.6, 12; a reading as the later builder by a
    second Gemini 4 Neon, 9. 27 valid, 5 valid in part. The high ones changed the proposal for the
    full inbox: waiting for two thirds of the deadline fails when clients give up early, which two
    reviewers ran independently. They also restored a ruling that the proposed text had dropped, and
    made the outcome of an accepted call after a panic "unknown".
  - Round 2, `ai_tmp/review/T110-1-2/verdicts.md`: conformance by Codex CLI, 6 findings; breakage by
    Claude Code, 5. All valid and applied. Two were high: a limit on requests in flight refuses
    publishes too, and `503` `not_ready` of `/readyz` is a ruling, not a proposal.
