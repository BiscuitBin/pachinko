---
id: T45
title: "Drop joining for publishers and consumers; a caller-supplied consumer id stays, accepted on first use"
status: done
depends_on: []
parallel_with: []
branch: ticket/t45-drop-joining
estimated_size: L
---

# T45: Drop joining for publishers and consumers; a caller-supplied consumer id stays, accepted on first use

## Context

`docs/specs/pachinko.allium` has two rules under "Identity", `PublisherJoins` and
`ConsumerJoins`. Each creates an entity, `Publisher` or `Consumer`, and every other
trigger takes one of those entities: `Publish(publisher, …)`, `Pull(consumer, limit)`,
and `Ack`, `Nack`, `Renew` and `Release` with a `consumer`. Nothing in the module says
what an id that never joined does. Both implementations refuse it before any rule runs,
with refusals the module does not state.

A Python double of the library, `double/`, was built from the specification alone, and
its notes, `double/SPEC-NOTES.md`, put that gap to the maintainer as finding 4 (notes
N10, N18 and N22), and a second join with a taken id as part of finding 5 (note N12).
The maintainer ruled on both on 2026-11-24. This ticket lands the ruling in the
specification, the library, the service, the double and the handbook.

Nothing in this ticket re-opens the ruling. A finding that the ruling is wrong goes to
the maintainer as a question, never into a fix.

### The ruling (2026-11-24): drop joining

Joining is dropped, for publishers and for consumers.

- **Why.** The maintainer's reason: joining was never wanted, nothing plans to use it,
  the first use is one consumer with many workers and one or a few publishers, and it
  can be added later with intent. Keep things as simple as the goals allow.
- **Removed.** The rules `PublisherJoins` and `ConsumerJoins`; `entity Publisher` and
  the publisher argument of `Publish`; the invariants `UniquePublisherId` and
  `UniqueConsumerId`; the `UnknownPublisher` and `UnknownConsumer` refusals; the join
  routes of the HTTP surface.
- **Kept.** A caller-supplied consumer id on pull, renew, ack, nack and release,
  accepted on first use with no registration. `Lease.consumer`, `DeadLetter.nacked_by`,
  and one lease per consumer id.
- **A stated consequence, which the specification must say.** Two workers that send the
  same consumer id share one lease, and nothing catches that mistake once the join's
  refusal of a taken id is gone.
- **N12 is moot.** Whether a second join with a taken id is refused or succeeds and
  changes nothing has no subject once there is no join.

### What the ruling leaves open

Step 1 puts each of these to the maintainer. None is assumed, and no step before the
answers chooses one.

1. **How a consumer exists in the specification without a join.** Not ruled. It is
   either a `Consumer` entity created on first use, or a plain id value. The answer
   decides `Lease.consumer`, `facing consumer: Consumer` on the `Consuming` surface,
   `DeadLetter.nacked_by` and the `OneActiveLeasePerConsumer` invariant. "The options
   for the consumer" below gives the specification text each implies.
2. **What the `Publishing` surface faces.** It says `facing publisher: Publisher`, and
   the ruling removes `entity Publisher`. By validation rule 28 (below) the clause
   cannot stay as written. Two forms are open: the surface has no `facing` clause, which
   the reference allows since every clause is optional; or it faces a placeholder,
   `external entity Publisher {}`, which is a declaration the ruling did not name. Each
   trial diff of step 1 says which form it used, and the question is asked whichever
   the checker accepts.
3. **The publish routes' shape.** The ruling names "the join routes". Two publish routes
   also carry a publisher id: the batch route's path,
   `POST /publishers/{publisher_id}/publish`, and the single publish's body field
   `publisher_id`. Their new shape is not ruled: the batch route's new path, and whether
   a body that still sends `publisher_id` is ignored or refused. Neither body type sets
   `deny_unknown_fields` today, so serde would ignore the field if it were only removed
   from the struct.
4. **What a never-seen consumer id is answered.** Ruled: a pull by it is accepted. Not
   ruled, and each follows from point 1: what the lease read answers for an id that
   holds no lease and never pulled (today `Queue::lease_view` refuses it with
   `PullError::UnknownConsumer`, the only variant that method can return, and the route
   answers 404); and what an ack, nack, renew or release by such an id answers (with the
   join check gone, the Rust's next checks give `LeaseNotActive` for a lease id that is
   not active and `LeaseNotYours` for another consumer's lease, and the double gives
   `LeaseFenced` for both). The names and the order of the lease refusals are not this
   ticket's: see "Other tickets" below.
5. **The scenario ids S009 and S010.** Both scenarios go with the joins. The catalog,
   `docs/reference/testing.md`, says "The 93 scenarios" and states no rule for an id
   whose scenario is removed: leave a gap, keep a row marked removed, or renumber.
6. **How decision 0019 is revised.** See "Decision 0019" below.
7. **The base branch.** See the last bullet of "What exists today".

### The options for the consumer

The facts come from `allium-skill-reference/allium/language-reference.md`; read its
sections "External entities", "Join lookups", "Existence", "Entity creation" under
"Postconditions (ensures)", "Actor declarations", "Surface structure" and "Validation
rules" before step 1.

- Validation rule 28: a type in a `facing` clause must be a declared `actor` type or an
  entity type, internal, external or imported. An actor's `identified_by` has the form
  `EntityType where condition`. So a plain `String` cannot be what a surface faces.
- Validation rule 29: every field in `exposes` must be reachable from a binding the
  surface declares with `facing`, `context` or `let`. Every clause of a surface is
  optional.
- A lookup `Consumer{id: consumer_id}` must match at most one entity; where the fields
  do not identify one instance, the specification is ambiguous.
- An external entity "defines its structure but not its lifecycle", and the checker
  warns where one is referenced.

Each sketch below was written from the reference and has not been run through the
pinned checker. Step 1 runs each and quotes the result beside it.

**Option A: a `Consumer` entity created on first use.** `entity Consumer` stays, with
its `leases` and `active_leases`. `Lease.consumer: Consumer`,
`DeadLetter.nacked_by: Consumer`, `facing consumer: Consumer` and
`OneActiveLeasePerConsumer` (`for c in Consumers: c.active_leases.count <= 1`) stay as
written. A trigger that takes a `Consumer` cannot be formed for an id with no entity,
which is the gap N10 and N18 reported, so the consumer triggers take the id and a rule
creates the entity:

```text
rule ConsumerFirstSeen {
    when: Pull(consumer_id, limit)
    requires: not exists Consumer{id: consumer_id}
    ensures: Consumer.created(id: consumer_id)
}
```

What Option A leaves for the maintainer:

- Which actions create a `Consumer`: a pull that claims a pocket only, or also a pull
  that finds none (`PullFindsNoPocket`), or a refused ack.
- The sketch shares the `Pull` trigger with the three Pull rules, whose guards the
  module states are disjoint; the creation may have to sit inside those rules instead.
- The lookup by id needs ids to be unique, which is what `UniqueConsumerId` states, and
  the ruling removes that invariant. Put this to the maintainer as a question; do not
  keep or drop the invariant on your own reading.
- No rule removes a `Consumer`, so the set grows with every id ever used, and the
  service has no authentication (`docs/explanation/security-model.md`).
- A caller that has not yet pulled has no entity for the surface to face, so what the
  lease read answers for it is still unstated.

**Option B: a plain id value.** `entity Consumer` goes, with `leases` and
`active_leases`. The fields become `Lease.consumer: String` and
`DeadLetter.nacked_by: String`. The rules keep their text: `Lease{consumer: consumer,
status: active}` and `lease.consumer = consumer` then compare ids. The invariant is
written pairwise over leases, as `OneActiveLeasePerPocket` is:

```text
invariant OneActiveLeasePerConsumer {
    for a in Leases:
        for b in Leases:
            a != b and a.status = active and b.status = active
                implies a.consumer != b.consumer
}
```

What Option B leaves for the maintainer:

- By rule 28 the `Consuming` surface cannot face a `String`. It either omits `facing`,
  or faces a placeholder (Option C).
- With no `facing` binding, rule 29 needs another binding for the surface's `exposes`
  and for `let leases = Leases where consumer = consumer and status = active`. A
  `context lease: Lease where status = active` binds one, but a surface with a
  `context` is absent when no entity matches, and a consumer with no lease must still
  be offered `Pull`.
- The field's name, `consumer` or `consumer_id`.

**Option C: an entity the module references and does not govern.** A sub-form to ask
about, not a third model the ruling named. `external entity Consumer { id: String }`
replaces `entity Consumer`; `Lease.consumer`, `nacked_by` and
`facing consumer: Consumer` keep their text, and the module creates no `Consumer` and
states no lifecycle for one, which reads close to "accepted on first use with no
registration". Unverified, for step 1 to check: whether an external entity may carry
the `leases` and `active_leases` relationships; whether `for c in Consumers` ranges
over an external entity; and whether the checker's warning on an external reference
fails `just check-specs` or `just analyse-specs`.

Under every option the specification says, in the `Consuming` surface or beside
`OneActiveLeasePerConsumer`, that two workers sending one id share one lease and that
nothing detects it.

### What exists today

Re-read each at step 2; these were true when the ticket was written. Line numbers are
of the branch `build-python-double` on 2026-11-24.

The specification, `docs/specs/pachinko.allium`:

- The header's Includes line names `Publisher` and `Consumer` (line 14); the Vocabulary
  defines both as parties (lines 53 to 55). The terms stay; the entities are in
  question.
- `entity Publisher` (line 111) and `entity Consumer` with `leases` and `active_leases`
  (lines 115 to 120). `DeadLetter.nacked_by: Consumer` (line 248) and
  `Lease.consumer: Consumer` (line 259).
- The section "Identity" with `PublisherJoins` (line 306) and `ConsumerJoins`
  (line 312).
- Five rules take `Publish(publisher, pocket_key, record_key, rank, payload)`, at lines
  338, 369, 392, 422 and 439. No rule reads `publisher`.
- `Pull(consumer, limit)` at lines 512, 528 and 570, and `lease.consumer = consumer` in
  `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`,
  `ReleaseRequeuesPocket` and `ReleaseIdlesEmptyPocket` (lines 604 to 695).
  `nacked_by: lease.consumer` at lines 916 and 940.
- `UniquePublisherId` (line 1006), `UniqueConsumerId` (line 1012) and
  `OneActiveLeasePerConsumer` (line 1037). The module has 35 invariants: 20 at the top
  level and 15 inside entities (`rg -c '^\s*invariant ' docs/specs/pachinko.allium`
  prints 35).
- `surface Publishing` faces `publisher: Publisher` and provides
  `PublisherJoins(publisher_id)` (lines 1109 to 1114). `surface Consuming` faces
  `consumer: Consumer`, binds `let leases = Leases where consumer = consumer and status
  = active`, and provides `ConsumerJoins(consumer_id)` (lines 1150 to 1173).

The library, `crates/libpachinko/`:

- `src/queue.rs`: the registries `publishers: BTreeSet<PublisherId>` (line 112) and
  `consumers: BTreeMap<ConsumerId, Option<LeaseId>>` (line 114), which is also the index
  of each consumer's active lease; `publisher_joins` (line 190) and `consumer_joins`
  (line 217); `lease_view` returning `Result<Option<LeaseView>, PullError>` (line 253);
  `active_lease`, which raises `PullError::UnknownConsumer` (line 266).
- `src/queue/publish.rs`: `publish(&mut self, publisher_id: &PublisherId, …)` and its
  `UnknownPublisher` check (lines 62 to 69).
- `src/queue/pull.rs`: `pull` calls `active_lease` (line 63) and a claim writes the
  registry (line 119). `src/queue/renew.rs`: `authorise` checks the registry before the
  lease (lines 162 to 171), and a release writes it (line 110). `src/queue/expiry.rs`
  line 151 clears it on a lapse. `src/queue/leases.rs`: `check` answers
  `LeaseNotActive`, then `LeaseNotYours` (lines 71 to 84).
- `src/error.rs`: `JoinError` with `PublisherExists` and `ConsumerExists` (lines 16 to
  22), `PublishError::UnknownPublisher` (line 38), `PullError::UnknownConsumer`
  (line 78), `LeaseActionError::UnknownConsumer` (line 141), and their unit tests.
