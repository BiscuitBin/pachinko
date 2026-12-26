---
id: QM20
title: "The start is two constants, and `pachinko_walk` still starts empty"
status: closed
depends_on: [QM18]
parallel_with: []
branch: ticket/qm20-start-constants
estimated_size: S
---

# QM20: The start is two constants, and `pachinko_walk` still starts empty

## Context

**Closed (2026-12-09), not built.** T45 removed joining (decision 0027) and landed
first, as its answer X1 ruled. The empty start spends no step on a join, so there is no
second start for an instance to set, and the two constants this ticket adds would hold
nothing. QM21 and QM22 are closed with it.

After QM05 the Quint model, `quint/pachinko.qnt`, has twelve rules and one instance,
`pachinko_walk`, whose `init` is the empty deployment: nobody has joined, and there is
no pocket, no record and no lease. `just verify-quint` checks it for 6 steps
(`quint/verify.txt`, the line `pachinko_walk max-steps=6`).

Joining costs the empty start its first steps. A publish needs a publisher that has
joined and a pull a consumer that has, so from the empty start no state within six steps
has two active leases (QM05's hand-back, "Coverage later tickets add"; decision 0022,
"It is bounds, not proof"). On 2026-12-03 the maintainer ruled that the model gets a
second start beside the empty one: `pachinko_walk` keeps its empty start at 6 steps, and
an instance `pachinko_joined` is added beside it. QM21 records that ruling under "Ruled
before this ticket", proposes who has joined in it, `p0`, `c0` and `c1`, and adds the
instance.

This ticket is the change that has to come first, and it changes no behaviour. Today
`init` is one definition that writes the literal `emptyDeployment`, and an instance
cannot bring a start of its own (fact 1 below). So the start becomes something an
instance sets: two constants, and `init` built from them. `pachinko_walk` sets both to
the empty set and starts where it started.

### What the recipe fixes for any second start

Four facts of `scripts/verify-quint.sh` and its helper, `scripts/verify-quint-model.py`,
shape the design below and QM21's. Each was read; the first and the third were also run.
The line numbers are as the two files read at `8ce53e2`, QM05's tip, before QM14 to QM19
rewrote the runner: find each by its content, and step 2 reads each fact again against
what landed.

1. **Every run starts from `init`.** `run_verify` passes `--init=init --step=step`
   whatever the instance (`scripts/verify-quint.sh`, line 418). An instance cannot
   define an `init` of its own beside the one it imports: `just quint typecheck` on a
   scratch copy exited 1 with error `QNT101`, "Conflicting definitions found for name
   'init' in module 'pachinko_joined'" (measured on 2026-12-03 by QM05's builder, on a
   copy of QM05's planned model).
2. **Every witness is run on every instance, at that instance's bound.** The witness
   loop sits inside the instance loop (lines 750 to 825), and the run count is
   `expected=$((i * (2 + w) + m))` (line 854). A witness one instance cannot reach fails
   the recipe. QM08 says the same of a second instance
   (`.scratch/quint-model/QM08-untimed-lapse-and-parking.md`, lines 434 to 439). On the
   sharded recipe the witnesses of an instance are one part, and the join asks for every
   witness of every instance in exactly one receipt (QM16).
3. **An instance holds its import and lower-case helpers only**
   (`scripts/verify-quint-model.py`, `check_instance`, lines 106 to 130), and the lists
   of rules, witnesses and properties are read from `pachinko` alone. A copy of QM05's
   planned model with a second instance passed `lists`: 2 instances, 40 properties, 12
   witnesses.
4. **A mutant names exactly one instance.** A second `# instance:` line fails with "is
   given twice" (`scripts/verify-quint.sh`, line 654), and the mutant runs at that
   instance's bound (lines 829 to 836). A mutant may change the values an instance gives
   its constants, and nothing else outside `pachinko` (`cmd_same`, lines 284 to 301).

### The tickets around this one

Landed before this one, and built on here:

- QM14 reports a server that could not bind as "did not start". QM15 runs the pass as
  shards the helper cuts, behind a partition guard. QM16 adds parts, receipts and the
  join. QM17 runs the mutants as parts, in shards. QM18 gives CI one job per part and
  makes the `quint` job the join.
- QM19 sized QM05's shards from measured times and rebased QM05 onto the sharded recipe.
  So this ticket's base holds QM05's model, 40 properties, 12 witnesses and 19 mutants
  on one instance, and a `quint/verify.txt` with `pachinko_walk`'s bound and its shard
  counts. This ticket changes none of those files' lines.

Added after this one, and not built here:

- QM21 adds `pachinko_joined`, its lines in `quint/verify.txt` and in CI's matrix list,
  `emptyInit` and `startReached` for the run that shows the joined start is reached, and
  decision 0022's paragraph "Two starts".
