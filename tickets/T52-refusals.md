---
id: T52
title: "Land the named refusals and their order: lease actions by id, a guarantee per surface, and the double's names (decision 0025, ruled)"
status: todo
depends_on: [T43, T50, T51]
parallel_with: []
branch: ticket/t52-refusals
estimated_size: L
---

# T52: Land the named refusals and their order: lease actions by id, a guarantee per surface, and the double's names (decision 0025, ruled)

## Context

`docs/specs/pachinko.allium` calls a trigger no rule accepts "rejected" and gives no
rejection a name or a place in an order. The Rust library and service and the Python
double each named and ordered their refusals their own way. `double/SPEC-NOTES.md`
records the gap as finding 5, resting on notes N11, N20 and N21.

`tickets/T43-caller-contract.md` put the gap to the maintainer and changed no behaviour.
Its decision record is `docs/decisions/0025-caller-contract.md`, accepted on 2026-12-07.
The record cuts the work into three tickets by theme: `tickets/T50-lease-id.md` lands
the lease's id, `tickets/T51-answers.md` lands what each action answers, and this
ticket lands the named refusals and their order. Each goes through every layer in one
change: the specification first, the Quint model in the same change, then the Rust
library with the double and `double/SPEC-NOTES.md`, the service and
`docs/reference/http-api.md`, and the scenario catalog `docs/reference/testing.md`.

Nothing in this ticket re-opens a ruling or an answer. A finding that one is wrong goes
to the maintainer as a question, never into a fix.

### The ruling and the answers this ticket lands

The ruling is of 2026-11-24 and every answer is of 2026-12-07. Each answer is quoted as
`tickets/T43-caller-contract.md` records it in its hand-back notes, under "The
maintainer's answers (step 5)", and as decision 0025 restates it. "(Recommended)" in an
answer marks the option the executing agent suggested in the question.

- **Ruling 4 (2026-11-24, finding 5).** "The specification names its refusals and fixes
  the order they are checked".
- **Two lease refusals** (open point 4): "4b. Two refusals (Recommended)".
  `LeaseNotActive`: no active lease has the id; an ended lease, a forgotten lease and
  an id never issued are answered alike. `LeaseNotYours`: an active lease has the id
  and it is another consumer's. "Not active" is checked first, since "another
  consumer's" is asked only of an active lease.
- **The names** of the six refusals that exist today: "Confirm all six (Recommended)",
  of `LeaseNotActive`, `LeaseNotYours`, `EqualRank`, `RecordNotHeld`, `MarkConflict` and
  `ConfigRefused`. The seventh, of a rank out of range: "RankOutOfRange
  (Recommended)".
- **The order** (open point 5): "Confirm as drafted (Recommended)". The order confirmed
  is the table under "The contract's refusals" below.
- **The form** (open point 6): "6b. A guarantee per surface (Recommended)". A refusal's
  name, when it applies and its place in the order are stated in a `@guarantee` on the
  surface that provides the trigger. No rule fires on a refusal.
- **How an action names its lease** (open point 6): "By id, looked up (Recommended)".
  The trigger carries the lease's id, the rule looks the lease up, and the `Consuming`
  surface provides ack, nack, renew and release for any id a caller presents.
- **What a refusal carries** (point 3 beside the nine): "The name and what was sent
  (Recommended)". The rule put for every answer and refusal, and confirmed, "Confirm
  the rule (Recommended)":

  > in the module an answer or a refusal names the caller and the arguments it answers;
  > the Rust's return value and the wire's reply need not repeat what the caller sent,
  > and never add what the module does not name

  A refusal carries its name and what the caller sent, and reveals nothing else of a
  lease. `ConfigRefused` lists the bounds broken, by the answer to open point 8: that
  list is the one stated exception. No answer says whether "what the caller sent" is
  every argument the caller sent. `tickets/T51-answers.md` puts that to the maintainer
  at its step 3, as one question on which arguments an answer or a refusal names, and
  this ticket reads the answer at step 1. Both drafted guarantees close with the
  sentence that a refusal tells the caller its name and what the caller sent. Those
  are the answer's words, so T51's question also asks whether the sentence stands
  under a narrower reading, and this ticket lands it as that answer leaves it.
- **The wire** (the nine-row table, "Confirm; the outcome field goes (Recommended)").
  Row 3: "409 `lease_not_active` and 403 `lease_not_yours` stay." Row 5: "A rank out of
  range stays 400 `bad_request`, and on the batch route one such row refuses the whole
  batch." Row 6: "The rank refusal comes before the unknown-publisher check while
  joining exists." No answer changes the shape of an error reply,
  `{"error": code, "message": text}`, and none rules on it.
- **A refused publish and the clock** (point 4 beside the nine): "option 1. leave it to
  t42, but be sure to add a dated note to t42." Option 1 was "Leave it to T42's
  follow-up (Recommended)". The Rust reads the clock before it decides `EqualRank`.
  This ticket does not move that read.
- **Three of the seven consequences** ("Confirm all seven (Recommended)"), as the
  question put them. Item 2: "The new pull outcome's check sits after "the consumer
  holds an active lease" and before any pocket is looked at; the unknown-consumer check
  stays first while joining exists." Item 5: "The guarantee naming `ConfigRefused` waits
  for the surface T47 gives the start trigger; the bounds it lists take the names T47's
  rule gives them." Item 7: "Left to the refusals ticket, as a question it puts to the
  maintainer: how the Quint model carries a refusal's name."

Two lines bound the order and were confirmed with it:

- **The transport's refusals are not the specification's.** The service's six codes
  (`bad_request`, `too_many_rows`, `payload_too_large`, `body_too_large`,
  `request_timeout`, `not_ready`) answer a request's encoding, size or timing, or the
  service's readiness. They are not a stage that always comes first. The specification
  names a refusal that the queue's state, its config or an action's own values decide.
  A lease id that does not parse is on the transport's side of the line.
- **A refusal changes nothing, and does not advance `now`.** The second half is ruling 1
  of `tickets/T42-clock-model.md` (2026-11-24): "Time never runs back: `now` never
  decreases. A refusal does not advance it." Whether a refusal may read the clock at
  all is T42's to state.

### The contract's refusals

| Refusal | Of | When | On the wire | Landed by |
| --- | --- | --- | --- | --- |
| `ConfigRefused` | the start rule | the config breaks one or more of its five bounds; the refusal lists every one, in the module's order | none: a service whose config is refused does not start | `tickets/T47-start-rule-and-config-bounds.md` |
| `RankOutOfRange` | publish | the rank is outside the signed 64-bit range | 400 `bad_request`; on the batch route one such row refuses the whole batch | `tickets/T48-bound-rank-to-signed-64-bit.md` |
| `EqualRank` | publish | the pocket has a record for the key and the publish's rank equals its rank | 409 `equal_rank` on the single `PUT`; the row value `equal_rank` inside the batch route's 200 | this ticket |
| `LeaseNotActive` | renew, ack, nack, release | no active lease has the id | 409 `lease_not_active` | this ticket |
| `LeaseNotYours` | renew, ack, nack, release | an active lease has the id and it is another consumer's | 403 `lease_not_yours` | this ticket |
| `RecordNotHeld` | ack, nack | the lease's pocket holds no record for the key in its held set | 404 `record_not_held` | this ticket |
| `MarkConflict` | ack, nack | the record is held and carries the other mark | 409 `mark_conflict` | this ticket |

The order checked, and the first refusal that applies is the one the caller is told:

| Trigger | The refusals, in the order checked |
| --- | --- |
| publish | `RankOutOfRange`, then `EqualRank` |
| pull | none |
| renew, release | `LeaseNotActive`, then `LeaseNotYours` |
| ack, nack | `LeaseNotActive`, `LeaseNotYours`, then `RecordNotHeld`, then `MarkConflict` |
| the lease view | none; a consumer with no lease is shown no lease |

What is not a refusal of this contract, and stays as it is:

- `NothingClaimed` and `NoPocketAvailable` are outcomes of a pull that succeeded.
  `tickets/T46-no-claim-without-records.md` lands `NothingClaimed`.
- `PullRefused` and `ReleaseRefused` stay the double's: the maintainer ruled on
  2026-11-24 that the `requires` they stand behind are restatements that cannot fail in
  a valid state.
- A lease-id source that hands back an id not above the last has broken its contract.
  That is a defect and never a refusal, so pull has no named refusal.
- `UnknownPublisher`, `UnknownConsumer` and the two already-joined refusals are
  joining's. `tickets/T45-drop-joining.md` removes them.

### The specification text decision 0025 drafts for this ticket

The record's section "The specification text, drafted" holds one variant of the module
that passed `just check-specs` and `just analyse-specs` under Allium 3.6.1. This
ticket's part of it is below. The other parts are T50's (`Lease.id`, the id in the
lease view, the invariants, `LeaseIdsNeverReused`), T51's (the emissions and the enums)
and T46's. T51's emissions in the seven lease rules read the binding `lease`, so the
lookup keeps that name. If the maintainer's answer at T51's step 3 has those emissions
name the lease's id itself, this ticket changes them with the trigger that carries the
id; step 1 reads the answer.

