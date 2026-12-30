---
id: GD21
title: "Gleam double: the start of a deployment as a rule, and the Queue's first position, following T47"
status: todo
depends_on: [GD16]
parallel_with: []
branch: build-gleam-double
estimated_size: L
---

# GD21: Gleam double: the start of a deployment as a rule, and the Queue's first position, following T47

## Context

`tickets/T47-start-rule-and-config-bounds.md` lands two rulings of 2026-11-24. On
finding 14: **model the refusal as a rule**; starting a deployment is a trigger whose
`requires` are the five config bounds, and the rule creates the Queue (T47:35-42). On
finding 13's first position: the first position, unspecified or 0, is an open point of
T47, settled after T40's pocket-order decision (T47:58-70). T47 leaves seven points to
the maintainer at its step 3: the first position, S005 and compile time, the rule's
shape and the fate of `given`, who starts a deployment, whether the five config
invariants stay, one refusal or the first of several, and the double's base
(T47:343-372). The refusal's name, and how Allium states a named refusal, are T43's
(T47:44-48, 73-75).

T47 scopes "the double" as the Python double, "if the base holds it" (T47:295-296,
396-399). It names no file under `gleam-double/`. T47 is not edited: this ticket is the
Gleam double's side of the same rulings, and it follows the specification as T47 lands
it.

### The precondition

T47's specification change must be on `build-gleam-double` before step 2. T-tickets
branch from `main` (`tickets/CONVENTIONS.md` §11), and `main`
(`611a86e1bf72cd5db20a68d61ed6dab6efa42fcc`) holds neither `double/` nor
`gleam-double/`. So T47's change reaches this branch only by a merge the user
authorises. That merge brings no other behaviour-changing base ticket (T39, T45, T46,
T48 or T49); step 1 checks it. The one-per-merge rule is the user's ruling of
2026-11-30 for T39, T45, T46 and T47; T48 and T49 were added to its list on 2026-12-01.

The upstreams are open. T47 has `depends_on: [T40, T43]` and starts only after both
have merged (T47:302-304). At `bd48a536095c8b0feee61317d51b627a3bee37d7`,
`tickets/T40-pocket-order-model.md` and `tickets/T43-caller-contract.md` are both
`status: todo`. T43's open point 8 names the start rule's refusal (T43:166-172); T40
decides what a position is, on which the first position rests. T47 may also wait on a
T40 follow-up that changes `Queue` or positions (T47:75-78).

### What the double does today

The double already does both halves, in two places, and neither is a rule. The
bounds are checked when a `Config` is made, and the Queue is created when the owner
starts. What T47 adds is one modelled start operation that does both. Every place is
the double at `bd48a536095c8b0feee61317d51b627a3bee37d7`, with a content anchor for
step 2, since GD13 to GD18 land first, and GD19, GD20, GD22, GD23 or GD24 may, and move lines.

| Place | At the base | Anchor |
| --- | --- | --- |
| The module header: a `Config` can only be made by `new`, which refuses values that break a config invariant (G02) | `config.gleam:1-3` | a1 |
| `Settings`, the five plain values; `Config`, opaque, "settings that passed `new`" | `config.gleam:9-23` | a2 |
| `new`, which answers `ConfigRefused` naming every broken invariant in the specification's order, and admits 1 and 0 | `config.gleam:41-49` | a3 |
| `broken`, the five bounds by invariant name | `config.gleam:51-62` | a4 |
| `ConfigRefused(invariants: List(String))` | `refusals.gleam:12-14` | a5 |
| The root's `start(config, now, lease_id)`, which builds `model.new(config)` and starts the actor; it answers `actor.StartResult(Subject(Message))` and no `Outcome` | `src/pachinko_double.gleam:99-113` | a6 |
| `model.new`, a new state whose `Queue(next_position: 0)` is the first position (G04) | `model.gleam:153-166`, the 0 at `:159` | a7 |
| `inspection.empty`, "the snapshot of a new queue over these settings", whose `next_position: 0` is the first position again; six test lines call it, three of which compare a whole snapshot built on it (a15) | `inspection.gleam:42-56`, the 0 at `:47` | a8 |
| The checker's five config invariants | `invariants.gleam:79-83` | a9 |
| The registry, which holds no start table | `internal/core.gleam:318-337` | a10 |

The anchors, one `rg` pattern each:

```text
a1: refuses values that break
a2: pub type Settings|pub opaque type Config
a3: pub fn new\(settings
a4: fn broken\(
a5: ConfigRefused\(
a6: ^pub fn start\(
a7: Queue\(next_position: 0\)
a8: next_position: 0,
a9: (ExpiryLimit|PullBatch)Positive|TtlNonNegative
a10: pub fn registry\(
```

All under `gleam-double/src/pachinko_double/`, the root aside. The tests:

| Place | At the base | Anchor |
| --- | --- | --- |
| S003, S004 and S005, a negative-limit test and the defaults; S005's `impl-choice` comment | `config_test.gleam:1-5`, `:17-39`, `:53-98`, `:138-162` | a11 |
| `config.new(` call sites: 15 lines, in `config_test` 6, `lease_end_test` 2, `owner_test` 2, and 1 each in `README.md`, `guide_test`, `support/harness.gleam`, `settle_test` and `inspection_test` | `rg -c 'config\.new\(' gleam-double/src gleam-double/test gleam-double/README.md` | a12 |
| The config invariants' controls | `invariants_test.gleam:119-143`, `:869-913` | a13 |
| 25 `impl-choice` lines that rest on absolute positions: `publish_test` 8, `settle_test` 7, `lease_endings_test` 5, `guide_test` 2, `lease_test` 2, `parking_test` 1 | found by the anchor's command | a14 |
| The six lines that call `inspection.empty`. Three compare a whole snapshot built on it, and so pin the 0 (G04): `owner_test.gleam:54`, `:63` and `:95`, which GD19 rewrites if it lands first. The other three do not pin it: a fixture that sets its own `next_position` (`inspection_test.gleam:172`), a views assertion (`:294`) and an invariant check (`invariants_test.gleam:458`) | `rg -n 'inspection\.empty\(' gleam-double/test gleam-double/README.md` | a15 |
| The walkthrough's snapshots, whose `next_position` values (2 to 6) rest on the first position | `README.md:574-1254`, copied from `guide_test.gleam` | a16 |
| The pins: the root's items and its `pub fn` signatures; the refusals' vocabulary; the `String` lines `ConfigRefused(invariants: List(String))` and `fn broken(settings: Settings) -> List(String) {` | `interface_test.gleam:604-626`, `:1068-1082`, `:1985-2040` | a17 |
| The counts | `support/coverage.gleam:29-33`: 93, 32, 35 | a18 |

The anchors, one `rg` pattern each:

```text
a11: Scenario\("S00[345]"\)|impl-choice
a12: config\.new\(
a13: (ExpiryLimit|PullBatch)Positive|TtlNonNegative
a14: impl-choice.*(G04|G16|G29|G33|G48)
a15: inspection\.empty\(
a16: next_position: [0-9]
a17: ConfigRefused|fn broken
a18: ^pub const expected_
```

The guide, `gleam-double/README.md`: the `config` row of the entities table (`:88`); the
sentence on `config.defaults()` (`:148`); `config.new` enforcing the five config
invariants (`:250`); "Positions start at 0 (G04)" (`:483`); and "The setting"'s
`config.new` block (`:487-501`) with "position 0 and the record position 1" (`:566`).

The notes, `gleam-double/SPEC-NOTES.md`: G02 (`:2633`), G04 (`:405`), G16 (`:2710`), G29
(`:2780`), G33 (`:2859`) and G48 (`:2905`); the findings table's rows 13 and 14
(`:114-115`).

### What the merge does to `just gleam-double`, and the question it raises

`gleam-double/test/support/coverage.gleam` reads the specification on every run. A start
rule adds a rule, so after the merge the coverage check faults: "the specification holds
N rules, and the check expects 32", and `<StartRule> is a row of no table`. If the five
config invariants go, it faults on the invariant count, on the five registry entries
and on their controls as well.

The rule half covers a rule only when it is a row of a table in `core.registry()` and a
test that passed fired that row (`coverage.gleam:128-185`). Today `start` runs no table
and answers no `Outcome.fired`. How the start becomes a row a test sees fire, and what
`start` answers when the row's guard fails, is this ticket's design question. Step 2
drafts it and checkpoint 1 reviews it before any edit.

## Goal

The Gleam double starts a deployment through one rule: a row of a registered table
whose guard is the bounds the landed specification states and whose effect creates the
Queue with the first position the landed specification gives. Settings outside a bound
are refused under the landed name, and no owner and no queue are made. The absolute
positions the tests assert are the specification's or stay `impl-choice`, as landed.
`just gleam-double` passes with the coverage check strict at the landed counts.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules | The start rule, under its landed name |
| Invariants | The five config invariants, kept or removed as landed |
| Scenarios | S003, S004 and S005; S011, S012, S014, S015, S016 and S022 as landed; any row T47 adds, fixed at step 1 |

