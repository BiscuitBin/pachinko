//// The owner of the board. "O" numbers are rulings of the Oracle. Names in
//// capitals are those of docs/specs/pachinko.allium. What the board itself does is
//// tested in `board_test`.
////
//// Tests of the gate alone play the board themselves, and tests of the board
//// process send to it directly, so that each side of the hand-over can be held
//// still. The others use a whole service from `support/bench`.

import gleam/erlang/process.{type Pid, type Subject}
import gleam/erlang/reference.{type Reference}
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/otp/static_supervisor as supervisor
import gleam/otp/supervision
import gleam/string
import pachinko
import pachinko/board.{
  type Command, type TickReport, Ack, Batch, Created, Failed,
  LeaseIdSourceFailed, LeaseNotActive, LeaseView, Marked, Nack,
  NoPocketAvailable, PocketMissing, PocketRefused, Publish, Published, Pull,
  Refused, Release, Renew, Row, Stale, Tick, TickReport, Ticked,
}
import pachinko/board_owner.{
  type Handle, Answered, BoardFailed, EndedByItself, LeaseRead, NotReady,
  Settings, StopReport, TimedOutPerhapsApplied, TimedOutUnsent,
}
import pachinko/board_process.{type Inbox, Inbox}
import pachinko/config
import pachinko/effects.{
  type System, ClockBeforeEpoch, Effects, MultiTimeWarp, NoRandomness,
  NoTimeWarp, SingleTimeWarp, System, WrongTimeWarpMode,
}
import pachinko/gate.{type Address, GateEnded, TimedOut}
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{type Payload, Payload, TraceContext}
import pachinko/pocket.{BatchRecord, Unsettled}
import pachinko/record_name.{type RecordName, RecordName}
import pachinko/support/bench.{type Bench, Applied, Crash}
import pachinko/warden.{
  NoLeaseId, RestartLimitReached, Restarting, Running, Starting, Stopping,
}

const name = RecordName(pocket_key: "p", record_key: "r")

fn payload() -> Payload {
  Payload(
    bytes: <<"secret":utf8>>,
    trace_context: Some(TraceContext(
      traceparent: "parent-mark",
      tracestate: Some("state-mark"),
    )),
  )
}

fn publish(name: RecordName, rank rank: Int) -> Command {
  Publish(row: Row(name:, rank:, payload: payload()))
}

/// A command that changes nothing. The number tells one from another.
fn marker(number: Int) -> Command {
  let assert Ok(lease_id) = lease_id.from_int(number)
  Release(consumer: "marker", lease_id:)
}

const marker_reply = Answered(Refused(LeaseNotActive))

/// The markers up to 9 hold the board.
fn holds_low_markers(command: Command) -> Bool {
  case command {
    Release(consumer: "marker", lease_id:) -> lease_id.to_int(lease_id) < 10
    _ -> False
  }
}

fn start() -> Bench {
  bench.start(holds: holds_low_markers)
}

fn pull(bench: Bench, consumer: String) -> LeaseId {
  let assert Answered(Batch(lease_id:, ..)) =
    bench.run(bench:, command: Pull(consumer:, limit: 10))
  lease_id
}

/// Waits until requests reach another gate than the one of `old`.
fn wait_for_restart(bench: Bench, old: Handle) -> Handle {
  wait_until(fn() {
    case board_owner.handle(bench.service) {
      Ok(new) if new != old -> Ok(new)
      _ -> Error(Nil)
    }
  })
}

/// Asks again and again for at most 2 seconds.
fn wait_until(question: fn() -> Result(a, Nil)) -> a {
  ask_again(question, tries: 2000)
}

fn ask_again(question: fn() -> Result(a, Nil), tries tries: Int) -> a {
  case question() {
    Ok(answer) -> answer
    Error(Nil) -> {
      assert tries > 0
      process.sleep(1)
      ask_again(question, tries: tries - 1)
    }
  }
}

fn kill_and_wait(pid: Pid) -> Nil {
  let monitor = process.monitor(pid)
  process.kill(pid)
  wait_for_end(monitor)
}

fn wait_for_end(monitor: process.Monitor) -> Nil {
  let assert Ok(Nil) =
    process.new_selector()
    |> process.select_specific_monitor(monitor, fn(_down) { Nil })
    |> process.selector_receive(within: 2000)
  Nil
}

type Part {
  Board
  Gate
  Ticker
}

fn pid_of(bench: Bench, part: Part) -> Pid {
  let assert [_warden, _sibling, supervisor] = children(bench.root)
  let assert [board, gate, ticker] = children(supervisor)
  case part {
    Board -> board
    Gate -> gate
    Ticker -> ticker
  }
}

@external(erlang, "pachinko_owner_test_ffi", "children")
fn children(supervisor: Pid) -> List(Pid)

