//// The routes over real sockets. Expected statuses, headers and bodies come from
//// docs/reference/http-api.md; "O" numbers are rulings of the Oracle. What the
//// decoders refuse is tested in full in `wire_test`; here one case stands for
//// each check.
////
//// The service is the one of `support/bench`, whose clock stands still and whose
//// deadlines pass only when a test says so. The one clock that runs is that of a
//// slow body.

import gleam/bool
import gleam/dynamic/decode
import gleam/erlang/process.{type Pid}
import gleam/int
import gleam/json
import gleam/list
import gleam/otp/static_supervisor as supervisor
import gleam/string
import pachinko/board.{type Command}
import pachinko/board_owner.{type Service, type Settings, Settings}
import pachinko/config.{type Config, Config}
import pachinko/effects.{Effects}
import pachinko/http
import pachinko/listener
import pachinko/record_name.{RecordName}
import pachinko/support/bench.{type Bench}

// --------------------------------------------------------------- service ---

type Server {
  Server(bench: Bench, port: Int)
}

/// Small limits, so that the requests over them stay small.
fn limits() -> Config {
  let assert Ok(config.Serve(config)) =
    config.parse([
      "serve", "--max-body-bytes", "1000", "--max-payload-bytes", "8",
      "--max-batch-rows", "3",
    ])
  config
}

/// The board waits inside a publish of this record until the test lets it go on.
const held = RecordName(pocket_key: "held", record_key: "k")

fn is_held(command: Command) -> Bool {
  case command {
    board.Publish(row:) -> row.name == held
    _ -> False
  }
}

fn with_server(run: fn(Server) -> Nil) -> Nil {
  with_settings(holds: is_held, change: fn(settings) { settings }, run:)
}

fn with_settings(
  holds holds: fn(Command) -> Bool,
  change change: fn(Settings) -> Settings,
  run run: fn(Server) -> Nil,
) -> Nil {
  let bench = bench.start_with(holds:, change:)
  use port <- with_listener(service: bench.service, config: limits())
  run(Server(bench:, port:))
  bench.end(bench)
}

/// Serves HTTP beside the service.
fn with_listener(
  service service: Service,
  config config: Config,
  run run: fn(Int) -> Nil,
) -> Nil {
  let starts = process.new_subject()
  let assert Ok(root) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.add(
      listener.supervised(
        host: "127.0.0.1",
        port: 0,
        on_start: process.send(starts, _),
        on_activity: fn(_activity) { Nil },
        handle: http.handle(request: _, service:, config:),
      ),
    )
    |> supervisor.start
  let assert Ok(Ok(listener.Listening(port:, ..))) =
    process.receive(starts, within: 5000)
  run(port)
  process.unlink(root.pid)
  stop(root.pid)
}

@external(erlang, "gen_server", "stop")
fn stop(supervisor: Pid) -> Nil

// ---------------------------------------------------------------- client ---

type Socket

/// A reply without its date.
type Reply =
  #(Int, List(#(String, String)), String)

@external(erlang, "pachinko_raw_http_ffi", "connect")
fn connect(port: Int) -> Socket

@external(erlang, "pachinko_raw_http_ffi", "send")
fn send(socket: Socket, data: String) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "receive_reply")
fn receive_reply(socket: Socket) -> Reply

@external(erlang, "pachinko_raw_http_ffi", "rest")
fn rest(socket: Socket) -> String

@external(erlang, "pachinko_raw_http_ffi", "close")
fn close(socket: Socket) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "reset")
fn reset(socket: Socket) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "connections")
fn connections(port: Int) -> Int

const json_type = "content-type: application/json\r\n"

/// The head of a request. `headers` are whole lines.
fn head(
  method method: String,
  path path: String,
  headers headers: String,
) -> String {
  method
  <> " "
  <> path
  <> " HTTP/1.1\r\nhost: localhost\r\n"
  <> headers
  <> "\r\n"
}

fn with_length(headers headers: String, body body: String) -> String {
  headers
  <> "content-length: "
  <> int.to_string(string.code_unit_size(body))
  <> "\r\n"
}

fn request(
  method method: String,
  path path: String,
  headers headers: String,
  body body: String,
) -> String {
  head(method:, path:, headers: with_length(headers:, body:)) <> body
}

/// Two chunks, so that no length is known before the end.
fn chunked(
  method method: String,
  path path: String,
  headers headers: String,
  body body: String,
) -> String {
  let half = string.code_unit_size(body) / 2
  let chunk = fn(data) {
    int.to_base16(string.code_unit_size(data)) <> "\r\n" <> data <> "\r\n"
  }
  head(method:, path:, headers: headers <> "transfer-encoding: chunked\r\n")
  <> chunk(string.slice(body, at_index: 0, length: half))
  <> chunk(string.drop_start(body, half))
  <> "0\r\n\r\n"
}

/// One request on a connection of its own.
fn exchange(server: Server, request: String) -> Reply {
  let socket = connect(server.port)
  send(socket, request)
  let reply = receive_reply(socket)
  close(socket)
  reply
}

fn get(server: Server, path: String) -> Reply {
  exchange(server, head(method: "GET", path:, headers: ""))
}

fn put(server server: Server, name name: String, body body: String) -> Reply {
  let path = "/records/" <> name
  exchange(server, request(method: "PUT", path:, headers: json_type, body:))
}

fn post(server server: Server, path path: String, body body: String) -> Reply {
  exchange(server, request(method: "POST", path:, headers: json_type, body:))
}

fn pull(server: Server, consumer: String) -> Reply {
  post(server:, path: "/consumers/" <> consumer <> "/pull", body: limit(10))
}

/// A lease action on a path such as `/leases/{lease_id}/ack`.
fn act(
  server server: Server,
  lease_id lease_id: String,
  action action: String,
  body body: String,
) -> Reply {
  post(server:, path: "/leases/" <> lease_id <> "/" <> action, body:)
}

// ---------------------------------------------------------------- bodies ---

fn version(rank rank: Int) -> String {
  "{\"rank\":" <> int.to_string(rank) <> ",\"payload\":\"aGVsbG8=\"}"
}

fn limit(number: Int) -> String {
  "{\"limit\":" <> int.to_string(number) <> "}"
}

/// A row of pocket `p`.
fn row(key key: String, rank rank: Int) -> String {
  row_with(key:, rank: int.to_string(rank), payload: "aGVsbG8=", trace: "tp")
}

fn row_with(
  key key: String,
  rank rank: String,
  payload payload: String,
  trace traceparent: String,
) -> String {
  "{\"pocket_key\":\"p\",\"record_key\":\""
  <> key
  <> "\",\"rank\":"
  <> rank
  <> ",\"payload\":\""
  <> payload
  <> "\",\"trace_context\":{\"traceparent\":\""
  <> traceparent
  <> "\"}}"
}

fn rows(rows: List(String)) -> String {
  "{\"records\":[" <> string.join(rows, with: ",") <> "]}"
}

