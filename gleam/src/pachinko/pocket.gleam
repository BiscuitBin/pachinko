//// One pocket as an immutable value: a key, a place in line, its records in
//// order, and the highest rank at which each key has left.
////
//// It does what `crates/pocket/specs/pocket.allium` and
//// `crates/record-queue/specs/record-queue.allium` say, and is the `PocketWork`
//// that `docs/specs/pachinko.allium` asks for. It knows no lease, no consumer
//// and no clock, and never reads a payload or a note.
////
//// Each operation returns the new pocket, or a refusal. After a refusal the
//// caller still has the pocket it called with, so nothing has changed.
////
//// Compare pockets through their views, not with `==`: the same records can
//// stand in a differently shaped tree.

import gleam/bool
import gleam/dict.{type Dict}
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/result

/// A pocket whose records carry a `payload`, and whose nacks carry a `note`.
pub opaque type Pocket(payload, note) {
  Pocket(
    key: String,
    parked: Bool,
    /// The place in line. Only a queued or a held pocket has one.
    position: Option(Int),
    /// Where to find the record of each key, which is in one of the two lines.
    slots: Dict(String, Slot),
    queued: Line(Version(payload)),
    held: Line(Held(payload, note)),
    /// For each key that has left, the rank at which it last did.
    remembered: Dict(String, Int),
  )
}

/// A record's line, and its position there, which is not that of the pocket.
type Slot {
  InQueue(position: Int)
  InHold(position: Int)
}

type Version(payload) {
  Version(rank: Int, payload: payload)
}

/// A record in the hold. `record` stays as it was handed out, whatever is
/// published meanwhile.
type Held(payload, note) {
  Held(record: HeldRecord(payload, note), deferred: Option(Deferred(payload)))
}

/// The newest version that waits behind a held one. `arrival` is the number of
/// the first version that waited there.
type Deferred(payload) {
  Deferred(arrival: Int, version: Version(payload))
}

/// What an accepted publish did to the record.
pub type PublishOutcome {
  NewKey
  Superseded
  Stale
}

/// Why a version left without being acked.
pub type ShedReason {
  ShedSuperseded
  ShedStale
  ShedNacked
}

/// What has been said of a held record.
pub type Mark {
  Unsettled
  Acked
  Nacked
}

/// Where a pocket goes when its hold ends.
pub type Place {
  /// It stays at its position.
  Keep
  /// It moves to this position.
  Move(position: Int)
  /// It leaves the line until a publish revives it.
  Park
}

/// What became of a pocket when its hold ended.
pub type PocketFate {
  Queued
  Idle
  Parked
}

/// Why a pocket refused a call.
pub type Refusal {
  /// The rank is no signed 64-bit integer.
  RankOutOfRange
  /// The number is no signed 64-bit integer, or the call could need the one
  /// after the last of them.
  NumberOutOfRange
  /// The rank equals the highest that the pocket has accepted for this key.
  EqualRank
  /// The pocket is idle or parked, so it hands out no records.
  PocketNotClaimable
  /// The pocket has no open hold.
  NotHeld
  /// The pocket has an open hold, but does not hold this record.
  RecordNotHeld
  /// The held record already has the other mark.
  MarkConflict
}

/// A version that the pocket gives back and keeps no copy of.
pub type ShedVersion(payload, note) {
  ShedVersion(
    key: String,
    rank: Int,
    payload: payload,
    reason: ShedReason,
    /// The note of the first nack, and `None` for any other reason.
    note: Option(note),
  )
}

/// A record as a pull hands it out.
pub type BatchRecord(payload) {
  BatchRecord(
    key: String,
    rank: Int,
    payload: payload,
    /// Always `Unsettled`.
    mark: Mark,
  )
}

/// A record in the open hold, at the rank and payload that a pull handed out.
pub type HeldRecord(payload, note) {
  HeldRecord(
    key: String,
    rank: Int,
    payload: payload,
    mark: Mark,
    /// The note of the first nack, and `None` for any other mark.
    note: Option(note),
  )
}

