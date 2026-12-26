---
id: T46
title: "No claim without records: a pull with a limit below 1 by a consumer with no lease claims no pocket (finding 11, ruled)"
status: done
depends_on: [T43]
parallel_with: []
branch: ticket/t46-no-claim-without-records
estimated_size: M
---

# T46: No claim without records: a pull with a limit below 1 by a consumer with no lease claims no pocket (finding 11, ruled)

## Context

`double/SPEC-NOTES.md` lists the questions the Python double of the library raised
about `docs/specs/pachinko.allium`. Its finding 11, with note N19, asks: "Is a claim
that hands nothing intended?" Today a pull whose limit is zero or negative, made by a
consumer that holds no lease, claims the front pocket, creates a lease on it and answers
an empty batch. The pocket leaves the pocket order for the lease's life with its records
still queued, so a consumer probing with `limit = 0` takes a pocket away from every
other consumer until it releases the lease or the lease lapses.

The maintainer ruled on finding 11 on 2026-11-24 and chose to land the ruling by ticket,
because it changes behaviour in the specification, the library, the service, the double
and two catalogued scenarios. This is that ticket.

Nothing in this ticket re-opens the ruling. A finding that the ruling is wrong goes to
the maintainer as a question, never into a fix.

### The ruling on finding 11: no claim without records (2026-11-24)

- **No claim.** A pull with a limit below 1 by a consumer with no lease claims no pocket
  and hands nothing: no lease is created, no pocket's status changes, no record is held.
- **Inside a held lease nothing changes.** A pull with a limit below 1 by a consumer
  that holds an active lease still extends the lease and answers an empty batch, as
  today. `PullWithinLease` is not touched.
