---
id: GD13
title: "Gleam double: ArrivalPositionUnoccupied pairs two distinct records"
status: todo
depends_on: []
parallel_with: []
branch: build-gleam-double
estimated_size: S
---

# GD13: Gleam double: ArrivalPositionUnoccupied pairs two distinct records

## Context

The facts below are those of commit `bd48a536095c8b0feee61317d51b627a3bee37d7`, which
holds GD12 and the merge of `build-python-double` at `e92abc1`. The specification has
not changed since that merge: `git diff --stat e92abc1 bd48a536095c8b0feee61317d51b627a3bee37d7 -- docs/specs/pachinko.allium`
prints nothing. "M:n" below is a line of `docs/specs/pachinko.allium` at that commit, and
every other `path:line` is the base's.

The merge brought the maintainer's ruling on finding 15 of the Python double
(2026-11-24). `ArrivalPositionUnoccupied` now reads, at M:1084-1089:

```text
invariant ArrivalPositionUnoccupied {
    for a in Records:
        for b in Records:
            a != b and a.status = held and a.deferred_position != null
                implies a.deferred_position != b.position
}
```

and its comment, M:1081-1083, says: "A record's arrival position against its own
position is DeferredArrivedAfterHeld's, so the pair here is of two records. Decided by
the maintainer on 2026-11-24." Every pair invariant in the module now carries `a != b`:
`rg -n -A1 '^\s+for b in ' docs/specs/pachinko.allium | rg -c 'a != b'` prints 9, as many
as `rg -c '^\s+for b in ' docs/specs/pachinko.allium`.

The Gleam double still reads the old expression:

- `gleam-double/src/pachinko_double/invariants.gleam:426-435`, `arrival_position_unoccupied`,
  quotes the expression without `a != b` and ranges with `use a, b <- every_pair(snapshot.records)`.
  `every_pair` (:415-424) is documented "every pair, a member paired with itself
  included", and :430 is its only caller (`rg -n 'every_pair' gleam-double/src gleam-double/test`
  prints the definition and that call). Every other pair check goes through `distinct`
  (:296-304), which skips a member paired with itself.
- The module header's reading rules say, at :17-18: "An expression with no `a != b` ranges
  over every pair, a member paired with itself included." No expression in the module is
  of that form any more.
- `gleam-double/test/invariants_test.gleam:249-256` registers "ArrivalPositionUnoccupied:
  an arrival position where its own record stands", tagged
  `InvariantControl("DeferredArrivedAfterHeld")` and
  `InvariantControl("ArrivalPositionUnoccupied")`. Its function, at :1270-1281, says the
  invariant "has no `a != b`" and asserts, for `deferred` at its own position 3 and for
  `acked` at its own position 4, that `check` names both invariants.
- The other control of the invariant, "ArrivalPositionUnoccupied: an arrival position
  where a record stands" (:244-247, function at :1257-1268), puts an arrival position at
  7, where the queued pocket's record `waiting` stands, and expects
  `["ArrivalPositionUnoccupied"]`. That is two distinct records, so it stays a control
  under the ruling. `DeferredArrivedAfterHeld` has its own control too, "an arrival
  position below the record's own" (:89-92).
- `gleam-double/test/lease_test.gleam:775-777`, which shows each arrival-position
  invariant's premise met, describes `ArrivalPositionUnoccupied`'s as "one record against
  every one".
- `gleam-double/SPEC-NOTES.md` G11 (SN:602-627) says the invariant "has no `a != b`",
  describes the double's self pair and the two-name control, and asks "is
  `ArrivalPositionUnoccupied` meant to include `b = a`?". Row 15 of "Where the two
  readings agree" (SN:116) lists the question with G11 as unanswered.
- G55 (SN:2485-2513) lists each arrival-position invariant's premise (SN:2491-2494) and
  gives `UniqueArrivalPosition` alone a pair of distinct records. Under the ruling,
  `ArrivalPositionUnoccupied`'s premise pairs a held record that has a
  `deferred_position` with another record (`a != b`, M:1087), and G55 does not say so.

