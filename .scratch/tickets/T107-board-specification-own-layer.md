---
id: T107
title: "Make the board specification an independent layer"
status: todo
depends_on: [T104]
parallel_with: [T105, T106]
branch: ticket/t107-board-specification-own-layer
estimated_size: M
---

# T107: Make the board specification an independent layer

## Context

`T104` merged at `84a8bba` (all line citations below refer to `84a8bba`, paired with construct
names) leaving four specifications: `docs/specs/pachinko.allium`,
`docs/specs/pocket-queue.allium`, `crates/pocket/specs/pocket.allium`, and
`crates/record-queue/specs/record-queue.allium`. In 976 non-blank code lines, `pachinko.allium`
has 3 `use` lines (`154–156`), 22 `core/` and 38 `pockets/` references, 0 `order/` triggers,
and 17 read-ahead call sites backed by 7 `deferred` lines (`1884–1890`; 24 occurrences).
Readers cannot read or edit the board alone, and record-layer changes reach the board's text.
`T107` stands after `T104`, before Board slice 1; `T105` and `T106` do not wait for it. Follow
`.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-01

- "imo, the board should have its own specs that are independent of the pockets. it is another
  layer of abstraction. Each distinct layer should have its own specs that focus on modeling
  from that perspective."
- `docs/specs/pachinko.allium` imports nothing. It has its own model of what the board sees,
  and says in its own words what it needs from a pocket. A short new page matches each need
  with the pocket's rule that meets it. Repeated record rules, removed in `T104`, stay out.
- `crates/pocket/specs/pocket.allium` may keep importing
  `crates/record-queue/specs/record-queue.allium`. The board's file is the rule's first use.
- One ticket of its own, before any board code. `T105` and `T106` do not wait for it.
- **Pocket queue:** inside the board (`docs/specs/pachinko.allium`); delete `docs/specs/pocket-queue.allium`.
- **Ranks:** `docs/specs/pachinko.allium` states the result only (equal refused, lower stale, higher accepted); how the pocket works it out stays out.
- **`Consumer` exception:** "Try to find another form. If we can't find anything more elegant, then yes, we can bring the exception back."

Everything below outside those rulings is a **proposal of the team**, not a maintainer ruling.

## Goal and non-goals

**Goal:** Make `docs/specs/pachinko.allium` import nothing and own the pocket queue with zero
caller-visible change; delete `docs/specs/pocket-queue.allium`; add
`docs/reference/spec-layer-map.md`; close board contract blind spots and map drift in
`scripts/check_specs.py`; and fix untrue handbook pages and decisions.

**Non-goals:** No caller-visible change; no product code (Rust or Python crate code); a
general checker for calls across modules stays a later ticket (team choice); no edit to
`pocket.allium` or `record-queue.allium` beyond one `Excludes` reference each; no preemption of
Board slice 1's drop-panic choice; no answer to open questions on parked pockets, pocket
deletion, shed listing, or new-pocket-first.

## Proposed design (team proposals)

### 1. Board's own model and rule constraints

`docs/specs/pachinko.allium` models only what the board sees, never copying `RecordQueue`,
`Record`, `HeldSet`, or `RememberedRank`:

- **Enums:** Keep `PublishOutcome`, `Refusal`, `ConfigBound`; add `ShedReason { superseded | stale | nacked }`, `Mark { unsettled | acked | nacked }`, `Place { keep | move | park }`, `PocketFate { queued | idle | parked }`.
- **Values:** `BatchRecord { key: String, rank: Integer, payload: String, mark: Mark }` (public batch entry); `HeldRecord { key: String, rank: Integer, payload: String, mark: Mark, nacked_at: Timestamp? }` (internal; `Consuming` exposes `key`, `rank`, `payload`, `mark`); `ShedVersion { key: String, rank: Integer, payload: String, reason: ShedReason, note: Timestamp? }`; answers `CreateAnswer { used: Integer }`, `PublishAnswer { outcome: PublishOutcome?, refusal: Refusal?, shed: ShedVersion?, revived: Boolean, used: Integer }`, `PullAnswer { records: List<BatchRecord>, held_records: List<HeldRecord> }`, `MarkAnswer { refusal: Refusal?, held_records: List<HeldRecord> }`, `EndHoldAnswer { fate: PocketFate, shed: List<ShedVersion> }`.
- **Entities:** Keep `Board`, `LeaseFacility`, `Consumer`, `LapsedPocket`, `Discard`, `DeadLetter`, `Lease` (using local `Pocket`, `ShedReason`). Add `entity Pocket { key: String, state: queued | held | idle | parked, position: Integer?, held_records: List<HeldRecord> }` with `is_queued: state = queued`, `is_held: state = held`, and invariants `InLineHasPosition`, `OnlyInLineHasPosition`, `HeldOnlyHasHeldRecords` (`is_held` iff `held_records.count > 0`), `OneHeldEntryPerKey`, `UniquePocketPosition` (from `pocket-queue.allium`, `72–77`). (Real pocket states stay derived in `pocket.allium`, `States`, `51–72`.)
- **Pocket queue inside the board (ruled):** `PullClaimsFrontPocket` and `PullFindsNoPocket`
  select `min_by(Pockets where is_queued, p => p.position)` directly. Move
  `IndexMatchesPositions` and `KeptPlacesKeepTheOrder` (`pocket-queue.allium`, `PocketOrder`,
  `83–99`) onto the internal `PocketBoundary`, never onto `Consuming`: the index is private
  (decision `0043`, `47`), and a consumer's view does not change. Keep decision `0023`'s
  O(log N) target.
- **Single-call and pre-rule `let` constraints:** `let answer = PocketWork.op(...)` reads one
  deterministic result of calling the pocket in its full pre-state (invisible pocket state
  included), mutates nothing during guards, and commits atomically with board updates in the
  selected rule (one call in code). Per `allium-skill-reference/allium/language-reference.md`
  (`Postconditions`, `862–886`), creation parameters, trigger arguments, and `if` guards inside
  `ensures` read post-rule state; every rule offering and advancing `board.next_position` must
  bind `let offered = board.next_position` before `ensures` and pass `offered`.

*Rejected:* Local `Record` entity (repeats `T104`-removed rules); `external entity Pocket`
(adds a source-hint warning and blocks `Pockets` invariants); returning revival `position`
beside `used` (duplicates truth; revival position is `offered + used - 1`).

### 2. Board needs (`contract PocketWork`)

`contract PocketWork` states observable boundary results only; how the pocket determines rank
outcomes and record mechanics stays out (mapped in `docs/reference/spec-layer-map.md`):

| Operation | Signature | Observable result promises (`@invariant`) |
| --- | --- | --- |
| `create` | `(key: String, next_number: Integer, record_key: String, rank: Integer, payload: String) -> CreateAnswer` | Absent pocket, valid rank/name, `next_number <= 2^63 - 3`: creates `queued` pocket at `next_number` ready to hand out `(record_key, rank, payload)`, sheds nothing, `used = 2`. |
| `publish` | `(pocket: Pocket, record_key: String, rank: Integer, next_number: Integer, payload: String) -> PublishAnswer` | Against `highest`, the highest rank previously accepted for `record_key` in `pocket` (if any; never cross-key): (a) `rank = highest` -> `refusal = equal_rank`, `outcome = null`, `shed = null`, `revived = false`, `used = 0`, unchanged; (b) `rank < highest` -> `refusal = null`, `outcome = stale`, `shed` holds incoming version whole (`stale`), `revived = false`, `used = 0`, state/position unchanged; (c) no `highest` or `rank > highest` -> `refusal = null`, never `created`: if `record_key` has no live version in `pocket` then `outcome = new_key` and `shed = null`, else `outcome = superseded` and `shed` is `null` (if only a held version stood) or the displaced unheld/waiting version whole (`superseded`); `revived` true iff pre-state was `idle`/`parked` (revived pocket `queued` at `next_number + used - 1`), in-line pocket keeps position and held view. Exact `used`: in line `new_key` or `superseded` with `shed = null` -> `1`, `superseded` with `shed != null` -> `0`; revival adds `1` (`new_key` -> `2`, `superseded` with `shed != null` -> `1`; `superseded` with `shed = null` cannot revive). |
| `pull` | `(pocket: Pocket, limit: Integer) -> PullAnswer` | `queued` + `limit >= 1`: opens hold (`held`, keeping `position`), returns **nonempty** `records` (first `min(limit, eligible)` in position order, `unsettled`) and full ordered `held_records`. `held`: keeps hold/position; `limit < 1` gives empty `records`, positive `limit` gives first `min(limit, eligible)` unheld keys (one visit per key per lease), plus full ordered `held_records` preserving marks. |
| `ack` | `(pocket: Pocket, record_key: String) -> MarkAnswer` | `held`: `record_not_held` if absent, `mark_conflict` if `nacked` (unchanged); on success (first or repeat), `refusal = null` and `held_records` with `record_key` `acked`. |
| `nack` | `(pocket: Pocket, record_key: String, note: Timestamp) -> MarkAnswer` | `held`: `record_not_held` if absent, `mark_conflict` if `acked` (unchanged); on success, `refusal = null` and `held_records` with `record_key` `nacked`, retaining first `note` on repeats. |
| `end_hold` | `(pocket: Pocket, place: Place, position: Integer?) -> EndHoldAnswer` | `held` (`move` with non-null `position`; `keep`/`park` with `null`): reports all shed versions once in held order with whole payloads, reasons, and stored nack `note`; marks act alike on release and expiry; unsettled unreplaced versions stay deliverable. `fate`: `move` + work -> `queued` at `position` (`1`); `keep` + work -> `queued` keeping place (`0`); empty on `keep`/`move` -> `idle` (`0`); `park` -> `parked` (`0`). |

Shared `@invariant`s on `PocketWork`: `Deterministic` (full pocket pre-state, no effects);
`HeldViewStability` (held keys' identity, rank, and whole payload stay immutable and unremoved
until `end_hold`; `pull` adds keys, `ack`/`nack` set first mark/note, `publish` leaves held
view alone); `PerPocketNamesAndRanks` (every live, held, waiting, remembered, or shed key,
rank, and whole payload of pocket `p` comes from an accepted `create`/`publish` on that same
`p`); `ContiguousPrefixAllocation` (each call spends only `[offered, offered + used)` in fixed
role order — create: pocket `offered`, record `offered + 1`; reviving `new_key`: record
`offered`, pocket `offered + 1`; reviving supersede: pocket `offered`; in-line
add/first-waiting: `offered` — retained/promoted positions spend nothing, unspent suffix stays
free); `MonotonicKeyRanks` (distinct handed-out versions of a key rise in rank; no capacity
eviction); `NoSilentDropOnNormalReturn` (on normal return, every version leaves acked or in
`shed`; drop-panic bridge stays Board slice 1's duty). *Rejected:* Scalar per-field calls
(breaks atomicity); `deferred` calls (untyped); unconditional `NoSilentDrop` (false against
`pocket.allium` `HoldEndsWhole` `528–536` and `record-queue.allium` `EndReportsShedInOrder`
`959–965`).

### 3. Duty map for `docs/specs/pachinko.allium` (`84a8bba`)

| Construct and lines (`84a8bba`) | After `T107` (nothing lost) |
| --- | --- |
| Header, `Dependencies`, `Vocabulary`, `Calls to a pocket`, `Open Questions` (`27–156`, `533–581`, `1884–1932`) | Drop `use` (`154–156`) and 7 `deferred` lines (`1884–1890`); rewrite cross-layer wording in board terms linking `docs/reference/spec-layer-map.md`; retain `2^63 - 3` counter limit (`564–571`) and closed-question notes (`1893–1932`). |
| `LapsedPocket`, `Discard`, `DeadLetter`, `Lease` (`230–342`) | Reference local `Pocket` and `ShedReason`; existing invariants unchanged. |
| `PublishIntoNewPocket`, `PublishShedsNothing`, `PublishShedsVersion`, `RefusePublishEqualRank` (`610–753`) | Pre-rule `let offered = board.next_position`; call `PocketWork.create`/`publish`; initialise or revive `Pocket` (`position = offered + used - 1` on revival, keeping held view); check order, `Discard`, `next_position`, `latest` unchanged. |
| `PullWithinLease`, `PullClaimsFrontPocket`, `PullFindsNoPocket`, `PullClaimsNothing` (`785–868`) | Select front queued pocket directly via `min_by(Pockets where is_queued, p => p.position)`; claim/in-lease call `PocketWork.pull` and update `Pocket` projection; `PullFindsNoPocket` and `PullClaimsNothing` never call `pull` or open a lease. |
| `AckMarksRecord`, `NackMarksRecord`, `RefuseAck*`, `RefuseNack*` (`905–1133`) | Call `PocketWork.ack`/`nack`; commit updated `held_records`, renewal, `consecutive_expiries = 0`, and `latest` only on `refusal = null`; refusal order unchanged. |
| `ReleaseEndsLease`, `LeaseExpiryParksPocket`, `LeaseExpiryKeepsPlace`, `KeepShedVersions` (`1182–1376`) | Pre-rule `let offered = board.next_position` on release; call `PocketWork.end_hold`; clear `held_records`, set `state`/`position`, create `LapsedPocket` only on expiry keeping a `queued` pocket; keep whole outcome, nack time, consumer, end-based TTLs, and shed order. |
| `OnePocketPerKey`, `PocketKeyValid`, `LeasedPocketIsHeld`, `OutstandingOnlyWhileLeased`, `MarkedPocketHasNoExpiries`, `PocketPositionsBelowNext` (`1468–1479`, `1510–1542`) | Stay expression-bearing over local `Pockets`, `Leases`, `l.pocket.held_records`, `Mark.unsettled`; add `HeldOnlyHasHeldRecords`, `OneHeldEntryPerKey`, and `UniquePocketPosition`. |
| `RecordNameValid`, `RememberedRecordNameValid` (`1481–1491`) | Expression-bearing `HeldRecordNameValid` and `HeldRecordRankInRange` on `p.held_records` (plus `Discard*`/`DeadLetter*`); all-state per-pocket name validity (live, waiting, remembered) preserved by `PerPocketNamesAndRanks` + board pre-validation. |
| `UniqueRecordPosition`, `RecordPositionsBelowNext`, `ArrivalPositionUnoccupied`, `DeferredArrivedAfterHeld`, `UniqueArrivalPosition`, `ArrivalPositionsBelowNext` (`1544–1588`) | Preserved jointly by board counter rules (`BoardPromises.NumbersRise`) and `PocketWork.ContiguousPrefixAllocation`: record positions unique across pockets and `< next_position`; waiting arrivals unoccupied, `> held.position`, unique across pockets, and `< next_position` (promotion transfers original arrival). Mapped to Board slice 1–3 tests (including two-pocket and post-mark promotion tests). |
| `HeldNackNotAfterLatest` (`1615–1620`) | Stays expression-bearing over `p.held_records`: `r.mark = Mark.nacked implies r.nacked_at != null and r.nacked_at <= b.latest`. |
| `Publishing` (`1638–1691`), `Consuming` (`1693–1833`), `Timekeeping` (`1837–1877`) | All guarantees explicitly supported: no capacity eviction, shed-queue pressure order, single fate with whole payload/trace, oldest slot until marked then waiting arrival/new arrival, oldest-first, one visit per key per lease, strictly increasing ranks for distinct versions, stable held contents, first mark stands on release/lapse, newest waiting survives, expiry recovery/idle/park, ordered tick report/counts, and board drop-panic duty (`EveryDropIsVisible`). `Consuming` exposes `lease.pocket.held_records` (`key`, `rank`, `payload`, `mark`). |

### 4. Reverse direction: `BoardPromises` (`NumbersRise`)

`crates/pocket/specs/pocket.allium` (`BoardPromises`, `103–109`; `PocketCreation`/`PocketAccess`,
`482`, `491`) demands `BoardPromises`. Because Allium gives same-named contracts in separate
modules distinct identities (`language-reference.md`, `Contract identity`, `188`), a local
`fulfils` label alone proves nothing. Proof rests on three parts: (1) `pachinko.allium`
declares `contract BoardPromises` (`@invariant NumbersRise`: offered numbers come from
`board.next_position`, starting at `0`, rising by `used`, `<= 2^63 - 3` before publish/release,
ticks and `keep`/`park` spend `0`, release spends `1` iff `queued`, only unspent suffix reused)
and `fulfils BoardPromises` on `PocketBoundary`; (2) `docs/reference/spec-layer-map.md` links
those counter rules to `pocket.allium`'s demand; (3) Board slices 1–4 test rising allocation
across `Board` + `Pocket`. *Rejected:* Importing `pocket.allium` for `fulfils` (breaks ruling)
or omitting `BoardPromises`.

### 5. Layer-map page and drift guard

- **Path and owner:** `docs/reference/spec-layer-map.md`, in `docs/manifest.yml` (`kind: "reference"`,
  `canonical_for: ["specification_layer_map"]`), linked from `docs/README.md` (`Look up`,
  `47–54`) and `docs/explanation/specifications.md`.
- **Form:** Four tables with no repeated rules: (1) `PocketWork` ops/`@invariant`s ->
  `pocket.allium` (`HeldRecordsOldestFirst` `518–521`, `HoldEndsWhole` `528–536`, publish rules)
  and `record-queue.allium` rules/`@guarantee`s (noting drop-panic gap and Board slice 1
  bridge); (2) board enums/values -> lower-layer types; (3) `BoardPromises` proof ->
  `pocket.allium` demands; (4) all six record-position properties, per-pocket name validity,
  and `HeldNackNotAfterLatest` -> owners and slice tests.
- **Drift guard:** `scripts/check_specs.py` checks every contract op/`@invariant` in
  `pachinko.allium` and `demands` contract in `pocket.allium` appears in the map and every
  cited target symbol exists in its `.allium` file. Semantic correspondence is verified in §14
  review. *Rejected:* `.scratch/` notes or prose-only upkeep (`docs/decisions/0039-rules-live-in-checks.md`).

### 6. Gate strictness: `Consumer` exception, unused warning, and misspellings

`just check-specs` keeps `--fail-on info --fail-on-findings` and checks `docs/specs/` alone as
its own `SPEC_GROUPS` entry `(docs/specs,)`, proving zero imports.

- **Reinstated `Consumer` exception (`pachinko.allium`, `Consumer`, `222`):** Keep
  `external entity Consumer` and reinstate `-- allium-ignore allium.externalEntity.missingSourceHint`
  with a reason comment above it (permitted by the 2027-01-01 ruling; no valid Allium 3 form
  is more elegant). Rejected forms:
  - `facing`/`context`/`actor` over `String` or a `value` (`ConsumerId`, `ConsumerRequest`): undocumented in Allium 3 (`language-reference.md`, `1740`, `1971`; gate acceptance is a checker gap that also passes undeclared names).
  - Bare `actor Consumer {}` or `actor` over `external entity ConsumerId`: drops id typing or merely moves the same warning to `ConsumerId`.
  - Local `entity Consumer` (uncreated or created on first use): gives no instance to a first-time caller or creates a lasting registry rejected by decision `0027` (`26–33`).
  - Active-lease `context` or `LeaseHolder` actor: leaves a first-time caller or released consumer with no surface to pull from (decision `0027`, `32`).
  - Per-request `entity ConsumerRequest` (even with create/remove rules): adds an artificial request lifecycle heavier than a caller-supplied id.
  - Dropping `facing` (all active leases, unbound `consumer_id` filter, or zero-arg implicit function): leaks other consumers' leases, leaves the filter unbound, or hides caller input.
  - Dropping `exposes` for prose `@guarantee`, `contract ConsumerView`, or `ViewLease` action: loses the structured per-caller projection or invents an extra action.
- **Avoiding `allium.definition.unused` by a true statement:** Declare an **unscoped**
  `surface PocketBoundary` (omit `context board: Board`, which triggers
  `allium.surface.unusedBinding`; mirror `QueueRankMemory`, `record-queue.allium`, `894–897`)
  with `contracts: demands PocketWork`, `fulfils BoardPromises`, and bare answer `value` types
  in `exposes:` (mirroring `QueueAccess`, `record-queue.allium`, `907–908`). *Rejected:*
  Unruled waiver, fake `Board` fields, or scoped `context` causing an unused binding.
- **Board-scoped checks in `scripts/check_specs.py`:** Add tested checks (with planted-fault
  tests in `tests/scripts/test_check_specs.py`) for `pachinko.allium` and the layer map:
  (a) zero `use` lines in `pachinko.allium`; (b) every `demands`/`fulfils` resolves to a local
  `contract`; (c) every `PocketWork.` call names a declared op; (d) every field access on
  `let x = PocketWork.op(...)` names a declared field on its return type; (e) §5 map coverage
  and target symbols. *Rejected:* Eye-review alone (`0039`), or a general parser (non-goal).

### 7. Handbook pages, drawings, and decisions made untrue (`84a8bba`)

- `docs/explanation/specifications.md` (`Specifications`, `13–24`; `Boundaries`, `61–62`):
  replace import claim and Mermaid arrows with standalone `pachinko.allium` + layer map. (No
  SVG in `scripts/diagrams.py` draws spec imports; none changes.)
- `docs/how-to/work-with-the-specs.md` (`16–20`, `Waivers` `40–42`, `Checker blind spots`
  `50–77`): `use` rule, reinstated `Consumer` waiver, and `scripts/check_specs.py` checks.
- `docs/explanation/architecture.md` (`Dependency direction`, `51–55`; `Rulings`, `82`): Rust
  modules follow crate/layer direction (`0043`, layer map), not spec imports; drop
  `pocket-queue.allium` link.
- `docs/project/terminology.md` (`11–20`), `docs/project/repository-map.md` (`26`),
  `docs/README.md` (`22–26`, `Look up` `47–54`), `docs/manifest.yml`: fold `pocket-queue`,
  register/link layer map, note `pachinko.allium` defines board terms.
- `docs/reference/quality-gates.md` (Gate 18 `check-specs` `39`; `Rules` `86`),
  `docs/reference/testing.md` (`20–21`, `31–34`), and decisions `0023` (`29`), `0038` (`56`),
  `0040` (`32–42`): standalone `docs/specs/`, contract/map checks, `pocket-queue` removal, and
  planner coverage of `Pocket`. (`0041` and `0043` stay true.)

## Files touched

| File | Change |
| --- | --- |
| `docs/specs/pachinko.allium` | Remove `use`/`deferred`; fold pocket queue; add board model, `PocketWork`, `BoardPromises`, unscoped `PocketBoundary`, `Consumer` waiver, pre-rule `let offered`; rewrite per §3 |
| `docs/specs/pocket-queue.allium` | Delete (folded into `docs/specs/pachinko.allium`) |
| `docs/reference/spec-layer-map.md` (new) | Map `PocketWork`, types, `BoardPromises` proof, drop-panic bridge, and cross-layer invariants |
| `Justfile`, `scripts/check_specs.py`, `tests/scripts/test_check_specs.py` | Split `SPEC_GROUPS` so `(docs/specs,)` checks standalone; board-scoped contract, field, zero-`use`, and map checks with planted-fault tests |
| `crates/pocket/specs/pocket.allium` (`19`), `crates/record-queue/specs/record-queue.allium` (`22`) | Update `Excludes` pocket-queue path to `docs/specs/pachinko.allium` |
| `docs/manifest.yml`, `docs/README.md`, `docs/explanation/specifications.md`, `docs/explanation/architecture.md`, `docs/how-to/work-with-the-specs.md`, `docs/project/terminology.md`, `docs/project/repository-map.md`, `docs/reference/quality-gates.md`, `docs/reference/testing.md`, `docs/decisions/0023-pocket-order.md`, `docs/decisions/0038-shed-listing-and-new-pocket-first.md`, `docs/decisions/0040-alliumpy-as-the-allium-checker.md`, `CHANGELOG.md` | Register layer map; fix untrue prose, Mermaid diagram, `pocket-queue` links, and decisions |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Rewrite `docs/specs/pachinko.allium` (folding `pocket-queue.allium`, reinstating `Consumer` waiver, keeping pre-rule `let offered`), delete `docs/specs/pocket-queue.allium`, write `docs/reference/spec-layer-map.md`, and run `just plan-spec pachinko` and `just model-spec pachinko`.
3. Update `Justfile`, `scripts/check_specs.py`, and `tests/scripts/test_check_specs.py` per §5–§6.
4. Update the listed handbook pages, Mermaid diagram, decisions, `Excludes` lines, and `CHANGELOG.md`.
5. Run verification, complete §14 review (including semantic map check), record outputs and verdicts in hand-back notes, set `status: done`, and ask before pushing.

## Acceptance criteria

- `docs/specs/pocket-queue.allium` is deleted; `docs/specs/pachinko.allium` has zero `use` and `deferred` lines, binds offered numbers in pre-rule `let`s before `ensures`, passes `alliumpy gate --fail-on info --fail-on-findings` on `docs/specs/` standalone, and preserves every §3 duty with zero caller-visible change.
- `docs/reference/spec-layer-map.md` is registered in `docs/manifest.yml`, reachable from `docs/README.md`, and maps every contract op, `@invariant`, type, reverse promise, and drop-panic bridge.
- `scripts/check_specs.py` catches misspelt `demands`/`fulfils`, `PocketWork` ops, answer fields, `use` lines in `pachinko.allium`, and map drift, each proven by a failing unit test.
- Listed docs, Mermaid diagram, and decisions are truthful; `just check` passes with a clean worktree.

## Review and verification

**Review:** One §14 checkpoint after `just check` is green and before pushing: two read-only
reviewers (`conformance`, `breakage`) in parallel per `.scratch/tickets/CONVENTIONS.md` §14,
checking the duty map, semantic map correspondence, planted-fault tests, and standalone gate.
**Verification:** `just check-specs`, `just check-agents`, `just check-docs`,
`just plan-spec pachinko`, `just model-spec pachinko`, then `just check`.
