---
id: T96
title: "Pull more records into an open held set"
status: done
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
assert list(held)[1] is more[0]  # same HeldRecord identity
assert held.pull(limit=0) == [] and held.pull(limit=-1) == []
assert [r.key for r in held.pull()] == ["c"]
assert held.pull() == []  # nothing queued returns empty list, does not raise
held.release()
# held.pull() and rq.RecordQueue().pull().pull() (empty pull) both raise HeldSetEnded
```

## Non-goals

- `ack` and `nack` (`T97`), `on_shed` (`T98`), or `with` blocks (`T99`).

## Design decisions and constraints

### Rust core (`crates/record-queue`)

- Add
  `pull_more(&mut self, held_set: &HeldSet, limit: Option<i64>) -> Result<Vec<HeldView<P>>, Refusal>`
  (`P: Clone`), checking `WrongQueue` (`!Arc::ptr_eq`) before `HeldSetEnded` and returning
  only the newly held views (`[]` when empty or `limit < 1`, keeping the hold open).
- `held_records(&self)` lists all held views and `end(&mut self, held_set)` returns the
  shed subsequence, both ordered by `(position, key)` smallest first—not by pull insertion
  order (matters in Rust when a lower arrival arrives between `pull` and `pull_more`).
- Keep `payloads()` yielding each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout.

### Python layer (`crates/record-queue-py`)

- Expose `_NativeQueue.pull_more(limit)` (no handle argument; asks the core for
  `open_held_set()`, raising `RuntimeError` if `None`, reuses `T94`'s limit conversion,
  and returns ordered `(key, rank, payload)` rows). Add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add `HeldSetEnded(Refusal)` (no built-in parents beyond `Exception`) and
  `HeldSet.pull(limit: int | None = None) -> list[HeldRecord[T]]`, appending the new
  `HeldRecord` objects to the hold's canonical list and returning only the new ones.
- Check ended state (including empty pulls, which have no core set) in Python before calling
  `_native` so `held.pull(...)` raises `HeldSetEnded`.

## Specification constructs

- **`record-queue`:** `PullIntoHeldSet`, `RefusePullMoreEnded`, `RefusePullMoreWrongQueue`
  (from `T95` spec edit).
- **`record-queue-py`:** `PyPullMore`, `RefusePullMoreEnded`, `OnPullMoreBatch`.

### Hand-written tests (`docs/reference/testing.md`)

- Rust refusal order: `WrongQueue` beats `HeldSetEnded` (including a foreign ended handle
  and an owned ended handle under a newer hold), and neither refusal mutates either queue.
- Limits with records queued: `0`, `-1`, and `i64::MIN` return an empty batch without
  raising, while `None` and Python `10**100` take every queued record; with nothing queued,
  every limit returns an empty batch.
- Calling `held.pull()` on an ended hold or on a fresh empty pull's `HeldSet`
  (`rq.RecordQueue().pull().pull()`) raises `HeldSetEnded`.
- Snapshot iteration started before `held.pull()` excludes records pulled mid-loop, and
  newly pulled records keep object identity across `list(held)`.
- Rust ordering across pulls: defer two held records from two different pulls with a lower
  arrival in the second pull, and verify both `held_records()` and the shed sequence from
  `end()` follow `(position, key)` order rather than pull order.
- Calling `queue.pull()` while a hold is open still raises `AlreadyHeld`.
- Extend the Rust and Python `requires`-based models with `pull_more`/`held.pull`, running
  bounded fixed-seed generated traces plus explicit witness cases through the same
  assertions.

## Working from the specifications

Use `allium` to read both specs and `propagate` with `just plan-spec` limited to this
ticket's constructs. Record `N obligations, M covered, K uncovered` with a one-line reason
for each uncovered item (only valid reasons: guard restates an invariant, or surface names
no actor). Stop and ask the maintainer if a spec looks wrong or silent. Put Rust unit tests
in the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `pull_more()`, unit and `proptest` model tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `pull_more` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `HeldSetEnded` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `pull_more` |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSetEnded`, `HeldSet.pull()` |
| `crates/record-queue-py/tests/*.py` | pytest, example, and Hypothesis model tests |
| `CHANGELOG.md` | record T96 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `RecordQueue::pull_more` in `crates/record-queue`.
3. Expose `pull_more` in `_native`, add `HeldSetEnded` and `HeldSet.pull()` in
   `python/record_queue/`, and add all unit, integration, example, and model tests.
