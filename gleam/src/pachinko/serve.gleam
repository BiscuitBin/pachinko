//// `pachinko serve` from its start to its exit status.
//// docs/reference/configuration.md, "Service flags", and docs/reference/http-api.md,
//// "Shutdown". "O" numbers are rulings of the Oracle.
////
//// The process that calls `run` starts the supervisor of `pachinko/board_owner`, and
//// then waits for a reason to stop. It counts the requests in progress meanwhile, so
//// that it knows when none is left.

import gleam/dict.{type Dict}
import gleam/erlang/process.{type Monitor, type Pid, type Selector, type Subject}
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/otp/actor.{type StartResult}
import gleam/otp/static_supervisor.{type Supervisor} as supervisor
import gleam/otp/supervision.{ChildSpecification}
import gleam/result
import pachinko/board
import pachinko/board_owner.{
  type Service, type Settings, EndedByItself, Settings, StopReport,
}
import pachinko/config.{
  type Config, type ListenAddress, type LogLevel, Ipv4Address, Ipv6Address,
}
import pachinko/effects.{type System}
import pachinko/http
import pachinko/listener.{
  type Activity, type Answer, type ListenError, type Listening, type Request,
  HangUp, ListenError, Listening, Reply, RequestBegan, RequestEnded,
}
import pachinko/log
import pachinko/warden

/// What the service is connected to. A test takes the place of the program here.
pub type Host {
  Host(
    system: System,
    /// Gets a function that asks the service to stop, and returns at once.
    on_stop_signal: fn(fn() -> Nil) -> Nil,
    /// Runs once the address is bound, with the level of the log and the address.
    on_listening: fn(LogLevel, String) -> Nil,
    change: fn(Settings) -> Settings,
  )
}

pub type Outcome {
  HelpWanted
  /// The message is for standard error.
  NotStarted(message: String)
  Stopped(status: Int)
}

type Event {
  StopWanted
  /// The warden has logged why.
  ServiceFailed
  ListenerStarted(started: Result(Listening, ListenError))
  RequestChanged(activity: Activity)
  ProcessEnded(down: process.Down)
  LinkedEnded(pid: Pid)
  GraceOver
}

type State {
  State(
    service: Service,
    supervisor: Pid,
    /// The supervisor of the board, until its end has been noted.
    board_supervisor: Option(Monitor),
    listening: Listening,
    shutdown_grace_ms: Int,
    events: Subject(Event),
    selector: Selector(Event),
    /// The requests in progress, by their connection.
    busy: Dict(Pid, InProgress),
    /// By a failure that has been logged.
    has_failed: Bool,
    has_given_up: Bool,
  )
}

type InProgress {
  InProgress(monitor: Monitor, method: String, path: String)
}

// ----------------------------------------------------------------- start ---

/// Serves until the service has stopped. The arguments are those after the name of
/// the program. The calling process must do nothing else, before or after.
pub fn run(arguments arguments: List(String), host host: Host) -> Outcome {
  case config.parse(arguments) {
    Ok(config.Help) -> HelpWanted
    Error(failure) -> NotStarted(config.failure_message(failure))
    Ok(config.Serve(config)) ->
      case start(config, host) {
        Ok(state) -> Stopped(status: serve(state))
        Error(not_started) -> not_started
      }
  }
}

fn start(config: Config, host: Host) -> Result(State, Outcome) {
  use effects <- result.try(
    effects.start(host.system)
    |> result.try_recover(fn(error) { fail(effects.start_error_message(error)) }),
  )
  let events = process.new_subject()
  let listener_starts = process.new_subject()
  let board_starts = process.new_subject()
  let stops = new_atomics(size: 1, options: [])
  host.on_stop_signal(fn() {
    add_atomic(stops, index: 1, increment: 1)
    process.send(events, StopWanted)
  })
  let service =
    board_owner.settings(config:, effects:, on_failure: fn(_failure) {
      process.send(events, ServiceFailed)
    })
    |> fn(settings) { Settings(..settings, on_tick: log_tick) }
    |> host.change
    |> board_owner.new
  let on_listener_start = fn(started) {
    process.send(listener_starts, started)
    case started, board_owner.readiness(service) {
      Ok(Listening(port:, ..)), Error(warden.Starting) ->
        host.on_listening(config.log_level, show(config.listen, port))
      // It failed during a stop, and starts again.
      Ok(listening), Error(warden.Stopping) ->
        listener.refuse_connections(listening)
      _, _ -> Nil
    }
  }
  // The end of the supervisor is an event, and not the end of this process.
  process.trap_exits(True)
  let started =
    start_supervisor(
      config:,
      service:,
      on_listener_start:,
      start_board: fn(start) {
        // A service that has to stop must not say that it is ready.
        case get_atomic(stops, index: 1) {
          0 -> Nil
          _ -> board_owner.begin_drain(service)
        }
        use started <- result.map(start())
        process.send(board_starts, started.pid)
        started
      },
      on_activity: fn(activity) {
        process.send(events, RequestChanged(activity))
        log_begin(activity)
      },
    )
  let listening = process.receive(listener_starts, within: 0)
  case started, listening, process.receive(board_starts, within: 0) {
    Ok(supervisor), Ok(Ok(listening)), Ok(board_supervisor) ->
      Ok(State(
        service:,
        supervisor: supervisor.pid,
        board_supervisor: Some(process.monitor(board_supervisor)),
        listening:,
        shutdown_grace_ms: config.shutdown_grace_ms,
        events:,
        selector: select_events(events, listener_starts),
        busy: dict.new(),
        has_failed: False,
        has_given_up: False,
      ))
    _, Ok(Error(error)), _ -> fail(explain(error, config.listen))
    _, _, _ -> fail("the board does not start")
  }
}

