import gleam/int
import gleam/list
import gleam/string
import pachinko/config.{
  type Config, type StartFailure, Config, Help, InvalidConfiguration,
  Ipv4Address, Ipv6Address, Serve, UsageError,
}

// Flags: docs/reference/configuration.md, "Service flags", and the rulings O25
// and O26. Bounds: docs/specs/pachinko.allium, RefuseStartInvalidConfig.

pub fn the_five_defaults_are_those_of_the_specification_test() -> Nil {
  // The block `config` of docs/specs/pachinko.allium: 5.minutes, 3, 100,
  // 12.hours and 12.hours.
  assert config.lease_ttl == 5 * 60 * 1000
  assert config.max_consecutive_expiries == 3
  assert config.max_pull_batch == 100
  assert config.discard_ttl == 12 * 60 * 60 * 1000
  assert config.dead_letter_ttl == 12 * 60 * 60 * 1000
}

pub fn each_flag_has_the_default_of_its_table_test() -> Nil {
  assert config.parse(["serve"])
    == Ok(
      Serve(Config(
        listen: Ipv4Address(host: "127.0.0.1", port: 8080),
        lease_ttl_ms: 300_000,
        max_consecutive_expiries: 3,
        max_pull_batch: 100,
        discard_ttl_ms: 43_200_000,
        dead_letter_ttl_ms: 43_200_000,
        max_batch_rows: 1000,
        max_payload_bytes: 1_048_576,
        max_body_bytes: 16_777_216,
        request_timeout_ms: 30_000,
        shutdown_grace_ms: 5000,
        sweep_ms: 1000,
        log_level: config.LogInfo,
      )),
    )
}

/// Each numeric flag with its minimum and how the configuration holds it.
fn numeric_flags() -> List(#(String, Int, fn(Config) -> Int)) {
  [
    #("--lease-ttl-ms", 0, fn(config: Config) { config.lease_ttl_ms }),
    #("--max-consecutive-expiries", 1, fn(config: Config) {
      config.max_consecutive_expiries
    }),
    #("--max-pull-batch", 1, fn(config: Config) { config.max_pull_batch }),
    #("--discard-ttl-ms", 0, fn(config: Config) { config.discard_ttl_ms }),
    #("--dead-letter-ttl-ms", 0, fn(config: Config) {
      config.dead_letter_ttl_ms
    }),
    #("--max-batch-rows", 1, fn(config: Config) { config.max_batch_rows }),
    #("--max-payload-bytes", 1, fn(config: Config) { config.max_payload_bytes }),
    #("--request-timeout-ms", 1, fn(config: Config) {
      config.request_timeout_ms
    }),
    #("--shutdown-grace-ms", 0, fn(config: Config) { config.shutdown_grace_ms }),
    #("--sweep-ms", 1, fn(config: Config) { config.sweep_ms }),
  ]
}

pub fn each_flag_takes_its_minimum_test() -> Nil {
  use #(flag, minimum, value) <- list.each(numeric_flags())
  let text = case minimum {
    0 -> "0"
    _ -> "1"
  }
  assert value(served([flag, text])) == minimum
  // The value reaches its own field, and the other form of a flag works.
  assert value(served([flag <> "=77"])) == 77
}

pub fn a_service_limit_below_its_minimum_is_a_usage_error_test() -> Nil {
  let below = [
    #("--max-batch-rows", "0"),
    #("--max-payload-bytes", "0"),
    #("--request-timeout-ms", "0"),
    #("--shutdown-grace-ms", "-1"),
    #("--sweep-ms", "0"),
  ]
  use #(flag, value) <- list.each(below)
  assert_usage(arguments: [flag, value], naming: flag)
}

pub fn a_specification_value_below_its_minimum_is_an_invalid_configuration_test() -> Nil {
  let below = [
    #("--max-consecutive-expiries", "0", config.ExpiryLimitPositive),
    #("--max-pull-batch", "0", config.PullBatchPositive),
    #("--lease-ttl-ms", "-1", config.LeaseTtlNonNegative),
    #("--discard-ttl-ms", "-1", config.DiscardTtlNonNegative),
    #(
      "--dead-letter-ttl-ms",
      "-9223372036854775808",
      config.DeadLetterTtlNonNegative,
    ),
  ]
  use #(flag, value, bound) <- list.each(below)
  let failure = failed([flag, value])
  assert failure == InvalidConfiguration([bound])
  let message = config.failure_message(failure)
  assert string.starts_with(message, "pachinko: invalid configuration: ")
  assert string.contains(message, flag)
}

pub fn every_broken_bound_is_listed_in_the_order_of_the_specification_test() -> Nil {
  let failure =
    failed([
      "--dead-letter-ttl-ms=-1", "--discard-ttl-ms=-1", "--lease-ttl-ms=-1",
      "--max-pull-batch=-1", "--max-consecutive-expiries=-1",
    ])
  assert failure
    == InvalidConfiguration([
      config.ExpiryLimitPositive,
      config.PullBatchPositive,
      config.LeaseTtlNonNegative,
      config.DiscardTtlNonNegative,
      config.DeadLetterTtlNonNegative,
    ])
  let flags =
    config.failure_message(failure)
    |> string.split(on: " ")
    |> list.filter(string.starts_with(_, "--"))
  assert flags
    == [
      "--max-consecutive-expiries", "--max-pull-batch", "--lease-ttl-ms",
      "--discard-ttl-ms", "--dead-letter-ttl-ms",
    ]
}

