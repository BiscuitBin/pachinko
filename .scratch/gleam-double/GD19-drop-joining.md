---
id: GD19
title: "Gleam double: drop joining, following T45"
status: todo
depends_on: [GD16]
parallel_with: []
branch: build-gleam-double
estimated_size: XL
---

# GD19: Gleam double: drop joining, following T45

## Context

`tickets/T45-drop-joining.md` lands the maintainer's ruling of 2026-11-24: joining is
dropped, for publishers and for consumers. It removes the rules `PublisherJoins` and
`ConsumerJoins`, `entity Publisher` and the publisher argument of `Publish`, the
invariants `UniquePublisherId` and `UniqueConsumerId`, and the `UnknownPublisher` and
`UnknownConsumer` refusals (T45:38-41). It keeps a caller-supplied consumer id on pull,
renew, ack, nack and release, accepted on first use, and one active lease per consumer
id; two workers that send one id share one lease, and the specification must say so
(T45:42-47). It leaves seven points to the maintainer at its step 1, the first of which
decides how a consumer exists without a join: a `Consumer` entity created on first use,
a plain id, or an entity the module references and does not govern (T45:56-60,
125-189).

T45 scopes "the double" as the Python double, `double/`, "if the base holds it"
(T45:489, 546-547). It names no file under `gleam-double/`. T45 is not edited: this
ticket is the Gleam double's side of the same ruling, and it follows the specification
as T45 lands it.

### The precondition

T45's specification change must be on `build-gleam-double` before step 2. T-tickets
branch from `main` (`tickets/CONVENTIONS.md` §11), and `main`
(`611a86e1bf72cd5db20a68d61ed6dab6efa42fcc`) holds neither `double/` nor `gleam-double/`
(`git ls-tree --name-only main -- double gleam-double` prints nothing). So T45's change
reaches this branch only by a merge the user authorises. One merge brings at most one
behaviour-changing base ticket (T39, T45, T46, T47, T48 or T49), and its GD ticket runs
to green before the next such merge: the user ruled it on 2026-11-30 for T39, T45, T46
and T47, and T48 and T49 were added to the list on 2026-12-01. T45 has
`depends_on: []`; it waits on no other ticket, though its step 1 stops for the
maintainer's answers. Step 1 below checks the precondition and the one-ticket merge, and
stops if either does not hold.

For context only: `tickets/T49-consumer-id-uuid.md` depends on T45 and carries a Gleam
step of its own (T49:672-685). On this branch that step is
`.scratch/gleam-double/GD24-consumer-id-uuid.md`, which depends on this ticket and runs
after it. T49 is not amended, and this ticket does nothing about it.

### What the double does today

Every place below is the double at `bd48a536095c8b0feee61317d51b627a3bee37d7`. GD13 to
GD18 land before this ticket, and GD20 to GD23 may, and move lines, so each place carries a content anchor, an
`rg` pattern step 2 uses to find it again.

The joins and their gates, under `gleam-double/src/pachinko_double/`:

| Place | At the base | Anchor |
| --- | --- | --- |
| The two join tables, `publisher_joins()` and `consumer_joins()`, and their refusals | `internal/identity.gleam:1-53`, the whole module | a1 |
| The two triggers, and their dispatch | `internal/core.gleam:43-44`, `:57-60` | a2 |
| The `UnknownPublisher` gate on `Publish` | `internal/core.gleam:61-68` | a3 |
| The `UnknownConsumer` gates: `as_consumer` on five triggers, `lease_view` and `joined` | `internal/core.gleam:69-125` | a4 |
| The registry's two join entries | `internal/core.gleam:324-325` | a5 |
| The root's `publisher_joins` and `consumer_joins` | `src/pachinko_double.gleam:149-162` | a6 |
| The root's `publish`, which takes `publisher: PublisherId` | `src/pachinko_double.gleam:164-` | a7 |
| The root's header, which lists the two joins among "its seventeen items" | `src/pachinko_double.gleam:8-16` | a8 |
| `Publication.publisher` | `internal/publish.gleam:25-29` | a9 |
| The four refusals | `refusals.gleam:15-21`, `:25-27` | a10 |
| `Publisher` and `Consumer`, and the state's two lists | `model.gleam:22-28`, `:143-144`, `:160-161` | a11 |
| The snapshot's two lists, `empty`, and the consumer views | `inspection.gleam:1-8`, `:32-33`, `:48-49`, `:63-64`, `:94-138` | a12 |
| `UniquePublisherId` and `UniqueConsumerId`, their checks, and the header sentence on equal publishers | `invariants.gleam:16`, `:84-85`, `:307-318` | a13 |
| `OneActiveLeasePerConsumer`, which ranges over `views.consumers` | `invariants.gleam:89`, `:346-352` | a14 |
| The lease view, which finds the consumer's view in `views.consumers` | `internal/consuming.gleam:20-28` | a15 |
| `PublisherId`, if no publisher id is left | `ids.gleam:7-11` | a16 |

The anchors, one `rg` pattern each:

```text
a1: pub fn (publisher|consumer)_joins
a2: (Publisher|Consumer)Joins\(
a3: UnknownPublisher\(
a4: fn (as_consumer|joined)\b|UnknownConsumer\(
a5: entry\(identity\.
a6: ^pub fn (publisher|consumer)_joins
a7: ^pub fn publish\(
a8: seventeen items|_joins
a9: publisher: PublisherId
a10: AlreadyJoined|Unknown(Publisher|Consumer)\(
a11: pub type (Publisher|Consumer) \{|publishers|consumers
a12: publishers|consumers|ConsumerView
a13: Unique(Publisher|Consumer)Id|unique_(publisher|consumer)_id
a14: one_active_lease_per_consumer
a15: views\.consumers
a16: PublisherId
```