@external(erlang, "pachinko_owner_test_ffi", "capture_logs")
fn capture_logs(run: fn() -> Nil) -> List(#(String, String))

/// Leaves out what OTP logs.
fn own(logs: List(#(String, String))) -> List(#(String, String)) {
  list.filter(logs, fn(log) { !string.starts_with(log.1, "report") })
}

// ============================================================ hand-over ===
//
// The table in the comment of `pachinko/gate`, row by row. The test is the board.

type GateBench {
  GateBench(
    gate: Address,
    board: Inbox,
    clock: bench.Clock,
    alarms: Subject(bench.Alarm),
  )
}

type GateCaller {
  GateCaller(pid: Pid, ending: Subject(gate.Ending), alarm: bench.Alarm)
}

fn start_gate() -> GateBench {
  let clock = bench.start_clock(bench.start_ms)
  let board =
    Inbox(
      requests: process.new_subject(),
      ticks: process.new_subject(),
      withdrawals: process.new_subject(),
    )
  let assert Ok(started) = gate.start(board:, now_ms: clock.now_ms)
  GateBench(gate: started.data, board:, clock:, alarms: process.new_subject())
}

/// Returns when the request is in the inbox of the gate.
fn ask_gate(bench: GateBench, work: Command) -> GateCaller {
  let ending = process.new_subject()
  let effects =
    bench.fake_effects(
      bench.clock,
      sweeps: bench.alarms,
      timeouts: bench.alarms,
    )
  let pid =
    process.spawn_unlinked(fn() {
      let result =
        gate.ask(
          gate: bench.gate,
          work: board_process.Apply(work),
          deadline_ms: bench.deadline_ms,
          effects:,
        )
      process.send(ending, result)
      // Whatever comes later would be seen here.
      process.sleep_forever()
    })
  GateCaller(pid:, ending:, alarm: bench.next_alarm(bench.alarms))
}

fn ending_of(caller: GateCaller) -> gate.Ending {
  let assert Ok(ending) = process.receive(caller.ending, within: 1000)
  ending
}

fn next_request(bench: GateBench) -> board_process.Request {
  let assert Ok(request) = process.receive(bench.board.requests, within: 1000)
  request
}

fn work_of(request: board_process.Request) -> Command {
  let assert board_process.Apply(command:) = request.work
  command
}

/// Says that the board is done with a request.
fn finish(request: board_process.Request) -> board_process.Answer {
  let answer = board_process.Applied(NoPocketAvailable)
  process.send(request.done, Some(answer))
  answer
}

/// O28: first come, first served, and one request at a time.
pub fn requests_reach_the_board_one_by_one_in_order_test() -> Nil {
  let gate = start_gate()
  let callers = list.map([1, 2, 3], fn(n) { ask_gate(gate, marker(n)) })
  list.each([1, 2, 3], fn(n) {
    let request = next_request(gate)
    assert work_of(request) == marker(n)
    // The gate has all three, and sends none while this one is at the board.
    assert process.receive(gate.board.requests, within: 10) == Error(Nil)
    finish(request)
  })
  let answer = board_process.Applied(NoPocketAvailable)
  assert list.map(callers, ending_of)
    == list.repeat(gate.Answered(answer), times: 3)
}

pub fn a_timeout_before_the_hand_over_withdraws_the_request_test() -> Nil {
  let gate = start_gate()
  let first = ask_gate(gate, marker(1))
  let late = ask_gate(gate, marker(2))
  let _third = ask_gate(gate, marker(3))
  let at_board = next_request(gate)
  late.alarm.ring()
  assert ending_of(late) == TimedOut(sent: False)
  let answer = finish(at_board)
  assert ending_of(first) == gate.Answered(answer)
  assert work_of(next_request(gate)) == marker(3)
}

pub fn a_timeout_after_the_hand_over_tells_the_board_test() -> Nil {
  let gate = start_gate()
  let late = ask_gate(gate, marker(1))
  let _second = ask_gate(gate, marker(2))
  let at_board = next_request(gate)
  late.alarm.ring()
  assert ending_of(late) == TimedOut(sent: True)
  assert process.receive(gate.board.withdrawals, within: 1000)
    == Ok(at_board.ticket)
  // The place is taken until the board is done, whatever else comes.
  let _third = ask_gate(gate, marker(3))
  assert process.receive(gate.board.requests, within: 10) == Error(Nil)
  process.send(at_board.done, None)
  assert work_of(next_request(gate)) == marker(2)
}

/// The alarm goes off when the answer is already on its way.
pub fn a_timeout_after_the_answer_changes_nothing_test() -> Nil {
  let gate = start_gate()
  let caller = ask_gate(gate, marker(1))
  let answer = finish(next_request(gate))
  assert ending_of(caller) == gate.Answered(answer)
  caller.alarm.ring()
  let _next = ask_gate(gate, marker(2))
  assert work_of(next_request(gate)) == marker(2)
}

/// The alarm goes off first, but the gate hears of that when it is done with the
/// request. The caller is stopped in between, so both wait in its inbox.
pub fn a_withdrawal_after_the_answer_changes_nothing_test() -> Nil {
  let gate = start_gate()
  let caller = ask_gate(gate, marker(1))
  let request = next_request(gate)
  let _true = suspend_process(caller.pid)
  caller.alarm.ring()
  let answer = finish(request)
  // The gate has passed the answer on before it takes this.
  let _second = ask_gate(gate, marker(2))
  let second = next_request(gate)
  let _true = resume_process(caller.pid)
  assert ending_of(caller) == gate.Answered(answer)
  let _third = ask_gate(gate, marker(3))
  assert process.receive(gate.board.withdrawals, within: 0) == Error(Nil)
  finish(second)
  assert work_of(next_request(gate)) == marker(3)
}

@external(erlang, "erlang", "suspend_process")
fn suspend_process(pid: Pid) -> Bool

@external(erlang, "erlang", "resume_process")
fn resume_process(pid: Pid) -> Bool

/// The order that the caller's conclusion rests on: when the gate ends, a request
/// without a notice was not sent.
pub fn the_notice_goes_out_before_the_request_test() -> Nil {
  let gate = start_gate()
  let caller_pid = process.new_subject()
  let receivers =
    receivers_of(gate.gate.pid, fn() {
      let caller = ask_gate(gate, marker(1))
      let _request = next_request(gate)
      process.send(caller_pid, caller.pid)
    })
  let assert Ok(caller) = process.receive(caller_pid, within: 0)
  // The gate asks the clock too.
  assert list.filter(receivers, fn(pid) {
      pid == caller || pid == process.self()
    })
    == [caller, process.self()]
}

/// O18: the board can see the withdrawal before the caller has its timeout.
pub fn the_withdrawal_goes_out_before_the_timeout_test() -> Nil {
  let gate = start_gate()
  let caller = ask_gate(gate, marker(1))
  let _request = next_request(gate)
  let receivers =
    receivers_of(gate.gate.pid, fn() {
      caller.alarm.ring()
      assert ending_of(caller) == TimedOut(sent: True)
    })
  assert receivers == [process.self(), caller.pid]
}

/// The processes that the process sends to while the function runs, in order.
@external(erlang, "pachinko_owner_test_ffi", "receivers_of")
fn receivers_of(sender: Pid, run: fn() -> Nil) -> List(Pid)

/// An alarm that goes off later would come to a process that has gone on.
pub fn the_alarm_is_switched_off_when_the_wait_ends_test() -> Nil {
  let gate = start_gate()
  let stops = process.new_subject()
  let fake =
    bench.fake_effects(gate.clock, sweeps: gate.alarms, timeouts: gate.alarms)
  let effects =
    Effects(..fake, set_alarm: fn(subject, delay_ms) {
      let _stop = fake.set_alarm(subject, delay_ms)
      fn() { process.send(stops, Nil) }
    })
  let ask = fn() {
    process.spawn_unlinked(fn() {
      gate.ask(
        gate: gate.gate,
        work: board_process.Apply(marker(1)),
        deadline_ms: bench.deadline_ms,
        effects:,
      )
    })
    bench.next_alarm(gate.alarms)
  }
  let _alarm = ask()
  finish(next_request(gate))
  assert process.receive(stops, within: 1000) == Ok(Nil)
  // One that has gone off is not switched off.
  ask().ring()
  assert process.receive(gate.board.withdrawals, within: 1000) != Error(Nil)
  finish(next_request(gate))
  assert process.receive(stops, within: 10) == Error(Nil)
  let _alarm = ask()
  let _request = next_request(gate)
  process.unlink(gate.gate.pid)
  process.kill(gate.gate.pid)
  assert process.receive(stops, within: 1000) == Ok(Nil)
}

/// O40. One request is in the hands of the gate when it fails, and one in its inbox.
pub fn a_gate_that_fails_logs_no_payload_test() -> Nil {
  let clock = bench.start_clock(bench.start_ms)
  let arrivals = process.new_subject()
  let now_ms = fn() {
    let go_on = process.new_subject()
    process.send(arrivals, go_on)
    process.receive_forever(go_on)
    // nolint: avoid_panic -- the crash under test
    panic as "a crash on purpose"
  }
  let board =
    Inbox(
      requests: process.new_subject(),
      ticks: process.new_subject(),
      withdrawals: process.new_subject(),
    )
  let gates = process.new_subject()
  let assert Ok(supervisor) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.add(
      supervision.worker(fn() {
        let started = gate.start(board:, now_ms:)
        process.send(gates, started)
        started
      }),
    )
    |> supervisor.start
  let assert Ok(Ok(started)) = process.receive(gates, within: 1000)
  let gate =
    GateBench(gate: started.data, board:, clock:, alarms: process.new_subject())
  let logs =
    capture_logs(fn() {
      let first = ask_gate(gate, publish(name, rank: 1))
      let assert Ok(go_on) = process.receive(arrivals, within: 1000)
      let second = ask_gate(gate, publish(name, rank: 2))
      process.send(go_on, Nil)
      assert ending_of(first) == GateEnded(sent: False)
      assert ending_of(second) == GateEnded(sent: False)
      // The supervisor has logged the failure before it starts the next gate.
      let assert Ok(Ok(_next)) = process.receive(gates, within: 1000)
      Nil
    })
  let assert [_, ..] =
    list.filter(logs, fn(log) { string.contains(log.1, "child_terminated") })
  assert list.filter(logs, fn(log) { holds_payload(log.1) }) == []
  process.unlink(supervisor.pid)
  stop_supervisor(supervisor.pid)
}

/// O28: the gate looks at the deadline itself when the turn of a request comes.
pub fn a_request_past_its_deadline_is_not_sent_test() -> Nil {
  let gate = start_gate()
  let _first = ask_gate(gate, marker(1))
  let late = ask_gate(gate, marker(2))
  // The first is at the board before the time passes.
  let at_board = next_request(gate)
  gate.clock.set(bench.deadline_ms)
  finish(at_board)
  assert ending_of(late) == TimedOut(sent: False)
}

pub fn a_caller_that_dies_before_the_hand_over_is_passed_over_test() -> Nil {
  let gate = start_gate()
  let _first = ask_gate(gate, marker(1))
  let dead = ask_gate(gate, marker(2))
  let _third = ask_gate(gate, marker(3))
  kill_and_wait(dead.pid)
  finish(next_request(gate))
  assert work_of(next_request(gate)) == marker(3)
}

pub fn a_caller_that_dies_after_the_hand_over_keeps_its_place_test() -> Nil {
  let gate = start_gate()
  let dead = ask_gate(gate, marker(1))
  let _second = ask_gate(gate, marker(2))
  let at_board = next_request(gate)
  kill_and_wait(dead.pid)
  assert process.receive(gate.board.requests, within: 10) == Error(Nil)
  finish(at_board)
  assert work_of(next_request(gate)) == marker(2)
}

pub fn a_gate_that_dies_says_whether_the_request_was_sent_test() -> Nil {
  let gate = start_gate()
  let sent = ask_gate(gate, marker(1))
  let waiting = ask_gate(gate, marker(2))
  let _at_board = next_request(gate)
  process.unlink(gate.gate.pid)
  process.kill(gate.gate.pid)
  assert ending_of(sent) == GateEnded(sent: True)
  assert ending_of(waiting) == GateEnded(sent: False)
  // A gate that was dead before.
  assert ending_of(ask_gate(gate, marker(3))) == GateEnded(sent: False)
}

/// A caller can be a process that lives on, such as a test.
pub fn a_request_leaves_no_message_behind_test() -> Nil {
  let gate = start_gate()
  let answered = ask_gate(gate, marker(1))
  let late_at_board = ask_gate(gate, marker(2))
  let late_in_line = ask_gate(gate, marker(3))
  let _next = ask_gate(gate, marker(4))
  late_in_line.alarm.ring()
  assert ending_of(late_in_line) == TimedOut(sent: False)
  let answer = finish(next_request(gate))
  assert ending_of(answered) == gate.Answered(answer)
  let at_board = next_request(gate)
  late_at_board.alarm.ring()
  assert ending_of(late_at_board) == TimedOut(sent: True)
  finish(at_board)
  let _sent_after_that = next_request(gate)
  process.unlink(gate.gate.pid)
  kill_and_wait(gate.gate.pid)
  assert list.map(
      [answered.pid, late_at_board.pid, late_in_line.pid],
      message_queue_length,
    )
    == list.repeat(#(MessageQueueLen, 0), times: 3)
}

type ProcessItem {
  MessageQueueLen
}

fn message_queue_length(pid: Pid) -> #(ProcessItem, Int) {
  process_info(pid, MessageQueueLen)
}

@external(erlang, "erlang", "process_info")
fn process_info(pid: Pid, item: ProcessItem) -> #(ProcessItem, Int)

// ======================================================== board process ===

type BoardBench {
  BoardBench(
    board: Inbox,
    clock: bench.Clock,
    arrivals: Subject(bench.Arrival),
    applied: Subject(bench.Applied),
  )
}

/// Starts a board that holds one pocket with one record.
fn start_board() -> BoardBench {
  start_board_with(save_last_lease_id: fn(_id) { Nil })
}

fn start_board_with(
  save_last_lease_id save_last_lease_id: fn(Int) -> Nil,
) -> BoardBench {
  let clock = bench.start_clock(bench.start_ms)
  let arrivals = process.new_subject()
  let applied = process.new_subject()
  let assert Ok(started) =
    board_process.start(
      board_process.Setup(
        config: board.Config(
          lease_ttl_ms: 100,
          max_consecutive_expiries: 3,
          max_pull_batch: 10,
          discard_ttl_ms: 500,
          dead_letter_ttl_ms: 700,
        ),
        effects: Effects(
          now_ms: clock.now_ms,
          seed: bench.seed,
          set_alarm: fn(_subject, _delay) { fn() { Nil } },
        ),
        apply: bench.held_apply(holds: holds_low_markers, arrivals:, applied:),
        last_lease_id: 0,
        save_last_lease_id:,
        on_no_lease_id: fn(_cause) { Nil },
      ),
    )
  let board = BoardBench(board: started.data, clock:, arrivals:, applied:)
  let assert Some(board_process.Applied(Published(Created))) =
    ask_board(board, publish(name, rank: 1))
  let _publish = process.receive(applied, within: 0)
  board
}

/// Puts a request into the inbox of the board.
fn give_board(
  bench bench: BoardBench,
  command command: Command,
  ticket ticket: Reference,
  caller caller: Pid,
) -> Subject(Option(board_process.Answer)) {
  let done = process.new_subject()
  process.send(
    bench.board.requests,
    board_process.Request(
      ticket:,
      caller:,
      work: board_process.Apply(command),
      done:,
    ),
  )
  done
}

fn answer_from(
  done: Subject(Option(board_process.Answer)),
) -> Option(board_process.Answer) {
  let assert Ok(answer) = process.receive(done, within: 1000)
  answer
}

fn ask_board(
  bench: BoardBench,
  command: Command,
) -> Option(board_process.Answer) {
  give_board(bench:, command:, ticket: reference.new(), caller: process.self())
  |> answer_from
}

/// Holds the board inside a command, until the result is called.
fn hold_board(bench: BoardBench) -> fn() -> Nil {
  let _done =
    give_board(
      bench:,
      command: marker(1),
      ticket: reference.new(),
      caller: process.self(),
    )
  let assert Ok(arrival) = process.receive(bench.arrivals, within: 1000)
  fn() { bench.let_go(arrival) }
}

fn next_applied(applied: Subject(bench.Applied)) -> bench.Applied {
  let assert Ok(next) = process.receive(applied, within: 1000)
  next
}

/// O28. The command was there before the tick. The lease is due, so the tick lapses
/// it, and the ack comes too late (ExpiryRecoversWithinTtl).
pub fn a_tick_goes_before_a_command_that_waits_test() -> Nil {
  let board = start_board()
  let assert Some(board_process.Applied(Batch(lease_id:, expires_at:, ..))) =
    ask_board(board, Pull(consumer: "c", limit: 1))
  assert expires_at == bench.start_ms + 100
  let _pull = next_applied(board.applied)
  let release = hold_board(board)
  board.clock.set(expires_at)
  let ack = Ack(consumer: "c", lease_id:, name:)
  let done =
    give_board(
      bench: board,
      command: ack,
      ticket: reference.new(),
      caller: process.self(),
    )
  let tick_done = process.new_subject()
  process.send(board.board.ticks, tick_done)
  release()
  assert process.receive(tick_done, within: 1000) == Ok(Nil)
  assert answer_from(done)
    == Some(board_process.Applied(Refused(LeaseNotActive)))
  let _marker = next_applied(board.applied)
  assert next_applied(board.applied)
    == Applied(
      Tick,
      Ticked(TickReport([lease_id], discards: 0, dead_letters: 0)),
    )
  assert next_applied(board.applied) == Applied(ack, Refused(LeaseNotActive))
}

/// ExpiryRecoversWithinTtl: an ack that the board takes before the tick extends the
/// lease, however late it is.
pub fn a_late_ack_before_the_tick_extends_the_lease_test() -> Nil {
  let board = start_board()
  let assert Some(board_process.Applied(Batch(lease_id:, expires_at:, ..))) =
    ask_board(board, Pull(consumer: "c", limit: 1))
  board.clock.set(expires_at + 5)
  assert ask_board(board, Ack(consumer: "c", lease_id:, name:))
    == Some(board_process.Applied(Marked(expires_at: expires_at + 105)))
}

/// O17 and O18. The time ran out while the pull lay in the inbox of the board.
pub fn a_withdrawn_pull_is_left_out_test() -> Nil {
  let board = start_board()
  let release = hold_board(board)
  let ticket = reference.new()
  let done =
    give_board(
      bench: board,
      command: Pull(consumer: "c", limit: 1),
      ticket:,
      caller: process.self(),
    )
  // One of a request before it, which came too late.
  process.send(board.board.withdrawals, reference.new())
  process.send(board.board.withdrawals, ticket)
  release()
  assert answer_from(done) == None
  let assert Some(board_process.Applied(Batch(..))) =
    ask_board(board, Pull(consumer: "d", limit: 1))
  Nil
}

/// O18. The gate failed during a tick, so two pulls are in the inbox of the board,
/// each from another gate. The withdrawal is for the second one.
pub fn a_withdrawal_waits_for_its_own_pull_test() -> Nil {
  let board = start_board()
  let assert Some(board_process.Applied(Published(_))) =
    ask_board(board, publish(RecordName("q", "r"), rank: 1))
  let release = hold_board(board)
  let caller = process.self()
  let first =
    give_board(
      bench: board,
      command: Pull(consumer: "c", limit: 1),
      ticket: reference.new(),
      caller:,
    )
  let ticket = reference.new()
  let second =
    give_board(
      bench: board,
      command: Pull(consumer: "d", limit: 1),
      ticket:,
      caller:,
    )
  process.send(board.board.withdrawals, ticket)
  release()
  let assert Some(board_process.Applied(Batch(..))) = answer_from(first)
  assert answer_from(second) == None
}

/// O15: nobody sees a lease id before it is kept for the next board.
pub fn no_lease_id_goes_out_before_it_is_kept_test() -> Nil {
  let saves = process.new_subject()
  let board =
    start_board_with(save_last_lease_id: fn(id) {
      let go_on = process.new_subject()
      process.send(saves, #(id, go_on))
      process.receive_forever(go_on)
    })
  let done =
    give_board(
      bench: board,
      command: Pull(consumer: "c", limit: 1),
      ticket: reference.new(),
      caller: process.self(),
    )
  let assert Ok(#(id, go_on)) = process.receive(saves, within: 1000)
  assert process.receive(done, within: 10) == Error(Nil)
  process.send(go_on, Nil)
  let assert Some(board_process.Applied(Batch(lease_id:, ..))) =
    answer_from(done)
  assert lease_id.to_int(lease_id) == id
}

/// O17: the client has gone, and with it the process of its request.
pub fn a_pull_of_a_dead_caller_is_left_out_test() -> Nil {
  let board = start_board()
  let caller = process.spawn_unlinked(process.sleep_forever)
  let release = hold_board(board)
  let done =
    give_board(
      bench: board,
      command: Pull(consumer: "c", limit: 1),
      ticket: reference.new(),
      caller:,
    )
  kill_and_wait(caller)
  release()
  assert answer_from(done) == None
  let assert Some(board_process.Applied(Batch(..))) =
    ask_board(board, Pull(consumer: "d", limit: 1))
  Nil
}

/// O18: everything but a pull is done, whether or not anybody waits for it.
pub fn a_withdrawn_publish_is_applied_test() -> Nil {
  let board = start_board()
  let caller = process.spawn_unlinked(process.sleep_forever)
  let release = hold_board(board)
  let ticket = reference.new()
  let done =
    give_board(bench: board, command: publish(name, rank: 2), ticket:, caller:)
  process.send(board.board.withdrawals, ticket)
  kill_and_wait(caller)
  release()
  let assert Some(board_process.Applied(Published(_))) = answer_from(done)
  assert ask_board(board, publish(name, rank: 1))
    == Some(board_process.Applied(Published(Stale)))
}

pub fn a_board_with_a_broken_bound_does_not_start_test() -> Nil {
  let assert Error(_) =
    board_process.start(
      board_process.Setup(
        config: board.Config(
          lease_ttl_ms: 100,
          max_consecutive_expiries: 0,
          max_pull_batch: 10,
          discard_ttl_ms: 500,
          dead_letter_ttl_ms: 700,
        ),
        effects: Effects(
          now_ms: fn() { bench.start_ms },
          seed: bench.seed,
          set_alarm: fn(_subject, _delay) { fn() { Nil } },
        ),
        apply: bench.held_apply(
          holds: holds_low_markers,
          arrivals: process.new_subject(),
          applied: process.new_subject(),
        ),
        last_lease_id: 0,
        save_last_lease_id: fn(_id) { Nil },
        on_no_lease_id: fn(_cause) { Nil },
      ),
    )
  Nil
}

// ======================================================== whole service ===

/// NeverRefusedForCapacity, and O1's promise that `/readyz` answers at once.
pub fn a_long_line_refuses_nobody_test() -> Nil {
  let bench = start()
  let assert Ok(handle) = board_owner.handle(bench.service)
  let _held = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let waiting =
    list.repeat(Nil, times: 300)
    |> list.map(fn(_) { bench.send(bench:, command: marker(10)) })
  assert board_owner.readiness(bench.service) == Ok(Nil)
  assert board_owner.handle(bench.service) == Ok(handle)
  bench.let_go(arrival)
  assert list.map(waiting, bench.reply_of)
    == list.repeat(marker_reply, times: 300)
  bench.end(bench)
}

/// The same path as above, but through the whole service.
pub fn a_timeout_in_the_line_answers_that_nothing_was_sent_test() -> Nil {
  let bench = start()
  let held = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let late = bench.send(bench:, command: publish(name, rank: 1))
  late.alarm.ring()
  assert bench.reply_of(late) == TimedOutUnsent
  held.alarm.ring()
  assert bench.reply_of(held) == TimedOutPerhapsApplied
  bench.let_go(arrival)
  assert bench.run(bench:, command: Pull(consumer: "c", limit: 1))
    == Answered(NoPocketAvailable)
  bench.end(bench)
}

/// O17 and O18: the gate has sent the pull, and the board is still busy with a tick.
pub fn a_pull_that_nobody_waits_for_gives_no_lease_test() -> Nil {
  let bench = bench.start(holds: fn(command) { command == Tick })
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let _publish = next_applied(bench.applied)
  let leave = fn(go_away: fn(bench.Caller) -> Nil) -> Nil {
    bench.next_alarm(bench.sweeps).ring()
    let tick = bench.next_arrival(bench)
    let caller = bench.send(bench:, command: Pull(consumer: "gone", limit: 1))
    go_away(caller)
    bench.let_go(tick)
    let assert Applied(Tick, _report) = next_applied(bench.applied)
    Nil
  }
  leave(fn(caller) {
    caller.alarm.ring()
    assert bench.reply_of(caller) == TimedOutPerhapsApplied
  })
  leave(fn(caller) { kill_and_wait(caller.pid) })
  let _lease_id = pull(bench, "next")
  let assert Applied(Pull(consumer: "next", ..), Batch(..)) =
    next_applied(bench.applied)
  bench.end(bench)
}

pub fn the_lease_of_a_consumer_can_be_read_test() -> Nil {
  let bench = start()
  let assert Ok(handle) = board_owner.handle(bench.service)
  let read = fn(consumer) {
    board_owner.read_lease(handle:, consumer:, deadline_ms: bench.deadline_ms)
  }
  assert bench.run(bench:, command: publish(name, rank: 1))
    == Answered(Published(Created))
  assert read("c") == LeaseRead(None)
  let lease_id = pull(bench, "c")
  let record =
    BatchRecord(key: "r", rank: 1, payload: payload(), mark: Unsettled)
  let expires_at = bench.start_ms + 100
  let lease =
    LeaseRead(
      Some(
        LeaseView(lease_id:, pocket_key: "p", expires_at:, held_records: [
          record,
        ]),
      ),
    )
  assert read("c") == lease
  // It extends nothing.
  bench.clock.set(bench.start_ms + 50)
  assert read("c") == lease
  bench.end(bench)
}

/// ExpiryRecoversWithinTtl, TickDrains: nobody sends anything, and the lease lapses
/// and the discard decays all the same. With a limit of one lapse in a row, the
/// pocket parks.
pub fn time_passes_without_requests_test() -> Nil {
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      Settings(
        ..settings,
        board: board.Config(..settings.board, max_consecutive_expiries: 1),
      )
    })
  let _created = bench.run(bench:, command: publish(name, rank: 2))
  let _stale = bench.run(bench:, command: publish(name, rank: 1))
  let lease_id = pull(bench, "c")
  list.each([1, 2, 3], fn(_) { next_applied(bench.applied) })

  let tick_at = fn(now_ms: Int) -> TickReport {
    bench.clock.set(bench.start_ms + now_ms)
    bench.tick(bench)
    let assert Applied(Tick, Ticked(report)) = next_applied(bench.applied)
    report
  }
  assert tick_at(99) == TickReport([], discards: 0, dead_letters: 0)
  assert tick_at(100) == TickReport([lease_id], discards: 0, dead_letters: 0)
  assert bench.run(bench:, command: Pull(consumer: "c", limit: 1))
    == Answered(NoPocketAvailable)
  let _pull = next_applied(bench.applied)
  assert tick_at(499) == TickReport([], discards: 0, dead_letters: 0)
  assert tick_at(500) == TickReport([], discards: 1, dead_letters: 0)
  bench.end(bench)
}

/// docs/reference/configuration.md, `--sweep-ms`: the pause between ticks.
pub fn the_ticker_pauses_when_the_board_is_done_test() -> Nil {
  let bench = bench.start(holds: fn(command) { command == Tick })
  let pause = bench.next_alarm(bench.sweeps)
  assert pause.delay_ms == bench.sweep_ms
  pause.ring()
  let arrival = bench.next_arrival(bench)
  assert process.receive(bench.sweeps, within: 10) == Error(Nil)
  bench.let_go(arrival)
  assert bench.next_alarm(bench.sweeps).delay_ms == bench.sweep_ms
  bench.end(bench)
}

// ------------------------------------------------------ failure, restart ---

/// The ticker is the last to start. From the second on, each waits until the test
/// answers the subject that comes here.
fn start_with_held_ticker() -> #(Bench, Subject(Subject(Nil))) {
  let starts = process.new_subject()
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      let set_alarm = fn(subject, delay_ms) {
        case delay_ms == bench.sweep_ms {
          True -> {
            let go_on = process.new_subject()
            process.send(starts, go_on)
            let _go_on = process.receive(go_on, within: 500)
            Nil
          }
          False -> Nil
        }
        settings.effects.set_alarm(subject, delay_ms)
      }
      Settings(..settings, effects: Effects(..settings.effects, set_alarm:))
    })
  let assert Ok(_first_start) = process.receive(starts, within: 1000)
  #(bench, starts)
}

