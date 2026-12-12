---
id: QM04
title: "Publish with nothing held"
status: done
depends_on: [QM03]
parallel_with: []
branch: ticket/qm04-publish
estimated_size: M
---

# QM04: Publish with nothing held

## Context

After QM03 the repository holds a Quint model, `quint/pachinko.qnt`, with three rules
(`PullClaimsFrontPocket`, `PullFindsNoPocket` and `ReleaseRequeuesPocket`), six
invariants, the four ghosts, `FiredMatchesGuards`, `UnansweredStepChangesNothing`,
`Canary` and the instance `pachinko_walk`. `just check-quint` typechecks it inside
`just check`, and `just verify-quint` verifies it, runs a witness for each rule and
applies each mutant under `quint/mutants/`. All four are created by QM02 and QM03.

That model does not start where a deployment starts. QM02 seeded it: the three consumers
have already joined, and two pockets, `a` and `b`, each already hold one queued record.
The seed stood in for rules the model did not have. Nothing in it publishes, nobody
joins, and a record has only its pocket, its key and its status.

This ticket removes the seed. The model starts empty, and the two joins and four of the
five publish rules of `docs/specs/pachinko.allium` build every later state. Records
enter the model with their key, rank, payload, position and status, and the superseded
queue enters with its `reason`. No record is held yet: a pull's limit still ranges over
-1 and 0 until QM05, so a claim hands out nothing. The fifth publish rule,
`DeferBehindHeldVersion`, needs a held record and waits for QM07. No pocket is idle or
parked yet, so the `PocketTouched` that `PublishNewKey` and `Supersede` emit has no rule
to answer it: `ReviveIdlePocket` is QM06's and `ReviveParkedPocket` is QM08's.

Three tickets outside this series change what this ticket models. Each carries its own
step for the model (`.scratch/quint-model/README.md`, "The T tickets that touch the
model"). If one has merged into the series base before step 1, the Allium at the base
differs from the lines quoted here, and step 2 stops and asks.

- `tickets/T45-drop-joining.md` drops joining. It removes `PublisherJoins`,
  `ConsumerJoins`, `UniquePublisherId` and `UniqueConsumerId`, which are four of the
  twelve names this ticket owns. Its Context says of today's Allium: "Nothing in the
  module says what an id that never joined does." That gap is the first design point
  below.
- `tickets/T39-decide-q2-q6.md` lands `new_pocket_first`, which changes the position
  `PublishIntoNewPocket` gives a new pocket and adds a config value to the instance.
- `tickets/T47-start-rule-and-config-bounds.md` states the start of a deployment as a
  rule and settles the Queue's first position. It changes `init`.

Read these:

- `.scratch/quint-model/README.md`, whole. "Design fixed before QM01" is fixed for this
  ticket, both blocks.
- `docs/specs/pachinko.allium` at the base: the Vocabulary entries for Pocket, Record,
  Rank, Supersede, Superseded record and Position (lines 37 to 70); the `Queue`,
  `Publisher`, `Consumer`, `Record` and `SupersededRecord` entities with the comments
  above them (lines 100 to 120, 166 to 192 and 225 to 241); the Identity rules (lines
  306 to 316); the Publish section with all three of its comments (lines 318 to 454);
  `ReleaseRequeuesPocket` (lines 668 to 687); the six invariants this ticket owns (lines
  1006 to 1028, 1062 to 1066 and 1073 to 1076); and the `Publishing` surface (lines 1109
  to 1148).
- `crates/libpachinko/tests/queue/walk.rs`, for names and domains only: the constants
  at lines 36 to 43, `WalkStep` at lines 82 to 117, the domains in `step()` at lines 127
  to 145, and the payload the walk builds at line 307.
- `quint/pachinko.qnt`, `quint/verify.txt`, `scripts/verify-quint.sh` and every patch
  under `quint/mutants/`, as QM02 and QM03 left them at the base.
- `.scratch/quint-model/QM02-tracer-claim-and-release.md` and
  `.scratch/quint-model/QM03-verify-recipe-and-ci.md`: "Design proposed in this ticket",
  and in their hand-back notes "Design rulings". They settle how a lease is identified,
  how the pocket order is written, how a witness is run, what counts as a mutant
  caught, a patch's header, how the recipe reads the model's properties, the format of
  `quint/verify.txt` and the time budget. Where a ruling there differs from what this
  ticket assumes, the ruling wins and the plan says what changes.
- Decision 0022 under `docs/decisions/`, created by QM02.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`quint/pachinko.qnt` starts from an empty deployment: nobody has joined, and there is no
pocket, no record, no lease and no superseded record. `publisherJoins(publisher)`,
`consumerJoins(consumer)` and `publish` are top-level actions in `step`, named after
`WalkStep`, and `publish` takes `publisher`, `pocket`, `key` and `rank`. Six rules have
their `guard_`, `effect_` and `witness_`, and `FiredMatchesGuards` covers them. Every
witness in the model, QM02's three included, is reached from the empty start. Six
invariants are checked properties, and three publish guarantees that QM07 owns are
checked as far as they can be with nothing held. `just verify-quint` is green at the
walk's domains, with the mutants below each caught by the property it names.

What a green run does not show, and the model's header says so: nothing is held, so no
version is deferred and no publish revives a pocket.

### Owns

| Kind | Names |
| --- | --- |
| Rules | `PublisherJoins`, `ConsumerJoins`, `PublishIntoNewPocket`, `PublishNewKey`, `Supersede`, `DropStalePublish` |
| Invariants | `UniquePublisherId`, `UniqueConsumerId`, `OnePocketPerKey`, `OneRecordPerKeyPerPocket`, `UniqueRecordPosition`, `RecordPositionsBelowNext` |
| Guarantees | none |
| Partial or extended, not counted | `NeverRefusedForCapacity`, `EveryDropIsVisible` and `OldestSlotNewestPayload` with nothing held, as the three parts named under "Design proposed"; QM07 owns all three. `Supersede` lands with its queued case only; QM07 adds the held case. `guard_PullClaimsFrontPocket` and `guard_PullFindsNoPocket`, QM02's, read whether the consumer has joined once the seed is gone. `ReleaseRequeuesPocket`'s requirement reads real records. |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them after checkpoint 1 and
before step 4, and the hand-back records the ruling. After that the builder does not
reopen them. Points 1, 2 and 3 are this ticket's row in the README's "Design points a
ticket settles": what a step by a publisher or a consumer that has not joined does, the
counter's first value, and which invariants are true by representation. Later tickets
assume their recommended answers. Points 1 and 2 answer something the Allium does not
say, so they are also under Open points.

1. **A step by a party that has not joined.** The empty start makes this reachable: a
   publish by `p1` before `p1` joins, and a pull or a release by a consumer that never
   joined. The Allium's triggers take entities, `Publish(publisher, …)` at line 338 and
   `Pull(consumer, limit)` at lines 512, 528 and 570. The surfaces face those entities
   (`facing publisher: Publisher` at line 1110, `facing consumer: Consumer` at line
   1151). Only a join creates one (lines 306 to 316). No rule requires
   `exists publisher`, and nothing says what a publish naming an id that never joined
   does.
   - Recommended: the step is taken, no rule answers it, the state is unchanged and
     `fired` is empty, as the README's "Every step is total" has it. One definition per
     party says whether an id has joined. The guard of each publish rule holds only for
     a publisher that has joined, and `guard_PullClaimsFrontPocket` and
     `guard_PullFindsNoPocket` hold only for a consumer that has joined. That conjunct
     transcribes the trigger's entity argument; it is not a new requirement. The
     README's "Extended, not owned" lists the conjunct on QM02's two pull guards. T45
     then removes two definitions and two rules.
   - Alternative A: `step` does not offer the step at all. The model then says nothing
     of it, `step` is not total over the walk's domains, and QM10 could not replay a
     walk step that names an unjoined id.
   - Alternative B: no conjunct. A publish or a pull by an id that never joined is
     answered like any other, and the joins change nothing any rule reads. That is the
     behaviour T45 lands, ahead of the Allium.
2. **The counter's first value.** The Allium declares the Queue in a `given` block (lines
   91 to 94) and gives `next_position` no first value. No property in the model reads an
   absolute position; every one compares two.
   - Recommended: `init` reads the first value from one constant that `pachinko_walk`
     sets to 0, and decision 0022 says the Allium states no first value and names T47.
     If QM02's seed already introduced such a constant, keep QM02's.
   - Alternative: the literal 0 in `init`. It reads as if the Allium said so.
3. **What identifies a publisher, a consumer, a pocket and a record.** The README lets an
   invariant be true by representation "only where the Allium's own notion of identity
   makes it so". The Allium finds each of the four by key and never by anything else:
   `Publisher{id: publisher_id}` (line 308), `Consumer{id: consumer_id}` (line 314),
   `Pocket{key: pocket_key}` (line 339) and `Record{pocket: pocket, key: record_key}`
   (line 372). The Vocabulary says a pocket is "named by a pocket key" (line 37) and a
   record is "the one slot a record key has in a pocket" (line 38).
   - Recommended: the joined publishers and the joined consumers are sets of ids, the
     pockets are a map from a pocket key, and the records are a map from a pocket key and
     a record key. `UniquePublisherId`, `UniqueConsumerId`, `OnePocketPerKey` and
     `OneRecordPerKeyPerPocket` are then true by representation. Each is still written
     as a property under its Allium name, and decision 0022 gets one line for each with
     this reason. What keeps each true in the Allium is a guard (`not exists …`). By
     QM02's ruling at its step 3 an action calls its `guard_<Rule>`, the definition
     `FiredMatchesGuards` reads, so that property holds `fired` to the guards and
     cannot fail on what a guard says. An action that overwrites an entry fails the
     rule's effect.
   - Alternative: lists of entities, so that two entries can share an id or a key and
     each invariant can fail. It costs a lookup that may find two entries, which the
     Allium's rules do not define, and one more mutant and one more run per invariant.
     The case is weakest for `Consumer`, which has leases of its own; if the maintainer
     wants one of the four falsifiable, that is the one.
   - `UniqueRecordPosition` and `RecordPositionsBelowNext` are not by representation: a
     position is a field, and each has a mutant below.
4. **What a record gains.** QM02's record has only a pocket, a key and a status. This
   ticket adds the rank, the payload and the position. No action makes a record held
   before QM05. `guard_Supersede` says `record.status = queued`, as the first disjunct
   of line 398 does, and QM07 adds the second disjunct without rewriting the first.
   `queued_records` (line 131) is one definition, which QM05's `oldest` reads.
   `ending_records` stays QM02's one definition, empty until QM06. A new pocket's
   position is written inside the section QM02 landed for the pocket order, by a write
   this ticket adds there: QM02's places only a pocket the state holds (`setBy`). On
   QM02's draft, a write of the whole pocket with `put` in its place took the pass at
   five steps from 12 s to 66 s (two runs, one machine), so this ticket measures what
   `put` costs at its own bound before the plan rests on it.
   `PublishIntoNewPocket`
   writes no `consecutive_expiries`: the field enters the state with QM08, which adds it
   to this rule. No `shed_at` or `expires_at` enters before QM09 (shared rule 7).
5. **The superseded queue is a list.** Fixed by the README. An entry holds the pocket's
   key, the record's key, a rank, a payload and a reason, `superseded` or `stale`. A
   rule appends at the end. Two identical stale publishes make two entries.
6. **A payload is the publish's own tuple**: `publisher`, `pocket`, `key` and `rank`, as
   line 307 of `walk.rs` builds it. Fixed by the README; it is not a free domain.
7. **What each effect's frame holds.** The README has every effect state its frame: what
   no rule fired in the step writes is equal in `prev` and the state. Two parts of it
   are the Allium's own sentences. `effect_Supersede` says the record's position is
   unchanged, from lines 167 and 168: "A supersede changes rank and payload and leaves
   position alone." `effect_DropStalePublish` says no record, no pocket and not the
   counter changes, from lines 362 and 363: "A stale publish changes no record and does
   not touch the pocket". Each of the four publish effects says the superseded queue
   after the step is the queue of `prev` with exactly the new entry appended, or is
   equal to it. No publish here fires a second rule, so no effect shares a field with
   another yet; QM06, whose revival also advances the counter, meets that case.
8. **Three parts of guarantees, named for what they say.** The README keeps a
   guarantee's Allium name for its owner, QM07, and has a part checked earlier be "a
   property of its own, named `<Guarantee>_<part>` or for what it says, and the owner
   keeps it". These three are named for what they say. Each is a `val` with no
   parameter whose name starts with an upper-case letter, is transcribed from the
   Allium apart from the actions, and reads no `fired`.

   | Property | Says | Reads | Fragment of |
   | --- | --- | --- | --- |
   | `PublishAnsweredByOneRule` | For every joined publisher, pocket key, record key and rank in the domains, the number of publish rules whose guard holds in the state is 0 when the pocket has a record of that key at that rank, and 1 otherwise | no ghost | `NeverRefusedForCapacity` |
   | `QueuedRecordKeepsPosition` | A record that is queued in `prev` and queued in the state has the same position in both | `prev` | `OldestSlotNewestPayload` |
   | `ShedVersionIsQueued` | A record queued in `prev` whose rank or payload differs in the state has its `prev` version among the entries the step appended, with reason `superseded`. If `last` is a publish by a joined publisher below the rank the record had in `prev`, the published version is among them with reason `stale` | `last`, `prev` | `EveryDropIsVisible` |

   `PublishAnsweredByOneRule` quantifies over every argument in every reachable state,
   so it does not depend on which step was taken. That the publish rules read no size is
   shown by reading the four guards, and the model's header says so; it is not a checked
   property. Each part is written to stay true when records are held: the two that
   speak of a record speak only of one that is queued before the step.

   The count reads guards, not `step`. A `step` that stopped offering `publish` once
   every pocket key had a pocket would break no property, because a step that is not
   offered is in no trace, and every witness is reached before that state. So two
   things stand beside the count. Checkpoint 2 reads `step`: it offers `publish` for
   every publisher, pocket key, record key and rank of the instance, whatever the state
   holds. And step 5 observes one publish answered in a deployment whose three pocket
   keys all have a pocket. Neither is exhaustive; the hand-back says so.

   The Allium says of a publish at the stored rank that it "is rejected and changes
   nothing, whatever its payload" (lines 319 to 322). QM02's
   `UnansweredStepChangesNothing` checks that publish, and one by a publisher that has
   not joined, because `FiredMatchesGuards` keeps `fired` empty for both. This ticket
   adds no property of its own for it, and aims a mutant at the label check.
9. **The bound follows the deepest trace.** With the seed gone, every witness and every
   mutant needs its setup inside the trace. The plan writes the shortest trace for each
   witness and each mutant in the model, QM02's and QM03's included, and counts its
   steps after `init`. QM03's ticket proposes a bound of 10 for `pachinko_walk` and a
   floor of the deepest witness's depth plus two. If the bound in `quint/verify.txt` is
   below the longest trace here plus two, this ticket raises it. It never lowers it.

The mutants. A mutant names one property, which may be any property the recipe checks
(shared rule 6): an Allium name, an `effect_<Rule>`, a part of a guarantee, or a label
check. It names it in the header QM03 landed (its ticket proposes three lines,
`# mutant:`, `# instance:` and `# property:`), and is cut as QM03's ticket says a patch
is cut. The unchanged model's pass on `pachinko_walk` is the evidence that each named
property holds at the same bound; no mutant has a run of its own for that.

| Patch | Mutation | Property that must catch it | Shortest trace, steps after `init` |
| --- | --- | --- | --- |
| `quint/mutants/qm04-supersede-moves-position.patch` | `Supersede` gives the record the counter's value as a new position and advances the counter | `QueuedRecordKeepsPosition` | join, publish, publish at a higher rank: 3 |
| `quint/mutants/qm04-stale-publish-dropped-silently.patch` | `DropStalePublish` appends nothing | `ShedVersionIsQueued` | join, publish, publish at a lower rank: 3 |
| `quint/mutants/qm04-identical-stale-publish-lost.patch` | `DropStalePublish` appends only an entry the queue does not already hold | `effect_DropStalePublish` | join, publish, the same stale publish twice: 4 |
| `quint/mutants/qm04-new-pocket-counter-short.patch` | `PublishIntoNewPocket` advances the counter by one, not two | `RecordPositionsBelowNext` | join, publish: 2 |
| `quint/mutants/qm04-new-key-reuses-position.patch` | `PublishNewKey` gives the new record the counter's value less one | `UniqueRecordPosition` | join, publish, publish a second key: 3 |
| `quint/mutants/qm04-equal-rank-publish-replaces-payload.patch` | A publish at the stored rank replaces the record's payload and leaves `fired` empty | `UnansweredStepChangesNothing` | two publishers join, one publishes, the other publishes the same key at the same rank: 4 |

The last trace needs the second publisher: a payload is the publish's own tuple, so the
same publisher at the same rank writes the payload the record already has.
`PublishAnsweredByOneRule` has no mutant; the hand-back says so.

## Claims this ticket checks

Row 12 is the README's. The others are claims this ticket rests on that nobody has run.
What a bound of n steps reaches is QM03's to measure, at its step 2; the plan takes it
from QM03's hand-back.

