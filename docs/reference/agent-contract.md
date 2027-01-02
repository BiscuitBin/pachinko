---
title: "Agent contract"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [agent_contract]
requires: []
---

# Agent contract

[`scripts/check_agents.py`](../../scripts/check_agents.py) enforces this contract in
`just check-agents` and the `validate-agents` hook. [`AGENTS.md`](../../AGENTS.md) is the
sole instruction file (at most 300 words), [`CLAUDE.md`](../../CLAUDE.md) contains only
`@AGENTS.md`, and second instruction files are forbidden. Every `just` recipe named in
`AGENTS.md`, `README.md`, `CONTRIBUTING.md`, `gleam/README.md`, the skills or the handbook
outside `docs/decisions/` must exist, every public `Justfile` recipe requires `[doc]` and one primary
`[group]`, and every path in `AGENTS.md` must exist or be ignored by Git.

## What a bridge must be

Each skill in `.agents/skills/<name>/SKILL.md` requires `.claude/skills/<name>/SKILL.md`
and `.codex/skills/<name>/SKILL.md` repeating its frontmatter verbatim, one blank line,
and:

```markdown
Follow `../../../.agents/skills/<name>/SKILL.md`. That file is canonical and this bridge adds nothing to it.
```
