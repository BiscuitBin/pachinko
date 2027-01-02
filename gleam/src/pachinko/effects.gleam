//// The effects of the service: the clock, the random seed and the alarm. Only
//// this module asks the system for them, and everything else takes them as an
//// argument, so that a test can put its own in their place.

import gleam/bool
import gleam/erlang/process.{type Subject}
import gleam/int
import gleam/result

/// Made once, when the service starts. A restarted board gets the same ones, so
/// time does not step back and the lease ids go on from the same seed (Oracle
/// rulings O15 and O16).
pub type Effects {
  Effects(
    /// Milliseconds since the Unix epoch. It never goes back.
    now_ms: fn() -> Int,
    /// 64 random bits for the lease ids.
    seed: Int,
    /// Sends `Nil` to the subject after this many milliseconds, or after
    /// `longest_wait_ms` if that is less. What it gives back switches the alarm
    /// off: then no `Nil` comes any more. It is for the process that owns the
    /// subject, and only if that has not taken the `Nil` yet.
    set_alarm: fn(Subject(Nil), Int) -> fn() -> Nil,
  )
}

/// The longest time that Erlang's timers and supervisors take, 2^32 - 1 milliseconds
/// or about 49 days. The flags of the service accept more, but a wait ends here: a
/// request then times out, a tick comes and a stop kills the board, although the flag
/// names a later time.
pub const longest_wait_ms = 4_294_967_295

/// Why the service cannot start.
pub type StartError {
  WrongTimeWarpMode
  ClockBeforeEpoch
  NoRandomness
}

/// What the effects are made of.
pub type System {
  System(
    time_warp_mode: fn() -> TimeWarpMode,
    /// In milliseconds since the Unix epoch.
    wall_clock: fn() -> Int,
    /// In the native unit of the Erlang VM, from any origin.
    monotonic_clock: fn() -> Int,
    /// Gives this many bytes.
    random_bytes: fn(Int) -> Result(BitArray, Nil),
  )
}

pub type TimeWarpMode {
  NoTimeWarp
  SingleTimeWarp
  MultiTimeWarp
}

pub fn system() -> System {
  System(
    time_warp_mode: fn() { system_info(TimeWarpMode) },
    wall_clock: fn() { system_time(Millisecond) },
    monotonic_clock:,
    random_bytes:,
  )
}

/// Reads the wall clock once. From then on the time is that reading and the
/// monotonic time since (docs/decisions/0026-clock-model.md).
///
/// In any other mode than `multi_time_warp`, Erlang bends its monotonic clock
/// towards the wall clock (ruling O33).
pub fn start(system: System) -> Result(Effects, StartError) {
  use <- bool.guard(
    when: system.time_warp_mode() != MultiTimeWarp,
    return: Error(WrongTimeWarpMode),
  )
  let started_at = system.wall_clock()
  let origin = system.monotonic_clock()
  use <- bool.guard(when: started_at < 0, return: Error(ClockBeforeEpoch))
  use seed <- result.map(draw_seed(system))
  let now_ms = fn() {
    let elapsed = system.monotonic_clock() - origin
    started_at + convert_time_unit(elapsed, Native, Millisecond)
  }
  Effects(now_ms:, seed:, set_alarm:)
}

fn draw_seed(system: System) -> Result(Int, StartError) {
  case system.random_bytes(8) {
    Ok(<<seed:size(64)>>) -> Ok(seed)
    _ -> Error(NoRandomness)
  }
}

/// The cause that the service prints when it does not start.
pub fn start_error_message(error: StartError) -> String {
  case error {
    WrongTimeWarpMode ->
      "the Erlang VM does not run with +C multi_time_warp, which the clock needs"
    ClockBeforeEpoch -> "the system clock is before 1970"
    NoRandomness -> "the system gives no random bytes"
  }
}

fn set_alarm(subject: Subject(Nil), delay_ms: Int) -> fn() -> Nil {
  let timer =
    process.send_after(subject, int.min(delay_ms, longest_wait_ms), Nil)
  fn() {
    case process.cancel_timer(timer) {
      process.Cancelled(..) -> Nil
      // It went off, and its message is here or on its way.
      process.TimerNotFound -> process.receive_forever(subject)
    }
  }
}

/// The argument of `erlang:system_info`.
type SystemInfo {
  TimeWarpMode
}

type TimeUnit {
  Native
  Millisecond
}

@external(erlang, "erlang", "system_info")
fn system_info(item: SystemInfo) -> TimeWarpMode

@external(erlang, "os", "system_time")
fn system_time(unit: TimeUnit) -> Int

@external(erlang, "erlang", "monotonic_time")
fn monotonic_clock() -> Int

@external(erlang, "erlang", "convert_time_unit")
fn convert_time_unit(time: Int, from: TimeUnit, to: TimeUnit) -> Int

@external(erlang, "pachinko_owner_ffi", "random_bytes")
fn random_bytes(count: Int) -> Result(BitArray, Nil)
