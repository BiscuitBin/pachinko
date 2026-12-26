---
id: T41
title: "Tick order: what one tick does first in the double and in the Rust, and what each order lets a caller or an operator see"
status: done
depends_on: []
parallel_with: []
branch: ticket/t41-tick-order-investigation
estimated_size: M
---

# T41: Tick order: what one tick does first in the double and in the Rust, and what each order lets a caller or an operator see

## Context

`docs/specs/pachinko.allium` has three rules that wait on the clock: `LeaseLapses`
(`when: lease: Lease.expires_at <= now`), `SupersededRecordDecays` and
`DeadLetterDecays`. Each fires when its entity's `expires_at` has passed. The module
gives no order among several that are due at one `now`: not among two lapses, not among
two decays, and not between the two shed queues.

Both implementations pick an order. The Python double under `double/` recorded its
choice as note N34 of `double/SPEC-NOTES.md`, "one tick lapses in `expires_at` order,
then decays in queue order", and asked under finding 7 of that file whether the
specification should order what several lapses in one tick create, or say that the
order is not observable.

This ticket investigates and explains. It rules nothing. It changes no behaviour, no
test and no line of `docs/specs/pachinko.allium`. Its deliverable is a handbook page
for the maintainer that says what each implementation does, shows with worked examples
and diagrams what each candidate order makes visible, and ends with the questions the
maintainer must rule on and the options for each. `tickets/T42-clock-model.md`, the
clock ticket, depends on this one and lands whatever is ruled.

Nothing in this ticket re-opens a ruling. A finding that a ruling is wrong goes to the
maintainer as a question, never into the page as a recommendation to undo it.

### The rulings that bound this ticket (all 2026-11-24)

- **Finding 7, the part still open (N34): investigate first.** The order of work within
  one tick gets its own investigating ticket. The maintainer's reason: to understand the
  order fully before ruling on it. This is that ticket.
- **Finding 7, the part already ruled and applied (N23, N25, N29): by position.** The
  held records a lease view lists are smallest position first, and one lease end sends
  `Freed` smallest held position first, so the `SupersededRecord` and `DeadLetter`
  entries that one end creates are created in that order. The module states both as the
  `Consuming` guarantee `HeldRecordsOldestFirst` and in the Lease end comment. This
  orders the entries of one lease end. It says nothing about two lease ends in one
  tick, which is this ticket's subject.
- **Finding 9 (N33, N35): a tick drains.** One `now`, every due lapse, then every due
  decay, until nothing is due at that `now`; so an entry a lapse creates with a zero TTL
  decays in the same tick. The wording lands through T42. This fixes that lapses come
  before decays. This ticket investigates the order within that: among the lapses,
  among the decays, and between the two shed queues.
- **Left to T42, not to this ticket:** whether a tick is atomic as a whole; whether a
  tick with nothing due advances the latest time; what a tick reports (N33); whether the
  expiry rules' `lease.status = active` and `lease.expires_at <= now` are guards or
  restatements (N37); and the rewrite of the Lease expiry comment. Where the
  investigation meets one of these, the page says what it found and names T42. It does
  not propose an answer.

### What exists today

Re-read each at step 3; these were true when the ticket was written.

The specification:

- `LeaseLapses` requires `lease.status = active` and emits `LeaseLapsed`, which exactly
  one of `LeaseExpiryParksPocket`, `LeaseExpiryKeepsPocketAtFront` and
  `LeaseExpiryIdlesEmptyPocket` answers. None of the three allots a position.
- The Lease expiry comment says "The clock emits LeaseLapsed once per active lease whose
  expires_at has passed". It names no order.
- `SupersededRecordDecays` and `DeadLetterDecays` have no `requires` and remove the
  entry.
- The `Publishing` guarantee `NeverRefusedForCapacity` orders removal for capacity by
  `shed_at` and by `nacked_at`, oldest first. It does not say how two entries with equal
  stamps are ordered, and every superseded record one tick's lapses create carries that
  tick's `now` as its `shed_at`.

The Python double:

- `Queue.tick()` in `double/pachinko_double/queue.py` reads the clock once. It applies
  each due lapse as its own outcome, in the order `due_lapses` gives. It then takes a
  fresh snapshot and applies each due superseded decay, then each due dead-letter decay,
  each as its own outcome. It commits each outcome as it goes.
- `due_lapses` in `double/pachinko_double/expiry.py` takes the active leases whose
  `expires_at <= now` and sorts them by `expires_at`. The sort is stable, so leases with
  equal `expires_at` stay in the snapshot's order, which is the order the leases were
  granted.
- `due_superseded` and `due_dead_letters` in `double/pachinko_double/decay.py` filter
  each queue and keep the queue's own order, which is insertion order. They do not sort
  by any timestamp. Say "queue (insertion) order" on the page, never "oldest first".
- `end_lease` in `double/pachinko_double/lease_end.py` sends `Freed` smallest held
  position first. So the dead letters one end creates enter their queue in held-position
  order, which can be the reverse of their `nacked_at` order.
- `TickReport` in `double/pachinko_double/queue.py` lists the lapsed leases, the decayed
  superseded records and the decayed dead letters, each as a tuple of the entities
  themselves, in the order the tick processed them.
- `double/tests/test_decay.py`,
  `test_one_tick_lapses_in_expires_at_order_then_grant_order`, pins the lapse order. It
  carries no scenario tag. The same file's
  `test_the_checker_runs_after_each_lapse_and_each_decay` shows one outcome per lapse
  and per decay.
- N34 claims that the order "changes no pocket and no record", and that it shows only in
  the order of the report and in the order in which two lapses' `Freed` rows add their
  entries to the shed queues. That is the double's own claim. Step 5 tests it; the page
  does not repeat it on trust.
- `double/README.md` draws the whole tick as a flowchart under "What stands in for time
  and for the implementation", and says a tick breaks a tie between two lapses by the
  order the leases are listed in.

