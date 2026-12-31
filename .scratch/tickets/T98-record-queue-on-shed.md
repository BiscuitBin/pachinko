---
id: T98
title: "Deliver shed versions to on_shed on publish and release"
status: todo
depends_on: [T95]
parallel_with: [T96, T97]
branch: ticket/t98-record-queue-on-shed
estimated_size: M
---

# T98: Deliver shed versions to `on_shed` on `publish` and `release`

## Context

`T93`–`T95` implemented publishing, holding, deferral, and releasing unsettled holds.
`crates/record-queue-py/specs/record-queue-py.allium` adds an optional per-queue `on_shed`
callback that receives every shed version after the queue change commits, together with
`OnShedFailed` and non-`Exception` stop propagation. This behaviour exists in the Python
layer only (no Rust or `_native` changes). `T96` and `T97` may merge before or after this
ticket; do not depend on either (`held.pull`, `ack`, or `nack`). Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Add `on_shed` callback delivery to `RecordQueue`, `publish`, and `HeldSet.release()`,
implement `OnShedFailed` and `FailedDelivery`, and handle clean delivery, ordinary callback
exceptions, and non-`Exception` `BaseException` stops (without `with` blocks yet).

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

seen: list[rq.Shed[str]] = []
q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
q.publish("a", rank=1, payload="a1")
q.publish("b", rank=1, payload="b1")
q.publish("a", rank=2, payload="a2")  # delivers a@1 (SUPERSEDED)
assert seen == [rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)]

