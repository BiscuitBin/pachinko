//! A queue over `MemoryRecords`, a `FakeClock` the test keeps a handle on and
//! `CountingLeaseIds`; helpers that publish and pull by literal keys, a consumer
//! named by whatever id the test sends; the state invariants this ticket owns,
//! each checked by name over a `Snapshot`; and the lease read checked against the
//! snapshot's leases, for the consumer index no snapshot shows.

use std::collections::BTreeSet;
use std::time::Duration;

use libpachinko::clock::{Clock, FakeClock};
use libpachinko::lease_ids::{CountingLeaseIds, LeaseIds};
use libpachinko::records::{MemoryRecords, PocketRecords, Position, RecordStatus, RecordView};
use libpachinko::testing::{PocketStatus, PocketView, ShedReason, Snapshot};
use libpachinko::{
    Config, ConsumerId, HeldRecord, Lease, LeaseActionError, LeaseId, LeaseStatus, LeaseView, Mark,
    MarkedRecord, Payload, PocketFate, PocketKey, Publication, PublishError, PublishOutcome,
    PullError, PullOutcome, Queue, Rank, RecordKey, TickReport, Timestamp, TraceContext, Version,
};

/// The instant every fixture starts at.
pub(crate) const T0: Timestamp = Timestamp::from_millis(1_000_000);

/// A short lease, so temporal tests count in milliseconds.
pub(crate) const LEASE_TTL: Duration = Duration::from_millis(1_000);

/// A short superseded TTL.
pub(crate) const SUPERSEDED_TTL: Duration = Duration::from_millis(5_000);

/// A short dead-letter TTL, unlike the other two so a mix-up shows.
pub(crate) const DEAD_LETTER_TTL: Duration = Duration::from_millis(7_000);

pub(crate) type TestQueue = Queue<MemoryRecords, FakeClock, CountingLeaseIds>;

/// A pulled batch, unpacked.
#[derive(Debug)]
pub(crate) struct Batch {
    pub(crate) lease: LeaseId,
    pub(crate) pocket_key: PocketKey,
    pub(crate) expires_at: Timestamp,
    pub(crate) records: Vec<HeldRecord>,
}

pub(crate) struct Fixture {
    pub(crate) queue: TestQueue,
    pub(crate) clock: FakeClock,
    /// Every consumer id a helper here has sent: the ids [`Fixture::check`] reads
    /// the lease of.
    pub(crate) sent: BTreeSet<ConsumerId>,
}

/// The fixture's configuration: short TTLs, the specification's limits.
pub(crate) fn config() -> Config {
    let mut config = Config::default();
    config.lease_ttl = LEASE_TTL;
    config.superseded_ttl = SUPERSEDED_TTL;
    config.dead_letter_ttl = DEAD_LETTER_TTL;
    config
}

/// The fixture's configuration with `lease_ttl` of `millis`, for the lapse tests
/// that count in single milliseconds.
pub(crate) fn short_lease(millis: u64) -> Config {
    let mut config = config();
    config.lease_ttl = Duration::from_millis(millis);
    config
}

pub(crate) fn consumer(id: &str) -> ConsumerId {
    ConsumerId::new(id)
}

pub(crate) fn trace_ctx(tp: &str, ts: Option<&str>) -> TraceContext {
    TraceContext::new(tp, ts.map(str::to_owned)).unwrap()
}

pub(crate) fn version(rank: i64, payload: &str, trace_context: Option<TraceContext>) -> Version {
    Version::new(
        Rank::new(rank),
        Payload::from(payload.as_bytes()),
        trace_context,
    )
}