The Rust, **unverified**. When the maintainer ruled, nobody had checked what the Rust
does within one tick. The list below is a first reading made while this ticket was
written. It was not run, and it is not evidence. Step 4 verifies every line against the
source and against a run, and the page cites step 4's result, never this list.

- `Queue::tick` and `tick_counting` in `crates/libpachinko/src/queue/expiry.rs` appear
  to read `now` once, lapse every lease `Leases::due` returns, then call `Shed::decay`
  once. There is one pass, not a loop.
- `Leases` in `crates/libpachinko/src/queue/leases.rs` appears to index active leases in
  a `BTreeSet<(Timestamp, LeaseId)>` named `by_expiry`, and `due` walks its prefix. If
  so, the Rust lapses earliest `expires_at` first and breaks a tie by the lease id's
  value, where the double breaks it by grant order. `LeaseId` in
  `crates/libpachinko/src/ids.rs` wraps a `u128` and derives `Ord`.
- Whether id order equals grant order then depends on the id source.
  `CountingLeaseIds` in `crates/libpachinko/src/lease_ids.rs` counts up, and
  `EpochSerialLeaseIds` in `crates/pachinko/src/lease_ids.rs` puts an epoch in the high
  64 bits and a serial in the low 64, so both would agree with grant order.
- `Shed` in `crates/libpachinko/src/queue/shed.rs` appears to keep each shed queue in a
  `BTreeMap<(Timestamp, u64), _>` keyed by `expires_at` and then an arrival counter the
  two queues share. `decay` appears to take the due prefix of the superseded queue, then
  of the dead letters. If so, the Rust's queue order is expiry then arrival, where the
  double's is insertion.
- `MemoryRecords` in `crates/libpachinko/src/records/memory.rs` keeps held records in a
  `BTreeSet<(Position, RecordKey)>`, and `held()` and `end_lease()` iterate it.
- `TickReport` in `crates/libpachinko/src/queue/expiry.rs` appears to carry
  `lapsed: Vec<Lease>`, documented "earliest `expires_at` first", and two counts,
  `decayed_superseded` and `decayed_dead_letters`. If so, the Rust's report shows no
  order among decays at all.
