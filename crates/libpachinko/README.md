# libpachinko

Today `libpachinko` is a stub crate exporting only `version()`, while the MVP is rebuilt
from the specification.

> **Status: not implemented.** The code this page describes was removed on 2026-12-29
> ([decision 0037](../../docs/decisions/0037-clean-slate.md)). It is kept as design input
> for the MVP. Where it and
> [`docs/specs/pachinko.allium`](../../docs/specs/pachinko.allium) disagree, the
> specification wins.

One queue of pockets: publishers publish keyed records with a rank into pockets, and
a consumer leases one pocket at a time and pulls its oldest records. The library
performs no effect; `docs/specs/pachinko.allium` defines the behaviour.

## Shape

```mermaid
flowchart LR
    subgraph Q [Queue]
        O["Pocket order, front first"] --> K["Pockets of records, one per record key"]
        S["Shed store: superseded records and dead letters"]
    end
    P[Publishers] -- publish --> Q
    Q -- "pull: a batch under a lease" --> C[Consumer]
    C -- "ack, nack, renew, release" --> Q
    T[tick] -. "lapses leases, decays the shed store" .-> Q
```

## API

```rust
impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
    fn new(config: Config, clock: C, lease_ids: L) -> Result<Self, ConfigError>;
    fn publish(&mut self, publication: Publication) -> Result<PublishOutcome, PublishError>;
    fn pull(&mut self, consumer_id: &ConsumerId, limit: i64) -> Result<PullOutcome, PullError>;
    fn lease_view(&self, consumer_id: &ConsumerId) -> Option<LeaseView>;
    fn ack(&mut self, consumer_id: &ConsumerId, lease: LeaseId, pocket_key: &PocketKey, record_key: &RecordKey) -> Result<Timestamp, LeaseActionError>;
    fn nack(&mut self, consumer_id: &ConsumerId, lease: LeaseId, pocket_key: &PocketKey, record_key: &RecordKey) -> Result<Timestamp, LeaseActionError>;
    fn renew(&mut self, consumer_id: &ConsumerId, lease: LeaseId) -> Result<Timestamp, LeaseActionError>;
    fn release(&mut self, consumer_id: &ConsumerId, lease: LeaseId) -> Result<(PocketFate, LeaseId), LeaseActionError>;
    fn tick(&mut self) -> TickReport;
}
```

## Outcomes

| Call | `Ok` | Refusals, in guard order |
| --- | --- | --- |
| `new` | the queue | `ConfigRefused(ConfigViolations)` naming every broken `ConfigBound` in declared order |
| `publish` | `Created`, `NewKey`, `Superseded`, `Stale` | `InvalidRecordName`, `EqualRank` |
| `pull` | `Batch { lease, pocket_key, expires_at, records }`, `NoPocketAvailable`, `NothingClaimed` | `LeaseId` (`Exhausted`, `TimestampOutOfRange`, `NotAboveLast`, `NotUuidV7`) |
| `lease_view` | `Some(view)`, its `lease_id` and held records each with its `Mark`, or `None` | none |
| `ack`, `nack` | the new `expires_at` (`Timestamp`) | `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict` |
| `renew` | the new `expires_at` (`Timestamp`) | `LeaseNotActive`, `LeaseNotYours` |
| `release` | `(Queued or Idle, lease_id)` | `LeaseNotActive`, `LeaseNotYours` |
| `tick` | `TickReport { lapsed, decayed_superseded, decayed_dead_letters }` | none |

A refusal changes nothing. `NoPocketAvailable` and `NothingClaimed` are outcomes, not
errors.
`InvalidRecordName` answers a publish whose `(pocket_key, record_key)` breaks the
record-name rules (non-empty `/` segments, single-segment `record_key`, combined
`pocket_key + "/" + record_key` at most `MAX_RECORD_NAME_BYTES` (1,024) UTF-8 bytes, no
NUL/CR/LF and no `.` or `..` segment; `validate_record_name` and `validate_pocket_key`
return the first broken `RecordNameError` without allocating), and `EqualRank` answers a publish at the stored
rank, which the specification rejects. An
ack or a nack names the lease's `pocket_key` beside `record_key` (another pocket or
malformed keys answer `RecordNotHeld` after `LeaseNotActive` and `LeaseNotYours`), marks
a held record and removes nothing; ack and nack return the lease's
new `expires_at` for a first mark and a repeat alike, and the other mark is
`MarkConflict`. The lease's end, by release or lapse, acts on every mark.

A publish names no publisher. A consumer id is whatever the caller sends: nothing
registers it, a pull is accepted from an id the first time it is sent, and an id with
no active lease reads `None`. One id holds at most one active lease, so two callers
that send the same id share that lease and nothing detects it.

## Lifecycles

```mermaid
stateDiagram-v2
    [*] --> Queued: first publish
    Queued --> Leased: pull claims the front pocket
    Leased --> Queued: release with records, to the back
    Leased --> Queued: lapse with records, keeps its front place
    Leased --> Idle: release, or a lapse below the limit, with no records
    Leased --> Parked: lapse that reaches max_consecutive_expiries
    Idle --> Queued: publish, to the back
    Parked --> Queued: publish, to the back
```

