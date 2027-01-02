---
id: T103
title: "Pocket and pocket-queue spike: interface, specifications, and open questions"
status: done
depends_on: []
parallel_with: []
branch: ticket/t103-pocket-and-pocket-queue-spike
estimated_size: L
---

# T103: Pocket and pocket-queue spike: interface, specifications, and open questions

## Context

`crates/libpachinko` and `crates/pachinko` are stubs today (`crates/libpachinko/src/lib.rs`,
lines 1 to 19; `crates/pachinko/src/lib.rs`, lines 1 to 34), while `crates/record-queue`
and `crates/record-queue-py` implement the single-pocket record queue governed by
`crates/record-queue/specs/record-queue.allium` and
`crates/record-queue-py/specs/record-queue-py.allium`. `docs/specs/pachinko.allium`
governs the full deployment queue. `T101` and `T102` are done (pull requests 152 and
153). Every line number below refers to commit `d4e6535`.

This spike follows the workflow that produced `record-queue`: a throwaway Python sketch
first (commits `c4110c0` and `3b0a899` on local branch `prototype/record-queue-py` in the
maintainer's clone, never pushed and never merged to `main`, so those two commits cannot
be fetched from a remote), then Allium specifications (pull request 136, refined in pull
requests 137 to 139), then implementation tickets `T93` to `T99` (pull request 140),
followed by `T101` and `T102` (pull requests 152 and 153). Unlike the `record-queue`
sketch, which had empty method bodies (`...  # TODO`), this spike's throwaway Python
sketch must run so the interface and behaviour can be tried out. Follow
`.scratch/tickets/CONVENTIONS.md`.

## Goal

Produce a runnable throwaway Python sketch and draft Allium specifications for the pocket
and the pocket queue on branch `prototype/pocket-and-pocket-queue`, together with a
visual research report under `.scratch/research/pocket-and-pocket-queue/` on this
ticket's branch that answers or leaves open each design question, lists every change
needed in existing specifications and decisions, and suggests follow-up tickets.

## Non-goals

- No production Rust code, no change under `crates/`, and no Python package changes. The
  Rust check in step 3 is a scratch crate that is never merged.
- No change to `docs/specs/pachinko.allium`, `docs/decisions/`, or
  `docs/project/terminology.md` on `main`.
- No design of the lease facility beyond what the pocket and pocket queue need, no
  proposal on deleting pockets, and no reopening of `T101`'s rank-memory rulings.

## The maintainer's design (2027-01-01)

This is the maintainer's design so far (2027-01-01). The spike works within it; if the
sketch shows that a point does not work, the spike reports that and does not change the
point by itself.

```text
        +-------------------------------------------------------------+
        | Layer above: the outer queue, called Queue today            |
        | shared counter, latest time, last lease id, shed queues     |
        +-------------------------------------------------------------+
           |                     |                         |
           | 1. checks           | asks which pocket       | 2. then calls it, and gives
           |    the lease        |    is next              |    numbers from the counter
           v                     v                         v
   +----------------+    +----------------+    +---------------------------+
   | Lease facility |    | Pocket queue   |    | Pocket: key, position     |
   |                |    | pocket order   |--->|  +---------------------+  |
   +----------------+    +----------------+    |  | Record queue:       |  |
                           orders pockets      |  | queued records,     |  |
                           by position         |  | held records        |  |
                                               |  +---------------------+  |
                                               +---------------------------+
```

- **Pocket:** a pocket has a key (the maintainer said "name"; see conflict 8), a position,
  and a record queue that includes the held records. A pocket knows nothing about leases.
  A pocket that goes idle or parked still loses its position, as
  `docs/specs/pachinko.allium` (line 226) has it.
- **Pocket queue:** the pocket queue has one job: ordering the pockets by position. The
  name "pocket queue" is accepted, and it is distinct from the record queue.
- **Layer above (the outer queue):** the layer above is the outer queue (called `Queue` in
  `docs/specs/pachinko.allium`, lines 199 to 207; question 8 re-examines that name). It
  checks the lease facility first (matching `docs/decisions/0025-caller-contract.md`,
  lines 42 to 43), asks the pocket queue which pocket is next, and then calls the pocket.
  In the design shown to the maintainer (not ruled separately; see question 3), it also
  keeps the shared counter, the latest time, the last lease id, and the shed queues.
- **Position:** position stays on the pocket, as in `docs/decisions/0023-pocket-order.md`
  (lines 22 to 23 and 27 to 28) and `docs/specs/pachinko.allium` (lines 218 to 221). A
  leased pocket keeps its position in line, while a release with records left gives it a
  fresh position at the back (`docs/specs/pachinko.allium`, line 1385).
- **Shared counter:** one monotonic counter numbers both pockets and records
  (`docs/decisions/0023-pocket-order.md`, lines 22 to 23; `docs/specs/pachinko.allium`,
  lines 111 to 113 and 200; `crates/record-queue/specs/record-queue.allium`, lines 81 to
  87). This shared counter is a key part of the design.
- **Lease facility:** leases live in their own separate state outside the pocket, for
  performance and so the facility can evolve. Design it only as far as the pocket and
  pocket queue need.