pub type CreateAnswer {
  CreateAnswer(
    /// How many numbers were used, starting with the one offered. Always 2.
    used: Int,
  )
}

pub type PublishAnswer(payload, note) {
  PublishAnswer(
    outcome: PublishOutcome,
    /// The version that the publish shed, which is the new one if it is stale.
    shed: Option(ShedVersion(payload, note)),
    /// Whether the publish put an idle or a parked pocket back in line.
    revived: Bool,
    /// How many numbers were used, starting with the one offered: 0, 1 or 2.
    used: Int,
  )
}

pub type EndHoldAnswer(payload, note) {
  EndHoldAnswer(
    fate: PocketFate,
    /// In the order of the held records.
    shed: List(ShedVersion(payload, note)),
  )
}

/// Records in order: by position, then by the code points of the key. Erlang's
/// `gb_trees` compares a position as a number and a key byte by byte, which is
/// code point order in UTF-8.
///
/// Each call but the list costs a logarithm, averaged over many calls. An
/// insert now and then rebuilds a part of the tree, or all of it. The slowest
/// one measured took 4.8 ms, at 82,077 records.
type Line(record)

@external(erlang, "gb_trees", "empty")
fn empty_line() -> Line(record)

@external(erlang, "gb_trees", "is_empty")
fn is_empty(line: Line(record)) -> Bool

/// Crashes if there is a record at the place.
@external(erlang, "gb_trees", "insert")
fn insert(
  place: #(Int, String),
  record: record,
  line: Line(record),
) -> Line(record)

