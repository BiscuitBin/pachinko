//! The named refusals of `PublishRefusals` and `LeaseActionRefusals`. A refused message
//! changes nothing. `RankOutOfRange` has no variant: a rank is an `i64`, so one out of range
//! never becomes a message.

use std::fmt;

use uuid::Uuid;

use super::record::MAX_RECORD_NAME_BYTES;

#[derive(Clone, Debug, PartialEq, Eq, thiserror::Error)]
pub(crate) enum Refusal {
    #[error(
        "invalid record name (pocket {}, record {})",
        Quoted(pocket_key),
        Quoted(record_key)
    )]
    InvalidRecordName {
        pocket_key: String,
        record_key: String,
    },
    #[error(
        "rank {rank} equals the stored rank of record {} in pocket {}; a publish at the stored \
         rank is rejected and changes nothing",
        Quoted(record_key),
        Quoted(pocket_key)
    )]
    EqualRank {
        pocket_key: String,
        record_key: String,
        rank: i64,
    },
    #[error("lease {0} is not active")]
    LeaseNotActive(Uuid),
    #[error("lease {0} is not this consumer's")]
    LeaseNotYours(Uuid),
    #[error(
        "record {} in pocket {} is not held under this lease",
        Quoted(record_key),
        Quoted(pocket_key)
    )]
    RecordNotHeld {
        pocket_key: String,
        record_key: String,
    },
    #[error(
        "record {} in pocket {} is already marked the other way under this lease",
        Quoted(record_key),
        Quoted(pocket_key)
    )]
    MarkConflict {
        pocket_key: String,
        record_key: String,
    },
}

/// A submitted key in quotes. One longer than any valid key is cut and followed by its length,
/// so that a refusal never sends a huge key back.
struct Quoted<'a>(&'a str);

impl fmt::Display for Quoted<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let key = self.0;
        if key.len() <= MAX_RECORD_NAME_BYTES {
            return write!(f, "{key:?}");
        }
        let (start, _) = key.split_at(key.floor_char_boundary(MAX_RECORD_NAME_BYTES));
        write!(f, "{start:?}... ({} bytes)", key.len())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_refusal_quotes_each_key_apart_and_cuts_one_longer_than_any_valid_key() {
        let not_held = |pocket_key: &str, record_key: &str| {
            Refusal::RecordNotHeld {
                pocket_key: pocket_key.to_owned(),
                record_key: record_key.to_owned(),
            }
            .to_string()
        };
        assert_eq!(
            not_held("a/b", "c"),
            r#"record "c" in pocket "a/b" is not held under this lease"#
        );
        assert_eq!(
            not_held(&"é".repeat(513), "c"),
            format!(
                r#"record "c" in pocket "{}"... (1026 bytes) is not held under this lease"#,
                "é".repeat(512)
            )
        );
    }
}