- **Held records and leases are different things:** an acked record stays held until its
  lease ends (`docs/decisions/0020-held-set-until-lease-ends.md`, line 25;
  `docs/specs/pachinko.allium`, lines 1068 to 1071).

The maintainer also set or reaffirmed these limits:

- Leave deleting a pocket open on purpose, and do not propose an answer (2027-01-01).
- Do not reopen `T101`'s rank-memory rulings (2027-01-01,
  `.scratch/tickets/T101-pachinko-rank-memory-spec.md`); only where remembered ranks live
  is in scope here (question 9).
- Standing rulings: ranks are never compared between keys, and no wall clock decides
  correctness (`crates/record-queue/specs/record-queue.allium`, line 44;
  `.scratch/tickets/T102-record-queue-rank-memory.md`, lines 92 to 93, applies both to rank
  memory). In this spike, the pocket and the pocket queue therefore read no clock; time
  reaches only the lease facility, as a value passed in.
- `docs/decisions/0019-service-runtime-tokio-and-http.md` (lines 28 to 29 and 37) assigns
  all actions and ticks to one owner task in one order without a mutex. Separating state
  must not turn into separate tasks (2027-01-01).
- Flag every conflict against the current specifications and decisions rather than
  smoothing it over (2027-01-01).

## Conflicts with the specifications and decisions

Every line number is at commit `d4e6535`.

| # | Conflict | Where the current text disagrees |
| --- | --- | --- |
| 1 | Pocket knows nothing about leases | `docs/specs/pachinko.allium` (lines 121, 222 to 258, 1860 to 1863, 1874 to 1879, and 1887 to 1891) puts `leased`, `leases`, `active_leases`, and lease-linked invariants on `Pocket`. `docs/decisions/0023-pocket-order.md` (lines 22 to 23) defines `Pocket.position` using `queued` or `leased`. |
| 2 | Consecutive lease expiry count | `docs/specs/pachinko.allium` (lines 227, 269 to 271, and 1868 to 1872) stores `consecutive_expiries` on `Pocket`, and revival (lines 897 and 909), ack and nack (lines 1102 and 1217), release (lines 1386 and 1413), and lapse (lines 1489, 1509, and 1540) update it there. |
| 3 | `RecordQueue` against `PocketRecords` | `docs/decisions/0019-service-runtime-tokio-and-http.md` (lines 29 to 30 and 66) stores records behind a `PocketRecords` library trait with one shared contract check (removed trait at `git show 2ea0c5f:crates/libpachinko/src/records.rs`, lines 1 to 13). `crates/record-queue/src/queue.rs` (line 28) is a concrete struct that owns the single-pocket publish and hold-end rules. |
| 4 | Rank memory | Both specifications now say that a remembered rank judges a key with no record (`T101` and `T102` are done). What remains open is open question 12 in `docs/specs/pachinko.allium` (line 2253), which asks where the ranks are kept and whether they outlast a removed pocket, while `crates/record-queue/specs/record-queue.allium` (line 202) says a remembered rank is never shared between queues (see question 9). |
| 5 | Seeing a parked pocket | `docs/decisions/0030-record-names-and-put-route.md` (line 45) rules out listing live pockets or records (`docs/reference/http-api.md`, lines 235 to 236). `docs/decisions/0038-shed-listing-and-new-pocket-first.md` (lines 25 to 26 and 42 to 46) adds listing for shed queues only. No surface in `docs/specs/pachinko.allium` (lines 1967 to 2211) exposes a pocket without an active lease, and a tick reports only lapsed leases and decay counts (lines 2201 to 2205). |
| 6 | "Marked" to go first | `docs/decisions/0038-shed-listing-and-new-pocket-first.md` (lines 55 to 57) forbids calling first-service standing a "mark" (`mark` is a held record's ack or nack state in `crates/record-queue/specs/record-queue.allium`, lines 57 to 58), and lines 59 to 69 leave the priority model undecided. `docs/specs/pachinko.allium` (lines 218 to 219) still says nothing else positions a pocket, and line 2252 keeps open question 6. |
| 7 | The name "pocket queue" | `docs/project/terminology.md` (line 40) lists "pocket queue" under words to avoid for the record queue, and `docs/specs/pachinko.allium` (lines 107 to 110 and 126 to 127) says "Queue" and "the pocket order". Because the maintainer accepted "pocket queue" on 2027-01-01, a follow-up must update `docs/project/terminology.md`. |
| 8 | Pocket "name" against `key` | `docs/specs/pachinko.allium` (lines 54 and 223) names the pocket identifier `key` (`pocket_key`), and `docs/decisions/0030-record-names-and-put-route.md` (line 32) allows no `name` field in JSON. |

## Questions for the spike

The spike investigates these nine questions and leaves decisions to the maintainer.

1. **Where does the count of consecutive lease expiries live: on the pocket or with the
   lease facility?**
   `docs/specs/pachinko.allium` (line 227) keeps `consecutive_expiries` on `Pocket`,
   bounded by `ExpiriesWithinLimit` (lines 269 to 271) and `MarkedPocketHasNoExpiries`
   (lines 1868 to 1872), and writes it on ack, nack, release, revival, and lapse (conflict
   2). The count also outlives each lease: it rises at a lapse and is read at the next
   lapse (`docs/specs/pachinko.allium`, lines 1483 and 1489), with no active lease in
   between, so a lease facility that held it would need state for a pocket that has no
   active lease. Keeping it on the pocket leaves a lease concept on a lease-unaware
   pocket; moving it to the lease facility means publish revival and parking must
   coordinate with that facility.

2. **The specification puts a `leased` state on the pocket. What replaces it if the pocket
   knows nothing about leases?**
   `docs/specs/pachinko.allium` (lines 222 to 258 and 1860 to 1863) and
   `docs/decisions/0023-pocket-order.md` (lines 22 to 23) tie pocket position and held
   records to `Pocket.status = leased`. *Inference, for the spike to test, not a ruling:* a
   lease is active in `docs/specs/pachinko.allium` exactly while its pocket's held set is
   open, because claiming requires `limit >= 1` and a queued pocket (lines 985 to 992),
   every queued pocket has records (`QueuedHasRecords`, lines 261 to 263), and held records
   stay held until the lease ends (`docs/decisions/0020-held-set-until-lease-ends.md`, line
   25).

3. **When a lease ends, what exactly does the layer above ask the pocket to do?**
   `docs/specs/pachinko.allium` distinguishes four pocket outcomes on lease end: release
   with records left assigns a fresh position at the back (lines 1384 to 1387), lapse below
   the threshold with records left keeps the existing position (lines 1502 to 1510),
   release or below-threshold lapse with no records left idles the pocket and clears its
   position (lines 1411 to 1413 and 1533 to 1542), and lapse at the threshold parks the
   pocket and clears its position even if it is empty when `max_consecutive_expiries` is 1
   (lines 1483 to 1491 and 1523 to 1524). Lease end, its `Freed` record updates, and any
   `KeyLeft` remembered-rank updates are one outcome (`docs/specs/pachinko.allium`, lines
   1545 to 1554; `docs/decisions/0026-clock-model.md`, lines 43 to 44 require applying each
   lapse whole). Because `nacked_by` comes from the lease (`docs/specs/pachinko.allium`,
   line 1674), a lease-unaware pocket cannot supply it, while `nacked_at` can travel in
   `RecordQueue`'s opaque nack note (`crates/record-queue/specs/record-queue.allium`, lines
   93 to 95). It also remains open which part keeps each of the shared counter, the latest
   time, the last lease id (the most likely to move, because leases have their own state),
   and the shed queues, and which part answers `created` on a publish into a new pocket
   (`crates/record-queue/specs/record-queue.allium`, line 107 leaves `created` to
   `docs/specs/pachinko.allium`).