fn settlement(
  consumer consumer: String,
  pocket pocket: String,
  key key: String,
) -> String {
  "{\"consumer_id\":\""
  <> consumer
  <> "\",\"pocket_key\":\""
  <> pocket
  <> "\",\"record_key\":\""
  <> key
  <> "\"}"
}

fn consumer(id: String) -> String {
  "{\"consumer_id\":\"" <> id <> "\"}"
}

// --------------------------------------------------------------- replies ---

fn ok(body: String) -> Reply {
  with_json(200, body)
}

fn with_json(status: Int, body: String) -> Reply {
  let length = int.to_string(string.code_unit_size(body))
  let headers = [
    #("content-length", length),
    #("content-type", "application/json"),
  ]
  #(status, headers, body)
}

fn not_ready(message: String) -> Reply {
  with_json(503, "{\"error\":\"not_ready\",\"message\":\"" <> message <> "\"}")
}

/// The reply that also says that the connection closes.
fn closing(reply: Reply) -> Reply {
  let #(status, headers, body) = reply
  #(status, [#("connection", "close"), ..headers], body)
}

const no_lease = #(204, [], "")

/// The status and the code of an error, after a look at its form.
fn error(reply: Reply) -> String {
  error_and_message(reply).0
}

fn error_and_message(reply: Reply) -> #(String, String) {
  let #(status, headers, body) = reply
  assert list.key_find(headers, "content-type") == Ok("application/json")
  let decoder = {
    use code <- decode.field("error", decode.string)
    use message <- decode.field("message", decode.string)
    decode.success(#(code, message))
  }
  let assert Ok(#(code, message)) = json.parse(body, decoder)
  // Two fields and no more.
  assert body
    == json.to_string(
      json.object([
        #("error", json.string(code)),
        #("message", json.string(message)),
      ]),
    )
  #(int.to_string(status) <> " " <> code, message)
}

/// The id of the lease in a batch or a lease view.
fn lease_id_of(reply: Reply) -> String {
  let assert Ok(lease_id) =
    json.parse(reply.2, decode.at(["lease_id"], decode.string))
  lease_id
}

/// Publishes `p/k` at rank 1, and has consumer `c` pull it.
fn lease_one_record(server: Server) -> String {
  assert put(server:, name: "p/k", body: version(rank: 1))
    == ok("{\"outcome\":\"created\"}")
  lease_id_of(pull(server, "c"))
}

// =============================================================== success ===

/// "Replies" gives this batch. Its seed and its time are those of `lease_id_test`.
pub fn the_batch_of_the_http_api_comes_back_byte_for_byte_test() -> Nil {
  use server <- with_settings(holds: is_held, change: fn(settings) {
    let effects = Effects(..settings.effects, seed: 0x986c626e0606039c)
    let board = board.Config(..settings.board, lease_ttl_ms: 300_000)
    Settings(..settings, board:, effects:)
  })
  server.bench.clock.set(1_762_500_766_784)
  let _created = put(server:, name: "tenant-a/k1", body: version(rank: 1))
  assert pull(server, "c")
    == ok(
      "{\"outcome\":\"batch\",\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\",\"pocket_key\":\"tenant-a\",\"expires_at\":1762501066784,\"records\":[{\"record_key\":\"k1\",\"rank\":1,\"payload\":\"aGVsbG8=\"}]}",
    )
  assert get(server, "/consumers/c/lease")
    == ok(
      "{\"lease_id\":\"019a5d3b-6c40-74c3-98c4-dc0c0c073800\",\"pocket_key\":\"tenant-a\",\"expires_at\":1762501066784,\"records\":[{\"record_key\":\"k1\",\"rank\":1,\"payload\":\"aGVsbG8=\",\"mark\":\"unsettled\"}]}",
    )
}

pub fn a_publish_answers_each_outcome_test() -> Nil {
  use server <- with_server
  let publish = fn(name, rank) { put(server:, name:, body: version(rank:)) }
  assert publish("p/k", 5) == ok("{\"outcome\":\"created\"}")
  assert publish("p/other", 5) == ok("{\"outcome\":\"new_key\"}")
  assert publish("p/k", 6) == ok("{\"outcome\":\"superseded\"}")
  assert publish("p/k", 4) == ok("{\"outcome\":\"stale\"}")
}

/// "Names in the PUT path", and "Trace context" on headers.
pub fn a_path_is_split_raw_and_decoded_once_test() -> Nil {
  use server <- with_server
  let publish = fn(name) {
    let headers =
      json_type <> "traceparent: x\r\ntracestate: y\r\nbaggage: z\r\n"
    let path = "/records/" <> name
    let body = version(rank: 1)
    assert exchange(server, request(method: "PUT", path:, headers:, body:))
      == ok("{\"outcome\":\"created\"}")
    pull(server, "c" <> int.to_string(string.length(name))).2
  }
  let named = fn(pocket_key, record_key) {
    fn(body: String) {
      string.contains(body, "\"pocket_key\":\"" <> pocket_key <> "\",")
      && string.contains(
        body,
        "\"records\":[{\"record_key\":\""
          <> record_key
          <> "\",\"rank\":1,\"payload\":\"aGVsbG8=\"}]}",
      )
    }
  }
  assert named("my-bucket/2026", "receipt.pdf")(publish(
    "my-bucket/2026/receipt.pdf",
  ))
  assert named("a", "x%2Fy")(publish("a/x%252Fy"))
  assert named("b", "k")(publish("b/k?rank=2&x=/y/z"))
  assert named("é", "#?% +")(publish("%C3%A9/%23%3F%25%20+"))
}

pub fn a_batch_answers_for_each_row_in_order_test() -> Nil {
  use server <- with_server
  let _created = put(server:, name: "p/a", body: version(rank: 5))
  let post = post(server:, path: "/records", body: _)
  assert post(rows([row(key: "b", rank: 1), row(key: "a", rank: 5)]))
    == ok("{\"outcomes\":[\"new_key\",\"equal_rank\"]}")
  assert post(
      rows([
        row(key: "a", rank: 5),
        row(key: "a", rank: 4),
        row(key: "a", rank: 6),
      ]),
    )
    == ok("{\"outcomes\":[\"equal_rank\",\"stale\",\"superseded\"]}")
  let other =
    "{\"pocket_key\":\"q\",\"record_key\":\"a\",\"rank\":1,\"payload\":\"\"}"
  assert post(rows([other])) == ok("{\"outcomes\":[\"created\"]}")
}

pub fn a_pull_answers_each_outcome_test() -> Nil {
  use server <- with_server
  let pull = fn(number) {
    post(server:, path: "/consumers/c/pull", body: limit(number))
  }
  assert pull(1) == ok("{\"outcome\":\"no_pocket\"}")
  assert pull(0) == ok("{\"outcome\":\"nothing_claimed\"}")
  let _created = put(server:, name: "p/a", body: version(rank: 1))
  let _new = put(server:, name: "p/b", body: version(rank: 1))
  assert pull(-1) == ok("{\"outcome\":\"nothing_claimed\"}")
  let batch = pull(1)
  let lease_id = lease_id_of(batch)
  let expected = fn(records) {
    ok(
      "{\"outcome\":\"batch\",\"lease_id\":\""
      <> lease_id
      <> "\",\"pocket_key\":\"p\",\"expires_at\":1000100,\"records\":["
      <> records
      <> "]}",
    )
  }
  let record = fn(key) {
    "{\"record_key\":\"" <> key <> "\",\"rank\":1,\"payload\":\"aGVsbG8=\"}"
  }
  assert batch == expected(record("a"))
  // Inside a lease: nothing, and then the rest.
  assert pull(0) == expected("")
  assert pull(9_223_372_036_854_775_807) == expected(record("b"))
}

/// `--max-pull-batch` is 10 here. The lease shows all that the consumer holds.
pub fn a_pull_over_the_largest_batch_is_cut_down_test() -> Nil {
  use server <- with_server
  list.each(["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k"], fn(key) {
    put(server:, name: "p/" <> key, body: version(rank: 1))
  })
  let pull = fn() { post(server:, path: "/consumers/c/pull", body: limit(11)) }
  assert count_records(pull()) == 10
  assert count_records(pull()) == 1
  assert count_records(get(server, "/consumers/c/lease")) == 11
}

fn count_records(reply: Reply) -> Int {
  list.length(string.split(reply.2, on: "record_key")) - 1
}

/// Each row has a trace context of its own.
pub fn a_batch_keeps_what_each_row_carries_test() -> Nil {
  use server <- with_server
  let _created =
    post(
      server:,
      path: "/records",
      body: rows([
        row_with(key: "a", rank: "1", payload: "YQ==", trace: "one"),
        row_with(key: "b", rank: "-2", payload: "Yg==", trace: "two"),
      ]),
    )
  assert string.ends_with(
    pull(server, "c").2,
    "\"records\":[{\"record_key\":\"a\",\"rank\":1,\"payload\":\"YQ==\",\"trace_context\":{\"traceparent\":\"one\"}},{\"record_key\":\"b\",\"rank\":-2,\"payload\":\"Yg==\",\"trace_context\":{\"traceparent\":\"two\"}}]}",
  )
}

pub fn a_trace_context_comes_back_as_it_was_sent_test() -> Nil {
  use server <- with_server
  let context = "{\"traceparent\":\"00-ab\",\"tracestate\":\"a=1,\\tb=2\"}"
  let body = fn(context) {
    "{\"rank\":1,\"payload\":\"\",\"trace_context\":" <> context <> "}"
  }
  let _created = put(server:, name: "p/k", body: body(context))
  let _created = put(server:, name: "p/none", body: body("null"))
  let batch = pull(server, "c").2
  assert string.ends_with(
    batch,
    "\"records\":[{\"record_key\":\"k\",\"rank\":1,\"payload\":\"\",\"trace_context\":"
      <> context
      <> "},{\"record_key\":\"none\",\"rank\":1,\"payload\":\"\"}]}",
  )
  assert string.contains(
    get(server, "/consumers/c/lease").2,
    "\"trace_context\":" <> context <> ",\"mark\":\"unsettled\"}",
  )
}

/// O2: an id is any text, and it is decoded once.
pub fn a_consumer_id_in_a_path_may_hold_anything_test() -> Nil {
  use server <- with_server
  // As it stands in a path, and in JSON.
  let ids = [
    #("", ""),
    #("a%2Fb", "a/b"),
    #("%00%0A", "\\u0000\\n"),
    #("%C3%A9", "é"),
    #("a+b", "a+b"),
    #("..", ".."),
    #("%252F", "%2F"),
  ]
  use #(in_path, in_json) <- list.each(ids)
  let _created = put(server:, name: "p/k", body: version(rank: 1))
  assert get(server, "/consumers/" <> in_path <> "/lease") == no_lease
  let lease_id = lease_id_of(pull(server, in_path))
  assert lease_id_of(get(server, "/consumers/" <> in_path <> "/lease"))
    == lease_id
  let body = consumer(in_json)
  assert act(server:, lease_id:, action: "release", body:).0 == 200
  Nil
}

pub fn the_lease_actions_answer_as_documented_test() -> Nil {
  use server <- with_server
  let _created = put(server:, name: "p/a", body: version(rank: 1))
  let _new = put(server:, name: "p/b", body: version(rank: 1))
  let _new = put(server:, name: "p/c", body: version(rank: 1))
  let lease_id = lease_id_of(pull(server, "c"))
  let act = fn(action, body) { act(server:, lease_id:, action:, body:) }
  let settle = settlement(consumer: "c", pocket: "p", key: _)

  // Each one extends the lease by 100 ms.
  server.bench.clock.set(bench.start_ms + 10)
  assert act("ack", settle("a")) == ok("{\"expires_at\":1000110}")
  server.bench.clock.set(bench.start_ms + 20)
  assert act("nack", settle("b")) == ok("{\"expires_at\":1000120}")
  server.bench.clock.set(bench.start_ms + 30)
  assert act("renew", consumer("c")) == ok("{\"expires_at\":1000130}")
  let record = fn(key, mark) {
    "{\"record_key\":\""
    <> key
    <> "\",\"rank\":1,\"payload\":\"aGVsbG8=\",\"mark\":\""
    <> mark
    <> "\"}"
  }
  assert get(server, "/consumers/c/lease")
    == ok(
      "{\"lease_id\":\""
      <> lease_id
      <> "\",\"pocket_key\":\"p\",\"expires_at\":1000130,\"records\":["
      <> record("a", "acked")
      <> ","
      <> record("b", "nacked")
      <> ","
      <> record("c", "unsettled")
      <> "]}",
    )
  let released = fn(pocket, lease_id) {
    ok("{\"pocket\":\"" <> pocket <> "\",\"lease_id\":\"" <> lease_id <> "\"}")
  }
  assert act("release", consumer("c")) == released("queued", lease_id)
  assert get(server, "/consumers/c/lease") == no_lease

  // Acked to the last record, the pocket is idle.
  let lease_id = lease_id_of(pull(server, "c"))
  assert act("ack", settle("c")).0 == 409
  let path = "/leases/" <> lease_id
  let _marked = post(server:, path: path <> "/ack", body: settle("c"))
  assert post(server:, path: path <> "/release", body: consumer("c"))
    == released("idle", lease_id)
}

// ================================================================ router ===

pub fn an_unknown_path_answers_404_without_a_body_test() -> Nil {
  use server <- with_server
  let empty = #(404, [#("content-length", "0")], "")
  let paths = ["/", "/health", "//healthz", "/leases/x/pull", "/consumers/c"]
  use path <- list.each(paths)
  assert get(server, path) == empty
}

/// Decision 0030 and O36.
pub fn a_wrong_method_answers_405_with_the_right_one_test() -> Nil {
  use server <- with_server
  let wrong = [
    #("PUT", "/records", "POST"),
    #("GET", "/records/", "PUT"),
    #("POST", "/records/", "PUT"),
    #("DELETE", "/records/p/k", "PUT"),
    #("GET", "/consumers/c/pull", "POST"),
    #("POST", "/consumers/c/lease", "GET"),
    #("HEAD", "/consumers/c/lease", "GET"),
    #("PATCH", "/leases/x/ack", "POST"),
    #("FOO", "/leases/x/nack", "POST"),
    #("GET", "/leases/x/renew", "POST"),
    #("OPTIONS", "/leases/x/release", "POST"),
    #("POST", "/healthz", "GET"),
    #("HEAD", "/readyz", "GET"),
  ]
  use #(method, path, allowed) <- list.each(wrong)
  let empty = #(405, [#("allow", allowed), #("content-length", "0")], "")
  assert exchange(server, head(method:, path:, headers: "")) == empty
}

// ================================================================ errors ===

/// Check 2. O23 and O39 say which types pass.
pub fn a_content_type_other_than_json_answers_400_test() -> Nil {
  use server <- with_server
  let publish = fn(headers) {
    let body = version(rank: 1)
    exchange(
      server,
      request(method: "PUT", path: "/records/p/k", headers:, body:),
    )
  }
  let refused = [
    "",
    "content-type: text/plain\r\n",
    "content-type: application/jsonp\r\n",
    "content-type: application/json; charset=latin1\r\n",
    "content-type: application/json; charset=utf-8; a=b\r\n",
    "content-type: application/json;\r\n",
    "content-type: application/json, application/json\r\n",
    "content-type: application/json\r\ncontent-type: application/json\r\n",
    "content-type: application/json\r\nContent-Type: text/plain\r\n",
  ]
  list.each(refused, fn(headers) {
    assert error(publish(headers)) == "400 bad_request"
  })
  assert publish("Content-TYPE: Application/JSON ;\tCharset=\"UTF-8\"\r\n")
    == ok("{\"outcome\":\"created\"}")
}

/// One fault for each of the checks 2, 4, 5 and 7, on every route that has it.
pub fn a_bad_request_answers_400_test() -> Nil {
  use server <- with_server
  let put = fn(name, body) { put(server:, name:, body:) }
  let good = version(rank: 1)
  let id = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"
  let act = fn(id, action, body) { act(server:, lease_id: id, action:, body:) }
  let settle = settlement(consumer: "c", pocket: "p", key: "k")
  let replies = [
    put("p/k", ""),
    put("p/k", "{\"rank\":1.0,\"payload\":\"\"}"),
    put("p/k", "{\"rank\":9223372036854775808,\"payload\":\"\"}"),
    put("p/k", "{\"rank\":1,\"payload\":\"\",\"rank\":2}"),
    put("", good),
    put("k", good),
    put("a/x%2Fy", good),
    put("a/x%2fy", good),
    put("a/%GG", good),
    put("a/%FF", good),
    put("a/./k", good),
    put("a/../k", good),
    put("a//k", good),
    put("/k", good),
    // The pad bits are not zero, and a line break (O27).
    put("p/k", "{\"rank\":1,\"payload\":\"AB==\"}"),
    put("p/k", "{\"rank\":1,\"payload\":\"aGVs\\nbG8=\"}"),
    put("p/k", "{\"rank\":1,\"payload\":\"aGVsbG8\"}"),
    put(
      "p/k",
      "{\"rank\":1,\"payload\":\"\",\"trace_context\":{\"traceparent\":\"\"}}",
    ),
    post(server:, path: "/records", body: rows([])),
    post(server:, path: "/records", body: rows([row(key: "a/b", rank: 1)])),
    post(server:, path: "/consumers/c/pull", body: "{\"limit\":\"1\"}"),
    post(server:, path: "/consumers/%GG/pull", body: limit(1)),
    post(server:, path: "/consumers/%FF/pull", body: limit(1)),
    get(server, "/consumers/%2/lease"),
    act("", "ack", settle),
    act(string.uppercase(id), "nack", settle),
    act(string.replace(id, each: "-", with: ""), "renew", consumer("c")),
    act(string.replace(id, each: "-", with: "%2D"), "release", consumer("c")),
    act(id, "release", "{}"),
  ]
  list.each(replies, fn(reply) {
    assert error(reply) == "400 bad_request"
  })
  // Nothing was stored.
  assert pull(server, "c") == ok("{\"outcome\":\"no_pocket\"}")
}

pub fn a_batch_names_the_first_bad_row_test() -> Nil {
  use server <- with_server
  let good = row(key: "k", rank: 1)
  let message = fn(bad_row) {
    let body = rows([good, bad_row])
    let reply = post(server:, path: "/records", body:)
    let #(error, message) = error_and_message(reply)
    assert error == "400 bad_request"
    message
  }
  // Check 2 counts from 0, and the later ones from 1.
  assert string.contains(
    message(row_with(key: "k", rank: "1e3", payload: "", trace: "tp")),
    "records[1]",
  )
  assert string.contains(message(row(key: "..", rank: 1)), "row 2")
  assert string.contains(
    message(row_with(key: "k", rank: "1", payload: "?", trace: "tp")),
    "row 2",
  )
  assert string.contains(
    message(row_with(key: "k", rank: "1", payload: "", trace: "")),
    "row 2",
  )
  assert pull(server, "c") == ok("{\"outcome\":\"no_pocket\"}")
}

pub fn a_lease_of_another_consumer_answers_403_test() -> Nil {
  use server <- with_server
  let lease_id = lease_one_record(server)
  let settle = settlement(consumer: "d", pocket: "p", key: "k")
  let act = fn(action, body) { act(server:, lease_id:, action:, body:) }
  assert error(act("ack", settle)) == "403 lease_not_yours"
  assert error(act("nack", settle)) == "403 lease_not_yours"
  assert error(act("renew", consumer("d"))) == "403 lease_not_yours"
  assert error(act("release", consumer("d"))) == "403 lease_not_yours"
}

/// Ack and nack check no name, so a malformed one is just not held.
pub fn a_record_that_is_not_held_answers_404_test() -> Nil {
  use server <- with_server
  let lease_id = lease_one_record(server)
  let names = [#("p", "other"), #("q", "k"), #("", ""), #("a//b", "x/y")]
  use #(pocket, key) <- list.each(names)
  let body = settlement(consumer: "c", pocket:, key:)
  let reply = act(server:, lease_id:, action: "ack", body:)
  let #(error, message) = error_and_message(reply)
  assert error == "404 record_not_held"
  assert string.contains(message, "\"" <> pocket <> "\"")
  assert string.contains(message, "\"" <> key <> "\"")
  let reply = act(server:, lease_id:, action: "nack", body:)
  assert error_and_message(reply).0 == "404 record_not_held"
}

pub fn a_publish_of_the_same_rank_answers_409_test() -> Nil {
  use server <- with_server
  let lease_id = lease_one_record(server)
  let again = fn() { error(put(server:, name: "p/k", body: version(rank: 1))) }
  assert again() == "409 equal_rank"
  // The rank at which a key left counts too.
  let body = settlement(consumer: "c", pocket: "p", key: "k")
  let _marked = act(server:, lease_id:, action: "ack", body:)
  let _released =
    act(server:, lease_id:, action: "release", body: consumer("c"))
  assert again() == "409 equal_rank"
}

/// O24: every UUID has the right form, and only one of ours can be active.
pub fn a_lease_that_is_not_active_answers_409_test() -> Nil {
  use server <- with_server
  let ended = lease_one_record(server)
  let _released =
    act(server:, lease_id: ended, action: "release", body: consumer("c"))
  let ids = [
    ended, "019a5d3b-6c40-74c3-98c4-dc0c0c073800",
    "f47ac10b-58cc-4372-a567-0e02b2c3d479",
    "019a5d3b-6c40-74c3-08c4-dc0c0c073800",
    "00000000-0000-0000-0000-000000000000",
    "ffffffff-ffff-ffff-ffff-ffffffffffff",
  ]
  use lease_id <- list.each(ids)
  let act = fn(action, body) { error(act(server:, lease_id:, action:, body:)) }
  let settle = settlement(consumer: "c", pocket: "p", key: "k")
  assert act("ack", settle) == "409 lease_not_active"
  assert act("nack", settle) == "409 lease_not_active"
  assert act("renew", consumer("c")) == "409 lease_not_active"
  assert act("release", consumer("c")) == "409 lease_not_active"
}

pub fn the_other_mark_answers_409_test() -> Nil {
  use server <- with_server
  let lease_id = lease_one_record(server)
  let body = settlement(consumer: "c", pocket: "p", key: "k")
  let act = fn(action) { act(server:, lease_id:, action:, body:) }
  assert act("ack").0 == 200
  assert error(act("nack")) == "409 mark_conflict"
  assert act("ack").0 == 200
}

pub fn a_payload_or_a_batch_over_its_limit_answers_413_test() -> Nil {
  use server <- with_server
  let payload = fn(text) { "{\"rank\":1,\"payload\":\"" <> text <> "\"}" }
  // Eight bytes, and nine.
  assert put(server:, name: "p/k", body: payload("AAAAAAAAAAA=")).0 == 200
  let reply = put(server:, name: "p/l", body: payload("AAAAAAAAAAAA"))
  assert error(reply) == "413 payload_too_large"
  let batch = fn(count) {
    let row = row_with(key: "x", rank: "0", payload: "", trace: "tp")
    post(server:, path: "/records", body: rows(list.repeat(row, times: count)))
  }
  assert batch(3).0 == 200
  assert error(batch(4)) == "413 too_many_rows"
}

// =============================================================== check 1 ===

/// Each route that reads a body, with one that passes every check up to the board.
fn body_routes() -> List(#(String, String, String)) {
  let lease = "/leases/019a5d3b-6c40-74c3-98c4-dc0c0c073800"
  let settle = settlement(consumer: "c", pocket: "p", key: "k")
  [
    #("PUT", "/records/p/k", version(rank: 1)),
    #("POST", "/records", rows([row(key: "k", rank: 1)])),
    #("POST", "/consumers/c/pull", limit(1)),
    #("POST", lease <> "/ack", settle),
    #("POST", lease <> "/nack", settle),
    #("POST", lease <> "/renew", consumer("c")),
    #("POST", lease <> "/release", consumer("c")),
  ]
}

/// White space at the end of a body changes nothing else.
fn padded(body: String, to size: Int) -> String {
  string.pad_end(body, to: size, with: " ")
}

/// 1,000 bytes pass and 1,001 do not, whether the client gives a length or not.
pub fn a_body_over_the_limit_answers_413_on_each_route_test() -> Nil {
  use server <- with_server
  use #(method, path, body) <- list.each(body_routes())
  use write <- list.each([
    request(method:, path:, headers: json_type, body: _),
    chunked(method:, path:, headers: json_type, body: _),
  ])
  let at_limit = exchange(server, write(padded(body, to: 1000)))
  assert list.contains([200, 409], at_limit.0)
  let over = exchange(server, write(padded(body, to: 1001)))
  assert error(over) == "413 body_too_large"
  assert list.key_find(over.1, "connection") == Ok("close")
}

/// The server has all the bytes that it allows, and no end yet. The pause gives it
/// the time to take them for too many.
pub fn a_body_at_the_limit_may_end_later_test() -> Nil {
  use server <- with_server
  let headers = json_type <> "transfer-encoding: chunked\r\n"
  let body = padded(version(rank: 1), to: 1000)
  let socket = connect(server.port)
  send(
    socket,
    head(method: "PUT", path: "/records/p/k", headers:)
      <> "3e8\r\n"
      <> body
      <> "\r\n",
  )
  process.sleep(50)
  send(socket, "0\r\n\r\n")
  assert receive_reply(socket) == ok("{\"outcome\":\"created\"}")
  close(socket)
}

/// The reply comes although the rest of the body never does.
pub fn a_body_over_the_limit_is_not_read_to_its_end_test() -> Nil {
  use server <- with_server
  let head = head(method: "PUT", path: "/records/p/k", headers: _)
  let unfinished = [
    head(json_type <> "content-length: 1000000000000\r\n"),
    head(json_type <> "transfer-encoding: chunked\r\n")
      <> "40000000\r\n"
      <> string.repeat("x", times: 1001),
  ]
  use request <- list.each(unfinished)
  let socket = connect(server.port)
  send(socket, request)
  assert error(receive_reply(socket)) == "413 body_too_large"
  assert rest(socket) == ""
}

/// The client is asked for its body, which shows that somebody reads it. What a
/// broken chunk does before and after that is in `listener_test`.
pub fn a_broken_chunk_answers_400_test() -> Nil {
  use server <- with_server
  let headers =
    json_type <> "expect: 100-continue\r\ntransfer-encoding: chunked\r\n"
  let socket = connect(server.port)
  send(socket, head(method: "PUT", path: "/records/p/k", headers:))
  assert receive_reply(socket) == #(100, [], "")
  send(socket, "no size\r\n")
  let reply = receive_reply(socket)
  assert error(reply) == "400 bad_request"
  assert list.key_find(reply.1, "connection") == Ok("close")
  assert rest(socket) == ""
}

/// The publish waits at the board when its trailer breaks. It applies, and no reply
/// says anything else.
pub fn a_broken_trailer_does_not_deny_a_publish_test() -> Nil {
  use server <- with_server
  let body = version(rank: 1)
  let headers = json_type <> "transfer-encoding: chunked\r\n"
  let size = int.to_base16(string.code_unit_size(body))
  let socket = connect(server.port)
  send(
    socket,
    head(method: "PUT", path: "/records/held/k", headers:)
      <> size
      <> "\r\n"
      <> body
      <> "\r\n0\r\nx: 1\r\n",
  )
  let arrival = bench.next_arrival(server.bench)
  send(socket, string.repeat("x", times: 5000))
  assert rest(socket) == ""
  bench.let_go(arrival)
  assert string.contains(pull(server, "c").2, "\"pocket_key\":\"held\"")
}

/// The client is asked for its body only when somebody reads it.
pub fn a_client_that_waits_to_send_its_body_is_asked_test() -> Nil {
  use server <- with_server
  let body = version(rank: 1)
  let expect = json_type <> "expect: 100-continue\r\n"
  let head = fn(headers) { head(method: "PUT", path: "/records/p/k", headers:) }
  let socket = connect(server.port)
  send(socket, head(with_length(headers: expect, body:)))
  assert receive_reply(socket) == #(100, [], "")
  send(socket, body)
  assert receive_reply(socket) == ok("{\"outcome\":\"created\"}")
  close(socket)
  assert error(exchange(server, head(expect <> "content-length: 1001\r\n")))
    == "413 body_too_large"
  let _report = board_owner.stop(server.bench.service)
  assert exchange(server, head(with_length(headers: expect, body:)))
    == closing(not_ready("stopping"))
}

/// What an answer left unread is not the next request.
pub fn an_unread_body_closes_the_connection_test() -> Nil {
  use server <- with_server
  let hidden = head(method: "GET", path: "/healthz", headers: "")
  let over = padded(hidden, to: 1001)
  let unread = [
    #(404, request(method: "POST", path: "/none", headers: "", body: hidden)),
    #(405, request(method: "POST", path: "/healthz", headers: "", body: hidden)),
    #(200, request(method: "GET", path: "/healthz", headers: "", body: hidden)),
    #(204, chunked(method: "GET", path: "/readyz", headers: "", body: hidden)),
    #(
      204,
      request(
        method: "GET",
        path: "/consumers/c/lease",
        headers: "",
        body: hidden,
      ),
    ),
    #(
      413,
      request(method: "PUT", path: "/records/p/k", headers: "", body: over),
    ),
  ]
  use #(status, request) <- list.each(unread)
  let socket = connect(server.port)
  send(socket, request)
  let reply = receive_reply(socket)
  assert reply.0 == status
  assert list.key_find(reply.1, "connection") == Ok("close")
  assert rest(socket) == ""
}

