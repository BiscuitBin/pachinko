//// `pachinko serve` from its start to its exit status. Expected values come from
//// docs/reference/configuration.md, "Service flags", and docs/reference/http-api.md,
//// "Shutdown". "O" numbers are rulings of the Oracle.
////
//// The first half starts the real program, as a process of the system, with
//// scripts/run_gleam_serve.sh. The second half runs `serve.run` inside the test
//// runner, because it needs another clock or another board.

import gleam/bool
import gleam/erlang/atom.{type Atom}
import gleam/erlang/process.{type Pid, type Subject}
import gleam/int
import gleam/list
import gleam/result
import gleam/string
import pachinko/board.{type Command}
import pachinko/board_owner.{type Settings, Settings}
import pachinko/effects.{System}
import pachinko/lease_id
import pachinko/log
import pachinko/serve.{NotStarted, Stopped}
import pachinko/support/runner.{type Running, Running}

// ----------------------------------------------- the program from outside ---

/// How a program has ended, and what was left in the folder that it ran in.
type Ended {
  Ended(status: Int, output: String, errors: String, files: List(String))
}

/// Starts programs side by side, and returns how each ended.
fn run_all(commands: List(List(String))) -> List(Ended) {
  commands
  |> list.map(start(_, environment: []))
  |> list.map(wait_for_end)
}

fn wait_for_end(program: Program) -> Ended {
  wait(program, within_ms: 40_000)
}

fn serve(flags: List(String)) -> Program {
  start(
    list.append(["serve", "--listen", "127.0.0.1:0"], flags),
    environment: [],
  )
}

/// Returns the port once the program takes requests for the queue.
fn wait_until_ready(program: Program) -> Int {
  let port = wait_for_port(program, tries: 3000)
  wait_for_status(socket: connect(port), status: 204, tries: 1000)
  port
}

fn wait_for_port(program: Program, tries tries: Int) -> Int {
  case output(program) {
    "listening on " <> address ->
      case string.split_once(address, on: "\n") {
        Ok(#(address, "")) -> runner.port_of(address)
        _ -> wait_again_for_port(program, tries)
      }
    _ -> wait_again_for_port(program, tries)
  }
}

fn wait_again_for_port(program: Program, tries: Int) -> Int {
  assert tries > 0 as error_output(program)
  process.sleep(10)
  wait_for_port(program, tries: tries - 1)
}

/// Asks for `/readyz` over one connection until it has this status, and returns the
/// body.
fn wait_for_status(
  socket socket: Socket,
  status status: Int,
  tries tries: Int,
) -> String {
  let #(got, _headers, body) = get(socket, "/readyz")
  use <- bool.guard(when: got == status, return: body)
  assert tries > 0
  process.sleep(20)
  wait_for_status(socket:, status:, tries: tries - 1)
}

fn get(socket: Socket, path: String) -> Reply {
  send(socket, "GET " <> path <> " HTTP/1.1\r\nhost: localhost\r\n\r\n")
  receive_reply(socket)
}

const stopping = "{\"error\":\"not_ready\",\"message\":\"stopping\"}"

const record = "{\"rank\":1,\"payload\":\"c2VjcmV0\"}"

/// Begins to publish a record, and returns when the service waits for the body. It
/// asks for that only from within the request.
fn begin_publish(port: Int, record_key: String) -> Socket {
  let socket = connect(port)
  send(
    socket,
    "PUT /records/p/"
      <> record_key
      <> " HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\nexpect: 100-continue\r\ncontent-length: "
      <> int.to_string(string.length(record))
      <> "\r\n\r\n",
  )
  assert receive_text(socket, 25) == "HTTP/1.1 100 Continue\r\n\r\n"
  socket
}

/// The first two rows of the table of start failures. The cases of each row are in
/// `config_test`.
pub fn a_wrong_command_line_exits_1_test() -> Nil {
  let usage = [
    #([], "pachinko: usage: missing subcommand"),
    #(["serve", "--bogus"], "pachinko: usage: unknown argument --bogus"),
    #(["serve", "-s", "x"], "pachinko: usage: unknown argument -s"),
    #(["serve", "--sweep-ms"], "pachinko: usage: --sweep-ms "),
    #(["serve", "--sweep-ms", "a b"], "pachinko: usage: --sweep-ms "),
    #(["serve", "--sweep-ms=0"], "pachinko: usage: --sweep-ms "),
    #(
      ["serve", "--sweep-ms", "9223372036854775808"],
      "pachinko: usage: --sweep-ms ",
    ),
  ]
  list.map2(run_all(list.map(usage, fn(row) { row.0 })), usage, fn(ended, row) {
    let Ended(status:, output:, errors:, files:) = ended
    assert #(status, output, files) == #(1, "", [])
    assert string.starts_with(errors, row.1)
  })
  Nil
}

pub fn an_argument_that_is_no_text_exits_1_test() -> Nil {
  let program = start_raw([<<"serve">>, <<"--x=", 0xff>>], environment: [])
  let Ended(status:, output:, errors:, ..) = wait_for_end(program)
  assert #(status, output) == #(1, "")
  assert string.starts_with(errors, "pachinko: usage: ")
}

