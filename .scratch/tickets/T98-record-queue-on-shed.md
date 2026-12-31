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
implement `OnShedFailed`, and handle clean delivery, ordinary callback exceptions, and
non-`Exception` `BaseException` stops (without `with` blocks yet).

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
  `RecordQueue.__init__`.
- Add `OnShedFailed(RecordQueueError)`—**neither** a `Refusal` **nor** an `ExceptionGroup`.
- Give `OnShedFailed` a `.failures` attribute holding an immutable
  `tuple[tuple[Shed[Any], Exception], ...]` of `(shed, error)` pairs in delivery order (do
  not export a separate `FailedDelivery` class), and attach one PEP 678 note (`add_note`)
  per failure built from `shed.key`, `shed.rank`, and
  `"".join(traceback.format_exception_only(error)).rstrip()` (`CallResultMapping`; no
  `try` wrapper, no placeholder, and no extra formatting test). In this ticket
  `OnShedFailed` has no `__cause__`.
- Document on both `RecordQueue.publish` and `HeldSet.release` that the queue change
  commits before `on_shed` runs, so callers must not retry after `OnShedFailed` or a stop.
- Do **not** test or document any behaviour for a callback that calls back into the queue,
  beyond documenting that re-entrancy is neither prevented nor supported and nothing is
  promised (`OnShedReentrancy`).

### Delivery lifecycle (no `with` block yet)

- Commit the queue change (and cache `held.ended` and clear `queue.held` on `release()`)
  **before** calling `on_shed` for the first version; repeating `release()` returns cached
  `Ended` without calling `on_shed`.
- Deliver in core order (`[shed]` for `publish` when `shed is not None`; the flat ordered
  list that `_native.end(rows)` fills — a list the set already has — for `release()`,
  tested with multiple unsettled deferred records so `T98` does not depend on `T96` or
  `T97`). Share one end-cache-deliver helper for `T99`.
- Follow `CallbackStepReturns`, `CallbackStepRaisesError` (keep delivering remaining
  versions, then raise `OnShedFailed(failures)` with no `__cause__`), and
  `CallbackStepRaisesStop` (skip remaining versions, propagate `stop_error`, add a stop
  note if and only if `failed` is non-empty).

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
- Exact `Shed` delivered on all three publish shedding routes (queued supersede, deferred
  supersede, stale), and no delivery on new key, first deferral, or refusal.
- `publish` raising `OnShedFailed` on a supersede leaves the new version stored, so
  publishing it again raises `EqualRank`. (A stale version is never stored: publishing it
  again is stale again, and sheds it a second time.)
- Multi-version release where callback #1 raises `Exception`, #2 succeeds, and #3 raises
  `Exception`: all three are called, `OnShedFailed.failures` holds `(#1, #3)` in order,
  `__notes__` has two notes naming key, rank, and error, and `__cause__ is None`.
- `OnShedFailed` is a `RecordQueueError`, not a `Refusal`, and not an `ExceptionGroup`.
- `BaseException` stop on callback #1 skips #2 and #3 and propagates with **no** stop note.
- `Exception` on callback #1 followed by `BaseException` stop on #2 skips #3 and propagates
  the stop **with** a stop note.
- Repeat `release()` after failed or stopped delivery returns cached `Ended` without
  calling `on_shed` again.
- Extend the Hypothesis stateful model with `on_shed` callbacks that return, raise an
  `Exception`, or raise a stop, on both `publish` and `release`. Run the cases above as
  explicit traces through the same model assertions as the bounded fixed-seed runs. No
  generated run has to reach every outcome.

## Working from the specifications

Use `allium` to read `crates/record-queue-py/specs/record-queue-py.allium` and `propagate`
with `just plan-spec record-queue-py` limited to this ticket's constructs. Record
`N obligations, M covered, K uncovered` with a one-line reason for each uncovered item
(only valid reasons: guard restates an invariant, or surface names no actor). Stop and ask
the maintainer if a spec looks wrong or silent. Put Python tests in
`crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `OnShedFailed` |
| `crates/record-queue-py/python/record_queue/*.py` | `on_shed` param, delivery helper, `OnShedFailed`, docstrings |
| `crates/record-queue-py/tests/*.py` | pytest, example, and Hypothesis model tests |
| `CHANGELOG.md` | record T98 additions under `record-queue-py` |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Add `OnShedFailed`, add `on_shed` to `RecordQueue`, and wire the shared delivery engine
   into `publish` and `HeldSet.release()` (independent of `T96`/`T97`).
3. Add pytest tests covering all non-block delivery paths, the Goal example, and the
   extended Hypothesis model.
4. Reconcile this ticket's obligations with `propagate` and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree (and no Rust files changed), and all Goal,
  hand-written, and model tests above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in `record-queue-py` (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T98-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