4. **How does the pocket queue skip leased, idle, and parked pockets?**
   An idle or parked pocket has no position (`docs/specs/pachinko.allium`, line 226), so
   only a leased pocket carries a position and must still be skipped.
   `docs/decisions/0023-pocket-order.md` (lines 34 to 37) rejected both a queue-owned
   pocket list and saving position on the lease, so `Pocket.position` is the source of
   truth and any ordered index is derived from it. Lines 41 to 42 target `O(log N)` claim,
   release, idle, and park at 100,000 pockets, which rules out scanning linearly past
   leased pockets on claim.

5. **How would someone see a parked pocket?**
   No surface in `docs/specs/pachinko.allium` exposes a pocket without a lease, and
   `docs/decisions/0030-record-names-and-put-route.md` (line 45) rules out listing live
   pockets (conflict 5). Only a publish that adds or raises a record revives a parked
   pocket (`docs/specs/pachinko.allium`, lines 883 to 887), so inspecting a parked pocket
   must not revive it or change state.

6. **How would a new pocket receive first-service standing? (Post-MVP check only.)**
   This feature lands after the MVP, so the spike only checks that the design leaves room
   for it. `docs/decisions/0038-shed-listing-and-new-pocket-first.md` (lines 31 to 40)
   rules a deployment-wide `config.new_pocket_first: Boolean = false` switch: only pockets
   created by `PublishIntoNewPocket` go first (oldest first ahead of ordinary pockets, with
   unbounded starvation possible), a revived pocket goes to the back, a release with
   records left gives a fresh position at the back, a lapse keeps first-service standing,
   and `docs/specs/pachinko.allium` lines 1461 to 1462 and 2160 must be reworded when it
   lands. Separate from that ruling, lines 55 to 57 only suggest a Boolean on `Pocket`
   cleared by release, idling, or revival, forbid calling it a "mark", and lines 59 to 69
   leave the priority model undecided until confirmed.

7. **How does `RecordQueue` fit with the `PocketRecords` trait in decision 0019?**
   `docs/decisions/0019-service-runtime-tokio-and-http.md` (lines 29 to 30 and 66) places
   records behind a `PocketRecords` trait with one shared contract check so a future
   log-backed store can replace the in-memory store. The removed trait
   (`git show 2ea0c5f:crates/libpachinko/src/records.rs`, lines 1 to 13) took single store
   steps while `Queue` enforced the rules, whereas `RecordQueue`
   (`crates/record-queue/src/queue.rs`, line 28;
   `docs/decisions/0041-record-queue-crate-and-python-bindings.md`, lines 41 to 44) is a
   concrete in-memory struct that enforces the single-pocket rules itself.

