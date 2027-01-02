---
id: T106
title: "Implement Pocket in Rust (crates/pocket) and Python (crates/libpachinko-py)"
status: todo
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