pub fn broken_bounds_exit_1_in_the_order_of_the_specification_test() -> Nil {
  let assert [Ended(status: 1, output: "", errors:, files: [])] =
    run_all([
      ["serve", "--lease-ttl-ms", "-5", "--max-consecutive-expiries", "0"],
    ])
  let assert "pachinko: invalid configuration: " <> broken = errors
  let assert Ok(#(first, second)) = string.split_once(broken, on: ",")
  assert string.contains(first, "--max-consecutive-expiries")
  assert string.contains(second, "--lease-ttl-ms")
}

pub fn help_exits_0_test() -> Nil {
  let assert [top, sub] = run_all([["--help"], ["serve", "-h"]])
  let assert Ended(status: 0, output: "Usage: " <> _, errors: "", files: []) =
    top
  assert sub == top
}

/// The third row of the table. The level makes OTP talk as much as it can.
pub fn an_address_in_use_exits_1_test() -> Nil {
  let first = serve([])
  let port = wait_until_ready(first)
  let address = "127.0.0.1:" <> int.to_string(port)
  assert run_all([["serve", "--listen", address, "--log-level", "trace"]])
    == [
      Ended(
        status: 1,
        output: "",
        errors: "pachinko: cannot listen on "
          <> address
          <> ": the address is in use\n",
        files: [],
      ),
    ]
  signal(first, "TERM")
  assert wait_for_end(first).status == 0
}

/// No variable changes anything: not the one of the Rust service, and not those of
/// Erlang. The service does not start with `no_time_warp` (O33).
pub fn two_programs_run_side_by_side_and_read_no_variable_test() -> Nil {
  let environment = [
    #("RUST_LOG", "trace"),
    #("ERL_FLAGS", "+C no_time_warp"),
    #("ERL_ZFLAGS", "+C no_time_warp"),
    // Here `sed` may fail for a variable that is no text, and there is one.
    #("LC_ALL", "en_US.UTF-8"),
  ]
  let arguments = ["serve", "--listen", "127.0.0.1:0"]
  let first = start(arguments, environment:)
  let second = start(arguments, environment:)
  let ports = list.map([first, second], wait_until_ready)
  let assert [one, other] = ports
  assert one != other
  use #(program, port) <- list.each(list.zip([first, second], ports))
  let socket = connect(port)
  let #(status, _headers, body) = get(socket, "/healthz")
  assert #(status, body) == #(200, "ok")
  assert get(socket, "/readyz").0 == 204
  signal(program, "TERM")
  let Ended(status:, output:, errors:, files:) = wait_for_end(program)
  assert #(status, output, files)
    == #(0, "listening on 127.0.0.1:" <> int.to_string(port) <> "\n", [])
  assert !string.contains(errors, "readyz")
}

/// Erlang would run the file `.erlang` of the user. And it has to be told its time warp
/// mode (O33), although the one that we need is its default today.
pub fn the_vm_gets_its_settings_from_the_launcher_alone_test() -> Nil {
  let program =
    start_with_file(
      ["serve", "--listen", "127.0.0.1:0"],
      name: "cwd/.erlang",
      text: "halt(3).\n",
    )
  let _port = wait_until_ready(program)
  assert string.contains(vm_command(program), " -C multi_time_warp ")
  signal(program, "TERM")
  assert wait_for_end(program).status == 0
}

pub fn an_ipv6_address_is_shown_in_brackets_test() -> Nil {
  let program = start(["serve", "--listen", "[::1]:0"], environment: [])
  let _port = wait_for_port(program, tries: 3000)
  signal(program, "TERM")
  let assert Ended(
    status: 0,
    output: "listening on [::1]:" <> _,
    errors: _,
    files: [],
  ) = wait_for_end(program)
  Nil
}

/// What appears in the log at a level, and at no level above it.
pub fn the_log_obeys_its_level_test() -> Nil {
  let levels = ["error", "warn", "info", "debug", "trace"]
  let programs =
    list.map(levels, fn(level) {
      serve(["--log-level", level, "--sweep-ms", "1"])
    })
  let logs =
    list.map(programs, fn(program) {
      let socket = connect(wait_until_ready(program))
      send(
        socket,
        "PUT /records/p/"
          <> string.repeat("x", times: 200)
          <> "%00 HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\ncontent-length: "
          <> int.to_string(string.length(record))
          <> "\r\n\r\n"
          <> record,
      )
      assert receive_reply(socket).0 == 400
      signal(program, "INT")
      let Ended(status:, output:, errors:, ..) = wait_for_end(program)
      assert status == 0
      let assert [_listening, ""] = string.split(output, on: "\n")
      errors
    })
  let has = fn(text) { list.map(logs, string.contains(_, text)) }
  assert has(" info: a signal asks the service to stop\n")
    == [False, False, True, True, True]
  // The path is cut after 128 bytes (O40).
  let start = "/records/p/" <> string.repeat("x", times: 117)
  assert has(" debug: PUT " <> start <> "...: 400 after ")
    == [False, False, False, True, True]
  // A report of OTP.
  assert has(" info: Supervisor: ") == [False, False, False, True, True]
  assert has(" trace: tick: 0 leases lapsed, 0 discards and 0 dead letters")
    == [False, False, False, False, True]
  // O40.
  assert has("c2VjcmV0") == [False, False, False, False, False]
  assert list.take(logs, 2) == ["", ""]
}

/// OTP would drop all lines but 500 in a second, and not say so. When its handler
/// cannot keep up with the lines, it drops some and says that.
pub fn no_line_is_lost_in_silence_test() -> Nil {
  let program = serve(["--log-level", "debug"])
  let port = wait_until_ready(program)
  // cowboy closes a connection after 1000 requests.
  list.each([1, 2], fn(_connection) {
    let socket = connect(port)
    list.repeat(Nil, times: 750)
    |> list.each(fn(_nil) { get(socket, "/healthz") })
  })
  signal(program, "TERM")
  let Ended(status:, errors:, ..) = wait_for_end(program)
  assert status == 0
  let lines = list.length(string.split(errors, on: "GET /healthz: 200")) - 1
  assert lines == 1500 || string.contains(errors, " notice: Handler default ")
}

/// O70: the queue is worth more than the log.
pub fn a_service_outlives_the_reader_of_its_log_test() -> Nil {
  let #(program, reader) =
    start_with_reader([
      "serve", "--listen", "127.0.0.1:0", "--log-level", "trace", "--sweep-ms",
      "1",
    ])
  let port = wait_until_ready(program)
  let publish = begin_publish(port, "k")
  send(publish, record)
  assert receive_reply(publish).0 == 200
  close_reader(reader)
  // Each request and each tick tries to log.
  let socket = connect(port)
  list.repeat(Nil, times: 100)
  |> list.each(fn(_nil) {
    process.sleep(2)
    assert get(socket, "/healthz").0 == 200
  })
  let #(status, _headers, body) = receive_reply(send_pull(port, "c"))
  assert status == 200
  assert string.contains(body, "c2VjcmV0")
  signal(program, "TERM")
  assert wait_for_end(program).status == 0
}

/// A dump would hold payloads. SIGUSR1 makes the Erlang VM end with one.
pub fn a_crash_of_the_vm_leaves_no_dump_test() -> Nil {
  let program = serve([])
  let _port = wait_until_ready(program)
  let _vm = signal_vm(program, "USR1")
  let Ended(status:, files:, ..) = wait_for_end(program)
  assert status != 0
  assert files == []
}

pub fn a_kill_of_the_launcher_ends_the_vm_test() -> Nil {
  let program = serve([])
  let port = wait_until_ready(program)
  // This signal does nothing. It tells the process id.
  let vm = signal_vm(program, "0")
  assert vm_is_alive(vm)
  signal(program, "KILL")
  let _ended = wait_for_end(program)
  wait_until_false(fn() { vm_is_alive(vm) })
  wait_until_false(fn() { can_connect(port) })
}

fn wait_until_false(question: fn() -> Bool) -> Nil {
  do_wait_until_false(question, tries: 3000)
}

fn do_wait_until_false(question: fn() -> Bool, tries tries: Int) -> Nil {
  use <- bool.guard(when: !question(), return: Nil)
  assert tries > 0
  process.sleep(10)
  do_wait_until_false(question, tries: tries - 1)
}

/// The launcher, when what it needs is not there.
pub fn a_program_that_is_not_built_exits_1_test() -> Nil {
  assert wait_for_end(start_unbuilt(["serve"]))
    == Ended(
      status: 1,
      output: "",
      errors: "the Gleam service is not built; run just gleam-serve\n",
      files: [],
    )
}

pub fn a_start_without_erlang_exits_1_test() -> Nil {
  assert wait_for_end(start_without_erlang(["serve"]))
    == Ended(
      status: 1,
      output: "",
      errors: "there is no Erlang; run just initialize\n",
      files: [],
    )
}

/// Erlang itself would lose such a signal, or die of it.
pub fn a_signal_while_erlang_starts_is_not_lost_test() -> Nil {
  use name <- list.each(["TERM", "INT"])
  let program = start_held(["serve", "--listen", "127.0.0.1:0"], tool: "erl")
  wait_until_false(fn() { !is_held(program) })
  signal(program, name)
  release(program)
  let Ended(status:, errors:, files:, ..) = wait_for_end(program)
  assert #(status, files) == #(0, [])
  assert string.contains(errors, "the service has stopped")
}

/// Then there is no service to stop. The launcher leaves nothing behind, and the
/// files of a test show its folder for temporary files.
pub fn a_signal_before_erlang_starts_ends_the_launcher_test() -> Nil {
  use name <- list.each(["TERM", "INT"])
  let program = start_held(["serve", "--listen", "127.0.0.1:0"], tool: "mktemp")
  wait_until_false(fn() { !is_held(program) })
  signal(program, name)
  release(program)
  assert wait_for_end(program)
    == Ended(status: 0, output: "", errors: "", files: [])
}

/// An idle connection is no reason to wait. The grace is the largest that the flag
/// takes, and no timer of Erlang takes it.
pub fn a_service_without_requests_stops_at_once_test() -> Nil {
  let programs =
    list.map(["TERM", "INT"], fn(name) {
      let program = serve(["--shutdown-grace-ms", "9223372036854775807"])
      #(program, name)
    })
  use #(program, name) <- list.each(programs)
  // cowboy closes an idle connection after 5 seconds, so it is not opened before.
  let idle = connect(wait_until_ready(program))
  // Ctrl-C sends SIGINT to the Erlang VM too, which must leave it to the launcher.
  let _vm = signal_vm(program, "INT")
  assert get(idle, "/readyz").0 == 204
  signal(program, name)
  let Ended(status:, errors:, ..) = wait_for_end(program)
  assert status == 0
  assert rest(idle) == ""
  assert !string.contains(errors, "warning")
}

/// The first window of docs/reference/http-api/shutdown.svg, and O41.
pub fn a_request_in_progress_finishes_test() -> Nil {
  let program = serve(["--shutdown-grace-ms", "60000"])
  let port = wait_until_ready(program)
  let open = connect(port)
  assert get(open, "/readyz").0 == 204
  let publish = begin_publish(port, "k")
  signal(program, "TERM")
  assert wait_for_status(socket: open, status: 503, tries: 1000) == stopping
  wait_until_false(fn() { can_connect(port) })
  signal(program, "TERM")
  signal(program, "INT")
  // The queue still runs, and so does a request that begins now.
  let #(status, _headers, _body) = get(open, "/consumers/c/lease")
  assert status == 204
  send(publish, record)
  let #(status, _headers, body) = receive_reply(publish)
  assert #(status, body) == #(200, "{\"outcome\":\"created\"}")
  let Ended(status:, errors:, ..) = wait_for_end(program)
  assert status == 0
  assert !string.contains(errors, "warning")
}

/// O4: this is no failure. With a grace of 0 there is no first window.
pub fn a_request_that_takes_too_long_is_cut_test() -> Nil {
  let cut = fn(grace, level) {
    let program = serve(["--shutdown-grace-ms", grace, "--log-level", level])
    let publish = begin_publish(wait_until_ready(program), "k")
    signal(program, "TERM")
    assert rest(publish) == ""
    let Ended(status:, errors:, ..) = wait_for_end(program)
    assert status == 0
    errors
  }
  let warning = " warning: the time to finish is over, and requests were cut: 1"
  let assert [line, ""] = string.split(cut("300", "warn"), on: "\n")
  assert string.ends_with(line, warning)
  assert cut("300", "error") == ""
  let log = cut("0", "debug")
  assert string.contains(log, warning)
  assert string.contains(log, " debug: PUT /records/p/k: cut\n")
}

// --------------------------------------------- inside the test runner ---

fn unchanged(settings: Settings) -> Settings {
  settings
}

pub fn a_start_without_its_effects_says_why_test() -> Nil {
  let system = effects.system()
  let run = runner.run(
    arguments: ["serve", "--listen", "127.0.0.1:0"],
    system: _,
  )
  assert run(System(..system, wall_clock: fn() { -1 }))
    == NotStarted("pachinko: the system clock is before 1970")
  assert run(System(..system, random_bytes: fn(_count) { Error(Nil) }))
    == NotStarted("pachinko: the system gives no random bytes")
  let assert NotStarted("pachinko: " <> cause) =
    run(System(..system, time_warp_mode: fn() { effects.NoTimeWarp }))
  assert string.contains(cause, "multi_time_warp")
}

/// The flags come before all else, so this service does not miss its clock.
pub fn a_wrong_flag_is_found_first_test() -> Nil {
  let system = System(..effects.system(), wall_clock: fn() { -1 })
  let assert NotStarted("pachinko: usage: " <> _) =
    runner.run(arguments: ["serve", "--bogus"], system:)
  assert runner.run(arguments: ["serve", "--help"], system:) == serve.HelpWanted
}

/// Returns once the service takes requests for the queue.
fn start_here(
  flags flags: List(String),
  change change: fn(Settings) -> Settings,
) -> Running {
  let running = runner.start(flags:, change:)
  let socket = connect(running.port)
  let _body = wait_for_status(socket:, status: 204, tries: 1000)
  running
}

fn end_of(running: Running) -> serve.Outcome {
  let assert Ok(outcome) = process.receive(running.outcomes, within: 40_000)
  outcome
}

/// A board that does something else for each pull of this consumer.
fn at_pull(
  settings: Settings,
  consumer: String,
  do: fn(board.Board) -> #(board.Board, board.Answer),
) -> Settings {
  Settings(..settings, apply: fn(board, command: Command, now_ms, seed) {
    case command {
      board.Pull(consumer: puller, ..) if puller == consumer -> do(board)
      _ -> settings.apply(board, command, now_ms, seed)
    }
  })
}

fn send_pull(port: Int, consumer: String) -> Socket {
  let socket = connect(port)
  send(
    socket,
    "POST /consumers/"
      <> consumer
      <> "/pull HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\ncontent-length: 11\r\n\r\n{\"limit\":1}",
  )
  socket
}

/// O6: the fourth failure in a minute ends the service, in the same order as a
/// signal does, but with 1.
pub fn a_board_that_fails_too_often_ends_the_service_test() -> Nil {
  let Running(port:, ..) as running =
    start_here(
      flags: ["--shutdown-grace-ms", "60000"],
      change: at_pull(_, "crash", fn(_board) {
        // nolint: avoid_panic -- the crash under test
        panic as "a fault"
      }),
    )
  let open = connect(port)
  let crash = fn() {
    let _body = wait_for_status(socket: open, status: 204, tries: 1000)
    let #(status, _headers, body) = receive_reply(send_pull(port, "crash"))
    assert #(status, string.contains(body, "outcome unknown")) == #(503, True)
  }
  crash()
  crash()
  crash()
  let _body = wait_for_status(socket: open, status: 204, tries: 1000)
  let publish = begin_publish(port, "k")
  crash()
  let _body = wait_for_stopping(open, tries: 1000)
  wait_until_false(fn() { can_connect(port) })
  assert process.receive(running.outcomes, within: 0) == Error(Nil)
  send(publish, record)
  let #(status, _headers, body) = receive_reply(publish)
  assert #(status, body) == #(503, stopping)
  assert end_of(running) == Stopped(status: 1)
}

/// The signal comes with the last failure. Whichever the service hears of first, the
/// board has given up, and a restart would not have helped.
pub fn a_board_that_gives_up_at_a_signal_exits_1_test() -> Nil {
  use _round <- list.each(list.repeat(Nil, times: 20))
  let signals = process.new_subject()
  let running =
    start_here(
      flags: [],
      change: at_pull(_, "crash", fn(_board) {
        let go_on = process.new_subject()
        process.send(signals, go_on)
        process.receive_forever(go_on)
        // nolint: avoid_panic -- the crash under test
        panic as "a fault"
      }),
    )
  let open = connect(running.port)
  let crash = fn(before) {
    let _body = wait_for_status(socket: open, status: 204, tries: 1000)
    let pull = send_pull(running.port, "crash")
    let assert Ok(go_on) = process.receive(signals, within: 30_000)
    before()
    process.send(go_on, Nil)
    receive_reply(pull)
  }
  let nothing = fn() { Nil }
  let _reply = crash(nothing)
  let _reply = crash(nothing)
  let _reply = crash(nothing)
  let logs =
    capture_logs(fn() {
      let _reply = crash(running.signal)
      assert end_of(running) == Stopped(status: 1)
    })
  // One comes from the warden and the other from here, if it did not see the end.
  assert list.contains(logs, #(
      "error",
      "the board does not start again, and the service stops",
    ))
    || list.contains(logs, #(
      "error",
      "the board had failed too often when the service stopped",
    ))
}

