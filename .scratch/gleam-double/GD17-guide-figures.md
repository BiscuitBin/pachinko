---
id: GD17
title: "Gleam double: figures for the guide"
status: todo
depends_on: []
parallel_with: []
branch: build-gleam-double
estimated_size: L
---

# GD17: Gleam double: figures for the guide

## Context

The facts below are those of commit `bd48a536095c8b0feee61317d51b627a3bee37d7`, and every
line number is a line at that commit. "R" is `gleam-double/README.md`, the reader's guide;
"M" is `docs/specs/pachinko.allium`. This ticket runs after GD15 in the series' one-writer
order; GD16 may have edited two sentences of R first (R:6 and R:313-315), and step 1 finds
each place again by its heading.

The guide holds no figure. `rg -c '^```mermaid' gleam-double/README.md` finds none (exit
1), and `rg -n -i 'mermaid|diagram|svg' gleam-double/README.md` finds nothing. The Python
double's guide gained 16 Mermaid blocks (`rg -c '^```mermaid' double/README.md`) in commit
`a148163234b71258a18a76a4d0560860b331c0a2`, whose message reads: "The rules and entity
tables become a cascade flowchart and a class diagram, the no-guard table folds into the
apply flowchart, and new Mermaid diagrams show the Pocket, Record and Lease lifecycles,
tick(), and a timeline and queue-order strip per scenario." That commit reached this
branch only with the merge `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`, after GD07 had
read `double/README.md` for the shape of a guide.

The Gleam guide has a section on each subject but one: it has no Lifecycles heading. Its
headings at the base (`rg -n '^#' gleam-double/README.md`, 23 lines):

| Subject | Section (line) |
| --- | --- |
| The apply flow | `## The specification's parts and where they live` (83), whose paragraph on the apply step is R:104-111 |
| The entities | `### Entities` (125) |
| The rule cascade | `### Rules` (151), the 32-row table at R:159-191 and the paragraph R:193-201 |
| Time, the tick and the orders | `## Time, identity and inspection` (255), a bullet list ending at R:317 |
| The walkthrough | `### The setting` (487), `### The common start` (562), `### Scenario A` (746), `### Scenario B` (847), `### Scenario C` (972), `### Scenario D` (1219) |

The engine the apply flow draws is this double's own:

- An effect returns a `Plan`: `Finish(state, events, answer)`, or a request, `Now`,
  `LeaseId` or `Position`, or `Impossible(reason)`
  (`gleam-double/src/pachinko_double/internal/rules.gleam:22-40`). `rules.run` dispatches
  every guard of the table (`:142-153`), answers by the table's `Otherwise` when none
  holds (`:170-175`), and follows the chosen row's plan (`:176-185`, `follow` at
  `:191-235`). A request for `now` is met from the outcome's cursor if it already holds
  one, and otherwise becomes a `NeedsNow` step (`:200-215`); a lease id always becomes
  `NeedsLeaseId` (`:216-219`); a position is the counter's value, which then advances
  (`:220-228`). `Finish` writes the counter and runs the events it emits, in order,
  through `world.chain` (`:229-232`, `emit` at `:239-250`).
- The apply step, `core.apply` (`gleam-double/src/pachinko_double/internal/core.gleam:55-93`),
  refuses an unknown publisher or consumer before any table (`:61-66`, `:111-126`), then
  runs the trigger's table through `rules.run` (`:130-132`). `chain` sends each event to
  its table (`:361-379`), and `conclude` runs the checker once over the state the chain
  left (`:312-320`).
- The owner, in the root module `gleam-double/src/pachinko_double.gleam`, takes one
  message at a time (`handle`, `:115-147`). On `Act` it drives the step with
  `rules.drive(core.apply(owner.state, trigger), owner.now, owner.lease_id)` (`:135`),
  which calls the injected clock for `NeedsNow` and the lease-id source for
  `NeedsLeaseId` (`rules.gleam:255-265`). It replies `Ok(Outcome(fired, answer))` and
  keeps the new state, or replies the failure and keeps the old one (`:136-145`). On
  `Tick` it reads the clock once and calls `core.tick` (`:125-131`).

Three checks read the guide:

- **The drift check** (`gleam-double/test/guide_test.gleam`). `open` (`:1007-1048`) gives
  a fence whose opening line is exactly ```` ```gleam ```` or names a path under `src/` a
  kind it checks; any other opening line that contains "gleam", in any case, is a fault;
  every other fence is `Skipped`, and `close` drops a skipped block unread (`:1058-1073`).
  Inside an open fence only the closing line is looked for (`step`, `:957-983`), and a
  fence that never closes is a fault (`:928-932`). A heading of level three or above ends
  the section it is in (`heading`, `:1078-1102`), and the setting, the common start and
  each scenario must have exactly one section holding all its walkthrough blocks. So a
  block fenced ```` ```mermaid ```` is neither checked nor a fault, wherever it sits, and
  a new heading of level three or above inside one of those six sections breaks the run.
- **The interface pin** reads the table under `### What is pub only for the tests`
  (`gleam-double/test/interface_test.gleam:1180`, `:1189-1197`) up to the next line that
  starts with `#`.
- **`just check-docs`** (`Justfile:394-396`) runs markdownlint, typos and lychee through
  `prek`, then `bg-validate-docs`. markdownlint lints `gleam-double/README.md`
  (`.markdownlint-cli2.jsonc` ignores only `gleam-double/build`) and asks a fence for a
  language, which `mermaid` is. typos reads the words inside a fence too. lychee runs
  `--offline` (`.pre-commit-config.yaml:150-162`); `lychee.toml` sets no option to read
  code blocks, so a link inside a fence is not checked (inference from lychee's default,
  not run). `bg-validate-docs` checks the pages `docs/manifest.yml` registers, and the
  guide is not one (`rg -n 'gleam-double' docs/manifest.yml` names only decision 0021).