held = q.pull(limit=2)
q.publish("a", rank=3, payload="a3")  # deferred; sheds nothing yet
q.publish("b", rank=2, payload="b2")  # deferred; sheds nothing yet
ended = held.release()
assert len(seen) == 3 and tuple(seen[1:]) == ended.superseded
held.release()  # repeat release returns cached Ended without re-invoking on_shed
assert len(seen) == 3
```

## Non-goals

- Rust `record-queue` or `_native` changes (this behaviour exists in Python only).
- `with` blocks and block-error delivery outcomes (`T99`).
- Depending on `T96` (`held.pull`) or `T97` (`ack`/`nack`).

## Design decisions and constraints

### Python API (`crates/record-queue-py/python/record_queue/`)

- Add keyword-only `on_shed: Callable[[Shed[T]], None] | None = None` to
  `RecordQueue.__init__` (matching `crates/record-queue-py/prototype/sketch.py` on branch
  `prototype/record-queue-py`).
- Add `OnShedFailed(RecordQueueError)`—**neither** a `Refusal` **nor** an `ExceptionGroup`
  (the merged specification overrides the earlier prototype sketch).
- Give `OnShedFailed` a `.failures` attribute holding an immutable tuple of
  `FailedDelivery(NamedTuple)` pairs `(shed: Shed[Any], error: Exception)` in delivery order,
  and attach one PEP 678 note (`add_note`) per failure naming the version (`key` and `rank`)
  and its error (`CallResultMapping`). In this ticket `OnShedFailed` has no `__cause__`.
- Document on `RecordQueue.publish` that when `OnShedFailed` is raised, the publish already
  succeeded in the queue, so callers must not retry.
- Do **not** test or document any behaviour for a callback that calls back into the queue,
  beyond documenting that re-entrancy is neither prevented nor supported and nothing is
  promised (`OnShedReentrancy`).

### Delivery lifecycle (no `with` block yet)

- Commit the queue change (and cache `held.ended` and clear `queue.held` on `release()`)
  **before** calling `on_shed` for the first version. Repeating `release()` returns the
  cached `Ended` without running `on_shed` again.
- Deliver versions in core order: for `publish`, `[shed]` when `shed is not None`; for
  `release()`, the ordered `shed_list` returned by `_native.end` (test multi-version
  delivery using multiple unsettled deferred records so this ticket needs neither `T96` nor
  `T97`).
- When `on_shed` returns normally (`CallbackStepReturns`), continue with the tail.
- When `on_shed` raises an ordinary `Exception` (`CallbackStepRaisesError`), record
  `FailedDelivery(current, error)` and **continue delivering** all remaining waiting
  versions; when waiting is empty, raise `OnShedFailed(failures)` (`DeliveryFailedNoBlockError`,
  no `__cause__`).
- When `on_shed` raises a non-`Exception` `BaseException` such as `KeyboardInterrupt` or
  `SystemExit` (`CallbackStepRaisesStop`), stop delivery immediately, skip remaining waiting
  versions, and propagate `stop_error` (`DeliveryStoppedNoBlockError`). Add a stop note to
  `stop_error` recording that `on_shed` had failed **if and only if** `failed` is non-empty
  (attach no note when `failed` is empty).
- Ensure `RecordQueue.__init__` / delivery keeps `_NativeQueue` GC-safe (a callback closure
  holding a reference to the queue is collected by `gc.collect()` because `RecordQueue` and
  its `on_shed` attribute live in Python).

## Specification constructs

- **`record-queue`:** none (Python layer only).
- **`record-queue-py`:** `CodeEnding`, `CallResult`, `FailedDelivery`, `PyQueue.on_shed`,
  `Delivery`, `Delivery.status`, `Delivery.stop_error`, `Delivery.held_set`,
  `Delivery.publish_result`, `Delivery.PublishOrHold`, `Delivery.DeliveringHasWaiting`,
  `Delivery.FinishedHasNoWaiting`, `Delivery.HoldDeliveryHasEndedHold`,
  `Delivery.PublishDeliveryHasNoBlock`, `OnPublishStartsDelivery`,
  `OnCoreEndedStartsDelivery`, `CallbackStepReturns`, `CallbackStepRaisesError`,
  `CallbackStepRaisesStop`, `DeliveryClean`, `DeliveryFailedNoBlockError`,
  `DeliveryStoppedNoBlockError`, `ShedCallback`, `OnShedReentrancy`, `tail`, `append`.

### Hand-written tests (`docs/reference/testing.md`)

- Queue state and `held.ended` are already committed before the first `on_shed` call runs.
- `publish` raising `OnShedFailed` leaves the published version stored (retrying raises
  `EqualRank`).
- Multi-version release where callback #1 raises `Exception`, #2 succeeds, and #3 raises
  `Exception`: all three are called, `OnShedFailed.failures` holds (#1, #3) in order,
  `__notes__` has two notes naming key, rank, and error, and `__cause__ is None`.
- `OnShedFailed` is a `RecordQueueError`, not a `Refusal`, and not an `ExceptionGroup`.
- `BaseException` stop on callback #1 skips #2 and #3 and propagates with **no** stop note.
- `Exception` on callback #1 followed by `BaseException` stop on #2 skips #3 and propagates
  the stop **with** a stop note.
- Repeat `release()` after failed or stopped delivery returns cached `Ended` without
  calling `on_shed` again.
- Garbage collection: `gc.collect()` collects a queue whose `on_shed` closure references
  the queue.
- Extended Hypothesis stateful model covering `on_shed` (clean, error, and stop callbacks
  on `publish` and `release`), failing under the fixed seed unless `delivery_clean`,
  `delivery_failed_no_block`, `delivery_stopped_clean`, and `delivery_stopped_after_fail`
  are all reached.

## Working from the specifications

Use `allium` to read `crates/record-queue-py/specs/record-queue-py.allium`, `propagate` with
`just plan-spec record-queue-py` limited to this ticket's constructs, and `weed` at the end.
Stop and ask the maintainer if a spec looks wrong or silent. Put Python tests in
`crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `OnShedFailed`, `FailedDelivery` |
| `crates/record-queue-py/python/record_queue/*.py` | `on_shed` param, delivery helper, `OnShedFailed`, `FailedDelivery`, docstrings |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC, and Hypothesis model tests |
| `CHANGELOG.md` | record T98 additions under `record-queue-py` |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Add `OnShedFailed` and `FailedDelivery`, add `on_shed` to `RecordQueue`, and wire the
   delivery engine into `publish` and `HeldSet.release()` (independent of `T96`/`T97`).
3. Add pytest tests covering all non-block delivery paths, the Goal example, GC cycle test,
   and extended Hypothesis stateful model.
4. Reconcile obligations for this ticket's constructs with `propagate`, run `weed`, and
   update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree (and no Rust files changed).
- Hand-back notes record `N obligations, M covered, 0 uncovered` from `propagate` for this
  ticket's constructs in `record-queue-py`.
- Passing Goal example, multi-version error/stop/note tests, `OnShedFailed` type checks,
  GC closure-cycle test, and Hypothesis model reaching every new delivery outcome.

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T98-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T98-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T98-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T98-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T98-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T98-1/findings-breakage.md \
  2> ai_tmp/review/T98-1/log-breakage.txt
```

Sol takes `conformance`; Neon takes `breakage`. An empty findings file is a failed review,
not a clean one; a reviewer that fails leaves its reason in its `log-*.txt` file.

## Verification

- `just py-lint && just py-typecheck && just py-test`
- `just check`

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
