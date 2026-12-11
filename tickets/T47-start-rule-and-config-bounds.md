---
id: T47
title: "State the start of a deployment as a rule that requires the config bounds and creates the Queue, and settle the Queue's first position"
status: todo
depends_on: [T40, T43, T49]
parallel_with: []
branch: ticket/t47-start-rule-and-config-bounds
estimated_size: M
---

# T47: State the start of a deployment as a rule that requires the config bounds and creates the Queue, and settle the Queue's first position

## Context

`docs/specs/pachinko.allium` states five bounds on its `config` values as invariants,
each under a comment that begins "The model is defined for". It does not say what
happens to a deployment configured outside those bounds. It also declares the
deployment's one `Queue` in a `given` block, so the Queue simply exists, and its counter
`next_position` has no stated first value.

Both implementations had to choose. The Rust library refuses a zero limit when a queue
is built and makes a negative TTL impossible to write. The Python double refuses all
five when a `Config` is made. Both start the counter at 0, and six catalog rows assert
absolute positions that hold only for that start.

`double/SPEC-NOTES.md` records these as finding 14 (note N09) and the first-position
part of finding 13 (notes N04 and N16). The maintainer ruled on both on 2026-11-24. This
ticket lands the rulings: the specification first, then the Rust library, the service,
the double, its notes and the catalog.

Nothing in this ticket re-opens a ruling. A finding that a ruling is wrong goes to the
maintainer as a question, never into a fix.

### The ruling on finding 14 (N09), 2026-11-24

The question was: is "refused at configuration" the intended reading of "the model is
defined for", or should the specification state the refusal itself?

The ruling: **model the refusal as a rule.** Starting a deployment is a trigger. The
rule's `requires` are the five config bounds, and the rule creates the Queue. This adds
behaviour to the specification, so it lands by ticket, with its code and tests.

The ruling leaves three things to this ticket:

1. **The refusal's name.** Finding 5 of the same notes ruled that the specification
   names its refusals and fixes the order they are checked, and T43
   (`tickets/T43-caller-contract.md`) works that out, including the name of the start
   rule's refusal of a config outside its bounds. This ticket takes the name, and how
   Allium states a named refusal, from T43's merged decision. It invents neither.
2. **The first position the rule gives the Queue.** See the next ruling.
3. **Whether the Rust's compile-time refusal of a negative `Duration` satisfies a rule
   that refuses at run time.** Scenario S005 is a `compile_fail` doctest in the Rust.
   This is an open point, put to the maintainer at step 3.

### The ruling on finding 13's first position (N04, N16), 2026-11-24

The question was: is the Queue's first position meant to be unspecified, given that six
rows assert absolute positions that hold only because both implementations start at 0?

The ruling: **the first position (unspecified, or 0) is an open point of this ticket,
settled after the pocket-order decision of T40** (`tickets/T40-pocket-order-model.md`).
T40 asks whether the pocket order belongs on the `Pocket` or on the `Queue`, and its
outcome may change what a position is. The maintainer's note: once a write-ahead log and
recovery are added, the starting value may matter, depending on what that ticket
decides. No such ticket exists today.

Until this ticket settles the point, the six rows S011, S012, S014, S015, S016 and S022
stay `impl-choice` in the double. Step 3 puts the point to the maintainer; it is not
assumed.

### What other tickets decide for this one

- **T43** decides the refusal's name and how Allium states a named refusal. Step 1 reads
  T43's merged decision record and stops if it is absent or does not name this refusal.
- **T40** (`tickets/T40-pocket-order-model.md`) and **T49**
  (`tickets/T49-pocket-position-when-active.md`) *(dated note, 2026-12-06)*: on 2026-12-05
  and 2026-12-06 the maintainer ruled Model B1 (`Pocket.position: Integer when status =
  queued | leased`, recorded in `docs/decisions/0023-pocket-order.md`), kept
  `Queue.next_position` shared between pockets and records with zero record-position
  shifts, and directed that T47 wait on T49 as well as T40 (`depends_on: [T40, T43, T49]`,
  superseding the pre-ruling Open points bullet on whether T47 waits for a T40 follow-up
  and requiring T49 to have merged alongside T40 and T43 before step 0 creates the
  worktree). Because `Queue.next_position` stays shared and no record position shifts,
  T47's first-position question and the six `N04`/`N16` rows stay on the same
  shared-counter baseline once T49 lands. Step 1 reads `docs/decisions/0023-pocket-order.md`
  and confirms T49 has merged.
- **T39** (`tickets/T39-decide-q2-q6.md`) adds a sixth config value,
  `new_pocket_first: Boolean = false`. A Boolean has no bound, so the bounds stay five
  while the config values become six. T39 and this ticket are not ordered: whichever
  lands second re-reads the other's merged text and counts again.
- **T42** (`tickets/T42-clock-model.md`) explores the clock model. One model it weighs
  holds the latest time as Queue state. If that has merged, the start rule gives the new
  field its first value; if it merges later, its ticket extends the start rule. Step 1
  reads what has merged and says which.
- **T45** (`tickets/T45-drop-joining.md`) removes joining, and T39 asks whether an
  Operator is an entity or an `actor`. Both bear on who starts a deployment (open point
  4 below). Step 1 reads what has merged.

### What exists today

Re-read each at step 2; these were true when the ticket was written, on the branch
`build-python-double`.

The specification, `docs/specs/pachinko.allium`:

- `given { queue: Queue }` at lines 92 to 94, under the comment "The deployment's one
  queue".
- `entity Queue { next_position: Integer }` at lines 107 to 109. Its comment (lines 100
  to 106) says every rule that allots a position takes `next_position` and advances it.
  No rule creates a `Queue`, and nothing gives `next_position` a first value.
- The `config` block at lines 292 to 298, five values: `lease_ttl: Duration = 5.minutes`,
  `max_consecutive_expiries: Integer = 3`, `max_pull_batch: Integer = 100`,
  `superseded_ttl: Duration = 12.hours`, `dead_letter_ttl: Duration = 12.hours`.
- The five config invariants, each a top-level `invariant`:
  - `ExpiryLimitPositive`, lines 972 to 974, `config.max_consecutive_expiries >= 1`; its
    comment (969 to 971) begins "The model is defined for max_consecutive_expiries >= 1".
  - `PullBatchPositive`, lines 979 to 981, `config.max_pull_batch >= 1`; its comment
    (976 to 978) begins "The model is defined for max_pull_batch >= 1".
  - `LeaseTtlNonNegative` (994 to 996), `SupersededTtlNonNegative` (998 to 1000) and
    `DeadLetterTtlNonNegative` (1002 to 1004), each `config.<ttl> >= 0.seconds`. One
    comment (983 to 993) covers the three and begins "The model is defined for
    non-negative TTLs". It says a zero TTL is admitted, and ends "A positive floor is
    the maintainer's to set."
- The module has 35 invariants: 20 at the top level and 15 inside entities.
- `PocketPositionsBelowNext` (line 1068), `RecordPositionsBelowNext` (line 1073) and
  `ArrivalPositionsBelowNext` (line 1099) keep every position below
  `queue.next_position`. Nothing bounds a position from below.
- The header's Excludes list (line 20) says "Storage, snapshots, replication and
  recovery: implementation."
- Two surfaces, `Publishing` (line 1109) and `Consuming` (line 1150). Neither provides
  a trigger that starts a deployment.

The Allium language reference, `allium-skill-reference/allium/language-reference.md`:

- "Module given" (line 109): `given` "is for specs where rules operate on shared
  instances that exist once per module scope". The section does not say that a rule may
  create a `given` instance, and gives no way to state a `given` instance's field
  values.
- "Defaults" (line 1555): a `default` declaration creates a named entity instance, with
  field values, that "exist[s] unconditionally" and is available to all rules "without
  requiring creation by any rule".
- Validation rule 24 (line 1961): an unqualified instance reference in a rule must
  resolve to a `given` binding, a `let` binding, a trigger parameter or a default entity
  instance. Every rule that writes `queue.next_position` relies on the `given` binding
  today.
- "Preconditions (requires)" (line 818): when a `requires` fails on an external stimulus
  trigger, "The action is rejected; caller receives an error".
- "Config" (line 1463): a rule may reference `config.<name>` in a `requires`.
- Entity creation in an `ensures` uses `.created(...)` (line 900).
- Validation rule 30 (line 1973): a trigger a surface `provides` must be defined as an
  external stimulus trigger in a rule. *(Verified at step 2, 2026-12-10: for the tested
  local `Start` trigger with no providing surface and no emitting rule, `form-1c`,
  `just check-specs` fails on `info: allium.rule.unreachableTrigger` and
  `just analyse-specs` fails on the unwaivable finding `unreachable_trigger`.)*
- "Checking semantics" (line 1386): "Invariants are logical assertions over entity
  state, not runtime checks."

The Rust library:

- `crates/libpachinko/src/config.rs`: `Config` (lines 65 to 78) holds the three TTLs as
  `std::time::Duration` and the two limits as `u32`. `Config::check` (lines 95 to 103)
  returns `ConfigError::MaxConsecutiveExpiriesZero` and then
  `ConfigError::MaxPullBatchZero`, in that order, so it reports the first broken bound
  only. The type doc (lines 14 to 16) says the three TTL invariants "hold by type".
  Three `compile_fail,E0600` doctests (lines 45 to 62) show that negating a TTL does not
  compile; the first carries `// scenario: S005`.
- A `u32` cannot be negative either, so a negative limit is also excluded by type.
- `crates/libpachinko/src/error.rs`: `ConfigError` (lines 177 to 184) has those two
  variants, each message naming its invariant.
- `crates/libpachinko/src/queue.rs`: `Queue::new` (line 142) calls `config.check()?`
  before it builds anything, so a refused config makes no queue.
- `crates/libpachinko/src/queue/pockets.rs` line 46: the counter starts at
  `Position::default()`, and `Position` is a `u64` newtype that derives `Default`
  (`crates/libpachinko/src/records.rs`, lines 33 to 35). The first position is 0.
- `crates/libpachinko/tests/queue/identity.rs`: `a_zero_expiry_limit_is_refused` (S003,
  line 45) and `a_zero_pull_batch_is_refused` (S004, line 59).
- `crates/libpachinko/tests/queue/invariants.rs`: `check_config` (line 78) asserts the
  five config invariants on every step of the invariant walk.
- `crates/libpachinko/tests/queue/publish.rs`: the S011 test (line 24) asserts
  `next_position` 0 on a new queue, then pocket 0, record 1 and `next_position` 2.

The service:

- `crates/pachinko/src/config.rs`: `ServeConfig::parse` (line 96) sets the five values
  from `--lease-ttl-ms`, `--max-consecutive-expiries`, `--max-pull-batch`,
  `--superseded-ttl-ms` and `--dead-letter-ttl-ms` (lines 269 to 273), then calls
  `config.queue.check()?` (line 119). `millis` (lines 297 to 302) parses an unsigned
  integer, so `--lease-ttl-ms -1` is a `ServeError::Usage`, "takes milliseconds, not",
  and never reaches the library's check. `count` (lines 329 to 333) does the same for a
  negative limit.
- `crates/pachinko/src/error.rs` line 34: `ServeError::Config`, printed as
  `invalid configuration: <reason>`.
- `docs/reference/configuration.md`, "Service flags": a zero limit exits 1 with
  `pachinko: invalid configuration: <reason>`; a value that is not an unsigned integer
  exits 1 with `pachinko: usage: <reason>`.

The catalog, `docs/reference/testing.md`:

- S003 (line 197), "`max_consecutive_expiries = 0` is refused", and S004 (line 198),
  "`max_pull_batch = 0` is refused", both in `identity.rs`.
- S005 (line 199), "Negative TTLs are refused", owned by "the `compile_fail` doctest on
  `Config`".
- S011, S012, S014, S015, S016 and S022 (lines 205 to 216), all in
  `crates/libpachinko/tests/queue/publish.rs`.
- 93 scenarios, S001 to S093. `impl-choice` is not a catalog tag; the label lives in the
  double's tests and modules and in `double/SPEC-NOTES.md`.

The Python double. `double/` and `double/SPEC-NOTES.md` are on the branch
`build-python-double` and were not on `main` when this ticket was written.

- `double/pachinko_double/config.py`: `Config` (lines 16 to 34) is a frozen dataclass.
  Its `__post_init__` checks all five bounds and raises `ConfigRefused` naming every
  invariant the values break, in the specification's order. A TTL is an `int` of
  milliseconds, so a negative one is refused at run time.
- `double/pachinko_double/refusals.py` line 14: `ConfigRefused`, with its `invariants`
  tuple.
- `double/pachinko_double/queue.py` line 70: `next_position: int = 0`.
- `double/tests/test_config.py`: S003 (line 31), S004 (line 37), and S005 (line 45)
  under an `impl-choice (spec note N09)` comment. A fourth test shows a config that
  breaks three invariants names all three.
- `double/tests/test_publish.py`: the six rows, each under an `impl-choice` comment
  naming N04 or N16: S011 (line 63), S014 (line 94), S016 (line 114), S012 (line 166),
  S015 (line 181), S022 (line 242).
- `double/README.md` says the five config invariants are enforced when a `Config` is
  made, and that the positions it prints start at 0 (N04).
- `double/SPEC-NOTES.md`: findings 13 and 14 and notes N04, N09 and N16 name this
  ticket. Notes N31 and N38 list further absolute values that rest on N04: S048's and
  S088's arrival positions and S078 to S081's kept positions.

### The implementations differ today

| Point | Rust library and service | Python double |
| --- | --- | --- |
| A zero limit | Refused at `Queue::new`, as `ConfigError` | Refused at `Config(...)`, as `ConfigRefused` |
| A negative limit | Cannot be written (`u32`); the flag parser answers a usage error | Refused at `Config(...)` |
| A negative TTL | Cannot be written (`Duration`); the flag parser answers a usage error | Refused at `Config(...)` |
| Several broken bounds | The first only, expiry limit before pull batch | Every broken invariant, in the specification's order |
| When | Building the queue | Building the config, before any queue |
| First position | 0 | 0 |

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). The start rule lands,
  and passes `just check-specs` and `just analyse-specs`, before any test or code.
- **A rule that creates what `given` declares.** The language reference does not say the
  two combine. A shape the checker accepts may still mean something other than the
  ruling. Step 3 puts the choice to the maintainer; step 4's review checks the meaning,
  not only the checker's exit status.
- **Every existing rule reads `queue`.** If the `given` block changes, all the rules
  that allot a position are touched. A changed rule body is a finding unless step 3
  authorised it.
- **A refusal that cannot be observed.** A refused start leaves no queue, so a test
  cannot compare a snapshot before and after. The double's three config tests are
  already the stated exception to that practice (N09); the Rust's tests assert the
  error and that the boundary value builds.
- **A first position of 0 pinned by accident.** If the maintainer rules "unspecified",
  a test that still asserts an absolute position is wrong, in the Rust as in the
  double.
- **Counts move.** The catalog and the handbook state the number of scenarios,
  invariants and config values. Each is re-counted from the module, not edited
  by hand from this ticket's figures.
- **A public surface may change.** If `ConfigError` gains or renames a variant, or
  `Config::check` changes what it reports, `just semver` reports it, and each changed
  public item keeps invariant 3 and has a doctest.
- **The small denominator.** Each new branch has its test, or coverage falls below 90%.
- **lychee and typos over `tickets/`.** The hand-back notes write paths and test names
  as code spans, never as links.

## Goal

The specification states the start of a deployment as a rule: a trigger whose `requires`
are the config bounds and whose `ensures` creates the Queue with the first position the
maintainer ruled. A config outside a bound is refused under the name T43 decided, and no
Queue is made. The Rust library, the service, the double and the catalog agree with the
rule. The six rows S011, S012, S014, S015, S016 and S022, and S005, are either the
specification's or reworded, as the maintainer's answers at step 3 decide, and no note
in `double/SPEC-NOTES.md` still calls N04, N09 or N16 open.

## Non-goals

- No write-ahead log, no recovery and no restart of a deployment. The maintainer's note
  on them is recorded where step 3 decides; nothing is built for it.
- No new bound. "A positive floor is the maintainer's to set" stays as it is; the bounds
  are the five the invariants state.
- No change to a default value.
- No bound on a rank (T44) and no change to the pocket-order model (T40).
- No naming of any refusal other than the start rule's, and no change to the order other
  refusals are checked in (T43).
- No change to the service's own flags (`--listen`, the request-shape limits, the
  timeouts), which are not specification values.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | The start rule; the `given` block and `entity Queue` as step 3 decides; the comments on the five config invariants; the header's Includes line if the rule adds a term |
| `crates/libpachinko/src/config.rs`, `error.rs`, `queue.rs`, `queue/pockets.rs`, `records.rs`, `lib.rs` | shared, own lines | The refusal under its decided name and check order; the first position; the doc comments that say the TTL invariants "hold by type", reworded to what step 3 decides |
| `crates/libpachinko/tests/queue/identity.rs`, `publish.rs`, `invariants.rs`, `fixture.rs`, `walk/model.rs` | shared, own lines | S003 and S004 against the rule; the six rows as step 3 decides; the new obligations' tags |
| `crates/pachinko/src/config.rs`, `error.rs` | shared, own lines | The flags against the rule, as step 3 decides for a negative value |
| `crates/pachinko/tests/*.rs` | shared, own lines | A wire or binary test for the refusal, if step 3 asks for one |
| `docs/reference/testing.md`, `docs/reference/configuration.md`, `docs/reference/api.md` | shared, own lines | The rows for S003, S004, S005 and the six position rows; any new row; the counts; the flag text |
| `docs/explanation/specifications.md`, `docs/how-to/work-with-the-specs.md`, `docs/project/terminology.md` | shared, own lines | Only where a count or a term is made false |
| `CHANGELOG.md`, `crates/libpachinko/README.md` | shared, own lines | The Unreleased entries; any signature shown |
| `double/pachinko_double/config.py`, `refusals.py`, `queue.py`, `exceptions.py`, `double/tests/test_config.py`, `test_publish.py`, `double/README.md` | shared, own lines, if the base holds it | The refusal's name and report; the first position; the `impl-choice` comments on S005 and the six rows |
| `double/SPEC-NOTES.md`, `double/diagrams/*` | shared, own lines, if the base holds it | Findings 13 (first position) and 14 marked applied; N04, N09 and N16; N31 and N38 where they cite N04; a figure or alt text only if made false |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, if the tree this ticket lands on holds `quint/pachinko.qnt`, at the base or after the closing merge or rebase, and each path only where that tree holds it | `init` as the start rule with the first position step 3 ruled, and the five config-bound invariants as step 3 ruled them; each mutant patch the edit breaks, re-cut, and the config-bound mutants as the maintainer rules at this step's stop; the trace fixtures, regenerated if they exist, with their generator and the first position each of the two replays expects of a fixture's first state |
| The decision record under `docs/decisions/` that introduced the Quint model; `scripts/verify-quint.sh`, with the helper and the list it reads, `quint/verify.txt` among them | shared, own lines, on the same condition, and only as the maintainer answers at step 7's stop on the config-bound mutants | The record: how the start rule's `requires` is transcribed, and why, if the bounds stay properties over the constants. The recipe and its list: the control that shows a patched model has no start state, if `init` requires the bounds and the maintainer's answer gives this ticket that change; otherwise it is handed back |
| `tickets/README.md` | shared, own lines | T47's Status cell |
| `tickets/T47-start-rule-and-config-bounds.md` | ticket | `status:` and hand-back notes |

## Steps

0. **The worktree and the baseline.** Create the branch and its worktree from `main`
   after T40 and T43 have merged (`CONVENTIONS.md` §11). Run `just initialize`
   (network, authorised by this step). Run `just check` before any edit and quote its last
   line as the baseline.
1. **Read what the dependencies decided.** Read, and quote with their paths:
   - T43's merged decision record: the name of the start rule's refusal, how Allium
     states a named refusal, and the order refusals are checked in. **Stop** if the
     record is absent or does not name this refusal, and ask the maintainer.
   - T40's merged decision record and the follow-up tickets it created: what a position
     is, and where the pocket order lives. Say which follow-ups have merged.
   - Whether T39, T42's follow-ups and T45 have merged, and what each changed in the
     `config` block, in `entity Queue` and in the surfaces.

   If `main` does not hold `double/`, say so; step 3 asks whether the double moves here
   or in a follow-up.
2. **The plan.** Use the `plan-change` skill. Read the whole module and
   `just plan-spec pachinko`'s output, and re-read everything "What exists today"
   names, correcting each line number and count. Read the language reference sections
   that Context cites. Then draft the start rule, in the forms the language allows, and
   check each draft. `just check-specs`, `just analyse-specs` and `just plan-spec` read
   only the modules under `docs/specs/`, so a copy under `ai_tmp/` is never checked.
   For each draft in turn: apply it to `docs/specs/pachinko.allium` uncommitted, run
   the three recipes and keep their output, run `mkdir -p ai_tmp/t47`, save the draft with
   `git diff -- docs/specs/pachinko.allium >| ai_tmp/t47/<form>.patch`, then reverse it
   with `git apply -R ai_tmp/t47/<form>.patch` and show `git status --short` empty
   before the next. This step authorises that reversal of the step's own trial edit
   and nothing else. The forms to try, as a starting list and not a ruling:
   - The `given` block kept, and a rule whose `ensures` is `Queue.created(...)`.
   - The `given` block removed, and every rule that reads `queue` binding it another
     way that validation rule 24 accepts.
   - A `default` instance for the Queue. It states a first value, but it exists
     unconditionally, so it does not by itself express "the rule creates the Queue".

   For each form write down: whether the checker and the analyser accept it and with
   what warnings; whether a second start is possible and what refuses it; how the first
   position is written, both as 0 and as unspecified; which existing rules change; and
   the obligations `just plan-spec` adds.

   **Adversarial review** (`CONVENTIONS.md` §14): the drafts and the comparison, before
   they go to the maintainer. Does each draft mean what the ruling says? Is anything
   the language reference does not state presented as fact? Is an option missing?