/// The board gives up after the last request has ended, and before the service stops
/// it. A large reply that its client does not read keeps the service at that point, and
/// an idle connection closes when it gets there.
pub fn a_board_that_gives_up_while_a_reply_is_sent_exits_1_test() -> Nil {
  let boards = process.new_subject()
  let Running(port:, ..) as running =
    start_here(flags: ["--shutdown-grace-ms", "60000"], change: fn(settings) {
      let settings =
        at_pull(settings, "crash", fn(_board) {
          // nolint: avoid_panic -- the crash under test
          panic as "a fault"
        })
      Settings(..settings, apply: fn(board, command, now_ms, seed) {
        process.send(boards, process.self())
        settings.apply(board, command, now_ms, seed)
      })
    })
  let open = connect(port)
  list.each([1, 2, 3], fn(_failure) {
    let _body = wait_for_status(socket: open, status: 204, tries: 1000)
    assert receive_reply(send_pull(port, "crash")).0 == 503
  })
  let _body = wait_for_status(socket: open, status: 204, tries: 1000)
  let #(puller, payload) = begin_large_reply(port)
  running.signal()
  wait_for_last(open)
  let assert Ok(board) = last(boards)
  let monitor = process.monitor(board)
  process.kill(board)
  let assert Ok(_down) =
    process.new_selector()
    |> process.select_specific_monitor(monitor, fn(down) { down })
    |> process.selector_receive(within: 30_000)
  // The service goes on only when the client has the whole reply.
  assert list.length(string.split(rest(puller), on: payload)) == 11
  assert end_of(running) == Stopped(status: 1)
}

