---
title: "Tick order"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [tick_order]
requires: []
---

# Tick order

> **Status: not implemented.** The code this page describes was removed on 2026-12-29
> ([decision 0037](../decisions/0037-clean-slate.md)). It is kept as design input for the
> MVP. Where it and [`docs/specs/pachinko.allium`](../specs/pachinko.allium) disagree, the
> specification wins.

A tick samples time once (`max(now, latest)`), moves `latest` forward via
`TickMovesTimeOn`, and processes the active leases and shed entries due at that held
time (`expires_at <= latest`). A lapse ends the lease and frees its held records. The
pocket parks at the expiry threshold, keeps its position if it still has records below
that threshold, or goes idle. Decay removes a superseded record or dead letter.
`HeldRecordsOldestFirst` orders the records freed within one lease end by held
position. Under `TickDrains` and `TickAppliesInOrder` (ruled on 2026-12-08 in
[Decision 0026](../decisions/0026-clock-model.md)), all due lapses precede all due
decays at that `latest` time (including decays of entries made with zero TTL): lapses
run by earliest `expires_at` with equal-expiry ties broken by grant order, shed
entries across several lease ends follow lapse order, and decays run superseded records
then dead letters, each category ordered by `expires_at` then creation order.
`TickReportsLeasesAndCounts` specifies that a tick reports the lapsed leases in order
and the two decay counts. See [the specification](../specs/pachinko.allium),
[architecture](architecture.md) for the cost of a tick, and
T41's runs and source notes (archived at commit `2ea0c5f`).

## The implementations today

| Work | Python double | Rust library and service |
| --- | --- | --- |
| Read time and select lapses | `Queue.tick` reads the clock once, takes effective time `at = max(now, latest)` (`TickMovesTimeOn`), commits `latest = at`, and sorts active leases with `expires_at <= at` by `expires_at`. | `Queue::tick_counting` takes one effective `at = max(now, latest)` (`TickMovesTimeOn`), advances `latest` to `at`, and reads the due prefix of `Leases::due`'s `(Timestamp, u128, LeaseId)` index. |
| Break equal-expiry ties | `due_lapses` uses Python's stable sort over the snapshot's leases, which `_State.snapshot` reads in grant order. | `Leases::due` keys by `(expires_at, grant_sequence, id)`, where `grant_sequence: u128` increases monotonically at each grant, so every `LeaseId` source gives grant order. |
| Add shed entries | `lease_end.end_lease` frees held records by position. `Outcome.create` appends entries to each queue in creation order across lease ends, stamped at `at`. | `MemoryRecords::end_lease` visits held keys by position. `Shed::keep` and `keep_dead_letter` key each queue by `(expires_at, arrival)`, stamped at `at`, sharing one arrival counter. The testing `Snapshot` reads the queues by those keys. |
| Remove due shed entries | After the lapses, `Queue.tick` takes a fresh snapshot. `decay.due_superseded` and `due_dead_letters` filter entries with `expires_at <= at` sorted by `(expires_at, creation_order)`. Each outcome is checked and committed separately, superseded records first. | `Shed::decay` takes the due prefix (`expires_at <= at`) of the superseded queue, then the due prefix of the dead-letter queue. Within a queue, `take_due` walks by expiry then arrival. |
| Report and exposure | `TickReport` has `(lapsed, decayed_superseded, decayed_dead_letters)`: lapsed `Lease` tuples in lapse order and two decay counts. The double supplies no HTTP service. | `TickReport` has `lapsed: Vec<Lease>` in lapse order and two decay counts (`decayed_superseded`, `decayed_dead_letters`). `actor::sweep` acknowledges with unit and emits one info event with three counts when work was done. The HTTP router has lease reads and consuming actions. Its route set has no tick report or shed listing. |

![One Python tick reads effective time max(now, latest) and commits TickMovesTimeOn, checks and commits each due lapse by expiry then grant order, then each due superseded record by expiry then creation order, then each due dead letter by expiry then creation order.](tick-order/python-tick.svg)

![One Rust tick reads effective time max(now, latest) and advances latest (TickMovesTimeOn), lapses the due prefix by expiry then grant order, then removes due superseded prefix then due dead-letter prefix, each by expiry then arrival.](tick-order/rust-tick.svg)

