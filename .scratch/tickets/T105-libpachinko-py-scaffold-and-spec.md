---
id: T105
title: "Scaffold libpachinko-py, write its Pocket specification, and extend checks for two Python packages"
status: done
depends_on: [T104]
parallel_with: []
branch: ticket/t105-libpachinko-py-scaffold-and-spec
estimated_size: M
---

# T105: Scaffold `libpachinko-py`, write its `Pocket` specification, and extend checks for two Python packages

## Context

On 2027-01-01 the maintainer ruled on the crate layout and pocket contract: a standalone
`pocket` crate holds one pocket; `libpachinko` is the board crate holding leases and a
private index-only pocket queue; one Python package (`libpachinko-py`) exposes `Pocket`
first and `Board` in later slices while `record-queue-py` stays standalone (decision 0041);
a publish that creates or revives a pocket is one call offering `next_number` and answering
how many numbers it used; and a call that does not fit a pocket's state is refused without
changing state. `T104` landed the `pocket` stub crate, the joint specification cutover
(`crates/pocket/specs/pocket.allium`, `docs/specs/pocket-queue.allium`,
`docs/specs/pachinko.allium`, and `crates/record-queue/specs/record-queue.allium`), and the
crate-layout decision.

Today the repository's Python build, lint, format, type-check, test, specification, and
manifest gates assume one PyO3 package (`crates/record-queue-py`). The table below lists
every hardcoded recipe, hook, script, and test at commit `50fb6b3` that must widen to
support two Python packages. Follow `.scratch/tickets/CONVENTIONS.md`.

## Goal

Create the `crates/libpachinko-py` stub crate (Python package `libpachinko`) exporting
`version()`, write its first Allium 3 specification
(`crates/libpachinko-py/specs/libpachinko-py.allium`) defining the full Python `Pocket`
contract and canonical session, and update every workspace check and script unit test so two
PyO3 packages build, lint, type-check, test, and pass `just check` offline with a clean
worktree.

After this ticket merges, a Python caller can run this smoke check (turn it into
`crates/libpachinko-py/tests/test_smoke.py`):

```python
import importlib.metadata
import libpachinko

assert libpachinko.version() == importlib.metadata.version("libpachinko")
assert "version" in libpachinko.__all__
```

### Canonical `Pocket` session (runs once `T106` is done)

`crates/libpachinko-py/specs/libpachinko-py.allium` governs this session, and `T106` turns
it into a `pytest` test:

```python
import pytest
import libpachinko as lp

n = 0
created = lp.Pocket.create("tenant/a", next_number=n, record_key="k1", rank=1, payload="v1")
p = created.pocket
assert created.used == 2
n += created.used
assert (p.key, p.position, p.parked, p.is_queued, p.is_held, p.is_idle) == (
    "tenant/a", 0, False, True, False, False
)
assert len(p) == 1 and "k1" in p and p.remembered_key_count == 0

batch = p.pull(1)
assert p.is_held and batch == [lp.HeldView("k1", 1, "v1", lp.Mark.UNSETTLED)]
deferred = p.publish("k1", rank=2, next_number=n, payload="v2")
assert deferred == lp.PocketPublished(lp.Outcome.SUPERSEDED, None, False, 1)
n += deferred.used  # n is now 3
p.nack("k1", note="bad")
moved = p.end_hold(lp.Place.MOVE, position=n)
assert moved == lp.HoldEnded(
    lp.PocketFate.QUEUED, (lp.Shed("k1", 1, "v1", lp.ShedReason.NACKED, "bad"),)
)
assert p.is_queued and p.position == 3
n += 1  # n is now 4

p.pull(1)
p.ack("k1")
idled = p.end_hold(lp.Place.MOVE, position=n)  # 4 is unused because no record stays
assert idled == lp.HoldEnded(lp.PocketFate.IDLE, ())
assert p.is_idle and p.position is None and p.remembered_key_count == 1

stale = p.publish("k1", rank=1, next_number=n, payload="old")  # reuses 4; spends 0
assert stale == lp.PocketPublished(
    lp.Outcome.STALE, lp.Shed("k1", 1, "old", lp.ShedReason.STALE, None), False, 0
)
assert p.is_idle and p.position is None
with pytest.raises(lp.EqualRank):
    p.publish("k1", rank=2, next_number=n, payload="dup")
assert p.is_idle and p.position is None and len(p) == 0

revived = p.publish("k1", rank=3, next_number=n, payload="v3")  # record 4, pocket 5
assert revived == lp.PocketPublished(lp.Outcome.NEW_KEY, None, True, 2)
n += revived.used  # n is now 6
assert p.is_queued and p.position == 5

p.pull(1)
parked = p.end_hold(lp.Place.PARK)
assert parked == lp.HoldEnded(lp.PocketFate.PARKED, ())
assert p.parked and p.position is None and "k1" in p
with pytest.raises(lp.PocketNotClaimable):
    p.pull(1)
assert p.parked and p.position is None

sup_rev = p.publish("k1", rank=4, next_number=n, payload="v4")  # waiting record keeps 4, pocket 6
assert sup_rev == lp.PocketPublished(
    lp.Outcome.SUPERSEDED, lp.Shed("k1", 3, "v3", lp.ShedReason.SUPERSEDED, None), True, 1
)
n += sup_rev.used  # n is now 7
assert p.is_queued and p.position == 6
```

