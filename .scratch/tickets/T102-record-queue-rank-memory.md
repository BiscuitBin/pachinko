---
id: T102
title: "Implement per-key rank memory in record-queue and record-queue-py"
status: done
depends_on: []
parallel_with: [T101]
branch: ticket/t102-record-queue-rank-memory
estimated_size: M
---

# T102: Implement per-key rank memory in `record-queue` and `record-queue-py`

## Context

Pick up only once `main` has the rank-memory changes to
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` (settled by the maintainer on
2026-12-31). Both specifications now require a record queue to remember the rank at which
each key last left (acked or nacked with no newer version deferred), judge later publishes
against that remembered rank when the key has no record, expose the count of remembered
keys, and let callers pick a built-in rank memory at creation. Today both crates forget a
key's rank when its record leaves, and `CHANGELOG.md` notes under both crates that the code
does not do this yet. Follow `.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement per-key rank memory across `crates/record-queue` and `crates/record-queue-py` so
both crates satisfy the updated specifications end to end, update existing tests and models
that assume ranks are forgotten, and verify with `just check`.

A Python caller can run this example (turn it into a `pytest` test):

```python
import pytest
import record_queue as rq

seen: list[rq.Shed[str]] = []
q: rq.RecordQueue[str] = rq.RecordQueue(
    on_shed=seen.append, rank_memory=rq.RankMemory.EVERY_KEY
)
assert q.remembered_key_count == 0

q.publish("a", rank=5, payload="a5")
q.publish("b", rank=3, payload="b3")
held = q.pull(limit=2)
held.ack("a")
held.nack("b", note="bad")
held.release()
assert len(q) == 0 and "a" not in q and "b" not in q
assert q.remembered_key_count == 2

stale = q.publish("a", rank=4, payload="a4")
assert stale == rq.Published(
    rq.Outcome.STALE, rq.Shed("a", 4, "a4", rq.ShedReason.STALE, None)
)
assert seen[-1] == stale.shed
assert len(q) == 0 and q.remembered_key_count == 2

with pytest.raises(rq.EqualRank):
    q.publish("a", rank=5, payload="a5-again")
with pytest.raises(rq.EqualRank):
    q.publish("b", rank=3, payload="b3-again")

q.publish("c", rank=1, payload="c1")
ret = q.publish("a", rank=8, payload="a8")
assert ret == rq.Published(rq.Outcome.NEW_KEY, None)
assert len(q) == 2 and "a" in q and q.remembered_key_count == 2

again = q.pull()
assert [(r.key, r.rank) for r in again] == [("c", 1), ("a", 8)]
again.ack("a")
again.release()  # c stays unsettled; a's remembered rank rises from 5 to 8
assert len(q) == 1 and "a" not in q and q.remembered_key_count == 2
with pytest.raises(rq.EqualRank):
    q.publish("a", rank=8, payload="a8-again")
assert [(r.key, r.rank) for r in q.pull()] == [("c", 1)]
```

## Non-goals

- Bounded or evicting rank memories (deferred; only `every_key` / `EVERY_KEY` exists now).
- User-defined rank memories in Rust or Python.
- Changes to `docs/specs/pachinko.allium` or `libpachinko` (`T101`).

## Design decisions and constraints

### Ruled by the maintainer (2026-12-31)

- A queue is configured with a rank memory by composition behind a Rust trait, with
  built-in memories only. The only built-in memory now remembers every key in one map.
- The memory object itself guarantees strict increase per key: telling it a rank at or
  below the one it already remembers for that key changes nothing. Ranks are never compared
  between keys, and no wall clock is used.
- Public Python names accepted by the maintainer: constructor parameter `rank_memory`,
  enum `RankMemory` with `RankMemory.EVERY_KEY`, and property `remembered_key_count`.

### Rust core (`crates/record-queue`)

- **Proposed shape (not a ruling; builder and reviewers may choose another with a reason):**
  keep the `RankMemory` trait (`last_rank`, `remember`, `count`) and its `RememberEveryKey`
  implementation private to the crate, export `pub enum RankMemoryKind { EveryKey }`
  (`#[non_exhaustive]`, `Clone, Copy, Debug, PartialEq, Eq`), add
  `RecordQueue::with_memory(kind: RankMemoryKind) -> Self`, keep `RecordQueue<P, N = ()>`
  with no extra type parameter (which gives built-in memories only without a sealed-trait
  device and keeps a single concrete type for `record-queue-py` when later memories arrive),
  and name the count method `RecordQueue::remembered_key_count(&self) -> usize`.
