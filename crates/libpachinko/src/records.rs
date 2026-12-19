//! The store seam: one pocket's records, behind the trait the queue drives.
//!
//! [`PocketRecords`] is the record-level steps the specification's rules take and
//! nothing more. The [`Queue`](crate::Queue) decides every rule that reads the
//! parties, the leases, the pocket or the counter, and then asks the store to carry
//! out one step. The one choice the store makes is which of the six lease-end
//! rules answers each held record, in [`end_lease`](PocketRecords::end_lease):
//! those rules guard only on the record's own state.
//! [`MemoryRecords`] is the one implementation (decision 0019), and
//! `testing::check_contract`, behind the `testing` feature, is the one contract
//! every implementation passes. [`Position`] is where the queue tells the store a
//! record stands.

#[cfg(feature = "testing")]
pub(crate) mod contract;
mod memory;

use std::fmt::Debug;

use crate::ids::{HeldRecord, Mark, MarkedRecord, RecordKey, Version};
use crate::timestamp::Timestamp;

pub use memory::MemoryRecords;

/// Where a pocket stands in the pocket order and a record in its pocket: the
/// queue's counter when it entered or re-entered, smallest first.
///
/// ```
/// use libpachinko::records::Position;
/// assert!(Position::new(0) < Position::new(1));
/// assert_eq!(Position::new(4).get(), 4);
/// ```
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[non_exhaustive]
pub struct Position(u64);

impl Position {
    /// The position with the given value.
    ///
    /// ```
    /// use libpachinko::records::Position;
    /// assert_eq!(Position::new(3), Position::new(3));
    /// ```
    #[must_use]
    pub const fn new(position: u64) -> Self {
        Self(position)
    }

    /// The position's value.
    ///
    /// ```
    /// use libpachinko::records::Position;
    /// assert_eq!(Position::new(8).get(), 8);
    /// ```
    #[must_use]
    pub const fn get(self) -> u64 {
        self.0
    }

    /// The position after this one. The queue hands out one position per pocket or
    /// record that enters an order, so `u64` positions do not run out in practice;
    /// the step saturates rather than wrapping.
    ///
    /// ```
    /// use libpachinko::records::Position;
    /// assert_eq!(Position::new(8).next(), Position::new(9));
    /// ```
    #[must_use]
    pub const fn next(self) -> Self {
        Self(self.0.saturating_add(1))
    }
}

/// A record's state. The held [`Version`] (`held_rank`, `held_payload` and
/// optional trace context in the specification), and the `mark`, `nacked_at`
/// and `deferred_position` beside it, exist only while the record is held, so
/// they live in the [`Held`](RecordStatus::Held) variant and nowhere else.
///
/// ```
/// use libpachinko::records::RecordStatus;
/// use libpachinko::{Mark, Payload, Rank, TraceContext, Version};
///
/// let ctx = TraceContext::new("tp", None).unwrap();
/// let held = RecordStatus::Held {
///     version: Version::new(Rank::new(1), Payload::default(), Some(ctx)),
///     mark: Mark::Unsettled,
///     nacked_at: None,
///     deferred_position: None,
/// };
/// assert_ne!(held, RecordStatus::Queued);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum RecordStatus {
    /// Waiting in its pocket to be pulled.
    Queued,
    /// Handed out under the pocket's active lease.
    Held {
        /// The held version (`held_rank`, `held_payload` and optional trace
        /// context).
        ///
        /// ```
        /// use libpachinko::records::RecordStatus;
        /// use libpachinko::{Mark, Payload, Rank, TraceContext, Version};
        ///
        /// let ctx = TraceContext::new("tp", None).unwrap();
        /// let status = RecordStatus::Held {
        ///     version: Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())),
        ///     mark: Mark::Unsettled,
        ///     nacked_at: None,
        ///     deferred_position: None,
        /// };
        /// assert!(matches!(
        ///     status,
        ///     RecordStatus::Held { version, .. } if version.trace_context == Some(ctx)
        /// ));
        /// ```
        version: Version,
        /// What the consumer has said of the held version under the lease.
        mark: Mark,
        /// When the nack that marked the record was processed; `Some` exactly when
        /// `mark` is [`Mark::Nacked`].
        nacked_at: Option<Timestamp>,
        /// Where the version that arrived while the record was held stands once
        /// the lease ends; `Some` says a version is deferred.
        deferred_position: Option<Position>,
    },
}

