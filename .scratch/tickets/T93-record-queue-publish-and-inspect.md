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
publish refusals, and inspecting membership (`len`, `in`). After this ticket merges, every
callable operation matches both specifications, deterministic stateful property tests start
in both Rust and Python, and the repository docs no longer call these two crates stubs.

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
assert r3 == rq.Published(
    rq.Outcome.STALE, rq.Shed("k1", 2, "v2", rq.ShedReason.STALE, None)
)
# EqualRank for rank=3, RankOutOfRange for rank=2**63, UnicodeEncodeError for "\ud800"
```

## Non-goals

- Pulling, `HeldSet`, `HeldRecord`, `release`, `ack`, `nack`, `with` blocks, or `on_shed`
  (`T94`–`T99`).
- Changing `docs/specs/pachinko.allium` (it keeps its own `rank_out_of_range`).

## Design decisions and constraints

### Specification edit (commit 1)

- The maintainer decided on 2026-12-31 that Rust ranks are `i64` only.
- In `crates/record-queue/specs/record-queue.allium`, remove `rank_out_of_range`,
  `RefusePublishRankOutOfRange`, and the `valid_rank` guards in publish rules that only
  served it; keep the signed 64-bit rank wording, `valid_rank`, and both range invariants.
- In `crates/record-queue-py/specs/record-queue-py.allium`, add `rank_out_of_range` to
  `PyRefusal`, guard `PyPublish` with `valid_rank` after `is_utf8_string`, add
  `RefusePublishRankOutOfRange` (spending no arrival, changing nothing; widen `PyRefused` to
  carry optional identifying arguments like `core/Refused`), and move `RankOutOfRange` under
  `PyRefusal` in `ExceptionHierarchy`. Use the `tend` skill for the wording.

### Rust core (`crates/record-queue`)

- Define generic `RecordQueue<P, N = ()>` with `Default`, `new()`,
  `publish(&mut self, key: String, rank: i64, arrival: i64, payload: P) -> Result<PublishResult<P, N>, Refusal>`,
  `len()`, `is_empty()`, `contains_key(&str)`, `keys()`, and `payloads()`.
- Document `payloads()` in Rust doc comments as a GC-traversal helper for Python bindings
  outside any specification surface so reviewers do not flag it as a divergence. Yield every
  stored payload reference once. Keep `version()`.
- Use `BTreeMap` (`crates/record-queue/clippy.toml` bans `HashMap` and `HashSet`).
- Store `PhantomData<N>` on `RecordQueue` until `T97` adds `nack_note`.
- Annotate `Record.position` with
  `#[cfg_attr(not(test), expect(dead_code, reason = "read by pull in T94"))]` so both
  library and test `clippy` builds pass.
- Define one `#[non_exhaustive] pub enum Refusal` and implement `Display` and
  `std::error::Error` by hand (`record-queue` keeps no shipped dependency; decided by the
  maintainer on 2026-12-31). Narrow `.pre-commit-config.yaml`'s `thiserror-error-enum` hook
  with an `exclude` for `crates/record-queue/` only, and document the exemption (data-free
  refusals need no dependency; `just public-api` still requires an enum) in
  `docs/decisions/0039-rules-live-in-checks.md` and `docs/reference/quality-gates.md`.
- Add only variants emitted in this slice (`EqualRank` on `Refusal`; `Superseded`, `Stale`
  on `ShedReason`) so `Display` has no uncovered arms.
- Mark public enums and value structs (`ShedVersion`, `PublishResult`) `#[non_exhaustive]`,
  `Debug`, `Clone`, `PartialEq`, `Eq`, `Send`, `Sync`, with no lifetime parameters and an
  asserting doc example on every public item (`scripts/check_public_api.py`).

### Python layer (`crates/record-queue-py`)

- Follow decision 0041: `_native` is a thin PyO3 bridge exposing `_NativeQueue` and
  `version()`; `python/record_queue/` owns `RecordQueue[T]`, `Outcome`, `ShedReason`, frozen
  slotted dataclasses `Shed[T]` and `Published[T]`, and this slice's exceptions.
- Add only the exception classes this slice raises (`RecordQueueError`, `Refusal`,
  `RankOutOfRange`, `EqualRank`), with no built-in parents beyond `Exception`.
- Where the specification is silent, use `Outcome` and keyword-only
  `publish(key: str, *, rank: int, payload: T)` (matching
  `crates/record-queue-py/prototype/sketch.py` on branch `prototype/record-queue-py`). Do
  not reject `bool` for `rank`.
- Wrap `Py<PyAny>` in a private `PyObj(Py<PyAny>)` whose `Clone` calls
  `Python::attach(|py| Self(self.0.clone_ref(py)))` so each copy owns its own Python
  reference. Implement `__traverse__` (walking `payloads()`) and `__clear__` on
  `_NativeQueue`.
