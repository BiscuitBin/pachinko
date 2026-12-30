---
id: GD18
title: "Gleam double: figures for the notes"
status: todo
depends_on: [GD16]
parallel_with: []
branch: build-gleam-double
estimated_size: M
---

# GD18: Gleam double: figures for the notes

## Context

The facts below are those of commit `bd48a536095c8b0feee61317d51b627a3bee37d7`, and every
line number is a line at that commit. "SN" is `gleam-double/SPEC-NOTES.md`. GD13 to GD16
edit SN before this ticket starts, and GD16 writes the record this ticket draws, so step
1 finds every place again by its heading.

The notes hold no figure and no index by ticket. `rg -c '^```mermaid'
gleam-double/SPEC-NOTES.md` finds none (exit 1). The Python notes gained theirs in commit
`0ee8aeda1f4ff71607092186424ef3a6706185a4`, whose message reads: "The findings gain an
index of notes by ticket and heading, a lineage of the rulings, a matrix of which notes
each finding cites and a table of what each trigger answers. Notes that describe a
mechanism gain a Mermaid diagram, a table or one of four theme-aware SVGs under
double/diagrams/". Its two tables are input, as `double/SPEC-NOTES.md` is: the index by
ticket at `double/SPEC-NOTES.md:15`, and what each trigger answers at
`double/SPEC-NOTES.md:299`. This ticket rebuilds both from the Gleam notes and code, and
copies neither.

What SN holds on each subject:

- **The heading table** is SN:85-90, under `### How the notes are grouped` (SN:57): the
  four headings, with 34, 2, 22 and 10 notes, 68 in all. Each note gives the ticket that
  wrote it on its `**Ticket:**` line. Read with the program `index` in Verification, the
  notes split by ticket and heading as below; two `**Ticket:**` lines name a second ticket
  ("GD03, rewritten in GD04", "GD05, extended in GD06"), and the note is the first's.

  | Ticket | Agrees | Departs | No `N`-note | `impl-choice` |
  | --- | --- | --- | --- | --- |
  | GD01 | 4 | 0 | 0 | 2 |
  | GD02 | 7 | 1 | 5 | 2 |
  | GD03 | 6 | 0 | 2 | 3 |
  | GD04 | 5 | 1 | 7 | 2 |
  | GD05 | 3 | 0 | 4 | 1 |
  | GD06 | 9 | 0 | 3 | 0 |
  | GD12 | 0 | 0 | 1 | 0 |

- **The agreement table**, under `### Where the two readings agree` (SN:92), maps each of
  the Python double's fifteen findings to the notes that read it the same. Its third
  column names 44 finding-note pairs over 40 notes; G31, G37, G49 and G56 each sit under
  two findings. GD16 adds a fourth column, `Ruled`, with each finding's ruling.
- **The rulings record**, under `### The maintainer's rulings, followed` (SN:43), is
  GD16's: dated rows from 2026-11-18 to 2026-11-25, each saying where this double stands.
