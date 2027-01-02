//// The process that outlives a board. It alone decides whether the service is
//// ready, and it keeps the id of the last lease, so that the next board gives
//// only higher ones (Oracle ruling O15).
////
//// It is started once. If it dies, its supervisor ends the whole service: a second
//// one would know of no lease id.
////
//// It answers at once, whatever the board does, because it waits for nobody.

import gleam/erlang/process.{type Monitor, type Name, type Pid, type Subject}
import gleam/option.{type Option, None, Some}
import gleam/otp/actor.{type Next, type StartResult}
import gleam/result
import pachinko/board
import pachinko/board_process
import pachinko/gate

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
  /// The board cannot do what its specification says, such as make a lease id. A
  /// restart would not help (ruling O32).
  BoardDefect(defect: board.Defect)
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
  DefectFound(defect: board.Defect, reply: Subject(Nil))
  BeginDrain(reply: Subject(Nil))
  BeginStop(reply: Subject(Running))
  ProcessEnded(down: process.Down)
}

type State {
  State(
    phase: Phase,
    has_served: Bool,
    /// Whether a part has failed, and not all of them run again.
    is_broken: Bool,
    last_lease_id: Int,
    supervisor: Option(Part(Nil)),
    board: Option(Part(board_process.Inbox)),
    gate: Option(Part(gate.Address)),
    ticker: Option(Part(Nil)),
    on_failure: fn(Failure) -> Nil,
  )
}

type Phase {
  InService
  /// `/readyz` says that the service stops, and requests still reach the board.
  Draining
  Stopped
}

/// A process that runs, as far as the warden knows.
type Part(address) {
  Part(pid: Pid, monitor: Monitor, address: address)
}

/// A warden that is not started yet. Each has a name of its own.
pub fn new() -> Warden {
  Warden(name: process.new_name("pachinko_warden"))
}

