import gleam/bit_array
import gleam/dict
import gleam/list
import gleam/string
import pachinko/json_reader.{
  type JsonValue, DuplicateField, JsonArray, JsonBoolean, JsonInteger, JsonNull,
  JsonObject, JsonOtherNumber, JsonString, NegativeZero, NotJson, TooDeep,
  TrailingData,
}

// Strictness: docs/reference/http-api.md, "Field encodings", and ruling O13 with
// its corrections. What is no JSON at all comes from RFC 8259.

pub fn each_kind_of_value_is_read_test() -> Nil {
  let text =
    " {\"s\": \"a\\u00e9\\n\", \"i\": [1, -2], \"o\": {}, \"n\": null, \"b\": [true, false]}\r\n"
  assert json_reader.read(<<text:utf8>>)
    == Ok(
      object([
        #("s", JsonString("aé\n")),
        #("i", JsonArray([JsonInteger(1), JsonInteger(-2)])),
        #("o", object([])),
        #("n", JsonNull),
        #("b", JsonArray([JsonBoolean(True), JsonBoolean(False)])),
      ]),
    )
  assert read("true") == Ok(JsonBoolean(True))
  assert read("[]") == Ok(JsonArray([]))
}

pub fn integers_are_exact_test() -> Nil {
  let integers = [
    #("0", 0),
    #("-1", -1),
    #("9007199254740993", 9_007_199_254_740_993),
    #("-9223372036854775808", -9_223_372_036_854_775_808),
    #("9223372036854775807", 9_223_372_036_854_775_807),
    #("-9223372036854775809", -9_223_372_036_854_775_809),
    #("9223372036854775808", 9_223_372_036_854_775_808),
  ]
  assert list.map(integers, fn(row) { read(row.0) })
    == list.map(integers, fn(row) { Ok(JsonInteger(row.1)) })
}

pub fn a_number_that_is_no_short_integer_is_not_converted_test() -> Nil {
  let numbers = [
    "1.0", "1e3", "1E3", "-0.0", "-0e1", "-0.5", "0.0", "1e999999999", "1e-0",
    "1.5E-0",
    // 21 characters, where every signed 64-bit integer has at most 20.
    "100000000000000000000", "-10000000000000000000",
  ]
  assert list.map(numbers, read)
    == list.map(numbers, fn(_text) { Ok(JsonOtherNumber) })
  assert read(string.repeat("9", 4_000_000)) == Ok(JsonOtherNumber)
}

pub fn negative_zero_is_refused_wherever_it_stands_test() -> Nil {
  let texts = [
    "-0", " -0 ", "[1,-0]", "[-0,1]", "{\"rank\":-0}", "{\"a\\\"\":-0}",
    "{\"a\\\\\":-0}", "[\"-0\",-0]",
  ]
  assert list.map(texts, read)
    == list.map(texts, fn(_text) { Error(NegativeZero) })
}

pub fn a_string_may_hold_the_text_of_negative_zero_test() -> Nil {
  let texts = [
    #("\"-0\"", "-0"),
    #("\"a\\\"-0\"", "a\"-0"),
    #("\"a\\\\\\\"-0\"", "a\\\"-0"),
    #("\"2026-01-02\"", "2026-01-02"),
  ]
  assert list.map(texts, fn(row) { read(row.0) })
    == list.map(texts, fn(row) { Ok(JsonString(row.1)) })
  assert read("[\"-0\", 10, -10]")
    == Ok(JsonArray([JsonString("-0"), JsonInteger(10), JsonInteger(-10)]))
}