/// O5 and O7.
pub fn a_board_that_fails_starts_again_empty_test() -> Nil {
  let #(bench, starts) = start_with_held_ticker()
  let assert Ok(old) = board_owner.handle(bench.service)
  assert board_owner.now_ms(bench.service) == bench.start_ms
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let active = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let waiting = bench.send(bench:, command: publish(name, rank: 2))

  process.kill(arrival.board)
  assert bench.reply_of(active) == BoardFailed
  assert bench.reply_of(waiting) == NotReady(Restarting)
  let assert Ok(go_on) = process.receive(starts, within: 1000)
  assert board_owner.readiness(bench.service) == Error(Restarting)
  assert board_owner.handle(bench.service) == Error(Restarting)
  process.send(go_on, Nil)
  let _new = wait_for_restart(bench, old)
  assert board_owner.readiness(bench.service) == Ok(Nil)
  assert pid_of(bench, Board) != arrival.board

  // The old handle leads nowhere (O5).
  let reply =
    board_owner.run(
      handle: old,
      command: publish(name, rank: 3),
      deadline_ms: bench.deadline_ms,
    )
  assert reply == NotReady(Restarting)
  assert bench.run(bench:, command: Pull(consumer: "c", limit: 1))
    == Answered(NoPocketAvailable)
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  bench.end(bench)
}