- The tests that appear to bear on the order:
  `crates/libpachinko/tests/queue/walk.rs` (its `tick` asserts "the lapses, in
  (expires_at, lease id) order" against the model in `walk/model.rs`);
  `crates/libpachinko/tests/queue/decay.rs`,
  `with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them`;
  `crates/libpachinko/tests/queue/expiry.rs`, `a_tick_examines_only_what_is_due`; and
  the unit test `due_reads_the_due_prefix_and_the_entry_that_stops_it` in `leases.rs`.
- The service appears to expose nothing of a tick to an HTTP caller. `sweep` in
  `crates/pachinko/src/actor.rs` applies `Queue::tick` and logs one `info` line with
  three counts when the report is not empty. The library's `Snapshot` in
  `crates/libpachinko/src/queue/inspect.rs`, behind the `testing` feature, lists both
  shed queues "by expiry and arrival".

The handbook and its diagrams:

- `docs/manifest.yml` registers every page under `docs/`, and
  `docs/reference/documentation-contract.md` states the rules: six manifest keys, five
  frontmatter keys equal to them, a level-one heading equal to the title, each topic in
  `canonical_for` owned by one page, at least forty words, no unfinished markers or
  placeholder prose, and every page reachable from `docs/README.md`.
- `docs/explanation/architecture.md` has a paragraph headed "The tick." on the cost of a
  tick, and `docs/reference/api.md` names `tick` and `TickReport`. Neither discusses
  order.
- `scripts/diagrams.py`, run by `just diagrams`, draws the four SVG files of decision
  0020 into `docs/decisions/0020/`. Its output directory is one constant. Each SVG
  carries light and dark colours and an opaque background, and the page that embeds it
  restates the diagram in the image's alt text. No handbook page uses a `mermaid` fence;
  `double/README.md` and `double/SPEC-NOTES.md` do.
- `tickets/T36-diagram-drift-check.md`, status `todo`, adds a check that the committed
  SVGs match the script and settles where the script lives.
- `double/` and `double/SPEC-NOTES.md` are on the branch `build-python-double`. They
  were not on `main` when this ticket was written.

### Leads the investigation must follow

These are suggestions for where to look. None is a finding, and the page states only
what step 4 and step 5 show.

1. **The tie between two lapses.** Grant order in the double, lease-id order in the
   Rust, if the first reading holds. Two leases reach an equal `expires_at` when they
   are granted, or extended by a pull, renew, ack or nack, at one `now`. Find a sequence
   of calls where grant order and the order of the last extension differ, and show what
   each implementation does.
2. **The lease id ruled under finding 3.** On 2026-11-24 the maintainer ruled that a
   lease id is a UUIDv7; `tickets/T43-caller-contract.md` works that out. A UUIDv7 is a
   millisecond timestamp followed by random bits, so two ids drawn in one millisecond
   need not order as they were drawn. If the Rust breaks a lapse tie by id, say what the
   tie-break would become under that ruling. This is a consequence to show the
   maintainer, not a reason to question the ruling.
3. **Insertion order against expiry-then-arrival.** With one TTL per queue and a `now`
   that never decreases, the two orders of a shed queue agree. Show whether they can
   differ: the double holds no guard against a clock that steps back, and the Rust's
   `Queue::now` holds the latest reading. T42 owns the clock; this ticket only shows the
   case.
4. **Where the order of two lapses' entries is read.** The double's snapshot and
   `TickReport`; the Rust's `Snapshot`; a later tick's decay order; the operator listing
   that `tickets/T39-decide-q2-q6.md` adds, whose order is one of that ticket's
   undecided points; and removal for capacity, which the module orders by `shed_at` and
   `nacked_at` without a tie-break.
5. **A tick that stops partway.** The double commits each lapse and each decay as it
   goes, so the order decides what a tick leaves behind if one outcome fails its
   invariant check. Show the case. Whether a tick is atomic is T42's question.
6. **What an HTTP caller and an operator can tell today.** If the service reports
   nothing but three counts in a log line, say so plainly: the order is then visible to
   a caller of the library and to a test, and to nobody over HTTP until T39's listing
   lands.

### Risks (`CONVENTIONS.md` §13)

- **Reading passed off as running.** A statement about what an implementation does is
  quoted from a run, or it is marked as read and not run. The Rust list above is the
  example of what must not reach the page unverified.
- **An explanation that rules.** The page lays out options and what each makes visible.
  A sentence that says which option the specification should take is a finding against
  the page.
- **A probe left in the tree.** Step 4 and step 5 may write throwaway tests to observe
  an order. None is committed. A committed test would pin an order nobody has ruled on.
- **The documentation contract.** The page ends with open questions, and the validator
  rejects unfinished markers and placeholder prose. Write each question as a complete
  sentence with its options; `just check-docs` decides.
- **Two tickets, one script.** T36 also edits `scripts/diagrams.py` and the
  `just diagrams` row of `docs/reference/commands.md`. Whichever lands second re-reads
  the other's merged text.
- **A drawing that drifts.** Until T36 lands, nothing checks an SVG against the script.
  Rerun `just diagrams` after the last edit and show that the four files of decision
  0020 did not change.
- **lychee and typos over `tickets/`.** The hand-back notes write paths and test names
  as code spans, never as links.

## Goal

The handbook has one page, `docs/explanation/tick-order.md`, from which the maintainer
can rule on the order of work within one tick without reading either implementation.
The page states what the double does and what the Rust does, each backed by a quoted
run. It shows, with worked examples and diagrams, what each candidate order makes
visible to a caller of the library, to an HTTP caller and to an operator. It ends with
the questions to rule on and the options for each. Nothing else in the repository
behaves or reads differently, and the specification is untouched.

## Non-goals

- No ruling, and no recommendation of one option over another.
- No change to `docs/specs/pachinko.allium`, to any file under `crates/`, or to the
  double's modules and tests.
- No committed test, in either implementation. Tests that pin a ruled order belong to
  the ticket that lands the ruling.
- Nothing T42 owns: tick atomicity, an idle tick and the latest time, what a tick
  reports, the N37 guards, the Lease expiry comment, the clock source.
- No re-opening of `HeldRecordsOldestFirst`, of the order within one lease end, or of
  "lapses, then decays".
- No `CHANGELOG.md` entry: its sections are per crate, and no crate changes.
- No fix for T36's gap. This ticket shows its own diagrams match the script once.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/explanation/tick-order.md` | new | The page: kind `explanation`, topic `tick_order` |
| `docs/explanation/tick-order/*.svg` | new | The page's diagrams, drawn by the script |
| `scripts/diagrams.py` | shared, own lines | The new diagrams, and an output directory per diagram where there is one constant today |
| `docs/manifest.yml` | shared, own lines | The page's entry |
| `docs/README.md` | shared, own lines | The page's link under "Understand" |
| `docs/reference/commands.md` | shared, own lines | The `just diagrams` row, which names only `docs/decisions/0020/` |
| `double/SPEC-NOTES.md`, `double/README.md` | shared, own lines, if the base holds them | One line under N34 and under finding 7 that names the page; a claim step 5 shows to be false is corrected, and the hand-back says so |
| `tickets/README.md` | shared, own lines | T41's Status cell |
| `tickets/T41-tick-order-investigation.md` | ticket | `status:` and hand-back notes |

The page lives in the handbook, not beside the double, because it compares both
implementations, the double is not on `main`, and T42 must be able to cite it from
`main`. It is an `explanation` page because it says what an order means and to whom,
not how to do a task or what an interface is.

## Steps

1. **Authorisation required: the base.** The investigation reads `double/`, which is on
   `build-python-double` and was not on `main` when this ticket was written. Check
   whether `main` holds `double/pachinko_double/queue.py`. If it does not, ask the
   maintainer whether to wait for that branch to merge or to branch from it, and stop
   until the answer. Quote the answer in the hand-back, dated.
2. **The worktree.** Create the branch and its worktree from the base step 1 settled
   (`CONVENTIONS.md` §11). Run `just initialize` (network, authorised by this step). Run
   `just check` before any edit and quote its last line as the baseline.
3. **Read.** Re-read everything "What exists today" names, in the specification, the
   double, the Rust and the handbook, and note each statement that is no longer true.
   Read N33, N34, N35 and N37 and findings 7 and 9 of `double/SPEC-NOTES.md`, and read
   `tickets/T42-clock-model.md` if the base holds it, so the page hands it what it
   needs.
4. **Verify the Rust.** Read `crates/libpachinko/src/queue/` for the tick, the lapse and
   the decay (`expiry.rs`, `leases.rs`, `shed.rs`, `settle.rs`, `pockets.rs`), the store
   in `crates/libpachinko/src/records/memory.rs`, the id sources, and the tests under
   `crates/libpachinko/tests/queue/`. Then run. For each line of the unverified list,
   and for each of these questions, record the answer with the item that shows it and a
   quoted run:
   - In what order do the leases due at one `now` lapse, and what breaks a tie?
   - In what order do the entries of two lapses in one tick sit in each shed queue?
   - In what order do due entries decay, within a queue and between the two queues, and
     can a caller tell?
   - Is one pass enough for nothing to be due when the tick returns? Say why: which
     step could make something newly due at the same `now`.
   - What does `TickReport` show, and what does the service pass on?

   An existing test that shows an answer is cited by path and name and run with
   `just test`. Where none does, write a probe test, run it with `just test`, quote its
   output in the hand-back, and remove it. Use the `testing` feature's `Snapshot` to
   read the shed queues.
5. **Verify the double, and test N34's claim.** Run `just python-double`. Confirm each
   statement under "The Python double" by the test that shows it, or by a probe run the
   same way and removed. Then test N34's claim that the order of lapses changes no
   pocket and no record: say which state a lapse writes, argue from the rules why two
   lapses in one tick cannot touch the same pocket, record, lease or counter, and back
   the argument with a probe that applies the same due set in each order and compares
   the snapshots. Do the same for the Rust as far as its public and `testing` interfaces
   allow, and say where they do not.
6. **Follow the leads.** Work through each of the six leads in Context, and anything
   steps 4 and 5 turned up. For each, either build a sequence of calls that shows a
   visible difference, with the output of both implementations quoted, or say why none
   exists.

   **Adversarial review** (`CONVENTIONS.md` §14): the record of steps 4 to 6 against the
   source, before the page builds on it. Is any statement read and not run? Does a probe
   show what it is said to show, or would it pass under another order too? Is there an
   observable the list misses?
7. **Write the page.** Use the `review-docs` skill. `docs/explanation/tick-order.md`
   holds, in this order:
   - What a tick is, in a paragraph, and which rulings already bound it. Link
     `architecture.md` for the cost of a tick; do not restate it.
   - A table of the two implementations side by side: the order of lapses, the
     tie-break, the order of each shed queue, the order of decays, the report. Each cell
     names the item that decides it.
   - The worked examples. At least: two lapses with different `expires_at`; two with an
     equal `expires_at`; two lapses that each create a superseded record and a dead
     letter; a lapse with zero TTLs whose entries decay in the same tick; and one
     example for every lead that showed a difference. Each example gives the calls, the
     state before, what each implementation does, and what a caller of the library, an
     HTTP caller and an operator can each observe.
   - The candidate orders, and for each what it makes visible and what it costs an
     implementation. Include at least: what both do today; a tie-break by grant order,
     by lease id and by pocket position; a shed queue ordered across lease ends, and
     one left unordered; and a specification that states no order and says the order is
     not observable, with what would have to be true for that sentence to hold.
   - What the page hands to T42, by name.
   - The questions for the maintainer, each with its options and what each option
     makes visible. Start from these and add or drop as the evidence requires: does the
     specification order the lapses of one tick; what breaks a tie; does it order the
     entries two lease ends create, as `HeldRecordsOldestFirst` orders one end's; does
     it order decays, or say their order is not observable.

   Register the page in `docs/manifest.yml` with frontmatter that matches, and link it
   from `docs/README.md`. Run `just check-docs`.
8. **Draw.** Add the diagrams to `scripts/diagrams.py`, written into
   `docs/explanation/tick-order/`, and run `just diagrams`. One diagram for the order of
   one tick in each implementation, and one timeline for each worked example that needs
   one. Embed each with alt text that restates it. Use no `mermaid` fence in the page.
   Show that `git diff --stat -- docs/decisions/0020` prints nothing after the run.
   Update the `just diagrams` row in `docs/reference/commands.md`. If T36 has merged,
   follow where it put the script and satisfy its check.
9. **The double's notes**, if the base holds them: the line under N34 and under finding
   7 that names the page, and any correction step 5 requires. Run `just python-double`.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Does the
   page rule or recommend? Does every statement about an implementation trace to a
   quoted run in the hand-back? Does a diagram say more, or other, than its example?
10. **Authorisation required: the page goes to the maintainer.** Present the page and
    its questions. The maintainer may rule, ask for more examples, or defer to T42.
    Quote whatever is said in the hand-back, dated. Apply no ruling here: T42 lands it.
    A request for more examples returns to step 6.
11. **Close.** Confirm no probe is left: `git status --short` lists only the files in
    Files touched. Set `status: done` here and in `tickets/README.md`, and write the
    hand-back notes. Run `just check`.

    **Authorisation required:** pushing the branch and opening the pull request are
    each asked for separately.

## Acceptance criteria

- The base was settled at step 1 before any edit, and the answer is quoted with its
  date.
- Every line of the unverified Rust list is marked confirmed or corrected in the
  hand-back, each with the item that shows it and a quoted run headed by its commit.
- The page states, for each implementation: the order of lapses and its tie-break, the
  order of each shed queue across two lease ends, the order of decays, and what the
  tick's report and the service expose.
- N34's claim that the order changes no pocket and no record is confirmed or refuted
  for each implementation, by argument and by a quoted probe.
- Each of the six leads is answered by an example on the page or by a stated reason
  that no difference exists.
- The page carries the five worked examples step 7 names, the candidate orders, the
  hand-over to T42, and the questions with their options. It recommends none.
- The page is registered, its frontmatter equals its manifest entry, it is linked from
  `docs/README.md`, and `just check-docs` passes.
- Every diagram on the page is drawn by `scripts/diagrams.py`, has alt text that
  restates it, and `just diagrams` leaves `docs/decisions/0020/` unchanged.
- The diff against the base step 1 settled names nothing under `crates/` or
  `docs/specs/`, and no file under `double/` but `SPEC-NOTES.md` and `README.md`.
- Each adversarial review in Steps ran, and every valid finding is fixed or handed
  back.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). A
