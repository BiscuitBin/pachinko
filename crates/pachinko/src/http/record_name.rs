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

use libpachinko::{PocketKey, RecordKey, validate_record_name};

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
    let mut segments: Vec<String> = tail
        .split('/')
        .map(decode_segment)
        .collect::<Result<Vec<_>, _>>()?;
    let Some(record_key) = segments.pop() else {
        return Err(Refusal::BadRequest(String::from(
            "missing record name: expected /records/{pocket_key}/{record_key}",
        )));
    };
    if segments.is_empty() {
        return Err(Refusal::BadRequest(String::from(
            "record name must carry both pocket_key and record_key separated by '/'",
        )));
    }
    let pocket_key = segments.join("/");
    if let Err(error) = validate_record_name(&pocket_key, &record_key) {
        return Err(Refusal::BadRequest(format!(
            "invalid record name (pocket {pocket_key:?}, record {record_key:?}): {error}"
        )));
    }
    Ok((PocketKey::new(pocket_key), RecordKey::new(record_key)))
}

#[cfg(test)]
mod tests {
    use libpachinko::{PocketKey, RecordKey};

    use super::parse_put_record_name;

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
}
