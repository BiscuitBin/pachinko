//// The process that holds the board. It does one thing at a time: a request that
//// the gate sent, or a tick. A tick that is there goes first.

import gleam/bool
import gleam/erlang/process.{type Pid, type Subject}
import gleam/erlang/reference.{type Reference}
import gleam/option.{type Option, None, Some}
import gleam/otp/actor.{type Next, type StartResult}
import pachinko/board.{type Board, type Command, type Defect, type LeaseView}
import pachinko/effects.{type Effects}

/// `pachinko/board.apply`. A test can wait or fail in its own before it calls
/// that.
pub type Apply =
  fn(Board, Command, Int, Int) -> #(Board, board.Answer)

pub type Setup {
  Setup(
    config: board.Config,
    effects: Effects,
    apply: Apply,
    /// The id of the last lease that a board before this one gave, or 0.
    last_lease_id: Int,
    /// Keeps the id for a board after this one, before it returns.
    save_last_lease_id: fn(Int) -> Nil,
    /// Told before the one who sent the command.
    on_defect: fn(Defect) -> Nil,
  )
}

/// Where the process takes its messages.
pub type Inbox {
  Inbox(
    requests: Subject(Request),
    /// A tick carries where to say that it is done.
    ticks: Subject(Subject(Nil)),
    /// Requests that have timed out since they were sent.
    withdrawals: Subject(Reference),
  )
}

pub type Request {
  Request(
    ticket: Reference,
    caller: Pid,
    work: Work,
    /// Gets one message for each request: what came of it, or `None` for a pull
    /// that was left out.
    done: Subject(Option(Answer)),
  )
}

pub type Work {
  Apply(command: Command)
  /// What `GET /consumers/{consumer_id}/lease` shows. It changes nothing.
  ReadLease(consumer: String)
}

pub type Answer {
  Applied(answer: board.Answer)
  LeaseRead(lease: Option(LeaseView))
}

type State {
  State(setup: Setup, inbox: Inbox, board: Board)
}

type Message {
  Requested(request: Request)
  Ticked(done: Subject(Nil))
  Withdrawn
  LinkedEnded(pid: Pid)
}

/// Starts the process under the supervisor that calls this. When that one asks it
/// to stop, it finishes what it is doing first.
pub fn start(setup: Setup) -> StartResult(Inbox) {
  let parent = process.self()
  actor.new_with_initialiser(1000, fn(_subject) {
    case
      board.start_with_last_lease_id(
        config: setup.config,
        last_lease_id: setup.last_lease_id,
      )
    {
      Error(_bounds) -> Error("the configuration of the board breaks a bound")
      Ok(board) -> {
        process.trap_exits(True)
        let inbox =
          Inbox(
            requests: process.new_subject(),
            ticks: process.new_subject(),
            withdrawals: process.new_subject(),
          )
        actor.initialised(State(setup:, inbox:, board:))
        |> actor.selecting(select_all(inbox))
        |> actor.returning(inbox)
        |> Ok
      }
    }
  })
  |> actor.on_message(fn(state, message) { handle(state:, message:, parent:) })
  |> actor.start
}

fn select_all(inbox: Inbox) -> process.Selector(Message) {
  process.new_selector()
  |> process.select_map(inbox.requests, Requested)
  |> process.select_map(inbox.ticks, Ticked)
  |> process.select_map(inbox.withdrawals, fn(_ticket) { Withdrawn })
  |> process.select_trapped_exits(fn(exit) { LinkedEnded(exit.pid) })
}

fn handle(
  state state: State,
  message message: Message,
  parent parent: Pid,
) -> Next(State, Message) {
  case message {
    Requested(request:) ->
      state |> take_waiting_tick |> perform(request) |> actor.continue
    Ticked(done:) -> state |> tick(done) |> actor.continue
    // Too late: the request is done.
    Withdrawn -> actor.continue(state)
    LinkedEnded(pid:) if pid == parent -> actor.stop()
    LinkedEnded(..) -> actor.stop_abnormal("a linked process ended")
  }
}

fn take_waiting_tick(state: State) -> State {
  case process.receive(state.inbox.ticks, within: 0) {
    Ok(done) -> tick(state, done)
    Error(Nil) -> state
  }
}

fn tick(state: State, done: Subject(Nil)) -> State {
  let #(state, _answer) = apply(state, board.Tick)
  process.send(done, Nil)
  state
}

fn perform(state: State, request: Request) -> State {
  let #(state, answer) = case request.work {
    Apply(command: board.Pull(..) as command) -> {
      use <- bool.guard(when: is_abandoned(state, request), return: #(
        state,
        None,
      ))
      let #(state, answer) = apply(state, command)
      #(state, Some(Applied(answer)))
    }
    Apply(command:) -> {
      let #(state, answer) = apply(state, command)
      #(state, Some(Applied(answer)))
    }
    ReadLease(consumer:) -> #(
      state,
      Some(LeaseRead(board.lease_view(board: state.board, consumer:))),
    )
  }
  process.send(request.done, answer)
  state
}

/// Whether nobody waits for the request. A pull would then hand out a lease that
/// nobody knows of (docs/reference/http-api.md, "Timeout and lost pull replies").
fn is_abandoned(state: State, request: Request) -> Bool {
  !process.is_alive(request.caller)
  || is_withdrawn(state.inbox.withdrawals, request.ticket)
}

/// Takes the withdrawals that are there. Those of earlier requests came too late.
fn is_withdrawn(withdrawals: Subject(Reference), ticket: Reference) -> Bool {
  case process.receive(withdrawals, within: 0) {
    Ok(withdrawn) -> withdrawn == ticket || is_withdrawn(withdrawals, ticket)
    Error(Nil) -> False
  }
}

fn apply(state: State, command: Command) -> #(State, board.Answer) {
  let State(setup:, board:, ..) = state
  let now_ms = setup.effects.now_ms()
  let #(next, answer) = setup.apply(board, command, now_ms, setup.effects.seed)
  case answer {
    board.Failed(defect:) -> {
      setup.on_defect(defect)
      #(state, answer)
    }
    _ -> #(commit_transition(state, next), answer)
  }
}

/// Makes a change of the board hold. Until this returns, nobody has seen the
/// change, and the answer goes out after it. So this is the place for a
/// write-ahead log: first write and sync the change, here at the top.
fn commit_transition(state: State, next: Board) -> State {
  let last_lease_id = board.last_lease_id(next)
  case last_lease_id == board.last_lease_id(state.board) {
    True -> Nil
    False -> state.setup.save_last_lease_id(last_lease_id)
  }
  State(..state, board: next)
}
