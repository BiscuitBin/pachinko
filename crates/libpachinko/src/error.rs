//! Why an operation was refused: one `thiserror` enum per operation, one variant per
//! refusal (invariant 10).

use std::fmt;

use crate::ids::{LeaseId, PocketKey, Rank, RecordKey, validate_record_name};
use crate::timestamp::Timestamp;

/// Describes why `(pocket_key, record_key)` fails `validate_record_name`, for
/// `PublishError::InvalidRecordName`'s `Display` output.
fn invalid_name_reason(pocket_key: &PocketKey, record_key: &RecordKey) -> String {
    match validate_record_name(pocket_key.as_str(), record_key.as_str()) {
        Ok(()) => String::from("does not satisfy the record-name rules"),
        Err(error) => error.to_string(),
    }
}

/// A refused publish. A refused publish changes nothing.
///
/// ```
/// use libpachinko::{PocketKey, PublishError, Rank, RecordKey};
///
/// let error = PublishError::EqualRank {
///     pocket_key: PocketKey::new("pk"),
///     key: RecordKey::new("k1"),
///     rank: Rank::new(7),
/// };
/// assert!(
///     error
///         .to_string()
///         .starts_with("rank 7 equals the stored rank of record \"k1\" in pocket \"pk\";")
/// );
/// ```
#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum PublishError {
    /// The `(pocket_key, record_key)` pair breaks `valid_record_name`
    /// (`PublishRefusals` on `Publishing`, decision 0030). Checked after
    /// `RankOutOfRange` and before `EqualRank`, without reading the clock;
    /// nothing changes.
    ///
    /// ```
    /// use libpachinko::{PocketKey, PublishError, RecordKey};
    ///
    /// let error = PublishError::InvalidRecordName {
    ///     pocket_key: PocketKey::new("a"),
    ///     record_key: RecordKey::new("b/c"),
    /// };
    /// assert_eq!(
    ///     error.to_string(),
    ///     "invalid record name (pocket \"a\", record \"b/c\"): record key must not contain '/'"
    /// );
    /// ```
    #[error(
        "invalid record name (pocket {:?}, record {:?}): {}",
        pocket_key.as_str(),
        record_key.as_str(),
        invalid_name_reason(pocket_key, record_key)
    )]
    InvalidRecordName {
        /// The pocket key published.
        pocket_key: PocketKey,
        /// The record key published.
        record_key: RecordKey,
    },
    /// The rank equals the stored record's, whatever its payload (`PublishRefusals`
    /// on `Publishing`). No publish rule covers it, so the publish is refused and
    /// changes nothing.
    ///
    /// ```
    /// use libpachinko::{PocketKey, PublishError, Rank, RecordKey};
    ///
    /// let error = PublishError::EqualRank {
    ///     pocket_key: PocketKey::new("pk"),
    ///     key: RecordKey::new("k"),
    ///     rank: Rank::new(2),
    /// };
    /// assert_eq!(
    ///     error.to_string(),
    ///     "rank 2 equals the stored rank of record \"k\" in pocket \"pk\"; a publish at the stored rank is rejected and changes nothing"
    /// );
    /// ```
    #[error(
        "rank {rank} equals the stored rank of record {:?} in pocket {:?}; a publish at the \
        stored rank is rejected and changes nothing",
        key.as_str(),
        pocket_key.as_str()
    )]
    EqualRank {
        /// The pocket key published.
        pocket_key: PocketKey,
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
/// the `LeaseActionRefusals` order (decision 0025), and a refused action changes
/// nothing, the lease's `expires_at` included. No guard asks whether the consumer
/// id was sent before: an action is judged by the lease it names.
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
    /// # use libpachinko::{Config, Payload, PocketKey, Publication, Queue, Rank, RecordKey, Version};
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// # let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), None));
    /// # queue.publish(publication).unwrap();
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&ConsumerId::new("holder"), 1) else { panic!() };
    /// let error = queue.renew(&ConsumerId::new("another"), lease).unwrap_err();
    /// assert_eq!(error, LeaseActionError::LeaseNotYours(lease));
    /// assert_eq!(error.to_string(), format!("lease {lease} is not this consumer's"));
    /// ```
    #[error("lease {0} is not this consumer's")]
    LeaseNotYours(LeaseId),
    /// An ack or nack named a `(pocket_key, record_key)` pair the lease does not
    /// hold: either `pocket_key` is not the lease's pocket, or the lease does not
    /// hold `record_key` in that pocket.
    ///
    /// ```
    /// use libpachinko::{ConsumerId, LeaseActionError, PocketKey, PullOutcome, RecordKey};
    /// # use libpachinko::{clock::FakeClock, lease_ids::CountingLeaseIds, records::MemoryRecords};
    /// # use libpachinko::{Config, Payload, Publication, Queue, Rank, Version};
    /// # let (clock, ids) = (FakeClock::default(), CountingLeaseIds::default());
    /// # let mut queue: Queue<MemoryRecords, _, _> = Queue::new(Config::default(), clock, ids).unwrap();
    /// # let publication = Publication::new(PocketKey::new("pk"), RecordKey::new("rk"), Version::new(Rank::new(1), Payload::default(), None));
    /// # queue.publish(publication).unwrap();
    /// let holder = ConsumerId::new("holder");
    /// let Ok(PullOutcome::Batch { lease, .. }) = queue.pull(&holder, 1) else { panic!() };
    /// let pk = PocketKey::new("pk");
    /// let other = RecordKey::new("other");
    /// let error = queue.nack(&holder, lease, &pk, &other).unwrap_err();
    /// assert_eq!(error, LeaseActionError::RecordNotHeld { pocket_key: pk, record_key: other });
    /// assert_eq!(error.to_string(), "record \"other\" in pocket \"pk\" is not held under this lease");
    /// ```
    #[error(
        "record {:?} in pocket {:?} is not held under this lease",
        record_key.as_str(),
        pocket_key.as_str()
    )]
    RecordNotHeld {
        /// The submitted pocket key.
        pocket_key: PocketKey,
        /// The submitted record key.
        record_key: RecordKey,
    },
    /// An ack named a held record already nacked under the lease, or a nack one
    /// already acked: the first mark stands. Checked after `RecordNotHeld`.
    ///
    /// ```
    /// use libpachinko::{LeaseActionError, PocketKey, RecordKey};
    ///
    /// let error = LeaseActionError::MarkConflict {
    ///     pocket_key: PocketKey::new("pk"),
    ///     record_key: RecordKey::new("k"),
    /// };
    /// assert_eq!(
    ///     error.to_string(),
    ///     "record \"k\" in pocket \"pk\" is already marked the other way under this lease"
    /// );
    /// ```
    #[error(
        "record {:?} in pocket {:?} is already marked the other way under this lease",
        record_key.as_str(),
        pocket_key.as_str()
    )]
    MarkConflict {
        /// The pocket key holding the record.
        pocket_key: PocketKey,
        /// The record key already marked the other way.
        record_key: RecordKey,
    },
}

