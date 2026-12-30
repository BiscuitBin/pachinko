---
title: "Decision 0038: An operator lists the shed queues, and a new pocket can go first"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_shed_listing_and_new_pocket_first]
requires: []
---

# Decision 0038: An operator lists the shed queues, and a new pocket can go first

> **Status: accepted.** Ruled on 2026-11-23 and 2026-11-24, deferred until after the MVP
> on 2026-12-04, and recorded here on 2026-12-29 (moved from deferred ticket `T39`, which
> was removed for the clean slate under [decision 0037](0037-clean-slate.md)). Not in the
> specification yet: open questions 2 and 6 stay in
> [`docs/specs/pachinko.allium`](../specs/pachinko.allium) until the change that lands
> their behaviour, which new tickets will plan.

## Context

[`docs/specs/pachinko.allium`](../specs/pachinko.allium) ends with two `open question`
lines, questions 2 and 6 in the module's numbering, which never compacts:

- Question 2: "Who reads the superseded and dead-letter queues, and what can they do: an
  operator listing, a replay action back into the pocket, or a consumable stream under
  the lease model? The answer also fixes what an entry must carry; reason and nacked_by
  are kept on that assumption."
- Question 6: "Should a newly created pocket be able to jump to the front of the queue,
  opt-in, for fast first service?"

On 2026-11-23 and 2026-11-24 the maintainer ruled on all six questions the module then
carried. Four rulings (questions 3, 4, 5 and 7) changed only wording and are already
closed in the module's Open Questions comment. The rulings on questions 2 and 6 add
behaviour no implementation has, so the maintainer chose to land them with their code and
tests so the specification and the code agree at every commit, deferred them until after
the MVP on 2026-12-04, and moved their record here on 2026-12-29. Until new tickets land
them, both `open question` lines stay in the module and no code answers either.

## Decision

### Question 6: `new_pocket_first` (ruled 2026-11-23, details 2026-11-24)

A per-deployment switch puts every newly created pocket ahead of all others.

- **Why.** "The key case is a newly onboarded tenant. An existing tenant already has data
  to use the product with. A new one has nothing to do until its first pass through the
  queue, so first service decides its time to value."
- **The switch.** `config.new_pocket_first: Boolean = false`, one value per deployment
  (no per-pocket or per-publish opt-in). "Off is today's behaviour exactly."
- **Only a first creation jumps.** "The pocket `PublishIntoNewPocket` creates jumps. A
  revived idle or parked pocket goes to the back, as today."
- **New pockets among themselves.** "They queue oldest first, ahead of every other
  pocket."
- **Starvation is accepted, and the specification says so.** "With the switch on, other
  pockets are claimed only when no new pocket is waiting." There is no bound on
  starvation with the switch on.
- **After the first lease, today's rules apply.** "A release with records left gives the
  pocket a fresh position at the back. A lapse keeps the pocket's standing and retries
  it, and it parks at the threshold."
- **A named consequence.** "With the switch on, a lapsed ordinary pocket keeps its
  position but is retried behind every waiting new pocket. Two texts in the module then
  say too much and need rewording: the Lease expiry comment's 'the pocket keeps its
  place at the front', which `LeaseExpiryKeepsPocketAtFront` is named for, and
  `ExpiryRecoversWithinTtl`'s 'pullable again at once'."

**Suggested model (suggestion, not a ruling).** The ticket that carried this ruling
suggested a Boolean on `Pocket` for its first-service standing, "which
`PullClaimsFrontPocket` prefers and which a release, idling and a revival clear.
Positions stay one rising counter. The field is not called a 'mark': in the module a mark
is an ack or a nack." Under [decision 0023](0023-pocket-order.md)'s Model B1
(`Pocket.position: Integer when status = queued | leased`, cleared to `null` on idling
and parking while `Queue.next_position` remains one rising counter shared with records),
this suggestion remains compatible. Whether the suggestion stands is confirmed with the
maintainer before landing.

### Question 2: read-only operator listing of the shed queues (ruled 2026-11-24)

"An operator lists both shed queues, read-only. There is no replay and no consuming."

- **Read-only.** "An operator reads `SupersededRecord` and `DeadLetter` entries, and
  nothing the operator does changes state." Listing never removes an entry, resets a TTL
  or touches a pocket.
- **No replay, no consuming and no revival.** There is no replay action back into a
  pocket and no consuming of either shed queue under the lease model. Bounded by the
  2026-11-23 ruling on question 7 (only a publish revives a parked pocket, with no
  cooldown), "the operator of question 2 gets no action that revives a parked pocket."
