//// A service whose effects are in the hands of a test: the test sets the clock,
//// lets each alarm go off, and holds the board inside a command. So no test has to
//// sleep until something has probably happened.

import gleam/erlang/process.{type Pid, type Subject}
import gleam/otp/actor
import gleam/otp/static_supervisor as supervisor
import gleam/otp/supervision
import pachinko/board.{type Board, type Command}
import pachinko/board_owner.{type Reply, type Service, type Settings, Settings}
import pachinko/board_process.{type Apply}
import pachinko/effects.{type Effects, Effects}
import pachinko/warden.{type Failure}

/// The time at which a bench starts.
pub const start_ms = 1_000_000

/// Tells the alarms of the ticker from those of requests.
pub const sweep_ms = 77

/// The deadline of each request that a test sends, which passes only when the test
/// lets the alarm go off or moves the clock.
pub const deadline_ms = 1_060_000

pub const seed = 0x0123456789abcdef

pub type Bench {
  Bench(
    service: Service,
    root: Pid,
    /// A child of the top-level supervisor, where the service has its listener.
    sibling: Pid,
    clock: Clock,
    /// The pauses of the ticker. The next one shows that a tick is done.
    sweeps: Subject(Alarm),
    /// The deadlines of requests. One shows that the request has been sent off.
    timeouts: Subject(Alarm),
    arrivals: Subject(Arrival),
    applied: Subject(Applied),
    failures: Subject(Failure),
  )
}

/// Starts a service on the real board. The board waits in each command that
/// `holds` names, until the test lets it go on.
pub fn start(holds holds: fn(Command) -> Bool) -> Bench {
  start_with(holds:, change: fn(settings) { settings })
}

/// The same with other settings.
pub fn start_with(
  holds holds: fn(Command) -> Bool,
  change change: fn(Settings) -> Settings,
) -> Bench {
  let clock = start_clock(start_ms)
  let sweeps = process.new_subject()
  let timeouts = process.new_subject()
  let arrivals = process.new_subject()
  let applied = process.new_subject()
  let failures = process.new_subject()
  let siblings = process.new_subject()
  let service =
    Settings(
      board: board.Config(
        lease_ttl_ms: 100,
        max_consecutive_expiries: 3,
        max_pull_batch: 10,
        discard_ttl_ms: 500,
        dead_letter_ttl_ms: 700,
      ),
      sweep_ms:,
      stop_within_ms: 5000,
      effects: fake_effects(clock:, sweeps:, timeouts:),
      on_failure: process.send(failures, _),
      apply: held_apply(holds:, arrivals:, applied:),
      on_tick: fn(_report) { Nil },
      restart_window_s: 60,
    )
    |> change
    |> board_owner.new
  let assert Ok(root) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.auto_shutdown(supervisor.AnySignificant)
    |> supervisor.add(board_owner.warden_child(service))
    |> supervisor.add(
      supervision.worker(fn() {
        let assert Ok(sibling) = actor.new(Nil) |> actor.start
        process.send(siblings, sibling.pid)
        Ok(sibling)
      }),
    )
    |> supervisor.add(board_owner.board_child(service))
    |> supervisor.start
  let assert Ok(sibling) = process.receive(siblings, within: 1000)
  Bench(
    service:,
    root: root.pid,
    sibling:,
    clock:,
    sweeps:,
    timeouts:,
    arrivals:,
    applied:,
    failures:,
  )
}

/// Ends the whole service. The tests of a module share one process, so it would
/// live on.
pub fn end(bench: Bench) -> Nil {
  process.unlink(bench.root)
  stop_supervisor(bench.root)
}

@external(erlang, "pachinko_owner_ffi", "stop_supervisor")
fn stop_supervisor(pid: Pid) -> Nil

// ----------------------------------------------------------------- clock ---

pub type Clock {
  Clock(now_ms: fn() -> Int, set: fn(Int) -> Nil)
}

type ClockMessage {
  Read(reply: Subject(Int))
  Set(now_ms: Int, reply: Subject(Nil))
}

