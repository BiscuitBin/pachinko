---
id: T51
title: "Land what each action answers (Published, Renewed, Marked, Released and the batch's expires_at) through the specification, Quint model, library, double, service and catalog (decision 0025, ruled)"
status: done
depends_on: [T43, T50]
parallel_with: []
branch: ticket/t51-answers
estimated_size: L
---

# T51: Land what each action answers (`Published`, `Renewed`, `Marked`, `Released` and the batch's `expires_at`) through the specification, Quint model, library, double, service and catalog (decision 0025, ruled)

## Context

`docs/specs/pachinko.allium` says what each action does to the state and little about
what a caller gets back: a pull answers `Batch` or `NoPocketAvailable`, and every other
trigger answers nothing. The Rust library and service (`crates/`) and the Python double
(`double/`) each filled that gap their own way, and `double/SPEC-NOTES.md` records the
gap as finding 2, resting on notes N13, N24 and N32.

`tickets/T43-caller-contract.md` put the gap to the maintainer, and
`docs/decisions/0025-caller-contract.md` records the caller contract as decided on
2026-12-07. Three tickets land that contract, cut by theme ("Three by theme
(Recommended)", 2026-12-07): `tickets/T50-lease-id.md` the lease's id, this ticket what
each action answers, and `tickets/T52-refusals.md` the named refusals and their order.
Each moves every layer in one change: the specification first (`AGENTS.md`, invariant
1), the Quint model with it, then the Rust library with the double and
`double/SPEC-NOTES.md`, the service with `docs/reference/http-api.md`, and the scenario
catalog `docs/reference/testing.md`.

Nothing in this ticket re-opens a ruling or an answer. A finding that one is wrong goes
to the maintainer as a question, never into a fix. Where decision 0025 leaves something
to this ticket, the step that settles it says so, and this ticket invents no name,
field, status code or rule the record does not give.

### The ruling and the answers this ticket lands

Each answer is quoted as `tickets/T43-caller-contract.md` records it in its hand-back
notes, under "The maintainer's answers (step 5)", and as decision 0025 restates it.
"(Recommended)" in an answer marks the option the executing agent suggested in the
question.

- **Ruling 1 (2026-11-24): actions under a lease answer its `expires_at`.** Every action
  that works under a lease and extends it answers the lease's `expires_at`: pull, renew,
  ack and nack. The maintainer's reason for ack and nack: they operate under the lease
  and implicitly renew it.
- **What a publish answers (open point 1, 2026-12-07):** "1b. The Rust's four
  (Recommended)". A publish answers one of four outcomes: `created`, `new_key`,
  `superseded` or `stale`. A deferral answers `superseded`, as an ordinary supersede
  does: `docs/decisions/0020-held-set-until-lease-ends.md` records that the maintainer
  chose `superseded` for it. A publish that revives a pocket has no outcome of its own.
- **What a release answers (open point 2, 2026-12-07):** "2b. The pocket's fate
  (Recommended)", and, asked again in the second pass as what the Rust's return value
  and the wire's reply carry, "The fate and the lease's id (Recommended)". A release
  answers what became of the pocket: `queued` when a record outlasts the lease, `idle`
  when none does. The second answer is the ruling on the lease's id.
- **An ack or a nack, a first mark or a repeat (open point 3, 2026-12-07):** "3a.
  expires_at alone (Recommended)". An ack and a nack answer the lease's `expires_at` and
  nothing more, the same for a first mark and a repeat. A consumer that retries after a
  lost answer, or after a 408, is not told which of the two its retry was.
- **The names of the answers in the module (second pass, 2026-12-07):** "Confirm the
  four (Recommended)", of `Published`, `Renewed`, `Marked` and `Released`. `Marked` is
  one name for an ack and a nack alike; `Acked` and `Nacked` were put and not chosen.
  Decision 0025 states the contract's form: "An answer is a trigger emission", and "The
  six lower-case values of `Published` and `Released` are declared as two enums."
- **What a reply repeats (second pass, 2026-12-07):** "Confirm the rule (Recommended)".
  The rule, as the question put it: "in the module an answer or a refusal names the
  caller and the arguments it answers; the Rust's return value and the wire's reply need
  not repeat what the caller sent, and never add what the module does not name".
- **The wire (second pass, 2026-12-07):** "Confirm; the outcome field goes
  (Recommended)", of a table of nine rows. This ticket carries three of them, as the
  question put them:
  - Row 1: "The ack and nack replies become `{"expires_at": ...}`, as renew's is;
    today's `{"outcome": "acked" | "nacked"}` field goes."
  - Row 2: "The batch publish route keeps answering 200 with one value per row,
    `equal_rank` among them."
  - Row 9: "The release reply becomes `{"pocket": ..., "lease_id": ...}`."
- **The seven consequences (second pass, 2026-12-07):** "Confirm all seven
  (Recommended)". Item 4 is this ticket's: "The Rust's ack and nack return `expires_at`
  (`SettleOutcome` goes); its release returns the fate and the lease's id."

What a publish answers, by case, with pocket `pk` and key `k` (decision 0025, "Open
point 1"):

| The state before | The publish | It answers | Rule |
| --- | --- | --- | --- |
| no pocket `pk` | `k` at rank 1 | `created` | `PublishIntoNewPocket` |
| `pk` exists, no `k` | `k` at rank 1 | `new_key` | `PublishNewKey` |
| `k` queued at rank 3 | rank 4 | `superseded`; rank 3 is shed at once | `Supersede` |
| `k` held at rank 3, nothing deferred | rank 4 | `superseded`; nothing is shed | `DeferBehindHeldVersion` |
| `k` held at rank 3, rank 4 deferred | rank 5 | `superseded`; rank 4 is shed at once | `Supersede` |
| `k` stored at rank 3 | rank 1 | `stale` | `DropStalePublish` |
| `k` stored at rank 3 | rank 3 | refused; no rule accepts it, so nothing is answered | none |

The name of that refusal, `EqualRank`, and where the module states it are
`tickets/T52-refusals.md`'s.

A publish that revives a pocket answers what its Publish rule answers. In the module
that follows from the rules: the outcome is the Publish rule's, and `ReviveIdlePocket`
and `ReviveParkedPocket` answer `PocketTouched` and emit nothing to the caller. In the
Rust, `PublishOutcome` is chosen from the record alone, before the pocket's status is
read. Decision 0025 names the tests, all under `crates/libpachinko/tests/queue/`:

| The pocket before | The publish | The Rust answers | Test |
| --- | --- | --- | --- |
| idle (it has no record) | any key at any rank | `NewKey` | `lease.rs`, `a_publish_revives_an_idle_pocket_at_the_back` (S023) |
| parked, key absent | any rank | `NewKey` | `expiry.rs`, `three_consecutive_lapses_park_the_pocket_and_a_publish_revives_it` (S062) |
| parked, key stored | a higher rank | `Superseded` | `expiry.rs`, `a_supersede_revives_a_parked_pocket` (S024) |
| parked, key stored | a lower rank | `Stale`; not revived | `expiry.rs`, `a_stale_publish_into_a_parked_pocket_leaves_it_parked_with_its_count` (S092) |
| parked, key stored | the stored rank | refused, `EqualRank`; not revived | `expiry.rs`, `an_equal_rank_publish_does_not_revive_a_parked_pocket` (S025) |

Two corners have no named test, and the record says so: a key the idle pocket held and
lost, and any publish into a parked pocket with no records. The record reads both from
the code as `NewKey`: "that is a reading of the code, not a run." Step 6 makes each a
run.

### What each action answers, layer by layer, once this ticket lands

| Action | The module | The Rust library | The wire | The double |
| --- | --- | --- | --- | --- |
| publish | `Published(pocket_key, record_key, outcome)`, with `outcome` one of `created`, `new_key`, `superseded`, `stale` | `PublishOutcome`, unchanged | unchanged: the single `PUT` answers `{"outcome": ...}`; the batch route answers 200 `{"outcomes": [...]}`, one value per row, `equal_rank` among them | returns the outcome, where it returns `None` today |
| pull | `Batch` gains the lease's `expires_at` | unchanged: `PullOutcome::Batch` carries `expires_at` already and names no consumer | unchanged | `Batch` gains `expires_at` |
| renew | `Renewed(consumer, lease, expires_at)` | unchanged: the lease's `expires_at` | unchanged: `{"expires_at": ...}` | returns the lease's `expires_at`, where it returns `None` today |
| ack, nack | `Marked(consumer, lease, record_key, expires_at)`, the same for a first mark and a repeat | the lease's `expires_at`; `SettleOutcome` goes | `{"expires_at": ...}`; the `outcome` field goes | returns the lease's `expires_at`, where it returns `None` today |
| release | `Released(consumer, lease, pocket)`, with `pocket` one of `queued`, `idle` | the fate and the lease's id; no longer the ended `Lease` | `{"pocket": ..., "lease_id": ...}` | returns an answer that carries the fate and the lease's id, where it returns `None` today |

The module's `Batch` goes on naming its consumer, and the Rust's and the wire's go on
leaving it out; that is the reply rule applied, and decision 0025 says so.

The lists in the module's column are the draft's, and no answer fixes them. The record,
under "What the draft chose that no answer fixes": "The parameter lists are the draft's
too, and no answer fixes them." The confirmed rule says an answer "names the caller and
the arguments it answers", and no answer says whether that is every argument of the
trigger or only those that tell which action is answered. The draft took the second
reading without asking: `Published` names no rank and no payload, the
Pull answers name no `limit`, and `Renewed`, `Marked` and `Released` name the lease the
rule looked up and not a `lease_id`. Step 3 puts the two readings to the maintainer
before any emission lands, and the lists land as that answer leaves them.

The caller is not part of that question. The rule has an answer name the caller under
either reading, and the record says so: "The caller is not part of what is open." The
draft was written on a module whose `Publish` still binds a publisher, and the drafted
`Published` names none, which is short of the rule. While `Publish` takes a publisher,
the caller of a publish is that publisher, and on such a tree this ticket's `Published`
names it beside the drafted arguments. Once `tickets/T45-drop-joining.md` has removed
the argument, a publish has no caller to name and the drafted list stands. "The other
tickets" says which ticket removes the publisher in each landing order.

For the double the record says what moves and not the whole shape: its `publish`
"returns an outcome", its `ack` and `nack` "return the timestamp", and its `release`
"returns an answer where it returns nothing today", from which its port of S053 reads
the fate. Ruling 1 covers a renew and a pull too, and the double's `renew` returns
`None` and its `Batch` carries no expiry today, so this ticket moves both, as the
record's list of what the double moves says. Whether the
double's release answer also carries the lease's id the record does not say: the answer
"The fate and the lease's id" was asked of the Rust's return value and the wire's
reply. The module's `Released` names the lease, and the double returns what its rule
hands back, so this ticket has the double's release carry the id beside the fate. That
is this ticket's reading (Open points), and its steps, its tests and its acceptance
criteria all follow it.

### The text this ticket adds to the module

Decision 0025 holds one drafted variant of the module, under "The specification text,
drafted". Its hunks interleave the lines of four tickets, so it is not reapplied whole,
and its line numbers and its obligation total (259 against 242, at `2c55524`) are the
whole variant's, not this ticket's. This ticket's lines are these, and no other line of
the variant:

- **The two enums**, in the form steps 2 and 3 settle (see the next section). As
  drafted:

  ```text
  ------------------------------------------------------------
  -- Enumerations
  ------------------------------------------------------------

  -- What a publish answers: the outcome that Published carries.
  enum PublishOutcome { created | new_key | superseded | stale }

  -- What becomes of a released lease's pocket: the pocket that Released
  -- carries.
  enum PocketFate { queued | idle }
  ```

- **`Published`, one `ensures` in each of the five Publish rules.** As drafted for
  `PublishIntoNewPocket`; `PublishNewKey` carries `new_key`, `Supersede` and
  `DeferBehindHeldVersion` carry `superseded`, and `DropStalePublish` carries `stale`:

  ```text
      ensures: Published(
          pocket_key: pocket_key,
          record_key: record_key,
          outcome: PublishOutcome.created
      )
  ```

- **`expires_at` in the `Batch`**, one argument added to the emission of
  `PullWithinLease` and of `PullClaimsFrontPocket`:
  `expires_at: now + config.lease_ttl`. The other arguments are as
  `tickets/T50-lease-id.md` left them.
- **`Marked`, one `ensures` in each of `AckMarksRecord`, `AckRepeats`,
  `NackMarksRecord` and `NackRepeats`**, the same text in all four:

  ```text
      ensures: Marked(
          consumer: consumer,
          lease: lease,
          record_key: record_key,
          expires_at: now + config.lease_ttl
      )
  ```

- **`Renewed`, one `ensures` in `Renew`:**
  `ensures: Renewed(consumer: consumer, lease: lease, expires_at: now + config.lease_ttl)`.
- **`Released`, one `ensures` in each Release rule:**
  `ensures: Released(consumer: consumer, lease: lease, pocket: PocketFate.queued)` in
  `ReleaseRequeuesPocket`, and the same with `PocketFate.idle` in
  `ReleaseIdlesEmptyPocket`.
- **The Vocabulary entry for a batch.** The header says a batch is "the lease, the
  pocket key and zero or more records". The record lists that entry among the places
  that "now say less than the contract" and names this ticket for it: it follows the
  `expires_at` this ticket adds.

The argument lists above are the draft's. Step 3's answer on which arguments an answer
names may add to them, and they land as it leaves them. On a tree where `Publish` still
takes a publisher, each of the five `Published` emissions also names that publisher,
whatever step 3's answer is.

Every rule this ticket changes gains `ensures` and no `requires`. `allium plan` numbers
a rule's `rule-failure` obligations by the position of each `requires`, so no existing
`rule-failure` id moves here; the ids that move are `tickets/T52-refusals.md`'s, for the
seven lease rules, `tickets/T46-no-claim-without-records.md`'s and
`tickets/T50-lease-id.md`'s. The record says of the draft: "The four answers and the
three guarantees add none: an emission is not an obligation of its own". The only new
obligations it lists for this ticket's lines are the enums':
`enum-comparable.PublishOutcome` and `enum-comparable.PocketFate`. They exist only if
the form that lands declares the enums.

The names `PublishOutcome` and `PocketFate` are the draft's, taken from the Rust's type
names: the record lists them under "What the draft chose that no answer fixes", where
"the ticket that lands each may change it". This ticket keeps them unless step 3 rules
otherwise.

### How the six values are declared: left to this ticket

Decision 0025 leaves one point of the module's text to this ticket: "The answers
ticket, T51, lands the enums and settles the spelling against the checker pinned
then." What it found, under "What the green run does not show" and "The sources", with
Allium 3.6.1 pinned and the variants applied to the module uncommitted:

| Form | What the record reports | What it lacks |
| --- | --- | --- |
| A. Two named enums, and the value qualified where it is given: `outcome: PublishOutcome.created` | It is the gated draft. It passed `just check-specs` and `just analyse-specs` with no diagnostics and no findings: "The pinned checker accepts that spelling and counts it as the reference." | "The language reference does not define the spelling, and the checker does not check it: a variant that gave `Published` a value the enum does not have passed both recipes." |
| B. Two named enums, and the value written bare: `outcome: created` | It fails `just check-specs`: "Value 'PublishOutcome' is declared but not referenced elsewhere." | A gate that passes |
| C. No enum, and the value written bare | The checker "reported nothing for" a bare identifier in an emission | It declares no enum, and the reference says such an identifier is "a checker warning" (`allium-skill-reference/allium/language-reference.md`, line 946) |

The reference ties a literal in an emission to an enum through "a declared type on the
receiving rule" (line 946), and an answer to a caller has no receiving rule. It defines
one way to reference a named enum: "Reference them as field types:
`recommendation: Recommendation`" (line 506). Whether a form exists that both declares
the enums and names them in a way the reference defines, for a value no rule receives,
was not established when this ticket was written. No recipe was run to write this
ticket, so every statement in the table is the record's, at commit `1001fc2`, and every
other form is unverified until step 2 tries it.

The maintainer's answer, "Confirm the four (Recommended)", confirmed the names, and the
record states the six values as declared enums. So a form that declares no enum is not
what was confirmed, and a spelling the reference does not define is not one this ticket
may settle by itself. Step 2 tries the forms; step 3 puts the result to the maintainer
unless one form is all of: a declaration of the two enums, spelled as the reference
defines, and adding no declaration beyond them.

### What exists today

Written at commit `1001fc2`, on the branch `ticket/t43-caller-contract`, whose base was
`origin/quint-spec` at `e3744d1`. Re-read at `2c55524`, after that base was merged in at
`a964e7a`, for every file the merge changed. The merged tree holds
`tickets/T49-pocket-position-when-active.md`, which has landed, and no change of T45,
T46, T47, T48 or T50. Re-read each at step 2; line numbers are approximate.

The specification, `docs/specs/pachinko.allium`:

- It declares no named enum and has no Enumerations section; its enums are inline, such
  as `status: queued | leased | idle | parked` on `Pocket` and
  `reason: superseded | stale` on `SupersededRecord`. So `queued`, `idle`, `superseded`
  and `stale` are already literals of other fields.
- The five Publish rules, `PublishIntoNewPocket`, `PublishNewKey`, `Supersede`,
  `DeferBehindHeldVersion` and `DropStalePublish`, emit nothing to the caller. Three of
  them emit `PocketTouched(pocket_key: pocket_key)`, which the two revive rules answer.
- `PullWithinLease` ends
  `ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)`.
  `PullClaimsFrontPocket` emits a `Batch` with the same four arguments, its lease looked
  up as `Lease{pocket: pocket, consumer: consumer, status: active}`. Neither carries
  `expires_at`, though both rules ensure the lease's `expires_at` is
  `now + config.lease_ttl`.
- `AckMarksRecord`, `AckRepeats`, `NackMarksRecord` and `NackRepeats` each take
  `Ack(consumer, lease, record_key)` or `Nack(consumer, lease, record_key)`, bind a
  `Lease`, ensure `lease.expires_at = now + config.lease_ttl` and emit nothing.
- `Renew` takes `Renew(consumer, lease)`, ensures the same and emits nothing.
- `ReleaseRequeuesPocket` and `ReleaseIdlesEmptyPocket` take `Release(consumer, lease)`,
  emit `Freed` for each held record and nothing to the caller.
- The Vocabulary entry reads "Batch: what a pull hands back, the lease, the pocket key
  and zero or more records."

The library, `crates/libpachinko/`:

- `src/queue/types.rs`: `PublishOutcome` has `Created`, `NewKey`, `Superseded` and
  `Stale`; `PullOutcome::Batch { lease, pocket_key, expires_at, records }`;
  `SettleOutcome` has `Acked` and `Nacked`; `PocketFate` has `Queued` and `Idle`;
  `Lease` has `id`, `pocket_key`, `consumer_id`, `status`, `granted_at` and
  `expires_at`, and `LeaseStatus` has `Active`, `Released { ended_at }` and
  `Expired { ended_at }`. The doc comment on `Lease` says "as a release and a lapse
  report hand it back, ended", and its doctest and `DeadLetter`'s read the lease a
  release returns.
- `src/queue/settle.rs`: `Queue::ack` and `Queue::nack` return
  `Result<SettleOutcome, LeaseActionError>`. Both go through `mark_held`, which extends
  the lease to `now + lease_ttl` and returns nothing.
- `src/queue/renew.rs`: `Queue::renew` returns `Result<Timestamp, LeaseActionError>`,
  the new `expires_at`. `Queue::release` returns
  `Result<(PocketFate, Lease), LeaseActionError>`: "Returns the fate and the lease as it
  ended."
- `src/queue/expiry.rs`: `TickReport` has `pub lapsed: Vec<Lease>`, so `Lease` stays
  public whatever a release returns.
- `src/lib.rs` tabulates the answers of `Queue::ack` ("[`SettleOutcome`]: `Acked`"),
  `Queue::nack` and `Queue::release` ("a [`PocketFate`], `Queued` or `Idle`, and the
  ended [`Lease`]"), exports `SettleOutcome`, and its crate doctest asserts
  `Ok(SettleOutcome::Acked)` and maps a release's pair to its fate.
- `README.md` in the crate prints the signatures of `ack`, `nack` and `release`, a table
  of answers ("`Acked`, `Nacked`" and "`(Queued or Idle, the ended lease)`") and an
  example that asserts `Ok(SettleOutcome::Acked)` and binds `(fate, _ended)`.
- `tests/queue/`: the tests that assert an ack's or a nack's answer as a
  `SettleOutcome` are the owning tests of S040, S042, S047, S084 and S086 in
  `settle.rs`, of S063, S077 and S067's ack half in `expiry.rs`, and of S068 in
  `lease.rs`. `fixture.rs` returns `Result<SettleOutcome, LeaseActionError>` from its
  `ack` and `nack` helpers. The tests that bind the pair a release returns are the
  owning tests of S053, S054, S055 and S057 in `lease.rs`, of S056 and S066's release
  half in `expiry.rs`, the helper `Ending::end` in `lease.rs`, and
  `a_lease_ends_entries_are_stamped_from_its_one_ended_at` in `decay.rs`, which has no
  scenario tag.
- The invariant walk: `walk/model.rs` predicts `Result<SettleOutcome, LeaseActionError>`
  from `mark` and `(Result<(PocketFate, Ended), LeaseActionError>, Rows)` from
  `release`; `walk.rs` compares both with what the queue returned, and pushes the lease
  a release returned into `turn.lapsed`. `invariants.rs` requires the walk to reach the
  labels `"ack marks"`, `"ack repeats"`, `"nack marks"`, `"nack repeats"`,
  `"renew accepted"`, `"release Queued"` and `"release Idle"`.
- `benches/workloads.rs` calls `queue.ack` and `queue.release` and unwraps each; it
  reads neither answer.

The service, `crates/pachinko/`:

- `src/http/leases.rs`: `SettleReply { outcome }`, filled by `settle_outcome`, which
  maps `SettleOutcome::Acked` to `"acked"` and `Nacked` to `"nacked"`;
  `RenewReply { expires_at }`, milliseconds since the Unix epoch;
  `ReleaseReply { pocket }`, filled by `pocket_fate`. The `release` handler binds
  `(fate, _ended)` and drops the lease. The module's unit test is
  `every_settle_outcome_has_its_name`.
- `src/actor.rs`: the `Ack` and `Nack` commands reply
  `Result<SettleOutcome, LeaseActionError>`, and `Release` replies
  `Result<(PocketFate, Lease), LeaseActionError>`.
- `src/http.rs`: `publish_outcome` maps the four `PublishOutcome` values to `created`,
  `new_key`, `superseded` and `stale`. `src/http/batch.rs`: `row_outcome` maps
  `RowOutcome::Applied` through it and `RowOutcome::EqualRank` to `"equal_rank"`.
- `tests/http.rs` asserts whole reply bodies: `(200, json!({"outcome": "acked"}))` in
  the drivers `ack_marks` (S040, twice), `old_lease_fenced` (S068) and
  `ack_resets_count` (S077); `(200, json!({"outcome": "nacked"}))` in `nack_marks`
  (S047, twice); `(200, json!({"pocket": "queued"}))` and
  `(200, json!({"pocket": "idle"}))` in `release_requeues` (S053). The comments above
  `changed_mark_refused` (S085) and `nack_resets_count` (S064) check a mark by status
  only and leave "the outcome name" to S040 and S047. The renew driver, `renew_extends`
  (S050), compares the reply's `expires_at` with the lease read's.
- `tests/batch_publish.rs`:
  `a_batch_answers_one_outcome_per_row_in_order_and_applies_rows_independently` (driver
  `per_row_outcomes`) pins wire row 2 today, asserting
  `{"outcomes": ["created", "new_key", "superseded", "stale", "equal_rank", "created"]}`.

The load generator, `loadgen/`, an excluded crate with its own lockfile:

- `src/client.rs`: `ack` accepts a reply only when its `outcome` is `"acked"`, so wire
  row 1 breaks it. `release` accepts a reply whose `pocket` is `"queued"` or `"idle"`,
  which row 9 keeps. `publish`, `publish_batch` and `pull` read replies this ticket does
  not change.
- `just test-loadgen` runs the crate's unit tests, outside `just check`; CI's `loadgen`
  job runs it. Nothing runs the load generator itself, so only a run by hand against a
  service shows that it parses a changed reply.

The handbook:

- `docs/reference/http-api.md`: the route table gives ack 200 `{"outcome": "acked"}`,
  nack 200 `{"outcome": "nacked"}` and release 200 `{"pocket": "queued"}` or
  `{"pocket": "idle"}`; the prose says an ack or a nack marks a held record "answering
  `acked` or `nacked`", and that "a repeat answers as the first did and changes nothing
  but `expires_at`". The section "Batch publish" says an equal rank "is answered for its
  row alone, where the single `PUT` answers 409 `equal_rank`".
- `docs/reference/api.md`: `ack` and `nack` "return a `SettleOutcome`, `Acked` or
  `Nacked`", and `release` returns a `PocketFate` "with the ended `Lease`".
- `docs/explanation/architecture.md`: the crate root's row lists `SettleOutcome`, and
  "The lease actions and fencing" says an ended lease "is returned to the caller as it
  ended, never kept".
- `docs/project/terminology.md`: the Batch row says "the lease, the pocket key and zero
  or more records, smallest position first".
- `CHANGELOG.md` has two sections, both Unreleased. The library's says "`SettleOutcome`
  is `Acked` or `Nacked`", and the service's says "An ack answers 200
  `{"outcome": "acked"}` and a nack `{"outcome": "nacked"}`".
- `README.md` and `docs/how-to/test-and-debug.md` print replies in their console
  sessions, a publish's and a pull's among them; neither prints an ack's, a nack's or a
  release's.
- `docs/reference/testing.md` holds 93 scenarios, S001 to S093, thirteen of them tagged
  `wire`.

The Python double, `double/`:

- `pachinko_double/queue.py`: `Queue.publish`, `ack`, `nack`, `renew` and `release` are
  each annotated `-> None`, and the docstrings of the last four say "it answers
  nothing". `Outcome.answer` hands back at most one answer for an outcome, and raises
  `Defect` on a second.
- `pachinko_double/pull.py`: `Batch` is a frozen dataclass with `consumer`, `lease`,
  `pocket` and `records`, where `lease` is the lease's id (N05); it carries no expiry.
  `NoPocketAvailable` has `consumer`. Both are exported from
  `pachinko_double/__init__.py`, and `tests/test_interface.py` pins each namespace's
  list of names and their counts.
- `pachinko_double/publish.py` holds the five Publish rules' effects and
  `pachinko_double/settle.py` the four mark rules', `Renew`'s and the two Release
  rules'; none calls `outcome.answer`.
- `tests/fixtures.py`: `publish_answers_nothing` asserts that a publish returns `None`.
  It is called from the ports of S011, S012, S013, S014, S015, S016, S018, S019 and S023
  in `test_publish.py`; of S021, S043, S045, S046, S071, S072 and S083, and the helper
  `the_publish_table_against_a_held_record`, in `test_deferral.py`; of S024, S026, S062
  and S092, and a helper named `count`, in `test_expiry.py`; and from
  `v3_deferred_behind_v1` in `test_endings.py`.
- `tests/test_ack_nack.py` asserts `assertIsNone` of an ack or a nack in the ports of
  S040, S042, S084 and S086 and in two untagged tests. `tests/test_settle.py` asserts
  it of a renew in the port of S050, of a release in the port of S053, and of an ack in
  the port of S068.
- `README.md` in `double/` is run as one doctest by `tests/test_guide.py`. Its session
  calls `queue.publish`, `queue.ack`, `queue.nack` and `queue.release` on lines that
  print nothing today, and its prose says "the other actions answer nothing".
- `SPEC-NOTES.md`: finding 2 is marked "Ruled (2026-11-24), in part" with a "Not yet
  ruled" remainder; the table under the findings says the double answers "nothing" to a
  publish, a renew, an ack, a nack and a release; N13, N24 and N32 each end with a
  ruling of 2026-11-24 that points at `tickets/T43-caller-contract.md`; the rulings
  table has a row of 2026-11-19, "A publish answers nothing, as the specification
  states", and one of 2026-11-24 for findings 2, 3 and 5.

The Quint model, `quint/pachinko.qnt`:

- `type Answer` has three variants: `NoAnswer`,
  `Batch({ consumer: str, lease: int, pocket: str, records: List[HandedRecord] })` and
  `NoPocketAvailable({ consumer: str })`. The ghost `answer` holds what the last step
  handed back.
- It models four Publish rules; each branch of `publish` sets `answer' = NoAnswer`, and
  `effect_PublishIntoNewPocket`, `effect_PublishNewKey`, `effect_Supersede` and
  `effect_DropStalePublish` each assert `answer == NoAnswer`. Its header lists
  `DeferBehindHeldVersion` under "Not yet modelled".
- It models one Release rule, `ReleaseRequeuesPocket`, whose branch sets
  `answer' = NoAnswer` and whose effect asserts it. The header lists
  `ReleaseIdlesEmptyPocket`, and ack, nack and renew, under "Not yet modelled", and
  also "The clock, every timestamp, the TTLs and decay".
- `UnansweredStepChangesNothing` says a step no rule answers leaves the state as it was
  and `answer == NoAnswer`.
- Six patches under `quint/mutants/` carry a line `answer' = NoAnswer`:
  `qm04-equal-rank-publish-replaces-payload.patch`,
  `qm04-identical-stale-publish-lost.patch`, `qm04-new-pocket-counter-short.patch`,
  `qm04-stale-publish-dropped-silently.patch`, `qm04-supersede-moves-position.patch`
  and `qm05-stale-publish-requeues-held-record.patch`.
- The tree holds no `quint/traces/`, no `scripts/quint-traces.py`, no replay under
  `crates/libpachinko/tests/queue/walk/` and no `double/tests/test_replay.py`, and the
  `Justfile` has no `quint-traces` recipe.

Not verified when the ticket was written; the step named checks each:

- What a test of an `enum-comparable` obligation has to show. Step 4 reads it from
  `just plan-spec pachinko`.
- Whether the pinned checker still reports what the table of forms says. Step 2 runs
  each form.
- That the two revive corners answer `new_key`. Step 6 runs them.
- Whether `fuzz/` or any page outside Files touched states an answer this ticket
  changes. A search of `fuzz/` for the names found none; the searches under
  Verification are the check.

### What a release stops showing: its ended lease

Today the lease a release returns is the only place the Rust shows a released lease.
The registry holds exactly the active leases, `Queue::snapshot` lists those alone
(`tests/queue/invariants.rs`, `check_transitions`: "the registry holds only active
leases"), and `TickReport.lapsed` carries lapsed leases, never released ones. Once a
release returns the fate and the lease's id, no public value carries a lease whose
status is `LeaseStatus::Released`, and its `ended_at` shows only where an entry is
stamped from it: a superseded record's `shed_at`, or a dead letter's `expires_at` less
`dead_letter_ttl`. A release that makes no such entry shows no `ended_at` at all.

The maintainer ruled this: the options "The fate and `ended_at`" (2c) and "the whole
ended lease" both lost. What the ruling does not say is what the tests then rest on.
Read at `1001fc2`, and again at `2c55524`:

- The owning tests of S053, S055 and S057, S066's release half and `Ending::end` assert
  `ended.status` against `LeaseStatus::Released { ended_at: ... }`; S053 also asserts
  `ended.id` and `ended.consumer_id`, and S057 `ended.granted_at`.
- Their tags name obligations the returned lease is the witness of:
  `when-set.ReleaseRequeuesPocket.Lease.ended_at`, `when-presence.Lease.ended_at` and
  `transition-edge.Lease.active.released` on S053;
  `when-set.ReleaseIdlesEmptyPocket.Lease.ended_at` on S055;
  `invariant.Lease.EndedAfterGrant` and `transition-terminal.Lease.status` on S057;
  `transition-edge.Lease.active.released` on S066's release half.
- `a_lease_ends_entries_are_stamped_from_its_one_ended_at` runs on a clock that moves on
  every read, and learns a release's `ended_at` from the returned lease alone.
- The walk hands the returned lease to `check_transitions`, which asserts "an active
  lease leaves only by ending", and to `ended_after_grant`.

Step 3 puts this to the maintainer. This ticket adds no inspection seam for it.

### The other tickets

Whichever of two tickets lands second re-reads the other's merged text and starts from
it.

- **`tickets/T43-caller-contract.md`** decided; it changed no specification, crate,
  double or model file. This ticket depends on it for decision 0025.
- **`tickets/T50-lease-id.md`** lands the lease's id: `Lease.id`,
  `Queue.last_lease_id`, the id in the `Batch` and in the lease view, the id's text form
  on the wire, and wire rows 7 and 8. This ticket starts from T50's merged text, in
  which the `Batch` already names its lease by the id. T50 owns the text form, so this
  ticket writes no example id: the release reply's `lease_id` is the lease's id in the
  form T50 landed, the form a batch carries.
- **`tickets/T52-refusals.md`** lands the lease actions by id, looked up, the
  guarantees that name the refusals and their order, and what a refusal carries. It
  depends on this ticket. It changes the `when` of the seven lease rules and adds
  `requires: exists lease` to each, which renumbers their `rule-failure` tags; this
  ticket's `ensures` lines keep reading `lease: lease` under either binding, unless
  step 3's answer has an answer name the id itself, in which case T52 lands that with
  the trigger that carries it. This ticket changes no refusal, no error code and no
  check order.
- **`tickets/T46-no-claim-without-records.md`** lands `NothingClaimed`, the rule that
  emits it and the two `requires: limit >= 1`, with wire row 4 and a `PullOutcome`
  variant. Both tickets edit the Pull rules: this one adds `expires_at` to the two
  `Batch` emissions and touches no guard. `NothingClaimed` is T46's to land, with the
  argument list step 3's answer gives: whichever of the two tickets lands second
  brings it in line.
- **`tickets/T42-clock-model.md`** owns what `now` is, what a tick reports and the
  Rust's clock read on a publish refused for an equal rank. This ticket emits
  `now + config.lease_ttl` as the rules already compute it, leaves `TickReport` and its
  `lapsed` leases as they are, and moves no clock read.
- **`tickets/T45-drop-joining.md`** removes joining and the publisher argument of
  `Publish`. If it has merged, the fixtures, the double's guide and the wire drivers
  have no joins; if it has not, they keep them. The confirmed rule has an answer name
  the caller, and while `Publish` takes a publisher the caller is the publisher. So
  the landing order says what `Published` names and which ticket takes the publisher
  out:
  - *T45 merged before this ticket's step 1.* `Published` lands with no publisher, in
    the module and in the model.
  - *T45 merges while this ticket runs.* This ticket's closing merge, step 10, takes
    the publisher out of everything this ticket put it in.
  - *This ticket merges first.* `Published` names the publisher in the module and in
    the model. T45 then removes it with the trigger's argument, since an emission
    cannot name what its trigger no longer binds. T45's text predates decision 0025:
    its Non-goals say "no change to what an action answers", and its Files touched
    name the `Publish` trigger and not the emissions. Bringing T45 in line is its
    owner's work. This ticket's hand-back says that `Published` landed with a
    publisher and lists each place that carries it, for T45's executor.
- **`tickets/T48-bound-rank-to-signed-64-bit.md`** lands `RankOutOfRange` and wire rows
  5 and 6, among them "on the batch route one such row refuses the whole batch". This
  ticket keeps the batch route's 200 and its row values and adds nothing for a rank out
  of range.
- **`tickets/T49-pocket-position-when-active.md`** has landed, and this ticket starts
  from its merged text. It added `ensures: pocket.position = null` to
  `ReleaseIdlesEmptyPocket` and changed the owning test of S055. This ticket adds
  another `ensures` to that rule and changes the same test's release.
- **`tickets/T47-start-rule-and-config-bounds.md`** and this ticket meet only in the
  catalog's counts.
- **`tickets/T39-decide-q2-q6.md`** requires every scenario from S001 to S093 to pass
  with its test unchanged when its switch is off. This ticket changes the tests named
  under "What exists today"; if T39 lands second, its "unchanged" is measured against
  the tree with this ticket in it.
- **`tickets/T53-pockets-as-object-storage.md`** explores a separate note and lands
  nothing of the contract.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The emissions and the
  enums land, and pass `just check-specs` and `just analyse-specs`, before any test or
  code.
- **A gate that cannot fire: the enum's values.** The pinned checker does not check
  that a value given in an emission is one of its enum's, so a green run says nothing
  about it. It is held by reading and by tests: the Rust's `PublishOutcome` and
  `PocketFate`, the service's wire names and the double's values are compared with the
  module's six.
- **A gate that cannot fire: the reply's shape.** A wire test that reads one field of a
  reply passes while a field that should have gone is still sent. Every wire test of a
  changed reply asserts the whole body.
- **A gate that cannot fire: a repeat that answers a stale time.** With the clock still,
  a first mark and a repeat answer the same `expires_at`, and so would an answer read
  before the lease was extended. The tests move the clock between the two.
- **A gate that cannot fire: tags without a witness.** A test that keeps a
  `when-set`, `when-presence` or `transition-edge` tag for a released lease, and no
  longer observes one, pins nothing. See "What a release stops showing".
- **Gates outside `just check`.** `just python-double`, `just test-loadgen`,
  `just semver` and `just verify-quint` are not part of `just check`. Each is run by
  name, and the load generator itself is run by hand, since nothing else exercises its
  parse of an ack's reply.
- **Half a contract.** The library, the service, the load generator and the double land
  together. A library that returns `expires_at` under a service that still names an
  `outcome`, or a double that still answers `None`, is a defect.
- **A public surface changes.** `SettleOutcome` leaves the crate root and the return
  types of `Queue::ack`, `Queue::nack` and `Queue::release` change. `just semver`
  reports it, both Unreleased sections of `CHANGELOG.md` record it, and each new or
  changed public item keeps invariant 3 and has a doctest.
- **The wire changes for every client.** The ack and nack replies lose `outcome` and
  the release reply gains `lease_id`. `docs/reference/http-api.md` and `CHANGELOG.md`
  say so in the same change.
- **The walk's model moves with the code.** The invariant walk predicts every answer,
  so a model left unchanged fails loudly; a walk that stops reading the released lease
  without another source lets a lease leave the registry unexplained.
- **The double's guide is a doctest.** Each line of `double/README.md` that calls an
  action now prints its answer, and `tests/test_guide.py` fails until the page shows
  it.
- **The small denominator.** A new branch in the service's reply code has its test, or
  coverage falls below 90%.
- **lychee and typos over `tickets/`.** The hand-back notes write paths and test names
  as code spans, never as links.

## Goal

Every action answers what decision 0025 decided, in every layer. In
`docs/specs/pachinko.allium` the five Publish rules emit `Published` with one of
`created`, `new_key`, `superseded` and `stale`; both `Batch` emissions carry the lease's
`expires_at`; `Renew` emits `Renewed`; the four mark rules emit `Marked`, the same for a
first mark and a repeat; and the two Release rules emit `Released` with `queued` or
`idle`. The six values are declared in the form steps 2 and 3 settle. The Quint model's
`answer` carries the same for the actions it models. In the Rust library ack and nack
return the lease's `expires_at`, `SettleOutcome` is gone, and release returns the fate
and the lease's id. Over HTTP the ack and nack replies are `{"expires_at": ...}` with no
`outcome` field, the release reply is `{"pocket": ..., "lease_id": ...}`, and the two
publish routes answer as before. The double returns an answer from publish, renew, ack,
nack and release, its `Batch` carries `expires_at`, and `double/SPEC-NOTES.md` says
finding 2 is answered. The handbook, the catalog and the load generator agree.

## Non-goals

- No refusal, no refusal's name, no check order and no error code: those are
  `tickets/T52-refusals.md`'s. An equal-rank publish stays refused as it is today.
- No change to how a lease action names its lease. The seven lease rules go on binding
  a `Lease` until T52 lands the lookup.
- No change to the lease's id, its type, its text form or the lease view:
  `tickets/T50-lease-id.md`'s.
- No `NothingClaimed`, no `requires: limit >= 1` and no change to a Pull rule's guard:
  `tickets/T46-no-claim-without-records.md`'s. One exception: if T46 has merged and
  step 3's answer adds an argument to `NothingClaimed`, this ticket adds that argument
  to the emission (step 4), to what the model hands back for it (step 5) and, where
  that answer has the double carry it, to what the double hands back (step 8), and
  changes nothing else T46 landed.
- No change to what a tick reports, to `TickReport` or to any clock read:
  `tickets/T42-clock-model.md`'s.
- No change to `PublishOutcome` or `PullOutcome` in the Rust, to the single `PUT`'s
  reply, to the batch route's reply or to the pull's and the renew's replies.
- No fifth publish outcome for a deferral or for a revival, and nothing in an ack's or a
  nack's answer that tells a first mark from a repeat. Both were put and lost.
- No `ended_at` and no ended `Lease` in a release's answer, in any layer.
- No new inspection seam and no new item in the `testing` feature, unless step 3's
  answer asks for one.
- No ack, nack or renew added to the Quint model, and no clock: the model's header
  lists them under "Not yet modelled", and the tickets named there add them.
- No edit to finished tickets that quote today's answers; they record what was true
  when they ran.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | The six values in the form steps 2 and 3 settle; `Published` in the five Publish rules; `expires_at` in the two `Batch` emissions; `Marked` in the four mark rules; `Renewed` in `Renew`; `Released` in the two Release rules; the Vocabulary entry for a batch; the arguments of each of those emissions as step 3's answer leaves them, and of `NothingClaimed` only if T46 has merged and that answer changes them; the publisher in `Published`, only while `Publish` takes one |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt` | Only where that tree holds each path: what a step hands back, the model's `Answer` and `answer`, for the publish and release rules the model has, and for the `Batch` and `NothingClaimed` where step 3's answer changed their lists, with the effects and properties that read it; each mutant patch the edit breaks, re-cut; the trace fixtures, regenerated if they exist, with their generator; and in each replay that exists, what it compares of an answer |
| `crates/libpachinko/src/queue/settle.rs`, `queue/renew.rs`, `queue/types.rs`, `queue.rs`, `lib.rs` | shared, own lines | `ack` and `nack` return the lease's `expires_at`; `SettleOutcome` removed; `release` returns the fate and the lease's id; the doc comments, the doctests, the table in `lib.rs` and the exports |
| `crates/libpachinko/tests/queue/settle.rs`, `lease.rs`, `expiry.rs`, `decay.rs`, `fixture.rs`, `invariants.rs`, `walk.rs`, `walk/model.rs`, `identity.rs` | shared, own lines | The answers of S040, S042, S047, S063, S067, S068, S077, S084, S086 and S095; the releases of S053, S055, S057, S066, S095, S101, `Ending::end` and the stamping test; the two revive corners; the walk's model and what it reads of a release; the new obligations' tags |
| `crates/libpachinko/tests/queue/publish.rs` | shared, own lines (ruled into scope 2026-12-11, `T51-3` `C07`) | The `enum-comparable.PublishOutcome` test and the `S108` revive corner |
| `crates/libpachinko/src/queue/leases.rs` | shared, own lines, only if step 3's answer asks for it | A unit test of a release's ended lease, in the module that ends it |
| `crates/libpachinko/benches/workloads.rs`, `crates/libpachinko/README.md` | shared, own lines | Only where a signature, a table or an example is made false |
| `crates/pachinko/src/http/leases.rs`, `actor.rs`, `http.rs` | shared, own lines | The ack and nack replies as `{"expires_at": ...}`; `settle_outcome` and its test removed; the release reply with `lease_id`; the commands' reply types |
| `crates/pachinko/tests/http.rs` | shared, own lines | The whole bodies of the ack, nack and release replies in `ack_marks`, `nack_marks`, `release_requeues`, `old_lease_fenced`, `ack_resets_count` and `shared_id`; the comments on `changed_mark_refused` and `nack_resets_count` |
| `loadgen/src/client.rs`, `loadgen/src/workloads.rs` | shared, own lines | `ack` reads the reply wire row 1 gives, with a unit test of that parse; `release` as wire row 9 gives it |
| `docs/reference/http-api.md`, `docs/reference/api.md`, `docs/explanation/architecture.md`, `docs/project/terminology.md` | shared, own lines | The ack, nack and release rows and the prose on what each answers; the lease actions' return values; the sentence that an ended lease is returned to the caller; the Batch row |
| `README.md` | shared, own lines (ruled into scope 2026-12-11, `T51-3` `C07`) | The ack, nack and release answers in its three sequence diagrams |
| `docs/reference/testing.md` | shared, own lines | Each row whose test is renamed or whose description is made false; any new row for a revive corner; the counts |
| `CHANGELOG.md` | shared, own lines | Both Unreleased sections |
| `double/pachinko_double/queue.py`, `publish.py`, `settle.py`, `pull.py`, `model.py`, `__init__.py` | shared, own lines, if the base holds `double/` | The answers of publish, renew, ack, nack and release; `expires_at` in `Batch`; the six values, beside the enums `model.py` holds, if they are declared as types; the exports; the docstrings that say an action answers nothing |
| `double/tests/fixtures.py`, `test_publish.py`, `test_deferral.py`, `test_expiry.py`, `test_endings.py`, `test_ack_nack.py`, `test_settle.py`, `test_pull.py`, `test_interface.py`, `test_coverage.py` | shared, own lines, if the base holds `double/` | `publish_answers_nothing` replaced by an assertion on the outcome; every `assertIsNone` of an action; the batch's `expires_at`; the revive corners; the pinned lists of names, if a name is exported; `SCENARIO_COUNT`, only if step 6 adds a catalog row |
| `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/*` | shared, own lines, if the base holds `double/` | The guide's session and its prose; finding 2, N13, N24 and N32, the table of what each trigger answers, the rulings table and its flowchart; a figure or its alt text only if made false |
| `tickets/README.md` | shared, own lines | T51's Status cell |
| `tickets/T51-answers.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial reviews follow `CONVENTIONS.md` §14 with one delta.
The adversarial reviews use Codex with `-m gpt-6.2-sol` at high reasoning effort, in
place of the model `CONVENTIONS.md` §14 prints, by the maintainer's instruction, as the
hand-back of `tickets/T43-caller-contract.md` records under "Deltas from this ticket's
text, by the maintainer's instruction (2026-12-07)".
The command also takes `< /dev/null`, and `-o` names a last-message file that is then
copied to the findings file, since a read-only Codex cannot write one. Confirm the flags
with `--help` on the day.

0. **The worktree and the baseline.** Create the branch `ticket/t51-answers` and its
   worktree from `main`, after T43 and T50 have merged (`CONVENTIONS.md` §11). If
   `main` does not hold `double/` or `quint/pachinko.qnt`, **stop and ask** the
   maintainer which base to use, as T43 did: it ran from `origin/quint-spec`, which
   holds both. Run `just initialize` (network, authorised by this step). Run
   `just check` before any edit and quote its last line as the baseline. A red baseline
   is a defect of the base, not this ticket's work. Before any edit, run once each
   search under Verification that must later find nothing: each must match now, which
   shows it can.
1. **The merged state.** Read `docs/decisions/0025-caller-contract.md` in full and
   quote, with its commit, the sections this ticket restates. If
   `tickets/T43-caller-contract.md` or `tickets/T50-lease-id.md` is not `status: done`
   on the base, or the module's `Batch` does not name its lease by the id T50 landed,
   stop and tell the maintainer. Then note, for each of T39, T45, T46, T48, T49, T52
   and any follow-up of T42 that has merged, whether it changed a rule this ticket
   adds an `ensures` to, a test or a page this ticket edits, the catalog's next free
   id, or the Quint model.
2. **The plan, and the forms of the six values.** Use the `plan-change` skill. Re-read
   everything "What exists today" names, correct each line number, and settle the
   unverified points listed there. Run `just plan-spec pachinko` and keep its output
   for comparison. Then try each form of the six values against the pinned checker
   and the language reference, as decision 0025 tried its variants: apply the form to
   the module uncommitted, run `just check-specs` and `just analyse-specs`, keep both
   outputs under `ai_tmp/`, and restore the module, with `git status --short` printing
   nothing for `docs/specs` afterwards. Try at least:
   - forms A, B and C of the table in Context. B is the positive control: it must
     still fail with the unused-enum diagnostic, or the checker has changed and the
     table is stale;
   - form A with one value the enum does not declare. If it still passes, the gate
     cannot check a value's membership, and the hand-back says so;
   - every form the language reference defines that makes a named enum referenced,
     read from the reference on the day. Quote the sentence of the reference each
     form rests on, with its line.

   For each form record: the text, both exit statuses, the diagnostics, whether it
   declares the two enums, whether the reference defines its spelling and where, and
   every declaration it adds beyond the two enums. Write down, before any test: the
   module's lines to add; the Rust return types, with release returning
   `(PocketFate, LeaseId)`, today's pair with the ended `Lease` replaced by its id, a
   pair the record names no type for; what the double's five actions return, as
   Context has it, with `renew` returning the lease's `expires_at` as `ack` and `nack`
   do, and `release` returning the fate and the lease's id as the Rust's does; the
   tests to change and to add; and each page and note to change. The Rust's pair, the
   double's renew and what the double's release carries beside the fate are this
   ticket's reading, not rulings: say so in the hand-back.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T51-1, over the trial's
   outputs and the questions as step 3 will put them. Does each quoted result match
   its output file? Was the module restored? Is any form that passes missing from the
   question? Does a question lead the maintainer, or put something decision 0025
   already decided?
3. **Authorisation required: the form of the six values, a released lease, and which
   arguments an answer names.** Put
   each of these to the maintainer, quoting this ticket's Context and step 2's
   evidence:
   - **The form of the six values**, unless step 2 found a form that declares the two
     enums, is spelled as the language reference defines, and adds no declaration
     beyond them. If it found one, land it, say so here and skip this question.
     Otherwise put every form that passes both recipes, each with what it lacks: for
     form A, that the reference does not define the qualified spelling and the checker
     does not check the value; for any other, each declaration it adds that no answer
     names. Form C is not a spelling of what was confirmed: it declares no enum, where
     the option chosen and the record both say declared enums, and the reference calls
     a bare identifier in an emission a checker warning. If it is put, put it apart
     from the others, as a change to the confirmed answer that only the maintainer can
     make. The answer "Confirm the four
     (Recommended)" confirmed the names. The option it chose read "Published, Renewed,
     Marked, Released, with the six lower-case values as declared enums.", as the
     hand-back of `tickets/T43-caller-contract.md` has it where it lists "The options
     the second pass put"; quote it in the question. The record states the values as
     declared enums; recommend nothing beyond what the option and the record say.
   - **A released lease.** Once a release returns the fate and the lease's id, nothing
     the Rust makes public carries a released lease or, for a release that makes no
     superseded record and no dead letter, its `ended_at` (Context, "What a release
     stops showing"). Ask what the tests rest on for `lease.status = released` and
     `lease.ended_at = now`. The options this ticket can see, none of which re-opens
     the ruling on what a release answers: a unit test in the module that ends the
     lease, where the ended lease is still in reach (decision 0009); the entries
     stamped from `ended_at`, where a release makes one; or a statement that the clause
     is read from the code, as `docs/reference/testing.md` allows under "What no test
     can see is said". Ask also whether `LeaseStatus::Released` stays in the public
     enum; this ticket leaves it unless told otherwise.
   - **Which arguments an answer names.** The rule the maintainer confirmed says an
     answer or a refusal "names the caller and the arguments it answers". No answer
     says whether that is every argument of the trigger, and decision 0025 says so
     under "What the draft chose that no answer fixes". The caller is not part of the
     question: the rule has an answer name the caller under either reading, so while
     `Publish` still takes a publisher `Published` names it. Say so in the question,
     with which ticket removes it ("The other tickets"), so that the maintainer can
     object, and do not put it as an option. Put the two readings, each
     with what it changes, and recommend nothing beyond the evidence:
     - *Every argument of the trigger.* `Published` gains the rank and the payload.
       `Batch`, `NoPocketAvailable`
       and `NothingClaimed` gain the `limit`. `Renewed`, `Marked` and `Released` name
       the lease the rule looked up: ask whether that names the `lease_id` the trigger
       carries once `tickets/T52-refusals.md` lands, or whether each is to name the id
       itself. A refusal carries every argument too, the payload of a refused publish
       among them.
     - *The arguments that tell which action is answered.* The lists stand as
       drafted, with the publisher in `Published` while `Publish` takes one. A
       refusal then carries its name and those arguments, and not, for one, the
       payload of a refused publish. The two guarantees `tickets/T52-refusals.md`
       lands close by saying that a refusal tells the caller its name and what the
       caller sent, after the answer to point 3 beside the nine, "The name and what
       was sent (Recommended)". Ask whether that sentence stands as worded under
       this reading, or how it is to read: T52 lands it as this answer leaves it
       and does not reword it alone.

     Under either reading the Rust's return values and the wire's replies stay as
     Context has them, since by the same rule they "need not repeat what the caller
     sent", and the double returns what Context gives it unless the answer says
     otherwise. An answer that changes a list is landed by the ticket that lands that
     emission: this ticket for `Published`, `Renewed`, `Marked`, `Released` and the
     `Batch`; `tickets/T52-refusals.md` for what a refusal carries and for an answer
     that names `lease_id`. `NothingClaimed` is brought in line by whichever of
     `tickets/T46-no-claim-without-records.md` and this ticket lands second: by T46 if
     it has not merged, and by this ticket, as its one edit of anything T46 landed, if
     T46 has merged with the drafted list. No follow-up otherwise touches `NoPocketAvailable`: if the answer
     changes it, ask which ticket lands that.

   Stop until the maintainer answers, and quote each answer in the hand-back, dated. An
   answer that names something outside these points is a new design: record it and
   stop again.
4. **The specification.** Use the `spec-change` skill. Land the lines listed under "The
   text this ticket adds to the module", with the six values in the form step 3 fixed
   and each emission's arguments as step 3's answer leaves them, on T50's merged text.
   If the tree's `Publish` takes a publisher, each `Published` names it. If T46 has
   merged and step 3's answer adds an argument to `NothingClaimed`, add it to the
   emission T46 landed, the one line this ticket changes of T46's.
   Add no `requires`, change no guard, and leave the `when` of every rule as it is.
   Reword the Vocabulary entry for a batch so that it names the lease's `expires_at`.
   Run `just check-specs` and `just analyse-specs`, then `just plan-spec pachinko`, and
   list every obligation that appeared, went or changed id against step 2's output. The
   list should hold the two `enum-comparable` ids if the enums are declared, and nothing
   else; any other difference is explained before the work goes on.
5. **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   its base or after its closing merge or rebase. That model is derived from this
   specification and never leads it, so the same change updates it wherever it models
   what this ticket changes: the same-change rule in `AGENTS.md`, and
   `docs/decisions/0022-quint-model-of-the-queue.md`, the record that introduced the
   model. Read the condition again after the closing merge: if the merge brought in the
   model, `quint/traces/` or a replay the base did not hold, or changed
   `quint/pachinko.qnt` or a patch under `quint/mutants/`, this step is done again then,
   against the merged tree, before any gate runs.

   What this ticket touches in the model is what a step hands back: the type `Answer`
   and the ghost `answer`. In this order:
   - Give `Answer` a variant for `Published`, carrying the pocket key, the record key
     and the outcome, and one for `Released`, carrying the consumer, the lease and the
     fate, under the module's names, with whatever step 3's answer added to either
     list in the module, and with the publisher in `Published` while the model's
     publish step carries one (`StepPublish` does at `2c55524`). Each Publish rule
     the model has hands back
     `Published` with its outcome, and each Release rule it has hands back `Released`
     with its fate, where each hands back `NoAnswer` today; `effect_<Rule>` asserts
     the new value. The joins, a refused step and `UnansweredStepChangesNothing` keep
     `NoAnswer`.
   - Every other answer of the model follows what step 4 landed for it in the
     module. If step 3's answer added an argument to the module's `Batch`, the
     model's `Batch` gains it: at `2c55524` `StepPull` carries the `limit` and the
     model's `Batch` does not. If T46 has merged, brought `NothingClaimed` into the
     model, and step 4 added an argument to its emission, the model's
     `NothingClaimed` gains it. `NoPocketAvailable` moves only with the ticket the
     maintainer named for it at step 3. Each `effect_<Rule>`, property, witness and
     mutant that builds or matches the changed answer follows.
   - Re-read every definition that reads `answer` or matches on it, and say in the
     hand-back that each still means what it meant.
   - Change nothing for a behaviour the model's header lists under "Not yet
     modelled", and say so in the hand-back. At `2c55524` that covers
     `DeferBehindHeldVersion`, `ReleaseIdlesEmptyPocket`, ack, nack and renew, and
     every timestamp, so the model's `Batch` gains no `expires_at` and no step hands
     back `Renewed` or `Marked` until the tickets named there add them. If one of
     those has landed by the time this ticket runs, its rule hands back its answer
     here.
   - Re-cut each mutant patch under `quint/mutants/` that the edit breaks, keeping its
     mutation and the property it names, and list each in the hand-back. The six
     patches named under "What exists today" carry the line this step changes; check
     every other patch by applying it.
   - If `quint/traces/` exists, read `just --summary` before anything is run for it.
     If that lists no `quint-traces`, stop and ask, running nothing in its place. If
     it lists one, run `just quint-traces` to regenerate the fixtures, changing
     `scripts/quint-traces.py` where a witness changes, and keep each replay that
     exists green: the Rust test under `crates/libpachinko/tests/queue/walk/` in
     `just test`, and `double/tests/test_replay.py` in `just python-double`. Say what
     each replay compares of an answer. A field or a step the model gained is either
     mapped there or added to that replay's own list of what it does not compare,
     beside the ticket that will map it, and a step only with the maintainer's answer
     on which ticket that is.
   - Then run `just check-quint`, and `just verify-quint` if the recipe exists. The
     fixtures come before the two gates: where the landing tree's gates check the
     model against its fixtures, both fail on a model whose hash the fixtures do not
     record. Read what that tree's recipes check and say so in the hand-back. At
     `2c55524` neither reads a fixture, since `just check-quint` typechecks the model
     and `just verify-quint` runs its properties, witnesses and mutants, and the
     `Justfile` has no `quint-traces` recipe, which is why the recipe list is read
     before that recipe is run.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T51-2, over the
   specification diff and the model diff, before any test or code. Is every added
   line one this ticket lists, and is each of the twelve `ensures` on the rule the
   contract names, with the outcome or fate that rule's row gives? Did any rule gain a
   `requires` or lose a guard? Do both `Batch` emissions carry `expires_at`? Does a
   refused or unanswered step still hand back nothing in the model? Was a mutant
   re-cut into one that no longer breaks the property it names?
6. **The tests, red first.** Derive each from the changed clauses, and show each
   changed or new test failing against the unchanged code, with the failures quoted.
   Where a test now expects another return type, the library's suite does not compile
   against the unchanged code: quote that compile error as the red run, and say that it
   shows the type and not the value. Step 7 shows the value by breaking the code. The
   wire tests and the double's tests compile, and each is red on its own assertion,
   the double's ports of the two revive corners among them. The Rust's two revive
   corners cannot be red: a missing key in a pocket that exists already answers
   `NewKey` (`crates/libpachinko/src/queue/pockets.rs`, `raise`). Name them as tests
   that pass when first run, with that reason, and show each biting at step 7.
   - **Ack and nack.** Each test named under "What exists today" asserts that the
     answer is the lease's `expires_at`: `now + lease_ttl` on the fixture's clock, and
     equal to the lease read's `expires_at` after the action. S084 moves the clock
     between the first mark and the repeat and asserts that each answers the
     `expires_at` of its own time. A refused ack or nack still answers its refusal and
     changes nothing.
   - **Release.** Each test asserts the fate and that the id returned is the id the
     pull handed out. What each asserted of the ended lease moves as step 3 decided,
     and a tag whose obligation the test no longer observes moves with the assertion
     or is listed in the hand-back with the reason.
   - **Publish.** The Rust's tests of the four outcomes stand. Add the two revive
     corners, each asserting `NewKey`: a publish of a key the idle pocket held and
     lost, and a publish into a parked pocket with no records. Put each in the owning
     test of a row whose description covers it, or in a new row under the catalog's
     next free id at the time, never an id assumed here.
   - **The walk.** The model in `walk/model.rs` predicts the new answers, and the walk
     stops reading the lease a release returned; where it needs the ended lease for
     `check_transitions`, it takes it as step 3 decided. The labels the walk must reach
     stay.
   - **The wire.** Each driver named under "What exists today" asserts the whole body:
     an ack's and a nack's reply equals `{"expires_at": ...}` with the value the lease
     read then shows, as `renew_extends` does for a renew, and a release's reply
     equals `{"pocket": ..., "lease_id": ...}` with the id the batch carried. The
     batch route's test, driver `per_row_outcomes` in `tests/batch_publish.rs`, is not
     edited and stays green: it is wire row 2's pin.
   - **The new obligations.** If the enums are declared, tag one test for each
     `enum-comparable` id with what step 4 read that obligation to require.
7. **The code.** Use the `rust-change` skill. The library first, then the service, then
   the load generator, in one commit or in commits that each leave `just check` green.
   - **The library.** `Queue::ack` and `Queue::nack` return
     `Result<Timestamp, LeaseActionError>`, the `expires_at` the action left on the
     lease, as `Queue::renew` does. `SettleOutcome` is removed from `queue/types.rs`
     and from the crate root. `Queue::release` returns the fate and the lease's id,
     and the ended `Lease` stays inside the queue for `keep_ended`. `Lease`,
     `LeaseStatus` and `TickReport` stay. Every doc comment, doctest and the table in
     `lib.rs` that names an answer says the new one. The doctests on `Lease` and on
     `DeadLetter` read the lease a release returns; once it returns none, a lapse
     reported by `Queue::tick` is the one public source of an ended `Lease`, so each
     doctest takes its lease from there or asserts what a release still shows.
   - **The service.** The `Ack`, `Nack` and `Release` commands carry the new reply
     types. The ack and nack handlers answer the renew's shape, `{"expires_at": ...}`
     in milliseconds since the Unix epoch; `SettleReply`, `settle_outcome` and
     `every_settle_outcome_has_its_name` go. `ReleaseReply` gains `lease_id`, written
     as a batch's `lease_id` is. `publish_outcome`, `row_outcome` and the pull's and
     the renew's replies are not edited.
   - **The load generator.** `Client::ack` accepts a 200 that carries `expires_at`,
     with a unit test of that parse beside the batch reply's, and `Client::release`
     reads the reply wire row 9 gives. Run `just test-loadgen`. Then run the service
     on the loopback address and `just loadgen consume` against it with a short
     window and a small fill (`just loadgen --help` lists the flags), and quote the
     run: a run with any error prints no rate and exits non-zero.

   Run `just fmt-check`, `just clippy`, `just test`, `just coverage`, `just doc`,
   `just effects` and `just semver` as the change needs them, and quote the
   `just semver` report. That recipe is advisory before 1.0 and is expected to exit
   non-zero here: removing `SettleOutcome` from the crate root is a deliberate break.
   The report must name it, and anything it names that this ticket did not remove or
   change is explained before the work goes on.

   Then show that the tests bite (`docs/reference/testing.md`, "A test that passed when
   first run is shown to bite"). Break the code on purpose, one break at a time, quote
   the named test failing, and undo the break: an ack that answers the `expires_at` the
   lease had before the action; a release that answers the other fate; a release that
   answers an id other than the lease's; a publish of a missing key into a pocket that
   exists that answers another outcome than `NewKey`, which each revive corner must
   catch; and, in the service, an ack reply that still carries an `outcome` field
   beside `expires_at`.
8. **The double**, if the base holds it.
   - `Queue.publish`, `renew`, `ack`, `nack` and `release` return the answer their rule
     hands back through `Outcome.answer`, as step 2 wrote it down: each of the five
     Publish effects answers its outcome, each of the four mark effects and `Renew`'s
     the lease's `expires_at`, and each Release effect its fate with the lease's id.
     Step 3 Q7 ruled that the double's release answers `(PocketFate, lease_id)`, the same
     fate and lease id as the Rust (`release` tests assert the full pair).
     `Batch` gains `expires_at`. Where step 3's answer changed an emission's list in
     the module, the `Batch`'s or, if T46 has merged, `NothingClaimed`'s, the
     double's value for that answer gains the argument only if that answer says the
     double carries it; if it does not say, ask before the double moves, since the
     rule lets a reply leave out what the caller sent and no answer says which the
     double is. The outcome's and the fate's values are the module's
     six, in the form step 3 fixed. The revive rules and the `Freed` rules answer
     nothing, so one outcome still hands back one answer.
   - `fixtures.publish_answers_nothing` goes; each caller asserts the outcome its
     Publish rule answers, the deferrals `superseded` among them. Each `assertIsNone`
     of an ack, nack, renew or release becomes an assertion on the answer: the lease's
     `expires_at`, or, for a release, the fate and the lease's id, which is the id the
     pull handed out. The ports of S027 and S036 assert the batch's
     `expires_at`. Port the two revive corners. If step 6 gave a corner a catalog row
     of its own, tag its port with the new id and raise `SCENARIO_COUNT` in
     `tests/test_coverage.py`, which pins the catalog's count (93 at `2c55524`). If the
     answers add a name to what
     `__init__.py` exports, update `tests/test_interface.py`, which pins the lists.
   - `double/README.md`: every line of the session that calls an action shows the
     answer it now prints, and the prose that says the other actions answer nothing
     says what they answer. `tests/test_guide.py` runs the page.
   - Run `just python-double`.
   - `double/SPEC-NOTES.md`, in the form the answered findings already use: finding 2
     is answered and applied, with the answers of 2026-12-07 and decision 0025; N13,
     N24 and N32 each gain the ruling and say what the double now does; the table of
     what each trigger answers shows the three columns as they now stand; the rulings
     table gains the row for 2026-12-07 and its flowchart no longer says finding 2
     stayed open. The ruling of 2026-11-19, under which the double's publish answers
     nothing, stays in the table as history, marked as replaced. Leave to
     `tickets/T50-lease-id.md` and `tickets/T52-refusals.md` what the notes say of
     the lease's id, of an ended lease being forgotten and of the refusals. Cite notes
     by N-id and finding number. Change a figure under `double/diagrams/` or its alt
     text only if this ticket makes it false.
9. **The handbook and the catalog.** Use the `review-docs` skill for every page in
   Files touched.
   - `docs/reference/http-api.md`: the ack and nack rows answer 200
     `{"expires_at": ...}`; the release row answers 200 with `pocket` and `lease_id`;
     the prose says an ack or a nack answers the lease's new `expires_at`, the same for
     a first mark and a repeat, and that a repeat is not told apart; the page says what
     `lease_id` in the release reply is. Leave the publish rows, the pull row, the
     refusals and the text on the lease id's form as they are.
   - `docs/reference/api.md`, `docs/explanation/architecture.md` and
     `docs/project/terminology.md`: what `ack`, `nack` and `release` return; the
     sentence that an ended lease is returned to the caller; the Batch row.
   - `docs/reference/testing.md`: each row whose test was renamed, each description
     made false, any new row and the counts. S084's description holds but for the
     later `expires_at`, as decision 0025 says.
   - `CHANGELOG.md`: both Unreleased sections record the change. Where an Unreleased
     entry states what this ticket removes, correct that entry rather than leave two
     that disagree: nothing of either crate has been released.
   - `crates/libpachinko/README.md`: the signatures, the table of answers and the
     example.

   Run `just check-docs`.
10. **Close.** Use the `project-check` skill. Run `git fetch origin` (network,
    authorised by this step) and merge the base step 0 named, or rebase onto it: the
    remote-tracking branch as that fetch left it, `origin/main` or the `origin/`
    branch of another base, and never a local branch of the same name, which the
    fetch does not move. Read
    step 5's condition again against the merged tree, and do that step again if the
    merge brought in or changed the model, a mutant patch, the fixtures or a replay.
    Re-read what any ticket merged since step 1 changed in the lines this ticket
    touches. If `tickets/T45-drop-joining.md` merged meanwhile, `Publish` no longer
    binds a publisher: take the publisher out of the five `Published` emissions and
    out of the model's `Published`, with each mutant, fixture and replay line that
    carries it, before any gate runs.

    **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T51-3, over the whole
    diff, both lenses. Can the gate pass while an ack still answers an `outcome`, in
    the library, over HTTP, in the load generator or in the double? Does any layer
    answer something the module does not name, or tell a first mark from a repeat?
    Does any test keep a tag for a released lease it no longer observes? Does any page,
    doc comment, docstring or note still state an old answer? Is a refusal, a guard or
    the lease's id changed anywhere? Is every `// obligation:` id in
    `just plan-spec pachinko`'s output?

    Rerun Verification at the resulting commit, set `status: done` here and in
    `tickets/README.md`, write the hand-back notes, each quoted output headed by its
    commit, commit, and confirm that `just check` ends with
    `All checks passed and the worktree is unchanged.` and `git status --short` prints
    nothing.

    **Authorisation required:** pushing the branch and opening the pull request are
    each asked for separately.

## Acceptance criteria

- The baseline `just check` line is quoted, headed by its commit, and each
  must-find-nothing search of Verification is shown matching before any edit, the
  search over the module's diff by the line Verification feeds its pattern.
- Step 1 quotes decision 0025 with its path and commit, and says which of the other
  tickets had merged.
- Step 2's trial is in the hand-back: for each form, its text, both exit statuses and
  diagnostics, and what it declares, with the module restored after each. Form B is
  shown failing.
- The maintainer's answers at step 3 are quoted with their dates, and nothing before
  them chose a form, a witness or a reading of which arguments an answer names. Each
  emission this ticket lands carries the arguments that answer gives, and `Published`
  names the publisher if the landed `Publish` takes one. An answer that has `Renewed`,
  `Marked` and `Released` name `lease_id` itself is `tickets/T52-refusals.md`'s to
  land, and the hand-back says it was left to T52. If T46 had merged and the answer
  added an argument to `NothingClaimed`, its emission carries it. If the form question
  was skipped, the hand-back names the form and quotes the reference's sentence that
  defines it.
- In `docs/specs/pachinko.allium`: each of the five Publish rules emits `Published`
  with the outcome its row of the contract gives; both `Batch` emissions carry
  `expires_at: at + config.lease_ttl`; `Renew` emits `Renewed`; each of the four mark
  rules emits `Marked` with the same arguments; each Release rule emits `Released` with
  its fate; and the Vocabulary entry for a batch names `expires_at`. No rule gained a
  `requires`, and no `when` changed. `just check-specs` and `just analyse-specs` pass
  with no diagnostics and no findings.
- The hand-back lists the obligations `just plan-spec pachinko` gained against step 2's
  output, and no `rule-failure` id moved.
- Where the tree holds `quint/pachinko.qnt`: every Publish and Release rule the model
  has hands back its answer, `Published` with the publisher while the model's publish
  step carries one; the model's `Batch` (noting the not-yet-modelled `QM09` exception
  for `Batch.expires_at`), and its `NothingClaimed` if it has one, carry each argument
  step 4 added to their emissions in the module; a refused or
  unanswered step hands back nothing, each
  re-cut mutant is listed with the property it still breaks, and `just check-quint`
  passes, with `just verify-quint` where the recipe exists. The hand-back says what
  that tree's gates check of the fixtures.
- If step 6 gave a revive corner a catalog row, its id is tagged in both suites and the
  counts in `docs/reference/testing.md` and `double/tests/test_coverage.py` match.
- In the library and in the double, an ack and a nack set and answer the lease's
  `expires_at`, equal to `at + lease_ttl` (`at` the later of the clock and the queue's
  latest time) and to the lease read's value, for a first mark and for a repeat (a repeat
  may answer the same `expires_at` in the same millisecond or with the clock behind
  `latest`). Nothing in the answer tells the two apart.
- In the library, `SettleOutcome` is gone and `Queue::release` returns the fate and the
  id the pull handed out, for a requeued pocket and for an idled one (`(PocketFate,
  LeaseId)` by this ticket's reading). In the double, `release` answers the same fate
  and the same id (`(PocketFate, int)`, ruled at Step 3 Q7).
- In the double, a publish answers `created`, `new_key`, `superseded` or `stale` as the
  contract's table gives, a deferral `superseded` among them, and `Batch` carries the
  lease's `expires_at`.
- A publish that revives an idle or a parked pocket answers what its Publish rule
  answers, in the library and in the double, the two corners included, each pinned by a
  test.
- Over HTTP an ack's and a nack's reply is exactly `{"expires_at": ...}`, a release's is
  exactly `{"pocket": ..., "lease_id": ...}`, and the batch route's test is unedited
  and green. Each changed wire test was red before the code changed, and the red output
  is quoted.
- The tests named under "What a release stops showing" assert what step 3 decided, and
  each tag there is on a test that observes its obligation or is listed in the
  hand-back with the reason.
- `just test-loadgen` passes, and a `just loadgen consume` run against the changed
  service is quoted with its exit status.
- No doc comment, page, docstring or note says that an ack or a nack answers `acked` or
  `nacked`, that a release returns the ended lease, or that a publish, renew, ack, nack
  or release answers nothing. `double/SPEC-NOTES.md` marks finding 2 answered and
  applied.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module.
- Every new or changed public item keeps invariant 3 and has a doctest; `just coverage`
  reports at or above 90%; `just effects` passes; the `just semver` report is quoted
  with its exit status and names `SettleOutcome`; both Unreleased sections of
  `CHANGELOG.md` record the change.
- Each break step 7 lists was made, its named test is quoted failing, and the break
  was undone.
- No refusal, error code, guard, check order, lease-id form or clock read changed.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed
  back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on `rg`'s status 1, never on an error, and
follows a positive control over the same files. At step 0, before any edit, each such
search is run once and must match. One cannot: the search for a changed `requires` or
`when` reads the branch's diff of the module, which is empty at step 0. Show instead
that its pattern can match, on one line fed to it, and quote the output:
`printf '+    requires: limit >= 1\n' | rg -n '^[+-]\s*(requires|when):'; echo "exit $?"`
must print the line and `exit 0`. If step 3's answer added an argument to an emission,
change each pattern below that spells out that emission's arguments, the one for the
`Batch` among them, and say so in the hand-back. Set `base` to the base step 0 named. Drop `double`
from a command if the base does not hold it, and say so. `CHANGELOG.md`,
`docs/decisions/`, `double/SPEC-NOTES.md` and finished tickets are not searched for the
old names: each may name what went. A new sentence in the double's tests or guide that
says a join or a tick "answers nothing" fails the last search: word it otherwise, or
narrow the pattern and say so in the hand-back.

```bash
set -o pipefail
base=origin/quint-spec
# a gate that exits non-zero stops the block (exit 1), so the block cannot end 0
# after a failed gate
must() {
  "$@"; rc=$?
  echo "$* exit $rc"
  if [ "$rc" -ne 0 ]; then echo "FAIL: $* (exit $rc)" >&2; exit 1; fi
}
# each emission count is exact
must_count() {
  c=$(rg -c "$2" docs/specs/pachinko.allium); rc=$?
  echo "$2: ${c:-0} (rg exit $rc)"
  if [ "$rc" -ne 0 ] || [ "${c:-0}" -ne "$1" ]; then
    echo "FAIL: expected $1" >&2; exit 1
  fi
}
must just check-specs
must just analyse-specs
must just plan-spec pachinko
if [ ! -r docs/specs/pachinko.allium ]; then
  echo "FAIL: docs/specs/pachinko.allium not readable" >&2
  exit 1
fi
# the four answers are emitted: these print 5, 1, 4 and 2 (exit 0 each)
must_count 5 'ensures: Published\('
must_count 1 'ensures: Renewed\('
must_count 4 'ensures: Marked\('
must_count 2 'ensures: Released\('
# distinct PublishOutcome.<v> and PocketFate.<v> values in the module are exact (B04, fail closed)
mkdir -p ai_tmp
if ! rg -o 'PublishOutcome\.[A-Za-z0-9_]+' docs/specs/pachinko.allium >| ai_tmp/t51-publish-outcomes.raw; then
  echo "FAIL: cannot read PublishOutcome values in docs/specs/pachinko.allium" >&2
  exit 1
fi
if ! LC_ALL=C sort -u ai_tmp/t51-publish-outcomes.raw >| ai_tmp/t51-publish-outcomes.uniq; then
  echo "FAIL: sort failed on PublishOutcome values" >&2
  exit 1
fi
printf '%s\n' \
  PublishOutcome.created \
  PublishOutcome.new_key \
  PublishOutcome.stale \
  PublishOutcome.superseded >| ai_tmp/t51-publish-outcomes.want
if ! diff -u ai_tmp/t51-publish-outcomes.want ai_tmp/t51-publish-outcomes.uniq; then
  echo "FAIL: PublishOutcome.<v> values differ from created, new_key, stale, superseded" >&2
  exit 1
fi
echo "PublishOutcome distinct values: exit 0"
if ! rg -o 'PocketFate\.[A-Za-z0-9_]+' docs/specs/pachinko.allium >| ai_tmp/t51-pocket-fates.raw; then
  echo "FAIL: cannot read PocketFate values in docs/specs/pachinko.allium" >&2
  exit 1
fi
if ! LC_ALL=C sort -u ai_tmp/t51-pocket-fates.raw >| ai_tmp/t51-pocket-fates.uniq; then
  echo "FAIL: sort failed on PocketFate values" >&2
  exit 1
fi
printf '%s\n' PocketFate.idle PocketFate.queued >| ai_tmp/t51-pocket-fates.want
if ! diff -u ai_tmp/t51-pocket-fates.want ai_tmp/t51-pocket-fates.uniq; then
  echo "FAIL: PocketFate.<v> values differ from idle, queued" >&2
  exit 1
fi
echo "PocketFate distinct values: exit 0"
# Published names the publisher exactly while Publish binds one: the two counts are
# equal, 5 and 5 on a tree without T45 and 0 and 0 on one with it, and neither
# search failed (exit 0). The count of 5 emissions above is the positive control
if t=$(rg -c 'when: Publish\(publisher,' docs/specs/pachinko.allium); then
  rt=0
else
  rt=$?
  if [ "$rt" -ne 1 ]; then
    echo "FAIL: Publish trigger search failed ($rt)" >&2
    exit 1
  fi
  t=0
fi
if p=$(rg -U --count-matches 'ensures: Published\([^)]*publisher' docs/specs/pachinko.allium); then
  rp=0
else
  rp=$?
  if [ "$rp" -ne 1 ]; then
    echo "FAIL: Published publisher search failed ($rp)" >&2
    exit 1
  fi
  p=0
fi
echo "triggers that bind a publisher: ${t} (rg exit $rt); emissions that name one: ${p} (rg exit $rp)"
if [ "$t" -ne "$p" ]; then
  echo "FAIL: publisher trigger count ($t) != emission count ($p)" >&2
  exit 1
fi
# both Pull rules' Batch emissions carry the lease's expires_at: 1 per rule (exit 0 each)
for rule in PullWithinLease PullClaimsFrontPocket; do
  if ! sed -n "/^rule ${rule} {/,/^}/p" docs/specs/pachinko.allium >| "ai_tmp/t51-${rule}.allium" \
    || [ ! -s "ai_tmp/t51-${rule}.allium" ]; then
    echo "FAIL: failed to extract rule ${rule}" >&2
    exit 1
  fi
  if ! c=$(rg -U --count-matches 'ensures: Batch\([^)]*expires_at: at \+ config\.lease_ttl,\s*records:' \
    "ai_tmp/t51-${rule}.allium"); then
    echo "FAIL: Batch expires_at missing in ${rule}" >&2
    exit 1
  fi
  echo "${rule}: ${c}"
  if [ "$c" -ne 1 ]; then
    echo "FAIL: expected 1 Batch expires_at in ${rule}, got ${c}" >&2
    exit 1
  fi
done
# no rule gained or lost a requires, and no when changed. The diff is read into a
# file first and its positive control (12 added answer ensures) must pass before
# the absence search on requires/when runs
if ! git diff -U0 "${base}...HEAD" -- docs/specs/pachinko.allium >| ai_tmp/t51-spec.diff \
  || [ ! -s ai_tmp/t51-spec.diff ]; then
  echo "FAIL: git diff on docs/specs/pachinko.allium failed or was empty" >&2
  exit 1
fi
if ! pos_ensures=$(rg -c '^\+\s*ensures: (Published|Renewed|Marked|Released)\(' ai_tmp/t51-spec.diff) \
  || [ "${pos_ensures:-0}" -ne 12 ]; then
  echo "FAIL: spec diff positive control failed (got ${pos_ensures:-0}, expected 12)" >&2
  exit 1
fi
echo "spec diff positive control: ${pos_ensures} added answer ensures (exit 0)"
if rg -n '^[+-]\s*(requires|when):' ai_tmp/t51-spec.diff; then
  echo "FAIL: spec diff modified requires or when" >&2
  exit 1
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    echo "FAIL: spec diff requires/when search errored ($rc)" >&2
    exit 1
  fi
fi
echo "spec requires/when unchanged: exit 0"
# positive controls: every target tree is readable and matched before SettleOutcome absence search
for target in crates loadgen fuzz docs/reference docs/explanation docs/project docs/how-to README.md; do
  if [ ! -r "$target" ] || ! rg -q 'pachinko' "$target"; then
    echo "FAIL: positive control failed on $target" >&2
    exit 1
  fi
done
if ! rg -c 'PocketFate' crates docs/reference docs/explanation; then
  echo "FAIL: positive control PocketFate failed" >&2
  exit 1
fi
if rg -n 'SettleOutcome|settle_outcome|SettleReply' crates loadgen fuzz docs/reference \
  docs/explanation docs/project docs/how-to README.md; then
  echo "FAIL: stale SettleOutcome/settle_outcome/SettleReply reference found" >&2
  exit 1
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    echo "FAIL: SettleOutcome absence search errored ($rc)" >&2
    exit 1
  fi
fi
echo "SettleOutcome absent: exit 0"
# non-test slice of loadgen/src/client.rs (its #[cfg(test)] tests reject {"outcome": "acked"})
if [ ! -r loadgen/src/client.rs ]; then
  echo "FAIL: loadgen/src/client.rs not readable" >&2
  exit 1
fi
if ! sed -n '1,/^#\[cfg(test)\]/p' loadgen/src/client.rs >| ai_tmp/t51-loadgen-client.rs \
  || [ ! -s ai_tmp/t51-loadgen-client.rs ] \
  || ! rg -q '^#\[cfg\(test\)\]' ai_tmp/t51-loadgen-client.rs; then
  echo "FAIL: failed to extract non-test slice of loadgen/src/client.rs" >&2
  exit 1
fi
# positive controls over every target before acked/nacked outcome absence search
if ! rg -c '"outcome"' crates/pachinko/tests docs/reference/http-api.md; then
  echo "FAIL: positive control \"outcome\" failed" >&2
  exit 1
fi
for target in crates docs/reference docs/how-to README.md ai_tmp/t51-loadgen-client.rs \
  loadgen/src/main.rs loadgen/src/probe.rs loadgen/src/report.rs loadgen/src/workloads.rs; do
  if [ ! -r "$target" ] || ! rg -q 'pachinko|lease|ack|outcome|expires_at' "$target"; then
    echo "FAIL: positive control failed on $target" >&2
    exit 1
  fi
done
if rg -n '"outcome": *"(acked|nacked)"' crates docs/reference docs/how-to README.md \
  ai_tmp/t51-loadgen-client.rs loadgen/src/main.rs loadgen/src/probe.rs \
  loadgen/src/report.rs loadgen/src/workloads.rs; then
  echo "FAIL: stale acked/nacked outcome reply found" >&2
  exit 1
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    echo "FAIL: outcome reply absence search errored ($rc)" >&2
    exit 1
  fi
fi
echo "acked/nacked outcome absent: exit 0"
# positive control on the loadgen client slice before "acked" absence search
if ! rg -c 'expires_at' ai_tmp/t51-loadgen-client.rs; then
  echo "FAIL: positive control expires_at failed on ai_tmp/t51-loadgen-client.rs" >&2
  exit 1
fi
if rg -n '"acked"' ai_tmp/t51-loadgen-client.rs; then
  echo "FAIL: stale \"acked\" string found in non-test loadgen/src/client.rs" >&2
  exit 1
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    echo "FAIL: loadgen acked absence search errored ($rc)" >&2
    exit 1
  fi
fi
echo "loadgen acked absent: exit 0"
# the release reply carries the lease's id: the reply type, then all three whole
# bodies in the wire test, which prints 3 (exit 0 each)
if ! rg -U -n 'struct ReleaseReply \{[^}]*lease_id' crates/pachinko/src/http/leases.rs; then
  echo "FAIL: ReleaseReply missing lease_id" >&2
  exit 1
fi
if ! c=$(rg -U --count-matches '"pocket": "(queued|idle)",\s*"lease_id"' crates/pachinko/tests/http.rs) \
  || [ "${c:-0}" -ne 3 ]; then
  echo "FAIL: expected 3 ReleaseReply whole bodies in http.rs, got ${c:-0}" >&2
  exit 1
fi
echo "ReleaseReply whole bodies: ${c} (exit 0)"
# wire row 2's pin is still there, and the base's copy of its file is unchanged:
# positive control first, then empty diff check
if [ ! -r crates/pachinko/tests/batch_publish.rs ] \
  || ! rg -n '"superseded", "stale", "equal_rank"' crates/pachinko/tests/batch_publish.rs; then
  echo "FAIL: batch_publish.rs positive control failed" >&2
  exit 1
fi
if ! batch_diff=$(git diff --stat "${base}...HEAD" -- crates/pachinko/tests/batch_publish.rs); then
  echo "FAIL: git diff on batch_publish.rs failed" >&2
  exit 1
fi
if [ -n "$batch_diff" ]; then
  echo "FAIL: batch_publish.rs changed vs ${base}: ${batch_diff}" >&2
  exit 1
fi
echo "batch_publish.rs unchanged: exit 0"
# positive control before double absence searches
if [ ! -d double/tests ] || [ ! -r double/README.md ] \
  || ! rg -c 'expires_at' double/tests double/README.md; then
  echo "FAIL: double/tests and double/README.md positive control failed" >&2
  exit 1
fi
if rg -n -i 'answers? nothing|publish_answers_nothing' double/tests double/README.md; then
  echo "FAIL: double/tests or double/README.md still says answers nothing" >&2
  exit 1
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    echo "FAIL: double answers-nothing search errored ($rc)" >&2
    exit 1
  fi
fi
echo "double tests/guide answers-nothing absent: exit 0"
if [ ! -r double/pachinko_double/queue.py ] \
  || ! rg -c 'class Queue|def release' double/pachinko_double/queue.py; then
  echo "FAIL: double/pachinko_double/queue.py positive control failed" >&2
  exit 1
fi
if rg -n 'it answers nothing' double/pachinko_double/queue.py; then
  echo "FAIL: double/pachinko_double/queue.py still says it answers nothing" >&2
  exit 1
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    echo "FAIL: double queue.py search errored ($rc)" >&2
    exit 1
  fi
fi
echo "double queue.py absence check: exit 0"
# the Quint gates, where the tree holds the model. The recipe list is read, and
# holds check-quint, before its silence on verify-quint counts: a list that was not
# read stops the block (exit 1)
if [ -f quint/pachinko.qnt ]; then
  must just check-quint
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    echo "verify-quint discovery failed; stop" >&2; exit 1
  fi
  case " $recipes " in
    *" check-quint "*) ;;
    *) echo "verify-quint discovery control failed (check-quint missing); stop" >&2; exit 1 ;;
  esac
  case " $recipes " in
    *" verify-quint "*) must just verify-quint ;;
    *) echo "verify-quint: absent from the validated recipe list" ;;
  esac
fi
must just python-double
must just test
must just test-loadgen
must just coverage
must just effects
# advisory before 1.0: a non-zero status whose report names SettleOutcome is the
# expected result; the status and the report are quoted
just semver "${base}" >| ai_tmp/t51-semver.txt 2>&1; rc=$?
cat ai_tmp/t51-semver.txt; echo "just semver exit $rc"
if [ "$rc" -ne 100 ] || ! rg -q ' 1 fail, ' ai_tmp/t51-semver.txt \
  || ! rg -q 'enum libpachinko::SettleOutcome' ai_tmp/t51-semver.txt; then
  echo "FAIL: just semver did not report the SettleOutcome removal alone" >&2; exit 1
fi
must just check-docs
must just check
if ! status_out=$(git status --short); then
  echo "FAIL: git status --short failed" >&2
  exit 1
fi
if [ -n "$status_out" ]; then
  echo "FAIL: worktree not clean:" >&2
  echo "$status_out" >&2
  exit 1
fi
echo "git status --short empty: exit 0"
```

## Hand-back notes

### Baseline, and the searches shown matching (step 0)

#### At 6778e9b

Base branch: `origin/quint-spec` (`6778e9b`), work branch `ticket/t51-answers`.

- `just initialize`: `exit 0` (run by the manager).
- `just check` (baseline on untouched worktree): `All checks passed and the worktree is unchanged.` (`exit 0`, run by the manager).
- Sandbox tooling note: `just`, `pixi`, `.tools/bin/allium`, `markdownlint-cli2`, `shellcheck`, `cargo-nextest`, `cargo-llvm-cov`, `cargo-semver-checks`, and `rustqual` are absent from the remote sandbox, and no local Cargo crate cache is mounted. Commands that need `just` or those tools are marked `MANAGER TO RUN:`. All six baseline searches under Verification ran directly at `6778e9b` and exited `0` (matching every expected file plus the post-`2c55524` additions noted in step 1):
  - `printf '+    requires: limit >= 1\n' | rg -n '^[+-]\s*(requires|when):'` -> `1:+    requires: limit >= 1` (`exit 0`)
  - `rg -l 'SettleOutcome|settle_outcome|SettleReply' crates loadgen fuzz docs/reference docs/explanation docs/project docs/how-to README.md` -> `exit 0`, 15 files:
    - `docs/reference/api.md`
    - `docs/explanation/architecture.md`
    - `crates/libpachinko/tests/queue/expiry.rs`
    - `crates/libpachinko/tests/queue/walk/model.rs`
    - `crates/libpachinko/tests/queue/fixture.rs`
    - `crates/libpachinko/tests/queue/lease.rs`
    - `crates/libpachinko/tests/queue/identity.rs` (added by T45; lines 13, 154)
    - `crates/libpachinko/tests/queue/settle.rs`
    - `crates/libpachinko/src/lib.rs`
    - `crates/libpachinko/src/queue.rs`
    - `crates/libpachinko/src/queue/types.rs`
    - `crates/libpachinko/src/queue/settle.rs`
    - `crates/libpachinko/README.md`
    - `crates/pachinko/src/actor.rs`
    - `crates/pachinko/src/http/leases.rs`
  - `rg -n '"outcome": *"(acked|nacked)"' crates loadgen docs/reference docs/how-to README.md` -> `exit 0`, 9 lines across `docs/reference/http-api.md` (lines 28, 29) and `crates/pachinko/tests/http.rs` (lines 419, 425, 447, 455, 583, 672, 1073)
  - `rg -n '"acked"' loadgen/src/client.rs` -> `212:            Some("acked") => Ok(()),` (`exit 0`)
  - `rg -l -i 'answers? nothing|publish_answers_nothing' double/tests double/README.md` -> `exit 0`, 8 files:
    - `double/README.md`
    - `double/tests/test_ack_nack.py`
    - `double/tests/test_settle.py`
    - `double/tests/test_expiry.py`
    - `double/tests/test_publish.py`
    - `double/tests/test_deferral.py`
    - `double/tests/test_endings.py`
    - `double/tests/fixtures.py`
  - `rg -c 'it answers nothing' double/pachinko_double/queue.py` -> `5` (`exit 0`)

### The merged state (step 1)

#### Verbatim quotes from `docs/decisions/0025-caller-contract.md` (at `94efe8e`)

`docs/decisions/0025-caller-contract.md` is unchanged since commit `94efe8e` (rewrite commit `1001fc2`). The passages this ticket restates (note that `0025` writes `now + config.lease_ttl` before `T55` introduced `at = max(now, queue.latest)`):

- **"The rulings (all 2026-11-24, decided)" (bullet 1):**

  > 1. **Actions under a lease answer its `expires_at`** (finding 2). Every action that works under a lease and extends it answers the lease's `expires_at`: pull, renew, ack and nack. The maintainer's reason for ack and nack: they operate under the lease and implicitly renew it.

- **"Decision" (`2026-12-07`, bullet 1):**

  > - **What each trigger answers.** A publish answers one of `created`, `new_key`, `superseded` and `stale`. A pull answers a `Batch` with its lease and the lease's `expires_at`, `NoPocketAvailable`, or `NothingClaimed` for a limit below 1 with no lease. A renew, an ack and a nack answer the lease's `expires_at`, an ack and a nack alike and a repeat like a first mark. A release answers the pocket's fate, `queued` or `idle`, and the Rust's return value and the wire's reply carry the lease's id with it.

- **"The wire" (`2026-12-07`, rows 1, 2 and 9):**

  - Row 1:

    > The ack and nack replies become `{"expires_at": ...}`, as renew's is; today's `{"outcome": "acked" | "nacked"}` field goes.

  - Row 2:

    > The batch publish route keeps answering 200 with one value per row, `equal_rank` among them.

  - Row 9:

    > The release reply becomes `{"pocket": ..., "lease_id": ...}`.

- **"Consequences" (`2026-12-07`, T51 bullets; transcription — relative link written as a code span):**

  > - **The module, `docs/specs/pachinko.allium`.**
  >   - T51: `Published`, `Renewed`, `Marked`, `Released` and the two enums, and `expires_at` in the `Batch`.
  > - **The Quint model, `quint/pachinko.qnt`.**
  >   - T51: what a step hands back, the model's `answer`, for the actions the model has.
  > - **The Rust library.**
  >   - T51: ack and nack return `expires_at` and `SettleOutcome` goes; release returns the fate and the lease's id.
  > - **The double.**
  >   - T51: `publish`, `renew`, `ack`, `nack` and `release` return answers, and its `Batch` carries the lease's `expires_at`; ruling 1 gives the renew's answer and the batch's `expires_at`.
  > - **The service and [the HTTP API] (`../reference/http-api.md`).**
  >   - T51: rows 1, 2 and 9.

- **"Point 3: what an answer or a refusal carries" and "Point 5: the lease's id in other answers" (`2026-12-07`):**
  Point 3 keeps the drafted caller-supplied arguments alongside the outcome in the module until ruled otherwise (explicitly recorded under "What the draft chose that no answer fixes"), and Point 5 ruled `"The fate and the lease's id (Recommended)"` for release in the Rust and on the wire.

- **"What the draft leaves as it is" (Batch vocabulary):**

  > - The Vocabulary entry for a batch says it is "the lease, the pocket key and zero or more records". It now carries the lease's `expires_at` too. The answers ticket, T51 (`tickets/T51-answers.md`), rewords it.

- **"What the green run does not show" (enums):**

  > - **That an enum's value is one of the enum's.** The reference ties a literal in an emission to an enum through "a declared type on the receiving rule" (line 946), and an answer to a caller has no receiving rule. A named enum that nothing references fails `just check-specs`: with the values written bare, the pinned checker reported "Value 'PublishOutcome' is declared but not referenced elsewhere." So the draft names the enum where it gives the value, as in `PublishOutcome.created`. The pinned checker accepts that spelling and counts it as the reference. The language reference does not define the spelling, and the checker does not check it: a variant that gave `Published` a value the enum does not have passed both recipes. The answers ticket, T51, lands the enums and settles the spelling against the checker pinned then.

#### Status of the other tickets and moved facts (`2c55524` -> `6778e9b`)

- **Ticket statuses on `origin/quint-spec` (`6778e9b`):**
  - `done` (merged): `T37` (sh-fence hook), `T43`, `T45` (decision 0027), `T49`, `T50` (UUIDv7 lease ids, `0cfb2db`), `T53`, `T54` (unknown JSON request fields rejected), `T55` (clock model, `947fa52`).
  - `deferred`: `T39`.
  - `todo` (not merged): `T46`, `T47`, `T48`, `T52`, `T56` (no `NothingClaimed`, no `Start` rule, no `RankOutOfRange`, no by-id lease lookup in the spec yet; `quint/pachinko.qnt` keeps `Batch.lease: int` and `StepRelease.lease: int` as list indices for `T52`).
- **Moved facts vs "What exists today":**
  1. **`T55` (`947fa52`, decision 0026):** `PullWithinLease`, `PullClaimsFrontPocket`, `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`, `Supersede`, and `DropStalePublish` all compute `let at = max(now, queue.latest)`, write `lease.expires_at = at + config.lease_ttl` (where applicable), and ensure `queue.latest = at`. Per `T55`'s hand-back (`tickets/T55-land-clock-model.md`, lines `1805-1808`, "What T50, T51 and T52 are owed"), `now` -> `at` is a mechanical follow of `T55` requiring no ruling: `Batch`, `Marked`, and `Renewed` emit `expires_at: at + config.lease_ttl` so an outcome keeps one effective time and no bare `now` re-enters `docs/specs/pachinko.allium`. Verification's `Batch` pattern (`ensures: Batch\([^)]*expires_at: now \+ config\.lease_ttl\s*\)`) breaks once `T55` and the current `Batch` fields land (`now` -> `at`, and `records: batch` follows `expires_at: at + config.lease_ttl,` before `)`), and Acceptance's `now + config.lease_ttl` likewise moves to `at + config.lease_ttl`. As planned step 10 updates (mechanical follows of `T55`; neither Acceptance nor Verification is edited yet), the `Batch` check runs per `Pull` rule (one emission matching `expires_at: at \+ config\.lease_ttl` inside `PullWithinLease` and one inside `PullClaimsFrontPocket`, since a module-wide count of `2` would still pass if both sat in one rule) and Acceptance replaces `now + config.lease_ttl` with `at + config.lease_ttl`.
  2. **New `SettleOutcome` and `release` callers added by `T45` and `T55`:**
     - `crates/libpachinko/tests/queue/identity.rs` (T45): imports `SettleOutcome`, asserts `Ok(SettleOutcome::Acked)` in `S095` (line 154), and calls `let (fate, _) = fixture.release("shared", lease).unwrap();` (line 157). This file is not listed in `Files touched`, so `STOP 1` asks for authorisation to add it before editing it.
     - `crates/libpachinko/tests/queue/expiry.rs` (`S101`, added by T55): `check_backward_clock_settle_and_lease` (line `867`) asserts `ack`, repeat `ack`, `nack`, repeat `nack`, `renew`; nacking `"q"` at line `903` (`crates/libpachinko/src/queue/settle.rs:120-124`) leaves `"q"` held and marked, and it is `release` at line `912` (`crates/libpachinko/src/queue/renew.rs:101-105`) that sheds `"q"` into a dead letter (at `at(50) + dead_letter_ttl`), asserting `released.status == LeaseStatus::Released { ended_at: at(50) }` at line `913`.
     - `crates/libpachinko/tests/queue/invariants.rs:626` (added by T55): `ended_not_after_latest_rejects_a_lease_ended_in_the_future` binds `let (_, ended) = fixture.release("c1", lease).unwrap();` and passes `&ended` to `invariants::ended_not_after_latest` (and line 663 releases without binding `ended`).
     - `crates/pachinko/tests/http.rs`: `shared_id` (`S095`, lines `669-677`) asserts BOTH `(200, json!({"outcome": "acked"}))` (line `672`) AND the exact release body `(200, json!({"pocket": "queued"}))` (line `677`), and `ack_resets_count` (`S077`, line `1073`) asserts `(200, json!({"outcome": "acked"}))`, in addition to the functions named in `Files touched` (`http.rs` itself is in `Files touched`). Updating `shared_id`'s release body raises Verification's whole-body release match count in `crates/pachinko/tests/http.rs` from `2` to `3` (planned step 10 update; Verification stays untouched until then).
     - `double/tests/test_expiry.py`: lines 803, 809, 815, 821, 827, 830 (`S101`) call `queue.ack`, `queue.nack`, `queue.renew`, and `queue.release` without asserting their answers today.
  3. **`T45` already merged:** `Publish` has no `publisher` argument and `surface Publishing` has no `facing` clause, so `Published` lands without `publisher` in both `docs/specs/pachinko.allium` and `quint/pachinko.qnt`, matching T51's drafted spec text.
  4. **`T50` already merged:** `Batch` already emits `lease: Lease{id: lease_id}`, `Queue::release` already returns `(PocketFate, Lease)` with UUIDv7 `Lease.id`, `quint/mutants/` holds `21` patches (`3` added by `T50`), and `quint/pachinko.qnt` still holds `Batch.lease: int` and `StepRelease.lease: int` (list index) for `T52`.
  5. **`T54` already merged:** all six JSON request body structs (`PublishBody`, `PullBody`, `BatchBody`, `BatchRow`, `SettleBody`, `LeaseBody`) already carry `#[serde(deny_unknown_fields)]` with tests in `crates/pachinko/tests/http.rs`. T51 adds or changes only response structs (`Serialize`-only).
  6. **Catalog and double counts:** `docs/reference/testing.md` holds `105` scenarios (`S001`-`S107` minus retired `S009`-`S010`; next free id `S108`). `double/tests/test_coverage.py` holds `SCENARIO_COUNT = 105`, `RULE_COUNT = 31`, `INVARIANT_COUNT = 40`.
  7. **`double/README.md`:** `test_guide.py` executes every `>>>` block under `double/README.md` as a doctest (`pycon` blocks at lines 546-822 call `publish`, `ack`, `nack`, and `release` assuming `None` / silent output), and prose at lines 80, 99, 310, and 463-464 describes publish/lease actions answering nothing (note lines 284-285 also carry `T55` residue noted in `T50`'s hand-back).
  8. **Quint `Not yet modelled`:** `quint/pachinko.qnt` (lines 28-40) models only the four queued/stale publish rules, the three pull rules, and `ReleaseRequeuesPocket` — no clock, no `expires_at`, no `Ack`/`Nack`/`Renew`, no `ReleaseIdlesEmptyPocket`, and no `DeferBehindHeldVersion`. `Answer` will add `Published` and `Released`, while `Batch.expires_at`, `Marked`, and `Renewed` remain un-modelled ("not yet modelled") until `QM06`/`QM09`. Neither `QM06`, `QM23`, nor any `QM*.md` ticket is touched.
  9. **Premise check:** No premise of T51 is broken by the merged work (`at + config.lease_ttl` is a mechanical follow of `T55`; `Published` without `publisher` is already drafted; `T54` imposes `#[serde(deny_unknown_fields)]` on request bodies only).

### The plan and the trial of the forms (step 2)

#### At de0ed3c, run by the manager (and rerun at 9b4cdbc)

The first pass ran at `de0ed3c` with the pinned `allium` via `just`. After review `T51-1` (`C01`, `C02`), the manager re-ran all `11` variants at `9b4cdbc` (adding `form-f` and `form-f-bogus`), restoring `docs/specs/pachinko.allium` after every single form with an equality check (`11 of 11 "module restored"`, `git status --short docs/specs` printed nothing, `exit 0`). Every shared form gave the exact same exit statuses and exact same obligation ids as at `de0ed3c`. Each script asserted that every replacement matched once and yielded `5 Published`, `4 Marked`, `1 Renewed`, `2 Released`, and `2 Batch expires_at` using `at + config.lease_ttl`.

Language-reference clauses (`allium-skill-reference/allium/language-reference.md`) governing the candidate forms:

- **Contracts (`line 184` and `line 1989`):** `"The surface inherits all signatures, invariants and guidance from each referenced contract."` (line `184`); `"Types in contract signatures must be declared at module level or imported via use"` (`rule 42`, line `1989`).
- **Named enumerations (`line 506`):** `"Named enumerations define a reusable set of values. Declare them in the Enumerations section of the file. Reference them as field types: recommendation: Recommendation."` (line `506`).
- **Trigger parameters (`lines 747-816`):** External triggers write parameters as bare binding names only (`when: AdminApprovesInterviewers(admin, suggestion, interviewers, times)`, line `751`; `when: CandidateSelectsSlot(invitation, slot)`, line `752`; optional `?`, line `757`). The reference defines no syntax to declare a type on a receiving rule's trigger parameter, so a typed receiving rule is not expressible and `line 946`'s `"declared type on the receiving rule"` has no syntax behind it; moreover, a caller's answer has no receiving rule.
- **Trigger expression resolution (`line 946`):** `"Trigger emissions are observable outcomes, not entity creation. They have no .created() call and are referenced by other rules' when clauses. Parameter values follow normal expression resolution: bound names are resolved first, then enum literals if the parameter has a declared type on the receiving rule. Bare identifiers that resolve to neither a binding nor an enum literal are a checker warning."` (line `946`).
- **Value types and curly-brace `{field: value}` lookup (`lines 275` and `1023`, governing `form-e1`):** `"Value types have no identity, are immutable and are embedded within entities."` (line `275`); `"Curly braces with field names look up the specific instance where those fields match."` and `"If no entity matches, the binding is null."` (both at line `1023`).
- **`Defaults` and `default` object literals (`line 1557` and `rule 24b`, `line 1963`, governing `form-f`):** In the `Defaults` section, `"Default declarations create named entity instances"` (line `1557`), leaving default declarations on `value` types only partly defined. In Validation (`rule 24b`, line `1963`), `"Every field set by a default object literal must be a field declared on the named entity or value type; a field the type does not declare is an error. This applies recursively to nested object literals (validated against the nested field's type), so renaming or removing a field surfaces as a drift error at check time"` checks declared field names rather than enum member values. `surface exposes:` (`rule 29`, line `1972`) requires fields reachable from surface bindings, and `config` parameters (`rule 25`, line `1966`) govern configuration, not answers.

Forms tested (`11` runs: untouched `base` with none of the new emissions, plus `10` variants all sharing `Batch` in `Vocabulary`, `expires_at: at + config.lease_ttl` on both `Batch` emissions, `Marked` on all four mark rules, and `Renewed` on `Renew`):

- `base`: untouched `de0ed3c` / `9b4cdbc`.
- `form-a` (Decision 0025 draft): `-- Enumerations` before `-- Entities` declaring `enum PublishOutcome { created | new_key | superseded | stale }` and `enum PocketFate { queued | idle }`; emissions carry `PublishOutcome.<v>` and `PocketFate.<v>`.
- `form-a-bogus`: `form-a` with `outcome: PublishOutcome.bogus` in `PublishIntoNewPocket` and `pocket: PocketFate.bogus` in `ReleaseRequeuesPocket`.
- `form-b` (Decision 0025 negative control): `form-a`'s two `enum` declarations with bare `outcome: created` / `new_key` / `superseded` / `stale` and `pocket: queued` / `idle`.
- `form-c` (no-enum bare literals): omits both `enum` declarations; writes bare `outcome: created` / `new_key` / `superseded` / `stale` and `pocket: queued` / `idle` directly on `Published` and `Released`.
- `form-d1` (`contract` signatures, bare values): `form-b` plus `contract PublishingAnswers { outcome_of_publish: (pocket_key: String, record_key: String, rank: Integer, payload: String) -> PublishOutcome }` on `surface Publishing` (`contracts: fulfils PublishingAnswers`) and `contract ConsumingAnswers { fate_of_release: (consumer: String, lease: Lease) -> PocketFate }` on `surface Consuming` (`contracts: fulfils ConsumingAnswers`). Every surface that `fulfils` them inherits their signatures `outcome_of_publish` and `fate_of_release` (line `184`), while no contract signature types an emission and `form-d1` tests whether naming the enums in a contract signature counts as referencing them.
- `form-d2` (`contract` signatures, qualified values): `form-a` plus `form-d1`'s two `contract` blocks and `contracts:` clauses (each surface inherits `outcome_of_publish` and `fate_of_release`, line `184`; no signature types an emission).
- `form-e1` (`value` field typing via lookup, lines `275`, `506`, and `1023`): `form-a`'s two `enum` declarations plus `value PublishAnswer { outcome: PublishOutcome }` and `value ReleaseAnswer { pocket: PocketFate }`, emitting `outcome: PublishAnswer{outcome: created}` / ... and `pocket: ReleaseAnswer{pocket: queued}` / `idle`. The emitted `PublishAnswer{outcome: created}` (etc.) is a lookup (line `1023`) of a `value` type, which has no identity (line `275`), evaluating to `null` on a miss: it passes the recipes (`0`/`0`/`0`) but is not a way to land the answer.
- `form-e1-bogus`: `form-e1` with `PublishAnswer{outcome: bogus}` in `PublishIntoNewPocket` and `ReleaseAnswer{pocket: bogus}` in `ReleaseRequeuesPocket`.
- `form-f` (`value` field typing via `Defaults`, lines `275`, `506`, `1557`, and `1963`): `form-e1`'s two enums and two `value` types plus a `Defaults` section (before Rules, per the language reference's section order) declaring six default instances (`default PublishAnswer publish_created = { outcome: created }`, `publish_new_key`, `publish_superseded`, `publish_stale`, `default ReleaseAnswer release_queued = { pocket: queued }`, `release_idle`), emitting `outcome: publish_created.outcome` / ... and `pocket: release_queued.pocket` / `release_idle.pocket` — a field read of a declared default instance rather than just a spelling; because the reference's `Defaults` section says `"Default declarations create named entity instances"` (line `1557`), `form-f`'s spelling is only partly defined for `value` types (`line 275`).
- `form-f-bogus`: `form-f` with `{ outcome: bogus }` in `publish_created` and `{ pocket: bogus }` in `release_queued`.

Observed exit statuses, diagnostics, findings, and obligations:

| Form | `check-specs` | `analyse-specs` | `plan-spec` | Obligations vs base (`239`) | Diagnostics and findings |
| --- | --- | --- | --- | --- | --- |
| `base` | `0` | `0` | `0` | `239` (`+0`) | Clean (`"diagnostics": []`, `"findings": []`) |
| `form-a` | `0` | `0` | `0` | `241` (`+2`: `enum-comparable.PocketFate`, `enum-comparable.PublishOutcome`) | Clean (`[]` / `[]`) |
| `form-a-bogus` | `0` | `0` | `0` | `241` (`+2`, same as `form-a`) | Clean (`[]` / `[]`; undeclared `.bogus` accepted) |
| `form-b` | `1` | `1` | `0` | `241` (`+2`, same as `form-a`) | 2 warnings `allium.definition.unused`: `"Value 'PublishOutcome' is declared but not referenced elsewhere."` (line 118, col 6), `"Value 'PocketFate' is declared but not referenced elsewhere."` (line 122, col 6); `"findings": []` |
| `form-c` | `0` | `0` | `0` | `239` (`+0`, no `enum-comparable.*`) | Clean (`[]` / `[]`; bare names accepted with no enum declared and no warning) |
| `form-d1` | `1` | `1` | `0` | `243` (`+4`: the two `enum-comparable.*`, `contract-signature.ConsumingAnswers.fate_of_release`, `contract-signature.PublishingAnswers.outcome_of_publish`) | Same 2 `allium.definition.unused` warnings (`line 118, col 6`, `line 122, col 6`); `"findings": []` (contract signatures do not count as referencing the enums) |
| `form-d2` | `0` | `0` | `0` | `243` (`+4`, same as `form-d1`) | Clean (`[]` / `[]`) |
| `form-e1` | `0` | `0` | `0` | `245` (`+6`: the two `enum-comparable.*`, `entity-fields.PublishAnswer`, `entity-fields.ReleaseAnswer`, `value-equality.PublishAnswer`, `value-equality.ReleaseAnswer`) | Clean (`[]` / `[]`) |
| `form-e1-bogus` | `0` | `0` | `0` | `245` (`+6`, same as `form-e1`) | Clean (`[]` / `[]`; undeclared `{...: bogus}` accepted) |
| `form-f` | `0` | `0` | `0` | `245` (`+6`, same as `form-e1`) | Clean (`[]` / `[]`) |
| `form-f-bogus` | `0` | `0` | `0` | `245` (`+6`, same as `form-e1`) | Clean (`[]` / `[]`; invalid enum member `bogus` accepted in default literal — rule `24b`, line `1963`, checks field names rather than values) |

Conclusions from the trial:

- Every exit-0 `check-specs` / `analyse-specs` run printed `"allium check: 1 specifications, no diagnostics and no findings."` (and `"allium analyse: ..."` likewise). No obligation was removed and no id moved in any form; the manager kept the base `plan-spec` JSON locally for the step 4 comparison.
- `form-b` confirms the positive/negative control holds (`allium.definition.unused`), and `form-d1` shows that naming an enum in a `contract` signature does not count as referencing it (`allium.definition.unused`, `exit 1`).
- Skip condition evaluation (step 2, three clauses): no passing form simultaneously (1) declares `PublishOutcome` and `PocketFate`, (2) is spelled as the language reference defines, and (3) adds no declaration beyond them (`form-a` uses qualified `Enum.member` outside the reference; `form-b` and `form-d1` fail `allium.definition.unused`; `form-d2` adds two contracts plus qualified names; `form-e1` adds two `value` types, which have no identity per line `275`, and turns emissions into null lookups — passing the recipes, but not a way to land the answer; `form-f` adds two `value` types and six `default` instances whose spelling for `value` types is only partly defined per line `1557`). Step 3 (`STOP 1`) therefore asks Question 1.
- Static membership evidence across every passing form: Allium `3.6.1` does not check enum value membership in unconsumed emissions (`form-a-bogus` passes `0`/`0`), in `{field: val}` lookups (`form-e1-bogus` passes `0`/`0`), or in `default` object literals (`form-f-bogus` passes `0`/`0`; `rule 24b` at line `1963` checks field names rather than values, so `form-f-bogus` shows only that an invalid enum member is accepted, not a contradiction of `rule 24b`), and gave no warning on unresolved bare names (`form-c` passes `0`/`0`, despite line `946`).

#### Implementation plan across layers (Steps 4-10, after Step 3 rulings)

- **Step 4 (`docs/specs/pachinko.allium`):** Apply the form, release shape, and trigger arguments step 3 settles on top of `T45`/`T50`/`T55` (`expires_at: at + config.lease_ttl` — mechanical `T55` follow, `Published` with no `publisher`, `Batch` with `Lease{id: lease_id}`), update `Vocabulary`, and record obligation diffs against step 2's `239`-obligation base plan.
- **Step 5 (`quint/pachinko.qnt`, `quint/mutants/*.patch`, then `READY FOR REVIEW T51-2`):** Add `PublishOutcome` and `PocketFate` sums (if declared) and `Published` / `Released` arms to `Answer`; update the 4 modelled publish rules, `ReleaseRequeuesPocket`, and their `effect_*` properties (`Batch.expires_at`, `Marked`, and `Renewed` documented under `Not yet modelled` until `QM06`/`QM09`, and `lease: int` retained for `T52`). Re-cut all broken mutant patches (expected: the 6 patches carrying `answer' = NoAnswer` in context/body — `qm04-equal-rank-publish-replaces-payload`, `qm04-identical-stale-publish-lost`, `qm04-new-pocket-counter-short`, `qm04-stale-publish-dropped-silently`, `qm04-supersede-moves-position`, `qm05-stale-publish-requeues-held-record` — plus any patch whose offsets moved, checked across all 21 patches). Check with `just check-quint` and hand off `just verify-quint` to the manager.
- **Step 6 (Red tests):** Update existing Rust and Python double tests before changing implementation code so they fail red against `6778e9b` (in `crates/libpachinko/tests/queue/`, `crates/pachinko/tests/http.rs`, `double/tests/`), including `S040`, `S042`, `S047`, `S067`, `S068`, `S077`, `S084`, `S086`, `S101` (`crates/libpachinko/tests/queue/expiry.rs` `check_backward_clock_settle_and_lease` at lines `867-915`: on `nack` at line `903`, `settle.rs:120-124`, `q` stays held and marked, and it is `release` at line `912`, `renew.rs:101-105`, that sheds `q` into a dead letter, so `S101` asserts that dead letter's `expires_at` after the release), `S095` on the wire (`crates/pachinko/tests/http.rs` `shared_id` at lines `669-677`, updating BOTH the ack body at line `672` and the exact release body `{"pocket": "queued"}` at line `677`, moving Verification's whole-body release count from `2` to `3`; `crates/libpachinko/tests/queue/identity.rs` only once `STOP 1` authorises adding it to `Files touched`), `Batch.expires_at` (`S027`, `S028`, `S036`), the walk model and assertions, and the release set (`S053`, `S055`, `S057`, `S066`, `S101` `expiry.rs:912-913`, `Ending::end`, `a_lease_ends_entries_are_stamped_from_its_one_ended_at`, `invariants.rs:626` `ended_not_after_latest_rejects_a_lease_ended_in_the_future`) shaped per step 3's ruling; add tests for `ReviveIdlePocket` and `ReviveParkedPocket` `Published` outcomes (pinning `S108`+ if unassigned, bumping `SCENARIO_COUNT` in `double/tests/test_coverage.py`).
- **Step 7 (Rust + `loadgen/` + break-and-undo + `just semver`):** In `crates/libpachinko`, remove `SettleOutcome`, change `ack`/`nack` to `Result<Timestamp, LeaseActionError>`, change `release` to return `(PocketFate, LeaseId)` (per Decision 0025 Consequence 4 and Point 5; tuple per T51 reading), handle `LeaseStatus::Released` and release-witness tests as step 3 rules (extending `queue/leases.rs`'s existing `release_with` coverage and/or testing `Queue::release` inside `queue/renew.rs` as decided), update doc comments, doctests, `crates/libpachinko/benches/workloads.rs`, `crates/libpachinko/README.md`, and run targeted break-and-undo bites. In `crates/pachinko`, update `actor.rs` reply types and `http/leases.rs` (`SettleReply` / `RenewReply` -> `expires_at` JSON `{ "expires_at": ... }`, `ReleaseReply` -> `{ "pocket": ..., "lease_id": ... }`; keep all `#[serde(deny_unknown_fields)]` intact; remove `settle_outcome`). In `loadgen/src/client.rs`, parse `expires_at` on `ack` and `lease_id` beside `pocket` on `release`, with unit tests. Run `just semver origin/quint-spec` (`SettleOutcome` and `release` tuple change intentionally reported).
- **Step 8 (Python double + `double/SPEC-NOTES.md` + `double/README.md`):** Add `PublishOutcome` / `PocketFate` (if declared) to `model.py` and `__init__.py` (updating `test_interface.py`); update `Queue`, `publish.py`, `pull.py`, `settle.py`, and remove `"it answers nothing"` docstrings; add `expires_at` to `Batch`; return answers per step 3 (`PublishOutcome`, `Timestamp`, `(PocketFate, int)`, `Batch` with `expires_at`); update `double/tests/` (replacing `publish_answers_nothing` and `assertIsNone` checks); update `double/README.md` prose and `pycon` doctest outputs tested by `test_guide.py` (preserving or noting T50's flag on lines 284-285); close Finding 2 and update `N13`, `N24`, `N32`, tables, and flowchart in `double/SPEC-NOTES.md`.
- **Step 9 & 10 (Handbook, catalog, closing merge, Verification, `T51-3`):** Update `docs/reference/http-api.md`, `docs/reference/api.md`, `docs/explanation/architecture.md`, `docs/project/terminology.md`, `docs/reference/testing.md` (adding `"What no test can see is said"` entries if step 3 asks for any), `CHANGELOG.md` (both Unreleased sections), and `tickets/README.md`. As planned mechanical follows of `T55` (`tickets/T55-land-clock-model.md`, lines `1805-1808`, no ruling needed; Acceptance and Verification stay untouched until step 10), update Verification's `Batch` check so it runs per `Pull` rule (one emission matching `expires_at: at \+ config\.lease_ttl` inside `PullWithinLease` and one inside `PullClaimsFrontPocket`, because a module-wide count of `2` would still pass if both sat in one rule), update Acceptance's `now + config.lease_ttl` to `at + config.lease_ttl`, and raise Verification's whole-body release count in `crates/pachinko/tests/http.rs` from `2` to `3` (from `shared_id` in `S095`). Merge `origin/quint-spec` if moved, run `READY FOR REVIEW T51-3`, fix any findings, re-verify clean `just check` and `git status --short`.

#### Step 3 questions prepared for `STOP 1` (held until `T51-1` returns and `T51-1` round 2 passes)

The builder's draft, kept as history. The questions as put, with the answers, are under step 3; they replace this draft.

1. **The form of the six values (among declared-enum forms):**
   - *Option confirmed by the maintainer (`tickets/T43-caller-contract.md` hand-back):* `"Published, Renewed, Marked, Released, with the six lower-case values as declared enums."` (`docs/decisions/0025-caller-contract.md` drafted `enum PublishOutcome { created | new_key | superseded | stale }` and `enum PocketFate { queued | idle }`).
   - *Skip condition (step 2, three clauses):* did not hold — no trial form simultaneously (i) declares both enums, (ii) uses only language-reference syntax, and (iii) adds no further declaration (`form-b` and `form-d1` warn `allium.definition.unused`, `exit 1`).
   - *Membership evidence:* Allium `3.6.1` does not check enum membership in any passing form (`form-a-bogus`, `form-e1-bogus`, and `form-f-bogus` all passed `0`/`0`/`0` with `"diagnostics": []` and `"findings": []`, even where `rule 24b` at `line 1963` requires `default` fields to validate).
   - *Passing forms that declare the two enums, each with what it lacks (no recommendation beyond what the chosen option and decision 0025 state):*
     - **`form-a` (`PublishOutcome.<v>` and `PocketFate.<v>`):** Passes `0`/`0`/`0` (`+2` `enum-comparable.*` obligations = `241`) with no extra declaration beyond the two enums; lacks language-reference support for qualified `Enum.member` (`line 946` resolves enum literals only on a receiving rule's declared type, and no syntax types a trigger parameter across `lines 747-816`), and `.bogus` is unchecked (`form-a-bogus` `0`/`0`).
     - **`form-d2` (`form-a` plus `contract PublishingAnswers` / `ConsumingAnswers`):** Passes `0`/`0`/`0` (`+4` = `243`), adds two `contract` declarations whose signatures (`outcome_of_publish` and `fate_of_release`) surfaces inherit (`line 184`), neither typing an emission nor counted as a reference (`form-d1` warns `allium.definition.unused`, `exit 1`), and still relies on qualified `Enum.member` (`bogus` unchecked).
     - **`form-e1` (`value PublishAnswer` / `ReleaseAnswer`, emitting `PublishAnswer{outcome: created}`):** Passes `0`/`0`/`0` (`+6` = `245`), adds two `value` declarations no answer names, and is semantically not a spelling at all: by `line 1023`, `{field: val}` is a lookup (`null` if unmatched) of a `value` type of which no rule creates an instance, turning the emitted outcome into a lookup result while still accepting `{...: bogus}` (`form-e1-bogus` `0`/`0`).
     - **`form-f` (`value PublishAnswer` / `ReleaseAnswer` plus six `Defaults`, emitting `publish_created.outcome` / `release_queued.pocket`):** Passes `0`/`0`/`0` (`+6` = `245`), adds two `value` types and six `default` instances no answer names, turns each emitted value into a field read of a declared default instance rather than a spelling, and still accepts `{...: bogus}` (`form-f-bogus` `0`/`0` despite `rule 24b`, `line 1963`).
2. **Changing the confirmed answer to drop the enum declarations (`no-enum`, put apart from Question 1):**
   - Putting `no-enum` (`form-c`: omit `enum PublishOutcome` and `enum PocketFate`; write bare `created`, `new_key`, `superseded`, `stale`, `queued`, `idle` directly on `Published` and `Released`) is a change to the maintainer's confirmed answer (`"Published, Renewed, Marked, Released, with the six lower-case values as declared enums."`), which only the maintainer can make.
   - *Evidence:* `form-c` passes `0`/`0`/`0` (`+0` obligations = `239`, declaring no `enum-comparable.*`). `language-reference.md` `line 946` says `"Bare identifiers that resolve to neither a binding nor an enum literal are a checker warning."`, yet the pinned `3.6.1` checker emitted **no warning** (`"diagnostics": []`, `"findings": []`).
   - *Options:* (i) Keep declared enums via the form chosen in Question 1; or (ii) Change the confirmed answer to `no-enum` (drop `enum PublishOutcome` and `enum PocketFate` and emit the six names bare).
3. **A released lease (contents `(fate, id)` fixed by Decision 0025; only released leases leave the public surface — `TickReport.lapsed` still exposes expired leases, and returning the Rust tuple `(PocketFate, LeaseId)` is T51's reading):**
   - *Facts in code:* `Queue::release` delegates lease ending to `Leases::release_with` (`crates/libpachinko/src/queue/renew.rs:95-105`), which **already has a unit test** asserting `LeaseStatus::Released { ended_at: Timestamp::from_millis(7) }` (`crates/libpachinko/src/queue/leases.rs:343-353`). By contrast, `Leases::end` receives `status: LeaseStatus` from its caller, so a test of `Leases::end` alone can pass even while `Queue::release` regresses. Meanwhile, stamped shed entries (`superseded` / `dead_letters`) witness `ended_at` only where a release creates an entry, and never witness `LeaseStatus::Released`.
   - *What each witness proves, per affected test and obligation tag:*
     - `S053` (`crates/libpachinko/tests/queue/lease.rs:190-202`: `transition-edge.Lease.active.released`, `when-set.ReleaseRequeuesPocket.Lease.ended_at`, `when-presence.Lease.ended_at`, `ended_after_grant(&ended)`): today reads `ended.status`. Dropping `Lease` removes the only integration witness of `LeaseStatus::Released` and, where `S053` acks `a1` and leaves `a2` unsettled, creates no shed entries (`ended_at` is unwitnessed externally unless shed entries are created). Observable integration checks (`PocketFate::Queued`, `lease_view == None`, `LeaseNotActive`, `tick().lapsed == []`) prove the lease left `active`, not that its terminal status became `Released` rather than `Expired`. `Leases::release_with` (`leases.rs:343-353`) plus a `#[cfg(test)]` unit test on `Queue::release` (`renew.rs`) witness `LeaseStatus::Released { ended_at }` directly.
     - `S055` (`lease.rs:268-270`: `when-set.ReleaseIdlesEmptyPocket.Lease.ended_at`): empties the pocket after acks and creates **no** shed entries; only `release_with` / `Queue::release` unit tests witness `LeaseStatus::Released { ended_at }` (unless an empty-pocket test is documented under `"What no test can see is said"`).
     - `S057` (`lease.rs:297-300`: `invariant.Lease.EndedAfterGrant`, `transition-terminal.Lease.status`): creates no shed entries; today reads `ended.status` and calls `ended_after_grant(&ended)`. Observable checks prove the second release is refused (`LeaseNotActive`); only `release_with` / `Queue::release` unit tests witness `LeaseStatus::Released` and `EndedAfterGrant` on the ended `Lease` directly.
     - `S066`'s release half (`crates/libpachinko/tests/queue/expiry.rs:679-690`: `transition-edge.Lease.active.released`): creates no shed entries; only `release_with` / `Queue::release` unit tests witness `LeaseStatus::Released`, while integration checks prove `PocketFate::Queued`, empty active leases, `tick().lapsed == []`, and requeued pocket order.
     - `S101` (`expiry.rs:912-913`, added by `T55`): today checks `released.status == LeaseStatus::Released { ended_at: at(50) }`. Its earlier `nack` on `q` (`line 903`) sheds a `DeadLetter` whose `expires_at` (`at(50) + dead_letter_ttl`) witnesses the stamped `ended_at` indirectly (never `LeaseStatus::Released`), alongside `snapshot().latest == at(50)`.
     - `Ending::end` (`lease.rs:404-411`), `a_lease_ends_entries_are_stamped_from_its_one_ended_at` (`decay.rs:243-251`), `ended_not_after_latest_rejects_a_lease_ended_in_the_future` (`invariants.rs:621-628`, added by `T55`), and `walk` (`walk.rs:488-489`, `walk/model.rs:522-548`): `Ending::end` and `decay.rs` can read `ended_at` from `tick().lapsed` for lapse or from shed entry stamps / known clock instant for release; `invariants.rs:626` can obtain an ended `Lease` from `tick().lapsed` (expiration); and the walk drops `Lease` status/timestamp prediction on `release` (or unit tests on `Queue::release` check `ended_after_grant`, `ended_not_after_latest`, and `LeaseStatus::Released`).
   - *Sub-question 3a — What the tests rest on for `lease.status = released` and `lease.ended_at = at` (witnesses are not mutually exclusive; any single witness or combination may be chosen):*
     - **Witness (i) Unit coverage inside the library:** keep `Leases::release_with`'s existing unit test (`leases.rs:343-353`) and add a `#[cfg(test)]` unit test on `Queue::release` (`crates/libpachinko/src/queue/renew.rs`) proving `Queue::release` ends the lease via `release_with` with `LeaseStatus::Released { ended_at }`, `ended_after_grant`, and `ended_not_after_latest` (carrying/pairing the moved obligation tags).
     - **Witness (ii) Stamped-entry time checks + observable release checks in integration tests:** assert `shed_at` / `expires_at` on created shed entries where a release makes one (`decay.rs`, `S101`) — witnessing time only, never `Lease.status = Released` — alongside `PocketFate`, returned `LeaseId`, `lease_view == None`, `LeaseNotActive`, and `tick().lapsed == []`.
     - **Witness (iii) Specification-to-code clause note:** state under `"What no test can see is said"` in `docs/reference/testing.md` that `lease.status = released` and empty-pocket `lease.ended_at` are read from code.
     - **Witness (iv) A combination of (i), (ii), and/or (iii)** (e.g. **(i) + (ii)**: unit coverage on `release_with` and `Queue::release` for `Released { ended_at }` and `EndedAfterGrant`, stamped-entry time assertions where entries exist, and observable release assertions across integration tests and the walk).
   - *Sub-question 3b — Public visibility of `LeaseStatus::Released` (neutral; no default):*
     - Keep `LeaseStatus::Released` public in `LeaseStatus` (beside `Active` and `Expired`), or remove / make it private because no public API returns a released `Lease` once `Queue::release` returns `(PocketFate, LeaseId)`.
4. **Which arguments an answer names (recommend nothing beyond the evidence):**
   - Note: `T45` already dropped `publisher`, so `Published` names no `publisher` under either reading. Under both readings, Rust return values and HTTP wire replies stay as Context specifies; in `double`, `release` returning `(PocketFate, int)`, `renew` returning `Timestamp`, and `Batch` carrying `expires_at` are this ticket's own readings (not fixed by Decision 0025).
   - *Main reading — which arguments are in `Published`, `Batch`, `NoPocketAvailable`, `NothingClaimed`, `Marked`, `Renewed`, and `Released`:*
     - **Reading 4A — *Every argument of the trigger*:**
       - `Published` gains `rank` and `payload` (`Published(pocket_key, record_key, rank, payload, outcome)`), and a refused publish carries every argument too (`rank` identifies a version and `EqualRank` already carries `key` and `rank` without `payload`, whereas `payload` would be added across refusals).
       - Changes the **existing** `Batch` and `NoPocketAvailable` emissions (each gains `limit`), as well as `NothingClaimed` (`T46` lands `NothingClaimed`; ask which ticket updates `NoPocketAvailable` if `4A` is chosen).
     - **Reading 4B — *The arguments that tell which action is answered*:**
       - Drafted lists stand (`Published(pocket_key, record_key, outcome)`, `Batch(consumer, lease, pocket, expires_at, records)`, `Marked(consumer, lease, record_key, expires_at)`, `Renewed(consumer, lease, expires_at)`, `Released(consumer, lease, pocket)`), keeping `NoPocketAvailable(consumer: consumer)` unchanged.
       - A refusal carries its name and those identifying arguments (`key` and `rank` on `EqualRank`, with no `payload`); ask whether `T52`'s two guarantees close by saying `"tells the caller its name and what the caller sent"` or how that sentence reads under `4B`.
   - *Sub-question 4(i) — Lease argument once `T52` lands by-id lookup (`when: ... (consumer, lease_id)`):*
     - Whether `T52` keeps `lease: lease` (the looked-up `Lease` entity) in `Renewed`, `Marked`, and `Released`, or changes those emissions to name the caller-supplied `lease_id`.
   - *Sub-question 4(ii) — If Reading 4A is chosen, whether `double` also carries the added arguments (`rank`, `payload`, `limit`, `lease_id`) on `Batch`, `NoPocketAvailable`, and the other answers.*
5. **Scope addition for `crates/libpachinko/tests/queue/identity.rs` (`Files touched`):**
   - `T45` added `crates/libpachinko/tests/queue/identity.rs` (`S095`), which imports `SettleOutcome`, asserts `Ok(SettleOutcome::Acked)` (line `154`), and calls `let (fate, _) = fixture.release("shared", lease).unwrap();` (line `157`), and `identity.rs` is not in `T51`'s `Files touched` table.
   - Ask maintainer authorisation at `STOP 1` to add `crates/libpachinko/tests/queue/identity.rs` to `Files touched` so `S095` can be updated alongside the other queue tests (left untouched until answered).

### The maintainer's answers (step 3)

Put by the manager on 2026-12-10, in three question dialogs, after checkpoint T51-1 (two rounds, below) and two reads by Neon (`agy`, `gemini-4-neon-high`) on alignment with what is already decided. A page of figures beside the dialogs drew each question's options side by side. Each question and option is recorded as the dialog put it; each answer is the maintainer's, dated 2026-12-10.

Stated in the dialogs and not asked, being decided already: the four answer names; the six values; a release answers the fate and, in the Rust and on the wire, the lease's id; ack and nack answer `expires_at` alone; the double's renew answers the lease's `expires_at` and its `Batch` carries it (decision 0025, "The double": "ruling 1 gives the renew's answer and the batch's `expires_at`"). Moved facts that needed no ruling: T45 removed the publisher, so `Published` names none; T55's `let at = max(now, queue.latest)`, so every answer emits `expires_at: at + config.lease_ttl` (both T51-1 reviewers: a mechanical follow of "as the rules already compute it").

#### Q1, the form of the six values

> How are the six answer values (created|new_key|superseded|stale, queued|idle) declared in pachinko.allium? On 2026-12-07 you chose "…with the six lower-case values as declared enums." No form tried meets all three of the ticket's conditions for landing without asking (two enums declared, spelling the language reference defines, nothing else declared). In every passing form, Allium 3.6.1 also accepts a value the enum doesn't have. Form E1 (`PublishAnswer{outcome: created}`) passes but isn't offered: it is a lookup of a value type, null on a miss.

- "Form A (Recommended)": enum PublishOutcome/PocketFate; emission `outcome: PublishOutcome.created`. Adds nothing else (+2 obligations). Lacks: the reference does not define Enum.member, and PublishOutcome.bogus passes. Recommended because it is decision 0025's gated draft and Neon chose it.
- "Form D2: A + contracts": as A, plus contracts PublishingAnswers/ConsumingAnswers fulfilled by the two surfaces. Every fulfilling surface inherits their signatures outcome_of_publish/fate_of_release. They type no emission and don't count as an enum reference (D1, bare values, fails). +4 obligations. Same undefined spelling.
- "Form F: value defaults": enums + value PublishAnswer{outcome}, ReleaseAnswer{pocket} + six `default` instances; emission `outcome: publish_created.outcome`. Spelling partly defined: the reference's Defaults section describes entity instances, not value instances. Adds 8 declarations (+6 obligations). `{outcome: bogus}` passes.

**Answer (2026-12-10): "Form A (Recommended)".** The form question was put, not skipped: no form met the three conditions.

#### Q2, the no-enum form

> Is the no-enum form set aside? In this form no enum is declared and the emission reads a bare `outcome: created`. It passes both recipes with no warning, though the reference says such a bare identifier "is a checker warning" (line 946). It is not a spelling of what you chose on 2026-12-07: it changes that answer.

- "Keep declared enums (Recommended)": your answer of 2026-12-07 and decision 0025: "The six lower-case values of Published and Released are declared as two enums." The form you chose in Q1 lands.
- "Drop enums, bare values": changes the confirmed answer. The module declares no enum. The Quint model's and the double's types become open, and a second Stop puts them to you before the spec moves.

**Answer (2026-12-10): "Keep declared enums (Recommended)".**

#### Q3, which arguments an answer names

> The confirmed rule is that an answer "names the caller and the arguments it answers". It doesn't say whether that means every argument of the trigger, or only those that identify the action. The Rust's return values and the wire's replies stay as decided under every reading. Marked/Renewed/Released are the same under every reading. (With T45 merged, a publish has no caller to name.)

- "Reading B (Recommended)": identifying arguments; the draft's lists stand: Published(pocket_key, record_key, outcome), Batch(consumer, lease, pocket, expires_at, records). Evidence: the module's Batch and NoPocketAvailable already leave out `limit`, and so does Quint's Batch. Neon: "Choose Reading 3B". T52's refusal sentence is asked next.
- "Reading A: every argument": Published gains rank and payload; Batch and NoPocketAvailable gain limit (changing existing emissions); a refusal carries every argument, including a refused publish's payload. Follow-ups: which ticket lands NoPocketAvailable's change, and whether the double carries the added arguments.
- "B plus rank (review)": as B, and Published also names `rank`: a version is identified by its rank, and EqualRank carries key and rank but no payload. Not one of the ticket's two readings; Codex raised it in review.

**Answer (2026-12-10): "Reading B (Recommended)".** The drafted lists land; `NothingClaimed` (T46, not merged) and `NoPocketAvailable` are unchanged. The follow-up for Reading A was not asked.

#### Q4, scope

> Two places the ticket didn't list break when the answers change. They were added by T45 after the ticket was written. (1) crates/libpachinko/tests/queue/identity.rs (S095) asserts Ok(SettleOutcome::Acked) and binds a release's pair. (2) The wire driver shared_id (S095) in crates/pachinko/tests/http.rs asserts the old ack body and the release body {"pocket": "queued"}. Add both to T51's scope?

- "Add both (Recommended)": identity.rs joins Files touched; shared_id joins the wire drivers whose whole bodies change (Verification's release-body count goes from 2 to 3). Needed for the change to compile and pass; no answer changes.
- "No: stop and replan": the builder leaves both, and the change cannot land as planned until the ticket is replanned.

**Answer (2026-12-10): "Add both (Recommended)".** Files touched now lists `identity.rs` and `shared_id`.

#### Q5, what the tests rest on for a released lease

> Once Queue::release returns (PocketFate, LeaseId), no public value carries a released lease. The testing seam lists only active leases, and TickReport.lapsed only expired ones. Today the returned lease witnesses five tags: transition-edge active.released (S053, S066), when-set ended_at for both Release rules (S053, S055), when-presence ended_at (S053) and EndedAfterGrant (S057). The walk's transition check is fed it too. Leases::release_with already has a unit test asserting Released{ended_at}, but it knows neither Release rule and doesn't check ended_at >= granted_at.

- "W1 private helper (Recommended)": Queue::release wraps a private fn in queue/renew.rs that returns the ended lease (as tick wraps tick_counting). Unit tests there assert Released{ended_at = at} and ended_at >= granted_at for requeue and idle, and the five tags move to them. The walk checks the departed id equals the one returned. No public or testing item. Neon: "Choose a corrected W1 … if LeaseStatus::Released stays".
- "W2 read from code": no new code. The tags stay with what observes something nearby: release_with's unit test, the stamped entries, the refused second release. Both when-set tags, transition-edge active.released and EndedAfterGrant on a release then have no test on the release path. The hand-back lists each as read from the code.
- "W3 testing seam": a new item behind the `testing` feature exposes ended leases, so the tests and the walk keep asserting the full lease and every tag stays observed. It lifts the Non-goal of no new testing item, and keeps state that the spec lets the queue forget (pachinko.allium ~288).
- "W4 forget (needs Q6=remove)": LeaseStatus::Released goes. A release is observed by its removal from the registry, the refused second release, no later lapse, and the entries it stamps. The released status and an empty release's ended_at are noted under testing.md's "What no test can see is said". Neon's alternative.

**Answer (2026-12-10): "W1 private helper (Recommended)".** So: `Queue::release` wraps a private function in `crates/libpachinko/src/queue/renew.rs` that returns the ended `Lease`; unit tests in that module assert `LeaseStatus::Released { ended_at }` with `ended_at` the release's time and not before `granted_at`, for a requeue and an idle release, and carry `transition-edge.Lease.active.released`, `when-set.ReleaseRequeuesPocket.Lease.ended_at`, `when-set.ReleaseIdlesEmptyPocket.Lease.ended_at`, `when-presence.Lease.ended_at` and `invariant.Lease.EndedAfterGrant`. S057 keeps `transition-terminal.Lease.status` (a second release is refused). S101 asserts the dead letter its release makes. `ended_not_after_latest_rejects_a_lease_ended_in_the_future` takes an ended lease from `tick().lapsed` (`Lease` is `#[non_exhaustive]`). The walk checks that the lease that left the registry is the id `release` returned; it no longer sees a released lease's status or times, and still does for expired leases, which the hand-back says. No public item and no `testing` item: the Non-goal stands.

#### Q6, `LeaseStatus::Released`

> Does LeaseStatus::Released stay in the public LeaseStatus enum? After this change no public value carries it. Rust can't make one variant private: the choice is keep or remove.

- "Keep the variant (Recommended)": it mirrors the module's `status: active | released | expired`. Removing it breaks callers that match or build it, including the public doctest. This is the ticket's default ("leaves it unless told otherwise"), and Neon advised keeping it.
- "Remove the variant": LeaseStatus keeps Active and Expired. The release path needs another internal representation of a released lease, and the public API breaks. Pairs with W4.

**Answer (2026-12-10): "Keep the variant (Recommended)".**

#### Q7, what the double's release answers

> What does the Python double's release answer? Decision 0025 gives the Rust's and the wire's release the fate and the lease's id. For the double it says only that release "returns an answer" from which its port of S053 reads the fate. (Its renew answer and Batch.expires_at are already decided.)

- "Fate and lease id (Recommended)": the same as the Rust and the wire, and the module's Released names the lease. This is the ticket's own reading (Context, Open points), not a ruling.
- "Fate alone": the double's release answers queued or idle and nothing else, and its tests assert no id.

**Answer (2026-12-10): "Fate and lease id (Recommended)".** Q7 ruled that the double's release carries the lease's id beside the fate (`(PocketFate, int)`). The Rust's pair `(PocketFate, LeaseId)` remains this ticket's reading of "the fate and the lease's id".

#### Q8, how the three answers name the lease once T52 lands

> Once T52 looks a lease up by id, do the module's Renewed, Marked and Released keep `lease: lease` or name the `lease_id` the caller sent? T52 lands either; T51 writes `lease: lease` now.

- "Keep lease: lease (Recommended)": keep the looked-up lease, as Batch names `lease: Lease{id: lease_id}`. Neon: naming the looked-up lease "matches Batch's lease: Lease{id: lease_id}".
- "Name the lease_id": each of the three names the id the caller sent; T52 lands it with the by-id trigger.

**Answer (2026-12-10): "Keep lease: lease (Recommended)".** Nothing is left to T52 here beyond keeping the line under its lookup.

#### Q9, T52's refusal sentence under Reading B

> T52's two guarantees close by saying a refusal "tells the caller its name and what the caller sent". That echoes your 2026-12-07 answer "The name and what was sent (Recommended)". Under Reading B a refusal carries its name and the arguments that identify the action, and not, for example, a refused publish's payload. So the sentence read literally says more than the refusal carries. How should it read? T52 lands whatever this answer gives.

- "Reword to identifying args (Recommended)": "…tells the caller its name and the arguments that identify what it refused." This matches Reading B exactly. It is also common practice for error replies: identify the request, don't echo its body (a payload can be large and pachinko never reads it).
- "Stands as worded": keep "its name and what the caller sent", with "what was sent" read as the identifying arguments. T52 lands the sentence unchanged and says how it is read.
- "Leave it to T52's Stop": T51 records only that Reading B was chosen. T52 puts the sentence's wording to you at its own Stop.

**Answer (2026-12-10): "Reword to identifying args (Recommended)".** T52 lands the sentence as "…tells the caller its name and the arguments that identify what it refused." This ticket does not edit `tickets/T52-refusals.md`; the hand-back names it for T52's executor.

#### After step 10: two paths outside Files touched (`T51-3` `C07`)

> T51's closing review (C07) found that the diff edits two files that T51's "Files touched" list doesn't name. One is the root README.md: its three sequence diagrams said an ack answers "acked" and a release answers only the fate, and they now show the new expires_at and the lease id. The other is crates/libpachinko/tests/queue/publish.rs, which gains the enum-comparable test for PublishOutcome and the S108 revive-corner test that step 6 requires. Should T51 add both to Files touched and keep the edits?

- "Ratify both (Recommended)": add both paths to Files touched and record the ruling.
- "Ratify publish.rs only": keep the tests; revert the README diagrams and hand them back.
- "Revert both, hand back": revert both edits and hand both back under §11.

**Answer (2026-12-11): "Ratify both (Recommended)".** Both paths are in Files touched with that note.

### The specification and the obligations (step 4)

#### At `69ec636`, run by the manager (and local regex checks)

- Landed on `docs/specs/pachinko.allium` (`69ec636`) per Step 3's rulings (`Q1` Form A, `Q2` keep declared enums, `Q3` Reading B, `Q8` keep `lease: lease`, and `T55`'s `at + config.lease_ttl`): `-- Enumerations` (`PublishOutcome`, `PocketFate`), `Published` on all five Publish rules (no `publisher`, since `T45` merged), `expires_at: at + config.lease_ttl` on both `Batch` emissions, `Marked` on the four mark rules, `Renewed` on `Renew`, `Released` (`PocketFate.queued` / `PocketFate.idle`) on the two Release rules, and the `Vocabulary` entry for `Batch`.
- Local counts at `69ec636`: `5` `Published`, `1` `Renewed`, `4` `Marked`, `2` `Released`, `2` `Batch` (`expires_at: at + config.lease_ttl`), `12` added answers in `git diff -U0 origin/quint-spec -- docs/specs/pachinko.allium`, and exit `1` for any `requires`/`when` change.
- Manager gates at `69ec636`:
  - `just check-specs`: `exit 0`, `"allium check: 1 specifications, no diagnostics and no findings."` with `"diagnostics": []` and `"findings": []`.
  - `just analyse-specs`: `exit 0`, `"allium analyse: 1 specifications, no diagnostics and no findings."` with `"diagnostics": []` and `"findings": []`.
  - `just plan-spec pachinko`: `exit 0`, `241` obligations against `239` at base (`de0ed3c`, step 2): added `enum-comparable.PocketFate` and `enum-comparable.PublishOutcome`; nothing removed and no id moved (zero `rule-failure` ids moved).
  - Byte comparison and guard diff: `docs/specs/pachinko.allium` at `69ec636` is byte-identical to trial variant `form-a.allium` (`diff` `exit 0`), and `git diff -U0 d2c7eb1..69ec636 -- docs/specs/pachinko.allium` has no added or removed `requires` or `when` line (`rg` `exit 1`).

### The Quint model (step 5)

- Added sum types `PublishOutcome = OutcomeCreated | OutcomeNewKey | OutcomeSuperseded | OutcomeStale` and `PocketFate = FateQueued | FateIdle`, plus `Published({ pocket_key: str, record_key: str, outcome: PublishOutcome })` and `Released({ consumer: str, lease: int, pocket: PocketFate })` on `Answer` in `quint/pachinko.qnt`.
- Updated `action publish` (`PublishIntoNewPocket`, `PublishNewKey`, `Supersede`, `DropStalePublish` set `answer' = Published(...)` with no publisher since `StepPublish` binds none after `T45`; equal stored rank and `DeferBehindHeldVersion` still fall through to `unanswered`), `action release` (`ReleaseRequeuesPocket` sets `answer' = Released({ consumer: consumer, lease: lease, pocket: FateQueued })`; refused release still falls through to `unanswered`), and all five corresponding `effect_<Rule>` properties (`effect_PublishIntoNewPocket`, `effect_PublishNewKey`, `effect_Supersede`, `effect_DropStalePublish`, `effect_ReleaseRequeuesPocket`).
- Re-read every definition reading or matching `answer`, and each still means what it meant: `init` (`NoAnswer`), `unanswered` (`NoAnswer`), `effect_PullWithinLease` (`Batch` only), `effect_PullClaimsFrontPocket` (`Batch` only), `effect_HoldRecord` (`Batch` only), `effect_PullFindsNoPocket` (`NoPocketAvailable`), `chained` (`Batch` only, `_ => false`), `UnansweredStepChangesNothing` (`fired == Set() implies state == prev and answer == NoAnswer`, as only `init` and `unanswered` set `fired' = Set()`), `ExclusivePocket`, `OldestFirst`, `OneVisitPerKeyPerLease` (`Batch` only, `_ => true`), and `heldSetGrowsByPull` (`Batch` only, `_ => false`).
- Per-rule mapping (T51-2 finding B03): a wrong outcome copied into both a `Publish` action and its `effect_<Rule>` would pass the Quint gates; the mapping from each `Publish` and `Release` rule to the Allium's `PublishOutcome` / `PocketFate` is held by reading (checked by both T51-2 reviewers), not by the verifier.
- Planned step 10 updates recorded from T51-2 (C02 = B02; Acceptance and Verification left untouched until step 10): Verification's per-`Pull`-rule `Batch` check uses `at`, and the model acceptance line notes the not-yet-modelled exception for `Batch.expires_at` (`QM09`).
- Left untouched per the `"Not yet modelled"` header (documented there beside `QM06`, `QM07`, and `QM09`): `DeferBehindHeldVersion` (`NoAnswer` instead of deferred `Published`, `QM07`), `ReleaseIdlesEmptyPocket` (`FateIdle`, `QM06`), `Ack*`/`Nack*`/`Renew` (`Marked` and `Renewed`, `QM06` and `QM09`), and every timestamp/clock (`Batch.expires_at`, `QM09`). `Batch.lease: int` and `StepRelease.lease: int` keep list indices for `T52`.
- Re-cut the 6 mutant patches under `quint/mutants/` whose contexts carried `answer' = NoAnswer`, keeping each mutation and `# property:` intact:
  - `qm04-new-pocket-counter-short.patch`: `RecordPositionsBelowNext`
  - `qm04-supersede-moves-position.patch`: `QueuedRecordKeepsPosition`
  - `qm04-identical-stale-publish-lost.patch`: `effect_DropStalePublish`
  - `qm04-stale-publish-dropped-silently.patch`: `ShedVersionIsQueued`
  - `qm04-equal-rank-publish-replaces-payload.patch`: `UnansweredStepChangesNothing`
  - `qm05-stale-publish-requeues-held-record.patch`: `HeldSetStableUntilLeaseEnds`
- Checked all `21` `*.patch` files under `quint/mutants/` using `scripts/verify-quint.sh`'s `awk` hunk validator, `git apply --numstat`, and `git -c apply.whitespace=nowarn -c apply.ignoreWhitespace=no apply --check` against the updated `quint/pachinko.qnt` (all `21/21` pass with zero stderr and non-empty diff).
- Traces and Quint recipes: `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, and `double/tests/test_replay.py` do not exist on this tree, and `Justfile` has no `quint-traces` recipe. `Justfile` / `scripts/check-quint.sh` check the pinned Quint CLI without symlinks and run `just quint typecheck` over every `*.qnt` under `quint/`; `just verify-quint` (`scripts/verify-quint.sh --whole quint`) runs `Canary`, every property across `pachinko_walk` (`max-steps=5`, `pass-shards=10`), every `witness_<Rule>`, and every `*.patch` under `quint/mutants/` against its named `# property:` (reading no trace fixtures).
- At `97059bf`, run by the manager: `just check-quint` exited `0`, `"check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0"`, and `git apply --check` passed on `21 of 21` patches under `quint/mutants/`.
- At `97059bf`, run by the manager: `just verify-quint` exited `0`, `"quint: verified in 4115 s: 1 instance, 39 properties, 10 witnesses, 21 mutants, 42 runs, 1 receipt"`, `"pachinko_walk: 39 properties hold for 5 steps, in 10 pass runs"`; `Canary` violated; all `10` witnesses reached; all `21` mutants caught. Because `e4cf98d` only changed a comment in `quint/pachinko.qnt`, this verification covers it.
- At `ba9bd7b`, run by the manager: `just check-quint` exited `0`, `"check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0"`.

### Red tests (step 6)

Step 6 was written without an offline Cargo registry or `just`/`pixi` environment in
the cloud sandbox, so Rust formatting (`cargo fmt --all -- --check`) and Python syntax
(`python3 -B -m py_compile double/tests/*.py`) were verified locally (both exit `0`),
while compilation, test execution, and full repository gating were run or queued by the
manager.

Changes landed in Step 6:

- **Revive corners and catalog:** Corner 1 (idle pocket with a previously held-and-lost
  key) is tested under `S023` in `crates/libpachinko/tests/queue/lease.rs` and as its
  own test in `double/tests/test_publish.py`
  (`RevivalTest.test_a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it`).
  Corner 2 (parked pocket with no records) is added as `S108` across
  `docs/reference/testing.md` (`105 -> 106` scenarios), `double/tests/test_coverage.py`
  (`SCENARIO_COUNT = 106`, `test_the_catalog_holds_106_scenarios`),
  `crates/libpachinko/tests/queue/publish.rs`
  (`a_publish_into_a_parked_pocket_with_no_records_revives_it`), and
  `double/tests/test_publish.py`
  (`RevivalTest.test_a_publish_into_a_parked_pocket_with_no_records_revives_it`).
- **Enum comparability tags:** Added `every_publish_outcome_is_distinct`
  (`// obligation: enum-comparable.PublishOutcome`) in
  `crates/libpachinko/tests/queue/publish.rs` and `every_pocket_fate_is_distinct`
  (`// obligation: enum-comparable.PocketFate`) in
  `crates/libpachinko/tests/queue/lease.rs`.
- **Q5 (`W1`) lease-end tests and invariants:** Added unit tests
  `release_lease_returns_the_ended_lease_on_requeue` and
  `release_lease_returns_the_ended_lease_on_idle` in
  `crates/libpachinko/src/queue/renew.rs` testing private `release_lease` for
  `LeaseStatus::Released { ended_at }` (`ended_at >= granted_at`) with tags
  `transition-edge.Lease.active.released`,
  `when-set.ReleaseRequeuesPocket.Lease.ended_at`,
  `when-set.ReleaseIdlesEmptyPocket.Lease.ended_at`, `when-presence.Lease.ended_at`,
  and `invariant.Lease.EndedAfterGrant`. Updated `S057`
  (`crates/libpachinko/tests/queue/lease.rs`) to keep `transition-terminal.Lease.status`,
  `S101` (`crates/libpachinko/tests/queue/expiry.rs`) to assert the dead letter's
  `expires_at` (`at(50) + DEAD_LETTER_TTL`) after release,
  `crates/libpachinko/tests/queue/invariants.rs` to inspect lapsed leases from
  `tick().lapsed` and update `ended_not_after_latest_rejects_a_lease_ended_in_the_future`
  to draw its ended lease from `tick().lapsed`, and `crates/libpachinko/tests/queue/walk.rs`
  plus `walk/model.rs` to track departed lease IDs matching `release`'s returned
  `LeaseId` and check `Model::mark` (`Timestamp`) / `Model::release`
  (`(PocketFate, LeaseId)`).
- **Queue, fixture, and HTTP tests:** Updated `crates/libpachinko/tests/queue/fixture.rs`
  (`Fixture::ack` / `Fixture::nack` -> `Result<Timestamp, LeaseActionError>`,
  `Fixture::release` -> `Result<(PocketFate, LeaseId), LeaseActionError>`, removed
  `SettleOutcome`), along with `settle.rs`, `lease.rs`, `expiry.rs`, `identity.rs`
  (`S095`), and `decay.rs`. Updated `crates/pachinko/tests/http.rs` for `ack_marks`,
  `nack_marks` (5 ms sleep before repeat so timestamps separate, matching `client.lease`),
  `release_requeues`, `old_lease_fenced`, `shared_id` (`S095`, both ack and exact
  release bodies), and `ack_resets_count`. Left `crates/pachinko/tests/batch_publish.rs`
  untouched. Verified code-line counts stay below `rustqual.toml`'s `1000`-line test cap
  (`expiry.rs`: `987`, `http.rs`: `907`).
- **Python double tests:** Removed `publish_answers_nothing` from
  `double/tests/fixtures.py` and updated `test_publish.py`, `test_deferral.py`,
  `test_endings.py`, `test_expiry.py`, `test_ack_nack.py`, `test_settle.py`, and
  `test_pull.py` (plus their module docstrings/comments) to check `PublishOutcome` values
  (`"created"`, `"new_key"`, `"superseded"`, `"stale"`), `Batch.expires_at`,
  `ack`/`nack`/`renew` expiry answers, and `(("queued" | "idle"), lease_id)` release
  answers. Uses the `StrEnum` string values so tests import without `ImportError` until
  Step 8 exports `PublishOutcome` and `PocketFate` alongside `test_interface.py`.
- **Expected red state for Rust revive corners:** Rust's two revive corners (`S023`
  corner 1 and `S108`) already return `PublishOutcome::NewKey` against the existing
  publish code and will be proven by a deliberate break at Step 7.

At `ba9bd7b`, run by the manager:

- `just check-quint`: exit `0`, `"check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0"`.
- `just check`: exit `101`, first failure: recipe `clippy`, ``"could not compile `libpachinko` (lib test) due to 2 previous errors"`` (`crates/libpachinko/src/queue/renew.rs` `release_lease`); `just check` stops at `clippy`, the expected red; later gates not reached.
- `just test`: exit `101`:
  - `libpachinko` library unit test target does not compile:
    `crates/libpachinko/src/queue/renew.rs:275` and `:312` `error[E0599]` no method
    named `release_lease` (shows private `release_lease` extraction is still missing).
  - `queue` integration test target does not compile: `8 x error[E0308]` mismatched
    types at `decay.rs:244`, `fixture.rs:204`, `fixture.rs:215`, `fixture.rs:234`,
    `walk.rs:441`, `walk.rs:491`, `walk.rs:501`, and `walk.rs:502` (shows the changed
    types, not the values).
- `cargo test -p pachinko --test http --all-features --locked --no-fail-fast` (narrowed
  from `just test` because the `libpachinko` suite does not compile): `23 passed, 6 failed`,
  each on its own body assertion:
  - `ack_marks` (`crates/pachinko/tests/http.rs:420`): `left {"outcome":"acked"}` vs
    `right {"expires_at":...}`
  - `nack_marks` (`crates/pachinko/tests/http.rs:457`): `left {"outcome":"nacked"}`
  - `release_requeues` (`crates/pachinko/tests/http.rs:559`):
    `left {"pocket":"queued"}` vs `right {"lease_id":...,"pocket":"queued"}`
  - `old_lease_fenced` (`crates/pachinko/tests/http.rs:602`):
    `left (200, {"outcome":"acked"})` vs `right (200, {"expires_at":...})`
  - `shared_id` (`crates/pachinko/tests/http.rs:694`, `"either caller acks what the other was handed"`):
    `left (200, {"outcome":"acked"})` vs `right (200, {"expires_at":...})`
  - `ack_resets_count` (`crates/pachinko/tests/http.rs:1098`):
    `left (200, {"outcome":"acked"})` vs `right (200, {"expires_at":...})`
- `just python-double`: `308` tests, `failures=61`, `errors=5`, zero `ImportError`:
  - Four errors are `AttributeError: "'Batch' object has no attribute 'expires_at'"`
    each on its assertion line (`double/tests/test_expiry.py:238`,
    `double/tests/test_expiry.py:799`, `double/tests/test_pull.py:156`,
    `double/tests/test_pull.py:201`), showing the missing field red.
  - Follow-up fix after `ba9bd7b`: imported missing `LEASE_TTL` in
    `double/tests/test_settle.py` (`FencingTest` line `320` had raised
    `NameError: name 'LEASE_TTL' is not defined`) and moved revive corner 1 out of
    `test_a_publish_revives_an_idle_pocket_at_the_back` (where line `256` failed
    `None != 'new_key'` before reaching `:273`) into its own `# scenario: S023` test
    (`test_a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it`)
    in `double/tests/test_publish.py` so the corner fails on its own publish assertion.

At `4b6d1a3`, run by the manager:

- `just python-double`: exit `1`, `"Ran 309 tests"`, `"FAILED (failures=63, errors=4)"`,
  zero `ImportError`, zero `NameError` (`63 AssertionError`, `4 AttributeError` on the
  `Batch.expires_at` assertion lines). Revive corner 1
  (`test_a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it`)
  is red on its own assertion (`double/tests/test_publish.py:278`,
  `"AssertionError: None != 'new_key'"`), revive corner 2 (`S108`,
  `test_a_publish_into_a_parked_pocket_with_no_records_revives_it`) is red on its own
  assertion (`double/tests/test_publish.py:295`,
  `"AssertionError: None != 'new_key' : a publish into a parked pocket with no records answers new_key and revives it"`),
  and `FencingTest` is red at `double/tests/test_settle.py:321` (`"None != 1001005"`).
- `just check` stops at `clippy` (the expected red at `crates/libpachinko/src/queue/renew.rs`) until Step 7 and Step 8 land.

### The code, the load generator and `just semver` (step 7)

Changes landed across the library, service, and load generator (verified locally with
`cargo fmt --all -- --check`, exit `0`):

- **`crates/libpachinko`:**
  - Removed `SettleOutcome` from `crates/libpachinko/src/queue/types.rs`,
    `crates/libpachinko/src/queue.rs`, and `crates/libpachinko/src/lib.rs`.
  - Updated `Queue::ack`, `Queue::nack`, and `mark_held` in
    `crates/libpachinko/src/queue/settle.rs` to return `Result<Timestamp, LeaseActionError>`
    (extending the lease to `at + lease_ttl` using the one clock read `at` and
    returning that `expires_at`).
  - Updated `Queue::release` in `crates/libpachinko/src/queue/renew.rs` to return
    `Result<(PocketFate, LeaseId), LeaseActionError>`, wrapping private
    `release_lease` returning `Result<(PocketFate, Lease), LeaseActionError>`.
  - Updated the module table, crate docs, and doctests across
    `crates/libpachinko/src/lib.rs`, `crates/libpachinko/src/queue/types.rs` (`Lease`
    doctest takes its ended `Lease` from `Queue::tick().lapsed`; `DeadLetter` doctest
    asserts `Timestamp` on `nack` and `(PocketFate::Idle, lease)` on `release`),
    `crates/libpachinko/src/queue/settle.rs`, and `crates/libpachinko/src/queue/renew.rs`.
- **`crates/pachinko`:**
  - Updated `Command::{Ack, Nack, Release}` and `QueueHandle::{ack, nack, release}`
    in `crates/pachinko/src/actor.rs` to carry `Timestamp` and `(PocketFate, LeaseId)`,
    removing the unused `Lease` and `SettleOutcome` imports.
  - Replaced `SettleReply`, `settle_outcome`, and `every_settle_outcome_has_its_name` in
    `crates/pachinko/src/http/leases.rs` with `MarkReply { expires_at: u64 }` (for
    `ack` and `nack`, leaving `RenewReply` untouched), added `lease_id: String` to
    `ReleaseReply` via `ended.to_string()`, and replaced the unit test with
    `every_pocket_fate_has_its_name`. Preserved `#[serde(deny_unknown_fields)]` on
    `SettleBody` and `LeaseBody` (already covered by `http.rs` unknown-field tests).
- **`loadgen/`:**
  - Updated `Client::ack` in `loadgen/src/client.rs` via `ack_expires_at` to require
    200 carrying integer `expires_at`, updated `Client::release` via `release_matches`
    to require `pocket` in `{"queued", "idle"}` and `lease_id` matching the released
    lease, and added unit tests `an_ack_reply_carries_expires_at_alone` and
    `a_release_reply_carries_pocket_fate_and_lease_id`.

At `3a57b52`, run by the manager:

- `just fmt-check`: exit `0`.
- `just doc`: exit `0`.
- `just effects`: exit `0`,
  `"libpachinko names none of 8 banned crates and uses none of 121 banned std APIs"`.
- `just test-loadgen`: exit `0`, `"16 passed; 0 failed"`.
- `just loadgen consume` (against `pachinko serve --listen 127.0.0.1:0` with
  `--seconds 2 --runs 1 --fill 2000 --clients 4`): exit `0`,
  `"run 1: 23244 acked/s (8000 acked) over 0.344 s, 0 errors"`.
- `just semver origin/quint-spec`: exit `100`, `"202 checks: 201 pass, 1 fail"`, the one
  failure `"enum_missing ... enum libpachinko::SettleOutcome"`, nothing else named
  (`cargo-semver-checks` does not flag the changed `ack`, `nack`, and `release` return
  types).
- `just check`: exit `101`, stopped at recipe `clippy`
  (`crates/libpachinko/tests/queue/expiry.rs:875` `check_backward_clock_settle_and_lease`
  `"cognitive complexity of (19/15)"`; `crates/libpachinko/tests/queue/invariants.rs:287`
  `check_transitions` `"too many lines (64/60)"`); `just coverage` was not reached.
- `just test`: `94 passed, 1 failed` (`nextest` stops early): `S101`
  (`crates/libpachinko/tests/queue/expiry.rs:921`) failed
  `left (Idle, id) right (Queued, id)`. Releasing sheds `q` (pocket `pk`'s last
  record) into a dead letter, so `pk` idles; Break 2 (swapped fates) made `S101` pass,
  confirming `PocketFate::Idle`.

Deliberate breaks at `3a57b52`, applied locally one at a time by the manager and
restored afterwards (`cargo test -p <crate> --test <bin> --all-features --locked --no-fail-fast`; `S101` excluded as it failed without a break):

1. **Break 1 (`ack` answers pre-action `expires_at`):** `7` failed, among them
   `settle::a_repeat_ack_or_nack_answers_like_the_first_extends_the_lease_and_changes_nothing_else`
   at `crates/libpachinko/tests/queue/settle.rs:417` `left Ok(Timestamp(1001010))`.
   Note that `settle::an_ack_marks_a_held_record_and_removes_nothing` stays green because
   its ack runs at the pull's instant so the old and new `expires_at` are equal;
   `S084` bites.
2. **Break 2 (`release` answers the other `PocketFate`):** `10` failed, among them
   `lease::a_release_requeues_the_pocket_at_the_back_and_its_held_records_in_place` at
   `crates/libpachinko/tests/queue/lease.rs:199` `left (Idle, id)` and
   `lease::a_release_idles_an_empty_pocket` at
   `crates/libpachinko/tests/queue/lease.rs:265` `left (Queued, id)`.
3. **Break 3 (`release` answers `LeaseId(0)`):** `16` failed, among them
   `identity::two_callers_with_one_id_share_one_lease` at
   `crates/libpachinko/tests/queue/identity.rs:158` `left (Queued, LeaseId(0))`.
4. **Break 4 (missing key into existing pocket answers `Created` instead of `NewKey`):**
   `10` failed, among them
   `publish::a_publish_into_a_parked_pocket_with_no_records_revives_it` at
   `crates/libpachinko/tests/queue/publish.rs:808` `left Ok(Created)` (corner 2);
   corner 1 sat behind `lease.rs:68` (`a3`) in
   `a_publish_revives_an_idle_pocket_at_the_back` and was separated into its own test
   below for rerun.
5. **Break 5 (service `MarkReply` keeps `"outcome"` beside `"expires_at"`):** `5`
   failed, among them
   `an_ack_marks_a_held_record_and_a_repeat_answers_the_same_over_http` at
   `crates/pachinko/tests/http.rs:420`
   `left (200, {"expires_at":...,"outcome":"acked"})`.

Fixes applied after `3a57b52`:

- Split `check_backward_clock_settle_and_lease` in
  `crates/libpachinko/tests/queue/expiry.rs` into `assert_held_mark`,
  `check_backward_clock_marks`, and `check_backward_clock_settle_and_lease` (keeping
  file code lines below `1000`, at `990`), and fixed `S101`'s release fate assertion to
  `PocketFate::Idle`.
- Split `check_lease_transitions` out of `check_transitions` in
  `crates/libpachinko/tests/queue/invariants.rs` (keeping each helper below `60` lines,
  no `#[expect]`).
- Moved revive corner 1 into its own `S023` test
  `a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it` in
  `crates/libpachinko/tests/queue/lease.rs`.

At `01542fb`, run by the manager:

- `just check`: exit `0`, `"All checks passed and the worktree is unchanged."`.
- `coverage`: `TOTAL lines 98.99% (5046 lines, 51 missed)`.
- `Break 4 rerun` (missing key answers `Created`, applied alone in the manager's worktree
  and restored): `10` failed, `S101` no longer among them; corner 1
  (`lease::a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it`)
  panicked at `crates/libpachinko/tests/queue/lease.rs:107` `left Ok(Created)`, its own
  assertion.

### The double and `double/SPEC-NOTES.md` (step 8)

- **`double/pachinko_double/`:**
  - Added `PublishOutcome` (`CREATED = "created"`, `NEW_KEY = "new_key"`,
    `SUPERSEDED = "superseded"`, `STALE = "stale"`) and `PocketFate`
    (`QUEUED = "queued"`, `IDLE = "idle"`) as `StrEnum`s in
    `double/pachinko_double/model.py`, exported both in
    `double/pachinko_double/__init__.py`'s `__all__`, and updated
    `double/tests/test_interface.py` (`test_the_lists_hold_10_7_and_11_names`).
  - Updated `double/pachinko_double/publish.py` so every `Publish` rule answers its
    `PublishOutcome` (`DeferBehindHeldVersion` included, `SUPERSEDED`), while
    `ReviveIdlePocket` and `ReviveParkedPocket` answer nothing.
  - Added `expires_at: Timestamp` to `Batch` in `double/pachinko_double/pull.py` and
    passed `at + config.lease_ttl` from `_pull_within_lease` and
    `_pull_claims_front_pocket`.
  - Updated `double/pachinko_double/settle.py` so `_extend` returns `expires_at`, the
    four mark effects and `_renew` answer `expires_at`, `_release_requeues_pocket`
    answers `(PocketFate.QUEUED, lease.id)`, and `_release_idles_empty_pocket` answers
    `(PocketFate.IDLE, lease.id)`.
  - Updated `Queue.{publish, ack, nack, renew, release}` and `_apply` docstring in
    `double/pachinko_double/queue.py` to return the answered values.
- **Double tests and guide (`double/tests/`, `double/README.md`):**
  - Updated `S101` (`test_a_tick_with_nothing_due_moves_latest_and_every_clock_rule_holds_a_backward_clock`)
    in `double/tests/test_expiry.py` to assert `("idle", lease_id)` (matching the Rust
    fix).
  - Updated `double/README.md`'s interface table, inspection seam description, and
    Scenarios A to D `pycon` walkthrough blocks (including `batch.expires_at` and
    printed `PublishOutcome`, `expires_at`, and `(PocketFate, lease_id)` outputs).
- **`double/SPEC-NOTES.md` and `double/diagrams/findings-notes.svg`:**
  - Marked finding `2` as answered and applied by decision `0025`
    (`tickets/T51-answers.md`, rulings `2026-12-07` and `2026-12-10`), added the
    `2026-12-07` ruling row, marked the `2026-11-19` ruling row as replaced history,
    updated the flowchart and matrix alt text, updated `What each trigger answers`
    across all three columns, and updated `N13`, `N24`, `N32`, and `N38` (leaving `T50`
    and `T52` text intact). Updated `<desc>` and footer text in
    `double/diagrams/findings-notes.svg`.
- **Verification:**
  - `PACHINKO_DOUBLE_SUITE=recipe python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`
    passed `309` tests (`OK`) locally under Python `3.12.16` (covering `GuideTest`
    doctests, `NamespaceTest`, and `ScenarioCoverageTest`).
  - At `b32d814`, run by the manager: `just python-double` exit `0`, `"Ran 309 tests"`,
    `"OK"`.

### The handbook and the catalog (step 9)

- **Handbook (`docs/`):**
  - `docs/reference/http-api.md`: updated `POST /leases/{lease_id}/ack` and `/nack` replies in
    the routes table to `200 {"expires_at": 1762500300000}`, updated `POST /leases/{lease_id}/release`
    to `200 {"pocket": "queued", "lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800"}` or
    `{"pocket": "idle", "lease_id": "..."}`, added release to the `lease_id`-carrying routes,
    and updated the prose so ack and nack explain returning the lease's new `expires_at`
    for a first mark and a repeat alike (making repeats indistinguishable from first marks)
    and release explains `lease_id` as the ended lease's id.
  - `docs/reference/api.md`: updated `ack` and `nack` descriptions to return `expires_at`
    (`Timestamp`) for first and repeated marks, removed `SettleOutcome`, and updated
    `release` to return `(PocketFate, LeaseId)` without exposing the ended `Lease` (noting
    that `TickReport` still exposes lapsed `Lease`s).
  - `docs/explanation/architecture.md`: removed `SettleOutcome` from the crate root
    surfaces row and updated the lease-registry paragraph to explain that `release` returns
    `(PocketFate, LeaseId)` without returning the ended `Lease` while `tick` returns
    lapsed `Lease`s in `TickReport`.
  - `docs/project/terminology.md`: updated `Lease` (`release`'s answer carries `lease_id`)
    and `Batch` (`expires_at` carried beside `lease`, `pocket_key`, and records), and
    added `Publish outcome` (`PublishOutcome`) and `Pocket fate` (`PocketFate`) from
    `docs/specs/pachinko.allium`.
  - `docs/reference/testing.md`: updated the `Tags` convention and catalog intro to note
    `S023` corner 1 in its second tagged test, added `a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it`
    to row `S023`, and updated row `S084` to state that a repeat ack or nack answers the
    new `expires_at` like a first mark.
- **READMEs and changelog (`crates/libpachinko/README.md`, `README.md`, `CHANGELOG.md`):**
  - `crates/libpachinko/README.md`: updated `ack`, `nack`, and `release` signatures, the
    `Outcomes` table (`Timestamp` and `(Queued or Idle, lease_id)`), summary prose,
    sequence diagram labels, and the `Usage` snippet (`Ok(expected)` and
    `Ok((PocketFate::Queued, lease))`, dropping `SettleOutcome`).
  - `README.md`: updated the sequence diagrams' `ack` and `release` reply labels
    (`new expires_at`, `idle and lease id`, `queued and lease id`).
  - `CHANGELOG.md`: added T51 `BREAKING` entries under both `libpachinko` `[Unreleased]`
    and `pachinko` `[Unreleased]` (`### Changed` and `### Removed`), and corrected the
    earlier Unreleased entries that stated `SettleOutcome`, `{"outcome": "acked" | "nacked"}`,
    or an ended `Lease` returned by `release`.
- **Verification (at `7593992`, run by the manager):**
  - `just python-double`: exit `0`, `"OK"` (`309` tests).
  - `just check-docs`: exit `0`, `"Validated 57 pages and 58 canonical topics."`.
  - `just check`: exit `0`, `"All checks passed and the worktree is unchanged."`; `git status --short` empty.

### Adversarial reviews (T51-1, T51-2, T51-3)

#### T51-1 (step 2's trial and the STOP 1 questions), at `9b4cdbc`, then the fix `9b4cdbc..0bc2af2`

- Harness: Codex, `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only -C <worktree> -o <last-message> "<brief>" < /dev/null`, in place of the model `CONVENTIONS.md` §14 prints, by the maintainer's instruction. Both lenses (conformance, breakage), two rounds; every run exited 0 with no usage limit. Triage by the manager (neither the reviewers nor the builder who wrote the draft); every finding was valid, so none was rejected. Verdicts: `ai_tmp/review/T51-1/verdicts.md` (not committed).
- Round 1 (11 findings, C01 to C11; two high): the trial restored the module once, not after each form (C01, fixed: rerun at `9b4cdbc` restoring after every form, results identical); reference routes untried (C02, fixed: form F tried, the typed receiving rule shown inexpressible); the draft's recommendation led and added a fourth skip condition (C03); D2's inherited signatures unstated (C04); E1 is a lookup, not a spelling (C05, high); the no-enum form not set apart (C06); the release question's premises wrong: `release_with`, not `Leases::end`, builds the status, and `TickReport.lapsed` still shows expired leases (C07, high); the lease representation and the double not asked (C08); the Batch Verification pattern (C09); `identity.rs` outside Files touched (C10); a live link in a quote (C11). All applied to the record by the builder at `0bc2af2`.
- Round 2 (11 and 11 findings over the fix; high: E1 still selectable, witness options that leave tags unobserved, the walk's need for the ended lease, the double's decided answers shown as readings): applied by the manager's final question text (E1 shown but not offered; the witness question rebuilt with a column per tag and the walk, after a second, narrow Neon read; Released as keep or remove; the double's release asked directly; rank apart from payload) and by the builder at `532a283` (S101's dead letter is the release's; `shared_id`; the per-rule Batch check and `at` in acceptance, planned for step 10; wording). Round 2 was the last round; nothing is left open from it.
- Round 2, one line per finding (triage inline by the manager; verdicts in `ai_tmp/review/T51-1/verdicts.md`, not committed; every finding valid):
  - `R2-01 = R2-B01` (high): E1 is a lookup of a value type, null on a miss, not a spelling. Applied: shown at STOP 1 as passing, not offered.
  - `R2-02 = R2-B10`: form F over-claimed (Defaults are named instances; rule 24b checks field names, not values). Applied: F described as partly defined.
  - `R2-03 = R2-B02` (high): witness options left tags unobserved. Applied: the question rebuilt with a column per tag and the walk.
  - `R2-B03` (high): the walk needs the ended lease for `check_transitions`. Applied: each option said what the walk checks.
  - `R2-B04`: S101's dead letter is the release's, not the nack's. Applied by the builder at `532a283`.
  - `R2-04 = R2-B05`: no private variant; keep is the default. Applied: Q6 put as keep or remove.
  - `R2-05 = R2-B06` (high): the double's renew and `Batch.expires_at` are decided; only its release id was open. Applied: Q7 asked that alone.
  - `R2-06`: rank bundled with payload. Applied: a rank-only variant added to Q3.
  - `R2-07`: the double's reply shapes under reading A. Applied: a conditional follow-up, not asked because Q3 chose reading B.
  - `R2-08 = R2-B09`: the Batch check per Pull rule, and `now` to `at`. Applied at step 10.
  - `R2-09 = R2-B07`: the no-enum form leaves downstream types open. Applied: said in Q2.
  - `R2-10 = R2-B08`: `shared_id`, and the Verification count 2 to 3. Applied in Q4, step 6 and step 10.
  - `R2-11 = R2-B11`: wording. Applied by the builder at `532a283`.
- `just check` at `0bc2af2` and at `532a283`: `All checks passed and the worktree is unchanged.` (exit 0, run by the manager).

#### T51-2 (step 4's spec diff and step 5's model and mutants diff), over `6778e9b...97059bf`

- Harness: Codex, `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only -C <worktree> -o <last-message> "<brief>" < /dev/null`, in place of the model §14 prints, by the maintainer's instruction; both lenses (conformance, breakage), one round, both exited `0`, no usage limit; triage inline by the manager; no high finding, so one round. Verdicts: `ai_tmp/review/T51-2/verdicts.md` (not committed).
  - `C01 = B01` (`just verify-quint` not yet run): valid. Run by the manager at `97059bf`, exit `0` (step 5 record).
- Both lenses: no finding on scope, the twelve `ensures` and their outcomes and fates, guards, both `Batch` emissions, refused and unanswered steps (still `NoAnswer`), the model's `Answer` fields, the unmodelled list, and the six re-cut mutants (each still breaks its named property by inspection within the `5`-step bound).
- Verdicts and resolution:
  - `C03` (`quint/pachinko.qnt`, `"Not yet modelled"` line ~32): valid — named `OutcomeSuperseded` when referring to the Allium's answer; fixed to `PublishOutcome.superseded`.
  - `B04` (step 5 hand-back list of definitions reading `answer`): valid — omitted `effect_PullWithinLease`, `effect_PullClaimsFrontPocket`, `effect_HoldRecord`, and `effect_PullFindsNoPocket`; added above.
  - `B03` (step 5 hand-back verification limit): valid — recorded that a wrong outcome copied into both a `Publish` action and its `effect_<Rule>` would pass the Quint gates, so per-rule mapping to the module is held by reading.
  - `C04` (`docs/decisions/0022-quint-model-of-the-queue.md`, ~line `363`): valid — still says other rules' effects expect no answer or `NoPocketAvailable`, now stale since publish and release effects expect `Published` or `Released`; outside `Files touched`, so untouched and handed back below.
  - `C02 = B02` (step 10 Acceptance and Verification plan): valid — noted above for step 10 (`Batch` check with `at` per `Pull` rule, and model acceptance line noting the `QM09` exception for `Batch.expires_at`).

#### T51-3 (closing review after step 10)

- Harness: Codex, `codex exec -m gpt-6.2-sol -s read-only -C <worktree> -o <last-message> "<brief>" < /dev/null`, in place of the model §14 prints, by the maintainer's instruction; both lenses over `git diff 6778e9b...5f9a00c` (the whole ticket), one round, both exited `0`, no usage limit. Triage inline by the manager. No high finding, so one round. Verdicts: `ai_tmp/review/T51-3/verdicts.md` (not committed).
- Checkpoint questions with no finding, from both lenses: no layer still answers an ack's `outcome` in the library, the service or the double; no layer answers something the module does not name, or tells a first mark from a repeat; no tag stays on a test that no longer observes its released lease; no refusal, guard, check order or lease id changed; every `// obligation:` id is in `just plan-spec pachinko`'s output (both reviewers ran it: 241 ids; of 254 distinct Rust tags, 237 are in it and the other 17 name module `@guarantee`s, as Acceptance allows).
- Findings, one line each (C conformance, B breakage):
  - `C01 = B01` (medium): the load generator's ack counted `{"expires_at": 5, "outcome": "acked"}` as success. Valid. Applied at `7cb6460`: it refuses a reply carrying `outcome`, with a unit test of the mixed reply.
  - `C02` / `B07` (medium / low): the idle W1 witness granted and released at one instant, so `ended_at` could not be told from `granted_at`. Valid. Applied at `7cb6460`: the clock moves between grant and release.
  - `C02` / `B06` (medium): the stamping test in `decay.rs` took its expected time from the shed entry it checks. Valid. Applied at `7cb6460`: the expected time comes from the fixture's clock.
  - `C03` (medium): both `Ending::end` helpers dropped the fate. Valid. Applied at `7cb6460`: each asserts the `(fate, id)` pair.
  - `C04 = B03` (low / medium): the double's tests passed bare strings, since a `StrEnum` equals its string. Valid. Applied at `7cb6460`: enum identity is asserted.
  - `C05 = B02` (low / medium): S047 on the wire could credit the intervening pull for the extension. Valid. Applied at `7cb6460`: the repeat nack is compared with the pull's `expires_at`.
  - `C06 = B05` (medium): Verification printed `exit 0` on an absence search after a failed read, and a failed gate still let the block end `0`. Valid. Applied at `108d6f7` for the absence searches: each runs only after its read and a positive control over the same input succeed, and otherwise prints FAIL and exits 1. Applied by the manager after `2222cb9` for the gates: each runs under `must` and stops the block on a non-zero exit. Both halves were shown to fail closed (step 10 record).
  - `C07` (medium): root `README.md` and `crates/libpachinko/tests/queue/publish.rs` were outside Files touched. Valid. Put to the maintainer, ruled "Ratify both" on 2026-12-11 (recorded after Q9); both are in Files touched.
  - `C08 = B11` (medium / low): the docs promised a strict advance and `now + lease_ttl`. Valid. Applied at `108d6f7`: the answer is `at + lease_ttl`, `at` the later of the clock and the queue's latest time, and a repeat may answer the same value.
  - `C09 = B12`, with `B14` (low): the double's notes and guide still said an action answers nothing or a stale publish emits nothing, and the ticket still called the double's release id a reading. Valid. Applied at `108d6f7`.
  - `C10 = B13` (low): the CHANGELOG overstated what Quint models and misnamed `Supersede` and `Renew`. Valid. Applied at `108d6f7`.
  - `C11` (low): corner 1 was a second S023 owner, because the manager had asked for it tagged S023. Valid. Applied at `7cb6460`: a new row, S109, in both suites; the catalog is at 107 rows.
  - `C12` (low): the step 6 record lacked some assertion output and `--locked` on one command. Valid. Applied at `108d6f7` from the manager's outputs.
  - `C13` (low): the T51-1 round 2 and T51-2 records lacked a disposition per finding and the verdicts path. Valid. Applied in this record by the manager.
  - `B04` (medium): Verification could pass an undeclared `PublishOutcome.bogus` or `PocketFate.bogus`, which the checker accepts (form trial, step 2). Valid. Applied at `108d6f7`: the distinct values in the module are compared with the declared sets, failing closed. The manager showed it biting on a copy with `PocketFate.bogus`: `FAIL: PocketFate.<v> values differ from idle, queued`, exit `1`; the real module gives exit `0`.
  - `B08` (low): S084's repeat nack could skip its write. Valid. Applied at `7cb6460`: the lease is read after the repeat nack.
  - `B09` (low): `renew_extends` reads `expires_at` by key, not the whole body. Valid, but the renew reply is not this ticket's ("the pull's and the renew's replies are not edited"). Handed back.
  - `B10` (low): at a TTL near `u64::MAX` ms the double's mark answer exceeds the Rust's saturated `Timestamp`. Valid and pre-existing: T51 only surfaces it in the mark answers. Handed back.

### Verification output (step 10)

- **Upstream check (`origin/quint-spec`):** manager fetched `origin` before step 10 and confirmed `origin/quint-spec` is still `6778e9b` (the base), so merging `origin/quint-spec` is a no-op (`T46`, `T47`, `T48` have not landed there) and step 5 is not redone.
- **Planned `Acceptance criteria` and `Verification` edits applied at step 10:**
  - `Acceptance criteria`: updated `expires_at: now + config.lease_ttl` to `expires_at: at + config.lease_ttl` (`T55`) and added the not-yet-modelled `QM09` exception note for `Batch.expires_at` (`T51-2` finding `C02 = B02`).
  - `Verification`: set `base=origin/quint-spec` (`6778e9b`); replaced the single whole-module `Batch` pattern with a per-`Pull`-rule (`PullWithinLease`, `PullClaimsFrontPocket`) extraction checking `expires_at: at + config.lease_ttl` (`T51-1` `C09`, `T51-2` `C02 = B02`); updated the expected whole-body release reply count in `crates/pachinko/tests/http.rs` from `2` to `3` (`shared_id` added in step 3 `Q4`); narrowed the `"outcome": *"(acked|nacked)"` and `"acked"` searches on `loadgen/src/client.rs` to the non-`#[cfg(test)]` extract `ai_tmp/t51-loadgen-client.rs` because `an_ack_reply_carries_expires_at_alone` at `loadgen/src/client.rs:347` constructs `json!({"outcome": "acked"})` as a negative control; and passed `"${base}"` to `just semver`.
- **Locally run non-`just` `Verification` checks (over `7593992`'s unchanged code, spec, model, double, and handbook files):**
  - Spec emission counts (`docs/specs/pachinko.allium`): `Published` `5` (`exit 0`), `Renewed` `1` (`exit 0`), `Marked` `4` (`exit 0`), `Released` `2` (`exit 0`).
  - Publisher check: `triggers that bind a publisher: 0 (rg exit 1); emissions that name one: 0 (rg exit 1)` -> `exit 0`.
  - Per-rule `Batch` check: `PullWithinLease: 1 (rg exit 0)` (`exit 0`), `PullClaimsFrontPocket: 1 (rg exit 0)` (`exit 0`).
  - Spec diff (`origin/quint-spec...HEAD -- docs/specs/pachinko.allium`): `12` added answers (`exit 0`); no added or removed `requires` or `when` line (`rg` exit `1` -> check `exit 0`).
  - Code, loadgen, wire, and docs negative/positive checks: `PocketFate` found in `16` files (`exit 0`), zero `SettleOutcome|settle_outcome|SettleReply` (`exit 0`), `"outcome"` positive control in `http-api.md` (`3`), `http.rs` (`13`), `batch_publish.rs` (`3`) (`exit 0`), zero `"outcome": *"(acked|nacked)"` in `crates docs/reference docs/how-to README.md ai_tmp/t51-loadgen-client.rs loadgen/src/{main,probe,report,workloads}.rs` (`exit 0`), `13` `expires_at` matches and zero `"acked"` in `ai_tmp/t51-loadgen-client.rs` (`exit 0`), `ReleaseReply { ... lease_id }` found at `crates/pachinko/src/http/leases.rs:44-46` (`exit 0`), `3` whole-body `"pocket": "(queued|idle)", "lease_id"` matches in `crates/pachinko/tests/http.rs` (`exit 0`), `batch_publish.rs` positive control matched and diff against `origin/quint-spec` empty (`exit 0`), `double/tests` and `double/README.md` `expires_at` in `11` files and zero `answers? nothing|publish_answers_nothing` / `it answers nothing` (`exit 0`).
- **Manager-verified gates before the review:** `97059bf` (`just check-quint`, `just verify-quint` exit `0`), `69ec636` (`just check-specs`, `just analyse-specs`, `just plan-spec pachinko` exit `0`), `3a57b52` (`just test-loadgen` exit `0`, `just loadgen consume` exit `0`, `just semver origin/quint-spec` exit `100` naming only `SettleOutcome`, `just effects` exit `0`), `01542fb` (`just coverage` exit `0`, `98.99%`), `7593992` and `5f9a00c` (`just check` exit `0`).

#### At `108d6f7` (after the `T51-3` fixes), run by the manager

The whole Verification block above, run with `bash` from the ticket's text, exit `0`, with `just verify-quint` taken out of the block and run on its own right after, at the same commit:

- `just check-specs`: `allium check: 1 specifications, no diagnostics and no findings.` (exit `0`); `just analyse-specs`: `allium analyse: 1 specifications, no diagnostics and no findings.` (exit `0`); `just plan-spec pachinko` exit `0`.
- Emission counts `5`, `1`, `4`, `2` (exit `0` each); `PublishOutcome distinct values: exit 0`; `PocketFate distinct values: exit 0`; `triggers that bind a publisher: 0 (rg exit 1); emissions that name one: 0 (rg exit 1)`, then `exit 0`; `PullWithinLease: 1`, `PullClaimsFrontPocket: 1`; `spec diff positive control: 12 added answer ensures (exit 0)`; `spec requires/when unchanged: exit 0`.
- Every absence search on the code, the load generator, the wire tests, the double and the pages after its positive control: exit `0` each (for example `loadgen acked absent: exit 0`); three whole-body release replies in `crates/pachinko/tests/http.rs`; `batch_publish.rs` unchanged against the base.
- `just check-quint`: `check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0` (exit `0`).
- `just verify-quint` (exit `0`): `pachinko_walk: Canary violated`; `pachinko_walk: 39 properties hold for 5 steps, in 10 pass runs`; all 10 witnesses reached and all 21 mutants caught; `quint: verified in 2668 s: 1 instance, 39 properties, 10 witnesses, 21 mutants, 42 runs, 1 receipt`. The model has not changed since `97059bf` but for one comment.
- `just python-double`: `Ran 309 tests`, `OK` (exit `0`).
- `just test`: `317 tests run: 317 passed, 0 skipped`, then the doctests (exit `0`).
- `just test-loadgen`: `test result: ok. 16 passed; 0 failed` (exit `0`).
- `just coverage`: lines `5051`, missed `51`, `98.99%` (exit `0`).
- `just effects`: `effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs;` (exit `0`).
- `just semver origin/quint-spec` exit `100`, advisory and expected: `202 checks: 201 pass, 1 fail, 0 warn, 58 skip`; the one failure is `enum_missing` for `enum libpachinko::SettleOutcome`; `Summary semver requires new major version: 1 major and 0 minor checks failed`. It names nothing else; `cargo-semver-checks` does not flag the changed return types of `ack`, `nack` and `release`.
- `just check-docs`: `Validated 57 pages and 58 canonical topics.` (exit `0`).
- `just check`: `All checks passed and the worktree is unchanged.` (exit `0`); `git status --short` printed nothing.

#### At `2222cb9` (the manager's record commit), run by the manager

- Loopback `just loadgen consume`, rerun because `7cb6460` changed `Client::ack`'s parse: the service started with `pachinko serve --listen 127.0.0.1:0`, then `just loadgen consume --base-url http://127.0.0.1:64631 --seconds 2 --runs 1 --fill 2000 --clients 4`, exit `0`: `run 1: 22132 acked/s (8000 acked) over 0.361 s, 0 errors`. The 8000 is the fill rounded up to whole batches by the load generator.
- The assertions `T51-3` strengthened, shown to bite, each break applied alone and restored:
  - Release answers the other fate (step 7's break 2) with `cargo test -p libpachinko --test queue --all-features --locked --no-fail-fast`: `123 passed; 17 failed`, up from 10 at `3a57b52`. The new failures are the `Ending::end` scenarios (`scenario_a` to `scenario_d`, `a_pocket_whose_records_were_all_acked_or_nacked_idles_on_release_and_on_lapse`, `a_pocket_whose_records_were_all_acked_with_one_deferred_version_is_queued`) and S101.
  - The load generator's `outcome` guard removed, with `cargo test --manifest-path loadgen/Cargo.toml --locked`: `15 passed; 1 failed`, `client::tests::an_ack_reply_carries_expires_at_alone` panicked at `src/client.rs:348`.
- `C06 = B05`, shown to fail closed: the spec-diff guard run with `base=origin/no-such-branch` printed `fatal: bad revision 'origin/no-such-branch...HEAD'` and `FAIL: git diff on docs/specs/pachinko.allium failed or was empty`, exit `1`. B05's second half (a failed gate still let the block end `0`) was not yet fixed at `108d6f7`. The manager fixed it after `2222cb9`: each gate line runs under `must`, which stops the block with exit `1`; the emission counts are exact (`must_count`); and `just semver` must exit `100` with ` 1 fail, ` and `enum libpachinko::SettleOutcome` in its report. `must false` was shown to stop with `FAIL: false (exit 1)`, exit `1`.
- The CHANGELOG's T51 entry names the two new catalog rows (`S108` and `S109`; 107 scenarios total).

#### At `bdcf60b` (the fail-closed block), run by the manager

The whole Verification block above, run with `bash` from the ticket's text, block exit `0`. Its verify-quint line was replaced by a note, because `just verify-quint` ran at `108d6f7` (exit `0`, above) and `quint/` and `docs/specs/` are unchanged since (`git diff 108d6f7..bdcf60b -- quint docs/specs` prints nothing):

- `just check-specs exit 0`, `just analyse-specs exit 0`, `just plan-spec pachinko exit 0`.
- `ensures: Published\(: 5 (rg exit 0)`, `ensures: Renewed\(: 1`, `ensures: Marked\(: 4`, `ensures: Released\(: 2`; `PublishOutcome distinct values: exit 0`; `PocketFate distinct values: exit 0`; `triggers that bind a publisher: 0 (rg exit 1); emissions that name one: 0 (rg exit 1)`; `spec diff positive control: 12 added answer ensures (exit 0)`; `spec requires/when unchanged: exit 0`; `batch_publish.rs unchanged: exit 0`.
- `just check-quint exit 0`; `just python-double exit 0` (`Ran 309 tests`); `just test exit 0` (`317 tests run: 317 passed, 0 skipped`); `just test-loadgen exit 0` (`16 passed; 0 failed`); `just coverage exit 0` (lines `98.99%`); `just effects exit 0`.
- `just semver exit 100`, accepted only with ` 1 fail, ` and `enum libpachinko::SettleOutcome` in its report.
- `just check-docs exit 0` (`Validated 57 pages and 58 canonical topics.`); `just check exit 0` (`All checks passed and the worktree is unchanged.`); `git status --short empty: exit 0`.

### Handed back

- **`docs/decisions/0022-quint-model-of-the-queue.md` (~line `363`):** stale sentence stating that other rules' effects expect no answer or `NoPocketAvailable` (since step 5's publish and release effects now expect `Published` or `Released`); outside `Files touched`, left untouched per `T51-2` finding `C04`.
- **`tickets/T52-refusals.md` (noted from Step 3 `Q9`, not edited here):** refusal guarantee wording updates to `"…tells the caller its name and the arguments that identify what it refused."`, and `Renewed`/`Marked`/`Released` keep `lease: lease` once `T52` adds by-id lookup (Step 3 `Q8`).
- **`crates/pachinko/tests/http.rs` `renew_extends` (`T51-3` `B09`):** it reads the renew reply's `expires_at` by key rather than asserting the whole body, so a renew reply that gained a field would pass. The renew reply is not this ticket's to edit; for the next ticket that changes it.
- **The double's timestamp addition at the limit (`T51-3` `B10`):** with a TTL near `u64::MAX` ms the double's mark answer (`double/pachinko_double/settle.py`) exceeds what the Rust's saturating `Timestamp` addition gives (`crates/libpachinko/src/timestamp.rs`). It predates this ticket, which only surfaces it in the mark answers; whether the double saturates or the configuration bounds the TTL is the maintainer's to order.
- **The reviewer:** every checkpoint (`T51-1`, `T51-2`, `T51-3`) ran Codex `gpt-6.2-sol` in place of the model `CONVENTIONS.md` §14 prints, by the maintainer's instruction.

## Open points

Settled during the work, each recorded above: the form of the six values, the released-lease witness, `LeaseStatus::Released`, which arguments an answer names and what the double's release returns (step 3, 2026-12-10); the names `PublishOutcome` and `PocketFate` (kept, Q1 and Q2); where the revive corners are pinned (S108 and S109, step 6 and `T51-3` `C11`); the base (`quint-spec` at `6778e9b`, unmoved at step 10). The order against T46, T47 and T48 stays open: none had landed on `quint-spec` when this ticket closed, so whichever lands second re-reads this one. The points as written before the work:

- **The form of the six values.** Decision 0025 leaves it to this ticket. Step 2 tries
  the forms and step 3 puts them to the maintainer unless one is a declared enum,
  spelled as the language reference defines, with no further declaration.
- **What witnesses a released lease in the Rust tests**, and whether
  `LeaseStatus::Released` stays public: step 3.
- **Which arguments an answer names.** The confirmed rule says "the arguments it
  answers" and no answer says whether that is every argument of the trigger. Step 3
  puts the two readings, and the drafted lists land only as the answer leaves them.
  The caller is not part of it: `Published` names the publisher while `Publish` takes
  one, and whichever of this ticket and T45 lands second takes it out.
- **The names `PublishOutcome` and `PocketFate`** are the draft's. This ticket keeps
  them unless step 3's answer changes the form in a way that removes or renames them.
- **The Rust's release returns a pair,** `(PocketFate, LeaseId)`. Decision 0025 says
  what it carries and names no type for it. A named type would be a new public name no
  answer gives.
- **What the double returns.** Decision 0025 gives the double's publish an outcome,
  its ack and nack the timestamp and its release an answer that shows the fate. This
  ticket adds, as its own reading: the double's renew returns the timestamp and its
  `Batch` carries `expires_at`, both under ruling 1, and its release carries the
  lease's id beside the fate, as the Rust's does.
- **Where the two revive corners are pinned:** in an existing row's test or in a new
  row. Step 6 decides, with the catalog's next free id read at the time.
- **The base branch** is `main` if it holds `double/` and `quint/pachinko.qnt`; step 0
  asks if it does not.
- The order of this ticket and of T39, T45, T46 and T48 is not fixed. The second to
  land re-reads the first. T49 has landed, and this ticket starts from its merged text.
