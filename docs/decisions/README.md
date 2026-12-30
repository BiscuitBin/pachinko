---
title: "Architecture decisions"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_index]
requires: []
---

# Architecture decisions

A record of what was chosen, what it cost, and what would have to change for the choice
to be revisited. Each entry is numbered and never renumbered; a decision that is
superseded is marked rather than deleted, because the reasoning is what makes the
successor legible.

These are decisions about *how* this repository is built. Decisions about *what* it does
belong in the specifications under `docs/specs/`, and unresolved ones are recorded there
as `open question` blocks — see [Specifications](../explanation/specifications.md).

## The record

| Number | Decision |
| --- | --- |
| [0001](0001-library-and-service.md) | A library and a service in one workspace |
| [0002](0002-specs-are-the-source-of-truth.md) | Specifications decide behaviour |
| [0003](0003-effects-behind-traits.md) | Effects behind traits |
| [0004](0004-hook-runner-and-checkers.md) | Hook runner and checkers |
| [0005](0005-project-managed-allium-cli.md) | A project-managed Allium binary |
| [0006](0006-apache-2-0.md) | Apache-2.0 |
| [0007](0007-dependency-policy.md) | Dependency policy: caret ranges and `Cargo.lock` |
| [0008](0008-std-library.md) | A std library, with effects kept out mechanically |
| [0009](0009-rust-quality-gate.md) | The Rust quality gate |
| [0010](0010-skill-reference-material.md) | Skill reference material beside the skills |
| [0011](0011-tool-manager.md) | Tool manager |
| [0012](0012-metrics-gate.md) | The metrics gate |
| [0013](0013-api-reference-on-github-pages.md) | The API reference on GitHub Pages |
| [0014](0014-service-runtime-deferred.md) | The service runtime waits for the specifications |
| [0015](0015-container-image.md) | The container image |
| [0016](0016-release-process.md) | The release process |
| [0017](0017-mutation-bench-and-fuzz.md) | Mutation testing, benchmarks and fuzzing |
| [0018](0018-renovate.md) | Dependency updates through Renovate |
| [0019](0019-service-runtime-tokio-and-http.md) | The service runtime: tokio, one owner task and HTTP/JSON |
| [0020](0020-held-set-until-lease-ends.md) | A held record stays held until its lease ends |
| [0021](0021-project-managed-quint-cli.md) | A project-managed Quint CLI |
| [0022](0022-quint-model-of-the-queue.md) | A Quint model of the queue |
| [0023](0023-pocket-order.md) | Where the pocket order lives |
| [0024](0024-quint-studio-machine.md) | A project-managed machine for Quint Studio |
| [0025](0025-caller-contract.md) | The caller contract |
| [0026](0026-clock-model.md) | The clock model |
| [0027](0027-no-joining.md) | No joining: a consumer is the id it sends |
| [0028](0028-ci-quint-exempt-paths.md) | Skip CI's Quint jobs only when every changed path is exempt |
| [0030](0030-record-names-and-put-route.md) | Slash-delimited record names, InvalidRecordName and PUT /records/{*name} |
| [0031](0031-quint-cost-cut-and-ceiling.md) | Cut Quint pass and mutant shards by measured cost and enforce the 20-minute ceiling in CI |
| [0033](0033-distributed-tracing-context-propagation.md) | Distributed tracing: carry per-version trace context untouched, no service spans |
| [0036](0036-work-orders-under-scratch.md) | Work orders live under .scratch/ |
| [0037](0037-clean-slate.md) | A clean slate before the MVP |
| [0038](0038-shed-listing-and-new-pocket-first.md) | An operator lists the shed queues, and a new pocket can go first |