/// O3: the first start is no restart.
pub fn before_the_first_board_the_service_is_starting_test() -> Nil {
  let warden = warden.new()
  let assert Ok(_) = warden.start(warden, on_failure: fn(_failure) { Nil })
  assert warden.readiness(warden) == Error(Starting)
  assert warden.gate(warden) == Error(Starting)
}

/// LeaseIdsNeverReused, O15: the seed and the last id outlive the board. So the new
/// id is the one that follows the old one in the same millisecond.
pub fn lease_ids_go_on_rising_after_a_restart_test() -> Nil {
  let bench = start()
  let assert Ok(old) = board_owner.handle(bench.service)
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let before = pull(bench, "c")
  process.kill(pid_of(bench, Board))
  let _new = wait_for_restart(bench, old)
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let after = pull(bench, "c")
  assert Ok(after)
    == lease_id.next(
      at_ms: bench.start_ms,
      seed: bench.seed,
      last_id: lease_id.to_int(before),
    )
  assert lease_id.to_int(after) > lease_id.to_int(before)
  // ActionsNameTheirLease
  let refused = [
    Ack(consumer: "c", lease_id: before, name:),
    Nack(consumer: "c", lease_id: before, name:),
    Renew(consumer: "c", lease_id: before),
    Release(consumer: "c", lease_id: before),
  ]
  assert list.map(refused, bench.run(bench:, command: _))
    == list.repeat(marker_reply, times: 4)
  bench.end(bench)
}