Each of the seven lease rules (`AckMarksRecord`, `AckRepeats`, `NackMarksRecord`,
`NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`) takes the
id, looks the lease up and tests that it exists before any clause reads it. `Renew`
shows the shape:

```text
rule Renew {
    when: Renew(consumer, lease_id)
    let lease = Lease{id: lease_id}
    requires: exists lease
    requires: lease.status = active
    requires: lease.consumer = consumer
```

The `Consuming` surface provides the four actions outside `for lease in leases:`, for
any id:

```text
        Pull(consumer, limit)
        Ack(consumer, lease_id, record_key)
        Nack(consumer, lease_id, record_key)
        Renew(consumer, lease_id)
        Release(consumer, lease_id)
```

The two guarantees, as drafted. The names `PublishRefusals` and `LeaseActionRefusals`
are the draft's, and the record says the ticket that lands each may change it:

```text
    @guarantee PublishRefusals
        -- A publish no rule accepts is refused and changes nothing. The
        -- refusals are checked in this order and the first that applies
        -- is the one the caller is told. RankOutOfRange: the publish's
        -- rank is outside the range a rank may take. EqualRank: the
        -- pocket has a record for the key and the publish's rank equals
        -- its rank. A refusal tells the caller its name and what the
        -- caller sent, and nothing else.
```

```text
    @guarantee LeaseActionRefusals
        -- An ack, nack, renew or release no rule accepts is refused and
        -- changes nothing. The refusals are checked in this order and
        -- the first that applies is the one the caller is told.
        -- LeaseNotActive: no active lease has the id. LeaseNotYours: an
        -- active lease has the id and it is another consumer's.
        -- RecordNotHeld, of an ack or a nack: the lease's pocket holds no
        -- record for the key in its held set. MarkConflict, of an ack or
        -- a nack: the record is held and carries the other mark. A
        -- refusal tells the caller its name and what the caller sent,
        -- and nothing else of a lease.
```

The record leaves prose to this ticket that the variant did not touch:

- `ActionsNameTheirLease` and the header's Vocabulary entry for a lease say an ack,
  nack, renew or release "carries that lease" or "carry that lease". It carries the
  lease's id. This ticket re-reads both with the lookup.
- The Publish comment, the comment above `PublishNewKey`, the Ack and nack comment,
  `MarksStandHoweverLeaseEnds` and the Open Questions comment each say "rejected" and
  name no refusal. This ticket re-reads them against its guarantees.

### What the pinned checker cannot vouch for

Read from `allium-skill-reference/allium/language-reference.md` and
`allium-skill-reference/allium/test-generation.md` at `1001fc2`, and from the record's
deliberate breaks of its drafts under Allium 3.6.1.

- **The lookup's null case rests on reading order.** Every by-id rule tests
  `exists lease` in a `requires` placed before the clauses that read the lease. The
  reference says "accessing fields on a null binding is an error" (line 1023), and
  `test-generation.md` line 132 says "The language reference does not formally define
  rule atomicity or evaluation order." So that a missing lease stops at
  `requires: exists lease`, before `lease.status` or `lease.pocket` is read, rests on
  the clauses being read top to bottom, which the reference does not promise. The
  record says: "The follow-up that lands the lookup tests that a missing id is refused
  and is not an error." That is this ticket. Those tests show what the two
  implementations do. They cannot show how the module's clauses are read, which no
  tool evaluates, so that half stays a reading. The module already rests on the same
  order for a record: each mark rule has
  `let record = Record{pocket: pocket, key: record_key}` and `requires: exists record`
  before `requires: record.status = held`.
- **The prose is not evaluated.** Of a guarantee the reference says "Structurally
  validated by the checker; prose content is not evaluated." (line 2221). The names of
  the refusals, their order and "changes nothing" are held in place by tests alone, in
  both implementations.
- **A green run is weak evidence.** The checker reported a syntax error, a rule that
  listens for a trigger nothing provides or emits, and a `requires` on a field value
  nothing establishes. It reported nothing for two rules on one trigger with
  overlapping guards, a rule that can never fire, or a read of a `when`-qualified field
  with no `requires` guard (the reference's line 456; a record's `mark` is such a
  field). So a green run of this ticket's text shows that it parses and that each of
  the four actions is still provided. That the guards stay disjoint and that
  `record.mark` is still read behind `requires: record.status = held` are by reading.
- **The obligation counts are a comparison.** At `2c55524` `allium plan` printed 259
  obligations for the record's whole variant against the module's 242. The two
  guarantees add none: a guarantee has no checker id and is tagged by name.

### What exists today

Written at commit `1001fc2`, and re-read at `2c55524`, after the base was merged in, for
every file that merge changed: it brought `tickets/T49-pocket-position-when-active.md`,
which has landed, and the line numbers of those files are that tree's. Neither commit
holds T50 or T51. Both land first, so every line number below moves; step 1 re-reads
each and corrects it.

The specification, `docs/specs/pachinko.allium`:

- The seven lease rules bind a `Lease`: `when: Ack(consumer, lease, record_key)` (lines
  606 and 620), `when: Nack(consumer, lease, record_key)` (632 and 647),
  `when: Renew(consumer, lease)` (666) and `when: Release(consumer, lease)` (673 and
  697). None looks a lease up, and `Lease` has no `id` field.
- `surface Consuming` (line 1158) provides the four actions inside
  `for lease in leases:` (lines 1177 to 1181), where `leases` is the facing consumer's
  active leases. So today the surface provides an ack, nack, renew or release only for
  the consumer's own active lease.
- No guarantee names a refusal. `surface Publishing` (line 1117) has three guarantees,
  `NeverRefusedForCapacity`, `EveryDropIsVisible` and `OldestSlotNewestPayload` (lines
  1124, 1134 and 1144); step 4 adds one beside them and changes none.
- "rejected" stands in the Publish comment (lines 324, 326, 332 and 337), the comment
  above `PublishNewKey` (369), the Ack and nack comment (584 and 592),
  `ActionsNameTheirLease` (1190), `MarksStandHoweverLeaseEnds` (1226) and the Open
  Questions comment (1273). The Vocabulary entry for a lease says "carry that lease"
  (line 52) and `ActionsNameTheirLease` says "carries that lease" (line 1189).

The Rust library, `crates/libpachinko/`:

- `src/error.rs` already has the contract's names. `PublishError` has `UnknownPublisher`
  and `EqualRank { key, rank }`. `LeaseActionError` has `UnknownConsumer`,
  `LeaseNotActive(LeaseId)`, `LeaseNotYours(LeaseId)`, `RecordNotHeld(RecordKey)` and
  `MarkConflict(RecordKey)`. Each variant carries only what the caller sent.
- The order is today's: `UnknownConsumer`, `LeaseNotActive`, `LeaseNotYours`
  (`src/queue/leases.rs` lines 79 and 81), then `RecordNotHeld` and `MarkConflict`
  (`src/queue/settle.rs` lines 124 and 127).
- Two texts give the order's basis as "the order of the rules' `requires`":
  `src/error.rs` line 127 and `src/queue/renew.rs` line 158. Under the answer to open
  point 6 the basis is the guarantee, since the reference defines no order between a
  rule's clauses. The crate's table of refusals, `src/lib.rs` lines 24 to 38, says of
  `EqualRank` "the specification rejects it".
- An id never issued is sent by a consumer that has joined in two scenario tests,
  S042 and S049 (`tests/queue/settle.rs`, `LeaseId::from_u128(99)`), for an ack and a
  nack of a key the consumer's own lease holds; each asserts `LeaseNotActive` with the
  snapshot equal. No scenario test does so for a renew or a release. The invariant
  walk does for all four (`tests/queue/walk.rs`, `never_issued`), and its model
  predicts each refusal by name (`tests/queue/walk/model.rs` lines 247 and 452 to
  488); `tests/queue/invariants.rs` lists the labels the walk must reach, the five
  names among them (lines 497 to 531).
- `Queue::publish` reads the clock (`src/queue/publish.rs` line 70) before the record
  decides `EqualRank`. That read is T42's follow-up's to move.

The service, `crates/pachinko/`:

- `src/http.rs` maps the five to 409 `equal_rank`, 409 `lease_not_active`, 403
  `lease_not_yours`, 404 `record_not_held` and 409 `mark_conflict` (lines 222 to 249),
  and sends `{"error": code, "message": text}` (line 790). On the batch route an equal
  rank is the row value `equal_rank` (`src/http/batch.rs` line 40).
- `src/http/leases.rs` line 3 says every guard past the path's lease id "is the
  library's, in the order of the rules' `requires`".
