//! The queue: the specification's `Queue` entity with its pockets, records, leases
//! and shed queue, and one method per trigger.
//!
//! The module is private: the crate root exports `Queue` and the values its
//! operations take and return, and the crate's front page carries the one-owner
//! rule. The `testing` module exports the inspection seam and the four values no
//! surface exposes.

mod expiry;
#[cfg(feature = "testing")]
mod inspect;
mod leases;
mod pockets;
mod publish;
mod pull;
mod renew;
mod settle;
mod shed;
mod types;

use std::collections::BTreeMap;

use crate::clock::Clock;
use crate::config::Config;
use crate::error::ConfigError;
use crate::ids::{ConsumerId, LeaseId};
use crate::lease_ids::LeaseIds;
use crate::records::PocketRecords;
use crate::timestamp::Timestamp;

use leases::Leases;
use pockets::Pockets;
use shed::Shed;

pub use expiry::TickReport;
#[cfg(feature = "testing")]
pub use inspect::{PocketView, Snapshot, TickCost};
#[cfg(feature = "testing")]
pub use types::{DeadLetter, PocketStatus, ShedReason, SupersededRecord};
pub use types::{
    Lease, LeaseStatus, LeaseView, PocketFate, Publication, PublishOutcome, PullOutcome,
};

/// The deployment's one queue, over a record store `R`, a clock `C` and a lease-id
/// source `L`.
///
/// `Queue` is `Clone`, as invariant 3 asks of every public type, and a clone forks
/// the state: the two never share a pocket, record, lease or shed entry afterwards,
/// because [`PocketRecords`] requires its `Clone` to be a deep, independent copy,
/// which `testing::check_contract` proves, and the queue's other stores are plain values.
/// What they do share is whatever the clock
/// and the lease-id source share between clones: a shared [`FakeClock`] keeps
/// ticking for both, while `last_lease_id` belongs to each queue independently.
///
/// [`FakeClock`]: crate::clock::FakeClock
///
/// ```
/// use libpachinko::clock::FakeClock;
/// use libpachinko::lease_ids::CountingLeaseIds;
/// use libpachinko::records::MemoryRecords;
/// use libpachinko::{
///     Config, ConsumerId, Payload, PocketKey, Publication, PublishOutcome, PullOutcome, Queue,
///     Rank, RecordKey, Timestamp, Version,
/// };
///
/// let clock = FakeClock::new(Timestamp::from_millis(0));
/// let mut queue: Queue<MemoryRecords, _, _> =
///     Queue::new(Config::default(), clock, CountingLeaseIds::default()).unwrap();
/// let consumer = ConsumerId::new("c");
/// let version = Version::new(Rank::new(1), Payload::default(), None);
/// let publication = Publication::new(PocketKey::new("orders"), RecordKey::new("o-1"), version);
/// assert_eq!(queue.publish(publication), Ok(PublishOutcome::Created));
/// let forked = queue.clone();
/// let Ok(PullOutcome::Batch { records, .. }) = queue.pull(&consumer, 10) else { panic!() };
/// assert_eq!(records.len(), 1);
/// assert_eq!(forked.lease_view(&consumer), None);
/// ```
///
/// A store that is not `Send + Sync` cannot be a [`PocketRecords`], so no queue can
/// be built over one (invariant 3):
///
/// ```compile_fail,E0277
/// use std::rc::Rc;
/// use libpachinko::records::{EndedVersion, PocketRecords, Position, RecordView};
/// use libpachinko::{HeldRecord, Mark, MarkedRecord, RecordKey, Timestamp, Version};
///
/// #[derive(Clone, Debug, Default)]
/// struct RcRecords(Rc<Vec<RecordView>>);
///
/// impl PocketRecords for RcRecords {
///     type Batch = Vec<HeldRecord>;
///     fn lookup(&self, _: &RecordKey) -> Option<RecordView> { None }
///     fn insert_queued(&mut self, _: RecordKey, _: Version, _: Position) {}
///     fn supersede(&mut self, _: &RecordKey, _: Version) -> Option<Version> { None }
///     fn defer_behind_held(&mut self, _: &RecordKey, _: Version, _: Position) {}
///     fn hold_oldest(&mut self, _: usize) -> Vec<HeldRecord> { Vec::new() }
///     fn mark(&mut self, _: &RecordKey, _: Mark, _: Timestamp) {}
///     fn end_lease(&mut self) -> Vec<EndedVersion> { Vec::new() }
///     fn record_count(&self) -> usize { 0 }
///     fn held(&self) -> Vec<MarkedRecord> { Vec::new() }
/// }
/// ```
#[derive(Clone, Debug)]
#[non_exhaustive]
pub struct Queue<R: PocketRecords, C: Clock, L: LeaseIds> {
    config: Config,
    clock: C,
    lease_ids: L,
    /// The active lease of each consumer id that holds one
    /// (`OneActiveLeasePerConsumer`). An entry exists exactly while its lease is
    /// active: a claim inserts it, and a release or a lapse removes it. Nothing
    /// registers a consumer id, so this index keeps nothing for an id that holds
    /// no lease. A dead letter keeps the id that nacked it, until it decays.
    active_by_consumer: BTreeMap<ConsumerId, LeaseId>,
    pockets: Pockets<R>,
    leases: Leases,
    shed: Shed,
    /// The latest instant any clock-reading rule has kept (`Queue.latest`), or
    /// `0` (`earliest_timestamp()`) after a fresh start before any clock read:
    /// moved only where a rule reads `now`, held against backward clock steps.
    latest: Timestamp,
    /// The specification's `Queue.last_lease_id`: `0` before the first grant, and
    /// moved forward strictly with each claim.
    last_lease_id: LeaseId,
}

impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
    /// An empty queue with `config`, reading the time from `clock` and lease ids
    /// from `lease_ids` (`StartDeployment`). Reads no clock and starts with
    /// `next_position = 0`, `latest = 0` (`earliest_timestamp()`) and
    /// `last_lease_id = 0`.
    ///
    /// # Errors
    ///
    /// The [`ConfigError`] [`Config::check`] returns.
    ///
    /// ```
    /// use libpachinko::clock::FakeClock;
    /// use libpachinko::lease_ids::CountingLeaseIds;
    /// use libpachinko::records::MemoryRecords;
    /// use libpachinko::{Config, ConfigBound, ConfigError, Queue};
    ///
    /// let mut config = Config::default();
    /// config.max_consecutive_expiries = 0;
    /// let error = Queue::<MemoryRecords, _, _>::new(
    ///     config,
    ///     FakeClock::default(),
    ///     CountingLeaseIds::default(),
    /// )
    /// .unwrap_err();
    /// let ConfigError::ConfigRefused(violations) = error else { panic!() };
    /// assert_eq!(violations.bounds(), &[ConfigBound::ExpiryLimitPositive]);
    /// ```
    pub fn new(config: Config, clock: C, lease_ids: L) -> Result<Self, ConfigError> {
        config.check()?;
        Ok(Self {
            config,
            clock,
            lease_ids,
            active_by_consumer: BTreeMap::new(),
            pockets: Pockets::default(),
            leases: Leases::default(),
            shed: Shed::default(),
            latest: Timestamp::default(),
            last_lease_id: LeaseId::from_u128(0),
        })
    }

    /// The configuration the queue was built with.
    ///
    /// ```
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{Config, Queue};
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// let queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// assert_eq!(queue.config(), &Config::default());
    /// ```
    #[must_use]
    pub const fn config(&self) -> &Config {
        &self.config
    }

    /// The `Consuming` surface's `exposes` for `consumer_id`: its active lease's
    /// id, pocket key, `expires_at` and held records, each with its mark, smallest
    /// position first, or `None` for an id with no active lease. Nothing registers
    /// a consumer id, so the read cannot be refused: an id never sent before reads
    /// `None`, as one whose lease has ended does
    /// (`ConsumerIdAcceptedOnFirstUse`).
    ///
    /// ```
    /// use libpachinko::{ConsumerId, Mark, PocketKey, PullOutcome};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{Config, Payload, Publication, Queue, Rank, RecordKey, Version};
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// # let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), None));
    /// # queue.publish(publication).unwrap();
    /// let consumer = ConsumerId::new("c");
    /// assert_eq!(queue.lease_view(&consumer), None);
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&consumer, 10) else { panic!() };
    /// let view = queue.lease_view(&consumer).unwrap();
    /// assert_eq!(view.lease_id, lease);
    /// assert_eq!(view.pocket_key, PocketKey::new("pk"));
    /// assert_eq!(view.records[0].key.as_str(), "rk");
    /// assert_eq!(view.records[0].mark, Mark::Unsettled);
    /// assert_eq!(queue.lease_view(&ConsumerId::new("another")), None);
    /// ```
    #[must_use]
    pub fn lease_view(&self, consumer_id: &ConsumerId) -> Option<LeaseView> {
        let lease_id = self.active_lease(consumer_id)?;
        let lease = self.leases.get(lease_id)?;
        Some(LeaseView::new(
            lease_id,
            lease.pocket_key.clone(),
            lease.expires_at,
            self.pockets.held(&lease.pocket_key),
        ))
    }

    /// The consumer id's active lease, if it holds one.
    fn active_lease(&self, consumer_id: &ConsumerId) -> Option<LeaseId> {
        self.active_by_consumer.get(consumer_id).copied()
    }

    /// Reads the clock once and clamps it against the held time without advancing
    /// `self.latest`, so a claim that fails after reading the clock leaves the
    /// held time unchanged.
    fn peek_now(&self) -> Timestamp {
        self.latest.max(self.clock.now())
    }

    /// The specification's `now`: the clock's reading held at the latest instant
    /// any clock-reading rule has kept, so a clock that steps back cannot stamp
    /// anything before an earlier kept reading (`TimeNeverDecreases`).
    fn now(&mut self) -> Timestamp {
        advance_latest(&self.clock, &mut self.latest)
    }
}

