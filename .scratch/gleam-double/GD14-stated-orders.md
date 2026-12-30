---
id: GD14
title: "Gleam double: the two orders the specification states, the lease view's and one lease end's"
status: todo
depends_on: []
parallel_with: []
branch: build-gleam-double
estimated_size: M
---

# GD14: Gleam double: the two orders the specification states, the lease view's and one lease end's

## Context

The facts below are those of commit `bd48a536095c8b0feee61317d51b627a3bee37d7`, which
holds GD12 and the merge of `build-python-double` at `e92abc1`. The specification has not
changed since that merge. "M:n" is a line of `docs/specs/pachinko.allium`, "SN:n" of
`gleam-double/SPEC-NOTES.md` and "R:n" of `gleam-double/README.md`, each at that commit.

The merge brought the maintainer's ruling on finding 7 of the Python double (2026-11-24).
Two orders the Gleam double chose, and its tests label `impl-choice`, are now the
specification's:

- **The lease view's.** The `Consuming` surface's guarantee `HeldRecordsOldestFirst`
  (M:1191-1195): "The held records exposed for a lease are listed in order of position,
  smallest first. A lease's end takes them in the same order, so the SupersededRecords
  and the DeadLetters one end creates are created smallest held position first."
- **One lease end's.** The Lease end comment (M:825-829): "One lease end sends Freed for
  its held records smallest position first, so the SupersededRecords and the DeadLetters
  that end creates are created in that order (HeldRecordsOldestFirst)."

Two orders stay unruled and the double's: the order across several lapses in one tick
(G57), and the order in which the snapshot lists a collection, the shed queues among
them (G19). The module states a removal order for capacity (`NeverRefusedForCapacity`,
M:1116-1124), which the double, bounding nothing, never applies, and no listing order.

`impl-choice` is a label in a comment, not a runner tag: the runner's `Tag` has two
constructors, `Scenario` and `InvariantControl` (`gleam-double/test/support/runner.gleam:15-18`),
and the coverage check reads only those. `rg -n 'impl-choice' gleam-double/test gleam-double/src`
prints 83 lines, all under `test/`, one label per line (`rg -o` also counts 83). By the
note each cites and the order it pins, they fall into four groups:

| Group | Hits | What they label |
| --- | --- | --- |
| The lease view's order (ruled) | 5 | `HeldRecordsOldestFirst`'s first sentence; spec note G31 |
| One lease end's order (ruled) | 12 | The order of `Freed` and of the entries one end creates; spec note G38 |
| Unruled orders | 13 | G57's lapses in one tick, G19's and G06's listing orders, and two decay orders that cite G57 |
| Not an order | 53 | Absolute positions, refusal names and shapes, check order |

Five of the twelve end-order hits compare a whole shed queue, or a list the state appends
to, and so also rest on G19's listing order. The seventeen ruled hits are:

| # | Hit | Group | What it asserts |
| --- | --- | --- | --- |
| 1 | `pull_test.gleam:346` | lease view | S036's view lists `r0`, `r1` |
| 2 | `pull_test.gleam:358` | lease view | S037's view's first record is `r0` |
| 3 | `consuming_test.gleam:175` | lease view | The view lists `z` then `a` |
| 4 | `settle_test.gleam:557` | lease view | S085's view's order |
| 5 | `settle_test.gleam:615` | lease view | S090's view lists `z`, `a`, `m` |
| 6 | `lease_end_test.gleam:284` | lease end | `lease_end.end`'s events `a`, `m`, `u`, `n` |
| 7 | `parking_test.gleam:475` | lease end | The two `Freed` rules one lapse fires |
| 8 | `parking_test.gleam:543` | lease end | As 7 |
| 9 | `parking_test.gleam:579` | lease end | The `Freed` rules each of two one-lease lapses fires |
| 10 | `parking_test.gleam:771` | lease end | The two `Freed` rules a release fires |
| 11 | `settle_test.gleam:675` | lease end | S044's release fires `k`'s rule before the two `RequeueUnsettledRecord`; the pulls show `early` before `between` |
| 12 | `lease_endings_test.gleam:26` | lease end, and G19 | The file header: `Freed` order and the entries, read from the queues |
| 13 | `lease_endings_test.gleam:550` | lease end, and G19 | `dead_letters == [a1, a2]` after one lapse |
| 14 | `decay_test.gleam:13` | lease end, and G19 | The file header: `Freed` order and the entries; S074's port compares `dead_letters == letters` (`decay_test.gleam:254`) |
| 15 | `lease_test.gleam:413` | lease end | S053's two `Freed` rules |
| 16 | `lease_test.gleam:682` | lease end, and G19 | S091: `snapshot.superseded` and `snapshot.dead_letters` compared whole |
| 17 | `lease_test.gleam:1247` | lease end, and G19 | The release's rules `a`, `m`, `u`, `n`, and the internal state's `dead_letters` compared as `list.append(state.dead_letters, [...])` (`lease_test.gleam:1323-1326`) |

