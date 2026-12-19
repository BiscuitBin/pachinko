//! The values the queue's operations take and return, and the entities its
//! inspection seam shows. [`PocketStatus`], [`ShedReason`], [`SupersededRecord`] and
//! [`DeadLetter`] are the second kind: the queue keeps them in every build, and the
//! `testing` module alone exports them.

use crate::ids::{ConsumerId, HeldRecord, LeaseId, MarkedRecord, PocketKey, RecordKey, Version};
use crate::timestamp::Timestamp;

/// One publish: the pocket, the record key and its [`Version`].
///
/// ```
/// use libpachinko::{Payload, PocketKey, Publication, Rank, RecordKey, Version};
///
/// let version = Version::new(Rank::new(1), Payload::default(), None);
/// let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), version.clone());
/// assert_eq!(publication.version, version);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct Publication {
    /// The pocket published into.
    pub pocket_key: PocketKey,
    /// The record key.
    pub record_key: RecordKey,
    /// The published version (`rank`, `payload` and optional `trace_context`).
    ///
    /// ```
    /// use libpachinko::{Payload, PocketKey, Publication, Rank, RecordKey, TraceContext, Version};
    ///
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// let publication = Publication::new(
    ///     PocketKey::new("pk"),
    ///     RecordKey::new("rk"),
    ///     Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())),
    /// );
    /// assert_eq!(publication.version.trace_context, Some(ctx));
    /// ```
    pub version: Version,
}

impl Publication {
    /// A publication with these parts.
    ///
    /// ```
    /// use libpachinko::{Payload, PocketKey, Publication, Rank, RecordKey, Version};
    ///
    /// let version = Version::new(Rank::new(1), Payload::default(), None);
    /// let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), version);
    /// assert_eq!((publication.pocket_key.as_str(), publication.version.rank.get()), ("pk", 1));
    /// ```
    #[must_use]
    pub const fn new(pocket_key: PocketKey, record_key: RecordKey, version: Version) -> Self {
        Self {
            pocket_key,
            record_key,
            version,
        }
    }
}

/// Which publish rule took a publish.
///
/// ```
/// use libpachinko::PublishOutcome;
/// assert_ne!(PublishOutcome::Created, PublishOutcome::Stale);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum PublishOutcome {
    /// `PublishIntoNewPocket`: a new pocket with its first record.
    Created,
    /// `PublishNewKey`: a new record in an existing pocket.
    NewKey,
    /// A higher rank than stored. `Supersede`: the record took the higher rank and
    /// its payload in place, and the loser, a version nobody holds, is a superseded
    /// record. Or `DeferBehindHeldVersion`: the key is held with nothing deferred,
    /// so the newer version waits behind the held one at its arrival position and
    /// nothing is shed; the lease's end decides the held version's fate.
    Superseded,
    /// `DropStalePublish`: the rank was lower than stored; the arrival is a
    /// superseded record marked stale, and the record is unchanged.
    Stale,
}

/// What a pull hands back.
///
/// ```
/// use libpachinko::PullOutcome;
/// assert_ne!(PullOutcome::NoPocketAvailable, PullOutcome::NothingClaimed);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum PullOutcome {
    /// A batch: the lease it was pulled under, the pocket, the lease's `expires_at`
    /// after this pull, and the records now held, oldest first, possibly none.
    Batch {
        /// The lease the records are held under.
        lease: LeaseId,
        /// The leased pocket.
        pocket_key: PocketKey,
        /// When the lease lapses, as this pull left it.
        expires_at: Timestamp,
        /// The records handed out, at their held version, smallest position first.
        records: Vec<HeldRecord>,
    },
    /// `PullFindsNoPocket`: the consumer holds no lease, `limit >= 1`, and no pocket is
    /// queued. An outcome, never an error.
    NoPocketAvailable,
    /// `PullClaimsNothing`: the consumer holds no lease and `limit < 1`. No pocket is
    /// claimed, no lease id is drawn and `Queue.latest` is untouched, whether or not a
    /// pocket is queued. An outcome, never an error.
    NothingClaimed,
}