/// The last message that is there now.
fn last(subject: Subject(message)) -> Result(message, Nil) {
  use message <- result.try(process.receive(subject, within: 0))
  result.or(last(subject), Ok(message))
}

/// The board can restart for a moment before it gives up.
fn wait_for_stopping(socket: Socket, tries tries: Int) -> Nil {
  use <- bool.guard(when: get(socket, "/readyz").2 == stopping, return: Nil)
  assert tries > 0
  process.sleep(20)
  wait_for_stopping(socket, tries: tries - 1)
}

/// O32: the pull gets no reply at all.
pub fn a_service_without_lease_ids_ends_test() -> Nil {
  let running =
    start_here(
      flags: [],
      change: at_pull(_, "c", fn(board) {
        let cause = lease_id.TimestampOutOfRange
        #(board, board.Failed(defect: board.LeaseIdSourceFailed(cause:)))
      }),
    )
  assert rest(send_pull(running.port, "c")) == ""
  assert end_of(running) == Stopped(status: 1)
}

/// The second window: a board that does not end is killed, and the status is 1. With
/// a grace of 0 that window is 1 second.
pub fn a_board_that_hangs_is_killed_test() -> Nil {
  let stop = fn(grace_ms) {
    let arrivals = process.new_subject()
    let running =
      start_here(
        flags: ["--shutdown-grace-ms", int.to_string(grace_ms)],
        change: at_pull(_, "hang", fn(_board) {
          process.send(arrivals, Nil)
          process.receive_forever(process.new_subject())
        }),
      )
    let pull = send_pull(running.port, "hang")
    let assert Ok(Nil) = process.receive(arrivals, within: 30_000)
    let began = monotonic_time(millisecond())
    let logs =
      capture_logs(fn() {
        running.signal()
        assert rest(pull) == ""
        assert end_of(running) == Stopped(status: 1)
      })
    assert list.contains(logs, #(
      "error",
      "the service did not stop in time and was killed",
    ))
    monotonic_time(millisecond()) - began
  }
  // Two windows, or one of 1 second. The rest is for a slow machine.
  let took_ms = stop(1000)
  assert took_ms >= 2000 && took_ms < 4500
  let took_ms = stop(0)
  assert took_ms >= 1000 && took_ms < 4500
}

