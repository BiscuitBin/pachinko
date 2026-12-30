---
title: "Decision 0036: Work orders under .scratch/"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_work_orders_under_scratch]
requires: []
---

# Decision 0036: Work orders under .scratch/

## Context

Tickets previously sat in a top-level `tickets/` directory alongside sibling work orders
under `.scratch/`. Keeping one home reduces root clutter while keeping hook scope stable.

## Decision

We will track all work orders under `.scratch/tickets/` in Git and keep `ai_tmp/` as
untracked scratch space. Older texts citing `tickets/<file>` refer to
`.scratch/tickets/<file>`. When a path moves, `CHANGELOG.md` entries and quoted command
output stay as they were written.

## Status

Accepted.

## Consequences

The `shell-fences` hook, the trailing-whitespace exception, and `AGENTS.md`'s ticket rules
cover `.scratch/tickets/` alone. Widening them to other paths under `.scratch/` requires a
new ruling.
