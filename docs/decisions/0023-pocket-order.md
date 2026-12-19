---
title: "Decision 0023: Where the pocket order lives"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_pocket_order]
requires: []
---

# Decision 0023: Where the pocket order lives

> **Status: accepted (ruled 2026-12-05 and 2026-12-06 under `tickets/T40-pocket-order-model.md`).**
> Model B1 (`Pocket.position: Integer when status = queued | leased`) is adopted. The change lands
> in `tickets/T49-pocket-position-when-active.md`; T40 changed no specification, crate, double or
> Quint file itself.

## Context

In [`pachinko.allium`](../specs/pachinko.allium), every `Pocket` declares an unconditional
`position: Integer` allotted from `Queue.next_position` (the same counter records draw from).
`PullClaimsFrontPocket` selects the queued pocket with the smallest `position`, while an idle or
parked pocket keeps the stale position it last held, which no rule reads and revival replaces.

Finding 12 of `double/SPEC-NOTES.md` (note `N27`, scenario `S055`) asked whether an idle pocket's
position means anything. On 2026-11-24 the maintainer did not rule on that narrow question and
widened it instead (recorded in `tickets/T40-pocket-order-model.md`, not a verbatim quote):

> Should `position` be a property of the Pocket at all, or a concern of the Queue the pockets sit
> in?

Constraints fixed on 2026-11-24:

- **Pockets only.** `Record.position`, `Record.deferred_position`, and how a pocket's records are
  ordered are out of scope. Where a candidate model removes pocket positions from
  `Queue.next_position`, this record states the effect on records' absolute positions and on
  `tickets/T47-start-rule-and-config-bounds.md` without proposing any change to record ordering.
- **Pre-widening leaning (position-on-`Pocket` branch only).** Before widening the question, the
  maintainer selected "clear it on idling" (`position` becomes absent while idle). That was a
  leaning for the position-on-`Pocket` branch alone, not a ruling on the wider question, and it
  left parked pockets open until the ruling on open point 2 below.

See [Terminology](../project/terminology.md) for the domain vocabulary,
[Architecture](../explanation/architecture.md) for the library and service structure, and
[Testing](../reference/testing.md) for the scenario catalog (`S011`–`S016`, `S022`, `S055`, `S060`,
`S075`, `S092`).

## The models compared

Four model families were evaluated, with sub-variants separated wherever a design choice changes
behaviour, invariants, or expressiveness:

| Model | Where the pocket order lives | What `Pocket` carries | What holds a leased pocket's place for a lapse |
| --- | --- | --- | --- |
| **A** | On `Pocket` (as today) | `position: Integer` in every state | `Pocket.position` (untouched on claim and lapse; stale on idle and parked) |
| **B1** | On `Pocket`, lifecycle-scoped (queued and leased) | `position: Integer when status = queued \| leased` | `Pocket.position` (cleared to `null` on idling **and** parking) |
| **B2** | On `Pocket`, lifecycle-scoped (queued, leased and parked) | `position: Integer when status = queued \| leased \| parked` | `Pocket.position` (cleared to `null` on idling only; stale on parked — literal leaning) |
| **C1** | On `Queue`, queued-only list | No `position` field | None: claim removes pocket from `Queue.pocket_order: List<Pocket>`; lapse prepends to front |
| **C2** | On `Queue`, queued-and-leased list | No `position` field | `Queue.pocket_order: List<Pocket>` keeps the pocket in its slot while `leased`; release moves to back; idle/park removes it |
| **D1** | On `Queue`, entries for queued and leased pockets | No `position` field | `entity PocketOrderEntry { queue: Queue, pocket: Pocket, position: Integer }` stays alive while `queued` or `leased`; removed on idle/park |
| **D2-on-lease** | On `Queue`, queued-only entries; active `Lease` carries saved position | No `position` field | Entry removed on claim; `Lease.pocket_position: Integer when status = active` holds the saved position while leased and is cleared on all 5 lease-ending rules; lapse recreates entry from it |
| **D2-no-save (back-insertion)** | On `Queue`, queued-only entries | No `position` field | None: entry removed on claim; non-parking lapse allots a fresh position from `Queue.next_position` |
| **D2-no-save (front counter)** | On `Queue`, queued-only entries + decreasing `Queue.front_position` | No `position` field | None: entry removed on claim; non-parking lapse allots from a separate decreasing `Queue.front_position` |