/// The `Consuming` surface's `exposes` for one consumer's active lease: the lease
/// id, pocket key, `expires_at` and the held records at their held [`Version`],
/// each with its mark.
///
/// ```
/// use libpachinko::{LeaseId, LeaseView, PocketKey, Timestamp};
///
/// let id = LeaseId::from_u128(0x017f_22e2_79b0_7cc3_98c4_dc0c_0c07_398f);
/// let view = LeaseView::new(id, PocketKey::new("pk"), Timestamp::from_millis(5), Vec::new());
/// assert_eq!(view.lease_id, id);
/// assert_eq!(view.expires_at, Timestamp::from_millis(5));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct LeaseView {
    /// The active lease's id.
    pub lease_id: LeaseId,
    /// The leased pocket.
    pub pocket_key: PocketKey,
    /// When the lease lapses.
    pub expires_at: Timestamp,
    /// The held records with their marks, smallest position first.
    pub records: Vec<MarkedRecord>,
}

impl LeaseView {
    /// A lease view with these parts.
    ///
    /// ```
    /// use libpachinko::{LeaseId, LeaseView, PocketKey, Timestamp};
    ///
    /// let id = LeaseId::from_u128(0x017f_22e2_79b0_7cc3_98c4_dc0c_0c07_398f);
    /// let view = LeaseView::new(id, PocketKey::new("pk"), Timestamp::default(), Vec::new());
    /// assert_eq!(view.lease_id, id);
    /// assert!(view.records.is_empty());
    /// ```
    #[must_use]
    pub const fn new(
        lease_id: LeaseId,
        pocket_key: PocketKey,
        expires_at: Timestamp,
        records: Vec<MarkedRecord>,
    ) -> Self {
        Self {
            lease_id,
            pocket_key,
            expires_at,
            records,
        }
    }
}

/// A pocket's state.
///
/// ```
/// # #[cfg(feature = "testing")] {
/// use libpachinko::testing::PocketStatus;
/// assert_ne!(PocketStatus::Queued, PocketStatus::Parked);
/// # }
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
#[cfg_attr(
    not(feature = "testing"),
    expect(
        unreachable_pub,
        reason = "exported by the testing module alone until open question 2 is answered"
    )
)]
pub enum PocketStatus {
    /// In the pocket order, waiting for a consumer.
    Queued,
    /// Under one active lease.
    Leased,
    /// No records.
    Idle,
    /// Set aside after `max_consecutive_expiries` lease expiries with no ack, nack,
    /// release or revive between them, until a publish that adds or raises a record
    /// revives it.
    Parked,
}

/// A lease's state. `ended_at` exists only once it has ended.
///
/// ```
/// use libpachinko::{LeaseStatus, Timestamp};
///
/// let ended = LeaseStatus::Released { ended_at: Timestamp::from_millis(1) };
/// assert_ne!(ended, LeaseStatus::Active);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum LeaseStatus {
    /// Its consumer may pull, ack, nack, renew and release under it.
    Active,
    /// Its consumer released it.
    Released {
        /// When it ended.
        ended_at: Timestamp,
    },
    /// It lapsed.
    Expired {
        /// When it ended.
        ended_at: Timestamp,
    },
}

