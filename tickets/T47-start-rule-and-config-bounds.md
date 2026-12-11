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
  external stimulus trigger in a rule. Whether the pinned checker warns about an
  external stimulus trigger that no surface provides is **unverified**; step 4 finds
  out by running `just check-specs` and `just analyse-specs`.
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
- Whether the pinned checker warns about an external stimulus trigger that no surface
  provides is unverified; step 2 runs the checker to find out.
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

#### Comparison

Every empirical result below is from the manager's runs at `563f88e` (quoted above in commit `3ee1186`), against base `6778e9b` (`239` obligations, `31` rules, `40` invariants, `3` surfaces). Allium 3.6.1's `just check-specs` and `just analyse-specs` fail on any diagnostic (including `info`) or finding, while `just plan-spec pachinko` does not run the checker (`form-1c` and `form-1f` exited `0` in `plan-spec` while failing both gate recipes).

| Form | `check-specs` / `analyse-specs` | Diagnostics / findings | Second start refused by | Pre-start rules blocked? | Existing rules / invariants changed | Obligations (vs 239) |
| --- | --- | --- | --- | --- | --- | --- |
| `form-1a-given-kept-count` | exit 0 / exit 0 | none | `requires: Queues.count = 0` (relies on reading `given` as the created singleton, not a pre-existing instance) | Prose only (`given` assumes `queue`; `PullFindsNoPocket` does not read `queue`) | 0 rules, 0 invariant bodies (comments only) | 249 (+10, -0) |
| `form-1b-given-kept-not-exists` | exit 0 / exit 0 | none | `requires: not exists queue` (contradictory/undefined on a `given` binding; see below) | Same as `1a` | 0 rules, 0 invariant bodies | 249 (+10, -0) |
| `form-1c-given-kept-no-surface` | **exit 1 / exit 1** | `info: allium.rule.unreachableTrigger` + `unreachable_trigger` (`Trigger 'Start' is not provided by any surface`) | `Queues.count = 0` (trigger unreachable; fails gate) | Same as `1a` | 0 rules, 0 invariant bodies | 247 (+8, -0) |
| `form-1d-given-kept-unspecified-pos` | exit 0 / exit 0 | none | Same as `1a` | Same as `1a` | 0 rules, 0 invariant bodies | 249 (+10, -0) |
| `form-1e-given-kept-no-config-invariants` | exit 0 / exit 0 | none | Same as `1a` | Same as `1a` | 0 rules; 5 config `invariant` blocks removed (40 -> 35) | 244 (+10, -5) |
| `form-1f-given-kept-facing-operator` | **exit 1 / exit 1** | `warning: allium.externalEntity.missingSourceHint` (`Operator`) + `warning: allium.surface.unusedBinding` (`operator`) | Same as `1a` | Same as `1a` | 0 rules, 0 invariant bodies; adds `external entity Operator {}` | 249 (+10, -0) |
| `form-2a-given-removed-lookup` | exit 0 / exit 0 | none | `requires: not exists Queue{key: "default"}` (unambiguous) | Mechanically blocked for every external rule (including `PullFindsNoPocket` and `TickMovesTimeOn`); chained/temporal rules unreachable before `Queue` exists | 21 rules (18 external/chained + 3 temporal `when:` lookups), 9 top-level invariants (`for q in Queues:`), `Queue.key: String`; shifts `rule-failure` indices on 21 rules | 270 (+31, -0) |
| `form-2b-given-removed-pocket-queue` | exit 0 / exit 0 | none | `requires: not exists Queue{key: "default"}` (unambiguous) | Same as `2a`; temporal triggers navigate `*.pocket.queue.latest` with no lookup in `when:` | 21 rules, 9 top-level invariants, `Queue.key: String`, `Pocket.queue: Queue`; shifts `rule-failure` indices on 18 rules | 267 (+28, -0) |
| `form-3-default-queue` | exit 0 / exit 0 | none | `requires: Queues.count = 0` is **always false** because `default Queue` exists unconditionally; without it, a second `Queue` is created | No: `default Queue` exists unconditionally even if `Start()` never ran or was refused | 0 rules, 0 invariant bodies (`given` replaced by `default`) | 249 (+10, -0) |

##### What the runs prove — and what a green exit 0 does NOT prove

As `docs/decisions/0025-caller-contract.md` ("The sources" and "What the green run does not show") noted for Allium 3.6.1, an exit `0` from `check-specs` and `analyse-specs` proves syntax, name resolution and trigger wiring, **not** semantic soundness or satisfiability:

