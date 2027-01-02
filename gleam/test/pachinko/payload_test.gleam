import gleam/list
import gleam/option.{None, Some}
import gleam/string
import pachinko/payload.{
  TraceContext, TraceparentCharacters, TraceparentLength, TracestateCharacters,
  TracestateLength,
}

// Base64: docs/reference/http-api.md, "Field encodings", and ruling O27. The
// worked values are the test vectors of RFC 4648, section 10.

pub fn standard_base64_decodes_test() -> Nil {
  assert payload.decode_base64("") == Ok(<<>>)
  assert payload.decode_base64("Zg==") == Ok(<<"f">>)
  // RFC 4648 writes these two bytes as letters.
  assert payload.decode_base64("Zm8=") == Ok(<<0x66, 0x6f>>)
  assert payload.decode_base64("Zm9v") == Ok(<<"foo">>)
  assert payload.decode_base64("Zm9vYmFy") == Ok(<<"foobar">>)
  assert payload.decode_base64("+/+/") == Ok(<<0xfb, 0xff, 0xbf>>)
}

pub fn any_other_base64_is_refused_test() -> Nil {
  let refused = [
    // No padding, too little of it, too much of it, or only padding.
    "Zg", "Zg=", "Zm8", "Zm9v=", "Zm9v====", "=", "====",
    // The URL-safe alphabet, and characters of no alphabet.
    "-_-_", "Zm9*", "Zm9é",
    // White space at the start, at the end and inside.
    " Zm9v", "Zm9v ", "Zm9v\n", "Zm9v\r\n", "Zm\t9v", "Zg =", "Z g=", "Zg= =",
    // Pad bits that are not zero.
    "AB==", "AAB=", "Zh==",
  ]
  assert list.filter(refused, fn(text) {
      payload.decode_base64(text) != Error(Nil)
    })
    == []
}

pub fn all_256_byte_values_survive_base64_test() -> Nil {
  // From Python: base64.b64encode(bytes(range(256))).
  let text =
    string.concat([
      "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8gISIjJCUmJygpKissLS4v",
      "MDEyMzQ1Njc4OTo7PD0+P0BBQkNERUZHSElKS0xNTk9QUVJTVFVWV1hZWltcXV5f",
      "YGFiY2RlZmdoaWprbG1ub3BxcnN0dXZ3eHl6e3x9fn+AgYKDhIWGh4iJiouMjY6P",
      "kJGSk5SVlpeYmZqbnJ2en6ChoqOkpaanqKmqq6ytrq+wsbKztLW2t7i5uru8vb6/",
      "wMHCw8TFxsfIycrLzM3Oz9DR0tPU1dbX2Nna29zd3t/g4eLj5OXm5+jp6uvs7e7v",
      "8PHy8/T19vf4+fr7/P3+/w==",
    ])
  let assert Ok(bytes) = payload.decode_base64(text)
  assert bytes == bytes_from(0)
  assert payload.encode_base64(bytes) == text
}

fn bytes_from(first: Int) -> BitArray {
  case first {
    256 -> <<>>
    _ -> <<first, bytes_from(first + 1):bits>>
  }
}

// Trace context: each row of docs/reference/http-api.md, "Trace context".

pub fn traceparent_holds_1_to_128_bytes_test() -> Nil {
  assert check(parent: "", state: None) == Error(TraceparentLength)
  assert check(parent: "a", state: None) == Ok(Nil)
  assert check(parent: string.repeat("a", 128), state: None) == Ok(Nil)
  assert check(parent: string.repeat("a", 129), state: None)
    == Error(TraceparentLength)
}

pub fn tracestate_holds_0_to_512_bytes_test() -> Nil {
  assert check(parent: "a", state: Some("")) == Ok(Nil)
  assert check(parent: "a", state: Some(string.repeat("a", 512))) == Ok(Nil)
  assert check(parent: "a", state: Some(string.repeat("a", 513)))
    == Error(TracestateLength)
}

pub fn traceparent_is_printable_ascii_test() -> Nil {
  assert check(parent: " ~", state: None) == Ok(Nil)
  assert list.map(["\t", "\u{1f}", "\u{7f}", "é", "a\n"], fn(parent) {
      check(parent:, state: None)
    })
    == list.repeat(Error(TraceparentCharacters), times: 5)
}

pub fn tracestate_is_printable_ascii_or_tab_test() -> Nil {
  assert check(parent: "a", state: Some("\t ~")) == Ok(Nil)
  assert list.map(["\u{8}", "\n", "\u{1f}", "\u{7f}", "é"], fn(state) {
      check(parent: "a", state: Some(state))
    })
    == list.repeat(Error(TracestateCharacters), times: 5)
}

pub fn a_length_counts_bytes_and_not_characters_test() -> Nil {
  // 65 characters of two bytes each.
  assert check(parent: string.repeat("é", 65), state: None)
    == Error(TraceparentLength)
}

pub fn w3c_syntax_is_not_checked_test() -> Nil {
  assert check(parent: "no traceparent", state: Some(",,,=")) == Ok(Nil)
}

fn check(
  parent parent: String,
  state state: option.Option(String),
) -> Result(Nil, payload.TraceFault) {
  payload.check_trace_context(TraceContext(
    traceparent: parent,
    tracestate: state,
  ))
}
