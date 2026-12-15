---
id: T52
title: "Land the named refusals and their order: lease actions by id, a guarantee per surface, and the double's names (decision 0025, ruled)"
status: done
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
| `quint/verify.txt`, `docs/decisions/0022-quint-model-of-the-queue.md`, `docs/how-to/work-with-the-specs.md` (added at Stop 1, 2026-12-12) | shared, own lines, on the same condition, and only as the maintainer answers at step 2 | The record of any property, mutant or measured time the answer adds (and in `docs/decisions/0022-quint-model-of-the-queue.md`, Q1b's rule that `QM10` and `QM12` compare refusal names with `QM10` skipping `RankOutOfRange` and fixtures reaching each refusal); the property, mutant and run counts `docs/how-to/work-with-the-specs.md` prints; a bound is raised or kept, never lowered |
| `crates/libpachinko/src/error.rs`, `lib.rs`, `queue/renew.rs`, `queue/settle.rs`, `queue/publish.rs`, `queue/leases.rs` | shared, own lines | The doc comments that give the order's basis or say "rejected": the basis becomes the guarantee; no variant, field, message or behaviour changes |
| `crates/libpachinko/tests/queue/settle.rs`, `lease.rs`, `expiry.rs`, `invariants.rs`, `publish.rs` | shared, own lines | The `rule-failure` tags of the seven lease rules, moved up one; the tests of an id never issued, tagged with the seven new `.1` ids; `// obligation: guarantee.<Name>` on the tests that pin each guarantee |
| `crates/libpachinko/tests/queue/walk.rs`, `walk/model.rs` | shared, own lines, only if step 1 finds the walk's model or its labels say something the lookup makes false | The same |
| `crates/pachinko/src/http/leases.rs` | shared, own lines | The module comment's basis for the order |
| `crates/pachinko/tests/http.rs` | shared, own lines | Its four `rule-failure` tags, moved up one; a wire test of a well-formed id never issued, sent by a consumer that has joined, for each of the four routes, unless T50's merged test already is that driver |
| `docs/reference/http-api.md` | shared, own lines | The paragraph on a lease route's check order: the same checks and codes, with the guarantee as the basis and the path's parse marked as the transport's; the Errors table only where a "When" cell says other than the contract |
| `docs/reference/testing.md` | shared, own lines | The rows that read a refusal, where a description or a test name is made false; the row for an id never issued and the counts, if step 2 adds one; the tag convention's sentence if a guarantee tag needs one |
| `docs/explanation/architecture.md`, `docs/reference/api.md`, `docs/project/terminology.md` (added at T52-3, 2026-12-12) | shared, own lines | "in the order of the rules' `requires`", any other sentence step 1 finds made false, and the `Lease` row of `docs/project/terminology.md` (C07 ruling) |
| `CHANGELOG.md` | shared, own lines | Both Unreleased sections |
| `double/pachinko_double/refusals.py`, `exceptions.py`, `settle.py`, `publish.py` | shared, own lines, if the base holds `double/` | `LeaseFenced` split into `LeaseNotActive` and `LeaseNotYours`; `EqualRankRefused` renamed `EqualRank`; `MarkConflict` without the mark that stands, in its fields and its message; the triggers' and guards' transcribed comments, by id |
| `double/tests/test_settle.py`, `test_ack_nack.py`, `test_expiry.py`, `test_deferral.py`, `test_publish.py`, `test_interface.py`, `test_coverage.py`, `test_pull.py` (added at Stop 1, 2026-12-12) | shared, own lines, if the base holds `double/` | Every assertion that names `LeaseFenced` or `EqualRankRefused` (`test_pull.py` S095 included); S085's assertion on `conflict.mark`; the tests of an id never issued, for all four actions; the exported names; `SCENARIO_COUNT` |
| `double/pachinko_double/rules.py`, `double/tests/test_lease_end.py`, `double/tests/test_guide.py` | shared, own lines, if the base holds `double/`, and only if step 1 finds a docstring, a comment or a transcript made false | The wording on a fenced lease and on the refusal past fencing; a transcript of the guide that prints a refusal |
| `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/unreachable-answers.svg`, `double/diagrams/findings-notes.svg` (added at Stop 1, 2026-12-12) | shared, own lines, if the base holds `double/` | The exported names; finding 5, N11, N20, N21 with its flowchart, N24, N26 and the rulings table; both figures' text where they name `LeaseFenced` or finding 5 / `T52` |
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
base=origin/quint-spec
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
# (corrected after T47 merged to match the leading `queue` argument and `party.id`)
rg -n '(Ack|Nack|Renew|Release)\((queue, )?(consumer|party\.id), lease[,)]' docs/specs/pachinko.allium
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

### Baseline (step 0)

Run by the manager at `f965553` (base `origin/quint-spec`, before any edit):

- `just initialize` (with `PATH="$HOME/.cargo/bin:$PATH"`): `exit 0`.
- `just check`: `exit 0`; last line: `All checks passed and the worktree is unchanged.`
- The four "must match at step 0" searches all matched (`exit 0`):
  1. Lease actions binding a `Lease`: `docs/specs/pachinko.allium` lines 825, 847, 867, 890, 917, 931, 958.
  2. "the order of the rules' `requires`": `docs/explanation/architecture.md:245`, `docs/reference/http-api.md:162`, `crates/libpachinko/src/queue/renew.rs:156`, `crates/libpachinko/src/error.rs:136`, `crates/pachinko/src/http/leases.rs:3`.
  3. `LeaseFenced|EqualRankRefused` counts: `double/README.md` 1, `double/tests/test_publish.py` 6, `double/tests/test_interface.py` 2, `double/tests/test_expiry.py` 5, `double/tests/test_ack_nack.py` 5, `double/tests/test_pull.py` 2, `double/tests/test_settle.py` 13, `double/tests/test_deferral.py` 4, `double/pachinko_double/refusals.py` 2, `double/pachinko_double/publish.py` 4, `double/pachinko_double/settle.py` 7, `double/pachinko_double/exceptions.py` 4.
  4. `MarkConflict` with `self.mark`: `double/pachinko_double/refusals.py:92-105`.
- `just plan-spec pachinko` (`exit 0`, the "before" list): 255 obligations, no diagnostics, every id printed verbatim; 30 distinct `rule-failure` ids for the seven lease rules (`.1` to `.5` for `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`; `.1` and `.2` for `Renew`; `.1` to `.4` for `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`).
- Lines carrying a `rule-failure` id of the seven lease rules at `f965553`: `crates/libpachinko/tests/queue/settle.rs` 24, `crates/libpachinko/tests/queue/lease.rs` 16, `crates/libpachinko/tests/queue/invariants.rs` 3 (2 tag lines plus `//!` line 12 naming 2 ids, 4 occurrences in all), `crates/libpachinko/tests/queue/expiry.rs` 1, `crates/pachinko/tests/http.rs` 4 (48 lines, 49 occurrences total; plus `docs/decisions/0025-caller-contract.md:1549`, historical record, not edited).

Builder sandbox note (at `f965553`): `just`, `pixi`, pinned `allium`, `prek`, `typos`, `markdownlint` / `markdownlint-cli2`, `shellcheck`, and `quint` are not installed in this remote sandbox (`rustc 1.99.1`, `cargo 1.99.1`, and `python3 3.12.16` are present; `PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double` exited `0`, `Ran 319 tests in 0.924s`, `OK`). The manager ran every check that needs a missing tool or Apalache; each later section names its result or points at "Verification at the close" (step 10).

### The merged state and the plan (step 1)

Verified at `f965553` against `docs/decisions/0025-caller-contract.md` and every merged ticket since this ticket was drafted:

#### Maintainer answers from `tickets/T51-answers.md` (2026-12-10, "The maintainer's answers (step 3)")

- **Q3, which arguments an answer or refusal names** (`tickets/T51-answers.md:1738-1746`): `"Reading B (Recommended)"` — identifying arguments only (`Published(pocket_key, record_key, outcome)`, `Batch(consumer, lease, pocket, expires_at, records)`), not every argument of the trigger (no payload on `Published` or refusals).
- **Q8, how `Renewed`, `Marked`, and `Released` name the lease once T52 lands** (`tickets/T51-answers.md:1786-1793`): `"Keep lease: lease (Recommended)"` — keep the looked-up `lease: lease`; T52 does not change those emissions.
- **Q9, T52's refusal closing sentence under Reading B** (`tickets/T51-answers.md:1795-1803`): `"Reword to identifying args (Recommended)"` — T52 lands the closing sentence as `"…tells the caller its name and the arguments that identify what it refused."` (`PublishRefusals` already carries `"A refusal tells the caller its name and the arguments that identify what it refused, and nothing else."` at `docs/specs/pachinko.allium:1469-1470`; `LeaseActionRefusals` initially adapted it with `"of a lease"` and, by the maintainer's ruling of 2026-12-12 at T52-3, ends identically with `"…and nothing else."`).
- Because T51's hand-back holds all three answers, step 1's conditional stop on T51's answer and closing sentence does not fire.

#### Status of related tickets on `f965553`

