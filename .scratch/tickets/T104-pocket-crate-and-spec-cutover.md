---
id: T104
title: "Create the pocket crate stub and cut over the pocket, pocket-queue, and board specifications"
status: done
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

## Hand-back notes

Quoted outputs are from commit `862fc94`, unless a line names another commit. The commit after it
changes only this ticket. `origin/main` was still at `f5012bd` when it was last fetched, on
2027-01-01, so there was nothing to merge.

- **Baseline:** `just check` at `f5012bd`, before any edit: "All checks passed and the worktree is
  unchanged."; "242 passed" in the Python tests.
- **Commits:** `2f23ace` (crate, gates, decision `0043`), `c081c29` (specifications and decisions),
  `7413b4f` (handbook and drawings), two after review, `a9e16b9` and `34fdb00`, and two after Copilot's
  review of the pull request, `5765f6f` and `862fc94`.
- **Duty map:** built from the deletion, not from this ticket's table. A script compared it with the
  lines and the declared names that left `docs/specs/pachinko.allium`, and found none without a row.
  All three reviewers then looked for a lost duty, one of them without the map, and found none.

### Allowed by the maintainer on 2027-01-01, by question dialog

- One run of `just lock`. It added one entry to `Cargo.lock`, `pocket 0.1.0`, and left `pixi.lock` as
  it was.
- Changes in five files outside "Files touched", because the cutover made their text untrue:
  `README.md` (lines 11 and 40), `CONTRIBUTING.md` (39), the comment in `rustqual.toml` (28 and 29),
  and decisions `0020` and `0027`.

### Ruled by the maintainer on 2027-01-01, at the push

- The counter's limit, and a pocket that takes any text as its key: keep both.
- On the board's answers read ahead: "imo, the board should have its own specs that are independent of
  the pockets. it is another layer of abstraction. Each distinct layer should have its own specs that
  focus on modeling from that perspective." The maintainer then chose to land this pull request as it
  is, and to give the new shape a ticket of its own before any board code. `T105` and `T106` do not wait
  for it, and `pocket.allium` may go on importing `record-queue.allium`.

### Differences from this ticket

- `NackedHasItsTime` is not dropped. `HeldNackNotAfterLatest` also says that a nacked record has its
  time, because the note is optional in `record-queue.allium` and nothing else says so.
- `DeferredArrivedAfterHeld` stays as an expression on the board. `NumbersRise` is prose, and
  `record-queue.allium` accepts any arrival.
- The waiver `missingSourceHint` on `Consumer` is gone. The checker asks for a source only in a module
  that imports nothing, and `just check-specs` refuses a waiver that is not needed.

### Choices of the team, not the maintainer's

- **Answers read ahead.** A rule sometimes needs the answer of the call that it makes, for example the
  number that a revived pocket takes. It reads that answer through a `deferred` specification, defined
  only by reference to the rules of the other module. Rejected: a field that keeps the caller's facts
  during the call, because only `parked` is stored; and judging ranks and marks again in the caller,
  because the repeats had to go. The rule also makes the call, except that it only reads which pocket is
  next: asking changes nothing, and a question beside the pull would be asked too late.
- **The counter's limit.** `next_position` is at most 2^63 - 3 before a publish or a release. Beyond
  that the board promises nothing about either. At a million numbers a second that is about 290,000
  years away. Rejected: a new refusal, which every publisher would have to handle.
- The pocket creates its own record queue, with an optional rank memory, as `T105` and `T106` have it.
- One rule each for an ack and for a nack covers the first mark and a repeat. On a repeat the count of
  lapses is 0 already, so a caller sees no difference.

### Verification

| Command | Exit | Result |
| --- | --- | --- |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.43% |

The commands that "Verification" names are recipes of `just check`. They printed in that run:

