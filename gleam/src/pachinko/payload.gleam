//// A payload: the bytes that a publisher sent and the optional trace context
//// sent with them, as one unit. docs/specs/pachinko.allium, Vocabulary,
//// "Payload", and docs/decisions/0033-distributed-tracing-context-propagation.md.

import gleam/bit_array
import gleam/option.{type Option, None, Some}
import gleam/result

pub type Payload {
  Payload(bytes: BitArray, trace_context: Option(TraceContext))
}

/// Carried byte for byte and never parsed.
pub type TraceContext {
  TraceContext(traceparent: String, tracestate: Option(String))
}

/// The first bound that a trace context breaks.
pub type TraceFault {
  TraceparentLength
  TraceparentCharacters
  TracestateLength
  TracestateCharacters
}

/// Decodes the one standard base64 form of some bytes, which ruling O27 asks
/// for. The library adds missing padding and ignores pad bits that are not
/// zero, so the result is encoded again and compared.
pub fn decode_base64(text: String) -> Result(BitArray, Nil) {
  use bytes <- result.try(bit_array.base64_decode(text))
  case encode_base64(bytes) == text {
    True -> Ok(bytes)
    False -> Error(Nil)
  }
}

pub fn encode_base64(bytes: BitArray) -> String {
  bit_array.base64_encode(bytes, True)
}

/// Checks the bounds of docs/reference/http-api.md, "Trace context".
pub fn check_trace_context(context: TraceContext) -> Result(Nil, TraceFault) {
  use _ <- result.try(check_traceparent(context.traceparent))
  case context.tracestate {
    Some(tracestate) -> check_tracestate(tracestate)
    None -> Ok(Nil)
  }
}

fn check_traceparent(traceparent: String) -> Result(Nil, TraceFault) {
  let bytes = bit_array.from_string(traceparent)
  let size = bit_array.byte_size(bytes)
  case size >= 1 && size <= 128, printable(bytes, tab: False) {
    False, _ -> Error(TraceparentLength)
    True, False -> Error(TraceparentCharacters)
    True, True -> Ok(Nil)
  }
}

fn check_tracestate(tracestate: String) -> Result(Nil, TraceFault) {
  let bytes = bit_array.from_string(tracestate)
  case bit_array.byte_size(bytes) <= 512, printable(bytes, tab: True) {
    False, _ -> Error(TracestateLength)
    True, False -> Error(TracestateCharacters)
    True, True -> Ok(Nil)
  }
}

/// Whether each byte is printable ASCII, or a tab where one is allowed.
fn printable(bytes: BitArray, tab tab: Bool) -> Bool {
  case bytes {
    <<byte, rest:bytes>> if byte >= 0x20 && byte <= 0x7e -> printable(rest, tab:)
    <<0x09, rest:bytes>> if tab -> printable(rest, tab:)
    <<>> -> True
    _ -> False
  }
}