## Non-goals

- This ticket does not implement `Pocket` in Rust or bind `Pocket` in `libpachinko-py`
  (`T106`).
- This ticket does not specify or bind `Board`, `Leases`, fake clocks, or ticks in
  `libpachinko-py`; later board slices add them.
- This ticket does not change `crates/record-queue` or `crates/record-queue-py` behaviour,
  and it adds no new third-party Rust or Python dependency.
- This ticket does not answer the open questions on seeing a parked pocket (question 5) or
  deleting a pocket; both stay open.

## Design decisions and constraints

### Stub crate and dependency hygiene (`crates/libpachinko-py`)

```text
crates/libpachinko-py/
├── Cargo.toml                  # cdylib + rlib; mirrors [workspace.lints] with unsafe_code = "deny"
├── pyproject.toml              # maturin build backend, module-name = "libpachinko._native", ruff, pytest
├── specs/libpachinko-py.allium # Pocket Python interface spec (imports pocket.allium & record-queue.allium)
├── src/lib.rs                  # thin _native exposing version() -> libpachinko::version(), plus unit tests
├── python/libpachinko/
│   ├── __init__.py             # exports version and __all__
│   ├── _native.pyi             # PEP 484 stub for _native
│   └── py.typed                # PEP 561 marker
└── tests/
    ├── conftest.py             # Hypothesis "gate" profile (database=None, derandomize=True)
    └── test_smoke.py           # smoke test for version() and __all__
```

- Copy the manifest pattern of `crates/record-queue-py/Cargo.toml` and
  `crates/record-queue-py/pyproject.toml` at `50fb6b3`: `crate-type = ["cdylib", "rlib"]`,
  `pyo3 = { workspace = true }` under `[dependencies]`,
  `pyo3 = { workspace = true, features = ["auto-initialize"] }` under `[dev-dependencies]`,
  `features = ["pyo3/extension-module"]` only in `crates/libpachinko-py/pyproject.toml`, and
  mirrored `[lints.*]` with `unsafe_code = "deny"`.
- **Avoid unused dependencies (`cargo shear`):** `just deps-unused` runs
  `cargo shear --locked --offline` (`50fb6b3:Justfile:490–491`,
  `50fb6b3:.pre-commit-config.yaml:37–42`). Declare
  `libpachinko = { path = "../libpachinko", version = "0.1.0" }` and have `version()` return
  `libpachinko::version()`. Do **not** add `pocket` to `crates/libpachinko-py/Cargo.toml`
  yet; `T106` adds `pocket` when `Pocket` is bound.
- Add Rust unit tests (`Python::attach`) in `crates/libpachinko-py/src/lib.rs` covering
  `version()` and native module registration to hold the workspace 90% line coverage floor
  (`50fb6b3:Justfile:19, 430–436`).
- **Network steps need maintainer leave:** Adding a workspace member changes `Cargo.lock`,
  so `just lock` (and `just sync` on a cold cache) must run. Both recipes sit in
  `[group('network')]` (`50fb6b3:Justfile:91–103`) and require maintainer permission first.

### Python `Pocket` contract (`crates/libpachinko-py/specs/libpachinko-py.allium`)

Follow `crates/record-queue-py/specs/record-queue-py.allium` (`50fb6b3`) in header sections
and style, importing `crates/pocket/specs/pocket.allium` (as `pocket`) and
`crates/record-queue/specs/record-queue.allium` (as `core`). Scope this specification to
`Pocket` only (excluding `Board`, `on_shed`, `with` blocks, leases, clocks, seeing a parked
pocket, and deleting a pocket).

