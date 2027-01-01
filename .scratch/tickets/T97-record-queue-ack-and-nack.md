---
id: T97
title: "Mark held records (ack and nack) and complete six-way hold-end reconciliation"
status: done
depends_on: [T96]
parallel_with: [T98]
branch: ticket/t97-record-queue-ack-and-nack
estimated_size: M
---

# T97: Mark held records (`ack` and `nack`) and complete six-way hold-end reconciliation

## Context

`T93`–`T96` implemented creation, publishing, pulling, pulling more, deferral, and ending
unsettled holds. `crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` define marking held records with
`ack` and `nack` (with an optional opaque note) and the full six-way reconciliation on hold
end (decision 0020). This ticket closes `crates/record-queue/specs/record-queue.allium` and
may run in parallel with `T98` (both edit Python files under
`crates/record-queue-py/python/record_queue/`; rebase per
`.scratch/tickets/CONVENTIONS.md` §11 before pushing). Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement `ack` and `nack` in Rust and Python (including `HeldRecord.ack()` and
`HeldRecord.nack()`), complete all six hold-end fates, and reconcile every obligation in
`crates/record-queue/specs/record-queue.allium`.

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
q.publish("a", rank=1, payload="a1")
q.publish("b", rank=1, payload="b1")
q.publish("c", rank=1, payload="c1")

held = q.pull(limit=2)
rec_a, rec_b = list(held)
q.publish("a", rank=2, payload="a2")  # deferred at arrival 3
rec_a.ack()
rec_b.nack(note="bad")
held.nack("b", note="ignored")  # first note stands
assert rec_a.mark is rq.Mark.ACKED and rec_b.mark is rq.Mark.NACKED

ended = held.release()
assert ended == rq.Ended(
    dead_letters=(rq.Shed("b", 1, "b1", rq.ShedReason.NACKED, "bad"),),
    superseded=(),
)
assert rec_b.mark is rq.Mark.NACKED  # retained after release
# Next pull yields c@1 (arrival 2) before deferred a@2 (arrival 3)
assert [(r.key, r.rank) for r in q.pull()] == [("c", 1), ("a", 2)]
```

## Non-goals

- `on_shed` delivery (`T98`) or `with` blocks (`T99`).

## Design decisions and constraints

### Rust core (`crates/record-queue`)

- Add `Mark::Acked`, `Mark::Nacked`, `ShedReason::Nacked`, `Refusal::RecordNotHeld`,
  `Refusal::MarkConflict`, `ack(&mut self, held_set: &HeldSet, key: &str) -> Result<(), Refusal>`,
  and `nack(&mut self, held_set: &HeldSet, key: &str, note: Option<N>) -> Result<(), Refusal>`.
  Store `nack_note: Option<N>` on held records and remove `PhantomData<N>`.
- Check `WrongQueue` (`!Arc::ptr_eq`) before `HeldSetEnded`, then `RecordNotHeld` or
  `MarkConflict`. A repeated `nack` keeps the first note, **also when it was `None`**.
- Complete all six `Freed` endings in `end()` (in `(position, key)` order):

| Mark | Newer waits? | Rule | Held version | Remaining in queue |
| --- | --- | --- | --- | --- |
| `unsettled` | No | `RequeueUnsettledRecord` | Returns to `queued` | Same record, original `position` |
| `unsettled` | Yes | `SupersedeUnsettledHeldVersion` | Shed `superseded` (`note: None`) | Newer `queued` at old `position` |
| `acked` | No | `ConsumeAckedRecord` | Consumed | Removed |
| `acked` | Yes | `ConsumeAckedVersionQueueDeferred` | Consumed | Newer `queued` at `deferred_position` |
| `nacked` | No | `DeadLetterNackedRecord` | Shed `nacked` (`note: nack_note`) | Removed |
| `nacked` | Yes | `DeadLetterNackedVersionQueueDeferred` | Shed `nacked` (`note: nack_note`) | Newer `queued` at `deferred_position` |

- Add `notes(&self)` yielding each stored `N` value inside `RecordQueue` exactly once,
  whatever the internal storage layout. Document it in Rust doc comments as a Python
  GC-traversal helper outside any specification surface.

### Python layer (`crates/record-queue-py`)

- Expose `_NativeQueue.ack(key)` and `_NativeQueue.nack(key, note)` (no handle argument;
  ask the core for `open_held_set()`, raising `RuntimeError` if `None`), extend
  `_NativeQueue.end()`'s flat shed list with the `"nacked"` reason tag, walk `notes()`
  inside `_NativeQueue::__traverse__` without cloning, and add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add `Mark.ACKED`, `Mark.NACKED`, `ShedReason.NACKED`, `RecordNotHeld(Refusal)`, and
  `MarkConflict(Refusal)` (no built-in parents beyond `Exception`).
- Add `HeldSet.ack(key: str) -> None`, `HeldSet.nack(key: str, *, note: object = None) -> None`,
  `HeldRecord.ack() -> None`, and `HeldRecord.nack(*, note: object = None) -> None`.
- Python refusal order for `ack` and `nack`: check non-`str` (`TypeError`), then ended hold
  (including empty pulls and lone-surrogate keys on an ended hold -> `HeldSetEnded`), then
  lone-surrogate `str` while open (`RecordNotHeld`), then delegate to `_native`
  (`RecordNotHeld` or `MarkConflict`).
- `OnCoreMarked` updates that key's single canonical `HeldRecord.mark` in place while open;
  after release, retained `HeldRecord`s keep their final `.mark` and `.ack()`/`.nack()`
  raise `HeldSetEnded`.

## Specification constructs

- **`record-queue`:** `Record.nack_note`, `Record.OnlyNackedHasNackNote`, `AckMarksRecord`,
  `AckRepeats`, `RefuseAckEnded`, `RefuseAckWrongQueue` (from `T95`), `RefuseAckNotHeld`,
  `RefuseAckMarkConflict`, `NackMarksRecord`, `NackRepeats`, `RefuseNackEnded`,
  `RefuseNackWrongQueue` (from `T95`), `RefuseNackNotHeld`, `RefuseNackMarkConflict`,
  `ConsumeAckedRecord`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedRecord`,
  `DeadLetterNackedVersionQueueDeferred`, `EveryShedVersionReturned`.
