---
id: GD22
title: "Gleam double: the operator listing of the shed queues and new-pocket-first, following T39"
status: todo
depends_on: [GD16]
parallel_with: []
branch: build-gleam-double
estimated_size: L
---

# GD22: Gleam double: the operator listing of the shed queues and new-pocket-first, following T39

## Context

`tickets/T39-decide-q2-q6.md` lands the maintainer's rulings on the specification's last
two open questions (T39:25-31):

- **Question 6, `new_pocket_first`** (2026-11-23, details 2026-11-24). A per-deployment
  switch, `config.new_pocket_first: Boolean = false`, puts every pocket that
  `PublishIntoNewPocket` creates ahead of all others; off is today's behaviour exactly.
  New pockets queue oldest first among themselves. A revived idle or parked pocket goes
  to the back, as today. After the first lease today's rules apply. Starvation is
  accepted and stated. With the switch on, a lapsed ordinary pocket keeps its position
  but is retried behind every waiting new pocket, so the Lease expiry comment and
  `ExpiryRecoversWithinTtl` are reworded (T39:36-58). A model is suggested, not ruled: a
  Boolean on `Pocket` that `PullClaimsFrontPocket` prefers and that a release, idling
  and a revival clear, with six config defaults and one invariant more than 35
  (T39:60-65).
- **Question 2, an operator listing** (2026-11-24). An operator lists both shed queues,
  read-only; no replay and no consuming. `SupersededRecord.reason` and
  `DeadLetter.nacked_by` stay. Four points are left to the maintainer: the listing's
  order, which must not present `shed_at` order as version order; the whole deployment
  or one pocket; how an Operator exists, an `actor` or an entity; and the route's
  transport and authentication (T39:67-89).

T39 scopes "the double" as the Python double, "if the base holds it" (T39:208, 251-252).
It names no file under `gleam-double/`. T39 is not edited: this ticket is the Gleam
double's side of the same rulings, and it follows the specification as T39 lands it.

### The precondition

T39's specification change must be on `build-gleam-double` before step 2. T-tickets
branch from `main` (`tickets/CONVENTIONS.md` §11), and `main`
(`611a86e1bf72cd5db20a68d61ed6dab6efa42fcc`) holds neither `double/` nor
`gleam-double/`. So T39's change reaches this branch only by a merge the user
authorises. That merge brings no other behaviour-changing base ticket (T45, T46, T47,
T48 or T49); step 1 checks it. The one-per-merge rule is the user's ruling of
2026-11-30 for T39, T45, T46 and T47; T48 and T49 were added to its list on 2026-12-01.

The upstreams: T39 has `depends_on: [T35, T40]`. At
`bd48a536095c8b0feee61317d51b627a3bee37d7`, `tickets/T35-decide-q1-q2.md` is
`status: done` and `tickets/T40-pocket-order-model.md` is `status: todo`. T39 waits on
T40 so that `new_pocket_first` is designed once, on the pocket-order model that wins
(T39:98-101). T39 also re-reads what T42, T45 and T46 have merged (T39:102-112): T45
bears on how an Operator exists, and T46 changes S031 and S032.

### What the double does today

Every place is the double at `bd48a536095c8b0feee61317d51b627a3bee37d7`, with a content
anchor for step 2, since GD13 to GD18 land first, and GD19, GD20, GD21, GD23 or GD24 may, and move lines.

The config, `gleam-double/src/pachinko_double/config.gleam`:

| Place | At the base | Anchor |
| --- | --- | --- |
| `Settings`, "The five values, as plain fields" | `:9-18` | a1 |
| `defaults()`, "The specification's five defaults" | `:25-34` | a2 |
| `broken`, the five bounds; a Boolean has none, so it does not change | `:51-62` | a3 |

The anchors, one `rg` pattern each:

```text
a1: pub type Settings
a2: pub fn defaults\(
a3: fn broken\(
```

`rg -n -P '\bSettings\((?!\.\.)' gleam-double/src gleam-double/test gleam-double/README.md`
prints 13 lines that open a `Settings(` with no `..` on the same line. Read with the line
after each, they are:

- the type, `config.gleam:11`, and `defaults()`, `config.gleam:27`, which gain the field;
- four literal constructors, which do not build until they name the sixth field:
  `invariants_test.gleam:920`, `config_test.gleam:84`, `config_test.gleam:154` (which
  pins the defaults) and `inspection_test.gleam:199`;
- seven record updates whose `..` is on the next line, which build unchanged:
  `README.md:495`, `support/harness.gleam:188`, `guide_test.gleam:159`,
  `lease_end_test.gleam:592`, `parking_test.gleam:675`, `decay_test.gleam:111` and
  `expiry_test.gleam:377`.

The four `let Settings(<field>: ..., ..)` patterns in `decay_test.gleam` (`:169`, `:203`,
`:240`, `:439`) take one field and `..`, and build unchanged.

