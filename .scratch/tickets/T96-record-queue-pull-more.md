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
assert [r.key for r in held] == ["a", "b"]
assert held.pull(limit=0) == [] and held.pull(limit=-1) == []
assert [r.key for r in held.pull()] == ["c"]
assert held.pull() == []  # nothing queued returns empty list, does not raise
held.release()
# held.pull() and q.pull().pull() (empty pull) both raise HeldSetEnded
```

## Non-goals

- `ack` and `nack` (`T97`), `on_shed` (`T98`), or `with` blocks (`T99`).

## Design decisions and constraints

### Rust core (`crates/record-queue`)

- Add
  `pull_more(&mut self, held_set: &HeldSet, limit: Option<i64>) -> Result<Vec<HeldView<P>>, Refusal>`
  (`P: Clone`).
- Refusal order: check `WrongQueue` (`!Arc::ptr_eq`) first, then `HeldSetEnded` (including
  when a later hold is open on the same queue). Neither refusal mutates either queue.
- On an open hold, take up to `limit` queued records in `(position, key)` order
  (`take_ordered`), mark each held via `HoldRecord`, and return only the newly pulled
  `HeldView`s in that order. When nothing is queued or `limit < 1`, return an empty `Vec`
  and keep the hold open.
- `held_records(&self, held_set)` and `end(&mut self, held_set)` list **all** records in the
  hold ordered by `(position, key)` smallest first—not by pull insertion order (matters in
  Rust when a lower arrival arrives between `pull` and `pull_more`).
- Keep `payloads()` yielding each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout (including records added by `pull_more`).

### Python layer (`crates/record-queue-py`)

- Expose `_NativeQueue.pull_more` in `_native` (mapping `limit <= 0` to `Some(0)` and
  `limit > i64::MAX` to `None`; do not reject `bool`) and add Rust unit tests in
  `crates/record-queue-py/src/` to keep `just coverage` at or above 90%.
- Add `HeldSetEnded(Refusal)` (no built-in parents beyond `Exception`) and export it from
  `record_queue`.
- Add `HeldSet.pull(limit: int | None = None) -> list[HeldRecord[T]]` (name follows
  `crates/record-queue-py/prototype/sketch.py` on branch `prototype/record-queue-py`).
- On an ended hold—including an empty pull's already-ended `HeldSet`, which has no core set
  behind it—`held.pull(...)` raises `HeldSetEnded` before consulting `_native`.
- On an open hold with nothing queued or `limit < 1`, `held.pull(...)` returns `[]` and does
  not raise.
- A loop already started over `held` (`iter(held)`—which snapshots eagerly at `iter()`, not
  at the first `next()`, per `T94`) yields only the records held when that loop began,
  excluding records added by `held.pull(...)` during the loop; a fresh loop over `held` sees
  all held records in `(position, key)` order.
- Calling `queue.pull(...)` while a hold is open still raises `AlreadyHeld`.

## Specification constructs

- **`record-queue`:** `PullIntoHeldSet`, `RefusePullMoreEnded`, `RefusePullMoreWrongQueue`
  (from `T94` spec edit).
- **`record-queue-py`:** `PyPullMore`, `RefusePullMoreEnded`, `OnPullMoreBatch`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust refusal order: `WrongQueue` beats `HeldSetEnded` (including an ended handle under a
  newer hold), and neither refusal mutates either queue.
- Empty queue and `limit` values `0`, `-1`, `i64::MIN`, `None`, and Python `10**100`
  return an empty batch without raising.
- Calling `held.pull()` on an empty pull's `HeldSet` (no core set behind it) raises
  `HeldSetEnded`.
- Snapshot iteration started before `held.pull()` excludes records pulled mid-loop.
- Rust ordering across pulls: a lower arrival published after `pull` and added via
  `pull_more` appears earlier in `held_records` and `end` (ordered by `(position, key)`,
  not pull insertion order).
- Calling `queue.pull()` while a hold is open still raises `AlreadyHeld`.
- Garbage collection: `gc.collect()` collects a queue with a cycle through a payload added
  by `pull_more`.
- Extended `proptest` and `hypothesis` models covering `pull_more`/`held.pull`, failing
  under the fixed seed unless `pull_more_nonempty`, `pull_more_empty`, `pull_more_ended`,
  and `pull_more_wrong_queue` (Rust) are all reached.

## Working from the specifications

Use `allium` to read both specs, `propagate` with `just plan-spec` limited to this ticket's
constructs, and `weed` at the end. Stop and ask the maintainer if a spec looks wrong or
silent. Put Rust unit tests in the module they test (decision 0009), Rust integration tests
in `crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `pull_more()`, unit and `proptest` model tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `pull_more` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `HeldSetEnded` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `pull_more` |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSetEnded`, `HeldSet.pull()` |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC, and Hypothesis model tests |
| `CHANGELOG.md` | record T96 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `RecordQueue::pull_more` in `crates/record-queue`.
3. Expose `pull_more` in `_native`, add `HeldSetEnded` and `HeldSet.pull()` in
   `python/record_queue/`, and add all unit, integration, GC, example, and stateful model
   tests.
4. Reconcile obligations with `propagate`, run `weed`, and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree.
- Hand-back notes record `N obligations, M covered, 0 uncovered` from `propagate` for this
  ticket's constructs in each specification, plus passing Goal example, `WrongQueue`,
  empty-pull `HeldSetEnded`, mid-loop snapshot, GC cycle, and stateful model tests reaching
  every new outcome.

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T96-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T96-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T96-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T96-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T96-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T96-1/findings-breakage.md \
  2> ai_tmp/review/T96-1/log-breakage.txt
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
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
