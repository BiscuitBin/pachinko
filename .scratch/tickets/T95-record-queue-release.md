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
unsettled records (with and without a waiting deferred version), idempotent `release()`, and
`held.ended`. Follow `.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement `RecordQueue::end` in Rust and `HeldSet.release()` plus `HeldSet.ended` in Python,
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

### Rust core (`crates/record-queue`)

- Add `Refusal::HeldSetEnded` to `Refusal`.
- Add `end(&mut self, held_set: &HeldSet) -> Result<Vec<ShedVersion<P, N>>, Refusal>`.
- Refusal order in `end`: check `WrongQueue` (`!Arc::ptr_eq`) first, then `HeldSetEnded`
  (not the currently open hold, including when a later hold is open on the same queue).
  Neither refusal mutates either queue.
- For `held_records`: per `EndedHasNoHeldRecords`, an ended hold belonging to this queue
  returns `Ok(vec![])` (empty list, **not** `HeldSetEnded`), while a handle from another
  queue still returns `Err(Refusal::WrongQueue)`.
- On an open hold, `end` transitions the hold to ended, clears `open_held_set`, walks held
  records in `(position, key)` order (`take_ordered`), and reconciles each unsettled record:
  - No deferred version (`RequeueUnsettledRecord`): returns to `queued` at its original
    `position`, clearing held fields; nothing shed.
  - Deferred version waiting (`SupersedeUnsettledHeldVersion`): sheds the held version with
    `ShedReason::Superseded` and `note: None`, queues the newer version at the **old**
    `position`, and clears held/deferred fields.
- Return shed versions in `(position, key)` order (`shed_from_end`, `EndReportsShedInOrder`),
  keeping no copy in the queue.
- Keep `payloads()` yielding each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout.

### Python layer (`crates/record-queue-py`)

- Expose `_NativeQueue.end` in `_native` and add Rust unit tests (including `WrongQueue` and
  `HeldSetEnded` after a second hold opens) to keep `just coverage` at or above 90%.
- Add frozen slotted generic dataclass `Ended[T]` with immutable tuple fields
  `dead_letters: tuple[Shed[T], ...]` and `superseded: tuple[Shed[T], ...]` in core's
  `(position, key)` order (`group_ended`, `empty_ended`).
- Add `HeldSetOpen(Refusal)` (no built-in parents beyond `Exception`). Do **not** add
  Python's `HeldSetEnded` here—nothing in Python can raise it yet (`T96` adds it).
- `HeldSet.release() -> Ended[T]` ends an open hold, clears `queue.held`, caches the `Ended`
  result, and returns it; calling `release()` again on an ended or empty hold returns the
  cached `Ended` without calling `_native.end` again.
- `HeldSet.ended -> Ended[T]` returns the cached `Ended` once ended (including empty pulls,
  which have `Ended((), ())`) and raises `HeldSetOpen` while open.
- After release, `len(held)` becomes `0`, `bool(held)` becomes `False`, `list(held)` yields
  nothing, and any retained `HeldRecord` remains readable (`key`, `rank`, `payload`, `mark`).

## Specification constructs

- **`record-queue`:** `HeldSet.status`, `HeldSet.EndedHasNoHeldRecords`, `Record.status`,
  `EndHeldSet`, `RefuseEndEnded`, `RefuseEndWrongQueue` (from `T94` spec edit),
  `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion`, `NothingLostWhileHeld`,
  `EndReportsShedInOrder`, `shed_from_end`.
- **`record-queue-py`:** `Ended`, `PyHeldSet.status`, `PyHeldSet.ended_result`,
  `PyHeldSet.EndedMatchesCoreEnded`, `ReleaseOpenHeldSet`, `ReleaseEndedHeldSet`,
  `ReadEndedResult`, `RefuseReadEndedOpen`, `OnCoreEndedWithoutCallback`, `group_ended`,
  `empty_ended`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust `end` refusal order: `WrongQueue` beats `HeldSetEnded` (including an ended handle
  used while a later hold is open on the same queue), and neither refusal mutates either
  queue.
- Rust `held_records` on an ended hold of the same queue returns `Ok(vec![])`
  (`EndedHasNoHeldRecords`, not `HeldSetEnded`), while a foreign handle returns
  `Err(Refusal::WrongQueue)`.
- `end` on a queue cloned with an open hold works with the clone's own handle and leaves
  the original's hold open.
- Multiple unsettled deferred records shed in `(position, key)` order, including ties at
  equal arrival and falling arrivals in Rust.
- An unsettled deferred version keeps its old position ahead of records that arrived later.
- Idempotent `release()` and `empty_pull.release() == empty_pull.ended == Ended((), ())`.
- Retained `HeldRecord` stays readable after release while `len(held) == 0`, `bool(held)`
  is `False`, and `list(held) == []`.
- Garbage collection: `gc.collect()` collects a queue after pull, defer, and release.
- Extended `proptest` and `hypothesis` models covering `end`/`release` and `ended`, failing
  under the fixed seed unless `requeued_unsettled`, `superseded_unsettled_deferred`,
  `end_ended` (Rust), `end_wrong_queue` (Rust), `release_repeat`, and `held_set_open` are
  all reached.

## Working from the specifications

Use `allium` to read both specs, `propagate` with `just plan-spec` limited to this ticket's
constructs, and `weed` at the end. Stop and ask the maintainer if a spec looks wrong or
silent. Put Rust unit tests in the module they test (decision 0009), Rust integration tests
in `crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `Refusal::HeldSetEnded`, `end()`, unsettled reconciliation, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `end` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `Ended`, `HeldSetOpen` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `end` |
| `crates/record-queue-py/python/record_queue/*.py` | `Ended`, `HeldSetOpen`, `HeldSet.release()`, `HeldSet.ended` |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC, and Hypothesis model tests |
| `CHANGELOG.md` | record T95 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `Refusal::HeldSetEnded` and `RecordQueue::end` (and ensure `held_records`
   returns `Ok(vec![])` for an ended hold of the same queue) in `crates/record-queue`.
3. Expose `end` in `_native`, implement `Ended`, `HeldSetOpen`, `release()`, and `ended` in
   `python/record_queue/`, and add all unit, integration, GC, example, and stateful model
   tests.
4. Reconcile obligations with `propagate`, run `weed`, and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree.
- Hand-back notes record `N obligations, M covered, 0 uncovered` from `propagate` for this
  ticket's constructs in each specification, plus passing Goal example, `WrongQueue` and
  stale-handle-under-new-hold tests, GC cycle test, and stateful models reaching every new
  outcome.
- `HeldSetEnded` is not yet exported by `record_queue` in Python (arrives in `T96`).

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T95-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T95-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T95-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T95-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T95-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T95-1/findings-breakage.md \
  2> ai_tmp/review/T95-1/log-breakage.txt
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
