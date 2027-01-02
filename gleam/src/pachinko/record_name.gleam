//// Record names: a pocket key and a record key. The grammar is in
//// docs/specs/pachinko.allium, Vocabulary, "Record"; the order of its rules and
//// the split of a path are in docs/decisions/0030-record-names-and-put-route.md.
////
//// All of this works on bytes. Gleam's string functions work on grapheme
//// clusters, in which a slash followed by a combining mark is no slash, and CRLF
//// has no CR.

import gleam/bit_array
import gleam/bool
import gleam/int
import gleam/list
import gleam/result
import gleam/string

/// The two keys as sent. `valid_record_name` tells whether they form a name.
pub type RecordName {
  RecordName(pocket_key: String, record_key: String)
}

/// The first rule that a name breaks.
pub type NameFault {
  InvalidPocketKey(KeyFault)
  InvalidRecordKey(KeyFault)
  NameTooLong(bytes: Int)
}

pub type KeyFault {
  EmptyKey
  EmptySegment
  SlashInRecordKey
  /// NUL, CR or LF.
  ForbiddenCharacter
  /// `.` or `..`.
  DotSegment
}

/// Why a path holds no two keys.
pub type PathFault {
  EncodedSlash
  MissingKey
  UndecodablePath(EscapeFault)
}

pub type EscapeFault {
  BadEscape
  NotUtf8
}

/// The largest full name, and the most of a key that a message quotes, in bytes.
const max_bytes = 1024

pub fn valid_record_name(
  pocket_key pocket_key: String,
  record_key record_key: String,
) -> Result(Nil, NameFault) {
  use _ <- result.try(
    check_pocket_key(pocket_key) |> result.map_error(InvalidPocketKey),
  )
  use _ <- result.try(
    check_record_key(record_key) |> result.map_error(InvalidRecordKey),
  )
  let bytes = byte_size(pocket_key) + 1 + byte_size(record_key)
  use <- bool.guard(when: bytes > max_bytes, return: Error(NameTooLong(bytes:)))
  Ok(Nil)
}

/// The specification defines a valid pocket key by this reference.
pub fn valid_pocket_key(pocket_key: String) -> Result(Nil, NameFault) {
  valid_record_name(pocket_key:, record_key: "x")
}

fn check_pocket_key(key: String) -> Result(Nil, KeyFault) {
  use <- bool.guard(when: key == "", return: Error(EmptyKey))
  list.try_each(split(key, on: ["/"]), check_segment)
}

fn check_record_key(key: String) -> Result(Nil, KeyFault) {
  use <- bool.guard(when: key == "", return: Error(EmptyKey))
  use <- bool.guard(when: has(key, any: ["/"]), return: Error(SlashInRecordKey))
  check_segment(key)
}

fn check_segment(segment: String) -> Result(Nil, KeyFault) {
  use <- bool.guard(when: segment == "", return: Error(EmptySegment))
  use <- bool.guard(
    when: has_forbidden_character(<<segment:utf8>>),
    return: Error(ForbiddenCharacter),
  )
  use <- bool.guard(
    when: segment == "." || segment == "..",
    return: Error(DotSegment),
  )
  Ok(Nil)
}

/// A walk, because a search with patterns costs more than most segments are long,
/// and a key may hold millions of segments.
fn has_forbidden_character(segment: BitArray) -> Bool {
  case segment {
    <<0, _rest:bytes>> | <<"\r", _rest:bytes>> | <<"\n", _rest:bytes>> -> True
    <<_byte, rest:bytes>> -> has_forbidden_character(rest)
    _ -> False
  }
}

/// Splits what follows `/records/` in a raw path, a query string included, at
/// its last slash, and then decodes the two keys. Whether they form a name is
/// for `valid_record_name`.
pub fn split_put_path(raw: String) -> Result(RecordName, PathFault) {
  let path = case split(raw, on: ["?"]) {
    [path, ..] -> path
    [] -> ""
  }
  use <- bool.guard(
    when: has(path, any: ["%2F", "%2f"]),
    return: Error(EncodedSlash),
  )
  case list.reverse(split(path, on: ["/"])) {
    [record_key, next, ..rest] -> {
      let pocket_key = string.join(list.reverse([next, ..rest]), with: "/")
      use pocket_key <- result.try(decode_key(pocket_key))
      use record_key <- result.map(decode_key(record_key))
      RecordName(pocket_key:, record_key:)
    }
    _ -> Error(MissingKey)
  }
}

fn decode_key(raw: String) -> Result(String, PathFault) {
  percent_decode(raw) |> result.map_error(UndecodablePath)
}