/// `on_failure` runs in the warden. So it must return at once, and ask nothing of
/// this module. It can run more than once.
pub fn start(
  warden: Warden,
  on_failure on_failure: fn(Failure) -> Nil,
) -> StartResult(Nil) {
  actor.new_with_initialiser(1000, fn(messages) {
    let selector =
      process.new_selector()
      |> process.select(messages)
      |> process.select_monitors(ProcessEnded)
    State(
      phase: InService,
      has_served: False,
      is_broken: False,
      last_lease_id: 0,
      supervisor: None,
      board: None,
      gate: None,
      ticker: None,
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
/// no failure.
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
  process.send(process.named_subject(warden.name), question(reply))
  let answer =
    process.new_selector()
    |> process.select_map(reply, Ok)
    |> process.select_specific_monitor(monitor, fn(_down) { Error(Nil) })
    |> process.selector_receive_forever
  process.demonitor_process(monitor)
  answer
}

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

pub fn defect_found(warden warden: Warden, defect defect: board.Defect) -> Nil {
  tell(warden, DefectFound(defect:, reply: _))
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
      State(..state, supervisor: Some(watch(pid, Nil)))
      |> answer(reply:, with: Nil)
    // A part that starts takes the place of one that has ended.
    BoardStarted(pid:, inbox:, reply:) -> {
      let state = await_end(state, state.board)
      State(..state, board: Some(watch(pid, inbox)))
      |> answer(reply:, with: Nil)
    }
    GateStarted(address:, reply:) -> {
      let state = await_end(state, state.gate)
      State(..state, gate: Some(watch(address.pid, address)))
      |> answer(reply:, with: Nil)
    }
    TickerStarted(pid:, reply:) -> {
      let state = await_end(state, state.ticker)
      State(
        ..state,
        ticker: Some(watch(pid, Nil)),
        has_served: True,
        is_broken: False,
      )
      |> answer(reply:, with: Nil)
    }
    DefectFound(defect:, reply:) -> {
      log_error("the board cannot go on: " <> describe_defect(defect))
      let state = State(..state, phase: drain(state.phase))
      state.on_failure(BoardDefect(defect))
      answer(state:, reply:, with: Nil)
    }
    BeginDrain(reply:) ->
      State(..state, phase: drain(state.phase)) |> answer(reply:, with: Nil)
    BeginStop(reply:) ->
      State(..state, phase: Stopped)
      |> answer(reply:, with: find_running(state))
    ProcessEnded(down:) -> note_end(state, down)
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
    Draining, _ | Stopped, _ -> Error(Stopping)
  }
}

fn find_gate(state: State) -> Result(gate.Address, NotReady) {
  case state {
    State(
      phase: InService,
      board: Some(_),
      gate: Some(gate),
      ticker: Some(_),
      ..,
    )
    | State(
        phase: Draining,
        board: Some(_),
        gate: Some(gate),
        ticker: Some(_),
        ..,
      ) -> Ok(gate.address)
    State(phase: InService, has_served: False, ..) -> Error(Starting)
    State(phase: InService, has_served: True, ..) -> Error(Restarting)
    State(phase: Draining, ..) | State(phase: Stopped, ..) -> Error(Stopping)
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
    Stopped -> Stopped
  }
}

fn watch(pid: Pid, address: address) -> Part(address) {
  Part(pid:, monitor: process.monitor(pid), address:)
}

fn note_end(state: State, down: process.Down) -> State {
  let ended = fn(part: Option(Part(address))) -> Bool {
    case part {
      Some(part) -> part.monitor == down.monitor
      None -> False
    }
  }
  let State(supervisor:, board:, gate:, ticker:, ..) = state
  case ended(supervisor), ended(board), ended(gate), ended(ticker) {
    True, _, _, _ -> State(..state, supervisor: None) |> note_last_end(down)
    _, True, _, _ ->
      State(..state, board: None) |> note_failure(name: "the board", down:)
    _, _, True, _ ->
      State(..state, gate: None) |> note_failure(name: "the gate", down:)
    _, _, _, True ->
      State(..state, ticker: None) |> note_failure(name: "the ticker", down:)
    False, False, False, False -> state
  }
}

fn note_failure(
  state state: State,
  name name: String,
  down down: process.Down,
) -> State {
  case state.phase, failure(down.reason) {
    InService, Ok(cause) | Draining, Ok(cause) -> {
      log_error(name <> " failed: " <> cause)
      State(..state, is_broken: True)
    }
    Stopped, _ | _, Error(Nil) -> state
  }
}

/// The supervisor of the board has ended. It gives the same reason when it gives up
/// and when its own supervisor stops it. What tells them apart is whether a part had
/// failed. All parts ended before it.
fn note_last_end(state: State, down: process.Down) -> State {
  let state =
    state
    |> note_failure(name: "the supervisor of the board", down:)
    |> await_end(state.board)
    |> await_end(state.gate)
    |> await_end(state.ticker)
  case state.phase, state.is_broken {
    InService, True | Draining, True -> {
      log_error("the board does not start again, and the service stops")
      state.on_failure(RestartLimitReached)
    }
    _, _ -> Nil
  }
  State(..state, phase: Stopped)
}

/// Takes the news that a part has ended. The part has, but the news may not have
/// come yet.
fn await_end(state: State, part: Option(Part(address))) -> State {
  case part {
    Some(part) ->
      process.new_selector()
      |> process.select_specific_monitor(part.monitor, note_end(state, _))
      |> process.selector_receive_forever
    None -> state
  }
}

/// Without the pocket key, which a client chose.
fn describe_defect(defect: board.Defect) -> String {
  case defect {
    board.LeaseIdSourceFailed(..) -> "no lease id can be made"
    board.PocketRefused(..) -> "a pocket refused what the board promised it"
    board.PocketMissing(..) -> "a lease names a pocket that is not there"
  }
}

@external(erlang, "pachinko_owner_ffi", "failure")
fn failure(reason: process.ExitReason) -> Result(String, Nil)

@external(erlang, "pachinko_owner_ffi", "log_error")
fn log_error(message: String) -> Nil
