---
id: T98
title: "Deliver shed versions to on_shed on publish and release"
status: done
depends_on: [T95]
parallel_with: [T96, T97]
branch: ticket/t98-record-queue-on-shed
estimated_size: M
---

# T98: Deliver shed versions to `on_shed` on `publish` and `release`

## Context

`T93`–`T95` implemented publishing, holding, deferral, and releasing unsettled holds.
`crates/record-queue-py/specs/record-queue-py.allium` adds an optional per-queue `on_shed`
callback that normally receives each shed version after the queue change commits
(`OnShedDelivery`), together with `OnShedFailed` and non-`Exception` stop propagation. The
behaviour is in the Python layer, and the one native change is that `_native.end` returns
whether it ended the set. `T96` and `T97` may merge before or after this ticket; do not depend
on either (`held.pull`, `ack`, or `nack`). Follow `.scratch/tickets/CONVENTIONS.md`.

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

- Rust `record-queue` changes (the behaviour is in the Python layer; the one native change is
  that `_native.end` returns whether it ended the set).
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
  list `_shed` read before `_native.end(held_set, shed)` fills it, with only the release that
  ended the set delivering, tested with multiple unsettled deferred records so `T98` does not
  depend on `T96` or `T97`). Share one end-cache-deliver helper for `T99`.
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
  `DeliveryStoppedNoBlockError`, `ShedCallback`, `OnShedDelivery`, `OnShedReentrancy`, `tail`,
  `append`.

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
| `crates/record-queue-py/specs/record-queue-py.allium` | add `OnShedDelivery` and qualify `on_shed` comments |
| `crates/record-queue-py/src/queue.rs` | return `bool` from `_native.end` so only the ending release delivers |
| `crates/record-queue-py/python/record_queue/_native.pyi` | update `_native.end` return type to `bool` |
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