- **`record-queue-py`:** `PyAck`, `RefuseAckEnded`, `RefuseAckBrokenKey`, `PyNack`,
  `RefuseNackEnded`, `RefuseNackBrokenKey`, `OnCoreMarked`, `PyRecordAck`, `PyRecordNack`.

### Hand-written tests (`docs/reference/testing.md`)

- Competing refusal pairs in Rust (`WrongQueue` > `HeldSetEnded`; `HeldSetEnded` >
  `RecordNotHeld` or `MarkConflict`, using matching generations, foreign ended handles, and
  an owned ended handle under a newer hold) and Python (non-`str` raises `TypeError`;
  `HeldSetEnded` beats lone-surrogate `RecordNotHeld` and `MarkConflict`). Use a queued-but-
  unheld key for `RecordNotHeld`, and test both conflict directions (`ack` after `nack` and
  `nack` after `ack`); no refusal mutates state.
- Repeated `nack` keeps the first note, also when that first note was `None`.
- All six hold-end outcomes, including deferred position movement (`acked` and `nacked`
  move deferred versions to `deferred_position`; `unsettled` keeps the old `position`). In
  the two marked deferred rows, publish the newer version **after** the mark so dropping a
  post-mark deferral cannot pass.
- Retest `T95`'s `NothingLostWhileHeld` and `EndReportsShedInOrder` with `acked` and
  `nacked` records, proving "whatever the mark" and mixed `nacked`/`superseded` ordering in
  `(position, key)` order (including ties at equal arrival and falling arrivals in Rust).
- `HeldRecord` identity: marking via `held.ack(key)` / `held.nack(key)` updates the same
  `HeldRecord` object returned by `iter(held)` and `held.pull()`.
- Garbage collection: `gc.collect()` collects a queue whose `nack` note references the
  queue.
- Extend the Rust and Python `requires`-based models with `ack` and `nack`, running bounded
  fixed-seed generated traces plus explicit witness cases through the same assertions.

## Working from the specifications

