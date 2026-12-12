---
id: T42
title: "Explore the clock model (findings 9, 10 and 13c, and finding 6's N37), have it ruled, then create the tickets that land it"
status: done
depends_on: [T41]
parallel_with: []
branch: ticket/t42-clock-model
estimated_size: L
---

# T42: Explore the clock model (findings 9, 10 and 13c, and finding 6's N37), have it ruled, then create the tickets that land it

## Context

`docs/specs/pachinko.allium` reads `now` in most of its rules and never says what `now`
is. It names no process that notices a due lease or a due shed entry, it does not say
that time cannot run back, and it does not say whether a refused action has a time at
all. `double/SPEC-NOTES.md`, the notes of the Python double of the library, raised
these as findings 9, 10 and 13 (its time part, called 13c here) and as note N37 under
finding 6; the notes are N01, N28, N33, N35 and N37.

On 2026-11-24 the maintainer ruled that the specification is to model the clock, and
sent the design to this ticket. This ticket explores, drafts and asks. It changes no
behaviour: no rule of the module, no line under `crates/` and no line under `double/`
moves here. Its deliverables are a draft of the specification text, a decision record,
a stop for the maintainer's ruling on the points below, and then the ticket files that
update the specification, the Python double and the Rust.

Nothing in this ticket re-opens a ruling. A finding that a ruling is wrong goes to the
maintainer as a question, never into the draft as a fix.

### The rulings (all 2026-11-24)

1. **The specification models the clock** (finding 10, N28). The maintainer's reason:
   the clock is central to correct behaviour, so the specification should model it and
   so account for ordering anomalies. Time never runs back: `now` never decreases. A
   refusal does not advance it.
2. **`now` may repeat** (finding 13c, N01). Two events can share a timestamp. No rule
   depends on a resolution, and milliseconds is each implementation's choice. This
   ticket checks each rule for the equal-timestamp case.
3. **A tick drains** (finding 9, N33 and N35). One `now`; every due lapse; then every
   due decay; until nothing is due at that `now`. So an entry a lapse creates with a
   zero TTL decays in the same tick. Both implementations already do this.
4. **The clock source: anchored monotonic is the starting position.** The service reads
   the wall clock once at start, and from then on `now` is that anchor plus the
   monotonic time elapsed since: in Rust, `SystemTime` for the anchor and `Instant` for
   the elapsed time; in Python, `time.time_ns()` and `time.monotonic_ns()`. The
   specification states only that `now` never decreases, and names no source. "Hold at
   the latest", `now = max(reading, latest)`, stays as a backstop. The maintainer
   prefers a monotonic clock to relying on that hold alone.
5. **The ticket's shape.** One exploring ticket, this one: it drafts the specification,
   writes a decision record, stops for the maintainer's ruling, then creates the
   tickets that update the specification, the double and the Rust.

"Starting position" in ruling 4 means the option the draft is built on and the others
are compared with. It is not yet the final choice of source: step 2's verification can
show a reason against it, and that reason goes to the maintainer.

### What the rulings leave open

Step 6 puts each to the maintainer. None is assumed.

1. **Where "`now` never decreases" lives.** Two forms, both to be drafted:
   - (a) the specification holds the latest time as state of the `Queue` entity, with
     an invariant. This is the sketch the maintainer selected when ruling on finding
     10. The sketch fixed no wording. A suggestion of this ticket, not a ruling: each
     rule that reads `now` requires `now` to be at or after the latest time and moves
     it on, and the invariant says that no stamp of a past event (`granted_at`,
     `ended_at`, `shed_at`, `nacked_at`) is later than it. An `expires_at` is
     `now + ttl` and is later than it by design, so the invariant cannot cover every
     timestamp.
   - (b) the specification only states that `now` never decreases, as ruling 4 words
     it, and holds no such state.

   Rulings 1 and 4 each word this differently, and the maintainer left the choice to
   this ticket's draft and their own ruling on it.
2. **Is a tick atomic as a whole?** Today the Rust applies a tick in one call and the
   double commits each lapse and each decay as its own outcome, checking its invariants
   after each.
3. **Does a tick with nothing due advance the latest time?**
4. **What a tick reports** (N33), and whether the specification or a surface says so.
   The two implementations report differently today.
5. **The expiry rules' guards** (N37). `LeaseExpiryParksPocket`,
   `LeaseExpiryKeepsPocketAtFront` and `LeaseExpiryIdlesEmptyPocket` each repeat
   `requires: lease.status = active` and `requires: lease.expires_at <= now` from
   `LeaseLapses`. If the tick's definition makes noticing a lapse and applying it one
   step, the two are restatements, they are labelled as the other restating `requires`
   of the module are, and the Lease expiry comment, which gives them a job ("the lapse
   stops at its guards"), is rewritten. If noticing and applying are two steps, with
   actions able to come between, they are real guards and the comment stands.
6. **The lapse intent**, raised by the maintainer under finding 6. See its own section.
7. **The source**, if step 2 finds something against anchored monotonic, and the two
   points the source raises: whether stamps must be calendar time, and where the
   Python pair of ruling 4 lives.

### The lapse intent

The maintainer's intent, in their words as recorded: a consumer may keep renewing an
expired lease so long as no other consumer has taken the pocket; "there could
potentially be some flaws there".

That is not what is built. Today the specification, decision 0019 (its "branch A") and
both implementations end an expired lease at the next tick, whoever is or is not
waiting, so a late action succeeds only until that tick. This is a gap between the
intent and the specification, not a ruling: the maintainer has not ruled that the
behaviour changes. This ticket works the intent out far enough for the maintainer to
rule, and chooses nothing. Four points must be worked out, each with a concrete example
of states and times:

1. **Where an overdue pocket stands among the claimable pockets.** Today
   `PullClaimsFrontPocket` claims only a `queued` pocket. Under the intent a pocket
   whose lease is overdue would be claimable by another consumer while still leased.
   Is it claimed before every queued pocket, at the position it holds, or after them?
2. **When `consecutive_expiries` counts, and whether a pocket still parks.** Today the
   count rises when the tick applies the lapse, and the pocket parks at
   `config.max_consecutive_expiries`. If a lease ends only when another consumer takes
   the pocket, does the count rise then, at `expires_at`, or never, and can a pocket
   still park after N?
3. **Whether a dead consumer's records may stay held with no end** when no other
   consumer comes. Today a lapse is the only end of a dead consumer's lease, and a
   lease's end is the only time its nacked records become dead letters, its superseded
   held versions become superseded records and its deferred versions are queued.
4. **The revision of decision 0019.** Branch A and the recovery bound it states
   ("`lease_ttl`, plus up to one sweep interval, plus ...") would change.

Texts of the module the intent collides with, for the worked examples: the Config
comment's "It is a liveness timeout: a live consumer renews, and a deployment that
wants fast recovery after a consumer dies sets a short lease_ttl" (the closure of open
question 5, 2026-11-23); the Open Questions comment's closure of question 8 by decision
0019; the `Consuming` guarantee `ExpiryRecoversWithinTtl`; the invariant
`OneActiveLeasePerConsumer`; and the Lease end comment. A conflict between the intent
and a closed question is reported to the maintainer as such.

### The source options weighed

Four were weighed when ruling 4 was made. The decision record compares them again with
step 2's evidence.

| Option | What `now` is | Known cost |
| --- | --- | --- |
| Wall clock plus the hold (today) | The system time, held at the latest reading | A backward step of the wall clock stretches every active lease by the size of the step (decision 0019 says so) |
| Anchored monotonic (starting position) | A wall-clock reading taken once at start, plus monotonic time elapsed | Stamps drift from true wall time if the system clock is corrected after start. Unverified: what the monotonic clock does across a suspend |
| Pure monotonic | Monotonic time since start, with no calendar meaning | Stamps are not calendar time |
| Wall clock with refusal | The system time; a reading earlier than the latest is refused instead of held | Not defined further when it was weighed. This ticket's reading: the action or tick that read the earlier time is refused or skipped. The comparison uses that reading and labels it as this ticket's; step 6 asks the maintainer to confirm it |

Two statements about these are **unverified** and step 2 verifies them against the
standard libraries' documentation: how each monotonic clock behaves while the machine
is suspended and when the system clock is stepped, and that anchored stamps drift from
true wall time when the system clock is corrected after start. The table they came from
was written from general knowledge and is not evidence.

One statement is **a proposed requirement, not a fact**: that pure monotonic loses
calendar stamps which the operator listing of `tickets/T39-decide-q2-q6.md` wants. T39
states no requirement for calendar timestamps in its listing. Whether `shed_at`,
`nacked_at`, `granted_at`, `ended_at` and `expires_at` must be calendar time is put to
the maintainer at step 6.

### What exists today

Re-read each at step 1; these were true when the ticket was written. Line numbers move,
so each is cited by the item it names.

**The specification** (`docs/specs/pachinko.allium`).

- `entity Queue` has one field, `next_position: Integer`. It holds no time.
- Three rules fire on time: `LeaseLapses` (`when: lease: Lease.expires_at <= now`,
  `requires: lease.status = active`, `ensures: LeaseLapsed(lease: lease)`),
  `SupersededRecordDecays` and `DeadLetterDecays`. The `Consuming` surface lists
  `LeaseLapses` under `timeout:`. No surface reports a lapse or a decay.
- The three expiry rules answer `LeaseLapsed` and each repeats the two guards of open
  point 5, beside `requires: pocket.status = leased`.
- The Lease expiry comment, above `LeaseLapses`, says the clock emits `LeaseLapsed`
  once per active lease whose `expires_at` has passed, that the lapse is handled in the
  same stream as the consumer's actions, that it "stops at its guards" when an action
  processed first released the lease or moved `expires_at` on, and that a late action
  processed before the lapse succeeds. It cites decision 0019.
- `ExpiryRecoversWithinTtl`, a guarantee of `Consuming`, says a consumer whose actions
  stop loses its lease "lease_ttl after the last of them, plus the delay before the
  lapse is processed".
- Rules that stamp from `now`: `Supersede` and `DropStalePublish` (`shed_at`,
  `expires_at`), `PullClaimsFrontPocket` (`granted_at`, `expires_at`),
  `PullWithinLease`, `Renew`, the four mark rules (`lease.expires_at`),
  `NackMarksRecord` (`nacked_at`), the two Release rules and the three expiry rules
  (`ended_at`). Of the six Lease end rules, the three that create an entry stamp it
  from the `ended_at` their `Freed` carries, not from their own `now` (the Lease end
  comment says so).
- Invariants that compare timestamps: `GrantedBeforeExpiry` and `EndedAfterGrant` on
  `Lease`, the two on the shed entities that put `shed_at` and `nacked_at` at or before
  `expires_at`, and the three TTL invariants. `NeverRefusedForCapacity` orders removal
  for capacity by "oldest shed_at first" and "oldest nacked_at first".
- The module carries the comment on `entity SupersededRecord` that `shed_at` does not
  order a key's versions, and labels on the restating `requires` of
  `PullClaimsFrontPocket`, `PullWithinLease` and the two Release rules. The expiry
  rules' guards carry no such label; they wait on this ticket.

**The Rust.**

- `crates/libpachinko/src/queue.rs`: `Queue` has a field `latest: Timestamp`, and its
  private `fn now` sets `latest` to the greater of itself and the clock's reading and
  returns it. Its doc comment says the queue's `now` "never goes back, even when the
  clock does". The unit test `now_never_goes_back_when_the_clock_does` in the same file
  pins it.
- `crates/libpachinko/tests/queue/settle.rs`, the test tagged `// scenario: S085`
  (`a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing`): it moves the
  clock to 500, has two changed marks refused, sets the clock back to 100, and asserts
  that a renew then extends from 100. Its comment reads "The queue's clock never runs
  back: had a refusal read the clock at 500, a renew at 100 would extend from 500."
  That shows a refused mark conflict does not advance `latest`. It shows nothing about
  the other refusals.
- `crates/libpachinko/src/queue/publish.rs`, `publish`: it calls `self.now()` after
  the unknown-publisher guard and before `self.pockets.publish(...)?`, the call that
  can refuse. So a publish refused for an equal rank appears to advance `latest`
  today, against ruling 1. This was read, not run; step 1 shows it with a test in
  scratch or corrects it. In `pull.rs`, `renew.rs` and `settle.rs` beside it the calls
  of `self.now()` that were read sit after the guards that refuse, but those files
  were not checked path by path. Step 1 checks every path.
