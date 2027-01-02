//// The adapter to cowboy, over real sockets. "O" numbers are rulings of the
//// Oracle. What a request gets from the service is tested in `http_test`.

import gleam/bit_array
import gleam/erlang/process.{type Pid, type Subject}
import gleam/erlang/reference.{type Reference}
import gleam/http/response
import gleam/int
import gleam/list
import gleam/otp/static_supervisor as supervisor
import gleam/string
import gleam/string_tree
import pachinko/listener.{
  type Answer, type ListenError, type Listening, type Request, Listening,
}

/// Runs a function with the port of a listener and the process of its supervisor.
fn with_listener(
  handle handle: fn(Request) -> Answer,
  run run: fn(Int, Pid, Subject(Result(Listening, ListenError))) -> Nil,
) -> Nil {
  let starts = process.new_subject()
  let assert Ok(root) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.add(listener.supervised(
      host: "127.0.0.1",
      port: 0,
      on_start: process.send(starts, _),
      on_activity: fn(_activity) { Nil },
      handle:,
    ))
    |> supervisor.start
  let assert Ok(Ok(Listening(port:, ..))) =
    process.receive(starts, within: 5000)
  run(port, root.pid, starts)
  process.unlink(root.pid)
  stop(root.pid)
}

fn text(body: String) -> Answer {
  response.new(200)
  |> response.set_body(string_tree.from_string(body))
  |> listener.Reply
}

fn exchange(port: Int, request: String) -> Reply {
  let socket = connect(port)
  send(socket, request)
  let reply = receive_reply(socket)
  // Each reply here closes the connection.
  assert rest(socket) == ""
  reply
}

const get = "GET / HTTP/1.1\r\nhost: localhost\r\nconnection: close\r\n"

// --------------------------------------------------------------- failures ---

const internal_error = #(
  503,
  [
    #("connection", "close"),
    #("content-length", "48"),
    #("content-type", "application/json"),
  ],
  "{\"error\":\"not_ready\",\"message\":\"internal error\"}",
)

/// O51: no route answers 500. O40: the log names the place and not the values,
/// though Gleam puts the value that did not match into the error.
pub fn a_crash_answers_503_and_logs_no_payload_test() -> Nil {
  let handle = fn(request: Request) {
    let assert Ok(<<"expected">>) =
      listener.read_body(request.body, max_bytes: 100, within_ms: 1000)
    text("")
  }
  use port, _root, _starts <- with_listener(handle:)
  let logs =
    capture_logs(fn() {
      let request =
        "PUT / HTTP/1.1\r\nhost: localhost\r\ncontent-length: 6\r\n\r\nsecret"
      assert exchange(port, request) == internal_error
    })
  // `capture_logs` shows each report of OTP as `report`, so there is none.
  let assert [#("error", log)] = logs
  // The line number ends the text, so no value follows it.
  let place = "a request failed: let_assert in pachinko/listener_test, line "
  let assert Ok(_line) = int.parse(string.remove_prefix(log, place))
  Nil
}

pub fn a_request_that_is_killed_answers_503_test() -> Nil {
  let handle = fn(_request) {
    process.kill(process.self())
    text("")
  }
  use port, _root, _starts <- with_listener(handle:)
  let logs =
    capture_logs(fn() {
      assert exchange(port, get <> "\r\n") == internal_error
    })
  assert logs != []
}

pub fn hanging_up_sends_nothing_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: fn(_request) {
    listener.HangUp
  })
  let _logs =
    capture_logs(fn() {
      let socket = connect(port)
      send(socket, get <> "\r\n")
      assert rest(socket) == ""
    })
  Nil
}

