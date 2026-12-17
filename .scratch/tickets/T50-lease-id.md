---
id: T50
title: "Land the lease's id through every layer: a UUIDv7 whose ids only rise, behind LeaseIds handed now, hyphenated lower case on the wire (decision 0025, ruled)"
status: done
depends_on: [T43]
parallel_with: []
branch: ticket/t50-lease-id
estimated_size: L
---

# T50: Land the lease's id through every layer: a UUIDv7 whose ids only rise, behind `LeaseIds` handed `now`, hyphenated lower case on the wire (decision 0025, ruled)

## Context

`docs/specs/pachinko.allium` gives a `Lease` no id a caller can present, though every
ack, nack, renew and release names its lease. The Rust library, the service and the
Python double each filled the gap their own way: the Rust with a `u128` behind a
`LeaseIds` trait, an epoch and a serial in the service, and `lease-1`, `lease-2` in the
double. Finding 3 of `double/SPEC-NOTES.md` (notes N05, N15 and N23) asked whether the
specification should declare the id, and what finding 1 left (N24) asked whether an
ended lease has to be kept.

`tickets/T43-caller-contract.md` put both to the maintainer with the rest of the caller
contract, and `docs/decisions/0025-caller-contract.md` records the answers. T43 changed
no specification, crate, double or model file. Three follow-up tickets land the
contract, each through every layer in one change: this one the lease's id,
`tickets/T51-answers.md` what each action answers, and `tickets/T52-refusals.md` the
named refusals and their order. This ticket moves the specification first, the Quint
model in the same change, then the Rust library, the service and its wire, the double
with `double/SPEC-NOTES.md`, and the handbook and the scenario catalog.

Nothing in this ticket re-opens a ruling or an answer. A finding that one is wrong goes
to the maintainer as a question, never into a fix.

### The rulings and the answers this ticket lands

Each is quoted as `docs/decisions/0025-caller-contract.md` and the hand-back notes of
`tickets/T43-caller-contract.md` ("The maintainer's answers (step 5)") record it, read
at commit `1001fc2`. "(Recommended)" in an answer marks the option the executing agent
suggested in the question; the record itself recommended nothing.

The two rulings of 2026-11-24, as the record states them:

- **Ruling 2.** "**A lease has an id in the specification** (finding 3). The id is
  unique for the deployment's life, never reused, and exposed in the `Batch` and in the
  `Consuming` surface's lease view. The id is a UUIDv7."
- **Ruling 3.** "**An ended lease may be forgotten** (what finding 1 left). An
  implementation may forget an ended lease, since an id that matches no active lease is
  refused either way." The ruling of 2026-11-20, recorded under N24, says when: an
  implementation may keep an ended lease or "forget it once the outcome that ends it is
  over".

The answers of 2026-12-07:

| Point of the record | The maintainer's answer | What it fixes here |
| --- | --- | --- |
| Open point 9, the seam | "9.1a. Behind LeaseIds, handed `now` (Recommended)" | The id stays behind the library's `LeaseIds` trait, and `LeaseIds::next` is handed the rule's `now`. The library gains no randomness trait. A claim has its `now` before it asks for its id |
| Open point 9, "never reused" | "9.2b. A count: ids only rise (Recommended)" | Each id granted is above the last, and the queue keeps the last id granted. Nothing else is kept when a lease is forgotten |
| Open point 9, a claim whose id cannot be accepted | "(c) The generator steps ahead" | Not the option suggested. Its text said what it costs: "The source never fails: it stamps the id later than `now`, which RFC 9562 section 6.2 allows. The id's timestamp parts from granted_at, against your answer today." |
| Open point 9, the text form | "9.3a. Hyphenated, lower case only (Recommended)" | On the wire a lease id is the RFC's hex-and-dash form in lower case, 36 characters |
| Open point 9, the id's type in the module | "Integer (Recommended)" | The module types the id `Integer`, the UUID's 128-bit value. The text form is the wire's |
| Point 1 beside the nine | "Yes: the id's timestamp is `now` (Recommended)" | Qualified by answer (c) above; consequence 1 below is how the two read together |
| Point 6 beside the nine | "Stands as worded (Recommended)" | Ruling 2's "unique for the deployment's life, never reused" is a guarantee that something enforces, and not a likelihood |
| Point 7 beside the nine | "A comment on entity Lease (Recommended)" | The module says "may be forgotten" in the comment on `entity Lease` |
| The wire, nine rows | "Confirm; the outcome field goes (Recommended)" | Rows 7 and 8 below |
| The seven consequences | "Confirm all seven (Recommended)" | Consequences 1, 3 and 6 below |

The three consequences this ticket lands, as the question put them:

> 1\. How "(c) the generator steps ahead" reads with "the id's timestamp is `now`": the
> timestamp is the claim's `now` and never a second clock read; where no id stamped
> `now` would be above the last id, it is stamped with the last id's timestamp or the
> next, and `granted_at` stays `now`; a sound source never fails; a source that still
> hands back an id not above the last has broken its contract, which is a defect and
> never a refusal, so the service stops as today and pull has no named refusal.
>
> 3\. `last_lease_id` starts at 0; whichever of T47 and the lease-id ticket lands second
> writes that line.
>
> 6\. Left to the lease-id ticket: the shape of `LeaseIds::next` beyond being handed
> `now`, and the counter layout.

The record says what "the service stops as today" names: "the behaviour of the queue's
owner in `actor.rs`": "the owner stops, and that pull is never answered". The lease-id
ticket is this one.

The two rows of the wire table this ticket lands, as the question put them:

> 7\. The lease view gains a `lease_id` field.
>
> 8\. A well-formed lease id that is not a version 7 UUID is looked up like any other
> and answered 409 `lease_not_active`.

Beside the rows, the record states: "the lease id's text form changes on every lease
route and in every batch". Its example of the form is
`017f22e2-79b0-7cc3-98c4-dc0c0c07398f`. "The service sends lower case, and the lease
routes refuse upper or mixed case, and any other shape, with 400 `bad_request`, as they
refuse a malformed id today. The routes check the shape and not the version".

What the record leaves to this ticket, and to nobody else:

- Under open point 9: "Today the Rust refuses a claim whose id is still active
  (`LeaseIdError::StillActive`) and a source with no id left
  (`LeaseIdError::Exhausted`). A sound source reaches neither. Which of the two stays,
  and where the check that catches a source that broke its contract lives, is not ruled
  by name: it goes with the shape of `LeaseIds::next`, which consequence 6 leaves to
  T50." Step 5 decides it.
- Under "The lease's id, its sources and its text form": "Which of RFC 9562 section
  6.2's counter layouts fills the 74 bits is left to T50." Step 6 decides it.
- Under "Consequences": "T50 revises its "Lease ids" paragraph", of
  `docs/decisions/0019-service-runtime-tokio-and-http.md`. "The UUIDv7 ruling supersedes
  its epoch-and-serial source, and the answer to open point 9 its 32-digit form. Its
  last sentence, "An ended lease leaves the active registry", agrees with ruling 3 and
  stands. `tickets/T42-clock-model.md` and `tickets/T45-drop-joining.md` revise the same
  record, and whichever lands later re-reads the others' merged text."

### Three readings that are not rulings

The page the maintainer saw beside the question on the seven consequences showed the
first of them with three clauses that the confirmed text, quoted above, does not carry.
T43's hand-back says so, and that "The three clauses are the executor's reading, and the
lease-id ticket states them as such". They are the reading of T43's executor, to be
confirmed against the record at step 2. They are not rulings:

1. The stepping happens when "the clock is behind the last id's timestamp, or the
   counter for that millisecond is full".
2. "Stepping an id's timestamp does not advance the queue's time".
3. "the library's check catches" a source that hands back an id not above the last.

The second agrees with the confirmed text, "`granted_at` stays `now`". The first agrees
with it, "where no id stamped `now` would be above the last id", only where a full
counter leaves no higher version 7 value at that timestamp. Where bits follow the
counter and are below their largest value, a higher value with the same timestamp
exists, and a layout that steps then goes by the reading and not by the confirmed
words. Whether those words allow it is not ruled, and step 6's stop asks before a
layout relies on it. The third touches the question the
record leaves open by name, where the check lives. Step 5 keeps the queue's own check,
which the drafted claim rule restates and without which a library that accepts any
source catches nothing, and sets out whether the source checks too. The second is about
the queue's time, which is T42's: the dated note from T43 in
`tickets/T42-clock-model.md` names it as T43's executor's reading and says of T42's
follow-up that it "confirms it or corrects it".

### The specification text

The record drafted the whole contract as one variant of `docs/specs/pachinko.allium`
and ran `just check-specs` and `just analyse-specs` on it under Allium 3.6.1, at commit
`1fdeee1` and, rebuilt on the module that holds
`tickets/T49-pocket-position-when-active.md`, again at `2c55524`, uncommitted, with no
diagnostics and no findings either time. Its hunks mix the three follow-ups and T46. The
part below is this ticket's alone, cut from the hunks of the second run. It was never
checked alone: step 3 is the first run of it. Apply it by hand against the module as
merged, and not with `git apply`.

`Queue.last_lease_id`, and `Lease.id` with the comment that says the id is a UUIDv7 and
that an ended lease may be forgotten:

```diff
 entity Queue {
     next_position: Integer
+    -- The id of the lease granted last, as a number. Every lease granted
+    -- after it takes an id above it, so no id is given twice, whether or
+    -- not the lease that had it is still kept.
+    last_lease_id: Integer
 }
```

```diff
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

The black box, in the Pull comment, after the sentence on `min_by` and `min`:

```diff
 -- the element with the smallest key, and the smaller of two integers.
+--
+-- new_lease_id(now, last) is a black box: a UUIDv7 (RFC 9562) as its
+-- 128-bit value, above last. Its timestamp is now, and never a second
+-- reading of the clock. Where no id stamped now would be above last, it
+-- is stamped with last's timestamp or the next one; granted_at stays now.
 --
 -- A pull emits Handed for each record of the batch and HoldRecord moves
```

`PullClaimsFrontPocket`: the id, the `requires` that restates the black box, the
`ensures` that records the id, and the lease the `Batch` names:

```diff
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
         status: active,
         granted_at: now,
         expires_at: now + config.lease_ttl
     )
     ensures: pocket.status = leased
+    ensures: queue.last_lease_id = lease_id
     ensures:
         for record in batch:
             Handed(pocket: pocket, record_key: record.key)
     ensures: Batch(
         consumer: consumer,
-        lease: Lease{pocket: pocket, consumer: consumer, status: active},
+        lease: Lease{id: lease_id},
         pocket: pocket,
         records: batch
     )
```

The two invariants, between `UniqueConsumerId` and `OnePocketPerKey`:

```diff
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
```

The `Consuming` surface: the id in the lease view, and the guarantee, placed after
`ActionsNameTheirLease`:

```diff
     exposes:
         for lease in leases:
+            lease.id
             lease.pocket.key
             lease.expires_at
```

```diff
+    @guarantee LeaseIdsNeverReused
+        -- A lease's id is given to no other lease for the deployment's
+        -- life, whether the first lease is active, ended or forgotten.
+        -- Ids only rise: each lease's id is above the id of the lease
+        -- granted before it.
```

Five things about this text:

- **Where the recording `ensures` sits.** `ensures: queue.last_lease_id = lease_id`
  comes after `ensures: pocket.status = leased`, and not before it. Placed before it,
  the pinned planner stops reporting `when-set.PullClaimsFrontPocket.Pocket.position`,
  an obligation the module has had since T49. See "The obligations".
- **The names are the draft's.** The record says of `UniqueLeaseId`,
  `LeaseIdsBelowLast`, `LeaseIdsNeverReused` and `new_lease_id`: "These names are the
  draft's, and the ticket that lands each may change it". `last_lease_id` is named in
  consequence 3 and stays. This ticket keeps the four unless step 3 finds a reason, and
  the hand-back then says which changed and why.
- **Lines of the same hunks that are not this ticket's.** `expires_at` in the `Batch`
  and the Vocabulary entry for a batch are `tickets/T51-answers.md`'s.
  `requires: limit >= 1` and `PullClaimsNothing` are
  `tickets/T46-no-claim-without-records.md`'s. The lease actions by id, with
  `let lease = Lease{id: lease_id}` and `requires: exists lease`, the surface's
  `provides` outside the loop, and `LeaseActionRefusals` are `tickets/T52-refusals.md`'s.
- **The comment on `entity Lease` runs ahead of this ticket.** It says every ack, nack,
  renew and release "presents" the id, and that an id that names no active lease "is
  refused whether or not its lease is still kept". Both are true of the Rust and of the
  double today. In the module's letter the four actions still bind a `Lease` until
  `tickets/T52-refusals.md` lands the lookup: `ActionsNameTheirLease` still says an
  action "carries that lease", and the header's Vocabulary entry for a lease says the
  same. This ticket lands the comment whole, since it is the text the answer to point 7
  was given on, and the hand-back names the two clauses as waiting on T52's lookup. See
  Open points.
- **`last_lease_id` has no first value in the module unless T47 has merged.** The
  module declares the `Queue` in a `given` block and no rule creates it, so nothing
  gives `next_position` a first value either. See "Where this ticket meets the others".

### The obligations

The record: "`allium plan` reports 259 obligations for it against the module's 242", for
the whole variant at `2c55524`, and "It numbers a rule's `rule-failure` obligations by
the position of each `requires` in the rule. So an added `requires` adds one to the
rule's count and moves the id of every `requires` after it". By the record's own
breakdown three of the 17 are this ticket's: the restating `requires`,
`invariant.UniqueLeaseId` and `invariant.LeaseIdsBelowLast`. The guarantee adds none: "a
guarantee has no checker id and is tagged by name", as
`// obligation: guarantee.LeaseIdsNeverReused`.

The record says the tags are renumbered "by the ticket whose `requires` moves them", and
that this ticket's restating `requires` moves none. Read against the tree at `2c55524`,
the rule has three `requires` today, and its `rule-failure` tags are:

| Tag | File and line |
| --- | --- |
| `rule-failure.PullClaimsFrontPocket.1` | `crates/libpachinko/tests/queue/lease.rs` line 92; `crates/libpachinko/tests/queue/pull.rs` line 174 |
| `rule-failure.PullClaimsFrontPocket.2` | `crates/libpachinko/tests/queue/pull.rs` line 153; `crates/libpachinko/tests/queue/expiry.rs` line 420 |
| `rule-failure.PullClaimsFrontPocket.3` | `crates/libpachinko/tests/queue/pull.rs` line 267 |

The restating `requires` is the rule's last. So it moves none of these three and adds
one id: `.4` on a module without T46's `requires: limit >= 1`, and `.5` on one with it,
where T46 has already moved `.2` and `.3` up by one. That is a reading of the record's
numbering rule. The pinned planner agreed when this ticket was written, on two inputs
that can each be built again: the module at `2c55524` with the lines under "The
specification text" and nothing else, for which it reports 245 obligations against the
module's 242 and adds `.4`; and the same with a `requires: limit >= 1` also added to
`PullClaimsFrontPocket` above the restating `requires`, for which it adds `.4` and
`.5`. Both figures are of that commit alone. On the tree this ticket lands on, the
check is `just plan-spec pachinko` at step 3, and a figure there that differs is
reported and not corrected to these. If T46
lands after this ticket, T46 moves this ticket's new tag with the two others. The
double carries no `// obligation:` tag.

One obligation the module already has can be lost by this ticket's text.
`when-set.PullClaimsFrontPocket.Pocket.position` came with T49 and is tagged in
`crates/libpachinko/tests/queue/expiry.rs` (line 172). At `2c55524` the pinned planner
reports it, for the record's whole variant (259 obligations) and for this ticket's lines
alone (245), only while `ensures: queue.last_lease_id = lease_id` comes after
`ensures: pocket.status = leased`; with the two lines the other way round it reports 258
and 244, and that id is the one missing.
The record says the reference defines no order between the clauses of one rule, so the
order is kept for the planner's sake alone. Step 3 checks that the id is still
in `just plan-spec pachinko`'s output, and a planner pinned later may behave otherwise.

Two more tags sit on tests step 5 may rewrite: `rule-success.PullWithinLease` on
`an_exhausted_source_refuses_only_a_claim_and_the_refusal_changes_nothing`
(`crates/libpachinko/tests/queue/pull.rs` line 383) and `rule-success.PullFindsNoPocket`
on `a_pull_that_finds_no_pocket_draws_no_lease_id` (line 416). Each has another home
in `crates/` (lines 173 and 152 of the same file among them), so neither id is lost if
its test goes; the Verification's last tag check shows it.

### What exists today

Written at commit `1001fc2`, whose module, crates, double, model, `loadgen/` and
reference pages were those of `e3744d1`, the commit the record's "What exists today"
was first read at. Re-read at `2c55524`, after the base was merged in, for every file
that merge changed: it brought `tickets/T49-pocket-position-when-active.md`, which has
landed, and decision 0024. The line numbers of those files are that tree's. Re-read each
at step 2: other tickets land between this one's writing and its running, so every line
number is approximate.

The specification, `docs/specs/pachinko.allium`:

- `entity Queue { next_position: Integer }`, lines 109 to 111. The `given` block, lines
  94 to 96, binds `queue: Queue`; no rule creates a `Queue`.
- `entity Lease`, lines 261 to 282: `pocket`, `consumer`, `status`, `granted_at`,
  `expires_at`, `ended_at`. No id, and no comment above it.
- The Pull comment, lines 490 to 502, which defines the black boxes `oldest`, `min_by`
  and `min`, and says of `PullClaimsFrontPocket` that "its emission looks the lease up,
  which reads the resulting state". That stays true of `Lease{id: lease_id}`.
- `PullClaimsFrontPocket`, lines 531 to 558, with three `requires` (lines 533, 535 and
  539). Its `Batch` names `lease: Lease{pocket: pocket, consumer: consumer, status:
  active}`.
- The `Consuming` surface, from line 1158: `exposes` lists `lease.pocket.key`,
  `lease.expires_at` and the held records, and no id; `provides` offers the four lease
  actions inside `for lease in leases:`.
- The page `docs/reference/testing.md` counts "all 35 invariants"; this ticket adds
  two.

The library, `crates/libpachinko/`:

- `src/lease_ids.rs`: `pub trait LeaseIds: Clone + Debug + Send + Sync + 'static` with
  `fn next(&self) -> Result<LeaseId, LeaseIdError>;` (line 45). It is given no time. The
  fake, `CountingLeaseIds`, counts 1, 2, 3 over an `Arc<AtomicU64>` and answers
  `LeaseIdError::Exhausted` after `u64::MAX`; clones share the counter.
- `src/ids.rs`: `pub struct LeaseId(u128)` (line 304) with `from_u128` and `as_u128`,
  deriving `PartialOrd` and `Ord`. Its `Display` is `{:032x}` (line 332), its `FromStr`
  accepts exactly 32 lower-case hexadecimal digits, and the one parse error is
  `ParseLeaseIdError::NotThirtyTwoHexDigits`. Its doc comment says the high 64 bits are
  "the source's epoch" and the low 64 "its serial".
- `src/error.rs`: `LeaseIdError` (line 116) with `Exhausted` and `StillActive(LeaseId)`;
  `PullError::LeaseId` carries one.
- `src/queue.rs`: `Queue<R, C, L>` holds `lease_ids: L` and `latest: Timestamp`, and no
  last id. `fn now(&mut self)` (line 276) is
  `self.latest = self.latest.max(self.clock.now())`. The doc comment at line 54 says of
  two queues built over clones that "a shared [`CountingLeaseIds`] keeps counting for
  both".
- `src/queue/pull.rs`, `claim_front_pocket`: the id is drawn at line 99
  (`let lease = self.lease_ids.next()?;`), checked against the active leases at line 100
  (`if self.leases.is_active(lease)`), and `now` is read after both, at line 108
  (`let granted_at = self.now();`).
- `src/queue/leases.rs`: the registry holds the active leases only; `grant` (line 47)
  inserts under the id, so `is_active` is what stops a repeated id from overwriting an
  active lease. A repeat of an ended lease's id is not caught.
- `src/queue/types.rs`: `LeaseView { pocket_key, expires_at, records }` (line 119), no
  id. `src/queue/inspect.rs`: `Snapshot` (line 73) carries `next_position` and
  `leases`, and no last id.
- `src/timestamp.rs`: `Timestamp` wraps a `u64`, "milliseconds since the Unix epoch". A
  UUIDv7's timestamp field is 48 bits.
- `tests/queue/pull.rs`: S027 asserts `batch.lease == LeaseId::from_u128(1)` (line 55).
  The sources `OneId` and `RepeatsOne` (lines 316 to 357) implement today's `next`, and
  three tests use them: the two named under "The obligations" and
  `a_claim_refused_for_a_still_active_id_changes_nothing` (line 429).
- `tests/queue/lease.rs` line 359 and `tests/queue/settle.rs` lines 117 and 360 build
  ids no pull issued with `LeaseId::from_u128(42)` and `from_u128(99)`, in the tests of
  S070's neighbour `an_unknown_consumer_is_refused_before_any_lease_guard`, S042 and
  S049. `tests/queue/walk.rs` `never_issued` (line 234) picks the smallest `u128` no
  pull has handed out, and `tests/queue/walk/model.rs` line 365 answers a claim with
  `LeaseId::from_u128(0)`. How the walk compares that placeholder with the queue's id
  was not read: step 2 reads it.
- `tests/queue/lease.rs` holds S076 (line 367) and `tests/queue/settle.rs` S090 (line
  459), the two rows on the lease view.

The service, `crates/pachinko/`:

- `src/lease_ids.rs`: `EpochSerialLeaseIds`, an epoch from `getrandom::u64()` in the
  high 64 bits and a serial from 1 in the low 64, behind an `Arc<AtomicU64>`. `new()`
  answers `ServeError::RandomSource` when the draw fails, and the doc comment says the
  service "refuses to start rather than fall back to a guessable epoch". Its unit tests:
  `two_ids_differ_and_share_the_epoch`, `the_wire_form_is_32_hex_digits`,
  `the_last_serial_is_issued_once_and_leaves_the_source_exhausted` and
  `a_failed_random_source_refuses_to_start`. `starting_at` is its test-only constructor.
- `src/actor.rs`: `ServiceQueue` is
  `Queue<MemoryRecords, SystemClock, EpochSerialLeaseIds>` (line 50), concrete over the
  real source. Line 531 turns `Err(PullError::LeaseId(_))` into
  `Err(ServeError::LeaseIdsExhausted)`, which stops the owner. Three tests reach it
  through `EpochSerialLeaseIds::starting_at(u64::MAX)` (lines 713, 728 and 749).
- `src/error.rs` line 84: `ServeError::LeaseIdsExhausted`, "the lease-id serial is
  exhausted; no new lease can be granted".
- `src/http.rs` sends a batch's id with `lease.to_string()` (line 468), and
  `src/http/leases.rs` parses the path's id in `fn lease_id` (line 65). So the wire's
  form is `LeaseId`'s `Display` and `FromStr`. `src/http/lease_read.rs`: `LeaseReply`
  has `pocket_key`, `expires_at` and `records` (lines 50 to 54), and no `lease_id`.
  The unit tests of `src/http.rs` build lease paths from a 32-digit id (line 739).
- `crates/pachinko/Cargo.toml` line 29: `getrandom`, with its decision-0007 note in
  the workspace manifest. `src/lease_ids.rs` is the crate's one use of it that was
  found; step 6 confirms.
- `tests/http.rs`: S028's driver `limit_pages` asserts `lease_id.len() == 32` and
  hexadecimal digits (lines 266 to 271). `UNKNOWN_LEASE` (line 391) is 32 digits and
  feeds the refusal tests. `malformed_lease_ids` (line 658), with no scenario tag, sends
  `"xyz"`, the upper-case form and a 33-digit id and expects 400 `bad_request`.
  `tests/batch_publish.rs` line 492 posts to a 32-digit lease path and expects 409
  `lease_not_active` for a body at the cap.

The HTTP reference, `docs/reference/http-api.md`:

- Lines 50 to 53, the batch example, and lines 55 to 60, the lease example, which has
  no `lease_id`.
- Lines 65 to 68: "`lease_id` is 32 lower-case hexadecimal digits, and the four lease
  routes name it in their path. The lease read carries no `lease_id`, because the
  specification's `exposes` does not; a consumer keeps the one its batch carried."
- Lines 130 to 132, the order a lease route checks in, which starts "the path's
  `lease_id` parses as 32 lower-case hexadecimal digits (400 `bad_request`, before
  anything reaches the owner)".
- Lines 137 to 147, on a lost batch: the client "never sees the lease id, and the lease
  read does not carry one", and recovers by a pull with `{"limit": 0}`, "which holds
  nothing more but returns the lease id". The first goes false once the lease read
  carries `lease_id`. The second stays true: that pull is inside a lease, and it goes
  on returning the lease id, after `tickets/T46-no-claim-without-records.md` too. The
  lease read becomes a second way to learn the id, and the paragraph says so. T46
  edits the same paragraph.
- Line 267, the `bad_request` row of the error table: "a lease id is not 32 lower-case
  hexadecimal digits".

Other pages that state today's id, its source or its errors: `README.md` line 135 (a
batch with a 32-digit id); `crates/libpachinko/README.md` lines 46 and 145;
`crates/pachinko/README.md` line 7; `docs/reference/api.md` lines 75 to 78;
`docs/explanation/architecture.md` lines 147 to 186 and 273 to 292;
`docs/explanation/tick-order.md` line 28, which says the Rust breaks ties between
leases that expire together by "the numeric `u128` order of `LeaseId`" and that
"`CountingLeaseIds` increases, as does `EpochSerialLeaseIds` within one service
instance"; and `docs/project/terminology.md` line 32, the Lease row.

Decision 0019, `docs/decisions/0019-service-runtime-tokio-and-http.md`, lines 77 to 81:
"**Lease ids.** A `LeaseIds` trait, in PR 39's shape, supplies them, with a counting
fake beside it. The real source draws an epoch once at start from the operating system's
RNG and advances a serial with `checked_add`; the id is sent as an opaque string of 32
hexadecimal digits. The service refuses to start if the RNG fails. An ended lease leaves
the active registry, as in PR 38."

The double, `double/`:

- `pachinko_double/effects.py`: the `LeaseIds` protocol is `def next_id(self) -> str`,
  given no time. `SequentialLeaseIds` gives `lease-1`, `lease-2` and counts its draws in
  `drawn`.
- `pachinko_double/model.py`: `Lease.id: str`, under the docstring "`id` is the
  double's, not the specification's: an action names its lease by it (spec note N05)".
- `pachinko_double/queue.py`: `_State` has `next_position: int = 0` and
  `leases: dict[str, Lease]`, and no last id. `Outcome.draw_lease_id` draws straight
  from the shared source, outside the working copy, and its docstring says "whether a
  draw may survive an outcome that is not committed is PD01's open point".
- `pachinko_double/pull.py` line 174: `id=outcome.draw_lease_id()`, under the comment
  "The lease's id is the double's (N05), drawn here and only here (N15)."
- `pachinko_double/consuming.py` line 40: `LeaseView`, whose docstring says "The surface
  exposes no lease identity, so neither does the view".
- A lease id is typed `str` wherever a trigger, a lookup or a refusal carries one: in
  `pachinko_double/settle.py`, `expiry.py`, `lease_end.py`, `refusals.py`, `pull.py` and
  `queue.py`.
- `pachinko_double/invariants.py`: "Each of the specification's 35 invariants is one
  function here", registered in `REGISTRY`; `double/tests/test_invariants.py` holds "a
  positive control for each of the 35 invariants".
- The literal `lease-1`, `lease-2` or `SequentialLeaseIds` appears in
  `double/README.md`, `double/SPEC-NOTES.md`, `pachinko_double/harness.py`, and in
  `double/tests/`: `fixtures.py`, `test_effects.py`, `test_expiry.py`,
  `test_inspection.py`, `test_interface.py`, `test_invariants.py`, `test_lease_end.py`,
  `test_pull.py` and `test_settle.py`. `test_pull.py` also holds a scratch source that
  gives `scratch-1` (lines 308 to 313). The ports of S027, S076 and S090 are in
  `test_pull.py`, `test_endings.py` and `test_ack_nack.py`.