- **The rule.** `PullClaimsFrontPocket` gains `requires: limit >= 1`.
- **What the refused case answers is not part of this ruling.** What a pull with
  `limit <= 0` and no lease answers is settled with findings 2 and 5 (what each action
  answers, and the specification's named refusals and their order), which
  `tickets/T43-caller-contract.md` explores and puts to the maintainer. That is why this
  ticket depends on T43: step 1 reads T43's merged decision and stops if it is absent.
- **A behaviour change.** The specification's rule, the `OldestFirst` guarantee's
  wording ("a limit that is not positive yields an empty batch, not an error"), the
  comment above `PullWithinLease`, the Rust library, the service, the Python double, and
  catalog rows S031 and S032 in `docs/reference/testing.md` all move.
- **The reasoning**, as finding 11 and N19 record it; the maintainer gave no further
  reason with the ruling: a claim that hands
  nothing is not intended. The comment above `PullWithinLease` explains why an empty
  batch extends a held lease; nothing explains why a limit that is not positive should
  claim a new one, and such a claim keeps the pocket's queued records from every other
  consumer.

### What the new `requires` does to the Pull rules

The three rules that answer `Pull(consumer, limit)` today have disjoint guards that
cover every state the invariants hold in:

| Rule | Holds when |
| --- | --- |
| `PullWithinLease` | the consumer has an active lease |
| `PullClaimsFrontPocket` | the consumer has no active lease, and a pocket is queued |
| `PullFindsNoPocket` | the consumer has no active lease, and no pocket is queued |

With `requires: limit >= 1` on `PullClaimsFrontPocket`, a pull by a consumer with no
lease, with a pocket queued and with `limit <= 0`, matches neither
`PullClaimsFrontPocket` nor `PullFindsNoPocket`, which requires that no pocket is
queued. The specification therefore needs either a third rule for that case or a named
refusal of it. Which, and its name, is exactly the answer T43 decides. Three things
follow, and this ticket carries each:

- Note N14's claim that "one of the three always holds", and so that the Pull table's
  refusal is unreachable through the queue, becomes false if T43 answers with a refusal:
  the gap is then reached by an ordinary call. Finding 6's ruling (2026-11-24) labelled
  `PullClaimsFrontPocket`'s `requires: pocket.status = queued` as a restatement of its
  selection that cannot fail; that label stays true. What does not stay true is the
  surrounding claim, in N14, in the `unreachable-answers` figure's text, and in the
  double's `pull.py` and `refusals.py` docstrings, that a Pull rule always holds.
- One case sits beside the gap and the ruling does not speak to it: a consumer with no
  lease, no pocket queued, and `limit <= 0`. Today `PullFindsNoPocket` answers
  `NoPocketAvailable` there, and under the ruling's one new `requires` it still does. If
  T43 answers the gap with a refusal, the same call is then refused or answered
  `NoPocketAvailable` according to whether a pocket happens to be queued. Whether that
  is intended is for T43's decision or the maintainer, not for this ticket (step 1).
- The double's `PullRefused` is today documented and tested as unreachable. Whatever
  T43 names, the double's handling of the Pull table's no-guard answer moves with it.

### What exists today

Re-read each at step 3; these were true when the ticket was written, on the branch
`build-python-double` with the first part of the rulings applied but not committed, so
every line number is approximate.

The specification, `docs/specs/pachinko.allium`:

- The Pull comment, lines 487 to 490: `oldest(records, r => r.position, n)` is a black
  box that returns "all of them when n exceeds their count and none when n is not
  positive".
- The comment above `PullWithinLease`, lines 500 to 510. It says an empty batch extends
  the lease and that this is intended, and ends "No lease is granted on an empty pocket:
  `PullClaimsFrontPocket` claims only a queued pocket, ...". It says nothing about a
  limit.
- `PullWithinLease`, lines 511 to 525. Its batch is
  `oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))`,
  and it ensures `lease.expires_at = now + config.lease_ttl` whatever the batch holds.
- `PullClaimsFrontPocket`, lines 527 to 554. Its `requires` are
  `not exists Lease{consumer: consumer, status: active}` (529), `free.count > 0` (531)
  and `pocket.status = queued` (535), the last under the comment finding 6 added (533
  to 534): "Restates the selection: pocket is one of the queued pockets, so this cannot
  fail." It has no `requires` on `limit`.
- `PullFindsNoPocket`, lines 569 to 575: no active lease and `free.count = 0`; it
  ensures `NoPocketAvailable(consumer: consumer)`. It has no `requires` on `limit`.
- The comment above `invariant PullBatchPositive`, lines 976 to 978: "The model is
  defined for max_pull_batch >= 1: below that no pull can hand out a record, so no
  record ever leaves queued." N19 lists this comment among the texts it concerns; it
  bounds the config value, not a pull's limit.
- The `Consuming` surface's `@guarantee OldestFirst`, lines 1185 to 1189: "never more
  than max_pull_batch and never more than limit when limit is positive; a limit that is
  not positive yields an empty batch, not an error."

The library, `crates/libpachinko/`:

- `src/queue/pull.rs` lines 13 to 17: `batch_size` clamps the limit to
  `0..=max_pull_batch`, so a limit that is not positive is a size of 0.
- `src/queue/pull.rs` lines 62 to 69: `Queue::pull` reads the consumer's active lease
  (which refuses an unknown consumer first), then calls `pull_within_lease` or
  `claim_front_pocket` with that size. `claim_front_pocket` (lines 91 to 127) answers
  `NoPocketAvailable` when no pocket is queued, and otherwise draws a lease id, claims
  the front pocket and holds `size` records. No branch reads the limit before claiming.
- The doc comment of `Queue::pull` (lines 20 to 39) says a batch holds "none when
  `limit` is not positive", and its doctest (line 57) claims a pocket with
  `queue.pull(&c, 0)` and asserts an empty batch.
- `src/error.rs` lines 73 to 95: `PullError` is `#[non_exhaustive]` with two variants,
  `UnknownConsumer` and `LeaseId` (`LeaseIdError::Exhausted` or `StillActive`).
  `src/queue/types.rs` lines 87 to 105: `PullOutcome` is `#[non_exhaustive]` with
  `Batch { lease, pocket_key, expires_at, records }` and `NoPocketAvailable`.
  `src/lib.rs` line 25 tabulates both for `Queue::pull`.
- `tests/queue/pull.rs` lines 129 to 138, S031,
  `a_zero_limit_pull_claims_a_pocket_and_returns_an_empty_batch`: a pull with limit 0
  by `c1` with no lease leaves the pocket `Leased`, the record `Queued` and one lease.
- `tests/queue/pull.rs` lines 140 to 149, S032, `a_negative_limit_behaves_like_zero`: a
  pull with limit -1 claims the pocket; a pull with `i64::MIN`, then inside the lease,
  hands nothing; a pull with 10 hands `r0` and `r1`.
- `tests/queue/publish.rs` line 362, the last line of S022's test: it learns the front
  pocket by `fixture.pull("c1", 0).pocket_key`, a claim with limit 0 by a consumer with
  no lease.
- The invariant walk draws limits from -1 to 3 (`tests/queue/walk.rs` line 134). Its
  model, `tests/queue/walk/model.rs` lines 345 to 375, claims the front pocket before it
  computes the size, and `walk.rs` lines 381 to 395 label what a pull reached ("pull
  claims", "empty batch", "pull NoPocketAvailable"); `tests/queue/invariants.rs` lists
  the labels the walk must reach (near line 500) and documents `check_batch`'s size as
  "none for a limit that is not positive" (line 339).

The service, `crates/pachinko/`:

- The HTTP API accepts a limit of zero or less. `src/http.rs` line 406: the pull body's
  `limit` is an `i64`, and line 562 passes it to the queue unchanged. A body with no
  `limit`, or one that is not an integer, is 400 `bad_request`
  (`tests/http.rs` lines 371 to 372). `src/http.rs` line 296 maps
  `PullError::UnknownConsumer` to the refusal answered 404 `unknown_consumer`;
  `src/actor.rs` lines 530 to 531 turn `PullError::LeaseId` into the owner stopping.
- `src/actor.rs` lines 84 to 85: the `Pull` command's doc comment says "a `limit` of
  zero or less claims a pocket and hands out none".
- `tests/http.rs` lines 280 to 298, S031 over the wire (driver `zero_limit`): a pull
  with `{"limit": 0}` answers 200 with `"outcome": "batch"` and `"records": []`, and the
  lease read then shows a lease on the pocket. The driver also carries
  `// obligation: rule-success.PullClaimsFrontPocket`.
- `docs/reference/http-api.md`: the route table's pull row (line 28) lists 200 with a
  batch, 200 `no_pocket`, 404 `unknown_consumer` and 400 `bad_request`. Lines 38 to 39:
  "A `limit` of zero or less claims a pocket and returns an empty batch". Lines 96 to
  98 describe the pull under a lease that returns no records "because `limit` is zero or
  less", which stays true. Lines 124 to 128 say a pull applied after a lapse "claims a
  pocket under a new lease, and is handed the records the lapse queued, up to its
  `limit` and none at zero or less". Lines 143 to 147 advise a client that lost a batch
  to "pull with `{"limit": 0}`, which holds nothing more but returns the lease id"; that
  pull is inside the held lease and keeps working, but once the lease has lapsed the
  same call no longer claims a pocket, and the page should say what it answers then.

The catalog, `docs/reference/testing.md`:

- Row S031 (line 225): "A zero-limit pull claims a pocket and returns an empty batch",
  `edge, wire`, with the library test and the wire test named above.
- Row S032 (line 226): "A negative limit behaves like zero", `edge`, library test only.
- The page holds 93 scenarios, S001 to S093, and describes the walk's domain as "limits
  -1 to 3" (line 129).

The Python double, `double/`:

- `pachinko_double/pull.py` lines 77 to 81: `oldest` returns `()` when `n <= 0`.
- `pachinko_double/pull.py` lines 149 to 156: `PullClaimsFrontPocket`'s guard, which
  reads no limit. Lines 221 to 225: `PullFindsNoPocket`'s guard. Lines 233 to 244: the
  Pull table, three rows, `NoGuardHolds.REFUSAL`, and the refusal `PullRefused`.
- The module docstring of `pull.py` (lines 14 to 17) and the docstring of `PullRefused`
  in `pachinko_double/refusals.py` (lines 51 to 61) both say one Pull rule always holds
  in a valid state, so `Queue` never raises `PullRefused`.
- `tests/test_pull.py` lines 255 to 265, S031, and lines 267 to 273, S032, mirror the
  Rust tests. Lines 192 to 206 hold an untagged test that a zero or negative limit
  inside a lease extends the lease and hands nothing; it stays true.
- `tests/test_pull.py` lines 436 to 454, `PullGuardsTest`: its docstring says one guard
  always holds, and line 449 claims a pocket with `batch(queue, "c1", 0)`. Lines 418 to
  433 hold the `impl-choice (spec note N14)` test that reaches `PullRefused` on a
  hand-built state.
- `tests/test_publish.py` line 254, the last line of S022's test, claims with limit 0 as
  the Rust's does.
- `double/SPEC-NOTES.md`: finding 11 and note N19 carry the ruling and name this
  ticket; note N14 says this ticket updates it; the figure
  `double/diagrams/unreachable-answers.svg`, embedded under N14, says in its text "so a
  Pull row always holds and PullRefused is met only on a hand-built state"; N15's
  flowchart draws `PullRefused` as "none: hand-built state only (N14)"; the rulings
  table has a row for finding 11 naming S031, S032 and N19.
- `double/` and `double/SPEC-NOTES.md` exist on the branch `build-python-double`. They
  were not on `main` when this ticket was written.

Not verified when the ticket was written; step 3 checks each against the tree:

- How `double/diagrams/unreachable-answers.svg` is drawn. `scripts/diagrams.py` says it
  draws the diagrams under `docs/`; whether it, another script or a hand edit owns the
  double's figures was not established.
- Whether any Rust test other than S032's second pull pins the zero-limit pull inside a
  lease. A search of the test names found none.
- Whether `fuzz/`, the benches or the load generator ever pull with a limit below 1
  without a lease. A search for literal limits found none.
- Whether any page beyond those in Files touched states the old behaviour. The searches
  under Verification are the check.

### Cross-ticket constraints

- **T43 (the caller contract)** decides what the `limit <= 0`, no-lease pull answers.
  This ticket lands that answer and does not choose it.
- **T39 (the operator listing and `new_pocket_first`)** requires every scenario from
  S001 to S093 to pass with its test unchanged when its switch is off. This ticket
  changes the tests of S031 and S032, and the last line of S022's test, which claims
  with limit 0 only to learn the front pocket. Whichever of T39 and T46 lands second
  re-reads the other's merged text: if T39 is second, its "unchanged" is measured
  against the tree with this ticket in it; if this ticket is second, its new claim guard
  is read against T39's changed `PullClaimsFrontPocket`, and both tickets take new
  scenario ids from the catalog's next free id at the time, never from S094 by
  assumption.
- **T45 (drop joining)** removes `ConsumerJoins` and the `UnknownConsumer` refusal. If
  it has merged, a consumer needs no join before it pulls, and the unknown-consumer
  check before the limit check is gone; if it has not, both remain. Step 3 re-reads the
  merged state and writes tests and pages for the state it finds.
- **Finding 6's labels.** The comment on `PullClaimsFrontPocket`'s
  `requires: pocket.status = queued` says it restates the selection and cannot fail.
  That stays true. What stops being true is the claim around it, in note N14 and
  finding 6, that some Pull rule always holds. This ticket updates both: N14 and
  finding 6's text in `double/SPEC-NOTES.md`, and the comment in the module, which must
  say that the selection is restated and that the new `requires: limit >= 1` beside it
  is a real guard. The new guard does not sit under the restatement comment.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The rule, the guarantee
  and the comments land, and pass `just check-specs` and `just analyse-specs`, before
  any test or code.
- **A dependency that has not decided.** If T43's decision is absent, or does not name
  the answer, this ticket has nothing to land. It stops at step 1 and invents no
  refusal, rule or status code.
- **A gate that cannot fire.** The claim "no pocket is claimed" is shown by the whole
  snapshot being equal before and after the pull, and by the lease-id source not being
  drawn, not by an empty `records` alone: the old behaviour also answers no records.
- **Half a ruling.** The library, the service and the double land together. A library
  that refuses and a service that maps the refusal to a 500, or a double that still
  claims, is a defect.
- **A public surface changes.** `Queue::pull` behaves differently for an input it
  accepted, and `PullError` or `PullOutcome` may gain a variant; both enums are
  `#[non_exhaustive]`. `just semver` reports it, the change is recorded in both
  Unreleased sections of `CHANGELOG.md`, and each new public item keeps invariant 3 and
  has a doctest.
- **The walk's model moves with the code.** The invariant walk predicts every outcome,
  so a model left unchanged fails loudly; a model changed without the label list in
  `invariants.rs` lets a reached outcome go unrequired.
- **The small denominator.** The new branch has its test, or coverage falls below 90%.
- **lychee and typos over `tickets/`.** The hand-back notes write paths and test names
  as code spans, never as links.

## Goal

A pull with a limit below 1 by a consumer with no active lease claims no pocket in the
specification, the library, the service and the double: it creates no lease, draws no
lease id, changes no pocket and holds no record, and it answers what T43's decision
says. A pull with a limit below 1 inside a held lease behaves exactly as before. The
specification's `PullClaimsFrontPocket` carries `requires: limit >= 1`, every text that
said a non-positive limit claims a pocket or that a Pull rule always holds says what is
now true, and catalog rows S031 and S032 pin the new behaviour.

## Non-goals

- No choice of what the refused case answers, of a refusal's name, or of its place in
  the order refusals are checked. Those are T43's.
- No change to `PullWithinLease`: an empty batch still extends a held lease, whatever
  the limit.
- No change to `oldest`, which still returns no record for a count that is not
  positive, and none to `PullBatchPositive`.
- No change to the labels on the Release rules' restating `requires`, and none to the
  expiry rules' guards, which wait on `tickets/T42-clock-model.md`.
- No upper bound on a limit beyond `max_pull_batch`, and no change to how a limit above
  it is capped.
- No edit to finished tickets that quote the old titles of S031 and S032
  (`tickets/T23-library-publish-pull.md`, `tickets/T24-service-http-tracer.md`,
  `tickets/T28-invariant-walk.md`, `tickets/T31-mvp-integration.md`); they record what
  was true when they ran.
- No removal of joining; that is `tickets/T45-drop-joining.md`.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | `requires: limit >= 1` in `PullClaimsFrontPocket`; the rule or refusal T43 decided for the gap; the `OldestFirst` wording; the comment above `PullWithinLease`; the Pull comment, if it must say which pulls reach `oldest` with a count that is not positive |
| `crates/libpachinko/src/queue/pull.rs`, `error.rs`, `queue/types.rs`, `lib.rs` | shared, own lines | The guard before the claim; the answer T43 decided; the doc comments, the doctest and the table in `lib.rs` |
| `crates/libpachinko/tests/queue/pull.rs`, `publish.rs`, `expiry.rs`, `walk.rs`, `walk/model.rs`, `invariants.rs` | shared, own lines | S031, S032, S110 and S111 (S108 and S109 until the closing merge); S022's last line; renumbered `PullClaimsFrontPocket` and `PullFindsNoPocket` obligation tags (including `expiry.rs`); the walk's model, its reach labels and the required-label list |
| `crates/pachinko/src/http.rs`, `actor.rs`, `error.rs` | shared, own lines | The wire form of the answer T43 decided; the `Pull` command's doc comment |
| `crates/pachinko/tests/http.rs` | shared, own lines | S031 over the wire, and a new home for its `rule-success.PullClaimsFrontPocket` tag if the wire suite needs one |
| `docs/reference/testing.md` | shared, own lines | Rows S031 and S032, any new row, and the counts |
| `docs/reference/http-api.md`, `docs/reference/api.md` | shared, own lines | The pull row's answers; the sentences on a limit of zero or less; the lost-batch advice once the lease has lapsed |
| `crates/libpachinko/README.md`, `README.md`, `docs/project/terminology.md` | shared, own lines, only if step 3 finds a sentence made false | The same |
| `CHANGELOG.md` | shared, own lines | Both Unreleased sections |
| `double/pachinko_double/pull.py`, `refusals.py`, `queue.py`, `exceptions.py` | shared, own lines, if the base holds `double/` | The claim guard; the Pull table's answer for the gap; the docstrings that say a Pull rule always holds |
| `double/tests/test_pull.py`, `test_publish.py`, `test_interface.py` | shared, own lines, if the base holds `double/` | S031, S032, `PullGuardsTest`, the N14 hand-built test, S022's last line |
| `double/SPEC-NOTES.md`, `double/README.md`, `double/diagrams/unreachable-answers.svg` | shared, own lines, if the base holds `double/` | Finding 11, N19, N14, N15's flowchart, the rulings table; the guide's Pull table; the figure's text if made false |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt`, at the base or after the closing merge or rebase, and each path only where that tree holds it | `guard_PullClaimsFrontPocket` with `limit >= 1`, the rule or refusal T43 decided for the gap, and the `OldestFirst` property's wording; each mutant patch the edit breaks, re-cut; the trace fixtures, regenerated if they exist, with their generator and the two replays that read them, where the gap's answer changes what a step hands back |
| `loadgen/src/probe.rs`, `loadgen/src/client.rs` | shared, own lines (added by the step 1 ruling, 2026-12-10) | The probe's two pulls at limit 1; `Client::pull` accepts `nothing_claimed`; the drain check releases a lease it claims (T46-2 review) |
| `double/pachinko_double/__init__.py`, `double/tests/test_coverage.py` | shared, own lines (added by the step 1 ruling, 2026-12-10) | `NothingClaimed` exported; the rule and scenario counts |
| `quint/mutants/t46-*.patch` | new (added by the step 1 ruling, 2026-12-10) | The two new mutants |
| `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines (added at the T46-2 review, 2026-12-11) | The dated notes on the model's counts, and the pull rules that `LeaseHolderPullsWithinLease` rules out |
| `double/diagrams/findings-notes.svg` | shared, own lines, if the base holds `double/` (added at the T46-2 review, 2026-12-11) | Finding 11's row marked answered, and the footer; edited by hand |
| `loadgen/src/workloads.rs` | shared, own lines (added at the T46-2 review, 2026-12-11) | The `consuming` loop's `NothingClaimed` arm, an error at a positive limit |
| `docs/explanation/prior-art.md` | shared, own lines (added at the T46-2 review, 2026-12-11) | The current-behaviour row's account of an unleased pull |
| `docs/how-to/work-with-the-specs.md` | shared, own lines (added at the T46-2 review, 2026-12-11) | The `just verify-quint` receipt line's counts |
| `tickets/README.md` | shared, own lines | T46's Status cell |
| `tickets/T46-no-claim-without-records.md` | ticket | `status:` and hand-back notes |

## Steps

0. **The worktree and the baseline.** Create the branch `ticket/t46-no-claim-without-records`
   and its worktree from `main`, after T43 has merged (`CONVENTIONS.md` §11). Run
   `just initialize` (network, authorised by this step). Run `just check` before any
   edit and quote its last line as the baseline. A red baseline is a `main` defect, not
   this ticket's work.
1. **Authorisation required: T43's decision.** T43 explores and decides; it lands no
   specification text itself. What it merges is a decision record under
   `docs/decisions/` that carries the checked draft, the maintainer's ruling quoted in
   `tickets/T43-caller-contract.md`'s hand-back notes, and the follow-up tickets that
   land the caller contract. Find all three. If a follow-up ticket of T43 lands the
   way the specification states a named refusal, and this ticket's answer is a
   refusal, ask the maintainer whether this ticket waits for that follow-up or lands
   its one refusal in the form the decision record drafts. If
   `tickets/T43-caller-contract.md` is not `status: done` on `main`, or the decision
   does not say what a pull with `limit <= 0` and no lease answers, stop and tell the
   maintainer; do not proceed on a guess. Otherwise quote the decision, with its path
   and commit, and then put to the maintainer each of these that the decision leaves
   unsaid, quoting this ticket's Context:
   - Whether the answer is a named refusal or a third Pull rule with an answer of its
     own, and its name.
   - Whether a pull with `limit <= 0`, no lease and no pocket queued is answered the
     same way, or keeps `NoPocketAvailable` from `PullFindsNoPocket`.
   - Where the check sits among the others a pull meets, the unknown-consumer check
     included if joining still exists.
   - The wire form: the HTTP status and the error code or `outcome` value.
   - The new titles of S031 and S032. Suggested, not ruled: S031 "A zero-limit pull by a
     consumer with no lease claims no pocket", and S032 "A negative limit behaves like
     zero", with a pull inside a lease at a limit below 1 pinned by S032's later pulls
     or by a new row.
   - The base branch. If `main` does not hold `double/`, say so and ask whether the
     double moves here or in a follow-up.
   - The Quint model. Step 7's paragraph "The Quint model" names three cases, which
     step 0 checks beside the baseline; if one holds, put its question here.

   Stop until the maintainer answers, and quote the answers in the hand-back, dated. An
   answer that names something outside these points is a new design: record it and stop
   again.
2. **The merged state.** Read what merged since this ticket was written: T43's
   decision record and any of its follow-up tickets that has landed, and T39, T45 and
   T42 if any has landed. Note for each whether
   it changed a Pull rule, joining, the catalog's next free id, or a text this ticket
   edits.
3. **The plan.** Use the `plan-change` skill. Re-read everything "What exists today"
   names and correct each line number; settle the four unverified points listed there.
   Run `just plan-spec pachinko` and keep its output for comparison. Write down, before
   any test: the specification lines to change; the tests to change and add; the
   library, service and double changes; each page and note to change.
4. **The specification.** Use the `spec-change` skill. Add `requires: limit >= 1` to
   `PullClaimsFrontPocket`, apart from the restatement comment. Add the rule or refusal
   step 1 fixed for the gap, in the form T43's decision record drafts for refusals, or
   the form its follow-up landed if step 1 found one. Reword `OldestFirst`
   so it no longer promises an empty batch for every limit that is not positive: inside
   a lease such a limit yields an empty batch, and without a lease it yields the answer
   step 1 fixed. Extend the comment above `PullWithinLease` to say that only a pull
   inside a lease answers an empty batch for such a limit, and why no pocket is claimed
   without one. Run `just check-specs` and `just analyse-specs`, then
   `just plan-spec pachinko`, and list the obligations that appeared or changed id; a
   new `requires` renumbers `rule-failure.PullClaimsFrontPocket.N`, and the tags in
   `crates/` follow.

   **Adversarial review** (`CONVENTIONS.md` §14): the specification diff against the
   ruling and step 1's answers. Does any pull with `limit <= 0` and no lease still reach
   a rule that creates a lease? Is every (lease, queued pocket, limit) combination
   answered by exactly one rule or one named refusal? Is `PullWithinLease` unchanged?
5. **The tests, red first.** Rewrite S031 and S032 in `crates/libpachinko/tests/queue/pull.rs`
   to the new behaviour: the whole snapshot is equal before and after the pull, the
   lease-id source is not drawn, the pocket stays `Queued`, a second consumer's pull
   then claims that pocket, and the answer is the one step 1 fixed. Keep a pinned pull
   inside a lease at limits 0, a negative number and `i64::MIN` that extends the lease
   and hands nothing. Change the last line of S022's test to learn the front pocket
   without a zero-limit claim. Update the walk's model and its labels. Rewrite S031 over
   the wire. Show each changed test failing against the unchanged code and quote the
   failures.
6. **The code.** Use the `rust-change` skill. The library first, then the service, in
   one commit or in commits that each leave `just check` green. The limit is checked
   before a lease id is drawn and before anything is written. Run `just fmt-check`,
   `just clippy`, `just test`, `just coverage`, `just doc`, `just effects` and
   `just semver` as the change needs them.
7. **The double**, if the base holds it: the claim guard, the Pull table's answer for
   the gap, S031, S032, S022's last line, `PullGuardsTest` and the docstrings, with
   `just python-double` green. Then `double/SPEC-NOTES.md`: finding 11 and N19 say the
   ruling has landed and what the pull answers; N14 says which Pull refusal is now
   reachable and which answer, if any, is still met only on a hand-built state; N15's
   flowchart and the `unreachable-answers` figure's text are corrected where they say a
   Pull row always holds. Cite notes by N-id and finding number.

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
   Here that is the claim's guard, the answer T43 decided for the gap, and
   the `OldestFirst` property. In this order: edit the model; re-cut each mutant patch
   under `quint/mutants/` that the edit breaks, keeping its mutation and the property it
   names, and list each in the hand-back; if `quint/traces/` exists, run
   `just quint-traces` to regenerate it, changing `scripts/quint-traces.py` where a
   witness changes, and keep each replay that exists green, the Rust test under
   `crates/libpachinko/tests/queue/walk/` in `just test` and
   `double/tests/test_replay.py` in `just python-double`, where a field or a step the
   model gained is either mapped or added to that replay's own list of what it does not
   compare, with the ticket that will map it, and a step only with the maintainer's
   answer on which ticket that is; then run `just check-quint`, and
   `just verify-quint` if the recipe exists. The fixtures come before the two gates
   because both fail on a model whose hash the fixtures do not record. Where the
   model's header lists the behaviour under "Not yet modelled", change nothing there
   and say so in the hand-back.

   **Stop and ask, and decide it before this ticket's first edit, not at this step,**
   in any of three cases. One: the base holds `quint/pachinko.qnt` and the model has no
   pull at a positive limit yet, which its header says under "Not yet modelled",
   whatever the line's words, and which the pull limits of its instance show (-1 and 0
   only). Two: the base holds no `quint/pachinko.qnt` but holds
   `.scratch/quint-model/README.md`, and that file's index does not show its ticket
   QM05 as `done`. In both, the model's only claim, built or planned, is one at a limit
   that is not positive, which this ticket removes, and `PullClaimsFrontPocket` would be
   left with no witness there. Three: the base holds neither file. `main` cannot then
   say whether a Quint model of this specification is being built on another base,
   which that series allows, so the files' absence is not an answer: ask the
   maintainer, with step 1's questions, whether one is, and whether its pull at a
   positive limit has landed there, and go on only with the answer quoted in the
   hand-back. The maintainer decides whether this ticket waits or the series changes
   its plan. Run the checks in step 0, beside the baseline, and quote what they
   found.
8. **The handbook.** Use the `review-docs` skill for every page in Files touched. Rows
   S031 and S032 in `docs/reference/testing.md` carry their new titles and test names.
   `docs/reference/http-api.md` states the new answer in the route table and in each
   sentence on a limit of zero or less, and says what the lost-batch advice's
   `{"limit": 0}` pull answers once the lease has lapsed. Run `just check-docs`.
9. **Close.** Set `status: done` here and in `tickets/README.md`, and write the
   hand-back notes, each quoted output headed by its commit.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Can the
   gate pass while a zero-limit pull still claims, in the library, over HTTP or in the
   double? Does any page, doc comment or note still state the old behaviour? Then run
   `just check`.

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- T43's decision and the maintainer's answers at step 1 are quoted in the hand-back with
  their dates, and nothing before them chose an option.
- `PullClaimsFrontPocket` in `docs/specs/pachinko.allium` carries `requires: limit >= 1`,
  and the comment on `requires: pocket.status = queued` is unchanged.
- Every combination of (active lease or none, a pocket queued or none, limit at least 1
  or below 1) is answered by exactly one Pull rule or by the one refusal step 1 fixed,
  and the hand-back lists the six combinations with the rule or refusal for each.
- In the library and in the double, a pull with limit 0, with -1 and with the smallest
  64-bit integer, by a consumer with no lease and a pocket queued, leaves the snapshot
  equal, draws no lease id, and answers what step 1 fixed. Each is pinned by a tagged
  test that was red before the code changed, and the red output is quoted.
- After such a pull by one consumer, another consumer's pull with a positive limit
  claims the pocket and is handed its oldest records.
- Inside a held lease, a pull with each of those three limits extends the lease to
  `now + lease_ttl`, hands nothing and answers an empty batch naming the same lease, in
  the library and in the double.
- Over HTTP, a pull with `{"limit": 0}` by a consumer with no lease answers the status
  and body step 1 fixed, and the lease read then answers 204.
- The invariant walk's model predicts the new answer, and the walk is required to reach
  it.
- Rows S031 and S032 of `docs/reference/testing.md` name tests that exist, each scenario
  id is tagged once per suite as before, and the catalog's counts match.
- No doc comment, page, docstring or note says that a limit of zero or less claims a
  pocket, or that one of the Pull rules always holds. N14, N19, finding 11, N15's
  flowchart and the `unreachable-answers` figure's text in `double/SPEC-NOTES.md` say
  what is now true.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module.
- Every new or changed public item keeps invariant 3 and has a doctest; `just coverage`
  reports at or above 90%; `just effects` passes; the `just semver` report is quoted;
  both Unreleased sections of `CHANGELOG.md` record the change.
- If T39 merged first, the hand-back states which of its texts were re-read and that
  S001 to S093 other than S022, S031 and S032 pass with their tests unchanged.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on `rg`'s status 1, never on an error, and
follows a positive control over the same files. At step 0, before any edit, the two
stale-text searches are run once and must match: that shows they can. Add `double` to
the trees searched if the base holds it. Finished tickets under `tickets/` are not
searched. The stale-text search matches the words "zero-limit pull claims" in any
spelling, so a new title or test name that keeps those three words in a row, such as
one ending "claims no pocket", fails it: word the new names otherwise, or narrow the
pattern and say so in the hand-back.

The block below runs each search's positive control itself, on the base tree `6778e9b`.
Each check prints `exit 0` or `FAILED`. The block counts the failures, and its last line
exits non-zero if any check failed (T46-3 review). A ticket that renumbers T46's
scenarios updates the `tag` rows, which pin each id to its test by name.

```bash
set -o pipefail
fail=0
# ok LABEL STATUS: a command that must exit 0
ok() { if [ "$2" -eq 0 ]; then echo "$1: exit 0"; else echo "$1: exit $2, FAILED"; fail=$((fail + 1)); fi; }
# want LABEL STATUS GOT WANT: a read that must exit 0 and print exactly WANT
want() { if [ "$2" -eq 0 ] && [ "$3" = "$4" ]; then echo "$1: ${3:-empty}, exit 0"; else echo "$1: ${3:-empty} (exit $2, want ${4:-empty}), FAILED"; fail=$((fail + 1)); fi; }
# some LABEL STATUS N: a positive control that must exit 0 and count at least one match
some() { if [ "$2" -eq 0 ] && [ "${3:-0}" -gt 0 ]; then echo "$1: $3, exit 0"; else echo "$1: ${3:-none} (exit $2), FAILED"; fail=$((fail + 1)); fi; }
# none LABEL STATUS: an rg search that must match nothing (rg exits 1; 2 is an error)
none() { if [ "$2" -eq 1 ]; then echo "$1: no match, exit 0"; else echo "$1: rg exit $2, FAILED"; fail=$((fail + 1)); fi; }
# total: sum rg -c's per-file counts; with pipefail an rg error still fails the read
total() { awk -F: '{s+=$NF} END {print s+0}'; }
spec=docs/specs/pachinko.allium
rule() { awk -v r="rule $1 {" '$0 == r {on=1} on {print} on && /^}$/ {exit}' "$spec"; }
just check-specs; ok "check-specs" $?
just analyse-specs; ok "analyse-specs" $?
# the new guard sits once in each of PullClaimsFrontPocket and PullFindsNoPocket, the complementary one once in PullClaimsNothing, and two rules carry limit >= 1
for r in PullClaimsFrontPocket PullFindsNoPocket; do
  n=$(rule "$r" | rg -c '^    requires: limit >= 1$'); want "$r limit >= 1" $? "$n" 1
done
n=$(rule PullClaimsNothing | rg -c '^    requires: limit < 1$'); want "PullClaimsNothing limit < 1" $? "$n" 1
n=$(rg -c '^    requires: limit >= 1$' "$spec"); want "module limit >= 1" $? "$n" 2
# the four Pull rules and the Consuming surface's provides name one Pull form (T46-2 B08, T46-3 B2-02)
forms=$(for r in PullWithinLease PullClaimsFrontPocket PullFindsNoPocket PullClaimsNothing; do rule "$r" | sed -n 's/^    when: \(Pull(.*)\)$/\1/p'; done
  awk '/^surface Consuming \{/,/^}$/' "$spec" | sed -n 's/^        \(Pull(.*)\)$/\1/p' | sed 's/party\.id/consumer/'); s=$?
lines=$(printf '%s\n' "$forms" | wc -l | tr -d ' ')
distinct=$(printf '%s\n' "$forms" | sort -u | wc -l | tr -d ' ')
want "Pull forms in the four rules and Consuming" "$s" "$lines lines, $distinct form" "5 lines, 1 form"
# the old promise is gone from the module, read beside a positive control on the same file
n=$(rg -c '@guarantee OldestFirst' "$spec"); want "OldestFirst guarantee" $? "$n" 1
rg -n -U 'not positive\s+(--\s+)?yields an empty batch' "$spec"; none "no empty-batch promise" $?
# no text says a limit below 1 claims a pocket, and none counts three Pull rules; each search first matches the base tree
stale='zero(\s|//[/!]?)+or(\s|//[/!]?)+less(\s|//[/!]?)+claims|zero.limit(\s|_)pull(\s|_)claims|not[-\s#]+positive[-\s#]+(still[-\s#]+)?claims[-\s#]+a[-\s#]+pocket'
three='three(\s|#)+Pull(\s|#)+(rules|rows)|one(\s|#)+of(\s|#)+the(\s|#)+three(\s|#)+(Pull(\s|#)+rows(\s|#)+)?always'
base=$(mktemp -d) && git archive 6778e9b crates docs/reference docs/explanation docs/project README.md double | tar -x -C "$base"; ok "base tree 6778e9b read" $?
n=$(cd "$base" && rg -c -U -i "$stale" crates docs/reference docs/explanation docs/project README.md double | total); some "stale text at the base" $? "$n"
n=$(cd "$base" && rg -c -U -i "$three" double | total); some "three Pull rules at the base" $? "$n"
rm -rf "${base:?}"
rg -n -U -i "$stale" crates docs/reference docs/explanation docs/project README.md double; none "no stale text" $?
rg -n -U -i "$three" double; none "no count of three Pull rules" $?
# tag SUITE ID DIR TEST: ID is tagged once in DIR, on the line over TEST and its obligations
tag() {
  n=$(rg -c "^ *(//|#) scenario: $2\$" "$3" | total); want "$1 $2 tagged once" $? "$n" 1
  n=$(rg -U -c "^ *(//|#) scenario: $2\n(// obligation: .*\n|#\[test\]\n)*( *def | *fn )$4\(" "$3" | total); want "$1 $2 on $4" $? "$n" 1
}
tag library S031 crates/libpachinko/tests a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued
tag library S032 crates/libpachinko/tests a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed
tag library S110 crates/libpachinko/tests a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued
tag library S111 crates/libpachinko/tests a_pull_with_limit_below_one_inside_a_held_lease_extends_the_lease_with_an_empty_batch
tag double S031 double/tests test_a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued
tag double S032 double/tests test_a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed
tag double S110 double/tests test_a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued
tag double S111 double/tests test_a_pull_with_limit_below_one_inside_a_held_lease_extends_the_lease_with_an_empty_batch
tag wire S031 crates/pachinko/tests limit_zero_no_lease
just plan-spec pachinko; ok "plan-spec pachinko" $?
just test; ok "test" $?
just coverage; ok "coverage" $?
just effects; ok "effects" $?
just semver; ok "semver" $?
just python-double; ok "python-double" $?
just test-loadgen; ok "test-loadgen" $?
just check; ok "check" $?
st=$(git status --short); want "git status --short" $? "$st" ""
echo "checks failed: $fail"
[ "$fail" -eq 0 ]
```

## Open points

- What a pull with `limit <= 0` and no lease answers, its name, its place in the check
  order and its wire form: T43's decision, read at step 1. This ticket assumes none of
  them.
- Whether the same pull with no pocket queued is refused too or keeps
  `NoPocketAvailable`: the ruling does not say; step 1 asks if T43's decision does not.
- The new titles of S031 and S032, and whether the pull inside a lease at a limit below
  1 gets a row of its own: suggested above, confirmed at step 1.
- Whether the double moves in this ticket depends on the base step 1 names.
- Who owns `double/diagrams/unreachable-answers.svg` and how it is redrawn: step 3
  finds out. If no script draws it and the text must change, the hand-back says how it
  was edited.
- The order of T39 and T46 is not fixed. The second to land re-reads the first.

## Hand-back notes

### Baseline

The base is `origin/quint-spec`, not `main`. The maintainer's words, 2026-12-10, in the
setup of this ticket's session: "created from `origin/quint-spec` at `6778e9b`. That is
the base: where the ticket or CONVENTIONS.md says `main`, read `quint-spec`."
`origin/main` (`611a86e`) does not hold `tickets/T43-caller-contract.md`;
`origin/quint-spec` at `6778e9b` holds it with `status: done`.

At `6778e9b` (base `origin/quint-spec`), before any edit, by the manager:
`just initialize` exit 0 (with `PATH="$HOME/.cargo/bin:$PATH"`, since pixi's cargo came
first), then `just check`:

```text
All checks passed and the worktree is unchanged.
```

The step 0 positive controls at `6778e9b`: the stale-text search matched seven lines
(exit 0: `testing.md:236`, `http-api.md:36-37`, `test_pull.py:318`, `http.rs:295`,
`actor.rs:71`, `pull.rs:135`), and the stale-count search (Verification, as revised below)
matched `double/pachinko_double/pull.py:14`, `double/pachinko_double/refusals.py:38`,
`double/SPEC-NOTES.md:740` and `double/diagrams/unreachable-answers.svg:3` (exit 0). `just plan-spec pachinko` exit 0,
239 obligations (corrected from 241 at the T46-1 triage), kept by the manager for step 4's comparison.

Step 7's three Quint cases, checked at `6778e9b`: none holds. `quint/pachinko.qnt` exists,
its instance has `pullLimits = Set(-1, 0, 1, 2, 3)`, and "Not yet modelled" has no line
for a pull at a positive limit. `quint/traces/` and the two replays do not exist. The
model therefore moves in this ticket.

### T43's decision and the maintainer's answers (step 1)

T43 is `status: done`. Its decision is `docs/decisions/0025-caller-contract.md` (accepted,
ruled 2026-12-07), at `6778e9b`. "The answer `tickets/T46-no-claim-without-records.md`
waits on" says:

> A pull with a limit below 1 by a consumer with no lease answers
> `NothingClaimed(consumer)`. [...] A rule with an answer of its own. The answer is
> `NothingClaimed`, a successful outcome and not a refusal. The name of the rule is not
> ruled; the draft calls it `PullClaimsNothing`. [...] The answer is the same whether or
> not a pocket is queued, and `PullFindsNoPocket` gains `requires: limit >= 1`. [...]
> After "the consumer holds an active lease" and before any pocket is looked at. The
> unknown-consumer check stays first while joining exists. [...] The wire form. 200
> `{"outcome": "nothing_claimed"}`.

The same section lists three things this ticket's text lacked ("its owner's to add"):
the second guard on `PullFindsNoPocket`, a test and row for the pull with nothing queued,
and `loadgen/`. Its draft of the Pull rules is under "The specification text, drafted";
step 4 lands that form. Joining is gone (T45, decision 0027), so there is no
unknown-consumer check. `NothingClaimed` lands with the drafted list, `consumer` only. T51's Q3 answer
(Reading B, 2026-12-10, `tickets/T51-answers.md`) keeps it so, so nothing needs
aligning.

The maintainer's answers, 2026-12-10, each the recommended option, after an advice read
by Neon (`gemini-4-neon-high`) on intent already encoded:

1. **The rule's name:** "PullClaimsNothing (Recommended)".
2. **Decision 0025's three additions:** "All three here (Recommended)": `requires:
   limit >= 1` on `PullFindsNoPocket` as well as `PullClaimsFrontPocket`; a test and a
   catalog row for a pull below 1 with no lease and nothing queued, which answers
   `NothingClaimed`; and `loadgen/`: the probe's two pulls (`poll_for_probe` and `drain`
   in `loadgen/src/probe.rs`) go to limit 1, and `Client::pull` in
   `loadgen/src/client.rs` accepts `nothing_claimed` (an error to a caller that sent a
   positive limit). Files touched gains those paths and the double's
   `__init__.py` and `test_coverage.py`.
3. **Catalog rows:** "Neon's four rows (Recommended)":
   - S031 "A pull with limit 0 and no lease answers NothingClaimed and leaves the pocket
     queued" (`edge, wire, decision:0025`);
   - S032 "A pull with a negative limit (-1 or i64::MIN) and no lease answers
     NothingClaimed" (`edge, decision:0025`);
   - S108 "A pull with a limit below 1 and no lease answers NothingClaimed with no pocket
     queued" (`edge, decision:0025`);
   - S109 "A pull with limit 0, -1 or i64::MIN inside a held lease extends the lease with
     an empty batch" (`edge, decision:0025`).

   S108 and S109 are the next free ids at `6778e9b`; if T47, T48 or T51 lands first and
   takes them, the second to land renumbers. Test names avoid the stale-text pattern.
4. **The Quint model's mutants:** "Two new mutants (Recommended)": a pull below 1 with no
   lease claims the front pocket (the old behaviour, `limit >= 1` dropped from
   `guard_PullClaimsFrontPocket`), and `PullClaimsNothing` answering `NoPocketAvailable`.
   If the edited model no longer fits `pachinko_walk max-steps=5` or the ten shards in
   `quint/verify.txt`, that is a Stop for the maintainer.
5. **"One Pull rule always holds":** "Keep the claim, say four (Recommended)". The ticket
   assumed T43 might rule a refusal, which would make that claim false. It ruled a fourth
   rule: the four guards are disjoint and cover every state, so one always holds and
   `PullRefused` is still met only on a hand-built state. N14, N15's flowchart, the
   `unreachable-answers` figure, the `pull.py` and `refusals.py` docstrings and
   `PullGuardsTest` say four Pull rules where they said three. Context's bullets and the
   acceptance bullet that call the claim false are read under this answer, and the
   Verification search for "always holds" is replaced by the search for the stale count.

The advice page the maintainer ruled from: `https://claude.ai/artifact/1KotoU1ai8Eg6w7yYP9ToT`
(private).

### The merged state (step 2)

Checked against base `origin/quint-spec` at `6778e9b`:

- **T43 (`docs/decisions/0025-caller-contract.md`, accepted, ruled 2026-12-07):** settled
  the Pull gap as `PullClaimsNothing` answering `NothingClaimed(consumer)` (HTTP 200
  `{"outcome": "nothing_claimed"}`), with `requires: limit >= 1` on both
  `PullClaimsFrontPocket` and `PullFindsNoPocket`, and flagged `loadgen/` and the
  no-pocket-queued scenario (`S108`).
- **T45 (`docs/decisions/0027-no-joining.md`):** dropped joining (`Publisher`,
  `PublisherJoins`, `ConsumerJoins`, `PullError::UnknownConsumer`), retired `S009` and
  `S010`, and added `S094` to `S097`. `PullClaimsNothing` therefore sits directly after
  the active-lease check and before any pocket lookup.
- **T41, T42, T55 (`docs/decisions/0026-clock-model-and-tick-order.md`):** added
  `Queue.latest`, `at = max(now, queue.latest)` and `Timekeeping` (`Tick`), and ruled
  that refusals and clock-free rules leave `queue.latest` alone; added `S098` to `S103`.
  `PullClaimsNothing` reads no clock and leaves `queue.latest` unchanged.
- **T50 (`tickets/T50-lease-id.md`, decision 0025):** added `Lease.id`,
  `Queue.last_lease_id`, `new_lease_id(at, queue.last_lease_id)`, the fourth `requires`
  on `PullClaimsFrontPocket` (`lease_id > queue.last_lease_id`, tagged
  `rule-failure.PullClaimsFrontPocket.4`), and `lease_id` on `LeaseView`; added `S104`
  to `S107`, bringing the catalog to 105 scenarios with `S108` and `S109` next free.
- **T54:** request body types carry `#[serde(deny_unknown_fields)]` (`PullBody` already
  carries it; T46 adds no request body type).
- **T39, T47, T48, T51, T52:** not merged on `origin/quint-spec` at `6778e9b`.
- **Figures (`double/diagrams/unreachable-answers.svg` and
  `double/diagrams/findings-notes.svg`):** no script generates `double/diagrams/*.svg`
  (`scripts/diagrams.py` writes only under `docs/decisions/`). Both SVGs were edited by
  hand and validated with `xml.etree.ElementTree.parse`.

### The specification

Landed in `5ea8d3b` (`docs/specs/pachinko.allium`), revised under spec review T46-1,
followed by the Quint model in `45d339a`:

- Added `requires: limit >= 1` as the second `requires` of `PullClaimsFrontPocket`
  (with a real-guard comment above it, leaving the restatement comment on
  `requires: pocket.status = queued` untouched) and of `PullFindsNoPocket`.
- Added `rule PullClaimsNothing` (`when: Pull(consumer, limit)`,
  `requires: not exists Lease{consumer: consumer, status: active}`,
  `requires: limit < 1`, `ensures: NothingClaimed(consumer: consumer)`), reading no clock
  and drawing no lease id.
- Extended the comment above `PullWithinLease` to explain that only a pull inside a held
  lease answers an empty batch for a limit below 1 (citing the 2026-11-24, 2026-12-07 and
  2026-12-10 rulings), updated the Clock comment ("A pull's rule emits its answer"), and
  reworded `@guarantee OldestFirst`.
- Manager checks at `5ea8d3b`: `just check-specs` exit 0, `just analyse-specs` exit 0
  (no diagnostics, no findings), `just plan-spec pachinko` exit 0, 239 to 244 obligations
  (corrected from 241 to 246 at the T46-1 triage):
  - Renumbered tags in `crates/` (highest down):
    - `rule-failure.PullClaimsFrontPocket.4` -> `.5` (`crates/libpachinko/tests/queue/pull.rs`, `S105`)
    - `rule-failure.PullClaimsFrontPocket.3` -> `.4` (`crates/libpachinko/tests/queue/pull.rs`, restatement note)
    - `rule-failure.PullClaimsFrontPocket.2` -> `.3` (`crates/libpachinko/tests/queue/pull.rs`, `S033`; `crates/libpachinko/tests/queue/expiry.rs`, `S034`)
    - `rule-failure.PullFindsNoPocket.2` -> `.3` (`crates/libpachinko/tests/queue/pull.rs`, `S039`)
    - `crates/pachinko/tests/http.rs`: `S031` wire moved from `rule-success.PullClaimsFrontPocket` to `rule-success.PullClaimsNothing`; `rule-success.PullClaimsFrontPocket` added to `S028` (`limit_pages`)
  - New tags in `crates/`:
    - `rule-failure.PullClaimsFrontPocket.2` on `S031` and `S032` (`crates/libpachinko/tests/queue/pull.rs`)
    - `rule-failure.PullFindsNoPocket.2` on `S110` (`S108` before the closing merge) (`crates/libpachinko/tests/queue/pull.rs`)
    - `rule-success.PullClaimsNothing` on `S031`, `S032` and `S110` (`crates/libpachinko/tests/queue/pull.rs`) and `S031` wire (`crates/pachinko/tests/http.rs`)
    - `rule-failure.PullClaimsNothing.1` on `S111` (`S109` before the closing merge) (`crates/libpachinko/tests/queue/pull.rs`)
    - `rule-failure.PullClaimsNothing.2` on `S033` (`crates/libpachinko/tests/queue/pull.rs`)

Every combination of `(active lease, queued pocket, limit)` is answered by exactly one
Pull rule:

| Active lease for consumer | Queued pocket exists | `limit` | Rule | Answer |
| --- | --- | --- | --- | --- |
| Yes | Yes | `>= 1` | `PullWithinLease` | `Batch` (up to `min(limit, max_pull_batch)` records) |
| Yes | Yes | `< 1` | `PullWithinLease` | `Batch` (empty, lease extended) |
| Yes | No | `>= 1` | `PullWithinLease` | `Batch` (up to `min(limit, max_pull_batch)` records from held pocket) |
| Yes | No | `< 1` | `PullWithinLease` | `Batch` (empty, lease extended) |
| No | Yes | `>= 1` | `PullClaimsFrontPocket` | `Batch` (new lease on front pocket) |
| No | Yes | `< 1` | `PullClaimsNothing` | `NothingClaimed(consumer)` (no lease, no clock read, no id drawn) |
| No | No | `>= 1` | `PullFindsNoPocket` | `NoPocketAvailable(consumer)` |
| No | No | `< 1` | `PullClaimsNothing` | `NothingClaimed(consumer)` (no lease, no clock read, no id drawn) |

Quint model at `45d339a`:

- Updated `quint/pachinko.qnt` to 11 rules, 40 properties, 11 witnesses and 23 mutants:
  added `PullClaimsNothing`, `NothingClaimed`, `guard_PullClaimsNothing`,
  `effect_PullClaimsNothing`, `witness_PullClaimsNothing`, `limit >= 1` on
  `guard_PullClaimsFrontPocket` and `guard_PullFindsNoPocket`, and updated
  `LeaseHolderPullsWithinLease`, `pullFiredOneRule`, `everyIdAnsweredByOneRule`
  (`Set(0, 1)`) and `OldestFirst`.
- Re-cut `quint/mutants/qm03-claim-ignores-held-lease.patch` (kept mutation and
  `# property: OneActiveLeasePerConsumer`).
- Added `quint/mutants/t46-pull-below-one-claims-pocket.patch` (`# property: OldestFirst`)
  and `quint/mutants/t46-pull-claims-nothing-answers-no-pocket.patch`
  (`# property: effect_PullClaimsNothing`).
- Manager check at `45d339a`: `just check-quint` exit 0. `just verify-quint` passed
  there; its receipt is quoted under "Verification output".

### Red tests

The original reds, as their setup was incompletely recorded. They ran in the builder's
clone on top of `45d339a`, before any behaviour change in `crates/libpachinko/src/`,
`crates/pachinko/src/` or `double/pachinko_double/`. The updated tests alone could not
compile or import there: `45d339a` has neither
`PullOutcome::NothingClaimed` nor the double's `NothingClaimed`
(`git grep -c NothingClaimed 45d339a -- crates double/pachinko_double` exits 1). The real
input was the updated tests plus the answer type they name, whose form was not recorded
at the time (T46-2 B02). The Rust S032 run stops at its first failing limit, `-1`, and in
the Python S032 run the `-1` pull leased `c1`'s pocket, so the `-(2**63)` subtest did not
meet the no-lease case. The reds under "Reds by reverting the guard (T46-2 review)" below
supply both. They are separate, retrospective evidence. The acceptance criterion's "red
before the code changed" rests on the original runs above, as recorded (T46-3 R2-C05,
B2-09).

Rust library (`cargo test --no-fail-fast --all-features --locked -p libpachinko --test queue`,
exit 101, 4 failures):

```text
---- pull::a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued stdout ----
thread 'pull::a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued' panicked at crates/libpachinko/tests/queue/pull.rs:148:5:
assertion `left == right` failed
  left: Ok(Batch { lease: LeaseId(1208986794819879359602030018560), pocket_key: PocketKey("pk"), expires_at: Timestamp(1001050), records: [] })
 right: Ok(NothingClaimed)

---- pull::a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed stdout ----
thread 'pull::a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed' panicked at crates/libpachinko/tests/queue/pull.rs:183:9:
assertion `left == right` failed: limit -1
  left: Ok(Batch { lease: LeaseId(1208986794819879359602030018560), pocket_key: PocketKey("pk"), expires_at: Timestamp(1001050), records: [] })
 right: Ok(NothingClaimed)

---- pull::a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued stdout ----
thread 'pull::a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued' panicked at crates/libpachinko/tests/queue/pull.rs:217:9:
assertion `left == right` failed: empty queue, limit 0
  left: Ok(NoPocketAvailable)
 right: Ok(NothingClaimed)

---- invariants::every_invariant_holds_after_every_step_of_any_walk stdout ----
thread 'invariants::every_invariant_holds_after_every_step_of_any_walk' panicked at crates/libpachinko/tests/queue/walk.rs:384:5:
assertion `left == right` failed: pull
  left: Ok(NoPocketAvailable)
 right: Ok(NothingClaimed)
minimal failing input: steps = [Pull { consumer: 0, limit: 0 }]
```

Rust service (`cargo test --no-fail-fast --all-features --locked -p pachinko --test http -- a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_over_http`,
exit 101, 1 failure):

```text
---- a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_over_http stdout ----
thread 'a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_over_http' panicked at crates/pachinko/tests/http.rs:284:5:
assertion `left == right` failed
  left: (200, Object {"expires_at": Number(1796972793439), "lease_id": String("01a263e8-3a7f-740b-ab35-cd927c9a2a00"), "outcome": String("batch"), "pocket_key": String("pk"), "records": Array []})
 right: (200, Object {"outcome": String("nothing_claimed")})
```

Python double (`python3 -B -m unittest -v ...` on `double/tests/test_pull.py`, exit 1,
11 failures across 4 tests):

```text
FAIL: test_a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued (S031)
AssertionError: Batch(consumer='c1', lease=..., records=()) != NothingClaimed(consumer='c1')

FAIL: test_a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed (S032, limit=-1 and limit=-9223372036854775808)
AssertionError: Batch(consumer='c1', lease=..., records=()) != NothingClaimed(consumer='c1')

FAIL: test_a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued (S108, 6 subtests: queued=False and leased=True at 0, -1, -(2**63))
AssertionError: NoPocketAvailable(consumer='c1') != NothingClaimed(consumer='c1')

FAIL: test_exactly_one_guard_holds_and_it_is_the_expected_rule (PullGuardsTest)
AssertionError: Lists differ: ['PullFindsNoPocket'] != ['PullClaimsNothing']
```

#### Reds by reverting the guard (T46-2 review)

These were produced at the T46-2 review by reverting the guard, not before the code
changed. They show that the final tests fail against the old behaviour.

Python double: at `354a88b` with uncommitted changes (the T46-2 fixes, which make each
S032 subtest build its own queue and assert `clock.reads`), in a scratch copy of
`double/` and `docs/` with the double's three Pull guards reverted
(`_pull_claims_front_pocket_guard` and `_pull_finds_no_pocket_guard` lose `limit >= 1`,
`_pull_claims_nothing_guard` returns `False`). `python -B -m unittest -v tests.test_pull`
on pixi's Python 3.14.10, exit 1, `FAILED (failures=10)`:

```text
FAIL: test_a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued (queued=False, limit=0)
AssertionError: NoPocketAvailable(consumer='c1') != NothingClaimed(consumer='c1')
FAIL: ... (queued=False, limit=-1)
AssertionError: NoPocketAvailable(consumer='c1') != NothingClaimed(consumer='c1')
FAIL: ... (queued=False, limit=-9223372036854775808)
AssertionError: NoPocketAvailable(consumer='c1') != NothingClaimed(consumer='c1')
FAIL: ... (leased=True, limit=0)
AssertionError: NoPocketAvailable(consumer='c2') != NothingClaimed(consumer='c2')
FAIL: ... (leased=True, limit=-1)
AssertionError: NoPocketAvailable(consumer='c2') != NothingClaimed(consumer='c2')
FAIL: ... (leased=True, limit=-9223372036854775808)
AssertionError: NoPocketAvailable(consumer='c2') != NothingClaimed(consumer='c2')
FAIL: test_a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed (limit=-1)
AssertionError: Batch(consumer='c1', lease=12089867948198[38 chars]s=()) != NothingClaimed(consumer='c1')
FAIL: test_a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed (limit=-9223372036854775808)
AssertionError: Batch(consumer='c1', lease=12089867948198[38 chars]s=()) != NothingClaimed(consumer='c1')
FAIL: test_a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued
AssertionError: Batch(consumer='c1', lease=12089867948198[38 chars]s=()) != NothingClaimed(consumer='c1')
FAIL: test_exactly_one_guard_holds_and_it_is_the_expected_rule
AssertionError: Lists differ: ['PullFindsNoPocket'] != ['PullClaimsNothing']
```

The same fixed tests with the guards in place: the whole double suite, 308 tests, `OK`.

Rust library, S032 at `i64::MIN`: run by the manager, with
`None if limit < 1 => Ok(PullOutcome::NothingClaimed),` deleted from
`crates/libpachinko/src/queue/pull.rs` and S032's loop narrowed to `[i64::MIN]`, both
reverted afterwards (exit 101).

At 354a88b with uncommitted changes (guard reverted):

```text
running 1 test
test pull::a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed ... FAILED
failures:
---- pull::a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed stdout ----
thread 'pull::a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed' (690834577) panicked at crates/libpachinko/tests/queue/pull.rs:193:9:
assertion `left == right` failed: limit -9223372036854775808
  left: Ok(Batch { lease: LeaseId(1208986794819879359602030018560), pocket_key: PocketKey("pk"), expires_at: Timestamp(1001050), records: [] })
 right: Ok(NothingClaimed)
failures:
    pull::a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed
test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 137 filtered out; finished in 0.00s
error: test failed, to rerun pass `-p libpachinko --test queue`
error: 1 target failed:
    `-p libpachinko --test queue`
exit 101
```

#### Changes beyond the ruled rows (T46-2 review)

- S033's title became "A pull with a positive limit, no active lease and no queued pocket
  returns `NoPocketAvailable`, not an error". The old title was false for a limit below 1,
  which S110 covers, and for a lease holder, which S035 covers (the lease condition was
  added at the T46-3 review). The test names are unchanged. This keeps an existing title
  true and does not change a ruled title.
- S033 no longer carries `rule-failure.PullFindsNoPocket.1`. The mistag predated T46
  (`6778e9b`), because neither of S033's pulls is by a lease holder; S035
  (`crates/libpachinko/tests/queue/lease.rs`) keeps the obligation.
- A negative limit over the wire is pinned by an untagged driver,
  `a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed_over_http`.
  S032's ruled tags stay `edge, decision:0025`.
- Three review edits fell outside the Files touched list as it stood at `b994491`:
  `docs/explanation/prior-art.md`, `docs/how-to/work-with-the-specs.md` and decision
  0022's T46 note. Their rows were added at the T46-2 review. The maintainer ruled on
  them on 2026-12-11: "Keep them in T46 (Recommended)". So they are authorised in this
  ticket as of 2026-12-11 (T46-3 R2-C06).

### The closing merge (2026-12-11)

T51 merged into `quint-spec` first (`2df967e`, pull request 93). Its manager asked T46,
T47 and T48 each to merge `quint-spec`, rerun their gates with `just verify-quint`, and
update the lines T51 moved in `docs/specs/pachinko.allium` and `quint/pachinko.qnt`. The
manager merged `origin/quint-spec` at `2df967e` into this branch:

- `docs/specs/pachinko.allium` merged cleanly: T51's `expires_at` in the claim's `Batch`
  sits beside T46's guards and `PullClaimsNothing`, whose `NothingClaimed(consumer)` stays
  as drafted under T51's Reading B.
- `quint/pachinko.qnt`: the `Answer` type carries both T51's `Released` and T46's
  `NothingClaimed`, its comment names `NothingClaimed`, and `effect_PullClaimsFrontPocket`
  keeps T51's `expires_at` line without the empty-batch phrase T46 removed.
- T51 took S108 and S109, so T46's rows are renumbered to S110 and S111 in the catalog,
  in the Rust and Python tags, in `double/SPEC-NOTES.md`, in `CHANGELOG.md` and in
  Verification's `tag` rows; the catalog holds 109 scenarios and
  `double/tests/test_coverage.py` counts 109 scenarios and 32 rules.
- `loadgen/src/client.rs` keeps T46's `parse_pull` and T51's `ack_expires_at` and
  `release_matches`, with all three tests; the double's exports, `queue.py` imports,
  `test_interface.py` (11 names), README, notes and `findings-notes.svg` carry both
  tickets' answers. In the notes' rulings flowchart T51 keeps `r11` and T46 takes `r12`.

A Codex Sol review of the merge resolution (`gpt-6.2-sol`, read-only) found the two
tickets' changes intact and the renumbering complete, with seven low findings, all
valid and fixed after the merge: the double's answer table and the decision 0022 effect
list name both tickets' answers; the HTTP guide and both Unreleased sections say a first
pull claims a pocket only at a limit of 1 or more with one queued; T51's changelog line
and the double's catalog test name 109 scenarios; prior art says T51 has landed; the
`Batch` entries in the module's Vocabulary and in `docs/project/terminology.md` say a
pull that claims or holds a lease hands one back; and two hand-back cross-references.

The step 1 rulings above quote S108 and S109 as ruled; the ids moved under answer 3's own
rule ("the second to land renumbers"), and the titles are unchanged.

### Verification output

At `7b666a3` (after the closing merge with `quint-spec` at `2df967e` and the T46-4 fixes),
the Verification block run as a `bash` script from the worktree root by the manager (the
recipes' own output omitted; each check's line as it printed):

```text
check-specs: exit 0
analyse-specs: exit 0
PullClaimsFrontPocket limit >= 1: 1, exit 0
PullFindsNoPocket limit >= 1: 1, exit 0
PullClaimsNothing limit < 1: 1, exit 0
module limit >= 1: 2, exit 0
Pull forms in the four rules and Consuming: 5 lines, 1 form, exit 0
OldestFirst guarantee: 1, exit 0
no empty-batch promise: no match, exit 0
base tree 6778e9b read: exit 0
stale text at the base: 10, exit 0
three Pull rules at the base: 4, exit 0
no stale text: no match, exit 0
no count of three Pull rules: no match, exit 0
library S031 tagged once: 1, exit 0
library S031 on a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued: 1, exit 0
library S032 tagged once: 1, exit 0
library S032 on a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed: 1, exit 0
library S110 tagged once: 1, exit 0
library S110 on a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued: 1, exit 0
library S111 tagged once: 1, exit 0
library S111 on a_pull_with_limit_below_one_inside_a_held_lease_extends_the_lease_with_an_empty_batch: 1, exit 0
double S031 tagged once: 1, exit 0
double S031 on test_a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued: 1, exit 0
double S032 tagged once: 1, exit 0
double S032 on test_a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed: 1, exit 0
double S110 tagged once: 1, exit 0
double S110 on test_a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued: 1, exit 0
double S111 tagged once: 1, exit 0
double S111 on test_a_pull_with_limit_below_one_inside_a_held_lease_extends_the_lease_with_an_empty_batch: 1, exit 0
wire S031 tagged once: 1, exit 0
wire S031 on limit_zero_no_lease: 1, exit 0
plan-spec pachinko: exit 0
test: exit 0
coverage: exit 0
effects: exit 0
semver: exit 0
python-double: exit 0
test-loadgen: exit 0
check: exit 0
git status --short: empty, exit 0
checks failed: 0
block exit 0
```

From the recipes inside it: `just test` 320 tests run, 320 passed; `just coverage` TOTAL
98.99% lines (98.38% regions); `just semver` "202 checks: 202 pass, 58 skip" and "Summary no
semver update required"; `just python-double` 310 tests OK; `just test-loadgen` 17 passed;
`just check` ended with:

```text
All checks passed and the worktree is unchanged.
```

At `b797a4b`: `just verify-quint`, run by the manager, the last lines of its output:

```text
verify-quint: pachinko_walk: 40 properties hold for 5 steps, in 10 pass runs
verify-quint: quint: verified in 3588 s: 1 instance, 40 properties, 11 witnesses, 23 mutants, 45 runs, 1 receipt
verify-quint exit 0
```

`quint/` and `scripts/` are unchanged from `b797a4b` to `7b666a3`: `git diff --stat b797a4b
7b666a3 -- quint/ scripts/` prints nothing. Both mutants that T46 added were caught: `t46-pull-below-one-claims-pocket` by
`OldestFirst` and `t46-pull-claims-nothing-answers-no-pocket` by
`effect_PullClaimsNothing`. Before the merge, the block as it then stood, pinning S108
and S109, passed at `6355d0e`, and
`just verify-quint` at `45d339a` (40 properties, 11 witnesses, 23 mutants, 4019 s).

### Adversarial reviews

Reviewer: Codex with `-m gpt-6.2-sol` (Sol), in place of the model `CONVENTIONS.md` §14
prints, by the maintainer's instruction for this round; read-only, `codex exec -s
read-only`, both lenses run in parallel. Triage and the phase 3 fixes by a separate
Claude subagent (neither reviewer nor builder), as §14 asks of a ticket of size M. The
builder was Antigravity's remote agent on `gemini-4-neon-high`; the manager (Claude
Opus 5.5) ran the gates and reviews.

- **T46-1, step 4, the specification at `5ea8d3b`.** Reviewer: Codex, `gpt-6.2-sol`.
  Verdicts were kept in the manager's uncommitted scratch. Conformance found C01 to C04 and
  breakage found B01 to B03, plus one unnumbered point on `queue.latest`; none was high.
  All were valid except the Vocabulary half of C02, which is T51's (under "Handed back").
  The builder applied the fixes at `b994491`:
  - the real-guard comment on `requires: limit >= 1`;
  - the rule name's ruling date;
  - the Clock comment's "emits its answer";
  - the renumbered obligation tags and the five new ones;
  - the `queue.latest` assertions in S031, S032 and S108;
  - the corrected obligation count (239, not 241);
  - the per-rule guard probe in Verification.
- **T46-2, step 9, the whole diff at `b994491`.** Reviewer: Codex, `gpt-6.2-sol`.
  Verdicts were kept in the manager's uncommitted scratch, and the fixes are in `e17ea70`.
  - C01, B01 (high), valid: the double's new `latest` assertions raised `TypeError`. The
    builder fixed it at `354a88b` with a tick before the clock moves.
  - C02, valid (low): a negative limit had no wire test. An untagged wire driver was
    added, because S032's ruled tags stay `edge`.
  - C03, valid: N19's heading, its anchor and the flowchart's `0..N` edge described a
    claim that hands nothing.
  - C04, valid: the prior-art row and S033's title still described the old answer.
  - C05, valid in part: the how-to's counts and decision 0022's "neither other" were
    stale. Invalid: 0022's dated notes, which are history.
  - C06, valid: S038 was named where S039 is meant, and S033 carried a mistag that
    predated T46.
  - C07, valid: five paths were missing from Files touched. Their edits were needed, so
    the paths were added.
  - C08, valid: the base exception, the gate evidence and the `i64::MIN` red were
    missing.
  - B02, valid: the original reds could not be reproduced as stated. Reds made by
    reverting the guard were added, and S032 now builds one queue per limit.
  - B03, valid in part: the count checks printed a pass on a wrong count. Invalid at the
    time: the block's own exit status, because each exit was quoted. T46-3 R2-C01 later
    asked for that status too, and it was added.
  - B04, valid in part: the HTTP half was the same as C02. Invalid: a walk regression
    at `-2` only, since `0`, `-1` and `i64::MIN` are pinned and the walk predicts every
    outcome.
  - B05, valid in part: `clock.reads` assertions were added. Invalid: a read through the
    rule's view, which moves `latest` and fails the snapshot equality.
  - B06, valid in part: the drain check's lease release and a batch case in the parser
    test were added. Invalid: request-level loadgen tests, because the crate sends none
    by design.
  - B07, valid in part: N18 was fixed, and the terminology row was handed to T51.
    Invalid: the figure's "four" (as ruled), 0022's dated "three", and 0025's "three",
    which counts the no-lease rules.
  - B08 (high), valid: the T47 merge would leave `PullClaimsNothing` on the old trigger.
    A note for the second lander and the Verification trigger-form line were added.
  - B09, valid: a note on the S108 collisions with T48 and T51.
  - B10, valid: a note on the T51 conflicts and on Reading B.
- **T46-3, round 2, over `b994491..e17ea70`.** Reviewer: Codex, `gpt-6.2-sol`. Verdicts
  were kept in the manager's uncommitted scratch. Conformance found R2-C01 to R2-C08 and
  breakage found B2-01 to B2-10. None is high, so §14 owes no third round.
  - R2-C01 and B2-01 (medium), valid: a failed read could still print a pass, and the
    block ended 0. Each check now tests the read's status and the exact count, asserts
    an empty `git status --short`, and counts failures; the last line exits non-zero.
  - R2-C02 and B2-10 (medium/low), valid: the verification record was stale. It is now a
    placeholder for the final run plus the `45d339a` Quint receipt, and
    `just test-loadgen` joins the block.
  - R2-C03 and B2-03 (medium), valid: the T47 note now covers the double's `SPEC_WHEN`
    clock-trigger parser.
  - R2-C04 and B2-07 (low), valid: S033's title now names "no active lease".
  - R2-C05 and B2-09 (low), valid: the original reds are labelled as incompletely
    recorded and kept apart from the reds made by reverting the guard. The acceptance
    criterion's wording is unchanged.
  - R2-C06 (low), valid: the three edits outside the list are recorded as authorised.
    The maintainer ruled on 2026-12-11: "Keep them in T46 (Recommended)".
  - R2-C07 and B2-04 (medium), valid: the scenario checks now pin each id to its test by
    name, and the renumbering note covers those rows.
  - R2-C08 (low), valid: this record now gives each finding's verdict and reason.
  - B2-02 (medium), valid: the trigger-form line now also reads `Consuming`'s `provides`.
  - B2-05 (low), valid in part: the parser test checks `lease_id` and `pocket_key`, and
    `just test-loadgen` joins the block. Invalid: a request-level test of the drain's
    release, because loadgen's tests send no requests by design.
  - B2-06 (low), valid: the stale-text search also catches the claim without "still",
    and its positive control reads every searched tree at `6778e9b`.
  - B2-08 (low), valid: the T51 note lists the conflicts at T51's later tip `5f9a00c`.

- **T46-4, the closing merge at `66fa246`.** Reviewer: Codex, `gpt-6.2-sol`, one lens on
  the merge resolution (`ecfa0fc` and `2df967e` against `b797a4b`). Seven low findings,
  M01 to M07, each valid and fixed at `7b666a3` (listed under "The closing merge"). The
  manager applied them inline: none was rejected, and each is a sentence of
  documentation made true.

### Handed back

- Per spec review T46-1, the Vocabulary entry for `Batch` (`docs/specs/pachinko.allium`
  lines 65 to 66) is left to T51, and per T46-2 B07 so is the `Batch` row of
  `docs/project/terminology.md` ("What a pull hands back"), which T51 lists in its Files
  touched. Both should say that a pull outside a lease may answer `NoPocketAvailable`
  or `NothingClaimed` instead of a batch. T51 landed without that change, so T46 made
  it after the closing merge: both now say a batch is what a pull that claims or holds a
  lease hands back.
- **T47, for the second lander (T46-2 B08).** T47 (`ccdbba9`) moves `PullWithinLease`,
  `PullClaimsFrontPocket` and `PullFindsNoPocket` to `when: Pull(queue, consumer, limit)`,
  and the `Consuming` surface to `Pull(queue, party.id, limit)`. A merge with T46 is
  textually clean and leaves `PullClaimsNothing` on `when: Pull(consumer, limit)`. The
  pinned `allium check` and `allium analyse` both pass on that merge, so only
  Verification's trigger-form line sees it. Whichever lands second gives
  `PullClaimsNothing` T47's trigger form, and re-reads the Quint model's
  `PullClaimsNothing` action and T46's two mutants against T47's `init`. It also recounts
  the double's rules in `double/tests/test_coverage.py`, adding `StartDeployment`, and
  reruns T46's Verification. That line now also reads the `Consuming` surface's
  `provides` (T46-3 B2-02). In the same file, `SPEC_WHEN` accepts a clock trigger only as
  `<= now` or `<= max(now, queue.latest)`. T47's `LeaseLapses`, `SupersededRecordDecays`
  and `DeadLetterDecays` wait on `max(now, <entity>.pocket.queue.latest)`, and all three
  parse as no trigger. Widen the parser to that form, then rerun `just python-double`
  (T46-3 R2-C03, B2-03).
- **T48 and T51, for the second lander (T46-2 B09).** T48 (`23c0935`) takes S108 for an
  out-of-range rank, and T51 (`3a57b52`) takes S108 for a parked pocket's revival. T51
  landed first; its part is resolved at the closing merge ("The closing merge" above), and T46's rows are now
  S110 and S111.
  Whichever lands after another takes the catalog's next free ids, as step 1 answer 3
  rules. It updates its `// scenario:` and `# scenario:` tags and the counts in
  `docs/reference/testing.md` and `double/tests/test_coverage.py`. Merging
  `docs/reference/http-api.md` with T48, keep T46's sentence on a `limit` of zero or
  less: T48's paragraph still says such a limit claims a pocket. Then rerun the
  stale-text search. In `double/SPEC-NOTES.md`, N19's heading, renamed at the T46-2
  review, sits next to a T48 hunk: keep T46's heading and its index anchor at line 18.
  If T46's scenarios are the ones renumbered, update the ids in Verification's `tag` rows
  as well. Each row pins an id to its test by name, so a stale id fails there and is not
  miscounted (T46-3 R2-C07, B2-04).
- **T51, for the second lander (T46-2 B10).** T51 (`3a57b52`) conflicts with T46 in two
  places, and the merge keeps both sides of each. In `loadgen/src/client.rs`, T46's
  `parse_pull` and its `nothing_claimed` arm sit beside T51's `ack_expires_at` and
  `release_matches`. In `quint/pachinko.qnt`, T46's `NothingClaimed` answer constructor
  sits beside T51's `Released`. T51's release answer changes `Client::release`, which
  T46's drain check now calls to release a lease it claimed (T46-2 B06). Against T51's
  later tip `5f9a00c`, `git merge-tree` also conflicts in several more files:
  `CHANGELOG.md`, `docs/reference/testing.md`, `double/README.md`,
  `double/SPEC-NOTES.md`, `double/diagrams/findings-notes.svg`,
  `double/pachinko_double/__init__.py`, `double/pachinko_double/queue.py`,
  `double/tests/test_coverage.py` and `double/tests/test_interface.py`. Keep both sides
  there too, `NothingClaimed`'s export and imports among them. In `double/README.md`, the
  merged sentence on what each action returns must list `NothingClaimed` among a pull's
  answers. T51's version lists only `Batch` and `NoPocketAvailable` (T46-3 B2-08).
