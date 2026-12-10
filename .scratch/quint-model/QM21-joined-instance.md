---
id: QM21
title: "`pachinko_joined` beside the empty start, with the seed shown reachable"
status: closed
depends_on: [QM18, QM20]
parallel_with: []
branch: ticket/qm21-joined-instance
estimated_size: L
---

# QM21: `pachinko_joined` beside the empty start, with the seed shown reachable

## Context

**Closed (2026-12-09), not built.** T45 removed joining (decision 0027) and landed
first, as its answer X1 ruled, and step 2 would stop here. With no join, two active
leases are four steps from the empty start, inside `pachinko_walk`'s bound of 5, so
`pachinko_joined` has nothing to add. Two things here outlive it. QM22's mutant is
carried by QM23, against `pachinko_walk`. Design point 7's counts for QM06 to QM09 are
replaced by a note at the head of each of QM06 to QM12: each plan recounts its traces
without the joins.

After QM05 the Quint model, `quint/pachinko.qnt`, has twelve rules and one instance,
`pachinko_walk`, whose `init` is the empty deployment: nobody has joined, and there is
no pocket, no record and no lease. `just verify-quint` checks it for 6 steps. QM03 set
8; QM04 asked, and on 2026-12-01 the maintainer ruled 6 for time, "the one bound
lowered" (decision 0022, "The recipe").

Joining costs the empty start its first steps. A publish needs a publisher that has
joined and a pull a consumer that has, so a trace with two consumers spends three of its
six steps on joins.

### What six steps do not reach

QM05's reviews counted the guards (QM05's hand-back, "Coverage later tickets add"). Only
`PublishIntoNewPocket` creates a pocket, one a step, and needs a publisher that has
joined. Only `PullClaimsFrontPocket` creates a lease, one a step, on a queued pocket,
for a consumer that has joined and holds no lease. So from the empty start no state
within six steps has two active leases. The second column is that count. The third is
the count, made for this ticket, from a start in which `p0`, `c0` and `c1` have joined.

| Reached state or step | Steps from the empty start | Steps from the joined start |
| --- | --- | --- |
| Two leases active at once | 7: one publisher's join, two consumers' joins, two publishes, two claims | 4 |
| A claim while another pocket is leased | 7: the same state's last step | 4 |
| A release while another lease is active | 8 | 5 |
| A second consumer claiming a released pocket | 7: two joins, a publish, a claim, a release, a third join, a claim | 4 |
| `PullWithinLease` with three records queued, the only place `max_pull_batch` binds there | 7: two joins, three publishes, a claim at a limit below 1, the pull | 5 |
| `PullWithinLease` ordering two queued records while one is held | 7: two joins, three publishes, a claim at 1, the pull | 5 |
| A release of a held set that grew across two pulls | 7: two joins, two publishes, a claim at 1, a pull at 1, a release | 5 |

Both columns are counted, not run. The properties state each case; the bound does not
reach it. One case was observed by hand on a draft of QM05's model: with a pull within a
lease that ignores the cap, `OldestFirst` alone holds at 6 steps and is reported at
state 7 at 7 steps. Five properties were each run alone at 7 steps on the unchanged
model, once and by hand, and each held (decision 0022, "It is bounds, not proof").

The tickets after QM05 were written while QM03's ticket proposed a bound of 10. Each
counts its depths "from QM04's empty `init` with both joins":

- QM06: "The deepest is 8 steps, and the deepest witness 7"
  (`.scratch/quint-model/QM06-ack-nack-renew-lease-end.md`, lines 291 to 296).
- QM07: the deepest mutant is 8 steps and an `OldestFirst` path is 9
  (`.scratch/quint-model/QM07-deferral.md`, lines 231 to 237).
- QM08: `witness_ReviveParkedPocket` needs 8 and `qm08-parking-skipped` needs 9
  (`.scratch/quint-model/QM08-untimed-lapse-and-parking.md`, lines 396 to 402).
- QM09 proposes 12 (`.scratch/quint-model/QM09-clock-timestamps-decay.md`, lines 587 to
  593).

On 2026-12-03, at QM05's stop, the maintainer chose three things for what six steps do
not reach: the disclosure, a few runs by hand at 7 steps, and "a seeded-start ticket
drafted for the maintainer's review". The maintainer's note, verbatim: "Should seeded
start be the only start?" The same day the maintainer answered it: two starts. "Ruled
before this ticket" records the answer, and this ticket adds the second start.

### Where the walk starts, and the seed the model once had

- The proptest walk, whose domains `pachinko_walk` carries, does not start empty. `walk`
  runs `PublisherJoins(0)`, `ConsumerJoins(0)` and `ConsumerJoins(1)` before any step it
  was given (`crates/libpachinko/tests/queue/walk.rs`, lines 652 to 656).
- QM10 plans the same state for its fixtures, as `replayInit`, "built from `init`'s
  state through the same definitions the two join actions use, never as a second
  literal" (QM20, Context, "The tickets around this one").
- QM02's model had a seed: three consumers joined and two pockets each with a queued
  record. QM04 removed it: "That model does not start where a deployment starts", "The
  seed stood in for rules the model did not have"
  (`.scratch/quint-model/QM04-publish.md`, lines 22 to 27). QM04's second checkpoint
  recorded that no property notices what a start holds: "an entry seeded in both `state`
  and `prev` would pass them all" (lines 1514 to 1517).

### The tickets around this one

Landed before this one, and built on here:

- QM20 made the start two constants. `pachinko` has `startPublishers` and
  `startConsumers`; `init` starts from `startDeployment`, which is
  `joinedDeployment(startPublishers, startConsumers)`, a fold of `withPublisher` and
  `withConsumer` over the empty deployment; the two join actions write through the same
  two definitions; and `pachinko_walk` sets both constants to the empty set. QM20's
  Context, "What the recipe fixes for any second start", holds four facts this ticket
  rests on: every run starts from `init`, and an instance cannot define one (fact 1);
  every witness is run on every instance at that instance's bound (fact 2); an instance
  holds its import and lower-case helpers only (fact 3); a mutant names exactly one
  instance (fact 4).
- QM14 to QM19 split the recipe. As their tickets propose it, and step 2 reads what
  landed: the recipe runs in parts, for each instance its pass shards with the whole
  canary run before each, a witnesses part and its mutant shards (QM15, QM16, QM17); a
  part is named `<instance>.pass-<k>of<N>`, `<instance>.witnesses` or
  `<instance>.mutants-<k>of<M>`, and writes a receipt; `quint/verify.txt` gains
  `<module> pass-shards=<n>` and `<module> mutant-shards=<n>`, each meaning 1 when
  absent; a join asks for every property of every instance in exactly one pass receipt,
  every witness of every instance in exactly one receipt and every patch in exactly one;
  a CI matrix, written out in `.github/workflows/ci.yml`, runs one part a job, and the
  job named `quint` is the join (QM18); every leg keeps `timeout-minutes: 20`, and a
  ticket that brings any one job over 15 of its 20 minutes stops and asks. QM19 set
  `pachinko_walk`'s shard counts from measured times.
- Those tickets leave a second instance to the ticket that adds one: each instance has
  its own `pass-shards` line, its own witnesses part and its own mutants parts, and
  QM18's Open points say of this ticket and of QM09 that "Whether two instances share
  legs is theirs to propose". This is the first such ticket (design point 6).

Added after this one, and not built here:

- QM22 adds the one mutant that names `pachinko_joined`,
  `qm22-release-frees-other-leases`, the control by hand for the cap within a lease, and
  what decision 0022 says a fault shows from the joined start.

Tickets outside this chain:

- `tickets/T45-drop-joining.md` removes `PublisherJoins` and `ConsumerJoins` from the
  Allium, and from the model "the two join rules and the two id invariants go, with
  their guards, effects, witnesses and the two join actions" (lines 548 to 549). After
  it the empty start needs no join. QM05's reviews inferred, and did not run, that two
  active leases then take 4 steps and a release beside another lease 5 (QM05's
  hand-back, "Coverage later tickets add").
- `tickets/T47-start-rule-and-config-bounds.md` states the start as a rule of the Allium
  and makes `init` its transcription (line 297, and lines 413 to 417).
- QM13 checks an inductive invariant's start "from the ordinary `init`"
  (`.scratch/quint-model/QM13-inductive-exclusivity.md`, lines 66 to 67).
- QM06's deepest witness needs 7 steps from the empty start by QM06's own count, so QM06
  cannot be green on `pachinko_walk` at 6 as the recipe stands, with or without this
  ticket (design point 4).

### Figures, and where each comes from

Every time below is of one arm64 Mac, with nothing else running, unless it says CI. Step
1 measures the base again on the landed recipe, and that baseline replaces these.

| Figure | Kind | Source |
| --- | --- | --- |
| QM05's recipe at its work's commit, `5aba6f6`, in one process, before the recipe was sharded: 1172 s, 33 runs. The pass, 40 properties at 6 steps: 696 s. `Canary`: 16 s. Twelve witnesses: 10 to 13 s each, 131 s together. Nineteen mutants: 9 to 29 s each, 263 s together | measured once | QM05's hand-back, "Verification" |
| The pass at 5 steps: 75 s | measured on 2026-12-03 by QM05's builder, by hand on port 8822, on a draft of the model | QM05's hand-back, "Design rulings" |
| The pass at 6 steps cut four ways by position, each shard alone: 136 s, 156 s, 156 s and 355 s | measured on 2026-12-03 by QM05's builder, on a draft of the model | QM05's hand-back, "Design rulings". QM19's hand-back, "The cuts timed", holds the cut it landed and each shard's time, which replace these |
| `OldestFirst` alone at 7 steps: 479 s. With the cap ignored within a lease: holds at 6 (62 s), reported at state 7 at 7 steps (407 s) | measured once, by hand | QM05's hand-back, "Coverage later tickets add" |
| QM04's recipe, 28 properties: 600 s and 342 s in two CI runs, against 286 to 328 s on the same Mac | measured | `.scratch/quint-model/QM04-publish.md`: lines 1663 to 1716 for CI, lines 945 to 951 for the Mac |
| CI against that Mac: 1.2 and 2.1 times for the recipe, 1.3 and 2.5 times for the pass. Checkout, setup and the installs on one leg: 29 s to 102 s | measured as those two CI runs | QM04's hand-back, "In CI"; QM18's ticket |
| Every leg's `timeout-minutes` is 20, and the line a ticket stops at is 15 | read | `.github/workflows/ci.yml`; QM18's ticket |
| Steps from the empty start, in the table above | counted from the guards by QM05's reviews | no run, but for the one case observed at 7 |
| Steps from the joined start, in the table above and in design point 7 | counted for this ticket, or the later tickets' own counts less the joins | no run |
| Every time this ticket gives for a run it adds | estimated | design point 6 says from what |

