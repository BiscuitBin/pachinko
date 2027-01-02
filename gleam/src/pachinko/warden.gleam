//// The process that outlives a board. It alone decides whether the service is
//// ready, and it keeps the id of the last lease, so that the next board gives
//// only higher ones (Oracle ruling O15).
////
//// It is started once. If it dies, its supervisor ends the whole service: a second
//// one would know of no lease id.
////
//// It answers at once, whatever the board does, because it waits for nobody.

import gleam/dict.{type Dict}
import gleam/erlang/process.{type Monitor, type Name, type Pid, type Subject}
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/otp/actor.{type Next, type StartResult}
import gleam/result
import pachinko/board_process
import pachinko/gate
import pachinko/lease_id

/// Why no request is taken. `GET /readyz` shows it (rulings O3 and O7).
pub type NotReady {
  /// There was no board yet.
  Starting
  /// The board, the gate or the ticker failed, and a new one is on its way.
  Restarting
  /// The service is stopping, by request or because of a `Failure`.
  Stopping
}

/// Why the service has to end with an error.
pub type Failure {
  /// The board failed too often in too short a time (ruling O6).
  RestartLimitReached
  /// A pull got no lease, because no id can be made. A restart would not help
  /// (ruling O32).
  NoLeaseId(cause: lease_id.SourceFailure)
}

/// The warden's name. Nothing else here has one: a name outlives its process,
/// and a message must not come to a later board by it (ruling O5).
pub opaque type Warden {
  Warden(name: Name(Message))
}

/// What runs, for the one who stops it.
pub type Running {
  Running(
    supervisor: Option(Pid),
    board: Option(Pid),
    gate: Option(Pid),
    ticker: Option(Pid),
  )
}

pub opaque type Message {
  GetReadiness(reply: Subject(Result(Nil, NotReady)))
  GetGate(reply: Subject(Result(gate.Address, NotReady)))
  GetBoard(reply: Subject(Option(board_process.Inbox)))
  GetLastLeaseId(reply: Subject(Int))
  SaveLastLeaseId(last_lease_id: Int, reply: Subject(Nil))
  SupervisorStarted(pid: Pid, reply: Subject(Nil))
  BoardStarted(pid: Pid, inbox: board_process.Inbox, reply: Subject(Nil))
  GateStarted(address: gate.Address, reply: Subject(Nil))
  TickerStarted(pid: Pid, reply: Subject(Nil))
  LeaseIdsEnded(cause: lease_id.SourceFailure, reply: Subject(Nil))
  BeginDrain(reply: Subject(Nil))
  BeginStop(reply: Subject(Running))
  ProcessEnded(down: process.Down)
  SupervisorGaveUp
}

type State {
  State(
    warden: Warden,
    /// The supervisor of this process, and also of the board's supervisor.
    parent: Pid,
    phase: Phase,
    has_served: Bool,
    last_lease_id: Int,
    supervisor: Option(Part(Nil)),
    board: Option(Part(board_process.Inbox)),
    gate: Option(Part(gate.Address)),
    ticker: Option(Part(Nil)),
    watched: Dict(Monitor, PartName),
    /// Who has asked for a stop and has no answer yet.
    stoppers: List(Subject(Running)),
    on_failure: fn(Failure) -> Nil,
  )
}

type Phase {
  InService
  /// `/readyz` says that the service stops, and requests still reach the board.
  Draining
  /// The supervisor of the board has ended, and nobody had asked for it.
  Unsupervised
  Stopped
}

/// A process that runs, as far as the warden knows.
type Part(address) {
  Part(pid: Pid, address: address)
}

type PartName {
  BoardSupervisor
  Board
  Gate
  Ticker
}

/// A warden that is not started yet. Each has a name of its own.
pub fn new() -> Warden {
  Warden(name: process.new_name("pachinko_warden"))
}

