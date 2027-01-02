import gleam/bit_array
import gleam/dict
import gleam/list
import gleam/string
import pachinko/json_reader.{
  type JsonFault, type JsonValue, ArrayFound, DuplicateField, JsonBoolean,
  JsonInteger, JsonNull, JsonObject, JsonOtherNumber, JsonString, NegativeZero,
  NoRows, NotAnObject, NotJson, Rows, TooDeep, TooManyFields, TrailingData,
  UnknownField,
}

// Strictness: docs/reference/http-api.md, "Field encodings", and ruling O13 with
// its corrections. What is no JSON at all comes from RFC 8259.

pub fn each_kind_of_value_is_read_test() -> Nil {
  let text =
    " {\"s\": \"a\\u00e9\\n\", \"i\": -2, \"o\": {}, \"n\": null, \"b\": true}\r\n"
  assert json_reader.read(<<text:utf8>>)
    == Ok(
      object([
        #("s", JsonString("aé\n")),
        #("i", JsonInteger(-2)),
        #("o", object([])),
        #("n", JsonNull),
        #("b", JsonBoolean(True)),
      ]),
    )
  assert read("false") == Ok(JsonBoolean(False))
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
    "-0", " -0 ", "-01", "{\"a\":-0}", "{\"a\":1,\"b\":{\"c\":-0}}",
    "{\"a\\\"\":-0}", "{\"a\\\\\":-0}", "{\"a\":\"-0\",\"b\":-0}",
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
  assert read("{\"a\":\"-0\",\"b\":-10}")
    == Ok(object([#("a", JsonString("-0")), #("b", JsonInteger(-10))]))
}

pub fn a_duplicate_field_is_refused_at_any_depth_test() -> Nil {
  assert read("{\"a\":1,\"a\":1}") == Error(DuplicateField("a"))
  assert read("{\"b\":{\"a\":1,\"c\":2,\"a\":3}}") == Error(DuplicateField("a"))
  // Equal only after decoding.
  assert read("{\"a\":1,\"\\u0061\":2}") == Error(DuplicateField("a"))
  assert read("{\"é\":1,\"\\u00e9\":2}") == Error(DuplicateField("é"))
  // One name in two objects, and two names that only look alike.
  let assert Ok(_value) = read("{\"a\":{\"a\":1}}")
  let assert Ok(_value) = read("{\"é\":1,\"e\u{301}\":2}")
  Nil
}

// The deepest valid value is a row with its trace context.
pub fn an_object_may_hold_objects_and_no_deeper_ones_test() -> Nil {
  let inner = object([#("b", JsonInteger(1))])
  assert read("{\"a\":{\"b\":1},\"c\":{\"b\":1}}")
    == Ok(object([#("a", inner), #("c", inner)]))
  assert read("{\"a\":{\"b\":{}}}") == Error(TooDeep)
  assert read(string.repeat("{\"a\":", 1_000_000)) == Error(TooDeep)
}

// No request has an object of more than the five fields of a row.
pub fn an_object_has_at_most_five_fields_test() -> Nil {
  let five = "{\"a\":1,\"b\":1,\"c\":1,\"d\":1,\"e\":1"
  let assert Ok(_value) = read(five <> "}")
  assert read(five <> ",\"f\":1}") == Error(TooManyFields)
  // The reading stops there, before the text that is no JSON.
  assert read(five <> ",\"f\":1,x") == Error(TooManyFields)
}

pub fn an_array_is_refused_at_its_start_test() -> Nil {
  assert list.map(["[]", "[1]", "{\"a\":[]}", "{\"a\":[x"], read)
    == list.repeat(Error(ArrayFound), times: 4)
}

pub fn what_follows_the_value_is_refused_test() -> Nil {
  assert list.map(["{} x", "{}{}", "01", "1 2", "{}\u{0}"], read)
    == list.repeat(Error(TrailingData), times: 5)
}

pub fn what_is_no_json_is_refused_test() -> Nil {
  let texts = [
    "", " ", "{", "{\"a\":}", "{\"a\" 1}", "{a:1}", "{\"a\":1,}", "'a'", "NaN",
    "+1", ".5", "1.", "-", "nul", "\"a", "\"\n\"", "\"\u{1}\"", "\"\\uD800\"",
    "\"\\uDC00\"", "\"\\uD800\\u0041\"", "\"\\x\"", "\"\\u12\"", "// a\n1",
    "\u{feff}{}",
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

pub fn bits_that_are_no_whole_number_of_bytes_are_no_json_test() -> Nil {
  assert json_reader.read(<<"1", 1:size(3)>>) == Error(NotJson)
  assert json_reader.read(<<1:size(1)>>) == Error(NotJson)
  assert read_batch(<<"{\"records\":[\"a\"]}", 1:size(3)>>)
    == Error(Around(NotJson))
  assert read_batch(<<1:size(1)>>) == Error(Around(NotJson))
}

pub fn text_is_not_normalised_test() -> Nil {
  assert read("{\"é\":\"e\u{301}\",\"z\":\"\\u0000\"}")
    == Ok(object([#("é", JsonString("e\u{301}")), #("z", JsonString("\u{0}"))]))
}

// The board keeps keys for as long as it runs. A key that pointed into its
// request body would keep the whole body in memory.
pub fn a_string_does_not_keep_the_body_in_memory_test() -> Nil {
  let key = string.repeat("k", 100)
  let body = "{\"" <> key <> "\":\"" <> string.repeat("v", 100_000) <> "\"}"
  let assert Ok(JsonObject(fields)) = read(body)
  let assert [name] = dict.keys(fields)
  assert referenced_byte_size(bit_array.from_string(name)) == 100
  let body =
    "{\"v\":\"" <> key <> "\",\"w\":\"" <> string.repeat("v", 100_000) <> "\"}"
  let assert Ok(JsonObject(fields)) = read(body)
  let assert Ok(JsonString(text)) = dict.get(fields, "v")
  assert referenced_byte_size(bit_array.from_string(text)) == 100
}

@external(erlang, "binary", "referenced_byte_size")
fn referenced_byte_size(bytes: BitArray) -> Int

// ---------------------------------------------------------------- batches ---

pub fn rows_are_read_in_order_with_their_index_test() -> Nil {
  let rows = Ok(Rows(kept: [#(0, "a"), #(1, "b"), #(2, "c")], count: 3))
  assert read_batch(<<"{\"records\":[\"a\",\"b\",\"c\"]}">>) == rows
  assert read_batch(<<
      " {\t\"records\" : [ \"a\" , \"b\"\r\n,\"c\" ] } \n",
    >>)
    == rows
  assert read_batch(<<"{\"\\u0072ecords\":[\"a\",\"b\",\"c\"]}">>) == rows
}

pub fn only_the_first_rows_are_kept_and_all_are_counted_test() -> Nil {
  // read_batch keeps 3.
  assert read_batch(<<"{\"records\":[\"a\",\"b\",\"c\",\"d\",\"e\"]}">>)
    == Ok(Rows(kept: [#(0, "a"), #(1, "b"), #(2, "c")], count: 5))
}

pub fn the_first_bad_row_ends_the_reading_test() -> Nil {
  let bodies = [
    // A row that the caller refuses, and then text that is no JSON.
    #("{\"records\":[\"a\",1,x", InRow(1, "refused")),
    #("{\"records\":[1,-0]}", InRow(0, "refused")),
    // Faults that the reader finds itself.
    #("{\"records\":[\"a\",-0,1]}", InRow(1, "NegativeZero")),
    #("{\"records\":[\"a\",{\"b\":1,\"b\":2},1]}", InRow(1, "DuplicateField")),
    #("{\"records\":[\"a\",[],1]}", InRow(1, "ArrayFound")),
    #("{\"records\":[\"a\",\"b\",x]}", InRow(2, "NotJson")),
    #("{\"records\":[\"a\",]}", InRow(1, "NotJson")),
    #("{\"records\":[\"a\"", Around(NotJson)),
    #("{\"records\":[\"a\" \"b\"]}", Around(NotJson)),
    #("{\"records\":[01]}", InRow(0, "refused")),
  ]
  assert list.map(bodies, fn(row) { read_batch(<<{ row.0 }:utf8>>) })
    == list.map(bodies, fn(row) { Error(row.1) })
}

pub fn a_fault_around_the_rows_is_told_test() -> Nil {
  let bodies = [
    #("", NotJson),
    #("  ", NotJson),
    #("[]", NotAnObject),
    #("null", NotAnObject),
    #("{}", NoRows),
    #("{\"records\":[]}", NoRows),
    #("{\"records\": [ ] }", NoRows),
    #("{\"records\":{}}", NoRows),
    #("{\"records\":null}", NoRows),
    #("{\"rows\":[1]}", UnknownField("rows")),
    #("{\"records\" [\"a\"]}", NotJson),
    #("{records:[\"a\"]}", NotJson),
    #("{1:[\"a\"]}", NotJson),
    #("{\"records\":[\"a\"],\"atomic\":true}", UnknownField("atomic")),
    #("{\"records\":[\"a\"],\"records\":[]}", DuplicateField("records")),
    #("{\"records\":[\"a\"],}", NotJson),
    #("{\"records\":[\"a\"]", NotJson),
    #("{\"records\":[\"a\"]]", NotJson),
    #("{\"records\":[\"a\"]} x", TrailingData),
    #("{\"records\":[\"a\"]}}", TrailingData),
  ]
  assert list.map(bodies, fn(row) { read_batch(<<{ row.0 }:utf8>>) })
    == list.map(bodies, fn(row) { Error(Around(row.1)) })
}

type BatchFault {
  Around(JsonFault)
  InRow(index: Int, why: String)
}

/// Reads a batch whose rows are strings, and keeps 3 of them.
fn read_batch(
  body: BitArray,
) -> Result(json_reader.Rows(#(Int, String)), BatchFault) {
  json_reader.read_rows(
    body,
    field: "records",
    keep: 3,
    row: fn(index, element) {
      case element {
        Ok(JsonString(text)) -> Ok(#(index, text))
        Ok(_other) -> Error(InRow(index, "refused"))
        Error(NegativeZero) -> Error(InRow(index, "NegativeZero"))
        Error(DuplicateField("b")) -> Error(InRow(index, "DuplicateField"))
        Error(ArrayFound) -> Error(InRow(index, "ArrayFound"))
        Error(NotJson) -> Error(InRow(index, "NotJson"))
        Error(fault) -> Error(Around(fault))
      }
    },
    fault: Around,
  )
}

// ---------------------------------------------------------------- helpers ---

fn read(text: String) -> Result(JsonValue, JsonFault) {
  json_reader.read(<<text:utf8>>)
}

fn object(fields: List(#(String, JsonValue))) -> JsonValue {
  JsonObject(dict.from_list(fields))
}
