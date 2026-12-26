//! What a publish carries: a record's name and one version of it.

use super::Refusal;

/// The longest `pocket_key + "/" + record_key`, in UTF-8 bytes (decision 0030).
pub(super) const MAX_RECORD_NAME_BYTES: usize = 1024;

/// A pocket key and a record key that satisfy the specification's `valid_record_name`, so a
/// publish that has one cannot be refused as `InvalidRecordName`.
#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct RecordName {
    pub(super) pocket_key: String,
    pub(super) record_key: String,
}

impl RecordName {
    pub(crate) fn new(pocket_key: String, record_key: String) -> Result<Self, Refusal> {
        if valid_record_name(&pocket_key, &record_key) {
            Ok(Self {
                pocket_key,
                record_key,
            })
        } else {
            Err(Refusal::InvalidRecordName {
                pocket_key,
                record_key,
            })
        }
    }
}

pub(super) fn valid_record_name(pocket_key: &str, record_key: &str) -> bool {
    pocket_key.split('/').all(valid_segment)
        && !record_key.contains('/')
        && valid_segment(record_key)
        && pocket_key.len() + "/".len() + record_key.len() <= MAX_RECORD_NAME_BYTES
}

fn valid_segment(segment: &str) -> bool {
    !matches!(segment, "" | "." | "..") && !segment.contains(['\0', '\r', '\n'])
}

/// One publish of a record key. The payload is opaque.
#[derive(Debug, PartialEq, Eq)]
pub(crate) struct Version {
    pub(crate) record_key: String,
    pub(crate) rank: i64,
    pub(crate) payload: Vec<u8>,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn valid_record_name_admits_the_grammar_and_normalises_nothing() {
        let longest = "p".repeat(MAX_RECORD_NAME_BYTES - 2);
        for (pocket_key, record_key) in [
            ("a", "k"),
            ("my-bucket/2026/ünï 😀", "receipt.v1.pdf"),
            (".hidden/..v1/...", ".k"),
            (" a\\b ", "x%2Fy"),
            (&longest, "k"),
        ] {
            assert!(
                valid_record_name(pocket_key, record_key),
                "{pocket_key:?} {record_key:?}"
            );
        }
    }

    #[test]
    fn valid_record_name_refuses_what_the_grammar_does() {
        let too_long = "p".repeat(MAX_RECORD_NAME_BYTES - 1);
        for (pocket_key, record_key) in [
            ("", "k"),
            ("a", ""),
            ("/a", "k"),
            ("a/", "k"),
            ("a//b", "k"),
            ("a", "b/c"),
            (".", "k"),
            ("a/../b", "k"),
            ("a", "."),
            ("a", ".."),
            ("a\0", "k"),
            ("a", "k\r"),
            ("a", "k\n"),
            (&too_long, "k"),
        ] {
            assert_eq!(
                RecordName::new(pocket_key.to_owned(), record_key.to_owned()),
                Err(Refusal::InvalidRecordName {
                    pocket_key: pocket_key.to_owned(),
                    record_key: record_key.to_owned()
                })
            );
        }
    }
}
