---
title: "Decision 0026: The clock model"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_clock_model]
requires: []
---

# Decision 0026: The clock model

> **Status: accepted (ruled 2026-12-07 and 2026-12-08 under `tickets/T42-clock-model.md`).**
> The queue keeps its latest time, and every rule that reads the clock takes the greater
> of its reading and that time (the answer "Form (a), held"). The tick is stated on a
> `Timekeeping` surface with a rule of its own, in a ruled order and with a ruled report,
> and anchored monotonic is the service's clock source. The change lands in
> `tickets/T55-land-clock-model.md`; this record still changes no rule of the
> specification, no crate and no line of the double.

**Landed, 2026-12-09.** `tickets/T55-land-clock-model.md` landed the ruled specification,
the library and service clock and tick changes, the Python double changes, and the
planned adjustments to the Quint series.

**Note, 2026-12-26 (amended by [decision 0037](0037-one-crate-one-queue.md)).** The ruling
stands and the code follows it: anchored monotonic, held at the queue's latest time. The
library, the `Clock` trait and `SystemClock` that some passages name are gone, and the
queue reads tokio's clock itself.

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
- A lease or a shed entry is **due** when its `expires_at` is at or before `now`. Under
  the ruled form that is the tick's time, the greater of its reading and the latest time.
- A **tick** is the process that applies the lapses and the decays.
- The **hold** is what the Rust library does today: its `now` is the clock's reading held
  at the latest reading so far, `now = max(reading, latest)`.

### The rulings (all 2026-11-24)