**Run order.** GD13, GD14 and GD15 each change `gleam-double/SPEC-NOTES.md`, its table
"Where the two readings agree" among them, and GD13 and GD14 both change
`gleam-double/test/lease_test.gleam`. None needs another's result, so each has
`depends_on: []`, but the series has one worktree and one writer at a time, so they run
GD13, then GD14, then GD15, as the series index states. GD13 runs first. A later ticket's
line numbers are the base's and are re-anchored by content; this ticket's are exact at
the base.

## Goal

`ArrivalPositionUnoccupied` is checked over two distinct records, as M:1087 states. A held
record whose arrival position equals its own position breaks `DeferredArrivedAfterHeld`
alone, and a test that would name both under the old checker shows it. The header, the
lease test's comment and the notes say what the checker now does.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules (0) | none |
| Scenarios (0) | none |
| Invariant controls (0 new) | none; one control's tags change |

## Decisions fixed in this ticket

- **The checker follows the expression.** `arrival_position_unoccupied` quotes M:1086-1088
  and ranges through `distinct`:

  ```gleam
  // for a in Records: for b in Records:
  //     a != b and a.status = held and a.deferred_position != null
  //         implies a.deferred_position != b.position
  fn arrival_position_unoccupied(snapshot: Snapshot, _views: Views) -> Bool {
    use a, b <- distinct(snapshot.records)
    case arrival(a) {
      None -> True
      Some(deferred_position) -> deferred_position != b.position
    }
  }
  ```

  `distinct` already reads `a != b` as two places in the list (G11), as
  `unique_arrival_position` (:437-448) does.
- **`every_pair` goes, with its doc comment.** Its one caller is gone, and no invariant
  ranges over a member paired with itself. It goes whatever the probe below finds.
