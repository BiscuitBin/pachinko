---
title: "Work with the specifications"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [specification_workflow]
requires: []
---

# Work with the specifications

[Specifications](../explanation/specifications.md) explains why behaviour lives under
`docs/specs/`. A new module copies the root's header sections, and the root imports it.

When the maintainer decides an `open question`, state the ruling in the specification and
delete the question in the same commit. If the ruling adds behaviour, keep the question
until its code and tests land with it. Question numbers never change.

## Waivers

A finding is never waived. Waive a diagnostic only when the construct is valid Allium that
the pinned checker cannot resolve. Write the waiver as a whole line with nothing else on
it, covering only the next line, with the reason on the line above:

```text
-- Why the checker is wrong here, in a sentence.
-- allium-ignore allium.reference.unknownName
```

Prose on the directive line or a blank line beneath it disables the waiver silently.

The one admitted exception is `allium.externalEntity.missingSourceHint` on `Consumer`,
which no specification governs ([decision 0027](../decisions/0027-no-joining.md)). A
second external party needs a maintainer ruling before it is waived. When the Allium
version moves, delete each `allium-ignore` line and confirm that `just check-specs` fails
before putting it back ([Maintain dependencies](maintain-dependencies.md)).

## Checker blind spots

Prefer a true statement to a waiver. These gaps require reading the specification by eye:

- **Contradictory guards.** A green `just analyse-specs` does not prove that a guard can
  hold: contradictory bounds pass.
- **Nested creations.** Write each `.created(...)` as its own statement. Nested in another
  creation's field, it is invisible to the checker, which then reports a status as never
  assigned. Do not waive that report.
- **Unused-field diagnostics.** `allium.field.unused` counts uses inside the declaring
  module only, and misses a use inside a projection's `where`; answer it with an
  invariant that states something true about the field.
- **Config references.** Read config references by eye in two places the checker skips:
  `alias/config.field`, and `config.field` inside an entity's `invariant` block. A
  misspelling there reports nothing.
- **Cross-module `related:` surfaces.** Do not name another module's surface in
  `related:`. The checker says the module does not define it even when it does; state the
  adjacency in the surface's guarantees.
