import gleam/bit_array
import gleam/int
import gleam/list
import gleam/option.{None, Some}
import gleam/string
import gleam/string_tree
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{Payload, TraceContext}
import pachinko/record_name.{RecordName}
import pachinko/wire.{
  type Headers, type Publish, type Refusal, type Reply, BadRequest, Batch,
  BodyTooLarge, EqualRank, LeaseAction, LeaseNotActive, LeaseNotYours,
  MarkConflict, NoPocket, NotReady, NothingClaimed, PayloadTooLarge, Publish,
  Pull, RecordNotHeld, ReplyRecord, RequestTimeout, RowEqualRank, RowPublished,
  Settlement, TooManyRows,
}

// Requests and replies: docs/reference/http-api.md.

const json = [#("content-type", <<"application/json">>)]

const id_text = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"

// -------------------------------------------------------- PUT /records/... ---

pub fn a_publish_is_decoded_test() -> Nil {
  let body =
    "{\"rank\":-5,\"payload\":\"aGVsbG8=\",\"trace_context\":{\"traceparent\":\"tp\",\"tracestate\":\"ts\"}}"
  assert put(path: "my-bucket/2026/receipt.pdf", body:)
    == Ok(Publish(
      name: RecordName("my-bucket/2026", "receipt.pdf"),
      rank: -5,
      payload: Payload(<<"hello">>, Some(TraceContext("tp", Some("ts")))),
    ))
}

pub fn the_trace_context_may_be_absent_or_null_test() -> Nil {
  let none =
    Ok(Publish(RecordName("a", "k"), rank: 1, payload: Payload(<<>>, None)))
  assert put(path: "a/k", body: "{\"rank\":1,\"payload\":\"\"}") == none
  assert put(
      path: "a/k",
      body: "{\"rank\":1,\"payload\":\"\",\"trace_context\":null}",
    )
    == none
}

pub fn the_tracestate_may_be_absent_and_not_null_test() -> Nil {
  let assert Ok(publish) = put_trace("{\"traceparent\":\"tp\"}")
  assert publish.payload.trace_context == Some(TraceContext("tp", None))
  let refused =
    put_trace("{\"traceparent\":\"tp\",\"tracestate\":null}") |> answer
  assert refused.0 == "400 bad_request"
  assert string.contains(refused.1, "tracestate")
}

pub fn a_trace_context_of_a_wrong_shape_is_refused_test() -> Nil {
  let shapes = [
    "{}", "[]", "\"tp\"", "1", "{\"traceparent\":null}", "{\"traceparent\":1}",
    "{\"traceparent\":\"tp\",\"tracestate\":1}",
    "{\"traceparent\":\"tp\",\"baggage\":\"\"}",
    "{\"traceparent\":\"tp\",\"traceparent\":\"tp\"}",
  ]
  assert list.map(shapes, fn(shape) { answer(put_trace(shape)).0 })
    == list.map(shapes, fn(_shape) { "400 bad_request" })
}

pub fn a_trace_context_out_of_bounds_is_refused_test() -> Nil {
  let broken = [
    "{\"traceparent\":\"\"}",
    "{\"traceparent\":\"" <> string.repeat("a", 129) <> "\"}",
    "{\"traceparent\":\"\\t\"}",
    "{\"traceparent\":\"é\"}",
    "{\"traceparent\":\"a\",\"tracestate\":\""
      <> string.repeat("a", 513)
      <> "\"}",
    "{\"traceparent\":\"a\",\"tracestate\":\"\\n\"}",
  ]
  assert list.map(broken, fn(text) { answer(put_trace(text)).0 })
    == list.map(broken, fn(_text) { "400 bad_request" })
}

pub fn a_rank_is_an_exact_signed_64_bit_integer_test() -> Nil {
  let ranks = [
    -9_223_372_036_854_775_808, -1, 0, 9_007_199_254_740_993,
    9_223_372_036_854_775_807,
  ]
  assert list.map(ranks, fn(rank) { put_rank(int.to_string(rank)) })
    == list.map(ranks, fn(rank) {
      Ok(Publish(RecordName("a", "k"), rank:, payload: Payload(<<>>, None)))
    })
  let refused = [
    "-9223372036854775809", "9223372036854775808", "1000000000000000000000",
    "-0", "\"1\"", "1.0", "1e3", "null", "true", "[1]",
  ]
  assert list.map(refused, fn(rank) { answer(put_rank(rank)).0 })
    == list.map(refused, fn(_rank) { "400 bad_request" })
}

pub fn a_body_of_a_wrong_shape_is_refused_test() -> Nil {
  let bodies = [
    "", "[]", "null", "{}", "{\"rank\":1}", "{\"payload\":\"\"}",
    "{\"rank\":1,\"payload\":null}", "{\"rank\":1,\"payload\":1}",
    "{\"rank\":1,\"payload\":\"\",\"ttl\":1}",
    // The path holds the name of a single publish.
    "{\"rank\":1,\"payload\":\"\",\"pocket_key\":\"a\"}",
    "{\"rank\":1,\"rank\":1,\"payload\":\"\"}",
    "{\"rank\":1,\"payload\":\"\"} x",
  ]
  assert list.map(bodies, fn(body) { answer(put(path: "a/k", body:)).0 })
    == list.map(bodies, fn(_body) { "400 bad_request" })
}

pub fn a_message_names_the_field_test() -> Nil {
  let named = [
    #("{\"payload\":\"\"}", "rank"),
    #("{\"rank\":1}", "payload"),
    #("{\"rank\":\"1\",\"payload\":\"\"}", "rank"),
    #("{\"rank\":1,\"payload\":\"\",\"ttl\":1}", "ttl"),
    #("{\"rank\":1,\"payload\":\"\",\"rank\":2}", "rank"),
  ]
  assert list.filter(named, fn(row) {
      let message = answer(put(path: "a/k", body: row.0)).1
      !string.contains(message, row.1)
    })
    == []
}

pub fn a_path_without_a_valid_name_is_refused_test() -> Nil {
  let paths = ["", "k1", "a/x%2Fy", "a/%GG", "a/%FF", "a//k", "a/..", "a/%0A"]
  assert list.map(paths, fn(path) { answer(put(path:, body: good_body)).0 })
    == list.map(paths, fn(_path) { "400 bad_request" })
}

pub fn a_payload_may_be_as_large_as_its_limit_test() -> Nil {
  // put/2 allows 10 bytes.
  let body = fn(bytes: Int) -> String {
    let payload =
      payload.encode_base64(bit_array.from_string(string.repeat("x", bytes)))
    "{\"rank\":1,\"payload\":\"" <> payload <> "\"}"
  }
  let assert Ok(_publish) = put(path: "a/k", body: body(10))
  assert answer(put(path: "a/k", body: body(11))).0 == "413 payload_too_large"
}

// ----------------------------------------------------------- content type ---

pub fn a_json_content_type_is_accepted_test() -> Nil {
  let accepted = [
    "application/json", "Application/JSON", "application/json;charset=utf-8",
    "application/json \t;\t Charset=UTF-8",
    "application/json; charset=\"UTF-8\"",
  ]
  assert list.filter(accepted, fn(value) {
      let headers = [
        #("accept", <<"text/plain">>),
        #("content-type", <<value:utf8>>),
      ]
      answer(put_with(headers:)).0 != "accepted"
    })
    == []
}

pub fn any_other_content_type_is_refused_test() -> Nil {
  let one = #("content-type", <<"application/json">>)
  let refused: List(Headers) = [
    [],
    [#("accept", <<"application/json">>)],
    [one, one],
    [one, #("content-type", <<"text/plain">>)],
    [#("content-type", <<"application/json", 0xff>>)],
    ..list.map(
      [
        "", "text/plain", "application/json5", "application/problem+json",
        "application/json;", "application/json; ;charset=utf-8",
        "application/json; charset=latin1", "application/json; charset=",
        "application/json; charset = utf-8", "application/json; charset='utf-8'",
        "application/json; charset=utf-8; charset=utf-8",
        "application/json; version=1",
        // How cowboy joins two headers.
        "application/json, application/json", "application/json\u{a0}",
        "application/json\n",
      ],
      fn(value) { [#("content-type", <<value:utf8>>)] },
    )
  ]
  assert list.filter(refused, fn(headers) {
      answer(put_with(headers:)).0 != "400 bad_request"
    })
    == []
}

// The listener passes the bytes of a path on as a `String` that nobody checked.
pub fn a_path_that_is_no_utf8_is_refused_test() -> Nil {
  let slash_name = unchecked(<<"a/", 0xff>>)
  assert answer(put(path: slash_name, body: good_body)).0 == "400 bad_request"
  let id = unchecked(<<0xff>>)
  assert answer(wire.decode_consumer_id(id)).0 == "400 bad_request"
  assert answer(act(id:, body: "{\"consumer_id\":\"c\"}")).0
    == "400 bad_request"
}

@external(erlang, "gleam_stdlib", "identity")
fn unchecked(bytes: BitArray) -> String

// Each route that has a body checks the header before the body.
pub fn every_route_with_a_body_needs_the_content_type_test() -> Nil {
  let wrong: List(Headers) = [[], [#("content-type", <<"text/plain">>)]]
  use headers <- list.each(wrong)
  let body = <<"x">>
  let answers = [
    answer(wire.decode_publish(
      raw_name: "k",
      headers:,
      body:,
      max_payload_bytes: 10,
    )),
    answer(wire.decode_publish_batch(
      headers:,
      body:,
      max_batch_rows: 20,
      max_payload_bytes: 10,
    )),
    answer(wire.decode_pull(raw_consumer_id: "%", headers:, body:)),
    answer(wire.decode_settlement(raw_lease_id: "x", headers:, body:)),
    answer(wire.decode_lease_action(raw_lease_id: "x", headers:, body:)),
  ]
  assert list.length(answers) == 5
  assert list.filter(answers, fn(answer) {
      answer.0 != "400 bad_request"
      || !string.contains(answer.1, "Content-Type")
    })
    == []
}

// ---------------------------------------------------------- POST /records ---

pub fn a_batch_is_decoded_in_row_order_test() -> Nil {
  let rows = [
    row([]),
    "{\"pocket_key\":\"é\",\"record_key\":\"e\u{301}\",\"rank\":2,\"payload\":\"AA==\",\"trace_context\":{\"traceparent\":\"tp\"}}",
  ]
  assert post(rows)
    == Ok([
      Publish(RecordName("a", "k"), rank: 1, payload: Payload(<<>>, None)),
      Publish(
        RecordName("é", "e\u{301}"),
        rank: 2,
        payload: Payload(<<0>>, Some(TraceContext("tp", None))),
      ),
    ])
}

pub fn a_batch_has_at_most_its_limit_of_rows_test() -> Nil {
  // post/1 allows 20 rows, which is more than the nesting limit of the reader.
  let assert Ok(publishes) = post(list.repeat(row([]), times: 20))
  assert list.length(publishes) == 20
  assert answer(post(list.repeat(row([]), times: 21))).0 == "413 too_many_rows"
}

pub fn a_batch_of_a_wrong_shape_is_refused_test() -> Nil {
  let bodies = [
    "{\"records\":[]}",
    "{}",
    "[]",
    "{\"records\":{}}",
    "{\"records\":null}",
    "{\"records\":[1]}",
    "{\"records\":[null]}",
    "{\"records\":[{}]}",
    "{\"records\":[" <> row([]) <> "],\"atomic\":true}",
    "{\"records\":[" <> row([]) <> "],\"records\":[]}",
    "{\"records\":["
      <> row([#("record_key", "\"k\",\"record_key\":\"k\"")])
      <> "]}",
  ]
  assert list.map(bodies, fn(body) { answer(post_body(body)).0 })
    == list.map(bodies, fn(_body) { "400 bad_request" })
}

pub fn each_field_of_a_row_is_checked_test() -> Nil {
  let broken = [
    #("pocket_key", "1"),
    #("record_key", "null"),
    #("rank", "1.0"),
    #("rank", "9223372036854775808"),
    #("payload", "{}"),
    #("trace_context", "1"),
    #("trace_context", "{}"),
    #("other", "1"),
  ]
  assert list.filter(broken, fn(field) {
      let answer = answer(post([row([]), row([field])]))
      answer.0 != "400 bad_request"
      || !string.contains(answer.1, "records[1]")
      || !string.contains(answer.1, field.0)
    })
    == []
}

// docs/reference/http-api.md, "Order of checks": a check names the first bad row,
// whether the JSON itself is at fault or what it says.
pub fn a_fault_in_the_json_of_a_row_names_the_row_test() -> Nil {
  let faults = [
    #(row([#("rank", "1,\"rank\":1")]), "twice"),
    #(row([#("rank", "-0")]), "-0"),
    #(
      row([#("trace_context", "{\"traceparent\":\"a\",\"traceparent\":\"a\"}")]),
      "twice",
    ),
    #(row([#("trace_context", "{\"traceparent\":-0}")]), "-0"),
    #(row([#("trace_context", "{\"traceparent\":{}}")]), "nested"),
    #(row([#("rank", "[1]")]), "array"),
    #(row([#("a", "1"), #("b", "1")]), "fields"),
    #("x", "JSON"),
  ]
  use #(faulty, word) <- list.each(faults)
  // After a good row, and before another faulty one.
  let named = answer(post([row([]), faulty, row([#("rank", "-0")])]))
  assert named.0 == "400 bad_request"
  assert string.contains(named.1, "records[1]")
  assert string.contains(named.1, word)
  // A fault of another kind in an earlier row wins.
  let first = answer(post(["{}", faulty]))
  assert string.contains(first.1, "records[0]")
  let first = answer(post([row([#("rank", "1.0")]), faulty]))
  assert string.contains(first.1, "records[0]")
}

pub fn the_payload_limit_of_a_batch_is_exact_test() -> Nil {
  // post/1 allows 10 bytes: "aaaaaaaaaa", and then one more.
  let assert Ok(_publishes) =
    post([row([#("payload", "\"YWFhYWFhYWFhYQ==\"")])])
  assert answer(post([row([#("payload", "\"YWFhYWFhYWFhYWE=\"")])])).0
    == "413 payload_too_large"
}

// ---------------------------------------------------------- order of checks ---

/// A fault in a row, by the check that finds it, with its code and how the
/// message names the second row.
fn row_faults() -> List(#(Int, #(String, String), String, String)) {
  [
    #(2, #("rank", "9223372036854775808"), "400 bad_request", "records[1]"),
    #(4, #("pocket_key", "\"a//b\""), "400 bad_request", "row 2"),
    #(5, #("payload", "\"AB==\""), "400 bad_request", "row 2"),
    #(6, #("payload", "\"YWFhYWFhYWFhYWE=\""), "413 payload_too_large", "row 2"),
    #(
      7,
      #("trace_context", "{\"traceparent\":\"\"}"),
      "400 bad_request",
      "row 2",
    ),
  ]
}

pub fn an_earlier_check_on_a_later_row_wins_test() -> Nil {
  use earlier <- list.each(row_faults())
  use later <- list.each(row_faults())
  case earlier.0 < later.0 {
    False -> Nil
    True -> {
      let answer = answer(post([row([later.1]), row([earlier.1])]))
      assert answer.0 == earlier.2
      assert string.contains(answer.1, earlier.3)
    }
  }
}

pub fn the_first_bad_row_of_a_check_is_named_test() -> Nil {
  use fault <- list.each(row_faults())
  let answer = answer(post([row([]), row([fault.1]), row([fault.1])]))
  assert answer.0 == fault.2
  assert string.contains(answer.1, fault.3)
}

pub fn the_row_count_stands_between_shape_and_names_test() -> Nil {
  let rows = list.repeat(row([#("pocket_key", "\"\"")]), times: 21)
  assert answer(post(rows)).0 == "413 too_many_rows"
  // The shape of a row beyond the limit is still check 2.
  let answer = answer(post(list.append(rows, [row([#("rank", "-1.5")])])))
  assert answer.0 == "400 bad_request"
  assert string.contains(answer.1, "records[21]")
}

pub fn a_single_publish_runs_its_checks_in_order_test() -> Nil {
  let body = fn(rank: String, payload: String, parent: String) -> String {
    "{\"rank\":"
    <> rank
    <> ",\"payload\":\""
    <> payload
    <> "\",\"trace_context\":{\"traceparent\":\""
    <> parent
    <> "\"}}"
  }
  let eleven_bytes = "YWFhYWFhYWFhYWE="
  // The content type, then the shape.
  let refused =
    wire.decode_publish(
      raw_name: "k",
      headers: [],
      body: <<"{">>,
      max_payload_bytes: 10,
    )
  assert string.contains(answer(refused).1, "Content-Type")
  // Each line leaves out the fault that won the line before.
  let steps = [
    #("a%2Fk", body("-0", "AB==", ""), "400 bad_request", "-0"),
    #("a%2Fk", body("1.0", "AB==", ""), "400 bad_request", "rank"),
    #("a%2Fk", body("1", "AB==", ""), "400 bad_request", "slash"),
    #("a/..", body("1", "AB==", ""), "400 bad_request", "record_key"),
    #("a/k", body("1", "AB==", ""), "400 bad_request", "base64"),
    #("a/k", body("1", eleven_bytes, ""), "413 payload_too_large", "11"),
    #("a/k", body("1", "", ""), "400 bad_request", "traceparent"),
  ]
  assert list.filter(steps, fn(step) {
      let answer = answer(put(path: step.0, body: step.1))
      answer.0 != step.2 || !string.contains(answer.1, step.3)
    })
    == []
}

// -------------------------------------------------------- consumers, leases ---

pub fn a_pull_is_decoded_test() -> Nil {
  assert pull(id: "a%2Fb", body: "{\"limit\":100}") == Ok(Pull("a/b", 100))
  assert pull(id: "", body: "{\"limit\":1}") == Ok(Pull("", 1))
}

pub fn a_limit_is_any_signed_64_bit_integer_test() -> Nil {
  let limits = [-9_223_372_036_854_775_808, -1, 0, 9_223_372_036_854_775_807]
  assert list.map(limits, fn(limit) {
      pull(id: "c", body: "{\"limit\":" <> int.to_string(limit) <> "}")
    })
    == list.map(limits, fn(limit) { Ok(Pull("c", limit)) })
  let refused = [
    "{\"limit\":-9223372036854775809}", "{\"limit\":9223372036854775808}",
    "{\"limit\":-0}", "{\"limit\":1.0}", "{\"limit\":1e3}", "{\"limit\":\"1\"}",
    "{\"limit\":null}", "{}", "{\"limit\":1,\"consumer_id\":\"c\"}",
  ]
  assert list.map(refused, fn(body) { answer(pull(id: "c", body:)).0 })
    == list.map(refused, fn(_body) { "400 bad_request" })
}

pub fn the_body_of_a_pull_is_checked_before_its_path_test() -> Nil {
  let shape = answer(pull(id: "%GG", body: "{}"))
  assert shape.0 == "400 bad_request"
  assert string.contains(shape.1, "limit")
  let path = answer(pull(id: "%GG", body: "{\"limit\":1}"))
  assert path.0 == "400 bad_request"
  assert string.contains(path.1, "consumer_id")
}

pub fn a_lease_read_has_only_its_consumer_id_to_check_test() -> Nil {
  assert wire.decode_consumer_id("%00a+b") == Ok("\u{0}a+b")
  assert answer(wire.decode_consumer_id("%FF")).0 == "400 bad_request"
}

pub fn an_ack_or_nack_takes_any_keys_test() -> Nil {
  let body =
    "{\"consumer_id\":\"\",\"pocket_key\":\"a//b\",\"record_key\":\"..\"}"
  assert settle(id: id_text, body:)
    == Ok(Settlement(id(id_text), "", RecordName("a//b", "..")))
}

pub fn an_ack_or_nack_needs_each_field_test() -> Nil {
  let bodies = [
    #("{\"consumer_id\":\"c\",\"record_key\":\"k\"}", "pocket_key"),
    #("{\"consumer_id\":\"c\",\"pocket_key\":\"a\"}", "record_key"),
    #("{\"pocket_key\":\"a\",\"record_key\":\"k\"}", "consumer_id"),
    #(
      "{\"consumer_id\":1,\"pocket_key\":\"a\",\"record_key\":\"k\"}",
      "consumer_id",
    ),
    #(
      "{\"consumer_id\":\"c\",\"pocket_key\":\"a\",\"record_key\":\"k\",\"rank\":1}",
      "rank",
    ),
  ]
  assert list.filter(bodies, fn(row) {
      // The bad lease id shows that check 2 comes first.
      let answer = answer(settle(id: "x", body: row.0))
      answer.0 != "400 bad_request" || !string.contains(answer.1, row.1)
    })
    == []
}

pub fn a_renew_or_release_is_decoded_test() -> Nil {
  assert act(id: id_text, body: "{\"consumer_id\":\"c\"}")
    == Ok(LeaseAction(id(id_text), "c"))
  let extra = "{\"consumer_id\":\"c\",\"pocket_key\":\"a\"}"
  assert string.contains(answer(act(id: "x", body: extra)).1, "pocket_key")
  assert string.contains(answer(act(id: "x", body: "{}")).1, "consumer_id")
}

pub fn only_the_form_of_a_lease_id_is_checked_test() -> Nil {
  let body = "{\"consumer_id\":\"c\"}"
  // Version 4: the queue answers lease_not_active.
  let version_4 = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
  assert act(id: version_4, body:) == Ok(LeaseAction(id(version_4), "c"))
  let refused = ["", "x", string.uppercase(id_text), id_text <> "0"]
  assert list.map(refused, fn(id) { answer(act(id:, body:)).0 })
    == list.map(refused, fn(_id) { "400 bad_request" })
  let keys = "{\"consumer_id\":\"c\",\"pocket_key\":\"a\",\"record_key\":\"k\"}"
  assert string.contains(answer(settle(id: "x", body: keys)).1, "lease_id")
}

// ---------------------------------------------------------------- replies ---

pub fn a_publish_answers_its_outcome_test() -> Nil {
  let outcomes = [wire.Created, wire.NewKey, wire.Superseded, wire.Stale]
  assert list.map(outcomes, fn(outcome) { text(wire.publish_reply(outcome)) })
    == [
      "200 {\"outcome\":\"created\"}", "200 {\"outcome\":\"new_key\"}",
      "200 {\"outcome\":\"superseded\"}", "200 {\"outcome\":\"stale\"}",
    ]
}

pub fn a_batch_answers_one_outcome_for_each_row_test() -> Nil {
  assert text(
      wire.publish_batch_reply([
        RowPublished(wire.Created),
        RowEqualRank,
        RowPublished(wire.Stale),
        RowPublished(wire.NewKey),
        RowPublished(wire.Superseded),
      ]),
    )
    == "200 {\"outcomes\":[\"created\",\"equal_rank\",\"stale\",\"new_key\",\"superseded\"]}"
}

pub fn a_pull_answers_the_batch_of_the_reference_test() -> Nil {
  // The example of "Replies", without its white space.
  assert text(
      wire.pull_reply(
        Batch(
          lease_id: id(id_text),
          pocket_key: "tenant-a",
          expires_at: 1_762_501_066_784,
          records: [ReplyRecord("k1", 1, Payload(<<"hello">>, None))],
        ),
      ),
    )
    == "200 {\"outcome\":\"batch\",\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\",\"pocket_key\":\"tenant-a\",\"expires_at\":1762501066784,\"records\":[{\"record_key\":\"k1\",\"rank\":1,\"payload\":\"aGVsbG8=\"}]}"
}

pub fn a_pull_may_answer_no_record_test() -> Nil {
  assert text(
      wire.pull_reply(
        Batch(
          lease_id: id(id_text),
          pocket_key: "a",
          expires_at: 0,
          records: [],
        ),
      ),
    )
    == "200 {\"outcome\":\"batch\",\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\",\"pocket_key\":\"a\",\"expires_at\":0,\"records\":[]}"
  assert text(wire.pull_reply(NoPocket)) == "200 {\"outcome\":\"no_pocket\"}"
  assert text(wire.pull_reply(NothingClaimed))
    == "200 {\"outcome\":\"nothing_claimed\"}"
}

pub fn a_pull_answers_the_trace_context_of_a_record_test() -> Nil {
  let with = fn(context: payload.TraceContext) -> String {
    text(
      wire.pull_reply(
        Batch(lease_id: id(id_text), pocket_key: "a", expires_at: 0, records: [
          ReplyRecord("k", 1, Payload(<<>>, Some(context))),
        ]),
      ),
    )
  }
  let record =
    "{\"record_key\":\"k\",\"rank\":1,\"payload\":\"\",\"trace_context\":"
  assert string.ends_with(
    with(TraceContext("tp", Some("ts"))),
    record <> "{\"traceparent\":\"tp\",\"tracestate\":\"ts\"}}]}",
  )
  assert string.ends_with(
    with(TraceContext("tp", None)),
    record <> "{\"traceparent\":\"tp\"}}]}",
  )
}

pub fn a_lease_answers_marks_and_no_outcome_test() -> Nil {
  let record = fn(key: String, context: option.Option(payload.TraceContext)) {
    ReplyRecord(key, 9_223_372_036_854_775_807, Payload(<<>>, context))
  }
  assert text(
      wire.lease_reply(
        lease_id: id(id_text),
        pocket_key: "a",
        expires_at: 5,
        records: [
          #(record("k1", None), wire.Unsettled),
          #(record("k2", Some(TraceContext("tp", None))), wire.Acked),
          #(record("k3", Some(TraceContext("tp", Some("")))), wire.Nacked),
        ],
      ),
    )
    == string.concat([
      "200 {\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\",\"pocket_key\":\"a\",\"expires_at\":5,\"records\":[",
      "{\"record_key\":\"k1\",\"rank\":9223372036854775807,\"payload\":\"\",\"mark\":\"unsettled\"},",
      "{\"record_key\":\"k2\",\"rank\":9223372036854775807,\"payload\":\"\",\"trace_context\":{\"traceparent\":\"tp\"},\"mark\":\"acked\"},",
      "{\"record_key\":\"k3\",\"rank\":9223372036854775807,\"payload\":\"\",\"trace_context\":{\"traceparent\":\"tp\",\"tracestate\":\"\"},\"mark\":\"nacked\"}]}",
    ])
}

pub fn a_lease_action_answers_its_result_test() -> Nil {
  assert text(wire.expires_at_reply(1_762_501_066_784))
    == "200 {\"expires_at\":1762501066784}"
  assert text(wire.release_reply(pocket: wire.Queued, lease_id: id(id_text)))
    == "200 {\"pocket\":\"queued\",\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\"}"
  assert text(wire.release_reply(pocket: wire.Idle, lease_id: id(id_text)))
    == "200 {\"pocket\":\"idle\",\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\"}"
}

pub fn text_is_escaped_and_not_normalised_test() -> Nil {
  let record = ReplyRecord("e\u{301}é\"\\\u{1}", -1, Payload(<<>>, None))
  let batch =
    Batch(lease_id: id(id_text), pocket_key: "a", expires_at: 0, records: [
      record,
    ])
  assert string.contains(
    text(wire.pull_reply(batch)),
    "\"e\u{301}é\\\"\\\\\\u0001\",\"rank\":-1",
  )
}

pub fn each_refusal_has_its_status_and_code_test() -> Nil {
  let name = RecordName("a", "k")
  let refusals = [
    #(BadRequest(""), "400 bad_request"),
    #(LeaseNotYours, "403 lease_not_yours"),
    #(RecordNotHeld(name), "404 record_not_held"),
    #(RequestTimeout, "408 request_timeout"),
    #(EqualRank(name, rank: 1), "409 equal_rank"),
    #(LeaseNotActive, "409 lease_not_active"),
    #(MarkConflict(name), "409 mark_conflict"),
    #(BodyTooLarge(1), "413 body_too_large"),
    #(PayloadTooLarge(""), "413 payload_too_large"),
    #(TooManyRows(""), "413 too_many_rows"),
    #(NotReady(wire.Starting), "503 not_ready"),
  ]
  assert list.map(refusals, fn(row) { answer(Error(row.0)).0 })
    == list.map(refusals, fn(row) { row.1 })
}

pub fn a_refusal_of_the_queue_has_a_message_of_its_own_test() -> Nil {
  let name = RecordName("a", "k")
  let messages =
    list.map(
      [
        LeaseNotYours,
        LeaseNotActive,
        RecordNotHeld(name),
        RequestTimeout,
        EqualRank(name, rank: 1),
        MarkConflict(name),
        BodyTooLarge(1),
      ],
      fn(refusal) {
        let body = text(wire.refusal_reply(refusal))
        let assert Ok(#(_error, message)) =
          string.split_once(body, on: "\"message\":")
        message
      },
    )
  assert !list.contains(messages, "\"\"}")
  assert list.unique(messages) == messages
}

pub fn not_ready_says_why_test() -> Nil {
  let reasons = [
    wire.Starting, wire.Restarting, wire.Stopping, wire.OutcomeUnknown,
  ]
  assert list.map(reasons, fn(reason) {
      text(wire.refusal_reply(NotReady(reason)))
    })
    == [
      "503 {\"error\":\"not_ready\",\"message\":\"starting\"}",
      "503 {\"error\":\"not_ready\",\"message\":\"restarting\"}",
      "503 {\"error\":\"not_ready\",\"message\":\"stopping\"}",
      "503 {\"error\":\"not_ready\",\"message\":\"board failed before replying; outcome unknown\"}",
    ]
}

pub fn a_refusal_quotes_the_keys_and_cuts_a_long_one_test() -> Nil {
  let name = RecordName("a/b", string.repeat("é", 513))
  let refusals = [
    RecordNotHeld(name),
    EqualRank(name, rank: 1),
    MarkConflict(name),
  ]
  // 512 characters of 2 bytes are 1,024 bytes.
  let quoted =
    "pocket_key \\\"a/b\\\", record_key \\\""
    <> string.repeat("é", 512)
    <> "\\\" (1026 bytes)"
  assert list.filter(refusals, fn(refusal) {
      !string.contains(text(wire.refusal_reply(refusal)), quoted)
    })
    == []
}

pub fn a_reply_says_that_it_is_json_test() -> Nil {
  assert wire.expires_at_reply(1).content_type == "application/json"
  assert wire.refusal_reply(RequestTimeout).content_type == "application/json"
}

// ---------------------------------------------------------------- helpers ---

const good_body = "{\"rank\":1,\"payload\":\"\"}"

fn put(path path: String, body body: String) -> Result(Publish, Refusal) {
  wire.decode_publish(
    raw_name: path,
    headers: json,
    body: <<body:utf8>>,
    max_payload_bytes: 10,
  )
}

fn put_with(headers headers: Headers) -> Result(Publish, Refusal) {
  wire.decode_publish(
    raw_name: "a/k",
    headers:,
    body: <<good_body:utf8>>,
    max_payload_bytes: 10,
  )
}

fn put_rank(rank: String) -> Result(Publish, Refusal) {
  put(path: "a/k", body: "{\"rank\":" <> rank <> ",\"payload\":\"\"}")
}

fn put_trace(context: String) -> Result(Publish, Refusal) {
  put(
    path: "a/k",
    body: "{\"rank\":1,\"payload\":\"\",\"trace_context\":" <> context <> "}",
  )
}

/// A valid row, with the given fields in place of its own or beside them.
fn row(changes: List(#(String, String))) -> String {
  let fields = [
    #("pocket_key", "\"a\""),
    #("record_key", "\"k\""),
    #("rank", "1"),
    #("payload", "\"\""),
  ]
  let fields =
    list.fold(over: changes, from: fields, with: fn(fields, change) {
      list.key_set(fields, change.0, change.1)
    })
    |> list.map(fn(field) { "\"" <> field.0 <> "\":" <> field.1 })
  "{" <> string.join(fields, with: ",") <> "}"
}

fn post(rows: List(String)) -> Result(List(Publish), Refusal) {
  post_body("{\"records\":[" <> string.join(rows, with: ",") <> "]}")
}

fn post_body(body: String) -> Result(List(Publish), Refusal) {
  wire.decode_publish_batch(
    headers: json,
    body: <<body:utf8>>,
    max_batch_rows: 20,
    max_payload_bytes: 10,
  )
}

fn pull(id id: String, body body: String) -> Result(wire.Pull, Refusal) {
  wire.decode_pull(raw_consumer_id: id, headers: json, body: <<body:utf8>>)
}

fn settle(
  id id: String,
  body body: String,
) -> Result(wire.Settlement, Refusal) {
  wire.decode_settlement(raw_lease_id: id, headers: json, body: <<body:utf8>>)
}

fn act(id id: String, body body: String) -> Result(wire.LeaseAction, Refusal) {
  wire.decode_lease_action(raw_lease_id: id, headers: json, body: <<body:utf8>>)
}

/// "accepted", or the status and code of a refusal, and its JSON body.
fn answer(result: Result(a, Refusal)) -> #(String, String) {
  case result {
    Ok(_value) -> #("accepted", "")
    Error(refusal) -> {
      let reply = wire.refusal_reply(refusal)
      let body = string_tree.to_string(reply.body)
      let assert ["{", "error", ":", code, ..] = string.split(body, on: "\"")
      #(int.to_string(reply.status) <> " " <> code, body)
    }
  }
}

fn text(reply: Reply) -> String {
  int.to_string(reply.status) <> " " <> string_tree.to_string(reply.body)
}

fn id(text: String) -> LeaseId {
  let assert Ok(id) = lease_id.parse(text)
  id
}