| # | Claim | Check |
| --- | --- | --- |
| 12 | The whole of `verify-quint` (every instance, witness and mutant, with setup) finishes inside the CI job's timeout after this ticket's six witnesses, six mutants and deeper bound are added | steps 1 and 6: the wall time before and after, against `timeout-minutes` of the `quint` job in `.github/workflows/ci.yml`. Not read, not run |
| A | `quint verify` accepts a state that holds a list of records, `append` on it, equality between two such lists, and a map whose key is a pair | step 4, the first `just check-quint`, and step 5, the first green `just verify-quint`. The scratch module the README says passed `typecheck` held none of these. Not run |
| B | A property that quantifies over 72 argument tuples and four guards in every state does not by itself push the run past the budget | step 5: the wall time with `PublishAnsweredByOneRule` named and without it. Not run |

An answer that differs is a design change: stop and bring it to the maintainer.

## Non-goals

- No held record. A pull's limit stays at -1 and 0; QM05 widens it.
- No `DeferBehindHeldVersion` and no second case of `Supersede`; QM07.
- No idle or parked pocket and neither revive rule; QM06 and QM08.
- No `shed_at`, no `expires_at`, no decay and no clock; QM09.
- No property under the names `NeverRefusedForCapacity`, `EveryDropIsVisible` or
  `OldestSlotNewestPayload`. QM07 states them in the form they keep.
- Nothing about the eviction order under `NeverRefusedForCapacity`. Decision 0022
  excludes it.
- No change to `scripts/verify-quint.sh`, to the CI job or to any page of the handbook
  other than decision 0022.
- No new instance module and no smaller domain.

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

