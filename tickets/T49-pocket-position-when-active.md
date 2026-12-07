---
id: T49
title: "Scope Pocket.position to queued and leased pockets across the specification, Quint model, library, double, and handbook (decision 0023, ruled)"
status: todo
depends_on: [T40]
parallel_with: []
branch: ticket/t49-pocket-position-when-active
estimated_size: M
---

# T49: Scope `Pocket.position` to queued and leased pockets across the specification, Quint model, library, double, and handbook (decision 0023, ruled)

## Context

In `docs/specs/pachinko.allium`, `entity Pocket` declares an unconditional
`position: Integer` allotted from `Queue.next_position` (shared with records). Only
`PullClaimsFrontPocket` reads a pocket's position (`min_by(free, p => p.position)` over
`status = queued`). A leased pocket keeps its position so `LeaseExpiryKeepsPocketAtFront`
can restore its place on a lapse below `config.max_consecutive_expiries`, whereas an idle
or parked pocket retains a stale position that no rule reads and revival overwrites.

Finding 12 of `double/SPEC-NOTES.md` (note `N27`, scenario `S055`) asked whether an idle
pocket's position means anything. On 2026-11-24 the maintainer widened the question to
whether `position` belongs on `Pocket` at all or on `Queue`, explored under
`tickets/T40-pocket-order-model.md` and recorded in `docs/decisions/0023-pocket-order.md`.
This ticket lands the maintainer's rulings from 2026-12-05 and 2026-12-06: specification
first, Quint model in the same change, then the Rust library and inspection seam, the
Python double and `double/SPEC-NOTES.md`, and the catalog and handbook.

Nothing in this ticket re-opens a ruling. A finding that a ruling is wrong goes to the
maintainer as a question, never into a fix.

### The rulings (2026-12-04, 2026-12-05, and 2026-12-06, `docs/decisions/0023-pocket-order.md`)

All points were ruled by the maintainer (verbatim selections, which also state the
reasons):

- **Model (2026-12-06):** `"(Recommended) Model B1 — Pocket.position: Integer when status = queued | leased (clears on idle and park; zero order/record shift)"`
- **Parked pockets (2026-12-06):** `"(Recommended) Clear parked pockets' position to null alongside idle pockets (Model B1)"`
- **Claim-order differences (2026-12-06):** `"(Recommended) Preserve today's claim order in all seven worked cases (fits B1, B2, C2, D1, D2-on-lease, A)"`
- **Shared counter (2026-12-06):** `"(Recommended) Keep Queue.next_position shared between pockets and records (no record position shifts; T47 unchanged)"`
- **Inspection seam (2026-12-05):** `"the implementation should follow the specification's model."`
- **Scope (2026-12-05):** `"One ticket (T48): spec first + Quint model (same-change rule), then crates/libpachinko + tests, double/ + SPEC-NOTES.md, and catalog/handbook."` (Renumbered to `T49` when PR 71 claimed `T48` for `tickets/T48-bound-rank-to-signed-64-bit.md` on `origin/quint-spec` before T40 merged.)
- **Downstream ordering (2026-12-05):** `"Both T39 and T47 also wait on the spec-updating follow-up ticket; T40 may edit their depends_on and add a dated note to each."`
- **T40 base branch (2026-12-04):** `origin/quint-spec` (`d9c32ea`), because `origin/main`
  (`611a86e`) did not hold `double/`. (Historical base selection for T40; T49 checks
  `main` anew at step 1 and stops to ask if `main` lacks `double/` or
  `quint/pachinko.qnt`.)

### What the ruling changes in `docs/specs/pachinko.allium`

`docs/decisions/0023-pocket-order.md` carries the complete, checked Allium 3.6.1 draft
(every changed declaration and comment reproduced whole; passed `just check-specs` and
`just analyse-specs` with zero diagnostics and zero findings). Reapply it verbatim:

- **Vocabulary (`Position`):** state that a pocket carries a position only while queued
  or leased, an idle or parked pocket has none, and a release with records left or a
  revival gives a pocket a fresh one.