- QM22 adds the one mutant that names `pachinko_joined`.

Tickets outside this chain that meet this ticket's definitions from here on. Their text
is edited by QM21, not here:

- `tickets/T45-drop-joining.md` removes `PublisherJoins` and `ConsumerJoins` from the
  Allium, and from the model "the two join rules and the two id invariants go, with
  their guards, effects, witnesses and the two join actions" (lines 548 to 549). After
  it the empty start needs no join, and the two constants and the four definitions of
  this ticket have nothing left to hold: T45 deletes them, and `init` is the empty
  deployment again.
- `tickets/T47-start-rule-and-config-bounds.md` states the start as a rule of the Allium
  and makes `init` its transcription (line 297, and lines 413 to 417). It finds
  `startDeployment` where it expects the empty deployment.
- QM10 plans a joined start for its fixtures: "the model gains `replayInit`, the state
  `init` reaches after `publisherJoins("p0")`, `consumerJoins("c0")` and
  `consumerJoins("c1")`", and "It is built from `init`'s state through the same
  definitions the two join actions use, never as a second literal"
  (`.scratch/quint-model/QM10-rust-replay.md`, lines 234 to 243). Design point 1 builds
  the start that way, so QM10 needs no second pair of definitions.
- QM09's `pachinko_zero_ttl` and T39's instance with `new_pocket_first` each copy
  `pachinko_walk`, start constants included.
- QM13 checks an inductive invariant's start "from the ordinary `init`"
  (`.scratch/quint-model/QM13-inductive-exclusivity.md`, lines 66 to 67). On
  `pachinko_walk` that is still the Allium's start.

### Figures, and where each comes from

| Figure | Kind | Source |
| --- | --- | --- |
| QM05's recipe at its work's commit, `5aba6f6`, before the recipe was sharded: 1 instance, 40 properties, 12 witnesses, 19 mutants, 33 runs, 1172 s; the pass 696 s; `Canary` 16 s | measured once, on one arm64 Mac | QM05's hand-back, "Verification" |
| The same model on the sharded recipe: the runs, the parts and each part's seconds | measured | QM19's hand-back; step 1 measures it again as this ticket's baseline |
| A copy of QM05's planned model with the two start constants passed `just quint typecheck` and the helper's `lists`, and `same` accepted a copy that changed one start constant's value | run on 2026-12-03 by QM05's builder; no `verify` was run on it | claims A and B repeat it on the base |
| Of QM05's nineteen patches, one no longer applied to that copy: `qm05-zero-pull-batch` | `git apply --check`, the same day, on the planned model | step 2 repeats it on the base |

Read these:

- `.scratch/quint-model/README.md`, whole. "Design fixed before QM01", shared rules 3 to
  6, 8 and 11, and "The T tickets that touch the model".
- Decision 0022 under `docs/decisions/`: "Where it lives", "What 'verified' means", "The
  recipe", and under "Consequences" the line "The model starts from an empty
  deployment".
- `quint/pachinko.qnt` at the base: the header, the constants, `emptyDeployment`,
  `init`, `publisherJoins`, `consumerJoins`, `publisherHasJoined`, `consumerHasJoined`,
  `step`, `effect_PublisherJoins`, `effect_ConsumerJoins`, `Canary`, and the instance at
  the foot.
- `scripts/verify-quint.sh`, its header, and `scripts/verify-quint-model.py`, whole.
- `quint/verify.txt`, and the header of every patch under `quint/mutants/`.
- `docs/specs/pachinko.allium` at the base: `PublisherJoins` and `ConsumerJoins` (lines
  306 to 316 at `8ce53e2`).
- `.scratch/quint-model/QM16-parts-receipts-join.md` and
  `QM19-shard-qm05-and-rebase.md`: the Goal and the hand-back of each, for what the
  recipe prints and which lines carry a time or a port.
- `.scratch/quint-model/QM10-rust-replay.md`, "How a trace starts where the walk
  starts".
- `tickets/T45-drop-joining.md`, step 6's paragraph "The Quint model";
  `tickets/T47-start-rule-and-config-bounds.md`, the same place.
- `.scratch/quint-model/QM04-publish.md`, the hand-back's lines on what shows that
  `init` is the empty deployment (lines 1514 to 1517).
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`quint/pachinko.qnt` states its start through two constants, `startPublishers` and
`startConsumers`: the parties that have joined at the start. `init` starts from
`startDeployment`, which is built from the empty deployment through the two definitions
the join actions now write with. `pachinko_walk` sets both constants to the empty set,
so its start is the empty deployment, state and ghosts, as at the base.

