//! Pull: `PullWithinLease`, `PullClaimsFrontPocket`, `PullFindsNoPocket` and
//! `PullClaimsNothing`, with `HoldRecord` for each record handed out.

use super::Queue;
use super::leases::Grant;
use super::types::PullOutcome;
use crate::clock::Clock;
use crate::error::{LeaseIdError, PullError};
use crate::ids::{ConsumerId, LeaseId};
use crate::lease_ids::LeaseIds;
use crate::records::PocketRecords;

/// `min(limit, max_pull_batch)`, and 0 for a limit that is not positive.
fn batch_size(limit: i64, max_pull_batch: u32) -> usize {
    let capped = limit.clamp(0, i64::from(max_pull_batch));
    usize::try_from(capped).unwrap_or(0)
}

impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
    /// `Pull`. With an active lease, the lease is extended to `now + lease_ttl` and
    /// its pocket's oldest queued records are held (`PullWithinLease`), an empty
    /// batch included when `limit` is below 1. Without an active lease: when
    /// `limit < 1`, [`PullOutcome::NothingClaimed`] (`PullClaimsNothing`), claiming
    /// no pocket, reading no clock and drawing no lease id whether or not a pocket
    /// is queued; when `limit >= 1` and a pocket is queued, the queued pocket with
    /// the smallest position is leased under a new lease granted now and expiring
    /// at `now + lease_ttl`, and its oldest queued records held
    /// (`PullClaimsFrontPocket`); when `limit >= 1` and no pocket is queued,
    /// [`PullOutcome::NoPocketAvailable`] (`PullFindsNoPocket`). A batch holds
    /// `min(limit, max_pull_batch)` records (none when `limit < 1` inside a held
    /// lease) and carries the lease's `expires_at` as this pull left it.
    ///
    /// Only a claim draws a lease id, once, and only after checking `limit >= 1`
    /// and finding a queued pocket: a pull within a lease, a pull with `limit < 1`
    /// and no lease, and a pull that finds no pocket never draw.
    ///
    /// # Errors
    ///
    /// [`PullError::LeaseId`] when a claim needs a lease id and the source cannot
    /// supply a valid rising version 7 UUID ([`LeaseIdError::Exhausted`],
    /// [`LeaseIdError::TimestampOutOfRange`], [`LeaseIdError::NotAboveLast`], or
    /// [`LeaseIdError::NotUuidV7`]); the source is not asked again, and the failed
    /// claim changes nothing, `Queue.latest` included. This reports a deployment or
    /// source defect, never a contract refusal. Finding no pocket or claiming
    /// nothing is an outcome, never an error.
    ///
    /// ```
    /// use libpachinko::PullOutcome;
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{
    /// #     Config, ConsumerId, Payload, PocketKey, Publication, Queue, Rank, RecordKey, Version,
    /// # };
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// let c = ConsumerId::new("c");
    /// assert_eq!(queue.pull(&c, 10), Ok(PullOutcome::NoPocketAvailable));
    /// let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), None));
    /// queue.publish(publication).unwrap();
    /// assert_eq!(queue.pull(&c, 0), Ok(PullOutcome::NothingClaimed));
    /// let Ok(PullOutcome::Batch { records, .. }) = queue.pull(&c, 10) else { panic!() };
    /// assert_eq!(records[0].key.as_str(), "rk");
    /// let Ok(PullOutcome::Batch { records, .. }) = queue.pull(&c, 0) else { panic!() };
    /// assert!(records.is_empty());
    /// ```
    pub fn pull(&mut self, consumer_id: &ConsumerId, limit: i64) -> Result<PullOutcome, PullError> {
        let active = self.active_lease(consumer_id);
        match active {
            Some(lease) => {
                let size = batch_size(limit, self.config.max_pull_batch);
                Ok(self.pull_within_lease(lease, size))
            }
            None if limit < 1 => Ok(PullOutcome::NothingClaimed),
            None => {
                let size = batch_size(limit, self.config.max_pull_batch);
                self.claim_front_pocket(consumer_id, size)
            }
        }
    }

    /// `PullWithinLease`.
    fn pull_within_lease(&mut self, lease: LeaseId, size: usize) -> PullOutcome {
        let expires_at = self.now() + self.config.lease_ttl;
        let Some(pocket_key) = self.leases.extend(lease, expires_at) else {
            return PullOutcome::NoPocketAvailable;
        };
        let records = self.pockets.hold(&pocket_key, size);
        PullOutcome::Batch {
            lease,
            pocket_key,
            expires_at,
            records,
        }
    }

    /// `PullClaimsFrontPocket`, or `PullFindsNoPocket` when nothing is queued.
    ///
    /// Peeks at the front pocket, reads the clock once without advancing
    /// `self.latest`, takes `granted_at = max(reading, latest)`, asks the lease-id
    /// source with `(granted_at, last_lease_id)`, checks
    /// `lease > self.last_lease_id` and `lease.is_uuid_v7()`, reserves the grant
    /// sequence, and only then claims the pocket and commits `self.latest`,
    /// `self.last_lease_id` and the lease. A failed claim leaves pockets,
    /// `self.latest` and `self.last_lease_id` untouched.
    fn claim_front_pocket(
        &mut self,
        consumer_id: &ConsumerId,
        size: usize,
    ) -> Result<PullOutcome, PullError> {
        if self.pockets.front().is_none() {
            return Ok(PullOutcome::NoPocketAvailable);
        }
        let granted_at = self.peek_now();
        let lease = self.lease_ids.next(granted_at, self.last_lease_id)?;
        if lease <= self.last_lease_id {
            return Err(LeaseIdError::NotAboveLast {
                given: lease,
                last: self.last_lease_id,
            }
            .into());
        }
        if !lease.is_uuid_v7() {
            return Err(LeaseIdError::NotUuidV7(lease).into());
        }
        let grant_seq = self.leases.reserve_grant_seq();
        // The front pocket was just seen, so the claim takes it; the `else` mirrors
        // `pull_within_lease` rather than panic on a state that cannot occur.
        let Some(pocket_key) = self.pockets.claim_front() else {
            return Ok(PullOutcome::NoPocketAvailable);
        };
        self.latest = granted_at;
        self.last_lease_id = lease;
        let expires_at = granted_at + self.config.lease_ttl;
        self.leases.insert_granted(
            lease,
            grant_seq,
            Grant {
                pocket_key: pocket_key.clone(),
                consumer_id: consumer_id.clone(),
                granted_at,
                expires_at,
            },
        );
        self.active_by_consumer.insert(consumer_id.clone(), lease);
        let records = self.pockets.hold(&pocket_key, size);
        Ok(PullOutcome::Batch {
            lease,
            pocket_key,
            expires_at,
            records,
        })
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::sync::atomic::{AtomicUsize, Ordering};

    use super::batch_size;
    use crate::clock::FakeClock;
    use crate::config::Config;
    use crate::error::{LeaseIdError, PullError};
    use crate::ids::{ConsumerId, LeaseId, Payload, PocketKey, Rank, RecordKey, Version};
    use crate::lease_ids::{LeaseIds, next_uuid_v7};
    use crate::queue::{Publication, PullOutcome, Queue};
    use crate::records::MemoryRecords;
    use crate::timestamp::Timestamp;

    #[test]
    fn the_batch_size_is_the_limit_capped_and_floored_at_zero() {
        assert_eq!(batch_size(5, 100), 5);
        assert_eq!(batch_size(500, 100), 100);
        assert_eq!(batch_size(0, 100), 0);
        assert_eq!(batch_size(-3, 100), 0);
        assert_eq!(batch_size(i64::MIN, 1), 0);
        assert_eq!(batch_size(i64::MAX, u32::MAX), u32::MAX as usize);
    }

    fn v7_at(ms: u64, counter: u128) -> LeaseId {
        let mut id = next_uuid_v7(Timestamp::from_millis(ms), LeaseId::from_u128(0), 0).unwrap();
        for _ in 0..counter {
            id = next_uuid_v7(Timestamp::from_millis(ms), id, 0).unwrap();
        }
        id
    }

    /// A faulty source that hands out the same valid `UUIDv7` twice, then a higher one.
    #[derive(Clone, Debug, Default)]
    struct Repeating(Arc<AtomicUsize>);

    impl LeaseIds for Repeating {
        fn next(&self, _now: Timestamp, _last: LeaseId) -> Result<LeaseId, LeaseIdError> {
            let first = v7_at(0, 0);
            let second = v7_at(0, 1);
            let ids = [first, first, second];
            Ok(ids[self.0.fetch_add(1, Ordering::SeqCst).min(2)])
        }
    }

    #[test]
    fn a_repeated_lease_id_refuses_the_claim_and_changes_nothing() {
        let mut queue: Queue<MemoryRecords, _, _> = Queue::new(
            Config::default(),
            FakeClock::default(),
            Repeating::default(),
        )
        .unwrap();
        for pocket in ["a", "b"] {
            let publication = Publication::new(
                PocketKey::new(pocket),
                RecordKey::new("k"),
                Version::new(Rank::new(1), Payload::default(), None),
            );
            queue.publish(publication).unwrap();
        }
        let (c1, c2) = (ConsumerId::new("c1"), ConsumerId::new("c2"));
        let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&c1, 1) else {
            panic!("expected a batch");
        };
        let first = v7_at(0, 0);
        assert_eq!(lease, first);
        assert_eq!(
            queue.pull(&c2, 1),
            Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
                given: first,
                last: first,
            }))
        );
        let leased: Vec<LeaseId> = queue
            .leases
            .by_expiry()
            .into_iter()
            .map(|(_, id)| id)
            .collect();
        assert_eq!(leased, [first], "one lease is active");
        let only = queue.leases.get(first).unwrap();
        assert_eq!(only.pocket_key.as_str(), "a", "a is the only pocket leased");
        assert_eq!(queue.pockets.front().map(PocketKey::as_str), Some("b"));
        assert_eq!(queue.active_by_consumer.get(&c2), None);
        assert_eq!(queue.last_lease_id, first);
    }

    /// A faulty source that returns the same valid `UUIDv7` on every draw and counts
    /// its draws. It panics past the second, so a queue that draws again fails here
    /// rather than spin.
    #[derive(Clone, Debug, Default)]
    struct AlwaysSame(Arc<AtomicUsize>);

    impl LeaseIds for AlwaysSame {
        fn next(&self, _now: Timestamp, _last: LeaseId) -> Result<LeaseId, LeaseIdError> {
            let drawn = self.0.fetch_add(1, Ordering::SeqCst) + 1;
            assert!(drawn <= 2, "the source was drawn {drawn} times");
            Ok(v7_at(0, 0))
        }
    }

    #[test]
    fn a_source_that_repeats_the_last_id_is_drawn_twice_and_refused() {
        let source = AlwaysSame::default();
        let mut queue: Queue<MemoryRecords, _, _> =
            Queue::new(Config::default(), FakeClock::default(), source.clone()).unwrap();
        for pocket in ["a", "b"] {
            let publication = Publication::new(
                PocketKey::new(pocket),
                RecordKey::new("k"),
                Version::new(Rank::new(1), Payload::default(), None),
            );
            queue.publish(publication).unwrap();
        }
        let (c1, c2) = (ConsumerId::new("c1"), ConsumerId::new("c2"));
        let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&c1, 1) else {
            panic!("expected a batch");
        };
        let first = v7_at(0, 0);
        assert_eq!(lease, first);
        let refused = queue.pull(&c2, 1);
        assert_eq!(
            refused,
            Err(PullError::LeaseId(LeaseIdError::NotAboveLast {
                given: first,
                last: first,
            }))
        );
        assert_eq!(source.0.load(Ordering::SeqCst), 2);
    }
}
