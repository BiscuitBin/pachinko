---
id: T99
title: "Manage holds with Python with blocks and complete block-error delivery"
status: done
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
- Already-ended hold (released inside the block, or an empty pull): end no set and do not call
  `on_shed`; exit cleanly on `returned` (`ExitWithBlockAlreadyEndedClean`) or let Python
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
  ending a set again or re-invoking `on_shed`.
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

The first part records the work up to `aceb911`, before `T94` merged. "Update after `T94` merged",
near the end, records what has changed since, and wins where the two differ. The obligation counts
and table are already the new ones.

Quoted outputs in the first part are from commit `abbf88f`, the last change to code, tests and docs,
unless a line names another commit. The commit after it changes only this ticket.

- **Baseline:** `just check` at `f5a5fb2`, before any edit: "All checks passed and the worktree is
  unchanged."; "94 passed" in the Python tests.
- **Implementation summary:**
  - `HeldSet.__enter__` returns the set. `HeldSet.__exit__` ends it through the same private `_end`
    as `release()`, so an ended set is never ended again and `on_shed` is not called again.
  - If the block raised an `Exception`, `OnShedFailed` is raised from it. If it raised a stop, that
    stop comes out with a note. Python itself chains a callback's stop over the block's error.
  - Under a block's stop, `_deliver` only counts the failures and builds no `OnShedFailed`.
  - `_deliver` and `__exit__` each drop one local on the way out. This breaks two reference cycles
    that kept shed payloads alive until the collector ran. The first is an open point of `T98`, now
    closed.
  - No Rust file and no specification changed.
- **Team decisions, not the maintainer's:**
  - A callback error can be impossible to format, for example a `SyntaxError` with a line number of
    5,000 digits. Building `OnShedFailed` then fails, and at first that failure replaced a block's
    own stop. `DeliveryFailedUnderBlockStop` asks for the stop, so this row counts and does not
    format. `T98`'s formatter is unchanged.
  - `__exit__` tests `issubclass(type(exc), Exception)`, where this ticket says
    `isinstance(exc, Exception)`. `isinstance` can run the exception's own `__class__` property,
    and if that raises, the set never ends. `ExitWithBlockOpen` ends it whatever the block raised.
    The two tests agree for every ordinary exception. No real exception class was found that does
    this. Since `e1c1319` a test covers the line, with a stop whose `__class__` is another type.
  - A stop that refuses its note still comes out, without the note, as in `T98`. Only an `Exception`
    from adding the note is suppressed. Suppressing more would also hide a real Ctrl-C.
