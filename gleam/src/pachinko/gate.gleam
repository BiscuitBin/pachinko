//// The gate in front of the board: one waiting line, first come first served, and
//// one request at the board at a time (Oracle ruling O28). Nobody is refused
//// because the line is long. Ticks do not go through the gate.
////
//// # The hand-over
////
//// A caller (the process that calls `ask`) speaks only to the gate, and the board
//// answers only to the gate.
////
//// 1. The caller sends its request and sets an alarm for its deadline.
//// 2. When the board is free, the gate takes the next request from the line. It
////    drops a request whose caller is dead or whose deadline has passed.
////    Otherwise it tells the caller `Sent`, and then sends the request to the
////    board.
//// 3. The board does the work and tells the gate, which passes the answer on. Now
////    the board is free.
////
//// **The gate alone decides** whether a request timed out before or after it was
//// sent. When the alarm goes off, the caller asks the gate to withdraw the
//// request and goes on waiting. The gate takes one message after the other, so
//// each caller that lives gets one last notice: an answer or a `TimedOut`.
////
//// **The place at the board is free again** when the board says that it is done
//// with the request, and for no other reason. The gate itself sends the request,
//// so no death of a caller can lose the place.
////
//// | What happens | Just before the request is sent | Just after |
//// | --- | --- | --- |
//// | The caller's time runs out | The request leaves the line, and the caller gets `TimedOut(sent: False)` | The caller gets `TimedOut(sent: True)`. The board leaves out a pull that it has not begun, and does everything else. The gate drops the answer |
//// | The caller dies | The gate drops the request when its turn comes | The board leaves out a pull that it has not begun, and does everything else. The gate's answer reaches nobody |
//// | The board dies | Its supervisor ends the gate too. The caller, which monitors the gate, gets `GateEnded(sent: False)`: nothing was applied | `GateEnded(sent: True)`: nobody knows whether it was applied |
//// | The gate dies | As when the board dies, but the board lives on | The same. The board finishes the request, and its answer goes to the dead gate. What the new gate sends waits behind it |
////
//// `Sent` and the end of the gate come to the caller from one process, and Erlang
//// keeps their order. So a caller that has seen no `Sent` when the gate ends knows
//// that the board never got the request. That is why it does not monitor the board.

import gleam/dict.{type Dict}
import gleam/erlang/process.{type Pid, type Subject}
import gleam/erlang/reference.{type Reference}
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/otp/actor.{type Next, type StartResult}
import pachinko/board_process.{type Answer, type Inbox, type Work}
import pachinko/effects.{type Effects}

// --------------------------------------------------------------- caller ---

pub type Ending {
  Answered(answer: Answer)
  TimedOut(sent: Bool)
  /// The gate has ended, and most often the board too.
  GateEnded(sent: Bool)
}

type Event {
  Noticed(notice: Notice)
  AlarmRang
  GateDown
}

/// Has the board do the work, and waits for the answer until the deadline, a time
/// of `Effects.now_ms`. Leaves no message behind for the calling process.
pub fn ask(
  gate gate: Address,
  work work: Work,
  deadline_ms deadline_ms: Int,
  effects effects: Effects,
) -> Ending {
  let ticket = reference.new()
  let notices = process.new_subject()
  let alarm = process.new_subject()
  let monitor = process.monitor(gate.pid)
  let caller = process.self()
  process.send(
    gate.messages,
    Submit(Request(ticket:, caller:, notices:, work:, deadline_ms:)),
  )
  let stop_alarm =
    effects.set_alarm(alarm, int.max(0, deadline_ms - effects.now_ms()))
  let ending =
    process.new_selector()
    |> process.select_map(notices, Noticed)
    |> process.select_map(alarm, fn(_nil) { AlarmRang })
    |> process.select_specific_monitor(monitor, fn(_down) { GateDown })
    |> wait(sent: False, stop_alarm:, withdraw: fn() {
      process.send(gate.messages, Withdraw(ticket))
    })
  process.demonitor_process(monitor)
  ending
}

fn wait(
  events: process.Selector(Event),
  sent sent: Bool,
  stop_alarm stop_alarm: fn() -> Nil,
  withdraw withdraw: fn() -> Nil,
) -> Ending {
  case process.selector_receive_forever(events) {
    Noticed(Sent) -> wait(events, sent: True, stop_alarm:, withdraw:)
    Noticed(Ended(ending)) -> {
      stop_alarm()
      ending
    }
    AlarmRang -> {
      withdraw()
      // It rings only once.
      wait(events, sent:, stop_alarm: fn() { Nil }, withdraw:)
    }
    GateDown -> {
      stop_alarm()
      GateEnded(sent:)
    }
  }
}

// ----------------------------------------------------------------- gate ---

