---
title: "Agent contract"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [agent_contract]
requires: []
---

# Agent contract

`bg-validate-agents` enforces this contract during `just check-agents` and the
`validate-agents` hook. [`AGENTS.md`](../../AGENTS.md) is the single source of truth for
agent behaviour.

```mermaid
flowchart LR
    Claude["CLAUDE.md"] -- "points to" --> Agents["AGENTS.md"]
    Copilot[".github/copilot-instructions.md"] -- "points to" --> Agents
    CBridge[".claude/skills/*"] -- "mirrors" --> Skills[".agents/skills/*"]
    XBridge[".codex/skills/*"] -- "mirrors" --> Skills
    Skills -- "cites" --> Agents
```

## Enforced rules

| Target | Rule |
| --- | --- |
| `AGENTS.md` | Must have at least 300 words and six case-insensitive phrases: `untrusted`, `just check`, `explicit authorization`, `ai_tmp/`, `docs/specs/` and `runes` |
| `CODEX.md` | Must not exist at the repository root |
| Adapters | `CLAUDE.md` and `.github/copilot-instructions.md` must match the expected text byte for byte |
| Skills | Each `.agents/skills/<name>/SKILL.md` must have two adjacent frontmatter keys with no blank line, `name` matching the directory and `description` of at least 8 words, and a body that names `AGENTS.md` and a `just` recipe |
| Inventory | Only declared skills and `.claude/settings.json` may exist under `.agents/`, `.claude/` or `.codex/`; the root `.gitignore` applies, and global ignores do not |
| Managed files | Every managed file must be a regular file, never a symlink, with no opening brace followed by a brace, percent or hash |

Vendored skill reference files live in `allium-skill-reference/`
([decision 0010](../decisions/0010-skill-reference-material.md)).

## What a bridge must be

Each skill requires `.claude/skills/<name>/SKILL.md` and `.codex/skills/<name>/SKILL.md`.
Both files carry the canonical frontmatter verbatim, one blank line, and only this body:

```markdown
Follow `../../../.agents/skills/<name>/SKILL.md`. That file is canonical and this bridge adds nothing to it.
```

## House rules checked in review

`bg-validate-agents` leaves four rules to human review:

- Place task-specific rules inside `<important if="...">` blocks.
- Keep all six required phrases outside those blocks as well.
- Write a real trigger in each skill `description`.
- Name a `just` recipe in each skill body that proves the work.