### Allium 3 language constraints

Verified against `allium-skill-reference/allium/language-reference.md`:

- **State-dependent presence (`when`) vs optional (`T?`):** Under "Entities > Field types >
  Compound types" (line 360) and "State-dependent field presence (`when` clause)" (lines 372–493),
  `T?` is reserved for genuinely optional fields, while fields whose presence depends on lifecycle
  state use `when`. `Pocket.status` already has a `transitions` block (validation rule 7g, line
  1930), and [`pachinko.allium`](../specs/pachinko.allium) already uses `when` on `Record` and
  `Lease`. With `when`, the checker enforces setting on entry (rule 7h), clearing on exit (rule
  7i), no obligation on internal transitions (rule 7j), guarded access (rule 7k), and guarded
  invariant quantification ("Invariants > Checking semantics", line 1388). Using `Integer?`
  instead loses those static checks and needs two extra invariants.
- **Ordered collections (`Sequence<T>` and `List<T>`):** Under "Entities > Relationships" (line
  612), relationships currently produce unordered `Set` and declaration syntax for ordered
  relationships (`Sequence`) is pending a follow-up ALP. Under "Expression language > Collection
  operations" (lines 1033–1080), "Literals" (line 1229), and validation rules 14a and 58–60 (lines
  1944, 2012–2016), built-in dot-methods are limited to `.count`, `.any()`, `.all()`, `.first`,
  `.last`, `.unique`, `.add()`, and `.remove()`, `+` and `-` on ordered collections yield an
  unordered `Set<T>` (rule 59), `.add()`/`.remove()` are unordered relationship mutations, and
  list literals are the only built-in way to construct `List<T>`. Mutating a `Queue.pocket_order:
  List<Pocket>` therefore requires free-standing black-box functions ("Black box functions", lines
  1233–1253), such as `append` and `without` (and `prepend`/`tail` under C1). Checking Model C2
  against the pinned Allium 3.6.1 binary confirmed that `queue.pocket_order where status = queued`
  preserves ordering for `.first` without diagnostics.

### Comparison across the dimensions