search that must find nothing passes only on its status 1, never on an error, and
follows a positive control over the same input. Replace `main` with the base step 1
settled.

```sh
set -o pipefail
just check-docs; echo "exit $?"
just test; echo "exit $?"
just python-double; echo "exit $?"
just diagrams; echo "exit $?"
# the redraw left decision 0020's files alone: no output, and git's exit 0
git diff --stat -- docs/decisions/0020; echo "exit $?"
# the page is registered, linked and drawn (each count at least 1, exit 0)
rg -c 'explanation/tick-order\.md' docs/manifest.yml docs/README.md; echo "exit $?"
rg -c 'tick-order/[a-z-]+\.svg' docs/explanation/tick-order.md; echo "exit $?"
# positive control: the diff is read and names the page (exit 0)
git diff main...HEAD --name-only | rg -c '^docs/explanation/tick-order\.md$'; echo "exit $?"
# nothing under crates/ or docs/specs/ changed. The diff is read into a file first, so a
# failed git read cannot pass as "no match": both lines must print "exit 0"
mkdir -p ai_tmp && git diff main...HEAD --name-only >| ai_tmp/t41-names.txt; echo "git diff: exit $?"
rg -n '^(crates|docs/specs)/' ai_tmp/t41-names.txt; [ "$?" -eq 1 ]; echo "exit $?"
# the page uses no mermaid fence: rg must exit 1
rg -n '^```mermaid' docs/explanation/tick-order.md; [ "$?" -eq 1 ]; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $?"
```

## Open points

- The base branch is step 1's to settle.
- The maintainer's answers at step 10, if any, are recorded here and land in T42.
- Whether any probe from steps 4 to 6 should become a committed test is for the ticket
  that lands the ruling. List the probes worth keeping in the hand-back, with their
  source quoted.

## Hand-back notes

### The base (step 1)

On 2026-12-05 the maintainer chose “Keep current base (Recommended)”. The
existing T41 worktree was at `df33604` and held the double. Local and remote
`main` at `611a86e` lacked `double/pachinko_double/queue.py`. The maintainer
also authorised merging `35268ec` if required baseline verification reproduced
the dependency yank. The baseline passed, so the comparison base is `df33604`.

### Baseline (step 2)

`df33604`, untouched worktree, `just initialize`, exit 0.

```text
Ready. Next: just check.
```

`df33604`, untouched worktree, `just check`, exit 0.

```text
All checks passed and the worktree is unchanged.
```

The restricted run stopped at `just lint` when Prek could not write its cache.
The named recipe passed with normal cache access, then the full baseline passed.

### The Rust, verified (step 4)

The entries below trace the initial reading to the source and to the quoted run.
The temporary trace printed at the actual map-entry removal, after the expiry check.
The walk assertion is reached through the integration tests in `queue/invariants.rs`.

| Initial reading | Result and evidence |
| --- | --- |
| One clock reading, due lapses before one decay pass | Confirmed by `queue/expiry.rs::tick_counting`, the one-read probe and `with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them` in `crates/libpachinko/tests/queue/decay.rs`. Lapses can create newly due shed entries. The decay rules only remove entries, so there is no new due work after this pass. |
| Expiry index, prefix and id tie-break | Confirmed by `queue/leases.rs::Leases::due`, `ids.rs::LeaseId` and the distinct and tied probes, including a script whose ids reverse grant order. `due_reads_the_due_prefix_and_the_entry_that_stops_it` and the integration test `a_tick_examines_only_what_is_due` in `crates/libpachinko/tests/queue/expiry.rs` verify the prefix. |
| Id source can make id and grant order agree | Confirmed by `lease_ids.rs::CountingLeaseIds` in the library and `lease_ids.rs::EpochSerialLeaseIds` in the service. The counting test asserts 1, 2, 3. The service test asserts a common epoch and serials 1 and 2 across clones. |
| Shed keys, shared counter and decay priority | Confirmed by `queue/shed.rs::Shed`, the actual removal trace and the shared-counter probe. The internal seeded boundary adds one qualification. At saturation, a later equal-expiry entry in the same category replaces the earlier entry at that key. |
| Held-order index | Confirmed by `records/memory.rs::MemoryRecords`, the held-position assertion in the lease-read test in `crates/libpachinko/tests/queue/settle.rs` and the lease-end test in `crates/libpachinko/tests/queue/lease.rs`. |
| Public report and walk | Confirmed by `queue/expiry.rs::TickReport`, `t41_expiry_precedes_id_and_id_breaks_the_tie`, the two-lapse probe and the walk assertion in `crates/libpachinko/tests/queue/walk.rs` against `walk/model.rs`. The lease vector shows order. The two decay counts omit identities and order. |
| Service and inspection | Refined by `queue/inspect.rs::Snapshot`, `crates/pachinko/src/actor.rs::sweep` and `crates/pachinko/src/http.rs::router` (route inventory by reading). The snapshot probe reads both lists. The sweep probe observes one count event and a unit acknowledgement. The owner test observes the ticker cause a lapse and the HTTP test sees an empty lease view and redelivery afterwards. |

`df33604` with temporary Rust probes, `NEXTEST_SUCCESS_OUTPUT=immediate just test`,
exit 0. Selected verbatim output follows.

```text
    T41 Rust whole snapshots equal after reversing just the shed-list order; next position Position(8)
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 30 arrival 1
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 30 arrival 3
    T41 decay trace libpachinko::queue::types::DeadLetter expiry 30 arrival 2
    T41 decay trace libpachinko::queue::types::DeadLetter expiry 30 arrival 4
    T41 Rust later report (2, 2), next tick empty
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 10 arrival 1
    T41 Rust raw 15 uses 20 and lapses only A, decays the stale entry; B lapses normally at 30 and letter decays
        PASS [   0.024s] (  7/281) libpachinko lease_ids::tests::the_counting_source_hands_out_one_two_three
    T41 Rust one clock read and two lapses share ended_at 4
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 50 arrival 1
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 50 arrival 3
    T41 decay trace libpachinko::queue::types::DeadLetter expiry 50 arrival 2
    T41 decay trace libpachinko::queue::types::DeadLetter expiry 50 arrival 4
    T41 Rust each list A50 B50, no decay at 40, four at 50
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 51 arrival 1
    T41 decay trace libpachinko::queue::types::SupersededRecord expiry 52 arrival 3
    T41 decay trace libpachinko::queue::types::DeadLetter expiry 11 arrival 2
    T41 decay trace libpachinko::queue::types::DeadLetter expiry 12 arrival 4
    T41 Rust distinct B@11 before A@12 despite id 2 > 1
    T41 Rust same grant B,A and renew A,B; B id 20, A id 10, observes ["a", "b"]
    T41 Rust same grant B,A and renew A,B; B id 2, A id 3, observes ["b", "a"]
        PASS [   0.010s] ( 24/281) libpachinko queue::leases::tests::due_reads_the_due_prefix_and_the_entry_that_stops_it
    T41 Rust shared shed counter S1 D2 S3
    T41 Rust seeded saturation boundary: last equal-expiry insertion replaces first
        PASS [   0.009s] ( 33/281) libpachinko queue::shed::tests::take_due_removes_the_prefix_and_reads_one_entry_past_it
        PASS [   0.011s] ( 46/281) libpachinko::queue decay::with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them
        PASS [   0.009s] ( 60/281) libpachinko::queue expiry::a_tick_examines_only_what_is_due
        PASS [   0.008s] (101/281) libpachinko::queue lease::the_entries_one_lease_end_creates_come_out_smallest_held_position_first
        PASS [   0.009s] (153/281) libpachinko::queue settle::the_lease_read_shows_every_held_record_with_its_mark_smallest_position_first
    T41 observed one sweep log event across a nonempty and empty tick: [{"decayed_dead_letters": "2", "decayed_superseded": "2", "lapsed": "2", "message": "tick"}]
        PASS [   0.012s] (172/281) pachinko actor::tests::the_owner_applies_the_tickers_ticks_and_a_lease_lapses
        PASS [   0.008s] (216/281) pachinko lease_ids::tests::two_ids_differ_and_share_the_epoch
        PASS [   0.165s] (245/281) libpachinko::queue invariants::every_invariant_holds_after_every_step_of_any_walk
        PASS [   0.068s] (263/281) pachinko::http a_lease_nobody_renews_lapses_and_its_record_goes_to_another_consumer
     Summary [   2.284s] 281 tests run: 281 passed, 0 skipped
