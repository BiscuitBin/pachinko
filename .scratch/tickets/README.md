# Tickets for bootstrapping `pachinko`

This directory is the work breakdown that bootstrapped `BiscuitBin/pachinko`, a Rust
workspace of a library, `libpachinko`, and a service built around it, `pachinko`. These
tickets carried libpawdoku's toolchain, gates, handbook, agent contract, CI and Allium
tooling across, so that the specifications and the code would land in a repository that
was already green.

The bootstrap is done: T00 to T18 are `done` and merged on `main`, the last at
`f080d62`, where `just check` was green. T19 opened the domain: the first Allium module
under `docs/specs/`, merged at `611a86e`. T22 to T31 are the MVP wave: the decision
record, the library, the service and the evidence that implement that module. The
bootstrap tickets stay here as the record of what was carried and what was changed.

Each ticket was written for an AI agent with no other context, working in its own git
worktree. `CONVENTIONS.md` is the shared design every ticket obeys and cites by section;
read it first, then the ticket.

Pushing, opening pull requests, tagging, filing these as GitHub issues, changing
repository or organisation settings, installing a GitHub App and editing any other
repository are separately authorised actions. None of these tickets was filed as a
GitHub issue; each landed through a pull request on `main`.

Records written before the move on 2026-12-17 (decision 0036) cite `tickets/<file>`,
which is now `.scratch/tickets/<file>`.

## Index

The `status:` field in each ticket's frontmatter is authoritative; this table is a
snapshot.

