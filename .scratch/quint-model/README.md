# Tickets for a Quint model of the Pachinko queue

`docs/specs/pachinko.allium` decides what the queue does: 31 rules, 38 invariants and 17
surface guarantees. Two implementations follow it, the Rust crates and the Python double
under `double/`. Nothing checks the design itself exhaustively. The proptest walk in
`crates/libpachinko/tests/queue/walk.rs` samples 512 random walks, and the double is a
second derivation of the specification, not a proof of it.

These tickets write a Quint model of the queue, check it with Apalache at small
bounds, and then tie it to the Rust by replaying the model's traces. The Quint CLI 0.34.0
and Apalache 0.62.4 are already pinned and guarded (decision 0021,
`docs/decisions/0021-project-managed-quint-cli.md`, and the tickets under
`.scratch/apalache/`). No `.qnt` module exists yet, no gate runs Quint, and no document
says how a Quint model relates to the Allium. QM02 writes that document, decision 0022.

The tickets follow the format of `.scratch/tickets/README.md`, "Ticket format", with three more
sections that `.scratch/apalache/AP02-checksummed-apalache.md` also has: "Design proposed
in this ticket", "Claims this ticket checks" and "Adversarial review". Each cites
`.scratch/tickets/CONVENTIONS.md` by section and carries, word for word, the shared rules and the
review deltas printed below.

## Rulings these tickets rest on

The maintainer made these seven rulings on 2026-11-24 and 2026-11-25. Every ticket takes
them as fixed. A ticket that finds one cannot hold stops and asks.

1. **Purpose.** The model checks the design first. Tying the model to the
   implementations comes second.
2. **Gates.** `check-quint`, which runs `quint typecheck`, joins `just check`. A separate
   recipe, `verify-quint`, runs `quint verify` over every instance at stated bounds. It
   runs locally and in its own CI job, and that job joins `needs` of the one required
   `check` job from the day it lands.
3. **Sequencing.** The series starts now, against today's specification. A later
   specification ticket that changes modelled behaviour updates the model in the same
   change. The model never settles the Allium's two open questions.
4. **Verified.** Three things together: a bounded `quint verify` at the walk's small
   domains (2 publishers, 3 consumers, 3 pockets, 3 record keys, ranks 0 to 3), a
   reachability witness for every rule, and seeded mutants that the checker catches. The
   domains are a ruling: a ticket that cannot fit them inside the CI timeout stops and
   asks, and never shrinks them. Inductive invariants are a follow-up, QM13.
5. **Lapse.** An untimed lapse lands first: any active lease may lapse at any moment.
   The clock, the timestamps, the TTLs and decay wait for `T55` (the specification ticket
   `T42` created, now landed).
6. **Conformance.** The Rust replays the model's traces first. The Python double's replay
   is a follow-up, QM12.
7. **Location.** The model lives under `quint/` at the repository root.

## Before QM01 starts

- **The series base is the maintainer's choice.** The series needs the Quint CLI pin,
  AP01, AP02 and the Python double in its base. On 2026-11-25 they were on the branch
  `mk-quint-spec-tickets` (commit `cf1f3f3`) and not on `main`. If all of them have
  merged, the series base is `main`. If not, the maintainer names it before QM01's
  step 1.
- **Read "the series base" wherever `.scratch/tickets/CONVENTIONS.md` §11 says `main`.** A ticket's
  worktree starts from the series base once every ticket in its `depends_on` has merged
  there. Its closing fetch, its merge or rebase and its fresh evidence are against the
  series base too.
- **The records under `.scratch/apalache/` are tracked.** A ticket of this series may
  cite them for what was run, where `.scratch/tickets/CONVENTIONS.md` §11 bars a scratch
  citation. A command a step needs is still written out in the ticket.
- **A red control of the hash check is not a gate run.** Shared rule 11 has the
  fixtures regenerated before any gate runs, so that no gate is read against stale
  fixtures. A control a ticket states, which runs `just check-quint`,
  `just quint-traces check` or `just verify-quint` for its failure on stale fixtures, is
  not such a run, as in QM11's step 4. It is never quoted as a pass.
- **Commit these files first.** An untracked file does not appear in a new worktree.
  Before step 1, `git ls-files .scratch/quint-model/` in the new worktree must list this
  README and the ticket being run.