| Dimension | A (today) | B1 (adopted) | B2 (literal leaning) | C1 (queued list) | C2 (queued+leased list) | D1 (entries, Q+L) | D2-on-lease | D2-no-save (back / front) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`Queue.next_position` allots** | Pockets + records | Pockets + records | Pockets + records | **Records only** | **Records only** | Pockets + records | Pockets + records | Back: pockets, records + lapses; Front: shared + 2nd `front_position` |
| **Record absolute positions / 6 N04–N16 rows** | Unchanged | Unchanged | Unchanged | **Shift down by 1+** | **Shift down by 1+** | Unchanged | Unchanged | Back: shift after lapses; Front: unchanged (adds 2nd T47 start) |
| **"Where does this pocket stand?" (Q / L / I / P)** | pos / pos / stale / stale | pos / pos / `null` / `null` | pos / pos / `null` / stale | list / none / none / none | list / list / none / none | entry / entry / none / none | entry / lease / none / none | entry / none / none / none |
| **Spec black boxes for pocket order** | `min_by` (1 rule) | `min_by` (1 rule) | `min_by` (1 rule) | `append`, `prepend`, `tail` (6 rules) | `append`, `without` (7 rules) | `min_by` (1 rule) | `min_by` (1 rule) | `min_by` (1 rule) |
| **Pocket-order invariants** | 2 | 2 (guarded) | 2 (guarded) | 2 (list set-eq, unique) | 2 (list set-eq, unique) | 5 (2 pos + 3 linkage) | 8 (3 linkage + 5 cross-entity pos) | Back: 5; Front: 7 |
| **Static checker enforces clear on idle/park?** | N/A | **Yes (rule 7i)** | Idle only | No (black box) | No (black box) | No (separate entity) | Lease only; not entry | No (separate entity) |
| **Rust `crates/libpachinko`** | None | `Pocket.position: Option<Position>`, `Pockets.order` stays O(log N) `BTreeSet`; `PocketView`, fixture, walk, `S055`, `S092` | Same as B1 except parked unchanged (`S092` stays) | `VecDeque<PocketKey>` (O(1)); drops `Pocket.position`; shifts record tests | Naive `Vec` is O(N) at 100k pockets; O(log N) needs either an internal ticket `BTreeSet` (an implementation option) or an augmented balanced sequence tree with stable handles and subtree queued counts; shifts record tests | Separate entries map or `Option<Position>`; +3 fixture checks | `Active` lease gains `pocket_position`; `order` stays queued-only; +6 fixture checks | Drops `Pocket.position`; front counter blocked by unsigned `Position(u64)` |
| **Service `crates/pachinko`** | None | None | None | None | None | None | None | None |
| **Python double `double/`** | `SPEC-NOTES.md` only | `Pocket.position: int \| None` (no default before `consecutive_expiries`) + `__post_init__`; `S055`, controls, `SPEC-NOTES.md` | Same as B1 except parked keeps stale int | `_State.pocket_order`; drops `Pocket.position`; rewrites tests and transcripts | `_State.pocket_order` (Q+L); drops `Pocket.position`; rewrites tests and transcripts | Adds `PocketOrderEntry`; 38 invariants | Adds `PocketOrderEntry` + `Lease.pocket_position` cleared in `lease_end.py`; 41 invariants | Adds `PocketOrderEntry` (+ `front_position`); 38 or 40 invariants |
| **Quint `quint/pachinko.qnt`** | None | Optional `Pocket.position` + guarded invariants | Same as B1 with parked included | `State.pocket_order: List[str]`; rewrites seed/effects/invariants | `State.pocket_order: List[str]` (Q+L); rewrites seed/effects/invariants | `State.pocket_entries: str -> int` + 3 linkage invariants | `pocket_entries` + `Lease.pocket_position` cleared on end + cross-entity invariants | `pocket_entries` (+ `front_position`) |
| **T39 `new_pocket_first` & finding 6 comment** | Works unchanged; comment unchanged | Works unchanged; comment unchanged | Works unchanged; comment unchanged | Needs 2nd list or `without` on claim; comment reworded | Works via filtered `pocket_order`; comment holds | Works via `e.pocket.is_new`; comment holds | Works via `e.pocket.is_new`; comment reworded | Works via `e.pocket.is_new`; comment reworded |
| **If T42 changes lapse behaviour** | Leased becomes stale too (3 stale states) | Back-lapse shrinks `when` to `queued`; lapse-intent reads `leased.position` | Same as B1, parked stays stale | Back-lapse simplifies `prepend` to `append`; lapse-intent has no leased order | Back-lapse collapses C2 to C1; lapse-intent already has leased order | Same as B1 | Back-lapse drops `Lease.pocket_position`; lapse-intent merges 2 entities | Back-lapse aligns with back-insertion; lapse-intent has no leased order |

**Service check:** Searching `crates/pachinko` for `position` (`grep -rn -i 'position' crates/pachinko`,
with positive control `grep -rn -i 'pocket' crates/pachinko` exiting 0) returned zero matches. No
route, body, flag, or service test changes under any model.

**WAL and recovery cost (all models):** WAL and recovery are future work (`tickets/T47-start-rule-and-config-bounds.md`).
Under every model, replaying a raw command log alone is not deterministic because `Queue` reads
`Clock::now()` (`crates/libpachinko/src/queue.rs`, `pull.rs`, `expiry.rs`), draws `LeaseId`s from
`LeaseIds::next()` (`pull.rs`), and depends on tick-versus-action interleaving
([`pachinko.allium`](../specs/pachinko.allium), Lease expiry comment). Deterministic replay
therefore requires logging serialized operations together with recorded effect inputs/results
(timestamps, tick boundaries, drawn lease ids) or state transitions. Beyond that shared
requirement:

- **A, B1, B2, D1, D2-on-lease:** Checkpoints store `next_position` plus one integer per active
  (queued/leased) pocket (B1/D1 omit idle and parked; D2-on-lease stores queued integers on
  entries and leased integers on active leases; A/B2 carry dead integers on idle/parked or
  parked).