- **`entity Pocket`:** update the comment to explain that a leased pocket keeps its
  position so a lapse below the threshold restores its place and an idle or parked pocket
  has no position; change `position: Integer` to
  `position: Integer when status = queued | leased`.
- **`rule ReleaseIdlesEmptyPocket`:** add `ensures: pocket.position = null`.
- **`rule LeaseExpiryParksPocket`:** add `ensures: pocket.position = null`.
- **`rule LeaseExpiryIdlesEmptyPocket`:** add `ensures: pocket.position = null`.
- **`invariant UniquePocketPosition`:** guard quantification with
  `a.status in {queued, leased} and b.status in {queued, leased}`.
- **`invariant PocketPositionsBelowNext`:** guard quantification with
  `p.status in {queued, leased}`.
- **Unchanged by design:** `entity Queue` and its comment, `Queue.next_position` sharing
  with records, `PullClaimsFrontPocket` and its finding 6 comment ("Restates the
  selection: pocket is one of the queued pockets, so this cannot fail."),
  `PublishIntoNewPocket`, `ReviveIdlePocket`, `ReviveParkedPocket`,
  `ReleaseRequeuesPocket`, `LeaseExpiryKeepsPocketAtFront`, and all `Record` positions
  and rules stay unchanged.

### What exists today

Re-read each at step 1; these were true on `origin/quint-spec` (`d9c32ea`):

- **Rust library (`crates/libpachinko/`):**
  - `crates/libpachinko/src/queue/pockets.rs`: `Pocket<R>` holds `position: Position`;
    `Pockets<R>` keeps `order: BTreeSet<(Position, PocketKey)>` (queued pockets only) and
    `next_position: Position`. `release` (idle) and `lapse` (idle/park) leave
    `pocket.position` untouched.
  - `crates/libpachinko/src/queue/inspect.rs`: `PocketView.position` (behind `testing`) is
    `Position`, with a doc comment ("or where it last stood there") and a doctest asserting
    `Position::new(0)`. `Snapshot.pocket_order` is `Vec<(Position, PocketKey)>`.
  - `crates/libpachinko/tests/queue/fixture.rs`: `unique_pocket_position`,
    `pocket_positions_below_next`, and `order_is_the_queued_pockets` read `p.position`
    unconditionally on every pocket.
  - `crates/libpachinko/tests/queue/walk/model.rs`: mirrors `Pocket.position: Position`.
  - `crates/libpachinko/tests/queue/lease.rs` (`S055`, `a_release_idles_an_empty_pocket`)
    asserts an idle pocket keeps its old `position`.
  - `crates/libpachinko/tests/queue/expiry.rs` (`S092`,
    `a_stale_publish_into_a_parked_pocket_leaves_it_parked_with_its_count`) asserts a
    parked pocket keeps its old `position`; `S061`, `S062`, `S063`, `S087`, `S089`, `S093`
    also idle or park pockets, and `publish.rs`, `lease.rs`, and `expiry.rs` assert active
    pocket positions (`Some(Position::new(...))` once `PocketView.position` becomes
    `Option<Position>`).
- **Rust service (`crates/pachinko/`):** `position` does not appear anywhere in
  `crates/pachinko/`. No route, flag, error, or service test changes.
- **Python double (`double/`):**
  - `double/pachinko_double/model.py`: `Pocket` dataclass has `position: int` before
    required `consecutive_expiries: int` (no `__post_init__` check).
  - `double/pachinko_double/settle.py` (`ReleaseIdlesEmptyPocket`) and
    `double/pachinko_double/expiry.py` (`LeaseExpiryParksPocket`,
    `LeaseExpiryIdlesEmptyPocket`) leave `position` untouched and carry `N27` comments on
    the idle paths.
  - `double/pachinko_double/pull.py` (`_front_pocket`) computes
    `min(free, key=lambda pocket: pocket.position)`.
  - `double/pachinko_double/invariants.py` (`_unique_pocket_position`,
    `_pocket_positions_below_next`) range over every pocket without filtering status.
  - `double/tests/fixtures.py`, `test_invariants.py` (`IDLE`, `PARKED`, and
    `test_a_pocket_at_next_position`, which currently mutates `PARKED`), `test_settle.py`
    (idle pocket setup and `S055`), `test_expiry.py` (parked and idled pockets),
    `test_queue.py` (positional `Pocket(...)` calls including idle pockets), and
    `test_publish.py` / `test_deferral.py` interact with `Pocket.position`.
  - `double/README.md` describes the pocket lifecycle and transcripts;
    `double/SPEC-NOTES.md` leaves finding 12 widened and `N27` unanswered.
- **Quint model (`quint/`):**
  - `quint/pachinko.qnt` defines `type Pocket = { status: PocketStatus, position: int }`,
    `frontPocket`, `atBack`, `seed`, `UniquePocketPosition`, `PocketPositionsBelowNext`,
    `effect_PullClaimsFrontPocket`, and `effect_ReleaseRequeuesPocket`, and has two mutant
    patches under `quint/mutants/`. (More rules, traces, or replays may have landed on the
    branch by the time this ticket runs; re-read `quint/` at step 1 and again at step 8.)
- **Handbook and catalog:**
  - `docs/project/terminology.md` (`Position` and `Pocket` rows),
    `docs/reference/testing.md` (`S055` and catalog counts),
    `docs/explanation/architecture.md`, and `CHANGELOG.md`.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). `docs/specs/pachinko.allium`
  lands and passes `just check-specs` and `just analyse-specs` before code or tests move.
