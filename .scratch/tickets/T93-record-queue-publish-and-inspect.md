---
id: T93
title: "Create record queues, publish versions, and inspect membership"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t93-record-queue-publish-and-inspect
estimated_size: M
---

# T93: Create record queues, publish versions, and inspect membership

## Context

`crates/record-queue` and `crates/record-queue-py` are stubs exporting only `version()`.
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` define their behaviour. On 2026-12-31
the maintainer approved the seven-slice series (`T93`–`T99`), ruled that Rust ranks are
`i64` only (so only Python raises `RankOutOfRange`), ruled that `Refusal` writes `Display`
and `std::error::Error` by hand (narrowing `thiserror-error-enum` to skip
`crates/record-queue/` only), and approved adding `proptest` and `hypothesis` with leave to
run `just lock` and `just sync` here. Follow `.scratch/tickets/CONVENTIONS.md`.

## Goal

Update both specifications for the `i64`-rank ruling, then implement the first vertical slice:
creating a queue, publishing versions (new key, supersede on queued keys, stale), handling
publish refusals, and inspecting membership (`len`, `in`). After this ticket merges, the
operations it introduces match both specifications (`T94`–`T99` add the rest),
deterministic stateful property tests start in both Rust and Python, and the repository docs
no longer call these two crates stubs.

A Python caller can run this example (turn it into a `pytest` test):

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
assert len(q) == 0
assert "k1" not in q

r1 = q.publish("k1", rank=1, payload="v1")
assert r1 == rq.Published(rq.Outcome.NEW_KEY, None)
assert len(q) == 1 and "k1" in q
assert 123 not in q and "\ud800" not in q  # type: ignore

r2 = q.publish("k1", rank=3, payload="v3")
assert r2 == rq.Published(
    rq.Outcome.SUPERSEDED, rq.Shed("k1", 1, "v1", rq.ShedReason.SUPERSEDED, None)
)
r3 = q.publish("k1", rank=2, payload="v2")
assert r3 == rq.Published(rq.Outcome.STALE, rq.Shed("k1", 2, "v2", rq.ShedReason.STALE, None))
# EqualRank for rank=3, RankOutOfRange for rank=2**63, UnicodeEncodeError for "\ud800"
```

## Non-goals

- Pulling, `HeldSet`, `HeldRecord`, `release`, `ack`, `nack`, `with` blocks, or `on_shed`
  (`T94`–`T99`).
- Changing `docs/specs/pachinko.allium` (it keeps its own `rank_out_of_range`).

## Design decisions and constraints

### Specification edit (commit 1)

- In `crates/record-queue/specs/record-queue.allium`, remove `rank_out_of_range` and
  `RefusePublishRankOutOfRange`. **Keep** `requires: queue.valid_rank(rank)` on the five
  publish rules as the input domain precondition (with one sentence noting that Rust
  enforces it via `i64` while wider wrappers refuse first), so both range invariants hold.
- In `crates/record-queue-py/specs/record-queue-py.allium`, add `rank_out_of_range` to
  `PyRefusal`, guard `PyPublish` with `py_queue.inner.valid_rank(rank)` after
  `is_utf8_string`, add `RefusePublishRankOutOfRange` (spending no arrival, changing
  nothing; widen `PyRefused` in Vocabulary to optional identifying arguments like
  `core/Refused`), and move `RankOutOfRange` under `PyRefusal` in `ExceptionHierarchy`. Use
  the `tend` skill.

### Rust core (`crates/record-queue`)

- Define generic `RecordQueue<P, N = ()>` with `Default`, `new()`,
  `publish(&mut self, key: String, rank: i64, arrival: i64, payload: P) -> Result<PublishResult<P, N>, Refusal>`,
  `len()`, `is_empty()`, `contains_key(&str)`, `keys()`, and `payloads()`.
- Document `payloads()` as a GC-traversal helper for Python bindings outside any
  specification surface, yielding each stored `P` reference once. Keep `version()`, and
  update `crates/record-queue/src/lib.rs`'s crate doc (remove "will define").
- Use `BTreeMap` (`crates/record-queue/clippy.toml` bans `HashMap` and `HashSet`). Store
  `PhantomData<N>` on `RecordQueue` until `T97` adds `nack_note`.
- Annotate `Record.position` with
  `#[cfg_attr(not(test), expect(dead_code, reason = "read by pull in T94"))]` so both
  library and test `clippy` builds pass.
- Define one `#[non_exhaustive] pub enum Refusal` with hand-written `Display` and
  `std::error::Error` (`record-queue` keeps no shipped dependency). Narrow
  `.pre-commit-config.yaml`'s `thiserror-error-enum` hook to exclude `crates/record-queue/`
  only; put the rationale in `docs/decisions/0039-rules-live-in-checks.md` and a short scope
  note in `docs/reference/quality-gates.md`. Add only variants emitted in this slice
  (`EqualRank` on `Refusal`; `Superseded`, `Stale` on `ShedReason`).
