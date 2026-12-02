---
id: GD16
title: "Gleam double: the rulings record and the notes' status"
status: todo
depends_on: [GD13, GD14, GD15]
parallel_with: []
branch: build-gleam-double
estimated_size: M
---

# GD16: Gleam double: the rulings record and the notes' status

## Context

The facts below are those of commit `bd48a536095c8b0feee61317d51b627a3bee37d7`. Every
line number in this ticket is a line at that commit. GD13, GD14 and GD15 edit
`gleam-double/SPEC-NOTES.md` before this ticket starts, and the series index has moved
since, so each place is also given by a phrase it holds, and step 1 finds it again by that
phrase. "SN" is `gleam-double/SPEC-NOTES.md`, "R" is `gleam-double/README.md` and "M" is
`docs/specs/pachinko.allium`.

`build-python-double` was merged into this branch at
`e92abc11a26afe5e5dbfd73982647e0cc05d73d0`. It brought the maintainer's later rulings, and
the Gleam notes and guides record none of them:

- The notes record four rulings, undated. SN:43-55, "The maintainer's rulings, followed",
  holds a four-row table (N32, N24, N31, N38) and says that
  `.scratch/python-double/PD07-inspection-contract.md` "is still todo". PD07 is
  `status: done` (its line 4). Its ruling of 2026-11-20 (PD07:536-550): an ended lease is
  an implementation detail, which an implementation "may keep ... or forget"; a pocket's
  records are a set, read by key; the pocket order is only derived; the ports of S053,
  S066, S075, S091 and S093 stand.
- `double/SPEC-NOTES.md:40-95`, "The maintainer's rulings so far", dates every ruling made
  on the Python double: two on 2026-11-18, two on 2026-11-19, one on 2026-11-20 and eleven
  on 2026-11-24 (rows at :80-95). Its :325-332 dates the closure of open questions 5 and 7
  (2026-11-23) and 3 and 4 (2026-11-24). Commit `5e1e4f398ed241ba911f61934b73e86e22e2ec37`
  closed those four in the module, and commit `836c6317b083110989d44956887db3339c6e016e`
  put findings 15, 8, 6 and 7 (the last two in part) into it; every other finding went to
  a ticket, T40 to T47.
- Rulings recorded only in tickets: questions 2 and 6 in `tickets/T39-decide-q2-q6.md`
  (question 6 "2026-11-23, details 2026-11-24" at T39:36, question 2 "2026-11-24" at
  T39:67); the clock rulings in `tickets/T42-clock-model.md:32-53` ("all 2026-11-24");
  the caller-contract rulings in `tickets/T43-caller-contract.md:37-50` ("all
  2026-11-24"), whose ruling 2 says a lease's id is "unique for the deployment's life,
  never reused" and "is a UUIDv7" (T43:43-45) and whose ruling 3 says "An implementation
  may forget an ended lease" (T43:46-50); and the ids' format, ruled on 2026-11-25
  (SN:209-218, and the message of commit `2dcfd80cfe05737d7bcf9c14444fbc28054f4d84`).
  Its call on the lease id (T43:228-229) separates minting from input: "The service
  always mints a UUIDv7, and an id it never minted is simply not found", and a presented
  id gets "No version check", only the 36-character and variant checks.

"The maintainer's four rulings" is now a stale count in three living places: R:6 ("the
four rulings the maintainer made on the Python double"), SN:3-4 ("read with the
maintainer's four rulings on the Python double") and `.scratch/gleam-double/README.md:16`
("read with the maintainer's four rulings in"). Eleven more hits are the shared rule of
GD01 to GD07 and GD07's record: they are history and stay. Command:
`rg -n -i 'four rulings' gleam-double/README.md gleam-double/SPEC-NOTES.md .scratch/gleam-double/`
gives 14 lines. The phrase is ambiguous besides: the message of `5e1e4f398ed241ba911f61934b73e86e22e2ec37` says "Four
rulings change only the module's wording" (open questions), and that of `836c6317b083110989d44956887db3339c6e016e`
"four rulings in the specification" (findings).

PD07 is still called open, or its answer still awaited, in the living notes and index:

| Where | Phrase | What PD07 says |
| --- | --- | --- |
| SN:47-48 | "which takes them up, is still todo" | done |
| SN:180-181, item 4 | "If PD07 makes an inspection order part of the contract" and "if PD07 or open question 2 makes an entry" | records and pockets: not contract; shed queues, publishers and consumers: not ruled (PD07:669-678) |
| SN:1090, G37 | "PD07 takes it up." | an ended lease is a detail, keep or forget |
| SN:1221, G49 | "investigation; PD07 takes it up." | by key, for good |
| SN:1699, G67 | "N38's stay open in PD07, which may change these ports." | the ports stand |
| SN:1923-1924, G19 | "PD07, which asks whether the inspection shape is part of the contract, is still todo." | done |
| SN:1926, G19 | "If PD07 makes an inspection order part of the contract" | as item 4 |
| SN:2576, G64 | "If PD07 or open question 2 makes an entry" | PD07 named no entry; question 2 is ruled in T39 |
| `.scratch/gleam-double/README.md:290-294` | "PD07 is not a blocker." | done; the five ports stand |
| `.scratch/gleam-double/README.md:183-184` | PD09 "is on `build-python-double` ... and not on this branch" | merged at `e92abc11a26afe5e5dbfd73982647e0cc05d73d0` |

SN:1684 ("added them to PD07's scope") is history and stays, as do the done GD tickets'
hand-backs (GD02:1078-1081, GD03:1115-1116, GD04:1242-1244, GD05:980-982,
GD06:1222-1224, GD07:1094-1099) and GD08:730-731.

Other places a base ticket has ruled on, and that read as open or as wrong:

- **Ended-lease retention.** R:313-315 says "An ended lease remains in the snapshot, under
  the maintainer's ruling on the Python double's N24", and SN:51's row says "An ended
  lease stays in the state." The ruling that now governs is PD07's of 2026-11-20, which
  permits keeping or forgetting, and T43:46-50 carries it on. This double keeps every
  ended lease, which is permitted; the attribution is stale.
- **G57** (SN:1406-1410): "one active lease per pocket keeps two lapses apart. So the
  order changes no pocket and no record." That holds only for a tick whose lapses all
  succeed. `core.run_due` stops at the first outcome that fails and keeps those before it
  (`gleam-double/src/pachinko_double/internal/core.gleam:164-190`), and `core.tick` runs
  the due lapses in that one sweep (`:209-218`). So when a lapse fails, which lapses ran,
  and so which pockets end the tick leased, turns on the order (a reading of the code,
  not a test).
- **G58** (SN:1440-1443) asks whether "nothing is due once a tick succeeds" is intended.
  T42's ruling 3 (T42:41-43): "A tick drains ... So an entry a lapse creates with a zero
  TTL decays in the same tick."
- **G59** (SN:1511-1515) asks "does the specification mean `now` never to go back?" T42's
  ruling 1 (T42:34-37): "`now` never decreases. A refusal does not advance it." Ruling 4
  (T42:44-50) makes anchored monotonic time the starting position for the source. Still
  open: tick atomicity, a tick with nothing due, and the final source (T42:77-80, 92-94).
  The owner passes `core.tick` the clock's reading as given
  (`gleam-double/src/pachinko_double.gleam:126`), and two tests set the clock back
  (`gleam-double/test/owner_test.gleam:41`, `gleam-double/test/expiry_test.gleam:77`).
- **G27** (SN:926-928) asks whether the specification should declare a lease's identity
  and say "that two leases never share one", and item 5 (SN:184-185) asks the second
  half. T43's ruling 2 answers both. The double takes the id it is handed without
  checking it (SN:897-901), and `owner_test.gleam:109-118` gives two active leases one id
  on purpose.
- **G64** (SN:2575-2577) asks for an entry's identity "if PD07 or open question 2 makes an
  entry something a reader names". Question 2 is ruled (T39:67-74): an operator lists both
  shed queues, read-only. That settles who reads an entry and what it carries, not whether
  each entry needs an identity of its own, so the question stays with its premise updated.
- **G15 and G54** say "N32's, which the ruling leaves open" (SN:722-725, SN:1313-1315).
  They are accurate: T43's open point 1 keeps the publish-answers-nothing ruling "which
  stands until this point is ruled" (T43:77-79).

The notes have no index of the base tickets that bind this double and have no `GD`
counterpart. T39, T45, T46 and T47 each have one (GD22, GD19, GD20, GD21). T40, T42 and
T43 change no behaviour themselves (T40:49, T42:23-25, T43:30-32), and their follow-ups
name only the Python double. T41 and T44 investigate. T48 and T49 carry their own step 7
for this double (T48:553-561, T49:672-681). Their line cites, "note G68 (from line
2591)" and item 9 "(lines 203 to 208)" (T48:287-289, T49:369), were true at
`e92abc11a26afe5e5dbfd73982647e0cc05d73d0`; at `bd48a536095c8b0feee61317d51b627a3bee37d7` they are 2601 and 203-218, and GD13 to this ticket move them
again. T49 depends on T45 (T49:5), whose counterpart here is GD19.

## Goal

The notes carry a dated record of every ruling the maintainer has made that binds this
double, with where the double stands on each. PD07 reads as done everywhere it is living
text. The notes whose questions a base ticket's ruling answers outright (G27, G58, G59 and
item 5) say so, and the agreement table and the record name each finding's ruling. G57
says when its claim holds, and G64 asks its question on the ruled premise. The guide, the
notes and the series index no longer count "four rulings". The series index holds a watch
list of the base tickets with no `GD` counterpart.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules (0) | none |
| Scenarios (0) | none |