/// Crashes if there is no record at the place, as does `replace`.
@external(erlang, "gb_trees", "get")
fn at(place: #(Int, String), line: Line(record)) -> record

@external(erlang, "gb_trees", "update")
fn replace(
  place: #(Int, String),
  record: record,
  line: Line(record),
) -> Line(record)

/// Crashes if the line is empty.
@external(erlang, "gb_trees", "take_smallest")
fn take_first(line: Line(record)) -> #(#(Int, String), record, Line(record))

@external(erlang, "gb_trees", "to_list")
fn in_order(line: Line(record)) -> List(#(#(Int, String), record))

const lowest_number = -9_223_372_036_854_775_808

const last_number = 9_223_372_036_854_775_807

// --- Operations -------------------------------------------------------------

/// Creates a pocket with its first record. The pocket takes the number offered,
/// and the record the one after it.
pub fn create(
  key key: String,
  next_number next_number: Int,
  record_key record_key: String,
  rank rank: Int,
  payload payload: payload,
) -> Result(#(Pocket(payload, note), CreateAnswer), Refusal) {
  let empty =
    Pocket(
      key:,
      parked: False,
      position: None,
      slots: dict.new(),
      queued: empty_line(),
      held: empty_line(),
      remembered: dict.new(),
    )
  use Nil <- result.map(check_publish(pocket: empty, rank:, next_number:))
  let pocket =
    Pocket(..empty, position: Some(next_number))
    |> enqueue(
      position: next_number + 1,
      key: record_key,
      version: Version(rank:, payload:),
    )
  #(pocket, CreateAnswer(used: 2))
}

/// Publishes a version, judged by the highest rank ever accepted for its key.
/// The record takes the number offered, if it needs one, and a pocket that the
/// publish revives takes the next.
pub fn publish(
  pocket pocket: Pocket(payload, note),
  record_key record_key: String,
  rank rank: Int,
  next_number next_number: Int,
  payload payload: payload,
) -> Result(#(Pocket(payload, note), PublishAnswer(payload, note)), Refusal) {
  use Nil <- result.try(check_publish(pocket:, rank:, next_number:))
  let version = Version(rank:, payload:)
  case highest_rank(pocket:, key: record_key) {
    Ok(highest) if rank == highest -> Error(EqualRank)
    Ok(highest) if rank < highest -> {
      let shed =
        Some(shed_by_publish(key: record_key, version:, reason: ShedStale))
      let answer = PublishAnswer(outcome: Stale, shed:, revived: False, used: 0)
      Ok(#(pocket, answer))
    }
    Ok(_) | Error(Nil) ->
      pocket
      |> store(key: record_key, version:, arrival: next_number)
      |> revive(next_number:)
      |> Ok
  }
}

/// Hands out up to `limit` queued records, oldest first, and opens a hold or
/// adds to the open one. A limit below 1 hands out nothing and opens no hold.
pub fn pull(
  pocket pocket: Pocket(payload, note),
  limit limit: Int,
) -> Result(#(Pocket(payload, note), List(BatchRecord(payload))), Refusal) {
  case pocket.position {
    None -> Error(PocketNotClaimable)
    Some(_) -> Ok(hand_out(pocket:, limit:, handed_out: []))
  }
}

/// Marks a held record as done. It stays held until the hold ends.
pub fn ack(
  pocket pocket: Pocket(payload, note),
  record_key record_key: String,
) -> Result(Pocket(payload, note), Refusal) {
  mark(pocket:, key: record_key, mark: Acked, note: None)
}

/// Marks a held record as failed. It stays held until the hold ends, and a
/// second nack keeps the note of the first, even if that had none.
pub fn nack(
  pocket pocket: Pocket(payload, note),
  record_key record_key: String,
  note note: Option(note),
) -> Result(Pocket(payload, note), Refusal) {
  mark(pocket:, key: record_key, mark: Nacked, note:)
}

/// Ends the hold, settles each held record by its mark, and places the pocket.
pub fn end_hold(
  pocket pocket: Pocket(payload, note),
  place place: Place,
) -> Result(#(Pocket(payload, note), EndHoldAnswer(payload, note)), Refusal) {
  use Nil <- result.try(case place {
    Move(position:) -> check_number(position)
    Keep | Park -> Ok(Nil)
  })
  use <- bool.guard(when: !is_held(pocket), return: Error(NotHeld))
  let held = in_order(pocket.held)
  let settled =
    list.fold(held, Pocket(..pocket, held: empty_line()), settle_record)
  let #(placed, fate) = case place, record_count(settled) {
    Park, _ -> #(Pocket(..settled, parked: True, position: None), Parked)
    Keep, 0 | Move(_), 0 -> #(Pocket(..settled, position: None), Idle)
    Keep, _ -> #(settled, Queued)
    Move(position:), _ -> #(Pocket(..settled, position: Some(position)), Queued)
  }
  let shed = list.filter_map(held, fn(entry) { shed_by_end(entry.1) })
  Ok(#(placed, EndHoldAnswer(fate:, shed:)))
}

// --- Views ------------------------------------------------------------------

/// The key that names the pocket.
pub fn key(pocket: Pocket(payload, note)) -> String {
  pocket.key
}

/// The place in line of a queued or a held pocket.
pub fn position(pocket: Pocket(payload, note)) -> Option(Int) {
  pocket.position
}

/// Whether the pocket waits in line with records to hand out.
pub fn is_queued(pocket: Pocket(payload, note)) -> Bool {
  !pocket.parked && !is_held(pocket) && record_count(pocket) > 0
}

/// Whether the pocket has an open hold.
pub fn is_held(pocket: Pocket(payload, note)) -> Bool {
  !is_empty(pocket.held)
}

/// Whether the pocket has no records, and is not parked.
pub fn is_idle(pocket: Pocket(payload, note)) -> Bool {
  !pocket.parked && record_count(pocket) == 0
}

/// Whether the pocket left the line with `Park`, and nothing revived it since.
pub fn is_parked(pocket: Pocket(payload, note)) -> Bool {
  pocket.parked
}

/// How many records the pocket has, queued and held.
pub fn record_count(pocket: Pocket(payload, note)) -> Int {
  dict.size(pocket.slots)
}

/// How many keys have a remembered rank. For information only.
pub fn remembered_rank_count(pocket: Pocket(payload, note)) -> Int {
  dict.size(pocket.remembered)
}

/// The records in the open hold, oldest first.
pub fn held_records(
  pocket: Pocket(payload, note),
) -> List(HeldRecord(payload, note)) {
  list.map(in_order(pocket.held), fn(entry) { { entry.1 }.record })
}

// --- Checks -----------------------------------------------------------------

/// A rank comes first and then a number, as the specification asks of code
/// that takes integers wider than 64 bits. Only a pocket out of line can need
/// the number after the one offered.
fn check_publish(
  pocket pocket: Pocket(payload, note),
  rank rank: Int,
  next_number next_number: Int,
) -> Result(Nil, Refusal) {
  use <- bool.guard(when: !in_range(rank), return: Error(RankOutOfRange))
  use Nil <- result.try(check_number(next_number))
  case pocket.position {
    None if next_number == last_number -> Error(NumberOutOfRange)
    None | Some(_) -> Ok(Nil)
  }
}

fn check_number(number: Int) -> Result(Nil, Refusal) {
  use <- bool.guard(when: !in_range(number), return: Error(NumberOutOfRange))
  Ok(Nil)
}

fn in_range(number: Int) -> Bool {
  lowest_number <= number && number <= last_number
}

// --- Publish ----------------------------------------------------------------

/// The rank of the key's newest version, held or not. Without a record, the
/// rank at which the key last left.
fn highest_rank(
  pocket pocket: Pocket(payload, note),
  key key: String,
) -> Result(Int, Nil) {
  case dict.get(pocket.slots, key) {
    Error(Nil) -> dict.get(pocket.remembered, key)
    Ok(InQueue(position:)) -> Ok(at(#(position, key), pocket.queued).rank)
    Ok(InHold(position:)) -> Ok(newest_rank(at(#(position, key), pocket.held)))
  }
}

fn newest_rank(held: Held(payload, note)) -> Int {
  case held.deferred {
    Some(deferred) -> deferred.version.rank
    None -> held.record.rank
  }
}

/// Stores a version that ranks above all earlier ones of its key. The answer is
/// that of a pocket in line.
fn store(
  pocket pocket: Pocket(payload, note),
  key key: String,
  version version: Version(payload),
  arrival arrival: Int,
) -> #(Pocket(payload, note), PublishAnswer(payload, note)) {
  let #(pocket, outcome, replaced) = case dict.get(pocket.slots, key) {
    Error(Nil) -> #(
      enqueue(pocket:, position: arrival, key:, version:),
      NewKey,
      None,
    )
    Ok(InQueue(position:)) -> {
      let place = #(position, key)
      let queued = replace(place, version, pocket.queued)
      let replaced = Some(at(place, pocket.queued))
      #(Pocket(..pocket, queued:), Superseded, replaced)
    }
    Ok(InHold(position:)) -> {
      let place = #(position, key)
      let held = at(place, pocket.held)
      let #(arrival, replaced) = case held.deferred {
        Some(Deferred(arrival:, version:)) -> #(arrival, Some(version))
        None -> #(arrival, None)
      }
      let deferred = Some(Deferred(arrival:, version:))
      let held = replace(place, Held(..held, deferred:), pocket.held)
      #(Pocket(..pocket, held:), Superseded, replaced)
    }
  }
  let #(shed, used) = case replaced {
    Some(old) -> #(
      Some(shed_by_publish(key:, version: old, reason: ShedSuperseded)),
      0,
    )
    None -> #(None, 1)
  }
  #(pocket, PublishAnswer(outcome:, shed:, revived: False, used:))
}

/// Puts an idle or a parked pocket back in line, at the number after those that
/// the record used.
fn revive(
  published published: #(Pocket(payload, note), PublishAnswer(payload, note)),
  next_number next_number: Int,
) -> #(Pocket(payload, note), PublishAnswer(payload, note)) {
  let #(pocket, answer) = published
  case pocket.position {
    Some(_) -> published
    None -> #(
      Pocket(..pocket, position: Some(next_number + answer.used), parked: False),
      PublishAnswer(..answer, revived: True, used: answer.used + 1),
    )
  }
}