/// An error leaves the connection open once the body is read.
pub fn a_connection_serves_one_request_after_another_test() -> Nil {
  use server <- with_server
  let socket = connect(server.port)
  let publish = fn(headers) {
    let body = version(rank: 1)
    send(socket, request(method: "PUT", path: "/records/p/k", headers:, body:))
    receive_reply(socket)
  }
  assert error(publish("")) == "400 bad_request"
  assert publish(json_type) == ok("{\"outcome\":\"created\"}")
  assert error(publish(json_type)) == "409 equal_rank"
  send(socket, head(method: "GET", path: "/readyz", headers: ""))
  assert receive_reply(socket) == #(204, [], "")
  close(socket)
}

// ======================================================= order of checks ===
//
// Each request breaks two checks or more. Where both have the same code, the
// reply is the one of a request that breaks the earlier check alone.

pub fn a_large_body_comes_before_its_content_type_test() -> Nil {
  use server <- with_server
  let body = string.repeat("x", times: 1001)
  let headers = "content-type: text/plain\r\n"
  use write <- list.each([request, chunked])
  let reply = exchange(server, write("PUT", "/records/", headers, body))
  assert error(reply) == "413 body_too_large"
}

pub fn the_content_type_comes_before_the_json_test() -> Nil {
  use server <- with_server
  let plain = fn(body) {
    let headers = "content-type: text/plain\r\n"
    exchange(
      server,
      request(method: "PUT", path: "/records/p/k", headers:, body:),
    )
  }
  assert plain("no json") == plain(version(rank: 1))
}