Read these:

- `.scratch/quint-model/README.md`, whole. "Design fixed before QM01", shared rules 3 to
  6 and 8, and "The T tickets that touch the model".
- Decision 0022 under `docs/decisions/`: "Where it lives", "What 'verified' means", "The
  recipe", "Where the Allium is silent", and under "Consequences" the paragraph "It is
  bounds, not proof" and the line "The model starts from an empty deployment".
- `quint/pachinko.qnt` at the base: the header, `startPublishers`, `startConsumers`,
  `emptyDeployment`, `withPublisher`, `withConsumer`, `joinedDeployment`,
  `startDeployment`, `init`, `publisherJoins`, `consumerJoins`, `publisherHasJoined`,
  `consumerHasJoined`, `step`, `effect_PublisherJoins`, `effect_ConsumerJoins`,
  `UniquePublisherId`, `UniqueConsumerId`, `AnsweredStepIsByJoinedParty`,
  `staleReleaseRefused`, `Canary`, and the instance at the foot.
- `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, whole.
- `quint/verify.txt`, and the header of every patch under `quint/mutants/`.
- `.github/workflows/ci.yml`: the matrix job, its list of parts, and the join.
- `.scratch/quint-model/QM20-start-constants.md`: the Context's four facts, "Design
  proposed", and the hand-back's "Design rulings" and "Patches re-cut".
- `.scratch/quint-model/QM15-pass-shards.md` to `QM19-shard-qm05-and-rebase.md`: in
  each, "Design proposed" and the hand-back's "Design rulings"; in QM18 and QM19 also
  "Time budget" and "In CI", for what the recipe prints, how a part is named and how a
  job is timed.
- `docs/specs/pachinko.allium` at the base: `PublisherJoins` and `ConsumerJoins` (lines
  306 to 316 at `8ce53e2`).
- `crates/libpachinko/tests/queue/walk.rs`, lines 640 to 663, for the walk's start only.
- `tickets/T45-drop-joining.md`, step 6's paragraph "The Quint model" and its row in
  Files touched; `tickets/T47-start-rule-and-config-bounds.md`, the same two places.
- `.scratch/quint-model/QM10-rust-replay.md`, "How a trace starts where the walk
  starts".
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`quint/pachinko.qnt` has a second instance, `pachinko_joined`, equal to `pachinko_walk`
but for its start: `p0`, `c0` and `c1` have joined, which is where the walk starts.
`pachinko_walk` still starts from the empty deployment, at its bound. The joined start
is built from the empty deployment through the definitions the two join actions write
with, and one run by hand reaches it from the empty start in three steps and not in two.

`just verify-quint` is green over both instances: `Canary` violated on each, every
property holding on each at its bound, every witness reached on each, and every earlier
mutant still caught on the instance it names. In CI the matrix runs `pachinko_joined`'s
parts as jobs of their own, and the join counts them. Decision 0022 says what a pass
from the joined start shows and what it does not, and that T45 removes the instance. If
design point 4 is ruled as recommended, the recipe also knows a line that says which
witness an instance does not reach; no such line is written here, and QM06 writes the
first.

At the end a reader runs `just verify-quint` and sees two instances in its last line,
and runs Verification, whose two runs by hand show the seed reached at 3 steps and not
at 2.

### Owns

| Kind | Names |
| --- | --- |
| Rules, invariants, guarantees | none |
| The second instance | `pachinko_joined`, its lines in `quint/verify.txt`, and its parts in CI's matrix list |
| Definitions, none of them a property | `emptyInit`, `startReached` |
| The recipe, only if design point 4 is ruled as recommended | the `not-reached` line of `quint/verify.txt` |
| Read, not changed | QM20's `startPublishers`, `startConsumers`, `withPublisher`, `withConsumer`, `joinedDeployment`, `startDeployment` and `init` |

## Ruled before this ticket

**The seeded start is not the only start: two starts.** The question, verbatim: "Should
seeded start be the only start?" On 2026-12-03 the maintainer answered it by a question
dialog, with "A: two starts (Recommended)". `pachinko_walk` keeps its empty start at 6
steps, and `pachinko_joined` is added beside it. No mutant moves and no bound is
lowered. The builder does not reopen it, and the hand-back quotes it.

What the answer rests on:

- *The Allium's deployment starts with nobody joined.* Only a join creates a `Publisher`
  or a `Consumer`. QM04 removed QM02's seed because "That model does not start where a
  deployment starts", and decision 0022 says "The model starts from an empty
  deployment".
- *What a pass from a seed shows rests on the seed being reachable.* A trace of n steps
  from the joined start is the tail of a trace of n + 3 steps from the empty one, so a
  violation found from the seed is a violation of the queue. A pass at n steps says
  that, along every trace of up to n + 3 steps that opens with those three joins, no
  named property is violated in a state after the joined one. It says nothing of the
  three states before it, and it sees the joined state with `init`'s ghosts, not as the
  third join's step. All of it holds only if the three joins reach exactly the seed.
  With the seed as the only start, no instance starts where that can be run, and it
  rests on reading `init`. No property can stand in: no property notices what a start
  holds.
- *States with fewer parties joined are states of the queue.* A join is never undone, so
  no state of the seeded instance has no publisher joined, or fewer than two consumers.
  The empty state, the base case of every invariant, is among those it never checks.
  From the seed only `p1` and `c2` can be refused for not having joined, and only one
  consumer can join late.
- *Other tickets read `init` as the Allium's start.* T47 makes `init` the start rule's
  transcription. QM13's first check is the inductive invariant "from the ordinary
  `init`"; from a seed it would prove nothing of the states before it.
- *The seed is temporary.* T45 drops joining. The empty start then spends no step on a
  join, the seed has nothing left to hold, and T45 needs an empty start to return to.

What was not chosen:

- **B. Two starts, the empty one lowered.** As A, with `pachinko_walk`'s bound dropped
  to what the joins and the seed's reachability need. It needs a ruling against shared
  rule 5, which never lowers a bound. Below 5 the recipe fails, since
  `witness_PullWithinLease` and `witness_RequeueUnsettledRecord` need 5 steps from the
  empty start, and every mutant deeper than the new bound moves to `pachinko_joined`.
- **C. The seed only.** `init` becomes the joined start and `pachinko_walk` is the one
  instance. It gives up everything in the list above.
- **D. No seed; T45 before QM06.** It sets aside the series' third ruling, "The series
  starts now, against today's specification": QM06 would wait for T45, a ticket of size
  L with seven points it still puts to the maintainer.

B and C also rest on two readings that no run shows: that the model treats ids only by
equality, so renaming publishers among themselves and consumers among themselves maps a
trace to a trace; and that a party that has joined and takes no step changes nothing for
the others. A rests on neither.

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** that opens
step 4, with step 2's times in hand, and the hand-back records each ruling. After that
the builder does not reopen them.

1. **The seed is the walk's own start, and holds joins only.** `p0`, `c0` and `c1`.
   - It is where the walk starts and what QM10's `replayInit` is to be, so the model has
     one joined start and not two.
   - It leaves `p1` and `c2` out. Every witness runs on every instance (QM20, Context,
     fact 2), so a seed that joined every publisher or every consumer would fail
     `witness_PublisherJoins` or `witness_ConsumerJoins` on `pachinko_joined`. With one
     of each left out, both join rules, the refusal of a party that has not joined, and
     a join beside active leases are reached from the seed too.
   - It holds no pocket, record or lease. The three joins commute and take no position.
     A seeded pocket or record would fix a position, a rank and an order of publishing,
     one among many, and would stand in for rules the model has, which is what QM04
     removed.
   - Alternative: all three consumers joined. Three leases at once would then be 6 steps
     away and not 7, and the recipe would need design point 4's change at once.
   - Verification holds the recommended members as written, `Set("p0")` and `Set("c0",
     "c1")`. A ruling for other members changes those two lines of it, and the plan
     says so.
2. **The seeded state passes every property at state 0.** `init` writes the ghosts as it
   does on `pachinko_walk`: `fired` empty, `last` as `StepInit`, `answer` as `NoAnswer`,
   and `prev` equal to the state. So every `effect_` holds for want of a fired rule,
   `FiredMatchesGuards` holds because no rule answers `StepInit`,
   `UnansweredStepChangesNothing` holds because the state equals `prev`, and the
   invariants hold of a state with no pocket, record or lease. That is by reading. The
   recipe shows it: the canary run on `pachinko_joined` must print `State 0: Checking`
   with every property counted and report `Canary` alone, and `Canary` is true in state
   0 and false after any step, as on `pachinko_walk`.
3. **The seed's reachability: by construction, and one run by hand.**
   - By construction. QM20 landed it (QM20, "Design proposed", point 1):
     `joinedDeployment` folds `withPublisher` and `withConsumer`, which are what the two
     join actions write, over the empty deployment. So the seed is not a second literal.
     This ticket adds no definition to that construction and changes none.
   - By a run. `emptyInit` is the empty deployment as a start whatever the constants
     say, and `startReached` is `state == startDeployment`. Neither is a property. On
     `pachinko_joined`, a `verify` with `--init=emptyInit` and
     `--observation=startReached` must be observed at 3 steps and not observed at 2.
     Both names are in `pachinko` and read the instance's own constants, so the run
     names no id a second time, and a seed that named an id outside its domain would not
     be reached.
   - The two names land here and not in QM20 because the run needs an instance whose
     start is not empty: on `pachinko_walk` alone `startReached` is true in state 0
     (QM20, "Design proposed", point 3).
   - Recommended: that run by hand, in Verification, with decision 0022 saying that no
     gate repeats it, as it says of `staleReleaseRefused`. A witness cannot carry it:
     the helper refuses any `witness_` whose body is not `fired.contains(<Rule>)`
     (`scripts/verify-quint-model.py`, the check that names "the README's witness";
     lines 209 to 215 at `8ce53e2`).
   - Alternative: a kind of line in `quint/verify.txt` that names an instance, a start
     action, an observation and a depth, run by the recipe at that depth and at one
     less. It makes the check a gate. It changes the runner, the helper, the parts and
     the join.
4. **Which witness and which mutant runs where.**
   - Witnesses, here. All twelve run on both instances, as the recipe has it. From the
     seed the deepest is 3 steps (a publish, a pull, then a second pull or a release).
     From the empty start it is 5. Both are inside the bounds, so this ticket lands with
     the recipe as it is.
   - Mutants, here. Each keeps its one header and its instance. Every earlier mutant's
     trace is up to three steps shorter from the seed, but a mutant runs on the
     instance its header names, so none gains by that. None moves, and none needs a
     second header, which the recipe refuses. One mutant's trace needs a party that has
     not joined, `qm04-unjoined-publisher-opens-pocket`; it is one step deep from either
     start and stays on `pachinko_walk`. No patch edits a join rule.
   - No patch names `pachinko_joined` when this ticket lands. QM22 adds the first, with
     the control by hand for the cap within a lease. Until then the pass on
     `pachinko_joined` is green with no fault shown only there, and decision 0022
     claims none (point 9). QM16's ticket proposes that "An instance that no patch
     names has no mutants part" (its "Design proposed", point 4), so `pachinko_joined`
     has two kinds of part here and no third. Step 2 reads what QM16 and QM17 landed
     and probes it (claim K). If the landed recipe asks for a mutants part of such an
     instance, or fails on one, stop and ask; the change is to QM16's files.
   - Witnesses, from QM06 on: the recipe has to change, whatever this ticket does.
     QM06's deepest witness needs 7 steps from the empty start by QM06's own count
     (design point 7 names it), so it is not reached on `pachinko_walk` at 6, and the
     recipe fails on a witness one instance cannot reach. Raising `pachinko_walk`'s
     bound is what the ruling of 2026-12-01 turned down.
     - This ticket lands green without any such change; QM06 cannot. Recommended: this
       ticket carries the change all the same, as the ticket that first gives two
       instances a different reach. It adds a kind of line to `quint/verify.txt`,
       `<instance> not-reached=<witness>`, exact both ways. The recipe still runs every
       witness on every instance. A witness with no such line must be observed. One with
       a line must be not observed, so a stale line fails. A witness with a line for
       every instance fails before any run. The recipe already refuses a line of a kind
       it does not know, so the file's format was left open for one. No such line is in
       `quint/verify.txt` at this ticket's commit; its controls run on scratch
       directories, which the recipe takes as its argument. QM06 writes the first. The
       join counts every witness of every instance, so the line is read there too, and a
       witnesses part records "not reached" in its receipt as it records "reached"; the
       plan says how, against what QM16 landed.
     - The line is an exception to shared rule 6, which says "Every rule the ticket owns
       has its witness reached" and lists "a witness not reached" among the failures,
       with no exception. So a ruling for the line carries an edit to that rule, in the
       README and in the copy every ticket still `todo` holds, and the rule's words are
       the maintainer's: the **Stop** puts them with the line. Recommended: the first
       sentence becomes "Every rule the ticket owns has its witness reached on every
       instance but one that a `not-reached` line of `quint/verify.txt` names for it,
       and on at least one instance", and "a witness not reached" becomes "a witness not
       reached on an instance with no `not-reached` line for it, a witness reached on an
       instance with one, a witness with such a line for every instance". Alternative:
       the rule keeps its sentences and gains one after them that states the exception.
       If the line is not ruled here, the rule is not edited here, and the ticket that
       carries the line carries the edit.
     - When QM06 may start is ruled. On 2026-12-03 the maintainer ruled "QM06 after
       QM22": QM06's `depends_on` is `[QM05, QM22]`, and its front matter and the
       README's index and graph say so. QM22 lands first, so its counts of 40
       properties, 12 witnesses and 19 earlier mutants stand as written. QM06 cannot
       land green before the line, or what is ruled in its place, exists. If this
       ticket carries the line, the ruled edge covers it. If the **Stop** gives the line
       to a follow-up ticket, that ticket lands before QM06 too: the **Stop** asks for
       that edge with the carrier, and this ticket adds it to QM06's `depends_on` and to
       the README's index and graph in step 7, and not without that ruling.
     - Alternative: a ticket of its own, after this one and before QM06, since the
       change is to QM15 to QM17's files. Or nobody carries it, and QM06 stops and asks.
     - "A witness is reached on at least one instance" is weaker and not proposed: an
       instance that stops reaching a rule it used to reach would pass in silence.
5. **The seeded instance's bound: 5.** The series' rule is that the bound follows the
   deepest trace, and decision 0022 says of `pachinko_walk` that "the bound has no step
   to spare". On `pachinko_joined` the deepest witness is 3 steps. Each of the seven
   cases of the Context table is within 5, and the one mutant QM22 adds needs 5.
   - Recommended: 5, if step 2 measures it and its jobs stay inside QM18's line. The
     instance exists to reach the seven cases, and at 3 it reaches none of them. When
     this ticket lands, 5 is two steps more than its own deepest trace needs; QM22's
     mutant is the trace that leaves the bound no step to spare, and decision 0022 says
     so only once QM22 lands. A bound is never lowered (shared rule 5), so the line is
     written only after the **Stop**.
   - Alternative: 3 here, the deepest witness, with QM22 raising it to 5 for its mutant.
     It keeps the rule to the letter in each ticket. It gives up the pass over the seven
     cases until QM22, and this ticket would then land an instance whose pass reaches
     nothing `pachinko_walk`'s does not.
   - Alternative: 6. By QM06's own count less two joins, its deepest mutant needs 6 from
     the seed, so QM06 would raise the bound to 6 in any case. Setting it here buys the
     time question now. It costs an estimated second pass of the size of
     `pachinko_walk`'s, and as many pass shards.
   - `pachinko_walk` stays at 6.
6. **Time, as an estimate, and what it depends on.** By the figures of the Context, a
   second instance at 5 steps adds about 16 s for the canary run, about 75 s for the
   pass and about 131 s for twelve witness runs: about 220 s, and 14 runs, on a local
   whole run. At 6 the pass is about 696 s instead and the sum about 840 s. Each figure
   is the measured time of the matching run from the empty start. Whether the seed's
   runs cost the same is not known: the checker's formulas have the same number of
   steps, and more guards hold at each. Step 2 measures the canary run, the pass at 4, 5
   and 6 and the witnesses on a scratch copy, before the **Stop**.

   On the sharded recipe a second instance is more parts, and so more jobs, each with
   its own checkout, setup and installs:
   - `pachinko_joined.pass-1of1`, the whole canary run and then the pass. At 5 steps, by
     the ratios of 1.2 to 2.5 for CI, an estimated 1.8 to 3.8 minutes before setup and
     2.3 to 5.5 with it, an estimate built on an estimate. At 6 it is 14 to 30 minutes
     before setup, over QM18's line as one shard, and needs a `pachinko_joined
     pass-shards=<n>` line and as many shards as QM19 gave `pachinko_walk`.
   - `pachinko_joined.witnesses`, twelve runs: an estimated 3 to 7 minutes with setup.
   - No mutants part, by design point 4, until QM22.

   So this ticket adds to `quint/verify.txt` one line, `pachinko_joined max-steps=<n>`,
   and no shard count while one pass shard is enough, since an absent count means 1. It
   adds to the matrix list in `.github/workflows/ci.yml` one entry for each part above,
   "in the order the recipe runs them" (QM18, "The matrix list"): after
   `pachinko_walk`'s witnesses and before the first mutants part. It changes nothing
   else in the workflow, and no comment there names a part, as QM18 has it. A part the
   list lacks fails the join for want of a receipt, so the two files change together.

   Recommended: legs of their own for `pachinko_joined`, as above. Alternative: the two
   instances share legs, so that, for one, both witnesses parts run in one job. It saves
   a setup a leg, and it changes how the recipe names a part, which is QM16's and QM18's
   design and so a ticket of its own.

   The time criterion is QM18's, per job, and not one written here. If step 2's times,
   by the same ratios, put any job this ticket adds or changes over 15 of its 20
   minutes, the **Stop** says so and asks; the builder does not shrink a domain, lower a
   bound, drop a run or raise a timeout.
7. **What QM06 to QM09 gain, and what still does not fit.** By each ticket's own count
   less the joins, two for a trace with one consumer and three with two. Counted, not
   run; each ticket's plan recomputes its traces against its base.

   | Ticket | From the empty start, by its text | From the seed, by subtraction | Inside 6 |
   | --- | --- | --- | --- |
   | QM05 | the seven cases of the Context table, 7 or 8 | 4 or 5 | yes |
   | QM06 | deepest witness 7; `ack-lands-on-successor` 7; `dead-letters-newest-first` 8 | 5; 5; 6 | yes |
   | QM07 | deepest mutants 8; the `OldestFirst` path 9 | 6; 7 | the path does not |
   | QM08 | `witness_ReviveParkedPocket` 8; `qm08-lapse-frees-other-pockets` 8, with three joins; `qm08-parking-skipped` 9 | 6; 5; 7 | the last does not |
   | QM09 | a bound of 12 proposed, for `qm08-parking-skipped` under the clock | 10 | no |

   QM06 does not name its deepest witness. By this ticket's count it is
   `witness_ReviveIdlePocket`: two joins, a publish, a pull, an ack, a release that
   idles the pocket, and a publish that revives it.

   So the seed carries QM06 whole at 6, and does not carry QM07's nine-step path, QM08's
   deepest mutant or QM09. Those stay for their own tickets' stops. This ticket edits,
   in QM06 to QM09 where they are still `todo`, the sentences that count from "QM04's
   empty `init` with both joins", the bound each asks of `pachinko_walk`, and the
   instance a mutant deeper than `pachinko_walk`'s bound names.
8. **What the other tickets see.**
   - T45 deletes all of it: QM20's two constants, `withPublisher`, `withConsumer`,
     `joinedDeployment` and `startDeployment`; this ticket's `emptyInit`, `startReached`
     and `pachinko_joined`, with its lines in `quint/verify.txt` and its entries in the
     matrix list; any `not-reached` line that names it; and decision 0022's paragraph.
     `init` is the empty deployment again. Each patch that names `pachinko_joined` has
     its header moved to `pachinko_walk`, whose traces are then the seed's, and
     `pachinko_walk`'s bound is raised to `pachinko_joined`'s if it is lower. T45's stop
     covers a patch whose rule or property is gone, not one whose instance is gone, so
     this ticket adds that sentence to T45's paragraph "The Quint model" and to its row
     in the README. It is the one instance dropped, as 6 was "the one bound lowered",
     and the maintainer's ruling here says so in advance, since shared rule 5 has no
     ticket "drop an instance".
     - A `not-reached` line that names another instance does not stay as it is: T45
       recomputes each. Without the joins a witness is up to three steps nearer the
       empty start, so a line for `pachinko_walk` may name a witness that is now
       reached, which fails as stale, and with `pachinko_joined` gone a line may be left
       for a witness on every instance, which fails before any run. The first such line
       is QM06's, for `witness_ReviveIdlePocket` by this ticket's count (design point
       7). T45's text says nothing of these lines, so this ticket adds that sentence
       too, to the same paragraph and row, if design point 4's line is ruled here.
   - T47 changes `init`. It finds `startDeployment` where it expects the empty
     deployment: the start rule's transcription is the empty deployment and the counter,
     and the start constants add joins on top in `pachinko_joined` alone. Its probe of a
     start that no state satisfies speaks of both instances.
   - QM13 runs on `pachinko_walk`, whose `init` is still the Allium's start. Nothing
     changes for it.
   - QM10 no longer needs a second literal or a second pair of definitions:
     `joinedDeployment(Set("p0"), Set("c0", "c1"))` is `replayInit`'s state. Whether its
     fixtures then come from `pachinko_joined` with `--init=init` is QM10's design
     point, at its own stop.
   - QM09's `pachinko_zero_ttl` and T39's instance with `new_pocket_first` each copy
     `pachinko_walk`, start constants included. Which start each takes is its ticket's
     (Open points).
9. **The name, and the words.** The instance is `pachinko_joined`, after what sets it
   apart from `pachinko_walk`, as QM09's `pachinko_zero_ttl` is named; the name is the
   one this ticket's approved title carries. Decision 0022 gains, under "Where it
   lives", the second instance beside the first; under "The recipe", the second line of `quint/verify.txt`;
   under "Consequences", "`pachinko_walk` starts from an empty deployment and
   `pachinko_joined` from the state three joins reach" in place of the line that says
   the model starts empty; in the paragraph "It is bounds, not proof", that the pass it
   speaks of is the one from the empty start, with a pointer to the new paragraph, and
   the seven cases of the Context table as the joined start has them: each with its
   depth from the joined start as step 2 recounted it, 4 or 5 steps by this ticket's
   count, whether the ruled bound of `pachinko_joined` reaches it, and that the depth is
   counted and no fault shows the case. At a bound of 5 or 6 the pass reaches all seven;
   at 3 it reaches none, and the decision says that. Nothing more goes there, since
   what a fault shows from the joined start is QM22's to write; and one new paragraph:

   > **Two starts.** The Allium's deployment starts with nobody joined, and
   > `pachinko_walk` starts there. `pachinko_joined` starts where the proptest walk
   > starts, after `p0`, `c0` and `c1` have joined, and differs in nothing else. That
   > start is the model's shortcut and not a start the Allium has. It is built from the
   > empty deployment through the two definitions the join actions write with, and one
   > run by hand, at this record's change, reached it from the empty start in three
   > steps and not in two; no gate repeats that run. So a trace of n steps from the
   > joined start is the tail of a trace of n + 3 steps from the empty one, and a pass
   > through `pachinko_joined` at n steps says that, along every trace of up to n + 3
   > steps that opens with those three joins, no named property is violated in a state
   > after the joined one. It says nothing of the states before it, nor of the third
   > join as a step, since it sees the joined state as a start. And it says nothing of a
   > trace that opens otherwise: of the states in which fewer parties have joined, of a
   > step refused because `p0`, `c0` or `c1` had not yet joined, or of a second consumer
   > that joins late. Those are `pachinko_walk`'s, to its own bound. `p1` and `c2` have
   > joined at neither start, so each join rule, the refusal of a party that has not
   > joined and a join beside active leases are reached from both. The joined start
   > exists because joining costs the empty start three of its steps. T45 drops joining,
   > and removes this instance, its constants and this paragraph.

   The handbook pages that say the model has one instance, or give the format of
   `quint/verify.txt`, say what is now true; step 2 lists the sentences.

## Claims this ticket checks

Row 12 is the README's. The lettered rows are claims this ticket rests on. The letters
run across QM20 to QM22, which share one list of claims: QM20 holds A, C, J and the half
of B that needs one instance; QM21 holds the rest of B, D, E, G, I, K and the counts of
F; QM22 holds the mutant's half of F, H, L and M. "Typechecked" means `just quint
typecheck`, `just quint parse` and the helper, on a scratch copy of QM05's planned model
on 2026-12-03; no `verify` was run for it.

| # | Claim | Check |
| --- | --- | --- |
| 12 | Every job of `verify-quint` finishes inside the time QM18 sets for a job, with a second instance's canary run, pass and witnesses | steps 1, 2 and 5: the times before and after, part by part; step 9 for CI. Estimated, not run |
| B | With both instances the model typechecks, the helper lists 2 instances and the base's properties and witnesses | typechecked. Step 2 repeats it on the base |
| D | A `verify` takes `--init=emptyInit` and an `--observation` that is a lower-case `val` of `pachinko`, and reports it observed at 3 steps and not observed at 2 | step 2, on the scratch copy. The recipe passes `--init=init` and `--observation=witness_<Rule>` on every run; these names were not run |
| E | The seeded state passes every property at state 0 | step 2: the canary run and the pass on `pachinko_joined`. By reading, not run |
| F | The counts from the seed: the seven cases at 4 and 5 steps, and the deepest witness at 3 | the plan, from the guards at the base. Counted, not run. The mutant's count is QM22's |
| G | A pass from the seed costs about what the pass from the empty start costs at the same number of steps | step 2: the pass on `pachinko_joined` at 4, 5 and 6, each alone. Assumed for the estimates, not run |
| I | From QM06 on a witness is out of `pachinko_walk`'s reach at 6 | QM06's own count, 7, in its ticket. Not run; this ticket checks only that the `not-reached` line behaves as design point 4 says, on scratch directories |
| K | The landed recipe verifies an instance that no patch names: it asks for no mutants part of it, and the join is green without one | step 2, on a scratch directory with both instances. QM16's ticket proposes it; not run |

A failure of B changes QM20's design, which is ruled: stop and report. A failure of D or
E stops the ticket. A failure of K stops it and asks, since the change is to QM16's
files. If G is false by more than the head-room QM18's line leaves, the **Stop** that
opens step 4 carries the measured times and asks.

## Non-goals

- No change to what any rule, guard, effect or property says.
- No change to the start's construction: the two constants, `withPublisher`,
  `withConsumer`, `joinedDeployment`, `startDeployment` and `init` are QM20's, and
  `pachinko_walk` is the base's, byte for byte.
- No domain shrunk. `pachinko_joined` has `pachinko_walk`'s domains and configuration,
  line for line.
- `pachinko_walk`'s bound is not lowered and no mutant moves.
- No seed that holds a pocket, a record or a lease.
- No new property and no new witness. `startReached` is not a property and no gate runs
  it, unless design point 3's alternative is ruled.
- No new mutant, no control for the cap within a lease, and no sentence in decision 0022
  on what a fault shows from the joined start; QM22.
- No change to `scripts/verify-quint.sh` or its helper, unless design point 4's
  `not-reached` line, or the alternative of design point 3, is ruled here.
- No change to how the recipe is cut into shards and parts, to the receipts, to the join
  or to the CI jobs; QM14 to QM19. This ticket adds `pachinko_joined`'s lines to
  `quint/verify.txt` and its parts to the matrix list, and changes nothing else in the
  workflow.
- No change to the Allium, the Rust or the double. The seed is the model's. T45's own
  change, dropping joining, is T45's.
- No fixture and no `replayInit`; QM10.
- Nothing for the depths the seed still does not reach; QM07, QM08 and QM09 stop for
  those.

## Shared rules (QM01 to QM13)

1. **The Allium decides.** `docs/specs/pachinko.allium` is the source of truth for
   behaviour (decision 0002). The model is derived from it and from nothing else. Read
   each rule and invariant in the Allium at the ticket's base, never from a ticket's
   summary of it, a page or a chat. No ticket reads the Rust or the double to decide
   what the model does. A ticket may read them for names, for the walk's domains and
   configuration, and, in QM10 to QM12, to map steps and state.
2. **The model never leads.** A counterexample has one of three causes. The model
   transcribes the Allium wrongly: fix the model. The property transcribes the Allium
   wrongly: fix the property, against the Allium's text. The Allium is wrong or silent:
   stop, write the trace and the question under Open points, and ask the maintainer. Never
   weaken an invariant, narrow a domain, drop a rule or add a guard the Allium does not
   have to make a run pass. Never settle either `open question` in the Allium.
3. **Names are fixed.** The model is `quint/pachinko.qnt`, module `pachinko`. An
   instance is a module `pachinko_<bound>` at its foot; the first is `pachinko_walk`.
   The sum type `Rule` has one variant for each Allium rule the model has so far, spelt
   as the Allium spells it.
   A rule has `guard_<Rule>`, `effect_<Rule>` and `witness_<Rule>`. An Allium invariant
   or guarantee is a property under its Allium name; `FiredMatchesGuards` and
   `UnansweredStepChangesNothing` check the labels. The ghosts are `fired`, `last`,
   `answer` and `prev`. A mutant is `quint/mutants/<ticket>-<slug>.patch`. Top-level
   actions carry `WalkStep`'s names (`crates/libpachinko/tests/queue/walk.rs`) in lower
   camel case. The gate is `just check-quint`, the verify recipe is `just verify-quint`,
   and the trace fixtures live in `quint/traces/`.
4. **One action per cascade, and every step is total.** A pull with its `HoldRecord`
   steps is one action. A lease's end with its `Freed` rules is one action. A publish
   with the revival it causes is one action. A step that no rule answers changes
   nothing and leaves `fired` empty; from QM09, `advance` and a `tick` with nothing due
   move only the clock. No guard and no effect on the state reads a ghost.
5. **The domains are a ruling.** `pachinko_walk` has the walk's domains and
   configuration: 2 publishers, 3 consumers, 3 pockets, 3 record keys, ranks 0 to 3,
   pull limits -1 to 3 (-1 and 0 until QM05), `max_pull_batch` 2 and
   `max_consecutive_expiries` 2. A ticket
   that cannot verify at these inside the CI job's timeout stops and asks. It does not
   shrink a domain or drop an instance. QM03 sets each instance's `--max-steps`; a
   later ticket may raise it and never lowers it.
6. **Verified means this.** From QM03 on, `just verify-quint` shows all of it. `Canary`
   is violated on every instance. Every property passes on every instance, each named
   on the command line. Every rule the ticket owns has its witness reached. Every
   mutant the ticket lists typechecks and is caught by the one property it names, which
   may be any property the recipe checks, and which the unchanged model's pass on that
   instance shows to hold at the same bound. Each check fails closed: zero instances, a
   witness not reached, a patch that does not apply, a mutant that survives, a mutant
   caught by another property, and an error or a deadlock read as a catch are all
   failures. QM02 shows the same by hand for one witness and one mutant. An owned
   invariant that no listed mutant aims at is reported in the hand-back as checked and
   not mutation-tested.
7. **No clock before QM09.** QM02 to QM08 add no `now`, no timestamp field and no TTL.
   While the model has no clock, a specification change that only says when something
   is due changes nothing in the model, as long as the untimed lapse still covers it.
8. **What the model lacks is written down.** A behaviour the Allium allows and the
   model does not yet have is one line in the model's header comment, under "Not yet
   modelled", naming the ticket that adds it. That ticket deletes the line. A property
   that would fail only because of such a gap carries the gap as a named exception, and
   the same ticket removes the exception. A property is transcribed whole, conditions
   included, even where a condition is always true so far.
9. **Quint runs through the recipe.** Every Quint command is `just quint <args>`, run
   from the repository's root, never a bare `quint` on `PATH`. A claim about the CLI's
   behaviour is checked by running the pinned CLI and quoting its output, never from
   memory or from a page.
10. **The network is named, and the checker is the pinned one.** `just initialize`,
    `just install-quint`, `just install-apalache` and `just install-quint-evaluator`
    reach the network, and each is a named, authorised step in the ticket that runs it
    (`tickets/CONVENTIONS.md` §11, "Network"). `just check` reaches none. No step lets
    Quint download anything itself. Before any `verify` run by hand, show that nothing
    is listening on `localhost:8822`; never pass a `--server-endpoint` other than
    `verify-quint`'s own `localhost:<free port>`; never run a `verify`, or any other
    `just quint` command that needs the evaluator, while `just install-apalache` or
    `just install-quint-evaluator` runs; and never run a `verify` by hand while another
    worktree runs one by hand. `just verify-quint` picks and probes a free port of its
    own for each run (QM03, ruling 6). A `verify` talks to an Apalache server over the
    loopback interface, so a network denial used as evidence for a `verify` denies the
    external network and allows loopback, and its negative controls are §11's two `curl`
    commands.
11. **One change carries the model and what depends on it.** A change to
    `quint/pachinko.qnt` re-cuts every mutant patch it breaks, keeping the mutation and
    the property it names, and runs `just verify-quint` once QM03 has landed that recipe.
    Once `quint/traces/` exists it also regenerates the fixtures, before any gate runs,
    because `just check-quint` then compares the model's hash, and keeps both replays
    green: the Rust test in `just test` and, once QM12 has landed, `just python-double`. A
    field or a step the model gains is either mapped in each replay or added to that
    replay's list of what it does not compare, naming the ticket that will map it. A step
    on a replay's list ends that replay of every trace that holds it, so a ticket lists a
    step only with the maintainer's answer on which ticket maps it. The patches, the
    fixtures, their generator and the replays are in the Files touched of every ticket
    that changes the model, and the hand-back lists each patch re-cut. A change to
    `docs/specs/pachinko.allium` that touches a modelled rule, invariant or guarantee
    updates the model in the same change, runs `just check-quint`, and runs
    `just verify-quint` if the recipe exists.
12. **Files.** Edit only the files the ticket lists, plus its own `status:` line and
    hand-back notes. A shared file is listed as `shared, own lines`. A change needed
    elsewhere is handed back, not made (`tickets/CONVENTIONS.md` §11). Scratch goes in
    `ai_tmp/<ticket>/` and is never committed.
13. **Evidence, and the series base.** Each quoted output is headed by the commit it ran
    at and shows its exit status. A check that passes by printing nothing follows its
    positive control (`tickets/CONVENTIONS.md` §11, "Quoted evidence names its commit"
    and "Checks fail closed"). Where §11 says `main`, read the series base the
    maintainer named: for the worktree's start, for the closing fetch and merge, and
    for the evidence quoted afterwards. Pushing and opening a pull request are
    separately authorised.

## Adversarial review

This ticket runs `tickets/CONVENTIONS.md` §14 at each checkpoint it marks: its phases,
its two lenses, its two rounds at most, its scope guard and its record. These deltas
apply, and every ticket of the series carries them word for word.

- **Reviewer.** Codex, Sol, which is `codex exec -m gpt-6.2-sol`. The maintainer named
  Sol for this series on 2026-11-25, in place of the model §14 prints. Confirm
  `codex exec --help` on the day, as §14 asks. Fall back to a fresh-context
  `claude-opus-5-5` subagent only if `codex` is not on `PATH`, and say so in the
  hand-back notes.
- **A usage limit is not a clean review.** If a Codex log ends in a usage-limit error,
  the lens is incomplete. Stop and ask the maintainer whether to wait or to use the
  fallback. Never record it as "no findings".
- **Command.** Run this from the worktree, once per lens:

  ```sh
  dir="$PWD/ai_tmp/review/<id>-<n>"
  mkdir -p "$dir"
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
    -o "$dir/last-<lens>.md" "<brief>" \
    < /dev/null >| "$dir/log-<lens>.txt" 2>&1 &
  pid=$!
  wait "$pid"
  echo "exit $?"
  ```

  `<id>` is the ticket id, `<n>` the checkpoint's number, and `<lens>` the lens. A
  second round uses `<lens>-2` in all three names. `< /dev/null` closes stdin; without
  it the run waits forever. `-o` holds only the last message. `>|` is for a shell with
  `noclobber`. Under `-s read-only` Codex cannot write files, so the brief tells it to
  put its complete findings in its final message, and the runner copies
  `last-<lens>.md` to `findings-<lens>.md` under a first line `Source: last-message`.
  If §14 on the ticket's base already prints a command that redirects stdin from
  `/dev/null`, use §14's, with Sol's model.
- **Completion.** A lens is complete when its process, followed by the process id the
  command captured, has exited 0 and `last-<lens>.md` is not empty. Never wait on a
  file name or a `pgrep` pattern, which can match a run in another worktree. A lens
  that exits non-zero or leaves an empty file runs again, once; a second failure stops
  the ticket.
- **Lenses.** `conformance` and `breakage`, as §14 defines them. A checkpoint marked
  "with a design lens" adds a third reviewer, `design`: does the model say what the
  Allium says, is anything the Allium allows missing without being listed under "Not
  yet modelled", and could a property hold for a reason other than the one claimed.
- **Brief.** It gives the ticket's path, `tickets/CONVENTIONS.md`,
  `docs/specs/pachinko.allium`, the checkpoint's questions, and the artefact. At a plan
  checkpoint the artefact is the plan file. At a checkpoint on a model or a recipe it
  is the files the ticket names there, with the output of the controls run so far. At
  a diff checkpoint it is `git diff "$base"...HEAD` plus the uncommitted changes.
  `base` is the commit step 1 records. The brief never gives the author's reasoning or
  the hand-back's conclusions.
- **Triage and apply.** Separate fresh subagents check each finding by a command or a
  read and write `ai_tmp/review/<id>-<n>/verdicts.md`. They apply valid fixes one
  writer at a time. Before the lead runs `just check` or `just verify-quint`, it
  confirms every writer has stopped.
- **After the last checkpoint.** A merge or a rebase onto the series base, or a fix made
  after the last checkpoint, as after a red CI run, that changes a file under the
  ticket's Files touched was not reviewed. The agent shows that diff
  at the push stop and asks whether the last checkpoint runs over it first.
- **Network.** Each checkpoint authorises its model call (§11, "Network").

`<id>` is `QM21`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm21/plan.md`, with a design lens: step 3, before the
  **Stop** on the design and before any tracked file changes.
