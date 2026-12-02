---
id: GD15
title: "Gleam double: closed open questions 3, 4, 5 and 7, and the restated guards"
status: todo
depends_on: []
parallel_with: []
branch: build-gleam-double
estimated_size: M
---

# GD15: Gleam double: closed open questions 3, 4, 5 and 7, and the restated guards

## Context

The facts below are those of commit `bd48a536095c8b0feee61317d51b627a3bee37d7`, which
holds GD12 and the merge of `build-python-double` at `e92abc1`. The specification has not
changed since that merge. "M:n" is a line of `docs/specs/pachinko.allium` and "SN:n" of
`gleam-double/SPEC-NOTES.md`, each at that commit.

The merge brought three kinds of ruling that change only the module's words, and the
Gleam double still describes the questions as open.

**Open questions 3, 4, 5 and 7 are closed** (2026-11-23 and 2026-11-24). The module's
closing comment records each (M:1265-1278), and `rg -c '^open question' docs/specs/pachinko.allium`
prints 2: questions 2 and 6 remain (M:1279-1280).

| Question | Closed by | Where |
| --- | --- | --- |
| 3, capacity | No publish refused for capacity and no Record bounded; space reclaimed from superseded records first, oldest `shed_at` first, then dead letters, oldest `nacked_at` first | `NeverRefusedForCapacity` (M:1116-1124), Excludes (M:23-25) |
| 4, worker pools and priority | Separate deployments; a pocket carries neither | Excludes (M:28-30) |
| 5, adaptive `lease_ttl` | One fixed value, never derived from observed durations | The Config comment (M:287-291) |
| 7, reviving a parked pocket | Only a publish; no operator action, no cooldown, and time alone leaves it parked | Above `ReviveIdlePocket` (M:456-460) |

The catalog followed: S026 is tagged `edge` (`docs/reference/testing.md:220`), and
`:188-189` says the `oq:N` tag is one "which no row carries today". Questions 2 and 6 are
ruled too, in `tickets/T39-decide-q2-q6.md` (`status: todo`; T39:25-31), and land there,
not here.

**Finding 6 of the Python double is ruled for pull and release** (2026-11-24). Each
`requires` on the pocket's status in those rules is kept, with a comment that it restates
and cannot fail: `PullWithinLease`'s "Restates UnleasedHasNoActiveLease: an active lease's
pocket is leased, so this cannot fail in a state the invariants hold in." (M:516-517),
`PullClaimsFrontPocket`'s "Restates the selection: pocket is one of the queued pockets, so
this cannot fail." (M:533-534), `ReleaseRequeuesPocket`'s as `PullWithinLease`'s
(M:673-674), and `ReleaseIdlesEmptyPocket`'s "Restates UnleasedHasNoActiveLease, as in
ReleaseRequeuesPocket." (M:697). The expiry rules (M:726-792) got no such comment, and
`tickets/T42-clock-model.md` carries them.

**Finding 8 is ruled** (2026-11-24): the comment above `entity SupersededRecord` says
"shed_at is the time the version was shed, and it does not order a key's versions ...
rank orders a key's versions." (M:225-228).

What in the Gleam double still reads the old way:

- `gleam-double/test/parking_test.gleam:89` names S026's test "only a publish revives a
  parked pocket (oq:7)", and its doc comment (:415-418) says "as the rules stand. An
  operator action or a cooldown would be a new rule."
- `gleam-double/src/pachinko_double/internal/publish.gleam:319-323`, `ReviveParkedPocket`'s
  doc comment, says "nothing else revives a parked one, as the rules stand (open question
  7)."
- Neither pull row's comment in `gleam-double/src/pachinko_double/internal/pull.gleam`
  says why its status check cannot fail: `PullWithinLease`'s doc comment (:109-112) does
  not name `UnleasedHasNoActiveLease`, and `PullClaimsFrontPocket`'s (:149-153) does not
  say that `front` picks from `free`. The table's comment (:35-37) says only that exactly
  one guard holds. The release table's comment already gives its reason
  (`internal/settle.gleam:339-344`: "the pocket of an active lease is leased").