| Recipe | Result |
| --- | --- |
| `just check-specs` | "4 files, 0 errors, 0 warnings, 0 info, 0 findings, 0 unreadable: passed", the same for 2 files, and "all waivers and config references verified" |
| `just effects` | "libpachinko, record-queue and pocket name none of 8 banned crates and use none of 121 banned std APIs" |
| `just public-api` | "verified libpachinko, pachinko, record-queue, pocket and 6 fixture probes (format_version 61)" |
| `just test-doc-default` | "1 passed; 0 failed" for `pocket` |
| `just deps-unused` | "no issues found" |
| `just check-agents` | "all checks passed"; `AGENTS.md` has 232 words |
| `just check-docs` | "Validated 57 pages and 57 canonical topics." and "compared 27 SVGs" |
| `just test` | "59 tests run: 59 passed, 0 skipped" |
| `just py-test` | "242 passed" |

Each gate that now covers `pocket` was also seen to fail. At `2f23ace` the builder broke the crate in a
copy: a clock read, a ban left out of its `clippy.toml`, a deeply nested function, a dependency on
`libpachinko`, a type without a doc example, a false doc example and an unused dependency. At
`7413b4f` a reviewer repeated this with other faults. Every one was caught. `just check-specs` fails
with `allium.use.unresolvedPath` if `crates/pocket/specs/` is left out.

**What the gate does not see.** The pinned checker passes an undeclared `deferred` name, a misspelt
argument, enum value or field across modules, and a value that `ensures` reads too late. The handbook
says so now. A scratch script checked these
over the four specifications at `862fc94`, and found nothing: 37 calls, 113 enum values, 21 answers read
ahead and 634 fields. It first caught a planted mistake of each kind. It is not in the repository.

### The two worked traces, and the answers read ahead

Each reference is a file and the line where the rule starts, at `862fc94`. B is
`docs/specs/pachinko.allium`, PK `crates/pocket/specs/pocket.allium`, PQ
`docs/specs/pocket-queue.allium`, RQ `crates/record-queue/specs/record-queue.allium`. Times are
seconds; `discard_ttl` and `dead_letter_ttl` are 12 hours, 43,200 s.

#### Trace 1: three publishes that are refused

Before: pocket `tenant/a` is idle (`position` null, not parked). Its record queue has no record and
remembers `k1` at rank 7. `next_position` is 9, `latest` is 100, the clock reads 130.

| Publish | Rule | Looked at, in order | Answer |
| --- | --- | --- | --- |
| `tenant/a`, `k1`, rank 2^63 | `RefusePublishRankOutOfRange` B 711 | `valid_rank` false. No name, pocket or clock | `rank_out_of_range` |
| `tenant/a`, `x/y`, rank 2^63 | the same | The rank comes first, so the bad name is not reported | `rank_out_of_range` |
| `tenant/a`, `x/y`, rank 7 | `RefusePublishInvalidRecordName` B 721 | `valid_rank` true, `valid_record_name` false ("/" in a record key). No pocket or clock | `invalid_record_name` |
| `tenant/a`, `k1`, rank 7 | `RefusePublishEqualRank` B 732 | Rank and name valid; the pocket exists; `to_publish(pocket, k1, 7, 9, payload)` has `refusal` = `core/equal_rank` | `equal_rank` |

The last one, all the way down:

| Step | Where | What happens |
| --- | --- | --- |
| 1 | B 732 | Calls `pockets/Publish(pocket, k1, 7, next_number: 9, payload)` |
| 2 | PK 311 | `position` is null and 9 is not the last number, so the number is in order. core's answer has a refusal. Calls `core/Publish(…, arrival: 9)` and changes nothing |
| 3 | RQ 428 | No record `k1`; the remembered rank is 7 and equal. Emits `Refused(equal_rank)` |
| 4 | B 732 | Answers `Refused(tenant/a, k1, equal_rank)` |

The accepting rules stay out: `PublishShedsNothing` B 641 and `PublishShedsVersion` B 670 need
`refusal = null`, and `PublishIntoNewPocket` B 610 needs no such pocket. After: `next_position` 9,
`latest` 100, the pocket idle. None of the refusing rules has a `let at`, so none reads the clock.
With a stored record `k1` at rank 7 the last row is the same, by the first half of step 3's guard.

#### Trace 2: the end of a hold with mixed marks

