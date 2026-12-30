---
title: "Decision 0004: Hook runner and checkers"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_python_toolchain]
requires: []
---

# Decision 0004: Hook runner and checkers

## Status

Accepted.

## Context

The repository uses shared house checks for the documentation contract, the agent
contract, ordered gate runs, the Allium runner, and secret scanning. They are written in
Python, which a Rust repository would not otherwise need.

## Decision

We will run Git hooks through `prek` and use the shared Python package
`biscuit-games-tooling` for documentation validation, the gate runner, and the
secret-scanner wrapper. The agent-contract checker moved to
[`scripts/check_agents.py`](../../scripts/check_agents.py)
([decision 0039](0039-rules-live-in-checks.md)), removing the Svelte runes sentence that
`bg-validate-agents` previously required in `AGENTS.md`. The Allium checker moved to the
`alliumpy` wheel and [`scripts/check_specs.py`](../../scripts/check_specs.py)
([decision 0040](0040-alliumpy-as-the-allium-checker.md)).

## Consequences

The shared checks match those of sibling projects, and their updates arrive as pin moves. Rust contributors must install a Python toolchain, which
[decision 0011](0011-tool-manager.md) manages through pixi.

Revisit if `biscuit-games-tooling` moves its checkers out of Python.