The tests, under `gleam-double/test/`:

| Place | At the base | Anchor |
| --- | --- | --- |
| S009 and S010, a shared-id test, S002, and a join that changes only its entity | `identity_test.gleam:23-38` (159 lines in all) | a17 |
| `refusal_keeps_state`, whose refusal is `PublisherAlreadyJoined` | `owner_test.gleam:48-63` | a18 |
| "the same join from several processes succeeds exactly once" | `owner_test.gleam:30-34`, body `:75-` | a19 |
| Joins inside other owner tests | `owner_test.gleam:124`, `:127`, `:201-202` | a20 |
| The fixture, which joins `p`, `c1`, `c2` and `c3`, and the harness's two join functions | `support/harness.gleam:196-213`, `:230-235` | a21 |
| `publish` and `publish_as`, which pass a `PublisherId`, and `publish_publication` | `support/harness.gleam:237-284` | a22 |
| Joins in four more tests | `competing_test.gleam:269`, `expiry_test.gleam:296`, `parking_test.gleam:461`, `guide_test.gleam:167-171` | a23 |
| The interface pins: the root's items, the refusals' and `model`'s vocabularies, `ids`, the internal modules, the `String` lines | `interface_test.gleam:604-626`, `:1016-1024`, `:1068-1082`, `:1108-1121`, `:893-896`, `:1985-2040` | a24 |
| The invariant controls | `invariants_test.gleam:147-153`, `:302-306`, `:938-952` | a25 |
| Scratch tables that add a publisher to break `UniquePublisherId`, and a real join through `core.apply` | `core_test.gleam:95-230` | a26 |
| `impl-choice` unknown-id tests | `pull_test.gleam:417-437`, `consuming_test.gleam:255-`, `lease_test.gleam:841-` and `:1597-1620`, `publish_test.gleam:795-815` | a27 |
| S042's and S049's ports, whose first case is `UnknownConsumer(ConsumerId("nobody"))` | `settle_test.gleam:393-411`, `:497-510` | a28 |
| A hand-built mark-refusal test, and three scratch tables that refuse with `UnknownConsumer("unused")` | `settle_test.gleam:1462-1495`, `:1586`, `:1600`; `lease_test.gleam:1657` | a29 |
| Snapshots built by hand with `publishers:` and `consumers:` | `inspection_test.gleam:174-270`, and others step 2 finds | a30 |
| `identity_test` in the runner's list | `pachinko_double_test.gleam:18`, `:43` | a31 |
| The counts | `support/coverage.gleam:29-33`: 93 scenarios, 32 rules, 35 invariants | a32 |

The anchors, one `rg` pattern each:

```text
a17: Scenario\("S0(09|10|02)"\)
a18: PublisherAlreadyJoined
a19: competing_joins
a20: _joins\(
a21: _joins\(
a22: publish_as|publication\.publisher
a23: _joins\(
a24: _joins|AlreadyJoined|Unknown(Publisher|Consumer)|"identity"|PublisherId
a25: Unique(Publisher|Consumer)Id|publishers:
a26: UniquePublisherId|adds_publisher|PublisherJoins
a27: UnknownConsumer\(|UnknownPublisher\(
a28: "nobody"
a29: UnknownConsumer\(ConsumerId\("(cx|p|unused)"\)\)
a30: publishers:|consumers:|Publisher\(|Consumer\(
a31: identity_test
a32: ^pub const expected_
```

`rg -c 'publisher_joins|consumer_joins'` over `gleam-double/` (outside `build/`) gives
`README.md` 6, `support/harness.gleam` 8, `owner_test` 8, `identity_test` 12,
`guide_test` 3, `interface_test` 2, `parking_test`, `competing_test` and `expiry_test` 1
each, and under `src/` the root 4, `internal/core.gleam` 4 and `internal/identity.gleam`
2. `rg -c 'publish_as|Publication\('` gives `publish_test` 7, `support/harness.gleam` 3,
`expiry_test` 1, and 1 each in `internal/publish.gleam` and the root.

The guide, `gleam-double/README.md`: "Where to look" names `identity.gleam` (`:60`); the
table of what no guard holding answers names both joins, and the paragraph after it the
two unknown-id refusals (`:112-122`); the rule table's two join rows (`:161-162`); the
sentence on rows written inline (`:197-198`); the invariant table's two rows
(`:234-235`); "Entities" lists `Publisher` and `Consumer` (`:130-131`); "A row" excerpts
`identity.gleam`'s `publisher_joins` (`:354-386`); the inspection-seam bullet lists the
publishers and the consumers (`:308-317`); and "The setting" joins `p`, `c1` and `c2`
(`:487-509`).

The notes, `gleam-double/SPEC-NOTES.md`: G03 (`:385`), G09 (`:511`), G17 (`:1791`), G06
(`:2658`), G12 (`:2681`), G26 (`:2742`) and G36 (`:2877`); the findings table's rows 4
and 5 (`:105-106`); "How the notes are grouped" (`:57-90`), which lists G12, G26, G36,
G06 and G03's competing callers; item 1 of "What this double raises that no `N`-note
holds" (`:165-169`), which asks whether `OneActiveLeasePerConsumer` should range over the
leases; and item 2 of "What the actor showed about the serialized stream", "Competing
joins" (`:246-252`).

### Why the merge alone turns `just gleam-double` red

`gleam-double/test/support/coverage.gleam` reads the specification and the catalog from
disk on every run (`:20-24`). After a merge that carries T45, it faults, whatever the
double does, with texts of these shapes (`coverage.gleam:95-260`):

