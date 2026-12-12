---
id: T43
title: "Decide the caller contract: what each action answers, the lease's id, and the named refusals and their order"
status: done
depends_on: []
parallel_with: []
branch: ticket/t43-caller-contract
estimated_size: L
---

# T43: Decide the caller contract: what each action answers, the lease's id, and the named refusals and their order

## Context

`docs/specs/pachinko.allium` says what each action does to the state and little about
what a caller gets back. A pull answers `Batch` or `NoPocketAvailable`; every other
trigger answers nothing. A `Lease` has no identity, though every ack, nack, renew and
release names its lease. A trigger no rule accepts is "rejected", and no rejection has a
name or a place in an order. The two implementations each filled those gaps their own
way: the Rust library and service (`crates/`) and the Python double (`double/`).

`double/SPEC-NOTES.md` records the gaps as findings 2, 3 and 5, resting on notes N05,
N11, N13, N15, N20, N21, N23 (its identity half), N24 and N32, and as what finding 1
left. The maintainer ruled on them on 2026-11-24. Some rulings are complete; others
leave points open. This ticket works out the whole caller contract: it drafts the
specification text, writes a decision record, stops for the maintainer's ruling on each
open point, and then creates the tickets that update the specification, the Rust, the
service, the Python double and the scenario catalog.

**This ticket changes no behaviour.** It does not edit
`docs/specs/pachinko.allium`, `crates/` or `double/` in any commit. Its deliverables
are a draft, a decision record, the maintainer's answers and follow-up ticket files.

Nothing in this ticket re-opens a ruling. A finding that a ruling is wrong goes to the
maintainer as a question, never into a draft that assumes otherwise.

### The rulings (all 2026-11-24, decided)

1. **Actions under a lease answer its `expires_at`** (finding 2; N13, N24). Every
   action that works under a lease and extends it answers the lease's `expires_at`:
   pull, renew, ack and nack. The maintainer's reason for ack and nack: they operate
   under the lease and implicitly renew it.
2. **A lease has an id in the specification** (finding 3; N05, N15, N23). The id is
   unique for the deployment's life, never reused, and exposed in the `Batch` and in
   the `Consuming` surface's lease view. **The id is a UUIDv7.**
3. **An ended lease may be forgotten** (what finding 1 left; N24). An implementation
   may forget an ended lease, since an id that matches no active lease is refused
   either way. This completes the ruling of 2026-11-20 that an ended lease is an
   implementation detail: the specification's letter still keeps every ended lease, and
   it is to say that one may be forgotten.
4. **The specification names its refusals and fixes the order they are checked**
   (finding 5; N11, N20, N21).

Three rulings of the same day belong to other tickets and bound this one:

- **Joining is dropped**, for publishers and for consumers
  (`tickets/T45-drop-joining.md`). A caller-supplied consumer id stays on pull, renew,
  ack, nack and release, accepted on first use. So `UnknownPublisher`,
  `UnknownConsumer` and the two already-joined refusals leave the contract; this ticket
  lists them as today's and leaves them out of the intended contract.
- **No claim without records** (`tickets/T46-no-claim-without-records.md`). A pull with
  a limit below 1 by a consumer with no lease claims no pocket and hands nothing;
  inside a held lease it still extends the lease with an empty batch. What that pull
  answers is decided here (open point 7) and landed by T46.
- **Starting a deployment is a rule** whose `requires` are the five config bounds
  (`tickets/T47-start-rule-and-config-bounds.md`). The name of its refusal is decided
  here (open point 8) and landed by T47.

What a tick reports (N33) is not this ticket's: `tickets/T42-clock-model.md` owns it.

### The open points

Each is an "Authorisation required" stop at step 5. The executor puts it to the
maintainer with the examples and options below and assumes no answer. The options are
suggestions for the question, not rulings.

1. **What a publish answers.** The specification: nothing. The double: nothing, by the
   maintainer's ruling of 2026-11-19, which stands until this point is ruled (N32). The
   Rust: one of four `PublishOutcome` values, one per rule or pair of rules, and the
   service sends them as `created`, `new_key`, `superseded`, `stale`. Examples to put,
   with pocket `pk` and key `k`:

   | The state before | The publish | The Rust answers | Rule |
   | --- | --- | --- | --- |
   | no pocket `pk` | `k` at rank 1 | `Created` | `PublishIntoNewPocket` |
   | `pk` exists, no `k` | `k` at rank 1 | `NewKey` | `PublishNewKey` |
   | `k` queued at rank 3 | rank 4 | `Superseded`; rank 3 is shed at once | `Supersede` |
   | `k` held at rank 3, nothing deferred | rank 4 | `Superseded`; nothing is shed | `DeferBehindHeldVersion` |
   | `k` stored at rank 3 | rank 1 | `Stale` | `DropStalePublish` |
   | `k` stored at rank 3 | rank 3 | refused, `EqualRank` | none |

   An ordinary supersede and a deferral share one answer: decision 0020's publish table
   records that "the maintainer chose `superseded` for it at step 1" (of T35), and a
   publisher cannot tell the two apart. Which outcome a publish that revives an idle or
   a parked pocket answers was not verified when this ticket was written; step 2 reads
   it in `crates/libpachinko/src/queue/publish.rs` and the store. Options: nothing, as
   the specification has it; the Rust's four; a deferral told apart from a supersede.
2. **What a release answers.** The specification and the double: nothing. The Rust:
   `(PocketFate, Lease)`, the pocket's fate (`Queued` under `ReleaseRequeuesPocket`,
   `Idle` under `ReleaseIdlesEmptyPocket`) and the lease as it ended; the service sends
   `{"pocket": "queued"}` or `{"pocket": "idle"}`. Examples: a lease holding `a`, acked,
   and `b`, unsettled, is released, `b` outlasts it, and the answer is `Queued`; with
   both acked and nothing deferred the pocket empties and the answer is `Idle`. Under
   ruling 3 the release's answer is the last a caller can be sure to see of the ended
   lease. Options: nothing; the pocket's fate; the fate and `ended_at`.
3. **Whether an ack or a nack tells a first mark from a repeat.** Ruling 1 gives both
   the lease's `expires_at`. The Rust's `SettleOutcome` is `Acked` or `Nacked`, "for
   the first mark and a repeat alike"; the service sends `{"outcome": "acked"}` and
   carries no `expires_at`. Example: `ack(k)` twice under one lease runs
   `AckMarksRecord`, then `AckRepeats`; both succeed, and only the first resets the
   pocket's `consecutive_expiries`. Options: `expires_at` alone; `expires_at` and the
   mark; `expires_at` and whether this was the first mark. The question for the
   maintainer is whether a consumer that retries after a lost answer needs to know.
4. **One lease refusal or two.** The double refuses with one, `LeaseFenced`, for a
   lease id that is absent, ended or another consumer's, "because the specification
   draws no line between the two `requires`" (N21). The Rust has two:
   `LeaseNotActive`, for a lease that has ended and one that never existed alike, and
   `LeaseNotYours`, for an active lease of another consumer; the service sends 409
   `lease_not_active` and 403 `lease_not_yours`. Ruling 3 bears on this: once an ended
   lease may be forgotten, no implementation can be required to tell an ended lease
   from an id never issued. Whether it also rules out telling "ended" from "another
   consumer's" is the executor's to work out and show: the second is asked only of an
   active lease, which is never forgotten. Example for the question: after `c1`
   releases lease `L`, `c2` renews `L`; before the release the Rust answers
   `LeaseNotYours`, after it `LeaseNotActive`, and the double answers `LeaseFenced`
   both times. A second refusal also tells a caller that an id it does not own is an
   active lease; say so.
5. **The check order.** Today, for an ack or a nack:
   - the double: the lease (`LeaseFenced`), then the record (`RecordNotHeld`), then the
     mark (`MarkConflict`); the unknown-consumer check runs before the outcome starts
     (N18, N22);
   - the Rust: `UnknownConsumer`, then `LeaseNotActive`, then `LeaseNotYours`, then
     `RecordNotHeld`, then `MarkConflict`;
   - the service, before any of those: the path's lease id parses (400 `bad_request`).

   Scenario S070 pins lease-before-record: an ack by a third consumer of a key the
   lease's pocket does not hold is a lease refusal, not "not held". Once joining is
   dropped the consumer check goes. The draft states an order for every trigger that
   can be refused, publish, pull and the start rule included, and the maintainer
   confirms it.
6. **How Allium states a named refusal.**
   `allium-skill-reference/allium/language-reference.md` says of `requires`: "If not
   met, the trigger is rejected", and, for an external stimulus trigger, "The action is
   rejected; caller receives an error". A search of that file when this ticket was
   written found no construct that names a rejection or orders the `requires` of rules
   that share a trigger. That is a search, not a reading: unverified until step 3 reads
   the reference in full. Candidates to weigh there, none of them chosen: a rule per
   refusal with a complementary guard that `ensures` a named outcome, as
   `PullFindsNoPocket` answers `NoPocketAvailable`; a `@guarantee` on the surface that
   names the refusals and their order in prose; a comment on each `requires`. A rule
   per refusal makes a refusal a rule that fires, which changes what
   `just plan-spec pachinko` obliges and must still let a refusal change nothing and
   read no clock (N28, scenario S085).
7. **What a pull with `limit <= 0` and no lease answers.** Today it claims a pocket and
   answers an empty batch (S031, S032; N19). Under the no-claim ruling it claims
   nothing. Its answer is open: `NoPocketAvailable`, which would be false when a pocket
   is queued; a new outcome; or a named refusal. `tickets/T46-no-claim-without-records.md`
   waits on this answer and its name. Note for the question:
   `docs/reference/http-api.md` tells a client that lost a batch to pull with
   `{"limit": 0}` to get its lease id back; that pull is inside a lease, which the
   ruling leaves as it is.
   The answer must also cover the neighbouring case, no lease, no pocket queued and
   `limit <= 0`: `PullFindsNoPocket` answers `NoPocketAvailable` there today, so if
   the first case becomes a refusal, the same call is refused or not depending on
   whether a pocket is queued, unless that rule changes too.
8. **The name of the start rule's refusal of a config outside its bounds.** Today the
   double raises `ConfigRefused`, naming every config invariant the config breaks, in
   the specification's order. The Rust's `ConfigError` has `MaxConsecutiveExpiriesZero`
   and `MaxPullBatchZero`, checked in that order and reporting the first; a negative
   TTL cannot be built at all (scenario S005 is a `compile_fail` doctest). To decide:
   one name or one per bound, and whether the refusal reports every broken bound or the
   first. `tickets/T47-start-rule-and-config-bounds.md` waits on this name.