- **Kept fields.** "`SupersededRecord.reason` and `DeadLetter.nacked_by` stay, since the
  listing shows them. The question's last sentence is answered by that."
- **Ruled ordering constraint (2026-11-24).** "The listing must not present `shed_at`
  order as version order. `shed_at` is the time a version was shed and does not order a
  key's versions; `rank` does, as the comment on `entity SupersededRecord` says."

### Undecided points to settle before landing

None of the following is assumed; each is put to the maintainer before the specification
and implementation change lands.

For the operator listing (question 2):

1. **The listing's order**, within the ruled constraint above that `shed_at` order is
   never presented as version order. Equal-`shed_at` capacity eviction ties under
   `NeverRefusedForCapacity` also stay open alongside this (see
   [Tick order](../explanation/tick-order.md)).
2. **Scope.** "Whether a listing covers the whole deployment or one pocket."
3. **How an Operator exists in the specification.** Whether as an `actor` or as an
   entity. After [decision 0027](0027-no-joining.md) dropped joining,
   [`docs/specs/pachinko.allium`](../specs/pachinko.allium) declares `Consumer` as
   `external entity Consumer` ("A party is governed outside this module, which creates
   none"), not as an entity created by a join.
4. **Transport and authentication.** "The route's transport and authentication under
   [decision 0019](0019-service-runtime-tokio-and-http.md), which records that the service
   has no authentication and listens on loopback by default."

For `new_pocket_first` (question 6) and the shared surface:

- **Model confirmation.** Whether the suggested Boolean-on-`Pocket` model stands, what
  clears it and its field name.
- **Pre-existing pockets on switch-on.** "What `new_pocket_first` means for a pocket that
  already exists when a deployment turns the switch on, if the model leaves that open."
- **Public names.** The service flag for `new_pocket_first`, the HTTP route for the
  listing and the library's listing API. The library and the service land together ("A
  config field the service cannot set, or a listing the library exposes and no route
  reads, is half a ruling").

## Consequences

- With `new_pocket_first` on, ordinary pockets — including a lapsed ordinary pocket
  retrying below the parking threshold — can be starved indefinitely while newly created
  pockets keep arriving. Any fairness check that assumes every queued pocket is
  eventually claimed holds only with the switch off.
- Landing `new_pocket_first` requires rewording the two module texts named above
  ("the pocket keeps its place at the front" in the Lease expiry comment and "pullable
  again at once" in `ExpiryRecoversWithinTtl`) so the specification stays accurate under
  both switch values.
- Because the operator listing is read-only and has no replay, consuming or revival
  action, getting a superseded or dead-lettered payload back into a pocket means publishing
  it again, judged against the stored rank like any other publish. A publish is also the
  only thing that revives a parked pocket.
- An operator route on an unauthenticated HTTP service
  ([decision 0019](0019-service-runtime-tokio-and-http.md)) can expose superseded and
  dead-lettered payloads (including any `trace_context` carried under
  [decision 0033](0033-distributed-tracing-context-propagation.md)), so undecided point 4
  must be answered and recorded in [Security model](../explanation/security-model.md) in
  the same change that adds the route.
- Leaving open questions 2 and 6 in the specification until new tickets land them keeps
  the specification and code aligned while deferring both features until after the MVP.
- Leaving the four listing points, the `new_pocket_first` model details and the public
  names undecided means implementation cannot start until the maintainer answers them.

## What would reopen this

- Operational experience showing that unbounded starvation of ordinary pockets under
  `new_pocket_first` needs a fairness bound, aging or per-pocket opt-in.
- A product requirement for operator replay into pockets, lease-based consumption of the
  shed queues, or operator revival of parked pockets (which would also reopen question
  7).
- A conflict found while writing the rules between the Boolean-on-`Pocket` suggestion and
  the pocket-order model ([decision 0023](0023-pocket-order.md)) or the clock and tick
  model ([decision 0026](0026-clock-model.md)).
- A security requirement for the operator listing that
  [decision 0019](0019-service-runtime-tokio-and-http.md)'s unauthenticated
  loopback-by-default model cannot satisfy.

## Related pages

- [Architecture decisions](README.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](0019-service-runtime-tokio-and-http.md)
- [Decision 0023: Where the pocket order lives](0023-pocket-order.md)
- [Decision 0027: No joining: a consumer is the id it sends](0027-no-joining.md)
- [Decision 0037: A clean slate before the MVP](0037-clean-slate.md)
- [Specifications](../explanation/specifications.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
- [Tick order](../explanation/tick-order.md)
- [Security model](../explanation/security-model.md)