- Every public item in `crates/record-queue` (`RecordQueue`, enums, value structs, and
  inherent methods) must satisfy `scripts/check_public_api.py` (`Send`, `Sync`, `Clone`, no
  lifetime parameter, asserting doc example) and workspace lints (`Debug`,
  `#[non_exhaustive]`). Implement `PartialEq` and `Eq` on enums and value types
  (`ShedVersion`, `PublishResult`).

### Python layer (`crates/record-queue-py`)

- Follow decision 0041: `_native` is a thin PyO3 bridge exposing `_NativeQueue` and
  `version()`; `python/record_queue/` owns `RecordQueue[T]`, `Outcome`, `ShedReason`,
  frozen dataclasses `Shed[T]` and `Published[T]`, keyword-only
  `publish(key: str, *, rank: int, payload: T)`, and this slice's exceptions
  (`RecordQueueError`, `Refusal`, `RankOutOfRange`, `EqualRank`, with no built-in parents
  beyond `Exception`).
- **Bridge convention (used by `T93`–`T97`):** `_native` returns outcomes and shed reasons as
  string tags and raises one private `_native` exception carrying a string code on refusal;
  Python maps codes to its enums and `Refusal` subclasses. In Rust matches on
  `#[non_exhaustive]` core enums, the `_` arm raises `PyRuntimeError` (using `Display` text
  for unexpected `Refusal` variants and a fixed message for unexpected outcome, reason, or
  mark variants—no extra `Display` impls needed; workspace lints ban `unreachable!()`).
  Validate key UTF-8 before converting `rank` (`Bound<'_, PyAny>`), so a surrogate key with
  a huge rank raises `UnicodeEncodeError` first.
- Wrap `Py<PyAny>` in a private `PyObj(Py<PyAny>)` whose `Clone` calls
  `Python::attach(|py| Self(self.0.clone_ref(py)))`. Implement `__traverse__` (visiting
  every stored reference via `payloads()` without cloning, because `Python::attach` panics
  inside `__traverse__`) and `__clear__` on `_NativeQueue`.
- If `just metrics` reports a path collision against a local type name in
  `crates/record-queue-py/src/`, qualify the external path or rename the local type.
- Add Rust unit tests (`Python::attach`) in `crates/record-queue-py/src/` for reachable
  bridge conversions and any line needed to keep the workspace 90% coverage floor across
  `crates/*/src/**`.

### Dependencies, test caches, and determinism

- Add `proptest` (`default-features = false, features = ["std"]`) under
  `[workspace.dependencies]` in `Cargo.toml` with a decision-0007 note, wire it in
  `crates/record-queue/Cargo.toml`, and pin `hypothesis` in `pyproject.toml`. Do not add
  `proptest-state-machine` (not approved): generate operation sequences with plain
  `proptest` (`Vec<Op>`). Maintainer leave (2026-12-31) covers `just lock` and `just sync`
  here.
- Keep the worktree clean under `just check`: set `proptest` `failure_persistence: None`;
  in `Justfile` `py-test`, set `HYPOTHESIS_STORAGE_DIRECTORY` under `target/` (because
  `database=None` alone still writes `.hypothesis/unicode_data/` and `constants/`) and
  forward `*args` to `pytest` (unchanged with no args); in
  `crates/record-queue-py/tests/conftest.py`, set `database=None`, `derandomize=True`, and
  bounded `max_examples`.
- In Rust, use `proptest!` with an explicit fixed `rng_seed` and bounded `cases` (proptest
  1.12's default seed is random; `PROPTEST_CASES` / `PROPTEST_RNG_SEED` still override via
  `just test`). Do not require generated runs alone to hit every outcome: run the existing
  hand-written cases through the same model assertions as explicit outcome witnesses.

## Specification constructs

- **`record-queue`:** `PublishOutcome`, `ShedReason`, `Refusal`, `ShedVersion`,
  `PublishResult`, `RecordQueue`, `RecordQueue.records`, `RecordQueue.queued_records`,
  `Record`, `Record.RecordRankInRange`, `OneRecordPerKey`, `CreateQueue`,
  `QueueCreatedAnswer`, `PublishNewKey`, `Supersede`, `DropStalePublish`,
  `RefusePublishEqualRank`, `QueueCreation`, `QueueAccess`, `NoEffects`.
- **`record-queue-py`:** `PyError`, `PyRefusal`, `PyQueue`, `PyQueue.status`,
  `PyQueue.inner`, `PyQueue.NextArrivalNonNegative`, `PyQueue.OpeningHasNoHolds`,
  `OnePyQueuePerCore`, `OpenQueue`, `BindCoreQueue`, `PyContains`, `PyPublish`,
  `RefusePublishBrokenKey`, `RefusePublishRankOutOfRange` (added in commit 1),
  `OnPublishWithoutCallback`, `PyQueueCreation`, `PyQueueAccess`, `ContainerInspection`,
  `PythonTypeNames`, `is_utf8_string`.

### Hand-written tests (`docs/reference/testing.md`)