9. **Where the UUIDv7's timestamp and random bits come from.** A UUIDv7 carries a
   millisecond timestamp and random bits (RFC 9562; the layout is stated here from
   memory and is unverified until step 3 reads the RFC). So an id draws on two effects,
   the clock and randomness. The points to put:
   - **The seam.** The library's `LeaseIds` trait is `fn next(&self) ->
     Result<LeaseId, LeaseIdError>`: it is given no time. The library has a `Clock`
     trait and no randomness trait. `AGENTS.md` names randomness among the effects a
     library reaches only through its own traits, and says a new kind of effect needs a
     decision record first. Either the id stays behind `LeaseIds`, and the source has to
     get the queue's `now` some way, or the library builds the id from `Clock` and a
     new randomness trait.
   - **The timestamp.** It should come from the specified `now`, the time the rule
     that grants the lease reads, not a second clock read. `tickets/T42-clock-model.md`
     decides what `now` is (it never decreases and may repeat); this ticket notes T42
     and does not wait on it. The draft says what a UUIDv7 needs from `now`, and what
     happens when two leases are granted at one `now`.
   - **"Never reused".** With random bits, uniqueness is a matter of probability unless
     something checks or counts. Today the Rust refuses a claim whose id is still
     active (`LeaseIdError::StillActive`) and a source with no id left
     (`LeaseIdError::Exhausted`); the draft says what becomes of both.
   - **Restart.** "Never reused" must survive a restart once a write-ahead log exists.
     No log exists today; the draft states what a UUIDv7 does and does not guarantee
     across a restart, so that the ticket that adds the log inherits a stated
     requirement.
   - **The text form.** Today a lease id is 128 bits sent as 32 lower-case hexadecimal
     digits, and the lease routes refuse any other form with 400. A UUID's usual text
     form is hyphenated. Which form the wire carries is put to the maintainer.
   - **In the specification.** How the module types the id, where it says "UUIDv7",
     and how it states "never reused" when an ended lease may be forgotten, so that an
     invariant over the leases that exist cannot say it.

### What exists today

Re-read each at step 2; these were true when the ticket was written.

What each trigger answers:

| Trigger | The specification | The double | The Rust library | The service |
| --- | --- | --- | --- | --- |
| publish | nothing; the surface names no outcome | nothing | `PublishOutcome`: `Created`, `NewKey`, `Superseded`, `Stale` | `{"outcome": ...}` with `created`, `new_key`, `superseded` or `stale` |
| pull | `Batch(consumer, lease, pocket, records)` or `NoPocketAvailable(consumer)` | `Batch` (consumer id, lease id, pocket key, records) or `NoPocketAvailable`; no expiry | `PullOutcome::Batch { lease, pocket_key, expires_at, records }` or `NoPocketAvailable` | a batch with `lease_id` and `expires_at`, or `{"outcome": "no_pocket"}` |
| renew | nothing; it ensures the new `expires_at` | nothing | the lease's `expires_at` | `{"expires_at": ...}` |
| ack, nack | nothing | nothing | `SettleOutcome`: `Acked` or `Nacked` | `{"outcome": "acked"}` or `"nacked"` |
| release | nothing | nothing | `(PocketFate, Lease)` | `{"pocket": "queued"}` or `"idle"` |
| the lease view | pocket key, `expires_at`, each held record's key, `held_rank`, `held_payload`, `mark`; no id | the same; no id | `LeaseView { pocket_key, expires_at, records }`; no id | the same three fields; no `lease_id` |

Today's refusals, by implementation. This is the inventory as built, apart from the
intended contract:

| Trigger | The double (`double/pachinko_double/refusals.py`) | The Rust (`crates/libpachinko/src/error.rs`) | The service (`docs/reference/http-api.md`) |
| --- | --- | --- | --- |
| making a queue | `ConfigRefused` | `ConfigError::MaxConsecutiveExpiriesZero`, `MaxPullBatchZero` | `ServeError::Config`; the service does not start |
| a join | `PublisherAlreadyJoined`, `ConsumerAlreadyJoined` | `JoinError::PublisherExists`, `ConsumerExists` | 409 `publisher_exists`, `consumer_exists` |
| publish | `UnknownPublisher`, `EqualRankRefused` | `PublishError::UnknownPublisher`, `EqualRank` | 404 `unknown_publisher`, 409 `equal_rank` |
| pull, lease view | `UnknownConsumer`; `PullRefused`, reached only from a hand-built state (N14) | `PullError::UnknownConsumer`; for a pull that claims, `PullError::LeaseId` over `LeaseIdError::Exhausted` or `StillActive` | 404 `unknown_consumer`; on a lease-id failure the queue's owner stops with `ServeError::LeaseIdsExhausted` |
| renew, release | `UnknownConsumer`, `LeaseFenced`; for release, `ReleaseRefused`, reached only from a hand-built state (N26) | `LeaseActionError::UnknownConsumer`, `LeaseNotActive`, `LeaseNotYours` | 404 `unknown_consumer`, 409 `lease_not_active`, 403 `lease_not_yours` |
| ack, nack | `UnknownConsumer`, `LeaseFenced`, `RecordNotHeld`, `MarkConflict` | as renew, then `RecordNotHeld`, `MarkConflict` | as renew, then 404 `record_not_held`, 409 `mark_conflict` |

The service also refuses a request for its shape (`bad_request`, `too_many_rows`,
`payload_too_large`, `body_too_large`, `request_timeout`, `not_ready`). Those are the
transport's and the specification names none of them; the draft says where that line
is.

The intended contract, once T45 has dropped joining, has no `UnknownPublisher`, no
`UnknownConsumer` and no already-joined refusal. What is left to name: the equal-rank
publish; the lease refusal or refusals; the record not held; the mark conflict; the
start rule's refusal (open point 8); the answer of open point 7 if it is a refusal; and
whatever the lease-id source may still refuse (open point 9). `PullRefused` and
`ReleaseRefused` stay the double's: the maintainer ruled on 2026-11-24 that the
`requires` they stand behind are restatements that cannot fail in a valid state.

Other facts:

- `entity Lease` has `pocket`, `consumer`, `status`, `granted_at`, `expires_at` and
  `ended_at`, and no id. `PullClaimsFrontPocket` names the lease in its `Batch` by a
  lookup, `Lease{pocket: pocket, consumer: consumer, status: active}`.
- The `Consuming` surface's `ActionsNameTheirLease` guarantee says an action "naming an
  ended lease is rejected rather than landing on a successor lease over the same
  pocket". The Publish comment and the Ack and nack comment each say "rejected" and
  name nothing.
- The Rust's shared guard, `authorise` in `crates/libpachinko/src/queue/renew.rs`,
  checks that the consumer has joined, then calls `check` in
  `crates/libpachinko/src/queue/leases.rs`: active, then the consumer's. `mark_held` in
  `crates/libpachinko/src/queue/settle.rs` then checks the record, then the mark, all
  before it reads the clock. The test `an_unknown_consumer_is_refused_before_any_lease_guard`
  in `crates/libpachinko/tests/queue/lease.rs` pins the first of those.
- The double's order is `_mark_refusal` in `double/pachinko_double/settle.py`.
- `LeaseId` in `crates/libpachinko/src/ids.rs` wraps a `u128` and prints as 32
  hexadecimal digits. The service's source, `EpochSerialLeaseIds` in
  `crates/pachinko/src/lease_ids.rs`, puts an epoch drawn once from the operating
  system's random source in the high 64 bits and a serial from 1 in the low 64.
  The double's `LeaseIds` protocol in `double/pachinko_double/effects.py` is
  `next_id() -> str`, and its `SequentialLeaseIds` gives `lease-1`, `lease-2`.
- Decision 0019 (`docs/decisions/0019-service-runtime-tokio-and-http.md`) has a "Lease
  ids" paragraph that fixes the epoch-and-serial source and the 32-digit form. The
  UUIDv7 ruling supersedes that paragraph. T45 (the join routes) and T42 (the lapse
  intent) each revise the same decision.
- Decision 0020 (`docs/decisions/0020-held-set-until-lease-ends.md`) holds the publish
  table quoted under open point 1 and names `MarkConflict`.
- `docs/decisions/README.md` says "The next decision is 0021". T40 and T42 each write a
  decision record too, so take the next free number when step 4 runs.
- T40 to T47 are the last ticket files; the follow-ups take the next free ids.
- The Python double, `double/`, and `double/SPEC-NOTES.md` are on the branch
  `build-python-double`. They were not on `main` when this ticket was written.

### Risks (`CONVENTIONS.md` §13)

- **A draft that lands.** The specification is the source of truth (`AGENTS.md`,
  invariant 1). A draft committed into `docs/specs/pachinko.allium` before its code
  makes the module and both implementations disagree. The draft lives in the decision
  record until a follow-up ticket lands it with its code.
- **An assumed answer.** Each open point looks small, and several have an obvious
  favourite in the Rust. Choosing one without the maintainer is the failure this
  ticket exists to prevent.
- **A new kind of effect.** A randomness trait in the library needs a decision record
  first (`AGENTS.md`). This ticket's record can be that record only if the maintainer
  rules for it at step 5.
- **Tickets that wait.** T46 and T47 cannot start until open points 7 and 8 are
  answered. If the other points stall, hand those two answers back first.
- **Three tickets, one decision.** T42, T45 and this ticket's follow-up each revise
  decision 0019. Whichever lands second re-reads the other's merged text.
- **A wire change.** A new lease-id form, new response fields and renamed error codes
  change the HTTP API. The follow-up tickets carry that; this one states it.
- **lychee and typos over `tickets/`.** The follow-up tickets and the hand-back notes
  write paths and test names as code spans, never as links.

## Goal

The maintainer has ruled on every open point above, with the examples in front of them.
A decision record states the caller contract: what each trigger answers, the lease's
id and where its parts come from, each named refusal, and the order the refusals are
checked, with the specification text that says so. Follow-up tickets exist that land
it in the specification, the Rust, the service, the double and the catalog, and T46 and
T47 have the two answers they wait on. No behaviour has changed.

## Non-goals

- No edit to `docs/specs/pachinko.allium`, `crates/` or `double/` in any commit.
- No ruling re-opened: the four above, the dropping of joining, no claim without
  records, the start rule.
- What a tick reports, and what `now` is: T42's.
- Dropping joining (T45), the `limit >= 1` rule (T46) and the start rule (T47)
  themselves.
- A write-ahead log or recovery. Open point 9 states a requirement for it and builds
  nothing.
- Authentication of a caller. A consumer id stays caller-supplied.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/decisions/<nnnn>-caller-contract.md` | new | The decision record: context, the rulings, the drafted specification text, each open point with its options and the maintainer's answer, the consequences, what would reopen it |
| `docs/manifest.yml`, `docs/decisions/README.md` | shared, own lines | The record's manifest entry and its row; the "next decision" sentence |
| `tickets/T<nn>-*.md` | new | The follow-up tickets step 6 creates; each that changes the specification carries the Quint model's conditional row and step, written out in full as step 6 says, whether or not this ticket's base holds `quint/pachinko.qnt` |
| `tickets/README.md` | shared, own lines | The follow-up rows and graph edges; T43's Status cell |
| `tickets/T43-caller-contract.md` | ticket | `status:` and hand-back notes |

## Steps

0. **The worktree and the baseline.** Ask the maintainer for the base branch: this
   ticket reads `double/`, which `main` may not hold. Create the branch and its
   worktree from that base (`CONVENTIONS.md` §11). Run `just initialize` (network,
   authorised by this step). Run `just check` before any edit and quote its last line
   as the baseline.
1. **The plan.** Use the `plan-change` skill. Read findings 1, 2, 3 and 5 of
   `double/SPEC-NOTES.md` and the nine notes named in Context, the whole of
   `docs/specs/pachinko.allium`, and decisions 0019 and 0020.
2. **Re-verify.** Re-read everything "What exists today" names and correct this
   ticket's tables in the hand-back where the code has moved. Settle the unverified
   fact of open point 1: which `PublishOutcome` a publish that revives an idle pocket
   and one that revives a parked pocket answers, from the code and a test that shows
   it.
3. **The sources.** Read `allium-skill-reference/allium/language-reference.md` in full
   for open point 6 and record, with the section read, whether Allium 3 has a
   construct for a named rejection or an order of checks. Read RFC 9562's UUID version
   7 sections (network, authorised by this step) and record the layout, what it says
   of ids made within one millisecond, and what it guarantees about uniqueness. Quote
   each source; a claim from memory stays marked unverified.
4. **The draft and the record.** Use the `spec-change` skill for the drafting and the
   `review-docs` skill for the page. Write the decision record at the next free
   number, with its `docs/manifest.yml` entry and `docs/decisions/README.md` row. It
   holds:
   - the four rulings, with dates and the maintainer's reasons as Context states them;
   - the drafted specification text for the ruled parts, as fenced excerpts: the
     `Lease` id, the `Batch` and lease view that expose it, `expires_at` as the answer
     of pull, renew, ack and nack, and that an ended lease may be forgotten;
   - for each open point, the options, a draft excerpt for each option where it changes
     the module, the examples, and what each option moves in the Rust, the service, the
     double and the catalog;
   - the two inventories, today's and the intended contract;
   - the status "proposed" until step 5.

   To show the excerpts are valid Allium, apply them to the module in the working
   tree, uncommitted, run `just check-specs` and `just analyse-specs`, quote both, save
   the diff under `ai_tmp/`, and restore the file with
   `git restore docs/specs/pachinko.allium`; that restore discards only this step's own
   draft and is authorised by this step. Where options conflict, check each in turn.
   Confirm `git status --short docs/specs` prints nothing before committing. Run
   `just check-docs`.

   **Adversarial review** (`CONVENTIONS.md` §14): the record against the rulings and
   the code. Does any excerpt or sentence assume an answer to an open point? Does the
   inventory match `refusals.py`, `error.rs` and the routes? Is every fact about Allium
   and UUIDv7 quoted from its source? Is each example true of the code?
