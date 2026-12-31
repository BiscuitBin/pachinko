---
id: T94
title: "Pull records into a held set, inspect views, and defer publishes while held"
status: todo
depends_on: [T93]
parallel_with: []
branch: ticket/t94-record-queue-pull-and-defer
estimated_size: M
---

# T94: Pull records into a held set, inspect views, and defer publishes while held

## Context

`T93` implemented queue creation, publishing onto queued records, and membership checks.
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` govern holding records and deferring
newer publishes while a key is held. No operation in this ticket takes a `HeldSet` handle
yet; the `wrong_queue` specification edit lands in `T95` alongside `end`. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement pulling queued records into a `HeldSet`, inspecting `HeldRecord` views and
`queue.held`, empty pulls, and publishing onto held or deferred keys. No `release` or `end`
method exists yet: a queue with an open hold intentionally stays open until `T95` adds
release, so do not add a temporary release.

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
empty = q.pull()
assert len(empty) == 0 and not empty and list(empty) == [] and q.held is None

q.publish("b", rank=1, payload="b1")
q.publish("a", rank=1, payload="a1")
held = q.pull(limit=1)
assert q.held is held and len(held) == 1 and bool(held)
(rec,) = list(held)
assert (rec.key, rec.rank, rec.payload, rec.mark) == ("b", 1, "b1", rq.Mark.UNSETTLED)

d1 = q.publish("b", rank=2, payload="b2")
assert d1 == rq.Published(rq.Outcome.SUPERSEDED, None)
d2 = q.publish("b", rank=3, payload="b3")
assert d2 == rq.Published(
    rq.Outcome.SUPERSEDED, rq.Shed("b", 2, "b2", rq.ShedReason.SUPERSEDED, None)
)
assert rec.rank == 1 and rec.payload == "b1"  # held view unchanged
# q.pull() raises AlreadyHeld; q.publish("b", rank=3, ...) raises EqualRank
```

## Non-goals

- Ending or releasing a hold (`T95`), `held.pull` / `pull_more` (`T96`), `ack` / `nack`
  (`T97`), `on_shed` (`T98`), or `with` blocks (`T99`).

## Design decisions and constraints

### Rust core (`crates/record-queue`)

- Add `HeldSet` (owned handle with no lifetime parameter: carries `token: Arc<()>` and
  per-queue `generation: u64`, `Debug + Clone + Send + Sync`). Implement `PartialEq` and
  `Eq` **by hand** using
  `Arc::ptr_eq(&self.token, &other.token) && self.generation == other.generation`—never
  `#[derive(PartialEq, Eq)]`, because `Arc<()>` compares its `()` contents and makes
  handles from two different queues equal when their generations match.
- `pull` returns the handle and `open_held_set` returns it again, because the
  specification's `Held` answer names the held set and `QueueAccess` relates the queue to
  its open one. `T95` to `T97` take it as an argument. Returning it now keeps `pull`'s
  signature the same in `T95`.
- Add `HeldView<P>`, `#[non_exhaustive] pub enum Mark { Unsettled }`,
  `#[non_exhaustive] pub enum PullOutcome<P> { Held { held_set: HeldSet, records: Vec<HeldView<P>> }, NothingHeld }`,
  and `Refusal::AlreadyHeld`.
- Add `pull(&mut self, limit: Option<i64>) -> Result<PullOutcome<P>, Refusal>` (`P: Clone`),
  `open_held_set(&self) -> Option<HeldSet>`, and
  `held_records(&self) -> Vec<HeldView<P>>` (`P: Clone`). `held_records(&self)` lists the
  queue's held records in `(position, key)` order. It serves both `RecordQueue.held_records`
  and the records that `HeldSetAccess` exposes: at most one held set is open
  (`AtMostOneOpenHeldSet`), every held record belongs to it (`HeldBelongsToOpenSet`), and an
  ended set has none (`EndedHasNoHeldRecords`).
- Records store no handle field (`AtMostOneOpenHeldSet` guarantees a held record belongs to
  the sole open hold). `RecordQueue::clone` mints a fresh `Arc<()>` token and updates the
  clone's `open_held_set` (if any) to carry it.
- Remove the `dead_code` expect on `Record.position`. Order queued and held records by
  `(position, key)` smallest first (Unicode code point / UTF-8 byte order).
- Implement `DeferBehindHeldVersion` and the deferred branch of `Supersede` in `publish`:
  judge stale and equal ranks against the newest stored rank (not `held_rank`), and keep
  the waiting version's `deferred_position` when a second newer publish supersedes it.
- Extend `payloads()` so it yields each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout.

### Python layer (`crates/record-queue-py`)

- Follow `T93`'s bridge convention: `_NativeQueue` stores no handle and passes none to
  Python; from `T95` on it asks the core for `open_held_set()` (so there is never a
  second copy of the open hold that can disagree with the core). Expose
  `_NativeQueue.pull(limit)` returning an ordered list of `(key, rank, payload)` tuples
  (`[]` means nothing held; map `limit <= 0` to `Some(0)` and `limit > i64::MAX` to
  `None`). Do **not** add `_native.held_views`. Add Rust unit tests in
  `crates/record-queue-py/src/` for reachable conversions and any gap needed to hold the
  workspace 90% coverage floor across `crates/*/src/**`.
