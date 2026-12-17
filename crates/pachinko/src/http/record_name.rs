//! Raw-URI parsing and strict percent-decoding for `PUT /records/{*name}`
//! (decision 0030).
//!
//! `axum`'s `Uri` extractor preserves the raw request path before `?` without
//! decoding percent escapes or collapsing dot segments. This module strips the
//! `/records/` prefix, splits on literal `/` keeping empty segments, strictly
//! decodes each segment once to UTF-8 while refusing `%2F`/`%2f`, malformed
//! `%` escapes and non-UTF-8 byte sequences, splits at the last literal `/`
//! into `(pocket_key, record_key)`, and checks the pair with
//! [`libpachinko::validate_record_name`].

use libpachinko::{MAX_RECORD_NAME_BYTES, PocketKey, RecordKey, validate_record_name};

use super::Refusal;

/// The value of one ASCII hexadecimal digit, or `None` for any other byte.
const fn hex_value(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        b'A'..=b'F' => Some(byte - b'A' + 10),
        _ => None,
    }
}

/// Decodes one `%XX` escape from `bytes`, refusing incomplete escapes, non-hex
/// digits and encoded `/` (`%2F`/`%2f`).
fn decode_percent(bytes: &mut std::str::Bytes<'_>) -> Result<u8, Refusal> {
    let hi = bytes.next().and_then(hex_value);
    let lo = bytes.next().and_then(hex_value);
    let (Some(hi), Some(lo)) = (hi, lo) else {
        return Err(Refusal::BadRequest(String::from(
            "malformed percent-encoding in record name",
        )));
    };
    let decoded = (hi << 4) | lo;
    if decoded == b'/' {
        return Err(Refusal::BadRequest(String::from(
            "percent-encoded '/' (%2F) is not allowed in record name",
        )));
    }
    Ok(decoded)
}

/// Strictly percent-decodes one literal `/`-separated path segment once to
/// UTF-8, leaving `+`, `;` and every unescaped byte untouched.
fn decode_segment(raw: &str) -> Result<String, Refusal> {
    let mut out = Vec::with_capacity(raw.len());
    let mut bytes = raw.bytes();
    while let Some(byte) = bytes.next() {
        if byte == b'%' {
            out.push(decode_percent(&mut bytes)?);
        } else {
            out.push(byte);
        }
    }
    String::from_utf8(out)
        .map_err(|_| Refusal::BadRequest(String::from("record name is not valid UTF-8")))
}

/// Formats a submitted pocket or record key for a service error message:
/// debug-quoted whole up to [`MAX_RECORD_NAME_BYTES`] (1,024 UTF-8 bytes,
/// covering every valid key), and otherwise cut at the greatest UTF-8 character
/// boundary at or below [`MAX_RECORD_NAME_BYTES`], debug-quoted and followed by
/// `... (<n> bytes)`.
///
/// Under Rust's `Debug` string escaping, each byte of a prefix expands to at
/// most 6 bytes (for ASCII control characters such as `U+007F`, formatted as
/// `\u{7f}`), so one quoted key is at most `6 * 1_024 + 2 + 32 = 6_178` bytes
/// in the message string (and at most `7 * 1_024 + 4 + 32 = 7_204` bytes once
/// JSON-escaped in an HTTP reply).
pub(super) struct BoundedKey<'a>(&'a str);

impl std::fmt::Display for BoundedKey<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        if self.0.len() <= MAX_RECORD_NAME_BYTES {
            return write!(f, "{:?}", self.0);
        }
        let cut = self.0.floor_char_boundary(MAX_RECORD_NAME_BYTES);
        match self.0.get(..cut) {
            Some(prefix) => write!(f, "{prefix:?}... ({} bytes)", self.0.len()),
            None => write!(f, "{:?}", self.0),
        }
    }
}

/// Wraps `key` so [`std::fmt::Display`] bounds it in a service error message.
pub(super) const fn bounded_key(key: &str) -> BoundedKey<'_> {
    BoundedKey(key)
}

/// Formats an invalid-record-name message for the service with bounded quoted
/// keys, matching `PublishError::InvalidRecordName`'s reason wording.
pub(super) fn invalid_record_name_message(pocket_key: &str, record_key: &str) -> String {
    let reason = match validate_record_name(pocket_key, record_key) {
        Ok(()) => String::from("does not satisfy the record-name rules"),
        Err(error) => error.to_string(),
    };
    format!(
        "invalid record name (pocket {}, record {}): {reason}",
        bounded_key(pocket_key),
        bounded_key(record_key),
    )
}

/// Parses and validates `raw_path` from `Uri::path()` on `PUT /records/{*name}`
/// (and `PUT /records/`), returning `(pocket_key, record_key)`.
pub(super) fn parse_put_record_name(raw_path: &str) -> Result<(PocketKey, RecordKey), Refusal> {
    let Some(tail) = raw_path.strip_prefix("/records/") else {
        return Err(Refusal::BadRequest(String::from(
            "missing record name: expected /records/{pocket_key}/{record_key}",
        )));
    };
    if tail.is_empty() {
        return Err(Refusal::BadRequest(String::from(
            "missing record name: expected /records/{pocket_key}/{record_key}",
        )));
    }
    let Some((raw_pocket, raw_record)) = tail.rsplit_once('/') else {
        decode_segment(tail)?;
        return Err(Refusal::BadRequest(String::from(
            "record name must carry both pocket_key and record_key separated by '/'",
        )));
    };
    let pocket_key = raw_pocket
        .split('/')
        .map(decode_segment)
        .collect::<Result<Vec<_>, _>>()?
        .join("/");
    let record_key = decode_segment(raw_record)?;
    if let Err(error) = validate_record_name(&pocket_key, &record_key) {
        return Err(Refusal::BadRequest(format!(
            "invalid record name (pocket {}, record {}): {error}",
            bounded_key(&pocket_key),
            bounded_key(&record_key),
        )));
    }
    Ok((PocketKey::new(pocket_key), RecordKey::new(record_key)))
}

