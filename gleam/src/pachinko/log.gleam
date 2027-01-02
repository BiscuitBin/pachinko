//// The log of the program, one line of plain text for each event, on standard
//// error. Reports of OTP go the same way and obey the same level. Before `open`,
//// and in tests, the log is that of OTP with its own settings.
////
//// No message may hold a payload or a `trace_context` (Oracle ruling O40).

import gleam/bit_array
import gleam/int
import gleam/string
import pachinko/config.{
  type LogLevel, LogDebug, LogError, LogInfo, LogTrace, LogWarn,
}

/// The levels of OTP, which has none for `trace`.
type OtpLevel {
  Error
  Warning
  Info
  Debug
}

/// From now on nothing is logged, until `open`. A start that fails says why by
/// itself, and the reports of OTP about it would come before that.
@external(erlang, "pachinko_serve_ffi", "hold_log")
pub fn hold() -> Nil

/// From now on messages of this level and the graver ones are logged.
pub fn open(level: LogLevel) -> Nil {
  let otp_level = case level {
    LogError -> Error
    LogWarn -> Warning
    LogInfo -> Info
    LogDebug | LogTrace -> Debug
  }
  open_log(level: otp_level, is_trace: level == LogTrace)
}

pub fn error(message: String) -> Nil {
  log(Error, message)
}

pub fn warn(message: String) -> Nil {
  log(Warning, message)
}

pub fn info(message: String) -> Nil {
  log(Info, message)
}

/// Makes the message only if it is logged.
pub fn debug(message: fn() -> String) -> Nil {
  log_lazily(is_trace: False, message:)
}

/// Makes the message only if it is logged.
pub fn trace(message: fn() -> String) -> Nil {
  log_lazily(is_trace: True, message:)
}

/// What a client chose, fit for the log: at most 128 bytes of it, and each byte that
/// is no printable ASCII character as `\xNN`.
pub fn quote(text: String) -> String {
  let bytes = <<text:utf8>>
  case bytes {
    <<start:bytes-size(128), _, _:bytes>> -> escape(start, "") <> "..."
    _ -> escape(bytes, "")
  }
}

fn escape(bytes: BitArray, done: String) -> String {
  case bytes {
    <<byte, rest:bytes>> -> {
      let is_plain = byte >= 0x20 && byte <= 0x7e && byte != 0x5c
      let text = case is_plain, bit_array.to_string(<<byte>>) {
        True, Ok(character) -> character
        _, _ -> "\\x" <> string.pad_start(int.to_base16(byte), to: 2, with: "0")
      }
      escape(rest, done <> text)
    }
    _ -> done
  }
}

@external(erlang, "pachinko_serve_ffi", "open_log")
fn open_log(level level: OtpLevel, is_trace is_trace: Bool) -> Nil

@external(erlang, "pachinko_serve_ffi", "log")
fn log(level: OtpLevel, message: String) -> Nil

@external(erlang, "pachinko_serve_ffi", "log_lazily")
fn log_lazily(is_trace is_trace: Bool, message message: fn() -> String) -> Nil
