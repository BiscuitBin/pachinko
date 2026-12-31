---
title: "Decision 0039: Rules live in checks, not prose"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_rules_live_in_checks]
requires: []
---

# Decision 0039: Rules live in checks, not prose

## Status

Accepted.

## Context

`AGENTS.md`, seven house skills, and `docs/reference/commands.md` repeated rules that gates
already enforced, facts a reader could look up in `Justfile`, and habits strong models
already follow. Every extra sentence added instructions agents had to load on every task,
while several real invariants — public-API traits, `thiserror` error enums, inner
`#![allow]`, manifest rationale notes, and cross-file tool pins — had no executable check
at all.

## Decision

We will keep rules in executable checks, lints, recipe metadata, and failure messages
rather than agent prose. A sentence stays in `AGENTS.md` only when a strong model would do
the wrong thing without it and no check can hold it.

- [`AGENTS.md`](../../AGENTS.md) stays under 300 words, with task-specific rules inside
  narrow `<important if="...">` blocks. The seven house skills and
  `.github/copilot-instructions.md` are deleted; the seven vendored Allium skills stay.
- [`scripts/check_agents.py`](../../scripts/check_agents.py) replaces `bg-validate-agents`
  and forbids second instruction files, stale `just` recipe links, missing `AGENTS.md`
  paths, undocumented `Justfile` recipes, and mismatched skill bridges.
- [`Justfile`](../../Justfile) carries `[doc('...')]` and `[group('...')]` (including
  `network`) on every public recipe, replacing `docs/reference/commands.md`, and prints
  remediation directly when a setup or lock check fails.
- [`scripts/check_public_api.py`](../../scripts/check_public_api.py) (`just public-api`),
  [`scripts/check_manifests.py`](../../scripts/check_manifests.py) (`dependency-policy`),
  [`scripts/check_pins.py`](../../scripts/check_pins.py) (`check-pins`), and `pygrep` hooks
  for `allow` attributes, hand-written `Error` impls, and `let`-bound Allium creations
  enforce the remaining mechanical rules.
- The hand-written `Error` hook skips `crates/record-queue/` (added on 2026-12-31). That
  crate ships no dependency, so it writes `Display` and `Error` for its one error enum by
  hand rather than take on `thiserror`. `just public-api` still requires the type to be an
  enum.

## Consequences

| Consequence | Kind |
| --- | --- |
| Every mechanical rule fails loudly with a fix instead of drifting silently in prose | Good |
| Agents load a fraction of the prior instruction text on every session | Good |
| `check_public_api.py` uses `RUSTC_BOOTSTRAP=1` on rustdoc JSON and must track `format_version` on toolchain bumps | Neutral |
| Check scripts live in this repository and must be kept short and tested | Neutral |
| What stays in `AGENTS.md` rests on judgement; ticket T90 measures it | Bad |

Revisit when rustdoc JSON stabilises on the pinned toolchain without `RUSTC_BOOTSTRAP=1`.
