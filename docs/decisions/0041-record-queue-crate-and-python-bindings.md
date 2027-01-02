---
title: "Decision 0041: Single-pocket record queue crate and PyO3 bindings"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_record_queue_and_python_bindings]
requires: []
---

# Decision 0041: Single-pocket record queue crate and PyO3 bindings

## Status

Accepted. Extends [decision 0001](0001-library-and-service.md).

## Context

The queue within a single pocket can be specified, implemented, and tested on its own,
below the board and its pockets ([decision 0043](0043-pocket-crate-and-libpachinko-py.md)).
We also want a Python interface built with PyO3 for interactive testing and possible
general use.

Putting PyO3 directly inside the pure Rust crate would clash with three workspace rules:
`unsafe_code = "forbid"` in [`Cargo.toml`](../../Cargo.toml) (PyO3 macros expand to
`#[allow(unsafe_code)]`), the effect-free library gate ([decision 0008](0008-std-library.md)),
and workspace builds with `--all-features` and `--feature-powerset` (which clash with
`pyo3/extension-module`).

## Decision

We will split the single-pocket record queue into two crates under `crates/` (working
placeholder names `record-queue` and `record-queue-py`), with isolated Allium
specifications and pixi-managed Python tooling.

```mermaid
flowchart LR
    P["record-queue-py (PyO3)"] -->|"depends on"| R["record-queue (pure Rust)"]
    S["crates/record-queue/specs/"] -.->|"governs"| R
    T["crates/record-queue-py/specs/"] -.->|"governs"| P
    T -->|"imports"| S
```

- **`crates/record-queue`**: pure `std` library crate inheriting workspace lints
  (`unsafe_code = "forbid"`). Held to `just effects`, `just public-api`, `just metrics`,
  `just test-doc-default`, and `just coverage`. Depends on no sibling crate. Releases are
  deferred until the final crate name is settled and added to `.github/workflows/release.yml`.
- **No effect traits in `record-queue`** (decided on 2026-12-30, ticket T91): callers pass
  plain values, such as the `arrival` that orders records, so the record queue needs no
  clock and no other effect. `libpachinko` keeps the effect traits
  ([decision 0003](0003-effects-behind-traits.md)) and passes in what it reads from them. A
  shared effects crate and traits local to `record-queue` were both rejected, because
  nothing in the record queue's specification would use them.
- **Rank memory in `record-queue`** (decided on 2026-12-31): a record queue remembers the rank
  at which each key last left it, so that an older version cannot come back later. It does so
  through a memory it is configured with when it is created: a Rust trait, with built-in
  implementations only. The trait names no effect. The first implementation keeps every key in
  one map, because that is the simplest one that is always right. A limit on the number of keys
  is deferred, and the trait lets a later memory add one without changing the publish rules. A
  Python caller picks a built-in memory by name. Memories written in Python were rejected: their
  code would run in the middle of a publish, where it is slower, can raise errors and can call
  back into the queue.
- **`crates/record-queue/specs/`**: isolated Allium 3 specifications describing the
  single-pocket queue at its own level of abstraction, verified by `just check-specs`
  alongside `docs/specs/`.
- **`crates/record-queue-py/specs/`** (added on 2026-12-30): a separate Allium 3
  specification for what the Python interface adds, such as `with` blocks and the
  `on_shed` callback. It imports the core module, never the reverse, so the core stays the
  contract of the Rust crate alone.
- **`crates/record-queue-py`**: thin PyO3 binding crate (`cdylib` and `rlib`) with a mixed
  Python package (`python/record_queue/`), PEP 484 stubs (`_native.pyi`), `py.typed`, and
  `pytest` tests. Mirrors workspace lints (checked for drift by `scripts/check_manifests.py`)
  with `unsafe_code = "deny"` so PyO3 macro expansions compile while `deny`,
  `no-allow-attributes`, and `no-expect-unsafe-code` together block hand-written `unsafe`.
  Enables `pyo3/extension-module` only in `crates/record-queue-py/pyproject.toml` for
  `maturin` wheel builds, while `Justfile` test, coverage, snapshot, and mutation recipes
  expose `.pixi`'s `libpython` for Rust unit tests.
- **Python tooling and gates**: pin `maturin`, `pytest`, `ruff`, and `ty` in
  [`pyproject.toml`](../../pyproject.toml) and `pixi.lock` ([decision 0011](0011-tool-manager.md)).
  Build wheels offline into `target/wheels/` and unpack into `target/py-site/` (with
  `pytest` and `ruff` caches directed under root `target/`) so nothing is written inside
  `crates/` and `just check-clean` stays green. Add `py-lint`, `py-typecheck`, and
  `py-test` to `just check` and CI.

## Consequences

| Consequence | Kind |
| --- | --- |
| `record-queue` stays pure, `unsafe`-free, and independently specified | Good |
| Interactive testing (`just py-shell`) and automated Python checks work offline with a clean worktree | Good |
| `crates/record-queue-py/Cargo.toml` mirrors workspace lints, guarded against drift by `scripts/check_manifests.py` | Neutral |
| The rank memory keeps one entry for each key that has left the queue, with no limit yet; the queue reports how many there are | Bad |
| Renaming the placeholder crates touches manifests, gate scripts, and CI together | Neutral |

Revisit when the final crate name is chosen, if `record-queue` ever needs an effect, if the
keys of a long-running queue no longer fit in memory, or if the Python package is published on
PyPI.