Before: pocket `tenant/a`, `position` 0, `next_position` 4, `latest` 0. Records `k1` at 1, `k2` at
2, `k3` at 3, each at rank 1 with payload `a1`, `b1`, `c1`. No remembered rank.

| Time | Call | Rules | State afterwards |
| --- | --- | --- | --- |
| 10 | `Pull(c1, 3)` | B 809, PQ 50, PK 331, RQ 455, RQ 516 | Lease L, `consecutive_expiries` 0. k1, k2, k3 held. `latest` 10 |
| - | Publish `k1` rank 2, `a2` | B 641, PK 244, RQ 387 | `a2` deferred at 4. `used` 1, `next_position` 5. No clock read |
| 20 | `Ack(L, tenant/a, k2)` | B 905, PK 359, RQ 540 | k2 acked. `latest` 20 |
| 25 | `Nack(L, tenant/a, k3)` | B 1013, PK 370, RQ 604 | k3 nacked, `nack_note` 25. `latest` 25 |
| - | Publish `k3` rank 2, `c2` | as for `k1` | `c2` deferred at 5. `used` 1, `next_position` 6 |
| 28 | `Nack(L, tenant/a, k3)` again | B 1013, PK 370, RQ 618 | The note stays 25. The lease is renewed. `latest` 28 |

Then, at 30, `Release(c1, L)`:

| Step | Where | What happens |
| --- | --- | --- |
| 1 | `ReleaseEndsLease` B 1182 | `at` = max(30, 28) = 30. Calls `EndHold(pocket, move, 6)` |
| 2 | PK 427 | 3 records, and 1 that the end removes (`k2`: marked, nothing deferred; `ending_records` PK 130). 3 > 1, so `position` is 6 and the fate is `queued`. Calls `core/End` |
| 3 | RQ 686 | Takes k1, k2, k3, by position |
| 4 | k1: RQ 729 | Unsettled, deferred. Sheds rank 1 `a1` as superseded. `k1` is queued at 1 with rank 2 `a2` |
| 5 | k2: RQ 756, RQ 847 | Acked, nothing deferred. The record goes, and rank 1 is remembered for `k2` |
| 6 | k3: RQ 811 | Nacked, deferred. Sheds rank 1 `c1` as nacked, note 25. `k3` is queued at 5 with rank 2 `c2`. The key has not left, so no rank is remembered |
| 7 | B 1182 | Fate `queued`, so one number is used: `next_position` 7. Lease released, `ended_at` 30, `latest` 30. Answers `Released(…, queued)`. Emits `LeaseEnded(L, [k1, k3], 30)` |
| 8 | `KeepShedVersions` B 1350 | In the order of the list: the two entries below |

| Entry, in this order | Key, rank, payload | Times and consumer |
| --- | --- | --- |
| 1. `Discard`, superseded | `k1`, 1, `a1` | `shed_at` 30, `expires_at` 43,230 |
| 2. `DeadLetter` | `k3`, 1, `c1` | `nacked_by` c1, `nacked_at` 25, `expires_at` 43,230 |

After: the pocket is queued at 6 with `k1` at 1 and `k3` at 5, and remembers `k2` at rank 1. No
lease is active, no count of lapses is kept. Invariants: every number is below 7; 1 and 5 differ (B
1544); `k2` has no record, so no record is at or below its remembered rank (RQ 877).

**If the lease lapses instead,** at a tick at time T: `LeaseLapses` B 1252, then
`LeaseExpiryKeepsPlace` B 1291 (0 + 1 < 3), then `EndHoldKeepsPlace` PK 417. Steps 3 to 6 and 8 are
the same with T for 30. The pocket keeps position 0, no number is used, and the lease facility keeps
the count 1 (B 230).

#### Answers read ahead

The definition is in B, "Calls to a pocket" (B 533), and in PK, "Answers read ahead" (PK 159). n is
the number that is offered. The board takes it in a `let`, so that the answer and the call get the
same one. It reads `to_ask` without a call, because asking changes nothing.

