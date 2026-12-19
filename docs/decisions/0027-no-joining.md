---
title: "Decision 0027: No joining: a consumer is the id it sends"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_no_joining]
requires: []
---

# Decision 0027: No joining: a consumer is the id it sends

> **Status: accepted (ruled 2026-11-24; its open points answered 2026-12-07 and 2026-12-08
> under `tickets/T45-drop-joining.md`).** Joining is dropped for publishers and for
> consumers. T45 lands the ruling in the specification, the Quint model, the library, the
> service, the load generator, the double and the handbook. This record supersedes
> [decision 0019](0019-service-runtime-tokio-and-http.md) in part: the two join routes are
> removed and the batch publish route has a new path. Everything else of 0019 stands.

**Note, 2026-12-15 (amended by [decision 0030](0030-record-names-and-put-route.md)).** Ruled
on 2026-12-10 (`tickets/T53-pockets-as-object-storage.md` step 7) and 2026-12-15
(`tickets/T60-record-names-and-put-route.md` Stop 1): single publish moves from
`PUT /pockets/{pocket_key}/records/{record_key}` to `PUT /records/{*name}` (split at the last
literal `/` with raw-path `%2F`/`%2f` refused, and `PUT /records/` answering 400
`bad_request` after the body checks). `POST /records`, no joining, publisher-free publishes
and first-use consumer ids all stand.

## Context

Before T45, [`pachinko.allium`](../specs/pachinko.allium) had two rules under "Identity",
`PublisherJoins` and `ConsumerJoins`. Each created an entity, `Publisher` or `Consumer`,
and every other trigger took one of those entities. Nothing in the module said what an id
that never joined does. The Rust library and the Python double each refused it before any
rule ran, with refusals the module did not state. `double/SPEC-NOTES.md` put that gap to
the maintainer as finding 4 (notes N10, N18 and N22), and a second join with a taken id as
part of finding 5 (note N12).

The maintainer ruled on 2026-11-24. `tickets/T45-drop-joining.md` records the ruling and
its reason; the words are the ticket's, not a verbatim quote:

> Joining is dropped, for publishers and for consumers.
>
> The maintainer's reason: joining was never wanted, nothing plans to use it, the first use
> is one consumer with many workers and one or a few publishers, and it can be added later
> with intent. Keep things as simple as the goals allow.