- `double/SPEC-NOTES.md`: finding 3 "Lands in" T43; N05, N15 and N23 each end with a
  ruling of 2026-11-24 that names T43; N24's last ruling says "Under finding 3 the
  specification is to say that an ended lease may be forgotten and that a lease's id is
  never reused".

The Quint model, `quint/pachinko.qnt`:

- Line 93: "Lease. Its identity is its index in `leases`, the order of granting. An
  ended lease stays in the list, so an action can name one."
  `type Lease = { pocket: str, consumer: str, status: LeaseStatus }`, and the state
  holds `leases: List[Lease]`.
- A claim appends to the list (line 546) and its `Batch` names `state.leases.length()`.
  `StepRelease({ consumer: str, lease: int })` names a lease by index, and the release
  step chooses from the list's indices "and the one index past its end, which stands for
  every lease never issued".
- The header lists under "Not yet modelled": "The clock, every timestamp, the TTLs and
  decay", with QM09 as the ticket that adds them. So the model has no `now` to stamp an
  id with.
- `quint/mutants/` holds nineteen patches, and `quint/verify.txt` one instance,
  `pachinko_walk max-steps=6`. `docs/decisions/0022-quint-model-of-the-queue.md` says
  "A lease has no such key in the Allium, so its identity is the model's own: its index
  in the list, in the order of granting", and counts "forty properties and nineteen
  mutants".
- The tree holds no `quint/traces/`, no `scripts/quint-traces.py`, no
  `crates/libpachinko/tests/queue/walk/replay.rs` or `walk/model/trace.rs`, and no
  `double/tests/test_replay.py`.

`loadgen/`: `loadgen/src/client.rs` reads a batch's `lease_id` as text (line 253) and
puts it in the path of an ack and a release (lines 211 and 222). It never looks inside
the id: its own unit test uses `"lease_id": "l"` (line 289). It does not read the lease
view. So neither the text form nor row 7 is expected to reach it, and `loadgen/` is not
in Files touched. Step 8 confirms by reading and by `just test-loadgen`.

### Where this ticket meets the others

The rule for each pair below: whichever lands second re-reads the other's merged text
and starts from it.

- **`tickets/T51-answers.md`** depends on this ticket. It adds `expires_at` to the
  module's `Batch`, the answers `Published`, `Renewed`, `Marked` and `Released`, and the
  release reply's `lease_id` (row 9 of the wire table). This ticket changes one line of
  the claim's `Batch`, the lease it names, and nothing of what any action answers.
- **`tickets/T52-refusals.md`** depends on this ticket and on T51. It changes the four
  lease actions to carry an id that the rule looks up, which needs `Lease.id`. The
  record gives it `ActionsNameTheirLease` and the Vocabulary entry for a lease to read
  again with the lookup, and the test that a missing id is refused and is not an error.
  In the model this ticket gives a lease its id and leaves a release, and the `Batch` a
  claim hands back, naming the lease by the list's index; T52 moves the release to the
  id, and with it every answer of the model that names a lease. This ticket leaves the
  four actions binding a `Lease` in the module, and its hand-back tells T52 that two
  clauses of the comment on `entity Lease` become true of the module's letter only with
  the lookup.
- **`tickets/T47-start-rule-and-config-bounds.md`** lands the start rule. Consequence 3:
  "`last_lease_id` starts at 0; whichever of T47 and the lease-id ticket lands second
  writes that line." If T47 has merged, this ticket adds the line to the start rule's
  creation of the `Queue`, in the form T47 landed. If it has not, the module has no
  place for a first value and this ticket writes none there; the Rust, the double and
  the model start the last id at 0 all the same, and the hand-back says that T47 owes
  the line. T47's text was written before the answer and does not mention
  `last_lease_id`; the record's section "The answer
  `tickets/T47-start-rule-and-config-bounds.md` waits on" does.
- **`tickets/T46-no-claim-without-records.md`** adds `requires: limit >= 1` to
  `PullClaimsFrontPocket` and a pull that claims nothing. Both tickets edit the claim
  rule and the claim in `queue/pull.rs`, and T46 asserts that a pull with a limit below
  1 draws no lease id. The tag arithmetic is under "The obligations". Both edit the
  lost-batch paragraph of `docs/reference/http-api.md`.
- **`tickets/T45-drop-joining.md`** removes the unknown-consumer check. While joining
  exists, a lease action by a consumer that never joined is answered 404
  `unknown_consumer` before its lease is looked up, so the wire test of row 8 uses a
  consumer that has joined. T45 also revises decision 0019, for the join routes, and
  asks the maintainer which form that revision takes.
- **`tickets/T42-clock-model.md`** owns the clock, and carries a dated note from T43
  (2026-12-07) under "The other tickets". What this ticket owes it:
  - *The claim's order.* The note says "A claim reads `now` before it asks for its id
    ... T43's lease-id follow-up makes that change." This ticket makes it, and pins that
    a claim reads the clock once: the id's timestamp is that reading.
  - *What `now` is.* The record reads "the id's timestamp is `now`" as needing `now` to
    keep a calendar meaning, and says that reading "rules nothing on T42's own open
    point". This ticket builds on `Timestamp` as it is, milliseconds since the Unix
    epoch. If T42's follow-up changes what `now` is before this ticket lands, step 1
    stops and asks.
  - *A refused publish.* The Rust reads the clock before it refuses an equal rank. The
    maintainer left that to T42's follow-up ("option 1. leave it to t42, but be sure to
    add a dated note to t42."), and this ticket does not move that read.
  - *An id ahead of `now`.* A stepped id's timestamp runs ahead of `granted_at`. Whether
    it leaves the queue's held time alone is reading 2 above, which T42's note leaves to
    T42's follow-up to confirm or correct. If that follow-up has merged, this ticket
    does what it says. If it has not, this ticket writes nothing that moves the queue's
    time from an id, pins that with a test marked as resting on the reading, and its
    hand-back tells T42.
  - *Ties between leases.* `docs/explanation/tick-order.md` rests the Rust's order
    among leases that expire together on ids that increase. Ids that only rise keep
    that true; this ticket corrects the sentence's source names and rules nothing on
    the tick's order.
  - *Decision 0019.* T42's follow-up revises it too.
- **`tickets/T39-decide-q2-q6.md`** changes `PullClaimsFrontPocket` for
  `new_pocket_first`, adds an invariant to "today's 35" and numbers new scenarios from
  S094. This ticket adds two invariants and may add scenarios: each takes the catalog's
  next free id as read at step 7, and every count is the count found plus this ticket's.
- **`tickets/T48-bound-rank-to-signed-64-bit.md`** and
  `tickets/T49-pocket-position-when-active.md` change nothing this ticket decides. T49
  has landed, and this ticket starts from its merged text: it edited `fixture.rs`, the
  walk's model and the invariant checks this ticket also edits, and it gave
  `PullClaimsFrontPocket` the obligation "The obligations" warns of.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The module lands and
  passes `just check-specs` and `just analyse-specs` before any test or code.
- **A green check is weak evidence.** The record: the pinned checker does not check
  that "the black box behaves. `new_lease_id` is defined by its comment", nor that a
  comment or a guarantee's prose is true. Tests show both.
- **A gate that cannot fire.** A sound source never hands back an id that is not above
  the last, so no test over a sound source can show the check. The check is shown by a
  source that breaks its contract on purpose, the stepping by a clock set back and by a
  full counter, and "ids only rise" by comparing ids, not by counting draws.
- **Two branches a sound source never takes.** The claim that fails on a broken source
  and the owner that stops on it are both behind `ServiceQueue`, which is concrete over
  the real source. Today's tests reach the stop through
  `EpochSerialLeaseIds::starting_at(u64::MAX)`. Step 5 says how each branch stays under
  test, or coverage falls below 90% (invariant 7).
- **The effects boundary** (invariant 2). The library reads no clock for the id and
  draws no random bit. Composing an id from a timestamp and a count is arithmetic and
  may live in the library; `just effects` is the check.
- **No dependency is added** (invariant 9). A UUIDv7 is composed by hand. If step 6
  leaves `getrandom` unused, its line, its decision-0007 note and its lock entries go,
  and `just deps-unused` shows it.
- **A public surface changes.** `LeaseIds::next`, `LeaseId`'s text form and parse
  error, `LeaseIdError`, `LeaseView` and the service's source all change for a caller.
  `just semver` reports it, both Unreleased sections of `CHANGELOG.md` record it, and
  each new or changed public item keeps invariant 3 and has a doctest.
- **The wire breaks for every client.** A 32-digit id is refused once this lands; the
  option to accept two spellings lost ("9.3b"). Every page and example that shows an id
  moves in the same change.
- **Half a ruling.** The library, the service and the double land together. A library
  that hands `now` to a source the service still builds from an epoch and a serial is a
  defect.
- **The model's cost.** A property added to the model is paid for at every step of
  `just verify-quint`. Time a draft of the model's change before cutting a mutant. A
  bound in `quint/verify.txt` is never lowered; a run that cannot fit stops and asks.
- **The small denominator.** Each new branch has its test.
- **lychee and typos over `tickets/`.** The hand-back writes paths and test names as
  code spans, never as links. A hexadecimal id in prose can trip the spelling gate: the
  record's example id passes it, so reuse that one.

## Goal

A lease has an id in the specification, the Quint model, the library, the service and
the double, and they agree on it. In the module `Lease.id` is an `Integer`, the claim
rule draws it from the black box `new_lease_id(now, queue.last_lease_id)`, restates that
it is above the last id granted and records it in `Queue.last_lease_id`; `UniqueLeaseId`
and `LeaseIdsBelowLast` hold over the leases that are kept; the `Consuming` surface
exposes the id and guarantees `LeaseIdsNeverReused`; and the comment on `entity Lease`
says the id is a UUIDv7 and that an ended lease may be forgotten once the outcome that
ends it is over. In both implementations a claim reads `now` and then asks its source
for an id, the id is a UUIDv7 whose timestamp is that `now` or, where no such id would
be above the last, the last id's timestamp or the next, `granted_at` stays `now`, and
every id granted is above the one before it. A source that breaks that contract is
caught, the claim changes nothing, and the service stops as it does today. On the wire
an id is 36 characters, hyphenated and lower case, on every lease route, in every batch
and in the lease read. The shape of `LeaseIds::next` and the counter layout are chosen
and recorded, and decision 0019's "Lease ids" paragraph is revised.

## Non-goals

- **No write-ahead log and no recovery.** The record: "A write-ahead log and recovery
  are outside this ticket. The requirement a log inherits: a deployment that restarts
  gives no lease an id that an earlier lease of the deployment had." It says the
  requirement "is over every id granted, whether or not its batch reached a caller,
  and it fixes no mechanism". This ticket stores the last id in memory, states the
  requirement in the handbook with what the record says holds until a log exists,
  names no way for a log to meet it, and builds nothing for a restart.
- No named refusal of a pull. A source that breaks its contract is a defect of the
  deployment.
- No randomness trait in the library (option 9.1b lost).
- No change to what any action answers: `expires_at` in the module's `Batch`, the
  answers' names and the release reply's `lease_id` are `tickets/T51-answers.md`'s.
- No lease action by id in the module, no change to the `Consuming` surface's
  `provides`, no refusal's name or order, and no test of a missing id as a refusal:
  those are `tickets/T52-refusals.md`'s. `LeaseNotActive` and `LeaseNotYours` stay as
  they are in the Rust and on the wire, and `LeaseFenced` stays in the double.
- No start rule and no `ConfigRefused` (`tickets/T47-start-rule-and-config-bounds.md`),
  no `limit >= 1` and no `NothingClaimed` (`tickets/T46-no-claim-without-records.md`),
  no removal of joining (`tickets/T45-drop-joining.md`).
- No ruling on what `now` is, on the order of work within a tick, or on the Rust's
  clock read before a refused equal-rank publish (`tickets/T42-clock-model.md`).
- No check of an id's version on the lease routes: a well-formed id that is not a
  version 7 UUID is looked up like any other.
- No ack, nack, renew or clock in the Quint model, and no change to how its release
  names a lease.
