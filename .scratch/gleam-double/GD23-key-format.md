---
id: GD23
title: "Gleam double: the keys' format, following T48"
status: todo
depends_on: [GD16]
parallel_with: []
branch: build-gleam-double
estimated_size: L
---

# GD23: Gleam double: the keys' format, following T48

## Context

`tickets/T48-key-format.md` lands the maintainer's ruling of 2026-11-25 on the keys,
item 9 of "What this double raises that no `N`-note holds": a pocket key and a record
key each have one format, at least one character, no whitespace, and only the ASCII
lowercase letters `a-z`, the digits `0-9` and the hyphen `-`; an uppercase letter is
refused like any other character outside the set; and no implementation folds case,
trims or normalises a key into the format (T48:31-42). It leaves ten points to the
maintainer at its step 1 (T48:44-102), among them a length cap, the hyphen, how the
module states the format, the refusal's name and place, which triggers are checked,
where the check lives, and S020 with the new rows. The same day's ruling on publisher,
consumer and lease ids is not T48's (T48:41-42): the consumer id is
`.scratch/gleam-double/GD24-consumer-id-uuid.md`'s, following T49.

Unlike T39, T45, T46 and T47, T48 names this double: its step 7, "The Gleam double, if
the base holds it" (T48:553-561), lists the key types or the guard, the refusal in
`refusals.gleam`, S020's port, the new tests, the interface pin, the module comment of
`ids.gleam`, the guide's sentence, item 9, G68 and a row of the rulings table. T48 is
not edited: this ticket is that step, run on the branch that holds the double, and it
follows the specification as T48 lands it.

### The precondition

T48's specification and catalog change must be on `build-gleam-double` before step 2.
T48 branches from `main` (`tickets/CONVENTIONS.md` §11, lines 706-709), and `main`
(`611a86e1bf72cd5db20a68d61ed6dab6efa42fcc`) holds neither `double/` nor `gleam-double/`
(`git ls-tree --name-only main -- double gleam-double` prints nothing at `233ce7b`;
T48:319-320 records the same). So on `main` T48's step 7 is skipped, and the Gleam work
falls to this ticket after a merge the user authorises brings T48's change here. That
merge brings no other behaviour-changing base ticket (T39, T45, T46, T47 or T49); step 1
checks it.

The upstream is open. T48 has `depends_on: [T43]` (T48:5) and stops at its step 1 until
T43's decision gives a form for a named refusal (T48:464-474). At `233ce7b`,
`tickets/T43-caller-contract.md` and `tickets/T48-key-format.md` are both `status: todo`
(`rg -n '^status:' tickets/T43-caller-contract.md tickets/T48-key-format.md`).

### When T48 has already done the Gleam work

If T48 ran on a branch that held this double, it ran its own step 7, and the pull
request that brought it changed files under `gleam-double/`. Step 1 looks for that
(the Gleam probe). If it finds any, this ticket shrinks to checking that change against
"Decisions fixed" and catching the notes up: item 9, G68, a new row of the rulings
record GD16 adds, and the figures. Step 1 stops and tells the user before anything is redone, and
the user's answer, dated, decides what the rest of the steps do.

### What the double does today

Every place is the double at `233ce7b6ddf741a550dcb9e212e7c75d96ddf8da`, with a content
anchor for step 2, since GD13 to GD18 land first, and GD19 to GD22 and GD24 may, and
move lines.

| Place | At `233ce7b` | Anchor |
| --- | --- | --- |
| `ids.gleam`'s module comment: the specification "states no format, so each type here wraps any `String` and checks nothing" | `ids.gleam:1-5` | a1 |
| `PocketKey(String)` and `RecordKey(String)`, open types with a public constructor | `ids.gleam:21-29` | a2 |
| The Publish table and its no-guard answer, `EqualRankRefused` | `internal/publish.gleam:41-60` | a3 |
| The five Publish rows: `publish_into_new_pocket`, `publish_new_key`, `supersede`, `defer_behind_held_version`, `drop_stale_publish` | `internal/publish.gleam:116`, `:156`, `:188`, `:224`, `:274` | a4 |
| The ack and nack tables, whose no-guard answer, `mark_refusal`, gives `LeaseFenced`, `RecordNotHeld` or `MarkConflict` | `internal/settle.gleam:192-`, `:247-`; `mark_refusal` `:171-184` | a5 |
| The refusals, `Refusal` | `refusals.gleam:11-47` | a6 |

The anchors, one `rg` pattern each:

```text
a1: ^//// The ids and keys a caller names
a2: pub type (PocketKey|RecordKey) \{
a3: pub fn publish\(\) -> Table
a4: ^fn (publish_into_new_pocket|publish_new_key|supersede|defer_behind_held_version|drop_stale_publish)\(
a5: pub fn (ack|nack)\(\) -> Table|^fn mark_refusal\(
a6: pub type Refusal
```

All under `gleam-double/src/pachinko_double/`. The tests, under `gleam-double/test/`:

| Place | At `233ce7b` | Anchor |
| --- | --- | --- |
| S020, "payload bytes and keys round-trip unchanged": the registration, and the body, whose keys hold accented, CJK and astral characters and a NUL | `publish_test.gleam:111-115`; body `:510-`, keys `:516-517` | a7 |
| The refusals' vocabulary pin | `interface_test.gleam:1067-1083` | a8 |
| `id_types()` and `ids_vocabulary()`, "the five id types, each with one constructor of its own name" | `interface_test.gleam:1108-1124` | a9 |
| `string_list()`'s `ids` row, `"PocketKey(String)"` and `"RecordKey(String)"` among the five; its total, 32; and the header's claim that the 32 lines that name `String` "hold no id" | `interface_test.gleam:2000-2003`, `:2037`, `:24` | a10 |
| The counts: 93 scenarios, 32 rules, 35 invariants | `support/coverage.gleam:29-33` | a11 |

The anchors, one `rg` pattern each:

```text
a7: Scenario\("S020"\)|fn bytes_and_keys_round_trip
a8: fn refusals_vocabulary
a9: fn (id_types|ids_vocabulary)
a10: vocabulary_path\("ids"\)|== 32$|hold no id
a11: ^pub const expected_
```

The figures at `233ce7b`, each with the command that recomputes it from the repository
root. Step 1 reruns each: GD19 to GD22 and GD24 may run before this ticket and move them.

