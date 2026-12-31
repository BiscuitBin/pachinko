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

- Add `Mark::Acked`, `Mark::Nacked`, `ShedReason::Nacked`, `Refusal::RecordNotHeld`, and
  `Refusal::MarkConflict`.
- Store `nack_note: Option<N>` on held `Record`s (removing `PhantomData<N>` from
  `RecordQueue`).
- Add `ack(&mut self, held_set: &HeldSet, key: &str) -> Result<(), Refusal>` and
  `nack(&mut self, held_set: &HeldSet, key: &str, note: Option<N>) -> Result<(), Refusal>`.
- Refusal order for both `ack` and `nack`: `WrongQueue` (`!Arc::ptr_eq`) first, then
  `HeldSetEnded`, then `RecordNotHeld`, then `MarkConflict`. Refusals change nothing.
- Repeating the same mark succeeds and changes nothing; a repeated `nack` keeps the first
  note, **also when that first note was `None`**.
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

- Expose `_NativeQueue.ack` and `_NativeQueue.nack` in `_native`, walk `notes()` inside
  `_NativeQueue::__traverse__`, and add Rust unit tests in `crates/record-queue-py/src/` to
  keep `just coverage` at or above 90%.
- Add `Mark.ACKED`, `Mark.NACKED`, `ShedReason.NACKED`, `RecordNotHeld(Refusal)`, and
  `MarkConflict(Refusal)` (no built-in parents beyond `Exception`).
- Add `HeldSet.ack(key: str) -> None`, `HeldSet.nack(key: str, *, note: object = None) -> None`,
  `HeldRecord.ack() -> None`, and `HeldRecord.nack(*, note: object = None) -> None`
  (keyword-only `note` follows `crates/record-queue-py/prototype/sketch.py` on branch
  `prototype/record-queue-py`).
- Python refusal order for `ack` and `nack`: check non-`str` (`TypeError`), then ended hold
  (including empty pulls and lone-surrogate keys on an ended hold -> `HeldSetEnded`), then
  lone-surrogate `str` while open (`RecordNotHeld`), then delegate to `_native`
  (`RecordNotHeld` then `MarkConflict`).
- `OnCoreMarked` updates the live `HeldRecord.mark` on all views for that key while open;
  after release, retained `HeldRecord`s keep their final `.mark` and `.ack()`/`.nack()`
  raise `HeldSetEnded`.

## Specification constructs

- **`record-queue`:** `Record.nack_note`, `Record.OnlyNackedHasNackNote`, `AckMarksRecord`,
  `AckRepeats`, `RefuseAckEnded`, `RefuseAckWrongQueue` (from `T94`), `RefuseAckNotHeld`,
  `RefuseAckMarkConflict`, `NackMarksRecord`, `NackRepeats`, `RefuseNackEnded`,
  `RefuseNackWrongQueue` (from `T94`), `RefuseNackNotHeld`, `RefuseNackMarkConflict`,
  `ConsumeAckedRecord`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedRecord`,
  `DeadLetterNackedVersionQueueDeferred`, `EveryShedVersionReturned`.
- **`record-queue-py`:** `PyAck`, `RefuseAckEnded`, `RefuseAckBrokenKey`, `PyNack`,
  `RefuseNackEnded`, `RefuseNackBrokenKey`, `OnCoreMarked`, `PyRecordAck`, `PyRecordNack`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust refusal order for `ack` and `nack`: `WrongQueue` > `HeldSetEnded` > `RecordNotHeld`
  > `MarkConflict`, with no refusal mutating either queue.
- Python refusal order for `ack` and `nack`: non-`str` raises `TypeError`; on an ended hold
  (including lone-surrogate keys), `HeldSetEnded` wins; while open, lone-surrogate keys
  raise `RecordNotHeld`, ahead of `MarkConflict`.
- Repeated `nack` keeps the first note, also when that first note was `None`.
- All six hold-end outcomes, including deferred position movement (`acked` and `nacked`
  move deferred versions to `deferred_position`; `unsettled` keeps the old `position`).
- Retest `T95`'s `NothingLostWhileHeld` and `EndReportsShedInOrder` with `acked` and
  `nacked` records, proving "whatever the mark" and mixed `nacked`/`superseded` ordering in
  `(position, key)` order (including ties at equal arrival and falling arrivals in Rust).
- Garbage collection: `gc.collect()` collects a queue whose `nack` note references the
  queue.
- Extended `proptest` and `hypothesis` models covering `ack` and `nack`, failing under the
  fixed seed unless all six endings and every ack/nack refusal are reached.

## Working from the specifications

Use `allium` to read both specs, `propagate` with `just plan-spec record-queue` (reconciling
the **entire** core specification, `0 uncovered`) and `just plan-spec record-queue-py`
(limited to this ticket's constructs), and `weed` at the end. Stop and ask the maintainer if
a spec looks wrong or silent. Put Rust unit tests in the module they test (decision 0009),
Rust integration tests in `crates/record-queue/tests/`, and Python tests in
`crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `ack`, `nack`, 6-way `end`, `notes`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `ack`/`nack`, `__traverse__` notes, Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `RecordNotHeld`, `MarkConflict` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stubs for `_native` `ack`/`nack` |
| `crates/record-queue-py/python/record_queue/*.py` | `ack`, `nack`, shortcuts, new enum variants and exceptions |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC note-cycle, and Hypothesis model tests |
| `CHANGELOG.md` | record T97 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `ack`, `nack`, all six `end()` fates, and `notes()` in `crates/record-queue`.
3. Expose `ack`/`nack` and `notes()` traversal in `_native`, implement Python `ack`/`nack`,
   shortcuts, and exceptions, and add all unit, integration, GC, example, and model tests.
4. Reconcile **every** obligation in `just plan-spec record-queue` (full core spec) and this
   ticket's constructs in `just plan-spec record-queue-py` (`propagate`), run `weed`, and
   update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree.
- Hand-back notes record `N obligations, M covered, 0 uncovered` for the **entire**
  `record-queue` specification and for this ticket's constructs in `record-queue-py`.
- Passing Goal example, all six hold-end cases, retested `NothingLostWhileHeld` and
  `EndReportsShedInOrder` across all marks, refusal-order tests, nack-note GC cycle test,
  and stateful models reaching all six endings and every refusal.

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T97-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T97-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T97-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T97-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T97-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T97-1/findings-breakage.md \
  2> ai_tmp/review/T97-1/log-breakage.txt
```

Sol takes `conformance`; Neon takes `breakage`. An empty findings file is a failed review,
not a clean one; a reviewer that fails leaves its reason in its `log-*.txt` file.

## Verification

- `just test`
- `just public-api`
- `just py-lint && just py-typecheck && just py-test`
- `just check`

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (full `record-queue` and T97 `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
