---
title: "Decision 0002: Specifications as the source of truth"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_spec_first]
requires: []
---

# Decision 0002: Specifications as the source of truth

## Context

Small guards separate a correct queue implementation from a plausible one. Left in prose
or code alone, those details erode at the first refactor.

## Decision

We will treat the Allium specifications under `docs/specs/` as the source of truth for
behaviour. Every behaviour change moves the specification first, then the tests, and then
the code.

We will never weaken a test to make code pass. Unresolved product decisions stay in
`open question` blocks until the maintainer answers them, never resolved in code.

## Status

Accepted.

## Consequences

Every behaviour change requires editing both the specification and the code. The Allium
checker validates syntax and structure, while code review alone ties implementation logic
to each specification clause.

If code keeps changing without matching specification updates, distil the specification
again from code or drop this approach.
