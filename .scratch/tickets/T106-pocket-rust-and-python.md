---
id: T106
title: "Implement Pocket in Rust (crates/pocket) and Python (crates/libpachinko-py)"
status: done
depends_on: [T105]
parallel_with: []
branch: ticket/t106-pocket-rust-and-python
estimated_size: M
---

# T106: Implement `Pocket` in Rust (`crates/pocket`) and Python (`crates/libpachinko-py`)

## Context

`T104` landed the `pocket` stub crate and `crates/pocket/specs/pocket.allium` alongside
`docs/specs/pachinko.allium`. `T105` scaffolded `crates/libpachinko-py`, wrote
`crates/libpachinko-py/specs/libpachinko-py.allium` with the full Python `Pocket` contract
and canonical session, and extended workspace checks for two Python packages.

On 2027-01-01 the maintainer ruled: a standalone `pocket` crate holds one pocket; each
pocket owns its remembered ranks inside its `RecordQueue` (decision 0041 stands); pocket
state (`queued`, `held`, `idle`) is worked out with only `parked` stored; `EndHold` is one
call (`keep`, `move`, or `park`) answering `queued`, `idle`, or `parked`; no `PocketRecords`
trait is added until a second store exists; a publish that creates or revives a pocket is
one call offering `next_number` and answering how many numbers it used; an out-of-state call
is refused without changing state; and `pocket` derives its error enum with `thiserror`.
Follow `.scratch/tickets/CONVENTIONS.md`.

## Goal

Implement `Pocket<P, N = ()>` in `crates/pocket` wrapping `record_queue::RecordQueue<P, N>`
and expose `libpachinko.Pocket[T]` in `crates/libpachinko-py`, matching
`crates/pocket/specs/pocket.allium` and `crates/libpachinko-py/specs/libpachinko-py.allium`.
Turn the canonical `Pocket` session in `T105` into a passing `pytest` test, verify all six
reachable panicking-drop `HoldEndsWhole` cases, and reconcile every obligation in both
specifications.

## Non-goals

- This ticket does not implement `Board`, `PocketQueue`, `Leases`, clocks, record-name
  checks, shed queues, or `Tick`; later `libpachinko` slices deliver those.
- This ticket does not answer seeing a parked pocket (question 5) or deleting a pocket; both
  stay open.
- This ticket does not add a `PocketRecords` trait, modify `crates/record-queue`, or widen
  `.pre-commit-config.yaml`'s `thiserror-error-enum` exemption.

## Design decisions and constraints

### Rust core (`crates/pocket`)

- **Dependencies and `thiserror` (ruled 2027-01-01):** Add `thiserror` (exact `x.y.z` pin
  with a decision-0007 rationale comment) under `[workspace.dependencies]` in `Cargo.toml`
  (`50fb6b3:Cargo.toml:26–31`). In `crates/pocket/Cargo.toml`, add
  `record-queue = { path = "../record-queue", version = "0.1.0" }` and
  `thiserror = { workspace = true }` under `[dependencies]`, and
  `proptest = { workspace = true }` under `[dev-dependencies]`. Keep `crates/pocket` pure
  `std` with `[lints] workspace = true` (`unsafe_code = "forbid"`), green `just effects`,
  and unchanged `.pre-commit-config.yaml:101–108` (`thiserror-error-enum`).
- **Network steps need maintainer leave:** Adding `thiserror` and editing crate manifests
  changes `Cargo.lock`, so `just lock` (and `just sync` on a cold cache) requires explicit
  maintainer permission (`50fb6b3:Justfile:91–103`).
- **Re-exports:** Re-export
  `pub use record_queue::{HeldView, Mark, PublishOutcome, PublishResult, RankMemoryKind, ShedReason, ShedVersion};`
  from `crates/pocket/src/lib.rs` so `crates/libpachinko-py` depends on `pocket` (plus
  `libpachinko` for `version()`) without adding a direct `record-queue` dependency.
