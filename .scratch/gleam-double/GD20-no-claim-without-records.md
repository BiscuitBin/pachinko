---
id: GD20
title: "Gleam double: no claim without records, following T46"
status: todo
depends_on: [GD16]
parallel_with: []
branch: build-gleam-double
estimated_size: M
---

# GD20: Gleam double: no claim without records, following T46

## Context

`tickets/T46-no-claim-without-records.md` lands the maintainer's ruling of 2026-11-24 on
finding 11: a pull with a limit below 1 by a consumer with no lease claims no pocket and
hands nothing; inside a held lease nothing changes; `PullClaimsFrontPocket` gains
`requires: limit >= 1` (T46:31-37). What that refused pull answers is not part of the
ruling: T43 decides it, as its open point 7, and T46 lands T43's answer
(T46:38-42). With the new `requires`, a pull with no lease, a pocket queued and
`limit <= 0` matches none of the three Pull rules (`PullWithinLease`,
`PullClaimsFrontPocket` and `PullFindsNoPocket`, `docs/specs/pachinko.allium:511`,
`:527`, `:569`), so the specification needs a fourth rule or a named refusal for it
(T46:65-70, which calls it "a third rule"), and the claim that one Pull rule always
holds becomes false if the answer is a refusal (T46:72-79).

T46 scopes "the double" as the Python double, "if the base holds `double/`"
(T46:318-320, 402-404). It names no file under `gleam-double/`. T46 is not edited: this
ticket is the Gleam double's side of the same ruling, and it follows the specification
as T46 lands it.

### The precondition

T46's specification change must be on `build-gleam-double` before step 2. T-tickets
branch from `main` (`tickets/CONVENTIONS.md` §11), and `main`
(`611a86e1bf72cd5db20a68d61ed6dab6efa42fcc`) holds neither `double/` nor
`gleam-double/`. So T46's change reaches this branch only by a merge the user
authorises. That merge brings no other behaviour-changing base ticket (T39, T45, T47,
T48 or T49); step 1 checks it. The one-per-merge rule is the user's ruling of
2026-11-30 for T39, T45, T46 and T47; T48 and T49 were added to its list on 2026-12-01.

The upstreams are open. T46 has `depends_on: [T43]` and waits on T43's decision on what
the refused pull answers (T46:38-42, 331-347). `tickets/T43-caller-contract.md` is
`status: todo` at `bd48a536095c8b0feee61317d51b627a3bee37d7`; its open point 7 is that
question (T43:154-165). T46's step 1 may also wait on a T43 follow-up that lands how the
specification states a named refusal (T46:335-340).

### What the double does today

Every place is the double at `bd48a536095c8b0feee61317d51b627a3bee37d7`, with a content
anchor for step 2, since GD13 to GD18 land first, and GD19, GD21, GD22, GD23 or GD24 may, and move lines.

| Place | At the base | Anchor |
| --- | --- | --- |
| The Pull table's comment: "exactly one of their guards holds, so the refusal here is never met through the owner" | `internal/pull.gleam:34-37` | a1 |
| The table's refusal, `PullRefused` | `internal/pull.gleam:38-44` | a2 |
| `PullClaimsFrontPocket`'s comment: "It does so whatever the batch holds, an empty batch included" | `internal/pull.gleam:149-153` | a3 |
| Its guard: no active lease, `free(state) != []`, the front pocket queued; no limit term | `internal/pull.gleam:154-164` | a4 |
| `PullFindsNoPocket`'s guard, which reads no limit | `internal/pull.gleam:200-210` | a5 |
| `PullRefused`'s comment: "one of the three always does, so no pull through the owner meets this" | `refusals.gleam:28-30` | a6 |

The anchors, one `rg` pattern each:

```text
a1: never met
a2: PullRefused\(pull\.consumer\)
a3: whatever the batch holds, an empty batch
a4: free\(state\) != \[\]
a5: fn pull_finds_no_pocket
a6: one of\s+the three always
```

All under `gleam-double/src/pachinko_double/`. The tests, under `gleam-double/test/`:

| Place | At the base | Anchor |
| --- | --- | --- |
| S031, "a zero-limit pull claims a pocket and returns an empty batch": a claim at 0, the pocket leased, the record queued, one lease | `pull_test.gleam:71-74`, body `:284-294` | a7 |
| S032, "a negative limit behaves like zero": a claim at -1, then `i64::MIN` and 10 inside the lease | `pull_test.gleam:76`, body `:296-310` | a8 |
| "PullClaimsFrontPocket changes exactly what it ensures, reads the clock once and draws one lease id", untagged: `c1` claims `y` with a limit of 0, "a zero limit shows the claim alone" | `pull_test.gleam:107-110`, body `:450-`, the claim at `:476` | a9 |
| Pulls inside a held lease at 0, 0 and -1, which extend the lease and hand nothing | `pull_test.gleam:550-595` | a10 |
| The neighbouring case: no lease, no pocket queued, limits 5, 0 and -1 answer `NoPocketAvailable` | `pull_test.gleam:640-650` | a11 |
| The hand-built `PullRefused` test, `impl-choice` (G23) | `pull_test.gleam:1052-1078` | a12 |
| S022's last lines: the front pocket learned by a claim with limit 0 | `publish_test.gleam:557-561` | a13 |

The anchors, one `rg` pattern each:

```text
a7: fn zero_limit
a8: fn negative
a9: fn claims_exactly
a10: Pulled\(\[within\], lease\.id
a11: ConsumerId\("c1"\), -1\) == none
a12: fn lease_on_unleased_pocket
a13: batch\(double, ConsumerId\("c1"\), 0\)
```

The command for every pull at the base whose limit is a literal 0 or a negative number
at the end of a line, which prints eight lines, the three inside a lease among them:

```sh
rg -n ', (0|-[0-9_]+)\)$' gleam-double/test | rg 'batch|pull'
```

It is a sample, not an inventory: a limit held in a variable, or a call wrapped over
several lines, does not match. Step 2 reads the rest.

The notes, `gleam-double/SPEC-NOTES.md`: G25, "a pull whose limit is not positive still
claims a pocket" (`:832`); G23, "the Pull table's refusal is unreachable through the
owner" (`:782`); the findings table's row 11 (`:112`) and row 6 (`:107`), which lists
G23; and G29's sentence on S022's pull "with a limit of 0" (`:2799`). The guide,
`gleam-double/README.md`, states nothing about a limit below 1: `rg -n -i limit` finds
three lines, two invariant rows and "`c1` pulls with a limit of one" (`:636`).

### What the merge does to `just gleam-double`