The pocket order:

| Place | At the base | Anchor |
| --- | --- | --- |
| `front`, `min_by(free, p => p.position)`: the queued pocket with the smallest position | `internal/pull.gleam:59-65` | a4 |
| `harness.order`, the queued pockets sorted by position alone | `test/support/harness.gleam:472-477` | a5 |
| `Pocket(key, status, position, consecutive_expiries)` | `model.gleam:36-45` | a6 |
| `LeaseExpiryKeepsPocketAtFront`'s module comment, "a pocket kept at the front keeps the position it had" | `internal/expiry.gleam:13-14` | a7 |

The anchors, one `rg` pattern each:

```text
a4: fn front\(
a5: pub fn order\(
a6: pub type Pocket \{
a7: kept at the front
```

If the landed model adds a field to `Pocket`, every literal `Pocket(` breaks.
`rg -U -c -P '\bPocket\((?!\s*\.\.)' gleam-double/src gleam-double/test gleam-double/README.md`
counts 71 at the base, an upper bound: it includes the type's own line and patterns, and
a pattern that ends with `..` builds unchanged. The name
`LeaseExpiryKeepsPocketAtFront` appears in `src` 2, `README.md` 4, `SPEC-NOTES.md` 4 and
seven test lines (`guide_test` 2, `expiry_test` 2, `owner_test`, `parking_test` and
`lease_endings_test` 1 each); T39 asks only that the comment be reworded, and whether the
rule's name changes is the landed text's.

The shed queues:

| Place | At the base | Anchor |
| --- | --- | --- |
| The snapshot lists both shed queues in creation order (G19) | `inspection.gleam:1-8`, `:37-38` | a8 |
| No read of the root lists them; `inspect` is the double's own channel | `src/pachinko_double.gleam:17-22` | a9 |

The anchors, one `rg` pattern each:

```text
a8: superseded: List|dead_letters: List
a9: the double's own\s+channels
```

The notes, `gleam-double/SPEC-NOTES.md`: G19, the snapshot's creation order (`:1857`);
G50, `shed_at` (`:1248`); G64, a decay names its entry by value, whose question asks
whether an entry should have an identity "if PD07 or open question 2 makes an entry
something a reader names" (`:2550`); item 4 of "What this double raises that no
`N`-note holds", which asks the listing order and that identity (`:178-183`); and
"Open questions left untouched" (`:334-360`), which GD15 leaves listing questions 2 and
6. The guide, `gleam-double/README.md`: the `config` row and sentence (`:88`, `:148`);
"Time, identity and inspection" (`:255-317`), with the inspection seam's bullet
(`:308-317`); the rule and invariant tables.

The read-only listing settles who reads an entry and what it carries. It does not settle
whether each entry needs an identity of its own, so G64 keeps its question with its
premise updated.

### What the merge does to `just gleam-double`