- **Public API contract (`50fb6b3:scripts/check_public_api.py:124–142`):** Define generic
  `Pocket<P, N = ()>` storing `key: String`, `records: RecordQueue<P, N>`,
  `position: Option<i64>`, and `parked: bool`. Keep `P` and `N` generic so tests prove
  `HoldEndsWhole` directly with a panicking `Drop` payload. Every public struct and enum
  implements `Debug`, `Clone`, `Send`, and `Sync` (when `P` and `N` do) with no lifetime
  parameter, and every public item and inherent method carries an asserting Rust doc
  example.
- Derive `is_queued`, `is_held`, and `is_idle` rather than storing a status field (ruled
  2027-01-01):

| State | `parked` | `records.open_held_set().is_some()` | `!records.is_empty()` | `position` |
| --- | --- | --- | --- | --- |
| `queued` | `false` | `false` | `true` | `Some(pos)` |
| `held` | `false` | `true` | `true` | `Some(pos)` |
| `idle` | `false` | `false` | `false` | `None` |
| `parked` | `true` | `false` | either | `None` |

- Define `#[non_exhaustive]` types (`Debug + Clone + PartialEq + Eq`, except
  `PocketCreated`, which has no equality because it owns a `RecordQueue`, and that has
  none):
  - `Place`: `Keep`, `Move(i64)`, `Park`.
  - `PocketFate`: `Queued`, `Idle`, `Parked`.
  - `PocketCreated<P, N = ()>`: `pub pocket: Pocket<P, N>`, `pub used: u8` (always `2`).
  - `PocketPublishResult<P, N = ()>`: `pub outcome: PublishOutcome`,
    `pub shed: Option<ShedVersion<P, N>>`, `pub revived: bool`, `pub used: u8` (`0`, `1`, or
    `2`).
  - `HoldEnded<P, N = ()>`: `pub fate: PocketFate`, `pub shed: Vec<ShedVersion<P, N>>`.
  - `Refusal` (`#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]`):
    `EqualRank`, `RecordNotHeld`, `MarkConflict`, `PocketNotClaimable`, `NotHeld`,
    `NumberOutOfRange`.
- **Single-number counter contract (`next_number: i64` -> `used: u8`):**
  - `Pocket::create(key: String, next_number: i64, record_key: String, rank: i64, payload: P) -> Result<PocketCreated<P, N>, Refusal>`
    (and `with_rank_memory(kind: RankMemoryKind, ...)`): if `next_number == i64::MAX`,
    refuse with `Refusal::NumberOutOfRange` before creating anything (proposed by the team).
    Otherwise construct a fresh `RecordQueue`, place the pocket at `next_number`, publish
    the first record at `next_number + 1`, and return `used: 2`.
  - `Pocket::publish(&mut self, record_key: String, rank: i64, next_number: i64, payload: P) -> Result<PocketPublishResult<P, N>, Refusal>`:
    if `self.position.is_none()` and `next_number == i64::MAX`, refuse with
    `Refusal::NumberOutOfRange` before mutating `self.records` (proposed by the team,
    because a revival with a new key could need `next_number + 1`). Otherwise delegate
    `self.records.publish(record_key, rank, next_number, payload)`. Compute
    `record_used = u8::from(outcome == NewKey || (outcome == Superseded && shed.is_none()))`.
    If `self.position.is_none()` and `outcome != Stale`, revive at
    `next_number + i64::from(record_used)` (which is `next_number + 1` for a new key and
    `next_number` when superseding a waiting record in a parked pocket), clear
    `self.parked`, set `revived = true`, and return `used = record_used + 1`. Otherwise
    return `revived = false` and `used = record_used` (`0` on stale or non-deferring
    supersede; `1` on new key or first deferral).
  - `Pocket::pull(&mut self, limit: i64) -> Result<Vec<HeldView<P>>, Refusal>` (`P: Clone`):
    refuse `PocketNotClaimable` on `idle` or `parked`; when `queued`, call
    `records.pull(Some(limit))` (`limit < 1` returns `[]` and leaves the pocket `queued`);
    when `held`, call `records.pull_more(&held_set, Some(limit))`.
  - `Pocket::ack(&mut self, record_key: &str)` and
    `Pocket::nack(&mut self, record_key: &str, note: Option<N>)`: refuse `NotHeld` when no
    hold is open and delegate with `records.open_held_set()`.
  - `Pocket::end_hold(&mut self, place: Place) -> Result<HoldEnded<P, N>, Refusal>`: refuse
    `NotHeld` when no hold is open, then install a small `Drop` placement guard before
    calling `self.records.end(&held_set)`. Because `RecordQueue::end` updates records,
    remembers ranks, and clears `open` before `drop(consumed)`
    (`50fb6b3:crates/record-queue/src/queue.rs:472–521`), the guard reads
    `self.records.is_empty()` on normal return and on unwind, setting `parked` and
    `position` per all four `EndHold` rules without changing `crates/record-queue`.