fn fail(cause: String) -> Result(a, Outcome) {
  Error(NotStarted("pachinko: " <> cause))
}

fn start_supervisor(
  config config: Config,
  service service: Service,
  on_listener_start on_start: fn(Result(Listening, ListenError)) -> Nil,
  start_board start_board: fn(fn() -> StartResult(Nil)) -> StartResult(Nil),
  on_activity on_activity: fn(Activity) -> Nil,
) -> StartResult(Supervisor) {
  let board = board_owner.board_child(service)
  supervisor.new(supervisor.OneForOne)
  |> supervisor.auto_shutdown(supervisor.AnySignificant)
  |> supervisor.add(board_owner.warden_child(service))
  |> supervisor.add(
    listener.supervised(
      host: config.listen.host,
      port: config.listen.port,
      on_start:,
      on_activity:,
      handle: answer(request: _, service:, config:),
    ),
  )
  |> supervisor.add(
    ChildSpecification(..board, start: fn() { start_board(board.start) }),
  )
  |> supervisor.start
}

fn select_events(
  events: Subject(Event),
  listener_starts: Subject(Result(Listening, ListenError)),
) -> Selector(Event) {
  process.new_selector()
  |> process.select(events)
  |> process.select_map(listener_starts, ListenerStarted)
  |> process.select_monitors(ProcessEnded)
  |> process.select_trapped_exits(fn(exit) { LinkedEnded(exit.pid) })
}

fn show(address: ListenAddress, port: Int) -> String {
  case address {
    Ipv4Address(host:, ..) -> host
    Ipv6Address(host:, ..) -> "[" <> host <> "]"
  }
  <> ":"
  <> int.to_string(port)
}

fn explain(error: ListenError, address: ListenAddress) -> String {
  let cause = case error.cause {
    "eaddrinuse" -> "the address is in use"
    "eaddrnotavail" -> "this machine does not have the address"
    "eacces" -> "this user may not use the port"
    cause -> cause
  }
  "cannot listen on " <> show(address, address.port) <> ": " <> cause
}

// ------------------------------------------------------------------- log ---

fn answer(
  request request: Request,
  service service: Service,
  config config: Config,
) -> Answer {
  let began_ms = board_owner.now_ms(service)
  let answer = http.handle(request:, service:, config:)
  log.debug(fn() {
    let result = case answer {
      Reply(response:) -> int.to_string(response.status)
      HangUp -> "no reply"
    }
    let took_ms = board_owner.now_ms(service) - began_ms
    describe(request.method, request.path)
    <> ": "
    <> result
    <> " after "
    <> int.to_string(took_ms)
    <> " ms"
  })
  answer
}

/// A client can leave before its request has an answer, and then no other line
/// names the request.
fn log_begin(activity: Activity) -> Nil {
  case activity {
    RequestBegan(method:, path:, ..) ->
      log.debug(fn() { describe(method, path) <> ": begins" })
    RequestEnded(..) -> Nil
  }
}

fn describe(method: String, path: String) -> String {
  log.quote(method) <> " " <> log.quote(path)
}

fn log_tick(report: board.TickReport) -> Nil {
  log.trace(fn() { describe_tick(report) })
}

fn describe_tick(report: board.TickReport) -> String {
  let board.TickReport(lapsed:, discards:, dead_letters:) = report
  "tick: "
  <> int.to_string(list.length(lapsed))
  <> " leases lapsed, "
  <> int.to_string(discards)
  <> " discards and "
  <> int.to_string(dead_letters)
  <> " dead letters decayed"
}

// ------------------------------------------------------------------ stop ---

/// Waits for a reason to stop, stops, and gives the exit status.
fn serve(state: State) -> Int {
  case process.selector_receive_forever(state.selector) {
    StopWanted -> {
      log.info("a signal asks the service to stop")
      stop(state)
    }
    ServiceFailed -> stop(State(..state, has_failed: True))
    LinkedEnded(pid:) if pid == state.supervisor -> {
      log.error("the top-level supervisor has ended, and the service with it")
      config.failure_exit_status
    }
    ListenerStarted(started:) as event -> {
      log.warn(case started {
        Ok(Listening(port:, ..)) ->
          "the listener failed, and listens again on port "
          <> int.to_string(port)
        Error(ListenError(cause:)) ->
          "the listener failed, and does not start again: " <> cause
      })
      serve(note(state, event))
    }
    event -> serve(note(state, event))
  }
}