`<id>` is `QM04`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm04/plan.md`: step 3, with the `conformance` and
  `breakage` lenses, before any tracked file changes.
- Checkpoint 2, the diff, with a design lens: step 8, before the final commit.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `quint/pachinko.qnt` | shared, own lines | Created by QM02. The seed removed and `init` empty; the publishers, record keys and ranks in `pachinko_walk`; records and the superseded queue in the state; three variants of `Step` and six of `Rule`; the three actions in `step`; `guard_`, `effect_` and `witness_` for six rules; `FiredMatchesGuards` over them; six invariants; three parts of guarantees as properties; the header's "Not yet modelled" |
| `quint/mutants/qm04-supersede-moves-position.patch` | new | names `QueuedRecordKeepsPosition` |
| `quint/mutants/qm04-stale-publish-dropped-silently.patch` | new | names `ShedVersionIsQueued` |
| `quint/mutants/qm04-identical-stale-publish-lost.patch` | new | names `effect_DropStalePublish` |
| `quint/mutants/qm04-new-pocket-counter-short.patch` | new | names `RecordPositionsBelowNext` |
| `quint/mutants/qm04-new-key-reuses-position.patch` | new | names `UniqueRecordPosition` |
| `quint/mutants/qm04-equal-rank-publish-replaces-payload.patch` | new | names `UnansweredStepChangesNothing` |
| `quint/mutants/*.patch` | shared, own lines | Created by QM03. Each patch the model's change breaks, re-cut with its mutation and its named property kept (shared rule 11) |
| `quint/verify.txt` | shared, own lines | Created by QM03. `pachinko_walk`'s `--max-steps`, only if design point 9 raises it; whatever else the recipe needs to list a new witness or mutant, in QM03's format |
| `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines | Created by QM10, and the last by QM12, so absent when this ticket runs in series order. If the tree holds them: the fixtures regenerated by `just quint-traces`, never by hand, before any gate runs, since `just check-quint` and `just verify-quint` both read them; the generator's witness list brought up to the rules this ticket adds; and each replay kept green, each new field mapped or added to that replay's list of what it does not compare, and a new step listed there only with the maintainer's answer on which ticket maps it (shared rule 11). A change under `crates/` follows `AGENTS.md`'s block for Rust |
| `docs/decisions/0022-*.md` | shared, own lines | Decision 0022, created by QM02; the file name is the one QM02 landed. One line for each invariant true by representation with its reason, one for the counter's first value, and one for the ruling on design point 1 |
| `.scratch/quint-model/QM04-publish.md` | ticket | `status:` and the hand-back notes |
| `.scratch/quint-model/README.md` | shared, own lines | QM04's Status cell; the sentences a ruling on design point 1, 2 or 3 changes, if it differs from the recommended answer |
| `.scratch/quint-model/QM*.md` | shared, own lines | Only if such a ruling differs: the sentences it changes in the later tickets the README's index names. QM05 is written against the recommended answers |

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm04-publish` from the
   series base the maintainer names, once QM03 has merged there, and record the base's
   full commit id as `base`. `git ls-files .scratch/quint-model/` must list the README
   and this ticket. Run `just initialize` (network, authorised). Run `just check` on the
   untouched worktree and quote its last line, headed by the commit. Then show that
   nothing listens on `localhost:8822`, with the port probe and its positive control
   from Verification below, and run `just verify-quint` on the untouched worktree.
   Quote its closing lines, its exit status and its wall time. That time is the
   baseline for claim 12.
2. **Read before writing, and the plan.** Read everything under "Read these". Compare
   each Allium line this ticket quotes with the Allium at `base`. If a rule, an
   invariant or a surface this ticket owns or cites is gone or reads differently,
   **stop** and ask: T45, T39 or T47 may have merged. Count the variants of
   `Rule` in the base's model: 3, as this ticket counts them. If the count differs,
   name the T ticket behind the difference (README, "The T tickets that touch the
   model"), and have the plan recompute each trace, each step count and the bound,
   which is still never lowered.
   Write `ai_tmp/qm04/plan.md` with:
   - for each of the six rules, the Allium's text beside the planned action, its
     `guard_` and its `effect_`;
   - each of the six invariants and three parts of guarantees, with the ghost it reads
     and, for each invariant, one of: true by representation, with the reason; aimed at
     by a named mutant; or checked and not mutation-tested;
   - each mutant, the one property that must catch it, and its shortest trace;
   - the shortest trace from the empty start for every witness in the model and every
     mutant under `quint/mutants/` at the base, its length, and the `--max-steps` that
     follows against the one in `quint/verify.txt`;
   - each "Not yet modelled" line added or removed: the publish line QM02 wrote goes;
     lines for `DeferBehindHeldVersion` with the held case of `Supersede` (QM07),
     `ReviveIdlePocket` (QM06) and `ReviveParkedPocket` (QM08) are there afterwards;
     the line QM02 wrote for the lapse, parking and `consecutive_expiries` (QM08)
     stays, and covers the count `PublishIntoNewPocket` does not write yet (design
     point 4). If the base's header has no such line, this ticket adds one for the
     count that names QM08;
   - each patch at the base that the change will break.
3. **Adversarial review** (checkpoint 1: `conformance` and `breakage`, over
   `ai_tmp/qm04/plan.md`, before any tracked file changes; `tickets/CONVENTIONS.md`
   §14). Questions:
   - Does each planned guard say what the Allium's `requires` lines say and nothing
     more, apart from the joined conjunct of design point 1? Are the four publish guards
     disjoint, and do they leave exactly the equal rank unanswered?
   - Is any effect written from the planned action, not from the Allium's `ensures`?
     Could an effect hold while a stale publish changed a record or a supersede moved
     one?
   - Could `PublishAnsweredByOneRule` pass because the set it quantifies over is empty,
     for example before any publisher has joined, and is anything reachable left
     outside it?
   - Is each trace in the plan the shortest, and is any witness or mutant, QM02's and
     QM03's included, deeper than the bound the plan proposes?
   - Does a patch name a property that a different mutation would also violate first,
     so that it could be reported as caught for the wrong reason?
4. **Red: the names before the behaviour.** **Stop** first for the maintainer's ruling on
   "Design proposed", with the checkpoint's findings in hand, and record it. Then, in
   `quint/pachinko.qnt`: remove the seed and make `init` empty; add the constants, the
   state, the `Step` and `Rule` variants, the six guards, effects and witnesses, the
   invariants and the three parts; and add the three actions to `step` in their
   unanswered form only, so that each leaves the state alone and leaves `fired` empty.
   No stub writes `last`: `step` writes it for each, from the arguments it chose, as
   the README's second design block has it and as QM02 landed it. A stub that wrote
   `last` itself would give the same red run, so the run does not show which was built.
   QM03's recipe reads the rules, witnesses and properties from the model
   itself, so nothing is listed by hand; if its ruling differs, list them where it reads
   them. `just check-quint` passes (claim A, first half). QM03's ticket proposes a
   recipe that applies every patch before it verifies anything; step 2 read in its
   hand-back whether that landed. If it did, a patch the empty start breaks stops the
   run at "does not apply": re-cut each such patch first (shared rule 11) and run
   again. Then,
   with port 8822 shown free, `just verify-quint` fails. Quote what it reports, with its
   exit status. It must fail on `FiredMatchesGuards` or on a witness that is not reached,
   and the hand-back says which it met first.
5. **Green: the actions.** Write the three actions in full. Re-cut each patch under
   `quint/mutants/` that no longer applies, keeping its mutation and its named property,
   and list each in the hand-back with those of step 4. Raise `--max-steps` in
   `quint/verify.txt` if the plan says so. With port 8822 shown free, `just verify-quint`
   passes: quote `Canary` violated on `pachinko_walk`, every property named, and all nine
   witnesses reached (claim A). Then, by hand through
   `just quint`, with the command QM03's recipe runs for its pass, less its
   `--server-endpoint` (shared rule 10: a run by hand uses 8822): quote the wall time
   of a `verify` that names every property and of one that leaves out
   `PublishAnsweredByOneRule` (claim B). Then one observation by hand, run the way
   QM03's recipe runs a witness, less its `--server-endpoint`, on a scratch copy under
   `ai_tmp/qm04/` that adds one
   definition, `publishIntoFullDeployment`: `fired` holds `PublishNewKey`, `Supersede`
   or `DropStalePublish`, and every pocket key of the instance has a pocket in `prev`.
   Five steps reach it: a join, a publish into each of `a`, `b` and `c`, and one more
   publish. Quote it observed. Each `verify` by hand, here and in every later step,
   follows a port probe of its own (shared rule 10).
6. **The mutants.** Add the six patches. With port 8822 shown free, `just verify-quint`
   passes and reports each of the six caught by the property it names, and each of
   QM03's still caught by its own. Quote those lines. Quote the run's wall time beside
   step 1's and beside the CI job's `timeout-minutes` (claim 12). The head-room QM03's
   ruling set is the whole job's (its ticket proposes that a job over 15 of its 20
   minutes stops and asks), and this run is the recipe alone, on another machine. So add
   the durations of the setup and the installs that QM03's hand-back quotes from CI, and
   say in the hand-back that the sum is an estimate until the job runs. If the sum does
   not leave that head-room, **stop** and ask; do not shrink a domain, lower the bound
   or drop a mutant.
7. **Words.** Bring the model's header to the "Not yet modelled" list of the plan, and
   say there that the publish rules read no size. Add this ticket's lines to decision
   0022. If a ruling on design point 1, 2 or 3 differs from the recommended answer, edit
   the sentences it changes in `.scratch/quint-model/README.md` and in the later tickets
   its index names, and list them in the hand-back. Run `just check-docs`.
8. **Adversarial review** (checkpoint 2: `conformance`, `breakage` and `design`, over
   `git diff "$base"...HEAD` plus the uncommitted changes, with the output of steps 4
   to 6, before the final commit; `tickets/CONVENTIONS.md` §14). Questions:
   - Does the model say what the Allium says of each of the six rules, and of a publish
     at the stored rank? Is anything the Allium allows with nothing held missing and
     not listed under "Not yet modelled"?
   - Could any of the six invariants or three parts hold for a reason other than the
     one claimed: an empty domain, a property that reads the action's own helper, or a
     ghost that a guard or an effect on the state reads?
   - Does `init` hold anything a join or a publish should have created? Is any witness
     reached only through a state the seed used to provide?
   - Does `step` offer `publish` for every publisher, pocket key, record key and rank of
     the instance in every state, or is a choice made only when the state allows it: a
     free pocket key, a count below a limit, a rank above the stored one?
   - Does any of the three new actions write `last`, or does `step` alone write it,
     from the arguments it chose?
   - Is the body of each `witness_<Rule>` this ticket adds `fired.contains(<Rule>)` and
     nothing else? The helper of `just verify-quint` refuses any other body (QM03,
     ruling 4); the question is whether each rule has its witness.
   - Was a re-cut patch changed in what it mutates or in the property it names?
   - Could Verification pass with a mutant surviving, a witness not reached, or a server
     on port 8822 that the run did not start?
   - Is every domain of `pachinko_walk` the walk's, and is the bound at least the
     deepest trace?
9. **Commit and hand back.** Commit the work. Rerun Verification and quote it, headed by
   the full commit id. Set `status: done` here and in `.scratch/quint-model/README.md`,
   write the hand-back notes, and commit the record. Then run `just check` once more,
   on the record's commit, and show its last line and an empty `git status --short`. If
   it fails, fix the notes, commit again and run it again; never amend the work's
   commit. Before asking to push, fetch
   (network, authorised), merge or rebase onto the series base, rerun `just check` and
   Verification, and requote both (`tickets/CONVENTIONS.md` §11, "Green"; shared rule
   13). If the base had moved, the quotes already committed are stale
   (§11, "Quoted evidence names its commit"): put the fresh ones in the hand-back,
   headed by the merged commit, commit that record, and run `just check` on it once
   more, with an empty `git status --short`, as after the first record.
   If the merge or rebase changed a file under Files touched, checkpoint 2 did not
   see that change: show its diff at the stop and ask whether it is reviewed before the
   push. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- `init` holds no publisher, no consumer, no pocket, no record, no lease and no
  superseded record, and `git diff "$base" -- quint/pachinko.qnt` shows the seed
  removed. Both quoted.
- `just check-quint` is green, quoted.
- Step 4's red run is quoted: `just verify-quint` failed before the actions existed.
- `just verify-quint` is green, quoted: `Canary` violated on `pachinko_walk`; every
  property named; the six owned rules' witnesses and QM02's three reached from the empty
  start; each of the six mutants caught by the property it names; QM03's mutants still
  caught.
- The run's wall time is quoted against step 1's baseline and against the CI job's
  `timeout-minutes`, with the setup and install durations from QM03's hand-back added.
- `publishIntoFullDeployment` is observed, quoted, and checkpoint 2's design reviewer
  answered the question on what `step` offers.
- The model's "Not yet modelled" list has no line for publish or for the joins, and has
  lines for `DeferBehindHeldVersion` with the held case of `Supersede`,
  `ReviveIdlePocket`, `ReviveParkedPocket` and `consecutive_expiries`, each naming its
  ticket. Quoted.
- No domain is shrunk: `pachinko_walk` has publishers `p0` and `p1`, consumers `c0` to
  `c2`, pockets `a`, `b` and `c`, record keys `k0` to `k2`, ranks 0 to 3 and pull limits
  -1 and 0, and `--max-steps` is not below the base's. Quoted.
- Decision 0022 has a line for each invariant true by representation, for the counter's
  first value and for the ruling on design point 1.
- The hand-back lists each patch re-cut, and each owned invariant that no mutant aims
  at, with `PublishAnsweredByOneRule`, as checked and not mutation-tested.
- Each of claims 12, A and B has its outcome recorded, and each design point its
  ruling.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- After the record's commit, `just check` was run once more and its last line and an
  empty `git status --short` are quoted.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with `steps` set to the
`--max-steps` that `quint/verify.txt` gives `pachinko_walk`. `set -eu` stops it at the
first command that fails. No other worktree may verify while it runs.

```sh
set -eu
git rev-parse HEAD
: "${steps:?set steps to the --max-steps quint/verify.txt gives pachinko_walk}"
mkdir -p ai_tmp/qm04

# Every owned rule has its three definitions. grep -c exits 1 on a count of 0.
for rule in PublisherJoins ConsumerJoins PublishIntoNewPocket PublishNewKey Supersede DropStalePublish; do
  for prefix in guard_ effect_ witness_; do
    grep -c "${prefix}${rule}" quint/pachinko.qnt
  done
done
ls quint/mutants/qm04-supersede-moves-position.patch \
  quint/mutants/qm04-stale-publish-dropped-silently.patch \
  quint/mutants/qm04-identical-stale-publish-lost.patch \
  quint/mutants/qm04-new-pocket-counter-short.patch \
  quint/mutants/qm04-new-key-reuses-position.patch \
  quint/mutants/qm04-equal-rank-publish-replaces-payload.patch

just check-quint

# The port probe, as AP01 wrote it. lsof exits 1 when nothing matches.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

# The whole recipe, timed, and what it named.
start=$(date +%s)
just verify-quint >| ai_tmp/qm04/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -n 'timeout-minutes' .github/workflows/ci.yml
for name in witness_PublisherJoins witness_ConsumerJoins witness_PublishIntoNewPocket \
  witness_PublishNewKey witness_Supersede witness_DropStalePublish \
  witness_PullClaimsFrontPocket witness_PullFindsNoPocket witness_ReleaseRequeuesPocket \
  qm04-supersede-moves-position qm04-stale-publish-dropped-silently \
  qm04-identical-stale-publish-lost qm04-new-pocket-counter-short \
  qm04-new-key-reuses-position qm04-equal-rank-publish-replaces-payload \
  Canary PublishAnsweredByOneRule UnansweredStepChangesNothing; do
  grep -c -F "$name" ai_tmp/qm04/verify.log
done

# One mutant by hand: red on the patched copy, green on the model, same command.
copy=ai_tmp/qm04/mutant.qnt
patch -o "$copy" -i quint/mutants/qm04-supersede-moves-position.patch quint/pachinko.qnt
just quint typecheck "$copy"
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
if FORCE_COLOR=0 just quint verify --main=pachinko_walk --invariant=QueuedRecordKeepsPosition --max-steps="$steps" "$copy" >| ai_tmp/qm04/red.log 2>&1; then exit 1; else test "$?" -eq 1; fi
grep -F '[violation] Found an issue' ai_tmp/qm04/red.log
grep -F 'found a counterexample' ai_tmp/qm04/red.log
if grep -F 'reached a deadlock' ai_tmp/qm04/red.log; then exit 1; else test "$?" -eq 1; fi
mark=$(printf '\342\235\214')
grep -Fx "  ${mark} QueuedRecordKeepsPosition" ai_tmp/qm04/red.log
test "$(grep -c -F "$mark" ai_tmp/qm04/red.log)" -eq 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
just quint verify --main=pachinko_walk --invariant=QueuedRecordKeepsPosition --max-steps="$steps" quint/pachinko.qnt >| ai_tmp/qm04/green.log 2>&1
grep -F '[ok] No violation found' ai_tmp/qm04/green.log
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

just check
status=$(git status --short)
test -z "$status"
```

The red test is the `verify` on the patched copy: it must exit non-zero and print the
violation line, after `typecheck` has shown the copy is well typed, so the failure is not
a type error. The violation line alone is not enough: the CLI prints it for a deadlock
too (`cliReporting.js`, line 246, with the two explanations at `apalache.js`, lines 144
and 146). So the log must also hold `found a counterexample` and must not hold
`reached a deadlock`. That the run names one invariant is not taken as proof of which
one failed: the log must hold the reporter's own line for it, two spaces, the cross mark
U+274C, a space and the property's name, and no other cross-mark line, and the run must
exit 1. That is the evidence QM03's ticket proposes for a mutant (its point 2); if the
reporter cannot evaluate the trace it prints a warning and no such line, and the check
fails. The search for the deadlock line passes by printing nothing, and
the search before it, over the same log, is its positive control. The green test is the
same command on the unchanged model. Together they
stand in for the canary on that one property: the same `--main`, the same bound, one
result each way. `just verify-quint` is the green test for everything else, and step 4
holds its red run. The recipe itself runs no unchanged-model run for a mutant: its pass on
the instance is that evidence (shared rule 6). The two result lines are the ones AP01's
Verification greps for with the pinned CLI. Each `grep -c` prints a count and fails on
zero, so none passes by printing nothing. The listener's `lsof` line is the positive
control for the four silent `lsof` probes, one before each `verify` and one after the
last: the same command, matching something.
`git status --short` is silent on a clean tree; `git rev-parse HEAD` and the commit of
step 9 show there was a tree to read. Three things here were written without being run.
The loop over names assumes the recipe's log prints each witness's and each mutant's name,
as QM03's ticket proposes. `patch -o` is not the recipe's way to apply a patch: QM03's
ticket proposes `git apply`, which takes no fuzz. The two explanation lines and the
cross-mark line were read in the installed source (`apalache.js`, lines 144 and 146;
`cliReporting.js`, line 171); QM03's step 2 runs them. If any does not hold at the base, correct
the line to what QM03 landed and record it under Departures.

## Hand-back notes

### Base and branch

- The series base is `quint-spec`, and `base` is
  `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, the head of `origin/quint-spec` and the
  merge of QM03's pull request. The local ref still reads that commit (the reads below;
  no fetch was made while these notes were written). `git ls-files
  .scratch/quint-model/` lists the README and this ticket.
- The worktree is on `ticket/QM04-publish`; the ticket's `branch:` and its step 1 say
  `ticket/qm04-publish`. By ruling C.7 the local name stays and a push goes to the
  lower-case name.
- The work is one commit on `base`, `43fae68eef0282d2accd4f66ca34216107df5ce1`, "Start
  the model empty and add the joins and four publish rules (QM04)": 14 files changed,
  832 insertions and 98 deletions against `base`. Nothing was merged or rebased before
  it. Every later commit on the branch is a record commit or, once, a wording fix
  (`0b70c2f`, under "After checkpoint 2"); none was merged or rebased either.
- Every local run was on Darwin arm64. When these notes were first written no CI run of
  this change was on file; the four since are under In CI.
- `python` is not on `PATH` outside the recipes, by the executing agent's record, so
  every script here ran with `.pixi/envs/default/bin` first on `PATH`, as QM03's
  Verification did. The command lines that started the scripts were not saved to a file.
- In the outputs quoted in these notes the account name in an `lsof` line is written
  `<user>`, and spaces at the end of a quoted line are dropped. The four recipe lines
  that `just check-quint` and `just quint` echo before they run (`sh
  scripts/check-quint.sh`, the two `sh scripts/install-… --check` lines and the `env -u
  …` line) are stripped from every quote. The recipe's `properties:` line and its `not
  mutation-tested:` line are cut after their third name, with `...`, except where each
  is quoted whole, once: the first under Verification, the second under "Invariants
  checked and not mutation-tested". A line holding only `...` marks a gap. No other
  character of a quote is changed.

`just initialize`, which step 1 authorises and which reaches the network, ran first, at
`base`, `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, on the untouched worktree. Its log
does not print the commit. The last seven lines of `ai_tmp/qm04/initialize.log`, exit
status included:

```text
✔ The default environment has been installed.
Secondary worktree: skipping install-hooks.
Run just install-hooks once from the primary checkout.

Ready. Next: just check.
Nothing has been formatted, staged, committed, tagged, or pushed.
exit 0
```

The reads made while these notes were written, at
`43fae68eef0282d2accd4f66ca34216107df5ce1` on a clean tree:
`ai_tmp/qm04/base-and-branch.out`, whole. Each command's own status follows it; `diff`
exits 1 when the two files differ. The `ai_tmp/qm04/hand/` files are those of the
by-hand set's second run (Claims, B). `test -e` prints nothing: it exits 0 for a path
that exists, as the first of the two shows, and 1 for one that does not:

```text
$ git rev-parse HEAD
43fae68eef0282d2accd4f66ca34216107df5ce1
exit 0
$ git status --short
exit 0
$ git branch --show-current
ticket/QM04-publish
exit 0
$ git rev-parse origin/quint-spec
7cfd453b1d8fac56a2950b4ecccc6e109755ebd4
exit 0
$ git rev-list --count HEAD..origin/quint-spec
0
exit 0
$ git log -1 --format=%H%n%s 43fae68eef0282d2accd4f66ca34216107df5ce1
43fae68eef0282d2accd4f66ca34216107df5ce1
Start the model empty and add the joins and four publish rules (QM04)
exit 0
$ git rev-list --count 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4..43fae68eef0282d2accd4f66ca34216107df5ce1
1
exit 0
$ git diff --shortstat 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4 43fae68eef0282d2accd4f66ca34216107df5ce1
 14 files changed, 832 insertions(+), 98 deletions(-)
exit 0
$ git ls-files .scratch/quint-model/README.md .scratch/quint-model/QM04-publish.md
.scratch/quint-model/QM04-publish.md
.scratch/quint-model/README.md
exit 0
$ uname -sm
Darwin arm64
exit 0
$ test -e quint/verify.txt
exit 0
$ test -e quint/traces
exit 1
$ sed -n 190,193p .github/workflows/ci.yml
  quint:
    name: quint
    runs-on: ubuntu-latest
    timeout-minutes: 20
exit 0
$ grep -n 'State 0: Checking' ai_tmp/qm04/hand/pass-all.log ai_tmp/qm04/hand/pass-without.log
ai_tmp/qm04/hand/pass-all.log:71:State 0: Checking 28 state invariants                             I@23:19:04.040
ai_tmp/qm04/hand/pass-without.log:71:State 0: Checking 27 state invariants                             I@23:20:43.574
exit 0
$ diff quint/pachinko.qnt ai_tmp/qm04/hand/observe.qnt
1004a1005,1011
>   // A publish that a rule other than PublishIntoNewPocket answered, in a
>   // deployment whose every pocket key already has a pocket. Not a property.
>   val publishIntoFullDeployment = and {
>     or { fired.contains(PublishNewKey), fired.contains(Supersede), fired.contains(DropStalePublish) },
>     pocketKeys.forall(p => prev.pockets.keys().contains(p)),
>   }
>
exit 1
$ diff quint/pachinko.qnt ai_tmp/qm04/hand/qm03-claim-ignores-held-lease.qnt
420c420
<     if (guard_PullClaimsFrontPocket(state, consumer, limit)) {
---
>     if (and { consumerHasJoined(state, consumer), queued_pockets(state).size() > 0, state.pockets.get(frontPocket(state)).status == PocketQueued }) {
exit 1
$ diff quint/pachinko.qnt ai_tmp/qm04/hand/qm03-claim-leaves-pocket-queued.qnt
426d425
<           pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
exit 1
```

### Baseline

At `base`, `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, on the untouched worktree, before
any tracked file changed. `just check` exited 0. Its log,
`ai_tmp/qm04/baseline-check.log`, does not print the commit: that it ran at `base` rests
on the branch having had no commit of its own until the work commit, whose parent is
`base`. Its last five lines, the output before them left out for length:

```text
...
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
exit 0
```

No output of `git status --short` from the baseline is on file. What is on file is the
gate's own `check-clean` line above, and checkpoint 1's triage, which found `git status
--short` printing nothing at `base` before any tracked file changed
(`ai_tmp/review/QM04-1/verdicts-conformance.md`).

Then the port probe with its positive control, and `just verify-quint`, at
`7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` on the same untouched worktree: exit 0 in 128
s, the pass in 85 s. The first two `lsof` lines are the positive control, a listener on
8822 that the probe finds; the probe after it finds none.
`ai_tmp/qm04/baseline-verify.out`, whole (its script is
`ai_tmp/qm04/baseline-verify.sh`, which runs `ai_tmp/qm04/port-probe.sh`):

```text
7cfd453b1d8fac56a2950b4ecccc6e109755ebd4
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 76460 <user>    3u  IPv4 0x97a1edae9683eeaa      0t0  TCP 127.0.0.1:8822 (LISTEN)
positive control exit 0
ai_tmp/qm04/port-probe.sh: line 10: 76460 Terminated: 15          python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)'
probe: nothing listens on 8822 (lsof exit 1)
verify-quint exit 0
verify-quint: 128 seconds
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket ...
verify-quint: pachinko_walk: Canary violated (7 s, port 58694)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (85 s, port 58716)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 58919)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 58948)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (6 s, port 58966)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 58984)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (6 s, port 58998)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition ...
verify-quint: quint: verified in 128 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
```

128 s is the baseline for claim 12.

### Claims

The runs of steps 4 to 6 were made before the work commit, at
`7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, on the worktree with uncommitted changes,
and each output prints the commit and `git status --short` at its head. The timing runs
of the plan were on scratch copies under `ai_tmp/qm04/`, with nothing tracked changed;
they print no commit (`ai_tmp/qm04/plan.md`, section 9). Verification's run and the
second run of the by-hand set were at the work commit,
`43fae68eef0282d2accd4f66ca34216107df5ce1`, on a clean tree.

**Claim 12: holds at 6 steps on this machine, and for CI by estimate. At 8 steps the
pass was never run to its end (ruling T).** The whole recipe, each run exit 0:

| Run | Commit | Bound | Mutants | Total | The pass |
| --- | --- | --- | --- | --- | --- |
| step 1, the baseline (`ai_tmp/qm04/baseline-verify.out`) | `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, untouched | 8 | 2 | 128 s | 85 s |
| step 5, the first green run (`ai_tmp/qm04/green5-run.out`) | `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, uncommitted changes | 6 | 2 | 197 s | 78 s |
| step 6, with the eight new patches (`ai_tmp/qm04/green6-run.out`) | `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, uncommitted changes | 6 | 10 | 286 s | 75 s |
| after checkpoint 2's fixes (`ai_tmp/qm04/after-cp2.out`) | `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, uncommitted changes | 6 | 10 | 287 s | 81 s |
| Verification (`ai_tmp/qm04/verify.log`) | `43fae68eef0282d2accd4f66ca34216107df5ce1` | 6 | 10 | 328 s | 100 s |
| the three proposals, on a scratch copy (`ai_tmp/qm04/proposals-verify.log`) | `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, nothing tracked changed | 6 | 10 | 289 s | 84 s |

So at 6 steps with 28 properties the whole recipe had five times on file when these
claims were run: 197 s with two mutants, and 286 s, 287 s, 289 s and 328 s with ten,
the 289 s on a scratch copy. Its pass took 75 s to 100 s across those five runs. A
sixth run on this machine, at `0b70c2f`, is under "After checkpoint 2: the fixes
reviewed".

`timeout-minutes` of the `quint` job is 20 (`.github/workflows/ci.yml`, line 193, read
under Base and branch; Verification prints every `timeout-minutes` line of the file).
QM03's hand-back ("Time budget", "In CI") quotes its job's log: the setup action began
at 09:30:46Z and the recipe at 09:31:55Z, 69 s; the recipe took 137 s in CI against 119
s to 131 s locally at QM03's work commit, between 5% and 15% slower; the job took 3 min
36 s. Adding 70 s and 15% to this change's runs gives about 400 s for the 287 s run (70
s plus 287 s × 1.15) and about 447 s for Verification's 328 s run (70 s plus 328 s ×
1.15): under 8 minutes either way, against the 15 of the job's 20 minutes at which step
6 stops and asks. Both figures are estimates until the job runs. What was measured at 7
and 8 steps is under Design rulings, T. The job has since run four times and took 11
min 50 s, 6 min 15 s, 8 min 1 s and 8 min 4 s: In CI gives all four.

Step 6's green run, at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with uncommitted
changes, before checkpoint 2's fixes: its status list has no
`docs/reference/configuration.md`, which those fixes changed, and the run after the
fixes (Checkpoint 2) and Verification's run supersede it. `ai_tmp/qm04/green6-run.out`,
whole; its script, `ai_tmp/qm04/green-run.sh`, cuts each line of the recipe's log at
2000 columns:

```text
commit 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4, with uncommitted changes:
 M docs/decisions/0022-quint-model-of-the-queue.md
 M quint/mutants/qm03-claim-ignores-held-lease.patch
 M quint/mutants/qm03-claim-leaves-pocket-queued.patch
 M quint/pachinko.qnt
 M quint/verify.txt
?? quint/mutants/qm04-equal-rank-publish-replaces-payload.patch
?? quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch
?? quint/mutants/qm04-identical-stale-publish-lost.patch
?? quint/mutants/qm04-new-key-reuses-position.patch
?? quint/mutants/qm04-new-pocket-counter-short.patch
?? quint/mutants/qm04-stale-publish-dropped-silently.patch
?? quint/mutants/qm04-supersede-moves-position.patch
?? quint/mutants/qm04-unjoined-publisher-opens-pocket.patch
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 44989 <user>    3u  IPv4 0x8ed7591f3b8a493a      0t0  TCP 127.0.0.1:8822 (LISTEN)
positive control exit 0
probe: nothing listens on 8822 (lsof exit 1)
verify-quint exit 0, 286 seconds
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: pachinko_walk: Canary violated (10 s, port 59324)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (75 s, port 59339)
verify-quint: pachinko_walk: witness_PublisherJoins reached (7 s, port 59416)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (8 s, port 59428)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (7 s, port 59442)
verify-quint: pachinko_walk: witness_PublishNewKey reached (8 s, port 59459)
verify-quint: pachinko_walk: witness_Supersede reached (7 s, port 59510)
verify-quint: pachinko_walk: witness_DropStalePublish reached (8 s, port 59523)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (9 s, port 59537)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (7 s, port 59550)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (9 s, port 59562)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (10 s, port 59576)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (10 s, port 59633)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (9 s, port 59650)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (12 s, port 59668)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (9 s, port 59682)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (9 s, port 59698)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (9 s, port 59714)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (8 s, port 59770)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (9 s, port 59785)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (8 s, port 59800)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: quint: verified in 286 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

**Claim A: as claimed.** The state holds `records: (str, str) -> Record` and
`superseded: List[SupersededRecord]` (`quint/pachinko.qnt`, lines 93 and 94 at the work
commit), the actions write the list with `append` (lines 356 and 381), and two effects
compare two such lists with `==` (lines 685 and 721). `just check-quint` passes on that
model (Checkpoint 2's re-run and Verification) and `just verify-quint` is green on it.
The claim's first half was to be shown at step 4 by `just check-quint` on the stubbed
model; that output was not saved (Departures, 9). What is on file from step 4 is the red
run on that tree: `just verify-quint` failed before the actions existed, in the canary
run, on `FiredMatchesGuards`, at a state where a join was taken and nothing changed.

Step 4's red run, at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with uncommitted
changes. `ai_tmp/qm04/red-run.out`, cut: the rest of the counterexample's first state is
left out, and its script, `ai_tmp/qm04/red-run.sh`, cuts each line of the recipe's log
at 400 columns:

```text
commit 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4, with uncommitted changes:
 M quint/mutants/qm03-claim-ignores-held-lease.patch
 M quint/mutants/qm03-claim-leaves-pocket-queued.patch
 M quint/pachinko.qnt
 M quint/verify.txt
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 25517 <user>    3u  IPv4 0x999d08fedc876a52      0t0  TCP 127.0.0.1:8822 (LISTEN)
positive control exit 0
probe: nothing listens on 8822 (lsof exit 1)
verify-quint exit 1, 13 seconds
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: FiredMatchesGuards
verify-quint:   ❌ FiredMatchesGuards
verify-quint:   ❌ Canary
verify-quint:   the last 40 lines of its output:
...
verify-quint: | [State 1]
verify-quint: | {
verify-quint: |   pachinko_walk::pachinko::answer: NoAnswer,
verify-quint: |   pachinko_walk::pachinko::fired: Set(),
verify-quint: |   pachinko_walk::pachinko::last: StepPublisherJoins({ publisher: "p0" }),
verify-quint: |   pachinko_walk::pachinko::prev:
verify-quint: |     {
verify-quint: |       consumers: Set(),
verify-quint: |       leases: [],
verify-quint: |       next_position: 0,
verify-quint: |       pockets: Map(),
verify-quint: |       publishers: Set(),
verify-quint: |       records: Map(),
verify-quint: |       superseded: []
verify-quint: |     },
verify-quint: |   pachinko_walk::pachinko::state:
verify-quint: |     {
verify-quint: |       consumers: Set(),
verify-quint: |       leases: [],
verify-quint: |       next_position: 0,
verify-quint: |       pockets: Map(),
verify-quint: |       publishers: Set(),
verify-quint: |       records: Map(),
verify-quint: |       superseded: []
verify-quint: |     }
verify-quint: | }
verify-quint: |
verify-quint: | [violation] Found an issue (7955ms).
verify-quint: | Starting Rust evaluator with command: evaluate-at-state-from-stdin
verify-quint: |   ❌ FiredMatchesGuards
verify-quint: |   ❌ Canary
verify-quint: | error: found a counterexample
verify-quint: | Shutting down Apalache server
verify-quint: | error: recipe `quint` failed on line 568 with exit code 1
error: recipe `verify-quint` failed on line 502 with exit code 1
```

Step 5's first green run, at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with uncommitted
changes, before step 6's patches and before checkpoint 2's fixes: nine witnesses reached
from the empty start and QM03's two re-cut mutants caught. `ai_tmp/qm04/green5-run.out`,
whole:

```text
commit 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4, with uncommitted changes:
 M quint/mutants/qm03-claim-ignores-held-lease.patch
 M quint/mutants/qm03-claim-leaves-pocket-queued.patch
 M quint/pachinko.qnt
 M quint/verify.txt
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 26937 <user>    3u  IPv4 0x4f8bf9f6dc0e0602      0t0  TCP 127.0.0.1:8822 (LISTEN)
positive control exit 0
probe: nothing listens on 8822 (lsof exit 1)
verify-quint exit 0, 197 seconds
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: pachinko_walk: Canary violated (11 s, port 58655)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (78 s, port 58679)
verify-quint: pachinko_walk: witness_PublisherJoins reached (8 s, port 58758)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (8 s, port 58776)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (8 s, port 58816)
verify-quint: pachinko_walk: witness_PublishNewKey reached (8 s, port 58835)
verify-quint: pachinko_walk: witness_Supersede reached (7 s, port 58847)
verify-quint: pachinko_walk: witness_DropStalePublish reached (9 s, port 58863)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (8 s, port 58873)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (8 s, port 58895)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (10 s, port 58916)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (10 s, port 58956)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (10 s, port 58972)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: quint: verified in 197 s: 1 instance, 28 properties, 9 witnesses, 2 mutants, 13 runs
```

**Claim B: as claimed, at 6 steps.** The pass with every property and the pass without
`PublishAnsweredByOneRule` were measured by hand twice: 86 s and 74 s before checkpoint
2's fixes, at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with uncommitted changes
(`ai_tmp/qm04/hand5.out`), and 98 s and 97 s at the work commit
(`ai_tmp/qm04/hand5-43fae68.out`). Within a pair the property costs 12 s and 1 s.
Between the pairs the same pass took 86 s and 98 s, and the recipe's own pass took 75 s
to 100 s across the five runs above, so the difference between the pairs is within
run-to-run variation on one machine, and the property's own cost is somewhere between 1
s and 12 s of the pass at 6 steps.

The by-hand set at the work commit, `43fae68eef0282d2accd4f66ca34216107df5ce1`, on a
clean tree, each run after its own port probe. The first line says "with uncommitted
changes" because the script prints that phrase always; the `git status --short` it runs
next printed nothing, so no status line follows and the tree was clean. Before the run
the scratch copy `ai_tmp/qm04/hand/observe.qnt` and the two patched copies of QM03's
mutants were rebuilt from the committed model: under Base and branch, each one's `diff`
against the model is the one definition the copy adds, or the one line its patch
replaces or deletes. The script, `ai_tmp/qm04/hand5.sh`, now refuses an empty property
list and prints each run's own `State 0: Checking <k> state invariants` beside its time
(checkpoint 2, breakage QM04-B05): 28 and 27 for the two passes. Each result line
carries the run's exit status and the last line the script's.
`ai_tmp/qm04/hand5-43fae68.out`, whole:

```text
commit 43fae68eef0282d2accd4f66ca34216107df5ce1, with uncommitted changes:
COMMAND    PID     USER   FD   TYPE            DEVICE SIZE/OFF NODE NAME
python3.1 9502 <user>    3u  IPv4 0xa474f7787ad3abe      0t0  TCP 127.0.0.1:8822 (LISTEN)
positive control exit 0
probe: nothing listens on 8822 (lsof exit 1)
# claim B: the pass with every property, and without PublishAnsweredByOneRule
probe: nothing listens on 8822 (lsof exit 1)
pass-all: exit 0, 98 s: [ok] No violation found (96231ms).  State 0: Checking 28 state invariants
probe: nothing listens on 8822 (lsof exit 1)
pass-without: exit 0, 97 s: [ok] No violation found (94760ms).  State 0: Checking 27 state invariants
# publishIntoFullDeployment, on the scratch copy ai_tmp/qm04/hand/observe.qnt
typecheck exit 0
probe: nothing listens on 8822 (lsof exit 1)
full-deployment: exit 0, 10 s: [observed] Observed publishIntoFullDeployment, which stopped the run (7609ms).  State 0: Checking 1 state invariants
# staleReleaseRefused, QM02's observation, at 7 steps: one above the verified bound
probe: nothing listens on 8822 (lsof exit 1)
stale-release-7: exit 0, 21 s: [observed] Observed staleReleaseRefused, which stopped the run (19256ms).  State 0: Checking 1 state invariants
probe: nothing listens on 8822 (lsof exit 1)
stale-release-6: exit 1, 10 s: error: Observation not reached error: recipe `quint` failed on line 568 with exit code 1  State 0: Checking 1 state invariants
# QM03's two mutants at 5 steps, one below the bound: not caught
probe: nothing listens on 8822 (lsof exit 1)
qm03-ignores-5: exit 0, 9 s: [ok] No violation found (7226ms).  State 0: Checking 1 state invariants
probe: nothing listens on 8822 (lsof exit 1)
qm03-leaves-5: exit 0, 9 s: [ok] No violation found (7440ms).  State 0: Checking 1 state invariants
probe: nothing listens on 8822 (lsof exit 1)
script exit 0
```

The same file holds three more observations, each made at the work commit.

- `publishIntoFullDeployment` is observed at a bound of 6 steps, exit 0, on the scratch
  copy, which is the committed model with the one definition added (the `diff` under
  Base and branch, exit 1, seven added lines). The observation is a disjunction, so it
  shows one publish that a rule other than `PublishIntoNewPocket` answered in a full
  deployment, not each of the three rules (checkpoint 1, QM04-B03).
- `staleReleaseRefused`, QM02's observation, is observed at 7 steps, one above the
  verified bound, and is not reached at 6, where the run exits 1 with `Observation not
  reached` (ruling C.5; Departures, 12).
- QM03's two mutants are not caught at 5 steps: on the patched copies each run ends
  `[ok] No violation found`. So 6 is the deepest trace the recipe needs.

The first measurement, at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with uncommitted
changes, before step 6's patches and before checkpoint 2's fixes.
`ai_tmp/qm04/hand5.out`, cut to its first line and its two lines for claim B; its status
list, its probes and its other runs, which gave the same results as the second run's,
are left out:

```text
commit 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4, with uncommitted changes:
...
pass-all: exit 0, 86 s: [ok] No violation found (84617ms).
...
pass-without: exit 0, 74 s: [ok] No violation found (72517ms).
...
```

That run's logs were overwritten by the second run. What they showed each pass checked,
28 state invariants and 27, is as checkpoint 2's breakage triage read them
(`ai_tmp/review/QM04-2/verdicts-breakage.md`, Fix 5).

The first wording of `PublishAnsweredByOneRule`, the size of a filtered set, cost more
than the sum of four terms the model has. Alone at 6 steps, at
`7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` on scratch copies of the first draft and of
the reworded draft: 37 s against 17 s. The two lines of `ai_tmp/qm04/timings.txt`, each
with its run's exit status:

```text
each6-PublishAnsweredByOneRule steps=6 exit=0 secs=37 [ok] No violation found (35252ms).
d2-PublishAnsweredByOneRule steps=6 exit=0 secs=17 [ok] No violation found (14902ms).
```

### Design rulings

The maintainer ruled on 2026-12-01 on three occasions (`ai_tmp/qm04/rulings-given.md`).
Two were at `base`, `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, before any tracked file
changed: the time stop, before checkpoint 1 (T), and the step-4 stop, with checkpoint
1's verdicts in hand (A, B and C). The third was during checkpoint 2, with the work
uncommitted on `base` (the last row). The letters are those of `ai_tmp/qm04/rulings.md`:
A is the ticket's design points, B what the ticket does not settle, C what checkpoint 1
raised. "Ruling C.1" in these notes is a row here; a finding is always named with its
checkpoint.

| Ruling | What was ruled | Against the recommended answer |
| --- | --- | --- |
| T, the bound | `pachinko_walk max-steps=6`. It overrules QM03's ruling 1 (8), its floor of the deepest trace plus two, and shared rule 5's "never lowers", for this ticket | the ticket's design point 9 says "It never lowers it"; Departures, 1 |
| A.1, a step by a party that has not joined | taken, answered by no rule, state unchanged, `fired` empty; the joined conjunct on the four publish guards and the two pull guards | as recommended |
| A.2, the counter's first value | a constant, `firstPosition`, 0 in `pachinko_walk` | as recommended |
| A.3, identity, with C.4 | sets of ids and maps by key; `UniquePublisherId`, `UniqueConsumerId`, `OnePocketPerKey` and `OneRecordPerKeyPerPocket` true by representation, each still written under its Allium name. "Found only by id" is the Allium's identity for `Publisher` and `Consumer` alike, and decision 0022's paragraph is rewritten to say so | as recommended |
| A.4, what a record gains | `rank`, `payload`, `position`; `queued_records`; the new pocket written with `put` | as recommended |
| A.5, the superseded queue | a list | fixed by the README |
| A.6, a payload | the publish's own tuple | fixed by the README |
| A.7, frames | each effect states its frame | as recommended |
| A.8, three parts of guarantees | named for what they say | as recommended |
| A.9, the bound | superseded by T | see T |
| B.1, `Step`'s variants | every variant of `Step` takes a `Step` prefix: `StepInit`, `StepPublisherJoins`, `StepConsumerJoins`, `StepPublish`, `StepPull`, `StepRelease` | differs: the recommended answer prefixed only the two that clash; the README says "plus `Init`" (Departures, 3) |
| B.2, with C.3 | `FiredMatchesGuards` is reworded, in the form below. It changes a property QM02 owns | as recommended, in C.3's form |
| B.3 | `PublishAnsweredByOneRule` counts with a sum of four 0-or-1 terms over the four `guard_` definitions, not with the size of a filtered set | as recommended |
| B.4, with C.8 | decision 0022's sentences that this change makes false are edited in place, beyond the three kinds of line the ticket lists | as recommended; Departures, 6 |
| B.5 | `quint/verify.txt`'s comment gains one sentence naming the ruling; the rule's sentence stays | as recommended |
| B.6 | shared rule 5 and the later tickets' sentences on the bound are handed back | as recommended; Handed back |
| B.7 | the acceptance criterion "`--max-steps` is not below the base's" is a recorded departure | as recommended; Departures, 1 |
| C.1 (checkpoint 1, QM04-B01) | a third clause in `ShedVersionIsQueued`: a publish by a joined publisher above the rank of a queued record appends the record's old version as `superseded`; and the mutant `qm04-higher-rank-on-leased-pocket-shed-as-stale` | as recommended; Departures, 2 |
| C.2 (checkpoint 1, QM04-B02) | the property `AnsweredStepIsByJoinedParty`, read from `prev`, and the mutant `qm04-unjoined-publisher-opens-pocket`. So 28 properties and 8 QM04 mutants, where the ticket has 27 and 6 | as recommended; Departures, 2 |
| C.3 (checkpoint 1, QM04-B04) | `FiredMatchesGuards` fails when `fired` holds a rule the set `rules` lacks | as recommended; the root fix is handed back |
| C.5 (checkpoint 1, QM04-C03) | `staleReleaseRefused` is run once by hand at 7 steps and quoted as above the bound | as recommended |
| C.6 (checkpoint 1, QM04-C07) | the draft's timing stands for design point 4's measurement of `put` | as recommended |
| C.7 (checkpoint 1, QM04-C08) | the branch stays `ticket/QM04-publish`; a push goes to `ticket/qm04-publish` | as recommended |
| during checkpoint 2 | the `quint/verify.txt` row of `docs/reference/configuration.md` (line 108 at `base`), which said `max-steps=8` and that a bound is never lowered, is corrected in this ticket | against the Non-goal on handbook pages; Departures, 5 |

**Ruling T, the evidence put to the maintainer** (`ai_tmp/qm04/plan.md`, section 9).
Every run was at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` on one arm64 Mac, the
baseline on the untouched tree and the others on scratch copies with nothing tracked
changed.

- The first draft, the recipe at 8 steps: stopped by hand in step 7 of the pass, exit 1
  after 174 s (`ai_tmp/qm04/draft-verify-1.log`). Steps 1 to 6 of the pass took 0.6,
  0.8, 1.8, 5, 17 and 91 s (`ai_tmp/qm04/draft-pass-1.partial.log`, by
  `ai_tmp/qm04/steptimes.py`).
- The draft with two properties reworded, the pass at 8 steps: stopped by hand in step
  7, exit 143 after 103 s; steps 4 to 6 took 3, 10 and 72 s
  (`ai_tmp/qm04/logs/d2-all8.partial.log`, by the same script).
- That draft, the pass at 7 steps with all 27 properties: exit 0 in 541 s. One cheap
  property alone at 8 steps: exit 0 in 42 s.
- That draft, the whole recipe at 6 steps on a scratch copy: exit 0 in 274 s, the pass
  87 s, 27 properties, 9 witnesses and 8 mutants (`ai_tmp/qm04/scratch6-verify.log`).
- The pass at 8 steps was never run to its end. The plan's "45 minutes or more" for its
  eighth step is an estimate.
- Tried and not enough: quantifying over the instance's key domains, not the map's keys
  (under 20% at 7 steps, the plan's figure); records as entities in a set (half the
  time for one property and 0.56 to 0.93 of it for six more, two-thirds in sum, the
  `d5s7-` lines against the `d2s7-` lines); Apalache's `search.invariant.mode=after`
  through `--apalache-config` (78 s against 87 s at 6 steps).
- The deepest trace the recipe needs is 6, that of each of QM03's two mutants; neither
  is caught at 5 steps (Claims, `ai_tmp/qm04/hand5-43fae68.out`).

The lines of `ai_tmp/qm04/timings.txt` those figures come from, each with its run's exit
status. The first `d2-after6` line is a run that failed in 2 s and printed no result;
what failed is not on file:

```text
d2-all8 steps=8 exit=143 secs=103
d2-cheap8 steps=8 exit=0 secs=42 [ok] No violation found (40984ms).
d2-all7 steps=7 exit=0 secs=541 [ok] No violation found (539610ms).
d2-after6 steps=6 exit=1 secs=2
d2-after6 steps=6 exit=0 secs=78 [ok] No violation found (76679ms).
```

**Ruling B.1, the evidence.** The pinned CLI refuses a variant name shared by two sum
types: `Error [QNT101]: Conflicting definitions found for name 'PublisherJoins' in
module 'dup'`, from `just quint typecheck ai_tmp/qm04/dup/dup.qnt`, exit 1. The scratch
module is on file; the command's output was not saved, and the line is as
`ai_tmp/qm04/plan.md` records it.

**Rulings B.2 and C.3, the form and its cost.** The property at the work commit
(`quint/pachinko.qnt`, lines 843 and 844):

```text
  val FiredMatchesGuards =
    if (fired.subseteq(rules)) rules.forall(rule => fired.contains(rule) iff answers(rule, prev, last)) else false
```

Alone at 6 steps on the first draft, QM02's set equality over nine rules took 70 s, and
the reworded `rules.forall(…)` without the `if` took 22 s (the
`each6-FiredMatchesGuards` and `d2-FiredMatchesGuards` lines of
`ai_tmp/qm04/timings.txt`). No line of that file is labelled as the ruled form alone.
The ruled form was measured inside the whole recipe, with C.1 and C.2, on a scratch copy
at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`: 28 properties, the pass in 84 s against
87 s without them, the recipe in 289 s against 274 s (Checkpoint 1, the re-run).

**Ruling B.4 with C.8, the sentences of decision 0022 edited in place** (`git diff` of
`docs/decisions/0022-quint-model-of-the-queue.md` between `base` and the work commit):
the paragraph on the bound ("Today it holds `pachinko_walk max-steps=8`", its measured
figures, "three today"); "which today is ten of the twelve"; the paragraph on what is
true by representation ("None of the six invariants checked so far is one", "three
invariants that are not properties yet"); the `UniqueConsumerId` exception, which said
the record "is corrected then"; "Two guarantees are checked in part"; "which only a
release has"; "No check says that a step must be answered"; "A pass at eight steps over
three consumers"; and "The seed the model starts from".

### Checkpoint 1: the plan

**Harness and model.** Codex, Sol, through the review deltas' command
(`ai_tmp/qm04/run-review.sh`), once per lens: `codex exec -m gpt-6.2-sol -s read-only`,
stdin from `/dev/null`, its last message to `last-<lens>.md` and its output to
`log-<lens>.txt`, then `wait` on the process id it captured. Each log's header reads
`OpenAI Codex v0.172.0`, `model: gpt-6.2-sol` and `sandbox: read-only`. Codex was on
`PATH`, so the fallback was not used. The runner prints each run's exit status, and no
file holds what it printed. What is on file: the runner writes `findings-<lens>.md`,
under a first line `Source: last-message`, only when the run exited 0 with a non-empty
last message, and both files are there; each log ends with the reviewer's own closing
message; and the only "usage limit" text in either log is in the reviewer's reads of
files that carry the review deltas, not an error. That `codex exec --help` was read on
the day is not on file.

**What was reviewed.** `ai_tmp/qm04/plan.md` with the scratch draft,
`ai_tmp/qm04/draft/`, at `base`, `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, before any
tracked file changed; after the time stop's ruling T and before the step-4 stop. The
lenses were conformance and breakage. The raw files are under `ai_tmp/review/QM04-1/`.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 8054 | 9: QM04-C01 to QM04-C09 |
| `breakage` | 7276 | 9: QM04-B01 to QM04-B09 |

**Findings and verdicts.** 18 findings, none high: 14 valid, 4 invalid (`verdicts.md`,
which holds `verdicts-conformance.md` and `verdicts-breakage.md` whole). Triage was by
two fresh subagents, one per lens. The severity is the reviewer's; where the triage read
it lower, the cell says so. One pair is one finding under two lenses: QM04-C02 with
QM04-B07.

| Id | Sev | Verdict | Reason | What was done |
| --- | --- | --- | --- | --- |
| QM04-C01 | Med | invalid | the scenario is of a patch nobody cut: `qm04-identical-stale-publish-lost` appends unless an equal entry is queued, and the runner's limit is already in decision 0022 | nothing |
| QM04-C02 | Med (triage: low) | valid | the equal-rank mutant also fails `ShedVersionIsQueued`, so the plan's "alone" was false; the named property still fails | plan edited |
| QM04-C03 | Med (triage: low) | valid | `staleReleaseRefused` needs 7 steps, one past the bound, and the plan committed to nothing | plan edited; put to the maintainer (ruling C.5) |
| QM04-C04 | Med | valid | the plan said decision 0022's paragraph on the bound "is corrected" while the same record's sentences were unsettled | plan edited in three places; the question is ruling B.4, with one more sentence found in triage (C.8) |
| QM04-C05 | Low | valid | the plan gave for `Publisher` the reason decision 0022 refused for `Consumer` | plan edited; put to the maintainer (ruling A.3 with C.4) |
| QM04-C06 | Low | valid | `prev` holds no answer, and the plan's Allium column left out `consecutive_expiries` and the two timestamps | plan edited in five places; at step 4, one comment line in `effect_Supersede` and in `effect_DropStalePublish` (`quint/pachinko.qnt`, lines 684 and 720 at the work commit) |
| QM04-C07 | Low | valid | no run isolates what `put` costs, because a key the map lacks has no other write | plan edited; put to the maintainer (ruling C.6) |
| QM04-C08 | Low | valid | QM03's ruling 8 names only QM03's branch | plan edited; put to the maintainer (ruling C.7) |
| QM04-C09 | Low | valid | the plan's timing table showed an exit status for one row of six and no commit | plan edited in five places |
| QM04-B01 | Med | valid | a pair of guards that sent a higher rank on a leased pocket to `DropStalePublish` passed every drafted property | plan edited; put to the maintainer (ruling C.1) |
| QM04-B02 | Med | valid | a publish guard without the joined conjunct passed every drafted property, and so did the two pull guards | plan edited; put to the maintainer (ruling C.2) |
| QM04-B03 | Med | invalid | the fact holds, the observation is a disjunction, and the ticket already says neither check is exhaustive | nothing; the three optional observations were not adopted |
| QM04-B04 | Med (triage: low today) | valid | the reworded `FiredMatchesGuards` reads only the rules in `rules`, and nothing checks that the set holds every variant | plan edited; put to the maintainer (ruling C.3); the root fix handed back |
| QM04-B05 | Low | invalid | the fact holds, the plan already says the property does not hold `prev`'s entries, and two effects hold them by list equality | nothing |
| QM04-B06 | Low | valid | with a record held, a higher rank onto it gets 0 answers where the count expects 1; the draft's comment said each part stays true | the model's comment says so (`quint/pachinko.qnt`, lines 878 to 882 at the work commit); the ticket's sentence is Departures, 11 |
| QM04-B07 | Low | valid | the same as QM04-C02 | QM04-C02's text is the one in the plan |
| QM04-B08 | Low | invalid | the fact holds, the runner reads no depth; the patch keeps the first append, the plan states the depth, and decision 0022 gives the reason to review | nothing |
| QM04-B09 | Med (triage: low) | valid | the draft's `verify.txt` still read 8 where the plan said 6 | the draft's bound set to 6; plan edited |

**Applied.** 23 edits, by a fresh subagent, one writer: 22 to `ai_tmp/qm04/plan.md` and
one to `ai_tmp/qm04/draft/verify.txt` (`ai_tmp/review/QM04-1/applied.md`). No tracked
file changed: its record shows an empty `git status --short`. **Put to the maintainer:**
QM04-B01, QM04-B02, QM04-B04, QM04-C03, QM04-C05, QM04-C07 and QM04-C08, ruled as C.1 to
C.7, and QM04-C04's question, ruled as B.4 with C.8 (Design rulings). **Handed back:** a
check in `scripts/verify-quint-model.py` that `rules` holds every variant of `Rule`
(QM04-B04; Handed back). **No second round:** no valid finding was high.

**Re-run.** Checkpoint 1 reviews a plan, so no gate's output belongs to it. What was run
after it, before the step-4 stop, is the measurement of the three proposals (rulings C.1
to C.3) together, on a scratch copy at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with
nothing tracked changed: the recipe on `ai_tmp/qm04/proposals/`, exit 0 in 289 s, each
of the two new mutants caught by the property it names.
`ai_tmp/qm04/proposals-verify.log`, whole; the log does not print the commit:

```text
verify-quint: ai_tmp/qm04/proposals: 1 instance, 28 properties, 9 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: pachinko_walk: Canary violated (11 s, port 55808)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (84 s, port 55839)
verify-quint: pachinko_walk: witness_PublisherJoins reached (8 s, port 55948)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (8 s, port 55961)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (7 s, port 55980)
verify-quint: pachinko_walk: witness_PublishNewKey reached (9 s, port 56001)
verify-quint: pachinko_walk: witness_Supersede reached (8 s, port 56018)
verify-quint: pachinko_walk: witness_DropStalePublish reached (8 s, port 56066)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (8 s, port 56083)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (7 s, port 56104)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (9 s, port 56116)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (10 s, port 56139)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (10 s, port 56159)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (10 s, port 56207)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (10 s, port 56219)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (8 s, port 56237)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (8 s, port 56254)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (8 s, port 56276)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (8 s, port 56290)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (7 s, port 56336)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (8 s, port 56353)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: ai_tmp/qm04/proposals: verified in 289 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
exit 0, 289 seconds
```

### Checkpoint 2: the diff

**Harness and model.** As checkpoint 1, with three lenses: conformance, breakage and
design. The same holds of what is on file: the three `findings-<lens>.md` files are
there under `Source: last-message`, each log has the same header and ends with the
reviewer's closing message, and the only "usage limit" text is in the reviewer's reads
of files that carry the review deltas. The `code-review` skill, at medium, ran beside
the checkpoint, not in its place.

**What was reviewed.** The uncommitted diff against `base`,
`7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` (`ai_tmp/review/QM04-2/diff.patch`), with the
outputs of steps 4 to 6, before the work commit. The raw files are under
`ai_tmp/review/QM04-2/`.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 5873 | 6: C01 to C06 |
| `breakage` | 6858 | 7: QM04-B01 to QM04-B07 |
| `design` | 9953 | 6: D01 to D06 |

**Findings and verdicts.** 19 ids, none high (`verdicts.md`, which holds
`verdicts-conformance-design.md` and `verdicts-breakage.md` whole). Two fresh subagents
triaged. Conformance and design: 12 ids, 11 valid and 1 invalid; three pairs are one
finding under two lenses, so 9 distinct findings, 8 valid and 1 invalid.

| Id | Sev | Verdict | Reason | What was done |
| --- | --- | --- | --- | --- |
| conformance C01 (= design D06) | Med | valid | decision 0022 said "No check says that a step must be answered"; `PublishAnsweredByOneRule` says so of a publish | decision 0022 edited, in one edit with breakage QM04-B03 |
| conformance C02 (= design D02) | Med | valid | Verification's `ls` and its loop named six patches, and the recipe takes the directory as the set, so a missing ruled-in patch left it green | the Verification script corrected; Departures, 8 |
| conformance C03 (= design D03) | Low (found Med) | valid | the two runs by hand could join a server on 8822 that they did not start, and the launch lines print only at verbosity 4 | the Verification script corrected; Departures, 8 |
| conformance C04 | Low | valid | decision 0022's line for `ShedVersionIsQueued` left out "by a publisher that has joined" | decision 0022 edited |
| conformance C05 | Low | valid | decision 0022 gave the deeper timings of the 27-property draft as if of the model under review | decision 0022 edited |
| conformance C06 | Low | valid | no saved output showed `just check-quint` or `just check-docs` on the changed tree | both run after the fixes, quoted below; Departures, 9 |
| design D01 | Med | valid | nothing tied a record's pocket key to `pockets`: by reading, a model whose guards sent a first publish to `PublishNewKey` passed all 28 properties | one conjunct in `effect_PublishNewKey`; the control and the recipe run, below |
| design D02 | Med | valid | the same as conformance C02 | as C02 |
| design D03 | Low | valid | the same as conformance C03 | as C03 |
| design D04 | Low | valid, no edit to the model | by reading, a join guard, a release guard or a claim guard that is too strong for one id passes every property with every witness reached | decision 0022 states the limit; `effect_PullFindsNoPocket` handed back |
| design D05 | Low | invalid | no model survives either scenario: every step pins `state.records` exactly, and the two fragments say what their comments say | nothing |
| design D06 | Low | valid | the same as conformance C01 | as C01 |

Breakage: 7 ids, all valid.

| Id | Sev | Verdict | Reason | What was done |
| --- | --- | --- | --- | --- |
| QM04-B01 | Med | valid | the same gap as conformance C02: the old loop's greps all pass over a copy of the green log with the two ruled-in mutants' lines removed | the Verification script corrected; Departures, 8 |
| QM04-B02 | Low (found Med) | valid | the same gap as conformance C03 | the Verification script corrected; Departures, 8 |
| QM04-B03 | Med | valid | the same sentence as conformance C01; and decision 0022 listed `ShedVersionIsQueued` among the properties that never catch a guard that is too strong | decision 0022 edited, in one edit with conformance C01 |
| QM04-B04 | Low | valid, record only | an entry seeded in both `state` and `prev` would pass every property, and the ruling's 28 properties leave no room for one on the start | the sentence below |
| QM04-B05 | Low | valid, record only | `hand5.sh` never tests that its property list is non-empty, and `hand5.out` shows only times | `hand5.sh` now refuses an empty list and prints each run's count line; its second run is quoted under Claims, B |
| QM04-B06 | Low | valid, record only | step 4's `just check-quint` on the stubbed model is not on record, and the stub is no longer in the tree | Departures, 9 |
| QM04-B07 | Low | valid | the higher-rank mutant's widened stale guard did not ask that the record is queued, so once QM05 holds a record the patch would break two things and still be reported caught for one | lines 1 and 19 of the patch edited; the recipe run again, below |

The `code-review` skill's eight findings, as `verdicts.md` records them:

| # | Finding | What was done |
| --- | --- | --- |
| 1 | `docs/reference/configuration.md:108` still said `max-steps=8` and that a bound is never lowered | the maintainer ruled the row in; corrected |
| 2 | the bound of 6 leaves no margin, and the ruling is recorded only in the diff | ruled on 2026-12-01; recorded here under Design rulings and Departures |
| 3 | decision 0022 gave the pass's time and not the whole recipe's | the recipe's total added to the bound's paragraph |
| 4 | `guard_ReleaseRequeuesPocket` has no joined conjunct | decision 0022 says why none is needed; the guard is QM02's and unchanged |
| 5 | the `Payload` comment said two publishes share a payload only if they are the same publish | reworded: only if they have the same arguments |
| 6 | decision 0022's Consequences omitted the pull's joined conjunct | added |
| 7 | the `Step` prefix departs from the README's "plus `Init`" | ruled; recorded here, and the README's sentence handed back |
| 8 | the rulings behind the joined conjunct exist only in the diff | recorded here under Design rulings |

**Applied.** By the lead, not by the triage subagents (Departures, 10), and each is in
the work commit: the conjunct in `effect_PublishNewKey` (design D01;
`quint/pachinko.qnt`, lines 647 to 649); the header and the second hunk of
`quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch` (breakage
QM04-B07); decision 0022 (conformance C01 with design D06 and breakage QM04-B03 as one
edit, conformance C04, conformance C05, and the code review's 3, 4 and 6); the `Payload`
comment (code review 5); and the `quint/verify.txt` row of
`docs/reference/configuration.md` (code review 1, ruled). The Verification script was
corrected in the file it runs from (conformance C02 and C03, design D02 and D03,
breakage QM04-B01 and QM04-B02). **Handed back:** `effect_PullFindsNoPocket` (design
D04; Handed back). **No second round:** no valid finding was high.

**The design reviewer's answer on what `step` offers**, which the acceptance criteria
ask for. Its Q4, from `ai_tmp/review/QM04-2/findings-design.md`, word for word, less its
list marker and wrapped here:

> **Q4 — No finding.** `step` offers all 72 publisher × pocket × record key × rank
> combinations in every `pachinko_walk` state. It chooses from the unchanged instance
> sets, and the lease choice is always nonempty. Pocket occupancy, counts, and stored
> rank do not restrict the choice or disable the publish branch. Refusals take the
> `unanswered` path. The full-deployment observation confirms one such publish.
> **Evidence:** `quint/pachinko.qnt:229–234,321–385,481–502,1010–1019`;
> `ai_tmp/qm04/hand5.out:15–18`.

**For the record, from the triage.** Breakage QM04-B04, on the start:

> That `init` is the empty deployment rests on reading it, quoted above, and on the one
> `[State 0]` the checker prints. No property says so: every property that reads `prev`
> holds a step's change, and an entry seeded in both `state` and `prev` would pass them
> all (checkpoint 2, QM04-B04). The Allium states no start until T47 states it as a
> rule.

Here `init` is quoted under Verification, below, not above. Design D01, the triage's
sentence with its last clause replaced by what was run: `effect_PublishNewKey` gained
one conjunct, that the pocket was in `prev` (design D01): without it a model whose
guards sent the first publish into a pocket to `PublishNewKey` created a record with no
pocket and passed all 28 properties. No mutant aims at the conjunct. That such a model
passed all 28 without the conjunct is by reading; no run of the finding's model on the
unfixed copy is on file. That the conjunct catches it was run: the finding's wrong model
on top of the fix, at 2 steps, exits 1 with a counterexample and one cross mark, on
`effect_PublishNewKey` (the re-run below). Design D04:

> By reading (design D04), three guards could be too strong for one id with every
> property passing and every witness reached: a join guard that refused one id, a
> release guard that refused one consumer, and a claim guard that refused one consumer
> while `guard_PullFindsNoPocket` answered it. Decision 0022 states the limit: a join, a
> pull and a release have no property that says a step must be answered. Handed back,
> for the next ticket that changes the pull: `effect_PullFindsNoPocket`, QM02's and
> unchanged here, does not state from `prev` that no pocket was queued (`requires:
> free.count = 0`), so a pull answered `NoPocketAvailable` while a pocket was queued
> passes every property.

**Re-run after the fixes**, at `7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` with
uncommitted changes, with a status list that names the 14 files of the work commit:
`just check-quint` exit 0; `just check-docs` exit 0; the port probe with its positive
control; the D01 control, exit 1; and `just verify-quint`, exit 0 in 287 s. `just
check-docs` was run twice, first through `tail -2` for its last lines and then alone for
its own exit status. `ai_tmp/qm04/after-cp2.out`, whole (its script is
`ai_tmp/qm04/after-cp2.sh`):

```text
commit 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4, with uncommitted changes:
 M docs/decisions/0022-quint-model-of-the-queue.md
 M docs/reference/configuration.md
 M quint/mutants/qm03-claim-ignores-held-lease.patch
 M quint/mutants/qm03-claim-leaves-pocket-queued.patch
 M quint/pachinko.qnt
 M quint/verify.txt
?? quint/mutants/qm04-equal-rank-publish-replaces-payload.patch
?? quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch
?? quint/mutants/qm04-identical-stale-publish-lost.patch
?? quint/mutants/qm04-new-key-reuses-position.patch
?? quint/mutants/qm04-new-pocket-counter-short.patch
?? quint/mutants/qm04-stale-publish-dropped-silently.patch
?? quint/mutants/qm04-supersede-moves-position.patch
?? quint/mutants/qm04-unjoined-publisher-opens-pocket.patch
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
check-quint exit 0
bg-validate-docs
Validated 50 pages and 51 canonical topics.
check-docs exit (of the pipeline's last command) 0
check-docs exit 0
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 18454 <user>    3u  IPv4 0xbfe051aae538e911      0t0  TCP 127.0.0.1:8822 (LISTEN)
positive control exit 0
probe: nothing listens on 8822 (lsof exit 1)
# design D01: the wrong model of the finding, on top of the fix, against effect_PublishNewKey at 2 steps
exit 1
[violation] Found an issue (6765ms).
  ❌ effect_PublishNewKey
error: found a counterexample
probe: nothing listens on 8822 (lsof exit 1)
verify-quint exit 0, 287 seconds
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: pachinko_walk: Canary violated (12 s, port 62103)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (81 s, port 62134)
verify-quint: pachinko_walk: witness_PublisherJoins reached (8 s, port 62234)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (8 s, port 62246)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (8 s, port 62258)
verify-quint: pachinko_walk: witness_PublishNewKey reached (8 s, port 62270)
verify-quint: pachinko_walk: witness_Supersede reached (8 s, port 62295)
verify-quint: pachinko_walk: witness_DropStalePublish reached (8 s, port 62314)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (8 s, port 62358)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (8 s, port 62371)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (8 s, port 62385)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (11 s, port 62397)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (9 s, port 62416)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (9 s, port 62442)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (10 s, port 62489)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (8 s, port 62504)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (8 s, port 62517)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (7 s, port 62529)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (8 s, port 62541)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (8 s, port 62567)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (7 s, port 62591)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: quint: verified in 287 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

### After checkpoint 2: the fixes reviewed

Checkpoint 2's reviewers read the diff before its findings were fixed, so one more
Codex (Sol) pass read the fixes alone: the 126-line diff between the reviewed diff and
the work commit, over `quint/pachinko.qnt`, the higher-rank mutant's patch, decision
0022 and `docs/reference/configuration.md`
(`ai_tmp/review/QM04-2/after-review.diff`). It ran after the record commit, `6264fdb`,
with the harness of the two checkpoints. It exited 0, its log has no usage-limit error,
and `findings-after-review.md` is there under `Source: last-message`.

It found nothing in the model or the patch: it read the new conjunct of
`effect_PublishNewKey` as the Allium's `requires: exists pocket`, and the patch's two
hunks as one change that `ShedVersionIsQueued` catches. It had two findings, both low,
and a fresh triager found both valid (`verdicts-after-review.md`):

| Id | Finding | Fix |
| --- | --- | --- |
| QM04-R1 | Decision 0022 gave the six-step figures of the runs before the commit, "about 80 s" and "about 290 s", and not the slower run at the work commit | The sentence keeps both figures and adds "the slowest six-step run took 100 s and 328 s" |
| QM04-R2 | The `quint/verify.txt` row of `docs/reference/configuration.md` said the pass "no longer fitted the job's time", and no pass at 8 steps ran to its end | The row now says "when the pass at 8 was estimated to overrun the job's time" |

The triager found the same claim as QM04-R2 in the comment in `quint/verify.txt`, "the
pass did not fit at 8". It now reads "the pass at 8 was estimated to overrun it". The
comment quoted under Verification is the work commit's and is as it was then.

The three fixes are one commit, `0b70c2f4d6976bba58bc46fcad70e10e93e62314`, the third
on the branch. It changes words only: no line of `quint/pachinko.qnt`, no patch and no
bound. At that commit, on a clean tree, `just verify-quint` and then `just check` ran,
each exiting 0. The lines below are selected, not one output: the Canary and the pass
are from the recipe's log, `ai_tmp/qm04/verify-0b70c2f.log`, and the rest from
`ai_tmp/qm04/after-review-0b70c2f.out`, less its two counts of `git status --short`
lines, its count of `caught by` lines and a blank line. The gate's own output is
`check-0b70c2f.log` beside them:

```text
0b70c2f4d6976bba58bc46fcad70e10e93e62314
verify-quint exit 0: 299 seconds
verify-quint: pachinko_walk: Canary violated (12 s, port 51039)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (79 s, port 51052)
verify-quint: quint: verified in 299 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
check exit 0
All checks passed and the worktree is unchanged.
```

The log has ten `caught by` lines, and `git status --short` was empty before and after.
This is the sixth whole run at six steps and the fifth with ten mutants: 286 s, 287 s,
289 s, 328 s and now 299 s, the pass 75 s to 100 s. The 100 s and 328 s that decision
0022 now names are still the slowest on this machine.

One thing these figures leave for the maintainer. Decision 0022 gives five minutes as
the time QM03 set for the recipe's step in CI, a landing criterion and not a timeout.
Four of the five runs with ten mutants are under 300 s here and the 328 s run is over.
QM03 measured CI as 5% to 15% slower than this machine; by that, every one of the five
is over 300 s there, between 300 s (286 s × 1.05) and 377 s (328 s × 1.15). That is an
estimate until the job runs, and it is far below the 15 of the job's 20 minutes at
which this ticket stops. Whether the five minutes still holds from QM04 on is not
ruled. The job has since run four times, and its recipe took 600 s, 342 s, 440 s and
445 s: In CI gives all four.

### In CI

The branch was pushed as `ticket/qm04-publish` at `aca1b87970cc74324dd4a342cb61953fc7004541`
and pull request 61 opened against `quint-spec`. Its ten checks passed, `quint`
among them (`ai_tmp/qm04/pr61-checks.out`). The `quint` job is
<https://github.com/BiscuitBin/pachinko/actions/runs/46837748866/job/143310296116>. It
tested the merge commit `23da6443f06a3a51f6f5deab6eb7b61526379718`, not the branch
head; its log's checkout line reads `HEAD is now at 23da644 Merge
aca1b87970cc74324dd4a342cb61953fc7004541 into 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`
(`ai_tmp/qm04/ci-log-46837748866.txt`). That job is the first measurement of this
change in CI, and it was slower than every estimate above. The job's steps, from `gh
run view 46837748866 --json jobs`, read from the run and not saved under `ai_tmp/`:

| Step | Began | Ended | Took |
| --- | --- | --- | --- |
| Checkout and the setup action | 08:02:53Z | 08:04:29Z | 96 s |
| The three installs | 08:04:29Z | 08:04:35Z | 6 s |
| `just verify-quint` | 08:04:35Z | 08:14:35Z | 600 s |
| The job, whole | 08:02:52Z | 08:14:42Z | 11 min 50 s |

Three lines of the recipe's 25 in the job's log, as `gh run view --log` printed them
with the timestamp cut; the log has ten `caught by` lines
(`ai_tmp/qm04/ci-pr61-verify.txt`):

```text
verify-quint: pachinko_walk: Canary violated (23 s, port 56203)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (194 s, port 41769)
verify-quint: quint: verified in 600 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

Against this machine's run at `0b70c2f` (299 s, the pass 79 s), the recipe took 2.0
times as long in CI and the pass 2.5 times; each witness took 15 s to 20 s against
about 8 s here. The estimates under Claims (claim 12) and under "After checkpoint 2" took QM03's
5% to 15% and gave 400 s to 447 s for the job and 300 s to 377 s for the recipe. Both
were wrong: the job took 710 s, and the recipe 600 s.

The push of the record of that run, `ebaeb917093cd240557faed22e3d5caca4d1c489`, ran
the job again:
<https://github.com/BiscuitBin/pachinko/actions/runs/47005505401/job/143909435703>,
which tested the merge commit `64e6eb84eb86c2a3bf3456ab9871a45618123774` (`HEAD is now
at 64e6eb8 Merge ebaeb917093cd240557faed22e3d5caca4d1c489 into
7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, `ai_tmp/qm04/ci-log-47005505401.txt`) and
passed. Of the other checks, `audit`, in its own workflow and not required, failed on a
yanked crate the branch does not touch (issue 62); the rest passed
(`ai_tmp/qm04/pr61-checks-ebaeb91.out`). The steps are from `gh run view 47005505401
--json jobs`, read from the run and not saved under `ai_tmp/`. It changed only the
ticket file, so the model, the patches and the bound were the same:

| Step | Began | Ended | Took |
| --- | --- | --- | --- |
| Checkout and the setup action | 00:42:44Z | 00:43:08Z | 24 s |
| The three installs | 00:43:08Z | 00:43:13Z | 5 s |
| `just verify-quint` | 00:43:13Z | 00:48:55Z | 342 s |
| The job, whole | 00:42:43Z | 00:48:58Z | 6 min 15 s |

The same three lines of its log, cut the same way; it too has ten `caught by` lines
(`ai_tmp/qm04/ci-pr61-verify-2.txt`):

```text
verify-quint: pachinko_walk: Canary violated (14 s, port 43831)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (100 s, port 38693)
verify-quint: quint: verified in 342 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

The push of the next record, `07749286fd35bff444b59ce988b68d4f7794be75`, ran it a third
time: <https://github.com/BiscuitBin/pachinko/actions/runs/47009069307/job/143921895033>,
which tested the merge commit `16671c66ac01d102b175b99ae062775c0adefb76` (`HEAD is now
at 16671c6 Merge 07749286fd35bff444b59ce988b68d4f7794be75 into
7cfd453b1d8fac56a2950b4ecccc6e109755ebd4`, `ai_tmp/qm04/ci-log-47009069307.txt`) and
passed; `audit` failed again on issue 62 and the other eight checks passed
(`ai_tmp/qm04/pr61-checks-0774928.out`). That push too changed only the ticket file.
The steps, from `gh run view 47009069307 --json jobs` (`ai_tmp/qm04/ci-run3-jobs.json`):

| Step | Began | Ended | Took |
| --- | --- | --- | --- |
| Checkout and the setup action | 01:08:44Z | 01:09:14Z | 30 s |
| The three installs | 01:09:14Z | 01:09:19Z | 5 s |
| `just verify-quint` | 01:09:19Z | 01:16:39Z | 440 s |
| The job, whole | 01:08:43Z | 01:16:44Z | 8 min 1 s |

The same three lines of its log, cut the same way; it has ten `caught by` lines
(`ai_tmp/qm04/ci-pr61-verify-3.txt`):

```text
verify-quint: pachinko_walk: Canary violated (16 s, port 44691)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (135 s, port 39167)
verify-quint: quint: verified in 440 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

The push of the record of the Astra and Carbon reviews,
`1186a81bfe72dbccafaf640c96724aeb57e3d213`, ran it a fourth time:
<https://github.com/BiscuitBin/pachinko/actions/runs/47493037820/job/145589874857>,
which tested the merge commit `bc0b720` (`HEAD is now at bc0b720 Merge
1186a81bfe72dbccafaf640c96724aeb57e3d213 into df3360476e0caaa669e4dbfd05c27f6edf3c9645`,
`ai_tmp/qm04/ci-log-47493037820.txt`) and passed; `audit` failed again on issue 62 and
the other eight checks passed (`ai_tmp/qm04/pr61-checks-1186a81.out`). By then
`quint-spec` had moved from `7cfd453` to `df33604`, the merge of pull request 66, which
adds and changes ticket files under `.scratch/` only, so this run checked the same model,
patches and bound on the newer base. The push changed only this file and decision 0022.
The steps, from `gh run view 47493037820 --json jobs` (`ai_tmp/qm04/ci-run4-jobs.json`):

| Step | Began | Ended | Took |
| --- | --- | --- | --- |
| Checkout and the setup action | 07:14:41Z | 07:15:08Z | 27 s |
| The three installs | 07:15:08Z | 07:15:13Z | 5 s |
| `just verify-quint` | 07:15:13Z | 07:22:38Z | 445 s |
| The job, whole | 07:14:39Z | 07:22:43Z | 8 min 4 s |

The same three lines of its log, cut the same way; it has ten `caught by` lines
(`ai_tmp/qm04/ci-pr61-verify-4.txt`):

```text
verify-quint: pachinko_walk: Canary violated (17 s, port 40497)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (144 s, port 40265)
verify-quint: quint: verified in 445 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

The first three merge commits have the base `7cfd453` as their other parent and the
fourth has `df33604`. So four CI runs of the same model took 600 s, 342 s, 440 s and
445 s for the recipe, and 194 s, 100 s, 135 s and 144 s for the pass. Against this
machine's 299 s, the recipe took 2.0, 1.14, 1.47 and 1.49 times as long; only the second
is inside QM03's 5% to 15%. The setup step's 96 s against 24 s, 30 s and 27 s suggests a
slow runner or a cold cache the first time, but nothing on file says which. Four runs do
not say which is usual.

What that leaves:

- The job took 11 min 50 s, 6 min 15 s, 8 min 1 s and 8 min 4 s, under the 15 of its 20
  minutes at which this ticket stops in every run, by about three minutes in the slowest. QM03's
  pull request, 60, gives its own CI runs of one recipe as 137 s, 181 s and 257 s (its
  description, read with `gh pr view 60` and not saved; QM03's notes quote only the
  137 s run), so runs that far apart are not unknown, and a runner slower than the
  first could cross 15 minutes.
- The recipe's step took 600 s, 342 s, 440 s and 445 s, over the five minutes QM03 set for it
  as a landing criterion in every run, and twice it in the slowest. Whether the five
  minutes still holds from QM04 on is not ruled.
- QM05 onward add rules and properties to the same job at the same bound. The time
  question behind ruling T comes back with them, and sooner than the local figures
  above suggested.

Nothing was changed for it: not the bound, a domain, a mutant or the job's timeout.

### After the hand-back: Astra and Carbon

At the maintainer's request on 2026-12-04, two more reviewers read the whole branch at
`07749286fd35bff444b59ce988b68d4f7794be75`, against the base, read-only and with the
same seven questions (`ai_tmp/review/QM04-3/brief-common.txt`): Codex (Astra,
`gpt-6-astra`), the conformance and breakage lenses with the series' command, and
Antigravity (Carbon, `gemini-4-carbon-high`, the model chosen by the lead), both lenses
in one run, told to run no shell command. Each exited 0 with a non-empty report and no
usage-limit error. Astra's breakage lens found nothing new; its conformance lens had
one finding and Carbon nine. Two fresh triagers ruled on all ten
(`ai_tmp/review/QM04-3/verdicts-model.md`, `verdicts-prose.md`):

| Id | Verdict | What changed |
| --- | --- | --- |
| C31 (Astra), F04 | valid, low | In CI names each run's URL and the merge commit it tested, says where each figure was read, and cites PR 60 for QM03's 181 s and 257 s |
| F01 | valid, medium | Departures 1 and decision 0022 say that 6 steps never reach two active leases; the runs below |
| F05 | partly valid, low | A paragraph under Verification and Departures 15 (ruled) |
| F06 | partly valid, low | "about half" is now the measured ratios; two sentences scoped to this machine or to their time |
| F02, F08 | for QM05 | Two bullets under Handed back |
| F03 | not a defect | Patches apply with exact context by design (decision 0022) |
| F07 | already disclosed | In CI's "What that leaves" and Handed back |
| F09 | out of scope | Files the branch does not touch, and Departures 8 |

F01 was argued from the guards: a consumer holding an active lease cannot claim, and a
claimed pocket is queued again only by a release that ends its lease, so two active
leases need a publisher, two consumers, two pockets and two claims, 7 steps. A scratch
copy that adds one observation, `twoActiveLeases` (two distinct leases, both active),
and nothing else (`ai_tmp/qm04/hand/two-leases.qnt`) checked it by hand, each run after
its own probe of port 8822, with the recipe's command less its `--server-endpoint`
(`ai_tmp/qm04/hand7.sh`, output `ai_tmp/qm04/hand7.out`):

```text
commit 07749286fd35bff444b59ce988b68d4f7794be75
typecheck exit 0
probe: nothing listens on 8822 (lsof exit 1)
two-leases-6: exit 1, 11 s: error: Observation not reached error: recipe `quint` failed on line 568 with exit code 1  State 0: Checking 1 state invariants
probe: nothing listens on 8822 (lsof exit 1)
two-leases-7: exit 0, 15 s: [observed] Observed twoActiveLeases, which stopped the run (13157ms).  State 0: Checking 1 state invariants
probe: nothing listens on 8822 (lsof exit 1)
lease-invariants-7: exit 0, 24 s: [ok] No violation found (21747ms).  State 0: Checking 2 state invariants
probe: nothing listens on 8822 (lsof exit 1)
```

The third run is the model itself, with `--invariants OneActiveLeasePerPocket
OneActiveLeasePerConsumer` at 7 steps: both hold where two active leases are first
reachable. None of the three logs has `Connecting with existing Apalache server`. The
maintainer ruled to disclose this and keep the bound at 6.

### Patches re-cut

Neither of the base's two patches was broken in the sense of failing to apply. With `git
apply --check`, both still apply to the committed model, at an offset of 213 lines. By
the executing agent's record the check ran in a copy outside the worktree, under a
neutral Git configuration. `ai_tmp/qm04/base-patches-apply.out`, whole; it does not
print the commit:

```text
Checking patch quint/pachinko.qnt...
Hunk #1 succeeded at 423 (offset 213 lines).
qm03-claim-leaves-pocket-queued (the base's patch on the committed model): git apply --check exit 0
Checking patch quint/pachinko.qnt...
Hunk #1 succeeded at 417 (offset 213 lines).
qm03-claim-ignores-held-lease (the base's patch on the committed model): git apply --check exit 0
```

- `quint/mutants/qm03-claim-ignores-held-lease.patch` was re-cut because, applied as it
  stood, its replacement line would also have dropped the joined conjunct this ticket
  added to the guard: a second mutation. The replacement line now begins `and {
  consumerHasJoined(state, consumer), queued_pockets(state).size() > 0, …`, so the
  mutant still drops only the active-lease conjunct. Its hunk header moved from line 204
  to line 417. Its header and its property, `OneActiveLeasePerConsumer`, are unchanged.
- `quint/mutants/qm03-claim-leaves-pocket-queued.patch` was re-cut only so that its hunk
  header names the model's lines, 423 for 210. Nothing else in the patch changed. Its
  header and its property, `OneActiveLeasePerPocket`, are unchanged.

No other patch existed at `base`. Both were caught by the property each names in every
green run quoted in these notes. The re-cut, between
`7cfd453b1d8fac56a2950b4ecccc6e109755ebd4` and
`43fae68eef0282d2accd4f66ca34216107df5ce1`, whole:

```text
$ git diff 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4 43fae68eef0282d2accd4f66ca34216107df5ce1 -- quint/mutants/qm03-claim-ignores-held-lease.patch quint/mutants/qm03-claim-leaves-pocket-queued.patch
diff --git a/quint/mutants/qm03-claim-ignores-held-lease.patch b/quint/mutants/qm03-claim-ignores-held-lease.patch
index 17cab5a..d2ac485 100644
--- a/quint/mutants/qm03-claim-ignores-held-lease.patch
+++ b/quint/mutants/qm03-claim-ignores-held-lease.patch
@@ -3,12 +3,12 @@
 # property: OneActiveLeasePerConsumer
 --- a/quint/pachinko.qnt
 +++ b/quint/pachinko.qnt
-@@ -204,7 +204,7 @@
+@@ -417,7 +417,7 @@
      List()

    action pull(consumer: str, limit: int): bool =
 -    if (guard_PullClaimsFrontPocket(state, consumer, limit)) {
-+    if (and { queued_pockets(state).size() > 0, state.pockets.get(frontPocket(state)).status == PocketQueued }) {
++    if (and { consumerHasJoined(state, consumer), queued_pockets(state).size() > 0, state.pockets.get(frontPocket(state)).status == PocketQueued }) {
        val pocket = frontPocket(state)
        all {
          state' = {
diff --git a/quint/mutants/qm03-claim-leaves-pocket-queued.patch b/quint/mutants/qm03-claim-leaves-pocket-queued.patch
index abf6d5b..8c33501 100644
--- a/quint/mutants/qm03-claim-leaves-pocket-queued.patch
+++ b/quint/mutants/qm03-claim-leaves-pocket-queued.patch
@@ -3,7 +3,7 @@
 # property: OneActiveLeasePerPocket
 --- a/quint/pachinko.qnt
 +++ b/quint/pachinko.qnt
-@@ -210,7 +210,6 @@
+@@ -423,7 +423,6 @@
          state' = {
            ...state,
            leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
exit 0
```

### Invariants checked and not mutation-tested

The recipe's own line, from Verification's run at
`43fae68eef0282d2accd4f66ca34216107df5ce1` (`ai_tmp/qm04/verify.log`, line 24 of 25; the
run exited 0, under Verification), whole. It names 19 of the 28 properties:

```text
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule
```

- Of this ticket's six invariants, four: `UniquePublisherId`, `UniqueConsumerId`,
  `OnePocketPerKey` and `OneRecordPerKeyPerPocket`. Each is true by representation and
  cannot fail, so no mutant can aim at it (ruling A.3; decision 0022, "What is true by
  representation").
- Of this ticket's six effects, five: `effect_PublisherJoins`, `effect_ConsumerJoins`,
  `effect_PublishIntoNewPocket`, `effect_PublishNewKey` and `effect_Supersede`.
- Of the three parts of guarantees, one: `PublishAnsweredByOneRule`, as the ticket says
  it would be.
- The other nine are QM02's and QM03's: `LeasedHasOneActiveLease`,
  `UnleasedHasNoActiveLease`, `UniquePocketPosition`, `PocketPositionsBelowNext`,
  `effect_PullClaimsFrontPocket`, `effect_PullFindsNoPocket`,
  `effect_ReleaseRequeuesPocket`, `FiredMatchesGuards`, which this ticket reworded, and
  `ActionsNameTheirLease_release`.

Aimed at by a mutant, each caught by the property it names in that run:

| Property | Mutant |
| --- | --- |
| `UniqueRecordPosition` | `qm04-new-key-reuses-position` |
| `RecordPositionsBelowNext` | `qm04-new-pocket-counter-short` |
| `QueuedRecordKeepsPosition` | `qm04-supersede-moves-position` |
| `ShedVersionIsQueued` | `qm04-stale-publish-dropped-silently` and `qm04-higher-rank-on-leased-pocket-shed-as-stale` |
| `effect_DropStalePublish` | `qm04-identical-stale-publish-lost` |
| `UnansweredStepChangesNothing` | `qm04-equal-rank-publish-replaces-payload` |
| `AnsweredStepIsByJoinedParty` | `qm04-unjoined-publisher-opens-pocket` |
| `OneActiveLeasePerConsumer` | `qm03-claim-ignores-held-lease`, re-cut |
| `OneActiveLeasePerPocket` | `qm03-claim-leaves-pocket-queued`, re-cut |

### Departures

1. The bound is 6, lower than the base's 8 (ruling T). That is against the ticket's
   design point 9, "It never lowers it", against the acceptance criterion "`--max-steps`
   is not below the base's" (ruling B.7), and against shared rule 5. It also costs
   coverage that was not put to the maintainer at ruling T: from the empty start two
   leases active at once need 7 steps, so at 6 `OneActiveLeasePerPocket` and
   `OneActiveLeasePerConsumer` can fail only on a mutant, where the seed reached two
   active leases in 2 steps (round 3, F01; the runs are under "After the hand-back:
   Astra and Carbon"). The maintainer ruled on 2026-12-04 to disclose it and keep 6.
2. The model has 28 properties and the ticket's list has 27; there are 8 QM04 mutants
   and the ticket lists 6. Two patches are outside the list of Files touched,
   `quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch` and
   `quint/mutants/qm04-unjoined-publisher-opens-pocket.patch` (rulings C.1 and C.2), and
   the "Says" cell of `ShedVersionIsQueued` in design point 8's table gained a clause.
3. Every variant of `Step` takes a `Step` prefix (ruling B.1), where the README says
   "one variant per top-level action, plus `Init`".
4. `FiredMatchesGuards`, a property QM02 owns, is reworded (rulings B.2 and C.3).
5. `docs/reference/configuration.md` changed, in one row, against the Non-goal "No
   change … to any page of the handbook other than decision 0022" (ruled during
   checkpoint 2).
6. Decision 0022 was edited beyond the three kinds of line the ticket's Files touched
   gives this ticket there (ruling B.4 with C.8; the sentences are listed under Design
   rulings).
7. The time stop came before checkpoint 1, so the maintainer was asked twice: once on
   the bound, and once at step 4.
8. Verification's script was run corrected, from `ai_tmp/qm04/verification.sh`, which is
   given whole under Verification with each corrected line marked `CORRECTED`. The two
   sentences the triage wrote for this entry follow the list. Beside them: the script
   ran with `.pixi/envs/default/bin` first on `PATH` and with `steps=6`; the file has a
   five-line comment at its head; and its last line, `echo "verification: every line
   passed"`, is added and is not marked.
9. Step 4's `just check-quint` on the stubbed model was run and passed, by the executing
   agent's record (`check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0`, exit 0),
   but its output was not saved to a file, and the stub is no longer in the tree. The
   red run on that tree is the saved evidence (Claims, A). Step 7's `just check-docs`
   was run before checkpoint 2, by the same record and not on file, and again after its
   fixes; the second is the one saved (`ai_tmp/qm04/after-cp2.out`, under Checkpoint 2).
10. Checkpoint 2's fixes to tracked files were applied by the lead, not by the triage
    subagents as the review deltas' "Triage and apply" has it: the model and the patches
    are the lead's to write. Checkpoint 1's were applied by a subagent.
11. The ticket's sentence "Each part is written to stay true when records are held" is
    true of two of the three parts. `PublishAnsweredByOneRule` takes QM05's named
    exception (checkpoint 1, QM04-B06), and the model's comment says so.
12. `staleReleaseRefused` needs 7 steps from the empty start. It was observed by hand at
    7, above the verified bound, and at 6 it is not reached
    (`ai_tmp/qm04/hand5-43fae68.out`, under Claims; ruling C.5).
13. `quint/traces/` does not exist (`test -e`, exit 1, under Base and branch), so that
    row of Files touched did not apply.
14. The runs by hand of step 5 were made twice: before checkpoint 2's fixes
    (`ai_tmp/qm04/hand5.out`) and again at the work commit on a clean tree
    (`ai_tmp/qm04/hand5-43fae68.out`). The second is the one quoted, with the first's
    two times for claim B. The green runs of steps 5 and 6 predate those fixes and are
    quoted as such; after the fixes the recipe ran again, twice (Checkpoint 2 and
    Verification).
15. `just check` on the newest record commit is shown at the stop and not quoted here,
    since a record cannot quote a run made after it (as QM02's notes did); the
    acceptance criterion "its last line and an empty `git status --short` are quoted"
    is met for it there. The earlier record commits' runs are under Verification
    (round 3, F05; the maintainer's ruling of 2026-12-04).

The two sentences for item 8, from
`ai_tmp/review/QM04-2/verdicts-conformance-design.md`:

> Verification's `ls` and its loop over the log named six mutants. They now name all
> ten, the two QM03 re-cuts and the two the ruling added included, each with the
> property that catches it, and the script reads the recipe's closing line for `10
> mutants`: the recipe takes the directory as the set, so a missing patch would
> otherwise leave a green run (checkpoint 2, conformance C02 and design D02).

And the second:

> Verification's two by-hand runs now pass `--verbosity=4`, and the script requires each
> log to hold Quint's and Apalache's four launch lines for `localhost:8822` once each
> and no `Connecting with existing Apalache server`, as the recipe requires of its own
> runs (checkpoint 2, conformance C03 and design D03). This narrows the gap and does not
> close it: a listener that takes the port between Quint's check and the spawned
> server's bind can still answer, which decision 0021 leaves open.

### Handed back

Not edited, because each is outside this ticket's Files touched:

- Shared rule 5, "a later ticket may raise it and never lowers it", in
  `.scratch/quint-model/README.md` (line 501) and in each of QM01 to QM13, and the
  sentences of QM05 to QM09 that assume a bound no lower than the base's (ruling B.6).
  Those found by `git grep` while these notes were written, which is not a full reading
  of the five tickets: QM05, line 747, "`--max-steps` is not below the base's"; QM06,
  line 546, and QM07, line 485, "it is never lowered"; QM08, lines 398, 650, 678 and
  830; and QM09, line 1062, "No bound is lower than at `base`". Three of them also say
  their deepest trace is above 6 steps: QM06, line 344, "the deepest needs 8 steps";
  QM07, line 282, 8 steps and a nine-step path; QM08, line 399,
  "`witness_ReviveParkedPocket` needs 8 steps".
- `.scratch/quint-model/README.md`, line 145: "one variant per top-level action, plus
  `Init`". Every variant now takes a `Step` prefix (ruling B.1), so this sentence, and
  any later ticket that writes `Init`, `Pull(…)` or `Release(…)` for a variant of
  `Step`, is stale.
- `scripts/verify-quint-model.py` could refuse a model whose `rules` is not the set of
  `Rule`'s variants (checkpoint 1, QM04-B04).
- `effect_PullFindsNoPocket`, QM02's and unchanged here, does not state from `prev` that
  no pocket was queued, so a pull answered `NoPocketAvailable` while a pocket was queued
  passes every property (checkpoint 2, design D04). For the next ticket that changes the
  pull.
- `OneActiveLeasePerConsumer`, QM02's and unchanged here, reads
  `consumer_active_leases`, the definition both pull guards read, and
  `effect_PullClaimsFrontPocket` does not state from `prev` that the consumer held no
  active lease, so a `consumer_active_leases` that missed a consumer's lease would let
  that consumer hold two while every property passes (round 3, F02). For the next
  ticket that changes the pull: QM05's design point 11 property closes it only if it
  reads `prev.leases` itself, not through `consumer_active_leases`.
- QM05's Verification has the two gaps checkpoint 2 closed in this ticket's
  (Departures, 8): its by-hand `verify` runs pass no `--verbosity=4` and check no
  launch lines for `localhost:8822`, and its `ls` and its loop over the log name one
  of the ten earlier patches and do not read the recipe's closing count of mutants
  (round 3, F08). For QM05's plan.
- An inference of the plan's, not a measurement: the cost follows how many branches
  `step` joins at each step, 14 here against 5 at `base`, so QM05 and later, which widen
  `step`, will meet the time limit at a shallower depth.
- The ticket's Open point "How deep a pass reaches" is now ruling T, which the later
  tickets inherit.

### Verification

At `43fae68eef0282d2accd4f66ca34216107df5ce1`, the work commit, on a clean tree: the
ticket's Verification script, corrected as Departures, 8 lists, ran whole from
`ai_tmp/qm04/verification.sh`, with `steps=6`. It exited 0. Its output is
`ai_tmp/qm04/verification-43fae68.out`, 1222 lines; its first line is the commit and its
last, `exit 0`, was printed by the command that ran the script, which was not saved to a
file. The script, whole, since `ai_tmp/` is not committed:

```sh
# The ticket's Verification, run from this file as one sh script from the
# repository's root, with .pixi/envs/default/bin first on PATH (so that `python`
# is pixi's, as QM03's Verification was run) and steps=6, the bound
# quint/verify.txt gives pachinko_walk. Lines corrected from the ticket's text
# are marked CORRECTED; the hand-back lists each under Departures.
set -eu
git rev-parse HEAD
: "${steps:?set steps to the --max-steps quint/verify.txt gives pachinko_walk}"
mkdir -p ai_tmp/qm04

# Every owned rule has its three definitions. grep -c exits 1 on a count of 0.
for rule in PublisherJoins ConsumerJoins PublishIntoNewPocket PublishNewKey Supersede DropStalePublish; do
  for prefix in guard_ effect_ witness_; do
    grep -c "${prefix}${rule}" quint/pachinko.qnt
  done
done
# CORRECTED: all ten patches, the two the ruling added and QM03's two included.
ls quint/mutants/qm03-claim-ignores-held-lease.patch \
  quint/mutants/qm03-claim-leaves-pocket-queued.patch \
  quint/mutants/qm04-supersede-moves-position.patch \
  quint/mutants/qm04-stale-publish-dropped-silently.patch \
  quint/mutants/qm04-identical-stale-publish-lost.patch \
  quint/mutants/qm04-new-pocket-counter-short.patch \
  quint/mutants/qm04-new-key-reuses-position.patch \
  quint/mutants/qm04-equal-rank-publish-replaces-payload.patch \
  quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch \
  quint/mutants/qm04-unjoined-publisher-opens-pocket.patch

just check-quint

# The port probe, as AP01 wrote it. lsof exits 1 when nothing matches.
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)' &
listener=$!
sleep 1
lsof -nP -iTCP:8822 -sTCP:LISTEN
kill "$listener"
wait "$listener" || true
sleep 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi

# The whole recipe, timed, and what it named.
start=$(date +%s)
just verify-quint >| ai_tmp/qm04/verify.log 2>&1
end=$(date +%s)
echo "verify-quint: $((end - start)) seconds"
grep -n 'timeout-minutes' .github/workflows/ci.yml
for name in witness_PublisherJoins witness_ConsumerJoins witness_PublishIntoNewPocket \
  witness_PublishNewKey witness_Supersede witness_DropStalePublish \
  witness_PullClaimsFrontPocket witness_PullFindsNoPocket witness_ReleaseRequeuesPocket \
  Canary PublishAnsweredByOneRule UnansweredStepChangesNothing; do
  grep -c -F "$name" ai_tmp/qm04/verify.log
done
# CORRECTED: each of the ten mutants, caught by the property the ticket and the
# ruling name, and the recipe's own count of them.
for pair in qm03-claim-ignores-held-lease=OneActiveLeasePerConsumer \
  qm03-claim-leaves-pocket-queued=OneActiveLeasePerPocket \
  qm04-supersede-moves-position=QueuedRecordKeepsPosition \
  qm04-stale-publish-dropped-silently=ShedVersionIsQueued \
  qm04-identical-stale-publish-lost=effect_DropStalePublish \
  qm04-new-pocket-counter-short=RecordPositionsBelowNext \
  qm04-new-key-reuses-position=UniqueRecordPosition \
  qm04-equal-rank-publish-replaces-payload=UnansweredStepChangesNothing \
  qm04-higher-rank-on-leased-pocket-shed-as-stale=ShedVersionIsQueued \
  qm04-unjoined-publisher-opens-pocket=AnsweredStepIsByJoinedParty; do
  grep -E "^verify-quint: ${pair%%=*}: caught by ${pair#*=} \([0-9]+ s, port [0-9]+\)\$" ai_tmp/qm04/verify.log
done
grep -E '^verify-quint: quint: verified in [0-9]+ s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs$' ai_tmp/qm04/verify.log

# One mutant by hand: red on the patched copy, green on the model, same command.
copy=ai_tmp/qm04/mutant.qnt
patch -o "$copy" -i quint/mutants/qm04-supersede-moves-position.patch quint/pachinko.qnt
just quint typecheck "$copy"
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
# CORRECTED: --verbosity=4, so that the log holds the CLI's launch lines.
if FORCE_COLOR=0 just quint verify --main=pachinko_walk --invariant=QueuedRecordKeepsPosition --max-steps="$steps" --verbosity=4 "$copy" >| ai_tmp/qm04/red.log 2>&1; then exit 1; else test "$?" -eq 1; fi
grep -F '[violation] Found an issue' ai_tmp/qm04/red.log
grep -F 'found a counterexample' ai_tmp/qm04/red.log
if grep -F 'reached a deadlock' ai_tmp/qm04/red.log; then exit 1; else test "$?" -eq 1; fi
mark=$(printf '\342\235\214')
grep -Fx "  ${mark} QueuedRecordKeepsPosition" ai_tmp/qm04/red.log
test "$(grep -c -F "$mark" ai_tmp/qm04/red.log)" -eq 1
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
# CORRECTED: FORCE_COLOR=0 and --verbosity=4.
FORCE_COLOR=0 just quint verify --main=pachinko_walk --invariant=QueuedRecordKeepsPosition --max-steps="$steps" --verbosity=4 quint/pachinko.qnt >| ai_tmp/qm04/green.log 2>&1
grep -F '[ok] No violation found' ai_tmp/qm04/green.log
if lsof -nP -iTCP:8822 -sTCP:LISTEN; then exit 1; else test "$?" -eq 1; fi
# CORRECTED (added): each by-hand run started its own server on 8822 and joined
# none, as the recipe asks of its own runs. once <grep option> <pattern> <log>:
# prints the matching line; fails unless there is exactly one.
once() { grep "$1" -- "$2" "$3"; test "$(grep -c "$1" -- "$2" "$3")" -eq 1; }
for log in ai_tmp/qm04/red.log ai_tmp/qm04/green.log; do
  once -Fx 'No running Apalache server found, launching...' "$log"
  once -Fx 'Launching Apalache server on localhost:8822' "$log"
  once -E '^Started Apalache server on pid=[0-9][0-9]*$' "$log"
  once -Fx 'The Apalache server is running on port 8822. Press Ctrl-C to stop.' "$log"
  if grep -F 'Connecting with existing Apalache server' "$log"; then exit 1; else test "$?" -eq 1; fi
done

just check
status=$(git status --short)
test -z "$status"
echo "verification: every line passed"
```

The output at `43fae68eef0282d2accd4f66ca34216107df5ce1`, from its first line up to the
output of `just check`: lines 1 to 86 of the file, less the seven echoed recipe lines.
In order: the commit; 18 counts, one for each of `guard_`, `effect_` and `witness_` of
the six rules; the ten patches; `just check-quint`'s line; the probe's positive control,
a listener on 8822, and the shell's line for killing it; the recipe's wall time; the
`timeout-minutes` lines, of which line 193 is the `quint` job's; 12 counts over the
recipe's log, for the nine witnesses, `Canary`, `PublishAnsweredByOneRule` and
`UnansweredStepChangesNothing`; each of the ten mutants with the property that caught
it; the recipe's closing line; the run by hand on the patched copy, red, and on the
model, green; and the four launch lines of each of those two runs' logs. A probe that
finds nothing on 8822 prints nothing, and so does the search for a deadlock and the
search for a joined server; each follows its positive control, and `set -eu` would have
stopped the script at any that failed:

```text
43fae68eef0282d2accd4f66ca34216107df5ce1
3
1
1
3
1
1
4
1
1
4
1
1
4
1
1
4
1
1
quint/mutants/qm03-claim-ignores-held-lease.patch
quint/mutants/qm03-claim-leaves-pocket-queued.patch
quint/mutants/qm04-equal-rank-publish-replaces-payload.patch
quint/mutants/qm04-higher-rank-on-leased-pocket-shed-as-stale.patch
quint/mutants/qm04-identical-stale-publish-lost.patch
quint/mutants/qm04-new-key-reuses-position.patch
quint/mutants/qm04-new-pocket-counter-short.patch
quint/mutants/qm04-stale-publish-dropped-silently.patch
quint/mutants/qm04-supersede-moves-position.patch
quint/mutants/qm04-unjoined-publisher-opens-pocket.patch
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
COMMAND     PID     USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
python3.1 31903 <user>    3u  IPv4 0xfabc0ff788c4d360      0t0  TCP 127.0.0.1:8822 (LISTEN)
ai_tmp/qm04/verification.sh: line 37: 31903 Terminated: 15          python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(5)'
verify-quint: 328 seconds
36:    timeout-minutes: 20
68:    timeout-minutes: 20
92:    timeout-minutes: 10
109:    timeout-minutes: 15
147:    timeout-minutes: 20
172:    timeout-minutes: 15
193:    timeout-minutes: 20
212:    timeout-minutes: 15
235:    timeout-minutes: 5
1
1
1
1
1
1
1
1
1
1
2
2
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (15 s, port 63013)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (12 s, port 63044)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (9 s, port 63601)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (9 s, port 63582)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (12 s, port 63305)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (8 s, port 63566)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (11 s, port 63454)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (12 s, port 63156)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (12 s, port 63268)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (8 s, port 63619)
verify-quint: quint: verified in 328 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
patching file 'quint/pachinko.qnt'
[violation] Found an issue (6891ms).
error: found a counterexample
  ❌ QueuedRecordKeepsPosition
[ok] No violation found (14961ms).
No running Apalache server found, launching...
Launching Apalache server on localhost:8822
Started Apalache server on pid=49904
The Apalache server is running on port 8822. Press Ctrl-C to stop.
No running Apalache server found, launching...
Launching Apalache server on localhost:8822
Started Apalache server on pid=50575
The Apalache server is running on port 8822. Press Ctrl-C to stop.
```

`just check`'s own output, lines 87 to 1219 of the file, is left out for length. The
file's last three lines, of which the first is `just check`'s last and the second the
script's, printed after `git status --short` printed nothing:

```text
All checks passed and the worktree is unchanged.
verification: every line passed
exit 0
```

The recipe's log from that run, at `43fae68eef0282d2accd4f66ca34216107df5ce1`:
`ai_tmp/qm04/verify.log`, whole, which the script wrote and whose closing line,
`verified in 328 s`, is the one the output above shows. `Canary` is violated on
`pachinko_walk`; every property is named; the six owned rules' witnesses and QM02's
three are reached from the empty start; each of the eight QM04 mutants and QM03's two is
caught by the property it names. The log holds no status of its own: `set -eu` would
have stopped the script had the recipe failed, and the script exited 0. The
`properties:` line is whole here; the `not mutation-tested:` line is whole under its own
heading:

```text
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release AnsweredStepIsByJoinedParty PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued
verify-quint: pachinko_walk: Canary violated (10 s, port 62630)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (100 s, port 62660)
verify-quint: pachinko_walk: witness_PublisherJoins reached (7 s, port 62803)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (9 s, port 62819)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (9 s, port 62849)
verify-quint: pachinko_walk: witness_PublishNewKey reached (10 s, port 62876)
verify-quint: pachinko_walk: witness_Supersede reached (9 s, port 62916)
verify-quint: pachinko_walk: witness_DropStalePublish reached (8 s, port 62931)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (9 s, port 62943)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (8 s, port 62958)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (9 s, port 62985)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (15 s, port 63013)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (12 s, port 63044)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (12 s, port 63156)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (12 s, port 63268)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (12 s, port 63305)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (11 s, port 63454)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (8 s, port 63566)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (9 s, port 63582)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (9 s, port 63601)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (8 s, port 63619)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId ...
verify-quint: quint: verified in 328 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

**What the work commit holds**, each read with `git show` or `git diff` at
`43fae68eef0282d2accd4f66ca34216107df5ce1`, for the acceptance criteria that ask for a
quote. Each block shows the command, the lines named, with `...` for the rest of its
output, and the command's status. `init` and the empty deployment (`quint/pachinko.qnt`,
lines 210 to 227): no publisher, no consumer, no pocket, no record, no lease and no
superseded record.

```text
$ git show 43fae68eef0282d2accd4f66ca34216107df5ce1:quint/pachinko.qnt
...
  // An empty deployment: nobody has joined, and nothing has been published.
  pure val emptyDeployment: State = {
    next_position: firstPosition,
    publishers: Set(),
    consumers: Set(),
    pockets: Map(),
    records: Map(),
    superseded: List(),
    leases: List(),
  }

  action init = all {
    state' = emptyDeployment,
    fired' = Set(),
    last' = StepInit,
    answer' = NoAnswer,
    prev' = emptyDeployment,
  }
...
exit 0
```

The seed removed, in the diff against `base`; the hunk is cut to the start's section:

```text
$ git diff 7cfd453b1d8fac56a2950b4ecccc6e109755ebd4 43fae68eef0282d2accd4f66ca34216107df5ce1 -- quint/pachinko.qnt
...
   // ---------------------------------------------------------------------------
   // Start
   // ---------------------------------------------------------------------------

-  // A seed, until publish and the joins are modelled: every consumer joined,
-  // and the pockets `a` and `b` queued with one queued record each, at the
-  // positions two PublishIntoNewPocket publishes leave (a pocket at n, its
-  // record at n + 1).
-  pure val seed: State = {
-    next_position: 4,
-    consumers: consumerIds,
-    pockets: Map(
-      "a" -> { status: PocketQueued, position: 0 },
-      "b" -> { status: PocketQueued, position: 2 }
-    ),
-    records: Map(
-      ("a", "k0") -> { status: RecordQueued },
-      ("b", "k0") -> { status: RecordQueued }
-    ),
+  // An empty deployment: nobody has joined, and nothing has been published.
+  pure val emptyDeployment: State = {
+    next_position: firstPosition,
+    publishers: Set(),
+    consumers: Set(),
+    pockets: Map(),
+    records: Map(),
+    superseded: List(),
     leases: List(),
   }

   action init = all {
-    state' = seed,
+    state' = emptyDeployment,
     fired' = Set(),
-    last' = Init,
+    last' = StepInit,
     answer' = NoAnswer,
-    prev' = seed,
+    prev' = emptyDeployment,
   }
...
exit 0
```

The header's "Not yet modelled" list (lines 22 to 38, shown from line 18). It has no
line for publish or for the joins, and has lines for `DeferBehindHeldVersion` with the
held case of `Supersede` (QM07), `ReviveIdlePocket` (QM06), `ReviveParkedPocket` (QM08)
and `consecutive_expiries` (QM08). The paragraph above it in the header says the publish
rules read no size:

```text
$ git show 43fae68eef0282d2accd4f66ca34216107df5ce1:quint/pachinko.qnt
...
// The four publish rules read no size: no guard below counts the pockets, the
// records or the superseded queue, so none refuses a publish for capacity. That
// is shown by reading the four guards, not by a property.
//
// Not yet modelled
//
// One line for each behaviour the Allium allows and the model lacks, with the
// ticket that adds it. That ticket deletes the line.
//
// - A pull with a positive limit, `oldest` and `max_pull_batch`: `pullLimits` holds no positive limit, so every batch is empty (QM05)
// - PullWithinLease: a pull by a consumer that holds a lease is a step no rule answers (QM05)
// - HoldRecord, the held set, the `Handed` chain of a pull, and the `Freed` chain of a release with RequeueUnsettledRecord, which answers it for an unsettled record (QM05)
// - Ack, nack and renew, a record's mark, the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)
// - ReleaseIdlesEmptyPocket and ReviveIdlePocket: no release idles a pocket, and no pocket is idle (QM06)
// - The `PocketTouched` of PublishNewKey and Supersede, answered by ReviveIdlePocket: no pocket is idle, so no publish revives one (QM06)
// - What `ending_records` holds: it is empty, so every release that a rule answers requeues its pocket (QM06 and QM07)
// - DeferBehindHeldVersion, and the held case of Supersede, a held record with a version already deferred: no record is held, so Supersede has its queued case only (QM07)
// - Deferral behind a held version, with SupersedeUnsettledHeldVersion, ConsumeAckedVersionQueueDeferred and DeadLetterNackedVersionQueueDeferred, which answer `Freed` where a newer version is deferred (QM07)
// - The lapse, parking and its revival, and `consecutive_expiries`: no lease expires, and no pocket is parked (QM08)
// - The `PocketTouched` of PublishNewKey and Supersede, answered by ReviveParkedPocket: no pocket is parked, so no publish revives one (QM08)
// - The clock, every timestamp, the TTLs and decay (QM09)
...
exit 0
```

The instance and its bound. No domain is shrunk: publishers `p0` and `p1`, consumers
`c0` to `c2`, pockets `a`, `b` and `c`, record keys `k0` to `k2`, ranks 0 to 3 and pull
limits -1 and 0. The bound is 6, below the base's 8 (Departures, 1). The instance is the
file's last 11 lines, from line 1013; `quint/verify.txt` is whole:

```text
$ git show 43fae68eef0282d2accd4f66ca34216107df5ce1:quint/pachinko.qnt
...
module pachinko_walk {
  import pachinko(
    publisherIds = Set("p0", "p1"),
    consumerIds = Set("c0", "c1", "c2"),
    pocketKeys = Set("a", "b", "c"),
    recordKeys = Set("k0", "k1", "k2"),
    ranks = Set(0, 1, 2, 3),
    pullLimits = Set(-1, 0),
    firstPosition = 0
  ).*
}
exit 0
$ git show 43fae68eef0282d2accd4f66ca34216107df5ce1:quint/verify.txt
# The bounds just verify-quint checks each instance module of quint/pachinko.qnt at
# (decision 0022). One line per instance: the module's name, one space,
# max-steps=<n>. Every instance needs a line, and every line an instance. A later
# change may raise a bound and never lowers one (shared rule 5 of the Quint model
# series); one that cannot fit the CI job's time stops and asks. QM04 asked: from
# an empty start the pass did not fit at 8, and on 2026-12-01 the maintainer ruled
# 6 for pachinko_walk, the one bound lowered (decision 0022).
pachinko_walk max-steps=6
exit 0
```

Decision 0022 at the work commit has its line for each invariant true by representation
in the four bullets of "What is true by representation", and its lines for the ruling on
design point 1 and for the counter's first value in the two bullets of "Where the Allium
is silent".

`just check` on each record's commit ran after that commit, so its output cannot be
quoted in the record it checks: the lead shows its last line and an empty `git status
--short` at the stop. It ran on `6264fdb`, `847110b`, `aca1b87`, `ebaeb91`, `0774928`
and `1186a81`; each output ends `All checks passed and the worktree is unchanged.`, the
last five with `just check` exiting 0, and `git status --short` printed no line
(`ai_tmp/qm04/final-check-<commit>.out`; only the files of `6264fdb` and `1186a81` print
their commit and the status themselves, and `6264fdb`'s command, piped into `tail -3`,
kept no exit status). The run at `1186a81`, the record of the Astra and Carbon reviews:

```text
1186a81bfe72dbccafaf640c96724aeb57e3d213
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
check exit 0
git status --short:
(end of status)
```

`daa99d7b690d22be13664d724981c807330341b9` was not gated on its own; `0774928`, which follows it and changes only this
file, was.

## Open points

- **A party that has not joined.** The Allium does not say what a publish, a pull or a
  release naming an id that never joined does (design point 1; finding 4 of
  `double/SPEC-NOTES.md`, as `tickets/T45-drop-joining.md` cites it). The maintainer
  rules at step 4. The ruling stands until T45 lands and removes the question.
- **The counter's first value.** The Allium gives none (design point 2). The maintainer
  rules at step 4; T47 settles it in the Allium.
- **The three parts later.** QM07 owns the three guarantees and, as the README has it,
  keeps these three properties beside them. `PublishAnsweredByOneRule` gains a named
  exception in QM05, which QM07 removes.
- **By representation or falsifiable.** Design point 3. The maintainer rules at step 4.
- **How deep a pass reaches.** A green run says no property fails within `--max-steps`
  steps of the empty start. The bound this ticket sets is the deepest witness or mutant,
  no more. Whether to spend more of the CI budget on depth is the maintainer's, with
  step 6's wall time in hand.
