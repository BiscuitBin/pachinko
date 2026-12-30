---
title: "Decision 0025: The caller contract"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_caller_contract]
requires: []
---

# Decision 0025: The caller contract

> **Status: accepted (ruled 2026-12-07 under `tickets/T43-caller-contract.md`).** The maintainer
> answered the nine open points and the seven points found beside them; each answer is quoted
> below with its date and the options that lost. The contract is stated under "The contract as
> decided". Follow-up tickets land it: T50 (`tickets/T50-lease-id.md`) the lease's id, T51
> (`tickets/T51-answers.md`) the answers and T52 (`tickets/T52-refusals.md`) the refusals, with
> `tickets/T46-no-claim-without-records.md`,
> `tickets/T47-start-rule-and-config-bounds.md` and
> `tickets/T48-bound-rank-to-signed-64-bit.md` landing the parts they waited for. T43 changed no
> specification, crate, double or Quint file itself.

**Note, 2026-12-15 (amended by [decision 0030](0030-record-names-and-put-route.md)).** Ruled
on 2026-12-10 (`tickets/T53-pockets-as-object-storage.md` step 7, Rounds 1–3) and 2026-12-15
(`tickets/T60-record-names-and-put-route.md` Stop 1): (1) `Publish` gains a named refusal,
`InvalidRecordName`, placed in `Publishing`'s `@guarantee PublishRefusals` between
`RankOutOfRange` and `EqualRank` (400 `bad_request` on `PUT /records/{*name}`, and checked
across all rows of `POST /records` before any row applies while `equal_rank` stays a per-row
outcome in 200); (2) `Ack` and `Nack` gain `pocket_key` across the specification, library,
double and wire (required on the wire, 400 `bad_request` when missing), keeping the four
lease refusals and their order (`LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`,
`MarkConflict`), with a mismatched or malformed decoded `pocket_key` under the caller's own
active lease answered by `RecordNotHeld` (404 `record_not_held`, carrying both submitted
keys, as does `MarkConflict`, while `Marked` keeps its fields); and (3) Rust's
`PublishError::EqualRank` gains `pocket_key`. Everything else of this contract stands.

