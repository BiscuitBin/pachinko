//// `serve.run` inside the test runner, in a process of its own, where the program
//// would stand. So a test can take the place of the clock, the signals and the
//// board.

import gleam/erlang/process.{type Subject}
import gleam/int
import gleam/list
import gleam/result
import gleam/string
import pachinko/board_owner.{type Settings}
import pachinko/effects.{type System}
import pachinko/serve.{type Outcome, Host}

pub type Running {
  Running(
    address: String,
    port: Int,
    /// What the program does at a signal.
    signal: fn() -> Nil,
    /// Gets the address each time that the service says it.
    addresses: Subject(String),
    outcomes: Subject(Outcome),
  )
}

/// Starts a service with these flags, on a free port unless they say another.
pub fn start(
  flags flags: List(String),
  change change: fn(Settings) -> Settings,
) -> Running {
  let addresses = process.new_subject()
  let signals = process.new_subject()
  let outcomes = process.new_subject()
  let host =
    Host(
      system: effects.system(),
      on_stop_signal: process.send(signals, _),
      on_listening: fn(_level, address) { process.send(addresses, address) },
      change:,
    )
  let arguments = list.append(["serve", "--listen", "127.0.0.1:0"], flags)
  process.spawn(fn() { process.send(outcomes, serve.run(arguments:, host:)) })
  let assert Ok(signal) = process.receive(signals, within: 30_000)
  let assert Ok(address) = process.receive(addresses, within: 30_000)
  Running(address:, port: port_of(address), signal:, addresses:, outcomes:)
}

/// For a service that does not start.
pub fn run(
  arguments arguments: List(String),
  system system: System,
) -> Outcome {
  let outcomes = process.new_subject()
  let addresses = process.new_subject()
  let host =
    Host(
      system:,
      on_stop_signal: fn(_stop) { Nil },
      on_listening: fn(_level, address) { process.send(addresses, address) },
      change: fn(settings) { settings },
    )
  process.spawn(fn() { process.send(outcomes, serve.run(arguments:, host:)) })
  let assert Ok(outcome) = process.receive(outcomes, within: 30_000)
  assert process.receive(addresses, within: 0) == Error(Nil)
  outcome
}

pub fn port_of(address: String) -> Int {
  let assert Ok(port) =
    string.split(address, on: ":") |> list.last |> result.try(int.parse)
  port
}