/// O34.
pub fn a_gate_that_fails_leaves_the_board_as_it_is_test() -> Nil {
  let bench = start()
  let assert Ok(old) = board_owner.handle(bench.service)
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let board = pid_of(bench, Board)
  let active = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let waiting = bench.send(bench:, command: marker(10))
  process.kill(pid_of(bench, Gate))
  assert bench.reply_of(active) == BoardFailed
  assert bench.reply_of(waiting) == NotReady(Restarting)
  let _new = wait_for_restart(bench, old)
  // The new gate sends this behind the command of the old one.
  let next = bench.send(bench:, command: Pull(consumer: "c", limit: 1))
  bench.let_go(arrival)
  let assert Answered(Batch(..)) = bench.reply_of(next)
  assert pid_of(bench, Board) == board
  bench.end(bench)
}

pub fn a_ticker_that_fails_leaves_the_others_as_they_are_test() -> Nil {
  let bench = start()
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let _old_pause = bench.next_alarm(bench.sweeps)
  let board = pid_of(bench, Board)
  let gate = pid_of(bench, Gate)
  process.kill(pid_of(bench, Ticker))
  bench.tick(bench)
  assert wait_until(fn() {
      case board_owner.readiness(bench.service) {
        Ok(Nil) -> Ok(Nil)
        Error(_) -> Error(Nil)
      }
    })
    == Nil
  assert #(pid_of(bench, Board), pid_of(bench, Gate)) == #(board, gate)
  let _lease_id = pull(bench, "c")
  bench.end(bench)
}

fn fail_and_recover(bench: Bench) -> Nil {
  let assert Ok(old) = board_owner.handle(bench.service)
  process.kill(pid_of(bench, Board))
  let _new = wait_for_restart(bench, old)
  Nil
}

/// O6: the fourth failure in 60 seconds.
pub fn the_fourth_failure_ends_the_service_test() -> Nil {
  let bench = start()
  list.each([1, 2, 3], fn(_) { fail_and_recover(bench) })
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  let logs =
    capture_logs(fn() {
      process.kill(pid_of(bench, Board))
      assert process.receive(bench.failures, within: 1000)
        == Ok(RestartLimitReached)
    })
  assert own(logs)
    == [
      #("error", "the board failed: killed"),
      #("error", "the board does not start again, and the service stops"),
    ]
  assert board_owner.readiness(bench.service) == Error(Stopping)
  assert board_owner.handle(bench.service) == Error(Stopping)
  // The listener can still answer.
  assert process.is_alive(bench.sibling)
  assert process.is_alive(bench.root)
  assert board_owner.stop(bench.service)
    == StopReport(EndedByItself, EndedByItself, EndedByItself)
  bench.end(bench)
}

fn register_board(warden: warden.Warden, board: Pid) -> Nil {
  let inbox =
    Inbox(
      requests: process.new_subject(),
      ticks: process.new_subject(),
      withdrawals: process.new_subject(),
    )
  warden.board_started(warden:, pid: board, inbox:)
}

fn register_gate(warden: warden.Warden, gate: Pid) -> Nil {
  let address = gate.Address(pid: gate, messages: process.new_subject())
  warden.gate_started(warden:, address:)
}

/// O3: nothing has served yet, so this is still the start.
pub fn a_gate_that_fails_during_the_first_start_is_no_restart_test() -> Nil {
  let warden = warden.new()
  let assert Ok(_) = warden.start(warden, on_failure: fn(_failure) { Nil })
  let idle = fn() { process.spawn_unlinked(process.sleep_forever) }
  let gate = idle()
  register_board(warden, idle())
  register_gate(warden, gate)
  kill_and_wait(gate)
  // The end of the gate was sent before this, and so is known.
  assert warden.gate(warden) == Error(Starting)
  warden.ticker_started(warden:, pid: idle())
  assert warden.readiness(warden) == Error(Starting)
  register_gate(warden, idle())
  warden.ticker_started(warden:, pid: idle())
  assert warden.readiness(warden) == Ok(Nil)
}