- **Public exports (once `T106` lands):** `version`, `Pocket[T]`, enums `Place` (`KEEP`,
  `MOVE`, `PARK`), `PocketFate` (`QUEUED`, `IDLE`, `PARKED`), `Outcome` (`NEW_KEY`,
  `SUPERSEDED`, `STALE`), `ShedReason` (`SUPERSEDED`, `STALE`, `NACKED`), `Mark`
  (`UNSETTLED`, `ACKED`, `NACKED`), `RankMemory` (`EVERY_KEY`), frozen dataclasses
  `Shed[T](key, rank, payload, reason, note)`, `HeldView[T](key, rank, payload, mark)`,
  `PocketCreated[T](pocket, used)`, `PocketPublished[T](outcome, shed, revived, used)`, and
  `HoldEnded[T](fate, shed)`, plus exceptions `LibpachinkoError(Exception)`,
  `Refusal(LibpachinkoError)`, `RankOutOfRange(Refusal)`, `NumberOutOfRange(Refusal)`,
  `EqualRank(Refusal)`, `RecordNotHeld(Refusal)`, `MarkConflict(Refusal)`,
  `PocketNotClaimable(Refusal)`, and `NotHeld(Refusal)`.
- **Integer rules (matching `record-queue-py` at
  `50fb6b3:crates/record-queue-py/src/queue.rs:210–228`):** Every integer input (`rank`,
  `next_number`, `position`, `limit`) accepts `int`, `bool`, and `int` subclasses via
  `PyInt` without running subclass code, and rejects `__index__`-only objects with
  `TypeError`. `pull(limit)` accepts any integer size (`< 1` opens no hold; `> 2**63 - 1`
  pulls all queued records). `rank` outside `[-2**63, 2**63 - 1]` raises `RankOutOfRange`.
  `next_number` or a move `position` outside `[-2**63, 2**63 - 1]` raises
  `NumberOutOfRange`.
- **Overflow guard (proposed by the team):** If a call could need `next_number + 1`
  (`Pocket.create`, or `publish` while `idle` or `parked`) and `next_number == 2**63 - 1`,
  one rule refuses it with `NumberOutOfRange` before changing anything. Mark this rule as
  proposed by the team in `libpachinko-py.allium`.

| Call or property | Signature and result | Check order (first failure wins; nothing changes) |
| --- | --- | --- |
| `Pocket.create` | `(key: str, *, next_number: int, record_key: str, rank: int, payload: T, rank_memory: RankMemory \| None = None) -> PocketCreated[T]` (`used == 2`) | `TypeError` on argument types -> `UnicodeEncodeError` on `key` then `record_key` -> `RankOutOfRange` -> `NumberOutOfRange` (including `next_number == 2**63 - 1`) |
| `pocket.publish` | `(record_key: str, *, rank: int, next_number: int, payload: T) -> PocketPublished[T]` (`used` in `{0, 1, 2}`) | `TypeError` -> `UnicodeEncodeError` on `record_key` -> `RankOutOfRange` -> `NumberOutOfRange` (including `position is None` and `next_number == 2**63 - 1`) -> `EqualRank` |
| `pocket.pull` | `(limit: int) -> list[HeldView[T]]` | `TypeError` on non-`PyInt` `limit` -> `PocketNotClaimable` when `idle` or `parked` |
| `pocket.ack` | `(record_key: str) -> None` | `TypeError` on non-`str` -> `NotHeld` -> lone-surrogate `record_key` gives `RecordNotHeld` -> `RecordNotHeld` / `MarkConflict` |
| `pocket.nack` | `(record_key: str, *, note: object = None) -> None` | Same check order as `pocket.ack` |
| `pocket.end_hold` | `(place: Place, *, position: int \| None = None) -> HoldEnded[T]` | `TypeError` if `place` is not `Place`, if `Place.MOVE` lacks a `PyInt` `position`, or if `Place.KEEP`/`Place.PARK` receives a `position` other than `None` (an explicit `None` is the same as leaving it out) -> `NumberOutOfRange` on `Place.MOVE` `position` -> `NotHeld` |
| Read-only views | `key`, `position`, `parked`, `is_queued`, `is_held`, `is_idle`, `remembered_key_count`, `held_records -> tuple[HeldView[T], ...]`, `len(p)`, `k in p` | `k in p` returns `False` for non-`str` and lone surrogates |

