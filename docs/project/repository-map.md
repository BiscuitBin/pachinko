---
title: "Repository map"
kind: "project"
audience: [contributor, maintainer, agent]
canonical_for: [repository_layout]
requires: []
---

# Repository map

This Cargo workspace holds six crates: the board library `libpachinko`, its PyO3 Python
bindings `libpachinko-py`, the service `pachinko`, the library for one pocket `pocket`, the
library for the queue inside a pocket `record-queue` (working placeholder name), and its
PyO3 Python bindings `record-queue-py`, beside the handbook, specifications and tooling.
`gleam/` holds a second implementation of the service, in Gleam on the BEAM
([decision 0044](../decisions/0044-gleam-toolchain-and-packages.md)).

```text
crates/libpachinko/       The library: the board and its leases; performs no effect (stub)
crates/libpachinko-py/    PyO3 Python bindings for the pocket, and later the board
crates/libpachinko-py/specs/ Allium specification for the Python pocket
crates/pachinko/          The service: supplies the effects (stub)
crates/pocket/            One pocket; performs no effect
crates/pocket/specs/      Allium specification for one pocket
crates/record-queue/      The single-pocket record queue; performs no effect
crates/record-queue/specs/ Isolated Allium specifications for record-queue
crates/record-queue-py/   PyO3 Python bindings, stubs, and pytest suite
crates/record-queue-py/specs/ Allium specification for the Python record queue
gleam/                    The service in Gleam; package and OTP application `pachinko`
gleam/src/*_ffi.erl       The Erlang between Gleam and `cowboy`, the HTTP server
gleam/manifest.toml       The locked Hex packages; Gleam writes it
docs/                     This handbook; manifest.yml registers every page
docs/specs/               Allium specification for the board and its pocket queue
docs/decisions/           Why the project is built this way
scripts/                  First run, effects, public-API, agent, manifest, pin, diagrams, ticket shell, Gleam checks
scripts/gleam-tools/      A stand-in for `rebar3`, which builds `cowboy`, `ranch` and `cowlib`
tests/fixtures/           Positive-control crates for the effects and public-api gates
tests/scripts/            Unit tests for the Python check scripts
double/diagrams/          Four figures from the removed Python double
.scratch/tickets/         Work orders
.scratch/gleam-service/   Work orders and rulings for gleam/
.scratch/research/        Research reports; not work orders
.agents/skills/           Vendored Allium skills; .claude/ and .codex/ mirror them
allium-skill-reference/   Vendored material for the Allium skills; do not edit
.github/                  CI, release and Pages workflows; the setup action
Justfile                  Every supported command
AGENTS.md                 Rules for all work here; read before a change
CONTRIBUTING.md           Where a contributor starts
target/ gleam/build/ .pixi/ .tools/ ai_tmp/ mutants.out/   Ignored by Git; never commit
```

`pachinko` and `libpachinko-py` depend on `libpachinko`, `libpachinko-py` on `pocket`, and
`pocket` and `record-queue-py` on `record-queue`, never the reverse. `libpachinko` will depend
on `pocket` ([decision 0001](../decisions/0001-library-and-service.md),
[decision 0041](../decisions/0041-record-queue-crate-and-python-bindings.md),
[decision 0043](../decisions/0043-pocket-crate-and-libpachinko-py.md); enforced by Cargo
and `dependency-policy`).

`.pixi/` and `.tools/` belong to one worktree, so each new worktree runs `just initialize`
([`.scratch/tickets/CONVENTIONS.md`](../../.scratch/tickets/CONVENTIONS.md)). The `bg-*` checkers
come from `biscuit-games-tooling` in [`pyproject.toml`](../../pyproject.toml), outside
`scripts/`.

Each root configuration file explains its own keys in comments.
[Configuration](../reference/configuration.md) lists the pins and settings to change
together, and `just --list` lists the recipes.
