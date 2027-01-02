import gleam/erlang/process
import gleam/int
import gleam/string
import gleeunit
import pachinko/effects
import pachinko/serve
import pachinko/support/runner

pub fn main() -> Nil {
  gleeunit.main()
}

// Expected replies come from docs/reference/http-api.md: "Routes" for /healthz,
// "Error codes" for the empty bodies of 404 and 405. Each test compares every
// header but the date, so it also shows that an empty reply has no content type,
// and that no reply names the server.

pub fn healthz_answers_200_ok_as_plain_text_test() -> Nil {
  assert ask("GET", "/healthz")
    == #(
      200,
      [
        #("connection", "close"),
        #("content-length", "2"),
        #("content-type", "text/plain; charset=utf-8"),
      ],
      "ok",
    )
}

pub fn an_unknown_path_answers_404_with_no_body_test() -> Nil {
  let empty = [#("connection", "close"), #("content-length", "0")]
  assert ask("GET", "/does-not-exist") == #(404, empty, "")
  assert ask("GET", "//healthz") == #(404, empty, "")
  assert ask("GET", "/%68ealthz") == #(404, empty, "")
}

pub fn a_wrong_method_answers_405_with_no_body_test() -> Nil {
  let empty = [
    #("allow", "GET"),
    #("connection", "close"),
    #("content-length", "0"),
  ]
  assert ask("POST", "/healthz") == #(405, empty, "")
  assert ask("HEAD", "/healthz") == #(405, empty, "")
}

/// The program itself serves the routes of the queue, with the limits of
/// docs/reference/configuration.md: this payload has the largest size.
pub fn a_record_goes_through_the_service_test() -> Nil {
  use port <- with_service(on_port: 0)
  let payload = string.repeat("AAAA", times: 349_525) <> "AA=="
  let publish = "{\"rank\":1,\"payload\":\"" <> payload <> "\"}"
  let #(status, _headers, body) =
    exchange(port, request(method: "PUT", path: "/records/p/k", body: publish))
  assert #(status, body) == #(200, "{\"outcome\":\"created\"}")
  let #(status, _headers, body) =
    exchange(
      port,
      request(method: "POST", path: "/consumers/c/pull", body: "{\"limit\":1}"),
    )
  assert status == 200
  assert string.contains(body, "\"payload\":\"" <> payload <> "\"")
}

fn request(
  method method: String,
  path path: String,
  body body: String,
) -> String {
  method
  <> " "
  <> path
  <> " HTTP/1.1\r\nhost: localhost\r\nconnection: close\r\ncontent-type: application/json\r\ncontent-length: "
  <> int.to_string(string.code_unit_size(body))
  <> "\r\n\r\n"
  <> body
}

/// The rows in the table of ranch go too, because the next listener would meet them.
/// That the port itself can be taken again shows nothing: another program may have
/// taken it in the meantime.
pub fn stopping_the_service_frees_the_port_test() -> Nil {
  let before = listener_rows()
  let port = with_service(on_port: 0, run: fn(port) { port })
  assert listener_rows_become(before)
  assert !has_socket(port)
}

/// docs/reference/configuration.md, "Start failures".
pub fn a_taken_port_is_reported_with_its_cause_test() -> Nil {
  use port <- with_service(on_port: 0)
  let address = "127.0.0.1:" <> int.to_string(port)
  assert runner.run(
      arguments: ["serve", "--listen", address],
      system: effects.system(),
    )
    == serve.NotStarted(
      "pachinko: cannot listen on " <> address <> ": the address is in use",
    )
}

/// Sends the service one request over a real socket.
fn ask(
  method: String,
  path: String,
) -> #(Int, List(#(String, String)), String) {
  use port <- with_service(on_port: 0)
  exchange(
    port,
    method
      <> " "
      <> path
      <> " HTTP/1.1\r\nhost: localhost\r\nconnection: close\r\n\r\n",
  )
}

/// Runs a function with the port of a started service, and then stops the service.
fn with_service(on_port port: Int, run run: fn(Int) -> result) -> result {
  let listen = "127.0.0.1:" <> int.to_string(port)
  let running =
    runner.start(flags: ["--listen", listen], change: fn(settings) { settings })
  let result = run(running.port)
  running.signal()
  assert process.receive(running.outcomes, within: 30_000)
    == Ok(serve.Stopped(status: 0))
  result
}

/// Whether this program still has a socket on the port.
@external(erlang, "pachinko_test_ffi", "has_socket")
fn has_socket(port: Int) -> Bool

/// What ranch keeps about listeners.
type Rows

@external(erlang, "pachinko_test_ffi", "listener_rows")
fn listener_rows() -> Rows

@external(erlang, "pachinko_test_ffi", "listener_rows_become")
fn listener_rows_become(expected: Rows) -> Bool

@external(erlang, "pachinko_test_ffi", "ask")
fn exchange(
  port: Int,
  request: String,
) -> #(Int, List(#(String, String)), String)