5. **Authorisation required: the open points.** Put the nine open points to the
   maintainer, in Context's order, each with its examples, its options and the record's
   excerpt. Ask also how the follow-up work is to be cut into tickets (step 6 proposes
   a cut). Stop until the maintainer answers. Quote each answer in the hand-back,
   dated. If the answers come in parts, record open points 7 and 8 as soon as they are
   given, since T46 and T47 wait on them. An answer that names something outside these
   points is a new design: record it and stop again.
6. **The record, ruled, and the follow-up tickets.** Rewrite the record to state the
   decision, with each answer, its date and the options that lost. Then write the
   follow-up tickets, to `CONVENTIONS.md` §11 and §14 and shaped like
   `tickets/T39-decide-q2-q6.md`: self-contained, each restating the rulings and the
   answers it lands. Between them they cover:
   - the specification first (`AGENTS.md`, invariant 1), then the Rust library, with
     the double and `double/SPEC-NOTES.md` moving with the Rust;
   - the service: the HTTP API's responses, error codes and lease-id form,
     `docs/reference/http-api.md`, and the revision of decision 0019's "Lease ids"
     paragraph, noting that T42 and T45 revise the same decision;
   - the scenario catalog, `docs/reference/testing.md`: the rows that read an answer
     or a refusal (S053 and S070 among them) and the new obligations
     `just plan-spec pachinko` reports;
   - the removal of joining's refusals as T45's, not theirs; whichever of T45 and a
     follow-up lands second re-reads the other.

   Add each follow-up's row and edges to `tickets/README.md`. Tell the maintainer
   that T46 and T47 can now be given their answers; editing those two tickets is their
   owners' work unless the maintainer asks for it here.

   **The Quint model.** A Quint model derived from the specification,
   `quint/pachinko.qnt`, may exist when a follow-up runs, whether or not this ticket's
   base holds it. So each follow-up ticket that changes `docs/specs/pachinko.allium`
   carries the model's obligation, written out in full and conditional on the tree it
   lands on, at its base or after its closing merge or rebase, which its closing step
   reads again, doing the model's step again there if the merge brought in or
   changed the model, a mutant patch, the fixtures or a replay: a follow-up never
   cites a scratch path or this ticket for it. Its Files
   touched has one row, classed
   `shared, own lines, if the tree this ticket lands on holds quint/pachinko.qnt`, for
   `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`,
   `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`,
   `crates/libpachinko/tests/queue/walk/model/trace.rs` and
   `double/tests/test_replay.py`, each only where that tree holds it. Its steps have
   one, under the same condition, that says all of this in its own words: the model
   moves in the same change wherever it models what the ticket changes (the same-change
   rule in `AGENTS.md`, and the decision record under `docs/decisions/` that introduced
   the model); each mutant patch the edit breaks is re-cut, keeping its mutation and the
   property it names, and listed in the hand-back; if `quint/traces/` exists,
   `just quint-traces` regenerates it, and each replay that exists stays green, the
   Rust test in `just test` and `double/tests/test_replay.py` in `just python-double`,
   with a field or a step the model gained either mapped or added to that replay's own
   list of what it does not compare, beside the ticket that will map it, and a step
   only with the maintainer's answer on which ticket that is; then
   `just check-quint` runs, and
   `just verify-quint` if the recipe exists, the fixtures first because both gates fail
   on a model whose hash the fixtures do not record. The step names what the ticket
   touches in the model: every consumer action, what a step hands back (the model's
   `answer`), the lease's id and the named refusals; and in the two replays: how each
   maps a lease, what each compares of an answer, and the two rows of each replay's
   list that wait for this contract, a refusal's name and a lease id's value.
7. **Close.** Set `status: done` here and in `tickets/README.md`, and write the
   hand-back notes.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Does the
   ruled record say only what the maintainer answered? Is each follow-up ticket
   self-contained, and does any of them re-open a ruling or leave a part of the
   contract with no ticket? Then run `just check`.

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- The baseline `just check` line is quoted, headed by its commit.
- The hand-back records which facts of "What exists today" were re-verified and each
  correction, and settles the revive outcome of open point 1 with its evidence.
- The Allium and RFC 9562 findings are quoted from the sources, with the section read.
- A decision record exists, registered in `docs/manifest.yml` and
  `docs/decisions/README.md`, and `just check-docs` passes.
- Every drafted excerpt passed `just check-specs` and `just analyse-specs` when applied
  to the module, with the output quoted, and no commit on the branch changes
  `docs/specs/pachinko.allium`, `crates/` or `double/`.
- The maintainer's answer to each of the nine open points is quoted in the hand-back
  with its date, and nothing before step 5 chose an option.
- The record states, as decided: what each trigger answers; the lease's id, its
  sources and its text form; each named refusal; the check order for every trigger
  that can be refused; and how the module states a refusal.
- The answers T46 and T47 wait on are stated in the record under their own headings.
- Follow-up tickets exist for the specification, the Rust, the service, the double and
  the catalog, each with its row in `tickets/README.md`, and one of them revises
  decision 0019's "Lease ids" paragraph.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed
  back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed").
`<base>` is the base branch step 0 named.

```sh
set -o pipefail
just check-docs; echo "exit $?"
# positive control: the diff against the base is read and lists this ticket's files (exit 0)
git diff --name-only <base>...HEAD | rg -c '^(docs/decisions|tickets)/'; echo "exit $?"
# no behaviour changed. The diff is read into a file first, so a failed git read
# cannot pass as "no match": both lines must print "exit 0"
mkdir -p ai_tmp && git diff --name-only <base>...HEAD >| ai_tmp/t43-names.txt; echo "git diff: exit $?"
rg -n '^(docs/specs|crates|double)/' ai_tmp/t43-names.txt; [ "$?" -eq 1 ]; echo "exit $?"
# the record is registered: both must match (exit 0)
rg -c 'caller-contract' docs/manifest.yml docs/decisions/README.md; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $?"
```

## Hand-back notes

Written as the ticket runs. Steps 0 to 4 are below; steps 5 to 7 are added as they happen.

### Deltas from this ticket's text, by the maintainer's instruction (2026-12-07)

- **Base branch (step 0's question).** `origin/quint-spec` at `e3744d1`, which holds `double/`
  and `quint/pachinko.qnt`. Where this ticket or `CONVENTIONS.md` says `main`, read
  `quint-spec`. `<base>` in Verification is `origin/quint-spec`.
- **Numbers.** The decision record is 0025: 0024 is taken by a change in review, and 0026 and
  0027 are held for T42 and T45. Follow-up tickets take T50 to T54.
- **Reviewer.** The adversarial reviews use Codex with `-m gpt-6.2-sol` at high reasoning
  effort, in place of the model `CONVENTIONS.md` §14 prints. The command also takes
  `< /dev/null`, and `-o` names a last-message file that is then copied to the findings file,
  since a read-only Codex cannot write one.

### Baseline (step 0)

`just initialize` ran in this worktree and exited 0. Then, before any edit:

```text
# commit e3744d1
$ just check
...
All checks passed and the worktree is unchanged.
exit 0
```

### What exists today, re-verified (step 2)

Read at `e3744d1` by a read-only pass over `crates/`, `double/`, `docs/reference/http-api.md`,
`docs/reference/testing.md`, decisions 0019 and 0020 and `quint/pachinko.qnt`. Both tables of
"What exists today" hold cell by cell. Corrections and additions:

| This ticket says | At `e3744d1` |
| --- | --- |
| "`docs/decisions/README.md` says 'The next decision is 0021'" | It said 0024; records 0021 to 0023 exist. |
| "T40 to T47 are the last ticket files" | T48 and T49 exist. T48 has `depends_on: [T43, T44]` and waits on this ticket for the name, order and HTTP mapping of the refusal of a rank out of range, which the nine open points do not include. |
| `double/` and `double/SPEC-NOTES.md` are on `build-python-double` | Both are in this worktree; `main` still has neither. |
| Context: "A `Lease` has no identity" | An Allium entity has identity; what a `Lease` lacks is an id a caller can present. |
| making a queue, the service: "`ServeError::Config`; the service does not start" | Two paths. A flag that does not parse, a negative TTL among them, is `ServeError::Usage`; a zero count reaches the library's check and is `ServeError::Config`. |
| pull, the service: "the queue's owner stops with `ServeError::LeaseIdsExhausted`" | True, and the pull is never answered: its requester sees 503 `not_ready`, or 408 if its own deadline comes first. |
| pull, the service: "a batch with `lease_id` and `expires_at`" | The reply has `outcome: "batch"`, `lease_id`, `pocket_key`, `expires_at` and `records`. |
| publish, the service | The batch route answers one value per row, and an equal rank there is a fifth row value, `equal_rank`, inside a 200. |
| open point 4's example | It needs `c2` to have joined; until T45 lands a `c2` that never joined is answered `UnknownConsumer` both times. |
| open point 5: "the service, before any of those: the path's lease id parses" | It does precede every library check. In the lease handlers the body is decoded before the lease id is parsed; that is an inference from the handler signatures, not a run. The service's six codes are not one stage that always comes first: a 408 can replace a reply after the command was applied. |
| open point 5, the Rust's order, "all before it reads the clock" | True of every lease action. Not of publish: the Rust calls `now()` (`crates/libpachinko/src/queue/publish.rs` line 70) before it decides `EqualRank`, and that call moves the queue's held time. |
| open point 7: "Today it claims a pocket" | With a pocket queued. S031 and S032 both start with one. |
| open point 9: "Today the Rust refuses a claim whose id is still active" | True, and only that: a repeat of an ended lease's id is not caught, since the registry has forgotten the lease. A claim also draws its id (`queue/pull.rs` line 99) before it reads `now` (line 108). |

**The revive outcome of open point 1, settled.** `PublishOutcome` is chosen from the record
alone, before the pocket's status is read, so no outcome is specific to a revive. An idle
pocket has no record, so a publish that revives it answers `NewKey`. A parked pocket answers
`NewKey` for an absent key and `Superseded` for a stored key at a higher rank; a lower rank is
`Stale` and an equal rank is refused, and neither revives. The tests that show it, in
`crates/libpachinko/tests/queue/`, all green in the baseline run above:
`lease.rs`, `a_publish_revives_an_idle_pocket_at_the_back`; `expiry.rs`,
`three_consecutive_lapses_park_the_pocket_and_a_publish_revives_it`,
`a_supersede_revives_a_parked_pocket`,
`a_stale_publish_into_a_parked_pocket_leaves_it_parked_with_its_count` and
`an_equal_rank_publish_does_not_revive_a_parked_pocket`. Two corners have no named test: a key
the idle pocket held and lost, and any publish into a parked pocket with no records. Both
answer `NewKey` by a reading of the code; no test was added, since this ticket changes nothing
under `crates/`.

The planned replays this ticket's step 6 names (`crates/libpachinko/tests/queue/walk/replay.rs`,
`crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py`) do not
exist at `e3744d1`.

### The sources (step 3)

**Allium.** `allium-skill-reference/allium/language-reference.md` was read in full (2,224
lines), with the other files under `allium-skill-reference/`. Allium 3 has no construct that
names a rejection and none that orders checks. Section "Preconditions (requires)", line 820:
"Preconditions must be true for the rule to execute. If not met, the trigger is rejected."
Line 833: "For external stimulus triggers: The action is rejected; caller receives an error".
Section "Multiple rules for the same trigger", line 745: "If preconditions overlap such that
multiple rules could match simultaneously, this is a spec ambiguity."
`allium-skill-reference/allium/test-generation.md` line 132: "The language reference does not
formally define rule atomicity or evaluation order." The record's section "The sources" holds
the rest, and a fourth form the ticket did not list, one rule with a conditional `ensures`.

**RFC 9562.** Fetched from `https://www.rfc-editor.org/rfc/rfc9562.txt` and read raw: sections
4, 5.7, 6.1 to 6.4, 6.7 to 6.13 and 8. This ticket's statement of the layout holds. Section
5.7: "UUIDv7 values are created by allocating a Unix timestamp in milliseconds in the most
significant 48 bits and filling the remaining 74 bits, excluding the required version and
variant bits, with random bits for each new UUIDv7 generated to provide uniqueness as per
Section 6.9." Within one millisecond a counter is optional (sections 5.7 and 6.2). Uniqueness
of a random id is put as likelihood: section 6.9, "a low likelihood of collision". Two things
differ from what the ticket expected. Section 4 defines the hyphenated form and sets no case:
"the alphabetic characters may be all uppercase, all lowercase, or mixed case". And section 6.1
says "If other timestamp sources or a custom timestamp Epoch are required, UUIDv8 MUST be
used", beside "Implementations MAY alter the actual timestamp"; whether the queue's `now` is a
UUIDv7 timestamp is point 1 beside the nine in the record.