- Expose `key`, `position`, `is_parked`, `is_queued`, `is_held`, `is_idle`, `len`,
  `is_empty`, `contains_key`, `remembered_key_count`, `held_records` (`P: Clone`), plus
  GC-traversal helpers `payloads` and `notes` documented as Python-binding helpers outside
  any specification surface.

### Python layer (`crates/libpachinko-py`) and feature-graph checks

- Add `pocket = { path = "../pocket", version = "0.1.0" }` to
  `crates/libpachinko-py/Cargo.toml` (only `pocket`, not `record-queue`).
- In `Justfile`'s `test-doc-default` (`50fb6b3:Justfile:211–220`), add `pocket` and
  `libpachinko-py` to the `record-queue` feature-graph loop (proving neither enables
  `record-queue/testing`), and add a `pocket` feature-graph loop checking `pocket` and
  `libpachinko-py` (proving neither enables `pocket/testing`).
- Follow `50fb6b3:crates/record-queue-py/src/queue.rs`: wrap `Py<PyAny>` in `PyObj`,
  implement `__traverse__` (visiting `payloads()` and `notes()` without cloning) and
  `__clear__` on `_NativePocket`, pass enums as string tags, and raise `_NativeRefusal`
  carrying a refusal tag. Convert `rank`, `next_number`, `position`, and `limit` via
  `cast::<PyInt>()` without running subclass code
  (`50fb6b3:crates/record-queue-py/src/queue.rs:210–228`), rejecting `__index__`-only
  objects with `TypeError` and accepting `pull(limit)` of any integer size.
- Implement every export, signature, dataclass, exception, and check-order row defined in
  `T105`'s contract table (`crates/libpachinko-py/specs/libpachinko-py.allium`), including
  rejecting `Place.MOVE` without `position` and `Place.KEEP`/`Place.PARK` with `position` as
  `TypeError` before checking `NotHeld`. Update `_native.pyi` and add Rust unit tests in
  `crates/libpachinko-py/src/` to maintain the 90% line coverage floor.

## Specification constructs

- **`crates/pocket/specs/pocket.allium`:** Every entity, enum, invariant, rule, refusal, and
  surface guarantee (`Place`, `PocketFate`, `BoardPromises`, `Pocket`,
  `OneRecordQueuePerPocket`, creation/publish/revival, `PullOpensHold`, `PullAddsToHold`,
  `AckHeldRecord`, `NackHeldRecord`, the four `EndHold*` rules, out-of-state and overflow
  refusals, `PocketCreation`, `PocketAccess`).
- **`crates/libpachinko-py/specs/libpachinko-py.allium`:** Every construct defined in `T105`
  for `PyPocket`, integer and UTF-8 checks, call-shape errors, `ExceptionHierarchy`, and
  container inspection.

### Hand-written tests (`docs/reference/testing.md`)