- **Quint same-change rule** (`AGENTS.md`, `docs/decisions/0022-quint-model-of-the-queue.md`).
  Wherever `quint/pachinko.qnt` exists on the base or after the closing merge/rebase, it
  moves in the same change and passes `just check-quint` and `just verify-quint` (after
  re-cutting any broken mutants and regenerating trace fixtures first if `quint/traces/`
  exists).
- **Zero claim-order or record-position drift.** `Queue.next_position` stays shared and
  every queued/leased pocket's claim order and every record's position stay identical to
  today. Any test change to a record position or claim order is a defect.
- **Python dataclass field ordering.** In `double/pachinko_double/model.py`, `Pocket` has
  `position` before required `consecutive_expiries: int`. Giving `position: int | None` a
  default `= None` fails dataclass construction unless field order changes (which would
  break positional callers in `publish.py` and `test_queue.py`). Keep `position: int | None`
  without a default and enforce presence/absence in `Pocket.__post_init__` (matching
  `Record.__post_init__`).
- **Breaking change in the `testing` feature.** Changing `PocketView.position` from
  `Position` to `Option<Position>` changes a public struct field behind `testing`;
  `PocketView` keeps invariant 3 (`Send + Sync + 'static`, `Clone`, `Debug`,
  `#[non_exhaustive]`) and an updated doctest, and `just semver` output is quoted in the
  hand-back.
- **The small denominator.** Every new `Option<Position>` branch (including `None` on idle
  and park) is exercised by tests so `just coverage` stays at or above 90%.
- **lychee and typos over `tickets/`.** Hand-back notes write paths and test names as code
  spans, never Markdown links.

## Goal

`docs/specs/pachinko.allium` scopes `Pocket.position` to `when status = queued | leased`,
clearing it to `null` in `ReleaseIdlesEmptyPocket`, `LeaseExpiryParksPocket`, and
`LeaseExpiryIdlesEmptyPocket`, and guarding `UniquePocketPosition` and
`PocketPositionsBelowNext` to `queued | leased`. The Quint model (where present), the Rust
library and its `testing` inspection seam, the invariant fixture, the walk model, the
Python double and `double/SPEC-NOTES.md` (finding 12 and `N27` answered and applied), and
the catalog and handbook all match that model. `crates/pachinko/` is unchanged, claim
order and record positions are unchanged, and `just check` is green.

## Non-goals

