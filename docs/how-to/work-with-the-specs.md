---
title: "Work with the specifications"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [specification_workflow]
requires: []
---

# Work with the specifications

[Specifications](../explanation/specifications.md) explains why behaviour lives in
specifications. They sit in `docs/specs/`, `crates/libpachinko-py/specs/`,
`crates/pocket/specs/`, `crates/record-queue/specs/` and `crates/record-queue-py/specs/`. A
new module copies the header sections of `pachinko.allium`.

A module imports another with `use` when its rules use it, and names it in a comment when
the two share only words. An import resolves only when every folder it reaches is checked in
the same run.
The `check-specs` recipe and `SPEC_GROUPS` in
[`scripts/check_specs.py`](../../scripts/check_specs.py) say which folders go together.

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

Prose on the directive line, a missing reason comment above it, or a blank line beneath
it fails `just check-specs`.

There is no waiver today. An external party that no specification governs, as `Consumer`
([decision 0027](../decisions/0027-no-joining.md)), is reported only in a module that
imports nothing. Waiving that report needs a maintainer ruling. `just check-specs`
verifies every waiver automatically through
[`scripts/check_specs.py`](../../scripts/check_specs.py): it blanks one directive at a
time in a temporary copy of the specification folders that the gate checks together, and
fails if `alliumpy.check` or `alliumpy.analyse` does not report every waived code on the
next line. When `alliumpy` moves to a newer version, any waiver that is no longer needed
fails automatically ([Maintain dependencies](maintain-dependencies.md)).

## Checker blind spots

Prefer a true statement to a waiver. These gaps require reading the specification by eye:

- **Contradictory guards.** A green `just check-specs` does not prove that a guard can
  hold: contradictory bounds pass.
- **Nested creations.** Write each `.created(...)` as its own statement. Nested in another
  creation's field, it is invisible to the checker, which then reports a status as never
  assigned. Do not waive that report.
- **Unused-field diagnostics.** `allium.field.unused` counts uses inside the declaring
  module only, and misses a use inside a projection's `where`; answer it with an
  invariant that states something true about the field.
- **Cross-module `related:` surfaces.** Do not name another module's surface in
  `related:`. The checker says the module does not define it even when it does; state the
  adjacency in the surface's guarantees.
- **Calls across modules.** The checker passes a `deferred` name that is used but not
  declared. It also passes a misspelt argument in a call to another module, a misspelt value
  of an imported enum, and a misspelt field of an imported entity or of an answer that a
  rule reads ahead.
- **Values read too late.** Inside `ensures`, an argument of a call, a condition and a field
  of a new entity read the state after the rule's own changes. The checker does not notice.
  To use the value from before, take it in a `let` above `ensures`.

Upstream's checker also skips `alias/config.field` and `config.field` inside an entity's
`invariant` block, where a misspelling passes silently. Our
[`scripts/check_specs.py`](../../scripts/check_specs.py) script closes that blind spot
automatically during `just check-specs` by checking every config reference against
`allium model` ([decision 0040](../decisions/0040-alliumpy-as-the-allium-checker.md)).
