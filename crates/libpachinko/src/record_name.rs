//! Which keys name a record (decision 0030).

use std::fmt;

/// The most bytes that both keys and the `/` between them have.
const MAX_BYTES: usize = 1_024;

/// Why two keys name no record. Its text is about the first rule that they break.
///
/// ```
/// use libpachinko::{Board, Config, FakeClock, Payload, Refusal};
///
/// let mut board = Board::start(Config::default(), FakeClock::new())?;
/// let text = match board.publish("tenant//a", "k1", 1, Payload::new(vec![], None)) {
///     Err(Refusal::InvalidRecordName(reason)) => reason.to_string(),
///     _ => String::new(),
/// };
/// assert_eq!(text, "the pocket key has an empty segment");
/// # Ok::<(), libpachinko::ConfigError>(())
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InvalidRecordName {
    subject: &'static str,
    fault: &'static str,
}

impl fmt::Display for InvalidRecordName {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "the {} {}", self.subject, self.fault)
    }
}

/// Returns whether a pocket key and a record key name a record.
///
/// A pocket key has one or more segments with `/` between them, and a record key is one segment. No
/// segment is empty, `.` or `..`, or has a NUL, CR or LF in it. Both keys and a `/` between them have
/// at most 1,024 bytes of UTF-8. Nothing is normalised.
///
/// ```
/// use libpachinko::valid_record_name;
///
/// assert!(valid_record_name("tenant/a", "k1"));
/// assert!(!valid_record_name("tenant", "a/k1"));
/// ```
#[must_use]
pub fn valid_record_name(pocket_key: &str, record_key: &str) -> bool {
    check(pocket_key, record_key).is_ok()
}

/// Checks the pocket key, then the record key, then the length of both.
pub(crate) fn check(pocket_key: &str, record_key: &str) -> Result<(), InvalidRecordName> {
    let has_slash = record_key.contains('/').then_some("has a '/'");
    let too_long = pocket_key.len() + 1 + record_key.len() > MAX_BYTES;
    let faults = [
        ("pocket key", fault_of_key(pocket_key)),
        ("record key", has_slash.or_else(|| fault_of_key(record_key))),
        (
            "record name",
            too_long.then_some("is longer than 1,024 bytes"),
        ),
    ];
    let first = faults
        .into_iter()
        .find_map(|(subject, fault)| Some((subject, fault?)));
    first.map_or(Ok(()), |(subject, fault)| {
        Err(InvalidRecordName { subject, fault })
    })
}

/// Finds the first fault in the segments of a key, from left to right.
fn fault_of_key(key: &str) -> Option<&'static str> {
    if key.is_empty() {
        return Some("is empty");
    }
    key.split('/').find_map(|segment| {
        if segment.is_empty() {
            Some("has an empty segment")
        } else if segment.contains(['\0', '\r', '\n']) {
            Some("has a NUL, CR or LF")
        } else if matches!(segment, "." | "..") {
            Some("has '.' or '..' as a segment")
        } else {
            None
        }
    })
}

#[cfg(test)]
mod tests {
    use super::{check, valid_record_name};

    /// The text about two keys, or an empty one if they name a record.
    fn text(pocket_key: &str, record_key: &str) -> String {
        let checked = check(pocket_key, record_key);
        assert_eq!(checked.is_ok(), valid_record_name(pocket_key, record_key));
        checked.map_or_else(|invalid| invalid.to_string(), |()| String::new())
    }

    #[test]
    fn a_text_is_about_the_first_rule_broken() {
        let long = "k".repeat(1_024);
        for (pocket_key, record_key, expected) in [
            // The pocket key, segment by segment.
            ("", "", "the pocket key is empty"),
            ("/a", "", "the pocket key has an empty segment"),
            ("a/", "", "the pocket key has an empty segment"),
            ("a//..", "", "the pocket key has an empty segment"),
            ("a\n//", "", "the pocket key has a NUL, CR or LF"),
            ("a\0/..", "", "the pocket key has a NUL, CR or LF"),
            ("a/\r", "", "the pocket key has a NUL, CR or LF"),
            (".", "", "the pocket key has '.' or '..' as a segment"),
            ("a/../\n", "", "the pocket key has '.' or '..' as a segment"),
            // Then the record key.
            (&long, "", "the record key is empty"),
            (&long, "/\n", "the record key has a '/'"),
            (&long, "a\0", "the record key has a NUL, CR or LF"),
            (&long, "\r", "the record key has a NUL, CR or LF"),
            (&long, "\n", "the record key has a NUL, CR or LF"),
            (&long, ".", "the record key has '.' or '..' as a segment"),
            (&long, "..", "the record key has '.' or '..' as a segment"),
            // Then the length.
            (&long, "k", "the record name is longer than 1,024 bytes"),
        ] {
            assert_eq!(text(pocket_key, record_key), expected, "{record_key:?}");
        }
    }

    #[test]
    fn the_length_is_counted_in_bytes_of_utf_8() {
        // 2 * 510 bytes, the "/", and the 3 that are left.
        let pocket_key = "\u{e9}".repeat(510);
        assert_eq!(text(&pocket_key, "abc"), "");
        // An "é" of three bytes, which is not made into one of two.
        assert_eq!(text(&pocket_key, "e\u{301}"), "");
        for record_key in ["abcd", "\u{e9}\u{e9}", "ee\u{301}"] {
            let too_long = "the record name is longer than 1,024 bytes";
            assert_eq!(text(&pocket_key, record_key), too_long);
        }
    }
}