pub fn the_shape_of_a_body_comes_before_the_path_test() -> Nil {
  use server <- with_server
  let bad_shape = "{\"rank\":\"1\"}"
  assert put(server:, name: "", body: bad_shape)
    == put(server:, name: "p/k", body: bad_shape)
  assert post(server:, path: "/consumers/%GG/pull", body: bad_shape)
    == post(server:, path: "/consumers/c/pull", body: bad_shape)
  use action <- list.each(["ack", "nack", "renew", "release"])
  let id = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"
  assert act(server:, lease_id: "", action:, body: bad_shape)
    == act(server:, lease_id: id, action:, body: bad_shape)
}

pub fn the_checks_of_a_batch_go_over_all_rows_in_turn_test() -> Nil {
  use server <- with_server
  let post = fn(list) { post(server:, path: "/records", body: rows(list)) }
  let good = row(key: "k", rank: 1)
  let bad_shape = row_with(key: "k", rank: "1.0", payload: "", trace: "tp")
  let bad_name = row(key: "..", rank: 1)
  let bad_base64 = row_with(key: "k", rank: "1", payload: "?", trace: "tp")
  let large =
    row_with(key: "k", rank: "1", payload: "AAAAAAAAAAAA", trace: "tp")
  let bad_trace = row_with(key: "k", rank: "1", payload: "", trace: "")
  let refused = fn(list) {
    let #(error, message) = error_and_message(post(list))
    #(error, message)
  }
  // 2 before 3.
  let #(error, message) = refused([good, good, good, bad_shape])
  assert error == "400 bad_request"
  assert string.contains(message, "records[3]")
  // 3 before 4.
  assert refused([bad_name, bad_name, good, good]).0 == "413 too_many_rows"
  // 4 before 5, 5 before 6, and 7 after 6, the earlier check on a later row.
  assert post([bad_base64, bad_name]) == post([good, bad_name])
  assert post([large, bad_base64]) == post([good, bad_base64])
  let #(error, message) = refused([bad_trace, large])
  assert error == "413 payload_too_large"
  assert string.contains(message, "row 2")
  assert pull(server, "c") == ok("{\"outcome\":\"no_pocket\"}")
}