- `tests/http.rs` has `UNKNOWN_LEASE` (line 391), a well-formed id never issued. It is
  sent only by a consumer that never joined (lines 615 to 635), which is answered 404
  `unknown_consumer`, and upper-cased in the malformed-id test (line 660). No wire test
  sends it for a consumer that has joined.
- `loadgen/` reads a reply's status (`loadgen/src/client.rs` line 78) and no refusal's
  code: a search of `loadgen/src` for the five codes finds none. This ticket changes no
  status and no code, so `loadgen/` is not in Files touched.

The Python double, `double/`:

- `pachinko_double/refusals.py` has `EqualRankRefused` (line 41), carrying the pocket
  key, the record key and the rank; `LeaseFenced` (line 72), carrying the action, the
  consumer's id and the lease's id, for a lease that is not active or not the
  consumer's or an id that names no lease; `RecordNotHeld`; and `MarkConflict`, whose
  fifth field `mark` is "the mark that stands" and whose message prints it
  ("is already {mark}"). `ConfigRefused` carries `invariants`, the bounds broken.
- `pachinko_double/settle.py` builds `LeaseFenced` in three places (lines 120, 225 and
  306) and `MarkConflict` with the standing mark (line 128). `_lease` (line 62) looks
  the id up among every lease the double keeps, ended ones included.
  `pachinko_double/publish.py` builds `EqualRankRefused` (line 296).
  `pachinko_double/exceptions.py` re-exports both names.
- The tests that name `LeaseFenced`: `tests/test_settle.py` (S052, S057, S068, S070 and
  the untagged `test_a_renew_naming_a_lease_id_never_issued_is_refused_and_changes_nothing`),
  `tests/test_ack_nack.py` (S042, S049), `tests/test_expiry.py` (S069 and the helper
  `tick_then_refused`) and `tests/test_interface.py`. S042 and S049 send the id
  `"never-issued"` for an ack and a nack, and the untagged test for a renew; no test of
  the double sends one for a release. The tests that name
  `EqualRankRefused`: `tests/test_publish.py` (S017), `tests/test_expiry.py` (S025 and
  S075), `tests/test_deferral.py` (S046, S082, S083) and `tests/test_interface.py`.
  S085 in `tests/test_ack_nack.py` asserts `conflict.mark`.
- `tests/test_coverage.py` asserts `SCENARIO_COUNT = 93`, so a new catalog row needs
  its tagged test in the double and the count.