- **C1 and D2-no-save (front counter):** Within a single tick with multiple due leases, the
  processing order of lapses changes `pocket_order` (Case 6a) and must be fixed by the log or tick
  rule; checkpoints must store the explicit `pocket_order` list (C1) or `front_position` + queued
  entry integers (front counter).
- **C2:** Replay is insensitive to within-tick lapse order (unlike C1), while checkpoints must
  serialize the explicit ordered list of queued and leased pockets atomically with pocket
  statuses.

## Worked cases

Setup: `config.max_consecutive_expiries = 3`; `Queue.next_position` starts at `0` for concrete
numbers (relative order holds for any start). Pockets `A`, `B`, `C`; records `rA1`, `rA2`, `rB1`,
`rC1` at rank 1; consumers `c1`, `c2`. Each cell shows the **claim order of queued pockets**.

1. **Case 1 (First publish):** `Publish(p, A, rA1, 1, v1)` into an empty queue.
   - Counter models (A, B1, B2, D1, D2-*): `A` at 0, `rA1` at 1, `next_position = 2` -> `[A]`.
   - List models (C1, C2): `pocket_order = [A]`, `rA1` at 0, `next_position = 1` -> `[A]`.
2. **Case 2 (Release with records left):** From `[A, B]`, `c1` claims `A` (unsettled `rA1`), then
   releases.
   - All models -> `[B, A]` (counter models move `A` to 4, `next_position = 5`; C1 appends `A`;
     C2 removes `A` from slot 0 and appends `A`).
3. **Case 3 (Release that idles, then revival):** From `[A, B]`, `c1` claims `A`, acks `rA1`,
   releases (3a: idle), then `Publish(p, A, rA2, 1, v2)` (3b: revive).
   - 3a -> `[B]` for every model (`A.position` stays stale `0` in A; cleared to `null` in B1/B2;
     entry removed in D1; already absent in C1/D2-*, with `lease.pocket_position = null` in
     D2-on-lease; removed from `pocket_order` in C2).
   - 3b -> `[B, A]` for every model (counter models allot `rA2` at 4, `A` at 5,
     `next_position = 6`; list models allot `rA2` at 2, `next_position = 3`, append `A`).
4. **Case 4 (Parking, then revival):** From `[A, B]`, `A` is claimed and lapses 3 consecutive
   times (4a: parked), then `Publish(p, A, rA2, 1, v2)` (4b: revive).
   - A, B1, B2, D1, D2-on-lease, C1, C2 -> 4a: `[B]` (`A.position` stale `0` in A/B2, `null` in
     B1); 4b: `[B, A]` (counter models `next_position`: `4 -> 6`; list models `2 -> 3`).
   - D2-no-save (front counter, starting at `-1`): lapses 1 and 2 put `A` at `-1` and `-2` (ahead
     of `B` at `2`), lapse 3 parks `A` -> 4a: `[B]`, 4b: `[B, A]` (`next_position`: `4 -> 6`,
     `front_position`: `-1 -> -3`).
   - **D2-no-save (back-insertion) — DIFFERS from today:** Lapse 1 puts `A` at `4` behind `B` at
     `2` (`[B, A]`, `next_position = 5`). The next ordinary pull claims `B`, not `A`, so three
     consecutive claims of `A` cannot proceed without extra actions (e.g. holding `B` while `A`
     lapses twice more). Even then, `next_position` reaches at least `6` before parking and `8`
     after revival (`rA2` at `6`, `A` at `7`), rather than `4 -> 6`.
5. **Case 5 (One lapse):** From `[A, B]`, `c1` claims `A` and its lease lapses once (count 1 < 3).
   - A, B1, B2, D1, D2-on-lease, C1, C2, D2-no-save (front counter) -> `[A, B]`.
   - **D2-no-save (back-insertion) — DIFFERS from today:** `A` re-inserts at `4` -> `[B, A]`.