- In the notes: "Open questions left untouched" (SN:334-360) calls all six of questions 2
  to 7 open and quotes each, and says the catalog has one `oq:N` row; the sentence above
  "Where the second reading departs" says G65 agrees with N36, "which is open question 7"
  (SN:119-120); rows 6 and 8 of "Where the two readings agree" (SN:107, :109) list their
  questions as open; G23 (SN:782-830), G39 (SN:1138-1165), G42 (SN:2130-2155), G50
  (SN:1248-1284) and G65 (SN:1645-1669) ask what the rulings answer; item 7 of "What this
  double raises that no `N`-note holds" asks G42's question (SN:194-196).
- The notes contradict themselves on the expiry guards. Item 7 of "What the actor showed
  about the serialized stream" calls them "the expiry rules' restated guards" (SN:329-331),
  and G61 says "their restated guards hold" (SN:1573), while G61's question asks whether
  they are guards or restatements (SN:1589-1591). The module does not say, and T42 has
  not ruled, so G61's question stands and the two phrases go.

**Run order.** GD13, GD14 and GD15 each change `gleam-double/SPEC-NOTES.md`, its table
"Where the two readings agree" among them, and GD14 and GD15 both change
`gleam-double/test/parking_test.gleam`. None needs another's result, so each has
`depends_on: []`, but the series has one worktree and one writer at a time, so they run
GD13, then GD14, then GD15. GD15 runs last: its line numbers are the base's, and step 1
re-anchors each by the quoted text, since GD13 and GD14 move the notes' lines.

## Goal

No test, comment or note of the Gleam double treats open question 3, 4, 5 or 7 as open,
and none says S026 carries `oq:7`. Each pull row says why its status check cannot fail.
The notes record the rulings on findings 6 and 8 where they asked them, and no longer call
the expiry rules' guards restatements. Nothing the double does changes.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules (0) | none |
| Scenarios (0) | none; S026's test is renamed |

## Decisions fixed in this ticket

- **The code's and the tests' texts.** Each becomes the text below, and nothing else in
  its comment changes. The lines are the base's; step 1 re-anchors each by its first line.
  - `gleam-double/test/parking_test.gleam:88-92` becomes:

  ```gleam
      Test(
        "only a publish revives a parked pocket",
        [Scenario("S026")],
        only_a_publish_revives,
      ),
  ```

  - `gleam-double/test/parking_test.gleam:415-418` becomes:

  ```gleam
  /// Only a publish revives a parked pocket: no operator action and no
  /// cooldown revives one, and time alone leaves it parked, as the comment
  /// above `ReviveIdlePocket` says, closing open question 7 (spec notes G65
  /// and N36). Time, ticks, and another pocket's lease, publish and release
  /// leave `a` parked with its count.
  ```

  - `gleam-double/src/pachinko_double/internal/publish.gleam:319-323` becomes:

  ```gleam
  /// `ReviveParkedPocket`. A publish added or raised a record in a parked
  /// pocket: the pocket is queued again as an idle one is, at a fresh
  /// position at the back, with its count of consecutive expiries reset. Only
  /// a publish touches a pocket, so nothing else revives a parked one: no
  /// operator action, no cooldown and not time alone, as the comment above
  /// `ReviveIdlePocket` says.
  ```

  - `gleam-double/src/pachinko_double/internal/pull.gleam:109-112` becomes:

  ```gleam
  /// `PullWithinLease`. A consumer that holds a lease pulls from that
  /// lease's pocket and from no other. The lease is extended to `now` plus
  /// `lease_ttl` whatever the batch holds, an empty batch included, and its
  /// `granted_at` stays. Its `requires: pocket.status = leased` restates
  /// `UnleasedHasNoActiveLease`: an active lease's pocket is leased, so the
  /// guard's status check cannot fail in a state the invariants hold in.
  ```

  - `gleam-double/src/pachinko_double/internal/pull.gleam:149-153` becomes:

  ```gleam
  /// `PullClaimsFrontPocket`. A consumer with no active lease claims the
  /// queued pocket with the smallest position: a new lease, granted now, and
  /// the pocket leased. It does so whatever the batch holds, an empty batch
  /// included. It is the one rule that creates a lease, so the one that asks
  /// for a lease id. Its `requires: pocket.status = queued` restates the
  /// selection: `front` picks from `free`, the queued pockets, so the guard's
  /// status check cannot fail.
  ```

  The reason goes in each row's doc comment, where the row's rule is described, and not
  in a `//` line inside the guard's `case`, where `gleam format` would decide its place.
  The guards themselves, `pocket.status == PocketLeased` (:119) and
  `pocket.status == PocketQueued` (:162), stay: the specification keeps both `requires`,
  and dispatch still evaluates every guard. The table's comment (:35-37) and the release
  table's (`internal/settle.gleam:339-344`) do not change.
