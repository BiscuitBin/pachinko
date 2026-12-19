//! Publish: `PublishIntoNewPocket`, `PublishNewKey`, `Supersede`,
//! `DeferBehindHeldVersion` and `DropStalePublish`. The three that add or raise a
//! record in an existing pocket end in the `PocketTouched` dispatch; a stale
//! publish does not touch its pocket.

use super::pockets::Stamp;
use super::types::{Publication, PublishOutcome};
use super::{Queue, advance_latest};
use crate::clock::Clock;
use crate::error::PublishError;
use crate::ids::validate_record_name;
use crate::lease_ids::LeaseIds;
use crate::records::PocketRecords;

impl<R: PocketRecords, C: Clock, L: LeaseIds> Queue<R, C, L> {
    /// `Publish`: the five publish rules, by their disjoint guards on the pocket,
    /// the stored rank of the record key and the record's state. A new pocket takes
    /// `next_position` and its record the next; a new key takes `next_position`. A
    /// higher rank supersedes a version nobody holds in place and sheds the loser
    /// (`Supersede`); over a held record with nothing deferred it is deferred behind
    /// the held version at `next_position`, its arrival position, and nothing is
    /// shed (`DeferBehindHeldVersion`); both answer [`PublishOutcome::Superseded`].
    /// The stored rank is the latest version's whatever the record's state, so a
    /// lower rank is shed as stale (`DropStalePublish`). A publish that adds or
    /// raises a record leaves a queued or leased pocket where it is and revives an
    /// idle or parked one at the back (`PocketTouched`); a stale publish leaves
    /// its pocket alone, so a parked pocket stays parked with its count. Only
    /// `Supersede` and `DropStalePublish` read the clock and move `latest`; the
    /// other three publish rules and refused publishes leave `latest` alone without
    /// reading the clock.
    ///
    /// # Errors
    ///
    /// In this order (`PublishRefusals` on `Publishing`, decision 0030):
    /// [`PublishError::InvalidRecordName`] when `(pocket_key, record_key)` fails
    /// [`validate_record_name`], and [`PublishError::EqualRank`] when the rank
    /// equals the stored one. Either refusal changes nothing and reads no clock.
    ///
    /// ```
    /// use libpachinko::{PublishError, PublishOutcome, PullOutcome};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{
    /// #     Config, ConsumerId, Payload, PocketKey, Publication, Queue, Rank, RecordKey, Version,
    /// # };
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// let publish = |key: &str, rank| Publication::new(PocketKey::new("pk"), RecordKey::new(key), Version::new(Rank::new(rank), Payload::default(), None));
    /// assert!(matches!(queue.publish(publish("a/b", 1)), Err(PublishError::InvalidRecordName { .. })));
    /// assert_eq!(queue.publish(publish("a", 2)), Ok(PublishOutcome::Created));
    /// assert_eq!(queue.publish(publish("b", 1)), Ok(PublishOutcome::NewKey));
    /// assert_eq!(queue.publish(publish("a", 3)), Ok(PublishOutcome::Superseded));
    /// assert_eq!(queue.publish(publish("a", 1)), Ok(PublishOutcome::Stale));
    /// assert!(matches!(queue.publish(publish("a", 3)), Err(PublishError::EqualRank { .. })));
    /// # let c = ConsumerId::new("c");
    /// let Ok(PullOutcome::Batch { records, .. }) = queue.pull(&c, 1) else { panic!() };
    /// assert_eq!((records[0].key.as_str(), records[0].version.rank), ("a", Rank::new(3)));
    /// assert_eq!(queue.publish(publish("a", 4)), Ok(PublishOutcome::Superseded));
    /// let held = &queue.lease_view(&c).unwrap().records[0];
    /// assert_eq!(held.version.rank, Rank::new(3), "the held version stays until the lease ends");
    /// ```
    pub fn publish(&mut self, publication: Publication) -> Result<PublishOutcome, PublishError> {
        if validate_record_name(
            publication.pocket_key.as_str(),
            publication.record_key.as_str(),
        )
        .is_err()
        {
            return Err(PublishError::InvalidRecordName {
                pocket_key: publication.pocket_key,
                record_key: publication.record_key,
            });
        }
        let ttl = self.config.superseded_ttl;
        let (clock, latest) = (&self.clock, &mut self.latest);
        let (outcome, shed) = self.pockets.publish(publication, || {
            let now = advance_latest(clock, latest);
            Stamp {
                shed_at: now,
                expires_at: now + ttl,
            }
        })?;
        if let Some(record) = shed {
            self.shed.keep(record);
        }
        Ok(outcome)
    }
}