8. **What should the outer queue be named?**
   Today `docs/specs/pachinko.allium` (lines 107 to 110 and 199 to 207) calls the outer
   component `Queue`, and `docs/project/terminology.md` (lines 17 and 26 to 28) defines
   "Queue" alone as the deployment's one queue. Keep the name `Queue` during the spike
   until the maintainer decides, and present naming options with what each option would
   change in `docs/specs/pachinko.allium` and `docs/project/terminology.md`.

9. **Where do the remembered ranks live?**
   That Pachinko remembers leaving keys' ranks is decided in `T101` (2027-01-01) and is not
   reopened. *Maintainer's leaning (2027-01-01, a leaning and not a ruling):* one facility
   that manages remembered ranks for the whole deployment, because it can see across
   pockets. Compare three layouts: (a) each record queue owns its rank memory; (b) the
   layer above asks one store; (c) one deployment-wide facility gives each record queue a
   view of its own ranks. Facts that bear on the choice:
   - `crates/record-queue/specs/record-queue.allium` (line 202) says a remembered rank is
     never shared between queues, and lines 888 to 893 say memories are built in and no
     caller reaches `QueueRankMemory`; layout (c) therefore needs a change there or a clear
     reading of that boundary.
   - `docs/decisions/0041-record-queue-crate-and-python-bindings.md` (lines 51 to 59)
     configures a record queue's memory at creation with built-in implementations only. In
     today's code, `crates/record-queue/src/rank_memory.rs` (lines 33 to 45) keeps
     `RankMemory` as a private `pub(crate)` trait behind `Box<dyn RankMemory>`
     (`crates/record-queue/src/queue.rs`, line 30), and
     `RecordQueue::with_rank_memory(RankMemoryKind)` (`crates/record-queue/src/queue.rs`,
     line 152) selects a built-in memory only; layout (c) would therefore need
     `record-queue` to accept a memory from outside. The trait also documents that a copy
     of a memory shares nothing with the original
     (`crates/record-queue/src/rank_memory.rs`, lines 43 to 44). *Inference, not a ruling:*
     a view of a shared store would not meet that requirement as it stands.
   - `docs/decisions/0019-service-runtime-tokio-and-http.md` (lines 28 to 29 and 37) keeps
     one owner task with no mutex. *Inference from Rust's ownership rules, not a ruling:*
     several `RecordQueue` values cannot each own one mutable store, so layout (c) must
     state who owns the store and how a queue reaches it for a call.
   - `T101`'s hand-back notes show that a sketch of all three layouts gave the same answer
     to every publish and pull across 500 random runs: they can differ only when a pocket
     is removed or when a future limit forgets keys. Because deleting a pocket is open on
     purpose, state how each layout would behave if a pocket were deleted without proposing
     how pockets are deleted.

## Open on purpose

Only deleting a pocket is open on purpose (2027-01-01). Going `idle` or `parked` and
clearing `position` then stays as `docs/specs/pachinko.allium` (lines 239 to 246, 265 to
267, 1411 to 1413, 1490 to 1491, and 1541 to 1542) has it. Today no rule removes a pocket;
the spike must note pocket deletion as open and must not propose an answer. Under question
9, the spike describes how each rank-memory layout would behave if a pocket were deleted,
without proposing how pockets are deleted or deciding whether remembered ranks outlast a
removed pocket (left open in `.scratch/tickets/T101-pachinko-rank-memory-spec.md`).

## Constraints on the sketch

- The `record_queue` Python package counts arrivals itself and hides them from callers
  (`crates/record-queue-py/specs/record-queue-py.allium`, lines 129 to 136), so a sketch
  built directly on `record_queue` cannot show the shared counter between pockets and
  records.
- `RecordQueue` takes `arrival` from its caller and ignores it on a supersede, a stale
  publish, or a refusal (`crates/record-queue/specs/record-queue.allium`, lines 327 to
  329). A new pocket takes its counter value before its first record
  (`docs/specs/pachinko.allium`, lines 683 to 684), and a revived pocket takes its value
  after the triggering record (lines 729, 894, and 906).
- The sketch uses the Python standard library only, with its own small record queue that
  takes an arrival number, one shared counter, and a minimal lease facility that takes
  time as a plain number passed in.
- Python cannot show who owns shared data in Rust. On 2027-01-01 the maintainer therefore
  added a small throwaway Rust check for questions 7 and 9. It shows only which layouts
  compile against `record-queue`. It does not build a pocket, and it decides nothing.

## Scenarios

The sketch must run and assert these ten scenarios against `docs/specs/pachinko.allium`
(line numbers at commit `d4e6535`):

