//// The program: starts the top-level supervisor and keeps running.

import gleam/erlang/process
import gleam/int
import gleam/io
import gleam/otp/actor.{type StartResult}
import gleam/otp/static_supervisor.{type Supervisor} as supervisor
import pachinko/http

/// Serves on the default address of docs/reference/configuration.md. This
/// process is linked to the supervisor, so the program ends with it.
pub fn main() -> Nil {
  let host = "127.0.0.1"
  let assert Ok(_supervisor) =
    start_supervisor(host:, port: 8080, when_listening: fn(port) {
      io.println("listening on " <> host <> ":" <> int.to_string(port))
    })
  process.sleep_forever()
}

/// Starts the service. Only this starts a listener: the OTP application has no
/// start module, so a test or lint run takes no port by itself.
pub fn start_supervisor(
  host host: String,
  port port: Int,
  when_listening when_listening: fn(Int) -> Nil,
) -> StartResult(Supervisor) {
  supervisor.new(supervisor.OneForOne)
  |> supervisor.add(http.supervised(host:, port:, when_listening:))
  |> supervisor.start
}