```

### The double, and N34's claim (step 5)

`Queue.tick` reads once and checks and commits each outcome. The existing tests in
`double/tests/test_decay.py` exercise that reading
(`test_a_tick_reads_the_clock_once_and_every_outcome_shares_its_now`), stable
expiry sorting (`test_one_tick_lapses_in_expires_at_order_then_grant_order`),
repeated checking (`test_the_checker_runs_after_each_lapse_and_each_decay`)
and both zero TTLs
(`test_with_zero_ttls_a_lapses_entries_decay_in_the_tick_that_made_them`). The temporary probes observe insertion order even
with opposing expiries and verify identities from all three `TickReport` tuples.
For cross-category order they capture the states seen by the real checker.

N34 holds for pocket and live-record state when both lapses complete in the ordinary
counter range. Each active lease has its own pocket and consumer. Its lapse closes
its lease, frees only its pocket's held records, increments only its pocket's
expiry count and updates the pocket status. Pocket-order index changes use distinct
rows. Kept live records reuse a held or deferred position and there is no new
position allocation. Rust's shared shed arrival counter advances and assigns
different keys under reversal. The full paired snapshots compare equal in both
implementations after reversing the two shed lists. Python reverses only the due
enumeration in the control. Rust uses private `lapse` at the same effective time
for the reverse control, since its public API chooses the order itself.

N34's unrestricted statement about live state was false in the double. The real
`NackedBeforeExpiry` failure leaves the committed prefix in place. If the failing
lapse comes first even that prefix disappears. The notes now distinguish this case.
The seeded Rust counter observation concerns shed membership. The Rust rollback
control follows its own nondecreasing clock and makes no claim about tick atomicity.

`df33604` with temporary Python probes, `just python-double`, exit 0. Selected
verbatim output follows.

```text
Ran 285 tests in 0.139s
OK
T41 python each shed list A50 B40, sampled at 40 False decays at 50 ('a', 'b')
T41 python each shed list A50 B40, sampled at 40 True decays at 50 ('a',)
T41 python superseded due 53 removed before letters due 13; y nack 2 before a nack 1 [((), ('y', 'a')), ((), ('a',)), ((), ())]
T41 python reclaimed A, last renew A then B, ties {'lease-2': 20, 'lease-3': 20} ('b', 'a')
T41 python distinct due 11 B, 12 A ('b', 'a')
T41 python checker rejects B (nack 20, expiry 15); reverse? False A QUEUED due superseded entry retained
T41 python checker rejects B (nack 20, expiry 15); reverse? True A LEASED due superseded entry retained
T41 python lapses, both shed lists and later decay ('a', 'b') next_position 8
T41 python lapses, both shed lists and later decay ('b', 'a') next_position 8
```

### The leads (step 6)

| Lead | Evidence |
| --- | --- |
| Last extension differs from grant | Reclaimed A is later-granted than B, then renews first. Python and the ascending Rust id source select B, A. Rust with ids 20 for B and 10 for the new A selects A, B. |
| UUIDv7 | The scripted-id control shows what reversing numeric ids does. The generator consequence is analysis from RFC 9562 §5.7 and the UUIDv7 ruling. Neither probe uses a UUIDv7 generator. |
| Insertion or expiry then arrival | The rollback control puts A50, B40 in each Python list. Sampling at 40 tests eligibility behind the head. The fresh tick at 50 distinguishes insertion from expiry-first removal. The same calls in Rust leave both entries due at 50 because the effective clock clamps. |
| Reading two lapses' entries | Paired snapshots and later reports above. The actual Rust removal trace distinguishes the categories and their removal order. T39 listing and capacity ties are prospective, based on route and queue source inventory and the `NeverRefusedForCapacity` text. |
| Stops partway | Order changes A's status after a genuine rejected Python outcome. At Rust's effective 20 only A is due, and the already-due superseded entry decays. The following tick at 30 processes B and its letter. |
| HTTP and operations | HTTP confirms completed state changes, while the separate sweep trace shows the aggregate log. The router inventory gives the current endpoint boundary. |

#### Temporary probe sources for T42

These are excerpts of the temporary tests, after setup. They show the assertions to
consider once the specification settles the order. The source files were removed
from the worktree after the runs.

Rust's tied-id control, after the first A has lapsed and been reclaimed.

```rust
    q.renew(&ConsumerId::new("c1"), a).unwrap();
    q.renew(&ConsumerId::new("c2"), b).unwrap();
    clock.set(at(20));
    let report = q.tick();
    let rows = lapsed(&report.lapsed);
    assert_eq!(rows.iter().map(|x| x.0).collect::<Vec<_>>(), expected);
    assert_eq!(rows.iter().map(|x| x.2).collect::<Vec<_>>(), [at(20); 2]);