| Id | Title | File | Depends on | Parallel with | Status |
| --- | --- | --- | --- | --- | --- |
| T00 | Foundation: a shape-complete skeleton that passes `just check` on its first commit | `T00-foundation.md` | none | none | done |
| T01 | GitHub repository and CI: settings, branch protection, Pages, workflows | `T01-github-and-ci.md` | T00 | T02, T05, T06, T07, T10 | done |
| T02 | Rust quality gate: final tool configs, the std lint table, every Rust recipe green on real code | `T02-rust-gate.md` | T00 | T01, T05, T06, T07 | done |
| T05 | Agent contract: AGENTS.md, fourteen skills, the Allium vendoring | `T05-agent-contract.md` | T00 | T01, T02, T06, T07, T10 | done |
| T06 | Allium gate: the placeholder module, the spec recipes, the two spec pages | `T06-allium-gate.md` | T00 | T01, T02, T05, T07, T10 | done |
| T07 | Handbook: every page, and decision records 0001 to 0014 | `T07-handbook.md` | T00 | T01, T02, T05, T06, T10 | done |
| T10 | Metrics and the effects boundary: rustqual over both crates, the libpachinko bans, the probe | `T10-metrics-and-effects.md` | T00, T02 | T01, T05, T06, T07 | done |
| T11 | Integration: the first green `just check` from a fresh clone and in CI, branch protection read back | `T11-integration.md` | T01, T02, T05, T06, T07, T10 | none | done |
| T12 | Maintainer docs: README, CHANGELOG, SECURITY, the crate READMEs | `T12-maintainer-docs.md` | T11 | T13, T15 to T17 | done |
| T13 | Container image: a multi-stage Dockerfile, `just image`, a CI build | `T13-container-image.md` | T11 | T12, T14 to T16 | done |
| T14 | Release process: cargo-release, per-crate tags, a GitHub Release, semver checks | `T14-release.md` | T11, T12 | T13, T15, T16 | done |
| T15 | Mutation testing: cargo-mutants as a weekly report | `T15-mutation-testing.md` | T11 | T12 to T14, T16 | done |
| T16 | Benchmarks and fuzzing: a divan bench, a fuzz crate on stable, a weekly fuzz job | `T16-bench-and-fuzz.md` | T11 | T12 to T15 | done |
| T17 | Renovate: `renovate.json` over every pin, the how-to and the record | `T17-renovate.md` | T13, T14, T15, T16 | T12 | done |
| T18 | Verification gaps: the checks wave 0 and wave 1 never ran, run or recorded as open | `T18-verification-gaps.md` | T11 | T12 to T17 | done |
| T19 | Pachinko domain: the first behavioural module | `T19-pachinko-domain.md` | T18 | none | done |
| T22 | Decision 0019 and the settled questions | `T22-decision-0019.md` | T19 | none | done |
| T23 | Library tracer: effects, the store seam, publish and pull | `T23-library-publish-pull.md` | T22 | none | done |
| T24 | Service tracer: the owner task and HTTP join, publish one record, pull | `T24-service-http-tracer.md` | T23 | none | done |
| T25 | Ack, nack, renew, release and fencing | `T25-lease-actions.md` | T24 | T27, T29 | done |
| T26 | Lease expiry, decay and the tick lane | `T26-expiry-and-tick.md` | T25 | none | done |
| T27 | Batch publish with per-row outcomes and request-shape limits | `T27-batch-publish.md` | T24 | T25, T29 | done |
| T28 | Invariant walk and the conformance catalog | `T28-invariant-walk.md` | T26, T27 | T30 | done |
| T29 | Operability: readiness, logging, timeouts, shutdown grace | `T29-operability.md` | T24 | T25, T27 | done |
| T30 | Performance evidence, never gated | `T30-performance-evidence.md` | T26, T27 | T28 | done |
| T31 | Integration and hand-back | `T31-mvp-integration.md` | T28, T29, T30 | none | done |
| T32 | Specification follow-up: expiry count on ack, empty pulls, and two new open questions | `T32-spec-follow-up.md` | T31 | T33, T34 | done |
| T33 | Robustness: fallible lease ids, the tick receiver by value, a header-read deadline | `T33-robustness.md` | T31 | T32, T34 | done |
| T34 | Gate gaps: default-features doctests, untracked files, quoted evidence, loadgen in CI | `T34-gate-gaps.md` | T31 | T32, T33 | todo |
| T35 | Land the held set that lasts until the lease ends (Q1), the nack reset and no touch on stale (Q2), all decided | `T35-decide-q1-q2.md` | T32 | none | done |
| T36 | Diagram drift: a check that the committed SVGs match the script that draws them, and where that script lives | `T36-diagram-drift-check.md` | T35 | T33 | done |
| T37 | Review and ticket hygiene: §14's Codex command, triage at size S, a shell lint over ticket fences, and short shas in typos | `T37-review-command-and-ticket-shell.md` | T35 | T33, T36 | done |
| T38 | Slow-client spike: the unbounded connection, and existing ways to bound it | `T38-slow-client-spike.md` | T33 | none | deferred |
| T39 | Land the operator listing of the shed queues (question 2) and new-pocket-first (question 6), both ruled | `T39-decide-q2-q6.md` | T35, T40, T49 | none | deferred |
| T40 | Decide where the pocket order lives: a position on the Pocket, or an order the Queue owns | `T40-pocket-order-model.md` | T35 | none | done |
| T41 | Tick order: what one tick does first in the double and in the Rust, and what each order lets a caller or an operator see | `T41-tick-order-investigation.md` | none | none | done |
| T42 | Explore the clock model (findings 9, 10 and 13c, and finding 6's N37), have it ruled, then create the tickets that land it | `T42-clock-model.md` | T41 | none | done |
| T43 | Decide the caller contract: what each action answers, the lease's id, and the named refusals and their order | `T43-caller-contract.md` | none | none | done |
| T44 | Research the width of a rank against primary sources, and put the options to the maintainer | `T44-rank-width-research.md` | none | none | done |
| T45 | Drop joining for publishers and consumers; a caller-supplied consumer id stays, accepted on first use | `T45-drop-joining.md` | none | none | done |
| T46 | No claim without records: a pull with a limit below 1 by a consumer with no lease claims no pocket (finding 11, ruled) | `T46-no-claim-without-records.md` | T43 | none | done |
| T47 | State the start of a deployment as a rule that requires the config bounds and creates the Queue, and settle the Queue's first position | `T47-start-rule-and-config-bounds.md` | T40, T43, T49 | none | done |
| T48 | Bound rank to signed 64-bit integers in the specification, double and tests | `T48-bound-rank-to-signed-64-bit.md` | T43, T44 | none | done |
| T49 | Scope `Pocket.position` to queued and leased pockets across the specification, Quint model, library, double, and handbook (decision 0023, ruled) | `T49-pocket-position-when-active.md` | T40 | none | done |
| T50 | Land the lease's id through every layer: a UUIDv7 whose ids only rise, behind LeaseIds handed now, hyphenated lower case on the wire (decision 0025, ruled) | `T50-lease-id.md` | T43 | none | done |
| T51 | Land what each action answers (Published, Renewed, Marked, Released and the batch's expires_at) through the specification, Quint model, library, double, service and catalog (decision 0025, ruled) | `T51-answers.md` | T43, T50 | none | done |
| T52 | Land the named refusals and their order: lease actions by id, a guarantee per surface, and the double's names (decision 0025, ruled) | `T52-refusals.md` | T43, T50, T51 | none | done |
| T53 | Explore referring to pockets the way an object store refers to objects, and put the upsides and downsides to the maintainer | `T53-pockets-as-object-storage.md` | T43 | none | done |
| T54 | Reject a field no route reads: every JSON request body answers 400 bad_request naming the unknown field and, in a batch, its row | `T54-reject-unknown-fields.md` | T45 | none | done |
| T55 | Land the clock model: the latest time as `Queue` state, the tick on a `Timekeeping` surface, its order and its report, across the specification, library, service, double and handbook (decision 0026, ruled) | `T55-land-clock-model.md` | T42 | none | done |
| T56 | CI runs only what a pull request touches: no Quint job for a pull request that changes nothing the Quint jobs read, and a finding on the timed-out part (decision 0028) | `T56-ci-run-what-changed.md` | none | none | done |
| T60 | Land slash-delimited record names, `InvalidRecordName` and `PUT /records/{*name}` across decision 0030, the specification, Quint model, library, service, double and catalog (T53, ruled) | `T60-record-names-and-put-route.md` | T48, T52, T53 | none | done |
| T67 | Keep every Quint CI leg under decision 0022's 20-minute ceiling without a hand check (drafted by T48 at its Stop 2) | `T67-quint-leg-ceiling.md` | T56 | none | done |
| T68 | Run the Quint verification locally only for Quint work: one recipe decides, and the agent rules and tickets use it (decision 0028 amended) | `T68-quint-verify-only-for-quint-work.md` | T56 | none | done |
| T69 | Research distributed tracing through pachinko, prototype trace propagation in a spike, and put the options to the maintainer | `T69-distributed-tracing-research.md` | none | none | done |
| T70 | Land per-version trace_context carry-through across the specification, library, double, service, catalog and handbook (decision 0033) | `T70-trace-context-propagation.md` | T60, T71 | none | todo |
| T71 | Review the distributed tracing research and decide what, if anything, to do with it | `T71-review-tracing-research.md` | T69 | none | done |
| T72 | Take a JSON object and nothing else: every request body, and every row of a batch, refuses a positional array with 400 bad_request | `T72-object-only-bodies.md` | none | none | done |
| T78 | Refuse non-whole-number config values in the Python double | `T78-config-whole-numbers.md` | none | none | done |
| T81 | Catch `qm23-release-frees-other-leases` cheaply enough that its CI leg keeps a margin under the 1170 s ceiling (T67, ruled) | `T81-qm23-mutant-margin.md` | T67 | none | done |
| T87 | Move the tickets under `.scratch/`: one home for every work order (decision 0036) | `T87-move-tickets-under-scratch.md` | none | none | done |
| T88 | Evaluate `search.invariant.mode=after` through an allowlisted, receipt-hashed `--apalache-config` (T81, ruled) | `T88-apalache-invariant-mode-after.md` | T81 | none | todo |
| T89 | Rebuild the server as one binary crate, and bring the gates and the handbook round it (decision 0037) | `T89-rebuild-one-crate.md` | none | none | todo |

The ids T03, T04, T08 and T09 are intentionally unused: T03 was merged into T00, T04
into T01, and T08 and T09 into T07. T20 and T21 belong to the prototype branches that
informed the MVP wave and were never merged; the wave's ids start at T22.

## Dependency graph

```text
T00 ─┬─ T01 ────────────┐
     ├─ T02 ── T10 ─────┤
     └─ T05, T06, T07 ──┴─ T11 ─┬─ T12 ── T14 ─┐
                                ├─ T13 ────────┤
                                ├─ T15 ────────┼─ T17
                                ├─ T16 ────────┘
                                └─ T18
```

The MVP wave, after T19:

```text
T22 ─ T23 ─ T24 ─┬─ T25 ─ T26 ─┬─ T28 ─┬─ T31 ─┬─ T32 ── T35 ── T40 ── T49 ─┬─ T39
                 ├─ T27 ───────┴─ T30 ─┤       ├─ T33 ── T38                └─ T47
                 └─ T29 ───────────────┘       └─ T34
```

The tickets from the rulings of 2026-11-24 on the Python double's findings. T40 hangs
from T35 above, T49 implements T40's decision 0023 ruling, and T39 and T47 wait on T40
and T49; T44 (feeding T48) and T45 depend on no ticket. T50, T51 and T52 land decision
0025, T43's ruled record, one after the other; T53 explores a note of the
maintainer's that T43 set apart, and T60 lands T53's ruling of 2026-12-10 (decision
0030) after T48, T52 and T53. T55 lands decision 0026, T42's ruled record. T69 researches
distributed tracing, T71 reviews the research results and records decision 0033, and T70
lands decision 0033 after T60 and T71:

```text
T41 ── T42 ── T55
T43 ─┬─ T46
     ├─ T47
     ├─ T48 ──────────────┐
     ├─ T50 ── T51 ── T52 ┼─ T60 ─┬─ T70
     └─ T53 ──────────────┘       │
T44 ── T48                        │
T45 ── T54                        │
T69 ── T71 ───────────────────────┘
```

The graph was acyclic: T00, then six wave-1 lanes, then T11, then wave 2, then T19 and
the MVP wave.

- **Wave 0, T00.** The tracer bullet through every layer. Nothing else could start until
  it had merged, because every lane replaced stubs it created and every lane's definition
  of done was `just check` green, which only T00 could make true first.
- **Wave 1, T01, T02, T05, T06, T07 and T10.** Parallel lanes that shared no path
  (CONVENTIONS.md §3, §11), with the frozen files held frozen. T10 waited for T02
  because the clippy configuration it built the bans on is T02's; T10's
  `crates/libpachinko/clippy.toml` restates T02's root keys.
- **T11** reconciled the follow-ups wave 1 handed back to `main` and proved the whole gate
  from a fresh clone and in CI.
- **T12** wrote the entry points last, so they describe what exists. T14 waited for it,
  because it reshaped `CHANGELOG.md` and `SECURITY.md`, which T12 wrote.
- **Wave 2, T13 to T16.** The four extras (CONVENTIONS.md §1, decision 8). The frozen list
  lifted after T11; each wave-2 ticket edited only its own lines in the shared files and
  merged one at a time, brought up to date with the last by a rebase or a merge of `main`
  (CONVENTIONS.md §11). Each adapted a design L's spikes had already drafted
  (CONVENTIONS.md §0).
- **T17** came last because Renovate has to know every pin, and T13 to T16 added pins: the
  Docker digests, the release and mutation tools, the fuzz crate.
- **T18** ran, or recorded as open, the checks the wave-0 and wave-1 hand-backs did not
  run and T11 could not close. It was off the critical path and blocked nothing.
- **T19** is the first ticket after the bootstrap. It depends on T18 only so that it
  starts from the `main` the bootstrap finished on, and it writes the domain's first
  specification; the implementation tickets that follow depend on it.
- **The MVP wave, T22 to T31.** Three prototype branches built the domain three ways
  after T19 (pull requests 36, 38 and 39, plus T21 stacked on 38; none merged), and a
  comparison of them concluded: merge neither, build a new service that grafts the
  Flight prototype's library seams onto the HTTP prototype's wire, error map and test
  walk. T22 records that as decision 0019 and closes open question 8 in the module; its
  Context carries the decision table and the evidence every later ticket cites. T23 is
  the library tracer and T24 the service tracer, each with a mid-ticket design review
  because T25 to T29 build on their shapes. T25, T27 and T29 are parallel lanes on the
  wave-2 rule: shared files as `shared, own lines`, `origin/main` merged before the push,
  verification rerun and requoted (CONVENTIONS.md §11). T26 waits for T25 because a
  lapse frees held records the way a release does. T28 adds the invariant walk, which
  `just test` runs as a gate, and the scenario catalog; T30 is evidence, never a gate:
  the benches and the load generator. T31 integrates and hands back. The wave departs
  from two sentences of CONVENTIONS.md, which only a `main` pull request may edit: §0's
  "The domain is undefined: no ticket here writes domain code" and §1's decision 1; T31
  hands that edit back. Coverage, checked when the tickets were written: each of the
  module's 27 rules, 25 invariants and 9 guarantees is owned by exactly one of T23, T25,
  T26 and T27; each of the 76 catalogued scenarios, S001 to S076, is owned by exactly
  one of T23, T25 and T26, and the ten `[wire]` scenarios are additionally exercised over
  HTTP by T24 or T25; each of the 12 routes and 13 flags is owned by exactly one of T24,
  T25, T26, T27 and T29. The scenario owners differ from the plan the tickets were
  written from, which put the config refusals under T26 and several lease scenarios
  under T25: S003 to S005 and S008 moved to T23 with the config checks and the pull cap,
  S023 to T25, and S034, S056, S058 and S069 to T26, where an idle pocket, a parked
  pocket, an expiry count and a lapse first exist. The ticket set was reviewed before it
  landed (CONVENTIONS.md §14): the review record is in the paragraph below.
- **Review of the ticket set.** The ten tickets and this README were reviewed on
  2026-11-07 before they were committed, on the `CONVENTIONS.md` §14 procedure, with
  the worktree's baseline `just check` ending `All checks passed and the worktree is
  unchanged.` at `611a86e`. Two Codex (`codex-cli 0.166.0`) `gpt-6-astra` reviewers ran
  read-only with fresh contexts, one lens each, over the uncommitted set; fresh-context
  Claude subagents triaged each finding against the files and applied the valid fixes
  one writer at a time. Round one: the conformance lens found nine (the dependency
  drawing joined T29 to the evidence tickets' junction; the flag count was 14, not 13;
  T28's walk was called a non-gate; S005's `compile_fail` doctest lived outside the
  catalog's search path; branch A was written as if a late release extended the lease;
  T22 needed an edit outside its Files touched; T28 repaired tags outside its scope; the
  module's `max_pull_batch` comment still said nobody had chosen it; and one invalid,
  bare `CONVENTIONS.md` mentions in this file, which the sibling bullets already use),
  and the breakage lens twelve, all valid, four of them high: T26's S067 expected a
  refusal from a pull, which names no lease; T24's `ServeError` carried a `std::io::Error`
  and could not be `Clone`; T29 promised a shutdown bound its design and test did not
  give; T31 could park a missing MVP obligation in Open points and mark the wave done.
  The rest: an O(due) test that counted store calls and not index entries, a tick lane
  that could win every select, a pull reply needing a second owner command for
  `expires_at`, batch refusals untested for a landed prefix, scenario counts that were
  per file, a container poll that passed on exhaustion, and a walk oracle the stated
  mutation survived. Forty-three fixes were applied. The high findings forced a second
  round over the fix set, which found nine more, all valid: the shutdown bound was
  still stated as a fixed multiple of the grace (now two grace periods plus the command
  or tick the owner was in, with the overrun unmeasured and said so); the tick protocol
  had changed the recovery bound without T22's decision-table row following; T26's
  handbook sentence and T25's Non-goals still said a late release extends; the fairness
  test ordered a tick's acknowledgement against earlier commands; the scenario regex
  filtered ids to the expected range; the readiness poll printed its failure and exited
  zero; T28's tag repairs omitted the wire tests; T31's review step kept a second route
  to Open points. Twenty-one fixes were applied, and no third round runs: anything a
  later reader finds goes to the ticket's Open points or a `main` pull request. The
  raw briefs, findings, verdicts and run logs stayed under `ai_tmp/`, uncommitted.
- **The follow-up wave, T32 to T35.** T31 handed back its review findings as Open
  points for the maintainer, and these four tickets carry them. T32 is the
  specification follow-up: an ack resets its pocket's expiry count, the module says what
  an empty pull does, and the held-version shed (Q1) and stale revival (Q2) become open
  questions 10 and 11. T33 fixes three robustness defects: fallible lease ids, the tick
  receiver passed by value and a header-read deadline. T34 closes four gate gaps:
  default-features doctests, untracked files, quoted evidence and loadgen in CI. T32,
  T33 and T34 are parallel lanes on the wave-2 rule, each editing only its own lines in
  the shared files (CONVENTIONS.md §11). T35 decides Q1 and Q2 and lands the decision;
  it waits for T32 because both edit `docs/specs/pachinko.allium`. The maintainer
  decided Q1 on 2026-11-13 with a design outside the ticket's options, which also closes
  open question 9: a record stays held until its lease ends. T35 was rewritten around
  that decision, and its specification is on the ticket's branch. The specification had
  its §14 review (T35-1); the rewritten ticket text has had none. On 2026-11-16 the
  maintainer decided Q2, no touch on stale, and had T35 land the nack reset T32's
  close-out decided; both are in the specification at `983b785`, which had its own §14
  review (T35-2). The ticket's rewrite around them has had no §14 review. T38 is a spike
  that came out of T33: on 2026-11-17 the maintainer had T33 remove the service's
  hand-rolled connection wrapper, and with it the header-read deadline, and T38 names
  what a slow or silent client can then do and looks for an existing way to bound it. It
  writes no production code, waits for T33, and ends with a recommendation the
  maintainer decides on. T39 lands the two rulings of 2026-11-23 and
  2026-11-24 that add behaviour: an operator's read-only listing of the shed queues
  (the module's question 2) and the `new_pocket_first` switch (question 6). The same
  rulings closed questions 3, 4, 5 and 7 in the module's wording alone. On 2026-12-04
  the maintainer deferred both T38 and T39 until after the MVP.
- **The findings wave, T40 to T49.** `double/SPEC-NOTES.md` on the branch
  `build-python-double` put fifteen findings about the module to the maintainer, who
  ruled on the last fourteen on 2026-11-24. Four rulings changed no behaviour and went
  into the module with that commit. The rest are these tickets. Three explore a
  model, stop for a ruling and then write the tickets that land it: T40 (where the
  pocket order lives, ruled on 2026-12-05 and 2026-12-06 in decision 0023 and landed by
  T49), T42 (the clock, fed by T41's investigation of the order of work
  within one tick) and T43 (what each action answers, the lease's id and the named
  refusals). T44 researched a rank's width against primary sources (landed by T48). Three
  implement a ruling directly: T45 drops joining, T46 stops a pull that hands nothing from
  claiming a pocket, and T47 states the start of a deployment as a rule. T39 and T47 now
  wait on T40 and T49, so that `new_pocket_first` and the start rule land on the updated
  specification. T42, T43's follow-up and T45 each revise decision 0019. T40 to T47 were
  drafted by one subagent each and reviewed once by two Codex `gpt-6-astra` lenses before
  the commit; T48 was drafted under T44; T49 was drafted and reviewed under T40's §14
  checkpoint T40-3 (originally drafted as T48 and renumbered to T49 after PR 71 merged
  T44's T48 on `origin/quint-spec`). T55 lands the clock model the maintainer ruled on
  2026-12-07 and 2026-12-08 under T42 (decision 0026), the specification first and then
  the library, the service and the double, and revises the note T42 added to decision
  0019; it was drafted at T42's step 7 and reviewed
  at T42's §14 checkpoint T42-2, with the first of the ids the maintainer allotted
  to T42's follow-ups, T50 to T54 being held for T43's.
- **T43's follow-up set, T50 to T53.** On 2026-12-07 the maintainer ruled on every point
  of decision 0025 and cut the work that lands it in three by theme, each through the
  specification, the Quint model, the library, the double, the service and the catalog:
  T50 the lease's id, T51 what each action answers, T52 the named refusals and their
  order. T51 starts from T50's merged text and T52 from T51's. T46, T47 and T48 each land
  a piece of the same contract and read the record for the answer they waited on. T53
  explores the maintainer's note on referring to pockets as an object store refers to
  objects, and rules nothing; T60 lands the ruling the maintainer gave on 2026-12-10 at
  T53's step 7 (decision 0030), after T48, T52 and T53. T54 was held for this set, which
  left it unused; T45 took it. The four (T50 to T53) were
  drafted by one subagent each under T43's step 6 and reviewed at its closing checkpoint.
- **Review of the follow-up set.** The four tickets were reviewed on 2026-11-07 before
  they were committed, on the same §14 procedure, from a baseline `just check` ending
  `All checks passed and the worktree is unchanged.` at `4daf9df`: two Codex
  (`codex-cli 0.166.0`) `gpt-6-astra` reviewers per ticket, one lens each, read-only;
  fresh-context Claude subagents triaged each finding and one writer per ticket applied
  the valid ones. Round one found 33, all valid, none high and twelve medium (T33 four,
  T34 three, T35 five, T32 none). The medium findings in T33, T34 and T35 forced a second
  round over each, which found eighteen, seventeen valid and twelve of them medium; all
  were applied. No third round runs. A completeness critic then checked the set against
  its breakdown, and its one medium (T35 called the external reference sketch the
  behaviour the maintainer expects) and seven lows were fixed by hand after it, with no
  further review. The raw files stayed under `ai_tmp/`, uncommitted.

## How to pick up a ticket

1. Create a worktree on the branch the ticket's `branch:` field names, from `main`,
   after every ticket it depends on has merged:

   ```sh
   branch=ticket/t05-agent-contract
   id=T05
   supacode repo worktree-new --branch "$branch" --base main --name "$id"
   ```

   Outside a Supacode terminal:

   ```sh
   branch=ticket/t05-agent-contract
   id=T05
   git worktree add ../"$id" -b "$branch" main
   ```

   `branch` is the ticket's `branch:` field (`ticket/t05-agent-contract`) and `id` is
   the ticket id (`T05`).

   Then run `just initialize` in the new worktree (network, authorised), except in T00,
   which creates the `Justfile`. The `Justfile` puts the worktree's own gitignored
   `.pixi/` and `.tools/` on `PATH`, so a new worktree has no tools until it runs.
   L `scripts/initialize.sh` skips `install-hooks` in a secondary worktree, so
   `just initialize` runs once in the primary checkout, on an up-to-date `main`, before
   its first worktree. Only that run installs the shared hook shim and prepares the hook
   environments. The bootstrap's primary checkout ran it for T18 item 1, at `7dbed57`.

   Except in T00, run `just check` before changing anything, and quote its last line in
   the hand-back notes as the baseline. If it is red, stop: `main` is broken, and the fix
   is a `main` pull request, not part of this lane (`CONVENTIONS.md` §11).

2. Read `CONVENTIONS.md`, then the ticket. Read the L, B and T files the ticket names at
   the commits `CONVENTIONS.md` §0 pins, with `git -C <clone> show <commit>:<path>`.
   Never modify a clone.
3. Edit only the files the ticket lists, plus the `status:` line and hand-back notes of
   the ticket itself. A change needed elsewhere is handed back, not made.
4. Run the ticket's verification commands and quote their output in the hand-back notes,
   each headed by the commit it ran at and showing its exit status. A check that passes by
   printing nothing is preceded by its positive control, whether or not the ticket writes
   one out (`CONVENTIONS.md` §11).
5. At each **Adversarial review** the ticket marks, follow `CONVENTIONS.md` §14 before
   going on.
6. Commit on the ticket branch. Before asking to push, `git fetch origin` (network,
   authorised), rebase onto, or merge, `origin/main`, rerun `just check`, and rerun the
   ticket's verification commands, replacing each quote with one headed by the resulting
   commit (`CONVENTIONS.md` §11). If it goes red only after the rebase or merge, hand the
   conflict back instead of editing another lane's files.
7. Pushing and opening the pull request are separately authorised: stop and ask.

## Definition of done

`just check` is green in this repository, on the ticket branch rebased onto, or merged
with, the current `main`: its output ends with
`All checks passed and the worktree is unchanged.`, and `git status --short` prints
nothing after the ticket's commit. The ticket's acceptance
criteria are met, its verification commands ran with the output quoted in the hand-back
notes, the adversarial reviews the ticket names have run (`CONVENTIONS.md` §14) and every
valid finding is fixed or handed back, every open point is answered or explicitly
carried forward, and the ticket's `status:` is `done` in the same pull request. A
ticket is done when its gate passes, not when its files exist.

## Ticket format

Every ticket carries frontmatter (`id`, `title`, `status`, `depends_on`, `parallel_with`,
`branch`, `estimated_size`) and these sections in this order: Context, Goal, Non-goals,
Files touched, Steps, Acceptance criteria, Verification, Hand-back notes, Open points.
Files touched is a table whose first cell is the path as a code span. Steps mark each
review checkpoint with a bold **Adversarial review** paragraph that cites
`CONVENTIONS.md` §14. Repository paths and URLs are written as code spans, never as
links, because the hook gate runs lychee offline over this directory. A source file is
cited as its letter and a code span, L `Justfile`, so that every citation can be checked
against its pinned commit.
