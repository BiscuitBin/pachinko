---
title: "Decision 0025: The caller contract"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_caller_contract]
requires: []
---

# Decision 0025: The caller contract

> **Status: proposed (drafted 2026-12-07 under `tickets/T43-caller-contract.md`).** Four rulings
> of 2026-11-24 are decided and are drafted below. Nine open points, and seven points found
> beside them, are not ruled: each is set out with its options and no option is chosen. This
> record changes no specification, crate or double file; follow-up tickets land what is ruled.

## Context

[`pachinko.allium`](../specs/pachinko.allium) says what each action does to the state and little
about what a caller gets back. A pull answers `Batch` or `NoPocketAvailable`; every other
trigger answers nothing. A `Lease` has no id a caller can present, though every ack, nack, renew
and release names its lease. A trigger no rule accepts is "rejected", and no rejection has a
name or a place in an order. The Rust library and service (`crates/`) and the Python double
(`double/`) each filled those gaps their own way. `double/SPEC-NOTES.md` records the gaps as
findings 2, 3 and 5 and as what finding 1 left, resting on notes N05, N11, N13, N15, N20, N21,
N23, N24 and N32.

### The rulings (all 2026-11-24, decided)

1. **Actions under a lease answer its `expires_at`** (finding 2). Every action that works under
   a lease and extends it answers the lease's `expires_at`: pull, renew, ack and nack. The
   maintainer's reason for ack and nack: they operate under the lease and implicitly renew it.
2. **A lease has an id in the specification** (finding 3). The id is unique for the deployment's
   life, never reused, and exposed in the `Batch` and in the `Consuming` surface's lease view.
   The id is a UUIDv7.
3. **An ended lease may be forgotten** (what finding 1 left). An implementation may forget an
   ended lease, since an id that matches no active lease is refused either way. This completes
   the ruling of 2026-11-20 that an ended lease is an implementation detail: the specification's
   letter still keeps every ended lease, and it is to say that one may be forgotten. The ruling
   of 2026-11-20, recorded under N24 in `double/SPEC-NOTES.md`, says when: an implementation may
   keep an ended lease or "forget it once the outcome that ends it is over".
4. **The specification names its refusals and fixes the order they are checked** (finding 5).

Three rulings of the same day belong to other tickets and bound this record:

- **Joining is dropped** (`tickets/T45-drop-joining.md`). A caller-supplied consumer id stays on
  pull, renew, ack, nack and release, accepted on first use. `UnknownPublisher`,
  `UnknownConsumer` and the two already-joined refusals are today's and are not in the intended
  contract.
- **No claim without records** (`tickets/T46-no-claim-without-records.md`). A pull with a limit
  below 1 by a consumer with no lease claims no pocket and hands nothing; inside a held lease it
  still extends the lease with an empty batch. What that pull answers is open point 7.
- **Starting a deployment is a rule** whose `requires` are the five config bounds
  (`tickets/T47-start-rule-and-config-bounds.md`). The name of its refusal is open point 8.

What a tick reports, and what `now` is, belong to `tickets/T42-clock-model.md`. Its ruling 1 of
the same day bounds this record too: "Time never runs back: `now` never decreases. A refusal
does not advance it."

A ruling of 2026-12-05 bounds a rank to a signed 64-bit integer
(`tickets/T48-bound-rank-to-signed-64-bit.md`). That ticket waits on this record "for the name,
check order and HTTP mapping of the refusal of an out-of-range rank". It is point 2 under
"Points found beside the nine".

## What exists today

Read at commit `e3744d1`. Paths are under `crates/libpachinko/src/` for the Rust library,
`crates/pachinko/src/` for the service and `double/pachinko_double/` for the double.

### What each trigger answers

| Trigger | The specification | The double | The Rust library | The service |
| --- | --- | --- | --- | --- |
| publish | nothing | nothing | `PublishOutcome`: `Created`, `NewKey`, `Superseded`, `Stale` | the single `PUT`: `{"outcome": ...}` with `created`, `new_key`, `superseded` or `stale`; the batch route: `{"outcomes": [...]}`, one value per row, and there an equal rank is a fifth row value, `equal_rank`, inside a 200 |
| pull | `Batch(consumer, lease, pocket, records)` or `NoPocketAvailable(consumer)` | `Batch` (consumer id, lease id, pocket key, records) or `NoPocketAvailable(consumer)`; no expiry | `PullOutcome::Batch { lease, pocket_key, expires_at, records }` or `NoPocketAvailable`; no consumer | a batch, `{"outcome": "batch", ...}` with `lease_id`, `pocket_key`, `expires_at` and `records`, or `{"outcome": "no_pocket"}` |
| renew | nothing | nothing | the lease's `expires_at` | `{"expires_at": ...}` |
| ack, nack | nothing | nothing | `SettleOutcome`: `Acked` or `Nacked`, for a first mark and a repeat alike | `{"outcome": "acked"}` or `"nacked"`; no `expires_at` |
| release | nothing | nothing | `(PocketFate, Lease)`: `Queued` or `Idle`, and the lease as it ended | `{"pocket": "queued"}` or `"idle"`; the ended lease is dropped |
| the lease view | pocket key, `expires_at`, each held record's key, `held_rank`, `held_payload`, `mark`; no id | `LeaseView` with `pocket`, `expires_at` and `records`, each `key`, `held_rank`, `held_payload`, `mark`; no id; `None` with no lease | `LeaseView { pocket_key, expires_at, records }`, each record `key`, `rank`, `payload`, `mark`; no id; `None` with no lease | `pocket_key`, `expires_at` and `records`, each `record_key`, `rank`, a Base64 `payload` and `mark`; no `lease_id`; 204 with no lease |

A publish that revives a pocket has no outcome of its own. `PublishOutcome` is chosen from the
record alone, before the pocket's status is read:

| The pocket before | The publish | The Rust answers | Test in `crates/libpachinko/tests/queue/` |
| --- | --- | --- | --- |
| idle (it has no record) | any key at any rank | `NewKey` | `lease.rs`, `a_publish_revives_an_idle_pocket_at_the_back` |
| parked, key absent | any rank | `NewKey` | `expiry.rs`, `three_consecutive_lapses_park_the_pocket_and_a_publish_revives_it` |
| parked, key stored | a higher rank | `Superseded` | `expiry.rs`, `a_supersede_revives_a_parked_pocket` |
| parked, key stored | a lower rank | `Stale`; not revived | `expiry.rs`, `a_stale_publish_into_a_parked_pocket_leaves_it_parked_with_its_count` |
| parked, key stored | the stored rank | refused, `EqualRank`; not revived | `expiry.rs`, `an_equal_rank_publish_does_not_revive_a_parked_pocket` |

Each test named is in the tree at `e3744d1`. Two corners have no named test: a key the idle
pocket held and lost, and any publish into a parked pocket with no records. Both follow from
the same code path and answer `NewKey`; that is a reading of the code, not a run.

### Today's refusals

| Trigger | The double (`refusals.py`) | The Rust (`error.rs`) | The service |
| --- | --- | --- | --- |
| making a queue | `ConfigRefused`, raised when a `Config` is made, naming every config invariant the config breaks, in the order the module declares them | `ConfigError::MaxConsecutiveExpiriesZero`, then `MaxPullBatchZero`; the first only. A negative TTL cannot be built: scenario S005 is a `compile_fail` doctest on `lease_ttl`, with one more for each of the other two TTLs | two paths, and the service does not start on either. A flag that does not parse, a negative TTL or a negative count among them, is `ServeError::Usage`, before the library is asked. A zero count parses, reaches the library's check and is `ServeError::Config` (`config.rs`) |
| a join | `PublisherAlreadyJoined`, `ConsumerAlreadyJoined` | `JoinError::PublisherExists`, `ConsumerExists` | 409 `publisher_exists`, `consumer_exists` |
| publish | `UnknownPublisher`, `EqualRankRefused` | `PublishError::UnknownPublisher`, `EqualRank` | 404 `unknown_publisher`; 409 `equal_rank` on the single `PUT` |
| pull, lease view | `UnknownConsumer`; `PullRefused`, reached only from a hand-built state | `PullError::UnknownConsumer`; for a pull that claims, `PullError::LeaseId` over `LeaseIdError::Exhausted` or `StillActive` | 404 `unknown_consumer`; on a lease-id failure the queue's owner stops with `ServeError::LeaseIdsExhausted`, and that pull is never answered: its requester is answered 503 `not_ready` when its handler sees the owner stop, or 408 `request_timeout` if the request's own bound comes first |
| renew, release | `UnknownConsumer`, `LeaseFenced`; for release, `ReleaseRefused`, reached only from a hand-built state | `LeaseActionError::UnknownConsumer`, `LeaseNotActive`, `LeaseNotYours` | 404 `unknown_consumer`, 409 `lease_not_active`, 403 `lease_not_yours` |
| ack, nack | as renew, then `RecordNotHeld`, `MarkConflict` | as renew, then `RecordNotHeld`, `MarkConflict` | as renew, then 404 `record_not_held`, 409 `mark_conflict` |

The service also answers with six codes of its own, for a request's shape, size or timing or
for its own readiness: `bad_request`, `too_many_rows`, `payload_too_large`, `body_too_large`,
`request_timeout`, `not_ready`. A lease id that is not 32 lower-case hexadecimal digits is a
400 `bad_request` before anything reaches the queue. A publish body's `rank` is decoded as an
`i64`, and a body the decoder rejects for anything but its size is a 400 `bad_request`
(`http.rs`); so a rank outside the signed 64-bit range is a `bad_request` today. That is read
from the code: no test at this commit sends such a rank.

What a refusal carries differs, by implementation and by refusal. The Rust's variants carry
data: `EqualRank { key, rank }`, `LeaseNotActive(LeaseId)`, `LeaseNotYours(LeaseId)`,
`RecordNotHeld(RecordKey)`, `MarkConflict(RecordKey)`. The service sends
`{"error": code, "message": text}`. The double's each carry their own fields: `ConfigRefused`
the names of the broken invariants; `EqualRankRefused` the pocket key, the record key and the
rank; `LeaseFenced` the action, the consumer's id and the lease's id; `RecordNotHeld` those
three and the record key; `MarkConflict` those four and the mark that stands.

### The order of the checks today

| Trigger | The double | The Rust library |
| --- | --- | --- |
| making a queue | every bound is evaluated; all broken ones are named | `max_consecutive_expiries`, then `max_pull_batch`; the first failure returns |
| publish | `UnknownPublisher`, then the Publish table; no guard holds only for an equal rank | `UnknownPublisher`; then the clock is read (`queue/publish.rs` line 70); then the record decides, `EqualRank` among its cases |
| pull | `UnknownConsumer`, then the Pull table; `PullRefused` when no guard holds, from a hand-built state alone | `UnknownConsumer`; with a lease, never refused; without one, no queued pocket answers `NoPocketAvailable`; then an id is drawn (`Exhausted`), then checked against the active leases (`StillActive`); then the clock is read |
| renew, release | `UnknownConsumer`, then `LeaseFenced`; for a release, then `ReleaseRefused`, from a hand-built state alone | `UnknownConsumer`, `LeaseNotActive`, `LeaseNotYours`; then the clock |
| ack, nack | `UnknownConsumer`, `LeaseFenced`, `RecordNotHeld`, `MarkConflict` | `UnknownConsumer`, `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`; then the clock |