- **The header loses the rule that no longer applies.** The sentence at
  `invariants.gleam:17-18`, "An expression with no `a != b` ranges over every pair, a
  member paired with itself included.", is deleted, with nothing in its place. The bullet
  it ends, on `a != b`, keeps its first sentence. The comment above the arrival-position
  checks, "`arrival`, above, is `Some` exactly where `status = held and
  deferred_position != null`.", does not change.
- **The self-pair test stays, and asserts one name.** Its registration at
  `invariants_test.gleam:249-256` becomes:

  ```gleam
      Test(
        "ArrivalPositionUnoccupied: an arrival position where its own record stands breaks DeferredArrivedAfterHeld alone",
        [InvariantControl("DeferredArrivedAfterHeld")],
        arrival_position_its_own,
      ),
  ```

  and its function, at :1270-1281:

  ```gleam
  /// `ArrivalPositionUnoccupied` pairs two distinct records (`a != b`), so an
  /// arrival position equal to the record's own position does not break it.
  /// That state breaks `DeferredArrivedAfterHeld` alone, whose `>` rejects
  /// equality. A checker that paired a record with itself would name both.
  fn arrival_position_its_own() -> List(String) {
    assert invariants.check(arrival_at(RecordKey("deferred"), 3))
      == ["DeferredArrivedAfterHeld"]
    assert invariants.check(arrival_at(RecordKey("acked"), 4))
      == ["DeferredArrivedAfterHeld"]
    []
  }
  ```

  The function keeps its name. It keeps the `DeferredArrivedAfterHeld` tag, since `check`
  still names that invariant; the coverage check allows two controls of one invariant
  (`gleam-double/test/support/coverage.gleam:185-225` credits each passing tag). It drops
  the `ArrivalPositionUnoccupied` tag, which would now be false. Against the base's
  checker it fails, since that checker names both: that is the red step.
- **No new control.** "ArrivalPositionUnoccupied: an arrival position where a record
  stands" already breaks the invariant with two distinct records (`deferred` or `acked`
  against `waiting` at 7) and stays its control; after this ticket it is the only test
  tagged `InvariantControl("ArrivalPositionUnoccupied")`, and the coverage check still
  finds the invariant controlled. **The test count does not change**: one test is renamed
  and retagged, two assertions change, and no test is added or removed.
- **The lease test's comment.** `lease_test.gleam:775-777` becomes:

  ```gleam
    // `DeferredArrivedAfterHeld`, `ArrivalPositionUnoccupied` and
    // `ArrivalPositionsBelowNext`: `status = held and deferred_position !=
    // null`, for one record or, for the second, one record against every
    // other one.
  ```

  The assertion below it, `assert arrivals != []`, does not change.
- **The notes.** Three places of `gleam-double/SPEC-NOTES.md` change, and no other. Each
  answered question in GD13 to GD15 keeps the question as it was asked, in the past
  tense where it described the double, and gains a `**Ruled (date):**` bullet, the form
  item 9 of "What this double raises that no `N`-note holds" already uses (SN:209). A row
  of "Where the two readings agree" keeps its question and adds the answer in its third
  cell, after the notes, as `answered by the specification: <answer>`; GD16 gives the
  table a column of its own for each ruling's date.
  - G11 reads, in full:

  ```markdown
  ### G11: `a != b` in an invariant compares members, not their fields

  - **Ticket:** GD02; the self pair dropped in GD13.
  - **Concerns:** the invariants of the form `for a in X: for b in X: a != b implies …`:
    `UniquePublisherId`, `UniqueConsumerId`, `OnePocketPerKey`, `OneRecordPerKeyPerPocket`,
    `OneActiveLeasePerPocket`, `UniquePocketPosition`, `UniqueRecordPosition`,
    `ArrivalPositionUnoccupied` and `UniqueArrivalPosition`.
  - **The specification says:** `a != b` between two entities of one collection. It does
    not say what makes two entities different.
  - **The double does:**
    - It reads `a != b` as two distinct members of the collection. A Gleam value has no
      identity apart from its fields, and `==` compares fields, so the checker tells two
      members apart by their place in the snapshot's list. Two publishers with equal fields
      still count as two and break `UniquePublisherId`, as the control "UniquePublisherId:
      two publishers with one id" shows. Compared by value they would be one publisher,
      and nothing would break. The test "a pocket or a record repeated in every field is
      still two" shows the same of a pocket and of a record.
    - `ArrivalPositionUnoccupied` ranges over two distinct records, as its `a != b` says.
      A held record whose `deferred_position` equals its own `position` breaks
      `DeferredArrivedAfterHeld` alone: "ArrivalPositionUnoccupied: an arrival position
      where its own record stands breaks DeferredArrivedAfterHeld alone" asserts that one
      name. The control "ArrivalPositionUnoccupied: an arrival position where a record
      stands" breaks it with another record's position.
  - **`N`-note:** agrees with N07.
  - **Question:** was `ArrivalPositionUnoccupied` meant to include `b = a`? It was
    harmless, since `DeferredArrivedAfterHeld` already rules that state out, but it meant
    the two overlapped.
  - **Ruled (2026-11-24):** no, under finding 15 of the Python double. The specification
    gives `ArrivalPositionUnoccupied` `a != b`, and its comment says that a record's
    arrival position against its own position is `DeferredArrivedAfterHeld`'s, so the
    pair is of two records. GD13 made the checker read it over distinct pairs.
  ```

  - Row 15 of "Where the two readings agree" reads:

  ```markdown
  | 15 | Is `ArrivalPositionUnoccupied` meant to range over a record paired with itself? | G11; answered by the specification: no, the pair is of two records (`a != b`) |
  ```

  - G55 reads, in full; only its **Ticket** line and the end of **The specification
    says** change:

  ```markdown
  ### G55: each arrival-position invariant's premise is met in a state the rules reach

  - **Ticket:** GD05; `ArrivalPositionUnoccupied`'s premise restated in GD13.
  - **Concerns:** `DeferredHasArrivalPosition`, `OnlyDeferredHasArrivalPosition`,
    `DeferredArrivedAfterHeld`, `HeldCopiesAgree`, `ArrivalPositionUnoccupied`,
    `UniqueArrivalPosition` and `ArrivalPositionsBelowNext`.
  - **The specification says:** each is an implication whose premise names a held record:
    `held_rank < rank`, `held_rank = rank`, `deferred_position != null` or
    `deferred_position = null`. For `ArrivalPositionUnoccupied` it pairs a held record
    that has a `deferred_position` with any other record, held or not (`a != b`), and for
    `UniqueArrivalPosition` it pairs two distinct held records each with a
    `deferred_position`.
  - **The double does:**
    - GD02's checker holds all seven, and each has a positive control over a snapshot
      built by hand. Before GD05 no state the rules reach met five of the premises,
      since only `DeferBehindHeldVersion` sets `deferred_position`. The premises of
      `OnlyDeferredHasArrivalPosition` and `HeldCopiesAgree` have been met since GD03 by
      every held record with nothing deferred.
    - "the premise of each arrival-position invariant is true in a state the checker sees
      after a deferral" drives S091's setup through the owner, up to the last nack (G49),
      and reads that snapshot's derived sets once, through `inspection.views`. `pk`'s held
      records are `z` and `b`, each held at rank 1 with a newer version at rank 2
      deferred, and `y` and `a`, nacked with nothing deferred. Over them it asserts each
      premise: a held rank below the rank and one equal to it, a `deferred_position` and
      its absence, and two records with one each. It then asserts that `invariants.check`
      names nothing for the snapshot; the apply step had already run the checker over the
      state after the last nack.
    - The test shows each premise met and each conclusion holding there. That a broken
      conclusion is named is the positive controls' work.
  - **`N`-note:** no `N`-note.
  - **Question:** none.
  ```

- **One fact about Gleam is probed**, at step 4, with `just gleam-double`, which builds with
  warnings as errors:

  | Fact | Probe | If it does not hold |
  | --- | --- | --- |
  | An unused private function fails the build | Change the checker to `distinct` and leave `every_pair` in place; the build stops on an unused-function warning | `every_pair` is deleted all the same; the hand-back says the build did not ask for it |

## Non-goals

- No other invariant, rule or check changes. `unique_arrival_position`, `distinct` and the
  registry at `invariants.gleam:96` do not change.
- No test is added or removed, and no other test changes what it asserts.
  "ArrivalPositionUnoccupied: an arrival position where a record stands" does not change.
- G18 (SN:1825-1855) does not change: its "compares an arrival position with a record's
  position" still holds. G55 changes in its **Ticket** line and its premise list only;
  its account of the test that meets each premise does not change, since S091's setup
  holds four held records and so meets the new premise too.
- No other row of "Where the two readings agree", and not the paragraph above the table
  ("add no answer to it", SN:94-98), which GD16 takes with the Findings introduction. Rows
  7, 6 and 8 are GD14's and GD15's.
- No change to `gleam-double/README.md`: its one mention of the invariant, the mapping row
  at R:246, names the function and its file, which do not change.
- Nothing of GD14's (the orders the specification now states, the `impl-choice` labels)
  or GD15's (the closed open questions, the restated guards), and nothing of GD16's (the
  Findings introduction, the "four rulings", PD07's status, the rulings record).
- No change under `docs/`, `tickets/`, `crates/` or `double/`, to `gleam-double/gleam.toml`,
  `gleam-double/manifest.toml` or the `Justfile`.

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Read them with these deltas.

- **Rule 1, the rulings.** Rule 1 names "its four rulings". Since the merge `e92abc1` the
  rulings that bind are the specification as it stands at this ticket's base, plus the
  dated rulings in `double/SPEC-NOTES.md:40-95`; once GD16 lands, the Gleam notes' own
  rulings record. Rule 1's text is not rewritten. The ruling this ticket follows is in
  the specification (M:1078-1089).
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
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD13-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD13-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `findings-<lens>.md` with `Source: last-message` as its first line. A
  runner polls on the process id or on `GD13-<n>/last-<lens>.md`, never the bare file
  name. A run that ends on a usage limit is an incomplete lens, never a clean one: the
  builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 after step 1, before any edit: it reviews this ticket
  and step 1's findings. `<n>` is 2 at step 6, before the commit: it reviews the diff.
- The lenses are conformance and breakage. There is no `design` lens.
- The conformance brief names this ticket's path, its "Decisions fixed in this ticket",
  and `docs/specs/pachinko.allium` for `ArrivalPositionUnoccupied` and
  `DeferredArrivedAfterHeld`.
- `base` is the commit step 1 records. Checkpoint 2 runs before the commit, so its brief
  gives the uncommitted diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/invariants.gleam` | shared, own lines | The checker, `every_pair` deleted, the header sentence |