/// A configuration bound `StartDeployment` requires, in the order
/// `docs/specs/pachinko.allium` declares them.
///
/// ```
/// use libpachinko::ConfigBound;
///
/// assert_eq!(ConfigBound::ExpiryLimitPositive.to_string(), "ExpiryLimitPositive");
/// assert_eq!(ConfigBound::PullBatchPositive.to_string(), "PullBatchPositive");
/// assert_eq!(ConfigBound::LeaseTtlNonNegative.to_string(), "LeaseTtlNonNegative");
/// assert_eq!(ConfigBound::SupersededTtlNonNegative.to_string(), "SupersededTtlNonNegative");
/// assert_eq!(ConfigBound::DeadLetterTtlNonNegative.to_string(), "DeadLetterTtlNonNegative");
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum ConfigBound {
    /// `ExpiryLimitPositive`: `max_consecutive_expiries >= 1`.
    ExpiryLimitPositive,
    /// `PullBatchPositive`: `max_pull_batch >= 1`.
    PullBatchPositive,
    /// `LeaseTtlNonNegative`: `lease_ttl >= 0.seconds`.
    LeaseTtlNonNegative,
    /// `SupersededTtlNonNegative`: `superseded_ttl >= 0.seconds`.
    SupersededTtlNonNegative,
    /// `DeadLetterTtlNonNegative`: `dead_letter_ttl >= 0.seconds`.
    DeadLetterTtlNonNegative,
}

impl fmt::Display for ConfigBound {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let name = match self {
            Self::ExpiryLimitPositive => "ExpiryLimitPositive",
            Self::PullBatchPositive => "PullBatchPositive",
            Self::LeaseTtlNonNegative => "LeaseTtlNonNegative",
            Self::SupersededTtlNonNegative => "SupersededTtlNonNegative",
            Self::DeadLetterTtlNonNegative => "DeadLetterTtlNonNegative",
        };
        f.write_str(name)
    }
}

