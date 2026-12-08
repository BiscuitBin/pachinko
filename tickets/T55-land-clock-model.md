---
id: T55
title: "Land the clock model: the latest time as Queue state, the tick on a Timekeeping surface, its order and its report, across the specification, library, service, double and handbook (decision 0026, ruled)"
status: todo
depends_on: [T42]
parallel_with: []
branch: ticket/t55-land-clock-model
estimated_size: L
---

# T55: Land the clock model: the latest time as `Queue` state, the tick on a `Timekeeping` surface, its order and its report, across the specification, library, service, double and handbook (decision 0026, ruled)

## Context

`docs/specs/pachinko.allium` reads `now` in seventeen of its rules and never says what
`now` is. It names no process that notices a due lease or a due shed entry, it does not
say that time cannot run back, and it does not say whether a refused action has a time.
`double/SPEC-NOTES.md`, the notes of the Python double of the library, raised these as
findings 9, 10 and 13 (its time part) and as note N37 under finding 6; the notes are
N01, N28, N33, N35 and N37, with N34 for the order of work within one tick.

`tickets/T42-clock-model.md` explored the clock model, wrote
`docs/decisions/0026-clock-model.md` and put every open point to the maintainer, who
ruled on 2026-12-07 and 2026-12-08. T42 changed no rule, no crate and no line of the
double. This ticket lands the whole of that ruling in one change, the specification
first and the code after it, so that the specification and the code agree when it lands:
the specification, the Quint model where it models what changes, the Rust library and
the service, the Python double and its notes, the scenario catalog and the handbook, the
dated notes in two decision records, and the text of the Quint model series that the
rulings overtake.

Nothing in this ticket re-opens a ruling. A finding that a ruling is wrong goes to the
maintainer as a question, never into a fix.

### The rulings of 2026-11-24

These came first and T42 built on them (`tickets/T42-clock-model.md`, "The rulings").

1. **The specification models the clock** (finding 10, N28). Time never runs back, and a
   refusal does not advance it.
