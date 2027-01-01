---
id: T101
title: "Decide and specify per-key rank memory for pachinko.allium"
status: todo
depends_on: []
parallel_with: [T102]
branch: ticket/t101-pachinko-rank-memory-spec
estimated_size: S
---

# T101: Decide and specify per-key rank memory for `pachinko.allium`

## Context

Pick up only once `main` has the rank-memory changes to
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` (settled by the maintainer on
2026-12-31). Until this ticket is done, `record-queue.allium` remembers the rank at which
each key last left, while `docs/specs/pachinko.allium` still lets an older version return
after its key has left. On 2026-12-31 the maintainer confirmed that deciding how
`docs/specs/pachinko.allium` adopts rank memory is a separate ticket from implementing
`record-queue` (`T102`). Follow `.scratch/tickets/CONVENTIONS.md`.

## Goal

Present the open design questions below to the maintainer, record their rulings, and update
`docs/specs/pachinko.allium` (and the matching note under `Arrival` in
`crates/record-queue/specs/record-queue.allium`) so both specifications state their exact
relationship cleanly.

## Non-goals

- Implementing rank memory in `record-queue`, `record-queue-py` (`T102`), `libpachinko`, or
  `pachinko`.
- Changing `record-queue` rules or behaviour beyond its `Arrival` note on how the two
  modules match.

## Stop: open points for the maintainer

Stop before editing any specification and ask the maintainer to decide all five points.
Present each option's consequences neutrally; none of these is decided yet.

1. **Scope of the memory: one per deployment or one per pocket?**
   - *One per deployment* (keyed by pocket key and record key): remembered ranks do not
     depend on the life of a pocket, and a future bounded memory can cap total remembered
     keys across the deployment. Requires `libpachinko` to manage a
     deployment-level memory outside each pocket's `RecordQueue`.
   - *One per pocket*: each pocket owns its own remembered ranks, matching `RecordQueue`'s
     per-queue memory so `libpachinko` can compose one `RecordQueue` per pocket directly.
     A global key limit across pockets would need separate coordination later.

2. **Idle pockets: keep or drop remembered ranks?** Today an idle pocket stays, and no rule in
   `docs/specs/pachinko.allium` removes one. Ask also what happens if a later rule does.
   - *Keep across `idle`*: prevents an older version from returning after a pocket drains
     and becomes active again, matching `record-queue`. An `idle` pocket then still holds
     something that a later rule removing empty pockets would have to keep.
   - *Drop when a pocket goes `idle`*: an `idle` pocket holds no ranks, but this lets
     an older version return once a pocket empties, so a key's ranks no longer always rise.

3. **Does a publish that is stale or refused only because of a remembered rank touch its
   pocket?**
   - *Does not touch (`PocketTouched` not emitted)*: matches existing `DropStalePublish`
     and `RefusePublishEqualRank` (a parked pocket stays parked with its
     `consecutive_expiries` intact, and an `idle` pocket stays `idle`, preserving
     `QueuedHasRecords`).
   - *Touches the pocket*: would require reviving a parked pocket on a stale/refused
     publish or relaxing `QueuedHasRecords` for an `idle` pocket that still has no record.

4. **Capacity reclamation (`NeverRefusedForCapacity`):**
   Today `Discards` are reclaimed first (oldest `shed_at`), then `DeadLetters` (oldest
   `nacked_at`), and `Records` are never removed for capacity.
   - *Never reclaimed for capacity* (like `Records`): keeps capacity reclamation from
     breaking strict monotonicity, at the cost of unbounded state until a bounded rank
     memory exists.
   - *Reclaimed before or after `DeadLetters`*: bounds memory under capacity pressure, at
     the cost of allowing old versions to return once evicted. The order of
     removal may not compare the ranks of two keys or use the wall clock: the maintainer
     ruled both out on 2026-12-31.

5. **How `crates/record-queue/specs/record-queue.allium`'s `Arrival` note describes the
   match:**
   Today `Arrival` says single-pocket ordering and held-set reconciliation match
   `docs/specs/pachinko.allium`, except that `record-queue` remembers a leaving key's rank
   while `pachinko.allium` does not yet.
   - If `pachinko.allium` adopts the same per-pocket rule with no extra loss conditions,
     remove the "except..." qualifier.
   - If `pachinko.allium` differs (for example, drops remembered ranks on `idle` or
     reclaims them under capacity pressure), replace the qualifier with that exact
     difference.

## Files touched

| File | Change |
| --- | --- |
| `docs/specs/pachinko.allium` | apply the maintainer's rulings (entities, publish/lease-end rules, invariants, guarantees, and `EveryDropIsVisible` / lease-end comments) and remove open question 12 when settled |
| `docs/explanation/specifications.md` | update the open-question count and summary for question 12 |
| `crates/record-queue/specs/record-queue.allium` | update the `Arrival` match sentence under Vocabulary |
| `docs/decisions/` | record the rulings if the maintainer asks for a new or amended ADR (register in `docs/decisions/README.md` and `docs/manifest.yml` if a new file is added) |
| `CHANGELOG.md` | note the `pachinko.allium` specification update |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Present the five open points and their consequences to the maintainer; stop until all
   five are decided.
3. Use `tend` to update `docs/specs/pachinko.allium` and the `Arrival` note in
   `crates/record-queue/specs/record-queue.allium`, recording each ruling with its date,
   and remove open question 12 (or keep it until its code and tests land if the ruling
   adds behaviour, per `docs/how-to/work-with-the-specs.md`). Update the open-question
   summary in `docs/explanation/specifications.md` to match.
4. Update `docs/decisions/` (if requested) and `CHANGELOG.md`.
5. Run `just check-specs` and `just check`, then run the §14 review checkpoint before
   asking to push.

## Acceptance criteria

- All five open points are decided by the maintainer and reflected accurately in
  `docs/specs/pachinko.allium`, with open question 12 removed (or kept until its code and
  tests land per `docs/how-to/work-with-the-specs.md`) and `docs/explanation/specifications.md`
  updated to match.
- `crates/record-queue/specs/record-queue.allium`'s `Arrival` note accurately describes how
  the two modules match after the edit.
- `just check-specs` and `just check` pass with a clean worktree.

## Review

One checkpoint after `just check` is green and before asking to push, following
`.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, then `just check`.