### Multi-package checks and gate updates

| Gate or file (lines at `50fb6b3`, before `T104`) | Change required for two Python packages |
| --- | --- |
| `Justfile:597–603` (`py-build`) | Build both `crates/record-queue-py/Cargo.toml` and `crates/libpachinko-py/Cargo.toml` into `target/wheels`, assert `len(wheels) == 2`, and extract every wheel into `target/py-site` |
| `Justfile:612–614` (`py-lint`) and `284` (`format`) | Run `ruff check` and `ruff format` separately on `crates/record-queue-py` and `crates/libpachinko-py`, each with its own `pyproject.toml` |
| `Justfile:618–619` (`py-typecheck`) | Run `ty check` separately for each package with its own `--extra-search-path` |
| `Justfile:623–624` (`py-test`) | Never use `--import-mode=importlib` (it breaks six files in `crates/record-queue-py/tests/` that use `from helpers import ...`). Run each package in default mode with its own `-c pyproject.toml`. With filter-only args, exit `5` from one package means zero matches there; exit `5` only if both packages report `5`, and fail immediately on any other non-zero exit. With a path argument, run only that path with its owning package's `-c` |
| `Justfile:201–223` (`test-doc-default`) | Add `libpachinko-py` to the `libpachinko` feature-graph loop (proving `libpachinko-py` never enables `libpachinko/testing`) |
| `Justfile:395–398` (`metrics`) | Add `rustqual crates/libpachinko-py --config rustqual.toml --fail-on-warnings --format github` |
| `Justfile:516–546` (`check-specs`, `_resolve-spec`) and `scripts/check_specs.py:385–391` | Add spec group `(crates/record-queue/specs, crates/pocket/specs, crates/libpachinko-py/specs)` to both files, and add `crates/libpachinko-py/specs/$1.allium` to `_resolve-spec` |
| `.pre-commit-config.yaml:138–150` | Widen `py-lint` and `py-typecheck` file filters to cover both `crates/record-queue-py` and `crates/libpachinko-py` |
| `.pre-commit-fix.yaml:39–51` | Define separate `ruff-fix` and `ruff-format` hooks for `crates/record-queue-py` and `crates/libpachinko-py`, each using its own `--config` and `files:` filter |
| `scripts/check_manifests.py:60–71` | Add `"libpachinko-py": {("rust", "unsafe_code"): "deny"}` to `ALLOWED_LINT_OVERRIDES`; forbid `libpachinko`, `pachinko`, `pocket`, `record-queue`, and `record-queue-py` from depending on `libpachinko-py`, and forbid `libpachinko-py` from depending on `pachinko` or `record-queue-py` |
| `tests/scripts/test_check_manifests.py` and `tests/scripts/test_check_specs.py` | Add unit tests for the new `FORBIDDEN_DEPS` edges, `libpachinko-py` lint-mirror drift, and the new three-folder `libpachinko-py` spec group (looping over all three directories) |

- Leave `Justfile:461` (`site`) and `scripts/check_public_api.py:20` (`WORK_CRATES`)
  unchanged: PyO3 binding crates are excluded from both. CI
  (`50fb6b3:.github/workflows/ci.yml:53–68, 153–156`) calls the `just` recipes directly and
  needs no workflow edit.

## Working from the specifications

Use `allium` to read `crates/pocket/specs/pocket.allium`,
`crates/record-queue/specs/record-queue.allium`, and
`crates/record-queue-py/specs/record-queue-py.allium`, and use `tend` to write
`crates/libpachinko-py/specs/libpachinko-py.allium`. Verify `just plan-spec libpachinko-py`
and `just model-spec libpachinko-py` resolve cleanly.

## Files touched

