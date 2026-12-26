---
title: "Quality philosophy"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [quality_philosophy]
requires: []
---

# Quality philosophy

Gates encode decisions, not taste. Each one exists because someone decided something, and
the gate is what stops the decision quietly reverting. If a gate cannot be traced back to
a decision, it should be deleted rather than tolerated.

The argument on this page was carried from libpawdoku at `ccdd001`; the examples are this
repository's own.

## Checks are read-only

Every recipe under `just check` reports and never repairs. Recipes outside it do write —
`just format`, `just initialize` and the lock recipes among them — and `just fix` is the
one whose job is repairing what a check reported. `bg-project-check`, the runner behind
`just check`, enforces the split by snapshotting every path Git does not ignore and
comparing after every recipe, so a check that rewrites a file fails the run rather than
hiding drift.

This is why the pre-commit configuration is split in two. `.pre-commit-config.yaml` is
the gate and is what gets installed; `.pre-commit-fix.yaml` holds the mutating hooks and
runs only from `just fix`.

## A gate must be able to fire

A check that has never failed has not shown that it can. A ban with no fixture breaking it
proves nothing: it passes on clean code and on code it was never able to see alike, and
the two look the same in the log.

Gate 12, `just check-docs`, shows the difference: it compares every drawing under `docs/`
with the script that made it, and a drawing with no counterpart in the script fails it
rather than passing unseen. The rule binds what is still to come, too. The first
module-boundary rule in `rustqual.toml` arrives with a fixture that breaks it once
([decision 0012](../decisions/0012-metrics-gate.md)).

## Fix the cause, not the report

A suppression is a last resort: one rule, one line, with a stated reason. Lowering the
coverage threshold, disabling a lint rule at a call site, or loosening an assertion until
it passes are all ways of deleting the signal while keeping the machinery.

Where a rule is genuinely wrong for this project, the fix is to configure it once, in the
config file, with a comment saying why. Here that file is the `[lints]` tables in
`Cargo.toml`, with `clippy.toml` beside it: `multiple_crate_versions` is allowed
there because, with cargo-deny owning that check and naming the crates, the lint is
wrong here, and the comment says so. At a call
site the only form is `#[expect(lint, reason = "...")]` on the item it names, never a
blanket `allow`, because an expectation that stops being met is itself a warning, so a
suppression that no longer suppresses anything reports itself.

## Unreachable is not untested

Coverage distinguishes two things that look alike. A branch no input can reach is not a
gap in the tests; it is code that should not exist, whether a bounds check after a
modulo, a null fallback after an exhaustive assignment, or a defensive default no caller
can trigger. Delete it rather than cover it with a contrived test.

The corollary: do not chase the last few percent. The floor is 90 per cent of lines over
`src/**`, which leaves room for the few lines no test calls, such as `main` itself.

## Tests drive the real thing

There is no fake queue and no mock. A test sends the real `Queue` its messages, on a clock
it has paused, and looks at what comes back and at what state is left. Tests that assert a
function was called are not evidence that anything works.

## The specification is the arbiter

When a test and the code disagree, one of them is wrong and the specification says which.
Neither is adjusted until it passes.

## Mutation testing asks whether an assertion would notice

Coverage says a line ran. Mutation testing asks whether a test would notice that line
changing. A survivor on a covered line exposes exactly what the coverage floor cannot
see; the floor stays at 90 per cent. A surviving mutant is either a missing assertion,
which gets added, or an equivalent change with no observable difference, which is
excluded in `.cargo/mutants.toml` with a comment explaining that equivalence.

`just mutants` and the weekly workflow are reports, never gates: the run grows towards
hours as the code grows, and a survivor calls for human judgement rather than a
score threshold. [Testing](../reference/testing.md#mutation-testing) records the tool's
outcomes and blind spots; [decision 0017](../decisions/0017-mutation-bench-and-fuzz.md)
records the adoption.

## Related pages

- [Quality gates](../reference/quality-gates.md)
- [Testing](../reference/testing.md)
- [Specifications](specifications.md)
- [Architecture](architecture.md)
- [Test and debug](../how-to/test-and-debug.md)
