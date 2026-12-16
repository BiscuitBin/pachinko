//! Ack and nack: `AckMarksRecord`, `AckRepeats`, `NackMarksRecord` and
//! `NackRepeats`. An ack or a nack marks the held record and removes nothing: the
//! record stays held until its lease ends, and the lease's end acts on the mark.
//! The first mark also resets its pocket's consecutive-expiry count; a repeat
//! only extends the lease.

use super::Queue;
use crate::clock::Clock;
use crate::error::LeaseActionError;
use crate::ids::{ConsumerId, LeaseId, Mark, RecordKey};
use crate::lease_ids::LeaseIds;
use crate::records::PocketRecords;
use crate::timestamp::Timestamp;

impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
    /// `Ack` of `record_key` under `lease`: the held record is marked acked and
    /// stays held, at the version it was handed out with, until the lease ends,
    /// which consumes it (`AckMarksRecord`). A repeat ack succeeds and changes
    /// nothing but the lease's expiry (`AckRepeats`). Either way the lease's
    /// `expires_at` is set to `at + lease_ttl` (`at` the later of the clock and
    /// the queue's latest time) and that `expires_at` is the answer, so a repeat
    /// may answer the same `expires_at` in the same millisecond or with the clock
    /// behind `latest`; the first ack also resets the pocket's consecutive-expiry
    /// count to 0.
    ///
    /// # Errors
    ///
    /// In this order: [`LeaseActionError::LeaseNotActive`],
    /// [`LeaseActionError::LeaseNotYours`], [`LeaseActionError::RecordNotHeld`]
    /// when the lease's pocket does not hold the key, and
    /// [`LeaseActionError::MarkConflict`] when the record is already nacked. A
    /// refused ack changes nothing, `expires_at` included, and reads no clock.
    ///
    /// ```
    /// use std::time::Duration;
    /// use libpachinko::{LeaseActionError, PullOutcome, Timestamp};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{
    /// #     Config, ConsumerId, Payload, PocketKey, Publication, Queue, Rank, RecordKey,
    /// # };
    /// let clock = FakeClock::new(Timestamp::from_millis(0));
    /// let mut config = Config::default();
    /// config.lease_ttl = Duration::from_millis(10);
    /// # let ids = CountingLeaseIds::default();
    /// let mut queue: Queue<MemoryRecords, _, _> = Queue::new(config, clock.clone(), ids).unwrap();
    /// # let c = ConsumerId::new("c");
    /// let publish = |key| Publication::new(PocketKey::new("pk"), RecordKey::new(key), Rank::new(1), Payload::default());
    /// queue.publish(publish("a")).unwrap();
    /// queue.publish(publish("b")).unwrap();
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&c, 2) else { panic!() };
    /// let (a, b) = (RecordKey::new("a"), RecordKey::new("b"));
    /// clock.advance(Duration::from_millis(5));
    /// assert_eq!(queue.ack(&c, lease, &a), Ok(Timestamp::from_millis(15)));
    /// clock.advance(Duration::from_millis(2));
    /// assert_eq!(queue.ack(&c, lease, &a), Ok(Timestamp::from_millis(17)));
    /// assert_eq!(queue.nack(&c, lease, &b), Ok(Timestamp::from_millis(17)));
    /// assert_eq!(queue.ack(&c, lease, &b), Err(LeaseActionError::MarkConflict(b)));
    /// let other = RecordKey::new("other");
    /// assert_eq!(queue.ack(&c, lease, &other), Err(LeaseActionError::RecordNotHeld(other)));
    /// ```
    pub fn ack(
        &mut self,
        consumer_id: &ConsumerId,
        lease: LeaseId,
        record_key: &RecordKey,
    ) -> Result<Timestamp, LeaseActionError> {
        self.mark_held(consumer_id, lease, record_key, Mark::Acked)
    }

    /// `Nack` of `record_key` under `lease`: as [`Queue::ack`], but the held record
    /// is marked nacked with `nacked_at = at` (`NackMarksRecord`), and a repeat
    /// nack keeps the first nack's time (`NackRepeats`). Either way the lease's
    /// `expires_at` is set to `at + lease_ttl` (`at` the later of the clock and
    /// the queue's latest time) and returned, so a repeat may answer the same
    /// `expires_at` in the same millisecond or with the clock behind `latest`.
    /// The record is never handed out again under this lease, and no dead
    /// letter exists yet: the lease's end makes one, keeping this `nacked_at`.
    ///
    /// # Errors
    ///
    /// As [`Queue::ack`], with [`LeaseActionError::MarkConflict`] when the record
    /// is already acked. A refused nack changes nothing.
    ///
    /// ```
    /// use std::time::Duration;
    /// use libpachinko::{PullOutcome, Timestamp};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{
    /// #     Config, ConsumerId, Payload, PocketKey, Publication, Queue, Rank, RecordKey,
    /// # };
    /// let clock = FakeClock::new(Timestamp::from_millis(0));
    /// let mut config = Config::default();
    /// config.lease_ttl = Duration::from_millis(10);
    /// # let ids = CountingLeaseIds::default();
    /// let mut queue: Queue<MemoryRecords, _, _> = Queue::new(config, clock, ids).unwrap();
    /// # let c = ConsumerId::new("c");
    /// # queue.publish(Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Rank::new(1), Payload::default())).unwrap();
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&c, 1) else { panic!() };
    /// assert_eq!(queue.nack(&c, lease, &RecordKey::new("rk")), Ok(Timestamp::from_millis(10)));
    /// let Ok(PullOutcome::Batch { records, .. }) = queue.pull(&c, 1) else { panic!() };
    /// assert!(records.is_empty());
    /// assert_eq!(queue.lease_view(&c).unwrap().records.len(), 1);
    /// ```
    pub fn nack(
        &mut self,
        consumer_id: &ConsumerId,
        lease: LeaseId,
        record_key: &RecordKey,
    ) -> Result<Timestamp, LeaseActionError> {
        self.mark_held(consumer_id, lease, record_key, Mark::Nacked)
    }

    /// What ack and nack share: the guards in `LeaseActionRefusals` order
    /// (decision 0025), all read before the clock, so a refusal reads none; then
    /// the lease's extension; then, on the first mark only, the mark and the
    /// pocket's count reset. Returns the lease's resulting `expires_at`
    /// (`at + lease_ttl`).
    fn mark_held(
        &mut self,
        consumer_id: &ConsumerId,
        lease: LeaseId,
        record_key: &RecordKey,
        mark: Mark,
    ) -> Result<Timestamp, LeaseActionError> {
        let pocket_key = self.authorise(consumer_id, lease)?;
        let stored = self
            .pockets
            .mark_of(&pocket_key, record_key)
            .ok_or_else(|| LeaseActionError::RecordNotHeld(record_key.clone()))?;
        let first = stored == Mark::Unsettled;
        if !first && stored != mark {
            return Err(LeaseActionError::MarkConflict(record_key.clone()));
        }
        let at = self.now();
        let expires_at = at + self.config.lease_ttl;
        self.leases.extend(lease, expires_at);
        if first {
            self.pockets.mark(&pocket_key, record_key, mark, at);
        }
        Ok(expires_at)
    }
}
