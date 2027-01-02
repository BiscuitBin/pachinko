//// The HTTP listener and its routes.

import gleam/bytes_tree
import gleam/http.{Get}
import gleam/http/request.{type Request}
import gleam/http/response.{type Response}
import gleam/otp/static_supervisor.{type Supervisor}
import gleam/otp/supervision.{type ChildSpecification}
import mist.{type Connection, type ResponseData}

/// The listener, as a child for a supervisor. Port 0 takes a free port.
/// `when_listening` receives the port that the listener took, each time that the
/// listener starts.
pub fn supervised(
  host host: String,
  port port: Int,
  when_listening when_listening: fn(Int) -> Nil,
) -> ChildSpecification(Supervisor) {
  mist.new(route)
  |> mist.bind(host)
  |> mist.port(port)
  |> mist.after_start(fn(port, _scheme, _address) { when_listening(port) })
  |> mist.supervised
}

fn route(request: Request(Connection)) -> Response(ResponseData) {
  case request.method, request.path {
    Get, "/healthz" ->
      reply(200, "ok")
      |> response.set_header("content-type", "text/plain; charset=utf-8")
    _method, "/healthz" -> reply(405, "")
    _method, _path -> reply(404, "")
  }
}

fn reply(status: Int, body: String) -> Response(ResponseData) {
  response.new(status)
  |> response.set_body(mist.Bytes(bytes_tree.from_string(body)))
}
