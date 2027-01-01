//! What a record queue answers.

use std::error::Error;
use std::fmt;

use crate::held_set::HeldSet;

/// What an accepted publish did.
///
/// ```
/// use record_queue::{PublishOutcome, RecordQueue};
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// let result = queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// assert_eq!(result.outcome, PublishOutcome::NewKey);
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum PublishOutcome {
    /// The key had no record, so the version made one. The queue may remember a lower rank of the
    /// key from before.
    NewKey,
    /// The rank was higher than the newest stored one. The version replaced that one, or waits
    /// behind it if it is held.
    Superseded,
    /// The rank was lower than the stored one or, when the key had no record, the remembered one.
    /// The version was shed.
    Stale,
}

/// The answer to an accepted publish.
///
/// ```
/// use record_queue::RecordQueue;
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// let result = queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// assert_eq!(result.shed, None);
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct PublishResult<P, N = ()> {
    /// What the publish did.
    pub outcome: PublishOutcome,
    /// The version the publish shed, if any. The queue keeps no copy.
    pub shed: Option<ShedVersion<P, N>>,
}

/// A stale version, or a stored version removed without being acked.
///
/// ```
/// use record_queue::RecordQueue;
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// let shed = queue.publish("k1".to_owned(), 2, 1, "v2")?.shed.expect("v1 was shed");
/// assert_eq!((shed.key.as_str(), shed.rank, shed.payload), ("k1", 1, "v1"));
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct ShedVersion<P, N = ()> {
    /// The record's key.
    pub key: String,
    /// The shed version's rank.
    pub rank: i64,
    /// The shed version's payload.
    pub payload: P,
    /// Why the version was shed.
    pub reason: ShedReason,
    /// The note given with a nack. `None` for every other reason.
    pub note: Option<N>,
}

/// Why a version was shed.
///
/// ```
/// use record_queue::{RecordQueue, ShedReason};
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 2, 0, "v2")?;
/// let shed = queue.publish("k1".to_owned(), 1, 1, "v1")?.shed.expect("v1 was shed");
/// assert_eq!(shed.reason, ShedReason::Stale);
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum ShedReason {
    /// A version with a higher rank replaced it.
    Superseded,
    /// It arrived with a rank below the stored one or, when its key had no record, the remembered
    /// one.
    Stale,
    /// It was nacked, and its held set ended.
    Nacked,
}

/// The answer to an accepted pull.
///
/// ```
/// use record_queue::{PullOutcome, RecordQueue};
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// assert_eq!(queue.pull(None)?, PullOutcome::NothingHeld);
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum PullOutcome<P> {
    /// The pull opened a held set.
    Held {
        /// The handle of the held set.
        held_set: HeldSet,
        /// The records it holds, by position and then by key.
        records: Vec<HeldView<P>>,
    },
    /// No record was queued, or the limit was below 1. No held set was opened.
    NothingHeld,
}

/// A held record, at the rank and payload it was handed out with.
///
/// ```
/// use record_queue::RecordQueue;
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// queue.pull(None)?;
/// queue.publish("k1".to_owned(), 2, 1, "v2")?;
/// let held = &queue.held_records()[0];
/// assert_eq!((held.key.as_str(), held.rank, held.payload), ("k1", 1, "v1"));
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct HeldView<P> {
    /// The record's key.
    pub key: String,
    /// The held version's rank.
    pub rank: i64,
    /// The held version's payload.
    pub payload: P,
    /// What has been said of the held version.
    pub mark: Mark,
}

/// What has been said of a held record.
///
/// ```
/// use record_queue::{Mark, RecordQueue};
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// queue.pull(None)?;
/// assert_eq!(queue.held_records()[0].mark, Mark::Unsettled);
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum Mark {
    /// Nothing yet.
    Unsettled,
    /// Its held version is consumed when the held set ends.
    Acked,
    /// Its held version is shed when the held set ends.
    Nacked,
}