**Note, 2026-12-29.** Where this record says the id's timestamp is `now`, or that `LeaseIds`
is handed `now`, read the claim's held time, `at = max(now, queue.latest)`, the same time as
`granted_at`. The maintainer ruled this on 2026-12-10 under `T50` ("(A) at, the held time
(Recommended)") for the reason [decision 0026](0026-clock-model.md) gives: an outcome has one
time. The Pull comment in [`pachinko.allium`](../specs/pachinko.allium) says so.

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
  `UnknownConsumer` and the two already-joined refusals are today's and are not in the contract
  decided here.
- **No claim without records** (`tickets/T46-no-claim-without-records.md`). A pull with a limit
  below 1 by a consumer with no lease claims no pocket and hands nothing; inside a held lease it
  still extends the lease with an empty batch. What that pull answers was open point 7.
- **Starting a deployment is a rule** whose `requires` are the five config bounds
  (`tickets/T47-start-rule-and-config-bounds.md`). The name of its refusal was open point 8.

What a tick reports, and what `now` is, belong to `tickets/T42-clock-model.md`. Its ruling 1 of
the same day bounds this record too: "Time never runs back: `now` never decreases. A refusal
does not advance it."

A ruling of 2026-12-05 bounds a rank to a signed 64-bit integer
(`tickets/T48-bound-rank-to-signed-64-bit.md`). That ticket waits on this record "for the name,
check order and HTTP mapping of the refusal of an out-of-range rank". That was point 2 of the
seven found beside the nine.

## What exists today

Read at commit `e3744d1`, and re-read at `2c55524` after the base was merged in at `a964e7a`.
The merge brought `tickets/T49-pocket-position-when-active.md`, under which a pocket has a
position only while it is queued or leased, and
[decision 0024](0024-quint-studio-machine.md); nothing this section states changed with them.
Paths are under `crates/libpachinko/src/` for the Rust library, `crates/pachinko/src/` for the
service and `double/pachinko_double/` for the double.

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

Each test named is in the tree at `e3744d1` and at `2c55524`. Two corners have no named
test: a key the idle pocket held and lost, and any publish into a parked pocket with no
records. Both follow from the same code path and answer `NewKey`; that is a reading of the
code, not a run.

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
Every draft of an option in the proposed record was applied to the module at `e3744d1`,
uncommitted, and both recipes were run on the result; the module was then restored. The decided
contract was run the same way, as one variant: at `1fdeee1` on that module, and again at
`2c55524` on the module as the merge of the base left it (see "The specification text,
drafted"). Deliberate breaks of a draft
showed what the two catch: a syntax error, an annotation with no body, a rule that listens for
a trigger nothing provides or emits, and a `requires` on a field value nothing establishes.
They reported nothing for two rules on one trigger with overlapping guards, a rule that can
never fire, a `.created()` that omits a field, a bare identifier in an emission, a read of a
field that does not exist in an `exposes` block, or a read of a `when`-qualified field with no
`requires` guard. So a green run of a draft shows that it parses and wires its
triggers. It does not show that its guards are disjoint or complete, that its emissions
resolve, or that it meets the reference's line 456; those are by reading. The obligation
counts in this record are what `allium plan` printed for a draft, given as a comparison and
nothing more.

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

## The points, as decided

The proposed form of this record set out nine open points from the ticket and seven points the
work found beside them. The maintainer answered every one on 2026-12-07. Each answer below is
quoted as `tickets/T43-caller-contract.md` records it in its hand-back notes, under "The
maintainer's answers (step 5)". "(Recommended)" in an answer marks the option the executing
agent suggested in the question; the proposed record recommended nothing. The options that lost
are kept short. Each one's draft, and what it would have moved, is in this file's history, in
the proposed form of the record.

The answers came in two passes. The first chose among the options. The second fixed the names,
the wire forms and the loose ends the first left, and closed with two lists the maintainer
confirmed whole: nine rows for the wire, set out under "The wire", and seven consequences, set
out under "The seven consequences". From the third asking of open point 4 on, each question
carried diagrams and a second model's reading of which option best fits the intent the
decisions, the specification and the Quint model already encode. That reading advised and ruled
nothing; where it bears on a follow-up it is noted under "Consequences".

### Open point 1: what a publish answers

**Decided (2026-12-07):** "1b. The Rust's four (Recommended)".

A publish answers one of four outcomes: `created`, `new_key`, `superseded` or `stale`. Examples,
with pocket `pk` and key `k`:

| The state before | The publish | It answers | Rule |
| --- | --- | --- | --- |
| no pocket `pk` | `k` at rank 1 | `created` | `PublishIntoNewPocket` |
| `pk` exists, no `k` | `k` at rank 1 | `new_key` | `PublishNewKey` |
| `k` queued at rank 3 | rank 4 | `superseded`; rank 3 is shed at once | `Supersede` |
| `k` held at rank 3, nothing deferred | rank 4 | `superseded`; nothing is shed | `DeferBehindHeldVersion` |
| `k` held at rank 3, rank 4 deferred | rank 5 | `superseded`; rank 4 is shed at once | `Supersede` |
| `k` stored at rank 3 | rank 1 | `stale` | `DropStalePublish` |
| `k` stored at rank 3 | rank 3 | refused, `EqualRank` | none |

A deferral answers `superseded`, as an ordinary supersede does:
[decision 0020](0020-held-set-until-lease-ends.md) records that the maintainer chose
`superseded` for it. A publish that revives a pocket has no outcome of its own (see "What each
trigger answers").

In the module each of the five Publish rules emits `Published`, which as drafted carries the
pocket key, the record key and the outcome. The name was confirmed in the second pass with the
names of the three other answers, `Renewed`, `Marked` and `Released`: "Confirm the four
(Recommended)". The other option put, and not chosen, was `Acked` and `Nacked` in place of
`Marked`.

The proposed record left the batch route as a sub-question. Row 2 of the wire table settles it:
"The batch publish route keeps answering 200 with one value per row, `equal_rank` among them."
So an equal rank is a refusal of the single `PUT`, 409 `equal_rank`, and a row value inside the
batch route's 200.

What moves: the double's `publish` returns an outcome, and `fixtures.publish_answers_nothing`
and the rows that use it (S021, S043, S045, S071, S072 and S082 among them) assert the outcome
instead. The ruling of 2026-11-19, under which the double's publish answers nothing, stood until
this point was ruled. The Rust stays, and so does the service's reply on both routes.

| Option that lost | What it was |
| --- | --- |
| 1a. Nothing | The module names no outcome. The Rust's `PublishOutcome` and the service's `outcome` and `outcomes` fields become the implementation's own or go. |
| 1c. A deferral told apart | A fifth outcome, `deferred`, from `DeferBehindHeldVersion` alone. A publisher would learn that a consumer holds the key. |

### Open point 2: what a release answers

**Decided (2026-12-07):** "2b. The pocket's fate (Recommended)". Asked again in the second pass,
as what the Rust's return value and the wire's reply carry: "The fate and the lease's id
(Recommended)".

A release answers what became of the pocket: `queued` under `ReleaseRequeuesPocket`, when a
record outlasts the lease, and `idle` under `ReleaseIdlesEmptyPocket`, when none does. Examples:
a lease holding `a`, acked, and `b`, unsettled, is released, `b` outlasts it, and the answer is
`queued`; with both acked and nothing deferred the pocket empties and the answer is `idle`.
Under ruling 3 the release's answer is the last a caller can be sure to see of the ended lease.

In the module both Release rules emit `Released`, which as drafted names the consumer, the lease
and the fate. The Rust's release returns the fate and the lease's id, and no longer the ended
`Lease` (consequence 4). The wire's reply becomes `{"pocket": ..., "lease_id": ...}` (row 9 of
the wire table). The second asking followed from point 5 beside the nine, where the maintainer
first leaned to the id.

What moves: the double's `release` returns an answer where it returns nothing today. Its port
of S053 asserts that a release answers nothing (`assertIsNone` on the release, in
`double/tests/test_settle.py`); that assertion becomes one on the fate. The Rust's tests of S053
and S055 already assert the returned `PocketFate`. The wire half of S053, which asserts
`{"pocket": "queued"}` and `{"pocket": "idle"}` today, moves with row 9.

The Rust's tests of S053 and S055 also assert the ended `Lease`, which the release no longer
returns. That returned lease is read as well by the test of S057, the release half of S066
(`a_release_after_expires_at_but_before_the_lapse_succeeds`), the helper `Ending::end`,
`a_lease_ends_entries_are_stamped_from_its_one_ended_at` and the walk, which hands it to
`check_transitions` and `ended_after_grant`; all are under `crates/libpachinko/tests/queue/`.
Four of those tests carry tags of obligations on the lease's end:
`transition-edge.Lease.active.released`, `when-set.ReleaseRequeuesPocket.Lease.ended_at`
and `when-presence.Lease.ended_at` on S053's, `when-set.ReleaseIdlesEmptyPocket.Lease.ended_at`
on S055's, `invariant.Lease.EndedAfterGrant` and `transition-terminal.Lease.status` on S057's,
and `transition-edge.Lease.active.released` on S066's release half. The answers ticket, T51
(`tickets/T51-answers.md`), puts to the maintainer what those assertions rest on once the lease
is not returned, and whether `LeaseStatus::Released` stays public.

| Option that lost | What it was |
| --- | --- |
| 2a. Nothing | The module names no answer. The Rust's `(PocketFate, Lease)` and the service's `pocket` field become the implementation's own or go. |
| 2c. The fate and `ended_at` | The answer also carries the time the lease ended. |
| In the second asking: the fate alone | The Rust's return value and the wire's reply carry the fate and nothing of the lease, as the wire does today. |
| In the second asking: the whole ended lease | The Rust goes on returning the ended `Lease`. That lease carries `ended_at`, which was option 2c. |

### Open point 3: whether an ack or a nack tells a first mark from a repeat

**Decided (2026-12-07):** "3a. expires_at alone (Recommended)".

An ack and a nack answer the lease's `expires_at` and nothing more, the same for a first mark
and a repeat. Example: `ack(k)` twice under one lease runs `AckMarksRecord`, then `AckRepeats`;
both succeed and both answer the lease's `expires_at`, and only the first resets the pocket's
`consecutive_expiries`. A consumer that retries after a lost answer, or after a 408, is not told
which of the two its retry was.

In the module all four mark rules emit `Marked`, one name for an ack and a nack alike, as
drafted with the consumer, the lease, the record key and `expires_at`. On the wire, row 1 of the
wire table: "The ack and nack replies become `{"expires_at": ...}`, as renew's is; today's
`{"outcome": "acked" | "nacked"}` field goes." The answer to that table was "Confirm; the
outcome field goes (Recommended)". The Rust's ack and nack return `expires_at`, and
`SettleOutcome` goes (consequence 4).

What moves: the double's `ack` and `nack` return the timestamp, so the `None` its port of S084
asserts for both replies (`double/tests/test_ack_nack.py`) becomes the timestamp, as does every
other `None` its tests assert of an ack or a nack. S084, "A repeat ack or nack answers like the
first", holds but for the later `expires_at`.

| Option that lost | What it was |
| --- | --- |
| 3b. `expires_at` and the mark | The answer also carries `acked` or `nacked`, which repeats what the caller asked for. On the wire it is the `outcome` field kept beside `expires_at`. |
| 3c. `expires_at` and whether this was the first mark | The answer also says whether the mark was new. A repeat would no longer answer like the first. |
| 3d. All three | 3b and 3c together. |

### Open point 4: one lease refusal or two

**Decided (2026-12-07):** "4b. Two refusals (Recommended)", at the third asking. At the first
two the maintainer asked for diagrams, and then for a second model's advice on encoded intent;
neither reply chose an option, and the hand-back quotes both. The two names were confirmed in
the second pass with the four other refusals that exist today: "Confirm all six (Recommended)",
of `LeaseNotActive`, `LeaseNotYours`, `EqualRank`, `RecordNotHeld`, `MarkConflict` and
`ConfigRefused`.

- `LeaseNotActive`: no active lease has the id. An ended lease, a forgotten lease and an id
  never issued are answered alike.
- `LeaseNotYours`: an active lease has the id and it is another consumer's.

"Not active" is checked first, since "another consumer's" is asked only of an active lease. On
the wire, row 3 of the wire table: "409 `lease_not_active` and 403 `lease_not_yours` stay."

What ruling 3 settles, and what it leaves to this answer:

- **The contract cannot require ended to be told from never issued.** Ruling 3 lets an
  implementation keep nothing of an ended lease, so a refusal for one that differs from the
  other would rest on history an implementation may not have.
- **Not active can be told from another consumer's.** An active lease is never forgotten: the
  rules read it. So every implementation can tell an id that names no active lease from an id
  that names another consumer's active lease.

What a caller learns: which of the two it was. A consumer that sent the wrong consumer id hears
so. Any caller also learns that an id it does not own names an active lease. Consumer ids are
caller-supplied and unauthenticated, and RFC 9562 section 8 says a UUID is not to be assumed
hard to guess.

Example, with `c1` and `c2` both joined: after `c1` releases lease `L`, `c2` renews `L`. Before
the release the answer is `LeaseNotYours`, after it `LeaseNotActive`. Until
`tickets/T45-drop-joining.md` lands, a `c2` that never joined is answered `UnknownConsumer` both
times.

What moves: the double splits `LeaseFenced` in two, with its tests of S052, S068 and S070 among
those that assert it. The Rust and the service stay.

| Option that lost | What it was |
| --- | --- |
| 4a. One refusal | One name, the double's `LeaseFenced`, for an id that names no active lease of this consumer. The Rust's two variants and the service's 409 and 403 would have merged. |

### Open point 5: the check order

**Decided (2026-12-07):** "Confirm as drafted (Recommended)".

The answer confirmed the order the proposed record drafted: today's order in both
implementations, less the consumer and publisher checks `tickets/T45-drop-joining.md` removes,
with the rank bound of `tickets/T48-bound-rank-to-signed-64-bit.md` first among a publish's
refusals. It keeps what S070 pins. Four cells of the drafted table pointed at points then open;
the answers to those points fill them, and the table reads:

| Trigger | The refusals, in the order checked |
| --- | --- |
| the start rule | `ConfigRefused`, which lists every broken bound in the order the module declares them (open point 8). The module's invariants name the five `ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative` and `DeadLetterTtlNonNegative` today; the refusal lists them by the names T47's rule gives them (consequence 5) |
| publish | `RankOutOfRange` (point 2 beside the nine), then `EqualRank`, which can arise only once the pocket and the record are found |
| pull, inside a lease | none |
| pull, with no lease | none: open point 7's answer is an outcome and not a refusal, and the lease-id source refuses nothing under a name (consequence 1) |
| renew, release | `LeaseNotActive`, then `LeaseNotYours` (open point 4) |
| ack, nack | `LeaseNotActive`, `LeaseNotYours`, then `RecordNotHeld`, then `MarkConflict` |
| the lease view | none; a consumer with no lease is shown no lease |

While joining still exists its checks keep a place. The rank refusal comes before the
unknown-publisher check (row 6 of the wire table). The unknown-consumer check stays first for a
pull (consequence 2), and it is first for every lease action today.

Two lines bound the order rather than sit in it, and were confirmed with it:

- **The transport's refusals are not the specification's.** A refusal that depends on a
  request's encoding, size or timing, or on the service's readiness, is the transport's: the six
  codes listed under "Today's refusals". They are not a stage that always comes first (see "The
  order of the checks today"). The specification names a refusal that the queue's state, its
  config or an action's own values decide. A rank out of range is decided by the action's values
  alone, so it is the specification's, though the wire answers it with a transport's code (point
  2 beside the nine). A lease id that does not parse is on the transport's side of the line.
- **A refusal changes nothing, and does not advance `now`.** Every refusal above leaves the
  state as it was. T42's ruling adds that a refusal does not advance `now`. Whether a refusal
  may read the clock at all is `tickets/T42-clock-model.md`'s to state; the Rust's `EqualRank`
  reads it and moves the queue's held time today (point 4 beside the nine).

What moves with the order: the Rust checks its two config bounds in the module's order already
and reports the first, and open point 8 has it report every one. The Rust and the service cannot
be handed a rank out of range, since `Rank` wraps an `i64`; the double takes any integer today,
and T48 gives it the check.

### Open point 6: how Allium states a named refusal

**Decided (2026-12-07):** "6b. A guarantee per surface (Recommended)". On how an action names
its lease, decided with this point: "By id, looked up (Recommended)".

Allium 3 has no construct for a named rejection or for an order of checks (see "The sources").
A named refusal and its place in the order are therefore stated in a `@guarantee` on the surface
that provides the trigger. The guarantee is prose: "Structurally validated by the checker; prose
content is not evaluated." (the reference's line 2221). Under this form:

- No rule fires on a refusal. The trigger stays "rejected" in the reference's sense, so nothing
  is changed, and the guarantee says so. The guarantee does not speak of the clock: that a
  refusal does not advance `now` is T42's ruling, and whether a refusal may read the clock is
  `tickets/T42-clock-model.md`'s to state (open point 5).
- The names and the order live in prose that nothing checks. Tests check them: a guarantee has
  no checker id, and a catalog row tags it by name.
- The double's rule tables stay. The names and the order it already has are checked against the
  prose by tests. The Rust's and the service's error enums and codes stay as their shape for a
  refusal.
- The guarantees add no obligation to what `allium plan` reports.

**A lease action carries the lease's id, and the rule looks the lease up.** Today the lease
actions bind a `Lease`, and the `Consuming` surface provides them inside `for lease in leases:`,
where `leases` is the facing consumer's active leases. So today's surface provides an ack, nack,
renew or release only for the consumer's own active lease, and a refusal for another consumer's
lease, for an ended lease or for an id never issued would answer an action the surface does not
provide. Under the answer the trigger carries the id, the rule looks the lease up, and the
surface provides the four actions outside the loop, for any id a caller presents.

**The lookup's null case rests on reading order.** Once the surface provides the actions for any
id, a rule meets an id that names no kept lease. Each by-id rule tests `exists lease` in a
`requires` placed before any `requires` or `let` that reads the lease. The reference makes a
field read on a null binding an error (line 1023) and defines no order between the clauses of
one rule: `test-generation.md` line 132 says it "does not formally define rule atomicity or
evaluation order". So that a missing lease stops at `requires: exists lease`, before
`lease.status` or `lease.pocket` is read, rests on the clauses being read top to bottom, which
the reference does not promise. The follow-up that lands the lookup tests that a missing id is
refused and is not an error.

| Option that lost | What it was |
| --- | --- |
| 6a. A rule per refusal | Each refusal a rule that fires and emits a trigger named for it, with guards that carry the order. A refusal would no longer be "rejected" in the reference's sense, and the pinned checker reports no overlap between guards. |
| 6c. A comment on each `requires` | The name in a comment and the order as the reading order of a rule, which the reference does not define. |
| 6d. One rule per action with a conditional `ensures` | The refusals as the first branches of one rule. As drafted it read `record.mark` outside a `requires`, against the reference's line 456, and the pinned checker did not report it. |
| Binding a `Lease` | The lease actions as they are today. The module could not speak of an id that names no kept lease. |

### Open point 7: what a pull with `limit <= 0` and no lease answers

**Decided (2026-12-07):** "A new outcome (7b or 7c) (Recommended)", and, asked whether that
answer depends on what is queued, "The same whatever is queued (Recommended)". The two together
are option 7b. Its name and wire value, in the second pass: "NothingClaimed, nothing_claimed
(Recommended)".

A pull with a limit below 1 by a consumer with no lease claims no pocket and answers
`NothingClaimed(consumer)`. It is a successful outcome and not a refusal, and it is the same
whether or not a pocket is queued. `PullFindsNoPocket` gains `requires: limit >= 1`, so
`NoPocketAvailable` is answered only to a pull that asked for records. On the wire, row 4 of the
wire table: "The new pull outcome is 200 `{"outcome": "nothing_claimed"}`."

Where the check sits is consequence 2: "The new pull outcome's check sits after "the consumer
holds an active lease" and before any pocket is looked at; the unknown-consumer check stays
first while joining exists."

A pull inside a lease is untouched: it extends the lease and answers a batch, which may be
empty. [The HTTP API](../reference/http-api.md) tells a client that lost a batch to pull with
`{"limit": 0}` to get its lease id back; that pull is inside a lease. A client with no lease
that sends the same probe is the case this point answers.

The `OldestFirst` guarantee says a limit that is not positive "yields an empty batch, not an
error". That stays true inside a lease and stops being true of a consumer with no lease. The new
wording is `tickets/T46-no-claim-without-records.md`'s to write.

What moves: the Rust gains a `PullOutcome` variant, the service an `outcome` value in a 200 and
the double an answer class. S031 and S032 assert no claim and the new outcome, and a row pins
the same answer with nothing queued. `tickets/T46-no-claim-without-records.md` lands it.

| Option that lost | A pocket is queued | No pocket is queued |
| --- | --- | --- |
| 7a. `NoPocketAvailable` | `NoPocketAvailable`, which is false of the queue | `NoPocketAvailable` |
| 7c. A new outcome only when a pocket is queued | the new outcome | `NoPocketAvailable`, as today |
| 7d. A named refusal, whatever is queued | refused | refused |
| 7e. A named refusal only when a pocket is queued | refused | `NoPocketAvailable`, as today |

Two other names were put and not chosen, each with its wire value: `NothingAsked`, the proposed
record's placeholder, with `nothing_asked`, and `NoLease`, with `no_lease`.

### Open point 8: the name of the start rule's refusal

**Decided (2026-12-07):** "8a. One name, every broken bound (Recommended)". The name was
confirmed in the second pass among the six: `ConfigRefused`.

A start with a config outside its bounds is refused under one name, `ConfigRefused`, and the
refusal lists every bound the config breaks, in the order the module declares them. Example,
from `double/tests/test_config.py`: `max_pull_batch = 0`, `lease_ttl = -1` and
`max_consecutive_expiries = 0`. The double's refusal lists `ExpiryLimitPositive`,
`PullBatchPositive` and `LeaseTtlNonNegative`, in that order, which are the names the module's
invariants have today.

Where it is stated is consequence 5: "The guarantee naming `ConfigRefused` waits for the surface
T47 gives the start trigger; the bounds it lists take the names T47's rule gives them." No
surface provides a start trigger today, so this record drafts no excerpt for it.

What moves: the double's `ConfigRefused` stays. The Rust's `ConfigError` has one variant for
each of two bounds and reports the first; its two variants become one that carries the broken
bounds, or stay as the names it lists, and its check reports both zero counts where it reports
the first today. S003 and S004 each assert a list of one, and a row for several broken bounds,
which the double tests today, asserts them all.

Two things stay with `tickets/T47-start-rule-and-config-bounds.md`, which lists them among the
points it puts to the maintainer. Whether the Rust's compile-time exclusion of a negative TTL
satisfies a rule that refuses at run time (S005), and so whether the Rust gains anything for the
three TTL bounds. And where the refusal has to be observable under its name: the service's flags
only, or the library too. Today a negative TTL flag is a usage error and never reaches the
config refusal.

| Option that lost | What it was |
| --- | --- |
| 8b. One name, the first broken bound | One refusal that names `ExpiryLimitPositive` alone, for the example. |
| 8c. A name per bound, the first broken bound | Five names, and the first broken bound's own refusal. |
| 8d. A name per bound, every broken bound | Five names, all the broken ones in one answer. |
| `ConfigOutOfBounds`, `InvalidConfig` | The two other names put in the second pass. |

### Open point 9: where the UUIDv7's timestamp and random bits come from

A UUIDv7 carries a 48-bit millisecond timestamp and 74 other bits (see "The sources"). The
point had three parts with options of their own, and the second pass added two questions. Its
timestamp is point 1 beside the nine, and whether "never reused" stands as worded is point 6
beside the nine.

**The seam. Decided (2026-12-07):** "9.1a. Behind LeaseIds, handed `now` (Recommended)".

The id stays behind the library's `LeaseIds` trait, and `LeaseIds::next` is handed the rule's
`now`. The library gains no randomness trait. A claim therefore has its `now` before it asks for
its id, the reverse of today's order, where the id is drawn (`queue/pull.rs` line 99) before
`now` is read (line 108). The rest of the seam is left to the lease-id ticket, T50
(`tickets/T50-lease-id.md`), by consequence 6: "Left to the lease-id ticket: the shape of
`LeaseIds::next` beyond being handed `now`, and the counter layout."

| Option that lost | What it was |
| --- | --- |
| 9.1b. The library builds the id from `now` and a randomness trait | A trait for random bits with a fake beside it, and the service supplying the operating system's random source. |

The proposed record said of 9.1b that it "adds a new kind of effect" and so needed a decision
record first. That was wrong. [Decision 0003](0003-effects-behind-traits.md) names randomness
among its six effects and says: "A trait for one of the six named effects is this decision
applied, not a reopening of it." 9.1b would have needed no new decision record. It was not
chosen.

**"Never reused". Decided (2026-12-07):** "9.2b. A count: ids only rise (Recommended)".

Each id granted is above the last, and the queue keeps the last id granted. Nothing else is kept
when a lease is forgotten: a new id is above the last, so it repeats none. In the module the
`Queue` gains `last_lease_id`, the claim rule draws its id from the black box
`new_lease_id(now, queue.last_lease_id)`, restates that the id is above the last, and records
it. The first value is consequence 3: "`last_lease_id` starts at 0; whichever of T47 and the
lease-id ticket lands second writes that line."

| Option that lost | What it was |
| --- | --- |
| 9.2a. A check: random bits, checked against every id granted | A record of every id granted, kept when its lease is forgotten and growing for the deployment's life. |
| Random bits with nothing kept | The RFC's default fill. It does not meet "never reused" as ruling 2 words it, and point 6 beside the nine kept that wording. |

**A claim whose id cannot be accepted. Decided (2026-12-07):** "(c) The generator steps ahead".
The options were (a) a defect and not the contract, which was the one suggested; (b) a named
refusal of pull; (c) the generator steps its timestamp ahead. The answer qualifies the answer to
point 1 beside the nine, and the two are read together there. Under that reading pull has no
named refusal. Today the Rust refuses a claim whose id is still active
(`LeaseIdError::StillActive`) and a source with no id left (`LeaseIdError::Exhausted`). A sound
source reaches neither. Which of the two stays, and where the check that catches a source that
broke its contract lives, is not ruled by name: it goes with the shape of `LeaseIds::next`,
which consequence 6 leaves to T50. Wherever it lives, a check that the id is above the last id
granted, which is what the claim rule's restating `requires` states, catches more than
`StillActive` does. No kept lease has an id above the last (`LeaseIdsBelowLast`), so it catches
every id `StillActive` catches, and also the repeat of a forgotten lease's id, which
`StillActive` does not catch today. No answer says whether anything checks that an id a source
hands back is a version 7 UUID, by its version and variant bits. Row 8 of the wire table holds
only while no lease has an id that is not one, and T50's stop puts the question to the
maintainer.

**Restart.** A write-ahead log and recovery are outside this ticket. The requirement a log
inherits: a deployment that restarts gives no lease an id that an earlier lease of the
deployment had. The requirement is over every id granted, whether or not its batch reached a
caller, and it fixes no mechanism: how recovery meets it is for the ticket that adds the log.
RFC 9562 section 6.3 names stable storage for "monotonic error checking with UUIDv6 and
UUIDv7" and requires none.

**Until a log exists** nothing restores the last id at a restart. The queue starts again with
`last_lease_id` at 0, and whether an id of an earlier run can be given again rests on the
source alone. Today's source draws 64 random bits once at start
([decision 0019](0019-service-runtime-tokio-and-http.md)), which makes a repeat between two
runs unlikely and does not exclude it. What a UUIDv7 source gives across a restart depends on
the counter layout T50 chooses: with no random bit, an id can repeat when a claim after the
restart has a `now` at or before the last id's timestamp. Whether "the deployment's life" in
ruling 2 runs across a restart with no log is not ruled. What this record states is enforced
within one run of the service, by the last id the queue keeps, and no further. T50's stop puts
the boundary to the maintainer.

**The text form. Decided (2026-12-07):** "9.3a. Hyphenated, lower case only (Recommended)".

On the wire a lease id is the RFC's hex-and-dash form in lower case, 36 characters:
`017f22e2-79b0-7cc3-98c4-dc0c0c07398f`. The service sends lower case, and the lease routes
refuse upper or mixed case, and any other shape, with 400 `bad_request`, as they refuse a
malformed id today. The routes check the shape and not the version, by row 8 of the wire table:
"A well-formed lease id that is not a version 7 UUID is looked up like any other and answered
409 `lease_not_active`."

What moves: every client's lease paths; `LeaseId`'s `Display` and parse and
`ParseLeaseIdError::NotThirtyTwoHexDigits`; [the HTTP API](../reference/http-api.md);
[decision 0019](0019-service-runtime-tokio-and-http.md)'s "Lease ids" paragraph.

| Option that lost | What it was |
| --- | --- |
| 9.3b. Hex-and-dash, either case accepted | The same form, with any case accepted, so that two spellings name one lease. |
| 9.3c. 32 lower-case hexadecimal digits, as today | No change on the wire. RFC 9562 defines no such form. |

**The id's type in the module. Decided (2026-12-07):** "Integer (Recommended)".

The module types the id `Integer`: the UUID's 128-bit value, which the claim rule compares with
the last id granted. A comment on `entity Lease` says it is a UUIDv7. The text form is the
wire's.

| Option that lost | What it was |
| --- | --- |
| `String` | As `Publisher.id` and `Consumer.id` are typed, and as the proposed record's ruled excerpt typed it before a count was chosen. |
| A `value` type | A `value LeaseId` wrapping the text form. |

## The seven points beside the nine, as decided

### Point 1: is the queue's `now` a UUIDv7 timestamp?

**Decided (2026-12-07):** "Yes: the id's timestamp is `now` (Recommended)". Later the same day,
asked what a claim does when its id cannot be accepted, the maintainer chose "(c) The generator
steps ahead", which was not the option suggested. The option's own text said what it costs: "The
source never fails: it stamps the id later than `now`, which RFC 9562 section 6.2 allows. The
id's timestamp parts from granted_at, against your answer today."

So the second answer qualifies the first. The reading of the two together was put back to the
maintainer as the first of the seven consequences and confirmed with them, "Confirm all seven
(Recommended)":

> How "(c) the generator steps ahead" reads with "the id's timestamp is `now`": the timestamp is
> the claim's `now` and never a second clock read; where no id stamped `now` would be above the
> last id, it is stamped with the last id's timestamp or the next, and `granted_at` stays `now`;
> a sound source never fails; a source that still hands back an id not above the last has broken
> its contract, which is a defect and never a refusal, so the service stops as today and pull
> has no named refusal.

What "the service stops as today" names is the behaviour of the queue's owner in `actor.rs`, set
out under "Today's refusals": the owner stops, and that pull is never answered.

The answer bears on `tickets/T42-clock-model.md`, which decides what `now` is. A UUIDv7's
timestamp counts milliseconds since the Unix epoch (RFC 9562 section 5.7), so this record reads
"the id's timestamp is `now`" as needing `now` to keep a calendar meaning. That reading is this
ticket's and rules nothing on T42's own open point; a dated note in that ticket puts it there.

The reading that lost: that the queue's `now` is another timestamp source, for which RFC 9562
section 6.1 says "UUIDv8 MUST be used".

### Point 2: the refusal of a rank out of range

**Decided (2026-12-07):** "The wire stays 400 bad_request (Recommended)". Its name, in the
second pass: "RankOutOfRange (Recommended)".

The ruling of 2026-12-05 bounds a rank to a signed 64-bit integer, and
`tickets/T48-bound-rank-to-signed-64-bit.md` waited on this record for three things:

- **The name:** `RankOutOfRange`.
- **The place in the order:** first among a publish's refusals, confirmed with open point 5,
  and, by row 6 of the wire table, "The rank refusal comes before the unknown-publisher check
  while joining exists."
- **The HTTP mapping:** row 5 of the wire table, "A rank out of range stays 400 `bad_request`,
  and on the batch route one such row refuses the whole batch." The decoder's 400 is that
  refusal on the wire; it gains no status or code of its own.

| Option that lost | What it was |
| --- | --- |
| A status and a code of its own | The wire telling a rank out of range from a body it cannot decode. |
| `RankRefused`, `InvalidRank` | The two other names put. |

### Point 3: what an answer or a refusal carries

**Decided (2026-12-07):** "The name and what was sent (Recommended)", of a refusal. In the
second pass a rule for every answer and refusal was put and confirmed, "Confirm the rule
(Recommended)":

> in the module an answer or a refusal names the caller and the arguments it answers; the Rust's
> return value and the wire's reply need not repeat what the caller sent, and never add what the
> module does not name

A refusal carries its name and what the caller sent, and reveals nothing else of a lease. A
refusal that goes to a caller who does not own the lease, such as `LeaseNotYours`, tells that
caller the id it sent and nothing of the lease. `ConfigRefused` lists the bounds broken, by the
answer to open point 8.

What follows from the rule:

- The module's `Batch` goes on naming its consumer, and the Rust's and the wire's go on leaving
  it out.
- The double's `MarkConflict` stops carrying the mark that stands, which the caller did not
  send.
- Nothing in the rule asks the wire's error reply to change. Its shape,
  `{"error": code, "message": text}`, is [the HTTP API](../reference/http-api.md)'s as that
  page documents it, and no answer rules on it.
- The release reply repeats the lease's id, by its own answer under open point 2.

The rule does not say whether "the arguments it answers" is every argument of the trigger. That
is not ruled; "What the draft chose that no answer fixes" says what the draft took and who
asks.

| Option that lost | What it was |
| --- | --- |
| The name only | A refusal that carries nothing the caller sent. |
| A fixed field list each | The contract fixing a list of fields for every refusal. |
| In the second pass: replies repeat everything the module's answer names | Put beside the rule and not chosen. |
| In the second pass: the module's answers stop naming what the caller sent | Put beside the rule and not chosen. |

### Point 4: a refused publish and the clock

**Decided (2026-12-07):** "option 1. leave it to t42, but be sure to add a dated note to t42."
Option 1 was "Leave it to T42's follow-up (Recommended)".

The Rust reads the clock before it decides `EqualRank`, and that read moves the queue's held
time; the double reads none. T42's ruling is that a refusal does not advance `now`. The fix
belongs to the follow-up of `tickets/T42-clock-model.md`, and the refusals ticket, T52
(`tickets/T52-refusals.md`), does not move that read. The dated note the answer asks for is in
T42's ticket, under "The other tickets".

### Point 5: the lease's id in other answers

**Decided (2026-12-07):** "The fate and the lease's id (Recommended)", in the second pass. At
the first asking the maintainer answered: "Maybe option 2, because the lease could be useful for
debug[g]ing (e.g. when added to logs/traces)." Option 2 was "Release: the fate and the id". The
bracketed letter is the executing agent's: the answer was typed with one "g", which the spelling
gate refuses. An answer that begins "Maybe" was taken as a leaning, so the question was asked
again, and the second answer is the ruling.

Ruling 2 names the `Batch` and the lease view. This answer adds the release's reply, in the Rust
and on the wire (open point 2). What a tick reports, lapsed leases and their ids among it, is
T42's.

### Point 6: is "never reused" to be restated as a likelihood?

**Decided (2026-12-07):** "Stands as worded (Recommended)", at the second asking. At the first
the maintainer asked for diagrams and chose no option; the hand-back quotes that reply.

Ruling 2's "unique for the deployment's life, never reused" is a guarantee that something
enforces, and not a likelihood. So random bits with nothing kept, the RFC's default fill, is not
admitted: under ruling 3 an implementation may hold nothing of an ended lease, a check against
the active leases cannot catch a repeat of a forgotten id, and a repeated id that reached the
same consumer's next lease would let a late ack for the old lease land on the new one. The
answer left open point 9 with a check or a count, and that point chose the count.

| Option that lost | What it was |
| --- | --- |
| Restated as a likelihood | Ruling 2 reworded so that RFC 9562's "low likelihood of collision" (section 6.9) meets it. |

### Point 7: where the module says "may be forgotten"

**Decided (2026-12-07):** "A comment on entity Lease (Recommended)".

Ruling 3 says the specification "is to say that one may be forgotten". Allium has no construct
for a discretion (see "The sources"). The module says it in the comment on `entity Lease`: a
lease may be forgotten once the outcome that ends it is over. The module makes a lease's end one
outcome with the rules that answer its `Freed`, and those rules read the ended lease's pocket
and, for a dead letter, its consumer, so the comment gives the permission only after that
outcome, as the ruling of 2026-11-20 words it. A release's answer is formed inside the same
outcome.

| Option that lost | What it was |
| --- | --- |
| A named `@guarantee` on the `Consuming` surface | The same sentence as prose with a name, alone or beside the comment. |
| A rule that removes an ended lease | It would say the lease is removed, which is more than "may". |

## Two answers outside the points

**The object-storage note. Decided (2026-12-07):** "A ticket of its own (Recommended)". The
maintainer's note, on referring to pockets as object storage refers to objects, is explored in a
ticket of its own, T53 (`tickets/T53-pockets-as-object-storage.md`). Nothing of it is in this
contract.

**How the follow-up work is cut. Decided (2026-12-07):** "Three by theme (Recommended)". Three
tickets land the contract, each through every layer: T50 (`tickets/T50-lease-id.md`) the
lease's id, T51 (`tickets/T51-answers.md`) the answers and T52 (`tickets/T52-refusals.md`) the
refusals. "Consequences" says what each carries.

## The seven consequences

The second pass closed with seven consequences that follow from the answers, stated to the
maintainer as one list and confirmed whole on 2026-12-07: "Confirm all seven (Recommended)". As
the question put them:

1. How "(c) the generator steps ahead" reads with "the id's timestamp is `now`": the timestamp
   is the claim's `now` and never a second clock read; where no id stamped `now` would be above
   the last id, it is stamped with the last id's timestamp or the next, and `granted_at` stays
   `now`; a sound source never fails; a source that still hands back an id not above the last
   has broken its contract, which is a defect and never a refusal, so the service stops as
   today and pull has no named refusal.
2. The new pull outcome's check sits after "the consumer holds an active lease" and before any
   pocket is looked at; the unknown-consumer check stays first while joining exists.
3. `last_lease_id` starts at 0; whichever of T47 and the lease-id ticket lands second writes
   that line.
4. The Rust's ack and nack return `expires_at` (`SettleOutcome` goes); its release returns the
   fate and the lease's id.
5. The guarantee naming `ConfigRefused` waits for the surface T47 gives the start trigger; the
   bounds it lists take the names T47's rule gives them.
6. Left to the lease-id ticket: the shape of `LeaseIds::next` beyond being handed `now`, and
   the counter layout.
7. Left to the refusals ticket, as a question it puts to the maintainer: how the Quint model
   carries a refusal's name.

The lease-id ticket is T50 (`tickets/T50-lease-id.md`) and the refusals ticket is T52
(`tickets/T52-refusals.md`).

## The contract as decided

This is the contract once `tickets/T45-drop-joining.md` has dropped joining. Every cell follows
from an answer above, and nothing here is new.

### What each trigger answers, and its refusals in the order checked

| Trigger | It answers | Its refusals, in the order checked |
| --- | --- | --- |
| the start rule | not ruled: whether a start answers anything is T47's | `ConfigRefused`, which lists every broken bound in the module's order |
| publish | `Published(pocket_key, record_key, outcome)`, with `outcome` one of `created`, `new_key`, `superseded`, `stale` | `RankOutOfRange`, then `EqualRank` |
| pull, inside a lease | `Batch`, which names the lease and carries its `expires_at`; the batch may be empty | none |
| pull, with no lease | with a limit below 1, `NothingClaimed(consumer)`, whatever is queued; otherwise `Batch`, or `NoPocketAvailable(consumer)` when no pocket is queued | none |
| renew | `Renewed(consumer, lease, expires_at)` | `LeaseNotActive`, then `LeaseNotYours` |
| ack, nack | `Marked(consumer, lease, record_key, expires_at)`, the same for a first mark and a repeat | `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict` |
| release | `Released(consumer, lease, pocket)`, with `pocket` one of `queued`, `idle` | `LeaseNotActive`, then `LeaseNotYours` |
| the lease view | the lease's id, pocket key, `expires_at` and held records, or no lease | none |

The right-hand column is the check order for every trigger that can be refused: the first
refusal that applies is the one the caller is told. While joining still exists, the rank refusal
comes before the unknown-publisher check and the unknown-consumer check stays first for a pull;
it is first for every lease action today. The two lines that bound the order, the transport's
refusals and that a refusal changes nothing, are under open point 5.

The parameter lists in the middle column are the draft's. Which arguments an answer names is
not ruled: see "What the draft chose that no answer fixes".

### Each named refusal

| Refusal | Of | When | On the wire |
| --- | --- | --- | --- |
| `ConfigRefused` | the start rule | the config breaks one or more of its five bounds; the refusal lists every one it breaks, in the module's order | none: a service whose config is refused does not start. Where the refusal has to be observable under its name is T47's |
| `RankOutOfRange` | publish | the rank is outside the signed 64-bit range | 400 `bad_request`; on the batch route one such row refuses the whole batch |
| `EqualRank` | publish | the pocket has a record for the key and the publish's rank equals its rank | 409 `equal_rank` on the single `PUT`; the row value `equal_rank` inside the batch route's 200 |
| `LeaseNotActive` | renew, ack, nack, release | no active lease has the id | 409 `lease_not_active` |
| `LeaseNotYours` | renew, ack, nack, release | an active lease has the id and it is another consumer's | 403 `lease_not_yours` |
| `RecordNotHeld` | ack, nack | the lease's pocket holds no record for the key in its held set | 404 `record_not_held`, as today |
| `MarkConflict` | ack, nack | the record is held and carries the other mark | 409 `mark_conflict`, as today |

Note of 2026-12-15: [decision 0030](0030-record-names-and-put-route.md) amends the two
tables above by adding `InvalidRecordName` between `RankOutOfRange` and `EqualRank` on
`publish` (400 `bad_request` on `PUT /records/{*name}` and across all rows of
`POST /records` before any row applies) and adding `pocket_key` to `ack` and `nack` under
`RecordNotHeld` (over the submitted `(pocket_key, record_key)` pair, 404 `record_not_held`).

What is not a refusal of this contract:

- `NothingClaimed` and `NoPocketAvailable` are outcomes of a pull that succeeded.
- `PullRefused` and `ReleaseRefused` stay the double's: the maintainer ruled on 2026-11-24 that
  the `requires` they stand behind are restatements that cannot fail in a valid state.
- A lease-id source that hands back an id not above the last has broken its contract. That is a
  defect of the deployment and never a refusal (consequence 1).
- `UnknownPublisher`, `UnknownConsumer` and the two already-joined refusals are joining's, and
  `tickets/T45-drop-joining.md` removes them.
- The transport's six codes are the transport's (open point 5).

### How the module states an answer and a refusal

- **An answer is a trigger emission** from the rule that accepts the action: `Published`,
  `Batch`, `NoPocketAvailable`, `NothingClaimed`, `Renewed`, `Marked`, `Released`. The six
  lower-case values of `Published` and `Released` are declared as two enums.
- **A refusal is stated in a `@guarantee` on the surface that provides the trigger** (open point
  6): its name, when it applies and its place in the order, in prose. No rule fires on a
  refusal, so a refusal changes nothing. That it does not advance `now` is T42's ruling, and
  whether it may read the clock is `tickets/T42-clock-model.md`'s to state (open point 5). The
  publish's refusals are a guarantee on `Publishing`, the lease actions' a guarantee on
  `Consuming`, and the start rule's waits for the surface T47 gives the start trigger.
- **A lease action carries the lease's id.** The rule looks the lease up, and the `Consuming`
  surface provides ack, nack, renew and release for any id a caller presents.
- **What each carries** (point 3 beside the nine). In the module an answer or a refusal names
  the caller and the arguments it answers. The Rust's return value and the wire's reply need not
  repeat what the caller sent, and never add what the module does not name. A refusal carries
  its name and what the caller sent, and reveals nothing else of a lease.

### The lease's id, its sources and its text form

- **What it is.** A UUIDv7 (ruling 2). In the module it is `id: Integer`, the UUID's 128-bit
  value, with a comment that says it is a UUIDv7. A `Batch` names its lease and the `Consuming`
  surface's lease view exposes the id.
- **Its timestamp.** The claim's `now`, and never a second clock read. Where no id stamped `now`
  would be above the last id, it is stamped with the last id's timestamp or the next, and
  `granted_at` stays `now` (point 1 beside the nine).
- **Its other bits.** A count, so that ids only rise (open point 9). Which of RFC 9562 section
  6.2's counter layouts fills the 74 bits is left to T50.
- **The seam.** The id stays behind the library's `LeaseIds` trait, whose `next` is handed the
  rule's `now`. The library gains no randomness trait. The rest of `next`'s shape is left to
  T50 (`tickets/T50-lease-id.md`).
- **Never reused.** The queue keeps the last id granted, `last_lease_id`, which starts at 0, and
  each id granted is above it. Ruling 2's wording stands (point 6 beside the nine). A sound
  source never fails, and pull has no named refusal. The last id is kept within one run of the
  service: until a write-ahead log exists nothing restores it at a restart, and whether ruling
  2 reaches across a restart with no log is not ruled (open point 9, "Restart").
- **Forgetting.** An ended lease may be forgotten once the outcome that ends it is over (ruling
  3; point 7 beside the nine). An id that names no active lease is refused as `LeaseNotActive`
  whether or not its lease is still kept.
- **Restart.** A write-ahead log is outside these tickets. It inherits the requirement that a
  deployment that restarts gives no lease an id an earlier lease had. That is over every id
  granted, and it fixes no mechanism. Until a log exists, what holds across a restart rests on
  the source (open point 9).
- **Its text form.** On the wire, 36 characters, hyphenated, lower case:
  `017f22e2-79b0-7cc3-98c4-dc0c0c07398f`. The lease routes refuse upper or mixed case, and any
  other shape, with 400 `bad_request`. A well-formed id that is not a version 7 UUID is looked
  up like any other.

### The wire

The second pass put the wire as one table of nine rows, and the maintainer confirmed it on
2026-12-07: "Confirm; the outcome field goes (Recommended)". Two other options were put and not
chosen: the table confirmed with the `outcome` field kept, and that a row was wrong. The rows,
as the question put them:

1. The ack and nack replies become `{"expires_at": ...}`, as renew's is; today's
   `{"outcome": "acked" | "nacked"}` field goes.
2. The batch publish route keeps answering 200 with one value per row, `equal_rank` among them.
3. 409 `lease_not_active` and 403 `lease_not_yours` stay.
4. The new pull outcome is 200 `{"outcome": "nothing_claimed"}`.
5. A rank out of range stays 400 `bad_request`, and on the batch route one such row refuses the
   whole batch.
6. The rank refusal comes before the unknown-publisher check while joining exists.
7. The lease view gains a `lease_id` field.
8. A well-formed lease id that is not a version 7 UUID is looked up like any other and answered
   409 `lease_not_active`.
9. The release reply becomes `{"pocket": ..., "lease_id": ...}`.

Beside the nine rows, the lease id's text form changes on every lease route and in every batch
(open point 9). No answer changes the shape of an error reply,
`{"error": code, "message": text}`, and none rules on it.

## The specification text, drafted

The decided contract was composed into one variant of
[`pachinko.allium`](../specs/pachinko.allium). The excerpts below are that variant's whole
difference from the module, in the module's order. Each hunk header gives the module's line
numbers at `2c55524` and, where the hunk does not show it, the rule or surface the change sits
in. The variant was applied to the module, uncommitted, twice. The first run was at commit
`1fdeee1`, whose module is the one read at `e3744d1`. The base then moved, with
`tickets/T49-pocket-position-when-active.md` among what it brought, and was merged in; the
variant was rebuilt on the merged module and run again at `2c55524`. That second variant is the
one shown. Under Allium 3.6.1 it passed `just check-specs` and `just analyse-specs` with no
diagnostics and no findings both times, and the module was then restored. At `2c55524`
`allium plan` reports 259 obligations for it against the module's 242; at `1fdeee1` the two
figures were 255 and 238, and the 17 between them are the same ids.

Every excerpt in this section was gated, as that one variant. The start rule's guarantee is not
in the variant and was not gated; it is prose at the end of this section. The follow-up tickets
land the text, each with its code. This record lands none of it.

**The answers' values**, declared as two enums:

```diff
@@ -97,4 +97,15 @@
 
 ------------------------------------------------------------
+-- Enumerations
+------------------------------------------------------------
+
+-- What a publish answers: the outcome that Published carries.
+enum PublishOutcome { created | new_key | superseded | stale }
+
+-- What becomes of a released lease's pocket: the pocket that Released
+-- carries.
+enum PocketFate { queued | idle }
+
+------------------------------------------------------------
 -- Entities
 ------------------------------------------------------------
```

**The last id granted and the lease's id.** The comment on `entity Lease` says that the id is a
UUIDv7 and that an ended lease may be forgotten:

```diff
@@ -109,4 +120,8 @@
 entity Queue {
     next_position: Integer
+    -- The id of the lease granted last, as a number. Every lease granted
+    -- after it takes an id above it, so no id is given twice, whether or
+    -- not the lease that had it is still kept.
+    last_lease_id: Integer
 }
 
@@ -259,5 +274,16 @@
 }
 
+-- id names the lease to its consumer: a batch carries it and every ack,
+-- nack, renew and release presents it. It is a UUIDv7 (RFC 9562), held
+-- here as its 128-bit value; its text form is the wire's. It is unique
+-- for the deployment's life and never given to a second lease. A lease
+-- may be forgotten once the outcome that ends it is over: the rule that
+-- ends it and the rules that answer its Freed are one outcome, and those
+-- rules read its pocket and its consumer. Outside that outcome every rule
+-- that acts under a lease requires it to be active, so an id that names
+-- no active lease is refused whether or not its lease is still kept.
+-- Decided by the maintainer on 2026-11-24 and 2026-12-07.
 entity Lease {
+    id: Integer
     pocket: Pocket
     consumer: Consumer
```

**What a publish answers**, from each of the five Publish rules:

```diff
@@ -359,4 +385,9 @@ rule PublishIntoNewPocket
     )
     ensures: queue.next_position = record_position + 1
+    ensures: Published(
+        pocket_key: pocket_key,
+        record_key: record_key,
+        outcome: PublishOutcome.created
+    )
 }
 
@@ -386,4 +417,9 @@ rule PublishNewKey
     ensures: queue.next_position = position + 1
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: Published(
+        pocket_key: pocket_key,
+        record_key: record_key,
+        outcome: PublishOutcome.new_key
+    )
 }
 
@@ -415,4 +451,9 @@ rule Supersede
     ensures: record.payload = payload
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: Published(
+        pocket_key: pocket_key,
+        record_key: record_key,
+        outcome: PublishOutcome.superseded
+    )
 }
 
@@ -438,4 +479,9 @@ rule DeferBehindHeldVersion
     ensures: queue.next_position = position + 1
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: Published(
+        pocket_key: pocket_key,
+        record_key: record_key,
+        outcome: PublishOutcome.superseded
+    )
 }
 
@@ -456,4 +502,9 @@ rule DropStalePublish
         expires_at: now + config.superseded_ttl
     )
+    ensures: Published(
+        pocket_key: pocket_key,
+        record_key: record_key,
+        outcome: PublishOutcome.stale
+    )
 }
 
```

**Pull.** The black box that makes an id; `expires_at` in the `Batch` (ruling 1); the claim's
id, its restating `requires` and the `ensures` that records it; and the outcome of open point 7.
`requires: limit >= 1` on `PullClaimsFrontPocket` is the no-claim ruling's guard, which
`tickets/T46-no-claim-without-records.md` lands. It is in the variant so that the three rules
for a consumer with no lease have disjoint guards:

```diff
@@ -493,4 +544,9 @@
 -- count and none when n is not positive. min_by and min are black boxes:
 -- the element with the smallest key, and the smaller of two integers.
+--
+-- new_lease_id(now, last) is a black box: a UUIDv7 (RFC 9562) as its
+-- 128-bit value, above last. Its timestamp is now, and never a second
+-- reading of the clock. Where no id stamped now would be above last, it
+-- is stamped with last's timestamp or the next one; granted_at stays now.
 --
 -- A pull emits Handed for each record of the batch and HoldRecord moves
@@ -526,5 +582,11 @@ rule PullWithinLease
         for record in batch:
             Handed(pocket: pocket, record_key: record.key)
-    ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
+    ensures: Batch(
+        consumer: consumer,
+        lease: lease,
+        pocket: pocket,
+        records: batch,
+        expires_at: now + config.lease_ttl
+    )
 }
 
@@ -532,4 +594,5 @@ rule PullClaimsFrontPocket
     when: Pull(consumer, limit)
     requires: not exists Lease{consumer: consumer, status: active}
+    requires: limit >= 1
     let free = Pockets where status = queued
     requires: free.count > 0
@@ -539,5 +602,10 @@ rule PullClaimsFrontPocket
     requires: pocket.status = queued
     let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
+    let lease_id = new_lease_id(now, queue.last_lease_id)
+    -- Restates new_lease_id: the id it gives is above the last id
+    -- granted, so this cannot fail.
+    requires: lease_id > queue.last_lease_id
     ensures: Lease.created(
+        id: lease_id,
         pocket: pocket,
         consumer: consumer,
@@ -547,4 +615,5 @@ rule PullClaimsFrontPocket
     )
     ensures: pocket.status = leased
+    ensures: queue.last_lease_id = lease_id
     ensures:
         for record in batch:
@@ -552,7 +621,8 @@ rule PullClaimsFrontPocket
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
@@ -574,7 +644,15 @@ rule PullFindsNoPocket
     when: Pull(consumer, limit)
     requires: not exists Lease{consumer: consumer, status: active}
+    requires: limit >= 1
     let free = Pockets where status = queued
     requires: free.count = 0
     ensures: NoPocketAvailable(consumer: consumer)
+}
+
+rule PullClaimsNothing {
+    when: Pull(consumer, limit)
+    requires: not exists Lease{consumer: consumer, status: active}
+    requires: limit < 1
+    ensures: NothingClaimed(consumer: consumer)
 }
 
```

**Ack and nack**, by id and looked up, with `Marked` from all four mark rules:

```diff
@@ -604,5 +682,7 @@
 
 rule AckMarksRecord {
-    when: Ack(consumer, lease, record_key)
+    when: Ack(consumer, lease_id, record_key)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -615,8 +695,16 @@ rule AckMarksRecord
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = acked
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 
 rule AckRepeats {
-    when: Ack(consumer, lease, record_key)
+    when: Ack(consumer, lease_id, record_key)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -627,8 +715,16 @@ rule AckRepeats
     requires: record.mark = acked
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 
 rule NackMarksRecord {
-    when: Nack(consumer, lease, record_key)
+    when: Nack(consumer, lease_id, record_key)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -642,8 +738,16 @@ rule NackMarksRecord
     ensures: record.mark = nacked
     ensures: record.nacked_at = now
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 
 rule NackRepeats {
-    when: Nack(consumer, lease, record_key)
+    when: Nack(consumer, lease_id, record_key)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -654,4 +758,10 @@ rule NackRepeats
     requires: record.mark = nacked
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: Marked(
+        consumer: consumer,
+        lease: lease,
+        record_key: record_key,
+        expires_at: now + config.lease_ttl
+    )
 }
 
```

**Renew and release**, by id and looked up, with `Renewed` and `Released`:

```diff
@@ -664,12 +774,17 @@
 
 rule Renew {
-    when: Renew(consumer, lease)
+    when: Renew(consumer, lease_id)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: Renewed(consumer: consumer, lease: lease, expires_at: now + config.lease_ttl)
 }
 
 rule ReleaseRequeuesPocket {
-    when: Release(consumer, lease)
+    when: Release(consumer, lease_id)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -689,4 +804,5 @@ rule ReleaseRequeuesPocket
     ensures: pocket.consecutive_expiries = 0
     ensures: queue.next_position = position + 1
+    ensures: Released(consumer: consumer, lease: lease, pocket: PocketFate.queued)
 }
 
@@ -695,5 +811,7 @@
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
-    when: Release(consumer, lease)
+    when: Release(consumer, lease_id)
+    let lease = Lease{id: lease_id}
+    requires: exists lease
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -710,4 +828,5 @@ rule ReleaseIdlesEmptyPocket
     ensures: pocket.position = null
     ensures: pocket.consecutive_expiries = 0
+    ensures: Released(consumer: consumer, lease: lease, pocket: PocketFate.idle)
 }
 
```

**The two invariants over the leases that are kept:**

```diff
@@ -1023,4 +1142,18 @@
 }
 
+-- Over the leases that are kept. That an id is never given to a second
+-- lease, kept or forgotten, is the LeaseIdsNeverReused guarantee.
+invariant UniqueLeaseId {
+    for a in Leases:
+        for b in Leases:
+            a != b implies a.id != b.id
+}
+
+-- Over the leases that are kept: none has an id above the last granted.
+invariant LeaseIdsBelowLast {
+    for l in Leases:
+        l.id <= queue.last_lease_id
+}
+
 invariant OnePocketPerKey {
     for a in Pockets:
```

**The publish's refusals**, as a guarantee on the `Publishing` surface. The line for
`RankOutOfRange` needs the bound `tickets/T48-bound-rank-to-signed-64-bit.md` lands; the
refusals ticket, T52 (`tickets/T52-refusals.md`), writes the guarantee so that whichever of the
two lands second adds that line:

```diff
@@ -1132,4 +1265,13 @@ surface Publishing
         -- question 3.
 
+    @guarantee PublishRefusals
+        -- A publish no rule accepts is refused and changes nothing. The
+        -- refusals are checked in this order and the first that applies
+        -- is the one the caller is told. RankOutOfRange: the publish's
+        -- rank is outside the range a rank may take. EqualRank: the
+        -- pocket has a record for the key and the publish's rank equals
+        -- its rank. A refusal tells the caller its name and what the
+        -- caller sent, and nothing else.
+
     @guarantee EveryDropIsVisible
         -- A version leaves its pocket in one of three ways, and nothing
```

**The `Consuming` surface:** the id in the lease view, the four lease actions provided for any
id, and two guarantees, one for "never reused" and one for the lease actions' refusals:

```diff
@@ -1164,4 +1306,5 @@ surface Consuming
     exposes:
         for lease in leases:
+            lease.id
             lease.pocket.key
             lease.expires_at
@@ -1175,9 +1318,8 @@ surface Consuming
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
 
     @guarantee ExclusivePocket
@@ -1190,4 +1332,22 @@
         -- active and the consumer's; one naming an ended lease is rejected
         -- rather than landing on a successor lease over the same pocket.
+
+    @guarantee LeaseIdsNeverReused
+        -- A lease's id is given to no other lease for the deployment's
+        -- life, whether the first lease is active, ended or forgotten.
+        -- Ids only rise: each lease's id is above the id of the lease
+        -- granted before it.
+
+    @guarantee LeaseActionRefusals
+        -- An ack, nack, renew or release no rule accepts is refused and
+        -- changes nothing. The refusals are checked in this order and
+        -- the first that applies is the one the caller is told.
+        -- LeaseNotActive: no active lease has the id. LeaseNotYours: an
+        -- active lease has the id and it is another consumer's.
+        -- RecordNotHeld, of an ack or a nack: the lease's pocket holds no
+        -- record for the key in its held set. MarkConflict, of an ack or
+        -- a nack: the record is held and carries the other mark. A
+        -- refusal tells the caller its name and what the caller sent,
+        -- and nothing else of a lease.
 
     @guarantee OldestFirst
```

**The start rule** has no excerpt. The rule, its trigger and the surface that provides it are
`tickets/T47-start-rule-and-config-bounds.md`'s, and no surface provides a start trigger until
T47 lands. The guarantee that ticket writes says, in substance: a start whose config breaks one
or more of its bounds is refused as `ConfigRefused` and no queue is made; the refusal lists
every bound the config breaks, in the order the module declares them. The start rule also gives
`last_lease_id` its first value, 0 (consequence 3). T47 puts to the maintainer whether a surface
provides the start trigger at all; where the refusal is stated if none does is not ruled here.

### What the draft adds to the obligations

`allium plan` reports 17 obligations beyond the module's 242. It numbers a rule's `rule-failure`
obligations by the position of each `requires` in the rule. So an added `requires` adds one to
the rule's count and moves the id of every `requires` after it:

- **`requires: exists lease`** is the first `requires` of each of the seven lease rules. It
  takes `.1`, and each id the rule had moves up one. `AckMarksRecord`, `AckRepeats`,
  `NackMarksRecord` and `NackRepeats` go from five to six, `Renew` from two to three, and
  `ReleaseRequeuesPocket` and `ReleaseIdlesEmptyPocket` from four to five.
- **`requires: limit >= 1`** is the second `requires` of `PullClaimsFrontPocket` and of
  `PullFindsNoPocket`, and takes `.2` in each. The `requires` that restates `new_lease_id` is
  `PullClaimsFrontPocket`'s fifth. `PullClaimsFrontPocket` goes from three to five and
  `PullFindsNoPocket` from two to three.
- **New ids:** `rule-success.PullClaimsNothing`, with `rule-failure.PullClaimsNothing.1` and
  `.2`; `invariant.UniqueLeaseId` and `invariant.LeaseIdsBelowLast`;
  `enum-comparable.PublishOutcome` and `enum-comparable.PocketFate`.

The Rust tests tag an obligation by its id, in comments such as
`// obligation: rule-failure.AckMarksRecord.2` (`crates/libpachinko/tests/queue/settle.rs`). The
tags of these nine rules are therefore renumbered by the ticket whose `requires` moves them: the
refusals ticket, T52 (`tickets/T52-refusals.md`), for `exists lease` in the seven lease rules,
and `tickets/T46-no-claim-without-records.md` for `limit >= 1` in the two Pull rules. The
restating `requires` that the lease-id ticket, T50 (`tickets/T50-lease-id.md`), adds is
`PullClaimsFrontPocket`'s last, so it moves no existing tag and adds one id.

The four answers and the three guarantees add none: an emission is not an obligation of its
own, and a guarantee has no checker id and is tagged by name.

One of the module's 242 depends on where a line of the draft sits. T49 gave the module
`when-set.PullClaimsFrontPocket.Pocket.position`, which the pinned planner reports with a
`source_state` of `unknown`. With `ensures: queue.last_lease_id = lease_id` placed before
`ensures: pocket.status = leased` in `PullClaimsFrontPocket`, the planner stops reporting that
obligation and the variant's total is 258; placed after it, as the draft has it, the obligation
stays. The reference defines no order between the clauses of one rule (open point 6), so
this is a property of the pinned planner and not of the language. T50
(`tickets/T50-lease-id.md`), which lands that `ensures`, checks the obligation with
`just plan-spec pachinko`.

### What the draft chose that no answer fixes

The answers fix the names of the seven refusals, of the four answers and of `NothingClaimed`,
and the consequences name `last_lease_id`. The draft had to name more so that it could be
checked. These names are the draft's, and the ticket that lands each may change it:

- the enums `PublishOutcome` and `PocketFate`, which are the Rust's type names;
- the guarantees `PublishRefusals`, `LeaseActionRefusals` and `LeaseIdsNeverReused`;
- the invariants `UniqueLeaseId` and `LeaseIdsBelowLast`;
- the rule `PullClaimsNothing`;
- the black box `new_lease_id`.

The parameter lists are the draft's too, and no answer fixes them. The rule confirmed under
point 3 beside the nine says an answer or a refusal "names the caller and the arguments it
answers". No answer says whether "the arguments it answers" is every argument of the trigger or
only those that tell which action is answered. The draft took the second reading without
asking:

- `Published` names the pocket key, the record key and the outcome, and not the rank or the
  payload.
- `Batch`, `NoPocketAvailable` and `NothingClaimed` name the consumer and not the `limit`.
- `Renewed`, `Marked` and `Released` name the lease the rule looked up, as `lease: lease`, and
  not the `lease_id` the trigger carries. The lease carries that id.

Which reading holds is not ruled, and this record does not choose. The answers ticket, T51
(`tickets/T51-answers.md`), puts it to the maintainer before it lands an emission, with what
each reading changes. `NothingClaimed` is `tickets/T46-no-claim-without-records.md`'s to land,
and whichever of T46 and T51 lands second brings its list in line with the answer. What a
refusal carries of "what the caller sent" is read the same way and waits on the same answer;
the refusals ticket, T52 (`tickets/T52-refusals.md`), reads it.

The caller is not part of what is open. The same rule has an answer name the caller, under
either reading of "the arguments it answers". The draft was written on the module as it
stands, whose `Publish` still binds a publisher, and the drafted `Published` names none. There
the draft falls short of the confirmed rule: while `Publish` takes a publisher, the caller of a
publish is that publisher. `tickets/T45-drop-joining.md` removes the argument, and a publish
then has no caller to name. So if T51 lands before T45, its `Published` names the publisher
beside the drafted arguments, and T45 then takes the publisher out of the five emissions, and
out of the Quint model's answer, with the trigger's argument. If T45 lands first, `Published`
lands as drafted, with no publisher. T45's text predates this record and says it makes "no
change to what an action answers"; bringing it in line is its owner's.

### What the draft leaves as it is

The variant changes no prose it did not have to. Places in the module now say less than the
contract or other than it, and each is its ticket's to reword. Among them:

- `OldestFirst` says a limit that is not positive "yields an empty batch, not an error". That is
  no longer true of a consumer with no lease.
  `tickets/T46-no-claim-without-records.md` rewords it.
- `ActionsNameTheirLease` and the header's Vocabulary entry for a lease say an ack, nack, renew
  or release "carries that lease" or "carry that lease". Under the answer to open point 6 it
  carries the lease's id. The refusals ticket, T52 (`tickets/T52-refusals.md`), re-reads both
  with the lookup.
- The Vocabulary entry for a batch says it is "the lease, the pocket key and zero or more
  records". It now carries the lease's `expires_at` too. The answers ticket, T51
  (`tickets/T51-answers.md`), rewords it.
- The Publish comment, the comment above `PublishNewKey`, the Ack and nack comment,
  `MarksStandHoweverLeaseEnds` and the Open Questions comment each say "rejected" and name no
  refusal. T52 re-reads them against its guarantees.

### What the green run does not show

The pinned checker cannot vouch for what "The sources" says it does not check. The run shows
that the variant parses and that its triggers are wired. These are by reading, and the
follow-up that lands each shows it by tests:

- **That the guards are disjoint.** For a consumer with no lease the three Pull rules ask
  `limit >= 1` with a pocket queued, `limit >= 1` with none queued, and `limit < 1`. The checker
  reports no overlap where there is one.
- **That the prose is true.** Nothing reads a guarantee's body or a comment: the names of the
  refusals, their order and "changes nothing" are checked by tests alone.
- **That a missing lease is refused and is not an error.** The seven by-id rules rest on
  `requires: exists lease` being read before the clauses that read the lease (open point 6).
- **That the black box behaves.** `new_lease_id` is defined by its comment. The reference makes
  a black box deterministic only "for the same inputs within a rule execution" (line 1251); two
  claims differ in the last id they pass, so two claims at one `now` get two ids.
- **That an enum's value is one of the enum's.** The reference ties a literal in an emission to
  an enum through "a declared type on the receiving rule" (line 946), and an answer to a caller
  has no receiving rule. A named enum that nothing references fails `just check-specs`: with the
  values written bare, the pinned checker reported "Value 'PublishOutcome' is declared but not
  referenced elsewhere." So the draft names the enum where it gives the value, as in
  `PublishOutcome.created`. The pinned checker accepts that spelling and counts it as the
  reference. The language reference does not define the spelling, and the checker does not
  check it: a variant that gave `Published` a value the enum does not have passed both recipes.
  The answers ticket, T51, lands the enums and settles the spelling against the checker pinned
  then.

## The answer `tickets/T46-no-claim-without-records.md` waits on

Decided on 2026-12-07, under open point 7. A pull with a limit below 1 by a consumer with no
lease answers `NothingClaimed(consumer)`. T46's step 1 asks five things of this record:

- **Whether the answer is a named refusal or a Pull rule with an answer of its own, and its
  name.** A rule with an answer of its own. The answer is `NothingClaimed`, a successful outcome
  and not a refusal. The name of the rule is not ruled; the draft calls it `PullClaimsNothing`.
- **Whether the pull is answered the same way with no pocket queued.** Yes. The answer is the
  same whether or not a pocket is queued, and `PullFindsNoPocket` gains `requires: limit >= 1`.
- **Where the check sits.** After "the consumer holds an active lease" and before any pocket is
  looked at. The unknown-consumer check stays first while joining exists.
- **The wire form.** 200 `{"outcome": "nothing_claimed"}`.
- **The new titles of S031 and S032.** Not ruled here. T46 puts them to the maintainer.

T46 lands the outcome, with the `OldestFirst` wording.

T46's text was written before this answer. Three things the answer asks of it have no step
there yet, and they are its owner's to add:

- **The second guard.** Its step 4 adds `requires: limit >= 1` to `PullClaimsFrontPocket`
  alone. `PullFindsNoPocket` reads no limit (lines 573 to 578 of the module at `2c55524`), so
  without the same `requires` there a pull with a limit below 1, no lease and nothing queued is
  accepted by that rule and by the new one.
- **The pull with nothing queued.** Its step 5 tests the pull with a pocket queued. No step
  tests or catalogs the same answer with nothing queued.
- **The load generator.** `loadgen/` is not in its Files touched. `loadgen/src/probe.rs` pulls
  with a limit of 0, for a consumer with no lease, in two places: `poll_for_probe`, to claim
  the probe pocket, and `drain`, to check that no pocket is still queued. `Client::pull` in
  `loadgen/src/client.rs` accepts the outcomes `batch` and `no_pocket` and refuses any other.
  Under this answer neither pull claims a pocket or says whether one is queued, and the client
  refuses the new outcome.

## The answer `tickets/T47-start-rule-and-config-bounds.md` waits on

Decided on 2026-12-07, under open points 8 and 6. The start rule's refusal has one name,
`ConfigRefused`, and it lists every bound the config breaks, in the order the module declares
them. It is stated as a `@guarantee` on the surface T47 gives the start trigger, and the bounds
it lists take the names T47's rule gives its `requires`. The start rule also gives
`last_lease_id` its first value, 0; whichever of T47 and the lease-id ticket, T50
(`tickets/T50-lease-id.md`), lands second writes that line. T47's text was written before this
answer and does not mention `last_lease_id`: its step 4 changes `entity Queue` "only as
authorised". T50's step 3 writes the line if T47 has merged. If T50 lands first, the line is
T47's owner's to add to T47.

The rule itself stays T47's, with the questions T47 lists for the maintainer: whether a surface
provides the start trigger, whether the Rust's compile-time exclusion of a negative TTL
satisfies the rule, and where the refusal has to be observable under its name.

## The answer `tickets/T48-bound-rank-to-signed-64-bit.md` waits on

Decided on 2026-12-07, under point 2 beside the nine. The refusal of a rank out of range is
`RankOutOfRange`. It is first among a publish's refusals, and it comes before the
unknown-publisher check while joining exists. The wire stays 400 `bad_request`, and on the batch
route one such row refuses the whole batch. In the module it is a line of the publish's
guarantee on the `Publishing` surface (open point 6); T48 and the refusals ticket, T52, each
write their part, and whichever lands second adds the line. T48 lands the bound and the refusal.

T48's Files touched lists `double/pachinko_double/queue.py` as conditional, "only if T43 orders
rank validation before publisher identity while joining still exists". Row 6 of the wire table
does, so the condition holds. T48's steps and acceptance criteria ask for the check "before any
success rule" and do not name the publisher check; that is its owner's to add.

## Decision

The four rulings of 2026-11-24 stand as stated under "The rulings". On 2026-12-07 the maintainer
answered the nine open points and the seven points beside them, and the caller contract is the
one stated under "The contract as decided":

- **What each trigger answers.** A publish answers one of `created`, `new_key`, `superseded` and
  `stale`. A pull answers a `Batch` with its lease and the lease's `expires_at`,
  `NoPocketAvailable`, or `NothingClaimed` for a limit below 1 with no lease. A renew, an ack
  and a nack answer the lease's `expires_at`, an ack and a nack alike and a repeat like a first
  mark. A release answers the pocket's fate, `queued` or `idle`, and the Rust's return value and
  the wire's reply carry the lease's id with it.
- **The lease's id.** A UUIDv7 whose timestamp is the claim's `now`, stepped to the last id's
  timestamp or the next where no id stamped `now` would be above the last. Ids only rise, the
  queue keeps the last id granted, and "never reused" stands as worded. The id stays behind
  `LeaseIds`, which is handed `now`. On the wire it is hyphenated lower case; in the module it
  is an `Integer`. An ended lease may be forgotten once the outcome that ends it is over.
- **The named refusals and their order.** `ConfigRefused` of the start rule; `RankOutOfRange`,
  then `EqualRank`, of a publish; `LeaseNotActive`, then `LeaseNotYours`, of every lease action;
  then `RecordNotHeld`, then `MarkConflict`, of an ack or a nack. A pull has none. Note of
  2026-12-15: [decision 0030](0030-record-names-and-put-route.md) inserts `InvalidRecordName`
  between `RankOutOfRange` and `EqualRank` on publish and carries `pocket_key` on ack and nack
  under `RecordNotHeld`.
- **How the module states them.** An answer is an emission. A refusal is named and ordered in a
  `@guarantee` on the surface that provides the trigger. A lease action carries the lease's id,
  and the rule looks the lease up.
- **What each carries.** In the module an answer or a refusal names the caller and the
  arguments it answers. A refusal carries its name and what the caller sent.

This record changes no specification, crate, double or model file. Three follow-up tickets land
the contract, cut by theme: T50 (`tickets/T50-lease-id.md`) the lease's id, T51
(`tickets/T51-answers.md`) the answers and T52 (`tickets/T52-refusals.md`) the refusals. T46, T47
and T48 land the parts they waited for. T53 (`tickets/T53-pockets-as-object-storage.md`)
explores the object-storage note and rules nothing.

## Consequences

**Nothing has moved yet.** Until the follow-ups land, the module and both implementations are
as "What exists today" has them, and they go on differing from this contract and from each
other.

What moves, by layer, and the ticket that carries it. Each of T50 (`tickets/T50-lease-id.md`),
T51 (`tickets/T51-answers.md`) and T52 (`tickets/T52-refusals.md`) moves the module, the Quint
model, the library, the double, the service and the catalog together.

- **The module, `docs/specs/pachinko.allium`.**
  - T50: `Lease.id`, `Queue.last_lease_id`, the black box that makes an id, the two invariants,
    the "never reused" guarantee and the id in the lease view.
  - T51: `Published`, `Renewed`, `Marked`, `Released` and the two enums, and `expires_at` in the
    `Batch`.
  - T52: the lease actions by id, looked up, and the guarantees that name the refusals and
    their order.
  - T46: `NothingClaimed`, the two `requires: limit >= 1` and the `OldestFirst` wording.
  - T47: the start rule and, if the maintainer gives the start trigger a surface, that surface
    and the `ConfigRefused` guarantee on it. Whether one does is T47's question.
  - T48: the rank's bound and the `RankOutOfRange` line.
- **The Quint model, `quint/pachinko.qnt`.**
  - T50: the lease's id, which the model keeps as a list index.
  - T51: what a step hands back, the model's `answer`, for the actions the model has.
  - T52: how the model carries a refusal's name, put to the maintainer first (consequence 7).
- **The Rust library.**
  - T50: `LeaseIds::next` is handed `now`, so a claim reads `now` before it asks for its id;
    `LeaseId`'s text form.
  - T51: ack and nack return `expires_at` and `SettleOutcome` goes; release returns the fate and
    the lease's id.
  - T46: a `PullOutcome` variant for `NothingClaimed`.
  - T47: `ConfigError` reports every broken bound it can be handed, which today is the two
    zero counts. Whether the Rust gains anything for the three TTL bounds is T47's question
    (open point 8).
- **The double.**
  - T50: its `next_id` takes `now`.
  - T51: `publish`, `renew`, `ack`, `nack` and `release` return answers, and its `Batch` carries
    the lease's `expires_at`; ruling 1 gives the renew's answer and the batch's `expires_at`.
  - T52: `LeaseFenced` splits in two, `EqualRankRefused` becomes `EqualRank`, and `MarkConflict`
    stops carrying the mark that stands.
- **The service and [the HTTP API](../reference/http-api.md).**
  - T50: the lease id's text form on every lease route and in every batch, and rows 7 and 8 of
    the wire table.
  - T51: rows 1, 2 and 9.
  - T52: row 3, which stays.
  - T46: row 4.
  - T48: rows 5 and 6.
- **The catalog, [Testing](../reference/testing.md).** Each ticket moves the rows that read
  what it changes: an answer or a refusal, S053, S070 and S084 among them. It also tags the new
  obligations and renumbers the `rule-failure` tags that an added `requires` moves, as "What
  the draft adds to the obligations" sets out.
- **[Decision 0019](0019-service-runtime-tokio-and-http.md).** T50 revises its "Lease ids"
  paragraph.
- **[Decision 0022](0022-quint-model-of-the-queue.md).** Where the tree T50 lands on holds the
  Quint model, T50 revises the sentence that begins "A lease has no such key in the Allium",
  which `Lease.id` makes false, and that record's counts of properties and mutants.
- **`loadgen/`.** It parses the service's replies, so it moves with the service in each ticket
  that changes a reply it reads.

What follows, and what it costs:

- **The wire changes for every client.** The lease id's form changes on every lease route and in
  every batch, the ack and nack replies lose their `outcome` field, and the release reply and
  the lease view gain `lease_id`.
- **Decision 0019's "Lease ids" paragraph is revised.** The UUIDv7 ruling supersedes its
  epoch-and-serial source, and the answer to open point 9 its 32-digit form. Its last sentence,
  "An ended lease leaves the active registry", agrees with ruling 3 and stands.
  `tickets/T42-clock-model.md` and `tickets/T45-drop-joining.md` revise the same record, and
  whichever lands later re-reads the others' merged text.
- **A claim has its `now` before it asks for its id**, in both implementations, the reverse of
  today's order in the Rust. An id's timestamp can then run ahead of `granted_at`, where the
  generator steps ahead.
- **This record reads the answer as needing `now` to keep a calendar meaning.** A UUIDv7's
  timestamp counts milliseconds since the Unix epoch, so the answer that the id's timestamp is
  `now` bears on what `tickets/T42-clock-model.md` decides `now` is. That is a reading (point 1
  beside the nine) and not a ruling. A dated note in that ticket says so. This record does not
  rule on T42's open point and takes no option from it.
- **The names and the order of the refusals live in prose.** Nothing checks a guarantee's body,
  so tests hold the contract's refusals in place, in both implementations.
- **The Quint model has no place for a refusal's name.** It treats a refused step as one no rule
  answers: `UnansweredStepChangesNothing` says such a step "changes nothing and hands nothing
  back". The replays `tickets/T43-caller-contract.md` plans for wait to compare a refusal's
  name and a lease id's value. So T52 puts to the maintainer how the model carries a name before
  it moves the model. [Decision 0022](0022-quint-model-of-the-queue.md) asks the model to move
  with "a rule, an invariant or a guarantee the model has"; it does not model ack, nack or
  renew, and nothing here asks it to start.
- **The double's callers learn what the Rust's and the wire's already do.** With two lease
  refusals a caller learns that an id it does not own names an active lease. The Rust and the
  wire tell the two apart today, as 409 `lease_not_active` and 403 `lease_not_yours`; the
  double's one `LeaseFenced` does not.
- **An ack's answer still does not tell a first mark from a repeat.** No layer tells them apart
  today: the Rust answers `SettleOutcome::Acked` and the wire `acked` for both. What goes is
  the mark's name, which the caller sent, and what comes is the lease's `expires_at`.
- **The double's fencing may stop reading ended leases.** It looks an id up among every lease
  today; under ruling 3 it may keep doing so, and nothing may depend on it: T52 leaves the
  lookup as it is and lets nothing depend on telling an ended lease from an id never issued.
- **A refused equal-rank publish still reads the clock in the Rust** until the follow-up of
  `tickets/T42-clock-model.md` moves that read.
- **No surface provides the start trigger until T47 lands**, so `ConfigRefused` is named here
  and stated nowhere in the module until then.
- **A green check of the draft is weak evidence.** The pinned checker does not report
  overlapping guards, an unresolved literal in an emission or a guarded field read outside a
  `requires`, so each follow-up shows by tests what "What the green run does not show" lists.

Three of these were raised by the second model's read of encoded intent and are stated where
they bear: the Quint model's place for a refusal's name, the surface the start trigger lacks,
and the calendar meaning of `now`.

## What would reopen this

- Authentication of a caller, which changes what a refusal may reveal and whether a consumer id
  can be trusted.
- A write-ahead log and recovery, which has to meet the requirement on lease ids across a
  restart.
- A version of Allium with a construct for a named rejection or an order of checks.
- A second transport, which would test where the line between the specification's refusals and
  the transport's was drawn.
- Joining returning with intent, which brings back refusals this contract leaves out.
- A ruling under `tickets/T42-clock-model.md` that `now` has no calendar meaning. T42 is free
  to make it. This record's reading of the answer on the id's timestamp does not allow for it,
  so the id's timestamp would then be asked again.
- A ruling under `tickets/T47-start-rule-and-config-bounds.md` that no surface provides the
  start trigger, which leaves `ConfigRefused` without the surface its guarantee waits for.

## Related pages

- [`pachinko.allium`](../specs/pachinko.allium), the root module
- [Specifications](../explanation/specifications.md)
- [HTTP API](../reference/http-api.md)
- [Testing](../reference/testing.md)
- [Decision 0003: Effects behind traits](0003-effects-behind-traits.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](0019-service-runtime-tokio-and-http.md)
- [Decision 0020: A held record stays held until its lease ends](0020-held-set-until-lease-ends.md)
- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}](0030-record-names-and-put-route.md)