4. Reconcile this ticket's obligations with `propagate` and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in each spec (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T96-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

Quoted outputs are from commit `a77a199`, the last change to code, tests and docs, unless a
line names another commit. The commit after it changes only this ticket. The first version was
finished at `96259d0`. "Update after `T94` merged" covers what came later.

- **Baseline:** `just check` at `a5ed231`, before any edit: "All checks passed and the
  worktree is unchanged."
- **Implementation summary:**
  - `record-queue`: `pull_more` returns only the records it adds. `pull` and `pull_more` share
    `hold`, which selects the records and makes every view before it changes one. `end` and
    `pull_more` share `check_open`, which refuses another queue's set first and an ended one second.
    No field was added.
  - `record-queue-py`: a held set owns a list of rows, and the native `pull` and `pull_more` add to
    it. So a call that fails after the core holds the records loses none of them. `pull_more` takes
    the `HeldSet`, returns only the rows it added, and changes nothing if that is not the open set.
  - Each `HeldRecord` is built when it is first needed, once for each key, so a record that was
    handed out is the same object in every later loop.
  - Other code, such as a finalizer, can use the set while its records are built. So `HeldSet.pull`
    and a loop take the set's own record table before anything else, and a loop copies the rows.
  - `release` drops the rows, the records and the queue before it builds its result.
  - Both models read a negative limit wrongly. No first pull could show it, but `pull_more` does.
    Both are fixed.
- **Team decisions, not the maintainer's:**
  - A limit of the wrong type on an ended set raises `HeldSetEnded`, not `TypeError`, because this
    ticket puts the ended check first. The specification is silent, so no test or doc promises it.
  - If a release overtakes `HeldSet.pull` after the core held the records, the call returns them and
    the set has ended. The specification is silent. `HeldSetEnded` there would hide that they were
    held.
- **Obligation reconciliation (`record-queue` and `record-queue-py`):** counted as in `T93` to
  `T95`, with the same kinds of reason.
  - `record-queue`: 8 obligations, 8 covered, 0 uncovered.
  - `record-queue-py`: 8 obligations, 5 covered, 3 uncovered.

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `rule-failure.PyPullMore.2` | Guard restates `OpenHasCoreHeldSet` |
| `rule-failure.PyPullMore.3` | Guard restates `OpeningHasNoHolds` |
| `rule-failure.OnPullMoreBatch.1` | Guard repeats the selection in `PyPullMore`, the only rule that reaches it |

  `rule-success.OnPullMoreBatch` counts as covered. `HeldRecord` has no `held_set` field until
  `T97`, but membership in `list(held)` shows the same link from the other side.

  Obligations that earlier tickets left for this one, outside the counts above:

| Obligation | Now |
| --- | --- |
| `projection.RecordQueue.queued_records` | Covered by `pull::pulling_more_returns_only_the_new_records_and_keeps_the_set_open` |
| `surface-provides.HeldSetAccess` | Part needs `T97` (`Ack`, `Nack`); `PullMore` and `End` are tested |
| `surface-provides.PyHeldSetAccess` | Part needs `T97` and `T99`; `PullMore`, `Release` and `ReadEnded` are tested |

- **Verification output:** at `a77a199`.

