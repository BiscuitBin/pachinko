---
id: T55
title: "Land the clock model: the latest time as Queue state, the tick on a Timekeeping surface, its order and its report, across the specification, library, service, double and handbook (decision 0026, ruled)"
status: done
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
maintainer selected, but for the one on the three time triggers, which names no option;
"(Recommended)" is part of a label and marks the option the asking agent recommended. `docs/decisions/0026-clock-model.md` gives every option that lost and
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

On 2026-12-08, after the review of T42's step 7, two more questions. The hand-back
records them under "2026-12-08, two questions from review T42-2":

| Question | Answer |
| --- | --- |
| How the three time triggers are written: against the held time, `<= max(now, queue.latest)`, as the ruled text has them, or bare, `<= now`, with the hold in the rule's body | "Which option would be considered most correct and would lead to an implementation that is the most correct?  Remember that you own the spec and the implementation." |
| Whether an implementation may read its clock on the way to a refusal, so long as it discards the reading and the latest time does not move | "State only (Recommended)" |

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
- **The time triggers: the ruled shape stands.** The answer names no option. T42's
  hand-back says it "gives a test and leaves the choice to this agent", and records the
  choice: "By that test the ruled trigger stands, and this is the agent's reading of
  the answer, which the maintainer can overrule when the work is reviewed". So
  `LeaseLapses`, `SupersededRecordDecays` and `DeadLetterDecays` land with the trigger
  `<= max(now, queue.latest)`, as the record's patch has them. The ground the hand-back
  gives is that with the trigger against the held time "the rule is right in every
  case", and that with the bare trigger it is wrong whenever a deadline lies between
  the clock's reading and the latest time. What the ruled shape costs, in the
  hand-back's words, "is in the tooling and not in behaviour": the planner no longer
  prints three obligations and gives four others another trigger source. Step 2 names
  the seven and compares the planner's output before and after; step 4 retags the three
  tests. Because the choice is a reading, it stays open to the maintainer at review: it
  is shown at checkpoint T55-1 with the clauses that go past the rulings' own words,
  and a finding against it goes to the maintainer as a question, never into a fix.
- **"State only (Recommended)".** The option was shown with this description, which the
  hand-back quotes: "The contract is that a refusal leaves the latest time alone. An
  implementation may read its clock and discard the reading. Tests assert the latest
  time; the double's count of clock reads stays as the double's own check, not a
  specification obligation." It goes on to say that scenario S085's wording, "reads no
  clock", becomes "leaves the latest time alone", and ends "Fits T50's claim as
  designed." The hand-back adds that the answer "answers the point decision 0025 and
  `tickets/T52-refusals.md` leave to this ticket". So what this ticket owes on a
  refusal is about state: the latest time does not move. It asserts nothing on whether
  the Rust read its clock on the way, and adds no count of reads to the Rust.

### The specification text

The ruled text is a checked draft, not this ticket's to write.
`docs/decisions/0026-clock-model.md` carries it under the heading "The ruled text",
inside "The draft", as a patch against `docs/specs/pachinko.allium`, with the list of
what it adds and changes, the clauses below that go past the rulings' own words and
what Allium 3 could not express.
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
  `NeverRefusedForCapacity` and `HeldRecordsOldestFirst` are untouched. The thirteen rules
  that read no clock gain nothing; among them are `PublishIntoNewPocket`,
  `PublishNewKey`, `DeferBehindHeldVersion` and `PullFindsNoPocket`.

**Clauses of the draft that go a step past the rulings' own words.** Each is one clause
and can be struck without touching the rest. The maintainer sees each at review, and
this ticket lands them as the record gives them and decides none. The record's own list
is under "Clauses that go a step past the rulings' own words"; step 1 re-reads it, and
where it differs from the list here the record's is the one shown.

- *The tick is itself an outcome.* The `Clock` comment says `TickMovesTimeOn` answers
  the `Tick` itself, "which is one outcome more, the only one of a tick with nothing
  due". The ruling's list of a tick's outcomes names only lapses and decays.
- *No tie-break for capacity.* After the order, the `Clock` comment says "It is no
  tie-break for NeverRefusedForCapacity", so that the creation order is not read as the
  tie-break the maintainer left open.
- *The dates.* The `Clock` comment, the two new guarantees `TickAppliesInOrder` and
  `TickReportsLeasesAndCounts`, and the sentence added to the `Lease end` comment each
  say "Decided by the maintainer" with a date, as the module's other rulings do.
- *The report lists the leases in lapse order.* `TickReportsLeasesAndCounts` and the
  `Clock` comment say "the leases it lapsed, in the order it lapsed them". "Leases and
  two counts" does not say that in its own words.
- *The decays' third key.* `TickAppliesInOrder` and the `Clock` comment say that entries
  which share an `expires_at` are removed "in the order they were created". The answer's
  own words are "Category, then expiry"; the third key is the gloss T42's hand-back
  gives that answer, "each by expiry and then arrival".
- *Grants are processed one at a time.* The `Clock` comment says "Grants are processed
  one at a time, so that order is total where granted_at ties." No answer says it. It is
  there because no field holds the grant order.
- *The label on the third guard.* Each expiry rule's `requires: pocket.status = leased`
  carries "Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket." The question
  put to the maintainer was about the two repeated guards.

Three sentences of the ruled text say a little more than holds. They are wording for the
maintainer's eye, shown with the clauses, and this ticket changes none.

- "An outcome has one time: a chained rule takes the at of the rule that emitted its
  trigger, which carries it." Only `LeaseLapsed` and `Freed` carry a time; `PocketTouched`
  and `Handed` carry none, and the rules that answer them read none.
- In `ExpiryRecoversWithinTtl`, a late action "extends the lease instead, and the lease
  then lapses at the first tick at or after the extended expires_at". That holds while
  nothing else is processed before that tick: a release, or another extension, changes
  it.
- "A rule that reads no clock leaves queue.latest alone too." The `Clock` comment has it
  among the things "decided by the maintainer on 2026-11-24". It was ruled on 2026-12-07.

The record says elsewhere of further choices in the ruled text that no ruling made them,
and they are shown with the list: `LeaseLapses` stays under `timeout:` on two surfaces,
`surface Timekeeping` has no `facing` clause, and the shape of the three time triggers,
which stands by T42's reading of the answer of 2026-12-08 (see the last item of the
next list).

**What Allium 3 could not express, and how the text leaves it.** An implementation owes
each of the first four although no rule states it, and a test cites the guarantee by
name. The rules do state the fifth.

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
- A time trigger judged against the held time. The record says every temporal trigger
  Allium's reference shows compares with a bare `now`, and that the reference does not
  say whether a trigger whose other side is `max(now, queue.latest)` is temporal. It
  says the checker and the analyser accept the ruled triggers, and that "The pinned
  planner does not class them as temporal". That was found after the ruling and put to
  the maintainer, and the ruled shape stands (the answer of 2026-12-08 above, as T42
  read it). So the text keeps a rule that is right in every case and pays for it in the
  planner's list: step 2 names what the planner stops printing and reclassifies, and
  compares its output before and after.

### What exists today

Re-read each at step 1. These were true on T42's branch, read first on its base,
`origin/quint-spec` at `e3744d1`; the quoted phrases and the counts were checked again
after T42 merged `origin/quint-spec` at `05f891d`, and those T45 moved after it merged
`a4c07fe`. Line numbers move, so each is cited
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
`requires: lease.expires_at <= now` with no label. It counts 30 rules, 13 guarantees
and 33 invariants, 18 of them at the top level; the ruled text makes those 31, 17 and
38. Step 1 counts again, because other tickets move the same numbers.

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
  pockets, pocket order, leases and both shed queues. It does not
  hold `latest`, so no test that compares snapshots sees the hold move. Only S085
  (`tests/queue/settle.rs`,
  `a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing`) shows where the
  hold stands after a refusal, by setting the clock back and renewing.
- `tests/queue/walk.rs` and `tests/queue/walk/model.rs`: the walk records today's
  behaviour on purpose. The comment on `Walk::now` says the queue reads its clock "in an
  accepted step and in every publish, a refused one included", the `publish` step sets
  `turn.reads = true`, the `tick` step asserts "the
  lapses, in (expires_at, lease id) order", and the model's `tick` sorts the due leases
  by `(expires_at, lease id)`. `tests/queue/invariants.rs` says the walk checks "all 33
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
  `RULE_COUNT = 30`, `INVARIANT_COUNT = 33` and `SCENARIO_COUNT = 95`, requires every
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

Statuses are those in `tickets/` after T42 merged `origin/quint-spec` at `a4c07fe`.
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
    not ruled, since T42's ruling speaks of a refusal". This ticket does not rule it
    either. Its reading, under point (c), is that a claim that fails fires no rule, and
    only a rule that reads the clock writes `queue.latest`; the maintainer's word on it
    is asked at checkpoint T55-1.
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
  T51 and T52 are owed", gives T50 the maintainer's word on point (c), says that
  point (b) has not been asked, and says that T50's line
  `let lease_id = new_lease_id(now, queue.last_lease_id)` would then stand beside `at`
  in a rule that takes it, so T50 asks point (b) before it writes that line.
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
  as leases in any case. If this ticket merges first: the rules then compute
  `at + config.lease_ttl`, and T51's text still writes `now + config.lease_ttl`. With
  the latest time at 100, a reading of 90 and a TTL of 10, that literal is 100 for a
  lease that expires at 110. So this ticket's hand-back, under "What T50, T51 and T52
  are owed", tells T51 three things: that the value it emits is the lease's
  `expires_at`, written `at + config.lease_ttl` in each rule that takes `at`; that its
  own `now + config.lease_ttl` is to be read so; and that a bare `now` there breaks "an
  outcome has one time" and is found by the command in this ticket's Verification that
  lists every `now` outside the held form, which T51 can run.
- **T52** (`tickets/T52-refusals.md`, todo) lands the named refusals and their order,
  with the lease actions by id. It says of the Rust's clock read before a publish is
  refused for an equal rank that it "does not move that read and asserts nothing that
  the read breaks", its tests "Assert nothing about the clock of a Rust publish refused
  for an equal rank", and its Open points say "Whether a refusal may read the clock is
  T42's to state". That point is answered: "State only (Recommended)", on 2026-12-08.
  The contract is about state: a rejected action is no outcome and leaves
  `queue.latest` alone, and an implementation may read its clock on the way to a
  refusal and discard the reading. This ticket makes the Rust's refused publish keep
  the contract (step 5): today that read is kept, and so moves the latest time. If T52
  has merged first: the ruled text is carried onto its triggers, which name the lease
  by id; this ticket's tests of a refusal use T52's names; and this ticket adds the
  assertion T52 left out, that a Rust publish refused for an equal rank leaves the
  latest time alone. If this ticket merges first: T52 finds that a refused publish no
  longer moves the latest time, and has nothing to step around. Either way this
  ticket's hand-back, under "What T50, T51 and T52 are owed", tells T52 and decision
  0025 that the point they leave to T42 is answered, with the answer and the
  description shown for it quoted from T42's hand-back: tests of a refusal assert the
  latest time, and an assertion on the double's count of clock reads, which T52 keeps,
  is the double's own check and not an obligation of the specification.
- **T53** (`tickets/T53-pockets-as-object-storage.md`, todo) explores and rules
  nothing. It names neither T42, the clock, a tick nor decision 0019. Nothing is owed
  either way.
- **T45** (`tickets/T45-drop-joining.md`, done) has merged: decision 0027. It removed
  the two join rules and two invariants, added the guarantee
  `ConsumerIdAcceptedOnFirstUse`, and revised decision 0019 for the join routes. The
  ruled text is cut on the module it left. With this ticket and T50, three tickets revise
  decision 0019; whichever lands later re-reads the notes the earlier ones added and
  undoes none. Four joining refusals that T42's table lists are gone: the
  unknown-publisher and unknown-consumer refusals, and the two already-joined ones. The
  list step 4 tests is the refusal paths that exist on the tree, and the hand-back names
  each row of T42's table that is gone.
- **T46** (`tickets/T46-no-claim-without-records.md`, todo) adds `requires: limit >= 1`
  to `PullClaimsFrontPocket`, a rule the ruled text changes, and
  **T48** (`tickets/T48-bound-rank-to-signed-64-bit.md`, todo) adds the refusal of a
  rank out of range. If either has merged first, step 2 carries the ruled text beside
  its lines, and step 4 tests that the new refusal, and any new outcome whose rule
  reads no clock, leaves the latest time alone. A refusal that is decided before the
  library is called has no library test to give: T48 says `crates/libpachinko` "already
  stores `Rank(i64)`" and tests its refusal in `crates/pachinko/tests/http.rs`. For
  such a refusal the hand-back says where it is decided and that the queue is never
  reached, in place of a test.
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
  corrects it." This ticket's reading agrees with the note's, and it is the
  maintainer who confirms or corrects. There are two parts, on different footing.
  - *A stepped timestamp.* By "Only rules that read now" only a clock reading a rule
    takes moves the latest time, every write of it in the ruled text is
    `queue.latest = at` with `at = max(now, queue.latest)`, and an id's timestamp is no
    reading of the clock. So a stepped timestamp leaves `queue.latest` alone, and an
    id's timestamp can be later than it. That follows from the ruled writes of
    `queue.latest`. It is an inference from the ruling and the ruled text, not a new
    ruling, and decision 0026 calls it so: "That is this record's inference from the
    ruling and not a new ruling."
  - *A claim that fails after it read the clock.* T50 has a claim fail on a defect of
    the id source after its read, and says "Whether a claim that fails on a defect may
    move the queue's time is not ruled, since T42's ruling speaks of a refusal".
    Decision 0025 calls a source that breaks its contract "a defect and never a
    refusal", and decision 0026's rulings speak of refusals. This ticket's reading is
    that such a claim leaves `queue.latest` alone, because a claim that fails fires no
    rule. That is this ticket's reading and no more: it needs the maintainer's word,
    and is not written anywhere as inferred from a ruling. The description shown with
    "State only (Recommended)" ends "Fits T50's claim as designed.", which bears on it:
    a claim may read its clock and then leave the latest time where it was. It speaks
    of a refusal, and a defect is not one, so the word is still asked.

  Both are shown to the maintainer at checkpoint T55-1, each as what it is.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The module lands and
  passes `just check-specs` and `just analyse-specs` before a test or a line of code
  moves, and the whole ticket merges as one change.
