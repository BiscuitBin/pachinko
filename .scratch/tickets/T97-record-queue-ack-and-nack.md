---
id: T97
title: "Mark held records (ack and nack) and complete six-way hold-end reconciliation"
status: todo
depends_on: [T96]
parallel_with: [T98]
branch: ticket/t97-record-queue-ack-and-nack
estimated_size: M
---

# T97: Mark held records (`ack` and `nack`) and complete six-way hold-end reconciliation

## Context

`T93`–`T96` implemented creation, publishing, pulling, pulling more, deferral, and ending
unsettled holds. `crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` define marking held records with
`ack` and `nack` (with an optional opaque note) and the full six-way reconciliation on hold
end (decision 0020). This ticket closes `crates/record-queue/specs/record-queue.allium` and
may run in parallel with `T98` (both edit Python files under
`crates/record-queue-py/python/record_queue/`; rebase per
`.scratch/tickets/CONVENTIONS.md` §11 before pushing). Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement `ack` and `nack` in Rust and Python (including `HeldRecord.ack()` and
`HeldRecord.nack()`), complete all six hold-end fates, and reconcile every obligation in
`crates/record-queue/specs/record-queue.allium`.

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
q.publish("a", rank=1, payload="a1")
q.publish("b", rank=1, payload="b1")
q.publish("c", rank=1, payload="c1")

held = q.pull(limit=2)
rec_a, rec_b = list(held)
q.publish("a", rank=2, payload="a2")  # deferred at arrival 3
rec_a.ack()
rec_b.nack(note="bad")
held.nack("b", note="ignored")  # first note stands
assert rec_a.mark is rq.Mark.ACKED and rec_b.mark is rq.Mark.NACKED

ended = held.release()
assert ended == rq.Ended(
    dead_letters=(rq.Shed("b", 1, "b1", rq.ShedReason.NACKED, "bad"),),
    superseded=(),
)
assert rec_b.mark is rq.Mark.NACKED  # retained after release
# Next pull yields c@1 (arrival 2) before deferred a@2 (arrival 3)
assert [(r.key, r.rank) for r in q.pull()] == [("c", 1), ("a", 2)]
```

## Non-goals

- `on_shed` delivery (`T98`) or `with` blocks (`T99`).

## Design decisions and constraints

### Rust core (`crates/record-queue`)

- Add `Mark::Acked`, `Mark::Nacked`, `ShedReason::Nacked`, `Refusal::RecordNotHeld`,
  `Refusal::MarkConflict`, `ack(&mut self, held_set: &HeldSet, key: &str) -> Result<(), Refusal>`,
  and `nack(&mut self, held_set: &HeldSet, key: &str, note: Option<N>) -> Result<(), Refusal>`.
  Store `nack_note: Option<N>` on held records and remove `PhantomData<N>`.
- Check `WrongQueue` (`!Arc::ptr_eq`) before `HeldSetEnded`, then `RecordNotHeld` or
  `MarkConflict`. A repeated `nack` keeps the first note, **also when it was `None`**.
- Complete all six `Freed` endings in `end()` (in `(position, key)` order):

| Mark | Newer waits? | Rule | Held version | Remaining in queue |
| --- | --- | --- | --- | --- |
| `unsettled` | No | `RequeueUnsettledRecord` | Returns to `queued` | Same record, original `position` |
| `unsettled` | Yes | `SupersedeUnsettledHeldVersion` | Shed `superseded` (`note: None`) | Newer `queued` at old `position` |
| `acked` | No | `ConsumeAckedRecord` | Consumed | Removed |
| `acked` | Yes | `ConsumeAckedVersionQueueDeferred` | Consumed | Newer `queued` at `deferred_position` |
| `nacked` | No | `DeadLetterNackedRecord` | Shed `nacked` (`note: nack_note`) | Removed |
| `nacked` | Yes | `DeadLetterNackedVersionQueueDeferred` | Shed `nacked` (`note: nack_note`) | Newer `queued` at `deferred_position` |

- Add `notes(&self)` yielding each stored `N` value inside `RecordQueue` exactly once,
  whatever the internal storage layout. Document it in Rust doc comments as a Python
  GC-traversal helper outside any specification surface.

### Python layer (`crates/record-queue-py`)

- Expose `_NativeQueue.ack(key)` and `_NativeQueue.nack(key, note)` (no handle argument;
  ask the core for `open_held_set()`, raising `RuntimeError` if `None`), extend
  `_NativeQueue.end()`'s flat shed list with the `"nacked"` reason tag, walk `notes()`
  inside `_NativeQueue::__traverse__` without cloning, and add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add `Mark.ACKED`, `Mark.NACKED`, `ShedReason.NACKED`, `RecordNotHeld(Refusal)`, and
  `MarkConflict(Refusal)` (no built-in parents beyond `Exception`).
- Add `HeldSet.ack(key: str) -> None`, `HeldSet.nack(key: str, *, note: object = None) -> None`,
  `HeldRecord.ack() -> None`, and `HeldRecord.nack(*, note: object = None) -> None`.
- Python refusal order for `ack` and `nack`: check non-`str` (`TypeError`), then ended hold
  (including empty pulls and lone-surrogate keys on an ended hold -> `HeldSetEnded`), then
  lone-surrogate `str` while open (`RecordNotHeld`), then delegate to `_native`
  (`RecordNotHeld` or `MarkConflict`).
- `OnCoreMarked` updates that key's single canonical `HeldRecord.mark` in place while open;
  after release, retained `HeldRecord`s keep their final `.mark` and `.ack()`/`.nack()`
  raise `HeldSetEnded`.

## Specification constructs

- **`record-queue`:** `Record.nack_note`, `Record.OnlyNackedHasNackNote`, `AckMarksRecord`,
  `AckRepeats`, `RefuseAckEnded`, `RefuseAckWrongQueue` (from `T95`), `RefuseAckNotHeld`,
  `RefuseAckMarkConflict`, `NackMarksRecord`, `NackRepeats`, `RefuseNackEnded`,
  `RefuseNackWrongQueue` (from `T95`), `RefuseNackNotHeld`, `RefuseNackMarkConflict`,
  `ConsumeAckedRecord`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedRecord`,
  `DeadLetterNackedVersionQueueDeferred`, `EveryShedVersionReturned`.
