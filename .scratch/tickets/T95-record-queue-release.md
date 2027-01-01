---
id: T95
title: "Release a held set, reconcile unsettled records, and read held.ended"
status: done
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
unsettled records, idempotent `release()`, and `held.ended`. On 2026-12-31 the maintainer
decided that passing a handle from another queue needs an explicit rule in the core
specification first (and doubted `HeldSetEnded`). Because `end` is the first Rust operation
to take a handle, that specification edit lands in this ticket's first commit. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Add the `wrong_queue` rules to both specifications for all four core held-set triggers, then
implement `RecordQueue::end` in Rust and `HeldSet.release()` plus `HeldSet.ended` in Python,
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

### Specification edit (commit 1)

- This ticket chooses `wrong_queue` (`Refusal::WrongQueue`), checked first before
  `held_set_ended`, changing nothing on either queue.
- In `crates/record-queue/specs/record-queue.allium`, add `wrong_queue` to `enum Refusal`,
  update the four held-set triggers (`PullMore`, `Ack`, `Nack`, `End`) to take `queue`
  alongside `held_set`, guard their existing rules with `held_set.queue = queue`, check the
  comment above the `Ack`/`Nack` "not held" rules saying `record.held_set != held_set` can
  never happen so it stays true, and add the four refusing rules (`RefuseEndWrongQueue`,
  `RefusePullMoreWrongQueue`, `RefuseAckWrongQueue`, `RefuseNackWrongQueue`). The last
  three rules' code, tests, and obligations belong to `T96` and `T97`, not `T95`.
- In `crates/record-queue-py/specs/record-queue-py.allium`, update delegated calls to those
  four triggers to pass `queue: held_set.queue.inner` (adding the invariant-restatement
  guard `requires: held_set.queue.status = ready` so `alliumpy gate` accepts `queue.inner`),
  and note in `ExceptionHierarchy` that `wrong_queue` is unreachable in Python and has no
  Python exception class. Use the `tend` skill.

### Rust core (`crates/record-queue`)

- Add `Refusal::WrongQueue`, `Refusal::HeldSetEnded`, and
  `end(&mut self, held_set: &HeldSet) -> Result<Vec<ShedVersion<P, N>>, Refusal>`.
- Refusal order in `end`: check `WrongQueue` (`!Arc::ptr_eq`) first, then `HeldSetEnded`
  (including when a later hold is open on the same queue). Neither mutates either queue.
- On an open hold, end it, reconcile unsettled records per `RequeueUnsettledRecord` and
  `SupersedeUnsettledHeldVersion` (deferred version keeps the old `position`), and return
  shed versions in `(position, key)` order (`shed_from_end`, `EndReportsShedInOrder`).
- Keep `payloads()` yielding each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout.

### Python layer (`crates/record-queue-py`)

- Follow `T93`/`T94`'s bridge convention: `_NativeQueue.end()` takes no handle argument,
  asks the core for `open_held_set()` (raising `RuntimeError` if `None`, since Python's
  `HeldSet` never calls it when no hold is open), and returns the **flat ordered** list
  of `(key, rank, payload, reason_tag, note)` tuples in core's `(position, key)` order
  (`T98` and `T99` need this ungrouped order for `on_shed`). Add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add frozen generic dataclass `Ended[T]` (`dead_letters`, `superseded` as immutable tuples
  grouped in Python), `HeldSetOpen(Refusal)` (no built-in parents beyond `Exception`),
  idempotent `HeldSet.release() -> Ended[T]` (caches `Ended` and skips `_native.end()` on
  repeat or empty pulls), and `HeldSet.ended -> Ended[T]`. Do **not** add Python's
  `HeldSetEnded` here (`T96` adds it).

## Specification constructs