/// A held version a lease end takes out of the pocket, for the queue to keep in a
/// shed queue: superseded by the version deferred behind it
/// (`SupersedeUnsettledHeldVersion`), or nacked and dead-lettered with the time of
/// its nack (`DeadLetterNackedRecord`, `DeadLetterNackedVersionQueueDeferred`).
///
/// ```
/// use libpachinko::records::EndedVersion;
/// use libpachinko::{HeldRecord, Payload, Rank, RecordKey, Timestamp, Version};
///
/// let version = Version::new(Rank::new(1), Payload::default(), None);
/// let held = HeldRecord::new(RecordKey::new("k"), version);
/// let letter = EndedVersion::DeadLettered { held: held.clone(), nacked_at: Timestamp::from_millis(3) };
/// assert_ne!(letter, EndedVersion::Superseded(held));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum EndedVersion {
    /// An unsettled held version a newer, deferred version replaces.
    Superseded(HeldRecord),
    /// A nacked held version, with the time its nack was processed.
    DeadLettered {
        /// The held version.
        held: HeldRecord,
        /// When the nack that marked it was processed.
        nacked_at: Timestamp,
    },
}

/// Every field of one record: its key, latest [`Version`], position and status.
///
/// ```
/// use libpachinko::records::{Position, RecordStatus, RecordView};
/// use libpachinko::{Payload, Rank, RecordKey, Version};
///
/// let version = Version::new(Rank::new(1), Payload::default(), None);
/// let view = RecordView::new(
///     RecordKey::new("k"),
///     version.clone(),
///     Position::new(4),
///     RecordStatus::Queued,
/// );
/// assert_eq!((&view.version, view.position), (&version, Position::new(4)));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct RecordView {
    /// The record key.
    pub key: RecordKey,
    /// The latest version (`rank`, `payload` and optional `trace_context`).
    ///
    /// ```
    /// use libpachinko::records::{Position, RecordStatus, RecordView};
    /// use libpachinko::{Payload, Rank, RecordKey, TraceContext, Version};
    ///
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// let view = RecordView::new(
    ///     RecordKey::new("k"),
    ///     Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())),
    ///     Position::new(4),
    ///     RecordStatus::Queued,
    /// );
    /// assert_eq!(view.version.trace_context, Some(ctx));
    /// ```
    pub version: Version,
    /// Where the record stands among its pocket's records.
    pub position: Position,
    /// Queued, or held with its held version and what goes with it.
    pub status: RecordStatus,
}

impl RecordView {
    /// A view with these parts.
    ///
    /// ```
    /// use libpachinko::records::{Position, RecordStatus, RecordView};
    /// use libpachinko::{Payload, Rank, RecordKey, Version};
    ///
    /// let view = RecordView::new(
    ///     RecordKey::new("k"),
    ///     Version::new(Rank::new(2), Payload::default(), None),
    ///     Position::new(0),
    ///     RecordStatus::Queued,
    /// );
    /// assert_eq!((view.version.rank.get(), view.status), (2, RecordStatus::Queued));
    /// ```
    #[must_use]
    pub const fn new(
        key: RecordKey,
        version: Version,
        position: Position,
        status: RecordStatus,
    ) -> Self {
        Self {
            key,
            version,
            position,
            status,
        }
    }
}