/// Where to reach one gate. It ends with that gate, so nothing that is sent here
/// can come to a later board.
pub type Address {
  Address(pid: Pid, messages: Subject(Message))
}

pub opaque type Message {
  Submit(request: Request)
  Withdraw(ticket: Reference)
  Done(answer: Option(Answer))
}

type Request {
  Request(
    ticket: Reference,
    caller: Pid,
    notices: Subject(Notice),
    work: Work,
    deadline_ms: Int,
  )
}

/// What the gate tells a caller.
type Notice {
  Sent
  /// The last notice.
  Ended(ending: Ending)
}

type State {
  State(
    board: Inbox,
    done: Subject(Option(Answer)),
    now_ms: fn() -> Int,
    at_board: Option(AtBoard),
    /// The requests that wait. `line` holds their order, and may still name one
    /// that was withdrawn.
    waiting: Dict(Reference, Request),
    line: Line,
  )
}

type AtBoard {
  AtBoard(request: Request, caller_waits: Bool)
}

/// The front of the line, and the rest from the back.
type Line {
  Line(front: List(Reference), back: List(Reference))
}

pub fn start(
  board board: Inbox,
  now_ms now_ms: fn() -> Int,
) -> StartResult(Address) {
  actor.new_with_initialiser(1000, fn(messages) {
    let done = process.new_subject()
    let selector =
      process.new_selector()
      |> process.select(messages)
      |> process.select_map(done, Done)
    State(
      board:,
      done:,
      now_ms:,
      at_board: None,
      waiting: dict.new(),
      line: Line(front: [], back: []),
    )
    |> actor.initialised
    |> actor.selecting(selector)
    |> actor.returning(Address(pid: process.self(), messages:))
    |> Ok
  })
  |> actor.on_message(fn(state, message) {
    use <- contain
    handle(state, message)
  })
  |> actor.start
}

fn handle(state: State, message: Message) -> Next(State, Message) {
  actor.continue(case message {
    Submit(request:) -> state |> enter(request) |> send_next
    Withdraw(ticket:) -> withdraw(state, ticket)
    Done(answer:) -> state |> finish(answer) |> send_next
  })
}

/// Keeps what a request holds out of the reason that the process ends with.
@external(erlang, "pachinko_owner_ffi", "contain")
fn contain(run: fn() -> a) -> a

fn enter(state: State, request: Request) -> State {
  let Line(front:, back:) = state.line
  State(
    ..state,
    waiting: dict.insert(state.waiting, request.ticket, request),
    line: Line(front:, back: [request.ticket, ..back]),
  )
}

/// Sends the next request to the board, if the board is free.
fn send_next(state: State) -> State {
  case state.at_board, state.line {
    Some(_), _ | None, Line(front: [], back: []) -> state
    None, Line(front: [], back:) ->
      send_next(State(..state, line: Line(front: list.reverse(back), back: [])))
    None, Line(front: [ticket, ..front], back:) -> {
      let state = State(..state, line: Line(front:, back:))
      case dict.get(state.waiting, ticket) {
        Ok(request) ->
          State(..state, waiting: dict.delete(state.waiting, ticket))
          |> send_or_drop(request)
          |> send_next
        Error(Nil) -> send_next(state)
      }
    }
  }
}

fn send_or_drop(state: State, request: Request) -> State {
  let Request(ticket:, caller:, work:, deadline_ms:, ..) = request
  case process.is_alive(caller), state.now_ms() < deadline_ms {
    False, _ -> state
    True, False -> {
      process.send(request.notices, Ended(TimedOut(sent: False)))
      state
    }
    True, True -> {
      process.send(request.notices, Sent)
      process.send(
        state.board.requests,
        board_process.Request(ticket:, caller:, work:, done: state.done),
      )
      State(..state, at_board: Some(AtBoard(request:, caller_waits: True)))
    }
  }
}

/// Does nothing if the request is done: its caller already has the answer.
fn withdraw(state: State, ticket: Reference) -> State {
  case state.at_board, dict.get(state.waiting, ticket) {
    _, Ok(request) -> {
      process.send(request.notices, Ended(TimedOut(sent: False)))
      State(..state, waiting: dict.delete(state.waiting, ticket))
    }
    Some(AtBoard(request:, ..)), Error(Nil) if request.ticket == ticket -> {
      process.send(state.board.withdrawals, ticket)
      process.send(request.notices, Ended(TimedOut(sent: True)))
      State(..state, at_board: Some(AtBoard(request:, caller_waits: False)))
    }
    _, Error(Nil) -> state
  }
}

fn finish(state: State, answer: Option(Answer)) -> State {
  case state.at_board, answer {
    Some(AtBoard(request:, caller_waits: True)), Some(answer) ->
      process.send(request.notices, Ended(Answered(answer)))
    _, _ -> Nil
  }
  State(..state, at_board: None)
}