## Decisions fixed in this ticket

These hold whatever T47's step 3 answers:

- **The double follows the landed specification**, not this ticket's reading of T47.
- **The bounds are checked once, by the start rule.** The rule's guard holds every
  bound the landed specification states, and its refusal is the start's refusal. A
  second check in `config.new` would leave the rule's refusal unreachable through
  `start`, so `config.new` stops refusing, or goes; the plan says which, and what
  `Config` becomes.
- **The start rule is a row of a table in `core.registry()`,** run by the apply step
  over a state that holds no Queue yet, so that the coverage check's rule half covers it
  as it covers every other rule. A test fires it and reads the rule's name in the names
  the run returns.
- **No owner exists before a refused start.** The refusal is answered to the caller of
  `start`, and no process holds a state. The tests of S003, S004 and S005 assert the
  refusal itself, as today (G02).
- **The boundary values are admitted:** 1 for each limit and 0 for each TTL, as today.
- **The first position is the landed one.** `model.gleam`'s 0 at
  `Queue(next_position: 0)` becomes the start rule's effect's value. `inspection.empty`'s
  0 follows it; the plan says whether `empty` reads it from the rule or repeats it, and a
  repeated value is named in the hand-back. If the landed text gives 0, the 25
  `impl-choice` lines on absolute positions lose the label, each rewritten to say the
  value is the specification's, and G04, G16, G29, G33 and G48 are marked answered. If it
  is unspecified, the six rows S011, S012, S014, S015, S016 and S022 follow T47's step 3
  answer, labelled or rewritten to assert order only, as the Rust's landed tests do; the
  other 19 lines stay labelled.
- **The rulings record GD16 creates** says the 2026-11-24 rulings on finding 14 and on
  finding 13's first position landed: by T47 at the merge commit step 1 records, and in
  the Gleam double by this ticket. GD16's draft writes a row for this ruling whose last cell says the Gleam
  ticket follows the T-ticket; this ticket brings the row up to date, or adds the row
  GD16's landed form asks for a landing. Its form is GD16's, read at step 1.

Step 1 fixes these from the landed text, each with its path and line:

- **The rule's name, its trigger and its arguments**, and whether a surface provides it.
- **The refusal's name**, and whether it names every broken bound or the first in a
  fixed order (T43's point 8, T47's point 6). `ConfigRefused` is renamed only if the
  landed name differs.
- **Whether the five config invariants stay.** If they go, the checker loses five
  entries and the five controls go; if they stay, their comments name the rule.
- **The first position**, 0 or unspecified, and what T47 did with the six rows.
- **S005's catalog description**, which may say the Rust refuses by type; the Gleam
  double refuses a negative TTL at run time, and the test stays `impl-choice` only if the
  landed row asks for something the double cannot show.