- `crates/libpachinko/src/queue/expiry.rs`, `tick_counting`: it calls `self.now()`
  once and unconditionally, so a tick with nothing due advances `latest` today; it
  lapses every lease `Leases::due` returns, then calls `self.shed.decay(now)` once,
  and returns a `TickReport` of the lapsed leases and two counts. The whole tick is one
  `&mut self` call. Its helper `lapse` returns `None` when the lease is no longer
  active.
- `crates/libpachinko/tests/queue/decay.rs`,
  `with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them`, pins ruling 3's
  zero-TTL case.
- `crates/libpachinko/src/clock.rs` defines the `Clock` trait, one method `now`, with
  `FakeClock` beside it. `crates/pachinko/src/clock.rs` holds `SystemClock`, whose
  `now` reads `SystemTime::now()`; its doc comment says the system time can step back
  and that the queue keeps the latest reading.
- `crates/pachinko/src/actor.rs`: the ticker sends one `Tick` every `--sweep-ms`
  (default 1000, `docs/reference/configuration.md`) on its own lane, and the one owner
  task applies it.

**The Python double** (`double/`, with its notes in `double/SPEC-NOTES.md`). It lives
on the branch `build-python-double` and was not on `main` when this ticket was written.

- `double/pachinko_double/queue.py`: `Queue.tick()` reads the injected clock once, even
  when nothing is due, applies each due lapse as its own outcome, then reads the due
  decays from the state the lapses left and applies each as its own outcome, and
  answers a `TickReport` of the lapsed leases and the decayed entries themselves. For
  every other trigger the clock is read at most once per outcome and only when a rule
  reads `now`, so a refused action reads no clock.
- The double holds no latest time and no guard: nothing in `double/pachinko_double/`
  stops `now` from decreasing. `FakeClock.set` in `double/pachinko_double/effects.py`
  accepts an earlier time on purpose, and its docstring says a state reached that way
  may break an invariant such as `GrantedBeforeExpiry`.
- The double ships no real clock: `effects.py` says so, and `FakeClock` is its only
  one. Ruling 4 names a Python pair of calls, and nothing in the double would call
  them today.
- `double/pachinko_double/expiry.py`, `due_lapses`, is the filter N37 describes: only
  active leases whose `expires_at` has passed are offered.

**Decision 0019** (`docs/decisions/0019-service-runtime-tokio-and-http.md`). Three of
its paragraphs bear on this ticket:

- "Open question 8, closed with branch A": a late action the owner applies after
  `expires_at` but before the lapse succeeds; recovery after a dead consumer takes
  `lease_ttl`, plus up to one sweep interval, plus the tick and command in progress;
  "A tick samples `now` once, so a lease that expires during a long tick waits for the
  next one."
- "Clock": the real clock is `SystemTime` behind the queue's clamp; a backward step
  stretches every active lease by the size of the step; "A suspend-aware clock is a
  listed follow-up that no ticket owns yet."
- Under "What would reopen this": a machine that sleeps, or a wall clock that steps.

Scenarios S066 and S067 of `docs/reference/testing.md` are tagged `decision:0019` and
pin branch A; S006, S007, S059, S065, S073, S074 and S085 are the other rows that turn
on the clock.

### The other tickets

- **T41** (`tickets/T41-tick-order-investigation.md`) investigates the order of work
  within one tick (N34) and rules nothing. It feeds this ticket, which is why this
  ticket depends on it: the draft's tick uses the order the maintainer rules on from
  T41's handbook page, and the follow-up tickets land it; if none is ruled, the order
  stays an open point.
- **T39** (`tickets/T39-decide-q2-q6.md`) rewords the Lease expiry comment and
  `ExpiryRecoversWithinTtl` for `new_pocket_first`. This ticket's follow-up owns the
  Lease expiry comment. Whichever lands second re-reads the other's merged text and
  starts from it; each follow-up ticket written at step 7 says so.
- **T43** (`tickets/T43-caller-contract.md`) makes the lease id a UUIDv7, whose
  timestamp should come from the specified `now`. T43 notes this ticket and does not
  wait on it. T43 owns what the actions answer; what a tick reports is this ticket's.
  T43's follow-up revises decision 0019 for the lease id.

  **Note from T43, dated 2026-12-07.** At T43's step 5 the maintainer answered three
  things that bear on this ticket. Decision 0025 records them, and T43's hand-back
  notes quote each answer as given.

  - *The clock read on a refused publish stays here.* Asked which ticket fixes the
    Rust's call of `self.now()` before a publish is refused for an equal rank, the
    maintainer answered: "option 1. leave it to t42, but be sure to add a dated note to
    t42." Option 1 was to leave the fix to this ticket's follow-up; T43's refusals
    follow-up does not move that read.
  - *The lease id's timestamp is the rule's `now`.* The answer was "Yes: the id's
    timestamp is `now` (Recommended)". The id is a UUIDv7, whose timestamp RFC 9562
    counts in milliseconds since the Unix epoch, and section 6.1 says "If other
    timestamp sources or a custom timestamp Epoch are required, UUIDv8 MUST be used".
    The question put it to the maintainer that this leaves out a `now` with no calendar
    meaning, the "Pure monotonic" row of "The source options weighed", and that the
    wall clock plus the hold and the anchored monotonic row both fit. That reading of
    the RFC is T43's and Neon's, not a ruling on this ticket's open point.
  - *A claim reads `now` before it asks for its id*, the reverse of today's order in
    `queue/pull.rs`; T43's lease-id follow-up makes that change. Asked what a claim
    does when no id stamped `now` would be above the last id granted, the maintainer
    answered "(c) The generator steps ahead": the id is stamped later than `now`, as
    RFC 9562 section 6.2 allows, and `granted_at` stays `now`. So an id's timestamp
    can run ahead of the queue's `now`. The answer the maintainer confirmed says the
    timestamp is "never a second clock read". That a stepped timestamp does not advance
    the queue's time is T43's executor's reading of ruling 1 here, shown to the
    maintainer on a page and not part of the confirmed text; this ticket's follow-up
    confirms it or corrects it.
- **T45** (`tickets/T45-drop-joining.md`) revises decision 0019 for the join routes.
  With this ticket's follow-up and T43's, three tickets revise that record; whichever
  lands later re-reads the notes the earlier ones added.
- **T47** (`tickets/T47-start-rule-and-config-bounds.md`) adds a start rule that
  creates the `Queue`, and **T40** (`tickets/T40-pocket-order-model.md`) may reshape
  the `Queue` entity. Under open point 1(a) the latest time is `Queue` state, so the
  start rule gives it its first value and T40's outcome may move the field. The draft
  names both dependencies.

### Risks (`CONVENTIONS.md` §13)

- **A clock claim from memory.** No statement about `Instant`, `SystemTime`,
  `time.monotonic_ns()` or `time.time_ns()` enters the comparison or the decision
  record without a quoted source, its URL as a code span, the version it documents and
  the date read.
- **The draft is not the specification.** `docs/specs/pachinko.allium` does not change
  on this branch (`AGENTS.md`, invariant 1: the specification moves first, in the
  follow-up ticket that owns it). The draft is checked on a scratch copy of the change
  and reversed.
- **A choice slipped in as a fact.** Each open point is the maintainer's. A draft that
  only works under one answer says which answer it assumes, and gives the other.
- **Dropping the hold.** The hold is ruled to stay as a backstop. A follow-up that
  replaces `SystemClock` and removes `latest` breaks the ruling.
- **A new kind of effect.** A monotonic clock read is the clock effect behind the
  existing `Clock` trait if `pachinko` composes the anchor and the elapsed time, and
  libpachinko still performs no effect (`AGENTS.md`, invariant 2). If the draft needs a
  second trait in the library, that is a new kind of effect and needs its own decision
  record first; say so at step 6.
- **lychee and typos over `tickets/` and `docs/`.** The follow-up tickets write paths
  and URLs as code spans. The decision record is a handbook page and follows
  `review-docs`.

## Goal

The maintainer has, in one decision record, a clock model they can rule on: the draft
specification text in both forms of open point 1, a tick defined so that each of open
points 2 to 5 has its options and their consequences stated, the lapse intent worked
out on its four points, the four sources compared on verified evidence, and a table of
every rule and invariant checked for the equal-timestamp case. The maintainer's ruling
on each open point is recorded there, dated. The tickets that land the ruling exist
under `tickets/`, each self-contained, with their rows in `tickets/README.md`. Nothing
a caller can observe has changed.

## Non-goals

- No edit to `docs/specs/pachinko.allium`, to anything under `crates/`, or to anything
  under `double/`. The follow-up tickets make those.
- No ruling on the order of work within a tick: that is the maintainer's, from T41. If
  the maintainer deferred it from T41 to this ticket, step 6 asks it; this ticket still
  chooses nothing.
- No new dependency and no change to a manifest or a lockfile.
- No choice among the open points on the maintainer's behalf.
- No rewrite of decision 0019. A decision record is history; it is marked, as decision
  0020 was marked with a dated note when a ruling overtook one of its sentences.
- No design of what pull, renew, ack, nack, publish or release answer (T43).

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/decisions/<nnnn>-clock-model.md` | new | The decision record; `<nnnn>` is the next free number when step 5 runs, since T40 and T43 write records too |
| `docs/manifest.yml`, `docs/decisions/README.md`, `docs/README.md` | shared, own lines | The record's registration, its row in the index, and its link where the other decisions are listed |
| `tickets/T<nn>-*.md` | new | The follow-up tickets, numbered from the next free id when step 7 runs; each that changes the specification carries the Quint model's conditional row and step, written out in full as step 7 says, whether or not this ticket's base holds `quint/pachinko.qnt` |
| `.scratch/quint-model/QM09-clock-timestamps-decay.md`, `.scratch/quint-model/QM11-replay-lapses-and-time.md`, `.scratch/quint-model/README.md` | shared, own lines, if the base holds them, whether or not it holds `quint/pachinko.qnt` | QM09's `depends_on` and its "Blocked by" cell in the index: `T42` replaced by the id of the specification ticket step 7 creates. QM11's `depends_on` and its "Blocked by" cell: the id of the ticket that lands the ruled clock in the Rust, added if it is another ticket |
| `tickets/README.md` | shared, own lines | T42's Status cell; the follow-up tickets' rows and their place in the graph |
| `tickets/T42-clock-model.md` | ticket | `status:` and hand-back notes |

## Steps

0. **The worktree and the baseline.** Create the branch and its worktree from `main`
   after T41 has merged (`CONVENTIONS.md` §11). Run `just initialize` (network,
   authorised by this step). Run `just check` on the untouched worktree and quote its
   last line as the baseline. If `main` does not hold `double/`, read the double with
   `git show` from the branch that holds it, record that branch's commit in the
   hand-back, and edit nothing there.
1. **The re-read.** Use the `plan-change` skill. Re-read everything "What exists today"
   names and record each sentence that no longer matches; work from what the tree
   says. Read T41's merged handbook page and any ruling recorded from it. Then, for
   the Rust, list every path that returns a refusal from `publish`, `pull`, `renew`, `release`,
   `ack` and `nack`, and show for each whether `self.now()` runs before it; for the
   double, do the same for its refusals. The result is a table in the hand-back. A
   refusal that reads the clock is a finding for the maintainer, not a fix.
2. **The clocks, verified.** **Network, authorised by this step**, read-only. Read and
   quote, each with its URL as a code span and the date read:
   - Rust, at the release `rust-toolchain.toml` pins (1.99.1 when this ticket was
     written): the documentation of `std::time::Instant` and `std::time::SystemTime`,
     `https://doc.rust-lang.org/<version>/std/time/struct.Instant.html` and
     `.../struct.SystemTime.html`, including the "Underlying System calls" and
     monotonicity sections, for what `Instant` does while the machine is suspended on
     each platform the service runs on, and what a step of the system clock does to
     each type.
   - Python, at the version `pyproject.toml` pins (3.14 when written): the `time`
     module, `https://docs.python.org/<version>/library/time.html`, for
     `time.monotonic_ns()`, `time.time_ns()` and `time.get_clock_info()`, and PEP 418,
     `https://peps.python.org/pep-0418/`, for suspend and for clock steps.
   - tokio, at the version `Cargo.lock` pins: what clock `tokio::time::sleep` runs on,
     since the ticker's sweep is one, from the pinned source in the registry cache or
     its documentation.

   Fill the table of the four source options from those quotes alone. Where the
   documentation is silent or says the behaviour is platform-specific, write that; do
   not fill the cell from general knowledge. Show by a worked example that anchored
   stamps drift from true wall time when the system clock is corrected after start,
   or correct the claim.
