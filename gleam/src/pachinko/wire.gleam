//// The JSON forms of docs/reference/http-api.md: requests in, replies out.
////
//// A decoder runs the checks 2 to 7 of "Order of checks" that its route has, and
//// the first failing one is the answer. Check 1, readiness, the routes, and
//// answers without a JSON body belong to the HTTP layer. So does the step from an
//// answer of the board to the types of this module.

import gleam/bit_array
import gleam/bool
import gleam/dict.{type Dict}
import gleam/int
import gleam/json.{type Json}
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/result
import gleam/string
import gleam/string_tree.{type StringTree}
import pachinko/json_reader.{
  type JsonFault, type JsonValue, type Rows, ArrayFound, DuplicateField,
  JsonInteger, JsonNull, JsonObject, JsonString, NegativeZero, NoRows,
  NotAnObject, NotJson, Rows, TooDeep, TooManyFields, TrailingData, UnknownField,
}
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{
  type Payload, type TraceContext, Payload, TraceContext, TraceparentCharacters,
  TraceparentLength, TracestateCharacters, TracestateLength,
}
import pachinko/rank.{type Rank}
import pachinko/record_name.{type RecordName, RecordName}

// ------------------------------------------------------------- refusals ---

/// Each error of docs/reference/http-api.md, "Error codes".
pub type Refusal {
  BadRequest(message: String)
  LeaseNotYours
  RecordNotHeld(name: RecordName)
  RequestTimeout
  EqualRank(name: RecordName, rank: Rank)
  LeaseNotActive
  MarkConflict(name: RecordName)
  BodyTooLarge(max_body_bytes: Int)
  PayloadTooLarge(message: String)
  TooManyRows(message: String)
  NotReady(reason: NotReadyReason)
}

pub type NotReadyReason {
  Starting
  /// The board failed and a new one is not up yet (ruling O7).
  Restarting
  Stopping
  /// The board failed with the command in its hands (ruling O5).
  OutcomeUnknown
}

// ------------------------------------------------------------- requests ---

