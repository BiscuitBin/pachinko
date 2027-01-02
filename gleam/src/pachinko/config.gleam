//// The command line of `pachinko serve`. docs/reference/configuration.md,
//// "Service flags", and the rulings O25 and O26.

import gleam/bool
import gleam/dict.{type Dict}
import gleam/erlang/charlist.{type Charlist}
import gleam/int
import gleam/list
import gleam/result
import gleam/string
import pachinko/rank

// The five figures of `config` in docs/specs/pachinko.allium, under the same
// names. Durations are milliseconds.

pub const lease_ttl = 300_000

pub const max_consecutive_expiries = 3

pub const max_pull_batch = 100

pub const discard_ttl = 43_200_000

pub const dead_letter_ttl = 43_200_000

pub type Config {
  Config(
    listen: ListenAddress,
    lease_ttl_ms: Int,
    max_consecutive_expiries: Int,
    max_pull_batch: Int,
    discard_ttl_ms: Int,
    dead_letter_ttl_ms: Int,
    max_batch_rows: Int,
    max_payload_bytes: Int,
    max_body_bytes: Int,
    request_timeout_ms: Int,
    shutdown_grace_ms: Int,
    sweep_ms: Int,
    log_level: LogLevel,
  )
}

/// `host` is a valid address, without the brackets that IPv6 has on the command
/// line. Port 0 picks a free port.
pub type ListenAddress {
  Ipv4Address(host: String, port: Int)
  Ipv6Address(host: String, port: Int)
}

pub type LogLevel {
  LogError
  LogWarn
  LogInfo
  LogDebug
  LogTrace
}

pub type Command {
  Serve(Config)
  /// Print `usage` to standard output and exit 0.
  Help
}

/// Why the service does not start. It prints `failure_message` to standard error
/// and exits with `failure_exit_status`.
pub type StartFailure {
  UsageError(message: String)
  /// Every broken bound, in the order of the specification.
  InvalidConfiguration(broken_bounds: List(ConfigBound))
}

/// docs/specs/pachinko.allium, `ConfigBound`.
pub type ConfigBound {
  ExpiryLimitPositive
  PullBatchPositive
  LeaseTtlNonNegative
  DiscardTtlNonNegative
  DeadLetterTtlNonNegative
}

pub const failure_exit_status = 1

const flags = [
  "--listen", "--lease-ttl-ms", "--max-consecutive-expiries", "--max-pull-batch",
  "--discard-ttl-ms", "--dead-letter-ttl-ms", "--max-batch-rows",
  "--max-payload-bytes", "--max-body-bytes", "--request-timeout-ms",
  "--shutdown-grace-ms", "--sweep-ms", "--log-level",
]

/// Reads the arguments after the program's name.
pub fn parse(arguments: List(String)) -> Result(Command, StartFailure) {
  case arguments {
    ["--help", ..] | ["-h", ..] -> Ok(Help)
    ["serve", ..rest] -> parse_serve(rest, values: dict.new())
    [other, ..] ->
      Error(UsageError("unknown subcommand " <> other <> ", expected serve"))
    [] -> Error(UsageError("missing subcommand, expected serve"))
  }
}