Nothing else moves. The model has one instance, the same 40 properties, 12 witnesses and
19 mutants. `just verify-quint` prints the same counts as at the base and, once each
time and port is masked, the same lines. Each patch the change breaks is re-cut with its
mutation and its property kept.

At the end a reader runs `just verify-quint` and sees the base's counts, and runs
Verification, which compares the recipe's lines with the baseline's and the `[State 0]`
of a `Canary` run with the base's.

### Owns

| Kind | Names |
| --- | --- |
| Rules, invariants, guarantees | none |
| Instances, witnesses, mutants, lines of `quint/verify.txt` | none |
| Definitions, none of them a property | `startPublishers`, `startConsumers`, `withPublisher`, `withConsumer`, `joinedDeployment`, `startDeployment` |
| Extended, not owned | `init`, which starts from `startDeployment`; `publisherJoins` and `consumerJoins`, QM04's, which write through `withPublisher` and `withConsumer` and say what they said; `pachinko_walk`, which gains the two constants, each the empty set |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** that opens
step 4, and the hand-back records each ruling. After that the builder does not reopen
them. That the model gets a second start is not one of them: it is ruled (QM21, "Ruled
before this ticket").

1. **A second start is two constants, not a second `init`.** The recipe passes
   `--init=init` for every instance, and an instance cannot define one (Context, fact
   1).
   - Recommended: `pachinko` gains `startPublishers` and `startConsumers`, the parties
     that have joined at the start. `init` starts from `startDeployment`, which is
     `joinedDeployment(startPublishers, startConsumers)`. `pachinko_walk` sets both to
     the empty set, and its start is the empty deployment as before. QM21's
     `pachinko_joined` will set them, to `Set("p0")` and `Set("c0", "c1")` as QM21
     proposes, and differ in nothing else.
   - The start is built, not written a second time. `withPublisher(s, publisher)` and
     `withConsumer(s, consumer)` are what the two join actions write, moved into two
     definitions the actions now call. `joinedDeployment(publishers, consumers)` folds
     them over the empty deployment. So a joined start is not a second literal, which is
     what QM10 asks of `replayInit`. `effect_PublisherJoins` and `effect_ConsumerJoins`
     are unchanged and read neither definition, so they still check the write apart from
     the action.
   - `init` writes the ghosts as it does today: `fired` empty, `last` as `StepInit`,
     `answer` as `NoAnswer`, and `prev` equal to the state, which is now
     `startDeployment` in both places.
   - Alternative: a start action under another name in the instance, and a key in
     `quint/verify.txt` that gives an instance its `--init`. A scratch copy with such an
     action typechecks. It changes the recipe, and it writes the seed as a literal
     state. If it is ruled, this ticket has no change to make to the model: the key is a
     change to the runner, the parts and the join, and the ticket stops and hands that
     back for a ticket of its own.
   - This is why the change is a ticket of its own. QM05's Non-goals say "No new
     instance module", and its `init` is one definition.
2. **Where the constants sit, and the patches the change breaks.** A patch that edits
   `pachinko_walk`'s constants no longer applies once the lines at the foot change. Of
   QM05's nineteen patches that is one, `qm05-zero-pull-batch`, by `git apply --check`
   on a copy of QM05's planned model; step 2 repeats the check on the base for every
   patch.
   - Recommended: the two start constants are the last two lines of the import list in
     `pachinko_walk`, after `firstPosition`. Once QM21 lands, the two instance modules
     hold the same domain lines, so a hunk at an instance's foot tells them apart only
     if it includes a start-constant line. Cut that way here, `qm05-zero-pull-batch` is
     re-cut once and QM21 does not re-cut it.
   - A patch whose hunk lies wholly inside `pachinko` moves by the lines this ticket
     adds above it and still applies: `git apply` placed QM04's eight patches at an
     offset of 29 lines on QM05's model (QM05's hand-back, "Patches re-cut"). No patch
     at `8ce53e2` edits `init`, `emptyDeployment` or a join action;
     `qm04-unjoined-publisher-opens-pocket`, the one patch about joining, edits
     `guard_PublishIntoNewPocket`, and its hunk lies below both join actions and holds
     no line of either. Read, not run.
   - QM06 and QM07 compare `pachinko_walk` byte for byte with their own base, so they
     are unaffected once this ticket is in that base.
3. **`emptyInit` and `startReached` are QM21's, not this ticket's.** The two names exist
   for one run: from the empty deployment, whatever the constants say, the joined start
   is observed at 3 steps and not at 2. With one instance whose start is empty that run
   shows nothing: `startReached` is true in state 0 from either start, and `emptyInit`
   is `init`. A definition lands with the control that can fail, and that control needs
   `pachinko_joined`. The run is also a proposal QM21 puts to its own stop, with an
   alternative that would give it another shape, so landing the names here would build
   ahead of that ruling.