- **S026's test is renamed, not changed.** The coverage check matches the tag, not the
  name (`gleam-double/test/support/coverage.gleam:97-121`), so the rename credits S026 as
  before. **The test count does not change.**
- **The notes.** Each answered question keeps the question as it was asked and gains a
  `**Ruled (date):**` bullet, the form item 9 already uses (SN:209), as GD13 and GD14 do;
  G42's, answered in part, gains `**Ruled in part (date):**`. A row of "Where the two
  readings agree" keeps its question and adds the answer in its third cell as
  `answered by the specification: <answer>`; GD16 adds the date in a column of its own. Each block below is a run of whole lines of
  `gleam-double/SPEC-NOTES.md` after the change.
  - The sentence above "Where the second reading departs" (SN:118-120):

  ```markdown
  G07 and G09 agree with N02 and N06, which leave no question of their own; G14's reading
  is N08's, and it departs in the means (below). G65 agrees with N36, which asked open
  question 7; the maintainer closed it on 2026-11-23 (below).
  ```

  - Row 6 of "Where the two readings agree" (SN:107):

  ```markdown
  | 6 | Is a `requires` that restates an invariant a guard in its own right? | G23, G39 and G61; answered by the specification for pull and release: each such `requires` is a restatement, kept, that cannot fail (G23, G39); not for the expiry rules (G61) |
  ```

  - Row 8 (SN:109):

  ```markdown
  | 8 | Should a reader be told that `shed_at` does not order a key's versions? | G50; answered by the specification: yes, `shed_at` does not order a key's versions and `rank` does |
  ```

  - Item 7 of "What this double raises that no `N`-note holds", its G42 question
    (SN:194-196):

  ```markdown
     `ReleaseIdlesEmptyPocket` say that a pocket with no record idles too (G41)? The
     release rules' `requires: pocket.status = leased` is now commented as a restatement
     that cannot fail; should the mark rules, which say nothing of it, say the same (G42)?
     Should the two dead-letter rules state
  ```

  - Item 7 of "What the actor showed about the serialized stream", its finding-6 bullet
    (SN:329-331), resolved in G61's favour:

  ```markdown
     - Finding 6 is answered for pull and release: the specification now says that their
       `requires` on the pocket's status restate an invariant or the selection and cannot
       fail (G23, G39). For the expiry rules it is unchanged. Through the owner their
       guards still cannot fail, because a tick offers only what is due and applies each
       lapse in the outcome that found it due; whether they are guards or restatements is
       not ruled (G61).
  ```

  - "Open questions left untouched" (SN:334-360), in full, under its heading, which does
    not change:

  ```markdown
  ### Open questions left untouched

  The specification has two open questions left, numbered 2 and 6 as its own comment
  numbers them. No note answers either, and the double adds no rule for either:

  - Question 2: "Who reads the superseded and dead-letter queues, and what can they do: an
    operator listing, a replay action back into the pocket, or a consumable stream under
    the lease model? The answer also fixes what an entry must carry; reason and nacked_by
    are kept on that assumption."
  - Question 6: "Should a newly created pocket be able to jump to the front of the queue,
    opt-in, for fast first service?"

  The maintainer has ruled on both, on 2026-11-23 and 2026-11-24, and
  `tickets/T39-decide-q2-q6.md` lands the rulings in the specification with their code.
  Until it lands, both lines stay in the module, and the double answers neither.

  The maintainer closed the other four on 2026-11-23 and 2026-11-24, and the module's
  closing comment records each. None needed a change here:

  - Question 3, capacity: no publish is refused for capacity and no record is bounded
    (`NeverRefusedForCapacity` and the module's Excludes). The double bounds nothing, so
    it never reclaims space.
  - Question 4, routing by worker pool or priority: pools and classes run as separate
    deployments (Excludes). A pocket here carries neither.
  - Question 5, an adaptive lease TTL: `lease_ttl` is one fixed config value, never
    derived from observed lease durations (the Config comment). The double reads it from
    its settings.
  - Question 7, reviving a parked pocket: only a publish revives one (the comment above
    `ReviveIdlePocket`), as the double already did (G65).

  The catalog has no `oq:N` row. S026, which carried `oq:7`, is tagged `edge`
  (`docs/reference/testing.md`), and its port, "only a publish revives a parked pocket",
  ports the rule as the specification now states it.
  ```

  - G23: a bullet of "The specification says" after `PullClaimsFrontPocket`'s (SN:796-797):

  ```markdown
    - `PullClaimsFrontPocket` also has `let pocket = min_by(free, p => p.position)` and
      `requires: pocket.status = queued`.
    - Above each of those two `requires` a comment says it restates: `PullWithinLease`'s
      "Restates UnleasedHasNoActiveLease: an active lease's pocket is leased, so this
      cannot fail in a state the invariants hold in.", and `PullClaimsFrontPocket`'s
      "Restates the selection: pocket is one of the queued pockets, so this cannot fail."
  ```

  - G23: a bullet of "The double does" after the one that ends "`PullRefused`." (SN:810-811):

  ```markdown
      holds in every state the rules reach, and no pull through the owner meets
      `PullRefused`.
    - Both guards are still evaluated, and the doc comment of each row in
      `internal/pull.gleam` says what its `requires` restates and why it cannot fail.
  ```

  - G23: its question, and the ruling (SN:828-830):

  ```markdown
  - **Question:** N14's. Are the two `requires` meant as guards, or as restatements of what
    the invariants already give? If restatements, the specification could say so, or drop
    them.
  - **Ruled (2026-11-24):** restatements, kept, under finding 6 of the Python double. A
    comment above each names what it restates, `UnleasedHasNoActiveLease` or the
    selection, and says it cannot fail. `PullRefused` stays the table's answer for a state
    that breaks the invariants, and the test that builds those states stays.
  ```

  - G39: the end of "The specification says" (SN:1146-1147):

  ```markdown
    `pocket.records.count = pocket.ending_records.count` cover every pocket, since the
    ending records are some of its records. Above `requires: pocket.status = leased` in
    each, a comment says it restates `UnleasedHasNoActiveLease` and cannot fail in a
    state the invariants hold in.
  ```

  - G39: its question, and the ruling (SN:1164-1165):

  ```markdown
  - **Question:** N26's, as G23's for a pull. Is `requires: pocket.status = leased` a guard,
    or a restatement of `UnleasedHasNoActiveLease`?
  - **Ruled (2026-11-24):** a restatement, kept, under finding 6 of the Python double. A
    comment above the `requires` in each release rule says it restates
    `UnleasedHasNoActiveLease` and cannot fail in a state the invariants hold in.
    `ReleaseRefused` stays the table's answer past fencing for a state that breaks the
    invariant, and the test that builds those states stays.
  ```

  - G42: its question, and the ruling in part (SN:2153-2155):

  ```markdown
  - **Question:** are the release rules' `requires: pocket.status = leased` and the mark
    rules' silence meant to differ? Either the mark rules could state it, or the release
    rules could drop it as a restatement of the invariant (G39).
  - **Ruled in part (2026-11-24):** the release rules keep their `requires`, and a comment
    above each says it restates `UnleasedHasNoActiveLease` and cannot fail (G39). The mark
    rules are unchanged, so whether they should state it too is still open.
  ```

  - G50: a bullet of "The specification says" after its second (SN:1259-1260):

  ```markdown
      rules that create an entry stamp it from that, not from their own now", and "a
      superseded record made here has shed_at at the lease's end".
    - The comment above `entity SupersededRecord`: "shed_at is the time the version was
      shed, and it does not order a key's versions: a held version is shed at its lease's
      end, after versions published later were shed, and a stale publish is shed as it
      arrives. rank orders a key's versions."
  ```

  - G50: its question, and the ruling (SN:1280-1284):

  ```markdown
  - **Question:** none on the stamps, which the rules state. N30's consequence stands: for
    a held key, `shed_at` need not order its superseded versions by rank. A deferred
    version is shed at its publish, and the held version, the lowest rank, only when the
    lease ends, later. Should a reader of the superseded queue be told that `shed_at` does
    not order a key's versions?
  - **Ruled (2026-11-24):** yes, under finding 8 of the Python double. The comment above
    `entity SupersededRecord` says that `shed_at` does not order a key's versions and that
    `rank` does. The double already stamped as the rules state, and nothing in it changes.
  ```

  - G61: one line (SN:1573) drops "restated":

  ```markdown
      the expiry rules read the state the tick filtered, and their guards hold.
  ```

  - G65, in full:

  ```markdown
  ### G65: only a publish revives a parked pocket

  - **Ticket:** GD06; open question 7's closure recorded in GD15.
  - **Concerns:** `ReviveParkedPocket`; open question 7, "Can anything other than a
    publish revive a parked pocket, such as an operator action or a cooldown?", which the
    comment above `ReviveIdlePocket` closed on 2026-11-23; the comment above
    `PublishNewKey`; and scenarios S024, S025, S026, S034, S062 and S092.
  - **The specification says:** `ReviveParkedPocket` answers `PocketTouched`, which only
    `PublishNewKey`, `Supersede` and `DeferBehindHeldVersion` emit. A stale publish and a
    publish at the stored rank emit nothing. The comment above `ReviveIdlePocket`: "Only a
    publish revives a parked pocket ... No operator action and no cooldown revives one,
    and time alone leaves it parked."
  - **The double does:**
    - `ReviveParkedPocket` is the second row of the `PocketTouched` table, beside
      `ReviveIdlePocket`; the two share one helper and differ in the status they require.
      Nothing but those three Publish rules emits `PocketTouched`.
    - S062's and S024's ports revive a parked pocket by a new key and by a supersede.
      S025's and S092's show that a refused equal-rank publish and a stale publish leave
      it parked with its count. S034's shows a parked pocket never claimed.
    - S026's port, "only a publish revives a parked pocket", ports that rule. Ticks at
      1,000 ms and at 1,000,000 ms, and another pocket's lease, publish and release, leave
      `a` parked with its count of 3. Until GD15 its name and its comment carried `oq:7`,
      the catalog's tag for the row then; the catalog now tags it `edge`.
    - "ReviveParkedPocket changes exactly what it ensures and reads no clock" compares the
      complete state.
    - The double adds no cooldown and no operator action, as the comment says.
  - **`N`-note:** agrees with N36.
  - **Question:** open question 7 itself. If anything else may revive a parked pocket, it
    needs a rule, and S026 changes with it.
  - **Ruled (2026-11-23):** nothing else revives one. The maintainer closed open question
    7: only a publish revives a parked pocket, with no operator action and no cooldown.
    The double already did this, and S026's port asserts what it did.
  ```

