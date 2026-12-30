---
id: T92
title: "Research further CI speed gains"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t92-ci-speed-follow-up
estimated_size: M
---

# T92: Research further CI speed gains

## Context

On 2026-12-29 the maintainer asked for CI to finish within 30 seconds, measured from the
trigger to the required `check` job completing, for at least nine in ten warm runs. A first
design used custom code and got close. The maintainer then chose plain jobs, which cost
about 10 seconds more and about 1,500 fewer lines. Decision 0042 records why.

Trigger to `check` complete, measured on 2026-12-30 on GitHub's free `ubuntu-latest`
runners. Each row is reruns of one commit on pull request 130, with every cache already
filled:

| Design | Commit | Seconds, sorted | Median |
| --- | --- | --- | --- |
| Before, `main`'s CI files | `5967a23` | 59, 61, 62, 63, 65 | 62 |
| Plain jobs, now in use | `d713ea0` | 45, 49, 49, 51, 51, 58 | 50 |
| Custom code, removed | `8e866df` | 36, 39, 40, 41, 47 | 40 |

These commits changed no file under `crates/`. A change there makes the Rust jobs and the
image build slower, and that has not been timed with the plain design.

## Where the time goes

Approximate figures from three plain runs on 2026-12-30:

| Part | Seconds | Within our control |
| --- | --- | --- |
| GitHub starts the first jobs | 5 to 9 | No |
| `lint`, usually the slowest job | 32 to 37 | Yes |
| `lint`: setup, which includes the hook environments | 17 to 21 | Yes |
| `rust` | 24 to 34 | Yes |
| `python` and `coverage` | 17 to 27 | Yes |
| `image` | 19 to 26 | Partly |
| Start and run the final `check` job | 8 to 10 | Partly |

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
| `.github/workflows/ci.yml`, `.github/actions/setup/action.yml` | the accepted changes |
| `docs/reference/quality-gates.md`, `docs/decisions/` | whatever the accepted changes make untrue |

## Leads

Each lead is an idea, not a finding, unless it says it was measured.

1. **The final `check` job. Start here.** It costs about 10 seconds. Requiring each gate
   job directly in branch protection would remove the wait. The costs: the setting must
   change whenever a job is added or renamed, and GitHub accepts a skipped required job as
   a pass, so no gate job may use `if:` or `needs:`. It is a repository setting, so the
   maintainer decides.
2. **The `lint` job.** It is usually the slowest. Try moving `just check-agents` to a job
   with time to spare, and a smaller pixi environment without tools that only other jobs
   use, such as `cargo-mutants` and `cargo-semver-checks`.
3. **Native parallel steps.** GitHub added `background` and `parallel` steps in June 2026.
   They could restore caches at the same time. On 2026-12-30 the pinned `actionlint` 1.7.12
   rejected the syntax and upstream support was still an open pull request
   (`https://github.com/rhysd/actionlint/pull/694`). Start by checking whether a release
   supports it.
4. **The coverage upload.** Nothing reads the `lcov` artefact. Ask whether it is still
   wanted; the coverage gate does not depend on it.
5. **The image build when Rust code changes.** With stub crates, it was what kept those
   runs over 30 seconds. Layer reuse does not help there, and most of the time is the download and
   unpacking of the 292 MB `rust` base image. Look for a smaller base image, or a build
   stage that needs less of it. Saving the base image in GitHub's cache (`mode=max`) was
   tried: a partial match then took 15 to 21 seconds to fetch it, against about 3 from
   Docker Hub.
6. **Larger runners.** They cost money by the minute, and the maintainer ruled them out for
   the first round. Price them only if the free options fall short.
7. **Cold runs.** After a pin changes, one run took 105 seconds, mostly preparing hook
   environments. When the `rustqual` pin itself changes, compiling it adds almost 3 minutes.
   The first run on `main` after such a merge is cold too. Find out what a prebuilt tool
   archive would cost to maintain.
8. **Cache storage.** On 2026-12-30 the repository held 10.5 GB of caches, over GitHub's
   default limit of 10 GB, partly from this work's experiments. Check
   whether eviction makes warm runs cold.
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
- Every recipe that `just check` runs still runs in CI, as a step or as a hook in `lint`.
- A deliberately failed `lint` and a deliberately failed `image` each turn `check` red, shown
  by a quoted run.

## Verification

- `just check` passes.
- The final timings name the commit and the run they came from.

## Hand-back notes

None yet.

## Open points

- Whether 30 seconds is still the right target now that the crates have dependencies.