- "the specification holds N rules, and the check expects 32", and "the PublisherJoins
  table has a row named PublisherJoins, and the specification holds no rule
  PublisherJoins", and the same for `ConsumerJoins`;
- "the specification holds N invariants, and the check expects 35"; "the checker's
  registry holds UniquePublisherId, and the specification holds no invariant
  UniquePublisherId", and the same for `UniqueConsumerId` if the landed text drops it;
  and the controls tagged `InvariantControl` with a dropped name;
- if the catalog drops S009 and S010, "the catalog holds N scenarios, and the check
  expects 93", and the two tests tagged with either id.

No state between "the specification has no join" and "the registry has no join row"
passes the rule half: a registry row the specification does not hold is a fault
(`coverage.gleam:152-161`), and so is a specification rule with no row. Nor can the
behaviour tests and the counts be split: the counts are the specification's, and the
tests that pin a join or an unknown-id refusal fail as soon as the code follows it. So
the Gleam double moves in one ticket, and the merge's red is this ticket's to clear.

## Goal

The Gleam double has no join. No `PublisherJoins` or `ConsumerJoins` trigger, table,
root function or harness function; no `PublisherAlreadyJoined`, `ConsumerAlreadyJoined`,
`UnknownPublisher` or `UnknownConsumer`; no `Publisher`; no publisher on a publish; no
`UniquePublisherId`, and `UniqueConsumerId` only if the landed specification keeps it. A
consumer id is accepted on first use by
every trigger that takes one, and by the lease read, with the answers the landed
specification gives. One consumer id holds at most one active lease, and two callers
that send one id share it. `just gleam-double` passes with the coverage check strict at
the counts the landed specification and catalog hold, and every other answer a caller
can observe is unchanged.

This ticket owns:

| Kind | Names |
| --- | --- |
| Rules | Removes `PublisherJoins` and `ConsumerJoins`. Any rule T45 adds (Option A's `ConsumerFirstSeen` is one sketch) is fixed at step 1 |
| Invariants | Removes `UniquePublisherId`; `UniqueConsumerId` and `OneActiveLeasePerConsumer` as the landed specification states them (T45:147-149 puts keeping `UniqueConsumerId` to the maintainer) |
| Scenarios | S009 and S010 as the landed catalog handles them; S042 and S049, whose "nobody" case changes; any row T45 adds, fixed at step 1 |

## Decisions fixed in this ticket

The ruling and the specification as T45 lands it decide the behaviour. These hold
whatever T45's step 1 answers:

- **The double follows the landed specification, not this ticket's reading of T45.**
  Where the two differ, the specification wins, and the hand-back says where.
- **Nothing refuses an id for being unknown.** Both gates in `internal/core.gleam` go:
  the publish gate and `as_consumer`, `joined` and the refusal in `lease_view`. A
  trigger that names a never-seen consumer id runs its table like any other.
- **Both join tables, both triggers, both root functions and both harness functions
  go,** and with them `internal/identity.gleam`, since the specification's Identity
  section goes. `internal_modules()` in `interface_test.gleam` loses `"identity"`.
- **The four refusals go** from `refusals.Refusal`. No refusal is renamed, and none is
  added unless the landed specification names it.
- **`Publish` takes no publisher.** `Publication.publisher`, the root's `publish`
  parameter and `harness.publish_as` go; `harness.publish` keeps its signature, which
  names no publisher. `PublisherId` goes from `ids.gleam` with its last use, unless the
  landed specification still declares a publisher id, which step 1 checks.
- **The fixture joins nothing.** `harness.fixture_with` starts the owner and sets the
  clock; its comment no longer says the parties joined.
- **Two tests change their subject and keep their claim.**
  - `owner_test`'s "a refusal is answered, changes nothing and leaves the owner serving"
    takes its refusal from an equal-rank publish, `EqualRankRefused`, which T45 does not
    touch.
  - `owner_test`'s competing-join test becomes "several processes pulling under one
    consumer id share one lease": each process pulls with the same never-seen id, so the
    test is red while the unknown-consumer gate stands; across every
    reply exactly one fired `PullClaimsFrontPocket`, every batch names the same lease,
    and the snapshot holds one active lease. It asserts only what holds in every
    mailbox order, as the test it replaces did. It pins T45's stated consequence.
- **The scratch tests in `core_test` keep their shape.** Each breaks an invariant that
  stays, chosen at step 2 and named in the plan, and asserts one broken invariant, two,
  the checker after a chained event, and a run that keeps what succeeded, as today.
  `join_still_succeeds` becomes a real trigger through `core.apply` on a valid state.
  The scratch tables that refuse with `UnknownConsumer(ConsumerId("unused"))` take
  another refusal that stays, with no change to what they assert.
- **S002 moves.** `identity_test.gleam` goes with S009 and S010; S002, the default
  parking threshold and decay TTLs, moves to `config_test.gleam` beside S001, unchanged.
  The tests that stay in no other way are deleted, each listed in the hand-back.
- **The guide's "A row" takes another excerpt.** `identity.gleam` goes, so "A row"
  excerpts `internal/decay.gleam`'s `superseded_record_decays()`, verbatim as
  formatted. Its prose says the guard asks that the entry is still in its queue, the
  effect removes one occurrence and ends with `Finish`, emitting no event and answering
  `None`, and that when no guard holds the table answers `NothingHappens`. The table
  above it already shows `Refuses`. `guide_test.gleam`'s drift check covers the block.
- **The notes keep every id.** No `G`-note is deleted or renumbered: G03, G06, G12, G26
  and G36 are marked answered by the ruling and landed, in the form GD16 sets for an
  answered note, and G09 and G17 say what the consumer model now holds. G11, as GD13
  leaves it, lists `UniquePublisherId` among its invariants and cites the control "two
  publishers with one id" as its example: it drops both, and `UniqueConsumerId` too if
  the landed text drops it, and keeps the pocket and record example. Item 2 of "What
  the actor showed about the serialized stream" is rewritten for the new competing test.
  The findings table's `Ruled` cells for findings 4 and 5 (GD16's column) say the T45
  half landed.
