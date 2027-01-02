//// Each test is named after the clause it proves: of
//// `crates/pocket/specs/pocket.allium`, of
//// `crates/record-queue/specs/record-queue.allium`, or of `PocketWork` in
//// `docs/specs/pachinko.allium`. Expected values are worked out by hand.

import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/result
import pachinko/pocket.{
  type Pocket, type Refusal, Acked, BatchRecord, CreateAnswer, EndHoldAnswer,
  EqualRank, HeldRecord, Idle, Keep, MarkConflict, Move, Nacked, NewKey, NotHeld,
  NumberOutOfRange, Park, Parked, PocketNotClaimable, PublishAnswer, Queued,
  RankOutOfRange, RecordNotHeld, ShedNacked, ShedStale, ShedSuperseded,
  ShedVersion, Stale, Superseded, Unsettled,
}

const lowest = -9_223_372_036_854_775_808

const last = 9_223_372_036_854_775_807

type TestPocket =
  Pocket(String, Int)

// --- Pockets to start from --------------------------------------------------

/// Stands at 10, with record "a" at 11 and rank 5. The next number is 12.
fn queued() -> TestPocket {
  let assert Ok(#(pocket, CreateAnswer(used: 2))) =
    pocket.create(
      key: "p",
      next_number: 10,
      record_key: "a",
      rank: 5,
      payload: "a5",
    )
  pocket
}

/// Holds "a" at rank 5.
fn held() -> TestPocket {
  queued() |> pull(1)
}

/// Has no record, and remembers "a" at rank 5.
fn idle() -> TestPocket {
  held() |> ack("a") |> end(Keep)
}

/// Is parked with "a" at rank 5, and remembers nothing.
fn parked() -> TestPocket {
  held() |> end(Park)
}

/// Is parked with no record, and remembers "a" at rank 5.
fn parked_empty() -> TestPocket {
  held() |> ack("a") |> end(Park)
}

/// Publishes a version whose payload is its key and rank, as in "a5".
fn publish(
  pocket pocket: TestPocket,
  key key: String,
  rank rank: Int,
  number number: Int,
) -> TestPocket {
  let assert Ok(#(pocket, _)) = try_publish(pocket:, key:, rank:, number:)
  pocket
}

fn try_publish(
  pocket pocket: TestPocket,
  key key: String,
  rank rank: Int,
  number number: Int,
) -> Result(#(TestPocket, pocket.PublishAnswer(String, Int)), Refusal) {
  pocket.publish(
    pocket:,
    record_key: key,
    rank:,
    next_number: number,
    payload: key <> int.to_string(rank),
  )
}

fn outcome(
  pocket pocket: TestPocket,
  key key: String,
  rank rank: Int,
  number number: Int,
) -> Result(pocket.PublishOutcome, Refusal) {
  use #(_, answer) <- result.map(try_publish(pocket:, key:, rank:, number:))
  answer.outcome
}

fn pull(pocket pocket: TestPocket, limit limit: Int) -> TestPocket {
  let assert Ok(#(pocket, _)) = pocket.pull(pocket:, limit:)
  pocket
}

fn ack(pocket pocket: TestPocket, key key: String) -> TestPocket {
  let assert Ok(pocket) = pocket.ack(pocket:, record_key: key)
  pocket
}

fn nack(
  pocket pocket: TestPocket,
  key key: String,
  note note: Option(Int),
) -> TestPocket {
  let assert Ok(pocket) = pocket.nack(pocket:, record_key: key, note:)
  pocket
}

fn end(pocket pocket: TestPocket, place place: pocket.Place) -> TestPocket {
  let assert Ok(#(pocket, _)) = pocket.end_hold(pocket:, place:)
  pocket
}

/// The payloads of every queued record, in order.
fn waiting(pocket: TestPocket) -> List(String) {
  let assert Ok(#(_, records)) = pocket.pull(pocket:, limit: 1000)
  list.map(records, fn(record) { record.payload })
}

/// Queued, held, idle and parked, of which one is true.
fn state(pocket: TestPocket) -> #(Bool, Bool, Bool, Bool) {
  #(
    pocket.is_queued(pocket),
    pocket.is_held(pocket),
    pocket.is_idle(pocket),
    pocket.is_parked(pocket),
  )
}

const is_queued = #(True, False, False, False)

const is_held = #(False, True, False, False)

const is_idle = #(False, False, True, False)

const is_parked = #(False, False, False, True)

// --- Create -----------------------------------------------------------------

pub fn create_pocket_test() -> Nil {
  let pocket = queued()
  assert pocket.key(pocket) == "p"
  assert pocket.position(pocket) == Some(10)
  assert state(pocket) == is_queued
  assert pocket.record_count(pocket) == 1
  assert pocket.remembered_rank_count(pocket) == 0
  assert pocket.held_records(pocket) == []
  let assert Ok(#(_, records)) = pocket.pull(pocket:, limit: 1)
  assert records
    == [BatchRecord(key: "a", rank: 5, payload: "a5", mark: Unsettled)]
}

/// The first record stands at the number after the pocket's: behind one that
/// arrives with the pocket's own number, and ahead of "b" at the same one.
pub fn create_pocket_record_arrival_test() -> Nil {
  let pocket = queued()
  assert pocket |> publish("b", 1, 10) |> waiting == ["b1", "a5"]
  assert pocket |> publish("b", 1, 11) |> waiting == ["a5", "b1"]
}

fn create_at(
  number number: Int,
  rank rank: Int,
) -> Result(#(TestPocket, pocket.CreateAnswer), Refusal) {
  pocket.create(
    key: "p",
    next_number: number,
    record_key: "a",
    rank:,
    payload: "v",
  )
}

pub fn refuse_create_pocket_number_out_of_range_test() -> Nil {
  assert create_at(number: last, rank: 1) == Error(NumberOutOfRange)
  let assert Ok(#(pocket, CreateAnswer(used: 2))) =
    create_at(number: last - 1, rank: 1)
  assert pocket.position(pocket) == Some(last - 1)
  // The record took the last number: it stands behind "b" at the one before,
  // and beside "b" at its own, where the key decides.
  assert pocket |> publish("b", 1, last - 1) |> waiting == ["b1", "v"]
  assert pocket |> publish("b", 1, last) |> waiting == ["v", "b1"]
}

pub fn create_refuses_a_rank_and_then_a_number_beyond_64_bits_test() -> Nil {
  assert create_at(number: last + 1, rank: last + 1) == Error(RankOutOfRange)
  assert create_at(number: last, rank: lowest - 1) == Error(RankOutOfRange)
  assert create_at(number: last + 1, rank: last) == Error(NumberOutOfRange)
  assert create_at(number: lowest - 1, rank: lowest) == Error(NumberOutOfRange)
  let assert Ok(#(pocket, _)) = create_at(number: lowest, rank: lowest)
  assert pocket.position(pocket) == Some(lowest)
}

// --- Publish ----------------------------------------------------------------

fn new_key_answer(
  used used: Int,
  revived revived: Bool,
) -> pocket.PublishAnswer(String, Int) {
  PublishAnswer(outcome: NewKey, shed: None, revived:, used:)
}

fn shed_version(
  key key: String,
  rank rank: Int,
  reason reason: pocket.ShedReason,
) -> pocket.ShedVersion(String, Int) {
  let payload = key <> int.to_string(rank)
  ShedVersion(key:, rank:, payload:, reason:, note: None)
}

pub fn publish_new_key_in_line_test() -> Nil {
  let assert Ok(#(pocket, answer)) =
    try_publish(pocket: queued(), key: "b", rank: 1, number: 12)
  assert answer == new_key_answer(used: 1, revived: False)
  assert pocket.position(pocket) == Some(10)
  assert pocket.record_count(pocket) == 2
  assert waiting(pocket) == ["a5", "b1"]

  let assert Ok(#(pocket, answer)) =
    try_publish(pocket: held(), key: "b", rank: 1, number: 12)
  assert answer == new_key_answer(used: 1, revived: False)
  assert pocket.position(pocket) == Some(10)
  assert state(pocket) == is_held
  assert waiting(pocket) == ["b1"]
}

pub fn publish_revives_pocket_with_a_new_key_test() -> Nil {
  use pocket <- list.each([idle(), parked(), parked_empty()])
  let assert Ok(#(revived, answer)) =
    try_publish(pocket:, key: "b", rank: 1, number: 20)
  assert answer == new_key_answer(used: 2, revived: True)
  assert pocket.position(revived) == Some(21)
  assert state(revived) == is_queued
  assert pocket.record_count(revived) == pocket.record_count(pocket) + 1
}

/// The record takes 20 and the pocket 21: "a" at 20 stands beside "b", where
/// the key decides, and at 21 behind it.
pub fn publish_revives_pocket_record_arrival_test() -> Nil {
  let pocket = idle() |> publish("b", 1, 20)
  assert pocket |> publish("a", 6, 20) |> waiting == ["a6", "b1"]
  assert pocket |> publish("a", 6, 21) |> waiting == ["b1", "a6"]
}

pub fn supersede_queued_record_keeps_its_place_test() -> Nil {
  let assert Ok(#(pocket, answer)) =
    queued()
    |> publish("b", 1, 12)
    |> try_publish("a", 6, 13)
  assert answer
    == PublishAnswer(
      outcome: Superseded,
      shed: Some(shed_version(key: "a", rank: 5, reason: ShedSuperseded)),
      revived: False,
      used: 0,
    )
  assert pocket.position(pocket) == Some(10)
  assert pocket.record_count(pocket) == 2
  assert waiting(pocket) == ["a6", "b1"]
}

pub fn publish_revives_parked_pocket_with_a_supersede_test() -> Nil {
  let assert Ok(#(pocket, answer)) =
    try_publish(pocket: parked(), key: "a", rank: 6, number: 20)
  assert answer
    == PublishAnswer(
      outcome: Superseded,
      shed: Some(shed_version(key: "a", rank: 5, reason: ShedSuperseded)),
      revived: True,
      used: 1,
    )
  assert pocket.position(pocket) == Some(20)
  assert state(pocket) == is_queued
  assert waiting(pocket) == ["a6"]
}

pub fn defer_behind_held_version_test() -> Nil {
  let assert Ok(#(pocket, first)) =
    try_publish(pocket: held(), key: "a", rank: 6, number: 12)
  assert first
    == PublishAnswer(outcome: Superseded, shed: None, revived: False, used: 1)
  assert pocket.record_count(pocket) == 1
  // It cannot be pulled, and the held version is as it was.
  assert waiting(pocket) == []
  let a5 =
    HeldRecord(key: "a", rank: 5, payload: "a5", mark: Unsettled, note: None)
  assert pocket.held_records(pocket) == [a5]

  let assert Ok(#(pocket, second)) =
    try_publish(pocket:, key: "a", rank: 8, number: 13)
  assert second
    == PublishAnswer(
      outcome: Superseded,
      shed: Some(shed_version(key: "a", rank: 6, reason: ShedSuperseded)),
      revived: False,
      used: 0,
    )
  assert pocket.held_records(pocket) == [a5]
  assert pocket.position(pocket) == Some(10)
}

/// A mark does not change what a publish is judged against.
pub fn defer_behind_marked_version_test() -> Nil {
  use pocket <- list.each([held() |> ack("a"), held() |> nack("a", Some(1))])
  let assert Ok(#(_, answer)) =
    try_publish(pocket:, key: "a", rank: 6, number: 12)
  assert answer
    == PublishAnswer(outcome: Superseded, shed: None, revived: False, used: 1)
  assert try_publish(pocket:, key: "a", rank: 5, number: 12) == Error(EqualRank)
}

fn stale_answer(rank: Int) -> pocket.PublishAnswer(String, Int) {
  PublishAnswer(
    outcome: Stale,
    shed: Some(shed_version(key: "a", rank:, reason: ShedStale)),
    revived: False,
    used: 0,
  )
}

/// Against a queued, a held, a deferred and a remembered rank. At the held
/// rank, with a newer version deferred, a publish is stale and not equal.
pub fn drop_stale_publish_test() -> Nil {
  let deferred = held() |> publish("a", 7, 12)
  use #(pocket, rank) <- list.each([
    #(queued(), 4),
    #(held(), 4),
    #(deferred, 6),
    #(deferred, 5),
    #(deferred, 4),
    #(idle(), 4),
    #(parked(), 4),
    #(parked_empty(), 4),
  ])
  let assert Ok(#(after, answer)) =
    try_publish(pocket:, key: "a", rank:, number: 20)
  assert answer == stale_answer(rank)
  assert pocket.position(after) == pocket.position(pocket)
  assert state(after) == state(pocket)
  assert pocket.record_count(after) == pocket.record_count(pocket)
  assert pocket.held_records(after) == pocket.held_records(pocket)
  assert pocket.remembered_rank_count(after)
    == pocket.remembered_rank_count(pocket)
}

pub fn refuse_publish_equal_rank_test() -> Nil {
  let deferred = held() |> publish("a", 7, 12)
  use #(pocket, rank) <- list.each([
    #(queued(), 5),
    #(held(), 5),
    #(deferred, 7),
    #(idle(), 5),
    #(parked(), 5),
    #(parked_empty(), 5),
  ])
  assert try_publish(pocket:, key: "a", rank:, number: 20) == Error(EqualRank)
}

/// The last number is refused on a pocket that the publish could revive,
/// before its rank is judged: new, stale or equal.
pub fn refuse_publish_number_out_of_range_test() -> Nil {
  use pocket <- list.each([idle(), parked(), parked_empty()])
  use rank <- list.each([4, 5, 6])
  assert try_publish(pocket:, key: "a", rank:, number: last)
    == Error(NumberOutOfRange)
  assert try_publish(pocket:, key: "b", rank:, number: last)
    == Error(NumberOutOfRange)
  let assert Ok(#(pocket, _)) =
    try_publish(pocket:, key: "b", rank:, number: last - 1)
  assert pocket.position(pocket) == Some(last)
}

pub fn a_pocket_in_line_takes_the_last_number_test() -> Nil {
  use pocket <- list.each([queued(), held()])
  let assert Ok(#(_, answer)) =
    try_publish(pocket:, key: "b", rank: 1, number: last)
  assert answer == new_key_answer(used: 1, revived: False)
  let assert Ok(#(_, answer)) =
    try_publish(pocket:, key: "a", rank: 4, number: last)
  assert answer == stale_answer(4)
  assert try_publish(pocket:, key: "a", rank: 5, number: last)
    == Error(EqualRank)
}

/// In every state, a rank comes first, then a number, and then the rest.
pub fn publish_refuses_a_rank_and_then_a_number_beyond_64_bits_test() -> Nil {
  use pocket <- list.each([queued(), held(), idle(), parked()])
  assert try_publish(pocket:, key: "a", rank: last + 1, number: last + 1)
    == Error(RankOutOfRange)
  assert try_publish(pocket:, key: "a", rank: lowest - 1, number: last)
    == Error(RankOutOfRange)
  assert try_publish(pocket:, key: "a", rank: 5, number: last + 1)
    == Error(NumberOutOfRange)
  assert try_publish(pocket:, key: "a", rank: 5, number: lowest - 1)
    == Error(NumberOutOfRange)
}

pub fn rank_boundaries_test() -> Nil {
  let pocket = queued() |> publish("b", lowest, 12)
  assert try_publish(pocket:, key: "b", rank: lowest, number: 13)
    == Error(EqualRank)
  let pocket = pocket |> publish("b", last, 13)
  assert try_publish(pocket:, key: "b", rank: last, number: 14)
    == Error(EqualRank)
  assert outcome(pocket:, key: "b", rank: last - 1, number: 14) == Ok(Stale)
}

/// A payload comes back whole, and no version takes the trace of another.
pub fn per_pocket_names_and_ranks_payload_test() -> Nil {
  // The bytes and a trace context.
  let first = #(<<0, 255>>, Some("t1"))
  let second = #(<<>>, None)
  let assert Ok(#(pocket, _)) =
    pocket.create(
      key: "p",
      next_number: 0,
      record_key: "a",
      rank: 1,
      payload: first,
    )
  let assert Ok(#(pocket, records)) = pocket.pull(pocket:, limit: 1)
  assert records
    == [BatchRecord(key: "a", rank: 1, payload: first, mark: Unsettled)]
  let assert Ok(#(pocket, _)) =
    pocket.publish(
      pocket:,
      record_key: "a",
      rank: 2,
      next_number: 2,
      payload: second,
    )
  let assert Ok(#(pocket, EndHoldAnswer(shed:, ..))) =
    pocket.end_hold(pocket:, place: Keep)
  assert shed
    == [
      ShedVersion(
        key: "a",
        rank: 1,
        payload: first,
        reason: ShedSuperseded,
        note: None,
      ),
    ]
  let assert Ok(#(pocket, records)) = pocket.pull(pocket:, limit: 1)
  assert records
    == [BatchRecord(key: "a", rank: 2, payload: second, mark: Unsettled)]
  // Any type of note fits.
  let assert Ok(pocket) =
    pocket.nack(pocket:, record_key: "a", note: Some("note"))
  let notes = list.map(pocket.held_records(pocket), fn(record) { record.note })
  assert notes == [Some("note")]
}

// --- Pull -------------------------------------------------------------------

/// "a5" at 11, "b1" at 12 and "c1" at 13.
fn three() -> TestPocket {
  queued() |> publish("b", 1, 12) |> publish("c", 1, 13)
}

pub fn pull_opens_hold_test() -> Nil {
  let assert Ok(#(pocket, records)) = pocket.pull(pocket: three(), limit: 2)
  assert records
    == [
      BatchRecord(key: "a", rank: 5, payload: "a5", mark: Unsettled),
      BatchRecord(key: "b", rank: 1, payload: "b1", mark: Unsettled),
    ]
  assert state(pocket) == is_held
  assert pocket.position(pocket) == Some(10)
  assert pocket.record_count(pocket) == 3
  assert held_payloads(pocket) == ["a5", "b1"]
}

fn held_payloads(pocket: TestPocket) -> List(String) {
  list.map(pocket.held_records(pocket), fn(record) { record.payload })
}

pub fn pull_adds_to_hold_test() -> Nil {
  let assert Ok(#(pocket, records)) =
    pocket.pull(pocket: three() |> pull(1) |> ack("a"), limit: 1)
  assert records
    == [BatchRecord(key: "b", rank: 1, payload: "b1", mark: Unsettled)]
  assert pocket.held_records(pocket)
    == [
      HeldRecord(key: "a", rank: 5, payload: "a5", mark: Acked, note: None),
      HeldRecord(key: "b", rank: 1, payload: "b1", mark: Unsettled, note: None),
    ]
  assert pocket.position(pocket) == Some(10)
  assert waiting(pocket) == ["c1"]
}

pub fn pull_with_every_record_held_returns_nothing_test() -> Nil {
  let pocket = three() |> pull(3)
  let assert Ok(#(after, [])) = pocket.pull(pocket:, limit: 5)
  assert state(after) == is_held
  assert pocket.held_records(after) == pocket.held_records(pocket)
}

pub fn pull_finds_nothing_with_a_limit_below_one_test() -> Nil {
  use limit <- list.each([0, -1, lowest - 1])
  let assert Ok(#(pocket, [])) = pocket.pull(pocket: queued(), limit:)
  assert state(pocket) == is_queued
  assert pocket.position(pocket) == Some(10)
  let assert Ok(#(pocket, [])) = pocket.pull(pocket: three() |> pull(1), limit:)
  assert state(pocket) == is_held
  assert held_payloads(pocket) == ["a5"]
}

pub fn pull_takes_any_large_limit_test() -> Nil {
  let assert Ok(#(_, records)) = pocket.pull(pocket: three(), limit: last + 1)
  assert list.length(records) == 3
}

pub fn refuse_pull_not_claimable_test() -> Nil {
  use pocket <- list.each([idle(), parked(), parked_empty()])
  use limit <- list.each([1, 0, -1])
  assert pocket.pull(pocket:, limit:) == Error(PocketNotClaimable)
}

/// The same number is given several times here on purpose, which the board
/// never does (`BoardPromises.NumbersRise`): only then does the key decide.
pub fn take_ordered_breaks_ties_by_code_point_test() -> Nil {
  let pocket =
    queued()
    |> publish("😀", 1, 12)
    |> publish("\u{ffff}", 1, 12)
    |> publish("é", 1, 12)
    |> publish("b", 1, 12)
    |> publish("aa", 1, 12)
    |> publish("B", 1, 12)
    |> publish("z", 1, -1)
    |> publish("y", 1, lowest)
  assert waiting(pocket)
    == ["y1", "z1", "a5", "B1", "aa1", "b1", "é1", "\u{ffff}1", "😀1"]
  assert pocket |> pull(9) |> shed_when_nacked
    == ["y1", "z1", "a5", "B1", "aa1", "b1", "é1", "\u{ffff}1", "😀1"]
}

/// Nacks every held record, and gives the payloads that the end sheds.
fn shed_when_nacked(pocket: TestPocket) -> List(String) {
  let assert Ok(#(_, answer)) =
    pocket.end_hold(pocket: nack_held(pocket), place: Keep)
  list.map(answer.shed, fn(version) { version.payload })
}

fn nack_held(pocket: TestPocket) -> TestPocket {
  use pocket, record <- list.fold(pocket.held_records(pocket), pocket)
  pocket |> nack(record.key, None)
}

/// A record that is pulled later can stand ahead of one that is held already,
/// and is then shed ahead of it (`EndReportsShedInOrder`).
pub fn held_records_ordered_by_position_test() -> Nil {
  let pocket =
    queued()
    |> pull(1)
    |> publish("b", 1, 12)
    |> publish("c", 1, 3)
    |> pull(2)
  assert held_payloads(pocket) == ["c1", "a5", "b1"]
  assert shed_when_nacked(pocket) == ["c1", "a5", "b1"]
}

pub fn held_view_stability_test() -> Nil {
  let before = three() |> pull(2) |> nack("b", Some(7))
  let after =
    before
    |> publish("a", 6, 14)
    |> publish("b", 2, 15)
    |> publish("b", 3, 16)
    |> publish("d", 1, 16)
  assert pocket.held_records(after) == pocket.held_records(before)
  assert pocket.held_records(after)
    == [
      HeldRecord(key: "a", rank: 5, payload: "a5", mark: Unsettled, note: None),
      HeldRecord(key: "b", rank: 1, payload: "b1", mark: Nacked, note: Some(7)),
    ]
}

// --- Ack and nack -----------------------------------------------------------

fn marks(pocket: TestPocket) -> List(#(String, pocket.Mark, Option(Int))) {
  use record <- list.map(pocket.held_records(pocket))
  #(record.key, record.mark, record.note)
}

pub fn ack_marks_record_and_repeats_test() -> Nil {
  let pocket = three() |> pull(2) |> ack("b")
  assert marks(pocket) == [#("a", Unsettled, None), #("b", Acked, None)]
  assert pocket |> ack("b") |> marks == marks(pocket)
  assert state(pocket) == is_held
  assert pocket.record_count(pocket) == 3
}

pub fn nack_marks_record_and_keeps_the_first_note_test() -> Nil {
  let pocket = three() |> pull(2) |> nack("b", Some(7))
  assert marks(pocket) == [#("a", Unsettled, None), #("b", Nacked, Some(7))]
  assert pocket |> nack("b", Some(8)) |> marks == marks(pocket)
  assert pocket |> nack("b", None) |> marks == marks(pocket)

  let pocket = three() |> pull(2) |> nack("b", None)
  assert marks(pocket) == [#("a", Unsettled, None), #("b", Nacked, None)]
  assert pocket |> nack("b", Some(8)) |> marks == marks(pocket)
}

/// Whether the key is one of the pocket's makes no difference.
pub fn refuse_ack_and_nack_without_hold_test() -> Nil {
  use pocket <- list.each([queued(), idle(), parked(), parked_empty()])
  use record_key <- list.each(["a", "absent"])
  assert pocket.ack(pocket:, record_key:) == Error(NotHeld)
  assert pocket.nack(pocket:, record_key:, note: Some(1)) == Error(NotHeld)
}

/// An absent key, and one that is queued but not held.
pub fn refuse_ack_and_nack_not_held_test() -> Nil {
  let pocket = three() |> pull(1)
  use record_key <- list.each(["absent", "b"])
  assert pocket.ack(pocket:, record_key:) == Error(RecordNotHeld)
  assert pocket.nack(pocket:, record_key:, note: None) == Error(RecordNotHeld)
}

/// A newer version deferred behind the held one does not change the answer.
pub fn refuse_ack_and_nack_mark_conflict_test() -> Nil {
  let acked = held() |> ack("a")
  assert pocket.nack(pocket: acked, record_key: "a", note: Some(1))
    == Error(MarkConflict)
  let nacked = held() |> nack("a", None) |> publish("a", 6, 12)
  assert pocket.ack(pocket: nacked, record_key: "a") == Error(MarkConflict)
}

// --- Hold end ---------------------------------------------------------------

/// Six records with one mark each, and a newer version behind every second:
///
///   record | place | mark      | deferred
///   a1     | 11    | unsettled |
///   b1     | 12    | unsettled | b2, arrived at 20
///   c1     | 13    | acked     |
///   d1     | 14    | acked     | d3, in the place of d2, arrived at 18
///   e1     | 15    | nacked    |
///   f1     | 16    | nacked    | f2, arrived at 19
///   g1     | 17    | not held  |
fn six() -> TestPocket {
  let assert Ok(#(pocket, _)) =
    pocket.create(
      key: "p",
      next_number: 10,
      record_key: "a",
      rank: 1,
      payload: "a1",
    )
  pocket
  |> publish("b", 1, 12)
  |> publish("c", 1, 13)
  |> publish("d", 1, 14)
  |> publish("e", 1, 15)
  |> publish("f", 1, 16)
  |> publish("g", 1, 17)
  |> pull(6)
  |> publish("d", 2, 18)
  |> publish("f", 2, 19)
  |> publish("b", 2, 20)
  |> publish("d", 3, 21)
  |> ack("c")
  |> ack("d")
  |> nack("f", Some(101))
  |> nack("e", Some(100))
}

/// All six `Freed` rules at once, alike for each place. An unsettled record
/// keeps its place, and the newer version of a marked one stands where the
/// first that was deferred arrived.
pub fn end_held_set_settles_each_record_test() -> Nil {
  use #(place, fate, position) <- list.each([
    #(Keep, Queued, Some(10)),
    #(Move(50), Queued, Some(50)),
    #(Park, Parked, None),
  ])
  let assert Ok(#(pocket, answer)) = pocket.end_hold(pocket: six(), place:)
  assert answer
    == EndHoldAnswer(fate:, shed: [
      shed_version(key: "b", rank: 1, reason: ShedSuperseded),
      ShedVersion(
        ..shed_version(key: "e", rank: 1, reason: ShedNacked),
        note: Some(100),
      ),
      ShedVersion(
        ..shed_version(key: "f", rank: 1, reason: ShedNacked),
        note: Some(101),
      ),
    ])
  assert pocket.position(pocket) == position
  assert pocket.held_records(pocket) == []
  assert pocket.record_count(pocket) == 5
  assert pocket.remembered_rank_count(pocket) == 2
  // A parked pocket hands out again once "z" has revived it.
  assert pocket |> publish("z", 1, 60) |> waiting
    == ["a1", "b2", "g1", "d3", "f2", "z1"]
}

/// A mark with no newer version removes the record, and its key is remembered.
/// A mark with one does not, because the key has not left.
pub fn remember_leaving_key_test() -> Nil {
  let pocket = six() |> end(Keep)
  assert try_publish(pocket:, key: "c", rank: 1, number: 60) == Error(EqualRank)
  assert try_publish(pocket:, key: "e", rank: 1, number: 60) == Error(EqualRank)
  assert outcome(pocket:, key: "c", rank: 0, number: 60) == Ok(Stale)
  let assert Ok(#(pocket, answer)) =
    try_publish(pocket:, key: "c", rank: 2, number: 60)
  assert answer == new_key_answer(used: 1, revived: False)
  // The key that came back joins at the back.
  assert waiting(pocket) == ["a1", "b2", "g1", "d3", "f2", "c2"]
}

pub fn a_nack_without_a_note_sheds_none_test() -> Nil {
  let assert Ok(#(_, EndHoldAnswer(shed:, ..))) =
    pocket.end_hold(
      pocket: held() |> nack("a", None) |> nack("a", Some(1)),
      place: Keep,
    )
  assert shed == [shed_version(key: "a", rank: 5, reason: ShedNacked)]
}

pub fn end_hold_keeps_place_test() -> Nil {
  let assert Ok(#(pocket, answer)) =
    pocket.end_hold(pocket: held(), place: Keep)
  assert answer == EndHoldAnswer(fate: Queued, shed: [])
  assert pocket.position(pocket) == Some(10)
  assert state(pocket) == is_queued
  assert waiting(pocket) == ["a5"]
}

pub fn end_hold_moves_pocket_test() -> Nil {
  use position <- list.each([last, 50, -1, lowest])
  let assert Ok(#(pocket, answer)) =
    pocket.end_hold(pocket: held(), place: Move(position))
  assert answer == EndHoldAnswer(fate: Queued, shed: [])
  assert pocket.position(pocket) == Some(position)
  assert state(pocket) == is_queued
}

pub fn end_hold_idles_empty_pocket_test() -> Nil {
  use place <- list.each([Keep, Move(50)])
  let assert Ok(#(pocket, answer)) =
    pocket.end_hold(pocket: held() |> ack("a"), place:)
  assert answer == EndHoldAnswer(fate: Idle, shed: [])
  assert pocket.position(pocket) == None
  assert state(pocket) == is_idle
  assert pocket.record_count(pocket) == 0
  assert pocket.remembered_rank_count(pocket) == 1
}

pub fn end_hold_parks_pocket_test() -> Nil {
  use #(pocket, records) <- list.each([
    #(held(), 1),
    #(held() |> ack("a"), 0),
    #(three() |> pull(1) |> nack("a", None), 2),
  ])
  let assert Ok(#(pocket, answer)) = pocket.end_hold(pocket:, place: Park)
  assert answer.fate == Parked
  assert pocket.position(pocket) == None
  assert state(pocket) == is_parked
  assert pocket.record_count(pocket) == records
}

pub fn refuse_end_hold_without_hold_test() -> Nil {
  use pocket <- list.each([queued(), idle(), parked(), parked_empty()])
  use place <- list.each([Keep, Move(50), Park])
  assert pocket.end_hold(pocket:, place:) == Error(NotHeld)
}

/// A number beyond 64 bits is refused before anything else.
pub fn end_hold_refuses_a_number_beyond_64_bits_test() -> Nil {
  use pocket <- list.each([held(), held() |> ack("a"), queued(), idle()])
  use position <- list.each([last + 1, lowest - 1])
  assert pocket.end_hold(pocket:, place: Move(position))
    == Error(NumberOutOfRange)
}

/// The order of two pockets does not depend on which hold ends first.
pub fn kept_places_keep_the_order_test() -> Nil {
  let assert Ok(#(other, _)) =
    pocket.create(
      key: "q",
      next_number: 12,
      record_key: "a",
      rank: 1,
      payload: "a1",
    )
  let first = held()
  let second = other |> pull(1)
  use holds <- list.each([[first, second], [second, first]])
  let in_line =
    holds
    |> list.map(fn(pocket) {
      let pocket = pocket |> end(Keep)
      #(pocket.position(pocket), pocket.key(pocket))
    })
    |> list.sort(fn(one, other) {
      int.compare(option.unwrap(one.0, 0), option.unwrap(other.0, 0))
    })
  assert in_line == [#(Some(10), "p"), #(Some(12), "q")]
}

// --- States and remembered ranks --------------------------------------------

/// Each row of the States table: the calls that change a state.
pub fn states_table_test() -> Nil {
  let pocket = queued()
  assert state(pocket) == is_queued
  assert pocket |> pull(1) |> state == is_held
  assert pocket |> pull(1) |> end(Keep) |> state == is_queued
  assert pocket |> pull(1) |> end(Move(20)) |> state == is_queued
  assert pocket |> pull(1) |> ack("a") |> end(Keep) |> state == is_idle
  assert pocket |> pull(1) |> ack("a") |> end(Move(20)) |> state == is_idle
  assert pocket |> pull(1) |> end(Park) |> state == is_parked
  assert idle() |> publish("a", 6, 20) |> state == is_queued
  assert parked() |> publish("a", 6, 20) |> state == is_queued
  assert parked_empty() |> publish("a", 6, 20) |> state == is_queued
  // Nor does a stale publish, a pull of nothing or a mark change it.
  assert idle() |> publish("a", 4, 20) |> state == is_idle
  assert parked() |> publish("a", 4, 20) |> state == is_parked
  assert pocket |> pull(0) |> state == is_queued
  assert held() |> ack("a") |> state == is_held
}

/// "a" comes back at 7, above the 5 that is remembered, and is superseded by
/// 9. Its record decides until it leaves, and then 9 is remembered.
pub fn raise_remembered_rank_test() -> Nil {
  let back = idle() |> publish("a", 7, 20)
  assert pocket.remembered_rank_count(back) == 1
  assert pocket.record_count(back) == 1
  assert try_publish(pocket: back, key: "a", rank: 7, number: 22)
    == Error(EqualRank)
  assert outcome(pocket: back, key: "a", rank: 6, number: 22) == Ok(Stale)

  let left = back |> publish("a", 9, 22) |> pull(1) |> ack("a") |> end(Keep)
  assert pocket.remembered_rank_count(left) == 1
  assert try_publish(pocket: left, key: "a", rank: 9, number: 22)
    == Error(EqualRank)
  assert outcome(pocket: left, key: "a", rank: 8, number: 22) == Ok(Stale)
  assert outcome(pocket: left, key: "a", rank: 10, number: 22) == Ok(NewKey)
}

/// What is remembered of one key says nothing about another.
pub fn exact_key_or_none_test() -> Nil {
  let pocket =
    idle() |> publish("b", lowest, 20) |> pull(1) |> ack("b") |> end(Keep)
  assert pocket.remembered_rank_count(pocket) == 2
}

// --- Cost -------------------------------------------------------------------

type Process

/// Erlang's name for the work that a process has done, in function calls.
type Item {
  Reductions
}

@external(erlang, "erlang", "self")
fn self() -> Process

@external(erlang, "erlang", "process_info")
fn process_info(process: Process, item: Item) -> #(Item, Int)

/// The work of a call. The lowest of several, because a garbage collection
/// counts too.
fn cost(call: fn() -> a) -> Int {
  let costs =
    list.map(list.repeat(Nil, 20), fn(_) {
      let #(_, before) = process_info(self(), Reductions)
      call()
      let #(_, after) = process_info(self(), Reductions)
      after - before
    })
  let assert Ok(lowest) = list.reduce(costs, int.min)
  lowest
}

/// Holds `held` records, has `records` more behind them, and remembers `keys`
/// other keys.
fn large(held held: Int, records records: Int, keys keys: Int) -> TestPocket {
  let add = fn(pocket, count, name) {
    use pocket, number <- int.range(0, count, pocket)
    pocket |> publish(name <> int.to_string(number), 1, 20 + number)
  }
  queued()
  |> add(keys, "left")
  |> pull(keys + 1)
  |> ack_held
  |> end(Keep)
  |> add(held, "held")
  |> pull(held)
  |> add(records, "queued")
}

fn ack_held(pocket: TestPocket) -> TestPocket {
  use pocket, record <- list.fold(pocket.held_records(pocket), pocket)
  pocket |> ack(record.key)
}

/// The calls that touch at most ten records, whatever the pocket has.
fn costs(pocket: TestPocket) -> List(#(String, Int)) {
  let open = pocket |> nack("held1", Some(1)) |> publish("held2", 2, last)
  let waiting = pocket |> end(Keep)
  [
    #("publish new_key", cost(fn() { pocket |> publish("new", 1, last) })),
    #("publish stale", cost(fn() { pocket |> publish("held1", 0, last) })),
    #("publish equal", cost(fn() { pocket |> outcome("held1", 1, last) })),
    #("publish left key", cost(fn() { pocket |> outcome("left1", 1, last) })),
    #("supersede", cost(fn() { waiting |> publish("held1", 2, last) })),
    #("defer", cost(fn() { pocket |> publish("held1", 2, last) })),
    #("supersede deferred", cost(fn() { open |> publish("held2", 3, last) })),
    #("pull none", cost(fn() { waiting |> pull(0) })),
    #("pull one", cost(fn() { waiting |> pull(1) })),
    #("pull ten", cost(fn() { waiting |> pull(10) })),
    #("pull more", cost(fn() { pocket |> pull(1) })),
    #("ack", cost(fn() { pocket |> ack("held1") })),
    #("nack", cost(fn() { pocket |> nack("held1", Some(1)) })),
    #("states", cost(fn() { #(state(pocket), state(waiting)) })),
    #("counts", cost(fn() { pocket.record_count(pocket) })),
    #("ranks", cost(fn() { pocket.remembered_rank_count(pocket) })),
  ]
}

/// The calls that touch every held record.
fn costs_of_hold(pocket: TestPocket) -> List(#(String, Int)) {
  let mixed = mark_in_six_ways(pocket)
  let nacked = nack_held(pocket)
  [
    #("end_hold", cost(fn() { mixed |> end(Keep) })),
    #("end_hold, all shed", cost(fn() { nacked |> end(Keep) })),
    #("held_records", cost(fn() { pocket.held_records(pocket) })),
  ]
}

/// Spreads the six cases of the end of a hold over the held records.
fn mark_in_six_ways(pocket: TestPocket) -> TestPocket {
  let held = pocket.held_records(pocket)
  use pocket, record, index <- list.index_fold(held, pocket)
  let marked = case index % 3 {
    0 -> pocket
    1 -> pocket |> ack(record.key)
    _ -> pocket |> nack(record.key, Some(index))
  }
  case index % 2 {
    0 -> marked
    _ -> marked |> publish(record.key, 2, 100_000 + index)
  }
}

/// `times` says how much more work the large pocket asks for. Less than double
/// that passes.
fn assert_cost(
  small small: List(#(String, Int)),
  large large: List(#(String, Int)),
  times times: Int,
) -> Nil {
  use #(#(name, before), #(_, after)) <- list.each(list.zip(small, large))
  assert #(name, after < 2 * times * before) == #(name, True)
}

/// Forty times as many held records, queued records or remembered keys, and
/// less than double the work of each call that does not touch them. A walk
/// would be forty times the work, and the last line shows that this would be
/// seen.
pub fn cost_does_not_follow_what_a_call_does_not_touch_test() -> Nil {
  let small = large(held: 500, records: 500, keys: 500)
  let many_held = large(held: 20_000, records: 500, keys: 500)
  let many_records = large(held: 500, records: 20_000, keys: 500)
  let many_keys = large(held: 500, records: 500, keys: 20_000)
  list.each([many_held, many_records, many_keys], fn(large) {
    assert_cost(small: costs(small), large: costs(large), times: 1)
  })
  list.each([many_records, many_keys], fn(large) {
    assert_cost(
      small: costs_of_hold(small),
      large: costs_of_hold(large),
      times: 1,
    )
  })
  // Forty times the held records, each at 1.6 times the logarithm, is about
  // 64 times the work. Work that grows with the square would be 1,600 times.
  assert_cost(
    small: costs_of_hold(small),
    large: costs_of_hold(many_held),
    times: 64,
  )
  let walk = fn(pocket) { cost(fn() { pocket |> pull(last) }) }
  assert walk(many_records) > 20 * walk(small)
}

pub fn cost_of_a_pull_with_every_record_held_test() -> Nil {
  let pull_nothing = fn(held) {
    let pocket = large(held:, records: 0, keys: 0) |> pull(1)
    [#("pull", cost(fn() { pocket |> pull(10) }))]
  }
  assert_cost(small: pull_nothing(500), large: pull_nothing(20_000), times: 1)
}

/// From idle, and from parked with every record of the pocket left.
pub fn cost_of_a_revival_test() -> Nil {
  let revivals = fn(size) {
    let empty =
      large(held: 1, records: 0, keys: size) |> pull(1) |> ack_held |> end(Keep)
    let parked = large(held: size, records: size, keys: size) |> end(Park)
    assert state(empty) == is_idle
    assert state(parked) == is_parked
    [
      #("idle", cost(fn() { empty |> publish("new", 1, last - 1) })),
      #("parked", cost(fn() { parked |> publish("new", 1, last - 1) })),
      #("parked, known", cost(fn() { parked |> publish("held0", 2, 1) })),
    ]
  }
  assert_cost(small: revivals(500), large: revivals(20_000), times: 1)
}

// --- The check of the invariants --------------------------------------------

/// The layout of a pocket inside `pachinko/pocket`, for breaking one on purpose.
const parked_field = 3

const position_field = 4

const slots_field = 5

const queued_field = 6

const held_field = 7

const remembered_field = 8

@external(erlang, "erlang", "setelement")
fn set_field(field: Int, pocket: TestPocket, value: a) -> TestPocket

@external(erlang, "maps", "from_list")
fn to_map(entries: List(#(String, a))) -> b

@external(erlang, "gb_trees", "from_orddict")
fn to_line(entries: List(#(#(Int, String), a))) -> b

type Slot {
  InQueue(position: Int)
  InHold(position: Int)
}

type Version {
  Version(rank: Int, payload: String)
}

type Deferred {
  Deferred(arrival: Int, version: Version)
}

type Held {
  Held(record: pocket.HeldRecord(String, Int), deferred: Option(Deferred))
}

/// A check that can never fail proves nothing, and no call breaks a pocket. So
/// each of these is broken from outside.
pub fn broken_invariant_names_what_is_broken_test() -> Nil {
  let holding = fn(rank, mark, note, deferred) {
    let record = HeldRecord(key: "a", rank:, payload: "", mark:, note:)
    let line = to_line([#(#(11, "a"), Held(record:, deferred:))])
    set_field(held_field, held(), line)
  }
  let behind = fn(rank) {
    Some(Deferred(arrival: 12, version: Version(rank:, payload: "")))
  }
  let queueing = fn(key, position, rank) {
    let line = to_line([#(#(position, key), Version(rank:, payload: ""))])
    set_field(queued_field, queued(), line)
  }
  let slotted = fn(pocket, slots) {
    set_field(slots_field, pocket, to_map(slots))
  }
  // The record of "a", in the hold under the key "b".
  let misfiled = {
    let record =
      HeldRecord(key: "a", rank: 5, payload: "", mark: Unsettled, note: None)
    let line = to_line([#(#(11, "b"), Held(record:, deferred: None))])
    set_field(held_field, held(), line)
  }
  let remembering = fn(pocket, rank) {
    set_field(remembered_field, pocket, to_map([#("a", rank)]))
  }
  use #(pocket, broken) <- list.each([
    #(queueing("a", 11, 5), None),
    #(holding(5, Nacked, Some(1), behind(6)), None),
    #(remembering(queued(), 4), None),
    #(set_field(position_field, queued(), None), Some("InLineHasPosition")),
    #(set_field(position_field, held(), None), Some("InLineHasPosition")),
    #(set_field(position_field, idle(), Some(1)), Some("OnlyInLineHasPosition")),
    #(
      set_field(position_field, parked(), Some(1)),
      Some("OnlyInLineHasPosition"),
    ),
    #(set_field(parked_field, held(), True), Some("ParkedHasNoHold")),
    #(queueing("b", 11, 5), Some("OneRecordPerKey")),
    #(queueing("a", 12, 5), Some("OneRecordPerKey")),
    #(
      set_field(queued_field, held(), to_line([#(#(11, "a"), Version(5, ""))])),
      Some("OneRecordPerKey"),
    ),
    #(
      slotted(queued(), [#("a", InQueue(11)), #("b", InQueue(12))]),
      Some("OneRecordPerKey"),
    ),
    #(misfiled, Some("OneRecordPerKey")),
    #(slotted(misfiled, [#("b", InHold(11))]), Some("OneRecordPerKey")),
    #(queueing("a", 11, last + 1), Some("RecordRankInRange")),
    #(holding(5, Unsettled, None, behind(last + 1)), Some("RecordRankInRange")),
    #(holding(lowest - 1, Unsettled, None, None), Some("HeldRankInRange")),
    #(holding(5, Unsettled, None, behind(4)), Some("HeldVersionNotNewer")),
    #(
      holding(5, Unsettled, None, behind(5)),
      Some("OnlyDeferredHasArrivalPosition"),
    ),
    #(holding(5, Acked, Some(1), None), Some("OnlyNackedHasNackNote")),
    #(remembering(queued(), 5), Some("RecordAboveRememberedRank")),
    #(remembering(held(), 6), Some("RecordAboveRememberedRank")),
    #(remembering(idle(), last + 1), Some("RememberedRankInRange")),
    #(remembering(idle(), lowest - 1), Some("RememberedRankInRange")),
  ])
  assert pocket.broken_invariant(pocket) == broken
}