/// Why the queue refused a call. A refused call changes nothing.
///
/// ```
/// use record_queue::{RecordQueue, Refusal};
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// let refused = queue.publish("k1".to_owned(), 1, 1, "again");
/// assert_eq!(refused, Err(Refusal::EqualRank));
/// # Ok::<(), Refusal>(())
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum Refusal {
    /// The rank equals the newest stored rank of the key or, when the key has no record, its
    /// remembered rank.
    EqualRank,
    /// A held set is already open.
    AlreadyHeld,
    /// Another queue opened the held set.
    WrongQueue,
    /// The held set has ended.
    HeldSetEnded,
    /// The held set does not hold the key.
    RecordNotHeld,
    /// The held record already has the other mark.
    MarkConflict,
}

impl fmt::Display for Refusal {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::EqualRank => "the rank equals the key's stored or remembered rank",
            Self::AlreadyHeld => "a held set is already open",
            Self::WrongQueue => "the held set belongs to another queue",
            Self::HeldSetEnded => "the held set has ended",
            Self::RecordNotHeld => "the held set does not hold the key",
            Self::MarkConflict => "the held record already has the other mark",
        })
    }
}

impl Error for Refusal {}

#[cfg(test)]
mod tests {
    use std::error::Error;

    use super::{HeldView, Mark, PublishOutcome, PublishResult, Refusal, ShedReason, ShedVersion};

    #[test]
    fn a_refusal_is_an_error_that_says_why() {
        let text = |refusal: Refusal| Box::<dyn Error>::from(refusal).to_string();
        assert_eq!(
            text(Refusal::EqualRank),
            "the rank equals the key's stored or remembered rank"
        );
        assert_eq!(text(Refusal::AlreadyHeld), "a held set is already open");
        assert_eq!(
            text(Refusal::WrongQueue),
            "the held set belongs to another queue"
        );
        assert_eq!(text(Refusal::HeldSetEnded), "the held set has ended");
        assert_eq!(
            text(Refusal::RecordNotHeld),
            "the held set does not hold the key"
        );
        assert_eq!(
            text(Refusal::MarkConflict),
            "the held record already has the other mark"
        );
    }

    fn shed() -> ShedVersion<u8, u8> {
        ShedVersion {
            key: "k1".to_owned(),
            rank: 1,
            payload: 1,
            reason: ShedReason::Stale,
            note: None,
        }
    }

    #[test]
    fn shed_versions_are_equal_only_when_every_field_is() {
        assert_eq!(shed(), shed());
        let key = "k2".to_owned();
        assert_ne!(shed(), ShedVersion { key, ..shed() });
        assert_ne!(shed(), ShedVersion { rank: 2, ..shed() });
        assert_ne!(
            shed(),
            ShedVersion {
                payload: 2,
                ..shed()
            }
        );
        let reason = ShedReason::Superseded;
        assert_ne!(shed(), ShedVersion { reason, ..shed() });
        let note = Some(1);
        assert_ne!(shed(), ShedVersion { note, ..shed() });
    }

    #[test]
    fn held_views_are_equal_only_when_every_field_is() {
        let view = |key: &str, rank, payload, mark| HeldView {
            key: key.to_owned(),
            rank,
            payload,
            mark,
        };
        let acked = view("k1", 1, 1, Mark::Acked);
        assert_eq!(acked, view("k1", 1, 1, Mark::Acked));
        assert_ne!(acked, view("k2", 1, 1, Mark::Acked));
        assert_ne!(acked, view("k1", 2, 1, Mark::Acked));
        assert_ne!(acked, view("k1", 1, 2, Mark::Acked));
        assert_ne!(acked, view("k1", 1, 1, Mark::Nacked));
    }

    #[test]
    fn publish_results_are_equal_only_when_both_fields_are() {
        let result = |outcome, shed| PublishResult { outcome, shed };
        let stale = result(PublishOutcome::Stale, Some(shed()));
        assert_eq!(stale, result(PublishOutcome::Stale, Some(shed())));
        assert_ne!(stale, result(PublishOutcome::Superseded, Some(shed())));
        assert_ne!(stale, result(PublishOutcome::Stale, None));
        let other = ShedVersion { rank: 2, ..shed() };
        assert_ne!(stale, result(PublishOutcome::Stale, Some(other)));
    }
}
