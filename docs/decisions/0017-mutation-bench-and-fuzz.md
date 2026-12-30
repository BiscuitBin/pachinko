---
title: "Decision 0017: Mutation testing and benchmarks"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_mutation_bench_fuzz]
requires: []
---

# Decision 0017: Mutation testing and benchmarks

## Context

Line coverage shows that a line ran, while leaving open whether assertions would catch a
behaviour change. Timing benchmarks are sensitive to machine load and produce unreliable
signals in CI.

## Decision

We will run `just mutants` weekly in CI and by hand over the whole workspace using
`cargo test` so doctests count. Mutation testing stays outside required checks, with no
score threshold and no diff-only run. Every surviving mutant needs a stronger assertion or
an explanation in `.cargo/mutants.toml` showing nobody could observe the difference.

We will run benchmarks only by hand and never in CI. No benchmark exists today: the
earlier one used divan and was removed with the code.

## Status

Accepted. Fuzzing and load generation were removed by
[decision 0037](0037-clean-slate.md).

## Consequences

Mutation reports expose weak assertions without slowing pull requests, while requiring a
person to read and act on each report. Constructors named `new` are skipped by mutation
testing and need deliberate tests.

Requiring a minimum mutation score later needs a new decision record.
