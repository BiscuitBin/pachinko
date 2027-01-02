//! What a caller gives a pocket, and what the pocket answers.

use record_queue::{PublishOutcome, ShedVersion};

/// A version of a record to publish.
///
/// ```
/// let record = pocket::NewRecord::new("k1".to_owned(), 7, "v1");
/// assert_eq!((record.key.as_str(), record.rank, record.payload), ("k1", 7, "v1"));
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct NewRecord<P> {
    /// The key of the record.
    pub key: String,
    /// The rank of the version. Only a higher one replaces the newest version of the record.
    pub rank: i64,
    /// The payload of the version.
    pub payload: P,
}

impl<P> NewRecord<P> {
    /// Makes a version from its key, rank and payload.
    ///
    /// ```
    /// assert_eq!(pocket::NewRecord::new("k1".to_owned(), 7, "v1").rank, 7);
    /// ```
    #[must_use]
    pub const fn new(key: String, rank: i64, payload: P) -> Self {
        Self { key, rank, payload }
    }
}

/// The answer to an accepted publish.
///
/// ```
/// use pocket::{NewRecord, Pocket, PublishOutcome};
///
/// let first = NewRecord::new("k1".to_owned(), 1, "v1");
/// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
/// let published = pocket.publish(NewRecord::new("k2".to_owned(), 1, "v2"), 2)?;
/// assert_eq!((published.outcome, published.used), (PublishOutcome::NewKey, 1));
/// # Ok::<(), pocket::Refusal>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct PocketPublished<P, N = ()> {
    /// What the publish did to the record.
    pub outcome: PublishOutcome,
    /// The version that the publish shed, if any. The pocket keeps no copy.
    pub shed: Option<ShedVersion<P, N>>,
    /// Whether the publish put an idle or a parked pocket back in line.
    pub revived: bool,
    /// How many numbers were used, starting with the one offered: 0, 1 or 2. The record takes the
    /// first, if it takes one, and a revived pocket the next.
    pub used: u8,
}

/// Where a pocket goes when its hold ends.
///
/// ```
/// use pocket::Place;
///
/// assert_ne!(Place::Move(3), Place::Move(4));
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum Place {
    /// It stays at its position.
    Keep,
    /// It moves to the position given here.
    Move(i64),
    /// It parks: it leaves the line until a publish revives it.
    Park,
}

/// The answer to an accepted end of a hold.
///
/// ```
/// use pocket::{NewRecord, Place, Pocket, PocketFate};
///
/// let first = NewRecord::new("k1".to_owned(), 1, "v1");
/// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
/// pocket.pull(1)?;
/// let ended = pocket.end_hold(Place::Park)?;
/// assert_eq!((ended.fate, ended.shed.len()), (PocketFate::Parked, 0));
/// # Ok::<(), pocket::Refusal>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct HoldEnded<P, N = ()> {
    /// What became of the pocket.
    pub fate: PocketFate,
    /// The versions that the end shed, oldest record first. The pocket keeps no copy.
    pub shed: Vec<ShedVersion<P, N>>,
}

/// What became of a pocket when its hold ended.
///
/// ```
/// use pocket::PocketFate;
///
/// assert_ne!(PocketFate::Queued, PocketFate::Idle);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum PocketFate {
    /// It has records left, and stands in line.
    Queued,
    /// It has no records left, and no position.
    Idle,
    /// It is parked, whether it has records or not.
    Parked,
}

/// Why a pocket refused a call. A refused call changes nothing.
///
/// ```
/// use pocket::Refusal;
///
/// assert_eq!(Refusal::NotHeld.to_string(), "the pocket has no open hold");
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum Refusal {
    /// The number offered is `i64::MAX`, and the call could need the one after it.
    #[error("the call could need a number above the last one")]
    NumberOutOfRange,
    /// The rank equals the newest one of the record or, if the key has no record, the rank at which
    /// it last left.
    #[error("the rank equals the one that the pocket has or remembers for this key")]
    EqualRank,
    /// The pocket is idle or parked, so it hands out no records.
    #[error("the pocket is idle or parked")]
    PocketNotClaimable,
    /// The pocket has no open hold.
    #[error("the pocket has no open hold")]
    NotHeld,
    /// The pocket has an open hold, but does not hold this record.
    #[error("the pocket does not hold this record")]
    RecordNotHeld,
    /// The held record already has the other mark.
    #[error("the held record already has the other mark")]
    MarkConflict,
}