- Refusal order: lone-surrogate key with huge rank raises `UnicodeEncodeError` before
  `RankOutOfRange`.
- Every refusal leaves stored rank, stored payload, and `next_arrival` unchanged.
- Rank boundaries: `i64::MIN`, `-1`, `0`, `i64::MAX`, plus Python `2**63`, `-2**63 - 1`,
  and `10**100` raising `RankOutOfRange` (not `OverflowError`).
- Keys and payloads: non-normalised Unicode keys stay distinct and empty key is allowed.
- Key types: non-`str` raises `TypeError` on `publish` and returns `False` on `in`; lone
  surrogates raise `UnicodeEncodeError` on `publish` and return `False` on `in`.
- Arrivals in Rust: negative, zero, equal, and falling arrivals are accepted, and supersede
  preserves `position`.
- Garbage collection: a queue holding a payload that references the queue is collected
  after `gc.collect()`.
- Independent `requires`-based models in Rust (plain `proptest` `Vec<Op>`) and Python
  (Hypothesis) checked on bounded fixed-seed generated runs and on explicit witness traces
  covering every slice outcome.

## Working from the specifications

Use `allium` to read both specs, `tend` for commit 1, and `propagate` with `just plan-spec`
limited to this ticket's constructs. Record `N obligations, M covered, K uncovered` with a
one-line reason for each uncovered obligation (only valid reasons: guard restates an
invariant, or surface names no actor). Stop and ask the maintainer if a spec looks wrong or
silent. Put Rust unit tests in the module they test (decision 0009), Rust integration tests
in `crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/specs/record-queue.allium` | remove core `rank_out_of_range` and its rule; keep `valid_rank` guards |
| `crates/record-queue-py/specs/record-queue-py.allium` | add Python `rank_out_of_range` refusal |
| `Cargo.toml`, `Cargo.lock` | add `proptest` (`std` only) dev-dependency, relock |
| `pyproject.toml`, `pixi.lock` | pin `hypothesis`, relock |
| `crates/record-queue/Cargo.toml` | wire `proptest` under `[dev-dependencies]` |
| `.pre-commit-config.yaml` | exclude `crates/record-queue/` from `thiserror-error-enum` |
| `Justfile` | set `HYPOTHESIS_STORAGE_DIRECTORY` under `target/` and forward `*args` in `py-test` |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` (new) | core slice, updated crate docs, unit and `proptest` tests |
| `crates/record-queue/tests/` (new) | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` (new) | thin `_native`, `PyObj`, GC hooks, Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export public Python API |
| `crates/record-queue-py/python/record_queue/_native.pyi` | update `_native` stubs |
| `crates/record-queue-py/python/record_queue/*.py` (new) | Python classes, dataclasses, enums, exceptions |
| `crates/record-queue-py/tests/conftest.py` (new) | Hypothesis defaults (`database=None`, `derandomize=True`) |
| `crates/record-queue-py/tests/test_smoke.py`, `crates/record-queue-py/tests/*.py` (new) | pytest, example, GC, and Hypothesis model tests |
| `AGENTS.md`, `docs/project/repository-map.md`, `docs/explanation/architecture.md` | remove "stub" for `record-queue` and `record-queue-py` |
| `docs/decisions/0039-rules-live-in-checks.md`, `docs/reference/quality-gates.md` | document `crates/record-queue/` exemption (rationale in 0039, scope in gates) |
| `CHANGELOG.md` | record T93 additions and remove "No code implements it yet." for both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Commit 1: use `tend` for the `i64`-rank edits in both specs; pass `just check-specs`.
3. Add `proptest` (`std` only) and `hypothesis`, run `just lock` and `just sync`, exclude
   `crates/record-queue/` from `thiserror-error-enum`, and update `Justfile`.
4. Implement `crates/record-queue`, `_native`, `python/record_queue/`, `conftest.py`, and
   all unit, integration, GC, example, and model tests.
5. Prove `thiserror-error-enum` still fails on a temporary hand-written `Error` impl in
   another crate, then remove the temporary file.
6. Reconcile this ticket's obligations with `propagate`, update `AGENTS.md` (under 300
   words) and the listed docs/changelog, run `just check`, then run the §14 checkpoint.

## Acceptance criteria

- `just check-specs` passes after commit 1, with `rank_out_of_range` moved to `PyRefusal`,
  core `valid_rank` guards kept, and `docs/specs/pachinko.allium` unchanged.
- `record-queue` has no shipped dependencies; `thiserror-error-enum` skips
  `crates/record-queue/` and is proved (via a temporary file, then removed) to still fail on
  a hand-written `Error` impl in another crate.
- `just check` passes with a clean worktree (`just py-test` unchanged without args and
  forwards args when given), and all Goal, hand-written, and model tests above pass.
- Hand-back notes record `N obligations, M covered, K uncovered` from `propagate` for this
  ticket's constructs in each spec (with valid reasons for any uncovered item).
- Listed docs and `CHANGELOG.md` no longer call `record-queue` or `record-queue-py` stubs
  or unimplemented.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T93-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, `just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
