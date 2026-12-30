---
id: GD24
title: "Gleam double: a consumer id is a UUID, following T49"
status: todo
depends_on: [GD16, GD19]
parallel_with: []
branch: build-gleam-double
estimated_size: L
---

# GD24: Gleam double: a consumer id is a UUID, following T49

## Context

`tickets/T49-consumer-id-uuid.md` lands the maintainer's ruling of 2026-11-25 on the
consumer id, item 9 of "What this double raises that no `N`-note holds", and on the
publisher id if T45 keeps one (T49:36-62). A consumer id is a valid UUID:

- **The variant.** The RFC 9562 variant: the first hex digit of the fourth group is `8`,
  `9`, `a` or `b`. Any version is accepted, so the nil and the max UUID are refused, and
  versions 0 and 9 to 15 are not.
- **The text accepted.** Exactly 36 characters in the 8-4-4-4-12 form, hex digits in any
  case. Braces, `urn:uuid:`, the 32-digit form, whitespace and stray hyphens are refused.
- **Held and emitted.** Parsed to the 16-byte value, compared by value, never as the raw
  text, and emitted as lowercase text. Two spellings that differ only in case name one
  consumer. Version 7 is recommended in the handbook, not required.

T49 leaves nine points to the maintainer at its step 1 (T49:174-241), among them the
refusal, the publisher id, how the module states the rule, where the text check lives,
the dependency, and the new rows. The keys are not T49's: they are
`.scratch/gleam-double/GD23-key-format.md`'s, following T48. The lease id's text form is
T43's amendment of 2026-11-25 and its follow-up's, not this ticket's.

T49 names this double: its step 7, "The Gleam double, if the base holds it"
(T49:672-681), lists the 16-byte id or the guard, the parse and its own 36-character and
variant check, the refusal in `refusals.gleam`, the ids, the new tests, the interface
pin, the module comment of `ids.gleam`, the guide's sentence, `youid` and decision 0021
if step 1 took it, item 9, G68 and a row of the rulings table. T49 is not edited: this
ticket is that step, run on the branch that holds the double, and it follows the
specification as T49 lands it.

### The precondition

T49's specification and catalog change must be on `build-gleam-double` before step 2.
T49 branches from `main` (`tickets/CONVENTIONS.md` §11, lines 706-709), and `main`
(`611a86e1bf72cd5db20a68d61ed6dab6efa42fcc`) holds neither `double/` nor `gleam-double/`
(`git ls-tree --name-only main -- double gleam-double` prints nothing at `233ce7b`;
T49:397-398 records the same). So on `main` T49's step 7 is skipped, and the Gleam work
falls to this ticket after a merge the user authorises brings T49's change here. That
merge brings no other behaviour-changing base ticket (T39, T45, T46, T47 or T48); step 1
checks it.

T49 has `depends_on: [T43, T45]` (T49:5) and starts from T45's merged text. T45's
counterpart here is `.scratch/gleam-double/GD19-drop-joining.md`, which drops joining and
rewrites the tests that join, so this ticket runs after GD19: step 1 checks that GD19 is
`status: done`, and the merge probe stops if T45 landed before T49's merge while GD19
is not done. At `233ce7b`, `tickets/T43-caller-contract.md`,
`tickets/T45-drop-joining.md` and `tickets/T49-consumer-id-uuid.md` are each
`status: todo` (`rg -n '^status:' tickets/T43-caller-contract.md tickets/T45-drop-joining.md tickets/T49-consumer-id-uuid.md`).

### When T49 has already done the Gleam work

If T49 ran on a branch that held this double, it ran its own step 7, and the pull
request that brought it changed files under `gleam-double/`. Step 1 looks for that
(the Gleam probe). If it finds any, this ticket shrinks to checking that change against
"Decisions fixed" and catching the notes up: item 9, G68, a new row of the rulings
record GD16 adds, and the figures. Step 1 stops and tells the user before anything is redone, and
the user's answer, dated, decides what the rest of the steps do.

### What the double does today

Every place is the double at `233ce7b6ddf741a550dcb9e212e7c75d96ddf8da`, with a content
anchor for step 2, since GD13 to GD19 land first, and GD20 to GD23 may, and move lines.

| Place | At `233ce7b` | Anchor |
| --- | --- | --- |
| `ids.gleam`'s module comment: the specification "states no format, so each type here wraps any `String` and checks nothing" | `ids.gleam:1-5` | a1 |
| `ConsumerId(String)`, an open type with a public constructor; `PublisherId(String)`, which GD19 removes unless the landed specification keeps a publisher id | `ids.gleam:13-17`, `:7-11` | a2 |
| The defect texts that take the consumer id's `String` out by matching it | `internal/pull.gleam:125`, `internal/settle.gleam:316`, `:385` | a3 |
| The refusals that carry a `ConsumerId` | `refusals.gleam:11-47` | a4 |
| The answers that carry one | `answers.gleam` | a5 |

The anchors, one `rg` pattern each:

```text
a1: ^//// The ids and keys a caller names
a2: pub type (ConsumerId|PublisherId) \{
a3: let ConsumerId\(
a4: consumer_id: ConsumerId
a5: ConsumerId
```

All under `gleam-double/src/pachinko_double/`; `rg -c 'ConsumerId' gleam-double/src`
names 11 files at `233ce7b`, `internal/identity.gleam` among them, which GD19 removes.
The tests, under `gleam-double/test/`:

| Place | At `233ce7b` | Anchor |
| --- | --- | --- |
| `consumers(count)`, which builds the ids `c1` to `c<count>` at run time as `"c" <> int.to_string(n)` | `competing_test.gleam:107-110` | a6 |
| `id_types()` and `ids_vocabulary()`, "the five id types, each with one constructor of its own name" | `interface_test.gleam:1108-1124` | a7 |
| `string_list()`'s `ids` row, `"ConsumerId(String)"` among the five; its total, 32; and the header's claim that the 32 lines that name `String` "hold no id" | `interface_test.gleam:2000-2003`, `:2037`, `:24` | a8 |
| The refusals' vocabulary pin | `interface_test.gleam:1067-1083` | a9 |
| The counts: 93 scenarios, 32 rules, 35 invariants | `support/coverage.gleam:29-33` | a10 |

The anchors, one `rg` pattern each:

```text
a6: fn consumers\(
a7: fn (id_types|ids_vocabulary)
a8: vocabulary_path\("ids"\)|== 32$|hold no id
a9: fn refusals_vocabulary
a10: ^pub const expected_
```

The figures at `233ce7b`, each with the command that recomputes it from the repository
root. Step 1 reruns each: GD19 rewrites the tests that join, and GD20 to GD23 may land
first, so each moves.