| `gleam-double/test/invariants_test.gleam` | shared, own lines | The self-pair test's registration, doc comment and assertions |
| `gleam-double/test/lease_test.gleam` | shared, own lines | The comment at :775-777 |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | G11, G55, and row 15 of "Where the two readings agree" |
| `.scratch/gleam-double/GD13-arrival-position-distinct-records.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD13's Status cell |

The counts, at the base. The builder reruns each in step 1.

| What | Count at the base | After | Command |
| --- | --- | --- | --- |
| Pair invariants in the module, and those with `a != b` | 9 and 9 | unchanged | 1 |
| Lines naming `every_pair` under `src/` and `test/` | 2 | 0 | 2 |
| Lines under `invariants.gleam` that say "with itself" | 2 | 0 | 3 |
| Tests tagged `InvariantControl("ArrivalPositionUnoccupied")` | 2 | 1 | 4 |
| Assertions that expect both names | 2 | 0 | 5 |
| `just gleam-double`'s count | 361, `361 tests run, 361 passed` in GD12's hand-back (`.scratch/gleam-double/GD12-id-types.md:1508`); no test file changed since | the same | step 1 |

```sh
# 1
rg -c '^\s+for b in ' docs/specs/pachinko.allium
rg -n -A1 '^\s+for b in ' docs/specs/pachinko.allium | rg -c 'a != b'
# 2
rg -n 'every_pair' gleam-double/src gleam-double/test
# 3
rg -n 'with itself' gleam-double/src/pachinko_double/invariants.gleam
# 4
rg -n 'InvariantControl\("ArrivalPositionUnoccupied"\)' gleam-double/test
# 5
rg -n '== \["DeferredArrivedAfterHeld", "ArrivalPositionUnoccupied"\]' gleam-double/test
```

## Steps

Each red step quotes the failing test's name and its message verbatim, headed by the full
commit id and "with uncommitted changes". Evidence goes under `ai_tmp/gd/GD13/`.

1. **Baseline and plan.** Record the base's full commit id. If `.pixi/`, `.tools/` or
   `gleam-double/build/packages/` is missing, run `just initialize` and
   `just gleam-double-deps` (network, authorised by this step). Run `just check` and
   `just gleam-double` on the untouched worktree and quote each one's last line, and the
   line `N tests run, N passed`, headed by the commit; `N` is this ticket's baseline count.
   Rerun the five commands of "Files touched" and save what they print. Confirm that
   `invariants_test.gleam`'s `base()` puts `deferred` at 3, `acked` at 4 and the queued
   pocket's `waiting` at 7.
2. **Checkpoint 1** (Sol, conformance and breakage) on the plan: this ticket and step 1's
   findings. Triage and apply as §14 and GD07's deltas say, before any edit.
3. **Red: the self-pair test.** Change the registration and the function as "Decisions
   fixed" gives them. Run `just gleam-double-format`, then `just gleam-double`. Exactly one
   test fails, "ArrivalPositionUnoccupied: an arrival position where its own record
   stands breaks DeferredArrivedAfterHeld alone", on its first assertion, since the base's
   checker names both invariants. The run prints `N tests run, N-1 passed` and
   `coverage faults: 0`: `ArrivalPositionUnoccupied` is still controlled by the other test,
   and `DeferredArrivedAfterHeld` by its own. Quote the failure and the two lines.
4. **Green: the checker.** Change `arrival_position_unoccupied` as "Decisions fixed" gives
   it, leaving `every_pair` in place, and run `just gleam-double`: this is the probe.
   Quote what the build says. Then delete `every_pair` and its doc comment, and the
   header sentence at :17-18. Run `just gleam-double-format` and `just gleam-double`. It
   passes with `N tests run, N passed` and `coverage faults: 0`. Quote both lines.
5. **Words.** Change the comment at `lease_test.gleam:775-777`, and G11, G55 and row 15
   of `gleam-double/SPEC-NOTES.md`, as "Decisions fixed" gives them. Run
   `just gleam-double` and `just check-docs`.
6. **Checkpoint 2** (Sol, conformance and breakage) on the uncommitted diff. Questions
   for it:
   - Does the checker read M:1087 exactly, and does any check under `invariants.gleam`
     still pair a member with itself?
   - Is `every_pair` gone, and does the header still describe a form no expression holds?
   - Does the self-pair test fail against the base's checker and pass against the new
     one, and is the invariant still controlled by a test with two distinct records?
   - Did any other test change what it asserts, or did the test count move?
   - Do G11, G55 and row 15 read as "Decisions fixed" gives them, and did any other
     sentence of the notes change?
   - Could a probe in Verification print nothing while its claim is false?
7. **Commit and hand back.** Commit the work on `branch:`. Rerun Verification at that
   commit and quote it, headed by the full commit id. Set `status: done` here and in
   `.scratch/gleam-double/README.md`, write the hand-back notes, and commit them as the
   record. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- `arrival_position_unoccupied` quotes M:1086-1088 with `a != b` and ranges through
  `distinct`. `every_pair` is gone from `gleam-double/src/` and `gleam-double/test/`, and
  no line of `invariants.gleam` says "with itself".
- The self-pair test is named, tagged and asserts as "Decisions fixed" gives it; step 3
  quotes it red against the base's checker, and step 4 green.
- Exactly one test is tagged `InvariantControl("ArrivalPositionUnoccupied")`, and no test
  expects `["DeferredArrivedAfterHeld", "ArrivalPositionUnoccupied"]`.
- `just gleam-double` exits 0 with `coverage faults: 0`, and its count is step 1's.
- G11, G55 and row 15 read as "Decisions fixed" gives them, and no other line of
  `gleam-double/SPEC-NOTES.md` changes, removed or added.
- Under `gleam-double/`, the diff from the base touches exactly the four files of
  "Files touched" there.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as one `sh` script from the repository root; `set -eu` stops it at the first command
that fails. Set `base` (step 1's commit) and `count` (step 1's test count) before it
runs. Every command whose failure matters runs alone in an assignment or last in its
pipeline, and only `printf` feeds a pipe. Each probe that passes by printing nothing
follows a positive control that shows its pattern finds what it must.

```sh
set -eu
git cat-file -e "$base^{commit}"
test "$count" -gt 0
git rev-parse HEAD
inv=gleam-double/src/pachinko_double/invariants.gleam
tests=gleam-double/test/invariants_test.gleam
notes=gleam-double/SPEC-NOTES.md