A Rust caller can also supply a `PocketRecords` store. From the trait and its
call site, a store can observe the order of its `end_lease` callbacks independently
of the report or testing snapshot. Debug output from `Queue` also displays the
shed maps as diagnostics. The service supplies `MemoryRecords`.

## Worked examples

Times below are milliseconds relative to the start of each example. A and B name
pockets and their current leases where the action is on a lease. In the service,
the queue owner serializes a sweep with HTTP actions. After a sweep an HTTP
caller can see an empty lease view or pull a requeued record, as the HTTP lapse
test demonstrates in one case. The examples distinguish that final state from
report rows, testing snapshots and the operator's aggregate log. The per-example
HTTP and operator consequences are derived from that test and the sweep's
aggregate fields.
[HTTP API](../reference/http-api.md)

### Two different deadlines

With a lease TTL of 10 and two consumers, publish A and then B at 0.
The first consumer pulls A at 0 and renews it at 2. The second pulls B at 1.
Before tick 12 both leases are active, B due at 11 and A at 12. Both reports
list B then A. Rust does so even with B's numeric id greater than A's.

The library caller can see both ended leases in order. Over HTTP both lease
views can be empty after the sweep and both unsettled records available to
pull. The operator sees two lapses and zero decays.

![Pull A at 0, pull B at 1, and renew A at 2. At tick 12 both implementations lapse B due at 11, then A due at 12.](tick-order/distinct-expiries.svg)

### Two equal deadlines after renewal

Publish A before B. Pull A at 0 and B at 1 with a lease TTL of 10. Tick at 10
to lapse the original A. Pull A again, then renew the new A before renewing B,
all at 10. At tick 20, the active leases were granted B then A, last renewed
A then B, and both expire at 20. A has the earlier pocket position.

Both implementations report B then A (`TickAppliesInOrder`), breaking equal `expires_at`
ties by grant order regardless of `LeaseId`: Python stores active leases in grant order,
and Rust indexes active leases by `(expires_at, grant_sequence, lease_id)` using a
monotonic `u128` grant sequence. Scenario `S103` pins equal-expiry grant order over
reverse renewal order in both implementations, and `Leases`'s unit test pins descending
ids (`20` then `10`) directly on the due index, independent of `Queue`'s strictly rising
`UUIDv7` check. HTTP sees the
completed lapses and the available pockets, while the operator sees two lapses and zero
decays for tick 20.

![Pull A at 0 and B at 1. At 10 lapse and reclaim A, then renew A before B. At 20 both Python and Rust lapse B then A in grant order, even when Rust is given scripted ids 20 for B and 10 for A.](tick-order/tied-expiries.svg)