```mermaid
stateDiagram-v2
    [*] --> Queued: publish
    Queued --> Held: pull
    Held --> Held: ack or nack marks it, or a newer version is deferred behind it
    Held --> Queued: lease ends, unsettled or with a newer version deferred
    Held --> [*]: lease ends, acked or nacked with nothing deferred
```

A held record leaves the held set only when its lease ends. Then an unsettled held
version is queued again, or superseded by the version deferred behind it, which takes
its position; an acked version is consumed and a nacked one becomes a dead letter, and
a version deferred behind either is queued at its arrival position.

A lease is `Active`, then `Released` or `Expired`. Only `tick` expires a lease, so an
action the queue processes before that tick still succeeds, even past `expires_at`. The
queue keeps its `latest` time, holds each clock reading behind it (`max(now, latest)`),
moves `latest` on every `tick` and clock-reading transition (refusals leave `latest`
unchanged), and on `tick` runs due lapses by earliest `expires_at` then grant order
before due superseded records and then dead letters.

## Example

```mermaid
sequenceDiagram
    Publisher->>Queue: publish orders/o-1 rank 1
    Queue-->>Publisher: Created
    Publisher->>Queue: publish orders/o-1 rank 2
    Queue-->>Publisher: Superseded, rank 1 is shed
    Consumer->>Queue: pull 10
    Queue-->>Consumer: Batch under lease L, o-1 at rank 2
    Publisher->>Queue: publish orders/o-1 rank 3
    Queue-->>Publisher: Superseded, rank 3 is deferred behind the held rank 2
    Consumer->>Queue: ack orders/o-1 under L
    Queue-->>Consumer: new expires_at, o-1 stays held at rank 2
    Consumer->>Queue: release L
    Queue-->>Consumer: (Queued, L), rank 2 is consumed and o-1 is pullable at rank 3
```

## Usage

The same scenario in code. It is illustrative; the tested examples live in rustdoc.

```rust
use libpachinko::clock::FakeClock;
use libpachinko::lease_ids::CountingLeaseIds;
use libpachinko::records::MemoryRecords;
use libpachinko::{
    Config, ConsumerId, Mark, Payload, PocketFate, PocketKey, Publication, PublishOutcome,
    PullOutcome, Queue, Rank, RecordKey, Timestamp,
};

let config = Config::default();
let expected = Timestamp::from_millis(0) + config.lease_ttl;
let clock = FakeClock::new(Timestamp::from_millis(0));
let mut queue: Queue<MemoryRecords, _, _> =
    Queue::new(config, clock, CountingLeaseIds::default()).unwrap();
let c = ConsumerId::new("c");
let o1 = |rank| Publication::new(PocketKey::new("orders"), RecordKey::new("o-1"), Rank::new(rank), Payload::default());
assert_eq!(queue.publish(o1(1)), Ok(PublishOutcome::Created));
assert_eq!(queue.publish(o1(2)), Ok(PublishOutcome::Superseded));
let Ok(PullOutcome::Batch { lease, records, .. }) = queue.pull(&c, 10) else { panic!() };
assert_eq!(records[0].rank, Rank::new(2));
assert_eq!(queue.publish(o1(3)), Ok(PublishOutcome::Superseded));
assert_eq!(queue.ack(&c, lease, &PocketKey::new("orders"), &RecordKey::new("o-1")), Ok(expected));
let view = queue.lease_view(&c).unwrap();
assert_eq!(view.lease_id, lease);
assert_eq!((view.records[0].rank, view.records[0].mark), (Rank::new(2), Mark::Acked));
assert_eq!(queue.release(&c, lease), Ok((PocketFate::Queued, lease)));
```

## Effects boundary

```text
trait (libpachinko)       fake (libpachinko)    real (pachinko)
clock::Clock              FakeClock             SystemClock
lease_ids::LeaseIds       CountingLeaseIds      UuidV7LeaseIds

store seam (libpachinko)  implementation
records::PocketRecords    MemoryRecords, the only one

feature `testing`, which no normal build turns on: the one module `testing`
├── testing::check_contract             every PocketRecords passes it
├── testing::InspectRecords             the read of every record, which a store adds for tests
├── Queue::snapshot -> Snapshot         the inspection seam the invariant tests read
└── Queue::tick_with_cost -> TickCost   what a tick read, beside its TickReport
```

The crate root holds `Queue`, `Config` and every value an operation takes, returns or
refuses with; `clock`, `lease_ids` and `records` hold the seams a queue is built over.

## Config defaults

| `lease_ttl` | `max_consecutive_expiries` | `max_pull_batch` | `superseded_ttl` | `dead_letter_ttl` |
| --- | --- | --- | --- | --- |
| 5 min | 3 | 100 | 12 h | 12 h |

`version()` returns the version in the crate's manifest:

```rust
assert_eq!(libpachinko::version(), env!("CARGO_PKG_VERSION"));
```

Read the [API reference for main](https://biscuitbin.github.io/pachinko/libpachinko/),
or run `just doc` from the repository root and open `target/doc/libpachinko/index.html`.

Requires Rust 1.99 or newer. Licensed under Apache-2.0; not published to crates.io.