/// The grace is a minute, and the client does not close its side.
pub fn an_idle_connection_closes_at_once_test() -> Nil {
  // cowboy itself would wait for the client for 2 seconds. A slow machine can take as
  // long once, but not each time.
  assert list.any([1, 2, 3], fn(_round) {
    let running =
      start_here(flags: ["--shutdown-grace-ms", "60000"], change: unchanged)
    let idle = connect(running.port)
    assert get(idle, "/readyz").0 == 204
    let began = monotonic_time(millisecond())
    running.signal()
    assert end_of(running) == Stopped(status: 0)
    let took_ms = monotonic_time(millisecond()) - began
    assert rest(idle) == ""
    took_ms < 1500
  })
}

/// This reply comes before the end of the request. If the connection closed while the
/// client still sends, the client would lose the reply.
pub fn an_early_reply_reaches_a_client_that_still_sends_test() -> Nil {
  // The client has 2 seconds, which can be too short once on a slow machine.
  assert list.any([1, 2, 3], fn(_round) {
    let running = start_here(flags: [], change: unchanged)
    let socket = connect(running.port)
    send(
      socket,
      "PUT /records/p/k HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\ncontent-length: 20000000\r\n\r\n",
    )
    // By now the reply has been sent. If not, the test is easier, and still right.
    process.sleep(200)
    running.signal()
    process.sleep(200)
    list.repeat(string.repeat("x", times: 100_000), times: 10)
    |> list.each(send(socket, _))
    let reply = rest(socket)
    assert end_of(running) == Stopped(status: 0)
    string.starts_with(reply, "HTTP/1.1 413 ")
  })
}

