//! Wire decoding and encoding of optional per-version `trace_context` objects
//! (decision 0033).
//!
//! [`WireTraceContext`] decodes only the JSON shape (required string
//! `traceparent`, optional non-null string `tracestate`, no unknown or duplicate
//! keys, and via [`JsonObject`] a JSON object rather than an array or scalar).
//! Decoded-byte length and ASCII bounds are checked in [`parse`] after payload
//! decoding and `--max-payload-bytes`, so bounds errors never pre-empt 413
//! `payload_too_large`.

use libpachinko::{TraceContext, TraceContextError};
use serde::{Deserialize, Deserializer, Serialize};

use super::JsonObject;

/// The wire shape of `trace_context` on `PUT /records/{*name}` and each row of
/// `POST /records`.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct WireTraceContext {
    traceparent: String,
    #[serde(default, deserialize_with = "deserialize_non_null_string")]
    tracestate: Option<String>,
}

/// Deserializes a present `tracestate` field as a JSON string, rejecting `null`
/// while leaving an omitted field to `#[serde(default)]` (`None`).
fn deserialize_non_null_string<'de, D>(deserializer: D) -> Result<Option<String>, D::Error>
where
    D: Deserializer<'de>,
{
    String::deserialize(deserializer).map(Some)
}

/// Validates a decoded wire `trace_context` against `libpachinko`'s byte and
/// ASCII bounds, returning `Ok(None)` when absent or `null`.
pub(super) fn parse(
    wire: Option<JsonObject<WireTraceContext>>,
) -> Result<Option<TraceContext>, TraceContextError> {
    wire.map(|JsonObject(ctx)| TraceContext::new(ctx.traceparent, ctx.tracestate))
        .transpose()
}

/// The wire representation of a stored `trace_context` on pull and lease-read
/// replies. Absent `tracestate` is omitted, never `null`, so a returned object
/// can be published again unchanged.
#[derive(Debug, Serialize)]
pub(super) struct TraceContextReply {
    traceparent: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    tracestate: Option<String>,
}

impl From<TraceContext> for TraceContextReply {
    fn from(context: TraceContext) -> Self {
        let (traceparent, tracestate) = context.into_parts();
        Self {
            traceparent,
            tracestate,
        }
    }
}

#[cfg(test)]
mod tests {
    use libpachinko::TraceContextError;
    use serde::Deserialize;

    use super::{JsonObject, TraceContextReply, WireTraceContext, parse};

    #[derive(Debug, Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Holder {
        #[serde(default)]
        trace_context: Option<JsonObject<WireTraceContext>>,
    }

    #[test]
    fn decodes_absent_null_and_object_shapes_without_running_bounds() {
        let absent: Holder = serde_json::from_str("{}").unwrap();
        assert_eq!(parse(absent.trace_context), Ok(None));

        let null_ctx: Holder = serde_json::from_str(r#"{"trace_context": null}"#).unwrap();
        assert_eq!(parse(null_ctx.trace_context), Ok(None));

        // Out-of-bounds strings must deserialize cleanly and fail only in `parse`.
        let empty_tp: Holder =
            serde_json::from_str(r#"{"trace_context": {"traceparent": ""}}"#).unwrap();
        assert_eq!(
            parse(empty_tp.trace_context),
            Err(TraceContextError::EmptyTraceparent)
        );

        let with_empty_state: Holder =
            serde_json::from_str(r#"{"trace_context": {"traceparent": "ok", "tracestate": ""}}"#)
                .unwrap();
        let parsed = parse(with_empty_state.trace_context).unwrap().unwrap();
        assert_eq!(
            (parsed.traceparent(), parsed.tracestate()),
            ("ok", Some(""))
        );
    }

    #[test]
    fn rejects_non_objects_null_tracestate_missing_unknown_and_duplicate_keys() {
        let bad_cases = [
            r#"{"trace_context": []}"#,
            r#"{"trace_context": ["tp"]}"#,
            r#"{"trace_context": ["tp", "ts"]}"#,
            r#"{"trace_context": "tp"}"#,
            r#"{"trace_context": 42}"#,
            r#"{"trace_context": true}"#,
            r#"{"trace_context": {}}"#,
            r#"{"trace_context": {"traceparent": 123}}"#,
            r#"{"trace_context": {"traceparent": null}}"#,
            r#"{"trace_context": {"traceparent": "ok", "tracestate": null}}"#,
            r#"{"trace_context": {"traceparent": "ok", "tracestate": 123}}"#,
            r#"{"trace_context": {"traceparent": "ok", "baggage": "x=1"}}"#,
            r#"{"trace_context": {"traceparent": "a", "traceparent": "b"}}"#,
            r#"{"trace_context": {"traceparent": "a", "tracestate": "x", "tracestate": "y"}}"#,
        ];
        for raw in bad_cases {
            assert!(
                serde_json::from_str::<Holder>(raw).is_err(),
                "expected shape error for {raw}"
            );
        }
    }

    #[test]
    fn reply_omits_absent_tracestate_and_keeps_empty_tracestate() {
        let no_state = libpachinko::TraceContext::new("tp", None).unwrap();
        let no_state_json = serde_json::to_value(TraceContextReply::from(no_state)).unwrap();
        assert_eq!(no_state_json, serde_json::json!({"traceparent": "tp"}));

        let empty_state = libpachinko::TraceContext::new("tp", Some(String::new())).unwrap();
        let empty_state_json = serde_json::to_value(TraceContextReply::from(empty_state)).unwrap();
        assert_eq!(
            empty_state_json,
            serde_json::json!({"traceparent": "tp", "tracestate": ""})
        );
    }
}