| File | Change |
| --- | --- |
| `crates/libpachinko-py/Cargo.toml`, `crates/libpachinko-py/pyproject.toml` (new) | PyO3 crate and maturin/ruff/pytest config |
| `crates/libpachinko-py/specs/libpachinko-py.allium` (new) | First Allium 3 specification (Python `Pocket` contract) |
| `crates/libpachinko-py/src/lib.rs` (new) | Stub `_native` module with `version()` and Rust unit tests |
| `crates/libpachinko-py/python/libpachinko/__init__.py`, `_native.pyi`, `py.typed` (new) | Python package stub, type stubs, and marker |
| `crates/libpachinko-py/tests/conftest.py`, `test_smoke.py` (new) | Hypothesis profile and smoke tests |
| `Cargo.lock` | Regenerated via `just lock` (with maintainer leave) |
| `Justfile`, `.pre-commit-config.yaml`, `.pre-commit-fix.yaml` | Two-package Python build, lint, format, type-check, test, metrics, doc-default, and spec checks |
| `scripts/check_manifests.py`, `scripts/check_specs.py` | Lint override, dependency rules, and spec group for `libpachinko-py` |
| `tests/scripts/test_check_manifests.py`, `tests/scripts/test_check_specs.py` | Unit tests covering the new manifest and spec rules |
| `pyproject.toml` | Update the line-38 comment naming only `crates/record-queue-py` |
| `AGENTS.md`, `docs/project/repository-map.md`, `docs/explanation/architecture.md`, `docs/how-to/work-with-the-specs.md`, `docs/reference/quality-gates.md`, `CHANGELOG.md` | Register `libpachinko-py` and `crates/libpachinko-py/specs/` only where existing statements become untrue; keep `AGENTS.md` under 300 words |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline
   `just check`).
2. Create `crates/libpachinko-py/` (manifests, stub `_native`, Python package, and smoke
   tests) and update `scripts/check_manifests.py`, `scripts/check_specs.py`, their unit
   tests, `Justfile`, `.pre-commit-config.yaml`, and `.pre-commit-fix.yaml`.
3. Ask the maintainer for leave, then run `just lock` (and `just sync` if the Cargo cache is
   cold).
4. Write `crates/libpachinko-py/specs/libpachinko-py.allium` using `tend` matching the
   contract table and canonical session above, and verify `just check-specs` and
   `just plan-spec libpachinko-py`.
