---
title: "Repository map"
kind: "project"
audience: [contributor, maintainer, agent]
canonical_for: [repository_layout]
requires: []
---

# Repository map

This Cargo workspace holds four crates: the multi-pocket library `libpachinko`, the
service `pachinko`, the single-pocket library `record-queue` (working placeholder name),
and its PyO3 Python bindings `record-queue-py`, beside the handbook, specifications and
tooling.

```text
crates/libpachinko/       The library: multi-pocket domain; performs no effect (stub)
crates/pachinko/          The service: supplies the effects (stub)
crates/record-queue/      The single-pocket record queue; performs no effect (stub)
crates/record-queue/specs/ Isolated Allium specifications for record-queue
crates/record-queue-py/   PyO3 Python bindings, stubs, and pytest suite (stub)
crates/record-queue-py/specs/ Allium specification for the Python interface
docs/                     This handbook; manifest.yml registers every page
docs/specs/               The root Allium specification: decides pachinko behaviour
docs/decisions/           Why the project is built this way
scripts/                  First run, effects, public-API, agent, manifest, pin, diagrams, ticket shell checks
tests/fixtures/           Positive-control crates for the effects and public-api gates
tests/scripts/            Unit tests for the Python check scripts
double/diagrams/          Four figures from the removed Python double
.scratch/tickets/         Work orders
.scratch/research/        Research reports; not work orders
.agents/skills/           Vendored Allium skills; .claude/ and .codex/ mirror them
allium-skill-reference/   Vendored material for the Allium skills; do not edit
.github/                  CI, release and Pages workflows; the setup action
Justfile                  Every supported command
AGENTS.md                 Rules for all work here; read before a change
CONTRIBUTING.md           Where a contributor starts
target/ .pixi/ .tools/ ai_tmp/ mutants.out/   Ignored by Git; never commit
```

`pachinko` depends on `libpachinko` and `record-queue-py` depends on `record-queue`, never
the reverse ([decision 0001](../decisions/0001-library-and-service.md),
[decision 0041](../decisions/0041-record-queue-crate-and-python-bindings.md); enforced by
Cargo and `dependency-policy`).

`.pixi/` and `.tools/` belong to one worktree, so each new worktree runs `just initialize`
([`.scratch/tickets/CONVENTIONS.md`](../../.scratch/tickets/CONVENTIONS.md)). The `bg-*` checkers
come from `biscuit-games-tooling` in [`pyproject.toml`](../../pyproject.toml), outside
`scripts/`.

Each root configuration file explains its own keys in comments.
[Configuration](../reference/configuration.md) lists the pins and settings to change
together, and `just --list` lists the recipes.