/// The lease read agrees with the snapshot's leases, for each of `ids` and for
/// every id a lease in the snapshot carries: an id with an active lease reads that
/// lease's pocket and `expires_at`, and any other id reads `None`.
///
/// The snapshot does not show the queue's index from consumer id to active lease;
/// the lease read goes through it. So an active lease whose id the index has lost,
/// or an index entry that leads to another id's lease, fails here. An entry left
/// behind by a lease that ended does not: the read finds no active lease behind it
/// and answers `None` all the same. That one shows at the id's next pull, which
/// finds no pocket where one is queued.
pub(crate) fn lease_reads_agree<R: PocketRecords, C: Clock, L: LeaseIds>(
    queue: &Queue<R, C, L>,
    s: &Snapshot,
    ids: impl IntoIterator<Item = ConsumerId>,
) {
    let holders = s.leases.iter().map(|lease| lease.consumer_id.clone());
    let ids: BTreeSet<ConsumerId> = ids.into_iter().chain(holders).collect();
    for id in ids {
        let active: Vec<(LeaseId, PocketKey, Timestamp)> = (s.leases.iter())
            .filter(|lease| lease.consumer_id == id && lease.status == LeaseStatus::Active)
            .map(|lease| (lease.id, lease.pocket_key.clone(), lease.expires_at))
            .collect();
        let read: Vec<(LeaseId, PocketKey, Timestamp)> = (queue.lease_view(&id).into_iter())
            .map(|view| (view.lease_id, view.pocket_key, view.expires_at))
            .collect();
        assert_eq!(
            read, active,
            "the lease read of {id} and the snapshot's active leases agree"
        );
    }
}

impl Fixture {
    pub(crate) fn new() -> Self {
        Self::with_config(config())
    }

    pub(crate) fn with_config(config: Config) -> Self {
        let clock = FakeClock::new(T0);
        let queue = Queue::new(config, clock.clone(), CountingLeaseIds::default()).unwrap();
        Self {
            queue,
            clock,
            sent: BTreeSet::new(),
        }
    }

    /// The consumer id `id` names, noted as sent.
    fn sends(&mut self, id: &str) -> ConsumerId {
        let id = consumer(id);
        self.sent.insert(id.clone());
        id
    }

    pub(crate) fn advance(&self, millis: u64) {
        self.clock.advance(Duration::from_millis(millis));
    }

    pub(crate) fn publish(
        &mut self,
        pocket_key: &str,
        record_key: &str,
        rank: i64,
        payload: &str,
    ) -> Result<PublishOutcome, PublishError> {
        self.publish_version(pocket_key, record_key, version(rank, payload, None))
    }

    pub(crate) fn publish_version(
        &mut self,
        pocket_key: &str,
        record_key: &str,
        version: Version,
    ) -> Result<PublishOutcome, PublishError> {
        let publication = Publication::new(
            PocketKey::new(pocket_key),
            RecordKey::new(record_key),
            version,
        );
        self.queue.publish(publication)
    }

    pub(crate) fn try_pull(
        &mut self,
        consumer_id: &str,
        limit: i64,
    ) -> Result<PullOutcome, PullError> {
        let consumer = self.sends(consumer_id);
        self.queue.pull(&consumer, limit)
    }

    /// A pull that must return a batch.
    pub(crate) fn pull(&mut self, consumer_id: &str, limit: i64) -> Batch {
        match self.try_pull(consumer_id, limit).unwrap() {
            PullOutcome::Batch {
                lease,
                pocket_key,
                expires_at,
                records,
            } => Batch {
                lease,
                pocket_key,
                expires_at,
                records,
            },
            other => panic!("expected a batch, got {other:?}"),
        }
    }

    pub(crate) fn lease_view(&self, consumer_id: &str) -> Option<LeaseView> {
        self.queue.lease_view(&consumer(consumer_id))
    }

    pub(crate) fn snapshot(&self) -> Snapshot {
        self.queue.snapshot()
    }

    pub(crate) fn pocket(&self, pocket_key: &str) -> PocketView {
        self.snapshot()
            .pockets
            .into_iter()
            .find(|pocket| pocket.key.as_str() == pocket_key)
            .unwrap_or_else(|| panic!("no pocket {pocket_key}"))
    }

    pub(crate) fn record(&self, pocket_key: &str, record_key: &str) -> RecordView {
        self.pocket(pocket_key)
            .records
            .into_iter()
            .find(|record| record.key.as_str() == record_key)
            .unwrap_or_else(|| panic!("no record {record_key} in {pocket_key}"))
    }

