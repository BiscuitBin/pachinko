---
title: "Work with the specifications"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [specification_workflow]
requires: []
---

# Work with the specifications

In a new worktree, run `just initialize` (needs the network) before any specification
check. It installs the pinned checker
([decision 0005](../decisions/0005-project-managed-allium-cli.md)).

One module exists today: [`docs/specs/pachinko.allium`](../specs/pachinko.allium). Its
header states `Scope`, `Includes` and `Excludes`. Read the whole module before editing.

## Change behaviour

1. Edit the specification.
2. Run `just check-specs`, then `just analyse-specs`.
3. Run `just plan-spec pachinko` to list suggested tests.
4. Write the tests and watch them fail; a test that passes before the code exists may
   prove nothing. See [Testing](../reference/testing.md) for clauses the planner misses.
5. Implement the change without weakening any test.
6. Run `just test`, then `just check`.

## Add a module

Add a module only for behaviour outside the root module's `Scope`:

1. Create a file under `docs/specs/` starting with `-- allium: 3`, followed by `Scope`,
   `Includes`, `Excludes`, `Dependencies` and `Vocabulary` comments.
2. Import it from `docs/specs/pachinko.allium` with `use "./<module>.allium" as <alias>`,
   and update the root header.
3. Run `just plan-spec` on each module separately, because it reads one module and no
   imports.

## Handle an open question

If your change needs an answer nobody has given, add an `open question "..."` line with
the question in quotes and ask the maintainer. Never answer it in code.

When the maintainer decides, state the ruling in the specification and delete the
`open question` line in one commit. If the ruling adds behaviour, keep the line until the
code and tests land with it. Question numbers never change. See
[Specifications](../explanation/specifications.md) for the two open questions.

## Waive a diagnostic

Untouched modules report nothing, so any report comes from your change. Fix it at the
root. A finding from `just analyse-specs` cannot be waived.

Waive a diagnostic only when the checker is wrong: the construct is valid Allium that the
pinned checker cannot resolve. Write the reason and directive directly above the line:

```text
-- Why the checker is wrong here, in one sentence.
-- allium-ignore allium.reference.unknownName
```

The directive line must hold only the full diagnostic code; any other text disables it. It
covers only the next line: one waiver, one line, one reason.

One other waiver is allowed: `allium.externalEntity.missingSourceHint` on
`external entity Consumer` ([decision 0027](../decisions/0027-no-joining.md)). It is the
only waiver today. A second external party needs a maintainer ruling.

Upstream documents none of this, so recheck every waiver whenever the checker version
moves.

## What the checker misses or gets wrong

The pinned Allium 3.6.1 checker has these known gaps (see
[decision 0025](../decisions/0025-caller-contract.md) for more):

| Gap | What to do |
| --- | --- |
| Contradictory guards (`size > 5` and `size < 2`) pass | Read every guard |
| A creation bound with `let` or assigned to a field is missed, so a status looks unassigned | Write `.created(...)` as its own statement |
| A mistyped `alias/config` name passes | Check it by eye |
| A mistyped config name inside an entity-level invariant passes | Check it by eye |
| `allium.field.unused` counts uses in one module only | Add an invariant stating something true about the field instead of a waiver |
| `related:` naming another module's surface reports unknown | State the relationship in prose in the guarantees |