- **G50** (SN:1248-1284) says a version shed by a later publish takes the publish's
  `now`, and a held version shed at its lease's end takes `ended_at`. Its consequence, as
  N30's: for a held key, `shed_at` need not order its superseded versions by rank. The
  guide's walkthrough shows both stamps: in Scenario C, `Supersede` sheds `v3` at 18 ms
  when `v5` arrives (`gleam-double/README.md:1032-1047`); in Scenario D,
  `SupersedeUnsettledHeldVersion` sheds the unsettled `v1` at the lease's end, 1000 ms
  (`gleam-double/README.md:1272-1279`). The module's comment on `entity
  SupersededRecord` says the same (M:225-228, "shed_at ... does not order a key's
  versions ... rank orders a key's versions").
- **What a trigger answers** is spread over the notes and `answers.gleam`: a pull answers
  `Batch(consumer, lease, pocket, records)` or `NoPocketAvailable(consumer)`, and "every
  other trigger answers nothing" (`gleam-double/src/pachinko_double/answers.gleam:13-29`);
  a tick answers `TickReport(fired, lapsed, superseded, dead_letters)` (`:37-49`); the lease
  view is `LeaseView(pocket_key, expires_at, records)`, with no lease id (`:51-60`). The
  owner replies `Ok(Outcome(fired, answer))` to a trigger that succeeded
  (`gleam-double/src/pachinko_double.gleam:65-70`) and `Error(PartialTick(report,
  failure))` to a tick that stopped (`:75-77`). The notes on each: G03 (a join), G15 and
  G54 (a publish, a deferral), G22 (a pull, and a renew's reply at SN:759), G37 (a mark
  and a release), G56 and G59 (a tick), G31 (the lease view), G19 (the snapshot).

What checks read SN: `just check-docs` lints it with markdownlint and typos and runs
lychee offline over it; no test under `gleam-double/test/` reads it
(`rg -n 'SPEC-NOTES' gleam-double/test` names it only in comments about
`double/SPEC-NOTES.md`). Nothing validates or renders Mermaid (GD17's Context). No gate
checks an in-page link's fragment: typos ignores `](#...)` (`_typos.toml`), and lychee
runs `--offline` with no option to check fragments (inference from lychee's default, not
run).

## Goal

The notes show, in Mermaid figures drawn from the notes themselves, which notes each
finding rests on and how each finding was ruled, the lineage of the maintainer's rulings
as GD16 records them, and the order G50 describes for a key's shed versions. They gain an
index of the notes by the ticket that wrote them, and a table of what each trigger
answers in this double.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules (0) | none |
| Scenarios (0) | none |

## Decisions fixed in this ticket

The first group follows the series' rules. The builder does not reopen them.

- **Drawn from this double's notes, not copied.** The Mermaid source in `double/README.md`
  and the four `double/diagrams/*.svg` are off limits; the builder opens neither, and
  reads `double/README.md` for nothing. `double/SPEC-NOTES.md` is input, but its figures
  and its two tables are not copied: each figure and table here is built from SN, the
  Gleam code and the specification.
- **No new dependency** (`AGENTS.md`, invariant 9), so no Mermaid validator. Each figure
  is verified by the probes in Verification, which rebuild its content from SN and compare,
  by reading it against SN, and by checkpoint 2's conformance lens. Rendering on GitHub is
  an open point.
- **Docs only, lines added.** Only `gleam-double/SPEC-NOTES.md` changes in the work
  commit, and only by added lines: no sentence, table row or note changes. The test count
  is the base's.

The second group is this ticket's own design.

- **Three figures**, each a ```` ```mermaid ```` fence whose opening line is exactly that
  and whose first line is `flowchart LR`, the type the repository's Mermaid already uses.
  A label is a quoted string with no backtick; a line break is `<br/>`; no figure holds a
  link.

  | Figure | Where |
  | --- | --- |
  | The rulings lineage | `### The maintainer's rulings, followed`, after GD16's prose and before its table |
  | The finding-to-note matrix | `### Where the two readings agree`, directly after the table |
  | The shed order | G50, directly before its `` **`N`-note:** `` bullet |

- **Two tables**, each with plain note ids and no links, since no gate checks a fragment:

  | Table | Where |
  | --- | --- |
  | The notes by ticket | `### How the notes are grouped`, directly after the heading table |
  | What each trigger answers | `### Where the two readings agree`, after the matrix |

- **The lead-ins**, one before each figure and table, fixed here:

  ```markdown
  The lineage follows each ruling from the date it was made to where it stands: in the
  module and followed by a `GD` ticket, or recorded in a ticket that has not landed.
  ```

  ```markdown
  The matrix draws the table: each finding on the left, with how it was ruled, and an
  arrow to each note that reads it the same, grouped by the heading the note sits under.
  ```

  ```markdown
  The figure follows one key's versions into the superseded queue, with the walkthrough's
  times: a version shed by a later publish is stamped with that publish's `now`, and the
  held version shed at its lease's end with `ended_at`, so the queue's `shed_at` order
  need not be the versions' rank order.
  ```

  ```markdown
  By the ticket that wrote each note:
  ```

  ```markdown
  What each trigger answers in this double, the subject of finding 2. The ruling of
  2026-11-24 under finding 2, not in the module, gives a pull, a renew, an ack and a nack
  the lease's `expires_at` (`tickets/T43-caller-contract.md`, ruling 1). A trigger that
  fails answers `Error` with its failure, a refusal among them.
  ```

### What each figure and table shows

**The rulings lineage.** Nodes and edges come only from GD16's record. One node per row
of the record, `R1` to `R23` in the record's order, each declared `Rn["..."]` on a line
of its own inside a subgraph for its date (`d1118`, `d1119`, `d1120`, `d1123`, `d1124`,
`d1125`, each labelled with the date). A row's label holds one `<br/>`. Before it, in
this order: its date, first; the ruling in short; every `GD` and `T` ticket the row
names. After it, and nothing else: the first sentence of the row's last cell, word for
word, which says where the ruling stands ("In the module, and followed in GD15.", "Not
in the module.", "Followed since GD04." and so on). So a node shows its row's landing
state in one place, and a row whose state changes needs its node redrawn. One more node, `PD07`, labelled "PD07's investigation", sits outside every
subgraph. At GD16's text, row 1 is the S053 row, row 5 the 2026-11-20 row, row 18 the
findings 2, 3 and 5 row and row 23 the 2026-11-25 row; step 1 confirms the numbering
against the record as it landed.

The edges are exactly these six, each `-->` with the quoted `|"..."|` label below, word
for word, or none where the table says none:

| From | To | Label | The record's rows it rests on |
| --- | --- | --- | --- |
| `R1`, `R2`, `R3` (S053, S091, N38: the inspection shapes) | `PD07` | none | rows 1 to 3: "PD07's scope gains them", and the investigation asked for |
| `PD07` | `R5` | none | row 5: finding 1 answered after PD07, the ports stand |
| `R5` | `R18` | "may forget an ended lease" | row 5 permits keeping or forgetting an ended lease, and row 18 rules that the specification is to say one may be forgotten (`tickets/T43-caller-contract.md`, ruling 3) |
| `R4` | `R18` | "stands until T43's open point 1" | row 4's last cell: a publish answers nothing until T43's open point 1 is ruled |

That a lease's id is never reused is row 18's own ruling of 2026-11-24, not one that
2026-11-20 made: it is in `R18`'s label and on no edge.

**The finding-to-note matrix.** Fifteen nodes `F1` to `F15`, each declared on a line of
its own, outside every subgraph, as `Fn["Finding n<br/>cell"]`, where `cell` is finding
n's `Ruled` cell from GD16's column, word for word. Every note the table's third column
names is a node `Gnn`, declared inside one of four subgraphs, `agrees`, `departs`, `none`
and `implchoice`, by the heading the note sits under. Each pair of the third column is
one edge, written `Fn --> Gnn` on a line of its own, outside every subgraph, with no
label and no node declaration on the line. Nothing else is an edge. At the base that is
44 edges to 40 notes.

**The shed order.** One key, `k`, in pocket `pk`:

| Node or edge | Content | Source |
| --- | --- | --- |
| `v1`, rank 1, held | the version a consumer holds | the common start, `gleam-double/README.md:562-745` |
| `v3`, rank 3 | deferred behind `v1`, then shed by `Supersede` when `v5` (rank 5) arrives: `shed_at` is that publish's `now`, 18 ms | Scenario C, `gleam-double/README.md:1032-1047` |
| `v1` at the lease's end | shed by `SupersedeUnsettledHeldVersion` when no mark settled it: `shed_at` is `ended_at`, 1000 ms in Scenario D | `gleam-double/README.md:1272-1279`; G50 |
| The queue | where one key goes both ways, the superseded queue lists the higher rank first, with the earlier `shed_at`, and the lower rank after it: `shed_at` order is not rank order | G50's consequence; M:225-228 |

The two walkthrough scenarios each take one path; the figure says that it joins them to
draw G50's consequence, and draws no other number. If step 1 finds a test that takes one
key down both paths, the figure draws that test's values instead and names the test.

**The notes by ticket.** One row per ticket that wrote a note, in ticket order; one
column per heading, in the heading table's order, with the note ids in id order, joined
by ", ", or "none". The `index` program in Verification prints the table the notes imply,
and the table in SN is exactly its output.

**What each trigger answers.**

| Trigger | The specification | This double | Notes |
| --- | --- | --- | --- |
| a join, either | nothing | `Ok(Outcome(fired, None))` | G03 |
| publish | nothing; the surface names no outcome | `Ok(Outcome(fired, None))`, a deferral too | G15, G54 |
| pull | `Batch` or `NoPocketAvailable`; a batch's records smallest position first (`OldestFirst`) | `Batch(consumer, lease, pocket, records)`, records smallest position first, no expiry; or `NoPocketAvailable(consumer)` | G22 |
| renew | nothing; it ensures the new `expires_at` | `Ok(Outcome(["Renew"], None))` | G22 |
| ack, nack | nothing | `Ok(Outcome(fired, None))` | G37 |
| release | nothing | `Ok(Outcome(fired, None))` | G37 |
| the clock | no process named, no surface reports one | `tick` answers `TickReport(fired, lapsed, superseded, dead_letters)`, or `PartialTick(report, failure)` | G56, G59 |
| the lease view, a read | the `Consuming` surface's held records, smallest position first (`HeldRecordsOldestFirst`), with the lease's pocket and `expires_at` | `LeaseView(pocket_key, expires_at, records)`, held records smallest position first, no lease id | G31 |
| inspect, a read | none: the snapshot is the double's | the complete `Snapshot` | G19 |

Step 1 reads each specification cell against the module's surfaces (`provides:` and the
`Consuming` surface's exposed fields) and each double cell against `answers.gleam` and the
root; a cell found false is corrected and listed under Departures. The table draws the
double as it stands at this ticket's base, so it has one defined outcome whichever of
GD18 and GD19 runs first: the join row is there if and only if the double at the base
still has a join rule (`"PublisherJoins"` or `"ConsumerJoins"` named in a file under
`gleam-double/src/`, as at `bd48a53` in `internal/identity.gleam`). If GD18 runs first,
GD19 removes the row; if GD19 ran first, the row is never drawn. The same holds for any
other tracker that landed before this ticket's base: a trigger it added gains a row
(GD21's start, if the double answers it as a trigger; GD22's operator listing, in the
form T39 landed it: a read, as the lease view is, if it landed as a surface's exposure,
or a trigger with what the root answers, if it landed as a `rule` fired through a
table), a cell it changed is drawn as changed (GD20's pull), step 1 lists each under
Departures, and the probe's row list follows.

## Non-goals

- No change under `gleam-double/src/`, `gleam-double/test/`, `gleam-double/README.md`,
  `docs/`, `tickets/`, `crates/` or `double/`, and none to the `Justfile`.
- No change to a sentence, row or note of SN: figures and tables are added.
- No figure per mechanism note beyond G50's, on purpose, not deferred. The Python notes'
  other figures (N10, N11, N15, N19, N21, N27, N31, N35, N36, the unreachable answers and
  the ordering) have Gleam notes on the same subjects (G12, G13, G27, G25, G34, G40, G49,
  G58, G65; G23, G39 and G61 for the unreachable answers; G57 and G38 for the ordering).
  Each of those notes states its mechanism in prose with `path:line` cites into the code
  and the tests, and a figure would be a second statement of it that nothing checks.
  Several are on ground a base ticket is about to change (G12 under T45, G25 under T46,
  G40 under T40, G58 and G61 under T42, as GD16's record names them), so a figure drawn
  now would go stale with the next landing. The ordering is drawn once, in the guide,
  by GD17's two orders. G50's figure is drawn because its consequence, that `shed_at`
  order is not rank order, is hard to see in prose, and finding 8's ruling, in the
  module, states it.
- No SVG, no `gleam-double/diagrams/` directory, no image link and no in-page link.

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Rule 3's coverage check stays strict at the base's counts (93, 32 and 35 at
`bd48a53`; a tracker that landed first moves them). Two deltas:

- **Rule 1's "four rulings".** Since the merge `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`,
  the rulings that bind are the specification as it stands at this ticket's base, plus
  the dated rulings in `double/SPEC-NOTES.md:40-95`. GD16 has landed by this ticket's
  base, so the record under "The maintainer's rulings, followed" in SN is what binds, and
  it is what the lineage draws. Rule 1 is not rewritten.
- **Rule 1's independence.** `double/SPEC-NOTES.md` is input. `double/pachinko_double/`
  and `double/tests/` are never read. `double/README.md` is read for nothing in this
  ticket: its Mermaid source and `double/diagrams/*.svg` are off limits. Evidence from a
  base commit comes from `git log -1 --format=%B <sha>` or `git show --stat --format=
  <sha>`, never a patch that prints Python.

The series runs one writer at a time in one worktree. No gate runs beside a live writer.
The `Justfile` is the only interface to the checks.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/gleam-double/GD07-close-out.md` writes under "Adversarial review" and these:

- **Reviewer: Codex Sol**, `gpt-6.2-sol`. §14 still prints `gpt-6-astra`
  (`tickets/CONVENTIONS.md:873`, `:883`), and GD07's deltas name Astra; both are replaced
  by Sol.
- **Command**, run from the worktree:

  ```sh
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD18-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD18-<n>/log-<lens>.txt 2>&1
  ```

  Findings are Codex's last message, copied to `findings-<lens>.md` with
  `Source: last-message` as its first line. The runner polls on the process id or on
  `GD18-<n>/last-<lens>.md`, never the bare file name. A usage-limit ending is an
  incomplete lens; the builder stops and asks the user.
- **Two checkpoints.** Checkpoint 1 at step 2, on `ai_tmp/gd/GD18/plan.md` before any
  edit. Checkpoint 2 at step 6, on the uncommitted diff. The lenses are conformance and
  breakage. The conformance brief names this ticket's "What each figure and table shows",
  GD16's record and the agreement table as what each figure must match, and says that the
  Python figures are off limits to the reviewer too.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | The three figures, the two tables and the five lead-ins |
| `.scratch/gleam-double/GD18-notes-figures.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD18's Status cell |

The counts at the base: no Mermaid fence in SN (`rg -c '^```mermaid'
gleam-double/SPEC-NOTES.md`, exit 1); 68 notes in 34, 2, 22 and 10 (SN:85-90, and the
`index` program); 44 pairs in the agreement table (the `pairs` program).

## Steps

Evidence goes under `ai_tmp/gd/GD18/`. Each quoted output is headed by the full commit id
and, before the commit, "with uncommitted changes".

1. **Base, baseline and plan.** Confirm GD16 is `status: done` and record the base's full
   commit id. If `.pixi/`, `.tools/` or `gleam-double/build/packages/` is missing, run
   `just initialize` and `just gleam-double-deps` (network, authorised by this step). Run
   `just check` and `just gleam-double` on the untouched worktree; quote each one's last
   line and the line `N tests run, N passed`, and record N as `count`. Run the `index` and
   `pairs` programs of Verification on SN and save their output. Read GD16's record and
   write `ai_tmp/gd/GD18/plan.md`: the lineage's nodes, `R1` to the record's last row,
   each with its row's date, tickets and the first sentence of its last cell, and its
   six edges, each with the row it rests on; the shed order's values with their source,
   or the test that takes one key down both paths; which of GD19 to GD24 is
   `status: done` at the base; and the trigger table's rows and cells checked against the
   module and the code at the base, with the row list the probe is to expect.
2. **Checkpoint 1** (conformance and breakage, on the plan). Questions:
   - Does each lineage edge rest on a row of GD16's record, and does any claim more than
     the row says?
   - Is any trigger cell wrong about the module or the code?
   - Does the shed order draw a number no test or walkthrough step shows?
3. **Red: the probes fail on the base.** Run Verification's part B, with `base` set, on
   the untouched tree. Quote the first assertion that fails: it is the figures probe's
   second `test`, whose `probe` is empty.
4. **The figures and the tables.** Add each, with its lead-in, where "Decisions fixed"
   puts it. The index table is the `index` program's output, pasted. Run
   `just check-docs`.
5. **The probes pass.** Run Verification's parts A and B on the uncommitted tree, and
   quote them; part C waits for the work commit.
6. **Checkpoint 2** (conformance and breakage, before the commit). Questions:
   - Does each figure match "What each figure and table shows", and nothing more?
   - Did any existing line of SN change?
   - Could a probe in Verification pass while a figure is wrong?
7. **Commit and hand back.** Commit the work on `branch:`. Run Verification's parts A, B
   and C at that commit and quote them, headed by the full commit id. Set `status: done` here and in
   `.scratch/gleam-double/README.md`, write the hand-back notes, and commit them as the
   record: the work and the record are the series' two commits per ticket (shared rule
   6). **Stop** before pushing, opening a pull request or merging: each needs the user's
   go-ahead (`tickets/CONVENTIONS.md` §11).

## Acceptance criteria

- SN holds three Mermaid fences, each opened by exactly ```` ```mermaid ```` and
  first-lined `flowchart LR`: one under "The maintainer's rulings, followed", one under
  "Where the two readings agree" and one under G50.
- The matrix's edges are exactly the agreement table's pairs, every arrow in it is one of
  them, each note sits in the subgraph of its heading, and the node of each finding n is
  labelled exactly `Finding n<br/>` and finding n's `Ruled` cell.
- The lineage holds one node `Rn` per row n of GD16's record and no other `R` node; each
  node's label starts with its row's date and names every `GD` and `T` ticket the row
  names before its `<br/>`, and after it holds exactly the first sentence of the row's
  last cell; and its edges are exactly the six of "What each figure and table shows",
  each with the label that table gives it or none.
- The shed order names `Supersede`, `SupersedeUnsettledHeldVersion`, `shed_at`, `rank`
  and `ended_at`, and each number it draws has a source in `plan.md`.
- The index table is the `index` program's output, and its column sums are the heading
  table's counts.
- The trigger table holds one row per trigger the double has at the base, in the order
  given: nine at `bd48a53`, the join row among them; eight if GD19 landed first; and any
  row step 1 added or changed for another tracker that landed first, as `plan.md` lists.
- Every lead-in is in SN as given, up to wrapping.
- The work commit changes SN alone, by added lines only, and the test count is the base's.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Three parts, run in one `sh` session from the repository root, in order; each starts with
`set -eu`, which stops it at the first command that fails. Part A is the gate and its
count, part B the content probes, and part C what holds only at the work commit. Step 3
runs part B alone, step 5 parts A and B, step 7 all three. `base` and `count` are set
before part A runs. Only `printf` feeds a pipe. Each program is first run on a hand-made
text that shows it finds what it must.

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
ticket=.scratch/gleam-double/GD18-notes-figures.md
text=$(cat "$sn")

# The figures: each fence's heading, a note's by its id alone, and its first line.
figures='
/^```/ { if (!inb) { inb = 1; first = ($0 == "```mermaid"); if (!first && $0 ~ /^```[[:space:]]*mermaid/) printf "bad opener;"; next } else { inb = 0; next } }
inb && first { k = sec; if (k ~ /^### G[0-9]+: /) k = substr(k, 1, index(k, ":") - 1); printf "%s|%s;", k, $0; first = 0; next }
!inb && /^(#|##|###) / { sec = $0 }'
probe=$(printf '%s\n' '### G50: x' '```mermaid' 'flowchart LR' '```' '```mermaid x' 'y' '```' | awk "$figures")
test "$probe" = "### G50|flowchart LR;bad opener;"
probe=$(awk "$figures" "$sn")
test "$probe" = "### The maintainer's rulings, followed|flowchart LR;### Where the two readings agree|flowchart LR;### G50|flowchart LR;"

# `block` prints the mermaid fence under a heading as one line.
block='
/^```/ { if (!inb) { inb = 1; m = ($0 == "```mermaid"); next } else { inb = 0; m = 0; next } }
inb && m && sec == h { printf "%s\n", $0 }
!inb && /^(#|##|###) / { sec = $0 }'
probe=$(printf '%s\n' '### A' '```mermaid' 'one' '```' '### B' '```mermaid' 'two' '```' | awk -v h='### B' "$block")
test "$probe" = "two"

# The matrix: its edges are the agreement table's pairs. `pairs` reads the table's
# third column, each pair once: GD13 to GD15 append an answer to that cell that can
# name a note again. `edges` reads `Fn --> Gnn` lines. The controls hold a row that
# names its notes twice and edges with and without spaces around the arrow.
pairs='
/^### / { s = ($0 == "### Where the two readings agree") }
s && /^\| [0-9]+ \|/ { split($0, c, "|"); f = c[2]; gsub(/ /, "", f); t = c[4]; while (match(t, /G[0-9][0-9]/)) { k = "F" f " " substr(t, RSTART, RLENGTH); if (!(k in seen)) { seen[k] = 1; print k }; t = substr(t, RSTART + RLENGTH) } }'
probe=$(printf '%s\n' '### Where the two readings agree' '| 6 | q | G23, G39 and G61; answered for pull and release (G23, G39), not for the expiry rules (G61) | r |' | awk "$pairs")
test "$probe" = "F6 G23
F6 G39
F6 G61"
edges='/^[[:space:]]*F[0-9]+[[:space:]]*-->[[:space:]]*G[0-9][0-9][[:space:]]*$/ { gsub(/[[:space:]]/, ""); split($0, e, "-->"); print e[1] " " e[2] }'
probe=$(printf '%s\n' '  F6 --> G23' 'F6-->G39' '  F6 --> G61["x"]' | awk "$edges")
test "$probe" = "F6 G23
F6 G39"
want=$(awk "$pairs" "$sn")
want_sorted=$(printf '%s\n' "$want" | LC_ALL=C sort)
n=$(printf '%s\n' "$want_sorted" | awk 'END { print NR }')
test "$n" -ge 40
matrix=$(awk -v h='### Where the two readings agree' "$block" "$sn")
have=$(printf '%s\n' "$matrix" | awk "$edges")
have_sorted=$(printf '%s\n' "$have" | LC_ALL=C sort)
test "$have_sorted" = "$want_sorted"
# ... and every arrow the matrix draws is one of those plain edges. `arrows` counts
# the lines that draw an arrow of any kind; a line with a label, a node declared on
# it or an `&` is counted here and not by `edges`. The control holds one plain edge
# and three that are not, and a node declaration with no arrow.
arrows='/-->|---|==>|-\.->|~~~/ { n++ } END { print n + 0 }'
probe=$(printf '%s\n' 'F6 --> G23' 'F6 -->|x| G39' 'F6 --> G61["x"]' 'F1 --> G37 & G49' 'G37["G37"]' | awk "$arrows")
test "$probe" -eq 4
drawn=$(printf '%s\n' "$matrix" | awk "$arrows")
plain=$(printf '%s\n' "$have" | awk 'NF { n++ } END { print n + 0 }')
test "$drawn" -eq "$plain"
# ... each note sits in the subgraph of its heading. `homes` maps each note to its
# heading; `members` prints the first note each line inside a subgraph names, with
# the subgraph's id. The control declares one note in the right subgraph and one in a
# wrong one.
homes='
/^## Where the second reading agrees/ { h = "agrees" } /^## Where it departs/ { h = "departs" }
/^## Where it raises/ { h = "none" } /^## The `impl-choice` rows/ { h = "implchoice" }
/^### G[0-9]+: / { print substr($2, 1, length($2) - 1) " " h }'
members='
/^[[:space:]]*subgraph / { g = $2; sub(/\[.*/, "", g); next }
/^[[:space:]]*end[[:space:]]*$/ { g = ""; next }
g != "" && match($0, /G[0-9][0-9]/) { print substr($0, RSTART, RLENGTH) " " g }'
probe=$(printf '%s\n' 'subgraph agrees["Agrees"]' '  G37["G37"]' 'end' 'subgraph none["No N-note"]' '  G15' 'end' 'F1 --> G37' | awk "$members")
test "$probe" = "G37 agrees
G15 none"
home=$(awk "$homes" "$sn")
member=$(printf '%s\n' "$matrix" | awk "$members")
wrong=$(printf '%s\n=== members\n%s\n' "$home" "$member" | awk '/^=== members$/ { m = 1; next } !m { h[$1] = $2; next } { seen[$1] = 1; if (h[$1] != $2) bad++ } END { print bad + 0 }')
test "$wrong" -eq 0
# ... and every note of the table is declared in a subgraph.
notes=$(printf '%s\n' "$want_sorted" | awk '{ print $2 }')
missing=$(printf '%s\n=== members\n%s\n' "$notes" "$member" | awk '/^=== members$/ { m = 1; next } !m { w[$1] = 1; next } { d[$1] = 1 } END { for (k in w) if (!(k in d)) n++; print n + 0 }')
test "$missing" -eq 0
# ... and the node of each finding n is labelled exactly `Finding n<br/>` and finding
# n's Ruled cell, compared by n. `ruled` prints each row's number and the label it
# asks for; `flabels` prints each `Fn["..."]` line's number and label. The control's
# first figure swaps two labels, and its second declares them right in another order.
ruled='
/^### / { s = ($0 == "### Where the two readings agree") }
s && /^\| [0-9]+ \|/ { k = split($0, c, "|"); f = c[2]; gsub(/ /, "", f); v = c[k - 1]; sub(/^ /, "", v); sub(/ $/, "", v); print f "\tFinding " f "<br/>" v }'
flabels='/^[[:space:]]*F[0-9]+\["/ { l = $0; sub(/^[[:space:]]*F/, "", l); f = substr(l, 1, index(l, "[") - 1); sub(/^[^"]*"/, "", l); sub(/"\][[:space:]]*$/, "", l); print f "\t" l }'
cells=$(printf '%s\n' '### Where the two readings agree' '| 1 | q | G37 | 2026-11-20, answered |' '| 2 | q | G03 | 2026-11-24, in the module |' | awk "$ruled")
labels=$(printf '%s\n' 'F1["Finding 1<br/>2026-11-24, in the module"]' '  F2["Finding 2<br/>2026-11-20, answered"]' | awk "$flabels")
test "$cells" != "$labels"
labels=$(printf '%s\n' '  F2["Finding 2<br/>2026-11-24, in the module"]' 'F1["Finding 1<br/>2026-11-20, answered"]' | awk "$flabels")
cells_sorted=$(printf '%s\n' "$cells" | LC_ALL=C sort)
labels_sorted=$(printf '%s\n' "$labels" | LC_ALL=C sort)
test "$cells_sorted" = "$labels_sorted"
cells=$(awk "$ruled" "$sn")
n=$(printf '%s\n' "$cells" | awk 'END { print NR }')
test "$n" -eq 15
labels=$(printf '%s\n' "$matrix" | awk "$flabels")
cells_sorted=$(printf '%s\n' "$cells" | LC_ALL=C sort)
labels_sorted=$(printf '%s\n' "$labels" | LC_ALL=C sort)
test "$cells_sorted" = "$labels_sorted"

# The lineage: one node per row of the record, compared by row number. `rowsof`
# prints, per row n, `Rn`, its date, the first sentence of its last cell and every
# GD and T ticket it names; `rlabels` prints each `Rn["..."]` line's id and label;
# `lcheck` prints the rows, the labels and how many items of their row a label
# lacks in its place: the text after the label's first `<br/>` must be the state
# exactly, and the text before it must start with the date and name every ticket.
# The control's first figure leaves row 2's state stale; its second puts row 2's state
# in the short ruling and the stale one after `<br/>`; its third draws both rows right.
h="### The maintainer's rulings, followed"
rowsof='
$0 ~ /^### / { s = ($0 == h) }
s && /^\| 2026-/ { n++; split($0, c, "|"); st = c[6]; sub(/^ +/, "", st); i = index(st, ". "); if (i) st = substr(st, 1, i); else sub(/ +$/, "", st)
  printf "R%d\t%s\t%s", n, substr($0, 3, 10), st; t = $0; while (match(t, /(GD|T)[0-9][0-9]/)) { printf "\t%s", substr(t, RSTART, RLENGTH); t = substr(t, RSTART + RLENGTH) }; printf "\n" }'
rlabels='/^[[:space:]]*R[0-9]+\["/ { l = $0; sub(/^[[:space:]]*/, "", l); id = substr(l, 1, index(l, "[") - 1); sub(/^[^"]*"/, "", l); sub(/"\][[:space:]]*$/, "", l); print id "\t" l }'
lcheck='BEGIN { FS = "\t" } /^=== labels$/ { m = 1; next } !m { n++; row[$1] = $0; next } { nl++; lab[$1] = $2 } END { for (r in row) { k = split(row[r], f, "\t"); if (!(r in lab)) { bad++; continue }; l = lab[r]; i = index(l, "<br/>"); if (i == 0) { bad++; continue }; head = substr(l, 1, i - 1); tail = substr(l, i + 5); if (tail != f[3]) bad++; if (index(head, f[2]) != 1) bad++; for (j = 4; j <= k; j++) if (index(head, f[j]) == 0) bad++ }; print n + 0, nl + 0, bad + 0 }'
rows=$(printf '%s\n' "$h" '| 2026-11-24 | Finding 11. T46 lands it. | S031 | G25 | Not in the module. GD20 follows T46. |' '| 2026-11-24 | Finding 8. | S045 | G50 | In the module, and followed in GD15. |' '### Other' '| 2026-11-19 | a | b | c | d |' | awk -v h="$h" "$rowsof")
labels=$(printf '%s\n' 'subgraph d1124["2026-11-24"]' '  R1["2026-11-24: finding 11, T46, GD20<br/>Not in the module."]' '  R2["2026-11-24: finding 8, GD15<br/>Not in the module."]' 'end' | awk "$rlabels")
probe=$(printf '%s\n=== labels\n%s\n' "$rows" "$labels" | awk "$lcheck")
test "$probe" = "2 2 1"
labels=$(printf '%s\n' '  R1["2026-11-24: finding 11, T46, GD20<br/>Not in the module."]' '  R2["2026-11-24: finding 8, In the module, and followed in GD15., GD15<br/>Not in the module."]' | awk "$rlabels")
probe=$(printf '%s\n=== labels\n%s\n' "$rows" "$labels" | awk "$lcheck")
test "$probe" = "2 2 1"
labels=$(printf '%s\n' '  R1["2026-11-24: finding 11, T46, GD20<br/>Not in the module."]' '  R2["2026-11-24: finding 8, GD15<br/>In the module, and followed in GD15."]' | awk "$rlabels")
probe=$(printf '%s\n=== labels\n%s\n' "$rows" "$labels" | awk "$lcheck")
test "$probe" = "2 2 0"
rows=$(awk -v h="$h" "$rowsof" "$sn")
lineage=$(awk -v h="$h" "$block" "$sn")
labels=$(printf '%s\n' "$lineage" | awk "$rlabels")
probe=$(printf '%s\n=== labels\n%s\n' "$rows" "$labels" | awk "$lcheck")
set -- $probe
test "$1" -ge 23
test "$2" -eq "$1"
test "$3" -eq 0
# ... and its edges are exactly the six, labels and all. `ledges` prints each arrow as
# `from>to|label`, the label being the text inside `|"..."|` or empty, and counts an
# arrow drawn any other way. The control holds two good edges, one with a node
# declared on it, one with an `&`, and the 2026-11-20 edge with a wrong label, which
# prints apart from the right one.
ledges='/-->|---|==>|-\.->|~~~/ { a++; l = $0; sub(/^[[:space:]]+/, "", l); sub(/[[:space:]]+$/, "", l); if (l ~ /^(R[0-9]+|PD07)[[:space:]]*-->(\|"[^"]*"\|)?[[:space:]]*(R[0-9]+|PD07)$/) { match(l, /^(R[0-9]+|PD07)/); from = substr(l, 1, RLENGTH); match(l, /(R[0-9]+|PD07)$/); to = substr(l, RSTART); lb = ""; i = index(l, "|\""); if (i) { lb = substr(l, i + 2); lb = substr(lb, 1, index(lb, "\"|") - 1) }; print from ">" to "|" lb; ok++ } } END { if (a != ok) print "unplain " a - ok }'
probe=$(printf '%s\n' '  R1 --> PD07' 'R5 -->|"may forget an ended lease"| R18' 'R4 --> R18["x"]' 'R2 & R3 --> PD07' '  R1["2026-11-18<br/>Followed since GD04."]' 'R5-->|"never reused"|R18' | awk "$ledges")
test "$probe" = "R1>PD07|
R5>R18|may forget an ended lease
R5>R18|never reused
unplain 2"
probe=$(printf '%s\n' "$lineage" | awk "$ledges")
sorted=$(printf '%s\n' "$probe" | LC_ALL=C sort)
joined=$(printf '%s\n' "$sorted" | tr '\n' ';')
test "$joined" = "PD07>R5|;R1>PD07|;R2>PD07|;R3>PD07|;R4>R18|stands until T43's open point 1;R5>R18|may forget an ended lease;"

# The shed order names its rules and stamps.
shed=$(awk -v h="$(rg -m1 '^### G50: ' "$sn")" "$block" "$sn")
for word in Supersede SupersedeUnsettledHeldVersion shed_at rank ended_at; do
  found=$(printf '%s\n' "$shed" | rg -c -F "$word")
  test "$found" -ge 1
done

# The index by ticket is what the notes imply. `index` prints the table: a row per
# ticket, a cell per heading. The control holds a note per heading, a ticket line
# that names a second ticket, and a nested line that is not a ticket line.
index='
/^## Where the second reading agrees/ { h = 1 } /^## Where it departs/ { h = 2 }
/^## Where it raises/ { h = 3 } /^## The `impl-choice` rows/ { h = 4 }
/^### G[0-9]+: / { id = substr($2, 1, length($2) - 1) }
/^- \*\*Ticket:\*\* GD[0-9][0-9]/ && h { t = substr($3, 1, 4); if (!(t in seen)) { seen[t] = 1; ts[++nt] = t }; cell[t, h] = (cell[t, h] == "" ? id : cell[t, h] ", " id) }
END { for (i = 1; i <= nt; i++) for (j = i + 1; j <= nt; j++) if (ts[j] < ts[i]) { x = ts[i]; ts[i] = ts[j]; ts[j] = x }
  for (i = 1; i <= nt; i++) { t = ts[i]; printf "| %s |", t; for (k = 1; k <= 4; k++) printf " %s |", (cell[t, k] == "" ? "none" : cell[t, k]); printf "\n" } }'
probe=$(printf '%s\n' '## Where the second reading agrees with an `N`-note' '### G02: a' '- **Ticket:** GD02.' '### G01: b' '- **Ticket:** GD01.' '## Where it raises what no `N`-note holds' '### G03: c' '- **Ticket:** GD01, rewritten in GD02.' '  - **Ticket:** GD09.' | awk "$index")
test "$probe" = "| GD01 | G01 | none | G03 | none |
| GD02 | G02 | none | none | none |"
want=$(awk "$index" "$sn")
have=$(rg '^\| GD[0-9][0-9] \|' "$sn")
test "$have" = "$want"
sums=$(printf '%s\n' "$want" | awk -F'|' '{ for (k = 3; k <= 6; k++) if ($k !~ /none/) n[k] += split($k, x, ",") } END { printf "%d %d %d %d", n[3], n[4], n[5], n[6] }')
heads=$(awk -F'|' '/^\| (Agrees|Departs|Raises|The `impl-choice` rows)/ { gsub(/ /, "", $3); printf "%s ", $3 }' "$sn")
test "$sums " = "$heads"

# The trigger table's first cells, in order, as the double stands: the join row only
# while a file under `gleam-double/src/` names a join rule. The control names one.
# `trig` prints the first cell of every row of the table headed `| Trigger |`, known
# or not; its control holds a `new trigger` row between two known rows, and a row of
# another table after a blank line. If step 1 added or changed a row for another
# tracker, `rows` follows `plan.md`.
joinrules='/"PublisherJoins"|"ConsumerJoins"/ { n++ } END { print n + 0 }'
probe=$(printf '%s\n' '    "PublisherJoins",' 'x' | awk "$joinrules")
test "$probe" -eq 1
files=$(find gleam-double/src -name '*.gleam')
joins=$(awk "$joinrules" $files)
rows='| publish |;| pull |;| renew |;| ack, nack |;| release |;| the clock |;| the lease view, a read |;| inspect, a read |;'
if test "$joins" -gt 0; then rows="| a join, either |;$rows"; fi
trig='/^\| Trigger \| / { t = 1; next } t && /^\| -/ { next } t && /^\| / { c = $0; sub(/^\| /, "", c); sub(/ \|.*$/, "", c); printf "| %s |;", c; next } { t = 0 }'
probe=$(printf '%s\n' '| Trigger | The specification | This double | Notes |' '| --- | --- | --- | --- |' '| publish | a | b | G15 |' '| new trigger | a | b | G01 |' '| pull | a | b | G22 |' '' '| 6 | q | G23 | r |' | awk "$trig")
test "$probe" = "| publish |;| new trigger |;| pull |;"
joined=$(awk "$trig" "$sn")
test "$joined" = "$rows"

# The lead-ins are in SN, up to wrapping.
fixed='
function norm(s) { gsub(/[[:space:]]+/, " ", s); sub(/^ /, "", s); sub(/ $/, "", s); return s }
/^=== the targets$/ { targets = 1; next }
!targets && /^[[:space:]]*```markdown$/ { b++; inb = 1; next }
!targets && inb && /^[[:space:]]*```$/ { inb = 0; next }
!targets && inb { blk[b] = blk[b] " " $0; next }
targets { text = text " " $0 }
END { text = norm(text); for (i = 1; i <= b; i++) if (index(text, norm(blk[i]))) f++; print b + 0, f + 0 }'
probe=$(printf '%s\n' '  ```markdown' '  one two' '  ```' '```markdown' 'three' '```' '=== the targets' 'x one' 'two y' | awk "$fixed")
test "$probe" = "2 1"
body=$(cat "$ticket")
probe=$(printf '%s\n=== the targets\n%s\n' "$body" "$text" | awk "$fixed")
test "$probe" = "5 5"

dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
```

Part C, at the work commit:

```sh
set -eu
sn=gleam-double/SPEC-NOTES.md
# The work commit changes SN alone, and only adds lines to it.
changed=$(git diff --name-only "$base")
test "$changed" = "$sn"
numstat=$(git diff --numstat "$base" -- "$sn")
deleted=$(printf '%s\n' "$numstat" | awk '{ print $2 }')
test "$deleted" -eq 0
just check
status=$(git status --short)
test -z "$status"
```

The probes hold the figures' structure and names against the notes, each finding's label
by its id, each lineage node's landing state by its id and exactly, after its `<br/>`,
and the edges of both figures, the lineage's with their labels word for word; not every
label's meaning: the short rulings in the lineage and the shed order's story are held by
`plan.md` and by checkpoint 2. Part C runs at the work commit, before the record commit. The index probe reads every line of SN that starts `| GD`, so a table GD16
or a later ticket adds whose rows start that way would show here; step 1 says if one
does. The builder runs each control first, and corrects a program, saying so under
Departures, if one does not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- **Rendering.** As GD17's: nothing renders Mermaid before a push.
- **The figures and the trigger table go stale with the landings.** The mapping is not
  one to one: a lineage node is a record row, a matrix label is a finding's `Ruled`
  cell, and an open question or item 9 has no matrix node. What each later ticket
  redraws, by GD16's record and column:

  | Ticket | Lineage nodes (record rows) | Matrix labels (`Ruled` cells) | Trigger table |
  | --- | --- | --- | --- |
  | GD19 (T45) | `R19`, finding 4 and finding 5's second join | the cells it changes, of findings 4 and 5 (finding 5 is T43's too) | removes the join row if present |
  | GD20 (T46) | `R20`, finding 11 | finding 11's | the pull row, for a pull with no lease and a limit below 1 |
  | GD21 (T47) | `R21`, finding 14 and finding 13's first position | the cells it changes, of findings 13 and 14 (finding 13 is T42's and T44's too) | a start row, if the double answers the start as a trigger |
  | GD22 (T39) | `R8` and `R11`, open questions 6 and 2 | none: no finding is about them, so the matrix is untouched | the operator listing's row, in the form T39 landed it: a read if a surface's exposure, a trigger with the root's answer if a `rule` |
  | GD23 (T48) | a new node for the row it adds for the keys' half, under the date GD16's landed form gives that row; `R23` only if its own cell changes | none: item 9 is no finding | the row of each trigger whose answer the check changes. Where the Publish rows carry the guard, the publish row gains the key refusal; where T48's point 5 puts it on the mark rows too, so does the ack, nack row. Key types that refuse at construction stop a key before any trigger, and a check at the service edge alone reaches none: neither changes a row, unless the library's publish answers the refusal |
  | GD24 (T49) | a new node for the row it adds for the consumer id's half, under the date GD16's landed form gives that row; `R23` only if its own cell changes | none: item 9 is no finding | the row of each trigger whose answer the check changes. Where `held` is `text`, each row whose trigger carries the guard, of the pull, renew, ack, nack, release and lease view rows, as step 1 placed it. A parse or a 16-byte constructor stops an id before any trigger and changes no row, unless a trigger answers the refusal itself |

  GD18's lineage and matrix probes compare by id, so rerun after such a change they fail
  until the node or label is redrawn. The trigger-table probe checks the row list, the
  first cells in order: it fails until a row added or removed is reflected there, and a
  changed answer cell leaves it passing. So each later ticket reads its rows' answer
  cells against the code, and its hand-back says which it changed.
- **The index by ticket** grows when a later ticket writes a note; the probe fails until
  the row is rebuilt.