    pub(crate) fn ack(
        &mut self,
        consumer_id: &str,
        lease: LeaseId,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<Timestamp, LeaseActionError> {
        let consumer = self.sends(consumer_id);
        self.queue.ack(
            &consumer,
            lease,
            &PocketKey::new(pocket_key),
            &RecordKey::new(record_key),
        )
    }

    pub(crate) fn nack(
        &mut self,
        consumer_id: &str,
        lease: LeaseId,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<Timestamp, LeaseActionError> {
        let consumer = self.sends(consumer_id);
        self.queue.nack(
            &consumer,
            lease,
            &PocketKey::new(pocket_key),
            &RecordKey::new(record_key),
        )
    }

    pub(crate) fn renew(
        &mut self,
        consumer_id: &str,
        lease: LeaseId,
    ) -> Result<Timestamp, LeaseActionError> {
        let consumer = self.sends(consumer_id);
        self.queue.renew(&consumer, lease)
    }

    pub(crate) fn release(
        &mut self,
        consumer_id: &str,
        lease: LeaseId,
    ) -> Result<(PocketFate, LeaseId), LeaseActionError> {
        let consumer = self.sends(consumer_id);
        self.queue.release(&consumer, lease)
    }

    /// Runs `action`, which must be refused with `expected`, and checks that the
    /// queue's snapshot is the same after as before.
    pub(crate) fn refused<T: std::fmt::Debug>(
        &mut self,
        expected: &LeaseActionError,
        action: impl FnOnce(&mut Self) -> Result<T, LeaseActionError>,
    ) {
        let before = self.snapshot();
        let outcome = action(self);
        assert_eq!(outcome.unwrap_err(), *expected);
        assert_eq!(
            self.snapshot(),
            before,
            "a refused action changed the queue"
        );
    }

    /// Sets the clock to `millis` after [`T0`].
    pub(crate) fn at(&self, millis: u64) {
        self.clock.set(T0.saturating_add_millis(millis));
    }

    /// One tick, after which every state invariant, `ExpiriesWithinLimit` and the
    /// lease reads are checked.
    pub(crate) fn tick(&mut self) -> TickReport {
        let report = self.queue.tick();
        self.check();
        report
    }

    /// Every state invariant and `ExpiriesWithinLimit` at the queue's limit, over
    /// a fresh snapshot, and the lease read of every consumer id sent so far
    /// against that snapshot's leases.
    pub(crate) fn check(&self) {
        let snapshot = self.snapshot();
        invariants::all(&snapshot);
        invariants::expiries_within_limit(&snapshot, self.queue.config().max_consecutive_expiries);
        lease_reads_agree(&self.queue, &snapshot, self.sent.iter().cloned());
    }

    /// The pocket keys in the pocket order, front first.
    pub(crate) fn order(&self) -> Vec<String> {
        self.snapshot()
            .pocket_order
            .into_iter()
            .map(|(_, key)| key.as_str().to_owned())
            .collect()
    }
}

impl Fixture {
    /// Marks `(pocket_key, record_key)` under `lease` as `mark` says: an ack, a
    /// nack, or nothing for [`Mark::Unsettled`]. A setup step: the outcome's name
    /// is not checked.
    pub(crate) fn mark_as(
        &mut self,
        consumer_id: &str,
        lease: LeaseId,
        (pocket_key, record_key): (&str, &str),
        mark: Mark,
    ) {
        match mark {
            Mark::Acked => {
                self.ack(consumer_id, lease, pocket_key, record_key)
                    .unwrap();
            }
            Mark::Nacked => {
                self.nack(consumer_id, lease, pocket_key, record_key)
                    .unwrap();
            }
            _ => {}
        }
    }
}

/// The status of a record held at `rank` and `payload` (with no trace context),
/// with its mark, the time of its nack and the arrival position of a version
/// deferred behind it.
pub(crate) fn held_as(
    rank: i64,
    payload: &str,
    mark: Mark,
    nacked_at: Option<Timestamp>,
    arrival: Option<u64>,
) -> RecordStatus {
    RecordStatus::Held {
        version: version(rank, payload, None),
        mark,
        nacked_at,
        deferred_position: arrival.map(Position::new),
    }
}

/// A payload the tests wrote as text, read back as text.
pub(crate) fn text(payload: &Payload) -> &str {
    std::str::from_utf8(payload.as_ref()).unwrap()
}

/// A superseded record as one row: pocket, key, rank, payload, reason, `shed_at`
/// and `expires_at`.
pub(crate) type ShedRow<'s> = (
    &'s str,
    &'s str,
    i64,
    &'s str,
    ShedReason,
    Timestamp,
    Timestamp,
);

/// A dead letter as one row: pocket, key, rank, payload, `nacked_by`, `nacked_at`
/// and `expires_at`.
pub(crate) type LetterRow<'s> = (
    &'s str,
    &'s str,
    i64,
    &'s str,
    &'s str,
    Timestamp,
    Timestamp,
);