```

Rust's two-lapse composition control, after checking that both lapses were due.

```rust
let same_now = reversed.now();
assert_eq!(same_now, at(10));
for id in [b, a] {
    assert_eq!(reversed.lapse(id, same_now).unwrap().id, id);
}
let normal = q.snapshot();
let mut other = reversed.snapshot();
assert_eq!(shed(&normal), [(); 2].map(|()| vec![("a", at(30)), ("b", at(30))]));
assert_eq!(shed(&other), [(); 2].map(|()| vec![("b", at(30)), ("a", at(30))]));
assert_eq!(normal.next_position, before.next_position);
assert_eq!(normal.superseded.iter().map(|x| x.shed_at).collect::<Vec<_>>(), [at(10); 2]);
assert_eq!(normal.dead_letters.iter().map(|x| x.nacked_at).collect::<Vec<_>>(), [at(0); 2]);
other.superseded.reverse();
other.dead_letters.reverse();
assert_eq!(normal, other);
```

Python's failed-outcome control compares the same due set in both orders.

```python
self.assertEqual(keys(original(before, T0 + 15)), ("a", "b"))
if reverse:
    with patch.object(expiry, "due_lapses", lambda state, now: original(state, now)[::-1]):
        with self.assertRaisesRegex(InvariantsBroken, "after it expires"):
            q.tick()