/// A clock that stands still until it is set.
pub fn start_clock(now_ms: Int) -> Clock {
  let assert Ok(clock) =
    actor.new(now_ms)
    |> actor.on_message(fn(now_ms, message) {
      case message {
        Read(reply:) -> {
          process.send(reply, now_ms)
          actor.continue(now_ms)
        }
        Set(now_ms:, reply:) -> {
          process.send(reply, Nil)
          actor.continue(now_ms)
        }
      }
    })
    |> actor.start
  Clock(now_ms: fn() { process.call(clock.data, 1000, Read) }, set: fn(now_ms) {
    process.call(clock.data, 1000, Set(now_ms, _))
  })
}

// ---------------------------------------------------------------- alarms ---

/// An alarm that only the test lets go off.
pub type Alarm {
  Alarm(delay_ms: Int, ring: fn() -> Nil)
}

/// Effects whose alarms come to the test.
pub fn fake_effects(
  clock clock: Clock,
  sweeps sweeps: Subject(Alarm),
  timeouts timeouts: Subject(Alarm),
) -> Effects {
  Effects(now_ms: clock.now_ms, seed:, set_alarm: fn(subject, delay_ms) {
    let alarms = case delay_ms == sweep_ms {
      True -> sweeps
      False -> timeouts
    }
    process.send(
      alarms,
      Alarm(delay_ms:, ring: fn() { process.send(subject, Nil) }),
    )
    fn() { Nil }
  })
}

pub fn next_alarm(alarms: Subject(Alarm)) -> Alarm {
  let assert Ok(alarm) = process.receive(alarms, within: 1000)
  alarm
}

/// Lets one tick happen, and returns when the board is done with it.
pub fn tick(bench: Bench) -> Nil {
  next_alarm(bench.sweeps).ring()
  let next = next_alarm(bench.sweeps)
  // Put back for the next call.
  process.send(bench.sweeps, next)
}

// ----------------------------------------------------------------- board ---

/// The board waits inside this command.
pub type Arrival {
  Arrival(board: Pid, command: Command, verdict: Subject(Verdict))
}

pub type Verdict {
  Proceed
  Crash
}

/// A command that the board has applied, and its answer.
pub type Applied {
  Applied(command: Command, answer: board.Answer)
}

/// The real board, held in the commands that `holds` names.
pub fn held_apply(
  holds holds: fn(Command) -> Bool,
  arrivals arrivals: Subject(Arrival),
  applied applied: Subject(Applied),
) -> Apply {
  fn(board: Board, command: Command, now_ms: Int, seed: Int) {
    case holds(command) {
      True -> wait_for_verdict(command, arrivals)
      False -> Nil
    }
    let #(board, answer) = board.apply(board:, command:, now_ms:, seed:)
    process.send(applied, Applied(command:, answer:))
    #(board, answer)
  }
}

fn wait_for_verdict(command: Command, arrivals: Subject(Arrival)) -> Nil {
  let verdict = process.new_subject()
  process.send(arrivals, Arrival(board: process.self(), command:, verdict:))
  case process.receive_forever(verdict) {
    Proceed -> Nil
    // nolint: avoid_panic -- the crash under test
    Crash -> panic as "a crash on purpose"
  }
}

pub fn next_arrival(bench: Bench) -> Arrival {
  let assert Ok(arrival) = process.receive(bench.arrivals, within: 1000)
  arrival
}

pub fn let_go(arrival: Arrival) -> Nil {
  process.send(arrival.verdict, Proceed)
}

// --------------------------------------------------------------- callers ---

/// A process that waits for the reply to one request.
pub type Caller {
  Caller(pid: Pid, reply: Subject(Reply), alarm: Alarm)
}

/// Sends a command from a process of its own. When this returns, the gate has the
/// command in its inbox.
pub fn send(bench bench: Bench, command command: Command) -> Caller {
  let assert Ok(handle) = board_owner.handle(bench.service)
  let reply = process.new_subject()
  let pid =
    process.spawn_unlinked(fn() {
      process.send(reply, board_owner.run(handle:, command:, deadline_ms:))
    })
  Caller(pid:, reply:, alarm: next_alarm(bench.timeouts))
}

pub fn reply_of(caller: Caller) -> Reply {
  let assert Ok(reply) = process.receive(caller.reply, within: 1000)
  reply
}

/// Sends a command and waits for the reply.
pub fn run(bench bench: Bench, command command: Command) -> Reply {
  send(bench:, command:) |> reply_of
}