`gleam-double/test/support/coverage.gleam` reads the specification and the catalog on
every run. T39's new scenarios, from the catalog's next free id, fault as "S0NN has no
test tagged Scenario(\"S0NN\") that passed", and the catalog count as "the catalog holds
N scenarios, and the check expects 93". A new invariant faults on the count, the
registry and the control; a new rule on the count and the row; a renamed rule on the row
names alone, the count unchanged (`the <Table> table has a row named <Old>, and the specification holds no rule <Old>`,
and `<New> is a row of no table`). A config value
moves no count.

## Goal

The Gleam double does what the two rulings say. With `new_pocket_first` off, nothing a
caller observes has changed, and every test that ran before passes asserting what it
asserted. With it on, a pocket created by a first publish is claimed before every other
queued pocket, oldest new pocket first, and the rest of the ruling holds. A caller can
list the superseded records and the dead letters through the root, as the landed
specification states, and the listing changes nothing. `just gleam-double` passes with
the coverage check strict at the landed counts.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules | The Pull and Publish rules as landed; any rule T39 adds, fixed at step 1 |
| Invariants | Any invariant T39 adds, fixed at step 1 |
| Scenarios | Every row T39 adds, from the catalog's next free id at T39's landing |

## Decisions fixed in this ticket

These hold whatever T39's step 1 answers:

- **The double follows the landed specification**, not T39's suggested model and not
  this ticket's reading.
- **Off is today's behaviour exactly.** Every test that passed before this ticket passes
  after it. An existing test changes in one of these ways only:
  - it names the new field at its default: `new_pocket_first: False` in each literal
    `Settings(`, and the landed field's default in each literal `Pocket(` if `Pocket`
    gains one. The residue check drops these lines, so they need no listing;
  - it follows a name the landed text changes, such as a renamed rule in a fired list
    (`LeaseExpiryKeepsPocketAtFront` is asserted verbatim in `expiry_test.gleam:166`,
    `:222` and `:605-607`);
  - it is a pin or a count the landed text moves: `interface_test.gleam`'s
    vocabularies, `coverage.gleam`'s counts;
  - it re-ports a row whose landed catalog text changed;
  - it is a registrar or a support function this ticket names: a module's `tests()`
    list that gains a new test, the runner's `modules()` if a module is added,
    `harness.order`, and any harness helper the plan adds or changes; or a module's
    imports, where a new test or one of these changes needs a name it did not import.

  Step 2's plan lists every existing top-level declaration under `gleam-double/test`
  changed in the last four ways (a test or support function, a constant such as
  `coverage.gleam`'s counts, a type, or a module's imports) in
  `ai_tmp/gd/GD22/allowed.txt`, and step 6's residue check shows that no other existing
  declaration changed. A test edited for any other reason is a finding, and goes to the
  user.
- **The switch is the sixth `Settings` field**, `new_pocket_first: Bool`, named as the
  landed `config` block names it, defaulting to `False` in `defaults()`. `broken` does
  not change. `config.gleam`'s "five" comments say six.
- **`front` and `harness.order` stay one order.** `harness.order` sorts the queued
  pockets by the same key `front` uses, so a test's expected order is the order a pull
  claims in, with the switch on as with it off.
- **The listing changes nothing.** It reads no clock, draws no lease id and changes no
  state; a test compares the complete snapshot and the clock and lease-id counts before
  and after a listing. Each entry shows `reason` or `nacked_by`. Nothing replays,
  consumes, removes or revives through it. Whether it is a read, like `lease_view`, or
  a rule, is step 1's (below).
- **The listing does not present `shed_at` order as version order** (finding 8's
  ruling). If the landed order is the double's choice, a test that asserts it is
  `impl-choice` and cites G19.
- **The rulings record GD16 creates** says each of the two rulings landed: by T39 at
  the merge commit step 1 records, and in the Gleam double by this ticket. GD16's draft
  writes a row for each whose last cell says the Gleam ticket follows the T-ticket; this
  ticket brings both rows up to date, or adds the rows GD16's landed form asks for a
  landing. Its form is GD16's, read at step 1.
- **"Open questions left untouched"** in `gleam-double/SPEC-NOTES.md` lists none, in
  the form GD15 and GD16 set for a closed question.

Step 1 fixes these from the landed text, each with its path and line:

- **The `new_pocket_first` model**: a field on `Pocket`, an order the Queue owns
  (T40's), or another; its name; what clears it; and what it means for a pocket that
  exists when a deployment turns the switch on.
- **Whether `LeaseExpiryKeepsPocketAtFront` and `ExpiryRecoversWithinTtl` are renamed**
  or only their comments reworded.
- **The listing**: its order, the whole deployment or one pocket, its name, and how an
  Operator exists. The root's new function or functions follow, with a `Message`
  variant each, as `LeaseView` has one. T39's step 4 lands both rulings "as rules": if
  the listing lands as a `rule`, the coverage check's rule half needs it as a row of a
  table in `core.registry()` that a passing test fired, and the plan says how a rule
  that changes nothing answers its entries; if it lands as a surface's exposure, it is a
  read that goes through no table, as `lease_view` is.
- **G64's question**, restated on the landed premise.
- **The new rules, invariants and rows**, ported from the landed Rust tests; and **the
  three counts**.

The test-count change is fixed once, by step 2's plan, from the tests that plan names;
Acceptance and Verification use that number.

## Non-goals

- No change to `docs/specs/`, `docs/reference/`, `crates/`, `double/` or `tickets/`.
- No route, transport or authentication: the double has no HTTP surface.
- No replay, no consuming, no operator action that revives a parked pocket, no cooldown,
  no capacity reclaim, no bound on starvation.
- No per-pocket or per-publish opt-in.
- No change to how a revived, released or lapsed pocket is positioned with the switch
  off.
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
  prints Python. T39's own step 7, the Python double's, is read in its hand-back and
  commit messages only, and any Python excerpt or `double/` path a hand-back quotes is
  skipped, never used.
- **Rule 1's "never silently resolve an open question"** is met: the questions are
  closed in the landed specification, and this ticket follows the closure.
- **Rule 2.** Each new row is ported from the landed Rust test that owns it, and tagged
  once.
- **Rule 3.** The coverage check stays strict, at the landed sources' counts.
- **Rule 4.** No process but the owner holds queue state, and the listing is one more
  message in its mailbox.
- **Series bindings.** One writer works in the tree at a time, and no gate runs beside a
  live writer. GD19 to GD24 have no edges among them but one, GD24 after GD19: they run
  one at a time, in the order their base tickets land on this branch, since each
  changes the counts in `gleam-double/test/support/coverage.gleam` and the pins in
  `gleam-double/test/interface_test.gleam`. One merge brings at most one of their base
  tickets (T39, T45, T46, T47, T48 or T49), and its GD ticket runs to green before the
  next such merge: the user ruled it on 2026-11-30 for T39, T45, T46 and T47, and T48
  and T49 were added to the list on 2026-12-01. The `Justfile` is the only interface to the checks: `just gleam-double`,
  `just gleam-double-format`, `just check-docs`, `just lint`
  and `just check`. The builder never performs the merge that brings the base ticket in:
  the user authorises it, and step 1 only reads what it brought. No push, no pull
  request and no merge without the user's go-ahead.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/gleam-double/GD07-close-out.md` writes under "Adversarial review". Read them
with these substitutions:

- **Reviewer: Codex Sol**, `gpt-6.2-sol`, wherever §14 (`tickets/CONVENTIONS.md:873`,
  `:883`) and GD07 print `gpt-6-astra`. The command, run from the worktree and started in
  the background as GD07's delta starts it:

  ```sh
  mkdir -p ai_tmp/review/GD22-<n>
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD22-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD22-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `ai_tmp/review/GD22-<n>/findings-<lens>.md` with `Source: last-message`
  as its first line. A runner polls on the process id or on `GD22-<n>/last-<lens>.md`,
  never the bare file name. A run that ends on a usage limit is an incomplete lens, never
  a clean one: the builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 at step 3, after the plan and before any edit, and 2 at
  step 10, before the work commit.
- The lenses are conformance and breakage. The conformance brief names this ticket's
  path, its "Decisions fixed in this ticket", `docs/specs/pachinko.allium` as landed,
  and T39's and T40's hand-backs.
- Two references, both recorded at step 1. `merge` is the merge commit that brought T39
  in: the upstream specification and catalog diffs are `merge^1..merge`, and the rulings
  record cites it. `base` is this branch's head at step 1, before any edit: checkpoint
  2's diff, the controls that read `base`, the scope check's diff and the baseline count come from
  it, so a GD ticket that landed after the merge is not in this ticket's diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/config.gleam` | shared, own lines | The sixth field, its default, the comments' count |
| `gleam-double/src/pachinko_double/model.gleam`, `inspection.gleam`, `invariants.gleam` | shared, own lines | The landed model's field or order; the snapshot; any new invariant |
| `gleam-double/src/pachinko_double/internal/pull.gleam`, `publish.gleam`, `settle.gleam`, `expiry.gleam` | shared, own lines | `front`; where a new pocket gets its standing and where it is cleared; the reworded comments |
| `gleam-double/src/pachinko_double/internal/core.gleam`, `src/pachinko_double.gleam`, a new `internal/` module if the plan puts the listing there | shared, own lines, or new | The listing's read, its `Message` variant and the root's function, and the header |
| `gleam-double/test/support/harness.gleam` | shared, own lines | `order`; a listing helper |
| `gleam-double/test/config_test.gleam`, `invariants_test.gleam`, `inspection_test.gleam` | shared, own lines | The four literal `Settings(`; the defaults' pin |
| The tests with a literal `Pocket(`, if `Pocket` gains a field | shared, own lines | The field at its default |
| A new test module, or rows in `pull_test.gleam` and `publish_test.gleam`, for the new scenarios | new, or shared, own lines | As step 2's plan says |
| `gleam-double/test/pachinko_double_test.gleam` | shared, own lines | A new module, if any, in the runner's list |
| `gleam-double/test/interface_test.gleam` | shared, own lines | The root's items and `pub fn`s, the `config`, `model` and `inspection` vocabularies, `internal_modules()` if a module is added |
| `gleam-double/test/support/coverage.gleam` | shared, own lines | The three counts |
| `gleam-double/README.md` | shared, own lines | The places Context lists, and every fenced block that copies a changed line |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | G19, G50, G64, item 4, "Open questions left untouched"; the rulings record's rows, brought up to date |
| `.scratch/gleam-double/GD22-operator-listing-and-new-pocket-first.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD22's Status cell |

## Steps

Each red step quotes the failing test's name and message, or the compiler's error,
headed by the full commit id and "with uncommitted changes". Evidence goes under
`ai_tmp/gd/GD22/`.

1. **The precondition, the base and the baseline.** No edit in this step.
   - Probe the specification: no `open question` line is left, and the config block
     holds the switch. The control is the base, which holds two questions and no switch:

     ```sh
     old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:docs/specs/pachinko.allium)
     printf '%s\n' "$old" | rg -c '^open question '   # prints 2
     printf '%s\n    new_pocket_first: Boolean = false\n' "$old" | rg -c '^\s+new_pocket_first: Boolean = false$'   # prints 1: only the appended line
     rg -n '^open question ' docs/specs/pachinko.allium; echo "exit $?"   # must print exit 1
     awk '/^config \{/,/^\}/' docs/specs/pachinko.allium | rg -n '^\s+new_pocket_first: Boolean = false$'; echo "exit $?"   # must print exit 0
     ```

     If either probe fails, or `tickets/T39-decide-q2-q6.md` is not `status: done` here,
     **stop** and tell the user.
   - Check that GD16 is `status: done`. If not, stop.
   - Record the two references, and check the one-per-merge rule: a merge brings at
     most one behaviour-changing base ticket (T39, T45, T46, T47, T48, T49), and its GD
     ticket runs to green before the next such merge (ruled 2026-11-30 for the first
     four; T48 and T49 added on 2026-12-01). Run the block as one `sh` script
     from the repository root; from Git it reads commit subjects and changed names only,
     never a file's text. `merge` is the first commit on this branch's first-parent line that
     contains the earliest merge of a pull request from T39's branch
     (`Merge pull request #N from <owner>/ticket/t39-decide-q2-q6`) that changed the
     specification or the catalog. No ticket's `status:` line is read for it: a ticket's
     record commit can land after its work, in a later pull request. `base` is
     `git rev-parse HEAD` now, before any edit. Every first-parent step from `merge` to
     `base` that changed either file is attributed by the subject of the pull request's
     merge that brought it; a merge that is not a pull request's, such as a merge of
     `main` into this branch, is opened once and each first-parent step it brings is
     attributed in turn. A step of T39's prints `self`; of T45, T46, T47, T48 or T49, or
     of no pull request, `stop`; of any other ticket, `note`. A behaviour-changing base ticket
     that landed before `merge` is a `stop` unless its GD ticket is `status: done`. The
     block must print a `self` line and end `one base ticket: ok`. No `merge`, or any
     `stop` line, is a **stop**: tell the user, and edit nothing.

     ```sh
     self=39; others='45:GD19 46:GD20 47:GD21 48:GD23 49:GD24'   # T39; the other behaviour-changing base tickets, each with its GD ticket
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
     | `35` | `32:GD22 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | as above, then `stop T32 landed before the merge and GD22 is not done`; `stop`, exit 1 |
     | `32` | `34:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | one merge that brought two pull requests: `self 7a79743` and `stop c0f28e8 brings T34`; `stop`, exit 1 |
     | `32` | `35:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | the same merge with T34 not in the list: `note c0f28e8 brings T34`; `ok`, exit 0 |
     | `32` | `35:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 3acf093`, then a later merge brings T35: `stop c07ba216bac1d0fb99f71dfc150e22187d396112 brings T35`; `stop`, exit 1 |
     | `34` | `32:GD12` | `a4b8273a0d2af11ca7c8113f8c4bc9c25bbff66e` | `pr c0f28e8`, pull request #45, which moved no `status:` line (#47 moved it and changed neither file); `merge a4b8273`; `ok`, exit 0 |
     | `35` | `32:GD12` | `bd48a536095c8b0feee61317d51b627a3bee37d7` | `stop 836c631` and `stop 5e1e4f3`, each `brings no base ticket`: direct commits `e92abc1` brought; `stop`, exit 1 |

     With `base=$(git rev-parse HEAD)` before T39 lands, it prints
     `stop: no pull request of T39 changed the specification or the catalog` and exits 1.

     Record, too, every ticket file the merge changed
     (`git diff --name-only "$merge^1" "$merge" -- tickets/`) and which it moved to
     `done`.
   - Read T39's hand-back, with the maintainer's dated answers and T40's decision it
     quotes, and the landed config block, Pull and Publish rules, expiry comment,
     surfaces and any new invariant. Diff `docs/reference/testing.md` across the merge
     (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`) for the new rows, and
     read the landed Rust tests that own them, for their setup, steps and assertions
     only.
   - Fix each item of the second list of "Decisions fixed", with its path and line.
   - Run `just gleam-double` and `just check` on the untouched worktree. Quote each one's
     last line and the line `N tests run, M passed` (M is below N when the merge left
     failures), headed by `base`; `baseline` is N. `just check` stops at its first
     failing recipe: name that recipe, and attribute its failure apart from those
     `just gleam-double` prints. Record every failure, and attribute each to the
     T-ticket that caused it; this ticket owns only T39's. A failure can come from a
     T-ticket that has no GD ticket: a follow-up ticket that T40, T42, T43 or T44 writes,
     which changes the specification or the catalog, can ride in the merge. T40 to T44
     themselves change neither (none of their Files touched tables names `docs/specs/pachinko.allium` or `docs/reference/testing.md`: T40:266-279, T41:252-271, T42:341-351, T43:354-364, T44:218-230). If any failure is another T-ticket's, **stop** and ask the user: this ticket's Verification assumes it ends
     with `just gleam-double` green, and another ticket's failure is never fixed here.
2. **The plan.** Re-anchor every place of Context, recount the `Settings(` and `Pocket(`
   lines, and write `ai_tmp/gd/GD22/plan.md`: the model's field or order and every place
   that sets or clears it; `front` and `harness.order`; the listing's function, its
   `Message`, its answer type and its order; each new test, the row it ports, and whether
   it is red or a control (step 5); each literal constructor that gains the default; the
   pins; the counts; `ai_tmp/gd/GD22/allowed.txt`, one `<module>.<name>` per line, in
   the residue's form (below, step 6), for each existing top-level declaration the plan
   changes other than by the default ("Decisions fixed"), `support/coverage.expected_rules`
   and `<module>.import` among them; and the test-count change, `delta`: the tests added less the tests removed,
   each named. This is the one place `delta` is fixed; Acceptance and Verification use
   it. Record `planned`, every `.gleam` file the plan changes or adds, by its path from
   the repository root, space-separated.
3. **Adversarial review, checkpoint 1** (conformance and breakage, on the plan).
   - Does off reach exactly today's guards and effects?
   - Does every place that creates, revives, releases, idles or lapses a pocket set or
     clear the standing as the landed specification says?
   - Can the listing change anything, or present `shed_at` order as version order?
4. **The mechanical part.** Add the field to `Settings` and `defaults()`, and to `Pocket`
   if the model puts it there, at its default in every literal constructor. A guide
   block that copies a line this step changes is copied into `gleam-double/README.md`
   in this step, since `guide_test`'s drift check reads every block against its source:
   if `Pocket` gains the field, that is each walkthrough snapshot's `Pocket(` (copied
   from `guide_test.gleam`, as at `:182-191` and the guide's `:570-580`), and any
   `Settings(` a block copies. Change nothing else. Run `just gleam-double-format`, then
   `just gleam-double`: every test that passed at step 1 passes. Quote the count.
5. **Red: the rulings.** Add the tests for the new rows and the decisions: with the
   switch on, a new pocket is claimed before an older one; two new pockets oldest first;
   a revived idle and a revived parked pocket at the back; a released new pocket with
   records left at the back; a lapsed new pocket keeps its standing and parks at the
   threshold; a lapsed ordinary pocket retried behind a waiting new pocket; and the
   listing of each queue, with the snapshot unchanged. Step 4 accepted the switch and
   ignores it, so some of these already hold. The red is the cases that tell the switch
   from today's order, each with a new pocket competing with an older ordinary one: the
   new pocket claimed first, and the lapsed ordinary pocket retried behind it. The
   cases today's double already passes with the switch ignored, such as two new pockets
   oldest first, a revived pocket at the back and a released pocket at the back, are
   controls, quoted passing; the plan marks each. Gleam stops at the first compile
   error, so the listing's tests, which name a root function the double does not have
   yet, come last: first run the ordering tests and quote each red and each control;
   then add the listing's tests and quote the compiler's error, which is their red.
6. **Green.** Change `front`, `harness.order`, the rules that set and clear the standing,
   and the comments; add the listing to `core` and the root; then the pins and the three
   counts. A guide block that copies a line this step changes (the revive rows of
   `internal/publish.gleam`, say) is copied into the guide in this step, since
   `guide_test`'s drift check reads it. Run `just gleam-double-format`, then
   `just gleam-double`. Then show that off is today's behaviour: write
   `ai_tmp/gd/GD22/residue.py`, run as
   `python3 -I ai_tmp/gd/GD22/residue.py <base> <root>`. It splits each module under
   `gleam-double/test` (`support/` among them) that existed at `base`, and the same
   module under `<root>/gleam-double/test`, into its top-level declarations: each `fn`,
   `const` and `type`, `pub` or not, with the `///` comment and attributes above it,
   keyed `<module>.<name>`, and the module's `import` lines and anything above its first
   declaration, keyed `<module>.import`; `<module>` is the path under `test/` without
   `.gleam`, as `support/coverage`. After dropping every line that only names the new
   field at its default, it prints the key of each declaration of `base` that differs or
   is gone, one per line, sorted by code point. Its control runs it on a scratch copy of
   the tree under `ai_tmp/gd/GD22/control/` with one assertion changed, one count in
   `support/coverage.gleam` changed and one default-field line added, and prints the
   assertion's function and `support/coverage.<constant>` only; quote it. Then run it
   on the tree, as Verification does, and write `ai_tmp/gd/GD22/residue.txt`. Each line
   must be in `allowed.txt`; any other is a finding.
7. **The guide.** Update the prose and tables of `gleam-double/README.md` at each place
   Context lists, and add the listing to "Time, identity and inspection"; the blocks
   moved in steps 4 and 6. Redraw each figure GD17 drew that the GD22 bullet of "Figures that
   later tickets must redraw" names, if GD17 has landed. Run `just gleam-double`.
8. **The notes.** In `gleam-double/SPEC-NOTES.md`, update G19, G50 and G64 to the landed
   listing, keep G64's identity question on its new premise, update item 4, empty "Open
   questions left untouched", and bring the rulings record's two rows up to date. If
   GD18 has landed, redraw its figures as the first acceptance criterion says. Run
   `just check-docs`.
9. **Verification, before the commit.** Run Verification's first block on the
   uncommitted tree; it ends with `just check`, which compares against the tree it
   started from and so passes on uncommitted work.
10. **Adversarial review, checkpoint 2** (conformance and breakage, the diff from
    `base`). With the switch off, did any test change other than by the default? Can a
    listing change state? Do `front` and `harness.order` agree with the switch on? Could
    a probe print nothing while its claim is false?
11. **Commit and hand back.** Commit the work. Rerun both blocks of Verification at that
    commit, before any other edit, and quote them, headed by the full commit id. Set
    `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
    notes, and commit them.
    **Stop** before pushing or opening a pull request.

## Acceptance criteria

- Every figure GD17 and GD18 drew that this change touches is redrawn in the work
  commit. In the guide, what the GD22 bullet of "Figures that later tickets must
  redraw" under `GD17-guide-figures.md`'s Open points names. In the notes, GD18's: the rulings lineage's nodes `R8` and `R11` (GD18's
  table of what each tracker redraws, under its Open points): `R8`, where open question 6
  now reads as landed, and `R11`, where open question 2 does; and a row of "What each trigger
  answers" for the listing, in the form step 1 fixed and GD18 draws: a read, as the lease
  view's row is, if the listing landed as a surface's exposure, or a trigger with what
  the root answers, if it landed as a `rule` fired through a table; either way with the
  landed specification's answer and what the root's listing answers. The
  finding-to-note matrix is untouched: it is indexed by finding, and open questions 2
  and 6 are not findings. If the plan shows that this ticket
  changes a finding's `Ruled` cell or an agreement-table pair after all, that label or
  edge is redrawn and the hand-back names it. If GD17 or GD18 has not landed at the
  base, that half is void and the hand-back says so: a figure ticket that lands later
  draws the tree it finds.
- Step 1 quotes the probes, T39's status, the decisions T39 quotes from T40, the full ids
  of `merge` and `base`, the one-ticket check's output, ending `one base ticket: ok` and the baseline, and
  attributes every baseline failure.
- `Settings` has six fields, `new_pocket_first` defaulting to `False`, and
  `config_test`'s defaults test pins all six.
- With the switch off, every test that passed at step 1 passes, and every line of the
  residue Verification regenerates is in step 2's `allowed.txt`.
- With it on, each behaviour of step 5 is pinned by a test, quoted red there or, for a
  control the plan marks, quoted passing.
- The listing is reached through the root and changes nothing, shown by complete
  snapshots and the clock and lease-id counts; each entry carries `reason` or
  `nacked_by`. If it landed as a rule, the coverage check covers it as a row.
- `front` and `harness.order` sort by one key.
- "Open questions left untouched" lists none, G64 keeps its identity question on the
  new premise, and the rulings record's two rows say the rulings landed.
- `just gleam-double` passes, the coverage check strict at the landed counts, its test
  count the baseline's plus step 2's change. If step 1 stopped on another T-ticket's
  failures, the user's answer is quoted, dated, in the hand-back.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as two `sh` scripts from the repository root; `set -eu` stops each at the first
command that fails. The first runs at step 9, on the uncommitted tree, and again at the
work commit; the second, the clean-tree check, runs at the work commit only. `base` is
the branch head step 1 records, `baseline` the tests run that step 1 quoted, `delta`
the change step 2 fixed, and `planned` as step 2 recorded it; set all four before the
first script. Every probe that passes by finding nothing follows a positive control.

```sh
set -eu
git cat-file -e "$base^{commit}"
test -n "$baseline"; test -n "$delta"; test -n "$planned"
git rev-parse HEAD
run=$(just gleam-double)
ran=$(printf '%s\n' "$run" | rg -o '^[0-9]+ tests run, [0-9]+ passed$')
test "$ran" = "$((baseline + delta)) tests run, $((baseline + delta)) passed"

# The specification has no open question left, and holds the switch.
if rg -n '^open question ' docs/specs/pachinko.allium; then exit 1; else test "$?" -eq 1; fi
conf=$(awk '/^config \{/,/^\}/' docs/specs/pachinko.allium)
probe=$(printf '%s\n' "$conf" | rg -c '^\s+new_pocket_first: Boolean = false$')
test "$probe" -eq 1

# Settings has six fields and the defaults hold the switch off. The control
# is the base's config.gleam, whose type has five.
fields='/^pub type Settings \{/,/^\}/'
old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:gleam-double/src/pachinko_double/config.gleam)
was=$(printf '%s\n' "$old" | awk "$fields")
probe=$(printf '%s\n' "$was" | rg -c '^    [a-z_]+: ')
test "$probe" -eq 5
now=$(awk "$fields" gleam-double/src/pachinko_double/config.gleam)
probe=$(printf '%s\n' "$now" | rg -c '^    [a-z_]+: ')
test "$probe" -eq 6
rg -q '^    new_pocket_first: False,$' gleam-double/src/pachinko_double/config.gleam

# "Open questions left untouched" quotes no question. The control is the
# base's notes, which quote six.
quoted='^- Question [0-9]+: "'
was=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:gleam-double/SPEC-NOTES.md)
probe=$(printf '%s\n' "$was" | rg -c "$quoted")
test "$probe" -eq 6
if rg -n "$quoted" gleam-double/SPEC-NOTES.md; then exit 1; else test "$?" -eq 1; fi

# The three counts are the landed sources'.
rows='^\| S[0-9]{3} \|'
rules='^rule .* \{$'
invs='^\s*invariant .* \{$'
n_rows=$(rg -c "$rows" docs/reference/testing.md)
n_rules=$(rg -c "$rules" docs/specs/pachinko.allium)
n_invs=$(rg -c "$invs" docs/specs/pachinko.allium)
cov=gleam-double/test/support/coverage.gleam
rg -q "^pub const expected_scenarios = $n_rows\$" "$cov"
rg -q "^pub const expected_rules = $n_rules\$" "$cov"
rg -q "^pub const expected_invariants = $n_invs\$" "$cov"

# Off is today's behaviour: the residue is regenerated, and every existing
# top-level declaration it lists (a function, a constant, a type or a
# module's imports), changed beyond the default's lines, is one step 2's plan
# allows. Step 6 ran residue.py's control. Both sides are sorted by code
# point, so `comm` reads them in one order.
test -f ai_tmp/gd/GD22/allowed.txt
python3 -I ai_tmp/gd/GD22/residue.py "$base" . >| ai_tmp/gd/GD22/residue.txt
cat ai_tmp/gd/GD22/residue.txt
allowed=$(LC_ALL=C sort ai_tmp/gd/GD22/allowed.txt)
extra=$(printf '%s\n' "$allowed" | LC_ALL=C comm -23 ai_tmp/gd/GD22/residue.txt -)
test -z "$extra"

# Only the files "Files touched" names for the work changed: every name that
# differs from `base`, tracked or new, is in the list, and every `.gleam` one
# is in step 2's `planned`. `inlist` says whether a space-separated list holds
# a word whole. The first control holds one name in the list and two outside;
# the second, one planned module and one unplanned.
allow='^gleam-double/(src|test)/.*\.gleam$|^gleam-double/(README|SPEC-NOTES)\.md$'
probe=$(printf '%s\n' 'gleam-double/test/support/coverage.gleam' 'Justfile' 'pixi.lock' | rg -c -v "$allow")
test "$probe" -eq 2
inlist() { case " $1 " in *" $2 "*) return 0 ;; *) return 1 ;; esac; }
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

No probe counts the literal `Settings(` constructors: a record update's `..` can sit on
the next line, so a line pattern cannot tell the two apart. The compiler is the check,
since a literal that names five fields does not build. The builder quotes
`residue.txt`. The allowlist covers the work: the two `.scratch/` files of Files touched
change in the record commit, after the block's last run. The builder runs each
control first, and corrects a pattern, saying so under Departures, if one does not
behave as written.

## Hand-back notes

Written by the builder.

## Open points

- The `new_pocket_first` model, the listing's four points and any rename are T39's and
  T40's; this ticket reads them at step 1.
- If T46 lands before T39, T39's "every scenario unchanged" is measured against the tree
  with T46 in it; GD20 and this ticket each re-read the other's landed text.
- Whether a shed entry needs an identity of its own stays G64's question.
- A failure at step 1 caused by a T-ticket with no GD ticket of its own (a follow-up of
  T40, T42, T43 or T44 riding in the merge, which changes the specification or the
  catalog, such as the follow-up that lands T40's pocket-order ruling, which T39 waits
  on; T40 to T44 themselves change neither) has no owner in this series; step 1 stops
  and asks the user.
- **The one-ticket check's limits, which GD19 to GD24 share.** It opens a merge that is
  no pull request's one level only, and credits a pull request's merge by its subject:
  a pull request of T39's that itself merged another base ticket's branch, or a change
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
  that brought T45's pull request is caught on two conditions, both in the block: the
  merge of `main` changes the specification or the catalog against its first parent
  (`touches "$s" || continue` skips it otherwise), and T45's pull request's merge sits
  on the first-parent line of that merge's second parent, the one level the block
  opens (`git rev-list --first-parent "$s^1..$s^2"`), and changes either file against
  its own first parent. The first row of step 1's controls, `merge 21389fd` bringing
  T35's pull request #49, is such a case.