# The run passes with the baseline's count and no coverage fault. The control
# takes the exact line and neither a failed run nor a longer count.
out=$(just gleam-double)
probe=$(printf '%s tests run, %s passed\n%s tests run, 1 passed\n1%s tests run, 1%s passed\n' "$count" "$count" "$count" "$count" "$count" | rg -c "^$count tests run, $count passed\$")
test "$probe" -eq 1
ran=$(printf '%s\n' "$out" | rg -c "^$count tests run, $count passed\$")
test "$ran" -eq 1
clean=$(printf '%s\n' "$out" | rg -c '^coverage faults: 0$')
test "$clean" -eq 1

# The checker quotes the expression with a != b and ranges through distinct.
# The control holds the new text once and the base's not at all.
pattern='//     a != b and a\.status = held and a\.deferred_position != null\n//         implies a\.deferred_position != b\.position\nfn arrival_position_unoccupied\(snapshot: Snapshot, _views: Views\) -> Bool \{\n  use a, b <- distinct\(snapshot\.records\)\n'
probe=$(printf '//     a != b and a.status = held and a.deferred_position != null\n//         implies a.deferred_position != b.position\nfn arrival_position_unoccupied(snapshot: Snapshot, _views: Views) -> Bool {\n  use a, b <- distinct(snapshot.records)\n' | rg -U -c "$pattern")
test "$probe" -eq 1
old=$(git show "$base:$inv")
if printf '%s\n' "$old" | rg -U -q "$pattern"; then exit 1; else test "$?" -eq 1; fi
found=$(rg -U -c "$pattern" "$inv")
test "$found" -eq 1

