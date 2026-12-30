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
scripts/                  First run, effects gate, diagrams, ticket shell check
tests/fixtures/           A crate that breaks each effects ban once
double/diagrams/          Four figures from the removed Python double
.scratch/tickets/         Work orders
.scratch/research/        Research reports; not work orders
.agents/skills/           Agent procedures; .claude/ and .codex/ point here
allium-skill-reference/   Vendored material for the Allium skills; do not edit
.github/                  CI, release and Pages workflows; the setup action
Justfile                  Every supported command
AGENTS.md                 Rules for all work here; read before a change
CONTRIBUTING.md           Where a contributor starts
target/ .pixi/ .tools/ ai_tmp/ mutants.out/   Ignored by Git; never commit
```

## Boundaries and tooling layout

`pachinko` depends on `libpachinko`, never the reverse
([`AGENTS.md`](../../AGENTS.md) invariant 5;
[decision 0001](../decisions/0001-library-and-service.md)).

Unit tests live in the module they test under `#[cfg(test)]`, integration tests live in
`crates/*/tests/`, and public items carry doctests ([`AGENTS.md`](../../AGENTS.md);
[decision 0009](../decisions/0009-rust-quality-gate.md)).

`.pixi/` and `.tools/` belong to one worktree, so each new worktree runs `just initialize`
([`.scratch/tickets/README.md`](../../.scratch/tickets/README.md)). The `bg-*` checkers
come from `biscuit-games-tooling` in [`pyproject.toml`](../../pyproject.toml), outside
`scripts/`.

Root configuration files are listed in [Configuration](../reference/configuration.md), and
`Justfile` recipes in [Commands](../reference/commands.md).
