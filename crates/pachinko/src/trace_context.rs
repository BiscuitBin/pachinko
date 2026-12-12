//! Wire representation and W3C Trace Context validation for the T69 Option C
//! spike.
//!
//! Validates caller-supplied `traceparent` (version `00`, 55-character lowercase
//! hex, rejecting `ff` and all-zero `trace-id` / `parent-id`) and optional
//! `tracestate` (capped at 512 bytes and 32 unique W3C list-members) before a
//! publish reaches the owner task.

use std::collections::BTreeSet;

use libpachinko::TraceContext;
use serde::{Deserialize, Serialize};

/// Exact byte length of a W3C Trace Context version `00` `traceparent`.
const TRACEPARENT_LEN: usize = 55;
/// Maximum byte length of a stored `tracestate` value (W3C minimum propagation
/// length, Question 7 point 6).
const MAX_TRACESTATE_BYTES: usize = 512;
/// Maximum number of list-members in `tracestate` per W3C Trace Context.
const MAX_TRACESTATE_ENTRIES: usize = 32;

/// JSON wire shape for Option C `trace_context`.
///
/// `#[serde(deny_unknown_fields)]` rejects unknown fields (including `baggage`)
/// and duplicate keys with `400 bad_request`, and requires `traceparent` whenever
/// the `trace_context` object is present.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct TraceContextWire {
    pub(crate) traceparent: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) tracestate: Option<String>,
}

impl From<TraceContext> for TraceContextWire {
    fn from(value: TraceContext) -> Self {
        Self {
            traceparent: value.traceparent,
            tracestate: value.tracestate,
        }
    }
}

/// Validates a wire `TraceContextWire` against W3C Trace Context syntax and
/// Option C's byte bounds, converting it into `libpachinko`'s opaque value type.
pub(crate) fn validate(wire: TraceContextWire) -> Result<TraceContext, String> {
    validate_traceparent(&wire.traceparent)?;
    if let Some(ref tracestate) = wire.tracestate {
        validate_tracestate(tracestate)?;
    }
    Ok(TraceContext::new(wire.traceparent, wire.tracestate))
}

/// Validates an optional `TraceContextWire`.
pub(crate) fn validate_opt(wire: Option<TraceContextWire>) -> Result<Option<TraceContext>, String> {
    wire.map(validate).transpose()
}

const fn is_lower_hex(byte: u8) -> bool {
    matches!(byte, b'0'..=b'9' | b'a'..=b'f')
}

fn validate_traceparent(value: &str) -> Result<(), String> {
    let bytes = value.as_bytes();
    if bytes.len() != TRACEPARENT_LEN {
        return Err(format!(
            "traceparent must be {TRACEPARENT_LEN} lowercase ASCII characters (version 00)"
        ));
    }
    if bytes[2] != b'-' || bytes[35] != b'-' || bytes[52] != b'-' {
        return Err(String::from(
            "traceparent must use hyphen delimiters at positions 2, 35 and 52",
        ));
    }
    let version = &bytes[0..2];
    let trace_id = &bytes[3..35];
    let parent_id = &bytes[36..52];
    let trace_flags = &bytes[53..55];

    if !version.iter().copied().all(is_lower_hex)
        || !trace_id.iter().copied().all(is_lower_hex)
        || !parent_id.iter().copied().all(is_lower_hex)
        || !trace_flags.iter().copied().all(is_lower_hex)
    {
        return Err(String::from(
            "traceparent fields must be lowercase hexadecimal digits",
        ));
    }
    if version == b"ff" {
        return Err(String::from("traceparent version ff is forbidden"));
    }
    if version != b"00" {
        return Err(String::from(
            "only traceparent version 00 is accepted in this spike",
        ));
    }
    if trace_id.iter().all(|&b| b == b'0') {
        return Err(String::from("traceparent trace-id must not be all zeros"));
    }
    if parent_id.iter().all(|&b| b == b'0') {
        return Err(String::from("traceparent parent-id must not be all zeros"));
    }
    Ok(())
}

const fn is_key_tail(byte: u8) -> bool {
    matches!(
        byte,
        b'a'..=b'z' | b'0'..=b'9' | b'_' | b'-' | b'*' | b'/'
    )
}