- **`record-queue-py`:** `PyAck`, `RefuseAckEnded`, `RefuseAckBrokenKey`, `PyNack`,
  `RefuseNackEnded`, `RefuseNackBrokenKey`, `OnCoreMarked`, `PyRecordAck`, `PyRecordNack`.

### Hand-written tests (`docs/reference/testing.md`)

- Competing refusal pairs in Rust (`WrongQueue` > `HeldSetEnded`; `HeldSetEnded` >
  `RecordNotHeld` or `MarkConflict`, using matching generations, foreign ended handles, and
  an owned ended handle under a newer hold) and Python (non-`str` raises `TypeError`;
  `HeldSetEnded` beats lone-surrogate `RecordNotHeld` and `MarkConflict`). Use a queued-but-
  unheld key for `RecordNotHeld`, and test both conflict directions (`ack` after `nack` and
  `nack` after `ack`); no refusal mutates state.
- Repeated `nack` keeps the first note, also when that first note was `None`.
- All six hold-end outcomes, including deferred position movement (`acked` and `nacked`
  move deferred versions to `deferred_position`; `unsettled` keeps the old `position`). In
  the two marked deferred rows, publish the newer version **after** the mark so dropping a
  post-mark deferral cannot pass.
- Retest `T95`'s `NothingLostWhileHeld` and `EndReportsShedInOrder` with `acked` and
  `nacked` records, proving "whatever the mark" and mixed `nacked`/`superseded` ordering in
  `(position, key)` order (including ties at equal arrival and falling arrivals in Rust).
- `HeldRecord` identity: marking via `held.ack(key)` / `held.nack(key)` updates the same
  `HeldRecord` object returned by `iter(held)` and `held.pull()`.
- Garbage collection: `gc.collect()` collects a queue whose `nack` note references the
  queue.
- Extend the Rust and Python `requires`-based models with `ack` and `nack`, running bounded
  fixed-seed generated traces plus explicit witness cases through the same assertions.

## Working from the specifications

Use `allium` to read both specs, `propagate` with `just plan-spec` on this ticket's
constructs—then check against `just plan-spec record-queue` that `T93`–`T97` together cover
the whole core specification without missing any construct—and run `weed` over
`record-queue`. Record `N obligations, M covered, K uncovered` with a one-line reason for
each uncovered item (only valid reasons: guard restates an invariant, or surface names no
actor). Stop and ask the maintainer if a spec looks wrong or silent. Put Rust unit tests in
the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `ack`, `nack`, 6-way `end`, `notes`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `ack`/`nack`, `"nacked"` in `end`, `__traverse__` notes, Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `RecordNotHeld`, `MarkConflict` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stubs for `_native` `ack`/`nack` |
| `crates/record-queue-py/python/record_queue/*.py` | `ack`, `nack`, shortcuts, new enum variants and exceptions |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC note-cycle, and Hypothesis model tests |
| `CHANGELOG.md` | record T97 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `ack`, `nack`, all six `end()` fates, and `notes()` in `crates/record-queue`.
3. Expose `ack`/`nack`, `"nacked"` in `end()`, and `notes()` traversal in `_native`,
   implement Python `ack`/`nack`, shortcuts, and exceptions, and add all tests.
4. Reconcile this ticket's obligations (`propagate`), confirm `T93`–`T97` cover the entire
   `record-queue` specification, run `weed` on `record-queue`, and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` (with valid reasons for
  any uncovered item) for the complete `record-queue` specification (across `T93`–`T97`)
  and for this ticket's constructs in `record-queue-py`, plus `weed` clean on `record-queue`.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T97-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (full `record-queue` and T97 `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