4. **What shows that the start did not move.** No property notices what a start holds:
   "an entry seeded in both `state` and `prev` would pass them all" (QM04's hand-back,
   lines 1514 to 1517). So a green recipe with the base's counts does not show that
   `pachinko_walk` still starts empty. Three things do, together:
   - By reading, at checkpoint 2: `joinedDeployment` over two empty sets is
     `emptyDeployment`, and `init` writes the ghosts as at the base.
   - By the recipe: every line `just verify-quint` prints at the base is printed after
     the change, once each time and port is masked. That shows the lists, the counts,
     each witness and each mutant's catch are what they were. It does not show the
     start.
   - By one run by hand, before and after: a `verify` of `Canary` alone through
     `pachinko_walk` at 1 step is violated and prints its trace, and the trace's `[State
     0]` is `init`'s state with the four ghosts. The block is saved at the base in step
     1 and must be the same, byte for byte, after the change. Its red control is a
     scratch copy in which `pachinko_walk` sets `startPublishers` to `Set("p0")`: its
     block must differ, and in `p0` alone. It holds the line `publishers: Set("p0")`
     twice, once under `state` and once under `prev`, which are the two places `init`
     seeds, and it is the base's block once both lines are put back to `Set()`. A block
     that differs for another reason, a ghost that moved or a trace cut short, is not
     that control. QM04 rested the same claim on "the one `[State 0]` the checker
     prints". This check was written for this ticket and has not been run.
   - Alternative: reading and the recipe alone. It gives up the one check that can fail
     if the start moves.
5. **The words.** The model's header says "The start is an empty deployment".
   Recommended: it says that the start is `startDeployment`, the empty deployment with
   the parties the instance's two start constants name joined in it, and that
   `pachinko_walk` names none. Decision 0022 and the handbook stay true of a model with
   one instance that starts empty, so this ticket changes neither unless step 2 finds a
   sentence the change makes false. The paragraph "Two starts" is QM21's.

## Claims this ticket checks

Row 12 is the README's. The lettered rows are claims this ticket rests on. The letters
run across QM20 to QM22, which share one list of claims: QM20 holds A, C, J and the half
of B that needs one instance; QM21 holds the rest of B, D, E, G, I, K and the counts of
F; QM22 holds the mutant's half of F, H, L and M. "Typechecked" means `just quint
typecheck`, `just quint parse` and the helper, on a scratch copy of QM05's planned model
on 2026-12-03; no `verify` was run for it.

| # | Claim | Check |
| --- | --- | --- |
| 12 | Every job of `verify-quint` finishes inside the time QM18 sets for a job. This ticket adds no run | steps 1 and 5: each part's seconds before and after |
| A | An instance cannot define `init` beside the one it imports | typechecked: `QNT101`, exit 1. Step 2 repeats it on the base |
| B | With the two start constants and `init` from `startDeployment`, the model typechecks, the helper lists 1 instance and the base's properties and witnesses, and `same` accepts a copy that changes a start constant's value | typechecked, on a copy that also held a second instance. Step 2 repeats it on the base with one instance |
| C | Apalache takes a constant an instance sets to the empty set, and `pachinko_walk`'s runs are what they were | step 2: the canary run and the pass on the scratch copy's `pachinko_walk`, beside step 1's baseline. Not run |
| J | A `verify` of `Canary` alone at 1 step prints `[State 0]` with the state and the four ghosts, the block is the same from one run to the next, and with `startPublishers` set to `Set("p0")` it differs in `p0` alone, in the state's publishers and in `prev`'s | steps 1, 2 and 5. Not run; the form of the trace is as QM03's and QM04's hand-backs quote it |

A failure of A or B changes design point 1: stop and bring the alternative. A failure of
C stops the ticket. If J fails because the trace does not print what the claim says,
design point 4 falls back to its alternative: stop and say so.

## Non-goals

- No instance, no witness, no mutant, no property and no line of `quint/verify.txt`.
  `pachinko_joined` is QM21's, and `qm22-release-frees-other-leases` is QM22's.
- No `emptyInit` and no `startReached`; QM21 (design point 3).
- No change to what any rule, guard, effect or property says. The two join actions call
  two definitions that hold what they wrote; nothing else of a rule moves.
- No domain shrunk and no bound changed.
- No change to `scripts/verify-quint.sh`, its helper, the `Justfile` or
  `.github/workflows/ci.yml`. The recipe's shards, parts, receipts, join and CI jobs are
  QM14 to QM19's.
- No change to the Allium, the Rust or the double. T45's own change, dropping joining,
  is T45's.
- No fixture and no `replayInit`; QM10.
- No paragraph "Two starts" in decision 0022, no sentence in T45, T47 or QM06 to QM10;
  QM21.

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

`<id>` is `QM20`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm20/plan.md`: step 3, before the **Stop** on the
  design and before any tracked file changes.