- No edit to finished tickets that show a 32-digit id; they record what was true when
  they ran.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | `Queue.last_lease_id` and its comment; the comment on `entity Lease` and `id: Integer`; `new_lease_id` in the Pull comment; in `PullClaimsFrontPocket` the `let`, the restating `requires`, `id:` in `Lease.created`, the recording `ensures` and the lease the `Batch` names; `UniqueLeaseId` and `LeaseIdsBelowLast`; `lease.id` in the `Consuming` surface's `exposes`; `LeaseIdsNeverReused`; the start rule's first value for `last_lease_id`, only if T47 has merged |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt`, at the base or after the closing merge or rebase, and each path only where that tree holds it | The lease's id and the last id granted in the model's state and its start; the claim's branch, guard and effect; `UniqueLeaseId`, `LeaseIdsBelowLast` and `LeaseIdsNeverReused` as properties; the header's "Not yet modelled" line for the id's timestamp; each mutant patch the edit breaks, re-cut, and the new ones; the trace fixtures, regenerated if they exist, with their generator, and in the two replays how each maps a lease and the row of each replay's list that waits for a lease id's value |
| `docs/decisions/0022-quint-model-of-the-queue.md`, `quint/verify.txt` | shared, own lines, on the same condition | The record's sentence on a lease's identity and its counts of properties and mutants; a bound only if it is raised |
| `crates/libpachinko/src/lease_ids.rs`, `ids.rs`, `error.rs`, `queue.rs`, `queue/pull.rs`, `queue/leases.rs`, `queue/types.rs`, `queue/inspect.rs`, `lib.rs` | shared, own lines | `LeaseIds::next` as step 5 shapes it and the fake that builds UUIDv7s; `LeaseId`'s text form, parse error and doc comment; `LeaseIdError` as step 5 decides; the queue's last id and the claim's order; the check on a source; `LeaseView`'s id; the last id in the `testing` snapshot; the table in `lib.rs` |
| `crates/libpachinko/tests/queue/pull.rs`, `lease.rs`, `settle.rs`, `fixture.rs`, `invariants.rs`, `walk.rs`, `walk/model.rs`, and any other file under `tests/` or `benches/` that step 2 finds building a source or an id | shared, own lines | S027, S076 and S090; the tests of a source that breaks its contract, of the stepping and of one clock read per claim; the two invariants' checks and the count of invariants; the walk's model of a claim; the new tags |
| `crates/pachinko/src/lease_ids.rs`, `actor.rs`, `error.rs`, `http.rs`, `http/leases.rs`, `http/lease_read.rs`, `serve.rs`, `lib.rs` | shared, own lines | The real source; the owner's stop; `lease_id` in the lease read; the doc comments and unit tests that state the id's form |
| `crates/pachinko/Cargo.toml`, `Cargo.toml`, `Cargo.lock` | shared, own lines, only if step 6 leaves `getrandom` unused | The dependency, its decision-0007 note and its lock entries, removed; the lock entries by `just lock` (network), which step 6's stop asks for |
| `crates/pachinko/tests/http.rs`, `batch_publish.rs` | shared, own lines | S028's shape assertion; `UNKNOWN_LEASE`; the malformed-id test; the lease read's `lease_id`; row 8; the lease path at the body cap |
| `docs/reference/http-api.md`, `docs/reference/api.md`, `docs/reference/testing.md` | shared, own lines | The id's form, the lease read's `lease_id`, the route order's first check, the lost-batch paragraph and the `bad_request` row; the library's source and errors; the catalog rows, any new row and the counts |
| `docs/explanation/architecture.md`, `docs/explanation/tick-order.md`, `docs/project/terminology.md`, `docs/project/repository-map.md`, `README.md`, `crates/libpachinko/README.md`, `crates/pachinko/README.md` | shared, own lines, each only where step 2 finds a sentence made false | The source, its errors, the id's form in an example, and the requirement a log inherits |
| `docs/decisions/0019-service-runtime-tokio-and-http.md`, and `docs/decisions/README.md` where its index says which record supersedes which | shared, own lines | The revision of the "Lease ids" paragraph |
| `CHANGELOG.md` | shared, own lines | Both Unreleased sections |
| `double/pachinko_double/effects.py`, `model.py`, `queue.py`, `pull.py`, `consuming.py`, `invariants.py`, `harness.py`, `__init__.py`, and any other module there that step 2 finds typing or building a lease id (`settle.py`, `expiry.py`, `lease_end.py` and `refusals.py` type one `str` today) | shared, own lines, if the base holds `double/` | `next_id` handed `now`, and the last id if step 5 chooses so; the source that builds UUIDv7s; `Lease.id` as the specification's; the last id in the state; the claim; the view's id; the two invariants |
| `double/tests/fixtures.py`, `test_effects.py`, `test_pull.py`, `test_endings.py`, `test_ack_nack.py`, `test_expiry.py`, `test_inspection.py`, `test_interface.py`, `test_invariants.py`, `test_lease_end.py`, `test_settle.py`, `test_queue.py`, `test_guide.py`, `test_coverage.py`, and any other test there that step 2 finds building a lease id | shared, own lines, if the base holds `double/` | The ports of S027, S076 and S090; every literal `lease-N`; the source's tests; a positive control for each new invariant; the guide's transcripts; the pinned counts, `INVARIANT_COUNT` and, if step 7 adds a catalog row, `SCENARIO_COUNT` |
| `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/*` | shared, own lines, if the base holds `double/` | The guide's ids and transcripts; finding 3, N05, N15, N23 and N24 marked applied, and the rulings table; a figure or its alt text only if made false |
| `tickets/README.md` | shared, own lines | T50's Status cell |
| `tickets/T50-lease-id.md` | ticket | `status:` and hand-back notes |

## Steps

**A delta from `CONVENTIONS.md` §14.**
The adversarial reviews use Codex with `-m gpt-6.2-sol` at high reasoning effort, in
place of the model `CONVENTIONS.md` §14 prints, by the maintainer's instruction, as the
hand-back of `tickets/T43-caller-contract.md` records under "Deltas from this ticket's
text, by the maintainer's instruction (2026-12-07)".
The command also takes `< /dev/null`, and `-o` names a last-message file that is then
copied to the findings file, since a read-only Codex cannot write one. The checkpoints
are T50-1, T50-2 and T50-3.

0. **The worktree and the baseline.** Create the branch `ticket/t50-lease-id` and its
   worktree from `main`, after T43 has merged (`CONVENTIONS.md` §11). T43 itself ran on
   `origin/quint-spec`, by the maintainer's instruction of 2026-12-07, because that
   branch held `double/` and `quint/pachinko.qnt`. So check first whether `main` holds
   `double/` and `quint/pachinko.qnt`; if it lacks either, **stop and ask** the
   maintainer which base to use, and read `main` in this ticket as the base named. Run
   `just initialize` (network, authorised by this step). Run `just check` before any
   edit and quote its last line as the baseline. A red baseline is a defect of the
   base, not this ticket's work.
1. **Read what merged.** Read, and quote with their paths and commits:
   - `docs/decisions/0025-caller-contract.md`, whole. **Stop** and tell the maintainer
     if it is absent, if its status is not accepted, if
     `tickets/T43-caller-contract.md` is not `status: done`, or if any quotation under
     "The rulings and the answers this ticket lands" differs from the record as merged.
   - Whether T45, T46, T47, T39 and a follow-up of T42 have merged, and what each of
     them and T49, which has landed, changed in `PullClaimsFrontPocket`, `entity Queue`,
     the `given` block, the `Consuming` surface, the claim in `queue/pull.rs`, the
     catalog's counts and next free id, and decision 0019. **Stop and ask** if a merged
     follow-up of T42 changed what `now` is, so that `Timestamp` no longer counts
     milliseconds since the Unix epoch.
   - Whether the tree holds `quint/pachinko.qnt`, `quint/traces/` and either replay.
2. **The plan.** Use the `plan-change` skill. Re-read everything "What exists today"
   names and correct each line number; read how the walk compares its model's lease id
   with the queue's. Find every place that builds a source or a literal id:

   ```sh
   rg -n 'LeaseIds|LeaseIdError|ParseLeaseIdError|from_u128|next_id|lease-[0-9]' \
     crates double loadgen fuzz; echo "exit $?"
   ```

   In the double a lease id is plain text, so read also every place that types one
   `str` or passes a string where a lease id goes, a never-issued id in a test among
   them; the search above does not find those.

   Run the two stale-text searches of Verification once, before any edit: each must
   match, which shows it can. Run `just plan-spec pachinko` and keep its output for
   comparison. Read the three readings under "Three readings that are not rulings"
   against the record as merged, and write for each whether the record states it,
   implies it, is silent on it or contradicts it. Reading 3 is step 5's to set out,
   whatever the record says of it. Reading 2 is T42's follow-up's to confirm: read what
   that follow-up merged, if it has. Reading 1, if the record does not at least imply
   it, is one of the cases of step 6's stop. Write down, before any test:
   the specification lines to change; the tests to change and add; the library, service
   and double changes; each page and note to change.
3. **The specification.** Use the `spec-change` skill. Apply "The specification text"
   to the module as merged. If T47 has merged, add `last_lease_id`'s first value, 0, to
   the start rule's creation of the `Queue`. Leave every line that section lists as
   another ticket's. Run `just check-specs` and `just analyse-specs`, then
   `just plan-spec pachinko`, and list the obligations that appeared or changed id
   against step 2's output: the expected ones are under "The obligations", and a
   difference is reported, not explained away. No id of step 2's output may be missing:
   `when-set.PullClaimsFrontPocket.Pocket.position` is the one "The obligations" says
   the place of the recording `ensures` can lose.
4. **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   the base or after the closing merge or rebase onto `main`: that model is derived
   from this specification and never leads it, so the same change updates it wherever
   it models what this ticket changes. Read the condition again after that merge: if it
   brought in the model, `quint/traces/` or a replay the base did not hold, or changed
   `quint/pachinko.qnt` or a patch under `quint/mutants/`, the rest of this step is done
   then, against the merged tree, before any gate runs, each stop in it included. The
   rule is the same-change rule in `AGENTS.md` and the decision record under
   `docs/decisions/` that introduced the model; both exist wherever the model does.

   Here that is the lease's id. Of the things a caller-contract change can touch in the
   model (every consumer action, what a step hands back, the lease's id and the named
   refusals), this ticket touches the third alone:
   - A lease gains its id and the state gains the last id granted, which the start
     gives 0. Every effect and frame that says what a step leaves unchanged says so of
     the last id.
   - The claim: its branch, `guard_PullClaimsFrontPocket` with the restating `requires`
     transcribed as the model transcribes the one that restates the selection, and
     `effect_PullClaimsFrontPocket` with the new lease's id above the last id of the
     state before, and the last id of the state after equal to it.
   - The model has no clock, so it cannot state the id's timestamp. It states what the
     black box promises without one: an id above the last. Whether the model takes the
     next integer or chooses any integer above is this step's to settle, with its cost
     in `just verify-quint`'s time. Add one line under "Not yet modelled" for the id's
     timestamp and its relation to `now`, beside the line for the clock and naming the
     same ticket, and say so in the hand-back.
   - `UniqueLeaseId` and `LeaseIdsBelowLast` as properties under their Allium names,
     and `LeaseIdsNeverReused` as a property over the list of leases, which keeps the
     ended ones. Cut a mutant for each new property where the instance's bound reaches
     a counterexample, and say in the hand-back where it does not. Write each new
     property so that its body is not a top-level conjunction: the decision record says
     the verify recipe compares the number of invariants Apalache reports with the
     number named, and that Apalache splits such a body into one per conjunct.
   - What stays: a `Batch` and a release name a lease by its index in the list, as the
     module's release still binds a `Lease`. How a release names a lease by id, and how
     the model's `Batch` then names it, is
     `tickets/T52-refusals.md`'s, and so is dropping the release step's "one index past
     its end", which stands for every lease never issued, if the id replaces it.
     Correct the sentence of the decision record that says a lease "has no such key in
     the Allium", and its counts.

   In this order: edit the model; re-cut each mutant patch under `quint/mutants/` that
   the edit breaks, keeping its mutation and the property it names, and list each in
   the hand-back; if `quint/traces/` exists, read `just --summary` before anything is
   run for it, and if that lists no `quint-traces`, stop and ask, running nothing in
   its place; if it lists one, run `just quint-traces` to regenerate the fixtures,
   changing `scripts/quint-traces.py` where a witness changes, and keep each replay
   that exists green, the Rust test under `crates/libpachinko/tests/queue/walk/` in
   `just test` and `double/tests/test_replay.py` in `just python-double`, where a field
   or a step the model gained is either mapped or added to that replay's own list of
   what it does not compare, with the ticket that will map it, and a step only with the
   maintainer's answer on which ticket that is; then run `just check-quint`, and
   `just verify-quint` if the recipe exists. The fixtures come before the two gates:
   where the landing tree's gates check the model against its fixtures, both fail on a
   model whose hash the fixtures do not record. Read what that tree's recipes check
   and say so in the hand-back. At `2c55524` neither reads a fixture, since
   `just check-quint` typechecks the model and `just verify-quint` runs its
   properties, witnesses and mutants, and the `Justfile` has no `quint-traces` recipe,
   which is why the recipe list is read before that recipe is run. In the two
   replays this ticket touches how each maps a lease, a model's index to an
   implementation's id, and the row of each replay's list that waits for a lease id's
   value: the model's id is an integer with no timestamp, so a replay can compare that
   ids rise and cannot compare their values, and the row says so or stays, beside the
   ticket that will map it.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T50-1: the specification
   diff, and the model's if there is one, before any test. Is every added line one
   "The specification text" gives, and is any line there that belongs to T46, T51 or
   T52? Can a claim create a lease whose id is not above every id granted before it?
   Does any rule but the claim write `last_lease_id`? Do the two invariants hold in the
   start state and after a claim? Does the comment on `entity Lease` give the
   permission to forget only after the outcome that ends the lease? In the model, is
   each new property caught by a mutant, or said not to be, and did any re-cut patch
   lose its mutation?
5. **The shape of `LeaseIds::next`.** The record leaves this to this ticket, "with the
   code in front of it". Fixed, and not this step's to change: the id stays behind the
   library's `LeaseIds` trait; `next` is handed the rule's `now`; the claim reads `now`
   once and then asks; the queue keeps the last id granted, starting at 0; the library
   gains no randomness trait; a source that hands back an id not above the last is a
   defect and never a refusal, the claim changes nothing, and the service stops as
   today. Set out the options below with what each costs in this tree, choose, and
   record the choice and the reasons in the hand-back.

   *Is `next` also handed the last id granted?*
   - **Handed `now` alone.** The source keeps its own record of what it gave last, as
     both sources keep a counter behind an `Arc` today. Clones of one source shared by
     two queues never give one id twice, which is what the doc comment of `Queue` says
     of `CountingLeaseIds` today. The cost: the last id lives in two places, the queue's
     and the source's, and they can disagree; a recovery would have to restore both; a
     128-bit value needs more than the `AtomicU64` the sources hold; and the double's
     draw stays outside the working copy, which leaves its open point on a draw that
     survives an outcome that is not committed.
   - **Handed `now` and the last id.** The source can be a function of its two
     arguments, as the module's black box `new_lease_id(now, queue.last_lease_id)` is.
     There is one last id, the queue's; a claim that fails consumes no id; the double's
     draw reads the working copy. The cost: two queues built over clones of one source
     give the same ids, so the sentence in `Queue`'s doc comment goes false and step 2's
     search says which tests lean on it; and "the last id" before any grant needs a
     spelling, the value 0 or an absent one.

   *What becomes of `LeaseIdError::StillActive` and `Exhausted`, and where does the
   check live?* The library accepts any `LeaseIds`, so something has to compare the id a
   source hands back with the last id granted: that is the module's restating
   `requires`, and reading 3. The queue checks: the claim compares the id it is handed
   with the last id granted before it writes anything. A check in the source alone is
   not an option, since a source that breaks its contract is the thing to be caught and
   the library accepts any source. Set out whether the source checks as well. Then:
   - `StillActive` asks whether the id names an active lease. By `LeaseIdsBelowLast`
     every lease that is kept has an id at or below the last, so "not above the last"
     refuses every id `StillActive` refuses, and also the repeat of a forgotten lease's
     id, which `StillActive` cannot see. Say whether the variant goes, stays beside the
     new check, or is reshaped, and whether the registry lookup in `claim_front_pocket`
     stays.
   - `Exhausted` is a source with no id left. A sound source never fails, yet the ids
     are finite: nothing is above the largest version 7 value, and a `now` at or past
     2^48 milliseconds does not fit the timestamp's 48 bits. The record rules neither
     (Open points), and what a claim does in each is the maintainer's to answer at step
     6's stop. Say whether `next` stays fallible and what the variant then means, in a
     form that either answer fits, or finish this part after the answer.
   - Whatever error is left is the Rust's report of a defect. It is not a refusal of
     the contract, and `lib.rs`, `docs/reference/api.md` and
     `crates/libpachinko/README.md` say so where they list a pull's refusals.
   - The owner's stop: `ServeError::LeaseIdsExhausted` and its message name a serial
     that no longer exists. Keep or rename it; a rename is a public change.
   - How each branch a sound source never takes stays under test: the claim that fails,
     in the library, and the owner that stops, in the service, where `ServiceQueue` is
     concrete over the real source.
   - Whether the library checks that an id it is handed is a version 7 UUID is not
     ruled, and this step does not choose. Ruling 2 says the id is a UUIDv7. Row 8 of
     the wire table answers 409 `lease_not_active` to every well-formed id that is not
     one, which is true only while no lease has such an id. The answers have the queue
     check each id against the last, and none speaks of the two fields that make a
     value a version 7 UUID, which the record's sources give as `ver`, 4 bits,
     `0b0111`, and `var`, 2 bits, `0b10`. An id above the last can have either field
     wrong. Set out the two ways for step 6's stop, each with what it costs in this
     tree, and build neither before the answer:
     - *The library checks both fields.* The claim treats an id whose `ver` or `var`
       is not a version 7 UUID's as it treats one not above the last: the source has
       broken its contract, the claim changes nothing and the service stops. A check
       of `ver` alone passes a 7 under another variant.
     - *The library checks neither.* A source that hands back such an id has broken
       its contract, as consequence 1 says of an id not above the last, and nothing
       catches it: a lease can then hold an id that is not a UUIDv7, and row 8 is
       true only of a sound source.

     Whether the library compares an id's timestamp with `now` is not ruled either.
     Say what is checked and why, and put it beside the same question.

   This step coins the names it needs: an error variant, a parse error, the real
   source's type. None is ruled.
6. **The counter layout.** The record leaves "which of RFC 9562 section 6.2's counter
   layouts fills the 74 bits" to this ticket. The record quotes what it read of the RFC
   under "The sources". Read sections 5.7, 6.1, 6.2, 6.3 and 8 of the RFC itself before
   choosing, at `https://www.rfc-editor.org/rfc/rfc9562.txt` (network, authorised by
   this step); no statement about the RFC enters the hand-back from memory. Fixed: a
   version 7 UUID; a 48-bit timestamp that is
   the claim's `now`, or the last id's timestamp or the next where no id stamped `now`
   would be above the last; ids that only rise; no second clock read. Set out the
   options with what each costs, choose, and record the choice, the bit layout and the
   reasons in the hand-back.

   - **"Fixed Bit-Length Dedicated Counter (Method 1)".** A counter in `rand_a`, 12
     bits, which "MAY" run on into the leftmost bits of `rand_b`; "the counter SHOULD be
     at least 12 bits but no longer than 42 bits". As the RFC describes it, the
     counter is seeded at random at each tick ("randomly initialize the counter with
     each new timestamp tick") and the bits after it are random for each id. A counter
     that starts at 0, or trailing bits that are fixed, is this ticket's variant for a
     source with no draw and is not the RFC's text: say so wherever it is chosen. A
     12-bit counter has 4096 values, and the room left in a millisecond is what lies
     between its seed and its last value: 4096 claims if it starts at 0, and as few as
     one if a random seed lands at the top. The RFC says Method 1 "is prone to
     overflows" where "the random data generated leaves little room for the required
     number of increments", and describes a leftmost counter bit "initialized as zero"
     as a guard. A full counter is not the confirmed condition for stepping the
     timestamp, which is "where no id stamped `now` would be above the last id": while
     the bits after the counter are below their largest value, a higher value with the
     same timestamp exists. Say what the layout does once the counter is full, raise
     the bits after it or step the timestamp, and see "When the timestamp steps".
   - **"Monotonic Random (Method 2)".** The bits after the timestamp are one counter,
     which the RFC calls a "randomly seeded counter", seeded when the timestamp moves
     and raised within it. "The increment value MAY be 1 when the number of UUIDs
     generated in a particular period of time is important and guessability is not an
     issue". A seed of zero is this ticket's variant and not the RFC's text.
   - **"Replace Leftmost Random Bits with Increased Clock Precision (Method 3)".** It
     needs time finer than a millisecond. `Timestamp` counts whole milliseconds and the
     id's timestamp is never a second clock read, so this is set aside unless step 1
     found that `now` carries more.

   What to weigh for each, from this tree:
   - **The fakes have no random source.** `CountingLeaseIds` and the double's source
     build such ids with no draw, and tests assert ids exactly. The layout needs a form
     with no random bit, at least for them.
   - **A draw can fail.** `getrandom` answers a `Result`. A draw for every id, or for
     every millisecond, sits badly with "a sound source never fails"; a draw once at
     start can refuse to start, as today.
   - **What today's source gives that no answer names.** Its epoch is 64 random bits,
     drawn once, and each id is that epoch and a serial that rises by one. So a run's
     first id cannot be predicted by a caller that has seen no id of that run, and no
     more than that: every batch reply carries its lease's id, an id shows the epoch
     and the serial, and the ids that follow it in the run are then predictable. Ids
     of two runs of the service differ with no log between them unless the two draws
     collide, and "The service refuses to start if the RNG fails" (decision 0019). A
     fill with no random bit gives up all three: across a restart with no log, an id
     can then repeat whenever
     a claim after the restart has a `now` at or before the last id's timestamp. RFC
     9562 section 6.3 says a generator with no stable store "MAY proceed with UUID
     generation as if this were the first UUID created within a batch", which
     "increases the probability of duplicates". The record puts recovery outside these
     tickets. Of a restart without one it says that nothing restores the last id, that
     what holds then rests on the source alone, and that whether ruling 2 reaches
     across it is not ruled. This step's stop puts that boundary to the maintainer.
   - **When the timestamp steps.** With the chosen layout, say exactly when an id takes
     the last id's timestamp and when the next: the clock behind the last id's
     timestamp, and the counter full within a millisecond (reading 1). Say also
     whether, each time the layout steps, any version 7 value above the last id is
     left at the timestamp it steps from. If one is, the layout steps where the
     confirmed words, "where no id stamped `now` would be above the last id", do not
     plainly reach, and that is the third case of the stop below.
   - **Where the arithmetic lives.** Composing the bits performs no effect. It can live
     in the library, shared by the fake and the real source, or be written twice.
   - **`getrandom`.** It stays if the layout draws, and goes if it does not. What
     goes from `Cargo.lock` is the service's edge to it, the `getrandom` line under
     the `pachinko` package. The `getrandom` package's own entry stays while another
     package names it: at `2c55524` `rand` does, under `proptest`. Remove nothing from
     the lock by hand. The recipe that writes `Cargo.lock` is `just lock`, a
     network recipe that also runs `pixi lock` and an `npm install` for the Quint
     package lock (`Justfile`). No step of this ticket authorises it. A choice that
     removes the draw reaches the stop below, and the question there asks for that
     run. After it, run `just lock-check`, and say in the hand-back every file the run
     changed: anything beyond the service's edge to `getrandom` is put to the
     maintainer before it is committed.

   **Authorisation required: the two cases no answer covers, and what the library
   checks of an id.** Stop here in every run,
   before any test, and put to the maintainer the two cases the record does not rule:
   what a claim does once no version 7 value is above the last id, and what it does at
   a `now` that does not fit 48 bits. Put with them the question step 5 set out and
   did not choose: whether the library checks that an id it is handed is a version 7
   UUID. This ticket settles neither case nor that question, and calls none of them
   ruled. Put each with
   what the code does today and the options this step can see,
   and recommend nothing beyond the evidence:
   - *The end of the ids.* Today a source with no id left answers
     `LeaseIdError::Exhausted` on every later call (`crates/libpachinko/src/lease_ids.rs`
     and `crates/pachinko/src/lease_ids.rs`). The claim fails with `PullError::LeaseId`
     and changes nothing, the service's owner stops with
     `ServeError::LeaseIdsExhausted` (`crates/pachinko/src/actor.rs`), and that pull is
     never answered.
   - *A `now` past 48 bits.* Today no `now` is too large: `Timestamp` wraps a `u64`
     (`crates/libpachinko/src/timestamp.rs`) and no id carries a timestamp. The case is
     new with this ticket, and today's code gives it no answer to keep.
   - *A restart with no log.* The same question states the boundary the record gives
     under "Restart": until a write-ahead log exists nothing restores the last id, what
     holds across a restart rests on the source alone, and whether ruling 2's "the
     deployment's life" runs across such a restart is not ruled. Say what step 6's
     layout gives across a restart, beside what today's random epoch gives, so that the
     maintainer answers with both in view.
   - *An id that is not a version 7 UUID.* Today nothing reads an id's version:
     `LeaseId::from_u128` takes any 128 bits (`crates/libpachinko/src/ids.rs`).
     Ruling 2 says the id is a UUIDv7 and wire row 8 holds only while no lease has an
     id that is not one, and no answer says whether the library checks the `ver` and
     `var` fields of an id a source hands it or leaves that to the source's contract.
     Put the two ways as step 5 set them out, each with its cost. Until the answer,
     no test, code or page says which holds.

   Stop until the maintainer answers, and quote the answer in the hand-back, dated,
   under "The two cases the record does not rule, and what the library checks of an
   id". An answer that names something
   outside these points is a new design: record it and stop again.

   The two choices of steps 5 and 6 stand on this ticket's authority, and the same
   message reports them without asking, unless one of the three cases below holds. If
   one does, the question also puts that choice, with the options and what each costs:
   - a choice of step 5 or 6 would change anything the record states, such as a
     timestamp that is neither `now` nor the stepped one, a source that can fail in
     ordinary use, an id that does not rise, or a new effect trait in the library;
   - a choice gives up something today's service has and no answer says goes, which is
     each of the three under "What today's source gives". A choice that removes the
     startup draw also asks there for the run of `just lock` (see "`getrandom`" above);
   - step 2 found that the record does not at least imply reading 1, or the chosen
     layout steps the timestamp while a version 7 value above the last id is left at
     the timestamp it steps from. The question then quotes the reading, the confirmed
     words and the layout's rule, and asks whether the layout may step there.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T50-2: the two choices and
   the question as written, before the question is put and before any test. Does the
   question settle either unruled case, or whether the library checks an id's
   version and variant, or lean on one option? Is an option
   missing? Is anything the RFC or the record does not state presented as fact? Does
   either choice change the contract or give up something of today's service without
   the stop? Can each failing branch be reached by a test?
7. **The tests, red first.** Derive each test from the changed clauses, show each
   failing against the unchanged code, and quote the failures. A test that cannot be
   red because the code already behaves so is named as such, with the reason. Give any
   new scenario the catalog's next free id, read at this step, and tag each new
   obligation.
   - S027: the batch's lease id is a UUIDv7 whose timestamp is the claim's `now`, in
     place of `LeaseId::from_u128(1)`.
   - Ids only rise: two claims at one `now`; a claim after the clock is set back, whose
     id takes the last id's timestamp or the next while `granted_at` and `expires_at`
     come from `now`; a claim when the counter for the millisecond is full, at whatever
     level reaches it.
   - A stepped id does not move the queue's time: after one, the next action's `now` is
     what it would have been had no id stepped, the clock's reading held at the latest
     instant the queue has read (`Queue::now`), and not the stepped id's timestamp. The
     test's comment says it rests on reading 2, unless T42's follow-up has merged and
     says otherwise.
   - One clock read per claim: with a clock that moves at every read, the id's
     timestamp and `granted_at` are the same reading.
   - A source that breaks its contract: it hands back the last id again, a lower one,
     and the id of a lease that has ended and been forgotten. Each claim fails with the
     error step 5 chose, the whole snapshot is equal before and after, and the last id
     is unchanged. The third case is not caught today and is red. The snapshot cannot
     show the queue's held time: `Snapshot` carries no `latest`, and under the new order
     the claim has read `now` before it fails. Today a claim that fails has read no
     clock, so it leaves the held time alone. Keep that, and pin it where it can be
     seen. `Queue::now` answers the larger of the time the queue holds and the clock's
     reading, so use three readings that tell the cases apart: the queue holds an
     earlier time, the clock is ahead of it at the failed claim, and the clock is then
     set back to a reading between the two. The next action's `now` is that last
     reading, the larger of the time held before the failed claim and the reading
     taken then, and not the failed claim's higher one. With the clock set back below
     the time held before the failed claim, the next action's `now` is that held
     time, as today, and never the lower reading: the queue's time does not run back.
     Whether a claim that fails on a defect may move the queue's time is not ruled,
     since T42's ruling speaks of a refusal: the test's comment says it keeps today's
     behaviour, and the hand-back tells T42.
   - An id that is not a version 7 UUID, as the maintainer answered at step 6's stop.
     If the library checks: a source that hands back an id above the last whose `ver`
     is not 7, and one whose `ver` is 7 and whose `var` is not `0b10`, each fails the
     claim as the cases above do, the snapshot, the last id and the held time are
     unchanged, and the owner stops. Both are red against the unchanged code. If the
     library does not check: no such test, and the hand-back says that wire row 8 is
     true of a sound source alone. Under either answer the wire test of row 8 below
     sends an id no lease was granted, so it shows the lookup and cannot show that no
     lease holds an id that is not a version 7 UUID.
   - `UniqueLeaseId` and `LeaseIdsBelowLast`: a positive control for each, and both
     checked after every step of the walk. The walk's model predicts what it can of a
     claim's id.
   - `LeaseId`'s text: 36 characters, hyphenated, lower case, and it parses back.
     Refused: upper case, mixed case, 32 digits with no hyphen, a hyphen out of place,
     35 and 37 characters, a character that is not hexadecimal. Accepted: a well-formed
     id whose version is not 7.
   - S076 and S090: the lease view carries the id its batch named.
   - The service's source: what step 6 chose, pinned bit by bit, with the stepping.
   - Over the wire: S028's batch carries an id of the new shape; the lease read carries
     `lease_id`, equal to the batch's (row 7); each refused shape is 400 `bad_request`
     on a lease route; a well-formed id that is not a version 7 UUID, sent by a consumer
     that has joined while joining exists, is 409 `lease_not_active` (row 8);
     `UNKNOWN_LEASE` and the lease path in `tests/batch_publish.rs` take the new shape,
     or that test's 409 turns into a 400.
   - The owner stops on a source that breaks its contract, and that pull is never
     answered.
8. **The code.** Use the `rust-change` skill. The library first, then the service, in
   one commit or in commits that each leave `just check` green. In the claim, `now` is
   read once, then the source is asked, then the id is checked against the last, and
   only then is anything written; the last id is set with the grant. "Anything" takes
   in the queue's held time: `Queue::now` holds what it reads, so a claim that fails
   must not leave its reading held. Run
   `just fmt-check`, `just clippy`, `just test`, `just coverage`, `just doc`,
   `just effects`, `just semver` and `just deps-unused` as the change needs them, and
   quote the `just semver` report. Read `loadgen/src/client.rs` again and run
   `just test-loadgen`: if either shows that `loadgen/` reads an id's shape or the
   lease read after all, it moves here and the hand-back says so.
9. **The double**, if the base holds it. `LeaseIds.next_id` is handed `now`, and the
   last id if step 5 chose so; the fake builds UUIDv7s by step 6's layout with no draw;
   the state keeps the last id, from 0, and the claim checks and records it;
   `Lease.id` is the specification's, typed as the module types it unless step 2 finds
   a reason against, which the hand-back states; `LeaseView` carries the id; the two
   invariants join `REGISTRY`, each with its positive control.
   `double/tests/test_coverage.py` pins the counts it reads from the module and the
   catalog: `INVARIANT_COUNT` (35 at `2c55524`) rises by two, and `SCENARIO_COUNT` (93)
   by each catalog row step 7 added, whose id a test of the double then tags. Port
   every test of step 7 that is not the Rust's alone, and replace every literal
   `lease-N`. Bring
   `double/README.md` and its transcripts into line; `double/tests/test_guide.py`
   checks them. Run `just python-double`. Then `double/SPEC-NOTES.md`: mark finding 3
   applied, in the form the answered findings use; N05, N15 and N23 say the id is the
   specification's, what a source is handed and that the lease view exposes the id;
   N24 says the module now states that an ended lease may be forgotten; the rulings
   table and the matrix of findings follow. Remove the `impl-choice` or "the double's"
   label from each comment that cites N05 for the id, and no other. Cite notes by N-id
   and finding number.
10. **The handbook, decision 0019 and the catalog.** Use the `review-docs` skill for
    every page in Files touched.
    - `docs/reference/http-api.md`: the id's form in the examples and the prose; the
      lease example and the sentence that says the lease read carries no `lease_id`;
      the first check of a lease route; the `bad_request` row; a sentence for row 8,
      which says the row is true of a sound source alone if step 6's answer has the
      library check no version;
      and the lost-batch paragraph, which now says the lease read carries the id.
    - `docs/reference/testing.md`: the rows whose test reads an id's value or shape or
      the lease view (S027, S028, S076 and S090), any row step 7 added, the untagged
      malformed-id test if it gains a row, every count of scenarios and of invariants,
      and the description of the fake.
    - Decision 0019: revise the "Lease ids" paragraph. The handbook marks a superseded
      decision and does not delete it (`docs/decisions/README.md`), so the paragraph's
      words stay and a dated note beside them says that decision 0025 supersedes the
      epoch-and-serial source and the 32-digit form, what replaces each, with step 5's
      and step 6's choices, and that the last sentence stands. If T45 or a follow-up of
      T42 merged a revision of the same record in another form, follow that form and
      undo nothing of theirs.
    - The other pages, each where step 2 found a sentence made false. State the
      requirement a log inherits once, in the page that owns the lease-id source, with
      what holds across a restart until a log exists, as the record and the answer at
      step 6's stop have it.
    - `CHANGELOG.md`, both Unreleased sections.

    Run `just check-docs`.
11. **Close.** Use the `project-check` skill. Run `git fetch origin` (network,
    authorised by this step) and merge the base step 0 named, or rebase onto it: the
    remote-tracking branch as that fetch left it, `origin/main` or the `origin/`
    branch of another base, and never a local branch of the same name, which the
    fetch does not move. Read
    step 4's condition again against the merged tree and do that step again if the
    merge brought in or changed the model, a mutant patch, the fixtures or a replay.
    Re-read each ticket under "Where this ticket meets the others" that merged
    meanwhile. Set `status: done` here and in `tickets/README.md`, and write the
    hand-back notes, each quoted output headed by its commit.

    **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T50-3: the whole diff,
    both lenses. Can the gate pass while a claim grants an id that is not above the
    last, in the library, in the service or in the double? While the id's timestamp
    comes from a second clock read? While a 32-digit or an upper-case id is accepted on
    a route? Does any page, doc comment, note or example still show the old form, the
    epoch and the serial, or a lease read with no id? Did anything of T51's or T52's
    land here? Then rerun Verification at the resulting commit and run `just check`.

    **Authorisation required:** pushing the branch and opening the pull request are
    each asked for separately.

## Acceptance criteria

- The record's quotations at step 1 match the record as merged, and the hand-back
  quotes the path and commit read.
- `docs/specs/pachinko.allium` holds every line of "The specification text" and none of
  the lines that section lists as another ticket's; `just check-specs` and
  `just analyse-specs` report no diagnostics and no findings; the hand-back lists the
  obligations that appeared or changed id, against the run kept at step 2.
- Where the tree holds `quint/pachinko.qnt`: the model carries the lease's id and the
  last id granted, the two invariants and the guarantee as properties, and a "Not yet
  modelled" line for the id's timestamp; each new property has a mutant or the
  hand-back says why not; every re-cut patch is listed; `just check-quint` passes, and
  `just verify-quint` where the recipe exists; the hand-back says what that tree's
  gates check of the fixtures.
- The hand-back records step 5's and step 6's choices with the options that lost and
  what each cost, the bit layout and where it departs from the RFC's description of
  its method, and, under its own heading, the maintainer's dated
  answer on the two cases the record does not rule and on whether the library checks
  that an id it is handed is a version 7 UUID, with what the question said of a
  restart with no log. Nothing before that answer settled either case or the version
  question. If one of
  step
  6's three cases held, the answer on that choice is quoted too; if none did, the
  hand-back says so.
- In the library and in the double a claim reads the clock once and then asks its
  source; the id is a version 7 UUID whose timestamp is that reading, or the last id's
  timestamp or the next where the reading would not give an id above the last;
  `granted_at` is the reading in every case; and each id granted is above the one
  before it. Each is pinned by a tagged test, and each test that could be red was, with
  the red output quoted.
- A source that hands back an id at or below the last, the id of a forgotten lease
  among them, fails the claim, leaves the snapshot, the last id and the queue's held
  time as they were, and stops the service's owner; a test shows each, the held time
  by a later action's `now`. What the library checks of an id's version and variant
  is as the maintainer answered at step 6's stop: a test shows a source that hands
  back an id that is not a version 7 UUID failing the claim, or the hand-back and
  `docs/reference/http-api.md` say that wire row 8 is true of a sound source alone.
  The hand-back says what else the library checks of an id it is handed.
- `UniqueLeaseId` and `LeaseIdsBelowLast` are checked after every step of the walk, in
  the fixture and in the double's registry, each with a positive control.
- `LeaseId` prints as 36 characters, hyphenated and lower case, and parses only that.
  Over HTTP every batch and the lease read carry the id in that form; a lease route
  answers 400 `bad_request` to upper case, mixed case and every other shape, and 409
  `lease_not_active` to a well-formed id that is not a version 7 UUID.
- The lease view carries the lease's id in the module, the library, the double and on
  the wire, and S076 and S090 assert it.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module; the new ids are tagged.
- No page, doc comment, docstring, note or example states a 32-digit id, an epoch and a
  serial, a lease read with no id, or an id that is "the double's, not the
  specification's". Decision 0019's "Lease ids" paragraph carries its dated revision.
  The page that owns the lease-id source states the requirement a log inherits and
  what holds across a restart until a log exists.
- `double/SPEC-NOTES.md` marks finding 3, N05, N15, N23 and N24 as this ticket leaves
  them, and `just python-double` passes.
- Every count of invariants and of scenarios matches the tree.
- Every new or changed public item keeps invariant 3 and has a doctest; `just coverage`
  reports at or above 90%; `just effects` passes; the `just semver` report is quoted;
  both Unreleased sections of `CHANGELOG.md` record the change; no dependency was added.
  If `getrandom` went, `just lock` ran on the maintainer's word at step 6's stop,
  `just lock-check` passes, and the hand-back names every file that run changed.
- `loadgen/` is unchanged and `just test-loadgen` passes, or the hand-back says what
  moved and why.
- Nothing of `tickets/T51-answers.md` or `tickets/T52-refusals.md` landed here: the
  module's `Batch` carries no `expires_at`, the four lease actions bind a `Lease`, and
  no reply of an ack, a nack, a renew or a release changed.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed
  back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on `rg`'s status 1, never on an error, and
follows a positive control over the same files. At step 2, before any edit, the two
stale-text searches are run once and must match: that shows they can. Set `base` to the
base step 0 named. If step 3 changed one of the draft's names, change it in the
patterns and say so in the hand-back. Leave the `double` paths out of a search only if
the base does not hold it. Finished tickets under `tickets/`, the decision records,
`CHANGELOG.md` and `double/SPEC-NOTES.md` are not searched, since each keeps the old
form as history. The first stale-text search matches "32" followed by "hex" in any
spelling, so a new sentence or test name that counts a UUID's 32 digits fails it: word
it otherwise, or narrow the pattern and say so in the hand-back. The second matches
`EpochSerial`, so the real source takes a name that is true of it.

```bash
set -o pipefail
base=origin/main
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
just plan-spec pachinko; echo "exit $?"
# the id, the last id, the black box, the restating requires and the recording
# ensures are in the module: each prints 1 or more, exit 0
rg -c '^    id: Integer$' docs/specs/pachinko.allium; echo "exit $?"
rg -c '^    last_lease_id: Integer$' docs/specs/pachinko.allium; echo "exit $?"
rg -c 'let lease_id = new_lease_id\(at, queue\.last_lease_id\)' docs/specs/pachinko.allium; echo "exit $?"
rg -c 'requires: lease_id > queue\.last_lease_id' docs/specs/pachinko.allium; echo "exit $?"
rg -c 'ensures: queue\.last_lease_id = lease_id' docs/specs/pachinko.allium; echo "exit $?"
rg -c 'lease: Lease\{id: lease_id\}' docs/specs/pachinko.allium; echo "exit $?"
rg -c '^            lease\.id$' docs/specs/pachinko.allium; echo "exit $?"
# the two invariants and the guarantee: prints 3, exit 0
rg -c 'invariant UniqueLeaseId|invariant LeaseIdsBelowLast|@guarantee LeaseIdsNeverReused' \
  docs/specs/pachinko.allium; echo "exit $?"
# positive control: the module is read and the Batch is found (exit 0)
rg -c 'ensures: Batch\(' docs/specs/pachinko.allium; echo "exit $?"
# nothing of T51 or T52 landed: rg must exit 1, so this prints "exit 0"
rg -n 'Renewed\(|Marked\(|Released\(|Published\(|when: (Ack|Nack|Renew|Release)\(consumer, lease_id' \
  docs/specs/pachinko.allium
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
# positive control: the trees are read and a lease id is spoken of (exit 0)
rg -c -i 'lease id' crates docs/reference docs/explanation README.md double/pachinko_double \
  | head -3; echo "exit $?"
# stale text 1: no page, comment or name states the old form: rg must exit 1
rg -n -U -i '32(\s|_|//[/!]?|#)+(lower-case(\s|//[/!]?|#)+)?hex|NotThirtyTwoHexDigits|carries no `lease_id`' \
  crates docs/reference docs/explanation docs/project docs/how-to README.md \
  double/pachinko_double double/tests double/README.md
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
# stale text 2: no text calls the id the double's, or an epoch and a serial: rg must exit 1
rg -n -U -i "the double's, not the specification's|exposes no lease identity|EpochSerial|source's epoch|epoch drawn once|64-bit epoch" \
  crates docs/reference docs/explanation README.md \
  double/pachinko_double double/tests double/README.md
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
# decision 0019 carries its revision: both must match (exit 0)
rg -c 'Lease ids' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
rg -c '0025' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
# each of the three scenarios on the id and the lease view is still tagged in the
# library. The search matches a whole tag line and writes to a file, and its status
# is tested with the count of distinct ids: a longer id such as S0270, one or two
# tags, or a search that failed on any input is not a pass (rg exit 0, then exit 0,
# "3 of 3"). The tags are there before the change too; step 7's red runs are what
# show the tests assert the id
mkdir -p ai_tmp
rg -o --no-filename -r '$1' '^\s*// scenario: (S0(?:27|76|90))$' crates/libpachinko/tests/queue \
  >| ai_tmp/t50-scenarios.txt
rc=$?; echo "rg exit $rc (must be 0)"
sort -u ai_tmp/t50-scenarios.txt >| ai_tmp/t50-scenarios-uniq.txt
sort_rc=$?
n=$(wc -l < ai_tmp/t50-scenarios-uniq.txt)
wc_rc=$?
n=${n:-0}; n=$((n))
if [ "$rc" -eq 0 ] && [ "$sort_rc" -eq 0 ] && [ "$wc_rc" -eq 0 ] && [ "$n" -eq 3 ]; then echo "exit 0 ($n of 3)"; else echo "exit 1 ($n of 3)"; fi
rg -n '^\s*// scenario: S028$' crates/pachinko/tests/http.rs; echo "exit $?"
# each of the three new obligations is tagged, on a line that is a tag and nothing
# else, with the search's status tested as above (rg exit 0, then exit 0, "3 of 3")
rg -o --no-filename -r '$1' \
  '^\s*// obligation: (invariant\.UniqueLeaseId|invariant\.LeaseIdsBelowLast|guarantee\.LeaseIdsNeverReused)$' \
  crates >| ai_tmp/t50-obligations.txt
