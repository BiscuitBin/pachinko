---
title: "Decision 0022: A Quint model of the queue"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_quint_model]
requires: []
---

# Decision 0022: A Quint model of the queue

## Context

The Allium checker validates syntax and structure while leaving behavioural invariants
unchecked. We wanted an executable Quint model to check queue properties before building
the service.

## Decision

We maintained a Quint model derived from [the specification](../specs/pachinko.allium)
and checked properties, reachability witnesses, and seeded mutants in CI.

## Status

Superseded by [decision 0037](0037-clean-slate.md).

## Consequences

A green run proves value only when a deliberately false property fails, every rule is
reached, and seeded faults are caught. Our model covered five steps over tiny domains with
no liveness. If a model returns, treat any counterexample as a transcription error or a
maintainer question, never a reason to weaken a property.
