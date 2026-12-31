---
id: T95
title: "Release a held set, reconcile unsettled records, and read held.ended"
status: todo
depends_on: [T94]
parallel_with: []
branch: ticket/t95-record-queue-release
estimated_size: M
---

# T95: Release a held set, reconcile unsettled records, and read `held.ended`

## Context

`T94` added pulling records into a `HeldSet`, inspecting views, and deferring newer publishes
while a key is held, with no way to end a hold yet.
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` define ending a held set, reconciling
unsettled records, idempotent `release()`, and `held.ended`. On 2026-12-31 the maintainer
decided that passing a handle from another queue needs an explicit rule in the core
specification first (and doubted `HeldSetEnded`). Because `end` is the first Rust operation
to take a handle, that specification edit lands in this ticket's first commit. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Add the `wrong_queue` rules to both specifications for all four core held-set triggers, then
implement `RecordQueue::end` in Rust and `HeldSet.release()` plus `HeldSet.ended` in Python,
closing the open-hold lifecycle so a caller can release a hold, inspect shed superseded
versions in `(position, key)` order, and pull again.

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
q.publish("a", rank=1, payload="a1")
q.publish("b", rank=1, payload="b1")
held = q.pull(limit=1)
(rec,) = list(held)
q.publish("a", rank=2, payload="a2")  # deferred behind held a@1

ended = held.release()
assert ended == rq.Ended(
    dead_letters=(),
    superseded=(rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),),
)
assert held.release() == ended and held.ended == ended
assert len(held) == 0 and not held and list(held) == [] and q.held is None
assert (rec.key, rec.rank, rec.payload, rec.mark) == ("a", 1, "a1", rq.Mark.UNSETTLED)

again = q.pull(limit=2)
assert [(r.key, r.rank) for r in again] == [("a", 2), ("b", 1)]  # a@2 kept old place
# again.ended raises HeldSetOpen
```

## Non-goals

- `held.pull` / `pull_more` (`T96`), `ack` / `nack` (`T97`), `on_shed` (`T98`), or `with`
  blocks (`T99`).
- Adding Python's `HeldSetEnded` exception class (nothing in Python raises it here because
  `release()` is idempotent; `T96` adds it when `held.pull` first raises it).

## Design decisions and constraints

### Specification edit (commit 1)

- This ticket chooses `wrong_queue` (`Refusal::WrongQueue`), checked first before
  `held_set_ended`, changing nothing on either queue.
- In `crates/record-queue/specs/record-queue.allium`, add `wrong_queue` to `enum Refusal`,
  update the four held-set triggers (`PullMore`, `Ack`, `Nack`, `End`) to take `queue`
  alongside `held_set`, guard their existing rules with `held_set.queue = queue`, check the
  comment above the `Ack`/`Nack` "not held" rules saying `record.held_set != held_set` can
  never happen so it stays true, and add the four refusing rules (`RefuseEndWrongQueue`,
  `RefusePullMoreWrongQueue`, `RefuseAckWrongQueue`, `RefuseNackWrongQueue`). The last
  three rules' code, tests, and obligations belong to `T96` and `T97`, not `T95`.
- In `crates/record-queue-py/specs/record-queue-py.allium`, update delegated calls to those
  four triggers to pass `queue: held_set.queue.inner` (adding the invariant-restatement
  guard `requires: held_set.queue.status = ready` so `alliumpy gate` accepts `queue.inner`),
  and note in `ExceptionHierarchy` that `wrong_queue` is unreachable in Python and has no
  Python exception class. Use the `tend` skill.

### Rust core (`crates/record-queue`)

- Add `Refusal::WrongQueue`, `Refusal::HeldSetEnded`, and
  `end(&mut self, held_set: &HeldSet) -> Result<Vec<ShedVersion<P, N>>, Refusal>`.
- Refusal order in `end`: check `WrongQueue` (`!Arc::ptr_eq`) first, then `HeldSetEnded`
  (including when a later hold is open on the same queue). Neither mutates either queue.
- On an open hold, end it, reconcile unsettled records per `RequeueUnsettledRecord` and
  `SupersedeUnsettledHeldVersion` (deferred version keeps the old `position`), and return
  shed versions in `(position, key)` order (`shed_from_end`, `EndReportsShedInOrder`).
- Keep `payloads()` yielding each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout.

### Python layer (`crates/record-queue-py`)