| Figure at `233ce7b` | Command |
| --- | --- |
| `expected_scenarios = 93`, `expected_rules = 32` and `expected_invariants = 35` at `coverage.gleam:29`, `:31` and `:33` | `rg -n '^pub const expected_' gleam-double/test/support/coverage.gleam` |
| The `ids` row of `string_list()`: `"PublisherId(String)", "ConsumerId(String)", "PocketKey(String)",` and `"RecordKey(String)", "LeaseId(String)",` | `sed -n 2000,2003p gleam-double/test/interface_test.gleam` |
| `PocketKey("` or `RecordKey("` written 1,691 times on 1,311 lines in 20 files (T48:283-284 counted the same at `e92abc1`) | `rg -o 'PocketKey\("\|RecordKey\("' gleam-double/src gleam-double/test gleam-double/README.md \| wc -l`, then `rg -c` with the same pattern and paths, summed, and `rg -l` counted |
| 26 lines that match a key's constructor, `let PocketKey(…) =` or `let RecordKey(…) =` | `rg -c 'let (PocketKey\|RecordKey)\(' gleam-double/src gleam-double/test`, summed |
| T48's key search over the three Gleam paths prints two lines, `publish_test.gleam:516` and `:517`, S020's keys | Verification's key search, with `trees` as there |
| T48's four in-tree positive controls (T48:677-680) over the three Gleam paths: the key constructor's and the `.publish(` family's find a line (exit 0), the JSON field's and the `/pockets/…/records/…` path's find none (exit 1) | those four `rg -q` lines, with `trees` as Verification sets it, each followed by `echo "exit $?"` |

In the table the `|` inside a command is escaped for Markdown; the command itself takes a
bare `|`. The key search is T48's (T48:641-685), its `trees` cut to `gleam-double/src`,
`gleam-double/test` and `gleam-double/README.md`. Over those paths at `233ce7b` its
hand-made control prints lines 1 to 12, and two of its four in-tree positive controls
find nothing: no Gleam file writes a JSON `"pocket_key":` field or a
`/pockets/…/records/…` path. So Verification keeps the two that find a line, the key
type's constructor and a `.publish(` call, and takes its last control from the base's
text.

The guide, `gleam-double/README.md`: "Each id and key is a type of its own in
`ids.gleam`, which wraps the specification's `String` and checks nothing (G68)"
(`:141-143`); the table of what no guard holding answers (`:110-122`). The notes,
`gleam-double/SPEC-NOTES.md`: item 9 of "What this double raises that no `N`-note holds"
(`:203-218`), already marked ruled on 2026-11-25; G68 (`:2601`); and the table under
"The maintainer's rulings, followed" (`:43`), which GD16 rebuilds as the rulings record,
whose row for 2026-11-25 is row 23.

### What the merge does to `just gleam-double`

`gleam-double/test/support/coverage.gleam` reads the specification and the catalog on
every run. T48's step 8 adds catalog rows for the refusal, each at the catalog's next
free id (T48:91-95, 562-565), so after the merge the coverage check faults whatever the
double does: "the catalog holds N scenarios, and the check expects 93", and
"`<id>` has no test tagged Scenario(\"`<id>`\") that passed" for each new row. If the
format lands with an invariant (T48's Form C), the invariant count faults too; if T43's
form for a named refusal is a rule, the rule count does. S020's new title moves no
count: the parser reads a row's id and not its title (`coverage.gleam:309-326`). S020's
port, re-ported with keys in the format, passes against the unchanged double too, whose
keys check nothing: it is a control. The red this ticket needs comes from the refusal
tests and the new rows' ports, or, where the check is at the service edge alone, from
the coverage faults alone.

A tag runs ahead of its row only at a fault: the coverage check rejects a scenario tag
the catalog does not hold, whether its test passed or failed
(`gleam-double/test/support/coverage.gleam:95-121`,
`gleam-double/test/coverage_test.gleam:175-186`, at `233ce7b`). T48's step 8 says a new
row lands with the first suite that tags it if a tag ahead of its row fails
(T48:564-565); in this
double one does. So each port is tagged only with an id the merged catalog holds, and no
port is written before the merge brings its row.

## Goal

A pocket key and a record key outside the format are refused in the Gleam double where
the landed specification and T48's step 1 put the check, under the name and in the
order step 1 fixed, and the refusal changes nothing: the complete snapshot is equal
before and after, no lease id is drawn and no clock is read. A key in the format behaves
exactly as before, and every character of the set is accepted and round-trips. No code
folds case, trims or normalises a key. If T48 put the check at the service edge alone,
the double keeps accepting any text and this ticket ports S020 and brings the notes and
the counts up to date. No text under `gleam-double/` says a key checks nothing where
that is no longer true, and no test uses a key outside the format except on a line
marked `key-format: refused` in a test that pins the refusal.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules | None, unless T43's form for a named refusal is a rule; fixed at step 1 |
| Invariants | Any T48 adds (Form C), fixed at step 1 |
| Scenarios | S020, re-ported under its landed title; each row T48 adds, fixed at step 1 |

## Decisions fixed in this ticket

These hold whatever T48's step 1 answered:

- **The double follows the landed specification**, not this ticket's reading of T48.
  Where the two differ, the specification wins, and the hand-back says where.
- **No folding.** A key is in the format as given, or it is refused (T48:36-40). The
  double's check, wherever step 1 puts it, reads the text as given: no lowercasing,
  trimming or decoding before it.
- **The refused case is shown by the whole state.** Each refusal test, one per case of
  T48's step 4 (the empty key, an uppercase letter, `_`, `.`, `/`, `:`, a space, a tab, a
  non-ASCII letter and a NUL) for each key the check covers, compares the complete
  snapshot before and after through the owner, counts the lease-id draws, and asserts
  the answer step 1 fixed. Each literal outside the format sits on a line that carries
  `// key-format: refused`. An answer alone shows nothing (T48's "A gate that cannot
  fire").
- **Every character of the set is accepted** and round-trips, in one key where points 1
  and 2 allow it, or across keys each within point 1's cap and with `-` where point 2
  allows it (T48's Acceptance criteria).
- **S020 and every new row are ported from the landed Rust tests**
  (`crates/libpachinko/tests/queue/publish.rs` and the files T48 names), as shared rule 1
  ports a row, under the catalog titles that land.
- **The key search prints nothing at the close but marked lines.** It is T48's
  (T48:641-685), its `trees` cut to the three Gleam paths, with the patterns step 2 adds:
  Verification runs the search as step 2 extended it, never the imported one alone,
  over the three paths and the base's port; only the hand-made control runs on the
  imported patterns alone, and each added pattern runs on its own control line. A
  key built at run time, such as `RecordKey(key <> "1")` (`owner_test.gleam:136` at
  `233ce7b`), is not a literal it sees, and neither is a key passed to a helper whose
  call the five patterns do not name. Where the double refuses, the suite is the
  backstop; where the check is at the service edge alone, there is none, and step 2
  extends the search to every helper shape it finds (T48:338-343). Its alphabet check
  cannot see a landed cap or a landed rule for `-`; step 2 adds a pattern for each that
  T48's points 1 and 2 landed.
- **The texts that say a key checks nothing say what is true:** `ids.gleam`'s module
  comment, the guide's sentence, G68 and item 9. Each still says of the three ids
  whatever is true of them when this ticket lands, since GD24 may land before or after
  it (T48:557-559).
- **The rulings record GD16 creates gains a new row** for the keys' half of the
  2026-11-25 ruling: landed by T48 at the merge commit step 1 records, and in the Gleam
  double by this ticket, its last cell "In the module" for the keys. T48's step 7 asks
  for a row (T48:561), and GD16's open point "A later row" gives each landed half one.
  Row 23, whose last cell says the Gleam ticket follows the T-ticket, is not updated in
  place; its cell changes only if a later ruling changes what it records. The row's
  layout and date are GD16's landed form, read at step 1.

Step 1 fixes these from the landed text, each with its path and line:

- **Where the check lives and how the module states it** (T48's points 6 and 3). The
  Gleam form follows it (inference; T48:74-85 and 553-556):

  | Landed as | In the double |
  | --- | --- |
  | The library's key types refuse at construction | `PocketKey` and `RecordKey` refuse at construction, as the library's do: an opaque type with a constructor that answers a `Result`, named after the library's. Every construction site and every match on a key's constructor changes (the figures above); the `ids` pins, `id_types()`, `ids_vocabulary()`, and `string_list()`'s rows, total and header sentence follow. A key that cannot be built cannot reach the owner, so `refusals.gleam` gains a name only if the library's publish answers one |
  | The library's rules refuse (a `requires` on the five Publish rules, and on the mark rules if point 5 says so) | The key types stay. Each Publish row's guard gains the format check, apart from the restated selection, and the table's no-guard answer gives the key refusal in the order step 1 fixed against `EqualRankRefused`; the ack and nack tables the same if point 5 checks them, against `LeaseFenced`, `RecordNotHeld` and `MarkConflict`, with S070's lease before record kept. A new `Refusal` constructor and its pin |
  | The service edge alone | No check in the double. The key types stay; this ticket ports S020 and any row the library tests, and brings the notes and the counts up to date. A new row that names a wire test and no library test is not ported: stop and ask the user, since no test is tagged to a row it cannot run |

- **Point 5**: whether an ack and a nack check their record key, and if not, what an
  ack of a key outside the format answers (today `RecordNotHeld`, since no stored record
  can carry such a key).
- **Points 1 and 2**: a length cap, and where it lives (a figure, a `config` value, which
  would also be a bound of GD21's start rule if GD21 has landed, or the service's alone);
  whether `-` may begin or end a key, repeat, or stand alone.
- **Point 4**: the refusal's name or names, what each carries, and its place in the
  check order T43 decided.
- **The new title of S020, and each new row's id, title and tests**, from the landed
  catalog (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`).
- **The three counts**, read from the landed sources with the coverage check's own
  patterns (Verification).

The test-count change is fixed once, by step 2's plan, from the tests that plan names;
Acceptance and Verification use that number.

## Non-goals

- No change to `docs/`, `crates/`, `double/` or `tickets/`. T48 owns them; a finding in
  them goes to the user.
- No format for a publisher, consumer or lease id: the consumer id is GD24's, the lease
  id's text form T43's follow-up's.
- No case folding, trimming or normalising of a key, anywhere.
- No choice of the format's form, the refusal's name, its order, the cap or the hyphen's
  rule: step 1 reads them.
- No change to a rank, a payload, or the guards and outcomes of the Publish and mark
  rows beyond the format.
- No change to `gleam-double/gleam.toml`, `gleam-double/manifest.toml` or the `Justfile`.

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Read them with these deltas.

- **Rule 1, the rulings that bind.** Since the merge
  `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`, the rulings that bind are the
  specification as it stands at this ticket's base, plus the dated rulings in
  `double/SPEC-NOTES.md:40-95`, and, from GD16 on, the rulings record GD16 adds to
  `gleam-double/SPEC-NOTES.md`. Rule 1's table of four rulings is their history, and
  rule 1 is not rewritten. The independence rule stands
  (`.scratch/gleam-double/README.md:46-51`): `double/SPEC-NOTES.md` is input;
  `double/pachinko_double/` and `double/tests/` are never read; `double/README.md` is read
  for headings and counts only. Evidence from a base commit comes from
  `git log -1 --format=%B <sha>` or `git show --stat --format= <sha>`, never a patch that
  prints Python. T48's own step 6, the Python double's, is read in its hand-back and
  commit messages only, and any Python excerpt or `double/` path a hand-back quotes is
  skipped, never used. T48's text names Python paths: those sentences are read as text,
  never followed to the files.
- **Rule 2.** S020 and each row T48 adds are ported from the landed Rust test that owns
  it, and tagged once.
- **Rule 3.** The coverage check stays strict, at the landed sources' counts, and the
  spec note the rule asks for is the rulings record's new row for the keys' half, with
  G68 and item 9.
- **Rule 4.** A refusal changes nothing and reads no clock; the key refusal, if the
  double has one, is proved so by complete snapshots through the owner.
- **Series bindings.** One writer works in the tree at a time, and no gate runs beside a
  live writer. GD23 has no edge to GD19, GD20, GD21 or GD22, and GD24 runs after GD19;
  each still takes one merge at a time, in the order its base ticket lands on this
  branch, since each changes the counts in `gleam-double/test/support/coverage.gleam`
  and the pins in `gleam-double/test/interface_test.gleam`. One merge brings at most one
  behaviour-changing base ticket (T39, T45, T46, T47, T48 or T49), and its GD ticket runs
  to green before the next such merge: the user ruled it on 2026-11-30 for T39, T45, T46
  and T47, and T48 and T49 were added to the list on 2026-12-01. The `Justfile` is the
  only interface to the checks: `just gleam-double`, `just gleam-double-format`,
  `just check-docs`, `just lint` and `just check`. The builder never performs the merge
  that brings the base ticket in: the user authorises it, and step 1 only reads what it
  brought. No push, no pull request and no merge without the user's go-ahead.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/gleam-double/GD07-close-out.md` writes under "Adversarial review". Read them
with these substitutions:

- **Reviewer: Codex Sol**, `gpt-6.2-sol`, wherever §14 (`tickets/CONVENTIONS.md:873`,
  `:883`) and GD07 print `gpt-6-astra`. The command, run from the worktree and started in
  the background as GD07's delta starts it:

  ```sh
  mkdir -p ai_tmp/review/GD23-<n>
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD23-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD23-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `ai_tmp/review/GD23-<n>/findings-<lens>.md` with `Source: last-message`
  as its first line. A runner polls on the process id or on `GD23-<n>/last-<lens>.md`,
  never the bare file name. A run that ends on a usage limit is an incomplete lens, never
  a clean one: the builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 at step 3, after the plan and before any edit, and 2 at
  step 8, before the work commit.
- The lenses are conformance and breakage. The conformance brief names this ticket's
  path, its "Decisions fixed in this ticket", `docs/specs/pachinko.allium` as landed,
  and T48's and T43's hand-backs. Checkpoint 1's brief is step 2's plan; checkpoint 2's
  is the diff from `base`.
- Two references, both recorded at step 1. `merge` is the merge commit that brought T48
  in: the upstream specification and catalog diffs are `merge^1..merge`, and the rulings
  record cites it. `base` is this branch's head at step 1, before any edit: checkpoint
  2's diff, the controls that read `base`, the scope check's diff and the baseline count come from
  it, so a GD ticket that landed after the merge is not in this ticket's diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/ids.gleam` | shared, own lines | The module comment; the key types, if step 1 puts the check in them |
| `gleam-double/src/pachinko_double/internal/publish.gleam`, `internal/settle.gleam` | shared, own lines | The format guard and the no-guard answer, if step 1 puts the check in the rules; every key construction or match, if in the types |
| `gleam-double/src/pachinko_double/refusals.gleam` | shared, own lines | The key refusal, if step 1 fixes one |
| `gleam-double/src/pachinko_double/invariants.gleam` | shared, own lines | Any invariant T48 adds, and its registry entry |
| The other modules under `gleam-double/src/` that build or match a key | shared, own lines | As step 2's plan lists, if the types refuse |
| `gleam-double/test/publish_test.gleam`, and a module for the refusal tests if the plan names one | shared, own lines | S020, the accepted-set test, the refusal tests and each new row |
| `gleam-double/test/settle_test.gleam` | shared, own lines | The ack and nack cases, as point 5 says |
| `gleam-double/test/interface_test.gleam` | shared, own lines | The refusals' and the ids' pins, `string_list()` |
| `gleam-double/test/invariants_test.gleam`, `support/coverage.gleam` | shared, own lines | A new invariant's control; the three counts |
| The other test modules that build or match a key | shared, own lines | As step 2's plan lists, if the types refuse |
| `gleam-double/README.md` | shared, own lines | The sentence Context quotes (`:141-143` at `233ce7b`), the no-guard table if a refusal is added, and every fenced block that copies a changed line |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | Item 9, G68; the rulings record's new row for the keys' half |
| `.scratch/gleam-double/GD23-key-format.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD23's Status cell |

## Steps

Each red step quotes the failing test's name and message, or the compiler's error,
headed by the full commit id and "with uncommitted changes". Evidence goes under
`ai_tmp/gd/GD23/`.

1. **The precondition, the base and the baseline.** No edit in this step.
   - Probe the specification: it spells the set as the ruling does, `a-z`, as T48's step
     3 lands it and its Verification's first search reads it. The control is `233ce7b`'s
     text, which holds no `a-z`, and the same text with one line appended:

     ```sh
     old=$(git show 233ce7b6ddf741a550dcb9e212e7c75d96ddf8da:docs/specs/pachinko.allium)
     printf '%s\n' "$old" | rg -c -F 'a-z'; echo "exit $?"   # prints exit 1
     printf '%s\n-- only a-z, 0-9 and -\n' "$old" | rg -c -F 'a-z'   # prints 1: only the appended line
     rg -n -F 'a-z' docs/specs/pachinko.allium; echo "exit $?"   # must print exit 0
     ```

     If the probe finds no such line, or `tickets/T48-key-format.md` is not
     `status: done` here, **stop** and tell the user.
   - Check that GD16 is `status: done`. If not, stop.
   - Record the two references, and check the one-per-merge rule: a merge brings at most
     one behaviour-changing base ticket (T39, T45, T46, T47, T48, T49), and its GD ticket
     runs to green before the next such merge (ruled 2026-11-30 for the first four; T48
     and T49 added on 2026-12-01). Run the block as one `sh` script from the repository
     root; from Git it reads commit subjects and changed names only, never a file's text.
     `merge` is the first commit on this branch's first-parent line that contains the
     earliest merge of a pull request from T48's branch
     (`Merge pull request #N from <owner>/ticket/t48-key-format`) that changed the
     specification or the catalog. No ticket's `status:` line is read for it: a ticket's
     record commit can land after its work, in a later pull request. `base` is
     `git rev-parse HEAD` now, before any edit. Every first-parent step from `merge` to
     `base` that changed either file is attributed by the subject of the pull request's
     merge that brought it; a merge that is not a pull request's, such as a merge of
     `main` into this branch, is opened once and each first-parent step it brings is
     attributed in turn. A step of T48's prints `self`; of T39, T45, T46, T47 or T49, or
     of no pull request, `stop`; of any other ticket, `note`. A behaviour-changing base
     ticket that landed before `merge` is a `stop` unless its GD ticket is
     `status: done`. The block must print a `self` line and end `one base ticket: ok`. No
     `merge`, or any `stop` line, is a **stop**: tell the user, and edit nothing.

     ```sh
     self=48; others='39:GD22 45:GD19 46:GD20 47:GD21 49:GD24'   # T48; the other behaviour-changing base tickets, each with its GD ticket
     base=$(git rev-parse HEAD)
     ticket_of() {   # the base ticket a pull request's merge brings, by its subject; empty if none
       git log -1 --format=%s "$1" | sed -n -E 's|^Merge pull request #[0-9]+ from [^/ ]+/ticket/[tT]?([0-9]+)-.*$|\1|p'
     }
     touches() {     # whether one first-parent step changes the specification or the catalog
       test -n "$(git diff --name-only "$1^1" "$1" -- docs/specs/pachinko.allium docs/reference/testing.md)"
     }
     judge() {       # attribute one step to its base ticket; a step with none is a stop
       t=$(ticket_of "$1")
       if test "$t" = "$self"; then echo "self $1 T$t"; mine=$((mine + 1))
       elif test -z "$t"; then echo "stop $1 brings no base ticket: $(git log -1 --format=%s "$1")"; stops=$((stops + 1))
       else
         case " $others " in
           *" $t:"*) echo "stop $1 brings T$t, another behaviour-changing base ticket"; stops=$((stops + 1)) ;;
           *) echo "note $1 brings T$t" ;;
         esac
       fi
     }
     # The finder: this ticket's earliest pull request that changed either file,
     # then the first first-parent commit of the branch that contains it.
     pr=
     for p in $(git rev-list --merges "$base"); do
       if test "$(ticket_of "$p")" = "$self" && touches "$p"; then pr=$p; fi
     done
     test -n "$pr" || { echo "stop: no pull request of T$self changed the specification or the catalog"; exit 1; }
     merge=
     for c in $(git rev-list --first-parent "$base"); do
       if git merge-base --is-ancestor "$pr" "$c"; then merge=$c; else break; fi
     done
     git log -1 --format='pr %H %s' "$pr"; git log -1 --format='merge %H %s' "$merge"; printf 'base %s\n' "$base"
     # Every first-parent step from the merge to the base that changed either file,
     # attributed. A merge that is not a pull request's is opened once, and each
     # first-parent step it brings is attributed in turn.
     mine=0; stops=0
     for s in $(git rev-list --first-parent "$merge^1..$base"); do
       touches "$s" || continue
       if test -z "$(ticket_of "$s")" && git rev-parse -q --verify "$s^2" >/dev/null; then
         for p in $(git rev-list --first-parent "$s^1..$s^2"); do
           if touches "$p"; then judge "$p"; fi
         done
       else
         judge "$s"
       fi
     done
     # A behaviour-changing base ticket that landed before the merge is no stop
     # once its GD ticket is done.
     for pair in $(printf '%s\n' "$others"); do
       n=${pair%%:*}; g=${pair#*:}
       if git log --merges --format=%s "$merge^1" | rg -q -i "^Merge pull request #[0-9]+ from [^/ ]+/ticket/t?$n-"; then
         rg -q '^status: done$' .scratch/gleam-double/"$g"-*.md || { echo "stop T$n landed before the merge and $g is not done"; stops=$((stops + 1)); }
       fi
     done
     if test "$mine" -ge 1 && test "$stops" -eq 0; then echo 'one base ticket: ok'; else echo 'one base ticket: stop'; exit 1; fi
     ```

     Its controls run the same lines on this repository's history, from the repository
     root, with only the first two lines changed; `GD12` is `status: done` and this
     ticket is not. Each prints `pr`, `merge` and `base` lines, then:

     | `self` | `others` | `base` | Prints |
     | --- | --- | --- | --- |
     | `35` | `32:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 21389fd`, a merge of the mainline into T33's branch that brought T35's pull request #49; `self c07ba216bac1d0fb99f71dfc150e22187d396112`; `ok`, exit 0 |
     | `35` | `32:GD23 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | as above, then `stop T32 landed before the merge and GD23 is not done`; `stop`, exit 1 |
     | `32` | `34:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | one merge that brought two pull requests: `self 7a79743` and `stop c0f28e8 brings T34`; `stop`, exit 1 |
     | `32` | `35:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | the same merge with T34 not in the list: `note c0f28e8 brings T34`; `ok`, exit 0 |
     | `32` | `35:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 3acf093`, then a later merge brings T35: `stop c07ba216bac1d0fb99f71dfc150e22187d396112 brings T35`; `stop`, exit 1 |
     | `34` | `32:GD12` | `a4b8273a0d2af11ca7c8113f8c4bc9c25bbff66e` | `pr c0f28e8`, pull request #45, which moved no `status:` line (#47 moved it and changed neither file); `merge a4b8273`; `ok`, exit 0 |
     | `35` | `32:GD12` | `bd48a536095c8b0feee61317d51b627a3bee37d7` | `stop 836c631` and `stop 5e1e4f3`, each `brings no base ticket`: direct commits `e92abc1` brought; `stop`, exit 1 |

     With `base=$(git rev-parse HEAD)` before T48 lands, it prints
     `stop: no pull request of T48 changed the specification or the catalog` and exits 1.

     Record, too, every ticket file the merge changed
     (`git diff --name-only "$merge^1" "$merge" -- tickets/`) and which it moved to
     `done`.
   - **The Gleam probe.** Whether any pull request of T48's changed `gleam-double/`
     ("When T48 has already done the Gleam work"). From the repository root, as one `sh`
     script; it reads changed names only, checks each Git call, and ends on
     `gleam probe: none` (exit 0), `gleam probe: stop` (exit 1) or
     `gleam probe: git failed` (exit 2):

     ```sh
     self=48; dir=gleam-double
     base=$(git rev-parse HEAD) || { echo 'gleam probe: git failed on HEAD'; exit 2; }
     merges=$(git rev-list --merges "$base") || { echo "gleam probe: git failed on $base"; exit 2; }
     found=0
     for p in $merges; do
       s=$(git log -1 --format=%s "$p") || { echo "gleam probe: git failed on $p"; exit 2; }
       t=$(printf '%s\n' "$s" | sed -n -E 's|^Merge pull request #[0-9]+ from [^/ ]+/ticket/[tT]?([0-9]+)-.*$|\1|p')
       if test "$t" = "$self"; then
         names=$(git diff --name-only "$p^1" "$p" -- "$dir") || { echo "gleam probe: git failed on $p"; exit 2; }
         if test -n "$names"; then printf '%s\n' "$names" | sed "s|^|gleam $p |"; found=$((found + 1)); fi
       fi
     done
     if test "$found" -eq 0; then echo 'gleam probe: none'; else echo "gleam probe: stop, $found pull request(s) of T$self changed $dir"; exit 1; fi
     ```

     Its controls run the same lines on this repository's history, with only the first
     line changed. With `self=35` it prints only `gleam probe: none`: no pull request's
     merge in this history changed a file under `gleam-double/` (at `233ce7b`). With
     `self=35; dir=docs/specs` it goes through the subject match, the diff and the stop:
     it prints
     `gleam c07ba216bac1d0fb99f71dfc150e22187d396112 docs/specs/pachinko.allium` and
     `gleam probe: stop, 1 pull request(s) of T35 changed docs/specs`, and exits 1. With
     the second line `base=` a full commit id that does not exist, it prints
     `gleam probe: git failed on` that id and exits 2. Run as written with `GIT_DIR`
     set to a path that holds no repository, it prints `gleam probe: git failed on HEAD`
     and exits 2. If the probe prints any `gleam` line, or does not end
     `gleam probe: none`, **stop** and tell the user, quoting the lines, before anything
     is redone.

     The probe sees a pull request's merge by its subject, and the net change that merge
     made against its first parent; a change the pull request made and its merge
     resolved away left nothing in the tree. A squash merge or a direct commit has no
     such subject, and the probe does not see it. If it brought T48's specification or
     catalog change, the one-ticket check stops on it (no pull request of T48 changed
     either file, or a step that `brings no base ticket`). One that changed
     `gleam-double/` alone neither check sees, so step 1 reads T48's hand-back for
     whether its step 7 ran on a branch that held this double, and **stops** if it did,
     or if the hand-back does not say.
   - Read T48's hand-back, with T43's decision and the maintainer's dated answers to its
     ten points, and, as landed, the format's statement, the Publish rules, the mark
     rules if point 5 checks them, any invariant T48 adds, and the Vocabulary's Pocket
     and Record. Diff `docs/reference/testing.md` across the merge
     (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`) for S020 and every
     new row. Read the landed Rust tests that own them, for their setup, steps and
     assertions only. The `a-z` probe and `status: done` only say that a line holds the
     set and that a ticket closed; the line may be a comment on a proposal, and the merge
     a catalog change alone. **Stop** and tell the user if the landed module does not
     state the keys' format in the form T48's hand-back names for point 3, or if the
     catalog diff across `merge` does not carry S020's change and every row T48's
     hand-back names. A later pull request can change the catalog after `merge`, so
     step 1 also reads those rows by id in the catalog at `base`, with `named` set to
     S020 and each row T48's hand-back names, space-separated, and **stops** if the
     block prints a `row … absent at base` line:

     ```sh
     test -n "$named" || { echo 'named is empty'; exit 1; }
     cat_base=$(git show "$base:docs/reference/testing.md")
     for id in $named; do
       printf '%s\n' "$cat_base" | rg -q "^\| $id \|" || { echo "row $id absent at base"; exit 1; }
     done
     echo 'rows at base: ok'
     ```

     Its controls run the same lines with `base` set to
     `233ce7b6ddf741a550dcb9e212e7c75d96ddf8da`: `named='S020'` prints
     `rows at base: ok`, and `named='S020 S999'` prints `row S999 absent at base` and
     exits 1 (the catalog's last row there is S093).
   - Fix each item of the second list of "Decisions fixed", with its path and line, and
     record `refuses`: `yes` if the double gains a check, `no` if step 1 found the check
     at the service edge alone.
   - Rerun each figure of "What the double does today" with its command, and quote each
     beside its value at `233ce7b`.
   - Run `just gleam-double` and `just check` on the untouched worktree. Quote each one's
     last line and the line `N tests run, M passed` (M is below N when the merge left
     failures), headed by `base`; `baseline` is N. `just check` stops at its first
     failing recipe: name that recipe, and attribute its failure apart from those
     `just gleam-double` prints. Record every failure, and attribute each to the
     T-ticket that caused it; this ticket owns only T48's. A failure can come from a
     T-ticket that has no GD ticket: a follow-up ticket that T40, T42, T43 or T44 writes,
     which changes the specification or the catalog, can ride in the merge. T40 to T44
     themselves change neither (none of their Files touched tables names `docs/specs/pachinko.allium` or `docs/reference/testing.md`: T40:266-279, T41:252-271, T42:341-351, T43:354-364, T44:218-230). If any failure is another T-ticket's, **stop** and ask the user: this
     ticket's Verification assumes it ends with `just gleam-double` green, and another
     ticket's failure is never fixed here.
2. **The plan.** Re-anchor every place of Context and record its line at the base. Run
   Verification's key search over the three Gleam paths and save its output as
   `ai_tmp/gd/GD23/keys.txt`. If `refuses` is `yes` and the check is in the key types,
   save `rg -n 'PocketKey\(|RecordKey\(' gleam-double/src gleam-double/test gleam-double/README.md`
   as `ai_tmp/gd/GD23/places.txt`, the construction and match sites. Read every helper
   in `gleam-double/test/support/` that takes a key, and every list of keys a test
   builds; add a pattern for any shape the search misses (a key passed to a helper such
   as `ids.pocket_key("a_b")` is one), and, for a cap or a rule for `-` that T48's
   points 1 and 2 landed, a pattern for a literal that breaks it as landed. Each pattern
   gets a control line it must find. Record them for Verification as `extra`, the
   added alternatives written out in full, one per line, and `extra_ctl`, each one's
   control line on the same line number; both are empty if step 2 adds none.
   Verification joins `extra` onto the search with `|`, and runs each alternative alone
   on its own control line. If the landed set differs from `a-z`, `0-9` and `-`, which
   `bad`, `s3` and `s4` spell, step 2 rewrites them to the landed set, and the
   hand-made control's lines so that the keys of lines 1 to 13 still break it and line
   14's keep to it, before Verification asserts the control's count, and says so under
   Departures. Record
   `pinning`, the test functions that pin the refusal or point 5's answer, each as
   `path:function` with the path from the repository root as `rg -l` prints it
   (`gleam-double/test/publish_test.gleam:refuses_upper`), space-separated, empty if
   `refuses` is `no`. Record `planned`, every `.gleam` file the plan changes or adds,
   by its path from the repository root, space-separated. Write
   `ai_tmp/gd/GD23/plan.md`: each test changed or added and the clause that moves it,
   and whether it is red or a control (step 4); the refusal cases, by key; the
   accepted-set test; the ack and nack cases point 5 asks for; the stages of step 5,
   each with the failures it expects, and each name a step-4 test uses that the double
   lacks, which stage 1 declares; the fenced blocks of the guide each stage changes; the
   pins; the counts; and the test-count change, `delta`: the tests added less the tests
   removed, each named. This is the one place `delta` is fixed; Acceptance and
   Verification use it.
3. **Adversarial review, checkpoint 1** (conformance and breakage, on the plan).
   - Does the plan follow the landed specification and the maintainer's answers to
     T48's ten points, and nothing T48 left open?
   - Can a key outside the format reach a row that creates or changes a pocket or a
     record, where step 1 put the check in the double?
   - Does any test lose an assertion the ruling does not move?
   - Are the counts and the test-count change derived from the landed sources?
4. **Red, and the controls.** Add, before any code changes, the refusal tests of
   "Decisions fixed", the accepted-set test, the cases points 1, 2 and 5 call for, each
   new row's port, and S020's re-port under its landed title. Tag each with the catalog
   id step 1 fixed, or none. Gleam stops at the first compile error, so the red comes in
   two runs. First add the tests that build against today's double and run
   `just gleam-double`: each refusal test fails on a key the unchanged double accepts (a
   pocket or a record made, a different snapshot or answer); quote each. Then add any
   test that names something the double does not have yet, such as the refusal's
   constructor or a key constructor that answers a `Result`, and run it again: quote the
   compiler's error, which is that test's red. The controls pass against the unchanged
   double and are quoted as passing: the accepted-set test and S020 with keys in the
   format. If `refuses` is `no`, the red is the coverage faults the merge left, quoted
   at step 1, and S020's port is a control like the rest.
5. **Green, in stages.** Each stage builds with `just gleam-double`, warnings as errors,
   and its failures are the ones the plan expects. `guide_test`'s drift check reads
   every fenced block of the guide against its source, so a stage that changes a line a
   block copies copies it into the guide in the same stage.
   1. **The names.** Declare every name a step-4 test uses that the double lacks, with
      each `case` arm the compiler then asks for.
   2. **The check, with the sites it breaks**, where step 1 put it. If the key types
      refuse: the opaque types and their constructors, and every construction and match
      site `places.txt` lists, in `src/`, `test/` and the guide's blocks, rewritten
      without a key outside the format except on a marked line, all in this one stage,
      since a changed constructor builds only with its callers. If the rules refuse:
      the guard on each Publish row (and each mark row, if point 5 says so) and the
      no-guard answer, in the order step 1 fixed. The guard is pure and reads the key
      before any time is asked for or any lease id drawn.
   3. **The pins.** In `interface_test.gleam`: the refusals' vocabulary, if a name was
      added; `id_types()`, `ids_vocabulary()` and `string_list()`'s `ids` row, total and
      header sentence, if the key types changed. Each count in a test's name or comment
      follows the list it describes.
   4. **The counts.** Set `expected_scenarios`, `expected_rules` and
      `expected_invariants` to the landed counts. Run `just gleam-double-format`, then
      `just gleam-double`: green.
6. **The guide and the notes.** In `gleam-double/README.md`, rewrite the sentence
   Context quotes (`:141-143` at `233ce7b`, re-anchored by step 2) to say what the keys
   check and what the three ids check at this commit, add the refusal to the no-guard
   table if one was added, and redraw each figure GD17
   drew that the GD23 bullet of "Figures that later tickets must redraw" names, if GD17
   has landed. In `gleam-double/SPEC-NOTES.md`, say in item 9 and G68 that the keys'
   half is ruled and landed, in GD16's form for an answered note; add the rulings
   record's new row for the keys' half; and, if GD18 has landed, redraw its figures as the first
   acceptance criterion says. Cite T48 by path, never a line of a Python file. Run
   `just gleam-double` and `just check-docs`.
7. **Verification, before the commit.** Run Verification's first block on the
   uncommitted tree; it ends with `just check`, which compares against the tree it
   started from and so passes on uncommitted work.
8. **Adversarial review, checkpoint 2** (conformance and breakage, the diff from
   `base`). Can the gate pass while a key outside the format is still accepted where
   step 1 put the check in the double? Is any unmarked key outside the format left, or a
   marked line outside a test that pins the refusal or point 5's answer? Does any text
   fold, trim or normalise a key? Does any comment or note still say a key checks
   nothing where it no longer does? Could a probe print nothing while its claim is
   false?
9. **Commit and hand back.** Commit the work. Rerun both blocks of Verification at that
   commit, before any other edit, and quote them, headed by the full commit id. Set
   `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
   notes, and commit them.
   **Stop** before pushing or opening a pull request.

## Acceptance criteria

- Every figure GD17 and GD18 drew that this change touches is redrawn in the work
  commit. In the guide, what the GD23 bullet of "Figures that later tickets must redraw"
  under `GD17-guide-figures.md`'s Open points names; if that list holds no GD23 bullet
  at step 1, GD17's rule for the cascade (a node for each rule added, none for one
  removed, a renamed node renamed) decides, and the hand-back says so. In the notes,
  GD18's (its table of what each tracker redraws, under its Open points): a new node of
  the rulings lineage for the keys' row this ticket adds, and `R23` only if its own cell
  changed; no matrix label, since item 9 is no finding; and the row of "What each
  trigger answers" for each trigger whose answer the check changes, its answer cell read
  against the code. If GD17 or GD18 has
  not landed at the base, that half is void and the hand-back says so: a figure ticket
  that lands later draws the tree it finds.
- Step 1 quotes the probe, T48's status, T43's decision and the maintainer's answers as
  T48's hand-back quotes them, the full ids of `merge` and `base`, the one-ticket
  check's output, ending `one base ticket: ok`, the Gleam probe's output, the rows
  check's output, ending `rows at base: ok`, the figures rerun and the baseline, and
  attributes every baseline failure.
- Where step 1 put the check in the double, a pocket key and a record key outside the
  format (each case of "Decisions fixed") are refused with the name step 1 fixed, the
  complete snapshot is equal before and after, and no lease id is drawn; each case is
  pinned by a test quoted red at step 4.
- Every character of the set is accepted and round-trips, and S020 passes under its
  landed title.
- The key search over the three Gleam paths, as step 2 extended it, prints nothing;
  every line marked `key-format: refused` in those paths is under `gleam-double/test`,
  in a test step 2 named in `pinning`, and the hand-back lists them with their tests.
- No text under `gleam-double/` says a key checks nothing, or that the specification
  states no format for a key, where that is no longer true.
- `just gleam-double` passes, the coverage check strict at the landed counts, its test
  count the baseline's plus step 2's change. If step 1 stopped on another T-ticket's
  failures, the user's answer is quoted, dated, in the hand-back.
- The rulings record holds a new row that says the keys' half landed, and item 9 and
  G68 say what landed.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as two `sh` scripts from the repository root; `set -eu` stops each at the first
command that fails. The first runs at step 7, on the uncommitted tree, and again at the
work commit; the second, the clean-tree check, runs at the work commit only. `base` is
the branch head step 1 records, `baseline` the tests run that step 1 quoted, `delta` the
change step 2 fixed, `refuses` the `yes` or `no` step 1 recorded, and `extra`,
`extra_ctl`, `pinning` and `planned` as step 2 recorded them; set all eight before the
first script, `extra`, `extra_ctl` and `pinning` empty where step 2 says so. Every probe
that passes by finding nothing follows a positive control. Only `printf` feeds a pipe.

```sh
set -eu
git cat-file -e "$base^{commit}"
test -n "$baseline"; test -n "$delta"; test -n "$refuses"; test -n "$planned"
test "$refuses" = no || test -n "$pinning"
git rev-parse HEAD
run=$(just gleam-double)
printf '%s\n' "$run" | tail -n 3
ran=$(printf '%s\n' "$run" | rg -o '^[0-9]+ tests run, [0-9]+ passed$')
test "$ran" = "$((baseline + delta)) tests run, $((baseline + delta)) passed"

# The module spells the set. The control is 233ce7b's text, which holds no
# `a-z`, with one line appended.
old=$(git show 233ce7b6ddf741a550dcb9e212e7c75d96ddf8da:docs/specs/pachinko.allium)
probe=$(printf '%s\n-- only a-z, 0-9 and -\n' "$old" | rg -c -F 'a-z')
test "$probe" -eq 1
rg -q -F 'a-z' docs/specs/pachinko.allium

# T48's key search (T48:641-685), its trees cut to the double's three, with
# step 2's patterns (`extra`, one per line) joined on with `|`. Its hand-made
# control, run on the imported search alone (`keys0`), prints lines 1 to 12 and
# none of 13 to 15. Each added pattern is then run alone on its own line of
# `extra_ctl`, the same line number, and finds it; a blank line in `extra`,
# which would join on an empty alternative that finds every line, fails.
trees='gleam-double/src gleam-double/test gleam-double/README.md'
bad='"([^"]*[^a-z0-9"-][^"]*)?"'
keep='^(?!.*key-format: refused)'
s1="(PocketKey|RecordKey)(::new)?\\($bad"
s2="\"(pocket_key|record_key)\" *: *$bad"
s3="/pockets/[a-z0-9-]*[^a-z0-9{/ \"\`-]|/records/[a-z0-9-]*[^a-z0-9{/ \"\`\\\\?-]|/pockets/(?=[/ \"\`]|\$)|/records/(?=[ \"\`\\\\?]|\$)"
s4="\\.(publish|pocket|record)\\((\"[a-z0-9-]+\", *){0,2}$bad|\\.(ack|nack)\\([^)]*, *$bad *\\)"
s5="(pocket|key)[a-z_0-9]*(\\) *= *\\(\"[^\"]*\", *$bad|\\)? *= *\\(?$bad)"
alt=$(printf '%s\n' "$extra" | paste -s -d '|' -)
keys0="$keep.*($s1|$s2|$s3|$s4|$s5)"
keys="$keep.*($s1|$s2|$s3|$s4|$s5${alt:+|$alt})"
probe=$(printf '%s\n' \
  'PocketKey::new("Tenant_A")' \
  'RecordKey("")' \
  '{"pocket_key": "a b", "record_key": "k"}' \
  'PUT /pockets/Tenant/records/k1' \
  'fixture.publish("a", "K1", 1, "x")' \
  'queue.publish("p", "pk", "k.1", 1, b"v")' \
  'queue.ack(&c, lease, "k/1")' \
  'let (pocket, key) = ("a", "key-\u{e9}")' \
  'let key = "";' \
  'client.put("/pockets//records/k", b"v")' \
  'client.put("/pockets/a/records/", b"v")' \
  'PUT /pockets/a/records/' \
  'RecordKey::new("UPPER") // key-format: refused' \
  'PocketKey::new("tenant-a"), RecordKey("k-1"), "/pockets/tenant-a/records/k1"' \
  'PUT /pockets/{pocket_key}/records/{record_key}' | rg -c --pcre2 "$keys0")
test "$probe" -eq 12
if test -n "$extra"; then
  n=$(printf '%s\n' "$extra" | rg -c '')
  filled=$(printf '%s\n' "$extra" | rg -c '.')
  test "$filled" -eq "$n"
  ctls=$(printf '%s\n' "$extra_ctl" | rg -c '')
  test "$ctls" -eq "$n"
  i=0
  while test "$i" -lt "$n"; do
    i=$((i + 1))
    pat=$(printf '%s\n' "$extra" | sed -n "${i}p")
    ctl=$(printf '%s\n' "$extra_ctl" | sed -n "${i}p")
    probe=$(printf '%s\n' "$ctl" | rg -c --pcre2 "$keep.*($pat)")
    test "$probe" -eq 1
  done
fi
# The in-tree positive controls that find a line in the double's paths at
# 233ce7b; the other two of T48's find none there (Context).
old=$(git show "$base:gleam-double/test/publish_test.gleam")
probe=$(printf '%s\n' "$old" | rg -c '(PocketKey|RecordKey)\("')
test "$probe" -gt 0
probe=$(printf '%s\n' "$old" | rg -c '\.(publish|pocket|record|ack|nack)\(')
test "$probe" -gt 0
# The base's S020 port held keys outside the format; none is left.
probe=$(printf '%s\n' "$old" | rg -c --pcre2 "$keys")
test "$probe" -gt 0
if rg -n --pcre2 "$keys" $trees; then exit 1; else test "$?" -eq 1; fi

# The marked lines, over the three trees. Where the double refuses, there is
# one at least, none sits outside `gleam-double/test`, and each is inside a
# test step 2 named in `pinning`, as `path:function`: `fnof` prints the
# function each marked line sits in, `-` for a line outside any function,
# which a `}` in the first column ends. Where it does not refuse, there is
# none. The control holds a marked line in a test, one in a helper, and one at
# the top level after both. `inlist` says whether a space-separated list holds
# a word whole; its control credits a test in the file `pinning` names, and not
# a function of the same name in another file.
mark='key-format: refused'
fnof='/^(pub )?fn [a-z_0-9]+\(/ { f = $0; sub(/^(pub )?fn /, "", f); sub(/\(.*/, "", f) } /^}/ { f = "" } index($0, m) { print (f == "" ? "-" : f) }'
probe=$(printf '%s\n' 'fn refuses_upper() -> List(String) {' '  let k = PocketKey("A") // key-format: refused' '}' 'pub fn helper(x) {' '  RecordKey("") // key-format: refused' '}' 'const k = PocketKey("B") // key-format: refused' | awk -v m="$mark" "$fnof" | tr '\n' ' ')
test "$probe" = "refuses_upper helper - "
inlist() { case " $1 " in *" $2 "*) return 0 ;; *) return 1 ;; esac; }
inlist 'gleam-double/test/publish_test.gleam:refuses_upper' 'gleam-double/test/publish_test.gleam:refuses_upper'
if inlist 'gleam-double/test/publish_test.gleam:refuses_upper' 'gleam-double/test/settle_test.gleam:refuses_upper'; then exit 1; fi
if test "$refuses" = yes; then
  if rg -n -F "$mark" gleam-double/src gleam-double/README.md; then exit 1; else test "$?" -eq 1; fi
  files=$(rg -l -F "$mark" gleam-double/test)
  for f in $files; do
    for t in $(awk -v m="$mark" "$fnof" "$f"); do
      if inlist "$pinning" "${f}:${t}"; then printf '%s\n' "${f}:${t}"; else echo "marked line outside a pinning test: ${f}:${t}"; exit 1; fi
    done
  done
elif rg -n -F "$mark" gleam-double; then exit 1; else test "$?" -eq 1; fi

# `ids.gleam` no longer says the specification states no format; where the
# double refuses, the guide no longer says each key checks nothing. Each
# control is `233ce7b`'s text, which holds the sentence once, so the control
# holds whether or not GD24 landed first and rewrote the sentence. The
# sentences wrap, so each pattern spans a line break.
said='states no format, so each type here wraps any `String` and\s*\n////\s*checks nothing'
old=$(git show 233ce7b6ddf741a550dcb9e212e7c75d96ddf8da:gleam-double/src/pachinko_double/ids.gleam)
probe=$(printf '%s\n' "$old" | rg -U -c "$said")
test "$probe" -eq 1
if rg -U -n "$said" gleam-double/src/pachinko_double/ids.gleam; then exit 1; else test "$?" -eq 1; fi
if test "$refuses" = yes; then
  said='Each id and\s+key is a type of its own in `ids\.gleam`, which wraps the specification.s `String` and\s+checks nothing'
  old=$(git show 233ce7b6ddf741a550dcb9e212e7c75d96ddf8da:gleam-double/README.md)
  probe=$(printf '%s\n' "$old" | rg -U -c "$said")
  test "$probe" -eq 1
  if rg -U -n "$said" gleam-double/README.md; then exit 1; else test "$?" -eq 1; fi
fi

# The three counts are the landed sources', read with the coverage check's
# own patterns. The control holds one of each, an indented rule, and a row
# with four digits.
rows='^\| S[0-9]{3} \|'
rules='^rule .* \{$'
invs='^\s*invariant .* \{$'
probe=$(printf '| S001 | a |\n| S0001 | b |\nrule A {\n  rule B {\n    invariant C {\ninvariant D {\n' | rg -c "$rows|$rules|$invs")
test "$probe" -eq 4
n_rows=$(rg -c "$rows" docs/reference/testing.md)
n_rules=$(rg -c "$rules" docs/specs/pachinko.allium)
n_invs=$(rg -c "$invs" docs/specs/pachinko.allium)
cov=gleam-double/test/support/coverage.gleam
rg -q "^pub const expected_scenarios = $n_rows\$" "$cov"
rg -q "^pub const expected_rules = $n_rules\$" "$cov"
rg -q "^pub const expected_invariants = $n_invs\$" "$cov"

# Only the files "Files touched" names for the work changed: every name that
# differs from `base`, tracked or new, is in the list, and every `.gleam` one
# is in step 2's `planned`. The first control holds one name in the list and
# two outside; the second, one planned module and one unplanned.
allow='^gleam-double/(src|test)/.*\.gleam$|^gleam-double/(README|SPEC-NOTES)\.md$'
probe=$(printf '%s\n' 'gleam-double/test/support/coverage.gleam' 'Justfile' 'pixi.lock' | rg -c -v "$allow")
test "$probe" -eq 2
inlist 'gleam-double/src/pachinko_double/ids.gleam' 'gleam-double/src/pachinko_double/ids.gleam'
if inlist 'gleam-double/src/pachinko_double/ids.gleam' 'gleam-double/src/unrelated.gleam'; then exit 1; fi
# `--no-renames` lists a rename's old name as well as its new one.
tracked=$(git diff --no-renames --name-only "$base")
untracked=$(git ls-files --others --exclude-standard)
if printf '%s\n%s\n' "$tracked" "$untracked" | rg -v -e '^$' -e "$allow"; then exit 1; else test "$?" -eq 1; fi
gleams=$(printf '%s\n%s\n' "$tracked" "$untracked" | rg '\.gleam$') || test "$?" -eq 1
for f in $gleams; do
  inlist "$planned" "$f" || { echo "changed but not in the plan: $f"; exit 1; }
done
dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
just check
```

The second script, at the work commit only:

```sh
set -eu
git rev-parse HEAD
status=$(git status --short)
test -z "$status"
```

The key search cannot see a key built at run time; where the double refuses, the suite
is the backstop, and step 2's `places.txt` is read for the rest; where it does not, the
search as step 2 extended it is all there is. The builder reads every marked line
against step 2's plan, and the hand-back quotes the list the marker check prints. The
`$base` controls assume S020's port at `base` still holds the keys T48 rewrites; if the
Gleam probe found T48's own step 7, step 1 has stopped and the user's answer says what
replaces them. The sentence controls read `233ce7b`, not `base`, so they hold in either
landing order of GD23 and GD24. The allowlist covers the work: the two `.scratch/` files
of Files touched change in the record commit, after the block's last run. The builder
runs each control first, and corrects a pattern, saying so under Departures, if one does
not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- The form, the place of the check, the refusal's name and order, the cap, the hyphen
  and the new rows are T43's and T48's; this ticket reads them at step 1.
- If GD24 lands first, `ids.gleam`'s comment and the guide's sentence already say what
  the consumer id checks; this ticket keeps that and changes only the keys' half. The
  same holds the other way round for GD24.
- If the check lives in the key types, every key the double's tests write is rebuilt
  (the figures of Context). The plan may find that size L understates it; the hand-back
  says so.
- A failure at step 1 caused by a T-ticket with no GD ticket of its own (a follow-up of
  T40, T42, T43 or T44 riding in the merge) has no owner in this series; step 1 stops
  and asks the user.
- **The one-ticket check's limits, which GD19 to GD24 share.** It opens a merge that is
  no pull request's one level only, and credits a pull request's merge by its subject:
  a pull request of T48's that itself merged another base ticket's branch, or a change
  made in a merge's conflict resolution, is not attributed apart. Ruled 2026-12-01: the
  limit stays, and this note documents it. At `5633aaf`, of the 37
  `Merge pull request` merges reachable from it, one, T13's #14 (`53fdb11`), holds an
  inner merge whose second parent was not on the mainline (`51212d5`); that inner
  merge brought only T13's own commits, and neither merge changed the specification or
  the catalog. Run from the repository root at `5633aaf`, this prints that one pair:

  ```sh
  for p in $(git rev-list --merges HEAD); do git log -1 --format=%s "$p" | grep -q '^Merge pull request' || continue; for m in $(git rev-list --merges "$p^1..$p^2"); do git merge-base --is-ancestor "$m^2" "$p^1" || echo "$p $m"; done; done
  ```

  A merge of `main`
  that brought T49's pull request is caught on two conditions, both in the block: the
  merge of `main` changes the specification or the catalog against its first parent
  (`touches "$s" || continue` skips it otherwise), and T49's pull request's merge sits
  on the first-parent line of that merge's second parent, the one level the block
  opens (`git rev-list --first-parent "$s^1..$s^2"`), and changes either file against
  its own first parent. The first row of step 1's controls, `merge 21389fd` bringing
  T35's pull request #49, is such a case.