- **The rulings record GD16 creates** in `gleam-double/SPEC-NOTES.md` says the
  2026-11-24 ruling landed: by T45 at the merge commit step 1 records, and in the Gleam
  double by this ticket. GD16's draft writes a row for this ruling whose last cell says the Gleam
  ticket follows the T-ticket; this ticket brings the row up to date, or adds the row
  GD16's landed form asks for a landing. Its form is GD16's, read at step 1.

Step 1 fixes these from the landed text, and the plan records each with its source line:

- **The consumer model** (T45's point 1). It decides most of the blast radius:

  | Landed as | `model`, `inspection` | `OneActiveLeasePerConsumer` and `lease_view` | New rule |
  | --- | --- | --- | --- |
  | A `Consumer` created on first use | `Consumer` and `consumers` stay; a rule creates the entry | Unchanged | Yes: a row, a test that fires it, and `expected_rules` |
  | A plain id | `Consumer`, `consumers` and `ConsumerView` go | Pairwise over the leases, as `OneActiveLeasePerPocket`; `lease_view` filters `state.leases` | No |
  | An entity the module references and does not govern | As the landed text says | As the landed text says | No |

  The rows are this ticket's reading of T45:125-189 (inference); the landed text decides.
- **What the lease read and each lease action answer for a never-seen id** (T45's
  point 4), and so the new first case of S042's and S049's ports.
- **S009 and S010** (T45's point 5): a gap, a row kept and marked removed, or a
  renumbering. If the catalog keeps a row the coverage parser reads, `| S009 |` or
  `| S010 |`, with no Rust test to port, stop and ask the user: no test is tagged to a
  removed row.
- **Any new catalog row** T45 adds, such as "a pull by a never-seen id claims a pocket"
  or "two callers with one id share one lease", ported from the landed Rust test that
  owns it (shared rule 1).
- **Whether a publisher id survives** anywhere in the specification.
- **The three counts** for `coverage.gleam:29-33`, read from the landed sources with the
  coverage check's own patterns (Verification).

The test-count change is fixed once, by step 2's plan, from the tests that plan names;
Acceptance and Verification use that number.

## Non-goals

- No change to `docs/specs/`, `docs/reference/`, `crates/`, `double/` or `tickets/`.
  T45 owns them; a finding in them goes to the user.
- No consumer-id format: that is T49's.
- No refusal renamed or reordered beyond the four that go (T43).
- No change to what any trigger answers other than the four refusals and what the
  landed specification states for a never-seen id.
- No change to the rule tables of publish, pull, settle, lease end, expiry or decay,
  beyond the removed publisher field and any new rule step 1 fixes.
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
  prints Python. T45's own step 6, the Python double's, is read in its hand-back and
  commit messages only, and any Python excerpt or `double/` path a hand-back quotes is
  skipped, never used.
- **Rule 2.** A catalog row T45 adds or changes is ported from the landed Rust test that
  owns it, and tagged once.
- **Rule 3.** The coverage check stays strict. Its three counts move to the landed
  sources' counts, by the amounts step 1 records, and the spec note the rule asks for is
  the rulings record's row brought up to date and the answered notes.
- **Rule 4.** "A refusal changes nothing" still holds for every refusal that stays, and
  each test that proves it compares complete snapshots through the owner.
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
  mkdir -p ai_tmp/review/GD19-<n>
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" -o ai_tmp/review/GD19-<n>/last-<lens>.md "<brief>" < /dev/null >| ai_tmp/review/GD19-<n>/log-<lens>.txt 2>&1
  ```

  A read-only Codex cannot write a file: the findings are its last message, which the
  runner copies to `ai_tmp/review/GD19-<n>/findings-<lens>.md` with `Source: last-message`
  as its first line. A runner polls on the process id or on `GD19-<n>/last-<lens>.md`,
  never the bare file name. A run that ends on a usage limit is an incomplete lens, never
  a clean one: the builder stops and asks the user.
- **Two checkpoints.** `<n>` is 1 at step 3, after the plan and before any edit, and 2 at
  step 9, before the work commit.
- The lenses are conformance and breakage. The conformance brief names this ticket's
  path, its "Decisions fixed in this ticket", `docs/specs/pachinko.allium` as landed and
  T45's hand-back. Checkpoint 1's brief is step 2's plan; checkpoint 2's is the diff from
  `base`.
- Two references, both recorded at step 1. `merge` is the merge commit that brought T45
  in: the upstream specification and catalog diffs are `merge^1..merge`, and the rulings
  record cites it. `base` is this branch's head at step 1, before any edit: checkpoint
  2's diff, the controls that read `base`, the scope check's diff and the baseline count come from
  it, so a GD ticket that landed after the merge is not in this ticket's diff.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `gleam-double/src/pachinko_double/internal/identity.gleam` | removed | The two join tables |
| `gleam-double/src/pachinko_double/internal/core.gleam` | shared, own lines | The two triggers and their dispatch, both gates, `as_consumer`, `joined`, the registry's two entries, imports |
| `gleam-double/src/pachinko_double.gleam` | shared, own lines | The two join functions, `publish`'s publisher, the header's item count and list |
| `gleam-double/src/pachinko_double/refusals.gleam` | shared, own lines | The four refusals |
| `gleam-double/src/pachinko_double/model.gleam`, `inspection.gleam`, `invariants.gleam`, `ids.gleam` | shared, own lines | `Publisher`, the publishers' list, the consumer as step 1 fixes, the two invariants, `PublisherId` if it goes |
| `gleam-double/src/pachinko_double/internal/publish.gleam`, `internal/consuming.gleam` | shared, own lines | `Publication.publisher`; the lease view on the consumer model |
| `gleam-double/test/identity_test.gleam` | removed | S002 moves to `config_test.gleam` first |
| `gleam-double/test/pachinko_double_test.gleam` | shared, own lines | `identity_test` leaves the runner's list |
| `gleam-double/test/interface_test.gleam` | shared, own lines | The pins Steps names |
| `gleam-double/test/support/harness.gleam`, `support/coverage.gleam` | shared, own lines | The fixture, the join and publish functions; the three counts |
| The other test modules that name a join, a removed refusal, `Publisher`, `publishers:` or `consumers:` | shared, own lines | As step 2's plan lists |
| `gleam-double/README.md` | shared, own lines | The places Context lists, and every fenced block that copies a changed line |
| `gleam-double/SPEC-NOTES.md` | shared, own lines | The notes, rows and items Context lists; the rulings record's row brought up to date |
| `.scratch/gleam-double/GD19-drop-joining.md` | ticket | `status:` and the hand-back notes |
| `.scratch/gleam-double/README.md` | shared, own lines | GD19's Status cell |

## Steps

Each red step quotes the failing test's name and message, or the compiler's error,
headed by the full commit id and "with uncommitted changes". Evidence goes under
`ai_tmp/gd/GD19/`.

1. **The precondition, the base and the baseline.** No edit in this step.
   - Probe the specification. The probe names the two rules and `entity Publisher`,
     which the ruling removes outright; it leaves out `UniqueConsumerId`, which T45 may
     keep (T45:147-149). At the base `bd48a536095c8b0feee61317d51b627a3bee37d7` the
     control finds three lines; on this branch the probe must find none:

     ```sh
     names='^rule (PublisherJoins|ConsumerJoins) |^entity Publisher '
     git show bd48a536095c8b0feee61317d51b627a3bee37d7:docs/specs/pachinko.allium | rg -c "$names"   # prints 3
     rg -n "$names" docs/specs/pachinko.allium; echo "exit $?"                                     # must print exit 1
     ```

     If the probe finds a line, or `tickets/T45-drop-joining.md` is not `status: done`
     here, **stop** and tell the user: T45's change has not reached this branch.
   - Check that GD16 is `status: done` and that its rulings record is in
     `gleam-double/SPEC-NOTES.md`. If not, stop.
   - Record the two references, and check the one-per-merge rule: a merge brings at
     most one behaviour-changing base ticket (T39, T45, T46, T47, T48, T49), and its GD
     ticket runs to green before the next such merge (ruled 2026-11-30 for the first
     four; T48 and T49 added on 2026-12-01). Run the block as one `sh` script
     from the repository root; from Git it reads commit subjects and changed names only,
     never a file's text. `merge` is the first commit on this branch's first-parent line that
     contains the earliest merge of a pull request from T45's branch
     (`Merge pull request #N from <owner>/ticket/t45-drop-joining`) that changed the
     specification or the catalog. No ticket's `status:` line is read for it: a ticket's
     record commit can land after its work, in a later pull request. `base` is
     `git rev-parse HEAD` now, before any edit. Every first-parent step from `merge` to
     `base` that changed either file is attributed by the subject of the pull request's
     merge that brought it; a merge that is not a pull request's, such as a merge of
     `main` into this branch, is opened once and each first-parent step it brings is
     attributed in turn. A step of T45's prints `self`; of T39, T46, T47, T48 or T49, or
     of no pull request, `stop`; of any other ticket, `note`. A behaviour-changing base ticket
     that landed before `merge` is a `stop` unless its GD ticket is `status: done`. The
     block must print a `self` line and end `one base ticket: ok`. No `merge`, or any
     `stop` line, is a **stop**: tell the user, and edit nothing.

     ```sh
     self=45; others='39:GD22 46:GD20 47:GD21 48:GD23 49:GD24'   # T45; the other behaviour-changing base tickets, each with its GD ticket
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
     | `35` | `32:GD19 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | as above, then `stop T32 landed before the merge and GD19 is not done`; `stop`, exit 1 |
     | `32` | `34:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | one merge that brought two pull requests: `self 7a79743` and `stop c0f28e8 brings T34`; `stop`, exit 1 |
     | `32` | `35:GD12` | `b5d4a83d42d62d866df4a5db315449a0c1c28e11` | the same merge with T34 not in the list: `note c0f28e8 brings T34`; `ok`, exit 0 |
     | `32` | `35:GD12 34:GD12` | `21389fd371450f43e2c03c0ebf9c7a2ee1d3a154` | `merge 3acf093`, then a later merge brings T35: `stop c07ba216bac1d0fb99f71dfc150e22187d396112 brings T35`; `stop`, exit 1 |
     | `34` | `32:GD12` | `a4b8273a0d2af11ca7c8113f8c4bc9c25bbff66e` | `pr c0f28e8`, pull request #45, which moved no `status:` line (#47 moved it and changed neither file); `merge a4b8273`; `ok`, exit 0 |
     | `35` | `32:GD12` | `bd48a536095c8b0feee61317d51b627a3bee37d7` | `stop 836c631` and `stop 5e1e4f3`, each `brings no base ticket`: direct commits `e92abc1` brought; `stop`, exit 1 |

     With `base=$(git rev-parse HEAD)` before T45 lands, it prints
     `stop: no pull request of T45 changed the specification or the catalog` and exits 1.

     Record, too, every ticket file the merge changed
     (`git diff --name-only "$merge^1" "$merge" -- tickets/`) and which it moved to
     `done`.
   - Read T45's hand-back notes, with the maintainer's dated answers to its seven points,
     and the specification as it landed: the consuming section, both surfaces,
     `OneActiveLeasePerConsumer` and the Publish trigger. Read `docs/reference/testing.md`
     as landed, and diff it across the merge
     (`git diff "$merge^1" "$merge" -- docs/reference/testing.md`), which is the source of
     every row this ticket ports or drops.
   - Fix each item of the second list of "Decisions fixed" from the landed text, with
     its path and line.
   - Run `just gleam-double` and `just check` on the untouched worktree. Quote each one's
     last line and the line `N tests run, M passed` (M is below N when the merge left
     failures), headed by `base`; `baseline` is N. `just check` stops at its first
     failing recipe: name that recipe, and attribute its failure apart from those
     `just gleam-double` prints. Record every failure `just gleam-double` prints, and
     attribute each to the T-ticket whose change caused it. This ticket owns only those
     T45 caused. A failure can come from a T-ticket that has no GD ticket: a follow-up
     ticket that T40, T42, T43 or T44 writes, which changes the specification or the
     catalog, can ride in the merge. T40 to T44 themselves change neither (none of their Files touched tables names `docs/specs/pachinko.allium` or `docs/reference/testing.md`: T40:266-279, T41:252-271, T42:341-351, T43:354-364, T44:218-230). If any failure is another
     T-ticket's, **stop** and ask the user: this ticket's Verification assumes it ends
     with `just gleam-double` green, and another ticket's failure is never fixed here.
2. **The plan.** Re-anchor every place of Context by its anchor, and record its line at
   the base. Run `rg -n 'UnknownConsumer\(|UnknownPublisher\(|AlreadyJoined|_joins\(|Unique(Publisher|Consumer)Id|publishers|consumers|Publisher\(|Consumer\(|publish_as|PublisherId' gleam-double/src gleam-double/test gleam-double/README.md`
   and save it as `ai_tmp/gd/GD19/places.txt`. Record `planned`, every `.gleam` file
   the plan changes, adds or removes, by its path from the repository root,
   space-separated. Write `ai_tmp/gd/GD19/plan.md`: each
   test removed, changed or added, with the clause or answer that moves it; the
   invariants chosen for `core_test`'s scratch tables; the three counts; the stages of
   step 5, each with the failures it expects; each name a step-4 test uses that the
   double lacks, which stage 1 declares; and the test-count change, `delta`: the
   tests added less the tests removed, each named. This is the one place `delta` is
   fixed; Acceptance and Verification use it.
3. **Adversarial review, checkpoint 1** (conformance and breakage, on the plan). Questions:
   - Does the plan follow the landed specification and T45's dated answers, and nothing
     T45 left open?
   - Is every place `places.txt` lists either in the plan or shown not to need a change?
   - Does any test lose an assertion the ruling does not move?
   - Are the counts and the test-count change derived from the landed sources?
   - Is every failure of step 1's baseline attributed, and is none of another ticket's
     fixed here?
4. **Red: the new answers.** Add, before any code changes, a test for each answer the
   landed specification gives a never-seen consumer id: a pull by it claims a pocket;
   the lease read by it answers what step 1 fixed; each of renew, ack, nack and release
   by it answers what step 1 fixed. Add the competing test of "Decisions fixed". Tag
   each with the catalog id step 1 fixed, or none. Gleam stops at the first compile
   error, so the red comes in two runs. First add the tests that build against today's
   double and run `just gleam-double`: each fails at run time, on `UnknownConsumer`;
   quote each. Then add any test that names something the double does not have yet,
   such as a new answer, and run it again: quote the compiler's error, which is that
   test's red.
5. **Green, in stages.** Each stage builds with `just gleam-double`, warnings as errors,
   and its failures are the ones the plan expects: the coverage faults and the pins
   until stages 4 and 5. Quote each stage's failing tests. `guide_test`'s drift check
   reads every fenced block of the guide against its source, so a stage that changes a
   line a block copies, in `src/` or in `guide_test.gleam`, copies it into the guide in
   the same stage.
   1. **The gates, and any first-use rule.** Remove the publish gate, `as_consumer`,
      `joined` and the refusal in `core.lease_view`. If step 1 fixed a rule that
      creates a consumer on first use, add its row, its registry entry and its effect
      here too. Declare, too, every name a step-4 test uses that the double lacks (a new
      answer's or refusal's constructor, with each `case` arm the compiler then asks
      for), so this stage builds with the step-4 tests in the tree; a pin that lists the
      new constructor fails until stage 4, as the plan expects. The step-4 tests the plan
      expects at this stage pass; the `impl-choice`
      unknown-id tests and S042's and S049's first case fail. Under a plain id, the
      lease read by a never-seen id stays red until stage 3: `consuming.lease_view`
      finds the consumer in `views.consumers` (`internal/consuming.gleam:20-28`), which
      holds only joined consumers until the consumer model changes.
   2. **No publisher on a publish.** In one slice: `Publication.publisher`, the root
      `publish`'s parameter, `harness.publish_as`, and every caller of each, which move
      to `harness.publish` or `harness.publish_publication`. The publish gate went in
      stage 1, so nothing reads the publisher.
   3. **The joins.** S002 moves to `config_test.gleam` first. Then, together: the
      fixture stops joining and every test stops calling a join; both triggers, both
      tables and `identity.gleam`; the root's and the harness's two join functions; the
      four refusals; `Publisher` and the publishers' list; `UniquePublisherId` and its
      control, and `UniqueConsumerId` and its control if the landed text drops it; the
      consumer's entity or not as step 1 fixed; the unknown-id tests; S042's and S049's
      first case, which takes step 1's answer; `owner_test` and `core_test` as
      "Decisions fixed" says; `identity_test.gleam` and its line in the runner's list;
      and, in the guide, "A row"'s new excerpt and the setting's block without its
      joins.
   4. **The pins.** In `interface_test.gleam`: the root's items lose the two joins, and
      its header and `interface()`'s comment their count; the root's `pub fn`s fall from
      twelve; the refusals' vocabulary loses four constructors; `model`'s loses
      `Publisher`, and `Consumer` as step 1 fixed, with its count of unmarked items;
      `internal_modules()` loses `"identity"`; and, if `PublisherId` goes, `id_types()`,
      `ids_vocabulary()`, the `ids` row of `string_list()` and its total of 32 lose one.
      Each count in a test's name or comment follows the list it describes.
   5. **The counts.** Set `expected_scenarios`, `expected_rules` and
      `expected_invariants` to the landed counts. Run `just gleam-double-format`, then
      `just gleam-double`: green.
6. **The guide.** Update the prose and tables of `gleam-double/README.md` at each place
   Context lists, and "A row"'s prose; the blocks moved with their stages. Redraw each
   figure GD17 drew that the GD19 bullet of "Figures that later tickets must redraw"
   names, if GD17 has landed. Run `just gleam-double`, whose drift check reads every
   block.
7. **The notes.** In `gleam-double/SPEC-NOTES.md`, mark G03, G06, G12, G26 and G36
   answered and landed, in GD16's form; update G09, G11, G17, item 1, rows 4 and 5 of
   the findings table with their `Ruled` cells, the grouping lists and item 2 of the
   serialized stream to what is now true; bring the rulings record's row up to date.
   Cite T45 by path, never a line of a Python file. If GD18 has landed, redraw its
   figures as the first acceptance criterion says. Run `just check-docs`.
8. **Verification, before the commit.** Run Verification's first block on the
   uncommitted tree; it ends with `just check`, which compares against the tree it
   started from and so passes on uncommitted work.
9. **Adversarial review, checkpoint 2** (conformance and breakage, the diff from
   `base`). Questions:
   - Can a never-seen consumer id still be refused for being unknown anywhere?
   - Does any test still join, or name a removed refusal or invariant?
   - Did any test outside the plan's list change what it asserts?
   - Do the three counts equal the landed sources', and does the coverage check still
     collect every test?
   - Would the pins fail if a join function came back?
   - Does any note say joining exists, or lose an id?
   - Could a probe in Verification print nothing while its claim is false?
10. **Commit and hand back.** Commit the work. Rerun both blocks of Verification at that
    commit, before any other edit, and quote them, headed by the full commit id. Set
    `status: done` here and in `.scratch/gleam-double/README.md`, write the hand-back
    notes, and commit them.
    **Stop** before pushing or opening a pull request.

## Acceptance criteria

- Every figure GD17 and GD18 drew that this change touches is redrawn in the work
  commit. In the guide, what the GD19 bullet of "Figures that later tickets must
  redraw" under `GD17-guide-figures.md`'s Open points names. In the notes, GD18's: the rulings lineage's node `R19` (GD18's table of
  what each tracker redraws, under its Open points), where finding 4 and finding 5's second join now
  read as landed; the finding-to-note matrix's labels for findings 4 and 5, whose
  `Ruled` cells step 7 changes, and any edge whose agreement-table pair this ticket
  changes; and "What each trigger answers" without its join row, which GD18 draws when
  it lands before this ticket. If GD17 or GD18 has not landed at the base, that half is
  void and the hand-back says so: a figure ticket that lands later draws the tree it
  finds.
- Step 1 quotes the probe, T45's status and hand-back, the full ids of `merge` and
  `base`, the one-ticket check's output, ending `one base ticket: ok` and the baseline, each headed by its
  commit, and attributes every baseline failure.
- No file under `gleam-double/src/`, `gleam-double/test/` or `gleam-double/README.md`
  names a join, `PublisherAlreadyJoined`, `ConsumerAlreadyJoined`, `UnknownPublisher`,
  `UnknownConsumer`, `UniquePublisherId` or `Publisher(`, nor `UniqueConsumerId` if the
  landed specification drops it.
  `internal/identity.gleam` and `test/identity_test.gleam` are gone.
- A pull by a never-seen consumer id claims a pocket, and the lease read and each lease
  action by one answer what the landed specification states; each is pinned by a test
  quoted red at step 4.
- Several processes pulling under one consumer id share one lease, pinned by a test that
  asserts only what holds in every mailbox order.
- S002 passes from `config_test.gleam`, unchanged but for its module.
- Every test whose assertion changed is listed in the hand-back with the clause or answer
  that moved it; no other test changed what it asserts.
- The three counts equal the landed sources' counts, and the coverage check is strict.
- `just gleam-double` passes, its test count the baseline's plus the relative change
  step 2 stated. If step 1 stopped on another T-ticket's failures, the user's answer is
  quoted, dated, in the hand-back.
- The guide's blocks match their files, and "A row" excerpts `superseded_record_decays()`.
- The notes keep every `G`-note id, mark G03, G06, G12, G26 and G36 answered, and the
  rulings record's row says the ruling landed.
- Both checkpoints are recorded as §14's Record asks, with the deltas above.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit.

## Verification

Run as two `sh` scripts from the repository root; `set -eu` stops each at the first
command that fails. The first runs at step 8, on the uncommitted tree, and again at the
work commit; the second, the clean-tree check, runs at the work commit only. `base` is
the branch head step 1 records, `baseline` the tests run that step 1 quoted, `delta`
the change step 2 fixed, and `planned` as step 2 recorded it; set all four before the
first script.
Every probe that passes by finding nothing follows a positive control. Only `printf`
feeds a pipe, so no probe passes on an empty pipe.

```sh
set -eu
git cat-file -e "$base^{commit}"
test -n "$baseline"; test -n "$delta"; test -n "$planned"
git rev-parse HEAD
run=$(just gleam-double)
printf '%s\n' "$run" | tail -n 3
ran=$(printf '%s\n' "$run" | rg -o '^[0-9]+ tests run, [0-9]+ passed$')
test "$ran" = "$((baseline + delta)) tests run, $((baseline + delta)) passed"

# The specification holds no join (the control: the base held three lines).
names='^rule (PublisherJoins|ConsumerJoins) |^entity Publisher '
old=$(git show bd48a536095c8b0feee61317d51b627a3bee37d7:docs/specs/pachinko.allium)
probe=$(printf '%s\n' "$old" | rg -c "$names")
test "$probe" -eq 3
if rg -n "$names" docs/specs/pachinko.allium; then exit 1; else test "$?" -eq 1; fi

# The double names no removed identifier. The pattern names identifiers, never the
# word "join": string.join, "joined by a blank line" and a local `joined` are not
# hits. `UniqueConsumerId` is not in it: T45 may keep it, and step 1 adds it to
# the pattern if the landed text drops it. The control holds each alternative
# once and three near misses.
gone='\b(PublisherJoins|ConsumerJoins|publisher_joins|consumer_joins|PublisherAlreadyJoined|ConsumerAlreadyJoined|UnknownPublisher|UnknownConsumer|UniquePublisherId|unique_publisher_id|publish_as)\b|\bPublisher\('
probe=$(printf 'PublisherJoins\nConsumerJoins\npublisher_joins\nconsumer_joins\nPublisherAlreadyJoined\nConsumerAlreadyJoined\nUnknownPublisher\nUnknownConsumer\nUniquePublisherId\nunique_publisher_id\npublish_as\nPublisher(\nstring.join(\njoined by a blank\nPublisherIds\n' | rg -c "$gone")
test "$probe" -eq 12
old=$(git show "$base:gleam-double/src/pachinko_double/internal/core.gleam")
probe=$(printf '%s\n' "$old" | rg -c "$gone")
test "$probe" -gt 0
if rg -n "$gone" gleam-double/src gleam-double/test gleam-double/README.md; then exit 1; else test "$?" -eq 1; fi
test ! -e gleam-double/src/pachinko_double/internal/identity.gleam
test ! -e gleam-double/test/identity_test.gleam

# The three counts are the landed sources' counts, read with the coverage
# check's own patterns: a catalog row starts "| S", three digits and " |"; a
# rule starts at column 0 with "rule " and ends " {"; an invariant's first word
# after any spaces is "invariant" and the line ends " {". The control holds one
# of each, an indented rule, and a row with four digits.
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

# S002 runs from config_test, once.
s002=$(rg -c 'Scenario\("S002"\)' gleam-double/test/config_test.gleam)
test "$s002" -eq 1

# The guide's "A row" block is decay's, and no block is identity's. The control
# counts a fence with a path and refuses one with none.
pattern='^```gleam src/pachinko_double/internal/decay\.gleam$'
probe=$(printf '```gleam src/pachinko_double/internal/decay.gleam\n```gleam\n```gleam src/pachinko_double/internal/identity.gleam\n' | rg -c "$pattern")
test "$probe" -eq 1
rg -q "$pattern" gleam-double/README.md
if rg -n '^```gleam src/pachinko_double/internal/identity\.gleam$' gleam-double/README.md; then exit 1; else test "$?" -eq 1; fi

# The notes keep every id: as many `### G` headings as at the base.
pattern='^### G[0-9]+: '
was=$(git show "$base:gleam-double/SPEC-NOTES.md")
before=$(printf '%s\n' "$was" | rg -c "$pattern")
after=$(rg -c "$pattern" gleam-double/SPEC-NOTES.md)
test "$before" -eq "$after"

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

The removed-identifier probe leaves out `gleam-double/SPEC-NOTES.md`, where an answered
note records what was asked and ruled. The file probes run after the work commit; run
before it, a deleted file shows as deleted, which the probe also accepts. The script
assumes `just gleam-double` ends green; step 1 stops before any edit if the merge left
failures this ticket cannot clear. A removed module is a changed name, so `planned`
holds the two this ticket removes. The allowlist covers the work: the two `.scratch/`
files of Files touched change in the record commit, after the block's last run.

## Hand-back notes

Written by the builder.

## Open points

- The consumer model, the answers for a never-seen id, S009 and S010, any new row and a
  surviving publisher id are T45's step 1 answers; this ticket reads them at its step 1.
- A failure at step 1 caused by a T-ticket with no GD ticket of its own (a follow-up of
  T40, T42, T43 or T44 riding in the merge, which changes the specification or the
  catalog; T40 to T44 themselves change neither) has no owner in this series; step 1
  stops and asks the user.
- **The one-ticket check's limits, which GD19 to GD24 share.** It opens a merge that is
  no pull request's one level only, and credits a pull request's merge by its subject:
  a pull request of T45's that itself merged another base ticket's branch, or a change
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