2. **`now` may repeat** (finding 13's time part, N01). Two events can share a timestamp.
   No rule depends on a resolution, and milliseconds is each implementation's choice.
3. **A tick drains** (finding 9, N33 and N35). One time; every due lapse; then every due
   decay; until nothing is due at that time. So an entry a lapse creates with a zero TTL
   decays in the same tick.
4. **The clock source: anchored monotonic is the starting position.** The service reads
   the wall clock once at start, and from then on its reading is that anchor plus the
   monotonic time elapsed since. The specification names no source. The hold, the
   greater of a reading and the latest time, stays.
5. **The shape of the work.** T42 explores and asks, then creates the ticket that lands
   the ruling. This is that ticket.

### The rulings of 2026-12-07 and 2026-12-08

Each answer is quoted as `tickets/T42-clock-model.md` records it in its hand-back notes,
under "The maintainer's ruling (step 6)". The answers are the labels of the options the
maintainer selected; "(Recommended)" is part of a label and marks the option the asking
agent recommended. `docs/decisions/0026-clock-model.md` gives every option that lost and
what it cost.

On 2026-12-07, the second asking:

| Question | Answer |
| --- | --- |
| Open point 1: what the rules do with a clock reading behind the latest time, and where "never decreases" lives | "Form (a), held" |
| Sub-point 1c: which accepted outcomes move the latest time | "Only rules that read now" |
| Open point 3: does a tick with nothing due move time on | "Yes" |
| Open point 2: is a tick one outcome, or several | "Several outcomes" |
| The draft's own two statements (an outcome has one time; no action is processed inside a tick) | "Both stand" |

On 2026-12-08, the third asking:

| Question | Answer |
| --- | --- |
| Open point 5: the expiry rules' two repeated `requires` (N37) | "Restatements, time carried (Recommended)" |
| Open point 4: what a tick reports (N33) | "Leases and two counts", with the note: "We should go with option 2 or option 3. Given our performance" |
| Open point 4: where the tick is stated, and how the idle tick's move is written | "Surface plus a tick rule" |

On 2026-12-08, the remaining dialogs:

| Question | Answer |
| --- | --- |
| Tick order 1: the primary order of the lapses of one tick | "Earliest expires_at (Recommended)" |
| Tick order 2: the tie-break at equal `expires_at` | "Grant order (Recommended)" |
| Tick order 3: the shed entries of several lease ends in one tick | "By lapse order (Recommended)" |
| Tick order 4: the due decays of one tick | "Category, then expiry" |
| Open point 6, the lapse intent: does the behaviour change | "No change" |
| Following "Leases and two counts": what the double's report does | "Narrows to counts" |
| Open point 7: does anchored monotonic stand on the evidence | "Anchored monotonic stands (Recommended)" |
| Must the stamps be calendar time | "Calendar-shaped is enough (Recommended)" |
| Does the double gain a real clock | "Guidance only (Recommended)" |
| Is "wall clock with refusal" the reading the record gave it | "Yes (Recommended)" |
| Finding: the refused equal-rank publish moves the Rust's latest time | "Fix it in the follow-up (Recommended)" |
| Finding: the tie among equal `shed_at` in the capacity order | "Leave open for now (Recommended)" |
| Where decision 0019 is marked with its dated note | "Here, with this record" |
| The follow-up tickets' split and base | "One ticket, on quint-spec (Recommended)" |
| Who rewrites the Quint series' text that "Surface plus a tick rule" and "Leases and two counts" change | "T55 rewrites them" |

What those labels mean is T42's reading of them, recorded beside the answers in the same
hand-back and in the record; it is restated here so that this ticket can be run alone.

- **"Form (a), held".** `now` is the clock's reading and may be behind an earlier one.
  The queue holds the latest time as state, `queue.latest`. Every rule that reads the
  clock takes `at = max(now, queue.latest)`, stamps from `at` and sets `queue.latest` to
  `at`. So a reading behind the latest time is held at it, and no action, lapse or decay
  is refused or held back for its time. The hand-back says the answer restates the
  wording of rulings 1 and 4 above: "what never decreases is the queue's time".
- **"Only rules that read now".** A rule that reads no clock leaves the latest time
  alone, and so does a refusal, which fires no rule.
- **"Yes"** and **"Surface plus a tick rule".** Every tick moves time on, an idle one
  too. A new `surface Timekeeping` provides `Tick()`, and `rule TickMovesTimeOn` sets
  `queue.latest` on every tick, so "Only rules that read now" has no exception.
- **"Several outcomes"** and **"Both stand".** Each lapse, with its expiry rule and its
  `Freed` rules, is one outcome, and each decay is one outcome, all at the tick's one
  time. An outcome has one time. No action is processed inside a tick.
- **"Restatements, time carried (Recommended)".** The expiry rules' `requires: lease.status = active`
  and their `requires` on `expires_at` restate `LeaseLapses` and are labelled so, and
  `LeaseLapsed(lease, at)` carries the tick's time to them.
- **"Leases and two counts"** and **"Narrows to counts".** A tick reports the leases it
  lapsed and two counts, and nothing else. The double's `TickReport`, which carries the
  decayed entries today, narrows to counts. The note on the first answer ends where it
  is quoted; the hand-back says it was asked for again and no more was given.
- **The four orders.** The lapses of one tick go earliest `expires_at` first, and ties in
  the order the leases were granted. The shed entries of several lease ends are created
  lapse by lapse in that order. The decays take the due superseded records first and
  then the due dead letters; the hand-back glosses "Category, then expiry" as "the
  Rust's order today: superseded records, then dead letters, each by expiry and then
  arrival".
- **"No change".** The lapse intent changes nothing: an expired lease still ends at the
  next tick, branch A of decision 0019 stands, and no lapse-intent ticket exists.
- **The source.** Anchored monotonic stands. Stamps need only be calendar-shaped. The
  double gains no real clock; the Python pair of ruling 4 is guidance only.
- **"Leave open for now (Recommended)".** Which of two entries with equal stamps is removed first for
  capacity (`NeverRefusedForCapacity`) stays open. This ticket states no tie-break.
- **"Here, with this record".** T42 added a note dated 2026-12-08 under the title of
  `docs/decisions/0019-service-runtime-tokio-and-http.md`. It says "The code has not
  moved yet" and that this ticket "lands the change and revises this record then". So
  this ticket revises that note when the code lands; it does not add the first one.
- **"T55 rewrites them".** The Quint model series' own tickets under
  `.scratch/quint-model/` hold sentences the rulings overtake. This ticket rewrites
  them (step 9).

### The specification text

The ruled text is a checked draft, not this ticket's to write.
`docs/decisions/0026-clock-model.md` carries it under the heading "The ruled text",
inside "The draft", as a patch against `docs/specs/pachinko.allium`, with the list of
what it adds and changes, the four clauses below and what Allium 3 could not express.
The record says the patch was checked with `just check-specs` and `just analyse-specs`,
and that it is cut against the module as T42's merge of the base left it, with T49's
change in it. When this ticket was written the patch applied cleanly to that module,
and the names below were read from the result. If the module on the base has moved
since, step 2's second bullet applies. Step 1 re-reads each name against the record,
which wins.

- **Entity.** `Queue` gains `latest: Timestamp`. Its comment says that, like
  `next_position`, it has no first value until the module states the start of a
  deployment.
- **Surface, new.** `Timekeeping` provides `Tick()`, lists `LeaseLapses`,
  `SupersededRecordDecays` and `DeadLetterDecays` under `timeout:`, and carries four
  guarantees: `TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder` and
  `TickReportsLeasesAndCounts`. `Consuming` keeps its `timeout: LeaseLapses`.
- **Rule, new.** `TickMovesTimeOn`, `when: Tick()`.
- **Rules changed, seventeen.** Fourteen take `let at = max(now, queue.latest)`, stamp
  from `at` and gain `ensures: queue.latest = at`: `Supersede`, `DropStalePublish`,
  `PullWithinLease`, `PullClaimsFrontPocket`, `AckMarksRecord`, `AckRepeats`,
  `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`,
  `ReleaseIdlesEmptyPocket`, `LeaseLapses`, `SupersededRecordDecays` and
  `DeadLetterDecays`. The three temporal triggers compare `expires_at` with
  `max(now, queue.latest)`. `LeaseLapses` emits `LeaseLapsed(lease: lease, at: at)`.
  The three expiry rules, `LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront` and
  `LeaseExpiryIdlesEmptyPocket`, answer `LeaseLapsed(lease, at)`, read `at` and no `now`
  of their own, and carry the labels on their restating `requires`.
- **Invariants, five new, top level.** `GrantedNotAfterLatest`, `EndedNotAfterLatest`,
  `ShedNotAfterLatest`, `HeldNackNotAfterLatest` and `DeadLetterNackNotAfterLatest`. No
  existing invariant changes.
- **Guarantee changed.** `ExpiryRecoversWithinTtl`, on `Consuming`, is reworded around
  the tick.
- **Comments.** The header's Includes and Excludes; four Vocabulary entries, `Due`,
  `Tick`, `Outcome` and `Latest time`; the `Queue` comment; a new `Clock` comment; the
  `Lease expiry` comment, rewritten; one sentence added to the `Lease end` comment; a new
  `Decay` comment; and one clause of the TTL invariants comment.
- **Unchanged by design.** No rule, invariant, guarantee, surface or entity is removed.
  `NeverRefusedForCapacity` and `HeldRecordsOldestFirst` are untouched. The fifteen rules
  that read no clock gain nothing; among them are `PublishIntoNewPocket`,
  `PublishNewKey`, `DeferBehindHeldVersion` and `PullFindsNoPocket`.

**Four clauses of the draft go a step past the rulings' own words.** Each is one clause
and can be struck without touching the rest. The maintainer sees each at review, and
this ticket lands them as the record gives them and decides none.

1. *The tick is itself an outcome.* The `Clock` comment says `TickMovesTimeOn` answers
   the `Tick` itself, "which is one outcome more, the only one of a tick with nothing
   due". The ruling's list of a tick's outcomes names only lapses and decays.
2. *No tie-break for capacity.* After the order, the `Clock` comment says "It is no
   tie-break for NeverRefusedForCapacity", so that the creation order is not read as the
   tie-break the maintainer left open.
3. *The dates.* The `Clock` comment, the two new guarantees `TickAppliesInOrder` and
   `TickReportsLeasesAndCounts`, and the sentence added to the `Lease end` comment each
   say "Decided by the maintainer" with a date, as the module's other rulings do.
4. *The report lists the leases in lapse order.* `TickReportsLeasesAndCounts` and the
   `Clock` comment say "the leases it lapsed, in the order it lapsed them". "Leases and
   two counts" does not say that in its own words.

**What Allium 3 could not express, and how the text leaves it.** An implementation owes
each of these although no rule states it, and a test cites the guarantee by name.

- A tick's report is prose, under the name `TickReportsLeasesAndCounts`. A rule has no
  clause for a return value, and no one rule spans a tick's several outcomes.
- The order of the lapses and of the decays is prose, in `TickAppliesInOrder` and the
  `Clock` comment. A temporal rule fires per entity, and no form orders those firings or
  binds them into one tick. That a tick drains, and that no action is processed inside
  it, are prose too (`TickDrains`).
- Grant order has no field. `granted_at` can tie, because time may repeat, and the text
  adds no grant sequence to `Lease`. It says "in the order they were granted" and that
  grants are processed one at a time.
- The shed queues are sets in the module, not ordered queues. "By lapse order" is stated
  as the order the entries are created in, the way `HeldRecordsOldestFirst` already
  states an order. Nothing says a reader sees that order: the listing of the shed
  queues is ruled and not landed (`tickets/T39-decide-q2-q6.md`, deferred).

### What exists today

Re-read each at step 1. These were true on T42's branch, read first on its base,
`origin/quint-spec` at `e3744d1`; the quoted phrases and the counts were checked again
after T42 merged `origin/quint-spec` at `05f891d`. Line numbers move, so each is cited
by the item it names. T42's hand-back, "The re-read and the refusal paths
(step 1)", holds a table of every refusal path in both implementations.

**The specification** (`docs/specs/pachinko.allium`). `entity Queue` has one field,
`next_position: Integer`. Three rules fire on time, `LeaseLapses`,
`SupersededRecordDecays` and `DeadLetterDecays`, each on `expires_at <= now`. The module
has two surfaces, `Publishing` and `Consuming`; `Consuming` lists `LeaseLapses` under
`timeout:`, and no surface reports a lapse or a decay. Since T49, `Pocket.position` is
scoped to queued and leased pockets, and `ReleaseIdlesEmptyPocket`,
`LeaseExpiryParksPocket` and `LeaseExpiryIdlesEmptyPocket` each carry
`ensures: pocket.position = null`. The three expiry rules answer
`LeaseLapsed(lease)` and each repeats `requires: lease.status = active` and
`requires: lease.expires_at <= now` with no label. It counted 32 rules, 12 guarantees
and 35 invariants, 20 of them at the top level; the ruled text makes those 33, 16 and
40. Step 1 counts again, because other tickets move the same numbers.

**The Rust library** (`crates/libpachinko/`).

- `src/queue.rs`: `Queue` has a field `latest: Timestamp`, started at
  `Timestamp::default()` in `Queue::new`, and its private `fn now` sets `latest` to the
  greater of itself and the clock's reading and returns it. That is the hold as the
  ruled rules state it. The unit test `now_never_goes_back_when_the_clock_does` pins it.
- `fn now` is called at seven sites: `publish` in `src/queue/publish.rs`;
  `pull_within_lease` and `claim_front_pocket` in `src/queue/pull.rs`; `release` and
  `extend_lease` in `src/queue/renew.rs`; `mark_held` in `src/queue/settle.rs`; and
  `tick_counting` in `src/queue/expiry.rs`.
- `publish` calls `self.now()` after the unknown-publisher guard and before
  `self.pockets.publish(publication, stamp)?`, the call that can refuse. So a publish
  refused for an equal rank moves `latest`, and so does every accepted publish, whichever
  rule answers it. T42 showed the first with a temporary test (its hand-back, "The
  probe"): with the clock at 100 a lease is granted; at 500 a publish is refused for an
  equal rank; with the clock set back to 100, a renew extends the lease from 500.
- `release` calls `self.now()` after `authorise` and then has a second return of
  `LeaseActionError::LeaseNotActive`, on `self.leases.end(..)`. T42 read it as
  unreachable: `authorise` has just found the lease active in the same `&mut self` call.
- `tick_counting` calls `self.now()` once and unconditionally, so an idle tick already
  moves `latest`. It lapses every lease `Leases::due` returns, each through `lapse`,
  which is handed that one time, then calls `self.shed.decay(now)` once. `TickReport`
  holds `lapsed: Vec<Lease>`, documented "earliest `expires_at` first", and two counts,
  `decayed_superseded` and `decayed_dead_letters`. That is already "Leases and two
  counts".
- `src/queue/leases.rs`: the due leases are read from
  `by_expiry: BTreeSet<(Timestamp, LeaseId)>`, so a tie at equal `expires_at` is broken
  by lease id. The `LeaseIds` trait in `src/lease_ids.rs` promises only that a source
  never repeats an id; it promises no order. The two sources the repository ships,
  `CountingLeaseIds` and the service's `EpochSerialLeaseIds`, count upwards, so today the
  id order is the grant order with either (`docs/explanation/tick-order.md`, "The
  implementations today").
- `src/queue/shed.rs`: each shed queue is a `BTreeMap<(Timestamp, u64), _>` keyed by
  expiry and then arrival, the two sharing one arrival count. `Shed::decay` takes the
  due prefix of the superseded records and then of the dead letters. That is already
  "Category, then expiry".
- `src/queue/inspect.rs`: the `testing` feature's `Snapshot` holds `next_position`, the
  publishers, consumers, pockets, pocket order, leases and both shed queues. It does not
  hold `latest`, so no test that compares snapshots sees the hold move. Only S085
  (`tests/queue/settle.rs`,
  `a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing`) shows where the
  hold stands after a refusal, by setting the clock back and renewing.
- `tests/queue/walk.rs` and `tests/queue/walk/model.rs`: the walk records today's
  behaviour on purpose. The comment on `Walk::now` says the queue reads its clock "in an
  accepted step and in a publish by a joined publisher", the `publish` step sets
  `turn.reads = turn.pre.publishers.contains(&id)`, the `tick` step asserts "the
  lapses, in (expires_at, lease id) order", and the model's `tick` sorts the due leases
  by `(expires_at, lease id)`. `tests/queue/invariants.rs` says the walk checks "all 35
  invariants".
- `tests/queue/fixture.rs` holds each invariant's check by its specification name, and
  `tests/queue/main.rs` states the tag conventions: `// scenario:`, `// obligation:`
  with an id `just plan-spec pachinko` prints, and `// obligation: guarantee.<Name>`.

**The service** (`crates/pachinko/`). `src/clock.rs` holds `SystemClock`, a unit struct
whose `now` reads `SystemTime::now()` on every call; `SystemClock::new` reads the system
time once only to refuse a clock before the Unix epoch. Its doc comment says the system
time can step back and the queue keeps the latest reading. `src/actor.rs`: the `ticker`
sleeps one sweep on `tokio::time::sleep`, sends one `Tick` and waits for the owner's
answer; `sweep` applies `Queue::tick` and logs one line with three counts. The service
reads no field of `TickReport` but those counts.

**The Python double** (`double/`).

- `pachinko_double/queue.py`: `_Now` reads the injected clock at most once for an
  outcome, and only when a rule reads `now`. `Queue.tick()` reads the clock once, even
  when nothing is due, and keeps nothing from it. Each due lapse and each due decay is
  its own outcome, checked and committed as it goes. `TickReport` holds `lapsed`, a
  tuple of leases, and `decayed_superseded` and `decayed_dead_letters`, each a tuple of
  the entries themselves.
- The double holds no latest time. `FakeClock.set` in `pachinko_double/effects.py`
  accepts an earlier time, and its docstring says a state reached that way "may break
  an invariant, such as GrantedBeforeExpiry". The same file says "The double ships no
  real clock".
- `pachinko_double/expiry.py`: `due_lapses` sorts the due leases by `expires_at` with a
  stable sort over the snapshot's leases, "among equals in the order the leases were
  granted". The `LeaseLapsed` event carries only the lease's id, and the expiry rules
  read `view.now`. `pachinko_double/decay.py`: `due_superseded` and `due_dead_letters`
  filter each queue "in the queue's order", and `tick()` takes the superseded records
  first.
- `tests/test_coverage.py` reads the specification and the catalog. It holds
  `RULE_COUNT = 32`, `INVARIANT_COUNT = 35` and `SCENARIO_COUNT = 93`, requires every
  rule of the module to be a registered row that fired, every catalog row to be tagged
  by a double test, and finds each rule's trigger with `SPEC_WHEN`, a pattern that ends
  a clock trigger at `<= now`. The ruled triggers end `<= max(now, queue.latest)`, so
  the pattern stops matching them.
- `double/SPEC-NOTES.md` marks findings 9, 10 and 13 "Ruled", each landing in
  `tickets/T42-clock-model.md`, leaves "Not yet ruled" under finding 9, and says under
  finding 2 that what a tick reports "stays with the clock ticket, T42", under finding
  6 that N37's guards "wait on the clock ticket", and under finding 7 and in N34 that
  the order within a tick is "not ruled yet". Its own key: "Answered" marks a ruling
  that is in the specification.

**The Quint model** (`quint/pachinko.qnt`). It has no clock, no lapse and no decay. Its
header lists under "Not yet modelled" the lapse and parking, and "The clock, every
timestamp, the TTLs and decay", each line naming the ticket of the Quint model series
that adds it. Where a rule stamps a time, a comment says so, for example "`shed_at` and
`expires_at` are not written yet: the model has no clock", and some comments quote the
Allium's `ensures` lines with `now` in them. Nineteen mutant patches sit under
`quint/mutants/`. The tree held no `quint/traces/`, no `scripts/quint-traces.py`, no
`just quint-traces` recipe and no replay.

**The handbook and the catalog.** The pages that go stale are listed under step 8.
`docs/reference/testing.md` holds the catalog of 93 scenarios; S066 and S067 pin branch
A, and S085's row ends "and reads no clock".

### The other tickets

Statuses are those in `tickets/` after T42 merged `origin/quint-spec` at `05f891d`.
This ticket depends on T42 alone. None of the tickets below has to land before it and
none waits on it: for each, whichever lands second re-reads the other's merged text and
starts from it. Each bullet says what the other ticket expects of "T42's follow-up",
which is this ticket, what this ticket does if the other has merged first, and what it
leaves the other if this ticket merges first.

- **T39** (`tickets/T39-decide-q2-q6.md`, deferred) rewords the Lease expiry comment and
  `ExpiryRecoversWithinTtl` for `new_pocket_first`, and owns how the shed queues are
  read. This ticket owns the Lease expiry comment. T39 says its rewording starts "from
  whatever T42 has merged". If T39 has merged first, step 2 carries the ruled comment
  and guarantee onto its text and stops if the two cannot both stand.
- **T40** (`tickets/T40-pocket-order-model.md`, done) and **T49**
  (`tickets/T49-pocket-position-when-active.md`, done) have landed. Decision 0023 kept
  the pocket order on `Pocket`, so `entity Queue` is as this ticket expects it, and the
  record's ruled text is cut against the module with T49's change in it. Nothing is
  owed either way.
- **T43** (`tickets/T43-caller-contract.md`, done) decided what the actions answer, the
  lease's id and the refusals. Its record, `docs/decisions/0025-caller-contract.md`,
  says "What a tick reports, and what `now` is, belong to
  `tickets/T42-clock-model.md`". T43 left a dated note for this ticket, taken up under
  "What T43's note asks of this ticket" below. T50, T51 and T52 land its record, one
  after the other.
- **T50** (`tickets/T50-lease-id.md`, todo) lands the lease's id. `Queue` gains
  `last_lease_id`, `PullClaimsFrontPocket` draws its id from the black box
  `new_lease_id(now, queue.last_lease_id)` and records it, `Consuming` gains the
  guarantee `LeaseIdsNeverReused`, and in the Rust a claim reads the clock before it
  asks for its id. Under "Where this ticket meets the others" and in its steps T50
  expects five things of T42's follow-up:
  - *What `now` is.* T50's step 1 stops "if a merged follow-up of T42 changed what
    `now` is, so that `Timestamp` no longer counts milliseconds since the Unix epoch".
    This ticket does not change that: `Timestamp` still counts whole milliseconds since
    the Unix epoch, and the anchored clock answers in them. What it changes is which
    time a rule stamps from, `at` in place of `now`; point (b) below is where that meets
    the id.
  - *An id ahead of `now`.* T50 calls "Stepping an id's timestamp does not advance the
    queue's time" a reading that is not a ruling, and says "If that follow-up has
    merged, this ticket does what it says." This ticket says it under point (c) below.
  - *A claim that fails after reading `now`.* T50 keeps the queue's held time where it
    was and says "Whether a claim that fails on a defect may move the queue's time is
    not ruled, since T42's ruling speaks of a refusal". This ticket's answer is the
    inference of point (c): a claim that fails fires no rule, and only a rule that reads
    the clock writes `queue.latest`.
  - *Ties between leases.* T50 says ids that only rise keep true what
    `docs/explanation/tick-order.md` says of the Rust's tie-break, and that it "rules
    nothing on the tick's order". Step 1's plan says how this ticket reads that.
  - *Decision 0019.* T50's revision of its "Lease ids" paragraph "follows whichever of
    T45 and T42's follow-up merged first". For the clock the form is already set: a
    dated note under the record's title, which this ticket revises. The "Lease ids"
    paragraph is not this ticket's.

  If T50 has merged first: the ruled text is carried onto its `PullClaimsFrontPocket`,
  where `granted_at` and `expires_at` take `at`; its line
  `let lease_id = new_lease_id(now, queue.last_lease_id)` is a `now` beside `at`, and
  step 2 stops on it (point (b)); the claim's read of the clock ahead of its id stays,
  with T50's tests that a failed claim leaves the held time alone; and step 1's plan
  may put resting the tie-break on rising ids to the maintainer. If this ticket merges
  first: T50 finds `at` in the claim rule and its own step 6 stop covers "a timestamp
  that is neither `now` nor the stepped one"; this ticket's hand-back, under "What T50,
  T51 and T52 are owed", gives T50 the maintainer's word on point (c) and says that
  point (b) has not been asked.
- **T51** (`tickets/T51-answers.md`, todo) lands what each action answers: `Published`,
  `Renewed`, `Marked`, `Released` and the batch's `expires_at`. It says "This ticket
  emits `now + config.lease_ttl` as the rules already compute it, leaves `TickReport`
  and its `lapsed` leases as they are, and moves no clock read", and its step 1 notes
  "any follow-up of T42 that has merged, whether it changed a rule this ticket adds an
  `ensures` to". It also has `Queue::release` stop returning the ended `Lease`, so that
  "a lapse reported by `Queue::tick` is the one public source of an ended `Lease`". If
  T51 has merged first: each `now + config.lease_ttl` it emits sits in a rule that now
  takes `at`, and step 2 stops on each; T51's table calls the value "the lease's
  `expires_at`", which the ruled rule computes from `at`. `TickReport` keeps `lapsed`
  as leases in any case. If this ticket merges first: T51 emits what the rules then
  compute, and nothing else is owed.
- **T52** (`tickets/T52-refusals.md`, todo) lands the named refusals and their order,
  with the lease actions by id. It says of the Rust's clock read before a publish is
  refused for an equal rank that it "does not move that read and asserts nothing that
  the read breaks", its tests "Assert nothing about the clock of a Rust publish refused
  for an equal rank", and its Open points say "Whether a refusal may read the clock is
  T42's to state". This ticket moves that read (step 5). What the ruled text states is
  about state: a rejected action is no outcome and leaves `queue.latest` alone. It does
  not say whether an implementation may read its clock on the way to a refusal, since
  the module sees only a reading a rule uses. If T52 has merged first: the ruled text
  is carried onto its triggers, which name the lease by id; this ticket's tests of a
  refusal use T52's names; and this ticket adds the assertion about the Rust's refused
  publish that T52 left out. If this ticket merges first: T52 finds the read already
  moved and has nothing to step around.
- **T53** (`tickets/T53-pockets-as-object-storage.md`, todo) explores and rules
  nothing. It names neither T42, the clock, a tick nor decision 0019. Nothing is owed
  either way.
- **T45** (`tickets/T45-drop-joining.md`, todo) removes the two join rules, which moves
  the rule count, and revises decision 0019 for the join routes. With this ticket and
  T50, three tickets revise that record; whichever lands later re-reads the notes the
  earlier ones added and undoes none. If T45 has merged first, the unknown-publisher
  and unknown-consumer refusals are gone from the list step 4 tests.
- **T46** (`tickets/T46-no-claim-without-records.md`, todo) adds `requires: limit >= 1`
  to `PullClaimsFrontPocket`, a rule the ruled text changes, and
  **T48** (`tickets/T48-bound-rank-to-signed-64-bit.md`, todo) adds the refusal of a
  rank out of range. If either has merged first, step 2 carries the ruled text beside
  its lines, and step 4 tests that the new refusal, and any new outcome whose rule
  reads no clock, leaves the latest time alone.
- **T47** (`tickets/T47-start-rule-and-config-bounds.md`, todo) adds a start rule that
  creates the `Queue`. Its own text says that if the latest time has merged as `Queue`
  state the start rule gives the field its first value, and that if it merges later
  this ticket extends the start rule. No ruling gives `latest` a first value, so if T47
  has merged first, step 2 stops and asks. If this ticket merges first, T47 asks.

**What T43's note asks of this ticket.** The note is in `tickets/T42-clock-model.md`,
under "The other tickets", dated 2026-12-07, and has three points. The answers it quotes
were given without the clock's ruling, and the clock's ruling without them, so where the
two meet nothing below is a ruling unless it says so.

- **(a) The clock read on a refused publish.** Asked which ticket fixes the Rust's call
  of `self.now()` before a publish is refused for an equal rank, the maintainer
  answered "option 1. leave it to t42, but be sure to add a dated note to t42." Option
  1 was to leave the fix to T42's follow-up. It agrees with the answer under T42, "Fix
  it in the follow-up (Recommended)". This ticket has the fix.
- **(b) "The lease id's timestamp is the rule's `now`."** The answer was "Yes: the id's
  timestamp is `now` (Recommended)", and decision 0025's confirmed reading says "the
  timestamp is the claim's `now` and never a second clock read" and "`granted_at` stays
  `now`". Under "Form (a), held" a rule has two times: `now`, the reading, which can be
  behind the latest time, and `at = max(now, queue.latest)`, which it stamps from, so
  `granted_at` is `at`. Which of the two an id's timestamp follows when they differ was
  ruled by nobody. **This ticket does not decide it.** The two readings:
  - *The reading, `now`*, as decision 0025's words have it. The black box stays
    `new_lease_id(now, queue.last_lease_id)`. What it costs: when the reading is behind
    the latest time the id's timestamp is behind `granted_at`, where decision 0025
    foresaw only an id ahead of it; and the claim rule reads a bare `now` beside `at`,
    in an outcome the ruled text says "has one time".
  - *The held time, `at`*, the time the rule stamps everything else from. The id's
    timestamp is then `granted_at` unless the generator steps. What it costs: it departs
    from the word `now` in decision 0025's answer, the black box becomes
    `new_lease_id(at, queue.last_lease_id)`, which changes T50's text, and T50's step 6
    names "a timestamp that is neither `now` nor the stepped one" as a change to what
    its record states.

  The two agree whenever the reading is not behind the latest time. Step 2 has the
  stop. While T50 has not landed this ticket does nothing about it: the Rust's lease id
  is no UUIDv7 until then, and `LeaseIds` is handed no time.
- **(c) Whether a stepped id timestamp advances the queue's time.** The note says that
  it does not "is T43's executor's reading of ruling 1 here, shown to the maintainer on
  a page and not part of the confirmed text; this ticket's follow-up confirms it or
  corrects it." This ticket confirms the reading, on this ground: by "Only rules that
  read now" only a clock reading a rule takes moves the latest time, every write of it
  in the ruled text is `queue.latest = at` with `at = max(now, queue.latest)`, and an
  id's timestamp is no reading of the clock. So a stepped timestamp leaves
  `queue.latest` alone, an id's timestamp can be later than it, and a claim that fails
  after it read the clock leaves it alone too. That is an inference from the ruling and
  the ruled text, not a new ruling. It is shown to the maintainer at checkpoint T55-1,
  who confirms it or corrects it.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The module lands and
  passes `just check-specs` and `just analyse-specs` before a test or a line of code
  moves, and the whole ticket merges as one change.
- **A patch that no longer applies.** A ticket merged after the patch was cut may have
  changed a line the patch touches or the lines around it, and `git apply` then fails;
  T45, T46 and T50 to T52 each change rules the patch changes. The ruled text is the
  lines the patch adds and removes, not the lines around them: step 2 says how to carry
  it onto the merged module and when to stop.
- **A second `now` in a rule that takes `at`.** A ticket merged since may have written a
  line that reads `now` inside a rule the ruled text gives `at`: T50's
  `new_lease_id(now, queue.last_lease_id)` and T51's `now + config.lease_ttl` are two. Such a line merges cleanly and breaks "an outcome
  has one time". Step 2 finds each and asks.
- **The Quint same-change rule** (`AGENTS.md`,
  `docs/decisions/0022-quint-model-of-the-queue.md`). Step 3 carries it.
- **Dropping the hold.** The hold is ruled to stay and is now the specification's. A
  change that replaces `SystemClock` and removes `latest`, or lets an anchored clock
  stand in for it, breaks the ruling.
- **A new kind of effect.** None is added. `docs/decisions/0026-clock-model.md`,
  "Consequences", says why: `pachinko` reads `SystemTime` once and adds `Instant`'s
  elapsed time behind the existing `Clock` trait, libpachinko still performs no effect,
  and no second trait is needed. So this ticket needs no decision record. If the work
  turns out to need a second trait in the library, that is a new kind of effect: stop,
  and the record takes the next free number in `docs/decisions/README.md`.
- **A hold no test can see.** A test that compares snapshots is blind to `latest` until
  the inspection seam shows it, and S085's method passes if a refusal reads the clock
  and throws the reading away. Each test of "leaves the latest time alone" says which of
  the two it shows.
- **A breaking change behind `testing`.** `Snapshot` is a public struct of the `testing`
  feature. A field added to it keeps invariant 3, and `just semver` is quoted.
- **The small denominator.** Every new branch is exercised, so `just coverage` stays at
  or above 90%.
- **The double's suite reads the module.** Once step 2 lands, `just python-double` fails
  on the counts and on `SPEC_WHEN` until step 7. That recipe is outside `just check`,
  so the gate does not show it.
- **Two readers of one sentence.** Every ticket of the Quint model series carries the
  series' shared rules word for word. Step 9 changes one of them.
- **lychee and typos over `tickets/` and `docs/`.** Paths, test names and URLs are code
  spans, never Markdown links, in this ticket's hand-back.

## Goal

`docs/specs/pachinko.allium` holds the ruled text of decision 0026: the latest time as
`Queue` state, held by every rule that reads the clock; the tick on
`surface Timekeeping` with `TickMovesTimeOn`, its drain, its order and its report; the expiry
rules' labelled restatements with `LeaseLapsed` carrying the time. The Rust library, the
service, the Python double and the Quint model, where it models what changed, do what
that text says. No refusal and no rule that reads no clock moves the latest time in
either implementation. The service's clock is anchored monotonic behind the unchanged
`Clock` trait. `double/SPEC-NOTES.md`, the scenario catalog, the handbook, the note in
decision 0019 and the Quint model series' text say what is now true. `just check` is
green.

## Non-goals

- No change to when a lease ends. The lapse intent was ruled "No change": branch A of
  decision 0019, its recovery bound, and scenarios S066 and S067 stand.
- No tie-break among equal `shed_at` or equal `nacked_at` for capacity, in the module or
  in either implementation's contract.
- No real clock in the double.
- No change to the `Clock` trait, no second effect trait, no new dependency and no
  change to a manifest or a lockfile.
- No change to the ticker's cadence, to `--sweep-ms`, or to the clock the ticker sleeps
  on.
- No first value for `Queue.latest` in the module. The start of a deployment is
  `tickets/T47-start-rule-and-config-bounds.md`'s.
- No change to what pull, renew, ack, nack, publish or release answer, to the lease's
  id, or to the names of the refusals (T43 and its follow-ups).
- No listing of the shed queues and no report of decayed entries (T39, deferred).
- No clock in the Quint model. The series' own clock ticket adds it.
- No rewrite of a decision record. Decisions 0019 and 0026 are history and are marked
  with dated notes.
- No edit to a clause the record's ruled text does not change, and no choice among the
  four clauses named under "The specification text".

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | The ruled text of `docs/decisions/0026-clock-model.md`, "The ruled text": every name listed under "The specification text" above |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt` | Each only where that tree holds it: the model wherever it models what this ticket changes, the mutant patches the edit breaks, the regenerated fixtures and their generator, and both replays (step 3) |
| `crates/libpachinko/src/queue.rs`, `src/queue/publish.rs`, `src/queue/pull.rs`, `src/queue/renew.rs`, `src/queue/settle.rs`, `src/queue/expiry.rs`, `src/queue/leases.rs`, `src/queue/shed.rs`, `src/queue/inspect.rs` | shared, own lines | The latest time moved only where a rule reads the clock; no clock read ahead of a refusal; the lapses' tie-break in grant order; the report's order and content documented against the guarantees; the latest time in the `testing` seam; doc comments and doctests |
| `crates/libpachinko/tests/queue/*.rs`, `crates/libpachinko/tests/queue/walk/model.rs` | shared, own lines | The five new invariants by name in `fixture.rs`; scenario tests and obligation tags for the new rule, guarantees and invariants; the walk and its model following the ruled reads and the ruled order |
| `crates/pachinko/src/clock.rs`, and `src/serve.rs`, `src/lib.rs` and `src/http.rs` only where they build or describe the clock | shared, own lines | `SystemClock` anchored: `SystemTime` read once, `Instant`'s elapsed time added, behind `Clock`; its doc comment, doctests and unit tests |
| `double/pachinko_double/*.py` | shared, own lines, if the base holds `double/` | The latest time as state, held by every row whose rule reads the clock; a `TickMovesTimeOn` row on a `Tick` trigger; `LeaseLapsed` carrying the time; `TickReport` narrowed to counts; the five invariants; the lapse and decay orders pinned |
| `double/tests/*.py` | shared, own lines, if the base holds `double/` | The counts and `SPEC_WHEN` in `test_coverage.py`; a tagged test for each new catalog row; tests of the hold, the tick rule, the report and the orders; controls for the five invariants |
| `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/*` | shared, own lines, if the base holds `double/` | What stands in for time, the `tick()` flowchart and `TickReport`; findings 9, 10 and 13 and notes N01, N28, N33, N34, N35 and N37 marked answered and applied; the clauses of findings 2, 6 and 7 that waited on the clock; a diagram and its alt text only where a label is made false |
| `docs/reference/testing.md`, `docs/explanation/tick-order.md`, `docs/explanation/tick-order/*.svg`, `scripts/diagrams.py`, `docs/explanation/architecture.md`, `docs/project/terminology.md`, `docs/project/repository-map.md`, `docs/reference/api.md`, `crates/libpachinko/README.md`, `crates/pachinko/README.md`, `CHANGELOG.md` | shared, own lines | The catalog's rows and counts; every sentence step 8 lists; the tick diagrams redrawn from the script; four rows of terminology; an Unreleased note for each crate |
| `docs/decisions/0019-service-runtime-tokio-and-http.md`, `docs/decisions/0026-clock-model.md`, `docs/decisions/README.md` | shared, own lines | The dated note T42 added to decision 0019, revised to say the code has landed; a dated note in decision 0026 and its line in the index, only where either still says the text or the code has not landed |
| `.scratch/quint-model/README.md`, `.scratch/quint-model/QM09-clock-timestamps-decay.md`, `.scratch/quint-model/QM11-replay-lapses-and-time.md`, `.scratch/quint-model/QM12-double-replay.md` | shared, own lines, if the base holds them | The sentences the rulings overtake, as step 9 lists them. Tracked files of another series, named here because the maintainer's ruling names them. The copy of shared rule 4 in any other `.scratch/quint-model/QM*.md` only with the maintainer's answer at step 1 |
| `tickets/README.md` | shared, own lines | T55's Status cell |
| `tickets/T55-land-clock-model.md` | ticket | `status:` and hand-back notes |

## Steps

Every **Adversarial review** below runs `CONVENTIONS.md` §14 with Codex Sol
(`codex exec -m gpt-6.2-sol`, `model_reasoning_effort` high, a read-only sandbox) in
place of the model §14 prints, as the maintainer instructed on 2026-12-07 for this wave
(`tickets/T42-clock-model.md`, hand-back, "Baseline").

0. **The worktree and the baseline.** The maintainer ruled the base: "One ticket, on
   quint-spec (Recommended)". Create the branch and its worktree from `quint-spec` after T42 has
   merged there, and read `quint-spec` wherever `CONVENTIONS.md` §11 or this ticket's
   Verification says `main`. If `origin/quint-spec` no longer exists, or `main` already
   holds `double/`, `quint/pachinko.qnt` and `docs/decisions/0026-clock-model.md`,
   **stop and ask** which base to use. Run `just initialize` (network, authorised by
   this step; it also installs Allium, Quint, Apalache and the Quint evaluator). Run
   `just check` on the untouched worktree and quote its last line as the baseline.
1. **The re-read and the plan.** Use the `plan-change` skill.
   - Read `docs/decisions/0026-clock-model.md` in full. If it has no heading "The ruled
     text", or its Decision section does not state the rulings quoted above, **stop**:
     T42 has not finished.
   - Re-read everything "What exists today" names, and record each sentence that no
     longer matches; work from what the tree says.
   - For each ticket under "The other tickets", T39, T45, T46, T47, T48, T50, T51, T52
     and T53, say whether it has merged, and what it changed in the rules, the files,
     the counts and decision 0019 as this ticket touches them. Re-read that ticket's own
     words about T42's follow-up, since it may have been revised, and take the branch
     of its bullet that applies. Read `docs/decisions/0025-caller-contract.md` for
     "`now`", "ids only rise", "steps ahead" and the refused publish, and the dated note
     from T43 in `tickets/T42-clock-model.md`.
   - Count the module's rules, guarantees, invariants and the catalog's scenarios at the
     base, and state the counts the ruled text makes of them. Use those numbers
     wherever a step below says "the counts".
   - Read the dated note T42 added to decision 0019, and any note T43's follow-up or T45
     added since.
   - Check the inference of point (c) under "What T43's note asks of this ticket"
     against the ruled text as the record gives it: that every write of `queue.latest`
     is a rule's `at`. If the text gives another ground, say so; the maintainer sees the
     inference at checkpoint T55-1 either way.
   - **Ask the maintainer**, once, two things about the Quint model series, and use the
     answers in steps 3 and 9: which ticket of the series owns `TickMovesTimeOn`, the
     five latest-time invariants and the four `Timekeeping` guarantees, since the series
     gives every rule, invariant and guarantee one owner and these have none; and
     whether this ticket also changes the copies of the series' shared rule 4 outside
     the four files the ruling names. Go on with every step that does not need the
     answers.
   - Write the plan, in the worktree's gitignored scratch, of the design this ticket
     leaves to its executor:
     - How the library keeps the lapses of one tick in grant order at equal
       `expires_at`. The ruling is "Grant order (Recommended)": the order, and not how
       an implementation keeps it. Today the index is keyed by lease id and `LeaseIds`
       promises no order, so the order is the grant order only by the shipped sources'
       habit. While T50 has not landed, the plan keeps the order independent of the
       lease id; `docs/explanation/tick-order.md` says "An id-independent Rust index
       needs a grant sequence or enough metadata to recover it among equal expiries".
       If T50 has landed, read what it guarantees. As drafted, `LeaseIdsNeverReused`
       says "Ids only rise: each lease's id is above the id of the lease granted before
       it", the claim rule checks each new id against the last the queue keeps, and
       decision 0025 says that is "enforced within one run of the service, by the last
       id the queue keeps, and no further". If the merged text makes the order of ids
       the order of grants for every lease one queue can hold at once, the index by
       lease id may already give the ruled order. **Stop and ask** the maintainer
       whether the tie-break rests on it or keeps a grant sequence of its own, with what
       each costs, and take neither before the answer.
     - Where the latest time shows in the `testing` seam, so that the five new
       invariants are checked by name and a snapshot comparison sees the hold.
     - The shape of the anchored `SystemClock`, which stays `Clone`, `Debug`,
       `Send + Sync + 'static` and `#[non_exhaustive]`.
     - How `publish` learns whether a rule that reads the clock answers before it moves
       the latest time.
     - The new catalog rows.

     A design that changes a public item outside the `testing` feature beyond
     `SystemClock`'s fields, or that adds a field to `Lease`, is more than this ticket
     was ruled: **stop and ask**.
2. **The specification.** Use the `spec-change` skill, which hands Allium work to the
   `allium` skill. Apply the patch under "The ruled text" in
   `docs/decisions/0026-clock-model.md` to `docs/specs/pachinko.allium`.
   - If `git apply` takes it, that is the text.
   - If it does not, because a ticket merged since changed the module, carry the ruled
     text onto the merged module by hand: every line the patch adds is added as given,
     every line it removes is removed, and a line another ticket merged stays beside
     them. A merged line that sits beside the ruled lines is not a difference from the
     record. Show each hunk carried this way in the hand-back, with the merged ticket
     named.
   - Then list every line of the module outside a comment that reads `now` anywhere but
     in `max(now, queue.latest)`; Verification has the command. The ruled text leaves
     none. Each one found came from a merged ticket.
   - **Authorisation required.** Stop and ask the maintainer before going on in any of
     these cases, and quote each answer with its date:
     - a line the patch adds cannot land as given, or a line it removes cannot go,
       because a merged change stands in its place;
     - the list above is not empty. Ask of each line whether it takes the rule's `at`.
       For T50's `new_lease_id(now, queue.last_lease_id)` that is point (b) under "What
       T43's note asks of this ticket": put its two readings and what each costs, and
       change T50's line only as the answer says. For an answered `expires_at` of T51,
       say that its ticket calls the value the lease's `expires_at`;
     - a start rule has merged and must now give `latest` a first value;
     - this ticket's executor would word anything otherwise.

     If T50 has not merged, point (b) is not asked here: record under "What T50, T51
     and T52 are owed" that it is unasked.
   - Run `just check-specs`, `just analyse-specs` and `just plan-spec pachinko`. Quote
     the first two with their exit status. From the third, record every obligation id
     that is new or renamed: those of `TickMovesTimeOn`, of the five invariants, of
     `Queue.latest`, of the changed `LeaseLapsed` trigger and of the `Timekeeping`
     surface. The four new guarantees have no checker id and are tagged
     `guarantee.<Name>`.
3. **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   its base or after its closing merge or rebase. The model is derived from
   `docs/specs/pachinko.allium` and never leads it, so it moves in the same change
   wherever it models what this ticket changes (the same-change rule in `AGENTS.md`, and
   `docs/decisions/0022-quint-model-of-the-queue.md`, the record that introduced the
   model).
   - What this ticket touches in the model: `LeaseLapses`, the lease extensions, the two
     decay rules and `ExpiryRecoversWithinTtl`; and, from the rulings, `Queue.latest`,
     `TickMovesTimeOn`, the time `LeaseLapsed` carries, the five latest-time invariants
     and the four `Timekeeping` guarantees.
   - While the model has no clock (no `now` in `quint/pachinko.qnt`), the parts of this
     ticket that only say when something is due, or what time a stamp takes, change
     nothing the model checks. Say so in the hand-back, one line for each name in the
     bullet above: modelled and moved, or covered by a line of the header's "Not yet
     modelled" list, quoted, or given a new line there that names the ticket the
     maintainer's answer at step 1 gave it, as each line of that list names the ticket
     that adds what it lacks. The model series' own clock ticket adds the clock
     afterwards. A comment in the model that quotes a line of the Allium this ticket
     changed is brought to the landed words.
   - Where the model does hold one of them, because the series has moved on since this
     ticket was written, move it with the Allium, transcribed whole.
   - Re-cut each mutant patch under `quint/mutants/` that the edit breaks, keeping its
     mutation and the property it names, and list every re-cut patch in the hand-back.
   - If `quint/traces/` exists, run `just quint-traces` to regenerate it, and keep each
     replay that exists green: the Rust test in `just test` and
     `double/tests/test_replay.py` in `just python-double`. A field or a step the model
     gained is either mapped or added to that replay's own list of what it does not
     compare, beside the ticket that will map it, and a step only with the maintainer's
     answer on which ticket that is.
   - Then run `just check-quint`, and `just verify-quint` if the recipe exists, the
     fixtures first, because both gates fail on a model whose hash the fixtures do not
     record.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T55-1, over the
   specification diff, the Quint diff if there is one, and step 1's plan, before any
   test or code is written. Ask: whether the module differs from the record's ruled text
   in anything but wrapping; whether every rule that reads the clock takes `at` and sets
   `queue.latest`, and no other rule does; whether any of the four clauses was changed or
   a fifth added; whether the plan's grant order can differ from the order of granting
   under any `LeaseIds` source the tree allows; whether the plan keeps the hold in front
   of the anchored clock; whether the plan lets any refusal, or any rule that reads no
   clock, move the latest time; whether the inference of point (c) under "What T43's
   note asks of this ticket" follows from the module as landed; and whether a mutant
   was re-cut into a weaker one.

   With the review's findings in hand, show the maintainer that inference, as an
   inference and not a ruling: a stepped id timestamp, and a claim that fails after it
   read the clock, leave the latest time alone. Quote the maintainer's word on it,
   dated, in the hand-back, under the heading for T50, T51 and T52. Go on meanwhile:
   nothing in this ticket moves the latest time from an id.
4. **Tests red first.** Write these against the unchanged implementation, tag each with
   its `// scenario:` id or its `// obligation:` id, and quote the failing runs. Where a
   test passes at once because the Rust already does what the text says, break the code
   on purpose and show the test fail (`docs/reference/testing.md`, "A test that passed
   when first run is shown to bite").
   - A publish refused for an equal rank leaves the latest time where it was. T42's
     probe is the method: a grant at 100, the refusal at 500, the clock back to 100, and
     a renew that must extend from 100. Red today.
   - A publish answered by `PublishIntoNewPocket`, by `PublishNewKey` or by
     `DeferBehindHeldVersion` leaves the latest time where it was, and one answered by
     `Supersede` or `DropStalePublish` moves it. The first three are red today.
   - Every other refusal of T42's table leaves the latest time alone, shown through the
     inspection seam once it holds the latest time, so that "changes nothing" tests see
     it.
   - A tick with nothing due moves the latest time on (`TickMovesTimeOn`), and a reading
     behind the latest time is held at it by every rule that reads the clock
     (`TimeNeverDecreases`).
   - Two leases with equal `expires_at` lapse in the order they were granted, under a
     lease-id source whose ids do not follow that order; and the shed entries their ends
     create stand lapse by lapse in that order. If the tree no longer allows such a
     source, because ids must rise, say in the hand-back what was read from the code in
     place of the test.
   - The report: the lapsed leases in the order they lapsed and two counts
     (`TickReportsLeasesAndCounts`); the drain at a zero TTL (`TickDrains`), which
     `with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them` in
     `tests/queue/decay.rs` already pins.
   - The five invariants by name in `fixture.rs`, in the walk, and each with a control
     that breaks it.
   - The decays' order, superseded records first and each kind by `expires_at` and then
     creation, is seen by no caller of the Rust, which reports counts. Say in the
     hand-back what was read from the code in place of a test
     (`docs/reference/testing.md`, "What no test can see is said").
5. **The Rust library.** Use the `rust-change` skill, and `review-change` on the result.
   - The latest time moves exactly where a ruled rule sets `queue.latest`: in the
     fourteen rules that take `at`, and on every tick. `Queue::publish` moves it only
     when `Supersede` or `DropStalePublish` answers. No refusal moves it.
   - No refusal moves the latest time. `Queue::now` keeps whatever it reads, so today
     that means no read ahead of a refusal's return: the second `LeaseNotActive` return
     of `release` is removed or moved ahead of the read, whichever the code allows
     without a branch no test reaches. Where T50 has merged, a claim reads the clock
     before it asks for its id; keep that order and T50's tests that a claim which then
     fails leaves the held time alone.
   - The lapses of one tick go earliest `expires_at` first and then in grant order, as
     step 1's plan has it, and each lapse's shed entries are kept before the next
     lapse's.
   - The decays stay superseded records first, then dead letters, each by expiry and
     then arrival. Confirm in the hand-back that arrival is creation order across
     publishes, releases and lapses.
   - `TickReport` keeps its shape. Its doc comment and `Queue::tick`'s cite the
     guarantees and state the tie-break.
   - The `testing` seam shows the latest time; `Snapshot` keeps invariant 3 and a
     passing doctest.
   - The walk and its model follow: a publish is a clock read only where a rule that
     reads the clock answers it, a tick always is, the lapses are asserted in the ruled
     order, and the walk checks every invariant of the module by name.
   - Run `just fmt-check`, `just clippy`, `just test`, `just coverage`, `just doc`,
     `just effects` and `just semver`, and quote `just semver`. Give `just semver` the
     merge base with step 0's base as its baseline, as Verification does: with none it
     compares with `main`, and so reports every ticket of this wave.
6. **The service.** Use the `rust-change` skill; this changes the real implementation of
   an effect, so `AGENTS.md`'s effect block applies and `just effects` runs. `SystemClock`
   reads `SystemTime` once when it is made, keeps that anchor with an `Instant` taken at
   the same moment, and answers `now` as the anchor plus the `Instant`'s elapsed time, in
   milliseconds since the Unix epoch. It still refuses a clock that reads before the
   epoch. It implements the unchanged `Clock` trait; libpachinko gains no clock read and
   no trait. The queue's hold stays in front of it. Its doc comment says what its stamps
   are: calendar-shaped time, as right as the wall clock was at the anchor reading and
   as the monotonic clock has run since, which a later correction of the system clock
   no longer moves. `Timestamp` still counts milliseconds since the Unix epoch. Unit tests cover the anchor, a reading that
   does not go back, and the refusal before the epoch. The ticker and `sweep` do not
   change. Run `just fmt-check`, `just clippy`, `just test`, `just coverage`, `just doc`
   and `just effects`.
7. **The Python double and its notes**, if the base holds `double/`.
   - The state gains the latest time, and every row whose rule takes `at` holds its
     reading at it, stamps from the held time and writes it back. A refusal and a row
     whose rule reads no clock leave it alone. `FakeClock.set` still accepts an earlier
     time; its docstring is brought up to date, because a clock set back no longer
     reaches a rule.
   - A `TickMovesTimeOn` row answers a `Tick` trigger in the rule tables, and `tick()`
     dispatches it on every call. The `LeaseLapsed` event carries the tick's time and
     the expiry rows read it.
   - `TickReport` narrows to counts: `lapsed` stays the leases, in the order they
     lapsed, and `decayed_superseded` and `decayed_dead_letters` become numbers.
   - The lapse tie-break is already the grant order; pin it by test against
     `TickAppliesInOrder`. The decays already take the superseded records first, each
     queue in creation order. `TickAppliesInOrder` has each kind go earliest `expires_at`
     first and then in the order the entries were created, so `due_superseded` and
     `due_dead_letters` state that key themselves. `docs/explanation/tick-order.md` says the two orders agree within a
     queue under a fixed TTL and a time that does not decrease, so no run may show the
     difference; say in the hand-back whether a test could.
   - The five invariants join `invariants.py`, each with its control.
   - `tests/test_coverage.py`: the three counts, the name of the test that states the
     rule count, and `SPEC_WHEN`, which must find the three temporal triggers and
     `Tick()`. Every new catalog row gains a tagged double test.
   - `double/README.md`: what stands in for time, the `tick()` flowchart and what
     `TickReport` holds.
   - `double/SPEC-NOTES.md`, by its own key, "Answered" for a ruling that is in the
     specification: findings 9, 10 and 13's time part, each with the dates 2026-12-07
     and 2026-12-08, decision 0026 and this ticket; the rulings table; notes N01, N28,
     N33, N34, N35 and N37; finding 2's sentence that what a tick reports stays with the
     clock ticket; finding 6's part for N37; finding 7's part for N34; and what "the
     double does" in N28, N33, N34 and N37 where this step changed it. The figures under
     `double/diagrams/` and their alt text change only where a label is made false.
   - Run `just python-double`.
8. **The catalog, the handbook and the decision notes.** Use the `review-docs` skill.
   Each topic has one owning page; change that page.
   - `docs/reference/testing.md`: a catalog row for each new scenario, numbered from the
     next free id, with its owning test; the count in "The 93 scenarios"; "all 35
     invariants", twice; the paragraph "What the specification leaves open is pinned as
     the implementation's choice", which gains the tick's order as an order that is now
     the specification's; and S085's row if its method changed.
   - `docs/explanation/tick-order.md`: "The specification leaves ordering within those
     phases open." stops being true. So do the rows of "The implementations today" this
     ticket changes: the Rust's tie-break by "the numeric `u128` order of `LeaseId`",
     the double's "`TickReport` has three tuples of entities", and how each reads time.
     "Questions for the maintainer" gains the four rulings with their dates, and
     "Evidence for T42" says where each point it lists was ruled. A worked example whose
     run this ticket changes is rerun and restated. The two tick diagrams and their alt
     text are redrawn by editing `scripts/diagrams.py` and running `just diagrams`,
     never by editing an SVG.
   - `docs/explanation/architecture.md`: "the service's implementation reads the system
     time" and "`SystemClock` reads `SystemTime` in milliseconds since the Unix epoch,
     behind the queue's clamp".
   - `docs/project/terminology.md`: rows for Due, Tick, Outcome and Latest time; the
     page says "A ticket that adds a domain word to a specification adds its row here".
   - `docs/project/repository-map.md`: "a checker of all 35 invariants".
   - `docs/reference/api.md`, both crate READMEs and `CHANGELOG.md` (Unreleased, each
     crate): what `tick` returns and in what order, and what `SystemClock` reads.
   - Search `docs/` again for the clock, the hold, the tick's order and the counts, and
     list what else was found and changed.
   - `docs/decisions/0019-service-runtime-tokio-and-http.md`: revise the note dated
     2026-12-08 under the record's title so that it says the code has landed, with this
     ticket's id and the date, and that "Clock" and the last bullet of "What would
     reopen this" are thereby overtaken while "Open question 8, closed with branch A"
     stands, as decision 0026 says under "Where decision 0019 is marked". The record's
     own paragraphs keep their words, and no note another ticket added is undone.
   - `docs/decisions/0026-clock-model.md` and its line in `docs/decisions/README.md`:
     where either still says the ruled text or the code has not landed, add a dated
     note; rewrite nothing.
   - Run `just check-docs`.
9. **The Quint model series' text**, if the base holds `.scratch/quint-model/`. The
   maintainer ruled "T55 rewrites them". These are another series' tracked ticket files,
   and step 3 above cites none of them; this step is a separate obligation. The series'
   own README says a ruling ticket "edits the sentences the ruling changes in the later
   tickets and in this README, and lists them in its hand-back", and "Every ticket
   carries this section word for word" of its shared rules. Re-read each file, find each
   sentence below by its words, and rewrite it to what the landed Allium says. Edit no
   property's design beyond what the ruling fixes, change no `status:`, and leave a
   ticket whose `status:` is `done` alone.

   `.scratch/quint-model/README.md`:

   | Sentence | What the ruling makes of it |
   | --- | --- |
   | "A step that no rule answers changes nothing and leaves `fired` empty; from QM09, `advance` and a `tick` with nothing due move only the clock." (shared rule 4) | A tick with nothing due fires `TickMovesTimeOn`, which moves the latest time. Only `advance` moves the clock with `fired` empty. Change it in this README and in QM09, QM11 and QM12. Every other ticket of the series carries the same sentence: list each that is still `todo`, and change those copies only if the maintainer's answer at step 1 says so |
   | "From QM09 the clock is the one exception, and the property states it by the step `last` names: after `advance`, and after a `tick` that finds nothing due, the clock may differ from `prev` as the action says and everything else is equal" | The exception is `advance` alone. After any tick `fired` is not empty, so `UnansweredStepChangesNothing` has no case for a tick |
   | "`docs/specs/pachinko.allium` decides what the queue does: 32 rules, 35 invariants and 12 surface guarantees." and "Each of the 32 rules, 35 invariants and 12 guarantees is owned by exactly one ticket." with the table's rows "QM09" and "Total" | The counts are the landed module's. The ruled text adds one rule, five invariants and four guarantees that no row owns. Which ticket of the series owns each is the series' design: write the rows from the maintainer's answer at step 1 |
   | "QM09's last blocker has no id yet." and "QM09's `depends_on` is `[QM08, T41, T42]`, where `T42` stands for that ticket." | The blocker is T55, and T42 has already put that id in QM09's `depends_on` and in the index |
   | "T41 ─> T42 ─> (the specification ticket T42 creates) ─> QM09" | That ticket is T55 |
   | "If the ticket that lands the clock in the Rust is not the specification ticket, QM11 waits for it as well." and "QM11 by the ticket that lands the ruled clock in the Rust, where that is another ticket" | T55 lands both, so QM11 reaches it through QM09 and needs no new id |
   | "The specification ticket it creates blocks QM09, and T42 carries the obligation into it." (the T42 row of "The T tickets that touch the model") | Name T55, and say what it touched in the model, from step 3's hand-back |
   | "The clock, the timestamps, the TTLs and decay wait for the tickets T42 creates." (ruling 5) | One ticket, T55 |

   `.scratch/quint-model/QM09-clock-timestamps-decay.md`:

   | Sentence | What the ruling makes of it |
   | --- | --- |
   | "**`T42` in `depends_on` is a placeholder.**" and the paragraph it opens, ending "step 1 stops if the placeholder is still there" | The id is T55. The note goes, and with it the check in the ticket's step 1 |
   | "**The ticket cannot say today how the clock moves.**" and "Two tickets settle that first, and both are `todo`:" | Both are done, the rulings of 2026-12-07 and 2026-12-08 settle it, and T55 landed them |
   | "The model follows the Allium, so the answer depends on T42's open point 1" with the three rows that open "If the Allium keeps the latest time and holds a reading behind it", "If the Allium keeps the latest time and refuses a reading behind it" and "If the Allium only states that `now` never decreases" | Ruled "Form (a), held": the first row. The other two rows no longer apply |
   | "Which steps read is the Allium's to say; T42's ruling 1 says a refusal does not." | The Allium says it: the fourteen rules that take `at`, and `TickMovesTimeOn` |
   | "So a step can change the state with `fired` empty." with "after a `tick` that finds nothing due, the clock may differ from `prev` as the action says" and "After a `tick` that finds nothing due, the clock is what the landed Allium says of T42's open point 3; if it says nothing, that is a ruling with no row, and step 2 stops." | Open point 3 was ruled "Yes" with a rule: an idle tick fires `TickMovesTimeOn`, `fired` holds it, and the property's exception is `advance` alone |
   | "A tick that finds nothing due has no stages, and the state is then that starting state" through "which is the one change `UnansweredStepChangesNothing` lets such a tick make" (`TickIsItsStages`) | Every tick has the `TickMovesTimeOn` outcome, which the Allium calls the only one of a tick with nothing due. `TickIsItsStages` states it, and `fired` after a tick is that rule with what the stages fired |
   | "If it fixes none, `tick` takes the due lapses in any order, chosen at the step" and "The decays need no such choice." | The Allium fixes both orders (`TickAppliesInOrder`). The ticket's own sentence then applies: "`last` records the order of the decay stages as well" |
   | "**If the Allium makes a tick atomic as a whole** (T42's open point 2), a single lapse or decay is no longer an outcome of the specification." | Ruled "Several outcomes": the branch does not apply |
   | "**What `answer` holds after a tick** follows T42's open point 4. If the Allium says nothing a tick reports, `answer` is nothing." | The Allium says it: the leases lapsed, in the order they lapsed, and two counts (`TickReportsLeasesAndCounts`) |
   | "**The Rust's order**, for the record: earliest `expires_at` first, then lease id" | After T55 the Rust's tie-break is the grant order |
   | "the Rust reads its clock in an accepted step and in a publish by a joined publisher, and the walk counts such a publish as a read whatever its outcome" | After T55 the Rust moves its latest time only where a rule that reads the clock answers, and the walk counts so |
   | "It owns the last two rules, nine invariants and the last guarantee.", the Owns table, "Each of the 32 rules has its witness reached under the clock" and "Read every "32" here as that count plus two" | The same ownership question as the README's; write both from the one answer |
   | The four sentences of `ExpiryRecoversWithinTtl` quoted in the table under "`ExpiryRecoversWithinTtl`, as safety fragments", the first opening "A consumer whose pulls, acks, nacks and renewals all stop loses its lease when the lapse is processed" | The guarantee is reworded around the tick. Quote the landed sentences; the fragments are the ticket's to keep or change |

   `.scratch/quint-model/QM11-replay-lapses-and-time.md`:

   | Sentence | What the ruling makes of it |
   | --- | --- |
   | "For `tick`, `fired` is empty exactly when `TickReport::is_empty()`." | `fired` holds `TickMovesTimeOn` after every tick. It holds nothing else exactly when `TickReport::is_empty()` |
   | "**One more blocker, with no id yet: the ticket that lands the ruled clock in the Rust.**" and the paragraph it opens | T55 landed the specification and the Rust together; no id is owed |
   | "**The order of lapses is earliest `expires_at` first, then lease id.**" and "The walk asserts this order" | After T55: then grant order, and the walk asserts that |
   | "*The same reads.* The model's steps that read the clock are exactly the Rust's", which goes on "an accepted step and a publish by a joined publisher" | After T55 the Rust's reads are the Allium's |
   | "There are three cases." under "The order of lapses due at the same `now` is not this ticket's to choose", with "It fixes another order. Then the Rust departs from the Allium." and "It fixes none." | The Allium fixes earliest `expires_at` first and then grant order, and after T55 the Rust follows it. Cases 2 and 3 no longer apply |
   | "QM09 proposes one of three clocks" with the cases "*One `now` that never decreases.*" and "*Two values, and a reading behind the latest time is refused.*" | The held clock landed. Those two cases no longer apply |
   | "`pachinko_zero_ttl` is left out of the replay until T42's ruling says what one tick does there" and "Whether those two agree is what T41 investigates and T42 rules." | Ruled: a tick drains, and one pass of the lapses and then one of the decays is enough. Whether the instance joins the replay is QM11's own design |
   | "The generator's list of rules grows from 25 to all 32", "The fixture holds a witness trace for each of the 32 rules" and "lists 32 rules" | One more rule, `TickMovesTimeOn`; the count is the landed module's |
   | "and where the Allium fixes none (case 3), as the maintainer rules at step 3 among the Open point's options" | The Allium fixes the order |

   `.scratch/quint-model/QM12-double-replay.md`:

   | Sentence | What the ruling makes of it |
   | --- | --- |
   | "`Queue.tick()` returns a `TickReport` whatever the model's `answer` holds after a tick, which may be nothing" | `answer` after a tick is the leases lapsed and two counts |
   | "`decayed_superseded` and `decayed_dead_letters` are compared with the entries that left each shed queue between the two states, entry by entry in the queue's order." | The double's report narrowed to counts; they are compared as numbers |
   | "the double reads its clock raw, once for an outcome" and "keeps no latest instant between steps", with the recommendation that opens "If it still keeps none, recommended:" and the Open point it names, "The double has no latest instant" | After T55 the double holds the latest time, so the ticket's own sentence applies: "the model's `now` is compared with that value after every step" |
   | "The other refuses one: a rule that reads the clock answers only when `clock` is at or after `now`." through "that is a finding for the ticket of `tickets/T42-clock-model.md`'s follow-ups that lands the ruled clock in the double" | No refusing clock was ruled, and T55 is that ticket |
   | "or, where the Allium fixes none, as the maintainer ruled at QM11's step 3" | The Allium fixes the order |
   | "so they are compared in order only where the tick's `lapsed` is" | Ruled "By lapse order (Recommended)": compared in order |

   List in the hand-back every sentence rewritten, by file and by its first words, and
   every further sentence found that a ruling overtakes. A sentence dated to a commit,
   such as "What the Allium says today, at `cf1f3f3`", is history and stays.
10. **Close.** Use the `project-check` skill: `just check`, with `fix-quality` for any
    failing recipe. Run `git fetch origin` (network, authorised by this step) and merge
    the base branch step 0 named. Read step 3's condition again against the merged tree:
    if the merge brought in or changed `quint/pachinko.qnt`, a mutant patch, the
    fixtures or a replay, do step 3 again there before the closing gates. If the merge
    brought in a change to a rule this ticket changed, re-read step 2's stop.

    **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T55-2, over the whole
    diff, both lenses, before the ticket is marked done. Ask: whether the specification,
    the Quint model, the library, the walk, the service, the double, its notes, the
    catalog and the handbook all say the same thing; whether any refusal, or any rule
    that reads no clock, can move the latest time in either implementation, and which
    test would fail if it did; whether the hold still stands in front of the anchored
    clock; whether a tie at equal `expires_at` can lapse out of grant order; whether
    `crates/libpachinko` reads a clock itself; whether every `// obligation:` id is in
    `just plan-spec pachinko`'s output or names a guarantee of the module; whether
    coverage held; whether a sentence in the Quint series' text or the handbook still
    states what a ruling overtook; whether, for each ticket under "The other tickets"
    that had merged, the branch of its bullet was taken as written; and whether
    anything outside Files touched changed.

    Rerun the Verification block at the resulting commit and requote it. Set
    `status: done` here and T55's Status cell in `tickets/README.md`, write the
    hand-back notes, each quoted output headed by its commit and showing its exit
    status, and commit.

    **Authorisation required:** pushing the branch and opening the pull request are
    each asked for separately.

## Acceptance criteria

- The baseline `just check` line is quoted, and step 1's record says which sentences of
  "What exists today" held and which tickets had merged.
- `docs/specs/pachinko.allium` holds the ruled text: every line the record's patch adds
  is in the module as given and every line it removes is gone, or the maintainer's
  answer to step 2's stop is quoted with its date. No line outside a comment reads `now`
  but in `max(now, queue.latest)`, or the answer on each such line is quoted.
  `just check-specs` and `just analyse-specs` report no diagnostics and no findings.
- Wherever `quint/pachinko.qnt` exists on the tree this ticket lands on, the hand-back
  says of each name step 3 lists whether the model holds it, a quoted "Not yet
  modelled" line covers it, or a new line was added; every re-cut mutant is listed; and
  `just check-quint` and, if present, `just verify-quint` pass.
- In the Rust, the latest time moves on an accepted action only where `Supersede`,
  `DropStalePublish` or one of the nine pull, mark, renew and release rules that take
  `at` answers, and on every tick. No refusal of T42's table moves it, the equal-rank
  publish among them, and a test that would fail if it did is named for each.
- Two leases with equal `expires_at` lapse in grant order in both implementations. In
  the Rust the order is independent of the lease id and a test shows it with ids that
  do not follow the order of granting, or the maintainer's answer that the tie-break
  may rest on rising ids is quoted with its date.
- The hand-back's "What T50, T51 and T52 are owed" says, for each of the three, whether
  it had merged, which branch of its bullet under "The other tickets" was taken, and
  what is left for it; it quotes the maintainer's word on point (c), and the answer on
  point (b) or that it was not asked.
- `TickReport` in both implementations is the lapsed leases, in the order they lapsed,
  and two counts, and nothing else.
- `SystemClock` is anchored monotonic behind the unchanged `Clock` trait, the queue's
  hold is unchanged in front of it, and `just effects` passes.
- All of the module's invariants, the five new ones among them, are checked by name in
  `fixture.rs`, in the walk and in the double's checker.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module, and each of `TickMovesTimeOn`, the five invariants
  and the four `Timekeeping` guarantees has a test that names it.
- `just coverage` is at or above 90%, and `just semver` is quoted.
- If the base holds `double/`: `just python-double` passes, and `double/SPEC-NOTES.md`
  marks findings 9, 10 and 13's time part and notes N01, N28, N33, N34, N35 and N37
  answered and applied.
- The catalog has a row for each new scenario, each tagged once in the crate and once in
  the double; S066 and S067 are unchanged.
- No sentence step 8 lists is left as it was, `just check-docs` passes, and the note in
  decision 0019 says the code has landed.
- Every sentence step 9 lists is rewritten in the series' README, QM09, QM11 and QM12,
  or the hand-back says why not, with the maintainer's answers at step 1, on ownership
  and on the other copies of shared rule 4, quoted.
- Both adversarial reviews ran, and every valid finding is fixed or handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
line that must print nothing follows its positive control. Set `base` to the base branch
step 0 named.

```sh
set -o pipefail
base=origin/quint-spec
# the record carries the ruled text (must match, exit 0)
rg -n '^### The ruled text' docs/decisions/0026-clock-model.md; echo "exit $?"
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
just plan-spec pachinko; echo "exit $?"
# positive controls: each name the ruled text adds is in the module
rg -n '^    latest: Timestamp' docs/specs/pachinko.allium; echo "exit $? (must print 1 line)"
rg -n '^surface Timekeeping|^rule TickMovesTimeOn' docs/specs/pachinko.allium; echo "exit $? (must print 2 lines)"
rg -c '@guarantee (TimeNeverDecreases|TickDrains|TickAppliesInOrder|TickReportsLeasesAndCounts)$' docs/specs/pachinko.allium; echo "exit $? (must print 4)"
rg -c '^invariant (GrantedNotAfterLatest|EndedNotAfterLatest|ShedNotAfterLatest|HeldNackNotAfterLatest|DeadLetterNackNotAfterLatest) ' docs/specs/pachinko.allium; echo "exit $? (must print 5)"
rg -c 'when: LeaseLapsed\(lease, at\)' docs/specs/pachinko.allium; echo "exit $? (must print 3)"
rg -c 'let at = max\(now, queue\.latest\)' docs/specs/pachinko.allium; echo "exit $? (must print 15)"
# positive control: the three temporal triggers compare with the held time (must print 3)
rg -c 'expires_at <= max\(now, queue\.latest\)$' docs/specs/pachinko.allium; echo "exit $?"
# then no trigger or guard compares with a bare now (must print nothing, exit 1)
rg -n 'expires_at <= now$' docs/specs/pachinko.allium; echo "exit $?"
# positive control: the module still reads now (must print a count)
rg -c '\bnow\b' docs/specs/pachinko.allium; echo "exit $?"
# then no line outside a comment reads it but in the held form (must print nothing)
rg -n '\bnow\b' docs/specs/pachinko.allium | rg -v '^[0-9]+:\s*--' | rg -v 'max\(now, queue\.latest\)'; echo "exit $? (1 with nothing printed)"
# the service's clock is anchored, and the library reads no clock itself
rg -n 'Instant' crates/pachinko/src/clock.rs; echo "exit $? (must match)"
just effects; echo "exit $?"
# run the Quint gates whenever quint/pachinko.qnt exists on the tree
if [ -f quint/pachinko.qnt ]; then
  just check-quint; echo "exit $?"
  # fail-closed discovery of verify-quint: exit 0, a non-empty list and a positive control
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    echo "verify-quint discovery failed; stop (exit 1)" >&2
  else
    case " $recipes " in
      *" check-quint "*)
        case " $recipes " in
          *" verify-quint "*)
            just verify-quint; echo "exit $?"
            ;;
          *)
            echo "verify-quint: absent from validated recipe list"
            ;;
        esac
        ;;
      *)
        echo "verify-quint discovery positive control failed (check-quint missing); stop (exit 1)" >&2
        ;;
    esac
  fi
fi
# run the Python double's suite whenever double/ exists on the tree
if [ -d double ]; then
  just python-double; echo "exit $?"
fi
just test; echo "exit $?"
just coverage; echo "exit $?"
just semver "$(git merge-base HEAD "${base}")"; echo "exit $?"
just check-docs; echo "exit $?"
# positive controls, then three sentences the rulings overtook are gone (each second line prints nothing)
rg -n '^# Tick order' docs/explanation/tick-order.md; echo "exit $?"
rg -n 'leaves ordering within' docs/explanation/tick-order.md; echo "exit $?"
rg -n '^\*\*Note, ' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
rg -n 'The code has not moved yet' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
if [ -d double ]; then
  rg -n '^SPEC_WHEN = ' double/tests/test_coverage.py; echo "exit $?"
  rg -n '<= now\$\)' double/tests/test_coverage.py; echo "exit $?"
fi
# positive control: the branch changed its own files (must list the module among them)
git diff --name-only "${base}...HEAD"; echo "exit $?"
# then no manifest and no lockfile (must print nothing)
git diff --stat "${base}...HEAD" -- Cargo.toml Cargo.lock crates/libpachinko/Cargo.toml crates/pachinko/Cargo.toml fuzz/Cargo.lock pixi.lock pyproject.toml; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

The count of 15 is the fourteen rules that take `at` and `TickMovesTimeOn`, and the
other counts are the ruled text's own names. If step 2's stop changed the text with the
maintainer's answer, or a ticket merged since added or removed a rule that reads the
clock, the hand-back restates each expected number beside the reason. The same holds
for the line that must find no bare `now`: a line the maintainer's answer leaves
reading `now` is listed beside that answer.

## Hand-back notes

None yet.

### Baseline (step 0)

### The re-read, what had merged, and the plan (step 1)

### The specification, the Quint model and review T55-1 (steps 2 and 3)

### What T50, T51 and T52 are owed

### Red-first tests, the library and the service (steps 4 to 6)

### The double and its notes (step 7)

### The catalog, the handbook and the decision notes (step 8)

### The Quint model series' text (step 9)

### The closing merge, review T55-2 and Verification (step 10)

## Open points

- **Still being revised when this ticket was written:** decision 0026, in T42's
  worktree. Its ruled text and its note in decision 0019 were read there. Step 1
  re-reads both as merged.
- **Read before and after T42's merge of the base.** "What exists today" was first read
  on the base at `e3744d1`. After the merge of `05f891d` the quoted phrases and the
  counts were checked again, and the tickets and decision 0025 were read in the tree;
  the unquoted statements about the double, the Quint model and the handbook were not
  all re-read. Step 1 re-reads them.
- **Open, and no one's ruling: which time a lease id's timestamp takes** when the
  clock's reading is behind the latest time, the reading `now` or the held time `at`.
  Point (b) under "What T43's note asks of this ticket" gives both readings. Step 2
  stops on it if T50 has merged; otherwise it is left to T50, unasked.
- **For the maintainer at review: the four clauses** that go a step past the rulings'
  words, listed under "The specification text". This ticket lands them as the record
  gives them.
- **An inference for the maintainer at T55-1:** that a stepped id timestamp, and a claim
  that fails after it read the clock, leave the latest time alone (point (c)).
- **Not stated by the ruled text:** whether an implementation may read its clock on the
  way to a refusal and discard the reading. T52 and decision 0025 call that T42's to
  state. The text states what happens to `queue.latest` and no more, and this ticket
  adds nothing to it.
- **For the maintainer at step 1:** which ticket of the Quint model series owns
  `TickMovesTimeOn`, the five latest-time invariants and the four `Timekeeping`
  guarantees.
- **For the maintainer at step 1: the other copies of shared rule 4.** T42's hand-back
  and the record name the series' README, QM09, QM11 and QM12 under "T55 rewrites
  them". Shared rule 4 is carried word for word by every ticket of the series, and the
  series' README has a ruling ticket edit the later tickets. Whether this ticket edits
  the copies outside those four files is asked, not assumed.
- **A reading of this ticket's:** step 7 marks, beside the findings and notes named for
  `double/SPEC-NOTES.md`, the clauses of findings 2, 6 and 7 that waited on the clock,
  because the rulings on the tick's order and report answer them and the notes would
  otherwise say "not ruled yet" of a ruled point.
- **Grant order and rising ids.** The ruling is the order. Whether the Rust's index by
  lease id gives it once T50 has landed, or the library keeps a grant sequence of its
  own, is put to the maintainer in step 1's plan. Until T50 lands the order is kept
  independent of the lease id.
- **Left to the executor, reviewed at T55-1:** how the Rust keeps grant order, where the
  latest time shows in the `testing` seam, the shape of `SystemClock`, and how `publish`
  learns which rule answers.
- **Left open by the maintainer:** the tie among equal `shed_at` or equal `nacked_at` in
  the capacity order, and the end of the note on "Leases and two counts".
- **Not ruled:** the first value of `Queue.latest`. It matters only once a start rule
  exists (step 2's stop).
- **Not found:** what draws the figures under `double/diagrams/`. `scripts/diagrams.py`
  names only the decision and tick-order diagrams. Step 7 finds out before it changes
  one.
- **No test can see** the order of the Rust's decays, which reports counts (step 4).
- **Not on the tree this ticket was written on:** `quint/traces/`,
  `scripts/quint-traces.py`, the `just quint-traces` recipe and both replays. Step 3
  names them because the Quint model series adds them.
- **A sentence this ticket did not check:** whether `docs/explanation/tick-order.md`'s
  worked examples under a clock set back still describe the double once it holds the
  latest time. Step 8 reruns them.