/// Starts the warden under the supervisor that calls this.
///
/// `on_failure` runs in the warden. So it must return at once, and ask nothing of
/// this module. It can run more than once.
pub fn start(
  warden: Warden,
  on_failure on_failure: fn(Failure) -> Nil,
) -> StartResult(Nil) {
  let parent = process.self()
  actor.new_with_initialiser(1000, fn(messages) {
    let selector =
      process.new_selector()
      |> process.select(messages)
      |> process.select_monitors(ProcessEnded)
    State(
      warden:,
      parent:,
      phase: InService,
      has_served: False,
      last_lease_id: 0,
      supervisor: None,
      board: None,
      gate: None,
      ticker: None,
      watched: dict.new(),
      stoppers: [],
      on_failure:,
    )
    |> actor.initialised
    |> actor.selecting(selector)
    |> Ok
  })
  |> actor.named(warden.name)
  |> actor.on_message(fn(state, message) { handle(state, message) })
  |> actor.start
}

// ------------------------------------------------------------- questions ---

pub fn readiness(warden: Warden) -> Result(Nil, NotReady) {
  ask(warden, GetReadiness) |> result.unwrap(Error(Stopping))
}

/// The gate that requests go to now. There is one also while the service drains.
pub fn gate(warden: Warden) -> Result(gate.Address, NotReady) {
  ask(warden, GetGate) |> result.unwrap(Error(Stopping))
}

/// From now on `readiness` says `Stopping`.
pub fn begin_drain(warden: Warden) -> Nil {
  ask(warden, BeginDrain) |> result.unwrap(Nil)
}

/// From now on there is no gate to send a request to, and the end of a process is
/// no failure. If the board or another part is just starting, this returns when they
/// all run, so that the answer leaves none out.
pub fn begin_stop(warden: Warden) -> Running {
  ask(warden, BeginStop)
  |> result.unwrap(Running(
    supervisor: None,
    board: None,
    gate: None,
    ticker: None,
  ))
}

/// Fails if the warden has died. The service is ending then.
fn ask(
  warden: Warden,
  question: fn(Subject(answer)) -> Message,
) -> Result(answer, Nil) {
  use pid <- result.try(process.named(warden.name))
  let reply = process.new_subject()
  let monitor = process.monitor(pid)
  deliver(warden:, to: pid, message: question(reply))
  let answer =
    process.new_selector()
    |> process.select_map(reply, Ok)
    |> process.select_specific_monitor(monitor, fn(_down) { Error(Nil) })
    |> process.selector_receive_forever
  process.demonitor_process(monitor)
  answer
}

