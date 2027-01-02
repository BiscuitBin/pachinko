# The pocket, the pocket queue and the board

This report is for the maintainer, and for whoever picks up the follow-up tickets of
`.scratch/tickets/T103-pocket-and-pocket-queue-spike.md`. It says what the spike found, what was
ruled on 2027-01-01, what is still open, and what has to change.

**Answer:** the design holds. A pocket works without knowing a lease, a consumer or a clock. Ten
scenarios from the specification pass in a runnable Python sketch, and two draft specifications
describe the result. The maintainer ruled on eight of the nine questions, and left the ninth, how to
see a parked pocket, open until an answer is needed. Ruling 9 changed later that day: each pocket keeps
its own remembered ranks ([why](#why-ruling-9-changed)).

Everything that was tried is on the branch `prototype/pocket-and-pocket-queue`, at commit `a406fa2`.
That branch is never merged. Three forms that were not kept are only at its older commits: the expiry
count on the pocket, and a lease end that gives only a position, at `a04962d`, and the lent store of ranks
as the main path, at `fa97847`.

## The parts

![The board is on top and calls three parts in order when a consumer claims a pocket: the leases, the pocket queue, then the pocket. The pocket queue reads the positions on the pockets. The pocket contains a record queue, with the remembered ranks in it.](components.svg)

The **board** is the layer above the pockets, which the specification calls `Queue` today. It is the
only part that calls the others, in one task and without a mutex ([decision 0019][d0019]). Any index
in the pocket queue is worked out from the positions on the pockets.

## The states of a pocket

![Queued and held pockets have a position, idle and parked pockets have none. A pull with a limit of 1 or more makes a queued pocket held. At the end of the hold, keep or move makes it queued, or idle with no records left, and park makes it parked, empty or not. Only parked is stored.](pocket-states.svg)

**Held** replaces `leased`: a pocket is held while its hold is open, so it can tell by looking at its
own records. `parked` is stored because a pocket can park with no records, and would then look idle.

## What a lease end asks of the pocket

![Five lease ends. Released: move to the next number, which is not used if no records are left. Lapsed below the limit: keep. Lapsed at the limit: park, with records or without. The pocket answers queued, idle or parked.](lease-ends.svg)

The left column is the board's view: only the board knows that a lease was released or lapsed. The
pocket hears keep, move or park, in one call, and answers what became of it. The **limit** is
`max_consecutive_expiries`.

## Which pocket is next

![Six pockets, of which only the two queued ones are in the pocket queue. If a held pocket has records left, a lapse below the limit brings it back at its old place, and a release puts it at the back.](claim-order.svg)

A claim takes a pocket out of the order, so nothing has to be skipped. A pocket comes back only if it is
queued again: a lapse at the limit parks it, and one with no records left goes idle. If two pockets lapse
and both keep their place, their order is the same whichever lapses first ([decision 0023][d0023]).

## The nine questions

All rulings are the maintainer's, of 2027-01-01. "Sketch" means that a run of
`just prototype-scenarios` at `a406fa2` asserts it. "Rust check" means `just prototype-rust` there.

| # | Question | Ruling | Evidence |
| --- | --- | --- | --- |
| 1 | Where is the count of lease expiries in a row? | With the leases: on the lease while the pocket is leased, else in a small table that holds only pockets waiting in line after a lapse. Cleared when a pocket idles or parks | Sketch: the same decisions as one count for each pocket key in 400 random runs, and no entry left for an idle or parked pocket |
| 2 | What replaces `leased`? | The state is worked out: `held`, `queued` or `idle`. Only `parked` is stored | Sketch: a pocket has an active lease exactly while its hold is open, after every call in the scenarios. Working out `parked` too would fail only if the limit is 1 |
| 3 | What is the pocket asked to do at a lease end? | One call: keep, move to a number, or park. It answers queued, idle or parked | Sketch: scenarios 3 to 7. At `a04962d`: the same results as a call with only a position, in 200 random runs |
| 3b | Who keeps the shared numbers? | The lease facility keeps the last lease id. The rest was said in the question and not chosen apart: the board keeps the counter, the latest time and the shed queues, and answers `created` | Sketch: built this way |
| 4 | How are leased pockets skipped? | They are not in the pocket queue. The position on the pocket is the truth, and the real code gets a test that the index matches it | Sketch: the index is compared with the pockets after every call in the scenarios |
| 5 | How would someone see a parked pocket? | **Not ruled.** Open until an answer is needed | See [Still open](#still-open) |
| 6 | Is there room for new pockets first? | Yes, and the spike only records it | Sketch: one flag on the pocket and one more field in the index give the order of [decision 0038][d0038] |
| 7 | Does `RecordQueue` sit behind a trait? | No trait until there is a second store | Rust check: a trait at the level of rules takes today's `RecordQueue` unchanged, and a separate store, so one can still be added later. The old trait of single steps does not fit (`E0609`, `E0616`) |
| 8 | What is the outer queue called? | `Board`. This replaces the ruling of 2026-12-30 that "Queue" alone means the deployment's one queue | Known cost: newcomers may think of a task board |
| 9 | Where do remembered ranks live? | In the pocket, inside its record queue, as `record-queue` works today. Nothing is lent, and decision 0041 stands. This replaces the first ruling of the same day, one store that is lent for each call | See the table below, [why it changed](#why-ruling-9-changed), and [prior art](prior-art.md). Sketch: a pocket can say how many keys it remembers, for information only |

Question 9 in Rust, against the bounds that `record-queue` has today:

| Layout | Compiles | What it needs |
| --- | --- | --- |
| **a. Each record queue owns its ranks (ruled)** | **Yes** | Nothing. This is today's crate |
| b. The board asks one store itself | Yes | Nothing, but each rank is kept twice and a rule of the record queue is repeated |
| c. One store, lent for each publish and each hold end (the first ruling) | Yes | `publish` and `end` that take a memory, and a record queue with none of its own |
| c, but each record queue stores its view | No: `E0277` for `Rc` and `Arc`, `E0499` for `&mut` | It would need a mutex, which decision 0019 rules out, or weaker bounds, and then its owner cannot move between threads |

Scenario 10 passes in a, b and c in Python, and the three agree in 300 random runs there. Rust runs only
its rank part, on record queues: which publishes are new, stale or refused, and that two queues share no
rank. It gives the same answers in a, b and c.

### Why ruling 9 changed

The first ruling, also of 2027-01-01, was one store for the deployment, lent for each call. The sketch, the
Rust check and the prior art were first read with it in mind. The question had given Apache Iggy as
stronger support than it is. The maintainer was told, talked it through, and chose layout a for reasons of
their own. The main one is a pocket that is complete in itself. They also noted that a shared store could
still come later.

The rest is **a direction for later, not a ruling**, and nothing here is designed for it:

- The system puts memory pressure on the pockets, and first on those that are out of line.
- Each pocket decides by its own trade-offs how it uses less memory, for example by moving to disk.
- It may also be easier to recover from a write-ahead log.

**Choices of the team, not rulings.** The drafts mark each as "proposed": reviving a pocket is a call of
its own; the board hands a new pocket its empty record queue; the end of a hold has two named answers,
the shed versions and the pocket's fate; and asking for the next pocket changes nothing, so the claim is
the board's.

## Still open

| Question | Why it is open |
| --- | --- |
| How would someone see a parked pocket? | The maintainer's wish. The pocket is the same under every option below, and the answer to a lease end already says `parked` |
| How is a pocket deleted, and do its remembered ranks outlast it? | On purpose. If a pocket were deleted, its ranks go with it in layout a. In b and c they could go or stay. If they stay, the first publish into a new pocket of that key has to be judged by them before the pocket is made |
| Should a publish also place the pocket that it revives or creates? | The drafts keep two calls in one outcome, because the pocket's number depends on whether the record used one. One call would need the pocket to be offered a number and to answer how many it used |
| What does a pocket do with a call that does not fit its state? | The drafts name the two kinds of answer, a refusal or a fault of the caller, and choose neither |

The options for seeing a parked pocket, without a ranking:

| Option | What changes | Text that stands against it today |
| --- | --- | --- |
| Nothing, as today | Nothing | None |
| A tick's report names the pockets that it parked | The report | `docs/specs/pachinko.allium` 2201 to 2205: a tick reports lapsed leases and two counts |
| Look at one pocket by its key | A new read | None found. Decision 0030 rules out a list |
| List the parked pockets | A new read, which looks at every pocket or needs an index | [Decision 0030][d0030], line 45: no listing of live pockets |

Each of the last three was tried in the sketch, and none changes the state of a pocket.

## What this does not show

- **No pocket exists in Rust.** The Rust check covers record queues and their ranks, and no pocket.
- **The board's outcome was not tried with a failure half way through a lease end.** The specification
  wants a lease end whole. `record-queue` has one exception: if dropping an acked payload panics, the
  shed versions can be lost. A test on the branch shows that a record queue still remembers its ranks
  after such a panic. Two small trials are not on the branch. In the first, a reviewer's, the pocket was
  placed only after the record queue had returned: the panic left an idle pocket with a position, and the
  shed versions were lost. In the second, a small form tried in a copy, a guard in the pocket placed it
  when the call was left, also by the panic, and read only then whether records were left. The place was
  right, with records left and without. It used today's `record-queue`, so that crate needs no change
  for this. Ticket 2 settles the place, and ticket 4 the lost shed versions.
- **No speed was measured.** Decision 0023 wants `O(log N)` at 100,000 pockets.
- **Random runs compare the sketch with itself,** not with the specification. Only the scenarios have
  numbers that were worked out by hand from the specification.
- **The checker does not prove the drafts.** `just check-specs` passes, but promises in prose, and
  whether a rule does what the sketch does, were only read.
- **Left out of the sketch:** record names, the range of a rank, the batch cap, renew, the decay of shed
  versions, and the refusal of a bad configuration.

## What has to change

Line numbers are at `50fb6b3`. "Ruled" gives the number of the question. "Follows" is what that ruling
makes necessary.

### `docs/specs/pachinko.allium`

| Lines | Change | Why |
| --- | --- | --- |
| 6, 14, 35, 107-110, 186-211, every `Queue` and `queue:` (224, 501-540, 1967-2211) | `Queue` becomes `Board`. "Queue alone means the deployment's one queue" goes | Ruled, 8 |
| 16, 18-20, 42-45 | Includes and Dependencies: import the two new modules | Follows |
| 33-34, 2253, and its history 2242-2249 | Where ranks are kept is answered: by each pocket's record queue. Whether they outlast a removed pocket stays open | Ruled, 9 |
| 111-115, 121-122 | States: `held` for `leased`; position while queued or held | Ruled, 2 |
| 126-127 | "say the pocket order": the name pocket queue is now accepted | Ruled before the spike |
| 156-158 | `PocketFate` gains `parked`, or the pocket's own is used. `Released` still answers only queued or idle | Ruled, 3 |
| 218-273 | `Pocket`: `status` (225), the count (227), `leases` and `active_leases` (236-237), the `transitions` (239-246) and the lease invariants (252-258) go. What is left moves to `pocket.allium` | Ruled, 1 and 2 |
| 269-271 | `ExpiriesWithinLimit` moves to the lease and to the table of waiting pockets | Ruled, 1 |
| 401-444, the `Lease` entity and its comment | Gains the count of expiries in a row. A new small table holds the count of a queued pocket that waits after a lapse, and of no other | Ruled, 1 |
| 194-206, 494-514, 993-996, 1006, 1815-1820, 2083-2087 | `last_lease_id` moves to the lease facility: where it starts, how an id is allotted, and the invariant that bounds it. How ids are made, and that none is used twice, stay as they are | Ruled, 3b |
| 248-250, 54-62 | `PocketKeyValid` stays true of a pocket. The board checks the first record's name before it makes the pocket (`ValidPocketKey` in `pocket.allium`) | Follows, 2 |
| 678-706 | Make the pocket, then publish its first record. 690 goes | Follows, 1 |
| 708-718, 739, 776, 807 | `PocketTouched` becomes the board's call `Revive`. 712-713, "keeps its consecutive_expiries", goes | Ruled, 1 |
| 883-911 | The two revive rules become one in `pocket.allium`. 897 and 909 go: nothing is left to clear | Ruled, 1 |
| 954-1018 | Ask the pocket queue, then pull from the pocket. 962, 991 and 1005 change. The claim takes the count from the table to the lease | Ruled, 1, 2 and 4 |
| 954-1018, 1033-1047, 2089-2095 | Kept by the board, because the pocket takes the limit that it is given: the cap `max_pull_batch` on both pulls; no claim for a limit below 1 (`NothingClaimed`), apart from no pocket waiting (`NoPocketAvailable`); a lease that is extended even by an empty batch | Follows, 2 and 4 |
| 1078-1086, 1102, 1217 | An ack or a nack clears the count on the lease | Ruled, 1 |
| 1366-1416 | Release: one `EndHold` with move. The two rules differ only in the fate. 1376, 1384-1386, 1404 and 1411-1413 change | Ruled, 1, 2 and 3 |
| 1473-1543 | Lapse: one `EndHold` with keep or park. 1489, 1509 and 1540 change: the count goes to the table only if the pocket is queued again, and is gone when it idles or parks | Ruled, 1, 2 and 3 |
| 1513-1524 | The comment on an empty pocket names the count: same change | Follows, 1 |
| 1545-1554 | Say that the pocket's part and the board's part of a lease end are one outcome. `record-queue.allium` 957-961 has an exception: if dropping an acked payload panics, the shed versions can be lost, and nacked ones would never become dead letters (against `EveryDropIsVisible`, 1992, and decision 0026). *Inference, not tried:* the board avoids this if a payload is plain bytes, because dropping them runs no code of a caller. Say so | Follows, 3 |
| 1320-1325, 2155-2165 | Comments on a release, on parking and on a lapse: reread them with the new words. 2160 and 1461-1462 also change when new pockets go first (decision 0038) | Follows, 2 and 3 |
| 345-361, 1712-1730, 1834-1844 | Remembered ranks: the entity `RememberedRank`, the rules `RememberLeavingKey` and `RaiseRememberedRank`, and the invariants `OneRememberedRankPerKeyPerPocket` and `RecordAboveRememberedRank` go. `record-queue.allium` has them all, for each record queue. The range of a remembered rank goes too (358-360), because that entity has it. Three things stay with the board: a remembered key is a valid record name (354-356), an idle or parked pocket keeps its ranks (346-348), and none is removed for capacity (1981-1990). No rule in the drafts or in `record-queue.allium` removes a rank, but they do not state the last two. The publish rules that read the entity (727, 823 and 872) change with it, and are in the ranges left to choose below | Ruled, 9 |
| 1822-1826, 1887-1891 | Stay with the board. 1890 reads `position != null` for the two states | Follows, 2 |
| 1846-1851, 1860-1863 | "A pocket is held exactly while it has one active lease": the link that the pocket no longer knows | Follows, 2 |
| 1865-1872 | `MarkedPocketHasNoExpiries`: about the lease's count | Follows, 1 |
| 1874-1879 | `UniquePocketPosition` moves to `pocket-queue.allium` | Follows, 4 |

Left for the follow-up to choose: the record rules and entities (276-341, 720-880, 1020-1031, 1088-1320, 1587-1710) repeat `record-queue.allium`. With the import they can go, and the board keeps its own refusals, times and shed lists.

### `crates/record-queue/specs/record-queue.allium`

| Lines | Change |
| --- | --- |
| 38 (ruling 8) | "the deployment's one queue everywhere else" goes |

`record-queue-py.allium`: nothing found that must change.

Ruling 9 changes nothing in either file.

### `docs/project/terminology.md`

| Lines | Change | Why |
| --- | --- | --- |
| 16-17 | Two new rows, for `pocket.allium` and `pocket-queue.allium`; 17 says "queue" and "pocket" | Follows |
| 24 | Alternative text and the drawing `terminology/queue.svg`: one board; a pocket is held | Ruled, 2 and 8 |
| 26-27 | "Queue alone means the deployment's one queue" goes | Ruled, 8 |
| 40 | "pocket queue" leaves the words to avoid, and gets its own row | Ruled before the spike |
| 36-49 | A row for `board` | Ruled, 8 |
| 49 | "deployment (one queue each)" | Follows, 8 |

### Decisions and other pages

| File | Lines | Change | Why |
| --- | --- | --- | --- |
| 0019 | 30 and 66 (and the row about records in `docs/explanation/architecture.md`, 78) | No `PocketRecords` trait until there is a second store | Ruled, 7 |
| 0023 | 22-23, 27-30 and the drawing | `held` for `leased`. The position stays on the pocket | Ruled, 2 |
| 0023 | 35-36 | The rejected "queue-owned queued list" stays rejected as the truth. The index is worked out from the positions, and a test compares them | Ruled, 4 |
| 0038 | 55-57 | Nothing ruled changes. The suggested Boolean has room on the pocket, and a pocket that is queued again after a lapse (`keep`) can keep its standing. How the standing is stored, its name and the priority model stay open | Ruled, 6 |
| 0019 | the drawing `0019/owner-task.svg`, 3 and 52 | Its description and a label name `PocketRecords` | Ruled, 7 |
| 0026 | 35-37, 41-43, 64 | `queue.latest` is the board's | Follows, 8 |
| 0041 | 17-19 | "the multi-pocket queue in `libpachinko`" is the board with its pockets | Follows, 8 |

Also: `docs/reference/testing.md` 83 says "a queued or leased pocket" (ruling 2).

Lines 51 to 59 of decision 0041, on the rank memory of a record queue, stand as they are (ruling 9).

### The specification check

`pocket.allium` imports `record-queue.allium`, and an import resolves only when both folders are checked
in one run. The prototype branch has both changes.

| File | Lines | Change |
| --- | --- | --- |
| `Justfile` | 523-524 | The first `alliumpy gate` call reads `crates/record-queue/specs/` with `docs/specs/` |
| `scripts/check_specs.py` | 385-391 | The first group in `SPEC_GROUPS` gets the same second folder |

## Follow-up tickets

Suggestions, in the order in which they can start. Ticket 1 reads the prototype branch, so it has to be
pushed first, with the maintainer's yes.

| # | Ticket | Depends on |
| --- | --- | --- |
| 1 | The pocket, the pocket queue and the board, in one step: the specifications, the decisions, the handbook pages, the drawings and the specification check, as listed above. It first settles two open questions: one call for a publish that places its pocket, and a call that does not fit a pocket's state | The pushed prototype branch: `docs/specs/pocket.allium` and `docs/specs/pocket-queue.allium` |
| 2 | The pocket in Rust, in `crates/libpachinko`. Its place is right even if dropping a payload panics. Its tests for the state table are written by hand, because the checker lists none | 1 |
| 3 | The pocket queue in Rust, in `crates/libpachinko`, with the test that its index matches the pockets | 2 |
| 4 | The board in Rust, in `crates/libpachinko`, with the lease facility. It keeps a lease end whole, the shed versions included | 2 and 3 |
| 5 | Measure claim, release, idle and park at 100,000 pockets against decision 0023 | 4 |
| 6 | Research: memory pressure on pockets, moving those out of line to disk, and recovery from a log. The limits that hold: ranks are never compared between keys, and no clock decides. To forget a rank weakens the promise that a key never goes back, and to move it to disk does not | 4 |

[d0019]: ../../../docs/decisions/0019-service-runtime-tokio-and-http.md
[d0023]: ../../../docs/decisions/0023-pocket-order.md
[d0030]: ../../../docs/decisions/0030-record-names-and-put-route.md
[d0038]: ../../../docs/decisions/0038-shed-listing-and-new-pocket-first.md
