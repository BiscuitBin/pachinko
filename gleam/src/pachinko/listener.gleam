//// The HTTP listener: hands each request to a function and sends its answer. What
//// it guarantees beyond that is in `supervised`.

import gleam/erlang/process.{type Pid}
import gleam/erlang/reference.{type Reference}
import gleam/http/response.{type Response}
import gleam/otp/actor
import gleam/otp/supervision.{type ChildSpecification}
import gleam/string_tree.{type StringTree}

pub type Request {
  /// The path is as it came: neither decoded nor cleaned, and without the
  /// query. A header name is in lower case, and a value may be no UTF-8. Two
  /// headers with one name are one here, with a comma between the values.
  Request(
    method: String,
    path: String,
    headers: List(#(String, BitArray)),
    body: Body,
  )
}

/// A body that is still to be read, if there is one.
pub type Body

pub type BodyFault {
  TooLarge
  TooSlow
}

pub type Answer {
  Reply(response: Response(StringTree))
  /// Closes the connection without a reply.
  HangUp
}

/// Why the listener could not listen, such as `eaddrinuse`.
pub type ListenError {
  ListenError(cause: String)
}

/// The listener as a child for a supervisor. `host` is an IP address, and port 0
/// takes a free port. Each time that the listener starts, `on_start` receives the
/// port that it took, or the error, of which the supervisor itself keeps only that
/// a child failed.
///
/// `handle` runs in a process of its own for each request. That process is killed
/// when the client closes the connection. If it crashes, the client gets a 503
/// (ruling O51).
pub fn supervised(
  host host: String,
  port port: Int,
  on_start on_start: fn(Result(Int, ListenError)) -> Nil,
  handle handle: fn(Request) -> Answer,
) -> ChildSpecification(Nil) {
  use <- supervision.supervisor
  // A new name for each start, because ranch clears up after an old one late.
  let name = reference.new()
  case start_link(name:, host:, port:, handle:, log_crash:) {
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

/// `cause` is `Error` for an exit that is no failure, such as `normal`.
fn log_crash(cause: Result(String, Nil)) -> Nil {
  log_error(case cause {
    Ok(cause) -> "a request failed: " <> cause
    Error(Nil) -> "a request ended without an answer"
  })
}

/// Whether the request has a body, read or not.
@external(erlang, "pachinko_listener_ffi", "has_body")
pub fn has_body(body: Body) -> Bool

/// Reads the whole body. This can be done once, and only by the process that
/// handles the request. A body that says it is too long is not read, and of one
/// that does not say so only a little more than the limit. After a fault the
/// connection is of no use for another request.
@external(erlang, "pachinko_listener_ffi", "read_body")
pub fn read_body(
  body body: Body,
  max_bytes max_bytes: Int,
  within_ms within_ms: Int,
) -> Result(BitArray, BodyFault)

@external(erlang, "pachinko_listener_ffi", "start_link")
fn start_link(
  name name: Reference,
  host host: String,
  port port: Int,
  handle handle: fn(Request) -> Answer,
  log_crash log_crash: fn(Result(String, Nil)) -> Nil,
) -> Result(Pid, ListenError)

@external(erlang, "pachinko_listener_ffi", "port")
fn listener_port(name: Reference) -> Int

@external(erlang, "pachinko_owner_ffi", "log_error")
fn log_error(message: String) -> Nil