- **A patch that no longer applies.** A ticket merged after the patch was cut may have
  changed a line the patch touches or the lines around it, and `git apply` then fails;
  T46 and T50 to T52 each change rules the patch changes. The ruled text is the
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
  and no second trait is needed. So this ticket needs no decision record. A second
  trait for the clock would be decision 0003 applied
  (`docs/decisions/0003-effects-behind-traits.md`: "A second effect that can be passed
  is a second trait beside the first, not a reopening of this decision"), and a new
  kind of effect needs a decision record first (`AGENTS.md`). This ticket needs
  neither, and **stops and asks** if it finds it needs either.
- **A hold no test can see.** A test that compares snapshots is blind to `latest` until
  the inspection seam shows it. S085's method, the clock set back and a renew, does
  show where the latest time stands, and under "State only (Recommended)" that is the
  whole contract: a refusal that reads the clock and discards the reading keeps it.
  Each test of "leaves the latest time alone" asserts the latest time, and none of the
  Rust's asserts whether the clock was read.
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
  clauses and wordings listed under "The specification text" as going past the rulings'
  own words.
- No other shape for the three time triggers. The ruled shape stands by T42's reading
  of the answer of 2026-12-08, and a finding against it goes to the maintainer.
- No change to `surface Timekeeping`'s clauses beyond the ruled text, and no `requires`
  on time added to `LeaseLapses`. The ruled text has neither, and neither was among
  the questions of 2026-12-08.
- No count of clock reads in the Rust: no read counter is added to the library's
  `FakeClock`, and no test of the Rust asserts whether a refusal read the clock
  ("State only (Recommended)").

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | The ruled text of `docs/decisions/0026-clock-model.md`, "The ruled text": every name listed under "The specification text" above |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt` | Each only where that tree holds it: the model wherever it models what this ticket changes, the mutant patches the edit breaks, the regenerated fixtures and their generator, and both replays (step 3) |
| `crates/libpachinko/src/queue.rs`, `crates/libpachinko/src/queue/publish.rs`, `crates/libpachinko/src/queue/pockets.rs`, `crates/libpachinko/src/queue/pull.rs`, `crates/libpachinko/src/queue/renew.rs`, `crates/libpachinko/src/queue/settle.rs`, `crates/libpachinko/src/queue/expiry.rs`, `crates/libpachinko/src/queue/leases.rs`, `crates/libpachinko/src/queue/shed.rs`, `crates/libpachinko/src/queue/inspect.rs` | shared, own lines | The latest time moved only where a rule reads the clock; in `pockets.rs`, which publish rule answered, told to `publish` before a stamp is taken; no refusal moves the latest time, the publish refused for an equal rank among them (the contract is the latest time, "State only (Recommended)": whether the code reads no clock ahead of a refusal or discards the reading is the executor's); the lapses' tie-break in grant order; the report's order and content documented against the guarantees; the latest time in the `testing` seam; doc comments and doctests |
| `crates/libpachinko/tests/queue/*.rs`, `crates/libpachinko/tests/queue/walk/model.rs` | shared, own lines | The five new invariants by name in `fixture.rs`; scenario tests and obligation tags for the new rule, guarantees and invariants; the walk and its model following the ruled reads and the ruled order |
| `crates/pachinko/src/clock.rs`, and `crates/pachinko/src/serve.rs`, `crates/pachinko/src/lib.rs` and `crates/pachinko/src/http.rs` only where they build or describe the clock | shared, own lines | `SystemClock` anchored: `SystemTime` read once, `Instant`'s elapsed time added, behind `Clock`; its doc comment, doctests and unit tests |
| `double/pachinko_double/*.py` | shared, own lines, if the base holds `double/` | The latest time as state, held by every row whose rule reads the clock; a `TickMovesTimeOn` row on a `Tick` trigger; `LeaseLapsed` carrying the time; `TickReport` narrowed to counts; the five invariants; the lapse and decay orders pinned |
| `double/tests/*.py` | shared, own lines, if the base holds `double/` | The counts and `SPEC_WHEN` in `test_coverage.py`; a tagged test for each new catalog row; tests of the hold, the first value, the tick's one held time, the tick rule, the report and the orders; controls for the five invariants |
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
     wherever a step below says "the counts". Count the lines the record's patch adds
     and removes as well; Verification has the command.
   - Save what the planner prints for the module as the base has it, before step 2
     changes a line of it: run `just plan-spec pachinko` with its standard output sent
     to a file in the worktree's gitignored scratch, and quote the exit status. The
     recipe prints one JSON document whose `obligations` each carry an `id`, and an
     obligation of a rule carries a `trigger_source` under `dependencies` as well.
     Record how many obligations it holds. Step 2 and Verification compare against
     this file, and it cannot be made again once the module has moved, short of
     checking the base out.
   - Re-read the record's list "Clauses that go a step past the rulings' own words",
     the three wordings after it and the choices it says are made elsewhere, against the
     list under "The specification text" above. The record's list is the one the
     maintainer is shown.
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
       `Send + Sync + 'static` and `#[non_exhaustive]`. Today it also derives `Copy`,
       `PartialEq` and `Eq`. It keeps those three as well, or the hand-back says which
       went and why: `just semver` checks `libpachinko` and does not look at
       `pachinko`, so nothing else reports a derive that was dropped.
     - How `publish` learns whether a rule that reads the clock answers before it moves
       the latest time. The rule is chosen in
       `crates/libpachinko/src/queue/pockets.rs`, in `raise`, and the public outcome
       does not say which: `PublishOutcome::Superseded` is returned both where
       `Supersede` answers, which reads the clock, and where `DeferBehindHeldVersion`
       does, which does not; and the shed record `raise` returns beside it is an
       `Option` in the `Supersede` branch too, so whether something was shed does not
       say it either. The plan names the signal `raise` gives `publish`, and does not
       infer it from the public outcome.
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
   - Run `just check-specs` and `just analyse-specs`, and quote both with their exit
     status. A pass of the two says nothing of the next bullet: neither gate shows how
     the planner classes a rule.
   - Run `just plan-spec pachinko`, save what it prints beside the file step 1 saved,
     and compare the two in both directions; Verification has the commands. Record
     three lists in the hand-back: every obligation id the base's plan holds and the
     landed module's does not; every id the landed module's holds and the base's does
     not; and every id both hold whose `trigger_source` differs.
   - Seven lines of that comparison are expected. They are what the ruled shape of the
     three time triggers costs, and the answer of 2026-12-08 on the triggers, as T42's
     hand-back reads it, covers them. `docs/decisions/0026-clock-model.md` names each
     under "The ruled text", in the item "A time trigger judged against the held
     time". Three ids are no longer printed:
     `temporal.LeaseLapses`, `temporal.SupersededRecordDecays` and
     `temporal.DeadLetterDecays`. Four have the `trigger_source` `external` where they
     had `temporal`: `rule-success.LeaseLapses`, `rule-failure.LeaseLapses.1`,
     `rule-success.SupersededRecordDecays` and `rule-success.DeadLetterDecays`. Find
     each of the seven in the comparison, read the record as merged for the same
     seven, and quote the answer and T42's reading of it beside them in the hand-back.
   - **Stop and ask** the maintainer if the first list or the third holds any other
     id. A removal or a reclassification beyond those seven is covered by no answer,
     unless a maintainer's answer that names it is recorded with its date in that
     record or in the hand-back of `tickets/T42-clock-model.md`. Stop as well if one of
     the seven does not show as described: the module or the planner is then not what
     the answer was given on.
   - The record expects eight ids added and names them under "The checks": the five
     `invariant.<Name>` ids of the new invariants, `rule-success.TickMovesTimeOn`,
     `surface-actor.Timekeeping` and `surface-provides.Timekeeping`. Stop and ask if one
     of the eight is missing. Say of any other id on the second list where it came from.
     Of the ids on that list, name the test that will carry each, or say in the
     hand-back why no test can. An obligation with nothing behind it to test is named
     there with its reason, and is never tagged onto a test that does not prove it. The four new guarantees have no checker id
     and are tagged `guarantee.<Name>`.
   - Three tests cite the ids the plan no longer prints: `temporal.LeaseLapses` in
     `crates/libpachinko/tests/queue/expiry.rs`, and `temporal.SupersededRecordDecays`
     and `temporal.DeadLetterDecays` in `crates/libpachinko/tests/queue/decay.rs`. Step
     4 retags them. No gate asserts on a tag: `docs/reference/testing.md` calls the
     planner's list "a suggestion for a ticket's test list, not a gate". So only this
     comparison, run again in Verification, shows a tag left behind. It reads an id and
     its `trigger_source` and no more. `entity-fields.Queue` keeps both and gains
     `latest`, so S011 in `crates/libpachinko/tests/queue/publish.rs`, which carries
     that tag, gains an assertion on the field. An id that a merged ticket renumbered,
     as T46 says its new `requires` does, does not show here either: read the tags of
     such a rule against its clauses.

   If either stop of this step is reached, run the adversarial review of checkpoint
   T55-1 first (`CONVENTIONS.md` §14 runs one before each "Authorisation required"
   stop), over the specification diff as far as it stands and over the questions as
   they will be put to the maintainer. It runs again, whole, at the end of step 3.
3. **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   its base or after its closing merge or rebase. The model is derived from
   `docs/specs/pachinko.allium` and never leads it, so it moves in the same change
   wherever it models what this ticket changes (the same-change rule in `AGENTS.md`, and
   `docs/decisions/0022-quint-model-of-the-queue.md`, the record that introduced the
   model).
   - What this ticket touches in the model: `LeaseLapses`, the lease extensions, the two
     decay rules and `ExpiryRecoversWithinTtl`; and, from the rulings, `Queue.latest`,
     `TickMovesTimeOn`, the time `LeaseLapsed` carries, the five latest-time invariants
     and the four `Timekeeping` guarantees; and the `ensures: queue.latest = at` that
     each rule the model already holds gains. When this ticket was written the model's
     `Rule` type named five of the fourteen rules that gain it: `Supersede`,
     `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and
     `ReleaseRequeuesPocket`. Read the type again and give each rule it names its own
     line.
   - While the model has no clock (no `now` outside a comment in
     `quint/pachinko.qnt`), the parts of this ticket that only say when something is
     due, or what time a stamp takes, change nothing the model checks. Say so in the
     hand-back, one line for each name in the bullet above: modelled and moved, or
     covered by a line of the header's "Not yet modelled" list, quoted, or given a new
     line there that names the ticket the maintainer's answer at step 1 gave it, as
     each line of that list names the ticket that adds what it lacks. The model
     series' own clock ticket adds the clock afterwards. A comment in the model that
     quotes a line of the Allium this ticket changed is brought to the landed words.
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
   `queue.latest`, and no other rule does; whether any clause or wording the record
   lists as going past the rulings' own words was changed, or one added that the record
   does not list; whether the comparison of the planner's obligations shows an id
   removed or reclassified that the hand-back does not account for; whether the plan's
   grant order can differ from the order of granting under any `LeaseIds` source the
   tree allows; whether the plan keeps the hold in front of the anchored clock;
   whether the plan lets any refusal, or any rule that reads no clock, move the latest
   time; whether the inference of point (c) under "What T43's note asks of this
   ticket" follows from the module as landed; and whether a mutant was re-cut into a
   weaker one.

   With the review's findings in hand, show the maintainer the two parts of point (c),
   each as what it is: the inference that a stepped id timestamp leaves the latest time
   alone, and this ticket's reading, which no ruling covers, that a claim which fails
   after it read the clock leaves it alone too. Show with them the record's list of
   clauses and wordings that go past the rulings' own words, and T42's reading of the
   answer of 2026-12-08 that the ruled trigger stands, with the seven lines of the
   planner's comparison it costs. Quote the maintainer's word on each part of point
   (c), dated, in the hand-back, under the heading for T50, T51 and T52, and any word
   on the rest beside what it is about.
   Go on meanwhile: nothing in this ticket moves the latest time from an id, and while
   T50 has not landed no claim can fail after its read. If the maintainer corrects
   either part, **stop**: a correction gives `queue.latest` a writer that reads no
   clock, or lets a failed claim move it, which the ruled text does not have, so step 2
   is taken up again with that answer, and with it the tests of step 4 and the code of
   step 5 that hold a claim's or an id's effect on the latest time, where T50 has
   merged.
4. **Tests red first.** Write these against an implementation whose behaviour is
   unchanged, tag each with its `// scenario:` id or its `// obligation:` id, and quote
   the failing runs. One change comes ahead of them, because a test cannot name a field
   that does not exist: the `testing` seam's field for the latest time is added first,
   as a change of no behaviour, in a commit of its own or shown apart in the hand-back.
   The tests that read it are written after it. Four tests compare whole snapshots
   across a step that rightly moves the latest time: S058, S059 and S065 across a tick
   with nothing due, and S084 across a repeated mark. If the field sits in `Snapshot`,
   each then expects the new latest time and everything else equal, changed with the
   field. They were found by reading. The double's tests of the same four ids, and the
   test after its S084, meet the same at step 7. An equal-rank test or the walk that turns red
   with the field stays red until step 5. Where a test passes at once because
   the Rust already does what the text says, break the code on purpose and show the
   test fail (`docs/reference/testing.md`, "A test that passed when first run is shown
   to bite").
   - A publish refused for an equal rank leaves the latest time where it was. T42's
     probe is the method: a grant at 100, the refusal at 500, the clock back to 100, and
     a renew that must extend from 100. Red today.
   - A publish answered by `PublishIntoNewPocket`, by `PublishNewKey` or by
     `DeferBehindHeldVersion` leaves the latest time where it was, and one answered by
     `Supersede` or `DropStalePublish` moves it. The first three are red today.
   - Every other refusal of T42's table that exists on the tree leaves the latest time
     alone, shown through the inspection seam's field for it, so that "changes nothing"
     tests see it. A row of the table that a merged ticket removed, or a refusal a
     merged ticket decides before the library is called, is named in the hand-back
     with what stands in its place ("The other tickets", T45, T46 and T48).
   - What a test of a refusal asserts is the latest time ("State only (Recommended)"):
     read through the seam's field, or, where the seam cannot be used, by T42's method
     of a clock set back and a renew. No test of the Rust asserts that a refusal read
     no clock, and no read counter is added to the library's `FakeClock` for it. S085,
     `a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing`, keeps its
     method and gains the assertion on the seam's field.
   - Retag the three tests that cite the ids the planner no longer prints (step 2).
     What each test shows of its deadline stays, S059's snapshot comparison changing
     only as said above, and the hand-back shows the three still passing.
     - S059, `a_lease_lapses_exactly_at_expires_at` in
       `crates/libpachinko/tests/queue/expiry.rs`: `// obligation: temporal.LeaseLapses`
       becomes `// obligation: rule-success.LeaseLapses`. The planner prints that id
       for the ruled text, and the test shows it: a tick before the deadline lapses
       nothing, and at the deadline the rule answers and the lease is expired with its
       `ended_at` there.
     - S073, `superseded_entries_decay_at_shed_at_plus_superseded_ttl` in
       `crates/libpachinko/tests/queue/decay.rs`: the line
       `// obligation: temporal.SupersededRecordDecays` goes. The test already carries
       `rule-success.SupersededRecordDecays`, which is what it shows: nothing decays a
       tick before the deadline, the entry decays at it, and "a decay fires once".
     - S074, `dead_letters_decay_at_the_lease_end_plus_dead_letter_ttl` in the same
       file: the line `// obligation: temporal.DeadLetterDecays` goes. The test already
       carries `rule-success.DeadLetterDecays`, and shows the same three things.

     What the three dropped ids stood for, a trigger that fires at its deadline, not
     before it and once, is no longer an obligation the planner prints. The assertions
     that show it stay, under the rule's success id, and the hand-back says so. For a
     lease the "once" is S065's, `a_lapse_fires_once_per_lease`, and not S059's. If the
     comparison at step 2 showed another id for one of these rules, name it here in
     place of a guess.
   - A tick with nothing due moves the latest time on (`TickMovesTimeOn`), and a reading
     behind the latest time is held at it by every rule that reads the clock
     (`TimeNeverDecreases`).
   - A tick has one time, the greater of its reading and the latest time, and judges
     what is due at that time, not at its reading (`guarantee.TickDrains`). The bullet
     above does not show it: a lease already due at the raw reading lapses whichever
     time the tick selects with. The deadline must lie strictly after the tick's
     reading and at or before the latest time. One fixture that does it: a `lease_ttl`
     of 95; consumer c1 claims pocket a at a reading of 0, so its lease is due at 95;
     consumer c2 claims pocket b at a reading of 100, which moves the latest time to
     100 and touches no field of c1's lease, and c2's lease is due at 195; the clock is
     set back to 90; one tick. Expected: c1's lease lapses with `ended_at` 100, c2's
     does not, and the report lists c1's lease alone. Run it again with zero
     `superseded_ttl` and `dead_letter_ttl` and with c1's lease holding what
     `with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them` in
     `crates/libpachinko/tests/queue/decay.rs` gives its lease to shed: the entries
     that lapse makes decay in the same tick. The same shape covers the two decays: a
     superseded record and a dead letter each due at 95 (shed at a reading of 0 under a
     TTL of 95), the latest time moved to 100 by another consumer's claim, the clock
     set back to 90, one tick, and both are gone. In the Rust these pass at once,
     because `tick_counting` already hands its one held time to the lapses and the
     decays, so break the code on purpose and show each bite. Step 7 writes the same
     tests for the double, where they are red until `tick()` selects with the held
     time.
   - Two leases with equal `expires_at` lapse in the order they were granted, under a
     lease-id source whose ids do not follow that order; and the shed entries their ends
     create stand lapse by lapse in that order. If the tree no longer allows such a
     source, because ids must rise, keep a test in which the order of granting differs
     from the order of the last renewals, as in "Two equal deadlines after renewal" in
     `docs/explanation/tick-order.md`, where "the active leases were granted B then A,
     last renewed A then B, and both expire at 20". Say in the hand-back that the test
     then tells grant order from renewal order and from pocket position, that it can
     no longer tell grant order from the order of the ids, and what was read from the
     code for that.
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
   - No refusal moves the latest time. That is the whole contract ("State only
     (Recommended)"): the code may read its clock on the way to a refusal as long as
     the reading is discarded. `Queue::now` keeps whatever it reads, so a path that
     calls it and then refuses breaks the contract as the code stands. Either the call
     comes after the last refusal of the path, or the path takes a reading it does not
     keep until the outcome is accepted; the choice is the executor's and the plan says
     which. The second `LeaseNotActive` return of `release` comes after such a call: it
     is removed or moved ahead of it, whichever the code allows without a branch no
     test reaches. Where T50 has merged, a claim reads the clock before it asks for its
     id; keep that order and T50's tests that a claim which then fails leaves the held
     time alone.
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
   - The walk and its model follow: the walk expects the latest time to move on a
     publish only where a rule that reads the clock answers it, and on every tick; the
     lapses are asserted in the ruled order; and the walk checks every invariant of the
     module by name. What the walk tracks is where the latest time stands, not whether
     the queue called its clock.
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
   no longer moves. It also says what that costs across a suspend, in the words of
   decision 0026's Consequences: "where the monotonic clock does not count a suspend a
   lease lasts its awake time and the stamps fall behind true time by the time
   suspended". A lease's deadline is counted on this clock, so the recovery bound of
   branch A (decision 0019: "`lease_ttl`, plus up to one sweep interval", and the
   rest of that sentence) is counted on the service's clock and not on true time, and
   the doc comment says that too. `Timestamp` still counts milliseconds since the Unix
   epoch.

   The reading is a pure function of the anchor and an elapsed duration, kept apart
   from the two reads so that it is unit-tested with a given elapsed time and the test
   does not depend on a clock moving: an anchor of 1000 ms and 250 ms elapsed read
   1250. Unit tests cover that function, the anchor, a reading that does not go back,
   and the refusal before the epoch. After the change `SystemTime::now()` is called in
   one place outside the test module, where the clock is made, and `now` calls it no
   more; Verification has the two searches. They look for words, and
   `SystemTime::elapsed` or an alias passes both, so the hand-back quotes the body of
   `now` as landed. The ticker and `sweep` do not change. Run
   `just fmt-check`, `just clippy`, `just test`, `just coverage`, `just doc` and
   `just effects`.
7. **The Python double and its notes**, if the base holds `double/`.
   - The state gains the latest time, and every row whose rule takes `at` holds its
     reading at it, stamps from the held time and writes it back. A refusal and a row
     whose rule reads no clock leave it alone. `FakeClock.set` still accepts an earlier
     time; its docstring is brought up to date, because a clock set back no longer
     reaches a rule.
   - The double's latest time needs a first value on the day it lands, whatever the
     module says of a start. No ruling is needed for it: the module's first value
     stays T47's, and the ruled `Queue` comment says a "first value at or before every
     reading holds nothing back". The double's starts where it holds nothing back that
     the Rust would not; the Rust's starts at `Timestamp::default()`. The constructor
     reads no clock. The hand-back names the value chosen and why. A test shows a
     fresh queue stamping its first grant with the first reading, and
     `FakeClock.reads` at 0 after construction; the count is the double's own check.
   - `tick()` reads the clock once, takes the greater of that reading and the latest
     time, and passes that one value to `due_lapses`, `due_superseded` and
     `due_dead_letters` and to every row of the tick. No selector sees the raw
     reading. Today all three are handed the raw reading, and a row that holds its own
     reading does not mend that: which leases and entries are offered to a row is
     `tick()`'s choice. The tests are step 4's, with its fixture: the lease due at 95
     under a latest time of 100 and a reading of 90, and the two decays in the same
     shape, each tagged `guarantee.TickDrains`. In each, `FakeClock.reads` rises by
     exactly one across the tick, which is again the double's own check: the guarantee
     is one time for the tick, and what the test owes it is the lapse and the decays.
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
     double does" in N28, N33, N34 and N37 where this step changed it. N28, "a refused
     action reads no clock (S085)", is answered "State only (Recommended)" on
     2026-12-08: the contract is that a refusal leaves the latest time alone, and an
     implementation may read its clock and discard the reading. The note says so, and
     labels the double's count of clock reads, `FakeClock`'s, as the double's own
     check and not an obligation of the specification. The double's tests of a refusal
     keep that count and gain an assertion on the latest time. The figures under
     `double/diagrams/` and their alt text change only where a label is made false.
     Find what draws them before changing one. When this ticket was written nothing in
     the tree did: `scripts/diagrams.py` names none of them, and only
     `double/SPEC-NOTES.md` refers to them. If that still holds, edit the SVG's text and
     its alt text by hand and say so in the hand-back; if a generator is found, change
     the figure there.
   - Run `just python-double`.
8. **The catalog, the handbook and the decision notes.** Use the `review-docs` skill.
   Each topic has one owning page; change that page.
   - `docs/reference/testing.md`: a catalog row for each new scenario, numbered from the
     next free id, with its owning test; the count in "The 93 scenarios"; "all 35
     invariants", twice; the paragraph "What the specification leaves open is pinned as
     the implementation's choice", which gains the tick's order as an order that is now
     the specification's; and S085's row, whose "reads no clock" becomes "leaves the
     latest time alone" ("State only (Recommended)").
   - `docs/explanation/tick-order.md`: "The specification leaves ordering within those
     phases open." stops being true. So do the rows of "The implementations today" this
     ticket changes: the Rust's tie-break by "the numeric `u128` order of `LeaseId`",
     the double's "`TickReport` has three tuples of entities", and how each reads time.
     "Questions for the maintainer" gains the four rulings with their dates, and
     "Evidence for T42" says where each point it lists was ruled. A worked example whose
     run this ticket changes is rerun and restated, and its figure with it. Every
     figure under `docs/explanation/tick-order/` whose label or alt text the change
     makes false, the worked examples' among them, is redrawn by editing
     `scripts/diagrams.py` and running `just diagrams`, never by editing an SVG, and
     its alt text in the page is brought to it. `scripts/diagrams.py` draws nine
     figures there. Check all nine, not the two tick diagrams alone: the alt texts of
     `tied-expiries.svg`, `paired-shed.svg`, `backward-clock.svg` and
     `partial-tick.svg` each state a tie-break by id, a report of entities or a raw
     reading that this ticket changes. The hand-back lists each figure redrawn and each
     left as it was.
   - `docs/explanation/architecture.md`: "the service's implementation reads the system
     time" and "`SystemClock` reads `SystemTime` in milliseconds since the Unix epoch,
     behind the queue's clamp".
   - `docs/project/terminology.md`: rows for Due, Tick, Outcome and Latest time; the
     page says "A ticket that adds a domain word to a specification adds its row here".
   - `docs/project/repository-map.md`: "a checker of all 33 invariants".
   - `docs/reference/api.md`, both crate READMEs and `CHANGELOG.md` (Unreleased, each
     crate): what `tick` returns and in what order, and what `SystemClock` reads.
   - Search `docs/` again for the clock, the hold, the tick's order and the counts, and
     list what else was found and changed.
   - `docs/decisions/0019-service-runtime-tokio-and-http.md`: revise the note dated
     2026-12-08 under the record's title so that it says the code has landed, with this
     ticket's id and the date, and that "Clock" and the bullet of "What would reopen
     this" that opens "A machine that sleeps, or a wall clock that steps" are thereby
     overtaken while "Open question 8, closed with branch A" stands, as decision 0026
     says under "Where decision 0019 is marked". The note keeps its opening, the bold
     label `Note, 2026-12-08.` followed by the link text `[Decision 0026]`, which
     Verification searches for, since other tickets add dated notes to the same
     record. It states the suspend cost in the words of decision 0026's Consequences
     quoted at step 6, and that branch A's recovery bound is counted on the service's
     clock. The record's own paragraphs keep their words, and no note another ticket
     added is undone.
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
   | "A step that no rule answers changes nothing and leaves `fired` empty; from QM09, `advance` and a `tick` with nothing due move only the clock." (shared rule 4) | A tick with nothing due fires `TickMovesTimeOn`, which moves the latest time. Only `advance` moves the clock with `fired` empty. Change it in this README and in QM09, QM11 and QM12. Every other ticket of the series carries the same sentence: list each that is still `todo`, and change those copies only if the maintainer's answer at step 1 says so. If the answer is no, the hand-back names each ticket whose copy now differs from the README's |
   | "From QM09 the clock is the one exception, and the property states it by the step `last` names: after `advance`, and after a `tick` that finds nothing due, the clock may differ from `prev` as the action says and everything else is equal" | The exception is `advance` alone. After any tick `fired` is not empty, so `UnansweredStepChangesNothing` has no case for a tick |
   | "`docs/specs/pachinko.allium` decides what the queue does: 32 rules, 35 invariants and 12 surface guarantees." and "Each of the 32 rules, 35 invariants and 12 guarantees is owned by exactly one ticket." with the table's rows "QM09" and "Total" | The counts are the landed module's. The ruled text adds one rule, five invariants and four guarantees that no row owns. Which ticket of the series owns each is the series' design: write the rows from the maintainer's answer at step 1 |
   | "QM09's last blocker has no id yet." and "QM09's `depends_on` is `[QM08, T41, T42]`, where `T42` stands for that ticket." | The blocker is T55, and T42 has already put that id in QM09's `depends_on` and in the index |
   | "T41 ─> T42 ─> (the specification ticket T42 creates) ─> QM09" | That ticket is T55 |
   | "If the ticket that lands the clock in the Rust is not the specification ticket, QM11 waits for it as well." and "QM11 by the ticket that lands the ruled clock in the Rust, where that is another ticket" | T55 lands both, so QM11 reaches it through QM09 and needs no new id |
   | "The specification ticket it creates blocks QM09, and T42 carries the obligation into it." and the rest of that cell, from "While the model has no clock, that ticket changes nothing in the model" to "a change to a lapse rule the model already has moves the model in the same change" (the T42 row of "The T tickets that touch the model") | Name T55. It has landed, so the cell says what happened and no longer what would: what T55 touched in the model and what a "Not yet modelled" line covers, from step 3's hand-back |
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
   | "**The specification ticket's id.**" under Open points, ending "Until then the ticket is blocked." | The id is T55, and T42 put it in the frontmatter and in the index. The point is closed |
   | "**A step that moves the clock and fires no rule.**" under Open points, with "and so may a tick with nothing due" and "What stays open is what a tick that finds nothing due does to the clock (T42's open point 3)" | Ruled "Yes", with a rule: a tick with nothing due fires `TickMovesTimeOn`. Only `advance` changes the state with `fired` empty, and nothing of the point stays open |
   | "**The Rust and a refused publish.**" under Open points, ending "the ticket that lands the clock in the Rust settles it." | T55 is that ticket and settled it: a publish refused for an equal rank no longer moves the Rust's latest time |

   `.scratch/quint-model/QM11-replay-lapses-and-time.md`:

   | Sentence | What the ruling makes of it |
   | --- | --- |
   | "For `tick`, `fired` is empty exactly when `TickReport::is_empty()`." | `fired` holds `TickMovesTimeOn` after every tick. It holds nothing else exactly when `TickReport::is_empty()` |
   | "**One more blocker, with no id yet: the ticket that lands the ruled clock in the Rust.**" and the paragraph it opens | T55 landed the specification and the Rust together; no id is owed |
   | "**The order of lapses is earliest `expires_at` first, then lease id.**" and "The walk asserts this order" | After T55: then grant order, and the walk asserts that |
   | "*The same reads.* The model's steps that read the clock are exactly the Rust's", which goes on "an accepted step and a publish by a joined publisher" | After T55 the Rust moves its latest time exactly where a rule of the Allium reads the clock. A reading the Rust takes on the way to a refusal and discards is not one the Allium sees ("State only (Recommended)"), so the comparison is of the latest time and not of calls to the clock |
   | "There are three cases." under "The order of lapses due at the same `now` is not this ticket's to choose", with "It fixes another order. Then the Rust departs from the Allium." and "It fixes none." | The Allium fixes earliest `expires_at` first and then grant order, and after T55 the Rust follows it. Cases 2 and 3 no longer apply |
   | "QM09 proposes one of three clocks" with the cases "*One `now` that never decreases.*" and "*Two values, and a reading behind the latest time is refused.*" | The held clock landed. Those two cases no longer apply |
   | "`pachinko_zero_ttl` is left out of the replay until T42's ruling says what one tick does there" and "Whether those two agree is what T41 investigates and T42 rules." | Ruled: a tick drains, and one pass of the lapses and then one of the decays is enough. Whether the instance joins the replay is QM11's own design |
   | "The generator's list of rules grows from 25 to all 32", "The fixture holds a witness trace for each of the 32 rules" and "lists 32 rules" | One more rule, `TickMovesTimeOn`; the count is the landed module's |
   | "and where the Allium fixes none (case 3), as the maintainer rules at step 3 among the Open point's options" | The Allium fixes the order |
   | "**`pachinko_zero_ttl`.** No fixture comes from it." under Open points, with "T41 investigates whether one pass leaves anything due, and T42 rules." | Ruled: a tick drains (`TickDrains`), so nothing due at the tick's time is left when it ends. Whether a later ticket adds fixtures from that instance stays the maintainer's, as the point says |

   `.scratch/quint-model/QM12-double-replay.md`:

   | Sentence | What the ruling makes of it |
   | --- | --- |
   | "`Queue.tick()` returns a `TickReport` whatever the model's `answer` holds after a tick, which may be nothing" | `answer` after a tick is the leases lapsed and two counts |
   | "`decayed_superseded` and `decayed_dead_letters` are compared with the entries that left each shed queue between the two states, entry by entry in the queue's order." | The double's report narrowed to counts; they are compared as numbers |
   | "the double reads its clock raw, once for an outcome" and "keeps no latest instant between steps", with the recommendation that opens "If it still keeps none, recommended:" and the Open point it names, "The double has no latest instant" | After T55 the double holds the latest time, so the ticket's own sentence applies: "the model's `now` is compared with that value after every step" |
   | "The other refuses one: a rule that reads the clock answers only when `clock` is at or after `now`." through "that is a finding for the ticket of `tickets/T42-clock-model.md`'s follow-ups that lands the ruled clock in the double" | No refusing clock was ruled, and T55 is that ticket |
   | "or, where the Allium fixes none, as the maintainer ruled at QM11's step 3" | The Allium fixes the order |
   | "so they are compared in order only where the tick's `lapsed` is" | Ruled "By lapse order (Recommended)": compared in order |
   | "**Which lapse runs first in a tick.**" under Open points, ending "The maintainer settles it through T41 and QM09, before step 5 maps a tick." | Settled by the rulings. Ties lapse in grant order, "Grant order (Recommended)", which is the order the double lists the leases in and step 7 pins by test. The shed entries stand lapse by lapse, "By lapse order (Recommended)". The rewritten point names the double's text by item and not by line |

   The tables are what was found when this ticket was written, not a boundary. Rewrite
   every further sentence found in these four files that a ruling overtakes, and list
   in the hand-back every sentence rewritten, by file and by its first words, those of
   the tables and the further ones alike. A sentence dated to a commit, such as "What
   the Allium says today, at `cf1f3f3`", is history and stays.
10. **Close.** Use the `project-check` skill: `just check`, with `fix-quality` for any
    failing recipe. Run `git fetch origin` (network, authorised by this step) and merge
    the base branch step 0 named. Read step 3's condition again against the merged tree:
    if the merge brought in or changed `quint/pachinko.qnt`, a mutant patch, the
    fixtures or a replay, do step 3 again there before the closing gates. If the merge
    brought in a change to a rule this ticket changed, re-read step 2's stop. For each
    ticket under "The other tickets" that the merge brought in, take the "has merged
    first" branch of its bullet now, and redo what it names in steps 1, 4, 7, 8 and 9
    before the closing gates: the counts, the list of refusals, the catalog's ids and
    the sentences. Run step 2's comparison of the planner's obligations again on the
    merged tree. A line of it that a merged ticket caused, such as the ids of a rule
    that ticket removed, is named beside that ticket in the hand-back and is not step
    2's stop; a line no merged ticket and no recorded answer accounts for is.

    **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T55-2, over the whole
    diff, both lenses, before the ticket is marked done. Ask: whether the specification,
    the Quint model, the library, the walk, the service, the double, its notes, the
    catalog and the handbook all say the same thing; whether any refusal, or any rule
    that reads no clock, can move the latest time in either implementation, and which
    test would fail if it did; whether a tick in either implementation can judge what
    is due at its reading and not at its one held time; whether the hold still stands
    in front of the anchored clock; whether a tie at equal `expires_at` can lapse out
    of grant order; whether `crates/libpachinko` reads a clock itself; whether every
    `// obligation:` id is in `just plan-spec pachinko`'s output or names a guarantee
    of the module, and none names a `temporal.` id the planner no longer prints; whether
    coverage held; whether a sentence in the Quint series' text or the handbook still
    states what a ruling overtook; whether, for each ticket under "The other tickets"
    that had merged, the branch of its bullet was taken as written; and whether
    anything outside Files touched changed.

    Rerun the Verification block at the resulting commit and requote it. Set
    `status: done` here and T55's Status cell in `tickets/README.md`, write the
    hand-back notes, each quoted output headed by its commit and showing its exit
    status, commit, and confirm `just check` ends with
    `All checks passed and the worktree is unchanged.` and `git status --short` is
    empty.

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
  `at` answers, and on every tick. No refusal of T42's table that exists on the landed
  tree moves it, the equal-rank publish among them, and a test that would fail if it
  did is named for each. A row of that table a merged ticket removed, and a refusal
  decided before the library is called, is named in the hand-back with what stands in
  its place.
- Two leases with equal `expires_at` lapse in grant order in both implementations. In
  the Rust the order is independent of the lease id and a test shows it with ids that
  do not follow the order of granting, or the maintainer's answer that the tie-break
  may rest on rising ids is quoted with its date.
- The hand-back's "What T50, T51 and T52 are owed" says, for each of the three, whether
  it had merged, which branch of its bullet under "The other tickets" was taken, and
  what is left for it; it quotes the maintainer's word on each part of point (c), and
  the answer on point (b) or that it was not asked. If T51 had not merged, it tells T51
  that the value it emits is the lease's `expires_at`, written `at + config.lease_ttl`
  in each rule that takes `at`, and names the Verification command that finds a bare
  `now`. If T50 had not merged, it tells T50 that its `new_lease_id` line would stand
  beside `at`. Whether or not T52 had merged, it tells T52 and decision 0025 that the
  point they leave to T42, whether a refusal may read the clock, is answered, and
  quotes "State only (Recommended)" with its date and the description shown for it.
- `TickReport` in both implementations is the lapsed leases, in the order they lapsed,
  and two counts, and nothing else.
- `SystemClock` is anchored monotonic behind the unchanged `Clock` trait, the queue's
  hold is unchanged in front of it, and `just effects` passes. Its `now` reads no
  `SystemTime`, its reading is unit-tested as a function of the anchor and a given
  elapsed time, and it keeps `Copy`, `PartialEq` and `Eq` or the hand-back says which
  went and why.
- In both implementations one tick judges what is due at its one held time: a lease
  whose deadline lies after the tick's reading and at or before the latest time lapses
  in that tick, and so do a superseded record and a dead letter so placed, each shown
  by a test tagged `guarantee.TickDrains`. In the double the clock is read once for the
  tick, and the hand-back names the first value of the double's latest time.
- All of the module's invariants, the five new ones among them, are checked by name in
  `fixture.rs`, in the walk and in the double's checker.
- The hand-back shows the comparison of the planner's obligations at the base and on
  the landed module: the ids gone, the ids added and each `trigger_source` that
  changed. Every id gone or reclassified is one of the seven step 2 names, with the
  answer of 2026-12-08 and T42's reading of it quoted beside them, or is covered by
  another maintainer's answer quoted with its date, or came from a merged ticket named
  beside it.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module. No tag names a `temporal.` id the planner does
  not print: S059, S073 and S074 are retagged as step 4 says, and still show what they
  showed of their deadlines. Each of `TickMovesTimeOn`, the five
  invariants and the four `Timekeeping` guarantees has a test that names it, and each
  planned id that no test tags is named in the hand-back with its reason.
- Every refusal that the library or the double decides on the landed tree has a test
  there that asserts the latest time; a test over HTTP cannot see it and owes nothing.
  No test of the Rust asserts whether a refusal read the clock, and the library's `FakeClock` has no read counter. S085's
  catalog row says "leaves the latest time alone". `double/SPEC-NOTES.md` N28 labels
  the double's count of clock reads as the double's own check.
- `just coverage` is at or above 90%, and `just semver` is quoted.
- If the base holds `double/`: `just python-double` passes, and `double/SPEC-NOTES.md`
  marks findings 9, 10 and 13's time part and notes N01, N28, N33, N34, N35 and N37
  answered and applied.
- The catalog has a row for each new scenario, each tagged once in the crate and once in
  the double; S066 and S067 are unchanged.
- No sentence step 8 lists is left as it was, `just check-docs` passes, and the note in
  decision 0019 says the code has landed.
- Every sentence step 9 lists, and every further one found there that a ruling
  overtakes, is rewritten in the series' README, QM09, QM11 and QM12, or the hand-back
  says why not, with the maintainer's answers at step 1, on ownership and on the other
  copies of shared rule 4, quoted; if the second answer is no, each ticket whose copy
  now differs from the README's is named.
- Both adversarial reviews ran, and every valid finding is fixed or handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
line that must print nothing follows its positive control. Set `base` to the base branch
step 0 named, and `base_plan` to the file step 1 saved. `stop` prints its reason and
ends the run with status 1: run the block as a script, or in a shell that may be lost.

```bash
set -o pipefail
stop() { echo "STOP: $*" >&2; exit 1; }
base=origin/quint-spec
# the file step 1 saved: what the planner printed for the module as the base has it
base_plan=
[ -s "$base_plan" ] || stop "set base_plan to the file step 1 saved"
mkdir -p ai_tmp/t55 || stop "no temporary directory"
tmp=$(mktemp -d ai_tmp/t55/verify.XXXXXX) || stop "no temporary directory"
mb=$(git merge-base HEAD "${base}") || stop "no merge base with ${base}"
[ -n "$mb" ] || stop "empty merge base"
# a model or a double the base held and the tree lost is a stop, not a skip
for p in quint/pachinko.qnt double/pachinko_double/queue.py; do
  # ls-tree exits 0 and prints nothing for a path the base lacks, and fails on a
  # lookup error, which stops the run rather than reading as absence
  on_base=$(git ls-tree --name-only "$mb" -- "$p") || stop "cannot read $p on the base"
  if [ -n "$on_base" ]; then
    [ -f "$p" ] || stop "$p was on the base and is gone"
  fi
done
# the module holds the record's ruled text, line for line (\140 is a backtick: the
# patch is the fence marked diff under the heading)
awk '/^### The ruled text/{f=1} f&&/^\140\140\140diff$/{g=1;next} g&&/^\140\140\140$/{exit} g' docs/decisions/0026-clock-model.md > "$tmp/ruled.patch"; echo "exit $?"
rg -c '^[+-]' "$tmp/ruled.patch"; echo "exit $? (positive control: the count step 1 recorded)"
git apply --check "$tmp/ruled.patch"; echo "exit $? (control: must be 1, the text is already applied)"
git apply --check -R "$tmp/ruled.patch"; echo "exit $? (must be 0; 1 if step 2 carried a hunk by hand, and it then shows nothing of the other hunks)"
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
# the planner's obligations at the base and now: an id and its trigger_source on each line
just plan-spec pachinko > "$tmp/plan.json"; echo "exit $?"
ids() {
  python3 -I -c 'import json, sys
for o in json.load(open(sys.argv[1]))["obligations"]:
    print(o["id"], o.get("dependencies", {}).get("trigger_source", "-"))' "$1" | LC_ALL=C sort
}
ids "$base_plan" > "$tmp/base.ids"; echo "exit $?"
ids "$tmp/plan.json" > "$tmp/plan.ids"; echo "exit $?"
[ -s "$tmp/base.ids" ] || stop "no obligation read from the base's plan"
[ -s "$tmp/plan.ids" ] || stop "no obligation read from the landed module's plan"
wc -l < "$tmp/base.ids"; echo "exit $? (positive control: the count step 1 recorded)"
wc -l < "$tmp/plan.ids"; echo "exit $?"
# positive control: the landed module's list holds an id the ruled text adds (must print 1 line)
rg -n '^invariant\.GrantedNotAfterLatest ' "$tmp/plan.ids"; echo "exit $?"
# and the base's list does not, so base_plan is the base's and not a later plan (must print nothing)
rg -n '^invariant\.GrantedNotAfterLatest ' "$tmp/base.ids"; echo "exit $? (must be 1)"
# gone or reclassified: the seven lines step 2 names (three temporal ids, and four ids
# shown with temporal), and any other only with a maintainer's answer quoted with its
# date or a merged ticket named beside it
LC_ALL=C comm -23 "$tmp/base.ids" "$tmp/plan.ids"; echo "exit $?"
# added, or the new class of a reclassified id (the four of step 2 shown with external)
LC_ALL=C comm -13 "$tmp/base.ids" "$tmp/plan.ids"; echo "exit $?"
# the tags against the plan, by id alone, the guarantees aside (review T55-2 asks of those)
cut -d' ' -f1 "$tmp/plan.ids" | LC_ALL=C sort -u > "$tmp/plan.only"; echo "exit $?"
rg -No --no-filename '^\s*(?:/// )?// obligation: (\S+)$' -r '$1' crates | rg -v '^guarantee\.' | LC_ALL=C sort -u > "$tmp/tag.ids"; echo "exit $?"
wc -l < "$tmp/tag.ids"; echo "exit $? (positive control: must not print 0)"
# a tagged id the planner does not print (must print nothing: step 4 retagged the
# three tests that cited a temporal id)
LC_ALL=C comm -23 "$tmp/tag.ids" "$tmp/plan.only"; echo "exit $?"
# a planned id no test tags (must print nothing, or each line is named in the hand-back
# with its reason)
LC_ALL=C comm -13 "$tmp/tag.ids" "$tmp/plan.only"; echo "exit $?"
# positive controls: each name the ruled text adds is in the module
rg -n '^    latest: Timestamp' docs/specs/pachinko.allium; echo "exit $? (must print 1 line)"
rg -n '^surface Timekeeping|^rule TickMovesTimeOn' docs/specs/pachinko.allium; echo "exit $? (must print 2 lines)"
rg -c '@guarantee (TimeNeverDecreases|TickDrains|TickAppliesInOrder|TickReportsLeasesAndCounts)$' docs/specs/pachinko.allium; echo "exit $? (must print 4)"
rg -c '^invariant (GrantedNotAfterLatest|EndedNotAfterLatest|ShedNotAfterLatest|HeldNackNotAfterLatest|DeadLetterNackNotAfterLatest) ' docs/specs/pachinko.allium; echo "exit $? (must print 5)"
rg -c 'when: LeaseLapsed\(lease, at\)' docs/specs/pachinko.allium; echo "exit $? (must print 3)"
rg -c 'let at = max\(now, queue\.latest\)' docs/specs/pachinko.allium; echo "exit $? (must print 15)"
# every rule that takes at writes it back (must print 15)
rg -c 'ensures: queue\.latest = at$' docs/specs/pachinko.allium; echo "exit $?"
# positive control: the three temporal triggers compare with the held time (must print 3)
rg -c 'expires_at <= max\(now, queue\.latest\)$' docs/specs/pachinko.allium; echo "exit $?"
# then no trigger or guard compares with a bare now (must print nothing, exit 1)
rg -n 'expires_at <= now$' docs/specs/pachinko.allium; echo "exit $?"
# positive control: the module still reads now, each line saved with its number
rg -n '\bnow\b' docs/specs/pachinko.allium > "$tmp/now.txt"; echo "exit $? (must be 0)"
# then no line outside a comment reads it but in the held form: the held form is cut
# out of each line first, so that a second now on such a line is still found
rg -v '^[0-9]+:\s*--' "$tmp/now.txt" > "$tmp/now-code.txt" || stop "no line of the module reads now outside a comment"
sed 's/max(now, queue\.latest)//g' "$tmp/now-code.txt" > "$tmp/now-bare.txt" || stop "sed failed"
rg '\bnow\b' "$tmp/now-bare.txt"; echo "exit $? (must be 1, nothing printed)"
# the service's clock is anchored, and the library reads no clock itself
rg -n 'SystemTime::now\(\)' crates/pachinko/src/clock.rs; echo "exit $? (must print one line outside the test module, where the clock is made; two before the change)"
rg -n 'Instant::now\(\)|\.elapsed\(\)' crates/pachinko/src/clock.rs; echo "exit $? (must match; exit 1 before the change)"
just effects; echo "exit $?"
# run the Quint gates whenever quint/pachinko.qnt exists on the tree
if [ -f quint/pachinko.qnt ]; then
  just check-quint; echo "exit $?"
  # fail-closed discovery of verify-quint: exit 0, a non-empty list and a positive control
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    stop "verify-quint discovery failed"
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
        stop "verify-quint discovery positive control failed (check-quint missing)"
        ;;
    esac
  fi
else
  echo "quint/pachinko.qnt: on neither the base nor the tree"
fi
# run the Python double's suite whenever double/ exists on the tree
if [ -d double ]; then
  just python-double; echo "exit $?"
else
  echo "double/: on neither the base nor the tree"
fi
just test; echo "exit $?"
just coverage; echo "exit $?"
just semver "$mb"; echo "exit $?"
just check-docs; echo "exit $?"
# positive controls, then three sentences the rulings overtook are gone (each second line prints nothing)
rg -n '^# Tick order' docs/explanation/tick-order.md; echo "exit $?"
rg -n 'leaves ordering within' docs/explanation/tick-order.md; echo "exit $?"
# the clock note by its own opening words, since other tickets add dated notes there
rg -n '^\*\*Note, 2026-12-08\.\*\* \[Decision 0026\]' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $? (must match)"
rg -n 'The code has not moved yet' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
if [ -d double ]; then
  rg -n '^SPEC_WHEN = ' double/tests/test_coverage.py; echo "exit $?"
  rg -n '<= now\$\)' double/tests/test_coverage.py; echo "exit $?"
fi
# positive control: the branch changed its own files (must list the module among them).
# Nothing here compares the list with Files touched: review T55-2's question is that control
git diff --name-only "${base}...HEAD"; echo "exit $?"
# positive control: the pattern finds the tracked manifests and lockfiles (must print a count, not 0)
git ls-files | rg -c '(^|/)(Cargo\.(toml|lock)|pixi\.lock|pyproject\.toml|package(-lock)?\.json)$'; echo "exit $?"
# then the branch changed none of them (must print nothing)
git diff --name-only "${base}...HEAD" > "$tmp/changed.txt" || stop "git diff failed"
[ -s "$tmp/changed.txt" ] || stop "the branch changed no file"
rg '(^|/)(Cargo\.(toml|lock)|pixi\.lock|pyproject\.toml|package(-lock)?\.json)$' "$tmp/changed.txt"; echo "exit $? (must be 1, nothing printed)"
just check; echo "exit $?"
st=$(git status --short) || stop "git status failed"
[ -z "$st" ] || stop "the worktree is not clean: $st"
echo "git status --short printed nothing"
```

The count of 15, both times, is the fourteen rules that take `at` and
`TickMovesTimeOn`, and the other counts are the ruled text's own names. If step 2's
stop changed the text with the maintainer's answer, or a ticket merged since added or
removed a rule that reads the clock, the hand-back restates each expected number beside
the reason. The same holds for the line that must find no bare `now`: a line the
maintainer's answer leaves reading `now` is listed beside that answer.

The record's patch held 357 lines that start with `+` or `-` when this ticket was
written (294 added, 61 removed and the two file headers), 231
obligations were planned for the module after T45, and the pattern found 23 tracked
manifests and lockfiles. Each is a figure for the positive control to be read against,
not an expected result: step 1 counts the first two again on the base, and a merged
ticket or a maintainer's answer that changed the record moves them. The reverse check
of the patch, where it exits 0, shows that the module holds the ruled text word for
word; the counts above it cannot. `git apply` stops at the first hunk that fails, so
once step 2 has carried a hunk by hand the check shows nothing of the others. Every hunk
of the patch is then read against the module by hand, again after the closing merge, and
the hand-back says so.

The two comparisons of the planner's obligations print what step 2 recorded. They are
not expected to print nothing: the ruled text adds obligations, and the first prints
the seven lines step 2 names, which the answer of 2026-12-08 on the time triggers
covers as T42's hand-back reads it. Any other line the first comparison prints is step
2's stop, and is accounted for in the hand-back as step 2 says.

## Hand-back notes

### Baseline (step 0)

Headed by commit `1fe682d` (`origin/quint-spec`, run 2026-12-09 by the manager on the untouched worktree):

- `just check`: exited `0`, ending `All checks passed and the worktree is unchanged.`
- `just plan-spec pachinko`: exited `0`, `231` obligations, saved locally by the manager at `ai_tmp/t55/base-plan.json`.

### The re-read, what had merged, and the plan (step 1)

#### Re-read of `docs/decisions/0026-clock-model.md`

- Heading `### The ruled text` is present (`docs/decisions/0026-clock-model.md`, lines 1678–2331; diff fence at lines 1684–2330).
- The `## Decision` section states the rulings quoted in this ticket (rulings of 2026-11-24, 2026-12-07, and 2026-12-08: Form (a) held `Queue.latest` clamped monotonically with `max(now, queue.latest)` on the fourteen clock-reading rules plus `TickMovesTimeOn`; "Only rules that read `now`" and "State only (Recommended)"; "Yes" on an idle tick moving time on via `TickMovesTimeOn`; `Timekeeping` surface providing `Tick()` with four guarantees; `LeaseLapsed(lease, at)`; "Several outcomes"; "Tick drains"; "Earliest `expires_at` first" and "Grant order (Recommended)"; "By lapse order (Recommended)"; "Category, then expiry"; and "Anchored monotonic stands (Recommended)").
- "Clauses that go a step past the rulings' own words" (seven items), the three overstating sentences, and the three unruled choices (`LeaseLapses` under `timeout:` on two surfaces, `surface Timekeeping` with no `facing` clause, and the temporal trigger shape covered by the 2026-12-08 ruling as T42 read it) match the ticket's summary.
- `docs/decisions/0019-service-runtime-tokio-and-http.md` carries only T42's dated note (`**Note, 2026-12-08.** [Decision 0026](0026-clock-model.md)...`); neither T43's follow-up nor T45 added a clock note there.
- Checking point (c) against the ruled text: every write to `queue.latest` in the ruled text is `ensures: queue.latest = at` with `let at = max(now, queue.latest)` inside the fourteen clock-reading rules plus `TickMovesTimeOn`. Part 1 (a stepped lease-id timestamp leaves `queue.latest` alone) is an inference from "Only rules that read `now`" and those writes, not a new ruling. Part 2 (a claim failing on a lease-id defect after reading `now` leaves `queue.latest` alone) is a reading not covered by a ruling ("State only (Recommended)" speaks of refusals, not defects) and is shown with part 1 at checkpoint `T55-1`.

#### Re-read of "What exists today" against `origin/quint-spec` (`1fe682d`)

Everything in "What exists today" was re-read against `1fe682d`. Three sentences no longer match the tree:

1. `docs/reference/testing.md` holds **95** scenarios (`S001`–`S008`, `S011`–`S097`), not 93 (`T45` / decision 0027 added `S094`–`S097` and dropped `S009`–`S010`; `double/tests/test_coverage.py` already holds `SCENARIO_COUNT = 95`).
2. `quint/mutants/` holds **18** patches (`2` from `qm03`, `7` from `qm04`, `9` from `qm05`), not 19.
3. In `crates/libpachinko/src/queue/publish.rs`, `publish` calls `self.now()` at the very start of the method before `self.pockets.publish(...)`: there is no unknown-publisher guard ahead of it because `T45` removed joining.

Everything else named under "What exists today" (`docs/specs/pachinko.allium`, `crates/libpachinko/`, `crates/pachinko/`, `double/`, `quint/pachinko.qnt` — with no `quint/traces/`, `scripts/quint-traces.py`, `just quint-traces`, or replay suites yet — and the handbook pages) matches `1fe682d`.

#### Counts, diff lines, and planner baseline

- **`docs/specs/pachinko.allium` at `1fe682d`:** `30` rules, `13` guarantees, `33` invariants (`18` top-level, `15` inline entity invariants).
- **Ruled text target counts:** `31` rules (`+1` `TickMovesTimeOn`), `17` guarantees (`+4` on `Timekeeping`), `38` invariants (`+5` top-level `...NotAfterLatest`: `23` top-level, `15` inline).
- **`docs/reference/testing.md` at `1fe682d`:** `95` scenarios (`S001`–`S008`, `S011`–`S097`), `17` `wire` scenarios.
- **Record's diff (`docs/decisions/0026-clock-model.md`, "The ruled text"):** `357` lines starting with `+` or `-` (`294` `+` lines, `61` `-` lines, and the `2` file headers `--- a/...` and `+++ b/...`).
- **Base `just plan-spec pachinko` (`1fe682d`):** run by the manager on the untouched worktree (`exit 0`, `231` obligations, saved locally by the manager as `ai_tmp/t55/base-plan.json`; `just` and `allium` are absent in this remote sandbox). Decision `0026-clock-model.md` expects `236` obligations after applying the ruled diff (`+8` added, `-3` removed, `4` reclassified `temporal` to `external`).

#### What had merged ("The other tickets") at `1fe682d`

- **Merged (`done`):** `T40`, `T43`, `T45` (decision 0027), `T49` (and in `.scratch/quint-model/`: `QM01`–`QM05`, `QM14`–`QM16`, `QM18`).
- **`deferred` / `closed`:** `T38`, `T39`, `QM17` (`deferred`); `QM19` (`closed`).
- **Not merged (`todo`):** `T46`, `T47`, `T48`, `T50`, `T51`, `T52`, `T53` (and in `.scratch/quint-model/`: `QM06`–`QM13`, `QM20`–`QM22`).
- **Consequences:**
  - `T45` already removed the four joining refusals from T42's refusal table (`PublisherExists`, `ConsumerExists`, `UnknownPublisher`, `UnknownConsumer`) and updated `docs/decisions/0019-service-runtime-tokio-and-http.md` for the join routes.
  - `T49` already scoped `Pocket.position`; the record's patch was cut on top of that text (`git diff 2de1b86..HEAD -- docs/specs/pachinko.allium quint/pachinko.qnt` is empty).
  - `T47` has not merged: no start rule exists, so no Step 2 stop arises for `latest`'s initial value.
  - `T50` has not merged: `PullClaimsFrontPocket` has no `new_lease_id(now, queue.last_lease_id)` line, so Step 2's point (b) is unasked (recorded under "What T50, T51 and T52 are owed"), and the plan keeps the tie-break among equal-expiry lapses independent of `LeaseId`.
  - `T46`, `T48`, `T51`, `T52`, `T53` have not merged: "What T50, T51 and T52 are owed" records what this ticket passes to `T50`, `T51`, and `T52`.

#### Step 1 questions on the Quint model series (`STOP 1`)

Two questions are asked of the maintainer (`ai_tmp/stop-1.md`, posted as `STOP 1`):

1. Which ticket of the Quint model series owns `TickMovesTimeOn`, the five latest-time invariants, and the four `Timekeeping` guarantees? Recommended: `QM09` (`QM09-clock-timestamps-decay.md`).
2. Whether `T55` also edits the copies of shared rule 4 outside `{README.md, QM09, QM11, QM12}` (all `22` `QM*.md` files currently carry it: `9` `done`, `1` `closed`, `1` `deferred`, `11` `todo`). Recommended: yes for all `todo` tickets (`QM06`–`QM13`, `QM20`–`QM22`) alongside `README.md`, leaving `done` and `closed` tickets untouched (and confirming `QM17` `deferred`).

#### Implementation plan

1. **Grant-order tie-break independent of `LeaseId` (`crates/libpachinko/src/queue/leases.rs`):**
   Since `T50` has not landed and `LeaseIds` promises only uniqueness (no ordering), keep equal-expiry lapse order independent of `LeaseId` without adding any field to `Lease`. Add an internal monotonic `next_grant_seq: u128` field (initialized to `0`) on `Leases` and `grant_seq: u128` on private `Active`, and key `Leases::by_expiry` by `BTreeSet<(Timestamp, u128, LeaseId)>`:
   - `Leases::grant`: allocates `grant_seq` and advances `next_grant_seq` via `checked_add(1)` before any state change; if `next_grant_seq.checked_add(1)` ever returned `None` (only reachable after 2^128 grants), `rebase_grant_sequences` re-numbers currently active leases `0..active.len()` in their existing `grant_seq` order before any mutation (`checked_add` over the active count), so active grant order can never wrap, panic, or tie (`u128` also covers `LeaseId`'s full space, with a unit test in `leases.rs` exercising re-basing at `u128::MAX`).
   - `Leases::extend`: removes `(old_expires, active.grant_seq, lease)` from `by_expiry`, updates `active.expires_at`, and inserts `(new_expires, active.grant_seq, lease)` — preserving original grant order across renewals, pulls, acks, and nacks.
   - `Leases::end` and `Leases::due(now)`: remove `(active.expires_at, active.grant_seq, lease)` and iterate due entries in `(expires_at, grant_seq)` order at the existing `O(due + stopper)` cost.
   - Memory cost: `16` bytes (`u128`) per active lease and per `by_expiry` entry plus `16` bytes on `Leases`; zero public API changes outside `testing` and `Snapshot.leases` keeps its existing `BTreeMap<LeaseId, Active>` iteration.

2. **Latest time in the `testing` seam and walk oracle (`crates/libpachinko/src/queue/inspect.rs`, `tests/queue/`):**
   - Add `pub latest: Timestamp` to `testing::Snapshot` (already `#[non_exhaustive]` and `Clone + Debug + PartialEq + Eq + Hash + Send + Sync + 'static`), populated from `self.latest` in `Queue::snapshot`. Update `Snapshot`'s rustdoc and doctest.
   - Add the five new invariant checks by Allium name in `crates/libpachinko/tests/queue/fixture.rs` (`granted_not_after_latest`, `ended_not_after_latest`, `shed_not_after_latest`, `held_nack_not_after_latest`, `dead_letter_nack_not_after_latest`), wire the four state invariants into `invariants::check_invariants` and `fixture::invariants::all`, and check `ended_not_after_latest` on ended leases in `walk.rs::finish` beside `ended_after_grant`.
   - In `crates/libpachinko/tests/queue/walk/model.rs` and `walk.rs`: `Model` carries `pub(super) latest: Timestamp` (loaded from `pre.latest` in `Model::of(&pre)`), advances `latest` on every `Model::tick` and on `Supersede` / `DropStalePublish` / `pull` (`PullWithinLease` and `PullClaimsFrontPocket`) / `ack` / `nack` / `renew` / `release`, and leaves `latest` unchanged on `PublishIntoNewPocket`, `PublishNewKey`, `DeferBehindHeldVersion`, `EqualRank`, `PullFindsNoPocket`, and all lease-action refusals. `Model::tick` predicts equal-`expires_at` lapse tie-break order from `turn.walk.issued` (the walk's own grant-order history), not from `Snapshot.leases`.
   - In `walk.rs`, `publish` sets `turn.reads = true` only when `Supersede` or `DropStalePublish` answered. Update whole-snapshot assertions across ticks/marks in `S058`, `S059`, `S065` (`crates/libpachinko/tests/queue/expiry.rs`) and `S084` (`crates/libpachinko/tests/queue/settle.rs`), and update the `Exhausted` and `StillActive` claim refusal tests in `crates/libpachinko/tests/queue/pull.rs` to grant at `100`, set the clock to `500` before the refused claim, and assert `latest` stays `100`.

3. **Anchored monotonic `SystemClock` (`crates/pachinko/src/clock.rs`):**
   - Replace unit struct `pub struct SystemClock;` with `pub struct SystemClock { anchor: Timestamp, start: Instant }`.
   - Because `std::time::Instant` implements `Clone`, `Copy`, `Debug`, `PartialEq`, `Eq`, `Send`, `Sync`, and `'static`, `SystemClock` retains all existing derives (`Clone, Copy, Debug, PartialEq, Eq`), marker traits (`Send + Sync + 'static`), and `#[non_exhaustive]`.
   - `SystemClock::new()` samples `SystemTime::now()` once alongside `Instant::now()`, computing `anchor` via `since_epoch` (`ServeError::ClockBeforeEpoch` if before Unix epoch).
   - `impl Clock for SystemClock` computes `at_elapsed(self.anchor, self.start.elapsed())` via a pure helper using `Timestamp`'s whole-millisecond saturating addition, and unit tests in `crates/pachinko/src/clock.rs` cover `new()`, `before_epoch`, sub-millisecond truncation, saturation, and independence from post-construction wall-clock steps. Update docs on `SystemClock`, `crates/pachinko/src/{lib.rs, serve.rs}`, and the handbook.

4. **Clock reads on `publish` and `release` (`crates/libpachinko/src/queue/`):**
   - Factor `advance_latest(clock: &impl Clock, latest: &mut Timestamp) -> Timestamp` in `crates/libpachinko/src/queue.rs` (shared with `Queue::now(&mut self)`).
   - In `Queue::publish` (`crates/libpachinko/src/queue/publish.rs`), split-borrow `self.clock` and `&mut self.latest` into a lazy closure `mut stamp = || Stamp { shed_at: now, expires_at: now + ttl }` passed into `Pockets::publish` and `pockets::raise` (`crates/libpachinko/src/queue/pockets.rs`). Invoke `stamp()` solely in `DropStalePublish` and `Supersede` inside `raise`; never invoke it in `PublishIntoNewPocket`, `PublishNewKey`, `DeferBehindHeldVersion`, or `EqualRank`, never inspect `PublishOutcome` or `shed.is_some()` to guess whether the clock was read, and leave zero dead branches.
   - In `release` (`crates/libpachinko/src/queue/renew.rs`) and `Leases` (`crates/libpachinko/src/queue/leases.rs`), use `BTreeMap::entry(lease)` to validate `Occupied` (`LeaseNotActive`) and consumer ownership (`LeaseNotYours`) before reading the clock, then remove infallibly with `entry.remove()` — eliminating the post-`self.now()` `LeaseNotActive` fallback without `expect`/`unwrap` or an unreachable branch.
   - Verify all remaining `self.now()` call sites (`pull_within_lease`, `claim_front_pocket` after `lease_ids.next()`, `extend_lease`, `mark_held` after all error checks, `tick_counting`) so no refusal path advances `self.latest`.

5. **Python double's first `latest` value (`double/`):**
   - `_State.latest` and `Snapshot.latest` (`Timestamp | None`) start at `None`, sitting strictly below every possible integer clock reading (`max(now, None) == now`, matching `docs/specs/pachinko.allium`'s `Like next_position it has no first value` and N01's integer timestamps without imposing an unstated non-negative floor).
   - `Queue._latest` moves on the fourteen clock-reading rules plus `TickMovesTimeOn` (`Tick()`), stays `None` on rules that read no clock and on refusals, and is explicitly tested with a negative first clock reading (e.g. `-50`, followed by clamping `-100` to `-50`, then moving to `10`).

6. **New scenario catalog rows (`docs/reference/testing.md`):**
   Add six scenarios (`S098`–`S103`), advancing the catalog from `95` to `101` scenarios:
   - `S098`: Equal-rank publish leaves the latest time alone (`edge, decision:0026`)
   - `S099`: `PublishIntoNewPocket`, `PublishNewKey` and `DeferBehindHeldVersion` leave the latest time alone; `Supersede` and `DropStalePublish` move it (`edge, decision:0026`)
   - `S100`: Every remaining lease-action and claim-id refusal leaves the latest time alone (`edge, decision:0026`; covering `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `Exhausted` and `StillActive`, beside `S085` whose description changes from "reads no clock" to "leaves the latest time alone")
   - `S101`: A tick with nothing due moves the latest time on (`TickMovesTimeOn`), and every clock-reading rule holds a backward clock at `queue.latest` (`TimeNeverDecreases`) (`core, decision:0026`)
   - `S102`: A tick judges due lapses and decays at `max(now, queue.latest)` rather than a backward raw reading (`edge, decision:0026`)
   - `S103`: Equal-expiry lapses run in grant order, independent of lease id and renewal order, and add shed entries lapse by lapse (`edge, decision:0026`)

### The specification, the Quint model and review T55-1 (steps 2 and 3)

- **STOP 1 rulings (maintainer, 2026-12-09):**
  - Q1: `"QM09 (Recommended)"` — `QM09` owns `TickMovesTimeOn`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), and the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`).
  - Q2: `"Also QM07, QM08, QM10, QM13 (Recommended)"` — update shared rule 4 in `.scratch/quint-model/README.md`, `QM09`, `QM11`, `QM12` and also `QM07`, `QM08`, `QM10`, `QM13`; leave `QM06`, `QM17` (`deferred`), `QM20`, `QM21`, `QM22` and all `done`/`closed` tickets untouched, naming `QM06`, `QM17`, `QM20`, `QM21`, `QM22` in Step 9's hand-back as copies that differ from `README.md`.
- **Step 2 patch applied (`docs/specs/pachinko.allium`):** extracted `### The ruled text` from `docs/decisions/0026-clock-model.md` (`357` lines starting with `+` or `-`: `294` added, `61` removed, `2` headers) and applied it cleanly to `docs/specs/pachinko.allium` (`git apply` exit `0`, forward `git apply --check` exit `1`, reverse `git apply --check -R` exit `0`). No merged ticket conflicted.
- **Landed spec counts and positive controls:** `31` rules, `17` guarantees, `38` invariants (`23` top-level, `15` inline). Verified: `latest: Timestamp` (`1` match at line 132), `surface Timekeeping` / `rule TickMovesTimeOn` (`2`), four `Timekeeping` `@guarantee` annotations (`4`), five new top-level `...NotAfterLatest` invariants (`5`), `when: LeaseLapsed(lease, at)` (`3`), `let at = max(now, queue.latest)` (`15`), `ensures: queue.latest = at` (`15`), `expires_at <= max(now, queue.latest)` (`3`), `expires_at <= now$` (exit `1`, none), and bare `now` outside comments after stripping `max(now, queue.latest)` (exit `1`, none found).
- **Manager-measured Step 2 and Step 3 checks at `3f9a6a4`:**
  - `just check-specs`: exit `0`.
  - `just analyse-specs`: exit `0` (no diagnostics or findings).
  - `just check-quint`: exit `0`.
  - `just check`: exit `0` (`"All checks passed and the worktree is unchanged."`).
  - `git apply --check -R` on the ruled patch: exit `0`; bare-`now` check: exit `1` (none).
  - `just plan-spec pachinko`: `231` obligations at `1fe682d` (`base.ids`) -> `236` obligations at `3f9a6a4` (`plan.ids`).
- **Planner obligation comparison (`1fe682d` -> `3f9a6a4`, 231 -> 236):**
  - **Removed or reclassified on base side (`comm -23 base.ids plan.ids`, 7 lines):**
    - Removed (`3` `temporal.*` triggers no longer printed):
      - `temporal.DeadLetterDecays temporal`
      - `temporal.LeaseLapses temporal`
      - `temporal.SupersededRecordDecays temporal`
    - Reclassified base side (`4` obligations whose `trigger_source` moved from `temporal` to `external`):
      - `rule-failure.LeaseLapses.1 temporal`
      - `rule-success.DeadLetterDecays temporal`
      - `rule-success.LeaseLapses temporal`
      - `rule-success.SupersededRecordDecays temporal`
  - **2026-12-08 trigger answer and T42 reading beside those seven (`docs/decisions/0026-clock-model.md`, "The two questions review T42-2 raised", and `tickets/T42-clock-model.md`):**
    - Maintainer's answer (2026-12-08): `"Which option would be considered most correct and would lead to an implementation that is the most correct?  Remember that you own the spec and the implementation."`
    - T42's reading: `"The first answer gives a test and leaves the choice to this agent. By that test the ruled trigger stands, and this is the agent's reading of the answer, which the maintainer can overrule when the work is reviewed"`: judging triggers against `max(now, queue.latest)` makes the rule right in every case (e.g. `latest = 100`, zero `lease_ttl` granted at `90` has `expires_at = 100`, and a tick at `90` must lapse it since `100 <= max(90, 100)`, whereas `100 <= 90` is false); its cost is solely in the planner's list (`temporal.*` dropped and those four obligations classed `external`, outside `just check`).
  - **Newly reclassified (`external`) on landed side (`4` lines in `comm -13 base.ids plan.ids`) and the tests carrying them:**
    - `rule-failure.LeaseLapses.1 external`: carried by `a_lapse_fires_once_per_lease` (`S065`, `crates/libpachinko/tests/queue/expiry.rs`).
    - `rule-success.LeaseLapses external`: carried by `a_lease_lapses_exactly_at_expires_at` (`S059`, `crates/libpachinko/tests/queue/expiry.rs`, retagged from `temporal.LeaseLapses`).
    - `rule-success.SupersededRecordDecays external`: carried by `superseded_entries_decay_at_shed_at_plus_superseded_ttl` (`S073`, `crates/libpachinko/tests/queue/decay.rs`, dropping `temporal.SupersededRecordDecays`).
    - `rule-success.DeadLetterDecays external`: carried by `dead_letters_decay_at_the_lease_end_plus_dead_letter_ttl` (`S074`, `crates/libpachinko/tests/queue/decay.rs`, dropping `temporal.DeadLetterDecays`).
  - **Added on landed side (`comm -13 base.ids plan.ids`, 8 new ids) and the test or reason for each:**
    - `invariant.GrantedNotAfterLatest -`: carried by `every_invariant_holds_after_every_step_of_any_walk` (`crates/libpachinko/tests/queue/invariants.rs`) and its breaking control test in `crates/libpachinko/tests/queue/invariants.rs`.
    - `invariant.EndedNotAfterLatest -`: carried by `every_invariant_holds_after_every_step_of_any_walk` (`crates/libpachinko/tests/queue/invariants.rs`) and its breaking control test in `crates/libpachinko/tests/queue/invariants.rs`.
    - `invariant.ShedNotAfterLatest -`: carried by `every_invariant_holds_after_every_step_of_any_walk` (`crates/libpachinko/tests/queue/invariants.rs`) and its breaking control test in `crates/libpachinko/tests/queue/invariants.rs`.
    - `invariant.HeldNackNotAfterLatest -`: carried by `every_invariant_holds_after_every_step_of_any_walk` (`crates/libpachinko/tests/queue/invariants.rs`) and its breaking control test in `crates/libpachinko/tests/queue/invariants.rs`.
    - `invariant.DeadLetterNackNotAfterLatest -`: carried by `every_invariant_holds_after_every_step_of_any_walk` (`crates/libpachinko/tests/queue/invariants.rs`) and its breaking control test in `crates/libpachinko/tests/queue/invariants.rs`.
    - `rule-success.TickMovesTimeOn external`: carried by the new public `Queue::tick` scenario `S101` (`crates/libpachinko/tests/queue/expiry.rs`).
    - `surface-provides.Timekeeping -`: carried by the new public `Queue::tick` scenario `S101` (`crates/libpachinko/tests/queue/expiry.rs`).
    - `surface-actor.Timekeeping -`: no test can carry it, and it is never tagged onto a test; `docs/decisions/0026-clock-model.md` (lines 2428–2430) states that `surface Timekeeping` has no `facing` clause (for which the planner prints `surface-actor.Timekeeping` with no actor to test).
  - **Pre-existing unheld obligations (`comm -13 tag.ids plan.ids`, besides `surface-actor.Timekeeping`):**
    - `entity-fields.Consumer`: pre-existing unheld id (`tickets/T45-drop-joining.md` replaced `entity Consumer` with `external entity Consumer { id: String }` and removed the join/unknown-id holder tests).
    - `surface-actor.Consuming`: pre-existing unheld id (`tickets/T45-drop-joining.md` removed unknown-consumer refusals and their holder tests; `Consuming` accepts any `party.id` on first use with nothing restricting who may call).
    - `surface-actor.Publishing`: pre-existing unheld id (`tickets/T45-drop-joining.md` dropped `entity Publisher` and `surface Publishing`'s `facing` clause along with the publisher join/unknown-id holder tests, leaving no actor restriction to test).
- **Step 3 (`quint/pachinko.qnt`):** the module models no clock yet (zero `now` outside English prose at line 1248, and no `quint/traces/` or replay suites on the tree). Updated the `// Not yet modelled` header line 38 and added line 39 naming `(QM09)` per STOP 1 Q1, and brought all Allium-quoting comments in `action pull`, `effect_Supersede`, `effect_DropStalePublish`, `effect_PullWithinLease`, `effect_PullClaimsFrontPocket` and `effect_ReleaseRequeuesPocket` to `at` and `ensures: queue.latest = at`. One line for every name this ticket touches and every variant of `Rule`, each citing the full header line word for word:
  - `LeaseLapses`: not yet modelled; covered by line 35 (``// - The lapse, parking and its revival, and `consecutive_expiries`: no lease expires, and no pocket is parked (QM08)``) and line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - Lease extensions (`AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`): not yet modelled; covered by line 28 (``// - Ack, nack and renew, the marks acked and nacked (a held record's mark is only ever unsettled), the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)``) and line 38 (``// - The clock, `Queue.latest`, every timestamp, the TTLs and decay (`SupersededRecordDecays` and `DeadLetterDecays`); beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at` and `queue.latest`, which the model does not write, so a pull within a lease extends nothing and moves no clock yet and no mutant can catch a broken extension (QM09)``).
  - `SupersededRecordDecays`: not yet modelled; covered by line 38 (``// - The clock, `Queue.latest`, every timestamp, the TTLs and decay (`SupersededRecordDecays` and `DeadLetterDecays`); beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at` and `queue.latest`, which the model does not write, so a pull within a lease extends nothing and moves no clock yet and no mutant can catch a broken extension (QM09)``).
  - `DeadLetterDecays`: not yet modelled; covered by line 38 (``// - The clock, `Queue.latest`, every timestamp, the TTLs and decay (`SupersededRecordDecays` and `DeadLetterDecays`); beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at` and `queue.latest`, which the model does not write, so a pull within a lease extends nothing and moves no clock yet and no mutant can catch a broken extension (QM09)``).
  - `ExpiryRecoversWithinTtl`: not yet modelled; covered by line 35 (``// - The lapse, parking and its revival, and `consecutive_expiries`: no lease expires, and no pocket is parked (QM08)``) and line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Queue.latest`: not yet modelled; covered by line 38 (``// - The clock, `Queue.latest`, every timestamp, the TTLs and decay (`SupersededRecordDecays` and `DeadLetterDecays`); beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at` and `queue.latest`, which the model does not write, so a pull within a lease extends nothing and moves no clock yet and no mutant can catch a broken extension (QM09)``).
  - `TickMovesTimeOn`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - Time `at` carried by `LeaseLapsed`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `GrantedNotAfterLatest`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `EndedNotAfterLatest`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `ShedNotAfterLatest`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `HeldNackNotAfterLatest`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `DeadLetterNackNotAfterLatest`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `TimeNeverDecreases`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `TickDrains`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `TickAppliesInOrder`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `TickReportsLeasesAndCounts`: not yet modelled; covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Rule.PublishIntoNewPocket`: does not read the clock or write `queue.latest` (untouched).
  - `Rule.PublishNewKey`: does not read the clock or write `queue.latest` (untouched).
  - `Rule.Supersede`: gains `ensures: queue.latest = at`; comment in `effect_Supersede` updated; not modelled yet, covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Rule.DropStalePublish`: gains `ensures: queue.latest = at`; comment in `effect_DropStalePublish` updated; not modelled yet, covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Rule.PullWithinLease`: gains `ensures: queue.latest = at`; comments in `action pull` and `effect_PullWithinLease` updated; not modelled yet, covered by lines 38–39 (``// - The clock, `Queue.latest`, every timestamp, the TTLs and decay (`SupersededRecordDecays` and `DeadLetterDecays`); beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at` and `queue.latest`, which the model does not write, so a pull within a lease extends nothing and moves no clock yet and no mutant can catch a broken extension (QM09)`` and ``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Rule.PullClaimsFrontPocket`: gains `ensures: queue.latest = at`; comment in `effect_PullClaimsFrontPocket` added; not modelled yet, covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Rule.HoldRecord`: does not read the clock or write `queue.latest` (untouched).
  - `Rule.PullFindsNoPocket`: does not read the clock or write `queue.latest` (untouched).
  - `Rule.ReleaseRequeuesPocket`: gains `ensures: queue.latest = at`; comments in `effect_ReleaseRequeuesPocket` updated; not modelled yet, covered by line 39 (``// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)``).
  - `Rule.RequeueUnsettledRecord`: does not read the clock or write `queue.latest` (receives `Freed(lease, record_key, ended_at)`; untouched).
- **Mutant patches under `quint/mutants/`:** two patches broke on the updated `PullWithinLease` comment context in `action pull` and were re-cut keeping their exact `# mutant:`, `# instance:` and `# property:` headers, mutation and property: `quint/mutants/qm05-batch-exceeds-cap.patch` and `quint/mutants/qm05-held-key-handed-again.patch`. All 18 patches under `quint/mutants/` pass `git apply --check` and `git apply --numstat` (`0` failures), and both re-cut patches pass the hunk structure check.
- **Review `T55-1` (Codex Sol, 2 lenses):** no high findings; specification matches the ruled patch byte for byte (`15` clock rules, mutants intact); seven follow-up fixes applied in the plan and hand-back above.
- **`just verify-quint` at `3f9a6a4` (manager):** `exit 0, 2941 s, 36 properties, 10 witnesses, 18 mutants all caught`.
- **Rulings at `T55-1` (maintainer, 2026-12-09):**
  - Point (c) part 1 (stepped id timestamp leaves `latest` alone): `"Confirm (Recommended)"`.
  - Point (c) part 2 (a claim that fails on an id-source defect after reading the clock): `"Same as a refusal (Recommended)"` — `latest` stays, as for a refusal.
  - Trigger shape: `"Held trigger stands (Recommended)"`.
  - Record clauses, three wordings and three choices: `"Accept all as landed (Recommended)"`.
  - `QM09` standalone `lapse`/`decaySuperseded`/`decayDeadLetter` actions (Sol finding B3): `"Open point in QM09 (Recommended)"` — in step 9, add an Open point to `.scratch/quint-model/QM09-clock-timestamps-decay.md` naming the conflict with `"Time acts on the queue only in a tick"` and `TickDrains`, listing every affected `QM09` section (`The lapse, the decays and tick` actions, `TickIsItsStages`, the mutants table, steps 4–5), and noting `docs/decisions/0022-quint-model-of-the-queue.md` points to tick-only stages by default without redesigning.

### What T50, T51 and T52 are owed

- **`T50` (`tickets/T50-lease-id.md`):**
  - Since `T50` has not merged at `1fe682d`, Step 2's point (b) (`new_lease_id(now, queue.last_lease_id)` beside `at`) is unasked; when `T50` adds that line beside `at`, `T50`'s own Step 6 stop covers it.
  - `T55` kept equal-expiry lapse ordering independent of `LeaseId` (via a `u128` grant sequence with checked arithmetic in `Leases`), so nothing in `T55` rests on rising lease ids.
  - **Ruling at `T55-1` on point (c) (maintainer, 2026-12-09):**
    - Part 1 (a stepped id timestamp leaves `Queue.latest` alone): `"Confirm (Recommended)"`.
    - Part 2 (a claim failing on an id-source defect after reading the clock): `"Same as a refusal (Recommended)"` — `latest` stays, as for a refusal.

- **`T51` (`tickets/T51-answers.md`):**
  - The landed rules compute `at + config.lease_ttl`. Every `now + config.lease_ttl` value `T51` emits (only `Batch`, `Renewed`, and `Marked` carry `expires_at`; `Published` and `Released` do not carry `expires_at`) is the lease's `expires_at`, written `at + config.lease_ttl` in every rule that takes `at`; `T51`'s own `now + config.lease_ttl` prose is to be read as `at + config.lease_ttl`.
  - A bare `now` left there breaks `"an outcome has one time"` (`latest = 100`, clock reading `90`, TTL `10` would emit `100` for a lease expiring at `110`); `T51` can find any bare `now` outside comments using T55 Verification's command:
    the three lines under "then no line outside a comment reads it but in the held form" in T55's Verification block, after its positive control (the last must exit `1` and print nothing; each earlier line stops the run on its own failure).
  - `TickReport` keeps `lapsed` as `Vec<Lease>` (`TickReportsLeasesAndCounts`).
- **`T52` (`tickets/T52-refusals.md`) and `docs/decisions/0025-caller-contract.md`:**
  - The point left to `T42` ("Whether a refusal may read the clock is T42's to state") is answered in `docs/decisions/0026-clock-model.md` by the ruling of `2026-12-08`, `"State only (Recommended)"`, shown with this description:
    > "The contract is that a refusal leaves the latest time alone. An implementation may read its clock and discard the reading. Tests assert the latest time; the double's count of clock reads stays as the double's own check, not a specification obligation. Scenario S085's wording \"reads no clock\" becomes \"leaves the latest time alone\". Fits T50's claim as designed."
  - In Rust, `Queue::publish` no longer advances `latest` before refusing an `EqualRank` publish, so `T52` has nothing to step around; tests of refusals assert the latest time (while `double` keeps its `FakeClock` read-count assertion as its own internal check).

### Red-first tests, the library and the service (steps 4 to 6)

- **Commits pushed to `origin/ticket/t55-land-clock-model`:**
  - `a4fd386` (step 4): `T55: expose Queue.latest in testing::Snapshot` (`crates/libpachinko/src/queue/inspect.rs`).
  - `054e119` (step 4): `T55: add red tests for clock model and grant-order expiry` across 10 files under `crates/libpachinko/tests/queue/` (`decay.rs`, `expiry.rs`, `fixture.rs`, `invariants.rs`, `lease.rs`, `publish.rs`, `pull.rs`, `settle.rs`, `walk.rs`, `walk/model.rs`); failed before step 5 on the pre-T55 clock and `(Timestamp, LeaseId)` expiry order.
  - `0134f39` (step 5): `T55: land ruled clock model and grant-order expiry in libpachinko` across 7 files under `crates/libpachinko/src/` (`queue.rs`, `queue/expiry.rs`, `queue/leases.rs`, `queue/pockets.rs`, `queue/publish.rs`, `queue/pull.rs`, `queue/renew.rs`).
  - `3ee93a1` (step 6): `T55: make SystemClock anchored monotonic in pachinko service` (`crates/pachinko/src/clock.rs`).
- **Step 4 red-first test coverage and `T55-1` follow-up fixes:**
  - `Snapshot.latest` (`Timestamp`) added under feature `testing` (`crates/libpachinko/src/queue/inspect.rs`).
  - `crates/libpachinko/tests/queue/invariants.rs`: checks `GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest` inside `check_invariants` and `TimeNeverDecreases` on `every_invariant_holds_after_every_step_of_any_walk`, plus five `#[should_panic(expected = "...NotAfterLatest")]` negative controls (`granted_not_after_latest_rejects_a_lease_granted_in_the_future`, `ended_not_after_latest_rejects_a_lease_ended_in_the_future`, `shed_not_after_latest_rejects_a_shed_entry_in_the_future`, `held_nack_not_after_latest_rejects_a_held_nack_in_the_future`, `dead_letter_nack_not_after_latest_rejects_a_dead_letter_nack_in_the_future`). Zero `temporal.` tags remain under `crates/`.
  - `crates/libpachinko/tests/queue/walk/model.rs` and `walk.rs`: `Model` carries `latest` from `Model::of(&pre)` and predicts it moving only on `Tick` and clock-reading rules; `finish` asserts `post.latest >= pre.latest` (`"TimeNeverDecreases"`) and `walk.now == post.latest`; `Model::tick` receives `&turn.walk.issued` (grant order issued by the walk, never snapshot order) and checks `TickReportsLeasesAndCounts` (`(expires_at, grant order)` and counts). `the_walk_reaches_every_state_and_every_outcome` covers `"tick idle"`, `"tick with the clock behind"`, `"renew with the clock behind"`, `"release with the clock behind"`, and `"branch A ..."` paths.
  - Scenarios, decay hold, and refusal `latest` checks:
    - `crates/libpachinko/tests/queue/publish.rs`: `S098` (`an_equal_rank_publish_leaves_the_latest_time_alone` — queued, held, deferred equal-rank refusals leave `latest` untouched with clock at `500`), `S099` (`only_supersede_and_drop_stale_publish_advance_the_latest_time` — `Created`, `NewKey`, `DeferBehindHeldVersion` read no clock; `Supersede` over queued/deferred and `DropStalePublish` advance `latest` and hold backward clocks). Config refusals (`MaxConsecutiveExpiriesZero`, `MaxPullBatchZero`, negative TTLs in `Config::check`) fail in `Queue::new` (`crates/libpachinko/src/queue.rs`) before a queue exists.
    - `crates/libpachinko/tests/queue/pull.rs`: `an_exhausted_source_refuses_only_a_claim_and_the_refusal_changes_nothing` (`LeaseIdError::Exhausted`) and `a_claim_refused_for_a_still_active_id_changes_nothing` (`LeaseIdError::StillActive`) grant at `100`, move the clock to `500`, and assert `latest` stays `100`.
    - `crates/libpachinko/tests/queue/settle.rs`: `S085` (`a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing` — asserts `MarkConflict` leaves `latest` at the held time).
    - `crates/libpachinko/tests/queue/lease.rs`: `S100` (`every_remaining_lease_action_and_claim_id_refusal_leaves_the_latest_time_alone` — `LeaseNotYours`, `RecordNotHeld`, `LeaseNotActive`, and claim id refusals leave `latest` untouched).
    - `crates/libpachinko/tests/queue/expiry.rs`: `S101` (`a_tick_with_nothing_due_moves_latest_and_every_clock_rule_holds_a_backward_clock`, tags `rule-success.TickMovesTimeOn`, `surface-provides.Timekeeping`, `guarantee.TimeNeverDecreases`, asserting `expires_at`, `Mark::Acked`/`Mark::Nacked`, `nacked_at`, and `latest` immediately after each ack, repeated ack, nack, and repeated nack), `S102` (`a_tick_judges_due_lapses_and_decays_at_latest_not_a_backward_clock_reading`, tag `guarantee.TickDrains`, including zero-TTL drain in the lapse's tick), and `S103` (`equal_expiry_lapses_run_in_grant_order_and_report_leases_and_counts`, tags `guarantee.TickAppliesInOrder`, `guarantee.TickReportsLeasesAndCounts`, non-monotonic lease ids `30` then `10`). Unheld plan ids: `surface-actor.Timekeeping` (`docs/specs/pachinko.allium` names no actor under `surface Timekeeping`), plus pre-existing `entity-fields.Consumer`, `surface-actor.Consuming`, and `surface-actor.Publishing` (`tickets/T45-drop-joining.md` removed joining, unknown-id refusals, `Publishing`'s `facing` clause, and their holder tests).
    - `crates/libpachinko/tests/queue/decay.rs` (`T55-2` fix): `a_tick_with_a_stepping_clock_uses_one_held_time_for_all_decays` (`SteppingClock` stepping 1 ms per read) pins that a tick held at `100` decays entries due at `100` and leaves entries due at `101` in both `superseded` and `dead_letters`.
- **Red-first test runs at `054e119` (note: `just` is absent in the VM, so local runs invoke `cargo test`; the manager reran via `just`):**
  - Command in detached worktree at `054e119`: `cargo test --locked -p libpachinko --all-features --test queue` -> exit `101` (`test result: FAILED. 121 passed; 8 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.03s`).
  - Failing tests and assertion lines at `054e119`:
    - `expiry::equal_expiry_lapses_run_in_grant_order_and_report_leases_and_counts` (`crates/libpachinko/tests/queue/expiry.rs:1110:5`): `assertion left == right failed: equal-expiry lapses run in grant order, not lease-id or renewal order` (`left: [LeaseId(10), LeaseId(30)]`, `right: [LeaseId(30), LeaseId(10)]`).
    - `invariants::the_walk_reaches_every_state_and_every_outcome` (`crates/libpachinko/tests/queue/walk.rs:600:5`): `assertion left == right failed: the state the rules predict` (`left: ... latest: Timestamp(1120) ...`, `right: ... latest: Timestamp(0) ...`).
    - `invariants::every_invariant_holds_after_every_step_of_any_walk` (`crates/libpachinko/tests/queue/walk.rs:600:5`, `invariants.rs:487:10`): `assertion left == right failed: the state the rules predict` (`left: ... latest: Timestamp(1000) ...`, `right: ... latest: Timestamp(0) ...`).
    - `publish::a_publish_into_a_new_pocket_creates_a_queued_pocket_and_record` (`crates/libpachinko/tests/queue/publish.rs:51:5`): `left: Timestamp(1000000)` vs `right: Timestamp(0)`.
    - `publish::an_equal_rank_publish_leaves_the_latest_time_alone` (`crates/libpachinko/tests/queue/publish.rs:609:5`): `left: Timestamp(1000500)` vs `right: Timestamp(1000010)`.
    - `publish::only_supersede_and_drop_stale_publish_advance_the_latest_time` (`crates/libpachinko/tests/queue/publish.rs:662:5`): `left: Timestamp(1000000)` vs `right: Timestamp(0)`.
    - `publish::publishing_again_at_the_held_rank_is_rejected_until_a_newer_version_is_deferred_then_stale` (`crates/libpachinko/tests/queue/publish.rs:564:5`): `left: ... latest: Timestamp(1000010) ...` vs `right: ... latest: Timestamp(1000000) ...`.
    - `pull::an_exhausted_source_refuses_only_a_claim_and_the_refusal_changes_nothing` (`crates/libpachinko/tests/queue/pull.rs:395:5`): `left: Timestamp(100)` vs `right: Timestamp(0)`.
- **Deliberate breaks of held-time selection in `S102` (headed by `3c387de` plus `T55-2` test `P` in `crates/libpachinko/tests/queue/decay.rs`, with `crates/libpachinko/src/queue/expiry.rs` unchanged since `0134f39`; run with `cargo test` in VM because `just` is absent, and reverted cleanly):**
  - Break 1 (`crates/libpachinko/src/queue/expiry.rs`, `self.leases.due(self.clock.now())` in `tick_counting` instead of `now`): `cargo test --locked -p libpachinko --all-features --test queue a_tick_judges_due_lapses_and_decays_at_latest` -> exit `101`:
    - `expiry::a_tick_judges_due_lapses_and_decays_at_latest_not_a_backward_clock_reading` panicked at `crates/libpachinko/tests/queue/expiry.rs:999:5`: `assertion left == right failed` (`left: 0`, `right: 1`, `0` failed/`1` due at held time `100` not lapsed at backward `90`).
  - Break 2 (`crates/libpachinko/src/queue/expiry.rs`, `self.shed.decay(self.clock.now())` in `tick_counting` instead of `now`): `cargo test --locked -p libpachinko --all-features --test queue -- a_tick_judges_due_lapses_and_decays_at_latest_not_a_backward_clock_reading a_tick_with_a_stepping_clock_uses_one_held_time_for_all_decays` -> exit `101`:
    - `decay::a_tick_with_a_stepping_clock_uses_one_held_time_for_all_decays` panicked at `crates/libpachinko/tests/queue/decay.rs:296:5`: `assertion failed: queue.tick().is_empty()` (`decay` read `100` after `now()` read `99`).
    - `expiry::a_tick_judges_due_lapses_and_decays_at_latest_not_a_backward_clock_reading` panicked at `crates/libpachinko/tests/queue/expiry.rs:1005:5`: `assertion left == right failed` (`left: (0, 0)`, `right: (1, 1)`, neither shed queue drained at backward `90`).
- **Step 5 (`libpachinko`) changes:**
  - `Queue` (`crates/libpachinko/src/queue.rs`) holds `latest: Timestamp` (initialized `Timestamp::default()` = `0` ms), updated only via `advance_latest(&self.clock, &mut self.latest)`.
  - `Queue::publish` (`crates/libpachinko/src/queue/publish.rs`, `queue/pockets.rs`) passes a lazy closure so only `Supersede` (queued or deferred) and `DropStalePublish` read the clock and move `latest`; `EqualRank`, `Created`, `NewKey`, and `DeferBehindHeldVersion` leave `latest` alone.
  - `Queue::pull`, `ack`, `nack`, `renew`, `release` check preconditions, lease authorisation, active-id checks, record membership, mark compatibility, and `reserve_grant_seq()` before calling `advance_latest`.
  - `Leases` (`crates/libpachinko/src/queue/leases.rs`) indexes due expiries by `(Timestamp, u128, LeaseId)` using `Active.grant_seq: u128` and `Leases.next_grant_seq: u128`; `reserve_grant_seq()` uses `checked_add(1)` and rebases active sequences (`rebase_grant_sequences()`) at `u128::MAX` before any state mutation so active grant order never wraps or ties (unit test `reserving_a_grant_sequence_at_u128_max_rebases_without_wrapping_or_tying`).
  - `Queue::tick` (`crates/libpachinko/src/queue/expiry.rs`) advances `latest` first (`TickMovesTimeOn`), drains due leases earliest `expires_at` first then grant order, stamps each freed held version at `at`, drains due superseded records then dead letters with `expires_at <= at`, and returns `TickReport`.
  - `rg -n 'SystemTime|Instant' crates/libpachinko/src/` prints nothing.
- **Step 6 (`pachinko`) changes:**
  - Only `crates/pachinko/src/clock.rs` implements `Clock` / builds `SystemClock` (`serve.rs`, `actor.rs`, and `http.rs` needed no changes; `http.rs:516,524` and `serve.rs:518,530,532,696,784` use `Instant::now()`/`.elapsed()` solely for request timing, shutdown grace, and test deadlines; only `clock.rs:61` calls `SystemTime::now()`).
  - `SystemClock` holds `{ anchor: Timestamp, start: Instant }` and retains `#[derive(Clone, Copy, Debug, PartialEq, Eq)]` and `#[non_exhaustive]`.
  - `Clock::now` (`crates/pachinko/src/clock.rs:71-75`) verbatim:

    ```rust
    impl Clock for SystemClock {
        fn now(&self) -> Timestamp {
            at_elapsed(self.anchor, self.start.elapsed())
        }
    }
    ```

  - Doc comment (`crates/pachinko/src/clock.rs:23-30`) quotes decision 0026 Consequences (`"where the monotonic clock does not count a suspend a lease lasts its awake time and the stamps fall behind true time by the time suspended"`) and decision 0019 branch A (`"lease_ttl, plus up to one sweep interval, plus the application of the tick in progress and of the command the owner is applying"`).
  - Unit tests in `crates/pachinko/src/clock.rs:103-168`: `now_is_after_the_epoch_and_does_not_go_back`, `at_elapsed_adds_whole_milliseconds_to_anchor_and_saturates` (`1_000 + 250 ms = 1_250` and saturation), `a_time_before_the_epoch_has_no_timestamp_and_an_anchor_stands_apart_from_wall_time`, and (`T55-2` fix) `now_adds_elapsed_monotonic_time_to_anchor` (`start = Instant::now().checked_sub(Duration::from_secs(5))`, `anchor = 10_000 ms`, asserting `clock.now()` stays within `15_000..=20_000`).

### The double and its notes (step 7)

- **Commit `70a70b4` (`21` files under `double/`), pushed to `origin/ticket/t55-land-clock-model`, plus `T55-2` review updates.**
- **First value of `latest` (`None`):** `Snapshot.latest` starts at `None` (`Timestamp | None`), strictly below every integer reading (because `double` uses signed integer timestamps, `None` avoids putting `0` ahead of a negative first reading), and `Queue.__init__` reads no clock (`test_a_new_queue_is_empty_and_holds_its_config` in `double/tests/test_queue.py:80`). `test_only_supersede_and_drop_stale_publish_advance_the_latest_time` (`double/tests/test_publish.py:354-370`) exercises negative first reading `-50` and backward `-100` (`DropStalePublish` stamps `-50` then holds `-50`), and `test_the_base_snapshot_breaks_nothing` (`double/tests/test_invariants.py:65`) tests `latest=-1`.
- **Clock, tick, order and invariants (`double/pachinko_double/`):**
  - `_Now` in `double/pachinko_double/queue.py` holds `reading if self._latest is None else max(reading, self._latest)` per clock-reading outcome and writes `latest` only on commit; `Queue.tick()` reads the clock once, holds `at`, dispatches `Tick()` -> `TickMovesTimeOn`, then applies `expiry.due_lapses`, `decay.due_superseded`, and `decay.due_dead_letters`, returning `TickReport(lapsed, decayed_superseded, decayed_dead_letters)`.
  - `due_lapses` (`double/pachinko_double/expiry.py`) filters active leases `<= at` and sorts stably by `expires_at` over snapshot grant order; `due_superseded` and `due_dead_letters` (`double/pachinko_double/decay.py`) sort stably by `expires_at` over creation order. Because reachable `Queue` runs with fixed TTLs and non-decreasing `at` preserve `expires_at` order in creation order, `test_due_selectors_order_by_expires_at_then_creation_order` (`double/tests/test_decay.py:209`) pins `(expires_at, creation_order)` directly on a hand-built `Snapshot`.
  - Five `...NotAfterLatest` checks added to `invariants.py` with six controls in `double/tests/test_invariants.py:160-188`; scenarios `S098`–`S103` added (`101` scenarios total; `S101` in `double/tests/test_expiry.py:810-832` asserts `mark`, `nacked_at`, lease `expires_at`, and `latest` immediately after each ack, repeated ack, nack, and repeated nack); `DuplicateLeaseIdTest::test_a_claim_with_an_existing_lease_id_raises_defect_and_leaves_latest_alone` (`double/tests/test_pull.py:534-560`, `T55-2` fix `E`) grants at `100`, sets the clock to `500`, and checks a duplicate-id claim raises `Defect` and leaves `latest = 100`; `PartialTickTest` (`double/tests/test_expiry.py:952-990`, `T55-2` fix `A`) verifies a valid pre-tick corrupted state commits `TickMovesTimeOn` (`latest = 15`), `a` -> `QUEUED`, and the stale entry stays due when `b` rejects on `ExpiriesWithinLimit` (and keeps `a` leased when `due_lapses` order is reversed); `rg -n '<=\s*now$' double/tests/test_coverage.py` exits `1`.
- **Notes and diagrams under `double/`:**
  - `double/README.md`: updated for `101` scenarios, `38` invariants, `Timekeeping` / `Tick`, `Snapshot.latest`, `TickAppliesInOrder`, initial `latest = None`, and `FakeClock.reads`.
  - `double/SPEC-NOTES.md`: records 2026-12-08 answers (decision 0026) closing findings `9`, `10` (reworded in `T55-2` fix `I` with historical `#n28-a-refused-action-reads-no-clock-s085` note and `"leaves the latest time alone"` wording), and `13`'s time part and the clock parts of findings `2`, `6`, and `7`, and updates notes `N01`, `N28`, `N33`, `N34`, `N35`, `N37`.
  - Hand-edited `double/diagrams/{findings-notes.svg, ordering.svg, unreachable-answers.svg}` updated (`shed-order.svg` untouched).
- **Suite run:** `PACHINKO_DOUBLE_SUITE=recipe python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'` -> exit `0`, `Ran 296 tests in 0.865s`, `OK`.

### The catalog, the handbook and the decision notes (step 8)

- **Commit `338da8f` (`19` files), pushed to `origin/ticket/t55-land-clock-model`, plus `T55-2` review updates.**
- **Diagrams (`scripts/diagrams.py` and `docs/explanation/tick-order/`):** regenerated 6 SVGs (`backward-clock.svg`, `paired-shed.svg`, `partial-tick.svg`, `python-tick.svg`, `rust-tick.svg`, `tied-expiries.svg`) — negative/backward clock behavior is illustrated in `backward-clock.svg` and `docs/explanation/tick-order.md`, and `T55-2` fix `A` reworked the partial-tick corrupted-snapshot example and redrew `partial-tick.svg` via `python3 scripts/diagrams.py` (no `diagrams-equivalent` recipe exists in `Justfile`; verified only `partial-tick.svg` changed while `docs/decisions/0020/*` and the other 8 SVGs remained untouched).
- **Documentation, catalogs, READMEs, decisions, and changelog:**
  - `CHANGELOG.md`: adds `libpachinko` (`Queue.latest`, `Timekeeping`, `Snapshot.latest`, grant-order `tick`) and `pachinko` (anchored monotonic `SystemClock`) entries under `Unreleased`.
  - `crates/libpachinko/README.md` and `crates/pachinko/README.md`: updated for `latest`, tick order, and anchored monotonic `SystemClock`.
  - `docs/decisions/0019-service-runtime-tokio-and-http.md`: records anchored monotonic `SystemClock` overtaking `"Clock"` and the sleep/wall-jump reopen bullet while keeping `"Open question 8, closed with branch A"` counted on the service clock (`decision 0026`, `"Consequences"`). `docs/decisions/0020-pull-claim-and-expiry-tie-breaks.md` untouched (already specifies grant order).
  - `docs/decisions/0026-clock-model.md` and `docs/decisions/README.md`: record `"Landed, 2026-12-09."`.
  - `docs/explanation/architecture.md`, `docs/explanation/tick-order.md`, `docs/project/repository-map.md`, `docs/project/terminology.md` (`Latest time`, `Due`, `Tick`, `Outcome`), `docs/reference/api.md`, and `docs/reference/testing.md` (`101` scenarios, `38` invariants, `S085` updated, `S098`–`S103` added, walk description updated, `TickAppliesInOrder` scope clarified for `S102`/`S103` vs code-read decay order per `T55-2` fix `H`, and stale `Kept <= now` / `"latest reading it has seen"` / `"later than now"` phrasings fixed per `T55-2` fix `I`).
- **Local doc grep check:** `rg -n 'no order among|does not state an order|impl-choice' docs/explanation/tick-order.md docs/decisions/0019-service-runtime-tokio-and-http.md` and `` rg -n 'Kept <= now|latest reading it has seen|later than `now`|S085 says a changed mark' docs/explanation/ docs/reference/ double/ `` both exit `1`; `just check-docs` runs on the manager (`<<MANAGER: ...>>` below).

### The Quint model series' text (step 9)

- **Commit `8c4699c` (`8` files in `.scratch/quint-model/`), plus `T55-2` review updates (`README.md`, `QM09`, `QM11`, `QM12`).**
- **Dated rulings applied and quoted:**
  - `STOP 1` (maintainer, `2026-12-09`): Q1 `"QM09 (Recommended)"` (`QM09` owns `TickMovesTimeOn`, the five `...NotAfterLatest` invariants, and the four `Timekeeping` guarantees); Q2 `"Also QM07, QM08, QM10, QM13 (Recommended)"` (shared rule 4 updated in `README.md`, `QM09`, `QM11`, `QM12`, plus `QM07`, `QM08`, `QM10`, `QM13`; zero closed/`done` tickets touched).
  - `T55-1` Sol finding B3 ruling (maintainer, `2026-12-09`): `"Open point in QM09 (Recommended)"` — added Open point in `.scratch/quint-model/QM09-clock-timestamps-decay.md` naming the conflict of standalone `lapse`, `decaySuperseded`, and `decayDeadLetter` against `"Time acts on the queue only in a tick"` and `TickDrains`, listing all affected `QM09` sections (`The lapse, the decays and tick` actions, `TickIsItsStages`, `Mutants`, `Steps 4–5`), and noting `docs/decisions/0022-quint-model-of-the-queue.md` points to tick-only stages by default without redesigning.
- **Untouched copies that now differ from `.scratch/quint-model/README.md`:** `QM06`, `QM17`, `QM20`, `QM21`, `QM22` (plus done/closed tickets), and `QM23`, which the closing merge brought in (step 10).
- **Rewritten sentences/blocks listed by file and opening words of the replaced text:**
  - `.scratch/quint-model/QM07-deferral.md`, `.scratch/quint-model/QM08-untimed-lapse-and-parking.md`, `.scratch/quint-model/QM10-rust-replay.md`, `.scratch/quint-model/QM13-inductive-exclusivity.md`: shared rule 4 only (replaced `"nothing and leaves fired empty; from QM09, advance moves clock without touching now..."` and `"move only the clock. No guard and no property..."`).
  - `.scratch/quint-model/README.md`: replaced `` `docs/specs/pachinko.allium` decides what the queue does: 32 ``; `"The clock, the timestamps, the TTLs and"`; `"empty the state equals prev and answer..."` (and `"after a tick that finds nothing..."`, `"says and everything else is equal"`, `"is equal too"`); `"| How the clock moves, against whatever"`; `T41 -> T42 ->` dependency diagram and `"- **QM09's last blocker has no id"`; `"- **QM11 also needs the Rust"`; `"| QM09 | now, every timestamp,"`; `"Each of the 32 rules, 35 invariants"`; `"| QM09 | 2 | 9 |"` and `"| Total | 32 | 35 |"`; `"| QM09 | SupersededRecordDecays, DeadLetterDecays |"`; `"- QM09 adds the timestamps to"` and `"completes FiredMatchesGuards and UnansweredStepChangesNothing"`; `"| QM09 | NackedHasItsTime, OnlyNackedHasNackTime, ..."` and `"| QM09 | ExpiryRecoversWithinTtl, as safety"`; shared rule 4 (`"nothing and leaves fired empty; from QM09, ..."`); `"| T42 | Explores the clock model,"` and `"Only QM09 and QM11 are blocked by"`. (`T55-2` fix `B` aligned the fourteen `at`-taking rule names — `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays` + 11 action rules + `TickMovesTimeOn`, with the three expiry rules consuming `LeaseLapsed(lease, at)`.)
  - `.scratch/quint-model/QM09-clock-timestamps-decay.md`: added Sol finding B3 Open point (`"Standalone lapse, decaySuperseded, and decayDeadLetter actions..."`, `2026-12-09`) and Context pointer, and replaced `` **`T42` in `depends_on` is a placeholder.** ``; `"After QM08 the model in quint/pachinko.qnt"`; `` **The counts in this ticket are today's.** ``; `"This ticket adds the clock: now, every"`; `"**The ticket cannot say today how the"`; `"- tickets/T41-tick-order-investigation.md investigates..."`; `"So step 2 reads the specification"`; `"The model has a clock that moves"`; summary table (`| Rules | SupersededRecordDecays, DeadLetterDecays |`, `| Invariants | ... |`, `| Guarantees | ... |`); `"These are proposals."`; `"The acceptance criteria, Verification, the README's row"`; `"This is the README's design point"`; `"- **The row is chosen by what time**..."` (including both two-value rows and one-value row, initial `now`, `"never negative, and advance(millis)..."`, `"- **So a step can change..."`); `"- **lapse(lease) keeps its place**"`; `"- **tick is one action, ..."`; `"- **How it is shown..."`; `"- **The order inside a tick**"`; `"- **If the Allium makes..."`; `"- **What answer holds after..."`; `"- **A whole tick.** ..."`; `"- **The Rust's order**"`; `"- **A clock QM11 can..."`; `"- **Which steps move now.**"`; `ExpiryRecoversWithinTtl` fragments (`"the state: its expires_at in prev..."`, `"Renew, the lease concerned has..."`, `"| Sentence of the guarantee |..."`); mutants table & notes (`pachinko_walk, with the clock`, `| quint/mutants/qm09-* |...`, `"clock move after advance..."`, `"| C | On pachinko_zero_ttl"`, `"| F | Every witness"`); shared rule 4 (`"nothing and leaves fired empty..."`); Files touched rows (`| quint/pachinko.qnt |...` through `| .scratch/quint-model/QM*.md |...`); Steps `1. Worktree and baseline.` through `5. Green.` (`"- tick, its stages..."`, `"Allium at the base does not say?"`, `"- Can tick do anything..."`, `"Then stop for the maintainer's ruling..."`, `"Canary violated..."`, `"- TickIsItsStages passes..."`, `"nothing but the clock differs..."`, `"- Under either two-value row..."`); Verification `for rule`/`for name` loops; and Open points (`"- **The specification ticket's id.**"`, `"- **A step that moves the clock..."`, `"effect compare expires_at with..."`, `"- **The Rust and a refused publish.**"`). (`T55-2` fixes `B` and `Q` listed `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays` + 11 action rules taking `at`, with the three expiry rules consuming `LeaseLapsed(lease, at)`, and changed `A held two-value clock` so `0` ms initial `latest` is `QM09`'s recommendation while `T47` owns the specification's first value, rather than attributing it to decision 0026.)
  - `.scratch/quint-model/QM11-replay-lapses-and-time.md`: replaced `"What the Allium says, read at..."`, `"lease whose expires_at has passed..."`, `"decayDeadLetter(entry) each decay one..."`, `"**One more blocker, with no id..."`, `"**One instance.** Every fixture comes..."`, `"decay, with a witness trace..."`, `"and its two single-entry decay steps..."`, `"model's tick, provided the tick..."`, `"If any of the three differs..."`, `"Under all three advance(millis)..."`, `"nacked_at, a dead letter's expires_at..."`, `"state i with lapsed:..."`, `"3. the state after the tick..."`, `"is empty and nothing but..."`, `"- **Seven more witness traces.**..."`, Claims (`| A | The tick...`, `| F | A witness...`), Non-goals (`"- No replay of a negative..."`, `"- No choice of the order..."`), shared rule 4 (`"nothing and leaves fired empty..."`), Files touched (`scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `double/tests/test_replay.py`, `docs/decisions/0022-quint-model-of-the-queue.md`), Steps `1. Worktree and baseline.` through acceptance bullets (`"the model at base..."`, `"Write ai_tmp/qm11/plan.md:..."`, `"- Does any fixture step..."`, `"run's return value..."`, `"- where lapsed is compared..."`, `"and a negative advance under one..."`, `"lapse, no decaySuperseded..."`, `"- The fixture holds a witness..."`, `"- The order of lapses due..."`), and Open points (`"- **The order of lapses due..."`). Also added a note linking the tick-only vs standalone-action Open point in `.scratch/quint-model/QM09-clock-timestamps-decay.md`. (`T55-2` fixes `C`, `J`, `K` reconciled `eight` witness + `one` `tick_lapses_two` = `nine` runs, made standalone lapse/decay steps conditional on `QM09`'s Open point, and stated the pre-read / post-read comparison rule for `model.latest` vs Rust `Timestamp::default()` before the first clock-reading step.)
  - `.scratch/quint-model/QM12-double-replay.md`: replaced `"tick add to one shed queue..."`, `"shed_at and expires_at of a superseded..."`, `"and nothing decays. The timestamps are..."`, `"never moved. The timestamps leave..."`, `"value that is not negative..."`, `"Which value of the model is..."`, `"What the double does with its..."`, `"What a tick answers. Queue.tick()..."`, shared rule 4 (`"nothing and leaves fired empty..."`), `"the base: how the double reads..."`, `"holds now, which of QM09's three..."`, `"A mismatch, met in step 5..."`, `"None, no test can tell..."` / `"Which lapse runs first in a..."` and `"- **The double has no latest instant.**"`, closing `"The double has no latest instant"` Open point (`2026-12-09`) and leaving `"Which lapse runs first in a tick"` closed per `TickAppliesInOrder`. (`T55-2` fix `C` specified comparing `Snapshot.latest is None` before the first clock-reading rule fires vs `snapshot.latest == model.latest` from the first clock-reading rule onward.)

### The closing merge, review T55-2 and Verification (step 10)

- **Merge and `T55-2` review:** manager merged `origin/quint-spec` (`fe3f5d3`, T54, T37, Quint post-T45 recount) at `3c387de` (resolving `CHANGELOG.md` and `QM09` conflicts and `MD004`/`MD031` lints) and ran `T55-2` review (Codex Sol, both lenses, no high findings); fixes `A`–`M` and `P`–`R` landed on `ticket/t55-land-clock-model`. (`just`, `markdownlint-cli2`, and `shellcheck` are absent in this VM; the manager runs `just` and doc/quint/semver/coverage gates locally.)
- **Local verification run after `T55-2` fixes (on `3c387de` working tree):**
  - `cargo fmt --check`: exit `0`.
  - `cargo clippy --locked --workspace --all-targets --all-features -- -D warnings`: exit `0`.
  - `cargo test --locked --workspace --all-features`: exit `0` (`libpachinko`: `36` unit + `130` `tests/queue` + `1` `records_contract` + `0` `testing_feature`; `pachinko`: `80` unit + `15` `batch_publish` + `8` `binary` + `29` `http`; doctests: `106` + `4` `libpachinko`, `26` `pachinko`; `0` failed, `0` ignored).
  - `cargo test --locked --doc --workspace --all-features`: exit `0` (`136` doctests passed).
  - `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps --locked --workspace --all-features`: exit `0`.
  - `bash scripts/check-effects.sh`: exit `0` (`effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs; effects: the fixture trips every ban exactly once, and pachinko trips none.`).
  - `PACHINKO_DOUBLE_SUITE=recipe python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: exit `0` (`Ran 296 tests in 0.865s`, `OK`).
  - `python3 scripts/diagrams.py`: exit `0` (`docs/explanation/tick-order/partial-tick.svg` only diagram modified).
  - Local grep and lint controls: bare `now` in `docs/specs/pachinko.allium` exit `1`; positive `allium` clock/rule/invariant/surface/guarantee grep matches all landed items; zero `SystemTime`/`Instant` in `crates/libpachinko/src/`; only `crates/pachinko/src/clock.rs` constructs `SystemClock` / calls `SystemTime::now()`; zero `<= now$` in `double/tests/test_coverage.py`; zero stale `no order among|does not state an order|impl-choice` in `docs/explanation/tick-order.md` or `docs/decisions/0019-service-runtime-tokio-and-http.md`; zero stale `` Kept <= now|latest reading it has seen|later than `now`|S085 says a changed mark `` under `docs/explanation/`, `docs/reference/`, or `double/`; zero changes to `Cargo.toml`, `Cargo.lock`, or `crates/*/Cargo.toml` since `1fe682d`.

- **Reviews, both checkpoints.** Run by the manager (Claude Opus 5.5) with Codex Sol, `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only`, in place of the model `CONVENTIONS.md` §14 prints, as this ticket's Steps say. Two lenses each, conformance and breakage, briefed with the ticket, §11, §13 and §14 and the diff, not the hand-back's conclusions. Neither checkpoint had a valid high finding, so neither ran a second round. Triage was the manager's, who is neither reviewer nor builder; the verdicts are in the gitignored `ai_tmp/review/T55-1/verdicts.md` and `ai_tmp/review/T55-2/verdicts.md`. Neither run hit a usage limit.
  - `T55-1`, at `3f9a6a4`: ten findings, all valid (two medium on the hand-back's planner lists and the walk's grant order, one medium for `just verify-quint` pending, the rest low), and one question, B3, which the maintainer ruled (above). Fixed in `2a6313a` and the step 4 to 7 commits; `verify-quint` ran at `3f9a6a4`.
  - `T55-2`, at `3c387de` against `fe3f5d3`: 25 findings across the two lenses, merged to 17 by the manager, all valid, none high. The builder fixed the code, test, document and Quint-series items in `703bb1d`; the manager fixed the Verification block in `7384f2f` (B4: a failed `git` lookup read as absence, pipelines whose exit hid a failed `git`, an unchecked final `git status`; the same two weaknesses `tickets/T37-review-command-and-ticket-shell.md`'s review passed to this lane, B5 and B6 there) and two code spans in this hand-back that broke `markdownlint` MD038. Handed back, not fixed: the Rust shed arrival counter, `u64` and saturating, can give two entries one key once it reaches `u64::MAX` (conformance-7). That predates this ticket, `docs/explanation/tick-order.md` records it, and it needs 2^64 arrivals; it is under Open points.
- **The closing merge.** `git fetch origin` found `origin/quint-spec` at `fe3f5d3`, which brought in T54 (`tickets/T54-reject-unknown-fields.md`), T37 and the Quint series' post-T45 recount, with the new `.scratch/quint-model/QM23-two-lease-mutant-on-walk.md`. Merged at `3c387de`. Conflicts: `CHANGELOG.md`, both entries kept; QM09's Context, where the base's dated T45 note stays beside T55's note and the `T42` placeholder paragraph goes, as step 9 rules. The merge brought in no change to `quint/pachinko.qnt`, a mutant patch or `docs/specs/pachinko.allium`, so step 3 was not redone; and none of T39, T46, T47, T48, T50, T51, T52 or T53 had merged (each still `todo` or `deferred`), so no "has merged first" branch was taken. The planner comparison rerun on the merged tree (below) shows the same seven lines and eight additions. QM23 arrived `todo` with shared rule 4 in its old words; the ruling named QM07, QM08, QM10 and QM13 alone, so QM23 joins QM06, QM17, QM20, QM21 and QM22 as a copy that now differs from the series README.
- **Gates at `3c387de`** (manager): `just check` exit `0`, ending `All checks passed and the worktree is unchanged.`; `just python-double` exit `0`; `just coverage` exit `0`, `TOTAL` lines `98.94%`; `just check-docs` exit `0`, `Validated 57 pages and 58 canonical topics.`; `just semver 1fe682d` exit `0`, `Summary no semver update required`.
- **Verification, at `7384f2f`** (manager, the block run as a script with `base_plan=ai_tmp/t55/base-plan.json`, the file saved at `1fe682d`; script exit `0`, 00:59 to 01:47 PST on 2026-12-10). Each result with its exit status, in the block's order:
  - Ruled patch: extracted, exit `0`; `357` lines with `+` or `-`, exit `0`; `git apply --check` exit `1`; `git apply --check -R` exit `0`, so the module holds the ruled text word for word and no hunk was carried by hand. `just check-specs` exit `0`, `just analyse-specs` exit `0`.
  - Planner: `just plan-spec pachinko` exit `0`; `232` lines of tagged ids, exit `0`; the base's plan `231` obligations, the landed module's `236`; `invariant.GrantedNotAfterLatest` on the landed list (exit `0`) and not on the base's (exit `1`). Gone or reclassified, the seven step 2 names and no other: `rule-failure.LeaseLapses.1 temporal`, `rule-success.DeadLetterDecays temporal`, `rule-success.LeaseLapses temporal`, `rule-success.SupersededRecordDecays temporal`, `temporal.DeadLetterDecays temporal`, `temporal.LeaseLapses temporal`, `temporal.SupersededRecordDecays temporal`, covered by "Held trigger stands (Recommended)" (2026-12-09) and T42's reading of the answer of 2026-12-08. Added: the five `invariant.<Name>` ids, `rule-success.TickMovesTimeOn external`, `surface-actor.Timekeeping -`, `surface-provides.Timekeeping -`, and the four reclassified ids with `external`.
  - Tags: a tagged id the planner does not print, none (exit `0`, nothing printed). A planned id no test tags: `entity-fields.Consumer`, `surface-actor.Consuming`, `surface-actor.Publishing` and `surface-actor.Timekeeping`, each named with its reason under step 2 above (the first three predate this ticket).
  - Positive controls on the module: `latest: Timestamp` at line 132 (1 line); `rule TickMovesTimeOn` at 1096 and `surface Timekeeping` at 1432 (2 lines); `4` guarantees; `5` invariants; `3` `when: LeaseLapsed(lease, at)`; `15` `let at = max(now, queue.latest)`; `15` `ensures: queue.latest = at`; `3` held triggers; `expires_at <= now$` none (exit `1`); `now` read (exit `0`); a bare `now` outside a comment, none (exit `1`, nothing printed).
  - Service clock: `SystemTime::now()` at `crates/pachinko/src/clock.rs:61`, where the clock is made, and no other line outside the test module; `Instant::now()`/`.elapsed()` match (exit `0`), `now` being `at_elapsed(self.anchor, self.start.elapsed())` at line 73. `just effects` exit `0`.
  - `just check-quint` exit `0`; `just --summary` exit `0`; `just verify-quint` exit `0`: `pachinko_walk: 36 properties hold for 5 steps, in 10 pass runs` and `quint: verified in 2840 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 39 runs, 1 receipt`.
  - `just python-double` exit `0`, `Ran 296 tests`, `OK`. `just test` exit `0`, `299 tests run: 299 passed, 0 skipped`, with `106`, `4` and `26` doctests passed. `just coverage` exit `0`, `TOTAL` lines `98.94%` (`4642` lines, `49` missed). `just semver` exit `0` against `fe3f5d3`, the merge base after the closing merge, `Summary no semver update required`. `just check-docs` exit `0`.
  - Handbook and notes: `# Tick order` found (exit `0`), `leaves ordering within` gone (exit `1`); the note `**Note, 2026-12-08.** [Decision 0026]` found at decision 0019 line 14 (exit `0`), `The code has not moved yet` gone (exit `1`); `SPEC_WHEN =` found at `double/tests/test_coverage.py:58` (exit `0`), `<= now$)` gone (exit `1`).
  - Scope: `git diff --name-only` of the branch lists `docs/specs/pachinko.allium` among its files (exit `0`); the manifest pattern finds `23` tracked manifests and lockfiles (exit `0`); the branch changed none (exit `1`, nothing printed).
  - `just check` exit `0`, ending `All checks passed and the worktree is unchanged.`; `git status --short printed nothing`.
- **Status.** `status: done` here and in T55's row of `tickets/README.md`, set by the manager on the clean T55-2 triage and the run above. Pushing the branch further and opening the pull request are each asked for separately.

## Open points

- **Handed back by review T55-2 (conformance-7), not fixed: the Rust shed arrival counter.** `crates/libpachinko/src/queue/shed.rs` keys each shed queue by `(expires_at, arrivals)` and advances `arrivals` with `saturating_add(1)`, so once it reaches `u64::MAX` two entries with one `expires_at` share a key and the second replaces the first; `TickDrains` and the report's counts would then miss one. It predates this ticket, `docs/explanation/tick-order.md` records it, and it needs 2^64 arrivals. A follow-up that widens the counter or refuses at the bound is the maintainer's to order.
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
- **For the maintainer at review: the clauses and the three wordings** that go a step
  past the rulings' words, listed under "The specification text" from the record's own
  list. This ticket lands them as the record gives them.
- **A reading the maintainer can overrule at review: the shape of the three time
  triggers.** The answer of 2026-12-08 gave a test and left the choice, and T42's
  hand-back records the reading that the ruled trigger stands. This ticket lands that
  shape, names the seven lines of the planner's comparison it costs (step 2) and
  retags three tests (step 4). If the maintainer overrules the reading, the record's
  patch changes and step 2 is taken up again from it.
- **Not asked of the maintainer:** whether `surface Timekeeping` gains a `facing`
  actor, and whether `LeaseLapses` restates the due test against `at` in a `requires`
  of its own. The record says the planner prints `surface-actor.Timekeeping` "with no
  actor to test", and that the second "would change the ruled text, and is the
  maintainer's". This ticket lands the ruled text, which has neither, and step 2 has
  an id with nothing to test named in the hand-back with its reason.
- **For the maintainer at T55-1, point (c):** an inference, that a stepped id timestamp
  leaves the latest time alone; and a reading no ruling covers, that a claim which
  fails after it read the clock leaves it alone too.
- **Answered on 2026-12-08, "State only (Recommended)":** an implementation may read
  its clock on the way to a refusal and discard the reading; the contract is that a
  refusal leaves the latest time alone. T52 and decision 0025 call the point T42's to
  state, and this ticket's hand-back tells them it is answered. How the Rust keeps a
  refused publish from moving the latest time, by reading later or by not keeping the
  reading, is left to the executor (step 5).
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
- **Not ruled:** the first value of `Queue.latest` in the module. It waits on the start
  rule (step 2's stop). The double needs a first value of its own on the day this
  ticket lands; that one is step 7's, and the hand-back names it.
- **Not found:** what draws the figures under `double/diagrams/`. `scripts/diagrams.py`
  names only the decision and tick-order diagrams. Step 7 looks again before it changes
  one, and says what to do if nothing does.
- **No test can see** the order of the Rust's decays, which reports counts (step 4).
- **Not on the tree this ticket was written on:** `quint/traces/`,
  `scripts/quint-traces.py`, the `just quint-traces` recipe and both replays. Step 3
  names them because the Quint model series adds them.
- **A sentence this ticket did not check:** whether `docs/explanation/tick-order.md`'s
  worked examples under a clock set back still describe the double once it holds the
  latest time. Step 8 reruns them.