- **Decision 0022 is the next free number today** (`docs/decisions/README.md` says "The
  next decision is 0022"). If another change has taken it by the time QM02 runs, QM02
  takes the next free number and every later ticket reads "0022" as that number. A
  later ticket finds the record with
  `rg -l '^canonical_for: \[decision_quint_model\]' docs/decisions`, which prints one
  path, never by its number.
- **A worktree in flight fails `just check` after QM02 merges into its base**, until it
  runs `just install-quint` (network). `check-quint` needs the CLI, and only
  `just initialize` and `just install-quint` install it.
- **The paths are a proposal.** A rename of `quint/`, of a recipe or of a pin file
  applies to every ticket of the series and to the shared rules.
- **Later tickets are written against recommended answers.** Several tickets put a
  design point to the maintainer (see "Design points a ticket settles"). The tickets
  after them assume the recommended answer. If the maintainer rules otherwise, the
  ruling ticket edits the sentences the ruling changes in the later tickets and in this
  README, and lists them in its hand-back. The seven T tickets that carry the model's
  clause name paths and commands that QM02, QM03, QM10 and QM12 propose; a ruling that
  moves one is carried into those tickets too, where they are still `todo`.

## Design fixed before QM01

The first block is the maintainer's, from the plan this series came from.

- **One state machine in one file that grows.** `quint/pachinko.qnt` holds one module,
  `pachinko`, whose sections follow the Allium's order. The domains and the config
  values are `const`s.
- **Bounds are instance modules.** Each sits at the foot of `quint/pachinko.qnt`, is
  named `pachinko_<bound>`, and imports `pachinko` with its constants set. The first is
  `pachinko_walk`. "Every module", for `verify-quint`, means every instance module.
- **Rule names are verbatim.** A sum type `Rule` has one variant for each Allium rule
  the model has so far, spelt as the Allium spells it. The ticket that owns a rule adds
  its variant.
- **One action per cascade.** A pull with its `HoldRecord` steps is one action. A lease
  end with its `Freed` rules is one action. A publish with the revival its
  `PocketTouched` causes is one action. The Allium claims its invariants only after the
  whole chain, so no intermediate state exists in the model.
- **A ghost set of fired rules.** The variable `fired: Set[Rule]` holds the rules the
  last step fired, inner rules included.
- **Top-level actions mirror the walk's step vocabulary.** They are named after
  `WalkStep` in `crates/libpachinko/tests/queue/walk.rs`: `publisherJoins(publisher)`,
  `consumerJoins(consumer)`, `publish`, `pull`, `ack`, `nack`, `renew`, `release`, and
  from QM09 `advance(millis)` and `tick`. An argument that is a named field in
  `WalkStep` keeps its name.
- **Mutants are patches.** Each is a unified diff against `quint/pachinko.qnt`, kept
  under `quint/mutants/` and applied to a scratch copy. No glob sweeps a mutant into
  `check-quint`.
- **No clock before QM09.** QM02 to QM08 omit `now` and every timestamp field.
- **The model never leads the specification.** A counterexample that shows the Allium is
  wrong, or silent, stops the ticket and goes to the maintainer as a question. It is
  never answered by weakening an invariant or by changing the model alone.
- **Excluded, with the reason stated in decision 0022:**
  - liveness: `ExpiryRecoversWithinTtl` is checked only as safety fragments;
  - the eviction order under `NeverRefusedForCapacity`, because the Allium has no rule
    for it and bounds no memory;
  - both open questions.

The second block was added on 2026-11-25, after Codex (Sol) reviewed this README. The
plan said the fired-rules ghost alone gives each rule its witness and turns a guarantee
about two states into an invariant over one. It does not: a label can be set by a step
that did nothing, and a set of labels cannot say in what order a batch was handed out.
QM02 is the first ticket to build on this block, and its first checkpoint puts the
block to the maintainer.

- **Every step is total.** A step in the domain that no rule answers is still a step.
  It changes nothing and leaves `fired` empty, as the Allium says of a publish at the
  stored rank: it "is rejected and changes nothing". The model then has no deadlock,
  and a refused step can be replayed. `step` offers each action over the whole of its
  domains whatever the state holds. No property can show that, since a step that is
  not offered is in no trace, so each model ticket's diff checkpoint reads `step` for
  it. A property, `UnansweredStepChangesNothing`, checks the rest: when `fired` is
  empty the state equals `prev` and `answer` is nothing. From QM09 `advance` is the one
  exception, and the property states it by the step `last` names: after `advance`,
  the clock may differ from `prev` as the action says and everything else is equal;
  after any tick `fired` holds at least `TickMovesTimeOn`, so `UnansweredStepChangesNothing`
  has no case for a tick; after any other step with `fired` empty the clock and
  `latest` are equal too.
- **Three more ghosts.** `last` is the step taken, with its arguments: a sum type `Step`
  with one variant per top-level action, plus `Init`. `answer` is what the step handed
  back: a batch, with its lease, its pocket and its records in order, or
  `NoPocketAvailable`, or nothing. `prev` is the state before the step. `step` writes
  `last` from the arguments it chose, and from QM10 `replayStep` does the same for the
  actions it offers. No action writes it, so that an action cannot report a step other
  than the one taken. No guard and no effect on the state reads a ghost.
- **A guard and an effect per rule.** `guard_<Rule>` is a pure definition over a state
  and the arguments of the trigger the rule answers. `effect_<Rule>` is an invariant: if
  `fired` holds the rule, then what the Allium's `ensures` says holds between `prev` and
  the state. It is transcribed from the Allium a second time, apart from the action,
  and it states its frame: what neither the rule nor another rule fired in the same
  step writes is equal in `prev` and the state. On a step that runs several stages, as
  QM09's `tick` does, "between `prev` and the state" reads "between the states before
  and after the stage that fired the rule". One more invariant,
  `FiredMatchesGuards`, says that `fired` holds exactly the rules whose guard held for
  the step `last` names: in `prev`, or, for a rule later in a chain, in the state the
  chain had reached. Where two rules of one chain write the same field, as a publish
  and a revival both advance the counter, their effects read it through one shared
  definition; the ticket that first meets the case adds the definition and says which
  earlier effect it edits.
- **Properties are named apart from everything else.** A property is a `val` with no
  parameter whose name starts with an upper-case letter, or `effect_<Rule>`. Every other
  definition starts with a lower-case letter. No definition uses Quint's `invariant`
  qualifier, which the CLI would collect by default. A part of a guarantee that a
  ticket checks before the guarantee's owner lands is a property of its own, named
  `<Guarantee>_<part>` or for what it says, and the owner keeps it.
- **A witness rests on those.** `witness_<Rule>` is `fired.contains(<Rule>)`. It means
  something because `FiredMatchesGuards` and `effect_<Rule>` hold.
- **The state can hold what an invariant forbids.** Leases are entities with an identity
  of their own, ended ones included, not a map from a pocket to its lease. The two shed
  queues are lists in creation order, not sets, so two identical stale publishes make
  two entries. An invariant may be true by representation only where the Allium's own
  notion of identity makes it so; decision 0022 lists each with the reason.
- **Every invariant is transcribed whole.** A condition that is always true in the model
  so far stays in the transcription (`HeldCopiesAgree` keeps
  `deferred_position = null` before deferral exists), so that a later ticket changes
  no earlier property.
- **`pachinko_walk` carries the walk's configuration as well as its domains.** The
  names are the walk's: consumers `c0` to `c2`, pockets `a`, `b` and `c`, record keys
  `k0` to `k2`. Pull limits are -1 to 3. A payload carries a tag of its own, `v0` or
  `v1`, from the constant `payloadTags`, since `payload` is its own argument of the
  Allium's `Publish` (decision 0027, answer X3).
  `max_pull_batch` is 2 and `max_consecutive_expiries` is 2. From QM09, `lease_ttl` is
  100 ms, `superseded_ttl` 150 ms and `dead_letter_ttl` 250 ms. Each constant enters
  with the ticket that first reads it.
- **Two step relations.** `step` offers every action and is what `verify-quint` checks.
  `replayStep` offers only the actions that have a `WalkStep`, and is what the trace
  fixtures are generated from. The untimed lapse of QM08 is a model-only action,
  `lapse(lease)`, in `step` alone.
- **A canary.** Every instance carries a property that is false on purpose.
  `verify-quint` requires it to be violated before it trusts a pass on that instance,
  and names every property it checks. It never relies on which properties the CLI
  finds by default.

A scratch module of this shape (a `Rule` sum type, `guard_<Rule>` definitions, one
record of state, `fired`, `last`, and an instance that imports the module with its
constants) passed `just quint typecheck` with the pinned CLI on 2026-11-25. Nothing else
about Quint was run for this series. Every other claim about the CLI's behaviour is in
"Claims the tickets check".

### Names every ticket uses

| Thing | Name | Created by |
| --- | --- | --- |
| The model | `quint/pachinko.qnt`, module `pachinko` | QM02 |
| An instance | module `pachinko_<bound>` at the foot of the model; the first is `pachinko_walk` | QM02 |
| The ghosts | `fired`, `last`, `answer`, `prev` | QM02 |
| The step relations | `step`, and `replayStep` | QM02; QM10, extended by QM11 |
| A rule's guard, effect and witness | `guard_<Rule>`, `effect_<Rule>`, `witness_<Rule>` | the rule's owner |
| The label checks | `FiredMatchesGuards`, `UnansweredStepChangesNothing` | QM02 |
| The gate's script | `scripts/check-quint.sh` | QM02 |
| An Allium invariant or guarantee as a property | its Allium name, unchanged | its owner |
| The canary | `Canary` | QM02 |
| A mutant | `quint/mutants/<ticket>-<slug>.patch`, the ticket id in lower case | the ticket that lists it; QM03 for the first |
| The typecheck gate | `just check-quint` | QM02 |
| The verify recipe | `just verify-quint`, running `scripts/verify-quint.sh` | QM03 |
| The part verify recipe | `just verify-quint-part <part> <receipts> [dir]`, running `scripts/verify-quint.sh --part` | QM16 |
| The join verify recipe | `just verify-quint-join <receipts> [dir]`, running `scripts/verify-quint.sh --join` | QM16 |
| A verification receipt | `<receipts>/<part>.receipt` (and `whole.receipt` in the whole run's temporary directory), format `verify-quint-receipt 2` (with `costs` digest; decision 0031) | QM16; T67 |
| The bounds and costs table | `quint/verify.txt` and `quint/costs.txt` | QM03; T67 |
| The verify CI job | `quint-part` (matrix, one part a leg) and `quint` (the join), in `.github/workflows/ci.yml` | QM03; split by QM18 |
| The evaluator's pin | `tools/quint/evaluator.txt` | QM01 |
| The evaluator's installer | `just install-quint-evaluator`, running `scripts/install-quint-evaluator.sh` | QM01 |
| The evaluator's pin check | `scripts/check-quint-evaluator-pin.sh`, in `just lock-check` | QM01 |
| The trace fixtures, their start and their recipe | `quint/traces/`, `replayInit`, `just quint-traces` | QM10 |
| A ticket's scratch | `ai_tmp/<ticket>/`, the ticket id in lower case | each ticket |

### Design points a ticket settles

These are not fixed here. The named ticket proposes an answer under "Design proposed in
this ticket", the maintainer rules, and later tickets take the ruling as fixed.

| Point | Settled in |
| --- | --- |
| The layout of the evaluator's pin file, one hash per platform, and where the stamp lives | QM01 |
| Which `just quint` commands need the evaluator, and what the guard does with `--backend typescript` | QM01 |
| The second design block above, as a whole | QM02 |
| How a lease is identified | QM02 |
| How the pocket order is written, in one section of the model | QM02 |
| How a witness is run: one `--observation` per run, or a negated invariant that must be violated | QM03 |
| What counts as a mutant caught by its named property, given that the CLI's exit status does not say | QM03 |
| The format of `quint/verify.txt`, `--max-steps` for each instance, and the CI job's `timeout-minutes` | QM03 |
| What `verify-quint` shows about the Apalache server that answers, and what it cannot | QM03 |
| What a step by a publisher or a consumer that has not joined does, the counter's first value, and which invariants are true by representation | QM04 |
| Whether a config bound is an `assume` or an invariant over the constants | QM05 |
| How the clock moves (model form for T42's ruled clock, landed in T55) | QM09 |
| The fixture format, the seed, how the model's hash is recorded, how a trace starts where the walk starts, and how the replay lists what it does not compare | QM10 |
| Which `tick` steps and which `advance` steps can be replayed | QM11 |

## Index

The `status:` field in each ticket's frontmatter is authoritative; this table is a
snapshot.

| Id | Title | File | Blocked by | Size | Status |
| --- | --- | --- | --- | --- | --- |
| QM01 | The Rust evaluator pinned by checksum | `QM01-evaluator-pin.md` | none | M | done |
| QM02 | Tracer: claim and release, decision 0022 and check-quint | `QM02-tracer-claim-and-release.md` | QM01 | L | done |
| QM03 | The verify recipe and its required CI job | `QM03-verify-recipe-and-ci.md` | QM02 | M | done |
| QM04 | Publish with nothing held | `QM04-publish.md` | QM03 | M | done |
| QM05 | Pull and the held set | `QM05-pull-and-held-set.md` | QM04 | L | done |
| QM06 | Ack, nack, renew and the lease's end | `QM06-ack-nack-renew-lease-end.md` | QM05, QM23 | L | todo |
| QM07 | Deferral behind the held version | `QM07-deferral.md` | QM06 | L | todo |
| QM08 | The untimed lapse and parking | `QM08-untimed-lapse-and-parking.md` | QM07 | M | todo |
| QM09 | The clock, timestamps and decay | `QM09-clock-timestamps-decay.md` | QM08, T41, T55 | L | todo |
| QM10 | Conformance: the Rust replays the model's traces | `QM10-rust-replay.md` | QM07 | M | todo |
| QM11 | Conformance: lapses and time | `QM11-replay-lapses-and-time.md` | QM09, QM10 | S | todo |
| QM12 | Follow-up: the Python double replays the same traces | `QM12-double-replay.md` | QM10 | M | todo |
| QM13 | Follow-up: inductive lease exclusivity | `QM13-inductive-exclusivity.md` | QM08 | M | todo |
| QM14 | A server that could not bind is reported as "did not start" | `QM14-bind-failure-report.md` | QM04 | S | done |
| QM15 | The pass runs as shards the helper cuts, with the partition guard | `QM15-pass-shards.md` | QM14 | M | done |
| QM16 | Parts, receipts and the join | `QM16-parts-receipts-join.md` | QM15 | L | done |
| QM17 | Mutants as parts, in shards | `QM17-mutant-shards.md` | QM16 | S | done (in T56; 4 shards, rechecks and gate 21 tests in QM23) |
| QM18 | CI: one job per part, and `quint` is the join | `QM18-ci-one-job-per-part.md` | QM16 | M | done |
| QM19 | Size QM05's shards from measured times, and rebase QM05 onto the sharded recipe | `QM19-shard-qm05-and-rebase.md` | QM18, QM05 | M | closed |
| QM20 | The start is two constants, and `pachinko_walk` still starts empty | `QM20-start-constants.md` | QM18 | S | closed |
| QM21 | `pachinko_joined` beside the empty start, with the seed shown reachable | `QM21-joined-instance.md` | QM18, QM20 | L | closed |
| QM22 | A mutant only two leases catch: a release that frees another lease's records | `QM22-two-lease-mutant.md` | QM21 | M | closed |
| QM23 | A mutant only two leases catch, from the empty start | `QM23-two-lease-mutant-on-walk.md` | QM18 | S | done |

## Dependencies

```text
QM01 ─> QM02 ─> QM03 ─> QM04 ─> QM05 ─> QM06 ─> QM07 ─┬─> QM08 ─┬─> QM09 ─┬─> QM11
                                                      │         └─> QM13  │
                                                      └─> QM10 ───────────┘
                                                            └─> QM12
T41 ─> T42 ─> T55 ─> QM09
T41 ─────────────> QM09

QM04 ─> QM14 ─> QM15 ─> QM16 ─┬─> QM18 ─> QM23 ─> QM06
                              └─> QM17 (done in T56; 4 shards, rechecks and gate 21 tests in QM23)
```

- **QM01 goes first** so that no later ticket sees a counterexample, a witness or a
  trace through a download nothing checked.
- **QM14 to QM18 split the recipe across CI jobs.** On 2026-12-03 the maintainer ruled
  that the recipe is split across CI jobs, the pass by property with nothing left out.
  QM05 was to wait for the split and merged before it. On 2026-12-08, with T45's heavier
  model on `quint-spec` and the one `quint` job at a 90-minute limit, the maintainer ruled
  the rest of the order:
  - QM16, then QM18. QM18 needs QM16 alone, runs the mutants as one part, and sets the
    count of pass shards from times measured on T45's model.
  - Every job of the split finishes in under 20 minutes on a typical runner, and its limit
    is 30. If one property alone takes longer, the maintainer is asked.
  - The recommended answers of QM16 and QM18 stand. Each is reviewed once, by Codex Sol, on
    its finished pull request. Each builder pushes its own branch and opens one pull
    request into `quint-spec`, and the maintainer merges it.
  - QM17 was deferred on 2026-12-08 and landed in `.scratch/tickets/T56-ci-run-what-changed.md`
    on 2026-12-12 (`pachinko_walk mutant-shards=3`, 26 legs). QM19 is closed: its sizing is
    QM18's, and the branch it was to rebase has merged.

  Note of 2026-12-12: with the 28-mutant CI leg at 991 s of recipe time (CI run
  49023755298 at `f965553`, 1028 s with setup) before QM23's mutant, the
  maintainer folded QM17 into QM23 (`pachinko_walk mutant-shards=4` and four mutant legs
  in `.github/workflows/ci.yml`); QM17 is `done` with its hand-back pointing to QM23.
- **QM06 waits for QM23.** On 2026-12-03 the maintainer ruled "QM06 after QM22", and
  on 2026-12-09 QM23 took QM22's place, so QM06's `depends_on` is `[QM05, QM23]`. QM23
  counts the model's properties, witnesses and mutants at its base, which QM06 changes,
  so QM23 lands first. QM06's own traces were counted with the joins T45 removed; the
  note at the head of QM06 says what its plan recounts, and that one of its mutants may
  need a bound above 5.
- **QM20 to QM22 add a second start.** From the empty start, six steps reach no state
  with two active leases. On 2026-12-03 the maintainer ruled a second instance,
  `pachinko_joined`, beside `pachinko_walk`, which keeps its empty start and its bound.
  They wait for the sharded recipe, which carries the second instance as further jobs.
  T45 drops joining; if it lands first, QM21 stops with nothing to do.

  Note of 2026-12-08: T45 landed first. Two active leases now take four steps from the
  empty start, inside the bound of 5.

  Ruled on 2026-12-09: QM20 to QM22 are closed, not built, and what is still of value in
  them moves to QM23. QM23 commits QM22's mutant naming `pachinko_walk`, and runs QM22's
  control for the cap within a lease by hand, both from the empty start. QM21's counts
  for QM06 to QM09 are replaced by a note at the head of each of QM06 to QM12.
- **QM02 to QM08 are a chain because reachability forces it.** An idle pocket needs an
  ack and a release. A parked pocket needs a lapse. A deferred version needs a held
  record.
- **QM09's last blocker is `T55`.** T42 explored the clock model and had it ruled in
  decision 0026; `T55` landed the ruled clock across `docs/specs/pachinko.allium`, the
  crates, and the double, and `T55` sits in QM09's `depends_on` (`[QM08, T41, T55]`)
  and in the index above.
- **QM11 reaches `T55` through QM09.** `T55` landed the ruled clock in both
  `docs/specs/pachinko.allium` and the Rust crates, so QM11 needs no separate ticket id
  beyond `[QM09, QM10]`.
- **Parallel pairs.** QM08 and QM10 may run in parallel. QM12 may run in parallel with
  any ticket that is neither its ancestor nor its descendant in the graph, and so may
  QM13. Each pair shares `quint/pachinko.qnt` or `quint/traces/` and merges one at a
  time under `.scratch/tickets/CONVENTIONS.md` §11, "Wave 2 shares files by rebasing or merging".
  The one that merges second rebases, reruns its verification, and applies shared rule
  11 to whatever the rebase changed.

## What each ticket delivers

| Id | Delivers | Controls and mutants, at least |
| --- | --- | --- |
| QM01 | The pin file, the installer into `.quint/`, the pin check in `just lock-check` (offline, reading only committed files, because CI runs it without the CLI), the `just quint` guard extended to every command that uses the evaluator, the installer in `scripts/initialize.sh` and in the network-recipe lists of `AGENTS.md`, `docs/reference/commands.md` and `docs/reference/quality-gates.md`, and a dated note in decision 0021 | A tampered binary is refused; `just quint run` succeeds with the external network denied |
| QM02 | Decision 0022. The model with three rules over a seeded start, the four ghosts, `Canary`, and `pachinko_walk`. `check-quint` in the `Justfile`, in the recipe list in `pyproject.toml` and in `docs/reference/quality-gates.md`; it checks that the installed CLI is the pinned version, and fails on zero files. `just install-quint` before every caller of the gate: the CI job that runs `check-quint`, and `.github/workflows/release.yml`. `quint/` in the `AGENTS.md` project map, the same-change rule in `AGENTS.md` and the `spec-change` skill, and the handbook pages. The two sentences of decision 0021 that the gate makes false. By hand: the canary violated, a bounded `verify` that passes, the witness of each of the three rules and one mutant | An ill-typed scratch module fails the gate; the gate fails on zero files and on a CLI that is not the pinned version; one exclusivity mutant is caught by hand |
| QM03 | `just verify-quint` and `quint/verify.txt`; the CI job `quint`, which installs the CLI, Apalache and the evaluator and joins `needs` of `check`; decision 0021 amended and 0022 extended; `just verify-quint` added to the same-change rule in `AGENTS.md` and the `spec-change` skill; witnesses for QM02's three rules and the first committed mutants | An unreachable witness, a surviving mutant, a patch that does not apply, a mutant that does not typecheck and a mutant caught by another property each fail the recipe; two exclusivity mutants are caught |
| QM04 | An empty `init`, the two joins, four publish rules, records and the superseded queue | A supersede moves the position; a stale publish is dropped silently; one of two identical stale publishes is lost |
| QM05 | The full pull: positive limits, `HoldRecord`, the held set, a release that requeues | A batch exceeds the cap; a held key is handed again; a batch skips the oldest record; a second consumer is handed a record of a leased pocket |
| QM06 | Marks, the dead-letter queue, the idle pocket and its revival | A nack after an ack is accepted; an acked record is requeued; an ack naming an ended lease lands on its successor; a pocket idles with a record left |
| QM07 | Deferral, and all six rows of the lease's end | A deferred version is lost; an arrival position is reused; a publish onto a held key changes the held version; a deferred version is handed out under the same lease |
| QM08 | `lapse(lease)` for any active lease, the three expiry rules, parking and its revival, and why an untimed lapse covers every timed behaviour | The count is not reset by an ack; parking is skipped; a lapse requeues an acked record; an expiry moves the pocket to the back |
| QM09 | `latest`, every timestamp, the TTLs, `TickMovesTimeOn`, both decay rules, `at` on `LeaseLapsed`, the stamps on earlier rules, `advance` and `tick` in `step`, five `...NotAfterLatest` invariants, four `Timekeeping` guarantees, and a second instance for zero TTLs | An expiry stamped before its grant; a lease extension that does not extend; a dead letter's expiry measured from `nacked_at` instead of its lease's end; a decay before `expires_at` |
| QM10 | `replayStep`, the fixtures under `quint/traces/`, a Rust test beside the walk that replays them and compares state and answers, `serde_json` as a dev-dependency with its decision-0007 note, the offline hash check in `check-quint`, and regeneration with a diff in `verify-quint` | A hand-edited fixture fails the test; a one-character model edit fails the hash check; zero traces fail both |
| QM11 | `replayStep`, the fixtures and the mapping extended to the `advance` and `tick` steps that can be replayed | A fixture with a wrong expiry fails |
| QM12 | A test under `double/tests/` that replays the fixtures and compares the double's snapshot and fired rules; the double README's "not a test oracle" line amended | A hand-edited trace fails; an edited `fired` set fails on the rule comparison alone |
| QM13 | An inductive invariant that implies the two exclusivity invariants, in `verify-quint`; or, by the maintainer's ruling at QM13's stop, a recorded finding of why the pinned tools cannot check one | A weakened invariant is shown not to be inductive |
| QM14 | A run whose Apalache server could not bind fails with one `did not start` line, whichever caller made the run; nothing is retried | The logs of the two bind failures on record each give the new line; on the untouched script the same smoke fails |
| QM15 | The pass as one `verify` run per shard, originally cut by the helper by position (superseded by cost-aware `cut --costs` from `quint/costs.txt` in T67 / decision 0031); `<module> pass-shards=<n>` in `quint/verify.txt`; the partition guard; each run's own count of state invariants | A dropped, a repeated and a foreign name are each refused by the guard; a property that yields two state invariants fails the count; a failed shard fails the recipe |
| QM16 | Parts, each in a process of its own: a pass shard with the whole canary, the witnesses, the mutants of an instance; a receipt per part; the join; `just verify-quint-part` and `just verify-quint-join` | A dropped property and a mutant with no receipt each fail the join; a property Apalache splits in two fails every pass part at the canary's count; a failed shard writes no receipt and fails the whole |
| QM17 | Folded into QM23 on 2026-12-12: the mutants of an instance cut into shards, each a part (originally positional; superseded by cost-aware `cut --slugs --costs` from `quint/costs.txt` in T67 / decision 0031); `<module> mutant-shards=<n>` in `quint/verify.txt`; the patch checks per shard | A patch in two receipts, a patch changed since its receipt, a patch dropped from the directory and swapped mutant parts each fail the join; a broken patch fails only its own part, except a NUL byte or a bad header, which fail every mutants part |
| QM18 | The CI matrix job `quint-part`, one part a runner, each uploading its receipt; `quint` as the join; `check` needs both; the count of pass shards, from measured times; each job under 20 minutes, its limit 30 | A CI run with a leg taken out of the matrix is red; a CI run with a failed leg is red; the matrix read from `ci.yml` and run locally gives the whole run's counts |
| QM19 | Closed on 2026-12-08, not built | none |
| QM20 | Closed on 2026-12-09, not built | none |
| QM21 | Closed on 2026-12-09, not built | none |
| QM22 | Closed on 2026-12-09, not built; QM23 carries its mutant | none |
| QM23 | `qm23-release-frees-other-leases`, a mutant naming `HeldSetStableUntilLeaseEnds` on `pachinko_walk` that only two active leases catch; folded QM17 (`mutant-shards=4`, four mutant legs in `ci.yml`, per-shard patch checks); pre-check patch hashing and pre-receipt digest re-checks; offline `unittest` suite in `scripts/tests/test_verify_quint_model.py` run by gate 21; the cap within a lease checked by hand (no patch, no follow-up ticket) | The mutant is caught by `HeldSetStableUntilLeaseEnds` at 5 steps and not at 4; the cap hunk alone holds at `max_pull_batch = 2` (unreachable after T46) and is reported by `OldestFirst` at 5 steps (not 4) with `max_pull_batch = 1`; mid-run file changes fail without writing a receipt; mutant shards and join checks hold in gate 21 tests and CI |

Until QM05 lands, a pull's limit ranges over -1 and 0 only, so a claim hands out
nothing, which is what the Allium says of a limit that is not positive. QM02's seed
joins the three consumers and queues two pockets, `a` and `b`, each with one queued
record. The record lets `ReleaseRequeuesPocket` fire. Two pockets for three consumers
lets `PullFindsNoPocket` fire: with three pockets, a consumer with no lease always finds
one queued.

## What each ticket owns

Each of the 31 rules, 38 invariants and 17 guarantees of the landed module is listed
below (QM04 historically owned 6 rules and 6 invariants before `T45` dropped joining and
added `ConsumerIdAcceptedOnFirstUse`). A ticket repeats its part of this section as an
"Owns" table under its Goal.

- **A rule** is owned by the ticket that adds it to the model with its guard, its effect
  and its witness. A later ticket may extend it, and that is not ownership.
- **An invariant** is owned by the ticket that adds it as a checked property.
- **A guarantee** is owned by the ticket that states it as a property in the form it
  keeps, and checks every case the model has at that point. Owning a guarantee does not
  mean every case has been checked: "Coverage a later ticket adds" lists the rest, and a
  guarantee is checked in full only when the last ticket in its row there has landed.

Every property, once stated, runs against the whole model in every later ticket,
because `verify-quint` runs them all.

| Ticket | Rules | Invariants | Guarantees |
| --- | --- | --- | --- |
| QM01 | 0 | 0 | 0 |
| QM02 | 3 | 6 | 0 |
| QM03 | 0 | 0 | 0 |
| QM04 | 6 | 6 | 0 |
| QM05 | 3 | 4 | 4 |
| QM06 | 9 | 1 | 1 |
| QM07 | 4 | 6 | 5 |
| QM08 | 5 | 3 | 1 |
| QM09 | 3 | 14 | 5 |
| QM10 to QM13 | 0 | 0 | 0 |
| T45 (already landed) | -2 | -2 | 1 |
| Total | 31 | 38 | 17 |

### Rules

| Ticket | Rules owned |
| --- | --- |
| QM02 | `PullClaimsFrontPocket`, `PullFindsNoPocket`, `ReleaseRequeuesPocket` |
| QM04 | `PublisherJoins`, `ConsumerJoins`, `PublishIntoNewPocket`, `PublishNewKey`, `Supersede`, `DropStalePublish` |
| QM05 | `PullWithinLease`, `HoldRecord`, `RequeueUnsettledRecord` |
| QM06 | `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseIdlesEmptyPocket`, `ConsumeAckedRecord`, `DeadLetterNackedRecord`, `ReviveIdlePocket` |
| QM07 | `DeferBehindHeldVersion`, `SupersedeUnsettledHeldVersion`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedVersionQueueDeferred` |
| QM08 | `LeaseLapses`, `LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront`, `LeaseExpiryIdlesEmptyPocket`, `ReviveParkedPocket` |
| QM09 | `TickMovesTimeOn`, `SupersededRecordDecays`, `DeadLetterDecays` |

Note: `T45` (already landed on the base) removed `PublisherJoins` and `ConsumerJoins` (historically listed under QM04), leaving 31 rules.

Extended, not owned:

- QM04 adds "the consumer has joined" to QM02's two pull guards, whose seed had every
  consumer joined.
- QM05 extends `PullClaimsFrontPocket` with its `Handed` chain and the positive limits,
  and `ReleaseRequeuesPocket` with its `Freed` chain.
- QM07 extends `Supersede` with its second case, a held record with a version already
  deferred. QM04 lands the queued case.
- QM08 calls the six lease-end rules from a lapse. QM05 to QM07 own them. It adds
  `consecutive_expiries` to the state, and so to `PublishIntoNewPocket`, the two mark
  rules that reset it, both release rules and `ReviveIdlePocket`.
- QM09 adds `latest` and the timestamps to `LeaseLapses` and the eleven action rules
  that take `at = max(now, queue.latest)` (`Supersede`, `DropStalePublish`,
  `PullWithinLease`, `PullClaimsFrontPocket`, `AckMarksRecord`, `AckRepeats`,
  `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`,
  `ReleaseIdlesEmptyPocket`) beside its owned `TickMovesTimeOn`, `SupersededRecordDecays`,
  and `DeadLetterDecays`, passes `at` on `LeaseLapsed(lease, at)` to the three expiry
  rules that consume it (`LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront`,
  `LeaseExpiryIdlesEmptyPocket`), completes `FiredMatchesGuards` and
  `UnansweredStepChangesNothing` for the clock and the tick (`advance` alone moves the
  clock with `fired` empty), and reads every effect stage by stage on a tick.

### Invariants

| Ticket | Invariants owned |
| --- | --- |
| QM02 | `OneActiveLeasePerPocket`, `OneActiveLeasePerConsumer`, `LeasedHasOneActiveLease`, `UnleasedHasNoActiveLease`, `UniquePocketPosition`, `PocketPositionsBelowNext` |
| QM04 | `UniquePublisherId`, `UniqueConsumerId`, `OnePocketPerKey`, `OneRecordPerKeyPerPocket`, `UniqueRecordPosition`, `RecordPositionsBelowNext` |
| QM05 | `OutstandingOnlyWhileLeased`, `HeldVersionNotNewer`, `HeldCopiesAgree`, `PullBatchPositive` |
| QM06 | `IdleHasNoRecords` |
| QM07 | `DeferredHasArrivalPosition`, `OnlyDeferredHasArrivalPosition`, `DeferredArrivedAfterHeld`, `ArrivalPositionUnoccupied`, `UniqueArrivalPosition`, `ArrivalPositionsBelowNext` |
| QM08 | `ExpiriesWithinLimit`, `MarkedPocketHasNoExpiries`, `ExpiryLimitPositive` |
| QM09 | `NackedHasItsTime`, `OnlyNackedHasNackTime`, `ShedBeforeExpiry`, `NackedBeforeExpiry`, `GrantedBeforeExpiry`, `EndedAfterGrant`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`, `GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest` |

Note: `T45` (already landed on the base) removed `UniquePublisherId` and `UniqueConsumerId` (historically listed under QM04), leaving 38 invariants.

### Guarantees

| Ticket | Guarantees owned | Partial in an earlier ticket |
| --- | --- | --- |
| QM05 | `ExclusivePocket`, `OldestFirst`, `OneVisitPerKeyPerLease`, `HeldSetStableUntilLeaseEnds` | `ExclusivePocket` at the lease's level in QM02 |
| QM06 | `ActionsNameTheirLease` | for `release` in QM02 |
| QM07 | `NeverRefusedForCapacity`, `EveryDropIsVisible`, `OldestSlotNewestPayload`, `HeldRecordsOldestFirst`, `NothingLostWhileHeld` | the three publish guarantees with nothing held in QM04; `EveryDropIsVisible` and `HeldRecordsOldestFirst` for acked and nacked records in QM06 |
| QM08 | `MarksStandHoweverLeaseEnds` | its release half in QM06 |
| QM09 | `ExpiryRecoversWithinTtl` (as safety fragments), `TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts` | `ExpiryRecoversWithinTtl`'s untimed fragment in QM08 |
| T45 (already landed) | `ConsumerIdAcceptedOnFirstUse` | |

`NeverRefusedForCapacity` is checked as one fragment: the publish rules read no size,
and a publish by a joined publisher is answered by exactly one rule unless its rank
equals the stored rank. That shows acceptance at the model's finite domains. It does
not show unbounded capacity, and the eviction order is excluded.

### Coverage a later ticket adds

A ticket named here adds a path that an earlier property already covers. It adds a
mutant on that path which the earlier property must catch, or it shows that the new
path runs a definition a listed mutant already breaks, and names that definition.

| Property | Owner | Later ticket, and the path it adds |
| --- | --- | --- |
| `ExclusivePocket` | QM05 | QM08: a lapse frees the pocket for another consumer |
| `OldestFirst` | QM05 | QM07: a version queued at its arrival position is pulled in position order |
| `OneVisitPerKeyPerLease` | QM05 | QM06: an acked or nacked key is not handed out again. QM07: a deferred version is not handed out under the same lease |
| `HeldSetStableUntilLeaseEnds` | QM05 | QM06: only the consumer's own ack or nack sets a mark. QM07: a publish onto a held key leaves the held version alone. QM08: a lapse is a lease's end. QM23: a release requeues only its own lease's records while another lease is active |
| `HeldVersionNotNewer`, `HeldCopiesAgree` | QM05 | QM07: with deferral, neither is trivially true any more |
| `UniqueRecordPosition`, `RecordPositionsBelowNext` | QM04 | QM07: a record takes its arrival position when its lease ends |
| `IdleHasNoRecords` | QM06 | QM07: a pocket whose acked record has a version deferred requeues and does not idle |
| `ActionsNameTheirLease` | QM06 | QM08: a lease ended by a lapse is refused as one ended by a release is |
| `EveryDropIsVisible`, `OldestSlotNewestPayload`, `HeldRecordsOldestFirst`, `NothingLostWhileHeld` | QM07 | QM08: the lease's end by lapse. QM09, for `EveryDropIsVisible`: only a decay removes a shed entry |
| `MarksStandHoweverLeaseEnds` | QM08 | QM09: a repeated ack or nack extends the lease |
| Every lease extension (`PullWithinLease`, the four mark rules, `Renew`) | QM05, QM06 | QM09: `expires_at` is exactly `now + lease_ttl` after the step. Not "later than before": two steps at one `now` write the same value, and a zero TTL is allowed |

## Claims the tickets check

Each row is a question about the pinned CLI that a ticket settles by running it. "Read"
names where the answer was read in the installed source, under
`tools/quint/node_modules/@informalsystems/quint/dist/src/`. Nothing here was run, with
half an exception. AP01 ran `verify` with port 8822 free: Quint started its own Apalache
server and stopped it, and AP01's hand-back in
`.scratch/apalache/AP01-java-and-verify.md` quotes that. The other half of row 8, that
Quint uses a server it finds already listening, was read in `apalache.js` and has never
been run; shared rule 10 forbids the run that would show it. The named ticket runs the probe
through `just quint`, quotes the output, and records the outcome. An answer that differs
from the one below is a design change: the ticket stops and brings it back to this file.

| # | Claim | Read | Checked by |
| --- | --- | --- | --- |
| 1 | A plain `verify` that passes does not start the Rust evaluator. A `verify` that names an invariant and reports a violation does, and so does an `--observation` that is reached | `verify.js`, `cliReporting.js`, `rust/invariantsReporter.js` | QM01, and QM03 for the witness path it picks |
| 2 | The executable at `<QUINT_HOME>/rust-evaluator-<version>/quint_evaluator` is used when it exists and nothing is downloaded. The CLI checks that it exists, not what it is. QM01 runs this probe before it adds the guard, which would refuse a changed binary | `rust/binaryManager.js`, `config.js` | QM01 |
| 3 | Whether the evaluator's releases publish checksums. The CLI's source cannot say; the release's asset list can | not read | QM01 |
| 4 | `run --backend typescript` evaluates in process and downloads nothing. QM01 says whether the guard reads the option or fails closed on every `run` | `cliCommands.js` | QM01 |
| 5 | An instance that sets a module's `const`s is checked by naming it with `--main`, with that instance's `init` and `step` | not read | QM02 |
| 6 | `typecheck` exits non-zero on an ill-typed module and needs no network | not read | QM02 |
| 7 | The properties a `verify` checks are the ones named on its command line; with none named it falls back to the definitions declared with the `invariant` qualifier, and the model declares none. A run can therefore pass having checked nothing, so a pass means something only after `Canary` was violated through the same instance | `cliHelpers.js`, `cliCommands.js`, `verify.js` | QM02 by hand, QM03 in the recipe |
| 8 | Quint tries an Apalache server already listening on `localhost:8822` before it starts its own, so a stamped install does not say which server answered | `apalache.js` | Not run: shared rule 10 forbids the run. QM02 by hand and QM03 in the recipe show the other half, the port free and Quint launching its own server; QM03 matches the connecting line in `apalache.js`; its recipe runs each `verify` on a free port of its own (`--server-endpoint=localhost:<P>`, QM03's claim M) and never uses 8822 |
| 9 | A single `--observation` passes when reached and fails when not. `--search-observations` only warns on one it does not reach, and several stopping observations pass when one is reached | `verify.js`, `cliCommands.js` | QM03 |
| 10 | A syntax error, a type error and a real counterexample all exit 1, and a deadlock, if Apalache reports one under the configuration Quint builds (QM03's claim F), is reported as a violation. The exit status therefore does not say that a mutant was caught | `cliCommands.js`, `apalache.js`, `cliReporting.js` | QM03 |
| 11 | The output names the violated invariant only when the reporter can evaluate the counterexample | `cliReporting.js` | QM03 |
| 12 | Every job of the split (`quint-part` legs and `quint`, with setup) finishes in under 20 minutes, inside its 30-minute timeout. Each run being fast is not enough | measured in CI (QM18) | QM03, QM18, and every ticket that adds a run |
| 13 | An `assume` over a `const` is not among the properties a `verify` selects, and one that is false can leave no start state, which passes vacuously | `parsing/ToIrListener.js`, `cliHelpers.js` | QM05 |
| 14 | `run --seed` repeats a trace for a fixed seed and CLI, but the ITF output carries wall-clock metadata, so two runs differ byte for byte | `cliHelpers.js`, `cliReporting.js`, `itf.js` | QM10 |
| 15 | ITF holds states and values, not a log of actions with arguments. `--mbt` adds the action's name and the named `nondet` picks, which depend on how the action is written. The ghost `last` is what a replay reads | `itf.js`, `runtime/impl/builder.js`, `runtime/impl/builtins.js`, `runtime/impl/nondet.js` | QM10 |
| 16 | `verify --inductive-invariant` checks the start and the step, and then that the invariant implies the ordinary invariants named with it. Which check failed is read from the progress lines, not from the exit status | `verify.js`, `cliHelpers.js` | QM13 |
| 17 | An `init` that no state satisfies leaves a `verify` with nothing to violate, so a mutant that breaks a requirement of the start, with `init` unchanged, cannot be caught by a property. The run does not pass either: Apalache ends in `error: reached a deadlock` at an empty `[State 0]` and exits 1, and `scripts/verify-quint.sh` refuses a deadlock as a catch | run, not read | T47, on 2026-12-11, at its stop 3, on scratch copies whose `init` requires `max_pull_batch >= 1`; its hand-back quotes the four runs, so QM08 and QM09 need not run it again |

## Shared rules (QM01 to QM13)

Every ticket carries this section word for word, under the same heading.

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
   nothing and leaves `fired` empty; from QM09, only `advance` moves the clock with
   `fired` empty, because a `tick` with nothing due fires `TickMovesTimeOn`. No guard
   and no effect on the state reads a ghost.
5. **The domains are a ruling.** `pachinko_walk` has the walk's domains and
   configuration: 2 payload tags, 3 consumers, 3 pockets, 3 record keys, ranks 0 to
   3, pull limits -1 to 3 (-1 and 0 until QM05), `max_pull_batch` 2 and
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
    (`.scratch/tickets/CONVENTIONS.md` §11, "Network"). `just check` reaches none. No step lets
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
    the property it names, and runs `just verify-quint` when `just quint-needed` prints
    `verify-quint=true` (canonical one-line conditional; or reuses a standing quoted run
    via `just quint-needed tree <commit>`, decision 0028).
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
    `just verify-quint` when `just quint-needed` prints `verify-quint=true` (decision 0028).
12. **Files.** Edit only the files the ticket lists, plus its own `status:` line and
    hand-back notes. A shared file is listed as `shared, own lines`. A change needed
    elsewhere is handed back, not made (`.scratch/tickets/CONVENTIONS.md` §11). Scratch goes in
    `ai_tmp/<ticket>/` and is never committed.
13. **Evidence, and the series base.** Each quoted output is headed by the commit it ran
    at and shows its exit status. A check that passes by printing nothing follows its
    positive control (`.scratch/tickets/CONVENTIONS.md` §11, "Quoted evidence names its commit"
    and "Checks fail closed"). Where §11 says `main`, read the series base the
    maintainer named: for the worktree's start, for the closing fetch and merge, and
    for the evidence quoted afterwards. Pushing and opening a pull request are
    separately authorised.

## Adversarial review

Every ticket runs `.scratch/tickets/CONVENTIONS.md` §14 at each checkpoint it marks: its phases,
its two lenses, its two rounds at most, its scope guard and its record. Every ticket
carries the deltas below word for word, under the heading "Adversarial review", followed
by its own list of checkpoints.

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
- **Brief.** It gives the ticket's path, `.scratch/tickets/CONVENTIONS.md`,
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

Checkpoints, by ticket. The plan this series came from asked for two per ticket, with a
design lens at QM02 and QM09. On 2026-11-25 the maintainer asked for reviews from Codex
(Sol) at the key moments, so QM02 and QM03 have a third, and the model tickets' diffs
have the design lens.

| Ticket | Checkpoints |
| --- | --- |
| QM01 | 1, the plan, before any tracked file changes; 2, the diff, before the final commit |
| QM02 | 1, the plan and the draft of decision 0022, with a design lens; 2, the model, with a design lens, before the gate and the pages take its names; 3, the diff |
| QM03 | 1, the plan; 2, the recipe and its controls, before the CI job joins `needs`; 3, the diff |
| QM04 to QM08 | 1, the plan; 2, the diff, with a design lens |
| QM09 | 1, the plan, with a design lens, before any earlier rule is changed; 2, the diff, with a design lens |
| QM10 | 1, the plan and the fixture format, with a design lens; 2, the diff |
| QM11 to QM13 | 1, the plan; 2, the diff |
| QM14 to QM23 | 1, the plan; 2, the diff. Each ticket's "Adversarial review" says which of the two carries a design lens |

## The T tickets that touch the model

Ruling 3 puts an obligation on tickets outside this series. A ticket's agent edits only
the files its ticket lists, so the obligation is written into each of these tickets as a
conditional step and a conditional row in Files touched: if the tree the ticket lands
on holds `quint/pachinko.qnt`, at its base or after its closing merge or rebase, and it
models what the ticket changes, the ticket updates the model in the same change, as
shared rule 11 says.

| Ticket | What it does | What it touches in the model |
| --- | --- | --- |
| T39 | Lands the operator listing and `new_pocket_first` in the Allium | `PublishIntoNewPocket`, the claim's choice of pocket, the rules that clear a new pocket's standing (a release, idling and a revival), the properties for the reworded Lease expiry comment and `ExpiryRecoversWithinTtl`, and, where the model has `PublishIntoNewPocket`, an instance with `new_pocket_first` on (QM04, QM08, QM09) |
| T40 | Rules on where the pocket order lives, then creates tickets | The pocket's position in claim, release and revive, and two position invariants. The model keeps the pocket order in one section, so that this is that section, the two position invariants and the effects that state a position. T40 carries the obligation into the tickets it creates |
| T41 | Investigates the order of work in a tick | Nothing. It blocks QM09 |
| T42 | Explores the clock model, has it ruled, then creates tickets | `T55` (the specification ticket `T42` created) landed the ruled clock across `docs/specs/pachinko.allium`, the crates, and the double. In `quint/pachinko.qnt`, `T55` updated the Allium-quoting comments in `action pull`, `effect_Supersede`, `effect_DropStalePublish`, `effect_PullWithinLease`, `effect_PullClaimsFrontPocket`, and `effect_ReleaseRequeuesPocket`, updated line 38 of `// Not yet modelled`, and added line 39 naming `(QM09)` to cover `TickMovesTimeOn`, `ensures: queue.latest = at`, `at` on `LeaseLapsed`, the five `...NotAfterLatest` invariants, the four `Timekeeping` guarantees, and `ExpiryRecoversWithinTtl`. QM09 adds the clock, `latest`, every timestamp, and those properties to the model |
| T43 | Rules on the caller contract, then creates tickets | Every consumer action, `answer`, and QM10's mapping: the lease's id and the named refusals. T43 carries the obligation into the tickets it creates |
| T44 | Researches the width of a rank | Nothing. A bound on ranks lies outside the small domains |
| T45 | Drops joining | `PublisherJoins`, `ConsumerJoins`, `UniquePublisherId` and `UniqueConsumerId` (QM04), the start of every fixture, the generator's witness list, and the joins in both replays |
| T46 | Adds `limit >= 1` to the claim | `guard_PullClaimsFrontPocket`, the rule or refusal T43 decided for the gap, and `OldestFirst`. It lands after QM05. Before QM05 the model's only claim is one at a limit that is not positive, which T46 removes, so a T46 that is ready first stops and asks, whether or not the model exists yet |
| T47 | States the start as a rule that requires the config bounds. Landed on 2026-12-12 (`5d4b9fb`) | `init`, which requires each config bound the model holds (`max_pull_batch >= 1` today; QM08 and QM09 add the other four), and the Queue's first position, 0, in every fixture's first state and in both replays. `latest` starts at `earliest_timestamp()`. Ruled on 2026-12-11: a mutant that breaks a config bound also drops that bound's conjunct from `init`, because with the conjunct kept it has no start state (claim 17) |

QM09's blockers T41 and T55 (the specification and Rust clock ticket T42 created) have
both landed; QM11 reaches T55 through QM09. The rest of the series models today's
specification, and each T ticket above that lands later changes the model with it.

On 2026-11-25 the maintainer ruled on three points the tickets above had left open, and
each ticket already says what its ruling says. T46 lands after QM05, and a T46 that is
ready first stops and asks. T39 verifies a second instance with `new_pocket_first` on,
owed only where the model has `PublishIntoNewPocket`, and stops and asks if that
instance does not fit the verify job's timeout. T45 and T47 stop and ask before they
touch a mutant patch that cannot stand as it is: in T45 one whose rule or property the
ticket removes, in T47 one that sets a config value out of its bound and so is expected
to lose its start state, which T47 shows on a scratch copy before it asks.

A T ticket that lands between two QM tickets changes the model and not the text of the
QM tickets still to run. Each of those reads its counts and its traces against the
base: its step 2 counts the variants of `Rule` in the base's model, names the T ticket
behind any difference from the count its text assumes, and has its plan recompute each
trace and the bound. T45 is the case in view: it removes two rules and the two joins
that open every trace.