| Answer | Branch | The callee's rule | What the caller does |
| --- | --- | --- | --- |
| `RecordQueueAnswers.to_create` (PK 186) | always | RQ 310, RQ 317 | Keeps `queue` as the pocket's own |
| `RecordQueueAnswers.to_publish`, pocket in line | new_key | RQ 338 | PK 244: used 1 |
| | superseded, nothing shed | RQ 387 | PK 244: used 1 |
| | superseded, a version shed | RQ 360 | PK 244: used 0 |
| | stale | RQ 406 | PK 244: used 0 |
| | refusal equal_rank | RQ 428 | PK 311: nothing |
| `RecordQueueAnswers.to_publish`, pocket idle or parked, n not the last number | new_key | RQ 338 | PK 272: record n, pocket n + 1, used 2 |
| | superseded, a version shed (parked only) | RQ 360 | PK 272: pocket n, used 1 |
| | superseded, nothing shed | RQ 387 needs a held record | Cannot happen: PK 140, and an idle pocket has no record |
| | stale | RQ 406 | PK 244: used 0, not revived |
| | refusal equal_rank | RQ 428 | PK 311: nothing, not revived |
| the same, n the last number | not asked | none | PK 299: refused before core is called |
| `PocketAnswers.to_create` | refusal null | PK 186 | B 610: `next_position` + 2, `created` |
| | refusal number_out_of_range | PK 210 | No rule. It needs n = 2^63 - 1, and the board's limit is 2^63 - 3: B 564 |
| `PocketAnswers.to_publish` | shed null: outcome new_key or superseded | PK 244, PK 272 | B 641: converts the outcome, `next_position` + used. `latest` stays |
| | shed not null: outcome superseded or stale | the same two | B 670: converts the outcome, `next_position` + used, a `Discard`, `latest` |
| | refusal equal_rank | PK 311 | B 732: refuses, nothing else |
| | refusal number_out_of_range | PK 299 | No rule: the same limit, B 564 |
| `PocketQueueAnswers.to_ask` | a pocket | PQ 50 | B 809: claims it |
| | pocket null | PQ 58 | B 854 |
| `PocketAnswers.to_pull` | records, pocket queued | PK 331, RQ 455 | B 809: lease and batch. The limit is 1 or more, and so is the cap |
| | limit below 1, pocket queued: no records, core answers `NothingHeld` | PK 331, RQ 473 | The board never gets here: B 863 answers a limit below 1 without a lease. Other code gets an empty list (PK 328) |
| | records, maybe none, pocket held | PK 337, RQ 491 | B 785: renews the lease, also for an empty batch |
| | refusal pocket_not_claimable | PK 348 | Cannot happen: the front is queued, and a leased pocket is held (B 1510) |
| `PocketAnswers.to_ack` | refusal null | PK 359, RQ 540 or RQ 553 | B 905: renews the lease, count 0, `latest` |
| | record_not_held | RQ 583 | B 973: refuses, nothing else |
| | mark_conflict | RQ 592 | B 993: refuses, nothing else |
| | not_held | PK 382 | Cannot happen: B 1510 |
| `PocketAnswers.to_nack` | refusal null | PK 370, RQ 604 or RQ 618 | B 1013: as for an ack; the note is `at` |
| | record_not_held | RQ 648 | B 1085: refuses, `latest` stays |
| | mark_conflict | RQ 657 | B 1110: refuses, `latest` stays |
| | not_held | PK 388 | Cannot happen: B 1510 |
| `PocketAnswers.to_end_hold`, move | fate queued | PK 427 | B 1182: uses 1 number |
| | fate idle | PK 439 | B 1182: uses none |
| `PocketAnswers.to_end_hold`, keep | fate queued | PK 417 | B 1291: keeps the count + 1 |
| | fate idle | PK 439 | B 1291: keeps no count |
| `PocketAnswers.to_end_hold`, park | fate parked | PK 450 | B 1263: keeps no count |
| `PocketAnswers.to_end_hold`, any | shed | RQ 686 | B 1350, through `LeaseEnded` |
| | refusal not_held | PK 461 | Cannot happen: B 1510 |

### Reviews