/// A new board is there, and the warden has not heard yet that the gate and the
/// ticker of the old one have ended.
pub fn a_new_board_does_not_serve_with_the_old_gate_test() -> Nil {
  let warden = warden.new()
  let assert Ok(_) = warden.start(warden, on_failure: fn(_failure) { Nil })
  let idle = fn() { process.spawn_unlinked(process.sleep_forever) }
  let #(board, gate, new_gate, ticker) = #(idle(), idle(), idle(), idle())
  register_board(warden, board)
  register_gate(warden, gate)
  warden.ticker_started(warden:, pid: ticker)
  assert warden.readiness(warden) == Ok(Nil)
  register_board(warden, idle())
  assert warden.readiness(warden) == Error(Restarting)
  register_gate(warden, new_gate)
  assert warden.readiness(warden) == Error(Restarting)
  // The late news is about the old one.
  kill_and_wait(board)
  kill_and_wait(ticker)
  warden.ticker_started(warden:, pid: idle())
  let assert Ok(gate.Address(pid:, ..)) = warden.gate(warden)
  assert pid == new_gate
}

/// The warden waits for nobody: here the board's supervisor ends before the board,
/// which is inside a pull and will ask the warden to keep the id of the lease.
pub fn the_warden_answers_when_the_supervisor_ends_first_test() -> Nil {
  let bench =
    bench.start(holds: fn(command) {
      case command {
        Pull(..) -> True
        _ -> False
      }
    })
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let caller = bench.send(bench:, command: Pull(consumer: "c", limit: 1))
  let arrival = bench.next_arrival(bench)
  let board = process.monitor(arrival.board)
  let assert [_warden, _sibling, supervisor] = children(bench.root)
  kill_and_wait(supervisor)
  assert process.receive(bench.failures, within: 1000)
    == Ok(RestartLimitReached)
  assert board_owner.readiness(bench.service) == Error(Stopping)
  assert bench.reply_of(caller) == BoardFailed
  bench.let_go(arrival)
  wait_for_end(board)
  assert board_owner.readiness(bench.service) == Error(Stopping)
  bench.end(bench)
}

/// O6: the board's supervisor ends because its own one stops, and not because it gave
/// up, although the board has just failed. The test stands for the board's
/// supervisor, and `suspend` for the time in which the other one stops.
pub fn a_stop_of_the_top_level_supervisor_is_no_failure_test() -> Nil {
  let failures = process.new_subject()
  let warden = warden.new()
  let assert Ok(root) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.add(
      supervision.worker(fn() {
        warden.start(warden, on_failure: process.send(failures, _))
      }),
    )
    |> supervisor.start
  let board_supervisor = process.spawn_unlinked(process.sleep_forever)
  let board = process.spawn_unlinked(process.sleep_forever)
  let inbox =
    Inbox(
      requests: process.new_subject(),
      ticks: process.new_subject(),
      withdrawals: process.new_subject(),
    )
  warden.board_started(warden:, pid: board, inbox:)
  warden.supervisor_started(warden:, pid: board_supervisor)
  let _reply = suspend(root.pid)
  kill_and_wait(board)
  kill_and_wait(board_supervisor)
  assert warden.readiness(warden) == Error(Stopping)
  assert process.receive(failures, within: 10) == Error(Nil)
  process.unlink(root.pid)
  let root_ends = process.monitor(root.pid)
  process.spawn_unlinked(fn() { stop_supervisor(root.pid) })
  wait_for_end(root_ends)
  assert process.receive(failures, within: 10) == Error(Nil)
}

/// O6: the board's supervisor has given up, and a stop comes before the warden knows
/// that it was not the top-level supervisor that ended it.
pub fn a_stop_does_not_hide_that_the_board_gave_up_test() -> Nil {
  let bench = start()
  let assert [_warden, _sibling, supervisor] = children(bench.root)
  let logs =
    capture_logs(fn() {
      let _reply = suspend(bench.root)
      kill_and_wait(supervisor)
      assert board_owner.readiness(bench.service) == Error(Stopping)
      let _report = board_owner.stop(bench.service)
      let _reply = resume(bench.root)
      assert process.receive(bench.failures, within: 1000)
        == Ok(RestartLimitReached)
    })
  assert list.contains(own(logs), #(
    "error",
    "the board does not start again, and the service stops",
  ))
  bench.end(bench)
}

type SysReply

@external(erlang, "sys", "resume")
fn resume(process: Pid) -> SysReply

@external(erlang, "sys", "suspend")
fn suspend(process: Pid) -> SysReply

@external(erlang, "pachinko_owner_ffi", "stop_supervisor")
fn stop_supervisor(pid: Pid) -> Nil

/// O6. The supervisor counts in whole seconds of real time, so this test has to
/// wait for a little more than two.
pub fn a_failure_outside_the_window_does_not_count_test() -> Nil {
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      Settings(..settings, restart_window_s: 1)
    })
  list.each([1, 2, 3], fn(_) { fail_and_recover(bench) })
  process.sleep(2100)
  fail_and_recover(bench)
  assert board_owner.readiness(bench.service) == Ok(Nil)
  bench.end(bench)
}

/// O35 and O40: the log names the failure, and nothing that is logged, by OTP
/// neither, holds what the command carried.
pub fn a_failure_is_logged_without_the_payload_test() -> Nil {
  let log_of = fn(fail) {
    let bench =
      bench.start_with(holds: holds_low_markers, change: fn(settings) {
        Settings(..settings, apply: fail)
      })
    let assert Ok(old) = board_owner.handle(bench.service)
    let logs =
      capture_logs(fn() {
        let reply = bench.run(bench:, command: publish(name, rank: 1))
        assert reply == BoardFailed
        let _new = wait_for_restart(bench, old)
        Nil
      })
    bench.end(bench)
    // The supervisor reports the failure too.
    assert list.length(logs) > list.length(own(logs))
    assert list.filter(logs, fn(log) { holds_payload(log.1) }) == []
    let assert [#("error", text)] = own(logs)
    text
  }
  // An assertion keeps the value that did not match.
  let assertion =
    log_of(fn(_board, command, _now_ms, _seed) {
      let assert Tick = command
      // nolint: avoid_panic -- the crash under test
      panic as "no command gets here"
    })
  assert string.starts_with(
    assertion,
    "the board failed: let_assert in pachinko/owner_test, line ",
  )
  // Erlang keeps the arguments of a call that it cannot make.
  assert log_of(fn(_board, command, _now_ms, _seed) { absolute(command) })
    == "the board failed: badarg in erlang:abs/1"
}

/// Fails for a command.
@external(erlang, "erlang", "abs")
fn absolute(command: Command) -> #(board.Board, board.Answer)

/// Looks for the bytes and the trace context of `payload`, as text and as lists of
/// bytes.
fn holds_payload(text: String) -> Bool {
  use mark <- list.any(["secret", "parent-mark", "state-mark"])
  let bytes =
    string.to_utf_codepoints(mark)
    |> list.map(string.utf_codepoint_to_int)
    |> list.map(int.to_string)
    |> string.join(with: ",")
  string.contains(text, mark) || string.contains(text, bytes)
}

/// O57: a damaged board makes way for a new one, and the failure counts as any
/// other. One defect comes from a command, the other from a tick.
pub fn a_damaged_board_starts_again_test() -> Nil {
  let damaged = fn(board, command, now_ms, seed) {
    case command {
      Pull(..) -> #(board, Failed(PocketMissing(pocket_key: "secret")))
      Tick -> #(board, Failed(PocketRefused(cause: pocket.NotHeld)))
      _ -> board.apply(board:, command:, now_ms:, seed:)
    }
  }
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      Settings(..settings, apply: damaged)
    })
  let assert Ok(first) = board_owner.handle(bench.service)
  let logs =
    capture_logs(fn() {
      let reply = bench.run(bench:, command: Pull(consumer: "c", limit: 1))
      assert reply == BoardFailed
      let second = wait_for_restart(bench, first)
      let _pause_of_the_first_ticker = bench.next_alarm(bench.sweeps)
      bench.next_alarm(bench.sweeps).ring()
      let _third = wait_for_restart(bench, second)
      Nil
    })
  assert own(logs)
    == [
      #("error", "the board failed: a lease names a pocket that is not there"),
      #(
        "error",
        "the board failed: a pocket refused a call that the board may make",
      ),
    ]
  assert list.filter(logs, fn(log) { holds_payload(log.1) }) == []
  assert board_owner.readiness(bench.service) == Ok(Nil)
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  bench.end(bench)
}

