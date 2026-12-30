---
title: "Decision 0031: Sharding Quint runs by cost"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_quint_cost_cut]
requires: []
---

# Decision 0031: Sharding Quint runs by cost

## Context

Positional sharding stacked expensive Quint properties and mutants into the same CI legs,
and nothing enforced our per-job CI time ceiling.

## Decision

We dealt Quint property and mutant shards by measured runtime cost and added an explicit
per-job elapsed-time check in CI.

## Status

Superseded by [decision 0037](0037-clean-slate.md).

## Consequences

A CI time limit that nothing enforces was broken unnoticed. Splitting slow work by
measured cost beat splitting it by position.