/// The superseded queue, entry by entry, in the snapshot's order.
pub(crate) fn shed_rows(s: &Snapshot) -> Vec<ShedRow<'_>> {
    (s.superseded.iter())
        .map(|shed| {
            (
                shed.pocket_key.as_str(),
                shed.key.as_str(),
                shed.version.rank.get(),
                text(&shed.version.payload),
                shed.reason,
                shed.shed_at,
                shed.expires_at,
            )
        })
        .collect()
}

/// The dead letters, entry by entry, in the snapshot's order.
pub(crate) fn letter_rows(s: &Snapshot) -> Vec<LetterRow<'_>> {
    (s.dead_letters.iter())
        .map(|letter| {
            (
                letter.pocket_key.as_str(),
                letter.key.as_str(),
                letter.version.rank.get(),
                text(&letter.version.payload),
                letter.nacked_by.as_str(),
                letter.nacked_at,
                letter.expires_at,
            )
        })
        .collect()
}

/// The records' keys, in order.
pub(crate) fn keys(records: &[HeldRecord]) -> Vec<&str> {
    records.iter().map(|record| record.key.as_str()).collect()
}

/// The lease read's records' keys, in order.
pub(crate) fn marked_keys(records: &[MarkedRecord]) -> Vec<&str> {
    records.iter().map(|record| record.key.as_str()).collect()
}

/// `true` when `items` holds no value twice. A `Vec` is checked, so a duplicate
/// the invariant forbids shows.
fn distinct<T: Ord>(items: impl IntoIterator<Item = T>) -> bool {
    let items: Vec<T> = items.into_iter().collect();
    let count = items.len();
    items.into_iter().collect::<BTreeSet<T>>().len() == count
}

/// Every state invariant this ticket owns, each by its specification name.
pub(crate) mod invariants {
    use super::{
        Lease, LeaseStatus, Mark, PocketStatus, PocketView, Position, Rank, RecordKey,
        RecordStatus, RecordView, Snapshot, Timestamp, Version, distinct,
    };

