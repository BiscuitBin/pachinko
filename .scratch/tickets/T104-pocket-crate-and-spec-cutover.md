---
id: T104
title: "Create the pocket crate stub and cut over the pocket, pocket-queue, and board specifications"
status: todo
depends_on: [T103]
parallel_with: []
branch: ticket/t104-pocket-crate-and-spec-cutover
estimated_size: L
---

# T104: Create the `pocket` crate stub and cut over the pocket, pocket-queue, and board specifications

## Context

`T103` left draft specifications on `prototype/pocket-and-pocket-queue` (`a406fa2`,
unmerged) and its report in `.scratch/research/pocket-and-pocket-queue/README.md`
(`932cddd`). Start from `main` after `T103` merges (`.scratch/tickets/CONVENTIONS.md` §11);
`a406fa2` is a source to read, not a base. Main line numbers cite `50fb6b3`.

On `2027-01-01`, the maintainer settled the eight `T103` domain questions in the report,
kept seeing a parked pocket and deleting a pocket open, and left memory pressure, disk
spilling, and log recovery as research. That day the maintainer also set the crate layout:
`crates/pocket` holds one pocket; `crates/libpachinko` is the board crate, owning leases, a
private index-only pocket queue, and effect traits with fakes (`crates/pachinko` holds real
effects); and `crates/libpachinko-py` exposes `Pocket` then `Board`
(`crates/record-queue-py` stays standalone). Follow `.scratch/tickets/CONVENTIONS.md`.

### Ruled on 2027-01-01

| Topic | Maintainer ruling |
| --- | --- |
| Publish creating or reviving | One call. The caller offers the next free number `n`, and the pocket answers how many it `used`. What follows from the specification: create puts the pocket at `n` and its record at `n + 1` (2). A publish gives `n` to a new key or a first deferral (1), and nothing to a version that replaces a waiting one (0). If it also revives the pocket, the pocket takes the next number after that: `n + 1` with a new key (2), `n` when a waiting record is superseded (1). Stale or refused uses none. |
| Out-of-state call on `Pocket` | Refuse it with a named error in the specification, Rust, and Python, leaving state unchanged. |
| Repeated record rules in `pachinko.allium` | Remove the repeats; board-only duties stay, and this ticket maps where each old duty goes. |
| Error enum in `crates/pocket` | Use `thiserror` in `T106` (`[workspace.dependencies]`, decision `0007` note, leave for `just lock`). |

### Chosen by the team

| Topic | Team choice (not a maintainer ruling) |
| --- | --- |
| Record queue creation | `Pocket` creates its own `RecordQueue` in Rust and Python. |
| Hold-end answer shape | `pocket.allium` emits `core/Ended` plus `HoldEnded`; Rust and Python return one combined value. |
| Pocket-queue lookup | Asking `PocketQueue` for the front is a read; `Board` updates its index atomically with the claim. |
| Overflow on `next_number + 1` | When a call could need `next_number + 1` and that overflows `i64`, refuse it before changing state. |

## The series

Each ticket updates handbook text only where its own change makes that text untrue. Seeing a
parked pocket and deleting a pocket stay open throughout.