- **`record-queue`:** `HeldSet.status`, `HeldSet.EndedHasNoHeldRecords`, `Record.status`,
  `EndHeldSet`, `RefuseEndEnded`, `RefuseEndWrongQueue` (added in commit 1),
  `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion`, `NothingLostWhileHeld`,
  `EndReportsShedInOrder`, `shed_from_end`.
- **`record-queue-py`:** `Ended`, `PyHeldSet.status`, `PyHeldSet.ended_result`,
  `PyHeldSet.EndedMatchesCoreEnded`, `ReleaseOpenHeldSet`, `ReleaseEndedHeldSet`,
  `ReadEndedResult`, `RefuseReadEndedOpen`, `OnCoreEndedWithoutCallback`, `group_ended`,
  `empty_ended`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust `end` refusal order: `WrongQueue` beats `HeldSetEnded` (using two queues with
  matching generation, a foreign ended handle, and an owned ended handle while a later hold
  is open), and neither refusal mutates either queue.
- Clone isolation: on a queue cloned with an open hold, `end` refuses the original queue's
  handle with `WrongQueue`, succeeds with the clone's own handle, and leaves the original's
  hold open.
- Multiple unsettled deferred records shed in `(position, key)` order, including ties at
  equal arrival and falling arrivals in Rust.
- An unsettled deferred version keeps its old position ahead of records that arrived later.
- Idempotent `release()` and `empty_pull.release() == empty_pull.ended == Ended((), ())`.
- Retained `HeldRecord` stays readable after release while `len(held) == 0`, `bool(held)`
  is `False`, and `list(held) == []`.
- Extend the Rust and Python `requires`-based models with `end`/`release` and `ended`,
  running bounded fixed-seed generated traces plus explicit witness cases through the same
  assertions.

## Working from the specifications

Use `allium` to read both specs, `tend` for commit 1, and `propagate` with `just plan-spec`
limited to this ticket's constructs. Record `N obligations, M covered, K uncovered` with a
one-line reason for each uncovered item (only valid reasons: guard restates an invariant,
or surface names no actor). Stop and ask the maintainer if a spec looks wrong or silent. Put
Rust unit tests in the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/specs/record-queue.allium` | add `wrong_queue` refusal and rules for all four held-set triggers |
| `crates/record-queue-py/specs/record-queue-py.allium` | pass `queue` to core triggers (`status = ready`); note `wrong_queue` unreachable |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `Refusal::WrongQueue`, `Refusal::HeldSetEnded`, `end()`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` flat ordered `end` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `Ended`, `HeldSetOpen` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `end` |
| `crates/record-queue-py/python/record_queue/*.py` | `Ended`, `HeldSetOpen`, `HeldSet.release()`, `HeldSet.ended` |
| `crates/record-queue-py/tests/*.py` | pytest, example, and Hypothesis model tests |
| `CHANGELOG.md` | record T95 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Commit 1: use `tend` for the `wrong_queue` edits in both specs; pass `just check-specs`.
3. Implement `Refusal::WrongQueue`, `Refusal::HeldSetEnded`, and `RecordQueue::end` in
   `crates/record-queue`.
4. Expose flat ordered `end()` in `_native`, implement `Ended`, `HeldSetOpen`, `release()`,
   and `ended` in `python/record_queue/`, and add all unit, integration, example, and model
   tests.
5. Reconcile this ticket's obligations with `propagate` and update `CHANGELOG.md`.
6. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check-specs` passes after commit 1, with `wrong_queue` specified on all four core
  held-set triggers and noted unreachable in `record-queue-py.allium`.
- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in each spec (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T95-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, `just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

Quoted outputs are from commit `afea01d`, the last change to code, tests and docs, unless a
line names another commit. The commit after it changes only this ticket. The first version was
finished at `d59463c`. "Update after `T94` merged" covers what came later.

- **Baseline:** `just check` at `bac84ba`, before any edit: "All checks passed and the
  worktree is unchanged."
