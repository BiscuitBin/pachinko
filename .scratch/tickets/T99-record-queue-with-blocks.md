---
id: T99
title: "Manage holds with Python with blocks and complete block-error delivery"
status: todo
depends_on: [T97, T98]
parallel_with: []
branch: ticket/t99-record-queue-with-blocks
estimated_size: M
---

# T99: Manage holds with Python `with` blocks and complete block-error delivery

## Context

`T93`–`T98` implemented the entire Rust core and every Python operation except context
management (`with` blocks) and the delivery outcomes that involve a block exception.
`crates/record-queue-py/specs/record-queue-py.allium` governs `EnterBlock`, `ExitBlock`,
all seven `CallResult` mappings, and `ExceptionHierarchy`. This behaviour exists in the
Python layer only (no Rust or `_native` changes) and closes
`crates/record-queue-py/specs/record-queue-py.allium`. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement `HeldSet.__enter__` and `HeldSet.__exit__` with all block-error delivery outcomes,
verify one release delivering both dead letters and superseded versions in core order to
`on_shed`, verify the complete exception hierarchy, and reconcile every obligation in
`crates/record-queue-py/specs/record-queue-py.allium`.

A Python caller can run this example (turn it into a `pytest` test; also serves as the
interleaved mixed-reason delivery test):

```python
import pytest
import record_queue as rq

seen: list[rq.Shed[str]] = []
q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
q.publish("a", rank=1, payload="a1")
q.publish("b", rank=1, payload="b1")
q.publish("c", rank=1, payload="c1")

boom = ValueError("boom")
with pytest.raises(ValueError) as exc_info, q.pull(limit=3) as held:
    q.publish("a", rank=2, payload="a2")  # unsettled deferred -> SUPERSEDED
    held.nack("b", note="bad")  # NACKED
    q.publish("c", rank=2, payload="c2")  # unsettled deferred -> SUPERSEDED
    raise boom
assert exc_info.value is boom

assert seen == [
    rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),
    rq.Shed("b", 1, "b1", rq.ShedReason.NACKED, "bad"),
    rq.Shed("c", 1, "c1", rq.ShedReason.SUPERSEDED, None),
]
assert held.ended == rq.Ended(dead_letters=(seen[1],), superseded=(seen[0], seen[2]))
```

## Non-goals

- Rust `record-queue` or `_native` changes (this behaviour exists in Python only).

## Design decisions and constraints

### Context manager (`HeldSet.__enter__` / `HeldSet.__exit__`)

- `__enter__(self) -> Self` returns `self` (works on open, already-released, and empty-pull
  holds).
- `__exit__(self, exc_type, exc, traceback) -> None` classifies `exc` into `CodeEnding`:
  `None` -> `returned`, `isinstance(exc, Exception)` -> `raised_error`, any other
  `BaseException` -> `raised_stop`.
- Already-ended hold (released inside the block, or an empty pull): do not call `_native.end(rows)`
  or `on_shed`; exit cleanly on `returned` (`ExitWithBlockAlreadyEndedClean`) or let Python
  re-raise `exc` unchanged on `raised_error` / `raised_stop`
  (`ExitWithBlockAlreadyEndedError`).
- Open hold with `on_shed is None` or empty `shed_list` (`OnCoreEndedWithoutCallback`): end
  the hold and cache `held.ended`, then exit cleanly or let Python re-raise `exc` unchanged.

### Complete outcome matrix (`CallResultMapping`)

When an open hold ends with `on_shed` set and non-empty `shed_list`, commit the end and
`held.ended` first, then run delivery according to every row below:

| Block ending | Callback outcome | Rule | Caller sees |
| --- | --- | --- | --- |
| `null` / `returned` | All returned (`failed` empty) | `DeliveryClean` | Return / exit normally; no note |
| `raised_error` / `raised_stop` | All returned (`failed` empty) | `DeliveryCleanReraisesBlock` | Re-raise `block_error`; no note |
| `null` / `returned` | `>= 1` `Exception` (`failed` non-empty) | `DeliveryFailedNoBlockError` | Raise `OnShedFailed(failures)` (`__cause__ is None`), 1 note per failure |
| `raised_error` | `>= 1` `Exception` (`failed` non-empty) | `DeliveryFailedOverBlockError` | `raise OnShedFailed(failures) from block_error` (`__cause__ is block_error`), 1 note per failure |
| `raised_stop` | `>= 1` `Exception` (`failed` non-empty) | `DeliveryFailedUnderBlockStop` | Re-raise `block_error` with a stop note (`on_shed` failed); `held.ended` intact |
| `null` / `returned` | `BaseException` stop (`waiting` tail skipped) | `DeliveryStoppedNoBlockError` | Propagate `stop_error`; stop note iff `failed` non-empty (none if empty) |
| `raised_error` / `raised_stop` | `BaseException` stop (`waiting` tail skipped) | `DeliveryStoppedWithBlockError` | Chain `stop_error` over `block_error` (`__context__`); stop note iff `failed` non-empty (none if empty) |