Three of the lease-view comments also say "the surface exposes the held records as a
set" (`pull_test.gleam:346-348`, `:358-360`, `settle_test.gleam:615-618`), and so does
`gleam-double/src/pachinko_double/internal/consuming.gleam:16-19`, though the guarantee
now orders the listing. `internal/lease_end.gleam:49-52` says the events are in position
order without citing the Lease end comment. S091's test name, `lease_test.gleam:125`,
still ends "the implementation's pinned order", which the catalog's row dropped
(`docs/reference/testing.md:285`: "The entries one lease end creates come out smallest
held position first"). The tests take the specification's behaviour without a label:
where a comment calls something the specification's, it says so in words, as
`settle_test.gleam:673` ("is the specification's") does.

In the notes, G31 (SN:2807-2857), G38 (SN:1092-1136) and G49 (SN:1200-1246) still call
these orders `impl-choice` and ask whether the specification should state them; G19
(SN:1857-1926) says the specification gives "no order ... to either shed queue"; row 7 of
"Where the two readings agree" (SN:108), item 4 of "What this double raises that no
`N`-note holds" (SN:178-183) and "How the notes are grouped" (SN:57-90) follow from them.
R:316, "The lists' order is the double's choice, not the specification's", follows a
sentence on the lease view and could be read as covering its order.

**Run order.** GD13, GD14 and GD15 each change `gleam-double/SPEC-NOTES.md`, its table
"Where the two readings agree" among them; GD13 and GD14 both change
`gleam-double/test/lease_test.gleam`, and GD14 and GD15 both change
`gleam-double/test/parking_test.gleam`. None needs another's result, so each has
`depends_on: []`, but the series has one worktree and one writer at a time, so they run
GD13, then GD14, then GD15. GD14 runs after GD13: its line numbers are the base's, and
step 1 re-anchors each by the quoted text, since GD13 moves the lines of `lease_test.gleam`
below :775 by one and the notes below G11, and again below G55, by a few.

## Goal

Every comment, test name and note that labels the lease view's order or one lease end's
order `impl-choice` names `HeldRecordsOldestFirst` instead, and says the order is the
specification's. Where a hit also rests on the snapshot's listing order, that part keeps
the label, citing G19. The unruled orders keep theirs. Nothing the double does changes.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules (0) | none |
| Scenarios (0) | none; S091's test is renamed |

## Decisions fixed in this ticket

- **No new label.** The specification's behaviour carries no label in this double; a
  comment says in words that it is the specification's. The ruled hits name the
  guarantee in the label's place, as `` `HeldRecordsOldestFirst` (spec note G31, as N23) ``
  or `(spec note G38, as N25)`, keeping each hit's note and `N`-note, so that
  `rg -n 'HeldRecordsOldestFirst' gleam-double/test` finds exactly the seventeen. Two
  hits that cite their notes in another form, `lease_endings_test.gleam:550`
  (`(G38, as N29)`) and `lease_test.gleam:682` (`(N29, as spec note G38)`), take the
  common form `(spec note G38, as N29)`. The label's text up to the comma stays on one
  line.
- **The five hits that also rest on G19 split their label.** The ruled part names
  `HeldRecordsOldestFirst`; the listing-order part keeps `` `impl-choice` (spec note G19) ``,
  on one line, as `publish_test.gleam:363` already writes it. So the count of lines
  holding `impl-choice` falls by twelve, from 83 to 71, and not by seventeen.
- **The thirteen unruled and the fifty-three non-order hits do not change.**
- **The texts.** Each ruled hit's comment becomes the text below, and nothing else in its
  comment changes. The lines are the base's; step 1 re-anchors each by its first line.
  - `gleam-double/test/pull_test.gleam:346-348` becomes:

  ```gleam
    // `HeldRecordsOldestFirst` (spec note G31, as N23): the order. The lease
    // view lists the held records smallest position first.
  ```

  - `gleam-double/test/pull_test.gleam:358-360` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G31, as N23): the lease view's first
  /// record is `r0` because the view lists the held records smallest position
  /// first.
  ```

  - `gleam-double/test/consuming_test.gleam:175-176` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G31, as N23): the order, smallest
  /// position first, `z` then `a`, though `a` is listed first and sorts first
  /// by key.
  ```

  - `gleam-double/test/settle_test.gleam:555-561` becomes:

  ```gleam
  /// `MarkConflict`'s name and shape are `impl-choice` (spec note G35, which
  /// departs from N21 in the shape). The order of the lease view's records is
  /// the specification's, `HeldRecordsOldestFirst` (spec note G31, as N23).
  /// That a refusal reads no clock is shown twice: by the fake clock's read
  /// count, inside `harness.refused` and again across both refusals and the
  /// lease read, and as the Rust shows it, by a renew at an earlier time, which
  /// would extend from 500 had a refusal's time been kept (spec note G05, as
  /// N28).
  ```

  - `gleam-double/test/settle_test.gleam:615-618` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G31, as N23): the order. The view
  /// lists the held records smallest position first, which here is the order
  /// they were published in, `z`, `a`, `m`, and not key order.
  ```

  - `gleam-double/test/lease_end_test.gleam:284-288` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G38, as N25): one `Freed` for each
  /// held record of the lease's pocket, smallest position first, `a`, `m`,
  /// `u`, `n`, though they are listed `n`, `u`, `a`, `m`. The queued `q` and
  /// `other`'s held records get none. Each names the lease by its id and
  /// carries the same `ended_at`.
  ```

  - `gleam-double/test/parking_test.gleam:475-476` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G38, as N25): the order of the two
  /// `Freed` rules the lapse fires, smallest held position first.
  ```

  - `gleam-double/test/parking_test.gleam:543-545` becomes:

  ```gleam
  /// The library half of a `wire` row.
  /// `HeldRecordsOldestFirst` (spec note G38, as N25): the order of the
  /// `Freed` rules the lapse fires, smallest held position first.
  ```

  - `gleam-double/test/parking_test.gleam:577-581` becomes:

  ```gleam
  /// The library half of a `wire` row. The Rust's mid-lease publish answers
  /// `Superseded`; here it defers behind the held version and answers nothing
  /// (N32, N38). `HeldRecordsOldestFirst` (spec note G38, as N25): the order
  /// of the `Freed` rules each of the first two lapses fires, smallest held
  /// position first.
  ```

  - `gleam-double/test/parking_test.gleam:771-772` becomes:

  ```gleam
  /// fired, as they trace. `HeldRecordsOldestFirst` (spec note G38, as N25):
  /// the order of the two `Freed` rules the release fires, smallest held
  /// position first.
  ```

  - `gleam-double/test/settle_test.gleam:674-676` becomes:

  ```gleam
  /// The release frees `k`, `early` and `between`, smallest position first,
  /// against a key order that is the reverse:
  /// `HeldRecordsOldestFirst` (spec note G38, as N29). The fired names show
  /// `k`'s rule first; the two `RequeueUnsettledRecord` alike cannot tell
  /// `early` from `between`.
  ```

  - `gleam-double/test/lease_endings_test.gleam:26-29` becomes:

  ```gleam
  //// - `HeldRecordsOldestFirst` (spec note G38, as N25 and N29): where one
  ////   end frees records of different marks, the order of the `Freed` rules
  ////   in the fired names, and of the entries they create, smallest held
  ////   position first. A port that compares a whole shed queue also rests on
  ////   its listing order, the order of creation:
  ////   `impl-choice` (spec note G19).
  ```

  - `gleam-double/test/lease_endings_test.gleam:550` becomes:

  ```gleam
    // `HeldRecordsOldestFirst` (spec note G38, as N29): the letters in
    // held-position order. That the queue lists them so, in the order of
    // creation, is `impl-choice` (spec note G19).
  ```

  - `gleam-double/test/decay_test.gleam:13-16` becomes:

  ```gleam
  //// - `HeldRecordsOldestFirst` (spec note G38, as N25 and N29): where one
  ////   end frees records of different marks, or creates two entries, the
  ////   order of the `Freed` rules in the fired names and of the entries,
  ////   smallest held position first. A port that compares a whole shed queue
  ////   also rests on its listing order, the order of creation:
  ////   `impl-choice` (spec note G19).
  ```

  - `gleam-double/test/lease_test.gleam:413-415` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G38, as N25): the order of the two
  /// `Freed` rules in the release's reply, `a1` at the smaller position first.
  /// Here position order, key order and the order of creation agree.
  ```

  - `gleam-double/test/lease_test.gleam:682-684` becomes:

  ```gleam
  /// - `HeldRecordsOldestFirst` (spec note G38, as N29): the order of the
  ///   entries one lease end creates, `z` then `b` in the superseded queue and
  ///   `y` then `a` in the dead letters, against a key order that is the
  ///   reverse. The port compares each whole queue, so it also rests on the
  ///   queue's listing order, the order of creation:
  ///   `impl-choice` (spec note G19).
  ```

  - `gleam-double/test/lease_test.gleam:1247-1250` becomes:

  ```gleam
  /// `HeldRecordsOldestFirst` (spec note G38, as N25): `Freed` goes to the held
  /// records smallest position first, so the rules fire in the order `a`, `m`,
  /// `u`, `n`, and the two dead letters are added in the order `m`, `n`, though
  /// `n` is listed first. That the state's dead-letter list gains them at its
  /// end is `impl-choice` (spec note G19).
  ```