1. **A trigger no surface provides fails the gate (`form-1c`).** This settles the ticket's unverified claim: `just check-specs` fails with `info: allium.rule.unreachableTrigger` (`Rule 'StartDeployment' listens for trigger 'Start' but no local surface provides or rule emits it.`), and `just analyse-specs` additionally reports `unreachable_trigger: Trigger 'Start' is not provided by any surface [?]`. Standing with no surface therefore cannot pass `just check` without a waiver, and also leaves decision 0025's `ConfigRefused` guarantee without a surface (which decision 0025 lists under "What would reopen this").
2. **A `facing` party on `surface Deployment` needs a used binding and a waiver (`form-1f`).** Declaring `external entity Operator {}` and `facing operator: Operator` without passing `operator` into `Start(...)` fails both gate recipes with two warnings: `allium.externalEntity.missingSourceHint` (requiring a second `-- allium-ignore` waiver, since no governing module exists for an operator) and `allium.surface.unusedBinding` (because `operator` is unused in the surface body). By contrast, `surface Deployment` with no `facing` clause (`form-1a`, matching `Publishing` and `Timekeeping`) passes both gates with zero warnings and no waiver.
3. **Why `form-1b` (`requires: not exists queue` on a `given` binding) is semantically unsound despite exit `0`.** `allium-skill-reference/allium/language-reference.md` lines 109–127 say `given` declares "shared instances that exist once per module scope", and lines 1167–1182 define `exists` / `not exists` for looked-up bindings (`let x = Entity{...}` or `Entity{...}`). The language reference defines no meaning for `not exists` applied to a `given` binding; read literally, a `given` instance already exists, so `requires: not exists queue` is always false and `StartDeployment` can never fire. Allium 3.6.1 exits `0` only because it does not check precondition satisfiability. `form-1b` is therefore weaker than `form-1a` (`Queues.count = 0`).
4. **Why `form-1a` (`given` kept + `Queue.created(...)` + `Queues.count = 0`) is a convention, not guaranteed by the language reference.** The language reference never states that a rule may create a `given` instance or that `given { queue: Queue }` is empty until `StartDeployment` runs. Keeping `given { queue: Queue }` avoids rewriting 21 existing rules, 9 top-level invariants and existing `rule-failure` obligation indices across the Rust test suite, at the cost of:
   - relying on the module's comment ("A deployment starts once, creating the one Queue") to establish that `given { queue: Queue }` names the singleton created by `StartDeployment` and that no other rule fires before `StartDeployment`; and
   - leaving `PullFindsNoPocket` (which does not read `queue`) and the other 30 existing rules without an explicit `requires: exists queue` guard.
   - Note also on `requires: Queues.count = 0` inside `form-1a`: it adds obligation `rule-failure.StartDeployment.1` (a second `Start()` when a `Queue` already exists is refused), whereas the Rust constructor (`Queue::new`), service startup (`ServeConfig::parse`), double constructor (`Queue(...)`) and Quint `init` construct a fresh deployment once and have no "start an already-started deployment a second time" call (and Non-goals exclude restart; decision 0025 names no `AlreadyStarted` refusal). Omitting `requires: Queues.count = 0` in `form-1a` would leave only the five config bounds as `StartDeployment`'s five `requires:` (`rule-failure.StartDeployment.1`..`.5`, 248 obligations total, +9), relying on prose that a deployment starts once; keeping `requires: Queues.count = 0` prevents a second `Queue` structurally in the spec, at the cost of a guard that no constructor-based implementation can trigger on an existing queue. Step 3 puts both the `given`-kept vs `given`-removed choice and this second-start guard choice to the maintainer.