Use `allium` to read both specs, `propagate` with `just plan-spec` on this ticket's
constructs—then check against `just plan-spec record-queue` that `T93`–`T97` together cover
the whole core specification without missing any construct—and run `weed` over
`record-queue`. Record `N obligations, M covered, K uncovered` with a one-line reason for
each uncovered item (only valid reasons: guard restates an invariant, or surface names no
actor). Stop and ask the maintainer if a spec looks wrong or silent. Put Rust unit tests in
the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `ack`, `nack`, 6-way `end`, `notes`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `ack`/`nack`, `"nacked"` in `end`, `__traverse__` notes, Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `RecordNotHeld`, `MarkConflict` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stubs for `_native` `ack`/`nack` |
| `crates/record-queue-py/python/record_queue/*.py` | `ack`, `nack`, shortcuts, new enum variants and exceptions |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC note-cycle, and Hypothesis model tests |
| `CHANGELOG.md` | record T97 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `ack`, `nack`, all six `end()` fates, and `notes()` in `crates/record-queue`.
3. Expose `ack`/`nack`, `"nacked"` in `end()`, and `notes()` traversal in `_native`,
   implement Python `ack`/`nack`, shortcuts, and exceptions, and add all tests.
4. Reconcile this ticket's obligations (`propagate`), confirm `T93`–`T97` cover the entire
   `record-queue` specification, run `weed` on `record-queue`, and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` (with valid reasons for
  any uncovered item) for the complete `record-queue` specification (across `T93`–`T97`)
  and for this ticket's constructs in `record-queue-py`, plus `weed` clean on `record-queue`.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T97-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

Quoted outputs are from commit `ddbc4f2`, the last change to code, tests and docs, unless a
line names another commit. The commits after it change only this ticket. The first version was
finished at `92b566b`. "Update after `T94` merged" covers what came later.

- **Baseline:** `just check` at `75f9f15`, before any edit: "All checks passed and the
  worktree is unchanged."
- **Implementation summary:**
  - `record-queue`: `ack` and `nack` share one function. The first mark stands with its note, and
    the other mark is refused. `mark` and `nack_note` are fields of the held state, and
    `PhantomData` is gone. No rule of the core specification changed.
  - `end` takes out of the map each record whose held version leaves, and puts back what stays. The
    others, unsettled with no newer version, are queued where they are. Consumed versions are dropped
    last, so after a payload whose `Drop` panics, the queue is right. The caller then loses the list
    of shed versions, and the docs of `end` say so.
  - `notes` yields each stored note, for a garbage collector.
  - `record-queue-py`: a private `_Hold` has the queue and the marks. A `HeldSet` and its records
    share it, so a record kept after a completed release does not keep the other payloads.
  - The native `ack` and `nack` take the `HeldSet`, as `pull_more` and `end` do, and refuse one that
    is not the open set. They also add the mark to the set's own dict, by key. So a mark is in the
    core and in Python alike, or in neither, and a record built after its mark shows it.
  - A mark copies its key first. That refuses a key that is no `str`, also when the set has ended.
  - `RecordNotHeld`, `MarkConflict` and, from `ack` and `nack`, `HeldSetEnded` carry the key.
    `held.pull` still raises `HeldSetEnded` without one.
- **Team decisions, not the maintainer's:**
  - The native calls take more than the design section above says: `ack(key, held_set, marks)`,
    `nack(key, note, held_set, marks)` and `end(held_set, shed)`. Only the native queue knows which
    set is open, so each call names its set. Each answer goes into something that outlives the call.
    `ack` and `nack` refuse a set that is not the open one as `HeldSetEnded`, not with a
    `RuntimeError`. `end` does nothing then, so that a repeated release works.
- **Obligation reconciliation (full `record-queue` and T97 `record-queue-py`):** counted as in `T93`
  to `T96`. The kinds of reason are those that the ticket allows, "part needs" a later ticket, which
  the maintainer accepted, and two that the team chose: the storage cannot express a breach, and the
  guard repeats the selection of the only rules that reach it.
  - `record-queue`, the whole specification: 212 obligations, 175 covered, 37 uncovered. None waits
    for a later ticket. This ticket's constructs: 87 obligations, 69 covered, 18 uncovered.
  - `record-queue-py`, this ticket's constructs: 27 obligations, 19 covered, 8 uncovered.
  - `EveryShedVersionReturned` has no planned obligation. Both models compare every stored payload
    and note, and every shed version, after each step.
  - `weed` on `record-queue`, done by reading: no divergence that needs a change.

| `record-queue`, uncovered | Reason |
| --- | --- |
| `transition-rejected.Record.status` | The storage cannot express a breach: both changes between its two states are declared |
| `invariant.Record.RecordRankInRange`, `invariant.Record.HeldRankInRange` | The storage cannot express a breach: `Version.rank` is an `i64` |
| `rule-failure` 1 of `PublishNewKey`, `Supersede`, `DeferBehindHeldVersion`, `DropStalePublish` and `RefusePublishEqualRank` | Guard restates `RecordRankInRange` |
| `rule-failure` 1 and 2 of `HoldRecord` | Guard repeats the selection in `PullOpensHeldSet` and `PullIntoHeldSet`, the only rules that reach it |
| `rule-failure` 5 of `AckMarksRecord`, `AckRepeats`, `RefuseAckMarkConflict`, `NackMarksRecord`, `NackRepeats` and `RefuseNackMarkConflict` | Guard restates `AtMostOneOpenHeldSet`, `HeldBelongsToOpenSet` and `HeldBelongsToQueue` |
| `rule-failure` 1 to 3 of the six `Freed` rules | Guard repeats the selection in `EndHeldSet`, the only rule that reaches it |
| `surface-actor` for `QueueCreation`, `QueueAccess` and `HeldSetAccess` | Surface names no actor |

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `rule-failure.PyAck.2`, `rule-failure.PyNack.2` | Guard restates `OpenHasCoreHeldSet` |
| `rule-failure.PyAck.3`, `rule-failure.PyNack.3` | Guard restates `OpeningHasNoHolds` |
| `rule-failure.OnCoreMarked.1` | Guard restates `OnePyHeldSetPerCore` |
| `rule-failure.OnCoreMarked.2` and `.3` | Guard restates `core/Marked`, which only a held record reaches |
| `rule-failure.OnCoreMarked.4` | Guard restates `OpenRecordsMatchCore` |

  Core obligations of `T93` to `T96` whose status changes here. The other core rows keep theirs.

| Obligation | Now |
| --- | --- |
| `enum-comparable.Mark`, `value-equality.HeldView`, `entity-fields.Record`, `rule-success.HoldRecord`, `when-set.HoldRecord.Record.nack_note`, `surface-provides.HeldSetAccess` | Covered: a second mark, the note, `Ack` and `Nack` exist |
| `rule-success` and `rule-failure` 4 of `RequeueUnsettledRecord` and of `SupersedeUnsettledHeldVersion` | Covered: other marks and the note exist |
| `when-presence.Record.held_set`, `when-set.HoldRecord.Record.held_set`, `invariant.Record.HeldBelongsToQueue`, `invariant.Record.HeldBelongsToOpenSet` | Covered: `ack` takes a held set and a key, so a test sees which set holds a record |
| `invariant.Record.RecordRankInRange` | Uncovered. `T93` counted it as covered, but no test can break it, as `T94` said of `HeldRankInRange` |

  `record-queue-py` obligations that earlier tickets left for this one, outside the counts above:

| Obligation | Now |
| --- | --- |
| `entity-fields.HeldRecord`, `surface-provides.HeldRecordAccess`, `entity-fields.Ended`, `rule-success.PyPublish` | Covered |
| `rule-success.OnCoreEndedWithoutCallback` | Part needs `T99` (a block's ending); dead letters are tested |
| `surface-provides.PyHeldSetAccess` | Part needs `T99` (`EnterBlock`, `ExitBlock`); `Ack` and `Nack` are tested |

- **Verification output:** at `ddbc4f2`.

| Command | Exit | Result |
| --- | --- | --- |
| `just check-specs` | 0 | "all waivers and config references verified" |
| `just test` | 0 | "47 tests run: 47 passed, 0 skipped", and the doc tests passed |
| `just public-api` | 0 | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just py-lint` | 0 | "13 files already formatted" |
| `just py-typecheck` | 0 | "All checks passed!" |
| `just py-test` | 0 | "130 passed" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.20%, floor 90% |

  `just mutants` is a report, not a gate. Limited to the Rust lines this ticket changed: exit 2, 73
  mutants, 19 caught, 53 unviable, 1 missed. The missed one makes `__traverse__` do nothing. The
  tool does not run `pytest`, where 8 tests fail on that change.