- `RecordQueue::new()` stays, and uses the remember-every-key memory: the specification makes
  the choice optional with that default.
- Store remembered ranks in `BTreeMap<String, i64>`: `crates/record-queue/clippy.toml`
  forbids `HashMap`, `HashSet`, and `RandomState` (`just clippy`, `just effects`).
- `Clone` on `RecordQueue` clones its rank memory so two queues never share remembered
  ranks.
- In `publish`: when `key` has no live record, check `last_rank(&key)` before inserting
  (`Equal` -> `Refusal::EqualRank`, `Less` -> `PublishOutcome::Stale` with
  `ShedReason::Stale`, `Greater` or `None` -> `PublishOutcome::NewKey` at `arrival`, keeping
  the remembered rank until the new record leaves).
- In `end`: inside the loop over `take_changed()`, when `deferred` is `None`, call
  `remember(&key, record.version.rank)` before `key` moves into `ShedVersion` or is dropped.
  Unsettled records that `take_changed` queues again in place need nothing and stay as cheap
  as now, and remembering in the loop also puts it before `drop(consumed)`, which stays last.
- Satisfy `just public-api` (`scripts/check_public_api.py`): every public struct and enum
  implements `Send + Sync + Clone` with no lifetime parameter, and every public struct,
  enum, trait, and method has an asserting Rust doc example. (No `.snap` files exist in the
  repository today.)