- `src/ids.rs`: `PublisherId` (line 73), documented by `UniquePublisherId`, and
  `ConsumerId`, documented by `UniqueConsumerId` (line 77).
- `src/queue/inspect.rs`: `Snapshot.publishers` (line 74) and `Snapshot.consumers`
  (line 76), both public fields.
- `src/lib.rs`: the interface table's two join rows and every refusal column that names
  `UnknownPublisher` or `UnknownConsumer` (lines 22 to 30); the exports of `JoinError`
  (line 124) and `PublisherId` (line 128).
- Doctests and unit tests that join before they act, in `src/lib.rs`, `src/queue.rs`,
  `src/queue/expiry.rs`, `inspect.rs`, `publish.rs`, `pull.rs`, `renew.rs`, `settle.rs`
  and `types.rs`. Find them with the removed-names search under Verification.
- `tests/queue/identity.rs`: S009 `a_publisher_joins_once` (line 92), S010
  `a_consumer_joins_once` (line 114), and two untagged tests of the unknown-id refusals
  (lines 131 and 150). `tests/queue/settle.rs`: the `"nobody"` cases of S042 (line 115)
  and S049 (line 358). `tests/queue/lease.rs`:
  `an_unknown_consumer_is_refused_before_any_lease_guard` (line 339).
- `tests/queue/fixture.rs`: the checks `unique_publisher_id` (line 379),
  `unique_consumer_id` (line 383) and `one_active_lease_per_consumer`, which also holds
  the registry to the leases (lines 488 to 506). `tests/queue/invariants.rs`: the
  "all 35 invariants" in the module doc (line 3), the obligation tags at lines 411, 412
  and 416, and the reach labels `publish
  UnknownPublisher` and `pull`, `ack`, `nack`, `renew` and `release UnknownConsumer`
  (lines 498 to 529). `tests/queue/walk.rs` and `tests/queue/walk/model.rs`: the join
  steps and the model's unknown-id predictions; `walk.rs` lines 36 to 38 keep a
  publisher and a consumer unjoined so the refusals are reachable.
- `benches/workloads.rs`: `joined()` (line 109) joins one publisher and one consumer.
- `README.md` of the crate: the signatures and the refusal table (lines 26 to 50) and
  the example (lines 117 to 126).
- No `libpachinko-v*` tag existed in the drafting worktree (`git tag --list` printed
  nothing), so `just semver` compares against the merge base with `main`. Unverified
  for the day the ticket runs; step 2 checks.

The service, `crates/pachinko/`:

- `src/http.rs`: the routes `POST /publishers/{publisher_id}` and
  `POST /consumers/{consumer_id}` (lines 95 and 96) and their handlers (lines 511 to
  529); the batch route `POST /publishers/{publisher_id}/publish` (lines 98 to 101);
  `PublishBody.publisher_id` (line 397); the `Refusal` variants `PublisherExists`,
  `ConsumerExists`, `UnknownPublisher` and `UnknownConsumer`, their statuses and their
  codes `publisher_exists`, `consumer_exists`, `unknown_publisher` and
  `unknown_consumer` (lines 132 to 305); and the unit tests of each.
- `src/http/batch.rs`: the batch handler, which takes the publisher from the path.
- `src/actor.rs`: the commands `PublisherJoins` and `ConsumerJoins` (lines 62 to 71),
  the handle's `publisher_joins` and `consumer_joins` (lines 236 to 254), the
  `publisher_id` each publish command carries, `publish_each` (line 543), and unit
  tests that use a join as their filler command.
- `src/serve.rs`: tests that send `POST /publishers/p` and a body with `publisher_id`
  (lines 429 and 761).
- `tests/http.rs`: the `join` helper (line 77) and `joined` (line 156); the 409 and 404
  assertions (lines 333 to 344); the four `…_by_an_unjoined_consumer_is_unknown_consumer`
  tests (lines 617 to 654). `tests/batch_publish.rs`: `join` (line 85), `joined`
  (line 191) and `an_unjoined_publishers_batch_lands_nothing_and_shape_checks_come_first`
  (line 410).

Outside the workspace:

- `loadgen/src/client.rs`: `join_publisher` (line 108), `join_consumer` (line 114), the
  `publisher_id` body field (line 128) and the batch path (line 148).
  `loadgen/src/workloads.rs` (lines 183 to 195) and `loadgen/src/probe.rs` (lines 67,
  68, 147 and 188) call them. `loadgen/src/main.rs` line 26 prints the batch path.
  `loadgen/` is outside the workspace; `just test-loadgen` runs its tests and
  `just check` does not.
- `fuzz/fuzz_targets/` names no publisher, consumer or join.
- `.github/`, `.agents/`, `.claude/`, `.codex/`, `scripts/`, `Dockerfile` and `Justfile`
  name no join, no removed refusal, no `/publishers/` or `/consumers/` path and neither
  S009 nor S010 (`rg --hidden` over them printed nothing).

The double, `double/` (on `build-python-double` only):

- `pachinko_double/identity.py`: both joins, their triggers and tables.
  `pachinko_double/queue.py`: `publisher_joins` and `consumer_joins` (lines 239 to 243),
  the `UnknownPublisher` gate (line 250), the `UnknownConsumer` gate (line 342), and the
  `publishers` and `consumers` maps (lines 71 and 72).
- `pachinko_double/refusals.py`: `PublisherAlreadyJoined`, `ConsumerAlreadyJoined`,
  `UnknownPublisher` and `UnknownConsumer`; `exceptions.py` re-exports them.
- `pachinko_double/model.py`: `Publisher` and `Consumer` (lines 60 to 66).
  `pachinko_double/inspection.py`: `Snapshot.publishers` and `consumers` (lines 73 and
  74), `active_leases_by_consumer` indexed from `consumers` (line 105), and
  `_refuse_dangling_references`, which refuses a lease or a dead letter that names a
  consumer the snapshot does not hold (lines 110 to 126).
- `pachinko_double/invariants.py`: the header's "35 invariants" (line 3),
  `UniquePublisherId` (line 231), `UniqueConsumerId` (line 238) and
  `OneActiveLeasePerConsumer`, which ranges over `s.consumers` (line 266).
- `tests/test_identity.py` (S009, S010), `tests/fixtures.py` (line 169 and the joins at
  187 to 189), `tests/test_interface.py` (lines 43 to 46), `tests/test_invariants.py`
  (the "35" at line 1 and the controls at lines 183, 188 and 212), and the
  `impl-choice` tests the notes name: `tests/test_publish.py` line 47 (N10),
  `tests/test_pull.py` line 77 and `tests/test_settle.py` line 60 (N18),
  `tests/test_settle.py` line 207 and `tests/test_ack_nack.py` lines 91, 118 and 288
  (N22).
- `README.md`: the guide's apply-flow text and figure (lines 67 to 80), the exceptions
  table (line 102), the rule cascade (lines 320 and 321), the invariant table (lines 395
  to 400), the walkthrough's joins (lines 500 to 502) and "the 35 invariants" (line 26).
- `SPEC-NOTES.md`: findings 4 and 5, notes N10, N12, N18 and N22, the gate figure under
  N10, the figure under N15 that begins with "consumer joined?", N20's sentence
  comparing an unknown lease id with an unknown consumer, N28's example of a join, and
  the rulings table's row for finding 4.

The handbook and the root:

- `docs/reference/testing.md`: "all 35 invariants" (lines 134 and 469), "two
  publishers, three consumers" in the walk's domains (line 128), "The 93 scenarios"
  (the catalog's first line), rows S009 and S010 (lines 203 and 204), rows S042 and
  S049 (lines 236 and 243), and "The joins and the fill run before the timed window"
  (line 417). The catalog's descriptions never mention an unknown id, so the rows are
  found from the tests: each assertion of an unknown-id refusal was mapped to the
  `// scenario:` tag above it. Only S042 and S049 hold one (`"nobody"` in
  `tests/queue/settle.rs`, and `double/tests/test_ack_nack.py` lines 91 and 118). Every
  other such assertion is in a test with no scenario tag: `identity.rs` lines 131 and
  150, `lease.rs` line 339 (tagged `// obligation: guarantee.ActionsNameTheirLease`
  only), the `refusals` function of `crates/pachinko/tests/http.rs`, its four
  unjoined-consumer tests, the batch test, and the double's own unknown-id tests. Step
  2 repeats the mapping.
- `docs/reference/http-api.md`: the two join rows (lines 24 and 25), every
  `unknown_publisher` and `unknown_consumer` in the route table (lines 26 to 33), the
  lease routes' check order (line 132), the batch section (lines 158 and 189) and the
  code table (lines 258 to 261).
- `docs/reference/api.md` (lines 72 and 82), `docs/explanation/architecture.md`
  (lines 147, 149 and 218), `docs/explanation/security-model.md` (line 117, "can join
  under any id"), `docs/how-to/test-and-debug.md` (lines 83 to 103),
  `docs/project/repository-map.md` (line 110, "all 35 invariants") and
  `docs/project/terminology.md` (the Consumer and Publisher rows, lines 33 and 34).
- `README.md`: the sequence diagram's two joins (lines 44 and 45) and the "Run it"
  transcript (lines 125 to 131).
- `CHANGELOG.md`: both crates' sections are Unreleased. Lines 101, 113, 119, 148 and 158
  describe the joins, `UnknownConsumer`, the batch route's path and "all 35 invariants",
  all inside the two Unreleased sections.
- `tickets/T23-library-publish-pull.md` and `tickets/T28-invariant-walk.md` list S009
  and S010. They are history and are not edited.
- `main` did not hold `double/`, `double/SPEC-NOTES.md`, or the specification edits of
  2026-11-24 (the `HeldRecordsOldestFirst` guarantee, `a != b` in
  `ArrivalPositionUnoccupied`, the labels on restating `requires`) when this ticket was
  written. They were on the branch `build-python-double`.

### Today's refusals, and the contract after this ticket

Today, in the Rust (`crates/libpachinko/src/error.rs`): a join, `JoinError::PublisherExists`
or `ConsumerExists`; a publish, `PublishError::UnknownPublisher` or `EqualRank`; a pull
or lease read, `PullError::UnknownConsumer`, and for a pull that claims,
`PullError::LeaseId` over `LeaseIdError::Exhausted` or `StillActive`; a renew or
release, `LeaseActionError::UnknownConsumer`, then `LeaseNotActive`, then
`LeaseNotYours`; an ack or nack, those three, then `RecordNotHeld`, then `MarkConflict`;
and `ConfigError`. `UnknownConsumer` is checked before the lease guards.

Today, in the double (`double/pachinko_double/refusals.py`): `PublisherAlreadyJoined`,
`ConsumerAlreadyJoined`, `UnknownPublisher`, `UnknownConsumer`, `EqualRankRefused`,
`LeaseFenced` where the Rust has two lease refusals, `RecordNotHeld`, `MarkConflict`,
`ConfigRefused`, and `PullRefused` and `ReleaseRefused`, which only a hand-built state
reaches.

After this ticket neither implementation has a join refusal, `UnknownPublisher` or
`UnknownConsumer`, and no wire code `publisher_exists`, `consumer_exists`,
`unknown_publisher` or `unknown_consumer`. Every other refusal keeps its name, its
order and its status code.

### Decision 0019

`docs/decisions/0019-service-runtime-tokio-and-http.md` fixes the wire as "PR 39's
routes, plus a batch publish route". It does not list the routes. Today's routes
include the two joins; that PR 39's did is an inference from that sentence and was not
checked against the pull request (step 2 checks, at the commit `cf1a6b2` the decision
cites). Removing routes that the decision fixed revises it. The handbook marks a
superseded decision and does not delete it (`docs/decisions/README.md`): decision 0011
supersedes 0004 in part, and decision 0020 carries a dated sentence for a ruling of
2026-11-24 that overtook one of its consequences. Which form this revision takes, a
dated note in 0019 or a new record that supersedes it in part, is point 6 of the stop.
A new record needs its entries in `docs/manifest.yml` and `docs/decisions/README.md`.

### Other tickets

- **T39** (`tickets/T39-decide-q2-q6.md`). Its undecided point 3 asks how an Operator
  exists in the specification and tells its executor to read what this ticket merged.
  The answer to this ticket's point 1 is the model T39 reads. T39 also says its
  suggested model adds "one more invariant than today's 35" and numbers new scenarios
  from S094; this ticket moves the invariant count and may add scenarios. Whichever of
  the two lands second re-reads the other's merged text and counts.
- **T43** (`tickets/T43-caller-contract.md`) names the specification's refusals and
  fixes their order, including one lease refusal or two. This ticket removes
  `UnknownPublisher`, `UnknownConsumer` and the two already-joined refusals from the
  list T43 works on, and names no refusal itself. If T43's follow-up has merged first,
  this ticket uses its names.
- **T42** (`tickets/T42-clock-model.md`) and T43's follow-up each revise decision 0019
  too: T42 for a lapsed lease, T43 for the lease id. Whichever lands later re-reads
  the decision as merged and adds to it without undoing the others.
- **T46** (`tickets/T46-no-claim-without-records.md`) changes the Pull rules and S031
  and S032. If it merged first, re-read the Pull rules before editing their trigger.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The module passes
  `just check-specs` and `just analyse-specs` before any test or code changes.
- **A test edited to pass without a clause moving is a finding.** Every test this
  ticket changes names the clause that moved: a removed rule, a removed invariant, a
  changed trigger, or an answer from step 1. A test whose only change is that its
  setup no longer joins asserts what it asserted before.
- **A public API shrinks.** `Queue::publisher_joins`, `Queue::consumer_joins`,
  `JoinError`, three error variants, `Snapshot.publishers` and the `publisher_id`
  parameter of `Queue::publish` are public and go. `PublisherId` goes too unless step
  1's answer on the publish routes leaves a publisher id in use. `just semver` reports each
  removal; the report is quoted and each removal is in `CHANGELOG.md`. Each public item
  that stays or changes keeps `AGENTS.md` invariant 3 and has a doctest.
- **A wire break.** Removed routes answer 404 or 405 to a client that still joins. The
  load generator is such a client and moves in the same commit as the service.
- **Ids without registration are unbounded.** Any caller can name any consumer id. If
  the library or the double keeps an entry per id ever seen, its state grows without
  bound; say in the hand-back what each keeps and when an entry leaves.
- **The mistake nothing catches.** Two workers with one id share a lease. A test pins
  it, and the specification and `docs/reference/http-api.md` say it.
- **The small denominator.** Removing code removes tested lines; `just coverage` stays
  at or above 90%.
- **A gate that cannot fire.** The walk's reach test fails when a label is never
  reached; its label list loses the unknown-id labels in the same change that makes
  them unreachable, and no other label is removed.
- **lychee and typos over `tickets/`.** The hand-back notes write paths and test names
  as code spans, never as links.

## Goal

The specification, the library, the service, the load generator, the double and the
handbook have no join: no `PublisherJoins` or `ConsumerJoins`, no `Publisher` entity, no
publisher argument on a publish, no `UniquePublisherId` or `UniqueConsumerId`, no
`UnknownPublisher` or `UnknownConsumer`, and no join route. `Queue::publish` takes a
publication and no publisher. A consumer id is supplied by
the caller on pull, renew, ack, nack and release and is accepted on first use. One
consumer id holds at most one active lease, and the specification says that two workers
sending one id share it. Everything else a caller can observe is unchanged.

## Non-goals

- No authentication, and no other way to tell two callers with one id apart.
- No names or order for the remaining refusals, and no change to what an action
  answers; those are T43's.
- No lease id in the specification (T43), no clock model (T42), no `limit >= 1` rule
  (T46), no start rule (T47).
- No Operator entity or actor; that is T39's point 3.
- No rewrite of a released changelog entry, a merged ticket or a decision record's
  history.
- No change to the publish rules' guards or outcomes beyond the removed argument.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | The Identity section removed; `entity Publisher` removed; the consumer as step 1 decides; the `Publish` trigger without its publisher; the two invariants removed; both surfaces' `facing` and `provides`; the shared-lease consequence; the header's Includes line |
| `crates/libpachinko/src/queue.rs`, `queue/publish.rs`, `queue/pull.rs`, `queue/renew.rs`, `queue/settle.rs`, `queue/expiry.rs`, `queue/inspect.rs`, `queue/types.rs`, `error.rs`, `ids.rs`, `lib.rs` | shared, own lines | The joins, the registries, the checks, the error variants, the publish parameter, `PublisherId` if step 1 leaves it no use, the snapshot fields, the doctests |
| `crates/libpachinko/tests/queue/*.rs`, `tests/queue/walk/model.rs`, `benches/workloads.rs`, `README.md` | shared, own lines | The scenarios, the walk and its model, the invariant checks, the bench set-up, the signatures |
| `crates/pachinko/src/http.rs`, `http/batch.rs`, `actor.rs`, `serve.rs`, `tests/http.rs`, `tests/batch_publish.rs` | shared, own lines | The routes, the refusals and codes, the commands, the wire tests |
| `loadgen/src/client.rs`, `workloads.rs`, `probe.rs`, `main.rs` | shared, own lines | No join calls; the publish paths and bodies as step 1 decides |
| `double/pachinko_double/*.py`, `double/tests/*.py`, `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/*` | shared, own lines, if the base holds it | The double's rules, model, snapshot, checker, tests and guide; findings 4 and 5 and notes N10, N12, N18 and N22 marked applied |
| `docs/reference/testing.md`, `http-api.md`, `api.md` | shared, own lines | The catalog rows and counts; the routes and codes; the refusal enums |
| `docs/explanation/architecture.md`, `security-model.md`, `docs/how-to/test-and-debug.md`, `docs/project/repository-map.md`, `terminology.md` | shared, own lines | The check order, "can join under any id", the transcript, the invariant count, the two terms |
| `docs/decisions/0019-service-runtime-tokio-and-http.md`, or a new record with `docs/manifest.yml` and `docs/decisions/README.md` | shared, own lines, or new | The revision, in the form step 1 decides |
| `README.md`, `CHANGELOG.md` | shared, own lines | The diagram and transcript; both Unreleased sections |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt`, at the base or after the closing merge or rebase, and each path only where that tree holds it | `PublisherJoins`, `ConsumerJoins`, `UniquePublisherId` and `UniqueConsumerId` removed, the publish and consumer actions without a join, and the start every fixture is generated from; each mutant patch the edit breaks, re-cut, and a patch whose rule or property is gone, as the maintainer rules at this step's stop; the generator's witness list and its start; the trace fixtures, regenerated if they exist; the joins, the two rules and the two steps taken out of each replay |
| `docs/how-to/work-with-the-specs.md` | shared, own lines; added at step 1's stop | One sentence in "Diagnostics and waivers" admitting the waiver the `Consuming` surface's external party needs |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines; added at step 1's stop | A dated note where the record lists what is true by representation and where it says what T45 removes; a dated note on the bound ruled at step 6's stop |
| `docs/how-to/maintain-dependencies.md`, `docs/operations/maintenance.md` | shared, own lines; added on 2026-12-08 with the maintainer's answer | The one sentence on each page that said the modules carry no waiver |
| `docs/reference/quality-gates.md`, `.agents/skills/spec-change/SKILL.md` | shared, own lines; added while the work ran, each found stating the old waiver terms | One sentence on each, pointing at the terms page |
| `docs/explanation/tick-order.md` | shared, own lines; added while the work ran | One phrase, "two joined consumers" |
| `crates/pachinko/src/http/lease_read.rs` | shared, own lines; left out of the row above by oversight | The lease read's handler, once `Queue::lease_view` cannot fail |
| `quint/verify.txt` | shared, own lines; named in the row above only by "if" | The bound ruled at step 6's stop, with its reason |
| `.github/workflows/ci.yml` | shared, own lines; added by the ruling at step 6's stop | The `quint` job's `timeout-minutes`, 60 to 90, and its comment |
| `tickets/README.md` | shared, own lines | T45's Status cell; T54's row, its place in the graph and the sentence that called T54 unused |
| `tickets/T54-reject-unknown-fields.md` | new; answer 3b | The follow-up ticket, drafted at the close |
| `tickets/T45-drop-joining.md` | ticket | `status:` and hand-back notes |

## Steps

0. **The worktree and the baseline.** Create the branch and its worktree from `main`
   (`CONVENTIONS.md` §11). Run `just initialize` (network, authorised by this step).
   Run `just check` before any edit and quote its last line as the baseline. Check
   whether the base holds `double/` and the specification edits of 2026-11-24; if it
   does not, that is point 7 of step 1, and a different base means this step is run
   again there.
1. **Authorisation required: what the ruling leaves open.** Read the language
   reference sections Context names. For each of Options A, B and C, write the full
   specification diff, apply it to the module, run `just check-specs` and
   `just analyse-specs`, save the diff and both outputs under `ai_tmp/`, and put the
   module back with `git restore docs/specs/pachinko.allium`, which this step
   authorises for these trial edits only. Then ask the maintainer, quoting this
   ticket's Context and each option's diff and checker output, the seven points of
   "What the ruling leaves open", in order.

   **Adversarial review** (`CONVENTIONS.md` §14), before asking: the three diffs and
   the question list. Does each option remove everything the ruling removes and keep
   everything it keeps? Does any option's text decide a point the list says is open?
   Is a checker result quoted for each?

   Then stop until the maintainer answers, and quote the answers in the hand-back,
   dated. An answer that names something outside these points is a new design: record
   it and stop again.
2. **The plan.** Use the `plan-change` skill. Re-read everything "What exists today"
   names, run the three searches under Verification that must match at this step, and run
   `just plan-spec pachinko`. Write down, before any edit: each clause that moves; each
   test that changes and the clause that moves it; each scenario removed, changed or
   added; each public item removed; each page to change.
3. **The specification.** Use the `spec-change` skill. Land the ruling with step 1's
   answers, and state the shared-lease consequence. Run `just check-specs` and
   `just analyse-specs`, then `just plan-spec pachinko` and note the obligations that
   went and came.

   **Adversarial review** (`CONVENTIONS.md` §14): the specification diff against the
   ruling and step 1's answers. Is anything the ruling keeps gone? Does any rule's
   guard or outcome differ beyond the removed argument and the consumer's type? Is the
   consequence stated?
4. **The tests, red first.** Change the tests the plan lists and add one for each new
   answer: a pull by a never-seen id claims a pocket; two callers with one id share one
   lease; the lease read and each lease action by a never-seen id answer what step 1
   decided. Show each new or changed assertion failing against the unchanged code and
   quote the failures. Remove the tests whose rule is gone.
5. **The code.** Use the `rust-change` skill. The library first, then the service and
   the load generator, in one commit or in commits that each leave `just check` green.
   Run `just fmt-check`, `just clippy`, `just test`, `just coverage`, `just doc`,
   `just effects`, `just semver`, `just test-loadgen` and `just bench` (a build and one
   run; its timings are no gate) as the change needs them.
6. **The double**, if the base holds it: the same change, its tests, its guide, its
   figures and `double/SPEC-NOTES.md`, with `just python-double` green. In the notes,
   mark findings 4 and 5's N12 applied as finding 1 is marked, and update N10, N12, N18
   and N22, their `impl-choice` labels and each figure that draws the join gate.

   **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   the base or after the closing merge or rebase onto `main`: that model is derived
   from this specification, so the same change updates it wherever it models what this
   ticket changes. Read the condition again after that merge: if it brought in the
   model, `quint/traces/` or a replay the base did not hold, or changed
   `quint/pachinko.qnt` or a patch under `quint/mutants/`, the rest of this step is
   done then, against the merged tree, before any gate runs, each stop in it
   included. The rule is the same-change
   rule in `AGENTS.md` and the decision record under `docs/decisions/` that introduced
   the model; both exist wherever the model does.
   Here the two join rules and the two id invariants go, with their guards,
   effects, witnesses and the two join actions, and every action that required a join
   loses the requirement. A mutant patch cannot be re-cut as it stands when the rule
   it mutates or the property it names is one this ticket removes from the
   specification. **Stop and ask** before touching such a patch: name it, name the rule
   or the property that is gone, and put the two choices to the maintainer, to remove
   the patch or to aim its mutation at a property that remains. Do neither on your
   own, and never leave it failing.

   If `quint/traces/` exists, more than the fixtures moves, because they were generated
   from a start that had taken three joins and by a generator that asks for a trace
   reaching each join rule. In `scripts/quint-traces.py`: the two join rules leave the
   witness list, the two join steps leave the steps a fixture may hold, and the start
   becomes the model's `init`, since the joined start, `replayInit`, goes with the joins
   it was built from. In the Rust replay, `crates/libpachinko/tests/queue/walk/replay.rs`
   with `walk/model/trace.rs` beside it: the three joins it runs before a trace, the
   mapping of the two join steps and the two rules in the list its rule test requires
   all go. In the double's replay,
   `double/tests/test_replay.py`, if it exists: the joins it makes to reach a fixture's
   first state and the mapping of the two steps go.

   In this order: edit the model; re-cut each mutant patch under `quint/mutants/` that
   the edit breaks, keeping its mutation and the property it names, and list each in
   the hand-back; change the generator and run `just quint-traces`; change the replays
   until `just test` and, where the double's replay exists, `just python-double` are
   green; then run `just check-quint`, and `just verify-quint` if the recipe exists. The
   fixtures come before the two gates because both fail on a model whose hash the
   fixtures do not record. Where the model's header lists the behaviour under "Not yet
   modelled", change nothing there and say so in the hand-back.
7. **The handbook.** Use the `review-docs` skill for every page in Files touched, and
   revise decision 0019 as step 1 decided. Update every invariant count: 33 if the two
   invariants go and none is added, otherwise the count the module has. Run
   `just check-docs`.
8. **Close.** Set `status: done` here and in `tickets/README.md`, and write the
   hand-back notes.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Then run
   `just check`.

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- The maintainer's answers at step 1 are quoted in the hand-back with their date, and
  nothing before them chose an option.
- The module has no `PublisherJoins`, `ConsumerJoins`, `entity Publisher`,
  `UniquePublisherId` or `UniqueConsumerId`, and no `Publish` trigger takes a
  publisher. It states that a consumer id is accepted on first use, that one id holds
  at most one active lease, and that two workers sending one id share that lease
  undetected.
- `just check-specs` and `just analyse-specs` pass, and every `// obligation:` id in
  `crates/` is in `just plan-spec pachinko`'s output or names a `@guarantee`.
- The library has no join method, `JoinError`, `UnknownPublisher` or `UnknownConsumer`,
  and `Queue::publish` has no publisher parameter;
  the service has no join route and none of the four wire codes; the load generator
  joins nothing; the double has neither join, nor the four refusals.
- A library test and a wire test each show a pull by an id never seen before claiming
  a pocket, and two callers with one id sharing one lease. Each was red before the code
  changed.
- The lease read and each lease action by a never-seen id answer what step 1 decided,
  each pinned by a test.
- Every changed test is listed in the hand-back with the clause that moved it. No
  scenario outside that list has a changed assertion.
- The catalog's rows, its scenario count and every invariant count match the module
  and the tests; S009 and S010 are handled as step 1 decided.
- `double/SPEC-NOTES.md` marks finding 4 and finding 5's N12 applied, and no note or
  test still labels an unknown-id refusal `impl-choice`.
- Decision 0019 is revised in the form step 1 decided.
- The `just semver` report is quoted, and `CHANGELOG.md` lists each removed public item
  and each removed route and code under both Unreleased sections.
- Every public item that stays or changed keeps invariant 3 and has a doctest;
  `just coverage` reports at or above 90%; `just effects` passes.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on `rg`'s status 1, never on an error, and
follows a positive control over the same files. The searches name identifiers, never
the bare word "join": a record joins the held set, a pocket rejoins the order, and
`JoinSet`, `tokio::join!` and `.join(` are unrelated. The three searches that must
find nothing at the close are each run at step 2, before any edit, and each must match
then: the removed names in `docs/specs`, `crates`, `loadgen/src` and `docs/reference`,
the join routes, and the prose. That run is the positive control, and its matches are
quoted.

The searches leave out what is history: `docs/decisions/`, the tickets other than this
one, and `CHANGELOG.md`. In `double/SPEC-NOTES.md` the removed names stay where a note
or a ruling records what was asked and decided; read each match there instead of
requiring none.

```sh
set -o pipefail
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
# the removed names; at step 2 this must match (exit 0), at the close it must not
names='PublisherJoins|ConsumerJoins|publisher_joins|consumer_joins|join_publisher|join_consumer'
# the library's JoinError, not tokio's: crates/pachinko/src/serve.rs uses tokio::task::JoinError
names="$names|libpachinko::JoinError|JoinError::|enum JoinError|AlreadyJoined|PublisherExists|ConsumerExists|publisher_exists|consumer_exists"
names="$names|UnknownPublisher|UnknownConsumer|unknown_publisher|unknown_consumer"
names="$names|UniquePublisherId|UniqueConsumerId|has (not|already) joined|never joined|PublisherId"
# if the base holds the double, add double/pachinko_double double/tests double/README.md
# none of the removed names is left: rg must exit 1, so this prints "exit 0"
rg -n "$names" docs/specs crates loadgen/src README.md \
  docs/reference docs/explanation docs/how-to docs/project
[ "$?" -eq 1 ]; echo "exit $?"
# no join route is left: rg must exit 1
rg -n 'POST "?(http://[^/ ]+)?/(publishers|consumers)/\{?[a-z_0-9]+\}?( |`|"|$)' \
  crates loadgen/src README.md docs/reference docs/how-to
[ "$?" -eq 1 ]; echo "exit $?"
# no prose still tells a reader to join: rg must exit 1
rg -n -i 'join as |join a publisher|can join|the joins ' README.md docs/reference docs/explanation docs/how-to
[ "$?" -eq 1 ]; echo "exit $?"
# the module's invariant count, to compare with every count in prose
rg -c '^\s*invariant ' docs/specs/pachinko.allium; echo "exit $?"
rg -n '\b3[0-9] invariants' crates docs double README.md; echo "exit $?"
just test; echo "exit $?"
just test-loadgen; echo "exit $?"
just coverage; echo "exit $?"
just effects; echo "exit $?"
just semver; echo "exit $?"
# only if the base holds the double
just python-double; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $?"
```

`PublisherId` is searched for separately once step 1 has said whether any publisher id
is left on the wire; if none is, it joins `names`.

## Hand-back notes

The base branch is `quint-spec` in place of `main`. The session's brief of 2026-12-07
set it: "this worktree is on `ticket/t45-drop-joining`, created from `origin/quint-spec`
at e3744d1. That is the base branch for this ticket: where the ticket or CONVENTIONS.md
says `main`, read `quint-spec`." That answers point 7 of step 1. The adversarial reviews
use Codex Sol (`gpt-6.2-sol`, high effort) in place of the model
`tickets/CONVENTIONS.md` §14 prints, by the same brief. The raw files named below are
under `ai_tmp/` and are not committed.

### Baseline (step 0)

At `e3744d1`, the untouched worktree, after `just initialize` (exit 0):

```text
All checks passed and the worktree is unchanged.
exit 0
```

`git status --short` printed nothing. The base holds `double/`, the specification edits
of 2026-11-24 and `quint/pachinko.qnt` with 19 mutant patches. It holds no
`quint/traces/`, no `scripts/quint-traces.py` and neither replay, so step 6's paragraphs
on the fixtures and the replays have nothing to act on unless a merge brings them.

### The trials (step 1)

At `e3744d1`, with the module restored after each trial by
`git restore docs/specs/pachinko.allium`. Fifteen trial edits, each run through
`just check-specs` and `just analyse-specs`; the diff and both outputs of each are under
`ai_tmp/t45/trials/`. Every trial makes the ruling's removals and states the shared-lease
consequence.

| Trial | What it tried | `just check-specs` | `just analyse-specs` |
| --- | --- | --- | --- |
| `A` | Option A: a `Consumer` entity created by a dispatch rule on any pull; the surface still faces it | exit 0 | exit 0 |
| `A-keep-unique` | `A` with `UniqueConsumerId` kept | exit 0 | exit 0 |
| `A-free-id` | `A` with no `facing` and a free name in the surface's `let` | exit 0 | exit 0 |
| `A-sketch` | The ticket's sketch, `ConsumerFirstSeen` sharing the `Pull` trigger; a checker control | exit 0 | exit 0 |
| `A-publisher-placeholder` | `A` with `external entity Publisher {}` faced by `Publishing` | exit 1: `allium.externalEntity.missingSourceHint`, `allium.surface.unusedBinding` | exit 1, the same |
| `B` | Option B: ids on leases and dead letters, no `facing`, a free name in the surface's `let` | exit 0 | exit 0 |
| `B-every-lease` | `B` with the surface ranging over every active lease | exit 0 | exit 0 |
| `B-party` | `B`'s data with an internal `entity Consumer { id: String }` that only the surface faces | exit 0 | exit 0 |
| `B-external-party` | `B-party` with `external entity` | exit 1: `allium.externalEntity.missingSourceHint` alone | exit 1, the same |
| `B-external-party-waived` | `B-external-party` with `-- allium-ignore allium.externalEntity.missingSourceHint` | exit 0 | exit 0 |
| `B-all-leases` | Every active lease exposed and each lease action given `lease.consumer` | exit 0 | exit 0 |
| `B-unbound` | Today's surface less its `facing` line | exit 0 | exit 0 |
| `B-context` | A `context` on an active lease | exit 0 | exit 0 |
| `C` | Option C: `external entity Consumer` with both relationships, referenced by leases | exit 1: `allium.externalEntity.missingSourceHint`, `allium.field.unused` | exit 1, the same |
| `C-no-relationships` | `C` without the relationships | exit 1, the same two | exit 1, the same |

What the trials showed that the ticket's sketches could not:

- The pinned checker accepts every surface form tried under A and B, including a name
  nothing binds (`B`, `A-free-id`, `B-unbound`) and the sketch whose first pull has no
  sound reading (`A-sketch`). The choice between the forms was made by reading the
  language reference, not by the gate.
- An external entity fails `just check-specs` on `missingSourceHint` wherever it is
  declared, because this repository has no second module to import one from. The
  directive `-- allium-ignore` silences it.
- In `C`, the relationships on an external entity and `for c in Consumers` drew no
  diagnostic of their own, which answers the ticket's two unverified language points.
- `allium plan` gives 238 obligations for the base module, 233 for `A`, 226 for `B` and
  227 for the party forms. It plans no `rule-entity-creation` for a creation bound in a
  `let`, the blind spot `docs/how-to/work-with-the-specs.md` names for the checker.

### Review T45-1 (before the stop)

Harness and model: `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s
read-only`, both lenses, two rounds. Triage by a separate Claude subagent each round.
The artefact was the trial diffs and the question list; there was no code diff.

- **Round 1:** 10 conformance and 13 breakage findings, 16 distinct. All 23 judged
  valid. The high ones: the surface first recommended for B exposed every active lease
  and gave each action the lease's own consumer id, so the caller's id was lost; A's
  surface could not offer a first pull; C left the mapping from a caller's string to an
  entity undefined; and the payload question had been deferred although the equal-rank
  mutant already needs it. Applied: four more surface forms tried, the guarantee's
  wording narrowed to the pull, the questions on the payload, `Snapshot.consumers` and
  the QM tickets added, and the runner hardened.
- **Round 2:** 10 conformance and 12 breakage findings. All 22 judged valid; 20 fixed
  and 2 partly, whose remainder the triage listed with nine other errors in the
  rewritten list (N1 to N11), all applied. The high one: the form then recommended,
  every active lease with the caller's id only in `provides`, widened the read. That
  finding is why the party forms were tried.
- **Handed back:** nothing. Round 2's fixes were checked by the second triage and not
  by a third review, since §14 allows two rounds.
- **Deviation from §14:** the fixes were applied to the question list by the executing
  agent, not by the triage subagents, because the list is what the agent itself puts to
  the maintainer.

Raw files: `ai_tmp/review/T45-1/findings-conformance.md`, `findings-breakage.md`,
`verdicts.md`, and the same three with a `-2` suffix.

### Two outside reads, asked for by the maintainer at the stop

- **Neon** (`agy --model gemini-4-neon-high`, headless, file reads only), asked what the
  repository already encodes on each point. It agreed on 1a, 2, 3b, 4, 5, 6, X2 and X4;
  found nothing encoded on 3a; said `B-party` goes beyond Option B's "`entity Consumer`
  goes" and advised the external party with a waiver, which changed the recommendation
  on 1b; said T45 before the QM tickets contradicts the rulings of 2026-12-03 and needs
  them overturned in so many words; and said the payload as its own input contradicts
  the series README and is forced by the Allium. The lines it quoted were spot-checked.
  Raw file: `ai_tmp/t45/neon/advice.md`.
- **Codex Sol**, a narrow read on REST practice for 3a and 3b after the maintainer left
  both to best practice. It preferred `POST /records:batchPublish` (Google AIP-136) and
  advised rejecting unknown fields on every request body, in a ticket of its own. Raw
  file: `ai_tmp/t45/advice/last-rest.md`.

### The maintainer's answers (step 1)

Given through question dialogs on 2026-12-07 (1a, 1b, 2 and 4) and 2026-12-08 (the
rest), beside a page of diagrams, `ai_tmp/t45/stop1.html`. Each answer is the label of
the option chosen, quoted.

| Point | Answer, quoted | What it means for the work |
| --- | --- | --- |
| 1a, the model | "B: a plain id (Recommended)" | `Lease.consumer: String` and `DeadLetter.nacked_by: String`; the rules keep their text and the name `consumer`; `OneActiveLeasePerConsumer` is written pairwise over leases; `UniqueConsumerId` goes |
| 1b, the surface | "External party + waiver (Recommended)" | `external entity Consumer { id: String }` is what `surface Consuming` faces; the read is scoped by `consumer.id` and each action carries it; the module's first `allium-ignore` waiver, for `missingSourceHint`; nothing is said on whether two parties may share an id |
| 2, `Publishing` | "No facing clause (Recommended)" | `surface Publishing` has no `facing`; no placeholder is declared |
| 3a, the batch path | First: "Follow best practice for REST api's. Remember that this is your code base, and we can do whatever we need to do going forward." Then, asked to veto the agent's choice: "POST /records (Recommended)" | The batch route is `POST /records`. An empty `records` stays a 400 and the reference's reason for it is reworded |
| 3b, a body with `publisher_id` | "The service is not currently in use, so we should do whatever is considered best practice, and what will result in the best user experience. You can ask Codex or Neon for advice. Remember that this is your code base, so we can do whatever we need to do to do the right thing." Then, on the follow-up: "Draft a ticket (Recommended)" | T45 removes the field and leaves unknown fields ignored, as on every body today, and says so in the reference. Rejecting unknown fields on every body with a 400 that names the field is a ticket of its own, drafted at T45's close |
| 4, a never-seen id | "204, no new check (Recommended)" | The lease read answers 204, so `Queue::lease_view` returns `Option<LeaseView>`. Ack, nack, renew and release get no new check: the lease checks that exist answer, under the names and in the order merged when the code lands |
| 5, S009 and S010 | "Leave a gap, say why (Recommended)" | The two ids are not reused; one sentence under the catalog's heading says why |
| 6, decision 0019 | "New record 0027 (Recommended)" | Decision 0027 records the ruling and supersedes 0019's Wire paragraph in part; 0019 gets a dated pointer |
| 7, the base | Answered in the brief, quoted at the head of these notes | `quint-spec` |
| X1, the QM tickets | "T45 first (Recommended)" | Overturns the order ruled on 2026-12-03. QM20 and QM21 stop with nothing to do, QM22 is rewritten against `pachinko_walk`, and the planning session edits those texts, not this ticket |
| X2, the mutant | "Remove the patch (Recommended)" | `quint/mutants/qm04-unjoined-publisher-opens-pocket.patch` goes; this answers step 6's stop for it |
| X3, the model's payload | "Payload is its own input (Recommended)" | Two payload tags replace the two `publisherIds`; the equal-rank mutant keeps its mutation and property; the Rust walk draws a tag in place of the publisher id |
| X4, `Snapshot.consumers` | "It goes (Recommended)" | Removed in the library and the double; the double builds its active-lease index from the leases; a test pins that the library's index loses its entry on release and on expiry |
| X5, two more files | "Add both, dated (Recommended)" | `docs/how-to/work-with-the-specs.md` and `docs/decisions/0022-quint-model-of-the-queue.md` join Files touched, above |

X1 to X5 are outside the ticket's seven points. Each was asked as a question of its own
and none was assumed.

### Carried to later steps

- **Step 6 stops if the model outgrows CI.** `just verify-quint` on `pachinko_walk` at 6
  steps has not been timed with publishes and pulls enabled from the first step. A
  bound is never lowered without a ruling.
- **Six mutant patches need a re-cut** and keep their mutation and property, by
  reading: `qm03-claim-ignores-held-lease`, `qm05-lease-holder-told-no-pocket`,
  `qm04-equal-rank-publish-replaces-payload`,
  `qm04-higher-rank-on-leased-pocket-shed-as-stale`, `qm04-new-key-reuses-position` and
  `qm04-supersede-moves-position`. Step 6 runs them.
- **The model's `OneActiveLeasePerConsumer` and `PublishAnsweredByOneRule`** range over
  the joined sets and are rewritten.
- **For T39 and T47:** each has an acceptance line that the scenario ids "run
  contiguously". After this ticket S009 and S010 are a gap.
- **For T39:** an Operator has no id to scope a read by, so its surface follows the
  answer to point 2, no `facing`, and not the external party of 1b.
- **For the QM series:** the series README's "not a free domain" sentence and shared
  rule 5's domain list change with X3, and the planning session edits them with the QM
  tickets.

### After the stop: the merge and the second baseline

After step 1 the branch merged `origin/quint-spec` at `05f891d` as `126cb09`: T49 (pull
request 76) and T43 (pull request 77, with decision 0025 and tickets T50 to T53). At
`126cb09`, the untouched worktree:

```text
All checks passed and the worktree is unchanged.
exit 0
```

- A read of the merge against each answer of step 1 (`ai_tmp/t45/merge-read.md`) found no
  conflict. Nothing of decision 0025 was in the specification or the code, so this ticket
  uses today's refusal names and has no `Published` emission to edit.
- The form chosen at 1b was run again on the merged module before any edit:
  `just check-specs` exit 0, `just analyse-specs` exit 0.
- The merge brought no `quint/traces/`, no generator and neither replay, so step 6's
  paragraphs on fixtures and replays still had nothing to act on.

### The plan (step 2)

The three searches at `126cb09`, before any edit, each a positive control. The files
under `ai_tmp/t45/merged/` hold the output and the exit line, not the command lines. The
totals are tallies of those files; the line under each is one of its own.

```text
search-names.txt   52 files, 452 matching lines, one path:count a file      exit 0
  crates/pachinko/src/http.rs:56          (the largest count)
search-routes.txt  11 matches                                               exit 0
  README.md:125:$ curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8080/publishers/p1
search-prose.txt   6 matches                                                exit 0
  README.md:44:    P->>Q: join as p1
```

What the plan (`ai_tmp/t45/plan.md`) and the merge read found that the ticket had not:

- **`just semver`'s default baseline shows nothing of this ticket.** With no tag it is
  the merge base with `origin/main`, `611a86e`, which predates the whole API. The executing
  agent chose `just semver 126cb09`.
- **Three untouched mutant patches name a property whose body changes:**
  `qm04-stale-publish-dropped-silently`, `qm04-identical-stale-publish-lost` and
  `qm05-empty-batch-not-answered`. Each had to be seen caught again. The merge read also
  found `ShedVersionIsQueued` reading the joined set twice, which "Carried to later
  steps" does not list.
- **The count 35 is two test constants in `double/tests/` as well as prose** (the merge
  read). The ticket's count search finds prose only.
- **"No waiver" was stated on two pages outside Files touched.** Asked by question dialog
  on 2026-12-08 whether T45 may correct `docs/how-to/maintain-dependencies.md` and
  `docs/operations/maintenance.md`, the maintainer answered "Yes, correct both
  (Recommended)".

The executing agent's decisions on the plan's open items: the new scenarios are S094 to S097; S042
and S049 keep their `"nobody"` cases with the new answer; the library's index field is
`active_by_consumer`; `python-double` is in no gate, and was red from the specification
edit until the double changed.

### The specification (step 3) and review T45-2

| | Clause |
| --- | --- |
| Removed | The Identity section with `PublisherJoins` and `ConsumerJoins`; `entity Publisher`; `entity Consumer` with `leases` and `active_leases`; `UniquePublisherId` and `UniqueConsumerId`; `Publishing`'s `facing`; both joins in the surfaces' `provides`; `Publisher` in the header's Includes line |
| Changed | The five `Publish` triggers take no publisher; `Lease.consumer` and `DeadLetter.nacked_by` are `String`; `OneActiveLeasePerConsumer` is pairwise over `Leases`; `Consuming` reads `facing party: Consumer`, filters its leases by `party.id` and gives `party.id` to each action; the Vocabulary's Consumer entry gains "named by the consumer id it sends with each of them. Nothing registers an id."; three guarantees reworded (below) |
| Added | `external entity Consumer { id: String }` under the module's one waiver; `@guarantee ConsumerIdAcceptedOnFirstUse`: first use, one lease an id, the shared lease, and "Nothing detects that." |

- Counted with `rg` on `git show HEAD:docs/specs/pachinko.allium` and on the worktree, at
  `126cb09` with uncommitted changes: 32 rules to 30, 35 invariants to 33, 12 guarantees
  to 13. The pull rules and the seven `lease.consumer = consumer` guards keep their text.
- `just plan-spec pachinko` went from 242 obligation ids to 231 (`plan-base.json` and
  `plan-after.json` under `ai_tmp/t45/merged/`). Eleven went and none came:
  `entity-fields.Publisher`, `entity-relationship.Consumer.leases`,
  `projection.Consumer.active_leases`, `rule-success.PublisherJoins`,
  `rule-failure.PublisherJoins.1`, `rule-entity-creation.PublisherJoins.1`,
  `rule-success.ConsumerJoins`, `rule-failure.ConsumerJoins.1`,
  `rule-entity-creation.ConsumerJoins.1`, `invariant.UniquePublisherId` and
  `invariant.UniqueConsumerId`. The checker gives a guarantee no id, so the new tests tag
  `guarantee.ConsumerIdAcceptedOnFirstUse`.
- The waiver, as the module has it now, above `external entity Consumer`:

  ```text
  -- The reminder asks for a governing import; such a party has none.
  -- allium-ignore allium.externalEntity.missingSourceHint
  ```

**T45-2** (over the uncommitted specification diff at `126cb09`). Harness and model:
`codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only`, both lenses, one
round since no finding was high. Triage by a separate Claude subagent: six findings, six
valid. The conformance reviewer found the two join rules the only rules removed; both
found the five `Publish` signatures the only change to a kept rule's text.

| Finding | Severity | Verdict, in one line | Outcome |
| --- | --- | --- | --- |
| C01: `ExclusivePocket` promises exclusivity to a party | medium | valid: two workers on one id are both handed records from the pocket | now "no other consumer id is handed a record from its pocket" |
| C02: `HeldSetStableUntilLeaseEnds` says "the consumer's own ack or nack" | medium | valid: the ack rules ask only for the lease's id | now "an ack or a nack under that lease sets a mark" |
| C03: `ExpiryRecoversWithinTtl` ties the lapse to one party going quiet | medium | valid: a renew by a second worker on the id extends the lease | now opens "A consumer id whose pulls, acks, nacks and renewals all stop" |
| B1: `consumer = consumer.id` leans on a name resolution the reference does not state | medium by the reviewer, low by the triage | valid; low because it is the reference's own idiom, predates this change, and only one reading now type-checks | the facing binding renamed |
| B2: the guarantees describe exclusivity by party | medium | valid, a duplicate of C01 and C02 | no fix of its own |
| B3: what the lease read answers a new id is implicit | medium | valid: the guarantee stated first use for the pull alone | one sentence added to `ConsumerIdAcceptedOnFirstUse`, stating answer 4 |

- **The binding was renamed twice:** to `caller`, the fix the triage confirmed for B1,
  then to `party`, when the handbook agent pointed out that `docs/project/terminology.md`
  keeps "Caller" for whatever calls the library. The row for 1b above says `consumer.id`;
  it records the answer and stays.
- **Refused by the triage:** a Vocabulary sentence saying two workers with one id "are
  one consumer". It would have decided what answer 1b left unsaid. The three rewordings
  resolve the same findings without it.
- **Handed back:** nothing. **Deviation from §14:** the fixes were applied by the
  executing agent, not by the triage subagent. The triage ran read-only because other
  agents were writing in the worktree, and its confirmed wording was applied as given.
- **The model moved with the rewording** (the same-change rule in `AGENTS.md`): its
  comments that quote the reworded guarantees were requoted, and no definition's body
  changed. It quotes no surface line, so the rename moved nothing there.

The specification gates were run again after these fixes; the Verification output below
has them.

### The Quint model (step 6, moved forward)

From `ai_tmp/t45/wp-b-report.md`, at `126cb09` with uncommitted changes.

| | In `quint/pachinko.qnt` |
| --- | --- |
| Went | `publisherIds`; `State.publishers` and `State.consumers`; the rules, steps, guards, actions and witnesses of both joins; `publisherHasJoined` and `consumerHasJoined` with their seven uses; fourteen frame lines; five properties, `UniquePublisherId`, `UniqueConsumerId`, `AnsweredStepIsByJoinedParty`, `effect_PublisherJoins` and `effect_ConsumerJoins` |
| Rewritten | The publish guards take no publisher and the pull guards lose one conjunct; `OneActiveLeasePerConsumer` is pairwise over lease indices; `PublishAnsweredByOneRule` ranges over pocket key, record key and rank, so it is no longer vacuous in the first state; `ShedVersionIsQueued` loses its joined conjunct |
| New (X3) | `const payloadTags`, `Set("v0", "v1")` in `pachinko_walk`, and `Payload` as `{ tag, pocket, key, rank }`. The Rust walk draws the same two tags |
| New, not in the plan | The property `ConsumerIdAcceptedOnFirstUse`: after a pull, exactly one of the three pull rules has fired (T45-3 strengthened it, below). Decision 0022 requires a property for every guarantee the model has reached. It has no mutant; a scratch copy whose `guard_PullFindsNoPocket` also asks `false` violated it at the first step |
| Counts, from the parsed model | Rules and witnesses 12 to 10, properties 40 to 36, mutants 19 to 18, runs 33 to 30. The bound is the next section's |
| Left as it was | The header's "Not yet modelled" list; nothing there speaks of joining |

Deleted, by answer X2: `quint/mutants/qm04-unjoined-publisher-opens-pocket.patch`. Six
patches were re-cut, each regenerated from the new model with its three header lines kept:

| Patch | What broke | Mutation and property kept |
| --- | --- | --- |
| `qm03-claim-ignores-held-lease` | its added line called `consumerHasJoined` | the claim ignores the lease check; `OneActiveLeasePerConsumer` |
| `qm05-lease-holder-told-no-pocket` | the same | the no-pocket branch ignores the lease; `LeaseHolderPullsWithinLease` |
| `qm04-equal-rank-publish-replaces-payload` | its added lines called `publisherHasJoined` and `payloadOf(publisher, …)` | an equal-rank publish writes its payload; `UnansweredStepChangesNothing`. Caught only by two different tags, so `payloadTags` keeps two values |
| `qm04-higher-rank-on-leased-pocket-shed-as-stale` | a context line was a guard's old signature | unchanged; `ShedVersionIsQueued` |
| `qm04-new-key-reuses-position` | a context line named `payloadOf(publisher, …)` | unchanged; `UniqueRecordPosition` |
| `qm04-supersede-moves-position` | the same context line | unchanged; `QueuedRecordKeepsPosition` |

Evidence short of Apalache: `just check-quint`, exit 0; the recipe's apply, compare,
typecheck and same-property steps reproduced over all 18 patches, 18 ok; and the
simulator at 6 steps and 50,000 samples, where the unmutated model with all 36 properties
printed `[ok] No violation found (2610ms at 19157 traces/second)`, 10 of 10 witnesses
were observed and 18 of 18 patched copies violated the property each names. A simulation
that passes proves nothing. By the report's reading, no mutant now needs more than 4
steps (6 before); two active leases are reached in 4 where decision 0022 says 7.

### The stop at step 6: the bound

At 6 steps the recipe outgrew CI (`ai_tmp/t45/verify-quint.log`, at `126cb09` with
uncommitted changes). The pass was through step 5 after 29 minutes and still in step 6
after 90, when it was stopped by hand, with no violation reported. The base's whole 6-step
pass took about 17.

- **Neon** (`ai_tmp/t45/neon/advice-bound.md`) read the encoded rulings and the model. It
  found the counting argument sound, that 5 steps without joins reach every surviving
  behaviour 6 reached with them, and advised lowering with a ruling over waiting for the
  split or a longer job.
- **The maintainer's answer (2026-12-08, by question dialog):** "Lower to 5 (Recommended)".
  The option's text carried the rest: record it in `quint/verify.txt` and decision 0022,
  time a 5-step run, and raise the `quint` job's `timeout-minutes` from 60 to 90 if the run
  projects past 60 in CI, until the recipe is split.
- **The projection:** CI took about 1.9 times this machine's time on the base (48 minutes
  against 25, run 48137173065). The timeout was raised to 90 while the 5-step run was
  still in its pass. Its whole time, 2668 s, projects to about 85 minutes, so 90 leaves
  little room until the recipe is split.
- **Simulation at 5 steps:** 36 properties held, 10 of 10 witnesses observed, 18 of 18
  mutants violated; the deepest mutant needs 4 steps, the deepest witness 3.
- **The 5-step `just verify-quint`**, at `b715254` with uncommitted changes; `quint/` was
  as `4cf13c5` commits it. The pass took 2294 s, every witness was reached and every
  mutant caught. Cargo runs and `just check` overlapped it, so the time is not a clean one.

  ```text
  verify-quint: quint: verified in 2668 s: 1 instance, 36 properties, 10 witnesses, 18 mutants, 30 runs
  exit 0
  ```

  The branch was first pushed before it ended, on the maintainer's word: "if we are only
  waiting on `just verify-quint` go ahead and push."

### Tests, red first (step 4)

**The library** (`ai_tmp/t45/red-library.txt`, at `126cb09` with uncommitted changes, test
edits only; exit 100, `157 tests run: 148 passed, 9 failed, 0 skipped`). The three
failures not in the table are the changed assertions of S042, S049 and one unit test.

| New test | Scenario | Tags beside `guarantee.ConsumerIdAcceptedOnFirstUse` | Red for |
| --- | --- | --- | --- |
| `identity::a_pull_by_an_id_never_seen_before_claims_a_pocket` | S094 | none | `UnknownConsumer` where a claim's batch was expected |
| `identity::two_callers_with_one_id_share_one_lease` | S095 | `invariant.OneActiveLeasePerConsumer` | the first pull by `shared` was `UnknownConsumer` |
| `identity::the_lease_read_by_an_id_never_seen_before_answers_no_lease` | S096 | `surface-exposure.Consuming` | `Err(UnknownConsumer)` against `Ok(None)` |
| `identity::each_lease_action_by_an_id_never_seen_before_is_answered_by_the_lease_refusals` | S097 | `guarantee.ActionsNameTheirLease` | eight `UnknownConsumer` against four `LeaseNotActive` and four `LeaseNotYours` |
| units `queue::renew::tests::the_consumer_index_holds_an_id_only_while_it_holds_a_lease_across_a_release` and `queue::expiry::tests::…_across_an_expiry` | none | no tag at all (X4) | the index kept the id with `None` after the release, and after the lapse |

**The wire** (`ai_tmp/t45/red-wire.txt`, headed "126cb09 (scratch copy of HEAD, plus the
new wire tests only)", since the worktree's library had already changed). Two runs, both
exit 100. Verbatim, the worktree's text: 8 run, 8 failed. Scaffolded, four of the eight
with one `joined(…)` line for the parties that are not the subject: 4 run, 4 failed. At
`126cb09` a publish with no join is refused, which hides the consumer's answer.

| New test, in `crates/pachinko/tests/` | Scenario | Tags, as above | Red at `126cb09` |
| --- | --- | --- | --- |
| `http.rs`, `a_pull_by_a_consumer_id_never_seen_before_claims_a_pocket_over_http` | S094 | none | verbatim at its publish; scaffolded at the pull, 404 `unknown_consumer` |
| `http.rs`, `two_callers_with_one_consumer_id_share_one_lease_over_http` | S095 | `invariant.OneActiveLeasePerConsumer` | scaffolded: 404 `unknown_consumer` at the first pull by `shared` |
| `http.rs`, `the_lease_read_by_a_consumer_id_never_seen_before_answers_204` | S096 | `surface-exposure.Consuming` | verbatim: 404 against 204 |
| `http.rs`, `each_lease_action_by_a_consumer_id_never_seen_before_is_answered_by_the_lease_refusals` | S097 | `guarantee.ActionsNameTheirLease` | scaffolded: eight 404 against four 409 `lease_not_active` and four 403 `lease_not_yours` |
| `http.rs`, `a_publish_that_still_sends_publisher_id_is_accepted_and_the_field_ignored` | none (3b) | no tag at all | verbatim: 404 `unknown_publisher` and 400 "missing field" against 200 twice |
| `http.rs`, `the_join_routes_no_longer_exist` | none | no tag at all | verbatim: 201 and 201 against 404 and 404 |
| `batch_publish.rs`, `a_batch_is_published_at_post_records` | none (3a) | `surface-provides.Publishing` alone | verbatim: 404 against 200 with two outcomes |
| `batch_publish.rs`, `the_batch_routes_old_path_no_longer_exists` | none | no tag at all | verbatim: red on the body alone, a 404 with `unknown_publisher`; scaffolded: 200 against 404 |

**The double** (`ai_tmp/t45/red-double.txt`, at `126cb09` with uncommitted changes, the
package untouched; `just python-double` exit 1, `Ran 284 tests`,
`FAILED (failures=12, errors=11)`). The 11 errors are the four new tests, S097 as eight
subtests. The 12 failures are all in `tests/test_coverage.py`: ten because the
specification and the catalog had already moved, two following from the four errors.

| New test, in `double/tests/` | Scenario | Red for |
| --- | --- | --- |
| `test_pull.py`, `FirstUseTest.test_a_pull_by_an_id_never_seen_before_claims_a_pocket` | S094 | `UnknownConsumer` for `'stranger'` |
| `test_pull.py`, `FirstUseTest.test_two_callers_with_one_id_share_one_lease` | S095 | `UnknownConsumer` for `'shared'` |
| `test_ack_nack.py`, `LeaseViewTest.test_the_lease_read_by_an_id_never_seen_before_answers_no_lease` | S096 | `UnknownConsumer` for `'stranger'` |
| `test_settle.py`, `FencingTest.test_each_lease_action_by_an_id_never_seen_before_is_answered_by_the_lease_refusal` | S097 | the same, in each of eight subtests |

One failure from each file, in that order (S096 in all three):

```text
      left: Err(UnknownConsumer(ConsumerId("stranger")))
     right: Ok(None)
      left: (404, Object {"error": String("unknown_consumer"), "message": String("consumer stranger has not joined")})
     right: (204, Null)
pachinko_double.refusals.UnknownConsumer: no consumer with id 'stranger' has joined
```

| Not red, or not shown red | Why |
| --- | --- |
| S095's sharing half, in all three | A joined id that pulled twice already shared its lease. The red is the first pull by an id that never joined; the later assertions pin behaviour that existed and that the specification now states |
| S027 and S053 in the library; the walk's lost steps and labels | Each loses an assertion on `Snapshot.consumers` (X4), or a step whose rule is gone. A removed assertion has no red form |
| Added green: the library's unit `queue::tests::nothing_is_kept_for_a_consumer_id_that_holds_no_lease` and the service's unit `a_pull_refusal_that_reaches_a_handler_is_the_forced_arm` | Neither could have been red for the right reason: the old index was empty for an unjoined id too, and the old wildcard arm already answered 503 `not_ready` |
| Three untagged tests in the double: `test_the_consumer_index_has_an_entry_only_for_an_id_that_holds_an_active_lease`, `test_a_consumer_id_is_a_plain_string_with_nothing_to_dangle_from`, `test_two_value_equal_pockets_count_as_two` | Its report holds no red evidence for them |

### Every changed test and the clause that moved it

Clause names such as "answer 4" and "X4" are rows of the step-1 table. Sources:
`wp-c-report.md`, `wp-d-report.md` and `wp-e-report.md` under `ai_tmp/t45/`.

| Library test | Clause | Change |
| --- | --- | --- |
| `identity::a_publisher_joins_once` (S009), `identity::a_consumer_joins_once` (S010) | each join rule and its id invariant removed | removed |
| `identity::a_publish_by_a_publisher_that_never_joined_is_refused_and_changes_nothing` | `Publish` takes no publisher | removed |
| `identity::a_pull_or_lease_read_by_a_consumer_that_never_joined_is_refused_and_changes_nothing` | `ConsumerIdAcceptedOnFirstUse`, answer 4 | removed; S094 and S096 replace it |
| `lease::an_unknown_consumer_is_refused_before_any_lease_guard` | answer 4 | removed; S097 replaces it |
| `settle::rejected_acks_change_nothing_not_even_the_leases_expiry` (S042), `settle::rejected_nacks_change_nothing_and_create_no_dead_letter` (S049) | answer 4 | the `"nobody"` case: `UnknownConsumer`, now `LeaseNotYours` |
| `pull::a_pull_claims_the_front_pocket_leases_it_and_holds_the_batch` (S027) | X4 | the assertion on the registry goes, with two tags whose ids went |
| `lease::a_release_requeues_the_pocket_at_the_back_and_its_held_records_in_place` (S053) | X4 | the assertion over `snapshot.consumers` goes; `snapshot.leases.is_empty()` stands |
| `invariants::every_invariant_holds_after_every_step_of_any_walk` | both rules, both invariants, the `Publish` trigger, answer 4 | two checks and two tags go; no join step; the pull comparison is `assert_eq!(got, Ok(expected))` |
| `invariants::the_walk_reaches_every_state_and_every_outcome` | the same | `WANTED` loses ten labels; 71 remain, reached at 512 walks with no weight re-tuned |
| the shared check `one_active_lease_per_consumer` in `tests/queue/fixture.rs` | X4; the invariant restated pairwise | distinct ids over the active leases stands; the loop over `Snapshot.consumers` goes |
| unit `error::tests::every_variant_says_what_was_refused` | the removed refusals | four cases go |
| unit `queue::pull::tests::a_repeated_lease_id_that_is_still_active_refuses_the_claim_and_changes_nothing` | X4 | `Some(&None)` for `c2`, now `None` |
| unit `ids::tests::names_convert_from_text_and_display_as_it` | `PublisherId` removed | the same line over `ConsumerId` |

Doc examples whose assertion changed, under answer 4 or X4: `Queue`, `Queue::lease_view`,
`PublishError`, `PullError`, `testing::Snapshot`, and three `.unwrap().unwrap()` lines.

| Service test | Clause | Change |
| --- | --- | --- |
| units `publisher_exists_is_409`, `consumer_exists_is_409` | the join rules removed | removed |
| units `unknown_publisher_is_404`, `an_unjoined_publisher_is_refused_at_the_first_row_with_nothing_landed` | `Publish` takes no publisher | removed |
| unit `unknown_consumer_is_404` | answer 4 | removed |
| `an_unjoined_publishers_batch_lands_nothing_and_shape_checks_come_first` | `Publish` takes no publisher | removed whole; its row-limit half is still asserted by `more_rows_than_the_limit_are_too_many_rows_and_the_limit_itself_is_accepted` |
| the four `…_by_an_unjoined_consumer_is_unknown_consumer` tests | answer 4 | removed; one S097 wire test replaces them |
| `the_api_routes_are_bounded_and_the_probes_answer_beside_them` | both rules; 3a | `[408; 12]`, now `[408; 10]`; the batch line is `POST /records` |
| `every_join_publish_and_pull_refusal_has_its_own_mapping`, now `the_publish_refusal_has_its_own_mapping` | both rules, `Publish`, answer 4 | five pairs, now `EqualRank` alone |
| `every_lease_action_refusal_has_its_own_mapping` | answer 4 | the `UnknownConsumer` pair goes |
| `the_owner_applies_commands_in_arrival_order` | `ConsumerJoins` removed | a pull, a publish, a pull and an equal-rank publish stand in for the joins; each answer still depends on the order |
| `a_full_channel_makes_the_sender_wait_not_fail`, `neither_lane_starves_the_other_when_both_stay_ready` | `ConsumerJoins` removed, as filler | joins, now lease reads answering `Ok(None)` |
| `a_full_channel_makes_a_batch_publish_wait_then_succeed` | `PublisherJoins` removed, as filler | a join, now a pull answering `NoPocketAvailable` |
| `the_owner_reports_serving_then_stops_when_told_and_drops_its_inbox` | `PublisherJoins` removed, as filler | a join, now a lease read answering `Ok(None)` |
| `the_owner_ends_once_every_handle_is_dropped` | answer 4 | the lease read was `UnknownConsumer`, now `Ok(None)`; the copy's command was a join, now a pull answering `NoPocketAvailable` |
| `each_domain_refusal_has_its_status_and_code`, now `an_equal_rank_publish_is_409_equal_rank_and_says_it_is_rejected` | both rules, `Publish`, answer 4 | five assertions go; the three left are unchanged |

| Double test, in `double/tests/` | Clause | Change |
| --- | --- | --- |
| `test_identity.py`: S009, S010 and `test_a_publisher_and_a_consumer_may_share_an_id` | the two rules removed; answer 5 | removed with the file |
| `test_publish.py`, `test_a_publish_by_a_publisher_that_never_joined_is_refused_and_changes_nothing` | `UnknownPublisher` and the publisher argument removed | removed |
| `test_invariants.py`, `test_two_publishers_with_one_id`, `test_two_consumers_with_one_id` | the two invariants removed | removed |
| `test_pull.py`, `test_a_pull_by_a_consumer_that_never_joined_is_refused_and_changes_nothing` | accepted on first use | rewritten as S094 |
| `test_settle.py`, `test_a_renew_by_a_consumer_that_never_joined_is_refused_and_changes_nothing`, `test_a_release_by_a_consumer_that_never_joined_is_refused_and_reads_no_clock` | answer 4 | folded into S097 |
| `test_ack_nack.py`, `test_a_consumer_that_never_joined_is_refused_and_reads_no_clock` | answer 4 | rewritten as S096 |
| `test_ack_nack.py`, S042 and S049 | answer 4 | `"nobody"`: `UnknownConsumer`, now `LeaseFenced` |
| `test_settle.py`, S053 | X4 | `active_leases_by_consumer["c1"]`, now `.get("c1", ())`; it asserts the same `()` |
| `test_inspection.py`: `test_it_holds_the_whole_state`, `test_its_collections_are_tuples_whatever_it_was_given`, `test_every_reference_names_an_entity_the_snapshot_holds` | X4, and 1a for the last | two field names go; the sample collection is pockets; six refused cases, now four |
| `test_interface.py`, `test_the_lists_hold_8_7_and_15_names`, now `…_11_names` | the ruling | `[8, 7, 15]`, now `[8, 7, 11]` |
| `test_invariants.py`, `test_the_registry_holds_35_invariants`, now `…_33_invariants` | the ruling | 35, now 33 |
| `test_coverage.py`, the three count tests, renamed for 95 scenarios, 30 rules and 33 invariants | answer 5, the ruling | 93, 32 and 35 |

Setup only: each lost a join, a publisher argument or a `publisher_id`, and no assertion
changed.

| | Files and counts |
| --- | --- |
| Library | `tests/queue/fixture.rs` (4 helpers), `expiry.rs` (2 tests, S034 among them), `publish.rs` (1 test, S020), `decay.rs` (1 helper), `pull.rs` (2 helpers), `walk/model.rs` (1 helper); one unit test each in `src/queue/pull.rs` and `renew.rs`, one helper in `src/queue/expiry.rs`; `benches/workloads.rs` (`joined()` is `empty()`; 3 benches); 12 doc examples. No exception |
| Service | `tests/http.rs` (`join` and `joined` removed; 17 drive functions), `tests/batch_publish.rs` (10 drive functions; 11 call sites post to `/records`), `src/actor.rs` (`setup()` and four unit tests), `src/serve.rs` (the `PUBLISH` body; one request is now `GET /consumers/c/lease`). No exception beyond the table above |
| Double | The publisher left a `publish` call in `fixtures.py` (4), `test_ack_nack.py` (14), `test_settle.py` (3) and once each in six more files; joins left `fixtures.py`, `test_decay.py` (S002), `test_expiry.py` (S034) and `test_pull.py` (S001); hand-built snapshots lost `consumers=` or `publishers=` in seven files. One exception in a scenario test: S053's line above, where the plan expected no change |

Read from the three reports, no scenario outside S009, S010, S027, S042, S049, S053 and
S094 to S097 has an assertion of its own changed. One shared check did gain an assertion
after review T45-3: `Fixture::check` now holds each consumer id's lease read against the
snapshot's active leases, in place of what `Snapshot.consumers` showed (X4). 40 tests
reach it beside the two walk tests, 34 scenarios among them. `ai_tmp/review/T45-3/verdicts.md`
names each, and none had a line of its own changed.

### The code (step 5)

Removed from `libpachinko`: `Queue::publisher_joins`, `Queue::consumer_joins`,
`JoinError`, `PublisherId`, `PublishError::UnknownPublisher`,
`PullError::UnknownConsumer`, `LeaseActionError::UnknownConsumer`, and behind `testing`,
`Snapshot.publishers` and `Snapshot.consumers`. Changed: `Queue::publish` takes a
`Publication` alone, and `Queue::lease_view` returns `Option<LeaseView>`. At `126cb09`
with uncommitted changes (`ai_tmp/t45/semver.txt`), `just semver 126cb09`:

```text
semver: libpachinko baseline 126cb09
     Checked [   0.008s] 202 checks: 196 pass, 6 fail, 0 warn, 58 skip
     Summary semver requires new major version: 6 major and 0 minor checks failed
semver exit 100
```

The six failed lints name exactly the nine removals and `Queue::publish` taking one
parameter for two. Exit 100 is the report the ticket asks for. It does not see
`Queue::lease_view`'s return type; `CHANGELOG.md` carries that one as BREAKING.

| | What it keeps for a consumer id, and when the entry leaves |
| --- | --- |
| Library | One entry, consumer id to lease id, in `Queue.active_by_consumer`, only while the id holds an active lease. In on a pull that claims; out on a release and on a lapse. A pull that finds no pocket, the lease read and a refused action add nothing. Three unit tests beside the private field pin it |
| Service | Nothing of its own. By a reading of `rg -n 'ConsumerId' crates/pachinko/src`, 37 lines that are not comments: each is an import, a `consumer_id: ConsumerId` field or parameter of one command, or a `ConsumerId::new` at a call. No collection holds one |
| Double | Nothing of its own: `Snapshot.active_leases_by_consumer` is rebuilt from the active leases for each snapshot. It still never forgets a lease (note N24, unchanged), so its leases grow with leases granted, not with ids seen |
| Quint model | Its state holds no consumer |

- **The removed routes** answer 404 with no body, never 405: `POST /publishers/p1`,
  `POST /consumers/c1` and `POST /publishers/p1/publish`. Two tests pin `(404, Value::Null)`.
- **The load generator** joins nothing, sends no `publisher_id` and posts batches to
  `/records`. Its 12 unit tests are unchanged. A smoke run against the built service on
  loopback ended with 0 errors for `publish`, `batch`, `mix`, `consume` and `lapse`.

Gates as the service package ran them (`ai_tmp/t45/wp-d-report.md`), at `126cb09` with
uncommitted changes, while the handbook and the double were still being edited:

```text
just fmt-check, just clippy, just doc                                   exit 0 each
just test: 275 tests run: 275 passed, 0 skipped; doctests 104, 4, 26    exit 0
just test-loadgen: 12 passed; 0 failed                                  exit 0
just effects: the fixture trips every ban exactly once, and pachinko
  trips none.                                                           exit 0
just coverage: TOTAL 4467 lines, 40 missed, 99.10%                      exit 0
just metrics: 100.0% (503 functions), 100.0% (351 functions)            exit 0
just bench (a build and one run, 41 s; no gate)                         exit 0
```

- Two forced arms lost their only test with the unknown publisher: `src/actor.rs:491` and
  the closure at `src/http/batch.rs:95` in `crates/pachinko/`, which no longer names a
  first row (a departure from the plan).
- Every `// obligation:` tag under `crates/` is one of the 231 planned ids or names one of
  the 13 guarantees: a check of the 240 distinct tags against `plan-after.json`.
- One sentence of `docs/reference/http-api.md` is the service agent's inference, not the
  ruling's: "Workers that are each to hold a pocket of their own each send an id of their
  own."
- `CHANGELOG.md` lists the library's items under `libpachinko` and the routes and codes
  under `pachinko`, which is how "under both Unreleased sections" was read.

### The double (step 6) and the handbook (step 7)

**The double** (`ai_tmp/t45/wp-e-report.md`). At `126cb09` with uncommitted changes,
`just python-double`, last run, exit 0: `Ran 281 tests`, `OK`.

| Under | What changed |
| --- | --- |
| `double/pachinko_double/`, `double/tests/` | Deleted: `identity.py`, `tests/test_identity.py`, `model.Publisher`, `model.Consumer`, the four refusals, both joins, `Queue._require_consumer`, `Snapshot.publishers` and `consumers`, two invariant checks. `LeaseFenced` stays |
| `double/README.md` | The counts, the module table, the apply flow, the entity and rule figures, the invariant table and the walkthrough, which `tests/test_guide.py` runs |
| `double/SPEC-NOTES.md` | Finding 4 reads "Answered … by decision 0027" and finding 5 gains "Applied, for N12"; N10, N12, N18 and N22 are rewritten in the form T49 gave N27; the figures under N10, N11, N15 and N19 lose the gate or the publisher. No note or test labels an unknown-id refusal `impl-choice` |
| Figures | Edited by hand. No recipe draws them: `just diagrams` writes under `docs/decisions/` only. `double/diagrams/findings-notes.svg` follows T49's hand edit and parses (`xmllint --noout`). The mermaid figures are inline and were not rendered |

**The handbook** (`ai_tmp/t45/wp-f-report.md`). At `126cb09` with uncommitted changes,
`just check-docs`, last run, exit 0: `Validated 56 pages and 57 canonical topics.`;
`just check-agents`, exit 0: `Validated AGENTS.md, 2 adapters, and 14 skills.`

| Under | What changed |
| --- | --- |
| Decision 0027 | New: `docs/decisions/0027-no-joining.md`, "No joining: a consumer is the id it sends", registered in `docs/manifest.yml` and `docs/decisions/README.md`. The file was untracked while the package ran, so the recipe's three hooks had not read it |
| Decision 0019 | One dated sentence at the end of its Wire paragraph, pointing at 0027. The ticket's inference was checked at `cf1a6b2`: PR 39's routes held both joins |
| Decision 0022 | Three dated notes, nothing removed, and a fourth for the bound: which passages describe the old model; two of the four invariants true by representation remain; the counts 10, 36, 10 and 18. Its timings and depths were not measured again |
| The waiver | `docs/how-to/work-with-the-specs.md` admits the one ruled waiver, on `external entity Consumer`, and says a second needs a ruling of its own. The two pages of the 2026-12-08 answer, `docs/reference/quality-gates.md` and step 7 of `.agents/skills/spec-change/SKILL.md` follow it |
| Pages and counts | `docs/reference/testing.md`: 95 scenarios, 17 of them `wire` (the executing agent set that count and the four wire cells), 33 invariants, rows S094 to S097, one sentence on the gap at S009 and S010. `docs/project/repository-map.md`: 33. Also the other handbook pages of Files touched, `docs/explanation/tick-order.md` and `CHANGELOG.md`. The transcripts in `README.md` and `docs/how-to/test-and-debug.md` were edited by hand and not run |

**The follow-up ticket** answer 3b asked for is `tickets/T54-reject-unknown-fields.md`.
The index held T54 for T43's set, which left it unused; T42's branch has T55.

### Review T45-3 (the whole diff)

Over `126cb09..b715254`. Harness and model: `codex exec -m gpt-6.2-sol
-c model_reasoning_effort=high -s read-only`, both lenses, one round since no finding was
high. Triage and most fixes by a separate Claude subagent; the two marked "agent" are the
executing agent's, and B02 was fixed by the subagent that wrote the model. 16 findings,
15 distinct, all valid, three of them only in part.

| Finding | Severity after triage | What was wrong | Fix |
| --- | --- | --- | --- |
| C01 | low (raised as medium) | With `Snapshot.consumers` gone, nothing compared the consumer index with the leases after each walk step | `lease_reads_agree` in `tests/queue/fixture.rs`, run after every walk step and by `Fixture::check`. No snapshot field came back |
| C02 | low | Four changed files were not in Files touched | added (agent) |
| C03 | low | Decision 0027 read as if a body with `publisher_id` were dropped, and left out the empty `records` | reworded |
| C04, B05 | low | "The queue keeps an id only while it holds a lease" is true of the index and false of a dead letter's `nacked_by` | reworded in `lib.rs`, `queue.rs`, `CHANGELOG.md` and 0027 |
| C05 | low | The handbook admitted the waiver for a class of entities; one was ruled | narrowed to `external entity Consumer` |
| C06 | low, in part | `LeaseNotYours` and `RecordNotHeld` had no doctest of their own | one each |
| C07 | low | The S095 wire test never compared `expires_at` | it does |
| C08 | low | `double/SPEC-NOTES.md` said the model covers the lease read and every lease action | says what the model has a step for |
| B01 | low (raised as medium) | The refused-claim test compared snapshots, which do not show the index | also the lease read, and the refused id's next pull |
| B02 | medium | The model's `ConsumerIdAcceptedOnFirstUse` held if `step` never offered one id a pull | it now also says that for every id in `consumerIds` exactly one pull guard holds |
| B03 | medium | No test sent a stale `publisher_id` in a batch | one test, on the body and on a row |
| B04 | low | The closing search matched tokio's `JoinError` | narrowed (agent) |
| B06 | low | No test held "base64 on every row before any size" | one test |
| B07 | low | No test pinned the load generator's requests | two tests |
| B08 | low | The walk could lose its second payload tag unseen | a label only a second tag reaches |

- **Red evidence:** `ai_tmp/t45/red-fix.txt`, 13 runs, each a scratch edit of the code
  under test or of the generator, taken out again. The doctests and the prose have none.
- **New tests:** two batch tests, two load generator tests, two doctests. Changed: the
  refused-claim test, the S095 wire driver, the reach test's label list, `Fixture::check`.
- **Handed back:** five error variants have no doctest of their own
  (`LeaseActionError::LeaseNotActive`, both of `LeaseIdError`, both of `ConfigError`);
  each is in its enum's or a method's compiled example, which is how "every public item
  has a doctest" was read.

### The `code-review` skill, after T45-3

A read-only pass by a Claude subagent over `126cb09` to the working tree found no
correctness bug and three nits.

- `double/pachinko_double/consuming.py` and `inspection.py` quoted the surface with
  `caller.id`, the binding's earlier name. Fixed: `party.id`.
- The load generator's joins opened each client's connection before the clock started, so
  its connects are now inside the timed window, and a short run with many clients reads
  a little lower than before this ticket. Its module doc says so; no warm-up request was
  added.
- A publish refusal added to the library later would need a mapping on the batch route as
  well as in `Refusal::from_publish`. Left: no such refusal exists, and `publish_batch`'s
  doc comment says what that arm is.

### Left for others

None of these is this ticket's to edit.

| Where | What is stale or open |
| --- | --- |
| `tickets/T39-decide-q2-q6.md` line 346, `tickets/T47-start-rule-and-config-bounds.md` line 528 | Each asks that the scenario ids "run contiguously". S009 and S010 are a gap, and T39 plans to number from S094, which is taken |
| `tickets/T46-no-claim-without-records.md` lines 160 and 169; `tickets/T50-lease-id.md` lines 416 and 587; `tickets/T52-refusals.md` line 311; `tickets/T53-pockets-as-object-storage.md` lines 171 and 213 | Tickets still `todo` that cite a removed refusal, code, route or `publisher_id` (the service report's search) |
| `docs/how-to/work-with-the-specs.md` line 57 | Quotes a `verify-quint` last line of 12 properties and 7 runs. Stale before this ticket; it stays, by the executing agent's choice |
| `double/SPEC-NOTES.md`, findings 2, 3 and 5 | Still say "Lands in `tickets/T43-caller-contract.md`", though T43 has merged |
| `.scratch/quint-model/` | QM20 to QM22 and the README's domain sentences, as answers X1 and X3 say; `QM04-publish.md` line 144 names a removed thing |
| `entity-fields.Consumer`, `surface-actor.Consuming`, `surface-actor.Publishing` | Three obligation ids held by no test: their holders were the removed join and unknown-id tests, and nothing now restricts who may call. The acceptance criterion asks that every tag name a planned id, which holds; it does not ask that every id have a holder |

### Departures from the ticket's text

- **Order.** The Quint model moved with the specification, before the tests and the code,
  by the same-change rule in `AGENTS.md` and so that `just verify-quint` could be timed.
- **Files beyond Files touched as first written,** each shared, own lines: the two of X5;
  the two waiver pages; `docs/reference/quality-gates.md`; step 7 of
  `.agents/skills/spec-change/SKILL.md`; `docs/explanation/tick-order.md`;
  `crates/pachinko/src/http/lease_read.rs`, left out of the table by oversight.
- **The closing search for `JoinError` was narrowed.** It matched `tokio::task::JoinError`
  in `crates/pachinko/src/serve.rs`, unrelated and there before this ticket.
- **The reach list lost ten labels, not six:** "no other label is removed" is read as "no
  label that is still reachable".
- **One S097 wire test stands for the four unjoined-consumer tests.**
- **The model has a property the plan did not,** `ConsumerIdAcceptedOnFirstUse`.
- **`PublisherId` joined the removed names,** as the Open points say.

### Verification output

At `4cf13c5`, a clean worktree. `origin/quint-spec` was fetched just before and was still
`05f891d`, already merged. The removed-names search also read `double/pachinko_double`,
`double/tests`, `double/README.md` and `quint`.

```text
just check-specs     allium check: 1 specifications, no diagnostics and no findings.     exit 0
just analyse-specs   allium analyse: 1 specifications, no diagnostics and no findings.   exit 0
just plan-spec pachinko   231 distinct ids                                               exit 0
removed names        no match (rg's status 1)                                            exit 0
join routes          no match (rg's status 1)                                            exit 0
join prose           no match (rg's status 1)                                            exit 0
module invariants    33; the prose counts agree                                          exit 0
just test            277 tests run: 277 passed, 0 skipped; doctests 106, 4, 26           exit 0
just test-loadgen    14 passed; 0 failed                                                 exit 0
just coverage        TOTAL 4467 lines, 40 missed, 99.10%                                 exit 0
just effects         the fixture trips every ban exactly once, and pachinko trips none.  exit 0
just semver 126cb09  202 checks: 196 pass, 6 fail (the intended removals)                exit 100
just python-double   Ran 281 tests, OK                                                   exit 0
just check           All checks passed and the worktree is unchanged.                    exit 0
git status --short   (nothing)                                                           exit 0
```

`just verify-quint` is quoted under "The stop at step 6".

## Open points

- The seven points of "What the ruling leaves open" were settled at step 1; the
  hand-back notes quote each answer.
- The double moves in this ticket: the base holds it.
- `PublisherId` goes: no publisher id is left on the wire.
- Settled at step 6: `just verify-quint` does not fit the CI job at 6 steps without the
  joins. The maintainer ruled 5 steps, and a 90-minute job until the recipe is split.
- `just audit` fails in CI on pull request 79: `serde`, `serde_core` and `serde_derive`
  1.0.229 were yanked on 2026-12-08. This ticket changes no lock file, so the base has
  the same pins; the update is a change of its own.
