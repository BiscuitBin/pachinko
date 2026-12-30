---
title: "Decision 0028: Skipping Quint jobs in CI"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_ci_quint_exempt]
requires: []
---

# Decision 0028: Skipping Quint jobs in CI

## Status

Superseded by [decision 0037](0037-clean-slate.md) for Quint path exemptions and by
[decision 0041](0041-parallel-ci-check-watchers.md) for the separate `needs` aggregator.
The sole required `check` job and its base-branch change guard remain in force.

## Context

When CI skipped slow Quint jobs on unrelated pull requests, branch protection risked
hiding wrongly skipped jobs or trusting stale merges after a base-branch change.

## Decision

We skipped the Quint jobs only when every changed path was on an exempt list; that part
went with Quint. We keep one required `check` job in `.github/workflows/ci.yml` naming
every gate job so a wrongly skipped job cannot hide. `check` fails any run started by a
base-branch change, because GitHub may supply the merge commit from before the change
(seen in one of two trials). Push again, or close and reopen, to test the new base.

## Consequences

| Consequence | Kind |
| --- | --- |
| Guards against mistakes; hostile pull requests run their own workflow copy | Neutral |
| Accepted gaps: title edit before new merge arrives, rerun of an older green run, or old base lacking the step | Bad |
| A green `check` can be out of date once the base moves on | Bad |
| Lesson: to skip a costly job by path, list exempt paths so unknown paths still run it | Good |