5. Prove all four `just py-test` modes: no args (both suites pass), a `-k` filter matching
   only `libpachinko-py` (exits `0` with only that suite's matches), a `-k` filter matching
   neither suite (exits `5`), and a single file path
   `crates/libpachinko-py/tests/test_smoke.py` (runs only that file).
6. Update the listed handbook pages, `AGENTS.md` (under 300 words), and `CHANGELOG.md`, run
   `just check`, and run the §14 review checkpoint before asking to push.

## Acceptance criteria

- `crates/libpachinko-py/specs/libpachinko-py.allium` defines every export, signature,
  result field, exception, and check order in the contract table above, passes
  `just check-specs`, and resolves via `just plan-spec libpachinko-py`.
- `just py-build` unpacks both wheels into `target/py-site`; `just py-lint`,
  `just py-typecheck`, `just format`, and `.pre-commit-fix.yaml` check and format each
  package with its own config.
- `just py-test` runs each package in default mode and passes all four checks in step 5 (no
  args, second-package-only filter, zero-match filter returning exit `5`, and single file
  path running only that file).
- `just check-agents` and `just check` pass with a clean worktree, and listed docs and
  `CHANGELOG.md` reflect `libpachinko-py` accurately.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T105-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, `just check-agents`, `just test`, `just test-doc-default`,
`just py-lint && just py-typecheck && just py-test`,
`just py-test -k test_libpachinko_only_filter`, `just py-test -k matches_no_test_anywhere`
(expect exit `5`), `just py-test crates/libpachinko-py/tests/test_smoke.py`, then
`just check`.

## Hand-back notes

Quoted outputs are from commit `65b1023`, unless a line names another commit. The commits after
it change only this ticket.

- **Baseline:** `just check` at `84a8bba`, before any edit: "All checks passed and the worktree is
  unchanged."; "242 passed" in the Python tests.
- **Commits:** `978a3b2` (crate, manifest rules, Python gates), `0cd413d` (specification and its
  gates), `0f1f4ae` (handbook), `f997957` and `2134354` (argument types and the constructor in the
  specification), and three after review, `62bd4f6`, `9ef514b` and `65b1023`. `2aa01cd` merges `main`,
  which had added the file of `T107` and nothing else.

### Allowed by the maintainer on 2027-01-01, by question dialog

- One run of `just lock`. It added one entry to `Cargo.lock`, `libpachinko-py 0.1.0`, and left
  `pixi.lock` as it was.
- Changes in four files outside "Files touched", because this ticket made their text untrue:
  `docs/README.md`, `docs/project/terminology.md`, `docs/reference/configuration.md` and decision
  `0043`.

### Differences from this ticket

- **Overflow guard.** `pocket.allium` already refuses `2**63 - 1`, in two rules marked as the team's.
  The Python specification delegates to them and maps the refusal to `NumberOutOfRange`. It has no
  rule of its own for it.
- **Specification gate.** Its wiring landed with the specification, not in step 2. `just check-specs`
  fails on a folder that does not exist.
- **`py-test` without a filter** fails if either package selects no test. Only `-k`, `-m` and
  `--deselect` make it accept exit `5` from one package, or an emptied suite would pass. Paths of both
  packages in one call exit `2` with a message. So does a positional argument with a slash that is not
  under `crates/record-queue-py` or `crates/libpachinko-py`.
- **The filter in "Verification".** No test is called `test_libpachinko_only_filter`, so that filter
  exits `5`. `test_version_is_exported` is the test that only `libpachinko-py` has.
- `len(p)` and `k in p` read the records of the pocket's record queue. The surface in `pocket.allium`
  shows only the held ones.

### Choices of the team, not the maintainer's

- **No wrapper entity.** A Python `Pocket` adds no state, so the rules act on the `Pocket` of
  `pocket.allium`. `OneObjectPerPocket` says that there is one Python object for each pocket.
  Copying or pickling it raises `TypeError`, as in `record-queue-py`, and so does calling `Pocket(...)`:
  only `Pocket.create` makes one.
- **`LostAnswer`.** If an exception such as `RecursionError` interrupts a call, the answer is lost. The
  specification says what the caller can still read, and how to keep the numbers rising. It asks for no
  machinery.

### Limits of `just py-test`

`just check` gives it no arguments, so they do not touch the gate.

- Under a filter, a package with no tests at all looks the same as one without a match.
- `-k` and `-m` must stand alone. In `-vk` the filter is not seen, and the run fails.
- After any other option, a separate value with a slash is taken for a path. It exits `2`, as in
  `--junitxml target/r.xml`, or counts as a path of a package if it begins with one. Write
  `--junitxml=target/r.xml`.

### Verification

| Command | Exit | Result |
| --- | --- | --- |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.47% |
| `just check-specs`, in it | 0 | 4, 2 and 3 files, each "0 errors, 0 warnings, 0 info, 0 findings, 0 unreadable: passed", and "all waivers and config references verified" |
| `just test-doc-default`, `just check-agents`, in it | 0 | passed; `AGENTS.md` has 234 words |
| `just test` | 0 | "61 tests run: 61 passed, 0 skipped" |
| `just plan-spec libpachinko-py` | 0 | 58 obligations, no diagnostic |
| `just model-spec libpachinko-py` | 0 | 2 enums and 3 value types, no diagnostic |

The first row below is from that `just check`. The others were run at `9ef514b`; the commit after it
changes no recipe and no Python test of a package.

| `just py-test` with | Exit | `record-queue-py` | `libpachinko-py` |
| --- | --- | --- | --- |
| no arguments, in `just check` | 0 | 242 passed | 1 passed |
| `-k test_version_is_exported` | 0 | 242 deselected | 1 passed |
| `-k matches_no_test_anywhere` | 5 | 242 deselected | 1 deselected |
| `crates/libpachinko-py/tests/test_smoke.py` | 0 | not run | 1 passed |
| `./crates/libpachinko-py/tests/test_smoke.py::test_version_is_exported -k exported` | 0 | not run | 1 passed |
| `crates/libpachinko-py` | 0 | not run | 1 passed |
| `-v` | 0 | 242 passed | 1 passed |

**Each widened gate was seen to fail,** in a scratch copy, where the recipe that checks the tools' path
was emptied. The copy was of `9ef514b`, and of `65b1023` for
`SPEC_GROUPS`. Nothing else in the table can change between the two:

| Fault | Gate | Seen in |
| --- | --- | --- |
| Unused import, bad format | `py-lint` | each package |
| Wrong type | `py-typecheck` | each package |
| Failing test | `py-test` (exit 1) | each package |
| No tests at all, with no arguments, `-v`, or `-q -x` | `py-test` (exit 5) | each package |
| Only one wheel built | `py-build` | "AssertionError" |
| Deeply nested function | `metrics` | each package |
| Broken enum, stale waiver | `check-specs`, `scripts/check_specs.py` | each package |
| `libpachinko/testing` turned on | `test-doc-default` | `libpachinko-py` |
| Unused dependency | `deps-unused` | `libpachinko-py` |
| The new group, or `crates/pocket/specs/` in it, missing from `SPEC_GROUPS`; the group missing from the `Justfile` too; `SPEC_GROUPS` empty | `tests/scripts/test_check_specs.py` | "FAIL: test_spec_groups_match_the_gate_calls" |
| Forbidden dependency, drifted lint | `tests/scripts/test_check_manifests.py` | both, as unit tests |

`just format` repaired a badly formatted file in each package. Each of the four `ruff` hooks in
`.pre-commit-fix.yaml` repaired its own package and left the other alone. At `f997957`, the `py-lint` and `py-typecheck` hooks
ran for a Python file of either package, and skipped a Rust file. Their configuration has not changed
since.

**What the checker does not see** was compared by a scratch script with `pocket.allium` and
`record-queue.allium`: 5 calls and 1 provided trigger (name, argument names and order), 7 enum values,
6 type names, 2 contract references, 19 field paths, 8 renamed enums and values, 9 refusals, and the
50 arguments inside `ensures`. Nothing was wrong. It first caught a planted mistake of each kind. No
rule changes a field, and every argument in an `ensures` is a parameter of the trigger, a `let` or an
enum value, so none is read too late.

### Traces

Rules without a prefix are in `libpachinko-py.allium`. PK is `pocket.allium`, RQ
`record-queue.allium`. n is the caller's next free number. Both traces were also run on a throwaway
model of PK over the real `record_queue` package, and every assertion of the session held.

#### The session

| Call | Rules | Answer | Pocket afterwards | n |
| --- | --- | --- | --- | --- |
| `create`, number 0, `k1` rank 1 | PyCreatePocket, PK CreatePocket, RQ PublishNewKey | used 2 | queued at 0; `k1` at 1 | 2 |
| `pull(1)` | PK PullOpensHold, RQ PullOpensHeldSet | `k1` rank 1 `v1`, unsettled | held at 0 | 2 |
| `publish` rank 2, number 2 | PyPublish, PK PublishKeepsPlace, RQ DeferBehindHeldVersion | superseded, nothing shed, used 1 | held at 0; `v2` deferred at 2 | 3 |
| `nack("k1", note="bad")` | PyNack, PK NackHeldRecord, RQ NackMarksRecord | `None` | held at 0 | 3 |
| `end_hold(MOVE, position=3)` | PyEndHold, PK EndHoldMovesPocket (1 record, none ends), RQ DeadLetterNackedVersionQueueDeferred | queued; `v1` nacked, "bad" | queued at 3; `k1` rank 2 at 2 | 4 |
| `pull(1)`, `ack("k1")` | PK PullOpensHold; PyAck, PK AckHeldRecord, RQ AckMarksRecord | `v2`; `None` | held at 3 | 4 |
| `end_hold(MOVE, position=4)` | PyEndHold, PK EndHoldIdlesEmptyPocket (1 record, 1 ends), RQ ConsumeAckedRecord | idle, nothing shed; 4 is not used | idle, no position; `k1` remembered at 2 | 4 |
| `publish` rank 1, number 4 | PyPublish, PK PublishKeepsPlace, RQ DropStalePublish | stale, `old` shed, used 0 | idle | 4 |
| `publish` rank 2, number 4 | PyPublish, PK PublishRefusedByRecordQueue, RQ RefusePublishEqualRank | `EqualRank` | idle | 4 |
| `publish` rank 3, number 4 | PyPublish, PK PublishRevivesPocket, RQ PublishNewKey | new key, revived, used 2 | queued at 5; `k1` at 4 | 6 |
| `pull(1)`, `end_hold(PARK)` | PK PullOpensHold; PyEndHold, PK EndHoldParksPocket, RQ RequeueUnsettledRecord | `v3`; parked, nothing shed | parked, no position; `k1` rank 3 at 4 | 6 |
| `pull(1)` | PK RefusePullNotClaimable | `PocketNotClaimable` | parked | 6 |
| `publish` rank 4, number 6 | PyPublish, PK PublishRevivesPocket, RQ Supersede | superseded, `v3` shed, revived, used 1 | queued at 6; `k1` rank 4 at 4 | 7 |

#### Three records, pulled in two calls

The session never holds more than one record, so it cannot show the order of a list. Here the keys are
published in an order that is not their own: `b` at 1, `a` at 2, `c` at 3, each at rank 1, in a pocket
at 0. n is 4.

| Call | Answer | Held, in order |
| --- | --- | --- |
| `pull(2)` | `b`, `a` | `b`, `a` |
| `publish` `b` rank 2, number 4 | superseded, nothing shed, used 1; n is 5 | `b` still at rank 1, `b1` |
| `nack("a", note="bad")` | `None` | the same |
| `pull(5)`, by PK PullAddsToHold | `c` only | `b` unsettled, `a` nacked, `c` unsettled |
| `pull(0)`, by the same rule | an empty list | the same |
| `ack("c")` | `None` | `b` unsettled, `a` nacked, `c` acked |
| `end_hold(KEEP)`, by PK EndHoldKeepsPlace: 3 records, 2 end | queued; shed `b1` superseded, then `a1` nacked, "bad" | none |

Afterwards the pocket is queued at 0 with one record, `b` at rank 2, still at 1. It remembers `a` and
`c`, each at rank 1. Every list is in order of position, not of key, and the shed versions are not grouped by
reason.

### Reviews

One checkpoint, as §14 asks, with a second round on the fixes because a high finding was valid. Builder:
Claude Code, Claude Opus 5.6. Triage: a separate Claude Opus 5.6 session that neither wrote nor reviewed
the change. Sol and Neon also judged each other's findings and Copilot's.

| Reviewer | Model | Lens |
| --- | --- | --- |
| Codex CLI (Sol) | `gpt-6.2-sol`, high | conformance |
| Antigravity CLI (Neon) | Gemini Neon, high | breakage, with faults planted in a scratch copy |
| GitHub Copilot CLI | Claude Sonnet 5.5 | its own `/review`, by reading only, in round 1 |

Round 1, at `2134354` (`ai_tmp/review/T105-1/verdicts.md`): ten findings, nine of them distinct. None
was about a call, a result, an error or the order of the checks.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| C1: `LostAnswer` said that the same publish can be made again | high (Sol), medium (Neon) | Valid, treated as high. Repeated word for word, it can offer a number that is already used. It now asks for a fresh one |
| C2: `LostAnswer` said that the properties tell whether the call finished | medium | Valid in part, low. They show the state, and no more is promised now |
| C3: nothing said that a limit above `2**63 - 1` pulls every queued record | high, then medium | Valid in part, low. The ticket says it, but no machine holds so many records. Added |
| B1: the unit tests passed when the new group left `SPEC_GROUPS` | medium | Valid. A test now compares the groups with the gate calls |
| B2: any argument made `py-test` forgive an emptied suite | medium | Valid, low: `just check` gives none. Only a filter does so now |
| B3, and Copilot 3: `py-test` refused a package folder without a final slash, and a filter value with a slash | low | Valid in part. Both fixed. Other pytest options are not parsed |
| Copilot 1: `ArgumentTypes` and `ContainerInspection` disagreed on `42 in pocket` | medium | Valid, low. The ticket says `False`. The exception is stated now |
| Copilot 2: the form of the local `Refused` was not stated | medium | Valid in part, low. Stated in the Vocabulary. `core/Refused` would be wrong, because the check is this layer's |
| Copilot 4: two parts of the recipe share a shell variable | low | Rejected. Nothing fails, and both other reviewers agree |

Round 2, the fixes only, at `b466b03` (`ai_tmp/review/T105-1-2/verdicts.md`): all fixes hold, and nothing
high is left, so there was no third round. The triage session checked the changes in `65b1023`.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| R2-C1: `LostAnswer` near the last number | medium, then low (Sol) | Valid in part. A refused offer changes nothing. One sentence now says "may not know" |
| R2-D1, R2-D2: two inexact places in these notes | low | Valid. Corrected |
| B1a: the new test passed when two files changed together | medium (Neon), low (Sol) | Valid in part, low. The groups must now cover every `specs/` folder |
| B2a: `-vk` is not seen as a filter | low | Valid. It fails, and never passes wrongly. Stated under "Limits" |

### Left for later tickets

- **`T106`** speaks of a `PyPocket`. There is no such entity: read "the Python `Pocket`". It should also
  cover `OneObjectPerPocket` and `LostAnswer`, which it does not list.
- These say nothing untrue, and are incomplete: the comment on `pyo3` in `Cargo.toml`, the rows for
  crates and for "caller" in `docs/project/terminology.md`, and the first drawing in
  `docs/explanation/specifications.md`.
- Still open, as the maintainer wished: seeing a parked pocket, and deleting one.