- Follow `T93`/`T94`'s bridge convention: `_NativeQueue.end()` takes no handle argument,
  asks the core for `open_held_set()` (raising `RuntimeError` if `None`, since Python's
  `HeldSet` never calls it when no hold is open), and returns the **flat ordered** list
  of `(key, rank, payload, reason_tag, note)` tuples in core's `(position, key)` order
  (`T98` and `T99` need this ungrouped order for `on_shed`). Add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add frozen generic dataclass `Ended[T]` (`dead_letters`, `superseded` as immutable tuples
  grouped in Python), `HeldSetOpen(Refusal)` (no built-in parents beyond `Exception`),
  idempotent `HeldSet.release() -> Ended[T]` (caches `Ended` and skips `_native.end()` on
  repeat or empty pulls), and `HeldSet.ended -> Ended[T]`. Do **not** add Python's
  `HeldSetEnded` here (`T96` adds it).

## Specification constructs

- **`record-queue`:** `HeldSet.status`, `HeldSet.EndedHasNoHeldRecords`, `Record.status`,
  `EndHeldSet`, `RefuseEndEnded`, `RefuseEndWrongQueue` (added in commit 1),
  `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion`, `NothingLostWhileHeld`,
  `EndReportsShedInOrder`, `shed_from_end`.
- **`record-queue-py`:** `Ended`, `PyHeldSet.status`, `PyHeldSet.ended_result`,
  `PyHeldSet.EndedMatchesCoreEnded`, `ReleaseOpenHeldSet`, `ReleaseEndedHeldSet`,
  `ReadEndedResult`, `RefuseReadEndedOpen`, `OnCoreEndedWithoutCallback`, `group_ended`,
  `empty_ended`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust `end` refusal order: `WrongQueue` beats `HeldSetEnded` (using two queues with
  matching generation, a foreign ended handle, and an owned ended handle while a later hold
  is open), and neither refusal mutates either queue.
- Clone isolation: on a queue cloned with an open hold, `end` refuses the original queue's
  handle with `WrongQueue`, succeeds with the clone's own handle, and leaves the original's
  hold open.
- Multiple unsettled deferred records shed in `(position, key)` order, including ties at
  equal arrival and falling arrivals in Rust.
- An unsettled deferred version keeps its old position ahead of records that arrived later.
- Idempotent `release()` and `empty_pull.release() == empty_pull.ended == Ended((), ())`.
- Retained `HeldRecord` stays readable after release while `len(held) == 0`, `bool(held)`
  is `False`, and `list(held) == []`.
- Extend the Rust and Python `requires`-based models with `end`/`release` and `ended`,
  running bounded fixed-seed generated traces plus explicit witness cases through the same
  assertions.

## Working from the specifications

Use `allium` to read both specs, `tend` for commit 1, and `propagate` with `just plan-spec`
limited to this ticket's constructs. Record `N obligations, M covered, K uncovered` with a
one-line reason for each uncovered item (only valid reasons: guard restates an invariant,
or surface names no actor). Stop and ask the maintainer if a spec looks wrong or silent. Put
Rust unit tests in the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/specs/record-queue.allium` | add `wrong_queue` refusal and rules for all four held-set triggers |
| `crates/record-queue-py/specs/record-queue-py.allium` | pass `queue` to core triggers (`status = ready`); note `wrong_queue` unreachable |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `Refusal::WrongQueue`, `Refusal::HeldSetEnded`, `end()`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` flat ordered `end` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `Ended`, `HeldSetOpen` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `end` |
| `crates/record-queue-py/python/record_queue/*.py` | `Ended`, `HeldSetOpen`, `HeldSet.release()`, `HeldSet.ended` |
| `crates/record-queue-py/tests/*.py` | pytest, example, and Hypothesis model tests |
| `CHANGELOG.md` | record T95 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Commit 1: use `tend` for the `wrong_queue` edits in both specs; pass `just check-specs`.
3. Implement `Refusal::WrongQueue`, `Refusal::HeldSetEnded`, and `RecordQueue::end` in
   `crates/record-queue`.
4. Expose flat ordered `end()` in `_native`, implement `Ended`, `HeldSetOpen`, `release()`,
   and `ended` in `python/record_queue/`, and add all unit, integration, example, and model
   tests.
5. Reconcile this ticket's obligations with `propagate` and update `CHANGELOG.md`.
6. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check-specs` passes after commit 1, with `wrong_queue` specified on all four core
  held-set triggers and noted unreachable in `record-queue-py.allium`.
- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in each spec (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T95-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, `just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