/// O51: these never reach our code, have no body, and do not name the server.
pub fn a_request_that_cannot_be_parsed_gets_an_empty_answer_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: fn(_request) { text("") })
  let requests = [
    #("GET / HTTP/1.1\r\n\r\n", 400),
    #("nonsense\r\n\r\n", 400),
    #("GET /a\"b HTTP/1.1\r\nhost: localhost\r\n\r\n", 400),
    // O63.
    #("GET /a#b HTTP/1.1\r\nhost: localhost\r\n\r\n", 400),
    #(get <> "content-length: 1\r\ncontent-length: 2\r\n\r\n", 400),
    #(get <> "content-length: -5\r\n\r\n", 400),
    #(get <> "content-length: 1\r\ntransfer-encoding: chunked\r\n\r\n", 400),
    // Neither line ever ends.
    #("GET /" <> string.repeat("a", times: 9000), 414),
    #(get <> "a: " <> string.repeat("a", times: 9000), 431),
    #("TRACE / HTTP/1.1\r\nhost: localhost\r\n\r\n", 501),
    #("PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n", 501),
    #("GET / HTTP/3.0\r\nhost: localhost\r\n\r\n", 505),
  ]
  use #(request, status) <- list.each(requests)
  let empty = [#("connection", "close"), #("content-length", "0")]
  assert exchange(port, request) == #(status, empty, "")
}

// --------------------------------------------------------------- requests ---

/// Echoes what the handler gets to see.
fn echo_request(request: Request) -> Answer {
  let values =
    list.key_filter(request.headers, "x-test")
    |> list.map(bit_array.base16_encode)
  text(request.method <> " " <> request.path <> " " <> string.join(values, "|"))
}

/// The query is gone also after an address without a path.
pub fn a_path_arrives_raw_and_without_its_query_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: echo_request)
  let paths = [
    #("/a?b=c", "/a"),
    #("/a?b=/c?d", "/a"),
    #("http://localhost/a?b", "/a"),
    #("http://localhost?b", "/"),
    #("//a/./b/../c//", "//a/./b/../c//"),
    #("/%2F%2f%252F%GG%", "/%2F%2f%252F%GG%"),
    #("/a|b[c]", "/a|b[c]"),
  ]
  use #(target, path) <- list.each(paths)
  let request =
    "FOO "
    <> target
    <> " HTTP/1.1\r\nhost: localhost\r\nconnection: close\r\n\r\n"
  assert exchange(port, request).2 == "FOO " <> path <> " "
}

pub fn a_header_arrives_as_bytes_and_twice_as_one_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: echo_request)
  // `,` is 2C and a space is 20.
  let request = get <> "X-Test: a\r\nx-test: b\r\n\r\n"
  assert exchange(port, request).2 == "GET / 612C2062"
  let socket = connect(port)
  send(socket, get)
  send_bytes(socket, <<"x-test: ", 0xff, "\r\n\r\n">>)
  assert receive_reply(socket).2 == "GET / FF"
  assert rest(socket) == ""
}

/// The documented limit of 16 MiB, in one piece and with no length given.
pub fn a_large_body_arrives_whole_test() -> Nil {
  let size = 16_777_216
  let handle = fn(request: Request) {
    case listener.read_body(request.body, max_bytes: size, within_ms: 30_000) {
      Ok(body) -> text(int.to_string(bit_array.byte_size(body)))
      Error(listener.TooLarge) -> text("too large")
      Error(listener.TooSlow) -> text("too slow")
    }
  }
  use port, _root, _starts <- with_listener(handle:)
  let data = string.repeat("x", times: size)
  let length = "content-length: " <> int.to_string(size) <> "\r\n\r\n"
  assert exchange(port, get <> length <> data).2 == int.to_string(size)
  let chunk = "transfer-encoding: chunked\r\n\r\n1000000\r\n" <> data <> "\r\n"
  assert exchange(port, get <> chunk <> "0\r\n\r\n").2 == int.to_string(size)
  assert exchange(port, get <> chunk <> "1\r\nx\r\n0\r\n\r\n").2 == "too large"
}

/// The largest `--request-timeout-ms`. The client is asked for its body, which shows
/// that the timer runs.
pub fn a_body_may_have_all_the_time_there_is_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: fn(request) {
    echo_body(request, within_ms: 9_223_372_036_854_775_807)
  })
  let socket = connect(port)
  send(socket, get <> "expect: 100-continue\r\ncontent-length: 2\r\n\r\n")
  assert receive_reply(socket) == #(100, [], "")
  send(socket, "hi")
  assert receive_reply(socket).2 == "hi"
  assert rest(socket) == ""
}