- `double/README.md` line 102 lists the exported names. `double/SPEC-NOTES.md` carries
  finding 5 ("Not yet ruled: the names ... the order, and how Allium states them"),
  N11, N20, N21 (whose flowchart draws `LeaseFenced` and "MarkConflict carrying the mark
  that stands"), N24 and N26, and the figure `double/diagrams/unreachable-answers.svg`
  says "past LeaseFenced (N21)".

The handbook:

- `docs/reference/http-api.md` states the order at lines 130 to 136, as "the order of
  the rules' `requires`", and its Errors table (lines 253 to 272) gives each code its
  status. `docs/explanation/architecture.md` line 217 gives the same basis.
- `docs/reference/testing.md` holds 93 scenarios. The rows whose description reads
  one of this ticket's refusals: S017, S025, S082 and S083 (an equal rank); S042 and
  S049 (rejected acks and nacks); S052, S057, S068, S069 and S070 (the lease
  refusals); S085 (`MarkConflict`). The double's tests of S046 and S075 assert an
  equal-rank refusal too. No row's description speaks of a lease id never issued; the
  tests of S042 and S049 send one. S003, S004 and S005 are the start rule's bounds and
  are T47's: the double's tests of them read `ConfigRefused`, and their owners in the
  Rust are two tests of `ConfigError` and, for S005, the `compile_fail` doctest on
  `Config`; S009 and S010 read joining's refusals and are T45's.

The Quint model, `quint/pachinko.qnt`, and the replays:

- The model names no refusal. `Answer` has three variants, `NoAnswer`, `Batch` and
  `NoPocketAvailable` (lines 143 to 146). A step no rule answers takes
  `action unanswered` (line 273), which leaves the state, empties `fired` and sets
  `answer` to `NoAnswer`; it is the last branch of `publisherJoins`, `consumerJoins`,
  `publish`, `pull` and `release`. The property `UnansweredStepChangesNothing` (line
  1311) says `fired == Set() implies and { state == prev, answer == NoAnswer }`.
- The model has no ack, nack or renew; its header gives them to the ticket it calls
  QM06, under "Not yet modelled". It has one release rule, `ReleaseRequeuesPocket`. A
  lease is a list index: `guard_ReleaseRequeuesPocket` (line 587) begins `0 <= lease`
  and `lease < s.leases.length()`, and `step` (line 673) picks the lease from the
  list's indices and the one index past its end, "which stands for every lease never
  issued". `ActionsNameTheirLease_release` (line 1317) transcribes the guarantee for a
  release, and `staleReleaseRefused` (line 1618) is a witness, not a property.
- Steps that are not refusals of this contract also end in `unanswered`: a publish or a
  pull by a party that has not joined, a second join, and a publish above the rank of a
  held record with nothing deferred, which the header lists under "Not yet modelled".
- `quint/mutants/` holds 19 patches. Seven have `unanswered` or `NoAnswer` in their
  text, and one of them, `qm04-equal-rank-publish-replaces-payload.patch`, names
  `UnansweredStepChangesNothing` as the property that catches it.
- `quint/verify.txt` has one line, `pachinko_walk max-steps=6`.
  `docs/decisions/0022-quint-model-of-the-queue.md` says of it "the bound has no step
  to spare", and records that the time of a run goes to evaluating the properties.
- Neither replay exists: `crates/libpachinko/tests/queue/walk/` holds `model.rs` alone,
  and the tree has no `double/tests/test_replay.py`, no `quint/traces/` and no
  `just quint-traces` recipe. So no list of what a replay does not compare exists yet,
  and nothing compares a refusal's name with the model.

Not verified when the ticket was written; step 1 checks each against the tree:

- What T50 and T51 merged in the seven lease rules, in `surface Consuming` and in the
  model. Neither had merged at `1001fc2`, so the binding name `lease`, the field
  `Lease.id` and the model's way of naming a lease are read from decision 0025's draft,
  not from merged text.
- That `just plan-spec pachinko` prints each obligation id verbatim, so that a search
  of its output for `rule-failure.Renew.1` finds it. `docs/reference/testing.md` says a
  test tags "an id `just plan-spec` prints"; the recipe was not run for this ticket.
- That the moved ids are the ones "The obligation ids move" gives. They are decision
  0025's reading of `allium plan` on its draft; step 4's own run is the evidence.
- Who draws `double/diagrams/unreachable-answers.svg`. `scripts/diagrams.py` says it
  draws the diagrams embedded in the handbook; whether it, another script or a hand
  edit owns the double's figures was not established.
- Whether any page beyond those in Files touched names a refusal's order or basis. The
  searches under Verification are the check.
- Whether `double/README.md`'s transcripts print a refusal's message, which
  `double/tests/test_guide.py` would then hold to the new wording. A search for the two
  messages this ticket changes found them in `double/pachinko_double/refusals.py`
  alone.

### The obligation ids move

`allium plan` numbers a rule's `rule-failure` obligations by the position of each
`requires` in the rule. `requires: exists lease` becomes the first `requires` of each of
the seven lease rules, so it takes `.1` and each id the rule had moves up one. The four
mark rules go from five to six, `Renew` from two to three, and the two release rules
from four to five.

The tests tag an obligation by its id. At `2c55524`, as at `1001fc2`, 48 lines in five
files carry a
`rule-failure` id of one of the seven rules, and every one moves up one:

| File | Lines |
| --- | --- |
| `crates/libpachinko/tests/queue/settle.rs` | 24 |
| `crates/libpachinko/tests/queue/lease.rs` | 16 |
| `crates/pachinko/tests/http.rs` | 4 |
| `crates/libpachinko/tests/queue/invariants.rs` | 3: two tags, and one line of the file's `//!` header that names two ids |
| `crates/libpachinko/tests/queue/expiry.rs` | 1 |

No file under `docs/reference/`, `double/` or `scripts/` carries such an id. Finished
tickets that quote the old ids (`tickets/T26-expiry-and-tick.md`,
`tickets/T28-invariant-walk.md`, `tickets/T35-decide-q1-q2.md`) record what was true
when they ran and are not edited.

### The Quint model and a refusal's name

Decision 0025 leaves one question to this ticket, to put to the maintainer before the
model moves: how the Quint model carries a refusal's name. Step 2 puts it, with the
model as "What exists today" describes it and these facts in front of it:

- Of the seven names, a step of today's model can reach three: `EqualRank`, by a
  publish at the stored rank, and `LeaseNotActive` and `LeaseNotYours`, by a release
  alone. `RecordNotHeld` and `MarkConflict` are out of reach until the model has ack
  and nack. `RankOutOfRange` is out of reach while the instance's ranks are 0 to 3 and
  the bound is T48's. `ConfigRefused` is of a start rule the model does not have.
- The conditions of the three in reach do not overlap, so the model has no step yet
  whose answer depends on the order. The order shows first where the lease is checked
  before the record, which needs ack or nack.
- Decision 0022 asks the model to move with "a rule, an invariant or a guarantee the
  model has". Decision 0025 adds: "it does not model ack, nack or renew, and nothing
  here asks it to start."

The options. Step 2 sets each out against the tree it finds and recommends nothing
beyond the evidence:

| What changes | A. The model's answer gains a variant per refusal | B. The answer stays; each replay checks the name by its own guard order | C. Nothing carries the name yet |
| --- | --- | --- | --- |
| The model | `Answer` gains a variant for each refusal a step can reach. A refused step still fires no rule and leaves the state, and hands back its name. The steps that end in `unanswered` and are not this contract's refusals need a stated answer: `NoAnswer` as today, or something else the maintainer names | Unchanged but for the lookup by id | Unchanged but for the lookup by id |
| Its properties | `UnansweredStepChangesNothing` is reworded, since it requires `answer == NoAnswer` today. One property per name says when that name is handed back, read from `prev` through no `guard_` definition, as `ActionsNameTheirLease_release` is. Each new property adds to the time of `just verify-quint` | Unchanged. Apalache checks no name | Unchanged |
| Its mutants | The seven patches that touch `unanswered` or `NoAnswer` are re-read and re-cut where the edit breaks them, the equal-rank mutant with the property it names. One new mutant for each new property, or the property is not shown to bite | Unchanged but for the lookup by id | Unchanged but for the lookup by id |
| The replays | A fixture's step carries the name, and each replay compares it with the Rust's variant or the double's class. The row for a refusal's name leaves each replay's list of what it does not compare | A replay derives the expected name from the fixture's `prev` and the step's arguments by its own transcription of the guarantee's order, one in Rust and one in Python, and compares that. The Rust's walk model already predicts each name this way (`tests/queue/walk/model.rs`) | The row for a refusal's name stays in each replay's list, beside the ticket the maintainer names |

Under every option the lookup by id reaches the model, and step 5 says where.

### The other tickets

Whichever of this ticket and one of these lands second re-reads the other's merged text
and starts from it.

- **T50** (`tickets/T50-lease-id.md`) lands `Lease.id`, on which this ticket's lookup
  `Lease{id: lease_id}` rests, the id in the lease view, and the id's text form on the
  wire. In the model it gives a lease its id and leaves a release, and the `Batch`,
  naming the lease by the list's index; this ticket moves the release to the id, and
  with it every answer of the model that names a lease. T50 lands the comment on
  `entity Lease` whole. Two of its clauses become true of the module's letter only with
  this ticket's lookup: that every ack, nack, renew and release presents the id, and
  that an id that names no active lease is refused whether or not its lease is still
  kept. So this ticket re-reads that comment with the lookup, at step 3, beside
  `ActionsNameTheirLease` and the Vocabulary entry for a lease. Row 8 of the wire table
  is T50's: "A well-formed lease id that is not a version 7 UUID is looked up like any
  other and answered 409 `lease_not_active`." Its wire test and this ticket's wire test
  of an id never issued may be one driver; step 1 reads what T50 merged.
- **T51** (`tickets/T51-answers.md`) lands `Renewed`, `Marked` and `Released` in the
  same seven rules. This ticket adds its two lines at the head of each rule and leaves
  T51's `ensures` as merged, with one exception. If the maintainer's answer at T51's
  step 3 has those three answers name the lease's id itself, this ticket changes that
  one argument in each of the seven emissions, at step 3, since the trigger carries
  the id only once this ticket lands. T51's acceptance leaves that change to this
  ticket.
- **T48** (`tickets/T48-bound-rank-to-signed-64-bit.md`) lands the rank's bound and
  `RankOutOfRange`. The record: "T48 and the refusals ticket, T52, each write their
  part, and whichever lands second adds the line." Step 4 has the three cases.
- **T47** (`tickets/T47-start-rule-and-config-bounds.md`) lands the start rule and, if
  the maintainer gives its trigger a surface, the guarantee naming `ConfigRefused` on
  that surface; whether one does is a question T47 puts. This ticket writes
  no guarantee for the start rule and leaves the double's `ConfigRefused` as it is.
- **T46** (`tickets/T46-no-claim-without-records.md`) lands `NothingClaimed`, an
  outcome. This ticket's guarantee on `Consuming` speaks of ack, nack, renew and
  release and says nothing of a pull.
- **T45** (`tickets/T45-drop-joining.md`) removes joining and its refusals. While
  joining exists the implementations check the consumer first for every lease action
  and for a pull, and the rank refusal comes before the unknown-publisher check. The
  record gives no specification wording for joining's checks, and this ticket writes
  none: in the module a trigger takes a `Consumer` or a `Publisher` that exists, and
  decision 0022 records that "no rule says what a publish or a pull naming an id that
  never joined does". If T45 has merged, the consumer check and its tests are gone and
  the `Consuming` surface's `facing` clause may have changed; step 1 reads it.
- **T42** (`tickets/T42-clock-model.md`) owns the clock. Its section "The other
  tickets" carries the note dated 2026-12-07 that the maintainer's answer asked for:
  the Rust's call of `self.now()` before a publish is refused for an equal rank is
  fixed by T42's follow-up. This ticket does not move that read and asserts nothing
  that the read breaks.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The lookup and the
  guarantees land, and pass `just check-specs` and `just analyse-specs`, before any
  test or code.
- **A gate that cannot fire.** Nothing reads a guarantee's body. A test that only
  catches "some refusal" passes while the name or the order is wrong, so each test
  asserts the refusal's name and, where the order shows, the case in which two
  refusals apply at once. The Rust's behaviour does not change, so a new Rust test
  passes when first run: it is shown to bite by a deliberate break, as
  `docs/reference/testing.md` asks.
- **A renumbering that shifts twice.** Replacing `.1` with `.2` and then `.2` with `.3`
  moves the first tags two places. The tags move in one pass, or highest number first.
- **Half a contract.** The double's names change and the Rust's do not. A double test
  left on an old name fails loudly; a page or a note left on one does not.
- **A wire that moves by accident.** No status, code or error shape changes here. The
  verification shows the service's map untouched.
- **A public surface.** The Rust's enums keep their variants and fields. If `just semver`
  reports a change, the ticket has done more than it should: stop and read the diff.
- **The model's bound.** `quint/verify.txt` holds one bound, and a later change never
  lowers one. A new property is timed on a draft, one property at a time, before the
  model's step relies on it; one that does not fit the verify job stops and asks.
- **The small denominator.** Each new branch in the double has its test, and the Rust
  gains none, so `just coverage` stays at or above 90%.
- **lychee and typos over `tickets/`.** The hand-back notes write paths and test names
  as code spans, never as links.

## Goal

The specification names the refusals of a publish and of the four lease actions and
fixes the order they are checked, in one `@guarantee` on `Publishing` and one on
`Consuming`. The lease actions carry a lease's id, each rule looks the lease up, and the
`Consuming` surface provides them for any id a caller presents. An id that names no
lease is refused as `LeaseNotActive` and is never an error, in the specification's
reading, the library, the service and the double. The double refuses under the
contract's names, `LeaseNotActive`, `LeaseNotYours` and `EqualRank`, and its
`MarkConflict` carries nothing the caller did not send. The Quint model carries a
refusal's name the way the maintainer answers at step 2. The wire's statuses, codes and
error shape are unchanged. Every `rule-failure` tag of the seven lease rules names the
id `just plan-spec pachinko` prints for it.

## Non-goals

- No lease id in the specification, no `last_lease_id`, no change to the id's text form
  or to the lease view. Those are `tickets/T50-lease-id.md`'s.
- No answer: `Published`, `Renewed`, `Marked`, `Released` and `expires_at` in the
  `Batch` are `tickets/T51-answers.md`'s. One exception: if the maintainer's answer at
  T51's step 3 has `Renewed`, `Marked` and `Released` name the lease's id itself, this
  ticket makes that one change to them, with the trigger that carries the id.
- No rank bound and no check for a rank out of range. This ticket leaves room for the
  `RankOutOfRange` line; `tickets/T48-bound-rank-to-signed-64-bit.md` lands the bound
  and the refusal.
- No start rule, no surface for it and no `ConfigRefused` guarantee
  (`tickets/T47-start-rule-and-config-bounds.md`). The double's `ConfigRefused` and the
  Rust's `ConfigError` are not touched.
- No `NothingClaimed` and no change to a Pull rule
  (`tickets/T46-no-claim-without-records.md`). `PullRefused` and `ReleaseRefused` stay
  the double's restatements.
- No removal of joining or of `UnknownPublisher` and `UnknownConsumer`
  (`tickets/T45-drop-joining.md`), and no wording for them in the module.
- No move of the Rust's clock read on a publish refused for an equal rank. That is the
  follow-up of `tickets/T42-clock-model.md`, by the maintainer's answer of 2026-12-07.
- No new status, code or field on the wire, and no change to the transport's six codes.
- No ack, nack or renew added to the Quint model.
- No new variant, field or message in the Rust's `PublishError` and `LeaseActionError`.
- No edit to finished tickets that quote an old obligation id or an old refusal name.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | The seven lease rules by id, each with its lookup and `requires: exists lease`; the id named in their emissions, only if the maintainer's answer at T51's step 3 asks for it; the four actions in `Consuming`'s `provides`, outside the loop; `@guarantee PublishRefusals` and `@guarantee LeaseActionRefusals`; `ActionsNameTheirLease` and the Vocabulary entry for a lease, re-read with the lookup; the Publish comment, the comment above `PublishNewKey`, the Ack and nack comment, `MarksStandHoweverLeaseEnds` and the Open Questions comment, re-read against the guarantees |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt`, at the base or after the closing merge or rebase, and each path only where that tree holds it | The lease's id as the argument of every lease action the model has, in place of the list's index T50 leaves there, with the lookup in its guard and `step`'s choice of an id never granted; the id in each answer of the model that names a lease, the `Batch` and T51's `Released`; `ActionsNameTheirLease` for each of them; how the model carries a refusal's name, as the maintainer answers at step 2 (`Answer`, `unanswered`, `UnansweredStepChangesNothing` and a property per name, or none of these); each mutant patch the edit breaks, re-cut; the trace fixtures, regenerated if they exist, with their generator and the two replays, how each replay maps a lease, and in each replay's list of what it does not compare the row for a refusal's name |
| `quint/verify.txt`, `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines, on the same condition, and only as the maintainer answers at step 2 | The record of any property, mutant or measured time the answer adds; a bound is raised or kept, never lowered |
| `crates/libpachinko/src/error.rs`, `lib.rs`, `queue/renew.rs`, `queue/settle.rs`, `queue/publish.rs`, `queue/leases.rs` | shared, own lines | The doc comments that give the order's basis or say "rejected": the basis becomes the guarantee; no variant, field, message or behaviour changes |
| `crates/libpachinko/tests/queue/settle.rs`, `lease.rs`, `expiry.rs`, `invariants.rs`, `publish.rs` | shared, own lines | The `rule-failure` tags of the seven lease rules, moved up one; the tests of an id never issued, tagged with the seven new `.1` ids; `// obligation: guarantee.<Name>` on the tests that pin each guarantee |
| `crates/libpachinko/tests/queue/walk.rs`, `walk/model.rs` | shared, own lines, only if step 1 finds the walk's model or its labels say something the lookup makes false | The same |
| `crates/pachinko/src/http/leases.rs` | shared, own lines | The module comment's basis for the order |
| `crates/pachinko/tests/http.rs` | shared, own lines | Its four `rule-failure` tags, moved up one; a wire test of a well-formed id never issued, sent by a consumer that has joined, for each of the four routes, unless T50's merged test already is that driver |
| `docs/reference/http-api.md` | shared, own lines | The paragraph on a lease route's check order: the same checks and codes, with the guarantee as the basis and the path's parse marked as the transport's; the Errors table only where a "When" cell says other than the contract |
| `docs/reference/testing.md` | shared, own lines | The rows that read a refusal, where a description or a test name is made false; the row for an id never issued and the counts, if step 2 adds one; the tag convention's sentence if a guarantee tag needs one |
| `docs/explanation/architecture.md`, `docs/reference/api.md` | shared, own lines | "in the order of the rules' `requires`", and any other sentence step 1 finds made false |
| `CHANGELOG.md` | shared, own lines | Both Unreleased sections |
| `double/pachinko_double/refusals.py`, `exceptions.py`, `settle.py`, `publish.py` | shared, own lines, if the base holds `double/` | `LeaseFenced` split into `LeaseNotActive` and `LeaseNotYours`; `EqualRankRefused` renamed `EqualRank`; `MarkConflict` without the mark that stands, in its fields and its message; the triggers' and guards' transcribed comments, by id |
| `double/tests/test_settle.py`, `test_ack_nack.py`, `test_expiry.py`, `test_deferral.py`, `test_publish.py`, `test_interface.py`, `test_coverage.py` | shared, own lines, if the base holds `double/` | Every assertion that names `LeaseFenced` or `EqualRankRefused`; S085's assertion on `conflict.mark`; the tests of an id never issued, for all four actions; the exported names; `SCENARIO_COUNT` |
| `double/pachinko_double/rules.py`, `double/tests/test_lease_end.py`, `double/tests/test_guide.py` | shared, own lines, if the base holds `double/`, and only if step 1 finds a docstring, a comment or a transcript made false | The wording on a fenced lease and on the refusal past fencing; a transcript of the guide that prints a refusal |
| `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/unreachable-answers.svg` | shared, own lines, if the base holds `double/` | The exported names; finding 5, N11, N20, N21 with its flowchart, N24, N26 and the rulings table; the figure's text where it names `LeaseFenced` |
| `tickets/README.md` | shared, own lines | T52's Status cell |
| `tickets/T52-refusals.md` | ticket | `status:` and hand-back notes |

## Steps

**A delta from `CONVENTIONS.md` §14, for every adversarial review below.**
The adversarial reviews use Codex with `-m gpt-6.2-sol` at high reasoning effort, in
place of the model `CONVENTIONS.md` §14 prints, by the maintainer's instruction, as the
hand-back of `tickets/T43-caller-contract.md` records under "Deltas from this ticket's
text, by the maintainer's instruction (2026-12-07)".
The command also takes `< /dev/null`, and `-o` names a last-message file that is then
copied to the findings file, since a read-only Codex cannot write one.

0. **The worktree and the baseline.** Create the branch `ticket/t52-refusals` and its
   worktree from `main`, after T43, T50 and T51 have merged (`CONVENTIONS.md` §11). If
   `main` does not hold `double/` or `quint/pachinko.qnt`, **stop and ask** the
   maintainer which base to use: T43 itself ran on another base for that reason. Run
   `just initialize` (network, authorised by this step). Run `just check` before any
   edit and quote its last line as the baseline. A red baseline is a defect of the
   base, not this ticket's work. Then, still before any edit, run the four searches
   Verification marks "must match at step 0" and quote them: that shows each can
   match. One that does not match means an earlier ticket has taken that part of the
   work: stop, name the ticket and the part, and ask before going on.
1. **The merged state and the plan.** Use the `plan-change` skill. Read
   `docs/decisions/0025-caller-contract.md` in full, and what T50 and T51 merged, with
   the maintainer's answer in T51's hand-back on which arguments an answer or a refusal
   names. If T51's hand-back holds no such answer, stop and ask. Read with it what
   that answer says of the guarantees' closing sentence, that a refusal tells the
   caller its name and what the caller sent. If the answer narrowed what a refusal
   carries and says nothing of that sentence, stop and ask whether it stands as
   worded: the words are the answer to point 3 beside the nine, and this ticket does
   not reword them alone. Note
   for each of T45, T46, T47, T48 and T42's follow-up whether it has merged and what it
   changed in a text this ticket edits. Re-read everything "What exists today" names
   and correct each line number. Run `just plan-spec pachinko`, keep its output as the
   "before" list, and count the `rule-failure` tags of the seven lease rules by id and
   by file. Read `quint/` and say which lease actions the model has, whether
   `quint/traces/` and either replay exist, and where each replay's list of what it
   does not compare lives if they do. Write down, before any test: the specification
   lines to change; the tags to move; the tests to change and add; the double's
   changes; each page and note to change.
2. **Authorisation required: how the Quint model carries a refusal's name.** Put the
   question to the maintainer with the model in front of it: `Answer`, `unanswered`,
   `UnansweredStepChangesNothing`, the mutants and the bound as step 1 found them, the
   three facts and the three options of "The Quint model and a refusal's name", each
   option's cost restated against that tree. Recommend nothing beyond the evidence.
   Beside it, ask:
   - Under option A, what a step hands back that no rule answers and that is not a
     refusal of this contract: a party that has not joined, a second join, and any
     behaviour the model's header still lists under "Not yet modelled".
   - Under option B or C, or if the tree holds no replay, which ticket maps a
     refusal's name in each replay, since a row in a replay's list names that ticket.
   - Whether an id never issued gets a catalog row of its own, covering all four
     lease actions, or its cases join the rows whose tests already send one or end a
     lease (S042, S049, S052 and S057). The title suggested for a new row, not ruled:
     "A lease action naming an id never issued is refused as not active and changes
     nothing".
   - If the tree holds no `quint/pachinko.qnt`, whether a Quint model of this
     specification is being built on another base, and whether this ticket waits.

   Stop until the maintainer answers, and quote the answers in the hand-back, dated. An
   answer that names something outside these points is a new design: record it and stop
   again. If the closing merge or rebase at step 10 brings ack, nack or renew into the
   model, or a replay or `quint/traces/` the base did not hold, the question is put
   again against that tree before the model's step is redone.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T52-1, before the stop:
   the question as it will be put, against the tree. Is every statement about the model,
   its properties, its mutants and the replays true of this tree? Does any option's
   cost go unsaid, or lean on an option the question was meant to leave open? Does the
   question ask for anything decision 0025 already rules?
3. **The specification: the lookup by id.** Use the `spec-change` skill, which hands
   Allium work to the `allium` skill. In each of the seven lease rules change the
   trigger to carry `lease_id`, add `let lease = Lease{id: lease_id}` and, directly
   after it and before any clause that reads `lease`, `requires: exists lease`. Keep
   the binding name `lease`, which T51's emissions read; where the answer step 1 read
   has `Renewed`, `Marked` and `Released` name the id itself, change those emissions
   here and no other part of them. Move `Ack`, `Nack`, `Renew`
   and `Release` out of `for lease in leases:` in `Consuming`'s `provides`, each with
   `lease_id`. Re-read `ActionsNameTheirLease` and the Vocabulary entry for a lease so
   that an action carries the lease's id. Confirm by reading, since the checker does
   not report it: no clause reads `lease` above `requires: exists lease`;
   `record.mark` is still read only behind `requires: record.status = held`; the guards
   of the two Ack rules, of the two Nack rules and of the two Release rules are still
   disjoint.
4. **The specification: the guarantees.** Add `LeaseActionRefusals` to `Consuming` as
   drafted. Its closing sentence, on what a refusal tells the caller, lands as the
   answer step 1 read leaves it, and so does the same sentence in the guarantee on
   `Publishing`: as drafted if that answer lets it stand, and in the maintainer's
   words if it does not. The guarantee and the double's fields at step 8 then say the
   same thing. For `Publishing`, read what T48 merged and take the case that holds:
   - *T48 has not merged.* The module has no bound, so the `RankOutOfRange` sentence
     has nothing to rest on. Write `PublishRefusals` with the `EqualRank` sentence, the
     sentence on the order and the sentence on what a refusal tells, and say in the
     hand-back that T48 adds its line first in the order.
   - *T48 has merged and a guarantee on `Publishing` names `RankOutOfRange`.* Add the
     `EqualRank` sentence after it in that one guarantee, with the sentences on the
     order and on what a refusal tells if they are missing. Do not write a second
     guarantee. The hand-back says which name the guarantee has.
   - *T48 has merged the bound and states the refusal elsewhere.* Write
     `PublishRefusals` whole, as drafted, with the `RankOutOfRange` line first and the
     bound worded as T48 merged it. If T48's own statement then contradicts the
     guarantee, stop and ask.

   Re-read the Publish comment, the comment above `PublishNewKey`, the Ack and nack
   comment, `MarksStandHoweverLeaseEnds` and the Open Questions comment: where one says
   "rejected", it names the refusal or points at the guarantee, and no decided date or
   closure in them is lost. Write no sentence about a caller that has not joined. Run
   `just check-specs` and `just analyse-specs`, then `just plan-spec pachinko`, keep
   its output as the "after" list, and list each obligation id that appeared or moved.
5. **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   the base or after the closing merge or rebase: that model is derived from this
   specification and never leads it, so the same change updates it wherever it models
   what this ticket changes. The rule is the same-change rule in `AGENTS.md` and
   `docs/decisions/0022-quint-model-of-the-queue.md`, the record that introduced the
   model; both exist wherever the model does. Read the condition again after the
   closing merge: if it brought in the model, `quint/traces/` or a replay the base did
   not hold, or changed `quint/pachinko.qnt` or a patch under `quint/mutants/`, the
   rest of this step is done then, against the merged tree, before any gate runs, each
   stop in it included.

   What this ticket touches in the model, under every answer to step 2: every lease
   action the model has takes the lease's id, as the specification now does, and looks
   the lease up. `tickets/T50-lease-id.md` gives the model's lease its id and leaves a
   release naming its lease by the list's index; this step moves the release, and any
   other lease action the tree has, to the id. Every answer of the model that names a
   lease moves with it: the `Batch` a pull hands back, and the `Released` that
   `tickets/T51-answers.md` added, name the lease by its id, where T50 and T51 left
   the list's index. A release that takes an id and is answered with an index is a
   defect of this step. So the step's lease argument is an id;
   the guard's first conjunct is `requires: exists lease`, a lease of the list with
   that id (at `2c55524` it is `guard_ReleaseRequeuesPocket`'s two bounds on the
   index, under comments that quote `when: Release(consumer, lease)`); `step` chooses
   among the ids granted and one never granted, where it chooses an index past the
   list's end today; `ActionsNameTheirLease_release`, and its like for any other lease
   action, follows the reworded guarantee; and the witness `staleReleaseRefused` is
   read again against the lookup. This step starts from what T50 merged.

   Then what the maintainer answered at step 2, and no more: under option A, the
   variants of `Answer`, the split of `unanswered`, the reworded
   `UnansweredStepChangesNothing`, one property per name in reach and one mutant per
   property; under option B or C, nothing more in the model. A name out of the model's
   reach is not added to it. Where the model's header lists a behaviour under "Not yet
   modelled", change nothing there and say so in the hand-back.

   In this order: read `just --summary` and say in the hand-back whether it lists
   `verify-quint` and `quint-traces`; edit the model; where `verify-quint` is listed,
   time each new property on a draft, one at a time, before relying on it, and **stop
   and ask** if `just verify-quint` no longer fits its CI job, never dropping an
   instance, shrinking a domain or lowering a bound; where it is not listed, run
   nothing in its place and say in the hand-back that no new property was timed or
   verified on this tree; re-cut
   each mutant patch under `quint/mutants/` that the edit breaks, keeping its mutation
   and the property it names, and list each in the hand-back; if `quint/traces/`
   exists and `quint-traces` is not listed, stop and ask, running nothing in its
   place; if it is listed, run `just quint-traces` to regenerate the fixtures, changing
   `scripts/quint-traces.py` where a witness changes, and keep each replay that exists
   green, the Rust test under `crates/libpachinko/tests/queue/walk/` in `just test` and
   `double/tests/test_replay.py` in `just python-double`, where a field or a step the
   model gained is either mapped or added to that replay's own list of what it does
   not compare, with the ticket that will map it, and a step only with the
   maintainer's answer on which ticket that is; then run `just check-quint`, and
   `just verify-quint` if the recipe exists. The fixtures come before the two gates:
   where the landing tree's gates check the model against its fixtures, both fail on a
   model whose hash the fixtures do not record. Read what that tree's recipes check
   and say so in the hand-back. At `2c55524` neither reads a fixture, since
   `just check-quint` typechecks the model and `just verify-quint` runs its
   properties, witnesses and mutants, and the `Justfile` has no `quint-traces` recipe,
   which is why the recipe list is read first. In each replay
   that exists, the row for a refusal's name is dropped, rewritten or kept as step 2's
   answer says, and the row for a lease id's value is T50's. How each replay maps a
   lease moves with the model: where it mapped the model's index to the
   implementation's id, it maps the model's id, in a lease action's argument and in
   each answer that names a lease.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T52-2: the specification
   diff, and the model's diff if there is one, against decision 0025 and step 2's
   answers. Does any lease rule read `lease` before `requires: exists lease`? Is any of
   the four actions still provided only for the consumer's own leases? Do the two
   guarantees name exactly the contract's refusals for their surface, in the contract's
   order, and nothing of joining, of a pull or of the start rule? Does the model follow
   the answer and no more, and is each re-cut mutant still caught by the property it
   names?
6. **The obligation tags.** From step 1's "before" list and step 4's "after" list,
   write the mapping of every `rule-failure` id of the seven lease rules, old to new.
   Move every tag in `crates/` in one pass, or highest number first, the `//!` line in
   `crates/libpachinko/tests/queue/invariants.rs` included. Count the tags by id and by
   file again: each old id's count equals its new id's count. Then place the seven new
   `.1` ids. A tag names the first `requires` that fails in the case that pins it: an
   id never issued fails `requires: exists lease`, which is `.1`, and an ended lease
   fails `requires: lease.status = active`, now `.2`, since the module's rules still
   read an ended lease and forgetting one is a permission. The Rust cannot tell the two
   cases apart, so read each test that carries a moved `.2`. Where its only case of a
   lease that is not active is an id never issued, as in S042 and S049 at `1001fc2`,
   that case pins `.1` and the test gains the `.1` tag. It drops its `.2` only if
   another test carries that id; otherwise it gains a case that ends a lease and keeps
   it. At `2c55524` the lease-is-active id of `AckRepeats`, of `NackMarksRecord` and
   of `NackRepeats` is tagged in S042 or S049 alone. No id loses its last tag: the ids
   tagged for the seven rules are exactly the ids the planner prints for them, 30 at
   `2c55524` and 37 once each rule has its new `requires`. The hand-back's table
   gives, for each id of the seven rules, the tests that carry it and the case each
   rests on.
7. **The tests, red first where the code will change.** In the library, the service
   and the double, pin what the record asks for: an ack, a nack, a renew and a
   release naming a well-formed id never issued, by a consumer that holds a lease of
   its own, are each refused as `LeaseNotActive` (409 `lease_not_active` on the wire),
   never as an error, a panic, a defect or a 5xx, and the whole snapshot is equal
   before and after. For ack and nack, send two cases. With a key the consumer's own
   lease holds, the refusal and the equal snapshot show that the id is not passed over
   for the consumer's own lease: no mark lands on the record it holds. That case does
   not show the order, since a check of the record first would find the record. With a
   key no lease holds, `LeaseNotActive` and not `RecordNotHeld` shows the lease checked
   before the record. Keep the cases the tests of S042 and S049 already have, and add
   what is missing: the second ack and nack case, the renew and the release in the
   library, the release in the double, and all four over the wire. Tag the Rust
   tests with the seven new `.1` ids and, if step 2 gave the case a row of its own,
   the new scenario id, taken from the catalog's next free id at the time, never by
   assumption. Tag the tests that pin each guarantee with
   `// obligation: guarantee.<Name>`: for the lease actions the name of each refusal
   and the lease before the record (S070) and the record before the mark; for a
   publish, `EqualRank`. In the double, change every assertion on `LeaseFenced` to the
   refusal the case meets (`LeaseNotActive` for an ended lease and an id never issued,
   `LeaseNotYours` for another consumer's active lease), every `EqualRankRefused` to
   `EqualRank`, and S085's assertion to what `MarkConflict` still carries; add a test
   that a publish refused for an equal rank reads no clock in the double. Show each
   changed double test failing against the unchanged double and quote the failures.
   The Rust's behaviour does not change, so show each new Rust test biting by a
   deliberate break, such as swapping the two lease checks, and quote the failure and
   the restored pass. Assert nothing about the clock of a Rust publish refused for an
   equal rank.
8. **The code.** Use the `rust-change` skill for the Rust: the doc comments in Files
   touched, with the guarantee as the order's basis, and nothing else. Then the double:
   split `LeaseFenced`, rename `EqualRankRefused`, drop the mark from `MarkConflict`'s
   fields and message, update `exceptions.py`, and bring the transcribed `when:`, `let`
   and `requires` comments in `settle.py` in line with the module. The double may go on
   looking an id up among every lease it keeps; nothing may depend on telling an ended
   lease from an id never issued. What each of the double's refusals carries of what the
   caller sent follows the answer step 1 read. Today `EqualRankRefused` carries the
   pocket key, the record key and the rank, and not the payload or the publisher. Under
   "every argument" its fields gain what is missing. Under the other reading its fields
   are the arguments that answer names as telling which action is refused, which need
   not be today's three: compare the two and change what differs. Under either
   reading the confirmed rule has a refusal name the caller, and while `Publish` takes
   a publisher the caller is the publisher, which `EqualRankRefused` does not carry
   today. Whether the double's refusal carries it until
   `tickets/T45-drop-joining.md` lands is read from that answer; if the answer does
   not say, ask before the fields move, since the rule lets a reply leave out what the
   caller sent and no answer says which the double is. Read each other refusal this
   ticket touches against the answer in the same way. The Rust's variants do not move
   with it, since a return value "need not repeat what the caller sent". Run
   `just fmt-check`, `just clippy`, `just test`,
   `just coverage`, `just doc`, `just effects`, `just semver` and `just python-double`
   as the change needs them.
9. **The notes and the handbook.** `double/SPEC-NOTES.md`: finding 5 says the names,
   the order and the form are ruled and landed, citing decision 0025; N11, N20 and N21
   say which names the double now uses, N21's flowchart draws two lease refusals and a
   `MarkConflict` that carries no mark, and N24 and N26 follow; the rulings table gains
   its row. Cite notes by N-id and finding number, and keep what a note records of the
   past as the past. Correct `double/README.md` and the figure's text. Then use the
   `review-docs` skill for every page in Files touched: `docs/reference/http-api.md`
   states the same checks and codes with the `LeaseActionRefusals` guarantee as their
   basis and says which checks are the transport's; `docs/reference/testing.md` gains
   the new row with its counts, if step 2 added one, and each row whose description or
   test name was made false is corrected; `docs/explanation/architecture.md` follows.
   Record the change in both Unreleased sections of `CHANGELOG.md`. Run
   `just check-docs`.
10. **Close.** Use the `project-check` skill. Run `git fetch origin` (network,
    authorised by this step) and merge or rebase onto the base step 0 named: the
    remote-tracking branch as that fetch left it, `origin/main` or the `origin/`
    branch of another base, and never a local branch of the same name, which the
    fetch does not move. Read step
    5's condition again against the merged tree, and step 2's: if the merge brought in
    or changed the model, a mutant patch, the fixtures, a replay or a lease action in
    the model, do step 5 again there, and put step 2's question again if it brought in
    ack, nack or renew, a replay, or `quint/traces/`, as step 2 says. Re-read what T45,
    T46, T47 and T48 merged meanwhile, step 4's three cases among it. Rerun and requote
    the Verification block at the resulting commit. Set `status: done` here and in
    `tickets/README.md`, and write the hand-back notes, each quoted output headed by its
    commit.

    **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T52-3: the whole diff,
    both lenses, with the `review-change` skill's questions beside them. Can the gate
    pass while an action is refused under a wrong name, or in a wrong order, in the
    library, over HTTP or in the double? Is an id never issued anywhere an error and
    not a refusal? Did a status, a code or the error shape move? Does any tag name an
    id the planner does not print, or any page, comment or note still give "the order
    of the rules' `requires`" as the basis or name `LeaseFenced` or `EqualRankRefused`
    as current? Did the diff touch the clock read of a refused publish, joining, a Pull
    rule or the start rule? Then run `just check`.

    **Authorisation required:** pushing the branch and opening the pull request are
    each asked for separately.

## Acceptance criteria

- The maintainer's answers at step 2 are quoted in the hand-back with their date, and
  nothing before them chose an option or edited the model.
- In `docs/specs/pachinko.allium` each of the seven lease rules has
  `let lease = Lease{id: lease_id}` followed directly by `requires: exists lease`, and
  no clause above that `requires` reads `lease`. The `Consuming` surface provides
  `Ack`, `Nack`, `Renew` and `Release` with `lease_id`, outside any loop.
- `Consuming` has a guarantee that names `LeaseNotActive`, `LeaseNotYours`,
  `RecordNotHeld` and `MarkConflict` in that order. `Publishing` has one guarantee that
  names `EqualRank`, and `RankOutOfRange` before it if T48 has merged. Neither names a
  refusal of joining, of a pull or of the start rule. `just check-specs` and
  `just analyse-specs` report no diagnostics and no findings.
- No comment or guarantee of the module says an action "carries that lease" or "carry
  that lease", and each place "What exists today" lists as saying "rejected" names its
  refusal or its guarantee.
- An ack, a nack, a renew and a release naming an id never issued are each refused as
  `LeaseNotActive`, with the snapshot equal before and after, in the library, in the
  double and over HTTP (409 `lease_not_active`), an ack and a nack with a key no lease
  holds among them. Each test is tagged, and each was
  shown to fail: against the unchanged double, or by a deliberate break of the Rust.
- The double has `LeaseNotActive`, `LeaseNotYours` and `EqualRank`, exports them from
  `pachinko_double.exceptions`, and has no `LeaseFenced` or `EqualRankRefused`. Its
  `MarkConflict` has no `mark` field and its message names no mark. `ConfigRefused`,
  `PullRefused` and `ReleaseRefused` are unchanged. `just python-double` passes.
- The hand-back quotes the maintainer's answer at T51's step 3 on which arguments an
  answer or a refusal names. Each of the double's refusals carries of what the caller
  sent what that answer gives, and the seven lease rules' emissions name the lease as
  that answer gives. The closing sentence of each guarantee is worded as that answer
  leaves it, and says the same as the double's fields do.
- Every refusal test asserts the refusal's name. S070's case, an ack by another
  consumer of a key the lease's pocket does not hold, is `LeaseNotYours` in both
  implementations, and a test in each pins the record before the mark.
- The `rule-failure` ids of the seven lease rules tagged in `crates/` are exactly the
  ids `just plan-spec pachinko` prints for them, each of the seven `.1` ids is tagged
  on a test that sends an id never issued, and the hand-back shows the counts by id
  before and after with the case each tag rests on.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module.
- `crates/pachinko/src/http.rs` is unchanged against the base, or the hand-back shows
  that its status and code functions are; `loadgen/` is unchanged.
- No comment or page gives "the order of the rules' `requires`" as the basis of the
  check order.
- `quint/pachinko.qnt`, where the tree holds it, takes the lease in every lease action
  it has as the specification does, names a lease by its id in every answer that names
  one, carries a refusal's name as step 2's answer says and no further, and passes
  `just check-quint`, and `just verify-quint` where the recipe exists; each re-cut mutant
  is listed with the property it names; a bound in `quint/verify.txt` is not lowered. Where
  a replay exists, its row for a refusal's name is as the answer says, and it maps a
  lease by the model's id in a lease action's argument and in each answer. The hand-back
  says what that tree's gates check of the fixtures.
- `double/SPEC-NOTES.md` says finding 5 is ruled and landed, and N11, N20 and N21 name
  the refusals the double now raises.
- The Rust's public items are unchanged: `just semver` reports no change, and its
  report is quoted. `just coverage` reports at or above 90%; `just effects` passes.
- The diff changes no line of `crates/libpachinko/src/queue/publish.rs` other than a
  doc comment, and moves no clock read.
- If step 2 gave an id never issued a catalog row, the row names tests that exist, its
  id is tagged once per suite, and the counts in `docs/reference/testing.md` and in
  `double/tests/test_coverage.py` match. `just check-docs` passes.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on `rg`'s status 1, never on an error, and
follows a positive control over the same files. The four searches marked "must match
at step 0" are run once before any edit and must match then. Set `base` to the base
step 0 named. `double/SPEC-NOTES.md` is not searched for the old names: it keeps them
where a note records the past. Finished tickets under `tickets/` are not searched. If
step 4 gave a guarantee another name, use that name below and say so.

```bash
set -o pipefail
base=origin/main
rules='AckMarksRecord|AckRepeats|NackMarksRecord|NackRepeats|Renew|ReleaseRequeuesPocket|ReleaseIdlesEmptyPocket'
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
mkdir -p ai_tmp/t52
just plan-spec pachinko >| ai_tmp/t52/plan-after.json; echo "exit $?"
# the seven lease rules look the lease up (prints 7, exit 0)
rg -c 'let lease = Lease\{id: lease_id\}' docs/specs/pachinko.allium; echo "exit $?"
# each lookup is followed directly by its existence test (prints 7, exit 0). This
# shows adjacency and no more: that no clause above the test reads the lease is step
# 3's reading, and the order in which a rule's clauses are read is defined by no tool
rg -c -U 'let lease = Lease\{id: lease_id\}\n\s+requires: exists lease\n' \
  docs/specs/pachinko.allium; echo "exit $?"
# positive control: the surface the next search reads is found (exit 0)
rg -c '^surface Consuming' docs/specs/pachinko.allium; echo "exit $?"
# must match at step 0. No lease action binds a Lease any more: rg must exit 1
rg -n '(Ack|Nack|Renew|Release)\(consumer, lease[,)]' docs/specs/pachinko.allium
[ "$?" -eq 1 ]; echo "exit $?"
# both guarantees are in the module (prints 2, exit 0)
rg -c '@guarantee (PublishRefusals|LeaseActionRefusals)' docs/specs/pachinko.allium
echo "exit $?"
# the tags of the seven lease rules, counted by id, for the hand-back's table (exit 0)
rg -o --no-filename "rule-failure\.($rules)\.[0-9]+" crates | sort | uniq -c
echo "exit $?"
# the ids tagged are exactly the ids the planner prints for the seven rules: neither
# list is empty, both hold 37 ids, and diff prints nothing (exit 0). Only a line that
# is a tag counts, so an id named in another comment cannot stand in for one
rg -o --no-filename "^\s*// obligation: rule-failure\.($rules)\.[0-9]+\s*$" crates \
  | sed 's/^.*obligation: //; s/[[:space:]]*$//' | sort -u >| ai_tmp/t52/tagged.txt
echo "exit $?"
rg -o "rule-failure\.($rules)\.[0-9]+" ai_tmp/t52/plan-after.json | sort -u >| ai_tmp/t52/planned.txt
echo "exit $?"
wc -l ai_tmp/t52/tagged.txt ai_tmp/t52/planned.txt; echo "exit $?"
[ -s ai_tmp/t52/tagged.txt ] && [ -s ai_tmp/t52/planned.txt ]; echo "exit $?"
diff ai_tmp/t52/tagged.txt ai_tmp/t52/planned.txt; echo "exit $?"
# positive control: the trees the next search reads hold the word (exit 0)
rg -c -i 'requires' crates docs/reference docs/explanation | head -3; echo "exit $?"
# must match at step 0. No text gives the rules' requires as the order's basis:
# rg must exit 1
rg -n -U "order(\s|//[/!]?)+of(\s|//[/!]?)+the(\s|//[/!]?)+rules'" \
  crates docs/reference docs/explanation
[ "$?" -eq 1 ]; echo "exit $?"
if [ -d double ]; then
  # positive control: the double's refusals are read and the new names found (exit 0)
  rg -c 'class (LeaseNotActive|LeaseNotYours|EqualRank)\(' double/pachinko_double/refusals.py
  echo "exit $?"
  # must match at step 0. The old names are gone from the double's code, tests and
  # guide: rg must exit 1
  rg -n 'LeaseFenced|EqualRankRefused' double/pachinko_double double/tests double/README.md
  [ "$?" -eq 1 ]; echo "exit $?"
  # positive control: MarkConflict is found in the file the next search reads (exit 0)
  rg -c 'class MarkConflict' double/pachinko_double/refusals.py; echo "exit $?"
  # must match at step 0. MarkConflict carries no mark: rg must exit 1
  rg -n -U 'class MarkConflict[\s\S]*?self\.mark\b' double/pachinko_double/refusals.py
  [ "$?" -eq 1 ]; echo "exit $?"
  just python-double; echo "exit $?"
fi
# positive control: the service's map is read and holds the code (exit 0)
rg -c '"lease_not_active"' crates/pachinko/src/http.rs; echo "exit $?"
# the wire's map and the load generator are untouched against base: each prints nothing
git diff --stat "${base}...HEAD" -- crates/pachinko/src/http.rs; echo "exit $?"
git diff --stat "${base}...HEAD" -- loadgen; echo "exit $?"
# the publish path changed in comments only: read the diff, it must move no code line
git diff "${base}...HEAD" -- crates/libpachinko/src/queue/publish.rs; echo "exit $?"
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
just test; echo "exit $?"
just coverage; echo "exit $?"
just effects; echo "exit $?"
just semver; echo "exit $?"
just check-docs; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

None yet.

### Baseline (step 0)

### The merged state and the plan (step 1)

### Adversarial review T52-1 and the maintainer's answers (step 2)

### The specification (steps 3 and 4)

### The Quint model and adversarial review T52-2 (step 5)

### The obligation tags, before and after (step 6)

### Red tests and deliberate breaks (step 7)

### The code, the notes and the handbook (steps 8 and 9)

### The closing merge, adversarial review T52-3 and Verification (step 10)

### Handed back

## Open points

- **How the Quint model carries a refusal's name** is step 2's to put and the
  maintainer's to answer. This ticket assumes none of the three options.
- **Which ticket maps a refusal's name in a replay**, if no replay exists when this
  ticket lands or the answer leaves the name out of the model: asked at step 2.
- **The base branch.** If `main` does not hold `double/` or `quint/pachinko.qnt` when
  this ticket starts, step 0 stops and asks.
- **The order of this ticket and T48** is not fixed. Step 4 has a case for each, and
  the second to land adds the `RankOutOfRange` line.
- **The order of this ticket and T45** is not fixed. Until T45 lands, both
  implementations answer a consumer that never joined before any lease refusal of this
  contract, and a publisher that never joined before `EqualRank`. The rank refusal is
  the exception: it comes before the unknown-publisher check (wire row 6), and
  `tickets/T48-bound-rank-to-signed-64-bit.md` lands it. The module says nothing of a
  caller that never joined.
- **The guarantees' names**, `PublishRefusals` and `LeaseActionRefusals`, are the
  draft's. This ticket lands them unless T48's merged text or the maintainer gives
  another.
- **A refusal and the clock.** The drafted guarantees say a refusal "changes nothing"
  and do not speak of the clock. Whether a refusal may read the clock is T42's to
  state, and the Rust's `EqualRank` reads it until T42's follow-up lands.
- **Whether an id never issued gets a catalog row**, and its title, is asked at step
  2.
- **Who draws `double/diagrams/unreachable-answers.svg`.** Step 1 finds out, as T46
  also has to; if no script draws it, the hand-back says how its text was edited.
