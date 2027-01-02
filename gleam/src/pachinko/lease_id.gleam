//// Lease ids: UUID version 7 values that only rise.
//// docs/decisions/0025-caller-contract.md and its figure, 0025/lease-id.svg.

import gleam/bit_array
import gleam/bool
import gleam/int
import gleam/result
import gleam/string

/// Any 128-bit UUID. A caller can name one that Pachinko never issued; that id
/// has the right form and is no active lease (ruling O24).
pub opaque type LeaseId {
  LeaseId(number: Int)
}

/// No id can be made. This is a defect of the id source and no refusal: the
/// service stops for it (docs/reference/http-api.md, "Error codes").
pub type SourceFailure {
  TimestampOutOfRange
  /// The last id is neither 0 nor one that `next` gives, so what follows it is
  /// not known to be above it.
  LastIdInvalid
}

/// 2^48 - 1, the last millisecond that fits in an id.
const last_timestamp = 0xffffffffffff

/// 2^62 - 1, the counter bits after the variant.
const low_counter_bits = 0x3fffffffffffffff

/// 2^74 - 1, all counter bits.
const last_counter = 0x3ffffffffffffffffff

/// 2^64 - 1.
const seed_bits = 0xffffffffffffffff

/// Gives the id of a lease granted at `at_ms`, above `last_id`. `seed` is the
/// 64 random bits that the service draws once when it starts. `last_id` is the
/// number of the last id given, or 0 before the first one.
pub fn next(
  at_ms at_ms: Int,
  seed seed: Int,
  last_id last_id: Int,
) -> Result(LeaseId, SourceFailure) {
  let #(last_ms, counter) = unpack(last_id)
  let is_own =
    last_ms >= 0
    && last_ms <= last_timestamp
    && pack(timestamp: last_ms, counter:) == LeaseId(last_id)
  use <- bool.guard(when: last_id != 0 && !is_own, return: Error(LastIdInvalid))
  use <- bool.guard(
    when: at_ms < 0 || at_ms > last_timestamp,
    return: Error(TimestampOutOfRange),
  )
  // Without `last_id == 0`, a first lease at time 0 would not use the seed.
  use <- bool.guard(
    when: last_id == 0 || at_ms > last_ms,
    return: Ok(first_of(timestamp: at_ms, seed:)),
  )
  use <- bool.guard(
    when: counter < last_counter,
    return: Ok(pack(timestamp: last_ms, counter: counter + 1)),
  )
  use <- bool.guard(
    when: last_ms >= last_timestamp,
    return: Error(TimestampOutOfRange),
  )
  Ok(first_of(timestamp: last_ms + 1, seed:))
}

/// The first id of a millisecond: its counter is a zero bit, the seed and nine
/// zero bits, so that at least 2^73 more ids fit into the millisecond.
fn first_of(timestamp timestamp: Int, seed seed: Int) -> LeaseId {
  let counter = int.bitwise_shift_left(int.bitwise_and(seed, seed_bits), 9)
  pack(timestamp:, counter:)
}

fn pack(timestamp timestamp: Int, counter counter: Int) -> LeaseId {
  let high_counter = int.bitwise_shift_right(counter, 62)
  let low_counter = int.bitwise_and(counter, low_counter_bits)
  LeaseId(
    int.bitwise_shift_left(timestamp, 80)
    + int.bitwise_shift_left(7, 76)
    + int.bitwise_shift_left(high_counter, 64)
    + int.bitwise_shift_left(2, 62)
    + low_counter,
  )
}

fn unpack(number: Int) -> #(Int, Int) {
  let high_counter = int.bitwise_and(int.bitwise_shift_right(number, 64), 0xfff)
  let low_counter = int.bitwise_and(number, low_counter_bits)
  #(
    int.bitwise_shift_right(number, 80),
    int.bitwise_shift_left(high_counter, 62) + low_counter,
  )
}

/// The id as a 128-bit number. Ids compare as their numbers do.
pub fn to_int(id: LeaseId) -> Int {
  id.number
}

/// Takes the number back, if it fits in 128 bits.
pub fn from_int(number: Int) -> Result(LeaseId, Nil) {
  let fits = number >= 0 && int.bitwise_shift_right(number, 128) == 0
  use <- bool.guard(when: !fits, return: Error(Nil))
  Ok(LeaseId(number))
}

/// Prints the 36-character lower-case form.
pub fn to_string(id: LeaseId) -> String {
  let digits =
    int.to_base16(id.number)
    |> string.lowercase
    |> string.pad_start(to: 32, with: "0")
  let group = fn(at: Int, length: Int) -> String {
    string.slice(from: digits, at_index: at, length:)
  }
  [group(0, 8), group(8, 4), group(12, 4), group(16, 4), group(20, 12)]
  |> string.join(with: "-")
}

/// Reads the form that `to_string` prints, and no other.
pub fn parse(text: String) -> Result(LeaseId, Nil) {
  case <<text:utf8>> {
    <<
      a:bytes-size(8),
      "-",
      b:bytes-size(4),
      "-",
      c:bytes-size(4),
      "-",
      d:bytes-size(4),
      "-",
      e:bytes-size(12),
    >> -> {
      let digits = <<a:bits, b:bits, c:bits, d:bits, e:bits>>
      use <- bool.guard(when: !lower_hex(digits), return: Error(Nil))
      use digits <- result.try(bit_array.to_string(digits))
      int.base_parse(digits, 16) |> result.map(LeaseId)
    }
    _ -> Error(Nil)
  }
}

fn lower_hex(digits: BitArray) -> Bool {
  case digits {
    <<digit, rest:bytes>>
      if digit >= 0x30 && digit <= 0x39 || digit >= 0x61 && digit <= 0x66
    -> lower_hex(rest)
    <<>> -> True
    _ -> False
  }
}
