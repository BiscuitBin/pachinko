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

| Rule | What the validator requires |
| --- | --- |
| Manifest | `docs/manifest.yml` is strict JSON with `schema_version` 1 and `pages`, and no comments, trailing commas or duplicate keys |
| Entry keys | Every manifest entry has six keys: `path`, `title`, `kind`, `audience`, `canonical_for` and `requires` |
| Frontmatter | Each page repeats the five non-path keys matching its manifest entry in value and list order, using inline `[a, b]` lists |
| `kind` | One of `project`, `tutorial`, `how-to`, `explanation`, `reference`, `operations` or `decision` |
| `audience` | One or more of `user`, `contributor`, `maintainer`, `operator` or `agent` |
| Topics | `canonical_for` names at least one unique topic, and `requires` is `[]` because `pyproject.toml` defines no predicates |
| Body | The first heading is level one and equals `title`, and the body has at least 40 words |
| Reachability | Every `docs/` page is registered, every entry exists, and links inside `docs/` reach each page from `docs/README.md` |
| Links | Every relative link resolves with exact case, stays inside the repository, and matches a heading if it names `#fragment` |
| Files | Every page is a regular file, never a symlink, and every manifest path is relative without `..` |
| Forbidden text | Prose and fences contain no placeholders and no opening brace followed by a brace, percent or hash, including Mermaid hexagons |

## Example

```json
{"path": "reference/configuration.md", "title": "Configuration", "kind": "reference",
 "audience": ["contributor", "maintainer", "operator", "agent"],
 "canonical_for": ["configuration_reference"], "requires": []}
```

```yaml
---
title: "Configuration"
kind: "reference"
audience: [contributor, maintainer, operator, agent]
canonical_for: [configuration_reference]
requires: []
---
```

## Not covered

Links from the root `README.md` do not count for reachability. `check-docs` skips
`https://` links; run `just check-links-online`, and
never link to a `#fragment` on an external page, because nothing checks it.
`lychee` checks `![...]` image links, while `bg-validate-docs` skips them.

`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md` and `crates/*/README.md` sit
outside this contract; `markdownlint`, `typos` and `lychee` check them, though nothing
checks their `#fragment` links. Gate 15 also checks `docs/` SVGs against
`scripts/diagrams.py` ([Quality gates](quality-gates.md)); prefer Mermaid.