| # | Scenario | Specification lines |
| --- | --- | --- |
| 1 | Publish into a new pocket | `PublishIntoNewPocket` (`678 to 706`) |
| 2 | Claim the front pocket while an earlier pocket is leased | `PullClaimsFrontPocket` (`978 to 1018`) |
| 3 | Two lapses in either order keep the pocket order | `LeaseExpiryKeepsPocketAtFront` (`1494 to 1511`); `docs/decisions/0023-pocket-order.md` (`27 to 28`) |
| 4 | Release with records left moves the pocket to the back | `ReleaseRequeuesPocket` (`1366 to 1390`) |
| 5 | Idle an empty pocket, then revive it with a publish of a new key or a rank higher than remembered | `ReleaseIdlesEmptyPocket` (`1395 to 1416`), `ReviveIdlePocket` (`889 to 899`) |
| 6 | Park a pocket at the expiry limit, then revive it with a publish of a new key or a rank higher than remembered or stored | `LeaseExpiryParksPocket` (`1473 to 1492`), `ReviveParkedPocket` (`901 to 911`) |
| 7 | An acked record stays held through a pull and a newer publish, then the lease lapses | `AckMarksRecord` (`1088 to 1111`), `PullWithinLease` (`954 to 976`), `DeferBehindHeldVersion` (`791 to 813`), `LeaseExpiryKeepsPocketAtFront` (`1494 to 1511`), `ConsumeAckedVersionQueueDeferred` (`1641 to 1656`) |
| 8 | An ack naming the wrong pocket is refused before the pocket is called | `RefuseAckNotHeld` (`1164 to 1180`); `docs/decisions/0025-caller-contract.md` (`42`) |
| 9 | A supersede on a queued record spends no counter value | `Supersede` (`752 to 783`); `crates/record-queue/specs/record-queue.allium` (`327 to 329`) |
| 10 | A key is acked, its lease ends, and the pocket goes idle; a lower-rank publish is stale and an equal-rank publish is refused, and neither revives the pocket (run against all three layouts in question 9) | `AckMarksRecord`, `ReleaseIdlesEmptyPocket`, `ConsumeAckedRecord`, `RememberLeavingKey`, `DropStalePublish`, `RefusePublishEqualRank` in `docs/specs/pachinko.allium` |

## Outputs

- **On branch `prototype/pocket-and-pocket-queue` (never merged to `main`, matching the
  `prototype/record-queue-py` precedent):** the runnable Python sketch under
  `prototype/pocket/`, the Rust check under `prototype/pocket/rust-check/`, and draft
  Allium specifications `docs/specs/pocket.allium` and `docs/specs/pocket-queue.allium`. `just check-specs` already checks `docs/specs/`
  (`Justfile`, line 523). If a draft imports `crates/record-queue/specs/record-queue.allium`,
  both folders must be checked in one run (`docs/how-to/work-with-the-specs.md`, lines 15
  to 18), so that branch also updates the `check-specs` recipe (`Justfile`, lines 523 to
  525) and `SPEC_GROUPS` (`scripts/check_specs.py`, lines 385 to 391). Neither draft
  merges to `main` here; a follow-up ticket lands the new specifications and the matching
  `docs/specs/pachinko.allium` updates in one step so `main` never holds conflicting
  specifications. Because that follow-up ticket takes the draft specifications from the
  prototype commit that the report names, `prototype/pocket-and-pocket-queue` must be
  pushed, with the maintainer's yes, before that follow-up ticket can be picked up.
- **On branch `ticket/t103-pocket-and-pocket-queue-spike`:** the report
  `.scratch/research/pocket-and-pocket-queue/README.md` (naming the prototype commit) and
  four SVG drawings beside it. The report includes: each of the nine questions with its
  answer and evidence, or "still open" and why; the four drawings (the components and who
  calls whom, the pocket's states, each lease end and what the pocket is asked to do, and
  claim order with leased, idle, and parked pockets); a file-and-line list of needed
  changes to `docs/specs/pachinko.allium`, decisions, and `docs/project/terminology.md`;
  and a list of suggested follow-up tickets (not written out in full).

## Files touched

| Branch | Path | Change |
| --- | --- | --- |
| `ticket/t103-pocket-and-pocket-queue-spike` | `.scratch/tickets/T103-pocket-and-pocket-queue-spike.md` | `status:` and hand-back notes |
| `ticket/t103-pocket-and-pocket-queue-spike` | `.scratch/research/pocket-and-pocket-queue/README.md` | spike report naming the prototype commit |
| `ticket/t103-pocket-and-pocket-queue-spike` | `.scratch/research/pocket-and-pocket-queue/*.svg` | four SVG drawings |
| `ticket/t103-pocket-and-pocket-queue-spike` | `.scratch/research/pocket-and-pocket-queue/prior-art.md` | the research that the maintainer asked for at the stop |
| `prototype/pocket-and-pocket-queue` (unmerged) | `prototype/pocket/*.py` | runnable sketch, ten scenarios in `scenarios.py`, tries for the questions in `questions.py` |
| `prototype/pocket-and-pocket-queue` (unmerged) | `prototype/pocket/rust-check/` | scratch crate for questions 7 and 9 |
| `prototype/pocket-and-pocket-queue` (unmerged) | `docs/specs/pocket.allium`, `docs/specs/pocket-queue.allium` | draft Allium specifications |
| `prototype/pocket-and-pocket-queue` (unmerged) | `Justfile` | recipes `prototype-scenarios` and `prototype-rust`; `check-specs` reads `crates/record-queue/specs/` with `docs/specs/` |
| `prototype/pocket-and-pocket-queue` (unmerged) | `scripts/check_specs.py` | the same two folders in one group, because a draft imports `record-queue.allium` |

