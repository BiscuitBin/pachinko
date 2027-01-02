//! What a board answers to a publish.

use crate::record_name::InvalidRecordName;

/// What an accepted publish did.
///
/// ```
/// use libpachinko::PublishOutcome;
///
/// assert_ne!(PublishOutcome::Created, PublishOutcome::NewKey);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum PublishOutcome {
    /// It made the pocket, with this record in it.
    Created,
    /// It made the record, because the pocket had none of this key.
    NewKey,
    /// It raised the record: the version replaced a lower one.
    Superseded,
    /// Nothing. The version became a discard, because its rank was too low.
    Stale,
}

/// Why a board refused a publish. A refused publish changes nothing.
///
/// ```
/// use libpachinko::Refusal;
///
/// let text = Refusal::EqualRank.to_string();
/// assert_eq!(text, "the rank equals the highest one accepted for this key in this pocket");
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum Refusal {
    /// The two keys name no record. The value says why.
    #[error("{0}")]
    InvalidRecordName(InvalidRecordName),
    /// The rank equals the highest one accepted for this key in this pocket.
    #[error("the rank equals the highest one accepted for this key in this pocket")]
    EqualRank,
}
