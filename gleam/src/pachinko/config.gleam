//// The command line of `pachinko serve`. docs/reference/configuration.md,
//// "Service flags", and the rulings O25 and O26.

import gleam/bool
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

const defaults =
  Config(
    listen: Ipv4Address(host: "127.0.0.1", port: 8080),
    lease_ttl_ms: lease_ttl,
    max_consecutive_expiries:,
    max_pull_batch:,
    discard_ttl_ms: discard_ttl,
    dead_letter_ttl_ms: dead_letter_ttl,
    max_batch_rows: 1000,
    max_payload_bytes: 1_048_576,
    max_body_bytes: 16_777_216,
    request_timeout_ms: 30_000,
    shutdown_grace_ms: 5000,
    sweep_ms: 1000,
    log_level: LogInfo,
  )

/// Reads the arguments after the program's name.
pub fn parse(arguments: List(String)) -> Result(Command, StartFailure) {
  case arguments {
    ["--help"] | ["-h"] -> Ok(Help)
    ["--help", extra, ..] | ["-h", extra, ..] -> Error(unknown_argument(extra))
    ["serve", ..rest] ->
      parse_serve(arguments: rest, onto: defaults, help: False)
    [other, ..] ->
      Error(UsageError("unknown subcommand " <> other <> ", expected serve"))
    [] -> Error(UsageError("missing subcommand, expected serve"))
  }
}

/// Reads the value of each flag where it stands, also of one that a later flag
/// replaces (O52). The bounds wait for the end, and count for the last value only.
fn parse_serve(
  arguments arguments: List(String),
  onto config: Config,
  help help: Bool,
) -> Result(Command, StartFailure) {
  case arguments {
    [] if help -> Ok(Help)
    [] -> {
      use _ <- result.try(check_service_limits(config))
      use _ <- result.map(check_bounds(config))
      Serve(config)
    }
    ["--help", ..rest] | ["-h", ..rest] ->
      parse_serve(arguments: rest, onto: config, help: True)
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
        return: Error(unknown_argument(argument)),
      )
      use <- bool.guard(
        when: value == "",
        return: Error(UsageError(flag <> " needs a value")),
      )
      use config <- result.try(
        set(in: config, flag:, to: value)
        |> result.map_error(fn(expected) {
          UsageError(flag <> " must be " <> expected.text <> ", got " <> value)
        }),
      )
      parse_serve(arguments: rest, onto: config, help:)
    }
  }
}

fn unknown_argument(argument: String) -> StartFailure {
  UsageError("unknown argument " <> argument)
}

/// What the value of a flag must be.
type Expected {
  Expected(text: String)
}

fn set(
  in config: Config,
  flag flag: String,
  to value: String,
) -> Result(Config, Expected) {
  case flag {
    "--listen" -> {
      use listen <- result.map(parse_listen(value))
      Config(..config, listen:)
    }
    "--log-level" -> {
      use log_level <- result.map(parse_log_level(value))
      Config(..config, log_level:)
    }
    _ -> {
      use number <- result.map(parse_number(value))
      set_number(in: config, flag:, to: number)
    }
  }
}

fn set_number(in config: Config, flag flag: String, to number: Int) -> Config {
  case flag {
    "--lease-ttl-ms" -> Config(..config, lease_ttl_ms: number)
    "--max-consecutive-expiries" ->
      Config(..config, max_consecutive_expiries: number)
    "--max-pull-batch" -> Config(..config, max_pull_batch: number)
    "--discard-ttl-ms" -> Config(..config, discard_ttl_ms: number)
    "--dead-letter-ttl-ms" -> Config(..config, dead_letter_ttl_ms: number)
    "--max-batch-rows" -> Config(..config, max_batch_rows: number)
    "--max-payload-bytes" -> Config(..config, max_payload_bytes: number)
    "--max-body-bytes" -> Config(..config, max_body_bytes: number)
    "--request-timeout-ms" -> Config(..config, request_timeout_ms: number)
    "--shutdown-grace-ms" -> Config(..config, shutdown_grace_ms: number)
    "--sweep-ms" -> Config(..config, sweep_ms: number)
    _ -> config
  }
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
  text != "" && holds_only(<<text:utf8>>, is_digit)
}

fn is_digit(byte: Int) -> Bool {
  byte >= 0x30 && byte <= 0x39
}

fn holds_only(text: BitArray, allowed: fn(Int) -> Bool) -> Bool {
  case text {
    <<byte, rest:bytes>> -> allowed(byte) && holds_only(rest, allowed)
    _ -> True
  }
}

fn parse_listen(text: String) -> Result(ListenAddress, Expected) {
  let parts = case text {
    "[" <> rest -> {
      use #(host, port) <- result.try(string.split_once(rest, on: "]:"))
      use <- bool.guard(when: !is_ipv6(host), return: Error(Nil))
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

// Erlang's parsers take a sign before a number, and a zone such as %en0, which they
// then ignore. So the characters are checked first.

fn is_ipv4(host: String) -> Bool {
  let allowed = fn(byte: Int) -> Bool { is_digit(byte) || byte == 0x2e }
  holds_only(<<host:utf8>>, allowed)
  && result.is_ok(parse_ipv4(charlist.from_string(host)))
}

fn is_ipv6(host: String) -> Bool {
  let allowed = fn(byte: Int) -> Bool {
    // Digits and the colon, the dot, A to F and a to f.
    byte >= 0x30
    && byte <= 0x3a
    || byte == 0x2e
    || byte >= 0x41
    && byte <= 0x46
    || byte >= 0x61
    && byte <= 0x66
  }
  holds_only(<<host:utf8>>, allowed)
  && result.is_ok(parse_ipv6(charlist.from_string(host)))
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
