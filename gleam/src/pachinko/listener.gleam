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

/// A listener that runs, and the port that it took.
pub type Listening {
  Listening(port: Int, name: Reference, pid: Pid)
}

/// From the first to the second, a request is in progress. The end of a large reply
/// can still be on its way after that. A connection that is killed in between sends
/// no second one.
pub type Activity {
  RequestBegan(connection: Pid, method: String, path: String)
  RequestEnded(connection: Pid)
}

/// The listener as a child for a supervisor. `host` is an IP address, and port 0
/// takes a free port. Each time that the listener starts, `on_start` receives it,
/// or the error, of which the supervisor itself keeps only that a child failed.
///
/// `on_activity` runs in the process of the connection.
///
/// `handle` runs in a process of its own for each request. That process is killed
/// when the client closes the connection. If it crashes, the client gets a 503
/// (ruling O51).
pub fn supervised(
  host host: String,
  port port: Int,
  on_start on_start: fn(Result(Listening, ListenError)) -> Nil,
  on_activity on_activity: fn(Activity) -> Nil,
  handle handle: fn(Request) -> Answer,
) -> ChildSpecification(Nil) {
  use <- supervision.supervisor
  // A new name for each start, because ranch clears up after an old one late.
  let name = reference.new()
  case start_link(name:, host:, port:, handle:, log_crash:, on_activity:) {
    Ok(pid) -> {
      on_start(Ok(Listening(port: listener_port(name), name:, pid:)))
      Ok(actor.Started(pid:, data: Nil))
    }
    Error(error) -> {
      on_start(Error(error))
      Error(actor.InitFailed(error.cause))
    }
  }
}

/// Refuses new connections from now on. Those that are open go on.
pub fn refuse_connections(listening: Listening) -> Nil {
  suspend(listening.name)
}

/// Ends the listener, which is a child of this supervisor, for good. Idle
/// connections close at once. Those that send a reply have this time to finish, and
/// at least half a second. Returns whether that was enough.
pub fn close(
  listening listening: Listening,
  supervisor supervisor: Pid,
  within_ms within_ms: Int,
) -> Bool {
  let Listening(name:, pid:, ..) = listening
  terminate(name:, pid:, supervisor:, within_ms:)
}

/// `cause` names the failure and holds no value of the request (ruling O40).
fn log_crash(cause: String) -> Nil {
  log_error("a request failed: " <> cause)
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
  log_crash log_crash: fn(String) -> Nil,
  on_activity on_activity: fn(Activity) -> Nil,
) -> Result(Pid, ListenError)

@external(erlang, "pachinko_listener_ffi", "port")
fn listener_port(name: Reference) -> Int

@external(erlang, "pachinko_listener_ffi", "suspend")
fn suspend(name: Reference) -> Nil

@external(erlang, "pachinko_listener_ffi", "terminate")
fn terminate(
  name name: Reference,
  pid pid: Pid,
  supervisor supervisor: Pid,
  within_ms within_ms: Int,
) -> Bool

@external(erlang, "pachinko_owner_ffi", "log_error")
fn log_error(message: String) -> Nil
