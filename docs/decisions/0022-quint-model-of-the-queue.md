---
title: "Decision 0022: A Quint model of the queue"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_quint_model]
requires: []
---

# Decision 0022: A Quint model of the queue

> **Note of 2026-12-08.** T45 dropped joining ([decision 0027](0027-no-joining.md)), and
> the model moved with the specification. Two passages below carry a dated note of their
> own, "What is true by representation" and "Where the Allium is silent". Every other
> mention here of a join, of a publisher or a consumer that has joined and of
> `AnsweredStepIsByJoinedParty`, and every count, depth and timing this record states
> outside those notes, describes the model as it was when that passage was written.
>
> **Note of 2026-12-08, the bound.** `quint/verify.txt` now holds
> `pachinko_walk max-steps=5`, the second bound lowered. With joining gone a publish and a
> pull are enabled from the first step, and at six steps the pass no longer fits CI's
> `quint` job: on one arm64 Mac it was through step 5 after 29 minutes and was stopped in
> step 6 after 90, with no violation reported. T45 asked, and the maintainer ruled 5: "Lower
> to 5 (Recommended)". Every trace the old model answered spent at least one step on a
> join, so five steps reach every state that six reached with the joins, join-only
> behaviour aside. Two active leases, which took seven steps, now take four. In simulation
> no mutant needs more than four steps and no witness more than three. The same ruling
> raises the job's timeout from 60 to 90 minutes if a five-step run projects past 60, until
> the recipe is split across CI jobs. It did: on that Mac, with other work running for part
> of it, the five-step pass took 2294 s and the whole recipe 2668 s, and CI took about 1.9
> times as long as that Mac before T45. That projects to about 85 minutes, so 90 leaves
> little room. On 2026-12-08 the maintainer ruled the split across CI jobs:
> `quint/verify.txt` now sets `pachinko_walk pass-shards=10`, CI's `quint-part` matrix
> runs each part in its own job (12 legs: 10 pass shards, the witnesses and the mutants)
> and `quint` runs the join over their receipts, each with `timeout-minutes: 30` and
> finishing under 20 minutes.
>
> **Note of 2026-12-09.** T50 added `Lease.id` and `Queue.last_lease_id`
> ([decision 0025](0025-caller-contract.md)), bringing the model to 10 rules, 39
> properties, 10 witnesses and 21 mutants; see the dated note under "What is true by
> representation".
>
> **Note of 2026-12-10.** T46 added `limit >= 1` to `guard_PullClaimsFrontPocket` and
> `guard_PullFindsNoPocket` and added `PullClaimsNothing` (`NothingClaimed`)
> ([decision 0025](0025-caller-contract.md)), bringing the model to 11 rules, 40
> properties, 11 witnesses and 23 mutants; see the dated note under "What is true by
> representation".
>
> **Note of 2026-12-10.** T48 bounded ranks to signed 64-bit integers (`-2^63` to
> `2^63 - 1`, via `minRank`, `maxRank` and `valid_rank`), gated all four modelled publish
> guards plus `awaitsDeferBehindHeldVersion` and `ShedVersionIsQueued`, stated the bound
> by its literals in `PublishAnsweredByOneRule` (through no `valid_rank`, `minRank` or
> `maxRank`, with one mutant on `valid_rank` aimed at it), and set `pachinko_walk`'s
> `ranks` to four valid values (both endpoints `-9223372036854775808` and
> `9223372036854775807`, plus `0` and `1`) and both out-of-range neighbours
> (`-9223372036854775809` and `9223372036854775808`). Adding `RecordRankInRange`,
> `HeldRankInRange`, `SupersededRankInRange` and `PublishRefusals_RankOutOfRange` with
> one mutant each brings the model to 10 rules, 43 properties, 10 witnesses and 26
> mutants (26 mutants aiming at 24 distinct properties, so 19 of the 43 have none).
> `DeadLetterRankInRange` waits for the dead-letter queue. Merged with T46's note above,
> the model has 11 rules, 44 properties, 11 witnesses and 28 mutants.
>
> **Note of 2026-12-11.** Before T46's merge, at 10 pass shards T48's cut put `HeldVersionNotNewer`,
> `OutstandingOnlyWhileLeased`, `effect_PullClaimsFrontPocket` and
> `PublishAnsweredByOneRule` in one shard. Its CI job took 1663 s (27.7 minutes: 88 s of
> setup and 1558 s of `just verify-quint-part`), so T48 stopped and reported. The ten pass
> jobs together took 17% longer than at the base. Each of the 43 properties timed alone
> on one arm64 Mac took 40 to 291 s, 4173 s in all. At 16 shards the slowest shard's
> properties sum to 427 s alone, the lowest of the counts from 11 to 20, against 625 s at 10. The
> maintainer ruled `pachinko_walk pass-shards=16`, with the `quint-part` matrix at 18
> legs (16 pass shards, the witnesses and the mutants). The cut stays by position, so a
> later change that adds a property moves the shards again.
>
> **Note of 2026-12-11, after T46's merge.** It did: with T46's `PullClaimsNothing`
> the model has 44 properties and a wider step, and at 16 shards the job for the shard
> holding `HeldCopiesAgree`, `effect_Supersede` and `ShedVersionIsQueued` took 1228 s
> (20.5 minutes: 31 s of setup and 1183 s of `just verify-quint-part`), so T48 stopped
> and reported again. Each of the 44 properties timed alone on the merged model, on one
> arm64 Mac with another worktree's Apalache running, took 56 to 298 s, 5197 s in all.
> At 22 shards the slowest shard's properties sum to 397 s alone, the lowest of the
> counts from 17 to 25, against 520 s at 16. The maintainer ruled to re-time and
> re-shard, and `pachinko_walk pass-shards=22` sets the `quint-part` matrix at 24 legs
> (22 pass shards, the witnesses and the mutants).
>
> **Note of 2026-12-11.** T47 added `StartDeployment` and scoped the five config
> invariants to a started deployment (`Queues.count > 0 implies config.<bound>`). In the
> model, `init` transcribes a successful `StartDeployment` (the zero-queue pre-state is
> implicit, so every reachable state is a started deployment), `StartDeployment`'s
> config-bound `requires` are `init` conjuncts (`max_pull_batch >= 1` for the one config
> constant modelled so far), and `PullBatchPositive` stays `max_pull_batch >= 1` over
> the constant; `quint/mutants/qm05-zero-pull-batch.patch` both sets `max_pull_batch = 0`
> and drops `max_pull_batch >= 1` from `init` to model a start rule that forgets a bound,
> with `scripts/verify-quint.sh` unchanged. `firstPosition` is gone (`emptyDeployment`
> sets `next_position: 0` directly). Counts stay as T48 left them, 11 rules, 44 properties,
> 11 witnesses and 28 mutants; see the dated notes under "Which properties it checks" and "Where the
> Allium is silent".
>
> **Note of 2026-12-12.** Under T56 (Stop 1 and Stop 2, implementing QM17), the mutants part
> is cut into shards by `<module> mutant-shards=<n>` in `quint/verify.txt`, defaulting to 1
> only for an instance that has patches (an explicit count for an instance with no patch
> fails before cutting as more shards than patches). Each shard is its own part,
> `<instance>.mutants-<k>of<M>`, cut by position (`((j - 1) mod M) + 1`) over the instance's
> sorted mutant slugs: changing the shard count keeps the full roster unchanged, while
> adding a patch extends the roster and moves later ones to other shards. Every mutants
> part reads every patch's header and runs the NUL-byte check across `mutants/`, then
> applies, compares, typechecks and runs only its own shard's patches. With 28 mutants
> taking 23 to 50 s each in CI (up to 1028 s in one leg, the slowest leg in runs
> `49025380247`, `49023755298` and `48918015677` at 896, 1028 and 766 s), the
> maintainer ruled `pachinko_walk mutant-shards=3` (10, 9 and 9 patches), bringing the
> `quint-part` matrix to 26 legs (22 pass shards, the witnesses and 3 mutant shards) and the
> join to 83 runs across 26 receipts (62 runs and 1 receipt whole).
>
> **Note of 2026-12-12.** T52 ([decision 0025](0025-caller-contract.md), Stop 1 answered
> 2026-12-12) moved `Batch.lease`, `Released.lease` and `StepRelease.lease` from list
> indices to `Lease.id` (with `leaseById` lookup in `guard_ReleaseRequeuesPocket`,
> `release`, `releaseRefusal` and `chained`, and `step` choosing among the ids in
> `state.leases` plus `state.last_lease_id + 1`, which `LeaseIdsBelowLast` keeps out
> of `state.leases`, standing for every id never granted). Under Stop 1 Q1 (option A)
> and Q1a (`NoAnswer`), `Answer` gained the four refusal variants in reach
> (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`) with their
> identifying arguments; `publish` and `release` keep one unanswered branch each and set
> `answer'` from pure defs `publishRefusal` and `releaseRefusal`, returning a refusal
> variant or `NoAnswer` (leaving `NoAnswer` for unanswered steps that are not refusals of
> this contract, notably `awaitsDeferBehindHeldVersion` before QM07 and unreachable
> restatement fallbacks). `UnansweredStepChangesNothing` accepts `NoAnswer` only on
> `StepInit` or a `StepPublish` where `awaitsDeferBehindHeldVersion` holds (which `QM07`
> removes), and one of those four refusal variants on any other unanswered step (never
> `NoAnswer` on `StepPull` or `StepRelease`, and never a success answer).
> `PublishRefusals_RankOutOfRange` is
> stated both ways, and three two-way properties (`PublishRefusals_EqualRank`,
> `LeaseActionRefusals_LeaseNotActive`, `LeaseActionRefusals_LeaseNotYours`) are appended
> at the end of the property list so the existing 44 properties keep their shard
> positions; each reads `prev`, `last`, `fired` and `answer` through no `guard_`
> definition and not through `publishRefusal` or `releaseRefusal`. Four answer-only
> mutants were added (`t52-rank-out-of-range-answers-no-answer`,
> `t52-equal-rank-answers-no-answer`, `t52-ended-foreign-lease-answers-not-yours`
> checking that `LeaseNotActive` precedes `LeaseNotYours` on an ended foreign lease, and
> `t52-foreign-active-lease-answers-no-answer`) and two existing patches were re-cut
> (`qm04-equal-rank-publish-replaces-payload`, `qm05-empty-batch-not-answered`), bringing
> the model to 11 rules, 47 properties, 11 witnesses and 32 mutants (32 mutants targeting
> 28 distinct properties, so 19 of the 47 have none). Under Stop 1 Q1b, `QM10` (Rust
> replay) and `QM12` (double replay) compare refusal names when each is built; because
> the Rust library's `Rank` is a signed 64-bit integer, `QM10` skips `RankOutOfRange`
> (held by the HTTP tests), and both replays need a trace fixture that reaches each
> refusal they compare. T52 records this here without editing the QM tickets.
>
> **Note of 2026-12-12.** QM23 added
> `quint/mutants/qm23-release-frees-other-leases.patch`, naming
> `HeldSetStableUntilLeaseEnds` on `pachinko_walk` (345 s alone on an arm64 Mac at
> `5d4b9fb`), and the maintainer ruled no patch or follow-up ticket for the cap within a
> lease, input digest rechecks before writing a receipt or printing a join verdict (R5),
> and offline helper unit tests in gate 21 (R6). On QM23's branch before T52 and T56
> merged (at 44 properties and 29 mutants, with `mutant-shards=4`), the CI job holding the
> new mutant took 998 s and 845 s with setup in two runs, the slowest of the 27 in each.
> See "The recipe" and "It is bounds, not proof."
>
> **Note of 2026-12-15.** With T52's four mutants added, T56's cut gives the three mutant
> shards 11, 11 and 10 patches, and the join counts 87 runs across 26 receipts (66 runs and
> 1 receipt whole).
>
> **Note of 2026-12-15 (QM23 merge, R10 and R11).** Merging QM23 with `quint-spec`
> (`9fd59fc`, holding T56 and T52) brings the model to 1 instance, 11 rules, 47
> properties, 11 witnesses and 33 mutants (28 distinct properties targeted, leaving 19 of
> the 47 with none). Under R10, the maintainer kept `pachinko_walk mutant-shards=4` (9, 8,
> 8 and 8 patches; locally on the merged model the shard holding
> `qm23-release-frees-other-leases` took 545 s at 3 shards, 493 s at 4 and 557 s at 5),
> giving 67 runs and 1 receipt whole and 88 runs across 27 receipts (22 pass shards, the
> witnesses and 4 mutant shards) in the `quint-part` matrix and join. Under R11 (option A),
> QM23's hash-first input digests and pre-receipt / pre-verdict rechecks (R5) and gate 21's
> offline helper tests (R6, scoped to `test_verify_quint*.py` so `test_ci_quint_exempt.py`
> runs only under gate 22, `just test-ci-changes`) were ported onto T56's runner and
> helper.
>
> **Note of 2026-12-15 (T67, [decision 0031](0031-quint-cost-cut-and-ceiling.md)).**
> Decision 0031 supersedes the positional cut below for pass shards: `cut --costs` now
> deals the properties by measured cost from `quint/property-costs.txt` (dearest first,
> each to the lightest shard, any unmeasured property counting as the dearest listed cost,
> with each shard written in source order), while `pass-shards` stays 22, mutant shards
> stay cut by position (`mutant-shards=4`), and `partition` stays independent of `cut`.
> Receipts bump to `verify-quint-receipt 2` with the `costs` SHA-256 digest beside
> `bounds` (all five fixed inputs hashed early before `quint parse` and re-checked by
> `recheck_inputs`), and `join --costs` requires the cost table. In CI, both `quint-part`
> and `quint` now enforce the 20-minute ceiling as their last step via
> `just check-quint-ceiling` against a start time written before checkout (`1170 s` limit:
> 1200 s less a 30 s buffer for GitHub's own job setup and post steps; receipts are
> uploaded with `overwrite: true` before the ceiling step runs). Gate 21
> (`just check-quint`) runs the offline helper unit tests
> (`scripts/tests/test_verify_quint*.py`), requiring both
> `test_verify_quint_ceiling.py` and `test_verify_quint_model.py` to exist and yield tests.
>
> **Note of 2026-12-15 (T60).** Under T60 ([decision 0030](0030-record-names-and-put-route.md),
> Q8 and Q9 ruled 2026-12-15), name pairs were ruled first and replaced after review T60-2
> because the third pair's key (`"long"`) appeared in no valid name, so the model could not
> tell it from a bad key (`T60-2q` `B02`). Instead, `quint/pachinko.qnt` abstracts the
> record-name grammar as a rigid state variable `validNames: Set[(str, str)]` drawn by
> `init` from `tuples(pocketKeys, recordKeys).powerset()` and filtered by
> `drawn.contains((n._1, "x"))`, and kept unchanged by every `step`. That filter enforces
> the one assumption `PocketKeyValid` needs — `(p, k)` valid implies `(p, "x")` valid
> (stated at `valid_pocket_key` in `docs/specs/pachinko.allium` and property-tested in
> `crates/libpachinko` and `double/` over long and multi-byte keys) — and reaches every
> lawful relation (all 125 over `pachinko_walk`'s `pocketKeys = Set("a", "a/b", "x")` and
> `recordKeys = Set("x", "a", "k")`, where `"a"` and `"x"` appear in both domains so swapped
> arguments show). `valid_record_name(p, k)` reads `validNames.contains((p, k))` and
> `valid_pocket_key(p)` is defined by reference as `valid_record_name(p, "x")`; all four
> modelled publish guards require `valid_record_name(pocket_key, record_key)` after
> `valid_rank(rank)`, and `Answer`, `UnansweredStepChangesNothing` and `publishRefusal` add
> `InvalidRecordName({ pocket_key, record_key })` between `RankOutOfRange` and `EqualRank`.
> `PublishAnsweredByOneRule` reads `validNames` directly (noting that the temporary
> `awaitsDeferBehindHeldVersion` exception still shares `valid_rank` until `QM07`), and
> `ShedVersionIsQueued` reads no `valid_record_name`. Four properties are appended after
> property 47 (`LeaseActionRefusals_LeaseNotYours`) in order so earlier properties keep
> their shard positions: `PublishRefusals_InvalidRecordName` (two-way, through no `guard_`,
> `valid_rank`, `valid_record_name` or `publishRefusal`), `PocketKeyValid`, `RecordNameValid`
> and `SupersededRecordNameValid`, all reading `validNames` directly so a mutant on
> `valid_record_name` or `valid_pocket_key` cannot carry them. Because every stored record
> has a valid name, no reachable state has both an invalid name and an equal stored rank, so
> the model proves `RankOutOfRange` before `InvalidRecordName` and does not claim to prove
> `InvalidRecordName` before `EqualRank`. `DeadLetterRecordNameValid` and `pocket_key` on
> `Ack`/`Nack` are recorded under "Not yet modelled" for `QM06`. Nine `t60` mutants are
> added (`t60-publish-accepts-invalid-record-name`,
> `t60-publish-new-key-accepts-invalid-record-name` and `t60-valid-record-name-swaps-keys`
> targeting `RecordNameValid`; `t60-invalid-record-name-answers-no-answer` and
> `t60-valid-record-name-judges-keys-separately` targeting
> `PublishRefusals_InvalidRecordName`; `t60-invalid-name-checked-before-rank` targeting
> `PublishRefusals_RankOutOfRange`; `t60-valid-record-name-refuses-a-valid-name` targeting
> `PublishAnsweredByOneRule`; `t60-init-drops-valid-pocket-assumption` targeting
> `PocketKeyValid`; and `t60-supersede-stores-invalid-record-name` targeting
> `SupersededRecordNameValid`) alongside eight existing patches re-cut for moved context
> (`qm04-higher-rank-on-leased-pocket-shed-as-stale`, `qm05-zero-pull-batch`,
> `t48-drop-stale-accepts-out-of-range-rank`, `t48-publish-accepts-out-of-range-rank`,
> `t48-supersede-accepts-out-of-range-rank`, `t48-valid-rank-refuses-lower-endpoint`,
> `t52-equal-rank-answers-no-answer`, `t52-rank-out-of-range-answers-no-answer`), bringing
> the model to 1 instance, 11 rules, 51 properties, 11 witnesses and 42 mutants (32 distinct
> properties targeted, leaving 19 of the 51 with none). `quint/verify.txt` (`max-steps=5`,
> `pass-shards=22`, QM23's `mutant-shards=4`) and `.github/workflows/ci.yml` stay as
> `quint-spec` has them; the four mutant shards hold 11, 11, 10 and 10 patches, and the join
> counts 97 runs across 27 receipts (76 runs and 1 receipt whole). When built, `QM10` (Rust
> replay) and `QM12` (double replay) also compare `InvalidRecordName` alongside T52's
> refusals, with a trace fixture reaching it; T60 records this here without editing the QM
> tickets.
>
> **Note of 2026-12-16 (T67, [decision 0031](0031-quint-cost-cut-and-ceiling.md) amendment).**
> Decision 0031 as amended on 2026-12-16 supersedes the positional cut below for mutant
> shards too: `quint/property-costs.txt` is renamed to `quint/costs.txt`, holding both
> `property <name> <seconds>` and `mutant <slug> <seconds>` rows under the same `costs`
> digest key (receipt format stays version 2). `cut --slugs --costs` deals each instance's
> sorted mutant slugs dearest-first into the lightest shard (`mutant-shards=4` stays 4,
> isolating `qm23-release-frees-other-leases` in its own shard), an unmeasured mutant
> counts as the dearest mutant row of that instance, and `join --costs` checks both pass
> and mutant shards against the cost cut.
>
> **Note of 2026-12-17 (T67, merge of T60).** The note of 2026-12-15 (T60) describes the
> positional cut. Under decision 0031's cost cut, appending a property no longer keeps
> earlier properties in their shards: each `cut` deals every property afresh by its row in
> `quint/costs.txt`, and T67 added rows for T60's four properties and nine mutants. With
> those rows, the 51 properties fill 22 pass shards (the dearest sums to 298 s by cost),
> and the four mutant shards hold 1, 14, 14 and 13 patches, not 11, 11, 10 and 10:
> `qm23-release-frees-other-leases` sits alone. The counts of 97 runs across 27 receipts
> (76 runs and 1 receipt whole) stand.
>
> **Note of 2026-12-18 (T81, [decision 0031](0031-quint-cost-cut-and-ceiling.md) amendment).**
> `action step` in `quint/pachinko.qnt` now lists `release` first in its `any` block (the
> same choice as far as the states reached and every verdict). In Apalache's default
> `search.invariant.mode=before`, as observed on the pinned `0.62.4` (transition order is
> not documented as guaranteed), Apalache checks each invariant after each symbolic
> transition in turn; reordering arms helps finding a fault, not proving a pass. At
> `6bde9f7`, step 5's logs showed 12 transitions: one disabled, ten checked and healthy,
> and then the branch of `release` that requeues. On 2026-12-18 the maintainer ruled
> `"F: release first in step (Recommended)"`, `"Gate 21 pin and a comment (Recommended)"`
> and `"Write ticket T88 (Recommended)"`. The mutant's patch, its named property
> (`HeldSetStableUntilLeaseEnds`) and the bound of 5 are unchanged. Locally on a scratch
> copy of `6bde9f7` with that one line moved, three runs through the recipe took 65, 76
> and 80 s (against 325 and 386 s at `6bde9f7` before), QM23's narrower control still
> survived at 5 steps (458 s), and the patched copy still held at 4 steps (46 s). The
> mutant's `quint/costs.txt` row moves from 339 to 80 s (dearest kept; the other property
> and mutant rows were not re-timed), superseding the 2026-12-17 packing above: the 42
> mutants now sum to 676 s and deal across `mutant-shards=4` into 8, 11, 12 and 11 patches
> summing to 169, 166, 176 and 165 s, with `qm23-release-frees-other-leases` no longer
> alone. Gate 21 (`scripts/tests/test_verify_quint_ceiling.py`) pins `release` as arm 0 of
> `step`'s `any`, leaving later arms free to grow. The counts of 97 runs across 27 receipts
> (76 runs and 1 receipt whole) stand. `.scratch/tickets/T88-apalache-invariant-mode-after.md`
> evaluates `search.invariant.mode=after` separately.

## Context

`docs/specs/pachinko.allium` decides what the queue does
([decision 0002](0002-specs-are-the-source-of-truth.md)). Two implementations follow
it, the Rust crates and the Python double. Nothing checked the design itself. The
proptest walk samples random traces of the Rust, and the double is a second derivation
of the specification, not a proof of it. Decision 0002 says so: "nothing mechanical
holds the code to a clause".

Quint is a specification language with a model checker, Apalache, behind its `verify`
command. [Decision 0021](0021-project-managed-quint-cli.md) pins the CLI, Apalache and
the Rust evaluator, and promised a gate with the first module. A model of the queue is
a second formal text beside the Allium. Two texts about one behaviour can disagree, so
something has to say which one decides, what the second is for, and what a green run
of it does and does not show.

## Decision

**The Allium decides.** The model is derived from `docs/specs/pachinko.allium` and from
nothing else: not from the Rust, not from the double, and not from a page. It never
leads the specification. A counterexample has one of three causes. The model
transcribes the Allium wrongly, and the model is fixed. A property transcribes the
Allium wrongly, and the property is fixed against the Allium's text. Or the Allium is
wrong or silent, and that is a question for the maintainer: it is never answered by
weakening a property, narrowing a domain, dropping a rule, or changing the model alone.
The model never settles either `open question` in the Allium.

**A specification change carries the model.** A change to `docs/specs/pachinko.allium`
that touches a rule, an invariant or a guarantee the model has updates the model in
the same change and runs `just check-quint` and `just verify-quint`, and so does a change
to the model itself. `AGENTS.md` and the `spec-change` skill state the rule.

> **Note of 2026-12-15 (`tickets/T68-quint-verify-only-for-quint-work.md`).** Updating
> `quint/pachinko.qnt` in the same change as a modelled specification change still holds,
> and gate 21 (`just check-quint`) still runs in `just check`. Local `just verify-quint`
> is now owed exactly when `just quint-needed` prints `verify-quint=true`, and a quoted
> green run stands for a later tree when `just quint-needed tree <commit>` prints
> `verify-quint=false` (with `just quint-needed tree HEAD` quoted as `verify-quint=false`
> beside the run and no Quint input edited while it ran; see
> [decision 0028](0028-ci-quint-exempt-paths.md#amendment-of-2026-12-15-local-quint-verification)
> for the full reuse rule).

**Where it lives.** `quint/pachinko.qnt` holds one module, `pachinko`, that grows a
rule at a time, with its sections in the Allium's order. The domains and the
configuration are constants. A bound is an instance module at the foot of the file,
named `pachinko_<bound>`, that imports `pachinko` with its constants set. The first is
`pachinko_walk`, which carries the domains of the proptest walk. A behaviour the Allium
allows and the model does not have yet is one line in the file's header, under "Not yet
modelled", naming the change that adds it.

**What it holds.** The state is one record. Beside it are four variables no rule reads:
`fired`, the rules the last step fired; `last`, the step taken, with its arguments;
`answer`, what the step handed back; and `prev`, the state before the step. Every step
is total: a step no rule answers changes nothing and leaves `fired` empty.

**Which properties it checks.**

- Every invariant and every guarantee of the Allium the model has reached, as a
  property under its Allium name, transcribed whole.
- A part of a guarantee that is checked before the guarantee's owner lands, as a
  property of its own, named `<Guarantee>_<part>` or for what it says. The first
  under such a name is `ActionsNameTheirLease_release`.
- For each rule, three definitions under the rule's Allium name. `guard_<Rule>` is the
  rule's `requires`. `effect_<Rule>` says that when `fired` holds the rule, what its
  `ensures` say holds between `prev` and the state, and that nothing else changed. It
  is written from the Allium a second time, apart from the action. `witness_<Rule>`
  says the rule fired.
- `FiredMatchesGuards`: `fired` holds exactly the rules whose guard held for the step
  `last` names. A rule that answers a trigger another rule sends is not named by
  `last`: `HoldRecord` answers each `Handed` of a pull, and `RequeueUnsettledRecord`
  each `Freed` of a release. Such a rule is in `fired` exactly when the rule that sends
  its trigger is, and its guard held in `prev` for one of the records the trigger
  names.
- `UnansweredStepChangesNothing`: when `fired` is empty the state equals `prev` and
  `answer` is never a success answer: either one of the five named refusals in reach
  (`RankOutOfRange`, `InvalidRecordName`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`),
  or `NoAnswer` only on `StepInit` or a `StepPublish` waiting for `DeferBehindHeldVersion`
  (which `QM07` removes; `StepPull` and `StepRelease` never hand back `NoAnswer`).
- A ruling where the Allium is silent, as a property under a name of its own. The one
  such is `AnsweredStepIsByJoinedParty`, below.
- A bound the Allium puts on the configuration, as a property over the constants under
  its Allium name, named on the command line like every other. The first is
  `PullBatchPositive`, `max_pull_batch >= 1`. Its control is a mutant that sets the
  constant to 0 in `pachinko_walk`: the property fails in the first state. Quint's
  `assume` is not used for it. Run on the pinned CLI, a false `assume` changed nothing:
  a property that was false on purpose was still reported and a true one still passed,
  so a `verify` neither selects an `assume` nor is stopped by one, and naming one as an
  invariant is an internal error of the CLI.

  Note of 2026-12-11 (T47): `StartDeployment` now states the five config bounds as
  `requires`, and the five config invariants stay scoped to a started deployment
  (`Queues.count > 0 implies config.<bound>`). In the model, `init` transcribes a
  successful `StartDeployment` (the zero-queue pre-state is implicit, so every reachable
  state is a started deployment), each modelled config-bound `requires` is an `init`
  conjunct (`max_pull_batch >= 1` so far), and `PullBatchPositive` stays
  `max_pull_batch >= 1` over the constant. When `init` requires `max_pull_batch >= 1`,
  setting `max_pull_batch = 0` alone leaves no start state, which Apalache reports as a
  deadlock at an empty `[State 0]` (`error: reached a deadlock`) that
  `scripts/verify-quint.sh` (`is_cex`) refuses. On 2026-12-11 the maintainer ruled that
  `init` keeps the conjunct and `quint/mutants/qm05-zero-pull-batch.patch` both sets
  `max_pull_batch = 0` in `pachinko_walk` and drops `max_pull_batch >= 1` from `init`,
  modelling a start rule that forgets a bound so `PullBatchPositive` catches the invalid
  start in state 0 with `scripts/verify-quint.sh` unchanged.
- `Canary`, which is false on purpose after any step.

No definition uses Quint's `invariant` qualifier, so a `verify` checks only the
properties named on its command line, and a run that names none checks for deadlocks
alone. A pass on an instance therefore means something only after `Canary` was
violated through that same instance.

**What "verified" means.** Three things together, each at a stated bound. Through
every instance the file holds, none left out and each at the domains it sets, the
pass: one or more bounded `quint verify` runs, each of which passes, with every
property but `Canary` named on the command line of exactly one, after a run through
that same instance that names every property and `Canary` and in which `Canary` alone
is violated. A witness reached for every rule.
And seeded mutants that the checker catches: each mutant typechecks and is caught by
the one property it names, a property the unchanged model's pass shows to hold
through the same instance at the same bound. An error or a deadlock is not a catch,
and neither is a violation of another property; a pass through one instance says
nothing of another. Of the model, gate 21, `just check-quint`, proves only that every
module under `quint/` typechecks with the installed CLI, which it holds to the pin by
the version the package records; it also runs the offline helper unit tests under
`scripts/tests/` (`test_verify_quint_ceiling.py` and `test_verify_quint_model.py`,
[decision 0031](0031-quint-cost-cut-and-ceiling.md)). The rest is `just verify-quint` (or
its split into `just verify-quint-part` and `just verify-quint-join`), below, which CI runs in
`quint-part` and `quint` and no `just check` gate does, so a green `just check` alone
still says nothing about what the model verifies.

**The recipe.** `just verify-quint` runs `scripts/verify-quint.sh` on `quint/`, and
the script's header states its rules in full. It reads the parsed model through
`scripts/verify-quint-model.py`, which classifies every definition by the naming above
and fails on any that breaks it, and lists the instances, the rules, the witnesses and
the properties in source order. `quint/verify.txt` gives each instance its bound, one
line each, `<module> max-steps=<n>`; an instance without a line, or a line without an
instance, fails, and so does a `verify.txt` that is a symbolic link. Two further kinds of
line, `<module> pass-shards=<n>` and `<module> mutant-shards=<n>`, are optional and are
below, under the pass and the parts. Today the
bound is `pachinko_walk max-steps=5` (the note on the bound, above). QM03 set 8, the
largest measured bound that fitted the job's time while the model started from a seed
and had three rules: on one arm64 Mac the pass took 22 s at six steps, 111 s at eight
and 530 s at ten, which alone broke the five minutes QM03 set for the recipe's step
in CI (a landing criterion and not a timeout the job enforced, retired on 2026-12-08 in
favour of the per-job ceiling below); twelve was not run. A
later change may raise a bound and never lowers one, and one that cannot fit the job
stops and asks. QM04 asked. From an empty start, with the joins and four publish
rules, the same machine's pass takes about 80 s at six steps, and the whole recipe
about 290 s against 128 s before; the slowest six-step run took 100 s and 328 s.
The deeper figures are of a draft of this model
with 27 properties, measured before the ruling: its pass took 541 s at seven steps,
and at eight it was stopped in its seventh step. The transitions were not the cost:
on that draft one cheap property alone ran eight steps in 42 s, and the time went to
evaluating the properties, which in the seven-step pass took about five times as long
at the fifth step as at the fourth, five times again at the sixth and eight times
again at the seventh. On 2026-12-01 the maintainer
ruled 6 for `pachinko_walk`, the one bound lowered. Six is the deepest trace the
recipe needs, that of each of QM03's two mutants, so the bound has no step to spare:
on patched copies neither mutant was caught at five steps. Two of QM05's mutants need
six as well. Nor does six reach two leases active at once: from the empty start that
takes seven steps (a publisher and two consumers join, two pockets are opened and each
consumer claims one), so within the bound `OneActiveLeasePerPocket` and
`OneActiveLeasePerConsumer` fail only on QM03's two mutants; run by hand, two active
leases were not reached at six steps and were reached at seven, where both properties
held. QM05 asked about time again. With the pull's batch and the held set the
model has forty properties and nineteen mutants, and on the same machine one run of the
whole recipe took 1180 s, 702 s of it the pass at six steps. That run alone is twenty
seconds short of the job's twenty minutes, and CI's two runs of QM04's recipe each took
longer than that machine's, so the job is expected to overrun: an estimate, since this
recipe has not run in CI. Four rewrites of the model and of its properties were each
timed once on the slowest of four quarters of the properties: 335 s to 405 s against
355 s unchanged, and none was adopted. What part of the cost is the size of one step
and what part the states reached was not measured apart. On 2026-12-03 the
maintainer ruled that the recipe is split across CI jobs by a change of its own, the
pass by property with nothing left out, and that QM05 does not merge before it. No
bound was lowered and no domain shrunk. Review holds the rule on
lowering, not the recipe: a bound lowered further shows in the diff of
`quint/verify.txt` and in the run's own lines, which print the bound. For each instance, at its bound, the recipe
makes the canary run, the pass, in one run per shard, and one run per witness, then
runs each instance's mutants shard by shard, each `verify` on a loopback port of its own
([decision 0021](0021-project-managed-quint-cli.md) says how), and prints every run
with its seconds and a last line with the counts.

- The pass is cut into shards, one `verify` run each, as many as the instance's
  `pass-shards` line says, or one without a line. Under
  [decision 0031](0031-quint-cost-cut-and-ceiling.md) (superseding the earlier positional
  cut), the helper deals the property list into shards by measured cost from
  `quint/costs.txt` (dearest first, each to the lightest shard, any unmeasured property
  counting as the dearest listed property row, with each shard written in source order),
  so nobody lists a shard by hand, and its partition guard then refuses the shards unless
  every property is in exactly one. Each run names its shard's properties and must check that
  many state invariants. After the last shard the guard reads the names the runs were
  given, so a green run shows that every property was named in exactly one of the
  instance's pass runs, and that each of them held. The count changes the time and never
  what is checked: a bounded run that finds no violation of a property says the same of
  it whatever else the run was asked. The canary run is never cut. It names every
  property and `Canary`, once per instance, before the first shard. The count stayed 1
  while one CI job ran the whole recipe, as the maintainer ruled on 2026-12-07 (on one
  arm64 Mac four shards one after another took 957 s by hand, against 737 s for the pass
  whole in the recipe, and the slowest of ten green `quint` jobs read that day took 3418 s
  of the 60 minutes the job then had). On 2026-12-08 the maintainer split verification
  across CI jobs and set `pachinko_walk pass-shards=10` from times measured on T45's model
  at five steps, with `timeout-minutes: 30` on every `quint-part` leg and on `quint` and a
  ceiling of under 20 minutes per job: a change that brings any job to 20 minutes or more
  stops and reports rather than lowering a bound, dropping a run or raising the limit. On
  2026-12-15 ([decision 0031](0031-quint-cost-cut-and-ceiling.md)), CI began enforcing
  that ceiling at 1170 s as the last step of both `quint-part` and `quint`.
- A witness's body must be exactly `fired.contains(<Rule>)`, compared on the parsed
  expression, so a witness cannot be reached for any other reason than its rule firing.
- The mutants are the directory: every `*.patch` in `quint/mutants/` runs, and none
  lists them, so a deleted patch leaves one fewer, and zero fails. Any entry that is
  not a regular `*.patch` file fails, a subdirectory or a file under another name
  included, so no patch is skipped in silence. Each instance's sorted patch slugs are
  cut into as many mutant shards as its `mutant-shards` line says (1 without a line
  where at least one patch names the instance; an explicit line for an instance no patch
  names fails as more shards than patches) by `cut --slugs --costs` from
  `quint/costs.txt` ([decision 0031](0031-quint-cost-cut-and-ceiling.md), amended
  2026-12-16: dearest first, each to the lightest shard, any unmeasured mutant counting as
  the dearest mutant row of that instance, or 1 if that instance has no measured `mutant`
  row, with each shard written in sorted slug order)
  and the `partition` guard, so nobody lists a shard's members by hand and moving the
  count changes time and never what is checked. A
  patch is cut with `diff -u` against `quint/pachinko.qnt`, with `a/quint/pachinko.qnt`
  and `b/quint/pachinko.qnt` as its two labels, under a three-line header naming what
  it breaks, one instance and one property, never `Canary`, none of the three ASCII
  white space alone. It may edit
  module `pachinko` and the values an instance gives its constants, and nothing else,
  and it must leave the definition of the property it names as the model has it; the
  check does not follow the definitions that property calls, so review asks whether a
  mutant is caught for the Allium's reason. It must apply with exact context, change
  the copy and typecheck. It is caught only when its run exits
  1 with a counterexample, not a deadlock, naming that property alone. A mutant
  another property would catch survives, since its run names one.
- Apalache's `State 0: Checking <k> state invariants` must carry as many as the
  command line named. `<k>` counts verification conditions, and Apalache splits a
  property whose body is a top-level conjunction into one per conjunct; none does
  today, and the first change that adds one replaces this check.
- **Parts, receipts and the join.** Every run the recipe makes belongs to a part of an
  instance: `<instance>.pass-<k>of<N>` (one pass shard, with the whole canary run before
  the first pass run of that instance in the process), `<instance>.witnesses` (every
  witness of the instance, with no canary), or `<instance>.mutants-<k>of<M>` (one mutant
  shard, cut by measured cost from `quint/costs.txt` over the sorted slugs whose header
  names the instance, as many
  shards as its `mutant-shards` line says or 1 without a line for an instance that has
  patches, with no canary and no pass; an instance no patch names has no mutants part, and
  an explicit `mutant-shards` line for it fails before cutting as more shards than patches).
  Every mutants part reads every patch's header and runs the NUL-byte check across
  `mutants/`, then applies, compares, typechecks and runs only its own shard's patches; a
  pass part and a witnesses part read no patch.
  `just verify-quint-part <part> <receipts> [dir]` runs one
  part in a process of its own and writes `<receipts>/<part>.receipt` atomically only
  when every run of that part passes, never overwriting an existing receipt; a failed or
  stopped process leaves none, and a green part ends `a receipt, not a verdict`. Each
  receipt (format version 2 under [decision 0031](0031-quint-cost-cut-and-ceiling.md))
  records the SHA-256 digests of `pachinko.qnt`, `verify.txt`, `costs.txt`,
  `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, each part its process
  ran with its `canary`, `pass`, `witness` and `mutant` lines (each `mutant` carrying its
  patch's SHA-256), and its elapsed seconds. The five fixed files are hashed before
  `quint parse` and before `verify.txt` or `costs.txt` is read, and every patch
  is hashed before `read_mutant_headers` reads it (pass and witnesses parts still read no
  patch). Right before every `write-receipt` (part and whole) and before the join prints
  its verdict, the runner re-computes the five fixed digests and — in the whole run, in a
  mutants part and in the join — the digests of the patches that process used and (last)
  the listing of `mutants/`, failing naming the file or directory and writing no receipt
  or verdict if any changed between its first hash and that recheck; an edit made after
  the last recheck is not seen, as the header of `scripts/verify-quint.sh` records
  ([decision 0031](0031-quint-cost-cut-and-ceiling.md)). An edit made and undone during a
  run stays accepted, by ruling. `just verify-quint-join <receipts> [dir]` runs the static
  checks of the model, the bounds, the costs table and each patch's header and NUL
  check itself — using
  the Quint CLI alone, with neither Apalache nor the evaluator — derives every expected
  part and run from them and never from a receipt, and prints the closing lines and the
  `verified in` line only if the receipts prove in fixed order: no unknown line kind;
  matching model, bounds, costs, runner, helper and instance-bound records; every expected
  part present once with no foreign part; the pass lines of each instance partitioning
  every property; every receipt holding a pass line for an instance holding its whole
  canary with `p + 1` invariants checked; every witness of every instance once and every
  patch in `mutants/` once with matching instance, property and SHA-256; every result
  standing under its own part (pass names in shard order, a receipt's canary for an
  instance under its first pass part before its pass line, and each mutants part holding
  its own shard's slugs); and the total run count matching.
  `just verify-quint` runs every part in one process in sequence (the mutants shard by
  shard after checking every patch before the first run), writes `whole.receipt`
  in its temporary directory, and ends in the same join over that one receipt, so the
  local command and a join over separate part receipts share one check.

A green run — whether from `just verify-quint` or from `just verify-quint-join` over the
receipts of separate parts — shows the same thing as before, now through the join: that
no trace of up to the stated steps from `init`, at each instance's domains, violates a
named property; that `Canary` was violated through each instance in every process that
ran a pass for it; that each rule's witness is reached; and that each mutant is caught by
the property it names, which the unchanged model's pass shows to hold at the same bound.
In CI, `quint-part` runs one part per runner (each pass shard with its own whole canary
before it, the witnesses, and each mutant shard) and uploads its receipt; `quint` downloads the
receipts and runs `just verify-quint-join` with the Quint CLI alone, so a green `quint`
job shows the same thing across several runners from one tree, joined by the receipts:
`quint` fails closed on a missing, repeated, foreign or stale receipt (including any part
left out of the matrix), while a failed or cancelled `quint-part` leg (or a failed,
cancelled or skipped `changes` job) skips `quint` and fails `check`. Note of 2026-12-12
(T56): on a pull request where `changes` succeeds with `quint=false` (every changed path
is on `scripts/quint-exempt-paths.txt`), both `quint-part` and `quint` are skipped cleanly
([decision 0028](0028-ci-quint-exempt-paths.md)); a green `check` on such a pull request
says nothing about the model or its base.
It does not show safety beyond the bound or at other domains; liveness; that a property
no mutant aims at would notice a wrong model, which today is twenty-one of the fifty-one;
or anything about the Rust or the double. Nor does a green `quint` job show that a receipt
could not have been written by hand — a receipt is the recipe's own statement, like its
green line, and its digests keep out a stale receipt from another tree, bound, patch or
version of the two scripts rather than a forger — or that a merge result on `main` is the
exact tree the jobs ran on, since branch protection does not require a branch to be up to
date before merge. Nor does it show that the model never deadlocks. Apalache 0.62.4
reported a deadlock in a pass where every path was stuck, and printed `[ok]` on a copy
where a stuck state is reachable while other paths go on; and, by the CLI's source, a
witness run would report its witness reached on a deadlock's trace that holds it. Freedom from deadlock
rests on reading `step`, which is total by construction: a step no rule answers
changes nothing. Nor does it show that `step` writes `last` and `prev` truly. Every
property that reads one of those two ghosts trusts it; `step` writes them on five lines,
apart from every action, and they are held to their meaning by reading, as freedom from
deadlock is.

**What is excluded.**

- Liveness. `ExpiryRecoversWithinTtl` is checked only as safety fragments: the checker
  is run on bounded traces, and a bounded trace cannot show that something eventually
  happens.
- The eviction order under `NeverRefusedForCapacity`. The Allium has no rule for it and
  bounds no memory, so there is nothing to transcribe.
- Both `open question` blocks of the Allium. Each marks a product decision, and a model
  that took a side would lead the specification.

**What is true by representation.** An invariant may hold because the state cannot say
otherwise only where the Allium's own notion of identity makes it so. Four of the
invariants checked are such. The Allium finds a publisher, a consumer, a pocket and a
record by its key and by nothing else: `Publisher{id: publisher_id}`,
`Consumer{id: consumer_id}`, `Pocket{key: pocket_key}` and
`Record{pocket: pocket, key: record_key}`. Each of the four is still written as a
property under its Allium name. In the Allium each is kept by a `not exists` guard; in
the model none can fail, so none checks that guard: a rule that created a second entry
would overwrite the first, or, in a set, change nothing. What notices such a rule is
its effect, which reads a `created` as absent in `prev` and present in the state.

- `UniquePublisherId`: the joined publishers are a set of ids, because the Allium
  finds a publisher only by its id.
- `UniqueConsumerId`: the joined consumers are a set of ids, for the same reason. This
  record first called it an exception, since `id` is a field of `Consumer` and the
  invariant speaks of two consumers that share one. The maintainer ruled on
  2026-12-01, with the rules that join them, that being found only by id is the
  Allium's notion of identity for a publisher and a consumer alike.
- `OnePocketPerKey`: the pockets are a map from a pocket key, because the Allium's
  vocabulary says a pocket is "named by a pocket key".
- `OneRecordPerKeyPerPocket`: the records are a map from a pocket key and a record key,
  because a record is "the one slot a record key has in a pocket".

Note of 2026-12-08: `UniquePublisherId` and `UniqueConsumerId` went with joining in T45
([decision 0027](0027-no-joining.md)). The Allium no longer has either invariant, and the
model keeps no set of publishers or of consumers. Two of the four remain, `OnePocketPerKey`
and `OneRecordPerKeyPerPocket`.

The other invariants are not. Leases are a list of entities, ended ones included, so
two active leases can name one pocket or one consumer. A position is a field, of a
pocket and of a record, that two can share, and the counter is a number a position can
reach: `UniqueRecordPosition` and `RecordPositionsBelowNext` each have a mutant.

Before T50 a lease had no such key in the Allium, so its identity was the model's own: its
index in the list, in the order of granting; see the note below.

Note of 2026-12-09: T50 added `Lease.id` and `Queue.last_lease_id` to the Allium
([decision 0025](0025-caller-contract.md)), and the model carries both. Neither
`UniqueLeaseId`, `LeaseIdsBelowLast` nor `LeaseIdsNeverReused` is true by representation,
and each has a mutant. A `Batch` and a release still name a lease by its index in
`leases` until T52 moves lease actions to `id`. Counted from the parsed model, it now
has 10 rules, 39 properties, 10 witnesses and 21 mutants. Its 21 mutants aim at 19
distinct properties, so 20 of the 39 have none; the count of twenty-three of the forty
under "Consequences" dated from QM05.

Note of 2026-12-10: T46 added `limit >= 1` to `guard_PullClaimsFrontPocket` and
`guard_PullFindsNoPocket` and added `PullClaimsNothing` (`NothingClaimed`)
([decision 0025](0025-caller-contract.md)). Counted from the parsed model, it now has
11 rules, 40 properties, 11 witnesses and 23 mutants, with `t46-pull-below-one-claims-pocket`
aimed at `OldestFirst` and `t46-pull-claims-nothing-answers-no-pocket` aimed at
`effect_PullClaimsNothing` (20 distinct properties targeted by the 23 mutants). With a
fourth pull rule, the pull rules under "Consequences" are four: `LeaseHolderPullsWithinLease`
says that a pull by a consumer with an active lease in `prev` fires none of the other
three, where that section says "neither other pull rule".

Note of 2026-12-12: T52 ([decision 0025](0025-caller-contract.md)) moved `Batch`,
`Released` and `release` from list indices to `Lease.id`, added the four in-reach refusal
variants (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`) to `Answer`,
stated `PublishRefusals_RankOutOfRange` both ways and appended `PublishRefusals_EqualRank`,
`LeaseActionRefusals_LeaseNotActive` and `LeaseActionRefusals_LeaseNotYours` at the end of
the property list with four answer-only mutants. Counted from the parsed model, it now has
11 rules, 47 properties, 11 witnesses and 32 mutants (28 distinct properties targeted by
the 32 mutants, leaving 19 of the 47 with none).

Note of 2026-12-15: QM23 added `qm23-release-frees-other-leases`, targeting
`HeldSetStableUntilLeaseEnds`. Counted from the parsed model, it now has 11 rules, 47
properties, 11 witnesses and 33 mutants (still 28 distinct properties targeted, leaving
19 of the 47 with none).

Note of 2026-12-15: T60 ([decision 0030](0030-record-names-and-put-route.md)) modelled
any lawful record-name validity rule via a rigid `validNames` variable over
`pocketKeys = Set("a", "a/b", "x")` and `recordKeys = Set("x", "a", "k")`, added
`InvalidRecordName` to `Answer`, `UnansweredStepChangesNothing` and `publishRefusal`,
appended `PublishRefusals_InvalidRecordName`, `PocketKeyValid`, `RecordNameValid` and
`SupersededRecordNameValid` after property 47 (all reading `validNames` directly), and
added nine `t60` mutants beside eight re-cut patches. Counted from the parsed model, it
now has 11 rules, 51 properties, 11 witnesses and 42 mutants (32 distinct properties
targeted by the 42 mutants, leaving 19 of the 51 with none).

**The four guarantees of a pull.** `ExclusivePocket`, `OldestFirst`,
`OneVisitPerKeyPerLease` and `HeldSetStableUntilLeaseEnds` are each one property under
the Allium's name, read from the ghosts and from no history. `OldestFirst` and the
batch clause of the two pull effects read one definition, `isOldestBatch`, written from
the Allium's black box and from the guarantee. It reads no definition the pull's action
reads, so a mutant of the action's `oldest` does not move the property with it. The
four invariants that stood for `ExclusivePocket` at the lease's level stay as
invariants.

`OneVisitPerKeyPerLease` is a property of one step: no record of a batch was held
before the step. The guarantee is about a whole lease, and it follows from the
properties together and not from that one. A key handed out under a lease is held:
`effect_HoldRecord` says so, and a batch with a record switches that effect on through
the pull effects, not through the guard. It stays held while the lease is active, by
`HeldSetStableUntilLeaseEnds`. A held record is held under its pocket's one active
lease. No batch holds a key twice: `isOldestBatch` asks positions to rise strictly
along the batch. A batch is answered only by `PullWithinLease` or
`PullClaimsFrontPocket`. Beside an empty `fired` it fails
`UnansweredStepChangesNothing`. Beside any other rule that answers a step it fails that
rule's effect, which asks for no answer, for `Published`, for `Released`, for
`NoPocketAvailable`, or for `NothingClaimed`. Beside `HoldRecord`
or `RequeueUnsettledRecord` without the rule that sends its trigger it fails
`FiredMatchesGuards`. A batch under a lease names a lease that was active, or that the
step created,
on that lease's pocket. And a lease's pocket never changes and an ended lease is never
active again: every effect says what the step did to the list of leases, which is
nothing, one new active lease, or one lease released. The alternative was a fifth
variable holding every lease and key handed out so far, and it was not taken.

`HeldSetStableUntilLeaseEnds` has two parts: what a lease held it still holds, at the
same held rank and payload, and what it newly holds a pull by its consumer handed out.
Of the step that hands a version out it says who handed it out. That the held copy is
the rank and payload the batch carries is said by `effect_HoldRecord` with
`isOldestBatch`, and that the step sheds none of it by the pull effects' frame.

**What stands for a guarantee before its owner lands.** Four guarantees are checked in
part, each by properties of its own:

- `ActionsNameTheirLease`, for a release, by `ActionsNameTheirLease_release`: when the
  step is a release and a rule fired, the lease it names was issued, active and that
  consumer's in `prev`. It reads `prev` and no `guard_` definition, and
  `UnansweredStepChangesNothing` says a release no rule answers changes nothing. One
  run by hand shows the case is reached: a release naming an ended lease while the
  same consumer holds the same pocket under a later lease was taken and refused. No
  gate repeats that run, and a release naming a lease never issued has no run of its
  own. That run was of the seeded model. From the empty start the case needs seven
  steps, one more than the bound, and one run by hand at seven steps reached it.
- `NeverRefusedForCapacity`, before deferral, by `PublishAnsweredByOneRule`: in
  every state, a publish by a publisher that has joined is answered by exactly one of
  the four publish rules the model has, unless the pocket has a record of that key at
  that rank, and then by none. It carries one named exception. A publish above the
  rank of a held record with nothing deferred is answered in the Allium by
  `DeferBehindHeldVersion`, which the model does not have before QM07. Until then the
  step is taken, no rule answers it and nothing changes, so the model drops that
  version where the Allium defers it; the header says so under "Not yet modelled", and
  QM07 deletes the exception with that line. A publish at or below a held record's
  rank is modelled now. That the publish rules read no size is shown by reading
  their four guards, not by a property. No mutant aims at it, and that `step` offers
  every publish in every state rests on reading `step`.
- `OldestSlotNewestPayload`, for a queued record, by `QueuedRecordKeepsPosition`: a
  record queued before a step and after it has the same position in both.
- `EveryDropIsVisible`, for a queued record, by `ShedVersionIsQueued`: a queued record
  whose rank or payload changes has its old version appended to the superseded queue
  with reason `superseded`, as it has when a publish by a publisher that has joined is
  above its rank, and such a publish below its rank is appended with reason `stale`.

**Where the Allium is silent.** The model needs two things the Allium does not say.
The maintainer ruled on each on 2026-12-01, and each stays open in the specification.

- A step by a party that has not joined. The Allium's triggers take a `Publisher` and
  a `Consumer`, only a join creates one, and no rule says what a publish or a pull
  naming an id that never joined does. In the model the step is taken, no rule answers
  it, and nothing changes. One definition per party says whether an id has joined, and
  it is the first conjunct of the four publish guards and of the three pull guards, as
  the trigger's entity argument. `AnsweredStepIsByJoinedParty` says the same from
  `prev`, through no guard: a publish, a pull or a release that a rule answers is by a
  party that had joined. The release's guard needs no conjunct: it names a lease of
  the consumer's own, and only a consumer that has joined is issued one. T45 drops
  joining, and removes the conjunct and the property with it.

  Note of 2026-12-08: done ([decision 0027](0027-no-joining.md)). The conjunct,
  `AnsweredStepIsByJoinedParty` and the two join rules are gone, so no property of the
  model now stands for a ruling where the Allium is silent. A publish's payload takes a
  tag of its own from a constant, `payloadTags`, where it took the publisher's id.
  `ConsumerIdAcceptedOnFirstUse`, the `Consuming` surface's new guarantee, is a property
  under its Allium name: a pull is answered by exactly one of the three pull rules,
  whoever sends it. So the sentence under Consequences that no check says a pull by a
  consumer with no lease must be answered no longer holds for a pull. Counted from the
  parsed model, it now has 10 rules, 36 properties, 10 witnesses and 18 mutants. The
  timings and depths in this record were not measured again for this note.
- The counter's first value. The Allium declares the Queue in a `given` block and
  gives `next_position` no first value. The model reads it from a constant,
  `firstPosition`, which `pachinko_walk` sets to 0, and no property reads an absolute
  position. T47 settles it in the Allium.

  Note of 2026-12-11: done (T47). `StartDeployment` gives `Queue.next_position` the
  first value `0` and drops `given`, so `const firstPosition: int` and
  `firstPosition = 0` are gone and `emptyDeployment` sets `next_position: 0` directly.
  Neither silence remains in the model.

## Consequences

The design is checked for the first time, at small bounds, and every rule the model has
is known to be reachable there.

It costs a second text. A specification change that touches modelled behaviour is now
three edits: the Allium, the model, and the tests and code. Within the model a rule's
`ensures` are transcribed twice, in its action and in its effect, so that an action
cannot agree with itself; the two can still be wrong the same way if one is written by
reading the other. Its `requires` are transcribed once, in `guard_<Rule>`, which the
action and `FiredMatchesGuards` both read. That property holds the labels to the
guards. It does not hold a guard to the Allium. Three things do, each in part: a
reading; a witness, where the guard is too strong to fire at all; and a property that
states the same condition from `prev`, which catches a guard that is too weak and
never one that is too strong. A release has one. A publish and a pull have one for
their joined conjunct. A pull has two more: `effect_PullFindsNoPocket` says from `prev`
that no pocket was queued, and `LeaseHolderPullsWithinLease` says that a pull by a
consumer with an active lease in `prev` fires neither other pull rule. Of a publish's other conditions, an effect states from `prev`
that the pocket or the record its rule creates was absent, that the record `Supersede`
replaces was there, and that the pocket `PublishNewKey` writes into was there; the
rest have none.

None of the three catches a guard that refuses a step the Allium answers while its
rule still fires for other arguments. On a copy of the model, a claim whose guard also
asked for a limit of 0 passed every property and left every witness reached. A publish
by a publisher that has joined has two checks more. `PublishAnsweredByOneRule` counts,
in every state, the publish rules whose guard holds: one, or none at the stored rank.
A publish guard that is too strong fails it unless another publish guard answers in
its place. `ShedVersionIsQueued` says what a publish above or below a queued record's
rank appends, so it fails where `Supersede` and `DropStalePublish` trade such a
publish. No check says that a join, a release or a pull by a consumer with no lease
must be answered, so there a guard that is too strong is held to the Allium by reading
alone. A pull by a consumer that holds a lease is the exception:
`LeaseHolderPullsWithinLease` also says that `PullWithinLease` answers it. Two runs by
hand show what that clause adds. A `guard_PullWithinLease` that also asked for a limit
of at least 1 passed all forty properties for five steps on the draft whose
`LeaseHolderPullsWithinLease` did not yet say so. On the draft that says so, the same
guard failed that property, named alone, within five steps.

A rule that answers a trigger has its guard read by the action's chain and by
`FiredMatchesGuards` alike, so the labels cannot hold it to the Allium. Two effects do,
each from `prev` and the ghosts: a batch with a record asks for `HoldRecord` in
`fired`, and a release of a pocket with a held, unsettled record and nothing deferred
asks for `RequeueUnsettledRecord`. Without the first, a `guard_HoldRecord` that
wrongly refused handed one key out twice under a lease with every property holding.

It is bounds, not proof. A pass at five steps over three consumers says nothing about
six steps or four consumers, and nothing about the Rust: tying the model to the
implementations is later work. Before T45 dropped joining, six steps reached no state
with two active leases (seven needed: three joins, two publishes and two claims), a
release beside another active lease needed eight, and a pull within a lease with more
records queued than `max_pull_batch` needed seven; on that older model, one run by hand
at seven steps showed `OldestFirst` reporting an uncapped pull within a lease, and five
properties (`OldestFirst`, `ExclusivePocket`, `OneVisitPerKeyPerLease`,
`effect_ReleaseRequeuesPocket` and `HeldSetStableUntilLeaseEnds`) each held alone at
seven steps (the last in 2126 s against about 140 s at six steps), none going to eight.
On the current model (`max-steps=5`, three record keys, `max_pull_batch = 2`):

- **Counted from the guards alone:** two active leases take four steps (two publishes and
  two claims), a claim beside a leased pocket takes four, a second consumer claiming a
  released pocket takes four, and a release beside another active lease takes five (two
  publishes, two claims and one release). Three active leases take six steps, outside the
  bound. After T46 (`guard_PullClaimsFrontPocket` requires `limit >= 1`), claiming a
  pocket holds at least one key, so at three record keys a leased pocket can hold at most
  two queued records — never more than `max_pull_batch = 2`; even with four record keys,
  reaching a pull within a lease with three queued records takes six steps, outside the
  bound.
- **What the recipe shows:** `quint/mutants/qm23-release-frees-other-leases.patch` (a
  release freeing every active lease's held records) is caught by
  `HeldSetStableUntilLeaseEnds` on `pachinko_walk` at five steps. In `quint/pachinko.qnt`,
  `action step` lists `release` first in its `any` block (pinned by gate 21,
  [decision 0031](0031-quint-cost-cut-and-ceiling.md)) so its fault is reached before the
  other actions are checked; the choice reaches the same states with the same verdict in
  any order.
- **What runs by hand showed (on one arm64 Mac; the recipe itself repeats the five-step
  catch, and no gate repeats the others):** at `5d4b9fb`,
  `HeldSetStableUntilLeaseEnds` alone on that patched copy was reported at five steps
  (345 s) and held at four steps (37 s), while the unchanged model held it at five steps
  (302 s); each of the 44 properties, run alone at four steps on the patched copy, held. At
  `f965553`, `effect_ReleaseRequeuesPocket` also reported the same mutation on the model
  at that commit at five steps, and `FiredMatchesGuards` held at five. For the cap within
  a lease (the second
  hunk of `qm05-batch-exceeds-cap` alone, at `5d4b9fb`), `OldestFirst` held for five steps
  at `max_pull_batch = 2` (106 s); on a scratch copy with `max_pull_batch = 1`, the same
  hunk was reported by `OldestFirst` at five steps (140 s) and held at four steps (23 s),
  while the copy without the hunk held at five steps (135 s). On 2026-12-12 the
  maintainer ruled no committed patch and no follow-up ticket for the cap within a lease.

`prev` is a second copy of the state in every state, so the checker carries the state
twice and a counterexample prints both.

`just check` now needs the Quint CLI. `just initialize` installs it, and a worktree
that has no CLI, or one that is not the pinned version, fails gate 21 until it runs
`just install-quint`, which reaches the network. The CI job that runs the gate and the release workflow install it
first. The gate reads the version the installed package records and refuses a linked
entry point; it does not hash the installed files. `just verify-quint` and `just verify-quint-part` need `just install-apalache` and
`just install-quint-evaluator` as well, which CI's `quint-part` matrix legs install and
run, while CI's `quint` join job installs the Quint CLI alone and runs
`just verify-quint-join`; both `quint-part` and `quint` are among the `needs` of the
required `check` job, so a branch whose model fails, cancels or omits a part fails `check`
(on a pull request where `changes` succeeds with `quint=false`, both `quint-part` and
`quint` are skipped cleanly under [decision 0028](0028-ci-quint-exempt-paths.md); a
failed, cancelled or skipped `changes` job also skips both Quint jobs and fails `check`).

The model starts from an empty deployment. The properties it has and the lines under
"Not yet modelled" move as the model grows. This record states the rules they move under,
and the file's header states where the model stands.

## What would reopen this

The model and the Allium drifting apart without a gate noticing, which would make the
second text a liability. A specification the pinned tools cannot check at the walk's
domains inside a CI job. Or the Allium gaining an executable semantics of its own,
which would make the transcription unnecessary.

## Related pages

- [Decision 0002: Specifications decide behaviour](0002-specs-are-the-source-of-truth.md)
- [Decision 0021: A project-managed Quint CLI](0021-project-managed-quint-cli.md)
- [Decision 0028: Skip CI's Quint jobs only when every changed path is exempt](0028-ci-quint-exempt-paths.md)
- [Specifications](../explanation/specifications.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
- [Quality gates](../reference/quality-gates.md)