3. **The equal-timestamp check.** One row for each rule and each invariant of the
   module that reads `now` or compares two timestamps, and for
   `NeverRefusedForCapacity`'s two orders: what the rule or invariant does when two
   events share a timestamp, and whether that is defined, an order left open, or a
   defect. At least these cases: a lease granted and due at one `now`
   (`lease_ttl = 0`, S006); an action and a lapse at one `now`; two leases with equal
   `expires_at` in one tick (T41's subject); two shed entries with equal `shed_at` or
   equal `nacked_at` under the capacity order; `ended_at = granted_at`; a nack and its
   lease's end at one `now`. Also state whether any rule needs a resolution, with the
   evidence. A defect is reported at step 6 and fixed nowhere in this ticket.
4. **The draft.** Use the `spec-change` skill for the Allium, and read only the
   reference pages it points to. Write the draft as a patch against
   `docs/specs/pachinko.allium`, kept under `ai_tmp/t42/`, in two variants for open
   point 1, form (a) and form (b). Each variant gives: the statement that `now` never
   decreases and that a refusal does not advance it; the tick, one `now`, the lapses,
   then the decays, until nothing is due, with a sentence on why one pass of each
   reaches that state or why it does not; the rewritten Lease expiry comment and
   `ExpiryRecoversWithinTtl`; and, for open points 2 to 5, the text under each answer.
   For open point 5 give both readings in full: the labels on the two guards and the
   rewritten comment, and the comment as it stands with the reason the guards are
   real. For the lapse intent, write the worked examples of its four points, and
   sketch the rules that would change; do not draft them as the specification's text
   unless the maintainer rules the behaviour changes.

   Check each variant's syntax without moving the specification: apply the patch with
   `git apply`, run `just check-specs` and `just analyse-specs` and quote their output
   and exit status, then reverse the same patch with `git apply -R` and show
   `git status --short` empty of the module. If a variant cannot be made to pass, say
   so and quote the first failure; an unchecked draft is labelled unchecked.
5. **The decision record.** Use the `review-docs` skill. Write
   `docs/decisions/<nnnn>-clock-model.md` in the shape of decision 0020 (Context,
   Decision, Consequences, What would reopen this, Related pages), with its Decision
   section marked as proposed and awaiting the maintainer's ruling. It holds: the five
   rulings with the maintainer's reason; the source comparison with step 2's quotes;
   step 3's table; both variants of the draft, as fenced text; each open point with its
   options and what each costs; the lapse intent's four points; and which paragraphs
   of decision 0019 a ruling would overtake (branch A, "Clock", and the reopen
   bullet). Register it in `docs/manifest.yml`, `docs/decisions/README.md` and
   `docs/README.md`. Run `just check-docs`.

   **Adversarial review** (`CONVENTIONS.md` §14), over the decision record, the two
   patches and the hand-back tables, before the maintainer is asked. Ask: whether any
   statement about a clock lacks a quoted source and version; whether the record
   states a ruling the maintainer did not make, or presents the lapse intent or the
   calendar-stamp point as decided; whether either variant changes behaviour beyond
   the rulings; whether the draft tick can leave something due at its `now`; whether
   step 3 missed a rule or invariant that reads a timestamp; whether the hold is still
   present in every option built on anchored monotonic; whether a refusal can advance
   the latest time under form (a); and whether anything outside Files touched changed.
6. **Authorisation required: the maintainer's ruling.** Give the maintainer the
   decision record and ask, quoting this ticket's Context, in this order:
   - open point 1, form (a) or form (b);
   - open points 2, 3 and 4 on the tick: atomic or not, whether an idle tick advances
     the latest time, and what a tick reports and where that is stated;
   - the order of work within a tick, if T41 left it unruled or the maintainer
     deferred it to this ticket, with T41's page and its options;
   - open point 5, the N37 guards, with what the answer to the tick implies for it;
   - the lapse intent: whether the behaviour changes, and if so each of its four
     points;
   - the source: whether anchored monotonic stands on step 2's evidence; whether
     stamps must be calendar time; whether the double gains a real clock or the Python
     pair is recorded as guidance only; the reading of "wall clock with refusal";
   - each defect or clock-reading refusal steps 1 and 3 found, the refused equal-rank
     publish among them if step 1 confirms it;
   - whether decision 0019 is marked by the follow-up ticket that changes the code, as
     this ticket proposes, so that the record stays true of the code until then, or
     here;
   - the follow-up tickets' split, with step 7's proposal, and their base branch,
     given where `double/` lives.

   Then stop and do nothing further until the maintainer answers. Quote the answers in
   the hand-back, dated. An answer that names something outside these points is a new
   design: record it and stop again.
7. **The ruling recorded, and the follow-up tickets.** Set the decision record's
   Decision section to what was ruled, with the date, keeping the options that lost
   and why. Then write the follow-up tickets, each to `CONVENTIONS.md` §11 and §14 and
   in the shape of this one, self-contained, with the ruling restated in it. The split
   is the one the maintainer gave at step 6. The proposal put to them there:
   - one ticket for the clock model: the specification first within it (`AGENTS.md`,
     invariant 1), with the Lease expiry comment, the N37 guards or their labels and
     `ExpiryRecoversWithinTtl`; then the Rust library and service and the Python
     double, `double/SPEC-NOTES.md` (findings 9, 10 and 13, and N01, N28, N33, N35 and
     N37 marked as applied), the scenario catalog, and the dated note in decision
     0019. The maintainer has so far landed a ruling that adds behaviour with its code
     and tests in one ticket, so that the specification and the code agree at every
     commit; a specification-only ticket is offered as the alternative, not assumed;
   - one more for the lapse intent, if the maintainer ruled that the behaviour
     changes, since it moves rules, scenarios S066 and S067 and decision 0019's branch
     A.

   Each names its dependencies on T39, T40, T43, T45 and T47 as "The other tickets"
   states them. Add their rows and their place in the graph to `tickets/README.md`.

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
   touches in the model: `LeaseLapses`, the lease extensions, the two decay rules and
   `ExpiryRecoversWithinTtl`. While the model has no clock (no `now` in
   `quint/pachinko.qnt`), a ticket that only says when something is due changes nothing
   in the model and says so in its hand-back; the Quint series' own clock ticket adds
   the clock afterwards.

   **The Quint series' two blockers**, if the base holds the files named here, whether
   or not it holds `quint/pachinko.qnt`. The series' clock ticket, QM09, waits for the
   follow-up that changes the specification: replace `T42` with that ticket's id in
   `depends_on` of `.scratch/quint-model/QM09-clock-timestamps-decay.md` and in QM09's
   "Blocked by" cell of the index in `.scratch/quint-model/README.md`. The series'
   ticket QM11 replays the model's timed traces in the Rust, and waits for the follow-up
   that lands the ruled clock in the Rust: if that is another ticket than the one
   above, add its id to `depends_on` of
   `.scratch/quint-model/QM11-replay-lapses-and-time.md` and to QM11's "Blocked by" cell
   of the same index. If the base does not hold those files, name both ids in the
   hand-back as owed to the series.

   **Adversarial review** (`CONVENTIONS.md` §14), over the recorded ruling and the new
   ticket files. Ask: whether each ticket can be run by an agent with no context;
   whether any restates a ruling differently from the maintainer's quoted answer;
   whether the specification moves first; whether a fact is cited by a line number
   that will move; whether the hold survives; and whether two tickets own the same
   lines.
8. **Merge and gate.** Use the `project-check` skill: `just check`, with `fix-quality`
   for any failing recipe. Run `git fetch origin` (network, authorised by this step)
   and merge `origin/main`. Rerun the Verification block at the merge commit and
   requote it. Set `status: done` here and T42's Status cell in `tickets/README.md`,
   and commit with the hand-back notes, each quoted output headed by the commit it ran
   at.

   **Authorisation required:** pushing the branch and opening the pull request are
   each asked for separately.

## Acceptance criteria

- The baseline `just check` line is quoted, and step 1's record says which sentences
  of "What exists today" held.
- The hand-back holds a table of every refusal path in the Rust and in the double,
  each marked as reading the clock or not, with the file and item that shows it.
- Every cell of the source comparison rests on a quoted source with its URL, version
  and date read, or says the source is silent. No cell is filled from memory.
- Step 3's table has a row for every rule and invariant of the module that reads `now`
  or compares timestamps, and each case the step lists.
- Both variants of the draft exist, each with `just check-specs` and
  `just analyse-specs` output quoted, or labelled unchecked with the first failure.
- The decision record is registered, passes `just check-docs`, and holds the rulings,
  the comparison, the table, both drafts, the open points and the lapse intent's four
  points.
- The maintainer's answers at step 6 are quoted in the hand-back with their date, and
  nothing before them chose an option.
- The decision record's Decision section states what was ruled, and the follow-up
  tickets exist, split as the maintainer ruled, each with its row in
  `tickets/README.md`; in each, the specification moves before the code.
- `git diff --name-only origin/main...HEAD` lists only paths under `docs/decisions/`,
  `docs/manifest.yml`, `docs/README.md` and `tickets/`.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed
  back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
line that must print nothing follows its positive control.

```sh
set -o pipefail
# the evidence Context cites is where it says (each must match, exit 0)
rg -n 'self\.latest = self\.latest\.max\(self\.clock\.now\(\)\)' crates/libpachinko/src/queue.rs; echo "exit $?"
rg -n "The queue's clock never runs back" crates/libpachinko/tests/queue/settle.rs; echo "exit $?"
rg -n 'SystemTime::now\(\)' crates/pachinko/src/clock.rs; echo "exit $?"
rg -n '^rule LeaseLapses|^-- Lease expiry -|@guarantee ExpiryRecoversWithinTtl' docs/specs/pachinko.allium; echo "exit $? (must print 3 lines)"
rg -n 'closed with branch A' docs/decisions/0019-service-runtime-tokio-and-http.md; echo "exit $?"
# the record is registered
rg -c 'clock-model' docs/manifest.yml docs/decisions/README.md docs/README.md; echo "exit $? (must print three count lines, one per file)"
just check-docs; echo "exit $?"
# scratch work is ignored
git check-ignore -v ai_tmp/t42; echo "exit $? (must be 0)"
# positive control: the branch changed its own files
git diff --name-only origin/main...HEAD; echo "exit $? (docs/decisions, docs/manifest.yml, docs/README.md and tickets/ only)"
# then nothing that carries behaviour (must print nothing)
git diff --stat origin/main...HEAD -- docs/specs crates double Cargo.toml Cargo.lock Justfile; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $?"
```

## Open points

- Open points 1 to 7 of Context, the lapse intent's four points and the reading of
  "wall clock with refusal" are step 6's to settle.
- Whether timestamps must be calendar time is a proposed requirement, not a fact.
- How each monotonic clock behaves under suspend and under a clock step is unverified
  until step 2 runs.
- Whether every refusal path in the Rust avoids reading the clock is unverified until
  step 1 runs; only the mark conflict is pinned by a test (S085), and a refused
  equal-rank publish appears to read it.
- The order of work within a tick is T41's and the maintainer's.
- The follow-up tickets' ids and the decision record's number are the next free ones
  when their steps run.
- Whether the follow-up tickets can start from `main` depends on where `double/` is
  when they are written.
- From review T42-1: the fixes for round 2's four high-severity findings (R2-01 to
  R2-04) had no third review, because `CONVENTIONS.md` §14 allows two rounds.
- From review T42-1: the record puts three questions to the maintainer that step 6's list
  does not name, each raised by a finding: which outcomes move the latest time
  (sub-point 1c), whether the draft's two own statements stand (one `now` for each
  outcome; no action inside a tick), and the tie among equal stamps in the capacity
  order. Step 6 asks them beside the points they belong to.
- From review T42-2: the fixes for round 2's eleven findings (none high) had no third
  review, for the same reason.
- From review T42-2: the shape of the three time triggers, `<= max(now, queue.latest)`, is
  this agent's choice by the maintainer's test, and the maintainer can overrule it when
  the work is reviewed.
- The Verification block's `git diff --name-only origin/main...HEAD` compares commits, so
  it sees nothing until the work is committed, and its base is `origin/quint-spec` here.
  With the Quint series' two blockers edited at step 7, the acceptance bullet that limits
  the changed paths to `docs/` and `tickets/` cannot hold as written; Files touched lists
  `.scratch/quint-model/` and is the list followed.

## Hand-back notes

### Baseline