## Decisions fixed in this ticket

The first group follows the series' rulings and the base tickets. The builder does not
reopen them.

- **Docs only.** No file under `gleam-double/src/` or `gleam-double/test/` changes. The
  coverage check stays strict at 93, 32 and 35, and the test count of `just gleam-double`
  is the base's. No fenced block of `gleam-double/README.md` changes, so the guide's drift
  check is untouched.
- **Dates come only from commit messages, ticket text and `double/SPEC-NOTES.md`.** The
  source of each date is in "Files touched".
- **The heading stays "The maintainer's rulings, followed".** T48:288-289 names "the table
  under "The maintainer's rulings, followed"", and T48:561 and T49:681 say "the rulings
  table gains a row". The base tickets stay as written, so the record is built under the
  heading they name. The record is the shape of `double/SPEC-NOTES.md:40-95` (prose, then
  a dated table), not its text. Its lineage figure is GD18's.
- **A ruling not in the module is recorded as such, not followed.** This double follows
  the module; a ruling recorded only in a ticket is dated, marked "not in the module", and
  named on the watch list or against the `GD` ticket that will follow it.
- **The record holds 23 rows**: the four rulings of 2026-11-18 and 2026-11-19, PD07's of
  2026-11-20, the four open-question closures of 2026-11-23 and 2026-11-24, the rulings
  on open questions 2 and 6 recorded in T39, the fourteen findings' rulings of 2026-11-24
  as `double/SPEC-NOTES.md:85-95` groups them, and the ids' format of 2026-11-25. Ten are
  not in the module.
- **History stays.** The done GD tickets, their hand-backs, GD08:730-731 and SN:1684 are
  not edited.

The second group is this ticket's own text, written from a scan of the tree at
`bd48a536095c8b0feee61317d51b627a3bee37d7`. The builder writes it as given and reports under Departures if a place has
moved under GD13 to GD15 so that a text cannot stand.

### The guide, the notes and the index stop counting four rulings

In R:4-6, "together with the four rulings the maintainer made on the Python double."
becomes:

  ```markdown
  together with the maintainer's rulings, which [`SPEC-NOTES.md`](SPEC-NOTES.md) dates
  under "The maintainer's rulings, followed".
  ```

In SN:3-4, "read with the maintainer's four rulings on the Python double." becomes:

  ```markdown
  read with the maintainer's rulings, which "The maintainer's rulings, followed" dates.
  ```

In `.scratch/gleam-double/README.md:16-17`, "read with the maintainer's four rulings in
`double/SPEC-NOTES.md`." becomes:

  ```markdown
  read with the maintainer's rulings: at first the four in `double/SPEC-NOTES.md` that
  shared rule 1 of GD01 to GD07 lists, and from GD16 on the dated record under "The
  maintainer's rulings, followed" in `gleam-double/SPEC-NOTES.md`.
  ```

### The Findings introduction and the rulings record

SN:38-41, the paragraph under `## Findings`, becomes:

  ```markdown
  Each finding is a question for the maintainer, with the notes or the tests that hold its
  evidence. The Python double's findings are numbered as
  [`double/SPEC-NOTES.md`](../double/SPEC-NOTES.md) numbers them. The maintainer has
  answered all fifteen: finding 1 on 2026-11-20, after
  `.scratch/python-double/PD07-inspection-contract.md`, and the other fourteen on
  2026-11-24. Four of those rulings are in the specification and in this double:
  findings 15 and 8, and the parts of findings 6 and 7 that the expiry rules and a tick
  do not decide. Finding 1's answer changes no behaviour, and what it leaves for the
  module, that an ended lease may be forgotten, is a ruling of
  `tickets/T43-caller-contract.md`. Finding 12 was not ruled as asked: the maintainer
  asked a question back, which `tickets/T40-pocket-order-model.md` explores. Every other
  ruling is recorded in a ticket under `tickets/` and is not in the module; until its
  ticket lands, the specification and this double stand as the notes describe them. No
  note answers one of the specification's open questions: the maintainer closed four of
  them directly and ruled on the other two in a ticket. This double's own findings, under
  "What this double raises that no `N`-note holds", stay open but for item 9, ruled on
  2026-11-25.
  ```