- Do not reuse a type name from `record_queue`, `pyo3`, or `std` (such as `RecordQueue` or
  `Refusal`) for any type in `crates/record-queue-py/src/`, because `just metrics` treats
  `X::f()` as a call into this crate whenever the crate defines a type named `X`.
- Write Rust unit tests (using `Python::attach`) in `crates/record-queue-py/src/` to keep
  `just coverage` at or above 90% across `crates/*/src/**`.

### Dependencies, test caches, and determinism

- Add `proptest` (dev-dependency in `Cargo.toml` with a decision-0007 note, wired in
  `crates/record-queue/Cargo.toml`) and pin `hypothesis` in `pyproject.toml`. Do not add
  `proptest-state-machine` (not approved): generate operation sequences with plain
  `proptest` (`Vec<Op>`). Maintainer leave (2026-12-31) covers `just lock` and `just sync`
  in this ticket.
- Keep the worktree clean under `just check`: set `proptest` `failure_persistence: None`
  (no `proptest-regressions/`); in `Justfile` `py-test`, set `HYPOTHESIS_STORAGE_DIRECTORY`
  under `target/` (because `database=None` alone still writes `.hypothesis/unicode_data/`
  and `.hypothesis/constants/`); keep `database=None` in
  `crates/record-queue-py/tests/conftest.py`.