| Work | Waits for | Delivers and constraints its author must preserve |
| --- | --- | --- |
| `T104` (this ticket, L) | `T103` | Scaffolds `crates/pocket`, records decision `0043`, and lands the cutover across all four specifications, decisions, handbook pages, and drawings in three commits; no effect boundary and no unused stub dependencies (`cargo shear`). |
| `T105` (M) | `T104` | Creates `crates/libpachinko-py` (`libpachinko`) with `libpachinko-py.allium` defining `Pocket`, `Place`, `PocketFate`, `PocketCreated`, `PocketPublished`, `HoldEnded`, `RankOutOfRange`, `NumberOutOfRange`, `PocketNotClaimable`, `NotHeld`, check order, and the canonical session (runs once `T106` lands). Widens Python gates: two-wheel `py-build`, separate default-mode `pytest` with exit-5 handling (no `importlib`), separate `ruff` hooks in `.pre-commit-fix.yaml`, and `ALLOWED_LINT_OVERRIDES`. |
| `T106` (M) | `T105` | Implements `Pocket` in `crates/pocket` (re-exporting named `record-queue` types; adding `thiserror` with leave for `just lock`) and `crates/libpachinko-py` (depending on `pocket` only), testing `T105`'s session. Tests all six panicking-drop cases for `HoldEndsWhole` (acked original, separate survivor), both nonempty parked revivals, `just public-api` (`Send + Sync + Clone`, no lifetime), and `test-doc-default` checks for `pocket` and `libpachinko-py`. |
| Board slice 1: start, clock, names, publish | `T106` | Implements `Board::start`, `valid_record_name`, `Board::publish`, discards, and private index-only `PocketQueue` in Rust and Python. Lands `Clock`, its fake, and `pachinko`'s real clock together (decisions `0003`, `0026`). Tests rank-before-name refusal before any clock read and slice-1 counter invariants. Asks how board payloads avoid drop panics (`record-queue.allium`, lines 955 to 961), keeps trace context opaque (`T70` owns wire parsing), and settles stepping the fake clock from Python while keeping `Board` `Send + Sync + Clone` with no lifetime. |
| Board slice 2: claim, pull, renew, release (nonempty) | Board slice 1 | Adds `Leases`, `LeaseIds` with its fake and `pachinko`'s real UUIDv7 source (64 random bits once at start, decision `0025`), `Board::pull`, `Board::renew`, and `Board::release` (records left). Tests rising lease ids at clamped claim time without a second clock read, sequence exhaustion leaving `granted_at` and `latest` alone, read-only front lookup with atomic index updates, and slice-2 deferred arrival invariants. Builds one shared hold-end path; idle and idle revival wait for slice 3 because release alone cannot idle a pocket. |
| Board slice 3: ack, nack, dead letters, idle, ranks | Board slice 2 | Adds `Board::ack` and `Board::nack`, finishes all six hold-end fates on the shared release path, delivers the first board idle and idle-revival scenarios, and tests lease renewal on a first and on a repeated mark, `HeldNackNotAfterLatest`, dead-letter stamps (`nacked_by`, `nacked_at`, `expires_at`), ordered shed output, and remembered ranks surviving idling with no capacity eviction. |
| Board slice 4: tick, expiry, parking, decay | Board slice 3 | Adds the waiting expiry table on `Leases`, reuses the shared hold-end path on lapse, implements `Board::tick` (expiry, first-mark expiry-count reset, parking including empty pockets at limit 1, parked revival on publish, and discard-before-dead-letter decay), and closes `pachinko.allium` and `pocket-queue.allium`. |
| Speed test at 100,000 pockets | Board slice 4 | Measures claim, release, idle, and park up to 100,000 pockets against decision `0023`'s `O(log N)` target under `.scratch/research/`. |
| Research: pressure, spilling, log recovery | `T104` (paper) or Board slice 4 | Evaluates memory pressure on out-of-line pockets first, disk spilling without weakening rank memory, and log recovery (no cross-key rank comparison, no wall clock); maintainer chooses timing. |

## Goal

Scaffold `crates/pocket`, record decision `0043`, and cut over all four specifications,
contradicting decisions, affected handbook pages, and three drawings in one three-commit
pull request so `main` never holds disagreeing specifications.

## Non-goals

- Creating `crates/libpachinko-py` or multi-wheel Python checks (`T105`).
- Implementing `Pocket` (`T106`), `Board`, or new effect traits (decision `0003`).
- Adding unused dependencies, editing `.pre-commit-config.yaml`, or deciding seeing a parked
  pocket or deleting one.

## Map of duties before deleting from `docs/specs/pachinko.allium`

Before removing any repeated rule or entity from `docs/specs/pachinko.allium` (`50fb6b3`),
verify each duty lands in its owner:

| Range | Duty | Owner after cutover | Slice test |
| --- | --- | --- | --- |
| `276 to 343` (`Record`) | Record fields, rank bounds, held/deferred copies, `OnlyNackedHasNackTime` | `record-queue.allium`. `Board` keeps `RecordNameValid`; `DeferredArrivedAfterHeld` (`334 to 336`) follows from `NumbersRise`; `NackedHasItsTime` (`318 to 320`) is dropped because `Board` always passes `at` as `nack_note`. | Board slices 1 to 3 |
| `345 to 361`, `1712 to 1730` | `RememberedRank`, `RememberLeavingKey`, `RaiseRememberedRank` | `record-queue.allium`. `Board` keeps name validity, idle/parked retention, and no capacity eviction (`1981 to 1990`). | Board slice 3 |
| `844 to 863` | `RefusePublishRankOutOfRange` before `RefusePublishInvalidRecordName` | `Board`, before `Pocket` or `Clock`. | Board slice 1 |
| `720 to 842`, `865 to 880` | Publish new key, supersede, defer, stale, equal rank | `record-queue.allium`; `Board` keeps `created` vs `new_key`, counter use, `Discard` stamps, and `latest`. | Board slice 1 |
| `1020 to 1031` | `HoldRecord` on pull | `record-queue.allium`; `Board` keeps `max_pull_batch`, `limit < 1`, leases, and atomic index updates. | Board slice 2 |
| `1088 to 1320` (`1088 to 1111`, `1217`) | Marks, conflicts, lease renewal, expiry-count reset | `record-queue.allium` (the mark); `Board` keeps lease refusals, wrong-pocket `record_not_held`, `at` as `nack_note`, and, on a first **and on a repeated** successful mark, renewing the lease, returning its new deadline and advancing `latest` (a repeated nack keeps the first nack's time). On a first mark it also clears `lease.consecutive_expiries` (`1102`, `1217`). | Board slices 3 and 4 |
| `1545 to 1710` (`1670 to 1702`) | Six `Freed` fates, shed order, dead-letter stamps, whole lease end | `record-queue.allium` (fates), `pocket.allium` (placement); `Board` routes `ShedVersion` items into ordered `Discard` (`shed_at = ended_at`, `expires_at = ended_at + discard_ttl`) and `DeadLetter` (`nacked_by`, `nacked_at`, `expires_at`) whole (`1992 to 2006`). | Board slices 2 to 4 |
| `1828 to 1844`, `1874 to 1879` | `OneRecordPerKeyPerPocket`, `OneRememberedRankPerKeyPerPocket`, `RecordAboveRememberedRank`, `UniquePocketPosition` | First three move to `record-queue.allium`; `UniquePocketPosition` moves to `pocket-queue.allium`. | `T106`, Board slice 1 |
| `1846 to 1872`, `1887 to 1891` | `OneActiveLeasePerPocket`, `OneActiveLeasePerConsumer`, `OutstandingOnlyWhileLeased`, `MarkedPocketHasNoExpiries`, `PocketPositionsBelowNext` | `Board`, rewritten via `pocket.is_held`, active lease `consecutive_expiries`, and `position != null`. | Board slices 1 to 4 |
| `1881 to 1885`, `1893 to 1925`, `1950 to 1954` | `UniqueRecordPosition`, `RecordPositionsBelowNext`, `ArrivalPositionUnoccupied`, `UniqueArrivalPosition`, `ArrivalPositionsBelowNext`, `HeldNackNotAfterLatest` | `Board` (`NumbersRise` and `nack_note <= latest`). | Board slices 1 to 3 |

**Checker limit and proof:** A green `just check-specs` does **not** prove agreement; the
three-folder gate passed with unmodified `pachinko.allium` beside the relocated drafts, and
`allium plan` ignores imports (`Justfile`, lines 548 to 561). Proof comes from this map plus
**two worked traces** in hand-back notes reviewed under §14: (1) a publish refusal trace:
`rank_out_of_range`, then `invalid_record_name`, both before the pocket is looked up, and
then `equal_rank`, which the pocket judges by the stored or the remembered rank. An invalid
name is refused before the clock is read, and none of the three changes `latest`, and (2) a
mixed-mark hold-end trace (unsettled deferred, acked leaving, nacked deferred, across
`Board`, `Pocket`, and `RecordQueue` to ordered `Discard` and `DeadLetter` entries with all
their times, and the remembered rank).

## Design decisions and constraints

### Commit 1: stub crate (`crates/pocket`), gates, and decision `0043`

- Create `crates/pocket/Cargo.toml` like `crates/record-queue/Cargo.toml` (lines 1 to 36)
  with `name = "pocket"`, `[lints] workspace = true`, `docs.rs` metadata,
  `[features] testing = []`, and no dependencies (`just deps-unused` runs
  `cargo shear --locked --offline` at `Justfile`, lines 490 to 491, failing on unused stub
  dependencies).
- Create `crates/pocket/clippy.toml` mirroring root `clippy.toml` and
  `crates/libpachinko/clippy.toml`'s `effect:` entries (`scripts/check-effects.sh`, lines
  146 to 190), citing decisions `0008` and `0043`, plus `crates/pocket/src/lib.rs` like
  `crates/libpachinko/src/lib.rs` (lines 1 to 19) exporting `version()` with doc and unit
  tests.
