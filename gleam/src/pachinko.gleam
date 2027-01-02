//// The program. scripts/run_gleam_serve.sh starts it.

import argv
import gleam/io
import pachinko/config
import pachinko/effects
import pachinko/log
import pachinko/serve.{HelpWanted, Host, NotStarted, Stopped}

pub fn main() -> Nil {
  log.hold()
  end_with_launcher()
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
  case serve.run(arguments: argv.load().arguments, host:) {
    HelpWanted -> {
      io.print(config.usage())
      end_program(0)
    }
    NotStarted(message:) -> {
      io.println_error(message)
      end_program(config.failure_exit_status)
    }
    Stopped(status:) -> end_program(status)
  }
}

@external(erlang, "pachinko_serve_ffi", "on_sigterm")
fn on_sigterm(run: fn() -> Nil) -> Nil

@external(erlang, "pachinko_serve_ffi", "end_with_launcher")
fn end_with_launcher() -> Nil

@external(erlang, "pachinko_serve_ffi", "end_program")
fn end_program(status: Int) -> Nil
