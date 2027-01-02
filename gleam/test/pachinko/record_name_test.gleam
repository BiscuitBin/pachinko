import gleam/bit_array
import gleam/list
import gleam/string
import pachinko/record_name.{
  BadEscape, DotSegment, EmptyKey, EmptySegment, EncodedSlash,
  ForbiddenCharacter, InvalidPocketKey, InvalidRecordKey, MissingKey,
  NameTooLong, NotUtf8, RecordName, SlashInRecordKey, UndecodablePath,
}
import qcheck

// Names: docs/specs/pachinko.allium, Vocabulary, "Record", and
// docs/decisions/0030-record-names-and-put-route.md for the order of the rules.

pub fn names_that_keep_the_grammar_are_valid_test() -> Nil {
  let valid = [
    #("tenant-a", "k1"),
    #("my-bucket/2026/invoices", "receipt.pdf"),
    #("...", ".a"),
    #("a b", "x%2Fy"),
    #("é", "e\u{301}"),
    #("a", "\u{301}"),
    #("\t", "\u{7f}"),
  ]
  assert list.map(valid, fn(name) { check(pocket: name.0, record: name.1) })
    == list.map(valid, fn(_name) { Ok(Nil) })
}

pub fn a_pocket_key_breaks_its_rules_in_order_test() -> Nil {
  let broken = [
    #("", EmptyKey),
    #("/", EmptySegment),
    #("/a", EmptySegment),
    #("a/", EmptySegment),
    #("a//b", EmptySegment),
    #("a\u{0}", ForbiddenCharacter),
    #("a\r", ForbiddenCharacter),
    #("a\n", ForbiddenCharacter),
    #("a\r\nb", ForbiddenCharacter),
    #(".", DotSegment),
    #("..", DotSegment),
    #("a/./b", DotSegment),
    #("a/../b", DotSegment),
    // Two broken segments: the one on the left is reported.
    #("../a//b", DotSegment),
    #("a//..", EmptySegment),
    #("\n/..", ForbiddenCharacter),
    #("a/..", DotSegment),
    #("a/b/.", DotSegment),
    #("...\n", ForbiddenCharacter),
  ]
  assert list.map(broken, fn(row) { check(pocket: row.0, record: "k") })
    == list.map(broken, fn(row) { Error(InvalidPocketKey(row.1)) })
}

pub fn a_record_key_breaks_its_rules_in_order_test() -> Nil {
  let broken = [
    #("", EmptyKey),
    #("a/b", SlashInRecordKey),
    #("/", SlashInRecordKey),
    #("a\u{0}", ForbiddenCharacter),
    #("a\r", ForbiddenCharacter),
    #("a\n", ForbiddenCharacter),
    #("a\r\nb", ForbiddenCharacter),
    #(".", DotSegment),
    #("..", DotSegment),
    // Two broken rules: the slash comes first.
    #("../\n", SlashInRecordKey),
  ]
  assert list.map(broken, fn(row) { check(pocket: "p", record: row.0) })
    == list.map(broken, fn(row) { Error(InvalidRecordKey(row.1)) })
}

pub fn the_first_broken_step_is_reported_test() -> Nil {
  let long = string.repeat("a", 1025)
  // Step 1 before 2, 1 before 3, and 2 before 3.
  assert check(pocket: "a//b", record: "..")
    == Error(InvalidPocketKey(EmptySegment))
  assert check(pocket: "..", record: long)
    == Error(InvalidPocketKey(DotSegment))
  assert check(pocket: long, record: "") == Error(InvalidRecordKey(EmptyKey))
}

// Gleam's string functions work on grapheme clusters, in which a slash followed
// by a combining mark is no slash, and CRLF has no CR.
pub fn a_combining_mark_hides_no_character_test() -> Nil {
  assert check(pocket: "a//\u{301}", record: "k")
    == Error(InvalidPocketKey(EmptySegment))
  assert check(pocket: "../\u{301}", record: "k")
    == Error(InvalidPocketKey(DotSegment))
  assert check(pocket: "a", record: "b/\u{301}")
    == Error(InvalidRecordKey(SlashInRecordKey))
  assert check(pocket: "a", record: "b\n\u{301}")
    == Error(InvalidRecordKey(ForbiddenCharacter))
}

pub fn a_full_name_holds_1024_bytes_test() -> Nil {
  assert check(pocket: string.repeat("a", 1000), record: string.repeat("b", 23))
    == Ok(Nil)
  assert check(pocket: string.repeat("a", 1000), record: string.repeat("b", 24))
    == Error(NameTooLong(bytes: 1025))
  // 511 characters of 2 bytes, a slash and 1 or 2 bytes.
  assert check(pocket: string.repeat("é", 511), record: "k") == Ok(Nil)
  assert check(pocket: string.repeat("é", 511), record: "kk")
    == Error(NameTooLong(bytes: 1025))
}

