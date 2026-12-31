---
id: T96
title: "Pull more records into an open held set"
status: todo
depends_on: [T95]
parallel_with: [T98]
branch: ticket/t96-record-queue-pull-more
estimated_size: S
---

# T96: Pull more records into an open held set

## Context

`T94` and `T95` implemented opening and releasing a `HeldSet`. Callers that drain a queue in
batches inside one hold need `RecordQueue::pull_more` in Rust and `HeldSet.pull` in Python,
governed by `crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium`. This ticket may run in parallel with
`T98` (both edit Python files under `crates/record-queue-py/python/record_queue/`; rebase
per `.scratch/tickets/CONVENTIONS.md` §11 before pushing). Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement `RecordQueue::pull_more` in Rust and `HeldSet.pull(limit=None)` in Python, along
with Python's `HeldSetEnded` exception (this slice is its first Python raiser).

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
for i, key in enumerate(["a", "b", "c"]):
    q.publish(key, rank=1, payload=f"v{i}")

held = q.pull(limit=1)
it = iter(held)
more = held.pull(limit=1)
assert [r.key for r in more] == ["b"]
assert [r.key for r in it] == ["a"]  # loop started before pull() excludes "b"
assert list(held)[1] is more[0]  # same HeldRecord identity
assert held.pull(limit=0) == [] and held.pull(limit=-1) == []
assert [r.key for r in held.pull()] == ["c"]
assert held.pull() == []  # nothing queued returns empty list, does not raise
held.release()
# held.pull() and rq.RecordQueue().pull().pull() (empty pull) both raise HeldSetEnded
```

## Non-goals

- `ack` and `nack` (`T97`), `on_shed` (`T98`), or `with` blocks (`T99`).

## Design decisions and constraints

### Rust core (`crates/record-queue`)

- Add
  `pull_more(&mut self, held_set: &HeldSet, limit: Option<i64>) -> Result<Vec<HeldView<P>>, Refusal>`
  (`P: Clone`), checking `WrongQueue` (`!Arc::ptr_eq`) before `HeldSetEnded` and returning
  only the newly held views (`[]` when empty or `limit < 1`, keeping the hold open).
- `held_records(&self)` lists all held views and `end(&mut self, held_set)` returns the
  shed subsequence, both ordered by `(position, key)` smallest first—not by pull insertion
  order (matters in Rust when a lower arrival arrives between `pull` and `pull_more`).
- Keep `payloads()` yielding each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout.

### Python layer (`crates/record-queue-py`)

- Expose `_NativeQueue.pull_more(limit)` (no handle argument; asks the core for
  `open_held_set()`, raising `RuntimeError` if `None`, reuses `T94`'s limit conversion,
  and returns ordered `(key, rank, payload)` rows). Add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add `HeldSetEnded(Refusal)` (no built-in parents beyond `Exception`) and
  `HeldSet.pull(limit: int | None = None) -> list[HeldRecord[T]]`, appending the new
  `HeldRecord` objects to the hold's canonical list and returning only the new ones.
- Check ended state (including empty pulls, which have no core set) in Python before calling
  `_native` so `held.pull(...)` raises `HeldSetEnded`.

## Specification constructs

- **`record-queue`:** `PullIntoHeldSet`, `RefusePullMoreEnded`, `RefusePullMoreWrongQueue`
  (from `T95` spec edit).
- **`record-queue-py`:** `PyPullMore`, `RefusePullMoreEnded`, `OnPullMoreBatch`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust refusal order: `WrongQueue` beats `HeldSetEnded` (including a foreign ended handle
  and an owned ended handle under a newer hold), and neither refusal mutates either queue.
- Limits with records queued: `0`, `-1`, and `i64::MIN` return an empty batch without
  raising, while `None` and Python `10**100` take every queued record; with nothing queued,
  every limit returns an empty batch.
- Calling `held.pull()` on an ended hold or on a fresh empty pull's `HeldSet`
  (`rq.RecordQueue().pull().pull()`) raises `HeldSetEnded`.
- Snapshot iteration started before `held.pull()` excludes records pulled mid-loop, and
  newly pulled records keep object identity across `list(held)`.
- Rust ordering across pulls: defer two held records from two different pulls with a lower
  arrival in the second pull, and verify both `held_records()` and the shed sequence from
  `end()` follow `(position, key)` order rather than pull order.
- Calling `queue.pull()` while a hold is open still raises `AlreadyHeld`.
- Extend the Rust and Python `requires`-based models with `pull_more`/`held.pull`, running
  bounded fixed-seed generated traces plus explicit witness cases through the same
  assertions.

## Working from the specifications

Use `allium` to read both specs and `propagate` with `just plan-spec` limited to this
ticket's constructs. Record `N obligations, M covered, K uncovered` with a one-line reason
for each uncovered item (only valid reasons: guard restates an invariant, or surface names
no actor). Stop and ask the maintainer if a spec looks wrong or silent. Put Rust unit tests
in the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `pull_more()`, unit and `proptest` model tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `pull_more` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `HeldSetEnded` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `pull_more` |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSetEnded`, `HeldSet.pull()` |
| `crates/record-queue-py/tests/*.py` | pytest, example, and Hypothesis model tests |
| `CHANGELOG.md` | record T96 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `RecordQueue::pull_more` in `crates/record-queue`.
3. Expose `pull_more` in `_native`, add `HeldSetEnded` and `HeldSet.pull()` in
   `python/record_queue/`, and add all unit, integration, example, and model tests.
4. Reconcile this ticket's obligations with `propagate` and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in each spec (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T96-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