The maintainer set this ticket's base on 2026-12-07: the worktree was created from
`origin/quint-spec` at `e3744d1`, which holds T41, `double/` and `quint/pachinko.qnt`, and
"where the ticket or CONVENTIONS.md says `main`, read `quint-spec`". The same instruction
replaced the reviewer `CONVENTIONS.md` §14 prints with Codex Sol (`gpt-6.2-sol`, high
effort), and gave this ticket decision number 0026 and follow-up ids T55 to T59, because
tickets running beside it took 0024, 0025 and T50 to T54.

`just initialize` (network, authorised by step 0) failed once at `check-toolchain` with
`cargo resolves to ~/.pixi/bin/cargo, not rustup's proxy` (the home directory shortened
here), and exited 0 when
rerun with `$HOME/.cargo/bin` first on `PATH`. Every `just` command below ran with that
prefix.

`e3744d1`, the untouched worktree:

```text
$ just check
...
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
exit 0
$ git status --short
exit 0
```

The session's wrapper asked for test-first work and a typecheck after each step. This
ticket changes no code, so neither had anything to act on.

### The re-read and the refusal paths (step 1)

Read at `e3744d1`. Line numbers are as read there and will move; each row also names its
item.

**"What exists today".** Thirty-five statements of the section were checked against the
tree. Thirty-one hold as written. Four no longer match, and three hold with a precision:

| Statement | What the tree says |
| --- | --- |
| The double "lives on the branch `build-python-double` and was not on `main`" | `double/` is in this worktree: its base, `origin/quint-spec` at `e3744d1`, holds it. `main` at `611a86e` does not. The follow-up tickets' base branch is asked at step 6 |
| T40 "may reshape the `Queue` entity", so "T40's outcome may move the field" | Settled: it does not. T40 is done, decision 0023 keeps the order on `Pocket` (`position: Integer when status = queued \| leased`), and `entity Queue` is unchanged. `tickets/T49-pocket-position-when-active.md`, which this ticket does not name, lands it |
| T41: "if none is ruled, the order stays an open point" | Known now: on 2026-12-05 the maintainer deferred all four order questions of `docs/explanation/tick-order.md` to this ticket. Step 6 asks them |
| T39 and T47 as "The other tickets" describes them | T39 is `deferred` and depends on T35, T40 and T49. T47 depends on T40, T43 and T49 and still adds the start rule that creates the `Queue` |
| Precision: the `Queue` doc comment "never goes back, even when the clock does" | The words are on the field `latest` (`crates/libpachinko/src/queue.rs`), not on `fn now` |
| Precision: `tick_counting` "returns a `TickReport` of the lapsed leases and two counts" | It returns the report and two cost counts as a tuple (`crates/libpachinko/src/queue/expiry.rs`) |
| Precision: the ticker "sends one `Tick` every `--sweep-ms`" | It sleeps one sweep, sends one tick, waits for the owner's answer and sleeps again, so two ticks are a sweep plus the tick's service apart (`crates/pachinko/src/actor.rs`, `ticker`) |

T41's page and its hand-back were read. The maintainer ruled nothing on the order; all
four questions came here.

**The Rust: every path that returns a refusal.** One row for each action, error variant
and return site of `Queue` (`crates/libpachinko/src/`; tests under
`crates/libpachinko/tests/queue/`). `Queue::now` is called at seven sites: `publish.rs`
`publish`; `pull.rs` `pull_within_lease` and `claim_front_pocket`; `renew.rs` `release`
and `extend_lease`; `settle.rs` `mark_held`; `expiry.rs` `tick_counting`.

| # | Action | Refusal | File, item | `now()` ran before it? | Evidence (line order) | Test: state unchanged | Test: the hold did not move |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `publisher_joins` | `JoinError::PublisherExists` | `queue.rs`, `publisher_joins` | no | returns at 191-193; the function never calls `now()` (190-196) | `identity.rs`, `a_publisher_joins_once` (S009) | none |
| 2 | `consumer_joins` | `JoinError::ConsumerExists` | `queue.rs`, `consumer_joins` | no | 218-220; never calls `now()` (217-223) | `identity.rs`, `a_consumer_joins_once` (S010) | none |
| 3 | `publish` | `PublishError::UnknownPublisher` | `queue/publish.rs`, `publish` | no | guard and return 67-69; `self.now()` is 70 | `identity.rs`, `a_publish_by_a_publisher_that_never_joined_is_refused_and_changes_nothing` | none |
| 4 | `publish` | `PublishError::EqualRank` | `queue/pockets.rs`, `raise`, through `Pockets::publish` and `publish` | **yes** | `let now = self.now();` `publish.rs` 70; `self.pockets.publish(publication, stamp)?` 75; `raise(...)?` `pockets.rs` 109; `return Err(PublishError::EqualRank { .. })` `pockets.rs` 308-313 | `publish.rs`: `an_equal_rank_publish_is_rejected` (S017), `equal_then_lower` (S082), S083; `expiry.rs`: S025, and the `EqualRank` at 801 (S075); `settle.rs` 281 (S046) | none. The walk models it as a clock read (note B-n1) |
| 5 | `pull` | `PullError::UnknownConsumer` | `queue.rs`, `active_lease` | no | `pull.rs` 63 `self.active_lease(consumer_id)?`; `active_lease` 266-271 takes `&self`; the two `now()` sites are 73 and 108 | `identity.rs`, `a_pull_or_lease_read_by_a_consumer_that_never_joined_is_refused_and_changes_nothing` | none |
| 6 | `pull` (claim) | `PullError::LeaseId(LeaseIdError::Exhausted)` | `queue/pull.rs`, `claim_front_pocket` | no | `self.lease_ids.next()?` 99; `self.now()` 108 | `pull.rs`, `an_exhausted_source_refuses_only_a_claim_and_the_refusal_changes_nothing` | none |
| 7 | `pull` (claim) | `PullError::LeaseId(LeaseIdError::StillActive)` | `queue/pull.rs`, `claim_front_pocket` | no | 100-102; `self.now()` 108 | `pull.rs`, `a_claim_refused_for_a_still_active_id_changes_nothing`; unit tests in `src/queue/pull.rs` 168 and 227 | none |
| 8 | `lease_view` | `PullError::UnknownConsumer` | `queue.rs`, `active_lease` | no | `lease_view` takes `&self` (253) and `now` takes `&mut self` (276), so it cannot call it | `identity.rs`, same test as row 5 | none |
| 9 | `renew` | `LeaseActionError::UnknownConsumer` | `queue/renew.rs`, `authorise` | no | `renew` 60 `self.authorise(consumer_id, lease)?`; `authorise` 162-171 takes `&self`, return at 167-169; `now()` is in `extend_lease` 176, called at 61 | `lease.rs`, `an_unknown_consumer_is_refused_before_any_lease_guard` | none |
| 10 | `renew` | `LeaseActionError::LeaseNotActive` | `queue/leases.rs`, `Leases::check` | no | `check` 76-79, from `authorise` 170 | `lease.rs` S052, S068; `expiry.rs` S069 and `tick_then_refused` (612); unit test `src/queue/renew.rs` 225-226 (the expiry index is unchanged) | none |
| 11 | `renew` | `LeaseActionError::LeaseNotYours` | `queue/leases.rs`, `Leases::check` | no | `check` 80-82 | `lease.rs`, `a_consumer_cannot_act_on_another_consumers_lease` (S070) | none |
| 12 | `release` | `UnknownConsumer` | `queue/renew.rs`, `authorise` | no | `release` 104 `self.authorise(..)?`; `let now = self.now();` 105 | `lease.rs` 339 | none |
| 13 | `release` | `LeaseNotActive` (the guard) | `queue/leases.rs`, `Leases::check` | no | as row 10, before 105 | `lease.rs` S057, S068, S070; `expiry.rs` S069 | none |
| 14 | `release` | `LeaseNotYours` | `queue/leases.rs`, `Leases::check` | no | as row 11, before 105 | `lease.rs` S070 | none |
| 15 | `release` | `LeaseNotActive` (second site) | `queue/renew.rs`, `release` | **yes, by line order; unreachable (inferred)** | `let now = self.now();` 105; `self.leases.end(lease, ..).ok_or(LeaseActionError::LeaseNotActive(lease))?` 106-109. Inferred unreachable: `authorise` at 104 has just found the lease active through `Leases::check`, `release` holds `&mut self`, and nothing runs between 104 and 106 that could end it | none | none |
| 16 | `ack` | `UnknownConsumer` | `queue/renew.rs`, `authorise` | no | `settle.rs` `mark_held` 120 `self.authorise(..)?`; `let at = self.now();` 129 | `settle.rs` S042; `lease.rs` 339 | none |
| 17 | `ack` | `LeaseNotActive` | `Leases::check` | no | before `settle.rs` 129 | `settle.rs` S042; `lease.rs` S068, S070; `expiry.rs` S069 | none |
| 18 | `ack` | `LeaseNotYours` | `Leases::check` | no | before 129 | `settle.rs` S042; `lease.rs` S070 | none |
| 19 | `ack` | `RecordNotHeld` | `queue/settle.rs`, `mark_held` | no | 121-124; `now()` 129 | `settle.rs` S042; `expiry.rs` 491 | none |
| 20 | `ack` | `MarkConflict` | `queue/settle.rs`, `mark_held` | no | 126-128; `now()` 129 | `settle.rs` S085 | **S085**: clock at 500, refused, clock back to 100, a renew extends from 100 (435-440) |
| 21 | `nack` | `UnknownConsumer` | as row 16 | no | as row 16 | `settle.rs` S049; `lease.rs` 339 | none |
| 22 | `nack` | `LeaseNotActive` | as row 17 | no | as row 17 | `settle.rs` S049; `lease.rs` S068, S070 | none |
| 23 | `nack` | `LeaseNotYours` | as row 18 | no | as row 18 | `settle.rs` S049; `lease.rs` S070 | none |
| 24 | `nack` | `RecordNotHeld` | as row 19 | no | as row 19 | `settle.rs` S049 | none |
| 25 | `nack` | `MarkConflict` | as row 20 | no | as row 20 | `settle.rs` S085 | **S085** |

Twenty-five paths; `now()` runs first on two. Row 4 is reachable and is the finding below.
Row 15 is unreachable by reading: `authorise` has just found the lease active in the
same `&mut self` call. `Queue::new` returns a `ConfigError` before any queue exists and
is outside the count. The service adds no clock read before a library refusal
(`crates/pachinko/src/actor.rs`, `apply`); its batch publish calls `Queue::publish` once
for each row it processes (`publish_each`), so the rows of one batch can carry different
`now`s. An unknown publisher ends the batch at its first row, before any read. The last
column is S085's kind of test: it shows where the hold stands after the refusal. It would
also pass if the refusal read the clock and threw the reading away, so that no clock was
read rests on the line order in the sixth column.

**The double: every path that raises a refusal.** One row for each `Queue` method,
`Refusal` subclass and raise site (`double/pachinko_double/`; tests under
`double/tests/`). The clock is read through `_Now` (`queue.py`), at most once for each
outcome and only when a guard, a refusal function or an effect evaluates `view.now`; no
guard of an action's table and no refusal function does.