- No change to `Record.position`, `Record.deferred_position`, or how records are ordered.
- No change to `Queue.next_position` sharing between pockets and records, or to its
  starting value (which belongs to `tickets/T47-start-rule-and-config-bounds.md`).
- No change to caller-observable claim order in any case, including both two-lapse orders.
- No changes under `crates/pachinko/`.
- No changes to `new_pocket_first` (`tickets/T39-decide-q2-q6.md`), the clock model
  (`tickets/T42-clock-model.md`), or the caller contract (`tickets/T43-caller-contract.md`).

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | Model B1 from `docs/decisions/0023-pocket-order.md`: Vocabulary `Position`, `entity Pocket` comment and `position: Integer when status = queued \| leased`, `position = null` in `ReleaseIdlesEmptyPocket`, `LeaseExpiryParksPocket`, `LeaseExpiryIdlesEmptyPocket`, guarded `UniquePocketPosition` and `PocketPositionsBelowNext` |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt` | Only where that tree holds each path: optional `Pocket.position` in the pocket-order section, position-setting/clearing effects (claim, release, revival, idling, parking, publish where modelled), guarded `UniquePocketPosition` and `PocketPositionsBelowNext`, re-cut mutants, regenerated traces, and replays (including `pocket_order` in each replay's uncompared list where present) |
| `crates/libpachinko/src/queue/pockets.rs`, `crates/libpachinko/src/queue/inspect.rs` | shared, own lines | `Pocket.position: Option<Position>` cleared on idle and park; `PocketView.position: Option<Position>`, doc comment, and doctest; `Pockets.order` stays `BTreeSet<(Position, PocketKey)>` |
| `crates/libpachinko/tests/queue/fixture.rs`, `lease.rs`, `expiry.rs`, `publish.rs`, `walk/model.rs` | shared, own lines | Guarded invariant checks and `when` presence/absence assertions; walk model `Option<Position>`; updated `S055`, `S061`–`S063`, `S087`, `S089`, `S092`, `S093`, active-position assertions, and `when-set` / `when-clear` obligation tags |
| `double/pachinko_double/model.py`, `settle.py`, `expiry.py`, `pull.py`, `invariants.py` | shared, own lines, if the base holds `double/` | `Pocket.position: int \| None` with `__post_init__`; explicit `position=None` on idle and park (removing `N27` stale comments); `_front_pocket` narrowing; guarded position invariants |
| `double/tests/fixtures.py`, `test_invariants.py`, `test_settle.py`, `test_expiry.py`, `test_queue.py`, `test_publish.py`, `test_deferral.py` | shared, own lines, if the base holds `double/` | Updated `Pocket` fixtures, `PocketPositionsBelowNext` control (active pocket instead of `PARKED`), `S055` and parked/idled assertions (`position is None`), and `when`-presence unit controls |
| `double/README.md`, `double/SPEC-NOTES.md`, `double/diagrams/*` | shared, own lines, if the base holds `double/` | Pocket lifecycle text and transcripts; finding 12 and `N27` marked answered and applied (citing decision 0023); `double/diagrams/*` and alt text only if made false |
| `docs/reference/testing.md`, `docs/project/terminology.md`, `docs/explanation/architecture.md`, `CHANGELOG.md` | shared, own lines | `S055` and any affected row or count in the catalog; `Position` (and `Pocket` if needed) in terminology; architecture if affected; Unreleased changelog note |
| `tickets/README.md` | shared, own lines | T49's Status cell |
| `tickets/T49-pocket-position-when-active.md` | ticket | `status:` and hand-back notes |

## Steps

1. **Worktree, baseline, and context re-verification.** Create the worktree on
   `ticket/t49-pocket-position-when-active` from the base holding `T40` (verify whether
   `main` holds `double/` and `quint/pachinko.qnt`; if not, **stop and ask** the
   maintainer which base branch to use, as in `T40` step 0). Run `just initialize`
   (network, authorised by this step). Run `just check` on the untouched worktree and
   quote its last line as the baseline. Re-read `docs/decisions/0023-pocket-order.md`,
   `docs/specs/pachinko.allium`, `crates/libpachinko/src/queue/{pockets.rs,inspect.rs}`,
   `double/` (if present), and `quint/` (if present) to note any changes since T40.
2. **The specification (`spec-change` skill).** Apply the checked Model B1 declarations
   and comments from `docs/decisions/0023-pocket-order.md` to `docs/specs/pachinko.allium`.
   Confirm `entity Queue` and `PullClaimsFrontPocket`'s finding 6 comment need no edits.
   Run `just check-specs`, `just analyse-specs`, and `just plan-spec pachinko`; quote the
   outputs and record every new or renamed obligation id (such as `when-set` and
   `when-clear` obligations on `Pocket.position`).
3. **The Quint model** (conditional on `quint/pachinko.qnt` existing on the tree this
   ticket lands on, at its base or after its closing merge or rebase). Because the Quint
   model is derived from `docs/specs/pachinko.allium` and never leads it (the same-change
   rule in `AGENTS.md`, and `docs/decisions/0022-quint-model-of-the-queue.md`), move it in
   the same change wherever it models what this ticket changes:
   - Update the pocket-order section (`Pocket`, `frontPocket`, `atBack`, and `seed`) so
     `Pocket.position` is optional (e.g., an algebraic sum type distinguishing no position
     from a concrete integer) and active pockets (`PocketQueued`, `PocketLeased`) carry a
     position while `PocketIdle` and `PocketParked` carry none.
   - Update every effect that states a pocket position: a claim's
     (`effect_PullClaimsFrontPocket`), a release's (`effect_ReleaseRequeuesPocket`), and a
     revival's, idling's, parking's, or publish's wherever the tree models them. Leave any
     behaviour listed under "Not yet modelled" alone and say so in the hand-back.
   - Update the two pocket-position invariants (`UniquePocketPosition` and
     `PocketPositionsBelowNext`) to quantify over `PocketQueued` and `PocketLeased`
     pockets, and ensure active pockets have a position while idle/parked pockets have
     none.
   - Re-cut each mutant patch under `quint/mutants/` that the edit breaks, keeping its
     mutation and the property it names, and list every re-cut patch in the hand-back.
   - If `quint/traces/` exists: run `just quint-traces` to regenerate the trace fixtures
     first (changing `scripts/quint-traces.py` if the schema or witness changed), and keep
     each replay that exists green — the Rust replay test under
     `crates/libpachinko/tests/queue/walk/` in `just test` and `double/tests/test_replay.py`
     in `just python-double`. For any field or step the model gained, either map it or add
     it to that replay's own list of what it does not compare beside the ticket that will
     map it (for a step, only with the maintainer's answer on which ticket that is); check
     `pocket_order` in each replay's list of what it does not compare.
   - Run `just check-quint`, and `just verify-quint` if the recipe exists, always after
     regenerating fixtures because both gates fail on a model whose hash the fixtures do
     not record.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T49-1, over the specification
   diff and (if present) the Quint diff before writing code. Ask: does
   `docs/specs/pachinko.allium` match `docs/decisions/0023-pocket-order.md` verbatim; does
   every transition out of `{queued, leased}` clear `position` to `null`; do
   `UniquePocketPosition` and `PocketPositionsBelowNext` guard both active states; does
   `quint/pachinko.qnt` match every modelled rule and invariant and re-cut broken mutants
   without weakening their properties.
4. **Tests red first.** Update `S055` (`crates/libpachinko/tests/queue/lease.rs`), `S092`
   and the other idle/park scenarios (`crates/libpachinko/tests/queue/expiry.rs`,
   `lease.rs`), `fixture.rs` invariant checks (asserting `position.is_some()` on
   `Queued | Leased` and `position.is_none()` on `Idle | Parked`), and add any new
   `// obligation:` tags from `just plan-spec pachinko` (and corresponding assertions in
   `double/tests/` if `double/` is present). Confirm they fail against the unchanged
   implementation and quote the failing runs.
5. **Rust library and inspection seam (`rust-change` skill).** Update
   `crates/libpachinko/src/queue/pockets.rs` (`Pocket.position: Option<Position>`, cleared
   to `None` on idle and park, keeping `Pockets.order: BTreeSet<(Position, PocketKey)>`
   O(log N) over queued pockets), `crates/libpachinko/src/queue/inspect.rs`
   (`PocketView.position: Option<Position>`, updated doc comment and doctest;
   `Snapshot.pocket_order` stays `Vec<(Position, PocketKey)>`), and
   `crates/libpachinko/tests/queue/walk/model.rs` (`Option<Position>`). Keep
   `crates/pachinko/` untouched. Run `just fmt-check`, `just clippy`, `just test`,
   `just coverage`, `just doc`, `just effects`, and `just semver` (quoting `just semver`).
6. **Python double and `double/SPEC-NOTES.md`** (if the base holds `double/`). Update
   `double/pachinko_double/model.py` (`Pocket.position: int | None`, keeping it without a
   default before `consecutive_expiries` and enforcing `when status = queued | leased` in
   `Pocket.__post_init__`), `settle.py`, `expiry.py`, `pull.py`, `invariants.py`, and all
   affected tests under `double/tests/` (including `test_invariants.py`, `test_settle.py`,
   `test_expiry.py`, `test_queue.py`, `fixtures.py`). Update `double/README.md` where it
   describes pocket positions on idle or parked pockets. Update `double/SPEC-NOTES.md` to
   mark finding 12 and `N27` as answered and applied (citing decision 0023 and the
   2026-12-05 / 2026-12-06 rulings), update `N27`'s Mermaid diagram and prose, and update
   `double/diagrams/*` and alt text only if finding 12's label is made false. Run
   `just python-double`.
7. **Catalog and handbook (`review-docs` skill).** Update `docs/reference/testing.md`
   (`S055` and any other row or count touched), `docs/project/terminology.md` (`Position`
   row — and `Pocket` row if needed — so it says a pocket carries a position only while
   queued or leased), `docs/explanation/architecture.md` if any statement about
   `PocketView` or pocket positions is made false, and `CHANGELOG.md` (Unreleased). Run
   `just check-docs`.
8. **Close (`project-check` skill).** Run `git fetch origin` (network, authorised by this
   step) and merge the base branch step 1 named. Re-read step 3's Quint condition against
   the merged tree: if the merge brought in or changed `quint/pachinko.qnt`, a mutant
   patch, `quint/traces/`, or a replay, re-run step 3 in full against the merged tree
   before running the closing gates.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T49-2, over the whole diff
   (both lenses) before marking done. Ask: do the spec, Quint model, Rust library,
   inspection seam, walk model, Python double, `SPEC-NOTES.md`, catalog, and handbook all
   agree on Model B1; did any claim order or record position shift; is `crates/pachinko/`
   unchanged; is every `// obligation:` id valid in `just plan-spec pachinko`; did
   coverage stay at or above 90%.

   Rerun the Verification block at the resulting commit, set `status: done` here and in
   `tickets/README.md`, write the hand-back notes (each quoted output headed by its commit
   and exit status), commit, and confirm `just check` ends with
   `All checks passed and the worktree is unchanged.` and `git status --short` is empty.

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- `docs/specs/pachinko.allium` declares `position: Integer when status = queued | leased`
  on `entity Pocket`, clears `pocket.position = null` in `ReleaseIdlesEmptyPocket`,
  `LeaseExpiryParksPocket`, and `LeaseExpiryIdlesEmptyPocket`, guards
  `UniquePocketPosition` and `PocketPositionsBelowNext` to `queued | leased`, and passes
  `just check-specs` and `just analyse-specs` with zero diagnostics and zero findings.
- Wherever `quint/pachinko.qnt` exists on the tree this ticket lands on (base or after
  closing merge), it models optional `Pocket.position`, updates affected effects and both
  pocket-position invariants, re-cuts broken mutants, regenerates `quint/traces/` and
  keeps replays green if present, and passes `just check-quint` and (if present)
  `just verify-quint`.
- In `crates/libpachinko/`, `Pocket.position` and `testing::PocketView.position` are
  `Option<Position>`, `None` while `Idle` or `Parked` and `Some(pos)` while `Queued` or
  `Leased`; `Pockets.order` stays `BTreeSet<(Position, PocketKey)>`; `PocketView` keeps
  invariant 3 and has a passing doctest; `just semver` is quoted; `just coverage` is at or
  above 90%; `just effects` passes.
- `crates/pachinko/` is unchanged against the base.
- Caller-observable claim order (including both orders of the two-lapse case) and all
  record positions (including `S011`, `S012`, `S014`, `S015`, `S016`, `S022`) are
  unchanged.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or names
  a `@guarantee` of the module.
- If `double/` is on the base: `Pocket.position` is `int | None` enforced by
  `Pocket.__post_init__`, idle and parked pockets carry `None`, `just python-double`
  passes, and `double/SPEC-NOTES.md` marks finding 12 and `N27` answered and applied.
- `docs/project/terminology.md`, `docs/reference/testing.md`, and `CHANGELOG.md` match
  Model B1, and `just check-docs` passes.
- Both adversarial reviews (T49-1 and T49-2) ran, and every valid finding is fixed or
  handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). Set
`base` to the base branch step 1 named.

```sh
set -o pipefail
base=origin/main
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
just plan-spec pachinko; echo "exit $?"
# positive control: Pocket.position carries the when clause (prints 1, exit 0)
rg -c 'position: Integer when status = queued \| leased' docs/specs/pachinko.allium; echo "exit $?"
# positive control: all three exit rules clear pocket.position (prints 3, exit 0)
rg -c 'ensures: pocket\.position = null' docs/specs/pachinko.allium; echo "exit $?"
# positive control: crates/pachinko is read and mentions pockets (exit 0)
rg -c -i 'pocket' crates/pachinko; echo "exit $?"
# crates/pachinko is untouched against base: must print nothing
git diff --stat "${base}...HEAD" -- crates/pachinko; echo "exit $?"
# run Quint gates whenever quint/pachinko.qnt exists on the tree
if [ -f quint/pachinko.qnt ]; then
  just check-quint; echo "exit $?"
  # fail-closed discovery of verify-quint: require exit 0, non-empty list, and positive control (check-quint)
  recipes=$(just --summary); rc=$?; echo "just --summary exit $rc (must be 0)"
  if [ "$rc" -ne 0 ] || [ -z "$recipes" ]; then
    echo "verify-quint discovery failed; stop (exit 1)" >&2
  else
    case " $recipes " in
      *" check-quint "*)
        case " $recipes " in
          *" verify-quint "*)
            just verify-quint; echo "exit $?"
            ;;
          *)
            echo "verify-quint: absent from validated recipe list"
            ;;
        esac
        ;;
      *)
        echo "verify-quint discovery positive control failed (check-quint missing); stop (exit 1)" >&2
        ;;
    esac
  fi
fi
# run Python double gate whenever double/ exists on the tree
if [ -d double ]; then
  just python-double; echo "exit $?"
fi
just test; echo "exit $?"
just coverage; echo "exit $?"
just effects; echo "exit $?"
just semver; echo "exit $?"
just check-docs; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $? (must print nothing)"
```

## Hand-back notes

None yet.

### Baseline (step 1)

### Specification and Quint model (steps 2–3) and T49-1

### Red-first tests, Rust library, double, and handbook (steps 4–7)

### Closing merge, T49-2, and Verification (step 8)

## Open points

- **Base branch (step 1):** If `main` does not hold `double/` or `quint/pachinko.qnt` when
  this ticket starts, stop at step 1 and confirm the base branch with the maintainer.
- All domain, inspection-seam, counter, and ordering questions were settled by decision
  0023 (`docs/decisions/0023-pocket-order.md`) on 2026-12-05 and 2026-12-06.