/// Sends a message to the warden's process as `process.send` does to its name. That
/// would crash the sender if the process has ended.
fn deliver(
  warden warden: Warden,
  to pid: Pid,
  message message: Message,
) -> Nil {
  let _message = erlang_send(pid, #(warden.name, message))
  Nil
}

@external(erlang, "erlang", "send")
fn erlang_send(
  to: Pid,
  message: #(Name(Message), Message),
) -> #(Name(Message), Message)

// --------------------------------------------------- for the other parts ---
//
// These crash if the warden has died, and so end the part that calls them.

pub fn last_lease_id(warden: Warden) -> Int {
  tell(warden, GetLastLeaseId)
}

pub fn save_last_lease_id(
  warden warden: Warden,
  last_lease_id last_lease_id: Int,
) -> Nil {
  tell(warden, SaveLastLeaseId(last_lease_id:, reply: _))
}

/// The board that runs now.
pub fn board(warden: Warden) -> Option(board_process.Inbox) {
  tell(warden, GetBoard)
}

pub fn supervisor_started(warden warden: Warden, pid pid: Pid) -> Nil {
  tell(warden, SupervisorStarted(pid:, reply: _))
}

pub fn board_started(
  warden warden: Warden,
  pid pid: Pid,
  inbox inbox: board_process.Inbox,
) -> Nil {
  tell(warden, BoardStarted(pid:, inbox:, reply: _))
}

pub fn gate_started(
  warden warden: Warden,
  address address: gate.Address,
) -> Nil {
  tell(warden, GateStarted(address:, reply: _))
}

pub fn ticker_started(warden warden: Warden, pid pid: Pid) -> Nil {
  tell(warden, TickerStarted(pid:, reply: _))
}

pub fn no_lease_id(
  warden warden: Warden,
  cause cause: lease_id.SourceFailure,
) -> Nil {
  tell(warden, LeaseIdsEnded(cause:, reply: _))
}

fn tell(warden: Warden, message: fn(Subject(answer)) -> Message) -> answer {
  process.call_forever(process.named_subject(warden.name), message)
}

// --------------------------------------------------------------- process ---

fn handle(state: State, message: Message) -> Next(State, Message) {
  actor.continue(case message {
    GetReadiness(reply:) -> answer(state:, reply:, with: find_readiness(state))
    GetGate(reply:) -> answer(state:, reply:, with: find_gate(state))
    GetBoard(reply:) ->
      answer(
        state:,
        reply:,
        with: option.map(state.board, fn(part) { part.address }),
      )
    GetLastLeaseId(reply:) -> answer(state:, reply:, with: state.last_lease_id)
    SaveLastLeaseId(last_lease_id:, reply:) ->
      State(..state, last_lease_id:) |> answer(reply:, with: Nil)
    SupervisorStarted(pid:, reply:) ->
      State(..state, supervisor: Some(Part(pid:, address: Nil)))
      |> watch(name: BoardSupervisor, pid:)
      |> answer_stoppers
      |> answer(reply:, with: Nil)
    // A part that starts takes the place of one that has ended, and those after it
    // have ended too. The news of that may still be on its way.
    BoardStarted(pid:, inbox:, reply:) ->
      State(
        ..state,
        board: Some(Part(pid:, address: inbox)),
        gate: None,
        ticker: None,
      )
      |> watch(name: Board, pid:)
      |> answer(reply:, with: Nil)
    GateStarted(address:, reply:) ->
      State(..state, gate: Some(Part(pid: address.pid, address:)), ticker: None)
      |> watch(name: Gate, pid: address.pid)
      |> answer(reply:, with: Nil)
    TickerStarted(pid:, reply:) ->
      State(..state, ticker: Some(Part(pid:, address: Nil)))
      |> note_serving
      |> watch(name: Ticker, pid:)
      |> answer_stoppers
      |> answer(reply:, with: Nil)
    LeaseIdsEnded(cause:, reply:) -> {
      log_error("no lease id can be made, and the service stops")
      let state = State(..state, phase: drain(state.phase))
      state.on_failure(NoLeaseId(cause))
      answer(state:, reply:, with: Nil)
    }
    BeginDrain(reply:) ->
      State(..state, phase: drain(state.phase)) |> answer(reply:, with: Nil)
    BeginStop(reply:) ->
      case state.phase, state.stoppers {
        InService, _ | Draining, _ | Stopped, [_, ..] ->
          State(..state, phase: Stopped, stoppers: [reply, ..state.stoppers])
          |> answer_stoppers
        // Nothing starts any more.
        Unsupervised, _ | Stopped, [] ->
          State(..state, phase: Stopped)
          |> answer(reply:, with: find_running(state))
      }
    ProcessEnded(down:) -> note_end(state, down)
    SupervisorGaveUp -> note_giving_up(state)
  })
}

fn answer(
  state state: State,
  reply reply: Subject(a),
  with answer: a,
) -> State {
  process.send(reply, answer)
  state
}

fn find_readiness(state: State) -> Result(Nil, NotReady) {
  case state.phase, find_gate(state) {
    InService, Ok(_address) -> Ok(Nil)
    InService, Error(reason) -> Error(reason)
    Draining, _ | Unsupervised, _ | Stopped, _ -> Error(Stopping)
  }
}

fn find_gate(state: State) -> Result(gate.Address, NotReady) {
  case state.phase, gate_if_all_run(state) {
    InService, Ok(address) | Draining, Ok(address) -> Ok(address)
    Draining, Error(Nil) | Unsupervised, _ | Stopped, _ -> Error(Stopping)
    InService, Error(Nil) ->
      case state.has_served {
        True -> Error(Restarting)
        False -> Error(Starting)
      }
  }
}

/// The gate can have failed while the ticker started.
fn note_serving(state: State) -> State {
  let has_served = state.has_served || result.is_ok(gate_if_all_run(state))
  State(..state, has_served:)
}

fn gate_if_all_run(state: State) -> Result(gate.Address, Nil) {
  case state.board, state.gate, state.ticker {
    Some(_), Some(gate), Some(_) -> Ok(gate.address)
    _, _, _ -> Error(Nil)
  }
}

fn find_running(state: State) -> Running {
  Running(
    supervisor: option.map(state.supervisor, fn(part) { part.pid }),
    board: option.map(state.board, fn(part) { part.pid }),
    gate: option.map(state.gate, fn(part) { part.pid }),
    ticker: option.map(state.ticker, fn(part) { part.pid }),
  )
}

fn drain(phase: Phase) -> Phase {
  case phase {
    InService | Draining -> Draining
    Unsupervised -> Unsupervised
    Stopped -> Stopped
  }
}

/// A monitor is a signal on its way. The part answers which processes monitor it once
/// it has taken that signal, so it cannot end unseen in between. Its reason would then
/// be lost, and an end that was asked for would look like a failure. To ask whether it
/// is alive is not enough: about 1 in 1000 reasons were still lost.
fn watch(state state: State, name name: PartName, pid pid: Pid) -> State {
  let watched = dict.insert(state.watched, process.monitor(pid), name)
  let _watchers = process_info(pid, MonitoredBy)
  State(..state, watched:)
}

type ProcessItem {
  MonitoredBy
}

type ProcessInfo

@external(erlang, "erlang", "process_info")
fn process_info(pid: Pid, item: ProcessItem) -> ProcessInfo

/// Another process can have taken the place of the part already.
fn note_end(state: State, down: process.Down) -> State {
  let name = dict.get(state.watched, down.monitor)
  let state = State(..state, watched: dict.delete(state.watched, down.monitor))
  case name, down {
    Ok(name), process.ProcessDown(pid:, reason:, ..) -> {
      log_failure(state:, name:, reason:)
      case name {
        BoardSupervisor ->
          State(..state, supervisor: None) |> note_supervisor_end
        Board -> State(..state, board: unless_ended(state.board, pid))
        Gate -> State(..state, gate: unless_ended(state.gate, pid))
        Ticker -> State(..state, ticker: unless_ended(state.ticker, pid))
      }
    }
    _, _ -> state
  }
}

fn unless_ended(
  part: Option(Part(address)),
  ended: Pid,
) -> Option(Part(address)) {
  case part {
    Some(Part(pid:, ..)) if pid == ended -> None
    _ -> part
  }
}

fn log_failure(
  state state: State,
  name name: PartName,
  reason reason: process.ExitReason,
) -> Nil {
  case state.phase, failure(reason) {
    Stopped, _ | _, Error(Nil) -> Nil
    InService, Ok(cause) | Draining, Ok(cause) | Unsupervised, Ok(cause) -> {
      let name = case name {
        BoardSupervisor -> "the supervisor of the board"
        Board -> "the board"
        Gate -> "the gate"
        Ticker -> "the ticker"
      }
      log_error(name <> " failed: " <> cause)
    }
  }
}

/// The supervisor of the board ends for the same reason when it gives up and when its
/// own supervisor stops it. What tells them apart is whether that one goes on. The
/// question is asked by another process, because the warden waits for nobody.
fn note_supervisor_end(state: State) -> State {
  case state.phase {
    InService | Draining -> {
      let warden = process.self()
      when_running(state.parent, fn() {
        deliver(warden: state.warden, to: warden, message: SupervisorGaveUp)
      })
      State(..state, phase: Unsupervised)
    }
    Unsupervised -> state
    Stopped -> send_running(state)
  }
}

/// Answers those who stop the service, if nothing is starting.
fn answer_stoppers(state: State) -> State {
  case state.supervisor, gate_if_all_run(state) {
    Some(_), Ok(_address) -> send_running(state)
    _, _ -> state
  }
}

fn send_running(state: State) -> State {
  list.each(state.stoppers, process.send(_, find_running(state)))
  State(..state, stoppers: [])
}

/// Counts also if somebody has asked for a stop in the meantime: the board had failed
/// before that.
fn note_giving_up(state: State) -> State {
  log_error("the board does not start again, and the service stops")
  state.on_failure(RestartLimitReached)
  State(..state, phase: Stopped)
}

/// Runs the function in a process of its own, when the supervisor has an ear for it.
/// One that is stopping has none any more.
@external(erlang, "pachinko_owner_ffi", "when_running")
fn when_running(supervisor: Pid, run: fn() -> Nil) -> Nil

@external(erlang, "pachinko_owner_ffi", "failure")
fn failure(reason: process.ExitReason) -> Result(String, Nil)

@external(erlang, "pachinko_owner_ffi", "log_error")
fn log_error(message: String) -> Nil
