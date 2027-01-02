import gleam/int
import gleam/list
import gleam/string
import pachinko/lease_id.{type LeaseId}
import qcheck

// The layout comes from docs/decisions/0025/lease-id.svg: 48 bits of
// milliseconds, version 7, 12 counter bits, variant 10, 62 counter bits. A new
// millisecond starts the counter from a zero bit, the 64 seed bits and nine zero
// bits. The expected texts were packed by a Python script from that figure.

const last_millisecond = 281_474_976_710_655

// The id of the batch in docs/reference/http-api.md, "Replies". Its lease of five
// minutes expires at 1762501066784.
const example = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"

const example_granted_at = 1_762_500_766_784

const example_seed = 0x986c626e0606039c

pub fn the_example_of_the_http_api_has_the_layout_test() -> Nil {
  assert next(at_ms: example_granted_at, seed: example_seed, last_id: 0)
    == example
}

pub fn a_new_millisecond_starts_from_the_seed_test() -> Nil {
  // The seed's bits are 1010 0101 ..., so a shift by one bit would show.
  assert next(at_ms: 2, seed: 0xa5a5a5a5a5a5a5a5, last_id: 0)
    == "00000000-0002-752d-8b4b-4b4b4b4b4a00"
  let last_id = number("00000000-0001-7fff-bfff-ffffffffffff")
  assert next(at_ms: 2, seed: 0xa5a5a5a5a5a5a5a5, last_id:)
    == "00000000-0002-752d-8b4b-4b4b4b4b4a00"
}

pub fn the_guard_bit_stays_zero_for_the_largest_seed_test() -> Nil {
  assert next(at_ms: 0, seed: 0xffffffffffffffff, last_id: 0)
    == "00000000-0000-77ff-bfff-fffffffffe00"
}

pub fn a_seed_has_64_bits_test() -> Nil {
  // More bits would reach the timestamp, so they do not count.
  assert next(at_ms: 2, seed: 0x1a5a5a5a5a5a5a5a5, last_id: 0)
    == "00000000-0002-752d-8b4b-4b4b4b4b4a00"
  assert next(at_ms: 0, seed: -1, last_id: 0)
    == "00000000-0000-77ff-bfff-fffffffffe00"
}

pub fn the_first_id_at_time_0_starts_from_the_seed_test() -> Nil {
  assert next(at_ms: 0, seed: 0, last_id: 0)
    == "00000000-0000-7000-8000-000000000000"
}

pub fn the_same_millisecond_adds_one_test() -> Nil {
  // The seed is another one, because the counter goes on from the last id.
  assert next(at_ms: example_granted_at, seed: 1, last_id: number(example))
    == "019a5d3b-6c40-74c3-98c4-dc0c0c073801"
}

pub fn a_clock_that_goes_back_keeps_the_last_timestamp_test() -> Nil {
  assert next(at_ms: 0, seed: example_seed, last_id: number(example))
    == "019a5d3b-6c40-74c3-98c4-dc0c0c073801"
}

pub fn the_counter_carries_over_the_variant_bits_test() -> Nil {
  let last_id = number("00000000-0001-7000-bfff-ffffffffffff")
  assert next(at_ms: 1, seed: 0, last_id:)
    == "00000000-0001-7001-8000-000000000000"
}

pub fn a_full_counter_steps_to_the_next_millisecond_test() -> Nil {
  // The next millisecond is a new one, so it starts from the seed.
  let last_id = number("00000000-0001-7fff-bfff-ffffffffffff")
  assert next(at_ms: 1, seed: 0xa5a5a5a5a5a5a5a5, last_id:)
    == "00000000-0002-752d-8b4b-4b4b4b4b4a00"
  assert next(at_ms: 0, seed: 0xa5a5a5a5a5a5a5a5, last_id:)
    == "00000000-0002-752d-8b4b-4b4b4b4b4a00"
}

pub fn a_time_outside_48_bits_gives_no_id_test() -> Nil {
  let failure = Error(lease_id.TimestampOutOfRange)
  assert lease_id.next(at_ms: -1, seed: 0, last_id: 0) == failure
  assert lease_id.next(at_ms: -1, seed: 0, last_id: number(example)) == failure
  assert lease_id.next(at_ms: last_millisecond + 1, seed: 0, last_id: 0)
    == failure
  assert lease_id.next(
      at_ms: last_millisecond + 1,
      seed: 0,
      last_id: number(example),
    )
    == failure
  assert next(at_ms: last_millisecond, seed: 0, last_id: 0)
    == "ffffffff-ffff-7000-8000-000000000000"
}

pub fn a_step_past_48_bits_gives_no_id_test() -> Nil {
  let last_id = number("ffffffff-ffff-7fff-bfff-ffffffffffff")
  assert lease_id.next(at_ms: last_millisecond, seed: 0, last_id:)
    == Error(lease_id.TimestampOutOfRange)
  assert lease_id.next(at_ms: 0, seed: 0, last_id:)
    == Error(lease_id.TimestampOutOfRange)
}