### The draft and the record (step 4)

`docs/decisions/0025-caller-contract.md`, status "proposed", registered in `docs/manifest.yml`
and `docs/decisions/README.md`. It chooses no option. Beside the nine open points it lists
seven more that the work found, each put as its own question.

Each excerpt is a variant of the module built by exact replacement. Each was copied over
`docs/specs/pachinko.allium`, both gates were run, and the module was restored with
`git restore docs/specs/pachinko.allium`. R is the ruled parts; every other variant sits on R.

```text
# commit 092e013, with uncommitted changes (the variant applied to the module)
$ just check-specs; just analyse-specs     (once for each variant)
R: check-specs exit 0; analyse-specs exit 0
I: check-specs exit 0; analyse-specs exit 0
A-E1: check-specs exit 0; analyse-specs exit 0
A-E2: check-specs exit 0; analyse-specs exit 0
A-I1: check-specs exit 0; analyse-specs exit 0
A-I2: check-specs exit 0; analyse-specs exit 0
B: check-specs exit 0; analyse-specs exit 0
C: check-specs exit 0; analyse-specs exit 0
D: check-specs exit 0; analyse-specs exit 0
P4: check-specs exit 0; analyse-specs exit 0
P5: check-specs exit 0; analyse-specs exit 0
Rel1: check-specs exit 0; analyse-specs exit 0
Rel2: check-specs exit 0; analyse-specs exit 0
M2: check-specs exit 0; analyse-specs exit 0
M3: check-specs exit 0; analyse-specs exit 0
M4: check-specs exit 0; analyse-specs exit 0
T46: check-specs exit 0; analyse-specs exit 0
L-none: check-specs exit 0; analyse-specs exit 0
L-new: check-specs exit 0; analyse-specs exit 0
L-new-q: check-specs exit 0; analyse-specs exit 0
L-ref: check-specs exit 0; analyse-specs exit 0
L-ref-q: check-specs exit 0; analyse-specs exit 0
L-gap: check-specs exit 0; analyse-specs exit 0
L-gap-q: check-specs exit 0; analyse-specs exit 0
S: check-specs exit 0; analyse-specs exit 0
S-all: check-specs exit 0; analyse-specs exit 0
S-first: check-specs exit 0; analyse-specs exit 0
S-each: check-specs exit 0; analyse-specs exit 0
S-every: check-specs exit 0; analyse-specs exit 0
U-value: check-specs exit 0; analyse-specs exit 0
U-seen: check-specs exit 0; analyse-specs exit 0
U-order: check-specs exit 0; analyse-specs exit 0
$ git status --short docs/specs; echo "exit $?"
exit 0
```

These lines are a rerun by the executing agent after the last review fix. The script that
copies a variant over the module stops if the variant is missing, if the copy fails, or if the
module then equals `HEAD`, so a pass cannot be the untouched module's.

For R the two recipes end `allium check: 1 specifications, no diagnostics and no findings.` and
`allium analyse: 1 specifications, no diagnostics and no findings.`

**What a green run shows.** Deliberate breaks, run through the same two recipes at the same
commit, showed that the gates fire: a syntax error and a rule listening for a trigger nothing
emits each failed both recipes (exit 1), and a `requires` on a field value nothing establishes
failed `just analyse-specs` (exit 1). The pinned checker reported nothing for overlapping
guards on one trigger, a rule that can never fire, a `.created()` missing a field, a bare
identifier in an emission, or a `when`-qualified field read with no `requires` guard. So the
runs above show that each excerpt parses and wires its triggers, and nothing about whether its
guards are disjoint. The record says so.

```text
# commit e3744d1, with uncommitted changes (the record and its registration)
$ just check-docs; echo "exit $?"
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 53 pages and 54 canonical topics.
exit 0
```

That quote is of the proposed record at step 4. The recipe was run again at the closing commit,
after the merge of the base and both review rounds of step 7; that run is quoted under "Close
(step 7)".

### Adversarial review T43-1 (step 4)

Harness and model: Codex, `gpt-6.2-sol`, high reasoning effort, read-only, two lenses in
parallel, two rounds. Triage and apply: one fresh-context subagent that was neither a reviewer
nor the executing agent, the only writer while it ran.

| Round | Lens | Findings | Verdicts |
| --- | --- | --- | --- |
| 1 | conformance | 14 (4 high, 8 medium, 2 low) | 12 valid, 2 valid in part (C-1, C-14) |
| 1 | breakage | 20 (7 high, 9 medium, 4 low) | 19 valid, 1 valid in part (B-6) |
| 2, over the fix diff | conformance | 11 (2 high, 7 medium, 2 low) | 10 valid, 1 valid in part (C2-11) |
| 2, over the fix diff | breakage | 13 (2 high, 8 medium, 3 low) | 13 valid |

No finding was judged invalid. What the valid high findings changed:

- **The by-id lease actions could not reach their refusals** (B-1, C-4): the surface still
  provided them for the consumer's own active leases alone. They are now provided for any id,
  and the record says the entity-bound forms cannot reach a refusal through the surface.
- **Forgetting too early** (B-2, C-2): the drafted comment now gives the permission only once
  the outcome that ends the lease is over, as the ruling of 2026-11-20 words it.
- **Random-only lease ids** (B-3, C-1, B2-2, C2-1): random bits with nothing kept cannot meet
  "never reused" as ruling 2 words it. The record no longer offers it as a peer option; the
  two options are a check against every id granted and ids that only rise, and whether
  ruling 2 is restated as a likelihood is point 6 beside the nine.
- **The monotone option's boundaries** (B-4): the counter continues within one encoded
  millisecond, and recovery restores a mark made durable before the id was exposed.
- **The start-rule scaffold** (B-5): its excerpts check the shape of guards alone, and the
  record says why no refusal on it is reachable from a valid state.
- **A rank out of range** (B-6, B2-1, C2-2): the transport-only branch is gone. T48's ruling of
  2026-12-05 has a refusal; its name, place and HTTP mapping are point 2 beside the nine.
- **A refused claim and the clock** (B-7): reading `now` before the id is built must not make a
  refused claim advance the queue's time.
- **The ack and nack answer** (C-3): the ruled excerpt now shows `expires_at` answered by all
  four mark rules.

C-1 and B-6 were valid in part because each proposed remedy would have chosen an option. C-14
and C2-11 (the record cites recipe results) were valid in part: the verbatim output is in
these notes, and the record keeps the statement of what each recipe reported, with its commit
and Allium version, as decision 0023 does. Nothing was handed back outside this ticket's
Files touched. What is valid and cannot be closed inside the record is under Open points.

After the last fix the checkpoint's commands were rerun: the gate runs and `just check-docs`
quoted above are those reruns.

Each verdict, with its reason in one line. `C-` and `B-` are round 1's conformance and breakage
findings, `C2-` and `B2-` round 2's. The reasons cite the record's lines as they stood at
that checkpoint, and scratch paths that are not committed.