6. **Case 6 (Two-lapse case, both orders):** From `[A, B, C]` (positions `0, 2, 4`), `c1` claims
   `A` and `c2` claims `B`, leaving `C` queued. Both leases lapse below threshold.
   - **6a (`A` lapses first, then `B`):**
     - A, B1, B2, D1, D2-on-lease, C2 -> **`[A, B, C]`**.
     - **C1 — DIFFERS from today:** `A` prepends (`[A, C]`), then `B` prepends -> **`[B, A, C]`**.
     - **D2-no-save (front counter) — DIFFERS from today:** `A` takes `-1`, `B` takes `-2` ->
       **`[B, A, C]`**.
     - **D2-no-save (back-insertion) — DIFFERS from today:** `A` takes `6`, `B` takes `7` ->
       **`[C, A, B]`**.
   - **6b (`B` lapses first, then `A`):**
     - A, B1, B2, D1, D2-on-lease, C2, C1, D2-no-save (front counter) -> **`[A, B, C]`**.
     - **D2-no-save (back-insertion) — DIFFERS from today:** `B` takes `6`, `A` takes `7` ->
       **`[C, B, A]`**.
7. **Case 7 (Lapse while another pocket was queued later):** `A` published, `c1` claims `A`, `B`
   published while `A` is leased, then `A` lapses below threshold.
   - A, B1, B2, D1, D2-on-lease, C1, C2, D2-no-save (front counter) -> `[A, B]`.
   - **D2-no-save (back-insertion) — DIFFERS from today:** `A` takes `4` behind `B` at `2` ->
     `[B, A]`.

| Model | Cases 1–3 | Case 4 | Case 5 | Case 6a (`A` then `B`) | Case 6b (`B` then `A`) | Case 7 | Differs from today? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **A (today)** | `[A]`, `[B,A]`, `[B]`/`[B,A]` | `[B]`/`[B,A]` | `[A, B]` | `[A, B, C]` | `[A, B, C]` | `[A, B]` | Baseline |
| **B1 (adopted)** | Same | Same | `[A, B]` | `[A, B, C]` | `[A, B, C]` | `[A, B]` | **No** |
| **B2** | Same | Same | `[A, B]` | `[A, B, C]` | `[A, B, C]` | `[A, B]` | **No** |
| **C1** | Same | Same | `[A, B]` | **`[B, A, C]`** | `[A, B, C]` | `[A, B]` | **Yes (Case 6a)** |
| **C2** | Same | Same | `[A, B]` | `[A, B, C]` | `[A, B, C]` | `[A, B]` | **No** |
| **D1** | Same | Same | `[A, B]` | `[A, B, C]` | `[A, B, C]` | `[A, B]` | **No** |
| **D2-on-lease** | Same | Same | `[A, B]` | `[A, B, C]` | `[A, B, C]` | `[A, B]` | **No** |
| **D2-no-save (back)** | Same | **Differs** | **`[B, A]`** | **`[C, A, B]`** | **`[C, B, A]`** | **`[B, A]`** | **Yes (Cases 4–7)** |
| **D2-no-save (front)** | Same | Same | `[A, B]` | **`[B, A, C]`** | `[A, B, C]` | `[A, B]` | **Yes (Case 6a)** |

## Decision

**Ruled on 2026-12-05 and 2026-12-06: adopt Model B1 (`Pocket.position: Integer when status = queued | leased`).**

The maintainer ruled on every open point via the T40 step 6 Q&A (selections quoted verbatim below,
which also carry the stated reasons):

- **Model (open point 1, 2026-12-06):** "(Recommended) Model B1 — Pocket.position: Integer when
  status = queued | leased (clears on idle and park; zero order/record shift)"
- **Parked pockets (open point 2, 2026-12-06):** "(Recommended) Clear parked pockets' position to
  null alongside idle pockets (Model B1)"
- **Claim-order differences (open point 3, 2026-12-06):** "(Recommended) Preserve today's claim
  order in all seven worked cases (fits B1, B2, C2, D1, D2-on-lease, A)"
- **Shared counter (open point 4, 2026-12-06):** "(Recommended) Keep Queue.next_position shared
  between pockets and records (no record position shifts; T47 unchanged)"
- **Inspection seam (open point 5, 2026-12-05):** "the implementation should follow the
  specification's model."
- **Downstream tickets `T39` and `T47` (open point 6, 2026-12-05):** "Both T39 and T47 also wait
  on the spec-updating follow-up ticket; T40 may edit their depends_on and add a dated note to
  each."