## Non-goals

- No behaviour change: no line of code under `gleam-double/src/` or `gleam-double/test/`
  changes but S026's test name. The test count does not change. Both pull guards and the
  release guard stay evaluated; `PullRefused`, `ReleaseRefused` and their hand-built tests
  stay.
- The expiry rules' guards are not called restatements anywhere, and G61's question stays
  as it is: T42 has not ruled on them. `internal/expiry.gleam` does not change.
- The double adds nothing for questions 2 and 6. G64 and G19's quotes of question 2 and
  the Excludes line stay; GD22 follows T39.
- **GD16's, by quoted sentence**, none of which this ticket touches: the Findings
  introduction, "None of them has been applied to the specification, and none answers one
  of its open questions." (SN:38-41); "the maintainer's four rulings" (SN:4) and the
  rulings table and its "is still todo" (SN:43-55); the PD07 status lines; the paragraph
  above the agreement table, "add no answer to it" (SN:94-98); and G57, G58, G59, G64 and
  G27.
- Nothing of GD13's (G11, G55, row 15) or GD14's (the orders, the `impl-choice` labels,
  G19, G31, G38, G49, row 7, item 4).
- No change under `docs/`, `tickets/`, `crates/` or `double/`, to `gleam-double/README.md`,
  `gleam-double/gleam.toml`, `gleam-double/manifest.toml` or the `Justfile`. The guide
  mentions no open question (`rg -n -i 'open question|oq:' gleam-double/README.md` prints
  nothing).

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Read them with these deltas.