The ruling left seven points open, and T45's step 1 found five more beside them (X1 to
X5). Before asking, the ticket ran fifteen trial edits of the module through
`just check-specs` and `just analyse-specs` and two rounds of adversarial review. At the
stop the maintainer asked for two outside reads. The maintainer answered through question
dialogs on 2026-12-07 (points 1a, 1b, 2 and 4) and 2026-12-08 (the rest, but for point 7,
the base branch, which the session's brief had set). The ticket's hand-back notes hold
the trials table, the reviews and every answer; the answers quoted below are the labels
of the options chosen.

## Decision

**No joining (2026-11-24).** As the ticket records the ruling:

- **Removed.** The rules `PublisherJoins` and `ConsumerJoins`; `entity Publisher` and the
  publisher argument of `Publish`; the invariants `UniquePublisherId` and
  `UniqueConsumerId`; the `UnknownPublisher` and `UnknownConsumer` refusals; the join
  routes of the HTTP surface.
- **Kept.** A caller-supplied consumer id on pull, renew, ack, nack and release, accepted
  on first use with no registration; `Lease.consumer`, `DeadLetter.nacked_by`, and one
  lease per consumer id.
- **A stated consequence, which the specification must say.** Two workers that send the
  same consumer id share one lease, and nothing catches that mistake once the join's
  refusal of a taken id is gone. The `Consuming` surface says it in a new guarantee,
  `ConsumerIdAcceptedOnFirstUse`.
- **N12 is moot.** There is no second join once there is no join.

**The consumer is a plain id (point 1a, 2026-12-07): "B: a plain id (Recommended)".**
`Lease.consumer` and `DeadLetter.nacked_by` are a `String`. The rules keep their text and
the name `consumer`, and `OneActiveLeasePerConsumer` is written pairwise over leases. The
option that lost, a `Consumer` entity created on first use, kept an entity per id ever
sent, with no rule to remove one, needed the id uniqueness the ruling removed, and gave a
party that had not yet pulled no entity for the surface to face.

**The `Consuming` surface faces an external party, under the module's one waiver (point
1b, 2026-12-07): "External party + waiver (Recommended)".** Allium lets a surface face an
`actor` or an entity and never a `String`, so the module declares
`external entity Consumer { id: String }`, which the surface faces as `party`. The lease
read is scoped by `party.id` and each action carries it. The module creates no
`Consumer` and says nothing on whether two parties may share an id. The pinned checker
reports `allium.externalEntity.missingSourceHint` on any external entity here, because
the reminder asks for the governing specification to import and such a party is governed
by no module. The declaration therefore carries `-- allium-ignore` for that one code, the
module's first waiver, with its reason on the line above: "The reminder asks for a
governing import; such a party has none." The handbook's waiver terms admitted a waiver
only where the diagnostic itself is wrong; they gain this one case, in
[Work with the specifications](../how-to/work-with-the-specs.md#diagnostics-and-waivers).

The forms tried in its place, and what each lacked:

| Form | Checker | What it lacked |
| --- | --- | --- |
| No `facing`, a free name in the surface's `let` | passes | Nothing binds the name the read and the actions use. The checker accepts that; the language reference's validation rule 29 asks that every exposed field be reachable from a binding the surface declares. |
| Every active lease exposed, each action given the lease's own consumer | passes | The consumer id the party sent is lost, and the read widens to every lease (review T45-1, both rounds). |
| A `context` on an active lease | passes | A surface with a `context` is absent when nothing matches, and a party with no lease must still be offered `Pull`. |
| An internal `entity Consumer { id: String }` only the surface faces | passes | No rule creates the entity, so that a party exists to make the first pull rests on a comment. An outside read found it beyond the answer to 1a, under which `entity Consumer` goes. |
| An external `Consumer` that leases reference | fails, `missingSourceHint` and `allium.field.unused` | The mapping from the string a party sends to an entity is undefined. |

The checker accepted every surface form tried under the two models, so the choice was made
by reading the language reference, not by the gate.

**`Publishing` has no `facing` (point 2, 2026-12-07): "No facing clause (Recommended)".** A
publisher sends no id, and no placeholder entity is declared for it.

**The wire (points 3a and 3b, 2026-12-08).** The single publish,
`PUT /pockets/{pocket_key}/records/{record_key}`, takes `{"rank", "payload"}`. The batch
route is `POST /records`; it was `POST /publishers/{publisher_id}/publish`. The maintainer
left the path to practice: "Follow best practice for REST api's. Remember that this is your code
base, and we can do whatever we need to do going forward." The executing agent chose
`POST /records`. Codex Sol, asked for a read on REST practice, preferred
`POST /records:batchPublish` (Google AIP-136). Asked to veto the agent's choice, the
maintainer answered "POST /records (Recommended)". An empty `records` is still refused
with a 400. In a body that still sends `publisher_id`, on a single publish, on a batch or
on a batch's row, the field is ignored, as every unknown field is on every body today,
and the publish is applied as it would be without it. Rejecting unknown fields on
every body, with a 400 that names the field, is a ticket of its own, drafted at T45's
close: "Draft a ticket (Recommended)". Note of 2026-12-09:
`tickets/T54-reject-unknown-fields.md` landed that change — every JSON request body now
refuses any unknown field (`publisher_id` included) with 400 `bad_request` naming the
field and, on a batch row, serde's 0-based `records[n]` path
([HTTP API](../reference/http-api.md#routes)). Note of 2026-12-15:
[decision 0030](0030-record-names-and-put-route.md) moves the single-publish route from
`PUT /pockets/{pocket_key}/records/{record_key}` to `PUT /records/{*name}` (while keeping
`POST /records` and the body rules above).

**A never-seen id (point 4, 2026-12-07): "204, no new check (Recommended)".** A consumer id
is sent in the path of the pull and of the lease read and in the body of ack, nack, renew
and release. Nothing registers it. The lease read answers 204 for any id that holds no
lease, and `Queue::lease_view` returns an `Option`. Ack, nack, renew and release get no
new check: the lease checks that exist answer, under the names and in the order merged
when the code lands.

**What goes with the joins (2026-12-08).** Scenarios S009 and S010 are a gap in the
catalog and their ids are not reused: "Leave a gap, say why (Recommended)".
`Snapshot.consumers` goes with `Snapshot.publishers`: "It goes (Recommended)". It goes in
the library and in the double. The double builds its index of each consumer id's active
lease from the leases, and a test pins that the library's index loses its entry on
release and on expiry.

**What this supersedes in decision 0019 (point 6, 2026-12-08): "New record 0027
(Recommended)".** Decision 0019's Wire paragraph fixes the wire as "PR 39's routes, plus a
batch publish route". PR 39's routes, read at `cf1a6b2` in `crates/pachinko/src/http.rs`,
include `POST /publishers/{publisher_id}` and `POST /consumers/{consumer_id}`. This record
removes those two and moves the batch route, whose path 0019 does not name. HTTP/1.1,
JSON, axum, PR 39's other routes and every other paragraph of 0019 stand.

**What this does not touch.** [Decision 0025](0025-caller-contract.md)'s rulings on what
each action answers, the lease's id and the named refusals; `tickets/T50-lease-id.md`,
`tickets/T51-answers.md` and `tickets/T52-refusals.md` land those. Every refusal but the
removed ones keeps the name, order and status it has today. There is still no
authentication.

**The Quint model.** [Decision 0022](0022-quint-model-of-the-queue.md)'s model loses its
two join rules, the joined conjunct of its publish and pull guards, and the properties
`AnsweredStepIsByJoinedParty`, `UniquePublisherId` and `UniqueConsumerId`. A publish's
payload takes a tag of its own from a constant, `payloadTags`, in place of the publisher
id, as `payload` is its own argument of the Allium's `Publish`: "Payload is its own input
(Recommended)" (X3). The mutant that let an unjoined publisher open a pocket is removed:
"Remove the patch (Recommended)" (X2). `ConsumerIdAcceptedOnFirstUse` is a property under
its Allium name, as decision 0022 asks of every guarantee the model reaches. T45 lands
before QM20, QM21 and QM22: "T45 first (Recommended)" (X1). That overturns the order ruled
on 2026-12-03, as the ticket's X1 row records; QM20 and QM21 are left with nothing to do,
and QM22 is rewritten against `pachinko_walk`.

## Consequences

- **A wire break.** The removed routes answer 404 or 405 to a client that still joins or
  still posts a batch to the old path. The maintainer's answer on 3b says the service "is
  not currently in use"; the load generator moves in the same change.
- **Nothing detects a shared id.** Two workers that send one consumer id share its lease:
  a pull by either extends it, and either can ack, nack, renew or release under it. The
  join's refusal of a taken id was the only check, and it is gone.
- **Nothing is kept per id.** Any client can send any id, so the ids are unbounded. The
  library keeps one index entry for a consumer id only while that id holds an active
  lease, and removes it on release and on expiry. It keeps no ended lease. A dead letter
  still names the consumer that nacked it, in `nacked_by`, until it decays.
- **No authentication.** Anyone who can reach the address can use any consumer id, as
  [Security model](../explanation/security-model.md#the-network-surface) says.
- **A public API shrinks.** `Queue::publisher_joins`, `Queue::consumer_joins`, `JoinError`,
  `PublisherId`, the three unknown-id error variants, `Snapshot.publishers` and
  `Snapshot.consumers` go, and `Queue::publish` takes no publisher.
- **The module carries a waiver.** It is valid only against the checker version it was
  verified on, so it is checked again whenever the Allium pin moves.
- **The counts move.** The module has 33 invariants where it had 35. The catalog's ids
  are no longer contiguous, which `tickets/T39-decide-q2-q6.md` and
  `tickets/T47-start-rule-and-config-bounds.md` each assume in an acceptance line.
- **The model's measured history is the old model's.** Decision 0022's timings, depths and
  counts were measured with the joins in the trace; it carries dated notes saying so.

## What would reopen this

- A need to tell two clients apart, or to refuse a taken id: authentication, or a join
  added "later with intent", as the ruling allows.
- A need to know which publisher sent a record, which brings a publisher id back to the
  wire and a party for `Publishing` to face.
- A second module, or a change to the checker, that gives such a party a governing
  specification to import or stops `missingSourceHint` firing; the waiver is dropped then.
- The ticket that rejects unknown request fields, which turns a stale `publisher_id` from
  ignored into a 400. Note of 2026-12-09: done in `tickets/T54-reject-unknown-fields.md`
  ([HTTP API](../reference/http-api.md#routes)).

## Related pages

- [`pachinko.allium`](../specs/pachinko.allium), the root module
- [HTTP API](../reference/http-api.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
- [Security model](../explanation/security-model.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](0019-service-runtime-tokio-and-http.md)
- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Decision 0025: The caller contract](0025-caller-contract.md)
- [Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}](0030-record-names-and-put-route.md)