The service's own six codes are not one stage that always comes before the queue's checks:

- On the four lease-action routes the handler decodes the body and parses the path's lease id
  before it sends a command to the queue's owner. That the body is decoded before the lease id
  is parsed is an inference from the handler signatures in `http/leases.rs`, not a run. The
  lease view route reads no body and no lease id.
- The request timeout bounds a handler from start to end, on every route but `/healthz` and
  `/readyz`. [The HTTP API](../reference/http-api.md)
  says "A command the handler already sent to the owner is not withdrawn: the owner still
  applies it", and that "a 408 can come before the command reaches the owner". So a 408 says
  nothing about whether the action was applied.
- A 503 `not_ready` can come from the service's readiness, from the owner having stopped, or
  from a library result the service has no code for (`http.rs`, `unmapped`).
- The owner skips a pull whose requester has gone and grants no lease for it (`actor.rs`).

Scenario S070 pins lease before record: an ack by a third consumer of a key the lease's pocket
does not hold is a lease refusal. Scenario S085 pins that a mark conflict changes nothing and
reads no clock; S042 and S049 pin that the other refused acks and nacks change nothing. One
refusal does read the clock today: the Rust's `EqualRank`, since `now()` is called before the
record is compared, and that call also moves the queue's held latest time forward
(`queue.rs`). T42's ruling is that a refusal does not advance `now`. The
double's `EqualRankRefused` reads no clock, which is an inference from its guards, since no
test of the double asserts it.

### A lease and its id today

- The Rust registry holds exactly the active leases; an ended lease leaves it
  (`queue/leases.rs`). The double keeps every ended lease.
- For a consumer that has joined, naming an id never issued, or an ended lease, answers
  `LeaseNotActive` in the Rust and `LeaseFenced` in the double, and naming another consumer's
  active lease answers `LeaseNotYours` in the Rust and `LeaseFenced` in the double. A consumer
  that never joined is answered `UnknownConsumer` first, in both, until
  `tickets/T45-drop-joining.md` lands.
- `LeaseId` wraps a `u128` and prints as 32 lower-case hexadecimal digits. The library's
  `LeaseIds` trait is `fn next(&self) -> Result<LeaseId, LeaseIdError>`: it is given no time.
  The library has a `Clock` trait and no randomness trait.
- The service's source, `EpochSerialLeaseIds`, puts an epoch drawn once from the operating
  system's random source in the high 64 bits and a serial from 1 in the low 64. The double's
  `SequentialLeaseIds` gives `lease-1`, `lease-2` with its default prefix.
- A claim draws its id (`queue/pull.rs` line 99) before it reads `now` (line 108).
- `StillActive` catches an id that repeats an active lease's. A repeat of an ended lease's id is
  not caught, because the registry has forgotten that lease; "never reused" is the source's
  promise alone. The library accepts any `LeaseIds` implementation, and the registry's `grant`
  inserts under the id, so that check is what stops a repeated id from overwriting an active
  lease (`queue/leases.rs`).
- The double keeps every lease under its id and raises `Defect`, not a refusal, when a new
  lease's id is one it already holds (`queue.py`, `create`).
- The Quint model, `quint/pachinko.qnt`, has three answers (`NoAnswer`, `Batch`,
  `NoPocketAvailable`), names no refusal, identifies a lease by a list index, and does not
  model ack, nack or renew.

## The sources

### Allium 3

`allium-skill-reference/allium/language-reference.md` was read in full, with the other files
under `allium-skill-reference/`. Line numbers below are that file's unless another is named.

**There is no construct that names a rejection.** The reference's whole account is the section
"Preconditions (requires)": "Preconditions must be true for the rule to execute. If not met, the
trigger is rejected." (line 820) and "For external stimulus triggers: The action is rejected;
caller receives an error" (line 833). None of the declaration kinds, clauses or annotations
gives that error a name, a type or a payload.

**There is no construct that orders checks.** Nothing orders the `requires` of one rule or the
rules of one trigger. "When multiple rules share a trigger, their `requires` clauses determine
which fires. If preconditions overlap such that multiple rules could match simultaneously, this
is a spec ambiguity." (line 745). `test-generation.md` line 132: "The language reference does
not formally define rule atomicity or evaluation order." The two orders the reference does state
are inside one expression: "`and` and `or` short-circuit left to right" (line 1116), and the
branches of `if`, `else if`, `else`.

What the reference permits for each way of stating a refusal:

- **A rule per refusal.** Valid: "All rules have at least one trigger and at least one ensures
  clause" (line 1912), and a trigger emission is a form of `ensures`. The module already has one,
  `PullFindsNoPocket`. Its guard must not overlap another rule's on the trigger, so the guards
  carry the order. A lookup that matches nothing is null, "accessing fields on a null binding is
  an error" (line 1023), and "Comparisons with null produce false" (line 370), so each guard has
  to place the null case. When such a rule fires the trigger is no longer "rejected" in the
  reference's sense: the refusal is an ordinary outcome.
- **A `@guarantee` on the surface.** Valid, and prose: "Structurally validated by the checker;
  prose content is not evaluated." (line 2221).
- **A comment on each `requires`.** Valid, with no meaning to the checker and no name any tool
  sees.
- **One rule with a conditional `ensures`**, a form the ticket did not list. The syntax is
  valid. Its `if` guards "reference the resulting state" (line 862), so a branch that tests the
  state before the rule needs a `let`. Its refusal branches cannot stand behind a `requires`,
  which meets another rule of the reference: "Accessing a `when`-qualified field without a
  `requires` guard narrowing to a qualifying state is an error" (line 456). A record's `mark` is
  such a field.

**What an emission carries.** "Parameter values follow normal expression resolution: bound names
are resolved first, then enum literals if the parameter has a declared type on the receiving
rule. Bare identifiers that resolve to neither a binding nor an enum literal are a checker
warning." (line 946). An answer or a refusal that goes to the caller has no receiving rule, so
a literal in it, such as `created` or `acked`, has no declared type. An emission can carry a
structured value: the reference's own example has
`data: { available_alternatives: remaining_slots }` (line 939).

**What a surface provides.** `provides` is "Available operations with optional when-guards
(parameters are per-action inputs from the party)" (line 1785). An action a surface does not
provide is not one the party can take through it.

**Identity and absence.** "Entities have identity, lifecycle and rules that govern them" (line
275), so a `Lease` has identity already; what it lacks is a field a caller can present. There
is no UUID or opaque id type; the reference offers `String` or a `value` type. A lookup by a
field, `Lease{id: x}`, is null when nothing matches. Uniqueness over the entities that exist is
an expressible invariant. A property that compares the present with the past is not:
"Monotonicity: \"the watermark never decreases.\" This compares current state to prior state."
(line 1419). So "never reused", once an ended lease may be gone, is prose unless the state
keeps a witness.

**Removal and permission.** Removal has a form: "In `ensures` clauses, `not exists` asserts that
an entity has been removed from the system" (line 1184), and the module uses it for a consumed
record. A rule that removed an ended lease would say that the lease is removed, which is more
than ruling 3's "may". A discretion, "may be forgotten", has no construct; the module already
states one removal that no rule makes in a guarantee's prose (`NeverRefusedForCapacity`).

**Black boxes.** "Black box functions are pure (no side effects) and deterministic for the same
inputs within a rule execution." (line 1251). The reference says nothing of two executions.

**What the pinned checker shows.** `just check-specs` and `just analyse-specs` run Allium 3.6.1.
Every excerpt in this record was applied to the module at `e3744d1`, uncommitted, and both
recipes were run on the result; the module was then restored. Deliberate breaks of a draft
showed what the two catch: a syntax error, an annotation with no body, a rule that listens for
a trigger nothing provides or emits, and a `requires` on a field value nothing establishes.
They reported nothing for two rules on one trigger with overlapping guards, a rule that can
never fire, a `.created()` that omits a field, a bare identifier in an emission, a read of a
field that does not exist in an `exposes` block, or a read of a `when`-qualified field with no
`requires` guard. So a green run of an excerpt below shows that it parses and wires its
triggers. It does not show that its guards are disjoint or complete, that its emissions
resolve, or that it meets the reference's line 456; those are by reading. The obligation
counts below are what `allium plan` printed for each draft, given as a comparison of the forms
and nothing more.

### RFC 9562

Read from `https://www.rfc-editor.org/rfc/rfc9562.txt`, sections 4, 5.7, 6.1 to 6.4, 6.7 to 6.13
and 8.

- **Layout (section 5.7).** `unix_ts_ms`: "48-bit big-endian unsigned number of the Unix Epoch
  timestamp in milliseconds as per Section 6.1." Then `ver` (4 bits, `0b0111`), `rand_a` (12
  bits), `var` (2 bits, `0b10`) and `rand_b` (62 bits). The timestamp is "the number of
  milliseconds since midnight 1 Jan 1970 UTC, leap seconds excluded".
- **Ids within one millisecond (sections 5.7 and 6.2).** By default the 74 bits are random:
  "filling the remaining 74 bits, excluding the required version and variant bits, with random
  bits for each new UUIDv7 generated". A counter is optional: "implementations MAY fill the 74
  bits, jointly, with a combination of the following subfields ... to guarantee additional
  monotonicity within a millisecond". With a counter, "Counter rollovers MUST be handled by the
  application to avoid sorting issues", and section 6.1 says a generator "MUST NOT knowingly
  return duplicate values due to a counter rollover".
- **The timestamp's source (section 6.1).** "If other timestamp sources or a custom timestamp
  Epoch are required, UUIDv8 MUST be used." Against that: "Implementations MAY alter the actual
  timestamp." and "This specification makes no requirement or guarantee about how close the
  clock value needs to be to the actual time." The RFC does not say where altering ends and
  another source begins.
- **The counter methods (section 6.2).** A dedicated counter (Method 1) is "incremented for
  every UUID generation". A randomly seeded counter (Method 2) "MUST be incremented in the least
  significant position for each UUID created on a given timestamp tick". The logic the RFC
  offers: "If the current timestamp is equal to the previous timestamp, increment the counter
  according to the desired method." On a rollover, "applications that care about absolute
  monotonicity and sortability should freeze the counter and wait for the timestamp to
  advance", or "implementations MAY increment the timestamp ahead of the actual time and
  reinitialize the counter". Under Method 2 "The increment value MAY be 1 when the number of
  UUIDs generated in a particular period of time is important and guessability is not an
  issue", so the RFC does not require a draw from a random source for every id.
- **A clock that runs back (sections 6.1 and 6.2).** No rule for version 7: "implementations
  need to determine how to handle such cases". Section 6.2, "Monotonic Error Checking":
  "Implementations SHOULD check if the currently generated UUID is greater than the previously
  generated UUID. If this is not the case, then any number of things could have occurred, such
  as clock rollbacks, leap second handling, and counter rollovers. Applications SHOULD embed
  sufficient logic to catch these scenarios and correct the problem to ensure that the next UUID
  generated is greater than the previous, or they should at least report an appropriate error.
  To handle this scenario, the general guidance is that the application MAY reuse the previous
  timestamp and increment the previous counter method."