- **Rule 1, the rulings.** Rule 1 names "its four rulings". Since the merge `e92abc1` the
  rulings that bind are the specification as it stands at this ticket's base, plus the
  dated rulings in `double/SPEC-NOTES.md:40-95`; once GD16 lands, the Gleam notes' own
  rulings record. Rule 1's text is not rewritten. The rulings this ticket records are in
  the specification (M:23-30, 225-228, 287-291, 456-460, 516-517, 533-534, 673-674, 697,
  1116-1124, 1265-1280).
- **Rule 1, open questions.** Rule 1 ports an `oq:N` row "as the rules stand" and has its
  test and its note name the question. A question the specification has closed is not
  open: its row is ported as the specification states, and its test and note name the
  ruling. Questions 2 and 6 are still open in the module and are never silently resolved
  (`AGENTS.md`).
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
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD15-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD15-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `findings-<lens>.md` with `Source: last-message` as its first line. A
  runner polls on the process id or on `GD15-<n>/last-<lens>.md`, never the bare file
  name. A run that ends on a usage limit is an incomplete lens, never a clean one: the
  builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 after step 1, before any edit: it reviews this ticket and
  step 1's re-anchored lines. `<n>` is 2 at step 5, before the commit: it reviews the
  diff.
- The lenses are conformance and breakage. There is no `design` lens.
- The conformance brief names this ticket's path, its "Decisions fixed in this ticket",
  `docs/specs/pachinko.allium` for the lines Context cites, and
  `docs/reference/testing.md` for S026's row.