pub fn a_pocket_key_is_valid_when_it_names_a_record_x_test() -> Nil {
  assert record_name.valid_pocket_key("my-bucket/2026") == Ok(Nil)
  assert record_name.valid_pocket_key("a//b")
    == Error(InvalidPocketKey(EmptySegment))
  assert record_name.valid_pocket_key(string.repeat("a", 1022)) == Ok(Nil)
  assert record_name.valid_pocket_key(string.repeat("a", 1023))
    == Error(NameTooLong(bytes: 1025))
}

// Paths: docs/reference/http-api.md, "Names in the PUT path", and the figure
// docs/decisions/0030/name-split.svg.

pub fn a_path_splits_at_its_last_slash_before_decoding_test() -> Nil {
  let paths = [
    #("my-bucket/2026/receipt.pdf", "my-bucket/2026", "receipt.pdf"),
    #(
      "my-bucket/2026/invoices/receipt.pdf",
      "my-bucket/2026/invoices",
      "receipt.pdf",
    ),
    #("a/x%252Fy", "a", "x%2Fy"),
    #("a/x%252fy", "a", "x%2fy"),
    #("a%3Fb/%23%25%20", "a?b", "#% "),
    #("%C3%A9/%c3%a9", "é", "é"),
    #("a+b/c+d", "a+b", "c+d"),
    #("a/k?rank=1", "a", "k"),
    #("a/k?next=b/c%2Fd%GG", "a", "k"),
    #("a/k?", "a", "k"),
    // A client cuts a raw `#` off by itself. One that arrives is a character.
    #("a#b/k#1", "a#b", "k#1"),
    // Decoded, and then refused by the rules for names.
    #("a/", "a", ""),
    #("/k", "", "k"),
    #("a//k", "a/", "k"),
    #("a/./k", "a/.", "k"),
    #("%2E%2E/%00%0D%0A", "..", "\u{0}\r\n"),
  ]
  assert list.map(paths, fn(row) { record_name.split_put_path(row.0) })
    == list.map(paths, fn(row) {
      Ok(RecordName(pocket_key: row.1, record_key: row.2))
    })
}

pub fn a_path_that_cannot_hold_two_keys_is_refused_test() -> Nil {
  let paths = [
    #("k1", MissingKey),
    #("", MissingKey),
    #("?a/b", MissingKey),
    #("a/x%2Fy", EncodedSlash),
    #("a/x%2fy", EncodedSlash),
    #("a%2Fb/k", EncodedSlash),
    #("a%2Fk", EncodedSlash),
    // Raw bytes after the escape must not hide it.
    #("a/x%2F\u{301}", EncodedSlash),
    #("a/%", UndecodablePath(BadEscape)),
    #("a/%2", UndecodablePath(BadEscape)),
    #("a/%GG", UndecodablePath(BadEscape)),
    #("a/%2G", UndecodablePath(BadEscape)),
    #("a/%+1", UndecodablePath(BadEscape)),
    #("%GG/k", UndecodablePath(BadEscape)),
    #("a/%FF", UndecodablePath(NotUtf8)),
    // An overlong slash, a surrogate, and a character cut by the split.
    #("a/%C0%AF", UndecodablePath(NotUtf8)),
    #("a/%ED%A0%80", UndecodablePath(NotUtf8)),
    #("%C3/%A9", UndecodablePath(NotUtf8)),
  ]
  assert list.map(paths, fn(row) { record_name.split_put_path(row.0) })
    == list.map(paths, fn(row) { Error(row.1) })
}

// Ruling O2: the id is any string.

pub fn a_consumer_id_decodes_to_any_text_test() -> Nil {
  let segments = [
    #("", ""),
    #("worker-1", "worker-1"),
    #("a%2Fb%2fc", "a/b/c"),
    #("%00%0A", "\u{0}\n"),
    #("a+b", "a+b"),
    #("%2B", "+"),
    #("..", ".."),
    #("%2525", "%25"),
    #("%C3%A9", "é"),
  ]
  assert list.map(segments, fn(row) { record_name.decode_consumer_id(row.0) })
    == list.map(segments, fn(row) { Ok(row.1) })
}

pub fn a_consumer_id_with_a_bad_escape_is_refused_test() -> Nil {
  assert list.map(["%", "a%2", "%GG", "%FF"], record_name.decode_consumer_id)
    == [Error(BadEscape), Error(BadEscape), Error(BadEscape), Error(NotUtf8)]
}

// Messages: docs/reference/http-api.md, "Error codes", last point.

pub fn a_message_quotes_both_keys_apart_test() -> Nil {
  let name = RecordName(pocket_key: "a/b", record_key: "k")
  assert record_name.quote(name) == "pocket_key \"a/b\", record_key \"k\""
}