- `just check` passes with a clean worktree (no `record-queue` Rust files changed), and all
  Goal, hand-written, and model tests above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in `record-queue-py` (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T98-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

The first part records the work up to `99f04ae`, before `T94` merged. "Update after `T94`
merged", near the end, records what has changed since, and wins where the two differ.

- **Baseline:** `just check` at `9b5fb6f`, before any edit: "All checks passed and the
  worktree is unchanged."; "80 passed" in the Python tests.
- **Implementation summary:**
  - `_deliver` calls `on_shed` for each version, collects each `Exception`, and raises
    `OnShedFailed` at the end. Any other `BaseException` skips the later calls and propagates, with
    a note if an earlier call failed. `publish` and `release` both use it.
  - `release()` is the one helper that ends the set, stores the result and delivers. `T99` can call
    it from `__exit__`. In a scratch copy at `99f04ae`, an `__exit__` that calls `release()` and
    catches `OnShedFailed` gave the right outcome in 12 cases, which cover the seven rows of `T99`'s
    table, and for a set that had already ended.
  - The native `end(rows)` stores the result before delivery, as in `T97`. `held.ended` builds its
    `Ended` when it is first read, so a callback and a later caller read the same object.
  - No Rust file and no specification changed.
- **Team decisions, not the maintainer's:**
  - `RecordQueue(on_shed=x)` raises the built-in `TypeError` if `x` is neither `None` nor callable.
    The specification makes a wrong argument type a `TypeError`, but does not say when. Without the
    check, the mistake shows up at the first shed, after the queue change commits. The number of
    arguments is not checked.
  - If a stop refuses its note, as a frozen dataclass does, the stop still propagates without the
    note. The specification asks for both, and is silent when the note cannot be written.
  - `OnShedFailed` can be copied and pickled, with its failures and notes. Without that, a process
    pool that gets one breaks.
- **Obligation reconciliation (T98 `record-queue-py`):** 51 obligations, 35 covered, 16 uncovered,
  counted as in `T93` to `T97`, and recounted in the update. The kinds of reason are those that the ticket allows, "part needs" a
  later ticket and "no caller sees `opening`", which the maintainer accepted, and two that the team
  chose in `T97`: the storage cannot express a breach, and the guard repeats the selection of the
  only rule or surface that reaches it. `OnShedReentrancy`, `tail` and `append` have no planned
  obligation.

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `enum-comparable.CallResult` | Part needs `T99` (block-exit outcomes); `completes`, `raises_on_shed_failed` and `propagates_callback_stop` are tested |
| `invariant.Delivery.PublishOrHold` | The storage cannot express a breach: `publish` and `release` are separate calls with no stored `Delivery` object |
| `entity-fields.Delivery` | Part needs `T99` (`block` and `block_error`); the other fields are tested |
| `rule-failure.OnPublishStartsDelivery.1` and `.2` | No caller sees `opening` |
| `rule-success.OnCoreEndedStartsDelivery`, `rule-entity-creation.OnCoreEndedStartsDelivery.1` | Part needs `T99` (`block` and `block_error` from `exit_block`); release delivery is tested |
| `rule-failure.OnCoreEndedStartsDelivery.1` and `.2` | Guard repeats the selection in `ReleaseOpenHeldSet`, now the only rule that reaches it |
| `rule-failure.CallbackStepReturns.1`, `rule-failure.CallbackStepRaisesError.1`, `rule-failure.CallbackStepRaisesStop.1` | Guard repeats the selection in `ShedCallback`, the only surface that reaches it |
| `rule-failure.DeliveryClean.2`, `rule-failure.DeliveryFailedNoBlockError.2`, `rule-failure.DeliveryStoppedNoBlockError.1` | Part needs `T99` (a `with`-block exception or stop) |
| `surface-actor.ShedCallback` | Surface names no actor |

  Obligations that `T93` to `T97` left for this ticket, outside the counts above:

| Obligation | Now |
| --- | --- |
| `rule-failure.OnPublishWithoutCallback.3` | Covered by `test_on_shed::test_publish_delivers_on_the_three_shedding_routes_only` and `test_model::test_every_delivery_rule_fires` |
| `rule-entity-creation.OpenQueue.1` | Covered by `test_on_shed::test_a_falsy_on_shed_is_called`, `test_publish::test_publish_and_inspect_example`, and `test_model::test_any_sequence_follows_the_rules` |
| `surface-provides.PyQueueCreation` | Covered by `test_on_shed::test_on_shed_example`, `test_publish::test_publish_and_inspect_example`, and `test_model::test_any_sequence_follows_the_rules` |
| `entity-fields.PyQueue` | Covered by `test_on_shed::test_on_shed_example` and `test_model::test_any_sequence_follows_the_rules` |
| `rule-failure.OnCoreEndedWithoutCallback.3` | Covered by `test_on_shed::test_on_shed_example`, `test_on_shed::test_release_commits_and_caches_ended_before_first_on_shed_call`, and `test_model::test_every_delivery_rule_fires` |

- **Verification output:** at `99f04ae`.

| Command | Exit | Result |
| --- | --- | --- |
| `just check-specs` | 0 | "all waivers and config references verified" |
| `just test` | 0 | "47 tests run: 47 passed, 0 skipped", and the doc tests passed |
| `just public-api` | 0 | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just py-lint` | 0 | "13 files already formatted" |
| `just py-typecheck` | 0 | "All checks passed!" |
| `just py-test` | 0 | "94 passed" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.28%, floor 90% |

- **Review record:**
  - The maintainer ruled on 2026-12-31 that the seven tickets run in order as stacked pull
    requests, which replaces the pickup rule in §11. The maintainer also ruled that each ticket
    gets three adversarial rounds by both reviewers, which replaces the single checkpoint and the
    two-round limit in §14, and that the reviewers are Codex plus whichever of Neon and Opus did
    not build. The same day the maintainer accepted "part needs" a named later ticket and "no
    caller sees `opening`" as reasons for an uncovered obligation, and ruled that a Python rank is
    a real `int`.
  - Builder: Antigravity CLI with Gemini Neon (xhigh). Reviewers: Codex CLI with Sol
    (`gpt-6.2-sol`, high), and Claude Code with Claude Opus 5.6 (high). Triage: a separate Claude
    Opus 5.6 session that neither wrote nor reviewed the change. It also made the commits, because
    the builder's sandbox cannot.
  - Round 1, correctness, at `06a4612` (`ai_tmp/review/T98-1/verdicts.md`): 7 findings: 3 valid, 2
    partly valid, 2 rejected. Valid: a stop that refuses a note was replaced by another error, which
    Sol rated high, Opus low and triage medium; `OnShedFailed` could not be copied or unpickled; and
    one wrong citation in the obligation table. Partly valid, with no change to the code: the order
    of a mixed release, which is `T99`'s test, and the untested message, which the pickle test now
    compares with the original's. Rejected, with both reviewers agreeing: counting
    `rule-success.OnCoreEndedStartsDelivery` as covered, and breaking a reference cycle that the
    collector frees. Fixed in `e92d9ca`.
  - Round 2, architecture and simplicity, at `e92d9ca` (`ai_tmp/review/T98-2/verdicts.md`): 9
    proposals: 6 accepted, 1 included in another, 2 rejected. Accepted: a shorter Python model, whose
    callback runs the model's own check; short names in its trace; one table for the stops in
    `release`; a shorter return type; and the cut of a test that the model repeats. Rejected, with
    both reviewers agreeing: a stop note built from `OnShedFailed`, which can lose the stop, and a
    second form of the shorter trace. Applied in `31a5c6e`.
  - Round 3, every line justifies its existence, at `31a5c6e` (`ai_tmp/review/T98-3/verdicts.md`):
    ledgers of 137 rows (Sol) and 114 rows (Opus), each covering all 7 files. 7 findings, all low
    and all valid: a test that failed when run twice in one process, a check that proved nothing, an
    untested part of the pickle fix, unclear wording in a docstring and in the changelog, a misplaced
    comment, and test arguments that nothing read. Triage settled one difference: Sol wanted
    `release()` to build `Ended` before the first callback. It does not, because no public read can
    show a difference. Applied in `99f04ae`.
- **Update after `T94` merged,** approved by the maintainer on 2026-12-31, with one review round:
  - `ab642a4` merges `T97` at `0531e3d`. The guarantees of `T94` to `T97` are kept: their tests came
    with the merge and pass.
  - **Ruling by the maintainer, 2026-12-31: "Yes, keep it simple."** If `publish` or `release` is
    interrupted by an exception, `on_shed` may not be called for a version. No code is added for
    that, and nothing promises "exactly once" or "at least once". The specification says so in
    `OnShedDelivery` (`a3d4618`). Before the ruling, three designs were tried in a scratch copy, and
    each one changed something that a caller sees.
  - Only the release that ended the set delivers. Before, code that ran during a release, such as a
    finalizer, could make `on_shed` get the versions twice or not at all, with no exception. The
    native `end` now returns whether that call ended the set, which is this ticket's one Rust change
    (`1d010ab`).
  - New tests: nothing skipped by a stop is delivered later; `publish` and `release` in an `except`
    block; two queues, each with its own `on_shed` (`f78f465`); a finalizer that releases its own
    set (`a3d4618`, extended in `1d010ab`); and `ended` read at each step of a release (`1d010ab`).
    Each one fails on the fault it is for, planted in a scratch copy.
  - Two rows left the table of uncovered obligations, because "the storage cannot express a breach"
    was wrong for them. `transition-rejected.Delivery.status` is covered by
    `test_on_shed::test_after_a_stop_later_calls_do_not_deliver_the_skipped_versions`, and
    `invariant.Delivery.PublishDeliveryHasNoBlock` by
    `test_on_shed::test_failing_on_shed_inside_except_sets_no_cause_and_adds_no_note`.
  - Review at `a3d4618` (`ai_tmp/review/T98-carry/verdicts.md`) by Sol, Opus and Copilot CLI: 8
    findings, 1 medium and 7 low: 7 valid, 1 partly valid. Copilot had none. Valid: two ways for a
    release to miss every version, which the one rule above fixes; a repeat of an interrupted release
    could deliver, which the docstring denied; three unclear or overstated sentences; and these
    notes, which were out of date. Partly valid: of two wrong orders in `release` that no test
    noticed, one is now caught if a repeat would deliver again. The other only frees memory later,
    which nothing promises. Fixed in `1d010ab`.
    Sol, who found the medium one, checked its fix there and found nothing more.
  - `just check` at `1d010ab`, with only these notes changed: exit 0, "All checks passed and the
    worktree is unchanged."; 47 Rust tests and 153 Python tests passed; line coverage 98.22%, floor
    90%. The commit after it changes only this ticket.
- **Open points:**
  - `T99` has to reconcile the reasons for `PublishOrHold` and the three `CallbackStep` rows, which
    the study of the series found weak or wrong.
  - `T99` must test one release that sheds a superseded, then a nacked, then a superseded version,
    with callbacks that return. That order catches both wrong groupings. Its example has it.
  - `T99` adds a note to a block's own stop. That stop can refuse the note too.
  - After a failed delivery, a reference cycle through the traceback keeps the shed payloads until
    the collector runs.
  - If an earlier error has a `__notes__` that cannot be read, building `OnShedFailed` raises that
    failure instead. The ticket rules out a `try` there.
  - A free-threaded build and Python versions other than 3.14 were not tried.
  - `T99` must reconcile the Python rows above that need it.