- Add `AlreadyHeld(Refusal)` (no built-in parents beyond `Exception`), `Mark`, `HeldSet[T]`,
  `HeldRecord[T]`, `RecordQueue.pull(limit: int | None = None) -> HeldSet[T]`, and
  `RecordQueue.held -> HeldSet[T] | None` (`queue.held is held` while open; `None` on empty
  pull).
- Python `HeldSet` stores one canonical `HeldRecord` per key (`OneHeldRecordPerKeyPerHold`)
  in pull order (rising Python arrivals match `(position, key)` order). `HeldSet.__iter__`
  takes its snapshot eagerly at `__iter__` (shallow copy of its list, not a lazy generator;
  proved in `T96`).

## Specification constructs

- **`record-queue`:** `Mark`, `HeldView`, `RecordQueue.held_records`,
  `RecordQueue.held_sets`, `RecordQueue.open_held_sets`, `RecordQueue.AtMostOneOpenHeldSet`,
  `RecordQueue.HeldRecordsNeedOpenSet`, `HeldSet`, `HeldSet.held_records`,
  `HeldSet.OpenHasHeldRecords`, `Record.held_set`, `Record.held_rank`,
  `Record.held_payload`, `Record.mark`, `Record.deferred_position`, `Record.HeldRankInRange`,
  `Record.HeldVersionNotNewer`, `Record.HeldBelongsToQueue`, `Record.HeldBelongsToOpenSet`,
  `Record.HeldCopiesAgree`, `Record.DeferredHasArrivalPosition`,
  `Record.OnlyDeferredHasArrivalPosition`, `PullOpensHeldSet`, `PullFindsNothing`,
  `RefusePullAlreadyHeld`, `HoldRecord`, `DeferBehindHeldVersion`, `HeldSetAccess`,
  `HeldRecordsOrderedByPosition`, `take_ordered`, `held_views`.
- **`record-queue-py`:** `PyQueue.holds`, `PyQueue.open_holds`, `PyQueue.AtMostOneOpenHold`,
  `PyQueue.OpenHoldMatchesCore`, `PyHeldSet`, `PyHeldSet.inner`, `PyHeldSet.records`,
  `PyHeldSet.OpenHasCoreHeldSet`, `PyHeldSet.OpenMatchesCoreOpen`,
  `PyHeldSet.CoreQueueMatches`, `PyHeldSet.OpenRecordsMatchCore`, `OnePyHeldSetPerCore`,
  `HeldRecord`, `OneHeldRecordPerKeyPerHold`, `PyPull`, `WrapOpenedHeldSet`,
  `WrapEmptyPull`, `EmptyPullAnswer`, `PyHeldSetAccess`, `HeldRecordAccess`,
  `HeldSetInspection`, `held_records_for`.

### Hand-written tests (`docs/reference/testing.md`)

- `limit` boundary values: `None`, `0`, `-1`, `i64::MIN`, `1`, larger than queue size, and
  Python `10**100`.
- `AlreadyHeld` fires whenever a hold is open, even if `limit < 1` or no records are queued.
- Rust ordering: ties at equal arrival broken by Unicode code point, and falling/negative
  arrivals place records ahead of earlier ones.
- Handle identity: `open_held_set()` equals the handle from `pull`, and handles from two
  queues—or from a queue and its clone—are not equal.
- Two newer publishes while held: the second sheds the waiting version at once, leaves the
  held version untouched, and keeps the waiting version's `deferred_position`.
- Stale and equal ranks while held are judged against the newest stored rank, not
  `held_rank`.
- `queue.held` returns the exact same `HeldSet` object that `pull()` returned (`is`).
- Garbage collection: `gc.collect()` collects a queue with cycles through held payloads and
  through deferred payloads.
- Extend the Rust and Python `requires`-based models with pull and defer, running bounded
  fixed-seed generated traces plus explicit witness cases through the same assertions.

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
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `HeldSet`, `HeldView`, `Mark`, `pull`, `defer`, `held_records`, `payloads`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` `pull` binding and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `Mark`, `HeldSet`, `HeldRecord`, `AlreadyHeld` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stub for `_native` `pull` |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSet`, `HeldRecord`, `Mark`, `AlreadyHeld`, `RecordQueue.pull`/`.held` |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC, and Hypothesis model tests |
| `CHANGELOG.md` | record T94 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Implement core `HeldSet`, `pull`, `held_records`, `DeferBehindHeldVersion`, and extended
   `payloads()`, removing `Record.position`'s `dead_code` expect.
3. Implement `_native` `pull`, Python `HeldSet`/`HeldRecord`/`Mark`/`AlreadyHeld`, tests,
   GC cycle tests, and extended models.
4. Reconcile this ticket's obligations with `propagate` and update `CHANGELOG.md`.
5. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check` passes with a clean worktree, and all Goal, hand-written, and model tests
  above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in each spec (with valid reasons for any uncovered item).

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T94-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