| # | Method | Refusal | File, item | Clock read before it? | Evidence | Test: state unchanged | Test: `clock.reads` unchanged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `Config(...)` | `ConfigRefused` | `config.py` 34 | no: no queue or clock exists yet | raised when the config is made | `test_config.py` 26-27, 58 | not applicable |
| 2 | `publisher_joins` | `PublisherAlreadyJoined` | `identity.py`, `PUBLISHER_JOINS` 59-66 | no | guard 36-38 and the refusal lambda 64 read `view.state` and the trigger only | `test_identity.py`, `test_a_publisher_joins_once` (S009) | none |
| 3 | `consumer_joins` | `ConsumerAlreadyJoined` | `identity.py`, `CONSUMER_JOINS` 68-75 | no | guard 49-51, lambda 73 | `test_identity.py`, `test_a_consumer_joins_once` (S010) | none |
| 4 | `publish` | `UnknownPublisher` | `queue.py`, `publish` 250-251 | no | raised before `_apply`, so no `_Now` is made | `test_publish.py` 49-56 | **yes**, 56 |
| 5 | `publish` | `EqualRankRefused` | `publish.py`, `PUBLISH` 285-298 | no | the five guards (66-68, 95-102, 127-142, 173-189, 210-219) read `view.state` and the trigger; the refusal lambda (296) reads the trigger only | `test_publish.py`, `test_an_equal_rank_publish_is_rejected` (S017, 133-141); `test_deferral.py` 173, 183, 216; `test_expiry.py` 560, 631 | **none: code reading only** |
| 6 | `pull` | `UnknownConsumer` | `queue.py`, `_require_consumer` 339-343, from 259 | no | before `_apply` | `test_pull.py` 79-86 | **yes**, 86 |
| 7 | `pull` | `PullRefused` | `pull.py`, `PULL` 233-244 | no; unreachable through `Queue` (N14, `refusals.py` 51-57) | the three guards (120-123, 149-156, 221-225) read `view.state` only | `test_pull.py` 418-433, a hand-built dispatch over `View(state, T0)` | not applicable: no clock in that test |
| 8 | `ack` | `UnknownConsumer` | `queue.py` 266 | no | before `_apply` | `test_ack_nack.py` 92 (S042) | none |
| 9 | `ack` | `LeaseFenced` | `settle.py`, `_mark_refusal` 118-120 | no | `_acting_lease` 70-77 reads `view.state` | `test_ack_nack.py` 96 (S042), with "no refusal moved the expiry" at 103 | none |
| 10 | `ack` | `RecordNotHeld` | `settle.py`, `_mark_refusal` 121-123 | no | `_held_record` 80-98 | `test_ack_nack.py` 101; `test_expiry.py` 468 | none |
| 11 | `ack` | `MarkConflict` | `settle.py`, `_mark_refusal` 124-128 | no | reads the record's mark | `test_ack_nack.py` S085, 228-248 | **yes**, 236, and the renew from 100 at 246-248 |
| 12 | `nack` | `UnknownConsumer` | `queue.py` 271 | no | as row 8 | `test_ack_nack.py` 119 (S049) | none |
| 13 | `nack` | `LeaseFenced` | as row 9 | no | as row 9 | `test_ack_nack.py` 123 | none |
| 14 | `nack` | `RecordNotHeld` | as row 10 | no | as row 10 | `test_ack_nack.py` 127 | none |
| 15 | `nack` | `MarkConflict` | as row 11 | no | as row 11 | `test_ack_nack.py` S085 | **yes**, 236 |
| 16 | `renew` | `UnknownConsumer` | `queue.py` 278 | no | before `_apply` | `test_settle.py` 62-69 | **yes**, 69 |
| 17 | `renew` | `LeaseFenced` | `settle.py`, `RENEW` 301-308 | no | `_renew_guard` 275-279 and the lambda 306 | `test_settle.py` 102-112, 241, 244 (S052), 265 (S068), 285 and 290 (S070) | none |
| 18 | `release` | `UnknownConsumer` | `queue.py` 286 | no | before `_apply` | `test_settle.py` 209-213 | **yes**, 213 |
| 19 | `release` | `LeaseFenced` | `settle.py`, `_release_refusal` 224-225 | no | `_releasing` 206-214 reads `view.state` | `test_settle.py` 186 | none |
| 20 | `release` | `ReleaseRefused` | `settle.py`, `_release_refusal` 226 | no; unreachable through `Queue` (N26, `refusals.py` 120-127) | as row 19 | `test_lease_end.py` 250-259, hand-built | not applicable |
| 21 | `lease_view` | `UnknownConsumer` | `queue.py` 336 | no | a read: no apply step and no clock (330-337; `consuming.py` 14-16) | `test_ack_nack.py` 289-294 | **yes**, 294 |

Twenty paths on `Queue`'s methods, none of which reads the clock. Seven have a test of
the read count; the others rest on reading the code. The double holds no latest time,
`FakeClock.set` accepts an earlier time, `Queue.tick()` reads the clock once even when
nothing is due, and each lapse and each decay is its own outcome, checked and committed
as it goes.

**The probe.** A temporary test, `probe_t42_a_publish_refused_for_an_equal_rank_reads_no_clock`,
was appended to `crates/libpachinko/tests/queue/settle.rs`, run and removed. It uses
S085's method: a lease is granted with the clock at 100, one step is taken at 500, the
clock is set back to 100, and a renew shows where the queue's time stands. `e3744d1` with
the probe as the only change to `crates/`:

```text
$ just test
        FAIL [   0.013s] (148/274) libpachinko::queue settle::probe_t42_a_publish_refused_for_an_equal_rank_reads_no_clock
    T42 PROBE, clock 100, step at 500, clock back to 100, renew:
      control, nothing at 500: read NO clock (renew extended from 100)
      control, publish by an unknown publisher at 500: read NO clock (renew extended from 100)
      control, accepted publish (NewKey) at 500: READ the clock and advanced `latest` (renew extended from 500)
      SUBJECT, publish refused for an equal rank at 500: READ the clock and advanced `latest` (renew extended from 500)
     Summary [   0.188s] 165/274 tests run: 164 passed, 1 failed, 0 skipped
exit 100
```

The test's name states ruling 1's expectation, so its failure is the finding. The probe
observes where the hold stands, not whether the clock was read: "read NO clock" in its
output means that the renew extended from 100. The file was then restored byte for byte
(`cmp` against the saved copy) and `git status --short` showed only this ticket.

**Findings for the maintainer** (step 6 asks each):

1. A publish refused for an equal rank reads the clock and moves the Rust's `latest`,
   against ruling 1 (row 4, and the probe). It also holds for a refused row of a batch
   publish. The walk model records it on purpose:
   `crates/libpachinko/tests/queue/walk.rs` counts any publish by a joined publisher as
   a clock read, so a fix changes the walk too.
2. `release` has a second `LeaseNotActive` return after its `now()` (row 15),
   unreachable.
3. The two implementations disagree on which accepted outcomes read the clock. A publish
   answered `Created`, `NewKey` or deferred reads it in the Rust and not in the double.
   A tick with nothing due reads it in both, and only the Rust keeps what it read.
4. In the Rust only the mark conflict (S085) has a test that a refusal does not move the
   hold. That test would also pass if a refusal read the clock and discarded the reading;
   the double's S085 counts the clock's reads instead. The testing snapshot holds no
   `latest`, so every snapshot-equality test is blind to the hold.

### The clocks, verified (step 2)

Read on 2026-12-07, network authorised by step 2, read-only. Every page was fetched at
its versioned address with HTTP 200 and no fallback:
`https://doc.rust-lang.org/1.99.1/std/time/struct.Instant.html`,
`https://doc.rust-lang.org/1.99.1/std/time/struct.SystemTime.html`,
`https://docs.python.org/3.14/library/time.html` (the page documents 3.14.10, the
release `pixi.lock` resolves) and `https://peps.python.org/pep-0418/`. tokio 1.54.1 was
read from the registry copy of its source. The quotes, the comparison filled from them
and the two worked examples are in `docs/decisions/0026-clock-model.md`, "The clock
sources compared". `time.get_clock_info()` was read as the step asks: the page defines
its fields and prints no value of them (Q10 there), and none was read from a running
interpreter.

The quotes were checked by a script over the record itself, after the fixes of both
rounds of review T42-1 (`ai_tmp/review/T42-1/check_record_quotes.py`). `e3744d1` with this ticket's
uncommitted changes:

```text
$ python3 -I ai_tmp/review/T42-1/check_record_quotes.py docs/decisions/0026-clock-model.md
...
27 quote ids, 27 blocks, 156 quoted lines checked; fragments: 12 checked against a quote, 9 against a file, 2 the record's own terms; 0 failures
exit 0
```

What that checks, and no more: each line of each quote is one whole line of the saved
text of its page, or of the source file; the lines of a quote stand in the source's
order; they are adjacent in the source wherever no `[...]` line stands between them; and
each short fragment quoted in the section's prose is in the quote or the file it names.
Q42's page was saved as one running line, so Q42 is checked as a run of that line. The
script does not compare the saved text with the live pages. Run on the record as it stood
before the review, the same script fails at Q15, Q20, Q30, Q31 and Q41, where lines that
are not adjacent in the source had been joined with no mark, and at one fragment of
decision 0019 quoted with a changed capital (exit 1). The whole output is in
`ai_tmp/review/T42-1/quote-check.txt`.

What the step established:

- **Suspend.** The `Instant` page says "it is also not specified whether system suspends
  count as elapsed time or not. The behavior varies across platforms and Rust versions."
  By its system-call table and the Python and PEP 418 entries for those clocks, the
  monotonic clock does not count suspended time on Linux or, for Rust, on macOS. For
  Python on macOS the listed sources conflict, and for Windows PEP 418 prints a question
  mark.
- **A step of the system clock.** Python says directly that `time.monotonic()` "is not
  affected by system clock updates". The `Instant` page is silent on steps; it is
  unaffected only by a chain through its system-call table. For a forward step on Linux
  that chain ends at a source outside the ticket's list. For Windows, PEP 418 says the
  counter Rust reads "cannot be adjusted"; no source read establishes what a
  discontinuous step does there.
- **The ticket's claim about anchored stamps is corrected.** They do not drift when the
  system clock is corrected after start. They carry the wall clock's error at the anchor
  reading, the same before and after the correction. Stamps that move further from true
  time need a suspend the monotonic clock does not count, or a monotonic clock that runs
  at another rate than true time.
- **Not in the ticket's table.** A forward step of the wall clock cuts leases short under
  both wall-clock options. And the ticker sleeps on tokio's clock, which is
  `std::time::Instant` in the service's build, where tokio's `test-util` feature is off.
  No option changes the clock the ticker sleeps on, so today a tick's cadence and its
  `now` come from two clocks. An option can still change when ticks come: the ticker
  sleeps again only after a tick is answered.

Two sources outside the ticket's list were read to close two gaps, and are labelled so in
the record: the macOS manual page `clock_gettime(3)` and Linux man-pages 6.19
`clock_gettime(2)`. Not verified from any source read: the paths current Rust and Python
take on Windows across a suspend (PEP 418 gives a result only for
`GetSystemTimeAsFileTime`); that
Linux falls under the Rust table's UNIX row; a container freeze or a virtual machine
pause as distinct from a host suspend; how promptly a parked tokio thread wakes after a
suspend.

### The equal-timestamp check (step 3)

The table is in `docs/decisions/0026-clock-model.md`, "The equal-timestamp check": one
row for each rule and invariant that reads `now` or compares two times, for
`NeverRefusedForCapacity`'s two orders, and for each case step 3 lists. The row list was
built from every line of the module outside comments that matches `now` or a field ending
`_at`. It found no rule that gives a wrong or undefined answer; five orders left open,
four of them T41's questions and the fifth the capacity tie among equal stamps, which
T41's page flags and does not ask; thirteen rows that rest on ruling 1, `now` never
decreasing; and no rule that needs a resolution.

### The draft and its checks (step 4)

The two variants and seven alternates are in `docs/decisions/0026-clock-model.md`, "The
draft", as fenced text. The patches themselves stayed under `ai_tmp/t42/`. Each was
applied to the worktree's `docs/specs/pachinko.allium` with `git apply`, checked, and
reversed with `git apply -R`, in turn; no scratch copy of the module was used. The run
quoted is the fourth run of the driver, and it covers all eight patches
(`ai_tmp/t42/check-drafts-4.log`; the third run covered two). The draft texts were
revised after each of the two rounds of review T42-1, and the driver was revised so that
each positive control is printed before the check it guards.

`e3744d1` with this ticket's uncommitted changes under `docs/` and `tickets/`, each line
`command: exit status`:

```text
form (a)                                   git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
form (b)                                   git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
form (a) without the requires              git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
form (a), LeaseLapsed carries at           git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
form (a), TickMovesTimeOn, no surface      git apply: 0  just check-specs: 1  just analyse-specs: 1  git apply -R: 0
form (a), TickMovesTimeOn and a surface    git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
form (b) and a Timekeeping surface         git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
form (b), the tick as rules                git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
```

A passing run printed `allium check: 1 specifications, no diagnostics and no findings.`
and `allium analyse: 1 specifications, no diagnostics and no findings.` The one failing
patch is quoted as a finding, not a draft: its first failure is
`docs/specs/pachinko.allium:1090:11: info: allium.rule.unreachableTrigger: Rule 'TickMovesTimeOn' listens for trigger 'Tick' but no local surface provides or rule emits it.`

The positive controls come first in that run. Before any patch, the unfiltered status
lists this ticket's own files and nothing under `docs/specs`:

```text
positive control, before any patch: git status --short (must list this ticket's files, nothing under docs/specs)
 M docs/README.md
 M docs/decisions/README.md
 M docs/manifest.yml
 M tickets/T42-clock-model.md
?? docs/decisions/0026-clock-model.md
exit 0
```