- Checkpoint 2, the diff, with a design lens: step 8, before the final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/pachinko.qnt` | shared, own lines | Created by QM02. The header's lines on the start; `emptyInit` and `startReached`; `pachinko_joined` |
| `quint/verify.txt` | shared, own lines | Created by QM03. One line, `pachinko_joined max-steps=<n>`, written after the **Stop**; a `pachinko_joined pass-shards=<n>` line only if the ruled bound needs more than one shard; the comment's sentence on the instances |
| `.github/workflows/ci.yml` | shared, own lines | Created before the series; the matrix list is QM18's. One entry for each part of `pachinko_joined`, and nothing else |
| `quint/mutants/*.patch` | shared, own lines | Each patch the model's change breaks, re-cut with its mutation and its named property kept (shared rule 11). None is expected: QM20 re-cut the one hunk at an instance's foot with a start-constant line in it |
| `scripts/verify-quint.sh`, `scripts/verify-quint-model.py` | shared, own lines | Only if design point 4's `not-reached` line is ruled here: the line's kind, its static checks, the witnesses part's two outcomes, the receipt's line, the join's count, and the header's sentences. Or the alternative of design point 3, if ruled |
| `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines | Created by QM10, and the last by QM12, so absent when this ticket runs before them. If the tree holds them: the fixtures regenerated by `just quint-traces`, never by hand, before any gate runs, since the model's bytes change; nothing else (shared rule 11) |
| `docs/decisions/0022-*.md` | shared, own lines | Decision 0022: the paragraph "Two starts"; the second instance under "Where it lives"; the second line of `quint/verify.txt` under "The recipe"; the line under "Consequences" on where the model starts; in "It is bounds, not proof", which start the pass it speaks of has, and the seven cases with their counted depths from the joined start and which of them the ruled bound reaches; the `not-reached` line if ruled here |
| `docs/reference/configuration.md`, `docs/reference/commands.md`, `docs/reference/quality-gates.md`, `docs/how-to/develop-locally.md`, `docs/how-to/work-with-the-specs.md`, `docs/project/repository-map.md` | shared, own lines | Each sentence that says the model has one instance, `pachinko_walk`, or gives the format of `quint/verify.txt` or the list of the `quint` jobs, where the change makes it false. Step 2 lists them |
| `tickets/T45-drop-joining.md` | shared, own lines | Only while it is `todo`: in step 6's paragraph "The Quint model" and its row of Files touched, what T45 removes of QM20 and of this ticket, what it does with a patch whose instance is gone, and that it recomputes each `not-reached` line that names another instance (design point 8) |
| `.scratch/quint-model/README.md` | shared, own lines | This ticket's row in the index and in "What each ticket delivers"; `pachinko_joined`, `emptyInit` and `startReached` in "Names every ticket uses"; the design points this ticket settles; T45's row in "The T tickets that touch the model". Only as the **Stop** ruled them (design point 4): the words of shared rule 6, if the `not-reached` line is ruled here; QM06's row in the index, the graph under "Dependencies" and its line on QM06, if a follow-up ticket carries the line and so joins QM06's blocking edges |
| `.scratch/quint-model/QM06-ack-nack-renew-lease-end.md`, `QM07-deferral.md`, `QM08-untimed-lapse-and-parking.md`, `QM09-clock-timestamps-decay.md`, `QM10-rust-replay.md` | shared, own lines | Only where the ticket is still `todo`: the sentences design points 7 and 8 name, each listed in the hand-back. In QM06, its `depends_on` line too, only if the **Stop** added a follow-up ticket to its blocking edges (design point 4) |
| `.scratch/quint-model/QM06-*.md` to `QM13-*.md`, `QM22-two-lease-mutant.md` | shared, own lines | Only if the `not-reached` line is ruled here, and only where the ticket is still `todo`: shared rule 6 in the ticket's own copy, in the words the **Stop** ruled, and no other line of that section (design point 4) |
| `.scratch/quint-model/QM21-joined-instance.md` | ticket | `status:` and the hand-back notes |

## Steps

1. **Worktree and baseline.** Create the worktree on this ticket's branch from the
   series base the maintainer names, once every ticket in `depends_on` has merged there,
   and record the base's full commit id as `base`. `git ls-files .scratch/quint-model/`
   must list the README and this ticket. Run `just initialize` (network, authorised).
   Run `just check` on the untouched worktree and quote its last line, headed by the
   commit. Show that nothing listens on `localhost:8822`, with the port probe and its
   positive control from Verification, and run `just verify-quint` on the untouched
   worktree. Quote its closing lines, its exit status and its time, and each run's and
   each part's seconds as the recipe prints them. Quote from QM19's hand-back, "In CI",
   the duration of each job of the `quint` split at the base. Those are the baseline for claims 12 and G.
2. **Read, compare, probe, time, and plan.** Read everything under "Read these". No
   tracked file changes in this step.
   - If the Allium at `base` has no `PublisherJoins`, T45 has landed: **stop** and
     report that this ticket has nothing left to do.
   - Read what QM15 to QM19 landed: the parts, how a part is named for an instance,
     where the matrix lists them, what the join asks of an instance, and the time QM18
     sets for a job (its "Design proposed", "Timeouts and head-room"). The plan names
     `pachinko_joined`'s parts, its lines in `quint/verify.txt` and its entries in the
     matrix list. Where what landed differs from the Context's summary, the plan says
     what moves.
   - Compare each definition "Read these" names with the model at `base`. Where QM20's
     hand-back records a ruling that changed a name or a definition, the plan follows
     it. Count the instances, the witnesses, the properties and the patches, and name
     the ticket behind any difference from 1, 12, 40 and 19.
   - Recompute, from the guards at `base`, every step count this ticket gives: the seven
     cases from each start, and each witness's depth from each start.
   - Copy `quint/` to a scratch directory under `ai_tmp/qm21/` and write the change of
     step 5 on the copy. Repeat claim B there, quoting each output and exit status.
   - Then, with port 8822 shown free before each `verify` by hand and one run at a time:
     claim D, at 3 steps and at 2; claim E; and claim G, the pass on `pachinko_joined`
     at 4, 5 and 6, each alone, then the twelve witnesses at the bound the plan
     proposes. Quote each run's result line, exit status and seconds. Time one property
     alone first, so that a pass that will not end is seen early.
   - Claim K: run the landed recipe on the scratch directory, which it takes as its
     argument, with `pachinko_joined`'s bound line and no patch that names it. Quote its
     closing lines and its exit status.
   - From the measured times and the CI ratios of the Context, estimate each job this
     ticket adds, with setup.
   - List the handbook sentences the change makes false, with `rg -n
     'pachinko_walk|verify\.txt|every instance|empty deployment|quint-part' docs`.

   Write `ai_tmp/qm21/plan.md` with: the base's differences; every recomputed count; the
   definitions as they will read; each probe's output; the measured times beside design
   point 6's estimates, and each new job's estimate beside QM18's line; each patch at
   the base the change breaks; and the sentences of decision 0022, the handbook, T45 and
   the later tickets that change.
3. **Adversarial review** (checkpoint 1: `conformance`, `breakage` and `design`, over
   `ai_tmp/qm21/plan.md` with the probes' output, before any tracked file changes;
   `tickets/CONVENTIONS.md` §14). Questions:
   - Is the seeded state exactly the state the three joins reach from the empty
     deployment: the same sets, the same counter, and nothing else? Would the run of
     claim D fail if it were not?
   - Does any guard, effect or property read a start constant, `startDeployment`,
     `emptyInit` or `startReached`?
   - Is anything checked on `pachinko_walk` at the base no longer checked there? Is any
     earlier mutant caught for another reason, or at another depth, than before?
   - Name a trace from the empty start, within `pachinko_walk`'s bound, that no trace
     from the seed stands for. Is it still checked?
   - Does decision 0022's new paragraph claim more than a pass from the seed shows?
   - Could the pass on `pachinko_joined` hold because a premise is never satisfied
     there, where it is satisfied from the empty start?
   - Is each count from the seed the shortest?
   - Does the join count every part of `pachinko_joined`, and would a leg missing from
     the matrix list turn `quint` red?
   - What does QM06 meet at its first `just verify-quint`, with the `not-reached` line
     and without it?
4. **Stop, then red.** **Stop** for the maintainer's ruling on "Design proposed", with
   the checkpoint's findings, the probes and the times of step 2, measured on the landed
   recipe. Record each ruling. Nothing tracked changes before it. If the estimate for
   any job is over 15 of its 20 minutes, the question says so and asks; do not shrink a
   domain, lower a bound, drop a run or raise a timeout. The question on design point 4
   carries two things with the `not-reached` line: the words of shared rule 6 if the
   line is ruled, and, if a follow-up ticket carries the line, that ticket as a further
   blocking edge of QM06. Record each answer in the maintainer's words.

   Then the red run, on the unchanged model. Add the line `pachinko_joined
   max-steps=<n>` to `quint/verify.txt` at the ruled bound, and nothing else. Run `just
   verify-quint`. It must fail before any `verify`, on a line of `quint/verify.txt` that
   names a module the model does not have; at `8ce53e2` the words are "names
   pachinko_joined, which the model does not have". Quote the line and the exit status.
5. **Green: the second instance.** In `quint/pachinko.qnt`: `emptyInit` and
   `startReached`; `pachinko_joined`, equal to `pachinko_walk` but for its name and the
   two start constants; the header's lines on the start. Re-cut each patch the change
   breaks, keeping its mutation and its named property, and list each in the hand-back.
   Add `pachinko_joined`'s parts to the matrix list in `.github/workflows/ci.yml`. `just
   check-quint` passes. With port 8822 shown free, `just verify-quint` passes: quote
   `Canary` violated on each instance, the properties holding on each at its bound,
   every witness reached on each, and every earlier mutant caught. Quote the time beside
   step 1's, part by part, and each new job's estimate beside QM18's line (claim 12).
   Then the runs by hand of Verification: the seed reached at 3 and not at 2.
6. **The `not-reached` line**, only if design point 4 ruled it here. Red first, each on
   a scratch directory given to `just verify-quint` as its argument, with the output and
   exit status quoted: a witness that an instance cannot reach and no line, which fails
   as today; a line for a witness that is reached, which must fail; a line for a witness
   on every instance, which must fail before any run; a line naming a witness or an
   instance the model does not have, which must fail; and a receipt that records a
   witness as not reached with no such line in the bounds, which the join must refuse.
   Then green: the line for the unreachable witness alone, which passes and prints the
   witness as not reached on that instance. `quint/verify.txt` gains no such line here.
7. **Words.** Decision 0022, as design point 9 has it and as the ruling changed it. The
   handbook sentences step 2 listed, with the `review-docs` skill. T45's paragraph and
   row, if T45 is `todo`. The README's rows. The sentences of QM06 to QM10 that design
   points 7 and 8 name, where each is `todo`, listed in the hand-back. Then what the
   **Stop** ruled on design point 4, and nothing it did not rule: if a follow-up ticket
   carries the line, QM06's `depends_on` line with that ticket added, and QM06's row in
   the README's index, the graph and its line on QM06; and, if
   the `not-reached` line is ruled here, shared rule 6 in the README and in the copy of
   each ticket still `todo`, in the ruled words, each file listed in the hand-back. Run
   `rg -n 'witness not reached|has its witness reached' .scratch/quint-model` before
   and after, and quote both, so that no copy is left behind. Run `just check-docs`.
8. **Adversarial review** (checkpoint 2: `conformance`, `breakage` and `design`, over
   `git diff "$base"...HEAD` plus the uncommitted changes, with the output of steps 2
   and 4 to 6, before the final commit; `tickets/CONVENTIONS.md` §14). Questions:
   - Do the two instance modules differ in anything but the name and the two start
     constants? Is every domain of each the walk's?
   - Is `pachinko_walk` the base's, byte for byte, and its bound 6, as at the base?
   - Does `step` still offer each join for every publisher and consumer, whatever the
     start, so that a join by a party that has joined is taken and refused?
   - Could Verification pass with the seed not reachable, with `startReached` observed
     for another reason, or with a server on port 8822 the run did not start?
   - Does decision 0022 say what is by reading, what one run showed, and what no gate
     repeats? Does it give each of the seven cases its depth from the joined start as
     counted, and say which of them the ruled bound reaches? Does it claim that a fault
     is shown from the joined start, which nothing here shows? Does any page still say
     the model has one instance or one start?
   - Does the matrix list hold exactly the parts the bounds give `pachinko_joined`, and
     does a part missing from it fail the join? Is the rest of the list the base's,
     entry for entry?
   - Does T45's text now say what it removes, and does any later ticket still ask
     `pachinko_walk` for a depth the ruling gave to `pachinko_joined`?
   - Does QM06's front matter name QM22, as ruled on 2026-12-03, and what the **Stop**
     added, and nothing else? Can QM06 still be picked up before the ticket that carries
     the `not-reached` line?
   - If step 6 ran: can a `not-reached` line hide a rule that no instance reaches, or
     one that an instance stopped reaching? Does shared rule 6 read the same, in the
     ruled words, in the README and in every ticket still `todo`?
9. **Commit, hand back, and the jobs in CI.** Commit the work. Rerun Verification and
   quote it, headed by the full commit id. Set `status: done` here and in
   `.scratch/quint-model/README.md`, write the hand-back notes, and commit the record.
   Then run `just check` once more, on the record's commit, and show its last line and
   an empty `git status --short`. If it fails, fix the notes, commit again and run it
   again; never amend the work's commit. Before asking to push, fetch (network,
   authorised), merge or rebase onto the series base, rerun `just check` and
   Verification, and requote both (`tickets/CONVENTIONS.md` §11, "Green"; shared rule
   13). If the merge or rebase changed a file under Files touched, checkpoint 2 did not
   see that change: show its diff at the stop and ask whether it is reviewed before the
   push. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions"). Once a push is
   authorised and CI has run, record under "In CI" the run's URL, the commit it tested,
   and the duration of each job of the `quint` split, the new ones named. If any job took over 15 of
   its 20 minutes, **stop** and ask before anything merges.

## Acceptance criteria

- `just check-quint` is green, quoted.
- Step 2's probes are quoted with their exit statuses, and each of claims 12, B, D, E,
  F, G, I and K has its outcome recorded.
- The ruling of 2026-12-03 on two starts is quoted in the maintainer's words. Each
  design point has its ruling recorded, and the commit that adds `pachinko_joined`'s
  line to `quint/verify.txt` comes after it.
- Step 4's red run is quoted: the recipe's refusal of a bound for a module the model
  lacks.
- `just verify-quint` is green, quoted: two instances; `Canary` violated on each; every
  property holding on each at its bound; every witness reached on each; every earlier
  mutant caught by its property on the instance it names.
- The seed's reachability is shown by hand: `startReached` observed from `emptyInit` on
  `pachinko_joined` at 3 steps, and not observed at 2. Both quoted.
- The two instance modules differ in their name and the two start constants and in
  nothing else, shown by the diff Verification prints and by its comparison of the two
  modules with those three lines set aside. The start constants are the ruled seed's,
  line for line.
- Nothing is lowered, raised or shrunk: `pachinko_walk`'s module is the base's, byte for
  byte, and its bound is 6, at the base and at this ticket's commit. Quoted.
- No rule, guard, effect, witness or property differs from the base, shown by the diff
  of the model, which adds `emptyInit`, `startReached`, the header's lines and the
  instance and removes nothing.
- The matrix list names each part the bounds give `pachinko_joined`, and is otherwise
  the base's, whole and in order, shown by Verification's comparison of the whole list.
  Each new job's time is quoted: the estimate before the push, and the duration in CI
  once a push is authorised, each beside QM18's line, and the hand-back says which
  figures are of CI and which of another machine.
- Decision 0022 has the paragraph "Two starts" and the other lines of design point 9,
  gives each of the seven cases its depth from the joined start as counted and says
  which of them the ruled bound reaches, claims no fault shown from the joined start,
  and no page of the handbook says the model has one instance or one start.
- T45, where it is `todo`, says what it removes of QM20 and of this ticket, and that it
  recomputes each `not-reached` line that names another instance. The hand-back lists
  each sentence changed in a later ticket and each patch re-cut.
- If step 6 ran, its five red controls and its green are quoted, and shared rule 6 reads
  in the ruled words in the README and in every ticket still `todo`, shown by step 7's
  two searches.
- QM06's `depends_on` still names QM22, as ruled on 2026-12-03. If the **Stop** gave
  the `not-reached` line to a follow-up ticket, the maintainer's answer is quoted, and
  QM06's `depends_on` and the README's index and graph name that ticket too; neither
  changed before the ruling.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and `git
  status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with `base` set to the
commit step 1 recorded. `set -eu` stops it at the first command that fails. No other
worktree may verify while it runs.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
mkdir -p ai_tmp/qm21
ci=.github/workflows/ci.yml
walk=$(sed -n 's/^pachinko_walk max-steps=//p' quint/verify.txt)
joined=$(sed -n 's/^pachinko_joined max-steps=//p' quint/verify.txt)
test -n "$walk"
test -n "$joined"

# The two definitions and the instance. grep -c exits 1 on a count of 0.
for name in 'action emptyInit' 'val startReached' '^module pachinko_joined {'; do
  grep -c -e "$name" quint/pachinko.qnt
done

# The two instances differ in their name and the two start constants, and in nothing
# else. Each module holds each start constant once: the empty sets in pachinko_walk,
# and in pachinko_joined the seed as design point 1 recommends it.
sed -n '/^module pachinko_walk {/,/^}/p' quint/pachinko.qnt >| ai_tmp/qm21/walk.txt
sed -n '/^module pachinko_joined {/,/^}/p' quint/pachinko.qnt >| ai_tmp/qm21/joined.txt
test -s ai_tmp/qm21/walk.txt
test -s ai_tmp/qm21/joined.txt
if diff ai_tmp/qm21/walk.txt ai_tmp/qm21/joined.txt >| ai_tmp/qm21/instances.diff; then exit 1; else test "$?" -eq 1; fi
cat ai_tmp/qm21/instances.diff
for f in ai_tmp/qm21/walk.txt ai_tmp/qm21/joined.txt; do
  test "$(grep -c -E '^ +start(Publishers|Consumers) = ' "$f")" -eq 2
done
grep -c -E '^ +startPublishers = Set\(\),?$' ai_tmp/qm21/walk.txt
grep -c -E '^ +startConsumers = Set\(\),?$' ai_tmp/qm21/walk.txt
grep -c -E '^ +startPublishers = Set\("p0"\),?$' ai_tmp/qm21/joined.txt
grep -c -E '^ +startConsumers = Set\("c0", "c1"\),?$' ai_tmp/qm21/joined.txt
# With the name and those two lines set aside, the two modules are one text.
rest() {
  sed -E -e '1s/^module pachinko_[a-z0-9_]+ \{$/module pachinko_any {/' \
    -e '/^ +start(Publishers|Consumers) = /d' "$1"
}
rest ai_tmp/qm21/walk.txt >| ai_tmp/qm21/walk.rest
rest ai_tmp/qm21/joined.txt >| ai_tmp/qm21/joined.rest
grep -c -Fx 'module pachinko_any {' ai_tmp/qm21/walk.rest
grep -c -F 'publisherIds = ' ai_tmp/qm21/walk.rest
cmp ai_tmp/qm21/walk.rest ai_tmp/qm21/joined.rest

# pachinko_walk is the base's, and its bound is 6, at the base and here.
git show "$base:quint/pachinko.qnt" | sed -n '/^module pachinko_walk {/,/^}/p' >| ai_tmp/qm21/walk.base.txt
test -s ai_tmp/qm21/walk.base.txt
diff ai_tmp/qm21/walk.base.txt ai_tmp/qm21/walk.txt
walk_base=$(git show "$base:quint/verify.txt" | sed -n 's/^pachinko_walk max-steps=//p')
test "$walk_base" -eq 6
test "$walk" -eq 6

# No patch names the new instance yet.
patches=$(ls quint/mutants/*.patch | wc -l | tr -d ' ')
grep -c -Fx '# instance: pachinko_walk' quint/mutants/*.patch | grep -c ':1$'
if grep -l -Fx '# instance: pachinko_joined' quint/mutants/*.patch; then exit 1; else test "$?" -eq 1; fi

# CI's matrix is the parts, whole: every part the bounds and the patches give the two
# instances, once, in the recipe's order, and nothing else. That order is each
# instance's pass shards and its witnesses, then each instance's mutants parts; an
# instance that no patch names has none, so pachinko_joined has none here.
# The matrix axis of quint-part: each entry of its `part:` list, whole, in order.
matrix_parts() {
    awk '
        $0 == "  quint-part:" { p = 1; next }
        p && /^  [a-z]/ { exit }
        p && /^ *#/ { next }
        p && /^ *part: *$/ { l = 1; next }
        l && /^ *- / { sub(/^ *- */, ""); sub(/ *$/, ""); print; next }
        l { exit }
    ' "$1"
}
# shards <instance> <key>: that count of quint/verify.txt, 1 when the line is absent.
shards() {
  c=$(sed -n "s/^$1 $2=\([0-9][0-9]*\)\$/\1/p" quint/verify.txt)
  echo "${c:-1}"
}
sed -n 's/^\(pachinko_[a-z0-9_]*\) max-steps=[0-9][0-9]*$/\1/p' quint/verify.txt >| ai_tmp/qm21/instances
printf 'pachinko_walk\npachinko_joined\n' | cmp - ai_tmp/qm21/instances
: >| ai_tmp/qm21/parts.expected
for inst in pachinko_walk pachinko_joined; do
  n=$(shards "$inst" pass-shards)
  k=1
  while test "$k" -le "$n"; do
    echo "$inst.pass-${k}of${n}" >> ai_tmp/qm21/parts.expected
    k=$((k + 1))
  done
  echo "$inst.witnesses" >> ai_tmp/qm21/parts.expected