pub fn the_checks_of_a_put_go_in_order_test() -> Nil {
  use server <- with_server
  let version = fn(payload, trace) {
    "{\"rank\":1,\"payload\":\""
    <> payload
    <> "\",\"trace_context\":{\"traceparent\":\""
    <> trace
    <> "\"}}"
  }
  let put = fn(name, body) { put(server:, name:, body:) }
  // 4, 5, 6, 7 and 8, each broken with all that come after it.
  let stored = put("p/k", version("", "tp"))
  assert stored.0 == 200
  assert put("p/..", version("?", "")) == put("p/..", version("", "tp"))
  assert put("p/k", version("?", "")) == put("p/l", version("?", "tp"))
  assert error(put("p/k", version("AAAAAAAAAAAA", "")))
    == "413 payload_too_large"
  assert error(put("p/k", version("", ""))) == "400 bad_request"
  assert error(put("p/k", version("", "tp"))) == "409 equal_rank"
}

pub fn a_malformed_lease_id_comes_before_the_queue_test() -> Nil {
  use server <- with_server
  let _lease_id = lease_one_record(server)
  let body = settlement(consumer: "d", pocket: "", key: "/")
  assert error(act(server:, lease_id: "x", action: "ack", body:))
    == "400 bad_request"
  assert error(act(server:, lease_id: "x", action: "nack", body:))
    == "400 bad_request"
}