- **Follow-up ticket split (step 7, 2026-12-05):** "One ticket (T48): spec first + Quint model
  (same-change rule), then crates/libpachinko + tests, double/ + SPEC-NOTES.md, and
  catalog/handbook." (Renumbered to `T49` after PR 71 claimed `T48` for
  `tickets/T48-bound-rank-to-signed-64-bit.md` on `origin/quint-spec`.)
- **Base branch (open point 7, 2026-12-04):** `origin/quint-spec` (`d9c32ea`), because
  `origin/main` (`611a86e`) did not hold `double/`.

Why Model B1 won:

1. **Closes finding 12 completely with no stale state.** Both idle and parked pockets have no
   `position` (`null`), removing the stale-value defect in both inactive states (unlike A, which
   keeps both stale, and B2, which leaves parked pockets stale).
2. **Uses Allium 3's native, statically checked lifecycle construct.** `when status = queued | leased`
   follows the language reference and matches `Record` and `Lease` in
   [`pachinko.allium`](../specs/pachinko.allium). The pinned Allium 3.6.1 checker statically
   enforces setting `position` on entry, clearing it on exit (`ReleaseIdlesEmptyPocket`,
   `LeaseExpiryParksPocket`, `LeaseExpiryIdlesEmptyPocket`), and guarding reads and invariants
   (validation rules 7h–7k). By contrast, D1 and D2 lose static presence enforcement on a separate
   entity, and C1/C2 require black-box list-mutation functions across 6–7 rules.
3. **Preserves caller-observable claim order in all seven worked cases**, including both orders of
   Case 6, where C1 and both D2-no-save variants diverge.
4. **Avoids shifting records' absolute positions and T47's baseline.** `Queue.next_position` stays
   shared between pockets and records, so record positions, the six `N04`/`N16` rows (`S011`,
   `S012`, `S014`, `S015`, `S016`, `S022`), `inspect.rs` record-position doctests, and T47's
   starting-position decision stay undisturbed.
5. **Aligns with the Rust, Quint, T39, and T42 designs.** `Pockets.order: BTreeSet<(Position, PocketKey)>`
   stays O(log N) directly on the standard library without choosing between hidden internal tickets
   or a custom augmented balanced sequence tree behind a list-shaped specification, T39's
   `new_pocket_first` design works unchanged, and T42 can either narrow `when` to `queued` or read
   `leased.position` under the lapse intent.

**Strongest Queue-owned alternative (rejected, checked as a comparison baseline): Model C2**
(`Queue.pocket_order: List<Pocket>` holding queued and leased pockets). C2 removes `position` from
`Pocket`, narrows `Queue.next_position` to records, and preserves all seven worked cases. Both
Model B1 (`+14/-6` lines) and Model C2 (`+56/-58` lines) passed `just check-specs` and
`just analyse-specs` with zero diagnostics and zero findings on Allium 3.6.1. Model B1 was chosen
over C2 because C2 adds two black-box functions (`append`, `without`) across seven rules, shifts
every record's absolute position, creates an asymmetry between pocket ordering and record ordering,
and leaves Rust choosing between an internal monotonic ticket `BTreeSet` (an implementation option
similar to today, hidden behind a list-shaped spec) or maintaining a custom augmented balanced
sequence tree (with stable handles and subtree queued counts) to keep release, idle, park, and
claim-skip O(log N) at 100k pockets instead of a naive `Vec`'s O(N).

## Checked specification draft (adopted; lands in T49)

Every declaration and comment changed by the Model B1 draft patch (`+14/-6` lines against
[`pachinko.allium`](../specs/pachinko.allium) at commit `d9c32ea`) is reproduced whole below so
that this record alone is enough to reapply it. Checked with `just check-specs` and
`just analyse-specs` on Allium 3.6.1: both exited 0 with `"diagnostics": []` and `"findings": []`.

### Vocabulary (`Position` entry)

```allium
--   Position: where a pocket stands in the pocket order and a record in its
--     pocket: the queue's counter when it entered or re-entered, smallest
--     first. A pocket carries a position only while queued or leased; an
--     idle or parked pocket has none. A supersede keeps a record's position;
--     a release with records left or a revival gives a pocket a fresh one.
--     The first version deferred behind a
--     held one is given the counter's value when it arrives, its arrival
--     position; a version that supersedes it while it waits inherits that
--     position. The record takes it when the lease ends only if the held
--     version was acked or nacked. Never timestamp.
```