- **Canonical Python session from `T105`:** Turn `T105`'s canonical `Pocket` session
  directly into a `pytest` test without omitting any assertion.
- **Both parked-with-records revival cases (Rust and Python):** Start from a parked pocket
  with two waiting records, `"k1"` at arrival `4` and `"k2"` at `5`, and `next_number = 6`:
  (1) publishing the new key `"k3"` gives it arrival `6`, revives the pocket at `7`, returns
  `used == 2`, and a pull of 3 returns `k1`, `k2`, `k3`; (2) superseding `"k1"` sheds its
  old version, revives the pocket at `6`, returns `used == 1`, and a pull of 2 still returns
  `k1` before `k2`, which shows that `k1` kept arrival `4`.
- **Pocket state table by hand (`a406fa2:docs/specs/pocket.allium:68–72`):** Because
  `status` is not stored, `allium plan` emits no transition test. Test every valid
  transition (`queued -> held`, `held -> queued/idle/parked`, `idle -> queued`,
  `parked -> queued`), `pull(limit <= 0)` keeping `queued`, empty-pocket parking
  (`parked = true`, `position = None`, distinct from `idle`), and every out-of-state
  refusal.
- **Six reachable `HoldEndsWhole` panicking-drop cases (unconditional):** Use a payload
  whose `Drop` panics only on the original (as in
  `a406fa2:prototype/pocket/rust-check/src/panicking_drop.rs`), prove the panic came from
  dropping an acked original, and verify all six reachable cases via `catch_unwind`: `Keep`
  with a different surviving record, `Move(pos)` with a different surviving record, `Keep`
  empty, `Move(pos)` empty, `Park` with a different surviving record, and `Park` empty. In
  every case assert `position`, `is_parked`/`is_queued`/`is_held`/`is_idle`, surviving
  records, and that the acked key's rank is remembered afterwards.
- **Overflow, boundaries, integers, and GC:** Test `next_number == i64::MAX` refused before
  mutating on `create` and on `publish` when `idle` or `parked` (leaving state untouched),
  while succeeding on `queued` or `held`; test `RankOutOfRange` vs `NumberOutOfRange`, `int`
  subclass and `bool` accepted without running subclass code, `__index__`-only rejected as
  `TypeError`, `pull(10**100)` and `pull(-10**100)`, `end_hold` malformed-argument
  `TypeError` preceding `NotHeld`, lone-surrogate check order, and `gc.collect()` freeing
  cycles through held, deferred, and nack-note payloads.
- **Stateful models:** Independent `requires`-based models in Rust (fixed-seed `proptest`,
  `failure_persistence: None`) and Python (Hypothesis `gate` profile) plus explicit witness
  traces.

## Working from the specifications