fn shed_by_publish(
  key key: String,
  version version: Version(payload),
  reason reason: ShedReason,
) -> ShedVersion(payload, note) {
  let Version(rank:, payload:) = version
  ShedVersion(key:, rank:, payload:, reason:, note: None)
}

/// Puts a record in the queue, which has none at that place.
fn enqueue(
  pocket pocket: Pocket(payload, note),
  position position: Int,
  key key: String,
  version version: Version(payload),
) -> Pocket(payload, note) {
  Pocket(
    ..pocket,
    slots: dict.insert(pocket.slots, key, InQueue(position:)),
    queued: insert(#(position, key), version, pocket.queued),
  )
}

// --- Hold -------------------------------------------------------------------

/// `handed_out` is the batch so far, newest first.
fn hand_out(
  pocket pocket: Pocket(payload, note),
  limit limit: Int,
  handed_out handed_out: List(BatchRecord(payload)),
) -> #(Pocket(payload, note), List(BatchRecord(payload))) {
  use <- bool.lazy_guard(
    when: limit < 1 || is_empty(pocket.queued),
    return: fn() { #(pocket, list.reverse(handed_out)) },
  )
  let #(place, Version(rank:, payload:), queued) = take_first(pocket.queued)
  let #(position, key) = place
  let record = HeldRecord(key:, rank:, payload:, mark: Unsettled, note: None)
  let pocket =
    Pocket(
      ..pocket,
      slots: dict.insert(pocket.slots, key, InHold(position:)),
      queued:,
      held: insert(place, Held(record:, deferred: None), pocket.held),
    )
  let handed_out = [
    BatchRecord(key:, rank:, payload:, mark: Unsettled),
    ..handed_out
  ]
  hand_out(pocket:, limit: limit - 1, handed_out:)
}

/// The first mark stands, with its note.
fn mark(
  pocket pocket: Pocket(payload, note),
  key key: String,
  mark mark: Mark,
  note note: Option(note),
) -> Result(Pocket(payload, note), Refusal) {
  use <- bool.guard(when: !is_held(pocket), return: Error(NotHeld))
  case dict.get(pocket.slots, key) {
    Error(Nil) | Ok(InQueue(_)) -> Error(RecordNotHeld)
    Ok(InHold(position:)) -> {
      let place = #(position, key)
      let held = at(place, pocket.held)
      case held.record.mark {
        Unsettled -> {
          let record = HeldRecord(..held.record, mark:, note:)
          let held = replace(place, Held(..held, record:), pocket.held)
          Ok(Pocket(..pocket, held:))
        }
        first if first == mark -> Ok(pocket)
        Acked | Nacked -> Error(MarkConflict)
      }
    }
  }
}

/// What becomes of a held record when its hold ends. An unsettled one keeps its
/// place. Behind a marked one, the newer version stands where it arrived.
fn settle_record(
  pocket: Pocket(payload, note),
  entry: #(#(Int, String), Held(payload, note)),
) -> Pocket(payload, note) {
  let #(#(position, key), Held(record:, deferred:)) = entry
  case record.mark, deferred {
    Unsettled, None -> {
      let version = Version(rank: record.rank, payload: record.payload)
      enqueue(pocket:, position:, key:, version:)
    }
    Unsettled, Some(Deferred(version:, ..)) ->
      enqueue(pocket:, position:, key:, version:)
    Acked, Some(Deferred(arrival:, version:))
    | Nacked, Some(Deferred(arrival:, version:))
    -> enqueue(pocket:, position: arrival, key:, version:)
    // The rank is above any that is remembered: the publish saw to that.
    Acked, None | Nacked, None ->
      Pocket(
        ..pocket,
        slots: dict.delete(pocket.slots, key),
        remembered: dict.insert(pocket.remembered, key, record.rank),
      )
  }
}

/// The held version, if the end of the hold sheds it.
fn shed_by_end(
  held: Held(payload, note),
) -> Result(ShedVersion(payload, note), Nil) {
  let Held(record: HeldRecord(key:, rank:, payload:, mark:, note:), deferred:) =
    held
  case mark, deferred {
    Nacked, _ ->
      Ok(ShedVersion(key:, rank:, payload:, reason: ShedNacked, note:))
    Unsettled, Some(_) ->
      Ok(ShedVersion(key:, rank:, payload:, reason: ShedSuperseded, note:))
    Unsettled, None | Acked, _ -> Error(Nil)
  }
}

// --- Invariants -------------------------------------------------------------

/// Names the first invariant of the two specifications that the pocket breaks.
/// For tests: it walks every record.
///
/// The types already rule out a record without a rank, a deferred version
/// without an arrival (`DeferredHasArrivalPosition`), a held version that
/// differs from the newest with none deferred (`HeldCopiesAgree`), and two
/// remembered ranks for one key (`OneRememberedRankPerKey`). A hold is open
/// while the held line has records, so there is at most one
/// (`AtMostOneOpenHeldSet`), and it is never empty (`OpenHasHeldRecords`).
@internal
pub fn broken_invariant(pocket: Pocket(payload, note)) -> Option(String) {
  let in_line = option.is_some(pocket.position)
  let has_place = is_queued(pocket) || is_held(pocket)
  let of_pocket = [
    #("InLineHasPosition", in_line || !has_place),
    #("OnlyInLineHasPosition", has_place || !in_line),
    #("ParkedHasNoHold", !pocket.parked || !is_held(pocket)),
    #("OneRecordPerKey", slots_match_lines(pocket)),
  ]
  let of_queued =
    list.flat_map(in_order(pocket.queued), fn(entry) {
      let #(#(_, key), Version(rank:, ..)) = entry
      of_record(pocket:, key:, rank:)
    })
  let of_held =
    list.flat_map(in_order(pocket.held), fn(entry) {
      let #(#(_, key), Held(record:, deferred:) as held) = entry
      let rank = newest_rank(held)
      [
        #("HeldRankInRange", in_range(record.rank)),
        #("HeldVersionNotNewer", record.rank <= rank),
        #(
          "OnlyDeferredHasArrivalPosition",
          deferred == None || record.rank != rank,
        ),
        #("OnlyNackedHasNackNote", record.mark == Nacked || record.note == None),
        ..of_record(pocket:, key:, rank:)
      ]
    })
  let of_remembered =
    list.map(dict.values(pocket.remembered), fn(rank) {
      #("RememberedRankInRange", in_range(rank))
    })
  [of_pocket, of_queued, of_held, of_remembered]
  |> list.flatten
  |> list.find(fn(check) { !check.1 })
  |> option.from_result
  |> option.map(fn(check) { check.0 })
}

fn of_record(
  pocket pocket: Pocket(payload, note),
  key key: String,
  rank rank: Int,
) -> List(#(String, Bool)) {
  let above = case dict.get(pocket.remembered, key) {
    Ok(remembered) -> rank > remembered
    Error(Nil) -> True
  }
  [
    #("RecordRankInRange", in_range(rank)),
    #("RecordAboveRememberedRank", above),
  ]
}

/// Whether each record is in the line, and at the position, that its slot says,
/// no record is in both lines, and each held one stands under its own key.
fn slots_match_lines(pocket: Pocket(payload, note)) -> Bool {
  let queued =
    list.map(in_order(pocket.queued), fn(entry) {
      let #(#(position, key), _) = entry
      #(key, InQueue(position:))
    })
  let entries = in_order(pocket.held)
  let held =
    list.map(entries, fn(entry) {
      let #(#(position, key), _) = entry
      #(key, InHold(position:))
    })
  let found = list.append(queued, held)
  list.length(found) == record_count(pocket)
  && list.all(found, fn(slot) { dict.get(pocket.slots, slot.0) == Ok(slot.1) })
  && list.all(entries, fn(entry) {
    let #(#(_, key), Held(record:, ..)) = entry
    record.key == key
  })
}