else:
    with self.assertRaisesRegex(InvariantsBroken, "after it expires"):
        q.tick()
after = q.snapshot()
expected = PocketStatus.LEASED if reverse else PocketStatus.QUEUED
self.assertEqual(after.pockets_keyed("a")[0].status, expected)
self.assertEqual(after.pockets_keyed("b")[0].status, PocketStatus.LEASED)
self.assertFalse(after.dead_letters)
self.assertEqual(after.superseded, before.superseded)
self.assertEqual(keys(after.superseded), ("s",))
if reverse:
    self.assertEqual(after, before)
```

Python's separate tie control supplies descending ids through the public constructor.
The complete source is in the review scratch directory.

```python
first = batch(queue, "c1", 10).lease
second = batch(queue, "c2", 10).lease
self.assertEqual((first, second), ("lease-z", "lease-a"))
self.assertGreater(first, second)
self.assertEqual(
    tuple(lease.expires_at - T0 for lease in queue.snapshot().leases),
    (10, 10),
)

clock.set(T0 + 10)
lapsed = tuple((lease.pocket, lease.id) for lease in queue.tick().lapsed)
self.assertEqual(lapsed, (("a", first), ("b", second)))
```

### Adversarial reviews

#### Checkpoint 1, steps 4 to 6

Two focused Antigravity `agy` 1.5.25 reviews with `gemini-4-neon-medium`
covered conformance and breakage. Longer file-based and inline requests timed
out. The focused breakage reply ended partway through its third item. Separate
full-artifact Codex `gpt-6.2-astra` reviewers covered both lenses, and an
independent triage agent checked the findings against the source and runs.
The raw reports and verdicts are under `ai_tmp/review/T41-1/`.

| Finding | Verdict and disposition |
| --- | --- |
| C1, B3, NB1 | Valid. The public `PocketRecords::end_lease` callback can expose lapse order. The handbook names it and scopes composition to `MemoryRecords` in the Rust run. The callback's real signature takes a mutable store and no lease id. `Queue`'s debug output also shows the shed maps as diagnostics. |
| C2, NC6, NB3 | Valid limit on the Rust evidence. The ordinary trace records actual removal keys and the reversed Rust snapshot supports an inference about later removal. Both Python branches run the later tick and assert identities. |
| B1, NC1 | Valid. Sequential Python ids could hide an incorrect lexical-id tie-break. A descending-id control through the public constructor now isolates grant order. |
| B2, NC10 | Valid. Matching counts could hide a swapped log field. The service control with three distinct counts now checks both field names and values. |
| NC2 | Invalid. The Rust tie probe runs both ascending and descending ids after the same reclaim and renew sequence. The original Python probe runs the matching sequence and its separate control discriminates lexical id order. |
| NC3, NC4 | Valid boundaries on claims. Runtime UUIDv7 and capacity tests would require behavior outside the current implementations and ticket. Both consequences are marked prospective. |
| NC5, NB2 | Valid scope qualification. The empty-shed, two-lapse controls assert the two opposite list orders before comparing snapshots with just those lists reversed. The comparison does not cover arbitrary custom stores or all internal state. |
| NC7, NC8 | The claimed omission of the rollback and raw-15 outcomes is invalid. The probes assert those results. The Rust rollback control does not establish whole-tick atomicity, and the successful paired experiment applies to its demonstrated setup. |
| NC9 | Invalid as a missing runtime test. The HTTP regression checks an empty lease read and subsequent redelivery with the expected pocket and record; the router inventory establishes the route boundary by reading. |

`df33604` with the lone temporary Python tie control, `just python-double`, exit 0.

```text
Ran 281 tests in 0.139s
OK
T41 Python equal expiry 10, descending ids in grant order: (('a', 'lease-z'), ('b', 'lease-a'))
```

`df33604` with the lone temporary Rust sweep control,
`NEXTEST_SUCCESS_OUTPUT=immediate just test`, exit 0.

```text
    T41 observed one sweep log event with distinct counts across a nonempty and empty tick: [{"decayed_dead_letters": "3", "decayed_superseded": "1", "lapsed": "2", "message": "tick"}]
     Summary [   2.307s] 274 tests run: 274 passed, 0 skipped