- **T45 (`tickets/T45-drop-joining.md`, `done`, decision 0027):** Merged. Removed `Publisher`, `PublisherJoins`, `ConsumerJoins`, `UnknownPublisher`, `UnknownConsumer`, `PublisherAlreadyJoined`, `ConsumerAlreadyJoined`, `UniquePublisherId`, and `UniqueConsumerId`. `Publish(pocket_key, record_key, rank, payload)` has no caller to name; `Publishing` has no `facing` clause; `Consuming` faces `external entity Consumer { id: String }` as `party` and provides `Ack(party.id, lease, record_key)` etc. inside `for lease in leases:`. Left `S009`–`S010` as a catalog gap and added `S094`–`S097`. Added `LeaseFenced` in `double/tests/test_pull.py` lines 42 and 149 (`S095`), a file missing from T52's `Files touched` (asked at Stop 1).
- **T46 (`tickets/T46-no-claim-without-records.md`, `done`, merged at `6229110`):** Merged. Added `PullClaimsNothing` / `NothingClaimed`, `requires: limit >= 1` on `PullClaimsFrontPocket` and `PullFindsNoPocket`, updated `OldestFirst`, `double/diagrams/unreachable-answers.svg`, `quint/pachinko.qnt` (11 rules, 40 properties, 23 mutants before T48), and `S110`–`S111` in `docs/reference/testing.md`.
- **T47 (`tickets/T47-start-rule-and-config-bounds.md`, `todo`):** Not merged; runs in parallel on another branch. `docs/specs/pachinko.allium` still has `given { queue: Queue }`, no start rule, and no `ConfigRefused` guarantee.
- **T48 (`tickets/T48-bound-rank-to-signed-64-bit.md`, `done`, merged at `f965553`):** Merged. Added `valid_rank(rank)` (`-9223372036854775808` to `9223372036854775807`), `requires: valid_rank(rank)` on all five Publish rules, four rank invariants, and **`@guarantee PublishRefusals`** on `Publishing` (`docs/specs/pachinko.allium:1464-1473`) with the `RankOutOfRange` sentence and T51 Q9's closing sentence. Step 4 therefore takes its **second case**: add only the `EqualRank` sentence after `RankOutOfRange` in that one guarantee (no second guarantee, no new closing sentence). Added `RankOutOfRange` in `double/`, `S112` in `docs/reference/testing.md` (`SCENARIO_COUNT = 110`), `PublishRefusals_RankOutOfRange` (`fired == Set()`, `NoAnswer`) and 4 valid + 2 out-of-range ranks in `quint/pachinko.qnt` (44 properties, 11 witnesses, 28 mutants), and raised `pachinko_walk pass-shards=22` in `quint/verify.txt` and `.github/workflows/ci.yml`.
- **T50 (`tickets/T50-lease-id.md`, `done`):** Merged. Added `Queue.last_lease_id`, `Lease.id`, `new_lease_id`, `UniqueLeaseId`, `LeaseIdsBelowLast`, `LeaseIdsNeverReused`, `lease.id` in `Consuming`'s `exposes`, and the `entity Lease` comment (`docs/specs/pachinko.allium:317-326`, whose two lookup/refusal clauses become true of the module's letter with T52). Added wire row 8 (`non_v7` in `crates/pachinko/tests/http.rs:1030-1040`, sent by `"c1"` on an empty queue, so not a consumer holding its own lease). Added `Lease.id` and `State.last_lease_id` in `quint/pachinko.qnt`, leaving `Batch.lease` and `StepRelease.lease` as list indices for T52. Added `S104`–`S107`.
- **T51 (`tickets/T51-answers.md`, `done`, merged at `2df967e`):** Merged. Added `PublishOutcome`, `PocketFate`, `Published`, `Renewed`, `Marked`, `Released`, `expires_at` in `Batch`, `Published`/`Released` in `quint/pachinko.qnt` (`Released.lease` kept as a list index for T52), `S108`–`S109`, and answers Q1–Q9 (2026-12-10).
- **T55 (`tickets/T55-land-clock-model.md`, `done`, T42's follow-up, decision 0026):** Merged. Added `Queue.latest`, `at = max(now, queue.latest)` on clock-reading rules, `Timekeeping` surface, and five latest-time invariants. Moved the clock read in `Queue::publish` (`crates/libpachinko/src/queue/publish.rs:59-65`) into a lazy closure invoked only when shedding a record, so an `EqualRank` refusal neither reads the clock nor advances `latest` (superseding "What exists today" lines 298–299, pinned by `S098` in Rust and double). Ruled on 2026-12-08 (`"State only (Recommended)"`, `tickets/T55-land-clock-model.md:1978`, noted for T52 at `:1810-1813`, recorded in `docs/decisions/0026-clock-model.md`): a refusal leaves `queue.latest` alone and an implementation may read its clock and discard the reading; the double keeps its `FakeClock.reads` assertions as its own internal check. `double/tests/test_publish.py:439-475` (`S098`) already asserts `clock.reads == reads` and `latest` unchanged for equal-rank refusals on queued, held, and deferred keys, so no duplicate equal-rank clock-read test is needed in step 7.
- **T54 (`tickets/T54-reject-unknown-fields.md`, `done`) and T37 (`done`):** Merged. Every JSON request body carries `#[serde(deny_unknown_fields)]` (T52 adds or changes no HTTP request body type); `scripts/shell_fences.py` lints `sh` fences in tickets not `done`.

#### Corrected line numbers and facts against "What exists today" (at `f965553`)

- **`docs/specs/pachinko.allium` (1694 lines):**
  - Seven lease rules binding `lease`: `AckMarksRecord` (825), `AckRepeats` (847), `NackMarksRecord` (867), `NackRepeats` (890), `Renew` (917), `ReleaseRequeuesPocket` (931), `ReleaseIdlesEmptyPocket` (958).
  - `surface Publishing` (1450): `NeverRefusedForCapacity` (1454), `PublishRefusals` (1464–1473, already landed by T48 with `RankOutOfRange` and Q9 wording), `EveryDropIsVisible` (1475), `OldestSlotNewestPayload` (1486).
  - `surface Consuming` (1500): `facing party: Consumer`, `for lease in leases:` at lines 1519–1523 with `Ack(party.id, lease, record_key)`, `Nack(party.id, lease, record_key)`, `Renew(party.id, lease)`, `Release(party.id, lease)`.
  - `carry that lease` / `carries that lease`: Vocabulary entry for `Lease` (60–62), `ActionsNameTheirLease` (1541–1545). `entity Lease` comment is at lines 317–326 (already written by T50 for by-id presentation and refusal).
  - `"rejected"` occurrences to re-read against the guarantees: Publish comment (459, 461, 474, 479), comment above `PublishNewKey` (517), Ack and nack comment (803, 811), `ActionsNameTheirLease` (1544), `MarksStandHoweverLeaseEnds` (1588), Open Questions comment (1678). (General Allium phrasing in Vocabulary Outcome line 104, Clock lines 382/397/400, `NeverRefusedForCapacity` line 1455, and `TimeNeverDecreases` line 1627 is unchanged.)
- **`crates/libpachinko/`:**
  - `src/error.rs`: `PublishError` (17) has `EqualRank { key, rank }` alone; `LeaseActionError` (148) has `LeaseNotActive(LeaseId)`, `LeaseNotYours(LeaseId)`, `RecordNotHeld(RecordKey)`, `MarkConflict(RecordKey)` (joining variants gone, superseding "What exists today" lines 278–280).
  - Check order (superseding "What exists today" lines 282–284): `LeaseRegistry::check` checks `LeaseNotActive` then `LeaseNotYours` (`src/queue/leases.rs:133-147`, lines `141` and `143`; `release_with` at `158` and `161`), and `Queue::mark_held` checks `RecordNotHeld` (`src/queue/settle.rs:128`) then `MarkConflict` (`131`).
  - Doc comments needing basis/wording update: `src/error.rs:18-20` and `135-138`, `src/lib.rs:35-36`, `src/queue/renew.rs:156-160`, `src/queue/leases.rs:129-132`, `src/queue/settle.rs:113-116`, `src/queue/publish.rs:32-33`, and `tests/queue/walk/model.rs:433-434` (`"in the rules' order"`) and `456-462` (`"the lease is the consumer's and active"`). No variant, field, message, or code line changes (`src/queue/publish.rs:56-70` stays untouched; T55 already moved its clock read into a lazy closure at lines 59–65).
  - Tests (superseding "What exists today" lines 290–297): `settle.rs` S042 (97–143) and S049 (346–379) send `LeaseId::from_u128(99)` on held key `"k"` only (not an unheld key); `lease.rs` S100 (`every_remaining_lease_action_and_claim_id_refusal_leaves_the_latest_time_alone`, 967–982, helper `check_active_lease_refusals`, 880–899) already sends `LeaseId::from_u128(99)` for all four actions on `"held"` by `"c1"` holding its own lease; `identity.rs` S097 (180–207) sends `LeaseId::from_u128(42)` for `"stranger"` holding no lease; `walk.rs` resolves `LeaseChoice::Never` via `never_issued` (128, 225–245); `walk/model.rs` predicts all five refusal names (`EqualRank` at 236, `LeaseNotActive`/`LeaseNotYours` at 435–447, `RecordNotHeld`/`MarkConflict` at 463–480); `invariants.rs` lists the five refusal labels across lines 541–571 (`"publish EqualRank"` at 541–542, lease refusals at 553–571).
- **`crates/pachinko/` and `loadgen/`:**
  - `src/http.rs` maps the five refusals across lines 201–275 (`status()` at 201–215, `code()` at 218–232, `from_publish` at 245–254, `From<LeaseActionError>` at 266–275) and formats `{"error": code, "message": message}` (lines 644, 777); `src/http/batch.rs:41` maps `RowOutcome::EqualRank => Ok("equal_rank")`. Both stay untouched.
  - `src/http/leases.rs:3` says `"in the order of the rules' requires"` (update to `LeaseActionRefusals`).
  - `tests/http.rs` (superseding "What exists today" lines 309–312, since joining is gone): `UNKNOWN_LEASE` (445) is sent by `"stranger"` (holding no lease) in `S097` (`first_use_lease_actions`, 827–850) and answered 409 `lease_not_active`; `non_v7` (1032–1040, T50 wire row 8) is sent by `"c1"` on an empty queue. Neither tests a consumer holding an active lease of its own sending an id never issued (with held and unheld keys for ack/nack).
  - `loadgen/src/client.rs:98` reads HTTP status only; 0 matches for the five refusal codes in `loadgen/src/`. Untouched.
- **`double/`:**
  - `pachinko_double/refusals.py`: `ConfigRefused` (16), `RankOutOfRange` (27), `EqualRankRefused` (37), `PullRefused` (47), `LeaseFenced` (60), `RecordNotHeld` (76), `MarkConflict` (92, carrying `self.mark` at line 105 and `"is already {mark}"` at line 100), `ReleaseRefused` (108).
  - `pachinko_double/settle.py`: `_lease` (62), `LeaseFenced` at lines 120, 233, 319; `MarkConflict(..., mark)` at line 128. `publish.py`: `EqualRankRefused` at lines 8, 43, 318, 321. `exceptions.py`: re-exports at lines 19–21, 35–39. `rules.py:55`: mentions `"a fenced lease"`.
  - Tests naming `LeaseFenced` or `EqualRankRefused` (superseding "What exists today" lines 330–339, where ids were strings like `"never-issued"` and `SCENARIO_COUNT` was 93): after T50, lease ids in the double are 128-bit UUIDv7 integers (`v7(0, 999)` at `test_ack_nack.py:97, 127` and `test_settle.py:98, 224, 256`). Counts: `test_settle.py` (13), `test_publish.py` (6), `test_expiry.py` (5), `test_ack_nack.py` (5; S085 asserts `conflict.mark` at line 253), `test_deferral.py` (4), `test_interface.py` (2), and `test_pull.py` (2: lines 42 and 149, S095 — added to `Files touched` at Stop 1). `test_lease_end.py:250` mentions `"past fencing"`. `test_coverage.py:63` has `SCENARIO_COUNT = 110`.
  - `double/README.md`: line 24 (`110 scenarios`), line 101 (exported names); none of the `pycon` walkthrough blocks print a refusal or its message (`test_guide.py` unaffected).
  - `double/SPEC-NOTES.md`: rulings table (lines 95–128, finding 5 row at 110), matrix alt text (130), finding 4 (209), finding 5 (219–235), N24 (483), unreachable-answers alt text (772), N21 (787–828), N26 (833–845), N11 (1027–1068), N20 (1179–1205), plus references at 1385, 1404, 1511, 1591, 1627.
  - **Diagrams ownership:** `scripts/diagrams.py` (lines 1–25) draws only `docs/decisions/0020/` and `docs/explanation/tick-order/`. Both `double/diagrams/unreachable-answers.svg` (lines 3 and 48 name `LeaseFenced`) and `double/diagrams/findings-notes.svg` (lines 3, 131, 264 mark Finding 5 `(ruled)` and name `T52` — added to `Files touched` at Stop 1) are hand-edited SVGs (confirmed by T46, T50, T51, and T55 hand-backs).
- **Handbook:**
  - `docs/reference/http-api.md`: lines 162–175 (`"the order of the rules' requires"`), line 214 (`"rejects"`), Errors table lines 294–311 (line 301 `"rejects"`).
  - `docs/explanation/architecture.md`: line 245 (`"in the order of the rules' requires"`).
  - `docs/reference/api.md`: no false sentence found.
  - `docs/reference/testing.md`: 110 scenarios (`S001`–`S112`, S009–S010 gaps; next free id `S113`), 18 `wire` scenarios (line 199); guarantee tag convention already stated at line 153. Refusal-wording rows to review: S017, S025, S042, S049, S052, S057, S068, S069, S070, S082, S083, S085 (plus S046, S075 in the double).
  - `docs/how-to/work-with-the-specs.md:56-61`: records the Quint property, witness, mutant, shard, and run counts (`44 properties, 11 witnesses, 28 mutants, 62 runs, 1 receipt` local; `83 runs, 24 receipts` in CI) — added to `Files touched` at Stop 1.
- **Quint model (`quint/`) and replays (superseding "What exists today" lines 362–389):**
  - `quint/pachinko.qnt` (1790 lines): 11 rules, 44 properties (excluding `Canary`), 11 witnesses (plus `staleReleaseRefused`), 28 mutants under `quint/mutants/` (2 touching `unanswered` or `NoAnswer`: `qm04-equal-rank-publish-replaces-payload.patch` and `qm05-empty-batch-not-answered.patch`; `t48-supersede-accepts-out-of-range-rank.patch` targets `PublishRefusals_RankOutOfRange`). `Answer` has 6 variants (`NoAnswer`, `Published`, `Batch`, `NoPocketAvailable`, `NothingClaimed`, `Released`). Joining steps are gone (T45); `ranks` includes both signed 64-bit endpoints and both out-of-range neighbours (T48). Only `release` (`ReleaseRequeuesPocket`) is modelled among lease actions; `Batch.lease`, `Released.lease`, and `StepRelease.lease` still use list indices.
  - `quint/verify.txt`: `pachinko_walk max-steps=5`, `pachinko_walk pass-shards=22`. `Justfile` lists `check-quint`, `verify-quint`, `verify-quint-part`, `verify-quint-join`, and no `quint-traces`.
  - Neither `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, nor `double/tests/test_replay.py` exists (`crates/libpachinko/tests/queue/walk/` holds `model.rs` alone).

#### Before-counts of `rule-failure` tags of the seven lease rules (at `f965553`)

49 occurrences across 48 lines in 5 files, covering all 30 planned ids:

```text
2 rule-failure.AckMarksRecord.1          (settle.rs:98 S042, lease.rs:309 S068)
2 rule-failure.AckMarksRecord.2          (settle.rs:99 S042, lease.rs:335 S070)
1 rule-failure.AckMarksRecord.3          (settle.rs:100 S042)
1 rule-failure.AckMarksRecord.4          (settle.rs:101 S042)
3 rule-failure.AckMarksRecord.5          (settle.rs:397 S084, settle.rs:448 S085, http.rs:561)
1 rule-failure.AckRepeats.1              (settle.rs:102 S042 only — never-issued case only)
1 rule-failure.AckRepeats.2              (settle.rs:103 S042)
1 rule-failure.AckRepeats.3              (settle.rs:104 S042)
1 rule-failure.AckRepeats.4              (settle.rs:105 S042)
3 rule-failure.AckRepeats.5              (settle.rs:47 S040, settle.rs:449 S085, http.rs:562)
1 rule-failure.NackMarksRecord.1         (settle.rs:347 S049 only — never-issued case only)
2 rule-failure.NackMarksRecord.2         (settle.rs:348 S049, lease.rs:336 S070)
1 rule-failure.NackMarksRecord.3         (settle.rs:349 S049)
1 rule-failure.NackMarksRecord.4         (settle.rs:350 S049)
3 rule-failure.NackMarksRecord.5         (settle.rs:398 S084, settle.rs:450 S085, http.rs:563)
1 rule-failure.NackRepeats.1             (settle.rs:351 S049 only — never-issued case only)
1 rule-failure.NackRepeats.2             (settle.rs:352 S049)
1 rule-failure.NackRepeats.3             (settle.rs:353 S049)
1 rule-failure.NackRepeats.4             (settle.rs:354 S049)
3 rule-failure.NackRepeats.5             (settle.rs:301 S047, settle.rs:451 S085, http.rs:564)
1 rule-failure.ReleaseIdlesEmptyPocket.1 (lease.rs:296 S057)
1 rule-failure.ReleaseIdlesEmptyPocket.2 (lease.rs:339 S070)
2 rule-failure.ReleaseIdlesEmptyPocket.3 (invariants.rs:12 header, invariants.rs:484)
3 rule-failure.ReleaseIdlesEmptyPocket.4 (lease.rs:192, lease.rs:231, lease.rs:636)
2 rule-failure.ReleaseRequeuesPocket.1   (lease.rs:295 S057, lease.rs:311 S068)
1 rule-failure.ReleaseRequeuesPocket.2   (lease.rs:338 S070)
2 rule-failure.ReleaseRequeuesPocket.3   (invariants.rs:12 header, invariants.rs:483)
2 rule-failure.ReleaseRequeuesPocket.4   (lease.rs:256, lease.rs:601)
3 rule-failure.Renew.1                   (lease.rs:175 S052, lease.rs:310 S068, expiry.rs:734 S069)
1 rule-failure.Renew.2                   (lease.rs:337 S070)
```

#### Plan (updated after Stop 1 answers and Review T52-1)

- **Steps 3 and 4 (`docs/specs/pachinko.allium`, committed alone before model/code):**
  - Change the seven lease rules (`AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`) to carry `lease_id`, add `let lease = Lease{id: lease_id}` followed directly by `requires: exists lease` before any clause reading `lease`, and keep `lease: lease` in `Renewed`, `Marked`, and `Released` per T51 Q8.
  - Move `Ack(party.id, lease_id, record_key)`, `Nack(party.id, lease_id, record_key)`, `Renew(party.id, lease_id)`, and `Release(party.id, lease_id)` outside `for lease in leases:` in `surface Consuming`.
  - Add `@guarantee LeaseActionRefusals` to `Consuming` with T51 Q9's closing sentence (`"...tells the caller its name and the arguments that identify what it refused, and nothing else of a lease."`).
  - Add the `EqualRank` sentence after `RankOutOfRange` inside T48's existing `@guarantee PublishRefusals` on `Publishing` (no second guarantee, no second closing sentence).
  - Re-read Vocabulary `Lease` (60–62), `entity Lease` comment (317–326), `ActionsNameTheirLease` (1541–1545), Publish comment (459–481), `PublishNewKey` comment (517), Ack and nack comment (801–812), `MarksStandHoweverLeaseEnds` (1585–1591), and Open Questions comment (1678).
  - Push for manager's `just check-specs`, `just analyse-specs`, and `just plan-spec pachinko` ("after" list, expected 262 obligations: 30 -> 37 `rule-failure` ids for the seven lease rules).
- **Step 5 (`quint/pachinko.qnt`, `quint/mutants/*.patch`, `docs/decisions/0022-quint-model-of-the-queue.md`, `docs/how-to/work-with-the-specs.md`, then Review T52-2):**
  - Move `StepRelease.lease`, `Batch.lease`, and `Released.lease` from list indices to `Lease.id`, add id lookup (`requires: exists lease`) to `guard_ReleaseRequeuesPocket`, choose `lease_id` in `step` from granted ids plus one never granted (argued safe against `prev.leases` membership per T52-1 B06), update `effect_*`, `chained`, `ExclusivePocket`, `HeldSetStableUntilLeaseEnds`, `ActionsNameTheirLease_release`, and `staleReleaseRefused`.
  - Apply Stop 1 Q1 = A, Q1a = `NoAnswer`, Q1b = `QM10` and `QM12`: add the four refusal variants to `Answer` (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`, each with its identifying arguments); keep one unanswered branch per action and compute `answer'` from pure defs `publishRefusal` and `releaseRefusal` (returning a refusal variant or `NoAnswer`); reword `UnansweredStepChangesNothing` to allow `NoAnswer` or one of the four refusals when `fired == Set()`; state `PublishRefusals_RankOutOfRange` and three appended new properties (`EqualRank`, `LeaseNotActive`, `LeaseNotYours`, appended at the end of the property list to preserve existing shard positions) both ways from `prev` and `last` without reading any `guard_` definition or `publishRefusal`/`releaseRefusal` (T52-1 C04/B04); re-cut broken mutant patches and add answer-only mutants for each new property (including ended-foreign-lease order) and for `PublishRefusals_RankOutOfRange`; record Q1b (`QM10` skips `RankOutOfRange`, both need fixtures reaching each refusal) in `docs/decisions/0022-quint-model-of-the-queue.md` without editing QM tickets, and update counts in `docs/how-to/work-with-the-specs.md`. Push for manager's `just check-quint`, `just verify-quint`, and Review T52-2.
- **Step 6 (obligation tags, one commit):**
  - Shift all 49 occurrences (48 lines across `settle.rs`, `lease.rs`, `expiry.rs`, `invariants.rs`, `http.rs`) up by 1 in one pass (highest number first) so `.1..N` becomes `.2..(N+1)`.
  - Audit every moved `.2`: keep `AckMarksRecord.2` on S068 (drop from S042 if S042 only sends never-issued, or keep ended-lease cases); for `AckRepeats.2`, `NackMarksRecord.2`, and `NackRepeats.2` (currently only on S042/S049, which send never-issued only), add ended-lease cases (or tag ended-lease tests) so every `.2` rests on an ended lease and every new `.1` rests on an id never issued.
- **Step 7 (red-first double tests, library/wire tests + deliberate breaks, one commit per red/green sequence):**
  - Double tests (red first against unchanged double): split every `LeaseFenced` assertion into `LeaseNotActive` (ended or never-issued) vs `LeaseNotYours` (other consumer's active lease) across `test_settle.py`, `test_ack_nack.py`, `test_expiry.py`, `test_interface.py`, and `test_pull.py` (S095); rename `EqualRankRefused` -> `EqualRank` in `test_publish.py`, `test_expiry.py`, `test_deferral.py`, `test_interface.py`; update `S085` in `test_ack_nack.py` to assert no `mark` attribute on `MarkConflict` and check the message names no mark; add `S113` covering all four actions (including `release` and unheld-key `ack`/`nack`, by a consumer holding its own lease, asserting equal snapshot) without duplicating `S097`/`S100` (T52-1 C09); bump `SCENARIO_COUNT` to 111; keep existing `S098` equal-rank `clock.reads` assertions in `test_publish.py`.
  - Rust library and HTTP tests: add `S113` covering a consumer holding an active lease of its own sending a well-formed id never issued across all four actions (with held and unheld keys for ack/nack, asserting `LeaseNotActive` + equal snapshot in the library and 409 `lease_not_active` + equal lease view replies over HTTP, per T52-1 C08/C09 without duplicating `S097`/`S100`); tag the seven `.1` ids and place `// obligation: guarantee.PublishRefusals` and `// obligation: guarantee.LeaseActionRefusals` on `S017`, `S070`, `S085`, order tests, and `S113` (T52-1 C08); prove each new Rust test bites via deliberate temporary break.
- **Step 8 (code, one commit):**
  - Rust doc comments only (`error.rs`, `lib.rs`, `queue/renew.rs`, `queue/leases.rs`, `queue/settle.rs`, `queue/publish.rs`, `tests/queue/walk/model.rs`, `crates/pachinko/src/http/leases.rs`). Zero behaviour/variant/field/message changes; `crates/pachinko/src/http.rs` and `loadgen/` untouched.
  - Double code (`refusals.py`, `exceptions.py`, `settle.py`, `publish.py`, `rules.py`): split `LeaseFenced` into `LeaseNotActive` and `LeaseNotYours`, rename `EqualRankRefused` -> `EqualRank`, drop `mark` from `MarkConflict` fields and message, keep `_lease` lookup among all leases without letting anything distinguish ended from never-issued, update transcribed `when:`/`let`/`requires` comments to by-id lookup.
- **Step 9 (notes, diagrams, handbook, changelog, one commit):**
  - `double/SPEC-NOTES.md` (finding 5 ruled and landed, N11, N20, N21 + flowchart, N24, N26, rulings table, alt text), `double/README.md` (exported names, `111 scenarios`), `double/diagrams/unreachable-answers.svg` (hand-edited, replace `LeaseFenced`), `double/diagrams/findings-notes.svg` (hand-edited, mark finding 5 answered and drop `T52` from footer).
  - `docs/reference/http-api.md`, `docs/explanation/architecture.md`, `docs/reference/testing.md` (refusal wording rows, row `S113` with `111` total / `19` wire counts), both Unreleased sections of `CHANGELOG.md`.
- **Step 10 (close):**
  - Per builder instructions: leave `status: todo`, leave `tickets/README.md` untouched, do not merge; complete hand-back, push, and say `READY FOR REVIEW T52-3` so the manager merges `origin/quint-spec`, re-gates, reviews, and closes.

### Adversarial review T52-1 and the maintainer's answers (step 2)

#### The maintainer's answers at Stop 1 (2026-12-12)

Put by the manager through the question dialog, after T52-1 and an alignment read by
`gemini-4-neon-high` (Antigravity, file reads only). The question text replaced the
builder's draft below, which is kept as history; where the two differ, this section holds.

- **Q1, how the Quint model carries a refusal's name.** Options: "A: the model names it
  (Recommended)", "B: each replay derives it", "C: nothing carries it yet". **Answer: "A: the
  model names it (Recommended)".** Shown with it: `Answer` gains one variant per refusal in
  reach (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`), carrying the
  arguments that identify it; Apalache checks each name and that "not active" comes before
  "not yours"; three properties and three or four mutants are added; the ticket stops and
  asks if a CI job would reach 20 minutes.
- **Q1a, a step no rule answers that is not a refusal.** Options: "NoAnswer, as today
  (Recommended)", "A NotYetModelled variant". **Answer: "NoAnswer, as today
  (Recommended)".** Shown with it: each name's property is stated both ways ("this name
  exactly when..."), so a deferral step given a refusal's name fails the check.
- **Q1b, who compares the name in the replays.** Options: "QM10 and QM12 (Recommended)",
  "A new ticket, T72". **Answer: "QM10 and QM12 (Recommended)".** Shown with it: each
  compares names when it is built; the Rust library's rank is a signed 64-bit integer, so
  QM10 skips `RankOutOfRange`, which the HTTP tests hold; T52 records this and the need for
  a fixture that reaches each refusal in decision 0022 and here, and does not edit the QM
  tickets (`.scratch/quint-model/README.md:757`: "A T ticket that lands between two QM
  tickets changes the model and not the text of the QM tickets still to run").
- **Q2 and Q3, the catalog row and the files outside Files touched.** Options: "Row S113 and
  all files (Recommended)", "All files, no new row", "Row S113, test_pull.py only".
  **Answer: "Row S113 and all files (Recommended)".** The row: "A lease action naming an id
  never issued is refused as not active and changes nothing" (`edge`, `wire`,
  `decision:0025`). The files added to Files touched: `double/tests/test_pull.py`,
  `double/diagrams/findings-notes.svg` and `docs/how-to/work-with-the-specs.md` (the counts
  it prints). `.github/workflows/ci.yml` is not among them: a re-shard is a new stop.

#### T52-1 (the Stop 1 draft, at `f63f89f`)

- Harness: Codex, `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only`,
  as the delta at the head of Steps says; both lenses exited `0` with no usage limit. Triage
  by the manager, who wrote neither the draft nor the reviews. Verdicts:
  `ai_tmp/review/T52-1/verdicts.md` (not committed). Every finding is valid.
- `C01`, `B02` (high): the draft recommended B on CI cost and left out that the Quint series
  expects named refusals in the model. Applied: the recommendation became A, with the series'
  words quoted.
- `C02` = `B01` (high): the Rust library cannot be sent an out-of-range rank. Applied in Q1b.
- `B07` (high), `C03`: no option gave the replays an owner who could do the work. Applied:
  Q1b was asked whatever the option, and QM06 is no longer offered.
- `C04`, `B04`: properties must be read through no `guard_` definition, and a mutant must
  change the answer alone. For step 5. `B04`'s other way, folding the names into existing
  properties, is not taken: the option as this ticket states it has one property per name.
- `C05` = `B05`: the CI cost was argued and not measured. Applied: timed on a scratch draft,
  recorded under step 5.
- `C06` = `B03`: no planned fixture is sure to reach a refusal. Applied in Q1b.
- `C07`, `B09`: Q1a is limited to the model, and the two-way properties pin the deferral gap.
- `C08`: the guarantee tags belong on S017, S070, S085 and the order tests too, not only on
  the new tests; the whole snapshot is compared in the library and the double, while the wire
  asserts replies. For step 7.
- `C09` = `B10`: S097 and S100 already send ids never issued; extend and do not repeat them.
  For step 7.
- `B06`: "never granted" is membership in `prev.leases`, and the value chosen must be argued
  safe. For step 5.
- `B08`: the scope question now names the how-to page.
- `C10`, `C11`: citations, and "What exists today" facts now superseded by the step 1 notes.
  For the builder to correct in those notes.

One round: the question text was rewritten after the review and read by Neon, which agreed
on every recommendation but the editing of the QM tickets, dropped for that reason.

#### Stop 1 draft (at `f965553`, pending Review T52-1 before relay to maintainer)

##### Question 1: How the Quint model (`quint/pachinko.qnt`) carries a refusal's name

Decision 0025 consequence 7 leaves to this ticket how `quint/pachinko.qnt` carries a refusal's name. Under every option below, step 5 moves `Batch.lease`, `Released.lease`, and `StepRelease.lease` from list indices to `Lease.id` (with `requires: exists lease` lookup in `guard_ReleaseRequeuesPocket`, `step` choosing among granted ids plus one never granted, and `ActionsNameTheirLease_release` and `staleReleaseRefused` updated to match).

Evidence from `f965553`:

- **Modelled lease actions and `Answer`:** The model has 11 rules (`quint/pachinko.qnt:121-132`) and one lease action, `release` (`ReleaseRequeuesPocket`, lines 613–643; no `ack`, `nack`, `renew`, or `ReleaseIdlesEmptyPocket`, all listed under "Not yet modelled" for `QM06`, lines 28–32). `Answer` (lines 156–162) has 6 variants: `NoAnswer`, `Published`, `Batch`, `NoPocketAvailable`, `NothingClaimed`, `Released`. `action unanswered` (lines 281–285) leaves `state` unchanged, sets `fired' = Set()`, and sets `answer' = NoAnswer`. `UnansweredStepChangesNothing` (lines 1347–1348) requires `fired == Set() implies and { state == prev, answer == NoAnswer }`.
- **Steps ending in `unanswered`, and which are not this contract's refusals:**
  - `publish` (`else unanswered`, line 427):
    - `not(valid_rank(rank))` -> contract refusal `RankOutOfRange`. **In reach:** T48 set `pachinko_walk`'s `ranks` (line 1785) to `{-9223372036854775809, -9223372036854775808, 0, 1, 9223372036854775807, 9223372036854775808}` and added `PublishRefusals_RankOutOfRange` (line 1394: `not(valid_rank(taken.rank)) implies fired == Set()`, answering `NoAnswer`).
    - `valid_rank(rank)` with an existing record at `rank == record.rank` -> contract refusal `EqualRank`. **In reach.**
    - `awaitsDeferBehindHeldVersion` (line 1404: `valid_rank(rank)`, existing held record with `NothingDeferred`, `rank > record.rank`) -> **not a refusal of this contract.** In the Allium this succeeds via `DeferBehindHeldVersion` and answers `Published(..., PublishOutcome.superseded)`. Listed under "Not yet modelled" (`quint/pachinko.qnt:33`, `QM07`).
  - `pull` (`else unanswered`, line 607): **unreachable in every valid state**, proved by `ConsumerIdAcceptedOnFirstUse` / `everyIdAnsweredByOneRule` (lines 1537–1545). Reaching it requires an invalid or mutated state failing a restating `requires` (`pocket.status == PocketLeased`, `pocket.status == PocketQueued`, or `new_lease_id(s.last_lease_id) > s.last_lease_id`), which is **not a refusal of this contract** (`Pull` has no named refusal in decision 0025).
  - `release` (`else unanswered`, line 643):
    - No active lease has the id (never issued, or `status != LeaseActive`) -> contract refusal `LeaseNotActive`. **In reach.**
    - An active lease has the id and `lease.consumer != consumer` -> contract refusal `LeaseNotYours`. **In reach.**
    - Failing `pocket.status == PocketLeased` (restates `UnleasedHasNoActiveLease`, `ReleaseRefused`) or `pocket_records > ending_records` (`ending_records` is `Set()` and no pocket is leased empty; `ReleaseIdlesEmptyPocket` waits for `QM06`, line 30) -> unreachable in valid states and **not a refusal of this contract**.
  - Joining steps (`publisherJoins`, `consumerJoins`) and unjoined callers are gone (T45, decision 0027) and no longer exist in the model.
- **Refusal conditions in reach (4 of 7) and whether they overlap:**
  - In reach: `RankOutOfRange`, `EqualRank` (on `StepPublish`); `LeaseNotActive`, `LeaseNotYours` (on `StepRelease`). Out of reach: `RecordNotHeld` and `MarkConflict` (wait for `ack`/`nack` in `QM06`); `ConfigRefused` (start rule, `T47`, not modelled).
  - As defined in decision 0025, the four conditions in reach **do not overlap** in any reachable state: on `StepPublish`, `RecordRankInRange` guarantees `valid_rank(record.rank)` for every stored record, so `not(valid_rank(rank))` and `rank == record.rank` are mutually exclusive (and neither overlaps `awaitsDeferBehindHeldVersion`, where `rank > record.rank`). On `StepRelease`, `LeaseNotActive` ("no active lease has the id") and `LeaseNotYours` ("an active lease has the id and it is another consumer's") are mutually exclusive because `LeaseNotYours` requires an active lease.
  - **Order nuance on this tree:** Because `quint/pachinko.qnt` retains ended leases in `state.leases`, a 4-step trace inside `max-steps=5` (`publish`, `pull c0`, `release c0`, `release c1` on that ended lease) reaches an ended foreign lease where both `status != LeaseActive` and `consumer != c1` hold; checking active status before ownership yields `LeaseNotActive` rather than `LeaseNotYours`. The cross-family check order (`LeaseNotActive`/`LeaseNotYours` before `RecordNotHeld` before `MarkConflict`) still waits for `QM06`.
- **Properties, witnesses, mutants, and CI budget:**
  - **44 properties** (19 invariants, 11 `effect_*`, 14 label/guarantee properties including `PublishRefusals_RankOutOfRange`; `Canary` is excluded from the count), **11 witnesses** (plus `staleReleaseRefused`, not a property), **28 mutants** under `quint/mutants/`.
  - **Mutants touching `unanswered` or `NoAnswer` (2 of 28):**
    - `quint/mutants/qm04-equal-rank-publish-replaces-payload.patch` (targets `UnansweredStepChangesNothing`; contains `answer' = NoAnswer` and `} else unanswered`).
    - `quint/mutants/qm05-empty-batch-not-answered.patch` (targets `effect_PullWithinLease`; contains `answer' = if (batch.length() == 0) NoAnswer else Batch({`).
    - (`quint/mutants/t48-supersede-accepts-out-of-range-rank.patch` targets `PublishRefusals_RankOutOfRange`.)
  - **Bound and sharding (`quint/verify.txt`, `.github/workflows/ci.yml`):** `pachinko_walk max-steps=5`, `pachinko_walk pass-shards=22` (24 CI legs: 22 pass shards of 2 properties each cut by `((j - 1) mod 22) + 1`, plus `witnesses` and `mutants-1of1`). In T48's CI run `48918015677` at `b6a2a25`, the slowest pass legs were `pass-22of22` (727 s, 12.1 min), `pass-17of22` (712 s, 11.9 min), and `pass-3of22` (686 s, 11.4 min); `mutants-1of1` (all 28 mutants in one leg; `QM17` mutant-sharding is deferred) was the slowest leg overall at 766 s (12.8 min), against decision 0022's 20-minute ceiling.
- **Replays and `.scratch/quint-model/`:**
  - Neither replay nor `quint/traces/` exists on `f965553` (`quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `double/tests/test_replay.py`, and `just quint-traces` are absent).
  - Where `.scratch/quint-model/` currently assigns refusal-name mapping:
    - `.scratch/quint-model/QM06-ack-nack-renew-lease-end.md` (lines 69–70, 246–248, 285–286, 376–377): `todo`; adds `ack`, `nack`, `renew`, `ReleaseIdlesEmptyPocket`, assumes no named refusal in `answer` (`NoAnswer` + `UnansweredStepChangesNothing`), and assigns `answer` and named refusals to T43's follow-up tickets.
    - `.scratch/quint-model/QM10-rust-replay.md` (lines 109–110, 360–361, 418, 470–471, 1084): `todo`; creates `quint/traces/` and `crates/libpachinko/tests/queue/walk/replay.rs`; its "not compared" table has `| A refusal's name | not compared | the tickets T43 creates |` (line 418).
    - `.scratch/quint-model/QM12-double-replay.md` (lines 223–224, 381–382): `todo`; creates `double/tests/test_replay.py`; states refusal class is not compared because "the model has no named refusal until T43's tickets land" (lines 223–224) and under Non-goals says "T43's tickets add named refusals to the model, and the comparison with them" (lines 381–382).

Options and costs against `f965553`:

- **Option A: `Answer` gains a variant per refusal in reach (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`).**
  - *Model:* `Answer` grows from 6 to 10 variants (or 7 with a nested refusal sum type). `publish` and `release` split `else unanswered` into refusal branches (still `state' = state`, `fired' = Set()`) plus a fallback for non-refusal unanswered steps (needs Q1a).
  - *Properties:* `UnansweredStepChangesNothing` is reworded (cannot assert `answer == NoAnswer` for every `fired == Set()`). T48's `PublishRefusals_RankOutOfRange` is changed to assert the `RankOutOfRange` answer variant (departing from T48's `fired == Set()` + `NoAnswer` pattern), and 3 new properties are added for `EqualRank`, `LeaseNotActive`, and `LeaseNotYours` (44 -> 47 properties).
  - *Mutants:* `qm04-equal-rank-publish-replaces-payload.patch` is re-cut; `qm05-empty-batch-not-answered.patch` is re-read; 3 new mutants are added for the 3 new properties (plus a 4th if `t48-supersede-accepts-out-of-range-rank.patch` alone does not test `PublishRefusals_RankOutOfRange`'s answer variant) -> 31–32 mutants in `mutants-1of1`.
  - *Sharding and scope risk:* Adding 3 properties puts 3 shards at 3 properties (and if inserted in source order shifts `((j - 1) mod 22) + 1` assignments of expensive properties like `HeldSetStableUntilLeaseEnds`, 298 s local / 727 s CI leg), while widening `Answer` and action branches adds SMT work across every shard and mutant, and 3–4 more mutants add directly to `mutants-1of1` (already the slowest CI leg at 12.8 min, with `QM17` deferred). Even without re-sharding, `docs/how-to/work-with-the-specs.md:58` (outside `Files touched`) records the property/mutant/run counts. If any leg threatens decision 0022's 20-minute ceiling, Option A forces a re-shard that moves `quint/verify.txt`, `.github/workflows/ci.yml` (the `quint-part` matrix — **outside `Files touched`**, and currently edited by `T56` and `T36`), `docs/reference/configuration.md`, `docs/reference/quality-gates.md`, `docs/how-to/work-with-the-specs.md`, and `docs/decisions/0022-quint-model-of-the-queue.md`. `QM06` must also extend `Answer`, properties, and mutants for `RecordNotHeld` and `MarkConflict` later.
  - *Replays:* Future fixtures carry the refusal name directly; `QM10` and `QM12` compare it without writing their own guard-order transcriptions, and Apalache verifies all 4 in-reach refusal names (including ended foreign lease -> `LeaseNotActive`).
- **Option B (Recommended): `Answer` stays as it is; each replay checks the refusal's name by its own guard-order transcription.**
  - *Model, properties, mutants:* Unchanged except for step 5's unconditional move to `Lease.id` (and re-cutting patches whose context touches `Batch`/`Release`/`leases`). `Answer` stays at 6 variants, `unanswered` and `UnansweredStepChangesNothing` stay unchanged, and the model stays consistent with T48's `PublishRefusals_RankOutOfRange` (`fired == Set()`, `NoAnswer`). Stays at 44 properties and 28 mutants: no re-shard, no `.github/workflows/ci.yml` conflict with `T56` or `T36`, no added load on `mutants-1of1`, and no out-of-scope edits to `work-with-the-specs.md`, `configuration.md`, or `quality-gates.md`.
  - *Replays:* Neither replay exists yet (`QM10` and `QM12` are `todo`). Under Q1b below, `QM10` (Rust replay) and `QM12` (double replay) each derive the expected refusal name from `prev` and `last` using the guarantee's check order (as `crates/libpachinko/tests/queue/walk/model.rs:435-480` already does for the proptest walk) and compare it with the Rust variant / double exception class.
  - *Cost:* Apalache checks no refusal name (and does not check the 4-step ended-foreign-lease check order in the model); the refusal check order is transcribed once in Rust (`QM10`) and once in Python (`QM12`).
- **Option C: Nothing carries the refusal's name yet.**
  - *Model, properties, mutants:* Identical to Option B on `f965553` (44 properties, 28 mutants, no re-shard, no `.github/workflows/ci.yml` edit).
  - *Replays:* When `QM10` and `QM12` land, the row `A refusal's name | not compared` stays in each replay's "not compared" table, naming the ticket chosen in Q1b (for example `QM06` once `ack`/`nack`/`renew` bring all six runtime refusals and lease-before-record order into reach, or a new follow-up ticket `T72`).
  - *Cost:* Refusal names are not compared by replay until that later ticket lands (held in the meantime by library, wire, double, and proptest walk tests). Leaves open whether the later ticket adopts Option A (after `T56`/`T67`/`QM17` address CI/mutant sharding) or Option B.

Sub-questions beside Question 1:

- **Q1a (answer only if Option A is chosen):** What does a step hand back that no rule answers and that is not a refusal of this contract — specifically `awaitsDeferBehindHeldVersion` (`DeferBehindHeldVersion`, not yet modelled, `QM07`) and the unreachable restatement fallbacks of `pull` and `release`?
  - `NoAnswer` as today (Recommended if Option A): keeps `NoAnswer` for every unanswered non-refusal step, and `UnansweredStepChangesNothing` allows `NoAnswer` or a refusal variant while forbidding any success answer.
  - Another named variant the maintainer specifies.
- **Q1b (answer if Option B or Option C is chosen, since neither replay exists yet):** Which ticket maps a refusal's name in each replay?
  - Under Option B: `QM10` (for `crates/libpachinko/tests/queue/walk/replay.rs`) and `QM12` (for `double/tests/test_replay.py`) directly when each lands (Recommended with Option B; neither has started, so there is no migration cost and no deferred gap once replays exist); or a dedicated follow-up ticket `T72`.
  - Under Option C: `QM06` (revisit when `ack`/`nack`/`renew` bring `RecordNotHeld`, `MarkConflict`, and lease-before-record order into reach), or a new follow-up ticket `T72` after `QM06`/`QM10`/`QM12`.

Recommendation for Question 1: **Option B, with Q1b answered `QM10` (Rust replay) and `QM12` (double replay).** Evidence in this tree: (1) T48 just merged `PublishRefusals_RankOutOfRange` (`quint/pachinko.qnt:1394`) using `fired == Set()` and `NoAnswer` without adding an `Answer` variant; (2) `pachinko_walk` is already at 22 pass shards (2 properties per shard, slowest pass leg 12.1 min) and 28 mutants in one `mutants-1of1` leg (12.8 min, `QM17` deferred), before `QM06`–`QM09` add `ack`, `nack`, `renew`, deferral, expiry, and the clock; (3) Option A risks forcing a re-shard into `.github/workflows/ci.yml` (outside `Files touched`, edited by `T56` and `T36`); (4) neither replay exists yet, and `crates/libpachinko/tests/queue/walk/model.rs:435-480` already shows that deriving refusal names from `prev` and the step's arguments is short and exact. (If the maintainer prefers Apalache itself to verify refusal names once `QM06` and `T56`/`T67`/`QM17` land, Option C naming `QM06` or `T72` keeps the same zero-overhead cost on this tree.)

##### Question 2: Whether an id never issued gets a catalog row of its own

Evidence from `f965553`:

- `docs/reference/testing.md` holds 110 scenarios (`S001`–`S112`, with `S009`–`S010` left as a gap by T45; `S110`–`S111` taken by T46; `S112` taken by T48). The next free scenario id is `S113`. `double/tests/test_coverage.py:63` asserts `SCENARIO_COUNT = 110`, and `double/README.md:24` states `110 scenarios`.
- Today, `S042` (`settle.rs:97-143`, `test_ack_nack.py:85-111`) and `S049` (`settle.rs:346-379`, `test_ack_nack.py:115-136`) send a never-issued id for `ack` and `nack` on a held key only (not an unheld key); `S100` (`lease.rs:883-896`, `test_settle.py:256`) sends a never-issued id to test `latest` invariance (all four actions on `"held"` in Rust; `renew` only in the double); `S097` (`identity.rs:180-207`, `http.rs:827-850`, `test_settle.py:215-233`) sends a never-issued id for a consumer holding no lease; `http.rs:1032-1040` (`malformed_lease_ids`, T50 wire row 8) sends `non_v7` on an empty queue; and `double/tests/test_settle.py:93` tests renew only (untagged), with no double test for release. No catalog row describes a lease id never issued, and no wire test sends one from a consumer holding a lease of its own.

Options and costs:

- **Option 2A (Recommended): Add catalog row `S113`** (`edge, wire, decision:0025`, title: `"A lease action naming an id never issued is refused as not active and changes nothing"`).
  - *Cost:* Adds one row to `docs/reference/testing.md` (110 -> 111 scenarios, 18 -> 19 `wire` scenarios), bumps `SCENARIO_COUNT` in `double/tests/test_coverage.py` from 110 to 111 and `double/README.md:24` from 110 to 111, and adds one tagged test per suite (`crates/libpachinko/tests/queue/lease.rs`, `crates/pachinko/tests/http.rs`, and `double/tests/test_settle.py`, replacing/expanding the untagged renew test) covering all four actions (with both held-key and unheld-key ack/nack cases) by a consumer holding a lease of its own. Gives decision 0025's missing-id lookup requirement and the seven new `.1` obligation tags one clear catalog owner across all three suites.
- **Option 2B: Fold the cases into existing rows (`S042`, `S049`, `S052`, `S057`) without a new row.**
  - *Cost:* Keeps `docs/reference/testing.md` and `SCENARIO_COUNT` at 110. Splits the never-issued cases across four rows whose titles describe rejected acks/nacks and ended leases (`S052`, `S057`), and either promotes one or more of those rows to `wire` or leaves the new HTTP driver uncataloged.

Recommendation for Question 2: **Option 2A (`S113`, `edge, wire, decision:0025`).** It maps one-to-one onto decision 0025's open-point-6 requirement ("tests that a missing id is refused and is not an error") across library, double, and HTTP without overloading ended-lease rows (`S052`, `S057`).

##### Question 3: Scope — two files outside `Files touched`

Evidence from `f965553`:

1. **`double/tests/test_pull.py` (lines 42 and 149):** T45's `S095` (`test_two_callers_with_one_id_share_one_lease`) imports `LeaseFenced` at line 42 and asserts `refused(self, queue, LeaseFenced, lambda: queue.renew("shared", first.lease))` after releasing `first.lease` at line 149. Once step 8 removes `LeaseFenced`, `just python-double` fails with `ImportError` unless those two lines move to `LeaseNotActive`.
2. **`double/diagrams/findings-notes.svg` (lines 3, 131, and 264):** Hand-edited SVG (not generated by `scripts/diagrams.py`; updated by hand in T46, T50, T51, and T55 when closing their findings). Line 3 (`<desc>`) says `Finding 5 (ruled): N11, N12, N20, N21.`, line 131 lacks the `class="box ok"` badge on row `5.`, and line 264 says `the rest go to tickets T44, T47 and T52`. When step 9 marks finding 5 answered/landed in `double/SPEC-NOTES.md` (including its alt text at line 130), leaving `findings-notes.svg` unedited leaves the diagram disagreeing with `SPEC-NOTES.md` and still naming `T52` as open.

**Note:** If Question 1 chooses Option A, `docs/how-to/work-with-the-specs.md` — and `.github/workflows/ci.yml`, `docs/reference/configuration.md`, and `docs/reference/quality-gates.md` if re-sharded — are also outside `Files touched` and would need scope authorization alongside Option A.

Options and costs:

- **Option 3A (Recommended): Add both `double/tests/test_pull.py` and `double/diagrams/findings-notes.svg` to `Files touched`.** Lets `just python-double` pass with `LeaseFenced` removed and keeps `findings-notes.svg` in sync with `double/SPEC-NOTES.md` (matching T46, T50, T51, and T55).
- **Option 3B: Add `double/tests/test_pull.py` only; leave `double/diagrams/findings-notes.svg` untouched and hand it back.** Lets `just python-double` pass, but leaves `findings-notes.svg` disagreeing with `double/SPEC-NOTES.md` line 130 until a follow-up updates it.
- **Option 3C: Add neither (stop and replan).** `just python-double` cannot pass once `LeaseFenced` is removed.

Recommendation for Question 3: **Option 3A (add both to `Files touched`).** `double/tests/test_pull.py` is mandatory for `just python-double` to pass, and updating `double/diagrams/findings-notes.svg` beside `double/SPEC-NOTES.md` follows the exact precedent of T46, T50, T51, and T55.

### The specification (steps 3 and 4)

Landed alone at `ffcfce5` in `docs/specs/pachinko.allium`:

- **Step 3 (lookup by id):** All seven lease rules (`AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`) now take `lease_id`, bind `let lease = Lease{id: lease_id}`, and check `requires: exists lease` directly after it before any clause reading `lease`. Per T51 Q8 (`2026-12-10`), `Marked`, `Renewed`, and `Released` keep `lease: lease`. In `surface Consuming`, `Ack(party.id, lease_id, record_key)`, `Nack(party.id, lease_id, record_key)`, `Renew(party.id, lease_id)`, and `Release(party.id, lease_id)` moved outside `for lease in leases:`. Vocabulary `Lease`, `entity Lease` comment, and `ActionsNameTheirLease` were re-read against the lookup.
- **Step 4 (guarantees and comments):** Step 4 took its second case because T48 already merged `@guarantee PublishRefusals` on `Publishing`; inserted only the `EqualRank` sentence directly after `RankOutOfRange` in `PublishRefusals` (keeping the guarantee name `PublishRefusals`, T51 Q9's closing sentence, and no second guarantee). Added `@guarantee LeaseActionRefusals` to `Consuming` naming `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, and `MarkConflict` in that order, closing at `ffcfce5` with T51 Q9's wording adapted for a lease (`"A refusal tells the caller its name and the arguments that identify what it refused, and nothing else of a lease."`; ending updated at T52-3 on `2026-12-12` per `B305` to `"…and nothing else."`). Re-read the Publish comment, the comment above `PublishNewKey`, the Ack and nack comment, `MarksStandHoweverLeaseEnds`, and the Open Questions comment against the guarantees without losing any decision date or closure.
- **Manual reading checks at `ffcfce5`:** No clause reads `lease` above `requires: exists lease` (only `let at = max(now, queue.latest)` precedes the lookup); `record.mark` stays behind `requires: record.status = held` in all four mark rules; paired rule guards (`AckMarksRecord`/`AckRepeats`, `NackMarksRecord`/`NackRepeats`, `ReleaseRequeuesPocket`/`ReleaseIdlesEmptyPocket`) remain disjoint; local `rg` confirmed 7 lookups, 7 adjacent `requires: exists lease`, 0 matches for `(consumer, lease[,)]` or `(party.id, lease[,)]`, 2 guarantees (`PublishRefusals` and `LeaseActionRefusals`), and 0 matches for `carry/carries that lease`.
- **Manager gate output at `ffcfce5`:**
  - `just check-specs`: `exit 0` (`allium check: 1 specifications, no diagnostics and no findings.`).
  - `just analyse-specs`: `exit 0` (`allium analyse: 1 specifications, no diagnostics and no findings.`).
  - `just plan-spec pachinko`: `exit 0`, 262 obligations, `diagnostics: []` (up from 255 before). Against step 0's "before" list, the 7 new ids are `rule-failure.AckMarksRecord.6`, `rule-failure.AckRepeats.6`, `rule-failure.NackMarksRecord.6`, `rule-failure.NackRepeats.6`, `rule-failure.Renew.3`, `rule-failure.ReleaseRequeuesPocket.5`, and `rule-failure.ReleaseIdlesEmptyPocket.5`, with none removed (37 `rule-failure` ids total for the seven lease rules, as every rule gained `requires: exists lease` at `.1` and shifted its existing `requires` up by 1).
  - `just check`: `exit 0` (`All checks passed and the worktree is unchanged.`).

### The Quint model and adversarial review T52-2 (step 5)

- **Recipes and fixtures on this tree:** `Justfile` lists `check-quint`, `verify-quint`, `verify-quint-part`, and `verify-quint-join`, and no `quint-traces`. Neither `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, nor `double/tests/test_replay.py` exists. Neither `check-quint` nor `verify-quint` reads trace fixtures (`check-quint` typechecks `quint/pachinko.qnt`; `verify-quint` verifies properties, witnesses, and mutants against `quint/verify.txt`).
- **"Not yet modelled" header:** Unchanged (`quint/pachinko.qnt` lines 23–41 left untouched; `DeferBehindHeldVersion` still answers `NoAnswer` under Stop 1 Q1a).
- **By-id lease actions and answers (`quint/pachinko.qnt`):**
  - `Batch.lease`, `Released.lease`, `StepRelease.lease`, `LeaseNotActive.lease`, and `LeaseNotYours.lease` now carry `Lease.id` instead of list indices. Added `leaseById` (single-pass order-independent `fold` over `s.leases.indices()`, no `chooseSome`), updated `guard_ReleaseRequeuesPocket`, `action release`, `action pull` (`PullClaimsFrontPocket` and `PullWithinLease`), `effect_PullWithinLease`, `effect_PullClaimsFrontPocket`, `effect_ReleaseRequeuesPocket`, `effect_RequeueUnsettledRecord`, `chained`, `ActionsNameTheirLease_release`, `ExclusivePocket`, `HeldSetStableUntilLeaseEnds` (`heldSetKept`/`heldSetGrowsByPull`), and `staleReleaseRefused`.
  - **Safety of the "never granted" id in `step` (T52-1 B06):** In the model, "never granted" is non-membership in `prev.leases` (`not(prev.leases.indices().exists(l => prev.leases[l].id == lease_id))`), because `leases` retains every lease ever granted. `step` picks `lease_index` from `state.leases.indices().union(Set(state.leases.length()))` and maps it to `state.leases[lease_index].id` when in range and `state.last_lease_id + 1` otherwise. By the verified invariant `LeaseIdsBelowLast` (`forall l in state.leases: l.id <= state.last_lease_id`), `state.last_lease_id + 1` is strictly above every id in `state.leases`, so it is guaranteed not a member of `prev.leases`; no rule or property inspects the numeric value of an ungranted id beyond equality against `leases`, so that one value stands for every id never granted.
- **Named refusals under Stop 1 Q1 (option A), Q1a (`NoAnswer`), and Q1b (`QM10` and `QM12`):**
  - Added the four in-reach refusal variants to `Answer` with their identifying arguments: `RankOutOfRange({ pocket_key, record_key, rank })`, `EqualRank({ pocket_key, record_key, rank })`, `LeaseNotActive({ consumer, lease })`, and `LeaseNotYours({ consumer, lease })`.
  - Kept one unanswered branch per action (`publish` and `release`) and set `answer'` from pure defs `publishRefusal` and `releaseRefusal` (each returning a refusal variant or `NoAnswer`), avoiding extra action transitions in Apalache.
  - Updated `UnansweredStepChangesNothing` so `fired == Set()` implies `state == prev` and `answer` is `NoAnswer` or one of the four refusals (never a success answer).
  - Updated `PublishRefusals_RankOutOfRange` (in place at property #35) and appended three new two-way properties at the end of the property list (#45–#47, preserving the shard positions of all 44 existing properties under `pass-shards=22`): `PublishRefusals_EqualRank` (#45, shard 1), `LeaseActionRefusals_LeaseNotActive` (#46, shard 2), and `LeaseActionRefusals_LeaseNotYours` (#47, shard 3). Each is stated both ways from `prev`, `last`, `fired`, and `answer`, through no `guard_` definition and not through `publishRefusal` or `releaseRefusal`, so a deferral step (`awaitsDeferBehindHeldVersion`) handed a refusal fails the property, and an ended foreign lease handed `LeaseNotYours` fails `LeaseActionRefusals_LeaseNotActive`.
- **Mutants (32 total: 2 re-cut, 4 added; all 32 passed local `verify-quint-model.py files`/`mutants`, header, awk hunk, neutral `git apply --numstat`/`apply`, `cmp`, and delimiter checks):**
  - Re-cut (2):
    - `quint/mutants/qm04-equal-rank-publish-replaces-payload.patch` -> `UnansweredStepChangesNothing`
    - `quint/mutants/qm05-empty-batch-not-answered.patch` -> `effect_PullWithinLease`
  - Added, answer-only (4):
    - `quint/mutants/t52-rank-out-of-range-answers-no-answer.patch` -> `PublishRefusals_RankOutOfRange`
    - `quint/mutants/t52-equal-rank-answers-no-answer.patch` -> `PublishRefusals_EqualRank`
    - `quint/mutants/t52-ended-foreign-lease-answers-not-yours.patch` -> `LeaseActionRefusals_LeaseNotActive` (swaps ownership check before active-status check in `releaseRefusal` to test the ended-foreign-lease order)
    - `quint/mutants/t52-foreign-active-lease-answers-no-answer.patch` -> `LeaseActionRefusals_LeaseNotYours`
- **Decision record and how-to counts:** Recorded the model changes, counts (11 rules, 47 properties, 11 witnesses, 32 mutants; 28 distinct properties targeted, 19 without a mutant), and Stop 1 Q1b (`QM10` and `QM12` compare refusal names, `QM10` skips `RankOutOfRange` since Rust `Rank` is `i64`, both need trace fixtures reaching each refusal, QM tickets left unedited) in `docs/decisions/0022-quint-model-of-the-queue.md`. Updated `docs/how-to/work-with-the-specs.md` counts to `47 properties, 11 witnesses, 32 mutants, 66 runs, 1 receipt` and `87 runs, 24 receipts`. Left `quint/verify.txt` and `.github/workflows/ci.yml` untouched.
- **Manager gate output after T47 merge (`3bb59dd`, merging `origin/quint-spec` at `5d4b9fb`):**
  - T47 landed on `origin/quint-spec` and merged into this branch at `3bb59dd`. Every trigger in `docs/specs/pachinko.allium` now takes `queue` first (`Ack(queue, consumer, lease_id, record_key)` and `Ack(queue, party.id, lease_id, record_key)` on `Consuming`). T47 took catalog ids `S113` and `S114` (`112` scenarios today, `SCENARIO_COUNT = 112`), so this ticket's approved catalog row shifts from `S113` to **`S115`** (`112 -> 113` scenarios, `18 -> 19` `wire`).
  - Equal-load timing correction from manager: the earlier scratch jump (`297 s` to `436 s`) was mostly load from parallel worktrees; under equal load, the base took `368 s` and the lean pure-def form took `406 s`.
  - `just check-specs` at `3bb59dd`: `exit 0` (no diagnostics and no findings).
  - `just analyse-specs` at `3bb59dd`: `exit 0` (no diagnostics and no findings).
  - `just plan-spec pachinko` at `3bb59dd`: `exit 0`, 272 obligations, still 37 `rule-failure` ids for the seven lease rules.
  - `just check-quint` at `3bb59dd`: `exit 0` (`1 .qnt file(s) typecheck with Quint 0.34.0`).
  - `just check` at `3bb59dd`: `exit 0` (`All checks passed and the worktree is unchanged.`).
  - After the T52-2 fixes (`55b75a9`) the manager ran all of these again: see "Verification at the close" and "`just verify-quint`" under step 10.

#### T52-2 (spec and Quint model diff, at `3bb59dd`)

- Reviewer: Codex (`gpt-6.2-sol`), both lenses, nothing high, triage by the manager, one round.
- `C01` (valid in part): updated `guard_ReleaseRequeuesPocket`'s trigger comment in `quint/pachinko.qnt` to `when: Release(queue, consumer, lease_id)`; left the other pre-T47 trigger comments unchanged and handed back.
- `C02` (valid and applied): qualified the Ack and nack comment and `MarksStandHoweverLeaseEnds` in `docs/specs/pachinko.allium` with "under the caller's own active lease" so another consumer's nack/ack is plainly `LeaseNotYours`.
- `C03` (valid and applied): reworded `UnansweredStepChangesNothing` under "Which properties it checks" (and the 2026-12-12 note) in `docs/decisions/0022-quint-model-of-the-queue.md` to match the updated property.
- `B01` (valid and applied): tightened `UnansweredStepChangesNothing`'s `NoAnswer` arm in `quint/pachinko.qnt` to hold only when `last` is `StepInit`, or `last` is `StepPublish` and `awaitsDeferBehindHeldVersion(prev, taken.pocket, taken.key, taken.rank)` holds (`false` for `StepPull` and `StepRelease`); kept its exact position in the property list (moving `awaitsDeferBehindHeldVersion` above it) and noted in its comment that `QM07` removes the deferral case.
- `B06` (valid and applied): updated `quint/mutants/qm04-equal-rank-publish-replaces-payload.patch` to keep `answer' = publishRefusal(state, pocket, key, rank)` so it mutates the payload alone; re-checked that `qm05-empty-batch-not-answered.patch` and all four `t52-*.patch` mutants apply cleanly and still break the property each names.
- `B02` (true, not changed): the model's ids are dense without a clock, so no reachable state has a gap; `QM09` brings timestamps.
- `B03` (not changed): true only of one property run alone; `UniqueLeaseId` holds in the whole pass.
- `B04` (not changed): the two publish conditions never overlap, so the order cannot show.
- `B05` (not changed): known; `QM10` and `QM12` compare names.
- Local verification after T52-2 fixes: `verify-quint-model.py files quint` (`exit 0`), `verify-quint-model.py mutants quint/mutants` (`exit 0`, 32 mutants), all 32 patches apply cleanly via `git apply` with non-empty diffs, `val` property list order identical to `3bb59dd` (`diff` exit 0), and delimiters balanced.

### The obligation tags, before and after (step 6)

#### Old-to-new mapping for the seven lease rules

Adding `requires: exists lease` as clause `.1` in all seven lease rules shifts every existing `rule-failure` id up by 1:

- `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`: new `.1` (`exists lease`); old `.1..5` -> `.2..6` (`lease.status = active`, `lease.consumer = consumer`, `exists record`, `record.status = held`, `record.mark = ...`).
- `Renew`: new `.1` (`exists lease`); old `.1..2` -> `.2..3` (`lease.status = active`, `lease.consumer = consumer`).
- `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`: new `.1` (`exists lease`); old `.1..4` -> `.2..5` (`lease.status = active`, `lease.consumer = consumer`, `pocket.status = leased`, `pocket.records.count > / = pocket.ending_records.count`).

#### Pass 1 verification (pure +1 shift before `.1`/`.2` audit)

Shifting every existing occurrence up by 1 (including the `//!` header at `crates/libpachinko/tests/queue/invariants.rs:12`) preserved every count 1-to-1: 49 occurrences across 48 lines in 5 files (`expiry.rs` 1, `invariants.rs` 3, `lease.rs` 16, `settle.rs` 24, `http.rs` 4).

#### Pass 2 audit (every `.2` rests on an ended lease; every `.1` rests on an id never issued)

- `S052` (`lease.rs:175`), `S057` (`lease.rs:295-296`), `S068` (`lease.rs:307-315`), and `S069` (`expiry.rs:734`) all exercise ended (released or lapsed) leases and keep their moved `.2` tags. `S068` already runs `renew`, `ack`, `nack`, and `release` against released lease `old`, so it gains `AckRepeats.2`, `NackMarksRecord.2`, `NackRepeats.2`, and `ReleaseIdlesEmptyPocket.2` beside its existing `AckMarksRecord.2`, `Renew.2`, and `ReleaseRequeuesPocket.2`.
- `S042` (`settle.rs:97-105`) and `S049` (`settle.rs:346-354`) only exercise a never-issued id (`LeaseId::from_u128(99)`), not an ended lease; since `S068` carries all four ack/nack `.2` ids on an ended lease, `S042` replaces `AckMarksRecord.2`/`AckRepeats.2` with `.1`, and `S049` replaces `NackMarksRecord.2`/`NackRepeats.2` with `.1`.
- `S100` (`lease.rs:971-978`, helper `check_active_lease_refusals`) already sends never-issued `LeaseId::from_u128(99)` across all four actions (`ack`, `nack`, `renew`, `release`) by `"c1"` holding its own active lease, so it gains all seven `.1` tags (and step 7's `S115` also carries all seven `.1` tags on a well-formed UUIDv7 never issued).

#### Counts and cases by id (30 before at `f965553` / `3bb59dd` -> 37 after at step 6)

| Id (after) | Clause | Before -> After | Tests carrying it and the case each rests on |
| --- | --- | --- | --- |
| `rule-failure.AckMarksRecord.1` | `exists lease` | `0 -> 2` | `settle.rs` S042 (`never`), `lease.rs` S100 (`unknown`) |
| `rule-failure.AckMarksRecord.2` | `lease.status = active` | `2 -> 1` | `lease.rs` S068 (released `old`) |
| `rule-failure.AckMarksRecord.3` | `lease.consumer = consumer` | `2 -> 2` | `settle.rs` S042 (`nobody`/`theirs`), `lease.rs` S070 (`c2`/`c3` on `mine`) |
| `rule-failure.AckMarksRecord.4` | `exists record` | `1 -> 1` | `settle.rs` S042 (`absent`, `x`) |
| `rule-failure.AckMarksRecord.5` | `record.status = held` | `1 -> 1` | `settle.rs` S042 (`queued`) |
| `rule-failure.AckMarksRecord.6` | `record.mark = unsettled` | `3 -> 3` | `settle.rs` S084 (repeat ack), `settle.rs` S085 (nacked `k1`), `http.rs` `changed_mark_refused` (nacked `k1`) |
| `rule-failure.AckRepeats.1` | `exists lease` | `0 -> 2` | `settle.rs` S042 (`never`), `lease.rs` S100 (`unknown`) |
| `rule-failure.AckRepeats.2` | `lease.status = active` | `1 -> 1` | `lease.rs` S068 (released `old`) |
| `rule-failure.AckRepeats.3` | `lease.consumer = consumer` | `1 -> 1` | `settle.rs` S042 (`nobody`/`theirs`) |
| `rule-failure.AckRepeats.4` | `exists record` | `1 -> 1` | `settle.rs` S042 (`absent`, `x`) |
| `rule-failure.AckRepeats.5` | `record.status = held` | `1 -> 1` | `settle.rs` S042 (`queued`) |
| `rule-failure.AckRepeats.6` | `record.mark = acked` | `3 -> 3` | `settle.rs` S040 (unsettled `k`), `settle.rs` S085 (nacked `k1`), `http.rs` `changed_mark_refused` (nacked `k1`) |
| `rule-failure.NackMarksRecord.1` | `exists lease` | `0 -> 2` | `settle.rs` S049 (`never`), `lease.rs` S100 (`unknown`) |
| `rule-failure.NackMarksRecord.2` | `lease.status = active` | `1 -> 1` | `lease.rs` S068 (released `old`) |
| `rule-failure.NackMarksRecord.3` | `lease.consumer = consumer` | `2 -> 2` | `settle.rs` S049 (`nobody`/`theirs`), `lease.rs` S070 (`c2` on `mine`) |
| `rule-failure.NackMarksRecord.4` | `exists record` | `1 -> 1` | `settle.rs` S049 (`absent`, `x`) |
| `rule-failure.NackMarksRecord.5` | `record.status = held` | `1 -> 1` | `settle.rs` S049 (`queued`) |
| `rule-failure.NackMarksRecord.6` | `record.mark = unsettled` | `3 -> 3` | `settle.rs` S084 (repeat nack), `settle.rs` S085 (acked `k2`), `http.rs` `changed_mark_refused` (acked `k2`) |
| `rule-failure.NackRepeats.1` | `exists lease` | `0 -> 2` | `settle.rs` S049 (`never`), `lease.rs` S100 (`unknown`) |
| `rule-failure.NackRepeats.2` | `lease.status = active` | `1 -> 1` | `lease.rs` S068 (released `old`) |
| `rule-failure.NackRepeats.3` | `lease.consumer = consumer` | `1 -> 1` | `settle.rs` S049 (`nobody`/`theirs`) |
| `rule-failure.NackRepeats.4` | `exists record` | `1 -> 1` | `settle.rs` S049 (`absent`, `x`) |
| `rule-failure.NackRepeats.5` | `record.status = held` | `1 -> 1` | `settle.rs` S049 (`queued`) |
| `rule-failure.NackRepeats.6` | `record.mark = nacked` | `3 -> 3` | `settle.rs` S047 (unsettled `k`), `settle.rs` S085 (acked `k2`), `http.rs` `changed_mark_refused` (acked `k2`) |
| `rule-failure.Renew.1` | `exists lease` | `0 -> 1` | `lease.rs` S100 (`unknown`) |
| `rule-failure.Renew.2` | `lease.status = active` | `3 -> 3` | `lease.rs` S052 (released `lease`), `lease.rs` S068 (released `old`), `expiry.rs` S069 (lapsed `old`) |
| `rule-failure.Renew.3` | `lease.consumer = consumer` | `1 -> 1` | `lease.rs` S070 (`c2` on `mine`) |
| `rule-failure.ReleaseRequeuesPocket.1` | `exists lease` | `0 -> 1` | `lease.rs` S100 (`unknown`) |
| `rule-failure.ReleaseRequeuesPocket.2` | `lease.status = active` | `2 -> 2` | `lease.rs` S057 (released `lease`), `lease.rs` S068 (released `old`) |
| `rule-failure.ReleaseRequeuesPocket.3` | `lease.consumer = consumer` | `1 -> 1` | `lease.rs` S070 (`c2` on `mine`) |
| `rule-failure.ReleaseRequeuesPocket.4` | `pocket.status = leased` | `2 -> 2` | `invariants.rs` header line 12 + line 491 (implied by `UnleasedHasNoActiveLease`) |
| `rule-failure.ReleaseRequeuesPocket.5` | `records.count > ending_records.count` | `2 -> 2` | `lease.rs` S055 (all acked), `lease.rs` S087 (all acked/nacked) |
| `rule-failure.ReleaseIdlesEmptyPocket.1` | `exists lease` | `0 -> 1` | `lease.rs` S100 (`unknown`) |
| `rule-failure.ReleaseIdlesEmptyPocket.2` | `lease.status = active` | `1 -> 2` | `lease.rs` S057 (released `lease`), `lease.rs` S068 (released `old`) |
| `rule-failure.ReleaseIdlesEmptyPocket.3` | `lease.consumer = consumer` | `1 -> 1` | `lease.rs` S070 (`c2` on `mine`) |
| `rule-failure.ReleaseIdlesEmptyPocket.4` | `pocket.status = leased` | `2 -> 2` | `invariants.rs` header line 12 + line 492 (implied by `UnleasedHasNoActiveLease`) |
| `rule-failure.ReleaseIdlesEmptyPocket.5` | `records.count = ending_records.count` | `3 -> 3` | `lease.rs` S053 (unsettled `a2`), `lease.rs` S054 (deferred `v2`), `lease.rs` S088 (deferred `a2`) |

Checks at step 6:

- Local `rg` distinct tagged `rule-failure` ids of the seven lease rules: `37` (matching the 37 planned ids from `just plan-spec pachinko` at `3bb59dd`; 60 occurrences across 59 lines in 5 files: `expiry.rs` 1, `invariants.rs` 3, `lease.rs` 27, `settle.rs` 24, `http.rs` 4).
- Local `rustfmt --edition 2024 --config-path rustfmt.toml --check` on all five touched Rust files: `exit 0`.
- Run by the manager at `1d46a5f`: Verification's `diff tagged.txt planned.txt` prints nothing (`exit 0`, 37 and 37 ids), and `just check` passes; see step 10. The table counts distinct tests as they stood at step 6. Step 7's S115 then added one tag to each of the seven `.1` ids, so at `1d46a5f` the four mark rules' `.1` ids are tagged `3` times each and the `.1` ids of `Renew`, `ReleaseRequeuesPocket` and `ReleaseIdlesEmptyPocket` `2` times each. Every other count is the table's.

### Red tests and deliberate breaks (step 7)

#### Double tests (red first at `868d6d5`, before any double code change)

Committed alone at `868d6d5` across `double/tests/{test_ack_nack,test_coverage,test_deferral,test_expiry,test_interface,test_publish,test_pull,test_settle}.py`:

- Split every `LeaseFenced` assertion into `LeaseNotActive` (ended lease or never-issued id) vs `LeaseNotYours` (other consumer's active lease), including `double/tests/test_pull.py` (`S095`, approved at Stop 1).
- Renamed `EqualRankRefused` to `EqualRank` across `test_publish.py`, `test_deferral.py`, `test_expiry.py`, and `test_interface.py`.
- Updated `S085` (`test_ack_nack.py`) to assert `MarkConflict` carries `(action, consumer_id, lease_id, record_key)`, has no `mark` attribute, and names neither `"acked"` nor `"nacked"` in its message; added opposing-mark setup in `S042` (`c2` nacks `"x"`) and `S049` (`c2` acks `"x"`) so `"x"` under `c1`'s lease pins `RecordNotHeld` before `MarkConflict` (and under `theirs` pins `LeaseNotYours` before `MarkConflict`).
- Replaced the untagged `RenewRefusalTest` in `test_settle.py` with `NeverIssuedLeaseIdTest` (`# scenario: S115`) covering a consumer holding its own active lease sending `v7(0, 999)` across all six calls (`ack` held, `ack` absent, `nack` held, `nack` absent, `renew`, `release`), each asserting `LeaseNotActive` and whole-snapshot equality without duplicating `S097` or `S100` (T52-1 C09). Bumped `SCENARIO_COUNT` in `test_coverage.py` from `112` to `113` (and `test_interface.py` exception count from `12` to `13`).
- `S098` (`double/tests/test_publish.py:422-461`) already asserts `clock.reads == reads` and `latest` unchanged on equal-rank refusals for queued, held, and deferred keys, so no duplicate equal-rank clock-read test was added.
- Local `rg -n 'LeaseFenced|EqualRankRefused' double/tests` at `868d6d5`: `exit 1` (zero matches).

Quoted real failures at `868d6d5` against the unchanged double (`PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`, `exit 1`):

```text
ERROR: tests (unittest.loader._FailedTest.tests)
  File "/home/antigravity/BiscuitBin/pachinko/double/tests/test_ack_nack.py", line 17, in <module>
    from pachinko_double.refusals import LeaseNotActive, LeaseNotYours, MarkConflict, RecordNotHeld
ImportError: cannot import name 'LeaseNotActive' from 'pachinko_double.refusals'
Ran 1 test in 0.002s
FAILED (errors=1)
```

Each of the eight changed test modules run individually at `868d6d5` (`PYTHONPATH=double python3 -B -m unittest tests.<mod>`):

- `tests.test_ack_nack` (`exit 1`): `ImportError: cannot import name 'LeaseNotActive' from 'pachinko_double.refusals'`
- `tests.test_deferral` (`exit 1`): `ImportError: cannot import name 'EqualRank' from 'pachinko_double.refusals'`
- `tests.test_expiry` (`exit 1`): `ImportError: cannot import name 'EqualRank' from 'pachinko_double.refusals'`
- `tests.test_publish` (`exit 1`): `ImportError: cannot import name 'EqualRank' from 'pachinko_double.refusals'`
- `tests.test_pull` (`exit 1`): `ImportError: cannot import name 'LeaseNotActive' from 'pachinko_double.refusals'`
- `tests.test_settle` (`exit 1`): `ImportError: cannot import name 'LeaseNotActive' from 'pachinko_double.refusals'`
- `tests.test_interface` (`exit 1`, `Ran 5 tests in 0.099s`, `FAILED (failures=3, errors=3)`):
  - `AttributeError: module 'pachinko_double.exceptions' has no attribute 'EqualRank'` / `'LeaseNotActive'` / `'LeaseNotYours'`
  - `AssertionError: Lists differ: [11, 7, 12] != [11, 7, 13]` (`test_the_lists_hold_11_7_and_13_names`)
  - `AssertionError` in `test_each_namespace_lists_exactly_its_names_in_order` and `test_each_namespace_binds_no_public_name_it_does_not_list` (`EqualRankRefused` vs `EqualRank`, `LeaseFenced` vs `LeaseNotActive`/`LeaseNotYours`)
- `tests.test_coverage` (`exit 1`, `Ran 20 tests in 0.160s`, `FAILED (failures=2, skipped=3)`):
  - `test_every_scenario_tag_names_a_catalog_row`: `AssertionError: Lists differ: ['S115'] != []` (until step 9 adds `S115` to `docs/reference/testing.md`)
  - `test_the_catalog_holds_113_scenarios`: `AssertionError: 112 != 113` (until step 9 updates `docs/reference/testing.md`)

#### Rust library and HTTP tests (step 7b)

- Added `S115` in `crates/libpachinko/tests/queue/lease.rs` (`a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_and_changes_nothing`, tagged with `// scenario: S115`, all seven `.1` `rule-failure` ids, and `// obligation: guarantee.LeaseActionRefusals`): consumer `"c1"` holding its own active lease `own` sends a well-formed UUIDv7 never issued (`next_uuid_v7(T0, own, 99).unwrap()`) across `ack` (held `"k"` and unheld `"absent"`), `nack` (held `"k"` and unheld `"absent"`), `renew`, and `release`, asserting `LeaseActionError::LeaseNotActive(never)` and whole `fixture.snapshot() == before` on each call without duplicating `S097` or `S100`.
- Added `S115` wire driver and test in `crates/pachinko/tests/http.rs` (`never_issued_lease_id` / `a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_over_http`, tagged `// scenario: S115 (exercised over HTTP; the library test owns it)` and `// obligation: guarantee.LeaseActionRefusals`): consumer `"c1"` holding its own active lease sends `UNKNOWN_LEASE` across all six routes (`ack`/`nack` on `"k"` and `"absent"`, `renew`, `release`), asserting 409 `lease_not_active` with non-empty message and unchanged `client.lease("c1")` reply after a 5 ms sleep.
- Added opposing-mark setup in `S042` (`fixture.nack("c2", theirs, "x").unwrap()`) and `S049` (`fixture.ack("c2", theirs, "x").unwrap()`) in `crates/libpachinko/tests/queue/settle.rs` so `"x"` under `c1`'s lease pins `RecordNotHeld` before `MarkConflict` (and under `theirs` pins `LeaseNotYours` before `MarkConflict`).
- Placed `// obligation: guarantee.PublishRefusals` on `publish.rs` (`S017`, `S083`, `S098`) and `http.rs` (`equal_rank_refused`), and `// obligation: guarantee.LeaseActionRefusals` on `settle.rs` (`S042`, `S049`, `S085`), `lease.rs` (`S052`, `S057`, `S068`, `S070`, `S100`, `S115`), `expiry.rs` (`S069`), `identity.rs` (`S097`), and `http.rs` (`changed_mark_refused`, `old_lease_fenced`, `first_use_lease_actions`, `never_issued_lease_id`) per T52-1 C08. Asserted nothing about the clock of a Rust publish refused for an equal rank.
- Local checks at step 7b:
  - `rustfmt --edition 2024 --config-path rustfmt.toml --check` on all six touched Rust test files: `exit 0`.
  - Code-line counts (against `rustqual.toml`'s `[tests] file_length = 1000`): `lease.rs` `819`, `settle.rs` `481`, `http.rs` `995`.
  - Distinct tagged `rule-failure` ids of the seven lease rules: still `37` (every `.1` id count rose by +1 from `S115`).

#### The double's red run past the imports (run by the manager, for review T52-3 `C03`)

The run at `868d6d5` above stops at `ImportError`, which would look the same if a test
asserted nothing. So the manager exported `868d6d5` to a scratch directory, added
`EqualRank`, `LeaseNotActive` and `LeaseNotYours` to its `refusals.py` as subclasses of
`Refusal` that nothing raises, and ran the suite with the worktree's Python: `exit 1`,
`Ran 325 tests`, `FAILED (failures=9, errors=50)`. Every changed behavioural test fails on
the refusal the old double raises in place of the named one:

```text
test_a_lease_action_naming_an_id_never_issued_... (action='Ack', case='held')
pachinko_double.refusals.LeaseFenced: Ack by 'c1': lease 528914269453437118710759 is not active and theirs
test_an_equal_rank_publish_is_rejected
pachinko_double.refusals.EqualRankRefused: 'pk'/'k' already stores rank 5
test_a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing
AssertionError: True is not false : MarkConflict carries no mark
```

S115 fails in all six of its cases. S017, S025, S042, S046, S049, S052, S057, S068 to S070,
S075, S082, S083, S085, S095, S097, S098 and S100 fail too, with the export lists.

#### The Rust deliberate breaks, run by the manager

At `518bd63` with the clippy fix to `crates/pachinko/tests/http.rs` uncommitted (committed
with this note). `cargo nextest run --workspace --all-features --locked --no-fail-fast`:

| Tree | Exit | Summary | Among the failures |
| --- | --- | --- | --- |
| unbroken | 0 | 337 passed | none |
| Break A | 100 | 313 passed, 24 failed | S115 in the library and over HTTP, S070, S097 over HTTP, both walks |
| Break B | 100 | 330 passed, 7 failed | S115 in the library and over HTTP, S042, S049, S070, both walks |
| Break C | 100 | 330 passed, 7 failed | S042, S049, S085 over HTTP, both walks |
| restored | 0 | 337 passed | none |

```text
Break A, S115 over HTTP:
assertion `left == right` failed: {"error":"lease_not_yours","message":"lease 017f22e2-79b0-7cc3-98c4-dc0c0c07398f is not this consumer's"}
  left: 403
 right: 409
Break B, S115 over HTTP:
assertion `left == right` failed: {"error":"record_not_held","message":"record absent is not held under this lease"}
  left: 404
 right: 409
Break C, the unheld key over HTTP:
assertion `left == right` failed: {"error":"mark_conflict","message":"record absent is already marked the other way under this lease"}
  left: 409
 right: 404
```

Before the T52-3 fixes, Break C passed over HTTP (6 failures, none of them HTTP): the
`record_not_held` cases close that gap.

#### The three breaks as diffs

- Run by the manager, with the results above.

##### Break A

Return `LeaseNotYours` instead of `LeaseNotActive` when an id is not in the active registry (`crates/libpachinko/src/queue/leases.rs`), showing both `S115` library (`lease.rs`) and `S115` wire (`http.rs`) fail:

```diff
diff --git a/crates/libpachinko/src/queue/leases.rs b/crates/libpachinko/src/queue/leases.rs
--- a/crates/libpachinko/src/queue/leases.rs
+++ b/crates/libpachinko/src/queue/leases.rs
@@ -138,7 +138,7 @@ impl LeaseRegistry {
         let lease = self
             .active
             .get(&id)
-            .ok_or(LeaseActionError::LeaseNotActive(id))?;
+            .ok_or(LeaseActionError::LeaseNotYours(id))?;
         if &lease.consumer_id != consumer_id {
             return Err(LeaseActionError::LeaseNotYours(id));
         }
@@ -155,7 +155,7 @@ impl LeaseRegistry {
         at: impl FnOnce() -> Timestamp,
     ) -> Result<(Lease, Timestamp), LeaseActionError> {
         let Entry::Occupied(entry) = self.active.entry(id) else {
-            return Err(LeaseActionError::LeaseNotActive(id));
+            return Err(LeaseActionError::LeaseNotYours(id));
         };
         if &entry.get().consumer_id != consumer_id {
             return Err(LeaseActionError::LeaseNotYours(id));
```

##### Break B

Check the consumer's held records before the lease refusal on an unheld key (`crates/libpachinko/src/queue/settle.rs`), showing `S115`'s unheld-key (`"absent"`) ack/nack case bites in both `lease.rs` and `http.rs` while the held-key case alone would pass:

```diff
diff --git a/crates/libpachinko/src/queue/settle.rs b/crates/libpachinko/src/queue/settle.rs
--- a/crates/libpachinko/src/queue/settle.rs
+++ b/crates/libpachinko/src/queue/settle.rs
@@ -121,7 +121,17 @@ impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
         record_key: &RecordKey,
         mark: Mark,
     ) -> Result<Timestamp, LeaseActionError> {
-        let pocket_key = self.authorise(consumer_id, lease)?;
+        let pocket_key = match self.authorise(consumer_id, lease) {
+            Ok(pocket_key) => pocket_key,
+            Err(err) => {
+                if let Some(view) = self.lease_view(consumer_id)
+                    && !view.records.iter().any(|r| &r.key == record_key)
+                {
+                    return Err(LeaseActionError::RecordNotHeld(record_key.clone()));
+                }
+                return Err(err);
+            }
+        };
         let stored = self
             .pockets
             .mark_of(&pocket_key, record_key)
```

##### Break C

Report `MarkConflict` instead of `RecordNotHeld` when `mark_of` finds no held record (`crates/libpachinko/src/queue/settle.rs`), showing `S042` and `S049` bite on `RecordNotHeld` before `MarkConflict`:

```diff
diff --git a/crates/libpachinko/src/queue/settle.rs b/crates/libpachinko/src/queue/settle.rs
--- a/crates/libpachinko/src/queue/settle.rs
+++ b/crates/libpachinko/src/queue/settle.rs
@@ -125,7 +125,7 @@ impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
         let stored = self
             .pockets
             .mark_of(&pocket_key, record_key)
-            .ok_or_else(|| LeaseActionError::RecordNotHeld(record_key.clone()))?;
+            .ok_or_else(|| LeaseActionError::MarkConflict(record_key.clone()))?;
         let first = stored == Mark::Unsettled;
         if !first && stored != mark {
             return Err(LeaseActionError::MarkConflict(record_key.clone()));
```

### The code, the notes and the handbook (steps 8 and 9)

#### Step 8 (`10f74d7`)

- **Rust doc comments only** across `crates/libpachinko/src/error.rs`, `crates/libpachinko/src/lib.rs`, `crates/libpachinko/src/queue/leases.rs`, `crates/libpachinko/src/queue/publish.rs`, `crates/libpachinko/src/queue/renew.rs`, `crates/libpachinko/src/queue/settle.rs`, `crates/libpachinko/tests/queue/walk/model.rs`, and `crates/pachinko/src/http/leases.rs`: replaced `"the order of the rules' requires"` / `"guard order"` / `"rule order"` / `"rejected"` doc prose with `PublishRefusals` and `LeaseActionRefusals` (decision 0025). Zero variant, field, `#[error(...)]` message, doctest, or behaviour changes; `crates/pachinko/src/http.rs` and `loadgen/` untouched; `crates/libpachinko/src/queue/publish.rs` changed in its `# Errors` doc comment only (no code or clock read moved).
- **Python double** across `double/pachinko_double/refusals.py`, `exceptions.py`, `publish.py`, `settle.py`, and `rules.py`:
  - Renamed `EqualRankRefused` to `EqualRank`, keeping `(pocket_key, record_key, rank)` (identifying arguments per T51 step 3 Q3/Q9; no payload, no publisher).
  - Split `LeaseFenced` into `LeaseNotActive(action, consumer_id, lease_id)` (`"is not active"`) and `LeaseNotYours(action, consumer_id, lease_id)` (`"is not theirs"`). `_lease` keeps searching every lease in `view.state.leases`, and nothing depends on telling an ended lease from an id never issued.
  - Dropped `mark`, `self.mark`, and `{mark}` from `MarkConflict` (`"is already marked the other way"`), leaving `(action, consumer_id, lease_id, record_key)`.
  - Left `ConfigRefused`, `RankOutOfRange`, `PullRefused`, and `ReleaseRefused` unchanged.
  - Updated `exceptions.py` (`9` refusal subclasses, `13` total names), `publish.py`, `settle.py` (transcribed `when:`/`let`/`requires` comments, `_lease_refusal`, `_renew_refusal`), and `rules.py`.
- **Local checks at `10f74d7`:**
  - `/opt/cargo/bin/rustfmt --edition 2024 --config-path rustfmt.toml --check` on all eight edited Rust files: `exit 0`.
  - `ruff check --select F,W,B` on all five edited double files: `exit 0`.
  - `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: `Ran 325 tests in 0.956s`, `FAILED (failures=2)` — all 323 non-catalog tests passed, with only `test_coverage.py`'s two expected catalog checks (`['S115'] != []` and `112 != 113`) waiting on step 9's `docs/reference/testing.md`.
- The `just` recipes were run by the manager on the closing tree: see "Verification at the close" (step 10).

#### Step 9 (notes, figures, handbook, and changelog)

- **`double/SPEC-NOTES.md`:** marked finding 5 answered and landed (decision 0025, T51 step 3 Q3/Q8/Q9, T52 Stop 1); added node `r15` to the rulings flowchart and the `2026-12-12` row to the rulings table; updated the `findings-notes.svg` and `unreachable-answers.svg` alt texts; updated N11 (and its Publish flowchart), N20, N21 (and its flowchart with two lease refusals and a no-mark `MarkConflict`), N24, and N26, plus collateral current-tense mentions in finding 4, N10's flowchart, N18, N22, and N36, keeping past-tense historical records as the past and letting nothing depend on telling an ended lease from an id never issued.
- **`double/README.md`:** updated `112` to `113` scenarios and updated the `pachinko_double.exceptions` row (`EqualRank`, `LeaseNotActive`, `LeaseNotYours`).
- **SVG figures (hand-edited, validated as well-formed XML via `xml.etree.ElementTree.parse`):**
  - `double/diagrams/unreachable-answers.svg`: updated `<desc>` and Release column text from `LeaseFenced` to `LeaseNotActive / LeaseNotYours`.
  - `double/diagrams/findings-notes.svg`: updated `<desc>` to `Finding 5 (answered)`, added the green `box ok` badge to row `5.`, and updated the footer to `"All 15 findings are answered."`.
- **Handbook (`review-docs` skill):**
  - `docs/reference/http-api.md`: distinguished the transport checks (body size, JSON shape, `lease_id` UUID parse -> 400 `bad_request`) from the queue-side `LeaseActionRefusals` order (decision 0025), and cited `PublishRefusals` / `LeaseActionRefusals` in Batch publish and the Errors table with no wire status, code, or JSON shape changed.
  - `docs/explanation/architecture.md`: replaced `"in the order of the rules' requires"` with `LeaseActionRefusals` order (decision 0025).
  - `docs/reference/testing.md`: updated counts to `113` scenarios and `nineteen` wire scenarios, aligned refusal row descriptions while keeping every owning and wire test name exact, and added row `S115` (`crates/libpachinko/tests/queue/lease.rs`, `a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_and_changes_nothing`; wire `crates/pachinko/tests/http.rs`, `a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_over_http`, driver `never_issued_lease_id`).
  - `docs/reference/api.md`: audited in full; no sentence made false; untouched.
  - `docs/decisions/0025-caller-contract.md`: read-only audit; untouched. It is T43's historical accepted decision record dated `2026-12-07` (`"**Nothing has moved yet.** Until the follow-ups land..."`, unedited by T46, T47, T48, T50, and T51). Read literally as a statement of today rather than T43's pre-landing snapshot, its `"What exists today"` and `"Consequences"` sections (lines 111–172, 1754–1756, 1790, 1831–1841 describing `LeaseFenced`, `EqualRankRefused`, `MarkConflict`'s standing mark, and the Quint model carrying no refusal names, plus line 1549's historical `rule-failure` id quote) reflect pre-landing state and are left untouched as a record.
- **`CHANGELOG.md`:** recorded T52 under `### Changed` in both `## libpachinko [Unreleased]` and `## pachinko [Unreleased]`.

#### Local checks on the step 9 tree (non-`just` Verification and double suite)

Full Python double suite (`PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`):

```text
Ran 325 tests in 0.909s

OK
double exit 0
```

- SVG XML parse (`unreachable-answers.svg`, `findings-notes.svg`), `double/SPEC-NOTES.md` internal `#anchor` validation, and relative-link checks across all five edited docs: `exit 0` (`SPEC-NOTES bad anchors: []`, `All SPEC-NOTES anchors and relative links OK`).
- Non-`just` Verification searches (`base=origin/quint-spec`, `rules='AckMarksRecord|AckRepeats|NackMarksRecord|NackRepeats|Renew|ReleaseRequeuesPocket|ReleaseIdlesEmptyPocket'`):
  - `rg -c 'let lease = Lease\{id: lease_id\}' docs/specs/pachinko.allium`: `7` (`exit 0`)
  - `rg -c -U 'let lease = Lease\{id: lease_id\}\n\s+requires: exists lease\n' docs/specs/pachinko.allium`: `7` (`exit 0`)
  - Positive control `rg -c '^surface Consuming' docs/specs/pachinko.allium`: `1` (`exit 0`)
  - `rg -n '(Ack|Nack|Renew|Release)\((queue, )?(consumer|party\.id), lease[,)]' docs/specs/pachinko.allium`: `rg exit 1` (`[ "$rc" -eq 1 ]`: `exit 0`)
  - `rg -c '@guarantee (PublishRefusals|LeaseActionRefusals)' docs/specs/pachinko.allium`: `2` (`exit 0`)
  - Distinct tagged `rule-failure` ids of the seven lease rules in `crates`: `37` (`exit 0`)
  - Positive control `rg -c -i 'requires' crates docs/reference docs/explanation | head -3`: `docs/reference/agent-contract.md:2`, `docs/explanation/tick-order.md:3`, `docs/reference/api.md:1` (`exit 0`)
  - `rg -n -U "order(\s|//[/!]?)+of(\s|//[/!]?)+the(\s|//[/!]?)+rules'" crates docs/reference docs/explanation`: `rg exit 1` (`[ "$rc" -eq 1 ]`: `exit 0`)
  - Positive control `rg -c 'class (LeaseNotActive|LeaseNotYours|EqualRank)\(' double/pachinko_double/refusals.py`: `3` (`exit 0`)
  - `rg -n 'LeaseFenced|EqualRankRefused' double/pachinko_double double/tests double/README.md`: `rg exit 1` (`[ "$rc" -eq 1 ]`: `exit 0`); also `rg -n 'LeaseFenced|EqualRankRefused' double/diagrams/`: `exit 1`; `rg -n 'T52' double/diagrams/`: `exit 1`
  - Positive control `rg -c 'class MarkConflict' double/pachinko_double/refusals.py`: `1` (`exit 0`)
  - `rg -n -U 'class MarkConflict[\s\S]*?self\.mark\b' double/pachinko_double/refusals.py`: `rg exit 1` (`[ "$rc" -eq 1 ]`: `exit 0`)
  - Positive control `rg -c '"lease_not_active"' crates/pachinko/src/http.rs`: `2` (`exit 0`)
  - `git diff --stat origin/quint-spec...HEAD -- crates/pachinko/src/http.rs`: empty (`exit 0`)
  - `git diff --stat origin/quint-spec...HEAD -- loadgen`: empty (`exit 0`)
  - `git diff origin/quint-spec...HEAD -- crates/libpachinko/src/queue/publish.rs`: `# Errors` doc comment only, no code line moved (`exit 0`)
  - `python3 -B scripts/verify-quint-model.py files quint`: `exit 0`
- The `just` recipes were run by the manager at `c7bce7e` (`just check`: `exit 0`) and again on the closing tree: see "Verification at the close" (step 10).

### The closing merge, adversarial review T52-3 and Verification (step 10)

#### T52-3 (full branch diff, at `c7bce7e`)

- Reviewer: Codex (`gpt-6.2-sol`), both lenses, nothing high, triage by the manager, with two maintainer rulings of `2026-12-12` (`B305`, `C07`).
- `C01` (valid and applied): added cases for another consumer's active lease with an unheld key (`"absent"`) to HTTP `first_use_lease_actions` (`crates/pachinko/tests/http.rs`, ack and nack -> 403 `lease_not_yours`), double S070 (`double/tests/test_settle.py`, nack -> `LeaseNotYours`), and Rust S070 (`crates/libpachinko/tests/queue/lease.rs`, nack -> `LeaseNotYours`); also added HTTP ack and nack cases on `"absent"` under the caller's own active lease in `changed_mark_refused` (404 `record_not_held`), keeping `crates/pachinko/tests/http.rs` at `998` code lines (`<= 1000`).
- `C02` (not applied): no refusal has a subclass, and the helper is outside `Files touched`.
- `C03` (valid; manager handles): the manager writes the behavioural red evidence and Break A/B/C outputs into step 7 after this push; done at `1d46a5f`.
- `C04` (valid and applied): set `base=origin/quint-spec` in `## Verification`, updated the lease-action search to `(Ack|Nack|Renew|Release)\((queue, )?(consumer|party\.id), lease[,)]`, and added a comment noting the correction after T47 merged (`bash -n` exit 0).
- `C05` (valid and applied): updated `CHANGELOG.md` to `47` properties, three new refusal properties and one strengthened (`PublishRefusals_RankOutOfRange`).
- `C06` (valid and applied): removed `// obligation: guarantee.LeaseActionRefusals` from `crates/libpachinko/tests/queue/identity.rs`, leaving the file unchanged against `origin/quint-spec` (`5d4b9fb`).
- `C07` (valid, maintainer ruling `2026-12-12`, applied): updated only the `Lease` row of `docs/project/terminology.md` so ack, nack, renew and release carry the lease's id and an ended lease and an id never issued are refused as `LeaseNotActive`, and added `docs/project/terminology.md` to `Files touched`.
- `C08` (valid and applied): updated `double/SPEC-NOTES.md` so the porting summary no longer calls N21 ambiguous, N22 states that `"nobody"` acting on `c1`'s active lease meets `LeaseNotYours` and `c1` sending a never-issued id meets `LeaseNotActive`, and finding 5's opening is in the past tense.
- `B301` (valid and applied): changed `never_issued_lease_id` in `crates/pachinko/tests/http.rs` to iterate `[fn(&Client) -> (u16, Value); 6]` and compare `client.lease("c1") == before` after every request rather than once at the end.
- `B302` (valid and applied): covered by the same HTTP, Rust S070 and double S070 additions as `C01`.
- `B303` (not applied): would require a `str` subclass whose `__eq__` and `__ne__` disagree.
- `B304` (valid and applied): covered by the same `## Verification` `base` and lease-action search update as `C04`.
- `B305` (valid, maintainer ruling `2026-12-12`, applied): dropped `"of a lease"` from `@guarantee LeaseActionRefusals` in `docs/specs/pachinko.allium` so it ends `"…identify what it refused, and nothing else."`, added `"and its ending on 2026-12-12"` to its dated lines, and updated the hand-back quotes of that ending so no text quotes the old ending as current.
- `B306` (valid and applied): covered by the same `double/SPEC-NOTES.md` updates as `C08`.
- `B307` (valid and applied): covered by the same `CHANGELOG.md` property count and breakdown fix as `C05`.
- `quint/` was not touched, so the tree `just verify-quint` runs on is T52-2's.
- Local verification after T52-3 fixes (run on this tree before committing):
  - `/opt/cargo/bin/rustfmt --edition 2024 --config-path rustfmt.toml --check crates/libpachinko/tests/queue/identity.rs crates/libpachinko/tests/queue/lease.rs crates/pachinko/tests/http.rs`: `exit 0`.
  - Code-line counts: `crates/pachinko/tests/http.rs` `998` (`<= 1000`); `crates/libpachinko/tests/queue/lease.rs` `820` (`<= 1000`).
  - `git diff 5d4b9fb -- crates/libpachinko/tests/queue/identity.rs`: empty (`exit 0`); `git diff --stat -- quint/`: empty (`exit 0`).
  - `bash -n` on `## Verification`'s bash fence: `exit 0`.
  - `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: `Ran 325 tests`, `OK` (`exit 0`).
- Run by the manager after this push: the red evidence and the breaks stand under step 7, and the recipes under "Verification at the close" below. `just clippy` refused the S115 driver's type (`type_complexity`), which `1d46a5f` replaces with a closure that still compares the lease after each of the six requests.

#### The closing merge

`origin/quint-spec` moved once while this ticket ran, to `5d4b9fb` (T47), and was merged at
`3bb59dd`, before T52-2 and T52-3. On 2026-12-15 it had moved to `8137c37`, the T47
follow-up (pull request 101), which was merged at `5e1d6cb`. In `quint/pachinko.qnt` the
follow-up adds `queue` to the trigger comments and changes nothing else. The one conflict was
`guard_ReleaseRequeuesPocket`, where this branch's release by id was kept. Its five mutant
patches change only their context lines. With comments stripped, the merged model is the
same as the tree `c9677bc` verified (`diff` prints nothing). All 32 patches still apply
(`git apply --check`), and `just check-quint` passes. The follow-up's two new checks in
`double/tests/test_coverage.py` pass with this ticket's S115 and its triggers by id
(`just python-double`: `Ran 329 tests`, `OK`). `SCENARIO_COUNT` stays at 113.

Later on 2026-12-15 it moved to `23f2ebb`, T56 (pull request 97), which was merged at
`c2862b7`. The conflicts were the counts in decision 0022 and
`docs/how-to/work-with-the-specs.md`. Decision 0022 keeps both dated notes and adds what T56's
cut gives with 32 mutants. The how-to now reads 47 properties, 32 mutants and 66 runs, and in
CI 87 runs across 26 receipts. `quint/verify.txt` sets `pachinko_walk mutant-shards=3`, and
the manager ran each mutant part at `c2862b7` with the merged `scripts/verify-quint.sh`. Every
part exits 0, and all 32 mutants are caught, the four `t52-*` by the properties they name:

```text
verify-quint: quint: part pachinko_walk.mutants-1of3 done in 235 s: 11 runs; a receipt, not a verdict
verify-quint: quint: part pachinko_walk.mutants-2of3 done in 213 s: 11 runs; a receipt, not a verdict
verify-quint: quint: part pachinko_walk.mutants-3of3 done in 183 s: 10 runs; a receipt, not a verdict
```

The pass shards and the witnesses were not rerun locally after this merge. The CI run on
pull request 104 runs all 26 parts and the join. `just check` at `c2862b7`: `All checks passed
and the worktree is unchanged.` QM23 had not landed.

#### Verification at the close (`1d46a5f`)

Run by the manager, the block under "Verification" above with `just verify-quint` apart.
Every line exits 0, and each search that must find nothing finds nothing.

```text
just check-specs      allium check: 1 specifications, no diagnostics and no findings.
just analyse-specs    allium analyse: 1 specifications, no diagnostics and no findings.
lookups / lookup then existence test / guarantees            7 / 7 / 2
tagged.txt, planned.txt, diff                                37, 37, empty
just python-double    Ran 325 tests    OK
just check-quint      check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
just test             337 tests run: 337 passed, 0 skipped
just coverage         TOTAL  98.40% regions  99.26% functions  99.05% lines
just semver           202 checks: 202 pass, 58 skip
                      Summary no semver update required
just check            All checks passed and the worktree is unchanged.
```

- `crates/pachinko/src/http.rs` and `loadgen/` are unchanged against `origin/quint-spec`;
  `crates/libpachinko/src/queue/publish.rs` changes in one doc comment.
- Every `// obligation:` id in `crates/` is one of the 272 `just plan-spec pachinko` prints
  or names a `@guarantee` of the module (checked by the manager with `comm`).
- "rejected" still stands in the module where step 1 left it: an outcome in general, the
  clock's comments and "never rejected because the deployment is full". None is a refusal
  that these guarantees name.

#### `just verify-quint` (`1d46a5f`, quint tree `c9677bc`)

`quint/` is the same tree at `c7bce7e`, `1d46a5f` and the closing commit. The first run, at `c7bce7e`,
ended `exit 1` on `Failed to bind to address 0.0.0.0/0.0.0.0:64272: Address already in use`, a port
another process took, after every witness was reached. The second, started at
`1d46a5f` and so after the last change to the specification, ran whole, `exit 0`:

```text
verify-quint: pachinko_walk: 47 properties hold for 5 steps, in 22 pass runs
verify-quint: quint: verified in 4955 s: 1 instance, 47 properties, 11 witnesses, 32 mutants, 66 runs, 1 receipt
```

All 32 mutants are caught, the four new ones by the properties they name:

| Mutant | Caught by |
| --- | --- |
| `t52-rank-out-of-range-answers-no-answer` | `PublishRefusals_RankOutOfRange` |
| `t52-equal-rank-answers-no-answer` | `PublishRefusals_EqualRank` |
| `t52-ended-foreign-lease-answers-not-yours` | `LeaseActionRefusals_LeaseNotActive` |
| `t52-foreign-active-lease-answers-no-answer` | `LeaseActionRefusals_LeaseNotYours` |

Properties timed alone on the same tree, each `exit 0`: `PublishRefusals_RankOutOfRange` 97 s,
`PublishRefusals_EqualRank` 140 s, `LeaseActionRefusals_LeaseNotActive` 75 s,
`LeaseActionRefusals_LeaseNotYours` 69 s, `HeldSetStableUntilLeaseEnds` 286 s.

**The CI ceiling.** No CI job has run on this model: the figures below are projected.

- **The pass shards project under the ceiling.** Across five CI runs of the base's 44
  properties (T47, QM23 and `quint-spec`) the dearest were shard 17 (671 to 892 s), shard 3
  (590 to 858 s) and shard 22 (538 to 841 s). Of the three, this ticket adds a property only to
  shard 3: `LeaseActionRefusals_LeaseNotYours`, 69 s of the 362 s the shard took here. Scaled
  by 362/293, shard 3 projects to between 730 and 1060 s. That leaves out what the wider
  `Answer` costs the other properties, which was about 10% in one run under equal load.
- **The mutants leg has little.** On the base `mutants-1of1` took 859 s, 1009 s and 1028 s in
  its last three runs read. The 28 mutants both models share took 804 s in
  CI's run on `5d4b9fb` and 398 s here, 2.02 times. With 32 mutants (459 s here) the leg projects to about 1125 s, and to
  about 1160 s on the slowest of those runners, against a ceiling of 1200 s. That is under the
  ceiling, by less than one runner's spread from the next.
- T56 (pull request 97) cuts that leg in three and QM23's branch in four. Either removes the
  risk, so the manager recommends that one of them lands first. T56 landed first: see "The
  closing merge". `.github/workflows/ci.yml` is
  not this ticket's to change (Stop 1).

#### Departures from the ticket's text

- The base is `quint-spec`, wherever the ticket or `CONVENTIONS.md` says `main`.
- A remote Gemini agent (`gemini-4-neon-xhigh`) built steps 0 to 9 and applied the review
  fixes; the manager (Claude) ran the gates, triaged the reviews and wrote this section.
- The three adversarial reviews ran with Codex Sol (`gpt-6.2-sol`, high effort) in place of the
  model `CONVENTIONS.md` §14 prints. Both lenses finished each time.
- The catalog row ruled as S113 landed as S115, since T47 took S113 and S114.
- Files added to "Files touched": three at Stop 1 and `docs/project/terminology.md` at T52-3,
  each ruled on 2026-12-12.
- No reserved number was taken: decision 0034 and tickets T72 and T73 are free.

### Handed back

- **QM23:** its branch conflicts with this one in decision 0022 and
  `docs/how-to/work-with-the-specs.md` (`git merge-tree`, 2026-12-13), where both restate the
  counts. Whichever lands later restates them and runs `just verify-quint` again.
- **QM23:** its `qm23-release-frees-other-leases.patch` applies cleanly to this ticket's model
  (`git apply --check`, `exit 0`). It has not been run against it.
- **QM07** models the deferral, and then removes the one publish that
  `UnansweredStepChangesNothing` still lets answer `NoAnswer`.
- **QM09:** the model's lease ids are dense, so no reachable state has a gap between them
  (T52-2 `B02`). Timestamps bring gaps.
- **QM10 and QM12** compare the refusals' names, as ruled at Stop 1. QM10 skips `RankOutOfRange`,
  which the Rust `Rank` cannot hold, and both need a fixture that reaches each refusal.
- **T60** waited on this ticket and places `InvalidRecordName` in `PublishRefusals`, between
  `RankOutOfRange` and `EqualRank`.
- **`quint/pachinko.qnt`:** the trigger comments that omitted `queue` (T52-2 `C01`) were
  fixed by the T47 follow-up merged at `5e1d6cb`.

## Open points

None is left open. How each one the ticket started with was settled:

- **How the Quint model carries a refusal's name:** the model names it (Stop 1, Q1).
- **Which ticket maps the name in a replay:** QM10 and QM12 (Stop 1, Q1b).
- **The base branch:** `quint-spec`, which holds `double/` and `quint/pachinko.qnt`.
- **The order of this ticket and T48:** T48 landed first, so `PublishRefusals` names
  `RankOutOfRange` before `EqualRank`.
- **The order of this ticket and T45:** T45 landed first. No action is refused for a caller
  that never joined.
- **The guarantees' names:** `PublishRefusals` and `LeaseActionRefusals`, as drafted.
- **A refusal and the clock:** T55 landed it. A refusal stamps nothing and leaves the latest
  time alone, and this ticket moves no clock read.
- **Whether an id never issued gets a catalog row:** it does, S115 (Stop 1, Q2).
- **Who draws `double/diagrams/unreachable-answers.svg`:** no script does. Its text was edited
  by hand, and step 9 says what changed.