| Finding | Severity | Verdict | Reason, in one line |
| --- | --- | --- | --- |
| C-1 | high | valid in part | The defect is real: option 9.2a said "never reused" "holds by likelihood" and listed `StillActive` as "the one check that can be made", without saying that this may not satisfy ruling 2. |
| C-2 | high | valid | `docs/specs/pachinko.allium:798-800` makes the lease's end and the rules that answer its `Freed` one outcome; those rules read `lease.pocket` (833, 848, 875, 885, 902, 925) and `lease.consumer` (916, 940) after `lease.status = ... |
| C-3 | high | valid | The ticket's step 4 (`:356-358`) asks for fenced excerpts of "`expires_at` as the answer of pull, renew, ack and nack". |
| C-4 | high | valid | `ai_tmp/t43/diffs/I.diff` keeps `for lease in leases:` round the by-id actions; `docs/specs/pachinko.allium:1153-1154` binds `leases` to the facing consumer's active leases; the reference's line 1785 calls `provides` ... |
| C-5 | medium | valid | Record `:364-367` said "Whatever a publish answers has a per-row form", which presumes an answer under 1a. |
| C-6 | medium | valid | Rel1 and Rel2 emit `lease: lease`, and the 6a and 6d refusals emit `lease: lease` to a caller that may not own it (`ai_tmp/t43/variants.py`, `head`, `D_NEW`). |
| C-7 | medium | valid | The ticket's third option (`:111-112`) is "`expires_at` and whether this was the first mark"; the record's 3c added the mark to it. |
| C-8 | medium | valid | Point 5's publish row called the equal rank "the one refusal a publish has" while "Points found beside the nine" left a rank out of range open. |
| C-9 | medium | valid | `ai_tmp/t43/diffs/C.diff` edits `AckMarksRecord` and two comments only; `D.diff` folds the two Ack rules only. |
| C-10 | medium | valid | Point 7 had a table and no excerpt; `ai_tmp/t43/diffs/L-none.diff` reuses `NoPocketAvailable`, so 7a needs no new variant, against the record's summary; `docs/specs/pachinko.allium:1188-1189` promises "an empty batch, not an ... |
| C-11 | medium | valid | The ticket (`:170-172`) asks two things, the name and what is reported; the record removed "a name per bound, every broken bound". |
| C-12 | medium | valid | Record `:629-630` made reading `now` first unconditional while point 1 beside the nine asks whether that `now` is a UUIDv7 timestamp at all; `:681` and `:684` disagree on upper case; the reference's line 1251 makes a black box ... |
| C-13 | low | valid | The ticket's ruling 3 (`:48-50`) ends "the specification's letter still keeps every ended lease, and it is to say that one may be forgotten", and its no-claim bullet (`:62`) says "claims no pocket and hands nothing". |
| C-14 | low | valid in part | Decision records here do state what a recipe reported ([decision 0023] `:251-252`, `:264-265`), and `tickets/CONVENTIONS.md:746-748` binds tickets, not records, so the record may keep such statements. |
| B-1 | high | valid | As C-4. |
| B-2 | high | valid | As C-2: `docs/specs/pachinko.allium:678`, `:682`, `:833`, `:739-743`. |
| B-3 | high | valid | As C-1. |
| B-4 | high | valid | `ai_tmp/t43/diffs/U-order.diff` passes `queue.last_lease_id` to `new_lease_id` and the record's excerpt omitted it and showed the invariant alone; `l.id <= queue.last_lease_id` does not by itself forbid a new lease taking a ... |
| B-5 | high | valid | `ai_tmp/t43/specs/S-one.allium:92-94` keeps `given { queue: Queue }` and the five config invariants stay, so a state with a broken bound is not a valid state and no refusal rule on the scaffold can fire from one. |
| B-6 | high | valid in part | The dated ruling in `tickets/T48-bound-rank-to-signed-64-bit.md:20-30` (2026-12-05) bounds a rank and leaves to T43 "the name, check order and HTTP mapping of the refusal of an out-of-range rank": it presumes a refusal the ... |
| B-7 | high | valid | `crates/libpachinko/src/queue.rs:276-279`: `now()` moves `latest`. |
| B-8 | medium | valid | `docs/specs/pachinko.allium:185` declares `mark ... when status = held`; the reference's line 456: "Accessing a `when`-qualified field without a `requires` guard narrowing to a qualifying state is an error". |
| B-9 | medium | valid | As C-9; the D count of 228 is for folding the two Ack rules alone. |
| B-10 | medium | valid | The reference's line 946: "enum literals if the parameter has a declared type on the receiving rule" and "Bare identifiers that resolve to neither a binding nor an enum literal are a checker warning". |
| B-11 | medium | valid | `S-one` emitted `ConfigRefused(operator: operator)` only. |
| B-12 | medium | valid | `docs/reference/http-api.md:219-225`: a command already sent "is not withdrawn" and "a 408 can come before the command reaches the owner". |
| B-13 | medium | valid | As C-10. |
| B-14 | medium | valid | `rfc9562.txt:1369-1379` (section 6.2, "Monotonic Error Checking"), `:1387-1391` (section 6.3, stable storage "with UUIDv6 and UUIDv7"), `:1651-1653` (section 6.9, reseeding). |
| B-15 | medium | valid | Record `:681` ("the routes refuse any other") against `:684-685` ("Whether the routes accept upper case under 9.3a is part of the answer"). |
| B-16 | medium | valid | `crates/pachinko/src/config.rs:119` (`config.queue.check()?`), `:297-302` and the test at `:512-515` (`--lease-ttl-ms -1` is `ServeError::Usage`), `:554-563` (a zero count is `ServeError::Config`), `:524-527` (a negative count ... |
| B-17 | low | valid | `double/pachinko_double/pull.py:71-75` (`NoPocketAvailable.consumer`); `consuming.py:29-50` (`pocket`; `key`, `held_rank`, `held_payload`, `mark`); `crates/libpachinko/src/ids.rs:256-265` (`key`, `rank`, `payload`, `mark`); ... |
| B-18 | low | valid | `crates/pachinko/src/actor.rs:515-519` and `http.rs:315-319` (the requester sees 503 `not_ready`); `double/pachinko_double/settle.py:216-226` (`ReleaseRefused` after fencing); `crates/libpachinko/src/queue/renew.rs:167-170` ... |
| B-19 | low | valid | The reference's line 275: "Entities have identity, lifecycle and rules that govern them"; line 1184: "In `ensures` clauses, `not exists` asserts that an entity has been removed from the system". |
| B-20 | low | valid | `docs/decisions/0019-service-runtime-tokio-and-http.md:77-81`: the paragraph's last sentence, "An ended lease leaves the active registry", agrees with ruling 3, and its 32-digit form stands under one text-form option. |
| C2-1 | high | valid | Ruling 2 (`tickets/T43-caller-contract.md:43-45`) says "unique for the deployment's life, never reused". |
| C2-2 | high | valid | The dated bullet (`tickets/T48-bound-rank-to-signed-64-bit.md:26-30`) makes T48 wait "for the name, check order and HTTP mapping of the refusal of an out-of-range rank": that a refusal exists is ruled and three things are open. |
| C2-3 | medium | valid | Both seam rows hand the rule's `now` to the generator, and point 1 beside the nine asks whether that `now` is a UUIDv7 timestamp; nothing said what happens on "no". |
| C2-4 | medium | valid | Record `:518-519`: 1b said "The Rust and the service stay" and 1c promised "a sixth row value on the batch route", while the paragraph below leaves the batch mapping open. |
| C2-5 | medium | valid | `double/tests/test_settle.py:139`: `self.assertIsNone(queue.release("c1", lease_id))`. |
| C2-6 | medium | valid | `crates/pachinko/src/http/leases.rs:82-84` sends `outcome`; `double/tests/test_ack_nack.py:206-207` asserts `None` for both replies of S084. |
| C2-7 | medium | valid | The reference's line 456 asks for a `requires` guard, and a rule whose refusals are branches cannot put the record's state behind one; the 6d draft binds a `Lease` and was drafted on Ack alone; 6c was drafted on ... |
| C2-8 | medium | valid | `double/pachinko_double/pull.py:241-242`: the Pull table's fallback is `PullRefused(trigger.consumer)`. |
| C2-9 | medium | valid | `ai_tmp/review/T43-1/variants-after-round1.py`, `S_ALL`: `broken_bounds()` took no input. 8d had no excerpt. |
| C2-10 | low | valid | `crates/libpachinko/tests/queue/expiry.rs:603-613`: the `LeaseNotActive` assertion at line 612 is in the helper `tick_then_refused`, called by the tests of S066 (renew, release) and S067 (ack), not by S063's test (`:552`). |
| C2-11 | low | valid in part | As C-14 in round 1, and nothing new is seen: decision 0023 states recipe results the same way and the record names the commit, "uncommitted" and the Allium version. |
| B2-1 | high | valid | As C2-2. |
| B2-2 | high | valid | As C2-1. |
| B2-3 | medium | valid | `ai_tmp/t43/specs/A-I2.allium:734-737`: `requires: exists lease`, then `requires: lease.status = active`, then `let record = Record{pocket: lease.pocket, ...}`. |
| B2-4 | medium | valid | `ai_tmp/t43/specs/U-order.allium` and `U-seen.allium` keep `given { queue: Queue }` and give the new field no first value; a queue whose `last_lease_id` is the largest number, or whose set already holds ids, meets both invariants. |
| B2-5 | medium | valid | `U-seen` tests membership in a `Set<String>`; under the either-case text form two spellings are one id (`rfc9562.txt:387-388`). |
| B2-6 | medium | valid | `rfc9562.txt:1358-1366`: the counter is re-initialised only when the current timestamp "is greater than the previous timestamp". |
| B2-7 | medium | valid | The drafted comment said "every rule that names a lease requires it to be active"; `ai_tmp/t43/specs/A-E2.allium` has refusal rules with `requires: lease.status != active`. |
| B2-8 | medium | valid | Record `:993-997` (the per-option table merged 7b with 7c and 7d with 7e) and `:699-702` ("so is a limit below 1 if option 7d or 7e is ruled"). |
| B2-9 | medium | valid | `tickets/T47-start-rule-and-config-bounds.md:39-40`: "The rule's `requires` are the five config bounds, and the rule creates the Queue." The record said what the rule creates is T47's. |
| B2-10 | medium | valid | As C2-9; `docs/reference/testing.md:202` gives S005 to the `compile_fail` doctest. |
| B2-11 | low | valid | As C2-10. |
| B2-12 | low | valid | `crates/pachinko/src/actor.rs:515-519` (never answered); `http.rs:315-319` (`Stopped` is `NotReady`); `docs/reference/http-api.md:217-219`: "Every route but `/healthz` and `/readyz` is bounded" and a handler still running at ... |
| B2-13 | low | valid | `docs/reference/http-api.md:50-53`: a batch is `outcome: "batch"`, `lease_id`, `pocket_key`, `expires_at`, `records`. |

One line of the summary above has since moved. "Recovery restores a mark made durable before
the id was exposed" (B-4) was true of the record after T43-1. Review T43-2's second round
reduced the record's two passages on a restart to the requirement a write-ahead log inherits,
with no mechanism (C2-4, B2-3).

### The maintainer's answers (step 5)

Asked through the question dialog, with an overview page beside it. Each selection is quoted as
given. "(Recommended)" marks the executor's suggestion in the dialog; the record itself
recommended nothing.

| Point | Date | The maintainer's answer |
| --- | --- | --- |
| The object-storage note: does it belong in T43? | 2026-12-07 | "A ticket of its own (Recommended)" |
| Open point 1, what a publish answers | 2026-12-07 | "1b. The Rust's four (Recommended)" |
| Open point 2, what a release answers | 2026-12-07 | "2b. The pocket's fate (Recommended)" |
| Open point 3, an ack or a nack and a first mark or a repeat | 2026-12-07 | "3a. expires_at alone (Recommended)" |
| Open point 4, one lease refusal or two | 2026-12-07 | Not ruled at the first asking. The maintainer answered: "/show-me  via visuals and diagrams that will provide greater context and impart better understanding more effectively." Asked again with diagrams; see below. |
| Open point 4, asked again with four diagrams | 2026-12-07 | Not ruled. The maintainer answered: "/show-me  using diagrams and visuals that will effectively impart understanding and drive towards alignment. Also request advice from Neon (`agy`), ensure that we are aligned with encoded intent from the Quint specs, decisions, and other sources." The remaining questions wait for a page of diagrams and for that advice. |
| Open point 5, the check order | 2026-12-07 | "Confirm as drafted (Recommended)" |
| Open point 6, how Allium states a named refusal | 2026-12-07 | "6b. A guarantee per surface (Recommended)" |
| Open point 6, how an action names its lease | 2026-12-07 | "By id, looked up (Recommended)" |
| Open point 4, asked a third time, with the diagrams and Neon's advice | 2026-12-07 | "4b. Two refusals (Recommended)" |
| Open point 7, first of two: what kind of answer a pull with a limit below 1 and no lease gets | 2026-12-07 | "A new outcome (7b or 7c) (Recommended)" |
| Open point 7, second of two: does that answer depend on whether a pocket is queued | 2026-12-07 | "The same whatever is queued (Recommended)" |
| Open point 8, the start rule's refusal | 2026-12-07 | "8a. One name, every broken bound (Recommended)" |
| Beside the nine, point 6: does ruling 2 stand as worded | 2026-12-07 | Not ruled at the first asking. The maintainer answered: "/show-me  using diagrams and visuals that will effectively impart understanding and drive towards alignment." Asked again with more diagrams; see below. |
| Beside the nine, point 1: is the queue's `now` a UUIDv7 timestamp | 2026-12-07 | "Yes: the id's timestamp is `now` (Recommended)" |
| Open point 9, the seam | 2026-12-07 | "9.1a. Behind LeaseIds, handed `now` (Recommended)" |
| Open point 9, "never reused": a check or a count | 2026-12-07 | "9.2b. A count: ids only rise (Recommended)" |
| Beside the nine, point 6, asked again with five diagrams | 2026-12-07 | "Stands as worded (Recommended)" |
| Open point 9, the text form | 2026-12-07 | "9.3a. Hyphenated, lower case only (Recommended)" |
| Beside the nine, point 2: the wire's answer for a rank out of range | 2026-12-07 | "The wire stays 400 bad_request (Recommended)" |
| Beside the nine, point 3: what a refusal carries | 2026-12-07 | "The name and what was sent (Recommended)" |
| Beside the nine, point 7: where the module says "may be forgotten" | 2026-12-07 | "A comment on entity Lease (Recommended)" |
| Beside the nine, point 4: which ticket fixes the Rust's clock read on a refused publish. Option 1 was "Leave it to T42's follow-up (Recommended)" | 2026-12-07 | "option 1. leave it to t42, but be sure to add a dated note to t42." |
| Beside the nine, point 5: the lease's id in a release's answer. Option 2 was "Release: the fate and the id" | 2026-12-07 | "Maybe option 2, because the lease could be useful for debug[g]ing (e.g. when added to logs/traces)." The bracketed letter is the executor's: the answer was typed with one "g", which the spelling gate refuses. |
| How the follow-up work is cut into tickets | 2026-12-07 | "Three by theme (Recommended)" |

The answer to point 4 asks for a dated note in T42's ticket. It is added under "The other
tickets" in `tickets/T42-clock-model.md`, in the commit that records the answer. T42 is being
worked in its own worktree at the same time, so its branch does not have the note until this
one merges or the note is carried over.

The answer to point 5 begins "Maybe", so it is taken as a leaning and not yet as a ruling. It
is asked again in the second pass, as a question of its own.

**The second pass.** The first pass left names, wire forms and loose ends that the record has
to state as decided. They were put the same way: a figure for each on the same scratch page,
and a second read by Neon (`gemini-4-neon-high`, through `agy`, files only) of each question
against the intent already encoded, quoted in the question. Its quotations were checked against
the files before use.

| Point | Date | The maintainer's answer |
| --- | --- | --- |
| The names of the six refusals that exist today: `LeaseNotActive`, `LeaseNotYours`, `EqualRank`, `RecordNotHeld`, `MarkConflict`, `ConfigRefused` | 2026-12-07 | "Confirm all six (Recommended)" |
| The name of the refusal of a rank out of range | 2026-12-07 | "RankOutOfRange (Recommended)" |
| The name and wire value of open point 7's new pull outcome | 2026-12-07 | "NothingClaimed, nothing_claimed (Recommended)" |
| The names of the answers in the module: `Published`, `Renewed`, `Marked`, `Released` | 2026-12-07 | "Confirm the four (Recommended)" |
| What a release answers, asked again. It replaces the leaning recorded above for point 5 beside the nine | 2026-12-07 | "The fate and the lease's id (Recommended)" |
| What a reply repeats of what the caller sent. The rule put: in the module an answer or a refusal names the caller and the arguments it answers; the Rust's return value and the wire's reply need not repeat what the caller sent, and never add what the module does not name | 2026-12-07 | "Confirm the rule (Recommended)" |
| A claim whose id cannot be accepted. The options were (a) a defect and not the contract, recommended; (b) a named refusal of pull; (c) the generator steps its timestamp ahead | 2026-12-07 | "(c) The generator steps ahead" |
| The type of the lease's id in the module | 2026-12-07 | "Integer (Recommended)" |
| The wire, as one table of nine rows, set out below | 2026-12-07 | "Confirm; the outcome field goes (Recommended)" |
| Seven consequences the record states without a question each, set out below | 2026-12-07 | "Confirm all seven (Recommended)" |

The answer (c) was not the one suggested, and its option said what it costs: "The source never
fails: it stamps the id later than `now`, which RFC 9562 section 6.2 allows. The id's timestamp
parts from granted_at, against your answer today." So it qualifies the answer to point 1 beside
the nine. Read together: the id's timestamp is the claim's `now`, and never a second clock
read; where no id stamped `now` would be above the last id granted, the id is stamped later,
and `granted_at` stays `now`. The executor's reading of what that leaves is put back to the
maintainer as one item of the list of stated consequences, before the record relies on it: a
source that still hands back an id that is not above the last has broken its contract, which
is a defect of the deployment and never a refusal.

The nine rows of the wire table, as the question put them:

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

The seven consequences, as the question put them:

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

Neon's second read checked three of the seven and corrected two (the unknown-consumer check in
item 2; the value and the owning ticket in item 3). It also found that a consequence the
executor had meant to state, that the module's `Batch` keeps its consumer, was a decision not
yet made; it became the question on what a reply repeats.