# every_pair and "with itself" are gone. Each control is the base's text.
probe=$(printf '%s\n' "$old" | rg -c 'every_pair')
test "$probe" -eq 2
probe=$(printf '%s\n' "$old" | rg -c 'with itself')
test "$probe" -eq 2
if rg -n 'every_pair' gleam-double/src gleam-double/test; then exit 1; else test "$?" -eq 1; fi
if rg -n 'with itself' "$inv"; then exit 1; else test "$?" -eq 1; fi

# One test controls ArrivalPositionUnoccupied, and none expects both names.
# Each control is the base's test file, which holds two of each.
oldt=$(git show "$base:$tests")
control='InvariantControl\("ArrivalPositionUnoccupied"\)'
both='== \["DeferredArrivedAfterHeld", "ArrivalPositionUnoccupied"\]'
probe=$(printf '%s\n' "$oldt" | rg -c "$control")
test "$probe" -eq 2
probe=$(printf '%s\n' "$oldt" | rg -c "$both")
test "$probe" -eq 2
tagged=$(rg -c "$control" gleam-double/test)
test "$tagged" = "$tests:1"
if rg -n "$both" gleam-double/test; then exit 1; else test "$?" -eq 1; fi
# ... and the self-pair test is registered with one tag and asserts one name
# twice. The control holds the registration as fixed, and the base's.
reg='      "ArrivalPositionUnoccupied: an arrival position where its own record stands breaks DeferredArrivedAfterHeld alone",\n      \[InvariantControl\("DeferredArrivedAfterHeld"\)\],\n      arrival_position_its_own,\n'
probe=$(printf '      "ArrivalPositionUnoccupied: an arrival position where its own record stands breaks DeferredArrivedAfterHeld alone",\n      [InvariantControl("DeferredArrivedAfterHeld")],\n      arrival_position_its_own,\n      "ArrivalPositionUnoccupied: an arrival position where its own record stands",\n      [\n' | rg -U -c "$reg")
test "$probe" -eq 1
found=$(rg -U -c "$reg" "$tests")
test "$found" -eq 1
one='arrival_at\(RecordKey\("(deferred|acked)"\), [34]\)\)\n    == \["DeferredArrivedAfterHeld"\]\n'
probe=$(printf '  assert invariants.check(arrival_at(RecordKey("deferred"), 3))\n    == ["DeferredArrivedAfterHeld"]\n  assert invariants.check(arrival_at(RecordKey("acked"), 4))\n    == ["DeferredArrivedAfterHeld", "ArrivalPositionUnoccupied"]\n' | rg -U -c "$one")
test "$probe" -eq 1
found=$(rg -U -c "$one" "$tests")
test "$found" -eq 2