| Command | Exit | Result |
| --- | --- | --- |
| `just test` | 0 | "41 tests run: 41 passed, 0 skipped", and 25 doc tests passed |
| `just public-api` | 0 | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just py-lint` | 0 | "12 files already formatted" |
| `just py-typecheck` | 0 | "All checks passed!" |
| `just py-test` | 0 | "86 passed" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 97.87%, floor 90% |

  `just mutants` is a report, not a gate. At `a77a199`, limited to the Rust lines that differ from
  `7756f1d`: exit 0, 45 mutants, 8 caught, 37 unviable, 0 missed.

- **Review record:**
  - The maintainer ruled on 2026-12-31 that the seven tickets run in order as stacked pull
    requests, which replaces the pickup rule in §11. The maintainer also ruled that each ticket
    gets three adversarial rounds by both reviewers, which replaces the single checkpoint and the
    two-round limit in §14, and that the reviewers are Codex plus whichever of Neon and Opus did
    not build. The same day the maintainer accepted "part needs" a named later ticket and "no
    caller sees `opening`" as reasons for an uncovered obligation, and ruled that a Python rank is
    a real `int`.
  - Builder: Claude Code, Claude Opus 5.6. Reviewers: Codex CLI with Sol (`gpt-6.2-sol`, high),
    and Antigravity CLI with Gemini Neon (high). Triage: a separate Claude Opus 5.6 session
    that neither wrote nor reviewed the change.
  - Round 1, correctness, at `a008ff3` (`ai_tmp/review/T96-1/verdicts.md`): 8 findings, 6
    distinct: 4 valid, 1 partly valid, 1 rejected. Valid, and high: a finalizer that released a set
    during `held.pull` left records in the ended set, and one that pulled more put them out of
    order. Valid: the Rust model took a large limit for 0 on a 32-bit target; a built-in base of
    `HeldSetEnded` passed every test; and limits with nothing queued were not tested from Python.
    Partly valid: `held.pull` had no wrong-type test; the int-subclass cases were left out, because
    `pull` tests the same conversion. Rejected, and withdrawn: counting `OnPullMoreBatch` as
    uncovered. Fixed in `453e4f4` and `09a5eb6`. The finder checked the fix of the high one.
  - Round 2, architecture and simplicity, at `09a5eb6` (`ai_tmp/review/T96-2/verdicts.md`): 5
    proposals, 1 accepted: `HeldSet` builds every `HeldRecord`. Rejected, with both reviewers
    agreeing: a limit conversion that takes `None`, 3 lines longer for no new caller; a shared
    open-set lookup in the bridge, 1 line longer until `T97`; an early return for a limit below 1,
    only for speed; and the limit test merged into the Goal example, which would no longer be this
    ticket's text. Fixed in `ec20288`.
  - Round 3, every line justifies its existence, at `ec20288` (`ai_tmp/review/T96-3/verdicts.md`):
    ledgers of 113 rows (Sol) and 72 rows (Neon), each covering all 14 files. 5 findings, all low: 4
    valid, 1 partly valid. Two assertions were cut, two checks were made to catch more, and the doc
    of `HeldSet.pull` now gives the order; a longer rewrite of it was withdrawn. Fixed in `ede0263`
    and `96259d0`.
- **Update after `T94` merged,** approved by the maintainer on 2026-12-31, with one review round:
  - `4e35cd7` merges `T95` at `7756f1d`, with the fixes from the review of pull request 142. Their
    guarantees are kept. `HeldSetAfterFailure` now covers `PullMore` too (`eb87182`, `f4f3505`).
  - `a04d355` rewrites `HeldSet.pull` on `T95`'s storage, and closes two known gaps: a
    `sys.setprofile` callback that could upset the order of the records, and `T95`'s ended set that
    could keep its records and queue after a release that failed.
  - Review at `a04d355` (`ai_tmp/review/T96-carry/verdicts.md`) by Sol, Neon and Copilot CLI: 6
    distinct findings, all valid. One was high: a pull that ran while a loop was starting added its
    records to that loop. Low: an interrupted release could keep payloads; the native `pull` sorted
    its batch twice; `HeldSetAfterFailure` read as if an ended set were open; and two tests missed a
    fault. Fixed in `f4f3505` and `a77a199`. The finder checked the fix of the high one.
  - The builder planted 29 faults at `a04d355`, and the tests caught them all. Neon planted more, and
    two passed unseen. Both are caught at `a77a199`.
  - The test that used the garbage collector is gone. Two tests that run a pull or a release at every
    call and return replace it. The old test still passed at `a04d355`.
- **Open points:**
  - An interrupt right after the native `end` leaves an ended set with its queue and records until
    `release()` is called again. Every answer is right, and the specification excludes interrupts.
  - `T97`: a mark can arrive before its `HeldRecord` is built. `_held_records` builds them, by key.
  - The fix of the Rust model for a 32-bit target was not run on one.
  - `T97` adds `HeldRecord.held_set` and should test it for a record from `held.pull`. With `ack`
    and `nack` the bridge's open-set lookup has four callers, and sharing it may then save lines.
    `assert_refused` in `tests/end.rs` should take both new calls.
  - A pull with a limit below 1 still scans and sorts the whole queue. An early return in `hold`
    costs 2 lines, if a caller ever needs it.