### `entity Pocket`

```allium
-- Queued pockets are ordered by position, smallest first. That order is
-- the pocket order; nothing else positions a pocket. A leased pocket
-- keeps its position so a lapse below the threshold restores its place;
-- an idle or parked pocket has no position.
entity Pocket {
    key: String
    status: queued | leased | idle | parked
    position: Integer when status = queued | leased
    consecutive_expiries: Integer

    records: Record with pocket = this
    queued_records: records where status = queued
    held_records: records where status = held
    -- The records a lease's end removes: held, acked or nacked, and with no
    -- newer version deferred behind them. Every other record is queued
    -- once the lease has ended.
    ending_records: records where status = held and mark != unsettled and deferred_position = null
    leases: Lease with pocket = this
    active_leases: leases where status = active

    transitions status {
        queued -> leased
        leased -> queued
        leased -> idle
        leased -> parked
        idle -> queued
        parked -> queued
    }

    invariant LeasedHasOneActiveLease {
        status = leased implies active_leases.count = 1
    }

    invariant UnleasedHasNoActiveLease {
        status != leased implies active_leases.count = 0
    }

    invariant IdleHasNoRecords {
        status = idle implies records.count = 0
    }

    invariant ExpiriesWithinLimit {
        consecutive_expiries <= config.max_consecutive_expiries
    }
}
```

### `rule ReleaseIdlesEmptyPocket`

```allium
-- Empty once the lease has ended: every record the pocket has is held,
-- acked or nacked, with no newer version deferred behind it, and the
-- Freed each one is sent removes it.
rule ReleaseIdlesEmptyPocket {
    when: Release(consumer, lease)
    requires: lease.status = active
    requires: lease.consumer = consumer
    let pocket = lease.pocket
    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
    requires: pocket.status = leased
    requires: pocket.records.count = pocket.ending_records.count
    ensures: lease.status = released
    ensures: lease.ended_at = now
    ensures:
        for record in pocket.held_records:
            Freed(lease: lease, record_key: record.key, ended_at: now)
    ensures: pocket.status = idle
    ensures: pocket.position = null
    ensures: pocket.consecutive_expiries = 0
}
```

### `rule LeaseExpiryParksPocket`

```allium
rule LeaseExpiryParksPocket {
    when: LeaseLapsed(lease)
    requires: lease.status = active
    requires: lease.expires_at <= now
    let pocket = lease.pocket
    requires: pocket.status = leased
    requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
    ensures: lease.status = expired
    ensures: lease.ended_at = now
    ensures:
        for record in pocket.held_records:
            Freed(lease: lease, record_key: record.key, ended_at: now)
    ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
    ensures: pocket.status = parked
    ensures: pocket.position = null
}
```

### `rule LeaseExpiryIdlesEmptyPocket`

```allium
-- The expiry decision was shown for a pocket with records. A pocket whose
-- records were all acked or nacked before its lease lapses, with no newer
-- version deferred behind any of them, has none once the lapse is
-- processed. It follows the release rule and goes idle, the state of a
-- pocket with no records; at the parking threshold it parks instead,
-- since parking has no records guard, and its nacked records still become
-- dead letters. No lease is granted on an empty pocket, and a pocket
-- loses records only when a lease ends (see PullWithinLease), so such a
-- pocket still has a record, and every record it has was marked under
-- this lease. An ack or a nack resets the count, so it is 0 before the
-- lapse (MarkedPocketHasNoExpiries), and such a pocket parks only when
-- max_consecutive_expiries is 1.
rule LeaseExpiryIdlesEmptyPocket {
    when: LeaseLapsed(lease)
    requires: lease.status = active
    requires: lease.expires_at <= now
    let pocket = lease.pocket
    requires: pocket.status = leased
    requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
    requires: pocket.records.count = pocket.ending_records.count
    ensures: lease.status = expired
    ensures: lease.ended_at = now
    ensures:
        for record in pocket.held_records:
            Freed(lease: lease, record_key: record.key, ended_at: now)
    ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
    ensures: pocket.status = idle
    ensures: pocket.position = null
}
```

### `invariant UniquePocketPosition` and `invariant PocketPositionsBelowNext`

