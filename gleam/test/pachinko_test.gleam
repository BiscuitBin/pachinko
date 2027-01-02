import gleam/erlang/process
import gleeunit
import pachinko

pub fn main() -> Nil {
  gleeunit.main()
}

// Expected replies come from docs/reference/http-api.md: "Routes" for /healthz,
// "Error codes" for the empty bodies of 404 and 405.

pub fn healthz_answers_200_ok_as_plain_text_test() -> Nil {
  assert ask("GET", "/healthz") == #(200, "text/plain; charset=utf-8", "ok")
}

pub fn an_unknown_path_answers_404_with_no_body_test() -> Nil {
  assert ask("GET", "/does-not-exist") == #(404, "", "")
}

pub fn a_wrong_method_answers_405_with_no_body_test() -> Nil {
  assert ask("POST", "/healthz") == #(405, "", "")
}

/// Starts the service on a free loopback port and sends it one request over a
/// real socket. The supervisor is linked to the test, so it ends with the test.
fn ask(method: String, path: String) -> #(Int, String, String) {
  let ports = process.new_subject()
  let assert Ok(_supervisor) =
    pachinko.start_supervisor(
      host: "127.0.0.1",
      port: 0,
      when_listening: fn(port) { process.send(ports, port) },
    )
  let assert Ok(port) = process.receive(ports, within: 5000)
  exchange(
    port,
    method <> " " <> path <> " HTTP/1.1\r\nhost: localhost\r\n\r\n",
  )
}

@external(erlang, "pachinko_test_ffi", "ask")
fn exchange(port: Int, request: String) -> #(Int, String, String)