// ============================================================= readiness ===

const healthy = #(
  200,
  [
    #("content-length", "2"),
    #("content-type", "text/plain; charset=utf-8"),
  ],
  "ok",
)

/// Every route that needs the board answers 503 at once, and before check 1. The
/// router comes first (O3).
fn assert_not_ready(server: Server, message: String) -> Nil {
  assert get(server, "/healthz") == healthy
  assert get(server, "/readyz") == not_ready(message)
  assert get(server, "/none") == #(404, [#("content-length", "0")], "")
  assert get(server, "/records").0 == 405
  assert get(server, "/consumers/%GG/lease") == not_ready(message)
  use #(method, path, _body) <- list.each(body_routes())
  let headers = "content-type: text/plain\r\ncontent-length: 1001\r\n"
  assert exchange(server, head(method:, path:, headers:))
    == closing(not_ready(message))
}

pub fn a_service_that_serves_is_ready_test() -> Nil {
  use server <- with_server
  assert get(server, "/healthz") == healthy
  assert get(server, "/readyz") == #(204, [], "")
}

pub fn a_service_without_a_board_is_starting_test() -> Nil {
  use server <- with_server
  // A second service, of which only the warden runs.
  let service = {
    let clock = server.bench.clock
    let assert Ok(config.Serve(config)) = config.parse(["serve"])
    let effects =
      bench.fake_effects(
        clock:,
        sweeps: server.bench.sweeps,
        timeouts: server.bench.timeouts,
      )
    board_owner.new(
      board_owner.settings(config:, effects:, on_failure: fn(_failure) { Nil }),
    )
  }
  let assert Ok(root) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.auto_shutdown(supervisor.AnySignificant)
    |> supervisor.add(board_owner.warden_child(service))
    |> supervisor.start
  {
    use port <- with_listener(service:, config: limits())
    assert_not_ready(Server(..server, port:), "starting")
  }
  process.unlink(root.pid)
  stop(root.pid)
}