- **Implementation summary:**
  - Specifications: `PullMore`, `Ack`, `Nack` and `End` now name their queue. A held set of
    another queue is refused as `wrong_queue` before any other check. The 14 existing rules of
    those triggers require the held set's own queue, and four new rules refuse. In Python five
    rules delegate, not four, because `ExitWithBlockOpen` also calls `End`.
  - `record-queue`: `end` refuses a held set of another queue, then one that has ended. It moves
    payloads out, so it needs no `P: Clone`. Each end adds 1 to `generation`, so the handle of an
    ended set never equals a later one. No field was added.
  - `record-queue-py`: the native queue stores the open `HeldSet` beside the core's handle, and
    nothing else records that a set is open. The native `end` takes the `HeldSet` to end, and does
    nothing if that is not the open one, so an old, copied or hand-built set cannot end a later
    hold. An ended set drops its queue, so a kept set does not keep the queue's payloads alive.
  - `HeldRecord` and `HeldSet` moved from `_held.py`, which is gone, to `_queue.py`: `release()`
    made the two modules import each other.
  - A set's records and its `Ended` are built when they are first read, and each is stored only if
    no other call has stored one. The native `end` puts the shed versions in a list the set already
    has, so a release that fails can be repeated in full.
  - Every version that `end` sheds is superseded until `T97`, so Python puts them all in
    `Ended.superseded`.
- **Team decisions, not the maintainer's:**
  - `HeldSetAccess` offers `End(queue, held_set)` with `queue` a free argument, like `key`.
    `held_set.queue` there would make `wrong_queue` unreachable from the surface.
  - A `wrong_queue` refusal names both the queue and the held set.
  - A `HeldSet(...)` built by hand is unsupported. It cannot end a hold. Copies are refused.
  - `HeldSetAfterFailure` and `NoCopies` are new guarantees in `record-queue-py.allium`, and its
    Excludes line on recovery now names only a crash, an interrupt and running out of memory.
- **Obligation reconciliation (`record-queue` and `record-queue-py`):** counted as in `T93` and
  `T94`, with the same kinds of reason.
  - `record-queue`: 27 obligations, 16 covered, 11 uncovered.
  - `record-queue-py`: 21 obligations, 13 covered, 8 uncovered.
  - `NothingLostWhileHeld`, `EndReportsShedInOrder`, `shed_from_end`, `group_ended` and
    `empty_ended` have no planned obligation. Tests cover them, except for the marks and dead
    letters that `T97` adds.