Nothing in the repository validates Mermaid syntax or renders it: `rg -n -i mermaid
Justfile .pre-commit-config.yaml docs/reference/quality-gates.md` finds nothing, and
`just diagrams` (`Justfile:420-424`) redraws only the decision records' SVGs. The only
Mermaid blocks outside `double/README.md` are the ten in `double/SPEC-NOTES.md`, which use
`flowchart LR`, `flowchart TD` and `sequenceDiagram` (`rg -n -A1 '^```mermaid'
double/SPEC-NOTES.md`).

## Goal

The guide shows, in Mermaid figures drawn from this double's code, the apply flow, the
rule cascade, the lifecycles of a pocket, a record and a lease, a timeline for each of
Scenarios A to D, and the two orders: the one the specification states for one lease's
end and the one this double picks for one tick. Each figure is read against the code it
draws, and `just gleam-double` passes with the base's test count.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules (0) | none |
| Scenarios (0) | none |

## Decisions fixed in this ticket

The first group follows the series' rules. The builder does not reopen them.

- **The figures are drawn from this double, not copied.** The Mermaid source in
  `double/README.md` and the four `double/diagrams/*.svg` are off limits: the builder
  opens neither, and reads `double/README.md` for nothing at all. A figure is drawn from
  the Gleam code, the specification, the guide's own text and headings, and the commit
  messages quoted above.
- **No new dependency** (`AGENTS.md`, invariant 9), so no Mermaid validator or renderer is
  added. Each figure is verified by reading it, edge by edge, against the `path:line` its
  row below cites, by the structural probes in Verification, and by checkpoint 2's
  conformance lens. Whether GitHub renders each figure cannot be seen without a push;
  that is an open point, not a criterion.
- **Docs only, figures added.** No file under `gleam-double/src/` or `gleam-double/test/`
  changes. No prose, table or fenced block of the guide is removed or changed: each
  figure is added beside the text it draws, with one lead-in sentence. The test count is
  the base's and the coverage check stays strict at the base's counts (93, 32 and 35 at
  `bd48a53`).
- **The figures draw the double at this ticket's base.** The series index runs this
  ticket after GD15 and fixes no order against GD19 to GD24. If one of them is
  `status: done` at the base,
  step 1 corrects from the code each row below that its landing changed (the unknown-id
  gate and the join rules for GD19, and any rule it adds; a new Pull rule or a changed
  guard for GD20; a start rule for GD21; any rule GD22 adds; a key check or rule for
  GD23; a consumer-id check or rule, and the timelines' `cid`, for GD24), lists it under
  Departures, and changes the probes' word lists to match. A rule a landed tracker added
  is a node of the cascade, in its table's group, with the edges its code gives, and a
  rule it removed has none. The rule count is read from the guide's rule table at the
  base, not fixed here.

The second group is this ticket's own design.

- **Ten figures, and two types.** Each is a ```` ```mermaid ```` fence whose opening line
  is exactly that, and whose first line is `flowchart TD`, `flowchart LR` or
  `sequenceDiagram`, the types the repository's own Mermaid already uses. A label is a
  quoted string with no backtick; a line break in a label is `<br/>`. No figure holds a
  link.

  | Figure | Type | Where |
  | --- | --- | --- |
  | The apply flow | `flowchart TD` | `## The specification's parts and where they live`, after the paragraph that starts "There is one apply step" and before the no-guard table |
  | The pocket's lifecycle | `flowchart LR` | `### Lifecycles`, first |
  | The record's lifecycle | `flowchart LR` | `### Lifecycles`, second |
  | The lease's lifecycle | `flowchart LR` | `### Lifecycles`, third |
  | The rule cascade | `flowchart LR` | `### Rules`, after the paragraph that ends "for the six `Freed` rules." |
  | The two orders | `flowchart LR` | `## Time, identity and inspection`, after its bullet list |
  | Scenario A to D, one timeline each | `sequenceDiagram` | Directly under each `### Scenario` heading, before its first paragraph |

- **One new heading**, `### Lifecycles`, between `### Entities` and `### Rules`, outside
  every section the drift check reads. No other heading is added, and none of level three
  or above inside the setting, the common start or a scenario.
- **The lead-ins.** Each figure follows one sentence, fixed here:

  ```markdown
  The figure follows one trigger from the caller's call to the owner's reply. The owner
  supplies `now` and a lease id only when the step asks for one.
  ```

  ```markdown
  ### Lifecycles

  Three entities carry a status. Each arrow is a rule's effect, named as the rule, and
  read from the row's code. No rule removes a pocket or a lease: an ended lease stays, as
  G37 says. A record that leaves the state is consumed or dead-lettered.
  ```

  ```markdown
  The figure shows which table each event an effect emits is sent to. A clock trigger is
  reached only through `Tick`.
  ```

  ```markdown
  The figure sets the order the specification states for one lease's end beside the one
  this double picks for one tick.
  ```

  ```markdown
  The timeline starts from the common start: `c1` holds `k` at rank 1 under `lease-1`,
  `v3` waits behind it, and `early` is queued.
  ```

  The timeline's sentence is the same in all four scenario sections. Its `c1` stands for
  `cid`, the consumer id the common start's first `harness.pull` names at the base,
  which step 1 records: `c1` at `bd48a53` (`harness.pull(double, ConsumerId("c1"), 1)`,
  `gleam-double/README.md:642`). If GD24 has landed at the base, `cid` is the id its
  blocks then write there, and the sentence names it in place of `c1`.

### What each figure shows

Each row is one node or one edge, with the code that makes it so. The builder draws every
row, and nothing a row does not name; a row step 1 finds false is corrected from the code
and listed under Departures.

**The apply flow** (`flowchart TD`):

| From | To | Cite |
| --- | --- | --- |
| A caller's function of the root, one per trigger | `Act(trigger, reply)` in the owner's mailbox | `pachinko_double.gleam:264-266`, `:85-93` |
| The owner takes `Act` | `core.apply(state, trigger)` | `pachinko_double.gleam:133-135` |
| `core.apply` | `Refused(UnknownPublisher)` or `Refused(UnknownConsumer)`, when the id never joined | `core.gleam:61-66`, `:111-126` |
| `core.apply` | `rules.run` over the trigger's table | `core.gleam:130-132` |
| `rules.run` | `dispatch`, which evaluates every guard | `rules.gleam:142-153`, `:168` |
| `dispatch`, no guard holds | the table's `Otherwise`: `Refuses` gives `Refused`, `NothingHappens` goes on with no answer, `Defective` gives `Defect` | `rules.gleam:170-175` |
| `dispatch`, two or more hold | `GuardOverlap` | `rules.gleam:150-151` |
| `dispatch`, one holds | its effect's `Plan` | `rules.gleam:176-185` |
| `Now` | the cursor's `now` if it has one; otherwise the step `NeedsNow` | `rules.gleam:200-215` |
| `LeaseId` | the step `NeedsLeaseId` | `rules.gleam:216-219` |
| `Position` | the counter's value, and the counter advances | `rules.gleam:220-228` |
| `Impossible` | `Defect` | `rules.gleam:233` |
| `Finish(state, events, answer)` | each event, in order, through its table, back to `dispatch` | `rules.gleam:229-232`, `:239-250`; `core.gleam:361-388` |
| The chain is done | `conclude`: `invariants.check` over the snapshot; none broken gives the applied outcome, one or more gives `BrokenInvariant` | `core.gleam:312-320` |
| `NeedsNow`, `NeedsLeaseId` | `rules.drive` calls the owner's clock or lease-id source and resumes the step | `rules.gleam:255-265`; `pachinko_double.gleam:135` |
| An applied outcome | reply `Ok(Outcome(fired, answer))`; the owner keeps the new state | `pachinko_double.gleam:136-140` |
| A failure | reply the failure; the owner keeps the state it had | `pachinko_double.gleam:141-144` |

**The rule cascade** (`flowchart LR`). Every rule of R's rule table at the base is a
node, inside a group for its table (32 rules at `bd48a53`; the `rules` program in
Verification reads the base's, and a rule a landed tracker added has its node too); the clock's three tables hang off `Tick`.

| From | To | Cite |
| --- | --- | --- |
| `PublishNewKey`, `Supersede`, `DeferBehindHeldVersion` | the `PocketTouched` table: `ReviveIdlePocket`, `ReviveParkedPocket` | `internal/publish.gleam:176`, `:211`, `:262`; `:316`, `:325` |
| `PullWithinLease`, `PullClaimsFrontPocket`, through `hand_out` | the `Handed` table: `HoldRecord`, once per record handed | `internal/pull.gleam:85-89`; step 1 names which rows call `hand_out` |
| `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`, through `lease_end.end` | the `Freed` table's six rules, once per held record, smallest position first | `internal/settle.gleam:415`, `:448`; `internal/lease_end.gleam:52-71` |
| `Tick` | `LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays` | `core.gleam:209-235` |
| `LeaseLapses` | the `LeaseLapsed` table: `LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront`, `LeaseExpiryIdlesEmptyPocket` | `internal/expiry.gleam:85`; `:133`, `:150`, `:166` |
| The three expiry rules, through `lease_end.end` | the `Freed` table | `internal/expiry.gleam:192` |
| `PublisherJoins`, `ConsumerJoins`, `PublishIntoNewPocket`, `DropStalePublish`, `PullFindsNoPocket`, the four mark rules, `Renew` | no event | step 1 confirms each `Finish` emits `[]` |

**The lifecycles** (each `flowchart LR`). Node names are the status constructors of
`gleam-double/src/pachinko_double/model.gleam`: `PocketStatus` (`:30-35`), `RecordStatus`
with `Mark` (`:49-66`) and `LeaseStatus` (`:116-120`). No rule removes a pocket or a
lease: every write to `state.pockets` or `state.leases` under `internal/` appends or
replaces (`rg -n 'pockets: |leases: ' gleam-double/src/pachinko_double/internal`,
eleven lines: appends at `internal/publish.gleam:144` and `internal/pull.gleam:186`, the
rest `model.replace_pocket`, `model.replace_lease` or a `list.map`), which is what the
Lifecycles lead-in says.

| Entity | From | To | Rule | Cite |
| --- | --- | --- | --- | --- |
| Pocket | start | `PocketQueued` | `PublishIntoNewPocket` | `internal/publish.gleam:128` |
| Pocket | `PocketQueued` | `PocketLeased` | `PullClaimsFrontPocket` | `internal/pull.gleam:181` |
| Pocket | `PocketLeased` | `PocketQueued` | `ReleaseRequeuesPocket`, `LeaseExpiryKeepsPocketAtFront` | `internal/settle.gleam:419`; `internal/expiry.gleam:150` |
| Pocket | `PocketLeased` | `PocketIdle` | `ReleaseIdlesEmptyPocket`, `LeaseExpiryIdlesEmptyPocket` | `internal/settle.gleam:449`; `internal/expiry.gleam:166` |
| Pocket | `PocketLeased` | `PocketParked` | `LeaseExpiryParksPocket` | `internal/expiry.gleam:133` |
| Pocket | `PocketIdle` | `PocketQueued` | `ReviveIdlePocket` | `internal/publish.gleam:316`, `:359` |
| Pocket | `PocketParked` | `PocketQueued` | `ReviveParkedPocket` | `internal/publish.gleam:325`, `:359` |
| Record | start | `RecordQueued` | `PublishIntoNewPocket`, `PublishNewKey` | `internal/publish.gleam` |
| Record | `RecordQueued` | `RecordQueued`, the loser shed | `Supersede` | `internal/publish.gleam` |
| Record | `RecordQueued` | `RecordHeld`, `Unsettled` | `HoldRecord` | `internal/pull.gleam` |
| Record | `RecordHeld`, `Unsettled` | `RecordHeld`, `Acked` or `Nacked` | `AckMarksRecord`, `NackMarksRecord` | `internal/settle.gleam` |
| Record | `RecordHeld` | `RecordHeld` with a version deferred | `DeferBehindHeldVersion`, `Supersede` | `internal/publish.gleam` |
| Record | `RecordHeld`, `Unsettled` | `RecordQueued` | `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion` | `internal/lease_end.gleam` |
| Record | `RecordHeld`, `Acked` | gone, or `RecordQueued` with the deferred version | `ConsumeAckedRecord`, `ConsumeAckedVersionQueueDeferred` | `internal/lease_end.gleam` |
| Record | `RecordHeld`, `Nacked` | gone to a dead letter, or `RecordQueued` with the deferred version | `DeadLetterNackedRecord`, `DeadLetterNackedVersionQueueDeferred` | `internal/lease_end.gleam` |
| Lease | start | `LeaseActive` | `PullClaimsFrontPocket` | `internal/pull.gleam:179` |
| Lease | `LeaseActive` | `LeaseActive`, `expires_at` moved | `PullWithinLease`, `Renew`, and each mark row that calls `extend` | `internal/pull.gleam:136`; `internal/settle.gleam:71-73`, its callers |
| Lease | `LeaseActive` | `LeaseReleased(ended_at)` | `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket` | `internal/lease_end.gleam:58-61`; `internal/settle.gleam:415`, `:448` |
| Lease | `LeaseActive` | `LeaseExpired(ended_at)` | the three expiry rules | `internal/lease_end.gleam:58-61`; `internal/expiry.gleam:192` |

The record rows without a line number are fixed at step 1, which reads each row's effect
and writes its line into `ai_tmp/gd/GD17/edges.md`; the figure's edges are that file's.
A record's guard that splits a rule's cases (deferred or not) is read from the row.

**The timelines** (each `sequenceDiagram`). Participants: `test`, which plays `cid`;
`owner`; and `clock`, the fake. A time is a note over `clock` written exactly `t = N`. A
trigger is a message from `test` to `owner`, and its reply a message back naming the
rules fired, in the order the walkthrough asserts them. From R's blocks at the base:

| Scenario | Times and triggers, with the rules each fired |
| --- | --- |
| A | `t = 20`, `ack k`: `AckMarksRecord`. `t = 50`, `release lease-1`: `ReleaseRequeuesPocket`, `ConsumeAckedVersionQueueDeferred` |
| B | `t = 20`, `nack k`: `NackMarksRecord`. `t = 1020`, `tick`: `LeaseLapses`, `LeaseExpiryKeepsPocketAtFront`, `DeadLetterNackedVersionQueueDeferred` |
| C | `t = 15`, `publish between`: `PublishNewKey`. `t = 18`, `publish k rank 5`: `Supersede`. `t = 20`, `nack k`: `NackMarksRecord`. `t = 50`, `release lease-1`: `ReleaseRequeuesPocket`, `DeadLetterNackedVersionQueueDeferred` |
| D | `t = 1000`, `tick`: `LeaseLapses`, `LeaseExpiryKeepsPocketAtFront`, `SupersedeUnsettledHeldVersion` |

Each timeline may end with one note on what the walkthrough's last block shows (where `k`
stands and what the shed queues hold), in words the block's assertions bear out.

**The two orders** (`flowchart LR`), two groups side by side:

| Group | Nodes, in order | Cite |
| --- | --- | --- |
| One lease's end: the specification's order, `HeldRecordsOldestFirst` | the ending rule calls `lease_end.end`; the pocket's held records, smallest position first; one `Freed` per record in that order; the entries that end creates, created in that order | `internal/lease_end.gleam:52-71` (`model.oldest_first`); M:825-829, M:1191-1195 |
| One tick: this double's order, `impl-choice` (G57), which the specification does not state and T41 investigates | `Tick` reads `now` once; due lapses, smallest `expires_at` first, ties in creation order, each its own outcome; then due superseded records, in the order they were appended to the superseded queue; then due dead letters, in the order they were appended, each at its lease's end, which need not be `nacked_at` order; a failure stops the tick and keeps what ran before it (G59). Neither decay order is ruled: the capacity order of `NeverRefusedForCapacity` (oldest `shed_at`, then oldest `nacked_at`) is not the decay order, and the figure does not say it is | `core.gleam:209-235`, `:164-190`; the appends at `internal/publish.gleam:111`, `internal/lease_end.gleam:256`, `:324`, `:353` |

The guide cites the specification by name, not by line: the first group names
`HeldRecordsOldestFirst` and the Lease end comment.

## Non-goals

- No change under `gleam-double/src/`, `gleam-double/test/`, `gleam-double/SPEC-NOTES.md`,
  `docs/`, `tickets/`, `crates/` or `double/`, and none to the `Justfile`.
- Four kinds of figure the Python guide has are left out on purpose, not deferred:
  - No class diagram of the entities. The table under `### Entities` names each entity
    and its fields, and a second statement of them in Mermaid has no check that holds
    the two together.
  - No figure of the setting or the common start, and no queue-order strip per
    scenario. The walkthrough's `gleam` blocks state that state and each scenario's
    queue order, and the drift check holds them to the code; a strip would restate them
    where nothing checks it. A timeline's closing note may say where `k` stands.
  - No figure of a tick on its own. The two orders' tick group draws `core.tick`'s
    stages, and the apply flow draws the owner; a third figure would repeat them.
- No SVG, no `gleam-double/diagrams/` directory, and no image link.
- No prose, table or fenced block of the guide is changed or removed.
- No figure claims an order, an answer or a rule the code does not hold, and none draws a
  ruling that is not in the module.

## Shared rules

Shared rules 1 to 6 bind this ticket as `.scratch/gleam-double/GD07-close-out.md` writes
them under "Shared rules (GD01 to GD07)", with rule 4's second sentence as
`.scratch/gleam-double/GD08-front-door.md` restates it under "Shared rules". They are not
copied here. Rule 3's coverage check stays strict at the base's counts (93, 32 and 35 at
`bd48a53`). Two deltas:

- **Rule 1's "four rulings".** Since the merge `e92abc11a26afe5e5dbfd73982647e0cc05d73d0`,
  the rulings that bind are the specification as it stands at this ticket's base, plus
  the dated rulings in `double/SPEC-NOTES.md:40-95`, and, if GD16 has landed by this
  ticket's base, the record under "The maintainer's rulings, followed" in
  `gleam-double/SPEC-NOTES.md`. Rule 1 is not rewritten.
- **Rule 1's independence.** `double/SPEC-NOTES.md` is input. `double/pachinko_double/`
  and `double/tests/` are never read. `double/README.md` is read for nothing in this
  ticket, not even its headings: its Mermaid source and `double/diagrams/*.svg` are off
  limits. Evidence from a base commit comes from `git log -1 --format=%B <sha>` or
  `git show --stat --format= <sha>`, never a patch that prints Python.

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
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD17-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD17-<n>/log-<lens>.txt 2>&1
  ```

  Findings are Codex's last message, copied to `findings-<lens>.md` with
  `Source: last-message` as its first line. The runner polls on the process id or on
  `GD17-<n>/last-<lens>.md`, never the bare file name. A usage-limit ending is an
  incomplete lens; the builder stops and asks the user.
- **Two checkpoints.** Checkpoint 1 at step 2, on `ai_tmp/gd/GD17/edges.md` before any
  edit. Checkpoint 2 at step 7, on the uncommitted diff. The lenses are conformance and
  breakage. The conformance brief names this ticket's "What each figure shows" and the
  cited code as the thing each figure must match, edge by edge, and says that the Python
  guide's figures are off limits to the reviewer too. The breakage brief asks what a
  figure breaks: the drift check, the interface pin's table, a section's bounds, a
  `just check-docs` hook.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/README.md` | shared, own lines | The ten figures, the `### Lifecycles` heading and the lead-ins |
| `.scratch/gleam-double/GD17-guide-figures.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD17's Status cell |

The counts and their commands, at the base:

| What | Count | Command |
| --- | --- | --- |
| Mermaid fences in the guide | 0 | `rg -c '^```mermaid' gleam-double/README.md` (exit 1) |
| Headings of level one to three in the guide | 23 | `rg -c '^#{1,3} ' gleam-double/README.md` |
| Rules in the guide's rule table | 32 at `bd48a53`; the base's, read by the probe | the `rules` program in Verification |
| Items each timeline must hold (times and rule names), A to D | 5, 6, 9, 4 | the `timeline` program in Verification |

## Steps

Evidence goes under `ai_tmp/gd/GD17/`. Each quoted output is headed by the full commit id
and, before the commit, "with uncommitted changes".

1. **Base, baseline and edges.** Record the base's full commit id. If `.pixi/`, `.tools/`
   or `gleam-double/build/packages/` is missing, run `just initialize` and
   `just gleam-double-deps` (network, authorised by this step). Run `just check` and
   `just gleam-double` on the untouched worktree; quote each one's last line and the line
   `N tests run, N passed`, and record N as `count`, and `cid` as "The lead-ins" says,
   read from the base's common start. Rerun the counts of "Files touched".
   Read each row of "What each figure shows" against its cite and write
   `ai_tmp/gd/GD17/edges.md`: every edge with its `path:line` as found, the record rows'
   lines filled in, the rows that call `hand_out` and `extend` named, and any row found
   false. Say whether any of GD19 to GD24 is `status: done` at the base, and if one is,
   which rows and probe word lists change ("Decisions fixed").
2. **Checkpoint 1** (conformance and breakage, on `edges.md`). Questions:
   - Is any edge not what its cited line does, or missing from the code's paths?
   - Does any figure draw an order, an answer or a ruling the code or the module does not
     hold?
   - Would any placement break the drift check or the interface pin?
3. **Red: the probes fail on the base.** Run Verification's part B, with `base` and `cid` set, on
   the untouched tree. Quote the first assertion that fails: it is the figures probe's
   second `test`, whose `probe` is empty.
4. **The engine's figures.** Add the apply flow, the `### Lifecycles` section with its
   three figures, and the rule cascade, each with its lead-in. Run `just gleam-double`.
5. **The time figures.** Add the two orders and the four timelines, each with its
   lead-in. Run `just gleam-double` and confirm its count is `count`; run
   `just check-docs`.
6. **The probes pass.** Run Verification's parts A and B on the uncommitted tree, and
   quote them; part C waits for the work commit.
   Then read each figure once more against `edges.md` and write, figure by figure, what
   was compared, into `ai_tmp/gd/GD17/read.md`.
7. **Checkpoint 2** (conformance and breakage, before the commit). Questions:
   - Does each figure match its rows in "What each figure shows", and nothing more?
   - Does any label need a character Mermaid treats as syntax unquoted?
   - Did any gleam block, table or sentence of the guide change?
   - Could a probe in Verification pass while a figure is wrong?
8. **Commit and hand back.** Commit the work on `branch:`. Run Verification's parts A, B
   and C at that commit and quote them, headed by the full commit id. Set `status: done` here and in
   `.scratch/gleam-double/README.md`, write the hand-back notes, and commit them as the
   record: the work and the record are the series' two commits per ticket (shared rule
   6). **Stop** before pushing, opening a pull request or merging: each needs the user's
   go-ahead (`tickets/CONVENTIONS.md` §11).

## Acceptance criteria

- The guide holds ten Mermaid fences, each opened by exactly ```` ```mermaid ```` and
  first-lined with the type its row of "Decisions fixed" gives, in the sections that row
  names, in the order the table lists them.
- `### Lifecycles` is the one new heading, between `### Entities` and `### Rules`.
- The cascade names, each as a whole word, every rule of R's rule table at the base (32
  at `bd48a53`); each lifecycle names its status constructors and the rules its rows
  give; each timeline holds every time and every rule name its scenario's blocks assert,
  in the order they assert them; the two orders name `HeldRecordsOldestFirst`, G57 and
  T41.
- Every lead-in is in the guide as given, up to wrapping, with the timeline's `c1` read
  as `cid`; the timeline's lead-in is there four times, once in each of the sections
  `### Scenario A` to `### Scenario D`.
- `ai_tmp/gd/GD17/edges.md` and `read.md` record each figure's edges against the code.
- No line inside a `gleam` fence of the guide changes, and no file other than the guide
  changes in the work commit.
- `just gleam-double` exits 0 with the coverage check strict at the base's counts (93, 32
  and 35 at `bd48a53`), and its count is the base's.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Three parts, run in one `sh` session from the repository root, in order; each starts with
`set -eu`, which stops it at the first command that fails. Part A is the gate and its
count, part B the content probes, and part C what holds only at the work commit. Step 3
runs part B alone, step 6 parts A and B, step 8 all three. `base`, `count` and `cid`
are set before part A runs. Only `printf` feeds a pipe. Each program is first run on a hand-made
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
guide=gleam-double/README.md
ticket=.scratch/gleam-double/GD17-guide-figures.md
text=$(cat "$guide")
old=$(git show "$base:$guide")

# The figures: each fence's section, by the heading it sits under, and its first
# line. A fence opened any other way is reported as
# such. The control holds a mermaid fence, a gleam fence, a fence whose opener
# carries more after mermaid, and a heading inside a fence that must not count.
figures='
/^```/ { if (!inb) { inb = 1; first = 0; if ($0 == "```mermaid") first = 1; else if ($0 ~ /^```[[:space:]]*mermaid/) printf "bad opener;"; next } else { inb = 0; next } }
inb && first { printf "%s|%s;", sec, $0; first = 0; next }
!inb && /^(#|##|###) / { sec = $0 }'
probe=$(printf '%s\n' '## The specification' '```mermaid' 'flowchart TD' '# not a heading' '```' '```gleam' 'x' '```' '### Rules' '```mermaid title' 'flowchart LR' '```' | awk "$figures")
test "$probe" = "## The specification|flowchart TD;bad opener;"
probe=$(awk "$figures" "$guide")
test "$probe" = "## The specification's parts and where they live|flowchart TD;### Lifecycles|flowchart LR;### Lifecycles|flowchart LR;### Lifecycles|flowchart LR;### Rules|flowchart LR;## Time, identity and inspection|flowchart LR;### Scenario A: an acked version is consumed at the lease's end, and the deferred one queued at its arrival position|sequenceDiagram;### Scenario B: a nacked version is dead-lettered at the lease's end, and the deferred one queued at its arrival position|sequenceDiagram;### Scenario C: v3 is shed when v5 arrives; v1, nacked, is dead-lettered at the end; v5 takes v3's arrival position|sequenceDiagram;### Scenario D: an unsettled held version is superseded at the lease's end, and the newer version takes its position|sequenceDiagram;"

# One heading more than at the base, and it is Lifecycles, between Entities and
# Rules.
heads_old=$(printf '%s\n' "$old" | rg -c '^#{1,3} ')
heads_new=$(rg -c '^#{1,3} ' "$guide")
test "$heads_new" -eq $((heads_old + 1))
order=$(rg -n '^### (Entities|Lifecycles|Rules)$' "$guide")
names=$(printf '%s\n' "$order" | awk -F: '{ printf "%s;", $2 }')
test "$names" = "### Entities;### Lifecycles;### Rules;"

# The rule names, from the guide's rule table, which this ticket does not change: the
# table now and at the base name the same rules. The control holds a row, the header
# and a row under another heading.
rules='
/^(#|##|###) / { s = ($0 == "### Rules") }
s && /^\| `/ { split($0, c, "|"); v = c[2]; gsub(/[ `]/, "", v); printf "%s ", v }'
probe=$(printf '%s\n' '### Rules' '| Rule | Trigger |' '| `Renew` | `Renew` |' '### Invariants' '| `X` | y |' | awk "$rules")
test "$probe" = "Renew "
names=$(awk "$rules" "$guide")
names_base=$(printf '%s\n' "$old" | awk "$rules")
test "$names" = "$names_base"
n=$(printf '%s\n' "$names" | awk '{ print NF }')
test "$n" -ge 1

# `block` prints the text of the k-th mermaid fence under a heading, as one line.
block='
/^```/ { if (!inb) { inb = 1; m = ($0 == "```mermaid"); if (m && sec == h) k++; next } else { inb = 0; m = 0; next } }
inb && m && sec == h && k == want { printf "%s ", $0 }
!inb && /^(#|##|###) / { sec = $0; k = 0 }'
probe=$(printf '%s\n' '### Lifecycles' '```mermaid' 'one' '```' '```mermaid' 'two A' 'B' '```' '### Rules' '```mermaid' 'three' '```' | awk -v h='### Lifecycles' -v want=2 "$block")
test "$probe" = "two A B "
# `holds` counts how many of the words given are missing from a text, each as a whole
# token: a token is a run of letters, digits, `_` and `.`, its trailing dots dropped,
# so `Supersede` is not found inside `SupersedeUnsettledHeldVersion`.
holds() {
  printf '%s\n' "$1" | awk -v words="$2" '{ t = t " " $0 } END { nt = split(t, tok, /[^A-Za-z0-9_.]+/); for (i = 1; i <= nt; i++) { x = tok[i]; sub(/\.+$/, "", x); has[x] = 1 } n = split(words, w, " "); for (i = 1; i <= n; i++) if (!(w[i] in has)) miss++; print miss + 0 }'
}
probe=$(holds 'a Renew b' 'Renew Ack')
test "$probe" -eq 1
probe=$(holds 'SupersedeUnsettledHeldVersion "core.apply."' 'Supersede core.apply')
test "$probe" -eq 1
probe=$(holds 'Refused(UnknownPublisher) core.apply.' 'Refused UnknownPublisher core.apply')
test "$probe" -eq 0

cascade=$(awk -v h='### Rules' -v want=1 "$block" "$guide")
miss=$(holds "$cascade" "$names")
test "$miss" -eq 0
pocket=$(awk -v h='### Lifecycles' -v want=1 "$block" "$guide")
miss=$(holds "$pocket" "PocketQueued PocketLeased PocketIdle PocketParked PublishIntoNewPocket PullClaimsFrontPocket ReleaseRequeuesPocket LeaseExpiryKeepsPocketAtFront ReleaseIdlesEmptyPocket LeaseExpiryIdlesEmptyPocket LeaseExpiryParksPocket ReviveIdlePocket ReviveParkedPocket")
test "$miss" -eq 0
record=$(awk -v h='### Lifecycles' -v want=2 "$block" "$guide")
miss=$(holds "$record" "RecordQueued RecordHeld Unsettled Acked Nacked PublishIntoNewPocket PublishNewKey Supersede DeferBehindHeldVersion HoldRecord AckMarksRecord NackMarksRecord RequeueUnsettledRecord SupersedeUnsettledHeldVersion ConsumeAckedRecord ConsumeAckedVersionQueueDeferred DeadLetterNackedRecord DeadLetterNackedVersionQueueDeferred")
test "$miss" -eq 0
lease=$(awk -v h='### Lifecycles' -v want=3 "$block" "$guide")
miss=$(holds "$lease" "LeaseActive LeaseReleased LeaseExpired PullClaimsFrontPocket PullWithinLease Renew ReleaseRequeuesPocket ReleaseIdlesEmptyPocket LeaseExpiryParksPocket LeaseExpiryKeepsPocketAtFront LeaseExpiryIdlesEmptyPocket")
test "$miss" -eq 0
apply=$(awk -v h="## The specification's parts and where they live" -v want=1 "$block" "$guide")
miss=$(holds "$apply" "core.apply dispatch Refused GuardOverlap NothingHappens Defect NeedsNow NeedsLeaseId Position Finish conclude BrokenInvariant rules.drive Outcome UnknownPublisher UnknownConsumer")
test "$miss" -eq 0
orders=$(awk -v h='## Time, identity and inspection' -v want=1 "$block" "$guide")
miss=$(holds "$orders" "HeldRecordsOldestFirst Freed G57 G59 T41 LeaseLapses SupersededRecordDecays DeadLetterDecays")
test "$miss" -eq 0

# Each timeline holds every time, as `t = N`, and every rule name its section's
# gleam blocks assert, as whole tokens and in the order the blocks assert them: each
# item is looked for after the one before it. It prints, per scenario, how many items
# it looked for and how many are missing. The first control's scenario asserts one
# time and two rules, and its timeline lacks one rule. In the second, scenario A's
# timeline puts the rule before the time, and scenario C's names
# `SupersedeUnsettledHeldVersion` where the block asserts `Supersede`. The third holds
# every item in order.
timeline='
BEGIN { n = split(names, nm, " "); for (i = 1; i <= n; i++) isrule[nm[i]] = 1 }
/^```/ { if (!inb) { inb = 1; kind = "o"; if ($0 == "```gleam") kind = "g"; if ($0 == "```mermaid") kind = "m"; next } else { inb = 0; next } }
!inb && /^(#|##|###) / { sc = ""; if ($0 ~ /^### Scenario [A-D]:/) { sc = substr($0, 14, 1); order[++k] = sc }; next }
inb && sc != "" && kind == "m" { mer[sc] = mer[sc] " " $0 }
inb && sc != "" && kind == "g" {
  line = $0
  if (match(line, /set_time\(double\.clock, [0-9]+\)/)) { s = substr(line, RSTART, RLENGTH); gsub(/[^0-9]/, "", s); want[sc] = want[sc] ";t = " s }
  while (match(line, /"[A-Z][A-Za-z]+"/)) { w = substr(line, RSTART + 1, RLENGTH - 2); if (w in isrule) want[sc] = want[sc] ";" w; line = substr(line, RSTART + RLENGTH) }
}
END { for (j = 1; j <= k; j++) { c = order[j]; t = mer[c]; gsub(/t = /, "t=", t); nt = split(t, tok, /[^A-Za-z0-9_=]+/)
  m = split(substr(want[c], 2), wl, ";"); miss = 0; p = 1
  for (i = 1; i <= m; i++) { w = wl[i]; gsub(/ = /, "=", w); q = p; while (q <= nt && tok[q] != w) q++; if (q > nt) miss++; else p = q + 1 }
  printf "%s:%d:%d ", c, m, miss } }'
probe=$(printf '%s\n' '### Scenario A: x' '```mermaid' 'Note over clock: t = 20' 'test->>owner: ack' 'owner-->>test: AckMarksRecord' '```' '```gleam' '  harness.set_time(double.clock, 20)' '    == fired(["AckMarksRecord", "Renew"])' '```' | awk -v names="AckMarksRecord Renew" "$timeline")
test "$probe" = "A:3:1 "
probe=$(printf '%s\n' '### Scenario A: x' '```mermaid' 'owner-->>test: AckMarksRecord' 'Note over clock: t = 20' '```' '```gleam' '  harness.set_time(double.clock, 20)' '    == fired(["AckMarksRecord"])' '```' '### Scenario C: y' '```mermaid' 'Note over clock: t = 18' 'owner-->>test: SupersedeUnsettledHeldVersion' '```' '```gleam' '  harness.set_time(double.clock, 18)' '    == fired(["Supersede"])' '```' | awk -v names="AckMarksRecord Supersede" "$timeline")
test "$probe" = "A:2:1 C:2:1 "
probe=$(printf '%s\n' '### Scenario A: x' '```mermaid' 'Note over clock: t = 20' 'owner-->>test: AckMarksRecord' 'Note over clock: t = 50' 'owner-->>test: ReleaseRequeuesPocket, ConsumeAckedVersionQueueDeferred' '```' '```gleam' '  harness.set_time(double.clock, 20)' '    == fired(["AckMarksRecord"])' '  harness.set_time(double.clock, 50)' '    == fired(["ReleaseRequeuesPocket", "ConsumeAckedVersionQueueDeferred"])' '```' | awk -v names="AckMarksRecord ReleaseRequeuesPocket ConsumeAckedVersionQueueDeferred" "$timeline")
test "$probe" = "A:5:0 "
probe=$(awk -v names="$names" "$timeline" "$guide")
test "$probe" = "A:5:0 B:6:0 C:9:0 D:4:0 "

# The lead-ins are in the guide, up to wrapping, each block's `c1` read as `cid`.
# It prints the blocks, how many are found, how many times the timeline's lead-in
# is found whole, and then, for each `### Scenario` section outside a fence, in
# order, its letter and how many times that lead-in is found whole in it. The
# first control wraps one block and lacks the other; in the second, the
# timeline's lead-in is found once with `cid` and not with `c1`. In the third, it
# is twice under Scenario A and not under B, and a `### Scenario C` line inside a
# fence opens no section: it prints `1 1 2 A:2 B:0`, which the guide's
# assertion rejects.
test -n "$cid"
fixed='
function norm(s) { gsub(/[[:space:]]+/, " ", s); sub(/^ /, "", s); sub(/ $/, "", s); return s }
function count(t, s,   c, p) { c = 0; while ((p = index(t, s)) > 0) { c++; t = substr(t, p + length(s)) } return c }
/^=== the targets$/ { targets = 1; next }
!targets && /^[[:space:]]*```markdown$/ { b++; inb = 1; next }
!targets && inb && /^[[:space:]]*```$/ { inb = 0; next }
!targets && inb { line = $0; gsub(/`c1`/, "`" cid "`", line); blk[b] = blk[b] " " line; next }
targets && /^```/ { tf = !tf }
targets && !tf && /^(#|##|###) / { sc = ""; if ($0 ~ /^### Scenario [A-D]:/) { sc = substr($0, 14, 1); order[++k] = sc } }
targets { text = text " " $0; if (sc != "") sect[sc] = sect[sc] " " $0 }
END { text = norm(text)
  for (i = 1; i <= b; i++) { s = norm(blk[i]); if (index(text, s)) f++
    if (index(s, lead) == 1) { n += count(text, s); for (j = 1; j <= k; j++) per = per " " order[j] ":" count(norm(sect[order[j]]), s) } }
  print b + 0, f + 0, n + 0 per }'
lead='The timeline starts from the common start'
probe=$(printf '%s\n' '  ```markdown' '  one two' '  ```' '```markdown' 'three' '```' '=== the targets' 'x one' 'two y' | awk -v cid=c1 -v lead="$lead" "$fixed")
test "$probe" = "2 1 0"
probe=$(printf '%s\n' '```markdown' 'The timeline starts from the common start: `c1` holds k.' '```' '```markdown' 'one two' '```' '=== the targets' '### Scenario A: x' 'The timeline starts from the common start: `u-9` holds' 'k. The timeline starts from the common start: `c1` holds k.' 'one three' | awk -v cid=u-9 -v lead="$lead" "$fixed")
test "$probe" = "2 1 1 A:1"
probe=$(printf '%s\n' '```markdown' 'The timeline starts from the common start: `c1` holds k.' '```' '=== the targets' '### Scenario A: x' 'The timeline starts from the common start: `c1` holds k.' 'The timeline starts from the common start: `c1` holds k.' '### Scenario B: y' 'Wrong lead-in.' '```gleam' '### Scenario C: z' '```' | awk -v cid=c1 -v lead="$lead" "$fixed")
test "$probe" = "1 1 2 A:2 B:0"
body=$(cat "$ticket")
probe=$(printf '%s\n=== the targets\n%s\n' "$body" "$text" | awk -v cid="$cid" -v lead="$lead" "$fixed")
test "$probe" = "5 5 4 A:1 B:1 C:1 D:1"

# No line inside a gleam fence changed. The control: the program prints a gleam
# block's lines and not a mermaid block's.
gleam='/^```/ { if (!inb) { inb = 1; g = ($0 ~ /gleam/); next } else { inb = 0; next } } inb && g { print }'
probe=$(printf '%s\n' '```gleam' 'a' '```' '```mermaid' 'b' '```' | awk "$gleam")
test "$probe" = "a"
before=$(printf '%s\n' "$old" | awk "$gleam")
after=$(awk "$gleam" "$guide")
test "$before" = "$after"

dumps=$(find gleam-double -name erl_crash.dump -print)
test -z "$dumps"
just check-docs
```

Part C, at the work commit:

```sh
set -eu
guide=gleam-double/README.md
# The work commit changes the guide alone, and only adds lines to it.
changed=$(git diff --name-only "$base")
test "$changed" = "$guide"
numstat=$(git diff --numstat "$base" -- "$guide")
deleted=$(printf '%s\n' "$numstat" | awk '{ print $2 }')
test "$deleted" -eq 0
just check
status=$(git status --short)
test -z "$status"
```

The probes hold the figures' structure, their names as whole words and each timeline's
order, not their meaning: a figure that names every rule and draws a wrong edge passes
them. The edges are held by step 1's and step 6's reading against the code, recorded in
`edges.md` and `read.md`, and by checkpoint 2. Part C runs at the work commit, before
the record commit.
The builder runs each control first, and corrects a program, saying so under Departures,
if one does not behave as written.

## Hand-back notes

Written by the builder.

## Open points

- **Rendering.** Nothing in the repository renders Mermaid, and GitHub's renderer is seen
  only after a push, which needs the user's go-ahead. A figure that does not render is
  fixed in a follow-up commit once one is seen.
- **Figures that later tickets must redraw.** Each base ticket's `GD` counterpart changes
  what a figure draws, and its builder redraws it. In either order the cascade ends with
  one node per rule of the guide's rule table: a tracker that lands after this ticket
  adds a node, in its table's group with the edges its code gives, for each rule it
  adds, removes the node of each rule it removes, and renames a renamed one; one that
  landed before it is drawn by this ticket's step 1 ("Decisions fixed"):
  - GD19 (T45, drop joining): the apply flow's unknown-id gate (`core.gleam:61-66`,
    `:111-126`), the cascade's two join tables, removed, a node for any rule it adds,
    and the lead-in's join wording if any.
  - GD20 (T46): if the gap lands as a fourth Pull rule, a node for it in the Pull group,
    with its edge to the `Handed` table if it calls `hand_out`; otherwise the cascade's
    `PullClaimsFrontPocket` case only if its node carries the guard.
  - GD21 (T47): a node for the start rule is added to the cascade, in its table's group,
    the apply flow's start draws it, and the coverage count moves.
  - GD22 (T39): the pocket's lifecycle gains the first-service standing, the cascade a
    node for any rule T39 adds (the listing too, if it lands as a `rule`), and the two
    orders nothing.
  - GD23 (T48, the keys' format): the cascade a node for any rule it adds, which is
    only T43's form for a named refusal if that form is a rule. A format guard on the
    Publish rows (and on the ack and nack rows, if T48's point 5 says so) moves no node
    or edge: the apply flow's no-guard edge already draws each table's `Otherwise`.
    Key types that refuse at construction stop a key before any trigger, which no
    figure draws, and a check at the service edge alone changes nothing here. The
    lifecycles and the timelines are untouched: a refusal changes nothing, and the
    walkthrough's keys are already in the format.
  - GD24 (T49, the consumer id as a UUID; after GD19, on the figures GD19 redrew): the
    cascade a node for any rule it adds, as for GD23. A guard on the consumer rows and
    the lease read, if the id stays text, moves no node or edge, and a parse or a
    16-byte constructor that refuses stops an id before any trigger, which no figure
    draws. The timelines and their lead-in name `c1`, which GD24 rewrites in the
    guide's blocks: each is redrawn with the id the blocks then hold, and part B's
    lead-in probe then runs with `cid` set to it.
  - A follow-up of T40 (an idle pocket's position) changes the pocket's lifecycle labels;
    one of T41 or T42 may change the two orders' tick group.