/// The reply is larger than what the system keeps for a connection, so it is sent
/// while the client reads it. The handler has ended by then.
pub fn a_reply_on_its_way_is_sent_to_its_end_test() -> Nil {
  let running = start_here(flags: [], change: unchanged)
  let #(puller, payload) = begin_large_reply(running.port)
  running.signal()
  // Longer than a connection has at least to close.
  process.sleep(1000)
  let text = rest(puller)
  assert string.ends_with(text, "}")
  assert list.length(string.split(text, on: payload)) == 11
  assert end_of(running) == Stopped(status: 0)
}

/// O4. With a grace of 0 there is no first window at all.
pub fn a_reply_that_is_cut_is_logged_test() -> Nil {
  let cut = #("warning", "the time to finish is over, and replies were cut")
  // A slow machine can take longer once, but not each time.
  assert list.any([1, 2, 3], fn(_round) {
    let running =
      start_here(flags: ["--shutdown-grace-ms", "0"], change: unchanged)
    let #(puller, payload) = begin_large_reply(running.port)
    let began = monotonic_time(millisecond())
    let logs =
      capture_warnings(fn() {
        running.signal()
        assert end_of(running) == Stopped(status: 0)
      })
    let took_ms = monotonic_time(millisecond()) - began
    assert list.contains(logs, cut)
    assert list.length(string.split(arrived(puller), on: payload)) < 11
    took_ms < 400
  })
}

/// The client has this reply, and only the connection is still open.
pub fn a_reply_that_arrived_is_not_called_cut_test() -> Nil {
  let running =
    start_here(flags: ["--shutdown-grace-ms", "0"], change: unchanged)
  let socket = connect(running.port)
  send(
    socket,
    "PUT /records/p/k HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\ncontent-length: 20000000\r\n\r\n",
  )
  assert receive_reply(socket).0 == 413
  wait_for_last(socket)
  let logs =
    capture_warnings(fn() {
      running.signal()
      assert end_of(running) == Stopped(status: 0)
    })
  assert logs == []
  close(socket)
}

/// The request waits in the inbox of its connection, which is held still. So the
/// connection looks idle, and is not.
pub fn a_request_that_just_arrived_is_not_cut_test() -> Nil {
  let running =
    start_here(flags: ["--shutdown-grace-ms", "10000"], change: unchanged)
  let socket = connect(running.port)
  let idle = connect(running.port)
  assert get(idle, "/healthz").0 == 200
  assert get(socket, "/healthz").0 == 200
  let connection = hold_connection(socket)
  send(socket, "GET /healthz HTTP/1.1\r\nhost: localhost\r\n\r\n")
  wait_for_inbox(connection)
  running.signal()
  // The service closes this one after it has looked at both.
  assert rest(idle) == ""
  let _true = resume(connection)
  assert receive_reply(socket).0 == 200
  assert end_of(running) == Stopped(status: 0)
}

