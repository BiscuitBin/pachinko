---
id: T101
title: "Decide whether pachinko.allium remembers leaving keys' ranks"
status: done
depends_on: []
parallel_with: [T102]
branch: ticket/t101-pachinko-rank-memory-spec
estimated_size: S
---

# T101: Decide whether `pachinko.allium` remembers leaving keys' ranks

## Context

Pick up only once `main` has the rank-memory changes to
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium` (settled by the maintainer on
2026-12-31). Today `record-queue.allium` remembers the rank at which each key last left,
while `docs/specs/pachinko.allium` still lets an older version return after its key has
left (open question 12). On 2026-12-31 the maintainer kept Pachinko work separate from
`T102`, which implements rank memory in Rust and Python. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Ask the maintainer to decide open question 12 in `docs/specs/pachinko.allium`, record the
ruling there, and align the `Arrival` note in `crates/record-queue/specs/record-queue.allium`
and the open-question summary in `docs/explanation/specifications.md`.

## Non-goals

- Implementing rank memory in `record-queue`, `record-queue-py` (`T102`), `libpachinko`, or
  `pachinko`.
- Changing `record-queue` rules or behaviour beyond its `Arrival` note on how the two
  modules match.

## Stop: open points for the maintainer

Stop before editing any specification. Present each option's consequences neutrally; none
of these is decided yet. Ask point 1 first. Ask points 2–5 only if its answer is **yes**, and
point 6 in either case.

1. **Should Pachinko remember a key's rank after its record leaves at all?**
   - *Yes:* For a key with no record, a publish below its remembered rank is stale and one
     at that rank is refused. Costs one entry of state per remembered key.
   - *No:* Keep existing publish rules, so an older version can return after its key
     leaves. After `T102`, using one `RecordQueue` directly per pocket would need a
     built-in memory that retains no departed ranks. Neither ticket adds one.

2. **Scope: one memory per deployment or one per pocket?**
   - *One per deployment:* Keyed by pocket key and record key; can keep ranks even if a
     pocket is removed and can carry one limit for the whole deployment, but sits outside
     each pocket's `RecordQueue`.
   - *One per pocket:* Matches `RecordQueue`'s scope, so its memory can be used directly
     if the answers to the later points also match what that memory does; a limit for the
     whole deployment would need coordination.

3. **Keep or drop the remembered ranks of a pocket with no records (idle, or parked empty)?
   If a later rule removes a pocket, do its ranks survive?** (When
   `max_consecutive_expiries` is 1, a pocket can park with no records.)
   - *Keep:* Blocks older versions while the ranks are retained; a later rule removing
     empty pockets must decide whether their ranks survive.
   - *Drop:* Clears the pocket's remembered ranks when it has no records, letting older
     versions return once the pocket empties.

4. **Does a publish stale or refused only by a remembered rank touch its pocket?**
   - *Does not touch (`PocketTouched` not emitted):* Matches existing `DropStalePublish`
     and `RefusePublishEqualRank` (parked pockets stay parked with `consecutive_expiries`
     intact; `idle` pockets stay `idle`, preserving `QueuedHasRecords`).
   - *Touches the pocket:* Today's revive rules would queue an idle or parked pocket and
     reset its expiry count. If that pocket is empty, queuing it would violate
     `QueuedHasRecords`.

5. **Capacity reclamation (`NeverRefusedForCapacity`):**
   Today `Discards` go first (oldest `shed_at`), then `DeadLetters` (oldest `nacked_at`),
   and `Records` are never removed for capacity.
   - *Never reclaimed for capacity:* Capacity pressure leaves remembered ranks intact and
     sets no bound on their number.
   - *Reclaimed for capacity:* Decide where ranks sit relative to `Discards` and
     `DeadLetters`. An older version can return after its rank is evicted. Do not compare
     ranks across keys or use wall-clock time to order rank eviction.

6. **How `crates/record-queue/specs/record-queue.allium`'s `Arrival` note describes the
   match:**
   Today `Arrival` says single-pocket ordering and held-set reconciliation match
   `docs/specs/pachinko.allium`, except that `record-queue` remembers a leaving key's rank
   while `docs/specs/pachinko.allium` does not yet.
   - Under *no*, change "does not yet" to "does not".
   - Under *yes*, remove the exception if per-pocket behaviour matches.
   - Otherwise describe the difference.

## Files touched

| File | Change |
| --- | --- |
| `docs/specs/pachinko.allium` | record the ruling and handle open question 12 as in step 3 |
| `docs/explanation/specifications.md` | update the open-question count and summary for question 12 |
| `crates/record-queue/specs/record-queue.allium` | update the `Arrival` match sentence under Vocabulary |
| `docs/decisions/` | record the ruling if the maintainer asks for a new or amended ADR (register in `docs/decisions/README.md` and `docs/manifest.yml` if a new file is added) |
| `CHANGELOG.md` | note the specification update |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).

2. Present point 1 first (and points 2–5 only if the answer is yes) plus point 6, with
   consequences; stop until the maintainer decides.

3. Use `tend` to state the dated ruling in `docs/specs/pachinko.allium`. If no rule
   changes, delete open question 12 in the same commit. If the ruling adds behaviour, write
   the rules and keep question 12 until the code and tests land, as
   `docs/how-to/work-with-the-specs.md` says. Whoever deletes it also adds a dated closing
   note and corrects the list of remaining numbers in the comment above the questions. Keep
   the `Arrival` note in `crates/record-queue/specs/record-queue.allium` and
   `docs/explanation/specifications.md` in step.

4. Update `docs/decisions/` (if requested) and `CHANGELOG.md`.

5. Run `just check-specs` and `just check`, then run the §14 review checkpoint before
   asking to push.

## Acceptance criteria

- Point 1 (plus points 2–5 if yes) and point 6 are decided by the maintainer, recorded in
  `docs/specs/pachinko.allium`, and open question 12 is handled as in step 3.
- `docs/explanation/specifications.md` and `crates/record-queue/specs/record-queue.allium`'s
  `Arrival` note match the specification.
- `just check-specs` and `just check` pass with a clean worktree.

## Review

One checkpoint after `just check` is green and before asking to push, following
`.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, then `just check`.