fn note(state: State, event: Event) -> State {
  case event {
    RequestChanged(RequestBegan(connection:, method:, path:)) -> {
      let monitor = process.monitor(connection)
      let request = InProgress(monitor:, method:, path:)
      State(..state, busy: dict.insert(state.busy, connection, request))
    }
    RequestChanged(RequestEnded(connection:)) -> {
      case dict.get(state.busy, connection) {
        Ok(request) -> process.demonitor_process(request.monitor)
        Error(Nil) -> Nil
      }
      State(..state, busy: dict.delete(state.busy, connection))
    }
    ProcessEnded(process.ProcessDown(monitor:, reason:, ..))
      if Some(monitor) == state.board_supervisor
    -> {
      // It ends with `normal` only if it is asked to. Otherwise it gave up (O6).
      let has_given_up = reason != process.Normal
      State(..state, board_supervisor: None, has_given_up:)
    }
    ProcessEnded(process.ProcessDown(pid:, ..)) ->
      State(..state, busy: dict.delete(state.busy, pid))
    ListenerStarted(Ok(listening)) -> State(..state, listening:)
    ServiceFailed -> State(..state, has_failed: True)
    LinkedEnded(pid:) if pid == state.supervisor ->
      State(..state, has_failed: True)
    // A second signal changes nothing (O41).
    StopWanted | GraceOver -> state
    ProcessEnded(process.PortDown(..)) -> state
    ListenerStarted(Error(_)) | LinkedEnded(..) -> state
  }
}

/// The two waits of docs/reference/http-api/shutdown.svg. Cutting a request is no
/// failure, and killing a part of the service is one (O4).
fn stop(state: State) -> Int {
  board_owner.begin_drain(state.service)
  listener.refuse_connections(state.listening)
  // The longest time that an Erlang timer takes everywhere, 49 days.
  let grace_ms = int.min(state.shutdown_grace_ms, 0xffffffff)
  let deadline_ms = board_owner.now_ms(state.service) + grace_ms
  process.send_after(state.events, grace_ms, GraceOver)
  let state = finish_requests(state)
  cut_requests(state.busy)
  let was_enough =
    listener.close(
      listening: state.listening,
      supervisor: state.supervisor,
      within_ms: int.max(0, deadline_ms - board_owner.now_ms(state.service)),
    )
  case was_enough {
    True -> Nil
    False -> log.warn("the time to finish is over, and replies were cut")
  }

  let report = board_owner.stop(state.service)
  let was_killed =
    report
    != StopReport(
      board: EndedByItself,
      gate: EndedByItself,
      ticker: EndedByItself,
    )
  case was_killed {
    True -> log.error("the service did not stop in time and was killed")
    False -> Nil
  }
  // The board can have failed until `board_owner.stop` began. Whoever stops it then
  // logs no failure.
  let State(has_failed:, has_given_up:, ..) = note_rest(state)
  case has_given_up && !has_failed {
    True -> log.error("the board had failed too often when the service stopped")
    False -> Nil
  }
  stop_supervisor(state.supervisor)
  log.info("the service has stopped")
  case has_failed || has_given_up || was_killed {
    True -> config.failure_exit_status
    False -> 0
  }
}

/// Returns when no request is in progress, or when the time is over.
fn finish_requests(state: State) -> State {
  let event = case dict.is_empty(state.busy) {
    // What is in the inbox can be the begin of a request.
    True -> process.selector_receive(state.selector, within: 0)
    False -> Ok(process.selector_receive_forever(state.selector))
  }
  case event {
    Error(Nil) | Ok(GraceOver) -> state
    Ok(event) -> {
      case event {
        // It had started before the stop began, and nobody had looked yet.
        ListenerStarted(Ok(listening)) -> listener.refuse_connections(listening)
        _ -> Nil
      }
      finish_requests(note(state, event))
    }
  }
}

fn cut_requests(busy: Dict(Pid, InProgress)) -> Nil {
  case dict.size(busy) {
    0 -> Nil
    count ->
      log.warn(
        "the time to finish is over, and requests were cut: "
        <> int.to_string(count),
      )
  }
  use connection, request <- dict.each(busy)
  process.kill(connection)
  log.debug(fn() { describe(request.method, request.path) <> ": cut" })
}

/// Notes what has happened until the end of the board's supervisor, and what else is
/// in the inbox.
fn note_rest(state: State) -> State {
  let event = case state.board_supervisor {
    Some(_) -> Ok(process.selector_receive_forever(state.selector))
    None -> process.selector_receive(state.selector, within: 0)
  }
  case event {
    Ok(event) -> note_rest(note(state, event))
    Error(Nil) -> state
  }
}

/// Numbers that processes share.
type Atomics

@external(erlang, "atomics", "new")
fn new_atomics(size size: Int, options options: List(Nil)) -> Atomics

@external(erlang, "atomics", "add")
fn add_atomic(
  atomics: Atomics,
  index index: Int,
  increment increment: Int,
) -> Nil

@external(erlang, "atomics", "get")
fn get_atomic(atomics: Atomics, index index: Int) -> Int

@external(erlang, "pachinko_owner_ffi", "stop_supervisor")
fn stop_supervisor(pid: Pid) -> Nil