- **Whether `entity Queue` gained a field** (T42's latest time, if merged). If it did,
  that field's first value is the start rule's too, and the plan says so.
- **The three counts.**

The test-count change is fixed once, by step 2's plan, from the tests that plan names;
Acceptance and Verification use that number.

## Non-goals

- No change to `docs/specs/`, `docs/reference/`, `crates/`, `double/` or `tickets/`.
- No new bound, no default changed, no write-ahead log, recovery or restart.
- No change to the pocket-order model: a T40 follow-up's Gleam side is not this
  ticket's.
- No refusal named but the start's.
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
  prints Python. T47's own step 7, the Python double's, is read in its hand-back and
  commit messages only, and any Python excerpt or `double/` path a hand-back quotes is
  skipped, never used.
- **Rule 1's porting rule** reads S005's owning Rust test, a `compile_fail` doctest in
  `crates/libpachinko/src/config.rs`, as it did; the six position rows are ported from
  the landed Rust tests in `crates/libpachinko/tests/queue/publish.rs`.
- **Rule 3.** The coverage check stays strict, at the landed sources' counts.
- **Rule 4.** "A refusal changes nothing" has no before for a refused start; the start's
  tests assert the refusal and that no owner was made, as G02 records.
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
  mkdir -p ai_tmp/review/GD21-<n>
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD21-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD21-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `ai_tmp/review/GD21-<n>/findings-<lens>.md` with `Source: last-message`
  as its first line. A runner polls on the process id or on `GD21-<n>/last-<lens>.md`,
  never the bare file name. A run that ends on a usage limit is an incomplete lens, never
  a clean one: the builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 at step 3, after the plan and before any edit, and 2 at
  step 9, before the work commit.
- The lenses are conformance and breakage, and checkpoint 1 adds `design`, since step 2
  drafts how the start becomes a row. The design lens asks whether the start rule is
  reachable from the rule's name, whether anything but the owner holds queue state,
  whether a refused start can leave a process behind, and whether `config`'s job is
  still one job.
- The conformance brief names this ticket's path, its "Decisions fixed in this ticket",
  `docs/specs/pachinko.allium` as landed, and T47's, T43's and T40's hand-backs.
- Two references, both recorded at step 1. `merge` is the merge commit that brought T47
  in: the upstream specification and catalog diffs are `merge^1..merge`, and the rulings
  record cites it. `base` is this branch's head at step 1, before any edit: checkpoint
  2's diff, the controls that read `base`, the scope check's diff and the baseline count come from
  it, so a GD ticket that landed after the merge is not in this ticket's diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/internal/start.gleam` | new, if the plan puts the table there | The start table and its row |
| `gleam-double/src/pachinko_double/internal/core.gleam` | shared, own lines | The registry's entry, and the apply step's start |
| `gleam-double/src/pachinko_double.gleam` | shared, own lines | `start`, its answer and its header |
| `gleam-double/src/pachinko_double/config.gleam`, `refusals.gleam`, `model.gleam`, `invariants.gleam` | shared, own lines | `new` and `broken`; the refusal's name; `model.new` and the first position; the five invariants as landed |
| `gleam-double/test/config_test.gleam` | shared, own lines | S003, S004, S005 and their neighbours against the rule |
| `gleam-double/test/support/harness.gleam` | shared, own lines | `start` and `fixture_with` against the new `start` |
| The tests that call `config.new`, carry a position `impl-choice`, or compare a whole new snapshot | shared, own lines | As step 2's plan lists |
| `gleam-double/test/interface_test.gleam` | shared, own lines | The pins Steps names |
| `gleam-double/test/support/coverage.gleam` | shared, own lines | The three counts |
| `gleam-double/README.md` | shared, own lines | The places Context lists, a rule-table row for the start rule, and every fenced block that copies a changed line |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | G02, G04, G16, G29, G33, G48, rows 13 and 14; the rulings record's row brought up to date |
| `.scratch/gleam-double/GD21-start-rule-and-config-bounds.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD21's Status cell |

## Steps

Each red step quotes the failing test's name and message, or the compiler's error,
headed by the full commit id and "with uncommitted changes". Evidence goes under
`ai_tmp/gd/GD21/`.

1. **The precondition, the base and the baseline.** No edit in this step.
   - Read the start rule's name from T47's hand-back, then probe the specification:
     the rule exists once, and its block holds each bound in a `requires` exactly once.
     Each bound is counted on its own, so a duplicate cannot stand in for a missing
     bound, and each pattern is anchored at both ends, so `>= 10` is not `>= 1`. At the
     base no `requires` names a bound: the three `requires` that read `config.` hold it
     on the right of a comparison (`:738`, `:754`, `:783`), and the anchored patterns do
     not take them. The controls are the base's text, and the base's text with a near
     miss and a duplicate appended.

     ```sh
     start='<StartRule>'   # from T47's hand-back
     per_bound() {   # each bound's count of `requires` lines in the text on stdin
       text=$(cat)
       for bound in 'max_consecutive_expiries >= 1' 'max_pull_batch >= 1' 'lease_ttl >= 0\.seconds' 'superseded_ttl >= 0\.seconds' 'dead_letter_ttl >= 0\.seconds'; do
         n=$(printf '%s\n' "$text" | rg -c "^\\s*requires: config\\.$bound\$") || n=0
         printf '%s %s\n' "$n" "$bound"
       done
     }
     old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:docs/specs/pachinko.allium)
     printf '%s\n' "$old" | rg -c '^\s*requires: .*config\.'   # prints 3
     printf '%s\n' "$old" | per_bound   # prints 0 for each bound
     printf '%s\n    requires: config.max_pull_batch >= 10\n    requires: config.lease_ttl >= 0.seconds\n    requires: config.lease_ttl >= 0.seconds\n' "$old" | per_bound   # 2 for lease_ttl, 0 for each other
     rg -c "^rule $start " docs/specs/pachinko.allium   # must print 1
     awk "/^rule $start \\{/,/^\\}/" docs/specs/pachinko.allium | per_bound   # must print 1 for each bound T47's hand-back lists
     ```

     If the rule is absent or found more than once, if any bound T47's hand-back lists
     prints other than 1, or if `tickets/T47-start-rule-and-config-bounds.md` is not
     `status: done` here, **stop** and tell the user. If the landed rule states its
     bounds in another form, record the form and adapt the pattern, saying so, and then
     apply the same stops.
   - Check that GD16 is `status: done`. If not, stop.
   - Record the two references, and check the one-per-merge rule: a merge brings at
     most one behaviour-changing base ticket (T39, T45, T46, T47, T48, T49), and its GD
     ticket runs to green before the next such merge (ruled 2026-11-30 for the first
     four; T48 and T49 added on 2026-12-01). Run the block as one `sh` script
     from the repository root; from Git it reads commit subjects and changed names only,
     never a file's text. `merge` is the first commit on this branch's first-parent line that
     contains the earliest merge of a pull request from T47's branch
     (`Merge pull request #N from <owner>/ticket/t47-start-rule-and-config-bounds`) that changed the
     specification or the catalog. No ticket's `status:` line is read for it: a ticket's
     record commit can land after its work, in a later pull request. `base` is
     `git rev-parse HEAD` now, before any edit. Every first-parent step from `merge` to
     `base` that changed either file is attributed by the subject of the pull request's
     merge that brought it; a merge that is not a pull request's, such as a merge of
     `main` into this branch, is opened once and each first-parent step it brings is
     attributed in turn. A step of T47's prints `self`; of T39, T45, T46, T48 or T49, or
     of no pull request, `stop`; of any other ticket, `note`. A behaviour-changing base ticket
     that landed before `merge` is a `stop` unless its GD ticket is `status: done`. The
     block must print a `self` line and end `one base ticket: ok`. No `merge`, or any
     `stop` line, is a **stop**: tell the user, and edit nothing.

     ```sh
     self=47; others='39:GD22 45:GD19 46:GD20 48:GD23 49:GD24'   # T47; the other behaviour-changing base tickets, each with its GD ticket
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
     | `35` | `32:GD21 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | as above, then `stop T32 landed before the merge and GD21 is not done`; `stop`, exit 1 |
     | `32` | `34:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | one merge that brought two pull requests: `self 7a79743` and `stop c0f28e8 brings T34`; `stop`, exit 1 |
     | `32` | `35:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | the same merge with T34 not in the list: `note c0f28e8 brings T34`; `ok`, exit 0 |
     | `32` | `35:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 3acf093`, then a later merge brings T35: `stop c07ba216bac1d0fb99f71dfc150e22187d396112 brings T35`; `stop`, exit 1 |
     | `34` | `32:GD12` | `a4b8273a0d2af11ca7c8113f8c4bc9c25bbff66e` | `pr c0f28e8`, pull request #45, which moved no `status:` line (#47 moved it and changed neither file); `merge a4b8273`; `ok`, exit 0 |
     | `35` | `32:GD12` | `bd48a536095c8b0feee61317d51b627a3bee37d7` | `stop 836c631` and `stop 5e1e4f3`, each `brings no base ticket`: direct commits `e92abc1` brought; `stop`, exit 1 |

     With `base=$(git rev-parse HEAD)` before T47 lands, it prints
     `stop: no pull request of T47 changed the specification or the catalog` and exits 1.

     Record, too, every ticket file the merge changed
     (`git diff --name-only "$merge^1" "$merge" -- tickets/`) and which it moved to
     `done`.
   - Read T47's hand-back, with the maintainer's dated answers and T43's and T40's
     decisions it quotes, and the start rule, `given`, `entity Queue` and the config
     invariants as landed. Diff `docs/reference/testing.md` across the merge
     (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`) for S003, S004, S005,
     the six position rows and any new row.
   - Fix each item of the second list of "Decisions fixed", with its path and line.
   - Run `just gleam-double` and `just check` on the untouched worktree. Quote each one's
     last line and the line `N tests run, M passed` (M is below N when the merge left
     failures), headed by `base`; `baseline` is N. `just check` stops at its first
     failing recipe: name that recipe, and attribute its failure apart from those
     `just gleam-double` prints. Record every failure, and attribute each to the
     T-ticket that caused it; this ticket owns only T47's. A failure can come from a
     T-ticket that has no GD ticket: a follow-up ticket that T40, T42, T43 or T44 writes,
     which changes the specification or the catalog, can ride in the merge. T40 to T44
     themselves change neither (none of their Files touched tables names `docs/specs/pachinko.allium` or `docs/reference/testing.md`: T40:266-279, T41:252-271, T42:341-351, T43:354-364, T44:218-230). If any failure is another T-ticket's, **stop** and ask the user: this ticket's Verification assumes it ends
     with `just gleam-double` green, and another ticket's failure is never fixed here.
2. **The plan and the start's design.** Re-anchor every place of Context. Record
   `planned`, every `.gleam` file the plan changes or adds, by its path from the
   repository root, space-separated. Write `ai_tmp/gd/GD21/plan.md`:
   - How the start runs. One form to weigh, not a ruling: a table whose input is the
     `Settings`, run by the apply step over a state that holds the settings and no
     Queue; the row's guard is the bounds, its effect sets the Queue with the first
     position, and no guard holding answers the refusal. `start` runs it before it
     starts the actor, and answers the refusal or the started owner. Say what `start`
     answers, and how a test reads that the rule fired: the run's names, as
     `core.run` returns them, or a field of what `start` answers.
   - What `config.new` and `Config` become, and every `config.new(` caller's change.
   - Each test removed, changed or added, with the clause that moves it, among them
     each of the 25 position lines, and `labelled`, the number of them left
     `impl-choice`; the counts; and the test-count change, `delta`: the tests added less
     the tests removed, each named. This is the one place `delta` is fixed; Acceptance
     and Verification use it.
3. **Adversarial review, checkpoint 1** (conformance, breakage and design, on the plan).
   - Is the start rule a row the coverage check covers, fired by a passing test?
   - Can a refused start leave an owner, a process or a state behind?
   - Is any bound checked twice, so that one check's refusal is unreachable?
   - Does each position line's fate follow the landed first position?
4. **Red.** Change S003, S004 and S005, and add a test that the start rule fires on
   admitted settings and creates the Queue at the landed first position. Gleam stops at
   the first compile error, so the red comes in two runs. First add the tests that
   build against today's double and run `just gleam-double`: each fails at run time on
   the old answer; quote each. Then add the tests that name what the double does not
   have yet, such as the new `start`'s answer or a renamed refusal, and run it again:
   quote the compiler's error, which is those tests' red. A boundary test that admits 1
   and 0 passes today; it is a control, quoted passing.
5. **Green.** Add the table, its registry entry and the new `start`; change `config`,
   `refusals`, `model` and `invariants` as step 1 fixed; change the callers, the harness
   and the position lines; then the pins in `interface_test.gleam`: the root's `start`
   signature, the refusals' vocabulary if the name changed, the `String` lines that
   moved with `broken` or `ConfigRefused`, `internal_modules()` if a module was added,
   and each count in a test's name or comment. Set the three counts. `guide_test`'s
   drift check reads every fenced block of the guide against its source, so every block
   that copies a line this step changes, in `src/` or in `guide_test.gleam` (the
   setting's `config.new`, a walkthrough snapshot's `next_position`), is copied into the
   guide in this step. Run `just gleam-double-format`, then `just gleam-double`.
6. **The guide.** Update the prose and tables of `gleam-double/README.md` at each place
   Context lists, and add the start rule's row to the rule table; the blocks moved in
   step 5. Redraw each figure GD17 drew that the GD21 bullet of "Figures that later
   tickets must redraw" names, if GD17 has landed. Run `just gleam-double`.
7. **The notes.** In `gleam-double/SPEC-NOTES.md`, mark G02 answered and landed, and G04
   as the first-position answer says, in GD16's form; update G16, G29, G33, G48 and rows
   13 and 14, with their `Ruled` cells (row 13's for T47's half only); bring the rulings
   record's row up to date; and, if GD18 has landed, redraw its figures as the first
   acceptance criterion says. Run `just check-docs`.
8. **Verification, before the commit.** Run Verification's first block on the
   uncommitted tree; it ends with `just check`, which compares against the tree it
   started from and so passes on uncommitted work.
9. **Adversarial review, checkpoint 2** (conformance and breakage, the diff from
   `base`). Can settings outside a bound start an owner? Is the boundary admitted? Does
   any `impl-choice` line still cite G04 for a value the specification now fixes? Could
   a probe print nothing while its claim is false?
10. **Commit and hand back.** Commit the work. Rerun both blocks of Verification at that
    commit, before any other edit, and quote them, headed by the full commit id. Set
    `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
    notes, and commit them.
    **Stop** before pushing or opening a pull request.

## Acceptance criteria

- Every figure GD17 and GD18 drew that this change touches is redrawn in the work
  commit. In the guide, what the GD21 bullet of "Figures that later tickets must
  redraw" under `GD17-guide-figures.md`'s Open points names. In the notes, GD18's: the rulings lineage's node `R21` (GD18's table of
  what each tracker redraws, under its Open points), where finding 14 and finding 13's first position
  now read as landed; the finding-to-note matrix's labels for findings 13 and 14, whose
  `Ruled` cells step 7 changes, and any edge whose agreement-table pair this ticket
  changes; and a row of "What each trigger answers" for the start, with the landed
  specification's answer and what `start` answers. If GD17 or GD18 has not landed at
  the base, that half is void and the hand-back says so: a figure ticket that lands
  later draws the tree it finds.
- Step 1 quotes the probe, T47's status, the decisions T47 quotes from T43 and T40, the
  full ids of `merge` and `base`, the one-ticket check's output, ending `one base ticket: ok` and the baseline,
  and attributes every baseline failure.
- The start rule is a row of a table in `core.registry()`, fired by a passing test, and
  the coverage check covers it.
- Settings that break a bound are refused under the landed name, with every broken bound
  or the first as landed, and no owner is started; 1 for each limit and 0 for each TTL
  are admitted. Each refusal is pinned by a test quoted red at step 4, and the boundary
  by a control quoted passing there.
- A new queue's first position is the landed one, and every absolute-position line
  either rests on it or stays `impl-choice`, as step 1 fixed; `labelled` of them stay
  labelled, as step 2's plan says.
- No bound is checked in two places: the printed bound comparisons are the start row's
  guard alone, as the hand-back quotes.
- `just gleam-double` passes, the coverage check strict at the landed counts, its test
  count the baseline's plus step 2's change. If step 1 stopped on another T-ticket's
  failures, the user's answer is quoted, dated, in the hand-back.
- The rulings record's row says the ruling landed, and G02 is marked answered.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as two `sh` scripts from the repository root; `set -eu` stops each at the first
command that fails. The first runs at step 8, on the uncommitted tree, and again at the
work commit; the second, the clean-tree check, runs at the work commit only. `base` is
the branch head step 1 records, `baseline` the tests run that step 1 quoted, `start` the
rule's landed name, and `delta`, `labelled` and `planned` step 2's; set all six before
the first script. Every probe that passes by finding nothing follows a positive control.

```sh
set -eu
git cat-file -e "$base^{commit}"
test -n "$baseline"; test -n "$delta"; test -n "$start"; test -n "$labelled"; test -n "$planned"
git rev-parse HEAD
run=$(just gleam-double)
ran=$(printf '%s\n' "$run" | rg -o '^[0-9]+ tests run, [0-9]+ passed$')
test "$ran" = "$((baseline + delta)) tests run, $((baseline + delta)) passed"

# The specification holds the rule once, and a row of that name appears
# once under src/. That the row is in a registered table and fired by a
# passing test is the coverage check's, strict and green above; this probe
# catches a second row of the name. The control counts a row's name line
# and refuses a longer name.
n=$(rg -c "^rule $start " docs/specs/pachinko.allium)
test "$n" -eq 1
pattern="^\\s*\"$start\",\$"
probe=$(printf '      "%s",\n      "%sX",\n' "$start" "$start" | rg -c "$pattern")
test "$probe" -eq 1
rows=$(rg -c "$pattern" gleam-double/src)
printf '%s\n' "$rows"
total=$(printf '%s\n' "$rows" | awk -F: '{s+=$NF} END {print s+0}')
test "$total" -eq 1

# Each bound is compared exactly once in code under src/, outside the
# checker's invariants: in the start row's guard, which the builder reads in
# the printed line. A comment line, such as a quoted `requires:`, is not
# code and is not counted. Each bound is matched whole (`\b` at both ends),
# so `max_pull_batch >= 10` is not `max_pull_batch >= 1`. The controls:
# `code` keeps a code line and drops a comment, the base's config.gleam
# holds each bound once, and the bound with a digit appended matches
# nothing. Step 1 drops from the list any bound the landed rule does not
# hold, or adapts its form, and says so.
code='{ l = $0; sub(/^[^:]*:[0-9]+:/, "", l); if (l ~ /[^[:space:]]/ && l !~ /^[[:space:]]*\/\//) c++ } END { print c + 0 }'
probe=$(printf '%s\n' 'src/a.gleam:3:/// requires: config.max_pull_batch >= 1' 'src/a.gleam:9:    settings.max_pull_batch >= 1,' | awk "$code")
test "$probe" -eq 1
old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:gleam-double/src/pachinko_double/config.gleam)
for bound in 'max_consecutive_expiries >= 1' 'max_pull_batch >= 1' 'lease_ttl >= 0' 'superseded_ttl >= 0' 'dead_letter_ttl >= 0'; do
  whole="\\b$bound\\b"
  probe=$(printf '%s\n' "$old" | rg -c "$whole")
  test "$probe" -eq 1
  near=$(printf '    settings.%s0,\n' "$bound" | rg -c "$whole") || near=0
  test "$near" -eq 0
  where=$(rg -n "$whole" gleam-double/src --glob '!invariants.gleam') || test "$?" -eq 1
  printf '%s\n' "$where"
  n=$(printf '%s\n' "$where" | awk "$code")
  test "$n" -eq 1
done

# Every place under src/ that writes a first position is printed for the
# builder to read against the plan. The control is the base, where there are
# two: model.new's and inspection.empty's.
pattern='Queue\(next_position: [0-9]+\)|^\s*next_position: [0-9]+,$'
base_src=$(git grep -c -E 'Queue\(next_position: [0-9]+\)|^[[:space:]]*next_position: [0-9]+,$' bd48a536095c8b0feee61317d51b627a3bee37d7 -- gleam-double/src)
printf '%s\n' "$base_src"
probe=$(printf '%s\n' "$base_src" | awk -F: '{s+=$NF} END {print s+0}')
test "$probe" -eq 2
homes=$(rg -n "$pattern" gleam-double/src) || test "$?" -eq 1
printf '%s\n' "$homes"

# The position lines left labelled: `labelled`, as step 2's plan says. The
# control is the base's 25. `--no-filename` keeps the file names out; `-h`
# would print ripgrep's help.
pattern='G04|G16|G29|G33|G48'
was=$(git grep -h 'impl-choice' bd48a536095c8b0feee61317d51b627a3bee37d7 -- gleam-double/test)
probe=$(printf '%s\n' "$was" | rg -c "$pattern")
test "$probe" -eq 25
now=$(rg --no-filename 'impl-choice' gleam-double/test)
left=$(printf '%s\nG04\n' "$now" | rg -c "$pattern")
printf 'position lines left labelled: %s\n' "$((left - 1))"
test "$((left - 1))" -eq "$labelled"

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

The builder compares the printed bound comparisons and the printed homes of the first
position with step 2's plan, and quotes both. The registry probe counts the
rule's name as a row's first argument, the form every table under `internal/` uses; if
the plan writes the row otherwise, the builder adapts the pattern and says so. The
allowlist covers the work: the two `.scratch/` files of Files touched change in the
record commit, after the block's last run.

## Hand-back notes

Written by the builder.

## Open points

- The rule's name, its refusal's, the first position, the five invariants' fate and
  S005's wording are T47's, T43's and T40's; this ticket reads them at step 1.
- What `start` answers on a refused start is the design question of step 2 and
  checkpoint 1. It changes the root's interface, which GD08's and GD12's pins hold.
- A T40 follow-up that moves positions or `Queue` has no Gleam ticket yet.
- A failure at step 1 caused by a T-ticket with no GD ticket of its own (a follow-up of
  T40, T42, T43 or T44 riding in the merge, which changes the specification or the
  catalog, such as the T40 follow-up on `Queue` or positions that T47 may wait on; T40
  to T44 themselves change neither) has no owner in this series; step 1 stops and asks
  the user.
- **The one-ticket check's limits, which GD19 to GD24 share.** It opens a merge that is
  no pull request's one level only, and credits a pull request's merge by its subject:
  a pull request of T47's that itself merged another base ticket's branch, or a change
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
  that brought T46's pull request is caught on two conditions, both in the block: the
  merge of `main` changes the specification or the catalog against its first parent
  (`touches "$s" || continue` skips it otherwise), and T46's pull request's merge sits
  on the first-parent line of that merge's second parent, the one level the block
  opens (`git rev-list --first-parent "$s^1..$s^2"`), and changes either file against
  its own first parent. The first row of step 1's controls, `merge 21389fd` bringing
  T35's pull request #49, is such a case.