The two answers to open point 7 together are option 7b: a new outcome, the same whether or not a
pocket is queued.

From the third asking of open point 4 on, each question carried a page of diagrams
(`ai_tmp/t43/stop5-visual.html`, scratch, not committed) and, at the maintainer's request, the
advice of a second model on which option best fits the intent the decisions, the specification
and the Quint model already encode: Neon, `gemini-4-neon-high`, run headless through `agy` in
plan mode, reading files only. It found no conflict between the seven answers given before it
was asked and that intent. Its advice was quoted in each question under the words "NEON ON
ENCODED INTENT"; the executor checked the quotations it used against the files. One detail did
not check out and is not relied on: Neon dated the comment on `entity SupersededRecord` to
2026-11-24, and that comment carries no date. The comment itself is there, an entity's
clarification that is not a caller guarantee, which is what the advice on "may be forgotten"
rested on.

The options the second pass put, for each question that had more than a confirmation, with the
one chosen first:

- The start rule's refusal, within the six names: `ConfigRefused`; `ConfigOutOfBounds`;
  `InvalidConfig`.
- The rank refusal: `RankOutOfRange`; `RankRefused`; `InvalidRank`.
- The new pull outcome: `NothingClaimed`, wire `nothing_claimed`; `NothingAsked`, wire
  `nothing_asked`; `NoLease`, wire `no_lease`.
- The answers' names: the four with `Marked` for an ack and a nack alike, whose option read
  "Published, Renewed, Marked, Released, with the six lower-case values as declared enums.";
  or `Acked` and `Nacked` in place of `Marked`.
- What a release answers: the fate and the lease's id; the fate alone; the fate and the whole
  ended lease.
- What a reply repeats: the rule as put; replies repeat everything the module's answer names;
  the module's answers stop naming what the caller sent.
- The id's type: `Integer`; `String`; a `value LeaseId`.
- The wire table: confirmed with the `outcome` field gone; confirmed with it kept; a row wrong.

The scratch page showed the first of the seven consequences with three clauses the question's
text did not carry: that the stepping happens when "the clock is behind the last id's
timestamp, or the counter for that millisecond is full"; that "Stepping an id's timestamp does
not advance the queue's time"; and that "the library's check catches" a source that hands back
an id not above the last. The record quotes the question's text. The three clauses are the
executor's reading, and the lease-id ticket states them as such.

### The record, ruled, and the follow-up tickets (step 6)

**The record.** `docs/decisions/0025-caller-contract.md` now states the decision: each answer
quoted with its date under the point it belongs to, the options that lost, the contract by
trigger, each named refusal and the check order, how the module states an answer and a refusal,
the lease's id with its sources and text form, the wire, and the answers T46, T47 and T48 wait
on under their own headings. "What exists today" and "The sources" are kept. A subagent
rewrote it from the answers above; the executor read its report and the sections that state
the contract.

