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
newer publishes while a key is held. On 2026-12-31 the maintainer decided that passing a
`HeldSet` handle to a different Rust `RecordQueue` must be refused by a specification rule
rather than as `HeldSetEnded` (proposed name: `wrong_queue`, `Refusal::WrongQueue`), added
in the first ticket whose Rust API takes a handle—this ticket. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Add the `wrong_queue` rule to both specifications for all core held-set operations, then
implement pulling queued records into a `HeldSet`, inspecting `HeldRecord` views and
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

### Specification edit (commit 1)

- On 2026-12-31 the maintainer decided that passing a handle from another queue needs an
  explicit rule in the core specification first, and doubted `HeldSetEnded`.
- This ticket chooses the name `wrong_queue` (`Refusal::WrongQueue`), checked first before
  `held_set_ended`, changing nothing on either queue.
- In `crates/record-queue/specs/record-queue.allium`, add `wrong_queue` to `enum Refusal`,
  update the four held-set triggers (`PullMore`, `Ack`, `Nack`, `End`) to take the target
  `queue` alongside `held_set` (so `held_set.queue != queue` is expressible), guard their
  existing rules with `held_set.queue = queue`, check the comment above the `Ack`/`Nack`
  "not held" rules saying `record.held_set != held_set` can never happen so it stays true
  under the new guards, add the four refusing rules (`RefusePullMoreWrongQueue`,
  `RefuseAckWrongQueue`, `RefuseNackWrongQueue`, `RefuseEndWrongQueue`), and state on
  `HeldSetAccess` that reading a held set through a queue it does not belong to is also
  refused as `wrong_queue`.
- Scope note for reviewers: those four trigger rules land in the specification here, while
  their code and tests land in `T95` (`End`), `T96` (`PullMore`), and `T97` (`Ack`, `Nack`);
  their `plan-spec` obligations belong to `T95`–`T97`, not `T94`.
- In `crates/record-queue-py/specs/record-queue-py.allium`, update delegated calls to those
  four core triggers to pass `held_set.queue.inner`, and note in `ExceptionHierarchy` that
  `core/Refusal.wrong_queue` is unreachable in Python (because a Python `HeldSet` owns its
  queue) and has no Python exception class. Use the `tend` skill.

### Rust core (`crates/record-queue`)

- Add `HeldSet` (owned handle with no lifetime parameter: carries `token: Arc<()>` and
  per-queue `generation: u64`, `Debug + Clone + Send + Sync`). Implement `PartialEq` and
  `Eq` **by hand** using
  `Arc::ptr_eq(&self.token, &other.token) && self.generation == other.generation`—never
  `#[derive(PartialEq, Eq)]`, because `Arc<()>` compares its `()` contents and makes
  handles from two different queues equal when their generations match.
- Add `HeldView<P>`, `#[non_exhaustive] pub enum Mark { Unsettled }`, and
  `#[non_exhaustive] pub enum PullOutcome<P> { Held { held_set: HeldSet, records: Vec<HeldView<P>> }, NothingHeld }`.
- Add `Refusal::AlreadyHeld` and `Refusal::WrongQueue` to `Refusal`.
- Add `pull(&mut self, limit: Option<i64>) -> Result<PullOutcome<P>, Refusal>` (`P: Clone`),
  `open_held_set(&self) -> Option<HeldSet>`, and
  `held_records(&self, held_set: &HeldSet) -> Result<Vec<HeldView<P>>, Refusal>` (`P: Clone`).
  Following `HeldSetAccess` (updated in commit 1), `held_records` checks `Arc::ptr_eq` and
  returns `Err(Refusal::WrongQueue)` for a handle from another queue.
- `RecordQueue::clone` mints a fresh `Arc<()>` token for the clone and rebinds to it
  everything in the clone that names the open hold: its open `HeldSet` (if any), and each
  held record's reference to that set where records store one (`HeldBelongsToQueue`). So
  handles from the original queue are refused with `Refusal::WrongQueue` on the clone,
  while the handle from `cloned.open_held_set()` works for every operation on the clone.
- Remove the `dead_code` expect on `Record.position`. Order queued and held records by
  `(position, key)` smallest first (Unicode code point / UTF-8 byte order).
- Implement `DeferBehindHeldVersion` and the deferred branch of `Supersede` in `publish`:
  when two versions of a key are both newer than the held one, the waiting version is shed
  at once, the held version stays, and the newest keeps the waiting version's
  `deferred_position`. Judge stale and equal ranks against the newest stored rank, not
  `held_rank`.
- Extend `payloads()` so it yields each stored `P` value inside `RecordQueue` exactly once,
  whatever the internal storage layout (for example, if a held record stores `held_payload`
  and `payload` as two separate `P` copies, yield both so Python's GC sees every owned
  `PyObj` reference).

### Python layer (`crates/record-queue-py`)