| Figure at `233ce7b` | Command |
| --- | --- |
| `expected_scenarios = 93`, `expected_rules = 32` and `expected_invariants = 35` at `coverage.gleam:29`, `:31` and `:33` | `rg -n '^pub const expected_' gleam-double/test/support/coverage.gleam` |
| 11 files under `gleam-double/src` name `ConsumerId`, `internal/identity.gleam` among them | `rg -l 'ConsumerId' gleam-double/src \| wc -l` |
| The `ids` row of `string_list()`: `"PublisherId(String)", "ConsumerId(String)", "PocketKey(String)",` and `"RecordKey(String)", "LeaseId(String)",` | `sed -n 2000,2003p gleam-double/test/interface_test.gleam` |
| The run-time ids, `["c" <> int.to_string(n), ..ids]` at `competing_test.gleam:109` | `sed -n 105,110p gleam-double/test/competing_test.gleam` |
| `ConsumerId(` written 656 times in 25 files (T49:363 counted the same at `e92abc1`) | `rg -o 'ConsumerId\(' gleam-double/src gleam-double/test gleam-double/README.md \| wc -l`, and `rg -l` with the same pattern and paths, counted |
| T49's consumer-id search prints 605 lines under `gleam-double/test`, 23 under `gleam-double/README.md` and 0 under `gleam-double/src` (T49:413-414 and 422 counted the same at `e92abc1`) | Verification's search, run once per path, each count `rg -n --pcre2 "$idre" <path> \| wc -l` |
| T49's seven in-tree positive controls (T49:821-827) over the three Gleam paths: the `ConsumerId("` form's and the `.pull(`, `.ack(` family's find a line (exit 0), the other five find none (exit 1) | those seven `rg -q` lines, with `trees`, `ids`, `fields`, `paths`, `binds` and `names` as Verification sets them, each followed by `echo "exit $?"` |
| Each of the 23 guide lines the search prints sits inside a fenced `gleam` block: the command prints `23 23` | the `fences` lines below |

In the table the `|` inside a command is escaped for Markdown; the command itself takes a
bare `|`. The search is T49's (T49:770-789), and its hand-made control T49's too
(T49:790-819). Over the three Gleam paths at `233ce7b` the control prints lines 1 to 20,
and two of T49's seven in-tree positive controls find a line, the `ConsumerId("` form
and the `.pull(`, `.ack(` family; the other five find none, since no Gleam file writes a
JSON `"consumer_id":` field, a `/consumers/` path, a binding named `consumer` or
`consumers` assigned a string literal, a printed `lease:` or `dead letter:` line, or a
bare helper call such as `consumer("…")`. So Verification keeps the two that find a
line, and takes its last control from the base's text. Each of the 23 lines under
`gleam-double/README.md` (from `:505` to `:1234`) sits inside a fenced `gleam` block,
which `guide_test`'s drift check reads against its source.

The `fences` lines, with `idre` as Verification sets it, from the repository root. They
print how many lines the search finds in the guide, and how many of those sit inside a
fence opened `gleam`:

```sh
hits=$(rg -n --pcre2 "$idre" gleam-double/README.md | cut -d: -f1 | tr '\n' ' ')
awk -v want=" $hits" '/^[[:space:]]*```/ { if (!inb) { inb = 1; g = ($0 ~ /^[[:space:]]*```gleam/) } else inb = 0; next } index(want, " " NR " ") { n++; if (inb && g) in_g++ } END { print n + 0, in_g + 0 }' gleam-double/README.md
```

The guide, `gleam-double/README.md`: "Each id and key is a type of its own in
`ids.gleam`, which wraps the specification's `String` and checks nothing (G68)"
(`:141-143`). The notes, `gleam-double/SPEC-NOTES.md`: item 9 of "What this double raises
that no `N`-note holds" (`:203-218`), already marked ruled on 2026-11-25; G68
(`:2601`); and the table under "The maintainer's rulings, followed" (`:43`), which GD16
rebuilds as the rulings record, whose row for 2026-11-25 is row 23. The toolchain:
`gleam-double/gleam.toml` names `gleam_stdlib`, `gleam_erlang`, `gleam_otp` and, for the
tests, `simplifile`, and decision 0021 says "nothing else is added without amending this
record" (`docs/decisions/0021-gleam-double-toolchain.md:53-54`); `gleam_stdlib` is 1.1.0
in `gleam-double/manifest.toml:13`.

### What the merge does to `just gleam-double`

`gleam-double/test/support/coverage.gleam` reads the specification and the catalog on
every run. T49's step 8 adds catalog rows for the refusal, the any-version rule and one
consumer under two spellings, each at the catalog's next free id (T49:237-240,
682-685), so after the merge the coverage check faults whatever the double does: "the
catalog holds N scenarios, and the check expects 93" (or the count GD19 to GD23 left),
and "`<id>` has no test tagged Scenario(\"`<id>`\") that passed" for each new row. If
T43's form for a named refusal is a rule, the rule count faults too. A changed title
moves no count: the parser reads a row's id and not its title
(`coverage.gleam:309-326`). Every existing test still passes against the unchanged
double, whose consumer ids check nothing, so the red this ticket needs comes from the new
rows' ports and the refusal tests.

A tag runs ahead of its row only at a fault: the coverage check rejects a scenario tag
the catalog does not hold, whether its test passed or failed
(`gleam-double/test/support/coverage.gleam:95-121`,
`gleam-double/test/coverage_test.gleam:175-186`, at `233ce7b`). T49's step 8 lands its
rows as T48's does (T49:684-685); in this double a tag ahead of its row fails. So each port is tagged
only with an id the merged catalog holds, and no port is written before the merge brings
its row.

## Goal

A consumer id that is not a valid UUID under the ruling (empty, a name, the nil or the
max UUID, braced, a URN, 32 digits without hyphens, with whitespace or a stray hyphen) is
refused in the Gleam double where the landed specification and T49's step 1 put the
text check, under the name and in the order step 1 fixed, and the refusal changes
nothing; where the double takes 16 bytes only, the text forms are the service's, and
its constructor from 16 bytes refuses what point 4 landed, and nothing else. A
valid UUID of any version is accepted, held as its 16 bytes or checked by a guard as
step 1 fixed, compared by value and rendered lowercase; two spellings that differ only
in case are one consumer. No test, fixture or guide block uses a consumer id that is not
a valid UUID except on a line marked `id-format: refused` in a test that pins the
refusal, and no text under `gleam-double/` says a consumer id checks nothing where that
is no longer true.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules | None, unless T43's form for a named refusal is a rule; fixed at step 1 |
| Scenarios | Each row T49 adds, fixed at step 1 |

## Decisions fixed in this ticket

These hold whatever T49's step 1 answered:

- **The double follows the landed specification**, not this ticket's reading of T49.
  Where the two differ, the specification wins, and the hand-back says where.
- **The rule is T49's:** 36 characters in the 8-4-4-4-12 form, hex digits in any case,
  the RFC 9562 variant, any version; held as the 16-byte value, which the ruling fixes
  (T49:53-55, 202), unless T49's landed text says the double keeps the text behind a
  guard (the next list); compared by value; written lowercase. No version check, no
  version 7 requirement.
- **The parse is written by hand over `gleam_stdlib`.** `youid` would need decision 0021
  amended and the network recipe `just gleam-double-deps`, so it is taken only with the
  user's go-ahead, asked at step 1 if T49's hand-back chose it for the double. Either
  way the double makes its own check: `youid`'s `from_string` takes the URN and the
  32-digit form and skips `-` anywhere (T49:149-151).
- **The parse checks the whole form before it decodes anything.** Exactly 36
  characters, `-` at offsets 8, 13, 18 and 23 and nowhere else, then 32 hex digits in
  either case, then the variant. It never strips or skips a hyphen first: that is the
  leniency T49 lists under "The parsers accept more than the ruling" (T49:136-159). One
  form to weigh, not a ruling: match the text's UTF-8 bytes against a bit-array pattern
  of five fixed-size segments separated by `-`, then decode each with `gleam_stdlib`'s
  `bit_array.base16_decode`. Whether that function accepts lowercase digits is
  unverified at `gleam_stdlib` 1.1.0; a test pins it, or the parse checks each digit
  itself.
- **The refused case is shown by the whole state.** Each text refusal test, one per
  refused form of the Goal where the double refuses text, asserts the answer step 1
  fixed and compares the owner's complete snapshot before and after with the lease-id
  draws counted, whether the refusal comes from the owner or from a parse before any
  trigger reaches it. Each literal that is not a valid UUID sits on a line that carries
  `// id-format: refused`. Byte-constructor refusals are apart from these: where point
  4 landed a 16-byte constructor that refuses, one test per class or value point 4's
  landed answer names as refused, each built from one representative value, pins the
  refusal; such a test builds its bytes without text, and a line of it that writes one
  as text carries the marker too.
- **The accepted cases, by branch** (T49's Acceptance criteria, and its step 4 for the
  library, T49:642-655). Where the double parses text: versions 0, 4, 7 and 15
  accepted; the nil and the max refused; a pull under one spelling and an ack under
  another that differs only in case act on one lease; the rendering is lowercase. Where
  the double takes bytes only: the constructor from 16 bytes behaves as point 4
  landed, a valid value of versions 0, 4, 7 and 15 is accepted, and the rendering is
  lowercase; the text forms are the service's, and no text test is ported.
- **No helper maps an old name to a UUID.** Each id the tests and the guide write
  becomes a UUID literal or a named constant whose value is one (T49:445-447); a helper
  that maps `"c1"` to a UUID leaves `c1` in place and keeps the search red. The run-time
  ids of `competing_test.gleam:109` become valid UUIDs built at run time.
- **The consumer-id search prints nothing at the close but marked lines.** It is T49's
  (T49:770-789), its `trees` cut to the three Gleam paths.
- **The guide's blocks move with their source.** The lines the search prints under
  `gleam-double/README.md` (23 at `233ce7b`, before GD19; step 1 records the count and
  their fences at the base) sit in fenced blocks `guide_test` checks, so each block is
  rewritten in the stage that rewrites the line it copies.
- **The texts that say a consumer id checks nothing say what is true:** `ids.gleam`'s
  module comment, the guide's sentence, G68 and item 9. Each still says of the keys and
  the lease id whatever is true of them when this ticket lands, since GD23 may land
  before or after it (T49:676-677).
- **The interface pin stays strict.** If `ConsumerId(String)` goes, `string_list()`
  loses that line, and a parse from text in `src/` adds a line that names `String` and
  takes an id's text, which the header's "hold no id" sentence then does not describe.
  The plan names the rows the list gains and loses and the sentence that replaces the
  header's; the total follows the list.
- **The rulings record GD16 creates gains a new row** for the consumer id's half of the
  2026-11-25 ruling: landed by T49 at the merge commit step 1 records, and in the Gleam
  double by this ticket, its last cell "In the module" for the consumer id. T49's step 7
  asks for a row (T49:681), and GD16's open point "A later row" gives each landed half
  one. Row 23, whose last cell says the Gleam ticket follows the T-ticket, is not updated
  in place; its cell changes only if a later ruling changes what it records. The row's
  layout and date are GD16's landed form, read at step 1.

Step 1 fixes these from the landed text, each with its path and line:

- **Where the text check lives, and how the id is held** (T49's points 4 and 3). The
  stored form is the landed answer to point 4: the ruling fixes the 16-byte value
  (T49:53-55, 202), whatever form the module states it in. A module in Form A, a
  `requires` on every consumer rule, is a guard in the module; it is no answer on how the
  double holds the id. The Gleam form follows the landed answer (inference; T49:202-212
  and 672-676):

  | Landed as | In the double |
  | --- | --- |
  | The library parses text and refuses (a parse on `ConsumerId`, as `LeaseId` has `ParseLeaseIdError`) | `ConsumerId` holds the 16 bytes, an opaque type; `ids.gleam` gains the parse from text, with its own checks, and a lowercase rendering; the refusal is named as the library's, in `refusals.gleam` if the library's is a queue refusal; the constructor from 16 bytes refuses what point 4's landed answer says it refuses, and nothing else. Every construction and match site changes, the defect texts render the id |
  | The service edge alone parses, and the library builds `ConsumerId` from 16 bytes only | `ConsumerId` holds the 16 bytes, built by a constructor that refuses what point 4's landed answer says it refuses, and nothing else; no parse from text under `src/`. The tests build their ids from named constants through test support, and the text refusals are the service's, not ported here |
  | T49's landed text says, in its hand-back or its step 7 as run, that the double keeps the id as text behind a guard | `ConsumerId(String)` stays. Each Pull, mark, renew and release row, and the lease read, gains the guard, apart from any restated selection; each no-guard answer gives the refusal in the order step 1 fixed. Two spellings compare by value: a guard or lookup compares the parsed 16 bytes, never the text (T49's "A raw-text comparison left behind") |

  The third row applies only where T49's landed text says so in words; Form A in the
  module alone does not. If the landed text answers none of the three, **stop** and ask
  the user. Record `held`: `bytes` for the first two rows, `text` for the third;
  `refuses`: `yes` if the double refuses any text, `no` if not; and `bytes_refuse`: `yes`
  if point 4's landed answer has the constructor from 16 bytes refuse any value, `no` if
  it refuses none or `held` is `text`.
- **Point 1**: the refusal's name, what it carries, and its place against the pull's
  limit (GD20's gap), the lease refusals and the lease read.
- **Point 2**: the publisher id. T49 reads a surviving publisher id as a wire field the
  specification does not name, checked at the service edge alone (T49:190-195); that
  reading holds here unless T49's landed step 1 extends the format to it in the module
  or the library (T49:556), and this ticket takes no decision on it. A decision on the
  wire alone is not pulled into the double. If GD19 left `PublisherId` in `ids.gleam`,
  it changes, and the search extends to it, only as far as that landed step 1 extends
  the format to it; otherwise it stays as it is. If GD19 left none, the point is moot
  here. The hand-back says which.
- **Point 6**: whether T49's hand-back chose `youid` for the double. If it did, **stop**
  and ask the user before anything is added.
- **The new rows' ids, titles and tests**, and any existing title that changes, from the
  landed catalog (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`). A row that
  names a wire test and no library test is not ported: stop and ask the user, since no
  test is tagged to a row it cannot run.
- **Order by bytes.** Every list in the double ordered or compared by consumer id
  (T49's "Order by bytes"); step 2 finds each and says whether anything observable
  depends on it.
- **The three counts**, read from the landed sources with the coverage check's own
  patterns (Verification).

The test-count change is fixed once, by step 2's plan, from the tests that plan names;
Acceptance and Verification use that number.

## Non-goals

- No change to `docs/`, `crates/`, `double/` or `tickets/`. T49 owns them; a finding in
  them goes to the user. If the user approves `youid`, decision 0021's amendment is the
  one exception, and the hand-back quotes the approval.
- No format for a pocket key, a record key or a lease id: the keys are GD23's, the lease
  id's text form T43's follow-up's.
- No version check, no version 7 requirement, and no claim that a UUID makes a consumer
  id secret (RFC 9562 §8, T49:56-60).
- No choice of the form, the refusal's name, its order or the dependency: step 1 reads
  them.
- No change to what any trigger answers for a valid consumer id.
- No change to `gleam-double/gleam.toml`, `gleam-double/manifest.toml` or the `Justfile`
  without the user's go-ahead for `youid`.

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
  prints Python. T49's own step 6, the Python double's, is read in its hand-back and
  commit messages only, and any Python excerpt or `double/` path a hand-back quotes is
  skipped, never used. T49's text names Python paths: those sentences are read as text,
  never followed to the files.
- **Rule 2.** Each row T49 adds is ported from the landed Rust test that owns it, and
  tagged once.
- **Rule 3.** The coverage check stays strict, at the landed sources' counts, and the
  spec note the rule asks for is the rulings record's new row for the consumer id's
  half, with G68 and item 9.
- **Rule 4.** A refusal changes nothing and reads no clock; the consumer-id refusal, if
  the double has one, is proved so by complete snapshots through the owner.
- **Series bindings.** One writer works in the tree at a time, and no gate runs beside a
  live writer. GD24 runs after GD19, and GD23 has no edge to GD19, GD20, GD21 or GD22;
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
  mkdir -p ai_tmp/review/GD24-<n>
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD24-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD24-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `ai_tmp/review/GD24-<n>/findings-<lens>.md` with `Source: last-message`
  as its first line. A runner polls on the process id or on `GD24-<n>/last-<lens>.md`,
  never the bare file name. A run that ends on a usage limit is an incomplete lens, never
  a clean one: the builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 at step 3, after the plan and before any edit, and 2 at
  step 8, before the work commit.
- The lenses are conformance and breakage. The conformance brief names this ticket's
  path, its "Decisions fixed in this ticket", `docs/specs/pachinko.allium` as landed,
  and T49's, T45's and T43's hand-backs. Checkpoint 1's brief is step 2's plan;
  checkpoint 2's is the diff from `base`.
- Two references, both recorded at step 1. `merge` is the merge commit that brought T49
  in: the upstream specification and catalog diffs are `merge^1..merge`, and the rulings
  record cites it. `base` is this branch's head at step 1, before any edit: checkpoint
  2's diff, the controls that read `base`, the scope check's diff and the baseline count come from
  it, so a GD ticket that landed after the merge is not in this ticket's diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/ids.gleam` | shared, own lines | The module comment; `ConsumerId` as step 1 fixed, its parse and rendering; `PublisherId` only as far as T49's landed step 1 extends the format to it in the module or the library (point 2) |
| `gleam-double/src/pachinko_double/refusals.gleam` | shared, own lines | The consumer-id refusal, if step 1 fixes one |
| `gleam-double/src/pachinko_double/internal/pull.gleam`, `internal/settle.gleam`, `internal/consuming.gleam` | shared, own lines | The guard and the no-guard answers, if `held` is `text`; the defect texts that render the id |
| The other modules under `gleam-double/src/` that build, match or order a consumer id | shared, own lines | As step 2's plan lists |
| `gleam-double/test/*.gleam` and `gleam-double/test/support/*.gleam` that write a consumer id | shared, own lines | The ids, the named constants, the refusal tests, the accepted cases, each new row |
| `gleam-double/test/interface_test.gleam` | shared, own lines | The refusals' and the ids' pins, `string_list()` and its header |
| `gleam-double/test/support/coverage.gleam` | shared, own lines | The three counts |
| `gleam-double/README.md` | shared, own lines | The sentence Context quotes (`:141-143` at `233ce7b`), the no-guard table if a refusal is added, and every fenced block that copies a changed line |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | Item 9, G68; the rulings record's new row for the consumer id's half |
| `gleam-double/gleam.toml`, `gleam-double/manifest.toml`, `docs/decisions/0021-gleam-double-toolchain.md` | shared, own lines, only with the user's go-ahead for `youid` | The package, its pin and its row |
| `.scratch/gleam-double/GD24-consumer-id-uuid.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD24's Status cell |

## Steps

Each red step quotes the failing test's name and message, or the compiler's error,
headed by the full commit id and "with uncommitted changes". Evidence goes under
`ai_tmp/gd/GD24/`.

1. **The precondition, the base and the baseline.** No edit in this step.
   - Probe the specification: its comment holds the words "consumer id is a UUID" on
     one line, as T49's step 3 lands it and its Verification's first search reads it.
     The control is `233ce7b`'s text, which holds none, and the same text with one line
     appended:

     ```sh
     old=$(git show 233ce7b6ddf741a550dcb9e212e7c75d96ddf8da:docs/specs/pachinko.allium)
     printf '%s\n' "$old" | rg -c -i 'consumer id is a UUID'; echo "exit $?"   # prints exit 1
     printf '%s\n-- A consumer id is a UUID: 36 characters.\n' "$old" | rg -c -i 'consumer id is a UUID'   # prints 1: only the appended line
     rg -n -i 'consumer id is a UUID' docs/specs/pachinko.allium; echo "exit $?"   # must print exit 0
     ```

     If the probe finds no such line, or `tickets/T49-consumer-id-uuid.md` is not
     `status: done` here, **stop** and tell the user.
   - Check that GD16 and GD19 are `status: done`. If either is not, stop.
   - Record the two references, and check the one-per-merge rule: a merge brings at most
     one behaviour-changing base ticket (T39, T45, T46, T47, T48, T49), and its GD ticket
     runs to green before the next such merge (ruled 2026-11-30 for the first four; T48
     and T49 added on 2026-12-01). Run the block as one `sh` script from the repository
     root; from Git it reads commit subjects and changed names only, never a file's text.
     `merge` is the first commit on this branch's first-parent line that contains the
     earliest merge of a pull request from T49's branch
     (`Merge pull request #N from <owner>/ticket/t49-consumer-id-uuid`) that changed the
     specification or the catalog. No ticket's `status:` line is read for it: a ticket's
     record commit can land after its work, in a later pull request. `base` is
     `git rev-parse HEAD` now, before any edit. Every first-parent step from `merge` to
     `base` that changed either file is attributed by the subject of the pull request's
     merge that brought it; a merge that is not a pull request's, such as a merge of
     `main` into this branch, is opened once and each first-parent step it brings is
     attributed in turn. A step of T49's prints `self`; of T39, T45, T46, T47 or T48, or
     of no pull request, `stop`; of any other ticket, `note`. A behaviour-changing base
     ticket that landed before `merge` is a `stop` unless its GD ticket is
     `status: done`. The block must print a `self` line and end `one base ticket: ok`. No
     `merge`, or any `stop` line, is a **stop**: tell the user, and edit nothing.

     ```sh
     self=49; others='39:GD22 45:GD19 46:GD20 47:GD21 48:GD23'   # T49; the other behaviour-changing base tickets, each with its GD ticket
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
     | `35` | `32:GD24 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | as above, then `stop T32 landed before the merge and GD24 is not done`; `stop`, exit 1 |
     | `32` | `34:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | one merge that brought two pull requests: `self 7a79743` and `stop c0f28e8 brings T34`; `stop`, exit 1 |
     | `32` | `35:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | the same merge with T34 not in the list: `note c0f28e8 brings T34`; `ok`, exit 0 |
     | `32` | `35:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 3acf093`, then a later merge brings T35: `stop c07ba216bac1d0fb99f71dfc150e22187d396112 brings T35`; `stop`, exit 1 |
     | `34` | `32:GD12` | `a4b8273a0d2af11ca7c8113f8c4bc9c25bbff66e` | `pr c0f28e8`, pull request #45, which moved no `status:` line (#47 moved it and changed neither file); `merge a4b8273`; `ok`, exit 0 |
     | `35` | `32:GD12` | `bd48a536095c8b0feee61317d51b627a3bee37d7` | `stop 836c631` and `stop 5e1e4f3`, each `brings no base ticket`: direct commits `e92abc1` brought; `stop`, exit 1 |

     With `base=$(git rev-parse HEAD)` before T49 lands, it prints
     `stop: no pull request of T49 changed the specification or the catalog` and exits 1.

     Record, too, every ticket file the merge changed
     (`git diff --name-only "$merge^1" "$merge" -- tickets/`) and which it moved to
     `done`.
   - **The Gleam probe.** Whether any pull request of T49's changed `gleam-double/`
     ("When T49 has already done the Gleam work"). From the repository root, as one `sh`
     script; it reads changed names only, checks each Git call, and ends on
     `gleam probe: none` (exit 0), `gleam probe: stop` (exit 1) or
     `gleam probe: git failed` (exit 2):

     ```sh
     self=49; dir=gleam-double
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
     such subject, and the probe does not see it. If it brought T49's specification or
     catalog change, the one-ticket check stops on it (no pull request of T49 changed
     either file, or a step that `brings no base ticket`). One that changed
     `gleam-double/` alone neither check sees, so step 1 reads T49's hand-back for
     whether its step 7 ran on a branch that held this double, and **stops** if it did,
     or if the hand-back does not say.
   - Read T49's hand-back, with T43's decision, T45's answers to its points 1 and 3, and
     the maintainer's dated answers to T49's nine points, and, as landed, the rule's
     statement, the Vocabulary's Consumer, the consumer triggers and any refusal. Diff
     `docs/reference/testing.md` across the merge
     (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`) for every new or
     retitled row. Read the landed Rust tests that own them, for their setup, steps and
     assertions only. The UUID probe and `status: done` only say that a line holds the
     words and that a ticket closed; the line may be a comment on a proposal, and the
     merge a catalog change alone. **Stop** and tell the user if the landed module does
     not state the consumer id's rule in the form T49's hand-back names for point 3, or
     if the catalog diff across `merge` does not carry every row T49's hand-back names.
     A later pull request can change the catalog after `merge`, so step 1 also reads
     those rows by id in the catalog at `base`, with `named` set to each row T49's
     hand-back names, space-separated, and **stops** if the block prints a
     `row … absent at base` line:

     ```sh
     test -n "$named" || { echo 'named is empty'; exit 1; }
     cat_base=$(git show "$base:docs/reference/testing.md")
     for id in $named; do
       printf '%s\n' "$cat_base" | rg -q "^\| $id \|" || { echo "row $id absent at base"; exit 1; }
     done
     echo 'rows at base: ok'
     ```

     Its controls run the same lines with `base` set to
     `233ce7b6ddf741a550dcb9e212e7c75d96ddf8da`: `named='S020'`, a row the catalog
     holds there, prints `rows at base: ok`, and `named='S020 S999'` prints
     `row S999 absent at base` and exits 1 (the catalog's last row there is S093).
   - Fix each item of the second list of "Decisions fixed", with its path and line, and
     record `held`, `refuses` and `bytes_refuse`.
   - Rerun each figure of "What the double does today" with its command, and quote each
     beside its value at `233ce7b`.
   - Run `just gleam-double` and `just check` on the untouched worktree. Quote each one's
     last line and the line `N tests run, M passed` (M is below N when the merge left
     failures), headed by `base`; `baseline` is N. `just check` stops at its first
     failing recipe: name that recipe, and attribute its failure apart from those
     `just gleam-double` prints. Record every failure, and attribute each to the
     T-ticket that caused it; this ticket owns only T49's. A failure can come from a
     T-ticket that has no GD ticket: a follow-up ticket that T40, T42, T43 or T44 writes,
     which changes the specification or the catalog, can ride in the merge, T43's
     follow-up for the lease id among them. T40 to T44 themselves change neither (none of their Files touched tables names `docs/specs/pachinko.allium` or `docs/reference/testing.md`: T40:266-279, T41:252-271, T42:341-351, T43:354-364, T44:218-230). If any failure is
     another T-ticket's, **stop** and ask the user: this ticket's Verification assumes it
     ends with `just gleam-double` green, and another ticket's failure is never fixed
     here.
2. **The plan.** Re-anchor every place of Context and record its line at the base. Run
   Verification's consumer-id search over the three Gleam paths and save its output as
   `ai_tmp/gd/GD24/ids.txt`, with the count per path. Save
   `rg -n 'ConsumerId' gleam-double/src gleam-double/test gleam-double/README.md` as
   `ai_tmp/gd/GD24/places.txt`, every construction, match and type site. Read every
   helper in `gleam-double/test/support/` that takes a consumer id, and every list of ids
   a test builds, the run-time ids among them; add a pattern for any shape the search
   misses (an id passed to a helper such as `ids.parse_consumer_id("worker")` is one),
   with its own control line it must find. Record them for Verification as `extra`, the
   added alternatives written out in full, one per line, and `extra_ctl`, each one's
   control line on the same line number; both are empty if step 2 adds none.
   Verification joins `extra` onto the search with `|`, and runs each alternative alone
   on its own control line. Record `pinning`, the test functions that pin a refusal,
   text or byte, and `byte_tests`, the tests of the byte constructor and the rendering,
   each entry as `path:function` with the path from the repository root as `rg -l`
   prints it (`gleam-double/test/pull_test.gleam:refuses_braced`), space-separated;
   `pinning` is empty if `refuses` and `bytes_refuse` are both `no`, and `byte_tests` if
   `held` is `text`. Record `planned`, every `.gleam` file the plan changes or adds, by
   its path from the repository root, space-separated.
   Write `ai_tmp/gd/GD24/plan.md`: the named
   constants and where they live; each test changed or added and the clause that moves
   it, and whether it is red or a control (step 4); the refusal cases and the accepted
   cases; the stages of step 5, each with the failures it expects, and each name a
   step-4 test uses that the double lacks, which stage 1 declares; the fenced blocks of
   the guide each stage changes; the pins, with `string_list()`'s rows and header; every
   list ordered by consumer id; the counts; and the test-count change, `delta`: the
   tests added less the tests removed, each named. This is the one place `delta` is
   fixed; Acceptance and Verification use it.
3. **Adversarial review, checkpoint 1** (conformance and breakage, on the plan).
   - Does the plan follow the landed specification, T45's answers and the maintainer's
     answers to T49's nine points, and nothing T49 left open?
   - Does the parse refuse every form the Goal lists, and accept versions 0, 4, 7 and
     15, without stripping or skipping a hyphen?
   - Can two spellings of one UUID name two consumers anywhere?
   - Does any test lose an assertion the ruling does not move?
   - Are the counts and the test-count change derived from the landed sources?
4. **Red, and the controls.** Add, before any code changes, the refusal tests and the
   accepted cases of "Decisions fixed" for the branch step 1 recorded, and each new
   row's port. Tag each with the catalog id step 1 fixed, or none. Gleam stops at the
   first compile error, so the red comes in two runs. First add the tests that build
   against today's double and run `just gleam-double`: where the double will refuse
   text (`refuses` is `yes`), each text refusal test fails on an id the unchanged double
   accepts (a lease made, a different snapshot or answer), and the two-spellings test
   on two leases; quote each. Then add any test that names something the double does
   not have yet, such as the parse, the byte constructor, the rendering or the
   refusal's constructor, and run it again: quote the compiler's error, which is that
   test's red. Where the double takes bytes only (`held` is `bytes` and `refuses` is
   `no`), the red is that compiler error and the coverage faults step 1 quoted; no text
   refusal or two-spellings test is written. The controls pass against the unchanged
   double and are quoted as passing: a pull, an ack and a release under one valid UUID
   in lowercase.
5. **Green, in stages.** Each stage builds with `just gleam-double`, warnings as errors,
   and its failures are the ones the plan expects. `guide_test`'s drift check reads
   every fenced block of the guide against its source, so a stage that changes a line a
   block copies copies it into the guide in the same stage.
   1. **The names.** Declare every name a step-4 test uses that the double lacks, with
      each `case` arm the compiler then asks for.
   2. **The check, with the sites it breaks**, where step 1 put it. If `held` is
      `bytes`: the 16-byte `ConsumerId`, its byte constructor, the parse if the double
      has one, and the rendering in `ids.gleam`, with the named constants and every site
      `ids.txt` and `places.txt` list, in `src/`, `test/` and the guide's blocks, the
      run-time ids of `competing_test` among them, and the defect texts rendering the
      id, all in this one stage, since a changed type builds only with its callers. If
      `held` is `text`: the guard on each consumer row and the lease read, and the
      no-guard answers, in the order step 1 fixed; then, in the same stage or a later
      one that builds on its own, the named constants and every site the two files
      list. The guard is pure and reads the id before any time is asked for or any lease
      id drawn.
   3. **The pins.** In `interface_test.gleam`: the refusals' vocabulary, if a name was
      added; `id_types()`, `ids_vocabulary()`, and `string_list()`'s rows, total and
      header sentence, as the plan fixed. Each count in a test's name or comment follows
      the list it describes.
   4. **The counts.** Set `expected_scenarios`, `expected_rules` and
      `expected_invariants` to the landed counts. Run `just gleam-double-format`, then
      `just gleam-double`: green.
6. **The guide and the notes.** In `gleam-double/README.md`, rewrite the sentence
   Context quotes (`:141-143` at `233ce7b`, re-anchored by step 2) to say what the
   consumer id checks and what the keys and the lease id check at this commit, add the
   refusal to the no-guard table if one was added, and redraw
   each figure GD17 drew that the GD24 bullet of "Figures that later tickets must
   redraw" names, if GD17 has landed. In `gleam-double/SPEC-NOTES.md`, say in item 9 and
   G68 that the consumer id's half is ruled and landed, in GD16's form for an answered
   note; add the rulings record's new row for the consumer id's half; and, if GD18 has landed, redraw its
   figures as the first acceptance criterion says. Cite T49 by path, never a line of a
   Python file. Run `just gleam-double` and `just check-docs`.
7. **Verification, before the commit.** Run Verification's first block on the
   uncommitted tree; it ends with `just check`, which compares against the tree it
   started from and so passes on uncommitted work.
8. **Adversarial review, checkpoint 2** (conformance and breakage, the diff from
   `base`). Can the gate pass while a consumer id that is not a valid UUID is still
   accepted where step 1 put the check in the double, or while two spellings of one UUID
   name two consumers? Is any unmarked non-UUID id left, or a marked line outside a test
   that pins the refusal? Does any comment or note still say a consumer id checks
   nothing where it no longer does? Could a probe print nothing while its claim is
   false?
9. **Commit and hand back.** Commit the work. Rerun both blocks of Verification at that
   commit, before any other edit, and quote them, headed by the full commit id. Set
   `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
   notes, and commit them.
   **Stop** before pushing or opening a pull request.

## Acceptance criteria

- Every figure GD17 and GD18 drew that this change touches is redrawn in the work
  commit. In the guide, what the GD24 bullet of "Figures that later tickets must redraw"
  under `GD17-guide-figures.md`'s Open points names; if that list holds no GD24 bullet
  at step 1, GD17's rule for the cascade (a node for each rule added, none for one
  removed, a renamed node renamed) decides, and the hand-back says so. In the notes,
  GD18's (its table of what each tracker redraws, under its Open points): a new node of
  the rulings lineage for the consumer id's row this ticket adds, and `R23` only if its
  own cell changed; no matrix label, since item 9 is no finding; and the row of "What
  each trigger answers" for each trigger whose answer the check changes, its answer cell
  read against the code. If GD17 or
  GD18 has not landed at the base, that half is void and the hand-back says so: a figure
  ticket that lands later draws the tree it finds.
- Step 1 quotes the probe, T49's status, T43's decision, T45's answers and the
  maintainer's answers as T49's hand-back quotes them, the full ids of `merge` and
  `base`, the one-ticket check's output, ending `one base ticket: ok`, the Gleam probe's
  output, the rows check's output, ending `rows at base: ok`, the figures rerun and the
  baseline, and attributes every baseline failure.
- Where the double refuses text (`refuses` is `yes`), each refused form of the Goal is
  refused with the name step 1 fixed, the complete snapshot is equal before and after,
  and no lease id is drawn; each case is pinned by a test quoted red at step 4.
- Where the double parses text, versions 0, 4, 7 and 15 are accepted, the nil and the
  max refused, the rendering is lowercase, and a pull under one spelling and an ack
  under another that differs only in case act on one lease.
- Where `held` is `bytes`, the tests step 2 named in `byte_tests` pin the constructor
  from 16 bytes as point 4 landed, each class or value point 4's landed answer names as
  refused (if any) with one representative value and the whole state, and the
  lowercase rendering; each is quoted red at step 4.
- The consumer-id search over the three Gleam paths, as step 2 extended it, prints
  nothing; every line marked `id-format: refused` in those paths is under
  `gleam-double/test`, in a test step 2 named in `pinning`, and the hand-back lists
  them with their tests.
- No text under `gleam-double/` says a consumer id checks nothing, or that the
  specification states no format for it, where that is no longer true.
- `just gleam-double` passes, the coverage check strict at the landed counts, its test
  count the baseline's plus step 2's change. If step 1 stopped on another T-ticket's
  failures, the user's answer is quoted, dated, in the hand-back.
- No package is added without the user's go-ahead, quoted, dated, in the hand-back.
- The rulings record holds a new row that says the consumer id's half landed, and item
  9 and G68 say what landed.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as two `sh` scripts from the repository root; `set -eu` stops each at the first
command that fails. The first runs at step 7, on the uncommitted tree, and again at the
work commit; the second, the clean-tree check, runs at the work commit only. `base` is
the branch head step 1 records, `baseline` the tests run that step 1 quoted, `delta` the
change step 2 fixed, `held`, `refuses` and `bytes_refuse` as step 1 recorded them,
`extra`, `extra_ctl`, `pinning`, `byte_tests` and `planned` as step 2 recorded them,
and `youid` `yes` only with the user's go-ahead, else `no`; set all twelve before the
first script, the first four of step 2 empty where it says so. Every probe that passes
by finding nothing follows a positive control. Only `printf` feeds a pipe.

```sh
set -eu
git cat-file -e "$base^{commit}"
test -n "$baseline"; test -n "$delta"; test -n "$held"; test -n "$refuses"; test -n "$bytes_refuse"; test -n "$youid"; test -n "$planned"
if test "$refuses" = yes || test "$bytes_refuse" = yes; then test -n "$pinning"; fi
test "$held" = text || test -n "$byte_tests"
git rev-parse HEAD
run=$(just gleam-double)
printf '%s\n' "$run" | tail -n 3
ran=$(printf '%s\n' "$run" | rg -o '^[0-9]+ tests run, [0-9]+ passed$')
test "$ran" = "$((baseline + delta)) tests run, $((baseline + delta)) passed"

# The module states the rule. The control is 233ce7b's text, which holds no
# such line, with one line appended.
old=$(git show 233ce7b6ddf741a550dcb9e212e7c75d96ddf8da:docs/specs/pachinko.allium)
probe=$(printf '%s\n-- A consumer id is a UUID: 36 characters.\n' "$old" | rg -c -i 'consumer id is a UUID')
test "$probe" -eq 1
rg -q -i 'consumer id is a UUID' docs/specs/pachinko.allium

# T49's consumer-id search (T49:770-789), its trees cut to the double's three,
# with step 2's patterns (`extra`, one per line) joined on with `|`, and T49's
# hand-made control (T49:790-819), run on the imported search alone (`idre0`),
# which prints lines 1 to 20 and none of 21 to 25. Each added pattern is then
# run alone on its own line of `extra_ctl`, the same line number, and finds it;
# a blank line in `extra`, which would join on an empty alternative that finds
# every line, fails. If GD19 left
# `PublisherId` and T49's landed step 1 extends the format to the publisher id
# in the module or the library, use T49's commented line for `ids` to `names`
# instead; a publisher id checked on the wire alone leaves it out.
trees='gleam-double/src gleam-double/test gleam-double/README.md'
ids='ConsumerId'; fields='consumer_id'; paths='consumers'; binds='consumers?'; names='consumer|nacked_by'
h='[0-9a-fA-F]'
uuid="$h{8}-$h{4}-$h{4}-[89abAB]$h{3}-$h{12}"
bad="\"(?!$uuid\")[^\"]*\""
keep='^(?!.*id-format: refused)'
s1="($ids)(::new|::parse)?\\(&?$bad"
s2="\"($fields)\" *: *$bad"
s3="/($paths)/(?![{\$]|$uuid([/ \"\`?]|\$))[^/ \"\`)'{]+|/($paths)/(?=[/ \"\`?]|\$)"
s4="\\.(pull|try_pull|lease|lease_view|ack|nack|renew|release)\\(&?$bad"
s5="(?i:$binds)[a-z_0-9]*\\b[^=]*= *[\\[(&]*(\"[^\"]*\", *)*$bad"
s6="^(lease|dead letter): .*\\b($names)=(?!$uuid\\b)[^,\\s)]+"
s7="\\b(consumer|marks|wait_for_lapse|until_no_lease)\\(([a-z_&]+, *)?$bad|(?<![.\\w])pull\\(\"(?![{])(?!$uuid\")[^\"]*\""
alt=$(printf '%s\n' "$extra" | paste -s -d '|' -)
idre0="$keep.*($s1|$s2|$s3|$s4|$s5|$s6|$s7)"
idre="$keep.*($s1|$s2|$s3|$s4|$s5|$s6|$s7${alt:+|$alt})"
probe=$(printf '%s\n' \
  'ConsumerId::new("c1")' \
  'ConsumerId("")' \
  '{"consumer_id": "worker-1", "record_key": "k"}' \
  'POST /consumers/c1/pull' \
  'fixture.pull("c1", 10)' \
  'client.ack("nobody", &lease, "k")' \
  'const CONSUMERS: [&str; 3] = ["c0", "c1", "c2"];' \
  'lease: id=lease-1, pocket=pk, consumer=c1, status=active' \
  'dead letter: pocket=pk, key=k, nacked_by=c1, nacked_at=20' \
  'let unknown = LeaseActionError::UnknownConsumer(consumer("nobody"));' \
  'assert_eq!(marks(client, "c1"), [marked("k", "nacked")]);' \
  'let (gone, answer) = pull("c1");' \
  'ConsumerId("0192D6C8-0000-7000-8000-0000000000010")' \
  'ConsumerId("{0192d6c8-0000-7000-8000-000000000001}")' \
  'ConsumerId("00000000-0000-0000-0000-000000000000")' \
  'ConsumerId("ffffffff-ffff-ffff-ffff-ffffffffffff")' \
  'ConsumerId("0192d6c8000070008000000000000001")' \
  'ConsumerId("urn:uuid:0192d6c8-0000-7000-8000-000000000001")' \
  'POST /consumers//pull' \
  'GET /consumers/' \
  'ConsumerId::new("c") // id-format: refused' \
  'assert_eq!(refused(pull("{}"), 400), "bad_request"); Lease(id=lease_id, consumer=consumer, status=status)' \
  'ConsumerId("0192d6c8-0000-7000-8000-000000000001"), ConsumerId::new("4B1C5F0E-2A7D-4C3E-BF10-6D2E8A7B9C01")' \
  'ConsumerId("00000000-0000-0000-8000-000000000000"), ConsumerId("00000000-0000-f000-b000-000000000000")' \
  '{"consumer_id": "0192d6c8-0000-7000-8000-000000000001"}, /consumers/{consumer_id}/lease, /consumers/0192d6c8-0000-7000-8000-000000000001/pull' | rg -c --pcre2 "$idre0")
test "$probe" -eq 20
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
# 233ce7b; T49's other five find none there (Context).
old=$(git show "$base:gleam-double/test/pull_test.gleam")
probe=$(printf '%s\n' "$old" | rg -c "($ids)(::new)?\\(\"")
test "$probe" -gt 0
probe=$(printf '%s\n' "$old" | rg -c '\.(pull|lease|ack|nack|renew|release)\(')
test "$probe" -gt 0
# The base's tests held ids that are not UUIDs; none is left.
probe=$(printf '%s\n' "$old" | rg -c --pcre2 "$idre")
test "$probe" -gt 0
if rg -n --pcre2 "$idre" $trees; then exit 1; else test "$?" -eq 1; fi

# The marked lines, over the three trees. Where the double refuses text or
# its byte constructor refuses a value, none sits outside `gleam-double/test`,
# each is inside a test step 2 named in `pinning`, as `path:function`, and
# where it refuses text there is one at least: `fnof` prints the function each
# marked line sits in, `-` for a line outside any function, which a `}` in the
# first column ends. Where it refuses neither, there is none. The control holds
# a marked line in a test, one in a helper, and one at the top level after
# both. `inlist` says whether a space-separated list holds a word whole; its
# control credits a test in the file `pinning` names, and not a function of
# the same name in another file.
mark='id-format: refused'
fnof='/^(pub )?fn [a-z_0-9]+\(/ { f = $0; sub(/^(pub )?fn /, "", f); sub(/\(.*/, "", f) } /^}/ { f = "" } index($0, m) { print (f == "" ? "-" : f) }'
probe=$(printf '%s\n' 'fn refuses_braced() -> List(String) {' '  let c = ConsumerId("{x}") // id-format: refused' '}' 'pub fn helper(x) {' '  ConsumerId("") // id-format: refused' '}' 'const c = ConsumerId("c") // id-format: refused' | awk -v m="$mark" "$fnof" | tr '\n' ' ')
test "$probe" = "refuses_braced helper - "
inlist() { case " $1 " in *" $2 "*) return 0 ;; *) return 1 ;; esac; }
inlist 'gleam-double/test/pull_test.gleam:refuses_braced' 'gleam-double/test/pull_test.gleam:refuses_braced'
if inlist 'gleam-double/test/pull_test.gleam:refuses_braced' 'gleam-double/test/settle_test.gleam:refuses_braced'; then exit 1; fi
if test "$refuses" = yes || test "$bytes_refuse" = yes; then
  if rg -n -F "$mark" gleam-double/src gleam-double/README.md; then exit 1; else test "$?" -eq 1; fi
  if test "$refuses" = yes; then
    files=$(rg -l -F "$mark" gleam-double/test)
  else
    files=$(rg -l -F "$mark" gleam-double/test) || test "$?" -eq 1
  fi
  for f in $files; do
    for t in $(awk -v m="$mark" "$fnof" "$f"); do
      if inlist "$pinning" "${f}:${t}"; then printf '%s\n' "${f}:${t}"; else echo "marked line outside a pinning test: ${f}:${t}"; exit 1; fi
    done
  done
elif rg -n -F "$mark" gleam-double; then exit 1; else test "$?" -eq 1; fi

# Where the id is 16 bytes, each test step 2 named for the byte constructor and
# the rendering is defined in the file its `path:function` entry names, under
# `gleam-double/test`. `defines` says whether a text defines a function; its
# control finds `renders_lowercase` in a text that defines it, and not in one
# that defines only another function.
defines() { printf '%s\n' "$1" | rg -q "^(pub )?fn $2\\("; }
defines 'fn renders_lowercase() -> List(String) {' renders_lowercase
if defines 'fn renders_upper() -> List(String) {' renders_lowercase; then exit 1; fi
for e in $byte_tests; do
  p=${e%:*}; t=${e##*:}
  case $p in gleam-double/test/*.gleam) ;; *) echo "byte test outside gleam-double/test: $e"; exit 1 ;; esac
  defines "$(cat "$p")" "$t" || { echo "byte test not defined in its file: $e"; exit 1; }
done

# A 16-byte id leaves no `ConsumerId(String)`; the control is the base's
# `ids.gleam`, which holds it once.
if test "$held" = bytes; then
  old=$(git show "$base:gleam-double/src/pachinko_double/ids.gleam")
  probe=$(printf '%s\n' "$old" | rg -c '^\s*ConsumerId\(String\)$')
  test "$probe" -eq 1
  if rg -n '^\s*ConsumerId\(String\)$' gleam-double/src; then exit 1; else test "$?" -eq 1; fi
fi

# `ids.gleam` and the guide name the UUID. If the base still held 233ce7b's
# sentences (GD23 not yet landed), they are gone now; the `if` is the
# positive control. The sentences wrap, so each pattern spans a line break.
printf 'A consumer id is a UUID\n' | rg -q 'UUID'
rg -q 'UUID' gleam-double/src/pachinko_double/ids.gleam
rg -q 'UUID' gleam-double/README.md
said='states no format, so each type here wraps any `String` and\s*\n////\s*checks nothing'
old=$(git show "$base:gleam-double/src/pachinko_double/ids.gleam")
if printf '%s\n' "$old" | rg -U -q "$said"; then
  if rg -U -n "$said" gleam-double/src/pachinko_double/ids.gleam; then exit 1; else test "$?" -eq 1; fi
fi
said='Each id and\s+key is a type of its own in `ids\.gleam`, which wraps the specification.s `String` and\s+checks nothing'
old=$(git show "$base:gleam-double/README.md")
if test "$refuses" = yes && printf '%s\n' "$old" | rg -U -q "$said"; then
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
# differs from `base`, tracked or new, is in the list, and `youid`'s three files
# are in it only with the user's go-ahead; every `.gleam` one is in step 2's
# `planned`. The first control holds one name in the list and two outside; the
# second, one planned module and one unplanned.
allow='^gleam-double/(src|test)/.*\.gleam$|^gleam-double/(README|SPEC-NOTES)\.md$'
if test "$youid" = yes; then
  allow="$allow|^gleam-double/(gleam|manifest)\\.toml\$|^docs/decisions/0021-gleam-double-toolchain\\.md\$"
fi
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

The search cannot see an id built at run time. Where the double refuses text, a test
that builds a refused id from text fails; where `held` is `bytes` and `bytes_refuse` is
`yes`, so does one that builds a value the byte constructor refuses; where neither
holds, the suite is no backstop. Step 2's `places.txt` is read for the rest, with the
search as step 2 extended it. The builder reads every marked
line against step 2's plan, and the hand-back quotes the list the marker check prints.
The `$base` controls assume the base's `pull_test.gleam` still writes ids that are not
UUIDs; if the Gleam probe found T49's own step 7, step 1 has stopped and the user's
answer says what replaces them. The allowlist covers the work: the two `.scratch/`
files of Files touched change in the record commit, after the block's last run. The
builder runs each control first, and corrects a pattern, saying so under Departures, if
one does not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- The form, where the check lives, the refusal's name and order, the publisher id, the
  dependency and the new rows are T43's, T45's and T49's; this ticket reads them at
  step 1.
- If GD23 lands first, `ids.gleam`'s comment and the guide's sentence already say what
  the keys check; this ticket keeps that and changes only the consumer id's half. The
  same holds the other way round for GD23.
- Every consumer id the double's tests and guide write is rewritten (605 and 23 lines at
  `233ce7b`, before GD19; step 1 records the counts at the base). The plan may find
  that size L understates it; the hand-back says so.
- A failure at step 1 caused by a T-ticket with no GD ticket of its own (a follow-up of
  T40, T42, T43 or T44 riding in the merge, T43's lease-id follow-up among them) has no
  owner in this series; step 1 stops and asks the user.
- **The one-ticket check's limits, which GD19 to GD24 share.** It opens a merge that is
  no pull request's one level only, and credits a pull request's merge by its subject:
  a pull request of T49's that itself merged another base ticket's branch, or a change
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
  that brought T48's pull request is caught on two conditions, both in the block: the
  merge of `main` changes the specification or the catalog against its first parent
  (`touches "$s" || continue` skips it otherwise), and T48's pull request's merge sits
  on the first-parent line of that merge's second parent, the one level the block
  opens (`git rev-list --first-parent "$s^1..$s^2"`), and changes either file against
  its own first parent. The first row of step 1's controls, `merge 21389fd` bringing
  T35's pull request #49, is such a case.