pub fn a_quote_in_a_key_ends_no_quoted_key_test() -> Nil {
  // As in JSON: the key a"b\c reads "a\"b\\c".
  assert record_name.quote_key("a\"b\\c") == "\"a\\\"b\\\\c\""
  assert record_name.quote_key("\"\u{301}") == "\"\\\"\u{301}\""
  // Without the backslashes, these two would read alike.
  let one = RecordName(pocket_key: "a", record_key: "b\", record_key \"c")
  let other = RecordName(pocket_key: "a\", record_key \"b", record_key: "c")
  assert record_name.quote(one) != record_name.quote(other)
  // The cut and the size are those of the key as sent.
  assert record_name.quote_key(string.repeat("\"", 1025))
    == "\"" <> string.repeat("\\\"", 1024) <> "\" (1025 bytes)"
}

pub fn a_long_key_is_cut_at_a_character_test() -> Nil {
  let a_1024 = string.repeat("a", 1024)
  let a_1023 = string.repeat("a", 1023)
  let a_1021 = string.repeat("a", 1021)
  assert record_name.quote_key(a_1024) == "\"" <> a_1024 <> "\""
  assert record_name.quote_key(a_1024 <> "b")
    == "\"" <> a_1024 <> "\" (1025 bytes)"
  // Byte 1024 falls inside a character of 2 bytes, then of 4 bytes.
  assert record_name.quote_key(a_1023 <> "éb")
    == "\"" <> a_1023 <> "\" (1026 bytes)"
  assert record_name.quote_key(a_1021 <> "😀")
    == "\"" <> a_1021 <> "\" (1025 bytes)"
}

pub fn each_fault_has_its_own_message_test() -> Nil {
  let name_faults = [
    InvalidPocketKey(EmptyKey),
    InvalidPocketKey(EmptySegment),
    InvalidPocketKey(ForbiddenCharacter),
    InvalidPocketKey(DotSegment),
    InvalidRecordKey(SlashInRecordKey),
    InvalidRecordKey(DotSegment),
    NameTooLong(bytes: 1025),
  ]
  let path_faults = [
    MissingKey,
    EncodedSlash,
    UndecodablePath(BadEscape),
    UndecodablePath(NotUtf8),
  ]
  let messages =
    list.flatten([
      list.map(name_faults, record_name.describe_name_fault),
      list.map(path_faults, record_name.describe_path_fault),
      list.map([BadEscape, NotUtf8], record_name.describe_escape_fault),
    ])
  assert list.length(list.unique(messages)) == 13
}

// The encoder below is test code. Its texts are written by hand here, so that an
// encoder and a decoder with the same fault cannot agree.
pub fn the_encoder_of_the_property_writes_these_paths_test() -> Nil {
  let paths = [
    #("%", "%25"),
    #("?", "%3F"),
    #("#", "%23"),
    #(" ", "%20"),
    #("é", "%C3%A9"),
    #("a/b", "a/b"),
    #("a-Z_0.~", "a-Z_0.~"),
  ]
  assert list.map(paths, fn(row) { encode_path(row.0) })
    == list.map(paths, fn(row) { row.1 })
}

pub fn a_valid_name_survives_the_put_path_property_test() -> Nil {
  let character =
    qcheck.codepoint_from_strings("a", [
      ".", "%", "2", "F", "?", "#", " ", "+", "é", "e", "\u{301}", "😀", "\t",
    ])
  let segment =
    qcheck.non_empty_string_from(character)
    |> qcheck.map(fn(segment) {
      case segment {
        "." | ".." -> segment <> "a"
        _ -> segment
      }
    })
  let pocket_key =
    qcheck.map2(
      segment,
      qcheck.generic_list(
        elements_from: segment,
        length_from: qcheck.bounded_int(from: 0, to: 3),
      ),
      fn(first, others) { string.join([first, ..others], with: "/") },
    )
  use #(pocket_key, record_key) <- qcheck.run(
    qcheck.default_config() |> qcheck.with_seed(qcheck.seed(20_270_102)),
    qcheck.tuple2(pocket_key, segment),
  )
  assert record_name.valid_record_name(pocket_key:, record_key:) == Ok(Nil)
  // PocketKeyValid
  assert record_name.valid_pocket_key(pocket_key) == Ok(Nil)
  let path = encode_path(pocket_key) <> "/" <> encode_path(record_key)
  assert record_name.split_put_path(path)
    == Ok(RecordName(pocket_key:, record_key:))
}

/// Percent-encodes all bytes but unreserved ones and slashes.
fn encode_path(text: String) -> String {
  string.to_utf_codepoints(text)
  |> list.map(fn(codepoint) { string.from_utf_codepoints([codepoint]) })
  |> list.map(fn(character) {
    let plain =
      string.contains(
        does: "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~/",
        contain: character,
      )
    case plain {
      True -> character
      False -> escape(bit_array.base16_encode(<<character:utf8>>))
    }
  })
  |> string.concat
}

fn escape(hex: String) -> String {
  string.to_graphemes(hex)
  |> list.sized_chunk(into: 2)
  |> list.map(fn(digits) { "%" <> string.concat(digits) })
  |> string.concat
}

fn check(
  pocket pocket_key: String,
  record record_key: String,
) -> Result(Nil, record_name.NameFault) {
  record_name.valid_record_name(pocket_key:, record_key:)
}