pub fn a_duplicate_field_is_refused_at_any_depth_test() -> Nil {
  assert read("{\"a\":1,\"a\":1}") == Error(DuplicateField("a"))
  assert read("[{\"b\":{\"a\":1,\"c\":2,\"a\":3}}]")
    == Error(DuplicateField("a"))
  // Equal only after decoding.
  assert read("{\"a\":1,\"\\u0061\":2}") == Error(DuplicateField("a"))
  assert read("{\"é\":1,\"\\u00e9\":2}") == Error(DuplicateField("é"))
  // One name in two objects, and two names that only look alike.
  let assert Ok(_value) = read("[{\"a\":1},{\"a\":{\"a\":1}}]")
  let assert Ok(_value) = read("{\"é\":1,\"e\u{301}\":2}")
  Nil
}

pub fn nesting_is_limited_to_16_levels_test() -> Nil {
  let nested = fn(depth: Int) -> String {
    string.repeat("[", depth) <> string.repeat("]", depth)
  }
  let assert Ok(_value) = read(nested(16))
  assert read(nested(17)) == Error(TooDeep)
  assert read(string.repeat("{\"a\":", 17)) == Error(TooDeep)
  assert read(string.repeat("[", 1_000_000)) == Error(TooDeep)
}

pub fn a_level_that_ends_counts_no_more_test() -> Nil {
  let rows = string.join(list.repeat("{\"a\":[]}", times: 100), with: ",")
  let assert Ok(JsonArray(values)) = read("[" <> rows <> "]")
  assert values == list.repeat(object([#("a", JsonArray([]))]), times: 100)
}

pub fn what_follows_the_value_is_refused_test() -> Nil {
  assert list.map(["{} x", "{}{}", "01", "1 2", "-01", "{}\u{0}"], read)
    == list.repeat(Error(TrailingData), times: 6)
}

pub fn what_is_no_json_is_refused_test() -> Nil {
  let texts = [
    "", " ", "{", "{\"a\":}", "{\"a\" 1}", "{a:1}", "[1,]", "{\"a\":1,}", "'a'",
    "NaN", "+1", ".5", "1.", "-", "nul", "\"a", "\"\n\"", "\"\u{1}\"",
    "\"\\uD800\"", "\"\\uDC00\"", "\"\\uD800\\u0041\"", "\"\\x\"", "\"\\u12\"",
    "// a\n1", "\u{feff}{}",
  ]
  assert list.filter(texts, fn(text) { read(text) != Error(NotJson) }) == []
  let bodies = [
    <<0x22, 0xff, 0x22>>,
    <<0x22, 0xc0, 0xaf, 0x22>>,
    <<0x22, 0xed, 0xa0, 0x80, 0x22>>,
    <<0x22, 0xc3, 0x22>>,
    <<0xff>>,
  ]
  assert list.map(bodies, json_reader.read)
    == list.repeat(Error(NotJson), times: 5)
}

pub fn text_is_not_normalised_test() -> Nil {
  assert read("[\"é\",\"e\u{301}\",\"\\u0000\"]")
    == Ok(
      JsonArray([JsonString("é"), JsonString("e\u{301}"), JsonString("\u{0}")]),
    )
}

// The board keeps keys for as long as it runs. A key that pointed into its
// request body would keep the whole body in memory.
pub fn a_string_does_not_keep_the_body_in_memory_test() -> Nil {
  let key = string.repeat("k", 100)
  let body = "{\"" <> key <> "\":\"" <> string.repeat("v", 100_000) <> "\"}"
  let assert Ok(JsonObject(fields)) = read(body)
  let assert [name] = dict.keys(fields)
  assert referenced_byte_size(bit_array.from_string(name)) == 100
  let assert Ok(JsonArray([JsonString(text), ..])) =
    read("[\"" <> key <> "\",\"" <> string.repeat("v", 100_000) <> "\"]")
  assert referenced_byte_size(bit_array.from_string(text)) == 100
}

@external(erlang, "binary", "referenced_byte_size")
fn referenced_byte_size(bytes: BitArray) -> Int

fn read(text: String) -> Result(JsonValue, json_reader.JsonFault) {
  json_reader.read(<<text:utf8>>)
}

fn object(fields: List(#(String, JsonValue))) -> JsonValue {
  JsonObject(dict.from_list(fields))
}
