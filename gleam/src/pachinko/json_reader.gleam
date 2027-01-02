//// A strict reader for JSON request bodies. OTP's `json` module reads RFC 8259;
//// what the service refuses beyond that is in pachinko_json_ffi.erl (ruling O13).
////
//// It reads no more than it has to: a body may hold 16 MiB, and a hostile one
//// millions of small values. So it stops at the first thing that no request of
//// docs/reference/http-api.md holds, and it hands over the rows of a batch one by
//// one, so that the first bad row ends the reading and can be named.

import gleam/bit_array
import gleam/bool
import gleam/dict.{type Dict}
import gleam/list
import gleam/result

/// pachinko_json_ffi.erl builds these values, so a change here needs one there.
/// The one array of a request, the rows of a batch, is for `read_rows`.
pub type JsonValue {
  JsonObject(Dict(String, JsonValue))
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
  TooManyFields
  ArrayFound
  /// The next ones come from the frame around the rows of a batch.
  NotAnObject
  UnknownField(name: String)
  NoRows
}

/// The rows of a batch.
pub type Rows(row) {
  /// `kept` holds the first ones, and `count` counts them all.
  Rows(kept: List(row), count: Int)
}

/// An object with a trace context inside.
const max_depth = 2

/// The fields of a row of a batch.
const max_fields = 5

/// Reads one JSON value that fills the whole body.
pub fn read(body: BitArray) -> Result(JsonValue, JsonFault) {
  use #(value, rest) <- result.try(read_value(body, max_depth, max_fields))
  case skip_blanks(rest) {
    <<>> -> Ok(value)
    _ -> Error(TrailingData)
  }
}

/// Reads an object whose only field is a non-empty array of rows. `read_row` gets
/// each element with its index, or the fault in it, and ends the reading with an
/// error. `refuse` names a fault around the rows. Only the first `keep` rows are
/// kept.
pub fn read_rows(
  body: BitArray,
  field field: String,
  keep keep: Int,
  row read_row: fn(Int, Result(JsonValue, JsonFault)) -> Result(row, error),
  fault refuse: fn(JsonFault) -> error,
) -> Result(Rows(row), error) {
  use elements <- result.try(
    open_rows(body, field:) |> result.map_error(refuse),
  )
  use #(rows, rest) <- result.try(read_elements(
    elements,
    rows: Rows(kept: [], count: 0),
    keep:,
    row: read_row,
    fault: refuse,
  ))
  use _ <- result.map(close_rows(rest, field:) |> result.map_error(refuse))
  rows
}

/// Reads up to the first element.
fn open_rows(
  body: BitArray,
  field field: String,
) -> Result(BitArray, JsonFault) {
  // Bits that are no whole number of bytes match no pattern for bytes.
  use <- bool.guard(
    when: bit_array.bit_size(body) % 8 != 0,
    return: Error(NotJson),
  )
  case skip_blanks(body) {
    <<"{", rest:bytes>> ->
      case skip_blanks(rest) {
        <<"}", _rest:bytes>> -> Error(NoRows)
        rest -> {
          use #(name, rest) <- result.try(read_name(rest))
          case name == field, skip_blanks(rest) {
            False, _ -> Error(UnknownField(name:))
            True, <<"[", rest:bytes>> -> open_array(rest)
            True, _ -> Error(NoRows)
          }
        }
      }
    <<>> -> Error(NotJson)
    _ -> Error(NotAnObject)
  }
}

fn open_array(rest: BitArray) -> Result(BitArray, JsonFault) {
  case skip_blanks(rest) {
    <<"]", _rest:bytes>> -> Error(NoRows)
    rest -> Ok(rest)
  }
}

/// Reads the name of a field and the colon after it.
fn read_name(text: BitArray) -> Result(#(String, BitArray), JsonFault) {
  use #(name, rest) <- result.try(read_value(text, max_depth, max_fields))
  case name, skip_blanks(rest) {
    JsonString(name), <<":", rest:bytes>> -> Ok(#(name, rest))
    _, _ -> Error(NotJson)
  }
}

fn read_elements(
  text: BitArray,
  rows rows: Rows(row),
  keep keep: Int,
  row read_row: fn(Int, Result(JsonValue, JsonFault)) -> Result(row, error),
  fault refuse: fn(JsonFault) -> error,
) -> Result(#(Rows(row), BitArray), error) {
  let #(element, rest) = case read_value(text, max_depth, max_fields) {
    Ok(#(value, rest)) -> #(Ok(value), rest)
    Error(fault) -> #(Error(fault), <<>>)
  }
  use row <- result.try(read_row(rows.count, element))
  let kept = case rows.count < keep {
    True -> [row, ..rows.kept]
    False -> rows.kept
  }
  let rows = Rows(kept:, count: rows.count + 1)
  case skip_blanks(rest) {
    <<",", rest:bytes>> ->
      read_elements(rest, rows:, keep:, row: read_row, fault: refuse)
    <<"]", rest:bytes>> -> Ok(#(Rows(..rows, kept: list.reverse(kept)), rest))
    _ -> Error(refuse(NotJson))
  }
}

/// Reads from the end of the array to the end of the body.
fn close_rows(rest: BitArray, field field: String) -> Result(Nil, JsonFault) {
  case skip_blanks(rest) {
    <<"}", rest:bytes>> ->
      case skip_blanks(rest) {
        <<>> -> Ok(Nil)
        _ -> Error(TrailingData)
      }
    <<",", rest:bytes>> -> {
      use #(name, _rest) <- result.try(read_name(rest))
      case name == field {
        True -> Error(DuplicateField(name:))
        False -> Error(UnknownField(name:))
      }
    }
    _ -> Error(NotJson)
  }
}

/// The four blanks of RFC 8259.
fn skip_blanks(text: BitArray) -> BitArray {
  case text {
    <<" ", rest:bytes>>
    | <<"\t", rest:bytes>>
    | <<"\n", rest:bytes>>
    | <<"\r", rest:bytes>> -> skip_blanks(rest)
    _ -> text
  }
}

@external(erlang, "pachinko_json_ffi", "read_value")
fn read_value(
  text: BitArray,
  max_depth: Int,
  max_fields: Int,
) -> Result(#(JsonValue, BitArray), JsonFault)