Its specification text is one variant of the module, `ruled`, composed from the step-4
variants and gated whole by the fail-closed script of step 4. It was gated first at `1fdeee1`,
on the module of the base as this ticket branched from it. The base then moved (see "The
merge" below), so the variant was rebuilt on the merged module and gated again. Rerun by the
executor at the closing commit, after the last fix of step 7:

```text
# commit 94efe8e (the variant copied over the module, both gates run, the module restored)
$ PATH="$HOME/.cargo/bin:$PATH" sh ai_tmp/t43/gate-runs.sh ruled; echo "script exit $?"
ruled: check-specs exit 0; analyse-specs exit 0
git status --short docs/specs: exit 0 (nothing printed above means clean)
script exit 0
$ git status --short docs/specs; echo "docs/specs status exit $?"
docs/specs status exit 0
```

The two outputs end `allium check: 1 specifications, no diagnostics and no findings.` and
`allium analyse: 1 specifications, no diagnostics and no findings.` The record's nine `diff`
blocks equal the variant's difference from the module, every line, compared by script at
`94efe8e`. The planner counts 259 obligations for the variant against the merged module's 242,
17 more and none fewer (255 against 238 before the merge); the record lists them by position,
since the planner numbers a rule's `rule-failure` ids by the place of each `requires`.

What the green run does not show, which the record says in its own section: the pinned
checker does not check the value after an enum's name, and the language reference does not
define the spelling `PublishOutcome.created` that the draft uses so that the two declared
enums are referenced. Two probes through the same script, at `1fdeee1`: the draft with the six
values written bare and the enums declared fails `just check-specs`
(`allium.definition.unused`), and the draft with `PublishOutcome.nonsense` passes. The form is
left to T51, which tries the forms and puts them to the maintainer if none is both a declared
enum and defined by the reference.

Corrections of fact made in the rewrite, each against its source: option 9.1b would have needed
no new decision record, since decision 0003 names randomness among its six effects ("A trait
for one of the six named effects is this decision applied, not a reopening of it"); the id's
timestamp is no longer said to equal `granted_at`; the batch route is no longer an open
sub-question. The ticket writers then re-verified the record against the tree at `1001fc2` and
found it loose or incomplete in nine places, which a third subagent corrected: what a refusal
and the clock is said to be (the drafted guarantees say a refused action "changes nothing";
whether a refusal may read the clock stays T42's), the tests that read the ended `Lease` a
release stops returning, `renew` and the batch's `expires_at` in the double, the owner of the
Vocabulary entry for a batch, which `requires` renumbers which obligation tags, decision 0022's
sentence and counts that T50 makes stale, what the new check catches that `StillActive` does
not, and the owner of the double's reading of ended leases.

**The follow-up tickets.** One subagent each, from the committed record and a shared brief;
the executor read each writer's report and settled the seams between them.

| Ticket | Lands | Stops it has for the maintainer |
| --- | --- | --- |
| `tickets/T50-lease-id.md` | the lease's id through every layer, and the revision of decision 0019's "Lease ids" paragraph | in every run: the two cases no answer covers (the end of the ids, a `now` past 48 bits), whether the library checks that an id it is handed is a version 7 UUID, and what holds across a restart with no log. Before a counter layout gives up what today's random bits give (a first id that cannot be predicted before any id of the run is seen, ids that differ between two runs with no log unless two draws collide, a refusal to start when the random source fails), steps its timestamp while a higher value is left at the one it leaves, or changes the record. Push and pull request |
| `tickets/T51-answers.md` | `Published`, `Renewed`, `Marked`, `Released`, the batch's `expires_at`, wire rows 1, 2 and 9 | the form of the six values if none is both a declared enum and defined by the reference; which arguments an answer or a refusal names, the caller aside, and whether the guarantees' sentence on what a refusal tells stands under a narrower reading; what the tests of a released lease rest on once a release no longer returns it, and whether `LeaseStatus::Released` stays public; push and pull request |
| `tickets/T52-refusals.md` | the two guarantees and their order, lease actions by id, the double's names, what a refusal carries | how the Quint model carries a refusal's name; whether an id never issued gets a catalog row of its own; T51's answer on which arguments an answer names and on that sentence, if T51's hand-back holds none; push and pull request |
| `tickets/T53-pockets-as-object-storage.md` | nothing: it explores the maintainer's note | which reading of the note is meant; the options; push and pull request |

T54 was held for this set and is unused. Each of T50 to T52 carries the Quint model's
conditional row and step written out in full. The rows and edges are in `tickets/README.md`.
Step 6 of this ticket has each follow-up say that "both gates fail on a model whose hash the
fixtures do not record". That is true of a tree that holds fixtures and a gate that reads
them. At this tree `just check-quint` typechecks the model, `just verify-quint` runs its
properties, witnesses and mutants, and no `quint-traces` recipe exists; T50, T51 and T52 say
so and look for the recipe before they run it.

**For the maintainer: the tickets that waited.** T46, T47 and T48 can now be given their
answers; each is under its own heading in the record. Editing those tickets is their owners'
work and was not done here. Their texts predate the record, and review T43-2 found what each
owner has to take up. The record states each as a fact under the ticket's heading.

- **T46** (`tickets/T46-no-claim-without-records.md`). Its step 4 names
  `requires: limit >= 1` for `PullClaimsFrontPocket` alone; the record gives the same line to
  `PullFindsNoPocket`, without which a zero-limit pull with no lease and nothing queued
  matches two rules. No step tests that pull or gives it a catalog row. `loadgen/` is not in
  its Files touched: `loadgen/src/probe.rs` pulls with a limit of 0 and no lease in two
  places, and `Client::pull` in `loadgen/src/client.rs` accepts two outcomes only. Nor is
  `double/tests/test_coverage.py`, whose `RULE_COUNT` and `SCENARIO_COUNT` a new rule and a
  new row move. If T46 lands after T51 it brings `NothingClaimed` in line with T51's answer on
  which arguments an answer names.
- **T47** (`tickets/T47-start-rule-and-config-bounds.md`). It does not mention
  `last_lease_id`, whose first value, 0, the start rule owes when T50 has landed first. Its own
  questions on the surface and on the TTL bounds decide where `ConfigRefused` is stated and
  what the Rust reports; the bounds' names are its rule's.
- **T48** (`tickets/T48-bound-rank-to-signed-64-bit.md`). It still says T43's inventory "does
  not yet list an out-of-range rank refusal". Wire row 6 puts the rank refusal before the
  unknown-publisher check while joining exists, so its conditional row for
  `double/pachinko_double/queue.py` applies, and its steps and acceptance do not yet name that
  order.
- **T45** (`tickets/T45-drop-joining.md`). By the confirmed rule an answer names the caller, so
  `Published` names the publisher while `Publish` takes one. If T51 lands first, T45 takes the
  publisher out of the five `Published` emissions and the Quint model's `Published` with the
  trigger's argument. T45's Non-goals say "no change to what an action answers", and its Files
  touched name the trigger and not the emissions.

**For the maintainer: what a follow-up will ask, which an answer now would save.** None of
these is ruled, and no document here decides one.

- Which arguments an answer or a refusal names, the caller aside: every argument of the
  trigger, or those that tell which action is answered. T51 asks at its step 3; T46 and T52
  land lists that depend on it.
- What the library checks of an id it is handed: its version and variant as a UUIDv7, or the
  order alone. Wire row 8 holds only while no lease has an id that is not a version 7 UUID.
  T50 asks in every run.
- What holds across a restart with no log. Nothing restores the last id until a write-ahead
  log exists, so across such a restart "never reused" rests on what the source does; today
  that is an epoch drawn from the random source at start. T50 asks.
- The end of the ids, and a `now` past 48 bits. T50 asks in every run.
- When a layout may step an id's timestamp: the confirmed words are "where no id stamped `now`
  would be above the last id", and a layout that steps as soon as its counter is full steps
  sooner. T50 asks only if the layout it chooses does that.
- What the double carries of what the caller sent: the lease's id in its release (T51 has it
  carry the id, as its own reading), and the publisher in its refusals while joining exists.
- A claim that fails after reading `now`: T50 leaves the queue's held time alone, as today.
  Whether it may move it is T42's.

**The merge.** While this ticket was at its Stop the base, `origin/quint-spec`, moved from
`e3744d1` to `a964e7a`: T49 landed, which scopes `Pocket.position` to queued and leased pockets
in the module, the Quint model, the library and the double, and decision 0024 landed. The base
was merged in at `2c55524` (`git fetch origin`, network, authorised by `CONVENTIONS.md` §11
before a push is asked for). Three files conflicted, each in this ticket's own lines beside the
base's: the decisions index, the manifest and the ticket index. Decision 0025 keeps its number
after 0024. A subagent then re-read the record and T50 to T53 against the merged tree and
brought their line numbers, counts, quoted lines and what they say of T49 up to it (`850fa42`).
One line of the drafted text moved: in `PullClaimsFrontPocket`,
`ensures: queue.last_lease_id = lease_id` now follows `ensures: pocket.status = leased`. With
the two the other way round the pinned planner stops reporting
`when-set.PullClaimsFrontPocket.Pocket.position`, an obligation the module has since T49; the
reference gives `ensures` clauses no order, so this is a property of the planner, and the
record and T50 say so.

**The note in T42.** `tickets/T42-clock-model.md` gained a dated note under "The other
tickets", by the maintainer's answer to point 4 beside the nine. It is outside this ticket's
Files touched and is the only such edit. T42 is being worked in its own worktree, which does
not have the note until this branch merges.

### Adversarial review T43-2 (step 7)

Harness and model: Codex, `gpt-6.2-sol`, high reasoning effort, read-only, two lenses in
parallel, two rounds. The artefact was the whole diff against `origin/quint-spec` (`a964e7a`,
merged in at `2c55524`), reviewed at `93eeeca`; round 2 reviewed the fix diff at `b6308b9`.
Triage and apply: one fresh-context subagent for each round, neither a reviewer nor the
executing agent, the only writer while it ran. The briefs gave the reviewers the ticket, the
answers table and the diff, and none of these notes' conclusions.

| Round | Lens | Findings | Verdicts |
| --- | --- | --- | --- |
| 1 | conformance | 27 (5 high, 19 medium, 3 low) | 14 valid, 11 valid in part, 2 invalid (C-13, C-27) |
| 1 | breakage | 28 (4 high, 20 medium, 4 low) | 21 valid, 6 valid in part, 1 invalid (B-8) |
| 2, over the fix diff | conformance | 17 (14 medium, 3 low) | 15 valid, 2 valid in part (C2-6, C2-17) |
| 2, over the fix diff | breakage | 14 (1 high, 12 medium, 1 low) | 14 valid |

The three invalid findings each reported something the record or a ticket already states.
The fixes are commits `b6308b9` (round 1) and `94efe8e` (round 2), in the record and T50 to
T53 alone. No fix adds a decision and none changed the drafted specification text. What the
valid high findings changed:

- **What an answer names** (C-1, B-3). The confirmed rule says an answer "names the caller and
  the arguments it answers"; the drafted `Published` leaves out the rank and the payload, and
  the pull answers the limit. Whether "the arguments" are all of them was never asked. The
  record now says that is not ruled, and T51 asks. The caller is named under either reading.
- **A restart with no log** (B-1). The record states the boundary: nothing restores the last
  id until a log exists. T50's stop puts it.
- **Two cases no answer covers** (C-3): the end of the ids and a `now` past 48 bits. T50 no
  longer settles them as defects; it asks.
- **Where the check lives** (B-2). T50 keeps the queue's own check of each id against the
  last, as the question answered for 9.1a said, and sets out only whether the source checks
  too.
- **The rank's place** (C-4). T52's Open points now agree with wire row 6.
- **T46** (C-2, B-4). Handed to T46's owner, above; the record states the facts under T46's
  heading.
- **This ticket marked done before its closing review and gate were recorded** (C-5). They are
  recorded here.
- **An id that is not a UUIDv7** (B2-1, round 2). Whether the library checks the version and
  variant of an id a source hands it is not ruled. T50 sets out both ways and asks. `§14`
  allows no third round, so it is also under Open points.

Handed to the executing agent and done in these notes: each verdict of both checkpoints with
its reason (C-24, C2-13); the requoted gate and docs runs; the stops table and the Open
points; and scope checks that fail closed, run beside the ticket's own Verification (B-24,
C2-14, B2-11), since the ticket's block passes on one matching path, reads a net diff and
does not look at `quint/` or `loadgen/`. Handed to other owners: the items for T45, T46, T47
and T48 above. Nothing was applied outside this ticket's Files touched.

Round 1, each verdict with its reason in one line:

| Finding | Severity | Verdict | Reason, in one line |
| --- | --- | --- | --- |
| C-1 | high | valid in part | The confirmed rule says an answer "names the caller and the arguments it answers"; no answer says whether that is every argument of the trigger or the ones that identify the action, and the record presents the drafted lists as ... |
| C-2 | high | valid | T46 step 4 names `requires: limit >= 1` for `PullClaimsFrontPocket` alone; `PullFindsNoPocket` (`docs/specs/pachinko.allium` lines 573 to 578) has no limit guard, and the record gives it one. |
| C-3 | high | valid | T50 step 6 says that if no stop is reached the end of the ids and a `now` past 48 bits "are decided as defects of the deployment"; no answer covers either, and T50's own Open points says "rules neither". |
| C-4 | high | valid | T52's Open points says both implementations answer a caller that never joined "before any refusal of this contract"; wire row 6 puts the rank refusal before the unknown-publisher check, and T52 says so itself at "The other ... |
| C-5 | high | valid | `status: done` is set while the closing review's record and the final `just check` are still owed; expected at this point of step 7. |
| C-6 | medium | valid in part | Same unruled reading as C-1: the three Pull answers name the consumer and not `limit`. |
| C-7 | medium | valid in part | The by-id rules take `lease_id` and emit `lease: lease`, the lease looked up. |
| C-8 | medium | valid | The Decision summary says "A release answers the pocket's fate"; the answer is "The fate and the lease's id", and consequence 4 and wire row 9 carry the id. |
| C-9 | medium | valid in part | The start row reads "T47's" and "Consequences" gives T47 "its surface" as settled, while T47 asks whether the trigger has a surface. |
| C-10 | medium | valid | The check-order table lists five bound names as what the refusal lists; consequence 5 says the bounds "take the names T47's rule gives them". |
| C-11 | medium | valid | T47 does not mention `last_lease_id` (`git grep -c last_lease_id tickets/T47-start-rule-and-config-bounds.md` finds none), so T47 landing second cannot follow its own steps to the line consequence 3 owes. |
| C-12 | medium | valid | T46 step 5 tests a pull with a pocket queued; no step tests or catalogs the same answer with nothing queued, which the record says a row pins. |
| C-13 | medium | invalid | T50 states this itself ("The comment on `entity Lease` runs ahead of this ticket"), lands the comment whole because the answer to point 7 was given on that text, names the two clauses in its hand-back, has T52 re-read the ... |
| C-14 | medium | valid in part | The record calls the calendar meaning "this ticket's" reading that "rules nothing on T42's own open point", then states it in bold as "`now` has to keep a calendar meaning". |
| C-15 | medium | valid in part | The readings are labelled as readings and the tests are marked as resting on them, so they are not rulings. |
| C-16 | medium | valid | Step 5 offers a check "in the source alone" and step 8 writes the check into the claim. |
| C-17 | medium | valid | "recovery restores the last id granted, made durable before the id was exposed" prescribes one mechanism; the requirement is that no lease gets an id an earlier lease had, which a durable mark above every exposed id also meets. |
| C-18 | medium | valid in part | T51's steps 2 and 8 have the double's release return the fate and the id, and its test list and acceptance ask for the fate alone: the two disagree. |
| C-19 | medium | valid in part | `EqualRankRefused` carries the pocket key, the record key and the rank and not the payload or the publisher (`double/pachinko_double/publish.py` line 296). |
| C-20 | medium | valid in part | True, and already stated by the record, T52 and T43's Open points: the reference defines no order between clauses. |
| C-21 | medium | valid in part | Each step is asked to name what its own ticket touches, and T50's and T51's do. |
| C-22 | medium | valid | Step 2 reopens the question if the merge brings `quint/traces/`; step 10 names a replay and ack, nack or renew only. |
| C-23 | medium | valid | Step 3 skips the section or steps 4 to 8; step 7 still says "Commit the section" and acceptance still asks for a step-7 ruling. |
| C-24 | medium | valid | §14 asks for "each verdict with a one-line reason"; the T43-1 table gives counts. |
| C-25 | low | valid in part | The record leaves out lost options that the hand-back lists: the two other wire values of the pull outcome, the two other start-refusal names, the two alternatives to the reply rule, and the two alternatives to the wire table. |
| C-26 | low | valid | "What follows from the rule" lists the error reply's shape, which no answer and no row of the wire table rules; it is the HTTP API's as documented. |
| C-27 | low | invalid | T50 cites no scratch path and no transcript. |
| B-1 | high | valid | No write-ahead log exists, so nothing restores the last id at a restart; across one, "never reused" rests on the source alone, and the record states the guarantee without that boundary. |
| B-2 | high | valid | The library accepts any `LeaseIds` and the drafted claim rule keeps `requires: lease_id > queue.last_lease_id`, so a check "in the source alone" meets neither. |
| B-3 | high | valid in part | The argument lists are the C-1 question, not ruled. |
| B-4 | high | valid | `loadgen/src/probe.rs` pulls with a limit of 0 and no lease at lines 101 and 148, to claim the probe pocket and to check the queue is empty; `loadgen/src/client.rs` lines 184 to 190 accept `no_pocket` and `batch` alone. |
| B-5 | medium | valid in part | As C-20. |
| B-6 | medium | valid | Under the new order the claim reads `now` before it asks for its id, `Queue::now` holds what it reads, and `Snapshot` has no `latest` (`crates/libpachinko/src/queue/inspect.rs` lines 73 to 90). |
| B-7 | medium | valid | As C-3. |
| B-8 | medium | invalid | The record says this beside the excerpt ("The line for `RankOutOfRange` needs the bound"), T52 step 4 lands the guarantee without that line while T48 has not merged, and "What the green run does not show" says no prose is checked. |
| B-9 | medium | valid | As C-2. |
| B-10 | medium | valid in part | "T47: `ConfigError` reports every broken bound" drops the record's own qualification that whether the Rust gains anything for the three TTL bounds is T47's question. |
| B-11 | medium | valid | T50 leaves the model's `Batch` and release on the list's index, T51 adds `Released` carrying "the lease", and T52 moves only the release's argument and lookup. |
| B-12 | medium | valid in part | Form C declares no enum, against the option chosen ("as declared enums"), and step 3 lists it among the forms with "what it lacks" as if it were a spelling. |
| B-13 | medium | valid | RFC 9562 section 6.2 has Method 1's counter randomly initialised at each tick and its trailing bits random; "or fixed", "or zero" and "full after 4096 claims" are true of a counter that starts at 0, which is this tree's fake ... |
| B-14 | medium | valid | Removing `getrandom` changes `Cargo.lock`, and the recipe that writes it is `just lock`, a network recipe (`Justfile` lines 151 to 156) no step authorises. |
| B-15 | medium | valid | `double/tests/test_coverage.py` line 60 pins `SCENARIO_COUNT = 93`; T50 and T51 may add a row and neither lists the file. |
| B-16 | medium | valid | A missing key in an existing pocket already answers `NewKey` (`crates/libpachinko/src/queue/pockets.rs`, `raise`), so the Rust's two revive corners cannot be red. |
| B-17 | medium | valid in part | The sentence is the one T43's step 6 asked each follow-up to carry, about a tree with fixtures. |
| B-18 | medium | valid | The discovery branches print "stop (exit 1)" and go on; T51's block does not test the status of `just --summary`. |
| B-19 | medium | valid | The branch has no diff at step 0, so `rg -n '^[+-]\s*(requires\|when):'` over it cannot match then. |
| B-20 | medium | valid | With a key the consumer's own lease holds, a record-first check finds the record and still answers `LeaseNotActive`, so the case does not show the order; it shows that the id is not ignored. |
| B-21 | medium | valid | Step 1 stops if `main` lacks "any other item" of "What exists today", which a merged T45 or T50 removes on purpose; step 2 is where such items are corrected. |
| B-22 | medium | valid | As C-23. |
| B-23 | medium | valid | §11 asks for a fetch, a merge or rebase, and a rerun before a push is asked for; T53's close has none. |
| B-24 | medium | valid in part | T53's check reads four directories and not its Files touched. |
| B-25 | low | valid | A pull with a limit of 0 inside a lease still returns the lease id after T50 and T46 (`docs/reference/http-api.md` lines 143 to 146), so only the first of the two quoted statements goes false. |
| B-26 | low | valid | `surface Publishing` has three guarantees (`docs/specs/pachinko.allium` lines 1124, 1134 and 1144). |
| B-27 | low | valid | The Rust and the wire already tell `lease_not_active` from `lease_not_yours`, so only the double's callers learn more. |
| B-28 | low | valid | `rg -n 'scenario: S0(27\|76\|90)'` and the three-name obligation search exit 0 on one match. |

Round 2:

| Finding | Severity | Verdict | Reason, in one line |
| --- | --- | --- | --- |
| C2-1 | medium | valid | The confirmed rule says an answer "names the caller and the arguments it answers". |
| C2-2 | medium | valid | T51 landing first adds the publisher to five emissions and to the model's `Published`; T45 landing second removes the trigger's argument, and its Non-goals say "no change to what an action answers" ... |
| C2-3 | medium | valid | No answer says whether the library checks the version and variant bits of an id a source hands it: ruling 2 says the id is a UUIDv7, the 9.1a question has the queue check each id "against the last", and wire row 8 holds only ... |
| C2-4 | medium | valid | "recovery resumes from a mark ... made durable before those ids were exposed" is a mechanism. |
| C2-5 | medium | valid | T51's Non-goals promise the `NothingClaimed` edit "to what the double and the model hand back for it" when T46 has merged; step 4 lands only the lines under "The text this ticket adds", and steps 5 and 8 do not mention it. |
| C2-6 | medium | valid in part | True that no answer covers the double's release and the id; round 1 listed it for the maintainer, and T51's Context and Open points call it this ticket's reading. |
| C2-7 | medium | valid | T52's "The other tickets" says it "leaves T51's `ensures` as merged"; its Non-goals and step 3 change those emissions if the answer names the id itself. |
| C2-8 | medium | valid | Step 8 says that under the narrower reading the fields of `EqualRankRefused` "stay". |
| C2-9 | medium | valid | In T50 step 4, T51 step 5 and T52 step 5 the run of `just quint-traces` is written before the stop for a tree that has `quint/traces/` and no such recipe (`Justfile` has none at `b6308b9`). |
| C2-10 | medium | valid | T53 step 1 branches from `main` and step 9 merges "the base step 1 settled" after a fetch, which moves `origin/main` and not a local `main`. |
| C2-11 | medium | valid | Run here: the allowlist fails on an authorised `tickets/T54-*.md` and passes a `docs/explanation/prior-art.md` edit on the withdrawal and no-store branches. |
| C2-12 | medium | valid | On the no-store branch steps 4 to 6 do not run, so step 5's review does not, and step 7's stop is reached with nothing reviewed; the acceptance criterion "Each adversarial review in Steps ran" cannot then be met as written. |
| C2-13 | medium | valid | T43's table for T43-1 gives counts and names a subset; its `just check-docs` quote is headed `e3744d1`, before the merge. §14 and §11 ask for more. |
| C2-14 | medium | valid | T43's Verification reads one net diff, filters three directories and tests both registrations with one `rg -c`. |
| C2-15 | low | valid | Run here: `S0270`, `S0761` and `S0902` print "exit 0 (3 of 3)"; a prose line ending in an obligation id counts as a tag; the `PullClaimsFrontPocket` search passes on the three ids the base already has. |
| C2-16 | low | valid | The record's paragraph on "Confirm the four" does not name the option that lost; T43's hand-back lists "`Acked` and `Nacked` in place of `Marked`". |
| C2-17 | low | valid in part | The same sentence as round 1's C-27, which round 1 ruled invalid and did not change. |
| B2-1 | high | valid | As C2-3. |
| B2-2 | medium | valid | "The id after a full counter steps its timestamp" is not the confirmed text, which steps "where no id stamped `now` would be above the last id". |
| B2-3 | medium | valid | The record's mark is "at or above every id exposed"; the guarantee is over ids granted. |
| B2-4 | medium | valid | As C2-1 and C2-2. |
| B2-5 | medium | valid | Under "every argument" the module's `Batch` gains `limit`; T51's model step changes `Published` and `Released` alone, and `quint/pachinko.qnt` line 145 defines `Batch` with no limit. |
| B2-6 | medium | valid | T51's acceptance asks that "Each emission in the module carries the arguments that answer gives" while an answer that names `lease_id` is T52's to land. |
| B2-7 | medium | valid | T52 applies the answer to the double's fields and lands both guarantees "as drafted", whose last sentence says a refusal tells "what the caller sent". |
| B2-8 | medium | valid | `Cargo.lock` has one `getrandom` package (0.4.3), named by `pachinko` and by `rand` (under `proptest`). |
| B2-9 | medium | valid | Run here: with one unreadable input `rg` exits 2, the pipeline's status is dropped by the command substitution, and the count test prints "exit 0 (3 of 3)". |
| B2-10 | medium | valid | As C2-11. |
| B2-11 | medium | valid | As C2-14. |
| B2-12 | medium | valid | As C2-9. |
| B2-13 | medium | valid | `Queue::now` is `self.latest.max(self.clock.now())` (`crates/libpachinko/src/queue.rs` lines 276 to 278). |
| B2-14 | low | valid | The source's id is the epoch and a serial (`crates/pachinko/src/lease_ids.rs`, `next`), and a batch reply carries it. |

### Close (step 7)

`status: done` is set here and in `tickets/README.md`. The base was fetched and merged before
the review (see "The merge"), and fetched again after the last fix: `origin/quint-spec` was
still at `a964e7a`, so nothing more was merged. The ticket's Verification block, with `<base>` as `origin/quint-spec`, then the stronger
scope checks:

```text
# commit 94efe8e
$ just check-docs; echo "exit $?"
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 55 pages and 56 canonical topics.
exit 0
$ git diff --name-only origin/quint-spec...HEAD | rg -c "^(docs/decisions|tickets)/"; echo "exit $?"
9
exit 0
$ mkdir -p ai_tmp && git diff --name-only origin/quint-spec...HEAD >| ai_tmp/t43-names.txt; echo "git diff: exit $?"
git diff: exit 0
$ rg -n "^(docs/specs|crates|double)/" ai_tmp/t43-names.txt; [ "$?" -eq 1 ]; echo "exit $?"
exit 0
$ rg -c "caller-contract" docs/manifest.yml docs/decisions/README.md; echo "exit $?"
docs/manifest.yml:1
docs/decisions/README.md:1
exit 0

# the stronger scope checks
$ [ -s ai_tmp/t43-names.txt ]; echo "exit $?"
exit 0
$ rg -n -v '^(docs/decisions/(0025-caller-contract|README)\.md|docs/manifest\.yml|tickets/(README|T42-clock-model|T43-caller-contract|T50-lease-id|T51-answers|T52-refusals|T53-pockets-as-object-storage)\.md)$' ai_tmp/t43-names.txt; [ "$?" -eq 1 ]; echo "exit $?"
exit 0
$ git log --format=%h origin/quint-spec..HEAD >| ai_tmp/t43-commits.txt; echo "git log: exit $?"; [ -s ai_tmp/t43-commits.txt ]; echo "exit $?"; wc -l < ai_tmp/t43-commits.txt
git log: exit 0
exit 0
      19
$ git log --format=%h -1 origin/quint-spec -- docs/specs crates double quint loadgen >| ai_tmp/t43-protected-control.txt; echo "git log: exit $?"; [ -s ai_tmp/t43-protected-control.txt ]; echo "exit $?"
git log: exit 0
exit 0
$ git log --format=%h origin/quint-spec..HEAD -- docs/specs crates double quint loadgen >| ai_tmp/t43-protected.txt; echo "git log: exit $?"; [ ! -s ai_tmp/t43-protected.txt ]; echo "exit $?"
git log: exit 0
exit 0
$ rg -c "caller-contract" docs/manifest.yml; echo "exit $?"
1
exit 0
$ rg -c "caller-contract" docs/decisions/README.md; echo "exit $?"
1
exit 0
$ git status --short; echo "exit $?"
exit 0
```

The full gate, run on the clean worktree at the same commit:

```text
# commit 94efe8e
$ PATH="$HOME/.cargo/bin:$PATH" just check; echo "exit $?"
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
exit 0
$ git status --short; echo "exit $?"
exit 0
```

These notes were written after those runs, so the commit that holds them differs from `94efe8e`
in this file alone. `just check` was run once more on the clean worktree at `1629919`, the
first commit to hold these notes, and ended with the same line and exit 0. Pushing the branch and opening the pull request are each asked of the
maintainer separately and neither was done.

## Open points

The nine open points, the seven beside them and the ticket cut were all ruled on 2026-12-07
(step 5), so none of them is open. Of the points review T43-1 left for the follow-ups, the
answers closed these: the form of a refusal is 6b, so the undrafted forms 6c and 6d are moot;
the batch route keeps its row values (wire row 2); the id's timestamp is `now`; the last id
starts at 0, written by whichever of T47 and T50 lands second; a claim's generator steps ahead
and pull has no named refusal; open point 7's wire form is 200
`{"outcome": "nothing_claimed"}`.

What stays open, and where it goes:

- **The form of the six lower-case values in the module.** The reference does not define the
  spelling the gated draft uses for a declared enum's value. `tickets/T51-answers.md` tries the
  forms and puts them to the maintainer if none is both declared and defined.
- **By-id rules rest on reading order.** Every by-id rule tests `exists lease` in a `requires`
  before the clauses that read the lease, and the reference defines no order between clauses.
  `tickets/T52-refusals.md` tests that a missing id is refused and is not an error.
- **The checker cannot vouch for the drafts.** It reports nothing for overlapping guards, a
  rule that never fires or an unresolved literal. T50, T51 and T52 each show what they land by
  tests and by reading against the reference.
- **How the Quint model carries a refusal's name.** Left to T52 as a question for the
  maintainer (consequence 7).
- **The shape of `LeaseIds::next` beyond being handed `now`, and the counter layout.** Left to
  T50 (consequence 6), which stops in every run to ask about the two cases no answer covers,
  the end of the ids and a `now` past 48 bits, and before a layout gives up what today's
  random bits give or steps its timestamp while a higher value is left.
- **What the library checks of an id it is handed** is not ruled: its version and variant as
  a UUIDv7, or the order alone. Wire row 8 holds only while no lease has an id that is not a
  version 7 UUID. T50 sets out the two ways and asks. This was the one high finding of review
  T43-2's second round, and no third round runs.
- **Which arguments an answer or a refusal names** is not ruled. The record says so under
  "What the draft chose that no answer fixes"; T51 asks, and T46 and T52 follow the answer.
  With it goes whether the guarantees' sentence on what a refusal tells stands under a
  narrower reading.
- **What holds across a restart with no log** is not ruled. The record states the boundary
  under open point 9, and T50 puts it.
- **`Published` names the publisher while `Publish` takes one**, by the confirmed rule, and
  whichever of T45 and T51 lands second takes it out. `tickets/T45-drop-joining.md` does not
  yet say so.
- **What the double carries of what the caller sent** is ruled nowhere. T51 and T52 read
  T51's answer and ask where it is silent.
- **A claim that fails after reading `now`** leaves the queue's held time alone in T50, as
  today; whether it may move it is `tickets/T42-clock-model.md`'s.
- **What the tests of a released lease rest on** once a release returns the fate and the id,
  and whether `LeaseStatus::Released` stays public. T51 puts it to the maintainer.
- **`ConfigRefused` if no surface provides the start trigger.** Consequence 5 presumes T47
  gives the trigger a surface; T47 puts to the maintainer whether one does. If none does,
  where that refusal is stated is not ruled, and the record lists it under "What would reopen
  this".
- **Three readings the maintainer saw but did not confirm in words**, on consequence 1 (when
  the stepping happens, that it does not advance the queue's time, that the library's check
  catches a faulty source). T50 states them as readings and confirms them against the record.
  T50 keeps the queue's own check and sets out only whether the source checks too.
- **T45, T46, T47 and T48 predate the record.** Their owners bring them up to it, from the list
  under "For the maintainer: the tickets that waited"; nothing in them was edited here.
- **The note in `tickets/T42-clock-model.md`** reaches T42's own worktree only when this
  branch merges or the note is carried over.