Use `allium` to read `crates/pocket/specs/pocket.allium` and
`crates/libpachinko-py/specs/libpachinko-py.allium`, and run `propagate` with
`just plan-spec pocket` and `just plan-spec libpachinko-py`. Record
`N obligations, M covered, K uncovered` for each module in the hand-back notes with a
one-line reason per uncovered item. Put Rust unit tests in the module they test (decision
0009), Rust integration tests in `crates/pocket/tests/`, and Python tests in
`crates/libpachinko-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `Cargo.toml`, `Cargo.lock` | Add `thiserror` under `[workspace.dependencies]` (decision 0007); relock via `just lock` (with maintainer leave) |
| `crates/pocket/Cargo.toml`, `src/lib.rs`, `src/*.rs` (new) | Add `record-queue`, `thiserror`, `proptest`; implement `Pocket<P, N>`, re-exports, unwind guard, unit and `proptest` tests |
| `crates/pocket/tests/` (new) | Black-box Rust integration tests and six-case `HoldEndsWhole` panicking-drop tests |
| `crates/libpachinko-py/Cargo.toml`, `src/lib.rs`, `src/*.rs` (new) | Add `pocket` dep, `_NativePocket`, `PyObj`, GC hooks, Rust unit tests |
| `crates/libpachinko-py/python/libpachinko/*.py`, `_native.pyi` | Public Python `Pocket` API matching `T105`, enums, dataclasses, exceptions, stubs |
| `crates/libpachinko-py/tests/*.py` | `T105` canonical session test, state-table, parked-revival, boundary, GC, and Hypothesis model tests |
| `Justfile` | Add `pocket` and `libpachinko-py` to `test-doc-default` feature-graph checks (`record-queue/testing` and `pocket/testing`) |
| `AGENTS.md`, `docs/project/repository-map.md`, `docs/explanation/architecture.md`, `CHANGELOG.md` | Remove "stub" wording for `pocket` and `libpachinko-py` `Pocket`; record `T106` additions |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline
   `just check`).
2. Add `thiserror` to `[workspace.dependencies]`, wire `record-queue`, `thiserror`, and
   `proptest` into `crates/pocket/Cargo.toml`, and wire `pocket` into
   `crates/libpachinko-py/Cargo.toml`; ask the maintainer for leave, then run `just lock`
   (and `just sync` on a cold cache).
3. Implement `crates/pocket` with `#[derive(thiserror::Error)]` on `Refusal`, re-exports of
   `record-queue` signature types, the `Drop` placement guard, unit tests, `proptest` model,
   and all six panicking-drop `HoldEndsWhole` tests.
4. Implement `_NativePocket`, `python/libpachinko/`, `Justfile`'s `test-doc-default`
   feature-graph checks, `T105`'s canonical session test, and all boundary, GC, and
   Hypothesis model tests.
5. Reconcile every obligation in `pocket.allium` and `libpachinko-py.allium` with
   `propagate`, update the listed docs and `CHANGELOG.md` (keeping `AGENTS.md` under 300
   words), run `just check`, and run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `crates/pocket` derives `thiserror::Error` on `Refusal` (with `.pre-commit-config.yaml`
  unchanged), re-exports `record-queue` signature types, passes `just effects` and
  `just public-api`, and `crates/libpachinko-py` depends on `pocket` without a direct
  `record-queue` dependency.
- `test-doc-default` verifies that neither `pocket` nor `libpachinko-py` enables
  `record-queue/testing`, and neither enables `pocket/testing`.
- All six reachable `HoldEndsWhole` panicking-drop cases pass, verifying placement,
  surviving records, and remembered ranks after unwind.
- `T105`'s canonical Python session, both parked-with-records revival cases, `i64::MAX`
  overflow refusals, integer/UTF-8/malformed-`end_hold` precedence tests, GC cycle tests,
  and both stateful models pass, and `just check` passes with a clean worktree.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for both
  `pocket` and `libpachinko-py`, with a valid reason for any uncovered item, and listed docs
  and `CHANGELOG.md` no longer describe `pocket` as a stub.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T106-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, `just test`, `just effects`, `just public-api`, `just test-doc-default`,
`just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

Quoted outputs are from commit `f2e4ba6`, unless a line names another commit. The commits after it
change only this ticket.

- **Baseline:** `just check` at `ef815f0`, before any edit: "All checks passed and the worktree is
  unchanged."
- **Commits**, from `0d397e7`: `d63e28f` and `72e329b` (the pocket and its model), `327542d` and
  `579c955` (Python and its model), `f950599` (`test-doc-default`), `5017887` (handbook), `6cd04b8`
  (gaps in the tests, found by planting faults), `2335c84`, `7b76522` and `f2e4ba6`
  (findings of the three reviews, in that order).

### Allowed by the maintainer on 2027-01-01, by question dialog

- One run of `just lock` and `just sync`, with `thiserror` `2.0.31`. `Cargo.lock` gained `thiserror`,
  `thiserror-impl` and the dependency lists of `pocket` and `libpachinko-py`. No version moved.
- Two sentences in decision `0043`, which is outside "Files touched". This ticket made them untrue.
- `NewRecord` in the Rust interface (see below).
- Three review rounds, in place of the one checkpoint that this ticket names.

### Three builds

The maintainer asked for a rebuild after the first complete build. The second changed two things
inside. Asked whether that was enough, the maintainer chose to start from an empty file. The third
build is the one here. It keeps the specifications, the public interface and the tests of the first
build. Later commits add tests, and `f2e4ba6` takes out five that only repeated what the two models
check. The first two builds are not pushed.

| | First | Second | Third |
| --- | --- | --- | --- |
| Stored, beside the key and the records | a position or none, and `parked` | the last number, and `parked` | the last number, or none while parked |
| A payload panics at the end of a hold | a `Drop` guard places the pocket | the place is set before the records change | as in the second |
| A refusal reaches Python as | a tag, which a table in Python turns into a class | a class defined in Rust | a class defined in Python, looked up by name |
| Lines of code, without tests and comments | 760 | 722 | 705, six of them for `__clear__`, which the others lack |

### Differences from this ticket

- **`NewRecord`.** The ticket's `with_rank_memory` has six parameters, and `just metrics` allows five.
  The key, the rank and the payload are now one value, `NewRecord::new(key, rank, payload)`. There is
  one constructor, `Pocket::create(key, next_number, record, rank_memory)`, with an optional rank
  memory as in the rule, and `publish(record, next_number)`. Python does not change.
- **Names.** `PocketPublishResult` is `PocketPublished`, as in `pocket.allium`. `PublishResult` is not
  exported again, because no signature of `pocket` has it.
- **`PyPocket`** is the Python `Pocket`: the specification has no such entity. `OneObjectPerPocket` and
  `LostAnswer` are tested too.
- **Dependencies.** Each came with the first code that uses it, because the `deps-unused` hook refuses
  an unused one.
- **`test-doc-default`.** Its loops were copies of each other, and `pocket` needed a third. They are
  one function now.

### Choices of the team, not the maintainer's

- **No `parked` field.** The ticket stores a position or none, and `parked`. `Pocket` stores one
  number, or none while it is parked, and works out the position and the four states from that and its
  records. An idle pocket keeps its last number inside and does not show it.
- **No guard at the end of a hold.** The ticket asks for a small `Drop` guard. `end_hold` sets the
  place before the record queue changes the records, so a payload that panics leaves nothing to
  repair.
- **Exceptions.** The ticket asks for a `_NativeRefusal` that carries a tag. The bridge raises the
  classes of `_exceptions.py` themselves. It does not use `import_exception!` of PyO3, which panics if
  the import fails. Here a failed lookup raises its own error, and the pocket is unchanged. Outcomes,
  reasons, marks, places and fates still cross as tags.
- **One Rust test for the bridge.** It runs the Python tests of the package on the module of its own
  build, and the 114 lines of Rust tests that called the private native object are gone. The coverage
  floor then counts what the public `Pocket` runs, `__traverse__` and `__clear__` included. The cost:
  a failure shows as one Rust test, with the report of `pytest` in its output. `just test` and
  `just coverage` now run the Python tests too, which takes about 0.6 s each. `record-queue-py` keeps
  its own way. The smoke test stays out, because it asks for the installed package. The test ignores
  `PYTEST_ADDOPTS`, which could leave tests out.
- **Refusals.** `Refusal` is one flat enum. The reasons of the record queue that are about which held
  set is open map to `NotHeld`, and no caller meets them: a pocket passes only its own open held set.

### Limits

- A `TypeError` for a `record_key` or a `rank` in `create` or `publish` does not name the argument. Its
  text is the usual one, such as "'int' object is not an instance of 'str'", but its note says "while
  processing 'record'", because the two cross to Rust with the payload as one tuple.
- Python code that runs in the middle of a call finds the pocket in use, and a call or a property of the
  same pocket then raises PyO3's `RuntimeError`. This was seen with the finalizer of an acked payload
  that reads the pocket during `end_hold`: "Already mutably borrowed". The `end_hold` itself was
  complete. A signal handler that runs while the bridge makes an exception should get the same error;
  that was not tested.

### Obligations

- `pocket`: 69 obligations, 65 covered, 4 uncovered.
- `libpachinko-py`: 58 obligations, 56 covered, 2 uncovered.

| Uncovered | Reason |
| --- | --- |
| `surface-actor` for `PocketCreation`, `PocketAccess`, `PyPocketCreation`, `PyPocketAccess` | Surface names no actor |
| `rule-failure.EndHoldMovesPocket.3` | The type cannot express a breach: `Place::Move` holds its position |
| `invariant.OneRecordQueuePerPocket` | The storage cannot express a breach: a `Pocket` owns its `RecordQueue` by value |

The planner lists nothing for a guarantee. These have tests of their own:

| Guarantee | Test |
| --- | --- |
| `HoldEndsWhole` | `hold_ends_whole.rs`, all six cases |
| `HeldRecordsOldestFirst`, `RecordOrder` | `pocket.rs`, `test_session.py`, both models |
| `MovesOnlyWhenTold` | both models, after every step |
| `NoEffects` | `just effects` |
| `PythonNames`, `PythonSignatures`, `ExceptionHierarchy`, `OneObjectPerPocket` | `test_pocket.py` |
| `ArgumentTypes` | `test_arguments.py` |
| `PythonAnswers`, `ContainerInspection` | `test_pocket.py`, `test_model.py` |
| `LostAnswer` | `test_lost_answer.py` |

Not covered in `LostAnswer`: a failure in native code after the pocket has changed. Only memory can
run out there, and the specification excludes that. The advice to go on from `position + 1` after a
move is arithmetic, and has no test.

### Verification

| Command | Exit | Result |
| --- | --- | --- |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.38%, and 96.83% for the bridge |
| `just test`, in it | 0 | "77 tests run: 77 passed, 0 skipped"; one of them runs 114 Python tests |
| `just test-doc-default`, in it | 0 | 29 doc examples of `pocket`; no `testing` feature is on |
| `just public-api`, in it | 0 | "verified libpachinko, pachinko, record-queue, pocket and 6 fixture probes" |
| `just effects`, in it | 0 | passed |
| `just check-specs`, in it | 0 | 1, 2 and 3 files, each "0 errors, 0 warnings, 0 info, 0 findings, 0 unreadable: passed" |
| `just py-test`, in it | 0 | "242 passed" (`record-queue-py`) and "115 passed" (`libpachinko-py`) |
| `just check-agents`, in it | 0 | `AGENTS.md` has 234 words |

**Faults were planted in scratch copies** to see the tests fail. The tests are those of `f2e4ba6`,
unless a line names another commit:

- `just mutants --package pocket`: "60 mutants tested in 54s: 46 caught, 14 unviable".
- 15 faults by hand in `pocket`: 15 caught.
- 16 faults by hand in the bridge, the Python package and `pocket`, with the Python tests: 16 caught.
  23 others were caught with the tests of `327542d`, and were not planted again.
- The faults of the first review: a failed lookup of an exception that panics, each of the 17 field
  names of the answers changed, a `__traverse__` that skips the notes, a `__clear__` that does nothing,
  a number checked before a broken record key, and `place` and `rank_memory` taken by their `.value`:
  all caught.
- The one Rust test, with a Python test that fails: it fails, also with `PYTHONOPTIMIZE=1` and with
  `PYTEST_ADDOPTS=--collect-only`. At `7b76522` it passed with either setting. At that commit it also
  failed, with the report of `pytest`, for a test file that does not load, for no test selected, and
  for `version` missing from the module.
- One fault cannot be seen: ignoring `rank_memory`. `EveryKey` is both the only kind and the default.
- `testing` turned on in each of four manifests, for the function in `test-doc-default`: exit 1 each
  time, with the name of the package and the library.

The random walk of the Python model fails if its 200 examples miss one of the 27 rules.

### Reviews

Three rounds, in place of the one checkpoint of §14, as the maintainer allowed: correctness;
architecture and simplicity; and every line of the diff. Builder: Claude Code, Claude Opus 5.6.
Triage: a separate Claude Opus 5.6 session that neither wrote nor reviewed the change. Sol and Neon
judged each other's findings and Copilot's in each round, and started the first and the third with
an empty context.

| Reviewer | Model | Round 1 | Round 2 | Round 3 |
| --- | --- | --- | --- | --- |
| Codex CLI (Sol) | `gpt-6.2-sol`, high | conformance | simpler code | a ledger of every line |
| Antigravity CLI (Neon) | Gemini Neon, high | breakage, with planted faults | architecture | a ledger of every line |
| GitHub Copilot CLI | Claude Sonnet 5.5, by reading only | its own `/review` | needless code | its own `/review` |

A first round on the second build was stopped when the maintainer asked for the third. What it had
found about the tests, which stayed, is fixed in `6cd04b8`.

Round 1, at `7881668` (`ai_tmp/review/T106-1/verdicts.md`): ten findings. Nobody found a sequence of
calls after which the pocket differs from `pocket.allium`.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| B1: the test of a refusal near the recursion limit never reached the lookup of the exception | high | Valid. A test now makes the lookup fail |
| B2: seven field names of the answers could change unnoticed | high | Valid. All are asserted, in order |
| C1, B3, Copilot 2: a cycle through the native object alone leaked | high (Sol), then medium | Valid. `__clear__` added, as this ticket asks |
| B4: after a reload of `_exceptions`, a refusal is no longer the public class | medium | Valid in part, low. No change: nothing promises that, and the enums behave the same |
| C2: a create with a broken key and a number out of range was untested | medium | Valid. Added |
| B5: an object with a fitting `.value` was not tried for `place` and `rank_memory` | low | Valid. Added |
| C3: `PublishResult` is not exported again | low | No change. All three reviewers prefer it so |
| C4: a finalizer that reads its pocket during `end_hold` gets `RuntimeError` | low | Valid. Stated under "Limits" |
| Copilot 1: the comment above `test-doc-default` named one library of three | low | Valid. Corrected |
| Copilot 3: the models do not offer the last number in line | low | No change. Two other tests do |

Neon planted its faults again at `cfef948`, and B1, B2 and the leak are settled.

Round 2, at `cfef948` (`ai_tmp/review/T106-2/verdicts.md`): nobody wants the parts divided differently.

| Proposal | Verdict and reason |
| --- | --- |
| Neon 1: one Rust test that runs the Python tests, in place of the bridge's own | Accepted. See "Choices of the team" |
| Sol S2: one loop for the four commands in `test-doc-default` | Accepted |
| Sol S1, Copilot 1: fold or cut one Rust test | Falls away with Neon 1 |
| Neon 2: separate arguments for `publish` in the bridge | Rejected. Only the note of a `TypeError` gets better, and `create` cannot follow |
| Neon 3: translate refusals in Python | Rejected. 37 lines more. Sol and Neon would keep the present form |
| Copilot 2, 3: one helper, and one sentence in two files | No change. All three would keep them |

Round 3, at `44acc00` (`ai_tmp/review/T106-3/verdicts.md`): both ledgers keep every line of the
production code, and Copilot has no finding.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| R3-1: the one Rust test could pass with `PYTHONOPTIMIZE=1` or `PYTEST_ADDOPTS=--collect-only` | high | Valid. It fails now. Sol checked it at `6ac6a17` |
| Five tests that only repeat the models, and one arm that nothing reaches | low | Cut |
| Eight rows for `create` ran once for each of three states | low | Valid. They have a test of their own |
| A count in these notes was out of date | low | Valid. Taken out |

The tests of the first build, as they were at `e44d774`, also pass on the code of `6ac6a17`: 21 in Rust
and 66 in Python.