5. **Why `form-2a` and `form-2b` (`given` removed) are semantically exact, and what they cost.** Removing `given { queue: Queue }` and creating `Queue.created(key: "default", ...)` in `StartDeployment` matches the language reference strictly (validation rule 24 via `let queue = Queue{key: "default"}` + `requires: exists queue`, and `for q in Queues:` in the 9 top-level invariants):
   - No rule can fire before `StartDeployment` creates the `Queue` (including `PullFindsNoPocket` and `TickMovesTimeOn`), and a second `Start()` is unambiguously refused by `requires: not exists Queue{key: "default"}`.
   - Between `form-2a` and `form-2b`: `form-2a` places `Queue{key: "default"}.latest` inside the `when:` expressions of `LeaseLapses`, `SupersededRecordDecays` and `DeadLetterDecays`. Although Allium 3.6.1 exited `0`, `language-reference.md` line 1023 says an entity lookup that matches nothing is `null` and accessing a field on a `null` binding is an error, and `when:` has no prior `requires: exists queue` (safe only because no `Lease`, `SupersededRecord` or `DeadLetter` exists before start). `form-2b` avoids lookup-in-`when:` cleanly by giving `Pocket` a `queue: Queue` field so the three temporal triggers navigate `lease.pocket.queue.latest`, `shed.pocket.queue.latest` and `letter.pocket.queue.latest`.
   - **Cost of Form 2 (`2a` or `2b`):** touches 21 existing rules and 9 top-level invariants, adds an artificial singleton key `Queue.key: String` (and in `2b`, `Pocket.queue: Queue`), and prepends `requires: exists queue` as `.1` on 21 rules (`2a`, +31 obligations) or 18 rules (`2b`, +28 obligations) — shifting every existing `rule-failure.<Rule>.N` obligation id across the Rust test suite and adding 18–21 new `rule-failure` obligations that no Rust/double API call can trigger because every method lives on a constructed `Queue`.
6. **Why `form-3` (`default Queue queue`) does not express the ruling despite exit `0`.** Allium 3.6.1 accepted `earliest_timestamp()` inside `default Queue queue = { ... }` and accepted `StartDeployment` beside it with exit `0`, **even though** `language-reference.md` line 1557 says `default` instances "exist unconditionally" and are available to all rules "without requiring creation by any rule". That contradicts the 2026-11-24 ruling ("the rule creates the Queue"), allows every queue rule to run even when `Start()` never ran or failed its config bounds, and makes `requires: Queues.count = 0` always false (or, without it, lets `StartDeployment` create a second `Queue`).
7. **First position (`0` vs unspecified) and `Queue.latest` (`earliest_timestamp()`).**
   - `next_position: 0` (`form-1a`, `2a`, `2b`) and `next_position: initial_position()` (`form-1d`, zero-argument black box) both pass cleanly with identical obligations (+10).
   - Two other unspecified spellings were considered and not adopted: omitting `next_position:` from `Queue.created(...)` relies on a known Allium 3.6.1 checker blind spot (`docs/decisions/0025-caller-contract.md` line 273) rather than language-reference validity; passing `first_position` as a trigger parameter `Start(first_position)` turns an implementation choice into a caller input.
   - `latest: earliest_timestamp()` (zero-argument black box, per the 2026-12-10 Stop 1 ruling) passes cleanly in every passing form, with zero changes to any clock rule, temporal trigger or latest-time invariant.
8. **Keeping vs removing the five config invariants (`form-1a` vs `form-1e`).** Both exit `0` with zero diagnostics or findings. Keeping them (`form-1a`, 40 invariants, 249 obligations) preserves existing `invariant.ExpiryLimitPositive`..`DeadLetterTtlNonNegative` obligation tags in `crates/libpachinko/` and `double/pachinko_double/invariants.py`, restating what `StartDeployment` guarantees since no rule changes `config`. Removing them (`form-1e`, 35 invariants, 244 obligations) drops those five obligations and requires retagging every existing `// obligation: invariant.<ConfigBound>` test onto `rule-failure.StartDeployment.<n>`.
9. **Other options considered and ruled out (completeness check):**
   - *A `status: unstarted | started` transition on a pre-existing `given`/`default` `Queue` (without `Queue.created`):* violates the 2026-11-24 ruling ("the rule creates the Queue") and still forces `requires: queue.status = started` onto all 21 existing rules (same index shift as Form 2).
   - *Passing `queue` as a trigger parameter (`Publish(queue, ...)`, etc., validation rule 24's third option):* changes every trigger and surface signature for a single-queue deployment and still does not bind `queue` in the 3 temporal triggers or 9 top-level invariants.
   - *Removing `given` using `Queues.first` or a black box `the_queue(Queues)`:* `Queues.first` violates validation rule 58 (`.first` on unordered `Set`), and a black box still requires `Queues.count = 1` in every rule with the same 21-rule churn as Form 2.
   - *Putting `Start()` on an existing surface (`Publishing`, `Consuming`, `Timekeeping`):* none of those surfaces owns deployment lifecycle; a dedicated `surface Deployment` with no `facing` matches `Publishing` and `Timekeeping`.

### Step 3: the maintainer's answers

### Steps 4 to 8: the specification, the tests, the code, the double, the notes

### Adversarial reviews

### Verification
