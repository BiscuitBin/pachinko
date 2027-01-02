//// The service, with a board that a test can stop and kill (ruling O45). The suite in
//// gleam/blackbox/ starts it, and launcher.py there says what it obeys.
////
//// It starts the unmodified service by `serve.run`, as `pachinko.main` does. What it
//// does to the board, it does from outside, to processes that it finds through their
//// supervisor.

import argv
import gleam/erlang/process.{type Pid}
import gleam/io
import pachinko/config
import pachinko/effects
import pachinko/log
import pachinko/serve.{HelpWanted, Host, NotStarted, Stopped}

pub fn main() -> Nil {
  log.hold()
  obey_standard_input(process.self())
  let host =
    Host(
      system: effects.system(),
      on_stop_signal: on_sigterm,
      on_listening: fn(level, address) {
        log.open(level)
        io.println("listening on " <> address)
      },
      change: fn(settings) { settings },
    )
  end_program(case serve.run(arguments: argv.load().arguments, host:) {
    HelpWanted -> 0
    NotStarted(message:) -> {
      io.println_error(message)
      config.failure_exit_status
    }
    Stopped(status:) -> status
  })
}

@external(erlang, "pachinko_launcher_ffi", "obey_standard_input")
fn obey_standard_input(main: Pid) -> Nil

@external(erlang, "pachinko_serve_ffi", "on_sigterm")
fn on_sigterm(run: fn() -> Nil) -> Nil

@external(erlang, "pachinko_serve_ffi", "end_program")
fn end_program(status: Int) -> Nil