Then, for each of the eight patches, the filtered status lists the module after the
`git apply` and prints nothing after the `git apply -R`. The first patch's lines, which
the other seven repeat:

```text
===== form-a
git apply exit 0
positive control: git status --short docs/specs (must list the module)
 M docs/specs/pachinko.allium
exit 0
...
git apply -R exit 0
git status --short docs/specs (must print nothing):
exit 0
```

The ticket's Verification block is not evidence of scope at this checkpoint. Its
`git diff ... origin/main...HEAD` lines compare commits, so they see nothing while the
work is uncommitted; an uncommitted edit under `crates/` would pass them. Step 8 re-runs
the block at the merge commit, beside `git status --short`, which does see the worktree.

A ninth patch was drafted and checked after the record was committed: "form (a), held",
in which the rules hold a reading behind the latest time (`ai_tmp/t42/alt-a-held.patch`).
It came out of an outside adviser's read of the Quint series, which the maintainer asked
for at the step 6 stop (`ai_tmp/review/T42-neon/advice.md`; what was checked of it is in
`ai_tmp/review/T42-neon/verified.md`). It is a fifth run of the driver, of that one patch
(`ai_tmp/t42/check-drafts-5.log`).

`1b7c51a` with this ticket and the record changed and uncommitted (the run quoted is the
last, made after one comment of the draft was corrected):

```text
form (a), held                             git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
```

The controls of that run. The unfiltered status before the patch lists this ticket's two
changed files and nothing under `docs/specs`; the filtered status lists the module after
the `git apply` and prints nothing after the reversal:

```text
positive control, before any patch: git status --short (must list this ticket's files, nothing under docs/specs)
 M docs/decisions/0026-clock-model.md
 M tickets/T42-clock-model.md
exit 0
===== alt-a-held
git apply exit 0
positive control: git status --short docs/specs (must list the module)
 M docs/specs/pachinko.allium
exit 0
...
git apply -R exit 0
git status --short docs/specs (must print nothing):
exit 0
```

The record's quotations from the Quint series' tickets, decision 0022, T39, Tick order
and the Rust were checked by a third script over the record,
`ai_tmp/review/T42-1/check_record_series_quotes.py`: each quoted phrase is in the file
the record names, read with line breaks as spaces and without code-span or bold marks.

One departure, recorded: the probe's `just test` ran while a `just verify-quint` of
another ticket was live in its own worktree on this machine. The maintainer had asked
that heavy runs not overlap that ticket's timings; the check for it and the run were
chained in one command, so the run was not held back. The run took under a minute.

### The decision record and review T42-1 (step 5)

`docs/decisions/0026-clock-model.md` was written in the shape of decision 0020, with its
Decision section marked proposed, and registered in `docs/manifest.yml`,
`docs/decisions/README.md` and `docs/README.md`. `e3744d1` with this ticket's uncommitted
changes, after the last fix of the review below:

```text
$ just check-docs
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 53 pages and 54 canonical topics.
exit 0
```

The decisions index said "The next decision is 0024." Numbers 0024, 0025 and 0027 were
allotted by the maintainer to tickets open beside this one, so the index now says so and
names 0028 as the next. Nothing else in the tree names 0027.

**Review T42-1.** Harness and model: the Codex CLI 0.174.0 with `-m gpt-6.2-sol`,
`model_reasoning_effort` high and a read-only sandbox, in place of the model
`CONVENTIONS.md` §14 prints, as the maintainer instructed on 2026-12-07. Two lenses ran
in parallel over the record, the two patches, the alternates and the hand-back tables.
A separate subagent, neither a reviewer nor the author, checked each finding against the
tree and applied the fixes to the record and the hand-back; the author revised the draft
texts. Three high-severity findings were valid, so a second round ran over the fix diff,
as one run covering both lenses. The raw files stayed in `ai_tmp/review/T42-1/`.

Round 1: 32 findings (conformance C-01 to C-16, breakage B-01 to B-16); 29 valid, 3
partly valid, none invalid.

| Id | Severity | Verdict | The finding, and what was done |
| --- | --- | --- | --- |
| C-01 | medium | valid | No `time.get_clock_info()` quote, no locator for the macOS page or the tokio files, and the ticker's chain skipped a link. Quotes and locators added |
| C-02 | medium | valid | "Slewed with the wall clock" and a claim about container freezes went past their quotes. Reworded to what the quotes say; the claim removed |
| C-03 | medium | valid | The clock examples assumed a read they did not show and said "every lease". The read is stated; the wording narrowed |
| C-04 | high | valid | Consequences stated the source and the overtaking of decision 0019 as settled. Every consequence is now conditional on the ruling it follows from |
| C-05 | medium | valid | The lapse intent's first option overstated its likeness to today. Reworded, with the counter-example |
| C-06 | low | valid | The record left out that form (a) is the sketch the maintainer selected, and counted the capacity tie among T41's questions. Both corrected |
| C-07 | medium | partly valid | The record said rulings 1 and 3 settle that no action runs inside a tick, and that no rule's outcome changes for a caller. Isolation is now the draft's own, to confirm; the caller-visible cases are given. "A rejected action has no now" had already left the drafts |
| C-08 | medium | valid | Open point 4's replacement text was a placeholder and open point 5's other reading claimed a later `now`. Concrete sentences given; the reading rewritten |
| C-09 | medium | valid | The tick's drain lives in prose over three independent temporal rules, and one alternate contradicted itself. The record says what the checked text does not bind; the alternate was fixed |
| C-10 | medium | valid | One call with no error return is not all-or-nothing. Stated under open point 2 |
| C-11 | medium | valid | The equal-timestamp table grouped rules and three verdicts were too broad. One row for each rule and invariant; the verdicts corrected |
| C-12 | medium | valid | The hold was not stated for anchored monotonic or for the double under form (b). Stated |
| C-13 | medium | valid | The guard of form (a) can fail when a rule is handed a raw reading, and the alternate without it still said "requires". Costs added; the alternate fixed |
| C-14 | low | valid | The decisions index contradicted itself on the next number. Fixed |
| C-15 | low | valid | S085 shows the hold did not move, not that no clock was read; a batch reads once for each row it processes. Reworded here and in the record |
| C-16 | medium | partly valid | No `just check-docs` result after the registrations, and no positive control before the filtered status. The result is quoted above; the driver now prints the controls first. Step 5's notes were not yet due when the review ran |
| B-01 | medium | valid | Five quotes joined lines that are not adjacent in their source, and the quote check read the working notes, not the record. `[...]` marks the gaps; a script now checks the record itself |
| B-02 | medium | valid | As C-02; and the ticker's timing is not the same under every source. Reworded |
| B-03 | medium | valid | As C-03; and the hold and refusal do not always agree. The comparison says so |
| B-04 | medium | valid | As C-04; and T43 leaves the UUIDv7 timestamp's source open. Consequences reworded |
| B-05 | medium | valid | A guard can fail at the same `now`, and "one `now` for each outcome" sat beside "Decided by the maintainer". The reading rewritten; the sentence moved in every draft |
| B-06 | medium | valid | Three lapse-intent examples depended on open choices or lacked times. Conditions and times added |
| B-07 | medium | valid | The base answers change the Rust's stamps after a backward step. Two examples given under Consequences |
| B-08 | high | valid | Nothing in the rules makes the three temporal rules one drained tick. The record says so at the top of The draft and under open point 4; a new alternate, "the tick as rules", was drafted and checked |
| B-09 | medium | valid | Draining does not need full isolation, and the Rust has no rollback. Stated under open point 2 |
| B-10 | medium | valid | As C-11; "the last of them" means the last accepted grant or extension. Corrected |
| B-11 | medium | valid | As C-12. Stated |
| B-12 | high | valid | `requires: now >= queue.latest` on a temporal rule silently holds back a due lapse or decay when fed a raw reading. Stated as a cost of form (a); the draft says what `now` is |
| B-13 | medium | valid | `latest` had no first value and "every outcome" was too wide. The Queue comment and open point 1 say so |
| B-14 | low | valid | As C-15; a join and a pull that finds no pocket read no clock. Reworded |
| B-15 | medium | partly valid | "A scratch copy" was wrong: the patches were applied to the worktree's file. Fixed. The Verification block's `git diff origin/main...HEAD` is blind to uncommitted work; that block is the ticket's, and step 8 runs it at a commit |
| B-16 | low | valid | As C-14; the index described 0026 as decided. It says proposed |

Round 2: 13 findings over the fix diff; all valid.

| Id | Severity | Verdict | The finding, and what was done |
| --- | --- | --- | --- |
| R2-01 | high | valid | In "the tick as rules", nothing orders the decays after every lapse's chain. The record says what that alternate binds and does not |
| R2-02 | high | valid | One trigger chain is not all-or-nothing. The claim was withdrawn |
| R2-03 | high | valid | "The hold under every source" settled the refusal option before it was asked. Open point 7 asks it; the example is given |
| R2-04 | high | valid | The "guards" reading did not say where noticing, applying and the tick's end sit, against ruling 3. Two placements are given, each with what it costs |
| R2-05 | medium | valid | A temporal firing rejected by form (a)'s guard has no stated retry. Added to its costs |
| R2-06 | medium | valid | The one-`now` sentence still followed the attribution, and two replacement texts contradicted each other. The sentence is its own paragraph in every draft; the replacement fixed |
| R2-07 | medium | valid | The clock examples took a lease's due time for its lapse time, and their first read was an idle tick. The assumption is stated; the read is an action that stamps |
| R2-08 | medium | valid | The lapse intent's fourth point dropped the hard-bound branch. Added |
| R2-09 | medium | valid | "Several outcomes" leaves a valid state only if each lapse is applied whole; in the Rust a panic inside one lapse can leave a leased pocket with no active lease. Stated |
| R2-10 | medium | valid | "Windows: silent" was wider than the sources. Narrowed to what is not established |
| R2-11 | medium | valid | The step 4 notes quoted a stale run and the controls came after the filtered output. One fourth run is quoted, with the controls first |
| R2-12 | low | valid | A saved check transcript was stale. Re-run and saved |
| R2-13 | low | valid | Two examples lacked their starting hold. Added |

Applied: every fix above, in `docs/decisions/0026-clock-model.md`,
`docs/decisions/README.md` and these notes. Handed back: nothing outside Files touched
was needed. Left open, since §14 allows two rounds: the fixes of round 2 were not
reviewed again. See Open points.

After the fixes, at `e3744d1` with this ticket's uncommitted changes: the eight patches
were run through the driver a fourth time (the table under step 4), a script compared
every quoted line of the record with the saved page it names (27 quote ids, 156 lines, 0
failures) and every fenced draft text with its file (0 failures), and `just check-docs`
passed as quoted above.

### The maintainer's ruling (step 6)

**2026-12-07, the first asking.** The record was committed as `1b7c51a` and the points
were put as question dialogs, in the ticket's order, six dialogs of at most four
questions, beside a page that listed every question and option. To each of the first
four questions (open point 1, the sub-point on which outcomes move the latest time, open
point 3 and open point 2) the maintainer answered, quoted in full:

> /show-me using diagrams and visuals that will effectively impart understanding and
> drive towards alignment. Also request advice from Neon (`agy`), ensure that we are
> aligned with encoded intent from the Quint specs, decisions, and other sources.

That names two things outside step 6's list, so nothing was ruled and the asking stopped
there. What followed:

- **The page.** `/show-me` is a skill only the maintainer can invoke; the harness refused
  it to the agent. A page with a diagram for each open point was built by ordinary means
  under `ai_tmp/t42/step6/`, and the maintainer was told they can run `/show-me`
  themselves.
- **Neon's advice.** The Antigravity CLI, `agy --model gemini-4-neon-high --mode plan`,
  headless, file reads only, was given the record, the 24 questions and the sources the
  maintainer named, and asked which option of each question is aligned with intent
  already encoded and which contradicts it. Its advice stayed in
  `ai_tmp/review/T42-neon/`. A separate subagent checked each claim it made about the
  record against the file it cites: all ten held, two more narrowly than stated, and one
  quotation was attributed to the wrong ticket.
- **What the advice changed.** The record had not read the Quint series' clock ticket,
  `.scratch/quint-model/QM09-clock-timestamps-decay.md`, whose section "How the clock
  moves" already frames open point 1 by what the rules do with a reading behind the
  latest time, nor `.scratch/quint-model/QM11-replay-lapses-and-time.md`, which says
  which clock steps it can then replay. Open point 1 is now written around that question,
  with a fourth form drafted and checked, "form (a), held", in which the rules themselves
  hold such a reading. The costs the series' tickets imply for other options (the report
  that carries entries, a rule for an idle tick, the tie-break by lease id, the first
  value of the latest time) were added to those options. No option was removed and none
  is recommended in the record; Neon's own choices are shown to the maintainer as Neon's,
  apart from the options.

