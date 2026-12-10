---
title: "Tick order"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [tick_order]
requires: []
---

# Tick order

A tick samples time once and processes the active leases and shed entries due at
that instant, including items whose `expires_at` equals `now`. A lapse ends the
lease and frees its held records. The pocket parks at the expiry threshold, keeps
its position if it still has records below that threshold, or goes idle. Decay
removes a superseded record or dead letter. `HeldRecordsOldestFirst` already orders
the records freed within one lease end by held position. The maintainer's drain
ruling says that all due lapses precede all due decays at one `now`, including
decays of entries made with zero TTL. The specification leaves ordering within
those phases open. See [the specification](../specs/pachinko.allium),
[architecture](architecture.md) for the cost of a tick, and
[T41's runs and source notes](../../tickets/T41-tick-order-investigation.md).

## The implementations today

| Work | Python double | Rust library and service |
| --- | --- | --- |
| Read time and select lapses | `Queue.tick` reads the clock once. `expiry.due_lapses` sorts the due active leases by smallest `expires_at`. | `Queue::tick_counting` takes one effective `now`, clamped by `Queue::now`. `Leases::due` reads the due prefix of its `(Timestamp, LeaseId)` index. |
| Break equal-expiry ties | `due_lapses` uses a stable sort of the snapshot's leases, which `_State.snapshot` reads in grant order. | `Leases::due` uses the numeric `u128` order of `LeaseId`. `Queue` enforces strictly rising `LeaseId` across claims (`CountingLeaseIds` and `UuidV7LeaseIds` alike), so every accepted source gives grant order there. |
| Add shed entries | `lease_end.end_lease` frees held records by position. `Outcome.create` appends entries to each queue in insertion order across lease ends. | `MemoryRecords::end_lease` visits held keys by position. `Shed::keep` and `keep_dead_letter` key each queue by `(expires_at, arrival)`, sharing one arrival counter. The testing `Snapshot` reads the queues by those keys. |
| Remove due shed entries | After the lapses, `Queue.tick` takes a fresh snapshot. `decay.due_superseded` and `due_dead_letters` filter in queue (insertion) order. Each outcome is checked and committed separately, superseded records first. | `Shed::decay` takes the due prefix of the superseded queue, then the due prefix of the dead-letter queue. Within a queue, `take_due` walks by expiry then arrival. |
| Report and exposure | `TickReport` has three tuples of entities, ordered within each category. The double supplies no HTTP service. | `TickReport` has an ordered `Vec<Lease>` and two decay counts. `actor::sweep` acknowledges with unit and emits one info event with three counts when work was done. The HTTP router has lease reads and consuming actions. Its route set has no tick report or shed listing. |

![The Python tick reads the clock once, checks and commits each due lapse by expiry and grant, then each due superseded record in insertion order, then each due dead letter in insertion order.](tick-order/python-tick.svg)

![The Rust tick reads one effective time, lapses the due lease prefix by expiry and numeric id, then removes the due superseded prefix and due dead-letter prefix, each by expiry and arrival.](tick-order/rust-tick.svg)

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

The double reports B then A. A separate double probe with descending lexical
ids also followed grant order. Rust reports B then A with ascending ids and A
then B with scripted ids 20 for B and 10 for the new A. The library report
exposes that choice. HTTP sees the completed lapses and the available pockets,
while the operator sees two lapses and zero decays for tick 20 in either order.

The Python companion probe grants `a` before `b` with descending lexical ids.
It printed this at `df33604` with a temporary probe, from `just python-double`
(exit 0).

```text
T41 Python equal expiry 10, descending ids in grant order: (('a', 'lease-z'), ('b', 'lease-a'))
```

The temporary Rust probe for the reclaimed A and B printed this at `df33604` from
`NEXTEST_SUCCESS_OUTPUT=immediate just test` (exit 0).

```text
T41 Rust same grant B,A and renew A,B; B id 20, A id 10, observes ["a", "b"]
```

![A is pulled at 0 and B at 1. At 10 the original A lapses and is pulled again, then A and B renew in that order. At 20 the double and ascending Rust ids give B then A. Scripted Rust ids 20 for B and 10 for A give A then B.](tick-order/tied-expiries.svg)

If the Rust tie-break is kept when T43 introduces UUIDv7, the order will follow
the UUID values. UUIDv7 puts Unix milliseconds first and permits a randomly
generated remainder. Two ids from one millisecond can then sort in either grant
order. RFC 9562 §5.7 also allows optional monotonicity mechanisms. The scripted
id run demonstrates the consequence of reversed numeric ids. The UUIDv7 result
is conditional on the generator. [T43](../../tickets/T43-caller-contract.md),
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

At tick 30 the double returns the decay identities in each list's order. Rust
returns two counts of two. Its ordinary run removed superseded arrivals 1 and
3 and then letter arrivals 2 and 4. The effect on Rust's removal order under
reversal is inferred from the reversed snapshot and the expiry-and-arrival
index. The HTTP caller can retrieve the requeued versions, and the operator sees
two lapses at 10 and four decays in the two category counts at 30. Neither
surface gives the entry sequence today.

![At 0 prepare two held records per pocket, defer a new s and nack d. At 10 A then B gives both shed lists A then B, and a reversed control gives B then A. All entries are due at 30. Python reports identities and Rust counts two entries per queue.](tick-order/paired-shed.svg)

A T39 listing could expose the list order if it reads out the storage order.
`NeverRefusedForCapacity` separately specifies reclaiming superseded records by
minimum `shed_at` before any dead letter, then dead letters by minimum `nacked_at`.
It leaves stamp ties open. If a reclaim implementation uses arrival for ties,
evicting one of two tied entries can expose a different survivor even through
an unordered listing. The current route and queue source show no such listing
or capacity reclaim. These are consequences of prospective interfaces.
[T39](../../tickets/T39-decide-q2-q6.md)

### Zero TTLs drain in the lapse's tick

Pull a pocket holding `s` and `d`, defer a newer `s`, then nack `d`. Before its
deadline both shed queues are empty. With both shed TTLs zero, tick at the
deadline. The lapse and both decays occur at the same instant. The newer `s`
stays queued. The double reports the two identities, and Rust reports one
decay in each category. HTTP can see the lease gone and pull the newer
record. The operator's three counts are all one.

A lapse can make shed work newly due by assigning `expires_at = now`. A decay
only removes an entry. Selecting decays after all lapses is therefore enough
to drain the work at the sampled time on a successful tick.

![Before the deadline the newer s is deferred, d is nacked, and both shed queues are empty. The lapse adds one entry to each shed queue with zero TTL. The same tick decays both and leaves the newer s queued.](tick-order/zero-ttl.svg)

### A clock that goes backward

Use the paired setup with lease TTL 100 and both shed TTLs 20. Release A at 30,
then set the clock back to 20 and release B. The double appends A then B in each
queue with expiries 50 and 40. Tick at 40 and only B decays, even behind A.
The probe ran twice from a fresh setup. At 50 the double decays only A if it
already ticked at 40, and it decays A then B within each queue when the first
tick is at 50. This distinguishes insertion order from expiry order.

Rust takes the second release at effective time 30. Each list has A then B,
both due at 50. Tick 40 is empty and tick 50 removes two per category. A
library caller sees the report differences and can use snapshots to see the
stamps. Over HTTP both releases already ended their leases. The service
operator gets no tick event at 40 and two decays per category at 50. With a
fixed TTL in each category and ordinary nondecreasing effective time, the
insertion and expiry-then-arrival orders agree within each queue.

![Release A at 30, then release B with the clock set to 20. In one Python run, B decays at 40 and A at 50. In a fresh Python run first ticked at 50, A decays before B. In the Rust run both releases are effective at 30 and all entries decay at 50.](tick-order/backward-clock.svg)

### Category order can run against deadline order

Set superseded TTL to 50 and dead-letter TTL to 10. In the double, pull held
records in position order `s`, `y`, `a`, defer a newer `s`, nack `a` at 1 and
`y` at 2, and release at 3. At tick 53, the actual checker snapshots show the
superseded `s` due at 53 removed first, then `y` and `a` due at 13. The letters
were inserted by held position and decay in that order despite the reverse
order of their nack stamps.

In the Rust run with those TTLs, release the paired A and B pockets at 1 and
2. At tick 52 the trace removes superseded entries due at 51 and 52, then
letters due at 11 and 12. The Python caller sees identities in the per-category
tuples. Rust reports two counts of two, so the operator sees only those counts
and zero lapses. The HTTP routes expose no individual decay.

![Python tick 53 removes superseded s due at 53, then letters y and a due at 13. Rust tick 52 removes superseded entries due at 51 and 52, then letters due at 11 and 12.](tick-order/cross-queue.svg)

### A tick that stops partway

Pull A and B at 0 with lease TTL 10 and create an unrelated stale superseded
entry due at 10. Use dead-letter TTL zero. Set time to 20 and nack B, then
set time back to 5 and renew B before a tick processes its lease. The double
makes B due at 15. At tick 15, A lapses successfully. B's proposed letter would
have `nacked_at = 20` and `expires_at = 15`, so the real invariant checker
rejects B's outcome. A is queued and B stays leased. The stale entry remains
due because the tick stopped before decay. A second run reversed just the
due enumeration. B failed first and A stayed leased too. The Python caller gets
an exception and can inspect which state was committed.

The same calls in Rust clamp the renewal and raw tick 15 to effective time 20.
The probe asserts that only A lapses, with `ended_at = 20`, and that the report
counts one superseded decay and zero dead-letter decays. B remains leased with
an expiry at 30. At 30 the report shows B's lapse and one dead-letter decay.
Rust library callers see the two reports. The service's HTTP reads reflect the
state after each completed sweep, and the operator sees separate count events.
The example uses a backward fake clock and compares the outcome of the same calls.

![At raw tick 15 Python lapses A and then rejects B, keeping A queued and retaining the due stale entry. A second run tries B first and both stay leased. Rust reports A lapsed at 20 and one superseded decay, then B lapsed at 30 and one dead-letter decay.](tick-order/partial-tick.svg)

## Candidate orders and implementation costs

Existing reports, callbacks and failure states help show where order can be
visible. T42 owns the report contract and the failure boundary.

| Choice | Observation and cost |
| --- | --- |
| Earliest expiry, grant order for ties | The report and any lapse callbacks follow B then A in the tied example. Python already retains grant order. An id-independent Rust index needs a grant sequence or enough metadata to recover it among equal expiries. |
| Earliest expiry, lease id for ties | Reports and callbacks follow the id values. Rust already indexes by this key. Python would have to compare ids as part of selection and define their ordering representation. UUIDv7 generator choices could affect ties. |
| Earliest expiry, pocket position for ties | The reclaimed A could go before B. Both implementations would need to read positions for equal deadlines or maintain them in the index with the lease. |
| Earliest expiry, renewal order for ties | The reclaimed A would go before B. Both implementations would need to retain a renewal sequence for equal deadlines and define how a lease that was never renewed participates. |
| Another primary order among due lapses | Pocket position or grant order can put A first in the distinct-deadline example. Both implementations still need to find the due set. Applying a second key after selection adds an ordering step unless an index supports both. |
| Leave lapse order to the implementation | Both current choices fit. Callers can receive either sequence in reports, callbacks and shed listings that expose it. If a tick can stop partway, callers can also observe the resulting prefix. |
| Order shed entries across lease ends | Appending in lapse order extends the per-end ordering into a stream of ends. A key such as expiry and arrival supports indexed expiry removal, as in Rust. A different listing key could use a separate sort or index. An arrival rule makes the lapse tie-break visible in the paired example. |
| Leave shed queues unordered | Membership and eligibility still need to be tracked, including multiple equal entries. An implementation can retain an expiry index, with listing and capacity selection deciding what order or survivors the caller sees. |
| Decay in insertion order within a category | The double filters each queue in insertion order. With both entries due in the rollback example, its report lists A before B. Filtering an insertion-ordered queue must look beyond an ineligible head or use another index to locate eligible entries. |
| Decay by expiry then arrival within a category | Rust removes the due prefix of each indexed queue. With the double's rollback deadlines, this key would remove B before A at a first tick of 50. In Rust's run both deadlines are 50 and arrival puts A first. A Python caller can see the identities in its report, while Rust's counts hide the intra-category sequence. |
| Leave order within a decay category unspecified | Both current implementations fit. A caller that receives decay identities cannot rely on a particular sequence, and an implementation can use whichever structure supports finding the due entries. |
| Decay by category or merge due queues | Keeping categories separate permits two walks in their respective order, as now. An expiry merge needs to compare across categories and settle equal expiries. It would process letters first in the cross-queue example. |
| State no order and make it unobservable | Within the stated surfaces, reports and listings would need order-independent representations or a canonical order independent of execution. Visible membership must be invariant under the execution order, including survivors after tied reclaim or the key collision demonstrated by the seeded arrival-counter probe. Failures must expose equivalent state. A contract that covers caller-supplied stores must account for callbacks. These conditions affect API shape, storage keys or the transaction boundary. |

## Evidence for T42

The drain examples show why lapse precedes decay. The partial tick separates
the order of an applied prefix from the question of whole-tick atomicity.
Rollback distinguishes each implementation's effective time, and the reports
show which ordering details already cross a library boundary. T42 owns the
clock source and nondecreasing time model, atomicity, latest time on idle ticks,
the report contract (N33), the expiry guards (N37) and the Lease expiry comment.
T39 owns the listing order and T43 owns UUIDv7. [T42](../../tickets/T42-clock-model.md)

## Questions for the maintainer

1. Should one tick order lapses by earliest `expires_at`, by another primary
   key, or leave order among due leases open? Earliest expiry puts B first in
   the distinct-deadline example. Pocket position and grant order both put A
   first there. Leaving the order open permits both sequences at surfaces that
   expose it.
2. If deadlines tie, should grant order, lease id, pocket position, renewal order, or any
   order apply? Grant gives B first in the reclaimed-pocket example, position
   gives A first, and id depends on the source. Most recent renewal order
   would also give A first there. Leaving ties open permits both sequences.
3. Should the specification order additions across lease ends by lapse order
   or a separate key, or leave the shed collections unordered across ends?
   A sequential listing can reveal either ordered choice. A capacity stamp tie
   still needs a decision if which entry survives matters.
4. Should due decays keep the current category sequence, merge by deadline,
   or leave the category sequence open? Within a category, should the order
   follow insertion, expiry then arrival, or be left open? At a first tick of
   50 with the double's rollback deadlines, insertion gives A then B and
   deadline order gives B then A. A merged deadline order puts the letters
   first in the cross-queue example. If the contract calls the order
   unobservable, which reports, listings, callbacks and post-failure states
   must hide it?