Because Rust's due index keys by grant sequence before `LeaseId`, introducing UUIDv7
or any non-monotonic id source under
[decision 0025](../decisions/0025-caller-contract.md) leaves equal-expiry lapse order
fixed in grant order.
[RFC 9562](https://www.rfc-editor.org/rfc/rfc9562.html)

### Two lapses add to both shed queues

Set the lease TTL to 10 and both shed TTLs to 20. At 0, pull A and B, each
holding `s` and `d`. Publish a newer `s` to each pocket, leaving it deferred,
and nack each `d`. Before tick 10 both leases expire at 10 and both shed queues
are empty. Each lapse adds one superseded `s` and one dead letter `d`. In the
normal runs both lists show A then B, with `shed_at = 10` for each superseded
record, `nacked_at = 0` for each dead letter, and `expires_at = 30` for all four.

Reversing the same due set reverses both lists. The double's snapshots and
Rust's testing snapshots over `MemoryRecords` compare equal after reversing
just the two shed lists. Each successful lapse writes its own
lease, consumer association, pocket, held records and pocket expiry count. Its
pocket-order index changes concern its own row. A retained record reuses its
held or deferred position, so neither lapse allocates a queue position. Exclusive
leases keep the per-pocket writes disjoint. From `Shed::keep` and
`keep_dead_letter`, Rust advances a shared counter and assigns different
internal keys under reversal.
An internal probe seeded that counter at saturation and showed that a later
same-category insert at equal expiry replaces the earlier row. That boundary can
change shed membership. The call to `PocketRecords::end_lease` from
`Pockets::lapse` lets a caller-supplied store observe lapse order.

At tick 30 both implementations report `lapsed` empty and two decay counts of two in
`TickReport` (`TickReportsLeasesAndCounts`). Internally, Python's `Outcome` removes
`A` then `B` in each category (creation order), and Rust removes superseded arrivals 1
and 3 and then letter arrivals 2 and 4. The effect on Rust's removal order under
reversal is inferred from the reversed snapshot and the expiry-and-arrival
index. The HTTP caller can retrieve the requeued versions, and the operator sees
two lapses at 10 and four decays in the two category counts at 30. Neither
surface gives the entry sequence today.

![At 0 prepare two held records per pocket, defer a new s and nack d. At 10 A then B gives both shed lists A then B, and a reversed control gives B then A. All entries are due at 30. Both implementations report no lapsed leases and two counts of two.](tick-order/paired-shed.svg)

A shed listing under
[decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md) could expose the
list order if it reads out the storage order.
`NeverRefusedForCapacity` separately specifies reclaiming superseded records by
minimum `shed_at` before any dead letter, then dead letters by minimum `nacked_at`.
It leaves stamp ties open. If a reclaim implementation uses arrival for ties,
evicting one of two tied entries can expose a different survivor even through
an unordered listing. The current route and queue source show no such listing
or capacity reclaim. These are consequences of prospective interfaces.
[Decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md)

### Zero TTLs drain in the lapse's tick

Pull a pocket holding `s` and `d`, defer a newer `s`, then nack `d`. Before its
deadline both shed queues are empty. With both shed TTLs zero, tick at the
deadline. The lapse and both decays occur at the same instant. The newer `s`
stays queued. Both the double and Rust report the lapsed lease and one decay in
each category (`decayed_superseded = 1, decayed_dead_letters = 1`). HTTP can see the
lease gone and pull the newer record. The operator's three counts are all one.

A lapse can make shed work newly due by assigning `expires_at = latest`. A decay
only removes an entry. Selecting decays after all lapses (`TickDrains`) is therefore
enough to drain the work at the held time on a successful tick.

![Before the deadline the newer s is deferred, d is nacked, and both shed queues are empty. The lapse adds one entry to each shed queue with zero TTL. The same tick decays both and leaves the newer s queued.](tick-order/zero-ttl.svg)

### A clock that goes backward

Use the paired setup with lease TTL 100 and both shed TTLs 20. Release A at 30,
then set the clock back to 20 and release B. Both the Python double and Rust now hold
`latest` at 30 (`TimeNeverDecreases`). Each release stamps its entries at effective time
30, so both shed lists hold A then B due at 50. Tick 40 advances `latest` to 40 with zero
decays, and tick 50 removes two per category (`A` then `B` by creation order / arrival).
A library caller sees the counts and can use snapshots to inspect the stamps; over HTTP
both releases already ended their leases, and the operator gets no work event at 40 and
two decays per category at 50. On a hand-built `Snapshot` where two entries carry
distinct deadlines (A due at 50 behind B due at 40), the double's decay filter sorts by
`(expires_at, creation_order)` (`TickAppliesInOrder`), matching Rust's expiry-then-arrival
index.

![Release A at 30, then release B with the clock set to 20. Both Python and Rust hold effective time at 30, stamp both entries due at 50, report no decays at tick 40, and decay two per category at tick 50.](tick-order/backward-clock.svg)

### Category order can run against deadline order

Set superseded TTL to 50 and dead-letter TTL to 10. In the double, pull held
records in position order `s`, `y`, `a`, defer a newer `s`, nack `a` at 1 and
`y` at 2, and release at 3. At tick 53, the checker snapshots show the
superseded `s` due at 53 removed first, then `y` and `a` due at 13. The letters
were created by held position and decay in that creation order (sharing `expires_at = 13`)
despite the reverse order of their nack stamps.

In the Rust run with those TTLs, release the paired A and B pockets at 1 and
2. At tick 52 the trace removes superseded entries due at 51 and 52, then
letters due at 11 and 12. Both implementations expose the same summary counts in
`TickReport` (one superseded, two letters in the double run; two of each in Rust), so the
operator sees only those counts and zero lapses, and the HTTP routes expose no individual
decay.

![Python tick 53 removes superseded s due at 53, then letters y and a due at 13. Rust tick 52 removes superseded entries due at 51 and 52, then letters due at 11 and 12.](tick-order/cross-queue.svg)

### A tick that stops partway

Pull A and B at 0 with lease TTL 10 and create an unrelated stale superseded
entry due at 10. Use dead-letter TTL zero. Set time to 20 and nack B, then
set time back to 5 and renew B before a tick processes its lease. Both Rust and the
Python double now hold `latest` at 20 during the renewal (giving B an expiry at 30) and
during the raw tick at 15: both lapse only A at `ended_at = 20` and decay one
superseded entry (zero dead-letter decays), then at 30 both lapse B and decay one dead
letter. Rust library callers see the two reports; the service's HTTP reads reflect the
state after each completed sweep, and the operator sees separate count events.

On a hand-built corrupted snapshot (outside `Queue`'s own transitions, with
`max_consecutive_expiries = 2`, a due at `10`, b due at `11`, an unrelated stale
superseded entry due at `10`, and b's pocket still `leased` with `consecutive_expiries =
2` so every invariant holds before the tick), Python's `Tick` step still checks and
commits each outcome in order: at tick 15, `TickMovesTimeOn` commits `latest = 15`, a
lapses successfully first (`a` becomes `queued` with `consecutive_expiries = 1`), and
then b's lapse fails `ExpiriesWithinLimit` (`consecutive_expiries = 3 > 2`), leaving
`latest = 15`, a queued, b leased, and the stale entry due; a control reversing the due
order fails b first and keeps a leased too.

![With the clock backward at renewal and tick 15, both Python and Rust hold time at 20, lapse A at 20 with one superseded decay, renew B to 30, and lapse and decay B at 30. On a hand-built corrupted state, Python commits TickMovesTimeOn and A before rejecting B on ExpiriesWithinLimit, or keeps A leased if due order is reversed.](tick-order/partial-tick.svg)

## Candidate orders and implementation costs

[Decision 0026](../decisions/0026-clock-model.md) (ruled on 2026-12-07 and 2026-12-08) and
`.scratch/tickets/T55-land-clock-model.md` settled the open clock, tick report, and order
choices weighed against these traces as `Timekeeping`'s `TickDrains`,
`TickAppliesInOrder`, `TickReportsLeasesAndCounts`, and `TimeNeverDecreases`. The table
below keeps the candidate orders T41 compared beside what each choice requires.

| Choice | Observation and cost |
| --- | --- |
| Earliest expiry, grant order for ties (ruled) | The report and any lapse callbacks follow B then A in the tied example. Python already retains grant order; Rust keeps a monotonic `u128` grant sequence per active lease and indexes due lapses by `(Timestamp, u128, LeaseId)`. |
| Earliest expiry, lease id for ties | Reports and callbacks follow the id values. This was Rust's earlier index key before `T55`; UUIDv7 generator choices could have affected ties. |
| Earliest expiry, pocket position for ties | The reclaimed A could go before B. Both implementations would need to read positions for equal deadlines or maintain them in the index with the lease. |
| Earliest expiry, renewal order for ties | The reclaimed A would go before B. Both implementations would need to retain a renewal sequence for equal deadlines and define how a lease that was never renewed participates. |
| Another primary order among due lapses | Pocket position or grant order can put A first in the distinct-deadline example. Both implementations still need to find the due set. Applying a second key after selection adds an ordering step unless an index supports both. |
| Leave lapse order to the implementation | Callers could receive either sequence in reports, callbacks and any shed listing that exposes it. If a tick could stop partway, callers would also observe the resulting prefix. |
| Order shed entries across lease ends (ruled) | Appending in lapse order extends the per-end ordering into a stream of ends. Keying by expiry and arrival supports indexed expiry removal, as in Rust. |
| Leave shed queues unordered | Membership and eligibility still need to be tracked, including multiple equal entries. An implementation can retain an expiry index, with listing and capacity selection deciding what order or survivors the caller sees. |
| Decay in insertion order within a category | Filtering an insertion-ordered queue must look beyond an ineligible head or use another index to locate eligible entries. |
| Decay by expiry then creation order within a category (ruled) | Rust removes the due prefix of each `(expires_at, arrival)` queue; Python sorts due entries by `(expires_at, creation_order)`. Python returns the decay identities internally via its `Outcome`, narrowed to category counts on `TickReport`; Rust reports counts only. |
| Leave order within a decay category unspecified | A caller that receives decay identities cannot rely on a particular sequence, and an implementation can use whichever structure supports finding the due entries. |
| Decay by category, then expiry within each category (ruled) | Superseded records run before dead letters, and each category walks by expiry then creation order. Merging across categories by expiry would instead process dead letters first in the cross-queue example. |
| State no order and make it unobservable | Within the stated surfaces, reports and listings would need order-independent representations or a canonical order independent of execution. Visible membership must be invariant under the execution order, including survivors after tied reclaim or the key collision demonstrated by the seeded arrival-counter probe. Failures must expose equivalent state. A contract that covers caller-supplied stores must account for callbacks. |

## Evidence for T42

The drain examples show why lapse precedes decay (`TickDrains`). The backward-clock
and partial-tick comparisons distinguished the old double's bare clock from Rust's hold
(`TimeNeverDecreases`). The reports and traces showed which ordering details cross a
library boundary. Each point T41 gathered evidence for was ruled in
[Decision 0026](../decisions/0026-clock-model.md) and landed in
`.scratch/tickets/T55-land-clock-model.md`:

- **Clock source, latest time, and idle ticks:** Ruled as the queue's `latest` time, the
  `TickMovesTimeOn` rule on `Timekeeping`, and anchored monotonic in `SystemClock` for
  the service (N33, atomicity, latest time on idle ticks).
- **Expiry guards (N37) and Clock expiry rules:** Updated the three temporal triggers
  (`LeaseLapses`, `SupersededRecordDecays`, `DeadLetterDecays`) to compare `expires_at <=
  max(now, queue.latest)` and the N37 expiry-rule restatements (`requires:
  lease.expires_at <= at`) to judge against the held time `at`, documented in the
  `Clock` comment.
- **Lapse intent and overdue leases:** No behavioural change; an overdue lease ends at
  the next tick.
- **Order and tick report:** Ruled as `TickAppliesInOrder` and `TickReportsLeasesAndCounts`
  (report of lapsed leases in order plus two decay counts; the Python double's `TickReport`
  narrows its decay fields to counts to match).
  [Decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md) records the
  shed-listing ruling and leaves the listing order (beside capacity tie-breaks) undecided
  for a future ticket, and `T55` made Rust's grant-order tie-break independent of
  `LeaseId` before T43 ([decision 0025](../decisions/0025-caller-contract.md)).
  [Decision 0026](../decisions/0026-clock-model.md)

## Questions for the maintainer

T41 put four ordering questions to T42; all four were ruled on 2026-12-08 in
[Decision 0026](../decisions/0026-clock-model.md) and are stated in `TickAppliesInOrder`:

1. Should one tick order lapses by earliest `expires_at`, by another primary
   key, or leave order among due leases open? Earliest expiry puts B first in
   the distinct-deadline example. Pocket position and grant order both put A
   first there. Leaving the order open permits both sequences at surfaces that
   expose it.
   **Ruled, 2026-12-08 ("Earliest expires_at (Recommended)"):** due lapses run in earliest
   `expires_at` order.
2. If deadlines tie, should grant order, lease id, pocket position, renewal order, or any
   order apply? Grant gives B first in the reclaimed-pocket example, position
   gives A first, and id depends on the source. Most recent renewal order
   would also give A first there. Leaving ties open permits both sequences.
   **Ruled, 2026-12-08 ("Grant order (Recommended)"):** equal `expires_at` ties break in
   grant order.
3. Should the specification order additions across lease ends by lapse order
   or a separate key, or leave the shed collections unordered across ends?
   A sequential listing can reveal either ordered choice. A capacity stamp tie
   still needs a decision if which entry survives matters.
   **Ruled, 2026-12-08 ("By lapse order (Recommended)"):** shed entries across several
   lease ends are added in lapse order (after `HeldRecordsOldestFirst` within each lease
   end); equal `shed_at` capacity eviction ties stay open alongside the listing order in
   [decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md).
4. Should due decays keep the current category sequence, merge by deadline,
   or leave the category sequence open? Within a category, should the order
   follow insertion, expiry then arrival, or be left open? At a first tick of
   50 with the double's rollback deadlines, insertion gives A then B and
   deadline order gives B then A. A merged deadline order puts the letters
   first in the cross-queue example. If the contract calls the order
   unobservable, which reports, listings, callbacks and post-failure states
   must hide it?
   **Ruled, 2026-12-08 ("Category, then expiry"):** due superseded records precede due
   dead letters, and within each category due entries run by `expires_at` then creation
   order (`TickAppliesInOrder`). `TickReportsLeasesAndCounts` specifies that a tick reports
   the lapsed leases in order and the two decay counts.