/// The size of this body is 0, written in another way. cowboy would wait for more of
/// it without an end, so the connection closes.
pub fn a_length_of_00_is_an_empty_body_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: echo_body(_, within_ms: 100))
  let empty = [#("connection", "close"), #("content-length", "0")]
  let head = "GET / HTTP/1.1\r\nhost: localhost\r\ncontent-length: 00\r\n\r\n"
  assert exchange(port, head) == #(200, empty, "")
}

/// Answers with the body, or with the fault.
fn echo_body(request: Request, within_ms within_ms: Int) -> Answer {
  case listener.read_body(request.body, max_bytes: 10, within_ms:) {
    Ok(body) -> {
      let assert Ok(body) = bit_array.to_string(body)
      text(body)
    }
    Error(listener.TooLarge) ->
      listener.Reply(response.set_body(response.new(413), string_tree.new()))
    Error(listener.TooSlow) ->
      listener.Reply(response.set_body(response.new(408), string_tree.new()))
  }
}

// ---------------------------------------------------------- broken chunks ---

const chunked_get =
  "GET / HTTP/1.1\r\nhost: localhost\r\ntransfer-encoding: chunked\r\n\r\n"

/// O51: nobody has read the body, so the answer is that of a request that cannot be
/// parsed.
pub fn a_broken_chunk_that_nobody_reads_gets_an_empty_answer_test() -> Nil {
  let began = process.new_subject()
  use port, _root, _starts <- with_listener(handle: fn(_request) {
    process.send(began, Nil)
    process.sleep_forever()
    text("")
  })
  let socket = connect(port)
  send(socket, chunked_get)
  let assert Ok(Nil) = process.receive(began, within: 5000)
  send(socket, "no size\r\n")
  let empty = [#("connection", "close"), #("content-length", "0")]
  assert receive_reply(socket) == #(400, empty, "")
  assert rest(socket) == ""
}

/// The handler has the whole body and may have acted on it. So nothing may say that
/// the request was refused. cowboy allows a trailer of 4,096 bytes.
pub fn a_broken_end_after_the_body_gets_no_answer_test() -> Nil {
  let read = process.new_subject()
  use port, _root, _starts <- with_listener(handle: fn(request) {
    process.send(
      read,
      listener.read_body(request.body, max_bytes: 10, within_ms: 5000),
    )
    process.sleep_forever()
    text("")
  })
  let socket = connect(port)
  send(socket, chunked_get <> "2\r\nhi\r\n0\r\nx: 1\r\n")
  assert process.receive(read, within: 5000) == Ok(Ok(<<"hi">>))
  send(socket, string.repeat("x", times: 5000))
  assert rest(socket) == ""
}

/// No answer leaves a connection open on which a trailer may still come.
pub fn a_trailer_that_never_ends_closes_the_connection_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: echo_body(
    _,
    within_ms: 5000,
  ))
  let socket = connect(port)
  send(socket, chunked_get <> "2\r\nhi\r\n0\r\nx: 1\r\n")
  let reply = receive_reply(socket)
  assert reply.2 == "hi"
  assert list.key_find(reply.1, "connection") == Ok("close")
  send(socket, "y")
  assert rest(socket) == ""
}

/// A client may send its whole body before it looks for an answer.
pub fn an_early_answer_waits_for_a_client_that_still_sends_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: fn(_request) {
    response.new(404)
    |> response.set_body(string_tree.new())
    |> response.set_header("connection", "close")
    |> listener.Reply
  })
  let socket = connect(port)
  send(
    socket,
    "PUT / HTTP/1.1\r\nhost: localhost\r\ncontent-length: 100000000\r\n\r\n",
  )
  list.each(list.repeat(Nil, times: 15), fn(_) {
    send(socket, string.repeat("x", times: 1000))
    process.sleep(100)
  })
  assert receive_reply(socket).0 == 404
  assert rest(socket) == ""
}

// -------------------------------------------------------------- lifetime ---