/// Reads `clock` and moves `latest` forward to `max(clock.now(), *latest)`.
pub(super) fn advance_latest(clock: &impl Clock, latest: &mut Timestamp) -> Timestamp {
    *latest = (*latest).max(clock.now());
    *latest
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;
    use std::fmt::Debug;
    use std::time::Duration;

    use super::{Publication, PullOutcome, Queue};
    use crate::clock::{Clock, FakeClock};
    use crate::config::Config;
    use crate::ids::{ConsumerId, LeaseId, Payload, PocketKey, Rank, RecordKey, Version};
    use crate::lease_ids::{CountingLeaseIds, LeaseIds};
    use crate::records::{MemoryRecords, PocketRecords};
    use crate::timestamp::Timestamp;

    fn assert_invariant_3<T: Clone + Debug + Send + Sync + 'static>() {}

    /// Compiles only when the trait bounds alone carry invariant 3 to the queue.
    fn queue_meets_invariant_3<R: PocketRecords, C: Clock, L: LeaseIds>() {
        assert_invariant_3::<Queue<R, C, L>>();
    }

    #[test]
    fn every_queue_is_clone_debug_send_sync_and_static() {
        queue_meets_invariant_3::<MemoryRecords, FakeClock, CountingLeaseIds>();
    }

    #[test]
    fn nothing_is_kept_for_a_consumer_id_that_holds_no_lease() {
        let mut queue: Queue<MemoryRecords, _, _> = Queue::new(
            Config::default(),
            FakeClock::default(),
            CountingLeaseIds::default(),
        )
        .unwrap();
        let (holder, stranger) = (ConsumerId::new("holder"), ConsumerId::new("stranger"));
        let key = RecordKey::new("k");
        assert_eq!(
            queue.pull(&stranger, 10),
            Ok(PullOutcome::NoPocketAvailable)
        );
        assert!(queue.active_by_consumer.is_empty());
        let pocket = PocketKey::new("pk");
        let publication = Publication::new(
            pocket.clone(),
            key.clone(),
            Version::new(Rank::new(1), Payload::default(), None),
        );
        queue.publish(publication).unwrap();
        let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&holder, 10) else {
            panic!("expected a batch")
        };
        assert_eq!(
            queue.pull(&stranger, 10),
            Ok(PullOutcome::NoPocketAvailable)
        );
        assert_eq!(queue.lease_view(&stranger), None);
        for named in [lease, LeaseId::from_u128(99)] {
            assert!(queue.ack(&stranger, named, &pocket, &key).is_err());
            assert!(queue.nack(&stranger, named, &pocket, &key).is_err());
            assert!(queue.renew(&stranger, named).is_err());
            assert!(queue.release(&stranger, named).is_err());
        }
        assert_eq!(queue.active_by_consumer, BTreeMap::from([(holder, lease)]));
    }

    #[test]
    fn now_never_goes_back_when_the_clock_does() {
        let clock = FakeClock::new(Timestamp::from_millis(100));
        let mut queue: Queue<MemoryRecords, _, _> = Queue::new(
            Config::default(),
            clock.clone(),
            CountingLeaseIds::default(),
        )
        .unwrap();
        assert_eq!(queue.now(), Timestamp::from_millis(100));
        clock.set(Timestamp::from_millis(50));
        assert_eq!(queue.now(), Timestamp::from_millis(100));
        clock.advance(Duration::from_millis(60));
        assert_eq!(queue.now(), Timestamp::from_millis(110));
    }
}