    /// A held record's held version and what sits beside it.
    struct HeldFields<'s> {
        version: &'s Version,
        mark: Mark,
        nacked_at: Option<Timestamp>,
        deferred_position: Option<Position>,
    }

    pub(crate) fn one_pocket_per_key(s: &Snapshot) {
        assert!(
            distinct(s.pockets.iter().map(|p| &p.key)),
            "OnePocketPerKey"
        );
    }

    pub(crate) fn one_record_per_key_per_pocket(s: &Snapshot) {
        for pocket in &s.pockets {
            assert!(
                distinct(pocket.records.iter().map(|r| &r.key)),
                "OneRecordPerKeyPerPocket in {}",
                pocket.key
            );
        }
    }

    pub(crate) fn unique_pocket_position(s: &Snapshot) {
        let active = s
            .pockets
            .iter()
            .filter(|p| matches!(p.status, PocketStatus::Queued | PocketStatus::Leased));
        assert!(distinct(active.map(|p| p.position)), "UniquePocketPosition");
    }

    pub(crate) fn unique_record_position(s: &Snapshot) {
        let positions = s
            .pockets
            .iter()
            .flat_map(|p| p.records.iter().map(|r| r.position));
        assert!(distinct(positions), "UniqueRecordPosition");
    }

    /// With the invariant, the field's `when status = queued | leased`: a queued or
    /// leased pocket has a position, and an idle or parked one has none.
    pub(crate) fn pocket_positions_below_next(s: &Snapshot) {
        for pocket in &s.pockets {
            match (pocket.status, pocket.position) {
                (PocketStatus::Queued | PocketStatus::Leased, Some(position)) => assert!(
                    position < s.next_position,
                    "PocketPositionsBelowNext: {}",
                    pocket.key
                ),
                (PocketStatus::Idle | PocketStatus::Parked, None) => {}
                (status, position) => panic!(
                    "Pocket.position when queued or leased: {} is {status:?} at {position:?}",
                    pocket.key
                ),
            }
        }
    }

    pub(crate) fn record_positions_below_next(s: &Snapshot) {
        for record in s.pockets.iter().flat_map(|p| &p.records) {
            assert!(
                record.position < s.next_position,
                "RecordPositionsBelowNext: {}",
                record.key
            );
        }
    }

    /// The active leases on the pocket.
    fn active_on(s: &Snapshot, key: &libpachinko::PocketKey) -> usize {
        s.leases
            .iter()
            .filter(|l| &l.pocket_key == key && l.status == LeaseStatus::Active)
            .count()
    }

    pub(crate) fn leased_has_one_active_lease(s: &Snapshot) {
        for pocket in s
            .pockets
            .iter()
            .filter(|p| p.status == PocketStatus::Leased)
        {
            assert_eq!(
                active_on(s, &pocket.key),
                1,
                "LeasedHasOneActiveLease: {}",
                pocket.key
            );
        }
    }

    pub(crate) fn unleased_has_no_active_lease(s: &Snapshot) {
        for pocket in s
            .pockets
            .iter()
            .filter(|p| p.status != PocketStatus::Leased)
        {
            assert_eq!(
                active_on(s, &pocket.key),
                0,
                "UnleasedHasNoActiveLease: {}",
                pocket.key
            );
        }
    }

    pub(crate) fn one_active_lease_per_pocket(s: &Snapshot) {
        let active = s.leases.iter().filter(|l| l.status == LeaseStatus::Active);
        assert!(
            distinct(active.map(|l| &l.pocket_key)),
            "OneActiveLeasePerPocket"
        );
    }

    pub(crate) fn one_active_lease_per_consumer(s: &Snapshot) {
        let active = s.leases.iter().filter(|l| l.status == LeaseStatus::Active);
        assert!(
            distinct(active.map(|l| &l.consumer_id)),
            "OneActiveLeasePerConsumer"
        );
    }

    pub(crate) fn granted_before_expiry(s: &Snapshot) {
        for lease in &s.leases {
            assert!(
                lease.granted_at <= lease.expires_at,
                "GrantedBeforeExpiry: {}",
                lease.id
            );
        }
    }

    /// `valid_rank`: signed 64-bit integer range (`-2^63` to `2^63 - 1`),
    /// enforced by type on `Rank(i64)`.
    fn valid_rank(rank: Rank) -> bool {
        let min = i128::from(i64::MIN);
        let max = i128::from(i64::MAX);
        (min..=max).contains(&i128::from(rank.get()))
    }

    pub(crate) fn record_rank_in_range(s: &Snapshot) {
        for record in s.pockets.iter().flat_map(|p| &p.records) {
            assert!(
                valid_rank(record.version.rank),
                "RecordRankInRange: {}",
                record.key
            );
        }
    }

    pub(crate) fn held_rank_in_range(s: &Snapshot) {
        for record in s.pockets.iter().flat_map(|p| &p.records) {
            if let RecordStatus::Held { version, .. } = &record.status {
                assert!(valid_rank(version.rank), "HeldRankInRange: {}", record.key);
            }
        }
    }

    pub(crate) fn superseded_rank_in_range(s: &Snapshot) {
        for shed in &s.superseded {
            assert!(
                valid_rank(shed.version.rank),
                "SupersededRankInRange: {}",
                shed.key
            );
        }
    }

    pub(crate) fn dead_letter_rank_in_range(s: &Snapshot) {
        for letter in &s.dead_letters {
            assert!(
                valid_rank(letter.version.rank),
                "DeadLetterRankInRange: {}",
                letter.key
            );
        }
    }

    pub(crate) fn held_version_not_newer(s: &Snapshot) {
        for record in s.pockets.iter().flat_map(|p| &p.records) {
            if let RecordStatus::Held { version, .. } = &record.status {
                assert!(
                    version.rank <= record.version.rank,
                    "HeldVersionNotNewer: {}",
                    record.key
                );
            }
        }
    }

    /// Each held record, with its pocket and the fields only a held record has.
    fn held(s: &Snapshot) -> impl Iterator<Item = (&PocketView, &RecordView, HeldFields<'_>)> {
        s.pockets.iter().flat_map(|pocket| {
            (pocket.records.iter())
                .filter_map(move |record| held_fields(record).map(|held| (pocket, record, held)))
        })
    }

    /// The fields only a held record has; `None` for any other.
    fn held_fields(record: &RecordView) -> Option<HeldFields<'_>> {
        let RecordStatus::Held {
            version,
            mark,
            nacked_at,
            deferred_position,
        } = &record.status
        else {
            return None;
        };
        Some(HeldFields {
            version,
            mark: *mark,
            nacked_at: *nacked_at,
            deferred_position: *deferred_position,
        })
    }

    pub(crate) fn nacked_has_its_time(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if held.mark == Mark::Nacked {
                assert!(held.nacked_at.is_some(), "NackedHasItsTime: {}", record.key);
            }
        }
    }

    pub(crate) fn only_nacked_has_nack_time(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if held.mark != Mark::Nacked {
                assert_eq!(
                    held.nacked_at, None,
                    "OnlyNackedHasNackTime: {}",
                    record.key
                );
            }
        }
    }

    pub(crate) fn deferred_has_arrival_position(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if held.version.rank < record.version.rank {
                assert!(
                    held.deferred_position.is_some(),
                    "DeferredHasArrivalPosition: {}",
                    record.key
                );
            }
        }
    }

    pub(crate) fn only_deferred_has_arrival_position(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if held.version.rank == record.version.rank {
                assert_eq!(
                    held.deferred_position, None,
                    "OnlyDeferredHasArrivalPosition: {}",
                    record.key
                );
            }
        }
    }

    pub(crate) fn deferred_arrived_after_held(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if let Some(arrival) = held.deferred_position {
                assert!(
                    arrival > record.position,
                    "DeferredArrivedAfterHeld: {}",
                    record.key
                );
            }
        }
    }

    pub(crate) fn held_copies_agree(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if held.deferred_position.is_none() {
                assert_eq!(
                    (&held.version.payload, &held.version.trace_context),
                    (&record.version.payload, &record.version.trace_context),
                    "HeldCopiesAgree: {}",
                    record.key
                );
            }
        }
    }

    pub(crate) fn marked_pocket_has_no_expiries(s: &Snapshot) {
        for (pocket, record, held) in held(s) {
            if held.mark != Mark::Unsettled {
                assert_eq!(
                    pocket.consecutive_expiries, 0,
                    "MarkedPocketHasNoExpiries: {} in {}",
                    record.key, pocket.key
                );
            }
        }
    }

    /// The arrival positions of the held records with a deferred version.
    fn arrivals(s: &Snapshot) -> Vec<(Position, &RecordKey)> {
        held(s)
            .filter_map(|(_, record, held)| held.deferred_position.map(|p| (p, &record.key)))
            .collect()
    }

    /// No other record stands at a deferred version's arrival position. The
    /// invariant pairs two records (`a != b`): a record's arrival position
    /// against its own position is `DeferredArrivedAfterHeld`'s.
    pub(crate) fn arrival_position_unoccupied(s: &Snapshot) {
        for (_, record, held) in held(s) {
            let Some(arrival) = held.deferred_position else {
                continue;
            };
            let unoccupied = (s.pockets.iter())
                .flat_map(|p| p.records.iter())
                .all(|other| std::ptr::eq(other, record) || other.position != arrival);
            assert!(unoccupied, "ArrivalPositionUnoccupied: {}", record.key);
        }
    }

    pub(crate) fn unique_arrival_position(s: &Snapshot) {
        assert!(
            distinct(arrivals(s).into_iter().map(|(arrival, _)| arrival)),
            "UniqueArrivalPosition"
        );
    }

    pub(crate) fn arrival_positions_below_next(s: &Snapshot) {
        for (arrival, key) in arrivals(s) {
            assert!(
                arrival < s.next_position,
                "ArrivalPositionsBelowNext: {key}"
            );
        }
    }

    pub(crate) fn outstanding_only_while_leased(s: &Snapshot) {
        let outstanding = s.pockets.iter().flat_map(|pocket| {
            pocket
                .records
                .iter()
                .filter(|record| record.status != RecordStatus::Queued)
                .map(move |record| (pocket, record))
        });
        for (pocket, record) in outstanding {
            assert_eq!(
                pocket.status,
                PocketStatus::Leased,
                "OutstandingOnlyWhileLeased: {}",
                record.key
            );
        }
    }

    pub(crate) fn shed_before_expiry(s: &Snapshot) {
        for shed in &s.superseded {
            assert!(
                shed.shed_at <= shed.expires_at,
                "ShedBeforeExpiry: {}",
                shed.key
            );
        }
    }

    /// The pocket order is exactly the queued pockets at their positions.
    pub(crate) fn order_is_the_queued_pockets(s: &Snapshot) {
        let mut queued: Vec<(Position, _)> = s
            .pockets
            .iter()
            .filter(|p| p.status == PocketStatus::Queued)
            .map(|p| {
                let position = p.position.expect("a queued pocket has a position");
                (position, p.key.clone())
            })
            .collect();
        queued.sort();
        assert_eq!(
            s.pocket_order, queued,
            "the pocket order is the queued pockets"
        );
    }

    pub(crate) fn idle_has_no_records(s: &Snapshot) {
        for pocket in s.pockets.iter().filter(|p| p.status == PocketStatus::Idle) {
            assert!(
                pocket.records.is_empty(),
                "IdleHasNoRecords: {}",
                pocket.key
            );
        }
    }

    pub(crate) fn nacked_before_expiry(s: &Snapshot) {
        for letter in &s.dead_letters {
            assert!(
                letter.nacked_at <= letter.expires_at,
                "NackedBeforeExpiry: {}",
                letter.key
            );
        }
    }

    /// `EndedAfterGrant` over a lease as it ended: the registry keeps no ended
    /// lease, so the check reads the one an end returned.
    pub(crate) fn ended_after_grant(lease: &Lease) {
        match lease.status {
            LeaseStatus::Released { ended_at } | LeaseStatus::Expired { ended_at } => {
                assert!(
                    ended_at >= lease.granted_at,
                    "EndedAfterGrant: {}",
                    lease.id
                );
            }
            _ => panic!("EndedAfterGrant: {} has not ended", lease.id),
        }
    }

    /// `GrantedNotAfterLatest` over `s.leases`.
    pub(crate) fn granted_not_after_latest(s: &Snapshot) {
        for lease in &s.leases {
            assert!(
                lease.granted_at <= s.latest,
                "GrantedNotAfterLatest: {}",
                lease.id
            );
        }
    }

    /// `EndedNotAfterLatest` over a lease as it ended against the queue's
    /// latest time.
    pub(crate) fn ended_not_after_latest(lease: &Lease, latest: Timestamp) {
        match lease.status {
            LeaseStatus::Released { ended_at } | LeaseStatus::Expired { ended_at } => {
                assert!(ended_at <= latest, "EndedNotAfterLatest: {}", lease.id);
            }
            _ => panic!("EndedNotAfterLatest: {} has not ended", lease.id),
        }
    }

    /// `ShedNotAfterLatest` over `s.superseded`.
    pub(crate) fn shed_not_after_latest(s: &Snapshot) {
        for shed in &s.superseded {
            assert!(shed.shed_at <= s.latest, "ShedNotAfterLatest: {}", shed.key);
        }
    }

    /// `HeldNackNotAfterLatest` over held records.
    pub(crate) fn held_nack_not_after_latest(s: &Snapshot) {
        for (_, record, held) in held(s) {
            if let Some(nacked_at) = held.nacked_at {
                assert!(
                    nacked_at <= s.latest,
                    "HeldNackNotAfterLatest: {}",
                    record.key
                );
            }
        }
    }

    /// `DeadLetterNackNotAfterLatest` over `s.dead_letters`.
    pub(crate) fn dead_letter_nack_not_after_latest(s: &Snapshot) {
        for letter in &s.dead_letters {
            assert!(
                letter.nacked_at <= s.latest,
                "DeadLetterNackNotAfterLatest: {}",
                letter.key
            );
        }
    }

    /// `ExpiriesWithinLimit`, at the queue's `max_consecutive_expiries`, which the
    /// snapshot does not carry.
    pub(crate) fn expiries_within_limit(s: &Snapshot, limit: u32) {
        for pocket in &s.pockets {
            assert!(
                pocket.consecutive_expiries <= limit,
                "ExpiriesWithinLimit: {}",
                pocket.key
            );
        }
    }

    /// One strict, deterministic order: the active pockets' positions and the record
    /// positions are each distinct and below `next_position`, and the pocket order
    /// is the queued pockets sorted by position.
    pub(crate) fn one_strict_order(s: &Snapshot) {
        unique_pocket_position(s);
        pocket_positions_below_next(s);
        for pocket in &s.pockets {
            assert!(
                distinct(pocket.records.iter().map(|r| r.position)),
                "record positions in {}",
                pocket.key
            );
        }
        unique_record_position(s);
        record_positions_below_next(s);
        order_is_the_queued_pockets(s);
    }

    pub(crate) fn unique_lease_id(s: &Snapshot) {
        assert!(
            distinct(s.leases.iter().map(|lease| lease.id)),
            "UniqueLeaseId"
        );
    }

    pub(crate) fn lease_ids_below_last(s: &Snapshot) {
        for lease in &s.leases {
            assert!(
                lease.id <= s.last_lease_id,
                "LeaseIdsBelowLast: {} exceeds last_lease_id {}",
                lease.id,
                s.last_lease_id
            );
        }
    }

    /// Independent specification oracle for `valid_record_name(pocket_key, record_key)`
    /// (`docs/specs/pachinko.allium`, decision 0030; `docs/reference/testing.md` requires
    /// test oracles to derive from the specification rather than the implementation).
    pub(crate) fn spec_valid_record_name(pocket_key: &str, record_key: &str) -> bool {
        let valid_segment = |segment: &str| {
            !segment.is_empty()
                && segment != "."
                && segment != ".."
                && !segment.bytes().any(|b| matches!(b, b'\0' | b'\r' | b'\n'))
        };
        !pocket_key.is_empty()
            && pocket_key.split('/').all(valid_segment)
            && !record_key.contains('/')
            && valid_segment(record_key)
            && pocket_key
                .len()
                .saturating_add(1)
                .saturating_add(record_key.len())
                <= 1_024
    }

    pub(crate) fn pocket_key_valid(s: &Snapshot) {
        for pocket in &s.pockets {
            assert!(
                spec_valid_record_name(pocket.key.as_str(), "x"),
                "PocketKeyValid: {:?}",
                pocket.key.as_str()
            );
        }
    }

    pub(crate) fn record_name_valid(s: &Snapshot) {
        for pocket in &s.pockets {
            for record in &pocket.records {
                assert!(
                    spec_valid_record_name(pocket.key.as_str(), record.key.as_str()),
                    "RecordNameValid: pocket {:?}, record {:?}",
                    pocket.key.as_str(),
                    record.key.as_str()
                );
            }
        }
    }

    pub(crate) fn superseded_record_name_valid(s: &Snapshot) {
        for shed in &s.superseded {
            assert!(
                spec_valid_record_name(shed.pocket_key.as_str(), shed.key.as_str()),
                "SupersededRecordNameValid: pocket {:?}, record {:?}",
                shed.pocket_key.as_str(),
                shed.key.as_str()
            );
        }
    }

    pub(crate) fn dead_letter_record_name_valid(s: &Snapshot) {
        for letter in &s.dead_letters {
            assert!(
                spec_valid_record_name(letter.pocket_key.as_str(), letter.key.as_str()),
                "DeadLetterRecordNameValid: pocket {:?}, record {:?}",
                letter.pocket_key.as_str(),
                letter.key.as_str()
            );
        }
    }

    /// Every state invariant, for a test that wants them all after its steps.
    pub(crate) fn all(s: &Snapshot) {
        pocket_key_valid(s);
        one_pocket_per_key(s);
        one_record_per_key_per_pocket(s);
        unique_pocket_position(s);
        unique_record_position(s);
        pocket_positions_below_next(s);
        record_positions_below_next(s);
        unique_lease_id(s);
        lease_ids_below_last(s);
        leased_has_one_active_lease(s);
        unleased_has_no_active_lease(s);
        one_active_lease_per_pocket(s);
        one_active_lease_per_consumer(s);
        granted_before_expiry(s);
        granted_not_after_latest(s);
        record_name_valid(s);
        record_rank_in_range(s);
        held_rank_in_range(s);
        held_version_not_newer(s);
        outstanding_only_while_leased(s);
        superseded_record_name_valid(s);
        superseded_rank_in_range(s);
        shed_before_expiry(s);
        shed_not_after_latest(s);
        order_is_the_queued_pockets(s);
        idle_has_no_records(s);
        dead_letter_record_name_valid(s);
        dead_letter_rank_in_range(s);
        nacked_before_expiry(s);
        dead_letter_nack_not_after_latest(s);
        held_records(s);
        held_nack_not_after_latest(s);
    }

    /// The eight invariants over a held record's mark, nack time and arrival
    /// position, and `MarkedPocketHasNoExpiries` and `HeldCopiesAgree` beside them.
    pub(crate) fn held_records(s: &Snapshot) {
        nacked_has_its_time(s);
        only_nacked_has_nack_time(s);
        deferred_has_arrival_position(s);
        only_deferred_has_arrival_position(s);
        deferred_arrived_after_held(s);
        held_copies_agree(s);
        marked_pocket_has_no_expiries(s);
        arrival_position_unoccupied(s);
        unique_arrival_position(s);
        arrival_positions_below_next(s);
    }
}