/// The configuration bounds a refused start broke, in the order
/// `docs/specs/pachinko.allium` declares them.
///
/// Always non-empty; constructed only by a failed configuration check
/// ([`Config::check`](crate::Config::check) or
/// [`ConfigBuilder::build`](crate::ConfigBuilder::build)).
///
/// ```
/// use libpachinko::{Config, ConfigBound, ConfigError};
///
/// let mut config = Config::default();
/// config.max_consecutive_expiries = 0;
/// config.max_pull_batch = 0;
/// let ConfigError::ConfigRefused(violations) = config.check().unwrap_err() else {
///     panic!();
/// };
/// assert_eq!(
///     violations.bounds(),
///     &[ConfigBound::ExpiryLimitPositive, ConfigBound::PullBatchPositive]
/// );
/// assert_eq!(violations.to_string(), "ExpiryLimitPositive, PullBatchPositive");
/// ```
#[derive(Clone, Copy, PartialEq, Eq)]
#[non_exhaustive]
pub struct ConfigViolations {
    slots: [ConfigBound; 5],
    len: usize,
}

impl ConfigViolations {
    /// Builds an opaque violation report from fixed-slot storage. Callers in
    /// `crate::config` populate `slots[..len]` in declared order with
    /// `1 <= len <= 5` and leave `slots[len..]` at `ConfigBound::ExpiryLimitPositive`.
    pub(crate) const fn new(slots: [ConfigBound; 5], len: usize) -> Self {
        Self { slots, len }
    }

    /// Every broken bound, in the order `docs/specs/pachinko.allium` declares them.
    ///
    /// ```
    /// use libpachinko::{Config, ConfigBound, ConfigError};
    ///
    /// let mut config = Config::default();
    /// config.max_pull_batch = 0;
    /// let ConfigError::ConfigRefused(violations) = config.check().unwrap_err() else {
    ///     panic!();
    /// };
    /// assert_eq!(violations.bounds(), &[ConfigBound::PullBatchPositive]);
    /// ```
    #[must_use]
    pub const fn bounds(&self) -> &[ConfigBound] {
        self.slots.split_at(self.len).0
    }
}

impl fmt::Debug for ConfigViolations {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_tuple("ConfigViolations")
            .field(&self.bounds())
            .finish()
    }
}

impl fmt::Display for ConfigViolations {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        for (index, bound) in self.bounds().iter().enumerate() {
            if index > 0 {
                f.write_str(", ")?;
            }
            write!(f, "{bound}")?;
        }
        Ok(())
    }
}

/// A configuration `StartDeployment` refuses (`ConfigRefused`): no
/// [`Queue`](crate::Queue) is created, and every broken bound is named in the
/// order `docs/specs/pachinko.allium` declares them.
///
/// ```
/// use libpachinko::{Config, ConfigBound, ConfigError};
///
/// let mut config = Config::default();
/// config.max_pull_batch = 0;
/// let error = config.check().unwrap_err();
/// assert_eq!(error.to_string(), "the config breaks PullBatchPositive");
/// let ConfigError::ConfigRefused(violations) = error else { panic!() };
/// assert_eq!(violations.bounds(), &[ConfigBound::PullBatchPositive]);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ConfigError {
    /// `StartDeployment` refused the configuration (`ConfigRefused`): the
    /// payload lists every bound the configuration broke, in declared order.
    #[error("the config breaks {0}")]
    ConfigRefused(ConfigViolations),
}

#[cfg(test)]
mod tests {
    use std::fmt::Debug;

    use super::{
        ConfigBound, ConfigError, ConfigViolations, LeaseActionError, LeaseIdError, PublishError,
        PullError,
    };
    use crate::ids::{LeaseId, PocketKey, Rank, RecordKey};
    use crate::timestamp::Timestamp;

    fn assert_invariant_3_copy<T: Clone + Copy + Debug + Send + Sync + 'static>() {}