**2026-12-07, the second asking.** With the page of diagrams open and Neon's reading
shown under each question as advice, the first two dialogs were put again. The
maintainer's answers, each quoted as given:

| Question | Answer |
| --- | --- |
| Open point 1: what the rules do with a clock reading behind the latest time, and where "never decreases" lives | "Form (a), held" |
| Sub-point 1c: which accepted outcomes move the latest time | "Only rules that read now" |
| Open point 3: does a tick with nothing due move time on | "Yes" |
| Open point 2: is a tick one outcome, or several | "Several outcomes" |
| The draft's own two statements (an outcome has one time; no action is processed inside a tick) | "Both stand" |
| Open point 4: what a tick reports | Not answered: "I'm not sure.", with the same request for diagrams and Neon's advice as at the first asking |
| Open point 4: where the tick is stated | Not answered: the same request |
| Open point 5: the expiry rules' two guards (N37) | Not answered: "I'm not sure I follow.", with the same request |

"Form (a), held" is the fourth form, drafted after Neon's first read: `now` is the
clock's reading and may be behind an earlier one, and each rule that reads the clock
takes `max(now, queue.latest)`, stamps from it and sets `queue.latest` to it. It moves
the hold into the module, so the wording of rulings 1 and 4 ("`now` never decreases";
"the hold stays as a backstop") is restated by this answer: what never decreases is the
queue's time.

For the three unanswered questions a second, narrower read was asked of Neon, with the
five answers above as fixed, and a second page was built that walks through those three
alone, with the text each option would give. Three more drafts that follow the answers
so far were written and checked, one for each way to state the tick: in the Clock comment
only, on a Timekeeping surface with named guarantees and no rule for the tick, and on a
surface with a rule that moves the latest time on every tick. `8d132b7`, with this ticket
changed and uncommitted:

```text
the answers so far, tick in the Clock comment       git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
the answers so far, a surface with guarantees        git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
the answers so far, a surface and TickMovesTimeOn    git apply: 0  just check-specs: 0  just analyse-specs: 0  git apply -R: 0
```

Neon's second read (`agy`, `gemini-4-neon-high`, plan mode, file reads only) judged, as
advice: open point 4's report "Not stated"; the tick stated on a Timekeeping surface with
named guarantees and no rule for the tick, with the Clock comment alone as a runner-up
that also fits; and the two guards as labelled restatements with `LeaseLapsed` carrying
the time. It found nothing written against the latest time moving on a step where no
rule fires: the Quint series' README calls the clock "the one exception" from QM09 on.
What was checked of it before it was shown:

- Of its 58 quotes, 53 are in the repository's files word for word, 3 are close
  paraphrases of sentences that are there, and 2 are this agent's wording of the
  maintainer's answers, from the brief. The 16 quotes shown on the page are each in the
  file Neon attributes them to.
- Three of its verdicts were softened. It called "each expiry rule reads the clock
  itself", "guards" and "wait for T39's surface" inconsistent with the answers already
  given. The options the maintainer chose do not say enough for that: the first is
  coherent and is not the text that was drafted, the second fits only with a notice from
  outside the tick, which nothing has, and the third is the Clock comment for now. Its
  verdict on "the tick as rules" stands, because the record says the same.
- The counts shown are counts of the checked drafts, not Neon's: 32 rules and 12
  guarantees with the Clock comment only, 32 and 15 with the surface, 33 and 14 with the
  surface and the rule.

One point the page states that the first dialogs did not: with "Only rules that read
now" and "Yes" together, an idle tick is the one case where the latest time moves and no
rule fires, unless the tick has a rule of its own.

