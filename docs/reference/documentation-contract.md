---
title: "Documentation contract"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [documentation_contract]
requires: []
---

# Documentation contract

`bg-validate-docs` enforces these rules over `docs/**/*.md` in `just check-docs` and the
`validate-docs` hook.

## Rules

| Rule | Fails when |
| --- | --- |
| Manifest | `docs/manifest.yml` is invalid strict JSON, lacks `schema_version` 1 or `pages`, or has comments, trailing commas or duplicate keys |
| Entry keys | Keys differ from `path`, `title`, `kind`, `audience`, `canonical_for`, `requires` |
| Frontmatter | The five non-path keys disagree with manifest values or list order, or omit inline `[a, b]` |
| `kind` | Outside `project`, `tutorial`, `how-to`, `explanation`, `reference`, `operations`, `decision` |
| `audience` | Empty or outside `user`, `contributor`, `maintainer`, `operator`, `agent` |
| Topics | `canonical_for` is empty or shared; `requires` is non-empty, as `pyproject.toml` defines no predicates |
| Body | First heading differs from level one or `title`; under 40 words |
| Reachability | Page unregistered, entry missing, or unreachable from `docs/README.md` via `docs/` links |
| Links | Relative link breaks exact case, leaves repository or misses `#fragment` |
| Files | Page is a symlink, or path is absolute or uses `..` |
| Forbidden text | Prose or fences contain placeholders, or an opening brace followed by a brace, percent or hash, including Mermaid hexagons |

## Example

```json
{"path": "reference/commands.md", "title": "Commands", "kind": "reference",
 "audience": ["contributor", "maintainer", "operator", "agent"],
 "canonical_for": ["command_reference"], "requires": []}
```

```yaml
---
title: "Commands"
kind: "reference"
audience: [contributor, maintainer, operator, agent]
canonical_for: [command_reference]
requires: []
---
```

## Not covered

Links from root `README.md` do not count for reachability. `check-docs` skips `https://`
links; run `just check-links-online` and link external pages whole. `lychee` checks
`![...]` images; `bg-validate-docs` skips them.

`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md` and `crates/*/README.md` sit
outside this contract; `markdownlint`, `typos` and `lychee` check them, never `#fragment`
links. Gate 15 also checks `docs/` SVGs against `scripts/diagrams.py`
([Quality gates](quality-gates.md)); prefer Mermaid.