These are the maintainer's, and they are where this record started. They are kept as
they were worded then. The rulings of 2026-12-07 and 2026-12-08, on the points these
five left open, are under [Decision](#decision); the first of them restates the wording
of rulings 1 and 4 below.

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

"Starting position" in ruling 4 meant the option the draft was built on and the others
were compared with, and not yet the final choice of source. It was confirmed as the
source on 2026-12-08 ([Open point 7](#open-point-7-the-source)).

On 2026-12-05 the maintainer deferred the four questions of
[Tick order](../explanation/tick-order.md) to this record
(`tickets/T41-tick-order-investigation.md`, "The maintainer's response"). They were ruled
on 2026-12-08, under [The order of work within a tick](#the-order-of-work-within-a-tick).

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

Three findings came out of this reading and were put to the maintainer with the open
points. What was ruled on them is under [The findings](#the-findings):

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
  third and fifth rows above. Sub-point 1c under open point 1 says which the
  specification wants.

## Decision

**Ruled by the maintainer on 2026-12-07 and 2026-12-08**, at step 6 of
`tickets/T42-clock-model.md`. Every point this record put has an answer. The answers are
quoted here as that ticket's hand-back notes record them, under "The maintainer's ruling
(step 6)", each with its date.

The points were put as question dialogs, and each answer but one is the option the
maintainer selected. The exception is the answer on how the three time triggers are
written, which selects no option and leaves the choice to the drafting agent
([The two questions review T42-2 raised](#the-two-questions-review-t42-2-raised)). In
the dialogs of 2026-12-08 the drafting agent's own recommendation was marked on an
option. An answer that ends "(Recommended)" is an option so marked, which the
maintainer was free to take or not. An outside adviser's reading was shown beside each
question as advice, and is part of no answer. Except for one note, quoted under open
point 4, the hand-back records no reason given with an answer. So what this record keeps
for each option not taken is what it would have given and what it would have cost, as it
was weighed before the ruling, and not a reason the maintainer stated.

| Point | Ruled | Date |
| --- | --- | --- |
| Open point 1: what the rules do with a reading behind the latest time | "Form (a), held" | 2026-12-07 |
| Sub-point 1c: which accepted outcomes move the latest time | "Only rules that read now" | 2026-12-07 |
| Open point 2: is a tick one outcome, or several | "Several outcomes" | 2026-12-07 |
| The draft's own two statements: an outcome has one time, and no action is processed inside a tick | "Both stand" | 2026-12-07 |
| Open point 3: does a tick with nothing due move time on | "Yes" | 2026-12-07 |
| Open point 4: what a tick reports | "Leases and two counts" | 2026-12-08 |
| Open point 4: what the double's report does | "Narrows to counts" | 2026-12-08 |
| Open point 4: where the tick is stated | "Surface plus a tick rule" | 2026-12-08 |
| The order within a tick, 1: the primary order of the lapses | "Earliest expires_at (Recommended)" | 2026-12-08 |
| The order within a tick, 2: the tie-break at equal `expires_at` | "Grant order (Recommended)" | 2026-12-08 |
| The order within a tick, 3: the shed entries of several lease ends | "By lapse order (Recommended)" | 2026-12-08 |
| The order within a tick, 4: the due decays | "Category, then expiry" | 2026-12-08 |
| Open point 5: the expiry rules' two repeated guards (N37) | "Restatements, time carried (Recommended)" | 2026-12-08 |
| Open point 6: the lapse intent, whether the behaviour changes | "No change" | 2026-12-08 |
| Open point 7: does anchored monotonic stand on the evidence | "Anchored monotonic stands (Recommended)" | 2026-12-08 |
| Open point 7: must the stamps be calendar time | "Calendar-shaped is enough (Recommended)" | 2026-12-08 |
| Open point 7: does the double gain a real clock | "Guidance only (Recommended)" | 2026-12-08 |
| Open point 7: is "wall clock with refusal" the reading this record gave it | "Yes (Recommended)" | 2026-12-08 |
| Finding: a publish refused for an equal rank moves the Rust's latest time | "Fix it in the follow-up (Recommended)" | 2026-12-08 |
| Finding: the tie among equal `shed_at` in the capacity order | "Leave open for now (Recommended)" | 2026-12-08 |
| Where decision 0019 is marked with its dated note | "Here, with this record" | 2026-12-08 |
| The follow-up tickets' split and base | "One ticket, on quint-spec (Recommended)" | 2026-12-08 |
| Who rewrites the Quint series' text that the answers on open point 4 change | "T55 rewrites them" | 2026-12-08 |
| From review T42-2: how the three time triggers are written, against the held time or bare | "Which option would be considered most correct and would lead to an implementation that is the most correct?  Remember that you own the spec and the implementation." | 2026-12-08 |
| From review T42-2: whether an implementation may read its clock on the way to a refusal and discard the reading | "State only (Recommended)" | 2026-12-08 |

The one text that follows every answer is under [The ruled text](#the-ruled-text).
`tickets/T55-land-clock-model.md` lands it, with the code. This record still changes no
rule of the specification, no crate and no line of the double.

### Open point 1: where "`now` never decreases" lives

**Ruled, 2026-12-07: "Form (a), held".** The rules hold a reading that is behind the
latest time. `Queue` gains `latest: Timestamp`. `now` is the clock's reading, and a
reading can be earlier than one before it. Each of the fourteen rules that reads the
clock takes `let at = max(now, queue.latest)`, stamps from `at` and ensures
`queue.latest = at`. The three temporal triggers compare `expires_at` with
`max(now, queue.latest)`. `LeaseLapsed` carries `at`, and the three expiry rules read it.
No rule has a `requires` on time. Five invariants say that no stamp of a past event
(`granted_at`, `ended_at`, `shed_at`, and `nacked_at` on a held record and on a dead
letter) is later than `queue.latest`. An `expires_at` is a time plus a TTL and is later
by design, so no invariant covers it.

**The answer restates the wording of rulings 1 and 4 of 2026-11-24.** Ruling 1 said
"`now` never decreases", and ruling 4 said "The specification states only that `now`
never decreases" and "The hold stays as a backstop". Under the ruled form `now` is a
reading that may be behind an earlier one, and what never decreases is the queue's time,
`queue.latest`. The hold is no longer a backstop that an implementation keeps outside
the module: it is in the rules. The rest of the two rulings stands as worded: time never
runs back, a refusal does not advance it, and the specification names no source.

What the held form gives:

- The hold is in the specification. A reading behind the latest time is held at the
  latest time, and no action, lapse or decay is refused or held back for its time.
- "A refusal does not advance it" is a fact about state. A rejected action fires no rule
  and leaves `queue.latest` alone.
- The Quint series can replay a clock that steps back. The series frames this point by
  another question than which form the text is called.
  `.scratch/quint-model/QM09-clock-timestamps-decay.md`, "How the clock moves", says "The
  row is chosen by what the landed rules do with a reading behind the latest time", "not
  by which of T42's forms the text is called. Keeping the latest time as state does not
  settle it." It has three rows: the Allium keeps the latest time and holds such a
  reading; it keeps the latest time and refuses it; or it only states that `now` never
  decreases. The held form is the first row, "with a rule that moves the latest time on
  to the greater of the two": two values in the model, `clock` and `now`. Of that row
  `.scratch/quint-model/QM11-replay-lapses-and-time.md`, "Which `advance` steps are
  replayed", says "That is what the Rust does, so a negative advance can be replayed",
  provided the model's steps that read the clock, its first `now` and its floor at 0 are
  the Rust's. The Rust holds today (`fn now` in `crates/libpachinko/src/queue.rs`). Those
  are tickets' designs and not rulings; they are given because this answer selects among
  them.

What it costs:

- The text: fourteen rules gain the `let` and stamp from `at`, and `LeaseLapsed` carries
  `at`. `max` is a black box, as `min` already is in the module.
- The rulings' words, as above.
- A first value for `latest`, which is not ruled (below).
- Found after the ruling, by review: with the triggers the held form gives the three
  time rules, the pinned planner no longer classes those rules as temporal. This was not
  among the costs shown when the answer was given. It was put on 2026-12-08, and the
  ruled triggers stand
  ([The two questions review T42-2 raised](#the-two-questions-review-t42-2-raised)).

The held form was drafted after the first asking, on 2026-12-07, following an outside
adviser's read of the Quint series. It was neither of the two variants the ticket asked
for, which were the guarded form and form (b).

**Not taken.** Elsewhere in this record "form (a)" with no other word means the guarded
form.

- **Form (a), guarded: the rules refuse a reading behind the latest time, read
  literally.** The ticket's sketch. `Queue` gains `latest`, and each of the seventeen
  rules that reads `now` gains `requires: now >= queue.latest` and
  `ensures: queue.latest = now`, with the same five invariants. The `requires`, the
  `ensures` and the invariants were that ticket's suggestion and not a ruling.
  - The guards are meant never to fail. The draft says `now` is "the deployment's clock
    as the rules see it" and is never earlier than `queue.latest`. That holds only if
    whatever hands a rule its `now` has already held it at the latest, so the hold stays
    outside the module and each guard restates it. Each guard also gives the double's
    rule tables one more answer that only a hand-built dispatch reaches, as N14, N26 and
    N37 describe for the others.
  - A guard that does fail holds back or loses a due lapse or a due decay, and nothing
    reports it. The `requires` sits on the three temporal rules and the three expiry
    rules too. Allium's reference says of a failed precondition "For temporal/derived
    triggers: The rule simply does not fire; no error" and "For chained triggers: The
    chain stops; previous rules' effects still apply"
    (`allium-skill-reference/allium/language-reference.md`, "Preconditions (requires)").
    An example: a lease is granted at 80 with `lease_ttl = 10`; a publish that supersedes
    at 100 moves `queue.latest` to 100; the source then reads 90. The lease is due at 90,
    and `LeaseLapses` fed 90 does not fire; fed the held 100 it does. The lapse may be
    lost and not only delayed: the reference gives a temporal trigger "fire-once
    semantics" and says "Temporal triggers fire once when the condition becomes true", so
    a firing that the guard rejects at a raw 90 has no stated retry when the reading
    reaches 100. An action fed the raw reading is rejected for its time, which is the
    "wall clock with refusal" option. The draft said in its Clock comment that the
    `requires` "is not a refusal", that "no lapse or decay is held back by it", and that
    "An implementation whose source can run back must not hand a rule the earlier
    reading." Those sentences are comments, and the checker reads only the `requires`.
  - Read as the rules stand, it is QM09's second row, the Allium "refuses a reading
    behind it", and QM09 says "This row is not complete, in two respects, and nothing
    here settles either." Properties the series has written say a step is answered
    whatever the clock reads, and with the clock behind they fail as written:
    `PublishAnsweredByOneRule`, `NeverRefusedForCapacity`, `MarksStandHoweverLeaseEnds`
    and its release variant. `TickIsItsStages` asks that nothing is due after a tick, and
    for a tick whose read is refused "the property has no case for it". Under this row
    QM11 "replays forward advances only" (QM09, "What QM11 needs, either way").
- **Form (a) without the `requires`: the rules neither hold it nor refuse it.** The
  field, the `ensures: queue.latest = now` and the five invariants stay; the seventeen
  guards go, and "`now` never decreases" is stated in the Clock comment. It gives the
  checkable bound on past stamps with no guard that can hold anything back. But nothing
  in its rules stops `queue.latest` from moving back, so the five invariants hold only if
  no rule is handed a `now` earlier than the last: with a grant stamped 100, a renewal
  handed 90 sets `queue.latest` to 90 and breaks `GrantedNotAfterLatest`. That condition
  is prose. It is none of QM09's three rows, and QM09 says that when the Allium's lines
  decide for none of them it stops and asks.
- **Form (b): the specification only states it.** A Clock comment says that an outcome's
  `now` is at or after the `now` of every outcome before it. No state, no guard and no
  invariant is added. It is the smallest change, and Allium's own reference lists
  monotonicity, "the watermark never decreases", among the properties an invariant cannot
  express and sends it to prose (`allium-skill-reference/allium/language-reference.md`,
  "Recognising expressible invariants"). But nothing in the checked text carries the
  property, and a test cites a comment, not a rule or an invariant. "A refusal does not
  advance it" is prose too: the draft words it as "the next outcome's `now` is bounded by
  the last outcome's, never by the time a rejected action arrived". It is QM09's third
  row, one value, on which a negative advance "is a step no rule answers and changes
  nothing". QM11 then replays forward advances only, and says of the Rust's hold that it
  "stays covered by `now_never_goes_back_when_the_clock_does` and by the proptest walk's
  backward advances".

**The first value of `latest` is not ruled.** `Queue` has none until the module states
the start of a deployment, which the start rule of
`tickets/T47-start-rule-and-config-bounds.md` will do. The five invariants say nothing of
`latest` while the queue holds no lease and no entry, so they do not fix it. The ruled
text's Queue comment says so, and adds that "a first value at or before every reading
holds nothing back". Under the held form a later first value holds nothing back either;
it is stamped in place of the reading. The Rust's `latest` starts at `Timestamp`'s
default, 0 (`crates/libpachinko/src/queue.rs`, `Queue::new`), below every reading, while
the library's walk starts its clock at 1,000 (`START` in
`crates/libpachinko/tests/queue/walk.rs`). QM09 says what a first value at the clock's
start costs: "from 1,000, an advance by -50 and then the first step that reads the clock
leave the Rust's latest time at 950 and such a model's at 1,000", and such a model
"cannot be replayed over a negative advance". So a first value that is not below every
reading departs from the Rust at the first backward step.

**Sub-point 1c, ruled 2026-12-07: "Only rules that read now".** A rule that reads no
clock leaves `queue.latest` alone. When this was ruled, fifteen rules of the module read
no `now`. Six of them started an outcome of their own: the two joins,
`PublishIntoNewPocket`, `PublishNewKey`, `DeferBehindHeldVersion` and
`PullFindsNoPocket`; the rest are reached by a chain. `tickets/T45-drop-joining.md` has
since removed the two join rules ([decision 0027](0027-no-joining.md)), which leaves
thirteen, four of them starting an outcome.
So a publish into a new pocket leaves the latest time alone, as a rejected action does:
it stamps nothing, and a rule after it takes the greater of its own reading and the
latest time, whatever the clock read when that publish was processed. With the answers
on open points 3 and 4 this has no exception, because the rule that moves the latest
time on a tick reads the clock.

- What it changes in the Rust: its three accepted publishes that stamp nothing (a new
  pocket, a new key, a deferral) read the clock and move the hold today, and stop moving
  it. The double reads no clock on them today.
- Not taken: every accepted outcome moves the latest time. The six rules above would
  have gained the same `let` and `ensures`, and the Rust would have gained clock reads it
  does not have today: the comment on `Walk::now` in
  `crates/libpachinko/tests/queue/walk.rs` says the queue reads its clock "never in a
  refused lease action, a `NoPocketAvailable` pull or an `Advance`". So the two
  answers pulled the Rust in opposite directions.

The difference between the two answers shows only when an implementation's clock source
runs back, and then as which time the hold stands at;
[Consequences](#consequences) gives the case in which the Rust's stamps will differ from
today's.

**What the module can now say of a reading no rule used.** An implementation that keeps a
reading before it knows whether the action is accepted, as the Rust does today on a
publish refused for an equal rank, moves its hold on a refusal while no rule fires. Under
the three forms not taken the specification would have seen only the `now` a rule reads,
and could not by itself have required that the hold stay where it was; scenario S085,
which sets the fake clock back after a refusal and renews, would have stayed a probe from
outside the model. Under the held form the module says it. The hold is `queue.latest`; a
rejected action fires no rule and leaves it alone; and the next rule takes the greater of
its own reading and that. S085 is then a trace of the module: the latest time is 100, an
action is rejected while the clock reads 500, the clock reads 100 again, and a renewal
takes `at = max(100, 100)` and extends the lease from 100.

### Open point 2: is a tick one outcome?

Two things were asked here.

**Whether the tick's lapses and decays are one outcome or several. Ruled, 2026-12-07:
"Several outcomes".** Each lapse, with its expiry rule and its `Freed` rules, is one
outcome, and each decay is one outcome, all at the tick's time. The invariants hold after
each. This is what the module's three temporal rules already say, and what the double
does: it checks its invariants and commits after each. A tick that stops between two
outcomes leaves a valid state with the rest still due, and the next tick takes it. The
order of the lapses shows in which prefix was applied
([Tick order](../explanation/tick-order.md), "A tick that stops partway"), and that order
is now ruled.

The answer covers a stop between two outcomes and not a stop inside one. Each lapse must
itself be applied whole, and the Rust does not do that today: `lapse` ends the lease and
clears its consumer before it calls the caller-supplied `PocketRecords::end_lease`, and
moves the pocket out of leased only after that call returns, so a panic there, if it is
caught, can leave a leased pocket with no active lease
(`crates/libpachinko/src/queue/expiry.rs`, `lapse`;
`crates/libpachinko/src/queue/pockets.rs`, `lapse`). That was reported with this point
and no answer speaks of it.

Not taken: one outcome. The invariants would hold after the whole tick, and a tick that
stops partway would leave nothing applied. Neither implementation gives that today. The
Rust applies a tick in one call with no error return, but it has no rollback: the same
panic in `PocketRecords::end_lease`, after an earlier lapse, leaves that lapse applied.
The double commits each outcome as it goes. So that answer asked the Rust either for a
rollback or for a statement that a tick does not stop partway, and the double for one
commit for the whole tick. It would have made the lapse order invisible in failure. A
durable store would have had to apply any number of lease ends in one step; decision 0020
already lists "A durable store that cannot reconcile a held set at the lease's end as one
step" as a reason to reopen.

**The draft's own two statements. Ruled, 2026-12-07: "Both stand".** The draft said that
an outcome has one time, which the module says nowhere today, and that no action is
processed inside a tick. Both are in the ruled text. The second is more than ruling 3
needs. Ruling 3 needs only that no action that grants a lease or sheds an entry comes
between the tick's lapses and its end: a pull there could grant a lease that is due at
once when `lease_ttl = 0`, and the tick would then end with something due at its time. A
join between two lapses grants nothing and sheds nothing, and breaks no ruling. The
stronger statement is what both implementations do today when they are used serially: in
the Rust one owner applies one call at a time, and the double's `tick()` is one
synchronous call, with no lock of its own. Not taken: narrowing the second statement to
what ruling 3 needs, or dropping either.

### Open point 3: does a tick with nothing due move time on?

**Ruled, 2026-12-07: "Yes".** Every tick moves the latest time on, with or without
something due, and the next rule's time is at or after it. This is what the Rust does
today: its `tick_counting` calls `self.now()` before it looks for anything due and keeps
the reading. The double reads its clock on such a tick and keeps no latest time today.

The latest time is state under the held form, so an idle tick that moves it either fires
a rule or is said in a comment alone, with no rule that writes `queue.latest`. With "Only
rules that read now" the second would have been the one case where the latest time moves
and no rule fires. The answer on open point 4 settles it: the tick has a rule of its own,
`TickMovesTimeOn`.

The Quint series left this point to the ruling. After a tick that finds nothing due,
QM09 says, "the clock is what the landed Allium says of T42's open point 3; if it says
nothing, that is a ruling with no row, and step 2 stops".

Not taken: no. A tick that finds nothing due would have been no outcome, as a rejected
action is none, and would have left `queue.latest` alone; the Rust would have stopped
keeping the reading of an idle tick. The difference shows only when the clock source runs
back after an idle tick. With the hold at 100, an idle tick reads 200, the source then
reads 150, and a pull is granted. Under "no" the grant would have been stamped 150,
earlier than the time of a tick that had already ended. As ruled it is stamped 200, as
the Rust stamps it today.

### Open point 4: what a tick reports, and where the tick is stated

Today no surface names the tick. The Rust's `TickReport` gives the lapsed leases and two
counts; the double's gives the lapsed leases and the decayed entries themselves (N33).

**What a tick reports. Ruled, 2026-12-08: "Leases and two counts".** A tick reports the
leases it lapsed, the number of superseded records it removed and the number of dead
letters it removed, as the Rust answers today. The maintainer added a note to the
selection, quoted as it was received:

> We should go with option 2 or option 3. Given our performance

The note ends there as received. It was asked for again with a later dialog, and no more
of it was given. The selection stands as the answer, and this record does not guess at
the rest of the note.

**What the double's report does. Ruled, 2026-12-08: "Narrows to counts".** The double's
report gives the decayed entries today, which is more than the specification will say. It
keeps the lapsed leases, and in place of the entries it gives the two counts.

Not taken, for the double's report: that the double keep reporting the decayed entries
themselves, which is more than the specification says and from which the two counts
follow.

Not taken, for the report:

- Not stated. The module would have said that it does not say what a tick reports, and
  each implementation would have kept its own.
- The lapsed leases and the decayed entries, as the double answers today. A test could
  then say which entry decayed. The Rust's `TickReport` would have had to carry the
  entries, which it only counts. `TickReport` is public unconditionally, while
  `SupersededRecord`, `DeadLetter` and `ShedReason` are exported only behind the
  `testing` feature (`crates/libpachinko/src/queue.rs`) until the ruling on open question
  2 lands, which is `tickets/T39-decide-q2-q6.md`, deferred. So that answer would have
  brought that export forward.

**Where the tick is stated. Ruled, 2026-12-08: "Surface plus a tick rule".** A new
`surface Timekeeping`, with no `facing` clause, provides `Tick()`, and a new rule,
`TickMovesTimeOn`, answers it and sets `queue.latest` on every tick. So the answer to
sub-point 1c has no exception: the idle tick's move is a rule's. The surface carries the
tick's properties as named guarantees and lists the three temporal rules under
`timeout:`, so that the decays are listed on a surface for the first time. Tests cite a
guarantee by name, as they cite `HeldRecordsOldestFirst`.

This answer was neither the outside adviser's reading nor the drafting agent's
recommendation. The adviser's reading was the surface with named guarantees and no rule
for the tick, with the Clock comment alone as a second that also fits. What the answer
costs, as the dialog gave it:

- An idle tick fires a rule, and the Quint series is written against an idle tick that
  fires none. So the series' shared rule 4 is rewritten:
  `.scratch/quint-model/README.md` gives its `Rule` type "one variant for each Allium
  rule" and says "from QM09, `advance` and a `tick` with nothing due move only the
  clock". So are QM11's sentence that for a tick "`fired` is empty exactly when
  `TickReport::is_empty()`" and QM09's two properties `UnansweredStepChangesNothing` and
  `TickIsItsStages`.
- The double's rule table gains the rule.
- The module has 33 rules, where it has 32 today.

The maintainer assigned the rewrite of the series' text on 2026-12-08: "T55 rewrites
them". By the ticket's hand-back that puts the series' README, QM09, QM11 and QM12 in
T55's files; T42 changes only what blocks QM09 there, from T42 to T55.

Two more things follow from the answer, and neither is softened by it:

- The rule moves the latest time. It does not fire the lapses or the decays, which keep
  their temporal triggers. So that a tick has one time, that the lapses come before the
  decays, that the tick drains and that time acts "only in a tick" are still sentences of
  the Clock comment and of the guarantees. A guarantee is a comment under a name. Nothing
  in the rules or the checker holds a reader to them, and a reader who follows only the
  rules could decay a zero-TTL entry between two ticks.
- The new guarantees oblige the Quint model, which by decision 0022 checks "Every
  invariant and every guarantee of the Allium the model has reached, as a property under
  its Allium name, transcribed whole". The ruled text has four new guarantees and five
  new invariants.

Not taken, for where the tick is stated:

- **In the Clock comment only.** The three temporal rules keep their own `when:` clauses
  and no surface names the tick. The idle tick's move would have been a sentence, with no
  rule that writes `queue.latest`.
- **On a surface, with no rule for the tick.** The same surface and guarantees, and the
  idle tick's move said in prose. It is the text under "A Timekeeping surface" in
  [Alternates](#alternates), and the adviser's reading.
- **In rules ("the tick as rules").** `Tick()` starts one rule that emits `LeaseLapsed`
  with the tick's time for each active lease due, then `LapsesApplied`; a second rule
  answers `LapsesApplied` and removes every due entry. The three temporal rules and the
  `timeout:` clause of `Consuming` go. It is the only checked text in which rules, and
  not a comment, give the tick one time and keep the lapses and the decays out of
  everything but a tick. It does not bind the order or the drain either. It lost three
  rule names (`LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`), which the
  obligation tags of the Rust's tests, the double's rule tables and tests, both
  implementations' comments and the double's notes cite. And it makes a tick one trigger
  chain, which the draft's convention calls one outcome, so it cannot say "Several
  outcomes". It is under [Alternates](#alternates).
- **On the operator surface** that `tickets/T39-decide-q2-q6.md` will add for the shed
  queues. T39 is deferred until after the MVP, so no text for it could be checked. That
  surface is read-only by T39's ruling, "nothing the operator does changes state", so it
  could carry a guarantee about the tick but not a `Tick()` the operator provides.

[Decision 0025](0025-caller-contract.md), ruled under `tickets/T43-caller-contract.md`,
says what pull, renew, ack, nack, publish and release answer. What a tick reports is this
record's.

### The order of work within a tick

Ruling 3 already had the lapses before the decays. On 2026-12-05 the maintainer deferred
the four questions of [Tick order](../explanation/tick-order.md) to this record, and
they were ruled on 2026-12-08. That page gives the worked examples and what each option
costs each implementation; this record does not repeat them.

1. **The primary order of the lapses of one tick. Ruled: "Earliest expires_at
   (Recommended)".** Both implementations do this today. Not taken: another key, such as
   pocket position or grant order, and leaving it open.
2. **The tie-break at equal `expires_at`. Ruled: "Grant order (Recommended)".** Of leases
   that share an `expires_at`, the lease granted first lapses first. The double keeps
   grant order today. The Rust breaks the tie by lease id, and Tick order says that its
   two id sources increase within one service instance, so that they give grant order
   there. What is ruled is the order, and not how an implementation keeps it. Not taken:
   lease id, pocket position, renewal order, and leaving it open.

   Whether the Rust may rest the tie-break on the lease id is not decided here. The
   option's description in the dialog said "The Rust needs a grant sequence that does not
   depend on the lease id". That was written before
   [decision 0025](0025-caller-contract.md) was in this tree, when the ground this record
   gave for it was Tick order's sentence about a UUIDv7 id: "Two ids from one millisecond
   can then sort in either grant order." Decision 0025 has since decided otherwise for
   the lease's id, on 2026-12-07: "9.2b. A count: ids only rise (Recommended)". Each id
   granted is above the last, and the guarantee it drafts, `LeaseIdsNeverReused`, says
   "Ids only rise: each lease's id is above the id of the lease granted before it."
   `tickets/T50-lease-id.md` lands that, and has not landed. So the description's premise
   stops being a fact once T50 lands, and the answer "Grant order (Recommended)" stands
   without it.
   Whether the order of ids is the order of grants once T50 has landed, and so whether
   the Rust's index by lease id already gives the ruled order or the library needs a
   grant sequence of its own, is left to T55. If T50 has landed when T55 runs, T55 stops
   and asks before it takes either. If not, T55 keeps the order independent of the lease
   id, which needs no answer.
3. **The shed entries of several lease ends in one tick. Ruled: "By lapse order
   (Recommended)".** Every entry of an earlier lapse is created before any of a later
   one, and those of one lapse as `HeldRecordsOldestFirst` already says. Not taken:
   another key, and no order across lease ends.
4. **The due decays of one tick. Ruled: "Category, then expiry".** The due superseded
   records, then the due dead letters, each by expiry and then arrival. This is the
   Rust's order today. It was not the recommendation, the adviser's or the drafting
   agent's, which was to leave it open. With two counts reported, no caller sees this
   order. Not taken: category and then insertion order, which is the double's today;
   one order merged across both queues by deadline; and leaving it open.

What the Quint series had assumed of these, before any ruling:

- The lapses. `.scratch/quint-model/QM09-clock-timestamps-decay.md` plans to walk "the
  due leases, by `expires_at` and then by grant" (its claim B), which is what was ruled.
  The Quint model identifies a lease by its place in the order of grants; decision 0022
  says its identity is "its index in the list, in the order of granting", and
  `quint/pachinko.qnt` says the same. So "lease id" in the model is grant order.
  `.scratch/quint-model/QM11-replay-lapses-and-time.md`, "Design proposed", has three
  cases for what the landed Allium says. "It fixes earliest `expires_at` first and then
  the Rust's tie-break": the model's tick follows it. "It fixes another order. Then the
  Rust departs from the Allium", and QM11 stops. "It fixes none": the model takes the due
  lapses in any order and records the one it took, and the case "goes to the maintainer
  as an Open point, with the options written there and none chosen". The ruling fixes an
  order, so the third case does not arise. Which of the first two QM11 meets depends on
  whether the Rust's tie-break is grant order by then, which is T55's to land.
- The shed entries. `.scratch/quint-model/README.md` says "The two shed queues are lists
  in creation order, not sets". The answer to question 3 gives that creation order across
  the lapses of one tick.
- The decays. QM09 says "The decays need no such choice": removing the due entries in any
  order leaves the same two lists, "so no order among decays shows in the state", and it
  would show only if a tick reported what it decayed, in order, which by open point 4 it
  does not. Within one queue the double's order today and the ruled order are one order
  wherever two premises hold. Tick order says "With a fixed TTL in each category and
  ordinary nondecreasing effective time, the insertion and expiry-then-arrival orders
  agree within each queue", and QM11 says the same of the model's creation order and the
  Rust's order, as "an argument, not a run".

A fifth order was not among the four questions: which of two superseded records with
equal `shed_at`, or of two dead letters with equal `nacked_at`, is removed first for
capacity (`NeverRefusedForCapacity`). It was put as a finding and stays open; see
[The findings](#the-findings). The tick's order is not a tie-break for it.

Allium 3 has no form that orders the firings of a temporal rule, so the four orders are
prose in the ruled text: in a guarantee, `TickAppliesInOrder`, and in the Clock comment.
Under "Several outcomes" a tick that stops partway makes the lapse order visible, and
the equal-timestamp check shows that equal `shed_at` is routine, so the answer to
question 3 meets ties often.

### Open point 5: the expiry rules' two guards (N37)

`LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront` and
`LeaseExpiryIdlesEmptyPocket` each repeat `requires: lease.status = active` and
`requires: lease.expires_at <= now` from `LeaseLapses`.

**Ruled, 2026-12-08: "Restatements, time carried (Recommended)".** The two are
restatements. The tick finds a lease due and applies its lapse in one outcome at one
time, with no action between. The lease the expiry rule reads is then the lease
`LeaseLapses` found, and neither guard can fail. Each is labelled as the other restating
`requires` of the module are, and the Lease expiry comment is rewritten: a late action
succeeds because it is processed before the tick, not because a lapse stops at a guard.
Both implementations work this way today. The time is carried: `LeaseLapsed` carries the
tick's time as `at`, as `Freed` carries `ended_at`, and the expiry rules read `at` and no
clock of their own. So from the body of `LeaseLapses` onward the one time of the outcome
is carried by the rules, and not only said in a comment. That the trigger of
`LeaseLapses` judged the lease due at that same time still rests on the Clock comment's
one time for a tick, which no rule binds ([The draft](#the-draft), "What the checked text
does not bind").

The ruled text also labels the third guard of each expiry rule, `pocket.status = leased`,
as restating `UnleasedHasNoActiveLease`. It is the same restatement the maintainer had
labelled in `PullWithinLease` and the two Release rules on 2026-11-24.

Not taken:

- **Restatements, with the expiry rules reading a `now` of their own.** The labels and
  the rewritten comment without `at` on `LeaseLapsed`. "One outcome at one `now`" is then
  a sentence of the comments only.
- **Guards.** The Lease expiry comment would have stood as it is: "the clock emits
  `LeaseLapsed`", the lapse is handled later in the stream, and it "stops at its guards"
  when a release or an extension was processed first. Noticing and applying are then two
  steps, and an action can come between them. Ruling 3 was already ruled, so that reading
  had to say where the notice, the application and the tick's end sit. Two placements do
  that, and they are kept with what each would have changed under
  [Open point 5, the other reading](#open-point-5-the-other-reading). Neither
  implementation has a notice from outside the tick.

### Open point 6: the lapse intent

**Ruled, 2026-12-08: "No change".** An overdue lease ends at the next tick, whoever is or
is not waiting, as the specification, decision 0019's branch A and both implementations
have it today. The intent the maintainer stated under finding 6, that a consumer may keep
renewing an expired lease so long as no other consumer has taken the pocket, is not
taken.

The intent's three further points (where an overdue pocket stands among the claimable
pockets, when `consecutive_expiries` counts, and whether a dead consumer's records may
stay held with no end) were not asked, because they apply only if the behaviour changes.
Its fourth, the revision of decision 0019's branch A, does not arise. No ticket is
written for the intent. [The lapse intent](#the-lapse-intent) stays below as the record
of what was considered.

### Open point 7: the source

The evidence is under [The clock sources compared](#the-clock-sources-compared). Four
things were asked, and all four were ruled on 2026-12-08.

- **Whether anchored monotonic stands on that evidence. Ruled: "Anchored monotonic stands
  (Recommended)".** Ruling 4's starting position is the service's source. The service
  reads the wall clock once at start, and from then on its reading is that anchor plus
  the monotonic time elapsed since. The specification names no source. The hold stays in
  front of the reading, and by open point 1 it is now the specification's. Not taken: the
  wall clock plus the hold, which is today's source; pure monotonic, whose stamps mean
  nothing after a restart or on another machine; and wall clock with refusal.
- **Whether stamps must be calendar time. Ruled: "Calendar-shaped is enough
  (Recommended)".** The stamps look like calendar time. They are as right as the wall
  clock was at the anchor reading and as the monotonic clock has run since, so they carry
  the wall clock's error at start for the life of the process and fall behind across a
  suspend the monotonic clock does not count. A requirement that they be true calendar
  time was not taken; it is listed under [What would reopen this](#what-would-reopen-this).
- **Whether the double gains a real clock. Ruled: "Guidance only (Recommended)".** The
  Python pair of ruling 4, `time.time_ns()` and `time.monotonic_ns()`, is recorded as
  guidance for a Python implementation. The double keeps its fake clock and gains no real
  one.
- **Whether "wall clock with refusal" means what this record took it to mean, that the
  action or tick that read an earlier time is refused or skipped. Ruled: "Yes
  (Recommended)".** The comparison's fourth row stands as written. The option itself is
  not taken. Where it differs from the hold: with the latest accepted time at 100, a
  reading of 90 and a lease due at 100, the hold runs the tick at 100 and the lease
  lapses; refusal skips the tick and the lease stays active.

What the comparison could not establish stays unestablished after the ruling: what the
paths current Rust and Python take do across a suspend on Windows, and what a
discontinuous step of the wall clock does there to the counter Rust reads.

### The findings

Three findings came out of the reading under
[What the two implementations do today](#what-the-two-implementations-do-today), and one
out of [The equal-timestamp check](#the-equal-timestamp-check).

- **A publish refused for an equal rank moves the Rust's latest time. Ruled, 2026-12-08:
  "Fix it in the follow-up (Recommended)".** It is against ruling 1, and under the held
  form against the module: a rejected action fires no rule and leaves `queue.latest`
  alone. T55 fixes it. Leaving it as a recorded difference was not taken.
- **Only the mark conflict has a test that a refusal does not move the hold.** It was
  reported with the finding above. The hand-back records no answer of its own for it.
  The later answer "State only (Recommended)" bears on it: what a test owes is where the
  latest time stands after a refusal, which is what that test shows
  ([The two questions review T42-2 raised](#the-two-questions-review-t42-2-raised)).
- **The two implementations disagree on which accepted outcomes read the clock.** Sub-point
  1c answers it.
- **The tie among equal `shed_at`, or equal `nacked_at`, in the capacity order. Ruled,
  2026-12-08: "Leave open for now (Recommended)".** `NeverRefusedForCapacity` keeps its
  text, and no tie-break is stated anywhere. Tick order says under its third question
  that "A capacity stamp tie still needs a decision if which entry survives matters".
  Nothing reclaims for capacity today, so nothing observes it yet. This is an open point,
  not a decision that any order will do.

### What T43's note asks of this ruling

`tickets/T43-caller-contract.md` is done, and [decision 0025](0025-caller-contract.md)
records what was ruled under it on 2026-12-07. It left a note of that date in
`tickets/T42-clock-model.md`, under "The other tickets", with three answers the
maintainer gave there that bear on this ruling. Each of those answers was given without
this record's ruling, and each answer here without decision 0025 in this tree. So where
the two meet, nothing below is a ruling unless it says so.

- **The clock read on a refused publish stays here.** The answer the note quotes is
  "option 1. leave it to t42, but be sure to add a dated note to t42." It agrees with the
  answer here, "Fix it in the follow-up (Recommended)". T55 has the fix, and
  `tickets/T52-refusals.md` does not move that read.
- **The lease id's timestamp is the rule's `now`.** The answer the note quotes is "Yes:
  the id's timestamp is `now` (Recommended)". Two things follow here.
  - The calendar meaning agrees. The note says the answer leaves out a `now` with no
    calendar meaning, the pure monotonic source, and that the wall clock with the hold
    and anchored monotonic both fit. The ruling here keeps a `now` that is shaped like
    calendar time: "Anchored monotonic stands (Recommended)" and "Calendar-shaped is
    enough (Recommended)", with pure monotonic not taken. Decision 0025 lists a ruling
    here that `now` has no calendar meaning among the things that would reopen it; no
    such ruling was made. An id's timestamp is then calendar time as right as the other
    stamps are: off by the wall clock's error at start, and behind by any suspend the
    monotonic clock did not count.
  - Which time the id takes when the reading is behind is an open point. Under "Form
    (a), held" `now` is the clock's reading, which can be behind the latest time, and a
    rule stamps from `at = max(now, queue.latest)`; `granted_at` is `at`. Decision 0025's
    answer was given when `now` was the only time a rule had, and its confirmed reading
    says "`granted_at` stays `now`". Whether an id's timestamp follows the reading or
    the held time when the two differ was ruled by nobody, because each answer was given
    before the two met. T55 stops on it and asks if T50 has landed. If not, T55 records
    it as unasked, and the question is T50's.
- **Whether a stepped id timestamp advances the queue's time.** By the answer "(c) The
  generator steps ahead" an id can be stamped later than `now`, and the note says: "That
  a stepped timestamp does not advance the queue's time is T43's executor's reading of
  ruling 1 here, shown to the maintainer on a page and not part of the confirmed text;
  this ticket's follow-up confirms it or corrects it." This record's reading of its own
  ruling agrees with the note's. By "Only rules that read now" and the ruled rules, the
  only thing that moves `queue.latest` is a clock reading a rule takes: every write of it
  is `queue.latest = max(now, queue.latest)`. An id's timestamp is not a reading of the
  clock; decision 0025's confirmed text says it is "never a second clock read". So a
  stepped timestamp leaves `queue.latest` alone, and an id's timestamp can be later than
  `queue.latest`: the five invariants bound the stamps of past events and none of them
  covers an id. That is this record's inference from the ruling and not a new ruling.
  T55 shows it to the maintainer, who confirms it or corrects it.

### The two questions review T42-2 raised

The review of this record and of T55 that `tickets/T42-clock-model.md` calls for at its
step 7 found a cost of "Form (a), held" that the maintainer had not been shown, and a
question that no dialog had asked. Both were put to the maintainer on 2026-12-08, and the
answers are quoted from the same hand-back.

**How the three time triggers are written.** The question was whether they stand against
the held time, `<= max(now, queue.latest)`, as the ruled text has them, or bare,
`<= now`, with the hold in the rule's body. The answer, 2026-12-08, as given:

> Which option would be considered most correct and would lead to an implementation that is the most correct?  Remember that you own the spec and the implementation.

The answer gives a test and leaves the choice to the drafting agent. It does not select
either shape in its own words. By that test the ruled trigger stands. That is the
drafting agent's reading of the answer and not a selection by the maintainer, who can
overrule it when the work is reviewed. The ground of the reading:

- With the trigger against the held time, the rule is right in every case. With the bare
  trigger it is wrong whenever a deadline lies between the clock's reading and the latest
  time. The worked case: the latest time is 100, a lease with a zero `lease_ttl` is
  granted while the clock reads 90, and a tick reads 90. The grant is stamped 100 and the
  lease's `expires_at` is 100. The ruled trigger holds, since `100 <= max(90, 100)`, and
  the tick lapses the lease, as `TickDrains` says it must. The bare trigger does not
  hold, since `100 <= 90` is false, and a sentence would then have to overrule the rule.
  An implementation, and the Quint model's guards, are written from the rule.
- What the ruled trigger costs is in the tooling and not in behaviour. With it the
  pinned planner no longer prints three ids and gives four obligations another trigger
  source. [The ruled text](#the-ruled-text) names all seven and
  [The checks](#the-checks) gives the measurement. The planner's list is outside
  `just check`. The answer was given with that cost shown.

Not taken: the bare trigger, with the hold in each rule's body. With it the planner
keeps the three ids and the temporal class, and both gates pass it. By the test it lost:
its rule is wrong in the case above, and either the rule or `TickDrains` would have had
to give way.

**Whether an implementation may read its clock on the way to a refusal. Ruled,
2026-12-08: "State only (Recommended)".** The contract is about state: a refusal leaves
the latest time alone. An implementation may read its clock on the way to a refusal and
discard the reading. The option was shown with this description: "The contract is that a
refusal leaves the latest time alone. An implementation may read its clock and discard
the reading. Tests assert the latest time; the double's count of clock reads stays as the
double's own check, not a specification obligation. Scenario S085's wording \"reads no
clock\" becomes \"leaves the latest time alone\". Fits T50's claim as designed."

The answer settles what two other texts leave to T42.
[Decision 0025](0025-caller-contract.md) says "that a refusal does not advance `now` is
T42's ruling, and whether a refusal may read the clock is `tickets/T42-clock-model.md`'s
to state (open point 5)". `tickets/T52-refusals.md` says "Whether a refusal may read the
clock is T42's to state, and the Rust's `EqualRank` reads it until T42's follow-up
lands."

The ruled text already says this of state, so the fence needs no change. Its guarantee
`TimeNeverDecreases` says "A rejected action does not move it", and its Clock comment
says a rejected action "stamps nothing and changes nothing, queue.latest included". The
answer does not undo the fix of the first finding. The Rust's `fn now` keeps whatever it
reads, so its read ahead of a publish refused for an equal rank moves the latest time
today, and that is what the contract forbids.

Not taken:

- **No read before a refusal**, in both implementations, pinned by a count of reads. The
  specification would then speak of a reading no rule used, which it cannot see: a rule
  sees only the `now` it reads. The count would be a second contract beside the state.
  The double's fake clock counts its reads today; the Rust's `FakeClock` does not, and
  would have had to.
- **Left unstated.** Decision 0025 and T52 would have kept pointing here for an answer
  that was never given, and the double's count of reads would have stood as a test with
  no contract behind it or against it.

### Where decision 0019 is marked

**Ruled, 2026-12-08: "Here, with this record".** `tickets/T42-clock-model.md` had
proposed that the follow-up ticket that changes the code add the note, so that decision
0019 stayed true of the code until the code changed. The maintainer chose otherwise.
Decision 0019's file was not among that ticket's Files touched, so the answer widens the
ticket. The note was added with this ruling, dated 2026-12-08, under the title of
[decision 0019](0019-service-runtime-tokio-and-http.md). It says what is ruled here, that
the code has not moved yet and that decision 0019 still describes the code as it is, and
that `tickets/T55-land-clock-model.md` lands the change and revises decision 0019 then.

Three passages of decision 0019 bear on this record. The ruling overtakes each only so
far as it changes what the passage says, and only once T55 has landed.

- **"Open question 8, closed with branch A".** It stands. Branch A and its recovery
  bound, `lease_ttl` plus up to one sweep interval plus the tick and the command in
  progress, are kept by "No change" on the lapse intent. The bound rests on a tick ending
  every lease due at its time, which open point 5's answer keeps. "A tick samples `now`
  once" is reaffirmed by ruling 3; under the held form the tick's one time is the greater
  of that reading and the latest time.
- **"Clock".** "The real clock is `SystemTime` behind the queue's monotonic clamp" is
  overtaken: the real clock becomes the anchored monotonic one. The clamp stays, and the
  specification now states it. The paragraph's trade-off, that a backward step of the
  wall clock "stretches every active lease by the size of the step", no longer describes
  the service once its source is anchored: after start no step of the wall clock moves
  the reading, on the evidence the comparison gives for Linux and macOS. The ruling adds
  no suspend-aware clock, which the paragraph lists as a follow-up: anchored monotonic on
  Linux and macOS is not one.
- **The last bullet of "What would reopen this"**: "A machine that sleeps, or a wall
  clock that steps, makes the clamp's stretched leases a problem: add the suspend-aware
  clock." Under the anchored source a step of the wall clock no longer moves the reading.
  What a sleeping machine does to a lease changes as
  [the suspend example](#a-worked-example-a-suspend) shows: where the monotonic clock
  does not count the suspend, a lease lasts its awake time.

Decision 0019 is history and is not rewritten. `tickets/T50-lease-id.md`, which is
T43's follow-up for the lease id, and `tickets/T45-drop-joining.md`, for the join routes,
revise decision 0019 too. Whichever lands later re-reads the notes the earlier ones added
and undoes none.

### The follow-up

**Ruled, 2026-12-08: "One ticket, on quint-spec (Recommended)".** One ticket,
`tickets/T55-land-clock-model.md`, lands the ruling from the branch `quint-spec`, which
holds `double/`. The specification moves first within it (`AGENTS.md`, invariant 1), and
the Rust library, the service, the double and their records follow in the same ticket.
[Consequences](#consequences) lists what it owes.

Not taken: a ticket that changes only the specification, followed by a second for the
code, which `tickets/T42-clock-model.md` had offered as the alternative, and between
which the specification and the code would have disagreed; and `main` as the base, which
does not hold `double/`. The second ticket that T42 proposed for the lapse intent is not
written, because the behaviour does not change.

## The lapse intent

On 2026-12-08 the maintainer ruled that the behaviour does not change
([Open point 6](#open-point-6-the-lapse-intent)), so this section stays as the record of
what was considered and not taken, in the words in which it was put before that ruling.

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
stamps, so it moves the latest time; by the ruling on open point 3 a tick moves it too,
with or without something due. With no renewal and no tick between the grant and the
step the latest reading would stand at 1130, and the held stretch and the refusals below
would end at `t = 130`. The premises: a step moves the wall reading at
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
things were found that ruling 4 was made without. They were put to the maintainer with
open point 7, which was ruled on 2026-12-08 ([Open point 7](#open-point-7-the-source)):

- Anchored stamps are calendar time only as right as the wall clock was at the anchor
  reading and as the monotonic clock has run since. They carry the wall clock's error at
  start for the life of the process, and fall further behind across a suspend where the
  monotonic clock does not count it. Whether stamps must be calendar time was open point
  7's question, and the ruling is that stamps of this kind are enough.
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
  needing a decision and does not ask. The four were ruled on 2026-12-08
  ([The order of work within a tick](#the-order-of-work-within-a-tick)), so "order left
  open" in their rows describes the module until T55 lands. The fifth stays open
  ([The findings](#the-findings)).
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

The texts below are patches against [`pachinko.allium`](../specs/pachinko.allium). The
ruled text is cut against the module as it stands at `2de1b86`, the merge that brought
the change of `tickets/T45-drop-joining.md` to it, after T49's. The other texts are cut
against the module as it stood at `e3744d1`, before that change; the module was the same
at `1d53784`, where the ruled text was first checked
(`git diff --stat e3744d1 1d53784 -- docs/specs` prints nothing). None of the texts is
applied. The specification moves first in `tickets/T55-land-clock-model.md`, which
owns the change. Each text was applied to the worktree's copy of the module with
`git apply`, checked with `just check-specs` and `just analyse-specs`, and reversed with
`git apply -R`, so no commit of this ticket's own changes the module; the merge of the
base is the only thing on this branch that did. The results are under
[The checks](#the-checks). The patches themselves stay in the ticket's scratch space; the
fenced texts below are copied from them and from the drafted modules.

[The ruled text](#the-ruled-text) comes first. It is the one text that follows every
answer under [Decision](#decision). The texts after it are those that were weighed before
the ruling: the two base variants, form (b) and form (a) guarded; the other reading of
open point 5; and the alternates. They are kept as they were checked, and none of them
is what T55 lands. They were cut against the module before T49's change landed and are
not re-cut: where one shows `ReleaseIdlesEmptyPocket`, `LeaseExpiryParksPocket` or
`LeaseExpiryIdlesEmptyPocket`, it lacks the `ensures: pocket.position = null` that T49
gave each, and its line numbers are the older module's. The prose around them is kept
from before the ruling too, so it speaks of options and of answers where the Decision
section speaks of what was ruled.

**What the checked text does not bind.** In the ruled text, as in both forms and in
every alternate but "the tick as rules", the three temporal rules `LeaseLapses`,
`SupersededRecordDecays` and `DeadLetterDecays` keep their own `when:` clauses. That a
tick has one time, that the lapses come before the decays, that one tick drains, and that
a lease lapses and an entry decays only in a tick are stated in the Clock comment. The
ruled text states them again, with the order of the lapses and of the decays and the
report, under named guarantees on its Timekeeping surface. Nothing in the rules or the
checker enforces them. A reader who follows only the rules could decay a zero-TTL entry
between two ticks, or apply a decay before a lapse. The texts say so themselves: "Allium
3 has no form that binds them into one tick, so the tick is stated here." The ruled
text's `TickMovesTimeOn` answers `Tick()` and moves the latest time; it fires no lapse
and no decay. "The tick as rules", under [Alternates](#alternates), puts two of those
four into rules: the one `now`, carried as `at` through the lapses and the decays, and
that lapses and decays fire only from `Tick()`. It leaves the other two as prose: that
every lapse's chain has finished before the decays are read, and so that the tick drains.

One instance of this in the ruled text has its own line here, because two sentences of
this record lean on it. In `LeaseLapses` the test for "due" is in the trigger,
`when: lease: Lease.expires_at <= max(now, queue.latest)`, and the time the lapse is
stamped with is bound in the body, `let at = max(now, queue.latest)`. Allium's reference
gives those as two evaluations of `now`: "in ensures clauses, `now` is bound to the rule
execution timestamp (a snapshot); in temporal triggers, `now` is the evaluation timestamp
with fire-once semantics" (`allium-skill-reference/allium/language-reference.md`). The
evaluation of a trigger writes nothing, so the hold is not applied to the reading the
trigger used. That the lease was due at the very `at` its expiry rule reads, and so the
expiry rules' label that neither restated guard can fail, rests on the Clock comment's "A
tick has one time", which no rule binds. No implementation is exposed by it: both read
the clock once for a tick. Whether `LeaseLapses` should restate the due test against `at`
in a `requires` of its own would change the ruled text, and is the maintainer's.

Nor does a pass of the two gates say how the pinned planner classes the three rules.
With the ruled triggers `just plan-spec pachinko` no longer plans them as temporal, and
neither gate shows it. The figures are under [The checks](#the-checks). By the
drafting agent's reading of the answer of 2026-12-08 the ruled triggers stand with that
cost.

### The ruled text

The whole patch against the specification. It is the held form of open point 1 with the
Timekeeping surface, the tick's rule, the four orders and the report.

```diff
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -14,12 +14,17 @@
 --   Consumer, Pocket, Record, Lease, SupersededRecord,
 --   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
 --   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters.
+--   decay of superseded records and dead letters; the clock, the queue's
+--   time, which never decreases, and the tick that applies the lapses
+--   and the decays in a stated order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
 --   - Transport, wire format and client authentication: decisions 0019
 --     and 0027 record them, triggered by the surfaces below.
+--   - The clock's source and how often a tick comes: implementation.
+--     The module states what the rules do with a reading and names no
+--     source; decision 0026 records the implementations' source.
 --   - Memory bounds, disk spill and autoscaling: deployment. The module
 --     bounds no Record and refuses no publish for capacity; see
 --     NeverRefusedForCapacity.
@@ -86,6 +91,15 @@
 --     is queued then.
 --   Never primary queue or secondary queue: say the pocket order and the
 --     pocket's records.
+--   Due: said of an active lease, a superseded record or a dead letter
+--     whose expires_at is at or before a tick's time.
+--   Tick: the only way time acts on the queue. At one time it applies
+--     every lapse due, then every decay due.
+--   Outcome: one trigger that is processed, with every rule its chain
+--     reaches. A rejected action is no outcome.
+--   Latest time: the queue's time, the latest clock reading a rule has
+--     used. A rule that reads the clock stamps from it, never from an
+--     earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -107,8 +121,15 @@ given {
 -- arrival position is allotted the same way when it arrives, and the two
 -- rules that queue it there when the lease ends assign that position
 -- without advancing the counter again.
+--
+-- latest is the latest time. Every rule that reads the clock takes the
+-- greater of now and latest, stamps from that and sets latest to it,
+-- so latest never decreases (see Clock). Like next_position it has no
+-- first value until the module states the start of a deployment; a
+-- first value at or before every reading holds nothing back.
 entity Queue {
     next_position: Integer
+    latest: Timestamp
 }
 
 -- The party the Consuming surface faces, named by the consumer id it
@@ -304,6 +325,88 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Clock ----------------------------------------------------
+-- now is the deployment's clock, read when a trigger is processed. The
+-- module names no source for it. A reading can be earlier than one
+-- before it; the queue's time never is. The queue holds the latest
+-- time, queue.latest, and every rule that reads the clock takes
+-- at = max(now, queue.latest), stamps from at and sets queue.latest to
+-- it: a reading behind the latest time is held at the latest time, and
+-- no action is rejected for its time. max is a black box, the greater
+-- of two times. Three things follow, decided by the maintainer on
+-- 2026-11-24.
+--
+-- The queue's time never decreases. A rule's at is at or after the at
+-- of every such rule before it. So a renewal never moves expires_at
+-- back, and GrantedBeforeExpiry, EndedAfterGrant and NackedBeforeExpiry
+-- rest on it. The invariants under "Latest time" say what queue.latest
+-- bounds.
+--
+-- It may repeat. Two outcomes can share a time, so two timestamps can
+-- be equal. Every comparison of two times in the module is <= or >=,
+-- no rule depends on a resolution, and each implementation chooses
+-- its own.
+--
+-- A rejected action is no outcome. It stamps nothing and changes
+-- nothing, queue.latest included, so it does not move time on: a rule
+-- after it takes the greater of its own reading and queue.latest,
+-- whatever the clock read when the rejected action arrived. A rule
+-- that reads no clock leaves queue.latest alone too.
+--
+-- An outcome has one time: a chained rule takes the at of the rule
+-- that emitted its trigger, which carries it.
+--
+-- Time acts on the queue only in a tick: no action lapses a lease or
+-- decays an entry. A tick has one time, the greater of its reading
+-- and queue.latest, and "due" is judged against it. It applies
+-- LeaseLapses to every active lease due at that time, and then
+-- SupersededRecordDecays and DeadLetterDecays to every entry due at
+-- it, read from the state the lapses left. When the tick ends nothing
+-- is due at its time. A lapse ends its own lease, makes no other lease
+-- due and can make only shed entries due, those whose TTL is 0, and
+-- the decays come after it; a decay removes its entry and makes
+-- nothing due. So one pass of the lapses and then one of the decays is
+-- enough, and an entry a lapse creates with a zero TTL decays in the
+-- tick that made it. No action is processed inside a tick: one that
+-- granted a lease or shed an entry there could leave something due at
+-- the tick's time, when the TTL is 0. An action processed after the
+-- tick at the same time can make something due at it again, and the
+-- next tick takes it. The three temporal rules fire only so. Allium 3
+-- has no form that binds them into one tick, so the tick is stated
+-- here.
+--
+-- Each lapse, with the expiry rule and the Freed rules its chain
+-- reaches, is one outcome, and each decay is one outcome, all at the
+-- tick's time; the invariants hold after each. Every tick moves time
+-- on, with or without something due: TickMovesTimeOn answers the Tick
+-- itself, which is one outcome more, the only one of a tick with
+-- nothing due.
+--
+-- A tick's lapses and decays come in one order. The lapses go earliest
+-- expires_at first, and leases that share an expires_at in the order
+-- they were granted, the lease granted first lapsing first. Grants
+-- are processed one at a time, so that order is total where
+-- granted_at ties. Each lapse is a lease end of its own, so the shed
+-- entries of an earlier lapse are created before those of a later
+-- one, and those of one lapse as the Lease end comment says. The
+-- decays take the due superseded records first and then the due dead
+-- letters, each kind earliest expires_at first, and entries that
+-- share an expires_at in the order they were created. Allium 3 has no
+-- ordered form for the firing of a temporal rule, so the order is
+-- stated here and in TickAppliesInOrder. It is no tie-break for
+-- NeverRefusedForCapacity.
+--
+-- A tick reports the leases it lapsed, in the order it lapsed them,
+-- the number of superseded records it removed and the number of dead
+-- letters it removed, and nothing else (TickReportsLeasesAndCounts).
+-- A pull's rule emits its Batch; a tick's report spans the tick's
+-- outcomes and no one rule does, so no rule can emit it and it is
+-- stated on the surface.
+--
+-- Decided by the maintainer: on 2026-12-07 the reading held at the
+-- latest time, a tick's several outcomes and that every tick moves
+-- time on; on 2026-12-08 the tick's rule, its order and its report.
+
 -- Publish --------------------------------------------------
 -- Five rules share the trigger with disjoint guards. No rule covers
 -- rank = stored rank, so that publish is rejected and changes nothing,
@@ -379,6 +482,7 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
+    let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -393,12 +497,13 @@ rule Supersede {
         rank: old_rank,
         payload: old_payload,
         reason: superseded,
-        shed_at: now,
-        expires_at: now + config.superseded_ttl
+        shed_at: at,
+        expires_at: at + config.superseded_ttl
     )
     ensures: record.rank = rank
     ensures: record.payload = payload
     ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: queue.latest = at
 }
 
 -- The loser is the held version. It is not shed and nothing about it
@@ -426,6 +531,7 @@ rule DeferBehindHeldVersion {
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
+    let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -437,9 +543,10 @@ rule DropStalePublish {
         rank: rank,
         payload: payload,
         reason: stale,
-        shed_at: now,
-        expires_at: now + config.superseded_ttl
+        shed_at: at,
+        expires_at: at + config.superseded_ttl
     )
+    ensures: queue.latest = at
 }
 
 -- Only a publish revives a parked pocket: ReviveParkedPocket answers
@@ -499,6 +606,7 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
+    let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
     let pocket = lease.pocket
@@ -506,15 +614,17 @@ rule PullWithinLease {
     -- leased, so this cannot fail in a state the invariants hold in.
     requires: pocket.status = leased
     let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
-    ensures: lease.expires_at = now + config.lease_ttl
+    ensures: lease.expires_at = at + config.lease_ttl
     ensures:
         for record in batch:
             Handed(pocket: pocket, record_key: record.key)
     ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
+    ensures: queue.latest = at
 }
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
+    let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count > 0
@@ -527,8 +637,8 @@ rule PullClaimsFrontPocket {
         pocket: pocket,
         consumer: consumer,
         status: active,
-        granted_at: now,
-        expires_at: now + config.lease_ttl
+        granted_at: at,
+        expires_at: at + config.lease_ttl
     )
     ensures: pocket.status = leased
     ensures:
@@ -540,6 +650,7 @@ rule PullClaimsFrontPocket {
         pocket: pocket,
         records: batch
     )
+    ensures: queue.latest = at
 }
 
 rule HoldRecord {
@@ -589,6 +700,7 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
     let pocket = lease.pocket
@@ -596,13 +708,15 @@ rule AckMarksRecord {
     requires: exists record
     requires: record.status = held
     requires: record.mark = unsettled
-    ensures: lease.expires_at = now + config.lease_ttl
+    ensures: lease.expires_at = at + config.lease_ttl
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = acked
+    ensures: queue.latest = at
 }
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
     let pocket = lease.pocket
@@ -610,11 +724,13 @@ rule AckRepeats {
     requires: exists record
     requires: record.status = held
     requires: record.mark = acked
-    ensures: lease.expires_at = now + config.lease_ttl
+    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: queue.latest = at
 }
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
     let pocket = lease.pocket
@@ -622,14 +738,16 @@ rule NackMarksRecord {
     requires: exists record
     requires: record.status = held
     requires: record.mark = unsettled
-    ensures: lease.expires_at = now + config.lease_ttl
+    ensures: lease.expires_at = at + config.lease_ttl
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = nacked
-    ensures: record.nacked_at = now
+    ensures: record.nacked_at = at
+    ensures: queue.latest = at
 }
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
     let pocket = lease.pocket
@@ -637,7 +755,8 @@ rule NackRepeats {
     requires: exists record
     requires: record.status = held
     requires: record.mark = nacked
-    ensures: lease.expires_at = now + config.lease_ttl
+    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: queue.latest = at
 }
 
 -- Renew and release ----------------------------------------
@@ -649,13 +768,16 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
-    ensures: lease.expires_at = now + config.lease_ttl
+    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: queue.latest = at
 }
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
     let pocket = lease.pocket
@@ -665,14 +787,15 @@ rule ReleaseRequeuesPocket {
     requires: pocket.records.count > pocket.ending_records.count
     let position = queue.next_position
     ensures: lease.status = released
-    ensures: lease.ended_at = now
+    ensures: lease.ended_at = at
     ensures:
         for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: now)
+            Freed(lease: lease, record_key: record.key, ended_at: at)
     ensures: pocket.status = queued
     ensures: pocket.position = position
     ensures: pocket.consecutive_expiries = 0
     ensures: queue.next_position = position + 1
+    ensures: queue.latest = at
 }
 
 -- Empty once the lease has ended: every record the pocket has is held,
@@ -680,6 +803,7 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
+    let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
     let pocket = lease.pocket
@@ -687,68 +811,82 @@ rule ReleaseIdlesEmptyPocket {
     requires: pocket.status = leased
     requires: pocket.records.count = pocket.ending_records.count
     ensures: lease.status = released
-    ensures: lease.ended_at = now
+    ensures: lease.ended_at = at
     ensures:
         for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: now)
+            Freed(lease: lease, record_key: record.key, ended_at: at)
     ensures: pocket.status = idle
     ensures: pocket.position = null
     ensures: pocket.consecutive_expiries = 0
+    ensures: queue.latest = at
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
+-- LeaseLapses to each active lease due at its time, earliest
+-- expires_at first and then in grant order, and LeaseLapses and the
+-- expiry rule that answers its LeaseLapsed are one outcome at that one
+-- time. So the lease an expiry rule reads is the lease LeaseLapses
+-- found, active and due; the three rules below answer with disjoint
+-- guards.
+--
+-- A tick and the consumers' actions are processed in one serialized
+-- stream (decision 0019). So a pull, ack, nack, renew or release
+-- processed after expires_at but before the tick that would lapse its
+-- lease succeeds, as long as its other guards hold: a release ends the
+-- lease, and a pull, ack, nack or renew moves expires_at to its own
+-- time plus lease_ttl. The tick then finds the lease ended, or not
+-- due, unless that new expires_at is also at or before the tick's
+-- time, as it always is when lease_ttl is 0. Arrival order does not
+-- decide: a tick may be processed ahead of an action that arrived
+-- before it, and that action then finds the lease ended. position is
+-- untouched on the queued path, so the pocket keeps its place at the
+-- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= now
+    when: lease: Lease.expires_at <= max(now, queue.latest)
+    let at = max(now, queue.latest)
     requires: lease.status = active
-    ensures: LeaseLapsed(lease: lease)
+    ensures: LeaseLapsed(lease: lease, at: at)
+    ensures: queue.latest = at
 }
 
 rule LeaseExpiryParksPocket {
-    when: LeaseLapsed(lease)
+    when: LeaseLapsed(lease, at)
+    -- Both restate LeaseLapses: it and this rule are one outcome at one
+    -- time, at, so the lease it found active and due is still both, and
+    -- neither can fail.
     requires: lease.status = active
-    requires: lease.expires_at <= now
+    requires: lease.expires_at <= at
     let pocket = lease.pocket
+    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
     requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
     ensures: lease.status = expired
-    ensures: lease.ended_at = now
+    ensures: lease.ended_at = at
     ensures:
         for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: now)
+            Freed(lease: lease, record_key: record.key, ended_at: at)
     ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
     ensures: pocket.status = parked
     ensures: pocket.position = null
 }
 
 rule LeaseExpiryKeepsPocketAtFront {
-    when: LeaseLapsed(lease)
+    when: LeaseLapsed(lease, at)
+    -- Both restate LeaseLapses, as in LeaseExpiryParksPocket.
     requires: lease.status = active
-    requires: lease.expires_at <= now
+    requires: lease.expires_at <= at
     let pocket = lease.pocket
+    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
     requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
     requires: pocket.records.count > pocket.ending_records.count
     ensures: lease.status = expired
-    ensures: lease.ended_at = now
+    ensures: lease.ended_at = at
     ensures:
         for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: now)
+            Freed(lease: lease, record_key: record.key, ended_at: at)
     ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
     ensures: pocket.status = queued
 }
@@ -766,18 +904,20 @@ rule LeaseExpiryKeepsPocketAtFront {
 -- lapse (MarkedPocketHasNoExpiries), and such a pocket parks only when
 -- max_consecutive_expiries is 1.
 rule LeaseExpiryIdlesEmptyPocket {
-    when: LeaseLapsed(lease)
+    when: LeaseLapsed(lease, at)
+    -- Both restate LeaseLapses, as in LeaseExpiryParksPocket.
     requires: lease.status = active
-    requires: lease.expires_at <= now
+    requires: lease.expires_at <= at
     let pocket = lease.pocket
+    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
     requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
     requires: pocket.records.count = pocket.ending_records.count
     ensures: lease.status = expired
-    ensures: lease.ended_at = now
+    ensures: lease.ended_at = at
     ensures:
         for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: now)
+            Freed(lease: lease, record_key: record.key, ended_at: at)
     ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
     ensures: pocket.status = idle
     ensures: pocket.position = null
@@ -818,7 +958,10 @@ rule LeaseExpiryIdlesEmptyPocket {
 -- first, so the SupersededRecords and the DeadLetters that end creates
 -- are created in that order (HeldRecordsOldestFirst). Allium 3 has no
 -- ordered form for the loop that sends them, so the order is stated
--- here. Decided by the maintainer on 2026-11-24.
+-- here. Decided by the maintainer on 2026-11-24. The lapses of one tick
+-- are lease ends one after another, in the tick's order (see Clock),
+-- so every entry of an earlier lapse is created before any of a later
+-- one. Decided by the maintainer on 2026-12-08.
 
 rule RequeueUnsettledRecord {
     when: Freed(lease, record_key, ended_at)
@@ -943,15 +1086,31 @@ rule DeadLetterNackedVersionQueueDeferred {
 }
 
 -- Decay ----------------------------------------------------
+-- An entry decays only in a tick, after the tick's lapses (see Clock).
+-- The tick applies SupersededRecordDecays to every superseded record
+-- due and then DeadLetterDecays to every dead letter due, each
+-- earliest expires_at first and then in the order the entries were
+-- created.
+
+-- Every tick moves the latest time on, with or without something due.
+rule TickMovesTimeOn {
+    when: Tick()
+    let at = max(now, queue.latest)
+    ensures: queue.latest = at
+}
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= now
+    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    let at = max(now, queue.latest)
     ensures: not exists shed
+    ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= now
+    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    let at = max(now, queue.latest)
     ensures: not exists letter
+    ensures: queue.latest = at
 }
 
 ------------------------------------------------------------
@@ -976,7 +1135,8 @@ invariant PullBatchPositive {
 -- or after the timestamp it is measured from, which GrantedBeforeExpiry,
 -- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
 -- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at, so
+-- measured from its lease's end, which is at or after its nacked_at
+-- because the queue's time never decreases (see Clock), so
 -- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
 -- and the nack and the lease's end share a timestamp. A lease's
 -- expires_at moves with each renewal, ack, nack and pull while
@@ -1085,6 +1245,36 @@ invariant ArrivalPositionsBelowNext {
             implies r.deferred_position < queue.next_position
 }
 
+-- Latest time. No stamp of a past event is later than queue.latest:
+-- each was written from the at of a rule that set queue.latest to it,
+-- or from an ended_at that was, and queue.latest never decreases. An
+-- expires_at is a time plus a TTL and is later by design, so none of
+-- these covers it.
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
 -- Surfaces
 ------------------------------------------------------------
@@ -1221,19 +1411,62 @@ surface Consuming {
 
     @guarantee ExpiryRecoversWithinTtl
         -- A consumer id whose pulls, acks, nacks and renewals all stop
-        -- loses its lease when the lapse is processed: lease_ttl after the
-        -- last of them, plus the delay before the lapse is processed. A
-        -- late pull, ack, nack or renew processed before the lapse extends
-        -- the lease instead, unless the extended expires_at has also
-        -- passed when the lapse is processed. Once a lapse is processed, its
-        -- unsettled records and the versions deferred behind its held
-        -- ones are queued and, unless that lapse parks the pocket, are
-        -- pullable again at once. A pocket left with no records has
-        -- nothing to recover; it parks at the threshold like any other,
-        -- and below it LeaseExpiryIdlesEmptyPocket says where it goes.
+        -- loses its lease at the first tick whose time is at or after the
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
+
+    timeout:
+        LeaseLapses
+}
+
+-- The boundary with whatever sends the deployment its ticks; decision
+-- 0019 records the service's ticker.
+surface Timekeeping {
+    provides:
+        Tick()
+
+    @guarantee TimeNeverDecreases
+        -- queue.latest never decreases, and no stamp of a past event is
+        -- later than it. A reading behind it is held at it. A rejected
+        -- action does not move it.
+
+    @guarantee TickDrains
+        -- A tick has one time, the greater of its reading and
+        -- queue.latest, and applies every lapse due at it, then every
+        -- decay due at it, read from the state the lapses left. When
+        -- it ends nothing is due at that time. No action is processed
+        -- inside a tick.
+
+    @guarantee TickAppliesInOrder
+        -- A tick lapses its due leases earliest expires_at first, and
+        -- leases that share an expires_at in the order they were
+        -- granted, the lease granted first lapsing first. The
+        -- SupersededRecords and the DeadLetters its lapses create are
+        -- created lapse by lapse in that order, and within one lapse
+        -- as HeldRecordsOldestFirst says. Its decays remove the due
+        -- SupersededRecords first and then the due DeadLetters, each
+        -- earliest expires_at first, and entries that share an
+        -- expires_at in the order they were created. Decided by the
+        -- maintainer on 2026-12-08.
+
+    @guarantee TickReportsLeasesAndCounts
+        -- A tick reports the leases it lapsed, in the order it lapsed
+        -- them, the number of SupersededRecords it removed and the
+        -- number of DeadLetters it removed, and nothing else. Decided
+        -- by the maintainer on 2026-12-08.
 
     timeout:
         LeaseLapses
+        SupersededRecordDecays
+        DeadLetterDecays
 }
 
 ------------------------------------------------------------
```

What it adds and changes, by name:

- **The entity.** `Queue` gains `latest: Timestamp`.
- **The rules.** One is new: `TickMovesTimeOn`, which answers `Tick()`. Seventeen change.
  Fourteen take `let at = max(now, queue.latest)`, stamp from `at` and ensure
  `queue.latest = at`: `Supersede`, `DropStalePublish`, `PullWithinLease`,
  `PullClaimsFrontPocket`, `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`,
  `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`,
  `LeaseLapses`, `SupersededRecordDecays` and `DeadLetterDecays`. The three expiry rules,
  `LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront` and
  `LeaseExpiryIdlesEmptyPocket`, read the `at` that `LeaseLapsed` carries, and their
  guards are labelled as restatements. No rule gains a `requires`, and none is removed.
  Three of these rules are ones T49 changed too, `ReleaseIdlesEmptyPocket`,
  `LeaseExpiryParksPocket` and `LeaseExpiryIdlesEmptyPocket`, and each keeps T49's
  `ensures: pocket.position = null`. The module then has 31 rules, where it has 30.
- **The triggers.** `Tick()` is new, and a surface provides it. `LeaseLapsed(lease)`
  becomes `LeaseLapsed(lease, at)`. The three temporal triggers compare `expires_at` with
  `max(now, queue.latest)`.
- **The invariants.** Five are new: `GrantedNotAfterLatest`, `EndedNotAfterLatest`,
  `ShedNotAfterLatest`, `HeldNackNotAfterLatest` and `DeadLetterNackNotAfterLatest`. None
  changes. The module then has 23 at the top level, where it has 18; with the invariants
  declared inside entities it has 38 in all, where it has 33.
- **The surface and the guarantees.** `Timekeeping` is new. It provides `Tick()`, lists
  the three temporal rules under `timeout:` and carries four guarantees:
  `TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder` and
  `TickReportsLeasesAndCounts`. `Consuming` changes only in the wording of
  `ExpiryRecoversWithinTtl`. It keeps its `timeout: LeaseLapses`, so `LeaseLapses` is
  listed on two surfaces; moving it is a further choice that no ruling made. The module
  then has 17 guarantees, where it has 13.
- **The comments.** The header's Includes and Excludes; four words in the vocabulary,
  due, tick, outcome and latest time; the Queue comment; a new Clock comment; the
  rewritten Lease expiry comment; one sentence added to the Lease end comment; a new
  Decay comment; and one clause of the comment on the TTL invariants.

`NeverRefusedForCapacity` and `HeldRecordsOldestFirst` are untouched.

**Clauses that go a step past the rulings' own words.** Seven are listed. Each is one
clause and can be struck without touching the rest. The maintainer sees them when T55's
change to the specification is reviewed. The first four were listed when the ruling was
recorded. The last three, the three wordings after them and the pointer that closes the
list were added after review T42-2 found the list incomplete.

- **The Tick is itself an outcome.** The Clock comment says "TickMovesTimeOn answers the
  Tick itself, which is one outcome more, the only one of a tick with nothing due." It
  follows from the vocabulary's definition of an outcome and from the tick having a rule.
  "Several outcomes" was asked of the lapses and the decays. The text does not say where
  that outcome stands among the others. By the Clock comment's one time for a tick, which
  no rule binds, every one of them takes the same `at`, so its place changes no state.
- **No tie-break for capacity.** After the order, the Clock comment says "It is no
  tie-break for NeverRefusedForCapacity." It is there so that the order the shed entries
  are created in is not read as the capacity tie-break, which the maintainer left open.
- **The dates.** The Clock comment ends with the dates of the rulings, and the two new
  guarantees and the Lease end sentence carry "Decided by the maintainer on 2026-12-08",
  as the module's other rulings carry theirs.
- **The report lists the leases in lapse order.** `TickReportsLeasesAndCounts` and the
  Clock comment say "the leases it lapsed, in the order it lapsed them". "Leases and two
  counts" does not say that in its own words, and no other answer does. Its footing is
  how the question on the primary order of the lapses was put. The ticket's hand-back
  records the sentence: "With your answer \"Leases and two counts\" the tick reports the
  lapsed leases, so this order is what a caller sees." The maintainer answered the
  question as put. The Rust's `TickReport` already documents its leases as "earliest
  `expires_at` first" (`crates/libpachinko/src/queue/expiry.rs`).
- **The decays' third key.** `TickAppliesInOrder` and the Clock comment say that entries
  that share an `expires_at` are removed "in the order they were created", and the Decay
  comment says the same in its own words. The answer's own words are "Category, then
  expiry". The third key is the hand-back's gloss of that answer, under "What the answers
  settle beyond their own words": the Rust's order today, "each by expiry and then
  arrival".
- **Grants are processed one at a time.** The Clock comment says "Grants are processed
  one at a time, so that order is total where granted_at ties." No answer says it. It is
  the drafting's, written because no field holds the grant order (below), and its
  footing is the module's own sentence that a tick and the consumers' actions are
  processed in one serialized stream (decision 0019).
- **The label on the third guard.** Each expiry rule's `requires: pocket.status = leased`
  carries "Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket." The question
  put was about the two repeated guards. The third label follows the one the maintainer
  gave the same restatement in `PullWithinLease` and the two Release rules on
  2026-11-24 (open point 5).

Three sentences of the ruled text say a little more than holds, and are listed for the
maintainer's eye with the clauses. None is changed here.

- "An outcome has one time: a chained rule takes the at of the rule that emitted its
  trigger, which carries it." Only `LeaseLapsed` and `Freed` carry a time. `PocketTouched`
  and `Handed` carry none, and the rules that answer them read none.
- In `ExpiryRecoversWithinTtl`, a late action "extends the lease instead, and the lease
  then lapses at the first tick at or after the extended expires_at". That holds while
  nothing else is processed before that tick: a release, or another extension, changes
  it. The guarantee's premise is a consumer whose actions all stop.
- "A rule that reads no clock leaves queue.latest alone too." The Clock comment has it
  among the things "decided by the maintainer on 2026-11-24". It was ruled on 2026-12-07,
  "Only rules that read now", and the dates that close the comment leave it out.

Three further choices in the ruled text that no ruling made are said elsewhere in this
record and belong beside the list: `LeaseLapses` stays under `timeout:` on two surfaces
(above); `surface Timekeeping` has no `facing` clause
([Open point 4](#open-point-4-what-a-tick-reports-and-where-the-tick-is-stated)), for
which the planner prints `surface-actor.Timekeeping` with no actor to test; and the shape
of the three time triggers, which has since been put and stands
([The two questions review T42-2 raised](#the-two-questions-review-t42-2-raised)).

**What Allium 3 could not express, and how the text leaves it.**

- **A tick's report.** A rule has no clause for a return value: it hands something back
  only as a trigger it emits, as `PullWithinLease` emits `Batch`. A tick is several
  outcomes and no one rule spans them, so no rule can emit the totals. One rule that
  answered `Tick()` with a loop over the due leases could, and would make the tick one
  outcome, against "Several outcomes". Allium 3 does have a typed return, on a `contract`
  signature (`name: () -> ReturnType`), which a surface fulfils. That route was not
  taken: the module has no contract and no type for the report, and a signature would add
  declarations no ruling asked for. The report is prose under the name
  `TickReportsLeasesAndCounts`.
- **The order of the lapses and of the decays.** A temporal rule fires for each entity,
  and Allium 3 has no form that orders those firings, as it has none that binds them into
  a tick. The orders are prose, in `TickAppliesInOrder` and the Clock comment.
- **Grant order.** No field holds it. `granted_at` can tie, because time may repeat. The
  text says "in the order they were granted" and, in the Clock comment, "Grants are
  processed one at a time, so that order is total where granted_at ties." It adds no
  grant sequence to `Lease`. That is a design T55 may want, and no ruling chose it.
- **The order of the shed queues.** The module has no ordered shed queue. Allium's
  reference says "Relationships currently produce `Set` (unordered). The declaration
  syntax for ordered relationships (which would produce `Sequence`) is pending a
  follow-up ALP." (`allium-skill-reference/allium/language-reference.md`). So the text
  states the order as `HeldRecordsOldestFirst` already does, as the order the entries are
  created in: every entry of an earlier lapse before any of a later one. The decays'
  tie-break is stated the same way, "in the order they were created". Nothing in the text
  says that a reader sees that order. How the shed queues are read is the module's open
  question 2, which `tickets/T39-decide-q2-q6.md` owns.
- **A time trigger judged against the held time.** Every temporal trigger the reference
  shows compares with a bare `now`, and it does not say whether a trigger whose other
  side is `max(now, queue.latest)` is temporal. The checker and the analyser accept the
  ruled triggers. The pinned planner does not class them as temporal, and its output
  changes in seven ids when the ruled text is applied:
  - three are no longer printed: `temporal.LeaseLapses`,
    `temporal.SupersededRecordDecays` and `temporal.DeadLetterDecays`;
  - four have the `trigger_source` `external` where they had `temporal`:
    `rule-success.LeaseLapses`, `rule-failure.LeaseLapses.1`,
    `rule-success.SupersededRecordDecays` and `rule-success.DeadLetterDecays`.

  The text keeps the ruled shape. That is the drafting agent's reading of the
  maintainer's answer of 2026-12-08, which was given with the planner's change shown
  ([The two questions review T42-2 raised](#the-two-questions-review-t42-2-raised)), and
  the measurement is under [The checks](#the-checks).

### The two base variants

These are the texts the ticket asked for, written before the ruling. Both variants give:
the Clock comment, with the three statements about `now` and the tick; the words due,
tick and outcome in the vocabulary; the rewritten Lease expiry comment; the labels on the
expiry rules' guards; and the rewritten `ExpiryRecoversWithinTtl`. Where a text had to
take one answer in order to be a text at all, the base text took the answer that adds no
rule, no state and no surface beyond its own variant. That was a way to pick a text to
check, not a recommendation. The table gives what the base text took, the replacement
text that was offered for the other answer, and what was ruled.

| Open point | The base text takes | Replacement text for the other answer | Ruled |
| --- | --- | --- | --- |
| 1c, which outcomes move the latest time (form (a)) | Only a rule that reads `now` | Add the same `requires` and `ensures` to the six rules that start an outcome without reading `now`, and drop "A rule that reads no now leaves queue.latest alone." from the Clock comment | As the base text, under the held form |
| 2, one outcome or several | Several: each lapse and each decay is one outcome | Replace the first sentence of the Clock comment's last paragraph with: "A tick that finds something due is one outcome: its lapses and its decays are all applied or none is, and the invariants hold after the whole of it." The next sentence, on a tick that finds nothing due, is open point 3's and stands beside either | As the base text |
| 3, a tick with nothing due | No outcome; it does not move time on | Form (b): replace "A tick that finds nothing due is no outcome, as a rejected action is none." with "A tick is an outcome even when nothing is due: the next outcome's now is at or after it." Form (a): the rule and the surface under [Alternates](#alternates) | The other answer: every tick moves time on, by a rule |
| 4, what a tick reports | Not stated | Replace "The module does not say what a tick reports." with "A tick reports the leases it lapsed, the number of superseded records it removed and the number of dead letters it removed." for the leases and two counts, or with "A tick reports the leases it lapsed and the superseded records and the dead letters it removed." for the leases and the entries | The leases and two counts, as a guarantee on the surface |
| 4, where the tick is stated | The Clock comment only | On a surface: the Timekeeping surface under Alternates, with the report's sentence as a third guarantee, `TickReports`. In rules: "the tick as rules" under Alternates. On the operator surface: the same guarantee there, once `tickets/T39-decide-q2-q6.md` has added that surface | On a surface, with a rule for the tick |
| The order within a tick | Nothing, as today | One sentence for each question ruled, in the Clock comment | All four questions, in the Clock comment and a guarantee |
| 5, the expiry rules' guards | Restatements, labelled | Under [Open point 5, the other reading](#open-point-5-the-other-reading) | Restatements, with `LeaseLapsed` carrying the time |

Three things in the base text were the draft's own. It says an outcome has one `now`,
which the module says nowhere today; both implementations read the clock at most once for
each outcome. That sentence stands in a paragraph of its own, after the three statements
the comment attributes to the maintainer. It says no action is processed inside a tick,
which is more than ruling 3 needs (open point 2). Those two were confirmed on 2026-12-07
and are in the ruled text, the first as "An outcome has one time". And it says `now` is
the clock "as the rules see it", which puts an implementation's hold in front of the
rules and outside the module. That went with the forms that were not taken: in the ruled
text `now` is the reading itself, and the hold is in the rules.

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

Not taken: the two guards were ruled to be restatements
([Open point 5](#open-point-5-the-expiry-rules-two-guards-n37)). This is the text the
other reading would have needed.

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

The ruled text is built from three of these: the held form, the `at` that `LeaseLapsed`
carries, and the Timekeeping surface with a rule for the tick. It does not copy them. Its
`TickMovesTimeOn` takes the held form's `let` and has no `requires`, its surface's first
guarantee is `TimeNeverDecreases`, and it has two guarantees the alternates lack. So the
snippets below are the alternates' own and not the ruled text's.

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
| The ruled text | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |
| The ruled text with the three triggers bare (not taken) | exit 0 | exit 0, the same line | exit 0, the same line | exit 0 |

The ninth row is a fifth run of the driver, of that one patch, at `1b7c51a` with this
record and its ticket changed and uncommitted. There the unfiltered `git status --short`
before the patch listed those two files, `git status --short docs/specs` listed the
module after the `git apply`, and it printed nothing after the reversal. The first eight rows are still the fourth run.

The tenth row, the ruled text, was checked three times. The first run of the driver, of that
one patch, was at `1d53784`, before the merge of the base, with two files of the Quint
series changed and uncommitted, `.scratch/quint-model/QM09-clock-timestamps-decay.md` and
`.scratch/quint-model/README.md`. The unfiltered `git status --short` before the patch
listed those two files and nothing under `docs/specs`, `git status --short docs/specs`
listed the module after the `git apply`, and it printed nothing after the reversal.

The merge at `4a29333` brought T49's change to the module, and the patch of the first
run no longer applied to it. The ruled text was cut again on the merged module and
checked again at `4a29333`, with nothing uncommitted: the unfiltered `git status --short`
printed nothing before the patch and after the reversal, and
`git status --short docs/specs` listed the module after the `git apply`. All four steps
exit 0 again. The re-cut changed no line the ruled text adds or removes: the 294 added
and 61 removed lines of the two patches are the same, line for line. What changed is the
patch's context, which now carries the `ensures: pocket.position = null` that T49 gave
`ReleaseIdlesEmptyPocket`, `LeaseExpiryParksPocket` and `LeaseExpiryIdlesEmptyPocket`,
and the position of every hunk after the vocabulary.

The merge at `2de1b86` brought T45's change, and the text was cut a third time, checked
there the same way and with the same results. The row and the fence under
[The ruled text](#the-ruled-text) are that third run's. It again adds 294 lines and
removes 61. One phrase of what lands differs: `ExpiryRecoversWithinTtl` opens "A consumer
id whose pulls, acks, nacks and renewals all stop", in T45's words, where the text the
maintainer ruled on had "A consumer whose". The rest follows T45 without a choice: the
header names decision 0027 beside 0019, `Publish` has no publisher, and the join rules are
gone from the context.

The nine rows before it are not run
again; their texts are the ones that were weighed, against the module before T49. Three
drafts that followed only the answers of 2026-12-07, one for each way to state the tick,
were checked the same way before the third asking; their results are in the hand-back
notes of `tickets/T42-clock-model.md`, and the ruled text replaces them.

The gates check syntax and structure. They accept a comment whatever it says, so they
show nothing about the wording of the Clock comment, and they do not show that an
implementation meets it. A pass of "the tick as rules" shows that its rules parse and
that every trigger has a provider and a listener; it does not show that a tick drains. A
pass of the ruled text shows the same and no more: nothing in it shows that a tick drains,
applies its work in the ruled order or reports what the guarantee says.

**What the planner prints, measured after the ruling.** `just plan-spec pachinko` lists
the test obligations the pinned planner derives from the module. Review T42-2, the review
of this record and of T55 that `tickets/T42-clock-model.md` calls for at its step 7, ran
it at `68f6aaa` on the module as it is and on the module with the ruled text applied. It
prints 242 obligations for the module and 247 with the ruled text, and no diagnostic for
either. At `2de1b86`, with T45 in the module, it prints 231 and 236, and 239 with the bare
triggers described below; every difference listed here is the same there.

- Eight are added: `invariant.GrantedNotAfterLatest`, `invariant.EndedNotAfterLatest`,
  `invariant.ShedNotAfterLatest`, `invariant.HeldNackNotAfterLatest`,
  `invariant.DeadLetterNackNotAfterLatest`, `rule-success.TickMovesTimeOn`,
  `surface-actor.Timekeeping` and `surface-provides.Timekeeping`.
- Three are no longer printed: `temporal.LeaseLapses`, `temporal.SupersededRecordDecays`
  and `temporal.DeadLetterDecays`.
- Four change class: `rule-success.LeaseLapses`, `rule-failure.LeaseLapses.1`,
  `rule-success.SupersededRecordDecays` and `rule-success.DeadLetterDecays` have the
  `trigger_source` "external" where they had "temporal".

`just check-specs` and `just analyse-specs` show none of this. Both pass the ruled text,
as the table says, with `timeout:` naming the three rules on two surfaces. The reference
says of `timeout:` "References to temporal rules that apply within this surface's context
(the rule name must correspond to a defined rule with a temporal trigger)", and its
validation rule 35 says "Rule names referenced in `timeout` clauses must correspond to a
defined rule with a temporal trigger." It does not say whether a trigger against
`max(now, queue.latest)` is a temporal one. So the checker accepts under `timeout:`
three rules the planner does not class as temporal. Whether the checker classes them as
temporal or does not apply rule 35 here is not established, nor is which class is the
language's.

What rests on the three ids in the tree today is three test tags,
`// obligation: temporal.LeaseLapses` in `crates/libpachinko/tests/queue/expiry.rs` and
the two decay ids in `crates/libpachinko/tests/queue/decay.rs`. No gate asserts on a
tag: [Testing](../reference/testing.md) calls the planner's list "a suggestion for a
ticket's test list, not a gate".

The same text with the three triggers written bare, `<= now`, and the hold kept in each
rule's body, was planned as well. It prints 250 obligations: the eight above are added,
none is dropped, and the four keep "temporal". Both gates pass that text too, and the
run is the eleventh row of the table: the driver at `68f6aaa`, of that one patch, with
this record and T55's ticket changed and uncommitted, `git apply` exit 0,
`just check-specs` exit 0, `just analyse-specs` exit 0 and `git apply -R` exit 0, the
module listed as modified between the apply and the gates and not after the reversal. A
bare trigger judges "due" against the clock's reading and not against the held time, so
it is wrong for a deadline that lies between the reading and the latest time, while
`TickDrains` says the tick applies every lapse due at the greater of the two. That is a
reading of the two texts and not a measurement.

This cost was found after the ruling. It was not among the costs of "Form (a), held" or
of "Surface plus a tick rule" that the maintainer was shown at the time. It was put on
2026-12-08 with the measurement above, and by the drafting agent's reading of the answer
the ruled triggers stand
([The two questions review T42-2 raised](#the-two-questions-review-t42-2-raised)). The
fence under [The ruled text](#the-ruled-text) is unchanged.

## Consequences

Each consequence follows from the ruling its line names.
`tickets/T55-land-clock-model.md` lands them; this record lands none.

- **The specification.** It gains what [The ruled text](#the-ruled-text) lists:
  `Queue.latest`; a `let` and an effect in fourteen rules; `at` on `LeaseLapsed`; the
  temporal triggers' comparison with the held time; five invariants; the Timekeeping
  surface with `Tick()` and four guarantees; `TickMovesTimeOn`; the Clock comment and the
  words due, tick, outcome and latest time; and the Lease expiry comment, the Lease end
  comment, the Decay comment and `ExpiryRecoversWithinTtl` reworded around the tick (open
  points 1 to 5 and the order within a tick). No rule gains a `requires`, and no other
  guard or effect of a rule changes. The rules of the lapse stay as they are (open point
  6), and `NeverRefusedForCapacity` keeps its text (the findings).
- **What a caller can see, in stamps.** Given the same clock readings, and none of them
  behind an earlier one, every stamp is today's. After a backward step of the source, the
  Rust's stamps differ from today's in one kind of case: today its hold moves where, as
  ruled, no rule reads the clock, on an accepted publish that stamps nothing and on a
  publish refused for an equal rank (sub-point 1c and the first finding). An example: the
  hold stands at or below 100; a publish of a new key is accepted at 500, the source goes
  back to 100, and a lease is renewed. Today it is extended from 500, and as ruled from
  100. An idle tick is not such a case, because every tick moves time on (open point 3):
  with the hold at 100, an idle tick reads 200, the source goes back to 150, and a pull
  is granted, stamped 200 today and as ruled.
- **What a caller can see, otherwise.** The source changes what a lease does across a
  step of the wall clock or a suspend (open point 7): after start no step of the wall
  clock moves the reading, and where the monotonic clock does not count a suspend a lease
  lasts its awake time and the stamps fall behind true time by the time suspended
  ([the worked examples](#a-worked-example-a-correction-after-start)). The Rust's tick
  reports what it reports today, and the double's report keeps its lapsed leases and
  gives two counts where it gives the decayed entries today (open point 4). At equal
  `expires_at` the lapses come in grant order, which is the Rust's order today for as
  long as its lease ids increase in the order of granting (the order within a tick).
  When a lease ends does not change (open point 6).
- **The Quint model.** It has no clock yet. The Quint series' clock ticket, QM09, adds it
  after the specification changes, and picks its clock by what the landed rules do with a
  reading behind the latest time. As ruled that is the held row: two values, `clock` and
  `now`, and the ticket that replays the model's timed traces against the Rust, QM11, can
  replay a backward step of the clock if the model's reading steps, its first `now` and
  its floor are the Rust's. The four new guarantees and the five new invariants become
  properties of the model as it reaches them (decision 0022). The series is written
  against an idle tick that fires no rule, so T55 rewrites the text that open point 4
  names, and QM09 waits for T55.
- **Decision 0019.** It carries a note dated 2026-12-08 and is otherwise as it was. Its
  paragraph on the clock and the last line of its reopen list are overtaken when T55
  lands, as [Where decision 0019 is marked](#where-decision-0019-is-marked) says, and
  branch A stands.
- **Other tickets.** The start rule of `tickets/T47-start-rule-and-config-bounds.md`
  creates the `Queue`, so it gives `latest` its first value, which no ruling here fixes.
  A value that is not below every reading departs from the Rust, whose `latest` starts at
  0, at the first backward step of the clock, and QM09 says such a model cannot be
  replayed over a negative advance (open point 1, on the first value of `latest`).
  `tickets/T43-caller-contract.md` is done. Its record, decision 0025, makes the lease
  id a UUIDv7 whose timestamp is the claim's `now` and whose ids only rise, and
  `tickets/T50-lease-id.md` lands that. Under the anchored source that timestamp is the
  anchored time and not the wall clock's reading. Where the two rulings meet, three
  points are left to T55, the first two with a stop if T50 has landed by then and the
  third shown to the maintainer at T55's first checkpoint, with a stop if it is corrected: whether the tie-break of the lapses may rest on
  the lease id once ids only rise (the order within a tick), which time an id takes when
  the reading is behind the latest time, and this record's inference that a stepped id
  timestamp does not move the latest time
  ([What T43's note asks of this ruling](#what-t43s-note-asks-of-this-ruling)). T50's
  claim rule and the ruled text change the same rule, `PullClaimsFrontPocket`; whichever
  lands second starts from the other's merged text. `tickets/T39-decide-q2-q6.md` rewords
  the Lease expiry comment too, and the same holds there. T39 also owns how the shed
  queues are read, and so whether a reader sees the order the ruled text creates entries
  in. `tickets/T49-pocket-position-when-active.md` has landed on this branch's base. It
  changed `Pocket.position` and left the `Queue` entity alone, and the ruled text is cut
  on the module as T49 and then `tickets/T45-drop-joining.md` left it. T45 has landed too,
  and revised decision 0019. T50 revises it as well.

What T55 owes, in one list. The ticket has the steps; this is only what the ruling
obliges.

- **The specification**, first: the ruled text.
- **The Rust library.** The hold stays, and now answers to the rules. A refusal and an
  outcome that reads no clock no longer move it: the publish refused for an equal rank,
  the three accepted publishes that stamp nothing and the second, unreachable, return of
  `release` each read the clock today, and the library's walk model counts every
  publish as a clock read. The lapses of one tick that share an `expires_at`
  come in grant order. How the library keeps that order, by the lease id once ids only
  rise or by a grant sequence of its own, is not decided here: T55 stops for the
  maintainer first if T50 has landed, and otherwise keeps the order independent of the
  lease id. What the library owes on a refusal is that the latest
  time stays where it was; a reading that is taken and discarded is allowed.
- **The planner's ids.** T55 retags the three tests that cite `temporal.LeaseLapses`,
  `temporal.SupersededRecordDecays` and `temporal.DeadLetterDecays`, and compares the
  planner's output before and after the specification changes. The expected difference
  is the eight ids added, the three no longer printed and the four reclassified, as
  [The ruled text](#the-ruled-text) and [The checks](#the-checks) name them.
- **The points T43's note leaves**, none decided here. Which time a lease id's timestamp
  takes when the clock's reading is behind the latest time is a stop for the maintainer
  if T50 has landed, and is handed to T50 unasked if not. This record's inference that a
  stepped id timestamp does not move the latest time is shown to the maintainer, and
  T55 stops if it is corrected.
- **The service's clock.** `SystemClock` becomes an anchored monotonic clock behind the
  existing `Clock` trait: `pachinko` reads `SystemTime` once and adds `Instant`'s elapsed
  time. libpachinko still performs no effect, and no second trait is needed, so that is
  not a new kind of effect.
- **The double.** It holds no latest time today and lets its fake clock run back. As
  ruled the hold is in the rules, and so in the double's rule tables, with
  `TickMovesTimeOn` and the `at` on `LeaseLapsed`. Its report keeps the lapsed leases
  and gives two counts in place of the decayed entries, its decays go by expiry and then
  arrival within a category, and it gains no real clock.
- **`double/SPEC-NOTES.md`.** Findings 9, 10 and 13 (the time part) and notes N01, N28,
  N33, N35 and N37 are marked as applied. So is N34, the order of one tick's work, which
  the four answers on the order within a tick settle; it was not on the ticket's list,
  which was written before that order was deferred here.
- **The scenario catalog.** S085 stays as the probe that a refusal does not move the
  hold. Its wording changes from "reads no clock" to "leaves the latest time alone", and
  the double's count of clock reads stays as the double's own check and not an
  obligation of the specification. Each finding that a refusal moved the hold gains a
  row. S066 and S067 keep pinning branch A.
- **The answer owed to two other texts.** T55's hand-back tells
  `tickets/T52-refusals.md` and the open point of decision 0025 that whether a refusal
  may read the clock is answered, and how.
- **The handbook pages that go stale**, such as the sentence of
  [Tick order](../explanation/tick-order.md) "The specification leaves ordering within
  those phases open.", the account of `SystemClock` in
  [Architecture](../explanation/architecture.md), and decision 0019, which T55 revises.
- **The Quint series' text**: its README, QM09, QM11 and QM12, by "T55 rewrites them".
  The Quint model itself moves in the same change wherever it models what T55 changes
  (`AGENTS.md`).

## What would reopen this

- State that outlives the process. An anchored clock takes a new anchor at each start, so
  the first reading after a restart can be earlier than a stamp stored before it. The
  latest time would then have to be stored with the state. Storage is excluded from the
  module today.
- More than one process stamping the same queue: stamps from two clocks cannot be
  compared by one queue's latest time.
- A platform where the monotonic clock stops while the machine is suspended, if leases
  are expected to lapse on wall time across a suspend
  ([the sources](#the-clock-sources-compared) say which platforms those are), or a
  deployment on Windows, where the comparison could not establish what the anchored
  source does across a suspend or a discontinuous step of the wall clock.
- A requirement that `shed_at`, `nacked_at`, `granted_at`, `ended_at` and `expires_at`
  be true calendar time, for instance for an operator who reads them against other
  systems' logs. Stamps that look like calendar time were ruled to be enough.
- The lapse intent taken up again. The tick would then no longer lapse leases, unless the
  hard bound of its point 3 were kept, and the Clock comment and decision 0019's branch A
  would change with it.
- Something that reclaims for capacity. The tie among equal stamps in
  `NeverRefusedForCapacity` was left open and needs a decision then.
- The rest of the maintainer's note on the tick's report, if it is given and says other
  than the selection.
- The maintainer's answers on the points T43's note leaves. An answer that a lease id's
  timestamp moves the queue's time would give `queue.latest` a writer that reads no
  clock, against "Only rules that read now" as this record reads it.
- The maintainer overruling, at review, the drafting agent's reading that the ruled
  triggers stand. Another shape changes the ruled text, and with it what the planner
  prints and what `timeout:` names.
- A release of Allium whose checker enforces the planner's narrower reading of a
  temporal trigger against `timeout:`. The two `timeout:` clauses that name the three
  rules would then fail the gate, and the shape of the triggers would be asked again.
- An answer under T55 or `tickets/T50-lease-id.md` that the order of lease ids is not
  the order of grants for some pair of leases a tick can compare: the library then needs
  a grant order of its own.
- A version of Allium with a form for a value that never decreases, for the order of a
  temporal rule's firings or for what a tick hands back: the `let` in each rule, or the
  prose of the guarantees, could become a declaration.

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
- [Decision 0025: The caller contract](0025-caller-contract.md)
- [`pachinko.allium`](../specs/pachinko.allium), the root module