rc=$?; echo "rg exit $rc (must be 0)"
sort -u ai_tmp/t50-obligations.txt >| ai_tmp/t50-obligations-uniq.txt
sort_rc=$?
n=$(wc -l < ai_tmp/t50-obligations-uniq.txt)
wc_rc=$?
n=${n:-0}; n=$((n))
if [ "$rc" -eq 0 ] && [ "$sort_rc" -eq 0 ] && [ "$wc_rc" -eq 0 ] && [ "$n" -eq 3 ]; then echo "exit 0 ($n of 3)"; else echo "exit 1 ($n of 3)"; fi
# the claim rule's rule-failure ids that are tagged are exactly the ids the planner
# prints for it, the new one among them (.4, or .5 where T46's requires has merged):
# each list is written with its status shown (exit 0 each), neither is empty, and
# diff prints nothing (exit 0). The three ids the base already tags are not a pass
just plan-spec pachinko >| ai_tmp/t50-plan.json; echo "exit $?"
rg -o 'rule-failure\.PullClaimsFrontPocket\.[0-9]+' ai_tmp/t50-plan.json | sort -u \
  >| ai_tmp/t50-planned.txt; echo "exit $?"
rg -o --no-filename -r '$1' \
  '^\s*// obligation: (rule-failure\.PullClaimsFrontPocket\.[0-9]+)$' crates | sort -u \
  >| ai_tmp/t50-tagged.txt; echo "exit $?"
if [ -s ai_tmp/t50-planned.txt ] && [ -s ai_tmp/t50-tagged.txt ]; then echo "exit 0"; else echo "exit 1"; fi
diff ai_tmp/t50-planned.txt ai_tmp/t50-tagged.txt; echo "exit $?"
# the two tags step 5 may have moved still have a home (exit 0 each)
rg -c 'obligation: rule-success\.PullWithinLease$' crates; echo "exit $?"
rg -c 'obligation: rule-success\.PullFindsNoPocket$' crates; echo "exit $?"
# positive control: the diff against the base is read and lists this ticket's files (exit 0)
git diff --stat "${base}...HEAD" | tail -1; echo "exit $?"
# loadgen is untouched against the base: must print nothing, unless step 8 moved it
git diff --stat "${base}...HEAD" -- loadgen; echo "exit $?"
just test-loadgen; echo "exit $?"
if [ -f quint/pachinko.qnt ]; then
  just check-quint; echo "exit $?"
  # the recipe list is read, and holds check-quint, before its silence on
  # verify-quint counts: a list that was not read stops the block (exit 1)
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    echo "verify-quint discovery failed; stop" >&2; exit 1
  fi
  case " $recipes " in
    *" check-quint "*) ;;
    *) echo "verify-quint discovery control failed (check-quint missing); stop" >&2; exit 1 ;;
  esac
  case " $recipes " in
    *" verify-quint "*) just verify-quint; echo "exit $?" ;;
    *) echo "verify-quint: absent from the validated recipe list" ;;
  esac
fi
if [ -d double ]; then
  just python-double; echo "exit $?"
fi
just test; echo "exit $?"
just coverage; echo "exit $?"
just effects; echo "exit $?"
just deps-unused; echo "exit $?"
just semver; echo "exit $?"
just check-docs; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

### Baseline (step 0)