## Steps

1. **Pickup:** start from `main` (`.scratch/tickets/CONVENTIONS.md` §11), run
   `just initialize`, run `just check` and quote its last line as baseline, and create
   branch `prototype/pocket-and-pocket-queue` in a second worktree from the same base
   commit.
2. **Runnable sketch:** on `prototype/pocket-and-pocket-queue`, build `prototype/pocket/`
   using the standard library only (commits there still run the repository's general text
   hooks such as `editorconfig-checker` and `typos`; `py-lint` and `py-typecheck` cover
   only `crates/record-queue-py/`, per `.pre-commit-config.yaml`, lines 138 to 150;
   ShellCheck, `taplo` and the TOML check read `prototype/` too) and run
   `just prototype-scenarios`, a recipe that exists only on that branch. It exits with `0`
   only when all ten scenarios pass, and then the small tries for the nine questions in
   `prototype/pocket/questions.py`. In a copy of the commit, break one rule on purpose, run
   `prototype/pocket/scenarios.py` there to prove that it fails with a non-zero exit status,
   and quote the failure.
3. **Rust check:** on the same branch, write the scratch crate
   `prototype/pocket/rust-check/`. Its manifest carries its own empty `[workspace]` table,
   its own lockfile, and a path dependency on `crates/record-queue`. Run
   `just prototype-rust`, a recipe that exists only on that branch. It tests the forms that
   compile, and compares the errors of the forms that must not compile with saved ones. A
   plain `cargo check` proves nothing here, because all of the check is test code. For
   question 9, try layouts (a),
   (b), and (c) under one owner and without a mutex. For question 7, try `RecordQueue`
   behind a trait like the removed `PocketRecords`. Where a layout needs a change in
   `record-queue`, such as a public `RankMemory`, make it in a copy inside the scratch
   crate and record it. Quote the compiler's error for each layout that does not compile,
   because that is a result too. The changed copy is
   `prototype/pocket/rust-check/record-queue-open/`.
4. **Stop for maintainer rulings:** show the maintainer draft drawings, what the scenarios
   and the Rust check did, and side-by-side options for each of the nine questions, then wait for rulings.
5. **Draft specifications:** on `prototype/pocket-and-pocket-queue`, write
   `docs/specs/pocket.allium` and `docs/specs/pocket-queue.allium` from those rulings
   (updating `Justfile` and `scripts/check_specs.py` on that branch if needed; see
   Outputs) and pass `just check-specs`.
6. **Report and drawings:** on `ticket/t103-pocket-and-pocket-queue-spike`, write
   `.scratch/research/pocket-and-pocket-queue/README.md` and its four SVG drawings.
7. **Review and hand-back:** run `just check` on the ticket branch, run one
   `.scratch/tickets/CONVENTIONS.md` §14 review checkpoint covering both branches, record
   verification output and verdicts in hand-back notes, set `status: done`, and ask the
   maintainer before pushing either branch or opening a pull request.

## Acceptance criteria

- Baseline `just check` is quoted in hand-back notes.
- `just prototype-scenarios` exits with `0` on `prototype/pocket-and-pocket-queue` with all
  ten scenarios passing, and a deliberate one-rule break is quoted showing a non-zero exit.
- For each of the three layouts of question 9 and for the trait of question 7, the Rust
  check either compiles or its compiler error is quoted, with any change that
  `record-queue` would need.
- Step 4 maintainer rulings are dated and recorded, and `docs/specs/pocket.allium` and
  `docs/specs/pocket-queue.allium` pass `just check-specs` on the prototype branch.
- `.scratch/research/pocket-and-pocket-queue/README.md` names the prototype commit,
  covers all nine questions, embeds all four SVG drawings, lists needed changes to
  `docs/specs/pachinko.allium`, decisions, and `docs/project/terminology.md` with file and
  line, and lists suggested follow-up tickets.
- Nothing under `crates/`, `docs/`, `Justfile`, or `scripts/` changes on the ticket
  branch, one `.scratch/tickets/CONVENTIONS.md` §14 review checkpoint ran with valid
  findings resolved or handed back, and `just check` passes with a clean worktree.

## Verification

- On `prototype/pocket-and-pocket-queue`: run `just prototype-scenarios` (must exit with
  `0` only when all ten scenarios pass, plus the deliberate one-rule break failure quote),
  `just prototype-rust`, `just check-specs` and `just check`.
- On `ticket/t103-pocket-and-pocket-queue-spike`: run `just check`, check that
  `git diff --name-only origin/main...HEAD` lists only
  `.scratch/tickets/T103-pocket-and-pocket-queue-spike.md` and
  `.scratch/research/pocket-and-pocket-queue/`, and check `git status --short` is empty.