- In Rust, run the closure form `proptest!(config, |(ops in ...)| { ... })` inside an
  ordinary `#[test]` (not a hand-built `TestRunner`) with an explicit fixed `rng_seed` and
  bounded `cases` (proptest 1.12's default seed is random) so the test can count outcomes
  across cases and assert afterwards while keeping `PROPTEST_CASES=... PROPTEST_RNG_SEED=...
  just test` overrides working.
- In `Justfile`, let `py-test *args` forward args to `pytest` (unchanged with no args). In
  `conftest.py`, register a default profile (`derandomize=True`, `database=None`, bounded
  `max_examples`) and an `explore` profile (`derandomize=False`, `database=None`), because
  `--hypothesis-seed` has no effect when `derandomize=True`; document manual runs via
  `just py-test --hypothesis-profile=explore --hypothesis-seed=...`. Call
  `run_state_machine_as_test` inside an ordinary `pytest` function to count outcomes and
  assert afterwards.
- Under the fixed-seed default runs, fail the walk unless every slice outcome (`new_key`,
  `superseded`, `stale`, `equal_rank`, plus Python `rank_out_of_range` and broken key) is
  reached; guard that completeness check so manual runs with another seed or few cases do
  not fail spuriously.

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

- Refusal order: `UnicodeEncodeError` beats `RankOutOfRange`, which beats `EqualRank`.
- Every refusal leaves stored rank, stored payload, and `next_arrival` unchanged.
- Rank boundaries: `i64::MIN`, `-1`, `0`, `i64::MAX`, float-rounding `2**53 + 1`, plus
  Python `2**63`, `-2**63 - 1`, and `10**100` raising `RankOutOfRange` (not `OverflowError`).
- Keys and payloads: non-normalised Unicode keys stay distinct and empty key is allowed.
- Key types: non-`str` raises `TypeError` on `publish` and returns `False` on `in`; lone
  surrogates raise `UnicodeEncodeError` on `publish` and return `False` on `in`.
- Arrivals in Rust: negative, zero, equal, and falling arrivals are accepted, and supersede
  preserves `position`.
- Garbage collection: a queue holding a payload that references the queue is collected
  after `gc.collect()`.
- Stateful random-operation models in Rust (plain `proptest` `Vec<Op>`) and Python
  (`run_state_machine_as_test`) against independent `requires`-based models, reaching every
  slice outcome under the fixed seed.

## Working from the specifications

Use `allium` to read both specs, `tend` for commit 1, `propagate` with `just plan-spec
record-queue` and `just plan-spec record-queue-py` limited to this ticket's constructs, and
`weed` at the end. Stop and ask the maintainer if a spec looks wrong or silent. Put Rust
unit tests in the module they test (decision 0009), Rust integration tests in
`crates/record-queue/tests/`, and Python tests in `crates/record-queue-py/tests/`.

## Files touched

| File | Change |
| --- | --- |
| `crates/record-queue/specs/record-queue.allium` | remove core `rank_out_of_range` rule and guards |
| `crates/record-queue-py/specs/record-queue-py.allium` | add Python `rank_out_of_range` refusal |
| `Cargo.toml`, `Cargo.lock` | add `proptest` dev-dependency, relock |
| `pyproject.toml`, `pixi.lock` | pin `hypothesis`, relock |
| `crates/record-queue/Cargo.toml` | wire `proptest` under `[dev-dependencies]` |
| `.pre-commit-config.yaml` | exclude `crates/record-queue/` from `thiserror-error-enum` |
| `Justfile` | set `HYPOTHESIS_STORAGE_DIRECTORY` under `target/` and forward `*args` in `py-test` |
| `crates/record-queue/src/lib.rs`, `crates/record-queue/src/*.rs` (new) | core slice, docs, unit and `proptest` model tests |
| `crates/record-queue/tests/` (new) | Rust black-box integration tests |
| `crates/record-queue-py/src/lib.rs`, `crates/record-queue-py/src/*.rs` (new) | thin `_native`, `PyObj`, GC hooks, Rust unit tests |
| `crates/record-queue-py/python/record_queue/__init__.py` | export public Python API |
| `crates/record-queue-py/python/record_queue/_native.pyi` | update `_native` stubs |
| `crates/record-queue-py/python/record_queue/*.py` (new) | Python classes, dataclasses, enums, exceptions |
| `crates/record-queue-py/tests/conftest.py` (new) | Hypothesis profiles (default `derandomize=True` + `explore`) |
| `crates/record-queue-py/tests/test_smoke.py`, `crates/record-queue-py/tests/*.py` (new) | pytest, example, GC, and Hypothesis model tests |
| `AGENTS.md`, `docs/project/repository-map.md`, `docs/explanation/architecture.md` | remove "stub" for `record-queue` and `record-queue-py` |
| `docs/decisions/0039-rules-live-in-checks.md`, `docs/reference/quality-gates.md` | document the `crates/record-queue/` `thiserror-error-enum` exemption |
| `CHANGELOG.md` | record T93 additions under both crates |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Commit 1: use `tend` for the `i64`-rank edits in both specs; pass `just check-specs`.
3. Add `proptest` and `hypothesis`, run `just lock` and `just sync`, exclude
   `crates/record-queue/` from `thiserror-error-enum`, and update `Justfile`.
4. Implement `crates/record-queue`, `_native`, `python/record_queue/`, `conftest.py`, and
   all unit, integration, GC, example, and stateful tests.
5. Prove `thiserror-error-enum` still fails on a temporary hand-written `Error` impl in
   another crate, then remove the temporary file.
6. Reconcile obligations with `propagate`, run `weed`, update `AGENTS.md` (under 300 words)
   and the other listed docs/changelog, run `just check`, then run the §14 review checkpoint.

## Acceptance criteria

- `just check-specs` passes after commit 1, with `rank_out_of_range` moved to `PyRefusal`
  and `docs/specs/pachinko.allium` unchanged.
- `record-queue` has no shipped dependencies; `thiserror-error-enum` skips
  `crates/record-queue/` and is proved (via a temporary file, then removed) to still fail on
  a hand-written `Error` impl in another crate.
- `just check` passes with a clean worktree (Hypothesis storage under `target/`,
  `database=None`, `proptest` `failure_persistence: None`; `just py-test` unchanged without
  args and forwards args when given).
- Hand-back notes record `N obligations, M covered, 0 uncovered` from `propagate` for this
  ticket's constructs in each specification, plus passing Goal example, GC cycle, and
  deterministic stateful model tests reaching every listed outcome.
- `AGENTS.md`, `docs/project/repository-map.md`, `docs/explanation/architecture.md`,
  `docs/decisions/0039-rules-live-in-checks.md`, `docs/reference/quality-gates.md`, and
  `CHANGELOG.md` are updated and accurate.

## Review

One checkpoint after `just check` is green and before asking to push
(`.scratch/tickets/CONVENTIONS.md` §14). Save the diff to `ai_tmp/review/T93-1/diff.patch`,
write prompts giving reviewers this ticket, `.scratch/tickets/CONVENTIONS.md`, and the diff
file (tell Neon to read files only and run no shell commands), then run in parallel:

```sh
prompt_conformance=$(cat ai_tmp/review/T93-1/prompt-conformance.md)
prompt_breakage=$(cat ai_tmp/review/T93-1/prompt-breakage.md)
codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
  -o ai_tmp/review/T93-1/findings-conformance.md "$prompt_conformance" < /dev/null \
  2> ai_tmp/review/T93-1/log-conformance.txt
agy --model gemini-4-neon-high --mode plan \
  -p "$prompt_breakage" < /dev/null \
  > ai_tmp/review/T93-1/findings-breakage.md \
  2> ai_tmp/review/T93-1/log-breakage.txt
```

Sol takes `conformance`; Neon takes `breakage`. An empty findings file is a failed review,
not a clean one; a reviewer that fails leaves its reason in its `log-*.txt` file.

## Verification

`just check-specs`, `just test`, `just public-api`, `just py-lint && just py-typecheck && just py-test`, then `just check`.

## Hand-back notes

- **Baseline:**
- **Implementation summary:**
- **Obligation reconciliation (`record-queue` and `record-queue-py`):**
- **Verification output:**
- **Review record:**
- **Open points:**
