---
title: "Decision 0042: Plain CI jobs over custom speed code"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_plain_ci_jobs]
requires: []
---

# Decision 0042: Plain CI jobs over custom speed code

## Status

Accepted. Keeps the one required `check` job from
[decision 0028](0028-ci-quint-exempt-paths.md).

## Context

We tried to bring CI under 30 seconds with custom code: a parallel gate runner, one cache
archive for each job, Docker storage in memory, and a script that let `check` watch the
other jobs through GitHub's API. It came to about 1,500
lines with its tests. A review then compared each part with the simplest thing that does
the same job.

| Custom part | What it saved | Problem |
| --- | --- | --- |
| Parallel gate runner | No measurable time against separate jobs | Gates competed for one runner |
| One cache archive for each job | About 15 seconds, 11 of them the Rust download | A standard cache step can keep the toolchain |
| `check` watching other jobs | About 10 seconds: the wait for a final job | Re-running one job alone could leave an old green `check` |
| Docker storage in memory | About 6 seconds of `image` | `image` was not the slowest job |

We timed all three designs on 2026-12-30 with warm caches, including compiled
dependencies, from trigger to `check` complete:

| Design | Seconds, sorted | Median |
| --- | --- | --- |
| Before | 59, 61, 62, 63, 65 | 62 |
| Plain jobs (this decision) | 45, 49, 49, 51, 51, 58 | 50 |
| Custom code | 36, 39, 40, 41, 47 | 40 |

The custom code was faster, but none of the designs met 30 seconds.

## Decision

- Each gate job in [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs `just`
  recipes as ordinary steps. The jobs run side by side, and `check` lists them in `needs`.
- [`.github/actions/setup`](../../.github/actions/setup/action.yml) caches the pinned Rust
  toolchain with `actions/cache`. Only a job that runs hooks prepares them.
- A gate that `just lint` already runs as a hook has no step of its own.
- `image` saves the final image's layers from `main` only, with `mode=min`. With `mode=max`,
  a partial match fetched the 292 MB base image in 15 to 21 seconds, against about 3 from
  Docker Hub.
- Before adding custom code for speed, measure the plain version with warm caches.

## Consequences

| Consequence | Kind |
| --- | --- |
| A re-run of any gate job also re-runs `check` | Good |
| Each gate is a step with its own log and time | Good |
| No job needs more than `contents: read` | Good |
| The final `check` job adds about 10 seconds, most of the gap to the custom code | Bad |
| CI does not meet the 30-second target; ticket T92 holds the next leads | Bad |
