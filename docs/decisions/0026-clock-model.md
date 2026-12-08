---
title: "Decision 0026: The clock model"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_clock_model]
requires: []
---

# Decision 0026: The clock model

> **Status: proposed (2026-12-07), awaiting the maintainer's ruling under
> `tickets/T42-clock-model.md`.** The five rulings of 2026-11-24 below are decided.
> Everything under "Proposed" is a draft with its options, and nothing in it is chosen.
> This record changes no rule of the specification, no crate and no line of the double.

## Context

[`pachinko.allium`](../specs/pachinko.allium) reads `now` in seventeen of its rules and
never says what `now` is. It names no process that notices a due lease or a due shed
entry, it does not say that time cannot run back, and it does not say whether a rejected
action has a time at all. The Python double's notes, `double/SPEC-NOTES.md`, raised these
as findings 9, 10 and 13 (the time part) and as note N37 under finding 6; the notes are
N01, N28, N33, N35 and N37.

Four words are used below as the draft uses them:

- An **outcome** is one trigger that is processed, with every rule its chain reaches. A
  pull with its `HoldRecord` rules is one outcome, and so is a lapse with its expiry rule
  and its `Freed` rules. A rejected action is no outcome.
- A lease or a shed entry is **due** when its `expires_at` is at or before `now`.
- A **tick** is the process that applies the lapses and the decays.
- The **hold** is what the Rust library does today: its `now` is the clock's reading held
  at the latest reading so far, `now = max(reading, latest)`.

### The rulings (all 2026-11-24)

These are the maintainer's and are not reopened here.

1. **The specification models the clock** (finding 10, N28). The maintainer's reason: the
   clock is central to correct behaviour, so the specification should model it and so
   account for ordering anomalies. Time never runs back: `now` never decreases. A refusal
   does not advance it.
