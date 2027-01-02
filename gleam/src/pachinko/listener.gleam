//// The HTTP listener: hands each request to a function and sends its reply.

import gleam/erlang/process.{type Pid}
import gleam/erlang/reference.{type Reference}
import gleam/http/response.{type Response}
import gleam/otp/actor
import gleam/otp/supervision.{type ChildSpecification}

pub type Request {
  /// The path is as it came: neither decoded nor cleaned, and without the
  /// query. A header name is in lower case, and a value may be no UTF-8.
  Request(method: String, path: String, headers: List(#(String, BitArray)))
}

/// Why the listener could not listen, such as `eaddrinuse`.
pub type ListenError {
  ListenError(cause: String)
}

/// The listener as a child for a supervisor. `host` is an IP address, and port 0
/// takes a free port. Each time that the listener starts, `on_start` receives the
/// port that it took, or the error, of which the supervisor itself keeps only that
/// a child failed.
pub fn supervised(
  host host: String,
  port port: Int,
  on_start on_start: fn(Result(Int, ListenError)) -> Nil,
  handle handle: fn(Request) -> Response(String),
) -> ChildSpecification(Nil) {
  let name = reference.new()
  use <- supervision.supervisor
  case start_link(name, host, port, handle) {
    Ok(pid) -> {
      on_start(Ok(listener_port(name)))
      Ok(actor.Started(pid:, data: Nil))
    }
    Error(error) -> {
      on_start(Error(error))
      Error(actor.InitFailed(error.cause))
    }
  }
}

@external(erlang, "pachinko_listener_ffi", "start_link")
fn start_link(
  name: Reference,
  host: String,
  port: Int,
  handle: fn(Request) -> Response(String),
) -> Result(Pid, ListenError)

@external(erlang, "pachinko_listener_ffi", "port")
fn listener_port(name: Reference) -> Int
