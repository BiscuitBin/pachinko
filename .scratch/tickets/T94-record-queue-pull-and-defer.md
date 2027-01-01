---
id: T94
title: "Pull records into a held set, inspect views, and defer publishes while held"
status: done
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

Quoted outputs are from commit `0ee6fe1`, the last change before the pull request, unless a
line names another commit. "Pull request review" below covers the later fixes.

- **Baseline:** `just check` at `9560072`, before any edit: "All checks passed and the
  worktree is unchanged."
- **Implementation summary:**
  - `record-queue`: `pull` hands out queued records in `(position, key)` order and opens a held
    set. `open_held_set` and `held_records` show what is held. The specifications are unchanged.
  - A record keeps the version it handed out. A newer version waits beside it with its own
    position, and a still newer one replaces the waiting one.
  - The queue stores whether a held set is open and builds the `HeldSet` handle when asked, so
    there is no second copy of the token for `clone` to update.
  - `pull` clones every payload before it changes a record. A panic in a payload's `Clone`
    therefore leaves nothing held.
  - `RecordQueue::new` is no longer `const`, because `Arc::new` is not. The team chose this over
    creating the token at the first pull, which adds a state. `const` can come back later without
    breaking a caller.
  - `record-queue-py`: the maintainer ruled on 2026-12-31 that a Python rank must be a real
    `int`. `limit` follows the same rule: it takes `None` or a real `int` of any size. No code of
    an `int` subclass runs while it is read. `AlreadyHeld` has no arguments. `HeldRecord` is read-only.
  - The two publish models now cover pull and defer, so they are renamed `model.rs` and
    `test_model.py`.
- **Obligation reconciliation (`record-queue` and `record-queue-py`):** counted as in `T93`.
  - `record-queue`: 52 obligations, 35 covered, 17 uncovered.
  - `record-queue-py`: 33 obligations, 13 covered, 20 uncovered.
  - The maintainer accepted two more reasons than this ticket allows on 2026-12-31: "part needs"
    a named later ticket, and "no caller sees `opening`". `T97` and `T99` reconcile them all.
  - The team, not the maintainer, chose two more. In one, the storage cannot express a breach,
    or has no such field; the row names the type or field. In another, the guard repeats the
    selection made by the only rule that reaches it.

| `record-queue`, uncovered | Reason |
| --- | --- |
| `enum-comparable.Mark` | Part needs `T97` (`acked` and `nacked`); a `Mark` is compared with itself |
| `value-equality.HeldView` | Part needs `T97` (a second mark); key, rank and payload are tested |
| `entity-relationship.RecordQueue.held_sets` | Part needs `T95` (an ended held set); the open one is tested |
| `projection.RecordQueue.open_held_sets` | Part needs `T95`: no held set can end yet, so nothing is filtered out |
| `entity-fields.HeldSet` | Part needs `T95` (`status` ended); the queue it belongs to is tested |
| `when-presence.Record.held_set`, `when-set.HoldRecord.Record.held_set` | `Record` has no `held_set` field, because at most one held set is open |
| `invariant.Record.HeldBelongsToQueue`, `invariant.Record.HeldBelongsToOpenSet` | The storage cannot express a breach: `Record` has no `held_set` field |
| `invariant.Record.HeldRankInRange` | The storage cannot express a breach: `Version.rank` is an `i64` |
| `rule-failure.DeferBehindHeldVersion.1` | Guard restates `RecordRankInRange`; `i64` makes the failure impossible to write |
| `rule-success.HoldRecord` | Part needs `T97` (`nack_note`); every other field is tested |
| `when-set.HoldRecord.Record.nack_note` | Needs `T97` (`nack_note`) |
| `rule-failure.HoldRecord.1`, `rule-failure.HoldRecord.2` | Guard repeats the selection in `PullOpensHeldSet`, which takes stored, queued records |
| `surface-actor.HeldSetAccess` | Surface names no actor |
| `surface-provides.HeldSetAccess` | Needs `T95` (`End`), `T96` (`PullMore`) and `T97` (`Ack`, `Nack`) |