2. **`now` may repeat** (finding 13's time part, N01). Two events can share a timestamp.
   No rule depends on a resolution, and milliseconds is each implementation's choice.
3. **A tick drains** (finding 9, N33 and N35). One `now`; every due lapse; then every due
   decay; until nothing is due at that `now`. So an entry a lapse creates with a zero TTL
   decays in the same tick. Both implementations already do this.
4. **The clock source: anchored monotonic is the starting position.** The service reads
   the wall clock once at start, and from then on `now` is that anchor plus the monotonic
   time elapsed since: in Rust, `SystemTime` for the anchor and `Instant` for the elapsed
   time; in Python, `time.time_ns()` and `time.monotonic_ns()`. The specification states
   only that `now` never decreases, and names no source. The hold stays as a backstop.
   The maintainer prefers a monotonic clock to relying on the hold alone.
5. **The shape of the work.** One exploring ticket, `tickets/T42-clock-model.md`, drafts
   the specification, writes this record, stops for the maintainer's ruling, and then
   creates the tickets that update the specification, the double and the Rust.

"Starting position" in ruling 4 means the option the draft is built on and the others
are compared with. It is not yet the final choice of source.

On 2026-12-05 the maintainer deferred the four questions of
[Tick order](../explanation/tick-order.md) to this record
(`tickets/T41-tick-order-investigation.md`, "The maintainer's response"). They are asked
under [The order of work within a tick](#the-order-of-work-within-a-tick).

### What the two implementations do today

Read at `e3744d1`. The file and item behind each cell are in the hand-back notes of
`tickets/T42-clock-model.md`.

| | Rust library and service | Python double |
| --- | --- | --- |
| A latest time | `Queue` holds `latest`, and its `now` is `latest.max(clock.now())` | None. Nothing stops `now` from decreasing, and `FakeClock.set` accepts an earlier time |
| The real clock | `SystemClock` reads `SystemTime::now()` | None; `FakeClock` is its only clock |
| When the clock is read | At seven sites, each after the guards before it. A join and a pull that finds no pocket read none. A publish reads it before the rank is judged | At most once per outcome, and only when a rule reads `now` |
| A refused action | By reading the code, reads no clock on 23 of 25 refusal paths. A publish refused for an equal rank reads it and moves `latest`; so would a second, unreachable, return of `release` | By reading the code, reads no clock on any of its 20 refusal paths |
| An accepted publish that stamps nothing (a new pocket, a new key, a deferral) | Reads the clock and moves `latest` | Reads no clock |
| A tick with nothing due | Reads the clock and moves `latest` | Reads the clock; keeps nothing from it |
| A tick | One call with no error return: every due lapse, then one decay pass, at one `now`. It has no rollback | Each lapse and each decay is its own outcome at one `now`, checked against the invariants and committed as it goes |
| What a tick reports | The lapsed leases and two counts | The lapsed leases and the decayed entries |
| The ticker | Sleeps one sweep interval (`--sweep-ms`, default 1000) on tokio's clock, sends one tick and waits for the owner | None; a test calls `tick()` |

Three findings came out of this reading and are put to the maintainer with the open
points:

- **A publish refused for an equal rank moves the Rust's latest time**, against ruling 1.
  `Queue::publish` calls `self.now()` after the unknown-publisher guard and before the
  rank is judged. A temporary test showed it: with the clock at 100 a lease is granted;
  at 500 a publish is refused for an equal rank; with the clock set back to 100, a renew
  extends the lease from 500. The same test's controls showed that an unknown-publisher
  refusal does not move it and an accepted publish of a new key does. The service's
  batch publish reads the clock once for each row it processes, so a refused row moves
  it in the middle of a batch; an unknown publisher ends the batch at its first row,
  before any read. The library's walk model (`crates/libpachinko/tests/queue/walk.rs`)
  records today's behaviour on purpose: it counts any publish by a joined publisher as a
  clock read.
- **Only the mark conflict has a test that a refusal does not move the hold** in the
  Rust (S085). That test would also pass if a refusal read the clock and threw the
  reading away, so it shows where the hold stands and not that no clock was read. That
  the other refusals read no clock is shown by reading the code, because the testing
  snapshot does not hold `latest`. The double's S085 counts the clock's reads, and the
  double has such a count for seven of its twenty paths.
- **The two implementations disagree on which accepted outcomes read the clock**: the
  third and fifth rows above. Sub-point 1c under open point 1 asks which the
  specification wants.

## Decision

**Proposed, and awaiting the maintainer's ruling.** The five rulings above are the only
decisions in this record today. Each open point below gives its options and what each
costs. Where the draft text had to take one answer in order to be a text at all, the
point says which answer the base text takes and gives the other as replacement text. The
base text takes, at each point, the answer that adds no rule, no state and no surface
beyond its own variant; that is a way to pick a text to check, not a recommendation.

### Open point 1: where "`now` never decreases" lives

Rulings 1 and 4 word this differently. Form (a) is the sketch the maintainer selected
when ruling on finding 10. The sketch fixed no wording, and the maintainer left the final
choice to the draft and their ruling on it (`tickets/T42-clock-model.md`, "What the
rulings leave open"). The `requires`, the `ensures` and the invariants of the guarded
form below are that ticket's suggestion and not a ruling.

The Quint series already frames this point, and by another question than which form the
text is called. `.scratch/quint-model/QM09-clock-timestamps-decay.md`, "How the clock
moves", says "The row is chosen by what the landed rules do with a reading behind the
latest time", "not by which of T42's forms the text is called. Keeping the latest time as
state does not settle it." It has three rows: the Allium keeps the latest time and holds
such a reading; it keeps the latest time and refuses it; or it only states that `now`
never decreases. `.scratch/quint-model/QM11-replay-lapses-and-time.md`, "Which `advance`
steps are replayed", says which backward steps of the clock the model's traces can then
be replayed over against the Rust. Those are tickets' designs and not rulings. They are
given here because the answer to this point selects among them. The four forms below are
therefore set out by what the rules do with a reading behind the latest time.

The two checked base variants are the two the ticket asked for: form (a) guarded and form
(b). Form (a) held and form (a) without the `requires` are alternates, checked under
[The draft](#the-draft). The held form was drafted after an outside adviser's read of the
Quint series. Elsewhere in this record "form (a)" with no other word means the guarded
form.

- **Form (a), held: the rules hold it.** An alternate. `Queue` gains `latest: Timestamp`.
  `now` is the clock's reading, and a reading can be earlier than one before it. Each of
  the fourteen rules that reads the clock takes `let at = max(now, queue.latest)`, stamps
  from `at` and ensures `queue.latest = at`. The three temporal triggers compare
  `expires_at` with `max(now, queue.latest)`. `LeaseLapsed` carries `at`, and the three
  expiry rules read it. No rule has a `requires` on time. The five invariants of the
  guarded form stay.
  - What it gives: the hold is in the specification. A reading behind the latest time is
    held at the latest time, and no action, lapse or decay is refused or held back for
    its time. "A refusal does not advance it" is a fact about state, and what scenario
    S085 probes can be said inside the module (see the last paragraph of this point). It
    is QM09's first row, "with a rule that moves the latest time on to the greater of the
    two": two values in the model, `clock` and `now`. Of that row QM11 says "That is what
    the Rust does, so a negative advance can be replayed", provided the model's steps
    that read the clock, its first `now` and its floor at 0 are the Rust's. The Rust
    holds today (`fn now` in `crates/libpachinko/src/queue.rs`).
  - What it costs, the text: fourteen rules gain the `let` and stamp from `at`, and
    `LeaseLapsed` carries `at`. `max` is a black box, as `min` already is in the module.
  - What it costs, the rulings' words: the specification's `now` is then a reading that
    may decrease, and what never decreases is the queue's time. Ruling 1's "`now` never
    decreases" and ruling 4's "The specification states only that `now` never decreases"
    would be restated, and the hold would move from an implementation's backstop into the
    module. That restatement is the maintainer's to make, not the draft's.
  - What it costs, the first value: `latest` needs one, as under the guarded form (below).
- **Form (a), guarded: the rules refuse it, read literally.** A base variant, and the
  ticket's sketch. `Queue` gains `latest: Timestamp`. Each of the seventeen rules that
  reads `now` gains `requires: now >= queue.latest` and `ensures: queue.latest = now`.
  Five invariants say that no stamp of a past event (`granted_at`, `ended_at`,
  `shed_at`, and `nacked_at` on a held record and on a dead letter) is later than
  `queue.latest`. An `expires_at` is a `now` plus a TTL and is later by design, so no
  invariant covers it.
  - What it gives: "a refusal does not advance it" becomes a fact about state, since a
    rejected action fires no rule and so leaves `queue.latest` alone. The bound on past
    stamps is an invariant a test can check after every outcome.
  - What it costs, the guards: seventeen `requires` that are meant never to fail. The
    draft says `now` is "the deployment's clock as the rules see it" and that it is never
    earlier than `queue.latest`, so each `requires` restates the clock and is labelled as
    the other restating `requires` of the module are (finding 6). That holds only if
    whatever hands a rule its `now` has already held it at the latest; the five
    invariants do not give it. Each guard also gives the double's rule tables one more
    answer that only a hand-built dispatch reaches, as N14, N26 and N37 describe for the
    others.
  - What it costs, a guard that does fail: the `requires` sits on the three temporal
    rules and the three expiry rules too. Allium's reference says of a failed
    precondition "For temporal/derived triggers: The rule simply does not fire; no error"
    and "For chained triggers: The chain stops; previous rules' effects still apply"
    (`allium-skill-reference/allium/language-reference.md`, "Preconditions (requires)").
    So a reader or a tool that feeds those rules a raw reading earlier than
    `queue.latest` holds back a due lapse or a due decay, and nothing reports it. An
    example: a lease is granted at 80 with `lease_ttl = 10`; a publish that supersedes at
    100 moves `queue.latest` to 100; the source then reads 90. The lease is due at 90,
    and `LeaseLapses` fed 90 does not fire; fed the held 100 it does. The lapse may be
    lost and not only delayed: the reference gives a temporal trigger "fire-once
    semantics" and says "Temporal triggers fire once when the condition becomes true", so
    a firing that the guard rejects at a raw 90 has no stated retry when the reading
    reaches 100, where the condition is still true and does not become true again. A
    chained expiry rule fed a `now` earlier than the one `LeaseLapses` wrote stops its
    chain, and that `queue.latest` stands with no lapse applied; the alternate in which
    `LeaseLapsed` carries the tick's `now` has no such guard. An action fed the raw
    reading is rejected for its time, which is the "wall clock with refusal" option and
    is not ruled. The draft therefore says in the Clock comment that the `requires` "is
    not a refusal", that "no lapse or decay is held back by it", and that "An
    implementation whose source can run back must not hand a rule the earlier reading."
    Those sentences are comments, and the checker reads only the `requires`.
  - What it costs, the Quint series: read as the rules stand, it is QM09's second row,
    the Allium "refuses a reading behind it", and QM09 says "This row is not complete, in
    two respects, and nothing here settles either." Properties the series has written
    say a step is answered whatever the clock reads, and with the clock behind they fail
    as written: `PublishAnsweredByOneRule`, `NeverRefusedForCapacity`,
    `MarksStandHoweverLeaseEnds` and its release variant. `TickIsItsStages` asks that
    nothing is due after a tick, and for a tick whose read is refused "the property has
    no case for it". QM09 edits no property to pass; it lists them and stops for a
    ruling. Under this row QM11 "replays forward advances only" (QM09, "What QM11 needs,
    either way"). The draft's comment that `now` "as the rules see it" is never behind
    the latest time does not change what the `requires` says to a tool that transcribes
    rules.
  - What it costs, the first value: `latest` has none until the module states the start
    of a deployment (below).
- **Form (a) without the `requires`: the rules neither hold it nor refuse it.** An
  alternate the drafting found. The field, the `ensures: queue.latest = now` and the five
  invariants stay; the seventeen guards go, and "`now` never decreases" is stated in the
  Clock comment as in form (b).
  - What it gives: the checkable bound on past stamps, with no guard that can hold back
    an action, a lapse or a decay.
  - What it costs: without the guard nothing in the rules stops `queue.latest` from
    moving back, so the five invariants hold only if no rule is handed a `now` earlier
    than the last. With a grant stamped 100, a renewal handed 90 sets `queue.latest` to
    90 and breaks `GrantedNotAfterLatest`. That condition is prose, as in form (b). It
    is none of QM09's three rows: the latest time is kept, and a reading behind it is
    neither held nor refused but written. QM09 says that when the Allium's lines decide
    for none of the rows it stops and asks. The first value is needed as under the
    guarded form.
- **Form (b): the specification only states it.** A base variant. A Clock comment says
  that an outcome's `now` is at or after the `now` of every outcome before it. No state,
  no guard and no invariant is added.
  - What it gives: the smallest change. Allium's own reference lists monotonicity, "the
    watermark never decreases", among the properties an invariant cannot express and
    sends it to prose (`allium-skill-reference/allium/language-reference.md`,
    "Recognising expressible invariants"). No rule gains a precondition, so nothing in
    the rules can hold back an action, a lapse or a decay for its time.
  - What it costs: nothing in the checked text carries the property. A test cites a
    comment, not a rule or an invariant. "A refusal does not advance it" is prose too:
    the draft words it as "the next outcome's `now` is bounded by the last outcome's,
    never by the time a rejected action arrived". Form (b) is a choice of where the
    specification states the property. It takes the hold out of no implementation:
    ruling 4 keeps the hold as a backstop with anchored monotonic, and open point 7 says
    where "wall clock with refusal" differs.
  - What it costs, the Quint series: it is QM09's third row, one value, on which a
    negative advance "is a step no rule answers and changes nothing". QM11 then replays
    forward advances only, and says of the Rust's hold that it "stays covered by
    `now_never_goes_back_when_the_clock_does` and by the proptest walk's backward
    advances".

**The first value of `latest`**, under each of the three forms that keep it. `Queue` has
none until the module states the start of a deployment, which the start rule of
`tickets/T47-start-rule-and-config-bounds.md` will do. The five invariants say nothing of
`latest` while the queue holds no lease and no entry, so they do not fix it. The drafts'
Queue comments say so. Under the guarded form the value must be at or before the first
`now` a rule reads, since a later one would hold back the first grant. Under the held
form a later one holds nothing back and is stamped in place of the reading. The Rust's
`latest` starts at `Timestamp`'s default, 0 (`crates/libpachinko/src/queue.rs`,
`Queue::new`), below every reading, while the library's walk starts its clock at 1,000
(`START` in `crates/libpachinko/tests/queue/walk.rs`). QM09 says what a first value at
the clock's start costs: "from 1,000, an advance by -50 and then the first step that
reads the clock leave the Rust's latest time at 950 and such a model's at 1,000", and
such a model "cannot be replayed over a negative advance". So a first value that is not
below every reading departs from the Rust at the first backward step.

**Sub-point 1c, found while drafting: which outcomes move the latest time under the forms
that keep it.** The ticket's sketch moves it in each rule that reads `now`, and the base
text does that. The other fifteen rules read no `now`. Six of them start an outcome of
their own: the two joins, `PublishIntoNewPocket`, `PublishNewKey`,
`DeferBehindHeldVersion` and `PullFindsNoPocket`; the rest are reached by a chain.
`tickets/T45-drop-joining.md` removes the two join rules, which leaves four. Under the
base text a publish into a new pocket leaves `queue.latest` alone, as a rejected action
does. Non-decrease is then stated over the rules that read `now`, in the draft's words
"the now of a rule that reads it is at or after the now of every such rule before it". An
outcome that reads none has no place in that order: it stamps nothing, and a rule after
it may read a `now` earlier than the time it was processed. The other answer is that
every outcome moves the latest time, and those rules gain the same `requires` and
`ensures`, or under the held form the same `let` and `ensures`. The difference shows only
when an implementation's clock source runs back, and then as which time the hold stands
at; [Consequences](#consequences) gives the case in which the Rust's stamps would differ
from today's. The two answers pull the Rust in opposite directions. Under the base
answer its three publishes that stamp nothing stop moving the hold. Under the other
answer it gains clock reads it does not have today: the comment on `Walk::now` in
`crates/libpachinko/tests/queue/walk.rs` says the queue reads its clock "never in a
refused lease action, a `NoPocketAvailable` pull, a join or an `Advance`". Form (b)
words non-decrease over outcomes and holds no state, so the module cannot tell the two
answers apart there; the answer still says whether an implementation's hold moves on
such an outcome. Open point 3 is the same question for a tick with nothing due.

**What the module can say of a reading no rule used.** Under the guarded form, the form
without the `requires` and form (b), the specification sees only the `now` a rule reads.
It cannot see a clock reading no rule used, so it cannot by itself require that an
implementation's hold stay where it was after a refusal. An implementation that keeps a
reading before it knows whether the action is accepted, as the Rust does today on a
publish refused for an equal rank, moves its hold on a refusal while no rule fires.
Scenario S085 shows where the hold stands by stepping outside the model: it sets the fake
clock back after the refusal and renews. Under those three forms that probe stays the
scenario catalog's job. Under the held form the module can say it. The hold is
`queue.latest`; a rejected action fires no rule and leaves it alone; and the next rule
takes the greater of its own reading and that. S085 is then a trace of the module: the
latest time is 100, an action is rejected while the clock reads 500, the clock reads 100
again, and a renewal takes `at = max(100, 100)` and extends the lease from 100.

### Open point 2: is a tick one outcome?

Two things are asked here.

**Whether an action may be processed inside a tick.** The draft says none is: "No action
is processed inside a tick". Ruling 3 needs less. It needs only that no action that
grants a lease or sheds an entry comes between the tick's lapses and its end: a pull
there could grant a lease that is due at once when `lease_ttl = 0`, and the tick would
then end with something due at its `now`. A join between two lapses grants nothing and
sheds nothing, and breaks no ruling. The stronger statement is what both implementations
do today when they are used serially: in the Rust one owner applies one call at a time,
and the double's `tick()` is one synchronous call, with no lock of its own. The statement
is the draft's own, and the maintainer's to confirm or to narrow to what ruling 3 needs.

**Whether the tick's lapses and decays are one outcome or several.**

- **Several outcomes (the base text).** Each lapse, with its expiry rule and its `Freed`
  rules, is one outcome, and each decay is one outcome, all at the tick's `now`. The
  invariants hold after each. This is what the module's three temporal rules already
  say, and what the double does: it checks its invariants and commits after each. A tick
  that stops between two outcomes leaves a valid state with the rest still due, and the
  next tick takes it. That holds only if each lapse is itself applied whole; a stop
  inside one lapse is covered by this answer no more than by the other. The Rust does not
  apply a lapse whole today: `lapse` ends the lease and clears its consumer before it
  calls the caller-supplied `PocketRecords::end_lease`, and moves the pocket out of
  leased only after that call returns, so a panic there, if it is caught, can leave a
  leased pocket with no active lease (`crates/libpachinko/src/queue/expiry.rs`, `lapse`;
  `crates/libpachinko/src/queue/pockets.rs`, `lapse`). The order of the lapses shows in
  which prefix was applied (Tick order, "A tick that stops partway"; that example needs a
  clock set back, which ruling 1 excludes).
- **One outcome.** The invariants hold after the whole tick, and a tick that stops
  partway leaves nothing applied. Neither implementation gives that today. The Rust
  applies a tick in one call with no error return, but it has no rollback: the same
  panic in `PocketRecords::end_lease`, after an earlier lapse, leaves that lapse applied.
  The double commits each outcome as it goes. So this answer asks the Rust either for a
  rollback or for a statement that a tick does not stop partway, and the double for one
  commit for the whole tick. It makes the lapse order invisible in failure. A durable
  store would have to apply any number of lease ends in one step; decision 0020 already
  lists "A durable store that cannot reconcile a held set at the lease's end as one step"
  as a reason to reopen. "The tick
  as rules", under [Alternates](#alternates), makes a tick one trigger chain, which the
  draft's convention calls one outcome. That alone is not all or nothing: Allium's
  reference keeps the effects of earlier rules when a chain stops, so that a tick which
  stops partway leaves nothing applied has to be said in prose there too.

Under a clock that never decreases, no lapse or decay of a valid state can break an
invariant, so the two answers differ only in what a failed or interrupted tick may leave
behind.

### Open point 3: does a tick with nothing due move time on?

- **No (the base text).** A tick that finds nothing due is no outcome, as a rejected
  action is none. Under form (a) it leaves `queue.latest` alone. The double reads its
  clock on such a tick and keeps no latest time, so nothing changes there. The Rust's
  `tick_counting` calls `self.now()` before it looks for anything due and keeps the
  reading; under this answer it would not keep the reading of an idle tick.
- **Yes.** Every tick is an outcome with a `now`, and the next outcome's `now` is at or
  after it. This is what the Rust does today. Under form (a) it needs a rule,
  `TickMovesTimeOn`, on a `Tick()` trigger, and the checker accepts that trigger only
  when a surface provides it, so it also needs the Timekeeping surface of open point 4.
  Under "the tick as rules" `Tick()` starts a chain whether or not anything is due, so
  every tick is an outcome. A `TickMovesTimeOn` rule makes an idle tick fire a rule, and
  the Quint series is written against an idle tick that fires none.
  `.scratch/quint-model/QM11-replay-lapses-and-time.md` says of a tick that "`fired` is
  empty exactly when `TickReport::is_empty()`", and `.scratch/quint-model/README.md`
  gives its `Rule` type "one variant for each Allium rule" and says "from QM09, `advance`
  and a `tick` with nothing due move only the clock". Under form (b), which holds no
  state, an idle tick that moves time is a sentence of the Clock comment and no rule.
  Under the held form the latest time is state, so an idle tick that moves it either
  fires such a rule or is said in the comment alone, with no rule that writes
  `queue.latest`.

QM09 leaves this point to the ruling. After a tick that finds nothing due, it says, "the
clock is what the landed Allium says of T42's open point 3; if it says nothing, that is a
ruling with no row, and step 2 stops".

The difference shows only when the clock source runs back after an idle tick. With the
hold at 100, an idle tick reads 200, the source then reads 150, and a pull is granted.
Under "no" the grant is stamped 150, earlier than the `now` of a tick that has already
ended. Under "yes" it is stamped 200, as the Rust stamps it today.

### Open point 4: what a tick reports, and where the tick is stated

Today no surface names the tick. The Rust's `TickReport` gives the lapsed leases and two
counts; the double's gives the lapsed leases and the decayed entries themselves (N33).

What it reports. The replacement sentences are under [The draft](#the-draft).

- **Not stated (the base text).** The module says "The module does not say what a tick
  reports", and each implementation keeps its own.
- **The lapsed leases and two counts**, as the Rust answers today. The double's report
  gives more than that: the entries, from which the counts follow.
- **The lapsed leases and the decayed entries**, as the double answers today. A test can
  then say which entry decayed. The Rust's `TickReport` would have to carry the entries,
  which it only counts today. `TickReport` is public unconditionally, while
  `SupersededRecord`, `DeadLetter` and `ShedReason` are exported only behind the
  `testing` feature (`crates/libpachinko/src/queue.rs`) until the ruling on open question
  2 lands, which is `tickets/T39-decide-q2-q6.md`, deferred. So this answer brings that
  export forward.

Where the tick is stated:

- **In the Clock comment only (the base text).** The three temporal rules keep their own
  `when:` clauses. That a tick has one `now`, that the lapses come before the decays,
  that the tick drains and that time acts "only in a tick" are sentences of the comment,
  and nothing in the rules or the checker holds a reader to them. A reader who follows
  only the rules could decay a zero-TTL entry between two ticks.
- **On a new surface.** A `surface Timekeeping` with no `facing` clause passes the
  checker. It can carry the tick's properties as named guarantees (`NowNeverDecreases`,
  `TickDrains`), a guarantee for the report, and the three temporal rules under
  `timeout:`, so that the decays are listed on a surface for the first time. Tests cite a
  guarantee by name, as they cite `HeldRecordsOldestFirst`. A guarantee is a comment
  under a name, and it binds the rules no more than the Clock comment does. In the
  drafted alternate `Consuming` keeps its `timeout: LeaseLapses`, so `LeaseLapses` is
  listed on two surfaces; moving it is a further choice. Two new named guarantees also
  oblige the Quint model, which by decision 0022 checks "Every invariant and every
  guarantee of the Allium the model has reached, as a property under its Allium name,
  transcribed whole". It is checked as an alternate under The draft.
- **In rules ("the tick as rules").** `Tick()` becomes a trigger that a
  `surface Timekeeping` provides. One rule answers it and emits `LeaseLapsed` with the
  tick's `now` for each active lease due, then `LapsesApplied` with the same `now`; a
  second rule answers `LapsesApplied` and removes every due entry. The three temporal
  rules and the `timeout:` clause of `Consuming` go. It is the only checked text in which
  rules, and not a comment, give the tick one `now` and keep the lapses and the decays
  out of everything but a tick. It does not bind the order. `LapsesApplied` is emitted by
  the same rule as the `LeaseLapsed`s and Allium 3 orders neither, so that the decays are
  read after every lapse's chain has finished, and with it that the tick drains, stay
  prose here as well. What it costs: three rule names disappear (`LeaseLapses`,
  `SupersededRecordDecays`, `DeadLetterDecays`), which the obligation tags of the Rust's
  tests, the double's rule tables and tests, both implementations' comments and the
  double's notes cite; a tick is one trigger chain, which the draft's convention calls
  one outcome, so several outcomes cannot be said (open point 2), and it is an outcome
  even when idle, which is open point 3's "yes"; and it needs the surface. It is checked
  as an alternate under The draft.
- **On the operator surface** that `tickets/T39-decide-q2-q6.md` will add for the shed
  queues. T39 is deferred until after the MVP, so this waits on it, and no text for it
  can be checked before that surface exists. That surface is read-only by T39's ruling,
  "nothing the operator does changes state", so it could carry a guarantee about the tick
  but not a `Tick()` the operator provides.

`tickets/T43-caller-contract.md` owns what pull, renew, ack, nack, publish and release
answer. What a tick reports is this record's.

### The order of work within a tick

Ruled: the lapses, then the decays. Not ruled, and deferred here from
[Tick order](../explanation/tick-order.md), which gives the worked examples and what
each option costs each implementation:

1. The primary order of the lapses of one tick: earliest `expires_at`, another key, or
   left open.
2. The tie-break at equal `expires_at`: grant order, lease id, pocket position, renewal
   order, or left open.
3. Whether the shed entries of several lease ends are ordered by lapse order, by another
   key, or not at all.
4. Whether the due decays keep the category order (superseded records, then dead
   letters), merge by deadline, or are left open, and the order within a category.

A fifth order is not among those four questions: which of two superseded records with
equal `shed_at`, or of two dead letters with equal `nacked_at`, is removed first for
capacity (`NeverRefusedForCapacity`). Tick order says under its third question that "A
capacity stamp tie still needs a decision if which entry survives matters". Nothing
reclaims for capacity today, so nothing observes it yet.

The Quint series is written against answers to some of these. They are tickets'
assumptions, set down before any ruling, and not rulings:

- The lapses. `.scratch/quint-model/QM09-clock-timestamps-decay.md` plans to walk "the
  due leases, by `expires_at` and then by grant" (its claim B), and gives the Rust's
  order as earliest `expires_at` first, then lease id.
  `.scratch/quint-model/QM11-replay-lapses-and-time.md`, "Design proposed", has three
  cases for what the landed Allium says. "It fixes earliest `expires_at` first and then
  the Rust's tie-break": the model's tick follows it. "It fixes another order. Then the
  Rust departs from the Allium", and QM11 stops. "It fixes none": the model takes the due
  lapses in any order and records the one it took, and the case "goes to the maintainer
  as an Open point, with the options written there and none chosen".
- The tie-break "lease id". The Quint model identifies a lease by its place in the order
  of grants; decision 0022 says its identity is "its index in the list, in the order of
  granting", and `quint/pachinko.qnt` says the same. So "lease id" in the model is grant
  order. A UUIDv7 id, which `tickets/T43-caller-contract.md` makes the lease id, is not:
  Tick order says "Two ids from one millisecond can then sort in either grant order."
- The shed entries. `.scratch/quint-model/README.md` says "The two shed queues are lists
  in creation order, not sets".
- The decays. QM09 says "The decays need no such choice": removing the due entries in any
  order leaves the same two lists, "so no order among decays shows in the state", and it
  shows only if a tick reports what it decayed, in order (open point 4). Within one
  queue, two of the candidate orders are one order under ruling 1. Tick order says "With
  a fixed TTL in each category and ordinary nondecreasing effective time, the insertion
  and expiry-then-arrival orders agree within each queue", and QM11 says the same of the
  model's creation order and the Rust's order, as "an argument, not a run". Those two
  answers to the order within a category differ only where one of those premises fails.

The base text says nothing on any of the five, as the module does today. Two things from
this record bear on them. Under open point 2's "several outcomes", a tick that stops
partway makes the lapse order visible. And the equal-timestamp check shows that equal
`shed_at` is routine, so question 3 and the capacity order meet ties often.

### Open point 5: the expiry rules' two guards (N37)

`LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront` and
`LeaseExpiryIdlesEmptyPocket` each repeat `requires: lease.status = active` and
`requires: lease.expires_at <= now` from `LeaseLapses`.

- **Restatements (the base text).** The drafted tick finds a lease due and applies its
  lapse in one outcome at one `now`, with no action between. The lease the expiry rule
  reads is then the lease `LeaseLapses` found, and neither guard can fail. Each is
  labelled, and the Lease expiry comment is rewritten: a late action succeeds because it
  is processed before the tick, not because a lapse stops at a guard. Both
  implementations work this way today. In the base text "one outcome at one `now`" is a
  sentence of the comments, and the expiry rules still read a `now` of their own. A
  stricter text is available: `LeaseLapsed` carries the tick's `now` as `at`, as `Freed`
  carries `ended_at`, and the expiry rules read `at` and no `now` of their own. It is
  checked as an alternate under The draft, and "the tick as rules" uses it too.
- **Guards.** The Lease expiry comment stands as it is: "the clock emits `LeaseLapsed`",
  the lapse is handled later in the stream, and it "stops at its guards" when a release
  or an extension was processed first. Noticing and applying are then two steps, and an
  action can come between them. The expiry rule then reads a later state than
  `LeaseLapses` did, at the same `now` or a later one: a release or a renewal at the
  timestamp of the notice makes the guards real with no second timestamp. Ruling 3 is
  already ruled, so this reading has to say where the notice, the application and the
  tick's end sit: a tick still ends with nothing due at its `now`. Two placements do
  that, and they are given with what each changes under
  [Open point 5, the other reading](#open-point-5-the-other-reading): the notice and the
  application both inside the tick, or the notice outside the tick, from a timer for each
  lease for example, and the tick as the step that applies. Which of the two is meant is
  the maintainer's to say.

The draft also labels the third guard of each expiry rule, `pocket.status = leased`, as
restating `UnleasedHasNoActiveLease`. It is the same restatement the maintainer had
labelled in `PullWithinLease` and the two Release rules on 2026-11-24, and it holds under
both readings.

### Open point 6: the lapse intent

See [The lapse intent](#the-lapse-intent). It is a gap between the maintainer's stated
intent and what is built, not a ruling.

### Open point 7: the source

See [The clock sources compared](#the-clock-sources-compared). Four things are asked:
whether anchored monotonic stands on that evidence; whether stamps must be calendar time;
whether the double gains a real clock or the Python pair of ruling 4 is recorded as
guidance only; and whether "wall clock with refusal" means what this record took it to
mean, that the action or tick that read an earlier time is refused or skipped.

Ruling 4 keeps the hold as a backstop with anchored monotonic: the `now` a rule sees is
the source's reading held at the latest. Under "wall clock with refusal" an earlier
reading is refused instead of held. Whether the refusal replaces the hold for that
reading, or a hold still stands behind it, is part of what the maintainer is asked about
that option, and the two differ. With the latest accepted time at 100, a reading of 90
and a lease due at 100, the hold runs the tick at 100 and the lease lapses; refusal skips
the tick and the lease stays active.

### Where decision 0019 is marked

Three passages of [decision 0019](0019-service-runtime-tokio-and-http.md) bear on this
record. A ruling overtakes each only so far as it changes what the passage says.

- **"Open question 8, closed with branch A".** Branch A and its recovery bound,
  `lease_ttl` plus up to one sweep interval plus the tick and the command in progress,
  stand unless the lapse intent is ruled in. The bound rests on a tick ending every
  lease due at its `now`. Open point 5's "guards" reading keeps the bound only in a
  placement that keeps that, as both placements given under "Open point 5, the other
  reading" do. "A tick samples `now` once" is reaffirmed by ruling 3. None of open points
  1 to 4 asks for a change to the paragraph.
- **"Clock".** "The real clock is `SystemTime` behind the queue's monotonic clamp"
  changes only if the source changes (open point 7). The clamp stays with anchored
  monotonic (ruling 4) and with the wall clock as it is read today; under "wall clock
  with refusal" it is part of what open point 7 asks. The paragraph's trade-off is that a
  backward step "stretches every active lease by the size of the step". What stands, for
  as long as the wall clock is the source, is narrower: a lease active at the step lives
  longer by up to the size of the step, and one already due at the held value still
  lapses at the first tick.
- **The last bullet of "What would reopen this"**: "A machine that sleeps, or a wall
  clock that steps, makes the clamp's stretched leases a problem: add the suspend-aware
  clock." It stands as written if the wall clock stays the source. Under a monotonic
  source a step of the wall clock no longer moves `now`, and what a sleeping machine does
  to a lease changes as [the suspend example](#a-worked-example-a-suspend) shows.

Decision 0019 is history and is not rewritten. Where a ruling overtakes a sentence of it,
the sentence is marked with a dated note, as decision 0020 was. Two places for the note
are open:

- **In the follow-up ticket that changes the code**, which `tickets/T42-clock-model.md`
  puts forward. Decision 0019 then stays true of the code until the code changes.
- **With this record**, when the ruling is recorded. The note then stands in decision
  0019 before the code it describes exists. Decision 0019's file is not among the Files
  touched of `tickets/T42-clock-model.md`, so this choice needs the maintainer to widen
  that ticket.

The follow-up of `tickets/T43-caller-contract.md`, for the lease id, and
`tickets/T45-drop-joining.md`, for the join routes, add notes to decision 0019 too.
Whichever lands later re-reads the notes the earlier ones added and undoes none.

## The lapse intent

Under finding 6 the maintainer stated an intent, in their words as recorded: a consumer
may keep renewing an expired lease so long as no other consumer has taken the pocket;
"there could potentially be some flaws there".

That is not what is built. The specification, decision 0019's branch A and both
implementations end an overdue lease at the next tick, whoever is or is not waiting, so a
late action succeeds only until that tick. The maintainer has not ruled that the
behaviour changes. This section works the intent out far enough to rule on, and chooses
nothing. "Takeover" below means a pull by a consumer with no lease that is given a pocket
whose lease is overdue.

Two tickets of the Quint series are written against today's behaviour and say what they
do if the intent has landed. `.scratch/quint-model/QM08-untimed-lapse-and-parking.md`
says "That is a different behaviour, not a different time", and stops at its step 2 to
ask. `.scratch/quint-model/QM09-clock-timestamps-decay.md` says "If that has landed, the
lapse, the fragments and the mutants below no longer fit", and stops to ask whether it is
rewritten first.

The examples share one setup. `lease_ttl` is 10, `max_consecutive_expiries` is 3, and a
tick comes every 1. Pocket A is at position 3, B at 7 and C at 9, all queued. At time 0
consumer c1 pulls, claims A under lease L1 with `expires_at = 10`, and then stalls.

| Time | Event | Today (branch A) | Under the intent |
| --- | --- | --- | --- |
| 10 | tick | L1 lapses: `ended_at = 10`, A is queued at position 3, its `consecutive_expiries` is 1 | Nothing: L1 is overdue and still active |
| 12 | c1 renews L1 | Rejected: L1 has ended | Succeeds: `expires_at = 22` |
| 12, instead | c2 pulls at 11, then c1 renews at 12 | c2 claims A at 11; the renew is rejected | Under point 1's "at the position it holds" or "before every queued pocket": c2 takes A over at 11, L1 ends with `ended_at = 11` and L2 is granted; the renew is rejected. Under "after every queued pocket": c2 is given B, and the renew succeeds |

### Point 1: where an overdue pocket stands among the claimable pockets

At time 11 c2, which has no lease, pulls. B and C are queued; A is leased and overdue.

- **At the position it holds.** c2 is given A, at position 3, ahead of B and C. In this
  example that is also the pocket c2 is given today, because the tick at 10 has already
  lapsed L1 and a lapse keeps the pocket's position (`LeaseExpiryKeepsPocketAtFront`). It
  is not always so. Take the ticks to come at 8 and 12 instead: today c2's pull at 11
  finds A still leased and is given B, and under this option it is given A. The holder
  keeps its lease until the next pull by a consumer with no lease reaches the pocket,
  which may be earlier or later than a tick would have been.
- **After every queued pocket.** c2 is given B. A stays with c1 until no queued pocket is
  left. The holder has the longest time to come back. If c1 is dead, A's records wait
  behind every pocket published later, with no bound while the queue is not empty.
- **Before every queued pocket.** The same as the first option whenever the overdue
  pocket is the front one. It differs when a queued pocket stands ahead of it: P at
  position 3 lapsed earlier and is queued, and Q at position 5 is leased and overdue.
  By position the pull is given P; under this option it is given Q.

### Point 2: when `consecutive_expiries` counts, and whether a pocket still parks

Take A to be a pocket that stops every consumer that claims it. Today each tick that
applies a lapse raises the count, and the third lapse parks A.

- **At the takeover.** c2 takes A over at 11 and the count is 1; c2 stalls and c3 takes
  it over at 25, count 2; c3 stalls and c4 pulls at 40. That is the third expiry, so A
  parks, and c4's pull goes on to the next claimable pocket, B, or finds none. A pocket
  still parks after three consumers in a row lose it. One pull can now end a lease, park
  a pocket and claim another. A takeover can also leave the pocket idle: when every
  record of the pocket is held and acked or nacked, nothing is deferred behind any of
  them, and the count stays below the parking threshold (`LeaseExpiryIdlesEmptyPocket`).
  At `max_consecutive_expiries = 1` such a pocket parks instead. Either way the pull must
  go on past it. With no other consumer pulling, the count never rises and the pocket
  never parks; that is point 3.
- **At `expires_at`.** Something must notice the moment, which is a tick, and the count
  would rise while the lease is still active. It needs a rule that counts once for each
  deadline, or a lease that stays overdue would be counted again at every tick and again
  at the takeover. A slow consumer that renews late three times would bring the count to
  the limit while it holds the lease, and `MarkedPocketHasNoExpiries`, which says a
  pocket with a marked record has a count of 0, would no longer hold.
- **Never.** No takeover counts, and nothing parks. `ExpiriesWithinLimit`, the parked
  state, `ReviveParkedPocket` and the closure of open question 7 (only a publish revives
  a parked pocket) would have nothing to act on, and a pocket that stops its consumers
  would pass from one to the next without end.

### Point 3: whether a dead consumer's records may stay held with no end

At time 0 c1 pulled three records of A: `k1`, `k2` and `k3`. A newer version of `k1` is
published while c1 holds it, and is deferred behind it. c1 acks `k1` at 2 and nacks `k2`
at 4. Each mark extends the lease, so L1's `expires_at` is 14. `k3` stays unsettled. c1
dies at time 5 and no other consumer pulls.

Today the first tick at or after 14 ends L1. `k2` becomes a dead letter, which decays at
the first tick at or after the lease's end plus `dead_letter_ttl`. `k1` is consumed and
its newer version is queued, `k3` is queued again, and A is queued.

Under the intent, with nothing else added, L1 stays active without end. `k2` never
becomes a dead letter, so an operator listing never shows it. The newer `k1` is never
pullable, `k3` stays held, and A is never queued. c1's id keeps an active lease, so a new
process that pulls under that id resumes L1 (`PullWithinLease`) and is handed A's queued
records but not `k3`, which is in the held set already. Today a lapse is the only end of
a dead consumer's lease, and a lease's end is the only time those three things happen.

- **Accept it.** Recovery needs a second consumer that pulls. A deployment with one
  consumer gains what the intent is for: a consumer that stalls and comes back alone
  loses nothing.
- **Keep a hard bound.** A tick still ends a lease that is overdue by more than a second
  bound, a new config value. The intent holds inside the bound and today's behaviour
  after it. This keeps `LeaseLapses` as a temporal rule with a later deadline.

### Point 4: the revision of decision 0019

Branch A says a late action succeeds until the owner applies the lapse, and gives the
recovery after a dead consumer as `lease_ttl`, plus up to one sweep interval, plus the
tick and the command in progress. Under the intent:

- the late action succeeds until another consumer's pull takes the pocket over. With the
  hard bound of point 3 kept, it succeeds until that pull or the tick that ends the lease
  at the bound, whichever is processed first;
- the recovery bound becomes `lease_ttl` plus the wait for the next pull by a consumer
  with no lease that reaches the pocket. Under "at the position it holds" that is the
  next such pull when the pocket is at the front. Under "after every queued pocket" it
  has no bound while the queue is not empty. With no hard bound and no second consumer it
  has no bound at all;
- with the hard bound kept, a tick still ends a lease that is overdue by more than the
  bound, with or without a second consumer, and recovery comes at the earlier of the
  takeover and that tick: at the latest `lease_ttl`, plus the bound, plus up to one sweep
  interval, plus the tick and the command in progress. In point 3's example with a bound
  of 5, the tick at 20 ends L1 with no second consumer, and a renewal at 21 is rejected;
- "A tick samples `now` once, so a lease that expires during a long tick waits for the
  next one" no longer concerns leases, since no tick lapses one, unless the hard bound of
  point 3 is kept;
- scenarios S066 and S067, tagged `decision:0019`, pin both orders of a late action and a
  lapse. The lapse in them becomes the other consumer's pull.

### Where the intent collides with the module's text

| Text | Collision |
| --- | --- |
| The Config comment, closing open question 5 (2026-11-23): "It is a liveness timeout: a live consumer renews, and a deployment that wants fast recovery after a consumer dies sets a short lease_ttl" | `lease_ttl` would no longer be when a lease ends. It would be when another consumer may take the pocket. Fast recovery would then also need another consumer that pulls. A conflict with a closed question, reported as such. |
| The Open Questions comment: question 8 "was closed by decision 0019" | The intent replaces branch A, so it reopens a closed question. Reported as such. |
| `ExpiryRecoversWithinTtl` | "loses its lease when the lapse is processed: lease_ttl after the last of them, plus the delay before the lapse is processed" would become "may lose its lease to another consumer's pull from then on". |
| `OneActiveLeasePerConsumer`, `OneActiveLeasePerPocket` | Both still hold after each outcome, if the takeover ends the old lease and grants the new one in one outcome. A dead consumer keeps its one active lease until a takeover. |
| The Lease end comment: "A lease ends by release or by lapse" | A lapse would be applied inside another consumer's pull. The `Freed` rules are unchanged: they read the mark and `ended_at`, and `ended_at` would be the takeover's `now`. |
| The draft's Clock comment: "no action lapses a lease" | False under the intent: a pull would. A tick would then apply the decays, and the lapses only under point 3's hard bound. |

### The rules that would change, as a sketch

Not drafted as the specification's text, and not checked.

- `PullClaimsFrontPocket` would choose among the queued pockets and the leased pockets
  whose lease is overdue, in the order point 1 settles.
- A new rule would answer a pull that chose an overdue pocket: it emits `LeaseLapsed` for
  that lease, the three expiry rules answer as today, and the pull then claims the pocket
  if it is queued, or goes on to the next when the lapse parked or idled it.
- `LeaseLapses` would lose its temporal trigger, or keep one with the later deadline of
  point 3, and the `timeout:` clause of `Consuming` would follow it.
- The Lease expiry comment, the Config comment's sentence on `lease_ttl`, the Open
  Questions comment on question 8 and `ExpiryRecoversWithinTtl` would be reworded.

### Flaws to weigh

The maintainer expected some. These came out of the worked examples.

- With no hard bound, a dead consumer's nacked and acked records are held without end
  when nobody else pulls (point 3).
- Under "after every queued pocket", a dead consumer's pocket can starve.
- A takeover that parks or idles the pocket makes one pull do several things, and the
  pull's answer must still be one pocket or none.
- With `lease_ttl = 0` every lease is overdue as soon as it is granted, so its pocket is
  eligible for takeover at once. Whether the next pull by another consumer takes it
  depends on point 1. Today a zero `lease_ttl` lapses at the next tick.
- Under the first and third options of point 1, an overdue pocket at the front is taken
  by the next pull of a consumer with no lease. That pull may come before or after the
  tick that would have lapsed the lease today, so the same calls can serve the pockets in
  another order (point 1's second example).

## The clock sources compared

Four sources were weighed when ruling 4 was made. This section fills the comparison from
documentation read on 2026-12-07, at the versions the repository pins: Rust 1.99.1
(`rust-toolchain.toml`), Python 3.14 (`pyproject.toml`; the page read documents 3.14.10)
and tokio 1.54.1 (`Cargo.lock`, read from the registry copy of its source). A cell that
says "silent" means the listed documentation does not say; nothing was filled in from
general knowledge. "By chain" means the cell joins two quotes with an inference, which the
cell names. PEP 418 is from 2012 and describes Linux 3.0, Mac OS 10.6 and Windows Seven;
where it is the only source, the cell says so. Two sources outside the list
`tickets/T42-clock-model.md` gave were read to close two gaps, and are labelled as outside
it. The quote ids are not contiguous: only the quotes the comparison rests on are kept
here.

Each web page and manual page was saved and reduced to text: one paragraph, heading, list
item or table row to a line, with a table cell written as `| cell` and inline markup
dropped. The quotes are lines of that text; the tokio and repository quotes are lines of
the files. In a quote, a line that holds only `[...]` marks source lines left out. A
script checked every other line of every quote below against the saved text or the file:
each is one whole line of it, the lines of a quote stand in the source's order, and they
are adjacent in the source wherever no `[...]` stands between them. Q42's page was saved
as one running line, so Q42 is checked as a run of that line that begins at a clock's
name and ends at a full stop.

### The quotes

**Q1** Rust std 1.99.1, `std::time::Instant`,
`https://doc.rust-lang.org/1.99.1/std/time/struct.Instant.html`:

> ```text
> A measurement of a monotonically nondecreasing clock. Opaque and useful only with Duration.
> Instants are always guaranteed, barring platform bugs, to be no less than any previously measured instant when created, and are often useful for tasks such as measuring benchmarks or timing how long an operation takes.
> ```

**Q2** The same page:

> ```text
> Note, however, that instants are not guaranteed to be steady. In other words, each tick of the underlying clock might not be the same length (e.g. some seconds may be longer than others). An instant may jump forwards or experience time dilation (slow down or speed up), but it will never go backwards. As part of this non-guarantee it is also not specified whether system suspends count as elapsed time or not. The behavior varies across platforms and Rust versions.
> ```

**Q28** The same page, "Underlying System calls" (the page has no row named Linux; that
Linux falls under UNIX is this record's inference):

> ```text
> §Underlying System calls
> The following system calls are currently being used by now() to find out the current time:
> | Platform | System call
> | SGX | insecure_time usercall. More information on timekeeping in SGX
> | UNIX | clock_gettime with CLOCK_MONOTONIC
> | WASI | clock_gettime with CLOCK_MONOTONIC
> | Darwin | clock_gettime with CLOCK_UPTIME_RAW
> | VXWorks | clock_gettime with CLOCK_MONOTONIC
> | SOLID | get_tim
> | Windows | QueryPerformanceCounter
> Disclaimer: These system calls might change over time.
> ```

**Q60** The same page:

> ```text
> Instants are opaque types that can only be compared to one another. There is no method to get “the number of seconds” from an instant. Instead, it only allows measuring the duration between two instants (or comparing two instants).
> ```

**Q5** Rust std 1.99.1, `std::time::SystemTime`,
`https://doc.rust-lang.org/1.99.1/std/time/struct.SystemTime.html`:

> ```text
> A measurement of the system clock, useful for talking to external entities like the file system or other processes.
> Distinct from the Instant type, this time measurement is not monotonic. This means that you can save a file to the file system, then save another file to the file system, and the second file has a SystemTime measurement earlier than the first. In other words, an operation that happens after another operation in real time may have an earlier SystemTime!
> Consequently, comparing two SystemTime instances to learn about the duration between them returns a Result instead of an infallible Duration to indicate that this sort of time drift may happen and needs to be handled.
> ```

**Q15** The same page, `duration_since`:

> ```text
> pub fn duration_since( &self, earlier: SystemTime, ) -> Result<Duration, SystemTimeError>
> [...]
> This function may fail because measurements taken earlier are not guaranteed to always be before later measurements (due to anomalies such as the system clock being adjusted either forwards or backwards). Instant can be used to measure elapsed time without this risk of failure.
> [...]
> Returns an Err if earlier is later than self, and the error contains how far from self the time is.
> ```

**Q29** The same page, "Underlying System calls":

> ```text
> The following system calls are currently being used by now() to find out the current time:
> | Platform | System call
> | SGX | insecure_time usercall. More information on timekeeping in SGX
> | UNIX | clock_gettime (Realtime Clock)
> | WASI | clock_gettime (Realtime Clock)
> | Darwin | clock_gettime (Realtime Clock)
> | VXWorks | clock_gettime (Realtime Clock)
> | SOLID | SOLID_RTC_ReadTime
> | Windows | GetSystemTimePreciseAsFileTime / GetSystemTimeAsFileTime
> Disclaimer: These system calls might change over time.
> ```

**Q6** Python 3.14.10, the `time` module, `https://docs.python.org/3.14/library/time.html`,
`time.monotonic()`; `time.monotonic_ns()` is "Similar to monotonic(), but return time as
nanoseconds":

> ```text
> time.monotonic() → float¶
> Return the value (in fractional seconds) of a monotonic clock, i.e. a clock that cannot go backwards. The clock is not affected by system clock updates. The reference point of the returned value is undefined, so that only the difference between the results of two calls is valid.
> ```

**Q30** The same page, the clock `time.monotonic()` reads:

> ```text
> Clock:
> On Windows, call QueryPerformanceCounter() and QueryPerformanceFrequency().
> On macOS, call mach_absolute_time() and mach_timebase_info().
> On HP-UX, call gethrtime().
> Call clock_gettime(CLOCK_HIGHRES) if available.
> Otherwise, call clock_gettime(CLOCK_MONOTONIC).
> [...]
> Changed in version 3.5: The function is now always available and the clock is now the same for all processes.
> Changed in version 3.10: On macOS, the clock is now the same for all processes.
> ```

**Q8** The same page, `time.time()`; `time.time_ns()` is "Similar to time() but returns
time as an integer number of nanoseconds since the epoch":

> ```text
> time.time() → float¶
> Return the time in seconds since the epoch as a floating-point number. The handling of leap seconds is platform dependent. On Windows and most Unix systems, the leap seconds are not counted towards the time in seconds since the epoch. This is commonly referred to as Unix time.
> Note that even though the time is always returned as a floating-point number, not all systems provide time with a better precision than 1 second. While this function normally returns non-decreasing values, it can return a lower value than a previous call if the system clock has been set back between the two calls.
> ```

**Q31** The same page, the clock `time.time()` reads:

> ```text
> Clock:
> On Windows, call GetSystemTimePreciseAsFileTime().
> Call clock_gettime(CLOCK_REALTIME) if available.
> Otherwise, call gettimeofday().
> [...]
> Changed in version 3.13: On Windows, calls GetSystemTimePreciseAsFileTime() instead of GetSystemTimeAsFileTime().
> ```

**Q32** The same page:

> ```text
> time.CLOCK_BOOTTIME¶
> Identical to CLOCK_MONOTONIC, except it also includes any time that the system is suspended.
> This allows applications to get a suspend-aware monotonic clock without having to deal with the complications of CLOCK_REALTIME, which may have discontinuities if the time is changed using settimeofday() or similar.
> Availability: Linux >= 2.6.39.
> ```

**Q33** The same page:

> ```text
> time.CLOCK_UPTIME_RAW¶
> Clock that increments monotonically, tracking the time since an arbitrary point, unaffected by frequency or time adjustments and not incremented while the system is asleep.
> Availability: macOS >= 10.12.
> ```

**Q10** The same page, `time.get_clock_info()`:

> ```text
> time.get_clock_info(name, /)¶
> [...]
> The result has the following attributes:
> adjustable: True if the clock can be set to jump forward or backward in time, False otherwise. Does not refer to gradual NTP rate adjustments.
> implementation: The name of the underlying C function used to get the clock value. Refer to Clock ID Constants for possible values.
> monotonic: True if the clock cannot go backward, False otherwise
> resolution: The resolution of the clock in seconds (float)
> ```

**Q20** PEP 418 (Final, created 26-Mar-2012 for Python 3.3),
`https://peps.python.org/pep-0418/`:

> ```text
> CLOCK_MONOTONIC and CLOCK_MONOTONIC_RAW represent monotonic time since some unspecified starting point. They cannot be set. The resolution can be read using clock_getres().
> [...]
> On Linux, NTP may adjust the CLOCK_MONOTONIC rate (slewed), but it cannot jump backward.
> ```

**Q35** PEP 418, the table "Monotonic Clocks":

> ```text
> Monotonic Clocks
> | Name | C Resolution | Adjusted | Include Sleep | Include Suspend
> | gethrtime() | 1 ns | No | Yes | Yes
> | CLOCK_HIGHRES | 1 ns | No | Yes | Yes
> | CLOCK_MONOTONIC | 1 ns | Slewed on Linux | Yes | No
> | CLOCK_MONOTONIC_COARSE | 1 ns | Slewed on Linux | Yes | No
> | CLOCK_MONOTONIC_RAW | 1 ns | No | Yes | No
> | CLOCK_BOOTTIME | 1 ns | ? | Yes | Yes
> | CLOCK_UPTIME | 1 ns | No | Yes | ?
> | mach_absolute_time() | 1 ns | No | Yes | No
> | QueryPerformanceCounter() | - | No | Yes | ?
> | GetTickCount[64]() | 1 ms | No | Yes | Yes
> | timeGetTime() | 1 ms | No | Yes | ?
> ```

**Q36** PEP 418:

> ```text
> Linux 2.6.39 and glibc 2.14 introduces a new clock: CLOCK_BOOTTIME. CLOCK_BOOTTIME is identical to CLOCK_MONOTONIC, except that it also includes any time spent in suspend. Read also Waking systems from suspend (March, 2011).
> CLOCK_MONOTONIC stops while the machine is suspended.
> ```

**Q22** PEP 418, on Windows' `QueryPerformanceCounter()`:

> ```text
> QueryPerformanceCounter() cannot be adjusted: SetSystemTimeAdjustment() only adjusts the system time.
> ```

**Q37** PEP 418, which contradicts the `mach_absolute_time()` row of its own table:

> ```text
> mach_absolute_time() stops during a sleep on a PowerPC CPU, but not on an Intel CPU: Different behaviour of mach_absolute_time() on i386/ppc.
> ```

**Q39** PEP 418, the table "System Time":

> ```text
> System Time
> | Name | C Resolution | Include Sleep | Include Suspend
> | CLOCK_REALTIME | 1 ns | Yes | Yes
> | CLOCK_REALTIME_COARSE | 1 ns | Yes | Yes
> | GetSystemTimeAsFileTime | 100 ns | Yes | Yes
> | gettimeofday() | 1 µs | Yes | Yes
> | ftime() | 1 ms | Yes | Yes
> | time() | 1 sec | Yes | Yes
> ```

**Q41** Outside the ticket's source list: the `clock_gettime(3)` manual page of the macOS
26.4 SDK, as `man 3 clock_gettime` prints it on a machine with that SDK:

> ```text
> CLOCK_REALTIME the system's real time (i.e. wall time) clock, expressed as the amount of time since the Epoch. This is the same as the value returned by gettimeofday(2).
> CLOCK_MONOTONIC clock that increments monotonically, tracking the time since an arbitrary point, and will continue to increment while the system is asleep.
> [...]
> CLOCK_UPTIME_RAW clock that increments monotonically, in the same manner as CLOCK_MONOTONIC_RAW, but that does not increment while the system is asleep. The returned value is identical to the result of mach_absolute_time() after the appropriate mach_timebase conversion is applied.
> ```

**Q42** Outside the ticket's source list: Linux man-pages 6.19, `clock_gettime(2)`,
`https://man7.org/linux/man-pages/man2/clock_gettime.2.html`:

> ```text
> CLOCK_MONOTONIC A nonsettable system-wide clock that represents monotonic time since—as described by POSIX—"some unspecified point in the past". On Linux, that point corresponds to the number of seconds that the system has been running since it was booted. The CLOCK_MONOTONIC clock is not affected by discontinuous jumps in the system time (e.g., if the system administrator manually changes the clock), but is affected by frequency adjustments. This clock does not count time that the system is suspended. All CLOCK_MONOTONIC variants guarantee that the time returned by consecutive calls will not go backwards, but successive calls may—depending on the architecture—return identical (not-increased) time values.
> ```

**Q46** tokio 1.54.1, the file `src/time/clock.rs` of the crate, read from the cargo
registry's copy of the version `Cargo.lock` pins:

> ```text
> //! Source of time abstraction.
> //!
> //! By default, `std::time::Instant::now()` is used. However, when the
> //! `test-util` feature flag is enabled, the values returned for `now()` are
> //! configurable.
>
> cfg_not_test_util! {
>     use crate::time::{Instant};
>
>     #[derive(Debug, Clone)]
>     pub(crate) struct Clock {}
>
>     pub(crate) fn now() -> Instant {
>         Instant::from_std(std::time::Instant::now())
>     }
> ```

**Q47** The same crate, `src/time/instant.rs`:

> ```text
>     pub fn now() -> Instant {
>         variant::now()
>     }
> [...]
> #[cfg(not(feature = "test-util"))]
> mod variant {
>     use super::Instant;
>
>     pub(super) fn now() -> Instant {
>         Instant::from_std(std::time::Instant::now())
>     }
> }
>
> #[cfg(feature = "test-util")]
> mod variant {
>     use super::Instant;
>
>     pub(super) fn now() -> Instant {
>         crate::time::clock::now()
>     }
> ```

**Q49** The same crate, `src/time/sleep.rs`:

> ```text
> pub fn sleep(duration: Duration) -> Sleep {
>     let deadline = Instant::now() + safe_delay(duration);
>     Sleep::new_timeout(deadline, trace::caller_location())
> }
> ```

**Q54** `Cargo.toml` at `e3744d1`, the features of tokio the workspace enables; no crate
manifest adds another:

> ```text
> tokio = { version = "1.54.1", features = [
>   "macros",
>   "net",
>   "rt-multi-thread",
>   "signal",
>   "sync",
>   "time",
> ] }
> ```

**Q55** `crates/pachinko/src/actor.rs` at `e3744d1`, the ticker:

> ```text
> /// The ticker: sleeps `sweep`, sends one [`Tick`] on `lane` and waits for the
> /// owner's answer, then sleeps again, so the first tick comes one sweep after
> /// start and two ticks are a full sweep of command service apart however long a
> /// tick takes. It ends with `Ok` once the shutdown begins (`shutdown` turns true
> /// or its sender is dropped), whether it is sleeping or waiting on the owner, and
> /// when the owner has gone, so the lane is closed or the answer is dropped.
> pub(crate) async fn ticker(
>     lane: mpsc::Sender<Tick>,
>     sweep: Duration,
>     mut shutdown: watch::Receiver<bool>,
> ) -> Result<(), ServeError> {
>     loop {
>         tokio::select! {
>             biased;
>             _ = shutdown.wait_for(|shutdown| *shutdown) => return Ok(()),
>             () = tokio::time::sleep(sweep) => {}
>         }
> ```

### The comparison

What a lease does is in no clock document. Every lease effect below is arithmetic on
`now`, shown in the worked examples.

| Option | What `now` is | A backward step of the wall clock | A forward step of the wall clock | A suspend of the machine | Are stamps calendar time |
| --- | --- | --- | --- | --- | --- |
| Wall clock plus the hold (today) | The system time, held at the latest reading | The reading can drop (Q5, Q8, Q15). `now` stands still until the wall clock passes the held value, and a lease not yet due at the held value lives longer by up to the size of the step (decision 0019 says "by the size of the step"; the correction example). A lease already due at the held value still lapses at the first tick | The reading jumps with it, and `now` follows where the reading is past the held value; a step that stays below the hold moves nothing. A lease active at the step loses up to the step of its life (the mirror case below). Not in the ticket's table | Linux and macOS: the wall clock counts the suspended time (Q39, from 2012, joined to Rust by Q29 and to Python by Q31). On resume `now` jumps, and every lease that came due lapses at the first tick (the suspend example). Windows: PEP 418's table gives `GetSystemTimeAsFileTime` Include Suspend "Yes" (Q39, from 2012), and that is one of the two calls Rust's table names (Q29). It has no row for `GetSystemTimePreciseAsFileTime`, which Rust names first and Python calls (Q29, Q31), so what the paths current Rust and Python take do across a suspend is not established | Yes, as right as the system clock is at each reading (Q5, Q8) |
| Anchored monotonic (the starting position) | One wall reading at start, plus the monotonic time elapsed since. `now` is that sum, still held at the latest by the hold (ruling 4) | None on `now` after start. Python says so directly (Q6). The Rust `Instant` page says it never goes backwards (Q1, Q2) and is silent on steps of the system clock; by chain it reads `CLOCK_MONOTONIC` on Linux, which cannot be set or jump back (Q28, Q20), and `CLOCK_UPTIME_RAW` on macOS, "unaffected by frequency or time adjustments" (Q28, Q33). Windows, by chain: Rust reads `QueryPerformanceCounter` (Q28), which PEP 418 says "cannot be adjusted" (Q22, from 2012). That speaks of adjustment, and no source read establishes what a discontinuous step of the system time does on the path current Rust takes | Python: none on `now` after start (Q6). The Rust `Instant` page allows that an instant "may jump forwards" (Q2) and does not say whether a step of the system clock is such a jump. By chain, Linux: the listed sources speak only of a backward jump (Q20); outside the list, `CLOCK_MONOTONIC` "is not affected by discontinuous jumps in the system time" (Q42, joined to Rust by Q28). By chain, macOS: "unaffected by frequency or time adjustments" (Q28, Q33). Windows: as for a backward step | The Rust page: "it is also not specified whether system suspends count as elapsed time or not. The behavior varies across platforms and Rust versions" (Q2). By chain, Linux: not counted (Q28, Q35, Q36; outside the list, Q42 says it of current Linux). By chain, macOS for Rust: not counted (Q28, Q33; outside the list, Q41). macOS for Python: the listed sources conflict (Q35 against Q37); outside the list, Q41 says the clock Python reads is the one Rust reads. Windows: PEP 418 prints a question mark (Q35). Where it is not counted, `now` falls behind the wall clock by the time suspended and stays there (the suspend example) | Yes, as right as the wall clock was at the anchor reading and as the monotonic clock has run since. They are behind true time by every suspend the monotonic clock did not count, and off by any rate it does not share with true time |
| Pure monotonic | Monotonic time since start | None, as for anchored | As for anchored | As for anchored, without the anchor | No. `Instant` gives no number at all (Q60), and the reference point of `time.monotonic()` is undefined (Q6), so a stamp means nothing after a restart or on another machine. The library documents `Timestamp` as "milliseconds since the Unix epoch" (`crates/libpachinko/src/timestamp.rs`), and the service's clock refuses to start when the system time is before the epoch (`crates/pachinko/src/clock.rs`, `ServeError::ClockBeforeEpoch`); a count from process start would change that documented meaning |
| Wall clock with refusal (this record's reading: the action or tick that read a time earlier than the latest is refused or skipped) | The system time; a reading earlier than the latest accepted one is not used | The reading can drop (Q5, Q8, Q15) and is detectable (Q15). Every action or tick that reads the clock is refused or skipped until the wall reading is back at the latest accepted one; a join reads no clock. A lease not yet due lives longer by up to the size of the step, as under the hold (the correction example). A lease already due at the latest accepted reading waits as well, because the tick that would lapse it is skipped; under the hold it lapses at the first tick | A reading later than the latest is accepted. A lease active at the step loses up to the step of its life | As the wall clock plus the hold: the resume is a forward reading | Yes, as right as the system clock is at each accepted reading |

`time.get_clock_info()` reports at run time whether a clock is `monotonic` and
`adjustable` (Q10). The page prints no value of either for any clock or platform, and
none was read from a running interpreter, so no cell rests on it.

In the service as it is built, the ticker sleeps on the same clock under all four. It is
a loop around `tokio::time::sleep` (Q55), whose deadline is tokio's `Instant::now()` plus
the sweep (Q49). With tokio's `test-util` feature off, `Instant::now()` is
`std::time::Instant::now()` (Q47), and the service's feature list does not enable
`test-util` (Q54). With the feature on, as a test build could have it, tokio's clock can
be set (Q46, Q47), and the statement does not hold. So the option chosen changes the
`now` a tick reads and does not change the clock the ticker sleeps on, and today the two
come from different clocks. It does not follow that ticks come at the same times under
every option: the loop sleeps again only after the owner has answered the tick (Q55), so
a tick made long by the `now` it read moves the next one. For the same reason a long gap
does not come back as a burst of ticks. tokio's source says nothing about suspend.

### A worked example: a correction after start

Units are seconds, and true calendar time is written as 1000 at the start. The wall clock
is 40 fast when the service starts and is stepped back 40 at `t = 100`. `lease_ttl` is
30, and a lease is granted at `t = 90`. A consumer renews another lease at `t = 100` just
before the step, so the latest reading stands at 1140 when the step comes. A renewal
stamps, so it moves the latest time under every answer to sub-point 1c and open point 3;
an idle tick would not, if open point 3 is answered no. With no stamping read between the
grant and the step the latest reading would stand at 1130, and the held stretch and the
refusals below would end at `t = 130`. The premises: a step moves the wall reading at
once (Q5, Q8, Q15) and does not move the monotonic clock (Q6 for Python; by chain Q28
with Q20 or Q33 for Rust). The anchored and pure monotonic columns show the source's
reading. The hold stands in front of the anchored reading (ruling 4) and would change
nothing in either column, since neither reading runs back.

A lease lapses at the first tick at or after the time it comes due. The tables give the
time a lease comes due, and take a tick to come exactly then; where it does not, add the
wait for that tick to each lapse and each lifetime.

| t | True time | Wall reading | Wall plus hold | Anchored (anchor 1040) | Pure monotonic | Wall with refusal |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 1000 | 1040 | 1040 | 1040 | 0 | 1040 |
| 90, the grant | 1090 | 1130 | 1130 | 1130 | 90 | 1130 |
| 100, the renewal before the step | 1100 | 1140 | 1140 | 1140 | 100 | 1140 |
| 100, after the step | 1100 | 1100 | 1140, held | 1140 | 100 | refused |
| 120 | 1120 | 1120 | 1140, held | 1160 | 120 | refused |
| 140 | 1140 | 1140 | 1140 | 1180 | 140 | 1140, accepted |
| 160 | 1160 | 1160 | 1160 | 1200 | 160 | 1160 |

| Option | `expires_at` | Comes due at t | True lifetime, with a tick at that t |
| --- | --- | --- | --- |
| Wall plus hold | 1160 | 160 | 70: stretched by 40, the size of the step |
| Anchored | 1160 | 120 | 30 |
| Pure monotonic | 120 | 120 | 30 |
| Wall with refusal | 1160 | 160 | 70, and every action or tick that reads the clock after the step and before `t = 140` is refused |

What it shows:

- The hold's known cost is confirmed for this lease: it lives 40 longer. The stretch is
  up to the size of the step, not always all of it: a lease already due at the held value
  still lapses at the first tick.
- Refusal, as this record reads it, stretches the lease by the same 40 and refuses every
  action or tick that reads the clock meanwhile; a join reads none. The two options
  differ for a lease already due at the held value. Take a second lease, granted at
  `t = 70` at a reading of 1110, so that its `expires_at` is 1140 and it is due at the
  renewal's reading. Under the hold the first tick after the step runs at the held 1140
  and lapses it. Under refusal that tick is skipped, and the lease waits for the first
  tick whose reading is accepted, at `t = 140` or later.
- **The ticket's claim about anchored stamps is corrected.** After the correction the
  anchored stamps are 40 ahead of true time, and they were 40 ahead before it. The error
  is the wall clock's error when the anchor was read. The correction does not create it
  and it does not grow. What changes is that the stamps stop agreeing with the system
  clock, which is now right. If the wall clock is right at start and stepped wrong later,
  the anchored stamps stay right.
- Stamps that move further from true time while the service runs need a monotonic clock
  that stops or that runs at another rate than true time: a suspend (below), or a rate
  adjustment. On Linux NTP "may adjust the CLOCK_MONOTONIC rate" (Q20), and the clock
  "is affected by frequency adjustments" (Q42, outside the list). No source read says
  that the wall clock and the monotonic clock keep step. On macOS the clock Rust reads is
  "unaffected by frequency or time adjustments" (Q33).

The mirror case, a wall clock 40 slow at start and stepped forward 40 at `t = 100`: under
the hold and under refusal the lease granted at 90 comes due at the step, after 10 of
its 30, and lapses at the first tick at or after it. Under anchored and pure monotonic it
comes due after 30.

### A worked example: a suspend

This example is conditional on a platform whose monotonic clock does not advance while
the machine is suspended and whose wall clock does; the comparison says which quotes
support that for which platform. A lease is granted at `t = 0` with `expires_at = 1030`.
The machine is suspended at `t = 10` for one hour.

| | Wall plus hold | Anchored, suspend not counted |
| --- | --- | --- |
| `now` on resume | 4610 | 1010 |
| The lease | is due on resume and lapses at the first tick after it | comes due twenty awake seconds after resume and lapses at the first tick at or after that |
| The lease's awake lifetime | 10 of its 30, plus the wait for that tick | 30, plus the wait for that tick |
| A stamp written at true time 4700 | 4700 | 1100, an hour behind, and every later stamp with it until a restart |

Under the wall clock, every lease whose `expires_at` has passed during the suspend lapses
at the first tick after it, and the stamps stay true. A lease with a later `expires_at`,
8200 for instance, is still active. Under anchored monotonic each lease gets its full
awake time, so a consumer on another machine holds its pocket for the hour and the rest
of its `lease_ttl`, and the stamps are behind true time by every suspend since start. The
service's image is Linux (`Dockerfile`). No source read says what these clocks do when a
container is frozen or a virtual machine is paused, as distinct from a host that is
suspended.

### What the evidence says about the starting position

For Linux and macOS, nothing read speaks against anchored monotonic for what ruling 4
wants from it: after start, no step of the wall clock moves `now`, in either direction.
For a forward step on Linux under Rust that rests on a source outside the ticket's list
(Q42). For Windows the sources read establish less: PEP 418 says the counter Rust reads
"cannot be adjusted" (Q22) and gives a suspend result for one of the two wall-clock calls
Rust names (Q39). Nothing read establishes what the paths current Rust and Python take do
across a suspend there, or what a discontinuous step of the wall clock does to the
counter Rust reads; for Python, Q6 covers a step on every platform. The hold still stands
in front of an anchored reading, as ruling 4 says: the `Instant` page promises
non-decrease "barring platform bugs" (Q1), and a fake clock in a test can run back. Three
things were found that the ruling was made without, and they go to the maintainer:

- Anchored stamps are calendar time only as right as the wall clock was at the anchor
  reading and as the monotonic clock has run since. They carry the wall clock's error at
  start for the life of the process, and fall further behind across a suspend where the
  monotonic clock does not count it. Whether stamps must be calendar time is open point
  7's question.
- Across a suspend, leases last their awake time, not wall time. Decision 0019 lists "A
  machine that sleeps, or a wall clock that steps" as a reason to add a suspend-aware
  clock; anchored monotonic on Linux and macOS is not one. Linux has `CLOCK_BOOTTIME` for
  that (Q32), which Rust's `Instant` does not read (Q28).
- A forward step of the wall clock cuts leases short under both wall-clock options. The
  hold does nothing about it, so the hold alone protects only against backward steps.

## The equal-timestamp check

Ruling 2 lets two events share a timestamp. Each rule and invariant of the module that
reads `now` or compares two timestamps was read for that case, and has its own row. The
list of rows is every line of the module, outside comments, that matches `now` or a field
ending in `_at`: the seventeen rules that read `now`, the three `Freed` rules that stamp
from the `ended_at` they carry, the invariants, and the two guarantees that speak of a
time. "Defined" means the module gives one answer. "Order left open" means the module
gives a set of answers that differ only in an order. The last column says whether the
row's verdict also needs ruling 1, that `now` never decreases. Equality alone breaks no
row; where the column says yes, it is an earlier `now` that would.

| Rule or invariant | At an equal timestamp | Verdict | Rests on ruling 1 |
| --- | --- | --- | --- |
| `Supersede`: `shed_at: now`, `expires_at: now + superseded_ttl` | Two sheds at one `now` give entries with equal `shed_at` and equal `expires_at`. With `superseded_ttl = 0` the entry is due at the `now` that made it. A publish is not processed inside a tick, so the entry waits for the next tick, which may be at the same `now`. | Defined. Which of two entries with equal `shed_at` is removed first for capacity is the row of `NeverRefusedForCapacity`. | No |
| `DropStalePublish`: `shed_at: now`, `expires_at: now + superseded_ttl` | As `Supersede`: the stale version it sheds is stamped the same way and waits for the next tick the same way. | Defined, as `Supersede`. | No |
| `PullWithinLease`: `lease.expires_at = now + lease_ttl` | A pull at the `now` of the last accepted grant or extension writes the same `expires_at`. | Defined. | Yes: an extension never moves `expires_at` back only if `now` never decreases. |
| `PullClaimsFrontPocket`: `granted_at: now`, `expires_at: now + lease_ttl` | With `lease_ttl = 0` the lease is granted and due at one `now` (S006). An action processed before the next tick succeeds only if its other guards hold: a pull, a renewal or an accepted mark moves `expires_at` to its own `now`, where the lease is due again; a conflicting mark changes nothing; and a release ends the lease. The next tick, at that `now` or later, lapses the lease if it is still active. | Defined: the order of processing decides. | No |
| `AckMarksRecord`: `lease.expires_at = now + lease_ttl` | As `PullWithinLease`. | Defined. | Yes, as `PullWithinLease`. |
| `AckRepeats`: `lease.expires_at = now + lease_ttl` | As `PullWithinLease`. | Defined. | Yes, as `PullWithinLease`. |
| `NackMarksRecord`: `lease.expires_at = now + lease_ttl`, `record.nacked_at = now` | The extension is as `PullWithinLease`. A nack and its lease's end at one `now` give `nacked_at = ended_at`. | Defined. | Yes for the extension, as `PullWithinLease`; no for the stamp. |
| `NackRepeats`: `lease.expires_at = now + lease_ttl` | The extension is as `PullWithinLease`. It writes no `nacked_at`: the record keeps the time of its first nack, whatever the `now` of the repeat. | Defined. | Yes, as `PullWithinLease`. |
| `Renew`: `lease.expires_at = now + lease_ttl` | As `PullWithinLease`. | Defined. | Yes, as `PullWithinLease`. |
| `ReleaseRequeuesPocket`: `lease.ended_at = now`, `Freed(..., ended_at: now)` | A pull and a release at one `now` give `ended_at = granted_at`. Every `Freed` of the release carries that `ended_at`. | Defined. | Yes, through `EndedAfterGrant`: a release at a `now` earlier than the grant's would break it. |
| `ReleaseIdlesEmptyPocket`: `lease.ended_at = now`, `Freed(..., ended_at: now)` | As `ReleaseRequeuesPocket`. | Defined. | Yes, as `ReleaseRequeuesPocket`. |
| `LeaseLapses`: `when: lease: Lease.expires_at <= now` | A lease is due at `expires_at = now`, not only after it (S059). An action and a lapse at one `now`: the order of processing decides. If the action is processed first and its guards hold, a pull, a renewal or a mark extends the lease to `now + lease_ttl`, which is still due when `lease_ttl = 0`, and a release ends it, so the tick finds no lease to lapse. If the tick is processed first it ends the lease; an ack, nack, renew or release is then rejected, and a pull is handled as one by a consumer with no lease, which claims the front queued pocket, perhaps another pocket, or finds none (S066, S067). Two leases with equal `expires_at` in one tick both lapse. | Defined, except the order of two lapses in one tick: order left open (questions 1 and 2 of [Tick order](../explanation/tick-order.md)). | No |
| `LeaseExpiryParksPocket`: `requires: lease.expires_at <= now`, `lease.ended_at = now`, `Freed(..., ended_at: now)` | A lapse at `expires_at` gives `ended_at = expires_at`. With `lease_ttl = 0` and a tick at the grant's `now`, `ended_at = granted_at = expires_at`. With `lease_ttl = 0` a pocket can be claimed and lapse more than once at one `now`, in ticks that share it, and each lapse counts in `consecutive_expiries`, so the pocket can reach the threshold and park within one timestamp. | Defined. | No: `ended_at >= granted_at` follows from the guard and `GrantedBeforeExpiry`. |
| `LeaseExpiryKeepsPocketAtFront`: the same guard and stamps | As `LeaseExpiryParksPocket` for the stamps. The pocket is queued again at its position and can be claimed again at the same `now`. | Defined. | No, as `LeaseExpiryParksPocket`. |
| `LeaseExpiryIdlesEmptyPocket`: the same guard and stamps | As `LeaseExpiryParksPocket` for the stamps. | Defined. | No, as `LeaseExpiryParksPocket`. |
| `SupersedeUnsettledHeldVersion`: `shed_at: ended_at`, `expires_at: ended_at + superseded_ttl` | Every superseded record one lease end creates has the same `shed_at`, and so do those of two lease ends at one `now`. This is the common case, not an edge. With a zero TTL the entry is due at once. Made by a lapse, it is made inside a tick and decays in that tick (ruling 3). Made by a release, it is not made inside a tick and waits for the next tick, which may be at the same `now`. | Defined within one lease end, by position (`HeldRecordsOldestFirst`). Across lease ends at one `now`: order left open (question 3 of Tick order). | No |
| `DeadLetterNackedRecord`: `nacked_at` copied, `expires_at: ended_at + dead_letter_ttl` | Two dead letters of one lease end share `expires_at` and may share `nacked_at`. A nack and the lease's end at one `now`, with `dead_letter_ttl = 0`, give `nacked_at = expires_at`. With a zero TTL the letter is due at once: it decays in the same tick if a lapse made it, and at the next tick if a release did. | Defined within one lease end; across lease ends the order is left open, as for `SupersedeUnsettledHeldVersion`. | Yes, through `NackedBeforeExpiry`. |
| `DeadLetterNackedVersionQueueDeferred`: `nacked_at` copied, `expires_at: ended_at + dead_letter_ttl` | As `DeadLetterNackedRecord` for the dead letter. | As `DeadLetterNackedRecord`. | Yes, as `DeadLetterNackedRecord`. |
| `SupersededRecordDecays`: `when: shed: SupersededRecord.expires_at <= now` | An entry is due at `expires_at = now`. Several entries due at one `now` all decay in the tick. | Defined, except the order among them: order left open (question 4 of Tick order). | No |
| `DeadLetterDecays`: `when: letter: DeadLetter.expires_at <= now` | As `SupersededRecordDecays`. | As `SupersededRecordDecays`. | No |
| `ShedBeforeExpiry`: `shed_at <= expires_at` | Holds with equality when `superseded_ttl = 0`. | Defined. | No |
| `NackedBeforeExpiry`: `nacked_at <= expires_at` | Holds with equality when `dead_letter_ttl = 0` and the nack and the lease's end share a `now`. | Defined. | Yes: `expires_at` is measured from the lease's end, which is at or after the nack only if `now` never decreases. The "tick that stops partway" example of Tick order breaks it with a clock set back. |
| `GrantedBeforeExpiry`: `granted_at <= expires_at` | Holds with equality at `lease_ttl = 0` until the first extension at a later `now`. | Defined. | Yes: an extension at a `now` earlier than `granted_at - lease_ttl` would break it. |
| `EndedAfterGrant`: `ended_at >= granted_at` | Holds with equality when a lease ends at its grant's `now`. | Defined. | Yes for a release, which ruling 1 keeps from a `now` earlier than the grant's; no for a lapse. |
| `NackedHasItsTime`: `nacked_at != null` on a held, nacked record | It tests whether `nacked_at` is present and compares no two times. | Not affected. | No |
| `OnlyNackedHasNackTime`: `nacked_at = null` on a held record not nacked | As `NackedHasItsTime`. | Not affected. | No |
| `LeaseTtlNonNegative` | It compares a duration with `0.seconds` and admits zero. A zero `lease_ttl` makes a lease due at its grant's `now`. | Defined. | No |
| `SupersededTtlNonNegative` | It admits zero. A zero `superseded_ttl` makes a superseded record due at the `now` that shed it. | Defined. | No |
| `DeadLetterTtlNonNegative` | It admits zero. A zero `dead_letter_ttl` makes a dead letter due at its lease's end. | Defined. | No |
| `NeverRefusedForCapacity`: "oldest shed_at first" | Two superseded records with equal `shed_at` have no stated order of removal. Equal `shed_at` is routine: one lease end stamps every entry it creates with one `ended_at`. | Order left open, and not among Tick order's four questions. Nothing reclaims for capacity today, so nothing observes it yet. | No |
| `NeverRefusedForCapacity`: "oldest nacked_at first" | Two dead letters with equal `nacked_at` have no stated order of removal. | Order left open, as the row above. | No |
| `Consuming`, `exposes: lease.expires_at` | Read only. | Not affected. | No |
| `ExpiryRecoversWithinTtl` | "lease_ttl after the last of them" is the lease's `expires_at`, measured from the last accepted grant or extension; a refused action moves nothing. With `lease_ttl = 0` that is the `now` of that last accepted action. | Defined. | No |

`HoldRecord`, `RequeueUnsettledRecord` and `ConsumeAckedVersionQueueDeferred` write
`nacked_at = null`, and `ConsumeAckedRecord` writes no time. The four read no `now` and
compare no times.

**Does any rule need a resolution?** No. Every comparison of two times in the module is
`<=` or `>=`; none is strict. The only arithmetic on a time is a time plus a configured
duration (`now + config.lease_ttl`, `now + config.superseded_ttl`,
`ended_at + config.superseded_ttl`, `ended_at + config.dead_letter_ttl`). No rule
subtracts two times, counts ticks or derives an order or an identity from a timestamp:
positions order pockets and records, and the vocabulary says of a position "Never
timestamp". A coarser resolution only makes more events share a timestamp, which the
table above covers.

**What the check found.**

- No rule gives a wrong or undefined answer at an equal timestamp.
- Five orders are left open. Four are the questions of Tick order: the primary order of
  the lapses of one tick, their tie-break at equal `expires_at`, the shed entries across
  the lease ends of one tick, and the decays of one tick. The fifth is removal for
  capacity among equal stamps, which Tick order flags under its third question as still
  needing a decision and does not ask.
- Thirteen rows rest on ruling 1: the six rules that extend a lease, the two Release
  rules, the two rules that make a dead letter, and `NackedBeforeExpiry`,
  `GrantedBeforeExpiry` and `EndedAfterGrant`. The double does not enforce it today: its
  `FakeClock.set` accepts an earlier time, and a state reached that way can break
  `GrantedBeforeExpiry` and `NackedBeforeExpiry`. That is a finding for the double's
  follow-up, not a defect of the rules.
- With a zero TTL, something can become due at a tick's `now` after that tick has ended:
  a lease a pull grants, an entry a publish sheds, or an entry a release's `Freed` makes.
  Ruling 3's "until nothing is due at that `now`" therefore describes the state when the
  tick ends, and the draft words it so.

## The draft

The draft is a patch against [`pachinko.allium`](../specs/pachinko.allium) as it stands
at `e3744d1`. It is not applied: the specification moves first in the follow-up ticket
that owns the change. Each variant and each alternate was applied to the worktree's copy
of the module with `git apply`, checked with `just check-specs` and `just analyse-specs`,
and reversed with `git apply -R`, so the module is unchanged on this branch. The results
are under [The checks](#the-checks). The patches themselves stay in the ticket's scratch
space; the fenced texts below are copied from them and from the drafted modules.

**What the checked text does not bind.** In both forms, and in every alternate but "the
tick as rules", the three temporal rules `LeaseLapses`, `SupersededRecordDecays` and
`DeadLetterDecays` keep their own `when:` clauses. That a tick has one `now`, that the
lapses come before the decays, that one tick drains, and that a lease lapses and an entry
decays only in a tick are stated in the Clock comment. Nothing in the rules or the
checker enforces them. A reader who follows only the rules could decay a zero-TTL entry
between two ticks, or apply a decay before a lapse. The draft says so itself: "Allium 3
has no form that binds them into one tick, so the tick is stated here." "The tick as
rules", under [Alternates](#alternates), puts two of those four into rules: the one
`now`, carried as `at` through the lapses and the decays, and that lapses and decays fire
only from `Tick()`. It leaves the other two as prose: that every lapse's chain has
finished before the decays are read, and so that the tick drains.

Both variants give: the Clock comment, with the three statements about `now` and the
tick; the words due, tick and outcome in the vocabulary; the rewritten Lease expiry
comment; the labels on the expiry rules' guards; and the rewritten
`ExpiryRecoversWithinTtl`. The base text takes these answers, each of which the open
points give the other side of:

| Open point | The base text takes | Replacement text for the other answer |
| --- | --- | --- |
| 1c, which outcomes move the latest time (form (a)) | Only a rule that reads `now` | Add the same `requires` and `ensures` to the six rules that start an outcome without reading `now`, and drop "A rule that reads no now leaves queue.latest alone." from the Clock comment |
| 2, one outcome or several | Several: each lapse and each decay is one outcome | Replace the first sentence of the Clock comment's last paragraph with: "A tick that finds something due is one outcome: its lapses and its decays are all applied or none is, and the invariants hold after the whole of it." The next sentence, on a tick that finds nothing due, is open point 3's and stands beside either |
| 3, a tick with nothing due | No outcome; it does not move time on | Form (b): replace "A tick that finds nothing due is no outcome, as a rejected action is none." with "A tick is an outcome even when nothing is due: the next outcome's now is at or after it." Form (a): the rule and the surface under [Alternates](#alternates) |
| 4, what a tick reports | Not stated | Replace "The module does not say what a tick reports." with "A tick reports the leases it lapsed, the number of superseded records it removed and the number of dead letters it removed." for the leases and two counts, or with "A tick reports the leases it lapsed and the superseded records and the dead letters it removed." for the leases and the entries |
| 4, where the tick is stated | The Clock comment only | On a surface: the Timekeeping surface under Alternates, with the report's sentence as a third guarantee, `TickReports`. In rules: "the tick as rules" under Alternates. On the operator surface: the same guarantee there, once `tickets/T39-decide-q2-q6.md` has added that surface |
| The order within a tick | Nothing, as today | One sentence for each question ruled, in the Clock comment |
| 5, the expiry rules' guards | Restatements, labelled | Under [Open point 5, the other reading](#open-point-5-the-other-reading) |

Three things in the base text are the draft's own and are the maintainer's to confirm.
It says an outcome has one `now`, which the module says nowhere today; both
implementations read the clock at most once for each outcome. That sentence stands in a
paragraph of its own, after the three statements the comment attributes to the
maintainer. It says no action is
processed inside a tick, which is more than ruling 3 needs (open point 2). And it says
`now` is the clock "as the rules see it", which puts an implementation's hold in front of
the rules and outside the module.

### Form (b)

The whole patch against the specification.

```diff
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -14,12 +14,16 @@
 --   Publisher, Consumer, Pocket, Record, Lease, SupersededRecord,
 --   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
 --   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters.
+--   decay of superseded records and dead letters; the clock, a now that
+--   never decreases, and the tick that applies the lapses and the decays.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
 --   - Transport, wire format and client authentication: decision 0019
 --     records them, triggered by the surfaces below.
+--   - The clock's source and how often a tick comes: implementation.
+--     The module states what now must do and names no source; decision
+--     0026 records the implementations' source.
 --   - Memory bounds, disk spill and autoscaling: deployment. The module
 --     bounds no Record and refuses no publish for capacity; see
 --     NeverRefusedForCapacity.
@@ -83,6 +87,12 @@
 --     is queued then.
 --   Never primary queue or secondary queue: say the pocket order and the
 --     pocket's records.
+--   Due: said of an active lease, a superseded record or a dead letter
+--     whose expires_at is at or before now.
+--   Tick: the only way time acts on the queue. At one now it applies
+--     every lapse due, then every decay due.
+--   Outcome: one trigger that is processed, with every rule its chain
+--     reaches. A rejected action is no outcome.
 
 ------------------------------------------------------------
 -- Given
@@ -300,6 +310,52 @@
 ------------------------------------------------------------
 -- Rules
 ------------------------------------------------------------
+
+-- Clock ----------------------------------------------------
+-- now is the deployment's clock as the rules see it, read when a
+-- trigger is processed. The module names no source for it and states
+-- three things of it, decided by the maintainer on 2026-11-24.
+--
+-- now never decreases. An outcome's now is at or after the now of
+-- every outcome before it. So a renewal never moves expires_at back,
+-- and GrantedBeforeExpiry, EndedAfterGrant and NackedBeforeExpiry rest
+-- on it. Allium 3 has no form for a value that never decreases, so it
+-- is stated here.
+--
+-- now may repeat. Two outcomes can share a now, so two timestamps can
+-- be equal. Every comparison of two times in the module is <= or >=,
+-- no rule depends on a resolution, and each implementation chooses
+-- its own.
+--
+-- A rejected action is no outcome. It stamps nothing, changes nothing
+-- and does not move time on: the next outcome's now is bounded by the
+-- last outcome's, never by the time a rejected action arrived.
+--
+-- An outcome has one now: a chained rule reads the now of the rule
+-- that emitted its trigger.
+--
+-- Time acts on the queue only in a tick: no action lapses a lease or
+-- decays an entry. A tick has one now. It applies LeaseLapses to
+-- every active lease due at that now, and then SupersededRecordDecays
+-- and DeadLetterDecays to every entry due at it, read from the state
+-- the lapses left. When the tick ends nothing is due at its now. A
+-- lapse ends its own lease, makes no other lease due and can make
+-- only shed entries due, those whose TTL is 0, and the decays come
+-- after it; a decay removes its entry and makes nothing due. So one
+-- pass of the lapses and then one of the decays is enough, and an
+-- entry a lapse creates with a zero TTL decays in the tick that made
+-- it. No action is processed inside a tick: one that granted a lease
+-- or shed an entry there could leave something due at the tick's now,
+-- when the TTL is 0. An action processed after the tick at the same
+-- now can make something due at that now again, and the next tick
+-- takes it. The three temporal rules fire only so. Allium 3 has no
+-- form that binds them into one tick, so the tick is stated here.
+--
+-- Each lapse, with the expiry rule and the Freed rules its chain
+-- reaches, is one outcome, and each decay is one outcome, all at the
+-- tick's now; the invariants hold after each. A tick that finds
+-- nothing due is no outcome, as a rejected action is none. The module
+-- does not say what a tick reports.
 
 -- Identity -------------------------------------------------
 
@@ -707,21 +763,24 @@
 }
 
 -- Lease expiry ---------------------------------------------
--- The clock emits LeaseLapsed once per active lease whose expires_at has
--- passed; the three rules below process it with disjoint guards. The
--- lapse is handled in the same stream as the consumer's actions: a
--- release processed first ends the lease, a renewal, ack, nack or pull
--- processed first moves expires_at to now + lease_ttl, and the lapse
--- stops at its guards unless that new expires_at has also passed by the
--- time the lapse is processed, as it always has when lease_ttl is 0. A
--- pull, ack, nack, renew or release that the implementation processes
--- after expires_at but before the lapse therefore succeeds, as
--- long as its other guards hold; arrival order does not decide, since the
--- owner may apply a lapse ahead of an already-queued action. The
--- implementation applies the lapse and every action from one serialized
--- stream (decision 0019), so the guards above decide in either order.
--- position is untouched on the queued path, so the pocket keeps its
--- place at the front.
+-- A lease lapses only in a tick (see Clock). The tick applies
+-- LeaseLapses to each active lease due at its now, and LeaseLapses and
+-- the expiry rule that answers its LeaseLapsed are one outcome at that
+-- one now. So the lease an expiry rule reads is the lease LeaseLapses
+-- found, active and due; the three rules below answer with disjoint
+-- guards.
+--
+-- A tick and the consumers' actions are processed in one serialized
+-- stream (decision 0019). So a pull, ack, nack, renew or release
+-- processed after expires_at but before the tick that would lapse its
+-- lease succeeds, as long as its other guards hold: a release ends the
+-- lease, and a pull, ack, nack or renew moves expires_at to
+-- now + lease_ttl. The tick then finds the lease ended, or not due,
+-- unless that new expires_at is also at or before the tick's now, as
+-- it always is when lease_ttl is 0. Arrival order does not decide: a
+-- tick may be processed ahead of an action that arrived before it,
+-- and that action then finds the lease ended. position is untouched
+-- on the queued path, so the pocket keeps its place at the front.
 
 rule LeaseLapses {
     when: lease: Lease.expires_at <= now
@@ -731,9 +790,13 @@
 
 rule LeaseExpiryParksPocket {
     when: LeaseLapsed(lease)
+    -- Both restate LeaseLapses: it and this rule are one outcome at one
+    -- now, so the lease it found active and due is still both, and
+    -- neither can fail.
     requires: lease.status = active
     requires: lease.expires_at <= now
     let pocket = lease.pocket
+    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
     requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
     ensures: lease.status = expired
@@ -747,9 +810,11 @@
 
 rule LeaseExpiryKeepsPocketAtFront {
     when: LeaseLapsed(lease)
+    -- Both restate LeaseLapses, as in LeaseExpiryParksPocket.
     requires: lease.status = active
     requires: lease.expires_at <= now
     let pocket = lease.pocket
+    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
     requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
     requires: pocket.records.count > pocket.ending_records.count
@@ -776,9 +841,11 @@
 -- max_consecutive_expiries is 1.
 rule LeaseExpiryIdlesEmptyPocket {
     when: LeaseLapsed(lease)
+    -- Both restate LeaseLapses, as in LeaseExpiryParksPocket.
     requires: lease.status = active
     requires: lease.expires_at <= now
     let pocket = lease.pocket
+    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
     requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
     requires: pocket.records.count = pocket.ending_records.count
@@ -951,6 +1018,7 @@
 }
 
 -- Decay ----------------------------------------------------
+-- An entry decays only in a tick, after the tick's lapses (see Clock).
 
 rule SupersededRecordDecays {
     when: shed: SupersededRecord.expires_at <= now
@@ -984,7 +1052,8 @@
 -- or after the timestamp it is measured from, which GrantedBeforeExpiry,
 -- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
 -- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at, so
+-- measured from its lease's end, which is at or after its nacked_at
+-- because now never decreases (see Clock), so
 -- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
 -- and the nack and the lease's end share a timestamp. A lease's
 -- expires_at moves with each renewal, ack, nack and pull while
@@ -1230,16 +1299,17 @@
 
     @guarantee ExpiryRecoversWithinTtl
         -- A consumer whose pulls, acks, nacks and renewals all stop loses
-        -- its lease when the lapse is processed: lease_ttl after the last
-        -- of them, plus the delay before the lapse is processed. A late
-        -- pull, ack, nack or renew processed before the lapse extends the
-        -- lease instead, unless the extended expires_at has also passed
-        -- when the lapse is processed. Once a lapse is processed, its
-        -- unsettled records and the versions deferred behind its held
-        -- ones are queued and, unless that lapse parks the pocket, are
-        -- pullable again at once. A pocket left with no records has
-        -- nothing to recover; it parks at the threshold like any other,
-        -- and below it LeaseExpiryIdlesEmptyPocket says where it goes.
+        -- its lease at the first tick whose now is at or after the
+        -- lease's expires_at: lease_ttl after the last of them, plus the
+        -- wait for that tick. A late pull, ack, nack or renew processed
+        -- before that tick extends the lease instead, and the lease
+        -- then lapses at the first tick at or after the extended
+        -- expires_at. When that tick ends, the lease's unsettled records
+        -- and the versions deferred behind its held ones are queued
+        -- and, unless the lapse parks the pocket, are pullable again at
+        -- once. A pocket left with no records has nothing to recover;
+        -- it parks at the threshold like any other, and below it
+        -- LeaseExpiryIdlesEmptyPocket says where it goes.
 
     timeout:
         LeaseLapses
```

### Form (a)

This is the guarded form of open point 1. It is form (b) with the following on top, shown
as the difference between the two drafted modules with one line of context. The same
three lines enter each of the seventeen rules that read `now`.

```diff
--- form (b)
+++ form (a)
@@ -95,2 +95,4 @@
 --     reaches. A rejected action is no outcome.
+--   Latest time: the latest now a rule has read, which the queue holds.
+--     No stamp of a past event is later than it.
 
@@ -116,4 +118,12 @@
 -- without advancing the counter again.
+--
+-- latest is the latest time: the now of the last rule that read now.
+-- Every rule that reads now requires now >= latest and sets latest to
+-- it, so now never decreases from one such rule to the next (see
+-- Clock). Like next_position it has no first value until the module
+-- states the start of a deployment; that value is at or before the
+-- first now a rule reads.
 entity Queue {
     next_position: Integer
+    latest: Timestamp
 }
@@ -318,7 +328,15 @@
 --
--- now never decreases. An outcome's now is at or after the now of
--- every outcome before it. So a renewal never moves expires_at back,
--- and GrantedBeforeExpiry, EndedAfterGrant and NackedBeforeExpiry rest
--- on it. Allium 3 has no form for a value that never decreases, so it
--- is stated here.
+-- now never decreases. The queue holds the latest now a rule has
+-- read, queue.latest. Every rule that reads now requires
+-- now >= queue.latest and sets queue.latest to it, so the now of a
+-- rule that reads it is at or after the now of every such rule before
+-- it. So a renewal never moves expires_at back, and
+-- GrantedBeforeExpiry, EndedAfterGrant and NackedBeforeExpiry rest on
+-- it. That requires states what the clock does and is not a refusal.
+-- The now the rules see is never earlier than queue.latest, so it
+-- cannot fail: no action is rejected for its time, and no lapse or
+-- decay is held back by it. An implementation whose source can run
+-- back must not hand a rule the earlier reading. A rule that reads no
+-- now leaves queue.latest alone. The invariants under "Latest time"
+-- say what queue.latest bounds.
 --
@@ -329,5 +347,6 @@
 --
--- A rejected action is no outcome. It stamps nothing, changes nothing
--- and does not move time on: the next outcome's now is bounded by the
--- last outcome's, never by the time a rejected action arrived.
+-- A rejected action is no outcome. It stamps nothing and changes
+-- nothing, queue.latest included, so it does not move time on: the
+-- next rule's now is bounded by queue.latest, never by the time a
+-- rejected action arrived.
 --
@@ -356,4 +375,4 @@
 -- tick's now; the invariants hold after each. A tick that finds
--- nothing due is no outcome, as a rejected action is none. The module
--- does not say what a tick reports.
+-- nothing due is no outcome, as a rejected action is none, and leaves
+-- queue.latest alone. The module does not say what a tick reports.
 
@@ -448,2 +467,4 @@
     when: Publish(publisher, pocket_key, record_key, rank, payload)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     let pocket = Pocket{key: pocket_key}
@@ -468,2 +489,3 @@
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: queue.latest = now
 }
@@ -495,2 +517,4 @@
     when: Publish(publisher, pocket_key, record_key, rank, payload)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     let pocket = Pocket{key: pocket_key}
@@ -509,2 +533,3 @@
     )
+    ensures: queue.latest = now
 }
@@ -568,2 +593,4 @@
     when: Pull(consumer, limit)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     let lease = Lease{consumer: consumer, status: active}
@@ -580,2 +607,3 @@
     ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
+    ensures: queue.latest = now
 }
@@ -584,2 +612,4 @@
     when: Pull(consumer, limit)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: not exists Lease{consumer: consumer, status: active}
@@ -609,2 +639,3 @@
     )
+    ensures: queue.latest = now
 }
@@ -658,2 +689,4 @@
     when: Ack(consumer, lease, record_key)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -668,2 +701,3 @@
     ensures: record.mark = acked
+    ensures: queue.latest = now
 }
@@ -672,2 +706,4 @@
     when: Ack(consumer, lease, record_key)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -680,2 +716,3 @@
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: queue.latest = now
 }
@@ -684,2 +721,4 @@
     when: Nack(consumer, lease, record_key)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -695,2 +734,3 @@
     ensures: record.nacked_at = now
+    ensures: queue.latest = now
 }
@@ -699,2 +739,4 @@
     when: Nack(consumer, lease, record_key)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -707,2 +749,3 @@
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: queue.latest = now
 }
@@ -718,2 +761,4 @@
     when: Renew(consumer, lease)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -721,2 +766,3 @@
     ensures: lease.expires_at = now + config.lease_ttl
+    ensures: queue.latest = now
 }
@@ -725,2 +771,4 @@
     when: Release(consumer, lease)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -742,2 +790,3 @@
     ensures: queue.next_position = position + 1
+    ensures: queue.latest = now
 }
@@ -749,2 +798,4 @@
     when: Release(consumer, lease)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
@@ -762,2 +813,3 @@
     ensures: pocket.consecutive_expiries = 0
+    ensures: queue.latest = now
 }
@@ -786,4 +838,7 @@
     when: lease: Lease.expires_at <= now
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease)
+    ensures: queue.latest = now
 }
@@ -792,2 +847,4 @@
     when: LeaseLapsed(lease)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     -- Both restate LeaseLapses: it and this rule are one outcome at one
@@ -808,2 +865,3 @@
     ensures: pocket.status = parked
+    ensures: queue.latest = now
 }
@@ -812,2 +870,4 @@
     when: LeaseLapsed(lease)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     -- Both restate LeaseLapses, as in LeaseExpiryParksPocket.
@@ -827,2 +887,3 @@
     ensures: pocket.status = queued
+    ensures: queue.latest = now
 }
@@ -843,2 +904,4 @@
     when: LeaseLapsed(lease)
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     -- Both restate LeaseLapses, as in LeaseExpiryParksPocket.
@@ -858,2 +921,3 @@
     ensures: pocket.status = idle
+    ensures: queue.latest = now
 }
@@ -1024,3 +1088,6 @@
     when: shed: SupersededRecord.expires_at <= now
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     ensures: not exists shed
+    ensures: queue.latest = now
 }
@@ -1029,3 +1096,6 @@
     when: letter: DeadLetter.expires_at <= now
+    -- Restates the clock: now never decreases (see Clock).
+    requires: now >= queue.latest
     ensures: not exists letter
+    ensures: queue.latest = now
 }
@@ -1173,2 +1243,32 @@
 
+-- Latest time. No stamp of a past event is later than queue.latest:
+-- each was written from the now of a rule that set queue.latest to
+-- that now, or from an ended_at that was, and queue.latest never
+-- decreases. An expires_at is a now plus a TTL and is later by design,
+-- so none of these covers it.
+invariant GrantedNotAfterLatest {
+    for l in Leases:
+        l.granted_at <= queue.latest
+}
+
+invariant EndedNotAfterLatest {
+    for l in Leases:
+        l.status in {released, expired} implies l.ended_at <= queue.latest
+}
+
+invariant ShedNotAfterLatest {
+    for s in SupersededRecords:
+        s.shed_at <= queue.latest
+}
+
+invariant HeldNackNotAfterLatest {
+    for r in Records:
+        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+}
+
+invariant DeadLetterNackNotAfterLatest {
+    for d in DeadLetters:
+        d.nacked_at <= queue.latest
+}
+
 ------------------------------------------------------------
```

### Open point 5, the other reading

If the two guards are guards, the Lease expiry comment keeps its text and the expiry
rules gain no label on them. The comment then says why the guards are real. This text was
not run through the gate; it is a comment. For the first of the two placements below it
would read:

```text
-- Lease expiry ---------------------------------------------
-- A tick finds each active lease that is due and emits LeaseLapsed for
-- it (see Clock); the three rules below process it with disjoint
-- guards. The lapse is handled in the same stream as the consumer's
-- actions, and an action can be processed between the tick that found
-- the lease due and the rule that ends it: a release processed first
-- ends the lease, a renewal, ack, nack or pull processed first moves
-- expires_at to now + lease_ttl, and the lapse stops at its guards
-- unless that new expires_at has also passed by the time the lapse is
-- processed, as it always has when lease_ttl is 0. So the two guards
-- are guards in their own right: the expiry rule reads a later state
-- than LeaseLapses did, at the same now or a later one. A pull, ack,
-- nack, renew or release that the implementation processes after
-- expires_at but before the lapse therefore succeeds, as long as its
-- other guards hold; arrival order does not decide, since the owner
-- may apply a lapse ahead of an already-queued action. The
-- implementation applies the lapse and every action from one
-- serialized stream (decision 0019), so the guards above decide in
-- either order. position is untouched on the queued path, so the
-- pocket keeps its place at the front.
```

Ruling 3 is already ruled: when a tick ends, nothing is due at its `now`. So this
reading has to say where the notice, the application and the tick's end sit. A tick that
returned after only emitting a notice would end with a lease due at its `now`, against
ruling 3. Two placements keep the ruling.

- **The notice and the application are both inside the tick.** The tick ends only when
  every lapse it found has been applied. The guards can then fail only if an action is
  processed inside the tick, between a notice and its lapse, so the draft's sentence "No
  action is processed inside a tick" would have to go. The comment text above is written
  for this placement.
- **The notice is outside the tick and the tick is the step that applies.** A timer for
  each lease could send the notice. To drain, the tick must itself take every lease due
  at its `now`, and it cannot rely on the notices having come. A notice is then a hint,
  and the guards protect against a stale one, for a lease that was released or extended
  after it. "No action is processed inside a tick" can stay. The comment's first sentence
  would name the notifier and not the tick, and the Clock comment would say that a tick
  takes every lease due at its `now` whether or not a notice came.

Under either placement the sentences of the Clock comment and of the base text's Lease
expiry comment that make finding a lease due and ending it one outcome at one `now` go. A
release or a renewal at the notice's own `now` is enough to make a guard fail, so neither
placement needs a second timestamp.

### Alternates

Each was checked as a whole patch, as the two forms were. The base variants above are
form (a) guarded and form (b) of open point 1.

**Form (a) without the `requires`.** Form (a) with the seventeen
`requires: now >= queue.latest` and their labels removed. "`now` never decreases" is
stated in the Clock comment as in form (b), and neither the Clock comment nor the Queue
comment says any longer that a rule requires anything. The Clock comment says instead:
"The queue holds the latest now a rule has read, queue.latest: every rule that reads now
sets queue.latest to it, and a rule that reads no now leaves it alone. An implementation
whose source can run back must not hand a rule the earlier reading."

**Form (a), held.** Form (a) with the hold written into the rules, and no `requires` on
time anywhere. It was drafted after the adviser's read of the Quint series. Its Queue
comment and field:

```text
-- latest is the latest time. Every rule that reads the clock takes the
-- greater of now and latest, stamps from that and sets latest to it,
-- so latest never decreases (see Clock). Like next_position it has no
-- first value until the module states the start of a deployment; a
-- first value at or before every reading holds nothing back.
entity Queue {
    next_position: Integer
    latest: Timestamp
}
```

The first paragraph of its Clock comment:

```text
-- Clock ----------------------------------------------------
-- now is the deployment's clock, read when a trigger is processed. The
-- module names no source for it. A reading can be earlier than one
-- before it; the queue's time never is. The queue holds the latest
-- time, queue.latest, and every rule that reads the clock takes
-- at = max(now, queue.latest), stamps from at and sets queue.latest to
-- it: a reading behind the latest time is held at the latest time, and
-- no action is rejected for its time. max is a black box, the greater
-- of two times. Three things follow, decided by the maintainer on
-- 2026-11-24.
```

The same `let` and the same `ensures` enter each of the fourteen rules that read the
clock, as in `Renew`:

```text
rule Renew {
    when: Renew(consumer, lease)
    let at = max(now, queue.latest)
    requires: lease.status = active
    requires: lease.consumer = consumer
    ensures: lease.expires_at = at + config.lease_ttl
    ensures: queue.latest = at
}
```

The three temporal triggers compare with the held time, and `LeaseLapsed` carries it:

```text
rule LeaseLapses {
    when: lease: Lease.expires_at <= max(now, queue.latest)
    let at = max(now, queue.latest)
    requires: lease.status = active
    ensures: LeaseLapsed(lease: lease, at: at)
    ensures: queue.latest = at
}
```

The three expiry rules read `at` and no clock of their own, so they carry neither the
`let` nor the `ensures`:

```text
rule LeaseExpiryParksPocket {
    when: LeaseLapsed(lease, at)
    -- Both restate LeaseLapses: it and this rule are one outcome at one
    -- time, at, so the lease it found active and due is still both, and
    -- neither can fail.
    requires: lease.status = active
    requires: lease.expires_at <= at
    let pocket = lease.pocket
    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
    requires: pocket.status = leased
    requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
    ensures: lease.status = expired
    ensures: lease.ended_at = at
    ensures:
        for record in pocket.held_records:
            Freed(lease: lease, record_key: record.key, ended_at: at)
    ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
    ensures: pocket.status = parked
}
```

The five invariants are those of form (a). The rest of the Clock comment says of the
queue's time what the base text says of `now`: it never decreases, it may repeat, an
outcome has one time, and the tick is stated in prose as in both base variants.

**`LeaseLapsed` carries the tick's `now`**, the stricter text of open point 5's first
reading, built on form (a). `LeaseLapses` ends with
`ensures: LeaseLapsed(lease: lease, at: now)`, and each expiry rule reads `at`. The
expiry rules then read no `now`, so they carry neither the `requires` nor the `ensures`
on `queue.latest`; `LeaseLapses` moves the latest time for the whole outcome.

```text
rule LeaseExpiryParksPocket {
    when: LeaseLapsed(lease, at)
    -- Both restate LeaseLapses: it and this rule are one outcome at one
    -- now, so the lease it found active and due is still both, and
    -- neither can fail.
    requires: lease.status = active
    requires: lease.expires_at <= at
    let pocket = lease.pocket
    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
    requires: pocket.status = leased
    requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
    ensures: lease.status = expired
    ensures: lease.ended_at = at
    ensures:
        for record in pocket.held_records:
            Freed(lease: lease, record_key: record.key, ended_at: at)
    ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
    ensures: pocket.status = parked
}
```

**A rule for a tick that moves time on**, open point 3's "yes" under form (a). The Clock
comment's sentence on an idle tick becomes "Every tick is an outcome, with or without
something due, and moves queue.latest on (TickMovesTimeOn)."

```text
-- Every tick is an outcome, with or without something due, and moves
-- the latest time on.
rule TickMovesTimeOn {
    when: Tick()
    -- Restates the clock: now never decreases (see Clock).
    requires: now >= queue.latest
    ensures: queue.latest = now
}
```

Alone it fails the gate: `allium.rule.unreachableTrigger: Rule 'TickMovesTimeOn' listens
for trigger 'Tick' but no local surface provides or rule emits it.` With the surface
below it passes. The rule moves the latest time on a tick; it does not fire the lapses or
the decays, which keep their temporal triggers.

**A Timekeeping surface**, one of open point 4's places. Under form (b) it has no
`provides:` clause, since no rule listens for `Tick`:

```text
-- The boundary with whatever sends the deployment its ticks; decision
-- 0019 records the service's ticker.
surface Timekeeping {
    provides:
        Tick()

    @guarantee NowNeverDecreases
        -- An outcome's now is at or after the now of every outcome
        -- before it, and may equal it. A rejected action is no outcome
        -- and does not move time on.

    @guarantee TickDrains
        -- A tick has one now and applies every lapse due at it, then
        -- every decay due at it, read from the state the lapses left.
        -- When it ends nothing is due at that now, so an entry a lapse
        -- creates with a zero TTL decays in the tick that made it. No
        -- action is processed inside a tick.

    timeout:
        LeaseLapses
        SupersededRecordDecays
        DeadLetterDecays
}
```

**The tick as rules**, the third of open point 4's places, built on form (b). `Tick()` is
a trigger the Timekeeping surface provides. One rule answers it:

```text
-- The tick. One rule finds every active lease due at the tick's now
-- and emits LeaseLapsed for each, carrying that now; the decays answer
-- LapsesApplied, which the same rule emits, and are read from the
-- state the lapses left. Allium 3 has no ordered form, so "the lapses,
-- then the decays" is stated here.
rule TickLapsesDueLeases {
    when: Tick()
    let due = Leases where status = active and expires_at <= now
    ensures:
        for lease in due:
            LeaseLapsed(lease: lease, at: now)
    ensures: LapsesApplied(at: now)
}
```

A second rule answers `LapsesApplied` and removes the due entries:

```text
rule TickDecaysDueEntries {
    when: LapsesApplied(at)
    let shed = SupersededRecords where expires_at <= at
    let letters = DeadLetters where expires_at <= at
    ensures:
        for entry in shed:
            not exists entry
    ensures:
        for letter in letters:
            not exists letter
}
```

The surface provides the trigger and lists no `timeout:`:

```text
-- The boundary with whatever sends the deployment its ticks; decision
-- 0019 records the service's ticker.
surface Timekeeping {
    provides:
        Tick()

    @guarantee TickDrains
        -- A tick has one now and applies every lapse due at it, then
        -- every decay due at it, read from the state the lapses left.
        -- When it ends nothing is due at that now.
}
```

The three expiry rules read `at`, as in the alternate above, and their labels name
`TickLapsesDueLeases`. `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays` and
the `timeout:` clause of `Consuming` are gone. The Clock comment's last paragraph becomes
"A tick is one outcome: Tick, every lapse and every decay its chain reaches, at the
tick's now, and the invariants hold after the whole of it. A tick is an outcome even when
nothing is due."

What it binds: the rules, and not a comment, give a tick one `now`, carried as `at`
through the lapses and the decays, and no lapse or decay can fire except from `Tick()`,
because no rule has a temporal trigger.

What it does not bind: the order, and with it the drain. `TickLapsesDueLeases` emits
`LapsesApplied` in the same rule as the `LeaseLapsed`s, and Allium 3 orders neither the
emissions of one rule nor the chains they start. A dispatcher could run
`TickDecaysDueEntries` before a lapse's `Freed` rule has made a zero-TTL entry, and end
the tick with that entry due at its `now`. So "the lapses, then the decays", read from
the state the lapses left, and "When it ends nothing is due at that now" remain prose in
this alternate too: in the rule's comment, the Clock comment and the `TickDrains`
guarantee.

What it costs:

- Three rule names disappear, which the obligation tags of the Rust's tests, the
  double's rule tables and tests, both implementations' comments and the double's notes
  cite.
- A tick is one trigger chain, and the draft's convention calls one chain one outcome,
  so the alternate cannot say "several outcomes". It does not by that give open point
  2's "one outcome" either. Allium's reference keeps the effects of earlier rules when a
  chained precondition fails: "The chain stops; previous rules' effects still apply". So
  whether a tick that stops partway leaves nothing applied still has to be said in prose,
  with what that asks of both implementations.
- A tick is an outcome even when nothing is due, so open point 3 is answered "yes".
- It needs the Timekeeping surface.
- "No action is processed inside a tick" is still a sentence of the Clock comment.

### The checks

At `e3744d1`, with this ticket's uncommitted changes under `docs/` and `tickets/` in the
worktree and nothing else changed. Each patch was applied to the worktree's
`docs/specs/pachinko.allium` with `git apply`, checked, and reversed with `git apply -R`.
The table is the fourth run of the driver, and that run covers all eight patches: the
draft texts were revised after each of two rounds of review, and the last run prints each
positive control before the check it guards. An unfiltered `git status --short` before
any patch listed this ticket's five files and nothing under `docs/specs`. After each `git
apply`, `git status --short docs/specs` listed the module as modified. After each
reversal it printed nothing.

| Patch | `git apply` | `just check-specs` | `just analyse-specs` | `git apply -R` |
| --- | --- | --- | --- | --- |
| Form (a) | exit 0 | exit 0, `allium check: 1 specifications, no diagnostics and no findings.` | exit 0, `allium analyse: 1 specifications, no diagnostics and no findings.` | exit 0 |
| Form (b) | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| Form (a) without the `requires` | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| Form (a), `LeaseLapsed` carries `at` | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| Form (a) with `TickMovesTimeOn` and no surface | exit 0 | exit 1, the diagnostic quoted above | exit 1, the same diagnostic and the finding `unreachable_trigger: Trigger 'Tick' is not provided by any surface` | exit 0 |
| Form (a) with `TickMovesTimeOn` and the Timekeeping surface | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| Form (b) with the Timekeeping surface | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| Form (b), the tick as rules | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| Form (a), held | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |

The ninth row is a fifth run of the driver, of that one patch, at `1b7c51a` with this
record and its ticket changed and uncommitted. There the unfiltered `git status --short`
before the patch listed those two files, `git status --short docs/specs` listed the
module after the `git apply`, and it printed nothing after the reversal. The first eight rows are still the fourth run.

The gates check syntax and structure. They accept a comment whatever it says, so they
show nothing about the wording of the Clock comment, and they do not show that an
implementation meets it. A pass of "the tick as rules" shows that its rules parse and
that every trigger has a provider and a listener; it does not show that a tick drains.

## Consequences

Each consequence follows from the ruling or the open point its line names, and holds only
if that point is ruled as the line says. The follow-up tickets land them; this record
lands none.

- **The specification.** Under every form it gains a Clock comment and the words due,
  tick and outcome, and the Lease expiry comment and `ExpiryRecoversWithinTtl` are
  reworded around the tick (rulings 1 to 3). Under the guarded form it also gains
  `Queue.latest`, a guard and an effect in seventeen rules, and five invariants. Under
  the held form it gains `Queue.latest`, a `let` and an effect in fourteen rules, `at` on
  `LeaseLapsed`, the temporal triggers' comparison with the held time, and the same five
  invariants. Under either base text no other guard or effect of a rule changes. Other
  answers change more: sub-point 1c's other answer adds the `requires` and the `ensures`
  to six rules, `TickMovesTimeOn` is a new rule, the alternate in which `LeaseLapsed`
  carries `at` rewrites the expiry rules' guards and effects, and "the tick as rules"
  replaces the three temporal rules. The lapse intent, if it is ruled in, changes rules
  as well.
- **What a caller can see.** Under the base text and with today's source, nothing a
  caller can see changes for as long as that source does not run back. After a backward
  step of the source, the Rust's stamps under the base answers to sub-point 1c and open
  point 3 would differ from today's, because today its hold moves on outcomes the base
  text does not count. Two examples. The hold stands at 100; an idle tick reads 200, the
  source goes back to 150, and a pull is granted: today the grant is stamped 200, and
  under the base text 150. The hold stands at or below 100; a publish of a new key is
  accepted at 500, the source goes back to 100, and a lease is renewed: today it is
  extended from 500, and under the base text from 100. Under the other answers to 1c and
  open point 3 the stamps are today's. Other open points change more than stamps: the source (open point 7)
  changes what a lease does across a step or a suspend, open point 4 can change what a
  tick reports, and the lapse intent changes when a lease ends.
- **The Rust library.** The hold stays with anchored monotonic (ruling 4); what becomes
  of it under "wall clock with refusal" is open point 7's. A refusal must not move it
  (ruling 1),
  so each refusal that reads the clock today moves its read; the findings under
  [What the two implementations do today](#what-the-two-implementations-do-today) list
  them. Sub-point 1c decides whether an accepted publish that stamps nothing still moves
  the hold, and open point 3 whether `tick_counting` keeps the reading of an idle tick.
- **The service.** If the maintainer confirms anchored monotonic (open point 7),
  `SystemClock` becomes an anchored monotonic clock behind the existing `Clock` trait:
  `pachinko` reads `SystemTime` once and adds `Instant`'s elapsed time. libpachinko still
  performs no effect, and no second trait is needed, so that is not a new kind of effect.
  Its stamps are then calendar time as right as the wall clock was at the anchor reading
  and as the monotonic clock has run since, and they no longer follow a later correction
  of the system clock
  ([the worked example](#a-worked-example-a-correction-after-start)). If the wall clock
  stays the source, `SystemClock` stands as it is. The queue's hold stays in front of an
  anchored clock (ruling 4) and of today's wall clock.
- **The double.** It holds no latest time today and lets its fake clock run back. Ruling
  1 means its queue must not hand a rule a `now` earlier than the last. Under the held
  form the hold is in the rules, and so in the double's rule tables. Under the other
  forms it is a hold in front of its rules, if the double gains a real clock or keeps a
  fake that can run back; if "wall clock with refusal" is ruled, it is whatever that
  option is ruled to do with an earlier reading (open point 7). The guarded form adds a
  second reason: the double's tables answer a failed `requires` with a refusal, and the
  restating guard must never be the thing that fails. Whether the
  double gains a real clock is open point 7's question.
- **The scenario catalog.** S085 stays as the probe that a refusal does not move the
  hold. Each further finding that a refusal moved it gains a row. S066 and S067 keep
  pinning branch A unless the lapse intent is ruled in.
- **The Quint model.** It has no clock yet. The Quint series' clock ticket, QM09, adds it
  after the specification changes, and picks its clock by what the landed rules do with a
  reading behind the latest time (open point 1). Held: two values, `clock` and `now`, and
  the ticket that replays the model's timed traces against the Rust, QM11, can replay a
  backward step of the clock if the model's reading steps, its first `now` and its floor
  are the Rust's. Refused: the same two values, four properties the series has written
  fail as written with the clock behind, and QM09 stops; QM11 replays forward advances
  only. Only stated: one value, on which a negative advance changes nothing; QM11 replays
  forward advances only, and the Rust's hold stays covered by its own unit test and
  proptest walk. Form (a) without the `requires` is none of the three, and QM09 stops and
  asks. QM09 takes open point 3's answer from the landed Allium and stops if it gives
  none; the series is written against an idle tick that fires no rule.
- **Other tickets.** The start rule of `tickets/T47-start-rule-and-config-bounds.md`
  creates the `Queue`, so under any form that keeps the latest time it gives `latest` its
  first value. Under the guarded form that value is at or before the first `now` a rule
  reads. A value that is not below every reading also departs from the Rust, whose
  `latest` starts at 0, at the first backward step of the clock, and QM09 says such a
  model cannot be replayed over a negative advance (open point 1, "The first value of
  `latest`").
  `tickets/T43-caller-contract.md` makes the lease id a UUIDv7 and leaves the source of
  its timestamp as a point to put. If that source is the specified `now`, then under
  anchored monotonic it is the anchored time and not the wall clock's reading, and under
  pure monotonic it would not be a calendar time at all.
  `tickets/T39-decide-q2-q6.md` rewords the Lease expiry comment too; whichever lands
  second starts from the other's merged text. `tickets/T49-pocket-position-when-active.md`
  changes `Pocket.position` and leaves the `Queue` entity alone. T43's follow-up and
  `tickets/T45-drop-joining.md` add notes to decision 0019, as
  [Where decision 0019 is marked](#where-decision-0019-is-marked) says.

## What would reopen this

- State that outlives the process. An anchored clock takes a new anchor at each start, so
  the first `now` after a restart can be earlier than a stamp stored before it. The hold
  would then have to be stored with the state. Storage is excluded from the module today.
- More than one process stamping the same queue: stamps from two clocks cannot be
  compared by one process's hold.
- A platform where the monotonic clock stops while the machine is suspended, if a
  monotonic source is ruled and leases are expected to lapse on wall time across a
  suspend ([the sources](#the-clock-sources-compared) say which platforms those are).
- A requirement, arising after open point 7 is ruled, that `shed_at`, `nacked_at`,
  `granted_at`, `ended_at` and `expires_at` be true calendar time, for instance for an
  operator who reads them against other systems' logs.
- The lapse intent ruled in: the tick would no longer lapse leases, unless the hard bound
  of its point 3 is kept, and the Clock comment and decision 0019's branch A change with
  it.
- A version of Allium with a form for a value that never decreases: form (b)'s prose, or
  form (a)'s guards, could become one declaration.

## Related pages

- [Tick order](../explanation/tick-order.md)
- [Specifications](../explanation/specifications.md)
- [Testing](../reference/testing.md)
- [Configuration](../reference/configuration.md)
- [Decision 0003: Effects behind traits](0003-effects-behind-traits.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](0019-service-runtime-tokio-and-http.md)
- [Decision 0020: A held record stays held until its lease ends](0020-held-set-until-lease-ends.md)
- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Decision 0023: Where the pocket order lives](0023-pocket-order.md)
- [`pachinko.allium`](../specs/pachinko.allium), the root module
