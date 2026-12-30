---
id: T91
title: "Research further CI speed gains"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t91-ci-speed-follow-up
estimated_size: M
---

# T91: Research further CI speed gains

## Context

On 2026-12-29 the maintainer asked for CI to finish within 30 seconds, measured from the
trigger to the required `check` job completing, for at least nine in ten warm runs. Decision
0041 records the design that came out of that work: three jobs, `image`, `lint` and
`check`, that start together, with `check` watching the other two. The maintainer then
chose to keep those gains and leave further research to this ticket.

Trigger to `check` complete, measured on 2026-12-30. Each sample is one push and reruns of it:

| Case | Commit | Seconds, sorted | Within 30 s |
| --- | --- | --- | --- |
| Before the change | several on `main` and pull requests | 52 to 63 | none |
| Warm, nothing under `crates/` changed | `ae815d3` | 25, 27, 27, 27, 27, 27, 29, 29, 30, 33 | 9 of 10 |
| Warm, a file under `crates/` changed | `11d8640` | 28, 29, 29, 30, 36, 39 | 4 of 6 |

So the target is met when the Docker image can reuse its layers, and not yet when Rust code
changes.

A warm run is one where every cache already holds what the run needs. All figures here come
from stub crates with no external dependencies, on GitHub's free `ubuntu-latest` runners.

## Where the time goes

Approximate figures for a warm run, measured on 2026-12-30:

| Part | Seconds | Within our control |
| --- | --- | --- |
| GitHub starts the job | 7 to 9, and up to 12 | No |
| `check`: job setup and checkout | 2 to 3 | Little |
| `check`: restore one 444 MB archive and prove it | 5 to 9 | Yes |
| `check`: Rust gates | 3 to 4 | Yes |
| `check`: upload `lcov.info` | 1 to 2 | Yes |
| `check`: see that the last other job has finished, then end | 3 to 4 | Partly |
| `image`: build when `crates/` changed | 11 to 18 | Yes |
| `image`: build when nothing it uses changed | 2 to 13, usually under 7 | Partly |

## Goal

A short report that says which of the leads below are worth doing, with a measured saving
and a cost for each, and one pull request with the changes the maintainer accepts.

## Non-goals

- Removing or weakening a gate, or lowering a threshold.
- Speeding up `just check` on a developer's machine.

## Files touched

| File | Change |
| --- | --- |
| `.scratch/research/ci-speed/` | new: the report and the raw timings |
| `.github/workflows/ci.yml`, `.github/actions/ci-cache/action.yml` | the accepted changes |
| `scripts/ci-gates.sh`, `scripts/ci-toolchain.sh`, `scripts/wait_ci_jobs.py` and their tests | the accepted changes |
| `docs/reference/quality-gates.md`, `docs/decisions/` | whatever the accepted changes make untrue |

## Leads

Each lead is an idea, not a finding, unless it says it was measured.

1. **A smaller archive for `check`.** The pixi environment carries tools that only other
   jobs use, such as `cargo-mutants` and `cargo-semver-checks`. The toolchain carries LLVM
   tools that no gate runs. Measure the restore time with each group left out.
2. **Native parallel steps.** GitHub added `background` and `parallel` steps in June 2026.
   They could restore caches at the same time. On 2026-12-30 the pinned `actionlint` 1.7.12
   rejected the syntax and upstream support was still an open pull request
   (`https://github.com/rhysd/actionlint/pull/694`). Start by checking whether a release
   supports it.
3. **The coverage upload.** Nothing reads the `lcov` artefact. Ask whether it is still
   wanted; the coverage gate does not depend on it.
4. **The image build when Rust code changes. Start here:** it is what keeps those runs over
   30 seconds. Layer reuse does not help there, and most of the time is the download and
   unpacking of the 292 MB `rust` base image. Look for a smaller base image, or a build
   stage that needs less of it. Saving the base image in GitHub's cache (`mode=max`) was
   tried: a partial match then took 15 to 21 seconds to fetch it, against about 3 from
   Docker Hub.
5. **Seeing sooner that a job has finished.** GitHub's API reports a finished job a second
   or more late. Look for an earlier signal that still fails closed.
6. **Larger runners.** They cost money by the minute, and the maintainer ruled them out for
   the first round. Price them only if the free options fall short.
7. **Cold runs.** After a pin changes, one run took 105 seconds, mostly preparing hook
   environments. When the `rustqual` pin itself changes, compiling it adds almost 3 minutes.
   The first run on `main` after such a merge is cold too. Find out what a prebuilt tool
   archive would cost to maintain.
8. **Cache storage.** On 2026-12-30 the repository held 10.5 GB of caches, over GitHub's
   default limit of 10 GB, partly from this work's experiments. Each new key adds about
   730 MB for `check` and `lint` together. Check whether eviction makes warm runs cold.
9. **CodeQL.** GitHub's default setup scans every pull request, and its Rust analysis took
   133 to 166 seconds in three runs. It is not a required check, so it does not hold up a
   merge. Moving it to pushes on `main` and a weekly run would mean a finding appears after
   the merge. That is a security setting, so the maintainer decides.

## Steps

1. Measure again before changing anything. The figures above will be stale once the crates
   have real code and dependencies.
2. Time at least ten warm runs of the unchanged workflow, with at least two that change a
   file under `crates/`. Read `run_started_at` and the `check` job's `completed_at` from the
   API; a rerun keeps its original `created_at`, so do not use that.
3. Test one lead at a time, in one experiment each. Report the saving with the number of runs.
4. Stop and ask before any lead that adds cost, a permission, a published image, or a
   change to a security setting.

## Acceptance criteria

- The report gives a before and after time, with run counts, for every lead it tried, and a
  reason for every lead it did not.
- Every recipe that `just check` runs still runs in CI, and `tests/scripts/test_ci_gates.py`
  still proves it.
- A deliberately failed `lint` and a deliberately failed `image` each turn `check` red, shown
  by a quoted run.

## Verification

- `just check` passes.
- The final timings name the commit and the run they came from.

## Hand-back notes

None yet.

## Open points

- Whether 30 seconds is still the right target once the crates have dependencies.