pub fn a_panic_inside_a_command_fails_the_board_test() -> Nil {
  let bench = start()
  let assert Ok(old) = board_owner.handle(bench.service)
  let caller = bench.send(bench:, command: marker(1))
  process.send(bench.next_arrival(bench).verdict, Crash)
  assert bench.reply_of(caller) == BoardFailed
  let _new = wait_for_restart(bench, old)
  assert bench.run(bench:, command: marker(10)) == marker_reply
  bench.end(bench)
}

/// O32. At 2^48 milliseconds no lease id can be made any more.
pub fn without_a_lease_id_the_service_stops_test() -> Nil {
  let bench = start()
  let assert Ok(handle) = board_owner.handle(bench.service)
  let _created = bench.run(bench:, command: publish(name, rank: 1))
  let board = pid_of(bench, Board)
  bench.clock.set(281_474_976_710_656)
  let cause = lease_id.TimestampOutOfRange
  let logs =
    capture_logs(fn() {
      let reply =
        board_owner.run(
          handle:,
          command: Pull(consumer: "c", limit: 1),
          deadline_ms: 281_474_976_710_657,
        )
      assert reply == Answered(Failed(LeaseIdSourceFailed(cause)))
    })
  assert logs == [#("error", "no lease id can be made, and the service stops")]
  assert process.receive(bench.failures, within: 0) == Ok(NoLeaseId(cause))
  assert board_owner.readiness(bench.service) == Error(Stopping)
  // No restart: requests that run can still finish.
  assert pid_of(bench, Board) == board
  bench.end(bench)
}

/// O15: a second warden would know of no lease id.
pub fn the_service_ends_with_the_warden_test() -> Nil {
  let bench = start()
  let assert [warden, _sibling, supervisor] = children(bench.root)
  let monitors =
    list.map(
      [bench.root, supervisor, pid_of(bench, Board), pid_of(bench, Gate)],
      process.monitor,
    )
  process.unlink(bench.root)
  process.kill(warden)
  list.each(monitors, wait_for_end)
  assert board_owner.readiness(bench.service) == Error(Stopping)
  assert board_owner.handle(bench.service) == Error(Stopping)
}

// ----------------------------------------------------------------- stop ---

/// O4, docs/reference/http-api.md, "Readiness" and "Shutdown".
pub fn a_service_drains_and_then_stops_test() -> Nil {
  let bench = start()
  let waiting = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  board_owner.begin_drain(bench.service)
  assert board_owner.readiness(bench.service) == Error(Stopping)
  bench.let_go(arrival)
  assert bench.reply_of(waiting) == marker_reply
  assert bench.run(bench:, command: publish(name, rank: 1))
    == Answered(Published(Created))

  let assert Ok(handle) = board_owner.handle(bench.service)
  assert board_owner.stop(bench.service)
    == StopReport(EndedByItself, EndedByItself, EndedByItself)
  assert board_owner.readiness(bench.service) == Error(Stopping)
  assert board_owner.handle(bench.service) == Error(Stopping)
  assert board_owner.run(
      handle:,
      command: marker(10),
      deadline_ms: bench.deadline_ms,
    )
    == NotReady(Stopping)
  // No failure, and the listener is left to its owner.
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  assert process.is_alive(bench.sibling)
  bench.end(bench)
}

pub fn a_stop_lets_the_board_finish_its_command_test() -> Nil {
  let bench = start()
  let active = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let waiting = bench.send(bench:, command: marker(10))
  let reports = process.new_subject()
  let _pid =
    process.spawn(fn() {
      process.send(reports, board_owner.stop(bench.service))
    })
  // The gate ends before the board is asked to.
  assert bench.reply_of(active) == BoardFailed
  assert bench.reply_of(waiting) == NotReady(Stopping)
  assert process.receive(reports, within: 10) == Error(Nil)
  bench.let_go(arrival)
  assert process.receive(reports, within: 1000)
    == Ok(StopReport(EndedByItself, EndedByItself, EndedByItself))
  assert next_applied(bench.applied)
    == Applied(marker(1), Refused(LeaseNotActive))
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  bench.end(bench)
}

/// O4: the report tells the truth also if the stop comes while the parts start.
pub fn a_stop_waits_for_parts_that_are_starting_test() -> Nil {
  let warden = warden.new()
  let assert Ok(_) = warden.start(warden, on_failure: fn(_failure) { Nil })
  let idle = fn() { process.spawn_unlinked(process.sleep_forever) }
  let #(supervisor, board, gate, ticker) = #(idle(), idle(), idle(), idle())
  let answers = process.new_subject()
  let stop = fn() { process.send(answers, warden.begin_stop(warden)) }
  process.spawn(stop)
  let _stopping =
    wait_until(fn() {
      case warden.readiness(warden) {
        Error(Stopping) -> Ok(Nil)
        _ -> Error(Nil)
      }
    })
  // Another stop gets the same answer.
  process.spawn(stop)
  register_board(warden, board)
  register_gate(warden, gate)
  warden.ticker_started(warden:, pid: ticker)
  assert process.receive(answers, within: 10) == Error(Nil)
  warden.supervisor_started(warden:, pid: supervisor)
  let running =
    Running(
      supervisor: Some(supervisor),
      board: Some(board),
      gate: Some(gate),
      ticker: Some(ticker),
    )
  assert process.receive(answers, within: 1000) == Ok(running)
  assert process.receive(answers, within: 1000) == Ok(running)
}

/// The same when they start again. The ticker starts last, and waits for the test.
pub fn a_stop_during_a_restart_stops_the_new_parts_test() -> Nil {
  let #(bench, starts) = start_with_held_ticker()
  process.kill(pid_of(bench, Board))
  let assert Ok(go_on) = process.receive(starts, within: 1000)
  let reports = process.new_subject()
  process.spawn(fn() { process.send(reports, board_owner.stop(bench.service)) })
  assert process.receive(reports, within: 10) == Error(Nil)
  process.send(go_on, Nil)
  assert process.receive(reports, within: 1000)
    == Ok(StopReport(EndedByItself, EndedByItself, EndedByItself))
  // The warden and the sibling.
  assert list.length(children(bench.root)) == 2
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  bench.end(bench)
}

/// Something killed the supervisor of the board, and the board is in a command.
pub fn a_stop_waits_for_a_board_that_lost_its_supervisor_test() -> Nil {
  let bench = start()
  let _active = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let assert [_warden, _sibling, supervisor] = children(bench.root)
  kill_and_wait(supervisor)
  assert process.receive(bench.failures, within: 1000)
    == Ok(RestartLimitReached)
  let reports = process.new_subject()
  process.spawn(fn() { process.send(reports, board_owner.stop(bench.service)) })
  assert process.receive(reports, within: 10) == Error(Nil)
  bench.let_go(arrival)
  assert process.receive(reports, within: 1000)
    == Ok(StopReport(EndedByItself, EndedByItself, EndedByItself))
  bench.end(bench)
}

/// O4: a stop has an end, also if the supervisor dies when `stop` has begun to wait
/// for it.
pub fn a_stop_has_an_end_if_the_supervisor_dies_test() -> Nil {
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      Settings(..settings, stop_within_ms: 10)
    })
  let _active = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let assert [_warden, _sibling, supervisor] = children(bench.root)
  let _true = suspend_process(supervisor)
  let reports = process.new_subject()
  process.spawn(fn() { process.send(reports, board_owner.stop(bench.service)) })
  let _stop_has_begun =
    wait_until(fn() {
      case board_owner.readiness(bench.service) {
        Error(Stopping) -> Ok(Nil)
        _ -> Error(Nil)
      }
    })
  kill_and_wait(supervisor)
  let assert Ok(report) = process.receive(reports, within: 1000)
  assert report.board == board_owner.Killed
  assert !process.is_alive(arrival.board)
  bench.end(bench)
}