- **S091's test name drops "the implementation's pinned order"**, as the catalog's row
  did.
  - `gleam-double/test/lease_test.gleam:124-128` becomes:

  ```gleam
      Test(
        "the entries one lease end creates come out smallest held position first",
        [Scenario("S091")],
        entries_in_held_order,
      ),
  ```

  The coverage check matches the tag, not the name
  (`gleam-double/test/support/coverage.gleam:97-121`), so the rename credits S091 as
  before. **The test count does not change.**
- **The two `src` comments cite the specification.** No code changes.
  - `gleam-double/src/pachinko_double/internal/consuming.gleam:16-19` becomes:

  ```gleam
  /// It is built from the snapshot's derived sets: the consumer's
  /// `active_leases`, and that lease's pocket's `held_records`. The view lists
  /// the held records smallest position first, as the guarantee
  /// `HeldRecordsOldestFirst` states: the order a pull handed them out in.
  ```

  - `gleam-double/src/pachinko_double/internal/lease_end.gleam:49-52` becomes:

  ```gleam
  /// for each held record of the lease's pocket. The specification's
  /// `held_records` is a set, and its Lease end comment orders the events: by
  /// the records' positions, smallest first (`HeldRecordsOldestFirst`), which
  /// is the order the entries one lease end creates are added in. The pocket's
  /// fate is the calling rule's.
  ```

  `model.gleam:292-293` (`oldest_first`, "the order a lease's end frees them in") and
  `internal/core.gleam:200-206` (the tick's own orders, G57) do not change.
- **The guide's sentence at R:316-317 names both orders.** It becomes:

  ```text
    double's N24. The snapshot's lists are in creation order, which is the double's
    choice, not the specification's (G19), so the walkthrough looks records up by key.
    The lease view lists its records in the specification's order, smallest position
    first (`HeldRecordsOldestFirst`).
  ```

  The sentence before it, on N24 (R:313-316), is GD16's (Non-goals).
- **G31 keeps its place under "The `impl-choice` rows".** Its title now records that its
  order was `impl-choice` until 2026-11-24, so the grouping rule, "A title that labels a
  row `impl-choice` decides first" (SN:59-60), still files it there. This follows the
  Python double's notes, which keep N23 and N29 in place under their `impl-choice` heading
  (`double/SPEC-NOTES.md:1256-1259`). The heading counts do not change: 34, 2, 22 and 10,
  summing to the 68 notes. G38's and G49's titles label nothing `impl-choice` after this
  ticket, so they leave the first clause of the "Under **`impl-choice`**" bullet, where
  G19, G57 and G64 stay. Their bodies still record ports that label the listing-order
  part `impl-choice` (G19), so they join its second clause, beside G23, G27, G30, G32,
  G34 and G39. The alternative, refiling G31 under "Agrees", is in Open points.
- **The notes' texts.** Each answered question keeps the question as it was asked and
  gains a `**Ruled (date):**` bullet, the form item 9 already uses (SN:209), as GD13 does
  for G11. A row of "Where the two readings agree" keeps its question and adds the answer
  in its third cell as `answered by the specification: <answer>`; GD16 adds the date in
  a column of its own. Each block below is a run of whole lines
  of `gleam-double/SPEC-NOTES.md` after the change.
  - "How the notes are grouped": the "Under **agrees**" bullet (SN:70-71) becomes:

  ```markdown
  - Under **agrees**: the notes filed under `impl-choice` that agree with an `N`-note, G02
    (N09), G12 (N10), G16 (N04), G26 (N18), G29 (N16), G31 (N23) and G36 (N22).
  ```

  - and the "Under **`impl-choice`**" bullet (SN:81-83), with one sentence after the list:

  ```markdown
  - Under **`impl-choice`**: G19, G57 and G64, whose titles label only part of what they
    record; and G23, G27, G30, G32, G34, G38, G39 and G49, each of which labels one or
    more assertions or tests `impl-choice` in its body.

  G31 stays filed under **`impl-choice`**, as "The `impl-choice` rows" says.
  ```

  - Row 7 of "Where the two readings agree" (SN:108):

  ```markdown
  | 7 | Should the entries one lease end, or one tick, creates be ordered? | G31, G38, G49 and G57; answered by the specification for one lease end and the lease view: smallest held position first (`HeldRecordsOldestFirst`); not for one tick (G57) |
  ```

  - Item 4 of "What this double raises that no `N`-note holds" gains two lines after its
    last (SN:182-183); its PD07 sentences are GD16's and do not change:

  ```markdown
     entry something a reader names (G64)? The lookups and `min_by` choose between
     entities only in a state built by hand (G24). Two orders are now stated, both by
     `HeldRecordsOldestFirst`: the lease view lists a lease's held records smallest
     position first, and one lease end creates its shed entries in that order (G31, G38).
  ```

  - G38, in full:

  ```markdown
  ### G38: one lease end sends `Freed` smallest held position first

  - **Ticket:** GD04; its order relabelled in GD14.
  - **Concerns:** the `Freed(lease, record_key, ended_at)` event; the two release rules'
    `for record in pocket.held_records: Freed(...)`; the Lease end comment; the guarantee
    `HeldRecordsOldestFirst`.
  - **The specification says:** the ending rule emits one `Freed` for each record of
    `pocket.held_records`, which is a set. The Lease end comment says the rule that ends a
    lease and the rules that answer its `Freed` "are one outcome", and orders the events:
    "One lease end sends Freed for its held records smallest position first, so the
    SupersededRecords and the DeadLetters that end creates are created in that order
    (HeldRecordsOldestFirst)." It orders neither the shed queues as lists (G19) nor what
    several lapses in one tick create (G57).
  - **The double does:**
    - `lease_end.end` emits `Freed` for the held records of the lease's pocket in order of
      their positions, smallest first, and the apply step answers them in that order. The
      order decides the order in which the superseded records and the dead letters one end
      creates are added (G19), and the order of the `Freed` rules in `fired`.
    - With nothing deferred, no catalog row can tell the order. S053's port asserts its
      two `Freed` rules in the order `a1`, `a2`, where position order, key order and the
      order of creation agree. S047's and S086's ends create one dead letter each.
    - Two catalog rows ported in GD05 tell position order from key order, though neither
      from the order of creation, which agrees with the positions in both:
      - S091's port (G49). Its `z`, `y`, `b` and `a` are published in that order, so their
        positions run the reverse of the key order. It asserts `z` then `b` in the
        superseded queue, `y` then `a` in the dead letters, and the five rules its release
        fires in that order. It cites `HeldRecordsOldestFirst` (N29), and labels
        `impl-choice` its comparison of each whole queue, which rests on G19's order.
      - S044's port, "a version deferred behind an acked version is queued at its arrival
        position". Its release fires `ConsumeAckedVersionQueueDeferred` for `k`, at
        position 1, before the two `RequeueUnsettledRecord` for `early` and `between`, at
        2 and 4, against a key order that puts `k` last. The two names are alike, so the
        fired list cannot tell `early` from `between`; the pulls before and after the
        release list `early` first. It cites `HeldRecordsOldestFirst` too.
    - Hand-built states pin it, each listing the records out of position order:
      "ending a lease sets its status and ended_at and sends Freed for each held record,
      smallest position first, and changes nothing else"; "a release frees the held
      records smallest position first, each by its mark, and stamps every entry from the
      lease's end", whose two dead letters are added smaller position first though the
      other is listed first. Both cite `HeldRecordsOldestFirst`; the second labels
      `impl-choice` that the state's list gains its dead letters at its end (G19).
    - A lapse ends its lease through the same `lease_end.end`, so its `Freed` go in the
      same order (G46). Nine GD06 ports assert the order of `Freed` rules of different
      kinds in a fired list, or of the entries one end creates, and the comment of each
      test or of its module cites `HeldRecordsOldestFirst`: S048, S064, S075 and S077 in
      `parking_test`; S007 and S074 in `decay_test`; and S087, S088 and S089 in
      `lease_endings_test`, S087 and S088 in both halves (G66). Where one of them compares
      a whole shed queue, the comment labels the queue's listing order `impl-choice`
      (G19). Where two lapses in one tick create entries, their order between the lapses
      is G57's.
    - `Freed.lease` is the lease's id (G10).
  - **`N`-note:** agrees with N25, and with N29 for S091.
  - **Question:** N25's and N29's. Should the specification order the entries one lease end
    creates, or say that their order is not observable?
  - **Ruled (2026-11-24):** under finding 7, the specification orders them: the Lease end
    comment and `HeldRecordsOldestFirst` say one lease end sends `Freed` smallest held
    position first and creates its entries in that order. The double already did. Neither
    the order across the lapses of one tick (G57) nor a shed queue's listing order (G19)
    is ruled.
  ```

  - G49, in full; its PD07 sentence is GD16's and does not change:

  ```markdown
  ### G49: S091's kept positions are compared by key and against the state before (the maintainer's ruling on N31), and its order of entries is the specification's

  - **Ticket:** GD05; its order of entries relabelled in GD14.
  - **Concerns:** the Record comment ("One record per key per pocket. Queued records are
    ordered by position, smallest first."); `OldestSlotNewestPayload`;
    `SupersedeUnsettledHeldVersion` and `DeadLetterNackedRecord`; the two release rules'
    `for record in pocket.held_records: Freed(...)`; the Lease end comment and
    `HeldRecordsOldestFirst`; the inspection seam, which no surface of the specification
    names; and scenario S091.
  - **The specification says:**
    - A pocket's records are a set, and queued records are ordered by position. No rule
      asks for them to be listed.
    - `OldestSlotNewestPayload`: "A key no consumer has acked or nacked keeps the position
      of its first publish however many times it is superseded, held or not; only its
      rank and payload change." For an unsettled held version with a newer one deferred,
      the Lease end table's last column reads "newer version queued at", wrapped onto "the
      held version's position".
    - The ending rule emits one `Freed` for each record of a set, and the Lease end comment
      orders them, smallest held position first, so the entries one end creates are
      created in that order (`HeldRecordsOldestFirst`, G38). It lists neither queue in an
      order (G19).
  - **The double does:**
    - It follows a ruling for the positions. On 2026-11-18 the maintainer accepted N31's
      port, which compares S091's kept positions by key, "for now", and asked for further
      investigation; PD07 takes it up.
    - S091's port, "the entries one lease end creates come out smallest held position
      first", publishes `z`, `y`, `b` and `a` into one pocket, so that their positions run
      the reverse of the key order, and pulls all four. At 10 ms `b` and `z` are published
      again and deferred; at 20 ms `a` and `y` are nacked. At 50 ms the lease is released.
    - The kept positions: the port lists the pocket's records as pairs of key and
      position, sorted by key, and asserts that after the release they are the pairs `b`
      and `z` had before it. That is the ruling's "by key", and N31's note text's
      comparison with the state before, "never as the absolute values that rest on N04".
      It also shows `y` and `a` gone. The Rust's literal list, `[("b", 3), ("z", 1)]`, is
      not asserted. It is in the Rust's snapshot order; this double's snapshot lists
      records in the order they were created (G19), `z` before `b`, so the list would fail
      here as it did for the Python double.
    - The entries: the superseded queue holds `z` then `b`, each at its held rank and
      payload with `shed_at` the release's time (G50), and the dead letters `y` then `a`,
      each with the nacks' time and `expires_at` from the release's time. The release
      replies with `ReleaseRequeuesPocket` and then `SupersedeUnsettledHeldVersion`,
      `DeadLetterNackedRecord`, `SupersedeUnsettledHeldVersion` and
      `DeadLetterNackedRecord`, smallest held position first (G38). That order is the
      specification's, and the port cites `HeldRecordsOldestFirst` (N29). The port compares
      each whole queue, which also rests on G19's listing order, and labels that part
      `impl-choice`.
  - **`N`-note:** agrees with N31 and follows its ruling, and agrees with N29 on the order.
  - **Question:** N31's and N29's, which the ruling on N31 left open. Is the order in which
    a snapshot lists a pocket's records part of the inspection contract, and if so which
    order? And should the specification order the entries one lease end creates, or say
    that their order is not observable?
  - **Ruled (2026-11-20 and 2026-11-24):** the first question in the maintainer's ruling on
    PD07 of 2026-11-20: a pocket's records are not contract, they are a set read by key,
    and S091's by-key port stands for good
    (`.scratch/python-double/PD07-inspection-contract.md`). The second under finding 7, on
    2026-11-24: one lease end creates its entries smallest held position first
    (`HeldRecordsOldestFirst`), as the double already did.
  ```

  - G19: three runs change, and nothing else of it; its PD07 sentences are GD16's. The
    second bullet of "The specification says" (SN:1867-1869) becomes:

  ```markdown
    - It gives no order to the pockets as a collection, to all the records, to the leases
      or to either shed queue as a list. It does say in what order some entries come and
      go: one lease end creates its entries smallest held position first
      (`HeldRecordsOldestFirst`, G38), and space reclaimed for capacity takes superseded
      records first, oldest `shed_at` first, and then dead letters, oldest `nacked_at`
      first (`NeverRefusedForCapacity`), which the double, bounding nothing, never does.
      Neither is a listing order, and neither orders a decay (G57). Who reads those two
      queues is open: "Reading the superseded and dead-letter queues: open question."
  ```

  - the end of the GD04 sentence (SN:1906-1908):

  ```markdown
      record a `Freed` rule removes leaves the others in the order they had. "a release
      frees the held records smallest position first, each by its mark, and stamps every
      entry from the lease's end" asserts both, which is `impl-choice` too, beside the
      order in which one end creates its entries, which is the specification's (G38).
  ```

  - and the end of the GD05 sentence (SN:1915-1916):

  ```markdown
      `v3` then `v4`, for each mark, and S091's two shed queues, whose order of creation
      is the specification's (G38, G49).
  ```

  - G31, in full, in its place under "The `impl-choice` rows":

  ```markdown
  ### G31: the lease view lists the held records smallest position first (S036's, S037's, S085's and S090's order, `impl-choice` until 2026-11-24)

  - **Ticket:** GD03, rewritten in GD04 when the owner's `LeaseView` message replaced the
    test helper; its order relabelled in GD14.
  - **Concerns:** the `Consuming` surface's `exposes` block and its guarantee
    `HeldRecordsOldestFirst`; scenarios S033, S036, S037, S085 and S090.
  - **The specification says:** for each active lease of the consumer the surface exposes
    `lease.pocket.key`, `lease.expires_at` and, for each record of
    `lease.pocket.held_records`, `record.key`, `record.held_rank`, `record.held_payload`
    and `record.mark`. Of the leases it says: "Zero or one lease by the invariant;
    iterating avoids a null read." `held_records` is `records where status = held`, a
    set, and `HeldRecordsOldestFirst` orders what the surface exposes: "The held records
    exposed for a lease are listed in order of position, smallest first." The block
    exposes no lease identity.
  - **The double does:**
    - The owner's `LeaseView` message, from GD04, answers the view. The owner hands it to
      `core.lease_view`, which refuses a consumer that never joined (G36) and otherwise
      calls `consuming.lease_view`. That reads the consumer's `active_leases` and that
      lease's pocket's `held_records` from the snapshot's derived sets, and answers the
      pocket's key, the lease's `expires_at`, and each held record's key, held rank, held
      payload and mark, or `None` when the consumer has no active lease. The read goes
      through no table, reads no clock and changes nothing: "a lease read through the
      owner changes nothing and reads no clock".
    - In GD03 a test helper, `harness.lease_view`, built the same view from one snapshot.
      Its body is now a call to the owner, so S033's and S036's ports read the view
      through the real seam. What they assert did not change.
    - The view lists the held records smallest position first, the order a pull handed
      them out in. It carries no lease id, as the surface exposes none.
    - S033's port, "a pull with no queued pocket returns NoPocketAvailable, not an error",
      asserts that a consumer told `NoPocketAvailable` has no lease view.
    - Four ports assert the order, which `HeldRecordsOldestFirst` states, and each cites
      the guarantee where until 2026-11-24 it carried the `impl-choice` label:
      - S036's, "a pull under a lease extends the lease": its records' keys as the ordered
        lists `r0`, then `r0`, `r1`. Its records were published in key order, so position
        order, key order and the order of creation agree, and it cannot tell which the view
        keeps.
      - S037's, "a held record is not handed out again under the same lease", from GD05:
        it takes the view's first record to be `r0`, the smaller position, and asserts
        its held rank 1, not the rank 2 deferred behind it. It rests on the order, though
        `r1` is held at rank 1 too, so the assertion would also pass with the two in the
        other order.
      - S090's, "the lease read shows every held record with its mark, smallest position
        first": `z`, `a` and `m`, published in that order, are shown in that order with
        their marks, and not in key order. This is the row N23 records.
      - S085's, "a changed mark is refused as a mark conflict and changes nothing, not
        even the lease's expiry, and reads no clock": `k1` then `k2`.
    - "the lease view shows the pocket of the consumer's active lease, its expiry, and
      each held record at its held version, smallest position first" builds a state by
      hand whose records are listed out of position order and whose smaller position has
      the later key, and shows that the position decides.
  - **`N`-note:** agrees with N23.
  - **Question:** N23's. Should the surface state an order for the held records? And should
    it expose the lease's identity, which every action it provides takes?
  - **Ruled (2026-11-24):** yes to the order, under finding 7: `HeldRecordsOldestFirst`
    lists the held records smallest position first, as the view already did. Yes to the
    identity too, under finding 3: a lease has an id, unique for the deployment's life,
    never reused, and exposed in the lease view (`tickets/T43-caller-contract.md`,
    ruling 2). The service mints each id as a UUIDv7; under the maintainer's call of
    2026-11-25 on its text form, an id a caller presents must be a valid UUID of any
    version, and one the service never minted is not found. That ruling is not in the
    module, and the view still carries no lease id.
  ```

  - and the introduction of "The `impl-choice` rows" (SN:2629-2631) gains three lines:

  ```markdown
  A catalog row the double ports although it asserts more than the specification states.
  The note's title labels the row, or the named rows, `impl-choice`, and each such test
  carries the label and names its note. G31 was one of them until 2026-11-24, when the
  maintainer's ruling on finding 7 made its order the specification's
  (`HeldRecordsOldestFirst`). It keeps its place here, and its tests cite the guarantee in
  place of the label.
  ```

## Non-goals

- No behaviour change: no line of code under `gleam-double/src/` or `gleam-double/test/`
  changes but S091's test name. The test count does not change.
- The thirteen unruled hits and the fifty-three non-order hits keep their text, among
  them `decay_test.gleam:139` and `:188`, which cite G57 for the order of decays due at
  once: the capacity removal order (`NeverRefusedForCapacity`) does not rule a decay, and
  `decay_test.gleam:134-144` has one entry of each kind, so it shows only the precedence
  between the kinds, not an order within one.
- G57 (the order across lapses in one tick, T41's), G64 and G06 do not change, nor the
  rest of G19.
- **GD16's, by quoted sentence**, none of which this ticket touches:
  - G49's "It follows a ruling for the positions. On 2026-11-18 the maintainer accepted
    N31's port, which compares S091's kept positions by key, "for now", and asked for
    further investigation; PD07 takes it up." (SN:1219-1221);
  - G19's "PD07, which asks whether the inspection shape is part of the contract, is
    still todo." and its question "If PD07 makes an inspection order part of the
    contract, which order is it for each?" (SN:1921-1926);
  - item 4's "If PD07 makes an inspection order part of the contract, which order is it
    for each (G06, G19)? Should a shed entry have an identity, if PD07 or open question 2
    makes an entry something a reader names (G64)?" (SN:180-182);
  - R:313-316, "An ended lease remains in the snapshot, under the maintainer's ruling on
    the Python double's N24.", whose attribution PD07 and T43 have overtaken;
  - the paragraph above the agreement table, "add no answer to it" (SN:94-98), and row 3
    (SN:104), whose lease-identity question T43 rules.
- Nothing of GD13's (G11, G55, row 15) or GD15's (the open questions, G23, G39, G42,
  G50, G65, rows 6 and 8, item 7, the restated guards).
- No change under `docs/`, `tickets/`, `crates/` or `double/`, to `gleam-double/gleam.toml`,
  `gleam-double/manifest.toml` or the `Justfile`. The catalog already reads as the ruling
  says.

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Read them with these deltas.

- **Rule 1, the rulings.** Rule 1 names "its four rulings". Since the merge `e92abc1` the
  rulings that bind are the specification as it stands at this ticket's base, plus the
  dated rulings in `double/SPEC-NOTES.md:40-95`; once GD16 lands, the Gleam notes' own
  rulings record. Rule 1's text is not rewritten. The ruling this ticket follows is in
  the specification (M:825-829, M:1191-1195).
- **Rule 1, `impl-choice`.** Rule 1 labels a row that asserts more than the specification
  states `impl-choice`. A row whose assertion the specification now states loses the
  label for that assertion; the rest of rule 1 stands.
- **Rule 1, what may be read** (`.scratch/gleam-double/README.md:46-51`).
  `double/SPEC-NOTES.md` is input. `double/pachinko_double/` and `double/tests/` are never
  read. `double/README.md` is read only for its headings and counts. Evidence from the
  base's commits comes from `git log -1 --format=%B <sha>` or
  `git show --stat --format= <sha>`, never from a patch that prints Python.
- **Rule 3.** The coverage check is strict, at 93, 32 and 35, and stays so.
- **Rule 6, commits.** Two commits, as rule 6 says: the work lands as one local commit,
  and the hand-back record, which quotes that commit's full id, follows as the second.
- **One writer at a time.** The series shares one worktree. No gate runs while a writer
  is live, and GD13 to GD15 run one at a time in the order Context gives.
- **The `Justfile` is the only interface**: `just gleam-double`, `just gleam-double-format`,
  `just check-docs`, `just lint` and `just check`. `just gleam-double` stays green with the
  coverage check strict, and its test count does not change.
- **No push, no pull request, no merge** without the user's go-ahead. The ticket ends with
  `just check` ending `All checks passed and the worktree is unchanged.` and an empty
  `git status --short`.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/gleam-double/GD07-close-out.md` writes under "Adversarial review". Read them
with these substitutions:

- **Reviewer: Codex Sol**, `gpt-6.2-sol`, where §14 (`tickets/CONVENTIONS.md:873`, `:883`)
  and GD07 print `gpt-6-astra`. The command, run from the worktree:

  ```sh
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD14-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD14-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `findings-<lens>.md` with `Source: last-message` as its first line. A
  runner polls on the process id or on `GD14-<n>/last-<lens>.md`, never the bare file
  name. A run that ends on a usage limit is an incomplete lens, never a clean one: the
  builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 after step 1, before any edit: it reviews this ticket and
  step 1's re-anchored table. `<n>` is 2 at step 6, before the commit: it reviews the
  diff.
- The lenses are conformance and breakage. There is no `design` lens.
- The conformance brief names this ticket's path, its "Decisions fixed in this ticket",
  `docs/specs/pachinko.allium` for `HeldRecordsOldestFirst` and the Lease end comment, and
  `docs/reference/testing.md` for S090's and S091's rows.
- `base` is the commit step 1 records. Checkpoint 2 runs before the commit, so its brief
  gives the uncommitted diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/test/pull_test.gleam`, `consuming_test.gleam`, `settle_test.gleam`, `lease_end_test.gleam`, `parking_test.gleam`, `lease_endings_test.gleam`, `decay_test.gleam`, `lease_test.gleam` | shared, own lines | The seventeen comments; S091's test name |
| `gleam-double/src/pachinko_double/internal/consuming.gleam`, `internal/lease_end.gleam` | shared, own lines | One doc comment each |
| `gleam-double/README.md` | shared, own lines | R:316-317 |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | "How the notes are grouped", row 7, item 4, G19's three runs, G31, G38, G49, and "The `impl-choice` rows"' introduction |
| `.scratch/gleam-double/GD14-stated-orders.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD14's Status cell |

The counts, at the base. The builder reruns each in step 1, after GD13 has landed.

| What | At the base | After | Command |
| --- | --- | --- | --- |
| Lines under `test/` and `src/` holding `impl-choice` | 83, in 14 files | 71, in 13 | 1 |
| ... by file | settle 17, lease 17, publish 16, lease_endings 7, pull 6, decay 5, parking 5, guide 2, consuming 2, expiry 2, lease_end, config, identity and competing 1 each | settle 14, lease 16, publish 16, lease_endings 7, pull 4, decay 5, parking 1, guide 2, consuming 1, expiry 2, config, identity and competing 1 each; lease_end none | 1 |
| Lines labelled `` `HeldRecordsOldestFirst` (spec note G3x, as N `` | 0 | 17: pull 2, consuming 1, settle 3, lease_end 1, parking 4, lease_endings 2, decay 1, lease 3 | 2 |
| Lines labelled `` `impl-choice` (spec note G19) `` | 6: publish 4, decay 1, competing 1 | 11: publish 4, decay 2, competing 1, lease_endings 2, lease 2 | 3 |
| Lines under `test/` and `src/` that say "as a set" | 4 | 0 | 4 |
| `just gleam-double`'s count | 361 in GD12's hand-back (`.scratch/gleam-double/GD12-id-types.md:1508`), and step 1's after GD13 | the same | step 1 |

```sh
# 1
rg -c 'impl-choice' gleam-double/test gleam-double/src
# 2
rg -c '`HeldRecordsOldestFirst` \(spec note G3[18], as N' gleam-double/test
# 3
rg -c '`impl-choice` \(spec note G19\)' gleam-double/test
# 4
rg -n 'as a set' gleam-double/test gleam-double/src
```

## Steps

Evidence goes under `ai_tmp/gd/GD14/`, each record headed by the full commit id and, where
the tree is changed, "with uncommitted changes".

1. **Baseline and plan.** Record the base's full commit id, which holds GD13. If `.pixi/`,
   `.tools/` or `gleam-double/build/packages/` is missing, run `just initialize` and
   `just gleam-double-deps` (network, authorised by this step). Run `just check` and
   `just gleam-double` on the untouched worktree and quote each one's last line, and the
   line `N tests run, N passed`. Rerun the four commands of "Files touched" and save what
   they print. Re-anchor each of the seventeen hits, each `src` comment, R:316 and each
   notes run by its quoted first line (`rg -n -F`), and save the table of base line and
   current line.
2. **Checkpoint 1** (Sol, conformance and breakage) on the plan: this ticket and step 1's
   table. Triage and apply as §14 and GD07's deltas say, before any edit.
3. **Red: the probes.** Run Verification's label, comment and notes probes on the
   untouched tree, past their controls, and quote the first that fails: the
   `HeldRecordsOldestFirst` label count, `c=$(rg -c "$held" "$t")`, where `rg -c` finds
   no line, prints nothing and exits 1, so `set -eu` stops the script there. Then run
   `code` and `fixed` alone on the untouched tree and quote what each prints: `20 0` and
   `11 0`, no block yet in its file.
4. **The tests, the name and the `src` comments.** Change the seventeen comments, S091's
   name and the two `src` comments as "Decisions fixed" gives them. Run
   `just gleam-double-format`, then `just gleam-double`: it passes with step 1's count and
   `coverage faults: 0`. Quote both lines, and the four counts of "Files touched".
5. **The guide and the notes.** Change R:316-317 and the notes' runs as "Decisions fixed"
   gives them. Run `just gleam-double`, which checks the guide's `gleam` blocks, and
   `just check-docs`.
6. **Checkpoint 2** (Sol, conformance and breakage) on the uncommitted diff. Questions for
   it:
   - Is each of the seventeen relabelled as fixed, and does any other `impl-choice` hit
     change?
   - Does a ruled order anywhere under `gleam-double/` still read as the double's choice,
     or an unruled one (G19, G57, G06) as the specification's?
   - Do the five split hits keep `impl-choice` for the listing order, citing G19?
   - Does any line of code change but S091's name, or the test count move?
   - Do the notes' runs read as fixed, do the heading counts still sum to 68, and did any
     of GD16's sentences change?
   - Could a probe in Verification print nothing while its claim is false?
7. **Commit and hand back.** Commit the work on `branch:`. Rerun Verification at that
   commit and quote it, headed by the full commit id. Set `status: done` here and in
   `.scratch/gleam-double/README.md`, write the hand-back notes, and commit them as the
   record. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- Each of the seventeen ruled hits, the two `src` comments and S091's test name read as
  "Decisions fixed" gives them, and the four counts of "Files touched" are the "After"
  column's.
- No line under `gleam-double/test/` or `gleam-double/src/` says "as a set", and none
  holds "the implementation's pinned order".
- `just gleam-double` exits 0 with `coverage faults: 0` and step 1's count.
- R:316-317 and every notes run read as "Decisions fixed" gives them; the heading table
  still reads 34, 2, 22 and 10; none of GD16's quoted sentences changed.
- Under `gleam-double/`, the diff from the base touches exactly the twelve files of
  "Files touched" there.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as one `sh` script from the repository root; `set -eu` stops it at the first command
that fails. Set `base` (step 1's commit) and `count` (step 1's test count) before it
runs. Every command whose failure matters runs alone in an assignment or last in its
pipeline, and only `printf` feeds a pipe. Each probe that passes by printing nothing
follows a positive control.

```sh
set -eu
git cat-file -e "$base^{commit}"
test "$count" -gt 0
git rev-parse HEAD
t=gleam-double/test
notes=gleam-double/SPEC-NOTES.md
ticket=.scratch/gleam-double/GD14-stated-orders.md

out=$(just gleam-double)
ran=$(printf '%s\n' "$out" | rg -c "^$count tests run, $count passed\$")
test "$ran" -eq 1
clean=$(printf '%s\n' "$out" | rg -c '^coverage faults: 0$')
test "$clean" -eq 1

# The label counts, file by file, each rg -c's lines sorted and joined. Each
# pattern's control takes its form and refuses a near miss.
held='`HeldRecordsOldestFirst` \(spec note G3[18], as N'
probe=$(printf '// `HeldRecordsOldestFirst` (spec note G31, as N23): x\n//// - `HeldRecordsOldestFirst` (spec note G38, as N25 and N29): y\n/// `HeldRecordsOldestFirst` (spec note G19, as N1): z\n/// `HeldRecordsOldestFirst` (spec\n' | rg -c "$held")
test "$probe" -eq 2
c=$(rg -c "$held" "$t")
sorted=$(printf '%s\n' "$c" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "$t/consuming_test.gleam:1 $t/decay_test.gleam:1 $t/lease_end_test.gleam:1 $t/lease_endings_test.gleam:2 $t/lease_test.gleam:3 $t/parking_test.gleam:4 $t/pull_test.gleam:2 $t/settle_test.gleam:3 "
g19='`impl-choice` \(spec note G19\)'
probe=$(printf '  // `impl-choice` (spec note G19): x\n////   `impl-choice` (spec note G19).\n/// `impl-choice` (spec\n' | rg -c "$g19")
test "$probe" -eq 2
c=$(rg -c "$g19" "$t")
sorted=$(printf '%s\n' "$c" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "$t/competing_test.gleam:1 $t/decay_test.gleam:2 $t/lease_endings_test.gleam:2 $t/lease_test.gleam:2 $t/publish_test.gleam:4 "
c=$(rg -c 'impl-choice' "$t" gleam-double/src)
sorted=$(printf '%s\n' "$c" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "$t/competing_test.gleam:1 $t/config_test.gleam:1 $t/consuming_test.gleam:1 $t/decay_test.gleam:5 $t/expiry_test.gleam:2 $t/guide_test.gleam:2 $t/identity_test.gleam:1 $t/lease_endings_test.gleam:7 $t/lease_test.gleam:16 $t/parking_test.gleam:1 $t/publish_test.gleam:16 $t/pull_test.gleam:4 $t/settle_test.gleam:14 "
once=$(rg -o 'impl-choice' "$t" gleam-double/src)
n=$(printf '%s\n' "$once" | rg -c 'impl-choice')
test "$n" -eq 71

# "as a set" and the pinned order are gone. Each control is the base's text.
for phrase in 'as a set' "the implementation's pinned order"; do
  old=$(git grep -c -F "$phrase" "$base" -- "$t" gleam-double/src)
  test -n "$old"
  if rg -n -F "$phrase" "$t" gleam-double/src; then exit 1; else test "$?" -eq 1; fi
done

# Every code text this ticket fixes is a run of whole lines in its file.
# `code` reads the ticket: a line "- `<path>:<lines>` becomes:" names a file,
# and the next `gleam` block, indented by two spaces, is that file's text. It
# prints how many blocks it read and how many their files hold. The control's
# ticket names pull_test.gleam's first line, once as it is and once changed.
code='
/^  - `gleam-double\/(src|test)\/[a-z_\/]+\.gleam:[0-9]+(-[0-9]+)?` becomes:$/ { f = $2; gsub(/`/, "", f); sub(/:.*/, "", f); want = 1; next }
want && /^  ```gleam$/ { b++; file[b] = f; inb = 1; want = 0; next }
inb && /^  ```$/ { inb = 0; next }
inb { blk[b] = blk[b] substr($0, 3) "\n"; next }
END { for (i = 1; i <= b; i++) { s = ""; while ((getline l < file[i]) > 0) s = s l "\n"; close(file[i]); if (index("\n" s, "\n" blk[i])) f2++ } print b + 0, f2 + 0 }'
probe=$(printf '%s\n' '  - `gleam-double/test/pull_test.gleam:1` becomes:' '' '  ```gleam' "  //// The specification's Pull section." '  ```' '  - `gleam-double/test/pull_test.gleam:1` becomes:' '' '  ```gleam' "  //// The specification's Pull sections." '  ```' | awk "$code")
test "$probe" = "2 1"
probe=$(awk "$code" "$ticket")
test "$probe" = "20 20"

# The guide's sentence. The control holds it and the base's.
guide='lists are in creation order, which is the double.s\n  choice, not the specification.s \(G19\), so the walkthrough looks records up by key\.\n  The lease view lists its records in the specification.s order, smallest position\n  first \(`HeldRecordsOldestFirst`\)\.\n'
probe=$(printf '%s\n' "  double's N24. The snapshot's lists are in creation order, which is the double's" "  choice, not the specification's (G19), so the walkthrough looks records up by key." "  The lease view lists its records in the specification's order, smallest position" '  first (`HeldRecordsOldestFirst`).' "  double's N24. The lists' order is the double's choice, not the specification's, which is" | rg -U -c "$guide")
test "$probe" -eq 1
found=$(rg -U -c "$guide" gleam-double/README.md)
test "$found" -eq 1
if rg -n -F "The lists' order is the double's choice" gleam-double/README.md; then exit 1; else test "$?" -eq 1; fi

# Every notes run this ticket fixes is a run of whole lines of the notes.
# `fixed` reads this ticket's `markdown` blocks indented by two spaces, then,
# after a marker line, the notes. Its control's notes hold one block as given
# and the other with one word changed.
fixed='
/^=== the notes$/ { notes = 1; next }
!notes && /^  ```markdown$/ { b++; inb = 1; next }
!notes && inb && /^  ```$/ { inb = 0; next }
!notes && inb { blk[b] = blk[b] substr($0, 3) "\n"; next }
notes { text = text $0 "\n" }
END { for (i = 1; i <= b; i++) if (index("\n" text, "\n" blk[i])) f++; print b + 0, f + 0 }'
probe=$(printf '%s\n' '  ```markdown' '  ### G38: x' '  ```' '  ```markdown' '  | 7 | y |' '  ```' '=== the notes' '### G38: x' '| 7 | z |' | awk "$fixed")
test "$probe" = "2 1"
tk=$(cat "$ticket")
text=$(cat "$notes")
probe=$(printf '%s\n=== the notes\n%s\n' "$tk" "$text" | awk "$fixed")
test "$probe" = "11 11"
# ... the heading table is unchanged and sums to the notes' 68. The control
# takes a row of the table and not a longer count.
probe=$(printf '| Agrees with an `N`-note | 34 |\n| Agrees with an `N`-note | 340 |\n' | rg -c '^\| Agrees with an `N`-note \| 34 \|$')
test "$probe" -eq 1
for row in '| Agrees with an `N`-note | 34 |' '| Departs from an `N`-note | 2 |' '| Raises what no `N`-note holds | 22 |' '| The `impl-choice` rows | 10 |'; do
  rg -q -x -F "$row" "$notes"
done
total=$(rg -c '^### G[0-9]+: ' "$notes")
test "$total" -eq 68
# ... and GD16's sentences are as they were. Each is counted in the base's
# notes and in the tree's, and must be there once in both.
oldn=$(git show "$base:$notes")
for s in 'investigation; PD07 takes it up.' 'GD06. PD07, which asks whether the inspection shape is part of the contract, is still' 'If PD07 makes an inspection order part of the contract, which order is it for each'; do
  a=$(printf '%s\n' "$oldn" | rg -c -F "$s")
  b=$(rg -c -F "$s" "$notes")
  test "$a" = "$b"
done

# The files changed under gleam-double/ are exactly the twelve. The control:
# the same command names a file that did change.
seen=$(git diff --name-only "$base" -- "$t/pull_test.gleam")
test "$seen" = "$t/pull_test.gleam"
names=$(git diff --name-only "$base" -- gleam-double)
sorted=$(printf '%s\n' "$names" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "gleam-double/README.md gleam-double/SPEC-NOTES.md gleam-double/src/pachinko_double/internal/consuming.gleam gleam-double/src/pachinko_double/internal/lease_end.gleam $t/consuming_test.gleam $t/decay_test.gleam $t/lease_end_test.gleam $t/lease_endings_test.gleam $t/lease_test.gleam $t/parking_test.gleam $t/pull_test.gleam $t/settle_test.gleam "

dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
just check
status=$(git status --short)
test -z "$status"
```

`code` counts twenty blocks: the seventeen comments, S091's registration and the two
`src` comments. `fixed` counts eleven `markdown` blocks; the guide's text is checked on its
own because it is not in the notes. The PD07 probe compares counts, so it holds whether a
sentence is present once or wrapped differently, and it fails if one disappears. The
builder runs each control first, and corrects a pattern, saying so under Departures, if
one does not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- **G31's place.** This ticket keeps G31 under "The `impl-choice` rows", as the Python
  notes keep N23 and N29. Refiling it under "Where the second reading agrees with an
  `N`-note", between G30 and G34, would follow the grouping rule without the title's
  "until 2026-11-24"; the heading counts would read 35 and 9, still 68 in all. The
  maintainer may prefer that.
- **G31's lease-identity half** is ruled (T43) and not landed. G31's **Ruled** bullet
  records it as not in the module, so GD16 adds no finding-3 line to G31; GD16's rulings
  record holds finding 3's row, and T43's own follow-up lands it.
- **G19's question** still asks whether the collections have an order beyond the
  positions', with a PD07 conditional that GD16 rewrites. The listing order stays the
  double's, so the question stands in part.