pub fn a_body_must_have_room_for_the_largest_payload_test() -> Nil {
  // ceil(max_payload_bytes / 3) * 4 + 90, worked out by hand.
  let least = [
    #("1048576", "1398194", "1398193"),
    #("1", "94", "93"),
    #("2", "94", "93"),
    #("3", "94", "93"),
    #("4", "98", "97"),
    #("3000", "4090", "4089"),
  ]
  use #(payload, enough, too_few) <- list.each(least)
  let limits = fn(body: String) -> List(String) {
    ["--max-payload-bytes", payload, "--max-body-bytes", body]
  }
  let config = served(limits(enough))
  assert int.to_string(config.max_body_bytes) == enough
  assert_usage(arguments: limits(too_few), naming: "--max-body-bytes")
}

pub fn a_larger_payload_limit_needs_a_larger_body_limit_test() -> Nil {
  // The default of 16777216 no longer fits.
  assert_usage(
    arguments: ["--max-payload-bytes", "16777216"],
    naming: "--max-body-bytes",
  )
}

pub fn a_value_outside_64_bits_is_an_overflow_test() -> Nil {
  use #(flag, _minimum, _value) <- list.each([
    #("--max-body-bytes", 0, fn(config: Config) { config.max_body_bytes }),
    ..numeric_flags()
  ])
  assert_usage(arguments: [flag, "9223372036854775808"], naming: flag)
  assert_usage(arguments: [flag, "-9223372036854775809"], naming: flag)
}

pub fn the_largest_64_bit_value_is_taken_test() -> Nil {
  assert served(["--lease-ttl-ms", "9223372036854775807"]).lease_ttl_ms
    == 9_223_372_036_854_775_807
}

pub fn a_value_that_is_no_whole_number_is_refused_test() -> Nil {
  let values = [
    "", "x", "1.0", "1e3", " 1", "1 ", "0x10", "1_000", "+1", "-", "--1", "١",
  ]
  use value <- list.each(values)
  assert_usage(arguments: ["--sweep-ms", value], naming: "--sweep-ms")
}

pub fn a_repeated_flag_takes_its_last_value_test() -> Nil {
  assert served(["--sweep-ms", "5", "--sweep-ms=6"]).sweep_ms == 6
  // Only the last value has to keep the bounds (O52).
  assert served(["--sweep-ms", "0", "--sweep-ms", "6"]).sweep_ms == 6
  assert served(["--lease-ttl-ms=-1", "--lease-ttl-ms=6"]).lease_ttl_ms == 6
  assert_usage(
    arguments: ["--sweep-ms", "6", "--sweep-ms", "0"],
    naming: "--sweep-ms",
  )
}

pub fn every_value_of_a_repeated_flag_must_parse_test() -> Nil {
  // O52, for a bad value, an overflow and a missing value before a good one.
  use bad <- list.each(["x", "9223372036854775808", "--bogus", ""])
  assert_usage(
    arguments: ["--sweep-ms=" <> bad, "--sweep-ms", "6"],
    naming: "--sweep-ms",
  )
  assert_usage(
    arguments: ["--sweep-ms", "6", "--sweep-ms=" <> bad],
    naming: "--sweep-ms",
  )
}

pub fn each_kind_of_flag_may_be_repeated_test() -> Nil {
  let config =
    served([
      "--listen=1.2.3.4:1", "--log-level=debug", "--listen=[::1]:2",
      "--log-level=warn",
    ])
  assert config.listen == Ipv6Address("::1", 2)
  assert config.log_level == config.LogWarn
  assert_usage(
    arguments: ["--listen=x", "--listen=1.2.3.4:1"],
    naming: "--listen",
  )
  assert_usage(
    arguments: ["--log-level=x", "--log-level=warn"],
    naming: "--log-level",
  )
}

pub fn a_flag_number_has_ascii_digits_and_maybe_a_minus_test() -> Nil {
  // O53.
  assert served(["--sweep-ms", "007"]).sweep_ms == 7
  assert served(["--lease-ttl-ms", "-0"]).lease_ttl_ms == 0
}

pub fn a_flag_needs_a_value_test() -> Nil {
  assert_usage(arguments: ["--sweep-ms"], naming: "--sweep-ms")
  assert_usage(arguments: ["--sweep-ms="], naming: "--sweep-ms")
  // A flag takes what follows it, whatever that is (O26).
  assert_usage(
    arguments: ["--lease-ttl-ms", "--sweep-ms"],
    naming: "--lease-ttl-ms",
  )
}

pub fn what_is_no_flag_is_refused_test() -> Nil {
  use argument <- list.each([
    "--bogus", "--bogus=1", "--Sweep-Ms", "-v", "--", "extra", "sweep-ms", "",
    "--help=1",
  ])
  assert_usage(arguments: [argument, "1"], naming: argument)
}

