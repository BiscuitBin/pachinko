import gleam/erlang/process.{type Pid}
import gleam/otp/static_supervisor as supervisor
import pachinko/listener

/// Oracle ruling O51: no route answers 500.
pub fn a_crash_answers_503_not_ready_test() -> Nil {
  let starts = process.new_subject()
  let assert Ok(supervisor) =
    supervisor.new(supervisor.OneForOne)
    |> supervisor.add(listener.supervised(
      host: "127.0.0.1",
      port: 0,
      on_start: fn(started) { process.send(starts, started) },
      // nolint: avoid_panic -- the crash under test
      handle: fn(_request) { panic as "a crash on purpose" },
    ))
    |> supervisor.start
  let assert Ok(Ok(port)) = process.receive(starts, within: 5000)
  let reply = exchange(port, "GET / HTTP/1.1\r\nhost: localhost\r\n\r\n")
  stop(supervisor.pid)
  assert reply
    == #(
      503,
      [
        #("connection", "close"),
        #("content-length", "48"),
        #("content-type", "application/json"),
      ],
      "{\"error\":\"not_ready\",\"message\":\"internal error\"}",
    )
}

@external(erlang, "gen_server", "stop")
fn stop(supervisor: Pid) -> Nil

@external(erlang, "pachinko_test_ffi", "ask")
fn exchange(
  port: Int,
  request: String,
) -> #(Int, List(#(String, String)), String)