/// Correction 7 of the ticket: while the service drains, only `/readyz` says so.
pub fn a_service_that_stops_finishes_what_it_has_test() -> Nil {
  use server <- with_server
  let open = connect(server.port)
  send(open, head(method: "GET", path: "/readyz", headers: ""))
  assert receive_reply(open) == #(204, [], "")
  let waiting = send_held(server)
  let arrival = bench.next_arrival(server.bench)

  board_owner.begin_drain(server.bench.service)
  assert get(server, "/readyz") == not_ready("stopping")
  bench.let_go(arrival)
  assert receive_reply(waiting) == ok("{\"outcome\":\"created\"}")
  close(waiting)
  let body = version(rank: 1)
  let publish =
    request(method: "PUT", path: "/records/p/k", headers: json_type, body:)
  send(open, publish)
  assert receive_reply(open) == ok("{\"outcome\":\"created\"}")

  let _report = board_owner.stop(server.bench.service)
  send(open, publish)
  assert receive_reply(open) == closing(not_ready("stopping"))
  close(open)
  assert_not_ready(server, "stopping")
}

// =========================================== timeouts and clients that go ===

/// Sends the publish that the board waits in.
fn send_held(server: Server) -> Socket {
  let body = version(rank: 1)
  let request =
    request(method: "PUT", path: "/records/held/k", headers: json_type, body:)
  let socket = connect(server.port)
  send(socket, request)
  socket
}

/// Sends a request, and returns when it is in the line before the board. The
/// alarm is its deadline.
fn send_waiting(server: Server, request: String) -> #(Socket, bench.Alarm) {
  forget_alarms(server)
  let socket = connect(server.port)
  send(socket, request)
  #(socket, bench.next_alarm(server.bench.timeouts))
}

fn forget_alarms(server: Server) -> Nil {
  case process.receive(server.bench.timeouts, within: 0) {
    Ok(_alarm) -> forget_alarms(server)
    Error(Nil) -> Nil
  }
}

fn pull_request(consumer: String) -> String {
  let path = "/consumers/" <> consumer <> "/pull"
  request(method: "POST", path:, headers: json_type, body: limit(10))
}

fn put_request(name: String) -> String {
  let path = "/records/" <> name
  request(method: "PUT", path:, headers: json_type, body: version(rank: 1))
}

fn timed_out(reply: Reply) -> Nil {
  assert error(reply) == "408 request_timeout"
}

pub fn a_deadline_is_the_request_timeout_from_the_start_test() -> Nil {
  use server <- with_server
  let #(socket, alarm) = send_waiting(server, put_request("p/k"))
  assert alarm.delay_ms == 30_000
  close(socket)
}

/// O38: what the body took is gone when the request comes into the line. The client
/// is asked for its body, which shows that the request runs.
pub fn a_deadline_includes_the_time_of_the_body_test() -> Nil {
  use server <- with_server
  let body = version(rank: 1)
  let headers =
    with_length(headers: json_type <> "expect: 100-continue\r\n", body:)
  let socket = connect(server.port)
  send(socket, head(method: "PUT", path: "/records/p/k", headers:))
  assert receive_reply(socket) == #(100, [], "")
  server.bench.clock.set(bench.start_ms + 10_000)
  send(socket, body)
  assert bench.next_alarm(server.bench.timeouts).delay_ms == 20_000
  close(socket)
}

/// Nothing that waited is applied. The probes wait for nobody.
pub fn a_request_that_times_out_in_the_line_is_not_applied_test() -> Nil {
  use server <- with_server
  let _created = put(server:, name: "p/k", body: version(rank: 1))
  let holder = send_held(server)
  let arrival = bench.next_arrival(server.bench)
  let #(publish, publish_alarm) = send_waiting(server, put_request("q/k"))
  let #(pull, pull_alarm) = send_waiting(server, pull_request("c"))
  let read = head(method: "GET", path: "/consumers/c/lease", headers: "")
  let #(lease, lease_alarm) = send_waiting(server, read)
  assert get(server, "/healthz") == healthy
  assert get(server, "/readyz") == #(204, [], "")

  publish_alarm.ring()
  timed_out(receive_reply(publish))
  pull_alarm.ring()
  timed_out(receive_reply(pull))
  lease_alarm.ring()
  timed_out(receive_reply(lease))
  // The body was read, so the connection is still good.
  send(publish, head(method: "GET", path: "/healthz", headers: ""))
  assert receive_reply(publish) == healthy

  bench.let_go(arrival)
  assert receive_reply(holder) == ok("{\"outcome\":\"created\"}")
  list.each([holder, publish, pull, lease], close)
  assert get(server, "/consumers/c/lease") == no_lease
  assert put(server:, name: "q/k", body: version(rank: 1))
    == ok("{\"outcome\":\"created\"}")
}

