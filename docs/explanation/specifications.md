---
title: "Specifications"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [specification_model]
requires: []
---

# Specifications

The specifications under `docs/specs/` decide what libpachinko and pachinko do.
Behaviour is written down in Allium before it is built. The handbook, code and tests
answer to those specifications; when they disagree, the specification wins.
[Decision 0002](../decisions/0002-specs-are-the-source-of-truth.md) records that choice.

The procedure is in [Work with the specifications](../how-to/work-with-the-specs.md).
This page explains why.

## What a specification is for

A rule left to prose or implicit in code can drift as implementations change.
Stating its trigger, guards and outcomes makes the required behaviour explicit,
and gives tests something independent of the implementation to assert. Named
invariants and surface guarantees likewise describe obligations an implementation
must satisfy.

Passing a syntax check alone does not prove that the code fulfils those obligations.
Tests derived from the clauses and reviews of the implementation establish that
connection. A change in intended behaviour starts with the specification and carries
its tests and implementation with it.

## What exists today

There is one module, `pachinko.allium`, the root. It specifies the queue domain
elicited from the maintainer on 2026-10-30: publishers publish records into pockets,
one record per key, and a higher rank supersedes in place; a consumer leases one
pocket at a time, pulls its oldest records in bounded batches, and acks, nacks,
renews or releases; a lease that lapses frees the pocket's records, and consecutive
lapses park the pocket until a publish revives it; superseded records and dead
letters stay visible until they decay. It imports nothing, and
[Terminology](../project/terminology.md) holds its words.

`libpachinko` implements it, and the service serves it over HTTP. Empty diagnostics
and findings say the module is valid, not that the library does any of it: the tests
do, each tagged `// obligation:` or `scenario:` with the clause it proves, and
[Testing](../reference/testing.md) catalogs the scenarios. A change to the root
updates those tests and tags each new obligation. Behaviour that outgrows the root's Scope goes in a
module it imports, with explicit boundaries so that each behaviour has an owner.

Beside the root stands a Quint model of the queue, `quint/pachinko.qnt`. It is not a
specification and it decides nothing. It is a second text, derived from the root and from
nothing else, in a language a model checker reads, so that the design itself can be
checked, at small bounds, where the tests check the code. It has part of the root so far,
and its header lists what it lacks. The model never leads the root.
[Decision 0022](../decisions/0022-quint-model-of-the-queue.md) records what the model is
for, what it may not decide, what follows when a check of it disagrees with the root,
what "verified" means and how much of that a gate proves.
[Work with the specifications](../how-to/work-with-the-specs.md) has the step that moves
the model in the same change as the root.

## Open questions are a feature

An `open question` records a product decision nobody has made yet. An unwritten
gap is easily filled by whoever writes the code first; a written one stays visible
until someone entitled to decide answers it.

The root carries two: who reads the superseded and dead-letter queues, and a pocket
jumping the queue. Both mark decisions the maintainer declined to make in the
elicitation and has since ruled on; each adds behaviour no implementation has, so its
line stays until `.scratch/tickets/T39-decide-q2-q6.md` lands it with its code and tests. Nine
numbers are closed, and the surviving questions keep theirs. The eighth, a consumer's action processed after its lease's time has passed
but before the lapse, was closed by
[decision 0019](../decisions/0019-service-runtime-tokio-and-http.md): such an action
succeeds. The maintainer closed questions 9 and 10 on 2026-11-13, a key published
again under the lease that acked or nacked it and a supersede shedding the version a
consumer still holds, by keeping a record held until its lease ends
([decision 0020](../decisions/0020-held-set-until-lease-ends.md) records why). On
2026-11-16 they closed question 11, a gap the wave's code review exposed: a stale
publish does not touch its pocket, so it no longer revives a parked one. The same day they closed
question 1: an equal-rank publish is rejected, as the rules had read it. On 2026-11-23
they closed questions 5 and 7, an adaptive lease TTL and reviving a parked pocket other
than by a publish: `lease_ttl` stays one fixed value, and only a publish revives a
parked pocket. On 2026-11-24 they closed questions 3 and 4, capacity beyond shedding the
decaying queues and routing by pool or priority: superseded records are removed first
and dead letters after them, oldest first, with no record removed or bounded and no
publish refused, and pools and classes run as separate deployments. Where the
rules' reading matters meanwhile, the question says what it is, and no code answers
one. A change that reaches an unanswered decision adds a question rather than guessing.
A low count is normal for a settled module, but it is not a reason to hide uncertainty.

## What a specification is not

A specification does not choose a programming language, framework, storage
mechanism or layout. It states what any implementation must satisfy.
`AGENTS.md` governs how this repository builds that implementation, including the
library's effects boundary and the quality gate.

## Related pages

- [Work with the specifications](../how-to/work-with-the-specs.md)
- [Decision 0002](../decisions/0002-specs-are-the-source-of-truth.md)
- [Decision 0022](../decisions/0022-quint-model-of-the-queue.md)