One checkpoint, as §14 asks, with a second round for the fix of the high finding. Builder: Claude Code,
Claude Opus 5.6. Triage: a separate Claude Opus 5.6 session that neither wrote nor reviewed the change.
That session had accepted the first wording of the counter's limit before the review, so the finder of
C1 checked its fix.

| Reviewer | Model | Lens |
| --- | --- | --- |
| Codex CLI (Sol) | `gpt-6.2-sol`, high | conformance, and round 2 |
| Antigravity CLI (Neon) | Gemini Neon, high | breakage, with faults planted in a scratch copy |
| GitHub Copilot CLI | Claude Sonnet 5.5 | its own `/review`, by reading only |

Round 1, at `7413b4f` (`ai_tmp/review/T104-1/verdicts.md`): ten findings, nine of them distinct.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| C1, B1: nothing said what holds when the board's counter reaches the end of its 64-bit range | high (Sol), medium (Neon) | Valid in part, treated as high. The limit is now exact. No new refusal: see the team's choices |
| C2: the pocket's contract demanded a valid key from every caller | medium | Valid. A pocket never reads the form of its key, so that is the board's own invariant |
| B2: two types named `PublishOutcome` in one answer | medium | Valid. The rules now convert one to the other |
| C3: a pull with a limit below 1 from a queued pocket | low | Valid. Code answers it with an empty list |
| C4: "every rule that reads the clock" stamps | low | Valid. Only an accepting rule does |
| C5: the record queue sent the order of the pockets to the board | low | Valid for that line. Sol withdrew the rest |
| B3: the handbook did not list these gaps of the checker | low | Valid. Added |
| B4: a lease's count of lapses had no lower bound | low | Valid. Added |
| F1: `nacked_at` is set from a `String?` | low | Rejected. `record-queue.allium` states it under "Opaque types" |

Round 2, the fixes only, at `a9e16b9` (`ai_tmp/review/T104-1-2/verdicts.md`), by Sol: all fixes hold, and
two low findings on wording, both valid. C1a: say that the limit is tested before each publish or
release. C2a: the board checks a record name before a publish, not before every call. Fixed in
`34fdb00`, which the triage session checked. No third round.

Copilot's review of the pull request, at `14a43b1`: three comments. The reviews above had missed the first.

| Comment | Severity | Verdict and reason |
| --- | --- | --- |
| Four rules offered a pocket `next_position` after they had raised it | high | Valid. An argument of a call in `ensures` reads the state after the rule. The traces had used the number that was meant, and so hid it. Fixed in `5765f6f` with a `let` |
| The pocket did not say in which order it shows its held records | high | Valid. The board promises that order. Fixed in `5765f6f` |
| `just test-doc-default` does not check that `pocket/testing` stays off | medium | Not for this ticket, which says "no graph check". `T106` adds it. It could not fail today: `pocket` has no dependency, and no crate depends on it |

The builder then looked for the first fault in all 95 rules of the four specifications, and found one more
of its kind: a claim asked which pocket is next beside the pull that changes the answer. Fixed
in `5765f6f` too. GitHub Copilot CLI, by reading only and without the builder's list, then read the same 95
rules at `5765f6f` and found no other.

### Left for later tickets

- **`T105` and `T106`:** nothing in them was found to be wrong. Two things to know: the checker has the
  same blind spot for `libpachinko-py.allium`, which will import two modules; and a queued pocket answers
  a pull with a limit below 1 with core's `NothingHeld`, which both tickets already turn into an empty
  list or vector.
- **Board slice 1** settles how the board keeps every shed version if dropping an acked payload panics.
  The specification states the duty and leaves the way open. Its counter should use checked addition.
- **The board's specification as a layer of its own** gets its own ticket, after this one and before board
  slice 1. Once the file imports nothing, the checker asks for a waiver on `Consumer` again.
- **A gate for calls across modules** would close the checker's blind spot for good.
- `README.md` lines 5 and 49 name `docs/specs/pachinko.allium` alone as the specification. That is not
  false, but it is incomplete.
- Still open, as the maintainer wished: seeing a parked pocket, and deleting one.
