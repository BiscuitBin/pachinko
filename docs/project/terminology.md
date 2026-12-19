---
title: "Terminology"
kind: "project"
audience: [contributor, maintainer, operator, agent]
canonical_for: [project_terminology]
requires: []
---

# Terminology

These words mean one thing here. Using them loosely is how a review ends up arguing
about vocabulary instead of behaviour, so each row names the word to use and the words
to avoid.

## The domain

The domain's words come from the Vocabulary section of the root module,
`docs/specs/pachinko.allium`, which picks one word where several would do. Each row
below names that module. When a row and the module disagree, the module is right and the
row is corrected. A ticket that adds a domain word to a specification adds its row here,
naming the module it comes from.

| Term | Meaning (module `pachinko`) |
| --- | --- |
| Pocket | One entry of the queue, named by a pocket key; it owns its records. Queued pockets are ordered by position, smallest first, and that order is the pocket order. Never group, partition or primary-queue entry. |
| Record | The one slot a record key has in a pocket, carrying the latest rank and payload; a supersede changes those two and keeps the record's position. Never message, item or event. |
| Rank | The publisher-supplied order between the versions of one key; higher wins, and pachinko only compares. A version is one publish of a key and its rank orders it; the rank itself is never called a version. |
| Payload | A version's opaque content: the payload bytes plus the optional trace context sent with them; pachinko never interprets either, and `payload` and `held_payload` carry both as one unit across every rule. Typed `String` in the module because Allium 3 has no byte type; the `String` stands for the whole content ([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)). Never body or value. |
| Supersede | A higher rank replaces a record's rank and payload in place; the record keeps its slot. Never duel, dedupe or upsert. |
| Superseded record | A version that lost a supersede while no consumer held it; a held version no consumer acked or nacked, replaced at its lease's end by the newer version deferred behind it; or an arrival with a lower rank than stored, marked stale. Kept visible until it decays. Never dropped: nothing is dropped silently. |
| Dead letter | A nacked version, made when the lease it was nacked under ends, never at the nack, and kept visible until it decays. Never poison message. |
| Lease | A consumer's exclusive, renewable claim on one pocket: one per consumer and one per pocket at a time. Each lease has a unique id, never reused, which batches, the lease read and release's answer carry; ack, nack, renew and release carry the lease's id, and an ended lease and an id never issued are refused as `LeaseNotActive`. Pull, ack, nack and renew extend it; release ends it. Never lock. |
| Consumer | The party that pulls, acks, nacks, renews and releases, named by the consumer id it sends with each of them. Nothing registers an id. Never holder, subscriber or worker, and never the library's caller, which is the row below. |
| Publisher | The party that publishes records into pockets. It sends no id. Never producer. |
| Batch | What a pull that claims or holds a lease hands back: the lease, the pocket key, `expires_at` and zero or more records, smallest position first. An empty batch is not an error. |
| Queued, leased, idle, parked | A pocket's states. Queued waits in the pocket order; leased is held by one consumer; idle has no records; parked was set aside after `max_consecutive_expiries` lease expiries with no ack, nack, release or revive between them, until a publish that adds or raises a record revives it. |
| Queued, held | A record's states. Queued waits in its pocket; held has been handed to the pocket's consumer and stays in the lease's held set until the lease ends. |
| Held set | The records a lease holds: each one handed out under it, at the rank and payload it was handed out with, with its mark, until the lease ends, whether acked, nacked or neither. The lease read shows it, and the lease's end, by release or lapse, reconciles it. Never transaction. |
| Mark | What the consumer has said of a held record under its lease: unsettled, acked or nacked. The first ack or nack stands; the lease's end acts on it. Never a record state, which is queued or held. |
| Deferred | A newer version that arrived while its key was held, waiting behind the held version until the lease ends; a still newer one replaces it and sheds it. Not a record state: the record is held. |
| Queue | The deployment's one queue: it owns the pocket order, hands out positions from 0, holds the latest time from `earliest_timestamp()` and records the last lease id granted from 0. Created by `StartDeployment`; one deployment is one queue, never topic. |
| Position | Where a pocket stands in the pocket order and a record in its pocket: the queue's counter when it entered or re-entered, smallest first. A pocket carries one only while queued or leased; an idle or parked pocket has none. A supersede and an expiry requeue keep it. A deferred version takes a fresh one when it arrives, its arrival position, which the record takes at the lease's end when the held version was acked or nacked; behind an unsettled held version it takes the held version's position instead. A release with records left or a revival gives the pocket a fresh one. Never timestamp. |
| Pocket order, the pocket's records | Say the pocket order for the queue of pockets and the pocket's records for what one pocket holds. Never primary queue or secondary queue. |
| Latest time | `queue.latest`: the queue's time, starting at a floor (`earliest_timestamp()`) at or before every clock reading and thereafter the latest effective timestamp committed by any clock-reading rule (`at = max(now, queue.latest)`). Rules hold readings behind it at it; rejected actions and clockless rules on an existing queue leave it alone. |
| Due | An active lease or shed entry whose `expires_at <= at`, where `at` is the tick's one effective timestamp (`max(now, queue.latest)`). Never overdue alone: an exact equality `expires_at = at` is due. |
| Tick | The `Timekeeping` trigger `Tick(queue)` and the pass it drives: hold one `at = max(now, queue.latest)`, commit `TickMovesTimeOn`, apply all due lapses earliest `expires_at` first then grant order, then decay due superseded records then dead letters earliest `expires_at` first then creation order, and report the lapsed leases and two decay counts. |
| Outcome | One trigger firing together with every event rule its chain emits (`Handed`, `PocketTouched`, `LeaseLapsed`, `Freed`), committed or rejected as one checked unit; every clocked outcome carries one `at`, while `StartDeployment` runs with no clock read and no `at`. |
| Publish outcome | What a publish answers (`PublishOutcome` in module `pachinko`): `created` (new pocket), `new_key` (new key in an existing pocket), `superseded` (replaced an unheld version or deferred behind a held one), or `stale` (older rank than stored or deferred). |
| Pocket fate | Whether a released pocket still has queued or deferred records (`queued`) or goes idle (`idle`) (`PocketFate` in module `pachinko`). |

