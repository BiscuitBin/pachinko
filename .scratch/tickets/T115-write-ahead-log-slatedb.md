---
id: T115
title: "Write-ahead log spike: SlateDB interface and local Docker GCS check for B and C"
status: todo
depends_on: [T114]
parallel_with: [T113]
branch: ticket/t115-write-ahead-log-slatedb
estimated_size: M
---

# T115: Write-ahead log spike: SlateDB interface and local Docker GCS check for B and C

## Context

`T112` built the test bench and form B, and `T114` added form C on `prototype/write-ahead-log-c`
(holding B, C, and `T112`'s table of forms). This ticket checks whether SlateDB `0.19.0` works
with B and C on local disk and a local Docker copy of Google Cloud Storage, and checks its
dependencies against repo policy, before `T116` compares all three. Follow
`.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-02

SlateDB runs with B and C on local disk and a local Docker copy of Google Cloud Storage to test
the real interface, not Google's speed (the maintainer gave SlateDB a ticket of its own on
2027-01-02, blocked by `T114`). No run on Google Cloud, no account, and no spend. Recovery
restores leases, rising lease IDs, and remembered ranks (plus `board.latest`, decision `0026`).
Throwaway code stays unmerged; the maintainer decides after `T116`.

### Added on 2027-01-02

A reading of the whole plan found steps that no ticket covered. The maintainer allowed adding them
to `T113` to `T116`. How each one is done is proposed by the team.

- Trial 3 also covers an old writer that finishes late, and a save that hangs for good.

## SlateDB `0.19.0` facts checked in source (`v0.19.0`, `53c649b`)

- **Transient object-store errors retry indefinitely by default:** `Settings::object_store_max_retries` is `None` (`slatedb/src/config.rs`, lines 859–867, 1133).
- **Closes on terminal WAL error:** `WriteHandle::await_durable` handles above the durable sequence get the close error (`slatedb/src/wal/slatedb/writer.rs`, lines 672–684; `slatedb/src/db.rs`, lines 2166–2175, 2197–2209; `slatedb/src/db_status.rs`, lines 285–297, 319–335).
- **Backpressure loop:** `write_with_options` waits at `max_unflushed_bytes` (`slatedb/src/db.rs`, lines 299–336, 369–395; `slatedb/src/config.rs`, line 1122).
- **Own monotonic clock:** `MonotonicClock::now` waits at most 10 s on a backward tick, re-reads, and, if still behind, returns `InvalidClockTick`, closing the DB (`slatedb/src/clock.rs`, lines 53–79; `slatedb/src/batch_write.rs`, lines 134–158, 243; `slatedb/src/dispatcher.rs`, lines 358, 595).
- **Conditional writes:** WAL segments and fences use `PutMode::Create` (`slatedb/src/wal/slatedb/store.rs`, lines 197–240); manifests wire `PutMode::Create` via `slatedb/src/manifest/store.rs` (lines 482–491) to `slatedb-txn-obj/src/object_store.rs` (lines 381–405); the manifest GC boundary creates first and conditionally updates thereafter (`slatedb-txn-obj/src/object_store.rs`, lines 325–360).

## Trials and gates (proposed by the team)

1. **Local fsync check:** before local-disk durability runs, verify `LocalFileSystem::with_fsync(true)`
   in the resolved `object_store` `0.14.2` crate.
2. **Docker GCS conditional-write gate (must pass before SlateDB uses Docker):** run through
   the same pinned `object_store` `gcp` adapter that `slatedb` `0.19.0` uses (`gcp = ["object_store/gcp"]`,
   `slatedb/Cargo.toml`, line 96), pointed at the local Docker endpoint with no Google
   credentials. Prove: (a) initial `PutMode::Create` and current-version `PutMode::Update`
   succeed; (b) duplicate `PutMode::Create` returns `AlreadyExists` and stale `PutMode::Update`
   returns `Precondition` or `AlreadyExists`; (c) readback bytes stay unchanged after each
   refusal. Record the exact Docker image digest. If no candidate passes or connects without
   credentials, stop the Docker part and wait for the maintainer (ask also whether `T116` may
   start without it).
3. **Atomic outcome, reopen, and backpressure (B and C, local disk and Docker GCS):** put one
   whole board outcome (including a 100-record lease end) into one atomic `WriteBatch`, hold
   dependent replies until `await_durable` (or equivalent sequence fence) confirms it, and read
   state back cleanly after restart. For B and C, force a terminal pre-write WAL failure, check
   failed replies, and reopen. C keeps its board for that failure. Give a hung save a deadline.
   If a commit is unclear, reconcile the board with recovered state before serving. Test
   bounded callers at `max_unflushed_bytes`. State plainly that Docker speed is loopback speed,
   not Google's.
   - **Old writer that finishes late (added):** repeat `T112`'s "board dies while the old writer
     finishes" on SlateDB. Open the store again while a write is under way, and show that the new
     board either reads that write at its recovery or the store refuses it. No caller may hear
     success for a change that the new board lacks. Plant the fault: serve before the fence.
   - **A save that hangs for good (added):** with retries at their default, record how long the
     store tries, what the callers hear, and whether the store can be closed and opened again.
   - **Form A is not run here.** State in the notes what form A needs from a store beyond what B
     and C use, so that `T116` does not join a form and an engine that were never tried together.
4. **SlateDB clock step-back:** hold SlateDB's clock behind its own saved tick through its
   second reading and record the unmitigated result. Repeat with a clock via
   `DbBuilder::with_system_clock` (`slatedb/src/db/builder.rs`, line 329) starting at or above
   SlateDB's last saved tick (known here because the trial set it) and verify safe
   continuation. Note that how a real service learns that tick after a restart stays open.
5. **Dependency policy check:** because `prototype/wal/` is its own workspace, root checks do
   not cover it. Add `just prototype-wal-deps` to check `prototype/wal/Cargo.toml` and its
   `Cargo.lock` against `deny.toml`, `unsafe_code = "forbid"`, and decision `0007` rationale
   notes, and record every pass or failure as evidence for `T116`.

## Network and fetch permissions

Merging this ticket authorises fetching `slatedb` `0.19.0` (`features = ["gcp"]`, enabling
`object_store/gcp`) and its crates.io dependencies for `prototype/wal/`, plus pulling the local
Docker GCS emulator image (such as `fsouza/fake-gcs-server` or another candidate for trial 2).
Nothing runs on Google Cloud, and nothing is spent.

## Files touched

- `ticket/t115-write-ahead-log-slatedb`: `.scratch/tickets/T115-write-ahead-log-slatedb.md`
  (`status:` and hand-back notes).
- `prototype/write-ahead-log-slatedb` (unmerged, from `T114`'s prototype commit; name proposed
  by the team): `prototype/wal/` and `Justfile` (`prototype-wal-slatedb`, `prototype-wal-deps`).

## Steps

1. Pick up after `T114` merges to `main` with `T114`'s named prototype commit at hand
   (`CONVENTIONS.md` §11: `just initialize`, baseline `just check`). Branch
   `prototype/write-ahead-log-slatedb` in a second worktree from `T114`'s prototype commit.
2. Add `slatedb` `0.19.0` (`features = ["gcp"]`), verify `with_fsync(true)` in resolved
   `object_store`, build trials 2–5 behind `prototype-wal-slatedb` and `prototype-wal-deps`,
   and run trials 3–5 on local disk first, then trial 2 (Docker gate), then trial 3 on Docker
   (stopping only the Docker part to wait for the maintainer if no emulator passes).
3. Run `just check` on both branches and one §14 review (same commit pair and both diffs).
   Record commit pair, image digest, outputs, and verdicts in hand-back notes, commit
   `status: done`, and ask before pushing (pushing the unmerged prototype branch is separate).

## Acceptance criteria

- `with_fsync(true)` verification, local-disk SlateDB B/C results (atomic batch, pre-write
  failure/reopen, old writer that finishes late, hanging save, backpressure, clock step-back),
  `prototype-wal-deps` findings, and Docker GCS
  gate + Docker trial 3 results with image digest are quoted (or Docker part stopped waiting on
  the maintainer with local trials complete).
- Only this ticket changes on the ticket branch, one §14 review ran on the commit pair,
  `just check` passes, and `git status --short` is empty.