- **Uniqueness (sections 6.7 to 6.9).** In terms of likelihood for a random id: a CSPRNG gives
  values that "have a low likelihood of collision". No check for a collision is required. A
  sentence that calls version 7 uniqueness probabilistic in so many words was not found, and no
  collision figure is given. Section 6.9 adds a condition on the random source: "Take care to
  ensure the CSPRNG state is properly reseeded upon state changes, such as process forks, to
  ensure proper CSPRNG operation."
- **Restart (section 6.3).** Generator state is optional. Where it is kept: "This stable storage
  MAY be used to record various portions of the UUID generation, which prove useful for batch
  UUID generation purposes and monotonic error checking with UUIDv6 and UUIDv7. These stored
  values include but are not limited to last known timestamp, clock sequence, counters, and
  random data." Without a stable store an implementation "MAY proceed with UUID generation as if
  this were the first UUID created within a batch", which "increases the probability of
  duplicates". No rule about version 7 across a restart was found.
- **Guessing (section 8).** "Implementations SHOULD NOT assume that UUIDs are hard to guess."
  UUIDs "MUST NOT be used as security capabilities".
- **Text form (section 4).** The "hex-and-dash" format: groups of 8, 4, 4, 4 and 12 hexadecimal
  digits joined by hyphens. "the alphabetic characters may be all uppercase, all lowercase, or
  mixed case". No rule makes output lower case, and no form without hyphens is defined.

## The ruled parts, drafted

This excerpt states rulings 1, 2 and 3 for the parts no open point shapes. Applied to the
module at `e3744d1`, uncommitted, under Allium 3.6.1, it passed `just check-specs` and
`just analyse-specs` with no diagnostics and no findings. `allium plan` reports 239 obligations
for it against the module's 238; the new one is `invariant.UniqueLeaseId`.

```diff
+-- id names the lease to its consumer: a batch carries it and every ack,
+-- nack, renew and release presents it. It is a UUIDv7 (RFC 9562), unique
+-- for the deployment's life and never given to a second lease. A lease
+-- may be forgotten once the outcome that ends it is over: the rule that
+-- ends it and the rules that answer its Freed are one outcome, and those
+-- rules read its pocket and its consumer. Outside that outcome every rule
+-- that acts under a lease requires it to be active, so an id that names
+-- no active lease is refused whether or not its lease is still kept.
+-- Decided by the maintainer on 2026-11-24.
 entity Lease {
+    id: String
     pocket: Pocket
     consumer: Consumer
```

```diff
 rule PullWithinLease {
@@
-    ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
+    ensures: Batch(
+        consumer: consumer,
+        lease: lease,
+        pocket: pocket,
+        records: batch,
+        expires_at: now + config.lease_ttl
+    )
 }
 rule PullClaimsFrontPocket {
@@
+    let lease_id = new_lease_id(now)
     ensures: Lease.created(
+        id: lease_id,
         pocket: pocket,
@@
     ensures: Batch(
         consumer: consumer,
-        lease: Lease{pocket: pocket, consumer: consumer, status: active},
+        lease: Lease{id: lease_id},
         pocket: pocket,
-        records: batch
+        records: batch,
+        expires_at: now + config.lease_ttl
     )
 }
 rule AckMarksRecord {
@@
     ensures: record.mark = acked
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 rule AckRepeats {
@@
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 rule NackMarksRecord {
@@
     ensures: record.nacked_at = now
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 rule NackRepeats {
@@
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 rule Renew {
@@
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: Renewed(consumer: consumer, lease: lease, expires_at: now + config.lease_ttl)
 }
```

```diff
+-- Over the leases that are kept. That an id is never given to a second
+-- lease, kept or forgotten, is the LeaseIdsNeverReused guarantee.
+invariant UniqueLeaseId {
+    for a in Leases:
+        for b in Leases:
+            a != b implies a.id != b.id
+}
@@ surface Consuming
         for lease in leases:
+            lease.id
             lease.pocket.key
             lease.expires_at
@@
+    @guarantee LeaseIdsNeverReused
+        -- A lease's id is given to no other lease for the deployment's
+        -- life, whether the first lease is active, ended or forgotten.
```

**When a lease may be forgotten.** The module makes a lease's end one outcome with the rules
that answer its `Freed` (the "Lease end" comment), and those rules read the ended lease's
pocket and, for a dead letter, its consumer. So the drafted comment gives the permission only
after that outcome, as the ruling of 2026-11-20 words it. If open point 2 rules that a release
answers `ended_at` or the fate, that answer is formed inside the same outcome. The comment
says "every rule that acts under a lease", not every rule that names one, so that it stays true
if open point 6 lands rules that answer a refusal for an ended lease (form 6a). Under form 6d
one rule both acts and refuses by branch, and the sentence would need rewording again.

Six things in the excerpt are provisional. Each is shaped by an open point or by a point under
"Points found beside the nine", which its line names:

- **The id's type and source.** `id: String` and the black box `new_lease_id(now)` stand in for
  open point 9, which decides the type, where the module says "UUIDv7" and how it states "never
  reused". The call names one input, `now`. Two leases granted at one `now` must get two ids,
  and the reference makes a black box deterministic only "for the same inputs within a rule
  execution" (line 1251). So the excerpt leaves unsaid what differs between two grants at one
  `now`; each option of open point 9 says it.
- **The names `Renewed` and `Marked`.** The module has no name for a renew's answer or for an
  ack's or a nack's; both are invented here. Ruling 1 fixes that each carries the lease's
  `expires_at`. What else an ack's or a nack's answer carries is open point 3.
- **Every parameter list.** What an answer or a refusal carries is point 3 under "Points found
  beside the nine". `Renewed` and `Marked` carry `lease: lease` as the module's `Batch` does; a
  whole `Lease` now includes its id.
- **How an action names its lease.** The excerpt leaves `Ack(consumer, lease, record_key)`
  binding a `Lease`. With that form the module cannot speak of an id that names no kept lease,
  which rulings 2 and 3 make a case every caller can meet. Open point 6 sets out the other form,
  an id that the rule looks up.
- **The `Batch`'s consumer.** The module's and the double's `Batch` carry the consumer; the
  Rust's and the service's do not. The excerpt leaves the module as it is; whether an answer
  carries the consumer falls under point 3 beside the nine.
- **How the module says "may be forgotten".** The excerpt says it in the comment on
  `entity Lease`. Where the sentence lives is point 7 under "Points found beside the nine".

## The open points

Each is put to the maintainer at step 5 of `tickets/T43-caller-contract.md`. The options are the
ticket's, with any the reading added; none is chosen here. Every excerpt named was applied to
the module at `e3744d1`, uncommitted, on top of the ruled parts, and passed `just check-specs`
and `just analyse-specs` under Allium 3.6.1, in the weak sense set out under "What the pinned
checker shows".

Three things hold for every excerpt below:

- **The names are invented.** `Published`, `Released`, `Marked`, `Renewed`, `NothingAsked`,
  `LimitBelowOne` and the start rule's names are here so that an excerpt can be checked.
- **Every parameter list is provisional.** What an answer or a refusal carries is point 3 under
  "Points found beside the nine".
- **A literal in an emission is a bare identifier.** `created`, `new_key`, `superseded`,
  `stale`, `deferred`, `queued`, `idle`, `acked`, `nacked` and the bound names of open point 8
  sit in emissions no rule receives, so no parameter gives them a declared type. The reference's
  line 946 makes that "a checker warning"; the pinned checker reported none. The follow-up that
  lands an answer has to give each such value a type.

### Open point 1: what a publish answers

The specification and the double: nothing, the double by the ruling of 2026-11-19, which stands
until this point is ruled. The Rust: one of four outcomes. Examples, with pocket `pk` and key
`k`:

| The state before | The publish | The Rust answers | Rule |
| --- | --- | --- | --- |
| no pocket `pk` | `k` at rank 1 | `Created` | `PublishIntoNewPocket` |
| `pk` exists, no `k` | `k` at rank 1 | `NewKey` | `PublishNewKey` |
| `k` queued at rank 3 | rank 4 | `Superseded`; rank 3 is shed at once | `Supersede` |
| `k` held at rank 3, nothing deferred | rank 4 | `Superseded`; nothing is shed | `DeferBehindHeldVersion` |
| `k` held at rank 3, rank 4 deferred | rank 5 | `Superseded`; rank 4 is shed at once | `Supersede` |
| `k` stored at rank 3 | rank 1 | `Stale` | `DropStalePublish` |
| `k` stored at rank 3 | rank 3 | refused, `EqualRank` | none |