/// The header fields as pachinko/listener passes them on: names in lower case,
/// and values that may be no UTF-8.
pub type Headers =
  List(#(String, BitArray))

/// One publish, with a valid name and a valid rank.
pub type Publish {
  Publish(name: RecordName, rank: Rank, payload: Payload)
}

pub type Pull {
  Pull(consumer_id: String, limit: Int)
}

/// An ack or a nack. Nobody checked its name, which the lease judges.
pub type Settlement {
  Settlement(lease_id: LeaseId, consumer_id: String, name: RecordName)
}

/// A renew or a release.
pub type LeaseAction {
  LeaseAction(lease_id: LeaseId, consumer_id: String)
}

/// A row after check 2. `label` is what the messages of the later checks start
/// with, and is empty for a single publish.
type Row {
  Row(label: String, name: RecordName, version: Version)
}

/// The fields that both publish routes have.
type Version {
  Version(rank: Rank, payload: String, trace_context: Option(TraceContext))
}

/// `PUT /records/{*name}`. `raw_name` is the raw path after `/records/`.
pub fn decode_publish(
  raw_name raw_name: String,
  headers headers: Headers,
  body body: BitArray,
  max_payload_bytes max_payload_bytes: Int,
) -> Result(Publish, Refusal) {
  use value <- result.try(read_body(headers:, body:))
  use fields <- result.try(
    object(from: value, at: "body", known: ["rank", "payload", "trace_context"]),
  )
  use version <- result.try(version(in: fields, at: "body"))
  use name <- result.try(
    record_name.split_put_path(raw_name)
    |> result.map_error(fn(fault) {
      BadRequest(record_name.describe_path_fault(fault))
    }),
  )
  let row = Row(label: "", name:, version:)
  use _ <- result.try(check_name(row))
  use decoded <- result.try(decode_payload(row))
  use _ <- result.try(check_payload_size(decoded, max: max_payload_bytes))
  to_publish(decoded)
}

/// `POST /records`. Each check goes over every row before the next one starts.
pub fn decode_publish_batch(
  headers headers: Headers,
  body body: BitArray,
  max_batch_rows max_batch_rows: Int,
  max_payload_bytes max_payload_bytes: Int,
) -> Result(List(Publish), Refusal) {
  use _ <- result.try(check_content_type(headers))
  use rows <- result.try(read_rows(body, keep: max_batch_rows))
  use _ <- result.try(check_row_count(rows, max: max_batch_rows))
  let rows = rows.kept
  use _ <- result.try(list.try_each(rows, check_name))
  use decoded <- result.try(list.try_map(rows, decode_payload))
  use _ <- result.try(
    list.try_each(decoded, check_payload_size(_, max: max_payload_bytes)),
  )
  list.try_map(decoded, to_publish)
}

/// `POST /consumers/{consumer_id}/pull`. `raw_consumer_id` is the raw path
/// segment.
pub fn decode_pull(
  raw_consumer_id raw_consumer_id: String,
  headers headers: Headers,
  body body: BitArray,
) -> Result(Pull, Refusal) {
  use value <- result.try(read_body(headers:, body:))
  use fields <- result.try(object(from: value, at: "body", known: ["limit"]))
  use limit <- result.try(integer_field(in: fields, name: "limit", at: "body"))
  use consumer_id <- result.map(decode_consumer_id(raw_consumer_id))
  Pull(consumer_id:, limit:)
}

/// The consumer id of `GET /consumers/{consumer_id}/lease`, which is all that the
/// request says.
pub fn decode_consumer_id(raw_consumer_id: String) -> Result(String, Refusal) {
  record_name.decode_consumer_id(raw_consumer_id)
  |> result.map_error(fn(fault) {
    BadRequest("consumer_id " <> record_name.describe_escape_fault(fault))
  })
}

/// `POST /leases/{lease_id}/ack` and `/nack`. `raw_lease_id` is the raw path
/// segment.
pub fn decode_settlement(
  raw_lease_id raw_lease_id: String,
  headers headers: Headers,
  body body: BitArray,
) -> Result(Settlement, Refusal) {
  use value <- result.try(read_body(headers:, body:))
  use fields <- result.try(
    object(from: value, at: "body", known: [
      "consumer_id",
      "pocket_key",
      "record_key",
    ]),
  )
  use consumer_id <- result.try(string_field(
    in: fields,
    name: "consumer_id",
    at: "body",
  ))
  use name <- result.try(name_fields(in: fields, at: "body"))
  use lease_id <- result.map(decode_lease_id(raw_lease_id))
  Settlement(lease_id:, consumer_id:, name:)
}

/// `POST /leases/{lease_id}/renew` and `/release`. `raw_lease_id` is the raw
/// path segment.
pub fn decode_lease_action(
  raw_lease_id raw_lease_id: String,
  headers headers: Headers,
  body body: BitArray,
) -> Result(LeaseAction, Refusal) {
  use value <- result.try(read_body(headers:, body:))
  use fields <- result.try(
    object(from: value, at: "body", known: ["consumer_id"]),
  )
  use consumer_id <- result.try(string_field(
    in: fields,
    name: "consumer_id",
    at: "body",
  ))
  use lease_id <- result.map(decode_lease_id(raw_lease_id))
  LeaseAction(lease_id:, consumer_id:)
}

fn decode_lease_id(raw: String) -> Result(LeaseId, Refusal) {
  lease_id.parse(raw)
  |> result.replace_error(BadRequest(
    "lease_id must be a hyphenated lower-case UUID of 36 characters",
  ))
}

// -------------------------------------------- check 2: content type, shape ---

fn read_body(
  headers headers: Headers,
  body body: BitArray,
) -> Result(JsonValue, Refusal) {
  use _ <- result.try(check_content_type(headers))
  json_reader.read(body)
  |> result.map_error(fn(fault) {
    bad_request(at: "body", because: describe_json_fault(fault))
  })
}

/// Ruling O23: one header, `application/json`, and at most `charset=utf-8`.
fn check_content_type(headers: Headers) -> Result(Nil, Refusal) {
  let value = case list.key_filter(headers, "content-type") {
    [value] -> bit_array.to_string(value)
    _ -> Error(Nil)
  }
  let parts = case value {
    Ok(value) ->
      string.lowercase(value) |> string.split(on: ";") |> list.map(trim_blanks)
    Error(Nil) -> []
  }
  case parts {
    ["application/json"]
    | ["application/json", "charset=utf-8"]
    | ["application/json", "charset=\"utf-8\""] -> Ok(Nil)
    _ ->
      Error(BadRequest("the request needs one Content-Type: application/json"))
  }
}

/// Trims spaces and tabs. `string.trim` would take other white space too.
fn trim_blanks(text: String) -> String {
  case text {
    " " <> rest | "\t" <> rest -> trim_blanks(rest)
    _ -> trim_end_blanks(text)
  }
}

fn trim_end_blanks(text: String) -> String {
  let shorter =
    text
    |> string.remove_suffix(matching: " ")
    |> string.remove_suffix(matching: "\t")
  use <- bool.guard(when: shorter == text, return: text)
  trim_end_blanks(shorter)
}

fn describe_json_fault(fault: JsonFault) -> String {
  case fault {
    NotJson -> "is not valid JSON"
    TrailingData -> "goes on after its JSON value"
    DuplicateField(name:) ->
      "has the field " <> record_name.quote_key(name) <> " twice"
    NegativeZero -> "holds the number -0"
    TooDeep -> "is nested too deeply"
    TooManyFields -> "has more fields than any request"
    ArrayFound -> "holds an array where none belongs"
    NotAnObject -> "must be a JSON object"
    UnknownField(name:) -> has_unknown_field(name)
    NoRows -> "needs a non-empty array records"
  }
}

fn has_unknown_field(name: String) -> String {
  "has the unknown field " <> record_name.quote_key(name)
}

/// Check 2 of a batch, row by row, so that the first bad row ends the reading. It
/// still reads the rows over the limit, because their shape comes before their
/// count.
fn read_rows(body: BitArray, keep keep: Int) -> Result(Rows(Row), Refusal) {
  json_reader.read_rows(
    body,
    field: "records",
    keep:,
    row: fn(index, element) { batch_row(element, index:) },
    fault: fn(fault) {
      bad_request(at: "body", because: describe_json_fault(fault))
    },
  )
}

/// Check 2 counts rows from 0, and the later checks from 1.
fn batch_row(
  element: Result(JsonValue, JsonFault),
  index index: Int,
) -> Result(Row, Refusal) {
  let at = "records[" <> int.to_string(index) <> "]"
  use value <- result.try(
    result.map_error(element, fn(fault) {
      bad_request(at:, because: describe_json_fault(fault))
    }),
  )
  let known = ["pocket_key", "record_key", "rank", "payload", "trace_context"]
  use fields <- result.try(object(from: value, at:, known:))
  use name <- result.try(name_fields(in: fields, at:))
  use version <- result.map(version(in: fields, at:))
  Row(label: "row " <> int.to_string(index + 1) <> ": ", name:, version:)
}

fn version(
  in fields: Dict(String, JsonValue),
  at at: String,
) -> Result(Version, Refusal) {
  use rank <- result.try(integer_field(in: fields, name: "rank", at:))
  use payload <- result.try(string_field(in: fields, name: "payload", at:))
  use trace_context <- result.map(trace_context_field(in: fields, at:))
  Version(rank:, payload:, trace_context:)
}

fn name_fields(
  in fields: Dict(String, JsonValue),
  at at: String,
) -> Result(RecordName, Refusal) {
  use pocket_key <- result.try(string_field(in: fields, name: "pocket_key", at:))
  use record_key <- result.map(string_field(in: fields, name: "record_key", at:))
  RecordName(pocket_key:, record_key:)
}

fn trace_context_field(
  in fields: Dict(String, JsonValue),
  at at: String,
) -> Result(Option(TraceContext), Refusal) {
  case dict.get(fields, "trace_context") {
    Error(Nil) | Ok(JsonNull) -> Ok(None)
    Ok(value) -> {
      let at = at <> ".trace_context"
      use fields <- result.try(
        object(from: value, at:, known: ["traceparent", "tracestate"]),
      )
      use traceparent <- result.try(string_field(
        in: fields,
        name: "traceparent",
        at:,
      ))
      use tracestate <- result.map(tracestate_field(in: fields, at:))
      Some(TraceContext(traceparent:, tracestate:))
    }
  }
}

/// An explicit `null` is refused, other than for the trace context itself.
fn tracestate_field(
  in fields: Dict(String, JsonValue),
  at at: String,
) -> Result(Option(String), Refusal) {
  use <- bool.guard(when: !dict.has_key(fields, "tracestate"), return: Ok(None))
  string_field(in: fields, name: "tracestate", at:) |> result.map(Some)
}

/// The fields of an object that has none but the `known` ones.
fn object(
  from value: JsonValue,
  at at: String,
  known known: List(String),
) -> Result(Dict(String, JsonValue), Refusal) {
  case value {
    JsonObject(fields) ->
      case dict.keys(dict.drop(from: fields, drop: known)) {
        [] -> Ok(fields)
        [name, ..] -> Error(bad_request(at:, because: has_unknown_field(name)))
      }
    _ -> Error(bad_request(at:, because: "must be a JSON object"))
  }
}

fn field(
  in fields: Dict(String, JsonValue),
  name name: String,
  at at: String,
) -> Result(JsonValue, Refusal) {
  dict.get(fields, name)
  |> result.replace_error(bad_request(at:, because: "needs the field " <> name))
}

fn string_field(
  in fields: Dict(String, JsonValue),
  name name: String,
  at at: String,
) -> Result(String, Refusal) {
  use value <- result.try(field(in: fields, name:, at:))
  case value {
    JsonString(text) -> Ok(text)
    _ -> Error(bad_request(at:, because: "needs a string as " <> name))
  }
}

/// A rank or a limit. Both are signed 64-bit integers.
fn integer_field(
  in fields: Dict(String, JsonValue),
  name name: String,
  at at: String,
) -> Result(Int, Refusal) {
  use value <- result.try(field(in: fields, name:, at:))
  let because =
    "needs a whole number from -2^63 to 2^63 - 1, without fraction or exponent, as "
    <> name
  case value {
    JsonInteger(number) -> {
      let in_range = rank.valid_rank(number)
      use <- bool.guard(
        when: !in_range,
        return: Error(bad_request(at:, because:)),
      )
      Ok(number)
    }
    _ -> Error(bad_request(at:, because:))
  }
}

fn bad_request(at at: String, because because: String) -> Refusal {
  BadRequest(at <> " " <> because)
}

// -------------------------------------------------------- checks 3 to 7 ---

fn check_row_count(rows: Rows(Row), max max: Int) -> Result(Nil, Refusal) {
  let Rows(count:, ..) = rows
  let message =
    "the batch has "
    <> int.to_string(count)
    <> " rows, more than the "
    <> int.to_string(max)
    <> " of --max-batch-rows"
  use <- bool.guard(when: count > max, return: Error(TooManyRows(message:)))
  Ok(Nil)
}

fn check_name(row: Row) -> Result(Nil, Refusal) {
  record_name.valid_record_name(
    pocket_key: row.name.pocket_key,
    record_key: row.name.record_key,
  )
  |> result.map_error(fn(fault) {
    BadRequest(
      row.label
      <> record_name.describe_name_fault(fault)
      <> ": "
      <> record_name.quote(row.name),
    )
  })
}

fn decode_payload(row: Row) -> Result(#(Row, BitArray), Refusal) {
  payload.decode_base64(row.version.payload)
  |> result.map(fn(bytes) { #(row, bytes) })
  |> result.replace_error(BadRequest(
    row.label <> "payload is not standard base64 with padding",
  ))
}

fn check_payload_size(
  decoded: #(Row, BitArray),
  max max: Int,
) -> Result(Nil, Refusal) {
  let #(row, bytes) = decoded
  let size = bit_array.byte_size(bytes)
  let message =
    row.label
    <> "payload holds "
    <> int.to_string(size)
    <> " bytes, more than the "
    <> int.to_string(max)
    <> " of --max-payload-bytes"
  use <- bool.guard(when: size > max, return: Error(PayloadTooLarge(message:)))
  Ok(Nil)
}

/// Runs check 7 on a row that passed the others.
fn to_publish(decoded: #(Row, BitArray)) -> Result(Publish, Refusal) {
  let #(Row(label:, name:, version:), bytes) = decoded
  let Version(rank:, trace_context:, ..) = version
  let checked = case trace_context {
    Some(context) -> payload.check_trace_context(context)
    None -> Ok(Nil)
  }
  case checked {
    Ok(Nil) ->
      Ok(Publish(name:, rank:, payload: Payload(bytes:, trace_context:)))
    Error(fault) -> {
      let because = case fault {
        TraceparentLength -> "traceparent must hold 1 to 128 bytes"
        TraceparentCharacters -> "traceparent must be printable ASCII"
        TracestateLength -> "tracestate must hold at most 512 bytes"
        TracestateCharacters -> "tracestate must be printable ASCII or tab"
      }
      Error(BadRequest(label <> because))
    }
  }
}

// -------------------------------------------------------------- replies ---

/// An answer with a JSON body.
pub type Reply {
  Reply(status: Int, content_type: String, body: StringTree)
}

pub type PublishOutcome {
  Created
  NewKey
  Superseded
  Stale
}

/// What a row of a batch came to. An equal rank refuses only its own row.
pub type RowOutcome {
  RowPublished(PublishOutcome)
  RowEqualRank
}

pub type PullAnswer {
  Batch(
    lease_id: LeaseId,
    pocket_key: String,
    expires_at: Int,
    records: List(ReplyRecord),
  )
  NoPocket
  NothingClaimed
}

/// A record of a batch or of a lease. Times are milliseconds since the Unix
/// epoch.
pub type ReplyRecord {
  ReplyRecord(record_key: String, rank: Rank, payload: Payload)
}

pub type Mark {
  Unsettled
  Acked
  Nacked
}

/// Where a release left the pocket.
pub type PocketFate {
  Queued
  Idle
}

/// Answers `PUT /records/{*name}`. An equal rank there is a refusal.
pub fn publish_reply(outcome: PublishOutcome) -> Reply {
  ok(json.object([#("outcome", json.string(publish_outcome(outcome)))]))
}

/// Answers `POST /records`, in the order of its rows.
pub fn publish_batch_reply(outcomes: List(RowOutcome)) -> Reply {
  let outcome = fn(row: RowOutcome) -> Json {
    case row {
      RowPublished(outcome) -> json.string(publish_outcome(outcome))
      RowEqualRank -> json.string("equal_rank")
    }
  }
  ok(json.object([#("outcomes", json.array(outcomes, of: outcome))]))
}

fn publish_outcome(outcome: PublishOutcome) -> String {
  case outcome {
    Created -> "created"
    NewKey -> "new_key"
    Superseded -> "superseded"
    Stale -> "stale"
  }
}

/// Answers `POST /consumers/{consumer_id}/pull`.
pub fn pull_reply(answer: PullAnswer) -> Reply {
  let fields = case answer {
    Batch(lease_id:, pocket_key:, expires_at:, records:) -> [
      #("outcome", json.string("batch")),
      ..lease_fields(
        lease_id:,
        pocket_key:,
        expires_at:,
        records: list.map(records, record_fields),
      )
    ]
    NoPocket -> [#("outcome", json.string("no_pocket"))]
    NothingClaimed -> [#("outcome", json.string("nothing_claimed"))]
  }
  ok(json.object(fields))
}

/// Answers `GET /consumers/{consumer_id}/lease` for a consumer that holds one.
pub fn lease_reply(
  lease_id lease_id: LeaseId,
  pocket_key pocket_key: String,
  expires_at expires_at: Int,
  records records: List(#(ReplyRecord, Mark)),
) -> Reply {
  let records =
    list.map(records, fn(held) {
      let mark = case held.1 {
        Unsettled -> "unsettled"
        Acked -> "acked"
        Nacked -> "nacked"
      }
      list.append(record_fields(held.0), [#("mark", json.string(mark))])
    })
  ok(json.object(lease_fields(lease_id:, pocket_key:, expires_at:, records:)))
}

/// Answers an ack, a nack or a renew.
pub fn expires_at_reply(expires_at: Int) -> Reply {
  ok(json.object([#("expires_at", json.int(expires_at))]))
}

/// Answers a release with the lease that it ended.
pub fn release_reply(
  pocket fate: PocketFate,
  lease_id lease_id: LeaseId,
) -> Reply {
  let pocket = case fate {
    Queued -> "queued"
    Idle -> "idle"
  }
  ok(
    json.object([
      #("pocket", json.string(pocket)),
      #("lease_id", json.string(lease_id.to_string(lease_id))),
    ]),
  )
}

fn lease_fields(
  lease_id lease_id: LeaseId,
  pocket_key pocket_key: String,
  expires_at expires_at: Int,
  records records: List(List(#(String, Json))),
) -> List(#(String, Json)) {
  [
    #("lease_id", json.string(lease_id.to_string(lease_id))),
    #("pocket_key", json.string(pocket_key)),
    #("expires_at", json.int(expires_at)),
    #("records", json.array(records, of: json.object)),
  ]
}

/// A field that a version does not have is left out, and never `null`, so that a
/// client can publish the object again as it is.
fn record_fields(record: ReplyRecord) -> List(#(String, Json)) {
  let fields = [
    #("record_key", json.string(record.record_key)),
    #("rank", json.int(record.rank)),
    #("payload", json.string(payload.encode_base64(record.payload.bytes))),
  ]
  case record.payload.trace_context {
    Some(context) ->
      list.append(fields, [#("trace_context", trace_context(context))])
    None -> fields
  }
}

fn trace_context(context: TraceContext) -> Json {
  let traceparent = #("traceparent", json.string(context.traceparent))
  case context.tracestate {
    Some(tracestate) ->
      json.object([traceparent, #("tracestate", json.string(tracestate))])
    None -> json.object([traceparent])
  }
}

/// Answers a refusal, with the status and the code of its row in "Error codes".
pub fn refusal_reply(refusal: Refusal) -> Reply {
  let #(status, code, message) = case refusal {
    BadRequest(message:) -> #(400, "bad_request", message)
    LeaseNotYours -> #(
      403,
      "lease_not_yours",
      "another consumer id holds this lease",
    )
    RecordNotHeld(name:) -> #(
      404,
      "record_not_held",
      "the lease does not hold " <> record_name.quote(name),
    )
    RequestTimeout -> #(
      408,
      "request_timeout",
      "the request passed --request-timeout-ms and may still apply",
    )
    EqualRank(name:, rank:) -> #(
      409,
      "equal_rank",
      "rank "
        <> int.to_string(rank)
        <> " was already published for "
        <> record_name.quote(name),
    )
    LeaseNotActive -> #(
      409,
      "lease_not_active",
      "no active lease has this lease_id",
    )
    MarkConflict(name:) -> #(
      409,
      "mark_conflict",
      "the other mark already stands on " <> record_name.quote(name),
    )
    BodyTooLarge(max_body_bytes:) -> #(
      413,
      "body_too_large",
      "the body holds more than the "
        <> int.to_string(max_body_bytes)
        <> " bytes of --max-body-bytes",
    )
    PayloadTooLarge(message:) -> #(413, "payload_too_large", message)
    TooManyRows(message:) -> #(413, "too_many_rows", message)
    NotReady(reason:) -> #(503, "not_ready", not_ready_message(reason))
  }
  json.object([
    #("error", json.string(code)),
    #("message", json.string(message)),
  ])
  |> json_reply(status:)
}

fn not_ready_message(reason: NotReadyReason) -> String {
  case reason {
    Starting -> "starting"
    Restarting -> "restarting"
    Stopping -> "stopping"
    OutcomeUnknown -> "board failed before replying; outcome unknown"
  }
}

fn ok(body: Json) -> Reply {
  json_reply(body, status: 200)
}

/// Ruling O21: no charset parameter.
fn json_reply(body: Json, status status: Int) -> Reply {
  Reply(
    status:,
    content_type: "application/json",
    body: json.to_string_tree(body),
  )
}