- Wire `crates/pocket` into the gates (`50fb6b3`): `Justfile` (`test-doc-default` 221 to 223
  adding `cargo test --doc --package pocket --locked`, no graph check; `metrics` 395 to 398;
  `site` 461); `scripts/check_manifests.py` (`FORBIDDEN_DEPS`, 60 to 65: forbid `pocket` ->
  `libpachinko`/`pachinko`/`record-queue-py`, and `record-queue`/`record-queue-py` ->
  `pocket`) with `tests/scripts/test_check_manifests.py`; `scripts/check-effects.sh` (147,
  164, 195, 301); and `scripts/check_public_api.py` (`WORK_CRATES`, 20). Leave the
  specification checks for commit 2: `crates/pocket/specs/` does not exist before it.
- Write `docs/decisions/0043-pocket-crate-and-libpachinko-py.md` (next number at
  `docs/decisions/README.md`, line 60) recording the crate layout, and register it in
  `docs/decisions/README.md` and `docs/manifest.yml`.
- **Network recipes:** adding `crates/pocket` updates `Cargo.lock`, so `just lock`
  (`Justfile`, 98 to 103, `[group('network')]`) — and `just sync` (91 to 96) on a cold cache
  — requires maintainer leave. Commit 1 contradicts nothing and may land alone if the
  session runs out.

### Commit 2: the four specifications and contradicting decision clauses

- Copy `pocket.allium` and `pocket-queue.allium` from `a406fa2` into
  `crates/pocket/specs/pocket.allium` and `docs/specs/pocket-queue.allium`, drop `DRAFT`
  wording, apply the rulings and team choices (marking `next_number + 1` overflow as
  team-proposed), and set `use` paths to `../../record-queue/specs/record-queue.allium` and
  `../../crates/pocket/specs/pocket.allium`.
- Wire the new folder into the specification checks (`50fb6b3`): `Justfile` (`check-specs`
  523 to 526, passing `docs/specs/ crates/pocket/specs/ crates/record-queue/specs/` to the
  first `alliumpy gate` call; `_resolve-spec` 532 to 546), `scripts/check_specs.py`
  (`SPEC_GROUPS`, 385 to 391), and `tests/scripts/test_check_specs.py`
  (`test_real_docs_specs_passes`, 65 to 69, looping over the three folders like lines 71 to
  81). With the two drafts moved and their `use` paths changed, the gate passes over these
  three folders at `50fb6b3`, and fails with `allium.use.unresolvedPath` if
  `crates/pocket/specs/` is left out.
- Cut over `docs/specs/pachinko.allium` per
  `.scratch/research/pocket-and-pocket-queue/README.md` (`932cddd`) and the duty map,
  leaving seeing a parked pocket and deleting a pocket open. Remove
  `"the deployment's one queue everywhere else"` from
  `crates/record-queue/specs/record-queue.allium` (line 38). Amend contradicting clauses in
  decisions `0019`, `0023`, `0026`, `0038`, and `0041`.

### Commit 3: handbook pages and SVG drawings

- Update `scripts/diagrams.py` (lines 1154, 1160, 1169) and run `just diagrams`. Update only
  handbook text made untrue by commits 1 and 2, keeping `AGENTS.md` under 300 words (230
  words at `50fb6b3`), and leave `.pre-commit-config.yaml` (101 to 108) untouched.

