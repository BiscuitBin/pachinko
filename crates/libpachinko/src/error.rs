//! Why an operation was refused: one `thiserror` enum per operation, one variant per
//! refusal (invariant 10).

use crate::ids::{LeaseId, Rank, RecordKey};
use crate::timestamp::Timestamp;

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

/// A failed pull. `Pull` has no named refusal in the contract (decision 0025):
/// finding no pocket is [`PullOutcome::NoPocketAvailable`](crate::PullOutcome::NoPocketAvailable),
/// and a consumer id never sent before is accepted on first use
/// (`ConsumerIdAcceptedOnFirstUse`). Every variant here reports a defect of the
/// deployment or lease-id source, never a caller refusal.
///
/// ```
/// use libpachinko::{LeaseId, LeaseIdError, PullError};
///
/// let id = LeaseId::from_u128(0x017f_22e2_79b0_7cc3_98c4_dc0c_0c07_398f);
/// let error = PullError::from(LeaseIdError::NotAboveLast { given: id, last: id });
/// assert_eq!(
///     error.to_string(),
///     "no lease id for the claim: the lease-id source returned \
///     017f22e2-79b0-7cc3-98c4-dc0c0c07398f, which is not above the last granted id \
///     017f22e2-79b0-7cc3-98c4-dc0c0c07398f"
/// );
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum PullError {
    /// A pull that claims a pocket could not obtain a valid rising version 7 UUID
    /// for it: the source is exhausted, the claim's timestamp does not fit 48 bits,
    /// or the source broke its contract and returned an id not above the last or
    /// not a version 7 UUID. This is a defect, not a contract refusal. A pull
    /// within a lease and a pull that finds no pocket draw no id, so they never
    /// meet this.
    ///
    /// ```
    /// use libpachinko::{LeaseIdError, PullError};
    ///
    /// let error = PullError::from(LeaseIdError::Exhausted);
    /// assert_eq!(error, PullError::LeaseId(LeaseIdError::Exhausted));
    /// assert_eq!(
    ///     error.to_string(),
    ///     "no lease id for the claim: the lease-id source is exhausted: no version 7 UUID exists above the last lease id"
    /// );
    /// ```
    #[error("no lease id for the claim: {0}")]
    LeaseId(#[from] LeaseIdError),
}

/// Why no lease id could be granted for a claim: a boundary failure of a
/// [`LeaseIds`](crate::lease_ids::LeaseIds) source, or a contract violation caught
/// by [`Queue`](crate::Queue). Every variant reports a defect of the deployment or
/// source, never a named refusal of `Pull`.
///
/// ```
/// use libpachinko::{LeaseId, LeaseIdError, Timestamp};
///
/// assert_eq!(
///     LeaseIdError::Exhausted.to_string(),
///     "the lease-id source is exhausted: no version 7 UUID exists above the last lease id"
/// );
/// let out_of_range = LeaseIdError::TimestampOutOfRange(Timestamp::from_millis(1 << 48));
/// assert!(out_of_range.to_string().contains("48-bit"));
/// let bad = LeaseId::from_u128(0x0123_4567_89ab_4def_8123_4567_89ab_cdef);
/// assert_eq!(
///     LeaseIdError::NotUuidV7(bad).to_string(),
///     "the lease-id source returned 01234567-89ab-4def-8123-456789abcdef, which is not a version 7 UUID"
/// );
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum LeaseIdError {
    /// No version 7 UUID exists strictly above the last lease id granted.
    #[error("the lease-id source is exhausted: no version 7 UUID exists above the last lease id")]
    Exhausted,
    /// The claim's held time `at` (`max(clock.now(), queue.latest)`) is `2^48`
    /// milliseconds or more and does not fit a version 7 UUID's 48-bit
    /// Unix-epoch millisecond timestamp.
    #[error(
        "claim timestamp {} ms does not fit a version 7 UUID's 48-bit millisecond field",
        .0.as_millis()
    )]
    TimestampOutOfRange(Timestamp),
    /// The queue's check: the source broke its contract and returned an id at or
    /// below the last id granted (`requires: lease_id > queue.last_lease_id`). The
    /// queue never draws again for the same claim.
    #[error("the lease-id source returned {given}, which is not above the last granted id {last}")]
    NotAboveLast {
        /// The id the source returned.
        given: LeaseId,
        /// The last id granted by this queue (0 before the first claim).
        last: LeaseId,
    },
    /// The queue's check: the source broke its contract and returned an id whose
    /// `ver` (`0b0111`) or `var` (`0b10`) bits are not a version 7 UUID's.
    #[error("the lease-id source returned {0}, which is not a version 7 UUID")]
    NotUuidV7(LeaseId),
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
/// assert_eq!(error.to_string(), "lease 00000000-0000-0000-0000-000000000001 is not active");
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
    /// assert_eq!(error.to_string(), format!("lease {lease} is not this consumer's"));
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
    use crate::timestamp::Timestamp;

    #[test]
    fn every_variant_says_what_was_refused() {
        let ab = LeaseId::from_u128(0xab);
        let cases = [
            (
                PullError::LeaseId(LeaseIdError::Exhausted).to_string(),
                "no lease id for the claim: the lease-id source is exhausted: \
                no version 7 UUID exists above the last lease id",
            ),
            (
                PullError::LeaseId(LeaseIdError::TimestampOutOfRange(Timestamp::from_millis(
                    1 << 48,
                )))
                .to_string(),
                "no lease id for the claim: claim timestamp 281474976710656 ms does not fit a \
                version 7 UUID's 48-bit millisecond field",
            ),
            (
                PullError::LeaseId(LeaseIdError::NotAboveLast {
                    given: ab,
                    last: ab,
                })
                .to_string(),
                "no lease id for the claim: the lease-id source returned \
                00000000-0000-0000-0000-0000000000ab, which is not above the last granted id \
                00000000-0000-0000-0000-0000000000ab",
            ),
            (
                PullError::LeaseId(LeaseIdError::NotUuidV7(ab)).to_string(),
                "no lease id for the claim: the lease-id source returned \
                00000000-0000-0000-0000-0000000000ab, which is not a version 7 UUID",
            ),
            (
                LeaseActionError::LeaseNotYours(ab).to_string(),
                "lease 00000000-0000-0000-0000-0000000000ab is not this consumer's",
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