`gleam-double/test/support/coverage.gleam` reads the specification and the catalog on
every run. A new `requires` and a named refusal move no count, and catalog titles are not
read, so after the merge `just gleam-double` may stay green while the double still claims
at a limit of 0. A green baseline proves nothing here. If T43's answer is a rule, the
rule count moves and the coverage check faults ("the specification holds N rules, and
the check expects 32"; `<Rule> is a row of no table`). Either way, the red this ticket
needs comes from re-porting S031, S032 and S022 from the landed Rust tests.

## Goal

A pull with a limit below 1 by a consumer with no active lease claims nothing in the
Gleam double: it creates no lease, draws no lease id, changes no pocket and holds no
record, so the complete snapshot is equal before and after, and it answers what the
landed specification states. A pull with a limit below 1 inside a held lease behaves as
before. No comment, note or test says a limit of 0 claims a pocket or that one Pull rule
always holds where that is no longer true.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules | `PullClaimsFrontPocket`, changed; a new Pull rule if T43's answer is one, fixed at step 1 |
| Scenarios | S031 and S032, re-ported; S022's last line; any row T46 adds, fixed at step 1 |

## Decisions fixed in this ticket

These hold whatever T43 decided:

- **The double follows the landed specification**, not this ticket's reading of T46.
- **The claim guard gains the limit.** `pull_claims_front_pocket`'s guard adds
  `pull.limit >= 1`, the specification's new `requires`. It sits apart from the
  restatement: the guard's comment says the queued check restates the selection and the
  limit check is a real guard. The guard is pure, so the limit is read before any time
  is asked for or any lease id drawn.
- **`PullWithinLease` does not change**, nor do the tests of a pull inside a held lease
  at 0, -1 and `i64::MIN` (`pull_test.gleam:550-595`, and S032's later pulls if the
  landed test keeps them). Step 4 adds one control test of its own for `i64::MIN`
  inside a held lease, since S032's red first pull stops the function before its
  later pulls.
- **The refused case is shown by the whole state.** Each test of a pull with a limit of
  0, of -1 and of `-9_223_372_036_854_775_808`, by a consumer with no lease and a pocket
  queued, compares the complete snapshot before and after through the owner, counts the
  lease-id draws, and asserts the answer step 1 fixed. An empty `records` alone shows
  nothing: the old behaviour also hands no record (T46's "A gate that cannot fire").
  After it, another consumer's pull with a positive limit claims that pocket and is
  handed its oldest records.
- **`claims_exactly` claims with a limit of 1.** It showed the claim alone through a
  limit of 0. With the new guard a claim hands records, so `c1` claims `y` with a limit
  of 1: the expected snapshot adds `y`'s record `a`, held under the new lease, and the
  fired list adds `HoldRecord`. It still reads the clock once and draws one lease id,
  and its name stays. It is untagged; the hand-back lists it with the clause that moved
  it. It is a control, not a red test: the unchanged double already claims and hands a
  record at a limit of 1 (`internal/pull.gleam:154-190`).
- **S031, S032 and S022's last line are ported from the landed Rust tests**
  (`crates/libpachinko/tests/queue/pull.rs` and `publish.rs`), as shared rule 1 ports a
  row, under the catalog titles that land.
- **The texts that said one Pull rule always holds say what is now true:** the Pull
  table's comment, `PullRefused`'s, `PullClaimsFrontPocket`'s "an empty batch included",
  G23 and G25.
- **The rulings record GD16 creates** says the 2026-11-24 ruling on finding 11 landed:
  by T46 at the merge commit step 1 records, and in the Gleam double by this ticket. GD16's draft writes a row for this ruling whose last cell says the Gleam
  ticket follows the T-ticket; this ticket brings the row up to date, or adds the row
  GD16's landed form asks for a landing. Its form is GD16's, read at step 1.

Step 1 fixes these from the landed text, each with its path and line:

- **The answer to the gap** (T43's point 7, landed by T46). The Gleam form follows it
  (inference):

  | Landed as | In the double |
  | --- | --- |
  | A named refusal | A new `refusals.Refusal` constructor of that name, returned by the Pull table's no-guard answer when the consumer has no lease, a pocket is queued and the limit is below 1; `PullRefused` stays for the hand-built state G23 records, if the specification still leaves it unreachable |
  | A fourth Pull rule with an answer of its own | A row in the Pull table, an answer in `answers.gleam` if the answer is new, a test that fires it, and `expected_rules` one higher |
  | `NoPocketAvailable` | `PullFindsNoPocket`'s guard, or a new row, as the landed rule reads |

- **The neighbouring case**, no lease, no pocket queued and a limit below 1: still
  `NoPocketAvailable`, or the same answer as the gap (`pull_test.gleam:640-650`).
- **Whether the gap's answer reads the clock.** A refusal reads none (shared rule 4,
  N28); a rule reads one only if it ensures a time.
- **New titles for S031 and S032, and any new row**, from the landed catalog.
- **The three counts.**

The test-count change is fixed once, by step 2's plan, from the tests that plan names;
Acceptance and Verification use that number.

## Non-goals

- No change to `docs/specs/`, `docs/reference/`, `crates/`, `double/` or `tickets/`.
- No choice of the gap's answer, its name or its place in the check order.
- No change to `oldest`, `PullBatchPositive`, the release rules' restatements or the
  expiry guards.
- No change to how a limit above `max_pull_batch` is capped.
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
  prints Python. T46's own step 7, the Python double's, is read in its hand-back and
  commit messages only, and any Python excerpt or `double/` path a hand-back quotes is
  skipped, never used.
- **Rule 3.** The coverage check stays strict, at the landed sources' counts.
- **Rule 4.** A refusal changes nothing and reads no clock; the new refusal, if it is
  one, is proved so by complete snapshots through the owner.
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
  mkdir -p ai_tmp/review/GD20-<n>
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD20-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD20-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `ai_tmp/review/GD20-<n>/findings-<lens>.md` with `Source: last-message`
  as its first line. A runner polls on the process id or on `GD20-<n>/last-<lens>.md`,
  never the bare file name. A run that ends on a usage limit is an incomplete lens, never
  a clean one: the builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 at step 3, after the plan and before any edit, and 2 at
  step 8, before the work commit.
- The lenses are conformance and breakage. The conformance brief names this ticket's
  path, its "Decisions fixed in this ticket", `docs/specs/pachinko.allium` as landed,
  and T46's and T43's hand-backs.
- Two references, both recorded at step 1. `merge` is the merge commit that brought T46
  in: the upstream specification and catalog diffs are `merge^1..merge`, and the rulings
  record cites it. `base` is this branch's head at step 1, before any edit: checkpoint
  2's diff, the controls that read `base`, the scope check's diff and the baseline count come from
  it, so a GD ticket that landed after the merge is not in this ticket's diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/internal/pull.gleam` | shared, own lines | The claim guard and its comment; the table's comment; the gap's answer as step 1 fixes |
| `gleam-double/src/pachinko_double/refusals.gleam`, `answers.gleam` | shared, own lines | `PullRefused`'s comment; a new refusal or answer, if step 1 fixes one |
| `gleam-double/test/pull_test.gleam`, `publish_test.gleam` | shared, own lines | S031, S032, `claims_exactly`, the neighbouring case if it moves, the hand-built test's comment if G23 moves; S022's last line |
| `gleam-double/test/interface_test.gleam` | shared, own lines | The refusals' or answers' vocabulary, if a name is added |
| `gleam-double/test/support/coverage.gleam` | shared, own lines | `expected_rules`, if a rule is added |
| `gleam-double/README.md` | shared, own lines | The no-guard table and the rule table, if a rule or refusal is added |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | G25, G23, rows 6 and 11, G29's sentence; the rulings record's row brought up to date |
| `.scratch/gleam-double/GD20-no-claim-without-records.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD20's Status cell |

## Steps

Each red step quotes the failing test's name and message, headed by the full commit id
and "with uncommitted changes". Evidence goes under `ai_tmp/gd/GD20/`.

1. **The precondition, the base and the baseline.** No edit in this step.
   - Probe the specification: `PullClaimsFrontPocket`'s block holds the new `requires`.
     The control reads the same block at the base, where it holds the restatement and no
     limit:

     ```sh
     block='/^rule PullClaimsFrontPocket \{/,/^\}/'
     old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:docs/specs/pachinko.allium | awk "$block")
     printf '%s\n' "$old" | rg -c '^\s*requires: pocket\.status = queued$'   # prints 1
     printf '%s\nrequires: limit >= 1\n' "$old" | rg -c '^\s*requires: limit >= 1$'   # prints 1: only the appended line
     awk "$block" docs/specs/pachinko.allium | rg -n '^\s*requires: limit >= 1$'; echo "exit $?"   # must print exit 0
     ```

     If the probe finds no such line, or `tickets/T46-no-claim-without-records.md` is not
     `status: done` here, **stop** and tell the user.
   - Check that GD16 is `status: done`. If not, stop.
   - Record the two references, and check the one-per-merge rule: a merge brings at
     most one behaviour-changing base ticket (T39, T45, T46, T47, T48, T49), and its GD
     ticket runs to green before the next such merge (ruled 2026-11-30 for the first
     four; T48 and T49 added on 2026-12-01). Run the block as one `sh` script
     from the repository root; from Git it reads commit subjects and changed names only,
     never a file's text. `merge` is the first commit on this branch's first-parent line that
     contains the earliest merge of a pull request from T46's branch
     (`Merge pull request #N from <owner>/ticket/t46-no-claim-without-records`) that changed the
     specification or the catalog. No ticket's `status:` line is read for it: a ticket's
     record commit can land after its work, in a later pull request. `base` is
     `git rev-parse HEAD` now, before any edit. Every first-parent step from `merge` to
     `base` that changed either file is attributed by the subject of the pull request's
     merge that brought it; a merge that is not a pull request's, such as a merge of
     `main` into this branch, is opened once and each first-parent step it brings is
     attributed in turn. A step of T46's prints `self`; of T39, T45, T47, T48 or T49, or
     of no pull request, `stop`; of any other ticket, `note`. A behaviour-changing base ticket
     that landed before `merge` is a `stop` unless its GD ticket is `status: done`. The
     block must print a `self` line and end `one base ticket: ok`. No `merge`, or any
     `stop` line, is a **stop**: tell the user, and edit nothing.

     ```sh
     self=46; others='39:GD22 45:GD19 47:GD21 48:GD23 49:GD24'   # T46; the other behaviour-changing base tickets, each with its GD ticket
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
     | `35` | `32:GD20 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | as above, then `stop T32 landed before the merge and GD20 is not done`; `stop`, exit 1 |
     | `32` | `34:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | one merge that brought two pull requests: `self 7a79743` and `stop c0f28e8 brings T34`; `stop`, exit 1 |
     | `32` | `35:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | the same merge with T34 not in the list: `note c0f28e8 brings T34`; `ok`, exit 0 |
     | `32` | `35:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 3acf093`, then a later merge brings T35: `stop c07ba216bac1d0fb99f71dfc150e22187d396112 brings T35`; `stop`, exit 1 |
     | `34` | `32:GD12` | `a4b8273a0d2af11ca7c8113f8c4bc9c25bbff66e` | `pr c0f28e8`, pull request #45, which moved no `status:` line (#47 moved it and changed neither file); `merge a4b8273`; `ok`, exit 0 |
     | `35` | `32:GD12` | `bd48a536095c8b0feee61317d51b627a3bee37d7` | `stop 836c631` and `stop 5e1e4f3`, each `brings no base ticket`: direct commits `e92abc1` brought; `stop`, exit 1 |

     With `base=$(git rev-parse HEAD)` before T46 lands, it prints
     `stop: no pull request of T46 changed the specification or the catalog` and exits 1.

     Record, too, every ticket file the merge changed
     (`git diff --name-only "$merge^1" "$merge" -- tickets/`) and which it moved to
     `done`.
   - Read T46's hand-back, with T43's decision and the maintainer's dated answers it
     quotes, and the Pull rules, `OldestFirst` and the comment above `PullWithinLease` as
     landed. Diff `docs/reference/testing.md` across the merge
     (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`) for S031, S032 and
     any new row. Read the landed Rust tests that own S031, S032 and S022, for their
     setup, steps and assertions only.
   - Fix each item of the second list of "Decisions fixed", with its path and line.
   - Run `just gleam-double` and `just check` on the untouched worktree. Quote each one's
     last line and the line `N tests run, M passed` (M is below N when the merge left
     failures), headed by `base`; `baseline` is N. `just check` stops at its first
     failing recipe: name that recipe, and attribute its failure apart from those
     `just gleam-double` prints. Record every failure, and attribute each to the
     T-ticket that caused it; this ticket owns only T46's. A failure can come from a
     T-ticket that has no GD ticket: a follow-up ticket that T40, T42, T43 or T44 writes,
     which changes the specification or the catalog, can ride in the merge. T40 to T44
     themselves change neither (none of their Files touched tables names `docs/specs/pachinko.allium` or `docs/reference/testing.md`: T40:266-279, T41:252-271, T42:341-351, T43:354-364, T44:218-230). If any failure is another T-ticket's, **stop** and ask the user: this ticket's Verification assumes it ends
     with `just gleam-double` green, and another ticket's failure is never fixed here.
2. **The plan.** Re-anchor every place of Context and rerun the zero-or-negative command,
   saving its output as `ai_tmp/gd/GD20/pulls.txt`; read, too, every pull call the
   sample misses, from `rg -n '\b(batch|pull)\(' gleam-double/test`, and add each whose
   limit can be below 1; classify each line as inside a lease or not. Record `planned`,
   every `.gleam` file the plan changes or adds, by its path from the repository root,
   space-separated. Write
   `ai_tmp/gd/GD20/plan.md`: each test changed or added and the clause that moves it,
   and whether it is red or a control (step 4), the control test for
   `-9_223_372_036_854_775_808` inside a held lease among them; the six combinations with the
   rule or refusal for each: a held lease with a limit of at least 1, and with a limit
   below 1, where whether a pocket is queued does not matter; and no lease, with a
   pocket queued or none, and a limit of at least 1 or below; the counts; and the
   test-count change, `delta`: the tests added less the tests removed, each named. This
   is the one place `delta` is fixed; Acceptance and Verification use it.
3. **Adversarial review, checkpoint 1** (conformance and breakage, on the plan).
   - Is every one of the six combinations answered by exactly one rule or the one
     refusal, as the landed specification states?
   - Does any pull below 1 with no lease still reach a row that creates a lease?
   - Does any test lose an assertion the ruling does not move?
4. **Red, and the controls.** Re-port S031 and S032, change `claims_exactly` and S022's
   last line, and add the after-claim test of "Decisions fixed". Run
   `just gleam-double`. The red is the assertions on a pull below 1 with no lease: S031,
   S032's first pull, and the after-claim test's no-claim half, each failing against
   the unchanged double on a claim where none is expected (a lease made, a lease id
   drawn, a different snapshot or answer). Quote each. The controls pass against the
   unchanged double and are quoted as passing: `claims_exactly` at a limit of 1, S022's
   last line if the landed test claims with a positive limit, and every pull inside a
   held lease. S032 is one test function, and its first pull fails here, so its later
   pulls do not run in this step: a failing `assert` ends the function. The pulls
   inside a held lease are therefore shown by tests with a lease of their own:
   `within_lease_exactly` (`pull_test.gleam:554`) at 0 and -1, and, for
   `-9_223_372_036_854_775_808`, which only S032 pulls today (`:304`), a new untagged
   control test that claims with a limit of 1 and then pulls at that limit inside the
   lease, answered by `PullWithinLease` with nothing handed. Step 2's plan names it and
   counts it in `delta`. S032's later pulls are first quoted passing at step 5. If the
   gap's answer is a name the double
   does not have yet, a test that names it stops the build: add the tests that build
   first, quote their run, then add that test and quote the compiler's error as its
   red.
5. **Green.** Add the guard and the gap's answer as step 1 fixed; change the comments;
   add the refusal or answer and its pin, and the rule count, if step 1 fixed one. Run
   `just gleam-double-format`, then `just gleam-double`.
6. **The guide and the notes.** In `gleam-double/README.md`, add the new name to the
   no-guard table or the rule table if one was added, and copy any fenced block that
   copies a changed line; redraw each figure GD17 drew that the GD20 bullet of "Figures
   that later tickets must redraw" names, if GD17 has landed. In
   `gleam-double/SPEC-NOTES.md`, mark G25 answered and landed in GD16's form; update
   G23, rows 6 and 11 with row 11's `Ruled` cell, and G29's sentence to what is now
   true; bring the rulings record's row up to date; and, if GD18 has landed, redraw its
   figures as the first acceptance criterion says. Run `just gleam-double` and
   `just check-docs`.
7. **Verification, before the commit.** Run Verification's first block on the
   uncommitted tree; it ends with `just check`, which compares against the tree it
   started from and so passes on uncommitted work.
8. **Adversarial review, checkpoint 2** (conformance and breakage, the diff from
   `base`). Can the gate pass while a pull at 0 with no lease still claims? Does any
   comment or note still say one Pull rule always holds where it no longer does? Could a
   probe print nothing while its claim is false?
9. **Commit and hand back.** Commit the work. Rerun both blocks of Verification at that
   commit, before any other edit, and quote them, headed by the full commit id. Set
   `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
   notes, and commit them.
   **Stop** before pushing or opening a pull request.

## Acceptance criteria

- Every figure GD17 and GD18 drew that this change touches is redrawn in the work
  commit. In the guide, what the GD20 bullet of "Figures that later tickets must
  redraw" under `GD17-guide-figures.md`'s Open points names. In the notes, GD18's: the rulings lineage's node `R20` (GD18's table of
  what each tracker redraws, under its Open points), where finding 11 now reads as landed; the
  finding-to-note matrix's label for finding 11, whose `Ruled` cell step 6 changes, and
  any edge whose agreement-table pair this ticket changes; and the pull row of "What
  each trigger answers", which gains the gap's answer. If GD17 or GD18 has not landed
  at the base, that half is void and the hand-back says so: a figure ticket that lands
  later draws the tree it finds.
- Step 1 quotes the probe, T46's status, T43's decision as T46 quotes it, the full ids
  of `merge` and `base`, the one-ticket check's output, ending `one base ticket: ok` and the baseline, and
  attributes every baseline failure.
- `pull_claims_front_pocket`'s guard reads `pull.limit >= 1`, apart from the restated
  queued check.
- A pull with a limit of 0, of -1 and of `-9_223_372_036_854_775_808`, by a consumer with
  no lease and a pocket queued, leaves the complete snapshot equal, draws no lease id,
  and answers what step 1 fixed; each is pinned by a test quoted red at step 4. The
  controls step 4 names are quoted passing there.
- After such a pull, another consumer claims that pocket with a positive limit.
- Inside a held lease, a pull with each of those limits still extends the lease and
  hands nothing.
- The hand-back lists the six combinations with the rule or refusal for each.
- No text under `gleam-double/` says a limit of 0 claims a pocket, or that one Pull rule
  always holds, where that is no longer true.
- `just gleam-double` passes, the coverage check strict at the landed counts, its test
  count the baseline's plus step 2's change. If step 1 stopped on another T-ticket's
  failures, the user's answer is quoted, dated, in the hand-back.
- The rulings record's row says the ruling landed, and G25 is marked answered.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as two `sh` scripts from the repository root; `set -eu` stops each at the first
command that fails. The first runs at step 7, on the uncommitted tree, and again at the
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

# The specification's claim rule holds the limit.
block='/^rule PullClaimsFrontPocket \{/,/^\}/'
spec=$(awk "$block" docs/specs/pachinko.allium)
probe=$(printf '%s\n' "$spec" | rg -c '^\s*requires: limit >= 1$')
test "$probe" -eq 1

# The double's claim guard reads the limit. The control takes the guard's
# form and refuses a comparison with another bound, 10 among them.
pattern='pull\.limit >= 1\b'
probe=$(printf '      && pull.limit >= 1\n      && pull.limit >= 0\n      && pull.limit >= 10\n' | rg -c "$pattern")
test "$probe" -eq 1
guard=$(awk '/^fn pull_claims_front_pocket\(/,/^}/' gleam-double/src/pachinko_double/internal/pull.gleam)
probe=$(printf '%s\n' "$guard" | rg -c "$pattern")
test "$probe" -eq 1

# No text still says a Pull rule always holds, or that a claim takes an empty
# batch. The comments wrap, so each pattern spans a line break and its `///`.
# Each control is the base's text, which holds the claim's sentence and the
# table's once each, and refusals' once. `PullWithinLease`'s "whatever the
# batch holds, an empty batch included" stays true and is not matched: the
# pattern starts at the claim's "It does so".
said='never met\s*\n?\s*///\s*through the owner|It does so whatever the batch holds'
old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:gleam-double/src/pachinko_double/internal/pull.gleam)
probe=$(printf '%s\n' "$old" | rg -U -c "$said")
test "$probe" -eq 2
if rg -U -n "$said" gleam-double/src/pachinko_double/internal/pull.gleam; then exit 1; else test "$?" -eq 1; fi
said='one of\s*\n?\s*///\s*the three always does'
old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:gleam-double/src/pachinko_double/refusals.gleam)
probe=$(printf '%s\n' "$old" | rg -U -c "$said")
test "$probe" -eq 1
if rg -U -n "$said" gleam-double/src/pachinko_double/refusals.gleam; then exit 1; else test "$?" -eq 1; fi