## Hand-back notes

- **Decided by the maintainer on 2027-01-01, by question dialog.** They saw each option drawn side by
  side, and Gemini Neon's separate reading of what the existing texts imply.

| Point | Ruling |
| --- | --- |
| 1. Remember at all? | Yes |
| 2. Per deployment or per pocket? | Left open here, and passed to the design of the pocket and the pocket queue. The maintainer leans to one facility for the deployment, so that it can see across pockets |
| 3. Empty pocket | It keeps its remembered ranks. What a removed pocket's ranks become stays open |
| 4. Touch the pocket? | No |
| 5. Capacity | Never removed, for now |
| 6. The `Arrival` note | The exception is removed: single-pocket behaviour now matches |

- **Why point 2 could wait:** a throwaway Python sketch of three layouts (a memory in each record queue,
  one store asked by the layer above, and one facility with a view for each record queue) gave the same
  answer to every publish and pull in 500 random runs of 400 steps. A control that forgets was noticed in
  20 of 20 runs. The layouts can differ only when a pocket is removed or a limit forgets keys. So
  the specification ties a remembered rank to a pocket key and a record key, and does not say who keeps it.
- **Open question 12** keeps its number and now asks only what is left: where the ranks are kept, and whether
  they outlast a removed pocket.
- **Two files beyond the list, with the maintainer's leave:** `docs/reference/http-api.md` said that a
  repeated publish means the rank is stored, and `docs/decisions/0038-shed-listing-and-new-pocket-first.md` said
  that a shed payload is put back by publishing it again. Both are corrected. No new decision record was
  asked for.
- **Left alone:** `docs/decisions/0020-held-set-until-lease-ends.md` says that "one stored rank judges every
  publish". That is still true while a key has a record, which is what that decision is about.
- **Obligations** from `just plan-spec pachinko`: 362, up from 352. Twelve are new. Two are gone, because `DropStalePublish`
  and `RefusePublishEqualRank` each merged two guards into one `or`, as in `record-queue.allium`. Nothing is
  covered yet: `libpachinko` has no queue code.
- **Review record:** one checkpoint of §14, at `74e7923` (`ai_tmp/review/T101-1/verdicts.md`). Written by Claude Code with
  Claude Opus 5.6, which also triaged, as §14 allows for a ticket of size S.
  - Conformance, Codex CLI with Sol: 5 findings, 2 medium and 3 low, no fault in a rule. All were valid: a comment,
    the HTTP reference, decision 0038 and the changelog said more than the rules do. Fixed.
  - One part of a finding was rejected: that `docs/project/terminology/shed.svg` is false because it says that an acked
    version is "kept nowhere". It speaks of the version, and a rank is never called a version. A separate Claude Sonnet agent confirmed this.
  - Breakage, Antigravity CLI with Gemini Neon: no findings. It traced each publish against each state of the key and the pocket,
    and each way that a lease ends.
- **Verification output:** on the files of this commit, before these two lines were added: `just check` exit 0, "All checks passed and the worktree is unchanged.";
  `just check-specs` exit 0, "check-specs: all waivers and config references verified".