SN:45-55, everything under `### The maintainer's rulings, followed` up to the next
heading, becomes:

  ```markdown
  The double ports each row a ruling covers as the ruling says, with no new stop. The
  first four were made on the Python double's ports before this double was begun, and
  shared rule 1 of GD01 to GD07 carried them. Each keeps the specification as it
  stands and treats the Rust's assertion as its inspection shape. The rest came later, and
  bind this double from the commit that holds them: a ruling in the specification through
  the module, a ruling recorded in a ticket through the ticket that lands it.

  The table dates every ruling, from `double/SPEC-NOTES.md`, from the tickets under
  `tickets/` and, for item 9, from this file. "In the module" means
  `docs/specs/pachinko.allium` states it; "Not in the module" means a ticket records it
  and has not landed. The last column says where this double stands on each, and which
  `GD` ticket followed it or will follow it. `.scratch/gleam-double/README.md` keeps a
  watch list of the tickets with no `GD` ticket yet.

  | Date | Ruling | Rows | Notes | This double |
  | --- | --- | --- | --- | --- |
  | 2026-11-18 | The Rust's empty lease registry after a release is its inspection shape. The double keeps the ended lease and ports the specification's facts. | S053 | N24; G37 | Followed since GD04. The ruling of 2026-11-20 permits keeping the ended lease. |
  | 2026-11-18 | The port that compares S091's kept positions by key is accepted for now, with further investigation asked for. | S091 | N31; G49 | Followed since GD05. The ruling of 2026-11-20 made it good. |
  | 2026-11-19 | The three ports stand as the Rust's inspection shape, and PD07's scope gains them. | S066's release half, S093, S075's stored pocket order | N38; G67 | Followed since GD06. The ruling of 2026-11-20 made them good. |
  | 2026-11-19 | A publish answers nothing, as the specification states. A ported row asserts that answer and does not port the Rust's outcome; whether the specification should name one stays open. | Every publish row the Rust checks for an outcome | N32; G15, G54 | Followed since GD02, and in GD05 for the deferrals. It stands until T43's open point 1 is ruled. |
  | 2026-11-20 | Finding 1, answered after `.scratch/python-double/PD07-inspection-contract.md`: the three inspection shapes are the implementation's, not the specification's. An implementation may keep an ended lease or forget it. A pocket's records are a set, read by key. The pocket order is only derived from positions. The ports stand. | S053, S066's release half, S075, S091, S093 | N24, N31, N38; G37, G49, G67 | No change: the ports GD04 to GD06 made stand. This double keeps every ended lease, which the ruling permits. |
  | 2026-11-23 | Open question 5, closed: `lease_ttl` is one fixed value, never derived from observed lease durations. | none | none | In the module, and followed in GD15. The double already kept one fixed `lease_ttl`. |
  | 2026-11-23 | Open question 7, closed: only a publish revives a parked pocket. No operator action and no cooldown revives one, and time alone leaves it parked. | S026 | N36; G65 | In the module, and followed in GD15. The double already behaved so. |
  | 2026-11-23, details 2026-11-24 | Open question 6, ruled: a per-deployment switch, `new_pocket_first`, off by default, puts a newly created pocket ahead of every other. `tickets/T39-decide-q2-q6.md` lands it. | none yet | none | Not in the module. GD22 follows T39. |
  | 2026-11-24 | Open question 3, closed: when space must be reclaimed, superseded records go first, oldest `shed_at` first, and dead letters only when none is left, oldest `nacked_at` first. No record is removed or bounded, and no publish is refused. | none | none | In the module, and followed in GD15. This double reclaims no space, so it removes nothing early. |
  | 2026-11-24 | Open question 4, closed: worker pools and priority classes run as separate deployments. | none | none | In the module, and followed in GD15. One owner is one deployment. |
  | 2026-11-24 | Open question 2, ruled: an operator lists both shed queues, read-only, with no replay and no consuming. `tickets/T39-decide-q2-q6.md` lands it. | none yet | G19, G50, G64 | Not in the module. GD22 follows T39. |
  | 2026-11-24 | Finding 15, applied: `ArrivalPositionUnoccupied` gains `a != b`, so a record paired with itself is `DeferredArrivedAfterHeld`'s alone. | none | N07; G11 | In the module, and followed in GD13. |
  | 2026-11-24 | Finding 8, applied: a comment on `SupersededRecord` says `shed_at` does not order a key's versions, and `rank` does. | S045, S082, S091 | N30; G50 | In the module, and followed in GD15. |
  | 2026-11-24 | Finding 6, applied in part: the `requires` that restate a selection or `UnleasedHasNoActiveLease` stay, each labelled as a restatement that cannot fail in a valid state. The expiry rules' guards wait on `tickets/T42-clock-model.md`. | none | N14, N26, N37; G23, G39, G61 | In the module for pull and release, and followed in GD15. G61's guards wait on T42. |
  | 2026-11-24 | Finding 7, applied in part: the `HeldRecordsOldestFirst` guarantee. The lease view lists held records smallest position first, and one lease end creates its entries smallest held position first; S090 and S091 lose `impl-choice` for those orders. The order of work within one tick is investigated by `tickets/T41-tick-order-investigation.md`. | S090, S091 | N23, N25, N29, N34; G31, G38, G49, G57 | In the module but for a tick, and followed in GD14. G57's order waits on T41. |
  | 2026-11-24 | Finding 12, not ruled as asked: the maintainer asks whether the pocket order belongs on the Pocket or on the Queue. If position stays on the Pocket, the leaning is to clear it on idling. `tickets/T40-pocket-order-model.md` explores it. | S055 | N27; G40 | Not in the module. No `GD` ticket yet: the watch list. |
  | 2026-11-24 | Findings 9 and 10, and finding 13's time question: the specification is to model the clock. `now` never decreases, a refusal does not advance it, `now` may repeat, and a tick drains everything due at its `now`. Anchored monotonic time is the starting position for the source. `tickets/T42-clock-model.md` explores the model. | S007, S085 | N01, N28, N33, N35; G01, G05, G56, G58, G59, G60 | Not in the module. No `GD` ticket yet: the watch list. A tick already drains here; the owner holds no latest time. |
  | 2026-11-24 | Findings 2, 3 and 5: a pull, a renew, an ack and a nack answer the lease's `expires_at`. A lease has an id, a UUIDv7, unique for the deployment's life, never reused, and exposed in the `Batch` and the lease view; under the call of 2026-11-25 below, the service mints each id as a UUIDv7, and an id a caller presents must be a valid UUID of any version. An ended lease may be forgotten. The specification names its refusals and fixes the order they are checked in; which order is T43's open point 5. `tickets/T43-caller-contract.md` works out the rest of the caller contract. | S053, S070 and the rows that read an answer | N05, N11, N13, N15, N20, N21, N23, N24, N32; G03, G10, G13, G15, G22, G27, G28, G31, G34, G35, G37, G54, G56 | Not in the module. No `GD` ticket yet: the watch list. Only a pull answers here, the lease view carries no lease id, and the double takes the lease id it is handed without checking that it is new. It checks an ack or a nack's lease, then its record, then its mark, and S070 pins the lease before the record. `PullRefused` and `ReleaseRefused` stay this double's, since the `requires` they stand behind are restatements that cannot fail in a valid state. |
  | 2026-11-24 | Finding 4, and finding 5's second join: joining is dropped for publishers and consumers, and a caller-supplied consumer id stays, accepted on first use. `tickets/T45-drop-joining.md` lands it. | S009, S010, S042, S049 | N10, N12, N18, N22; G03, G12, G26, G36 | Not in the module. GD19 follows T45. |
  | 2026-11-24 | Finding 11: no claim without records. A pull with a limit below 1 by a consumer with no lease claims no pocket. `tickets/T46-no-claim-without-records.md` lands it. | S031, S032 | N19; G25 | Not in the module. GD20 follows T46. |
  | 2026-11-24 | Finding 14, and finding 13's first position: starting a deployment becomes a rule whose `requires` are the config bounds. `tickets/T47-start-rule-and-config-bounds.md` lands it, and settles the first position after T40. | S003, S004, S005, S011, S012, S014, S015, S016, S022 | N04, N09, N16; G02, G04, G16, G29, G33, G48 | Not in the module. GD21 follows T47. |
  | 2026-11-24 | Finding 13's rank: a rank is to be bounded, after `tickets/T44-rank-width-research.md` researches the width against primary sources. No bound is stated until the maintainer rules on it. | S019 | N03, N17; G08, G30 | Not in the module. No `GD` ticket yet: the watch list. |
  | 2026-11-25 | Item 9 of "What this double raises that no `N`-note holds", the ids' format, ruled as the item records. `tickets/T48-key-format.md` lands the keys, `tickets/T49-consumer-id-uuid.md` the consumer id and a kept publisher id, and the 2026-11-25 amendment to `tickets/T43-caller-contract.md` the lease id's text form: the service mints each lease id as a UUIDv7, and a lease id a caller presents must be a valid UUID of any version, and one the service never minted is not found. | S020, and the rows T48 and T49 add | G68 | Not in the module. T48's and T49's own step 7 changes this double; the watch list. |
  ```