```

Both supplemental controls were removed. The double's N34 now distinguishes
successful lapses from an invariant failure that leaves a committed prefix.

#### Checkpoint 2, steps 7 to 9

Two focused Antigravity `agy` 1.5.25 reviews with `gemini-4-neon-medium`
returned conformance and breakage findings. The longer requests produced no
findings before timing out. Independent Codex `gpt-6.2-astra` reviewers covered
the complete diff with both lenses. A separate triage agent checked each finding
against the pinned source, runs and ticket. No finding required a new probe or
a second review round. The reports and verdicts are under `ai_tmp/review/T41-2/`.

| Finding | Verdict and disposition |
| --- | --- |
| C2-1, B3 | Valid. The rollback test distinguishes insertion from expiry within a category. The candidate table and questions now cover that separate choice and the cross-category choice. The Python cross-category example also distinguishes insertion from nack stamps. |
| C2-2 | Valid. The page now quotes a pinned, executed equal-deadline control from each implementation. |
| C2-3, B1, B2 | Valid. The examples now give the two publications, independent consumers and the TTL setup before the relevant calls. |
| B4, Neon 1.2, 1.3 | Valid. Rust shares an arrival counter. The seeded run demonstrates membership changing at a storage-key collision. The callback claim follows separately from the public trait and its call site. |
| B5 | Valid. The tied timeline now shows one pull at time 10. |
| Neon 0.1, 0.2 | Valid. The page explains another primary lapse key and how leaving lapse order open can expose either sequence. |
| Neon 0.3 | The timeline already shows the tested orders. The tie-break alternatives belong in the comparison table, including renewal order. The observed rows are labeled more explicitly. |
| Neon 0.4 | The ticket requires explaining report and failure-state visibility. The page now names T42's ownership before presenting those observations as part of the options. |
| Neon 0.5 | The page compares both implementations and all three audiences. Per-example service consequences are now labeled as derived. |
| Neon 1.1 | Valid. Snapshot comparisons cover the double and Rust's testing interface over `MemoryRecords`. The ordinary Rust removal trace was observed. Reversed Rust removal order is inferred. |
| Neon 1.4, 1.5, 1.6 | Valid evidence qualifications. The page now gives both executed Python rollback paths, the Rust partial-tick counts and timestamps, and the direct HTTP test's scope. The rollback diagram separates the two runs. |

The verification below reruns the reviewed artifacts. The nine SVGs were also
rendered for a visual check. The timeline cards have room for three lines.

### The maintainer's response (step 10)

On 2026-12-05 the maintainer chose “Defer to T42 (Recommended)”. All four
questions go to T42: the primary lapse order, equal-deadline ties, shed
additions across lease ends, and decay order and visibility.

### Verification

`df33604` with the reviewed changes in the worktree and the probes removed.

| Command | Exit | Output |
| --- | --- | --- |
| `just check-docs` | 0 | `Validated 51 pages and 52 canonical topics.` |
| `just test` | 0 | `273 tests run: 273 passed, 0 skipped` and doctest groups of `110 passed`, `4 passed` and `26 passed` |
| `just python-double` | 0 | `Ran 280 tests in 0.123s`, `OK` |
| `just diagrams` | 0 | Lists 4 decision diagrams and 9 tick-order diagrams. The final line is `docs/explanation/tick-order/partial-tick.svg`. |
| `git diff --stat -- docs/decisions/0020` | 0 | No output. |
| `git diff --exit-code -- docs/decisions/0020 docs/explanation/tick-order` | 0 | No output after regenerating from the formatted script. |
| `git diff --check df33604 --` | 0 | No output. |

`df33604` with the reviewed staged diff, checked against the agreed base.

```text
decision 0020 git diff exit 0
docs/README.md:1
docs/manifest.yml:1
registration and navigation exit 0
9
diagram links exit 0
git diff exit 0
1
scope positive control exit 0
crate and specification changes: rg exit 1
disallowed double changes: rg exit 1
Mermaid fences: rg exit 1
```

`git status --short` listed only the reviewed paths declared by the ticket.
No temporary probe remained. The documentation check passed after granting
Prek access to its cache. EditorConfig flagged continuation indentation in
the first full gate. The formatting fix regenerated byte-identical SVGs,
and `just lint` exited 0 with `EditorConfig` marked `Passed`.

`df33604` with the reviewed staged diff, `just check`, exit 0.

```text
All checks passed and the worktree is unchanged.
```

`db69bdb`, verification on the committed investigation against the agreed
base `df33604`. The scope check exited 0.

```text
decision 0020 git diff exit 0
docs/README.md:1
docs/manifest.yml:1
registration and navigation exit 0
9
diagram links exit 0
git diff exit 0
1
scope positive control exit 0
crate and specification changes: rg exit 1
disallowed double changes: rg exit 1
Mermaid fences: rg exit 1
```

`git diff --exit-code df33604...HEAD -- docs/decisions/0020` exited 0
with no output. `just check` exited 0, ending with the following line.

```text
All checks passed and the worktree is unchanged.
```

After the gate, `git status --short` exited 0 with no output.
