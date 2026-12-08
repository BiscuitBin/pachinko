//! Why an operation was refused: one `thiserror` enum per operation, one variant per
//! refusal (invariant 10).

use crate::ids::{LeaseId, Rank, RecordKey};

/// A refused publish. A refused publish changes nothing.
///
/// ```
/// use libpachinko::{PublishError, Rank, RecordKey};
///
/// let error = PublishError::EqualRank { key: RecordKey::new("k1"), rank: Rank::new(7) };
/// assert!(error.to_string().starts_with("rank 7 equals the stored rank of k1;"));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum PublishError {
    /// The rank equals the stored record's, whatever its payload. No publish rule
    /// covers it, so the publish is rejected and changes nothing: the maintainer's
    /// decision, which closed the specification's question on an equal rank.
    ///
    /// ```
    /// use libpachinko::{PublishError, Rank, RecordKey};
    ///
    /// let error = PublishError::EqualRank { key: RecordKey::new("k"), rank: Rank::new(2) };
    /// assert_eq!(
    ///     error.to_string(),
    ///     "rank 2 equals the stored rank of k; a publish at the stored rank is rejected and changes nothing"
    /// );
    /// ```
    #[error(
        "rank {rank} equals the stored rank of {key}; a publish at the stored rank is \
        rejected and changes nothing"
    )]
    EqualRank {
        /// The record key published.
        key: RecordKey,
        /// The rank both the stored record and the publish carry.
        rank: Rank,
    },
}

/// A refused pull. Finding no pocket is not a refusal: that is
/// [`PullOutcome::NoPocketAvailable`](crate::PullOutcome::NoPocketAvailable). Nor
/// is a consumer id never sent before: a pull is accepted from an id the first
/// time it is sent (`ConsumerIdAcceptedOnFirstUse`).
///
/// ```
/// use libpachinko::{LeaseId, LeaseIdError, PullError};
///
/// let error = PullError::from(LeaseIdError::StillActive(LeaseId::from_u128(1)));
/// assert_eq!(
///     error.to_string(),
///     "no lease id for the claim: the lease-id source returned 00000000000000000000000000000001, which is still active"
/// );
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum PullError {
    /// A pull that claims a pocket found no lease id for it: the source is
    /// exhausted, or it returned an id that is still active. A pull within a lease
    /// and a pull that finds no pocket draw no id, so they never meet this.
    ///
    /// ```
    /// use libpachinko::{LeaseIdError, PullError};
    ///
    /// let error = PullError::from(LeaseIdError::Exhausted);
    /// assert_eq!(error, PullError::LeaseId(LeaseIdError::Exhausted));
    /// assert_eq!(
    ///     error.to_string(),
    ///     "no lease id for the claim: the lease-id source is exhausted: it has no id it has not given before"
    /// );
    /// ```
    #[error("no lease id for the claim: {0}")]
    LeaseId(#[from] LeaseIdError),
}

/// Why no lease id could be drawn for a claim: the refusal of a
/// [`LeaseIds`](crate::lease_ids::LeaseIds) source, or the queue's refusal of the id
/// it gave.
///
/// ```
/// use libpachinko::{LeaseId, LeaseIdError};
///
/// assert_eq!(
///     LeaseIdError::Exhausted.to_string(),
///     "the lease-id source is exhausted: it has no id it has not given before"
/// );
/// let repeated = LeaseIdError::StillActive(LeaseId::from_u128(1));
/// assert_eq!(
///     repeated.to_string(),
///     "the lease-id source returned 00000000000000000000000000000001, which is still active"
/// );
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum LeaseIdError {
    /// The source's refusal: it cannot give an id it has not given before.
    #[error("the lease-id source is exhausted: it has no id it has not given before")]
    Exhausted,
    /// The queue's refusal: the source broke its contract and returned an id that is
    /// still active. The queue never draws again for the same claim.
    #[error("the lease-id source returned {0}, which is still active")]
    StillActive(LeaseId),
}

/// A refused ack, nack, renew or release. The guards are checked in this order,
/// the order of the rules' `requires`, and a refused action changes nothing, the
/// lease's `expires_at` included. No guard asks whether the consumer id was sent
/// before: an action is judged by the lease it names.
///
/// ```
/// use libpachinko::{LeaseActionError, LeaseId};
///
/// let error = LeaseActionError::LeaseNotActive(LeaseId::from_u128(1));
/// assert_eq!(error.to_string(), "lease 00000000000000000000000000000001 is not active");
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum LeaseActionError {
    /// The lease is not in the active registry: it has ended, or never existed.
    /// An ended lease leaves the registry, so the two are one refusal.
    #[error("lease {0} is not active")]
    LeaseNotActive(LeaseId),
    /// The lease is active and another consumer's. The id that sent the action
    /// need not have been sent before: the lease it names decides.
    ///
    /// ```
    /// use libpachinko::{ConsumerId, LeaseActionError, PullOutcome};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{Config, Payload, PocketKey, Publication, Queue, Rank, RecordKey};
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// # let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Rank::new(1), Payload::default());
    /// # queue.publish(publication).unwrap();
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&ConsumerId::new("holder"), 1) else { panic!() };
    /// let error = queue.renew(&ConsumerId::new("another"), lease).unwrap_err();
    /// assert_eq!(error, LeaseActionError::LeaseNotYours(lease));
    /// assert_eq!(error.to_string(), "lease 00000000000000000000000000000001 is not this consumer's");
    /// ```
    #[error("lease {0} is not this consumer's")]
    LeaseNotYours(LeaseId),
    /// An ack or nack named a record key the lease's pocket does not hold.
    ///
    /// ```
    /// use libpachinko::{ConsumerId, LeaseActionError, PullOutcome, RecordKey};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{Config, Payload, PocketKey, Publication, Queue, Rank};
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// # let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Rank::new(1), Payload::default());
    /// # queue.publish(publication).unwrap();
    /// let holder = ConsumerId::new("holder");
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&holder, 1) else { panic!() };
    /// let error = queue.nack(&holder, lease, &RecordKey::new("other")).unwrap_err();
    /// assert_eq!(error, LeaseActionError::RecordNotHeld(RecordKey::new("other")));
    /// assert_eq!(error.to_string(), "record other is not held under this lease");
    /// ```
    #[error("record {0} is not held under this lease")]
    RecordNotHeld(RecordKey),
    /// An ack named a record already nacked under the lease, or a nack one already
    /// acked: the first mark stands. Checked after `RecordNotHeld`.
    ///
    /// ```
    /// use libpachinko::{LeaseActionError, RecordKey};
    ///
    /// let error = LeaseActionError::MarkConflict(RecordKey::new("k"));
    /// assert_eq!(error.to_string(), "record k is already marked the other way under this lease");
    /// ```
    #[error("record {0} is already marked the other way under this lease")]
    MarkConflict(RecordKey),
}