/// One lease, as a release and a lapse report hand it back, ended, and as the
/// inspection seam shows it, active.
///
/// ```
/// use std::time::Duration;
/// use libpachinko::{LeaseStatus, PullOutcome, Timestamp};
/// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
/// # use libpachinko::{
/// #     Config, ConsumerId, Payload, PocketKey, Publication, Queue, Rank, RecordKey, Version,
/// # };
/// let clock = FakeClock::new(Timestamp::from_millis(0));
/// let mut config = Config::default();
/// config.lease_ttl = Duration::from_millis(10);
/// # let ids = CountingLeaseIds::default();
/// let mut queue: Queue<MemoryRecords, _, _> = Queue::new(config, clock.clone(), ids).unwrap();
/// # let consumer = ConsumerId::new("c");
/// # let publication = |rank| Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(rank), Payload::default(), None));
/// queue.publish(publication(1)).unwrap();
/// let Ok(PullOutcome::Batch { lease: id, .. }) = queue.pull(&consumer, 1) else { panic!() };
/// clock.advance(Duration::from_millis(10));
/// let lease = queue.tick().lapsed.pop().unwrap();
/// assert_eq!((lease.id, &lease.consumer_id), (id, &consumer));
/// assert_eq!(lease.status, LeaseStatus::Expired { ended_at: Timestamp::from_millis(10) });
/// assert!(lease.granted_at <= lease.expires_at);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct Lease {
    /// Its id.
    pub id: LeaseId,
    /// The leased pocket.
    pub pocket_key: PocketKey,
    /// The consumer holding it.
    pub consumer_id: ConsumerId,
    /// Active, released or expired.
    pub status: LeaseStatus,
    /// When it was granted.
    pub granted_at: Timestamp,
    /// When it lapses, or lapsed.
    pub expires_at: Timestamp,
}

/// Why a version became a superseded record.
///
/// ```
/// # #[cfg(feature = "testing")] {
/// use libpachinko::testing::ShedReason;
/// assert_ne!(ShedReason::Superseded, ShedReason::Stale);
/// # }
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
#[cfg_attr(
    not(feature = "testing"),
    expect(
        unreachable_pub,
        reason = "exported by the testing module alone until open question 2 is answered"
    )
)]
pub enum ShedReason {
    /// It lost a supersede: a version nobody held, when a higher rank arrived, or
    /// an unsettled held version a newer, deferred one replaced when the lease
    /// ended (`SupersedeUnsettledHeldVersion`).
    Superseded,
    /// It arrived with a lower rank than stored.
    Stale,
}

/// A shed version kept visible for as long as the entry exists: the loser of a
/// supersede, at the publish or at the lease's end, or a stale arrival
/// (`EveryDropIsVisible`).
///
/// ```
/// # #[cfg(feature = "testing")] {
/// use libpachinko::testing::ShedReason;
/// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
/// # use libpachinko::{
/// #     Config, Payload, PocketKey, Publication, Queue, Rank, RecordKey, TraceContext, Version,
/// # };
/// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
/// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
/// # let ctx = TraceContext::new("tp", None).unwrap();
/// # let publication = |rank, tc| Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(rank), Payload::default(), tc));
/// queue.publish(publication(2, None)).unwrap();
/// queue.publish(publication(1, Some(ctx.clone()))).unwrap();
/// let shed = &queue.snapshot().superseded[0];
/// assert_eq!((shed.reason, &shed.version.trace_context), (ShedReason::Stale, &Some(ctx)));
/// assert!(shed.shed_at <= shed.expires_at);
/// # }
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
#[cfg_attr(
    not(feature = "testing"),
    expect(
        unreachable_pub,
        reason = "exported by the testing module alone until open question 2 is answered"
    )
)]
pub struct SupersededRecord {
    /// The pocket it was published into.
    pub pocket_key: PocketKey,
    /// The record key.
    pub key: RecordKey,
    /// The shed version (`rank`, `payload` and optional `trace_context`).
    ///
    /// ```
    /// # #[cfg(feature = "testing")] {
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{
    /// #     Config, Payload, PocketKey, Publication, Queue, Rank, RecordKey, TraceContext, Version,
    /// # };
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// let ctx = TraceContext::new("tp-old", Some(String::from("k=v"))).unwrap();
    /// queue.publish(Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())))).unwrap();
    /// queue.publish(Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(2), Payload::default(), None))).unwrap();
    /// assert_eq!(queue.snapshot().superseded[0].version.trace_context, Some(ctx));
    /// # }
    /// ```
    pub version: Version,
    /// Superseded or stale.
    pub reason: ShedReason,
    /// When it was shed: the publish, or the lease's end for a held version.
    pub shed_at: Timestamp,
    /// When it decays: `shed_at` plus `superseded_ttl`.
    pub expires_at: Timestamp,
}

/// Where a release left the pocket.
///
/// ```
/// use libpachinko::PocketFate;
/// assert_ne!(PocketFate::Queued, PocketFate::Idle);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum PocketFate {
    /// `ReleaseRequeuesPocket`: a record outlasted the lease's end, queued or
    /// kept by the six `Freed` rules, and the pocket is back in the pocket order at
    /// the back.
    Queued,
    /// `ReleaseIdlesEmptyPocket`: the lease's end removed every record it had, each
    /// acked or nacked with nothing deferred behind it, and it is idle until a
    /// publish revives it.
    Idle,
}

