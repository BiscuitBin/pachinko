---
title: "Decision 0041: Required check runs gates and watches sibling jobs"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_parallel_ci_check]
requires: []
---

# Decision 0041: Required check runs gates and watches sibling jobs

## Status

Accepted. Replaces the separate `needs` aggregator in
[decision 0028](0028-ci-quint-exempt-paths.md); the sole required `check` job and its
base-branch change guard remain in force.

## Context

Branch protection requires one job, `check`. When `check` was a separate final job waiting
on `needs`, GitHub queued and ran it 8 to 10 seconds after the last gate job finished.
Folding every gate onto one four-CPU runner removed that tail, but disk writes and CPU
contention stretched warm runs to 41 to 46 seconds. Both figures were measured on
2026-12-30 with stub crates and no external dependencies.

## Decision

Three gate jobs start together in [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml)
with no `needs` and no separate aggregator job: `image`, `lint`, and `check`.

- `check` remains the one required check. It runs the base-change guard first, runs the
  Rust gates (including `fmt-check` and `deps-unused`), uploads `lcov.info`, runs
  `just check-clean`, and finishes by running
  [`scripts/wait_ci_jobs.py`](../../scripts/wait_ci_jobs.py).
- The waiter polls this run attempt's jobs endpoint on the GitHub Actions API every
  1 second for the first 45 seconds, then every 5 seconds until a 360-second deadline.
- The waiter fails closed. It requires `lint` and `image` (`REQUIRED_JOBS`) to be present,
  and requires every job entry listed in the attempt except `check` and `semver` to finish
  with conclusion `success`. Because GitHub omits a job with unmet `needs` until it can
  start, [`tests/scripts/test_wait_ci_jobs.py`](../../tests/scripts/test_wait_ci_jobs.py)
  enforces that every job in `ci.yml` appears in `REQUIRED_JOBS` or `EXEMPT_JOBS` and that
  no gate job uses `needs`. Any non-success conclusion fails immediately; API errors,
  invalid `run_attempt` values, incomplete pages, or missing jobs retry until the deadline
  and then fail.
- Only `check` receives `actions: read`. Besides `actions/checkout` (which receives the
  default token and does not keep it because `persist-credentials: false`), its token is
  passed only to the `install-tools` cache-miss step and to the final wait step. No other
  job receives `actions: read`.
- `lint` skips `fmt-check` and `deps-unused` (which run in `check`) so `lint` needs no
  Rust toolchain, keeps `PREK_HOME` in `/dev/shm`, and runs the pre-commit hooks alongside
  the script unit tests. `image` moves Docker storage onto `tmpfs` and reuses the final
  image's layers saved from `main` with `mode=min` (scope `image-min`), rather than
  `mode=max`, because a partial match under `mode=max` fetched the 292 MB base image from
  GitHub's cache more slowly than pulling it from Docker Hub.

## Consequences

| Consequence | Kind |
| --- | --- |
| Removes the 8 to 10 second aggregator tail while keeping three dedicated runners | Good |
| A new gate job must be added to `REQUIRED_JOBS` (with no `needs`), enforced by unit tests, and the waiter also requires any listed non-exempt job to succeed | Good |
| `check` needs `actions: read` so it can query the attempt jobs API | Neutral |
| Relies on the GitHub Actions jobs API and its 1,000 requests/hour token limit, bounded by the 1 s / 5 s polling cadence | Neutral |
| `check` holds its runner while waiting if a sibling job finishes later, and fails if the API is unreachable past the deadline | Bad |
| Re-running one sibling job alone is expected not to re-run `check` because `check` has no `needs` (not triggered in testing); a green `check` could stand beside a failed single-job rerun or stay red after a flaky sibling passes, so use "Re-run failed jobs" or "Re-run all jobs" | Bad |