[Decision 0020](0020-held-set-until-lease-ends.md) records that the maintainer chose
`superseded` for a deferral. A revive has no outcome of its own (see "What each trigger
answers").

| Option | In the module | What moves |
| --- | --- | --- |
| **1a. Nothing** | no change | The Rust's `PublishOutcome` and the service's `outcome` and `outcomes` fields become the implementation's own, outside the contract, or go. The double and its ported rows stay. |
| **1b. The Rust's four** | each of the five Publish rules gains one `ensures`, as below | The double's `publish` returns an outcome; `fixtures.publish_answers_nothing` and the rows that use it (S021, S043, S045, S071, S072 and S082 among them) assert the outcome instead. The Rust stays, and so does the service's reply on the single `PUT`. What a batch row answers is the sub-question below. |
| **1c. A deferral told apart** | as 1b, with `outcome: deferred` in `DeferBehindHeldVersion` alone | As 1b, and the Rust gains a fifth `PublishOutcome`, the service a fifth `outcome` value on the single `PUT`, and decision 0020's publish table changes. Whether the batch route's rows gain the value too is the sub-question below. A publisher learns that a consumer holds the key. |

The five edits of 1b:

```diff
 rule PublishIntoNewPocket {
@@
     ensures: queue.next_position = record_position + 1
+    ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: created)
 }
 rule PublishNewKey {
@@
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: new_key)
 }
 rule Supersede {
@@
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: superseded)
 }
 rule DeferBehindHeldVersion {
@@
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: superseded)
 }
 rule DropStalePublish {
@@
     )
+    ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: stale)
 }
```

Under 1c the fourth edit reads `outcome: deferred` and the other four are the same. In the
fifth example row a second higher rank meets a version already deferred: `Supersede` fires, so
it answers `superseded` under 1b and under 1c alike, and only the first deferral answers
`deferred`.

**The batch route** is a sub-question under every option. Today the single `PUT` answers 200
with one `outcome`, or 409 `equal_rank`; the batch route answers 200 with one value per row,
and an equal rank there is the row value `equal_rank`, not a refusal of the request. Under 1a
the contract says nothing of either reply. Under 1b or 1c it has to say whether a batch row
answers as a single publish does, which under 1c would give the batch route a sixth row value,
and under every option whether an equal rank is a refusal on both routes. Neither is drafted,
and a ruling for 1b or 1c on the single publish does not by itself answer either.

### Open point 2: what a release answers

The specification and the double: nothing. The Rust: the pocket's fate and the lease as it
ended, whose status carries `ended_at`; the service sends the fate alone. Examples: a lease
holding `a`, acked, and `b`, unsettled, is released, `b` outlasts it, and the answer is
`Queued`; with both acked and nothing deferred the pocket empties and the answer is `Idle`.
Under ruling 3 the release's answer is the last a caller can be sure to see of the ended lease.

| Option | In the module | What moves |
| --- | --- | --- |
| **2a. Nothing** | no change | The Rust's `(PocketFate, Lease)` and the service's `pocket` field become the implementation's own or go. The double stays; its ports of S053 and S055 read the pocket's status from the state. The Rust tests of S053 and S055 assert the returned `PocketFate`, and the wire half of S053 asserts `{"pocket": "queued"}` and `{"pocket": "idle"}`; under 2a those assert something outside the contract, or move to the pocket's status. |
| **2b. The pocket's fate** | `ReleaseRequeuesPocket` gains `ensures: Released(consumer: consumer, lease: lease, pocket: queued)`; `ReleaseIdlesEmptyPocket` the same with `idle` | The double's `release` returns the fate. Its port of S053 asserts today that a release answers nothing (`assertIsNone` on the release, in `double/tests/test_settle.py`); that assertion has to become one on the fate, and the ports of S053 and S055 may read the answer where they read the snapshot. The Rust keeps the fate; the `Lease` beside it becomes the implementation's own or goes. The service stays. |
| **2c. The fate and `ended_at`** | as 2b, with `ended_at: now` | As 2b. The Rust already returns the time, inside the ended `Lease`'s status. The service's reply gains `ended_at`. The double's `release` returns the fate and the time, which its tests read from the kept lease today, and the same `assertIsNone` changes. S053's wire half gains the field. |

The drafted `Released` goes to the consumer that held the lease and carries the lease whole.
That list is provisional like every other.

### Open point 3: whether an ack or a nack tells a first mark from a repeat

Ruling 1 gives both the lease's `expires_at`, and the ruled parts draft it as `Marked` in all
four mark rules. Example: `ack(k)` twice under one lease runs `AckMarksRecord`, then
`AckRepeats`; both succeed, and only the first resets the pocket's `consecutive_expiries`. The
question is whether a consumer that retries after a lost answer needs to know which it was. The
service does not withdraw a command whose reply timed out, so the retry case arises after a 408
as well as after a lost reply.

| Option | In the module | What moves |
| --- | --- | --- |
| **3a. `expires_at` alone** | nothing beyond the ruled parts | The Rust's `SettleOutcome` gives way to the timestamp, or carries it. The service's reply gains `expires_at`; whether its `outcome` field goes, or stays as the service's own outside the contract, is part of the answer, since a reply that keeps it is 3b's on the wire. The double's `ack` and `nack` return the timestamp, so the `None` its port of S084 asserts for both replies (`double/tests/test_ack_nack.py`) becomes the timestamp, as does every other `None` its tests assert of an ack or a nack. S084, "A repeat ack or nack answers like the first", holds but for the later `expires_at`. |
| **3b. `expires_at` and the mark** | each `Marked` gains `mark: acked` or `mark: nacked` | As 3a, but the service keeps `outcome` beside `expires_at` as part of the contract. The mark repeats what the caller asked for. S084 holds as under 3a, and the double's `None` assertions change as under 3a. |
| **3c. `expires_at` and whether this was the first mark** | each `Marked` gains `first: true` in `AckMarksRecord` and `NackMarksRecord` and `first: false` in the two repeat rules | As 3a, and a new field in the Rust, the service and the double. A reply that kept the service's `outcome` would here be 3d's on the wire. S084's title and its reply assertions change in the Rust and in the double: a repeat no longer answers like the first. |
| **3d. All three** (not in the ticket's list) | each `Marked` gains both | As 3b and 3c together. |

3c as checked, on `AckRepeats`:

```allium
    ensures: Marked(
        consumer: consumer,
        lease: lease,
        record_key: record_key,
        expires_at: now + config.lease_ttl,
        first: false
    )
```

### Open point 4: one lease refusal or two

The double refuses with one, `LeaseFenced`, for a lease id that is absent, ended or another
consumer's. The Rust has two: `LeaseNotActive`, for a lease that has ended and one that never
existed alike, and `LeaseNotYours`, for an active lease of another consumer.

What ruling 3 settles and what it leaves:

- **The contract cannot require ended to be told from never issued.** Ruling 3 lets an
  implementation keep nothing of an ended lease, so a refusal for one that differs from the
  other would rest on history an implementation may not have. Requiring a three-way split is
  ruled out. Ruling 3 does not say such history can never exist: under option 9.2a of open
  point 9 every id granted is kept, and an implementation could then tell the two apart. This
  record drafts no third refusal and proposes none.
- **Not active against another consumer's can be.** "Another consumer's" is asked only of an
  active lease. An active lease is never forgotten: the rules read it. So every implementation
  can tell an id that names no active lease from an id that names another consumer's active
  lease. Ruling 3 permits two refusals and does not require them.

Example, with `c1` and `c2` both joined: after `c1` releases lease `L`, `c2` renews `L`. Before
the release the Rust answers `LeaseNotYours`, after it `LeaseNotActive`; the double answers
`LeaseFenced` both times. Until `tickets/T45-drop-joining.md` lands, a `c2` that never joined is
answered `UnknownConsumer` both times.

| Option | What a caller learns | What moves |
| --- | --- | --- |
| **4a. One refusal** | That the id does not name an active lease of this consumer, and nothing more. | The Rust's `LeaseActionError::LeaseNotActive` and `LeaseNotYours` merge. The service's 409 `lease_not_active` and 403 `lease_not_yours` become one status and one code; which status is part of the answer. The catalog rows whose tests assert them change. Among them: `LeaseNotActive` in the Rust tests of S042, S049, S052, S057, S066, S067, S068, S069 and S070, `LeaseNotYours` in those of S042, S049 and S070, and both codes in the wire half of S068. The walk and invariant tests under `crates/libpachinko/tests/queue/` name both refusals too. The double stays, but for the name. |
| **4b. Two refusals** | Which of the two it was. A consumer that sent the wrong consumer id hears so. Any caller also learns that an id it does not own names an active lease. Consumer ids are caller-supplied and unauthenticated, and RFC 9562 section 8 says a UUID is not to be assumed hard to guess. | The double splits `LeaseFenced` in two, with its tests of S052, S068 and S070 among those that assert it. The Rust and the service stay. With two, "not active" is checked first, since "another consumer's" is asked only of an active lease. |

What a caller of a renew meets under each, written by id and as a rule per refusal so that it
can be checked; both of those forms are open point 6's:

```allium
-- 4a
rule RenewFenced {
    when: Renew(consumer, lease_id)
    let lease = Lease{id: lease_id}
    requires: not exists lease or lease.status != active or lease.consumer != consumer
    ensures: LeaseFenced(consumer: consumer, lease_id: lease_id)
}

-- 4b
rule RenewOfLeaseNotActive {
    when: Renew(consumer, lease_id)
    let lease = Lease{id: lease_id}
    requires: not exists lease or lease.status != active
    ensures: LeaseNotActive(consumer: consumer, lease_id: lease_id)
}

rule RenewOfLeaseNotYours {
    when: Renew(consumer, lease_id)
    let lease = Lease{id: lease_id}
    requires: exists lease
    requires: lease.status = active
    requires: lease.consumer != consumer
    ensures: LeaseNotYours(consumer: consumer, lease_id: lease_id)
}
```

The name or names are part of the answer: `LeaseFenced` is the double's, `LeaseNotActive` and
`LeaseNotYours` the Rust's.

### Open point 5: the check order

The order drafted for the intended contract, once `tickets/T45-drop-joining.md` has removed the
consumer and publisher checks. It is today's order in both implementations less those checks,
with the rank bound of `tickets/T48-bound-rank-to-signed-64-bit.md` added, and it keeps what
S070 pins.

| Trigger | The refusals, in the order checked |
| --- | --- |
| the start rule | the config bounds, in the order the module declares them: `ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative` (open point 8 decides whether the first or every broken bound is reported) |
| publish | a rank out of range, drafted first, since T48's Goal asks for it "before any success rule" (its name and its place are point 2 beside the nine); then the equal rank, which can arise only once the pocket and the record are found |
| pull, inside a lease | none |
| pull, with no lease | open point 7's answer, if it is a refusal, before or after "no pocket is queued" as that point's option has it; then, only for a pull that claims, whatever the lease-id source may refuse (open point 9) |
| renew, release | the lease refusal or refusals (open point 4) |
| ack, nack | the lease refusal or refusals, then the record not held, then the mark conflict |
| the lease view | none; a consumer with no lease is shown no lease |

What moves with the order, beyond what each open point lists:

- **The start rule.** The Rust checks its two bounds in the module's order already. The double
  evaluates all five; whether it stops at the first is open point 8.
- **Publish.** The Rust and the service cannot be handed a rank out of range: `Rank` wraps an
  `i64`, and the service decodes the body's `rank` as an `i64` and answers 400 `bad_request`
  for a body it cannot decode. The double takes any integer today, and T48 gives it the check.
- **Pull.** The Rust answers `NoPocketAvailable` before it draws an id, and draws the id before
  it claims. Where open point 7's check sits against those two is part of that point.

Two lines bound the order rather than sit in it:

- **The transport's refusals are not the specification's.** A refusal that depends on a
  request's encoding, size or timing, or on the service's readiness, is the transport's: the
  six codes listed under "Today's refusals". They are not a stage that always comes first (see
  "The order of the checks today"). The specification names a refusal that the queue's state,
  its config or an action's own values decide. A rank out of range is decided by the action's
  values alone, and so is a limit below 1 if option 7d is ruled; under 7e the limit and what is
  queued decide together. None of these is the transport's for that reason. A lease id that
  does not parse is on the transport's side of that line today.
- **A refusal changes nothing, and does not advance `now`.** Every refusal above leaves the
  state as it was. T42's ruling adds that a refusal does not advance `now`. Whether a refusal
  may read the clock at all is `tickets/T42-clock-model.md`'s to state; the Rust's `EqualRank`
  reads it and moves the queue's held time today, and the other refusals do not.

The names put for confirmation with the order: `EqualRank` (the Rust's; the double's is
`EqualRankRefused`), `RecordNotHeld` and `MarkConflict` (the same in both), and the names open
points 4, 7 and 8 and point 2 beside the nine decide.

### Open point 6: how Allium states a named refusal

Allium 3 has no construct for a named rejection or for an order of checks (see "The sources").
Four forms were drafted, with two lease refusals so that an order has something to carry; the
same forms serve one. They were not drafted to the same breadth:

- **6a** was drafted in full: the equal-rank publish and all four lease actions, with one lease
  refusal and with two, binding a `Lease` and by id.
- **6b** was drafted on both surfaces: one guarantee for the publish and one for the lease
  actions.
- **6c** was drafted on `AckMarksRecord` and on the Publish comment alone. The other six lease
  rules would take the same comments; they were not written, so 6c beyond that one rule is
  extrapolation, each rule with its own sibling guards to word.
- **6d** was drafted on Ack alone: the two Ack rules folded into one. No 6d form of Publish,
  Nack, Renew or Release was written or checked, so the 6d draft has no equal-rank refusal.

**6a. A rule per refusal**, each emitting a trigger named for the refusal, with guards that
carry the order:

```allium
rule AckOfLeaseNotYours {
    when: Ack(consumer, lease, record_key)
    requires: lease.status = active
    requires: lease.consumer != consumer
    ensures: LeaseNotYours(consumer: consumer, lease_id: lease.id)
}

rule AckOfRecordNotHeld {
    when: Ack(consumer, lease, record_key)
    requires: lease.status = active
    requires: lease.consumer = consumer
    let record = Record{pocket: lease.pocket, key: record_key}
    requires: not exists record or record.status != held
    ensures: RecordNotHeld(consumer: consumer, lease_id: lease.id, record_key: record_key)
}

rule PublishAtStoredRank {
    when: Publish(publisher, pocket_key, record_key, rank, payload)
    let pocket = Pocket{key: pocket_key}
    requires: exists pocket
    let record = Record{pocket: pocket, key: record_key}
    requires: exists record
    requires: rank = record.rank
    ensures: EqualRank(pocket_key: pocket_key, record_key: record_key, rank: rank)
}
```

**6b. A `@guarantee` on each surface** that names the refusals and their order in prose:

```allium
    @guarantee LeaseActionRefusals
        -- An ack, nack, renew or release no rule accepts is refused and
        -- changes nothing. The refusals are checked in this order and
        -- the first that applies is the one the caller is told.
        -- LeaseNotActive: the lease is not active. LeaseNotYours: the
        -- lease is active and another consumer's. RecordNotHeld, of an
        -- ack or a nack: the lease's pocket holds no record for the key
        -- in its held set. MarkConflict, of an ack or a nack: the
        -- record is held and carries the other mark.
```

**6c. A comment on each `requires`**, with the order as the reading order of the rule:

```allium
rule AckMarksRecord {
    when: Ack(consumer, lease, record_key)
    -- Refused as LeaseNotActive.
    requires: lease.status = active
    -- Refused as LeaseNotYours.
    requires: lease.consumer = consumer
    let pocket = lease.pocket
    let record = Record{pocket: pocket, key: record_key}
    -- Refused as RecordNotHeld, this one and the next.
    requires: exists record
    requires: record.status = held
    -- Refused as MarkConflict when no rule on Ack accepts the mark.
    requires: record.mark = unsettled
```

A `requires` that fails in one rule is a refusal only when no rule on the trigger accepts. An
acked record fails `AckMarksRecord`'s `record.mark = unsettled`, and `AckRepeats` accepts the
ack, so that guard's comment has to say "when no rule on Ack accepts the mark". Every guard a
sibling rule can satisfy needs the same care, and nothing checks it.

**6d. One rule per action with a conditional `ensures`**, refusals first:

```allium
rule Ack {
    when: Ack(consumer, lease, record_key)
    let pocket = lease.pocket
    let record = Record{pocket: pocket, key: record_key}
    let not_active = lease.status != active
    let not_yours = lease.consumer != consumer
    let not_held = not exists record or record.status != held
    let first = exists record and record.status = held and record.mark = unsettled
    let conflict = exists record and record.status = held and record.mark = nacked
    ensures:
        if not_active:
            LeaseNotActive(consumer: consumer, lease_id: lease.id)
        else if not_yours:
            LeaseNotYours(consumer: consumer, lease_id: lease.id)
        else if not_held:
            RecordNotHeld(consumer: consumer, lease_id: lease.id, record_key: record_key)
        else if conflict:
            MarkConflict(consumer: consumer, lease_id: lease.id, record_key: record_key, mark: nacked)
        else if first:
            lease.expires_at = now + config.lease_ttl
            pocket.consecutive_expiries = 0
            record.mark = acked
            Marked(
                consumer: consumer,
                lease: lease,
                record_key: record_key,
                expires_at: now + config.lease_ttl
            )
        else:
            lease.expires_at = now + config.lease_ttl
            Marked(
                consumer: consumer,
                lease: lease,
                record_key: record_key,
                expires_at: now + config.lease_ttl
            )
}
```

As drafted, 6d breaks a rule of the reference. `Record.mark` is declared `when status = held`,
and the `let first` and `let conflict` lines read `record.mark` with no `requires` that narrows
the record to held. The `and` before each read short-circuits, so the read is never evaluated
for a record that is not held, but the reference's line 456 asks for a `requires` guard and
calls its absence an error. The pinned checker did not report it. A 6d form that keeps the
record refusals as branches and also meets line 456 was not drafted, so this record does not
show that one exists. A maintainer who picks 6d therefore picks a form this record has not
shown can be written within the reference, either for a record's mark or for an id that is
looked up, and the follow-up that lands it would have to show that first.

| | 6a. A rule per refusal | 6b. A guarantee | 6c. Comments | 6d. A conditional `ensures` |
| --- | --- | --- | --- | --- |
| Where the name lives | a trigger name a rule emits | prose | prose | a trigger name a rule emits |
| Where the order lives | each rule's guards, which must exclude the earlier refusals | prose | the reading order of a rule, which the reference does not define | the order of the branches |
| New rules for the equal rank and the four lease actions | 9 with one lease refusal, 13 with two | none | none | none; the seven rules on Ack, Nack, Renew and Release would fold into four, of which the Ack fold alone was drafted |
| Obligations `allium plan` reports, against 239 for the ruled parts | 271 with one lease refusal, 283 with two | 239; a guarantee has no checker id and is tagged by name | 239 | 228 for the Ack fold alone: 12 fewer and 1 more, with no obligation for a branch |
| Is a refusal still "rejected" in the reference's sense | no: it is a rule that fires and answers | yes | yes | no |
| What keeps it true | the guards, by reading; the checker does not report an overlap | nothing checks the prose | nothing checks the comments | the branches; as drafted it breaks the reference's line 456, and the checker did not report it |
| A refusal changes nothing and reads no clock | each refusal rule ensures an emission alone and names no `now` | no rule fires, so nothing is changed or read; the prose says so | no rule fires; a comment says so | a refusal branch ensures an emission alone; the rule names `now` in its other branches, and the reference does not say whether a rule that takes a branch without `now` has read it |
| The Rust and the service | their error enums and codes stay as their shape for a refusal; the names move to the ruled ones | as 6a | as 6a | as 6a |
| The double | its rule tables gain a rule per refusal, and a refusal stops being "the answer to a trigger no rule accepts" (`refusals.py`); the functions that pick a refusal once no guard holds give way to guards | its tables stay; the names and the order it already has are checked against the prose by tests | as 6b | its tables for the four lease actions fold from seven rules to four, each with branches |
| The catalog | new obligations for each refusal rule, a `rule-success` and its `rule-failure` ids, beside the `rule-failure` ids the rows tag today (S070 tags `rule-failure.AckMarksRecord.2`) | the rows stay; a guarantee is tagged by name | the rows stay | the `rule-failure` ids of the folded rules go, and with them the tags of the rows that pin a refusal (S042, S070 and S085 among them); `allium plan` gives a branch no id |

**How an action names its lease** is decided with this point. Today the lease actions bind a
`Lease`, and the `Consuming` surface provides them inside `for lease in leases:`, where
`leases` is the facing consumer's active leases. So with the entity-bound form, which is
today's module and the 6a and 6d excerpts above, the surface provides an ack, nack, renew or
release only for the consumer's own active lease. A refusal for another consumer's lease, for an
ended lease or for an id never issued then answers an action the surface does not provide.
Such a rule can be written and passes the checker; it cannot be reached through the surface as
written. The same holds for the prose forms: 6b and 6c would name refusals of actions the
surface does not offer.

To state a refusal for any id a caller presents, the trigger carries the id, the rule looks it
up, and the surface provides the action outside the loop:

```allium
rule Renew {
    when: Renew(consumer, lease_id)
    let lease = Lease{id: lease_id}
    requires: exists lease
    requires: lease.status = active
    requires: lease.consumer = consumer
```

```diff
     provides:
         ConsumerJoins(consumer_id)
         Pull(consumer, limit)
-        for lease in leases:
-            Ack(consumer, lease, record_key)
-            Nack(consumer, lease, record_key)
-            Renew(consumer, lease)
-            Release(consumer, lease)
+        Ack(consumer, lease_id, record_key)
+        Nack(consumer, lease_id, record_key)
+        Renew(consumer, lease_id)
+        Release(consumer, lease_id)
```

With the lookup, 6a's first lease rule reads
`requires: not exists lease or lease.status != active`, as open point 4's excerpts show. The
lookup adds 7 obligations to the ruled parts (246), and 6a on top of it comes to 282 with one
lease refusal and 298 with two. A 6d rule moved to the lookup as it stands would read
`lease.pocket` before it tests the lookup, and "accessing fields on a null binding is an
error" (line 1023); that form was not drafted. Without the lookup, a refusal for a forgotten or
never-issued id can be stated in prose alone, of an action the surface does not provide.

**The lookup's null case rests on reading order.** Once the surface provides the actions for
any id, a rule meets an id that names no kept lease. Each by-id rule tests `exists lease` in a
`requires` placed before any `requires` or `let` that reads the lease. The reference makes a
field read on a null binding an error and defines no order between the clauses of one rule:
`test-generation.md` line 132 says it "does not formally define rule atomicity or evaluation
order". So that a missing lease stops at `requires: exists lease`, before `lease.status` or
`lease.pocket` is read, rests on the clauses being read top to bottom, which the reference
does not promise. The excerpts that rely on it are the `Renew` rule above and
`RenewOfLeaseNotYours` under open point 4, and with them every success rule and every
not-yours, record-not-held and mark-conflict rule of the by-id drafts. The rules whose guard is
one expression, `not exists lease or lease.status != active`, rest on the short-circuit the
reference does define (line 1116).

### Open point 7: what a pull with `limit <= 0` and no lease answers

Today, with a pocket queued, it claims the front pocket and answers an empty batch; S031 and
S032 both start with a queued pocket. Under the no-claim ruling it claims nothing, by
`requires: limit >= 1` on `PullClaimsFrontPocket`, which
`tickets/T46-no-claim-without-records.md` adds. The excerpts below sit on that guard.

The neighbouring case goes with it: no lease, no pocket queued and `limit <= 0` answers
`NoPocketAvailable` today.

| Option | A pocket is queued | No pocket is queued |
| --- | --- | --- |
| **7a. `NoPocketAvailable`** | `NoPocketAvailable`, which is false of the queue | `NoPocketAvailable` |
| **7b. A new outcome, whatever is queued** | the new outcome | the new outcome |
| **7c. A new outcome only when a pocket is queued** | the new outcome | `NoPocketAvailable`, as today |
| **7d. A named refusal, whatever is queued** | refused | refused |
| **7e. A named refusal only when a pocket is queued** | refused | `NoPocketAvailable`, as today |

Under 7c and 7e the same call is answered differently by what is queued.

7a, one rule changed:

```allium
rule PullFindsNoPocket {
    when: Pull(consumer, limit)
    requires: not exists Lease{consumer: consumer, status: active}
    let free = Pockets where status = queued
    requires: free.count = 0 or limit < 1
    ensures: NoPocketAvailable(consumer: consumer)
}
```

7b, one rule changed and one added:

```allium
rule PullFindsNoPocket {
    when: Pull(consumer, limit)
    requires: not exists Lease{consumer: consumer, status: active}
    requires: limit >= 1
    let free = Pockets where status = queued
    requires: free.count = 0
    ensures: NoPocketAvailable(consumer: consumer)
}

rule PullAsksForNothing {
    when: Pull(consumer, limit)
    requires: not exists Lease{consumer: consumer, status: active}
    requires: limit < 1
    ensures: NothingAsked(consumer: consumer)
}
```

7c, `PullFindsNoPocket` as it is today and one rule added:

```allium
rule PullAsksForNothing {
    when: Pull(consumer, limit)
    requires: not exists Lease{consumer: consumer, status: active}
    requires: limit < 1
    let free = Pockets where status = queued
    requires: free.count > 0
    ensures: NothingAsked(consumer: consumer)
}
```

7d and 7e take the form open point 6 decides. As a rule per refusal (6a) they are 7b's and
7c's rules with a refusal's name, checked as `PullWithLimitBelowOne` emitting
`LimitBelowOne(consumer: consumer)`. Under 6b or 6c no rule covers the pull and prose names the
refusal; for 7d that is 7b's `PullFindsNoPocket` and this guarantee:

```allium
    @guarantee PullRefusals
        -- A pull with a limit below 1 by a consumer with no active lease
        -- is refused as LimitBelowOne and changes nothing, whatever is
        -- queued.
```

For 7e it is `PullFindsNoPocket` as it is today and this guarantee:

```allium
    @guarantee PullRefusals
        -- A pull with a limit below 1 by a consumer with no active lease
        -- is refused as LimitBelowOne and changes nothing when a pocket
        -- is queued. With no pocket queued it is answered
        -- NoPocketAvailable.
```

Under either prose form the double's Pull table has to change with it. When no Pull rule's
guard holds, the table answers `PullRefused` today (`pull.py`), and that answer is documented
as unreachable. With a prose form this pull is exactly a pull no rule covers, so the double as
built would answer `PullRefused` where the guarantee promises `LimitBelowOne`. The fallback has
to answer the named refusal for this case. `tickets/T46-no-claim-without-records.md` carries
the same point: the claim that a Pull rule always holds stops being true.

**The `OldestFirst` guarantee needs rewording under every option**, not only under a refusal.
It says a limit that is not positive "yields an empty batch, not an error". Once the pull
claims nothing, a consumer with no lease gets no batch under any of the five. With a pocket
queued, 7a answers `NoPocketAvailable`, 7b and 7c another outcome, 7d and 7e a refusal. With
no pocket queued, 7a, 7c and 7e answer `NoPocketAvailable`, 7b the other outcome and 7d the
refusal. Inside a lease the sentence stays true under every option. The new wording is T46's
to write.

[The HTTP API](../reference/http-api.md) tells a client that lost a batch to pull with
`{"limit": 0}` to get its lease id back. That pull is inside a lease and is untouched. A client
with no lease that sends the same probe is the case this point answers.

| Option | The Rust | The service | The double | The catalog |
| --- | --- | --- | --- | --- |
| **7a** | no new variant: the claim is skipped and `PullOutcome::NoPocketAvailable` is answered | no new value: `{"outcome": "no_pocket"}` | no new class: `NoPocketAvailable` | S031 and S032 assert no claim and `NoPocketAvailable` |
| **7b** | a new `PullOutcome` variant, answered whatever is queued | a new `outcome` value in a 200 | a new answer class | S031 and S032 assert no claim and the new outcome; a row pins the same answer with nothing queued |
| **7c** | the same variant, answered only when a pocket is queued; with none queued, `NoPocketAvailable` as today | the same value; with none queued, `{"outcome": "no_pocket"}` as today | the same class; with none queued, `NoPocketAvailable` | S031 and S032 as under 7b; a row pins `NoPocketAvailable` with nothing queued |
| **7d** | a new `PullError` variant, whatever is queued | a status and an error code | a new refusal class; under a prose form the Pull table's fallback answers it | S031 and S032 assert no claim and the refusal; a row pins the refusal with nothing queued |
| **7e** | the same variant, only when a pocket is queued; with none queued, `NoPocketAvailable` as today | the same status and code; with none queued, `{"outcome": "no_pocket"}` as today | the same class; with none queued, `NoPocketAvailable` | S031 and S032 as under 7d; a row pins `NoPocketAvailable` with nothing queued |

`tickets/T46-no-claim-without-records.md` asks two more things of this record, at its step 1,
and both are part of this open point:

- **Where the check sits** "among the others a pull meets, the unknown-consumer check included
  if joining still exists". In the excerpts the check is asked only of a consumer with no
  active lease, before any id is drawn. Under 7b and 7d it comes before "no pocket is queued";
  under 7c and 7e after. Its place against the unknown-consumer check is not drafted: today a
  pull by a consumer that never joined is `UnknownConsumer` before any Pull rule is asked, and
  `tickets/T45-drop-joining.md` removes that check. Which refusal such a pull meets first
  matters only if T46 lands before T45, and is then T46's to put.
- **The wire form:** "the HTTP status and the error code or `outcome` value". 7a needs none: it
  is today's `{"outcome": "no_pocket"}`. For 7b and 7c the `outcome` value, and for 7d and 7e
  the status and the code, are not drafted.

### Open point 8: the name of the start rule's refusal

Today the double raises `ConfigRefused` when a `Config` is made, naming every config invariant
the config breaks. The Rust's `ConfigError` has one variant for each of two bounds and reports
the first; its types cannot hold a negative TTL or a negative count. The service has two
paths: a flag that does not parse, a negative TTL or count among them, is `ServeError::Usage`,
and a zero count reaches the library's check and is `ServeError::Config`.

The ticket asks two things: one name or one per bound, and whether the refusal reports every
broken bound or the first. An example with more than one bound broken, from
`double/tests/test_config.py`: `max_pull_batch = 0`, `lease_ttl = -1` and
`max_consecutive_expiries = 0`. The double names `ExpiryLimitPositive`, `PullBatchPositive` and
`LeaseTtlNonNegative`, in that order. The Rust cannot build that config; with the two counts at
zero alone its check returns `MaxConsecutiveExpiriesZero` and never reaches the second.

| Option | What a caller is told, for the example | In the module |
| --- | --- | --- |
| **8a. One name, every broken bound** | one refusal that lists all three, in the module's order | one name whose emission carries the list |
| **8b. One name, the first broken bound** | one refusal that names `ExpiryLimitPositive` | one name whose emission carries one bound; the order is guards or prose |
| **8c. A name per bound, the first broken bound** | the first broken bound's own refusal | five names; under 6a, five rules whose guards each require the earlier bounds to hold |
| **8d. A name per bound, every broken bound** | all three names in one answer | five names, in one of two shapes. As five rules that each fire on their own bound, drafted below, the rules overlap on one trigger, which the reference calls "a spec ambiguity" (line 745). As one emission that carries the names it is 8a's excerpt, and differs from 8a only in whether each bound's name is a refusal of the contract or a value inside one |

The excerpts sit on a start rule written only to carry them. The rule's shape, its trigger and
who starts a deployment are `tickets/T47-start-rule-and-config-bounds.md`'s. That the rule
creates the queue is ruled: T47 records that "the rule creates the Queue". The scaffold's
`Started(operator: operator)` stands in for that creation and is not a draft of it:

```allium
rule StartDeployment {
    when: Start(operator)
    requires: config.max_consecutive_expiries >= 1
    requires: config.max_pull_batch >= 1
    requires: config.lease_ttl >= 0.seconds
    requires: config.superseded_ttl >= 0.seconds
    requires: config.dead_letter_ttl >= 0.seconds
    ensures: Started(operator: operator)
}
```

8a, with `broken_bounds(config)` a black box over the config's five values: the names of the
config invariants they break, in the order the module declares them. The excerpt does not
define it further; a list of names has no other checked form here:

```allium
rule StartOutsideBounds {
    when: Start(operator)
    requires:
        not (config.max_consecutive_expiries >= 1
             and config.max_pull_batch >= 1
             and config.lease_ttl >= 0.seconds
             and config.superseded_ttl >= 0.seconds
             and config.dead_letter_ttl >= 0.seconds)
    ensures: ConfigRefused(operator: operator, broken: broken_bounds(config))
}
```

8b, the first two of five rules:

```allium
rule StartRefusedForMaxConsecutiveExpiriesBelowOne {
    when: Start(operator)
    requires: not (config.max_consecutive_expiries >= 1)
    ensures: ConfigRefused(operator: operator, bound: expiry_limit_positive)
}

rule StartRefusedForMaxPullBatchBelowOne {
    when: Start(operator)
    requires: config.max_consecutive_expiries >= 1
    requires: not (config.max_pull_batch >= 1)
    ensures: ConfigRefused(operator: operator, bound: pull_batch_positive)
}
```

8c, the first two of five rules:

```allium
rule StartWithMaxConsecutiveExpiriesBelowOne {
    when: Start(operator)
    requires: not (config.max_consecutive_expiries >= 1)
    ensures: MaxConsecutiveExpiriesBelowOne(operator: operator)
}

rule StartWithMaxPullBatchBelowOne {
    when: Start(operator)
    requires: config.max_consecutive_expiries >= 1
    requires: not (config.max_pull_batch >= 1)
    ensures: MaxPullBatchBelowOne(operator: operator)
}
```

8d as rules, the first two of five. They are 8c's rules without the guards that require the
earlier bounds to hold, so a config that breaks both bounds matches both rules. The pinned
checker reported nothing for the overlap:

```allium
rule StartWithMaxConsecutiveExpiriesBelowOne {
    when: Start(operator)
    requires: not (config.max_consecutive_expiries >= 1)
    ensures: MaxConsecutiveExpiriesBelowOne(operator: operator)
}

rule StartWithMaxPullBatchBelowOne {
    when: Start(operator)
    requires: not (config.max_pull_batch >= 1)
    ensures: MaxPullBatchBelowOne(operator: operator)
}
```

8d as one emission has no excerpt of its own: it is 8a's rule, with the list's elements read as
refusal names.

**These excerpts check the shape of the guards and nothing more.** The scaffold keeps the
module's `given { queue: Queue }` and its five config invariants. The invariants exclude every
config outside the bounds, so no state the module admits has a broken bound, and no refusal
rule on the scaffold can fire from a valid state. The queue also exists before `Start`, where
the ruling has the rule create it. So the excerpts show that each option parses and how its
guards divide the configs, if configs outside the bounds are admitted. The rule's shape, the lifecycle of the queue and the fate of `given`
and of the five invariants are T47's to settle at its own stop. Against 239 for the ruled
parts, `allium plan` reports 248 for the scaffold alone, 250 with 8a's rule, 268 with 8b's
five rules or with 8c's, and 258 with 8d's five overlapping rules.

| Option | The Rust and the service | The double | The catalog |
| --- | --- | --- | --- |
| **8a** | `ConfigError`'s two variants become one that carries the broken bounds, or stay as the names it lists; the check reports both zero counts where it reports the first today | `ConfigRefused` stays | S003 and S004 each assert a list of one; a row for several broken bounds, which the double tests today, asserts them all |
| **8b** | one variant that carries one bound, or the two as they are; the check stays first-only | `ConfigRefused` reports one bound | S003 and S004 assert one bound; the double's test of several broken bounds asserts the first alone |
| **8c** | the two variants stay, under the ruled names | `ConfigRefused` splits into a refusal per bound and reports the first | as 8b, with a name per bound |
| **8d** | the two variants stay as names and the check reports both zero counts | `ConfigRefused` lists refusal names where it lists invariant names today | as 8a, with a name per bound |

The catalog column leaves S005 out on purpose. S005 is a `compile_fail` doctest in the Rust
and a run-time test in the double; whether it gains a run-time assertion of a name or a list
in the Rust depends on T47's answer below, and until then it stays as it is. The double's port
of S005 moves with S003 and S004.

Under every option two things stay with T47, which lists them among the points it puts to the
maintainer. Whether the Rust's compile-time exclusion of a negative TTL satisfies a rule that
refuses at run time (S005), and so whether the Rust gains anything for the three TTL bounds.
And where the refusal has to be observable under its name: the service's flags only, or the
library too. Today a negative TTL flag is a usage error and never reaches the config refusal.

### Open point 9: where the UUIDv7's timestamp and random bits come from

A UUIDv7 carries a 48-bit millisecond timestamp and 74 other bits (see "The sources"), so an id
draws on the clock and, by the RFC's default fill, on randomness. `AGENTS.md` names randomness
among the effects the library reaches only through its own traits, and says a new kind of
effect needs a decision record first.

**The seam.**

| Option | The library | The service | The fake and the double |
| --- | --- | --- | --- |
| **9.1a. The id stays behind `LeaseIds`, which is handed the rule's `now`** | `fn next(&self, now: Timestamp)`; no new kind of effect in the library | its source builds the id; what it draws from the random source, and how often, follows from the "never reused" option below | the counting fake builds an id from `now` and a count; the double's `next_id` takes `now` |
| **9.1b. The library builds the id from `now` and a new randomness trait** | a new trait for random bits with a fake beside it; `LeaseIds` goes or becomes the library's own | supplies the operating system's random source | a fake random source; the double takes one too |

9.1b adds a new kind of effect. This record can be the decision record `AGENTS.md` asks for only
if the maintainer rules for 9.1b. Under 9.1a the library goes on accepting any `LeaseIds`
implementation, so whatever check it keeps on a drawn id is what stands between a faulty source
and the registry.

Both rows hand the generator the rule's `now`. That rests on point 1 under "Points found beside
the nine" being answered yes. If the answer is that the queue's `now` is not a UUIDv7
timestamp, both rows would need a time other than the rule's `now`, and where it comes from is
not drafted in this record.

**The timestamp.** The ticket asks that it "should come from the specified `now`, the time the
rule that grants the lease reads, not a second clock read". Whether an id stamped that way is a
UUIDv7 is point 1 under "Points found beside the nine". If it is ruled otherwise, the bullets
below do not hold and the timestamp's source is not drafted here. If it is ruled so:

- The timestamp is the claim's `now`, the same value as `granted_at`. A UUIDv7 needs it as a
  count of milliseconds since the Unix epoch that fits 48 bits.
- The claim has its `now` before it builds its id. That is the reverse of today's order, where
  the id is drawn (`queue/pull.rs` line 99) before `now` is read (line 108).
- A refused claim must not advance the queue's time. T42's ruling is that "A refusal does not
  advance it". The Rust's `now()` moves the queue's held latest time whenever it is called
  (`queue.rs`), so a claim that called it and was then refused for its id would advance time,
  as a refused equal-rank publish does today.
- `tickets/T42-clock-model.md` decides what `now` is. Its ruling so far is that `now` never
  decreases and may repeat, and that "No rule depends on a resolution, and milliseconds is each
  implementation's choice". So two leases granted at one `now` share a timestamp, and two
  different values of `now` can share one encoded millisecond where an implementation's `now`
  is finer than a millisecond.

**"Never reused", and what becomes of `StillActive` and `Exhausted`.** Ruling 2 says the id is
"unique for the deployment's life, never reused". The ticket notes: "With random bits,
uniqueness is a matter of probability unless something checks or counts." So two options meet
the ruling as it is worded, a check and a count. Example for each: two claims at one `now`,
then a release of the first lease, which the implementation forgets, then a restart.

| Option | Two claims at one `now` | After the first lease is forgotten | Across a restart, once a log exists | `StillActive` and `Exhausted` |
| --- | --- | --- | --- | --- |
| **9.2a. A check: random bits, checked against every id granted** | the same timestamp and two draws of the other 74 bits; a draw that repeats any id granted is caught | the record of ids granted is kept when the lease is forgotten; it grows for the deployment's life | the record is restored, and each id is made durable in it before the id is exposed | the check takes the place of `StillActive` and covers ended leases too. A caught repeat is drawn again or refused. The generator can fail: the random source, or the record |
| **9.2b. A count: ids only rise** | the second id is above the first: the same timestamp and a counter one step on in the other bits (RFC 9562 section 6.2) | nothing but the last id granted is kept; a new id is above it, so it repeats none | the last id granted is restored, having been made durable before the id was exposed | `StillActive` cannot be reached by a source that meets the rule; a source that breaks it is stopped only by a check the library keeps. `Exhausted` has three forms: the counter rolls over, the timestamp passes 48 bits, or the clock is behind the restored mark |

9.2a in the module, checked on top of the ruled parts:

```diff
 entity Queue {
     next_position: Integer
+    -- Every lease id granted in the deployment's life, kept when its
+    -- lease is forgotten. An id is here by its value: where the wire
+    -- accepts more than one spelling of an id, one spelling stands for it.
+    granted_lease_ids: Set<String>
 }
@@ rule PullClaimsFrontPocket
     let lease_id = new_lease_id(now)
+    -- The id has been given to no lease before.
+    requires: lease_id not in queue.granted_lease_ids
     ensures: Lease.created(
@@
+    ensures: queue.granted_lease_ids = queue.granted_lease_ids + {lease_id}
     ensures: pocket.status = leased
@@
+invariant LeaseIdsWereGranted {
+    for l in Leases:
+        l.id in queue.granted_lease_ids
+}
```

9.2b in the module, checked on top of the ruled parts with the id typed `Integer`:

```diff
 entity Queue {
     next_position: Integer
+    -- The id of the lease granted last, read as a 128-bit number; every
+    -- id granted is above it.
+    last_lease_id: Integer
 }
@@ entity Lease
-    id: String
+    id: Integer
@@ rule PullClaimsFrontPocket
-    let lease_id = new_lease_id(now)
+    let lease_id = new_lease_id(now, queue.last_lease_id)
+    -- Restates new_lease_id: the id it gives is above every id given.
+    requires: lease_id > queue.last_lease_id
     ensures: Lease.created(
@@
+    ensures: queue.last_lease_id = lease_id
     ensures: pocket.status = leased
@@
+invariant LeaseIdsBelowLast {
+    for l in Leases:
+        l.id <= queue.last_lease_id
+}
```

In both, the invariant alone does not state that a forgotten lease's id is never given again:
it speaks only of the leases that are kept. The transition states it: the `requires` on the new
id and the `ensures` that records it. Each adds 2 obligations to the ruled parts (241): the
invariant, and a failure case of `PullClaimsFrontPocket` for the new `requires`. Under both, a
claim whose id fails the `requires` is "rejected" in the reference's sense, so a named refusal
of a claim joins open points 5 and 6 unless the implementation draws again or waits.

Three things both drafts leave to be stated:

- **The first state.** Neither excerpt gives its new field a first value: the module's queue is
  given, not created. A queue whose `granted_lease_ids` already holds ids, or whose
  `last_lease_id` is already the largest number, meets the invariant and then refuses or
  cannot grant. The start of a deployment, which is T47's rule, has to give
  `granted_lease_ids` as empty under 9.2a and `last_lease_id` a floor below every id under
  9.2b. Recovery sets the same field from what was made durable.
- **Values, not spellings (9.2a).** The record of ids granted holds each id by its value. Under
  text form 9.3b two spellings name one id, so a set of spellings as they were sent would let
  one id in twice. The excerpt's comment says so; typing the id as a `value` is the other way
  to say it.
- **What a claim does when its id cannot be made.** None of the forms of `Exhausted` above is
  today's: today a lease-id failure stops the queue's owner. Whether such a claim waits, is
  refused under a name, or stops the deployment is part of the answer under 9.2a and 9.2b.

Two boundaries 9.2b has to state:

- **Within one encoded millisecond the counter continues.** The counter restarts when the
  encoded millisecond moves, not when `now` moves, since two values of `now` can encode to one
  millisecond. The logic of RFC 9562 section 6.2 is "If the current timestamp is equal to the
  previous timestamp, increment the counter according to the desired method." A counter that
  rolls over within one millisecond is `Exhausted`'s first form, and the RFC's guidance is to
  wait for the timestamp or to step it ahead of the actual time. Stepping it ahead puts the
  id's timestamp ahead of `granted_at`. The counter then continues from the stored id and not
  from the clock. In the logic the RFC offers, the counter is re-initialised "If the current
  timestamp is greater than the previous timestamp", and the previous timestamp is the one in
  the last id, so a generator that restarted its counter when the clock reached the
  stepped-ahead millisecond could give an id at or below the last.
- **Recovery restores a mark made durable before the id was exposed.** If the clock after a
  restart is behind that mark's timestamp, an id built from the grant's `now` would be below
  the mark. Then the claim waits, or is refused, or the generator reuses the mark's timestamp
  and steps its counter, which RFC 9562 section 6.2 allows ("the application MAY reuse the
  previous timestamp and increment the previous counter method") and which also parts the
  id's timestamp from `granted_at`.

**Random bits with nothing kept is not put as a third option.** It is the RFC's default fill:
74 random bits for each id, no record and no counter. It does not meet "never reused" as
ruling 2 words it. A claim can draw the id of a lease that was released and forgotten; a check
against the active leases, today's `StillActive`, does not see it; and if the new lease is the
same consumer's, a late ack for the old lease lands on the new one. Uniqueness is then a
likelihood, within a run and across a restart. A draft may not assume a ruling says less than
it does, so this record does not offer it beside 9.2a and 9.2b, and it does not rule it out
either: it would become available only if the maintainer restates ruling 2 as a likelihood,
which is the question of point 6 under "Points found beside the nine". Its facts, for that
question:

- Two claims at one `now` share a timestamp and differ in their 74 random bits, by likelihood.
- Nothing records a forgotten id, and nothing is restored after a restart. The likelihood
  rests on the random source being seeded afresh (RFC 9562 section 6.9).
- `StillActive` could stay as a check of active ids and would be the only check there is.
  `Exhausted` has no counterpart in a random draw. What is new is a random source that fails
  at a claim.
- In the module "never reused" would stay the prose guarantee drafted under the ruled parts,
  with no state behind it.

**Restart.** The requirement a future write-ahead log inherits is stated whichever is ruled: a
deployment that restarts gives no lease an id that an earlier lease of the deployment had.
Under 9.2a recovery restores every id granted. Under 9.2b recovery restores the last id. RFC
9562 section 6.3 names stable storage for "monotonic error checking with UUIDv6 and UUIDv7"
and requires none.

**The text form.**

| Option | On the wire | What moves |
| --- | --- | --- |
| **9.3a. Hex-and-dash, lower case only** | `017f22e2-79b0-7cc3-98c4-dc0c0c07398f`: 36 characters, the RFC's form. The service sends lower case and the routes refuse upper or mixed case with 400, as they refuse it today | every client's lease paths; `LeaseId`'s `Display` and parse and `ParseLeaseIdError::NotThirtyTwoHexDigits`; [the HTTP API](../reference/http-api.md); [decision 0019](0019-service-runtime-tokio-and-http.md)'s "Lease ids" paragraph |
| **9.3b. Hex-and-dash, either case accepted** | the same form. The service sends lower case and the routes accept any case, which RFC 9562 section 4 allows: "the alphabetic characters may be all uppercase, all lowercase, or mixed case" | as 9.3a, and two spellings of one id name one lease, so the parse folds case before the lookup |
| **9.3c. 32 lower-case hexadecimal digits, as today** | `017f22e279b07cc398c4dc0c0c07398f`; RFC 9562 defines no such form | nothing on the wire; the id is a UUIDv7 in its bits and not in its text; decision 0019's sentence on the form stands |

**In the specification.** The id's type is `String`, as `Publisher.id` and `Consumer.id` are, or
a `value` type, or under 9.2b a number that can be compared. The `value` form, checked on top
of the ruled parts, adds 2 obligations (241):

```diff
+-- A lease's id in its text form, a UUIDv7 (RFC 9562).
+value LeaseId {
+    text: String
+}
@@ entity Lease
-    id: String
+    id: LeaseId
     pocket: Pocket
```

The module says "UUIDv7" in the comment on `entity Lease` and, where the id is made, in the
comment that defines the black box.

**The catalog.** Under every option the rows that send or read a lease id on the wire move with
9.3a or 9.3b and stay under 9.3c. The Rust tests of a source with no id left and of an id that
is still active (`crates/libpachinko/tests/queue/pull.rs`) are rewritten to whatever the ruled
option leaves of `Exhausted` and `StillActive`. Under 9.2a and 9.2b a new row pins what a claim
does when its id cannot be made.

## Points found beside the nine

Each is outside the nine open points, so each is put to the maintainer as its own question and
none is resolved here.

1. **Is the queue's `now` a UUIDv7 timestamp?** RFC 9562 section 6.1 says "If other timestamp
   sources or a custom timestamp Epoch are required, UUIDv8 MUST be used", and also that
   "Implementations MAY alter the actual timestamp". The ruling is that the id is a UUIDv7 and
   the ticket asks that its timestamp be the specified `now`. That `now` is the wall clock held
   from running back (decision 0019), and in a test it is whatever a fake clock says. Whether
   that is an altered Unix timestamp, so the id is a UUIDv7, or another source, so the RFC would
   call it a UUIDv8, is the maintainer's reading to make. It bears on ruling 2.
2. **The refusal of a rank out of range.** The ruling of 2026-12-05, as
   `tickets/T48-bound-rank-to-signed-64-bit.md` records it, bounds a rank to a signed 64-bit
   integer and makes that ticket wait on this record "for the name, check order and HTTP mapping
   of the refusal of an out-of-range rank". The ruling's bullets speak of "the specification's
   bound" and of "the refusal of an out-of-range rank", so a bound in the specification and a
   refusal of a rank outside it are settled. T48's own text adds more, in its Goal and its step
   2 and not in the dated bullets: the specification is to name and order the refusal "per
   T43", and an invalid rank is to be "refused before any success rule", with state and clock
   unchanged. Three things are left to this record and none is ruled:
   - **The name.** None exists in either implementation: the Rust's `Rank` cannot hold such a
     rank and the double takes any integer.
   - **The place in the order.** Open point 5 drafts it first among a publish's refusals, as
     T48's Goal reads. While joining still exists there is one more question, which T48's Files
     touched raises: whether it comes before or after the unknown-publisher check.
   - **The HTTP mapping.** Today a rank the decoder cannot read as an `i64` is a 400
     `bad_request` before anything reaches the queue; T48's Context lists `2^63`, `-2^63 - 1`,
     `1.5` and `1e3` as answered so. T48's Non-goals let the response change only "if T43's
     refusal contract distinguishes it from `400 bad_request`". Whether it does is the
     question.
3. **What an answer or a refusal carries.** Naming an answer or a refusal leaves open whether
   the contract also fixes what it tells the caller: the lease id, the record key, the mark that
   stands, the rank, the consumer. The two implementations differ today, and every parameter
   list drafted in this record is provisional for that reason. One case needs its own answer:
   a refusal that goes to a caller who does not own the lease, such as `LeaseNotYours`. The
   excerpts give it the id the caller sent and nothing of the lease.
4. **A refused publish and the clock.** The Rust reads the clock before it decides `EqualRank`,
   and that read moves the queue's held time; the double reads none. T42's ruling is that a
   refusal does not advance `now`, so the Rust's behaviour is for the ticket that lands that
   ruling. `tickets/T42-clock-model.md` owns whether a refusal may read the clock at all; the
   order drafted under open point 5 does not depend on it.
5. **The lease's id in other answers.** The Rust's release returns the ended `Lease` and its
   tick report lists lapsed leases, each with its id. Ruling 2 names the `Batch` and the lease
   view. What a tick reports is T42's.
6. **Is "never reused" to be restated as a likelihood?** Ruling 2 says the id is "unique for
   the deployment's life, never reused", and that it is a UUIDv7. RFC 9562 fills a UUIDv7's 74
   bits with random bits by default and speaks of "a low likelihood of collision" (section
   6.9); it requires no check. The ticket notes that with random bits "uniqueness is a matter
   of probability unless something checks or counts". As worded, ruling 2 is met by a check or
   a count, options 9.2a and 9.2b of open point 9. Random bits with nothing kept does not meet
   it: under ruling 3 an implementation may hold nothing of an ended lease, so a check against
   the active leases cannot catch a repeat of a forgotten id, and a repeated id that reached
   the same consumer's next lease would let a late ack for the old lease land on the new one.
   This record takes ruling 2 as worded and drafts nothing on another reading. The question
   is the maintainer's alone: does ruling 2 stand as worded, or is it restated as a
   likelihood, which is the only way random bits with nothing kept would be admitted? It bears
   on ruling 2 and on what a write-ahead log has to keep.
7. **Where the module says "may be forgotten".** Ruling 3 says the specification "is to say
   that one may be forgotten" and does not say where. Allium has no construct for a discretion
   (see "The sources"). The forms it does have: a comment on `entity Lease`, which the ruled
   excerpt drafts; a `@guarantee` on the `Consuming` surface, prose that has a name; or a rule
   that removes an ended lease, which states that the lease is removed and so says more than
   "may". The first two were not compared by a check, since the checker reads neither.

## The intended contract

What is left to name once `tickets/T45-drop-joining.md` has dropped joining. Every cell marked
with an open point is not ruled.

| Trigger | It answers | Its refusals |
| --- | --- | --- |
| the start rule | T47's | the config refusal (open point 8) |
| publish | open point 1 | a rank out of range (beside the nine, point 2); the equal rank |
| pull | a `Batch` with the lease's id and `expires_at`, or `NoPocketAvailable` (ruled); open point 7 for a limit below 1 with no lease | open point 7's, if it is a refusal; whatever the lease-id source may still refuse (open point 9) |
| renew | the lease's `expires_at` (ruled) | the lease refusal or refusals (open point 4) |
| ack, nack | the lease's `expires_at` (ruled), and what open point 3 adds | the lease refusal or refusals; the record not held; the mark conflict |
| release | open point 2 | the lease refusal or refusals |
| the lease view | the lease's id (ruled), pocket key, `expires_at` and held records, or no lease | none |

`PullRefused` and `ReleaseRefused` stay the double's: the maintainer ruled on 2026-11-24 that
the `requires` they stand behind are restatements that cannot fail in a valid state. One case
changes that for `PullRefused`: under a prose form of option 7d or 7e a pull no rule covers is
an ordinary call, and the Pull table's answer for it has to be the named refusal (open point
7).

## The answer `tickets/T46-no-claim-without-records.md` waits on

Not ruled. It is open point 7: what a pull with a limit below 1 and no lease answers, its name,
whether the answer differs when no pocket is queued, where the check sits among the others a
pull meets, and its wire form.

## The answer `tickets/T47-start-rule-and-config-bounds.md` waits on

Not ruled. It is open point 8: the name of the start rule's refusal, one or one per bound, and
whether it reports every broken bound or the first. How Allium states it is open point 6. The
rule itself, and where its refusal is observable, stay T47's.

## Decision

The four rulings of 2026-11-24 stand as stated under "The rulings". Nothing else is decided: the
nine open points and the seven points beside them wait for the maintainer.

## Consequences

These hold whichever options are ruled.

- **The wire changes.** The lease view gains the lease's id, and an ack's and a nack's reply
  gains `expires_at`. Open points 1 to 4, 7 and 9 can each change a reply, a status code or the
  lease id's form on top of that.
- **Decision 0019's "Lease ids" paragraph is revised.** The UUIDv7 ruling supersedes its
  epoch-and-serial source. Its 32-digit form stands or goes with open point 9's text form. Its
  last sentence, "An ended lease leaves the active registry", agrees with ruling 3 and stands.
  The follow-up that lands the UUIDv7 revises the paragraph; `tickets/T42-clock-model.md` and
  `tickets/T45-drop-joining.md` revise the same record, and whichever lands later re-reads the
  others' merged text.
- **If the id's timestamp is the rule's `now`, a claim has its `now` before it builds its id**
  in both implementations, and a claim that is then refused does not advance the queue's time.
- **The double's fencing may stop reading ended leases.** It looks an id up among every lease
  today; under ruling 3 it may keep doing so, and nothing may depend on it.
- **The Quint model moves where it models what changes** ([decision 0022](0022-quint-model-of-the-queue.md)).
  That decision asks the model to move with "a rule, an invariant or a guarantee the model
  has". Of this contract it has a pull's answers, a lease's identity, which it keeps as a list
  index, and release. It does not model ack, nack or renew, and nothing here asks it to start.
- **The scenario catalog moves.** The rows of [Testing](../reference/testing.md) that read an
  answer or a refusal, S053 and S070 among them, are re-read against the ruled contract.
- **A green check of a drafted excerpt is weak evidence.** The pinned checker does not report
  overlapping guards, an unresolved literal in an emission or a guarded field read outside a
  `requires`, so the follow-up that lands rules for refusals shows their guards disjoint by
  tests and reads each rule against the reference.

## What would reopen this

- Authentication of a caller, which changes what a refusal may reveal and whether a consumer id
  can be trusted.
- A write-ahead log and recovery, which has to meet the requirement on lease ids across a
  restart.
- A version of Allium with a construct for a named rejection or an order of checks.
- A second transport, which would test where the line between the specification's refusals and
  the transport's was drawn.
- Joining returning with intent, which brings back refusals this contract leaves out.

## Related pages

- [`pachinko.allium`](../specs/pachinko.allium), the root module
- [Specifications](../explanation/specifications.md)
- [HTTP API](../reference/http-api.md)
- [Testing](../reference/testing.md)
- [Decision 0003: Effects behind traits](0003-effects-behind-traits.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](0019-service-runtime-tokio-and-http.md)
- [Decision 0020: A held record stays held until its lease ends](0020-held-set-until-lease-ends.md)
- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