/// ranch clears up by name after a listener that has ended, and may do so after the
/// next one has started. So each start takes a name of its own.
pub fn a_listener_that_ends_starts_again_under_another_name_test() -> Nil {
  use old_port, root, starts <- with_listener(handle: echo_request)
  let old_name = listener_name(old_port)
  let assert [old] = children(root)
  stop(old)
  let assert Ok(Ok(Listening(port:, ..))) =
    process.receive(starts, within: 5000)
  assert listener_name(port) != old_name
  assert exchange(port, get <> "\r\n").0 == 200
}

/// Open connections are not capped (docs/explanation/security-model.md). ranch has a
/// limit of its own, and holds back even `/healthz` above it. More connections than
/// that would take more open files than every machine gives a test.
pub fn connections_have_no_limit_test() -> Nil {
  use port, _root, _starts <- with_listener(handle: echo_request)
  assert max_connections(port) == "infinity"
}

/// On macOS the system reports such a client as an error of the listener, and 20 of
/// them were enough to end it.
pub fn clients_that_reset_at_once_do_not_end_the_listener_test() -> Nil {
  use port, root, starts <- with_listener(handle: echo_request)
  let before = children(root)
  list.each(list.repeat(Nil, times: 300), fn(_) { reset(connect(port)) })
  assert exchange(port, get <> "\r\n").0 == 200
  assert children(root) == before
  assert process.receive(starts, within: 0) == Error(Nil)
}

/// A client that keeps its connection open must not hold up a stop.
pub fn an_idle_connection_does_not_hold_up_a_stop_test() -> Nil {
  use port, root, _starts <- with_listener(handle: echo_request)
  let socket = connect(port)
  send(socket, "GET / HTTP/1.1\r\nhost: localhost\r\n\r\n")
  assert receive_reply(socket).0 == 200
  let assert [listener] = children(root)
  let started_at = monotonic_time(Millisecond)
  stop(listener)
  assert monotonic_time(Millisecond) - started_at < 1000
}

pub fn an_address_that_is_none_is_reported_test() -> Nil {
  let starts = process.new_subject()
  // The supervisor that fails is linked to this process.
  process.trap_exits(True)
  list.each(["localhost", "", "127.1", "[::1]", "é"], fn(host) {
    let assert Error(_) =
      supervisor.new(supervisor.OneForOne)
      |> supervisor.add(listener.supervised(
        host:,
        port: 0,
        on_start: process.send(starts, _),
        on_activity: fn(_activity) { Nil },
        handle: echo_request,
      ))
      |> supervisor.start
    assert process.receive(starts, within: 5000)
      == Ok(Error(listener.ListenError("einval")))
  })
  process.trap_exits(False)
}

// ---------------------------------------------------------------- helpers ---

type Socket

/// Status, headers and body.
type Reply =
  #(Int, List(#(String, String)), String)

type TimeUnit {
  Millisecond
}

@external(erlang, "erlang", "monotonic_time")
fn monotonic_time(unit: TimeUnit) -> Int

@external(erlang, "gen_server", "stop")
fn stop(supervisor: Pid) -> Nil

@external(erlang, "pachinko_owner_test_ffi", "children")
fn children(supervisor: Pid) -> List(Pid)

@external(erlang, "pachinko_owner_test_ffi", "capture_logs")
fn capture_logs(run: fn() -> Nil) -> List(#(String, String))

@external(erlang, "pachinko_raw_http_ffi", "connect")
fn connect(port: Int) -> Socket

@external(erlang, "pachinko_raw_http_ffi", "reset")
fn reset(socket: Socket) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "max_connections")
fn max_connections(port: Int) -> String

@external(erlang, "pachinko_raw_http_ffi", "send")
fn send(socket: Socket, data: String) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "send")
fn send_bytes(socket: Socket, data: BitArray) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "receive_reply")
fn receive_reply(socket: Socket) -> Reply

@external(erlang, "pachinko_raw_http_ffi", "rest")
fn rest(socket: Socket) -> String

@external(erlang, "pachinko_raw_http_ffi", "listener_name")
fn listener_name(port: Int) -> Reference