| `record-queue`, uncovered | Reason |
| --- | --- |
| `transition-rejected.Record.status` | The storage cannot express a breach: both changes between its two states are declared |
| `rule-success` of `RequeueUnsettledRecord` and of `SupersedeUnsettledHeldVersion` | Part needs `T97` (`nack_note`); every other effect is tested |
| `rule-failure` 1 to 3 of `RequeueUnsettledRecord` and of `SupersedeUnsettledHeldVersion` | Guard repeats the selection in `EndHeldSet`, the only rule that reaches it |
| `rule-failure` 4 of both | Needs `T97` (a mark other than unsettled) |

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `entity-fields.Ended` | Part needs `T97` (a dead letter); `superseded` is tested |
| `rule-success.ReleaseOpenHeldSet` | Part needs `T99` (`exit_block`); the end is tested |
| `rule-failure.ReleaseOpenHeldSet.2` | Guard restates `OpenHasCoreHeldSet` |
| `rule-failure.ReleaseOpenHeldSet.3` | Guard restates `OpeningHasNoHolds` |
| `rule-success.OnCoreEndedWithoutCallback` | Part needs `T97` (dead letters) and `T99` (a block's ending); a plain release is tested |
| `rule-failure.OnCoreEndedWithoutCallback.1` and `.2` | Guard repeats the selection in `ReleaseOpenHeldSet`, now the only rule that reaches it |
| `rule-failure.OnCoreEndedWithoutCallback.3` | Needs `T98` (`on_shed`) |

  Obligations that `T93` and `T94` left for a later ticket, outside the counts above:

| Obligation | Now |
| --- | --- |
| `entity-relationship.RecordQueue.held_sets`, `projection.RecordQueue.open_held_sets`, `entity-fields.HeldSet`, `entity-fields.RecordQueue` | Covered by `model::every_rule_fires_around_held_sets` |
| `surface-provides.HeldSetAccess` | Part needs `T96` (`PullMore`) and `T97` (`Ack`, `Nack`); `End` is tested |
| `rule-success.PyPublish` | Part needs `T97`: the arrival passed for a deferred version. The one of a new key published while a set is open is covered by `queue::tests::an_end_answers_in_rows_by_position_and_queues_at_the_arrivals_spent` |
| `entity-relationship.PyQueue.holds` | Covered by `test_release::test_a_release_ends_only_the_hold_of_its_own_queue` and `test_model::test_every_rule_fires` |
| `surface-exposure.PyHeldSetAccess` | Covered by `test_model::test_every_rule_fires` |
| `entity-fields.PyHeldSet` | Part needs `T99` (`exit_block`) |
| `rule-success` and `rule-entity-creation.1` of `WrapOpenedHeldSet` and of `WrapEmptyPull` | Part needs `T99` (`exit_block`); `queue` and `ended_result` are tested |
| `surface-provides.PyHeldSetAccess` | Part needs `T96`, `T97` and `T99`; `Release` and `ReadEnded` are tested |
| `entity-fields.PyQueue` | Part needs `T98` (`on_shed`) |

- **Verification output:** at `afea01d`.

| Command | Exit | Result |
| --- | --- | --- |
| `just check-specs` | 0 | "2 files, 0 errors, 0 warnings, 0 info, 0 findings, 0 unreadable: passed" |
| `just test` | 0 | "38 tests run: 38 passed, 0 skipped", and 24 doc tests passed |
| `just public-api` | 0 | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just py-lint` | 0 | "12 files already formatted" |
| `just py-typecheck` | 0 | "All checks passed!" |
| `just py-test` | 0 | "75 passed" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 97.85%, floor 90% |

  `just mutants` for both crates is a report, not a gate. At `fcf05fe`, after which no Rust file
  changed: exit 2, 148 mutants, 55 caught, 90 unviable, 3 missed. The three are the ones `T93` and
  `T94` reported: `__len__` fixed to 1, and `__traverse__` and `__clear__` as no-ops. The tool does
  not run `pytest`.

- **Review record:**
  - The maintainer ruled on 2026-12-31 that the seven tickets run in order as stacked pull
    requests, which replaces the pickup rule in §11. The maintainer also ruled that each
    ticket gets three adversarial rounds by both reviewers, which replaces the single
    checkpoint and the two-round limit in §14, and that the reviewers are Codex plus
    whichever of Neon and Opus did not build. The same day the maintainer accepted "part needs" a
    named later ticket and "no caller sees `opening`" as reasons for an uncovered obligation, and
    ruled that a Python rank is a real `int`.
  - Builder: Claude Code, Claude Opus 5.6. Reviewers: Codex CLI with Sol (`gpt-6.2-sol`, high),
    and Antigravity CLI with Gemini Neon (high). Triage: a separate Claude Opus 5.6 session
    that neither wrote nor reviewed the change.
  - Round 1, correctness, at `ca2d837` (`ai_tmp/review/T95-1/verdicts.md`): 8 findings, 7
    distinct: 5 valid, 2 rejected. Valid: a `generation` that flips between two values passed every
    test; the handle's token was open to a comparison that is always true; `HeldSetOpen` was not
    checked for arguments; and three obligations were overclaimed, in two findings. Rejected, with
    both reviewers agreeing: a guard for a copied `HeldSet`, first rated high, because the
    specification creates one only by a pull and `copy.copy(queue)` would stay unsafe; and longer
    Python walks, withdrawn because the finder's count came from a changed seed. Fixed in
    `bc695b6` and `b3e6e48`.
  - Round 2, architecture and simplicity, at `b3e6e48` (`ai_tmp/review/T95-2/verdicts.md`): 4
    findings, 2 valid: one Python module in place of two, and one construction of `Published`.
    Rejected, and withdrawn: a shared ordering helper, whose signature was harder to read than the
    lines it replaced; and an unstable sort in `end`, which had no measured gain. Fixed in
    `666bf95` and `817fe48`.
  - Round 3, every line justifies its existence, at `817fe48` (`ai_tmp/review/T95-3/verdicts.md`):
    ledgers of 283 rows (Sol) and 78 rows (Neon), each covering all 18 files. 7 proposals, 6 valid:
    three duplicate assertions cut, a Python test cut from 17 lines to 4, an ended set that no
    longer keeps its queue alive, and a shorter loop in `end`. Rejected, and withdrawn: `expect` in
    the Rust model, which Clippy refuses. Fixed in `0602d4d`, `59cb380` and `e2fb3ec`.
  - A last check of those fixes found two faults in the order of `release()`, one from each
    reviewer: code run by a freed payload or record could see a set that was half ended. Fixed in
    `5c113de` and `d59463c`, with a test that fails on both earlier forms. Neon's probe passes on
    `d59463c`.
- **Update after `T94` merged,** approved by the maintainer on 2026-12-31, with one review round:
  - `57e7898` merges `main` at `08ab9fe`, with the fixes from the review of pull request 142. Its
    guarantees are kept. Two changed form: the native `pull` returns nothing, and `queue.held` gives
    the set that the pull stored, where `T94` built it again.
  - The merge showed four faults, all from storing "open" both in the core and in Python: a set
    released during its own pull looked open again; that pull could return another caller's set; a
    release that failed after the core's end could not be repeated; and a release during a release
    of the same set could end a later one. Fixed in `5981a44`, each with a test that failed on
    `57e7898`. `fcf05fe` then repaired the metrics gate, which `5981a44` fails.
  - Review at `fcf05fe` (`ai_tmp/review/T95-carry/verdicts.md`) by Sol, Neon and Copilot CLI: 5
    distinct findings, 3 valid, all low. Fixed: a guarantee that promised too much (`e602896`), and
    raw rows kept after a release (`afea01d`). The third is the first open point. Withdrawn: a loop
    that a release overtakes as it starts. Rejected: a partial `Ended`, because no Python code can
    run inside the native `end`.
  - Neon planted 22 faults at `fcf05fe`, and the tests caught 20. One of the others changes nothing
    a caller sees. The other drops the copy a loop takes, which no test can show before `T96`.
  - Copilot reviewed pull request 143 twice. Its three comments on `57e7898` are three of the four
    faults above. Its two on `fcf05fe` were stale lines in these notes, now corrected.
- **Open points:**
  - `T96`: if a release fails after the core's end, the ended set can keep its records and its queue
    until `ended` or `release()` is next called. Every answer is still right. A check of
    `queue.held` while the records are built does not close this.
  - `T96`: the native `held` takes the `HeldSet`, and a set keeps its records once they are built, so
    `HeldSet.pull` must refresh them.
  - `T97`: a set's records may not be built yet when a mark arrives.
  - `T96` should look again at one ordering helper in `queue.rs`: `pull_more` may share the whole
    selection path of `pull`.
  - `T97` must split `Ended` by reason, read `Deferred.position`, which still has its `dead_code`
    expect, and test the arrival passed for a deferred version. It must reconcile both `Freed`
    success rules and `rule-failure` 4 of both. It cannot move a payload out of `iter_mut`, so
    `end` must take the records it removes out of the map.
  - `T98` needs the queue's `on_shed` after the result is stored, when the `HeldSet` no longer has
    the queue. `release()` still has it in a local.
