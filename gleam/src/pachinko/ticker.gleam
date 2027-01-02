//// The process that lets time pass for the board. It sends a tick, waits until the
//// board is done with it, and then pauses for `--sweep-ms`. So there is never more
//// than one tick on its way. If the board dies, the supervisor ends the ticker.

import gleam/erlang/process.{type Subject}
import gleam/otp/actor.{type StartResult}
import pachinko/effects.{type Effects}

type Message {
  PauseOver
  TickDone
}

/// `ticks` is where the board takes its ticks.
pub fn start(
  ticks ticks: Subject(Subject(Nil)),
  sweep_ms sweep_ms: Int,
  effects effects: Effects,
) -> StartResult(Nil) {
  actor.new_with_initialiser(1000, fn(_subject) {
    let alarm = process.new_subject()
    let done = process.new_subject()
    let pause = fn() {
      // Nothing ever ends a pause early.
      let _stop_alarm = effects.set_alarm(alarm, sweep_ms)
      Nil
    }
    let tick = fn() { process.send(ticks, done) }
    pause()
    let selector =
      process.new_selector()
      |> process.select_map(alarm, fn(_nil) { PauseOver })
      |> process.select_map(done, fn(_nil) { TickDone })
    actor.initialised(#(pause, tick)) |> actor.selecting(selector) |> Ok
  })
  |> actor.on_message(fn(state, message) {
    let #(pause, tick) = state
    case message {
      PauseOver -> tick()
      TickDone -> pause()
    }
    actor.continue(state)
  })
  |> actor.start
}