3. **Authorisation required: the open points.** Put each to the maintainer, quoting
   this ticket's Context and step 2's comparison, and assume none:
   1. **The first position.** Unspecified, or 0, read on the position model T40
      decided. Say what each means for the six rows: with 0 they become the
      specification's and lose `impl-choice`; with "unspecified" ask whether they stay
      labelled or are rewritten to assert only order and steps, in the Rust as in the
      double. State the maintainer's note on a write-ahead log and recovery, and ask
      where it is recorded (a comment on the rule, the Excludes line, or nowhere).
   2. **S005 and compile time.** The rule refuses a negative TTL at run time. The Rust
      cannot represent one: `Duration` and `u32` exclude negatives by type, and the
      service's flag parser answers a usage error, not the config refusal. Ask whether
      that satisfies the rule. The options to lay out: the type-level exclusion
      satisfies it, and S005 stays a `compile_fail` doctest with its description saying
      so; or the rule's refusal must be observable under its decided name, and then say
      where (the service's flags only, or the library too) and what S005's owning test
      becomes. The same question covers a negative limit.
   3. **The shape of the rule and the fate of `given`**, if step 2 found that the
      language forces a choice: the forms that pass, and what each costs.
   4. **Who starts a deployment.** Whether the trigger is provided by a surface, and
      facing whom, or stands with no surface. Quote what the checker said about a
      trigger no surface provides.
   5. **The five invariants.** The ruling makes the bounds the rule's `requires`. Ask
      whether the five `invariant` blocks stay, restating what the rule guarantees since
      no rule changes a config value, or go. If they stay, their "The model is defined
      for" comments are reworded to name the rule. The count of 35 depends on the
      answer.
   6. **Several broken bounds.** One refusal naming every broken bound, as the double
      does, or the first in a fixed order, as the Rust does, if T43's decision does not
      already settle it.
   7. **The double's base**, if step 1 found `double/` absent from `main`.

   Then stop until the maintainer answers, and quote the answers in the hand-back,
   dated. An answer that names something outside these points is a new design: record
   it and stop again.
4. **The specification.** Use the `spec-change` skill. Land the rule as step 3 decided,
   with the refusal's name from step 1; reword the comments on the five config
   invariants; change `given` and `entity Queue` only as authorised. Run
   `just check-specs` and `just analyse-specs`, then `just plan-spec pachinko` for the
   new obligations.

   **Adversarial review** (`CONVENTIONS.md` §14): the specification diff against the
   two rulings and step 3's answers. Does every bound appear in a `requires`, with the
   boundary values 1 and 0 admitted? Can any rule run before the Queue exists? Did a
   rule body change that step 3 did not authorise? Does the module still say nothing
   more about recovery than was ruled?
5. **The tests, red first.** Derive each obligation test from the changed clauses and
   show each failing before the code changes; quote the failures. A test that cannot be
   red because the code already behaves so is named as such, with the reason. Give any
   new scenario the catalog's next free id, read from the catalog at this step.
6. **The code.** Use the `rust-change` skill. The library first, then the service, in
   one commit or in commits that each leave `just check` green. Run `just fmt-check`,
   `just clippy`, `just test`, `just coverage`, `just doc`, `just effects` and
   `just semver` as the change needs them.
7. **The double**, if the base holds it: the refusal's name and report, the first
   position, and the `impl-choice` comments on S005 and the six rows, each removed,
   kept or reworded as step 3 decided. Find every one with `rg -n 'impl-choice' double`
   and change only those that cite N04, N09 or N16. Run `just python-double`.

   **The Quint model**, if the tree this ticket lands on holds `quint/pachinko.qnt`, at
   the base or after the closing merge or rebase onto `main`: that model is derived
   from this specification, so the same change updates it wherever it models what this
   ticket changes. Read the condition again after that merge: if it brought in the
   model, `quint/traces/` or a replay the base did not hold, or changed
   `quint/pachinko.qnt` or a patch under `quint/mutants/`, the rest of this step is
   done then, against the merged tree, before any gate runs, each stop in it
   included. The rule is the same-change
   rule in `AGENTS.md` and the decision record under `docs/decisions/` that introduced
   the model; both exist wherever the model does.
   Here that is `init`, the Queue's first position, and the five
   config-bound invariants, each as step 3 ruled it. The first position is also in the
   first state of every trace fixture and in what each replay expects there: where a
   replay holds the old value as a literal, it takes the ruled one, or reads it from the
   implementation it drives.

   **Stop and ask** before touching a mutant patch that sets a config value out of its
   bound (the model's zero pull batch is one). Such a patch is meant to be caught
   because its property, a config-bound invariant, is false in the first state. Once
   `init` requires the bounds, the same patch is expected to leave the model with no
   start state, so that nothing is violated and the patch is no longer caught by the
   property it names. That is expected and not shown: nobody has run a patched model
   with such an `init` through the pinned checker. Show it first, on two scratch
   copies of the model whose `init` requires the bounds, one with the patch applied
   and a twin without it, with the command the model's verify recipe prints for that
   mutant. Run it on each copy twice: naming the patch's property, and naming
   `Canary`, the property the model keeps false on purpose. The twin's `Canary` run
   must report a violation, which shows the command finds a state where there is
   one. The patched copy's `Canary` run is the one that answers, three ways: no
   violation of a property that no state satisfies means there was no state to
   check; a counterexample to `Canary` means a start state is left and the
   expectation is wrong; a deadlock or an error is neither, and goes into the
   question as what it is. The run that names the patch's property cannot tell a
   missing start state from a property that was not checked. Quote all four
   outputs with their exit statuses, whatever they show. Then put the choice to
   the maintainer, with that output and with what step 3 ruled for the five
   invariants; if step 3 ruled that an invariant goes from the specification, say in
   the question that the first choice below keeps a property, and a patch that names
   it, which the specification no longer states as an invariant. Keeping the five as
   properties does not save the control by itself: where there is no state, no
   property is violated. The choices are two. The model states the bounds as
   properties over the constants and `init` does not require them, so the patched
   model still has a first state and each patch stands with its property; the
   decision record then says the start rule's `requires` is transcribed that way, and
   why. Or `init` requires the bounds, and each such patch is replaced by a control
   that shows the patched model has no start state, in a form the recipe checks,
   named in the hand-back. Re-cutting a patch as it stands would keep a control that
   cannot fire, and dropping it would lose one. Do none of these on your own. Each
   choice needs a file beside the model, and the question names it: the first, the
   decision record under `docs/decisions/` that introduced the model; the second,
   the model's verify recipe, `scripts/verify-quint.sh` with whatever helper and
   list it reads, which has no control of that kind. Ask in the same question
   whether this ticket changes the recipe or hands that change back, and edit
   neither file before the answer.

   Where the tree this ticket lands on holds no such patch, at the base and after
   the closing merge or rebase, because it holds no model or a model with no config
   value yet, the stop is not reached and no control is ruled here. Add no config
   value to the model for the sake of a bound, and write in the hand-back, in these
   words, "the control for a config-bound mutant was not ruled here", with what the
   tree held. The model ticket that cuts the first such patch then has no control to
   take from this ticket and puts the same two choices to the maintainer itself.

   In this order: edit the model; re-cut each other mutant patch under
   `quint/mutants/` that the edit breaks, keeping its mutation and the property it
   names, and list each in the hand-back; if `quint/traces/` exists, run
   `just quint-traces` to regenerate it, changing `scripts/quint-traces.py` where the
   start changes, and keep each replay that exists green, the Rust test under
   `crates/libpachinko/tests/queue/walk/` in `just test` and
   `double/tests/test_replay.py` in `just python-double`, where a field or a step the
   model gained is either mapped or added to that replay's own list of what it does not
   compare, with the ticket that will map it, and a step only with the maintainer's
   answer on which ticket that is; then run `just check-quint`, and
   `just verify-quint` if the recipe exists. The fixtures come before the two gates
   because both fail on a model whose hash the fixtures do not record. Where the
   model's header lists the behaviour under "Not yet modelled", change nothing there
   and say so in the hand-back.
8. **The notes and the handbook.** In `double/SPEC-NOTES.md`, mark finding 14 and the
   first-position part of finding 13 as applied, in the form the answered findings
   already use; update N04, N09 and N16, the rulings table, and N31 and N38 where they
   rest on N04. Use the `review-docs` skill for every page in Files touched. Run
   `just check-docs`.
9. **Close.** Set `status: done` here and in `tickets/README.md`, and write the
   hand-back notes.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Then run
   `just check`.

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- Step 1 quotes T43's and T40's merged decisions with their paths, and nothing was
  named or positioned before they were read.
- The maintainer's answers at step 3 are quoted in the hand-back with their date, and
  nothing before them chose an option.
- `docs/specs/pachinko.allium` has one rule for the start of a deployment. Each config
  bound in force is a `requires` of it, it creates the Queue, and it gives
  `next_position` what step 3 decided. `just check-specs` and `just analyse-specs`
  pass, and the analyser's warnings are quoted.
- A config outside a bound makes no queue in the Rust library, in the service and in
  the double, and is refused under the name T43 decided, as far as step 3's answer on
  compile time requires. The boundary values, 1 for each limit and 0 for each TTL, are
  admitted in all three.
- S003, S004 and S005 each have an owning test that agrees with the rule and with step
  3's answer, and S005's description in the catalog says whether the refusal is by type
  or at run time.
- The six rows S011, S012, S014, S015, S016 and S022 are as step 3 decided, the same
  way in the Rust tests and in the double's, and no `impl-choice` comment still cites
  N04, N09 or N16 for a point this ticket settled.
- `double/SPEC-NOTES.md` marks finding 14 and finding 13's first position as applied,
  and N04, N09 and N16 say what the specification now states.
- Every `// obligation:` id in `crates/` is in `just plan-spec pachinko`'s output or
  names a `@guarantee` of the module, which the planner gives no id
  (`docs/reference/testing.md`).
- The catalog's counts of scenarios, invariants and config values match the
  module, and the scenario ids run contiguously, each tagged once.
- Every new or changed public item keeps invariant 3 and has a doctest; `just coverage`
  reports at or above 90%; `just effects` passes; the `just semver` report is quoted.
- No write-ahead log, recovery or restart behaviour was added.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on `rg`'s status 1, never on an error, and
follows a positive control over the same files. `<StartRule>` is the rule's name as
landed; replace it before running. At step 0, before any edit, the `impl-choice` search
is run once over `double` if the base holds it and must match: that shows it can.

```bash
set -o pipefail
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
just plan-spec pachinko; echo "exit $?"
# the start rule exists, once (prints 1, exit 0)
rg -c '^rule <StartRule> ' docs/specs/pachinko.allium; echo "exit $?"
# positive control: the five bounds are still found in the module (exit 0)
rg -n 'max_consecutive_expiries >= 1|max_pull_batch >= 1|_ttl >= 0\.seconds' \
  docs/specs/pachinko.allium; echo "exit $?"
# positive control: the label is still found in the double (exit 0); skip both
# searches if the base does not hold double/
rg -c 'impl-choice' double/tests double/pachinko_double; echo "exit $?"
# no impl-choice comment cites a note this ticket settled: rg must exit 1.
# Drop a note from the pattern only if step 3 ruled that its rows stay labelled.
rg -n 'impl-choice \(spec note N(04|09|16)\)' double/tests double/pachinko_double
[ "$?" -eq 1 ]; echo "exit $?"
just python-double; echo "exit $?"
just test; echo "exit $?"
just coverage; echo "exit $?"
just effects; echo "exit $?"
just semver; echo "exit $?"
just check-docs; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $?"
```

## Open points

- The seven points of step 3 are the maintainer's to settle: the first position and
  where the write-ahead-log note is recorded; whether the Rust's compile-time refusal
  satisfies the rule (S005); the shape of the rule and the fate of `given`; who starts
  a deployment; whether the five invariants stay; one refusal or the first of several;
  and the double's base.
- The refusal's name and how Allium states it are T43's. This ticket stops at step 1
  without them.
- Whether this ticket waits for a T40 follow-up that changes `Queue` or positions is
  asked at step 1 if one is unmerged.
- *(Verified at step 2, 2026-12-10)* For the tested local `Start` trigger with no
  providing surface and no emitting rule (`form-1c`), `just check-specs` fails on
  `info: allium.rule.unreachableTrigger` and `just analyse-specs` fails on the
  unwaivable finding `unreachable_trigger`.
- No ticket for a write-ahead log or recovery exists. When one is written, it re-reads
  the first position this ticket settled.

## Hand-back notes

### Step 0: the baseline

Base branch: `quint-spec` at `6778e9b` (branch `ticket/t47-start-rule-and-config-bounds` created from `6778e9b`).

Manager baseline results at `6778e9b` (before any edit):

- `PATH="$HOME/.cargo/bin:$PATH" just initialize` exit `0` (plain run failed at `check-toolchain`: `cargo resolves to /Users/scutting/.pixi/bin/cargo, not rustup's proxy`).
- `just check` exit `0`; last line: `All checks passed and the worktree is unchanged.`
- Positive control `rg -c 'impl-choice' double/tests double/pachinko_double`: exit `0`; matches in `double/tests/test_publish.py` (`6`), `double/tests/test_lease_end.py` (`1`), `double/tests/test_config.py` (`1`), `double/tests/test_pull.py` (`1`).

Builder sandbox environment note: this sandbox has `cargo` and `rustup` (with Rust `1.99.1` active via `rust-toolchain.toml`) and Python `3.12.16`, and has no `just`, `pixi`, pinned `allium` (`.tools/bin/allium`), pinned `quint`, or Python `3.14+`. `just initialize` therefore could not run in the builder sandbox, and every `just` check is marked `MANAGER TO RUN`.

### Step 1: what T43, T40 and the other tickets decided

Verified on `ticket/t47-start-rule-and-config-bounds` at `6778e9b`:

- **T43 (`tickets/T43-caller-contract.md`, `status: done`; `docs/decisions/0025-caller-contract.md`, accepted 2026-12-07):**
  - **Refusal name (open point 8, lines 644–678; contract table, lines 980 and 1002; "The answer `tickets/T47-start-rule-and-config-bounds.md` waits on", lines 1690–1704):** `ConfigRefused` — `"8a. One name, every broken bound (Recommended)"`, confirmed in the second pass among the six names. A start with a config outside its bounds is refused under one name, `ConfigRefused`, listing every bound the config breaks in the order the module declares them. That settles the one-versus-all half of step 3's point 6; decision 0025 lines 660–663 leave the Rust public-API shape open (`"its two variants become one that carries the broken bounds, or stay as the names it lists"`), which stays a step 3 question. Because decision 0025 exists and names `ConfigRefused`, T47's step-1 stop for an absent or unnamed refusal does not trigger.
  - **How Allium states a named refusal (open point 6, lines 558–603; consequence 5, lines 961–962; lines 1026–1031, 1522–1528):** `"6b. A guarantee per surface (Recommended)"` — a `@guarantee` in prose on the surface that provides the trigger; no rule fires on a refusal, so a refusal changes nothing. Consequence 5: `"The guarantee naming ConfigRefused waits for the surface T47 gives the start trigger; the bounds it lists take the names T47's rule gives them."` Lines 1527–1528 note that `"T47 puts to the maintainer whether a surface provides the start trigger at all; where the refusal is stated if none does is not ruled here."`
  - **Order refusals are checked in (open point 5, lines 515–556; contract table, lines 978–987):**
    - Start rule: `ConfigRefused`, listing every broken bound in the module's declared order (`ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`, taking the names T47's rule gives them).
    - Publish: `RankOutOfRange`, then `EqualRank`.
    - Pull (inside a lease or with no lease): none.
    - Renew, release: `LeaseNotActive`, then `LeaseNotYours`.
    - Ack, nack: `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`.
    - Lease view: none.
  - **Consequence 3 (lines 712–713, 957–958, 1695–1700):** "`last_lease_id` starts at 0; whichever of T47 and the lease-id ticket lands second writes that line."
  - **Start-rule answer (line 980):** `"not ruled: whether a start answers anything is T47's"`.
- **T40 (`tickets/T40-pocket-order-model.md`, `status: done`; `docs/decisions/0023-pocket-order.md`, accepted 2026-12-05 and 2026-12-06) and follow-up T49 (`tickets/T49-pocket-position-when-active.md`, `status: done`):**
  - Adopted Model B1 (`docs/decisions/0023-pocket-order.md` lines 11–14, 199–216, 435–443): `Pocket.position: Integer when status = queued | leased` (cleared to `null` on idle and park), keeping `Queue.next_position` shared between pockets and records with zero record-position shifts.
  - Follow-ups created by T40: one ticket, `tickets/T49-pocket-position-when-active.md`, which has `status: done` and is merged on the base (`docs/specs/pachinko.allium` lines 155, 846, 899, 950, 1239–1255). No T40 follow-up is unmerged.
- **T50 (`tickets/T50-lease-id.md`, `status: done`, merged):**
  - `entity Queue` (`docs/specs/pachinko.allium` lines 133–136) gained `last_lease_id: Integer`; `entity Lease` gained `id: Integer`; `Consuming` exposes `lease.id` and adds `@guarantee LeaseIdsNeverReused`; top-level invariants gained `UniqueLeaseId` and `LeaseIdsBelowLast`. Because T50 landed before T47, T47 owes `last_lease_id: 0` in the start rule per decision 0025 consequence 3.
  - T43's other follow-ups (`T51`, `T52`) and `T46`, `T48` remain `status: todo`.
- **T42 (`tickets/T42-clock-model.md`, `status: done`) and its follow-up T55 (`tickets/T55-land-clock-model.md`, `status: done`; `docs/decisions/0026-clock-model.md`, accepted 2026-12-07 and 2026-12-08, landed 2026-12-09):**
  - `entity Queue` (`docs/specs/pachinko.allium` lines 125–137) gained `latest: Timestamp` (line 132).
  - Surfaces gained `surface Timekeeping` (lines 1480–1518), with no `facing` clause, providing `Tick()`, four guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `timeout:` listing `LeaseLapses`, `SupersededRecordDecays` and `DeadLetterDecays`.
  - Top-level invariants gained five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`, lines 1294–1317).
  - **Stop 1 triggered:** Neither decision 0026 (lines 291–304, 3474–3478) nor `tickets/T55-land-clock-model.md` (lines 551–555) rules a first value for `Queue.latest`; both leave it to T47 to put to the maintainer.
- **T45 (`tickets/T45-drop-joining.md`, `status: done`; `docs/decisions/0027-no-joining.md`, accepted 2026-11-24 and 2026-12-07/08, merged):**
  - Joining dropped: `PublisherJoins`, `ConsumerJoins`, `entity Publisher`, `UniquePublisherId` and `UniqueConsumerId` removed.
  - Surfaces: `Publishing` (`docs/specs/pachinko.allium` lines 1323–1359) has no `facing` clause and provides only `Publish(pocket_key, record_key, rank, payload)`. `Consuming` (lines 1361–1476) faces `party: Consumer`, where `Consumer` is `external entity Consumer { id: String }` under waiver `-- allium-ignore allium.externalEntity.missingSourceHint` (lines 143–146), and provides `Pull(party.id, limit)` and `Ack`/`Nack`/`Renew`/`Release` inside `for lease in leases:`.
  - Catalog note (`docs/decisions/0027-no-joining.md` lines 125–126, 176–178; `docs/reference/testing.md` lines 197–204): `S009` and `S010` were removed with joining and intentionally left as a gap (105 scenarios today), superseding this ticket's earlier acceptance-line assumption of contiguous scenario ids.
- **T39 (`tickets/T39-decide-q2-q6.md`, `status: deferred`, not merged):**
  - `config` (`docs/specs/pachinko.allium` lines 331–337) still has five values (`lease_ttl`, `max_consecutive_expiries`, `max_pull_batch`, `superseded_ttl`, `dead_letter_ttl`) and five bounds.
- **T54 (`tickets/T54-reject-unknown-fields.md`, `status: done`, merged) and T37 (`tickets/T37-review-command-and-ticket-shell.md`, `status: done`, merged):**
  - Any JSON request body added or changed carries `#[serde(deny_unknown_fields)]` with a test; ticket shell fences are linted by the `shell-fences` hook.
- **Base contents (`double/` and `quint/`):**
  - `double/` is present on the base (`quint-spec` at `6778e9b`), so step 3 point 7 ("The double's base") is moot and `double/` updates in this ticket.
  - `quint/pachinko.qnt` (with `const firstPosition: int` at line 64) and `quint/mutants/` (including `quint/mutants/qm05-zero-pull-batch.patch`) are present on the base, so step 7's Quint update and stop on config-bound mutant patches apply. `quint/traces/`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs` and `double/tests/test_replay.py` are absent on the base.
- **Current module counts on base `6778e9b`:** 31 rules, 40 invariants (25 top-level, 15 inside entities), 3 surfaces (`Publishing`, `Consuming`, `Timekeeping`), 5 config values.
- **Stop 1 ruling (maintainer, 2026-12-10):** `"A. Floor, no clock read (Recommended)"`. The start rule gives `Queue.latest` a floor at or before every clock reading, named by a zero-argument black box since Allium has no `Timestamp` literal; no clock is read at start; no clock rule, latest-time invariant, or `Snapshot` type changes. The Vocabulary entry `"Latest time"` gains a clause for the floor before any reading.
- **Manager `just plan-spec pachinko` at `b75ddb0`:** exit `0`, `diagnostics: []`, `239` obligations (`rule_failure` 98, `invariant` 40, `rule_success` 31, `when_set` 13, `transition_edge` 10, `rule_entity_creation` 9, `entity_fields` 7, `when_presence` 7, `config_default` 5, `projection` 4, `transition_rejected` 3, `surface_actor` 3, `surface_provides` 3, `entity_relationship` 2, `entity_optional` 2, `transition_terminal` 1, `surface_exposure` 1).

### Step 2: the drafts and the comparison

#### Corrected "What exists today" line numbers and counts (at `b75ddb0` / `6778e9b`)

- `docs/specs/pachinko.allium`:
  - Header Excludes (`Storage, snapshots, replication and recovery: implementation.`): line 22 (was 20).
  - Vocabulary `Latest time`: lines 100–102 (added by T55; needs a clause for the floor before any reading per Stop 1).
  - `given { queue: Queue }`: lines 109–111 (was 92–94).
  - `entity Queue`: lines 130–137 (was 107–109), comment lines 117–129; now has three fields: `next_position: Integer`, `latest: Timestamp` (T55), `last_lease_id: Integer` (T50).
  - `config` block: lines 331–337 (was 292–298), still five values (T39 is `deferred`).
  - Five config invariants: `ExpiryLimitPositive` lines 1150–1152 (comment 1147–1149; was 972–974), `PullBatchPositive` lines 1157–1159 (comment 1154–1156; was 979–981), `LeaseTtlNonNegative` lines 1173–1175, `SupersededTtlNonNegative` lines 1177–1179, `DeadLetterTtlNonNegative` lines 1181–1183 (shared comment 1161–1172; was 983–1004).
  - Counts: 31 rules, 40 invariants (25 top-level, 15 inside entities; was 35 = 20 + 15), 3 surfaces (was 2): `Publishing` (lines 1323–1359, no `facing`), `Consuming` (lines 1361–1476, `facing party: Consumer`, where `Consumer` is an `external entity` with waiver at line 143), `Timekeeping` (lines 1480–1518, no `facing`). None provides a start trigger.
  - `PocketPositionsBelowNext` lines 1252–1255 (now guarded by `p.status in {queued, leased}` per T49), `RecordPositionsBelowNext` lines 1257–1260, `ArrivalPositionsBelowNext` lines 1283–1287.
  - References to `queue`: 20 rules read `queue` (including the three temporal triggers `LeaseLapses`, `SupersededRecordDecays` and `DeadLetterDecays`, whose `when:` clauses reference `queue.latest`), plus 9 top-level invariants (`LeaseIdsBelowLast`, the three `*PositionsBelowNext`, and the five `*NotAfterLatest`).
- `allium-skill-reference/allium/language-reference.md`: Module given lines 109–127; Preconditions (`requires`) lines 818–835; Entity creation (`.created()`) lines 900–932; Checking semantics lines 1384–1388; Config lines 1463–1552; Defaults lines 1555–1586; Validation rules 24 and 30 lines 1961 and 1973 (all unchanged).
- Rust library (`crates/libpachinko/`):
  - `src/config.rs`: `Config` lines 65–78, `Config::check` lines 95–103, type doc lines 14–16, three `compile_fail,E0600` doctests lines 45–62 (unchanged).
  - `src/error.rs`: `ConfigError` lines 214–221 (was 177–184).
  - `src/queue.rs`: `Queue::new` line 145 (was 142), initializing `latest: Timestamp::default()` (line 155) and `last_lease_id: LeaseId::from_u128(0)` (line 156).
  - `src/queue/pockets.rs`: `Position::default()` line 47 (was 46); `src/records.rs` `Position(u64)` line 35.
  - `tests/queue/identity.rs`: `a_zero_expiry_limit_is_refused` (S003) line 44/47, `a_zero_pull_batch_is_refused` (S004) line 58/61.
  - `tests/queue/invariants.rs`: `check_config` line 78.
  - `tests/queue/publish.rs`: S011 line 24, S012 line 55, S014 line 103, S015 line 144, S016 line 179, S022 line 348.
- Service (`crates/pachinko/`): `src/config.rs` `ServeConfig::parse` line 96, `config.queue.check()?` line 119, flags lines 269–273, `millis` line 297, `count` line 329; `src/error.rs` `ServeError::Config` line 34 (all unchanged).
- Catalog (`docs/reference/testing.md`): 105 scenarios (S001–S107 with intentional gap at S009–S010 per decision 0027; was 93). S003 line 210, S004 line 211, S005 line 212; S011–S012 lines 216–217, S014–S016 lines 219–221, S022 line 227. `docs/reference/configuration.md`: `## Service flags` line 19.
- Python double (`double/`):
  - `pachinko_double/config.py`: `Config` lines 17–34 (was 16–34).
  - `pachinko_double/refusals.py`: `ConfigRefused` line 14.
  - `pachinko_double/queue.py`: `next_position: int = 0` line 74 (was 70), `last_lease_id: int = 0` line 75, `latest: Timestamp | None = None` line 76.
  - `tests/test_config.py`: S003 line 31, S004 line 37, S005 line 45 (`impl-choice` line 43).
  - `tests/test_publish.py`: S011 line 51 (`impl-choice` 48), S014 line 82 (`impl-choice` 79), S016 line 102 (`impl-choice` 100), S012 line 154 (`impl-choice` 151), S015 line 169 (`impl-choice` 167), S022 line 230 (`impl-choice` 227).
  - `README.md`: config invariants line 409, positions starting at 0 (N04) line 490.
  - `SPEC-NOTES.md`: findings 13 and 14 (rulings table line 104, findings lines 321 and 338), N04 line 1374, N09 line 1399, N16 line 1481, N31 line 490, N38 line 562.

#### Trial drafts (`docs/specs/pachinko.allium` unchanged at this commit)

Each draft below is a clean unified diff against `docs/specs/pachinko.allium` at `6778e9b`, saved under `ai_tmp/t47/<form>.patch` and reversed so `docs/specs/pachinko.allium` stays untouched. Every form uses `earliest_timestamp()` for `Queue.latest` per the Stop 1 ruling, updates the Vocabulary `Latest time` entry, and sets `last_lease_id: 0` per decision 0025 consequence 3.

##### Draft `form-1a-given-kept-count`

Keeps `given { queue: Queue }` and all existing rules/invariants untouched (comments reworded). Adds `rule StartDeployment` (`when: Start()`, `requires: Queues.count = 0`, five config bounds in declared invariant order, `ensures: Queue.created(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)`) and `surface Deployment` (no `facing`, provides `Start()`, `@guarantee StartRefusals`).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -340,6 +342,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1176,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1320,6 +1353,20 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-1b-given-kept-not-exists`

Same as `form-1a-given-kept-count`, replacing `requires: Queues.count = 0` with `requires: not exists queue` to test how Allium 3.6.1 treats `not exists` on a `given` binding.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -340,6 +342,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: not exists queue
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1176,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1320,6 +1353,20 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-1c-given-kept-no-surface`

Same as `form-1a-given-kept-count`, omitting `surface Deployment` to test the ticket's unverified claim on whether Allium 3.6.1 warns on an external stimulus trigger no surface provides.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -340,6 +342,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (decision 0025).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1176,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 1; printed:
  - `docs/specs/pachinko.allium:361:11: info: allium.rule.unreachableTrigger: Rule 'StartDeployment' listens for trigger 'Start' but no local surface provides or rule emits it.`
- `just analyse-specs`: exit 1; printed:
  - `docs/specs/pachinko.allium:361:11: info: allium.rule.unreachableTrigger: Rule 'StartDeployment' listens for trigger 'Start' but no local surface provides or rule emits it.`
  - `unreachable_trigger: Trigger 'Start' is not provided by any surface [?]`
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 247 obligations against the base's 239 (+8, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`.
  - Removed: none.

##### Draft `form-1d-given-kept-unspecified-pos`

Same as `form-1a-given-kept-count`, setting `next_position: initial_position()` (zero-argument black box) to show the unspecified first-position form.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,10 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to initial_position() (unspecified by this module)
+-- and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -340,6 +343,39 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+--
+-- initial_position() is a black box: the starting integer an
+-- implementation chooses for Queue.next_position.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: initial_position(),
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1180,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1320,6 +1357,20 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-1e-given-kept-no-config-invariants`

Same as `form-1a-given-kept-count`, removing the five top-level config `invariant` blocks (`ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`) to test whether removing them produces any diagnostic or finding and confirm the `-5` obligation delta.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -340,6 +342,39 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+--
+-- A zero TTL is admitted; a positive floor is the maintainer's to
+-- set. No rule changes config after StartDeployment succeeds.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,44 +1179,6 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
-invariant ExpiryLimitPositive {
-    config.max_consecutive_expiries >= 1
-}
-
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
-invariant PullBatchPositive {
-    config.max_pull_batch >= 1
-}
-
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
-invariant LeaseTtlNonNegative {
-    config.lease_ttl >= 0.seconds
-}
-
-invariant SupersededTtlNonNegative {
-    config.superseded_ttl >= 0.seconds
-}
-
-invariant DeadLetterTtlNonNegative {
-    config.dead_letter_ttl >= 0.seconds
-}
-
 -- Over the leases that are kept. That an id is never given to a second
 -- lease, kept or forgotten, is the LeaseIdsNeverReused guarantee.
 invariant UniqueLeaseId {
@@ -1320,6 +1317,20 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 244 obligations against the base's 239 (+10, -5).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: `invariant.DeadLetterTtlNonNegative`, `invariant.ExpiryLimitPositive`, `invariant.LeaseTtlNonNegative`, `invariant.PullBatchPositive`, `invariant.SupersededTtlNonNegative`.

##### Draft `form-1f-given-kept-facing-operator`

Same as `form-1a-given-kept-count`, declaring `external entity Operator {}` (with no waiver, to observe the raw diagnostic) and adding `facing operator: Operator` to `surface Deployment`.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -136,6 +138,8 @@ entity Queue {
     last_lease_id: Integer
 }
 
+external entity Operator {}
+
 -- The party the Consuming surface faces, named by the consumer id it
 -- sends. A party is governed outside this module, which creates none;
 -- leases and dead letters carry the id.
@@ -340,6 +344,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1178,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1320,6 +1355,22 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    facing operator: Operator
+
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 1; printed:
  - `docs/specs/pachinko.allium:141:17: warning: allium.externalEntity.missingSourceHint: External entity 'Operator' has no obvious governing specification import in this module.`
  - `docs/specs/pachinko.allium:1360:12: warning: allium.surface.unusedBinding: Surface 'Deployment' binding 'operator' is not used in the surface body.`
- `just analyse-specs`: exit 1; printed:
  - `docs/specs/pachinko.allium:141:17: warning: allium.externalEntity.missingSourceHint: External entity 'Operator' has no obvious governing specification import in this module.`
  - `docs/specs/pachinko.allium:1360:12: warning: allium.surface.unusedBinding: Surface 'Deployment' binding 'operator' is not used in the surface body.`
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-2a-given-removed-lookup`

Removes `given { queue: Queue }`. Adds `key: String` to `entity Queue` (`"default"`); `StartDeployment` requires `not exists Queue{key: "default"}`; all 20 rules that read `queue` plus `PullFindsNoPocket` bind `let queue = Queue{key: "default"}` with `requires: exists queue`; the three temporal triggers reference `Queue{key: "default"}.latest`; the nine top-level invariants reading `queue` quantify `for q in Queues:`.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,10 +117,11 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
+    key: String
     next_position: Integer
     latest: Timestamp
     -- The id of the lease granted last, as a number. Every lease granted
@@ -340,6 +334,37 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: not exists Queue{key: "default"}
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        key: "default",
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -443,6 +468,8 @@ config {
 
 rule PublishIntoNewPocket {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
@@ -474,6 +501,8 @@ rule PublishIntoNewPocket {
 
 rule PublishNewKey {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -497,6 +526,8 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -529,6 +560,8 @@ rule Supersede {
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -546,6 +579,8 @@ rule DeferBehindHeldVersion {
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -572,6 +607,8 @@ rule DropStalePublish {
 
 rule ReviveIdlePocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -584,6 +621,8 @@ rule ReviveIdlePocket {
 
 rule ReviveParkedPocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -627,6 +666,8 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -645,6 +686,8 @@ rule PullWithinLease {
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -695,6 +738,8 @@ rule HoldRecord {
 
 rule PullFindsNoPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -727,6 +772,8 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -743,6 +790,8 @@ rule AckMarksRecord {
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -757,6 +806,8 @@ rule AckRepeats {
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -774,6 +825,8 @@ rule NackMarksRecord {
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -795,6 +848,8 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -804,6 +859,8 @@ rule Renew {
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -830,6 +887,8 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +930,9 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, Queue{key: "default"}.latest)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -1122,19 +1183,25 @@ rule DeadLetterNackedVersionQueueDeferred {
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
     when: Tick()
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, Queue{key: "default"}.latest)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, Queue{key: "default"}.latest)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,32 +1211,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1192,8 +1260,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1319,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1352,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,34 +1364,53 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 270 obligations against the base's 239 (+31, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.AckMarksRecord.6`, `rule-failure.AckRepeats.6`, `rule-failure.DeadLetterDecays.1`, `rule-failure.DeferBehindHeldVersion.6`, `rule-failure.DropStalePublish.4`, `rule-failure.LeaseLapses.2`, `rule-failure.NackMarksRecord.6`, `rule-failure.NackRepeats.6`, `rule-failure.PublishIntoNewPocket.2`, `rule-failure.PublishNewKey.3`, `rule-failure.PullClaimsFrontPocket.5`, `rule-failure.PullFindsNoPocket.3`, `rule-failure.PullWithinLease.3`, `rule-failure.ReleaseIdlesEmptyPocket.5`, `rule-failure.ReleaseRequeuesPocket.5`, `rule-failure.Renew.3`, `rule-failure.ReviveIdlePocket.3`, `rule-failure.ReviveParkedPocket.3`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-failure.Supersede.5`, `rule-failure.SupersededRecordDecays.1`, `rule-failure.TickMovesTimeOn.1`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-2b-given-removed-pocket-queue`

Same as `form-2a-given-removed-lookup`, except `entity Pocket` gains `queue: Queue` (set by `PublishIntoNewPocket`) so the three temporal triggers reference `lease.pocket.queue.latest`, `shed.pocket.queue.latest` and `letter.pocket.queue.latest` without an entity lookup inside `when:`.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,10 +117,11 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
+    key: String
     next_position: Integer
     latest: Timestamp
     -- The id of the lease granted last, as a number. Every lease granted
@@ -151,6 +145,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -340,6 +335,37 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: not exists Queue{key: "default"}
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        key: "default",
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -443,11 +469,14 @@ config {
 
 rule PublishIntoNewPocket {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
     ensures: Pocket.created(
         key: pocket_key,
+        queue: queue,
         status: queued,
         position: pocket_position,
         consecutive_expiries: 0
@@ -474,6 +503,8 @@ rule PublishIntoNewPocket {
 
 rule PublishNewKey {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -497,6 +528,8 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -529,6 +562,8 @@ rule Supersede {
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -546,6 +581,8 @@ rule DeferBehindHeldVersion {
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -572,6 +609,8 @@ rule DropStalePublish {
 
 rule ReviveIdlePocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -584,6 +623,8 @@ rule ReviveIdlePocket {
 
 rule ReviveParkedPocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -627,6 +668,8 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -645,6 +688,8 @@ rule PullWithinLease {
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -695,6 +740,8 @@ rule HoldRecord {
 
 rule PullFindsNoPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -727,6 +774,8 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -743,6 +792,8 @@ rule AckMarksRecord {
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -757,6 +808,8 @@ rule AckRepeats {
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -774,6 +827,8 @@ rule NackMarksRecord {
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -795,6 +850,8 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -804,6 +861,8 @@ rule Renew {
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -830,6 +889,8 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +932,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -1122,19 +1184,23 @@ rule DeadLetterNackedVersionQueueDeferred {
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
     when: Tick()
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,32 +1210,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1192,8 +1259,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1318,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1351,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,34 +1363,53 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 267 obligations against the base's 239 (+28, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.AckMarksRecord.6`, `rule-failure.AckRepeats.6`, `rule-failure.DeferBehindHeldVersion.6`, `rule-failure.DropStalePublish.4`, `rule-failure.NackMarksRecord.6`, `rule-failure.NackRepeats.6`, `rule-failure.PublishIntoNewPocket.2`, `rule-failure.PublishNewKey.3`, `rule-failure.PullClaimsFrontPocket.5`, `rule-failure.PullFindsNoPocket.3`, `rule-failure.PullWithinLease.3`, `rule-failure.ReleaseIdlesEmptyPocket.5`, `rule-failure.ReleaseRequeuesPocket.5`, `rule-failure.Renew.3`, `rule-failure.ReviveIdlePocket.3`, `rule-failure.ReviveParkedPocket.3`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-failure.Supersede.5`, `rule-failure.TickMovesTimeOn.1`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-3-default-queue`

Replaces `given { queue: Queue }` with `default Queue queue = { next_position: 0, latest: earliest_timestamp(), last_lease_id: 0 }` in a canonical `-- Defaults` section, alongside `rule StartDeployment` (`ensures: Queue.created(...)`) and `surface Deployment`.

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,9 +117,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). The default Queue sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -336,10 +329,50 @@ config {
     dead_letter_ttl: Duration = 12.hours
 }
 
+------------------------------------------------------------
+-- Defaults
+------------------------------------------------------------
+
+default Queue queue = {
+    next_position: 0,
+    latest: earliest_timestamp(),
+    last_lease_id: 0
+}
+
 ------------------------------------------------------------
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1177,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1320,6 +1354,20 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `563f88e` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-1g-given-kept-five-guards`

Same as `form-1a-given-kept-count`, omitting `requires: Queues.count = 0` so `StartDeployment` has only the five config-bound `requires:` (the deployment boundary supplies `Start()` once). Added after review `8c4db3b` (S1, S6).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,9 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Given
@@ -124,9 +126,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -340,6 +342,38 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+--
+-- StartDeployment has only the five config bounds as requires;
+-- the deployment boundary supplies Start() once.
+
+rule StartDeployment {
+    when: Start()
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -1144,32 +1178,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1320,6 +1355,20 @@ invariant DeadLetterNackNotAfterLatest {
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `d926751` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 248 obligations against the base's 239 (+9, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-2c-given-removed-unspecified-pos`

Same as `form-2b-given-removed-pocket-queue`, setting `next_position: initial_position()` (zero-argument black box) to test the unspecified first-position spelling on the `given`-removed shape. Added after review `8c4db3b` (S5).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,10 +117,12 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to initial_position() (unspecified by this module)
+-- and last_lease_id to 0.
 entity Queue {
+    key: String
     next_position: Integer
     latest: Timestamp
     -- The id of the lease granted last, as a number. Every lease granted
@@ -151,6 +146,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -340,6 +336,40 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+--
+-- initial_position() is a black box: the starting integer an
+-- implementation chooses for Queue.next_position.
+
+rule StartDeployment {
+    when: Start()
+    requires: not exists Queue{key: "default"}
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        key: "default",
+        next_position: initial_position(),
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -443,11 +473,14 @@ config {
 
 rule PublishIntoNewPocket {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
     ensures: Pocket.created(
         key: pocket_key,
+        queue: queue,
         status: queued,
         position: pocket_position,
         consecutive_expiries: 0
@@ -474,6 +507,8 @@ rule PublishIntoNewPocket {
 
 rule PublishNewKey {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -497,6 +532,8 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -529,6 +566,8 @@ rule Supersede {
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -546,6 +585,8 @@ rule DeferBehindHeldVersion {
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -572,6 +613,8 @@ rule DropStalePublish {
 
 rule ReviveIdlePocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -584,6 +627,8 @@ rule ReviveIdlePocket {
 
 rule ReviveParkedPocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -627,6 +672,8 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -645,6 +692,8 @@ rule PullWithinLease {
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -695,6 +744,8 @@ rule HoldRecord {
 
 rule PullFindsNoPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -727,6 +778,8 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -743,6 +796,8 @@ rule AckMarksRecord {
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -757,6 +812,8 @@ rule AckRepeats {
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -774,6 +831,8 @@ rule NackMarksRecord {
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -795,6 +854,8 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -804,6 +865,8 @@ rule Renew {
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -830,6 +893,8 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +936,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -1122,19 +1188,23 @@ rule DeadLetterNackedVersionQueueDeferred {
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
     when: Tick()
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,32 +1214,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1192,8 +1263,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1322,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1355,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,34 +1367,53 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `d926751` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 267 obligations against the base's 239 (+28, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.AckMarksRecord.6`, `rule-failure.AckRepeats.6`, `rule-failure.DeferBehindHeldVersion.6`, `rule-failure.DropStalePublish.4`, `rule-failure.NackMarksRecord.6`, `rule-failure.NackRepeats.6`, `rule-failure.PublishIntoNewPocket.2`, `rule-failure.PublishNewKey.3`, `rule-failure.PullClaimsFrontPocket.5`, `rule-failure.PullFindsNoPocket.3`, `rule-failure.PullWithinLease.3`, `rule-failure.ReleaseIdlesEmptyPocket.5`, `rule-failure.ReleaseRequeuesPocket.5`, `rule-failure.Renew.3`, `rule-failure.ReviveIdlePocket.3`, `rule-failure.ReviveParkedPocket.3`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-failure.Supersede.5`, `rule-failure.TickMovesTimeOn.1`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-2d-given-removed-prestart-surface`

Same as `form-2b-given-removed-pocket-queue`, omitting the sixth `requires:` on `StartDeployment` and gating `surface Deployment` with `provides: Start() when Queues.count = 0` (pre-start availability). Added after review `8c4db3b` (S1).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,10 +117,11 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
+    key: String
     next_position: Integer
     latest: Timestamp
     -- The id of the lease granted last, as a number. Every lease granted
@@ -151,6 +145,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -340,6 +335,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        key: "default",
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -443,11 +468,14 @@ config {
 
 rule PublishIntoNewPocket {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
     ensures: Pocket.created(
         key: pocket_key,
+        queue: queue,
         status: queued,
         position: pocket_position,
         consecutive_expiries: 0
@@ -474,6 +502,8 @@ rule PublishIntoNewPocket {
 
 rule PublishNewKey {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -497,6 +527,8 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -529,6 +561,8 @@ rule Supersede {
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -546,6 +580,8 @@ rule DeferBehindHeldVersion {
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -572,6 +608,8 @@ rule DropStalePublish {
 
 rule ReviveIdlePocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -584,6 +622,8 @@ rule ReviveIdlePocket {
 
 rule ReviveParkedPocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -627,6 +667,8 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -645,6 +687,8 @@ rule PullWithinLease {
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -695,6 +739,8 @@ rule HoldRecord {
 
 rule PullFindsNoPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -727,6 +773,8 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -743,6 +791,8 @@ rule AckMarksRecord {
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -757,6 +807,8 @@ rule AckRepeats {
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -774,6 +826,8 @@ rule NackMarksRecord {
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -795,6 +849,8 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -804,6 +860,8 @@ rule Renew {
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -830,6 +888,8 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +931,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -1122,19 +1183,23 @@ rule DeadLetterNackedVersionQueueDeferred {
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
     when: Tick()
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,32 +1209,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1192,8 +1258,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1317,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1350,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,34 +1362,53 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start() when Queues.count = 0
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `d926751` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 266 obligations against the base's 239 (+27, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.AckMarksRecord.6`, `rule-failure.AckRepeats.6`, `rule-failure.DeferBehindHeldVersion.6`, `rule-failure.DropStalePublish.4`, `rule-failure.NackMarksRecord.6`, `rule-failure.NackRepeats.6`, `rule-failure.PublishIntoNewPocket.2`, `rule-failure.PublishNewKey.3`, `rule-failure.PullClaimsFrontPocket.5`, `rule-failure.PullFindsNoPocket.3`, `rule-failure.PullWithinLease.3`, `rule-failure.ReleaseIdlesEmptyPocket.5`, `rule-failure.ReleaseRequeuesPocket.5`, `rule-failure.Renew.3`, `rule-failure.ReviveIdlePocket.3`, `rule-failure.ReviveParkedPocket.3`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.Supersede.5`, `rule-failure.TickMovesTimeOn.1`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-2e-given-removed-for-queues`

Removes `given { queue: Queue }` with no `Queue.key`; `StartDeployment` requires `Queues.count = 0`; 18 non-temporal rules (the 17 that read `queue` plus `PullFindsNoPocket`) wrap their body in rule-level `for queue in Queues:`; `Pocket.queue` binds the three temporal `when:` triggers; the nine top-level invariants wrap in `for q in Queues:`. Added after review `8c4db3b` (S5).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,9 +117,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -151,6 +144,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -340,6 +334,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -443,24 +467,26 @@ config {
 
 rule PublishIntoNewPocket {
     when: Publish(pocket_key, record_key, rank, payload)
-    requires: not exists Pocket{key: pocket_key}
-    let pocket_position = queue.next_position
-    let record_position = queue.next_position + 1
-    ensures: Pocket.created(
-        key: pocket_key,
-        status: queued,
-        position: pocket_position,
-        consecutive_expiries: 0
-    )
-    ensures: Record.created(
-        pocket: Pocket{key: pocket_key},
-        key: record_key,
-        rank: rank,
-        payload: payload,
-        position: record_position,
-        status: queued
-    )
-    ensures: queue.next_position = record_position + 1
+    for queue in Queues:
+        requires: not exists Pocket{key: pocket_key}
+        let pocket_position = queue.next_position
+        let record_position = queue.next_position + 1
+        ensures: Pocket.created(
+            key: pocket_key,
+            queue: queue,
+            status: queued,
+            position: pocket_position,
+            consecutive_expiries: 0
+        )
+        ensures: Record.created(
+            pocket: Pocket{key: pocket_key},
+            key: record_key,
+            rank: rank,
+            payload: payload,
+            position: record_position,
+            status: queued
+        )
+        ensures: queue.next_position = record_position + 1
 }
 
 -- A publish into an existing pocket that adds or raises a record emits
@@ -474,20 +500,21 @@ rule PublishIntoNewPocket {
 
 rule PublishNewKey {
     when: Publish(pocket_key, record_key, rank, payload)
-    let pocket = Pocket{key: pocket_key}
-    requires: exists pocket
-    requires: not exists Record{pocket: pocket, key: record_key}
-    let position = queue.next_position
-    ensures: Record.created(
-        pocket: pocket,
-        key: record_key,
-        rank: rank,
-        payload: payload,
-        position: position,
-        status: queued
-    )
-    ensures: queue.next_position = position + 1
-    ensures: PocketTouched(pocket_key: pocket_key)
+    for queue in Queues:
+        let pocket = Pocket{key: pocket_key}
+        requires: exists pocket
+        requires: not exists Record{pocket: pocket, key: record_key}
+        let position = queue.next_position
+        ensures: Record.created(
+            pocket: pocket,
+            key: record_key,
+            rank: rank,
+            payload: payload,
+            position: position,
+            status: queued
+        )
+        ensures: queue.next_position = position + 1
+        ensures: PocketTouched(pocket_key: pocket_key)
 }
 
 -- The loser is a version no consumer holds: the record is queued, or it
@@ -497,28 +524,29 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
-    let at = max(now, queue.latest)
-    let pocket = Pocket{key: pocket_key}
-    requires: exists pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: rank > record.rank
-    requires: record.status = queued or (record.status = held and record.deferred_position != null)
-    let old_rank = record.rank
-    let old_payload = record.payload
-    ensures: SupersededRecord.created(
-        pocket: pocket,
-        key: record_key,
-        rank: old_rank,
-        payload: old_payload,
-        reason: superseded,
-        shed_at: at,
-        expires_at: at + config.superseded_ttl
-    )
-    ensures: record.rank = rank
-    ensures: record.payload = payload
-    ensures: PocketTouched(pocket_key: pocket_key)
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        let pocket = Pocket{key: pocket_key}
+        requires: exists pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: rank > record.rank
+        requires: record.status = queued or (record.status = held and record.deferred_position != null)
+        let old_rank = record.rank
+        let old_payload = record.payload
+        ensures: SupersededRecord.created(
+            pocket: pocket,
+            key: record_key,
+            rank: old_rank,
+            payload: old_payload,
+            reason: superseded,
+            shed_at: at,
+            expires_at: at + config.superseded_ttl
+        )
+        ensures: record.rank = rank
+        ensures: record.payload = payload
+        ensures: PocketTouched(pocket_key: pocket_key)
+        ensures: queue.latest = at
 }
 
 -- The loser is the held version. It is not shed and nothing about it
@@ -529,39 +557,41 @@ rule Supersede {
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
     when: Publish(pocket_key, record_key, rank, payload)
-    let pocket = Pocket{key: pocket_key}
-    requires: exists pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: rank > record.rank
-    requires: record.status = held
-    requires: record.deferred_position = null
-    let position = queue.next_position
-    ensures: record.rank = rank
-    ensures: record.payload = payload
-    ensures: record.deferred_position = position
-    ensures: queue.next_position = position + 1
-    ensures: PocketTouched(pocket_key: pocket_key)
+    for queue in Queues:
+        let pocket = Pocket{key: pocket_key}
+        requires: exists pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: rank > record.rank
+        requires: record.status = held
+        requires: record.deferred_position = null
+        let position = queue.next_position
+        ensures: record.rank = rank
+        ensures: record.payload = payload
+        ensures: record.deferred_position = position
+        ensures: queue.next_position = position + 1
+        ensures: PocketTouched(pocket_key: pocket_key)
 }
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
-    let at = max(now, queue.latest)
-    let pocket = Pocket{key: pocket_key}
-    requires: exists pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: rank < record.rank
-    ensures: SupersededRecord.created(
-        pocket: pocket,
-        key: record_key,
-        rank: rank,
-        payload: payload,
-        reason: stale,
-        shed_at: at,
-        expires_at: at + config.superseded_ttl
-    )
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        let pocket = Pocket{key: pocket_key}
+        requires: exists pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: rank < record.rank
+        ensures: SupersededRecord.created(
+            pocket: pocket,
+            key: record_key,
+            rank: rank,
+            payload: payload,
+            reason: stale,
+            shed_at: at,
+            expires_at: at + config.superseded_ttl
+        )
+        ensures: queue.latest = at
 }
 
 -- Only a publish revives a parked pocket: ReviveParkedPocket answers
@@ -572,26 +602,28 @@ rule DropStalePublish {
 
 rule ReviveIdlePocket {
     when: PocketTouched(pocket_key)
-    let pocket = Pocket{key: pocket_key}
-    requires: exists pocket
-    requires: pocket.status = idle
-    let position = queue.next_position
-    ensures: pocket.status = queued
-    ensures: pocket.position = position
-    ensures: pocket.consecutive_expiries = 0
-    ensures: queue.next_position = position + 1
+    for queue in Queues:
+        let pocket = Pocket{key: pocket_key}
+        requires: exists pocket
+        requires: pocket.status = idle
+        let position = queue.next_position
+        ensures: pocket.status = queued
+        ensures: pocket.position = position
+        ensures: pocket.consecutive_expiries = 0
+        ensures: queue.next_position = position + 1
 }
 
 rule ReviveParkedPocket {
     when: PocketTouched(pocket_key)
-    let pocket = Pocket{key: pocket_key}
-    requires: exists pocket
-    requires: pocket.status = parked
-    let position = queue.next_position
-    ensures: pocket.status = queued
-    ensures: pocket.position = position
-    ensures: pocket.consecutive_expiries = 0
-    ensures: queue.next_position = position + 1
+    for queue in Queues:
+        let pocket = Pocket{key: pocket_key}
+        requires: exists pocket
+        requires: pocket.status = parked
+        let position = queue.next_position
+        ensures: pocket.status = queued
+        ensures: pocket.position = position
+        ensures: pocket.consecutive_expiries = 0
+        ensures: queue.next_position = position + 1
 }
 
 -- Pull -----------------------------------------------------
@@ -627,57 +659,59 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
-    let at = max(now, queue.latest)
-    let lease = Lease{consumer: consumer, status: active}
-    requires: exists lease
-    let pocket = lease.pocket
-    -- Restates UnleasedHasNoActiveLease: an active lease's pocket is
-    -- leased, so this cannot fail in a state the invariants hold in.
-    requires: pocket.status = leased
-    let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
-    ensures: lease.expires_at = at + config.lease_ttl
-    ensures:
-        for record in batch:
-            Handed(pocket: pocket, record_key: record.key)
-    ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        let lease = Lease{consumer: consumer, status: active}
+        requires: exists lease
+        let pocket = lease.pocket
+        -- Restates UnleasedHasNoActiveLease: an active lease's pocket is
+        -- leased, so this cannot fail in a state the invariants hold in.
+        requires: pocket.status = leased
+        let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
+        ensures: lease.expires_at = at + config.lease_ttl
+        ensures:
+            for record in batch:
+                Handed(pocket: pocket, record_key: record.key)
+        ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, records: batch)
+        ensures: queue.latest = at
 }
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
-    let at = max(now, queue.latest)
-    requires: not exists Lease{consumer: consumer, status: active}
-    let free = Pockets where status = queued
-    requires: free.count > 0
-    let pocket = min_by(free, p => p.position)
-    -- Restates the selection: pocket is one of the queued pockets, so
-    -- this cannot fail.
-    requires: pocket.status = queued
-    let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
-    let lease_id = new_lease_id(at, queue.last_lease_id)
-    -- Restates new_lease_id: the id it gives is above the last id
-    -- granted, so this cannot fail.
-    requires: lease_id > queue.last_lease_id
-    ensures: Lease.created(
-        id: lease_id,
-        pocket: pocket,
-        consumer: consumer,
-        status: active,
-        granted_at: at,
-        expires_at: at + config.lease_ttl
-    )
-    ensures: pocket.status = leased
-    ensures: queue.last_lease_id = lease_id
-    ensures:
-        for record in batch:
-            Handed(pocket: pocket, record_key: record.key)
-    ensures: Batch(
-        consumer: consumer,
-        lease: Lease{id: lease_id},
-        pocket: pocket,
-        records: batch
-    )
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: not exists Lease{consumer: consumer, status: active}
+        let free = Pockets where status = queued
+        requires: free.count > 0
+        let pocket = min_by(free, p => p.position)
+        -- Restates the selection: pocket is one of the queued pockets, so
+        -- this cannot fail.
+        requires: pocket.status = queued
+        let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
+        let lease_id = new_lease_id(at, queue.last_lease_id)
+        -- Restates new_lease_id: the id it gives is above the last id
+        -- granted, so this cannot fail.
+        requires: lease_id > queue.last_lease_id
+        ensures: Lease.created(
+            id: lease_id,
+            pocket: pocket,
+            consumer: consumer,
+            status: active,
+            granted_at: at,
+            expires_at: at + config.lease_ttl
+        )
+        ensures: pocket.status = leased
+        ensures: queue.last_lease_id = lease_id
+        ensures:
+            for record in batch:
+                Handed(pocket: pocket, record_key: record.key)
+        ensures: Batch(
+            consumer: consumer,
+            lease: Lease{id: lease_id},
+            pocket: pocket,
+            records: batch
+        )
+        ensures: queue.latest = at
 }
 
 rule HoldRecord {
@@ -695,10 +729,11 @@ rule HoldRecord {
 
 rule PullFindsNoPocket {
     when: Pull(consumer, limit)
-    requires: not exists Lease{consumer: consumer, status: active}
-    let free = Pockets where status = queued
-    requires: free.count = 0
-    ensures: NoPocketAvailable(consumer: consumer)
+    for queue in Queues:
+        requires: not exists Lease{consumer: consumer, status: active}
+        let free = Pockets where status = queued
+        requires: free.count = 0
+        ensures: NoPocketAvailable(consumer: consumer)
 }
 
 -- Ack and nack ---------------------------------------------
@@ -727,63 +762,67 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    let pocket = lease.pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: record.status = held
-    requires: record.mark = unsettled
-    ensures: lease.expires_at = at + config.lease_ttl
-    ensures: pocket.consecutive_expiries = 0
-    ensures: record.mark = acked
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        let pocket = lease.pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: record.status = held
+        requires: record.mark = unsettled
+        ensures: lease.expires_at = at + config.lease_ttl
+        ensures: pocket.consecutive_expiries = 0
+        ensures: record.mark = acked
+        ensures: queue.latest = at
 }
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    let pocket = lease.pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: record.status = held
-    requires: record.mark = acked
-    ensures: lease.expires_at = at + config.lease_ttl
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        let pocket = lease.pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: record.status = held
+        requires: record.mark = acked
+        ensures: lease.expires_at = at + config.lease_ttl
+        ensures: queue.latest = at
 }
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    let pocket = lease.pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: record.status = held
-    requires: record.mark = unsettled
-    ensures: lease.expires_at = at + config.lease_ttl
-    ensures: pocket.consecutive_expiries = 0
-    ensures: record.mark = nacked
-    ensures: record.nacked_at = at
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        let pocket = lease.pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: record.status = held
+        requires: record.mark = unsettled
+        ensures: lease.expires_at = at + config.lease_ttl
+        ensures: pocket.consecutive_expiries = 0
+        ensures: record.mark = nacked
+        ensures: record.nacked_at = at
+        ensures: queue.latest = at
 }
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    let pocket = lease.pocket
-    let record = Record{pocket: pocket, key: record_key}
-    requires: exists record
-    requires: record.status = held
-    requires: record.mark = nacked
-    ensures: lease.expires_at = at + config.lease_ttl
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        let pocket = lease.pocket
+        let record = Record{pocket: pocket, key: record_key}
+        requires: exists record
+        requires: record.status = held
+        requires: record.mark = nacked
+        ensures: lease.expires_at = at + config.lease_ttl
+        ensures: queue.latest = at
 }
 
 -- Renew and release ----------------------------------------
@@ -795,34 +834,36 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    ensures: lease.expires_at = at + config.lease_ttl
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        ensures: lease.expires_at = at + config.lease_ttl
+        ensures: queue.latest = at
 }
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    let pocket = lease.pocket
-    -- Restates UnleasedHasNoActiveLease: an active lease's pocket is
-    -- leased, so this cannot fail in a state the invariants hold in.
-    requires: pocket.status = leased
-    requires: pocket.records.count > pocket.ending_records.count
-    let position = queue.next_position
-    ensures: lease.status = released
-    ensures: lease.ended_at = at
-    ensures:
-        for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: at)
-    ensures: pocket.status = queued
-    ensures: pocket.position = position
-    ensures: pocket.consecutive_expiries = 0
-    ensures: queue.next_position = position + 1
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        let pocket = lease.pocket
+        -- Restates UnleasedHasNoActiveLease: an active lease's pocket is
+        -- leased, so this cannot fail in a state the invariants hold in.
+        requires: pocket.status = leased
+        requires: pocket.records.count > pocket.ending_records.count
+        let position = queue.next_position
+        ensures: lease.status = released
+        ensures: lease.ended_at = at
+        ensures:
+            for record in pocket.held_records:
+                Freed(lease: lease, record_key: record.key, ended_at: at)
+        ensures: pocket.status = queued
+        ensures: pocket.position = position
+        ensures: pocket.consecutive_expiries = 0
+        ensures: queue.next_position = position + 1
+        ensures: queue.latest = at
 }
 
 -- Empty once the lease has ended: every record the pocket has is held,
@@ -830,22 +871,23 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
-    let at = max(now, queue.latest)
-    requires: lease.status = active
-    requires: lease.consumer = consumer
-    let pocket = lease.pocket
-    -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
-    requires: pocket.status = leased
-    requires: pocket.records.count = pocket.ending_records.count
-    ensures: lease.status = released
-    ensures: lease.ended_at = at
-    ensures:
-        for record in pocket.held_records:
-            Freed(lease: lease, record_key: record.key, ended_at: at)
-    ensures: pocket.status = idle
-    ensures: pocket.position = null
-    ensures: pocket.consecutive_expiries = 0
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        requires: lease.status = active
+        requires: lease.consumer = consumer
+        let pocket = lease.pocket
+        -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
+        requires: pocket.status = leased
+        requires: pocket.records.count = pocket.ending_records.count
+        ensures: lease.status = released
+        ensures: lease.ended_at = at
+        ensures:
+            for record in pocket.held_records:
+                Freed(lease: lease, record_key: record.key, ended_at: at)
+        ensures: pocket.status = idle
+        ensures: pocket.position = null
+        ensures: pocket.consecutive_expiries = 0
+        ensures: queue.latest = at
 }
 
 -- Lease expiry ---------------------------------------------
@@ -871,7 +913,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -1122,19 +1165,22 @@ rule DeadLetterNackedVersionQueueDeferred {
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
     when: Tick()
-    let at = max(now, queue.latest)
-    ensures: queue.latest = at
+    for queue in Queues:
+        let at = max(now, queue.latest)
+        ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,32 +1190,33 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
     config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
     config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
     config.lease_ttl >= 0.seconds
 }
@@ -1192,8 +1239,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1298,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1331,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,34 +1343,53 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `d926751` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 244 obligations against the base's 239 (+10, -5).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: `when-set.PullClaimsFrontPocket.Pocket.position`, `when-set.ReleaseIdlesEmptyPocket.Lease.ended_at`, `when-set.ReleaseRequeuesPocket.Lease.ended_at`, `when-set.ReviveIdlePocket.Pocket.position`, `when-set.ReviveParkedPocket.Pocket.position`.

##### Draft `form-4-start-candidate-config`

Removes `given { queue: Queue }`, declares `value DeploymentConfig`, stores `settings: DeploymentConfig` on `Queue`, gives `Pocket` `queue: Queue`, changes `Start()` to `Start(candidate)` validating `candidate`'s five fields and storing `settings: candidate`, updates every rule and `Pocket.ExpiriesWithinLimit` to read `queue.settings.*`, and quantifies the five config invariants over `for q in Queues:`. Retains `config { ... }` as the five defaults. Added after review `8c4db3b` (S2).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,17 +98,23 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
--- Given
+-- Value Types
 ------------------------------------------------------------
 
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
+-- Candidate deployment configuration supplied to Start(candidate) and
+-- stored on the created Queue; config below holds the five defaults.
+value DeploymentConfig {
+    lease_ttl: Duration
+    max_consecutive_expiries: Integer
+    max_pull_batch: Integer
+    superseded_ttl: Duration
+    dead_letter_ttl: Duration
 }
 
 ------------------------------------------------------------
@@ -124,10 +131,12 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
+    key: String
+    settings: DeploymentConfig
     next_position: Integer
     latest: Timestamp
     -- The id of the lease granted last, as a number. Every lease granted
@@ -151,6 +160,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -187,7 +197,7 @@ entity Pocket {
     }
 
     invariant ExpiriesWithinLimit {
-        consecutive_expiries <= config.max_consecutive_expiries
+        consecutive_expiries <= queue.settings.max_consecutive_expiries
     }
 }
 
@@ -340,6 +350,38 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start(candidate)
+    requires: not exists Queue{key: "default"}
+    requires: candidate.max_consecutive_expiries >= 1
+    requires: candidate.max_pull_batch >= 1
+    requires: candidate.lease_ttl >= 0.seconds
+    requires: candidate.superseded_ttl >= 0.seconds
+    requires: candidate.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        key: "default",
+        settings: candidate,
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -443,11 +485,14 @@ config {
 
 rule PublishIntoNewPocket {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
     ensures: Pocket.created(
         key: pocket_key,
+        queue: queue,
         status: queued,
         position: pocket_position,
         consecutive_expiries: 0
@@ -474,6 +519,8 @@ rule PublishIntoNewPocket {
 
 rule PublishNewKey {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -497,6 +544,8 @@ rule PublishNewKey {
 -- position does.
 rule Supersede {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -513,7 +562,7 @@ rule Supersede {
         payload: old_payload,
         reason: superseded,
         shed_at: at,
-        expires_at: at + config.superseded_ttl
+        expires_at: at + queue.settings.superseded_ttl
     )
     ensures: record.rank = rank
     ensures: record.payload = payload
@@ -529,6 +578,8 @@ rule Supersede {
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -546,6 +597,8 @@ rule DeferBehindHeldVersion {
 
 rule DropStalePublish {
     when: Publish(pocket_key, record_key, rank, payload)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -559,7 +612,7 @@ rule DropStalePublish {
         payload: payload,
         reason: stale,
         shed_at: at,
-        expires_at: at + config.superseded_ttl
+        expires_at: at + queue.settings.superseded_ttl
     )
     ensures: queue.latest = at
 }
@@ -572,6 +625,8 @@ rule DropStalePublish {
 
 rule ReviveIdlePocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -584,6 +639,8 @@ rule ReviveIdlePocket {
 
 rule ReviveParkedPocket {
     when: PocketTouched(pocket_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -627,6 +684,8 @@ rule ReviveParkedPocket {
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -634,8 +693,8 @@ rule PullWithinLease {
     -- Restates UnleasedHasNoActiveLease: an active lease's pocket is
     -- leased, so this cannot fail in a state the invariants hold in.
     requires: pocket.status = leased
-    let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
-    ensures: lease.expires_at = at + config.lease_ttl
+    let batch = oldest(pocket.queued_records, r => r.position, min(limit, queue.settings.max_pull_batch))
+    ensures: lease.expires_at = at + queue.settings.lease_ttl
     ensures:
         for record in batch:
             Handed(pocket: pocket, record_key: record.key)
@@ -645,6 +704,8 @@ rule PullWithinLease {
 
 rule PullClaimsFrontPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -653,7 +714,7 @@ rule PullClaimsFrontPocket {
     -- Restates the selection: pocket is one of the queued pockets, so
     -- this cannot fail.
     requires: pocket.status = queued
-    let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
+    let batch = oldest(pocket.queued_records, r => r.position, min(limit, queue.settings.max_pull_batch))
     let lease_id = new_lease_id(at, queue.last_lease_id)
     -- Restates new_lease_id: the id it gives is above the last id
     -- granted, so this cannot fail.
@@ -664,7 +725,7 @@ rule PullClaimsFrontPocket {
         consumer: consumer,
         status: active,
         granted_at: at,
-        expires_at: at + config.lease_ttl
+        expires_at: at + queue.settings.lease_ttl
     )
     ensures: pocket.status = leased
     ensures: queue.last_lease_id = lease_id
@@ -695,6 +756,8 @@ rule HoldRecord {
 
 rule PullFindsNoPocket {
     when: Pull(consumer, limit)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -727,6 +790,8 @@ rule PullFindsNoPocket {
 
 rule AckMarksRecord {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -735,7 +800,7 @@ rule AckMarksRecord {
     requires: exists record
     requires: record.status = held
     requires: record.mark = unsettled
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.settings.lease_ttl
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = acked
     ensures: queue.latest = at
@@ -743,6 +808,8 @@ rule AckMarksRecord {
 
 rule AckRepeats {
     when: Ack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -751,12 +818,14 @@ rule AckRepeats {
     requires: exists record
     requires: record.status = held
     requires: record.mark = acked
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.settings.lease_ttl
     ensures: queue.latest = at
 }
 
 rule NackMarksRecord {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -765,7 +834,7 @@ rule NackMarksRecord {
     requires: exists record
     requires: record.status = held
     requires: record.mark = unsettled
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.settings.lease_ttl
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = nacked
     ensures: record.nacked_at = at
@@ -774,6 +843,8 @@ rule NackMarksRecord {
 
 rule NackRepeats {
     when: Nack(consumer, lease, record_key)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -782,7 +853,7 @@ rule NackRepeats {
     requires: exists record
     requires: record.status = held
     requires: record.mark = nacked
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.settings.lease_ttl
     ensures: queue.latest = at
 }
 
@@ -795,15 +866,19 @@ rule NackRepeats {
 
 rule Renew {
     when: Renew(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.settings.lease_ttl
     ensures: queue.latest = at
 }
 
 rule ReleaseRequeuesPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -830,6 +905,8 @@ rule ReleaseRequeuesPocket {
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
     when: Release(consumer, lease)
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +948,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -888,7 +966,7 @@ rule LeaseExpiryParksPocket {
     let pocket = lease.pocket
     -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
-    requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
+    requires: pocket.consecutive_expiries + 1 >= pocket.queue.settings.max_consecutive_expiries
     ensures: lease.status = expired
     ensures: lease.ended_at = at
     ensures:
@@ -907,7 +985,7 @@ rule LeaseExpiryKeepsPocketAtFront {
     let pocket = lease.pocket
     -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
-    requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
+    requires: pocket.consecutive_expiries + 1 < pocket.queue.settings.max_consecutive_expiries
     requires: pocket.records.count > pocket.ending_records.count
     ensures: lease.status = expired
     ensures: lease.ended_at = at
@@ -938,7 +1016,7 @@ rule LeaseExpiryIdlesEmptyPocket {
     let pocket = lease.pocket
     -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
-    requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
+    requires: pocket.consecutive_expiries + 1 < pocket.queue.settings.max_consecutive_expiries
     requires: pocket.records.count = pocket.ending_records.count
     ensures: lease.status = expired
     ensures: lease.ended_at = at
@@ -1022,7 +1100,7 @@ rule SupersedeUnsettledHeldVersion {
         payload: held_payload,
         reason: superseded,
         shed_at: ended_at,
-        expires_at: ended_at + config.superseded_ttl
+        expires_at: ended_at + pocket.queue.settings.superseded_ttl
     )
     ensures: record.status = queued
     ensures: record.held_rank = null
@@ -1077,7 +1155,7 @@ rule DeadLetterNackedRecord {
         payload: held_payload,
         nacked_by: lease.consumer,
         nacked_at: nacked_at,
-        expires_at: ended_at + config.dead_letter_ttl
+        expires_at: ended_at + pocket.queue.settings.dead_letter_ttl
     )
     ensures: not exists record
 }
@@ -1101,7 +1179,7 @@ rule DeadLetterNackedVersionQueueDeferred {
         payload: held_payload,
         nacked_by: lease.consumer,
         nacked_at: nacked_at,
-        expires_at: ended_at + config.dead_letter_ttl
+        expires_at: ended_at + pocket.queue.settings.dead_letter_ttl
     )
     ensures: record.status = queued
     ensures: record.position = arrival_position
@@ -1122,19 +1200,23 @@ rule DeadLetterNackedVersionQueueDeferred {
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
     when: Tick()
+    let queue = Queue{key: "default"}
+    requires: exists queue
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,42 +1226,48 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1, and no rule
+-- changes config: a pocket parks on its max_consecutive_expiries-th
+-- consecutive lapse, and at 0 the parking rule would raise
+-- consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
-    config.max_consecutive_expiries >= 1
+    for q in Queues:
+        q.settings.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1, and no rule changes
+-- config: below that no pull can hand out a record, so no record ever
+-- leaves queued. The figure itself is a deployment's to choose.
 invariant PullBatchPositive {
-    config.max_pull_batch >= 1
-}
-
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+    for q in Queues:
+        q.settings.max_pull_batch >= 1
+}
+
+-- StartDeployment requires non-negative TTLs, and no rule changes config:
+-- each stamps an expires_at at or after the timestamp it is measured
+-- from, which GrantedBeforeExpiry, ShedBeforeExpiry and
+-- NackedBeforeExpiry assert. A zero TTL is admitted; expires_at then
+-- equals that timestamp. A dead letter's expires_at is measured from its
+-- lease's end, which is at or after its nacked_at because the queue's
+-- time never decreases (see Clock), so NackedBeforeExpiry holds with
+-- equality only when dead_letter_ttl is 0 and the nack and the lease's
+-- end share a timestamp. A lease's expires_at moves with each renewal,
+-- ack, nack and pull while granted_at stays, so GrantedBeforeExpiry
+-- holds with equality at a zero lease_ttl only until the first of them
+-- at a later timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
-    config.lease_ttl >= 0.seconds
+    for q in Queues:
+        q.settings.lease_ttl >= 0.seconds
 }
 
 invariant SupersededTtlNonNegative {
-    config.superseded_ttl >= 0.seconds
+    for q in Queues:
+        q.settings.superseded_ttl >= 0.seconds
 }
 
 invariant DeadLetterTtlNonNegative {
-    config.dead_letter_ttl >= 0.seconds
+    for q in Queues:
+        q.settings.dead_letter_ttl >= 0.seconds
 }
 
 -- Over the leases that are kept. That an id is never given to a second
@@ -1192,8 +1280,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1339,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1372,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,34 +1384,53 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start(candidate)
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
     provides:
         Publish(pocket_key, record_key, rank, payload)
```

Manager's run, at `d926751` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 269 obligations against the base's 239 (+30, -0).
  - Added: `entity-fields.DeploymentConfig`, `rule-entity-creation.StartDeployment.1`, `rule-failure.AckMarksRecord.6`, `rule-failure.AckRepeats.6`, `rule-failure.DeferBehindHeldVersion.6`, `rule-failure.DropStalePublish.4`, `rule-failure.NackMarksRecord.6`, `rule-failure.NackRepeats.6`, `rule-failure.PublishIntoNewPocket.2`, `rule-failure.PublishNewKey.3`, `rule-failure.PullClaimsFrontPocket.5`, `rule-failure.PullFindsNoPocket.3`, `rule-failure.PullWithinLease.3`, `rule-failure.ReleaseIdlesEmptyPocket.5`, `rule-failure.ReleaseRequeuesPocket.5`, `rule-failure.Renew.3`, `rule-failure.ReviveIdlePocket.3`, `rule-failure.ReviveParkedPocket.3`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-failure.Supersede.5`, `rule-failure.TickMovesTimeOn.1`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`, `value-equality.DeploymentConfig`.
  - Removed: none.

##### Draft `form-5a-context-queue-config`

Removes `given { queue: Queue }` with no `Queue.key`, no lookup, and no `exists queue` guard; adds `context queue: Queue` (`language-reference.md:1782`, absent when no `Queue` matches) to `Publishing`, `Consuming` and `Timekeeping` and passes `queue` into their `provides:` (`Publish(queue, ...)`, `Pull(queue, party.id, limit)`, `Ack`/`Nack`/`Renew`/`Release` with `queue`, and `Tick(queue)`), plus `PocketTouched(queue, pocket_key)`, so every non-temporal rule binds `queue` as a trigger parameter (validation rule 24); adds `Pocket.queue: Queue` so the three temporal rules (`LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`) reach `queue` through `Pocket.queue`; `surface Deployment` (no `facing`) provides `Start()` and states `@guarantee StartRefusals`; `StartDeployment` requires `Queues.count = 0` then the five bounds over module `config` and creates `Queue(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)`; scopes the five top-level config invariants as `Queues.count > 0 implies config.<bound>` and quantifies the nine queue-reading top-level invariants over `for q in Queues:`. Scoping of `@guarantee ConsumerIdAcceptedOnFirstUse`: `Consuming` is scoped by `context queue: Queue` and exists only while a `Queue` exists (absent before `StartDeployment` succeeds), and the guarantee prose states that consumer ids are accepted on first use on a started deployment while pre-start readiness refusals stay the transport's (decision `0025:539`).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,9 +117,9 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0 and last_lease_id to 0.
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -151,6 +144,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -340,6 +334,36 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+rule StartDeployment {
+    when: Start()
+    requires: Queues.count = 0
+    requires: config.max_consecutive_expiries >= 1
+    requires: config.max_pull_batch >= 1
+    requires: config.lease_ttl >= 0.seconds
+    requires: config.superseded_ttl >= 0.seconds
+    requires: config.dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -442,12 +466,13 @@ config {
 -- when a newer version is deferred, since it is below it.
 
 rule PublishIntoNewPocket {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
     ensures: Pocket.created(
         key: pocket_key,
+        queue: queue,
         status: queued,
         position: pocket_position,
         consecutive_expiries: 0
@@ -473,7 +498,7 @@ rule PublishIntoNewPocket {
 -- question 11.
 
 rule PublishNewKey {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -487,7 +512,7 @@ rule PublishNewKey {
         status: queued
     )
     ensures: queue.next_position = position + 1
-    ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
 }
 
 -- The loser is a version no consumer holds: the record is queued, or it
@@ -496,7 +521,7 @@ rule PublishNewKey {
 -- version's arrival position stays with the record, as a queued record's
 -- position does.
 rule Supersede {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -517,7 +542,7 @@ rule Supersede {
     )
     ensures: record.rank = rank
     ensures: record.payload = payload
-    ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
     ensures: queue.latest = at
 }
 
@@ -528,7 +553,7 @@ rule Supersede {
 -- and is given the counter's value as its arrival position. Decided by
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -541,11 +566,11 @@ rule DeferBehindHeldVersion {
     ensures: record.payload = payload
     ensures: record.deferred_position = position
     ensures: queue.next_position = position + 1
-    ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
 }
 
 rule DropStalePublish {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -571,7 +596,7 @@ rule DropStalePublish {
 -- question 7.
 
 rule ReviveIdlePocket {
-    when: PocketTouched(pocket_key)
+    when: PocketTouched(queue, pocket_key)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -583,7 +608,7 @@ rule ReviveIdlePocket {
 }
 
 rule ReviveParkedPocket {
-    when: PocketTouched(pocket_key)
+    when: PocketTouched(queue, pocket_key)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -626,7 +651,7 @@ rule ReviveParkedPocket {
 -- lease or answers a publish that leaves one, and a pocket loses records
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
-    when: Pull(consumer, limit)
+    when: Pull(queue, consumer, limit)
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -644,7 +669,7 @@ rule PullWithinLease {
 }
 
 rule PullClaimsFrontPocket {
-    when: Pull(consumer, limit)
+    when: Pull(queue, consumer, limit)
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -694,7 +719,7 @@ rule HoldRecord {
 }
 
 rule PullFindsNoPocket {
-    when: Pull(consumer, limit)
+    when: Pull(queue, consumer, limit)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -726,7 +751,7 @@ rule PullFindsNoPocket {
 -- for the ack in T32 and for the nack in T32's close-out.
 
 rule AckMarksRecord {
-    when: Ack(consumer, lease, record_key)
+    when: Ack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -742,7 +767,7 @@ rule AckMarksRecord {
 }
 
 rule AckRepeats {
-    when: Ack(consumer, lease, record_key)
+    when: Ack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -756,7 +781,7 @@ rule AckRepeats {
 }
 
 rule NackMarksRecord {
-    when: Nack(consumer, lease, record_key)
+    when: Nack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -773,7 +798,7 @@ rule NackMarksRecord {
 }
 
 rule NackRepeats {
-    when: Nack(consumer, lease, record_key)
+    when: Nack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -794,7 +819,7 @@ rule NackRepeats {
 -- pocket's ending_records.
 
 rule Renew {
-    when: Renew(consumer, lease)
+    when: Renew(queue, consumer, lease)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -803,7 +828,7 @@ rule Renew {
 }
 
 rule ReleaseRequeuesPocket {
-    when: Release(consumer, lease)
+    when: Release(queue, consumer, lease)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -829,7 +854,7 @@ rule ReleaseRequeuesPocket {
 -- acked or nacked, with no newer version deferred behind it, and the
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
-    when: Release(consumer, lease)
+    when: Release(queue, consumer, lease)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +896,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -1121,20 +1147,22 @@ rule DeadLetterNackedVersionQueueDeferred {
 
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
-    when: Tick()
+    when: Tick(queue)
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,26 +1172,29 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1 before creating
+-- a Queue, and no rule changes config: once a Queue exists, a pocket
+-- parks on its max_consecutive_expiries-th consecutive lapse, and at 0
+-- the parking rule would raise consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
-    config.max_consecutive_expiries >= 1
+    Queues.count > 0 implies config.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
--- hand out a record, so no record ever leaves queued. The figure itself
--- is a deployment's to choose.
+-- StartDeployment requires max_pull_batch >= 1 before creating a Queue,
+-- and no rule changes config: below that no pull can hand out a record,
+-- so no record ever leaves queued. The figure itself is a deployment's
+-- to choose.
 invariant PullBatchPositive {
-    config.max_pull_batch >= 1
+    Queues.count > 0 implies config.max_pull_batch >= 1
 }
 
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
+-- StartDeployment requires non-negative TTLs before creating a Queue,
+-- and no rule changes config: each stamps an expires_at at or after the
+-- timestamp it is measured from, which GrantedBeforeExpiry,
+-- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is
+-- admitted; expires_at then equals that timestamp. A dead letter's
+-- expires_at is measured from its lease's end, which is at or after its
+-- nacked_at because the queue's time never decreases (see Clock), so
 -- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
 -- and the nack and the lease's end share a timestamp. A lease's
 -- expires_at moves with each renewal, ack, nack and pull while
@@ -1171,15 +1202,15 @@ invariant PullBatchPositive {
 -- lease_ttl only until the first of them at a later timestamp. A
 -- positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
-    config.lease_ttl >= 0.seconds
+    Queues.count > 0 implies config.lease_ttl >= 0.seconds
 }
 
 invariant SupersededTtlNonNegative {
-    config.superseded_ttl >= 0.seconds
+    Queues.count > 0 implies config.superseded_ttl >= 0.seconds
 }
 
 invariant DeadLetterTtlNonNegative {
-    config.dead_letter_ttl >= 0.seconds
+    Queues.count > 0 implies config.dead_letter_ttl >= 0.seconds
 }
 
 -- Over the leases that are kept. That an id is never given to a second
@@ -1192,8 +1223,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1282,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1315,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,37 +1327,58 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start()
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
+    context queue: Queue
+
     provides:
-        Publish(pocket_key, record_key, rank, payload)
+        Publish(queue, pocket_key, record_key, rank, payload)
 
     @guarantee NeverRefusedForCapacity
         -- A publish is never rejected because the deployment is full.
@@ -1360,6 +1416,7 @@ surface Publishing {
 
 surface Consuming {
     facing party: Consumer
+    context queue: Queue
 
     -- Zero or one lease by the invariant; iterating avoids a null read.
     let leases = Leases where consumer = party.id and status = active
@@ -1376,18 +1433,22 @@ surface Consuming {
                 record.mark
 
     provides:
-        Pull(party.id, limit)
+        Pull(queue, party.id, limit)
         for lease in leases:
-            Ack(party.id, lease, record_key)
-            Nack(party.id, lease, record_key)
-            Renew(party.id, lease)
-            Release(party.id, lease)
+            Ack(queue, party.id, lease, record_key)
+            Nack(queue, party.id, lease, record_key)
+            Renew(queue, party.id, lease)
+            Release(queue, party.id, lease)
 
     @guarantee ConsumerIdAcceptedOnFirstUse
         -- A consumer id is sent with every pull, ack, nack, renew and
-        -- release. Nothing registers one: a pull is accepted from an id
-        -- the first time it is sent. No rule asks whether an id was sent
-        -- before: an id that holds no active lease is shown no lease, and
+        -- release on a started deployment (Consuming is scoped by
+        -- context queue: Queue and exists only while a Queue exists;
+        -- pre-start readiness refusals stay the transport's per
+        -- decision 0025). Nothing registers an id: once started, a pull
+        -- is accepted from an id the first time it is sent. No rule asks
+        -- whether an id was sent before: an id that holds no active lease
+        -- is shown no lease, and
         -- an ack, nack, renew or release sent with it is judged by the
         -- lease it names, as ActionsNameTheirLease says. One id holds at
         -- most one active lease (OneActiveLeasePerConsumer). So two
@@ -1478,8 +1539,10 @@ surface Consuming {
 -- The boundary with whatever sends the deployment its ticks; decision
 -- 0019 records the service's ticker.
 surface Timekeeping {
+    context queue: Queue
+
     provides:
-        Tick()
+        Tick(queue)
 
     @guarantee TimeNeverDecreases
         -- queue.latest never decreases, and no stamp of a past event is
```

Manager's run, at `059eb82` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

##### Draft `form-5b-context-queue-optional-params`

Same `context queue: Queue`, trigger-parameter `queue`, `Pocket.queue`, and `for q in Queues:` shape as `form-5a-context-queue-config`, except `Start` takes the five configuration values as optional trigger parameters (`Start(lease_ttl?, max_consecutive_expiries?, max_pull_batch?, superseded_ttl?, dead_letter_ttl?)`, `language-reference.md:755`), resolves each with `??` against `config.*` (`language-reference.md:996`), validates the five resolved bounds after `Queues.count = 0`, and stores all five non-optional on `entity Queue`; every operational rule and `Pocket.ExpiriesWithinLimit` reads the stored values on `queue` (or `pocket.queue`), and the five top-level config invariants quantify over `for q in Queues: q.<field>`. Scoping of `@guarantee ConsumerIdAcceptedOnFirstUse`: same as `form-5a-context-queue-config` — `Consuming` is scoped by `context queue: Queue` (absent until a `Queue` exists) and the guarantee prose states that acceptance on first use applies to a started deployment while pre-start readiness refusals stay the transport's (decision `0025:539`).

```diff
diff --git a/docs/specs/pachinko.allium b/docs/specs/pachinko.allium
--- a/docs/specs/pachinko.allium
+++ b/docs/specs/pachinko.allium
@@ -11,12 +11,13 @@
 --   and its reconciliation when the lease ends were decided on 2026-11-13.
 --
 -- Includes
---   Consumer, Pocket, Record, Lease, SupersededRecord,
---   DeadLetter; publish and supersede; claim, pull, ack, nack, renew,
---   release and lease expiry; parking after consecutive expiries;
---   decay of superseded records and dead letters; the clock, the queue's
---   time, which never decreases, and the tick that applies the lapses
---   and the decays in a stated order and reports them.
+--   Queue, Consumer, Pocket, Record, Lease, SupersededRecord,
+--   DeadLetter; deployment start and configuration bounds; publish and
+--   supersede; claim, pull, ack, nack, renew, release and lease expiry;
+--   parking after consecutive expiries; decay of superseded records and
+--   dead letters; the clock, the queue's time, which never decreases,
+--   and the tick that applies the lapses and the decays in a stated
+--   order and reports them.
 --
 -- Excludes
 --   - Storage, snapshots, replication and recovery: implementation.
@@ -97,18 +98,10 @@
 --     every lapse due, then every decay due.
 --   Outcome: one trigger that is processed, with every rule its chain
 --     reaches. A rejected action is no outcome.
---   Latest time: the queue's time, the latest clock reading a rule has
---     used. A rule that reads the clock stamps from it, never from an
---     earlier reading.
-
-------------------------------------------------------------
--- Given
-------------------------------------------------------------
-
--- The deployment's one queue, the Scope's "one queue of pockets".
-given {
-    queue: Queue
-}
+--   Latest time: the queue's time, starting at a floor at or before
+--     every clock reading and thereafter the latest clock reading a
+--     rule has used. A rule that reads the clock stamps from it, never
+--     from an earlier reading.
 
 ------------------------------------------------------------
 -- Entities
@@ -124,9 +117,11 @@ given {
 --
 -- latest is the latest time. Every rule that reads the clock takes the
 -- greater of now and latest, stamps from that and sets latest to it,
--- so latest never decreases (see Clock). Like next_position it has no
--- first value until the module states the start of a deployment; a
--- first value at or before every reading holds nothing back.
+-- so latest never decreases (see Clock). StartDeployment sets latest
+-- to earliest_timestamp(), a floor at or before every clock reading,
+-- next_position to 0, last_lease_id to 0, and stores the deployment's
+-- five resolved configuration values (each parameter optional on Start,
+-- falling back to config.* via ?? when omitted).
 entity Queue {
     next_position: Integer
     latest: Timestamp
@@ -134,6 +129,14 @@ entity Queue {
     -- after it takes an id above it, so no id is given twice, whether or
     -- not the lease that had it is still kept.
     last_lease_id: Integer
+    -- The deployment's five configuration values, resolved at start from
+    -- Start's optional parameters or config.* defaults, and fixed for
+    -- the deployment's life.
+    lease_ttl: Duration
+    max_consecutive_expiries: Integer
+    max_pull_batch: Integer
+    superseded_ttl: Duration
+    dead_letter_ttl: Duration
 }
 
 -- The party the Consuming surface faces, named by the consumer id it
@@ -151,6 +154,7 @@ external entity Consumer {
 -- an idle or parked pocket has no position.
 entity Pocket {
     key: String
+    queue: Queue
     status: queued | leased | idle | parked
     position: Integer when status = queued | leased
     consecutive_expiries: Integer
@@ -187,7 +191,7 @@ entity Pocket {
     }
 
     invariant ExpiriesWithinLimit {
-        consecutive_expiries <= config.max_consecutive_expiries
+        consecutive_expiries <= queue.max_consecutive_expiries
     }
 }
 
@@ -340,6 +344,49 @@ config {
 -- Rules
 ------------------------------------------------------------
 
+-- Start ----------------------------------------------------
+-- A deployment starts once, creating the one Queue, only when all five
+-- configuration bounds hold: ExpiryLimitPositive
+-- (max_consecutive_expiries >= 1), PullBatchPositive
+-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
+-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
+-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
+-- whose config breaks any bound is refused as ConfigRefused and creates
+-- no Queue (see StartRefusals).
+--
+-- earliest_timestamp() is a black box: a Timestamp at or before every
+-- clock reading. Starting a deployment reads no clock, so the first
+-- rule that reads the clock stamps its own reading and holds nothing
+-- back. Decided by the maintainer on 2026-12-10.
+
+-- Each of Start's five configuration parameters is optional; an omitted
+-- parameter falls back to its config.* default via ??, and the five
+-- resolved values are stored non-optional on the created Queue.
+rule StartDeployment {
+    when: Start(lease_ttl?, max_consecutive_expiries?, max_pull_batch?, superseded_ttl?, dead_letter_ttl?)
+    let resolved_lease_ttl = lease_ttl ?? config.lease_ttl
+    let resolved_max_consecutive_expiries = max_consecutive_expiries ?? config.max_consecutive_expiries
+    let resolved_max_pull_batch = max_pull_batch ?? config.max_pull_batch
+    let resolved_superseded_ttl = superseded_ttl ?? config.superseded_ttl
+    let resolved_dead_letter_ttl = dead_letter_ttl ?? config.dead_letter_ttl
+    requires: Queues.count = 0
+    requires: resolved_max_consecutive_expiries >= 1
+    requires: resolved_max_pull_batch >= 1
+    requires: resolved_lease_ttl >= 0.seconds
+    requires: resolved_superseded_ttl >= 0.seconds
+    requires: resolved_dead_letter_ttl >= 0.seconds
+    ensures: Queue.created(
+        next_position: 0,
+        latest: earliest_timestamp(),
+        last_lease_id: 0,
+        lease_ttl: resolved_lease_ttl,
+        max_consecutive_expiries: resolved_max_consecutive_expiries,
+        max_pull_batch: resolved_max_pull_batch,
+        superseded_ttl: resolved_superseded_ttl,
+        dead_letter_ttl: resolved_dead_letter_ttl
+    )
+}
+
 -- Clock ----------------------------------------------------
 -- now is the deployment's clock, read when a trigger is processed. The
 -- module names no source for it. A reading can be earlier than one
@@ -442,12 +489,13 @@ config {
 -- when a newer version is deferred, since it is below it.
 
 rule PublishIntoNewPocket {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     requires: not exists Pocket{key: pocket_key}
     let pocket_position = queue.next_position
     let record_position = queue.next_position + 1
     ensures: Pocket.created(
         key: pocket_key,
+        queue: queue,
         status: queued,
         position: pocket_position,
         consecutive_expiries: 0
@@ -473,7 +521,7 @@ rule PublishIntoNewPocket {
 -- question 11.
 
 rule PublishNewKey {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: not exists Record{pocket: pocket, key: record_key}
@@ -487,7 +535,7 @@ rule PublishNewKey {
         status: queued
     )
     ensures: queue.next_position = position + 1
-    ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
 }
 
 -- The loser is a version no consumer holds: the record is queued, or it
@@ -496,7 +544,7 @@ rule PublishNewKey {
 -- version's arrival position stays with the record, as a queued record's
 -- position does.
 rule Supersede {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -513,11 +561,11 @@ rule Supersede {
         payload: old_payload,
         reason: superseded,
         shed_at: at,
-        expires_at: at + config.superseded_ttl
+        expires_at: at + queue.superseded_ttl
     )
     ensures: record.rank = rank
     ensures: record.payload = payload
-    ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
     ensures: queue.latest = at
 }
 
@@ -528,7 +576,7 @@ rule Supersede {
 -- and is given the counter's value as its arrival position. Decided by
 -- the maintainer on 2026-11-13, closing open question 10.
 rule DeferBehindHeldVersion {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     let record = Record{pocket: pocket, key: record_key}
@@ -541,11 +589,11 @@ rule DeferBehindHeldVersion {
     ensures: record.payload = payload
     ensures: record.deferred_position = position
     ensures: queue.next_position = position + 1
-    ensures: PocketTouched(pocket_key: pocket_key)
+    ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
 }
 
 rule DropStalePublish {
-    when: Publish(pocket_key, record_key, rank, payload)
+    when: Publish(queue, pocket_key, record_key, rank, payload)
     let at = max(now, queue.latest)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
@@ -559,7 +607,7 @@ rule DropStalePublish {
         payload: payload,
         reason: stale,
         shed_at: at,
-        expires_at: at + config.superseded_ttl
+        expires_at: at + queue.superseded_ttl
     )
     ensures: queue.latest = at
 }
@@ -571,7 +619,7 @@ rule DropStalePublish {
 -- question 7.
 
 rule ReviveIdlePocket {
-    when: PocketTouched(pocket_key)
+    when: PocketTouched(queue, pocket_key)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = idle
@@ -583,7 +631,7 @@ rule ReviveIdlePocket {
 }
 
 rule ReviveParkedPocket {
-    when: PocketTouched(pocket_key)
+    when: PocketTouched(queue, pocket_key)
     let pocket = Pocket{key: pocket_key}
     requires: exists pocket
     requires: pocket.status = parked
@@ -626,7 +674,7 @@ rule ReviveParkedPocket {
 -- lease or answers a publish that leaves one, and a pocket loses records
 -- only when a lease ends, in the rules under "Lease end".
 rule PullWithinLease {
-    when: Pull(consumer, limit)
+    when: Pull(queue, consumer, limit)
     let at = max(now, queue.latest)
     let lease = Lease{consumer: consumer, status: active}
     requires: exists lease
@@ -634,8 +682,8 @@ rule PullWithinLease {
     -- Restates UnleasedHasNoActiveLease: an active lease's pocket is
     -- leased, so this cannot fail in a state the invariants hold in.
     requires: pocket.status = leased
-    let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
-    ensures: lease.expires_at = at + config.lease_ttl
+    let batch = oldest(pocket.queued_records, r => r.position, min(limit, queue.max_pull_batch))
+    ensures: lease.expires_at = at + queue.lease_ttl
     ensures:
         for record in batch:
             Handed(pocket: pocket, record_key: record.key)
@@ -644,7 +692,7 @@ rule PullWithinLease {
 }
 
 rule PullClaimsFrontPocket {
-    when: Pull(consumer, limit)
+    when: Pull(queue, consumer, limit)
     let at = max(now, queue.latest)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
@@ -653,7 +701,7 @@ rule PullClaimsFrontPocket {
     -- Restates the selection: pocket is one of the queued pockets, so
     -- this cannot fail.
     requires: pocket.status = queued
-    let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
+    let batch = oldest(pocket.queued_records, r => r.position, min(limit, queue.max_pull_batch))
     let lease_id = new_lease_id(at, queue.last_lease_id)
     -- Restates new_lease_id: the id it gives is above the last id
     -- granted, so this cannot fail.
@@ -664,7 +712,7 @@ rule PullClaimsFrontPocket {
         consumer: consumer,
         status: active,
         granted_at: at,
-        expires_at: at + config.lease_ttl
+        expires_at: at + queue.lease_ttl
     )
     ensures: pocket.status = leased
     ensures: queue.last_lease_id = lease_id
@@ -694,7 +742,7 @@ rule HoldRecord {
 }
 
 rule PullFindsNoPocket {
-    when: Pull(consumer, limit)
+    when: Pull(queue, consumer, limit)
     requires: not exists Lease{consumer: consumer, status: active}
     let free = Pockets where status = queued
     requires: free.count = 0
@@ -726,7 +774,7 @@ rule PullFindsNoPocket {
 -- for the ack in T32 and for the nack in T32's close-out.
 
 rule AckMarksRecord {
-    when: Ack(consumer, lease, record_key)
+    when: Ack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -735,14 +783,14 @@ rule AckMarksRecord {
     requires: exists record
     requires: record.status = held
     requires: record.mark = unsettled
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.lease_ttl
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = acked
     ensures: queue.latest = at
 }
 
 rule AckRepeats {
-    when: Ack(consumer, lease, record_key)
+    when: Ack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -751,12 +799,12 @@ rule AckRepeats {
     requires: exists record
     requires: record.status = held
     requires: record.mark = acked
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.lease_ttl
     ensures: queue.latest = at
 }
 
 rule NackMarksRecord {
-    when: Nack(consumer, lease, record_key)
+    when: Nack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -765,7 +813,7 @@ rule NackMarksRecord {
     requires: exists record
     requires: record.status = held
     requires: record.mark = unsettled
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.lease_ttl
     ensures: pocket.consecutive_expiries = 0
     ensures: record.mark = nacked
     ensures: record.nacked_at = at
@@ -773,7 +821,7 @@ rule NackMarksRecord {
 }
 
 rule NackRepeats {
-    when: Nack(consumer, lease, record_key)
+    when: Nack(queue, consumer, lease, record_key)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -782,7 +830,7 @@ rule NackRepeats {
     requires: exists record
     requires: record.status = held
     requires: record.mark = nacked
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.lease_ttl
     ensures: queue.latest = at
 }
 
@@ -794,16 +842,16 @@ rule NackRepeats {
 -- pocket's ending_records.
 
 rule Renew {
-    when: Renew(consumer, lease)
+    when: Renew(queue, consumer, lease)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
-    ensures: lease.expires_at = at + config.lease_ttl
+    ensures: lease.expires_at = at + queue.lease_ttl
     ensures: queue.latest = at
 }
 
 rule ReleaseRequeuesPocket {
-    when: Release(consumer, lease)
+    when: Release(queue, consumer, lease)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -829,7 +877,7 @@ rule ReleaseRequeuesPocket {
 -- acked or nacked, with no newer version deferred behind it, and the
 -- Freed each one is sent removes it.
 rule ReleaseIdlesEmptyPocket {
-    when: Release(consumer, lease)
+    when: Release(queue, consumer, lease)
     let at = max(now, queue.latest)
     requires: lease.status = active
     requires: lease.consumer = consumer
@@ -871,7 +919,8 @@ rule ReleaseIdlesEmptyPocket {
 -- front.
 
 rule LeaseLapses {
-    when: lease: Lease.expires_at <= max(now, queue.latest)
+    when: lease: Lease.expires_at <= max(now, lease.pocket.queue.latest)
+    let queue = lease.pocket.queue
     let at = max(now, queue.latest)
     requires: lease.status = active
     ensures: LeaseLapsed(lease: lease, at: at)
@@ -888,7 +937,7 @@ rule LeaseExpiryParksPocket {
     let pocket = lease.pocket
     -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
-    requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
+    requires: pocket.consecutive_expiries + 1 >= pocket.queue.max_consecutive_expiries
     ensures: lease.status = expired
     ensures: lease.ended_at = at
     ensures:
@@ -907,7 +956,7 @@ rule LeaseExpiryKeepsPocketAtFront {
     let pocket = lease.pocket
     -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
-    requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
+    requires: pocket.consecutive_expiries + 1 < pocket.queue.max_consecutive_expiries
     requires: pocket.records.count > pocket.ending_records.count
     ensures: lease.status = expired
     ensures: lease.ended_at = at
@@ -938,7 +987,7 @@ rule LeaseExpiryIdlesEmptyPocket {
     let pocket = lease.pocket
     -- Restates UnleasedHasNoActiveLease, as in ReleaseRequeuesPocket.
     requires: pocket.status = leased
-    requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
+    requires: pocket.consecutive_expiries + 1 < pocket.queue.max_consecutive_expiries
     requires: pocket.records.count = pocket.ending_records.count
     ensures: lease.status = expired
     ensures: lease.ended_at = at
@@ -1022,7 +1071,7 @@ rule SupersedeUnsettledHeldVersion {
         payload: held_payload,
         reason: superseded,
         shed_at: ended_at,
-        expires_at: ended_at + config.superseded_ttl
+        expires_at: ended_at + pocket.queue.superseded_ttl
     )
     ensures: record.status = queued
     ensures: record.held_rank = null
@@ -1077,7 +1126,7 @@ rule DeadLetterNackedRecord {
         payload: held_payload,
         nacked_by: lease.consumer,
         nacked_at: nacked_at,
-        expires_at: ended_at + config.dead_letter_ttl
+        expires_at: ended_at + pocket.queue.dead_letter_ttl
     )
     ensures: not exists record
 }
@@ -1101,7 +1150,7 @@ rule DeadLetterNackedVersionQueueDeferred {
         payload: held_payload,
         nacked_by: lease.consumer,
         nacked_at: nacked_at,
-        expires_at: ended_at + config.dead_letter_ttl
+        expires_at: ended_at + pocket.queue.dead_letter_ttl
     )
     ensures: record.status = queued
     ensures: record.position = arrival_position
@@ -1121,20 +1170,22 @@ rule DeadLetterNackedVersionQueueDeferred {
 
 -- Every tick moves the latest time on, with or without something due.
 rule TickMovesTimeOn {
-    when: Tick()
+    when: Tick(queue)
     let at = max(now, queue.latest)
     ensures: queue.latest = at
 }
 
 rule SupersededRecordDecays {
-    when: shed: SupersededRecord.expires_at <= max(now, queue.latest)
+    when: shed: SupersededRecord.expires_at <= max(now, shed.pocket.queue.latest)
+    let queue = shed.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists shed
     ensures: queue.latest = at
 }
 
 rule DeadLetterDecays {
-    when: letter: DeadLetter.expires_at <= max(now, queue.latest)
+    when: letter: DeadLetter.expires_at <= max(now, letter.pocket.queue.latest)
+    let queue = letter.pocket.queue
     let at = max(now, queue.latest)
     ensures: not exists letter
     ensures: queue.latest = at
@@ -1144,42 +1195,50 @@ rule DeadLetterDecays {
 -- Invariants
 ------------------------------------------------------------
 
--- The model is defined for max_consecutive_expiries >= 1: a pocket parks on
--- its max_consecutive_expiries-th consecutive lapse, and at 0 the parking
--- rule would raise consecutive_expiries above the limit.
+-- StartDeployment requires max_consecutive_expiries >= 1 before creating
+-- a Queue, and no rule changes a Queue's stored settings: a pocket parks
+-- on its max_consecutive_expiries-th consecutive lapse, and at 0 the
+-- parking rule would raise consecutive_expiries above the limit.
 invariant ExpiryLimitPositive {
-    config.max_consecutive_expiries >= 1
+    for q in Queues:
+        q.max_consecutive_expiries >= 1
 }
 
--- The model is defined for max_pull_batch >= 1: below that no pull can
+-- StartDeployment requires max_pull_batch >= 1 before creating a Queue,
+-- and no rule changes a Queue's stored settings: below that no pull can
 -- hand out a record, so no record ever leaves queued. The figure itself
 -- is a deployment's to choose.
 invariant PullBatchPositive {
-    config.max_pull_batch >= 1
-}
-
--- The model is defined for non-negative TTLs: each stamps an expires_at at
--- or after the timestamp it is measured from, which GrantedBeforeExpiry,
--- ShedBeforeExpiry and NackedBeforeExpiry assert. A zero TTL is admitted;
--- expires_at then equals that timestamp. A dead letter's expires_at is
--- measured from its lease's end, which is at or after its nacked_at
--- because the queue's time never decreases (see Clock), so
--- NackedBeforeExpiry holds with equality only when dead_letter_ttl is 0
--- and the nack and the lease's end share a timestamp. A lease's
--- expires_at moves with each renewal, ack, nack and pull while
--- granted_at stays, so GrantedBeforeExpiry holds with equality at a zero
--- lease_ttl only until the first of them at a later timestamp. A
--- positive floor is the maintainer's to set.
+    for q in Queues:
+        q.max_pull_batch >= 1
+}
+
+-- StartDeployment requires non-negative TTLs before creating a Queue,
+-- and no rule changes a Queue's stored settings: each stamps an
+-- expires_at at or after the timestamp it is measured from, which
+-- GrantedBeforeExpiry, ShedBeforeExpiry and NackedBeforeExpiry assert. A
+-- zero TTL is admitted; expires_at then equals that timestamp. A dead
+-- letter's expires_at is measured from its lease's end, which is at or
+-- after its nacked_at because the queue's time never decreases (see
+-- Clock), so NackedBeforeExpiry holds with equality only when
+-- dead_letter_ttl is 0 and the nack and the lease's end share a
+-- timestamp. A lease's expires_at moves with each renewal, ack, nack and
+-- pull while granted_at stays, so GrantedBeforeExpiry holds with
+-- equality at a zero lease_ttl only until the first of them at a later
+-- timestamp. A positive floor is the maintainer's to set.
 invariant LeaseTtlNonNegative {
-    config.lease_ttl >= 0.seconds
+    for q in Queues:
+        q.lease_ttl >= 0.seconds
 }
 
 invariant SupersededTtlNonNegative {
-    config.superseded_ttl >= 0.seconds
+    for q in Queues:
+        q.superseded_ttl >= 0.seconds
 }
 
 invariant DeadLetterTtlNonNegative {
-    config.dead_letter_ttl >= 0.seconds
+    for q in Queues:
+        q.dead_letter_ttl >= 0.seconds
 }
 
 -- Over the leases that are kept. That an id is never given to a second
@@ -1192,8 +1251,9 @@ invariant UniqueLeaseId {
 
 -- Over the leases that are kept: none has an id above the last granted.
 invariant LeaseIdsBelowLast {
-    for l in Leases:
-        l.id <= queue.last_lease_id
+    for q in Queues:
+        for l in Leases:
+            l.id <= q.last_lease_id
 }
 
 invariant OnePocketPerKey {
@@ -1250,13 +1310,15 @@ invariant UniqueRecordPosition {
 }
 
 invariant PocketPositionsBelowNext {
-    for p in Pockets:
-        p.status in {queued, leased} implies p.position < queue.next_position
+    for q in Queues:
+        for p in Pockets:
+            p.status in {queued, leased} implies p.position < q.next_position
 }
 
 invariant RecordPositionsBelowNext {
-    for r in Records:
-        r.position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.position < q.next_position
 }
 
 -- A deferred version's arrival position came from the same counter as
@@ -1281,9 +1343,10 @@ invariant UniqueArrivalPosition {
 }
 
 invariant ArrivalPositionsBelowNext {
-    for r in Records:
-        r.status = held and r.deferred_position != null
-            implies r.deferred_position < queue.next_position
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.deferred_position != null
+                implies r.deferred_position < q.next_position
 }
 
 -- Latest time. No stamp of a past event is later than queue.latest:
@@ -1292,37 +1355,58 @@ invariant ArrivalPositionsBelowNext {
 -- expires_at is a time plus a TTL and is later by design, so none of
 -- these covers it.
 invariant GrantedNotAfterLatest {
-    for l in Leases:
-        l.granted_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.granted_at <= q.latest
 }
 
 invariant EndedNotAfterLatest {
-    for l in Leases:
-        l.status in {released, expired} implies l.ended_at <= queue.latest
+    for q in Queues:
+        for l in Leases:
+            l.status in {released, expired} implies l.ended_at <= q.latest
 }
 
 invariant ShedNotAfterLatest {
-    for s in SupersededRecords:
-        s.shed_at <= queue.latest
+    for q in Queues:
+        for s in SupersededRecords:
+            s.shed_at <= q.latest
 }
 
 invariant HeldNackNotAfterLatest {
-    for r in Records:
-        r.status = held and r.mark = nacked implies r.nacked_at <= queue.latest
+    for q in Queues:
+        for r in Records:
+            r.status = held and r.mark = nacked implies r.nacked_at <= q.latest
 }
 
 invariant DeadLetterNackNotAfterLatest {
-    for d in DeadLetters:
-        d.nacked_at <= queue.latest
+    for q in Queues:
+        for d in DeadLetters:
+            d.nacked_at <= q.latest
 }
 
 ------------------------------------------------------------
 -- Surfaces
 ------------------------------------------------------------
 
+-- The boundary with whatever starts a deployment.
+surface Deployment {
+    provides:
+        Start(lease_ttl?, max_consecutive_expiries?, max_pull_batch?, superseded_ttl?, dead_letter_ttl?)
+
+    @guarantee StartRefusals
+        -- A start whose config breaks one or more of its five bounds
+        -- is refused as ConfigRefused and creates no Queue. The
+        -- refusal lists every bound the config breaks, in the order
+        -- the module declares them: ExpiryLimitPositive,
+        -- PullBatchPositive, LeaseTtlNonNegative,
+        -- SupersededTtlNonNegative and DeadLetterTtlNonNegative.
+}
+
 surface Publishing {
+    context queue: Queue
+
     provides:
-        Publish(pocket_key, record_key, rank, payload)
+        Publish(queue, pocket_key, record_key, rank, payload)
 
     @guarantee NeverRefusedForCapacity
         -- A publish is never rejected because the deployment is full.
@@ -1360,6 +1444,7 @@ surface Publishing {
 
 surface Consuming {
     facing party: Consumer
+    context queue: Queue
 
     -- Zero or one lease by the invariant; iterating avoids a null read.
     let leases = Leases where consumer = party.id and status = active
@@ -1376,18 +1461,22 @@ surface Consuming {
                 record.mark
 
     provides:
-        Pull(party.id, limit)
+        Pull(queue, party.id, limit)
         for lease in leases:
-            Ack(party.id, lease, record_key)
-            Nack(party.id, lease, record_key)
-            Renew(party.id, lease)
-            Release(party.id, lease)
+            Ack(queue, party.id, lease, record_key)
+            Nack(queue, party.id, lease, record_key)
+            Renew(queue, party.id, lease)
+            Release(queue, party.id, lease)
 
     @guarantee ConsumerIdAcceptedOnFirstUse
         -- A consumer id is sent with every pull, ack, nack, renew and
-        -- release. Nothing registers one: a pull is accepted from an id
-        -- the first time it is sent. No rule asks whether an id was sent
-        -- before: an id that holds no active lease is shown no lease, and
+        -- release on a started deployment (Consuming is scoped by
+        -- context queue: Queue and exists only while a Queue exists;
+        -- pre-start readiness refusals stay the transport's per
+        -- decision 0025). Nothing registers an id: once started, a pull
+        -- is accepted from an id the first time it is sent. No rule asks
+        -- whether an id was sent before: an id that holds no active lease
+        -- is shown no lease, and
         -- an ack, nack, renew or release sent with it is judged by the
         -- lease it names, as ActionsNameTheirLease says. One id holds at
         -- most one active lease (OneActiveLeasePerConsumer). So two
@@ -1478,8 +1567,10 @@ surface Consuming {
 -- The boundary with whatever sends the deployment its ticks; decision
 -- 0019 records the service's ticker.
 surface Timekeeping {
+    context queue: Queue
+
     provides:
-        Tick()
+        Tick(queue)
 
     @guarantee TimeNeverDecreases
         -- queue.latest never decreases, and no stamp of a past event is
```

Manager's run, at `059eb82` with this draft applied uncommitted (`git apply`), then reversed (`git apply -R`) with `git status --short` empty:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0).
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`, `rule-failure.StartDeployment.2`, `rule-failure.StartDeployment.3`, `rule-failure.StartDeployment.4`, `rule-failure.StartDeployment.5`, `rule-failure.StartDeployment.6`, `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

#### Comparison

Every empirical result below is from the manager's runs at `563f88e` (forms `1a`–`3`, committed at `3ee1186`), at `d926751` (forms `1g`, `2c`, `2d`, `2e`, `4`, committed at `5899424`), and at `059eb82` (forms `5a` and `5b`, committed at `e591afc`, added after outside reads by Codex Sol and Neon converged on the `context queue: Queue` + trigger-parameter `queue` shape), against base `6778e9b` (`239` obligations, `31` rules, `40` invariants, `3` surfaces). This revision addresses every accepted finding from Codex Sol's round-1 review (`8c4db3b`, committed at `5a809ef`: `B1`–`B3`, `S1`–`S7`, `N1`) and round-2 review (`e2fe4d7`, committed at `5f9ee9c`: `B1`, `B2`, `S1`, `S2`, `S3`, `S5`, `2e` coverage reading, and the three nits). Each form is reported with its semantics, open points, and factual or test-planning costs, with no shortlist ranking and no elimination on churn.

| Form | `check-specs` / `analyse-specs` | Diagnostics / findings | Start signature & second-start policy | Pre-start behaviour & invariant scope | Existing rules / invariants changed | Obligations (vs 239) |
| --- | --- | --- | --- | --- | --- | --- |
| `form-1a-given-kept-count` | exit 0 / exit 0 | none | `Start()`; `requires: Queues.count = 0` | First `Start()` creating and binding `given` queue not established (`B1`); `PullFindsNoPocket` runs pre-start (`B1`); retained `config.*` invariants stay unconditional and are false pre-start on bad `config` (`S2`) | 0 rules, 0 invariant bodies (comments only) | 249 (+10, -0) |
| `form-1b-given-kept-not-exists` | exit 0 / exit 0 | none | `Start()`; `requires: not exists queue` | Same unestablished `given` first-start and pre-start `PullFindsNoPocket` as `1a` (`B1`); same unconditional `config.*` invariants (`S2`) | 0 rules, 0 invariant bodies | 249 (+10, -0) |
| `form-1c-given-kept-no-surface` | **exit 1 / exit 1** | `info: allium.rule.unreachableTrigger` + `unreachable_trigger` (`Trigger 'Start' is not provided by any surface`) | `Start()` with no surface; `requires: Queues.count = 0` | Unwaivable gate failure for this unprovided, unemitted local `Start` (`S3`); `ConfigRefused` has no surface (`S3`); same `given` issues as `1a` (`B1`) | 0 rules, 0 invariant bodies | 247 (+8, -0) |
| `form-1d-given-kept-unspecified-pos` | exit 0 / exit 0 | none | `Start()`; `requires: Queues.count = 0`; `next_position: initial_position()` | Same as `1a` (`B1`, `S2`) | 0 rules, 0 invariant bodies | 249 (+10, -0) |
| `form-1e-given-kept-no-config-invariants` | exit 0 / exit 0 | none | `Start()`; `requires: Queues.count = 0`; 5 config invariants removed | Same `given` issues as `1a` (`B1`); removes pre-start `config.*` invariant contradiction by deleting the five invariants (`S2`) | 0 rules; 5 config `invariant` blocks removed (40 -> 35) | 244 (+10, -5) |
| `form-1f-given-kept-facing-operator` | **exit 1 / exit 1** | `warning: allium.externalEntity.missingSourceHint` (`Operator`) + `warning: allium.surface.unusedBinding` (`operator`) | `Start()` on `surface Deployment` `facing operator: Operator`; `requires: Queues.count = 0` | Fails gate on the two warnings (`S4`); same `given` issues as `1a` (`B1`) | 0 rules, 0 invariant bodies; adds `external entity Operator {}` | 249 (+10, -0) |
| `form-1g-given-kept-five-guards` | exit 0 / exit 0 | none | `Start()`; five config `requires:` only (no second-start guard; `S1`) | Avoids false count guard on first `Start()`, but `given` + `Queue.created` and late binding stay unestablished and `PullFindsNoPocket` still runs pre-start (`B1`); unconditional `provides: Start()` permits repeated starts (`S1`); retained `config.*` invariants stay unconditional (`S2`) | 0 rules, 0 invariant bodies | 248 (+9, -0) |
| `form-2a-given-removed-lookup` | exit 0 / exit 0 | none | `Start()`; `requires: not exists Queue{key: "default"}` | Valid first start from empty state; sequential second start rejected; safe pre-start rejection of `Tick`/`Publish` rests on clause order (`B2`, `test-generation.md:132`); pre-start `Pull` clashes with `ConsumerIdAcceptedOnFirstUse` (`B2`; decision `0025:539` assigns readiness refusals to the transport, so no spec refusal exists); edits clock rules and quantifies 5 latest-time invariants (`B3`); retained `config.*` invariants stay unconditional (`S2`) | 21 rules (18 + 3 temporal `when:` lookups), 9 top-level invariants (`for q in Queues:`), `Queue.key: String`; shifts meanings on 18 rules / 58 existing IDs (`S6`) | 270 (+31, -0) |
| `form-2b-given-removed-pocket-queue` | exit 0 / exit 0 | none | `Start()`; `requires: not exists Queue{key: "default"}` | Same as `2a` (including pre-start `Pull` clash with `ConsumerIdAcceptedOnFirstUse`), and removes nullable lookup from the three temporal `when:` triggers via `Pocket.queue` (`B2`, `B3`, `S2`) | 21 rules, 9 top-level invariants, `Queue.key: String`, `Pocket.queue: Queue`; shifts meanings on 17 rules / 57 existing IDs (`S6`) | 267 (+28, -0) |
| `form-2c-given-removed-unspecified-pos` | exit 0 / exit 0 | none | Same as `2b` with `next_position: initial_position()` (`S5`) | Same as `2b` (including pre-start `Pull` clash with `ConsumerIdAcceptedOnFirstUse`; `B2`, `B3`, `S2`) | Same as `2b` (17 rules / 57 existing IDs shifted; `S6`) | 267 (+28, -0) |
| `form-2d-given-removed-prestart-surface` | exit 0 / exit 0 | none | `Start() when Queues.count = 0` on `Deployment`; five config `requires:` only (`S1`) | Pinned checker accepted `when Queues.count = 0`, but validation rule 33 (`language-reference.md:1976`) does not establish reachability on a surface with neither `facing` nor `context` (`S1`); same `2b` pre-start rule caveats (including pre-start `Pull` clash) and clock edits (`B2`, `B3`, `S2`) | Same 21 rules and 9 invariants as `2b`; shifts 17 rules / 57 existing IDs (`S6`) | 266 (+27, -0) |
| `form-2e-given-removed-for-queues` | exit 0 / exit 0 | none | `Start()`; `requires: Queues.count = 0`; rule-level `for queue in Queues:` (`S5`) | Avoids `Queue.key`, null lookup, and clause-order dependence (`S5` benefit); on empty `Queues`, zero iterations run silently with no caller-facing rejection, leaving a first pre-start `Pull` with no accepted outcome (clashing with `ConsumerIdAcceptedOnFirstUse`, `B2`/`S5` cost); edits clock rules/invariants (`B3`); retained `config.*` invariants stay unconditional (`S2`); test-planning cost: planner drops 5 `when-set` obligations and reclassifies 9 entries from `chained` to `external` (`S5`) | 21 rules (18 wrapped in `for`, 3 temporal via `Pocket.queue`), 9 invariants, `Pocket.queue: Queue` | 244 (+10, -5 `when-set`) |
| `form-3-default-queue` | exit 0 / exit 0 | none | `Start()`; `requires: Queues.count = 0`; `default Queue queue` | Contradicts 2026-11-24 ruling: `default Queue` exists unconditionally, so `Queues.count = 0` is false on first start and `Tick`/`Publish`/`Pull` run without `Start()` | 0 rules, 0 invariant bodies (`given` replaced by `default`) | 249 (+10, -0) |
| `form-4-start-candidate-config` | exit 0 / exit 0 | none | `Start(candidate)` carrying `value DeploymentConfig`; `requires: not exists Queue{key: "default"}` (`S2`) | Quantified config invariants (`for q in Queues: q.settings.<bound>`) are vacuous only while `Queues` is empty and still check a started queue after a rejected repeat (`S2`); validation and operation share `Queue.settings` (`S2`); module `config` defaults no longer feed startup or operation, leaving `S001`/`S002`'s "defaults apply" unaccounted for (`S2`); carries `2b`'s pre-start rule caveats (including pre-start `Pull` clash) and clock edits (`B2`, `B3`) | 27 rules (21 + 6 expiry/decay rules) + `Pocket.ExpiriesWithinLimit` + 14 top-level invariants (`9` queue + `5` config), `value DeploymentConfig`, `Queue.key`, `Queue.settings`, `Pocket.queue`; shifts 17 rules / 57 existing IDs (`S6`) | 269 (+30, -0) |
| `form-5a-context-queue-config` | exit 0 / exit 0 | none | `Start()`; `requires: Queues.count = 0` then five bounds over module `config` | Valid first start from empty state with no `Queue.key`, no null lookup, and no `exists queue` guard; operational surfaces (`Publishing`, `Consuming`, `Timekeeping`) gain `context queue: Queue` (absent before start), scoping `ConsumerIdAcceptedOnFirstUse` cleanly to a started deployment (`B2`); config invariants scoped as `Queues.count > 0 implies config.<bound>` (`S2`); rebinds clock rules and quantifies 5 latest-time invariants (`B3`) | 21 rules (18 trigger-param `queue`, 3 temporal via `Pocket.queue`), 14 top-level invariants (`9` queue + `5` config), `Pocket.queue: Queue`, 3 operational surfaces; **0 shifted obligation IDs** | 249 (+10, -0) |
| `form-5b-context-queue-optional-params` | exit 0 / exit 0 | none | `Start(lease_ttl?, ..., dead_letter_ttl?)` resolved via `??` against `config.*`; `requires: Queues.count = 0` then five bounds | Same `context queue: Queue` and zero-lookup / zero-shift properties as `5a`; feeds `config.*` defaults directly into `Start` (`S001`/`S002` grounded) and stores resolved values non-optional on `Queue` with config invariants over `for q in Queues: q.<field>` (`S2`); rebinds clock rules and quantifies 5 latest-time invariants (`B3`) | 27 rules (21 + 6 expiry/decay rules) + `Pocket.ExpiriesWithinLimit` + 14 top-level invariants (`9` queue + `5` config), 5 config fields on `Queue`, `Pocket.queue: Queue`, 3 operational surfaces; **0 shifted obligation IDs** | 249 (+10, -0) |

##### Detailed analysis (reconciling round-1 and round-2 review findings)

1. **What a green gate does and does not show (`S7`).**
   In this repository `just check-specs` and `just analyse-specs` fail on any diagnostic (including `info`) or finding, whereas `just plan-spec pachinko` does not run the checker (`form-1c` and `form-1f` exited `0` in `plan-spec` while failing both gate recipes). However, a green exit `0` from `check-specs` and `analyse-specs` on Allium 3.6.1 establishes only that the pinned tool emitted no diagnostic or finding for that draft — not full name resolution, satisfiability, or semantic soundness. As `docs/decisions/0025-caller-contract.md` lines 269–277 recorded on Allium 3.6.1, the pinned tool also missed name-resolution failures (a nonexistent field in `exposes` and an unresolved bare identifier in an emission), overlapping guards, never-firing rules, omitted creation fields, and unguarded `when`-field reads. `allium-skill-reference/allium/language-reference.md` line 2034 states that the checker *should warn* about rules that can never fire; the pinned runs on `form-1b` and `form-3` show only that those drafts received no such warning, without establishing why the binary emitted none.

2. **Why the first start creating and binding the queue is not established in any `given`-kept draft (`B1`).**
   `allium-skill-reference/allium/language-reference.md` lines 109–127 describe `given` as declaring "shared instances that exist once per module scope", and line 1292 defines the plural entity collection (`Queues`) as all instances of that entity. That leaves how the first `Start` creates and binds the `Queue` unestablished in all seven `given`-kept drafts (`1a`, `1b`, `1c`, `1d`, `1e`, `1f`, `1g`):
   - If the `given` instance already exists at module start, **both** `requires: Queues.count = 0` (`1a`, `1c`, `1d`, `1e`, `1f`) and `requires: not exists queue` (`1b`) are false even on the first `Start()` with every config value at its admitted boundary. `1b` is therefore not weaker than `1a`: `language-reference.md` line 1167 defines `exists` generally with lookup examples (imposing no lookup-only restriction), and both guards fail alike if `given` pre-exists.
   - If the `Queue` is instead assumed absent before `Start()`, the language reference supplies no late-binding semantics for `given` (how a subsequent `Queue.created(...)` binds the `given` name `queue`), so `1a`–`1g` alike rely on undocumented semantics. Even `1g`, which drops the second-start guard so no precondition blocks the first `Start()`, does not establish how `given` + `Queue.created(...)` binds `queue`.
   - Furthermore, the `-- Start` comment ("A deployment starts once, creating the one Queue") describes the intended result and says nothing about withholding other operations pre-start. On an empty pre-start state, `Consuming` (`docs/specs/pachinko.allium` line 1378) still offers `Pull`, and `PullFindsNoPocket` (line 696) reads only empty `Leases` and `Pockets` and never touches `queue` — so in **every** `given`-kept draft (`1a`–`1g`), `PullFindsNoPocket` can fire and emit `NoPocketAvailable` before `StartDeployment` has ever created a `Queue`.

3. **Pre-start actions, clause evaluation order, and `ConsumerIdAcceptedOnFirstUse` (`B2`, Nit 2).**
   Removing `given` (`2a`–`2e`, `4`, `5a`, `5b`) starts the deployment from an empty state (`Queues` empty), so a valid first `Start` creates the one `Queue` and no rule can modify state before `Queue` exists. The forms divide sharply on pre-start surface availability:
   - **Clause evaluation order in lookup drafts (`2a`, `2b`, `2c`, `2d`, `4`):** `Publishing`, `Consuming` and `Timekeeping` still offer `Publish`, `Pull` and `Tick()` pre-start (`docs/specs/pachinko.allium` lines 1323, 1361, 1480). A pre-start `Tick()` (`TickMovesTimeOn`) or `Publish` (`PublishIntoNewPocket`, etc.) evaluates `let queue = Queue{key: "default"}` to `null`, followed in the text by `requires: exists queue` and a later `let` reading `queue.latest` or `queue.next_position`. `allium-skill-reference/allium/language-reference.md` line 1023 makes a field read on a `null` binding an error, and `allium-skill-reference/allium/test-generation.md` line 132 leaves evaluation order across clauses undefined — the same limitation `docs/decisions/0025-caller-contract.md` lines 587–595 already records for lease lookup. Safe pre-start rejection therefore rests on top-to-bottom clause evaluation rather than a language guarantee. (For the three temporal triggers, the narrower analysis holds for a fresh deployment: no `Lease`, `SupersededRecord` or `DeadLetter` exists before gated rules create one, and `2b`, `2c`, `2d`, `2e`, `4`, `5a`, `5b` additionally remove the nullable lookup from their `when:` expressions via `Pocket.queue`.)
   - **Pre-start `Pull` clashes with `ConsumerIdAcceptedOnFirstUse` across `2a`–`2e` and `4`:** Even under top-to-bottom evaluation, in `2a`, `2b`, `2c`, `2d` and `4` a pre-start `Pull` is offered by `Consuming` and rejected (`exists queue` fails). In `2e`, `Pull` remains offered, and on empty `Queues` neither `Pull` rule body executes (including `PullFindsNoPocket`'s `NoPocketAvailable`), leaving that first pull with no accepted outcome. Both routes clash with the unqualified wording of `@guarantee ConsumerIdAcceptedOnFirstUse` (`docs/specs/pachinko.allium` lines 1386–1389: "a pull is accepted from an id the first time it is sent"). Moreover, `docs/decisions/0025-caller-contract.md` line 539 assigns readiness refusals to the transport rather than the specification, so no specification refusal exists to name a pre-start rejection.
   - **Operational surfaces scoped by `context queue: Queue` (`5a`, `5b`, exit `0`/`0`):** Adding `context queue: Queue` (`language-reference.md:1782`, absent when no `Queue` matches) to `Publishing`, `Consuming` and `Timekeeping` and passing `queue` as a trigger parameter (`Publish(queue, ...)`, `Pull(queue, party.id, limit)`, `Ack`/`Nack`/`Renew`/`Release` with `queue`, `Tick(queue)`, and `PocketTouched(queue, pocket_key)`) removes every null lookup, removes every `exists queue` guard, and withholds all operational surfaces until a `Queue` exists — keeping pre-start readiness with the transport (decision `0025:539`) and scoping `ConsumerIdAcceptedOnFirstUse` cleanly to a started deployment.

4. **Reconciling `given`-removed clock and invariant edits with Stop 1 (`B3`).**
   The Stop 1 ruling (`"A. Floor, no clock read (Recommended)"`, 2026-12-10) stated that `Queue.latest`'s initial value (`earliest_timestamp()`) requires no change to any clock rule, latest-time invariant, or `Snapshot` type. That holds strictly in `form-1a`–`1g` and `form-3`. By contrast, every `given`-removed form (`2a`, `2b`, `2c`, `2d`, `2e`, `4`, `5a`, `5b`) **does** structurally edit the four clock rules (`TickMovesTimeOn` plus all three temporal triggers `LeaseLapses`, `SupersededRecordDecays` and `DeadLetterDecays`) and wraps all five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`) in `for q in Queues:`.
   - The clock arithmetic (`max(now, queue.latest)`), lapse/decay order, and Rust/double `Snapshot.latest` types are preserved untouched.
   - However, **the invariant scope changes** (`language-reference.md` line 1369): universal quantification over an empty `Queues` collection is vacuously true, so when `Queues` is empty, `GrantedNotAfterLatest` (for example) makes no assertion even if a `Lease` were present in an arbitrary hand-built state (whereas in reachable traces no `Lease` or shed entry can exist before `Queue` exists). Adopting any `given`-removed form therefore requires the maintainer to accept these structural clock-rule and latest-time-invariant rewrites alongside Stop 1's floor ruling.

5. **Second-start policy as an independent axis (`S1`, `N1`, Nit 1).**
   Whether and how a second start is modelled is orthogonal to `given`-kept vs `given`-removed. In the existing implementations, no second-start call exists on an already-started queue: Rust constructs a queue once via `Queue::new` (`crates/libpachinko/src/queue.rs:145`); the service validates flags in `ServeConfig::parse` (`crates/pachinko/src/config.rs:119`) and constructs the queue once in `serve` -> `service_queue` -> `Queue::new` (`crates/pachinko/src/serve.rs:184`, `N1`); the Python double constructs a queue once via `Queue(...)`; Quint runs `init` once; Non-goals exclude restart (`tickets/T47-start-rule-and-config-bounds.md:280`); and decision 0025 names no `AlreadyStarted` refusal. Only `1g` and `2d` carry exactly the five ruled config `requires:`; every other draft adds a sixth `requires:` that introduces a refusal for a valid repeat attempt wherever that attempt is offered and the guard applies. Four distinct second-start policies exist:
   - **No second-start guard (five config `requires:` only; deployment boundary invokes `Start` once):** verified in `form-1g` (`248`, `+9`: `rule-failure.StartDeployment.1`..`.5` map 1-to-1 to the five config bounds), and applies equally to a `given`-removed shape if the boundary invokes `Start` once. However, with unconditional `provides: Start()`, nothing inside the rule prevents a second `Queue.created(...)` (which on a keyed `given`-removed form would create a duplicate `Queue{key: "default"}`).
   - **Collection-emptiness guard (`requires: Queues.count = 0`):** verified in `1a`, `1c`, `1d`, `1e`, `1f`, `2e`, `3`, `5a`, `5b` (note `1b` uses `not exists queue`, not `Queues.count = 0`). Rejects a second start once `Queues` is non-empty (cleanly on `given`-removed `2e`, `5a`, `5b`; unestablished on `given`-kept `1a`, `1c`, `1d`, `1e`, `1f` per `B1`; always false on `3`), adding a sixth `rule-failure` obligation (`.1`) that constructor APIs cannot invoke on an existing queue and decision 0025 does not name.
   - **Keyed-absence guard (`requires: not exists Queue{key: "default"}`):** verified in `2a`, `2b`, `2c`, `4` (and `1b` tests `not exists queue` on `given`). Unambiguously prevents a second creation on a `given`-removed shape from an empty state, at the cost of an artificial `Queue.key` field and the same unnamed sixth `rule-failure` obligation.
   - **Pre-start availability (`provides: Start() when Queues.count = 0`, or a pre-start deployment context):** tested in `form-2d` (exit `0`/`0`, `266` obligations, `+27`, with five `requires:` on `StartDeployment`). `2d` places `when Queues.count = 0` on `surface Deployment`, which has neither a party (`facing`) nor a `context` binding. Validation rule 33 (`language-reference.md:1976`) requires `when` fields reachable from party or context bindings. Although the pinned Allium 3.6.1 checker accepted `2d` without diagnostic, **the language reference does not establish that guard's reachability**, so `2d`'s availability behaviour is not established by the reference.
   - Note that a singleton invariant (`Queues.count <= 1`) alone asserts a state property (`language-reference.md` line 1386) and supplies no rejection behaviour. This axis is put independently in Step 3.

6. **`Start()` vs `Start(candidate)` / optional parameters and config-invariant scope (`S2`).**
   - **`Start()` reading module `config` with unconditional config invariants (`1a`–`1d`, `1f`, `1g`, `2a`–`2e`, `3`):** directly exercises the five `config` defaults (`S001`, `S002`), but leaves the five retained config invariants unconditional over `config.*`: if an invalid candidate occupies `config` (e.g. `config.max_pull_batch = 0`), `PullBatchPositive` is falsified both before and after the refused `Start()` no-op.
   - **`Start()` reading module `config` with started-queue-scoped config invariants (`form-5a`, verified exit `0`/`0`, `249` obligations, `+10, -0`):** keeps module `config` directly wired to every rule (`S001`/`S002`) while scoping the five top-level invariants as `Queues.count > 0 implies config.<bound>`, so they hold vacuously before start and after a refused `Start()` and hold whenever a `Queue` exists.
   - **`Start(lease_ttl?, ..., dead_letter_ttl?)` with `??` fallback (`form-5b`, verified exit `0`/`0`, `249` obligations, `+10, -0`):** passes candidate values as optional trigger parameters, resolves each against `config.*` via `??` (`language-reference.md:755, 996`), validates the resolved values, stores all five non-optional on `Queue`, routes all rule reads and `Pocket.ExpiriesWithinLimit` through `queue.<field>`, and quantifies the five config invariants over `for q in Queues: q.<field>`. Both grounds `config` defaults (`S001`/`S002`) and avoids `DeploymentConfig`.
   - **`Start(candidate)` carrying `value DeploymentConfig` (`form-4`, verified exit `0`/`0`, `269` obligations, `+30`):** validates `candidate`'s five fields and stores `settings: candidate` on `Queue`; every operational rule and `Pocket.ExpiriesWithinLimit` read `queue.settings.*`, and the five invariants quantify over `for q in Queues: q.settings.<bound>` (vacuous only while `Queues` is empty; still checked on a running queue after a rejected repeat). However, in `form-4` as drafted, the five module `config { ... }` defaults no longer feed startup or operation, leaving `S001` and `S002`'s "defaults apply" behaviour (`docs/reference/testing.md:208-209`) unaccounted for.
   - **Keeping vs removing the five config invariants (`1a` vs `1e`, `249` vs `244`):** Both exit `0`/`0`. If the five invariants are removed (`1e`), the five `invariant.<ConfigBound>` obligations drop (40 -> 35 invariants). Note on tests (`S2`): removing the five invariants does **not** mean blindly retagging every `// obligation: invariant.<ConfigBound>` test onto `rule-failure.StartDeployment.<n>`. `crates/libpachinko/tests/queue/invariants.rs:78` (`check_config`) checks valid snapshots and TTL effects during the invariant walk, not a failed start; relabelling it as `rule-failure.StartDeployment.<n>` would misstate its coverage. Furthermore, `S005` (`crates/libpachinko/src/config.rs:43-62`) exercises compile-time exclusion (`compile_fail,E0600`) and invokes no `Start`, so its adequacy stays open at Step 3 (only `S003` and `S004` invoke runtime checking today).

7. **Surfaces, `facing`, and the `form-1c` / `form-1f` results (`S3`, `S4`, Nit 1, Nit 2).**
   - **`surface Deployment` with no `facing` (`1a`, `1b`, `1d`, `1e`, `1g`, `2a`–`2e`, `3`, `4`, `5a`, `5b`):** directly satisfies decision 0025 consequence 5. `facing` is optional (`language-reference.md` line 1777), and `@guarantee StartRefusals` names `ConfigRefused`, states no `Queue` is created, and lists all five broken bounds in the prescribed order (`ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`).
   - **No surface (`form-1c`, exit `1`/`1`):** settles the ticket's unverified claim for the tested local `Start` trigger with no providing surface and no emitting rule. Both `just check-specs` (`info: allium.rule.unreachableTrigger: Rule 'StartDeployment' listens for trigger 'Start' but no local surface provides or rule emits it.`) and `just analyse-specs` (`unreachable_trigger: Trigger 'Start' is not provided by any surface [?]`) fail. Because analyser **findings cannot be waived** (`docs/how-to/work-with-the-specs.md` lines 219–226), this establishes that the tested unprovided, unemitted local `Start` fails the repository gate (validation rule 30, `language-reference.md:1973`, constrains triggers that *appear* in `provides`, while the chaining section, `language-reference.md:805`, explains rule emissions). Leaving `Start()` off every surface also leaves `ConfigRefused` without a surface, which `docs/decisions/0025-caller-contract.md` line 1522 and line 1873 leave unresolved and list under "What would reopen this".
   - **`facing operator: Operator` (`form-1f`, exit `1`/`1`):** demonstrated two concrete problems with that draft's declaration: `warning: allium.externalEntity.missingSourceHint` on `external entity Operator {}` ("no obvious governing specification import in this module") and `warning: allium.surface.unusedBinding` on `operator` ("not used in the surface body"). Narrowly stated (`S4`, Nit 2): `language-reference.md` lines 1740 and 1971 permit `facing` to reference a declared `actor` or a valid entity type (internal, external, or imported) and permit using that binding in surface clauses that accept expressions or bindings (such as `context`, `let`, `exposes`, `provides`, or `related`; clauses such as `contracts` and `timeout` have their own grammar, `language-reference.md:1779`). Waiving `missingSourceHint` for a second ungoverned external party would require its own maintainer ruling (`docs/how-to/work-with-the-specs.md` line 229).

8. **First position (`0` vs unspecified) across forms (`S5`, `S6`).**
   - Two paired trials tested both `next_position: 0` and `next_position: initial_position()` (zero-argument black box): `1a`/`1d` (`given`-kept: both `249`, `+10`) and `2b`/`2c` (`given`-removed keyed lookup: both `267`, `+28`, with identical startup-related additions `+10`). All four pass `check-specs` and `analyse-specs` exit `0`.
   - The remaining drafts (`1b`, `1c`, `1e`, `1f`, `1g`, `2a`, `2d`, `2e`, `3`, `4`, `5a`, `5b`) demonstrated only `next_position: 0`; `initial_position()` was not re-run empirically on `2d`, `2e`, `4`, `5a`, or `5b`.
   - Two other unspecified spellings were considered and not adopted: omitting `next_position:` from `Queue.created(...)` relies on a checker blind spot noted in decision 0025 line 273 rather than language-reference validity; passing `first_position` as a trigger parameter turns an implementation choice into a caller input.

9. **Rule-level `for queue in Queues:` (`form-2e`), `default Queue` (`form-3`), and other options (`S5`).**
   - **Rule-level `for queue in Queues:` (`form-2e`, exit `0`/`0`, `244` obligations, `+10, -5`):**
     - *Semantic benefit:* avoids an artificial `Queue.key`, avoids null lookup, and avoids `B2`'s clause-evaluation-order dependence on `Tick` and `Publish`.
     - *Semantic cost:* on empty `Queues`, `for` executes zero bodies silently with no caller-facing rejection — leaving a first pre-start `Pull` with no accepted outcome, clashing with `ConsumerIdAcceptedOnFirstUse` (`B2`) — and cannot bind `queue` inside the three earlier temporal `when:` clauses (still needing `Pocket.queue`).
     - *Test-planning / coverage cost (not a semantic elimination reason):* Allium 3.6.1's planner drops five existing `when-set` obligations and changes trigger metadata on nine surviving entries:
       - `ReviveIdlePocket` and `ReviveParkedPocket` still assign `Pocket.position`, and `ReleaseIdlesEmptyPocket` and `ReleaseRequeuesPocket` still assign `Lease.ended_at`; those four transition-specific `when-set` checks disappear from the generated plan while the specification requirements remain.
       - `PullClaimsFrontPocket` moves `Pocket` from `queued` to `leased`, both inside `Pocket.position`'s presence set (`when status = queued | leased`), where `language-reference.md:417` requires no assignment; the base plan's entry assumed an unknown source state and asked for an assignment the reference does not require.
       - Nine surviving `rule-success` / `rule-failure` entries for `HoldRecord`, `ReviveIdlePocket`, and `ReviveParkedPocket` change their trigger metadata from `chained` to `external` even though `Handed` and `PocketTouched` are still emitted by their parent rules; a generator following that metadata could choose the wrong entry point.
   - **`form-3-default-queue` (`default Queue queue`, exit `0`/`0`, `249` obligations):** `language-reference.md` line 1557 states `default` instances "exist unconditionally" without requiring creation by any rule. That contradicts the 2026-11-24 ruling ("the rule creates the Queue"), makes `Queues.count = 0` false on the first start (or creates a second `Queue` without the guard), and allows `Tick`, `Publish` and `Pull` to run even if `Start()` never ran or was refused.
   - **`Queues.first`:** validation rule 58 (`language-reference.md` line 2013) makes `.first` on unordered `Set` a warning today (which this repository's zero-warning gate rejects) and a hard error in the next version.
   - **Black-box selector (`the_queue(Queues)`):** `language-reference.md` line 1251 imposes no requirement to repeat `Queues.count = 1` in every rule; its trade-off is introducing an opaque selector whose behaviour on empty `Queues` is prose-only.
   - **Trigger parameters (`Publish(queue, ...)`, etc.):** tested completely in `form-5a` and `form-5b` (paired with `context queue: Queue` on surfaces, `Pocket.queue` for temporal rules, and `for q in Queues:` for top-level invariants).
   - **Status-only transition on a pre-created `Queue` (no `Queue.created`):** violates the 2026-11-24 ruling ("the rule creates the Queue").
   - **Putting `Start()` on an existing surface (`Publishing`, `Consuming`, `Timekeeping`):** permitted by the language reference; a boundary-ownership choice rather than a language constraint.

10. **Verified obligation counts and `rule-failure` meaning shifts (`S6`).**
    - Base (`b75ddb0`): `239` obligations.
    - `1a`, `1b`, `1d`, `1f`, `3`, `5a`, `5b`: `249` (`+10, -0`: `rule-success.StartDeployment`, `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`..`.6`, `surface-actor.Deployment`, `surface-provides.Deployment`; zero existing obligations shifted or removed; note the planner emits `surface-actor.Deployment` even with no `facing`, and neither surface ID checks `@guarantee StartRefusals`).
    - `1g`: `248` (`+9, -0`, verified directly: same as `1a` with `rule-failure.StartDeployment.1`..`.5` only).
    - `1c`: `247` (`+8, -0`: no `Deployment` surface IDs; fails both gate recipes).
    - `1e`: `244` (`+10, -5`: removes the five `invariant.<ConfigBound>` IDs).
    - `2a`: `270` (`+31, -0`): 10 startup/surface IDs plus 21 `requires: exists queue` guards; existing failure IDs shift meanings on **18** rules, affecting **58** existing IDs (`TickMovesTimeOn.1`, `SupersededRecordDecays.1` and `DeadLetterDecays.1` are first failure obligations rather than shifts; e.g. S012's `PublishIntoNewPocket.1` shifts from "pocket already exists" to "missing queue" and the old condition becomes `.2`, while `HoldRecord.1` keeps its meaning).
    - `2b` and `2c`: `267` (`+28, -0`): 10 startup/surface IDs plus 18 `requires: exists queue` guards; existing failure IDs shift meanings on **17** rules, affecting **57** existing IDs (`TickMovesTimeOn.1` is a first failure obligation).
    - `2d`: `266` (`+27, -0`): 9 startup/surface IDs (five config `requires:` only) plus the same 18 `exists queue` guards (17 shifted rules, 57 shifted IDs).
    - `2e`: `244` (`+10, -5`): drops five existing `when-set` obligations and changes trigger metadata on nine surviving entries (`chained` -> `external`) as detailed in item 9.
    - `4`: `269` (`+30, -0`): `2b`'s `+28` plus `entity-fields.DeploymentConfig` and `value-equality.DeploymentConfig` (17 shifted rules, 57 shifted IDs).

##### Per-family summary: semantics, open points and costs

No shortlist is ranked here; each tested family is summarised by its semantics, open points, and costs:

- **`given`-kept (`1a`, `1b`, `1d`, `1e`, `1g`; with `1c` and `1f` failing the gate):**
  - *Semantics:* Keeps `given { queue: Queue }` and adds `StartDeployment` with `Queue.created(...)`. Leaves all 31 existing rules (including the four clock rules) untouched. `1a`, `1b`, `1d`, `1g` retain all 40 invariants (the five `config.*` invariants stay unconditional); `1e` deletes the five config invariants (`40 -> 35`).
  - *Open points:* How the first `Start()` creates and binds the `given` queue is **not established** by `language-reference.md` (`B1`): if `given` pre-exists, `Queues.count = 0` (`1a`, `1d`, `1e`) and `not exists queue` (`1b`) are both false on the first start; if absent, late binding of `given` is undefined (`1a`–`1g`). `PullFindsNoPocket` runs pre-start on empty collections (`B1`). Under `1g`, unconditional `provides: Start()` permits repeated starts (`S1`). Under `1a`/`1b`/`1d`/`1g`, invalid module `config` falsifies the unconditional `config.*` invariants before and after a refused start (`S2`).
  - *Costs:* Zero edits to existing rules, zero edits to clock rules or latest-time invariants (preserving Stop 1's recorded scope), zero shifted `rule-failure` IDs (`+9` or `+10` obligations; `-5` in `1e`).

- **`given`-removed with keyed lookup (`2a`, `2b`, `2c`, `2d`):**
  - *Semantics:* Starts from empty `Queues`; a valid first `Start()` creates `Queue{key: "default"}`; no rule mutates state before `Queue` exists. `2b`/`2c`/`2d` remove nullable lookups from temporal `when:` triggers via `Pocket.queue`. `2a`–`2c` reject a sequential second start via `requires: not exists Queue{key: "default"}` (6 `requires:`); `2d` moves repeat gating into `Start() when Queues.count = 0` (5 `requires:`).
  - *Open points:* Safe pre-start rejection of `Tick`/`Publish` rests on top-to-bottom clause evaluation (`B2`, `test-generation.md:132`). Pre-start `Pull` is offered and rejected, clashing with `ConsumerIdAcceptedOnFirstUse` while decision `0025:539` puts readiness refusals on the transport (`B2`). Structurally edits the four clock rules and quantifies the five latest-time invariants over `for q in Queues:` (`B3`, vacuous on empty `Queues`, crossing Stop 1's no-clock-edit scope). Retained module `config.*` invariants stay unconditional (`S2`). In `2d`, validation rule 33 (`language-reference.md:1976`) does not establish `when Queues.count = 0` on a surface with neither `facing` nor `context` (`S1`).
  - *Costs:* Adds artificial `Queue.key: String` (and `Pocket.queue: Queue` in `2b`–`2d`), edits 21 rules and 9 top-level invariants, shifts 58 existing IDs across 18 rules (`2a`) or 57 existing IDs across 17 rules (`2b`–`2d`), adds `+27` to `+31` obligations.

- **`given`-removed with rule-level `for queue in Queues:` (`2e`):**
  - *Semantics:* Starts from empty `Queues`; a valid first `Start()` creates `Queue` with no `Queue.key`; 18 non-temporal rules iterate `for queue in Queues:` and 3 temporal rules use `Pocket.queue`. Avoids `Queue.key`, null lookup, and `B2`'s clause-order dependence (`S5` semantic benefit).
  - *Open points:* On empty `Queues`, `for` executes zero bodies silently with no caller-facing rejection, leaving a first pre-start `Pull` with no accepted outcome and clashing with `ConsumerIdAcceptedOnFirstUse` (`B2`/`S5` semantic cost). Crosses Stop 1's no-clock-edit scope (`B3`). Retained module `config.*` invariants stay unconditional (`S2`).
  - *Costs:* Adds `Pocket.queue: Queue`, edits 21 rules and 9 invariants. Test-planning cost (`S5`): Allium 3.6.1 drops 5 `when-set` obligations (4 transition-specific checks still required by spec disappear; 1 intra-presence pull move) and reclassifies 9 surviving `HoldRecord`/revival entries from `chained` to `external`.

- **`given`-removed with `Start(candidate)` and `Queue.settings` (`4`):**
  - *Semantics:* Starts from empty `Queues`; `Start(candidate)` validates `value DeploymentConfig`, creates `Queue{key: "default", settings: candidate, ...}`, and routes all operational config reads (including `Pocket.ExpiriesWithinLimit`) through `queue.settings.*`. Quantifies the five config invariants over `for q in Queues: q.settings.<bound>`, so they are vacuous only while `Queues` is empty and still check an already-started queue after a rejected repeat (`S2`).
  - *Open points:* Module `config { ... }` defaults no longer feed startup or operation in this draft, leaving `S001` and `S002`'s "defaults apply" behaviour unaccounted for unless startup explicitly wires them (`S2`). Shares `2b`'s pre-start `Tick`/`Publish` clause-order caveat, pre-start `Pull` clash with `ConsumerIdAcceptedOnFirstUse` (`B2`), and Stop 1 clock/latest-time-invariant edits (`B3`).
  - *Costs:* Adds `value DeploymentConfig`, `Queue.key`, `Queue.settings`, and `Pocket.queue`; edits 27 rules, `Pocket.ExpiriesWithinLimit`, and 14 top-level invariants; shifts 57 existing IDs across 17 rules (`+30` obligations).

- **`given`-removed with `context queue: Queue` on operational surfaces (`5a`, `5b`):**
  - *Semantics:* Starts from empty `Queues`; `Publishing`, `Consuming`, and `Timekeeping` gain `context queue: Queue` (`language-reference.md:1782`, absent until a `Queue` exists) and pass `queue` as a trigger parameter into every operational rule (and `PocketTouched`), with temporal rules reaching `queue` via `Pocket.queue`. Eliminates `Queue.key`, null lookups, `exists queue` guards, clause-order dependence, and the pre-start `Pull` clash (`ConsumerIdAcceptedOnFirstUse` holds for a started deployment; readiness stays the transport's). `5a` checks module `config` in `Start()` and scopes the five config invariants as `Queues.count > 0 implies config.<bound>`; `5b` passes optional parameters into `Start(...)` resolved via `??` against `config.*`, stores them non-optional on `Queue`, and quantifies the five config invariants over `for q in Queues: q.<field>`.
  - *Open points:* Rebinds the four clock rules and quantifies the five latest-time invariants over `for q in Queues:` (`B3`, requiring maintainer authorisation alongside Stop 1's floor ruling; clock arithmetic and lapse/decay order unchanged).
  - *Costs:* Adds `Pocket.queue: Queue` (plus five config fields on `Queue` in `5b`), edits 21 rules (`5a`) or 27 rules + `Pocket.ExpiriesWithinLimit` (`5b`), 14 top-level invariants, and 3 operational surfaces; **0 shifted obligation IDs** (`249`, `+10, -0`).

- **`default Queue` (`3`):**
  - *Semantics:* Replaces `given` with `default Queue queue`.
  - *Open points:* Contradicts the 2026-11-24 ruling ("the rule creates the Queue") because `default` instances exist unconditionally (`language-reference.md:1557`), making `Queues.count = 0` false on first start and permitting operational rules to run without `Start()`.
  - *Costs:* Zero edits to existing rules or invariants (`+10` obligations).

### Step 3: the maintainer's answers

Before the maintainer dialog, two outside reads (Codex Sol and Neon) converged on the `context queue: Queue` + trigger-parameter `queue` shape tested in `form-5a-context-queue-config` and `form-5b-context-queue-optional-params` (run at `059eb82`, recorded at `e591afc`). The STOP 2 dialog was put to the maintainer on `2026-12-11` with Q5 folded into Q3 and options reflecting the Form 5 drafts. Every answer was the recommended option.

Notes on points already settled or moot before the dialog:

- **Step 3 point 6 (one refusal naming every broken bound vs first broken bound):** Already settled by T43 (`docs/decisions/0025-caller-contract.md`, open point 8, 2026-12-07): `ConfigRefused` lists every bound the config breaks in the module's declared order (`ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`). Only the Rust `ConfigError` public-API shape (decision 0025 lines 660–663) was put (Q8).
- **Step 3 point 7 (the double's base):** Moot — `double/` is present on base `quint-spec` at `6778e9b`, so `double/` updates in this ticket.
- **Stop 1 (first value of `Queue.latest`):** Settled `2026-12-10` (`"A. Floor, no clock read (Recommended)"`). Its zero-argument black-box name was put in Q9, and the rebinding of clock rules and latest-time invariants (`B3`) was put under Q3.

#### Questions put and maintainer's answers (2026-12-11)

- **Q3 (incorporating Q5) — Shape of the start rule, fate of `given`, pre-start actions, and `ConsumerIdAcceptedOnFirstUse`:**
  - *Options put:* `5a: context queue, module config` (Recommended); `5b: context queue, optional Start parameters with ??`; `4: Start(candidate) with DeploymentConfig and Queue.settings`; `1g: given kept with five guards`. (Q5 — what an action before start does — was folded into Q3.)
  - *Answer (maintainer, 2026-12-11):* `"5a: context queue, module config"` — drop `given`; `Publishing`, `Consuming`, and `Timekeeping` gain `context queue: Queue` and pass `queue` into every trigger; temporal rules reach `queue` via `Pocket.queue`; `Start()` checks the five bounds on module `config`; the rebinding of the clock rules and latest-time invariants is authorised by this answer, with clock arithmetic and lapse/decay order kept. This also settles Q5: no operational surface exists before start, pre-start readiness stays the transport's (decision `0025:539`), and `ConsumerIdAcceptedOnFirstUse` holds for a started deployment.
- **Q4 — Second-start policy:**
  - *Options put:* `A. requires Queues.count = 0` (Recommended); `B. Five bounds only`; `C. Start offered only pre-start via a deployment context`.
  - *Answer (maintainer, 2026-12-11):* `"A. requires Queues.count = 0"` — first, ahead of the five config bounds, structural with no named refusal; `@guarantee StartRefusals` says `Start` is a one-time boundary event.
- **Q7 — The five config invariants:**
  - *Options put:* `A. Keep, scoped to a started queue` (`Queues.count > 0 implies config.<bound>`, 40 invariants) (Recommended); `B. Remove the five invariants` (35 invariants).
  - *Answer (maintainer, 2026-12-11):* `"A. Keep, scoped to a started queue"` (`Queues.count > 0 implies config.<bound>`; 40 invariants).
- **Q1a — First position (`Queue.next_position`):**
  - *Options put:* `A. 0` (Recommended); `B. Unspecified (initial_position()), rewrite six rows to relative order/steps`; `C. Unspecified (initial_position()), keep six rows labelled impl-choice`.
  - *Answer (maintainer, 2026-12-11):* `"A. 0"`.
- **Q1b — Where the WAL and recovery note goes:**
  - *Options put:* `A. Comment on the start rule` (Recommended); `B. Header Excludes line`; `C. Nowhere in the spec`.
  - *Answer (maintainer, 2026-12-11):* `"A. Comment on the start rule"` — `0` is the fresh-start value; restoring the counter and `last_lease_id` on recovery is for the log/recovery ticket; the header `Excludes` line stays unchanged.
  - *Addendum (maintainer, 2026-12-11):* `"related to the write-ahead log, in that future, we will want leases to be durable and survive restarts, as well as other information."` Recorded in the comment on `StartDeployment` beside `next_position: 0`: a future write-ahead log is meant to make leases, and other state, durable across a restart; nothing here builds it (Non-goals unchanged).
- **Q2 — S005 and compile-time refusal of negative TTLs and negative limits:**
  - *Options put:* `A. By type in library, ConfigRefused in CLI` (Recommended); `B. By type in both library and service`; `C. Runtime ConfigRefused in both library and service`.
  - *Answer (maintainer, 2026-12-11):* `"A. By type in library, ConfigRefused in CLI"` — `libpachinko` keeps `Duration` and `u32`; the `pachinko` service parses the five specification flags signed so well-formed negatives produce `invalid configuration` (`ConfigRefused`) naming every broken bound in module order while malformed inputs stay `usage`; S005 is owned by the `compile_fail` doctest on `Config` plus a service test.
- **Q8 — Rust `ConfigError` public-API shape:**
  - *Options put:* `A. ConfigRefused(opaque report)` (Recommended); `B. ConfigRefused(Vec<ConfigBound>)` / minimal runtime variants; `C. Keep single-bound variants plus multi-bound variant`.
  - *Answer (maintainer, 2026-12-11):* `"A. ConfigRefused(opaque report)"` — `ConfigError::ConfigRefused(ConfigViolations)`, with `#[non_exhaustive]` payload (`ConfigViolations`), private fixed five-slot storage keeping `Copy` and `const fn check`, and `bounds(&self) -> &[ConfigBound]`; `#[non_exhaustive] pub enum ConfigBound` with all five bounds in module order; library and CLI share one checked construction path.
- **Q6 — Who starts a deployment (surface and `facing`):**
  - *Options put:* `A. surface Deployment, no facing` with `@guarantee StartRefusals` (Recommended); `B. surface Deployment facing Operator`; `C. Place Start on an existing surface`.
  - *Answer (maintainer, 2026-12-11):* `"A. surface Deployment, no facing"` with `@guarantee StartRefusals`.
- **Q10 — Whether the start rule answers anything:**
  - *Options put:* `A. Nothing` (Recommended); `B. Emits a Started() / DeploymentStarted() trigger`.
  - *Answer (maintainer, 2026-12-11):* `"A. Nothing"`.
- **Q9 — Black-box name for `Queue.latest`'s initial floor:**
  - *Options put:* `A. earliest_timestamp()` (Recommended); `B. timestamp_floor()` / `time_floor()`; `C. epoch()`.
  - *Answer (maintainer, 2026-12-11):* `"A. earliest_timestamp()"`.

### Steps 4 to 8: the specification, the tests, the code, the double, the notes

#### Step 4: the specification

Landed `form-5a` with every Step 3 answer in `docs/specs/pachinko.allium`:

- Updated header `-- Includes` to name `Queue` and `deployment start and configuration bounds`; left `-- Excludes` unchanged (Q1b).
- Updated `-- Vocabulary` `Latest time` to state the floor before any clock reading (Stop 1).
- Removed `given { queue: Queue }` (Q3); updated `entity Queue`'s comment (`next_position` 0, `latest` `earliest_timestamp()`, `last_lease_id` 0); added `queue: Queue` to `entity Pocket` and set it in `PublishIntoNewPocket` (Q3).
- Added `rule StartDeployment` (`when: Start()`, structural `requires: Queues.count = 0` first ahead of the five config bounds in declared order admitting `1` and `0.seconds`, creating `Queue(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)` and answering nothing) with the Stop 1 floor comment and the Q1b fresh-start/recovery comment including the 2026-12-11 durability addendum for leases and other state across restarts (Q1a, Q1b, Q3, Q4, Q9, Q10).
- Added `surface Deployment` (no `facing`, `provides: Start()`, `@guarantee StartRefusals` stating `Start` is a one-time boundary event, `Queues.count = 0` is structural with no named refusal, `ConfigRefused` lists every broken bound in module order and creates no `Queue`, and a successful start answers nothing) (Q4, Q6, Q10).
- Added `context queue: Queue` to `Publishing`, `Consuming` and `Timekeeping`, passing `queue` into `Publish`, `Pull`, `Ack`, `Nack`, `Renew`, `Release`, `Tick` and chained `PocketTouched`, and scoped `@guarantee ConsumerIdAcceptedOnFirstUse` to a started deployment (Q3, Q5).
- Rebound the three temporal rules (`LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`) through `Pocket.queue` (preserving clock arithmetic and lapse/decay order) and quantified the nine queue-reading top-level invariants over `for q in Queues:` (Q3).
- Kept the five config invariants (40 invariants total), reworded their comments to name `StartDeployment`, and scoped each as `Queues.count > 0 implies config.<bound>` (Q7).

Manager's run, at `822e651`:

- `just check-specs`: exit 0; `diagnostics: []`, `findings: []`.
- `just analyse-specs`: exit 0; `diagnostics: []`, `findings: []`. No analyser warning to quote.
- `just plan-spec pachinko`: exit 0; `diagnostics` 0; 249 obligations against the base's 239 (+10, -0), the same set as `form-5a-context-queue-config`.
  - Added: `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1` to `.6` (`.1` is `Queues.count = 0`, `.2` to `.6` the five bounds in module order), `rule-success.StartDeployment`, `surface-actor.Deployment`, `surface-provides.Deployment`.
  - Removed: none.

Step-4 review fixes applied at `a9b6789` (comment-only edits to `docs/specs/pachinko.allium`):

- `T47-4-01`: qualified the Clock section comments (`docs/specs/pachinko.allium:399-408`) to distinguish an existing `Queue` (where a rule reading no clock leaves `queue.latest` alone) from `StartDeployment` (which initializes `latest` to `earliest_timestamp()` with no clock read and no `at` timestamp), and scoped "An outcome has one time" to "Every clocked outcome has one time".
- `T47-4-02`: added the initial `0` case ("or 0 immediately after a fresh start before any lease has been granted") to `Queue.last_lease_id`'s field comment (`docs/specs/pachinko.allium:126-129`).
- Re-check after comment fixes: the manager's `just check` at `b1ffe3f` ran `just check-specs` and `just analyse-specs` (each exit 0, `diagnostics: []`, `findings: []`); `just plan-spec pachinko` at `a1cc099`: exit 0, `diagnostics` 0, 249 obligations, unchanged.

#### Step 5: the tests, red first

Read the scenario catalog in `docs/reference/testing.md`: `S107` is the last scenario (105 scenarios total, with `S009` and `S010` retired). Next free ids: `S108` and `S109`. Every added obligation from `just plan-spec pachinko` at `822e651` (10 added ids plus `@guarantee StartRefusals`) maps as follows:

- `S003` (`crates/libpachinko/tests/queue/identity.rs`, `a_zero_expiry_limit_is_refused`): `invariant.ExpiryLimitPositive`, `rule-failure.StartDeployment.2`, `guarantee.StartRefusals`. Updated to assert a one-element `ConfigError::ConfigRefused` report (`[ConfigBound::ExpiryLimitPositive]`) and boundary `1`. Red before Step 6 (compile failure below).
- `S004` (`crates/libpachinko/tests/queue/identity.rs`, `a_zero_pull_batch_is_refused`): `invariant.PullBatchPositive`, `rule-failure.StartDeployment.3`, `guarantee.StartRefusals`. Updated to assert a one-element `ConfigError::ConfigRefused` report (`[ConfigBound::PullBatchPositive]`) and boundary `1`. Red before Step 6 (compile failure below).
- `S005` (per Q2 ruling, by type in library and `ConfigRefused` in CLI):
  - Library half (`crates/libpachinko/src/config.rs`, three `compile_fail,E0600` doctests on `Config`, carrying `// scenario: S005`, `invariant.*TtlNonNegative`, and `rule-failure.StartDeployment.4` to `.6`): cannot be red against `a9b6789` because `Duration` and `u32` already exclude negatives by type.
  - Service half (`crates/pachinko/tests/binary.rs`, `negative_ttls_and_bad_limits_are_refused_as_invalid_configuration`, plus `crates/pachinko/src/config.rs` unit tests): `rule-failure.StartDeployment.2` to `.6`, `guarantee.StartRefusals`. Red at runtime against `a9b6789` (quoted below).
- `S108` (`crates/libpachinko/tests/queue/identity.rs`, `a_start_at_the_bounds_creates_the_queue_without_reading_the_clock`): `rule-success.StartDeployment`, `rule-entity-creation.StartDeployment.1`, `surface-actor.Deployment`, `surface-provides.Deployment`. Tests all five boundary values (`1`, `1`, `0`, `0`, `0`), initial `next_position = 0`, `latest = Timestamp::from_millis(0)` with `0` clock reads on a clock starting at `T0 > 0`, and `last_lease_id = 0`. Cannot be red against `a9b6789` because `Queue::new` already initializes those fields without calling `clock.now()` and already admits the five boundary values (confirmed green against `a9b6789`, exit `0`).
- `S109` (`crates/libpachinko/tests/queue/identity.rs`, `a_config_breaking_several_bounds_lists_every_broken_bound_in_order`, plus `crates/pachinko/tests/binary.rs`, `several_broken_config_flags_list_every_broken_bound_in_declared_order`, and `crates/pachinko/src/config.rs` unit tests): `guarantee.StartRefusals`, `rule-failure.StartDeployment.2` to `.6`. Red against `a9b6789` in both library (compile failure) and service binary (runtime failure, quoted below).
- `rule-failure.StartDeployment.1` (`Queues.count = 0`): structural singleton guard enforced by Rust's constructor boundary (`Queue::new` creates a fresh `Queue` once and `Queue` exposes no restart or second-start method); cannot be red. Documented and tagged in `crates/libpachinko/tests/queue/invariants.rs`.
- Regression guard `malformed_or_overflowing_spec_flags_stay_usage_errors` in `crates/pachinko/tests/binary.rs`: already green against `a9b6789` (exit `0`), because malformed and overflowing flag values already returned `pachinko: usage:`.

Red-first runs against untouched production code at `a9b6789` (with only Step 5 tests modified in the working tree):

- `cargo test --package libpachinko --test queue --all-features --locked --offline a_start_at_the_bounds_creates_the_queue_without_reading_the_clock` (S108, before S003/S004/S109 edits): exit `0` (`1 passed; 0 failed`), confirming S108 cannot be red.
- `cargo test --package libpachinko --test queue --all-features --locked --offline -- identity::` (with S003, S004, S109 added): exit `101`:

```text
error[E0432]: unresolved imports `libpachinko::ConfigBound`, `libpachinko::ConfigBuilder`
  --> crates/libpachinko/tests/queue/identity.rs:12:13
   |
12 |     Config, ConfigBound, ConfigBuilder, ConfigError, HeldRecord, LeaseActionError, LeaseId,
   |             ^^^^^^^^^^^  ^^^^^^^^^^^^^ no `ConfigBuilder` in the root
   |             |
   |             no `ConfigBound` in the root

error[E0599]: no variant, associated function, or constant named `ConfigRefused` found for enum `ConfigError` in the current scope
  --> crates/libpachinko/tests/queue/identity.rs:54:22
...
error: could not compile `libpachinko` (test "queue") due to 6 previous errors
```

- `cargo test --package pachinko --test binary --all-features --locked --offline -- negative_ttls_and_bad_limits_are_refused_as_invalid_configuration several_broken_config_flags_list_every_broken_bound_in_declared_order`: exit `101`:

```text
running 2 tests
test several_broken_config_flags_list_every_broken_bound_in_declared_order ... FAILED
test negative_ttls_and_bad_limits_are_refused_as_invalid_configuration ... FAILED

failures:

---- several_broken_config_flags_list_every_broken_bound_in_declared_order stdout ----

thread 'several_broken_config_flags_list_every_broken_bound_in_declared_order' (36097) panicked at crates/pachinko/tests/binary.rs:148:9:
assertion `left == right` failed: ["--max-pull-batch", "0", "--lease-ttl-ms", "-1", "--max-consecutive-expiries", "-2"]
  left: "pachinko: usage: --lease-ttl-ms takes milliseconds, not \"-1\"\n"
 right: "pachinko: invalid configuration: the config breaks ExpiryLimitPositive, PullBatchPositive, LeaseTtlNonNegative\n"

---- negative_ttls_and_bad_limits_are_refused_as_invalid_configuration stdout ----

thread 'negative_ttls_and_bad_limits_are_refused_as_invalid_configuration' (36096) panicked at crates/pachinko/tests/binary.rs:99:9:
assertion `left == right` failed: ["--lease-ttl-ms", "-1"]
  left: "pachinko: usage: --lease-ttl-ms takes milliseconds, not \"-1\"\n"
 right: "pachinko: invalid configuration: the config breaks LeaseTtlNonNegative\n"

test result: FAILED. 0 passed; 2 failed; 0 ignored; 0 measured; 9 filtered out; finished in 0.01s
```

#### Step 6: the code

Implemented library first, then service, in one green workspace commit at `adfb663` (because removing `ConfigError::MaxConsecutiveExpiriesZero` and `ConfigError::MaxPullBatchZero` in `libpachinko` requires updating `pachinko` together to keep every commit building cleanly). `Queue` methods already bind `queue` as `&mut self` or `&self`, so no `Queue` method signature changed. `double/`, `quint/`, and Step 8 documentation/catalog files remain untouched.

Changes by `file:line` (following `.agents/skills/rust-change/SKILL.md`):

- `crates/libpachinko/src/error.rs:218-340`: added `#[non_exhaustive] pub enum ConfigBound` (all five bounds in declared module order with `Display`), `#[non_exhaustive] pub struct ConfigViolations` (private fixed five-slot storage `[ConfigBound; 5]` + `len: usize`, `Copy`, `const fn bounds(&self) -> &[ConfigBound]`, opaque `Debug` and comma-separated `Display`, `pub(crate)` constructor only), and single-variant `#[non_exhaustive] pub enum ConfigError::ConfigRefused(ConfigViolations)` (`"the config breaks {0}"`); added unit test `config_refused_formats_bounds_and_debug` asserting invariant 3 (`Clone + Copy + Debug + Send + Sync + 'static`), `Display`, and `Debug`. Implements `StartDeployment` and `@guarantee StartRefusals` (Q8).
- `crates/libpachinko/src/config.rs:1-378`: added `#[non_exhaustive] pub struct ConfigBuilder` (starting from `Config::DEFAULT`, private `u8` negative-bound bitmask, `const fn` field setters that clear negative markers for last-value-wins, `const fn negative(ConfigBound)`, and `const fn build(self) -> Result<Config, ConfigError>` calling `check_bounds`), updated `pub const fn Config::check(&self)` to route through `ConfigBuilder::from_config(self).build()` so library and CLI share one checked construction path and one declared bound-order table; updated `Config` docs and tagged `rule-failure.StartDeployment.4` to `.6` on the S005 `compile_fail,E0600` doctests; added unit tests covering `const` check, invariant 3, zero limits, and all-five negative markers cleared by boundary values. Implements `StartDeployment` and Q2/Q8.
- `crates/libpachinko/src/lib.rs:21,58-59,138-142`: updated crate-root table and prose; re-exported `ConfigBuilder`, `ConfigBound`, and `ConfigViolations` via `crate::` paths.
- `crates/libpachinko/src/queue.rs:118-153` and `crates/libpachinko/src/queue/inspect.rs:76-78`: updated doc comments for `StartDeployment`'s initial `next_position = 0`, `latest = 0` (`earliest_timestamp()`, no clock read), and `last_lease_id = 0`, and updated `Queue::new`'s doctest for `ConfigError::ConfigRefused`.
- `crates/libpachinko/tests/queue/identity.rs:21-224` and `crates/libpachinko/tests/queue/invariants.rs:17-23,459`: landed Step 5 tests `S003`, `S004`, `S108`, `S109`, and structural guard note/tag `rule-failure.StartDeployment.1`.
- `crates/pachinko/src/config.rs:108-457,470-792`: updated `ServeConfig::parse` to parse the five specification flags (`--lease-ttl-ms`, `--max-consecutive-expiries`, `--max-pull-batch`, `--superseded-ttl-ms`, `--dead-letter-ttl-ms`) as signed integers (`i128` plus `IntErrorKind::NegOverflow` via `signed_millis` / `signed_count`) into `libpachinko::ConfigBuilder` and finish with `queue.build()?`, so well-formed negatives (and zero limits) return `ServeError::Config(ConfigError::ConfigRefused(...))` listing every broken bound in declared order while malformed inputs and positive overflows past `u64::MAX` / `u32::MAX` stay `ServeError::Usage`; kept service-own flags unchanged; added unit tests for single/multi-bound refusals, `-0`, negative overflow, `u64::MAX`/`u32::MAX`, boundary values, and last-flag-wins. Implements Q2/Q8.
- `crates/pachinko/src/error.rs:29-36,114-131`: updated `ServeError::Config` doctest and unit test `a_config_refusal_names_every_broken_bound`.
- `crates/pachinko/tests/binary.rs:50-193,315-331`: added binary integration tests `negative_ttls_and_bad_limits_are_refused_as_invalid_configuration`, `several_broken_config_flags_list_every_broken_bound_in_declared_order`, `malformed_or_overflowing_spec_flags_stay_usage_errors`, and `serve::serve_starts_at_all_five_boundary_values`.

Local checks run at `adfb663` (sandbox has `cargo`/`rustc 1.99.1` and `sh`, no `just`, `pixi`, `cargo-nextest`, `cargo-llvm-cov`, `cargo-semver-checks`, `rustqual`, `cargo-hack`, or pinned `allium`):

- `cargo fmt --all --check`, `cargo fmt --manifest-path fuzz/Cargo.toml --check`, `cargo fmt --manifest-path loadgen/Cargo.toml --check`: exit `0`.
- `cargo clippy --workspace --all-targets --all-features --locked --offline -- -D warnings`: exit `0`.
- `cargo test --workspace --all-features --locked --offline --quiet`: exit `0` (`libpachinko`: 44 unit, 138 `queue`, 1 `records_contract`, 120 doctests + 4 `compile_fail` doctests; `pachinko`: 84 unit, 15 `batch_publish`, 12 `binary`, 29 `http`, 26 doctests; 0 failed).
- `cargo test --doc -p libpachinko --locked --offline --quiet`: exit `0` (112 doctests + 4 `compile_fail` doctests; 0 failed).
- `cargo test --doc -p pachinko --locked --offline --quiet`: exit `0` (26 doctests; 0 failed).
- `RUSTDOCFLAGS="-D warnings --cfg docsrs" cargo doc --workspace --no-deps --all-features --locked --offline`: exit `0`.
- `sh scripts/check-effects.sh`: exit `0` (`effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs; the fixture trips every ban exactly once, and pachinko trips none.`).
- `git status --short`: empty, exit `0`.

Recipes not runnable in this sandbox (at `adfb663` + this hand-back commit):

- The manager ran them locally; `just test` and `just clippy` run inside `just coverage` and `just check`.

Manager's runs at `b1ffe3f` (steps 5 and 6 landed):

- `PATH="$HOME/.cargo/bin:$PATH" just check`: exit 0; last line `All checks passed and the worktree is unchanged.`; `git status --short` empty. It ran check-specs and analyse-specs (exit 0, no diagnostics or findings), clippy, test-doc, test-doc-default, coverage, doc, effects, metrics, features, check-quint among its recipes.
- `just coverage` (inside `just check`): TOTAL lines 99.04% (5331 lines, 51 missed); regions 98.36%; functions 99.25%.
- `just effects` (inside `just check`): "effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs; effects: the fixture trips every ban exactly once, and pachinko trips none."
- `just semver`: exit 0; "semver: libpachinko baseline 611a86e1bf72cd5db20a68d61ed6dab6efa42fcc" ... "Summary no semver update required". The baseline is the merge base with `main` (`611a86e`, T19's merge), which has no `crates/libpachinko/src/error.rs`, so this report does not measure T47's change. T47 replaces `ConfigError::MaxConsecutiveExpiriesZero` and `MaxPullBatchZero` with `ConfigError::ConfigRefused(ConfigViolations)`: a breaking change to a public enum, recorded in `CHANGELOG.md`.

#### Step 7: the double and the Quint model

##### The Python double

Landed at `7289b62`:

- `double/pachinko_double/config.py`: extracted `broken_bounds` (the five bounds in declared module order: `ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`) so `Config.__post_init__` and `start.START` share one check; updated the module docstring to cite `StartDeployment` and `StartRefusals`.
- `double/pachinko_double/refusals.py`: updated `ConfigRefused`'s docstring to cite `StartDeployment` and `StartRefusals`; kept the class name `ConfigRefused`, message `"the config breaks <bounds>"`, and `.invariants` tuple in declared order.
- `double/pachinko_double/start.py`: added the `Deployment start` rule module (`Start`, `DeploymentView`, `CreatedQueue`, `StartOutcome`) registering table `START` (`trigger="Start"`) in `rules.SPECIFICATION` with row `Rule("StartDeployment", _start_deployment_guard, _start_deployment)`: checks `Queues.count = 0` first and then the five config bounds, creates `Queue(next_position=0, latest=None, last_lease_id=0)` without reading the clock and answering nothing, refuses invalid configs with `ConfigRefused` naming every broken bound in declared order, and rejects `queues_count != 0` with `Defect` (structural guard, no named refusal per Q4).
- `double/pachinko_double/queue.py`: wired `Queue.__init__` to dispatch `Start()` through `start.START` (`StartDeployment`) and check invariants on the initial snapshot before storing state; leaves `next_position = 0`, `last_lease_id = 0`, and `latest = None` (`earliest_timestamp()`, zero clock reads). Public namespaces pinned by `double/tests/test_interface.py` (`8, 7, 11` names) are unchanged.
- `double/tests/test_config.py`: removed the `impl-choice (spec note N09)` comment on `S005` (reworded per Q2); checked negative limits as well as `0` on `S003`/`S004`, checked queue construction at boundary `0` on `S005`, added an all-five-bounds refusal assertion, and added `StartDeploymentTest` covering boundary start (`1, 1, 0, 0, 0`) with zero clock reads and zero lease-id draws, direct `START` creation, direct `START` bad-config refusal creating no queue, and direct `START` second-start rejection without a named refusal. (`S108` and `S109` scenario tags wait for Step 8 when `docs/reference/testing.md` adds those catalog rows, so `SCENARIO_COUNT = 105` stays green.)
- `double/tests/test_publish.py`: removed the six `impl-choice` comments citing `N04` or `N16` on `S011`, `S014`, `S016`, `S012`, `S015`, and `S022` (now ruled by `StartDeployment`'s `next_position: 0`, Q1a). Left the unrelated `impl-choice` comments on `double/tests/test_lease_end.py:249` (`N26`) and `double/tests/test_pull.py:478` (`N14`) untouched.
- `double/tests/test_coverage.py`: updated `RULE_COUNT = 32` (`test_the_specification_holds_32_rules`) and updated `SPEC_WHEN` to accept `<var>.pocket.queue.latest` in the three temporal rules (`LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`).
- `double/README.md`: added `start.py` to the section-to-module table and Rules diagram, and updated the two prose sentences citing `N09` and `N04`; walkthrough doctests (`double/tests/test_guide.py`) unchanged and passing. (`double/SPEC-NOTES.md` stays untouched for Step 8.)

Local checks at `7289b62`:

- `rg -c 'impl-choice' double/tests double/pachinko_double`: exit `0`; matches `double/tests/test_lease_end.py:1` (`N26`) and `double/tests/test_pull.py:1` (`N14`) only.
- `rg -n 'impl-choice \(spec note N(04|09|16)\)' double/tests double/pachinko_double`: exit `1` (zero matches).
- Local sanity run on sandbox Python 3.12 (`PACHINKO_DOUBLE_SUITE=recipe python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`): exit `0` (`Ran 311 tests in 1.060s`, `OK`). This is a Python 3.12 sanity run only; the pinned recipe requires Python 3.14 or newer.
- `just python-double` (manager, at `a1cc099`, Python 3.14 from pixi): exit 0, `Ran 311 tests in 0.791s`, `OK`.

##### Step 7 Stop (STOP 3): Quint `init`, `PullBatchPositive`, and `qm05-zero-pull-batch.patch`

Inspection of `quint/` at `7289b62` (no file under `quint/`, `docs/decisions/0022-quint-model-of-the-queue.md`, or `scripts/verify-quint.sh` has been edited):

- `quint/pachinko.qnt` models one of the five configuration constants, `const max_pull_batch: int` (line 56), set to `2` in `pachinko_walk` (line 1650). The other four (`max_consecutive_expiries`, `lease_ttl`, `superseded_ttl`, `dead_letter_ttl`) are not yet modelled (deferred to QM08/QM09 under "Not yet modelled"); per Step 7, T47 adds no config constant to the model.
- `quint/pachinko.qnt` also declares `const firstPosition: int` (line 61), set to `0` in `pachinko_walk` (line 1651), and `emptyDeployment` sets `next_position: firstPosition` (line 250) and `last_lease_id: 0` (line 251). `action init` (lines 258–264) requires no config bound.
- `val PullBatchPositive` (lines 690–691) is `max_pull_batch >= 1`. `val Canary` (line 1636) is `last == StepInit` (true in state 0, false after any step).
- `quint/mutants/qm05-zero-pull-batch.patch` sets `max_pull_batch = 0` in `pachinko_walk` (with `firstPosition = 0` on its trailing context line) and names `# instance: pachinko_walk` and `# property: PullBatchPositive`.
- `quint/verify.txt` sets `pachinko_walk max-steps=5` and `pachinko_walk pass-shards=10`. `quint/traces/` and `double/tests/test_replay.py` do not exist on this branch.
- Per Stop 2 Q7 (2026-12-11), all five config invariants stayed in `docs/specs/pachinko.allium`, scoped to a started deployment (`Queues.count > 0 implies config.<bound>`). Keeping them does not by itself save `qm05-zero-pull-batch.patch` if `init` requires `max_pull_batch >= 1` and leaves no start state; and because the spec's invariants are now started-state scoped, the model's `PullBatchPositive` may become started-state scoped too (Codex Sol suggested retargeting `qm05-zero-pull-batch.patch` to catch a model that admits an invalid start).

Scratch `init` change against `quint/pachinko.qnt` (for two local scratch copies: an unpatched twin with only this diff applied, and a patched copy with both this diff and `quint/mutants/qm05-zero-pull-batch.patch` applied; verified locally that both patches apply cleanly together with zero conflict):

```diff
--- a/quint/pachinko.qnt
+++ b/quint/pachinko.qnt
@@ -256,6 +256,7 @@
   }
 
   action init = all {
+    max_pull_batch >= 1,
     state' = emptyDeployment,
     fired' = Set(),
     last' = StepInit,
```

Four runs from `scripts/verify-quint.sh` (lines 24–26, 599–600, 1038) and `quint/verify.txt` (`pachinko_walk max-steps=5`), with `<patched>` the scratch copy carrying the `init` diff plus `quint/mutants/qm05-zero-pull-batch.patch`, `<twin>` the scratch copy carrying only the `init` diff, and `<port>` a fresh free loopback port (never `8822`, as `scripts/verify-quint.sh` assigns) — MANAGER TO RUN and quote all four outputs with their exit statuses:

1. Patched copy, `PullBatchPositive`: `FORCE_COLOR=0 just quint verify <patched> --main=pachinko_walk --init=init --step=step --max-steps=5 --verbosity=4 --server-endpoint=localhost:<port> --invariants PullBatchPositive` — manager, at `a1cc099`:

   ```text
   Found a deadlock.
   [State 0] {  }
   [violation] Found an issue (8711ms).
     ❌ PullBatchPositive
   error: reached a deadlock
   error: recipe `quint` failed on line 629 with exit code 1
   exit 1
   ```

2. Patched copy, `Canary`: `FORCE_COLOR=0 just quint verify <patched> --main=pachinko_walk --init=init --step=step --max-steps=5 --verbosity=4 --server-endpoint=localhost:<port> --invariants Canary` — manager, at `a1cc099`:

   ```text
   Found a deadlock.
   [State 0] {  }
   [violation] Found an issue (7343ms).
   Warning: could not determine violated invariants: Variable last not set
   error: reached a deadlock
   error: recipe `quint` failed on line 629 with exit code 1
   exit 1
   ```

3. Unpatched twin, `PullBatchPositive`: `FORCE_COLOR=0 just quint verify <twin> --main=pachinko_walk --init=init --step=step --max-steps=5 --verbosity=4 --server-endpoint=localhost:<port> --invariants PullBatchPositive` — manager, at `a1cc099`:

   ```text
   [ok] No violation found (36593ms).
   exit 0
   ```

4. Unpatched twin, `Canary`: `FORCE_COLOR=0 just quint verify <twin> --main=pachinko_walk --init=init --step=step --max-steps=5 --verbosity=4 --server-endpoint=localhost:<port> --invariants Canary` — manager, at `a1cc099`:

   ```text
   [violation] Found an issue (7589ms).
     ❌ Canary
   error: found a counterexample
   error: recipe `quint` failed on line 629 with exit code 1
   exit 1
   ```

The manager built `<twin>` and `<patched>` as `ai_tmp/stop3/twin/quint/pachinko.qnt` and `ai_tmp/stop3/patched/quint/pachinko.qnt` (the `init` diff above with `patch -p1`, and the mutant's diff body on the patched copy), chose a free loopback port, and ran the four in that order on 2026-12-11 between 01:01:36 and 01:02:46 local time; no other Apalache was running.

What they show: the twin is sound (run 3 `[ok]`, run 4 a counterexample to `Canary`). Both runs on the patched copy end in a deadlock at an empty `[State 0]` with exit 1: once `init` requires `max_pull_batch >= 1`, the patched model has no start state. Run 2 is the deadlock the ticket names as "neither" an answer of no state checked nor a counterexample: Apalache reports the unsatisfiable `init` as a deadlock. Run 1 prints a cross mark for `PullBatchPositive` beside the deadlock, which is not a counterexample: `scripts/verify-quint.sh` (`is_cex`, line 661) refuses a log that says `error: reached a deadlock`, so the unchanged patch would fail `just verify-quint` under such an `init`.

How the four runs answer the expectation:

- Run 4 (twin + `Canary`) must report a counterexample (`[violation] Found an issue`), proving the command finds a state where one exists.
- Run 2 (patched + `Canary`) answers the expectation three ways: no violation of a property that no post-init state satisfies means there was no start state to check; a counterexample to `Canary` means a start state remained and the expectation was wrong; a deadlock or error is neither and goes into the ruling as what it is.
- Run 1 (patched + `PullBatchPositive`) alone cannot tell a missing start state from a property that was not checked.

Questions put at STOP 3 (answered 2026-12-11, after the four empirical outputs above and a Codex Sol read that recommended C1):

- **STOP 3 — Q1: How `quint/pachinko.qnt` transcribes `StartDeployment`'s config bound (`max_pull_batch >= 1`), started-state-scoped `PullBatchPositive` (Stop 2 Q7), and `quint/mutants/qm05-zero-pull-batch.patch`:**
  - `A. Keep init free of max_pull_batch >= 1; state the bound as PullBatchPositive over the constant and keep qm05-zero-pull-batch.patch catching it in state 0 (Recommended, pending the four outputs)` — `init` stays without `max_pull_batch >= 1` (`next_position` becomes `0`, dropping `firstPosition` per Q1a), `PullBatchPositive` stays `max_pull_batch >= 1` (every state of the model is already a started deployment), and `qm05-zero-pull-batch.patch` stays a state-0 `PullBatchPositive` mutant (re-cut only for its trailing `firstPosition = 0` context line). Companion file: `docs/decisions/0022-quint-model-of-the-queue.md` records that `StartDeployment`'s config-bound `requires` is transcribed as a property over the constant, and why. No change to `scripts/verify-quint.sh` or `scripts/verify-quint-model.py`.
  - `B. Require max_pull_batch >= 1 in init and replace qm05-zero-pull-batch.patch with a no-start-state control checked by scripts/verify-quint.sh` — `init` enforces `max_pull_batch >= 1`, and `qm05-zero-pull-batch.patch` is replaced by a control proving the patched model has no start state, in a form `scripts/verify-quint.sh` and `scripts/verify-quint-model.py` verify (matching whatever verdict Run 2 produces). Companion files: `scripts/verify-quint.sh`, `scripts/verify-quint-model.py`, and `docs/decisions/0022-quint-model-of-the-queue.md`. See Q2 below.
  - `C. Scope PullBatchPositive to a started queue and retarget qm05-zero-pull-batch.patch to catch a model that admits an invalid start (Codex Sol's suggestion)` — two sub-shapes, neither needing a change to `scripts/verify-quint.sh`:
    - `C1 (no pre-start step)`: `init` requires `max_pull_batch >= 1` (every reachable state is started, so `PullBatchPositive` stays `max_pull_batch >= 1`), and `qm05-zero-pull-batch.patch` mutates both `pachinko_walk` (`max_pull_batch = 0`) and `init` (dropping `max_pull_batch >= 1`) so the mutated model admits an invalid start and is caught by `PullBatchPositive` in state 0. Zero step-depth cost; companion file `docs/decisions/0022-quint-model-of-the-queue.md`. Trade-off: tests `PullBatchPositive` catching an admitted invalid start rather than directly proving the unchanged `init` has no start state (though accidentally dropping `max_pull_batch >= 1` from `init` in the real model would fail `git apply` statically).
    - `C2 (explicit pre-start state + StartDeployment step)`: add `started: bool` (false in `init`) and a `StartDeployment` branch in `step` requiring `not started` and `max_pull_batch >= 1`, write `PullBatchPositive` as `started implies max_pull_batch >= 1`, and retarget `qm05-zero-pull-batch.patch` to set `max_pull_batch = 0` and drop `max_pull_batch >= 1` from `guard_StartDeployment` so the mutated model starts with `max_pull_batch = 0` and fails `PullBatchPositive` at step 1. Trade-off: adds one step to every trace against `pachinko_walk max-steps=5` (risking pushing existing witnesses or mutants past step 5; see decision 0022's 2026-12-08 note on `max-steps=5`). Companion file: `docs/decisions/0022-quint-model-of-the-queue.md` (and `quint/verify.txt` if any bound moves).
- **STOP 3 — Q2 (if Option B is chosen): Does T47 change `scripts/verify-quint.sh` (and `scripts/verify-quint-model.py`) here, or hand that change back as follow-up ticket `T63`?**
  - `A. Hand the scripts/verify-quint.sh and scripts/verify-quint-model.py change back as follow-up ticket T63 (Recommended if Option B is chosen; not applicable under A or C)` — keeps T47 scoped to the specification, Rust crates, double, and model without redesigning the sharded receipt/join verification harness inside T47.
  - `B. Change scripts/verify-quint.sh and scripts/verify-quint-model.py inside T47` — lands the new no-start-state control kind, receipt format, and join validation in the same change.

**STOP 3 ruling (maintainer, 2026-12-11, by question dialog, after a Codex Sol read that recommended it):**

- **Q1:** `"C1. init requires it; mutant drops it"`. `action init` gains `max_pull_batch >= 1` (transcribing `StartDeployment`'s `requires`; every reachable model state is a started deployment, so `PullBatchPositive` stays `max_pull_batch >= 1`); `quint/mutants/qm05-zero-pull-batch.patch` is re-cut to set `max_pull_batch = 0` and drop `max_pull_batch >= 1` from `init`, keeping its header (`# instance: pachinko_walk`, `# property: PullBatchPositive`) and noting that it models a start rule that forgets a bound; `scripts/verify-quint.sh` is unchanged; `docs/decisions/0022-quint-model-of-the-queue.md` records both mappings (`init` = a successful `StartDeployment` with the zero-queue pre-state implicit, the `requires` as `init` conjuncts, and `PullBatchPositive` over the constant).
- **Q2:** Not applicable under C1 (`scripts/verify-quint.sh` and `scripts/verify-quint-model.py` stay unchanged; no `T63` ticket is created).

##### Step 7 completion: Quint model, mutants, and decision 0022

Landed at `1e0b62f`:

- `quint/pachinko.qnt`:
  - `action init` now requires `max_pull_batch >= 1` (transcribing `StartDeployment`'s `requires`; every reachable state of the model is a started deployment with the zero-queue pre-state implicit).
  - `val PullBatchPositive` stays `max_pull_batch >= 1`, with its comment updated to cite `Queues.count > 0 implies config.max_pull_batch >= 1` (`docs/specs/pachinko.allium`).
  - Per Step 3 Q1a (`StartDeployment` fixes `next_position` at `0`), removed `const firstPosition: int` from `module pachinko` and `firstPosition = 0` from `module pachinko_walk`, setting `next_position: 0` directly in `emptyDeployment` (no other instance instantiated `firstPosition`).
  - Updated the module header comment to match the `init` mapping; left the "Not yet modelled" list unchanged (the four remaining config constants stay deferred under "Not yet modelled").
- `quint/mutants/qm05-zero-pull-batch.patch`: re-cut with `diff -u` to set `max_pull_batch = 0` in `pachinko_walk` and drop `max_pull_batch >= 1,` from `action init`, keeping the three-line header format `scripts/verify-quint.sh` requires (`# mutant: pachinko_walk sets max_pull_batch to 0 and init drops max_pull_batch >= 1 (models a start rule that forgets a bound)`, `# instance: pachinko_walk`, `# property: PullBatchPositive`).
- Re-cut mutant patches under `quint/mutants/`: only `quint/mutants/qm05-zero-pull-batch.patch`. Every other mutant patch (20 of 21) applied cleanly unchanged at `1e0b62f` under `scripts/verify-quint.sh`'s three-line `awk` header check and neutral `git apply --numstat` + `git apply` + `cmp`.
- `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`: unchanged.
- `docs/decisions/0022-quint-model-of-the-queue.md`: added dated 2026-12-11 notes recording both mappings (`init` = a successful `StartDeployment` with the zero-queue pre-state implicit and `StartDeployment`'s config bounds as `init` conjuncts; `PullBatchPositive` over the constant; `qm05-zero-pull-batch.patch` mutating both `pachinko_walk` and `init`) and the removal of `firstPosition` now that `StartDeployment` fixes `next_position` at `0`.
- `quint/traces/` and `double/tests/test_replay.py`: absent on this branch, so no trace regeneration or replay update applies.
- `just check-quint`: MANAGER TO RUN (sandbox has no `just` or pinned `quint`).
- `just verify-quint` (or `just verify-quint-part` + `just verify-quint-join`): MANAGER TO RUN (never run by builder).

#### Step 8: the notes, the catalog, and the handbook

Landed at `73125a9` (following `.agents/skills/review-docs/SKILL.md`):

- `double/SPEC-NOTES.md` and `double/diagrams/findings-notes.svg`: marked finding 14 and the first-position part of finding 13 as applied (`2026-12-11`) across the rulings table, trigger-answer table, Mermaid diagram, SVG diagram (row 14 green badge, `<desc>`, footer caption, and alt text), and section intros; updated notes `N04`, `N09`, and `N16` to record what `docs/specs/pachinko.allium` now states (`StartDeployment`, `ConfigRefused`, and `next_position: 0`, dropping `impl-choice` from their headings and updating internal `#n04`/`#n09`/`#n16` links); updated `N01` for `earliest_timestamp()` and `N31` and `N38` where their absolute positions rested on `N04`.
- `docs/reference/testing.md`: updated the scenario catalog count from `105` to `107` (`S001`..`S109`, keeping `S009` and `S010` retired per decision 0027); updated `S003`, `S004`, `S005` (stating compile-time by-type refusal on `Duration` in the Rust library and runtime `ConfigRefused` in the service CLI and the double), and `S011`; added `S108` (starting at all five boundary values with `next_position = 0`, `latest = earliest_timestamp()` without reading the clock, and `last_lease_id = 0`) and `S109` (several broken bounds listed in declared module order in the library and service CLI).
- `double/tests/test_config.py`, `double/tests/test_coverage.py`, and `double/README.md`: added `# scenario: S108` and `# scenario: S109` tags in `test_config.py`, updated `SCENARIO_COUNT = 107` (`test_the_catalog_holds_107_scenarios`) in `test_coverage.py`, and updated `105 scenarios` to `107 scenarios` in `double/README.md`.
- `docs/reference/configuration.md`: updated `Service flags` prose and table (`at least 0` on `--lease-ttl-ms`, `--superseded-ttl-ms`, and `--dead-letter-ttl-ms`; signed integer parsing of the five specification flags into `ConfigBuilder`, exiting 1 with `pachinko: invalid configuration: the config breaks <bounds>` in declared order; malformed inputs and positive overflows stay usage errors).
- `docs/reference/api.md`, `docs/explanation/architecture.md`, and `crates/libpachinko/README.md`: documented `ConfigError::ConfigRefused(ConfigViolations)`, `ConfigBound`, `ConfigViolations`, `ConfigBuilder`, and `Queue::new`'s initial state (`next_position = 0`, `latest = earliest_timestamp()`, `last_lease_id = 0`).
- `docs/project/terminology.md`: updated `Queue`, `Latest time`, and `Outcome` rows to match `docs/specs/pachinko.allium`.
- `CHANGELOG.md`: added `Unreleased` entries under both `libpachinko` (recording the replacement of `ConfigError::MaxConsecutiveExpiriesZero` and `ConfigError::MaxPullBatchZero` with `ConfigError::ConfigRefused(ConfigViolations)` as `BREAKING`, plus `ConfigBuilder`, `ConfigBound`, `ConfigViolations`, `StartDeployment` / `Deployment` / `earliest_timestamp()`, and the Quint model changes) and `pachinko` (signed parsing of the five specification flags).
- Reviewed `docs/explanation/specifications.md`, `docs/how-to/work-with-the-specs.md`, and `crates/pachinko/README.md`: no count or term was made false, so they remained unchanged.
- Local validation at `73125a9`: SVG XML parsed clean; Python check over all 10 edited Markdown files reported zero broken local links/anchors and zero markdownlint-style structural issues; Python 3.12 local sanity run of the double suite passed `311` tests (`OK`, asserting `107` scenarios, `32` rules, and `40` invariants).
- `just check-docs`: MANAGER TO RUN (sandbox has no `just`, `prek`, `markdownlint-cli2`, `typos`, `lychee`, or `bg-validate-docs`).
- `just python-double`: MANAGER TO RUN at `73125a9` (Python 3.14 from pixi; re-run needed after Step 8's `SCENARIO_COUNT = 107` update).

### Adversarial reviews

#### Step 2, at `8c4db3b`: Codex Sol

Reviewer: Codex `gpt-6.2-sol` (Sol), run read-only by the manager in place of the model `tickets/CONVENTIONS.md` §14 prints, as the maintainer's brief for this ticket directs. Command: `codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/T47-2/last-conformance.md "<brief>" < /dev/null`, exit 0. Its findings as written, with link targets turned into code spans:

**Three findings block the hand-back to step 3.** The comparison overstates what the `given` drafts and the lookup drafts establish about startup, and it contradicts the clock changes visible in both Form 2 patches. The quoted gate results and the per-draft obligation totals and ID lists match the saved artifacts. I compared all nine patches in memory against `6778e9b` and used the manager’s recorded runs.

##### Blocking

**B1. The first start is undefined in all six `given` drafts.** The comparison treats `not exists queue` as weaker than `Queues.count = 0`. The reference describes `given` as binding a shared instance and the plural collection as containing all instances. If that instance already exists, **both** guards are false on the first start, even with every config value at its admitted boundary. If the queue is absent, the reference leaves late binding of `given` undefined. Its existence section gives lookup examples under a general definition of `exists`. It states no lookup-only restriction and supplies no late-binding semantics. Likewise, the comment “A deployment starts once, creating the one Queue” describes the intended result. It says nothing about withholding other operations. On the intended empty pre-start state, `Consuming` still offers `Pull`, and `PullFindsNoPocket` can emit `NoPocketAvailable` using only the empty lease and pocket collections. The comparison correctly identifies that rule as a counterexample and should carry that fact into its assessment of every `given` draft. Comparison:2879 (`tickets/T47-start-rule-and-config-bounds.md:2879`), comparison:2895 (`tickets/T47-start-rule-and-config-bounds.md:2895`), reference:109 (`allium-skill-reference/allium/language-reference.md:109`), reference:1167 (`allium-skill-reference/allium/language-reference.md:1167`), reference:1292 (`allium-skill-reference/allium/language-reference.md:1292`), 1a comment:56 (`ai_tmp/t47/form-1a-given-kept-count.patch:56`), spec:696 (`docs/specs/pachinko.allium:696`), spec:1378 (`docs/specs/pachinko.allium:1378`).

**B2. Forms 2a and 2b guard rule effects, but safe pre-start rejection still depends on clause evaluation order.** Both leave `Tick()` and `Publish` offered. A pre-start `Tick()` yields a null queue lookup, followed in the text by `requires: exists queue` and a separate `let` that reads `queue.latest`. Pre-start `Publish` has the same problem with `queue.next_position`. The reference says a field read on a null binding is an error. It leaves evaluation order across clauses undefined, a limitation decision 0025 already records for lease lookup. The comparison’s narrower temporal analysis is sound for a fresh deployment. The three temporal triggers have no lease or entry to bind before gated rules create one, and 2b removes the nullable lookup from their `when:` expressions. Even with top-to-bottom evaluation, a pre-start `Pull` would now be offered and rejected, which needs accounting against the existing first-use acceptance guarantee. Comparison:2900 (`tickets/T47-start-rule-and-config-bounds.md:2900`), 2a Tick:266 (`ai_tmp/t47/form-2a-given-removed-lookup.patch:266`), 2b Publish:110 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.patch:110`), reference:1023 (`allium-skill-reference/allium/language-reference.md:1023`), decision 0025:587 (`docs/decisions/0025-caller-contract.md:587`), spec:1386 (`docs/specs/pachinko.allium:1386`), spec:1480 (`docs/specs/pachinko.allium:1480`).

**B3. Both Form 2 drafts change clock rules and latest-time invariants.** The “zero changes” claim conflicts with the recorded Stop 1 scope. Both patches edit `TickMovesTimeOn`, replace the queue reference in all three temporal triggers, and wrap each of the five latest-time invariants in `for q in Queues`. The clock arithmetic and lapse and decay order are preserved. The invariant scope changes. For example, with an empty `Queues` collection, `GrantedNotAfterLatest` makes no assertion even if a lease is present. The comparison’s change totals acknowledge these edits, so the hand-back needs to reconcile them explicitly with Stop 1. Stop 1:640 (`tickets/T47-start-rule-and-config-bounds.md:640`), comparison:2908 (`tickets/T47-start-rule-and-config-bounds.md:2908`), 2a clock:253 (`ai_tmp/t47/form-2a-given-removed-lookup.patch:253`), 2a invariants:390 (`ai_tmp/t47/form-2a-given-removed-lookup.patch:390`), 2b clock:267 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.patch:267`), 2b invariants:401 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.patch:401`), reference:1369 (`allium-skill-reference/allium/language-reference.md:1369`).

##### Should-fix

**S1. Compare second-start policy independently of how rules bind the queue.** Every draft puts a sixth `requires` ahead of the five ruled config bounds. The existing constructor APIs and the restart non-goal give no evidence that a second invocation on the same deployment must be modeled. The five-guard option applies to a `given`-removed shape too, provided the deployment boundary supplies one start invocation. Removing the guard while still offering `Start()` unconditionally would permit a second successful creation. If repeated invocation is in scope, compare collection emptiness, the keyed absence check already tried in Form 2, and making `Start` available only in a pre-start deployment context. That last option changes availability instead of rejecting an offered call, and can keep the first invalid-config attempt available to receive `ConfigRefused`. A singleton invariant alone asserts a property of state and supplies no rejection behavior. The comparison says step 3 explicitly asks about the guard, while the step currently lists the broader rule-shape question. Ruling:39 (`tickets/T47-start-rule-and-config-bounds.md:39`), non-goals:278 (`tickets/T47-start-rule-and-config-bounds.md:278`), step 3:369 (`tickets/T47-start-rule-and-config-bounds.md:369`), comparison:2899 (`tickets/T47-start-rule-and-config-bounds.md:2899`), reference:1386 (`allium-skill-reference/allium/language-reference.md:1386`), reference:1777 (`allium-skill-reference/allium/language-reference.md:1777`).

**S2. Compare `Start()` against a start that carries the candidate config, and account for the pre-start invariants.** `Start()` fits a boundary where the module already has the candidate values. If invoking Start supplies them, a typed candidate parameter is an untried option. Its guards must validate the same values the resulting queue uses. For example, accepting a candidate’s batch limit while Pull still reads a different `config.max_pull_batch` would split validation from operation. There is also a distinction between admissible attempts and running state. If the candidate already occupies module `config`, `max_pull_batch = 0` falsifies `PullBatchPositive` before and after a refused no-op. Keeping the invariants as written only restates the guard over successfully started deployments. The comparison omits that scope question. Its blanket retagging instruction is also wrong. The Rust invariant walk checks valid snapshots and TTL effects. Relabeling that test as a failed start would misstate its coverage. Spec config:331 (`docs/specs/pachinko.allium:331`), Pull:656 (`docs/specs/pachinko.allium:656`), invariant:1157 (`docs/specs/pachinko.allium:1157`), reference:1785 (`allium-skill-reference/allium/language-reference.md:1785`), comparison:2909 (`tickets/T47-start-rule-and-config-bounds.md:2909`), Rust invariant walk:78 (`crates/libpachinko/tests/queue/invariants.rs:78`).

**S3. A `Deployment` surface can state the decided refusal with no `facing`.** Form 1a does this directly. It provides `Start()` and then states `@guarantee StartRefusals`, naming `ConfigRefused`, saying the attempt creates no queue, and listing every broken bound in the prescribed order. `facing` is optional and identifies the party. The guarantee is prose about the boundary, as decision 0025 requires. Form 1c’s comment points to decision 0025, which explicitly leaves the location unresolved if there is no surface. The quoted `unreachableTrigger` diagnostic and analyser finding are exact, but “without a waiver” implies an unavailable route. Findings cannot be waived. Rule 30 constrains triggers that appear in `provides`, and the reference also allows a rule emission to supply a chained trigger. 1a surface:144 (`ai_tmp/t47/form-1a-given-kept-count.patch:144`), reference:1777 (`allium-skill-reference/allium/language-reference.md:1777`), reference:1973 (`allium-skill-reference/allium/language-reference.md:1973`), reference:805 (`allium-skill-reference/allium/language-reference.md:805`), decision 0025:1522 (`docs/decisions/0025-caller-contract.md:1522`), 1c raw checks:35 (`ai_tmp/t47/form-1c-given-kept-no-surface.checks.txt:35`), waiver policy:219 (`docs/how-to/work-with-the-specs.md:219`).

**S4. Form 1f demonstrates two problems with that draft’s binding.** The warning says there is “no obvious governing specification import in this module,” and the binding is unused. The comparison generalizes those warnings into a requirement to pass `operator` into `Start` and obtain a waiver. The reference permits a declared actor or a valid entity type, and the binding can be used in other surface clauses. A second waiver for an ungoverned external party requires its own ruling. The raw locations are correct in the applied patch. Comparison:2894 (`tickets/T47-start-rule-and-config-bounds.md:2894`), 1f raw checks:6 (`ai_tmp/t47/form-1f-given-kept-facing-operator.checks.txt:6`), reference:1740 (`allium-skill-reference/allium/language-reference.md:1740`), reference:1971 (`allium-skill-reference/allium/language-reference.md:1971`), waiver policy:229 (`docs/how-to/work-with-the-specs.md:229`).

**S5. The option comparison rules out more than its evidence supports.** Rule 58 makes `Queues.first` a warning in the current reference version and a future hard error. The repository gate rejects the warning today. A black-box selector has no reference requirement to repeat `Queues.count = 1` in every rule. Rule-level iteration over `Queues` is another untried binding option. It executes zero bodies on an empty collection, though it supplies neither a caller-facing rejection nor a binding for an earlier temporal `when:`. Passing the queue to selected external actions can be combined with other bindings. The comparison is right that trigger parameters alone leave the temporal rules and invariants to solve. It is also right to reject a status-only transition on a pre-created queue. Putting Start on an existing surface is a question of boundary ownership. The reference permits it. Finally, step 2 asks for both position spellings per form. Only 1d tries `initial_position()`, so its result leaves the `given`-removed spelling untested. Comparison:2910 (`tickets/T47-start-rule-and-config-bounds.md:2910`), reference:728 (`allium-skill-reference/allium/language-reference.md:728`), reference:1251 (`allium-skill-reference/allium/language-reference.md:1251`), reference:2013 (`allium-skill-reference/allium/language-reference.md:2013`), step 2:345 (`tickets/T47-start-rule-and-config-bounds.md:345`), 1d:71 (`ai_tmp/t47/form-1d-given-kept-unspecified-pos.patch:71`).

**S6. Correct the obligation interpretation in the comparison prose.** In 2a, 21 rules gain guards and existing failure IDs shift meanings on **18** rules, affecting **58** existing IDs. In 2b, the figures are 18 guarded rules, **17** rules with shifted meanings, and **57** affected IDs. For example, the S012 Rust test’s `PublishIntoNewPocket.1` refers to a pocket already existing on the base. In both Form 2 plans, `.1` refers to the missing queue and `.2` now names the old condition. `TickMovesTimeOn.1` is a first failure obligation, and `HoldRecord.1` keeps its meaning. The stated `+10` equality at the first-position comparison holds for the full plans of 1a and 1d, and for the startup-related additions in Form 2. The full Form 2 plans add 31 and 28. The guard-free `248` is an arithmetic projection. Comparison:2903 (`tickets/T47-start-rule-and-config-bounds.md:2903`), first-position comparison:2906 (`tickets/T47-start-rule-and-config-bounds.md:2906`), S012 tag:58 (`crates/libpachinko/tests/queue/publish.rs:58`), base plan:819 (`ai_tmp/plan-spec-base.txt:819`), 2a plan:972 (`ai_tmp/t47/form-2a-given-removed-lookup.plan.txt:972`), 2b plan:973 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.plan.txt:973`).

**S7. Narrow the claim about green checks to the evidence.** The report is right that green gates cannot establish satisfiability. Decision 0025 also records missed name-resolution failures, including a nonexistent exposed field and an unresolved identifier in an emission. The reference actually says the checker *should warn* about never-firing rules. The pinned result shows this draft received no such warning. It cannot establish why it received none. The comparison correctly cites decision 0025’s missing-creation-field example and correctly distinguishes the planner from the gate recipes. Comparison:2875 (`tickets/T47-start-rule-and-config-bounds.md:2875`), comparison:2891 (`tickets/T47-start-rule-and-config-bounds.md:2891`), decision 0025:269 (`docs/decisions/0025-caller-contract.md:269`), reference:2034 (`allium-skill-reference/allium/language-reference.md:2034`), Justfile:565 (`Justfile:565`).

##### Nits

**N1. Identify the actual service constructor.** `ServeConfig::parse` checks and returns config. `serve` calls `service_queue`, which invokes `Queue::new`. The comparison’s broader point about the absence of a second-start method holds. Comparison:2899 (`tickets/T47-start-rule-and-config-bounds.md:2899`), config.rs:119 (`crates/pachinko/src/config.rs:119`), serve.rs:179 (`crates/pachinko/src/serve.rs:179`).

##### Confirmed across the nine drafts

All nine `StartDeployment` bodies use `Start()` and spell the same five bounds in the **invariant and refusal order**. The two limits admit `1`, and the three TTLs admit `0.seconds`. Each body writes `Queue.created` with `next_position`, `latest: earliest_timestamp()`, and `last_lease_id: 0`. All spell the first position as `0` except 1d, which uses the zero-argument `initial_position()` and explicitly leaves the integer to the implementation. The floor comments say it is at or before every clock reading and startup reads no clock. The guarantee, where present, specifies reporting order independently of any `requires` evaluation order. This preserves the shared position-counter model in decision 0023. Base bounds:1150 (`docs/specs/pachinko.allium:1150`), decision 0025:527 (`docs/decisions/0025-caller-contract.md:527`), decision 0025:957 (`docs/decisions/0025-caller-contract.md:957`), decision 0026:3474 (`docs/decisions/0026-clock-model.md:3474`), decision 0023:210 (`docs/decisions/0023-pocket-order.md:210`).

| Draft and start body | Result and differences verified | Raw plan total and delta from 239 |
| --- | --- | --- |
| 1a:70 (`ai_tmp/t47/form-1a-given-kept-count.patch:70`) | Both gates pass. Count guard has the `given` problem in B1. | 249, +10 (`ai_tmp/t47/form-1a-given-kept-count.plan.txt:4616`) |
| 1b:70 (`ai_tmp/t47/form-1b-given-kept-not-exists.patch:70`) | Both pass. The only delta from 1a is the existence guard. | 249, +10 (`ai_tmp/t47/form-1b-given-kept-not-exists.plan.txt:4616`) |
| 1c:70 (`ai_tmp/t47/form-1c-given-kept-no-surface.patch:70`) | Both fail. Removes the surface and updates the start comment’s reference to decision 0025. | 247, +8 (`ai_tmp/t47/form-1c-given-kept-no-surface.plan.txt:4596`) |
| 1d:74 (`ai_tmp/t47/form-1d-given-kept-unspecified-pos.patch:74`) | Both pass. Changes the first-position expression and its comments. | 249, +10 (`ai_tmp/t47/form-1d-given-kept-unspecified-pos.plan.txt:4616`) |
| 1e:73 (`ai_tmp/t47/form-1e-given-kept-no-config-invariants.patch:73`) | Both pass. Removes the five config invariant blocks and their explanatory comments. The start comment carries over the zero-TTL and positive-floor points. | 244, +10/−5 (`ai_tmp/t47/form-1e-given-kept-no-config-invariants.plan.txt:4561`) |
| 1f:79 (`ai_tmp/t47/form-1f-given-kept-facing-operator.patch:79`) | Both fail on the two quoted warnings. Adds the external entity and the unused `facing` binding. | 249, +10 (`ai_tmp/t47/form-1f-given-kept-facing-operator.plan.txt:4616`) |
| 2a:81 (`ai_tmp/t47/form-2a-given-removed-lookup.patch:81`) | Both pass. Valid config can create the sole keyed queue from empty state. A subsequent sequential Start hits the keyed guard. Existing actions have the evaluation caveat in B2. | 270, +31 (`ai_tmp/t47/form-2a-given-removed-lookup.plan.txt:5109`) |
| 2b:89 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.patch:89`) | Both pass. Same startup guard as 2a. `PublishIntoNewPocket` sets `Pocket.queue`, as the individual draft description says. | 267, +28 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.plan.txt:5043`) |
| 3:93 (`ai_tmp/t47/form-3-default-queue.patch:93`) | Both pass. The comparison correctly rejects this shape. The default queue already exists, so the count guard is false even on the first valid attempt. Existing actions such as Tick can run without any successful Start. | 249, +10 (`ai_tmp/t47/form-3-default-queue.plan.txt:4616`) |

The direct diffs against 1a show no hidden existing rule-body or surviving invariant-body edits in 1b–1f. The removal of the five invariant blocks in 1e is disclosed. Across all nine drafts, surviving declarations, original guards and original actions retain their relative order. Both Form 2 drafts change 21 existing rules and nine invariant bodies, as counted in the table. The 2b pocket assignment is disclosed in its draft description. The material reporting discrepancy is the clock claim in B3. The comparison’s default-instance quotation and line number are correct. 2b description:2198 (`tickets/T47-start-rule-and-config-bounds.md:2198`), 2b pocket assignment:119 (`ai_tmp/t47/form-2b-given-removed-pocket-queue.patch:119`), 3 default:68 (`ai_tmp/t47/form-3-default-queue.patch:68`), reference:1557 (`allium-skill-reference/allium/language-reference.md:1557`).

Every raw plan exited `0` with empty diagnostics, including 1c and 1f. The quoted added and removed ID sets match the raw plans exactly. The common additions are one startup success, six startup failures and one queue creation. Every draft with a `Deployment` surface also gets `surface-actor.Deployment` and `surface-provides.Deployment`. The planner emits the actor ID even for the surface with no `facing`. Its presence establishes neither an actor restriction nor coverage of the `ConfigRefused` guarantee. Startup plan IDs:789 (`ai_tmp/t47/form-1a-given-kept-count.plan.txt:789`), surface plan IDs:4256 (`ai_tmp/t47/form-1a-given-kept-count.plan.txt:4256`), 1e removed IDs:1534 (`tickets/T47-start-rule-and-config-bounds.md:1534`), decision 0025:568 (`docs/decisions/0025-caller-contract.md:568`).

Triage (manager): every finding above is accepted as valid; the builder fixes the comparison and the drafts.

#### Step 2, round 2, at `e2fe4d7`: Codex Sol

Reviewer and command as round 1, brief asking whether each round-1 finding is fixed in substance, a review of the five added drafts, and whether the comparison is on the merits; exit 0. Its findings as written, with link targets turned into code spans:

**Round 2 still blocks the Step 3 hand-back.** The revised comparison is more accurate about `given`, the clock edits, and what the checker establishes. It still contradicts itself on pre-start `Pull`, treats form `2d`’s surface guard as verified beyond the evidence, and uses lost obligation IDs as a reason to eliminate form `2e`.

I reconstructed all 14 drafts against `6778e9b` and compared the raw plans by obligation ID. The checker verdicts below come from the manager’s saved runs.

##### Blocking

- **B1 — diagnosis fixed, conclusion unresolved.** The revised analysis correctly says both absence guards are false if `given` already supplies a queue, and that the reference supplies no late-binding semantics if the queue is absent. It also carries the `PullFindsNoPocket` counterexample across all seven `given` drafts. The shortlist still calls this family a genuine candidate without establishing how the first `Start` creates and binds the queue. Its claim that the family preserves every invariant is also false for `1e`, which deletes five. T47 analysis (`tickets/T47-start-rule-and-config-bounds.md:5599`) · Shortlist (`tickets/T47-start-rule-and-config-bounds.md:5662`) · Form 1e row (`tickets/T47-start-rule-and-config-bounds.md:5583`)
- **B2 — partly fixed.** The detailed analysis correctly explains the null-read risk for lookup forms and the narrower temporal argument for a fresh deployment. It correctly says a rejected pre-start `Pull` *clashes* with `ConsumerIdAcceptedOnFirstUse`. The `2a` row says it *meets* that guarantee, and `2b` and `2c` inherit the row’s assessment. Form `2e` reaches the same contract problem by a different route. `Pull` remains offered, but on empty `Queues` neither rule body executes, including the `NoPocketAvailable` outcome. The spec supplies no accepted outcome for that first pull. Decision 0025 also assigns readiness refusals to the transport, so the shortlist’s “drop pre-start rejections” has no established spec refusal to point to. Comparison rows (`tickets/T47-start-rule-and-config-bounds.md:5586`) · Detailed analysis (`tickets/T47-start-rule-and-config-bounds.md:5605`) · First-use guarantee (`docs/specs/pachinko.allium:1378`) · 2e empty-pull rule (`ai_tmp/t47/form-2e-given-removed-for-queues.patch:463`) · Decision 0025 (`docs/decisions/0025-caller-contract.md:539`)
- **S1 — the independent comparison is fixed, but the five-guard option is overstated.** The analysis now distinguishes availability, sequential rejection, and a singleton invariant. Only `1g` and `2d` have exactly the five ruled `requires`. The other drafts add a guard that introduces a refusal for a valid repeat attempt wherever that attempt is offered and the guard applies. `1g` offers `Start()` unconditionally. `2d` uses `Start() when Queues.count = 0` on a surface with neither a party nor a context binding. Validation rule 33 requires fields reachable from those bindings. The pinned checker accepted the draft, but the reference does not establish that guard’s reachability. The table and shortlist present its availability behavior as established. Five-guard ruling (`tickets/T47-start-rule-and-config-bounds.md:39`) · Second-start analysis (`tickets/T47-start-rule-and-config-bounds.md:5615`) · 2d surface (`ai_tmp/t47/form-2d-given-removed-prestart-surface.patch:448`) · Validation rule 33 (`allium-skill-reference/allium/language-reference.md:1976`) · Shortlist (`tickets/T47-start-rule-and-config-bounds.md:5663`)
- **S5 — partly fixed, and the verdict still uses churn.** The revised analysis correctly treats `.first`, the black-box selector, mixed bindings, and reuse of an existing surface. It also tests both position spellings across the two binding families. The shortlist explicitly uses the lost `when-set` IDs to eliminate `2e`, contrary to the comparison’s stated criteria. Its zero-iteration behavior is a semantic cost, and avoiding null lookup and clause-order dependence is a semantic benefit. The lost IDs are a test-planning cost. The two paired trials establish the position result for `1a`/`1d` and `2b`/`2c`. The new `2d`, `2e`, and `4` drafts demonstrate only `0`, while Step 2 asks for both spellings per form. Comparison criteria (`tickets/T47-start-rule-and-config-bounds.md:5575`) · Options and trials (`tickets/T47-start-rule-and-config-bounds.md:5633`) · Elimination rationale (`tickets/T47-start-rule-and-config-bounds.md:5660`) · Step 2 brief (`tickets/T47-start-rule-and-config-bounds.md:345`)

##### Should-fix

- **Form `2e`’s missing entries need a coverage interpretation.** The comparison lists all five correctly. The two revival rules still assign `Pocket.position`, and the two release rules still assign `Lease.ended_at`. Those four transition-specific checks disappear from the generated plan while the requirements remain. `PullClaimsFrontPocket` carries `position` from `queued` to `leased`, both inside the field’s presence set. Its base entry assumes an unknown source state and asks for an assignment the reference does not require. I also found nine surviving success and failure entries for `HoldRecord` and the two revival rules that change from `chained` to `external`, although `Handed` and `PocketTouched` are still emitted by their parent rules. A generator following the new metadata could choose the wrong entry point. Comparison (`tickets/T47-start-rule-and-config-bounds.md:5639`) · Revival assignments (`ai_tmp/t47/form-2e-given-removed-for-queues.patch:311`) · Release assignments (`ai_tmp/t47/form-2e-given-removed-for-queues.patch:638`) · Pull claim (`ai_tmp/t47/form-2e-given-removed-for-queues.patch:425`) · Base pull obligation (`ai_tmp/plan-spec-base.txt:4240`) · Presence rules (`allium-skill-reference/allium/language-reference.md:417`) · Base trigger metadata (`ai_tmp/plan-spec-base.txt:1751`) · 2e trigger metadata (`ai_tmp/t47/form-2e-given-removed-for-queues.plan.txt:1880`)
- **S2 — partly fixed.** Form `4` validates and stores the same candidate, and all former operational config reads use the stored settings. But the five module defaults no longer feed startup or operation in the draft. The surviving `config-default` entries therefore leave S001 and S002’s “defaults apply” behavior unaccounted for. The quantified bounds are vacuous only while `Queues` is empty. An already-started queue still has its settings checked after a rejected repeat. In the `Start()` drafts, the retained module-config invariants remain unconditional. The comparison correctly rules out retagging the invariant walk, but S005 exercises compile-time exclusion and invokes no `Start`; its adequacy remains open at Step 3. Config comparison (`tickets/T47-start-rule-and-config-bounds.md:5623`) · Form 4 start (`ai_tmp/t47/form-4-start-candidate-config.patch:107`) · Existing default scenarios (`docs/reference/testing.md:208`) · S005 doctests (`crates/libpachinko/src/config.rs:43`) · Step 3 (`tickets/T47-start-rule-and-config-bounds.md:361`)
- **S3 — the concrete findings are fixed, with a new overclaim.** A facing-free surface can state `StartRefusals`. The `1c` diagnostic and finding match the receipts, and the finding is unwaivable. This establishes the verdict for the tested local `Start` with no provider or emitter. Rule 30 constrains triggers that *appear* in `provides`, and the chaining section explains emissions. Neither supports the comparison’s universal “cannot pass the repository gate at all.” Comparison (`tickets/T47-start-rule-and-config-bounds.md:5629`) · 1c receipt (`ai_tmp/t47/form-1c-given-kept-no-surface.checks.txt:34`) · Rule 30 (`allium-skill-reference/allium/language-reference.md:1973`) · Chained triggers (`allium-skill-reference/allium/language-reference.md:805`)

##### Five new drafts

All five use a `Start` trigger and put the config predicates in declaration order: `max_consecutive_expiries >= 1`, `max_pull_batch >= 1`, then lease, superseded, and dead-letter TTLs `>= 0.seconds`. The predicates admit `1` and `0.seconds`. Each body uses `Queue.created` with `next_position`, the zero-argument floor `earliest_timestamp()`, and `last_lease_id: 0`. Each surface states `ConfigRefused`, no queue creation, and reporting of every broken bound in order. The surface prose generates no refusal obligation. Base bounds (`docs/specs/pachinko.allium:1150`) · Stop 1 (`tickets/T47-start-rule-and-config-bounds.md:640`) · Decision 0025 refusal (`docs/decisions/0025-caller-contract.md:563`) · Lease ID initialization (`docs/decisions/0025-caller-contract.md:957`)

All five saved checker and analyser runs exited `0` with no diagnostics or findings. All five saved plans exited `0` with empty diagnostics. The quoted ID lists and totals match the raw plans.

| Draft | Start and existing-body audit | Plan vs. 239 |
| --- | --- | ---: |
| `1g` | Five guards, position `0`. Removes `1a`’s count guard. Zero existing rule or invariant body edits. The `given` ambiguity and unconditional offer remain. Patch (`ai_tmp/t47/form-1g-given-kept-five-guards.patch:65`) | 248, +9/−0 (`ai_tmp/t47/form-1g-given-kept-five-guards.plan.txt:4600`) |
| `2c` | Six guards, with keyed absence first. Only the initial-position expression and its explanation differ from `2b`. `initial_position()` leaves the integer open. Changes 21 existing rules and nine top-level invariants from base. Patch (`ai_tmp/t47/form-2c-given-removed-unspecified-pos.patch:90`) | 267, +28/−0 (`ai_tmp/t47/form-2c-given-removed-unspecified-pos.plan.txt:5043`) |
| `2d` | Five guards, position `0`. Moves the repeat restriction from `2b`’s rule into the disputed surface guard. Same 21 existing rule and nine invariant edits as `2b`. Rule (`ai_tmp/t47/form-2d-given-removed-prestart-surface.patch:89`) · Surface (`ai_tmp/t47/form-2d-given-removed-prestart-surface.patch:448`) | 266, +27/−0 (`ai_tmp/t47/form-2d-given-removed-prestart-surface.plan.txt:5003`) |
| `2e` | Six guards, with collection emptiness first. Position `0`. Wraps 18 existing rules, rebinds three temporal rules via `Pocket.queue`, and quantifies nine invariants. `PublishIntoNewPocket` now sets the new relationship. Rule (`ai_tmp/t47/form-2e-given-removed-for-queues.patch:87`) · Pocket creation (`ai_tmp/t47/form-2e-given-removed-for-queues.patch:127`) | 244, +10/−5 (`ai_tmp/t47/form-2e-given-removed-for-queues.plan.txt:4508`) |
| `4` | `Start(candidate)`, six guards with keyed absence first, position `0`. Stores the candidate in typed `Queue.settings`. Changes 27 existing rules and 15 invariant bodies, including entity-local `Pocket.ExpiriesWithinLimit`. The six additional rules beyond `2b` read the stored expiry or decay settings. Start and pocket invariant (`ai_tmp/t47/form-4-start-candidate-config.patch:79`) · Six additional rule edits (`ai_tmp/t47/form-4-start-candidate-config.patch:380`) | 269, +30/−0 (`ai_tmp/t47/form-4-start-candidate-config.plan.txt:5073`) |

##### Round-one fixes that hold

- **B3 — fixed in the comparison.** It now identifies the four clock-rule rewrites and all five latest-time invariant rewrites in every `given`-removed draft. It correctly distinguishes preserved clock arithmetic and lapse/decay order from vacuous assertions on empty `Queues`. The drafts still cross Stop 1’s recorded no-change scope. Comparison (`tickets/T47-start-rule-and-config-bounds.md:5610`) · Stop 1 (`tickets/T47-start-rule-and-config-bounds.md:640`)
- **S4 — fixed in substance.** The two `1f` warnings are quoted accurately. The comparison permits an actor or valid entity as `facing` and correctly states that a second ungoverned external party needs its own waiver ruling. Comparison (`tickets/T47-start-rule-and-config-bounds.md:5631`) · Receipt (`ai_tmp/t47/form-1f-given-kept-facing-operator.checks.txt:5`) · Waiver policy (`docs/how-to/work-with-the-specs.md:229`)
- **S6 — fixed.** The existing failure-ID shifts are correctly counted as 18 rules and 58 IDs for `2a`, and 17 rules and 57 IDs for `2b`, `2c`, `2d`, and `4`. The `1g` total is now measured. The distinction between full-plan counts, startup additions, and unchecked guarantee prose is sound. Count analysis (`tickets/T47-start-rule-and-config-bounds.md:5646`) · Example of the prepended guard (`ai_tmp/t47/form-2c-given-removed-unspecified-pos.patch:114`)
- **S7 — fixed.** A clean run is now reported as absence of diagnostics and findings. The comparison cites the known name-resolution misses, quotes “should warn” accurately, and distinguishes planning from the gates. Comparison (`tickets/T47-start-rule-and-config-bounds.md:5597`) · Reference (`allium-skill-reference/allium/language-reference.md:2034`) · Justfile (`Justfile:565`)
- **N1 — fixed.** `ServeConfig::parse` validates the config. `serve` calls `service_queue`, which calls `Queue::new`. Comparison (`tickets/T47-start-rule-and-config-bounds.md:5616`) · Validation (`crates/pachinko/src/config.rs:119`) · Construction (`crates/pachinko/src/serve.rs:184`)

##### Nits

- `1b` is omitted from the facing-free list and swept into the count-guard shorthand `1a`–`1f`. It has a facing-free surface and uses `not exists queue`. The `2e` introduction also overcounts by one. Its 18 wrapped rules already include `PullFindsNoPocket`. Facing list (`tickets/T47-start-rule-and-config-bounds.md:5629`) · Count-guard shorthand (`tickets/T47-start-rule-and-config-bounds.md:5618`) · 2e introduction (`tickets/T47-start-rule-and-config-bounds.md:4013`)
- Reference line `1023` establishes the null-read error. The evaluation-order note is in `test-generation.md:132`. Also, “any surface clause” overstates where a `facing` binding can be used. Clauses such as `contracts` and `timeout` have their own grammar. Comparison citation (`tickets/T47-start-rule-and-config-bounds.md:5607`) · Evaluation-order note (`allium-skill-reference/allium/test-generation.md:132`) · Surface clauses (`allium-skill-reference/allium/language-reference.md:1779`)
- Context and Open points still call the no-surface checker result unverified. Context sends the trial to Step 4 even though the recorded `1c` trial happened in Step 2. Context (`tickets/T47-start-rule-and-config-bounds.md:150`) · Open points (`tickets/T47-start-rule-and-config-bounds.md:582`)

Triage (manager): every finding above is accepted as valid. Each is a defect in how the comparison states the forms, not a reason to drop a form: the comparison states each form's open semantics and costs and recommends nothing on churn.

#### Step 4, at `822e651`: Codex Sol

Reviewer and command as the step-2 rounds; the brief asked the ticket's step-4 questions (every bound in a `requires` with 1 and 0 admitted, any rule before the Queue exists, rule bodies changed beyond the answers, recovery said beyond the ruling) and whether the landed text differs from `form-5a-context-queue-config`; exit 0. Its findings as written, with link targets turned into code spans:

##### Findings

**Blocking:** None. The start rule, pre-start boundary, and changes to existing behavior conform to the rulings at `822e651`.

**Should-fix — T47-4-01. Scope the Clock comments to clocked outcomes.** The Clock section says a rule that reads no clock leaves `queue.latest` alone and that every outcome has a time. A successful `Start()` is an outcome that initializes `latest` to `earliest_timestamp()` without a clock read or an `at` timestamp. Qualify the first statement for an existing Queue and the second for outcomes that carry a timestamp. The executable rule is sound. Clock comments, `pachinko.allium:398` (`docs/specs/pachinko.allium:398`) · Start, `pachinko.allium:347` (`docs/specs/pachinko.allium:347`)

**Nit — T47-4-02. Document the initial `last_lease_id` sentinel at the field.** The field comment describes the most recently granted lease’s ID. Immediately after a fresh start, the value is `0` and no lease has been granted. Add that initial case to the field comment. Field, `pachinko.allium:126` (`docs/specs/pachinko.allium:126`) · Initializer, `pachinko.allium:369` (`docs/specs/pachinko.allium:369`)

##### 1. Start guards and refusal

**Yes.** `Queues.count = 0` is first. The next five `requires` clauses are `max_consecutive_expiries >= 1`, `max_pull_batch >= 1`, `lease_ttl >= 0.seconds`, `superseded_ttl >= 0.seconds`, and `dead_letter_ttl >= 0.seconds`. All five endpoints are admitted together. This is the declared order of the **named bounds** used by Decision 0025. `StartRefusals` lists **every** broken bound in that order and creates no Queue on refusal. A repeat start fails the structural guard with no named refusal. Success creates the Queue with `next_position: 0`, `latest: earliest_timestamp()`, and `last_lease_id: 0`. The rule emits no answer. Guards and initializer, `pachinko.allium:359` (`docs/specs/pachinko.allium:359`) · Guarantee, `pachinko.allium:1377` (`docs/specs/pachinko.allium:1377`) · Decision 0025:649 (`docs/decisions/0025-caller-contract.md:649`) · Decision 0025:957 (`docs/decisions/0025-caller-contract.md:957`)

##### 2. Pre-start reachability

**Only `StartDeployment` can fire with no Queue.** I accounted for all 32 rules and four surfaces.

- **Surfaces and 16 directly triggered operational rules.** `Deployment` has no `facing` or Queue context and provides only `Start()`. `Publishing`, `Consuming`, and `Timekeeping` each require `context queue: Queue` and pass that instance to every provided trigger. This also gates `PullFindsNoPocket`, whose own guards could otherwise match an empty state. An Allium surface with a context is absent when no entity matches. Deployment and Publishing, `pachinko.allium:1373` (`docs/specs/pachinko.allium:1373`) · Consuming, `pachinko.allium:1430` (`docs/specs/pachinko.allium:1430`) · Timekeeping, `pachinko.allium:1554` (`docs/specs/pachinko.allium:1554`) · Allium language reference:1782 (`allium-skill-reference/allium/language-reference.md:1782`)
- **All 12 chained rules.** The two revivals receive `PocketTouched` only from `PublishNewKey`, `Supersede`, and `DeferBehindHeldVersion`. `HoldRecord` receives `Handed` only from the two pulls that can hand out records. The three expiry branches receive `LeaseLapsed` only from `LeaseLapses`. The six lease-end rules receive `Freed` only from the two release branches or the three expiry branches. No surface provides any of these four internal triggers. Publish chain, `pachinko.allium:500` (`docs/specs/pachinko.allium:500`) · Pull chain, `pachinko.allium:662` (`docs/specs/pachinko.allium:662`) · Release, `pachinko.allium:839` (`docs/specs/pachinko.allium:839`) · Expiry and lease-end chains, `pachinko.allium:907` (`docs/specs/pachinko.allium:907`)
- **All three temporal rules.** `LeaseLapses`, `SupersededRecordDecays`, and `DeadLetterDecays` each bind an existing entity and follow its mandatory pocket reference to `Pocket.queue`. The only pocket creator takes that Queue from `Publish`. With no Queue, no temporal entity can be reached, and the `Consuming` and `Timekeeping` timeout references are also unavailable. Pocket, `pachinko.allium:145` (`docs/specs/pachinko.allium:145`) · Pocket creation, `pachinko.allium:477` (`docs/specs/pachinko.allium:477`) · Lapse, `pachinko.allium:907` (`docs/specs/pachinko.allium:907`) · Decays, `pachinko.allium:1164` (`docs/specs/pachinko.allium:1164`)

##### 3. Existing rules, invariants, and guarantees

All 21 changed existing rules are accounted for below. No existing `requires` was dropped, modified, or reordered. The only changed existing `ensures` are the added `Pocket.created.queue` field and the three `PocketTouched` emissions that now carry the Queue.

| Existing rules | Complete change | Base → landed rule lines |
| --- | --- | --- |
| `PublishIntoNewPocket` | `Publish` takes `queue`. `Pocket.created` sets `queue: queue`. | 444 → 477 (`docs/specs/pachinko.allium:477`) |
| `PublishNewKey`, `Supersede`, `DeferBehindHeldVersion` | `Publish` takes `queue`. Each `PocketTouched` passes it through. | 475, 498, 530 → 509, 532, 564 (`docs/specs/pachinko.allium:509`) |
| `DropStalePublish` | Only the `Publish` binding changes. | 547 → 581 (`docs/specs/pachinko.allium:581`) |
| `ReviveIdlePocket`, `ReviveParkedPocket` | Only the `PocketTouched` binding changes. | 573, 585 → 607, 619 (`docs/specs/pachinko.allium:607`) |
| `PullWithinLease`, `PullClaimsFrontPocket`, `PullFindsNoPocket` | Only the `Pull` binding changes. | 628, 646, 696 → 662, 680, 730 (`docs/specs/pachinko.allium:662`) |
| `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats` | Only the `Ack` and `Nack` bindings change. | 728, 744, 758, 775 → 762, 778, 792, 809 (`docs/specs/pachinko.allium:762`) |
| `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket` | Only the `Renew` and `Release` bindings change. | 796, 805, 831 → 830, 839, 865 (`docs/specs/pachinko.allium:830`) |
| `TickMovesTimeOn` | Only the `Tick` binding changes. | 1123 → 1158 (`docs/specs/pachinko.allium:1158`) |
| `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays` | The temporal condition and body obtain the same Queue through `Pocket.queue`. Each keeps its `<=`, `max(now, queue.latest)`, and outcomes. | 873, 1129, 1136 → 907 (`docs/specs/pachinko.allium:907`), 1164, 1172 (`docs/specs/pachinko.allium:1164`) |

The other ten existing rules are textually identical. Lapse order, decay order, and tick reporting are preserved. The five config invariants gain exactly `Queues.count > 0 implies`. The other nine changes wrap the old lease-ID, position, and latest-time predicates in `for q in Queues:` and use that `q` for the former `given` reference. Each checks the same predicate once the singleton exists. Among existing guarantee texts, only `ConsumerIdAcceptedOnFirstUse` changes. It gains the authorized startup scope and leaves readiness with the transport. Config invariants, `pachinko.allium:1188` (`docs/specs/pachinko.allium:1188`) · Queue invariants, `pachinko.allium:1234` (`docs/specs/pachinko.allium:1234`) · First-use guarantee, `pachinko.allium:1456` (`docs/specs/pachinko.allium:1456`) · Tick guarantees, `pachinko.allium:1565` (`docs/specs/pachinko.allium:1565`)

##### 4. WAL, recovery, and restart

The sole new recovery text is the comment above `StartDeployment`. It specifies the fresh-start zero values, records the future durability intent for leases and other state, and leaves restoration to the recovery ticket. The `Excludes` section is identical to the base. No rule, invariant, or guarantee adds WAL, recovery, or restart behavior. Start comment, `pachinko.allium:352` (`docs/specs/pachinko.allium:352`) · Excludes, `pachinko.allium:22` (`docs/specs/pachinko.allium:22`) · Q1b and addendum, T47:7046 (`tickets/T47-start-rule-and-config-bounds.md:7046`)

##### 5. Form 5a comparison

I applied the trial patch to `6778e9b` in memory and compared the result with the committed blob. The two differing regions are the prose around `StartDeployment` and the prose in `StartRefusals`. The additions document Q4’s singleton and repeat-start policy, Q10’s lack of a success answer, and Q1b’s fresh-start and future-durability note. Each is authorized. The guards, initializers, trigger bindings, surfaces, and invariant expressions match the draft. Trial patch:72 (`ai_tmp/t47/form-5a-context-queue-config.patch:72`) · Trial guarantee:479 (`ai_tmp/t47/form-5a-context-queue-config.patch:479`) · Maintainer answers, T47:7034 (`tickets/T47-start-rule-and-config-bounds.md:7034`)

##### 6. Vocabulary, Includes, and counts

`Includes` correctly adds Queue, deployment start, and configuration bounds. `Latest time` correctly begins at the floor before the first clock reading. The counts hold, including five defaults and bounds, five publish rules, two revivals, three temporal rules, three expiry branches, six `Freed` branches, and two open questions. The module moves from 31 to 32 rules and from three to four surfaces. It retains 40 invariants, 25 top-level and 15 entity-scoped. Includes, `pachinko.allium:13` (`docs/specs/pachinko.allium:13`) · Vocabulary, `pachinko.allium:101` (`docs/specs/pachinko.allium:101`) · Base counts, T47:642 (`tickets/T47-start-rule-and-config-bounds.md:642`)

The manager’s saved check and analyse runs both exited 0 with empty diagnostics and findings. I independently compared the saved plan IDs and verified **239 → 249, +10 and −0**. The landed plan and form 5a plan match apart from source spans. Manager checks (`ai_tmp/step4/checks.txt:1`) · Landed plan (`ai_tmp/step4/plan.txt:1`)

Triage (manager): T47-4-01 and T47-4-02 accepted; the builder fixes both.

### Verification

#### Local builder checks at `73125a9`

The following checks ran in the builder sandbox (`cargo`/`rustc 1.99.1`, `rg`, `sh`, Python `3.12.16`) at `73125a9`:

- `rg -c '^rule StartDeployment ' docs/specs/pachinko.allium`: exit `0`, output `1`.
- Positive control `rg -n 'max_consecutive_expiries >= 1|max_pull_batch >= 1|_ttl >= 0\.seconds' docs/specs/pachinko.allium`: exit `0`:

  ```text
  341:-- (max_consecutive_expiries >= 1), PullBatchPositive
  342:-- (max_pull_batch >= 1), LeaseTtlNonNegative (lease_ttl >= 0.seconds),
  343:-- SupersededTtlNonNegative (superseded_ttl >= 0.seconds) and
  344:-- DeadLetterTtlNonNegative (dead_letter_ttl >= 0.seconds). A start
  365:    requires: config.max_consecutive_expiries >= 1
  366:    requires: config.max_pull_batch >= 1
  367:    requires: config.lease_ttl >= 0.seconds
  368:    requires: config.superseded_ttl >= 0.seconds
  369:    requires: config.dead_letter_ttl >= 0.seconds
  1187:-- StartDeployment requires max_consecutive_expiries >= 1 before creating
  1192:    Queues.count > 0 implies config.max_consecutive_expiries >= 1
  1195:-- StartDeployment requires max_pull_batch >= 1 before creating a Queue,
  1200:    Queues.count > 0 implies config.max_pull_batch >= 1
  1217:    Queues.count > 0 implies config.lease_ttl >= 0.seconds
  1221:    Queues.count > 0 implies config.superseded_ttl >= 0.seconds
  1225:    Queues.count > 0 implies config.dead_letter_ttl >= 0.seconds
  ```

- Positive control `rg -c 'impl-choice' double/tests double/pachinko_double`: exit `0`:

  ```text
  double/tests/test_lease_end.py:1
  double/tests/test_pull.py:1
  ```

- Negative check `rg -n 'impl-choice \(spec note N(04|09|16)\)' double/tests double/pachinko_double`: `rg` exit `1`, `[ "$?" -eq 1 ]` exit `0` (zero matches; only `N26` in `double/tests/test_lease_end.py:249` and `N14` in `double/tests/test_pull.py:478` remain).
- `cargo fmt --all --check`, `cargo fmt --manifest-path fuzz/Cargo.toml --check`, `cargo fmt --manifest-path loadgen/Cargo.toml --check`: exit `0`.
- `cargo clippy --workspace --all-targets --all-features --locked --offline -- -D warnings`: exit `0`.
- `cargo test --workspace --all-features --locked --offline --quiet`: exit `0` (`libpachinko`: `44` unit, `138` `queue`, `1` `records_contract`, `120` doctests + `4` `compile_fail` doctests; `pachinko`: `84` unit, `15` `batch_publish`, `12` `binary`, `29` `http`, `26` doctests; `0` failed).
- `cargo test --doc -p libpachinko --locked --offline --quiet` and `-p pachinko`: exit `0` (`112` + `4` `compile_fail` doctests in `libpachinko`, `26` doctests in `pachinko`; `0` failed).
- `RUSTDOCFLAGS="-D warnings --cfg docsrs" cargo doc --workspace --no-deps --all-features --locked --offline`: exit `0`.
- `sh scripts/check-effects.sh`: exit `0` (`effects: libpachinko names none of 8 banned crates and uses none of 121 banned std APIs; effects: the fixture trips every ban exactly once, and pachinko trips none.`).
- Local Python 3.12 sanity run `PACHINKO_DOUBLE_SUITE=recipe python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: exit `0` (`Ran 311 tests in 0.845s`, `OK`; asserts `107` catalog scenarios, `32` spec rules, `40` spec invariants).
- Local Quint mutant patch audit at `1e0b62f` / `73125a9`: all `21` patches under `quint/mutants/` pass `scripts/verify-quint.sh`'s three-line `awk` header check and neutral `git apply --numstat` + `git apply` + `cmp` (`0` errors).
- Local scenario and obligation tag audit at `73125a9`: `107` catalog rows (`S001`..`S109`, with `S009` and `S010` retired), `0` missing and `0` extra `// scenario:` tags in `crates/`; all `10` new `just plan-spec pachinko` obligation IDs (`rule-success.StartDeployment`, `rule-entity-creation.StartDeployment.1`, `rule-failure.StartDeployment.1`..`.6`, `surface-actor.Deployment`, `surface-provides.Deployment`) plus `guarantee.StartRefusals` are tagged in `crates/`.
- Local docs and SVG audit at `73125a9`: `double/diagrams/findings-notes.svg` parsed valid XML; all `10` Markdown files changed since `d9cb278` had `0` broken local links/anchors and `0` markdownlint-style structural findings; `git diff 6778e9b..HEAD -- tickets/README.md` is empty (`0` lines).

#### Recipes marked MANAGER TO RUN (for Step 9 closing)

The builder sandbox has no `just`, `pixi`, pinned `allium`, pinned `quint`, Apalache, `prek`, or Python `3.14+`. The following recipes are MANAGER TO RUN at HEAD (and again after the manager's closing merge with `origin/quint-spec`):

- `just check-specs` (already green at `822e651` and `b1ffe3f`; `docs/specs/pachinko.allium` unchanged since `a9b6789`)
- `just analyse-specs` (already green at `822e651` and `b1ffe3f`; `docs/specs/pachinko.allium` unchanged since `a9b6789`)
- `just plan-spec pachinko` (already `249` at `822e651` and `b1ffe3f`; `docs/specs/pachinko.allium` unchanged since `a9b6789`)
- `just python-double` (Python `3.14` from pixi; re-run needed after Step 8's `SCENARIO_COUNT = 107` update at `73125a9`)
- `just test`, `just coverage`, `just effects`, `just semver` (already quoted at `b1ffe3f`; `crates/` unchanged since `b1ffe3f` except `crates/libpachinko/README.md` at `73125a9`)
- `just check-docs` (needs run after Step 7 and Step 8 documentation updates)
- `just check-quint` (needs run after Step 7 Quint update at `1e0b62f`)
- `just verify-quint` (or `just verify-quint-part` + `just verify-quint-join`; needs run after Step 7 Quint and `qm05-zero-pull-batch.patch` update at `1e0b62f`)
- `just check` (must end with `All checks passed and the worktree is unchanged.` with empty `git status --short`)

Per the closing instructions, `status:` remains `todo` here and `tickets/README.md` is untouched; the manager merges `origin/quint-spec`, re-gates, runs the Step 9 adversarial review (both lenses), sets `status: done`, and completes the hand-back.