pub fn a_usage_error_wins_over_an_invalid_configuration_test() -> Nil {
  assert_usage(
    arguments: ["--lease-ttl-ms", "-1", "--sweep-ms", "0"],
    naming: "--sweep-ms",
  )
}

pub fn a_bad_value_wins_over_a_service_limit_test() -> Nil {
  assert_usage(
    arguments: ["--max-batch-rows", "0", "--sweep-ms", "x"],
    naming: "--sweep-ms",
  )
}

pub fn the_subcommand_is_serve_test() -> Nil {
  use arguments <- list.each([[], ["server"], ["--sweep-ms", "1", "serve"]])
  let assert Error(failure) = config.parse(arguments)
  assert string.starts_with(
    config.failure_message(failure),
    "pachinko: usage: ",
  )
}

pub fn help_is_no_failure_test() -> Nil {
  use arguments <- list.each([
    ["--help"],
    ["-h"],
    ["serve", "--help"],
    ["serve", "--sweep-ms", "5", "-h"],
  ])
  assert config.parse(arguments) == Ok(Help)
}

pub fn help_with_a_bad_argument_is_a_usage_error_test() -> Nil {
  use arguments <- list.each([
    ["--help", "extra"],
    ["-h", "extra"],
    ["serve", "--help", "extra"],
    ["serve", "-h", "--sweep-ms", "extra"],
    ["serve", "extra", "--help"],
  ])
  let assert Error(failure) = config.parse(arguments)
  let message = config.failure_message(failure)
  assert string.starts_with(message, "pachinko: usage: ")
  assert string.contains(message, "extra")
}

pub fn the_usage_names_each_flag_test() -> Nil {
  let usage = config.usage()
  let flags = [
    "--listen",
    "--max-body-bytes",
    "--log-level",
    ..list.map(numeric_flags(), fn(row) { row.0 })
  ]
  assert list.filter(flags, fn(flag) { !string.contains(usage, flag) }) == []
}

pub fn listen_takes_an_ip_address_and_a_port_test() -> Nil {
  let addresses = [
    #("0.0.0.0:0", Ipv4Address("0.0.0.0", 0)),
    #("192.168.1.20:65535", Ipv4Address("192.168.1.20", 65_535)),
    #("[::1]:8080", Ipv6Address("::1", 8080)),
    #("[::]:80", Ipv6Address("::", 80)),
    #("[2001:db8::a:1]:80", Ipv6Address("2001:db8::a:1", 80)),
  ]
  use #(text, address) <- list.each(addresses)
  assert served(["--listen", text]).listen == address
}

pub fn any_other_address_is_refused_test() -> Nil {
  use address <- list.each([
    "", ":", ":8080", "127.0.0.1", "127.0.0.1:", "127.0.0.1:65536",
    "127.0.0.1:-1", "127.0.0.1:+1", "127.0.0.1:http", "127.0.0.1:80:80",
    "localhost:8080", "example.com:80", "127.1:80", "256.0.0.1:80",
    "1.2.3.4.5:80", "0177.0.0.1:80", "::1:8080", "[::1]", "[::1]:", "[::1:80",
    "[::1]80", "[127.0.0.1]:80", "[fe80::1%en0]:80",
    // A combining mark must not hide the zone.
    "[fe80::1%\u{301}]:80", "[fe80::1%]:80",
    // Octets and groups have no sign.
    "+1.2.3.4:0", "1.2.3.+4:0", "-0.0.0.0:0", "[::ffff:1.2.3.+4]:0", "[::+1]:0",
    "[::-1]:0", "１.2.3.4:0", "1.2.3.4\u{301}:0", "[:::]:80", "[]:80",
    " 127.0.0.1:80", "é:80",
  ])
  assert_usage(arguments: ["--listen", address], naming: "--listen")
}

pub fn a_log_level_is_lower_case_test() -> Nil {
  let levels = [
    #("error", config.LogError),
    #("warn", config.LogWarn),
    #("info", config.LogInfo),
    #("debug", config.LogDebug),
    #("trace", config.LogTrace),
  ]
  list.each(levels, fn(row) {
    assert served(["--log-level", row.0]).log_level == row.1
  })
  use level <- list.each(["INFO", "Info", "warning", "0", ""])
  assert_usage(arguments: ["--log-level", level], naming: "--log-level")
}

pub fn a_start_failure_exits_1_test() -> Nil {
  assert config.failure_exit_status == 1
}

fn served(flags: List(String)) -> Config {
  let assert Ok(Serve(config)) = config.parse(["serve", ..flags])
  config
}

fn failed(flags: List(String)) -> StartFailure {
  let assert Error(failure) = config.parse(["serve", ..flags])
  failure
}

fn assert_usage(arguments flags: List(String), naming name: String) -> Nil {
  let failure = failed(flags)
  let assert UsageError(_message) = failure
  let message = config.failure_message(failure)
  assert string.starts_with(message, "pachinko: usage: ")
  assert string.contains(message, name)
}