```allium
invariant UniquePocketPosition {
    for a in Pockets:
        for b in Pockets:
            a != b and a.status in {queued, leased} and b.status in {queued, leased}
                implies a.position != b.position
}
```

```allium
invariant PocketPositionsBelowNext {
    for p in Pockets:
        p.status in {queued, leased} implies p.position < queue.next_position
}
```

## Open points settled by the maintainer

All seven open points of `tickets/T40-pocket-order-model.md` were put to the maintainer and
settled (none remained open):

1. **Which model (2026-12-06):** Model B1 (`Pocket.position: Integer when status = queued | leased`).
2. **Parked pockets (2026-12-06):** Clear parked pockets' `position` to `null` alongside idle
   pockets (Model B1).
3. **Order differences (2026-12-06):** Preserve today's claim order in all seven worked cases.
4. **The shared counter (2026-12-06):** Keep `Queue.next_position` shared between pockets and
   records (no record position shifts; `tickets/T47-start-rule-and-config-bounds.md` unchanged).
5. **The inspection seam (2026-12-05):** The implementation follows the specification's model
   (`PocketView.position` becomes `Option<Position>`; `Snapshot.pocket_order` stays
   `Vec<(Position, PocketKey)>` over queued pockets).
6. **Downstream tickets `T39` and `T47` (2026-12-05):** Both `tickets/T39-decide-q2-q6.md` and
   `tickets/T47-start-rule-and-config-bounds.md` also wait on the spec-updating follow-up ticket
   (`tickets/T49-pocket-position-when-active.md`); T40 edited their `depends_on` and added a dated
   note to each.
7. **Base branch (2026-12-04):** `origin/quint-spec` (`d9c32ea`).

## Consequences

Consequences of Model B1 (landing in `tickets/T49-pocket-position-when-active.md`):

- **What improves:** Idle and parked pockets can no longer hold a stale `position`; Allium's
  `when`-clause checker statically enforces clearing `position` on every transition out of
  `{queued, leased}` and setting it on every entry; caller-observable claim order and record
  positions remain unchanged; `crates/pachinko` needs no changes.
- **What hurts:**
  - `position` stays a field on `entity Pocket` rather than moving structurally onto `entity Queue`,
    so a reader still sees `position` on `Pocket` and reads `Queue.next_position` beside it.
  - A leased pocket still carries `position` while out of the claimable order, solely so
    `LeaseExpiryKeepsPocketAtFront` can restore its place.
  - `PublishIntoNewPocket` continues to advance `Queue.next_position` by two (one for the pocket,
    one for its first record).
  - Because the inspection seam follows the specification (open point 5, ruled 2026-12-05),
    `PocketView.position` changes from `Position` to `Option<Position>`, which is a breaking change
    to the `testing` feature's public inspection type and requires updating `S055`, `S092`,
    `PocketView`'s doctest, the walk model, and the Python double's `Pocket` dataclass
    (`position: int | None`, keeping field order before required `consecutive_expiries` or updating
    positional callers).
  - The Quint model (`quint/pachinko.qnt`) must move in the same change as
    [`pachinko.allium`](../specs/pachinko.allium) ([decision 0022](0022-quint-model-of-the-queue.md)).

## What would reopen this

- `tickets/T42-clock-model.md` changing a lapse so a lapsed pocket no longer returns to its old
  place, which would make `leased` pockets' positions unused and narrow `when status = queued | leased`
  to `when status = queued` (or make queued-only Queue models such as C1 or D2-no-save exact
  matches).
- A future Allium version introducing declared ordered relationships (`Sequence<T>`) and native
  ordered list mutations without black-box functions.
- A future write-ahead log and recovery design that requires decoupling pocket ordering from
  `Queue.next_position` or storing an explicit queue list.
- A domain change introducing priority classes or multi-key ordering within one queue beyond what
  a single integer `position` (plus T39's `new_pocket_first` flag) can express.

## Related pages

- [`pachinko.allium`](../specs/pachinko.allium), the root module
- [Specifications](../explanation/specifications.md)
- [Terminology](../project/terminology.md)
- [Architecture](../explanation/architecture.md)
- [Testing](../reference/testing.md)
- [Decision 0020: A held record stays held until its lease ends](0020-held-set-until-lease-ends.md)
- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
