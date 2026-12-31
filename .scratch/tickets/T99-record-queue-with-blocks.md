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

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

seen: list[rq.Shed[str]] = []
q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
q.publish("a", rank=1, payload="a1")
q.publish("b", rank=1, payload="b1")

try:
    with q.pull(limit=2) as held:
        first, second = list(held)
        first.nack(note="bad")
        q.publish("b", rank=2, payload="b2")  # deferred behind unsettled b@1
        raise ValueError("boom")
except ValueError:
    pass

assert seen == [
    rq.Shed("a", 1, "a1", rq.ShedReason.NACKED, "bad"),
    rq.Shed("b", 1, "b1", rq.ShedReason.SUPERSEDED, None),
]
assert held.ended == rq.Ended(dead_letters=(seen[0],), superseded=(seen[1],))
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
- Already-ended hold (released inside the block, or an empty pull): do not call `_native.end`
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

### Full-spec closure (`ExceptionHierarchy` and cross-lane integration)

- Verify the full 10-class exception tree (`ExceptionHierarchy`): `RecordQueueError(Exception)`,
  `Refusal(RecordQueueError)` with subclasses `RankOutOfRange`, `EqualRank`, `AlreadyHeld`,
  `HeldSetEnded`, `RecordNotHeld`, `MarkConflict`, `HeldSetOpen` (none having built-in
  parents beyond `Exception`), `OnShedFailed(RecordQueueError)` (neither `Refusal` nor
  `ExceptionGroup`), and `UnicodeEncodeError` outside `RecordQueueError`.
- Test one release that sheds **both** `NACKED` dead letters and `SUPERSEDED` unsettled
  versions, confirming `on_shed` receives all of them in core `(position, key)` order while
  `held.ended` partitions them into `dead_letters` and `superseded`.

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

- Every row of the seven-row outcome table above, checking exact exception type,
  `__cause__`, `__context__`, `__notes__` presence and absence (no note when `failed` is
  empty), skipped waiting tail on callback stop, and `held.ended` completeness.
- Hold already released inside `with`: clean exit, `Exception`, and `BaseException`, none
  re-invoking `_native.end` or `on_shed`.
- Empty pull inside `with`: clean exit and error exit.
- One release shedding both `NACKED` dead letters and `SUPERSEDED` versions delivers all of
  them to `on_shed` in core `(position, key)` order while `held.ended` partitions them.
- Full 10-class `ExceptionHierarchy` MRO check (no built-in parents beyond `Exception`,
  `OnShedFailed` neither `Refusal` nor `ExceptionGroup`, `UnicodeEncodeError` outside
  `RecordQueueError`).
- Completed Hypothesis stateful model covering `with`-block exits (`returned`,
  `raised_error`, `raised_stop`), failing under the fixed seed unless all seven `CallResult`
  outcomes and already-ended `with` exits are reached.

## Working from the specifications

Use `allium` to read `crates/record-queue-py/specs/record-queue-py.allium`, `propagate` with
`just plan-spec record-queue-py` reconciling the **entire** Python specification
(`0 uncovered`), and `weed` at the end. Stop and ask the maintainer if a spec looks wrong or
silent. Put Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSet.__enter__`, `HeldSet.__exit__`, block-error delivery outcomes |
| `crates/record-queue-py/tests/*.py` | pytest matrix, Goal example, mixed-shed, `ExceptionHierarchy`, and Hypothesis model tests |
| `CHANGELOG.md` | record T99 additions under `record-queue-py` |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `HeldSet.__enter__`, `HeldSet.__exit__`, and the four block-error delivery
   outcomes in `crates/record-queue-py/python/record_queue/`.
3. Add tests covering every row of the outcome matrix, already-released and empty-pull
   `with` blocks, mixed dead-letter + superseded delivery, full `ExceptionHierarchy`, the
   Goal example, and the completed Hypothesis stateful model.
4. Reconcile **every** obligation in `just plan-spec record-queue-py` (`propagate`), run
   `weed`, and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree (and no Rust files changed).
- Hand-back notes record `N obligations, M covered, 0 uncovered` for the **entire**
  `record-queue-py` specification.
- Passing tests for the Goal example, all seven `CallResult` rows, already-released and
  empty-pull `with` blocks, mixed dead-letter and superseded `on_shed` ordering, the full
  10-class `ExceptionHierarchy`, and the Hypothesis stateful model reaching every outcome.

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T99-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T99-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T99-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T99-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T99-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T99-1/findings-breakage.md \
  2> ai_tmp/review/T99-1/log-breakage.txt
```

Sol takes `conformance`; Neon takes `breakage`. An empty findings file is a failed review,
not a clean one; a reviewer that fails leaves its reason in its `log-*.txt` file.

## Verification

- `just py-lint && just py-typecheck && just py-test`
- `just check`

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (full `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