- Checkpoint 2, the diff, with a design lens: step 7, before the final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/pachinko.qnt` | shared, own lines | Created by QM02. The header's lines on the start; `startPublishers` and `startConsumers`; `withPublisher`, `withConsumer`, `joinedDeployment`, `startDeployment`; `init` from `startDeployment`; the two join actions through the two definitions; the two start constants in `pachinko_walk` |
| `quint/mutants/*.patch` | shared, own lines | Each patch the model's change breaks, re-cut with its mutation and its named property kept (shared rule 11); `qm05-zero-pull-batch` is the one expected |
| `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines | Created by QM10, and the last by QM12, so absent when this ticket runs before them. If the tree holds them: the fixtures regenerated by `just quint-traces`, never by hand, before any gate runs, since the model's bytes change; nothing else (shared rule 11) |
| `docs/decisions/0022-*.md`, `docs/reference/configuration.md`, `docs/how-to/develop-locally.md`, `docs/how-to/work-with-the-specs.md`, `docs/project/repository-map.md` | shared, own lines | Only a sentence the change makes false, which step 2 lists. None is expected |
| `.scratch/quint-model/README.md` | shared, own lines | This ticket's row in the index; the start's six names in "Names every ticket uses" |
| `.scratch/quint-model/QM20-start-constants.md` | ticket | `status:` and the hand-back notes |

## Steps

1. **Worktree and baseline.** Create the worktree on this ticket's branch from the
   series base the maintainer names, once every ticket in `depends_on` has merged there,
   and record the base's full commit id as `base`. `git ls-files .scratch/quint-model/`
   must list the README and this ticket. Run `just initialize` (network, authorised).
   Run `just check` on the untouched worktree and quote its last line, headed by the
   commit. Show that nothing listens on `localhost:8822`, with the port probe and its
   positive control from Verification, and run `just verify-quint` on the untouched
   worktree, keeping its output as `ai_tmp/qm20/baseline.log`. Quote its closing lines,
   its exit status and its time, and each run's seconds as the recipe prints them. Then,
   with the port shown free, run Verification's `canary1` on the untouched model and
   keep the `[State 0]` block as `ai_tmp/qm20/state0.base.txt`; quote it. Run it a
   second time and show the two blocks equal, so that a block that differs later is a
   moved start and not the checker's order (claim J). Those are the baseline for claims
   12, C and J.
2. **Read, compare, probe, and plan.** Read everything under "Read these". No tracked
   file changes in this step.
   - If the Allium at `base` has no `PublisherJoins`, T45 has landed: **stop** and
     report that this ticket has nothing left to do.
   - Read the four facts of the Context against the runner and the helper at `base`, and
     say in the plan where each now lives, or what replaced it.
   - Compare each definition "Read these" names with the model at `base`. This ticket
     was written against the model at `8ce53e2`. Where `init`, `emptyDeployment`, a join
     action or the instance reads differently, the plan says what changes. Count the
     instances, the witnesses, the properties and the patches, and name the ticket
     behind any difference from 1, 12, 40 and 19.
   - Copy the model to `ai_tmp/qm20/` and write the change of step 5 on the copy. Repeat
     claims A and B there, quoting each output and exit status. Run `git apply --check`
     for every patch under `quint/mutants/` against a tree that holds the copy, and list
     each that fails.
   - Then, with port 8822 shown free before each `verify` and one run at a time: claim
     C, the canary run and the pass on the copy's `pachinko_walk`; and claim J,
     `canary1` on the copy, whose block must equal step 1's, and on a second copy that
     sets `startPublishers` to `Set("p0")`, whose block must differ from step 1's in the
     two `publishers` lines alone, as Verification checks it. Quote each run's result
     line, exit status and seconds. If the pass is cut into shards at `base`, run each
     shard as the recipe would.
   - List the handbook sentences the change makes false, with `rg -n
     'pachinko_walk|empty deployment|constants' docs`.

   Write `ai_tmp/qm20/plan.md` with: the base's differences; the definitions as they
   will read; each probe's output; each patch the change breaks and its hunk as re-cut;
   and the sentences, if any, that change.
3. **Adversarial review** (checkpoint 1: `conformance` and `breakage`, over
   `ai_tmp/qm20/plan.md` with the probes' output, before any tracked file changes;
   `tickets/CONVENTIONS.md` §14). Questions:
   - Is `joinedDeployment` over two empty sets exactly `emptyDeployment`: the same sets,
     the same counter, and nothing else?
   - Does any guard, effect or property read a start constant or `startDeployment`? Does
     a join's effect read `withPublisher` or `withConsumer`?
   - Is anything checked on `pachinko_walk` at the base no longer checked there? Is any
     mutant caught for another reason, or at another depth, than before?
   - Could the comparison of the recipe's lines, or of the two `[State 0]` blocks, pass
     with a start that is not empty?
   - Does each re-cut patch hold the mutation it held, and name the property it named?
4. **Stop, then red.** **Stop** for the maintainer's ruling on "Design proposed", with
   the checkpoint's findings and the probes of step 2. Record each ruling. Nothing
   tracked changes before it.

   Then the red run. Make the change of step 5 in `quint/pachinko.qnt` and re-cut no
   patch. Run `just verify-quint`. It must fail and name a patch step 2 listed as one
   that does not apply; at `8ce53e2` the recipe's words are "does not apply", with the
   advice to re-cut it. The recipe stops at the first patch that does not apply
   (`scripts/verify-quint.sh` at `8ce53e2`, lines 696 to 718), so one run names one
   patch: the first of step 2's list in the order the recipe reads the patches. The
   whole list is step 2's, from `git apply --check` on every patch, and the red run is
   not made again for the others. Quote the lines and the exit status. If step 2 listed
   no patch, there is no such red run: say so, and the red control is claim J's second
   copy alone.
5. **Green.** In `quint/pachinko.qnt`: the two constants; the two definitions and the
   join actions through them; `joinedDeployment`, `startDeployment` and `init`; the two
   start constants in `pachinko_walk`, each the empty set; the header's lines on the
   start. Re-cut each patch the change breaks, keeping its mutation and its named
   property, and list each in the hand-back. `just check-quint` passes. With port 8822
   shown free, `just verify-quint` passes: quote its closing lines and each part's
   seconds beside step 1's (claim 12). Then Verification's two comparisons: the recipe's
   lines against the baseline's, and `[State 0]` against the base's, with the red
   control.
6. **Words.** The header of the model, as design point 5 has it and as the ruling
   changed it. The README's row and names. Any sentence step 2 listed, with the
   `review-docs` skill, and then `just check-docs`.
7. **Adversarial review** (checkpoint 2: `conformance`, `breakage` and `design`, over
   `git diff "$base"...HEAD` plus the uncommitted changes, with the output of steps 2, 4
   and 5, before the final commit; `tickets/CONVENTIONS.md` §14). Questions:
   - Does `init` on `pachinko_walk` give the state, and the ghosts, it gave at `base`?
   - Does `step` still offer each join for every publisher and consumer, whatever the
     start, so that a join by a party that has joined is taken and refused?
   - Does the diff of the model touch a rule, a guard, an effect, a witness or a
     property, other than the two join actions' write?
   - Do the two join actions write what they wrote: the same set, and no other field?
   - Could Verification pass with a start that is not empty, or with a server on port
     8822 the run did not start?
   - Does anything of QM21's or QM22's appear: an instance, `emptyInit`, `startReached`,
     a line of `quint/verify.txt`, a patch?
8. **Commit and hand back.** Commit the work. Rerun Verification and quote it, headed by
   the full commit id. Set `status: done` here and in `.scratch/quint-model/README.md`,
   write the hand-back notes, and commit the record. Then run `just check` once more, on
   the record's commit, and show its last line and an empty `git status --short`. If it
   fails, fix the notes, commit again and run it again; never amend the work's commit.
   Before asking to push, fetch (network, authorised), merge or rebase onto the series
   base, rerun `just check` and Verification, and requote both (`tickets/CONVENTIONS.md`
   §11, "Green"; shared rule 13). If the merge or rebase changed a file under Files
   touched, checkpoint 2 did not see that change: show its diff at the stop and ask
   whether it is reviewed before the push. **Stop** before pushing or opening a pull
   request: both need authorisation (`tickets/CONVENTIONS.md` §11, "Separately
   authorised actions").

## Acceptance criteria

- `just check-quint` is green, quoted.
- Step 2's probes are quoted with their exit statuses, and each of claims 12, A, B, C
  and J has its outcome recorded.
- Each design point has its ruling recorded, and the first tracked change comes after
  it.
- Step 4's red run is quoted, naming the first patch of step 2's list that does not
  apply, or the hand-back says that no patch broke.
- `just verify-quint` is green, quoted: one instance, 40 properties, 12 witnesses and 19
  mutants, or the base's counts if step 2 found others, and its lines equal the
  baseline's once each time and port is masked.
- The `[State 0]` block of a `Canary` run through `pachinko_walk` equals the base's, and
  on the scratch copy with `p0` joined at the start it differs from the base's in the
  two `publishers` lines alone. Both quoted.
- The model has one instance, and holds no `emptyInit`, no `startReached` and no
  `pachinko_joined`.
- `quint/verify.txt`, the two scripts, the `Justfile` and `.github/workflows/ci.yml` are
  the base's, byte for byte, shown by the diff Verification runs.
- No rule, guard, effect, witness or property differs from the base but the two join
  actions' write, shown by the diff of the model, quoted for those lines.
- The hand-back lists each patch re-cut, with its mutation and its property.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and `git
  status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with `base` set to the
commit step 1 recorded. `set -eu` stops it at the first command that fails. No other
worktree may verify while it runs. It reads the two files step 1 wrote.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
mkdir -p ai_tmp/qm20
test -s ai_tmp/qm20/baseline.log
test -s ai_tmp/qm20/state0.base.txt

# The start's definitions. grep -c exits 1 on a count of 0.
for name in 'const startPublishers' 'const startConsumers' 'pure def withPublisher' \
  'pure def withConsumer' 'pure def joinedDeployment' 'pure val startDeployment'; do
  grep -c -e "$name" quint/pachinko.qnt
done

# One instance, with both start constants empty, and nothing of QM21's or QM22's.
test "$(grep -c '^module pachinko_' quint/pachinko.qnt)" -eq 1
sed -n '/^module pachinko_walk {/,/^}/p' quint/pachinko.qnt >| ai_tmp/qm20/walk.txt
grep -c -E '^ +startPublishers = Set\(\),?$' ai_tmp/qm20/walk.txt
grep -c -E '^ +startConsumers = Set\(\),?$' ai_tmp/qm20/walk.txt
for name in emptyInit startReached pachinko_joined; do
  if grep -n -e "$name" quint/pachinko.qnt quint/verify.txt; then exit 1; else test "$?" -eq 1; fi
done
test "$(ls quint/mutants/*.patch | wc -l | tr -d ' ')" -eq 19
if ls quint/mutants/qm2*.patch; then exit 1; else test "$?" -ne 0; fi

# The model changed; the bounds, the recipe and the workflow did not.
test -n "$(git diff --stat "$base" -- quint/pachinko.qnt)"
git diff --exit-code "$base" -- quint/verify.txt scripts/verify-quint.sh \
  scripts/verify-quint-model.py Justfile .github/workflows/ci.yml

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

# The whole recipe, timed. Its lines are the baseline's once times and ports are masked.
start=$(date +%s)
just verify-quint >| ai_tmp/qm20/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -E '^verify-quint: quint: verified in [0-9]+ s: 1 instance, 40 properties, 12 witnesses, 19 mutants, ' ai_tmp/qm20/verify.log
if grep -F 'verify-quint: FAILED' ai_tmp/qm20/verify.log; then exit 1; else test "$?" -eq 1; fi
mask() { sed -E 's/\([0-9]+ s, port [0-9]+\)/(S s, port P)/; s/ in [0-9]+ s([:,]| )/ in S s\1/' "$1"; }
mask ai_tmp/qm20/baseline.log >| ai_tmp/qm20/baseline.masked
mask ai_tmp/qm20/verify.log >| ai_tmp/qm20/verify.masked
grep -c -F '(S s, port P)' ai_tmp/qm20/verify.masked
grep -c -F 'verified in S s' ai_tmp/qm20/verify.masked
diff ai_tmp/qm20/baseline.masked ai_tmp/qm20/verify.masked

# State 0 of a Canary run is init's state and ghosts: the base's, byte for byte.
canary1() {
  FORCE_COLOR=0 just quint verify "$1" --main=pachinko_walk --init=init --step=step \
    --max-steps=1 --verbosity=4 --invariant=Canary
}
state0() { sed -n '/^\[State 0\]/,/^\[State 1\]/p' "$1"; }
port_free
if canary1 quint/pachinko.qnt >| ai_tmp/qm20/canary.log 2>&1; then exit 1; else test "$?" -eq 1; fi
grep -F 'found a counterexample' ai_tmp/qm20/canary.log
state0 ai_tmp/qm20/canary.log >| ai_tmp/qm20/state0.txt
grep -c -F 'StepInit' ai_tmp/qm20/state0.txt
grep -c -F 'NoAnswer' ai_tmp/qm20/state0.txt
test "$(grep -c -F 'publishers: Set()' ai_tmp/qm20/state0.txt)" -eq 2
diff ai_tmp/qm20/state0.base.txt ai_tmp/qm20/state0.txt

# Red: with one publisher joined at the start, the block is another, and differs in
# p0 alone: joined in the state and in prev, with the ghosts as they were.
sed -E 's/^( +startPublishers = )Set\(\)/\1Set("p0")/' quint/pachinko.qnt >| ai_tmp/qm20/seeded.qnt
if cmp -s quint/pachinko.qnt ai_tmp/qm20/seeded.qnt; then exit 1; fi
just quint typecheck ai_tmp/qm20/seeded.qnt
port_free
if canary1 ai_tmp/qm20/seeded.qnt >| ai_tmp/qm20/canary.seeded.log 2>&1; then exit 1; else test "$?" -eq 1; fi
grep -F 'found a counterexample' ai_tmp/qm20/canary.seeded.log
state0 ai_tmp/qm20/canary.seeded.log >| ai_tmp/qm20/state0.seeded.txt
test -s ai_tmp/qm20/state0.seeded.txt
if diff ai_tmp/qm20/state0.base.txt ai_tmp/qm20/state0.seeded.txt; then exit 1; else test "$?" -eq 1; fi
test "$(grep -c -F 'publishers: Set("p0")' ai_tmp/qm20/state0.seeded.txt)" -eq 2
sed 's/publishers: Set("p0")/publishers: Set()/' ai_tmp/qm20/state0.seeded.txt |
  diff ai_tmp/qm20/state0.base.txt -
port_free

just check
status=$(git status --short)
test -z "$status"
```

The red test is the run on the scratch copy with `p0` joined at the start: its `[State
0]` must differ from the base's, and the copy typechecks first, so the difference is not
a type error. A difference alone would pass on a ghost that moved or a block cut short,
so the red block must also hold `publishers: Set("p0")` on exactly two lines, the
state's and `prev`'s, and be the base's block, ghosts included, once both lines are put
back to `Set()`: the last `diff` prints nothing when it is. The green test is the same
command on the model, whose block must equal the base's. The two `grep -c` lines over
the block show that it holds the ghosts and not the state alone, and the count of
`publishers: Set()` that it holds both the state and `prev`.
The comparison of the recipe's lines is green only: it shows that the
roster, the counts, each witness and each catch are the base's, and by design point 4 it
cannot show the start. Each `grep -c` prints a count and fails on zero. Each search that
passes by printing nothing follows a search over the same file that prints: the loop
over QM21's names follows the loop over this ticket's, and `git diff --exit-code`
follows the `--stat` that must print. The listener's `lsof` line is the positive control
for the silent `port_free` probes, one before each `verify` by hand and one after the
last. `git status --short` is silent on a clean tree; `git rev-parse HEAD` and step 8's
commit show there was a tree to read.

Written without being run: every line above. The recipe's last line is as QM16's ticket
proposes it, `verified in <secs> s: <counts>, <r> runs, <q> receipts`, and `mask` covers
the two places the recipe at `8ce53e2` prints a time or a port. If what landed prints
another field that changes from run to run, add it to `mask`; if it prints the lines in
an order that changes, sort both files before the `diff`; record each under Departures.
The `[State 0]` and `[State 1]` headings, and a record under each that names the state
and the four ghosts, are as QM03's and QM04's hand-backs quote the checker's trace, and
the line `publishers: Set(),`, once under `prev` and once under `state`, is as QM04's
hand-back quotes it. If the pinned CLI prints the trace otherwise, correct `state0` and
the two `publishers` patterns to it. If the base's counts
are not 1, 40, 12 and 19, step 2 named the ticket behind the difference, and the two
lines that hold them take the base's.

## Hand-back notes

### Base and branch

### Baseline

### Claims

### Design rulings

### Checkpoint 1: the plan

### Checkpoint 2: the diff

### Patches re-cut

### Departures

### Verification

## Open points

- **T45 first.** After T45 the model has no join, and every line this ticket adds is
  deleted. Step 2 stops the ticket if T45 has landed. Whether QM06 waits for T45 is the
  maintainer's sequencing, and QM21's Open points carry it.
- **The alternative of design point 1.** If the maintainer rules a start action and a
  key in `quint/verify.txt`, the change is to the runner, the parts and the join, which
  QM14 to QM19 own and this ticket does not touch. It needs a ticket of its own, and
  QM21 then depends on that ticket and not on this one.
- **The `[State 0]` comparison.** It was written for this ticket and not run. It rests
  on the checker printing the whole of `init`'s state in a counterexample's trace, as
  QM04's hand-back quotes it. If the pinned CLI prints less, claim J fails and design
  point 4's alternative stands, with the start resting on reading.
- **Which start a later instance takes.** QM09's `pachinko_zero_ttl` and T39's instance
  each copy `pachinko_walk`, start constants included. Which start each takes is QM21's
  open point, not this ticket's.
