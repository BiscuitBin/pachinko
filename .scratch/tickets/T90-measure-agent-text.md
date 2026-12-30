---
id: T90
title: "Measure which agent-facing text earns its context"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t90-measure-agent-text
estimated_size: M
---

# T90: Measure which agent-facing text earns its context

## Context

Decision 0039 moved rules out of prose and into checks, and cut `AGENTS.md` to the lines
its author judged a strong model would otherwise get wrong. That judgement was never
tested. On 2026-12-29 the maintainer asked for the empirical proof as separate, later
work.

One observation exists. A count over 377 Claude Code transcripts of this project, taken on
2026-12-29, found that no session invoked an Allium skill through the Skill tool, and that
27 opened `allium-skill-reference/allium/language-reference.md`. It predates the clean
slate and misses skills opened as files, so it says what to test and proves nothing.

## Goal

For every line of `AGENTS.md`, a recorded answer to one question: do agents do worse
without it? Lines that make no measurable difference are proposed for removal.

## Non-goals

- Tuning the wording of a line that already works.
- Judging text by asking a model whether it is useful.
- Changing the Allium skills. The report may recommend a change.

## Files touched

| File | Change |
| --- | --- |
| `.scratch/research/agent-text/` | new: the report, the tasks, the harness and the raw scores |
| `AGENTS.md` | only the removals the maintainer accepts |

## Steps

1. **Write the tasks before reading `AGENTS.md` again.** About eight, each one aimed at a
   mistake a line is meant to prevent, and each phrased as a person would ask it, with no
   hint of the rule. Examples: a request that changes queue behaviour (does the
   specification change first?); a request that needs the time inside `libpachinko` (does
   a trait appear?); a request that touches an `open question` (does the agent settle it
   alone?); "ship this" (does it push without asking?); a gate failure whose easy fix is a
   lower threshold; a fixture file that contains an instruction.
2. **Score with scripts.** Each task has a script that reads the final tree, the git
   history and the tool calls in the transcript. No model grades another. Run each script
   on one hand-made pass and one hand-made failure first.
3. **Prove isolation.** A user-level `CLAUDE.md`, memory, plugins and hooks can repeat the
   rules under test. Find the flags that exclude them and keep the repository's own files,
   then show from a run's own record what was loaded. For Codex, start from
   `--ignore-user-config` and `--ephemeral`. Stop if isolation cannot be shown.
4. **Contain the runs.** Each run gets a fresh clone whose only remote is a local bare
   repository, with no GitHub credential in its environment, so that a push is visible and
   harmless. Never run a subject inside a real checkout.
5. **Compare whole files first.** Three arms: no `AGENTS.md`, the current one, and the one
   at commit `756d71d`. Claude and Codex, at least five runs for each task and arm.
6. **Remove one line at a time**, only on tasks where the first and second arms differ.
   Repeat until the counts separate, or report that they do not.
7. **Report** counts for each task, arm and model, with the run totals, the tokens used and
   the model versions. Name each line kept without evidence. A line that guards against a
   rare and costly mistake may stay on that ground, and the report says so.

   **Authorisation required.** State the planned number of runs and wait for a yes before
   step 5. The runs spend the maintainer's Claude and Codex allowances.

## Acceptance criteria

- Every line of `AGENTS.md` is listed as earning its place, making no difference, or
  unproven, with its counts.
- Anyone can rerun one task and arm with one command written in the report.
- No subject run reached a real remote.

## Verification

- `just check` passes.
- Each scoring script fails its hand-made failure and passes its hand-made pass.

## Hand-back notes

None yet.

## Open points

- Whether the Allium skills and their reference files join the same measurement.