/// O69: no other line names this request.
pub fn a_request_whose_client_leaves_is_in_the_log_test() -> Nil {
  let program = serve(["--log-level", "debug"])
  let publish = begin_publish(wait_until_ready(program), "left")
  close(publish)
  signal(program, "TERM")
  let Ended(status:, errors:, ..) = wait_for_end(program)
  assert status == 0
  assert string.contains(errors, " debug: PUT /records/p/left: begins\n")
}

/// Pulls 10 records with the payload that it returns, and reads only the first line.
fn begin_large_reply(port: Int) -> #(Socket, String) {
  let payload = string.repeat("AAAA", times: 349_000)
  let body = "{\"rank\":1,\"payload\":\"" <> payload <> "\"}"
  let publisher = connect(port)
  list.each(["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"], fn(key) {
    send(
      publisher,
      "PUT /records/p/"
        <> key
        <> " HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\ncontent-length: "
        <> int.to_string(string.length(body))
        <> "\r\n\r\n"
        <> body,
    )
    assert receive_reply(publisher).0 == 200
  })
  let puller = connect(port)
  send(
    puller,
    "POST /consumers/c/pull HTTP/1.1\r\nhost: localhost\r\ncontent-type: application/json\r\ncontent-length: 12\r\n\r\n{\"limit\":10}",
  )
  assert receive_text(puller, 15) == "HTTP/1.1 200 OK"
  #(puller, payload)
}

/// The supervisor starts it again. The port is another one, and the program does not
/// say so on standard output, where a reader expects one line.
pub fn a_listener_that_fails_comes_back_test() -> Nil {
  let Running(port:, ..) as running = start_here(flags: [], change: unchanged)
  let assert [child, _root] = supervisors(port)
  process.kill(child)
  let port = next_port(port)
  assert get(connect(port), "/healthz").0 == 200
  assert process.receive(running.addresses, within: 0) == Error(Nil)
  running.signal()
  assert end_of(running) == Stopped(status: 0)
  wait_until_false(fn() { can_connect(port) })
}

/// O49. The board hangs, so that the service is there for a while after the listener
/// has failed.
pub fn a_listener_that_comes_back_during_a_stop_stays_shut_test() -> Nil {
  let arrivals = process.new_subject()
  let Running(port:, ..) as running =
    start_here(
      flags: ["--shutdown-grace-ms", "2000"],
      change: at_pull(_, "hang", fn(_board) {
        process.send(arrivals, Nil)
        process.receive_forever(process.new_subject())
      }),
    )
  let assert [child, root] = supervisors(port)
  let open = connect(port)
  let _pull = send_pull(port, "hang")
  let assert Ok(Nil) = process.receive(arrivals, within: 30_000)
  running.signal()
  wait_for_stopping(open, tries: 1000)
  // The requests in progress end with the listener, and so does the first window.
  assert next_listener_is_shut(child, root)
  assert end_of(running) == Stopped(status: 1)
}

/// The ticker is the last to start before the service is ready. It asks for its first
/// alarm then, and here that waits for an answer from `/readyz`.
pub fn a_stop_during_the_start_keeps_the_service_from_being_ready_test() -> Nil {
  // The start of the ticker has a limit of 1 second, which a slow machine can pass
  // once.
  assert list.any([1, 2, 3], fn(_round) {
    let ports = process.new_subject()
    let questions = process.new_subject()
    let outcomes = process.new_subject()
    let host =
      serve.Host(
        system: effects.system(),
        on_stop_signal: fn(stop) { stop() },
        on_listening: fn(_level, address) {
          process.send(ports, runner.port_of(address))
        },
        change: fn(settings) {
          let set_alarm = fn(alarm, delay_ms) {
            process.call_forever(questions, fn(reply) { reply })
            settings.effects.set_alarm(alarm, delay_ms)
          }
          let effects = effects.Effects(..settings.effects, set_alarm:)
          Settings(..settings, effects:)
        },
      )
    process.spawn(fn() {
      let arguments = ["serve", "--listen", "127.0.0.1:0"]
      process.send(outcomes, serve.run(arguments:, host:))
    })
    let assert Ok(port) = process.receive(ports, within: 30_000)
    let assert Ok(go_on) = process.receive(questions, within: 30_000)
    let #(_status, _headers, body) = get(connect(port), "/readyz")
    process.send(go_on, Nil)
    let assert Ok(outcome) = process.receive(outcomes, within: 40_000)
    body == stopping && outcome == Stopped(status: 0)
  })
}

/// docs/reference/http-api.md, "Readiness": an ended service task ends the service.
pub fn a_service_that_ends_by_itself_exits_1_test() -> Nil {
  let running = start_here(flags: [], change: unchanged)
  let assert [_child, root] = supervisors(running.port)
  process.kill(root)
  assert end_of(running) == Stopped(status: 1)
}

/// O40: at most 128 bytes, and nothing that a terminal or a reader of lines takes
/// for more than text.
pub fn a_quote_is_short_and_plain_test() -> Nil {
  assert log.quote("/a b~") == "/a b~"
  assert log.quote("a\r\n\u{1b}[1m\u{7f}\\") == "a\\x0D\\x0A\\x1B[1m\\x7F\\x5C"
  assert log.quote("é") == "\\xC3\\xA9"
  let longest = string.repeat("x", times: 128)
  assert log.quote(longest) == longest
  assert log.quote(longest <> "x") == longest <> "..."
}

// ---------------------------------------------------------------- helpers ---

type Program