Decision 0004 is superseded in part by decision 0011, which names the consequences of
0004 it replaces and the ones that stand. Decision 0014 is superseded by decision 0019,
which replaces its deferral with the runtime the prototypes chose; 0014's consequences
on the effects boundary stand. Decision 0024 reverses decision 0021's sentence that
Quint Studio stays outside the repository; the rest of 0021 stands. Decision 0019 is superseded in part by decision 0027, which removes the two join routes
and moves the batch publish route, and by decision 0025, which replaces the
epoch-and-serial lease-id source and 32-digit form with strictly rising RFC 9562
version 7 UUIDs exposed on the lease read; the rest of 0019 stands. Decision 0028 amends
decision 0022's CI paragraph so exempt pull requests skip `quint-part` and `quint`,
reversing QM18's non-goal, and (as amended on 2026-12-15 under T68) adds local
classification (`just quint-needed`) and quoted-run reuse so local `just verify-quint`
runs only when owed. Decision 0030 amends decision 0025 (adding `InvalidRecordName`
between `RankOutOfRange` and `EqualRank`, carrying `pocket_key` on `ack` and `nack` under
`RecordNotHeld`, and adding `pocket_key` to Rust's `PublishError::EqualRank`) and decision
0027 (moving single publish to `PUT /records/{*name}`). Decision 0031 supersedes decision 0022's positional cut for
pass and mutant shards (amended 2026-12-16) and enforces decision 0022's 20-minute
per-job ceiling in CI at 1170 s. Decision 0036 amends decision
0028's sentence on the `shell-fences` hook's scope so it keys on
`^\.scratch/tickets/.*\.md$` while the other series under `.scratch/` stay outside it.
Decision 0037 supersedes decisions 0021, 0022, 0024 and 0031, supersedes decision 0028
except for the base-change guard and the `shell-fences` hook, supersedes decision 0017
in part (removing fuzzing and load generation), and removes the implementation of
decision 0019 while its rulings stand.
Two recipes in the gate list decision 0009 records have records of their own: decision
0012 holds gate 7, `just metrics`, and decision 0008 holds gate 8, `just effects`.

## The numbering

This series is the repository's own and starts at 0001. Eleven entries were carried from
libpawdoku's decision records at `ccdd001` when this repository was adapted from it
(0002 to 0007 and 0009 to 0013); each says so under its heading, with the number it had
there, and keeps the topic slug it had, because the slug is what a cross-repository
reference names. Three entries were new at the foundation: 0001, 0008 and 0014. Nothing
here is rendered from a template, so no frozen inventory of numbers applies.

Numbers 0015 to 0018 were reserved for the wave-2 tickets that took those decisions: 0015
for the container image (T13), 0016 for the release process (T14), 0017 for mutation
testing, benchmarks and fuzzing (T15 and T16) and 0018 for dependency updates through
Renovate (T17). Each added its file, its manifest entry and its row above. Decision
0020 is about what the queue does, which the specification already states; the
maintainer asked for a record of why (T35). Decision 0021 records how the Quint CLI is
pinned and installed. Decision 0022 records what the Quint model of the queue is for, what
it may not decide, and what a green run of it does and does not show.
Decision 0023 records where the pocket order lives (T40): `Pocket.position` stays on
`Pocket` as a lifecycle-scoped field (`Integer when status = queued | leased`), cleared
to `null` on idling and parking while `Queue.next_position` remains shared with records.
Decision 0024 records the smolvm machine that runs Quint Studio, whose state lives
outside the worktree.
Decision 0025 sets out the caller contract (T43): what each action answers, the lease's id,
and the named refusals and their order. The maintainer ruled on its points on 2026-12-07.
Decision 0026 records the clock model put to the maintainer (T42). It is accepted, ruled
on 2026-12-07 and 2026-12-08: the queue keeps its latest time and holds a clock reading
behind it there, the tick that applies the lapses and the decays is stated on a surface
with a rule of its own, and anchored monotonic is the service's clock source.
`.scratch/tickets/T55-land-clock-model.md` lands it (landed on 2026-12-09).
Decision 0027 records that joining is dropped (T45): a consumer is the id it sends,
accepted on first use, and a publisher sends no id. The maintainer ruled on 2026-11-24 and
answered its open points on 2026-12-07 and 2026-12-08.
Decision 0028 records that CI skips `quint-part` and `quint` on a pull request only when
every changed path is on `scripts/quint-exempt-paths.txt`, classified from `HEAD^1` by the
`changes` job under `pixi-only` setup (T56, ruled 2026-12-12), and as amended on
2026-12-15 (T68) records the three-class local classifier (`just quint-needed`,
`scripts/quint-local-paths.txt`), direct-comparison reuse of quoted `just verify-quint`
runs and the `scripts/shell_fences.py` guard.
Decision 0030 records slash-delimited record names, `InvalidRecordName`, `pocket_key` on
`ack` and `nack`, and `PUT /records/{*name}` (T53, ruled 2026-12-10; T60 Stop 1 Q1–Q8,
ruled 2026-12-15).
Decision 0031 records that pass shards and (as amended on 2026-12-16) mutant shards are
dealt by measured cost from `quint/costs.txt`, receipts bump to format version 2 with the
`costs` digest, and CI enforces the 20-minute per-job ceiling at 1170 s as the last step
of both `quint-part` and `quint`, with helper unit tests under gate 21 (T67, ruled
2026-12-15 and amended 2026-12-16).
Decision 0033 records carrying optional per-version `trace_context` (`traceparent` 1 to
128 bytes of printable ASCII, optional `tracestate` 0 to 512 bytes of printable ASCII
and tab) untouched as one opaque unit with `payload`, with no W3C syntax check, no Quint
model change, no service-side spans and no OpenTelemetry dependency; accepted (ruled
2026-12-18 under T71), stated in the specification and design pages, not implemented and
left to the MVP (decision 0037).
Decision 0036 records moving `tickets/` to `.scratch/tickets/` so every work order shares
one home under `.scratch/`, keeping tool scope unchanged and amending decision 0028's
sentence on the `shell-fences` hook's scope (T87, ruled 2026-12-17).
Decision 0037 records removing the Rust implementations, the Python double, the Quint
model and its tooling, `loadgen/`, `fuzz/` and every third-party crate dependency to start
from a clean slate before merging to `main` and building the MVP (ruled 2026-12-29).
Decision 0038 records the rulings on the root module's two remaining open questions — a
read-only operator listing of the shed queues (question 2, ruled 2026-11-24) and the
opt-in `new_pocket_first` deployment switch (question 6, ruled 2026-11-23 and 2026-11-24)
— alongside the points still undecided before new tickets land them after the MVP
(recorded 2026-12-29).
The next decision is 0039 (0034 is reserved by T52
and 0035 by T36; 0032 is free, and so is 0029, held for T47, which amended 0022 instead of writing one).

## Writing a new one

Copy the shape of an existing entry: context, the decision, the consequences including
the ones that hurt, and what would reopen it. Add the file, add a manifest entry, add a
row above. A decision nobody can find is not recorded.

## Related pages

- [Documentation map](../README.md)
- [Architecture](../explanation/architecture.md)
- [Specifications](../explanation/specifications.md)