Base branch: `origin/quint-spec` at `1fe682d` (holds `double/` and `quint/pachinko.qnt`;
step 0's base question was answered by the maintainer/manager before step 1).

At `1fe682d` (run locally by the manager with `PATH="$HOME/.cargo/bin:$PATH" just check`
after `just initialize`):

```text
All checks passed and the worktree is unchanged.
exit 0
```

`git status --short` at `1fe682d`: empty (exit 0).

### What merged, and the record as read (step 1)

Read at `1fe682d`:

- `docs/decisions/0025-caller-contract.md` (last commit `94efe8e`): present; status
  `accepted (ruled 2026-12-07 under tickets/T43-caller-contract.md)`.
- `tickets/T43-caller-contract.md` (last commit `a76d1c1`): `status: done`.
- Every quotation under "The rulings and the answers this ticket lands" matches
  `docs/decisions/0025-caller-contract.md` and `tickets/T43-caller-contract.md`
  ("The maintainer's answers (step 5)") verbatim. No stop triggered.

Status of related tickets on base `1fe682d`:

- `tickets/T45-drop-joining.md`: `status: done` (merged, decision
  `docs/decisions/0027-no-joining.md`). Dropped joining: removed `entity Publisher`,
  internal `Consumer`, `PublisherJoins`, `ConsumerJoins`, `UniquePublisherId`,
  `UniqueConsumerId`, `UnknownPublisher`, `UnknownConsumer`, and join routes; declared
  `external entity Consumer { id: String }` with waiver and
  `ConsumerIdAcceptedOnFirstUse`; typed `Lease.consumer` as `String`; updated
  `docs/reference/testing.md` to 33 invariants and 95 scenarios (`S001` to `S097` minus
  retired `S009` and `S010`; next free id `S098`); updated
  `double/tests/test_coverage.py` (`SCENARIO_COUNT = 95`, `RULE_COUNT = 30`,
  `INVARIANT_COUNT = 33`); added an inline revision sentence to
  `docs/decisions/0019-service-runtime-tokio-and-http.md`'s `**Wire.**` paragraph and
  a sentence in `docs/decisions/README.md`.
- `tickets/T49-pocket-position-when-active.md`: `status: done` (merged). Scoped
  `Pocket.position` to `Integer when status = queued | leased` and added
  `when-set.PullClaimsFrontPocket.Pocket.position`.
- `tickets/T42-clock-model.md`: `status: done` (merged at `dbee12e`, decision
  `docs/decisions/0026-clock-model.md`). Added a top `**Note, 2026-12-08.**` to
  decision 0019. `crates/libpachinko/src/timestamp.rs` (last commit `091f0e5`) still
  wraps a `u64` counting milliseconds since the Unix epoch. Follow-up
  `tickets/T55-land-clock-model.md` is `status: todo` (not merged). No stop triggered
  on `now`.
- `tickets/T46-no-claim-without-records.md`, `tickets/T47-start-rule-and-config-bounds.md`,
  `tickets/T48-bound-rank-to-signed-64-bit.md`: `status: todo` (not merged).
- `tickets/T39-decide-q2-q6.md`: `status: deferred` (not merged).

State of shared sections at `1fe682d`:

- `docs/specs/pachinko.allium`: `entity Queue` holds `next_position: Integer` only and
  `given` binds `queue: Queue` (no start rule yet, so T47 owes `last_lease_id: 0`);
  `PullClaimsFrontPocket` has 3 `requires` (no `limit >= 1` from T46), `consumer: String`
  (T45), and `Batch` naming `Lease{pocket: pocket, consumer: consumer, status: active}`;
  `Consuming` exposes `lease.pocket.key`, `lease.expires_at` and held records, and
  carries `ConsumerIdAcceptedOnFirstUse`.
- `crates/libpachinko/src/queue/pull.rs`: takes `&ConsumerId` directly with no consumer
  registry; still calls `self.lease_ids.next()?` and `self.leases.is_active(lease)`
  before `self.now()`.
- `docs/reference/testing.md`: 33 invariants, 95 scenarios, next free id `S098`.
- `docs/decisions/0019-service-runtime-tokio-and-http.md`: carries T42's top note and
  T45's inline sentence on `**Wire.**`; `**Lease ids.**` is untouched.
- Quint and replays: `quint/pachinko.qnt`, `quint/verify.txt` (`pachinko_walk max-steps=5`,
  `pachinko_walk pass-shards=10`) and 18 patches in `quint/mutants/` are present.
  `quint/traces/`, `scripts/quint-traces.py`,
  `crates/libpachinko/tests/queue/walk/replay.rs`,
  `crates/libpachinko/tests/queue/walk/model/trace.rs`,
  `double/tests/test_replay.py` and `quint-traces` in `just --summary` are all absent.

### The plan, and the three readings (step 2)

Read at `1fe682d`.

Corrected line numbers from "What exists today" after T45 merged:

- `docs/specs/pachinko.allium`: `entity Queue` lines 110–112; `entity Lease` lines
  260–281 (`consumer: String`); Pull comment lines 475–487; `PullClaimsFrontPocket`
  lines 516–543; `Consuming` lines 1130–1237.
- `crates/libpachinko/src/`: `ids.rs` (`LeaseId` line 303, `Display` lines 329–333,
  `ParseLeaseIdError` lines 343–347); `error.rs` (`LeaseIdError` lines 96–104);
  `queue.rs` (`now()` lines 213–216); `queue/pull.rs` (`next()?` line 94, `is_active`
  line 95, `granted_at = self.now()` line 103); `queue/types.rs` (`LeaseView` lines
  119–126); `queue/inspect.rs` (`Snapshot` lines 69–83).
- `crates/pachinko/src/`: `actor.rs` (`ServiceQueue` line 48, `PullError::LeaseId(_)`
  line 471, tests lines 646, 661, 682); `http.rs` (`lease.to_string()` line 432, test
  path line 685); `http/leases.rs` (`fn lease_id` line 65); `http/lease_read.rs`
  (`LeaseReply` lines 50–54).
- `crates/pachinko/tests/`: `http.rs` (`limit_pages` lines 263–269, `UNKNOWN_LEASE`
  line 371, `malformed_lease_ids` lines 792–805); `batch_publish.rs` (lease path
  line 535).
- `docs/reference/http-api.md`: batch example lines 63–66, lease example lines 70–73,
  prose lines 78–81, route check order lines 143–145, lost-batch paragraph lines
  153–162, `bad_request` row line 278.
- Other pages: `README.md` line 129; `crates/libpachinko/README.md` lines 43 and 145;
  `crates/pachinko/README.md` line 7; `docs/reference/api.md` lines 74–78;
  `docs/explanation/architecture.md` lines 147, 149, 178–186, 278–300;
  `docs/explanation/tick-order.md` line 28; `docs/project/terminology.md` line 32.

How the walk compares its model's lease id with the queue's:

- `crates/libpachinko/tests/queue/walk/model.rs` (line 345) emits placeholder
  `LeaseId::from_u128(0)` on `PullClaimsFrontPocket` and stores a pending `ModelLease`.
- `crates/libpachinko/tests/queue/walk.rs` (lines 351–362) checks
  `!turn.walk.issued.contains(lease)` when the model emitted `LeaseId::from_u128(0)`,
  overwrites `*fresh = *lease`, calls `turn.expected.adopt(*lease)` to re-key the
  pending lease, and pushes `*lease` into `turn.walk.issued`.

Searches and baseline planner run at `1fe682d`:

- `rg -n 'LeaseIds|LeaseIdError|ParseLeaseIdError|from_u128|next_id|lease-[0-9]' crates double loadgen fuzz`:
  exit 0 (394 matches, saved to `ai_tmp/t50-search1.txt`). In `double/`, lease ids are
  typed `str` across `effects.py`, `model.py`, `queue.py`, `pull.py`, `consuming.py`,
  `settle.py`, `expiry.py`, `lease_end.py`, `refusals.py`, `harness.py` and test helpers
  (including never-issued lease ids in tests).
- Both Verification stale-text searches matched before any edit (exit 0 each).
- `just plan-spec pachinko` at `1fe682d`: exit 0, 231 obligations (saved to
  `ai_tmp/t50-plan-step2.json`).

The three readings against `docs/decisions/0025-caller-contract.md` (`94efe8e`):

1. *Reading 1* ("the clock is behind the last id's timestamp, or the counter for that
   millisecond is full"): the clock-behind case is **implied** by decision 0025, because
   a UUIDv7's 48-bit millisecond timestamp occupies the most significant bits, so no
   UUIDv7 stamped `now < last_ts` can exceed the last id. The counter-full case is
   **implied only where** a full counter leaves no higher version 7 value at that
   timestamp (for instance when all 74 trailing bits form the counter, or bits after
   the counter are fixed at their maximum). Where bits after the counter remain below
   their maximum, decision 0025's confirmed words ("where no id stamped `now` would be
   above the last id") are **silent** on stepping early, which triggers step 6's third
   stop case if such a layout is chosen.
2. *Reading 2* ("Stepping an id's timestamp does not advance the queue's time"):
   **implied / consistent with** decision 0025's confirmed "`granted_at` stays `now`"
   (0025 does not name `Queue.latest`). `docs/decisions/0026-clock-model.md` makes the
   same inference and leaves confirmation to `tickets/T55-land-clock-model.md` (not
   merged). T50 leaves `Queue.latest` untouched by a stepped id, pins that with a test
   marked as resting on reading 2, and records it for T42/T55.
3. *Reading 3* ("the library's check catches" a source that hands back an id not above
   the last): **silent / explicitly left to T50** by decision 0025 (open point 9 and
   consequence 6 leave where the check lives to T50, while the drafted claim rule
   restates `requires: lease_id > queue.last_lease_id`). Step 5 keeps the queue's own
   check in `claim_front_pocket` and sets out whether the source checks too.

Plan written before any test:

- Step 3: apply "The specification text" to `docs/specs/pachinko.allium` (no T47 start
  rule line, no T46/T51/T52 lines); verify `just check-specs`, `just analyse-specs`,
  and `just plan-spec pachinko`.
- Step 4: add `Lease.id`, `State.last_lease_id` (0 at start), `new_lease_id`, claim
  guard/action/effect, frame clauses on all non-claim effects, `UniqueLeaseId`,
  `LeaseIdsBelowLast`, `LeaseIdsNeverReused`, header "Not yet modelled" line naming
  `QM09`, 3 new mutants and re-cut any broken existing patches; update
  `docs/decisions/0022-quint-model-of-the-queue.md`.
- Steps 5–6: fetch RFC 9562 sections 5.7, 6.1, 6.2, 6.3, 8; set out `LeaseIds::next`,
  error shape, counter layout, random-bit trade-offs and the mandatory stop questions
  (end of ids, `now >= 2^48`, restart boundary, library `ver`/`var` check, plus any of
  step 6's three cases that hold) for T50-2 review and maintainer ruling.
- Steps 7–10: red tests first, then `libpachinko` and `pachinko` implementation (and
  confirm `loadgen/` untouched), then `double/` and `double/SPEC-NOTES.md`, then
  handbook, catalog, decision 0019 and `CHANGELOG.md`.

### The specification and the obligations (step 3)

Commit `a2cd2c9` applied every hunk under "The specification text" to
`docs/specs/pachinko.allium` on base `1fe682d` (keeping T45's `consumer: String` and
`ConsumerIdAcceptedOnFirstUse`, omitting T47's start-rule line since T47 has not
merged, and omitting all T46, T51 and T52 lines). All four draft names
(`UniqueLeaseId`, `LeaseIdsBelowLast`, `LeaseIdsNeverReused`, `new_lease_id`) were
kept unchanged. Two clauses of the comment on `entity Lease` ("every ack, nack, renew
and release presents it" and "an id that names no active lease is refused whether or
not its lease is still kept") land whole per point 7 and wait on
`tickets/T52-refusals.md` to become true of the module's letter when lease actions move
to lookup by id.

Checks at `a2cd2c9`:

```text
just check-specs
allium check: 1 specifications, no diagnostics and no findings.
exit 0

just analyse-specs
allium analyse: 1 specifications, no diagnostics and no findings.
exit 0

just plan-spec pachinko
exit 0
base count (1fe682d): 231, new count (a2cd2c9): 234
added:
  - invariant.LeaseIdsBelowLast
  - invariant.UniqueLeaseId
  - rule-failure.PullClaimsFrontPocket.4
removed: (none)
when-set.PullClaimsFrontPocket.Pocket.position present: true
```

No id from step 2's output (`1fe682d`, 231 ids) was lost or renumbered, and the three
new ids match "The obligations" on a module without T46.

### The Quint model (step 4)

Commit `a2cd2c9` (revised in `660a775`) updated `quint/pachinko.qnt`,
`quint/mutants/*.patch` and `docs/decisions/0022-quint-model-of-the-queue.md`.

Model changes at `a2cd2c9` and `660a775`:

- Added one line under "Not yet modelled" beside the clock line, naming `QM09`, for
  the lease id's UUIDv7 timestamp, its relation to `now`, and its stepping where no id
  stamped `now` would be above `last_lease_id`.
- Added `id: int` to `type Lease` and `last_lease_id: int` to `type State`, starting
  at `0` in `emptyDeployment` (consequence 3 of decision 0025).
- Chose the next integer (`pure def new_lease_id(last_id: int): int = last_id + 1`)
  rather than nondeterministically choosing any integer above `last_lease_id`: every
  model property depends only on order (`!=`, `<=`, `<`, `>`), so order-preserving
  gaps change no property's truth while extra nondeterminism in `step` or `pull` would
  grow the 5-step symbolic search space (`pachinko_walk` already uses `pass-shards=10`
  to stay under CI's 20-minute ceiling) and complicate `everyIdAnsweredByOneRule`.
  Properties read `new_lease_id` only via `guard_PullClaimsFrontPocket`
  (`FiredMatchesGuards`, `ConsumerIdAcceptedOnFirstUse`), where it always holds;
  `effect_PullClaimsFrontPocket` checks `state.last_lease_id > prev.last_lease_id` and
  `state.leases == prev.leases.append({ id: state.last_lease_id, ... })` apart from
  `new_lease_id`.
- Added `new_lease_id(s.last_lease_id) > s.last_lease_id` to
  `guard_PullClaimsFrontPocket`, matching how `s.pockets.get(frontPocket(s)).status ==
  PocketQueued` transcribes the selection's restating `requires`.
- Added `state.last_lease_id == prev.last_lease_id` to every non-claim rule's frame
  (`effect_PublishIntoNewPocket`, `effect_PublishNewKey`, `effect_Supersede`,
  `effect_DropStalePublish`, `effect_PullWithinLease`, `effect_ReleaseRequeuesPocket`;
  `effect_PullFindsNoPocket` and `UnansweredStepChangesNothing` already assert
  `state == prev`).
- Kept `Batch.lease` and `StepRelease.lease` as list indices in `leases` (leaving the
  move to `id` to `tickets/T52-refusals.md`).
- Added three properties, each written without a top-level conjunction:
  `UniqueLeaseId`, `LeaseIdsBelowLast`, and `LeaseIdsNeverReused` (over `state.leases`,
  which retains ended leases in granting order).
- Cut three new mutants under `quint/mutants/`:
  - `t50-claim-reuses-last-lease-id.patch` (property `UniqueLeaseId`): after the first
    lease, a claim reuses `state.last_lease_id` (violated at 4 steps).
  - `t50-claim-skips-last-lease-id.patch` (property `LeaseIdsBelowLast`): a claim
    omits `last_lease_id: lease_id` (violated at 2 steps).
  - `t50-claim-gives-lower-lease-id.patch` (property `LeaseIdsNeverReused`): once a
    non-active (ended) lease exists, a claim assigns `state.last_lease_id - 1` and
    keeps `last_lease_id` at the high-water mark so `UniqueLeaseId` and
    `LeaseIdsBelowLast` still hold while a claim after an ended lease drops below it
    (violated at 4 steps: publish, claim, release, claim).
- Re-cut four existing patches whose context lines moved, keeping each patch's exact
  mutation and target property:
  - `qm03-claim-ignores-held-lease.patch` (`OneActiveLeasePerConsumer`)
  - `qm03-claim-leaves-pocket-queued.patch` (`OneActiveLeasePerPocket`)
  - `qm05-batch-exceeds-cap.patch` (`OldestFirst`)
  - `qm05-second-consumer-handed-leased-pocket.patch` (`ExclusivePocket`)
- Updated `docs/decisions/0022-quint-model-of-the-queue.md` with dated notes
  (`2026-12-09`) revising "A lease has no such key in the Allium" to past tense and
  recording the new counts: 10 rules, 39 properties, 10 witnesses and 21 mutants.
- Fixtures and gates on `1fe682d`: `quint/traces/` and `just quint-traces` are absent
  (`just --summary` lists no `quint-traces`). `just check-quint` typechecks
  `quint/pachinko.qnt` and `just verify-quint` verifies properties, witnesses and
  mutants; neither reads a fixture.

Checks at `660a775`:

```text
just check-quint
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
exit 0
```

At `660a775`, `git apply --check` passed on all 21 patches under `quint/mutants/`,
static checks of `scripts/verify-quint-model.py` (`files`, `lists`, `mutants`) passed
(1 instance, 10 rules, 10 witnesses, 39 properties, 21 mutants), and the re-cut
`t50-claim-gives-lower-lease-id.patch` applied, typechecked, parsed and passed
`verify-quint-model.py same`. `just verify-quint` is pending the manager's local run.

### The shape of `LeaseIds::next` (step 5)

Fixed by decision 0025 (`docs/decisions/0025-caller-contract.md`, open point 9 and
consequences 1, 3 and 6): the id stays behind `libpachinko::lease_ids::LeaseIds`;
`next` is handed the claim rule's `now`; the claim reads `now` once before asking the
source; `Queue` keeps `last_lease_id` starting at 0; `libpachinko` gains no randomness
trait; and a source that hands back an id not above the last is a defect (never a
refusal), leaving the queue unchanged and stopping the service's owner as today.

#### 1. Is `next` also handed the last id granted?

Options weighed against the tree at `660a775`:

- **Option A — Handed `now` alone (`fn next(&self, now: Timestamp) -> Result<LeaseId, LeaseIdError>`).**
  The source keeps its own record of the last id it issued behind an `Arc`. Clones of
  one source shared by two queues never issue the same id twice, preserving the clause
  in `crates/libpachinko/src/queue.rs` ("a shared `CountingLeaseIds` keeps counting for
  both").
  *Costs in this tree:* the last id lives in two places (`Queue` and the source) and
  can diverge when a queue is cloned or when a failed claim consumes an id from the
  source while `Queue.last_lease_id` stays unchanged; a future write-ahead log would
  have to restore both; storing a 128-bit last id inside `&self` needs a `Mutex` (or
  multi-word atomic protocol) because stable Rust has no `AtomicU128`; and in
  `double/pachinko_double/queue.py`, `Outcome.draw_lease_id` stays outside the working
  copy (`_State`), leaving PD01's open point on a draw surviving an uncommitted outcome.
- **Option B — Handed `now` and the last id (`fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError>`).**
  The source is a pure function of `(now, last)` (plus any immutable startup seed in
  the service), mirroring `new_lease_id(now, queue.last_lease_id)` in
  `docs/specs/pachinko.allium`. `Queue.last_lease_id` is the single source of truth; a
  failed claim consumes no id; no `Mutex` or `Arc<AtomicU64>` is needed in either Rust
  source; and `double/pachinko_double/queue.py` draws against `_State.last_lease_id`
  inside the working copy, closing PD01's open point.
  *Costs in this tree:* two queues built over clones of one source start at the same
  `last_lease_id` and produce the same ids at the same timestamps, so the sentence in
  `Queue`'s doc comment changes. Step 2's search over `crates/` and `double/` found
  zero tests that share one `CountingLeaseIds`, `EpochSerialLeaseIds` or
  `SequentialLeaseIds` across two queues: only the `CountingLeaseIds` doctest
  (`crates/libpachinko/src/lease_ids.rs`), the `EpochSerialLeaseIds` unit test
  `two_ids_differ_and_share_the_epoch` (`crates/pachinko/src/lease_ids.rs`), and the
  `Queue` doc comment mention cloning a source to share its counter (the remaining
  `source.clone()` calls in `queue/pull.rs` and `tests/queue/pull.rs` clone custom test
  fakes solely to read back an `AtomicUsize` draw count for one queue).

**Choice:** Option B — `fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError>`.

*Spelling of "the last id" before any grant:* `LeaseId` starting at
`LeaseId::from_u128(0)` (RFC 9562 section 5.9's Nil UUID,
`00000000-0000-0000-0000-000000000000`) rather than `Option<LeaseId>`:

- Matches `Queue.last_lease_id: Integer` starting at `0` (consequence 3) and
  `new_lease_id(now, queue.last_lease_id)` in `docs/specs/pachinko.allium`.
- Every valid UUIDv7 has `ver = 0b0111` and `var = 0b10`, so its 128-bit value is at
  least `0x0000_0000_0000_7000_8000_0000_0000_0000 > 0`; `0` is strictly below every
  valid UUIDv7 even at `now = 0`.
- `lease <= self.last_lease_id` uniformly rejects a broken source returning `0` on the
  very first claim, whereas `Option<LeaseId>::None` would need a separate branch to
  reject `0` on the first grant.
- *Cost of `LeaseId` over `Option<LeaseId>`:* a source implementation must not assume
  `last == 0` is a previously issued id at millisecond `0`; checking `fresh > last`
  first (step 6) handles `last == 0` at `now == 0` without a special case.

#### 2. Where the check lives, and what becomes of `StillActive` and `Exhausted`

- **Where the check lives.** `Queue::claim_front_pocket` (`crates/libpachinko/src/queue/pull.rs`)
  reads the clock once (`let granted_at = self.latest.max(self.clock.now());`, without
  writing `self.latest` yet), calls `self.lease_ids.next(granted_at, self.last_lease_id)?`,
  and checks `if lease <= self.last_lease_id` before claiming the pocket or writing
  `self.latest`, `self.last_lease_id` or the lease registry. Because `libpachinko`
  accepts any `LeaseIds` implementation, a check in the source alone cannot catch a
  broken source. Inside the built-in sources (`CountingLeaseIds` and `UuidV7LeaseIds`),
  RFC 9562 section 6.2's "Monotonic Error Checking" is satisfied constructively by
  checking `fresh > last` and stepping when `fresh <= last`; adding a second runtime
  error branch inside a sound source would be dead code under `just coverage`.
- **`LeaseIdError::StillActive` and `Leases::is_active`.**
  - *Drop `StillActive` and replace with `LeaseIdError::NotAboveLast { given: LeaseId, last: LeaseId }`; remove `Leases::is_active` from `claim_front_pocket` (chosen).*
    By `LeaseIdsBelowLast`, every kept active lease satisfies `l.id <= self.last_lease_id`,
    so `lease <= self.last_lease_id` catches 100% of active lease ids (`StillActive`)
    and also catches every lower id, every repeat of a forgotten lease's id, and `0` on
    the first grant. `Leases::is_active` is used only in `claim_front_pocket` (and one
    unit test assertion in `queue/leases.rs`), so removing it leaves no unreachable
    branch and no dead code.
  - *Alternatives rejected:* keeping `StillActive` after `lease <= self.last_lease_id`
    creates an unreachable branch (hurting coverage); keeping `StillActive` before
    `lease <= self.last_lease_id` splits one contract violation into two variants based
    on whether an ended lease was kept or forgotten; renaming the check while keeping
    the variant name `StillActive` is factually wrong for a forgotten lease's id.
- **`LeaseIdError::Exhausted` and fallibility of `LeaseIds::next`.**
  - *Keep `LeaseIds::next` fallible (`Result<LeaseId, LeaseIdError>`) and keep `LeaseIdError::Exhausted` (chosen; finalized `2026-12-09`).*
    A sound source never fails in ordinary use, yet the UUIDv7 space is finite (no
    version 7 value exists above `0xffff_ffff_ffff_7fff_bfff_ffff_ffff_ffff`, and
    `Timestamp` wraps `u64` while `unix_ts_ms` is 48 bits). Both boundary cases were
    unruled and went to the maintainer at step 6's stop. Keeping `Result<LeaseId, LeaseIdError>`
    fits the existing trait shape, lets `next` return an error without panicking or
    forcing a source to return a bogus id to trip `NotAboveLast`, and accommodated
    either answer at step 6's stop (finalized `2026-12-09`: `Exhausted` stays for Q1 =
    `1a`, `TimestampOutOfRange(Timestamp)` is added for Q2 = `2a`, and
    `NotUuidV7(LeaseId)` is added for Q3 = `3A-i`).
  - *Alternative rejected:* making `next` infallible (`-> LeaseId`) cannot report a
    boundary error cleanly through `PullError::LeaseId` without panicking or emitting
    a dummy id `<= last`.
- **Not a refusal of the contract.** Every `LeaseIdError` variant represents a defect
  of the deployment or source, never a named refusal of `Pull`; `crates/libpachinko/src/lib.rs`,
  `docs/reference/api.md` and `crates/libpachinko/README.md` will state this where they
  list pull outcomes and refusals.

#### 3. The service's owner stop (`ServeError::LeaseIdsExhausted`)

- **Option A — Keep `ServeError::LeaseIdsExhausted` and rewrite its display string.**
  Avoids a breaking rename on `ServeError`, but leaves a variant named `Exhausted`
  carrying broken-source defects (`NotAboveLast`, and any `TimestampOutOfRange` /
  `NotUuidV7` from step 6) while discarding the underlying `LeaseIdError`.
- **Option B — Rename `ServeError::LeaseIdsExhausted` to `ServeError::LeaseId(#[from] LeaseIdError)` (chosen).**
  Removes the stale "serial is exhausted" name and text, mirrors
  `ServeError::Config(#[from] ConfigError)` in `crates/pachinko/src/error.rs` and
  `PullError::LeaseId(#[from] LeaseIdError)` in `crates/libpachinko/src/error.rs`, and
  preserves the exact `LeaseIdError` that stopped the owner. Cost: public breaking
  change on `pachinko` (already breaking from replacing `EpochSerialLeaseIds`),
  reported by `just semver` and recorded in `CHANGELOG.md`.

#### 4. Keeping every failing branch under test (invariant 7, >= 90% coverage)

- **Library (`crates/libpachinko/src/queue/pull.rs`).** `Queue<R, C, L>` is already
  generic over `L: LeaseIds`. Unit and integration tests plug in purpose-built faulty
  sources (repeating `last`, returning a lower id, repeating a forgotten lease's id,
  returning `0`, returning rising non-v7 ids with `ver != 7` or `var != 0b10`,
  returning `Err(Exhausted)`, and `now >= 2^48` returning `Err(TimestampOutOfRange)`).
- **Service (`crates/pachinko/src/actor.rs`).** Today `own`, `apply`, `pull`, `sweep`
  and `publish_each` take concrete `ServiceQueue`, and tests reached the stop via
  `EpochSerialLeaseIds::starting_at(u64::MAX)`. All five functions are private to
  `actor.rs` (`start` is `pub(crate)` over `ServiceQueue`). Parameterizing those five
  private functions over `<C: Clock, L: LeaseIds>` keeps `ServiceQueue` and `start`
  concrete with zero public API change while letting `actor.rs` tests run `own` over
  faulty and exhausted `LeaseIds` fakes directly, covering `Err(PullError::LeaseId(_))`
  without adding any `#[cfg(test)]` or `testing`-feature setter for `last_lease_id` on
  `Queue`.
- **Carried from checkpoint T50-2 for step 7:**
  - One clock read per claim: with a clock that counts its reads, a successful claim
    reads it exactly once, and a claim that fails after reading `now` (`Exhausted`,
    `TimestampOutOfRange`, `NotAboveLast`, `NotUuidV7`) reads it exactly once too.
    Comparing the id's timestamp with `granted_at` alone also passes with a second,
    discarded read.
  - A set-back clock through `Queue` hands the source the held time `T`, not the lower
    reading. Under L4's 74-bit counter, the `now_ms < last_ts` branch is reached only
    after a stepped id: by a fake that grants `max_v7_at(T)` and then delegates to the
    shared arithmetic. Assert that the stepped id is stamped `T + 1` while the queue's
    `now` stays `T`, then claim again with `now < last_ts`.
  - Unit tests of the shared arithmetic on non-canonical `last`: `var = 0b11` (with
    `rand_a < 0xfff` and with `rand_a = 0xfff`), `ver > 7` at `T`, `ver < 7` at `T`,
    and the all-ones UUIDv7 at `T` and at `MAX_TS_48`.

#### 5. What the library checks of an id beyond `lease > last_lease_id` (put to step 6's stop; ruled 2026-12-09)

- **Version (`ver = 0b0111`, bits 48..51) and variant (`var = 0b10`, bits 64..65):**
  - *Check both `ver` and `var` (ruled `3A-i`, in `Queue::claim_front_pocket`).* Checking
    `ver` alone would pass version 7 under another RFC 9562 section 4.1 variant. The
    check can sit in `Queue::claim_front_pocket` (treating a non-v7 id returned by a
    source as a contract defect, `LeaseIdError::NotUuidV7(LeaseId)`, leaving snapshot,
    `last_lease_id` and `Queue.latest` unchanged and stopping the owner, and raising
    `Defect` in the double) or in a validated id type that `next` returns (which
    changes step 5's return type; raw `LeaseId` stays the wire and lookup type for row
    8). Enforces ruling 2 for every `LeaseIds` plugged into `Queue`, making wire row 8
    unconditionally true only if the library rejects non-v7 ids. Cost: adds a check and
    error variant beyond `pachinko.allium`'s formal `requires: lease_id > queue.last_lease_id`,
    and requires custom/test `LeaseIds` fakes to emit valid v7 bits for accepted grants.
  - *Check neither (`3A-ii`, not chosen).* `Queue` checks only
    `lease > self.last_lease_id`, matching `pachinko.allium`'s formal `requires` and
    RFC 9562 section 6.12's opacity guidance. Cost: a faulty `LeaseIds` emitting rising
    non-v7 values is not caught by `Queue`; a lease can then hold a non-v7 id, so wire
    row 8 holds of a sound source alone.
- **Comparing the id's 48-bit timestamp with `now`:**
  - *Do not check the timestamp in `Queue` (ruled `3B-i`).* Avoids adding a check and
    error variant beyond `pachinko.allium`'s formal `requires` and avoids encoding Q2's
    clamp exception or Q5's early-stepping rule in `Queue`. RFC 9562 section 6.12
    advises opacity as general guidance, though it explicitly allows introspection of
    the timestamp for application-specific concerns. Cost: a faulty `LeaseIds` that
    returns rising UUIDv7s ignoring `now` is not caught by `Queue`; source tests pin
    the timestamp behaviour of the built-in sources.
  - *Check the timestamp against `now` and `last_lease_id` in `Queue` (`3B-ii`, not chosen).*
    Catches a source ignoring `now`. Cost: `Queue` encodes consequence 1's timestamp
    rule (`now`, or `last_ts` / `last_ts + 1` where no UUIDv7 stamped `now` is above
    `last`) by UUIDv7 bounds, independent of the source's seed and counter; it must
    also encode Q2's answer (an explicit exception if 2b) and Q5's answer on early
    stepping (a check following the confirmed words rejects a layout that steps early).
    If Q5's answer lets a layout step early only when its dedicated counter is full,
    the check can no longer rest on UUIDv7 bounds alone. Either it learns that
    counter's position and width, to tell, for example, L2's counter `1023` from `1022`
    at the same `last_ts`. Or it accepts `last_ts + 1` whenever `now_ms <= last_ts`,
    which is a broader exception than the layout's rule, and catches less. It adds a
    variant and branch beyond the module's formal `requires`.

Neither question was chosen in step 5; both were put to the maintainer at step 6's stop
and ruled on `2026-12-09` (quoted under "The two cases the record does not rule, and
what the library checks of an id" below).

#### 6. Names coined

- Parse error: `ParseLeaseIdError::Malformed` (replaces `NotThirtyTwoHexDigits`).
- `LeaseIdError` variants (finalized with the `2026-12-09` rulings):
  `Exhausted` (Q1 = `1a`),
  `NotAboveLast { given: LeaseId, last: LeaseId }` (replaces `StillActive`),
  `TimestampOutOfRange(Timestamp)` (Q2 = `2a`), and
  `NotUuidV7(LeaseId)` (Q3 = `3A-i` in `Queue::claim_front_pocket`).
- Real service source: `UuidV7LeaseIds` (replaces `EpochSerialLeaseIds`, satisfying
  Verification stale-text 2). Fake stays `CountingLeaseIds` (Rust) and
  `SequentialLeaseIds` (Python double).
- Service owner stop error: `ServeError::LeaseId(#[from] LeaseIdError)` (replaces
  `ServeError::LeaseIdsExhausted`).

### The counter layout (step 6)

Read directly from `https://www.rfc-editor.org/rfc/rfc9562.txt` (fetched to
`ai_tmp/rfc9562.txt`, sections 4, 4.1, 4.2, 5.7, 5.9, 6.1, 6.2, 6.3, 6.9, 6.12 and 8).
Fixed by decision 0025: a version 7 UUID (48-bit big-endian Unix-epoch millisecond
timestamp `unix_ts_ms`, `ver = 0b0111` in bits 48..51, `var = 0b10` in bits 64..65,
74 variable bits in `rand_a` bits 52..63 and `rand_b` bits 66..127); timestamp is the
claim's `now` and never a second clock read, or `last`'s timestamp or the next where
no id stamped `now` would be above `last`; `granted_at` stays `now`; ids strictly rise.

**Conditional stop Case 2 held for property (b)** of today's service ("Ids of two runs
of the service differ with no log between them unless the two draws collide"), and
every alternative UUIDv7 layout tripped Case 1, Case 2, or Case 3. The counter layout
was therefore put to the maintainer at step 6's stop (Question 5). On `2026-12-09`
(`America/Los_Angeles`), the maintainer ruled:

> Q5 layout: `"L4: 64 random + 9 zero bits (Recommended)"` -- one `+1` counter over the
> 74 bits (`rand_a || rand_b` around `var`), reset at each new encoded timestamp to a
> seed of 1 zero guard bit + 64 random bits drawn once at start + 9 zero low bits
> (`r = 64, z = 9`); fakes seed `0`, no draw; `getrandom` stays, no `just lock`.

#### Options weighed

Today's `EpochSerialLeaseIds` gives three properties that no answer in decision 0025
says go: (a) first id unpredictable (64 random bits; subsequent ids predictable once
one is seen), (b) "Ids of two runs of the service differ with no log between them
unless the two draws collide" (unequal 64-bit epochs produce disjoint id sets,
colliding iff draws are equal at `2^-64`), and (c) the service refuses to start on RNG
failure (`ServeError::RandomSource`). No UUIDv7 layout keeps all three without
tripping another conditional stop case: L2, L3 and L5 keep (b) only by never touching
the per-run field, so they must step early (Case 3), fail under load (Case 1) or stall
(a second clock read, excluded); L1 and L4 never step early and give up (b), wholly or
past a rate (Case 2); L6 gives up all three and needs `just lock` (Case 2). In every
option below, the fakes (`CountingLeaseIds`, `SequentialLeaseIds`) stay zero-seeded
with no random draw, and pure bit arithmetic lives in `crates/libpachinko/src/lease_ids.rs`
(zero effects). Method 3 (RFC 9562 section 6.2, sub-millisecond precision) is set aside
because `Timestamp` holds whole milliseconds and consequence 1 forbids a second clock
read.

- **L4 — One 74-bit counter whose startup seed is 1 zero guard bit + `r` random bits +
  `z` zero low bits, chosen with `r = 64, z = 9` (trips Case 2, past 512 grants/ms).**
  Keeps (a) with 64 bits (same as today) and (c) (`ServeError::RandomSource`);
  `getrandom` stays (`Cargo.lock` untouched); keeps (b) strictly while each run grants
  at most `2^9 = 512` ids at a shared encoded timestamp (unequal 64-bit draws give
  disjoint id sets; collision iff `R_a == R_b`, probability `2^-64`); gives at least
  `2^73 + 511` increments (`2^73 + 512` grants) per encoded millisecond entered at the
  seed before stepping; steps only when no UUIDv7 stamped `last_ts` is above `last`
  (no Case 3). Across distinct encoded timestamps (the id timestamps the two runs
  stamp; a run stamps its held time `latest.max(clock.now())`, so a system clock that
  stepped back during the earlier run can make the later run reuse its timestamps),
  collision probability is `0`, even with equal draws. Past 512 grants at a shared
  encoded timestamp, carrying out of the 9 low bits raises the 64-bit random field, so
  unequal draws `R_a` and `R_b` can collide: with `k` and `m` the two runs' grants at a
  shared encoded timestamp, the counter ranges `[R_a * 512, R_a * 512 + k - 1]` and
  `[R_b * 512, R_b * 512 + m - 1]` overlap iff
  `-floor((m - 1) / 512) <= R_b - R_a <= floor((k - 1) / 512)`. Over the two
  independent uniform 64-bit draws, the probability that the two runs share an id is at
  most `(floor((k - 1) / 512) + floor((m - 1) / 512) + 1) / 2^64`, where `k` and `m`
  are caps on each run's grants at any one encoded timestamp, fixed before the draws
  (or the runs' grant profiles are fixed). This holds over all shared encoded
  timestamps together, not summed. It is not a bound conditional on which timestamps
  the runs share, since a run's claims can depend on ids it has already issued.
  *(The alternative L4 variant, L3-raise, was not chosen: it is not one counter and not
  Method 2 — grants 1 to 4,096 raise `rand_a` from `0` to `0xfff` with `rand_b` at its
  62-bit seed `s`, each adding `2^62` to the packed `rand_a || rand_b`, and later
  grants raise `rand_b` by 1 with `rand_a` held at `0xfff`, giving
  `4,095 + (2^62 - 1 - s)` increments, as few as 4,095 with no guard bit; overlap needs
  `k >= 4,096`, `m >= 4,096` and `-(m - 4,096) <= b - a <= k - 4,096`.)*
- **L1 (not chosen) — One 74-bit counter reset to a 73-bit startup seed with bit 52 =
  `0` guard (trips Case 2 from the second grant).** Keeps (a) with 73 bits, (c), and no
  Case 3, but unequal draws can collide from `k = 2, m = 1` (e.g. seeds 41 and 42);
  over the two draws, the probability that the runs share an id is at most
  `(k + m - 1) / 2^73`, where `k` and `m` are caps on each run's grants at any one
  encoded timestamp, fixed before the draws (holding over all shared encoded timestamps
  together, not summed, and not conditional on which timestamps are shared).
- **L2 (not chosen) — Fixed 64-bit per-run startup value above a 10-bit low counter,
  stepping `ts` when full (trips Case 3).** Keeps (a), (b) (`2^-64`), and (c), but
  allows only 1,024 grants/ms, is below RFC section 6.2's 12-bit SHOULD and Method 1's
  position MUST, starts its dedicated counter at `0` (where RFC section 6.2's seeding
  text describes a random start, a variation with no RFC requirement), and steps while
  higher UUIDv7 values remain at `last_ts`.
- **L3 (not chosen) — Dedicated 12-bit counter in `rand_a` above a fixed 62-bit
  per-run startup value in `rand_b`, stepping `ts` when full (trips Case 3; 62-bit
  draws).** Keeps (b) as worded (at `2^-62`, 4 times today's `2^-64`), allows 4,096
  grants/ms, fixes trailing bits per run (this ticket's variant, not RFC's text),
  starts the dedicated counter at `0` at each new timestamp (a variation where RFC
  section 6.2's seeding text describes a random start; the RFC states no requirement
  there), and steps while higher UUIDv7 values remain at `last_ts`.
- **L5 (not chosen) — Fixed per-run startup value with a dedicated counter that fails
  the claim when full (trips Case 1).** Fails in ordinary use under burst load, against
  consequence 1 ("a sound source never fails").
- **L6 (not chosen) — Zero-seeded 74-bit counter (`seed = 0` in service and fakes;
  trips Case 2 for all three properties).** Gives up (a), (b) (two runs with no log can
  repeat an id whenever the new run stamps an id at an encoded timestamp at which the
  earlier run stamped one), and (c) (`ServeError::RandomSource`), and removes `getrandom`
  (which needs the maintainer's authorisation to run `just lock`; the question as put
  listed that need without asking for it, and L6 was not chosen so `just lock` is
  neither authorised nor needed).
- **L7 (not chosen) — RFC section 6.2 Method 2 narrative with a fresh `getrandom` draw
  at each new encoded timestamp (trips Cases 1 and 2).** Makes `next` fallible in
  ordinary use and still does not keep (b) as worded.

#### Chosen bit layout and stepping rule (L4, `r = 64, z = 9`)

Big-endian 128-bit UUIDv7 layout (RFC 9562 section 5.7):

- Bits 0..47 (48 bits, octets 0..5): `unix_ts_ms` (unsigned milliseconds since Unix
  epoch).
- Bits 48..51 (4 bits, high nibble of octet 6): `ver = 0b0111` (7).
- Bits 52..63 (12 bits, octets 6..7): `rand_a` = upper 12 bits of the 74-bit counter
  (`counter >> 62`). Reset at each new encoded timestamp to `0` (bit 52, rollover
  guard) followed by the upper 11 bits of the 64-bit startup draw (`rand_64 >> 53`,
  bits 53..63) in `UuidV7LeaseIds`, or `0` in `CountingLeaseIds` and
  `SequentialLeaseIds`.
- Bits 64..65 (2 bits, MSBs of octet 8): `var = 0b10`.
- Bits 66..127 (62 bits, octets 8..15): `rand_b` = lower 62 bits of the 74-bit counter
  (`counter & ((1 << 62) - 1)`). Reset at each new encoded timestamp to the lower 53
  bits of the 64-bit startup draw followed by 9 zero bits
  (`(rand_64 & ((1 << 53) - 1)) << 9`) in `UuidV7LeaseIds`, or `0` in
  `CountingLeaseIds` and `SequentialLeaseIds`.

Let `seed = u128::from(rand_64) << 9` (`0 <= seed <= (2^64 - 1) * 512 = 2^73 - 512`),
where `rand_64: u64` is drawn once via `getrandom::u64()` in `UuidV7LeaseIds::new()`
(which returns `Err(ServeError::RandomSource(...))` if the OS RNG fails), or `seed = 0`
in the fakes. Let `compose_v7(ts, counter)` pack
`(ts << 80) | (7 << 76) | ((counter >> 62) << 64) | (2 << 62) | (counter & ((1 << 62) - 1))`,
`MAX_COUNTER_74 = (1 << 74) - 1`, `MAX_TS_48 = (1 << 48) - 1`, and
`max_v7_at(ts) = compose_v7(ts, MAX_COUNTER_74)`.

For every 128-bit `last` (including non-canonical non-v7 inputs supplied directly to
`LeaseIds::next`, such as `var = 0b11` with `rand_a < 0xfff`, which must carry across
the variant field into `rand_a + 1` — with `rand_a = 0xfff` no UUIDv7 stamped
`last_ts` is above it, so step 3 applies, subject to Q1 — or `ver > 7` which leaves no
UUIDv7 above `last` at `last_ts`; Q3's answer does not change the source's arithmetic,
as 3A-i only makes non-v7 `last` unreachable through `Queue`), given `(now, last)`:

0. If `now.as_millis() > MAX_TS_48`, return `Err(LeaseIdError::TimestampOutOfRange(now))`
   (Q2 = `2a`).
1. Compute `fresh = compose_v7(now_ms, seed)`. If `fresh > last`, return `fresh`
   (stamped `now`; covers the first claim where `last == 0` even at `now == 0`, and
   every claim where `now_ms > last_ts`).
2. Otherwise (`fresh <= last`, i.e., `now_ms == last_ts` with `last >= fresh`, or
   `now_ms < last_ts`, which through `Queue` arises only after a stepped id, since
   `Queue` hands `next` its held time `latest.max(clock.now())`): let
   `last_ts = last >> 80`. Compute the smallest UUIDv7 stamped `last_ts` strictly above
   `last` (which exists iff `last < max_v7_at(last_ts)`; for a UUIDv7 `last`, this
   simplifies to the shortcut `compose_v7(last_ts, last_counter + 1)` whenever
   `last_counter < MAX_COUNTER_74`, stamped `now` when `now_ms == last_ts`, or stamped
   `last_ts` when `now_ms < last_ts`). A timestamp the source enters at its seed (step
   1 or step 3) has at least `2^73 + 511` (`≈ 9.44 × 10^21`) increments (`2^73 + 512`
   grants) before rollover in `UuidV7LeaseIds` (`2^74 - 1` increments, `2^74` ids, in
   the fakes). A `last` handed in directly can leave fewer: a UUIDv7 `last` whose
   counter is `MAX_COUNTER_74 - 1` leaves one grant.
3. Otherwise (`last >= max_v7_at(last_ts)`, so no UUIDv7 stamped `last_ts` is above
   `last`; for a UUIDv7 `last`, all 74 counter bits equal `1`): if `last_ts < MAX_TS_48`,
   return `compose_v7(last_ts + 1, seed)` (stamped `last_ts + 1`, leaving `granted_at`
   at `now`). If `last_ts == MAX_TS_48`, return `Err(LeaseIdError::Exhausted)` (Q1 = `1a`).

#### Relation to RFC 9562 section 6.2's Method 2

1. *Widening (not a departure):* RFC section 6.2 says "`rand_b` section SHOULD be
   utilized" for Method 2; L4 uses `rand_b` and also `rand_a` as one 74-bit counter
   (section 5.7 "fill the 74 bits, jointly", with section 6.2's leftmost 1-bit zero
   rollover guard).
2. *Optional re-seeding algorithm and 9 zero low bits:* RFC section 6.2's optional
   3-step algorithm ("Implementations MAY use the following logic") regenerates random
   bytes on a new tick; L4 reloads its startup seed `u128::from(rand_64) << 9` instead,
   so `next` never performs a fallible OS draw in ordinary use (consequence 1), stays
   stateless over `(now, last)`, and keeps unequal 64-bit draws disjoint for the first
   512 grants at any encoded millisecond. Initializing the 9 lowest counter bits to `0`
   is this ticket's seed shape, not RFC section 6.2's text.
3. *Increment of 1:* RFC section 6.2 allows incrementing by 1 ("The increment value MAY
   be 1 when the number of UUIDs generated in a particular period of time is important
   and guessability is not an issue") while advising against it where unguessability of
   subsequent ids matters (matching RFC section 8's note that UUIDs are not security
   capabilities and today's `+1` serial).
4. *Zero-seeded fakes:* The deterministic fakes (`CountingLeaseIds` and
   `SequentialLeaseIds`) initialize the 74-bit counter to `0` rather than a random
   seed; this zero-seeded form is this ticket's variant for effect-free tests and not
   RFC section 6.2's text.

#### Where the arithmetic lives, `getrandom`, and the three conditional stop cases

- **Where the arithmetic lives:** Pure UUIDv7 composition and monotonic stepping live in
  `crates/libpachinko/src/lease_ids.rs` (zero effects; `just effects` passes), shared
  by `CountingLeaseIds` (`seed = 0`) and `crates/pachinko/src/lease_ids.rs`'s
  `UuidV7LeaseIds` (`seed = u128::from(rand_64) << 9`). `double/pachinko_double/effects.py`
  implements the identical zero-seeded arithmetic in Python.
- **`getrandom`:** Stays in `crates/pachinko/Cargo.toml` under L4 (`Cargo.lock`
  untouched; L6 was not chosen, so `just lock` is neither authorised nor needed; L6
  would have needed the maintainer's authorisation to run `just lock`, which the
  question as put listed without asking for it).
- **Check of step 6's three conditional stop cases (for chosen L4, `r = 64, z = 9`):**
  1. *Changes anything in decision 0025?* No (timestamp is `now` or stepped `last_ts` /
     `last_ts + 1`, no second clock read, the layout adds no failure in ordinary use
     (whether `next` fails at the two boundaries, no UUIDv7 above `last` and a `now`
     past 48 bits, follows the answers to Questions 1 and 2), ids strictly rise, no
     randomness trait added to `libpachinko`).
  2. *Gives up any of today's service's three properties?* **Yes, for property (b) past
     512 grants at a shared encoded timestamp.** Properties (a) (first id
     unpredictable: 64 bits, same as today) and (c) (refuse to start on RNG failure)
     are kept, and property (b) — "Ids of two runs of the service differ with no log
     between them unless the two draws collide" — holds strictly while each run grants
     at most 512 ids at any shared encoded timestamp. Past 512 grants, carrying out of
     the 9 low bits raises the 64-bit random field, so unequal draws can share an id
     (e.g. run A with `R_a = 5` granting 513 ids at encoded timestamp `T` reaches
     counter `6 * 512`, colliding with run B's first id at `T` when `R_b = 6`). Across
     distinct encoded timestamps collision probability is `0`; over the draws it is at
     most `(floor((k - 1) / 512) + floor((m - 1) / 512) + 1) / 2^64`, with `k`, `m`
     per-timestamp caps on each run's grants fixed before the draws.
  3. *Steps early while a higher UUIDv7 exists at the stepped-from timestamp?* No for
     L4: step 2 confirmed decision 0025 implies reading 1, and the rule steps to
     `last_ts + 1` only when `last >= max_v7_at(last_ts)` (for a UUIDv7 `last`, when
     all 74 variable bits are `1`), leaving no higher UUIDv7 value at `last_ts`.

### The two cases the record does not rule, and what the library checks of an id

Stop 1 was put to the maintainer after checkpoint T50-2 (with Question 5 added because
step 6's conditional stop Case 2 held for property (b), alongside the four mandatory
items and what the chosen layout gives across a restart with no log beside today's
random epoch).

On `2026-12-09` (`America/Los_Angeles`), the maintainer ruled on all five questions:

- **Q5 (counter layout; Case 2 held for property (b)):** `"L4: 64 random + 9 zero bits (Recommended)"` —
  one `+1` counter over the 74 variable bits (`rand_a || rand_b` around `var`), reset
  at each new encoded timestamp to a seed of 1 zero guard bit + 64 random bits drawn
  once at start + 9 zero low bits (`r = 64, z = 9`); fakes use seed `0` with no draw;
  `getrandom` stays, and `just lock` is not authorised and not needed.
- **Q1 (end of the ids — no UUIDv7 above `last_lease_id`):** `"1a: fail, owner stops (Recommended)"` —
  `LeaseIdError::Exhausted`; the claim changes nothing (snapshot, `last_lease_id`, and
  `Queue.latest` unchanged); the service's owner stops leaving that pull unanswered;
  the double raises `Defect` and commits nothing.
- **Q2 (`now` past 48 bits — `now.as_millis() >= 2^48`):** `"2a: fail, own error variant (Recommended)"` —
  new `LeaseIdError::TimestampOutOfRange(Timestamp)`, distinct from `Exhausted`; the
  claim changes nothing (snapshot, `last_lease_id`, and `Queue.latest` unchanged); the
  service's owner stops leaving that pull unanswered; the double raises `Defect` and
  commits nothing.
- **Q3 (what the library checks of an id it is handed):** `"Check ver+var, not timestamp (Recommended)"` —
  `3A-i` with the check in `Queue::claim_front_pocket` (`LeaseIds::next` keeps
  `Result<LeaseId, LeaseIdError>`; new variant `LeaseIdError::NotUuidV7(LeaseId)`
  checking `ver == 0b0111` and `var == 0b10`; double checks the same and raises
  `Defect`), so wire row 8 holds unconditionally for every `LeaseIds` plugged into
  `Queue`; and `3B-i` (no timestamp check in `Queue`; source tests pin the timestamp
  contract).
- **Q4 (a restart with no write-ahead log):** `"4a: confirm 0025's boundary (Recommended)"` —
  decision 0025's "Restart" boundary stands unchanged: `Queue.last_lease_id` enforces
  "never reused" unconditionally within one run, while across a restart with no log
  nothing restores `last_lease_id` and separation rests on `UuidV7LeaseIds` alone (with
  L4 `r = 64, z = 9` giving `0` collisions across distinct encoded timestamps and
  strict disjointness up to 512 grants/ms at `2^-64`, vs today's `2^-64` over all
  timestamps) until a log exists. Option `4b` (not chosen) needs a restart-safe
  allocation or recovery mechanism outside T50's non-goal ("No write-ahead log and no
  recovery"); decision 0025 fixes no mechanism, and the design stays open.

*Note on the overlap of Q1 and Q2:* an input with `now >= 2^48` and `last = MAX_UUIDV7`
is covered by both Question 1 (`1a`: `LeaseIdError::Exhausted`) and Question 2 (`2a`:
`LeaseIdError::TimestampOutOfRange(Timestamp)`). Both answers give the same claim and
service outcome (the claim fails, snapshot, `last_lease_id` and `Queue.latest` are
unchanged, the owner stops, and the double raises `Defect`), while differing on which
`LeaseIdError` variant is returned. Which answer governs that overlap is recorded only
from the maintainer's words; the reply did not specify a precedence between the two
variants (the selected `2a` text rejects any `now >= 2^48` before `last` is inspected).

### Red tests (step 7)

Dated `2026-12-10` (`America/Los_Angeles`). New scenario ids read from
`docs/reference/testing.md` at step 7: `S098`, `S099`, `S100`, `S101` (raising the
catalog from 95 to 99 scenarios and the invariants from 33 to 35). New obligations
tagged in `crates/libpachinko/tests/queue/`: `invariant.UniqueLeaseId`,
`invariant.LeaseIdsBelowLast`, `guarantee.LeaseIdsNeverReused`, and
`rule-failure.PullClaimsFrontPocket.4` (matching `just plan-spec pachinko` with zero
invalid or missing ids).

#### Failures against unchanged code (run on top of `d524c21`)

Before editing any production code, ten tests exercising the changed behaviour under the
existing signatures were run against untouched code at `d524c21` via
`cargo nextest run --workspace --all-features --locked` (12 run: 2 passed, 10 failed):

```text
At d524c21 (red-first run, 2026-12-10):
  FAIL libpachinko ids::tests::parsing_refuses_every_other_form
    "017f22e279b07cc398c4dc0c0c07398f" must be refused
  FAIL libpachinko ids::tests::display_and_parse_round_trip_the_edges
    assertion `left == right` failed: 00000000000000000000000000000000
      left: 32
     right: 36
  FAIL libpachinko::queue pull::a_pull_claims_the_front_pocket_leases_it_and_holds_the_batch
    assertion `left == right` failed: version 7 UUID: 00000000000000000000000000000001
      left: 0
     right: 7
  FAIL libpachinko::queue pull::red_7a_failed_claim_reads_clock_once_before_asking_source
    assertion `left == right` failed: a claim reads the clock once before asking the source
      left: 0
     right: 1
  FAIL libpachinko::queue pull::red_7a_forgotten_lease_id_repeat_is_refused
    repeating a forgotten lease id must fail, got Ok(Batch { lease: LeaseId(1208926348528898628143294709760), ... })
  FAIL libpachinko::queue pull::red_7a_lower_lease_id_is_refused
    lower id must fail, got Ok(Batch { lease: LeaseId(1208926348528898628143294709764), ... })
  FAIL libpachinko::queue pull::red_7a_non_v7_version_and_variant_are_refused
    non-v7 id 0xf424040008000000000000001 must fail, got Ok(Batch { lease: LeaseId(1208926121855307450400324452353), ... })
  FAIL pachinko::http a_malformed_lease_id_is_bad_request
    assertion `left == right` failed: {"error":"lease_not_active","message":"lease 017f22e279b07cc398c4dc0c0c07398f is not active"}
      left: 409
     right: 400
  FAIL pachinko::http a_positive_limit_returns_at_most_that_many_oldest_first_and_later_pulls_continue
    assertion `left == right` failed: fc0b31a29573a9010000000000000001
      left: 32
     right: 36
  FAIL pachinko::http a_zero_limit_pull_claims_a_pocket_and_returns_an_empty_batch
    assertion `left == right` failed
      left: Null
     right: String("80a237ca5d9abc040000000000000001")
```

#### Tests that could not be red against unchanged code (and why)

- **Compile-time API additions and signature changes:** `LeaseIds::next(now, last)` (2
  parameters instead of 0), `lease_ids::next_uuid_v7`, `LeaseId::is_uuid_v7`,
  `LeaseView.lease_id` in Rust S076/S090 (the HTTP lease-read wire test *was* red above),
  `Snapshot.last_lease_id`, `LeaseIdError::{NotAboveLast, NotUuidV7, TimestampOutOfRange}`,
  `ParseLeaseIdError::Malformed`, `UuidV7LeaseIds`, and `ServeError::LeaseId` could not
  compile against unchanged code; their unit, integration and wire tests landed alongside
  step 8 in `3bf3dd5` (with `red_7a_*` folded into tagged scenarios `S098` to `S101`).
- **Behaviours already holding on unchanged code:**
  - Rejecting an already-active repeated lease id: unchanged code already rejected it via
    `LeaseIdError::StillActive` (now unified into `LeaseIdError::NotAboveLast` beside
    lower, zero, and forgotten-lease repeats, all three of which were red above).
  - Leaving `Queue.latest` unchanged on a failed claim: unchanged code read no clock
    before `next()`, so `Queue.latest` stayed unchanged on failure; `red_7a_failed_claim_reads_clock_once_before_asking_source`
    showed the unchanged code failed to read the clock once before asking the source, and
    `S099`/`S100`'s 3-reading probe pins that the new read-first order keeps today's
    held-time behaviour.
  - Rejecting a well-formed non-v7 UUID over HTTP (`409 lease_not_active` on wire row 8)
    once the 36-character parser is in place: tested directly in
    `crates/pachinko/tests/http.rs::a_malformed_lease_id_is_bad_request` over all four
    lease routes, and unconditional across all `LeaseIds` implementations because `Queue`
    rejects non-v7 ids on claim (red above).
  - `UniqueLeaseId` and `LeaseIdsBelowLast` positive controls (`should_panic`) and walk
    assertions: added once `Snapshot.last_lease_id` existed.

### The code, the double, the handbook (steps 8 to 10)

Dated `2026-12-10` (`America/Los_Angeles`).

- **Step 8 (`3bf3dd5`, Rust library and service):**
  - `crates/libpachinko/src/`: `LeaseId` prints/parses strictly as 36-character hyphenated
    lower-case UUID (`8-4-4-4-12`), adds `LeaseId::is_uuid_v7`, replaces
    `ParseLeaseIdError::NotThirtyTwoHexDigits` with `ParseLeaseIdError::Malformed`;
    `LeaseIds::next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError>`
    with shared pure `lease_ids::next_uuid_v7(now, last, seed)` (layout L4 `r = 64, z = 9`,
    full raw-128-bit `smallest_v7_above_at`) and stateless zero-seeded `CountingLeaseIds`;
    `LeaseIdError` has `Exhausted`, `TimestampOutOfRange(Timestamp)`,
    `NotAboveLast { given, last }` and `NotUuidV7(LeaseId)`; `Queue` holds `last_lease_id`
    (from `0`), exposes it on `testing::Snapshot`, exposes `lease_id` on `LeaseView`, and
    in `claim_front_pocket` reads `now` once without mutating `self.latest`, calls
    `lease_ids.next(now, self.last_lease_id)`, enforces `lease > self.last_lease_id` and
    `lease.is_uuid_v7()`, and commits `self.latest`, `self.last_lease_id` and the lease
    only after all checks pass (a stepped id never moves `self.latest`).
  - `crates/pachinko/src/`: replaces `EpochSerialLeaseIds` with `UuidV7LeaseIds` (draws
    64 random bits once at start via `getrandom::u64()`, refuses to start on RNG failure,
    delegates to `next_uuid_v7`); replaces `ServeError::LeaseIdsExhausted` with
    `ServeError::LeaseId(#[from] LeaseIdError)` stopping the owner on any `LeaseIdError`
    while leaving that pull unanswered; adds `lease_id` to `GET /consumers/{consumer_id}/lease`.
  - `getrandom` stays in `crates/pachinko/Cargo.toml` (L6 was not chosen), `Cargo.lock`
    is untouched, and `just lock` did not run.
  - `loadgen/`: re-read `loadgen/src/client.rs` (`batch` treats `lease_id` as an opaque
    `String` and `lease_expires_at` reads only `expires_at` from the lease read).
    `loadgen/` is unchanged against `origin/quint-spec`, and `just test-loadgen` passes
    (14/14).
- **Step 9 (`801b6b0`, Python double):**
  - `Lease.id` is typed `int`, matching `docs/specs/pachinko.allium`'s `id: Integer` (step
    2 found no reason against).
  - `double/pachinko_double/`: `LeaseIds.next_id(now, last)` and `SequentialLeaseIds`
    over zero-seeded `next_uuid_v7`, `_State.last_lease_id` / `Snapshot.last_lease_id`
    from `0`, `Outcome.draw_lease_id(now)` enforcing `lease_id > last` and `is_uuid_v7`
    with `Defect` before commit, `LeaseView.lease_id`, `UniqueLeaseId` and
    `LeaseIdsBelowLast` in `REGISTRY` (35 invariants total).
  - `double/tests/`: `SCENARIO_COUNT = 99`, `INVARIANT_COUNT = 35`; ported S027, S028,
    S076, S090, new S098 to S101, positive controls for both new invariants, and unit
    tests of `next_uuid_v7` including non-canonical `last`; replaced all literal
    `lease-N` strings.
  - `double/README.md` (with `pycon` transcripts verified by `test_guide.py`),
    `double/SPEC-NOTES.md` (finding 3 marked applied; N05, N15, N23, N24, flowchart,
    rulings table and matrix alt text updated; N05 `impl-choice` and "the double's"
    labels removed), and `double/diagrams/findings-notes.svg` updated.
- **Step 10 (`801b6b0`, handbook, decision 0019, catalog, `CHANGELOG.md`):**
  - Updated `docs/reference/http-api.md`, `docs/reference/testing.md` (99 scenarios, 35
    invariants, S027/S028/S076/S090 and new S098–S101), `docs/reference/api.md`,
    `docs/decisions/0019-service-runtime-tokio-and-http.md` (original `**Lease ids.**`
    paragraph kept verbatim with dated revision note) and `docs/decisions/README.md`,
    `docs/explanation/architecture.md` (with the one canonical statement of the
    restart/WAL requirement), `docs/explanation/tick-order.md`,
    `docs/how-to/test-and-debug.md`, `docs/how-to/work-with-the-specs.md` (39 properties,
    21 mutants, 42/51 runs), `docs/project/repository-map.md`,
    `docs/project/terminology.md`, `README.md`, `crates/libpachinko/README.md`,
    `crates/pachinko/README.md`, and both Unreleased sections of `CHANGELOG.md`.

#### Gate and check outputs at `801b6b0`

`just semver origin/quint-spec` at `801b6b0` (exit 100 — 3 intentional major breaks, all
recorded in `CHANGELOG.md`):

```text
semver: libpachinko baseline origin/quint-spec
    Checking libpachinko v0.1.0 -> v0.1.0 (no change; assume minor)
     Checked [   0.061s] 202 checks: 199 pass, 3 fail, 0 warn, 58 skip

--- failure enum_variant_missing: pub enum variant removed or renamed ---
Failed in:
  variant ParseLeaseIdError::NotThirtyTwoHexDigits
  variant LeaseIdError::StillActive

--- failure method_parameter_count_changed: pub method parameter count changed ---
Failed in:
  libpachinko::LeaseView::new takes 3 parameters [...], but now takes 4 parameters [...]

--- failure trait_method_parameter_count_changed: pub trait method parameter count changed ---
Failed in:
  LeaseIds::next now takes 2 instead of 0 parameters

     Summary semver requires new major version: 3 major and 0 minor checks failed
exit 100
```

`just coverage`, `just effects`, `just deps-unused`, `just python-double`,
`just test-loadgen`, `just check-docs` and `just check` at `801b6b0`:

```text
just coverage (via just check):
  288 tests run: 288 passed, 0 skipped
  TOTAL  8054 regions (98.35%), 619 functions (99.52%), 4807 lines (42 missed, 99.13%)
  exit 0

just effects:
  effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs;
  effects: the fixture trips every ban exactly once, and pachinko trips none.
  exit 0

just deps-unused:
  ✓ no issues found
  exit 0

just python-double:
  python-double: Python 3.14.10
  Ran 291 tests in 0.521s
  OK
  exit 0

just test-loadgen:
  test result: ok. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
  exit 0

just check-docs:
  markdownlint.............................................................Passed
  typos....................................................................Passed
  lychee...................................................................Passed
  Validated 57 pages and 58 canonical topics.
  exit 0

just check (note: just verify-quint is run locally by the manager):
  check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
  The worktree matches the check baseline.
  All checks passed and the worktree is unchanged.
  exit 0
```

### What T42 and T47 are owed

- **T47 (`tickets/T47-start-rule-and-config-bounds.md`):** T47 had not merged at
  `1fe682d`, so `docs/specs/pachinko.allium` still declares `queue: Queue` in a `given`
  block with no start rule. By consequence 3 of decision 0025, T47 owes `last_lease_id: 0`
  in its start rule's creation of `Queue`.
- **T52 (`tickets/T52-refusals.md`):** two clauses of the comment on `entity Lease`
  (presenting the id on ack, nack, renew and release, and refusing an id that names no
  active lease whether or not its lease is kept) land whole here per point 7 and become
  true of the module's letter when T52 lands lookup by id; in `quint/pachinko.qnt`,
  `Batch.lease` and `StepRelease.lease` stay list indices until T52 moves them to `id`.
- **T42 / T55 (`tickets/T55-land-clock-model.md`):** T42's follow-up had not merged at
  `1fe682d`. Both behaviours are pinned in `crates/libpachinko/tests/queue/pull.rs` with
  comments noting them for T42/T55: reading 2 (a stepped id's timestamp does not advance
  `Queue.latest`, pinned in `S098` / `assert_rollover_keeps_queue_now`) and keeping
  `Queue.latest` unchanged on a failed claim (keeping today's behaviour, pinned by the
  3-reading probe in `S099` and `S100` / `assert_failed_claim_keeps_held_time`).

### The closing merges, and Stop 2 (step 11)

Dated `2026-12-10` (`America/Los_Angeles`).

**Merge 1, `e7e78f7` (the manager).** It merged `origin/quint-spec` at `fe3f5d3` (T37,
T54 and QM23) into `8e33621`. Three files conflicted: the commit message names them, and
a textual `git merge-tree` of the two parents over their base `1fe682d` lists the same
three. The commit message records how each was resolved:

- `CHANGELOG.md` keeps both "Changed" entries.
- The `bad_request` row of `docs/reference/http-api.md` takes T54's "missing or unknown"
  and T50's UUID wording.
- This ticket's two count checks in Verification keep the split `sort`/`wc` form, with
  T37's `if`/`then` status line.

The merge touched 41 files (`git show --stat e7e78f7`), none under `quint/`, so step 4's
condition did not hold for it. Round 1 of checkpoint T50-3 ran at `e7e78f7`.

**Merge 2, `6e2fd9d` (the builder).** After round 1's fixes (`22978c1`),
`origin/quint-spec` moved to `947fa52`. That commit merged T55 (the clock model,
decision 0026) ahead of this ticket, against the planned order (the maintainer's brief had T50 merge
first, then T55). The builder merged it
into `22978c1`, and 30 files conflicted. A textual `git merge-tree` of the two parents
over their base `fe3f5d3` lists the same 30:

- the specification;
- `quint/pachinko.qnt` and `quint/mutants/qm05-batch-exceeds-cap.patch`;
- four files of the library's claim, leases, queue and snapshot, and three of its test
  files;
- four modules of the double and seven of its test files;
- `double/README.md`, `double/SPEC-NOTES.md` and `double/diagrams/findings-notes.svg`;
- four handbook pages, `crates/pachinko/README.md` and `CHANGELOG.md`.

The merge commit's message gives the resolution by group:

- **Specification.** Both `Queue.latest` (T55) and `Queue.last_lease_id` with `Lease.id`
  (T50) are kept. `let lease_id = new_lease_id(at, queue.last_lease_id)` follows
  `let at` in `PullClaimsFrontPocket`. The Pull comment reads `at` and "granted_at and
  queue.latest stay at". T55's other changes are merged verbatim.
- **Quint.** Both models are merged, and the comments on `new_lease_id` say `at`.
  `qm05-batch-exceeds-cap.patch` was resolved and the context of
  `qm05-second-consumer-handed-leased-pocket.patch` updated. All 21 patches pass
  `git apply --check`, and `just check-quint` passed.
- **Library.** `Queue` and `Snapshot` keep both `latest` and `last_lease_id`, and T55's
  grant sequence (`grant_seq`, `reserve_grant_seq`) keeps the equal-expiry tie-break.
  T50's claim is kept as it was: one read (`peek_now()`, so
  `granted_at = max(reading, latest)`), then `LeaseIds::next(granted_at, last_lease_id)`,
  then the checks before any write. So a failed claim and a stepped id leave `latest`
  alone.
- **Library tests.** `invariants.rs` checks 40 invariants, and `walk/model.rs` carries
  both `latest` and `last_lease_id`. T55's refusal tests for `StillActive` in `pull.rs`
  and `lease.rs` now expect `NotAboveLast { given, last }`, and they still assert
  `latest`. T55's S101 expects a UUIDv7 at `at(50)`. T55's S103 uses rising UUIDv7 ids
  and renews in the reverse of grant order. Both keep their tags.
- **Double.** It keeps both `latest` and `last_lease_id`, and `draw_lease_id(at)` takes
  `at = view.now`. On `Defect` it leaves `latest` and `last_lease_id` untouched. T50's
  scenarios are renumbered as in the Rust, T55's S099, S101 and S103 are updated, and the
  test ids are UUIDv7.
- **Handbook, notes, `CHANGELOG.md` and the READMEs.** Both tickets' text and counts are
  kept, and so are T55's notes that the tie-break is independent of the id. T50's rows
  are renumbered, and the id's timestamp is worded as `at`.
- **Left untouched by the merge:** this ticket, `tickets/README.md`, the other tickets
  and `.scratch/`.

**Scenario ids.** T55 took `S098` to `S103`, so T50's four new scenarios were
renumbered. `git diff 22978c1 6e2fd9d -- docs/reference/testing.md` moves each row
unchanged in text and test name:

| Before the merge | After | Test in `crates/libpachinko/tests/queue/pull.rs` |
| --- | --- | --- |
| `S098` | `S104` | `lease_ids_only_rise_and_a_stepped_id_does_not_move_the_queues_time` |
| `S099` | `S105` | `a_claim_reads_the_clock_once_and_a_non_rising_lease_id_fails_without_changing_state` |
| `S100` | `S106` | `a_claim_fails_on_non_v7_out_of_range_or_exhausted_id_without_changing_state` |
| `S101` | `S107` | `every_lease_has_a_unique_id_at_or_below_the_last_granted` |

At `1b61a3b` and at `ffa0a2f` the tags `// scenario: S104` to `S107` sit on those four
tests, and on the lease-id class of `double/tests/test_pull.py`. Several sections were
written before the merge and name the old ids: steps 7 to 10, "What T42 and T47 are
owed", and the rows of round 1 of T50-3. Read them through this table. Under steps 1
and 2, "next free id `S098`" describes the base `1fe682d` and is still true of it.

**Counts after the merge.**

- `docs/reference/testing.md`: 105 scenarios and 40 invariants. That is T50's 99 and 35
  at `801b6b0`, plus T55's six scenarios and five invariants.
- The double: `SCENARIO_COUNT = 105`, `INVARIANT_COUNT = 40` and `RULE_COUNT = 31`.
- The Quint model: 39 properties, 10 witnesses and 21 mutants. That is T55's 36 and 18,
  plus T50's three properties and three mutants (`docs/how-to/work-with-the-specs.md`,
  and `just verify-quint` at `1b61a3b`).

**Step 4's condition, read again (step 11).** Against `22978c1`, the merge changed
`quint/pachinko.qnt` and three mutant patches (`git diff --stat 22978c1 6e2fd9d --
quint/`): `qm05-batch-exceeds-cap.patch`, `qm05-held-key-handed-again.patch` and
`qm05-second-consumer-handed-leased-pocket.patch`. So the condition held, and step 4 was
done again on the merged tree. The model's comments on `new_lease_id` now say `at`, and
T50's three mutants are unchanged. The merge brought in no `quint/traces/` and no
replay, so step 4's stops did not arise. Its verification is the full
`just verify-quint` at `1b61a3b`, quoted under "Verification output": 39 properties hold
for 5 steps, the 10 witnesses are reached and all 21 mutants are caught, in 2541 s.

**Step 1's condition.** Step 1 stops if a merged follow-up of T42 changes what `now` is,
so that `Timestamp` no longer counts milliseconds since the Unix epoch. T55 is that
follow-up, and it did not change it. `crates/libpachinko/src/timestamp.rs` is the same
at `1fe682d` and `947fa52` (`git diff --stat` prints nothing), and it still reads "A
point in time: milliseconds since the Unix epoch.". Decision 0026 keeps `now`
calendar-shaped and lists no ruling that would reopen decision 0025
(`git show 947fa52:docs/decisions/0026-clock-model.md`, lines 729-737):

> - The calendar meaning agrees. The note says the answer leaves out a `now` with no
>   calendar meaning, the pure monotonic source, and that the wall clock with the hold
>   and anchored monotonic both fit. The ruling here keeps a `now` that is shaped like
>   calendar time: "Anchored monotonic stands (Recommended)" and "Calendar-shaped is
>   enough (Recommended)", with pure monotonic not taken. Decision 0025 lists a ruling
>   here that `now` has no calendar meaning among the things that would reopen it; no
>   such ruling was made. An id's timestamp is then calendar time as right as the other
>   stamps are: off by the wall clock's error at start, and behind by any suspend the
>   monotonic clock did not count.

Step 1's stop did not trip.

**T55's ruling (c), 2026-12-09.** It is quoted from
`git show 947fa52:tickets/T55-land-clock-model.md`, "What T50, T51 and T52 are owed":

> - Part 1 (a stepped id timestamp leaves `Queue.latest` alone): `"Confirm (Recommended)"`.
> - Part 2 (a claim failing on an id-source defect after reading the clock):
>   `"Same as a refusal (Recommended)"` — `latest` stays, as for a refusal.

T50's code already did both. `claim_front_pocket` writes `self.latest = granted_at`
only after the id passes its checks, and a stepped id's later timestamp is never written
to `latest`. S104 pins the first with `assert_rollover_keeps_queue_now`, and the
failed-claim scenarios pin the second with `assert_failed_claim_keeps_held_time`.

**Stop 2, point (b).** Decision 0026 left it to this ticket ("Whether an id's timestamp
follows the reading or the held time when the two differ was ruled by nobody ... If
not, T55 records it as unasked, and the question is T50's.", `947fa52`, lines 742-745).
T55's hand-back did the same: "when `T50` adds that line beside `at`, `T50`'s own
Step 6 stop covers it". It is the step 6 case of "a timestamp that is neither `now` nor
the stepped one".

- **The question.** When the clock's reading `now` is behind the held time
  `queue.latest`, which time does the claim hand `new_lease_id`?
- **Option (A):** `new_lease_id(at, queue.last_lease_id)`, the rule's held time
  `at = max(now, queue.latest)`, the same time as `granted_at`. The id's timestamp is
  `granted_at`, or later only when L4 steps a millisecond.
- **Option (B):** `new_lease_id(now, ...)`, the raw reading, as decision 0025's text
  reads ("the id's timestamp is `now`"), written when `now` was a rule's only time.
  Then the id's timestamp can fall before its own `granted_at`. With `latest = 100`, a
  reading of 90 and a last id stamped 95, the id is stamped 95 and `granted_at` is 100.
- **The outside read.** Neon (agy, `gemini-4-neon-xhigh`, headless plan mode, file reads
  only) was asked about alignment with the encoded intent, and wrote
  `ai_tmp/neon-t50b/advice.md`. It recommended (A). Its reasons: decision 0026's "an
  outcome has one time" and "stamps from `at`", the id's timestamp never falling before
  `granted_at`, and T50's library already handing the source the held time.
- **The ruling.** The maintainer ruled on 2026-12-10: "(A) at, the held time
  (Recommended)".

What changed for the ruling:

- the specification's line `let lease_id = new_lease_id(at, queue.last_lease_id)`, and
  the Pull comment (`docs/specs/pachinko.allium`, lines 603-607);
- the comments of `quint/pachinko.qnt` that quote the line;
- the double's `draw_lease_id(at)`, which before the merge was handed `now`, then the
  double's only time;
- the doc comments of `LeaseIds::next` and `next_uuid_v7` in
  `crates/libpachinko/src/lease_ids.rs`, with `UuidV7LeaseIds`, `lib.rs` and
  `LeaseIdError::TimestampOutOfRange`;
- Verification's grep, at `1b61a3b`. This is a delta from the ticket's text, which
  grepped `new_lease_id\(now, ...`.

The ruling needed no change to the production Rust. `Queue` already handed the source
the held time: `peek_now()` is `self.latest.max(self.clock.now())`.

**A dated note (2026-12-10; finding T50-3-A01 of the closing review).** Read this
ticket's Goal and its acceptance criteria under Stop 2 and T55. Where they say "`now`"
or "the reading" for the id's timestamp, or say that `granted_at` stays "`now`" or is
"the reading", read the rule's held time `at = max(now, queue.latest)`. The id's
timestamp equals `granted_at`, or is later only when L4 steps a millisecond. The ticket
text is left as written. The step-8 bullet under "The code, the double, the handbook
(steps 8 to 10)" says `lease_ids.next(now, self.last_lease_id)`, and reads the same way:
its `now` is the held time `granted_at`, as `peek_now()` gave it then and gives it now.
The bullet is left as written.

### Adversarial reviews

Every review ran Codex CLI (`codex exec`, OpenAI Codex v0.175.0 in every log) with
`-m gpt-6.2-sol -c model_reasoning_effort=high -s read-only`. Each lens had its own run,
with two exceptions that put both lenses in one brief: round 2 of T50-2, and the closing
review of T50-3 over the merge of T55. Stdin was closed and `-o` kept the last message,
as the delta at the head of Steps says. Each log's header records
`model: gpt-6.2-sol`, `sandbox: read-only` and `reasoning effort: high`.

At T50-1 and T50-2 the model stood in for the one §14 then named, "Codex with
`-m gpt-6-astra`" (`git show 1fe682d:tickets/CONVENTIONS.md`), by the maintainer's
instruction, as the delta at the head of Steps records. T37 has since merged into the
base, and §14 now names `gpt-6.2-sol` itself, so at T50-3 it is §14's own model.

The executing agent was a remote Gemini builder (agy, `gemini-4-neon-xhigh`) managed by
a local Claude Code manager, so the review ran in a harness the author was not. At every
checkpoint and every round, triage was by a separate fresh-context Claude subagent,
neither a reviewer nor the builder, which wrote `verdicts.md` and edited nothing. The
builder applied the valid fixes from the written verdicts, which is a delta: §14's
Phase 3 has the triage subagents apply them. The raw findings, logs and verdicts stay
under `ai_tmp/review/` and are never committed.

Rows written before the merge of T55 name T50's scenarios by their old ids. `S098` to
`S101` read `S104` to `S107`, as the table under "The closing merges, and Stop 2" maps
them.

#### T50-1 (step 4): the specification and model diff

Run on 2026-12-09 (`America/Los_Angeles`) at `8fdc1e5`, over `1fe682d...8fdc1e5`, two
lenses in parallel (conformance, breakage). Verdicts: `ai_tmp/review/T50-1/verdicts.md`,
by a separate triage subagent, read-only, each counterexample traced by inspection.

Findings: 6 (2 conformance, 4 breakage), all low. Triage marked A1 and B2 valid, A2, B1
and B3 invalid, and B4 a duplicate of A2. The manager overruled A2 to valid, because step
4 says "Correct the sentence". B4 closes with it. No high finding was valid, so there was
one round.

| Finding | Severity | Verdict | Reason, in one line | Outcome |
| --- | --- | --- | --- | --- |
| A1 | low | valid | The comment on `new_lease_id` said no property reads it, but `FiredMatchesGuards` and `ConsumerIdAcceptedOnFirstUse` reach it through the claim's guard | Comment reworded at the same six lines (`660a775`) |
| A2 | low | invalid at triage, valid on the manager's overrule | Triage took the dated note below as the record's way to amend an accepted decision; step 4 says "Correct the sentence" | Decision 0022's sentence now reads "Before T50 a lease had no such key in the Allium ..." (`660a775`) |
| B1 | low | invalid | No property pins `last_lease_id`'s first value, but the Allium has no start rule, that value is T47's, and a property pinning 0 would make the model lead the specification | None; "What T42 and T47 are owed" records T47's debt |
| B2 | low | valid | `t50-claim-gives-lower-lease-id` descended with both leases active, so a property weakened to active leases would still catch it, and the ended-lease clause went unexercised | Mutant re-cut to fire only once an ended lease exists (publish, claim, release, claim); still 21 mutants (`660a775`) |
| B3 | low | invalid | Deleting the always-true id guard is an equivalent mutant; step 4 asks for the guard, like the selection guard beside it, and the check against a bad source is the library's (step 5) | None; A1's comment says the guard always holds |
| B4 | low | invalid, duplicate of A2 | The same sentence of decision 0022 | Closed by A2's fix (`660a775`) |

Nothing was handed back. `660a775` changed only a comment in `quint/pachinko.qnt`, the
one mutant patch and decision 0022 (`just check-quint` at `660a775` is quoted under
step 4). `git diff --stat 660a775 7a60b22 -- quint/ docs/specs/` prints nothing, so the
mutant part rerun at `7a60b22` runs the fixed model and patches. Each new mutant is
caught by the property it targets.

At `7a60b22`, the command, then the last five lines of its log
(`ai_tmp/mutants-7a60b22.log`):

```text
just verify-quint-part pachinko_walk.mutants-1of1 ai_tmp/receipts-7a60b22
verify-quint: t50-claim-gives-lower-lease-id: caught by LeaseIdsNeverReused (16 s, port 62698)
verify-quint: t50-claim-reuses-last-lease-id: caught by UniqueLeaseId (15 s, port 62759)
verify-quint: t50-claim-skips-last-lease-id: caught by LeaseIdsBelowLast (11 s, port 62777)
verify-quint: quint: part pachinko_walk.mutants-1of1 done in 334 s: 21 runs; a receipt, not a verdict
verify-quint-part exit 0
```

This is the mutants part alone, 21 runs, one receipt. It is not a full
`just verify-quint` pass. That pass ran on the merged tree at `1b61a3b`, under
"Verification output".

#### T50-2 (step 6): the two choices and the question

Round 1 ran on 2026-12-09 over the step 5 and step 6 hand-back at `eaa426a` (snapshot
`ai_tmp/review/T50-2/ticket-eaa426a.md`) and the draft question
(`ai_tmp/review/T50-2/question.md`), two lenses in parallel. Verdicts:
`ai_tmp/review/T50-2/verdicts.md`, by a separate triage subagent, read-only, with the
arithmetic redone by hand and the RFC quotations checked against `ai_tmp/rfc9562.txt`.
The verdicts read the code at `8fdc1e5`. `crates/` and `double/` are the same at
`8fdc1e5` and `eaa426a`.

Findings: 14 (7 conformance, 7 breakage). Two were high (C01 = B01). All were valid, C05
only in part. Because of C01 and B01, step 6's conditional stop case 2 held for property
(b). So the layout then proposed (L1) was not chosen on this ticket's authority. It was
put to the maintainer as Question 5, with options L1 to L6 and the stop case each trips.
The fixes landed in `7a60b22`. The maintainer ruled L4 on 2026-12-09 (quoted under "The
two cases the record does not rule, and what the library checks of an id"). Severity is
the reviewer's. Where triage differed, it is shown as "triage:".

| Finding | Severity | Verdict | Reason, in one line | Outcome |
| --- | --- | --- | --- | --- |
| C01 | high | valid | Property (b) is given up: at one encoded timestamp a run seeded 41 grants counters 41 and 42 and a run seeded 42 grants 42 first, where today unequal draws give disjoint ids | Layout put to the maintainer as Question 5, options L1 to L6 each tagged with its stop case (`7a60b22`); ruled L4 |
| C02 | medium | valid | `(k + m - 1) / 2^73` is an upper bound, not exact; zero collisions holds across distinct encoded timestamps, not wall-clock milliseconds; a zero seed "can", not "would", repeat | Question 4 and the hand-back reworded (`7a60b22`) |
| C03 | medium | valid | A timestamp check in `Queue` needs only UUIDv7 bounds, not one layout; 3B-i's Method 1 "benefit" assumed an unruled answer; RFC section 6.12 allows timestamp introspection | 3B's costs and the section 6.12 citation reworded (`7a60b22`) |
| C04 | medium | valid | 2b's "`2^73`+ more leases" holds only on first reaching the last timestamp; 2d's `SystemClock::new` check covers one reading; a conditional option was missing | 2b reworded, 2d split into 2d-i and 2d-ii, 2e added (`7a60b22`) |
| C05 | medium | valid in part | Question 4's summary showed a second random field and a draw per tick, against one 74-bit counter split round `var` and reloaded from one startup seed; the reviewer's count for seed `2^73 - 1` was wrong (`2^73 + 1` grants, `2^73` increments) | Summary rewritten; the fakes' count corrected to `2^74 - 1` increments, `2^74` ids (`7a60b22`) |
| C06 | medium (triage: low to medium) | valid | "Steps only when all 74 counter bits are 1" holds only for a UUIDv7 `last`, so it got ahead of Question 3 | Rule stated as the comparison with `max_v7_at(last_ts)`, all-ones scoped to a UUIDv7 `last` (`7a60b22`) |
| C07 | low | valid | Today's sources issue serial `u64::MAX` once and fail on the next call; RFC section 6.1 concerns one overrun interval, not the end of the timestamp space | Question 1 and its citation reworded (`7a60b22`) |
| B01 | high | valid, duplicate of C01 | As C01; a late action from the first run could reach the second run's lease | As C01 |
| B02 | medium | valid | As C02, and each run reuses its seed, so overlaps at several shared timestamps are correlated, not summed | As C02 (`7a60b22`) |
| B03 | medium | valid | 1a claimed to uphold consequence 1 though the record leaves the end of the ids open, and the summary fixed `Exhausted` before Question 1; its Question 2 half duplicates C04 | 1a's costs and the summary reworded (`7a60b22`) |
| B04 | medium (triage: medium to low) | valid | A validated id type returned by `next` also enforces version and variant, so "only if `Queue` rejects" overclaimed; its timestamp half duplicates C03 | 3A-i names both places for the check; "only if the library rejects" (`7a60b22`) |
| B05 | medium | valid | Through `Queue` a set-back clock hands the source the held `T`, so the planned test hit `now == last_ts`; comparing the id's timestamp with `granted_at` passes with a discarded second read | Rule text fixed (`7a60b22`); the test notes carried to step 7 (`d524c21`, round 2's 2b-06) |
| B06 | medium | valid | A raw `last` with `var = 0b11` makes a counter-only successor return a value below `last` | Arithmetic stated for every 128-bit `last` (`7a60b22`); non-canonical `last` unit tests carried to step 7 |
| B07 | low | valid | As C05 for the summary; section 6.2 says `rand_b` SHOULD be used, not alone; its reseeding algorithm is a MAY; "zero unused" should be "no higher" | The two departures and the rollover wording reworded (`7a60b22`) |

Round 2 ran on 2026-12-09 at `7a60b22`, because a high finding was valid. It was one run
over the fix diff (`ai_tmp/review/T50-2-2/fix.diff`), the revised question and the ticket
at `7a60b22`, with both lenses in one brief. Verdicts:
`ai_tmp/review/T50-2-2/verdicts.md`, by a separate triage subagent, read-only. Findings:
nine (2b-01 to 2b-09), none high, all valid. The builder applied them in `d524c21`,
together with the Stop 1 rulings. With no high finding and §14's limit of two rounds,
no third round ran.

| Finding | Severity | Verdict | Reason, in one line | Outcome |
| --- | --- | --- | --- | --- |
| 2b-01 | medium (triage: medium to low) | valid | A timestamp check that lets a layout step early at a full dedicated counter cannot rest on UUIDv7 bounds alone (L2's counter `1023` against `1022`) | Sentence added to step 5's timestamp-check option (`d524c21`) |
| 2b-02 | medium (triage: medium to low) | valid | `now >= 2^48` with `last = MAX_UUIDV7` falls under both Question 1 and Question 2; "never fails during `next`" overstated case 1 | Case 1 line scoped to ordinary use; overlap note beside the quoted rulings (`d524c21`) |
| 2b-03 | medium (triage: medium to low) | valid | L1's bound fails if conditioned on the shared timestamps, since a run's claims can depend on its own seed | Bound stated for per-timestamp caps fixed before the draws (`d524c21`) |
| 2b-04 | medium (triage: medium to low) | valid | L4's overlap condition lost its sign (seeds 41 and 42 with 4,096 and 4,097 grants do not overlap) | Signed `floor` bounds for both forms (`d524c21`) |
| 2b-05 | low | valid | `var = 0b11` with `rand_a = 0xfff` has no same-timestamp carry; the `2^73` headroom belongs to a timestamp entered at the seed | Carry example and headroom reworded (`d524c21`) |
| 2b-06 | low | valid | Step 7's one-read test still passed a discarded second read, and round 1's step 7 notes existed only in the builder's `ai_tmp/` | "Carried from checkpoint T50-2 for step 7" added to the step 5 hand-back (`d524c21`) |
| 2b-07 | low | valid | L3-raise is two phases, not L1's `+1` counter; L2's and L3's zero-started counter is a variation the RFC does not require | L3-raise, L2 and L3 entries reworded (`d524c21`) |
| 2b-08 | low | valid | L6 listed the `just lock` authorisation without asking for it | Hand-back reworded; L6 was not chosen, so no `just lock` is needed (`d524c21`) |
| 2b-09 | low | valid | Question 4b named persisting `last_lease_id` as the one design, where decision 0025 fixes no mechanism | 4b's cost recorded as a restart-safe allocation or recovery mechanism, design open (`d524c21`) |

Nothing was handed back at T50-2. Steps 5 and 6 are design and hand-back text and run no
verification command of their own. Round 2 over the fix diff was the reread.

#### T50-3 (step 11), round 1: the whole diff

Run on 2026-12-10 at `e7e78f7`, the merge of `origin/quint-spec` at `fe3f5d3`, over
`fe3f5d3...e7e78f7` (78 files), two lenses in parallel, with §14's own model. Verdicts:
`ai_tmp/review/T50-3/verdicts.md`, by a separate triage subagent, read-only (`git`, `rg`,
`sed` and `python3 -I` on the helpers' arithmetic; no `cargo` or `just`).

Findings: 21 (9 conformance, 12 breakage): 15 valid, 5 invalid and 1 split, with B09's
`Cargo.toml` half handed back. None was high, so no round ran over these fixes. The
closing review below ran because the base moved. Pairs with the same claim: A01 = B06,
A03 = B02, A08 = B10. The builder applied 11 of the valid findings in `22978c1`, from
the verdicts. The manager carries the other 4 (A07, B05, B08, B12) in these notes and in
the closing Verification rerun.

| Finding | Severity | Verdict | Reason, in one line | Outcome |
| --- | --- | --- | --- | --- |
| A01 | medium | invalid | Reseeding within one timestamp needs a `last` from another seed at that millisecond; the output meets the trait contract and Question 3; one seed per run cannot reach it | None |
| A02 | medium | invalid | The double's suite is outside `just check` by design (`docs/project/repository-map.md`), and T50's Verification runs `just python-double` | None; B03 takes the narrower point |
| A03 | medium | valid | The malformed-id loop in `crates/pachinko/tests/http.rs` sends renew and ack only, so `nack` or `release` could start normalising unseen | `nack` and `release` added to the loop (`22978c1`) |
| A04 | low | valid | The double's S098 (now S104) leaves the set-back claim's `granted_at` and `expires_at` unasserted; the Rust half is B04 | The fourth lease's times asserted in `double/tests/test_pull.py` (`22978c1`) |
| A05 | low | valid in part | N05's heading "which the specification does not declare" is now false; finding 3's question stands as asked, as `double/SPEC-NOTES.md` keeps each question | N05 heading and its anchor renamed (`22978c1`) |
| A06 | low | valid | `docs/explanation/architecture.md` offers "restore `last_lease_id`" as a mechanism decision 0025 leaves open | Requirement restated with no mechanism (`22978c1`) |
| A07 | low | valid | `docs/how-to/test-and-debug.md` and `docs/how-to/work-with-the-specs.md` were edited outside Files touched, and the acceptance criteria require both | Recorded as a delta in these notes (manager); not reverted |
| A08 | low | valid | `CHANGELOG.md` shows `NotAboveLast(LeaseId)`; the enum declares `NotAboveLast { given: LeaseId, last: LeaseId }` | Changelog line corrected (`22978c1`) |
| A09 | low | invalid | The new `Snapshot` field's order mirrors `entity Queue`; every constructor in the tree uses keywords, and the double promises no positional compatibility | None |
| B01 | medium | invalid | `; echo "exit $?"` on each line is §11's house form, used by 31 tickets; the block is read, and `just check`'s last line is the gate | None |
| B02 | medium | valid, same as A03 | As A03 | As A03 (`22978c1`) |
| B03 | medium (triage: low) | valid | Changing `<=` to `<` leaves S099 (now S105) green, since the equal-id cases still raise the registry's duplicate-key `Defect` | `assertRaisesRegex(Defect, "is not above last_lease_id")` in S099, now S105 (`22978c1`) |
| B04 | medium (triage: low) | valid | The rollover claim runs on a fixed `FakeClock`, which hides a second read, and the stored `granted_at` is unasserted | Counting clock and stored `granted_at` asserted in `crates/libpachinko/tests/queue/pull.rs` (`22978c1`) |
| B05 | medium (triage: low) | valid | The obligation `diff` does not assert `rule-failure.PullClaimsFrontPocket.4` or the `when-set` tag, so the block's comment is unenforced | Extra probes in the closing Verification rerun, recorded as additions; the comment goes to Open points (manager) |
| B06 | low | invalid, same as A01 | As A01 | None |
| B07 | low | valid | Changing `now > MAX_TS_48` to `>=` leaves the double green, since no test grants an id at `MAX_TS_48` | A grant at `MAX_TS_48` asserted in `double/tests/test_effects.py` (`22978c1`) |
| B08 | low | valid | The scope probes cannot see `expires_at` in the module's `Batch` or a changed lease-route reply | Extra probes, each with a positive control, in the closing Verification rerun (manager) |
| B09 | low | split: `Cargo.toml` half handed back, `CHANGELOG.md` half invalid | The `getrandom` comment at `Cargo.toml:38` still says the source "draws its epoch", and `Cargo.toml` is outside Files touched since `getrandom` stayed; the stale `CHANGELOG.md` entry is an earlier ticket's history, and T50's entry names the replacement | Handed back (under "Handed back") |
| B10 | low | valid, same as A08 | As A08 | As A08 (`22978c1`) |
| B11 | low | valid | The example id cannot be an L4 first grant (low nine bits `0x18f`, guard bit set), and `docs/reference/http-api.md` pairs it with an `expires_at` before its timestamp | `expires_at` set to `1762501066784` and the id to `019a5d3b-6c40-74c3-98c4-dc0c0c073800` (`22978c1`); the spelling gate passed, and both stand in `docs/reference/http-api.md` at lines 66-67 and 73-74 |
| B12 | low | valid | A bare `just semver` baselines on the merge base with `origin/main` (`611a86e`), not T50's base `fe3f5d3` | `just semver origin/quint-spec` in the closing Verification rerun, recorded as a delta (manager) |

Handed back under §11, not applied: B09's `Cargo.toml` comment, written under "Handed
back".

Carried by the manager, not by a fix commit:

- A07: the delta for `docs/how-to/test-and-debug.md` (the lease-read transcript gains
  `"lease_id":"…"`) and `docs/how-to/work-with-the-specs.md` (the `verify-quint` counts:
  39 properties, 21 mutants, 42 and 51 runs). Each held a sentence T50 made false. No
  other lane lists either page.
- B05 and B08: the extra probes in the closing Verification rerun, quoted as additions to
  the block, each to its stated exit status. B05's unenforced comment ("The three ids the
  base already tags are not a pass") goes under Open points.
- B12: `just semver origin/quint-spec` beside the bare `just semver` in the closing
  Verification rerun, recorded as a delta from the block.

Round 1's rerun is the Verification output below, at `1b61a3b`. Round 1's fixes
(`22978c1`) were merged with T55 (`6e2fd9d`) before the block was quoted. A `just check`
at `22978c1` ended green, but the merge made it stale (§11), so the whole block ran once
on the merged tree.

#### T50-3 (step 11), closing review over the T55 merge

The base moved after round 1: `origin/quint-spec` merged T55 at `947fa52`. The closing
review has to cover the tree that lands, so a second T50-3 run reviewed the merge.

Run on 2026-12-10 at `1b61a3b`. It was one Sol run, with both lenses in one brief
(conformance A, breakage B), the same harness and flags as above (log header:
`model: gpt-6.2-sol`, `sandbox: read-only`, `reasoning effort: high`). The brief is
`ai_tmp/review/T50-3-2/brief.md`. It covered three diffs:

- `git show --cc 6e2fd9d`, the conflict resolutions;
- `git diff 947fa52 HEAD`, T50's whole change on the new base;
- `git diff 22978c1 HEAD`, what the merge changed in T50.

The brief also named the binding rulings: Stop 2, T55's ruling (c) and the L4 and Q1 to
Q4 rulings. The findings are in `ai_tmp/review/T50-3-2/findings.md` and the verdicts in
`ai_tmp/review/T50-3-2/verdicts.md`. Triage was by a separate triage subagent, read-only
(`git`, `rg`, `sed`; no `just`, `cargo` or `python`), while the Verification run below
was live.

Findings: 6 (2 breakage, 4 conformance). A01 and A04 are valid with a fix. B01 is split:
its double half is valid with a fix, and its Rust half is invalid. A02 and A03 are valid
and handed back. B02 is invalid. No valid finding is high, so no further round runs
(§14, "Rounds"). These ids are the closing run's own. Its A01 to A04 and B01 to B02 are
not round 1's findings of the same names. Severity is the reviewer's; triage's is shown
as "triage:".

| Finding | Severity | Verdict | Reason, in one line | Outcome |
| --- | --- | --- | --- | --- |
| B01 | medium (triage: low) | split: the double half valid, the Rust half invalid | At `947fa52` T55's S103 granted descending ids (30, then 10); the merge made them rise, because `Queue` now refuses a lower id. Through `Queue` the id order is the grant order, so no Rust test can tell them apart, and the registry unit test `equal_expiry_due_order_follows_grant_order_not_id_or_extension_order` (`crates/libpachinko/src/queue/leases.rs`) keeps T55's descending-id control. The double had no such control: `due_lapses` keyed on `(expires_at, lease.id)` would pass every test | Double: `test_due_lapses_break_equal_expiries_by_grant_order_not_lease_id`, on a hand-built `Snapshot` with descending ids, in `double/tests/test_expiry.py` (`8f46a43`), shown red below. Rust: none |
| B02 | low | invalid | `next_grant_seq` is private to `Leases` and is only an ordering key, so a gap left by a failed claim changes no order; the claim reserves it after the id's checks anyway, and `Snapshot` rightly leaves out a counter the specification does not have (decision 0026 rules "the order, and not how an implementation keeps it") | None |
| A01 | low | valid (the ticket text); the `double/README.md` half invalid for T50 | The Goal and the acceptance criteria still say "`now`" and "the reading" for the id's timestamp and for `granted_at`, where Stop 2 and T55 make both `at`; `double/README.md:284` is byte-identical at `947fa52` and is T55's | The dated note under "The closing merges, and Stop 2"; the Goal and the criteria are left as written; the README line is listed under "Handed back" as T55's residue |
| A02 | low | valid, handed back | The tied-expiries figure shows Rust reclaiming A with a scripted id below B's, a claim T50 now refuses (`NotAboveLast`); the figure's source and SVG are outside Files touched, and its alt text must match them | Handed back under "Handed back" |
| A03 | low | valid, handed back; the same as round 1's B09 | The `getrandom` note in `Cargo.toml` still says the source "draws its epoch"; `Cargo.toml` is in Files touched only if `getrandom` went unused | Handed back under "Handed back" |
| A04 | low | valid | Decision 0022 says the properties no mutant aims at are "today ... twenty-three of the forty"; at `1b61a3b` the 21 mutants aim at 19 distinct properties of 39, which leaves 20 | Line corrected to "twenty of the thirty-nine", and a sentence added to the T50 note (`8f46a43`) |

The builder applied A04 and the double half of B01 in `8f46a43`, from the verdicts. It
showed B01's test red on the remote builder before the commit. By the builder's report,
the run sat on top of `1b61a3b` with uncommitted changes: the new test, and
`double/pachinko_double/expiry.py:71` keyed on `(lease.expires_at, lease.id)`. The lines
below are from the builder's pane, re-indented, with the pane's wrapping kept. The pane
did not show the exit status.

```text
FAIL: test_due_lapses_break_equal_expiries_by_grant_order_not_lease_id
(tests.test_expiry.LatestTimeAndTickOrderTest.test_due_lapses_break_equal_ex
piries_by_grant_order_not_lease_id)
AssertionError: Tuples differ: (Leas[167 chars]8709770, pocket='b',
consumer='c2', status=<Le[214 chars]one)) != (Leas[167 chars]8709780,
pocket='a', consumer='c1', status=<Le[214 chars]one))
First differing element 1:
Lease[21 chars]8709770, pocket='b', consumer='c2', status=<Le[67 chars]None)
Lease[21 chars]8709780, pocket='a', consumer='c1', status=<Le[67 chars]None)
```

With the id in the key, the lease the snapshot lists second (pocket `b`, the lower id)
lapses before the one it lists first, where the test expects the listed order, which
stands for grant order. The builder then put the key back to
`lease.expires_at` and reported `just python-double` green (307 tests). That green run
is requoted at `ffa0a2f` under "Verification output".

The manager carries A01 (the dated note), A02 and A03 (under "Handed back"). `8f46a43`
touched only `docs/decisions/0022-quint-model-of-the-queue.md` and
`double/tests/test_expiry.py`. The closing rerun is the whole Verification block at
`ffa0a2f`, under "Verification output".

### Verification output

#### At `1b61a3b` (2026-12-10)

The whole block ran at `1b61a3b`, the merge of T55 plus the Stop 2 grep. It ran under
`bash -v`, so each command is echoed before its output. The run was local, with the
worktree clean. The diff stat in the block (80 files, 3,674 insertions and 858
deletions) is `origin/quint-spec...1b61a3b`'s. At `8f46a43` it would read 3,692 and
859.

Deltas from the block as the ticket writes it:

- **`base=origin/quint-spec`, not `origin/main`.** It is the base step 0 named.
- **The grep for the claim's line looks for `new_lease_id\(at, ...`.** That is Stop 2,
  committed in `1b61a3b`.

The lines are copied from the log. Each `[... ...]` line marks lines left out. Nothing
in the fence is reworded.

The bare `just semver` baselines on `611a86e1`, the merge base with `origin/main`, and
prints "no semver update required". It says nothing about T50's breaks against its own
base. Those are in the extra probe for B12 below.

```text
set -o pipefail
base=origin/quint-spec
just check-specs; echo "exit $?"
[... the checker's JSON report elided ...]
allium check: 1 specifications, no diagnostics and no findings.
exit 0
just analyse-specs; echo "exit $?"
[... the checker's JSON report elided ...]
allium analyse: 1 specifications, no diagnostics and no findings.
exit 0
just plan-spec pachinko; echo "exit $?"
[... 4,465 lines of the plan's JSON elided ...]
  "version": 3
}
exit 0
# the id, the last id, the black box, the restating requires and the recording
# ensures are in the module: each prints 1 or more, exit 0
rg -c '^    id: Integer$' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
rg -c '^    last_lease_id: Integer$' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
rg -c 'let lease_id = new_lease_id\(at, queue\.last_lease_id\)' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
rg -c 'requires: lease_id > queue\.last_lease_id' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
rg -c 'ensures: queue\.last_lease_id = lease_id' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
rg -c 'lease: Lease\{id: lease_id\}' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
rg -c '^            lease\.id$' docs/specs/pachinko.allium; echo "exit $?"
1
exit 0
# the two invariants and the guarantee: prints 3, exit 0
rg -c 'invariant UniqueLeaseId|invariant LeaseIdsBelowLast|@guarantee LeaseIdsNeverReused' \
  docs/specs/pachinko.allium; echo "exit $?"
3
exit 0
# positive control: the module is read and the Batch is found (exit 0)
rg -c 'ensures: Batch\(' docs/specs/pachinko.allium; echo "exit $?"
2
exit 0
# nothing of T51 or T52 landed: rg must exit 1, so this prints "exit 0"
rg -n 'Renewed\(|Marked\(|Released\(|Published\(|when: (Ack|Nack|Renew|Release)\(consumer, lease_id' \
  docs/specs/pachinko.allium
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
# positive control: the trees are read and a lease id is spoken of (exit 0)
rg -c -i 'lease id' crates docs/reference docs/explanation README.md double/pachinko_double \
  | head -3; echo "exit $?"
double/pachinko_double/invariants.py:1
docs/reference/testing.md:6
docs/reference/http-api.md:2
exit 0
# stale text 1: no page, comment or name states the old form: rg must exit 1
rg -n -U -i '32(\s|_|//[/!]?|#)+(lower-case(\s|//[/!]?|#)+)?hex|NotThirtyTwoHexDigits|carries no `lease_id`' \
  crates docs/reference docs/explanation docs/project docs/how-to README.md \
  double/pachinko_double double/tests double/README.md
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
# stale text 2: no text calls the id the double's, or an epoch and a serial: rg must exit 1
rg -n -U -i "the double's, not the specification's|exposes no lease identity|EpochSerial|source's epoch|epoch drawn once|64-bit epoch" \
  crates docs/reference docs/explanation README.md \
  double/pachinko_double double/tests double/README.md
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
# decision 0019 carries its revision: both must match (exit 0)
rg -c 'Lease ids' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
1
exit 0
rg -c '0025' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
1
exit 0
# each of the three scenarios on the id and the lease view is still tagged in the
# library. The search matches a whole tag line and writes to a file, and its status
# is tested with the count of distinct ids: a longer id such as S0270, one or two
# tags, or a search that failed on any input is not a pass (rg exit 0, then exit 0,
# "3 of 3"). The tags are there before the change too; step 7's red runs are what
# show the tests assert the id
mkdir -p ai_tmp
rg -o --no-filename -r '$1' '^\s*// scenario: (S0(?:27|76|90))$' crates/libpachinko/tests/queue \
  >| ai_tmp/t50-scenarios.txt
rc=$?; echo "rg exit $rc (must be 0)"
rg exit 0 (must be 0)
sort -u ai_tmp/t50-scenarios.txt >| ai_tmp/t50-scenarios-uniq.txt
sort_rc=$?
n=$(wc -l < ai_tmp/t50-scenarios-uniq.txt)
wc -l < ai_tmp/t50-scenarios-uniq.txt
wc_rc=$?
n=${n:-0}; n=$((n))
if [ "$rc" -eq 0 ] && [ "$sort_rc" -eq 0 ] && [ "$wc_rc" -eq 0 ] && [ "$n" -eq 3 ]; then echo "exit 0 ($n of 3)"; else echo "exit 1 ($n of 3)"; fi
exit 0 (3 of 3)
rg -n '^\s*// scenario: S028$' crates/pachinko/tests/http.rs; echo "exit $?"
247:// scenario: S028
exit 0
# each of the three new obligations is tagged, on a line that is a tag and nothing
# else, with the search's status tested as above (rg exit 0, then exit 0, "3 of 3")
rg -o --no-filename -r '$1' \
  '^\s*// obligation: (invariant\.UniqueLeaseId|invariant\.LeaseIdsBelowLast|guarantee\.LeaseIdsNeverReused)$' \
  crates >| ai_tmp/t50-obligations.txt
rc=$?; echo "rg exit $rc (must be 0)"
rg exit 0 (must be 0)
sort -u ai_tmp/t50-obligations.txt >| ai_tmp/t50-obligations-uniq.txt
sort_rc=$?
n=$(wc -l < ai_tmp/t50-obligations-uniq.txt)
wc -l < ai_tmp/t50-obligations-uniq.txt
wc_rc=$?
n=${n:-0}; n=$((n))
if [ "$rc" -eq 0 ] && [ "$sort_rc" -eq 0 ] && [ "$wc_rc" -eq 0 ] && [ "$n" -eq 3 ]; then echo "exit 0 ($n of 3)"; else echo "exit 1 ($n of 3)"; fi
exit 0 (3 of 3)
# the claim rule's rule-failure ids that are tagged are exactly the ids the planner
# prints for it, the new one among them (.4, or .5 where T46's requires has merged):
# each list is written with its status shown (exit 0 each), neither is empty, and
# diff prints nothing (exit 0). The three ids the base already tags are not a pass
just plan-spec pachinko >| ai_tmp/t50-plan.json; echo "exit $?"
.tools/bin/allium plan "docs/specs/$1.allium"
exit 0
rg -o 'rule-failure\.PullClaimsFrontPocket\.[0-9]+' ai_tmp/t50-plan.json | sort -u \
  >| ai_tmp/t50-planned.txt; echo "exit $?"
exit 0
rg -o --no-filename -r '$1' \
  '^\s*// obligation: (rule-failure\.PullClaimsFrontPocket\.[0-9]+)$' crates | sort -u \
  >| ai_tmp/t50-tagged.txt; echo "exit $?"
exit 0
if [ -s ai_tmp/t50-planned.txt ] && [ -s ai_tmp/t50-tagged.txt ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
diff ai_tmp/t50-planned.txt ai_tmp/t50-tagged.txt; echo "exit $?"
exit 0
# the two tags step 5 may have moved still have a home (exit 0 each)
rg -c 'obligation: rule-success\.PullWithinLease$' crates; echo "exit $?"
crates/libpachinko/tests/queue/expiry.rs:1
crates/libpachinko/tests/queue/lease.rs:1
crates/libpachinko/tests/queue/pull.rs:2
exit 0
rg -c 'obligation: rule-success\.PullFindsNoPocket$' crates; echo "exit $?"
crates/libpachinko/tests/queue/pull.rs:2
crates/pachinko/tests/http.rs:1
exit 0
# positive control: the diff against the base is read and lists this ticket's files (exit 0)
git diff --stat "${base}...HEAD" | tail -1; echo "exit $?"
 80 files changed, 3674 insertions(+), 858 deletions(-)
exit 0
# loadgen is untouched against the base: must print nothing, unless step 8 moved it
git diff --stat "${base}...HEAD" -- loadgen; echo "exit $?"
exit 0
just test-loadgen; echo "exit $?"
cargo test --manifest-path loadgen/Cargo.toml --locked
[... the build and the 14 test lines elided ...]
test result: ok. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

exit 0
if [ -f quint/pachinko.qnt ]; then
  just check-quint; echo "exit $?"
  # the recipe list is read, and holds check-quint, before its silence on
  # verify-quint counts: a list that was not read stops the block (exit 1)
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    echo "verify-quint discovery failed; stop" >&2; exit 1
  fi
  case " $recipes " in
    *" check-quint "*) ;;
    *) echo "verify-quint discovery control failed (check-quint missing); stop" >&2; exit 1 ;;
  esac
  case " $recipes " in
    *" verify-quint "*) just verify-quint; echo "exit $?" ;;
    *) echo "verify-quint: absent from the validated recipe list" ;;
  esac
fi
[... the check-quint script lines elided ...]
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
exit 0
just --summary
just --summary exit 0 (must be 0)
verify-quint: quint: 1 instance, 39 properties, 10 witnesses, 21 mutants
[... 50 lines elided: the property list and the plan of the 10 passes, the canary violated, 10 passes held, 10 witnesses reached and the 18 earlier mutants caught ...]
verify-quint: t50-claim-gives-lower-lease-id: caught by LeaseIdsNeverReused (14 s, port 58852)
verify-quint: t50-claim-reuses-last-lease-id: caught by UniqueLeaseId (13 s, port 58872)
verify-quint: t50-claim-skips-last-lease-id: caught by LeaseIdsBelowLast (9 s, port 58889)
verify-quint: pachinko_walk: 39 properties hold for 5 steps, in 10 pass runs
[... the not-mutation-tested list elided ...]
verify-quint: quint: verified in 2541 s: 1 instance, 39 properties, 10 witnesses, 21 mutants, 42 runs, 1 receipt
exit 0
if [ -d double ]; then
  just python-double; echo "exit $?"
fi
python -B -c 'import sys; v = sys.version.split()[0]; print("python-double: Python", v); sys.exit(0 if sys.version_info >= (3, 14) else "python-double: needs Python 3.14 or newer, found " + v)'
python-double: Python 3.14.10
PACHINKO_DOUBLE_SUITE=recipe python -B -m unittest discover -s double/tests -t double -p 'test*.py'
[... one line of 306 test dots elided ...]
----------------------------------------------------------------------
Ran 306 tests in 0.157s

OK
exit 0
just test; echo "exit $?"
INSTA_UPDATE=no cargo nextest run --workspace --all-features --locked
[... the build and 311 PASS lines elided ...]
     Summary [   2.308s] 311 tests run: 311 passed, 0 skipped
[... the doctests elided ...]
test result: ok. 26 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s

all doctests ran in 0.48s; merged doctests compilation took 0.23s
exit 0
just coverage; echo "exit $?"
INSTA_UPDATE=no cargo llvm-cov nextest --workspace --all-features --locked --no-report
[... the build and 311 PASS lines elided ...]
     Summary [   2.334s] 311 tests run: 311 passed, 0 skipped
cargo llvm-cov report --fail-under-lines 90
warning: 10 functions have mismatched data
Filename                                Regions    Missed Regions     Cover   Functions  Missed Functions  Executed       Lines      Missed Lines     Cover    Branches   Missed Branches     Cover
[... the per-file rows elided ...]
---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
TOTAL                                      8336               139    98.33%         636                 5    99.21%        4982                50    99.00%           0                 0         -
mkdir -p target/llvm-cov
cargo llvm-cov report --lcov --output-path target/llvm-cov/lcov.info

    Finished report saved to target/llvm-cov/lcov.info
exit 0
just effects; echo "exit $?"
sh scripts/check-effects.sh
effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs;
effects: the fixture trips every ban exactly once, and pachinko trips none.
exit 0
just deps-unused; echo "exit $?"
cargo shear
shear/summary

  ✓ no issues found
exit 0
just semver; echo "exit $?"
cargo update --workspace --locked --offline
[... the lock and pin checks elided ...]
semver: libpachinko baseline 611a86e1bf72cd5db20a68d61ed6dab6efa42fcc
     Cloning 611a86e1bf72cd5db20a68d61ed6dab6efa42fcc
    Building libpachinko v0.1.0 (current)
       Built [   1.937s] (current)
     Parsing libpachinko v0.1.0 (current)
      Parsed [   0.003s] (current)
    Building libpachinko v0.1.0 (baseline)
       Built [   0.111s] (baseline)
     Parsing libpachinko v0.1.0 (baseline)
      Parsed [   0.000s] (baseline)
    Checking libpachinko v0.1.0 -> v0.1.0 (no change; assume minor)
     Checked [   0.003s] 202 checks: 202 pass, 58 skip
     Summary no semver update required
    Finished [   2.248s] libpachinko
exit 0
just check-docs; echo "exit $?"
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 57 pages and 58 canonical topics.
exit 0
just check; echo "exit $?"
bg-project-check run
[... the full gate, which reruns the recipes above, elided ...]
==> just check-clean
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
exit 0
git status --short; echo "exit $? (must print nothing)"
exit 0 (must print nothing)
```

Extra probes at `1b61a3b`, for round-1 findings B05, B08 and B12 of T50-3. They are
additions to the block, run as one script after it, under `bash -v`. Each runs to its
stated exit status.

- **B05.** The new rule-failure id `.4` is tagged, and the planner's `when-set` ids for
  the claim rule equal the tagged ones.
- **B08.** A positive control comes first. Then: the diff adds no `expires_at` to the
  module (T51), and the lease-action reply structs gain nothing (T52).
- **B12.** `just semver` runs against this ticket's base.

The semver lints' descriptions are left out, and so are the absolute file paths at the
end of each "Failed in" line (", previously in file ...", " in ...", ", in file ...").
The same lines were trimmed the same way at `801b6b0`.

```text
set -o pipefail
base=origin/quint-spec
# B05: the new failure id .4 is tagged on a tag-only line (exit 0, prints 1+)
rg -c '^\s*// obligation: rule-failure\.PullClaimsFrontPocket\.4$' crates; echo "exit $?"
crates/libpachinko/tests/queue/pull.rs:1
exit 0
# B05: the planner's when-set ids for the claim rule equal the tagged ones (diff exit 0)
rg -o 'when-set\.PullClaimsFrontPocket\.[A-Za-z_.]+' ai_tmp/t50-plan.json | sort -u >| ai_tmp/t50-ws-planned.txt; echo "exit $?"
exit 0
rg -o --no-filename -r '$1' '^\s*// obligation: (when-set\.PullClaimsFrontPocket\.[A-Za-z_.]+)$' crates | sort -u >| ai_tmp/t50-ws-tagged.txt; echo "exit $?"
exit 0
if [ -s ai_tmp/t50-ws-planned.txt ] && [ -s ai_tmp/t50-ws-tagged.txt ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
diff ai_tmp/t50-ws-planned.txt ai_tmp/t50-ws-tagged.txt; echo "exit $?"
exit 0
# B08: positive control, the diff against the base touches the module (exit 0)
git diff "${base}...HEAD" -- docs/specs/pachinko.allium | rg -c '^\+'; echo "exit $?"
50
exit 0
# B08: no T51 change: the diff adds no expires_at to the module (rg must exit 1)
git diff "${base}...HEAD" -- docs/specs/pachinko.allium | rg -n '^\+.*expires_at'
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
# B08: no T52 change: the HTTP lease-action reply structs gain no lease_id (rg must exit 1)
git diff "${base}...HEAD" -- crates/pachinko/src/http/leases.rs crates/pachinko/src/http.rs | rg -n '^\+.*(struct .*Reply|Released|Renewed|Marked)'
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
# B12: semver against this ticket's base
just semver "$base"; echo "exit $?"
cargo update --workspace --locked --offline
[... the lock and pin checks elided ...]
semver: libpachinko baseline origin/quint-spec
     Cloning origin/quint-spec
    Building libpachinko v0.1.0 (current)
       Built [   0.152s] (current)
     Parsing libpachinko v0.1.0 (current)
      Parsed [   0.004s] (current)
    Building libpachinko v0.1.0 (baseline)
       Built [   1.801s] (baseline)
     Parsing libpachinko v0.1.0 (baseline)
      Parsed [   0.003s] (baseline)
    Checking libpachinko v0.1.0 -> v0.1.0 (no change; assume minor)
     Checked [   0.008s] 202 checks: 199 pass, 3 fail, 0 warn, 58 skip

--- failure enum_variant_missing: pub enum variant removed or renamed ---
[... the lint's description elided ...]
Failed in:
  variant ParseLeaseIdError::NotThirtyTwoHexDigits
  variant LeaseIdError::StillActive

--- failure method_parameter_count_changed: pub method parameter count changed ---
[... the lint's description elided ...]
Failed in:
  libpachinko::LeaseView::new takes 3 parameters [...], but now takes 4 parameters [...]

--- failure trait_method_parameter_count_changed: pub trait method parameter count changed ---
[... the lint's description elided ...]
Failed in:
  LeaseIds::next now takes 2 instead of 0 parameters

     Summary semver requires new major version: 3 major and 0 minor checks failed
    Finished [   2.188s] libpachinko
error: recipe `semver` failed with exit code 100
exit 100
```

`just semver origin/quint-spec` exits 100 on three failed major checks, which name four
items. Each is a break this ticket intends, under decision 0025, and each is recorded in
`CHANGELOG.md`:

- `ParseLeaseIdError::NotThirtyTwoHexDigits` goes, because the wire form is now the
  36-character hyphenated lower-case UUID (`ParseLeaseIdError::Malformed`).
- `LeaseIdError::StillActive` is replaced by `NotAboveLast { given, last }`.
- `LeaseView::new` takes the lease's `lease_id`.
- `LeaseIds::next` is handed the time and the last id granted.

#### At `ffa0a2f` (2026-12-10)

The whole block and the extra probes were run again at `ffa0a2f`, the commit that first
carried these notes, after the closing review's fixes (`8f46a43`) and with the worktree
clean. It started at 14:59 and ended at 15:40 (`America/Los_Angeles`). Against
`1b61a3b`, `ffa0a2f` adds the closing review's fixes (`docs/decisions/0022-quint-model-of-the-queue.md`,
`double/tests/test_expiry.py`), these notes, `tickets/README.md`'s status and one line
of `CHANGELOG.md` (the manager's: `LeaseIds::next`'s parameter named `now`, as in the
code). The lines below are every command line of the block, as `bash -v` echoed it, and
every status and result line it printed; the build, test and plan output between them
is left out. Nothing printed `exit 1`.

```text
set -o pipefail
base=origin/quint-spec
just check-specs; echo "exit $?"
exit 0
just analyse-specs; echo "exit $?"
exit 0
just plan-spec pachinko; echo "exit $?"
exit 0
rg -c '^    id: Integer$' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c '^    last_lease_id: Integer$' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c 'let lease_id = new_lease_id\(at, queue\.last_lease_id\)' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c 'requires: lease_id > queue\.last_lease_id' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c 'ensures: queue\.last_lease_id = lease_id' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c 'lease: Lease\{id: lease_id\}' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c '^            lease\.id$' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c 'invariant UniqueLeaseId|invariant LeaseIdsBelowLast|@guarantee LeaseIdsNeverReused' \
  docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -c 'ensures: Batch\(' docs/specs/pachinko.allium; echo "exit $?"
exit 0
rg -n 'Renewed\(|Marked\(|Released\(|Published\(|when: (Ack|Nack|Renew|Release)\(consumer, lease_id' \
  docs/specs/pachinko.allium
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
rg -c -i 'lease id' crates docs/reference docs/explanation README.md double/pachinko_double \
  | head -3; echo "exit $?"
exit 0
rg -n -U -i '32(\s|_|//[/!]?|#)+(lower-case(\s|//[/!]?|#)+)?hex|NotThirtyTwoHexDigits|carries no `lease_id`' \
  crates docs/reference docs/explanation docs/project docs/how-to README.md \
  double/pachinko_double double/tests double/README.md
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
rg -n -U -i "the double's, not the specification's|exposes no lease identity|EpochSerial|source's epoch|epoch drawn once|64-bit epoch" \
  crates docs/reference docs/explanation README.md \
  double/pachinko_double double/tests double/README.md
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
rg -c 'Lease ids' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
exit 0
rg -c '0025' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
exit 0
mkdir -p ai_tmp
rg -o --no-filename -r '$1' '^\s*// scenario: (S0(?:27|76|90))$' crates/libpachinko/tests/queue \
  >| ai_tmp/t50-scenarios.txt
rc=$?; echo "rg exit $rc (must be 0)"
rg exit 0 (must be 0)
sort -u ai_tmp/t50-scenarios.txt >| ai_tmp/t50-scenarios-uniq.txt
sort_rc=$?
n=$(wc -l < ai_tmp/t50-scenarios-uniq.txt)
wc_rc=$?
n=${n:-0}; n=$((n))
if [ "$rc" -eq 0 ] && [ "$sort_rc" -eq 0 ] && [ "$wc_rc" -eq 0 ] && [ "$n" -eq 3 ]; then echo "exit 0 ($n of 3)"; else echo "exit 1 ($n of 3)"; fi
exit 0 (3 of 3)
rg -n '^\s*// scenario: S028$' crates/pachinko/tests/http.rs; echo "exit $?"
exit 0
rg -o --no-filename -r '$1' \
  '^\s*// obligation: (invariant\.UniqueLeaseId|invariant\.LeaseIdsBelowLast|guarantee\.LeaseIdsNeverReused)$' \
  crates >| ai_tmp/t50-obligations.txt
rc=$?; echo "rg exit $rc (must be 0)"
rg exit 0 (must be 0)
sort -u ai_tmp/t50-obligations.txt >| ai_tmp/t50-obligations-uniq.txt
sort_rc=$?
n=$(wc -l < ai_tmp/t50-obligations-uniq.txt)
wc_rc=$?
n=${n:-0}; n=$((n))
if [ "$rc" -eq 0 ] && [ "$sort_rc" -eq 0 ] && [ "$wc_rc" -eq 0 ] && [ "$n" -eq 3 ]; then echo "exit 0 ($n of 3)"; else echo "exit 1 ($n of 3)"; fi
exit 0 (3 of 3)
just plan-spec pachinko >| ai_tmp/t50-plan.json; echo "exit $?"
exit 0
rg -o 'rule-failure\.PullClaimsFrontPocket\.[0-9]+' ai_tmp/t50-plan.json | sort -u \
  >| ai_tmp/t50-planned.txt; echo "exit $?"
exit 0
rg -o --no-filename -r '$1' \
  '^\s*// obligation: (rule-failure\.PullClaimsFrontPocket\.[0-9]+)$' crates | sort -u \
  >| ai_tmp/t50-tagged.txt; echo "exit $?"
exit 0
if [ -s ai_tmp/t50-planned.txt ] && [ -s ai_tmp/t50-tagged.txt ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
diff ai_tmp/t50-planned.txt ai_tmp/t50-tagged.txt; echo "exit $?"
exit 0
rg -c 'obligation: rule-success\.PullWithinLease$' crates; echo "exit $?"
crates/libpachinko/tests/queue/pull.rs:2
exit 0
rg -c 'obligation: rule-success\.PullFindsNoPocket$' crates; echo "exit $?"
crates/libpachinko/tests/queue/pull.rs:2
exit 0
git diff --stat "${base}...HEAD" | tail -1; echo "exit $?"
exit 0
git diff --stat "${base}...HEAD" -- loadgen; echo "exit $?"
exit 0
just test-loadgen; echo "exit $?"
exit 0
if [ -f quint/pachinko.qnt ]; then
  just check-quint; echo "exit $?"
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    echo "verify-quint discovery failed; stop" >&2; exit 1
  fi
  case " $recipes " in
    *" check-quint "*) ;;
    *) echo "verify-quint discovery control failed (check-quint missing); stop" >&2; exit 1 ;;
  esac
  case " $recipes " in
    *" verify-quint "*) just verify-quint; echo "exit $?" ;;
    *) echo "verify-quint: absent from the validated recipe list" ;;
  esac
fi
exit 0
just --summary exit 0 (must be 0)
verify-quint: quint: verified in 2412 s: 1 instance, 39 properties, 10 witnesses, 21 mutants, 42 runs, 1 receipt
exit 0
if [ -d double ]; then
  just python-double; echo "exit $?"
fi
Ran 307 tests in 0.141s
OK
exit 0
just test; echo "exit $?"
     Summary [   2.288s] 311 tests run: 311 passed, 0 skipped
exit 0
just coverage; echo "exit $?"
     Summary [   2.310s] 311 tests run: 311 passed, 0 skipped
TOTAL                                      8336               139    98.33%         636                 5    99.21%        4982                50    99.00%           0                 0         -
exit 0
just effects; echo "exit $?"
effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs;
effects: the fixture trips every ban exactly once, and pachinko trips none.
exit 0
just deps-unused; echo "exit $?"
exit 0
just semver; echo "exit $?"
semver: libpachinko baseline 611a86e1bf72cd5db20a68d61ed6dab6efa42fcc
     Summary no semver update required
exit 0
just check-docs; echo "exit $?"
exit 0
just check; echo "exit $?"
effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs;
effects: the fixture trips every ban exactly once, and pachinko trips none.
     Summary [   2.308s] 311 tests run: 311 passed, 0 skipped
TOTAL                                      8336               139    98.33%         636                 5    99.21%        4982                50    99.00%           0                 0         -
     Summary [   2.289s] 311 tests run: 311 passed, 0 skipped
All checks passed and the worktree is unchanged.
exit 0
git status --short; echo "exit $? (must print nothing)"
exit 0 (must print nothing)
```

The extra probes at `ffa0a2f`, with the same filter:

```text
set -o pipefail
base=origin/quint-spec
rg -c '^\s*// obligation: rule-failure\.PullClaimsFrontPocket\.4$' crates; echo "exit $?"
crates/libpachinko/tests/queue/pull.rs:1
exit 0
rg -o 'when-set\.PullClaimsFrontPocket\.[A-Za-z_.]+' ai_tmp/t50-plan.json | sort -u >| ai_tmp/t50-ws-planned.txt; echo "exit $?"
exit 0
rg -o --no-filename -r '$1' '^\s*// obligation: (when-set\.PullClaimsFrontPocket\.[A-Za-z_.]+)$' crates | sort -u >| ai_tmp/t50-ws-tagged.txt; echo "exit $?"
exit 0
if [ -s ai_tmp/t50-ws-planned.txt ] && [ -s ai_tmp/t50-ws-tagged.txt ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
diff ai_tmp/t50-ws-planned.txt ai_tmp/t50-ws-tagged.txt; echo "exit $?"
exit 0
git diff "${base}...HEAD" -- docs/specs/pachinko.allium | rg -c '^\+'; echo "exit $?"
50
exit 0
git diff "${base}...HEAD" -- docs/specs/pachinko.allium | rg -n '^\+.*expires_at'
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
git diff "${base}...HEAD" -- crates/pachinko/src/http/leases.rs crates/pachinko/src/http.rs | rg -n '^\+.*(struct .*Reply|Released|Renewed|Marked)'
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
exit 0
just semver "$base"; echo "exit $?"
     Summary semver requires new major version: 3 major and 0 minor checks failed
error: recipe `semver` failed with exit code 100
exit 100
```

`just semver origin/quint-spec` names the same three failed major checks as at
`1b61a3b`, the intended breaks listed there.

### Handed back

The branch is `ticket/t50-lease-id`. These notes were first committed on top of
`8f46a43` as `ffa0a2f`, where Verification ran again. The pull request is not opened. Step 11 asks for it separately.

Handed back under §11. Each is a defect T50 made or found outside Files touched, so it
is not applied here:

1. **The `getrandom` note in `Cargo.toml`, lines 38-39.** This is round-1 finding B09 of
   T50-3 and closing finding A03. The note still says the lease-id source "draws its
   epoch from the operating system's random source once at start". Since L4, the source
   draws the 64-bit seed of its counter (`crates/pachinko/src/lease_ids.rs`).
   `Cargo.toml` is in Files touched only if step 6 left `getrandom` unused, and
   `getrandom` stayed. Round 1's triage suggested this text, for whoever owns the line:
   "# Decision 0007: the lease-id source draws 64 bits from the operating system's random
   source once at start, the seed of layout L4 (decision 0025); a smaller tree than rand
   for one call (decision 0019)."
2. **The tied-expiries figure.** This is closing finding A02. The figure, its source and
   its alt text still show Rust reclaiming A with a scripted id below B's ("Rust with
   scripted ids": "Pull A, then B (20)", "Reclaim A (10)"). After T50 the queue refuses
   that claim with `NotAboveLast`, and refuses the literal ids 20 and 10 as not version 7
   as well.
   - The figure is drawn from the `"tied-expiries.svg"` entry of `scripts/diagrams.py`
     (lines 389-410) into `docs/explanation/tick-order/tied-expiries.svg`, and its alt
     text is at `docs/explanation/tick-order.md:89`. The prose at `tick-order.md:82-85`
     is already right: it leaves descending ids to the registry's unit test.
   - The figure came from T55, and only `tick-order.md` is in T50's Files touched.
     The fix is one unit, so it needs a follow-up or a wider Files touched.
   - Triage's replacement: in the `"tied-expiries.svg"` entry, set the description to
     "Pull A at 0 and B at 1. At 10 lapse and reclaim A, then renew A before B. At 20
     both Python and Rust lapse B then A in grant order, not renewal order.". Delete the
     row `"Rust with\nscripted ids"`, and relabel the first row (`"Both\n(ascending
     ids)"`) `"Both"`. Run `just diagrams`, and set the alt text at `tick-order.md:89`
     to the same description.
3. **T55's residue in `double/README.md`, not T50's.** At lines 284-285 the lease
   diagram writes `granted_at now, expires_at now + lease_ttl` and
   `expires_at = now + lease_ttl`. T55 made both `at`, with `at = max(now,
   queue.latest)`. The line is byte-identical at `947fa52`, and T50's row for
   `double/README.md` covers only the guide's ids and transcripts.

Owed to other tickets:

- **T47 (`tickets/T47-start-rule-and-config-bounds.md`).** It owes `last_lease_id: 0`
  in its start rule's creation of `Queue`, by consequence 3 of decision 0025. T47 has
  not merged.
- **T52 (`tickets/T52-refusals.md`).** It owes the lease lookup by id. The comment on
  `entity Lease` becomes true of the module's letter only then. In
  `quint/pachinko.qnt`, `Batch.lease` and `StepRelease.lease` stay list indices until
  T52 moves them to `id`.

Deltas from the ticket's text:

- **The review model.** `gpt-6.2-sol` stood in for §14's `gpt-6-astra` at T50-1 and
  T50-2, by the maintainer's instruction. The delta at the head of Steps already records
  it.
- **Who applied review fixes.** The builder applied them from the written verdicts.
  §14's Phase 3 has the triage subagents apply them.
- **Two pages edited outside Files touched.** They are `docs/how-to/test-and-debug.md`
  and `docs/how-to/work-with-the-specs.md` (T50-3 round-1 A07), and each held a sentence
  T50 made false.
- **`base=origin/quint-spec` in Verification.** The ticket writes `origin/main`, but the
  base step 0 named is `origin/quint-spec`.
- **The Verification grep for the claim's line.** It greps `new_lease_id\(at, ...`, not
  `new_lease_id\(now, ...`, after Stop 2 (`1b61a3b`).
- **Extra probes.** Probes for round-1 findings B05, B08 and B12, including
  `just semver origin/quint-spec`, ran beside the block.
- **The closing rerun.** Verification ran in full twice: at `1b61a3b`, on the merged
  tree, and at `ffa0a2f`, after the closing review's fixes and with these notes.
- **`CHANGELOG.md` by the manager.** At `ffa0a2f` the manager renamed the parameter in
  the library entry's `fn next(&self, at: Timestamp, ...)` to `now`, as the trait
  names it, with the held time `at` named in the words beside it.

## Open points

- **The shape of `LeaseIds::next`** beyond being handed `now`, with what becomes of
  `LeaseIdError::Exhausted` and `StillActive`: step 5 chooses, on this ticket's
  authority unless one of step 6's three cases holds.
- **The counter layout:** step 6 chooses, on the same terms.
- **Random bits.** No answer says whether a lease id has to be hard to predict, or
  whether two runs of the service with no log between them have to give different ids.
  Today's source gives the first only until a caller has seen one id of the run, since
  an id shows the random epoch and the serial rises by one, and the second unless two
  draws of 64 bits collide. Step 6 stops and asks before a choice gives either up.
- **The end of the ids and a `now` past 48 bits.** The record says a sound source never
  fails, and rules neither what a claim does once no version 7 value is above the last
  id nor what it does at a `now` of 2^48 milliseconds or more. This ticket settles
  neither: step 6 stops in every run and asks.
- **What the library checks of an id it is handed**, beyond that it is above the
  last. No answer says whether it checks the version and variant fields, and wire row
  8 holds only while no lease has an id that is not a version 7 UUID. Step 5 sets out
  the two ways and chooses neither; step 6 stops in every run and asks.
- **A restart with no log.** The record says nothing restores the last id until a
  write-ahead log exists, and that whether "never reused" reaches across such a restart
  is not ruled. Step 6's question states that boundary and what the chosen layout
  gives across it.
- **The three readings** of T43's executor are read against the record at step 2, and
  not before. The first can reach step 6's stop, the second is T42's follow-up's to
  confirm or correct, and the third is step 5's to set out: the queue checks, and
  whether the source checks too is the choice.
- **The comment on `entity Lease`** says more than the module's letter does until
  `tickets/T52-refusals.md` lands the lookup. This ticket lands it whole. If the
  maintainer would rather the two clauses wait, they move to T52 with one edit.
- **`last_lease_id`'s first value in the module** is written by whichever of this
  ticket and T47 lands second.
- **The double's id type.** The record types the id `Integer` in the module and gives
  the double no type. Step 9 follows the module unless it finds a reason against.
- **The form of decision 0019's revision** follows whichever of T45 and T42's follow-up
  merged first; if neither has, a dated note beside the paragraph.
- **The model's choice of an id** with no clock, the next integer or any integer above
  the last, is step 4's, with its cost in `just verify-quint`'s time.
- **The base branch:** if `main` does not hold `double/` or `quint/pachinko.qnt` when
  this ticket starts, step 0 stops and asks.

Left open at hand-back (2026-12-10):

- **Restart-safe allocation or recovery.** Under Q4's answer 4a, decision 0025's restart
  boundary stands. With no write-ahead log, nothing restores `last_lease_id` across a
  restart, and the design of a restart-safe allocation or recovery is open for a later
  ticket.
- **B05's comment in Verification is not enforced.** The comment says "The three ids the
  base already tags are not a pass", and no command in the block enforces it. The
  extra probes beside the closing run check `.4` and the `when-set` ids, but they are not part of the block.
- **Decision 0025's "the id's timestamp is `now`".** Under Stop 2 it reads as `at`, the
  rule's held time. Decision 0025 itself carries no dated note saying so, because it is
  outside Files touched. This ticket's dated note and the specification's Pull comment
  record it.
- **T55's residue in `double/README.md`, lines 284-285.** It writes `granted_at` and
  `expires_at` from `now`, where T55 made them `at` (see "Handed back").