/// The flag takes more than a supervisor does.
pub fn a_stop_takes_any_time_limit_test() -> Nil {
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      Settings(..settings, stop_within_ms: 9_223_372_036_854_775_807)
    })
  let _active = bench.send(bench:, command: marker(1))
  let arrival = bench.next_arrival(bench)
  let reports = process.new_subject()
  process.spawn(fn() { process.send(reports, board_owner.stop(bench.service)) })
  assert process.receive(reports, within: 10) == Error(Nil)
  bench.let_go(arrival)
  assert process.receive(reports, within: 1000)
    == Ok(StopReport(EndedByItself, EndedByItself, EndedByItself))
  bench.end(bench)
}

pub fn a_stop_kills_a_board_that_does_not_finish_test() -> Nil {
  let bench =
    bench.start_with(holds: holds_low_markers, change: fn(settings) {
      Settings(..settings, stop_within_ms: 10)
    })
  let _active = bench.send(bench:, command: marker(1))
  let _never_let_go = bench.next_arrival(bench)
  let reports = process.new_subject()
  let _pid =
    process.spawn(fn() {
      process.send(reports, board_owner.stop(bench.service))
    })
  // OTP's own limit would be 5 seconds.
  assert process.receive(reports, within: 2000)
    == Ok(StopReport(
      board: board_owner.Killed,
      gate: EndedByItself,
      ticker: EndedByItself,
    ))
  assert process.receive(bench.failures, within: 0) == Error(Nil)
  bench.end(bench)
}

/// A stop that was asked for is no failure (O6), whichever way it comes.
pub fn a_stop_logs_no_error_and_reports_no_failure_test() -> Nil {
  let first = start()
  let second = start()
  let logs =
    capture_logs(fn() {
      let _report = board_owner.stop(first.service)
      bench.end(first)
      // Without `stop`, as when the listener ends the top-level supervisor.
      bench.end(second)
    })
  assert logs == []
  assert process.receive(first.failures, within: 0) == Error(Nil)
  assert process.receive(second.failures, within: 0) == Error(Nil)
}

/// The program itself has a board.
pub fn the_program_starts_the_board_test() -> Nil {
  let assert Ok(root) =
    pachinko.start_supervisor(host: "127.0.0.1", port: 0, on_start: fn(_) {
      Nil
    })
  let assert [_warden, _listener, board_supervisor] = children(root.pid)
  assert list.length(children(board_supervisor)) == 3
  process.unlink(root.pid)
  stop_supervisor(root.pid)
}

/// The settings that the command line gives.
pub fn the_settings_come_from_the_configuration_test() -> Nil {
  let effects =
    Effects(now_ms: fn() { 0 }, seed: 0, set_alarm: fn(_subject, _delay) {
      fn() { Nil }
    })
  let settings = fn(arguments) {
    let assert Ok(config.Serve(config)) = config.parse(["serve", ..arguments])
    board_owner.settings(config:, effects:, on_failure: fn(_failure) { Nil })
  }
  let defaults = settings([])
  assert defaults.board
    == board.Config(
      lease_ttl_ms: 300_000,
      max_consecutive_expiries: 3,
      max_pull_batch: 100,
      discard_ttl_ms: 43_200_000,
      dead_letter_ttl_ms: 43_200_000,
    )
  assert #(
      defaults.sweep_ms,
      defaults.stop_within_ms,
      defaults.restart_window_s,
    )
    == #(1000, 5000, 60)
  assert settings(["--shutdown-grace-ms", "0"]).stop_within_ms == 1000
  assert settings(["--shutdown-grace-ms", "7"]).stop_within_ms == 7
}

// ============================================================== effects ===

fn fake_system() -> System {
  System(
    time_warp_mode: fn() { MultiTimeWarp },
    wall_clock: fn() { 5000 },
    monotonic_clock: fn() { -7 },
    random_bytes: fn(count) {
      assert count == 8
      Ok(<<0x0123456789abcdef:size(64)>>)
    },
  )
}

/// docs/reference/configuration.md, "Start failures", and O33.
pub fn a_service_without_its_effects_does_not_start_test() -> Nil {
  let system = fake_system()
  let error_of = fn(system) {
    let assert Error(error) = effects.start(system)
    #(error, effects.start_error_message(error))
  }
  assert error_of(System(..system, wall_clock: fn() { -1 }))
    == #(ClockBeforeEpoch, "the system clock is before 1970")
  assert error_of(System(..system, random_bytes: fn(_count) { Error(Nil) }))
    == #(NoRandomness, "the system gives no random bytes")
  let wrong_mode = #(
    WrongTimeWarpMode,
    "the Erlang VM does not run with +C multi_time_warp, which the clock needs",
  )
  assert error_of(System(..system, time_warp_mode: fn() { NoTimeWarp }))
    == wrong_mode
  assert error_of(System(..system, time_warp_mode: fn() { SingleTimeWarp }))
    == wrong_mode
  let assert Ok(effects) =
    effects.start(System(..system, wall_clock: fn() { 0 }))
  assert effects.now_ms() == 0
  assert effects.seed == 0x0123456789abcdef
}

/// Decision 0026 and O16: the wall clock counts once.
pub fn the_clock_ignores_a_step_of_the_wall_clock_test() -> Nil {
  let wall = bench.start_clock(5000)
  let monotonic = bench.start_clock(0)
  let origin = monotonic_time()
  let second = native_units_in_a_second()
  let assert Ok(effects) =
    effects.start(
      System(..fake_system(), wall_clock: wall.now_ms, monotonic_clock: fn() {
        origin + monotonic.now_ms() * second / 1000
      }),
    )
  assert effects.now_ms() == 5000
  wall.set(1000)
  monotonic.set(250)
  assert effects.now_ms() == 5250
  wall.set(9_000_000)
  monotonic.set(251)
  assert effects.now_ms() == 5251
}

fn native_units_in_a_second() -> Int {
  convert_time_unit(1, Second, Native)
}

type TimeUnit {
  Second
  Native
}

@external(erlang, "erlang", "convert_time_unit")
fn convert_time_unit(time: Int, from: TimeUnit, to: TimeUnit) -> Int

@external(erlang, "erlang", "monotonic_time")
fn monotonic_time() -> Int

/// The real clock, seed and alarm.
pub fn the_effects_of_the_system_work_test() -> Nil {
  let system = effects.system()
  case effects.start(system), system.time_warp_mode() {
    Ok(effects), MultiTimeWarp -> {
      let before = effects.now_ms()
      // 2026-01-01
      assert before > 1_767_225_600_000
      let alarm = process.new_subject()
      let _stop = effects.set_alarm(alarm, 2)
      assert process.receive(alarm, within: 1000) == Ok(Nil)
      assert effects.now_ms() >= before + 2
      let stop = effects.set_alarm(alarm, 20)
      stop()
      assert process.receive(alarm, within: 40) == Error(Nil)
      // One that has gone off takes its message back.
      let waiting = message_queue_length(process.self())
      let stop = effects.set_alarm(alarm, 0)
      let _rang =
        wait_until(fn() {
          case message_queue_length(process.self()) == waiting {
            True -> Error(Nil)
            False -> Ok(Nil)
          }
        })
      stop()
      assert process.receive(alarm, within: 0) == Error(Nil)
      // The flags take more than a timer of Erlang does.
      effects.set_alarm(alarm, 9_223_372_036_854_775_807)()
      let assert Ok(again) = effects.start(system)
      assert again.seed != effects.seed
    }
    result, mode -> {
      assert mode != MultiTimeWarp
      let assert Error(WrongTimeWarpMode) = result
      Nil
    }
  }
}