/// O18: what the board has begun, it finishes.
pub fn a_request_that_times_out_at_the_board_still_applies_test() -> Nil {
  use server <- with_settings(
    holds: fn(command) {
      case command {
        board.Publish(row:) -> row.name == held
        board.Pull(consumer: "lost", ..) -> True
        _ -> False
      }
    },
    change: fn(settings) { settings },
  )
  let #(publish, alarm) = send_waiting(server, put_request("held/k"))
  let arrival = bench.next_arrival(server.bench)
  alarm.ring()
  timed_out(receive_reply(publish))
  bench.let_go(arrival)

  // The reply of this pull is lost, and the lease is not.
  let #(pull, alarm) = send_waiting(server, pull_request("lost"))
  let arrival = bench.next_arrival(server.bench)
  alarm.ring()
  timed_out(receive_reply(pull))
  bench.let_go(arrival)
  close(publish)
  close(pull)
  assert string.contains(
    get(server, "/consumers/lost/lease").2,
    "\"pocket_key\":\"held\"",
  )
}

/// O38, in real time.
pub fn a_slow_body_answers_408_at_the_deadline_test() -> Nil {
  let bench = bench.start(holds: is_held)
  let config = Config(..limits(), request_timeout_ms: 200)
  {
    use port <- with_listener(service: bench.service, config:)
    let head = head(method: "PUT", path: "/records/p/k", headers: _)
    use request <- list.each([
      head(json_type <> "content-length: 100\r\n") <> "{",
      head(json_type <> "transfer-encoding: chunked\r\n") <> "64\r\n{",
    ])
    let socket = connect(port)
    send(socket, request)
    let started_at = monotonic_ms()
    let reply = receive_reply(socket)
    let took = monotonic_ms() - started_at
    timed_out(reply)
    assert list.key_find(reply.1, "connection") == Ok("close")
    assert took >= 150 && took < 2000
    assert rest(socket) == ""
  }
  bench.end(bench)
}

type TimeUnit {
  Millisecond
}

@external(erlang, "erlang", "monotonic_time")
fn monotonic_time(unit: TimeUnit) -> Int

fn monotonic_ms() -> Int {
  monotonic_time(Millisecond)
}

/// O17. The client closes the connection, or resets it.
pub fn a_pull_whose_client_has_gone_takes_no_lease_test() -> Nil {
  use leave <- list.each([close, reset])
  use server <- with_server
  let _created = put(server:, name: "p/k", body: version(rank: 1))
  wait_for_connections(server, count: 0)
  let holder = send_held(server)
  let arrival = bench.next_arrival(server.bench)
  let #(gone, _alarm) = send_waiting(server, pull_request("gone"))
  assert connections(server.port) == 2
  leave(gone)
  // Its process ends before the connection is counted out.
  wait_for_connections(server, count: 1)
  bench.let_go(arrival)
  assert receive_reply(holder) == ok("{\"outcome\":\"created\"}")
  close(holder)
  assert get(server, "/consumers/gone/lease") == no_lease
  // `p` is still the first in line.
  assert string.contains(pull(server, "c").2, "\"pocket_key\":\"p\"")
}

fn wait_for_connections(server: Server, count count: Int) -> Nil {
  wait_until(fn() { connections(server.port) == count }, tries: 2000)
}

fn wait_until(condition: fn() -> Bool, tries tries: Int) -> Nil {
  use <- bool.guard(when: condition(), return: Nil)
  assert tries > 0
  process.sleep(1)
  wait_until(condition, tries: tries - 1)
}

// ============================================================== failures ===

@external(erlang, "pachinko_owner_test_ffi", "capture_logs")
fn capture_logs(run: fn() -> Nil) -> List(#(String, String))

/// O5 and O7. The listener and its connections live on.
pub fn a_board_that_fails_answers_503_until_the_next_one_runs_test() -> Nil {
  let starts = process.new_subject()
  use server <- with_settings(holds: is_held, change: fn(settings) {
    // The ticker starts last, and waits here for the test.
    let set_alarm = fn(subject, delay_ms) {
      case delay_ms == bench.sweep_ms {
        True -> {
          let go_on = process.new_subject()
          process.send(starts, go_on)
          let _go_on = process.receive(go_on, within: 900)
          Nil
        }
        False -> Nil
      }
      settings.effects.set_alarm(subject, delay_ms)
    }
    Settings(..settings, effects: Effects(..settings.effects, set_alarm:))
  })
  let assert Ok(_first_start) = process.receive(starts, within: 1000)
  let _lease_id = lease_one_record(server)
  let active = send_held(server)
  let arrival = bench.next_arrival(server.bench)
  let #(waiting, _alarm) = send_waiting(server, put_request("q/k"))

  let logs =
    capture_logs(fn() {
      process.kill(arrival.board)
      assert receive_reply(active)
        == not_ready("board failed before replying; outcome unknown")
      assert receive_reply(waiting) == not_ready("restarting")
      let assert Ok(go_on) = process.receive(starts, within: 1000)
      assert_not_ready(server, "restarting")
      process.send(go_on, Nil)
      wait_until(fn() { get(server, "/readyz") == #(204, [], "") }, tries: 1000)
    })
  assert list.any(logs, fn(log) {
    log.0 == "error" && string.starts_with(log.1, "the board failed")
  })
  // The new board is empty, and the old connections are still good.
  send(waiting, put_request("q/k"))
  assert receive_reply(waiting) == ok("{\"outcome\":\"created\"}")
  close(active)
  close(waiting)
  assert get(server, "/consumers/c/lease") == no_lease
}

/// O32.
pub fn a_pull_gets_no_reply_when_no_lease_id_can_be_made_test() -> Nil {
  use server <- with_server
  let _created = put(server:, name: "p/k", body: version(rank: 1))
  server.bench.clock.set(281_474_976_710_656)
  let _logs =
    capture_logs(fn() {
      let socket = connect(server.port)
      send(socket, pull_request("c"))
      assert rest(socket) == ""
    })
  assert get(server, "/readyz") == not_ready("stopping")
  assert get(server, "/healthz") == healthy
}

/// "No route answers `500`": an answer that the board cannot give is a fault of
/// ours. The log tells of it, and not of what the request carried (O40).
pub fn an_unknown_refusal_answers_503_and_is_logged_test() -> Nil {
  let refuse = fn(board, command, _now_ms, _seed) {
    case command {
      board.Publish(row:) -> #(
        board,
        board.Refused(board.InvalidRecordName(row.name)),
      )
      _ -> #(board, board.Refused(board.EqualRank(held)))
    }
  }
  use server <- with_settings(holds: is_held, change: fn(settings) {
    Settings(..settings, apply: refuse)
  })
  let failed = closing(not_ready("internal error"))
  let logs =
    capture_logs(fn() {
      assert put(server:, name: "p/secret", body: version(rank: 1)) == failed
      assert pull(server, "c") == failed
    })
  let assert [#("error", first), #("error", second)] = logs
  // The line number ends the text, so nothing of the request follows it.
  let place = "a request failed: panic in pachinko/http, line "
  let assert Ok(_line) = int.parse(string.remove_prefix(first, place))
  let assert Ok(_line) = int.parse(string.remove_prefix(second, place))
  Nil
}