# The lease test's comment says "every other one". The control is the base's.
oldl=$(git show "$base:gleam-double/test/lease_test.gleam")
probe=$(printf '%s\n' "$oldl" | rg -c -F 'one record against every one')
test "$probe" -eq 1
if rg -n -F 'one record against every one' gleam-double/test/lease_test.gleam; then exit 1; else test "$?" -eq 1; fi
found=$(rg -U -c 'one record against every\n\s*// other one\.' gleam-double/test/lease_test.gleam)
test "$found" -eq 1

# G11, row 15 and G55 read word for word as "Decisions fixed" gives them. `fixed`
# reads this ticket's `markdown` blocks indented by two spaces, then, after a
# marker line, the notes, and prints how many blocks it read and how many of
# them the notes hold as a run of whole lines. The control's notes hold its
# first block, and its second with one word changed and then as given.
fixed='
/^=== the notes$/ { notes = 1; next }
!notes && /^  ```markdown$/ { b++; inb = 1; next }
!notes && inb && /^  ```$/ { inb = 0; next }
!notes && inb { blk[b] = blk[b] substr($0, 3) "\n"; next }
notes { text = text $0 "\n" }
END { for (i = 1; i <= b; i++) if (index("\n" text, "\n" blk[i])) f++; print b + 0, f + 0 }'
for last in 't 2 1' 'u 2 2'; do
  probe=$(printf '%s\n' '  ```markdown' '  ### G11: x' '' '  - y' '  ```' '  ```gleam' '  z' '  ```' '  ```markdown' '  | 15 | v |' '  u' '  ```' '=== the notes' '### G10: a' '### G11: x' '' '- y' '' '| 15 | v |' "${last%% *}" | awk "$fixed")
  test "$probe" = "${last#* }"