## Specification constructs

- **`record-queue`:** none (Python layer only).
- **`record-queue-py`:** `PyHeldSet.exit_block`, `PyHeldSet.exit_block_error`,
  `PyHeldSet.ExitBlockErrorMatchesEnding`, `PyHeldSet.ExitBlockExceptionHasObject`,
  `Delivery.block`, `Delivery.block_error`, `Delivery.BlockErrorMatchesEnding`,
  `Delivery.BlockExceptionHasObject`, `EnterWithBlock`, `ExitWithBlockOpen`,
  `ExitWithBlockAlreadyEndedClean`, `ExitWithBlockAlreadyEndedError`,
  `DeliveryCleanReraisesBlock`, `DeliveryFailedOverBlockError`,
  `DeliveryFailedUnderBlockStop`, `DeliveryStoppedWithBlockError`, `CallResultMapping`,
  `ExceptionHierarchy`.

### Hand-written tests (`docs/reference/testing.md`)

- Every row of the seven-row outcome table above, checking exact exception type and
  identity, `__cause__`, `__context__`, notes added by the call (none added when `failed`
  is empty), skipped waiting tail on callback stop, and `held.ended` completeness.
- Open hold with no delivery (`OnCoreEndedWithoutCallback`): nonempty shed with
  `on_shed=None`, and empty shed with an `on_shed` spy, asserting the hold ends and any
  block exception propagates by identity.
- Hold already released inside `with`: clean exit, `Exception`, and `BaseException`, none
  re-invoking `_native.end(rows)` or `on_shed`.
- Empty pull inside `with`: clean exit and error exit.
- Full 10-class `ExceptionHierarchy` MRO check (no built-in parents beyond `Exception`,
  `OnShedFailed` neither `Refusal` nor `ExceptionGroup`, `UnicodeEncodeError` outside
  `RecordQueueError`).
- Extend the Hypothesis stateful model with `with`-block exits (`returned`, `raised_error`,
  `raised_stop`). Run the outcome table and the other cases above as explicit traces through
  the same model assertions as the bounded fixed-seed runs. No generated run has to reach
  every outcome.

## Working from the specifications

Use `allium` to read `crates/record-queue-py/specs/record-queue-py.allium`, `propagate`
with `just plan-spec record-queue-py` on this ticket's constructs—then check against
`just plan-spec record-queue-py` that `T93`–`T99` together cover the whole Python
specification without missing any construct—and run `weed` over `record-queue-py`. Record
`N obligations, M covered, K uncovered` with a one-line reason for each uncovered item
(only valid reasons: guard restates an invariant, or surface names no actor). Stop and ask
the maintainer if a spec looks wrong or silent. Put Python tests in
`crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSet.__enter__`, `HeldSet.__exit__`, block-error delivery outcomes |
| `crates/record-queue-py/tests/*.py` | pytest matrix, Goal example, `ExceptionHierarchy`, and Hypothesis model tests |
| `CHANGELOG.md` | record T99 additions under `record-queue-py` |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `HeldSet.__enter__`, `HeldSet.__exit__`, and the four block-error delivery
   outcomes in `crates/record-queue-py/python/record_queue/`.
3. Add tests covering every row of the outcome matrix, open-hold no-delivery paths,
   already-released and empty-pull `with` blocks, full `ExceptionHierarchy`, the Goal
   example, and the extended Hypothesis model.
4. Reconcile this ticket's obligations (`propagate`), confirm `T93`–`T99` cover the entire
   `record-queue-py` specification, run `weed` on `record-queue-py`, and update
   `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree (and no Rust files changed), and all Goal,
  hand-written, and model tests above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` (with valid reasons for
  any uncovered item) for the complete `record-queue-py` specification (across `T93`–`T99`),
  plus `weed` clean on `record-queue-py`.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T99-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (full `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