/// One pocket's records: the steps the specification's rules take on them.
///
/// The queue calls each step once its rule's guards hold, and
/// [`end_lease`](Self::end_lease) once a release or a lapse has ended the lease:
/// that step picks, for each held record, the one `Freed` rule its own state
/// selects. A step whose precondition does not hold changes nothing. Every
/// implementation passes `testing::check_contract`, behind the `testing` feature.
///
/// `Clone` must be a deep, independent copy: a clone shares no record and no
/// interior mutability with the original, so a change to one never shows in the
/// other. The contract checks it, and a cloned `Queue` forks on it.
///
/// ```
/// use libpachinko::records::{MemoryRecords, PocketRecords, Position};
/// use libpachinko::{Payload, Rank, RecordKey, Version};
///
/// let mut records = MemoryRecords::default();
/// let v = Version::new(Rank::new(1), Payload::default(), None);
/// records.insert_queued(RecordKey::new("k"), v, Position::new(0));
/// let batch: Vec<_> = records.hold_oldest(5).into_iter().collect();
/// assert_eq!(batch.len(), 1);
/// assert_eq!(records.held()[0].key, batch[0].key);
/// ```
pub trait PocketRecords: Clone + Debug + Default + Send + Sync + 'static {
    /// What [`hold_oldest`](Self::hold_oldest) returns: the records it held, at
    /// their held version, smallest position first.
    type Batch: Clone + Debug + Send + Sync + 'static + IntoIterator<Item = HeldRecord>;

    /// The record with this key, or `None` when the pocket has none.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position, RecordStatus};
    /// use libpachinko::{Payload, Rank, RecordKey, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let key = RecordKey::new("k");
    /// assert_eq!(records.lookup(&key), None);
    /// records.insert_queued(key.clone(), Version::new(Rank::new(3), Payload::default(), None), Position::new(0));
    /// assert_eq!(records.lookup(&key).map(|view| view.status), Some(RecordStatus::Queued));
    /// ```
    fn lookup(&self, key: &RecordKey) -> Option<RecordView>;

    /// Adds a queued record at `position` (`PublishIntoNewPocket`,
    /// `PublishNewKey`). A key the pocket already has, in any state, is refused and
    /// nothing changes (`OneRecordPerKeyPerPocket`).
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position};
    /// use libpachinko::{Payload, Rank, RecordKey, TraceContext, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let key = RecordKey::new("k");
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// records.insert_queued(key.clone(), Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())), Position::new(0));
    /// records.insert_queued(key.clone(), Version::new(Rank::new(9), Payload::default(), None), Position::new(1));
    /// assert_eq!(records.record_count(), 1);
    /// let view = records.lookup(&key).unwrap();
    /// assert_eq!((view.version.rank, view.version.trace_context), (Rank::new(1), Some(ctx)));
    /// ```
    fn insert_queued(&mut self, key: RecordKey, version: Version, position: Position);

    /// Replaces the key's latest [`Version`] in place, leaving its position,
    /// status and held version alone (`Supersede`), when no consumer holds that
    /// version: the record is queued, or held with a newer version deferred behind
    /// the held one, which is then the loser. Returns the full losing [`Version`],
    /// or `None`, changing nothing, when the key is absent or held with nothing
    /// deferred: a held version is never shed here.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position};
    /// use libpachinko::{Payload, Rank, RecordKey, TraceContext, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let key = RecordKey::new("k");
    /// let old = Version::new(Rank::new(1), Payload::from(b"a".as_slice()), Some(TraceContext::new("tp-a", None).unwrap()));
    /// let new = Version::new(Rank::new(2), Payload::from(b"b".as_slice()), None);
    /// records.insert_queued(key.clone(), old.clone(), Position::new(4));
    /// let loser = records.supersede(&key, new.clone());
    /// assert_eq!(loser, Some(old));
    /// let view = records.lookup(&key).unwrap();
    /// assert_eq!((view.position, view.version), (Position::new(4), new));
    /// ```
    fn supersede(&mut self, key: &RecordKey, version: Version) -> Option<Version>;

    /// Gives a held record with nothing deferred the latest [`Version`] and
    /// stores `position` as its `deferred_position`, leaving its position, held
    /// version and mark alone (`DeferBehindHeldVersion`). In any other state it
    /// changes nothing.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position, RecordStatus};
    /// use libpachinko::{Payload, Rank, RecordKey, TraceContext, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let key = RecordKey::new("k");
    /// let v1 = Version::new(Rank::new(1), Payload::default(), Some(TraceContext::new("tp-1", None).unwrap()));
    /// let v2 = Version::new(Rank::new(2), Payload::default(), Some(TraceContext::new("tp-2", None).unwrap()));
    /// records.insert_queued(key.clone(), v1.clone(), Position::new(0));
    /// records.defer_behind_held(&key, v2.clone(), Position::new(1));
    /// let view = records.lookup(&key).unwrap();
    /// assert_eq!((view.version, view.status), (v1.clone(), RecordStatus::Queued));
    /// records.hold_oldest(1);
    /// records.defer_behind_held(&key, v2.clone(), Position::new(1));
    /// let view = records.lookup(&key).unwrap();
    /// assert_eq!((view.version, view.position), (v2, Position::new(0)));
    /// assert!(matches!(
    ///     view.status,
    ///     RecordStatus::Held { version, deferred_position: Some(arrival), .. }
    ///         if version == v1 && arrival == Position::new(1)
    /// ));
    /// ```
    fn defer_behind_held(&mut self, key: &RecordKey, version: Version, position: Position);

    /// Holds the `limit` queued records with the smallest positions, each at its
    /// latest version (`HoldRecord`), and returns them in that order: all of them
    /// when `limit` exceeds their count, none when it is 0. A held record, with a
    /// version deferred behind it or not, is never taken.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position};
    /// use libpachinko::{Payload, Rank, RecordKey, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let v = Version::new(Rank::new(1), Payload::default(), None);
    /// records.insert_queued(RecordKey::new("later"), v.clone(), Position::new(7));
    /// records.insert_queued(RecordKey::new("sooner"), v, Position::new(3));
    /// assert!(records.hold_oldest(0).is_empty());
    /// assert_eq!(records.hold_oldest(1)[0].key.as_str(), "sooner");
    /// ```
    fn hold_oldest(&mut self, limit: usize) -> Self::Batch;

    /// Marks a held, unsettled record with `mark`, storing `at` as its
    /// `nacked_at` only when the mark is [`Mark::Nacked`] (`AckMarksRecord`,
    /// `NackMarksRecord`). On a record that is not held, one already marked, or
    /// with [`Mark::Unsettled`], it changes nothing, so the first mark and its time
    /// stand.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position, RecordStatus};
    /// use libpachinko::{Mark, Payload, Rank, RecordKey, Timestamp, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let key = RecordKey::new("k");
    /// records.insert_queued(key.clone(), Version::new(Rank::new(1), Payload::default(), None), Position::new(0));
    /// records.mark(&key, Mark::Nacked, Timestamp::from_millis(5));
    /// assert_eq!(records.lookup(&key).map(|view| view.status), Some(RecordStatus::Queued));
    /// records.hold_oldest(1);
    /// records.mark(&key, Mark::Nacked, Timestamp::from_millis(5));
    /// records.mark(&key, Mark::Nacked, Timestamp::from_millis(9));
    /// records.mark(&key, Mark::Acked, Timestamp::from_millis(9));
    /// assert!(matches!(
    ///     records.lookup(&key).map(|view| view.status),
    ///     Some(RecordStatus::Held { mark: Mark::Nacked, nacked_at: Some(at), .. })
    ///         if at == Timestamp::from_millis(5)
    /// ));
    /// ```
    fn mark(&mut self, key: &RecordKey, mark: Mark, at: Timestamp);

    /// Ends the lease over every held record, smallest held position first, by
    /// the six `Freed` rules: an unsettled record is queued again at its position,
    /// shedding its held version when a version is deferred; a marked record is
    /// queued at its `deferred_position` when a version is deferred and removed
    /// when none is; a nacked held version is dead-lettered. Returns the versions
    /// it took out, in that order. It costs O(held × log records).
    ///
    /// ```
    /// use libpachinko::records::{EndedVersion, MemoryRecords, PocketRecords, Position};
    /// use libpachinko::{HeldRecord, Mark, Payload, Rank, RecordKey, Timestamp, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// assert!(records.end_lease().is_empty());
    /// let (kept, nacked) = (RecordKey::new("kept"), RecordKey::new("nacked"));
    /// let v = Version::new(Rank::new(1), Payload::default(), None);
    /// records.insert_queued(kept.clone(), v.clone(), Position::new(0));
    /// records.insert_queued(nacked.clone(), v.clone(), Position::new(1));
    /// records.hold_oldest(2);
    /// records.mark(&nacked, Mark::Nacked, Timestamp::from_millis(3));
    /// let held = HeldRecord::new(nacked, v);
    /// let letter = EndedVersion::DeadLettered { held, nacked_at: Timestamp::from_millis(3) };
    /// assert_eq!(records.end_lease(), vec![letter]);
    /// assert_eq!(records.record_count(), 1);
    /// assert!(records.held().is_empty());
    /// assert_eq!(records.hold_oldest(1)[0].key, kept);
    /// ```
    fn end_lease(&mut self) -> Vec<EndedVersion>;

    /// How many records the pocket has, in any state.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position};
    /// use libpachinko::{Payload, Rank, RecordKey, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// records.insert_queued(RecordKey::new("a"), Version::new(Rank::new(1), Payload::default(), None), Position::new(0));
    /// records.hold_oldest(1);
    /// assert_eq!(records.record_count(), 1);
    /// ```
    fn record_count(&self) -> usize;

    /// The held records at their held version, with their marks, smallest
    /// position first.
    ///
    /// ```
    /// use libpachinko::records::{MemoryRecords, PocketRecords, Position};
    /// use libpachinko::{Payload, Rank, RecordKey, Version};
    ///
    /// let mut records = MemoryRecords::default();
    /// let key = RecordKey::new("a");
    /// records.insert_queued(key.clone(), Version::new(Rank::new(1), Payload::default(), None), Position::new(0));
    /// records.hold_oldest(1);
    /// records.defer_behind_held(&key, Version::new(Rank::new(2), Payload::default(), None), Position::new(1));
    /// assert_eq!(records.held()[0].version.rank, Rank::new(1));
    /// ```
    fn held(&self) -> Vec<MarkedRecord>;
}

#[cfg(test)]
mod tests {
    use super::Position;

    #[test]
    fn positions_order_by_value() {
        assert!(Position::new(3) > Position::default());
        assert_eq!(Position::new(4).get(), 4);
        assert_eq!(Position::new(u64::MAX).next(), Position::new(u64::MAX));
    }
}
