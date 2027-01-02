//// The owner of the board, as the rest of the service sees it. Everything that
//// reaches the board goes through this module. `NotReady` and `Failure` are types
//// of `pachinko/warden`.
////
//// ```text
//// top-level supervisor: one_for_one, ends when the warden ends
//// |- warden            readiness and the last lease id
//// |- HTTP listener
//// `- board supervisor: rest_for_one, gives up at the fourth failure in 60 seconds
////    |- board          the board itself (`board_process`)
////    |- gate           the waiting line in front of it
////    `- ticker         sends the ticks
//// ```
////
//// A board that fails starts again empty, with a new gate and a new ticker. A gate
//// that fails leaves the board as it is.

import gleam/erlang/process.{type Pid}
import gleam/int
import gleam/option.{type Option, None, Some}
import gleam/otp/actor.{type StartResult}
import gleam/otp/static_supervisor as supervisor
import gleam/otp/supervision.{type ChildSpecification}
import gleam/result
import pachinko/board.{type Board, type Command, type LeaseView}
import pachinko/board_process.{type Work, Applied}
import pachinko/config.{type Config}
import pachinko/effects.{type Effects}
import pachinko/gate
import pachinko/ticker
import pachinko/warden.{type Failure, type NotReady, type Warden}

// --------------------------------------------------------------- service ---

pub type Settings {
  Settings(
    board: board.Config,
    sweep_ms: Int,
    /// How long `stop` waits for the board to finish what it is doing.
    stop_within_ms: Int,
    effects: Effects,
    /// Runs when the service has to end with an error. It must return at once and
    /// ask nothing of this module, so let it send a message. It can run more than
    /// once.
    on_failure: fn(Failure) -> Nil,
    /// `board.apply`, or what a test puts around it.
    apply: board_process.Apply,
    /// Runs in the process of the board after each tick, when its change holds.
    on_tick: fn(board.TickReport) -> Nil,
    /// How long a failure of the board counts towards giving up.
    restart_window_s: Int,
  )
}

/// One service. It runs once the two children below run.
pub opaque type Service {
  Service(settings: Settings, warden: Warden)
}

pub fn settings(
  config config: Config,
  effects effects: Effects,
  on_failure on_failure: fn(Failure) -> Nil,
) -> Settings {
  Settings(
    board: board.Config(
      lease_ttl_ms: config.lease_ttl_ms,
      max_consecutive_expiries: config.max_consecutive_expiries,
      max_pull_batch: config.max_pull_batch,
      discard_ttl_ms: config.discard_ttl_ms,
      dead_letter_ttl_ms: config.dead_letter_ttl_ms,
    ),
    sweep_ms: config.sweep_ms,
    // docs/reference/configuration.md: with a grace of 0, the second of the two
    // waits is 1 second.
    stop_within_ms: case config.shutdown_grace_ms {
      0 -> 1000
      grace -> grace
    },
    effects:,
    on_failure:,
    apply: fn(board: Board, command: Command, now_ms: Int, seed: Int) {
      board.apply(board:, command:, now_ms:, seed:)
    },
    on_tick: fn(_report) { Nil },
    restart_window_s: 60,
  )
}

pub fn new(settings: Settings) -> Service {
  Service(settings:, warden: warden.new())
}

/// The first child of the top-level supervisor. That one needs
/// `auto_shutdown(AnySignificant)`, so that the service ends with the warden.
pub fn warden_child(service: Service) -> ChildSpecification(Nil) {
  supervision.worker(fn() {
    warden.start(service.warden, on_failure: service.settings.on_failure)
  })
  |> supervision.restart(supervision.Temporary)
  |> supervision.significant(True)
}

/// The last child of the top-level supervisor. When it gives up, its siblings live
/// on, so that requests can finish and the listener can stop in order.
pub fn board_child(service: Service) -> ChildSpecification(Nil) {
  supervision.supervisor(fn() {
    use started <- result.map(start_board_supervisor(service))
    warden.supervisor_started(warden: service.warden, pid: started.pid)
    actor.Started(pid: started.pid, data: Nil)
  })
  |> supervision.restart(supervision.Temporary)
}

