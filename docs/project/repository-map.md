---
title: "Repository map"
kind: "project"
audience: [contributor, maintainer, agent]
canonical_for: [repository_layout]
requires: []
---

# Repository map

This Cargo workspace holds two crates, the library `libpachinko` and the service
`pachinko`, beside the handbook, specifications and tooling.

```text
crates/libpachinko/       The library: the domain; performs no effect (stub)
crates/pachinko/          The service: supplies the effects (stub)
docs/                     This handbook; manifest.yml registers every page
docs/specs/               The Allium specification: decides behaviour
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

`pachinko` depends on `libpachinko`, never the reverse
([decision 0001](../decisions/0001-library-and-service.md); enforced by Cargo and
`dependency-policy`).

`.pixi/` and `.tools/` belong to one worktree, so each new worktree runs `just initialize`
([`.scratch/tickets/CONVENTIONS.md`](../../.scratch/tickets/CONVENTIONS.md)). The `bg-*` checkers
come from `biscuit-games-tooling` in [`pyproject.toml`](../../pyproject.toml), outside
`scripts/`.

Each root configuration file explains its own keys in comments.
[Configuration](../reference/configuration.md) lists the pins and settings to change
together, and `just --list` lists the recipes.