## Hand-back notes

The report is `.scratch/research/pocket-and-pocket-queue/README.md`. It names the prototype commit
`a406fa2`. In this ticket, "Queue" for the layer above the pockets is the name from before the
rulings. It is called `Board` now.

- **Baseline:** `just check` at `50fb6b3`, before any edit, in both worktrees: exit 0 each time, "All
  checks passed and the worktree is unchanged."
- **Changes to this ticket:** the maintainer asked on 2027-01-01 for `just` recipes in place of the two
  direct commands, so steps 2 and 3, the acceptance criteria, the verification and `Files touched` name
  them. Scenario 5 no longer says "or stored", because an idle pocket has no stored record.

### Rulings at step 4 (the maintainer, 2027-01-01)

Before ruling, they paused the stop and asked for research on prior art. `prior-art.md` beside the
report has it.

| Question | Ruling |
| --- | --- |
| 1. Expiry count | With the leases: on the lease while the pocket is leased, else in a small table of pockets that wait after a lapse. Cleared when a pocket idles or parks |
| 2. Instead of `leased` | Worked out: `held`, `queued` or `idle`. Only `parked` is stored |
| 3. Lease end | One call: keep, move or park. The pocket answers queued, idle or parked |
| 3b. Last lease id | With the lease facility |
| 4. Skipping | Only claimable pockets are in the pocket queue. The position on the pocket is the truth, and a test compares the index with it |
| 5. Seeing a parked pocket | Not ruled: open on their wish until an answer is needed |
| 6. New pocket first | There is room. Only recorded |
| 7. The trait | None until there is a second store. Decision 0019 is to be amended |
| 8. The name | `Board` |
| 9. Remembered ranks | Each pocket keeps its own, inside its record queue, as `record-queue` works today. Nothing is lent, and decision 0041 stands |

Ruling 9 changed on the same day. The first ruling was one store for the deployment, lent for each call.
The question had given Apache Iggy as stronger support than it is. The maintainer was told, talked it
through, and ruled again for reasons of their own, which are in the report. Checkpoints 1 and 2 below
reviewed the work in its first form.

Deleting a pocket stays open on purpose, and the report proposes nothing.

### Choices of the team, not the maintainer's

- The deliberate break is made in a copy of the commit, not in the worktree.
- Each Rust layout that compiles also runs the rank part of scenario 10 on record queues. The ticket
  asks only what compiles.
- In the drafts, marked as "proposed": reviving a pocket is a call of its own, the board hands a new
  pocket its empty record queue, the end of a hold has two named answers, and asking for the next pocket
  changes nothing.

### Verification on the prototype branch, at `a406fa2`

The breaks ran on a copy of `9fd1758`. `a406fa2` changes only a comment in `docs/specs/pocket.allium`.

- `just prototype-scenarios`: exit 0, "10 of 10 scenarios passed", and every try in `questions.py`.
- The deliberate break, in a copy: a lapse moves the pocket to the next number instead of keeping its
  place. `scenarios.py` exits 1 after scenarios 1 and 2, in `lapses_keep_the_order`, with
  "AssertionError: [4, 2, 1, 3]". The pocket has number 4, which the counter never gave out.
- 22 such breaks of one rule each, in a copy: all caught, 19 by `scenarios.py` and by `questions.py`, 2
  only by the first and 1 only by the second.
- `just prototype-rust`: exit 0. The forms that compile pass their tests. The others fail with exactly
  these errors:

| Form | Error |
| --- | --- |
| Question 9, a stored `Rc` view | `E0277`: `Rc<RefCell<Store>>` cannot be sent between threads safely |
| Question 9, a stored `Arc` view | `E0277`: `RefCell<Store>` cannot be shared between threads safely |
| Question 9, a stored `&mut` view | `E0499`: cannot borrow `*store` as mutable more than once at a time |
| Question 9, a stored `Rc` view without the bounds | It compiles, but its owner does not: `E0277`, `Rc<RefCell<Store>>` cannot be sent between threads safely |
| Question 7, a trait that returns the crate's own answers | `E0639`: cannot create non-exhaustive struct using struct expression |
| Question 7, another store that makes the crate's held set | `E0624`: associated function `new` is private |
| Question 7, the old trait of single steps | `E0609`: no field `position` on type `record_queue::HeldView<()>`; `E0616`: field `records` of struct `record_queue::RecordQueue` is private |

- Layouts a, b and the lent form of c compile, and so does a trait at the level of rules with answers of
  its own. Layout a, the ruled one, needs nothing. Layout c needs `record-queue` to take a memory on
  `publish` and `end`.
- `just check-specs`: exit 0, "check-specs: all waivers and config references verified".
- `just check`: exit 0, "All checks passed and the worktree is unchanged."

### Verification on this branch

At `7a27040`, the last commit that changes the report:

- `just check`: exit 0, "All checks passed and the worktree is unchanged."
- `git diff --name-only origin/main...HEAD`: this ticket, and `README.md`, `prior-art.md` and the four
  drawings in `.scratch/research/pocket-and-pocket-queue/`. Nothing else.