fn start_board_supervisor(
  service: Service,
) -> StartResult(supervisor.Supervisor) {
  let board =
    supervision.worker(fn() { start_board(service) })
    |> supervision.timeout(ms: int.min(
      service.settings.stop_within_ms,
      effects.longest_wait_ms,
    ))
  supervisor.new(supervisor.RestForOne)
  |> supervisor.restart_tolerance(
    intensity: 3,
    period: service.settings.restart_window_s,
  )
  |> supervisor.add(board)
  |> supervisor.add(supervision.worker(fn() { start_gate(service) }))
  |> supervisor.add(supervision.worker(fn() { start_ticker(service) }))
  |> supervisor.start
}

fn start_board(service: Service) -> StartResult(Nil) {
  let Service(settings:, warden:) = service
  use started <- result.map(
    board_process.start(board_process.Setup(
      config: settings.board,
      effects: settings.effects,
      apply: settings.apply,
      last_lease_id: warden.last_lease_id(warden),
      save_last_lease_id: warden.save_last_lease_id(warden:, last_lease_id: _),
      on_no_lease_id: warden.no_lease_id(warden:, cause: _),
      on_tick: settings.on_tick,
    )),
  )
  warden.board_started(warden:, pid: started.pid, inbox: started.data)
  actor.Started(pid: started.pid, data: Nil)
}

fn start_gate(service: Service) -> StartResult(Nil) {
  let Service(settings:, warden:) = service
  use inbox <- with_board(warden)
  use started <- result.map(gate.start(
    board: inbox,
    now_ms: settings.effects.now_ms,
  ))
  warden.gate_started(warden:, address: started.data)
  actor.Started(pid: started.pid, data: Nil)
}

fn start_ticker(service: Service) -> StartResult(Nil) {
  let Service(settings:, warden:) = service
  use inbox <- with_board(warden)
  use started <- result.map(ticker.start(
    ticks: inbox.ticks,
    sweep_ms: settings.sweep_ms,
    effects: settings.effects,
  ))
  warden.ticker_started(warden:, pid: started.pid)
  started
}

fn with_board(
  warden: Warden,
  start: fn(board_process.Inbox) -> StartResult(Nil),
) -> StartResult(Nil) {
  case warden.board(warden) {
    Some(inbox) -> start(inbox)
    None -> Error(actor.InitFailed("the board has just failed"))
  }
}

// -------------------------------------------------------------- requests ---

/// The way to the board that runs now. It ends with that board: a request that
/// uses it later gets `NotReady`, and never reaches another board. So read it once
/// for each request, and do not try again with a new one.
pub opaque type Handle {
  Handle(service: Service, gate: gate.Address)
}

pub type Reply {
  /// What the board says. `board.Refused` is a refusal. `board.Failed` comes only
  /// for a pull that got no lease id. Then the service stops, and the client gets no
  /// reply (ruling O32). At another defect the board fails.
  Answered(answer: board.Answer)
  LeaseRead(lease: Option(LeaseView))
  /// The deadline passed while the request waited. It was not applied.
  TimedOutUnsent
  /// The deadline passed when the board had the request. It may be applied. A pull
  /// that the board had not begun is left out.
  TimedOutPerhapsApplied
  /// The request was not applied.
  NotReady(reason: NotReady)
  /// The board had the request, and then the board or the gate failed, or `stop`
  /// ended them. Nobody knows whether the request was applied.
  BoardFailed
}

/// For `GET /readyz`. Answers at once, however long the line is.
pub fn readiness(service: Service) -> Result(Nil, NotReady) {
  warden.readiness(service.warden)
}

/// Gives a handle also while the service drains, when `readiness` already says
/// `Stopping`.
pub fn handle(service: Service) -> Result(Handle, NotReady) {
  use gate <- result.map(warden.gate(service.warden))
  Handle(service:, gate:)
}

/// The time that deadlines are measured in.
pub fn now_ms(service: Service) -> Int {
  service.settings.effects.now_ms()
}