- **Review record:**
  - The maintainer ruled on 2026-12-31 that the seven tickets run in order as stacked pull
    requests, which replaces the pickup rule in §11. The maintainer also ruled that each ticket
    gets three adversarial rounds by both reviewers, which replaces the single checkpoint and the
    two-round limit in §14, and that the reviewers are Codex plus whichever of Neon and Opus did
    not build. The same day the maintainer accepted "part needs" a named later ticket and "no
    caller sees `opening`" as reasons for an uncovered obligation, and ruled that a Python rank is
    a real `int`.
  - Builder: Claude Code, Claude Opus 5.6. Reviewers: Codex CLI with Sol (`gpt-6.2-sol`, high),
    and Antigravity CLI with Gemini Neon (xhigh). Triage: a separate Claude Opus 5.6 session
    that neither wrote nor reviewed the change.
  - Round 1, correctness, at `974a315` (`ai_tmp/review/T97-1/verdicts.md`): 10 findings: 7 valid, 2
    partly valid, 1 rejected. Valid, and high: a collection just after a native mark could release
    the set and leave a consumed record reading as unsettled. Valid: a panic in a payload's `Drop`
    lost other held records; an object that passes for a `str` got `HeldSetEnded`, not `TypeError`;
    and four faults that no test caught. Partly valid: the same stale mark, joined to a case that
    needs a `sys.setprofile` callback; and the gap in `held.pull()`, recorded only. Rejected, with
    both reviewers agreeing: an empty result cached by such a callback in `release`. Fixed in
    `d59f4b7` and `34d1456`. The finders checked the fixes of the high one and of the panic.
  - Round 2, architecture and simplicity, at `34d1456` (`ai_tmp/review/T97-2/verdicts.md`): 5
    proposals, 2 accepted: `_Hold`, because a kept record kept its whole batch alive, and one table
    for the mark rules in the Python model. Rejected, with both reviewers agreeing: one state field
    without `_Hold`, which leaves that fault; detaching each record at release, which is longer; and
    an unstable sort in `end`, which `T95` had turned down. Fixed in `fba5475` and `721fcba`.
  - Round 3, every line justifies its existence, at `ad9eb98` (`ai_tmp/review/T97-3/verdicts.md`):
    ledgers of 297 rows (Sol) and 132 rows (Neon), each covering all 17 files. 10 findings: 7 valid,
    2 partly valid, 1 rejected. Valid: `ad9eb98` had cut Python tests of a conflict and of a first
    note of `None` that this ticket asks for; the rest are wording and small checks. Partly valid:
    a check of the replaced waiting version was added, but not a Python copy of the six-fate test;
    and the changelog was corrected without a full list of refusals. Rejected, with the other
    reviewer agreeing: `expect` in the Rust model, which clippy denies. Fixed in `b577072` and
    `92b566b`.
