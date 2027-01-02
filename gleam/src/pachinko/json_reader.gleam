//// A strict reader for JSON request bodies. OTP's `json` module reads RFC 8259;
//// what the service refuses beyond that is in pachinko_json_ffi.erl (ruling O13).

import gleam/dict.{type Dict}

/// pachinko_json_ffi.erl builds these values, so a change here needs one there.
pub type JsonValue {
  JsonObject(Dict(String, JsonValue))
  JsonArray(List(JsonValue))
  JsonString(String)
  /// Exact, and of at most 20 characters. It may still be out of range.
  JsonInteger(Int)
  /// A number with a fraction, an exponent or more than 20 characters. Every
  /// signed 64-bit integer is shorter.
  JsonOtherNumber
  JsonBoolean(Bool)
  JsonNull
}

pub type JsonFault {
  NotJson
  TrailingData
  DuplicateField(name: String)
  NegativeZero
  TooDeep
}

/// The deepest valid request has 4 levels: body, rows, row and trace context.
const max_depth = 16

/// Reads one JSON value that fills the whole body.
pub fn read(body: BitArray) -> Result(JsonValue, JsonFault) {
  decode(body, max_depth)
}

@external(erlang, "pachinko_json_ffi", "decode")
fn decode(body: BitArray, max_depth: Int) -> Result(JsonValue, JsonFault)