fn validate_tracestate_key(key: &str) -> Result<(), String> {
    if key.is_empty() || key.len() > 256 {
        return Err(String::from(
            "tracestate key must be between 1 and 256 bytes",
        ));
    }
    if let Some((tenant, system)) = key.split_once('@') {
        if system.contains('@') {
            return Err(String::from("tracestate key may contain at most one '@'"));
        }
        let tenant_bytes = tenant.as_bytes();
        let system_bytes = system.as_bytes();
        if tenant_bytes.is_empty() || tenant_bytes.len() > 241 {
            return Err(String::from(
                "tracestate tenant id must be between 1 and 241 bytes",
            ));
        }
        if !matches!(tenant_bytes[0], b'a'..=b'z' | b'0'..=b'9')
            || !tenant_bytes[1..].iter().copied().all(is_key_tail)
        {
            return Err(String::from("tracestate tenant id has invalid characters"));
        }
        if system_bytes.is_empty() || system_bytes.len() > 14 {
            return Err(String::from(
                "tracestate system id must be between 1 and 14 bytes",
            ));
        }
        if !system_bytes[0].is_ascii_lowercase()
            || !system_bytes[1..].iter().copied().all(is_key_tail)
        {
            return Err(String::from("tracestate system id has invalid characters"));
        }
        return Ok(());
    }
    let bytes = key.as_bytes();
    if !bytes[0].is_ascii_lowercase() || !bytes[1..].iter().copied().all(is_key_tail) {
        return Err(String::from("tracestate key has invalid characters"));
    }
    Ok(())
}

fn validate_tracestate_value(value: &str) -> Result<(), String> {
    let bytes = value.as_bytes();
    if bytes.is_empty() || bytes.len() > 256 {
        return Err(String::from(
            "tracestate value must be between 1 and 256 bytes",
        ));
    }
    if bytes[bytes.len() - 1] == b' ' {
        return Err(String::from("tracestate value must not end with a space"));
    }
    if !bytes
        .iter()
        .copied()
        .all(|b| (0x20..=0x7E).contains(&b) && b != b',' && b != b'=')
    {
        return Err(String::from("tracestate value has invalid characters"));
    }
    Ok(())
}

fn validate_tracestate(value: &str) -> Result<(), String> {
    if value.len() > MAX_TRACESTATE_BYTES {
        return Err(format!(
            "tracestate is {} bytes, over the limit of {MAX_TRACESTATE_BYTES}",
            value.len()
        ));
    }
    // W3C counts every list-member, empty or whitespace-only ones included
    // (`list = list-member 0*31( OWS "," OWS list-member )`), and an empty
    // `tracestate` MUST be accepted.
    let members: Vec<&str> = value.split(',').collect();
    if members.len() > MAX_TRACESTATE_ENTRIES {
        return Err(format!(
            "tracestate has more than {MAX_TRACESTATE_ENTRIES} list-members"
        ));
    }
    let mut keys = BTreeSet::new();
    for raw_member in members {
        let member = raw_member.trim_matches([' ', '\t']);
        if member.is_empty() {
            continue;
        }
        let Some((key, val)) = member.split_once('=') else {
            return Err(String::from("tracestate entry must have key=value form"));
        };
        validate_tracestate_key(key)?;
        validate_tracestate_value(val)?;
        if !keys.insert(key) {
            return Err(format!("tracestate contains duplicate key {key:?}"));
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{TraceContextWire, validate};

    #[test]
    fn valid_traceparent_and_tracestate_pass() {
        let wire = TraceContextWire {
            traceparent: String::from("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"),
            tracestate: Some(String::from(
                "rojo=00f067aa0ba902b7,tenant@congo=t61rcWkgMzE",
            )),
        };
        let validated = validate(wire.clone()).unwrap();
        assert_eq!(validated.traceparent, wire.traceparent);
        assert_eq!(validated.tracestate, wire.tracestate);
    }

    #[test]
    fn invalid_traceparents_are_rejected() {
        for bad in [
            "00-00000000000000000000000000000000-00f067aa0ba902b7-01",
            "00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01",
            "ff-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
            "00-4BF92F3577B34DA6A3CE929D0E0E4736-00f067aa0ba902b7-01",
            "00-4bf92f35-00f067aa-01",
        ] {
            let wire = TraceContextWire {
                traceparent: String::from(bad),
                tracestate: None,
            };
            assert!(validate(wire).is_err(), "expected {bad:?} to fail");
        }
    }

    #[test]
    fn oversized_or_invalid_tracestate_is_rejected() {
        let valid_tp = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01";
        let too_long = format!("k={}", "a".repeat(511));
        let too_many_members = format!("k=v{}", ",".repeat(32));
        for bad_ts in [
            too_long.as_str(),
            too_many_members.as_str(),
            "Upper=1",
            "k=val,k=val2",
            "k=val\n",
            "noequals",
        ] {
            let wire = TraceContextWire {
                traceparent: String::from(valid_tp),
                tracestate: Some(String::from(bad_ts)),
            };
            assert!(validate(wire).is_err(), "expected {bad_ts:?} to fail");
        }
    }

    #[test]
    fn empty_and_empty_member_tracestate_pass() {
        let valid_tp = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01";
        for ok_ts in ["", "a=1,,b=2", " a=1 , b=2 "] {
            let wire = TraceContextWire {
                traceparent: String::from(valid_tp),
                tracestate: Some(String::from(ok_ts)),
            };
            assert!(validate(wire).is_ok(), "expected {ok_ts:?} to pass");
        }
    }
}