done
ticket=$(cat .scratch/gleam-double/GD13-arrival-position-distinct-records.md)
text=$(cat "$notes")
probe=$(printf '%s\n=== the notes\n%s\n' "$ticket" "$text" | awk "$fixed")
test "$probe" = "3 3"
# ... and the base's G11 text is gone. The control is the base's notes.
oldn=$(git show "$base:$notes")
for phrase in 'which has no `a != b`' 'ranges over every pair, a record paired with itself'; do
  probe=$(printf '%s\n' "$oldn" | rg -c -F "$phrase")
  test "$probe" -eq 1
  if rg -n -F "$phrase" "$notes"; then exit 1; else test "$?" -eq 1; fi
done
# ... and nothing else in the notes changed, removed or added: with G11, G55
# and row 15 cut from each, the base's notes and the tree's are the same
# text. `strip` drops a G11 or G55 heading and every line to the next heading
# of level 2 or 3, and the one row 15. Row 15 and each heading are there once
# in both. The control keeps an in-scope change and refuses a deletion
# outside, both one before and one after the cut sections.
for f in "$oldn" "$text"; do
  n=$(printf '%s\n' "$f" | rg -c '^\| 15 \| ')
  test "$n" -eq 1
  n=$(printf '%s\n' "$f" | rg -c '^### G(11|55): ')
  test "$n" -eq 2
done
strip='/^### G(11|55): / {skip = 1; next} skip && /^###? / {skip = 0} skip {next} /^\| 15 \| / {next} {print}'
probe=$(printf '%s\n' '| 15 | q |' '### G10: a' 'x' '### G11: b' 'y' '### G55: c' 'u' '## d' 'z' | awk "$strip")
want=$(printf '%s\n' '| 15 | r |' '### G10: a' 'x' '### G11: b' 'w' 'v' '### G55: c' '## d' 'z' | awk "$strip")
test "$probe" = "$want"
for gone in 'x' 'z'; do
  cut=$(printf '%s\n' '| 15 | q |' '### G10: a' 'x' '### G11: b' 'y' '### G55: c' 'u' '## d' 'z' | rg -v -x -F "$gone")
  cut=$(printf '%s\n' "$cut" | awk "$strip")
  test "$probe" != "$cut"
done
before=$(printf '%s\n' "$oldn" | awk "$strip")
after=$(printf '%s\n' "$text" | awk "$strip")
test "$before" = "$after"

# The files changed under gleam-double/ are exactly the four. The control:
# the same command names a file that did change.
seen=$(git diff --name-only "$base" -- "$inv")
test "$seen" = "$inv"
names=$(git diff --name-only "$base" -- gleam-double)
sorted=$(printf '%s\n' "$names" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "gleam-double/SPEC-NOTES.md $inv gleam-double/test/invariants_test.gleam gleam-double/test/lease_test.gleam "

dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
just check
status=$(git status --short)
test -z "$status"
```

The notes' scope probe compares the base's notes with the tree's, each with G11, G55 and
row 15 cut, so a line removed outside them fails it as surely as one added or changed;
a probe that read only the new side of the diff's hunk headers would miss a pure
deletion. `fixed` holds G11 and G55 word for word, so the cut hides nothing. The builder
runs each control first, and corrects a pattern, saying so under Departures, if one does
not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- **The paragraph above the agreement table.** SN:94-98 says the agreeing notes "add no
  answer" to their `N`-note's question. After GD13 to GD15 several rows carry a ruling.
  The notes still add no answer of their own, so the sentence is not false, but GD16,
  which rewrites the Findings introduction, should read it.
