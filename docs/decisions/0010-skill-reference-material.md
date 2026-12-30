---
title: "Decision 0010: Skill reference material beside the skills"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_skill_reference]
requires: []
---

# Decision 0010: Skill reference material beside the skills

## Status

Accepted.

## Context

The vendored Allium skills from `juxt/allium` link to supporting reference files. Our
agent checker ([`scripts/check_agents.py`](../../scripts/check_agents.py)) permits only
`<name>/SKILL.md` under `.agents/skills/`.

## Decision

We will store Allium's skill reference files in `allium-skill-reference/` at the
repository root, vendored unchanged from `juxt/allium` and excluded from our linters.
Fixes belong upstream only, and updating a skill updates its reference material in the
same change.

We rejected carrying a skills lock file because its hash cannot be verified against these
files and it names no upstream version.

## Consequences

The reference files stay identical to upstream. Each `SKILL.md` carries small local edits,
such as links to the new location, so apply those edits again after vendoring a new
version. Without a lock file, only the commit that vendored a file records its upstream
version.

Revisit when the agent checker permits a `references` directory or the Allium plugin ships
these files directly.