### The agreement table

SN:94-98, the paragraph under `### Where the two readings agree`, becomes:

  ```markdown
  The Python double's findings stand as it wrote them, each with its ruling under it in
  [`double/SPEC-NOTES.md`](../double/SPEC-NOTES.md). The last column below gives the
  ruling's date and where it stands, and "The maintainer's rulings, followed" gives the
  ruling. The notes that agree repeat their `N`-note's question, and a note whose question
  a ruling bears on says so under it. That they agree shows that the specification's text
  did not contradict the Python double's reading, since shared rule 1 of the GD tickets
  told this double to take that reading unless it did; it does not show that the reading
  is the only one.
  ```

The table (SN:100-116) gains a fourth column, headed `Ruled`, after GD13 to GD15 have
edited its rows. Its cells, finding by finding, are exactly:

| Finding | `Ruled` |
| --- | --- |
| 1 | 2026-11-20, answered |
| 2 | 2026-11-24, not in the module (T43) |
| 3 | 2026-11-24, not in the module (T43) |
| 4 | 2026-11-24, not in the module (T45) |
| 5 | 2026-11-24, not in the module (T43; the second join T45) |
| 6 | 2026-11-24, in the module but for the expiry rules (T42) |
| 7 | 2026-11-24, in the module but for a tick (T41) |
| 8 | 2026-11-24, in the module |
| 9 | 2026-11-24, not in the module (T42) |
| 10 | 2026-11-24, not in the module (T42) |
| 11 | 2026-11-24, not in the module (T46) |
| 12 | 2026-11-24, not ruled as asked (T40) |
| 13 | 2026-11-24, not in the module (T42, T44, T47) |
| 14 | 2026-11-24, not in the module (T47) |
| 15 | 2026-11-24, in the module |

No other cell of the table changes here.

### PD07, done

Each text below replaces the whole bullet or sentence named.

- Item 4 (SN:178-183): the two sentences from "If PD07 makes an inspection order" to "a
  reader names (G64)?" become the text below. The item's first and last sentences stay as
  GD14 left them.

  ```markdown
  PD07's ruling of 2026-11-20 makes the order of a pocket's records and the pocket order
  no part of the contract, and leaves the shed queues', the publishers' and the
  consumers' orders unruled: which order, if any, is each of those (G06, G19)? The ruling
  on open question 2 (2026-11-24, not in the module, `tickets/T39-decide-q2-q6.md`) gives
  an operator a read-only listing of both shed queues, which says who reads an entry and
  what it carries: should each entry also have an identity of its own (G64)?
  ```

- G37's `**Question:**` bullet (SN:1088-1090):

  ```markdown
  - **Question:** none on the behaviour. PD07's ruling of 2026-11-20 answers N24's: an
    ended lease is an implementation detail, which an implementation may keep, as this
    double does, or forget. That the specification should say an ended lease may be
    forgotten, and that a lease's id is never reused, were ruled on 2026-11-24 under
    findings 1 and 3, and are not in the module (`tickets/T43-caller-contract.md`, rulings
    2 and 3).
  ```

- G49's bullet that starts "It follows a ruling for the positions." (SN:1219-1221):

  ```markdown
    - It follows a ruling for the positions. On 2026-11-18 the maintainer accepted N31's
      port, which compares S091's kept positions by key, "for now", and asked for further
      investigation. PD07's ruling of 2026-11-20 settled it: a pocket's records are a set,
      read by key, and the by-key port stands for good.
  ```

- G67's `**Question:**` bullet (SN:1699-1700):

  ```markdown
  - **Question:** none on the behaviour. PD07's ruling of 2026-11-20 settled N38's: the
    three ports stand. Should S075's comment in the Rust say which pocket parks?
  ```

- G19's `` **`N`-note:** `` and `**Question:**` bullets (SN:1921-1926):

  ```markdown
  - **`N`-note:** no `N`-note. The rulings on N31 and N38 treat the Rust's record order and
    its stored pocket order as its inspection shape, and their rows are ported in GD05 and
    GD06. PD07's ruling of 2026-11-20 makes neither the order of a pocket's records nor
    the pocket order part of the contract, and leaves the shed queues', the publishers'
    and the consumers' orders unruled.
  - **Question:** are the shed queues, the publishers and the consumers meant to have no
    order beyond what the specification states? The ruling on open question 2
    (2026-11-24, not in the module, `tickets/T39-decide-q2-q6.md`) gives an operator a
    listing of both shed queues and leaves its order to that ticket, which may not present
    `shed_at` order as version order.
  ```

- G64's `**Question:**` bullet (SN:2576-2577):

  ```markdown
  - **Question:** none on the behaviour. PD07 made no entry something a reader names. The
    ruling on open question 2 (2026-11-24, not in the module,
    `tickets/T39-decide-q2-q6.md`) gives an operator a read-only listing of both shed
    queues, which says who reads an entry and what it carries, not whether each entry
    needs an identity of its own: should an entry have one, as a lease is to have (G10)?
  ```

- `.scratch/gleam-double/README.md`, "The interface tickets": "which is on
  `build-python-double` at commit `ba06b5e6aeb0b33f5590a043296c879bc5262653` and not on
  this branch:" becomes:

  ```markdown
  which `build-python-double` holds at commit `ba06b5e6aeb0b33f5590a043296c879bc5262653`
  and which reached this branch with the merge `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`:
  ```

- `.scratch/gleam-double/README.md`, the Open points bullet "**PD07 is not a blocker.**"
  becomes:

  ```markdown
  - **PD07 is done.** The maintainer ruled on 2026-11-20 that the three inspection shapes
    are the implementation's: an implementation may keep an ended lease or forget it, a
    pocket's records are a set read by key, and the pocket order is only derived. The
    ports of S053, S066, S075, S091 and S093 stand as GD04 to GD06 made them.
    `gleam-double/SPEC-NOTES.md` dates the ruling under "The maintainer's rulings,
    followed".
  ```

### Ended-lease retention

In R:313-315, the sentence "An ended lease remains in the snapshot, under the maintainer's
ruling on the Python double's N24." becomes:

  ```markdown
  An ended lease remains in the snapshot. The maintainer ruled on 2026-11-20 that an ended
  lease is an implementation detail, which an implementation may keep or forget, so
  keeping it is this double's choice (G37).
  ```

The sentence after it, on the lists' order, is GD14's and stays as GD14 left it. SN:51's
row goes with the old table.