- **Update after `T94` merged,** approved by the maintainer on 2026-12-31, with one review round:
  - `670c777` merges `T96` at `0b21c23`. The guarantees of `T94` to `T96` are kept.
  - The maintainer made four rulings on 2026-12-31, and the specifications now have each:
    - "Yes, return them": a further pull that a release overtakes still returns the records it took
      (`d3e52c9`).
    - "Yes, promise it": an `ack` or `nack` that fails leaves the mark fully recorded, or not at all.
      `HeldSetAfterFailure` says so (`d3e52c9`).
    - "Refuse every copy": a `HeldRecord` cannot be copied or pickled, whether its set is open or has
      ended. It acts on its set, so a copy would be a second record for the same key. A caller who
      needs the data elsewhere sends the key, the rank and the payload. `NoCopies` says so
      (`ba3af8d`).
    - "State the limit": if dropping the payload of an acked version panics, `end` can lose the
      caller the list of shed versions. `EndReportsShedInOrder` says so (`1b41ee4`).
  - Two limits that the first version recorded are gone. A finalizer in the middle of `held.pull()`
    now finds every record that the core holds. And a `sys.setprofile` callback that releases the
    set as a native mark starts now gets the mark refused.
  - New tests mark with two queues open. Others act at every call and return: a release and then a
    pull, or an exception, during a mark; and a mark during a pull or a release. They replace three
    tests that waited for the garbage collector. Those three still pass at `a713dbe`.
  - The first version of the merge had a fault, which a last check before the review found: a key with
    a lone surrogate could be refused as `RecordNotHeld` just after the set had ended. Fixed, with a
    test, in `a713dbe`.
  - `T95`'s test of a pull that raised no longer runs out of stack. `RecursionError` is raised at
    every call and return instead (`1bf4ddf`, `ee2c9eb`). `_Hold` needs one more frame before the
    native pull, so on Python 3.15 such a pull now fails before it opens a set, and the test had no
    case left.
  - The builder planted 45 faults at `ee2c9eb`, and the tests caught 43. The other two change the
    order in which `release` clears the rows, the records and the queue. A finalizer can tell the
    orders apart, after a further pull that failed. It sees the set ended in each, and the
    specification promises no order.
  - Review at `2de8edf` (`ai_tmp/review/T97-carry/verdicts.md`) by Sol, Neon and Copilot CLI: 6
    distinct findings, all low: 5 valid, 1 partly valid. None was a fault in the code, and Copilot
    had none. Valid: a repeated release hid a wrong `ended` from its test, which also raised an
    exception that the specification excludes; the test of a mark that runs out of stack caught
    nothing more; and three were wrong statements in these notes. Partly valid: no first pull runs
    out of stack in a test. The old form was not put back, because it has no case left on Python
    3.15. Instead, the tests that raise at every step now raise `RecursionError`. Fixed in
    `ee2c9eb` and `74fcfca`.
  - Copilot reviewed pull request 145 at `0531e3d` and made one comment, marked high: after a panic
    in the `Drop` of an acked payload, the dead letters of the same held set are lost. The builder
    reproduced it in Rust and found it partly valid, and low. It needs a payload whose `Drop` panics
    and a caller that catches that. It cannot happen through Python, where an error in `__del__`
    does not unwind.
    - Three fixes that keep the list were built in copies and turned down. Dropping the acked
      versions first leaves states that the specification does not have. Returning the acked
      payloads, or filling a list of the caller's, changes the call for every caller.
    - The maintainer chose to state the limit. `266539f` does so in the docs of `end`. It also drops
      the consumed payloads before the result moves out, because the shed versions leaked before.
    - The test of such a panic now ends a mixed held set. It fails without that drop, and on the
      fault from round 1.
    - Sol and Neon agreed with the choice before the ruling. Neon then checked the fix at `47c9d1e`
      (`ai_tmp/review/T97-copilot/findings-rev2.md`) and had no findings. It planted both faults
      again, and the test failed on each.
  - Copilot reviewed the pull request again at `859a21f`. One comment, marked medium, was on the cost
    of `end`: it took out, sorted and put back every held record, where `main` changes records in
    place. Valid, and fixed in `ddbc4f2`. An unsettled record with no newer version now stays where
    it is.
    - To end a held set with no mark and no newer version, in release mode: for 1,000 records 1.1 µs
      on `main`, 105 µs before the fix and 1.3 µs after it; for 100,000 records 1.1 ms, 29 ms and
      1.7 ms. The pull before it takes 22 µs and 6 to 12 ms.
    - In the sets measured, a record with a mark or a newer version still costs 0.06 to 0.35 µs, as
      before the fix. To change those that stay in place too is up to 4 times faster, but puts the
      six fates in two places. It was built in a copy and turned down.
    - The builder planted 13 faults in the new code, and the tests that were there caught them all. One
      moves an unchanged record by a single position.
    - Sol checked the fix at `9a11429` (`ai_tmp/review/T97-copilot2/findings-rev1.md`): the six fates,
      the order and the state after a panic hold, and its own timing shows the same gain. 2 findings,
      both low. Valid: these notes did not say which sets were timed. Turned down: moving the key
      instead of cloning it, for an acked record with a newer version. That saved about 10% in such
      sets, for 5 more lines and a less plain order of steps.
  - Its other comment there, marked medium, was on a `HeldRecord` that a caller builds by hand. It can
    show a made-up rank and payload, and its `ack` marks the real record of that key. The builder
    reproduced it. Partly valid, and low: the caller has to pass in the held set, and the record can
    do no more than `held.ack(key)` and `held.nack(key)`. The maintainer ruled on 2026-12-31: "Say
    nothing." So there is no guard and no sentence in the docs, for `HeldRecord` or for `HeldSet`.
- **Open points:**
  - `T98` and `T99` name `_native.end()`, which is now `_native.end(held_set, shed)`. The set keeps
    the rows, flat and in core order, in `_shed` until `ended` is first read, which `release` does.
    `Ended` has two tuples, so the order between them is then lost. `T98` has to take it from the rows.
  - A record kept after a completed release still keeps the marks of its whole set: the marked keys,
    with no payload and no note.
  - If an ordinary exception comes just after the native `end`, a kept record also keeps the queue,
    until the record goes or the release is repeated. `release` has to clear the queue last, so that
    a repeated release can finish.
  - The release, mark and pull tests also passed on Python 3.15.0 at `ee2c9eb`. A free-threaded build
    was not tried.
  - `T99` must reconcile the two Python rows above.