**2026-12-08, the third asking.** With the second page open (the three questions alone,
the text each option gives, and Neon's second reading under each as advice), the three
were put again, this time with this agent's own recommendation marked beside Neon's. The
maintainer's answers, each quoted as given:

| Question | Answer |
| --- | --- |
| Open point 5: the expiry rules' two repeated `requires` (N37) | "Restatements, time carried (Recommended)" |
| Open point 4: what a tick reports (N33) | "Leases and two counts", with the note: "We should go with option 2 or option 3. Given our performance" |
| Open point 4: where the tick is stated, and how the idle tick's move is written | "Surface plus a tick rule" |

The note on the report ends there as received. The selection is taken as the answer, and
the note's end is asked for with the next dialog.

"Surface plus a tick rule" is the third of the three checked drafts: `surface
Timekeeping` provides `Tick()`, and `rule TickMovesTimeOn` sets `queue.latest` on every
tick, so "Only rules that read now" has no exception. It is neither Neon's pick nor this
agent's. Its cost, as the dialog gave it: an idle tick fires a rule, so the Quint series'
shared rule 4, QM11's "`fired` is empty exactly when `TickReport::is_empty()`" and QM09's
`UnansweredStepChangesNothing` and `TickIsItsStages` are rewritten, the double's rule
table gains the rule, and the module has 33 rules.

**2026-12-08, the remaining dialogs.** Four more dialogs followed in one sitting, each
question with Neon's first reading and this agent's recommendation marked apart. The
maintainer's answers, each quoted as given:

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

What the answers settle beyond their own words:

- "No change" on the lapse intent leaves its three further points (where an overdue
  pocket stands, when expiries count, whether a dead consumer's records may stay held)
  unasked: they apply only if the behaviour changes. No lapse-intent ticket is written.
- The cut-off note on the report was asked for again with "Narrows to counts", and no
  more of it was given. "Leases and two counts" stands as selected.
- "Category, then expiry" is the Rust's order today: superseded records, then dead
  letters, each by expiry and then arrival. It is not what Neon or this agent
  recommended ("Left open"). With two counts reported, no caller sees this order.
- "Here, with this record" widens this ticket: `docs/decisions/0019-service-runtime-tokio-and-http.md`
  is not in Files touched, and the maintainer chose that over the ticket's proposal. The
  note is added at step 7 and says the code has not moved yet.
- "T55 rewrites them" puts the rewrite of the Quint series' README, QM09, QM11 and QM12
  in T55's Files touched. This ticket still changes only `depends_on` and the "Blocked
  by" cells there.
- One question was new at this Stop, the last in the table. It follows from two answers
  already given and names no design of its own, so step 7 went on.
- The question on tick order 1 was put with this sentence: "With your answer \"Leases and
  two counts\" the tick reports the lapsed leases, so this order is what a caller sees."
  The maintainer answered it as put. No answer says in its own words that the report
  lists the leases in lapse order.
- The option "Grant order (Recommended)" was shown with this description: "The lease
  granted first lapses first. The double already keeps it. The Rust needs a grant
  sequence that does not depend on the lease id." That description was written before
  decision 0025 was in this tree; its "9.2b. A count: ids only rise (Recommended)" came
  in with the merge of the base at step 7. The answer rules the order. How the Rust keeps
  it was not asked as a question of its own.

**2026-12-08, two questions from review T42-2.** The review of step 7 found a cost of
"Form (a), held" that the maintainer had not been shown, and a question no dialog had
asked. Both were put with a third page of diagrams and Neon's third reading as advice
(`agy`, `gemini-4-neon-high`; 46 of its quotes were found in the files it names and are
shown, 2 were not found and are left out). The maintainer's answers, each quoted as given:

| Question | Answer |
| --- | --- |
| How the three time triggers are written: against the held time, `<= max(now, queue.latest)`, as the ruled text has them, or bare, `<= now`, with the hold in the rule's body | "Which option would be considered most correct and would lead to an implementation that is the most correct?  Remember that you own the spec and the implementation." |
| Whether an implementation may read its clock on the way to a refusal, so long as it discards the reading and the latest time does not move | "State only (Recommended)" |

The first answer gives a test and leaves the choice to this agent. By that test the
ruled trigger stands, and this is the agent's reading of the answer, which the maintainer
can overrule when the work is reviewed:

- With the trigger against the held time, the rule is right in every case. With the bare
  trigger it is wrong whenever a deadline lies between the clock's reading and the latest
  time (the latest time is 100, a lease with a zero `lease_ttl` is granted while the clock
  reads 90, and a tick reads 90), and a sentence then has to overrule the rule. An
  implementation, and the Quint model's guards, are written from the rule.
- What the ruled trigger costs is in the tooling and not in behaviour. Measured at
  `68f6aaa`: `just plan-spec pachinko` prints 242 obligations on the module and 247 with
  the ruled text, and with it no longer prints `temporal.LeaseLapses`,
  `temporal.SupersededRecordDecays` or `temporal.DeadLetterDecays`, and gives the three
  rules' obligations the trigger source `external`. With the bare triggers it prints 250
  and keeps all three. `just check-specs` and `just analyse-specs` pass on both texts.
  The planner's list is outside `just check`. T55 retags the three tests that cite those
  ids and compares the planner's output before and after.

"State only" was shown with this description: "The contract is that a refusal leaves the
latest time alone. An implementation may read its clock and discard the reading. Tests
assert the latest time; the double's count of clock reads stays as the double's own
check, not a specification obligation. Scenario S085's wording \"reads no clock\" becomes
\"leaves the latest time alone\". Fits T50's claim as designed." It answers the point
decision 0025 and `tickets/T52-refusals.md` leave to this ticket.

What the two questions showed, for what the answers cover:

- The question on the triggers said of the planner: "The pinned spec planner (just
  plan-spec) then no longer treats LeaseLapses and the two decay rules as temporal: it
  drops their three temporal.* test obligations and classes the rules as external. just
  check-specs and just analyse-specs still pass." Its two options were "Keep the ruled
  trigger (Recommended)" and "Bare trigger, hold in the body". The page beside it listed
  the three obligation ids no longer printed and the trigger source of each rule's
  obligations under the three texts.
- The question on the refusal had two more options, not taken. "No read before a
  refusal": "Both implementations read no clock until an action is known to be accepted,
  pinned by counting clock reads. The Rust's fake clock gains a read counter, every
  refusal path gets a count assertion, and the rule cannot be stated in Allium or checked
  in the Quint model. T50's claim that reads and then fails needs a stated exception."
  "Left unstated": "T55 says nothing either way. T52's and decision 0025's open point
  stays open after T42 closes, and S085's \"reads no clock\" stands beside a guarantee
  that speaks only of the latest time."

### The follow-up tickets and review T42-2 (step 7)

**What was written.**

- Decision 0026's Decision section holds the rulings, and its ruled text is one checked
  patch against the specification.
- One follow-up ticket, `tickets/T55-land-clock-model.md`, on `quint-spec`, as the
  maintainer ruled. It lands the specification first, then the Quint model where the tree
  holds it, the library, the service, the double and the handbook. It has its row and its
  place in the graph in `tickets/README.md`. T56 to T59 are unused: "No change" on the
  lapse intent leaves nothing for a second ticket.
- The Quint series' blockers: QM09 waits for T55 in place of T42, in its `depends_on` and
  in its "Blocked by" cell. QM11 gains no id, because T55 also lands the Rust.

**Departures.**

- `docs/decisions/0019-service-runtime-tokio-and-http.md` gained a dated note and is not
  in Files touched. The maintainer chose that at step 6 ("Here, with this record").
- The base was merged during this step, at `4a29333` (`origin/quint-spec` at `05f891d`),
  and not first at step 8, so that T55 was written and reviewed on the tree it starts
  from. Decisions 0024 and 0025, T49 and T50 to T54 came in with it. The ruled patch no
  longer applied, and was re-cut by a three-way merge with the same 294 added and 61
  removed lines. `git apply`, `just check-specs`, `just analyse-specs` and `git apply -R`
  each exited 0 on it at `4a29333`.

**Where decision 0025 meets these rulings.** T55 carries three points that no answer
settles:

- Which time a lease id's timestamp takes when the clock's reading is behind the latest
  time is ruled by nobody. It is an open point of T55 and a stop there.
- That a stepped id timestamp does not move the latest time is an inference, shown to the
  maintainer at T55's first checkpoint.
- Whether the Rust may rest the grant-order tie-break on ids that only rise is a stop in
  T55 if T50 has landed first.

**Review T42-2.** Harness and model: the Codex CLI 0.174.0 with `-m gpt-6.2-sol`,
`model_reasoning_effort` high and a read-only sandbox, in place of the model
`CONVENTIONS.md` §14 prints, as the maintainer instructed on 2026-12-07. Round 1 ran two
lenses in parallel at `68f6aaa`. Two distinct high findings were valid (B01, and B03 with
C11), so round 2 ran over the fix diff, `68f6aaa` to `43e2bac`, as one run covering both
lenses. A separate subagent triaged each round, neither a reviewer nor the author. Round
2 had a fresh one, because the first had reached its model's usage limit. In place of the
triage subagents, as §14 has it, the two drafting subagents applied round 1's fixes, and
the executing agent applied round 2's, as the exact texts the triage wrote. The raw files
stayed in `ai_tmp/review/T42-2/`.

Round 1: 38 findings (breakage B01 to B17, conformance C01 to C21); 19 valid, 17 partly
valid, 2 invalid. The severity is the triage's.

| Id | Severity | Verdict | The finding, and what was done |
| --- | --- | --- | --- |
| B01 | high | valid | With the ruled triggers the planner drops three `temporal.*` ids and reclassifies four obligations, and T55 could not see it. Measured, put to the maintainer (step 6, "two questions from review T42-2"), stated in the record; T55 compares the planner's output and stops on any other change |
| B02 | medium | partly valid | The test seam did not exist when T55's red tests need it. It is added first |
| B03 | high | valid | Nothing made one tick judge every due time at the held time. T55 gains the fixture that tells the two apart, in the Rust and in the double |
| B04 | medium | valid | Several Verification lines passed on wrong text. Rewritten, with a reverse check of the patch |
| B05 | medium | partly valid | Printed stops did not stop, and an empty merge base fell back. A `stop` function and guards |
| B06 | low | valid | More figures go stale than T55 named. All nine are checked |
| B07 | low | partly valid | The anchored clock's cost under suspend was missing from T55. Stated |
| B08 | none | invalid | Line-number locators in text T55 does not write |
| B09 | medium | partly valid | No rule binds the sample the trigger was judged at to the `at` of the body. The record says so |
| B10 | medium | valid | The double needs a first value for its latest time when T55 lands. Said |
| B11 | none | invalid | A saturating addition at `u64::MAX` is no counter-example to the sentence |
| B12 | medium | partly valid | The closing merge re-read too little, and the T48, T50 and T51 hand-offs were thin. Added |
| B13 | low | partly valid | Step 9's list of the Quint series' sentences was short. Extended |
| B14 | low | partly valid | The model's rules each gain the write of the latest time. Named |
| B15 | medium | valid | The list of clauses that go past the rulings was incomplete. Completed in the record and T55 |
| B16 | low | valid | The planner prints `surface-actor.Timekeeping` with no actor to test. Disclosed; the text is unchanged |
| B17 | low | partly valid | T55 "confirmed" an inference. It is called a reading, with a stop if it is corrected |
| C01 | medium | valid | `queue/pockets.rs` was missing from T55's Files touched. Added |
| C02 | medium | valid | As B10: the double's first value is not the module's, which stays T47's |
| C03 | medium | valid | No control told an anchored clock from the wall clock. An arithmetic test and two searches |
| C04 | medium | partly valid | As B12, for the closing merge. Step 10 re-reads it |
| C05 | medium | valid | As B05 |
| C06 | medium | valid | As B04 |
| C07 | low | partly valid | Step 2's stop had no review before it. T55-1 runs first |
| C08 | low | partly valid | "No `now`" in the model was literally false. "Outside a comment" |
| C09 | low | valid | "A new kind of effect" was wider than decision 0003. Narrowed |
| C10 | low | partly valid | The record kept no losing option for "Narrows to counts". Added |
| C11 | high | valid | As B03 |
| C12 | low | valid | A positional citation. It cites by words |
| C13 | low | valid | With T45 first, four joining refusals go, not two. Corrected |
| C14 | low | partly valid | As B17; and a premise was called gone before T50 lands. Corrected |
| C15 | medium | valid | T51 could emit a deadline that is not the lease's. T55 hands T51 the value |
| C16 | low | partly valid | Whether a refusal may read the clock and discard the reading was unasked. Asked, and answered "State only (Recommended)" |
| C17 | low | partly valid | A landed QM12, and a "no" on shared rule 4, had no path. Both have one |
| C18 | medium | valid | As B15 |
| C19 | low | partly valid | Two sentences of the ruled text overstate. Listed in the record for the maintainer; the text is unchanged |
| C20 | low | partly valid | The invariant count was of the top level only. Both counts given |
| C21 | low | valid | This ticket's path bullet cannot hold. Already an open point; see step 8 below |

Round 2: 11 findings, none high; 8 valid, 3 partly valid. It found B03 and C11 resolved
and B01 partly resolved, and the triage found B01's high part resolved.

| Id | Severity | Verdict | The finding, and what was done |
| --- | --- | --- | --- |
| R2-01 | low | partly valid | The planner comparison does not see an id that keeps its name and changes its content. T55 says so, and S011 gains an assertion on `latest` |
| R2-02 | low | partly valid | No stop if one of the eight expected new ids is missing. Added. That a failed planner run passes is wrong for empty or cut-off output |
| R2-03 | medium | valid | "Only the tag lines change" was impossible: four Rust tests (S058, S059, S065, S084) compare whole snapshots across a step that moves the latest time. T55 says how they change |
| R2-04 | medium | valid | Summaries in the record and T55 showed the agent's choice of the trigger as the maintainer's selection. Each now says whose it is |
| R2-05 | low | valid | "The rule is true in every case" could be read as "the trigger always holds". "Right", in the record, T55 and these notes |
| R2-06 | low | valid | "Every test of a refusal asserts the latest time" took in HTTP tests that cannot see it. Rescoped |
| R2-07 | medium | valid | `git apply --check -R` stops at the first failing hunk, so one hunk carried by hand hides the rest. T55 states the limit and has every hunk read by hand then |
| R2-08 | low | partly valid | Both clock searches pass on `SystemTime::elapsed`. T55's hand-back quotes the body of `now` |
| R2-09 | low | valid | The lost-model guard used `-e`. It uses `-f` |
| R2-10 | low | valid | 357 counts two file headers; 355 lines change. Corrected |
| R2-11 | low | valid | The record claimed how the checker classes the triggers. It claims only that the checker accepts them |

After the review, the `code-review` skill read the branch at `b278f9b`, once and without
a triage of its own. This agent checked its eight findings:

- Fixed: the record said T55 always stops on the grant-order tie-break and on the id's
  timestamp, where T55 stops only if T50 has landed; and T55's Verification wrote outside
  `ai_tmp/`.
- Disclosed, the ruled text being left alone: one sentence of its Clock comment carries
  the date 2026-11-24 for a ruling of 2026-12-07.
- Already in the record: the text does not place `TickMovesTimeOn` among a tick's
  outcomes.
- Handed back: QM09's paragraph and the Quint series' README still call the `T42` blocker
  a placeholder, which T55 rewrites by the maintainer's answer; and `docs/README.md` links
  no decision from 0020 to 0025, which other tickets left out.
- Not yet due then: step 8.

Handed back from the review: nothing outside Files touched was needed. Left for the
maintainer's eye, and listed in the record: B09's optional `requires`, B16's surface without an actor and C19's
two sentences, each of which would change the ruled text. The fixes of round 2 had no
third review (see Open points).

### Merge and gate (step 8)

The base was merged at step 7 (`4a29333`). `git fetch origin` before this gate and again
after it left `origin/quint-spec` at `05f891d`, so there was nothing more to merge, and
the ruled patch, checked at `4a29333`, still meets the same specification. No
`just verify-quint` ran here: the branch changes neither the specification nor the model.
The gate waited for another worktree's run of that recipe to end.

`b548a9b`, the Verification block with `origin/quint-spec` as the base:

```text
$ rg -n 'self\.latest = self\.latest\.max\(self\.clock\.now\(\)\)' crates/libpachinko/src/queue.rs
277:        self.latest = self.latest.max(self.clock.now());
exit 0
$ rg -n "The queue's clock never runs back" crates/libpachinko/tests/queue/settle.rs
433:    // The queue's clock never runs back: had a refusal read the clock at 500, a
exit 0
$ rg -n 'SystemTime::now\(\)' crates/pachinko/src/clock.rs
41:        Self::reading(SystemTime::now())
54:        since_epoch(SystemTime::now()).unwrap_or_default()
exit 0
$ rg -n '^rule LeaseLapses|^-- Lease expiry -|@guarantee ExpiryRecoversWithinTtl' docs/specs/pachinko.allium
714:-- Lease expiry ---------------------------------------------
731:rule LeaseLapses {
1239:    @guarantee ExpiryRecoversWithinTtl
exit 0 (must print 3 lines)
$ rg -n 'closed with branch A' docs/decisions/0019-service-runtime-tokio-and-http.md
62:**Open question 8, closed with branch A.** A late action, one the owner applies after
exit 0
$ rg -c 'clock-model' docs/manifest.yml docs/decisions/README.md docs/README.md
docs/manifest.yml:1
docs/README.md:1
docs/decisions/README.md:2
exit 0 (must print three count lines, one per file)
$ just check-docs
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 56 pages and 57 canonical topics.
exit 0
$ git check-ignore -v ai_tmp/t42
.gitignore:13:ai_tmp/ ai_tmp/t42
exit 0 (must be 0)
$ git diff --name-only origin/quint-spec...HEAD
.scratch/quint-model/QM09-clock-timestamps-decay.md
.scratch/quint-model/README.md
docs/README.md
docs/decisions/0019-service-runtime-tokio-and-http.md
docs/decisions/0026-clock-model.md
docs/decisions/README.md
docs/manifest.yml
tickets/README.md
tickets/T42-clock-model.md
tickets/T55-land-clock-model.md
exit 0
$ git diff --stat origin/quint-spec...HEAD -- docs/specs crates double Cargo.toml Cargo.lock Justfile
exit 0
$ just check
[...]
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
exit 0
$ git status --short
exit 0
```

The path list holds three files that the acceptance bullet on changed paths does not
foresee or that Files touched does not name. The two under `.scratch/quint-model/` are in
Files touched, for the two blocker edits of step 7. Decision 0019 carries the note the
maintainer asked for. At `b548a9b`, what the first two change:

```text
$ git diff -U0 origin/quint-spec...HEAD -- .scratch/quint-model/ | rg '^[+-]'
--- a/.scratch/quint-model/QM09-clock-timestamps-decay.md
+++ b/.scratch/quint-model/QM09-clock-timestamps-decay.md
-depends_on: [QM08, T41, T42]
+depends_on: [QM08, T41, T55]
--- a/.scratch/quint-model/README.md
+++ b/.scratch/quint-model/README.md
-| QM09 | The clock, timestamps and decay | `QM09-clock-timestamps-decay.md` | QM08, T41, and the specification ticket T42 creates | L | todo |
+| QM09 | The clock, timestamps and decay | `QM09-clock-timestamps-decay.md` | QM08, T41, T55 | L | todo |
```

The commit that closes this ticket adds these notes and the two status changes.
`just check` is run once more on it, and its result is in the final report, since a
commit cannot quote its own run. Pushing the branch and opening the pull request are not
authorised yet, and each is asked for.

**After the pull request was opened.** T45 merged into the base on 2026-12-08 (`a4c07fe`),
while pull request 80 was open, and the base was merged again, at `2de1b86`. Three index
files conflicted (`docs/decisions/README.md`, `docs/manifest.yml` and `tickets/README.md`),
and both sides were kept. Four of the ruled patch's 27 hunks no longer applied, so it was
cut a third time by a three-way merge. It still adds 294 lines and removes 61. One phrase
that lands differs from the text the maintainer ruled on: `ExpiryRecoversWithinTtl` opens
"A consumer id whose", T45's words, where it had "A consumer whose". The record, T55 and
the counts in both were brought up to the merged module. None of this had a review.

`2de1b86`, with nothing uncommitted before the patch and after its reversal:

| Text | `git apply` | `just check-specs` | `just analyse-specs` | `git apply -R` | Obligations planned |
| --- | --- | --- | --- | --- | --- |
| The module | | | | | 231 |
| The ruled text | 0 | 0 | 0 | 0 | 236 |
| The same with bare `<= now` triggers | 0 | not run | not run | 0 | 239 |

The planner's differences are the ones measured at `68f6aaa`: eight ids added, three
`temporal.*` ids dropped and four obligations reclassified with the ruled text, and only
the eight additions with the bare triggers.