- `git status --short`: empty.

The commit after it changes only this ticket.

### Reviews

Two reviewers with the lenses of §14, in one round each, and triage by an agent that neither wrote nor
reviewed the change. The harnesses were Codex with `gpt-6.2-sol` (conformance) and Antigravity with Gemini
Neon high (breakage). The author and the triage were Claude Opus 5.6 in Claude Code.

| Checkpoint | Commit | Record | Result |
| --- | --- | --- | --- |
| 1. Sketch and Rust check, before the stop | `0ad986a` | `ai_tmp/review/T103-1/verdicts.md` | 12 findings, one of them found by both. All valid, two in part, and one as an option rather than a fault. Fixed in `a04962d` |
| 2, part 1. The two drafts | `62bd953` | `ai_tmp/review/T103-2/verdicts-drafts.md` | 15 findings, with three overlaps between the two reviewers. All valid, some in part. Fixed in `fa97847` |
| 2, part 2. This report | `160a680` | `ai_tmp/review/T103-2/verdicts-report.md` | 14 findings, two of them found by both. All valid, two in part. Fixed in `464c44f` |
| 3. Ruling 9 changed: the sketch, the drafts and this report | `9fd1758` and `a283225` | `ai_tmp/review/T103-3/verdicts.md` | 5 findings, one of them found by both: three medium, two low. All accepted, and none against the ruling. Fixed in `a406fa2`, `e1792a7` and `7a27040` |

High-severity findings were valid at checkpoints 1 and 2, and no second round was run. Instead, after
checkpoint 1 the triage agent ran the reviewers' own failing cases on the fix commit. After part 1 of
checkpoint 2 it read each fix and ran `just check`.

- **Checkpoint 1, valid:** scenarios 6 and 8 missed two faults (C1, C2). The changed copy of
  `record-queue` dropped payloads before it remembered their ranks (C3, B6). Layout c stored its view in
  Python, which Rust refuses (B3). Claims about questions 3, 7 and 9 went too far (B1, B2, B4, C4 to C6).
  Saying keep, move or park was an option to try, and not a fault (B5). It became the ruling.
- **Checkpoint 2, part 1, valid:** only a publish may revive a pocket (D1). The end of a hold promised more
  than the record queue does (D2, DB1). A new pocket's record queue must remember no rank, and a move needs
  a position (DB2, DB3). Who checks a pocket key (D4), and gaps in the table of states, the wording and
  the list of changes (D3, D5 to D9, DB4 to DB6).
- **Checkpoint 2, part 2, valid:** the report gave Iggy as stronger support for the first ruling on
  question 9 than it is, and misplaced a remark about Redis (R1, RB1). It left out the specification
  check and split tickets 1 and 2 badly (RB2). What the tests of a panic show was said too widely, and no
  way was open to place a pocket before the drop (R2, RB3). Claims about scenario 10, the pocket order,
  Kafka and Valkey were too wide (R3, R4, R7, R8). The wording of two rulings, these notes, and labels in
  three drawings were corrected (R5, R6, RB4 to RB6).
- **Checkpoint 3, valid:** the list of changes left out the entity and two invariants of the remembered
  ranks (C9-1). The prior art read more into Kafka and DataFusion than they show (C9-2, CB1). A comment in
  the draft said that no rule reads the count of ranks, and one does (C9-3). A condition about the Python
  package was left over from the first ruling (CB2).

Parts of findings that were not accepted:

| Finding | Part not accepted | Why |
| --- | --- | --- |
| Checkpoint 1, B2 | That layout b "breaks" when its store is overruled | It needs a rule that forgets ranks, and there is none |
| Checkpoint 1, B4 | That a stored view is open to us | A stored shared view still makes the owner not `Send` |
| Checkpoint 1, B5 | That a lease end with a position is a fault | No wrong result was shown. It was tried as an option |
| Drafts, DB2 | A second guard on the position | The sequences shown break two promises of the board, so a guard would check a promise twice |
| Drafts, DB3 | Refusing a position that is given with keep or park | It is harmless, and the draft says that it is not used |
| Drafts, DB4 | That the answer of `record-queue` does not tell whether an arrival was used, and one answer type for each call | It can be worked out, and the draft now says how. The two named answers are marked as proposed |
| Drafts, DB5 | An argument for the lent ranks in each rule, and a policy that changes on reading | The form follows `record-queue.allium`, and the policy is a guess about later work |
| Drafts, DB6 | A list of the calls that enter and leave the index | It would repeat the table of states |
| Report, RB1 | That Iggy's version with borrows for memory only worked | The same page says that it failed too |
| Report, RB5 | An arrow head on the line for the lent ranks | It would look like a call by the store |

### Handed back

- The report's lists of changes and its six suggested tickets. The first needs the branch
  `prototype/pocket-and-pocket-queue` to be pushed, with the maintainer's yes.
- Four open questions: seeing a parked pocket, deleting a pocket, one call for a publish that places its
  pocket, and a call that does not fit a pocket's state.
- Not run: speed at 100,000 pockets, a whole lease end of the board that fails half way, and a pocket in
  Rust.