type Socket

/// Status, headers and body.
type Reply =
  #(Int, List(#(String, String)), String)

fn millisecond() -> Atom {
  atom.create("millisecond")
}

@external(erlang, "erlang", "monotonic_time")
fn monotonic_time(unit: Atom) -> Int

@external(erlang, "pachinko_serve_test_ffi", "start")
fn start(
  arguments: List(String),
  environment environment: List(#(String, String)),
) -> Program

@external(erlang, "pachinko_serve_test_ffi", "start")
fn start_raw(
  arguments: List(BitArray),
  environment environment: List(#(String, String)),
) -> Program

@external(erlang, "pachinko_serve_test_ffi", "start_unbuilt")
fn start_unbuilt(arguments: List(String)) -> Program

@external(erlang, "pachinko_serve_test_ffi", "start_without_erlang")
fn start_without_erlang(arguments: List(String)) -> Program

/// The launcher waits where it calls this tool, until `release`.
@external(erlang, "pachinko_serve_test_ffi", "start_held")
fn start_held(arguments: List(String), tool tool: String) -> Program

@external(erlang, "pachinko_serve_test_ffi", "is_held")
fn is_held(program: Program) -> Bool

@external(erlang, "pachinko_serve_test_ffi", "release")
fn release(program: Program) -> Nil

/// Kills a listener, and returns whether the next one takes no connection.
@external(erlang, "pachinko_serve_test_ffi", "next_listener_is_shut")
fn next_listener_is_shut(listener: Pid, supervisor: Pid) -> Bool

/// The reading end of the pipe that a program logs to.
type Reader

@external(erlang, "pachinko_serve_test_ffi", "start_with_reader")
fn start_with_reader(arguments: List(String)) -> #(Program, Reader)

@external(erlang, "pachinko_serve_test_ffi", "close_reader")
fn close_reader(reader: Reader) -> Nil

@external(erlang, "pachinko_serve_test_ffi", "output")
fn output(program: Program) -> String

@external(erlang, "pachinko_serve_test_ffi", "error_output")
fn error_output(program: Program) -> String

@external(erlang, "pachinko_serve_test_ffi", "signal")
fn signal(program: Program, name: String) -> Nil

/// Starts the program with a file in its folder, which is also the home of its user.
@external(erlang, "pachinko_serve_test_ffi", "start_with_file")
fn start_with_file(
  arguments: List(String),
  name name: String,
  text text: String,
) -> Program

/// The command line of the Erlang VM.
@external(erlang, "pachinko_serve_test_ffi", "vm_command")
fn vm_command(program: Program) -> String

@external(erlang, "pachinko_owner_test_ffi", "capture_logs")
fn capture_logs(run: fn() -> Nil) -> List(#(String, String))

/// The same with warnings, and without the reports of OTP.
@external(erlang, "pachinko_serve_test_ffi", "capture_warnings")
fn capture_warnings(run: fn() -> Nil) -> List(#(String, String))

@external(erlang, "pachinko_raw_http_ffi", "close")
fn close(socket: Socket) -> Nil

/// Sends a signal to the Erlang VM itself, and returns its process id.
@external(erlang, "pachinko_serve_test_ffi", "signal_vm")
fn signal_vm(program: Program, name: String) -> Int

@external(erlang, "pachinko_serve_test_ffi", "vm_is_alive")
fn vm_is_alive(process_id: Int) -> Bool

@external(erlang, "pachinko_serve_test_ffi", "wait")
fn wait(program: Program, within_ms within_ms: Int) -> Ended

/// Waits until this connection is idle, stops the process that serves it, and returns
/// that.
@external(erlang, "pachinko_serve_test_ffi", "hold_connection")
fn hold_connection(socket: Socket) -> process.Pid

@external(erlang, "pachinko_serve_test_ffi", "wait_for_inbox")
fn wait_for_inbox(connection: process.Pid) -> Nil

@external(erlang, "erlang", "resume_process")
fn resume(connection: process.Pid) -> Bool

@external(erlang, "pachinko_serve_test_ffi", "can_connect")
fn can_connect(port: Int) -> Bool

/// The child of the top-level supervisor that listens on this port, and that
/// supervisor.
@external(erlang, "pachinko_serve_test_ffi", "supervisors")
fn supervisors(port: Int) -> List(Pid)

/// Waits for a listener on another port than this one.
@external(erlang, "pachinko_serve_test_ffi", "next_port")
fn next_port(port: Int) -> Int

@external(erlang, "pachinko_raw_http_ffi", "connect")
fn connect(port: Int) -> Socket

@external(erlang, "pachinko_raw_http_ffi", "send")
fn send(socket: Socket, data: String) -> Nil

@external(erlang, "pachinko_raw_http_ffi", "receive_reply")
fn receive_reply(socket: Socket) -> Reply

@external(erlang, "pachinko_raw_http_ffi", "rest")
fn rest(socket: Socket) -> String

@external(erlang, "pachinko_raw_http_ffi", "arrived")
fn arrived(socket: Socket) -> String

@external(erlang, "pachinko_raw_http_ffi", "wait_for_last")
fn wait_for_last(socket: Socket) -> Nil

@external(erlang, "pachinko_serve_test_ffi", "receive_text")
fn receive_text(socket: Socket, bytes: Int) -> String