| `record-queue-py`, uncovered | Reason |
| --- | --- |
| `entity-relationship.PyQueue.holds` | Part needs `T95` (a `HeldSet` with its queue); the open hold is tested |
| `entity-fields.PyHeldSet` | Part needs `T95` (`queue`, `ended_result`) and `T99` (`exit_block`); `records` is tested |
| `invariant.PyHeldSet.CoreQueueMatches` | The storage cannot express a breach: `HeldSet` has no `inner` field |
| `entity-optional.PyHeldSet.inner` | `HeldSet` has no `inner` field, because the core is asked for its open held set |
| `entity-fields.HeldRecord` | Part needs `T97` (`held_set`); key, rank, payload and mark are tested |
| `rule-failure` for `PyPull.1`, `WrapOpenedHeldSet.1`, `WrapOpenedHeldSet.2`, `WrapEmptyPull.1`, `WrapEmptyPull.2` | No caller sees `opening` |
| `rule-success.WrapOpenedHeldSet`, `rule-entity-creation.WrapOpenedHeldSet.1` | Part needs `T95` (`queue`) and `T99` (`exit_block`); the open set and its records are tested |
| `rule-success.WrapEmptyPull`, `rule-entity-creation.WrapEmptyPull.1` | Part needs `T95` (`ended_result`) and `T99` (`exit_block`); the empty set is tested |
| `rule-failure.EmptyPullAnswer.2` | Guard repeats the selection in `WrapEmptyPull`: only it creates an ended set with no core set |
| `surface-actor` for `PyHeldSetAccess`, `HeldRecordAccess` | Surface names no actor |
| `surface-exposure.PyHeldSetAccess` | Part needs `T95` (`Ended`); the count and the records are tested |
| `surface-provides.PyHeldSetAccess` | Needs `T95` to `T97` and `T99` |
| `surface-provides.HeldRecordAccess` | Needs `T97` (`ack`, `nack`) |

  Obligations that `T93` left for a later ticket, outside the counts above:

| Obligation | Now |
| --- | --- |
| `rule-failure.Supersede.4`, `surface-exposure.QueueAccess`, `surface-provides.QueueAccess` | Covered by `model::every_rule_fires_around_an_open_held_set` |
| `surface-provides.PyQueueAccess` | Covered by `test_pull::test_pull_and_defer_example` |
| `rule-success.PyPublish` | Part needs `T95`: the arrival stored while a held set is open; the one stored otherwise is tested |
| `projection.RecordQueue.queued_records` | Part needs `T96`: no pull is accepted while a record is held |
| `entity-fields.RecordQueue` | Part needs `T95` (an ended held set) |
| `entity-fields.Record` | Part needs `T97` (`nack_note`) |
| `entity-fields.PyQueue` | Part needs `T95` (a `HeldSet` with its queue) and `T98` (`on_shed`) |
| `invariant.PyQueue.OpeningHasNoHolds` | No caller sees `opening` |

- **Verification output:** at `0ee6fe1`.

| Command | Exit | Result |
| --- | --- | --- |
| `just test` | 0 | "33 tests run: 33 passed, 0 skipped", and 23 doc tests passed |
| `just public-api` | 0 | "verified libpachinko, pachinko, record-queue and 6 fixture probes (format_version 61)" |
| `just py-lint` | 0 | "11 files already formatted" |
| `just py-typecheck` | 0 | "All checks passed!" |
| `just py-test` | 0 | "53 passed" |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 97.60%, floor 90% |

  `just mutants` for both crates is a report, not a gate: exit 2, 130 mutants, 44 caught, 83
  unviable, 3 missed. The three are the ones `T93` reported: `__len__` fixed to 1, and
  `__traverse__` and `__clear__` as no-ops. The tool does not run `pytest`, which fails on each
  of them when planted in a copy of `0ee6fe1`.