- **Obligation reconciliation (full `record-queue-py`):** 208 obligations, 164 covered, 44
  uncovered, from `just plan-spec record-queue-py` and the notes of `T93` to `T98`, recounted in the
  update. None waits for a later ticket. This ticket's constructs: 30 obligations, 28 covered, 2
  uncovered.
  - The ticket allows two kinds of reason: the guard restates an invariant, and the surface names no
    actor. The maintainer accepted two more: "no caller sees `opening`", and, for 5 rows here, the
    guard repeats the selection of the only rules that reach it (see "Rulings for the series").
  - `ContainerInspection`, `OnShedReentrancy`, `PythonTypeNames`, `ExceptionHierarchy`,
    `CallResultMapping`, `HeldSetInspection`, `HeldSetAfterFailure`, `NoCopies`, `OnShedDelivery`
    and the black boxes have no planned obligation. Tests cover what they promise.
  - The generated runs reach no `with` exit whose callback fails or stops. The explicit traces reach
    every row.
  - `weed` on `record-queue-py`, done by reading, without running the skill: two divergences are
    left, and both need a very odd exception. A stop can refuse its note, and an error that cannot
    be formatted can replace `OnShedFailed`. Both are left as they are (see "Rulings for the
    series").

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `when-presence.PyQueue.inner`, `transition-rejected.PyQueue.status`, `transition-terminal.PyQueue.status`, `invariant.PyQueue.OpeningHasNoHolds`, `rule-failure.OpenQueue.1`, `rule-failure.BindCoreQueue.1`, `rule-failure.BindCoreQueue.2`, `rule-failure.PyContains.1`, `rule-failure.PyPublish.1`, `rule-failure.RefusePublishBrokenKey.1`, `rule-failure.RefusePublishRankOutOfRange.1`, `rule-failure.OnPublishWithoutCallback.1`, `rule-failure.OnPublishWithoutCallback.2`, `rule-failure.OnPublishStartsDelivery.1`, `rule-failure.OnPublishStartsDelivery.2`, `rule-failure.PyPull.1`, `rule-failure.WrapOpenedHeldSet.1`, `rule-failure.WrapOpenedHeldSet.2`, `rule-failure.WrapEmptyPull.1`, `rule-failure.WrapEmptyPull.2` | No caller sees `opening` |
| `rule-failure.EmptyPullAnswer.2` | Guard repeats the selection in `WrapEmptyPull`: only it creates an ended set with no core set |
| `rule-failure.PyPullMore.2`, `rule-failure.PyAck.2`, `rule-failure.PyNack.2`, `rule-failure.ReleaseOpenHeldSet.2`, `rule-failure.ExitWithBlockOpen.2` | Guard restates `OpenHasCoreHeldSet` |
| `rule-failure.PyPullMore.3`, `rule-failure.PyAck.3`, `rule-failure.PyNack.3`, `rule-failure.ReleaseOpenHeldSet.3`, `rule-failure.ExitWithBlockOpen.3` | Guard restates `OpeningHasNoHolds` |
| `rule-failure.OnPullMoreBatch.1` | Guard repeats the selection in `PyPullMore`, the only rule that reaches it |
| `rule-failure.OnCoreMarked.1` | Guard restates `OnePyHeldSetPerCore` |
| `rule-failure.OnCoreMarked.2`, `rule-failure.OnCoreMarked.3` | Guard restates `core/Marked`, which only a held record reaches |
| `rule-failure.OnCoreMarked.4` | Guard restates `OpenRecordsMatchCore` |
| `rule-failure.OnCoreEndedWithoutCallback.1`, `rule-failure.OnCoreEndedWithoutCallback.2`, `rule-failure.OnCoreEndedStartsDelivery.1` | Guard repeats the selection in `ReleaseOpenHeldSet` and `ExitWithBlockOpen`, the only rules that reach it |
| `surface-actor.PyQueueCreation`, `surface-actor.PyQueueAccess`, `surface-actor.PyHeldSetAccess`, `surface-actor.HeldRecordAccess`, `surface-actor.ShedCallback` | Surface names no actor |

  Nine rows left that table in the update, because their reasons were wrong or weak, or because
  `T98` made the guard a real one (the last row). Tests now fail on the faults they were thought to
  rule out:

| Obligation | Covered by |
| --- | --- |
| `invariant.PyHeldSet.CoreQueueMatches` | `test_pull::test_a_further_pull_takes_from_its_own_queue`, `test_mark::test_a_mark_reaches_its_own_queue`, `test_release::test_a_release_ends_only_the_hold_of_its_own_queue`, `test_on_shed::test_two_open_queues_call_only_their_own_on_shed` |
| `entity-optional.PyHeldSet.inner` | `test_release::test_an_empty_pull_is_already_ended`, `test_pull::test_an_empty_pull_does_not_return_a_held_set_opened_during_it` |
| `transition-rejected.Delivery.status`, `rule-failure.CallbackStepReturns.1`, `rule-failure.CallbackStepRaisesError.1`, `rule-failure.CallbackStepRaisesStop.1` | `test_on_shed::test_release_stop_skips_the_rest`, `test_on_shed::test_after_a_stop_later_calls_do_not_deliver_the_skipped_versions`, `test_model::test_every_delivery_rule_fires` |
| `invariant.Delivery.PublishOrHold` | `test_on_shed::test_publish_delivers_on_the_three_shedding_routes_only`, `test_model::test_every_delivery_rule_fires` |
| `invariant.Delivery.PublishDeliveryHasNoBlock` | `test_on_shed::test_failing_on_shed_inside_except_sets_no_cause_and_adds_no_note` |
| `rule-failure.OnCoreEndedStartsDelivery.2` | `test_on_shed::test_a_finalizer_that_releases_its_own_set_delivers_each_shed_once`, `test_on_shed::test_reading_or_releasing_during_a_release_delivers_each_shed_once` |

  Obligations that `T94` to `T98` left for this ticket, all covered now and all in the counts above:

| Obligation | Covered by |
| --- | --- |
| `entity-fields.PyHeldSet` | `test_release::test_release_example`, `test_model::test_every_with_block_rule_fires` |
| `entity-fields.Delivery` | `test_model::test_every_delivery_rule_fires`, `test_model::test_every_with_block_rule_fires` |
| `enum-comparable.CallResult` | `test_model::test_every_with_block_rule_fires`, `test_with::test_outcome_matrix_all_callbacks_return` |
| `surface-provides.PyHeldSetAccess` | `test_pull::test_pull_more_example`, `test_mark::test_ack_and_nack_example`, `test_release::test_release_example`, `test_with::test_with_block_example`, `test_model::test_every_with_block_rule_fires` |
| `rule-success.WrapOpenedHeldSet` | `test_pull::test_pull_and_defer_example`, `test_release::test_release_example`, `test_model::test_every_with_block_rule_fires` |
| `rule-entity-creation.WrapOpenedHeldSet.1` | `test_pull::test_pull_and_defer_example`, `test_release::test_release_example`, `test_model::test_every_with_block_rule_fires` |
| `rule-success.WrapEmptyPull` | `test_release::test_an_empty_pull_is_already_ended`, `test_with::test_already_ended_hold_exits_without_ending_again` |
| `rule-entity-creation.WrapEmptyPull.1` | `test_release::test_an_empty_pull_is_already_ended`, `test_with::test_already_ended_hold_exits_without_ending_again` |
| `rule-success.ReleaseOpenHeldSet` | `test_release::test_release_example`, `test_model::test_every_delivery_rule_fires` |
| `rule-success.OnCoreEndedWithoutCallback` | `test_release::test_release_example`, `test_with::test_open_hold_exits_without_delivery`, `test_model::test_every_with_block_rule_fires` |
| `rule-success.OnCoreEndedStartsDelivery` | `test_on_shed::test_on_shed_example`, `test_with::test_with_block_example`, `test_model::test_every_with_block_rule_fires` |
| `rule-entity-creation.OnCoreEndedStartsDelivery.1` | `test_on_shed::test_release_commits_and_caches_ended_before_first_on_shed_call`, `test_model::test_every_with_block_rule_fires` |
| `rule-failure.DeliveryClean.2` | `test_with::test_outcome_matrix_all_callbacks_return`, `test_model::test_every_with_block_rule_fires` |
| `rule-failure.DeliveryFailedNoBlockError.2` | `test_with::test_outcome_matrix_callback_errors_without_block_stop`, `test_with::test_outcome_matrix_callback_errors_under_block_stop`, `test_model::test_every_with_block_rule_fires` |
| `rule-failure.DeliveryStoppedNoBlockError.1` | `test_with::test_outcome_matrix_callback_stop_skips_tail`, `test_model::test_every_with_block_rule_fires` |

- **Verification output:** at `abbf88f`.

| Command | Exit | Result |
| --- | --- | --- |
| `just py-lint` | 0 | "All checks passed!", "15 files already formatted" |
| `just py-typecheck` | 0 | "All checks passed!" |
| `just py-test` | 0 | "151 passed" |
| `just check-specs`, in the gate | 0 | "all waivers and config references verified" |
| `just test`, in the gate | 0 | "47 tests run: 47 passed, 0 skipped" |
| `just public-api`, in the gate | 0 | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.28%, floor 90% |

- **Review record:**
  - The maintainer ruled on 2026-12-31 that the seven tickets run in order as stacked pull requests,
    which replaces the pickup rule in §11. The maintainer also ruled that each ticket gets three
    adversarial rounds by both reviewers, which replaces the single checkpoint and the two-round
    limit in §14, and that the reviewers are Codex plus whichever of Neon and Opus did not build.
    The same day the maintainer accepted "part needs" a named later ticket and "no caller sees
    `opening`" as reasons for an uncovered obligation, and ruled that a Python rank is a real `int`.
  - Builder: Antigravity CLI with Gemini Neon (xhigh). Reviewers: Codex CLI with Sol (`gpt-6.2-sol`,
    high), and Claude Code with Claude Opus 5.6 (high). Triage: a separate Claude Opus 5.6 session
    that neither wrote nor reviewed the change. It also made the commits, because the builder's
    sandbox cannot.
  - The reviewers also wrote code. Opus wrote `_end` and the `wrap` argument, so only Sol reviewed
    them independently. Both reviewers wrote the test patches of rounds 2 and 3. The builder read
    each patch and applied it. The one-line fix in `abbf88f` was proposed by Sol, and the triage
    session alone checked the commit.
  - Round 1, correctness, at `3435c87` (`ai_tmp/review/T99-1/verdicts.md`): 7 findings: 4 valid, 2
    partly valid, 1 rejected. Valid: a callback that re-raises the block's own exception left a
    payload cycle, rated high; the model had no release inside a block; the count in a note was
    tested only with 2; and no test had `OnShedFailed` as the block's own exception. Partly valid:
    gaps in the checks of types, earlier notes and causes, and four obligations that are covered
    after all. Rejected: suppressing every exception while a note is added, because that hides a
    real Ctrl-C. Fixed in `a0db09a`, and both reviewers confirmed the high one.
  - Round 2, architecture and simplicity, at `a0db09a` (`ai_tmp/review/T99-2/verdicts.md`): 6
    proposals: 5 accepted, 1 rejected. Accepted: one path through the model's `with` exit; the
    outcomes as one table; one payload lifetime test; shared test helpers in `tests/shed_cases.py`;
    and an exact type check in the test of a real failed release. Rejected: `object` as the type of
    the two arguments that `__exit__` ignores. One function for all seven outcomes was built and was
    longer. Applied in `c315f4a`.
  - Round 3, every line justifies its existence, at `c315f4a` (`ai_tmp/review/T99-3/verdicts.md`):
    two ledgers, each covering all 8 files. 17 points: 14 accepted, 3 rejected. Accepted: the
    block's stop that a formatting failure replaced, two test gaps, and 11 cuts or clearer wordings.
    Rejected, because a mutation then passed: comparing only direct base classes, and dropping one
    earlier cause and two rows of the lifetime test. Applied in `044c859`. Both reviewers then
    checked that commit, confirmed the fix, and Sol found two regressions in it. Accepted: a stop
    whose `__class__` cannot be read left the hold open. Rejected: a finalizer on a queue that the
    caller dropped can run before the note is added. Fixed in `abbf88f`, which the triage session
    checked.
- **Update after `T94` merged,** approved by the maintainer on 2026-12-31, with one review round:
  - `f11895d` merges `T98` at `5f0f9c4`, and `4b0e520` merges it again at `801b167`, which adds one
    Rust change from `T97`. `_end` now has `T98`'s release steps, in the same order, so a `with`
    exit keeps the guarantees of `T94` to `T98`. Their tests came with the merge and pass.
  - The specification now says that an interrupted `with` exit has the limits of an interrupted
    `release`: the set is either open and unchanged, or ended, and `on_shed` may not be called
    (`60bb0ed`). The maintainer wants no code for such cases, and none was added.
  - The tests of `release` in `test_release.py` and `test_on_shed.py` now also run `with` exits, for
    a block that returns, raises or stops (`d954df4`). `tests/shed_cases.py` moved into
    `tests/helpers.py`.
  - Review at `60bb0ed` (`ai_tmp/review/T99-carry/verdicts.md`) by Sol, Opus and Copilot CLI: no
    fault in the code; 7 findings, 1 medium and 6 low: 6 valid, 1 partly valid. Copilot had none,
    and did not read the tests. Valid: two faults that no test noticed, a repeated release that
    delivers again (medium) and an exit that hides an interruption; five new tests that repeated
    older ones; two sentences that promised too much; one covered row counted as uncovered; and
    these notes. Partly valid: no test notices if `_end` clears the queue before the rows and
    records. That only frees memory later, which nothing promises. Fixed in `d954df4`. Opus wrote
    the shared tests, and Sol checked the fix of the medium finding.
  - Last check of the series, at `d954df4`, by the triage session. The study's faults were planted
    again, rewritten where the code had changed. The tests now catch all 12 that had passed unseen.
    Three Python faults pass because they no longer do anything: they change when a set lets go of
    its queue, and only the native queue now decides whether a set is open. Of 9 Rust faults, one of
    them new, Python tests catch 8 and Rust tests catch all 9. The study's scripts give the expected
    results, among them 3.8 million random steps against a separate model and 1.4 million with
    several queues. A `RecursionError` in `publish` can still lose one version, as ruled.
  - `just check` at `d954df4`, with only these notes changed: exit 0, "All checks passed and the
    worktree is unchanged."; 47 Rust tests and 228 Python tests passed; line coverage 98.22%, floor
    90%. The commit after it changes only this ticket.
- **Rulings for the series, `T93` to `T99`,** by the maintainer on 2026-12-31:
  - "The guard repeats the selection of the only rules that reach it" is a valid reason for an
    uncovered obligation: "Accept it". This covers the Rust rows and the five Python rows above.
  - So is a fault that Rust's types make impossible to write: "Yes, record it". This covers Rust
    only: the rank rows, and the row on record status, where the specification allows every change
    between the two states.
  - A corner that ordinary code cannot meet gets no code and no docs. Under that rule, a callback
    error that cannot be formatted can still replace `OnShedFailed` in the two rows that raise it,
    and the specification stays as it is. There was no separate ruling on this case.
- **Pull request review:** Copilot left three comments on pull request 147 at `9457963`.
  - Valid: under a block's stop, `_deliver` kept every callback error until delivery ended. It now
    only counts them, which frees sooner what a failed callback held (`69ef41e`). Results are the
    same.
  - Valid: no test covered the line in `__exit__` that tells a stop by its real type. One more case
    in `test_with::test_outcome_matrix_callback_errors_under_block_stop` covers it (`e1c1319`).
  - Valid: these notes used a reason without a recorded approval, and left the formatting question
    open. The rulings above settle both.
  - Sol checked the first change and argued for keeping the line in `__exit__`. `just check` at
    `e1c1319`: exit 0, "All checks passed and the worktree is unchanged."; 230 Python tests passed.
    The commit after it changes only this ticket.
- **Open points of the series, `T93` to `T99`:**
  - A `HeldSet(...)` built by hand is unsupported and has no guard.
  - A `RecordQueue` can lose the `on_shed` call for a version, and `publish` the version itself, if
    an exception such as `RecursionError` interrupts the call (`T98`, as the maintainer ruled).
  - A record kept after a release still keeps the marked keys of its whole set, with no payload and
    no note (`T97`).
  - The finalizer and lifetime tests rely on how CPython frees objects. This ticket was run only on
    Python 3.14; `T97`'s release, mark and pull tests also passed on 3.15.0. A free-threaded build
    was not tried.
  - `just coverage` does not count what `pytest` runs, so some Rust bridge tests repeat Python ones
    (`T93`).
  - Every pull scans the whole queue, so taking all records one at a time is quadratic (`T96`).
  - The fix of the Rust model for a 32-bit target was not run on one (`T96`).
  - The `_` arms for unknown core variants are untested, because no such variant exists (`T93`).
  - Several tests in `test_model.py` compare their steps and rules in the same way. One helper would
    shorten them.
