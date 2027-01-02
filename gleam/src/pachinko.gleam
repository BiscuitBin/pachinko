//// The program: starts the top-level supervisor and keeps running.

import gleam/erlang/process
import gleam/io
import gleam/otp/actor.{type StartResult}
import gleam/otp/static_supervisor.{type Supervisor} as supervisor
import pachinko/http
import pachinko/listener.{type ListenError}

/// Serves on the default address of docs/reference/configuration.md. This
/// process is linked to the supervisor, so the program ends with it.
pub fn main() -> Nil {
  let assert Ok(_supervisor) =
    start_supervisor(host: "127.0.0.1", port: 8080, on_start: fn(started) {
      case started {
        Ok(_port) -> Nil
        Error(error) -> io.println_error("pachinko: " <> error.cause)
      }
    })
  process.sleep_forever()
}

/// Starts the service. Only this starts a listener: the OTP application has no
/// start module, so a test or lint run takes no port by itself. For `on_start`,
/// see `listener.supervised`.
pub fn start_supervisor(
  host host: String,
  port port: Int,
  on_start on_start: fn(Result(Int, ListenError)) -> Nil,
) -> StartResult(Supervisor) {
  supervisor.new(supervisor.OneForOne)
  |> supervisor.add(listener.supervised(
    host:,
    port:,
    on_start:,
    handle: http.route,
  ))
  |> supervisor.start
}
