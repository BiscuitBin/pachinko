//// The program: starts the top-level supervisor and keeps running.

import gleam/erlang/process
import gleam/io
import gleam/otp/actor.{type StartResult}
import gleam/otp/static_supervisor.{type Supervisor} as supervisor
import gleam/result
import pachinko/board_owner
import pachinko/config
import pachinko/effects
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

/// Starts the service with the default settings. Only this starts a listener: the
/// OTP application has no start module, so a test or lint run takes no port by
/// itself. For `on_start`, see `listener.supervised`.
pub fn start_supervisor(
  host host: String,
  port port: Int,
  on_start on_start: fn(Result(Int, ListenError)) -> Nil,
) -> StartResult(Supervisor) {
  // nolint: assert_ok_pattern -- the defaults are valid
  let assert Ok(config.Serve(config)) = config.parse(["serve"])
  use effects <- result.try(
    effects.start(effects.system())
    |> result.map_error(fn(error) {
      actor.InitFailed(effects.start_error_message(error))
    }),
  )
  // The warden has logged the failure. Nothing ends the program for it yet.
  let on_failure = fn(_failure) { Nil }
  let board =
    board_owner.new(board_owner.settings(config:, effects:, on_failure:))
  supervisor.new(supervisor.OneForOne)
  |> supervisor.auto_shutdown(supervisor.AnySignificant)
  |> supervisor.add(board_owner.warden_child(board))
  |> supervisor.add(
    listener.supervised(host:, port:, on_start:, handle: http.handle(
      request: _,
      service: board,
      config:,
    )),
  )
  |> supervisor.add(board_owner.board_child(board))
  |> supervisor.start
}