### Notes against the base tickets

- **G57**, the bullet that starts "No expiry rule allots a position" (SN:1406-1409):

  ```markdown
    - No expiry rule allots a position, and one active lease per pocket keeps two lapses
      apart. So in a tick whose lapses all succeed the order changes no pocket and no
      record. It shows in the order of the report and of `fired`, and in the order in
      which two lapses' `Freed` rows add entries to the shed queues, as G38 says of one
      end's entries. A tick stops at the first lapse that fails and keeps the lapses
      before it (G59), so where one fails the order decides which lapses ran: a pocket
      whose lapse was due after the failure ends the tick still leased. That is a reading
      of `core.tick` and `core.run_due`, not a claim a test makes.
  ```

- **Item 5** (SN:184-185): the question "If the specification declares a lease's
  identity, should it also say that two leases never share one (G27)?" becomes:

  ```markdown
  The maintainer ruled on 2026-11-24 that a lease's id is never reused
  (`tickets/T43-caller-contract.md`, ruling 2, not in the module); this double takes the
  id it is handed without checking it (G27).
  ```

- **G27, G58 and G59**, each directly after its `**Question:**` bullet:
  - G27 gains:

    ```markdown
    - **Ruled (2026-11-24), not in the module:** under finding 3, a lease has an id in the
      specification, unique for the deployment's life, never reused, and exposed in the
      `Batch` and the lease view (`tickets/T43-caller-contract.md`, ruling 2). The service
      mints each id as a UUIDv7; under the maintainer's call of 2026-11-25 on its text
      form (item 9), an id a caller presents must be a valid UUID of any version, and one
      the service never minted is not found. That answers both questions above for
      the specification. This double does not meet the second yet: it takes the id it is
      handed without checking that it is new, and `owner_test`'s `PartialTick` test gives
      two active leases one id on purpose. What it does about a repeated id waits on T43's
      follow-up.
    ```

  - G58 gains:

    ```markdown
    - **Ruled (2026-11-24), not in the module:** under finding 9, a tick drains: one `now`,
      every due lapse, then every due decay, until nothing is due at that `now`, so an entry
      a lapse creates with a zero TTL decays in the same tick, as here. The other reading
      above is ruled out (`tickets/T42-clock-model.md`, ruling 3).
    ```

  - G59 gains:

    ```markdown
    - **Ruled (2026-11-24), not in the module:** under findings 9 and 10, `now` never
      decreases and a refusal does not advance it; anchored monotonic time is the starting
      position for the source, with "hold at the latest" as a backstop
      (`tickets/T42-clock-model.md`, rulings 1 and 4). This double holds no latest time:
      the owner passes `core.tick` the clock's reading as given, and two tests set the clock
      back on purpose. Whether a tick is atomic as a whole, whether a tick with nothing due
      advances the latest time, and the final source stay open (open points 2, 3 and 7).
    ```

  The other notes under a finding a base ticket has ruled get no line here: the
  agreement table's new column and the record's `Notes` column name each one with its
  ruling.
- **G15 and G54** keep "N32's, which the ruling leaves open": T43:77-79 keeps that ruling
  until its open point 1 is ruled. They do not change.
- **Open questions 2 and 6.** If "Open questions left untouched", as GD15 left it, does
  not say that T39 records the rulings on both, this sentence follows its list of the two
  questions:

  ```text
  The maintainer has ruled on both, and `tickets/T39-decide-q2-q6.md` records the rulings
  (2026-11-24; question 6 on 2026-11-23, with details on 2026-11-24). Each adds
  behaviour, so its line stays in the specification until that ticket lands it, and this
  double changes with it then (GD22).
  ```

### The watch list

`.scratch/gleam-double/README.md` gains a section, `## Watch list`, directly before
`## Open points`:

  ```markdown
  ## Watch list

  The base tickets under `tickets/` that bind this double and have no `GD` ticket yet.
  T39, T45, T46 and T47 have theirs: GD22, GD19, GD20 and GD21. Each ticket below changes
  no behaviour itself or carries its own step for this double; when one lands, or writes
  a follow-up that changes behaviour, a `GD` ticket follows it, or the ticket's own step
  runs.

  | Base ticket | What it rules or investigates | The Gleam notes on the same ground | This double today | What follows |
  | --- | --- | --- | --- | --- |
  | T40 | Finding 12, not ruled as asked: whether the pocket order lives on the Pocket or on the Queue. Changes no behaviour itself | G04, G18, G40, G45 | `ReleaseIdlesEmptyPocket` and `LeaseExpiryIdlesEmptyPocket` keep an idle pocket's position | A `GD` ticket after T40's follow-up. Whether T39 and T47 also wait on that follow-up is a question T40's step 6 puts to the maintainer, not yet answered |
  | T41 | The order of work within one tick. An investigation | G56, G57, G58, G59, G60, G61 | `core.tick` lapses by `expires_at`, ties in creation order, then decays in queue order; `impl-choice` tests pin it. G57's claim that the order changes no pocket holds only when every lapse succeeds | None unless its finding changes a note |
  | T42 | The clock model: rulings 1 to 3 made, the rest open. Changes no behaviour itself | G01, G05, G56, G58, G59, G60, G61 | A tick drains; the owner holds no latest time, and two tests set the clock back | A `GD` ticket after T42's follow-up |
  | T43 | The caller contract: rulings 1 to 4 made, open points 1 to 10. Changes no behaviour itself | G03, G10, G13, G15, G22, G27, G28, G31, G34, G35, G37, G54 | Only a pull answers; `Batch` carries no expiry and `LeaseView` no lease id; the double takes a repeated lease id. An ack or a nack is checked for its lease, then its record, then its mark, and S070 pins the lease before the record; the order of the refusals left once joining is dropped is T43's open point 5. `PullRefused` and `ReleaseRefused` stay the double's controls, behind restatements that cannot fail in a valid state | A `GD` ticket after T43's follow-up; GD20 and GD21 also wait on T43 |
  | T44 | A rank's width. Research | G08, G30 | A rank is an unbounded `Int` | A `GD` ticket after the ruling T44 asks for |
  | T48 | The keys' format, ruled on 2026-11-25 | G68, item 9 | `PocketKey` and `RecordKey` check nothing | T48's own step 7. Its cites "note G68 (from line 2591)" and item 9 "(lines 203 to 208)" were true at `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`; read them by heading, `### G68:` and item 9 of "What this double raises that no `N`-note holds". Its "rulings table" is the one under "The maintainer's rulings, followed". Its step 8 lands a new catalog row with the first suite that tags it if a tag ahead of its row fails; in this double one does: the coverage check rejects a scenario tag the catalog does not hold whether its test passed or failed (`gleam-double/test/support/coverage.gleam:95-121`, `gleam-double/test/coverage_test.gleam:175-186`) |
  | T49 | The consumer id as a UUID, ruled on 2026-11-25 | G68, item 9 | `ConsumerId` and `PublisherId` check nothing, and consumers join | T49's own step 7, after GD19 on any branch that holds this double: T49 depends on T45, whose counterpart here is GD19. Its cites, and the answer on a tag ahead of its row, are T48's |
  ```

## Non-goals

- No change under `gleam-double/src/`, `gleam-double/test/`, `docs/`, `tickets/`,
  `crates/` or `double/`, and none to the `Justfile`.
- No base ticket is amended (the maintainer's ruling of 2026-11-30). T48's and T49's
  stale line cites are recorded on the watch list, not corrected in the tickets.
- No figure: the rulings lineage, the finding-to-note matrix and the note index are
  GD18's.
- No ruling is applied to the double's behaviour. A note that a ruling answers says so;
  the double still does what the module says.
- No edit to the agreement table's rows beyond the new column, to G11, G23, G31's
  finding-7 part, G38, G39, G49's order label, G50, G57's question, G61, G65 or "Open
  questions left untouched" beyond the conditional sentence above: those are GD13's to
  GD15's.
- No edit to a done GD ticket, to GD08:730-731 or to SN:1684.

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Rule 3's coverage check stays strict at 93, 32 and 35. Two deltas:

- **Rule 1's "four rulings".** Since the merge `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`,
  the rulings that bind are the specification as it stands at this ticket's base, plus
  the dated rulings in `double/SPEC-NOTES.md:40-95`. This ticket writes the Gleam notes'
  own record; from its commit on, that record is what binds. Rule 1 is not rewritten.
- **Rule 1's independence.** `double/SPEC-NOTES.md` is input. `double/pachinko_double/`
  and `double/tests/` are never read, and `double/README.md` is not read here at all.
  Evidence from a base commit comes from `git log -1 --format=%B <sha>` or
  `git show --stat --format= <sha>`, never a patch that prints Python.

The series runs one writer at a time in one worktree (`.scratch/gleam-double/README.md`,
"Dependencies"). No gate runs beside a live writer. The `Justfile` is the only interface
to the checks.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/gleam-double/GD07-close-out.md` writes under "Adversarial review" and these:

- **Reviewer: Codex Sol**, `gpt-6.2-sol`. §14 still prints `gpt-6-astra`
  (`tickets/CONVENTIONS.md:873`, `:883`), and GD07's deltas name Astra; both are replaced
  by Sol. The fallback to a fresh-context Claude subagent stands, as GD07 words it.
- **Command**, run from the worktree:

  ```sh
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD16-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD16-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file, so the findings are its last message: the runner
  copies `last-<lens>.md` to `findings-<lens>.md` with `Source: last-message` as its first
  line. The runner polls on the process id or on `GD16-<n>/last-<lens>.md`, never the bare
  file name. A run that ends on a usage limit is an incomplete lens, never a clean one;
  the builder stops and asks the user.
- **Two checkpoints.** Checkpoint 1 at step 2, after step 1's findings and before any
  edit: the brief gives this ticket's path and `ai_tmp/gd/GD16/plan.md`. Checkpoint 2 at
  step 7, before the commit: the brief gives the uncommitted diff.
- The lenses are conformance and breakage. There is no `design` lens. The conformance
  brief names this ticket's "Decisions fixed", `double/SPEC-NOTES.md:40-95` and `:325-332`,
  PD07:536-550, T39:25-80, T42:31-94 and T43:37-79 as the sources each date and ruling
  must match. The breakage brief asks what the edits break: an in-page link, the guide's
  drift check, `interface_test`'s read of the guide, a cite in T48 or T49, a `just
  check-docs` hook.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | The opening sentence, the Findings paragraph, the rulings record, the agreement table's framing and column, item 4's two sentences, item 5's first question, the PD07 texts in G19, G37, G49, G64 and G67, G57's bullet, and the lines added under G27, G58 and G59 |
| `gleam-double/README.md` | shared, own lines | R:6's sentence and the ended-lease sentence in "Time, identity and inspection" |
| `.scratch/gleam-double/README.md` | shared, own lines | Line 16's sentence, the PD09 sentence, the PD07 open point, the watch list, GD16's Status cell |
| `.scratch/gleam-double/GD16-rulings-record.md` | ticket | `status:` and the hand-back notes |

Where each date comes from:

| Date | Source |
| --- | --- |
| 2026-11-18, 2026-11-19, 2026-11-20 | `double/SPEC-NOTES.md:80-84`; PD07:538 for 2026-11-20 |
| 2026-11-23 (questions 5 and 7), 2026-11-24 (questions 3 and 4) | `double/SPEC-NOTES.md:329-332` |
| 2026-11-23, details 2026-11-24 (question 6); 2026-11-24 (question 2) | T39:36, T39:67 |
| 2026-11-24 (findings 2 to 15) | `double/SPEC-NOTES.md:85-95`; T42:32; T43:37; the message of `836c6317b083110989d44956887db3339c6e016e` |
| 2026-11-25 (item 9) | SN:209; T43:217-229; the message of `2dcfd80cfe05737d7bcf9c14444fbc28054f4d84` |

The phrases step 1 finds each place by, at the base:

```sh
sn=gleam-double/SPEC-NOTES.md
rg -n -F "maintainer's four rulings" "$sn" gleam-double/README.md .scratch/gleam-double/README.md
rg -n -F 'four rulings the maintainer made' gleam-double/README.md
rg -n -F 'PD07' "$sn" .scratch/gleam-double/README.md
rg -n -F 'and not on this branch' .scratch/gleam-double/README.md
rg -n -F "under the maintainer's ruling on the Python double's N24" gleam-double/README.md
rg -n '^## Findings|^### The maintainer.s rulings, followed|^### Where the two readings agree|^### Open questions left untouched' "$sn"
rg -n '^### G(01|02|03|04|05|08|10|12|13|15|16|19|22|25|26|27|28|29|30|31|33|34|35|36|37|40|48|49|54|56|57|58|59|60|64|67):' "$sn"
rg -n -F 'So the order changes no pocket and no record' "$sn"
rg -n -F "should it also say that two leases never share one (G27)" "$sn"
```

## Steps

Evidence goes under `ai_tmp/gd/GD16/`. Each quoted output is headed by the full commit id
and, before the commit, "with uncommitted changes".

1. **Base, baseline and plan.** The series runs on `build-gleam-double` in this worktree
   (shared rule 6). Confirm GD13, GD14 and GD15 are `status: done` and record the base's
   full commit id. If `.pixi/`, `.tools/` or `gleam-double/build/packages/` is missing,
   run `just initialize` and `just gleam-double-deps` (network, authorised by this step).
   Run `just check` and `just gleam-double` on the untouched worktree; quote each one's
   last line and the line `N tests run, N passed`, and record N as `count`. Run the
   phrase commands of "Files touched" and save what they print. Then read what GD13 to
   GD15 left, with `git diff <GD12's work commit> <base> -- gleam-double/SPEC-NOTES.md
   gleam-double/README.md` (Gleam paths only), and write `ai_tmp/gd/GD16/plan.md`
   answering:
   - Do agreement rows 6, 7, 8 and 15 state their rulings, and does "Open questions left
     untouched" list only questions 2 and 6? If not, stop: GD16 does not do GD13's to
     GD15's work.
   - Does each "followed in GD13/14/15" cell of the record match what that ticket's
     hand-back says it did? A cell that does not is corrected and listed under
     Departures.
   - Is each place of "Decisions fixed" still there, by its phrase? A place GD13 to GD15
     rewrote is listed with the text it now holds.
   - Does "Open questions left untouched" already say that T39 records the rulings on 2
     and 6, so that the conditional sentence is not needed?
   - Which anchors (`](#...)`) in the three files point at a heading this ticket touches?
     None should, since no heading changes.
2. **Checkpoint 1** (conformance and breakage, on the plan). Questions:
   - Is every date in the record taken from the source "Files touched" names for it, and
     is every ruling's text faithful to its source?
   - Does any row claim the module states what it does not, or that this double does what
     it does not?
   - Does a "not in the module" row match a ruling still absent from
     `docs/specs/pachinko.allium` at the base?
   - Does any text here overwrite a GD13 to GD15 edit?
3. **Red: the probes fail on the base.** Run Verification's part B on the untouched tree,
   with `base` set. Quote the first assertion that fails: it is the phrase loop's
   `test "$after" -eq 0` on "four rulings".
4. **The notes.** Make every edit to `gleam-double/SPEC-NOTES.md` that "Decisions fixed"
   names, in the file's order. Each `markdown` block is written as given, wrapped where
   it wraps; a bullet nested under a note's "The double does" keeps that list's
   indentation.
5. **The guide and the index.** Make the two edits to `gleam-double/README.md`, then the
   four to `.scratch/gleam-double/README.md`. Run `just gleam-double`, which checks the
   guide's blocks and reads its "What is pub only for the tests" table, and confirm the
   count is `count`. Run `just check-docs`.
6. **The probes pass.** Run Verification's parts A and B on the uncommitted tree, and
   quote them; part C waits for the work commit.
7. **Checkpoint 2** (conformance and breakage, before the commit). Questions:
   - Does any edit change a fenced block of the guide, a heading, or an anchor?
   - Is any of the 23 rows misdated, misattributed, or wrong about the double?
   - Does any added line sit under the wrong note, or say a ruling is in the module?
   - Is any PD07 text still living that calls it open, or any "four rulings" count left
     outside history?
   - Could a probe in Verification print nothing, or pass, while its claim is false?
8. **Commit and hand back.** Commit the work on `branch:`. Run Verification's parts A, B
   and C at that commit and quote them, headed by the full commit id. Record in the hand-back the line
   numbers of `### G68:` and of item 9 at that commit, for whoever runs T48 or T49 next.
   Set `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
   notes, and commit them as the record: the work and the record are the series' two
   commits per ticket (shared rule 6). **Stop** before pushing, opening a pull request or
   merging: each needs the user's go-ahead (`tickets/CONVENTIONS.md` §11).

## Acceptance criteria

- The record under "The maintainer's rulings, followed" holds 23 dated rows, five cells
  each: two dated 2026-11-18, two 2026-11-19, one 2026-11-20, three 2026-11-23, fourteen
  2026-11-24 and one 2026-11-25; ten of them start their last cell "Not in the module".
- Every `markdown` block of "Decisions fixed" is in the notes, the guide or the index,
  word for word up to line wrapping.
- "four rulings" appears in none of R, SN and the series index, and in GD01 to GD07 on the
  same eleven lines as at the base.
- No living text in SN or the series index calls PD07 todo or open, or awaits its answer;
  SN:1684 stays.
- The agreement table's last column holds the fifteen cells given, in order.
- G27, G58 and G59 each hold one added line under their questions.
- The ended-lease sentence of R no longer attributes retention to N24.
- The watch list sits before "Open points" in the series index, with rows T40 to T44,
  T48 and T49.
- No file under `gleam-double/src/` or `gleam-double/test/` changes, no fenced block of
  the guide changes, and the test count is the base's.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Three parts, run in one `sh` session from the repository root, in order; each starts with
`set -eu`, which stops it at the first command that fails. Part A is the gate and its
count, part B the content probes, and part C what holds only at the work commit. Step 3
runs part B alone, step 6 parts A and B, step 8 all three. `base` and `count` are set
before part A runs: the commit and the test count step 1 records. `sh` reads only the
status of a pipeline's last command, so `rg`, `git`, `awk` and `cat` each fill a variable
of their own, and only `printf` feeds a pipe. The runner prints `N tests run, N passed`
(`gleam-double/test/pachinko_double_test.gleam:74`). Each probe that passes by finding
nothing is first shown, on the base's text or on a hand-made text, to find what it must.

Part A, the gate:

```sh
set -eu
git cat-file -e "$base^{commit}"
git rev-parse HEAD
test -n "$count"
out=$(just gleam-double 2>&1)
ran=$(printf '%s\n' "$out" | rg -o '[0-9]+ tests run, [0-9]+ passed')
test "$ran" = "$count tests run, $count passed"
```

Part B, the content probes:

```sh
set -eu
git cat-file -e "$base^{commit}"
sn=gleam-double/SPEC-NOTES.md
guide=gleam-double/README.md
index=.scratch/gleam-double/README.md
ticket=.scratch/gleam-double/GD16-rulings-record.md

# `flat` reads a text with every run of whitespace made one space, so a phrase is
# found however it wraps. `occurs` counts the times a phrase occurs in a text.
flat() { printf '%s\n' "$1" | tr -s '[:space:]' ' '; }
occurs() {
  printf '%s\n' "$1" | awk -v p="$2" '{ s = $0; while ((i = index(s, p)) > 0) { n++; s = substr(s, i + length(p)) } } END { print n + 0 }'
}
probe=$(occurs "$(flat 'a four
rulings b four rulings')" 'four rulings')
test "$probe" -eq 2

text_sn=$(cat "$sn")
text_guide=$(cat "$guide")
text_index=$(cat "$index")
old_sn=$(git show "$base:$sn")
old_guide=$(git show "$base:$guide")
old_index=$(git show "$base:$index")
now=$(flat "$text_sn $text_guide $text_index")
was=$(flat "$old_sn $old_guide $old_index")

# Gone from the living texts, each found in the base's texts first.
for phrase in "four rulings" "which takes them up, is still todo" "PD07 takes it up" \
  "stay open in PD07" "is part of the contract, is still todo" "If PD07 makes" \
  "if PD07 or open question 2" "If PD07 or open question 2" "PD07 is not a blocker" \
  "and not on this branch" "under the maintainer's ruling on the Python double's N24" \
  "So the order changes no pocket and no record"; do
  before=$(occurs "$was" "$phrase")
  test "$before" -ge 1
  after=$(occurs "$now" "$phrase")
  test "$after" -eq 0
done
# History keeps its eleven lines.
history=$(rg -c -i 'four rulings' .scratch/gleam-double/GD01-toolchain-owner-and-joins.md \
  .scratch/gleam-double/GD02-model-checker-coverage-publish.md \
  .scratch/gleam-double/GD03-pull-and-the-lease.md .scratch/gleam-double/GD04-ack-nack-release.md \
  .scratch/gleam-double/GD05-deferral.md .scratch/gleam-double/GD06-clock-tick-lapse-parking-decay.md \
  .scratch/gleam-double/GD07-close-out.md)
sum=$(printf '%s\n' "$history" | awk -F: '{ n += $2 } END { print n }')
test "$sum" -eq 11
kept=$(occurs "$now" "added them to PD07's scope")
test "$kept" -eq 1

# Every `markdown` block of this ticket is in the three files, up to wrapping. The
# control's ticket has two blocks; its targets hold the first rewrapped and the
# second with one word changed, then both.
fixed='
function norm(s) { gsub(/[[:space:]]+/, " ", s); sub(/^ /, "", s); sub(/ $/, "", s); return s }
/^=== the targets$/ { targets = 1; next }
!targets && /^[[:space:]]*```markdown$/ { b++; inb = 1; next }
!targets && inb && /^[[:space:]]*```$/ { inb = 0; next }
!targets && inb { blk[b] = blk[b] " " $0; next }
targets { text = text " " $0 }
END { text = norm(text); for (i = 1; i <= b; i++) if (index(text, norm(blk[i]))) f++; print b + 0, f + 0 }'
probe=$(printf '%s\n' '  ```markdown' '  one two' '  three' '  ```' '```markdown' 'four five' '```' '=== the targets' 'x one' 'two three y' 'four six' | awk "$fixed")
test "$probe" = "2 1"
probe=$(printf '%s\n' '  ```markdown' '  one two' '  three' '  ```' '```markdown' 'four five' '```' '=== the targets' 'x one' 'two three four five' | awk "$fixed")
test "$probe" = "2 2"
text_ticket=$(cat "$ticket")
probe=$(printf '%s\n=== the targets\n%s\n%s\n%s\n' "$text_ticket" "$text_sn" "$text_guide" "$text_index" | awk "$fixed")
set -- $probe
test "$1" -eq 21
test "$1" -eq "$2"

# The record: rows, cells, dates and the rows not in the module. The control holds
# a row of each kind, a row with a cell too many, and a row under another heading.
record='
$0 ~ /^### / { s = ($0 == h) }
s && /^\| 2026-/ { n++; if (split($0, c, "|") != 7) bad++; if (c[6] ~ /^ Not in the module/) out++; d[substr($0, 3, 10)]++ }
END { print n + 0, bad + 0, out + 0, d["2026-11-18"] + 0, d["2026-11-19"] + 0, d["2026-11-20"] + 0, d["2026-11-23"] + 0, d["2026-11-24"] + 0, d["2026-11-25"] + 0 }'
h="### The maintainer's rulings, followed"
probe=$(printf '%s\n' "$h" '| 2026-11-18 | a | b | c | Followed. |' '| 2026-11-24 | a | b | c | Not in the module. |' '| 2026-11-25 | a | b | c | d | e |' '### Other' '| 2026-11-19 | a | b | c | d |' | awk -v h="$h" "$record")
test "$probe" = "3 1 1 1 0 0 0 1 1"
probe=$(awk -v h="$h" "$record" "$sn")
test "$probe" = "23 0 10 2 2 1 3 14 1"

# The agreement table's last column, row by row.
ruled='
$0 ~ /^### / { s = ($0 == "### Where the two readings agree") }
s && /^\| [0-9]+ \|/ { k = split($0, c, "|"); v = c[k - 1]; sub(/^ /, "", v); sub(/ $/, "", v); printf "%s;", v }'
probe=$(printf '%s\n' '### Where the two readings agree' '| 1 | q | G37 | 2026-11-20, answered |' '| Finding | q | n | r |' '### Next' '| 2 | q | n | x |' | awk "$ruled")
test "$probe" = "2026-11-20, answered;"
probe=$(awk "$ruled" "$sn")
test "$probe" = "2026-11-20, answered;2026-11-24, not in the module (T43);2026-11-24, not in the module (T43);2026-11-24, not in the module (T45);2026-11-24, not in the module (T43; the second join T45);2026-11-24, in the module but for the expiry rules (T42);2026-11-24, in the module but for a tick (T41);2026-11-24, in the module;2026-11-24, not in the module (T42);2026-11-24, not in the module (T42);2026-11-24, not in the module (T46);2026-11-24, not ruled as asked (T40);2026-11-24, not in the module (T42, T44, T47);2026-11-24, not in the module (T47);2026-11-24, in the module;"

# The lines under the notes: how many each note holds, by its id. The control holds
# a note with two, a note with one of each spelling, a nested line that does not
# count, and a line of another date.
lines='
/^### G[0-9]+: / { id = substr($2, 1, length($2) - 1) }
/^## / { id = "" }
id != "" && /^- \*\*(Ruled \(2026-11-24\), not in the module|Not ruled as asked \(2026-11-24\)):\*\*/ { n[id]++ }
END { for (i in n) print i ":" n[i] }'
probe=$(printf '%s\n' '### G01: a' '- **Ruled (2026-11-24), not in the module:** x' '- **Ruled (2026-11-24), not in the module:** y' '### G02: b' '- **Not ruled as asked (2026-11-24):** z' '  - **Ruled (2026-11-24), not in the module:** w' '- **Ruled (2026-11-25):** v' | awk "$lines")
sorted=$(printf '%s\n' "$probe" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "G01:2 G02:1 "
probe=$(awk "$lines" "$sn")
mine=$(printf '%s\n' "$probe" | awk -F: '$1 == "G27" || $1 == "G58" || $1 == "G59"')
sorted=$(printf '%s\n' "$mine" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "G27:1 G58:1 G59:1 "

# The watch list comes before Open points and holds its seven rows.
watch='/^## /{ s = ($0 == "## Watch list"); if ($0 == "## Open points") open = NR; if (s) at = NR } s && /^\| T[0-9][0-9] \|/ { printf "%s ", $2 } END { print (at < open) }'
probe=$(printf '%s\n' '## Watch list' '| T40 | a |' '| Base ticket | x |' '## Open points' | awk "$watch")
test "$probe" = "T40 1"
probe=$(awk "$watch" "$index")
test "$probe" = "T40 T41 T42 T43 T44 T48 T49 1"

# No fenced line of the guide moved.
fences='/^[[:space:]]*```/{ inb = !inb; print; next } inb { print }'
before=$(printf '%s\n' "$old_guide" | awk "$fences")
after=$(awk "$fences" "$guide")
test "$before" = "$after"

dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
```

Part C, at the work commit:

```sh
set -eu
sn=gleam-double/SPEC-NOTES.md
# Docs only: the work commit changes the three files. The control: the same command
# names a file that did change.
seen=$(git diff --name-only "$base" -- "$sn")
test "$seen" = "$sn"
names=$(git diff --name-only "$base")
sorted=$(printf '%s\n' "$names" | LC_ALL=C sort)
changed=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$changed" = ".scratch/gleam-double/README.md gleam-double/README.md gleam-double/SPEC-NOTES.md "
just check
status=$(git status --short)
test -z "$status"
```

Part C runs at the work commit, before the record commit sets `status: done` here. The
fence probe compares every line inside a fence
of the guide, so it would see a figure GD17 added only if GD17 ran in between; if it did,
`base` is the commit after GD17, as step 1 records. The builder runs each control first,
and corrects a pattern, saying so under Departures, if one does not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- **Rows beyond the brief's list.** The record holds rows for the rulings T40, T44, T45,
  T46 and T47 carry, as `double/SPEC-NOTES.md:89-95` does, so that GD19 to GD21 and the
  watch list each have a row to point at. The maintainer may want the record kept to the
  rulings this double has followed.
- **A later row.** T48's and T49's step 7 add a row for the half each lands. The record's
  last column then reads "In the module" for that half.
- **A line under every ruled note.** The Python notes give every `N`-note a "Ruling" line.
  This ticket adds one only where a ruling answers the note's own question (G27, G58,
  G59), and leaves the rest to the agreement table's column and the record's `Notes`
  column. A line per note is a later ticket if the maintainer wants it.
- **Item 4's first sentence and G19's question.** GD14 may reword both for finding 7.
  This ticket replaces only the PD07 sentences of item 4, and the whole of G19's question;
  step 1 says if GD14's text and this ticket's overlap.