/// Decodes a consumer id, which is one raw path segment and may hold any text
/// (ruling O2).
pub fn decode_consumer_id(segment: String) -> Result(String, EscapeFault) {
  percent_decode(segment)
}

/// `gleam/uri` is not strict: it leaves a bad escape as it is.
fn percent_decode(raw: String) -> Result(String, EscapeFault) {
  use bytes <- result.try(unescape(<<raw:utf8>>, done: <<>>))
  bit_array.to_string(bytes) |> result.replace_error(NotUtf8)
}

fn unescape(
  raw: BitArray,
  done done: BitArray,
) -> Result(BitArray, EscapeFault) {
  case raw {
    <<"%", high, low, rest:bytes>> ->
      case hex_value(high), hex_value(low) {
        Ok(high), Ok(low) ->
          unescape(rest, done: <<done:bits, { high * 16 + low }>>)
        _, _ -> Error(BadEscape)
      }
    <<"%", _rest:bytes>> -> Error(BadEscape)
    <<byte, rest:bytes>> -> unescape(rest, done: <<done:bits, byte>>)
    _ -> Ok(done)
  }
}

fn hex_value(digit: Int) -> Result(Int, Nil) {
  case digit {
    _ if digit >= 0x30 && digit <= 0x39 -> Ok(digit - 0x30)
    _ if digit >= 0x41 && digit <= 0x46 -> Ok(digit - 0x41 + 10)
    _ if digit >= 0x61 && digit <= 0x66 -> Ok(digit - 0x61 + 10)
    _ -> Error(Nil)
  }
}

/// Both keys as an error message names them, each quoted by itself.
pub fn quote(name: RecordName) -> String {
  "pocket_key "
  <> quote_key(name.pocket_key)
  <> ", record_key "
  <> quote_key(name.record_key)
}

/// A key as an error message quotes it. A key over 1,024 bytes is cut at a
/// character and followed by its size.
pub fn quote_key(key: String) -> String {
  let bytes = byte_size(key)
  use <- bool.guard(when: bytes <= max_bytes, return: "\"" <> key <> "\"")
  "\""
  <> cut(<<key:utf8>>, to: max_bytes)
  <> "\" ("
  <> int.to_string(bytes)
  <> " bytes)"
}

/// The longest prefix of at most `size` bytes that ends at a character.
fn cut(key: BitArray, to size: Int) -> String {
  let prefix =
    bit_array.slice(from: key, at: 0, take: size)
    |> result.try(bit_array.to_string)
  case prefix {
    Ok(prefix) -> prefix
    Error(Nil) -> cut(key, to: size - 1)
  }
}

pub fn describe_name_fault(fault: NameFault) -> String {
  case fault {
    InvalidPocketKey(fault) -> "pocket_key " <> describe_key_fault(fault)
    InvalidRecordKey(fault) -> "record_key " <> describe_key_fault(fault)
    NameTooLong(bytes:) ->
      "pocket_key/record_key holds "
      <> int.to_string(bytes)
      <> " bytes, more than "
      <> int.to_string(max_bytes)
  }
}

fn describe_key_fault(fault: KeyFault) -> String {
  case fault {
    EmptyKey -> "is empty"
    EmptySegment -> "has an empty segment"
    SlashInRecordKey -> "holds a slash"
    ForbiddenCharacter -> "holds NUL, CR or LF"
    DotSegment -> "has a segment . or .."
  }
}

pub fn describe_path_fault(fault: PathFault) -> String {
  case fault {
    EncodedSlash -> "the path holds an encoded slash (%2F)"
    MissingKey -> "the path needs both pocket_key/record_key"
    UndecodablePath(fault) -> "the path " <> describe_escape_fault(fault)
  }
}

pub fn describe_escape_fault(fault: EscapeFault) -> String {
  case fault {
    BadEscape -> "holds a bad percent escape"
    NotUtf8 -> "does not decode to UTF-8"
  }
}

fn byte_size(text: String) -> Int {
  bit_array.byte_size(<<text:utf8>>)
}

fn has(text: String, any patterns: List(String)) -> Bool {
  split(text, on: patterns) != [text]
}

fn split(text: String, on patterns: List(String)) -> List(String) {
  binary_split(text, patterns, [Global])
}

type SplitOption {
  /// Split at each match and not only at the first.
  Global
}

@external(erlang, "binary", "split")
fn binary_split(
  text: String,
  patterns: List(String),
  options: List(SplitOption),
) -> List(String)