- Update stale docstrings and `Display` text:
  - `crates/record-queue/src/answer.rs`: `PublishOutcome::NewKey` (clarify it applies
    whether or not the key's rank is remembered), `PublishOutcome::Stale`,
    `ShedReason::Stale`, `Refusal::EqualRank` doc and `Display` (and unit test
    `a_refusal_is_an_error_that_says_why`).
  - `crates/record-queue/src/queue.rs`: `RecordQueue::publish` (`EqualRank` doc) and
    `RecordQueue::end` (note leaving keys' ranks are remembered).

### Python layer (`crates/record-queue-py`)

- Export `RankMemory` (`Enum` with `EVERY_KEY = "every_key"`) from
  `crates/record-queue-py/python/record_queue/_types.py` and `__init__.py` (`__all__`).
- Add keyword-only `rank_memory: RankMemory | None = None` to `RecordQueue.__init__`:
  `None` selects the default (`RankMemory.EVERY_KEY`), matching `on_shed=None` and
  `limit=None`; any value that is neither `None` nor a `RankMemory` raises `TypeError`.
- Expose `RecordQueue.remembered_key_count -> int`, backed by `_NativeQueue`; keep
  `len(queue)` and `key in queue` covering live records only.
- Update `crates/record-queue-py/src/queue.rs` and
  `crates/record-queue-py/python/record_queue/_native.pyi`: `NativeQueue` derives `Default`
  and `NativeQueue::new` calls `Self::default()`; change `new` to take the memory tag
  (defaulting to `None` via `#[pyo3(signature = (rank_memory = None))]` so `_NativeQueue()`
  in `crates/record-queue-py/tests/test_publish.py` keeps working, or update that call too),
  update the direct `NativeQueue::new()` calls in `crates/record-queue-py/src/queue.rs`'s
  unit tests, and add the `remembered_key_count` getter. `__clear__` still resets to
  `RecordQueue::new()`.
- Update docstrings in `_types.py` (`Outcome.NEW_KEY`, `Outcome.STALE`,
  `ShedReason.STALE`), `_exceptions.py` (`EqualRank`), and `_queue.py` (`RecordQueue`,
  `__init__`, `publish`).

## Specification constructs and obligations

- **`record-queue`:** `RankMemoryKind`, `RankMemory` (`last_rank`, `remember`, `count`),
  `RecordQueue.rank_memory`, `RecordQueue.remembered_ranks`, `RememberedRank`,
  `RememberedRank.RememberedRankInRange`, `CreateQueue`, `PublishNewKey`,
  `DropStalePublish`, `RefusePublishEqualRank`, `ConsumeAckedRecord`,
  `DeadLetterNackedRecord`, `RememberLeavingKey`, `RaiseRememberedRank`,
  `OneRememberedRankPerKey`, `RecordAboveRememberedRank`, `QueueCreation`,
  `QueueRankMemory`, `QueueAccess` (`remembered_ranks.count`, `StrictlyIncreasingKeyRanks`).
- **`record-queue-py`:** `OpenQueue`, `PyQueueCreation`, `PyQueueAccess`
  (`remembered_ranks.count`, `ContainerInspection`, `PythonTypeNames`).
- **Obligations:** run `just plan-spec record-queue` and `just plan-spec record-queue-py`
  and recount on pickup. From the final specifications at drafting:
  - `record-queue`: 227 obligations total (up from 212: 17 added for the new constructs and
    `PublishNewKey.3`, 2 removed where `DropStalePublish` and `RefusePublishEqualRank`
    merged their guards into `or`), plus updated obligations on the modified rules and
    surfaces above.
  - `record-queue-py`: 208 obligations total (0 new IDs; `OpenQueue`, `PyQueueCreation`,
    and `PyQueueAccess` now cover `rank_memory?` and `remembered_ranks.count`).
- Use `propagate` over this ticket's constructs and record `N obligations, M covered,
  K uncovered` in Hand-back notes (with a one-line reason for each uncovered item).

### Existing tests to update and new tests to add

Three test files depend on a rank being forgotten. A throwaway trial of the new behaviour
failed five tests, all in these files: the property test and the witness test of each model
suite, and one test of marks.

1. `crates/record-queue/tests/model.rs`: add remembered ranks to `Model`, assert
   `remembered_key_count()` in `Model::check()`, track `RememberLeavingKey` /
   `RaiseRememberedRank`, and update `every_rule_of_a_mark_and_of_a_held_version_fires`
   (currently republishes left keys `""` and `"\u{e9}"` at rank `1` expecting
   `PublishNewKey` — raise those to `2` and their deferred versions to `3`/`4`, and add
   witness steps for stale, equal, returning, and raising a remembered rank).
2. `crates/record-queue-py/tests/test_model.py`: add remembered ranks to `Model`, assert
   `queue.remembered_key_count`, exercise `RecordQueue(rank_memory=...)`, and update
   `test_every_rule_of_a_mark_and_of_a_held_version_fires` (currently republishes left keys
   `"e\u0301"` and `"a"` at rank `0` expecting `PublishNewKey` — raise those to `1` and
   their deferred versions to `2`/`3`, and add witness steps for stale, equal, returning,
   and raising a remembered rank, including `on_shed` delivery on stale-against-remembered).
3. `crates/record-queue-py/tests/test_mark.py`: in
   `test_a_mark_shows_on_the_one_record_that_every_pull_and_loop_gives`, republish acked
   `"queued"` at rank `2` instead of rank `1` so the test still verifies a returning key
   receives a fresh unsettled mark.

Additional hand-written tests:

- Unit tests on `RememberEveryKey` directly verifying `RankMemory` contract promises in
  isolation (unknown key returns `None`, reads change nothing, `remember` with rank at or
  below remembered changes nothing, independent keys do not interfere, `i64::MIN` and
  `i64::MAX`, `count()` matches distinct remembered keys).
- Rust integration tests: acked and nacked keys leave and remember rank; unsettled release
  does not remember; acked/nacked with deferred version leaves `remembered_key_count`
  unchanged until the record leaves; `i64::MAX` leaving permanently blocks returning;
  returning key joins at its new arrival; clone and separate queues share no remembered
  ranks.
- Python tests: the Goal example above; `RecordQueue()` vs `rank_memory=None` vs
  `rank_memory=RankMemory.EVERY_KEY`; non-`RankMemory` values (including `"every_key"`,
  `1`, custom objects) raise `TypeError`; `rank_memory` is keyword-only; `len(q)` and
  `key in q` exclude remembered-only keys while `remembered_key_count` includes both
  remembered-only and returned keys; `on_shed` fires on stale-against-remembered and does
  not fire on `EqualRank`-against-remembered.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `RankMemoryKind`, private `RankMemory` trait + `RememberEveryKey` (`BTreeMap`), `with_memory`, `remembered_key_count`, `publish`/`end`/`Clone` updates, docstrings, `Refusal::EqualRank` text, unit tests |
| `crates/record-queue/tests/*.rs` | updated `model.rs` and new integration tests |
| `crates/record-queue-py/src/queue.rs` | `_NativeQueue` `rank_memory` argument and `remembered_key_count` getter + Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `RankMemory` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | update `_NativeQueue` stubs |
| `crates/record-queue-py/python/record_queue/*.py` | `RankMemory` enum, `rank_memory` kwarg, `remembered_key_count`, updated docstrings |
| `crates/record-queue-py/tests/*.py` | update `test_mark.py` and `test_model.py`; add Goal example and pytest tests |
| `CHANGELOG.md` | remove the two "does not do this yet" notes and record T102 under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement `RankMemoryKind`, `RankMemory` / `RememberEveryKey` (`BTreeMap`), `with_memory`,
   `remembered_key_count`, `publish`, `end`, doc updates, and Rust unit/integration/model
   tests in `crates/record-queue`.
3. Wire `rank_memory` and `remembered_key_count` through `_NativeQueue` and
   `python/record_queue/`, update `test_mark.py` and `test_model.py`, and add Python tests
   including the Goal example.
4. Reconcile obligations with `just plan-spec record-queue` and
   `just plan-spec record-queue-py`, and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree (including `just clippy`, `just effects`,
  `just public-api`, `just test`, `just py-lint`, `just py-typecheck`, and `just py-test`).
- Goal example, updated existing tests, new hand-written tests, and both extended model
  suites pass.
- `CHANGELOG.md` no longer says the Rust library or Python package does not remember ranks
  yet.
- Hand-back notes record `N obligations, M covered, K uncovered` for this ticket's
  constructs in both specs, with valid reasons for any uncovered item.

## Review

One checkpoint after `just check` is green and before asking to push, following
`.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just test`, `just public-api`, `just effects`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

Quoted outputs are from commit `c28779d`, which merges `main` at `3bcceee`, unless a line names
another commit. The last change to code, tests and docs is `64e918e`. The commit after the merge
changes only this ticket.

- **Baseline:** `just check` at `63fdf2f`, before any edit: "All checks passed and the worktree is
  unchanged."; "230 passed" in the Python tests.
- **Implementation summary:**
  - `record-queue`: the new `rank_memory.rs` has the private trait `RankMemory`, its one
    implementation `RememberEveryKey` and the public `RankMemoryKind`. A queue owns its memory as a
    `Box<dyn RankMemory>`, so `RecordQueue` has no new type parameter, and a clone copies it.
  - `publish` judges a rank against the newest stored version, or else against the remembered rank.
    `end` remembers the rank of each key that leaves, before any consumed payload is dropped. A panic
    in such a drop therefore loses no remembered rank.
  - `record-queue-py`: `rank_memory=` and `remembered_key_count`, as the ticket says. The choice
    crosses to Rust as a string tag, and `None` leaves the default to the core.
- **Team decisions, not the maintainer's:**
  - The constructor is `RecordQueue::with_rank_memory`, not the proposed `with_memory`. Both
    specifications and the Python parameter say `rank_memory`.
  - The trait also requires `UnwindSafe` and `RefUnwindSafe`. Without them the boxed memory would take
    both from `RecordQueue`, which had them before, and no gate checks that. A compile-time test does.
  - Python checks the exact type of `rank_memory`. `isinstance` accepts an object with a false
    `__class__`, and the ticket wants a `TypeError`. An `Enum` with members has no subclasses, so
    nothing valid is refused.
  - The random model runs are longer: 0 to 255 steps in Rust, 96 to 128 in Python. At the old lengths
    neither suite ever raised a remembered rank. Measured at `1742fcc`: 38 raises in 256 Rust runs, 21
    in 200 Python runs. The two tests take about 0.1 s and 1.4 s.
  - The forced edits to the three existing test files went in with the change to `publish`, so that
    `just test` and `just py-test` pass at that commit.
- **Obligation reconciliation:** `just plan-spec` gives 227 for `record-queue` and 208 for
  `record-queue-py`, as the ticket expects. Counted as in `T93` to `T99`, with no new kind of reason.
  - `record-queue`, this ticket's constructs: 47 obligations, 33 covered, 14 uncovered. Counted: each
    ID that names a construct in the ticket's list, and for `RecordQueue` only its fields and
    `remembered_ranks`.
  - `record-queue-py`, this ticket's constructs: 8 obligations, 5 covered, 3 uncovered.

| `record-queue`, uncovered | Reason |
| --- | --- |
| `invariant.RememberedRank.RememberedRankInRange` | The storage cannot express a breach: the rank is an `i64` |
| `rule-failure` 1 of `PublishNewKey`, `DropStalePublish` and `RefusePublishEqualRank` | Guard restates `RecordRankInRange` |
| `rule-failure` 1 to 3 of `ConsumeAckedRecord` and `DeadLetterNackedRecord` | Guard repeats the selection in `EndHeldSet`, the only rule that reaches it |
| `rule-failure.RaiseRememberedRank.2` | Guard restates `RecordAboveRememberedRank` |
| `surface-actor` for `QueueCreation`, `QueueRankMemory` and `QueueAccess` | Surface names no actor |

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `rule-failure.OpenQueue.1` | No caller sees `opening` |
| `surface-actor` for `PyQueueCreation` and `PyQueueAccess` | Surface names no actor |

- **Verification output:** at `c28779d`.

| Command | Exit | Result |
| --- | --- | --- |
| `just test` | 0 | "58 tests run: 58 passed, 0 skipped" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.42%, floor 90% |

  The other commands that "Verification" names are recipes of `just check`. They printed in that run:

| Recipe | Result |
| --- | --- |
| `just public-api` | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just effects` | "the fixture trips every ban exactly once, and pachinko trips none." |
| `just test-doc` | "29 passed; 0 failed" for `record-queue` |
| `just py-lint` | "All checks passed!" and "16 files already formatted" |
| `just py-typecheck` | "All checks passed!" |
| `just py-test` | "242 passed" |

  `just mutants` is a report, not a gate. On `queue.rs` and `rank_memory.rs` at `43e5768`: 90 mutants,
  51 caught, 37 unviable, 1 timeout (endless recursion), 1 missed, which stored the same rank again.
  After `remember` was rewritten, on `rank_memory.rs` at `946a70b`: 9 mutants, 7 caught, 2 unviable.

- **Review record:**
  - The maintainer ruled on 2026-12-31 that an Opus manager, one Opus builder, and Codex, Neon and
    Copilot as reviewers work on this ticket. The maintainer also ruled that it gets three adversarial
    rounds: correctness; architecture and simplicity; and a last one in which each line has to justify
    its existence. This replaces the single checkpoint and the two-round limit in §14.
  - Builder: Claude Code, Claude Opus 5.6. Reviewers: Codex CLI with Sol (`gpt-6.2-sol`, high),
    Antigravity CLI with Gemini Neon (`gemini-4-neon-high`), and GitHub Copilot CLI with Claude Sonnet
    5.5, which only read and ran nothing. Triage: a separate Claude Opus 5.6 session that did not
    write the change.
  - Round 1, correctness, at `1742fcc` (`ai_tmp/review/T102-1/verdicts.md`): 7 findings, 6 of them
    distinct: 4 valid, 2 partly valid. Copilot had none, and three notes. Valid, and high: the test that
    a remembered rank stays until the new record leaves passed with two planted faults. Valid, and low:
    the false `__class__`, and no check that `RankMemoryKind` can be compared. Valid, notes only: one
    obligation was wrongly counted as covered. Partly valid, not changed: the Python model does not
    probe every remembered rank, and no arrival test uses a key that is only remembered. Faults planted
    in the code as it stands fail other tests. Fixed in `78a4b34` and `a04cef3`. Neon checked the fix
    of the high one.
  - Round 2, architecture and simplicity, at `a04cef3` (`ai_tmp/review/T102-2/verdicts.md`): 13
    findings, 10 of them distinct: 2 valid, 1 partly valid, 7 rejected. Valid: each Python queue built
    a second core queue and dropped it, and raising a rank searched the map twice and copied the key.
    Partly valid, and left for the ticket that adds a second memory: a test memory that can forget.
    Rejected, with Sol and Neon agreeing: seven cuts from Copilot, mostly of things that this ticket or
    `just public-api` asks for. Fixed in `9421079` and `946a70b`.
  - Round 3, every line justifies its existence, at `946a70b` (`ai_tmp/review/T102-3/verdicts.md`):
    ledgers of 218 rows (Sol) and 92 rows (Neon), each covering all 17 files. 3 distinct findings, all
    valid. High: the keyword-only test passed if `rank_memory` could be given by position. Low: one Rust
    test repeated the model's, and a changelog line called a lower rank "older". Copilot had no
    findings. Fixed in `3f54026`, `716c4c3` and `64e918e`.
  - In round 3 the triage decided one point against Sol and Neon, who wanted a second call in the
    keyword-only test. `test_on_shed_is_keyword_only` already fails on the fault it would catch.
    Neon then checked every order of the parameters, and found none that gets past both tests.
- **Left for later tickets:**
  - The memory has no limit: it keeps one entry for each key that ever left.
  - `_NativeQueue.__clear__` resets to the default memory, as the ticket says. That needs another look
    once a second memory exists.