#[cfg(test)]
mod tests {
    use libpachinko::{PocketKey, RecordKey};

    use super::{bounded_key, invalid_record_name_message, parse_put_record_name};

    #[test]
    fn valid_single_multi_segment_and_reserved_paths_parse() {
        let cases = [
            ("/records/a/k", "a", "k"),
            ("/records/a/b/c/k", "a/b/c", "k"),
            ("/records/a/k%252F", "a", "k%2F"),
            ("/records/a/k%25GG", "a", "k%GG"),
            ("/records/a+b/k+1", "a+b", "k+1"),
            ("/records/a;1/k;2", "a;1", "k;2"),
            ("/records/a%20b/k%3Fx%23y", "a b", "k?x#y"),
            (
                "/records/.hidden/..v1/.../r.pdf",
                ".hidden/..v1/...",
                "r.pdf",
            ),
            (
                "/records/my-bucket/2026/%C3%BCn%C3%AFcode%20%F0%9F%98%80/key%20%CE%B1%CE%B2%201",
                "my-bucket/2026/ünïcode 😀",
                "key αβ 1",
            ),
        ];
        for (path, pocket, record) in cases {
            assert_eq!(
                parse_put_record_name(path),
                Ok((PocketKey::new(pocket), RecordKey::new(record))),
                "{path}"
            );
        }
    }

    #[test]
    fn malformed_percent_non_utf8_encoded_slash_and_invalid_names_are_bad_request() {
        let too_long = format!("/records/{}/k", "p".repeat(1_023));
        let bad_paths = [
            "/records",
            "/records/",
            "/records/only",
            "/records//a/k",
            "/records/a//k",
            "/records/a/k/",
            "/records/a%2Fb/k",
            "/records/a%2fb/k",
            "/records/a/b%2Fc",
            "/records/a/b%2fc",
            "/records/a%2Fb",
            "/records/a/%",
            "/records/a/%2",
            "/records/a/%GG",
            "/records/a/%2G",
            "/records/a/%FF",
            "/records/a/%C0%AF",
            "/records/./k",
            "/records/../k",
            "/records/a/./k",
            "/records/a/../k",
            "/records/a/%2E/k",
            "/records/a/%2E%2E/k",
            "/records/a/%2E",
            "/records/a/%2E%2E",
            "/records/a/k%00",
            "/records/a/k%0D",
            "/records/a/k%0A",
            &too_long,
        ];
        for path in bad_paths {
            let err = parse_put_record_name(path).unwrap_err();
            assert_eq!(err.code(), "bad_request", "{path}: {err}");
        }
    }

    #[test]
    fn bounded_key_quotes_up_to_limit_verbatim_and_truncates_longer_keys_on_char_boundaries() {
        assert_eq!(bounded_key("").to_string(), r#""""#);
        assert_eq!(bounded_key("a/b").to_string(), r#""a/b""#);

        let exact_ascii = "x".repeat(1_024);
        assert_eq!(
            bounded_key(&exact_ascii).to_string(),
            format!("{exact_ascii:?}")
        );

        let exact_utf8 = "é".repeat(512); // 1,024 UTF-8 bytes
        assert_eq!(
            bounded_key(&exact_utf8).to_string(),
            format!("{exact_utf8:?}")
        );

        let over_ascii = "x".repeat(1_025);
        assert_eq!(
            bounded_key(&over_ascii).to_string(),
            format!("{:?}... (1025 bytes)", "x".repeat(1_024))
        );

        // Byte 1,024 falls inside the 256th 4-byte emoji (bytes 1,021..1,025), so
        // floor_char_boundary cuts at byte 1,021 (1 + 255 * 4).
        let mid_emoji = format!("x{}", "😀".repeat(256));
        assert_eq!(mid_emoji.len(), 1_025);
        assert_eq!(
            bounded_key(&mid_emoji).to_string(),
            format!("{:?}... (1025 bytes)", format!("x{}", "😀".repeat(255)))
        );

        // U+007F expands 6x under Debug (`\u{7f}`), so a 1,024-byte prefix quotes to
        // 6 * 1,024 + 2 = 6,146 bytes plus the byte-length suffix.
        let del_key = "\u{7f}".repeat(2_000);
        let del_quoted = bounded_key(&del_key).to_string();
        assert_eq!(
            del_quoted,
            format!("{:?}... (2000 bytes)", "\u{7f}".repeat(1_024))
        );
        assert_eq!(del_quoted.len(), 6 * 1_024 + 2 + "... (2000 bytes)".len());

        let huge = "z".repeat(100_000);
        let msg = invalid_record_name_message(&huge, "k");
        assert!(msg.len() < 1_200, "got {} bytes", msg.len());
        assert!(msg.contains("... (100000 bytes)"), "{msg}");
        assert_eq!(
            invalid_record_name_message("a", "k"),
            "invalid record name (pocket \"a\", record \"k\"): does not satisfy the record-name rules"
        );
    }
}