/// Collects the text of each flag, where the last one wins, and then reads it.
fn parse_serve(
  arguments: List(String),
  values values: Dict(String, String),
) -> Result(Command, StartFailure) {
  case arguments {
    [] -> read_config(values) |> result.map(Serve)
    ["--help", ..] | ["-h", ..] -> Ok(Help)
    [argument, ..rest] -> {
      let #(flag, value, rest) = case
        string.split_once(argument, on: "="),
        rest
      {
        Ok(#(flag, value)), _ -> #(flag, value, rest)
        Error(Nil), [value, ..rest] -> #(argument, value, rest)
        Error(Nil), [] -> #(argument, "", [])
      }
      use <- bool.guard(
        when: !list.contains(flags, flag),
        return: Error(UsageError("unknown argument " <> argument)),
      )
      use <- bool.guard(
        when: value == "",
        return: Error(UsageError(flag <> " needs a value")),
      )
      parse_serve(rest, values: dict.insert(values, flag, value))
    }
  }
}

fn read_config(values: Dict(String, String)) -> Result(Config, StartFailure) {
  let number = fn(flag: String, default: Int) -> Result(Int, StartFailure) {
    read_flag(values, flag:, default:, with: parse_number)
  }
  use listen <- result.try(read_flag(
    values,
    flag: "--listen",
    default: Ipv4Address(host: "127.0.0.1", port: 8080),
    with: parse_listen,
  ))
  use lease_ttl_ms <- result.try(number("--lease-ttl-ms", lease_ttl))
  use max_consecutive_expiries <- result.try(number(
    "--max-consecutive-expiries",
    max_consecutive_expiries,
  ))
  use max_pull_batch <- result.try(number("--max-pull-batch", max_pull_batch))
  use discard_ttl_ms <- result.try(number("--discard-ttl-ms", discard_ttl))
  use dead_letter_ttl_ms <- result.try(number(
    "--dead-letter-ttl-ms",
    dead_letter_ttl,
  ))
  use max_batch_rows <- result.try(number("--max-batch-rows", 1000))
  use max_payload_bytes <- result.try(number("--max-payload-bytes", 1_048_576))
  use max_body_bytes <- result.try(number("--max-body-bytes", 16_777_216))
  use request_timeout_ms <- result.try(number("--request-timeout-ms", 30_000))
  use shutdown_grace_ms <- result.try(number("--shutdown-grace-ms", 5000))
  use sweep_ms <- result.try(number("--sweep-ms", 1000))
  use log_level <- result.try(read_flag(
    values,
    flag: "--log-level",
    default: LogInfo,
    with: parse_log_level,
  ))
  let config =
    Config(
      listen:,
      lease_ttl_ms:,
      max_consecutive_expiries:,
      max_pull_batch:,
      discard_ttl_ms:,
      dead_letter_ttl_ms:,
      max_batch_rows:,
      max_payload_bytes:,
      max_body_bytes:,
      request_timeout_ms:,
      shutdown_grace_ms:,
      sweep_ms:,
      log_level:,
    )
  use _ <- result.try(check_service_limits(config))
  use _ <- result.map(check_bounds(config))
  config
}

/// A reader of a flag's text answers, where it fails, what the flag must be.
fn read_flag(
  values: Dict(String, String),
  flag flag: String,
  default default: a,
  with reader: fn(String) -> Result(a, Expected),
) -> Result(a, StartFailure) {
  case dict.get(values, flag) {
    Ok(text) ->
      reader(text)
      |> result.map_error(fn(expected) {
        UsageError(flag <> " must be " <> expected.text <> ", got " <> text)
      })
    Error(Nil) -> Ok(default)
  }
}

type Expected {
  Expected(text: String)
}

/// Each number is bounded as a rank is, to signed 64 bits (O25). Most flags have
/// a higher minimum, which is a later check.
fn parse_number(text: String) -> Result(Int, Expected) {
  let digits = string.remove_prefix(text, matching: "-")
  case is_digits(digits), int.parse(text) {
    True, Ok(number) -> {
      let in_range = rank.valid_rank(number)
      use <- bool.guard(
        when: !in_range,
        return: Error(Expected("from -2^63 to 2^63 - 1")),
      )
      Ok(number)
    }
    _, _ -> Error(Expected("a whole number"))
  }
}

fn is_digits(text: String) -> Bool {
  text != ""
  && list.all(string.to_graphemes(text), string.contains("0123456789", _))
}

fn parse_listen(text: String) -> Result(ListenAddress, Expected) {
  let parts = case text {
    "[" <> rest -> {
      use #(host, port) <- result.try(string.split_once(rest, on: "]:"))
      // The library takes a zone such as %en0 and then ignores it.
      use <- bool.guard(
        when: string.contains(host, "%") || !is_ipv6(host),
        return: Error(Nil),
      )
      result.map(parse_port(port), Ipv6Address(host, _))
    }
    _ -> {
      use #(host, port) <- result.try(string.split_once(text, on: ":"))
      use <- bool.guard(when: !is_ipv4(host), return: Error(Nil))
      result.map(parse_port(port), Ipv4Address(host, _))
    }
  }
  result.replace_error(
    parts,
    Expected(
      "an IPv4 address or an IPv6 address in brackets, a colon and a port",
    ),
  )
}

fn parse_port(text: String) -> Result(Int, Nil) {
  use <- bool.guard(when: !is_digits(text), return: Error(Nil))
  use port <- result.try(int.parse(text))
  use <- bool.guard(when: port > 65_535, return: Error(Nil))
  Ok(port)
}

fn is_ipv4(host: String) -> Bool {
  result.is_ok(parse_ipv4(charlist.from_string(host)))
}

fn is_ipv6(host: String) -> Bool {
  result.is_ok(parse_ipv6(charlist.from_string(host)))
}

/// An address as Erlang holds it, and the reason that a text is none. Nothing
/// here looks inside either.
type IpAddress

type NoAddress

@external(erlang, "inet", "parse_ipv4strict_address")
fn parse_ipv4(text: Charlist) -> Result(IpAddress, NoAddress)

@external(erlang, "inet", "parse_ipv6strict_address")
fn parse_ipv6(text: Charlist) -> Result(IpAddress, NoAddress)

fn parse_log_level(text: String) -> Result(LogLevel, Expected) {
  case text {
    "error" -> Ok(LogError)
    "warn" -> Ok(LogWarn)
    "info" -> Ok(LogInfo)
    "debug" -> Ok(LogDebug)
    "trace" -> Ok(LogTrace)
    _ -> Error(Expected("error, warn, info, debug or trace"))
  }
}

fn check_service_limits(config: Config) -> Result(Nil, StartFailure) {
  let limits = [
    #("--max-batch-rows", config.max_batch_rows, 1),
    #("--max-payload-bytes", config.max_payload_bytes, 1),
    #("--max-body-bytes", config.max_body_bytes, least_body_bytes(config)),
    #("--request-timeout-ms", config.request_timeout_ms, 1),
    #("--shutdown-grace-ms", config.shutdown_grace_ms, 0),
    #("--sweep-ms", config.sweep_ms, 1),
  ]
  use #(flag, value, minimum) <- list.try_each(limits)
  use <- bool.guard(when: value >= minimum, return: Ok(Nil))
  Error(UsageError(
    flag
    <> " must be at least "
    <> int.to_string(minimum)
    <> ", got "
    <> int.to_string(value),
  ))
}

/// Room for the largest payload in base64 and the JSON around it.
fn least_body_bytes(config: Config) -> Int {
  { config.max_payload_bytes + 2 } / 3 * 4 + 90
}

fn check_bounds(config: Config) -> Result(Nil, StartFailure) {
  let bounds = [
    #(ExpiryLimitPositive, config.max_consecutive_expiries >= 1),
    #(PullBatchPositive, config.max_pull_batch >= 1),
    #(LeaseTtlNonNegative, config.lease_ttl_ms >= 0),
    #(DiscardTtlNonNegative, config.discard_ttl_ms >= 0),
    #(DeadLetterTtlNonNegative, config.dead_letter_ttl_ms >= 0),
  ]
  case list.filter(bounds, fn(bound) { !bound.1 }) {
    [] -> Ok(Nil)
    broken ->
      Error(InvalidConfiguration(list.map(broken, fn(bound) { bound.0 })))
  }
}

pub fn failure_message(failure: StartFailure) -> String {
  case failure {
    UsageError(message:) -> "pachinko: usage: " <> message
    InvalidConfiguration(broken_bounds:) ->
      "pachinko: invalid configuration: "
      <> string.join(list.map(broken_bounds, describe_bound), with: ", ")
  }
}

fn describe_bound(bound: ConfigBound) -> String {
  case bound {
    ExpiryLimitPositive -> "--max-consecutive-expiries must be at least 1"
    PullBatchPositive -> "--max-pull-batch must be at least 1"
    LeaseTtlNonNegative -> "--lease-ttl-ms must be at least 0"
    DiscardTtlNonNegative -> "--discard-ttl-ms must be at least 0"
    DeadLetterTtlNonNegative -> "--dead-letter-ttl-ms must be at least 0"
  }
}

/// What `--help` prints.
pub fn usage() -> String {
  "Usage: pachinko serve [FLAG VALUE | FLAG=VALUE]...\n\nFlags:\n  "
  <> string.join(flags, with: "\n  ")
  <> "\n"
}