- **Review record:**
  - The maintainer ruled on 2026-12-31 that the seven tickets run in order as stacked pull
    requests, which replaces the pickup rule in §11. The maintainer also ruled that each
    ticket gets three adversarial rounds by both reviewers, which replaces the single
    checkpoint and the two-round limit in §14, and that the reviewers are Codex plus
    whichever of Neon and Opus did not build.
  - Builder: Claude Code, Claude Opus 5.6. Reviewers: Codex CLI with Sol (`gpt-6.2-sol`, high),
    and Antigravity CLI with Gemini Neon (high). Triage: a separate Claude Opus 5.6 session
    that neither wrote nor reviewed the change.
  - Round 1, correctness, at `0ed9117` (`ai_tmp/review/T94-1/verdicts.md`): 12 findings, 10
    distinct: 7 valid, 1 partly valid, 2 rejected. Two changed behaviour: a payload whose `Clone`
    panicked left records held with no open held set, and an `int` subclass could change what
    `limit` meant. The others were an implicit sort key, missing tests and overclaimed
    obligations. Rejected, with both reviewers agreeing: an equality test for `PullOutcome`, which
    is a plain derive and not a specification value; a change to the model for a fault that its
    next check catches; and, in the partly valid finding, tests for `from None`, which changes only
    what a traceback shows. Fixed in `161cb16` and `b1904c2`, and the finders reran their
    reproductions to confirm it.
  - Round 2, architecture and simplicity, at `b1904c2` (`ai_tmp/review/T94-2/verdicts.md`): 5
    findings, all rejected. Merging two helpers on `Record`, and sharing an ordering helper in the
    Rust model, each made the code longer once compiled. Deriving deferral from the ranks would
    move the models away from the rules' own guards. Moving a free function onto `Record` changed
    nothing. Returning early for a limit below 1 saves work only when nothing is held, and `T96`
    needs the general path; Sol still favoured it, and Neon agreed with the rejection.
  - Round 3, every line justifies its existence, at `b1904c2`
    (`ai_tmp/review/T94-3/verdicts.md`): ledgers of 414 rows (Sol) and 130 rows (Neon), each
    covering all 19 files. 7 proposals, 5 valid: two tests cut because the model catches the same
    faults, and three small edits. Rejected, and withdrawn by Neon: cutting the equality test for
    `HeldView`, which has an obligation, and dropping the filter on queued records in `pull`,
    which states the rule. Fixed in `0ee6fe1`.
- **Pull request review:** Copilot reviewed `bac84ba` and made three comments on pull request 142.
  The builder reproduced each one, and all three were valid.
  - The changelog said that any second pull is refused. Fixed in `1d07e14`.
  - A shallow copy of a queue shared its records but not its held set. Copying or pickling a
    `RecordQueue` or a `HeldSet` now raises `TypeError` (`077ed32`).
  - A failure between the core's pull and the Python `HeldSet`, such as a `RecursionError`, left a
    held set that nobody could reach. `_NativeQueue.pull` now returns nothing, and `queue.held`
    builds the set from a new `_NativeQueue.held()` when it has none (`235c755`). The team, not the
    maintainer, chose this over the design above, where `pull` returns the rows and a second lookup
    is banned: `OpenHoldMatchesCore` and `PyQueueAccess` need the held set to stay reachable.
  - Copilot then reviewed `6bf6ab3` and made three more comments: two valid, one partly valid. The
    fix in `235c755` had caused the first two. Code that runs during a pull, such as a signal
    handler or a finalizer, could open a held set that an empty pull then returned as its own, or
    read a held set that the pull then replaced. Both are fixed in `2b26383`.
  - The third was about speed. `pull` now selects the records a limit takes before it sorts them
    (`30bf5fc`). For one record from a million, that took 20 ms instead of 212 ms with keys in no
    particular order, and 24 ms instead of 12 ms with keys in arrival order.
  - `just check` at `30bf5fc`: exit 0, "All checks passed and the worktree is unchanged."; 33 Rust
    tests and 62 Python tests passed, and line coverage is 97.70%. `just mutants` for both crates:
    133 mutants, 46 caught, 84 unviable, and the same 3 missed. The obligation counts are unchanged.
- **Open points:**
  - `T95` must advance `generation`, with a test: nothing can end a held set before then, so it is
    always 0 now. It should also test the position of a record published while a set is open, and
    remove "A held set cannot be released yet" from the changelog. `release` must clear
    `RecordQueue._held`, and a failure between the core's `end` and that step needs care.
    A release that runs during a pull needs the same tests as a pull that does.
  - `T96` must show that a loop over a `HeldSet` takes a snapshot. The copy is made now, but no
    test can see it. A failure after `HeldSet.pull` adds records can lose them in the same way
    as above; `_NativeQueue.held()` can supply them. It should share
    the code in `pull` that selects and sorts.
  - `T97` reads `Deferred.position`, which has a `dead_code` expect until then. It also stores the
    mark and adds `HeldRecord.held_set`. It should test the arrival that the bridge passes for a
    deferred version: a bridge that passed 0 while a set is open would pass every test now.
    It should also decide whether a `HeldRecord` can be copied, and keep the marks if a held set is
    rebuilt: a rebuilt record is always unsettled now.
  - `T98`: a failure after the core accepts a publish can lose the shed version before the caller or
    `on_shed` gets it. The queue stays correct, so this ticket leaves it.