# Every line left that ends a call with a literal limit of 0 or below is
# listed for the builder's reading against step 2's classification (below
# the script). It is Context's sample, not an inventory.
mkdir -p ai_tmp/gd/GD20
low=$(rg -n ', (0|-[0-9_]+)\)$' gleam-double/test)
printf '%s\n' "$low" >| ai_tmp/gd/GD20/pulls-after.txt
cat ai_tmp/gd/GD20/pulls-after.txt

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

The builder reads `pulls-after.txt` against step 2's classification: every line left is
a pull inside a held lease, or a pull by a consumer with no lease whose test asserts the
gap's answer. The probe for claims below 1 cannot tell a limit from a pattern alone, and
misses a limit held in a variable or a call wrapped over lines, so that reading, with
step 2's reading of the calls the sample misses, is the check, and the hand-back quotes
it. The allowlist covers the work: the two `.scratch/` files of Files touched change in
the record commit, after the block's last run. The builder runs each control
first, and corrects a pattern, saying so under Departures, if one does not behave as
written.

## Hand-back notes

Written by the builder.

## Open points

- The gap's answer, the neighbouring case and the new titles are T43's and T46's; this
  ticket reads them at step 1.
- If T39 lands before T46, T39's "every scenario unchanged" was measured without this
  ticket; GD22 and this ticket each re-read the other's landed text.
- A failure at step 1 caused by a T-ticket with no GD ticket of its own (a follow-up of
  T40, T42, T43 or T44 riding in the merge, which changes the specification or the
  catalog, such as the T43 follow-up on a named refusal's form that T46 may wait on; T40
  to T44 themselves change neither) has no owner in this series; step 1 stops and asks
  the user.
- **The one-ticket check's limits, which GD19 to GD24 share.** It opens a merge that is
  no pull request's one level only, and credits a pull request's merge by its subject:
  a pull request of T46's that itself merged another base ticket's branch, or a change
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