pub fn a_last_id_of_another_source_gives_no_id_test() -> Nil {
  // Too wide, negative, version 15, version 4, and no RFC 9562 variant. The id
  // after the third would be below it.
  let last_ids = [
    0x100000000000000000000000000000000,
    -1,
    number("00000000-0001-f000-8000-000000000000"),
    number("f47ac10b-58cc-4372-a567-0e02b2c3d479"),
    number("00000000-0001-7000-c000-000000000000"),
  ]
  assert list.map(last_ids, fn(last_id) {
      lease_id.next(at_ms: 0, seed: 0, last_id:)
    })
    == list.repeat(Error(lease_id.LastIdInvalid), times: 5)
}

pub fn any_lower_case_uuid_parses_and_prints_as_sent_test() -> Nil {
  // Version 7, version 4, no RFC 9562 variant, and the Nil and Max UUIDs (O24).
  let texts = [
    example, "f47ac10b-58cc-4372-a567-0e02b2c3d479",
    "019a5d3b-6c40-74c3-08c4-dc0c0c073800",
    "00000000-0000-0000-0000-000000000000",
    "ffffffff-ffff-ffff-ffff-ffffffffffff",
  ]
  assert list.map(texts, fn(text) { lease_id.to_string(parsed(text)) }) == texts
}

pub fn any_other_form_is_refused_test() -> Nil {
  let refused = [
    "", "019A5D3B-6C40-74C3-98C4-DC0C0C073800",
    "019a5d3b-6c40-74c3-98c4-dc0c0c07380",
    "019a5d3b-6c40-74c3-98c4-dc0c0c0738000", "019a5d3b6c4074c398c4dc0c0c073800",
    "019a5d3b6-c40-74c3-98c4-dc0c0c073800",
    "019a5d3b-6c40-74c3-98c4-dc0c0c07380g",
    "+19a5d3b-6c40-74c3-98c4-dc0c0c073800",
    "{19a5d3b-6c40-74c3-98c4-dc0c0c07380}",
    " 19a5d3b-6c40-74c3-98c4-dc0c0c073800",
    "019a5d3b-6c40-74c3-98c4-dc0c0c0738é",
    "019a5d3b_6c40_74c3_98c4_dc0c0c073800",
    "------------------------------------",
  ]
  assert list.filter(refused, fn(text) { lease_id.parse(text) != Error(Nil) })
    == []
}

pub fn an_id_converts_to_its_number_and_back_test() -> Nil {
  // From Python: int("019a5d3b6c4074c398c4dc0c0c073800", 16).
  assert lease_id.to_int(parsed(example)) == 0x019a5d3b6c4074c398c4dc0c0c073800
  assert lease_id.from_int(0x019a5d3b6c4074c398c4dc0c0c073800)
    == Ok(parsed(example))
  assert lease_id.from_int(-1) == Error(Nil)
  assert lease_id.from_int(0x100000000000000000000000000000000) == Error(Nil)
}

// LeaseIdsNeverReused: one service has one seed, and its clock may stand still,
// go back or jump. Some services start above a saved last id with little room in
// its counter, so that the walk also crosses a millisecond by itself.
pub fn lease_ids_never_reused_property_test() -> Nil {
  let services =
    qcheck.tuple3(
      qcheck.bounded_int(from: 0, to: 0xffffffff),
      qcheck.from_generators(qcheck.return(0), [
        qcheck.return(number("00000000-0005-7fff-bfff-fffffffffffd")),
      ]),
      qcheck.list_from(qcheck.bounded_int(from: 0, to: 10)),
    )
  use #(half_seed, last_id, times) <- qcheck.run(
    qcheck.default_config() |> qcheck.with_seed(qcheck.seed(20_270_102)),
    services,
  )
  let seed = half_seed * 0x100000001
  let _last_id =
    list.fold(over: times, from: last_id, with: fn(last_id, at_ms) {
      let assert Ok(id) = lease_id.next(at_ms:, seed:, last_id:)
      assert lease_id.to_int(id) > last_id
      // Version 7 and variant 10, at their places in the text.
      let text = lease_id.to_string(id)
      assert string.slice(from: text, at_index: 14, length: 1) == "7"
      assert list.contains(
        ["8", "9", "a", "b"],
        string.slice(from: text, at_index: 19, length: 1),
      )
      // Never stamped before the time of the claim.
      assert lease_id.to_int(id) >= int.bitwise_shift_left(at_ms, 80)
      lease_id.to_int(id)
    })
  Nil
}

fn next(at_ms at_ms: Int, seed seed: Int, last_id last_id: Int) -> String {
  let assert Ok(id) = lease_id.next(at_ms:, seed:, last_id:)
  lease_id.to_string(id)
}

fn number(text: String) -> Int {
  lease_id.to_int(parsed(text))
}

fn parsed(text: String) -> LeaseId {
  let assert Ok(id) = lease_id.parse(text)
  id
}