done
for inst in pachinko_walk pachinko_joined; do
  if grep -q -Fx "# instance: $inst" quint/mutants/*.patch; then
    m=$(shards "$inst" mutant-shards)
    k=1
    while test "$k" -le "$m"; do
      echo "$inst.mutants-${k}of${m}" >> ai_tmp/qm21/parts.expected
      k=$((k + 1))
    done
  fi
done
cat ai_tmp/qm21/parts.expected
matrix_parts "$ci" >| ai_tmp/qm21/parts.matrix
grep -c -Fx pachinko_joined.witnesses ai_tmp/qm21/parts.matrix
grep -c '^pachinko_walk\.mutants-' ai_tmp/qm21/parts.matrix
cmp ai_tmp/qm21/parts.expected ai_tmp/qm21/parts.matrix

just check-quint

# The port probe, as AP01 wrote it. lsof exits 1 when nothing matches.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
port_free() { if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi; }
port_free

# The whole recipe, timed, and what it named.
start=$(date +%s)
just verify-quint >| ai_tmp/qm21/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -n 'timeout-minutes' "$ci"
witnesses=$(grep -c '^  val witness_' quint/pachinko.qnt)
for inst in pachinko_walk pachinko_joined; do
  grep -c -F "verify-quint: $inst: Canary violated" ai_tmp/qm21/verify.log
  test "$(grep -c -E "^verify-quint: $inst: witness_[A-Za-z]+ reached " ai_tmp/qm21/verify.log)" -eq "$witnesses"
done
grep -E "^verify-quint: pachinko_walk: [0-9]+ properties hold for $walk steps[ ,]" ai_tmp/qm21/verify.log
grep -E "^verify-quint: pachinko_joined: [0-9]+ properties hold for $joined steps[ ,]" ai_tmp/qm21/verify.log
test "$(grep -c -E '^verify-quint: [a-z0-9-]+: caught by ' ai_tmp/qm21/verify.log)" -eq "$patches"
grep -E '^verify-quint: quint: verified in [0-9]+ s: 2 instances, ' ai_tmp/qm21/verify.log
if grep -F 'verify-quint: FAILED' ai_tmp/qm21/verify.log; then exit 1; else test "$?" -eq 1; fi

# The seed is reached from the empty start in three steps, and not in two.
reach() {
  FORCE_COLOR=0 just quint verify quint/pachinko.qnt --main=pachinko_joined --init=emptyInit \
    --step=step --max-steps="$1" --verbosity=4 --no-invariant --observation=startReached
}
port_free
reach 3 >| ai_tmp/qm21/reach3.log 2>&1
grep -E '^\[observed\] Observed startReached, which stopped the run \([0-9]+ms\)\.$' ai_tmp/qm21/reach3.log
port_free
if reach 2 >| ai_tmp/qm21/reach2.log 2>&1; then exit 1; else test "$?" -eq 1; fi
grep -E '^\[not observed\] ' ai_tmp/qm21/reach2.log
port_free

just check
status=$(git status --short)
test -z "$status"
```

The red test is the run of `startReached` at 2 steps, which must exit 1 and print the
line for an observation that was not made. Its green is the same command at 3 steps.
`just verify-quint` is the green test for everything else, and step 4 holds its red run.
Each `grep -c` prints a count and fails on zero. The count of `# instance:
pachinko_walk` headers, which must print, is the positive control for the silent search
for a header that names `pachinko_joined`, over the same files. The listener's `lsof`
line is the positive control for the silent `port_free` probes, one before each `verify`
by hand and one after the last. `git status --short` is silent on a clean tree; `git
rev-parse HEAD` and step 9's commit show there was a tree to read.

The two instance modules are compared three ways. The `diff` must find a difference and
is printed for the record. The four `grep -c` lines hold each start constant as written,
and the loop before them holds that a module has no third line that sets one. `rest`
then sets the name and those two lines aside, and `cmp` is silent when the two modules
are otherwise one text: a domain changed, a line added or a line moved fails it,
however many lines the `diff` printed. The two `grep -c` lines over `walk.rest`, which
print, are that `cmp`'s positive control. The seed is the one design point 1 recommends;
a ruling for other members changes the two lines that hold `Set("p0")` and `Set("c0",
"c1")`, and nothing else here. `pachinko_walk`'s bound is 6 at the base and at this
commit: the two tests ask for the number, not for one that is at least the base's.

`matrix_parts` reads the `part:` list of the job `quint-part`, each entry whole and in
order, with comment lines left out, as QM18's Verification reads it. `cmp` compares it
with every part the bounds and the patches give the two instances, `pachinko_walk`'s as
well as `pachinko_joined`'s. So an entry dropped, repeated, misspelt, commented out or
out of order fails, whichever instance it is of, and so does a mutants part for
`pachinko_joined`, which no patch names. The order of the instances is the order of
their lines in `quint/verify.txt`, which the `cmp` over `instances` holds.

Written without being run: every `verify` line above. The recipe's lines are as
`scripts/verify-quint.sh` printed them at `8ce53e2` and as QM16's ticket proposes them:
the line of a whole pass ends `steps, in <N> pass runs`, which the pattern above allows,
and the last line holds the counts. The lines that compare the two modules, read the
matrix and build the list of parts were run on files written for the purpose, not on
the landed ones. They assume that QM20 landed each start constant on a line of its own
in the instance, and that QM18 landed the matrix under the job `quint-part` as a list
`part:`, one entry a line. If what landed prints otherwise, is laid out otherwise or is
called otherwise, correct the lines to it and record each under Departures. The run of
`startReached` at 2 steps explores every trace of two steps from the empty deployment
and is short.

## Hand-back notes

### Base and branch

### Baseline

### Claims

### Design rulings

### Checkpoint 1: the plan

### Checkpoint 2: the diff

### Time budget

### In CI

### Patches re-cut

### Sentences changed in other tickets

### Departures

### Verification

## Open points

- **T45 first.** After T45 the empty start reaches everything the seed reaches, by an
  inference of QM05's reviews that was not run, and T45 deletes every line QM20 and this
  ticket add. The series' third ruling starts the series against today's specification,
  and T45 has seven points of its own open. Option D, T45 before QM06, was not chosen on
  2026-12-03. If T45 lands first all the same, step 2 stops this ticket.
- **Which ticket changes the witness rule.** Design point 4 states it and recommends
  this ticket. What is open is the carrier: QM15 to QM17 own the files and are done, and
  their tickets keep every witness on every instance; QM06 is the first to need the
  change, and its text does not expect the question.
- **QM06's blocking edge.** Ruled on 2026-12-03: QM06's `depends_on` is `[QM05, QM22]`,
  so QM06 starts after this ticket and after QM22. What is left open is the carrier of
  the `not-reached` line. If the **Stop** of step 4 gives it to a follow-up ticket,
  QM06 waits for that ticket as well (design point 4), and this ticket edits QM06's
  front matter only with that ruling.
- **Shared rule 6 and the `not-reached` line.** The line makes an exception to a rule
  every ticket carries. Design point 4 recommends the rule's new words, and the **Stop**
  rules them. The copies in tickets that are `done` are records and stay as they are.
- **The bound before QM22.** Design point 5 sets 5 for the seven cases and for the
  mutant QM22 adds. Until QM22 lands, no trace this ticket owns is deeper than 3, and
  the rule that the bound follows the deepest trace is met only by the two tickets
  together. The alternative, 3 here and 5 in QM22, is put to the same stop.
- **An instance that no patch names.** Claim K. QM16's ticket proposes that such an
  instance has no mutants part, and this ticket lands one. If QM16's stop ruled
  otherwise and the landed recipe refuses it, this ticket and QM22 cannot land apart,
  and the maintainer rules whether QM16's files change or the two tickets merge.
- **Shared rule 5 and a dropped instance.** The rule says a ticket "does not shrink a
  domain or drop an instance", and T45 would drop `pachinko_joined`. Design point 8 asks
  for that ruling in advance. The rule's text is carried word for word by every ticket;
  whether it gains a sentence on the second instance, in the README and in each ticket
  still `todo`, is not settled here.
- **What the seed still does not reach at 6.** QM07's nine-step `OldestFirst` path,
  QM08's `qm08-parking-skipped` and QM09's bound, at 7, 7 and 10 steps from the seed by
  subtraction. A deeper bound on `pachinko_joined`, a bound for each mutant, which QM08
  and QM09 already name as an alternative, or T45 would each move them. Not this
  ticket's.
- **Which start a later instance takes.** QM09's `pachinko_zero_ttl` and T39's instance
  with `new_pocket_first` are each "equal to `pachinko_walk`" but for one value. An
  empty start gives them `pachinko_walk`'s reach, a joined one `pachinko_joined`'s, and
  both doubles their runs. This ticket's leaning, not ruled: a later instance takes the
  joined start alone, since the empty start's own behaviour is checked once, on
  `pachinko_walk`.
- **QM10's fixtures.** QM10 says "`pachinko_walk` is the only instance a fixture comes
  from" and adds `replayInit`. With `pachinko_joined` in the model, a fixture from it
  with `--init=init` needs no `replayInit`. That is QM10's design point; this ticket
  only gives it the instance.
- **Written against the tickets, not the landed recipe.** Claim 12, the parts and jobs
  of design point 6, the `not-reached` line's place in the receipts and the join, and
  Verification's lines for the recipe are written against QM14 to QM19's tickets as they
  were when this one was written, before any was built. Step 2 reads what landed, and
  the plan says what moves.