## The repository

| Term | Meaning |
| --- | --- |
| Repository | This Git repository, `BiscuitBin/pachinko`: both crates, the handbook, the specifications, the tickets and the tooling. Never template: nothing renders it. Never workspace for the whole: the workspace is the crates alone. |
| Workspace | The Cargo workspace at the root. Two members, `crates/libpachinko` and `crates/pachinko`. |
| Library | `libpachinko`, under `crates/libpachinko/`. It holds the domain the specifications define, and it performs no effect itself. Always the library or `libpachinko`; never core, engine or SDK, and never the crate, since there are two. |
| Service | `pachinko`, under `crates/pachinko/`: the binary built around the library, whose `serve` command serves the queue over HTTP/JSON on tokio. It supplies the real implementations of the library's effect traits. Always the service or `pachinko`; never server, daemon or app, a rule that stands now that decision 0019 has chosen its runtime, transport and HTTP stack. A bare `pachinko` names the service, never the repository. |
| Caller | Whatever calls the library. The service is the only one today. Never consumer, which is a domain word: the party that pulls from a pocket. |
| Effect | A reach outside the computation itself: the clock, randomness, the filesystem, the network, the environment or threads. The library performs none; see [Architecture](../explanation/architecture.md). Never side effect, and never I/O: standard input and output are not on the list, and the list is wider than I/O. |
| Effect trait | The trait the library defines for one effect, through which its code reaches that effect. The service supplies the real implementation and a test supplies the fake. Two exist, `Clock` and `LeaseIds`; each arrived with the specification that names its effect (decisions 0003 and 0008). Never port, adapter or interface. The effects boundary is the rule as a whole, never one trait. |
| Fake | The in-memory implementation of an effect trait, kept beside the trait in the library and used by tests. Not a mock: it behaves, rather than recording calls. Never mock or stub. |
| Specification | An `.allium` file under `docs/specs/`. Decides behaviour, and wins wherever the code disagrees. Never requirements or design document: a ticket says what to do next, a specification says what the code does. |
| Module | One specification, named by its file without the extension: `pachinko` is `docs/specs/pachinko.allium`, the root module and today the only one. `just plan-spec <module>` takes this name. Where a Rust module could be meant, say specification module. |
| Surface | A boundary in a specification: what is exposed, what operations are provided, and what is guaranteed. |
| Guarantee | A named prose assertion on a surface. Acceptance criteria, not aspiration. |
| Gate | A check that can fail the build. Listed in [Quality gates](../reference/quality-gates.md); `just check` runs them all. Never lint for a gate in general: `lint` is one recipe. Never test for a gate in general: `test` is a recipe outside `just check`, and the gate runs the tests through `coverage` and `test-doc`. |
| Recipe | A `Justfile` target. The only supported interface to the checks. Never script or task for one: a script under `scripts/` is what a recipe may call, and a missing recipe is added to the `Justfile` rather than replaced by a pipeline. |

## Related pages

- [Specifications](../explanation/specifications.md)
- [Architecture](../explanation/architecture.md)
- [Repository map](repository-map.md)
- [Commands](../reference/commands.md)