- `base` is the commit step 1 records. Checkpoint 2 runs before the commit, so its brief
  gives the uncommitted diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/test/parking_test.gleam` | shared, own lines | S026's test name and doc comment |
| `gleam-double/src/pachinko_double/internal/publish.gleam` | shared, own lines | `ReviveParkedPocket`'s doc comment |
| `gleam-double/src/pachinko_double/internal/pull.gleam` | shared, own lines | The two rows' doc comments |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | The sixteen runs of "Decisions fixed" |
| `.scratch/gleam-double/GD15-closed-questions-and-restatements.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD15's Status cell |

The counts, at the base. The builder reruns each in step 1, after GD14 has landed.

| What | At the base | After | Command |
| --- | --- | --- | --- |
| The module's open questions | 2 | 2 | 1 |
| Lines under `src/` and `test/` naming `oq:` or "as the rules stand" | 3 | 0 | 2 |
| Lines of the notes naming "restated guard", "six open questions", "(oq:7)", "as the rules stand" or "The question stays open" | 7 | 0 | 3 |
| `just gleam-double`'s count | 361 in GD12's hand-back (`.scratch/gleam-double/GD12-id-types.md:1508`), and step 1's after GD14 | the same | step 1 |

```sh
# 1
rg -c '^open question' docs/specs/pachinko.allium
# 2
rg -n 'oq:|as the rules stand' gleam-double/src gleam-double/test
# 3
rg -n -F -e 'restated guard' -e 'six open questions' -e '(oq:7)' -e 'as the rules stand' -e 'The question stays open' gleam-double/SPEC-NOTES.md
```

## Steps

Evidence goes under `ai_tmp/gd/GD15/`, each record headed by the full commit id and, where
the tree is changed, "with uncommitted changes".

1. **Baseline and plan.** Record the base's full commit id, which holds GD14. If `.pixi/`,
   `.tools/` or `gleam-double/build/packages/` is missing, run `just initialize` and
   `just gleam-double-deps` (network, authorised by this step). Run `just check` and
   `just gleam-double` on the untouched worktree and quote each one's last line, and the
   line `N tests run, N passed`. Rerun the three commands of "Files touched" and save what
   they print. Re-anchor each code text and each notes run by its quoted first line
   (`rg -n -F`), and save the table of base line and current line.
2. **Checkpoint 1** (Sol, conformance and breakage) on the plan: this ticket and step 1's
   table. Triage and apply as §14 and GD07's deltas say, before any edit.