## Files touched

| File | Change |
| --- | --- |
| `crates/pocket/Cargo.toml`, `crates/pocket/clippy.toml`, `crates/pocket/src/lib.rs` (new) | stub crate, effect bans, `version()` with tests |
| `Cargo.lock` | register `pocket` via `just lock` (maintainer leave) |
| `crates/pocket/specs/pocket.allium`, `docs/specs/pocket-queue.allium` (new) | adopted specifications from `a406fa2` |
| `docs/specs/pachinko.allium`, `crates/record-queue/specs/record-queue.allium` | board, `held`, lease-count, and delegated record/rank cutover |
| `docs/decisions/0043-pocket-crate-and-libpachinko-py.md` (new), `docs/decisions/README.md`, `docs/manifest.yml` | record and register the crate layout |
| `docs/decisions/0019-service-runtime-tokio-and-http.md`, `docs/decisions/0023-pocket-order.md`, `docs/decisions/0026-clock-model.md`, `docs/decisions/0038-shed-listing-and-new-pocket-first.md`, `docs/decisions/0041-record-queue-crate-and-python-bindings.md` | amend contradicting clauses |
| `Justfile`, `scripts/check_specs.py`, `scripts/check_manifests.py`, `scripts/check-effects.sh`, `scripts/check_public_api.py` | wire `crates/pocket` and three-folder spec group |
| `tests/scripts/test_check_specs.py`, `tests/scripts/test_check_manifests.py` | loop three-folder `gate_set` and test `pocket` deps |
| `scripts/diagrams.py`, `docs/decisions/0019/owner-task.svg`, `docs/decisions/0023/pocket-states.svg`, `docs/project/terminology/queue.svg` | update source and regenerate SVGs |
| `AGENTS.md`, `CHANGELOG.md`, `docs/README.md`, `docs/project/repository-map.md`, `docs/project/terminology.md`, `docs/explanation/architecture.md`, `docs/explanation/specifications.md`, `docs/how-to/work-with-the-specs.md`, `docs/reference/configuration.md`, `docs/reference/quality-gates.md`, `docs/reference/testing.md` | update text made untrue by commits 1 and 2 |

## Steps

1. Pick up from `main` after `T103` merges (`.scratch/tickets/CONVENTIONS.md` §11:
   `just initialize`, baseline `just check`).
2. **Commit 1:** get leave for `just lock` (and `just sync` if needed), scaffold
   `crates/pocket`, relock `Cargo.lock`, wire the crate gates and their tests, write
   decision `0043`, and pass `just check`.
3. **Commit 2:** wire the specification checks, cut over the four specifications using
   `tend` against the duty map, amend the five decisions, write both traces, and pass
   `just check-specs`.
4. **Commit 3:** update `scripts/diagrams.py`, run `just diagrams`, and update only untrue
   handbook pages, `AGENTS.md`, and `CHANGELOG.md`.
5. Run verification, complete §14 review, record outputs and verdicts in hand-back notes,
   set `status: done`, and ask before pushing.

## Acceptance criteria

- The rulings on publish, out-of-state calls and repeated rules appear in the
  specifications, decision `0043` records the crate layout, team choices are labelled, and
  seeing a parked pocket and deleting one stay open.
- `crates/pocket` passes `just effects`, `just public-api`, `just test-doc-default`,
  `just metrics`, and `just deps-unused`, with symmetric tests in
  `tests/scripts/test_check_manifests.py`.
- `just check-specs` and `just check-agents` pass (including the three-folder loop in
  `test_real_docs_specs_passes`), and hand-back notes hold both worked traces.
- All six decisions, three SVGs, `AGENTS.md` (under 300 words), and listed handbook pages
  pass `just check` with a clean worktree.

## Review

One §14 checkpoint after `just check` is green and before pushing: two read-only reviewers
(`conformance` and `breakage`) in parallel under `ai_tmp/review/T104-1/` check the three
commits, duty map, and traces.

## Verification

`just check-specs`, `just effects`, `just public-api`, `just test-doc-default`,
`just check-agents`, `just check-docs`, then `just check`.
