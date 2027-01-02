//! Which pocket key and record key name a record (decision 0030).

use std::fmt;

/// The most bytes of a record name: both keys, and the `/` between them.
const MAX_BYTES: usize = 1_024;

/// Why a pocket key and a record key name no record. Its text names the first rule that they break.
///
/// ```
/// use libpachinko::{Board, Config, FakeClock, Payload, Refusal};
///
/// let mut board = Board::start(Config::default(), FakeClock::new())?;
/// let text = match board.publish("tenant//a", "k1", 1, Payload::new(Vec::new(), None)) {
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
/// The pocket key has one or more segments with `/` between them, and the record key is one more.
/// No segment is empty, `.` or `..`, or has a NUL, CR or LF in it. Both keys and the `/` between
/// them are at most 1,024 bytes of UTF-8. Nothing is normalised.
///
/// ```
/// use libpachinko::valid_record_name;
///
/// assert!(valid_record_name("tenant/a", "k1"));
/// assert!(!valid_record_name("tenant/a", "k/1"));
/// ```
#[must_use]
pub fn valid_record_name(pocket_key: &str, record_key: &str) -> bool {
    check_record_name(pocket_key, record_key).is_ok()
}

/// Finds the first rule that the two keys break, in the order of decision 0030.
pub(crate) fn check_record_name(
    pocket_key: &str,
    record_key: &str,
) -> Result<(), InvalidRecordName> {
    let invalid = |subject| move |fault| InvalidRecordName { subject, fault };
    check_pocket_key(pocket_key).map_err(invalid("pocket key"))?;
    check_record_key(record_key).map_err(invalid("record key"))?;
    check_length(pocket_key, record_key).map_err(invalid("record name"))
}

fn check_pocket_key(key: &str) -> Result<(), &'static str> {
    if key.is_empty() {
        return Err("is empty");
    }
    key.split('/').try_for_each(check_segment)
}

fn check_record_key(key: &str) -> Result<(), &'static str> {
    if key.is_empty() {
        return Err("is empty");
    }
    if key.contains('/') {
        return Err("has a '/'");
    }
    check_segment(key)
}

fn check_segment(segment: &str) -> Result<(), &'static str> {
    if segment.is_empty() {
        return Err("has an empty segment");
    }
    if segment.contains(['\0', '\r', '\n']) {
        return Err("has a NUL, CR or LF");
    }
    if matches!(segment, "." | "..") {
        return Err("has '.' or '..' as a segment");
    }
    Ok(())
}

const fn check_length(pocket_key: &str, record_key: &str) -> Result<(), &'static str> {
    if pocket_key.len() + 1 + record_key.len() > MAX_BYTES {
        return Err("is longer than 1,024 bytes");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{check_record_name, valid_record_name};

    /// The text for two keys that name no record, or `None` for two that do.
    fn fault(pocket_key: &str, record_key: &str) -> Option<String> {
        let fault = check_record_name(pocket_key, record_key).err();
        assert_eq!(fault.is_none(), valid_record_name(pocket_key, record_key));
        fault.map(|fault| fault.to_string())
    }

    #[test]
    fn each_rule_has_its_text() {
        for (pocket_key, record_key, text) in [
            ("", "k", "the pocket key is empty"),
            ("/a", "k", "the pocket key has an empty segment"),
            ("a/", "k", "the pocket key has an empty segment"),
            ("a//b", "k", "the pocket key has an empty segment"),
            ("a\0", "k", "the pocket key has a NUL, CR or LF"),
            ("a/b\r", "k", "the pocket key has a NUL, CR or LF"),
            ("\na", "k", "the pocket key has a NUL, CR or LF"),
            (".", "k", "the pocket key has '.' or '..' as a segment"),
            ("a/../b", "k", "the pocket key has '.' or '..' as a segment"),
            ("p", "", "the record key is empty"),
            ("p", "a/b", "the record key has a '/'"),
            ("p", "a\0", "the record key has a NUL, CR or LF"),
            ("p", "\r", "the record key has a NUL, CR or LF"),
            ("p", "\n", "the record key has a NUL, CR or LF"),
            ("p", ".", "the record key has '.' or '..' as a segment"),
            ("p", "..", "the record key has '.' or '..' as a segment"),
        ] {
            let keys = (pocket_key, record_key);
            assert_eq!(
                fault(pocket_key, record_key).as_deref(),
                Some(text),
                "{keys:?}"
            );
        }
    }

    #[test]
    fn the_first_rule_broken_is_the_one_named() {
        let long = "k".repeat(1_024);
        for (pocket_key, record_key, text) in [
            // Segments are judged left to right, and each one whole.
            ("a\n//", "", "the pocket key has a NUL, CR or LF"),
            ("//a\n", "", "the pocket key has an empty segment"),
            ("../a\n", "", "the pocket key has '.' or '..' as a segment"),
            // Then the record key, and then the length.
            ("p", "\n/", "the record key has a '/'"),
            (long.as_str(), "", "the record key is empty"),
            (
                long.as_str(),
                "k",
                "the record name is longer than 1,024 bytes",
            ),
        ] {
            assert_eq!(fault(pocket_key, record_key).as_deref(), Some(text));
        }
    }

    #[test]
    fn a_record_name_has_at_most_1024_bytes_of_utf_8() {
        // "é" has two bytes, and the "/" one: 2 * 510 + 1 + 3 = 1,024.
        let pocket_key = "é".repeat(510);
        assert_eq!(fault(&pocket_key, "abc"), None);
        let too_long = Some("the record name is longer than 1,024 bytes".to_owned());
        assert_eq!(fault(&pocket_key, "abcd"), too_long);
        assert_eq!(fault(&pocket_key, "éé"), too_long);
        // An "é" of three bytes, which is not made into one of two.
        assert_eq!(fault(&pocket_key, "e\u{301}"), None);
        assert_eq!(fault(&pocket_key, "ee\u{301}"), too_long);
    }
}