3. **Red, then the code's and the tests' texts.** Run Verification's text probes on the
   untouched tree, past their controls, and quote the first that fails: the code-and-test
   line probe, `rg -n "$pattern" gleam-double/src gleam-double/test`, which prints the
   three `parking_test.gleam` lines naming `oq:` or "as the rules stand" (base :89,
   :415 and :416) and exits the script. Then run `code` and `fixed` alone on the
   untouched tree and quote what each prints: `5 0` and `16 0`, no block yet in its
   file. Then change S026's name and doc comment, `ReviveParkedPocket`'s doc
   comment and the two pull rows' doc comments as "Decisions fixed" gives them. Run
   `just gleam-double-format`, then `just gleam-double`: it passes with step 1's count and
   `coverage faults: 0`. Quote both lines.
4. **The notes.** Change the sixteen runs as "Decisions fixed" gives them. Run
   `just gleam-double` and `just check-docs`.
5. **Checkpoint 2** (Sol, conformance and breakage) on the uncommitted diff. Questions for
   it:
   - Does any text under `gleam-double/` still treat question 3, 4, 5 or 7 as open, or
     say S026 carries `oq:7`?
   - Does any text call the expiry rules' guards restatements, or answer G61's question?
   - Does each pull row's comment give its own reason, and does any guard or test change?
   - Do the notes' runs read as fixed, and did any of GD16's sentences change?
   - Does the "Open questions left untouched" section state questions 2 and 6 and their
     status in T39 without answering either?
   - Could a probe in Verification print nothing while its claim is false?