/// A nacked version, created when the lease it was nacked under ends, by release
/// or lapse, and kept visible for as long as the entry exists.
///
/// ```
/// # #[cfg(feature = "testing")] {
/// use libpachinko::{PocketFate, PullOutcome, Timestamp};
/// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
/// # use libpachinko::{
/// #     Config, ConsumerId, Payload, PocketKey, Publication, Queue, Rank, RecordKey, TraceContext, Version,
/// # };
/// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
/// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
/// # let consumer = ConsumerId::new("c");
/// # let ctx = TraceContext::new("tp-dl", None).unwrap();
/// # let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())));
/// queue.publish(publication).unwrap();
/// let Ok(PullOutcome::Batch { lease, pocket_key, .. }) = queue.pull(&consumer, 1) else { panic!() };
/// let expected = Timestamp::from_millis(0) + queue.config().lease_ttl;
/// assert_eq!(queue.nack(&consumer, lease, &pocket_key, &RecordKey::new("rk")), Ok(expected));
/// assert!(queue.snapshot().dead_letters.is_empty());
/// assert_eq!(queue.release(&consumer, lease), Ok((PocketFate::Idle, lease)));
/// let letter = &queue.snapshot().dead_letters[0];
/// assert_eq!((&letter.nacked_by, &letter.version.trace_context), (&consumer, &Some(ctx)));
/// assert!(letter.nacked_at <= letter.expires_at);
/// assert_eq!(letter.expires_at, Timestamp::from_millis(0) + queue.config().dead_letter_ttl);
/// # }
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
#[cfg_attr(
    not(feature = "testing"),
    expect(
        unreachable_pub,
        reason = "exported by the testing module alone until open question 2 is answered"
    )
)]
pub struct DeadLetter {
    /// The pocket the record was in.
    pub pocket_key: PocketKey,
    /// The record key.
    pub key: RecordKey,
    /// The held version that was nacked (`rank`, `payload` and optional
    /// `trace_context`).
    ///
    /// ```
    /// # #[cfg(feature = "testing")] {
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{
    /// #     Config, ConsumerId, Payload, PocketKey, Publication, PullOutcome, Queue, Rank, RecordKey, TraceContext, Version,
    /// # };
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// # let consumer = ConsumerId::new("c");
    /// let ctx = TraceContext::new("tp-nack", None).unwrap();
    /// queue.publish(Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), Some(ctx.clone())))).unwrap();
    /// let Ok(PullOutcome::Batch { lease, pocket_key, .. }) = queue.pull(&consumer, 1) else { panic!() };
    /// queue.nack(&consumer, lease, &pocket_key, &RecordKey::new("rk")).unwrap();
    /// queue.release(&consumer, lease).unwrap();
    /// assert_eq!(queue.snapshot().dead_letters[0].version.trace_context, Some(ctx));
    /// # }
    /// ```
    pub version: Version,
    /// The consumer that nacked it.
    pub nacked_by: ConsumerId,
    /// When the nack that marked it was processed; a repeat nack keeps the first.
    pub nacked_at: Timestamp,
    /// When it decays: its lease's end plus `dead_letter_ttl`.
    pub expires_at: Timestamp,
}
