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
the two share only words. `pachinko.allium` is the exception: it imports nothing, and its
contract `PocketWork` says what the board needs from a pocket. When you change that
contract, or a rule below that meets it, update the
[Specification layer map](../reference/spec-layer-map.md) in the same commit.

An import resolves only when every folder it reaches is checked in the same run.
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

There is one waiver today, on `Consumer` in `pachinko.allium`, which the maintainer allowed
on 2027-01-01. No specification governs a consumer
([decision 0027](../decisions/0027-no-joining.md)), and the checker reports such an external
party in a module that imports nothing. Another waiver of that report needs a ruling of its
own.

`just check-specs` verifies every waiver automatically through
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
- **Names in one module.** The checker passes a misspelt enum value, field, contract or
  contract operation, even when the module declares them all. For `pachinko.allium`,
  `scripts/check_specs.py` closes part of this gap, as the table below says.
- **Calls across modules.** The checker passes a `deferred` name that is used but not
  declared. It also passes a misspelt argument in a call to another module, a misspelt value
  of an imported enum, and a misspelt field of an imported entity or of an answer that a
  rule reads ahead.
- **Values read too late.** Inside `ensures`, an argument of a call, a condition and a field
  of a new entity read the state after the rule's own changes. The checker does not notice.
  To use the value from before, take it in a `let` above `ensures`.
- **The planner.** `just plan-spec` goes wrong in two ways without saying so:
  - It lists no `when-set` obligation for a field, such as `ended_at`, if the rule changes a
    plain status of another entity first. Change the field's own entity first.
  - It strips the outer brackets of an invariant that starts and ends with one, so
    `(a) and (b)` comes out as `a) and (b`. Write the invariant in another form, such as
    `if x: a else: b`.

[`scripts/check_specs.py`](../../scripts/check_specs.py) also checks the board's
specification and the [Specification layer map](../reference/spec-layer-map.md). Do not
trust it further than this:

| It checks that | It does not see |
| --- | --- |
| `pachinko.allium` has no `use` and no `deferred` line | A comment that only makes sense with another file open |
| `demands` and `fulfils` name a contract in that file | Whether the contract is kept |
| `PocketWork` stands only in `let answer = PocketWork.operation(...)` in a rule, with a declared operation and its number of arguments | Arguments in the wrong order |
| Each field read from an answer exists, through a `let` and with `?.` too | Any other field. A misspelt `version.note` (a list element) or `lease.consumer` passes, and so does a field behind a `let` with a condition, such as `let shed = if answer.shed != null: answer.shed else: null` |
| Each `Enum.value` exists | A value written without its enum, such as `status = active` |
| Inside `ensures`, `next_position` stands only in the clause that assigns it | Any other value that is read too late |
| Each operation, each `@invariant` and each contract that the pocket demands stands in the first cell of a row of the map | Whether a row is true |
| Each name that the map cites is declared in the file before it, and by its owner | A name that starts in lower case, such as `nack_note` or `board.next_position` |

Cite a name in the map as `` `pocket.allium`: `Refusal.not_held` ``. The file counts for
every name after it, up to the next semicolon or the end of the cell. A name with no such
file before it passes if any of the three files declares it.

Upstream's checker also skips `alias/config.field` and `config.field` inside an entity's
`invariant` block, where a misspelling passes silently. The same script closes that blind
spot automatically during `just check-specs` by checking every config reference against
`allium model` ([decision 0040](../decisions/0040-alliumpy-as-the-allium-checker.md)).