/// Has the board apply a command, and waits for the answer, but not past the
/// deadline.
///
/// The death of the calling process withdraws the request while it waits, and a
/// pull also until the board begins with it. So a request whose client has gone is
/// withdrawn by ending the process that called this.
pub fn run(
  handle handle: Handle,
  command command: Command,
  deadline_ms deadline_ms: Int,
) -> Reply {
  ask(handle:, work: board_process.Apply(command), deadline_ms:)
}

/// Reads the lease that a consumer holds. It waits in the same line as a command,
/// and changes nothing.
pub fn read_lease(
  handle handle: Handle,
  consumer consumer: String,
  deadline_ms deadline_ms: Int,
) -> Reply {
  ask(handle:, work: board_process.ReadLease(consumer), deadline_ms:)
}

fn ask(
  handle handle: Handle,
  work work: Work,
  deadline_ms deadline_ms: Int,
) -> Reply {
  let Handle(service:, gate:) = handle
  let effects = service.settings.effects
  case gate.ask(gate:, work:, deadline_ms:, effects:) {
    gate.Answered(Applied(answer:)) -> Answered(answer:)
    gate.Answered(board_process.LeaseRead(lease:)) -> LeaseRead(lease:)
    gate.TimedOut(sent: False) -> TimedOutUnsent
    gate.TimedOut(sent: True) -> TimedOutPerhapsApplied
    gate.GateEnded(sent: True) -> BoardFailed
    gate.GateEnded(sent: False) ->
      case warden.readiness(service.warden) {
        Error(warden.Stopping) -> NotReady(warden.Stopping)
        _ -> NotReady(warden.Restarting)
      }
  }
}

// ------------------------------------------------------------------ stop ---

/// Whether a process ended by itself when it was asked to stop, or had to be
/// killed (ruling O4).
pub type StopReport {
  StopReport(board: Ending, gate: Ending, ticker: Ending)
}

pub type Ending {
  EndedByItself
  Killed
}

/// The first step of a stop: `readiness` says `Stopping`, and requests still reach
/// the board.
pub fn begin_drain(service: Service) -> Nil {
  warden.begin_drain(service.warden)
}

/// The second step: stops the ticker, the gate and the board, and returns when they
/// have ended. The board may finish what it is doing within
/// `Settings.stop_within_ms`, and is killed after that. A request that still waits
/// gets `NotReady(Stopping)`.
pub fn stop(service: Service) -> StopReport {
  let deadline_ms = now_ms(service) + service.settings.stop_within_ms
  let running = warden.begin_stop(service.warden)
  let watch = option.map(_, fn(pid) { #(pid, process.monitor(pid)) })
  let board = watch(running.board)
  let gate = watch(running.gate)
  let ticker = watch(running.ticker)
  option.map(running.supervisor, stop_supervisor)
  // The supervisor has ended, and its children before it. But if something killed
  // it, a board that is in a command still goes on.
  let wait_for_end = option.map(_, fn(part: #(Pid, process.Monitor)) {
    let within_ms = int.max(0, deadline_ms - now_ms(service))
    wait_or_kill(pid: part.0, monitor: part.1, within_ms:)
  })
  StopReport(
    board: wait_for_end(board) |> option.unwrap(EndedByItself),
    gate: wait_for_end(gate) |> option.unwrap(EndedByItself),
    ticker: wait_for_end(ticker) |> option.unwrap(EndedByItself),
  )
}

fn wait_or_kill(
  pid pid: Pid,
  monitor monitor: process.Monitor,
  within_ms within_ms: Int,
) -> Ending {
  let end =
    process.new_selector()
    |> process.select_specific_monitor(monitor, fn(down) { down.reason })
  let within = int.min(within_ms, effects.longest_wait_ms)
  let reason = case process.selector_receive(end, within:) {
    Ok(reason) -> reason
    Error(Nil) -> {
      process.kill(pid)
      // If it had ended already, this is still the reason of that.
      process.selector_receive_forever(end)
    }
  }
  case reason {
    process.Killed -> Killed
    process.Normal | process.Abnormal(..) -> EndedByItself
  }
}

@external(erlang, "pachinko_owner_ffi", "stop_supervisor")
fn stop_supervisor(pid: Pid) -> Nil