    #[test]
    fn every_pull_and_lease_id_variant_says_what_was_refused() {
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
        ];
        for (text, expected) in cases {
            assert_eq!(text, expected);
        }
    }

    #[test]
    fn every_publish_and_lease_action_variant_says_what_was_refused() {
        let ab = LeaseId::from_u128(0xab);
        let cases = [
            (
                LeaseActionError::LeaseNotYours(ab).to_string(),
                "lease 00000000-0000-0000-0000-0000000000ab is not this consumer's",
            ),
            (
                LeaseActionError::RecordNotHeld {
                    pocket_key: PocketKey::new("pk"),
                    record_key: RecordKey::new("k"),
                }
                .to_string(),
                "record \"k\" in pocket \"pk\" is not held under this lease",
            ),
            (
                LeaseActionError::MarkConflict {
                    pocket_key: PocketKey::new("pk"),
                    record_key: RecordKey::new("k"),
                }
                .to_string(),
                "record \"k\" in pocket \"pk\" is already marked the other way under this lease",
            ),
            (
                PublishError::InvalidRecordName {
                    pocket_key: PocketKey::new("a"),
                    record_key: RecordKey::new("b/c"),
                }
                .to_string(),
                "invalid record name (pocket \"a\", record \"b/c\"): record key must not contain '/'",
            ),
            (
                PublishError::InvalidRecordName {
                    pocket_key: PocketKey::new("a"),
                    record_key: RecordKey::new("k"),
                }
                .to_string(),
                "invalid record name (pocket \"a\", record \"k\"): does not satisfy the record-name rules",
            ),
        ];
        for (text, expected) in cases {
            assert_eq!(text, expected);
        }
        let equal = PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("k"),
            rank: Rank::new(2),
        };
        assert!(
            equal
                .to_string()
                .starts_with("rank 2 equals the stored rank of record \"k\" in pocket \"pk\";")
        );
    }

    #[test]
    fn two_key_refusals_quote_keys_separately_without_joining_with_slash() {
        let invalid_ab_c = PublishError::InvalidRecordName {
            pocket_key: PocketKey::new("a/b"),
            record_key: RecordKey::new("c"),
        };
        let invalid_a_bc = PublishError::InvalidRecordName {
            pocket_key: PocketKey::new("a"),
            record_key: RecordKey::new("b/c"),
        };
        assert_ne!(invalid_ab_c.to_string(), invalid_a_bc.to_string());

        let not_held_ab_c = LeaseActionError::RecordNotHeld {
            pocket_key: PocketKey::new("a/b"),
            record_key: RecordKey::new("c"),
        };
        let not_held_a_bc = LeaseActionError::RecordNotHeld {
            pocket_key: PocketKey::new("a"),
            record_key: RecordKey::new("b/c"),
        };
        assert_ne!(not_held_ab_c.to_string(), not_held_a_bc.to_string());

        let conflict_ab_c = LeaseActionError::MarkConflict {
            pocket_key: PocketKey::new("a/b"),
            record_key: RecordKey::new("c"),
        };
        let conflict_a_bc = LeaseActionError::MarkConflict {
            pocket_key: PocketKey::new("a"),
            record_key: RecordKey::new("b/c"),
        };
        assert_ne!(conflict_ab_c.to_string(), conflict_a_bc.to_string());

        let equal_ab_c = PublishError::EqualRank {
            pocket_key: PocketKey::new("a/b"),
            key: RecordKey::new("c"),
            rank: Rank::new(1),
        };
        let equal_a_bc = PublishError::EqualRank {
            pocket_key: PocketKey::new("a"),
            key: RecordKey::new("b/c"),
            rank: Rank::new(1),
        };
        assert_ne!(equal_ab_c.to_string(), equal_a_bc.to_string());
    }

    #[test]
    fn config_refused_formats_bounds_and_debug() {
        assert_invariant_3_copy::<ConfigBound>();
        assert_invariant_3_copy::<ConfigViolations>();
        assert_invariant_3_copy::<ConfigError>();

        let violations = ConfigViolations::new(
            [
                ConfigBound::ExpiryLimitPositive,
                ConfigBound::PullBatchPositive,
                ConfigBound::LeaseTtlNonNegative,
                ConfigBound::SupersededTtlNonNegative,
                ConfigBound::DeadLetterTtlNonNegative,
            ],
            5,
        );
        let all_five = ConfigError::ConfigRefused(violations);
        assert_eq!(
            all_five.to_string(),
            "the config breaks ExpiryLimitPositive, PullBatchPositive, \
            LeaseTtlNonNegative, SupersededTtlNonNegative, DeadLetterTtlNonNegative"
        );
        assert_eq!(
            format!("{violations:?}"),
            "ConfigViolations([ExpiryLimitPositive, PullBatchPositive, \
            LeaseTtlNonNegative, SupersededTtlNonNegative, DeadLetterTtlNonNegative])"
        );
        let one = ConfigViolations::new([ConfigBound::ExpiryLimitPositive; 5], 1);
        assert_eq!(one.to_string(), "ExpiryLimitPositive");
        assert_eq!(
            format!("{one:?}"),
            "ConfigViolations([ExpiryLimitPositive])"
        );
    }
}