6. **Commit and hand back.** Commit the work on `branch:`. Rerun Verification at that
   commit and quote it, headed by the full commit id. Set `status: done` here and in
   `.scratch/gleam-double/README.md`, write the hand-back notes, and commit them as the
   record. **Stop** before pushing or opening a pull request: both need authorisation
   (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- The five code texts and the sixteen notes runs read as "Decisions fixed" gives them.
- No line under `gleam-double/src/` or `gleam-double/test/` names `oq:` or "as the rules
  stand", and no line of the notes names "restated guard", "six open questions",
  "(oq:7)", "as the rules stand" or "The question stays open".
- `just gleam-double` exits 0 with `coverage faults: 0` and step 1's count.
- None of GD16's quoted sentences changed.
- Under `gleam-double/`, the diff from the base touches exactly the four files of "Files
  touched" there.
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
notes=gleam-double/SPEC-NOTES.md
ticket=.scratch/gleam-double/GD15-closed-questions-and-restatements.md

out=$(just gleam-double)
ran=$(printf '%s\n' "$out" | rg -c "^$count tests run, $count passed\$")
test "$ran" -eq 1
clean=$(printf '%s\n' "$out" | rg -c '^coverage faults: 0$')
test "$clean" -eq 1

# The module still holds two open questions; nothing here closes one.
open=$(rg -c '^open question' docs/specs/pachinko.allium)
test "$open" -eq 2

# No code or test text treats a closed question as open. The control is the
# base's tree, which holds three such lines.
pattern='oq:|as the rules stand'
old=$(git grep -n -E "$pattern" "$base" -- gleam-double/src gleam-double/test)
n=$(printf '%s\n' "$old" | rg -c "$pattern")
test "$n" -eq 3
if rg -n "$pattern" gleam-double/src gleam-double/test; then exit 1; else test "$?" -eq 1; fi

# No line of the notes keeps a phrase the rulings made false. Each phrase is
# counted in the base's notes first, and must be there.
oldn=$(git show "$base:$notes")
for phrase in 'restated guard' 'six open questions' '(oq:7)' 'as the rules stand' 'The question stays open' 'Question 3: "' 'Question 4: "' 'Question 5: "' 'Question 7: "' 'which is open'; do
  a=$(printf '%s\n' "$oldn" | rg -c -F "$phrase")
  test "$a" -ge 1
  if rg -n -F "$phrase" "$notes"; then exit 1; else test "$?" -eq 1; fi
done

# Every code text this ticket fixes is a run of whole lines in its file, as
# GD14's `code` reads them. The control's ticket names pull_test.gleam's
# first line, once as it is and once changed.
code='
/^  - `gleam-double\/(src|test)\/[a-z_\/]+\.gleam:[0-9]+(-[0-9]+)?` becomes:$/ { f = $2; gsub(/`/, "", f); sub(/:.*/, "", f); want = 1; next }
want && /^  ```gleam$/ { b++; file[b] = f; inb = 1; want = 0; next }
inb && /^  ```$/ { inb = 0; next }
inb { blk[b] = blk[b] substr($0, 3) "\n"; next }
END { for (i = 1; i <= b; i++) { s = ""; while ((getline l < file[i]) > 0) s = s l "\n"; close(file[i]); if (index("\n" s, "\n" blk[i])) f2++ } print b + 0, f2 + 0 }'
probe=$(printf '%s\n' '  - `gleam-double/test/pull_test.gleam:1` becomes:' '' '  ```gleam' "  //// The specification's Pull section." '  ```' '  - `gleam-double/test/pull_test.gleam:1` becomes:' '' '  ```gleam' "  //// The specification's Pull sections." '  ```' | awk "$code")
test "$probe" = "2 1"
probe=$(awk "$code" "$ticket")
test "$probe" = "5 5"

# Every notes run this ticket fixes is a run of whole lines of the notes, as
# GD13's `fixed` reads them. The control's notes hold one block as given and
# the other with one word changed.
fixed='
/^=== the notes$/ { notes = 1; next }
!notes && /^  ```markdown$/ { b++; inb = 1; next }
!notes && inb && /^  ```$/ { inb = 0; next }
!notes && inb { blk[b] = blk[b] substr($0, 3) "\n"; next }
notes { text = text $0 "\n" }
END { for (i = 1; i <= b; i++) if (index("\n" text, "\n" blk[i])) f++; print b + 0, f + 0 }'
probe=$(printf '%s\n' '  ```markdown' '  ### G65: x' '  ```' '  ```markdown' '  | 6 | y |' '  ```' '=== the notes' '### G65: x' '| 6 | z |' | awk "$fixed")
test "$probe" = "2 1"
tk=$(cat "$ticket")
text=$(cat "$notes")
probe=$(printf '%s\n=== the notes\n%s\n' "$tk" "$text" | awk "$fixed")
test "$probe" = "16 16"
# ... G61's question still asks, and the note count is still 68.
rg -q -F 'and `lease.expires_at <= now` guards in their own right, or restatements of what' "$notes"
total=$(rg -c '^### G[0-9]+: ' "$notes")
test "$total" -eq 68
# ... and GD16's sentences are as they were: each is counted in the base's
# notes and in the tree's, and the two counts match and are at least 1.
for s in 'None of them has been applied to the specification, and none answers one of' "with the maintainer's four rulings on the Python double" 'which takes them up, is still' 'add no answer to it'; do
  a=$(printf '%s\n' "$oldn" | rg -c -F "$s")
  b=$(rg -c -F "$s" "$notes")
  test "$a" -ge 1
  test "$a" = "$b"
done

# The files changed under gleam-double/ are exactly the four. The control:
# the same command names a file that did change.
seen=$(git diff --name-only "$base" -- "$notes")
test "$seen" = "$notes"
names=$(git diff --name-only "$base" -- gleam-double)
sorted=$(printf '%s\n' "$names" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ' ')
test "$joined" = "gleam-double/SPEC-NOTES.md gleam-double/src/pachinko_double/internal/publish.gleam gleam-double/src/pachinko_double/internal/pull.gleam gleam-double/test/parking_test.gleam "

dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
just check
status=$(git status --short)
test -z "$status"
```

`code` counts five blocks and `fixed` sixteen. The line probe for `oq:` and "as the rules
stand" finds three lines at the base, all in `parking_test.gleam`: `publish.gleam` splits
"as the rules stand" over two lines, so `code`, which reads its new text whole, is what
holds that file. The phrase probe's `which is open` is the
base's "G65 agrees with N36, which is open question 7"; the builder confirms in step 1
that no other line of the notes holds it, and narrows the phrase, saying so under
Departures, if one does. The builder runs each control first, and corrects a pattern,
saying so under Departures, if one does not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- **The mark rules' silence (G42)** stays a question: the ruling on finding 6 commented
  the release rules' `requires` and left the mark rules as they were.
- **The expiry guards (G61)** stay unruled until T42. When T42 rules, G61, row 6 and the
  finding-6 bullet of "What the actor showed" change with it.
- **"Open questions left untouched"** keeps its heading. Once T39 lands and GD22 follows
  it, the module holds no open question, and the section needs another title or none.
