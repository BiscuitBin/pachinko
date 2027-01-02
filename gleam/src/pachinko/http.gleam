//// The routes of docs/reference/http-api.md.

import gleam/http/response.{type Response}
import pachinko/listener.{type Request}

pub fn route(request: Request) -> Response(String) {
  case request.method, request.path {
    "GET", "/healthz" ->
      reply(200, "ok")
      |> response.set_header("content-type", "text/plain; charset=utf-8")
    _method, "/healthz" -> reply(405, "") |> response.set_header("allow", "GET")
    _method, _path -> reply(404, "")
  }
}

fn reply(status: Int, body: String) -> Response(String) {
  response.new(status) |> response.set_body(body)
}