- Expose thin `_native` methods for `pull` and `held_views` (mapping `limit <= 0` to
  `Some(0)` and `limit > i64::MAX` to `None`; do not reject `bool`). Do not reuse a type
  name from `record_queue`, `pyo3`, or `std` (such as `HeldSet` or `HeldView`) in
  `crates/record-queue-py/src/`, because `just metrics` treats `X::f()` as an internal call
  whenever the crate defines a type named `X`. Keep Rust unit tests in
  `crates/record-queue-py/src/` above 90% coverage.
- Add `AlreadyHeld(Refusal)` (no built-in parents beyond `Exception`), `Mark`, `HeldSet[T]`,
  `HeldRecord[T]`, `RecordQueue.pull(limit: int | None = None) -> HeldSet[T]`, and
  `RecordQueue.held -> HeldSet[T] | None`.
- `queue.held` must return the exact same `HeldSet` object that `pull()` returned (`is`).
- An empty pull (empty queue or `limit < 1`) returns an already-ended `HeldSet` with
  `len(held) == 0`, `bool(held) is False`, empty iteration, and `queue.held is None`.
- `HeldSet.__iter__` must take its snapshot eagerly when `__iter__` is called (returning an
  iterator over a copied list in `(position, key)` order), not as a generator function whose
  body waits until the first `next()`.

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
- A queue cloned with an open hold: `cloned.held_records` with the clone's own handle
  returns the same views as the original, and publishing on the clone leaves the original
  unchanged.
- Handle identity: `HeldSet` handles from two queues (and across a cloned queue) are `!=`
  and trigger `Refusal::WrongQueue` on `held_records` without changing either queue.
- Two newer publishes while held: the second sheds the waiting version at once, leaves the
  held version untouched, and keeps the waiting version's `deferred_position`.
- Stale and equal ranks while held are judged against the newest stored rank, not
  `held_rank`.
- `queue.held` returns the exact same `HeldSet` object that `pull()` returned (`is`).
- `iter(held)` takes its snapshot eagerly when `iter()` is called (not as a lazy generator).
- Garbage collection: `gc.collect()` collects a queue with cycles through held payloads and
  through deferred payloads.
- Extended `proptest` and `hypothesis` models covering pull and defer, failing under the
  fixed seed unless `pull_opened`, `pull_empty`, `already_held`, `deferred`, and
  `superseded_deferred` are all reached.

## Working from the specifications

Use `allium` to read both specs, `tend` for commit 1, `propagate` with `just plan-spec`
limited to this ticket's constructs, and `weed` at the end. Stop and ask the maintainer if a
spec looks wrong or silent. Put Rust unit tests in the module they test (decision 0009),
Rust integration tests in `crates/record-queue/tests/`, and Python tests in
`crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/specs/record-queue.allium` | add `wrong_queue` refusal and rules for all held-set triggers |
| `crates/record-queue-py/specs/record-queue-py.allium` | pass queue to core held-set triggers; note `wrong_queue` unreachable |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` | `HeldSet`, `HeldView`, `Mark`, `pull`, `defer`, `held_records`, `payloads`, unit & proptest tests |
| `crates/record-queue/tests/` | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` | `_native` pull/held_views bindings and Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export `Mark`, `HeldSet`, `HeldRecord`, `AlreadyHeld` |
| `crates/record-queue-py/python/record_queue/_native.pyi` | stubs for new `_native` methods |
| `crates/record-queue-py/python/record_queue/*.py` | `HeldSet`, `HeldRecord`, `Mark`, `AlreadyHeld`, `RecordQueue.pull`/`.held` |
| `crates/record-queue-py/tests/*.py` | pytest, example, GC, and Hypothesis model tests |
| `CHANGELOG.md` | record T94 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Commit 1: use `tend` for the `wrong_queue` specification edit in both specs; pass
   `just check-specs`.
3. Implement core `HeldSet`, `pull`, `held_records`, `DeferBehindHeldVersion`, and extended
   `payloads()`, removing `Record.position`'s `dead_code` expect.
4. Implement `_native`, Python `HeldSet`/`HeldRecord`/`Mark`/`AlreadyHeld`, tests, GC cycle
   tests, and extended deterministic stateful models.
5. Reconcile obligations with `propagate`, run `weed`, and update `CHANGELOG.md`.
6. Run `just check`, then run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `just check-specs` passes after commit 1, with `wrong_queue` specified on all four core
  held-set triggers and noted unreachable in `record-queue-py.allium`.
- `just check` passes with a clean worktree.
- Hand-back notes record `N obligations, M covered, 0 uncovered` from `propagate` for this
  ticket's constructs in each specification, plus passing Goal example, `WrongQueue`
  (including cloned queue), GC cycle, and stateful model tests reaching every new outcome.

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T94-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T94-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T94-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T94-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T94-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T94-1/findings-breakage.md \
  2> ai_tmp/review/T94-1/log-breakage.txt
```

Sol takes `conformance`; Neon takes `breakage`. An empty findings file is a failed review,
not a clean one; a reviewer that fails leaves its reason in its `log-*.txt` file.

## Verification

- `just check-specs`
- `just test`
- `just public-api`
- `just py-lint && just py-typecheck && just py-test`
- `just check`

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