/// A configuration the config invariants exclude.
///
/// ```
/// use libpachinko::ConfigError;
///
/// assert_eq!(
///     ConfigError::MaxPullBatchZero.to_string(),
///     "max_pull_batch must be at least 1 (PullBatchPositive)"
/// );
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ConfigError {
    /// `ExpiryLimitPositive`: `max_consecutive_expiries` is 0.
    #[error("max_consecutive_expiries must be at least 1 (ExpiryLimitPositive)")]
    MaxConsecutiveExpiriesZero,
    /// `PullBatchPositive`: `max_pull_batch` is 0.
    #[error("max_pull_batch must be at least 1 (PullBatchPositive)")]
    MaxPullBatchZero,
}

#[cfg(test)]
mod tests {
    use super::{ConfigError, LeaseActionError, LeaseIdError, PublishError, PullError};
    use crate::ids::{LeaseId, Rank, RecordKey};

    #[test]
    fn every_variant_says_what_was_refused() {
        let cases = [
            (
                PullError::LeaseId(LeaseIdError::Exhausted).to_string(),
                "no lease id for the claim: the lease-id source is exhausted: \
                it has no id it has not given before",
            ),
            (
                PullError::LeaseId(LeaseIdError::StillActive(LeaseId::from_u128(0xab))).to_string(),
                "no lease id for the claim: the lease-id source returned \
                000000000000000000000000000000ab, which is still active",
            ),
            (
                LeaseActionError::LeaseNotYours(LeaseId::from_u128(0xab)).to_string(),
                "lease 000000000000000000000000000000ab is not this consumer's",
            ),
            (
                LeaseActionError::RecordNotHeld(RecordKey::new("k")).to_string(),
                "record k is not held under this lease",
            ),
            (
                LeaseActionError::MarkConflict(RecordKey::new("k")).to_string(),
                "record k is already marked the other way under this lease",
            ),
            (
                ConfigError::MaxConsecutiveExpiriesZero.to_string(),
                "max_consecutive_expiries must be at least 1 (ExpiryLimitPositive)",
            ),
        ];
        for (text, expected) in cases {
            assert_eq!(text, expected);
        }
        let equal = PublishError::EqualRank {
            key: RecordKey::new("k"),
            rank: Rank::new(2),
        };
        assert!(
            equal
                .to_string()
                .starts_with("rank 2 equals the stored rank of k;")
        );
    }
}
