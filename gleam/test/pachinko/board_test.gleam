//// Each test is named after the rule or the guarantee that it proves, of
//// docs/specs/pachinko.allium, or after what a ruling of the Oracle asks.
//// Expected values are worked out by hand.

import gleam/dict
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import pachinko/board.{
  type Answer, type Board, type Command, type Config, type Refusal, type Row,
  Ack, Batch, BatchPublished, Config, Created, EqualRank, Failed,
  InvalidRecordName, LeaseIdSourceFailed, LeaseNotActive, LeaseNotYours,
  LeaseView, MarkConflict, Marked, Nack, NewKey, NoPocketAvailable,
  NothingClaimed, PocketMissing, PocketRefused, Publish, PublishBatch, Published,
  Pull, RankOutOfRange, RecordNotHeld, Refused, Release, Released, Renew,
  Renewed, Row, RowEqualRank, RowPublished, Stale, Superseded, Tick, TickReport,
  Ticked,
}
import pachinko/board/inspect.{Snapshot}
import pachinko/board/ordered_index
import pachinko/board/shed_queue.{type DeadLetter, type Discard, Discard}
import pachinko/config.{
  DeadLetterTtlNonNegative, DiscardTtlNonNegative, ExpiryLimitPositive,
  LeaseTtlNonNegative, PullBatchPositive,
}
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{type Payload, Payload, TraceContext}
import pachinko/pocket.{
  type BatchRecord, Acked, BatchRecord, Idle, Nacked, Queued, ShedStale,
  ShedSuperseded, Unsettled,
}
import pachinko/record_name.{type RecordName, RecordName}

const lowest = -9_223_372_036_854_775_808

const last = 9_223_372_036_854_775_807

const seed = 0x0123456789abcdef

const standard =
  Config(
    lease_ttl_ms: 100,
    max_consecutive_expiries: 3,
    max_pull_batch: 10,
    discard_ttl_ms: 500,
    dead_letter_ttl_ms: 700,
  )

// --- Boards to start from ---------------------------------------------------

fn start(config: Config) -> Board {
  let assert Ok(board) = board.start(config)
  board
}

fn apply(
  board board: Board,
  at now_ms: Int,
  command command: Command,
) -> #(Board, Answer) {
  board.apply(board:, command:, now_ms:, seed:)
}

/// Applies a command that is to be accepted.
fn after(
  board board: Board,
  at now_ms: Int,
  command command: Command,
) -> Board {
  let #(board, answer) = apply(board, now_ms, command)
  let accepted = case answer {
    Refused(_) | Failed(_) | NoPocketAvailable | NothingClaimed -> False
    _ -> True
  }
  // With the command and the answer, so that a failure shows them.
  assert #(command, answer, accepted) == #(command, answer, True)
  board
}

/// A row whose payload is its key and its rank, as in "a1".
fn row(pocket_key: String, record_key: String, rank: Int) -> Row {
  let payload = plain(record_key <> int.to_string(rank))
  Row(name: RecordName(pocket_key:, record_key:), rank:, payload:)
}

fn plain(text: String) -> Payload {
  Payload(bytes: <<text:utf8>>, trace_context: None)
}

fn publish(
  board: Board,
  at now_ms: Int,
  rows rows: List(#(String, String, Int)),
) -> Board {
  use board, #(pocket_key, record_key, rank) <- list.fold(rows, board)
  after(board, now_ms, Publish(row(pocket_key, record_key, rank)))
}

/// Pocket "p" stands at 0 with the records "a" at 1, "b" at 2 and "c" at 3, each
/// at rank 1. Pocket "q" stands at 4 with "x" at 5. The next number is 6, and no
/// rule has read the clock.
fn two_pockets(config: Config) -> Board {
  start(config)
  |> publish(1000, [
    #("p", "a", 1),
    #("p", "b", 1),
    #("p", "c", 1),
    #("q", "x", 1),
  ])
}

/// Consumer "one" holds "a" and "b" of pocket "p" since 1000, until 1100.
fn leased(config: Config) -> Board {
  two_pockets(config) |> after(1000, Pull("one", 2))
}

// --- What a board shows -----------------------------------------------------

fn lease_of(board: Board, consumer: String) -> LeaseId {
  let assert Some(view) = board.lease_view(board:, consumer:)
  view.lease_id
}

fn settle(
  board: Board,
  at now_ms: Int,
  with command: fn(String, LeaseId, RecordName) -> Command,
  consumer consumer: String,
  key key: String,
) -> Board {
  let assert Some(view) = board.lease_view(board:, consumer:)
  let name = RecordName(view.pocket_key, key)
  after(board, now_ms, command(consumer, view.lease_id, name))
}

fn release(board: Board, at now_ms: Int, consumer consumer: String) -> Board {
  after(board, now_ms, Release(consumer, lease_of(board, consumer)))
}

fn tick(board: Board, at now_ms: Int) -> Board {
  after(board, now_ms, Tick)
}

fn latest(board: Board) -> Option(Int) {
  board.snapshot(board).latest
}

fn next_position(board: Board) -> Int {
  board.snapshot(board).next_position
}

/// Each queued pocket with its position, in order.
fn queue(board: Board) -> List(#(Int, String)) {
  board.snapshot(board).pocket_queue
}

fn position(board: Board, key: String) -> Option(Int) {
  let assert Ok(pocket) = dict.get(board.snapshot(board).pockets, key)
  pocket.position(pocket)
}

fn is_parked(board: Board, key: String) -> Bool {
  let assert Ok(pocket) = dict.get(board.snapshot(board).pockets, key)
  pocket.is_parked(pocket)
}

fn is_idle(board: Board, key: String) -> Bool {
  let assert Ok(pocket) = dict.get(board.snapshot(board).pockets, key)
  pocket.is_idle(pocket)
}

fn lapses(board: Board) -> List(#(String, Int)) {
  dict.to_list(board.snapshot(board).lapsed_pockets)
}

fn expiries(board: Board, consumer: String) -> Int {
  let leases = board.snapshot(board).leases
  let assert Ok(lease) = dict.get(leases, lease_of(board, consumer))
  lease.consecutive_expiries
}

fn expires_at(board: Board, consumer: String) -> Option(Int) {
  board.lease_view(board:, consumer:)
  |> option.map(fn(view) { view.expires_at })
}

fn discards(board: Board) -> List(Discard) {
  board.snapshot(board).discards
}

fn dead_letters(board: Board) -> List(DeadLetter) {
  board.snapshot(board).dead_letters
}

/// A discard whose payload is its key and its rank.
fn discard(
  key: String,
  rank: Int,
  reason: pocket.ShedReason,
  at shed_at: Int,
) -> Discard {
  Discard(
    pocket_key: "p",
    record_key: key,
    rank:,
    payload: plain(key <> int.to_string(rank)),
    reason:,
    shed_at:,
    expires_at: shed_at + 500,
  )
}

fn dead_letter(
  key: String,
  rank: Int,
  nacked_at nacked_at: Int,
  ended_at ended_at: Int,
) -> DeadLetter {
  shed_queue.DeadLetter(
    pocket_key: "p",
    record_key: key,
    rank:,
    payload: plain(key <> int.to_string(rank)),
    nacked_by: "one",
    nacked_at:,
    expires_at: ended_at + 700,
  )
}

fn handed_out(
  key: String,
  rank: Int,
  mark: pocket.Mark,
) -> BatchRecord(Payload) {
  BatchRecord(key:, rank:, payload: plain(key <> int.to_string(rank)), mark:)
}

/// The payloads that a pull hands out, and the board after it.
fn pulled(
  board: Board,
  at now_ms: Int,
  consumer consumer: String,
  limit limit: Int,
) -> #(Board, List(String)) {
  let #(board, answer) = apply(board, now_ms, Pull(consumer, limit))
  let assert Batch(records:, ..) = answer
  let names =
    list.map(records, fn(record) { record.key <> int.to_string(record.rank) })
  #(board, names)
}

/// A refused or a failed command gives back the very board, `latest` included.
fn assert_unchanged(
  board: Board,
  at now_ms: Int,
  command command: Command,
  answer answer: Answer,
) -> Nil {
  let #(same, actual) = apply(board, now_ms, command)
  assert actual == answer
  assert same == board
}

fn assert_refused(
  board: Board,
  at now_ms: Int,
  command command: Command,
  refusal refusal: Refusal,
) -> Nil {
  assert_unchanged(board, at: now_ms, command:, answer: Refused(refusal))
}

/// An id of the right form that no board here grants.
fn unknown_id() -> LeaseId {
  let assert Ok(id) = lease_id.from_int(7)
  id
}

// --- Deployment -------------------------------------------------------------

pub fn start_deployment_and_start_lease_facility_test() -> Nil {
  assert board.snapshot(start(standard))
    == Snapshot(
      next_position: 0,
      latest: None,
      last_lease_id: 0,
      pockets: dict.new(),
      pocket_queue: [],
      leases: dict.new(),
      consumers: dict.new(),
      lease_expiries: [],
      lapsed_pockets: dict.new(),
      discards: [],
      dead_letters: [],
    )
}

pub fn refuse_start_invalid_config_test() -> Nil {
  use #(config, broken) <- list.each([
    #(Config(..standard, max_consecutive_expiries: 0), [ExpiryLimitPositive]),
    #(Config(..standard, max_pull_batch: 0), [PullBatchPositive]),
    #(Config(..standard, lease_ttl_ms: -1), [LeaseTtlNonNegative]),
    #(Config(..standard, discard_ttl_ms: -1), [DiscardTtlNonNegative]),
    #(Config(..standard, dead_letter_ttl_ms: -1), [DeadLetterTtlNonNegative]),
    #(Config(..standard, dead_letter_ttl_ms: -1, max_pull_batch: -5), [
      PullBatchPositive,
      DeadLetterTtlNonNegative,
    ]),
    #(Config(-1, 0, 0, -1, -1), [
      ExpiryLimitPositive,
      PullBatchPositive,
      LeaseTtlNonNegative,
      DiscardTtlNonNegative,
      DeadLetterTtlNonNegative,
    ]),
  ])
  assert board.start(config) == Error(broken)
  assert board.start_with_last_lease_id(config:, last_lease_id: 0)
    == Error(broken)
}

pub fn the_lowest_bounds_start_test() -> Nil {
  let assert Ok(_) = board.start(Config(0, 1, 1, 0, 0))
  Nil
}

/// Ruling O15: a board that replaces a failed one at the same time, and with the
/// same seed, still grants a higher id.
pub fn start_above_the_last_lease_id_test() -> Nil {
  let failed = leased(standard)
  let old = lease_of(failed, "one")
  let floor = board.last_lease_id(failed)
  assert floor == lease_id.to_int(old)
  let assert Ok(empty) =
    board.start_with_last_lease_id(config: standard, last_lease_id: floor)
  assert board.last_lease_id(empty) == floor
  let board =
    empty |> publish(1000, [#("p", "a", 1)]) |> after(1000, Pull("one", 2))
  let new = lease_of(board, "one")
  assert lease_id.to_int(new) > floor
  assert board.last_lease_id(board) == lease_id.to_int(new)
  let late = Ack("one", old, RecordName("p", "a"))
  assert_refused(board, at: 1000, command: late, refusal: LeaseNotActive)
}

// --- Publishing -------------------------------------------------------------

pub fn publish_into_new_pocket_test() -> Nil {
  let #(board, answer) =
    apply(start(standard), 1000, Publish(row("p", "a", lowest)))
  assert answer == Published(Created)
  assert position(board, "p") == Some(0)
  assert queue(board) == [#(0, "p")]
  assert next_position(board) == 2
  assert latest(board) == None
}

pub fn publish_sheds_nothing_test() -> Nil {
  // A new key in a pocket in line uses one number.
  let #(board, answer) =
    apply(leased(standard), 2000, Publish(row("p", "d", 1)))
  assert answer == Published(NewKey)
  assert next_position(board) == 7
  // So does the first version behind a held one.
  let #(board, answer) = apply(board, 2000, Publish(row("p", "a", 2)))
  assert answer == Published(Superseded)
  assert next_position(board) == 8
  assert position(board, "p") == Some(0)
  assert discards(board) == []
  // A new key revives an idle pocket: the record takes 8 and the pocket 9.
  let idle =
    board
    |> after(1000, Pull("two", 1))
    |> settle(1000, with: Ack, consumer: "two", key: "x")
    |> release(1000, consumer: "two")
  assert is_idle(idle, "q")
  let #(board, answer) = apply(idle, 2000, Publish(row("q", "y", 1)))
  assert answer == Published(NewKey)
  assert next_position(board) == 10
  assert queue(board) == [#(9, "q")]
  // None of these read the clock, which the pull at 1000 did.
  assert latest(board) == Some(1000)
}

pub fn publish_sheds_version_test() -> Nil {
  // A record that no consumer holds is superseded in place.
  let #(board, answer) =
    apply(two_pockets(standard), 1000, Publish(row("p", "b", 3)))
  assert answer == Published(Superseded)
  assert next_position(board) == 6
  assert latest(board) == Some(1000)
  let first = discard("b", 1, ShedSuperseded, at: 1000)
  assert discards(board) == [first]
  // A lower rank is shed as it arrives.
  let #(board, answer) = apply(board, 1010, Publish(row("p", "b", 2)))
  assert answer == Published(Stale)
  assert next_position(board) == 6
  assert latest(board) == Some(1010)
  let second = discard("b", 2, ShedStale, at: 1010)
  assert discards(board) == [first, second]
  // A deferred version is superseded at once, at the latest time.
  let board = after(board, 1020, Pull("one", 2)) |> publish(9, [#("p", "a", 2)])
  let #(board, answer) = apply(board, 9, Publish(row("p", "a", 3)))
  assert answer == Published(Superseded)
  assert next_position(board) == 7
  assert latest(board) == Some(1020)
  let third = discard("a", 2, ShedSuperseded, at: 1020)
  assert discards(board) == [first, second, third]
}

pub fn only_an_accepted_version_revives_a_parked_pocket_test() -> Nil {
  let parked =
    leased(Config(..standard, max_consecutive_expiries: 1)) |> tick(1100)
  assert is_parked(parked, "p")
  let #(board, answer) = apply(parked, 1100, Publish(row("p", "a", 0)))
  assert answer == Published(Stale)
  assert is_parked(board, "p")
  let equal = Publish(row("p", "a", 1))
  let refusal = EqualRank(RecordName("p", "a"))
  assert_refused(parked, at: 1100, command: equal, refusal:)
  // The record keeps its place, so the pocket takes the number offered.
  let #(board, answer) = apply(parked, 1100, Publish(row("p", "a", 2)))
  assert answer == Published(Superseded)
  assert queue(board) == [#(4, "q"), #(6, "p")]
  assert next_position(board) == 7
  let #(board, answer) = apply(parked, 1100, Publish(row("p", "d", 1)))
  assert answer == Published(NewKey)
  assert queue(board) == [#(4, "q"), #(7, "p")]
  assert next_position(board) == 8
}

pub fn publish_refusals_in_order_test() -> Nil {
  let board = two_pockets(standard)
  use #(pocket_key, record_key, rank, refusal) <- list.each([
    #("p", "a", last + 1, RankOutOfRange),
    #("p", "a", lowest - 1, RankOutOfRange),
    #("p", "", last + 1, RankOutOfRange),
    #("p", "", 1, InvalidRecordName),
    #("p/", "a", 1, InvalidRecordName),
    #("p", "a/b", 1, InvalidRecordName),
    #("p", "a", 1, EqualRank),
  ])
  let command = Publish(row(pocket_key, record_key, rank))
  let refusal = refusal(RecordName(pocket_key:, record_key:))
  assert_refused(board, at: 2000, command:, refusal:)
}

/// The rank of a key that has left its pocket still judges a publish.
pub fn a_remembered_rank_judges_a_publish_test() -> Nil {
  let board =
    leased(standard)
    |> settle(1000, with: Ack, consumer: "one", key: "a")
    |> release(1000, consumer: "one")
  let equal = Publish(row("p", "a", 1))
  let refusal = EqualRank(RecordName("p", "a"))
  assert_refused(board, at: 1000, command: equal, refusal:)
  assert apply(board, 1000, Publish(row("p", "a", 0))).1 == Published(Stale)
  assert apply(board, 1000, Publish(row("p", "a", 2))).1 == Published(NewKey)
  // Ranks of other pockets are never compared.
  assert apply(board, 1000, Publish(row("q", "a", 0))).1 == Published(NewKey)
}

pub fn publish_batch_applies_its_rows_in_order_test() -> Nil {
  let rows = [
    row("p", "a", 5),
    row("p", "a", 5),
    row("p", "a", 4),
    row("p", "b", 1),
    row("p", "a", 6),
    row("q", "a", 1),
  ]
  let #(board, answer) = apply(start(standard), 1000, PublishBatch(rows))
  assert answer
    == BatchPublished([
      RowPublished(Created),
      RowEqualRank,
      RowPublished(Stale),
      RowPublished(NewKey),
      RowPublished(Superseded),
      RowPublished(Created),
    ])
  assert queue(board) == [#(0, "p"), #(3, "q")]
  assert next_position(board) == 5
  assert discards(board)
    == [
      discard("a", 4, ShedStale, at: 1000),
      discard("a", 5, ShedSuperseded, at: 1000),
    ]
  assert apply(board, 1000, PublishBatch([])) == #(board, BatchPublished([]))
}

/// Ruling O30: the ranks of all rows first, then their names, and no row is
/// applied if one is bad.
pub fn publish_batch_is_refused_whole_test() -> Nil {
  let board = two_pockets(standard)
  let good = row("p", "new", 1)
  let bad_name = row("p", "..", 1)
  let bad_rank = row("p", "b", last + 1)
  let name_refusal = InvalidRecordName(bad_name.name)
  let rank_refusal = RankOutOfRange(bad_rank.name)
  use #(rows, refusal) <- list.each([
    #([good, bad_name], name_refusal),
    #([good, bad_rank], rank_refusal),
    #([good, bad_name, bad_rank], rank_refusal),
    #([row("p", "a", 1), bad_name], name_refusal),
  ])
  assert_refused(board, at: 2000, command: PublishBatch(rows), refusal:)
}

pub fn never_refused_for_capacity_test() -> Nil {
  let count = 3000
  let rows =
    int.range(0, count, [], fn(rows, number) {
      let key = int.to_string(number)
      [row("p", key, 1), row("p", key, 2), row(key, "a", 1), ..rows]
    })
  let #(board, answer) = apply(start(standard), 1000, PublishBatch(rows))
  let assert BatchPublished(rows:) = answer
  assert !list.contains(rows, RowEqualRank)
  assert list.length(discards(board)) == count
  let Snapshot(pockets:, ..) = board.snapshot(board)
  assert dict.size(pockets) == count + 1
  let assert Ok(pocket) = dict.get(pockets, "p")
  assert pocket.record_count(pocket) == count
}

/// Six held records, one for each mark with and without a newer version behind
/// it. They stand at 1 to 6, and the newer versions of "b", "d" and "f" at 7, 8
/// and 9. The lease of consumer "one" ends at 1130.
fn six_held() -> Board {
  let keys = ["a", "b", "c", "d", "e", "f"]
  let board =
    start(standard)
    |> publish(1000, list.map(keys, fn(key) { #("p", key, 1) }))
    |> after(1000, Pull("one", 6))
    |> publish(1000, [#("p", "b", 2), #("p", "d", 2), #("p", "f", 2)])
  board
  |> settle(1010, with: Ack, consumer: "one", key: "c")
  |> settle(1010, with: Ack, consumer: "one", key: "d")
  |> settle(1020, with: Nack, consumer: "one", key: "f")
  |> settle(1030, with: Nack, consumer: "one", key: "e")
}

/// Every version leaves as acked, as a discard or as a dead letter, and the
/// entries are created in the order of the held records, however the lease ends
/// (`KeepShedVersions`, `HeldRecordsOldestFirst`, `MarksStandHoweverLeaseEnds`,
/// `NothingLostWhileHeld`).
pub fn every_drop_is_visible_test() -> Nil {
  let released = six_held() |> release(1130, consumer: "one")
  let lapsed = six_held() |> tick(1130)
  assert queue(released) == [#(10, "p")]
  assert queue(lapsed) == [#(0, "p")]
  use board <- list.each([released, lapsed])
  assert discards(board) == [discard("b", 1, ShedSuperseded, at: 1130)]
  assert dead_letters(board)
    == [
      dead_letter("e", 1, nacked_at: 1030, ended_at: 1130),
      dead_letter("f", 1, nacked_at: 1020, ended_at: 1130),
    ]
  // Behind a marked version, the newer one stands where it arrived.
  let #(_, records) = pulled(board, at: 1130, consumer: "two", limit: 10)
  assert records == ["a1", "b2", "d2", "f2"]
}

pub fn oldest_slot_newest_payload_test() -> Nil {
  let traced =
    Payload(bytes: <<"old">>, trace_context: Some(TraceContext("00-1", None)))
  let name = RecordName("p", "a")
  let board =
    start(standard)
    |> after(1000, Publish(Row(name:, rank: 1, payload: traced)))
    |> publish(1000, [#("p", "b", 1)])
  // Not held: the newer version takes the place, and no trace context.
  let board = publish(board, 1000, [#("p", "a", 2)])
  let assert [Discard(payload:, ..)] = discards(board)
  assert payload == traced
  let #(board, answer) = apply(board, 1000, Pull("one", 1))
  let assert Batch(records:, ..) = answer
  assert records == [handed_out("a", 2, Unsettled)]
  // Held and unsettled: the version behind it takes the place at the end, and
  // the held one keeps its payload until then.
  let board =
    after(board, 1000, Publish(Row(name:, rank: 3, payload: traced)))
    |> publish(1000, [#("p", "a", 4)])
  let assert Some(view) = board.lease_view(board:, consumer: "one")
  assert view.held_records == [handed_out("a", 2, Unsettled)]
  let board = release(board, 1000, consumer: "one")
  let #(_, answer) = apply(board, 1000, Pull("one", 2))
  let assert Batch(records:, ..) = answer
  assert records
    == [handed_out("a", 4, Unsettled), handed_out("b", 1, Unsettled)]
}

// --- Consuming: pull --------------------------------------------------------

pub fn pull_claims_front_pocket_test() -> Nil {
  let board = two_pockets(standard)
  let assert Ok(id) = lease_id.next(at_ms: 1000, seed:, last_id: 0)
  let #(board, answer) = apply(board, 1000, Pull("one", 2))
  let records = [handed_out("a", 1, Unsettled), handed_out("b", 1, Unsettled)]
  assert answer
    == Batch(lease_id: id, pocket_key: "p", expires_at: 1100, records:)
  assert queue(board) == [#(4, "q")]
  assert position(board, "p") == Some(0)
  assert latest(board) == Some(1000)
  assert next_position(board) == 6
  let lease = inspect.Lease(id, "p", "one", 1000, 1100, 0)
  let Snapshot(leases:, consumers:, lease_expiries:, last_lease_id:, ..) =
    board.snapshot(board)
  assert dict.to_list(leases) == [#(id, lease)]
  assert dict.to_list(consumers) == [#("one", id)]
  assert lease_expiries == [#(1100, lease)]
  assert last_lease_id == lease_id.to_int(id)
}

pub fn pull_within_lease_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  let batch = fn(expires_at, records) {
    Batch(lease_id: id, pocket_key: "p", expires_at:, records:)
  }
  let #(more, answer) = apply(board, 1050, Pull("one", 5))
  assert answer == batch(1150, [handed_out("c", 1, Unsettled)])
  assert latest(more) == Some(1050)
  assert queue(more) == [#(4, "q")]
  // An empty batch extends the lease too, for any limit.
  let #(more, answer) = apply(more, 1060, Pull("one", 5))
  assert answer == batch(1160, [])
  let #(more, answer) = apply(more, 1070, Pull("one", 0))
  assert answer == batch(1170, [])
  let #(more, answer) = apply(more, 1080, Pull("one", -1))
  assert answer == batch(1180, [])
  assert latest(more) == Some(1080)
  assert board.last_lease_id(more) == lease_id.to_int(id)
}

pub fn pull_finds_no_pocket_test() -> Nil {
  assert_unchanged(
    start(standard),
    at: 1000,
    command: Pull("one", 1),
    answer: NoPocketAvailable,
  )
  // Held, idle and parked pockets are not queued.
  let board =
    leased(Config(..standard, max_consecutive_expiries: 1))
    |> tick(1100)
    |> after(1100, Pull("two", 1))
    |> publish(1100, [#("r", "z", 1)])
    |> after(1100, Pull("three", 1))
    |> settle(1100, with: Ack, consumer: "three", key: "z")
    |> release(1100, consumer: "three")
  let command = Pull("one", 1)
  assert_unchanged(board, at: 1200, command:, answer: NoPocketAvailable)
}

pub fn pull_claims_nothing_test() -> Nil {
  use board <- list.each([start(standard), two_pockets(standard)])
  use limit <- list.each([0, -1])
  let command = Pull("one", limit)
  assert_unchanged(board, at: 1000, command:, answer: NothingClaimed)
}

/// Rulings O29 and O32: this is no refusal, and the pocket stays queued.
pub fn a_failed_lease_id_source_changes_nothing_test() -> Nil {
  let failed = fn(board, now_ms, cause) {
    let answer = Failed(LeaseIdSourceFailed(cause))
    assert_unchanged(board, at: now_ms, command: Pull("one", 1), answer:)
  }
  let board = two_pockets(standard)
  failed(board, 281_474_976_710_656, lease_id.TimestampOutOfRange)
  failed(board, -1, lease_id.TimestampOutOfRange)
  let assert Ok(empty) =
    board.start_with_last_lease_id(config: standard, last_lease_id: 7)
  let board = publish(empty, 1000, [#("p", "a", 1)])
  failed(board, 1000, lease_id.LastIdInvalid)
}

pub fn consumer_id_accepted_on_first_use_test() -> Nil {
  let board = leased(standard)
  assert board.lease_view(board:, consumer: "") == None
  let #(board, records) = pulled(board, at: 1000, consumer: "", limit: 1)
  assert records == ["x1"]
  // Two workers with one id share the lease.
  let #(board, records) = pulled(board, at: 1000, consumer: "one", limit: 9)
  assert records == ["c1"]
  assert dict.size(board.snapshot(board).leases) == 2
}

pub fn exclusive_pocket_test() -> Nil {
  let #(board, records) =
    leased(standard) |> pulled(at: 1000, consumer: "two", limit: 9)
  assert records == ["x1"]
  let command = Pull("three", 9)
  assert_unchanged(board, at: 1000, command:, answer: NoPocketAvailable)
}

pub fn lease_ids_never_reused_test() -> Nil {
  let #(_, ids) =
    int.range(0, 50, #(two_pockets(standard), []), fn(done, number) {
      let #(board, ids) = done
      // The reading goes back and stands still, and the ids still rise.
      let now_ms = 1000 - number / 2
      let board = after(board, now_ms, Pull("one", 1))
      let id = lease_id.to_int(lease_of(board, "one"))
      #(release(board, now_ms, consumer: "one"), [id, ..ids])
    })
  assert list.sort(list.unique(ids), int.compare) == list.reverse(ids)
}

pub fn oldest_first_test() -> Nil {
  let board = two_pockets(Config(..standard, max_pull_batch: 2))
  let #(board, records) = pulled(board, at: 1000, consumer: "one", limit: 9)
  assert records == ["a1", "b1"]
  let #(board, records) = pulled(board, at: 1000, consumer: "one", limit: 9)
  assert records == ["c1"]
  let #(_, records) = pulled(board, at: 1000, consumer: "two", limit: 1)
  assert records == ["x1"]
}

pub fn one_visit_per_key_per_lease_test() -> Nil {
  let board =
    leased(standard)
    |> settle(1000, with: Ack, consumer: "one", key: "a")
    |> settle(1000, with: Nack, consumer: "one", key: "b")
    |> publish(1000, [#("p", "a", 2), #("p", "b", 2)])
  let #(board, records) = pulled(board, at: 1000, consumer: "one", limit: 9)
  assert records == ["c1"]
  let board = release(board, 1000, consumer: "one")
  assert queue(board) == [#(4, "q"), #(8, "p")]
  let board = after(board, 1000, Pull("two", 9))
  let #(_, records) = pulled(board, at: 1000, consumer: "one", limit: 9)
  assert records == ["c1", "a2", "b2"]
}

pub fn strictly_increasing_key_ranks_test() -> Nil {
  let board =
    start(standard)
    |> publish(1000, [#("p", "a", 3)])
    |> after(1000, Pull("one", 1))
    |> publish(1000, [#("p", "a", 2), #("p", "a", 5), #("p", "a", 4)])
    |> release(1000, consumer: "one")
  let #(board, records) = pulled(board, at: 1000, consumer: "two", limit: 9)
  assert records == ["a5"]
  // Unsettled, with nothing newer: the same version again.
  let board = release(board, 1000, consumer: "two")
  let #(_, records) = pulled(board, at: 1000, consumer: "one", limit: 9)
  assert records == ["a5"]
}

pub fn held_set_stable_until_lease_ends_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  let board =
    board
    |> publish(1000, [#("p", "a", 2), #("p", "a", 3), #("p", "b", 0)])
    |> settle(1010, with: Nack, consumer: "one", key: "b")
    |> after(1020, Pull("one", 9))
    |> tick(1119)
  // In order of position, whatever was marked or pulled first
  // (`HeldRecordsOldestFirst`).
  assert board.lease_view(board:, consumer: "one")
    == Some(
      LeaseView(lease_id: id, pocket_key: "p", expires_at: 1120, held_records: [
        handed_out("a", 1, Unsettled),
        handed_out("b", 1, Nacked),
        handed_out("c", 1, Unsettled),
      ]),
    )
}

/// The view follows positions, and not the order of the pulls: "a" waits at a
/// later place than "b" once it was acked with a newer version behind it.
pub fn held_records_oldest_first_test() -> Nil {
  let board =
    leased(standard)
    |> publish(1000, [#("p", "a", 2)])
    |> settle(1000, with: Ack, consumer: "one", key: "a")
    |> release(1000, consumer: "one")
    |> after(1000, Pull("two", 1))
  let #(board, records) = pulled(board, at: 1000, consumer: "one", limit: 1)
  assert records == ["b1"]
  let board = after(board, 1000, Pull("one", 2))
  let assert Some(view) = board.lease_view(board:, consumer: "one")
  assert list.map(view.held_records, fn(record) { record.key })
    == ["b", "c", "a"]
}

pub fn lease_view_test() -> Nil {
  let board = leased(standard)
  let view = fn(board) { board.lease_view(board:, consumer: "one") }
  assert view(two_pockets(standard)) == None
  let marked = settle(board, 1000, with: Ack, consumer: "one", key: "a")
  let assert Some(LeaseView(held_records:, ..)) = view(marked)
  assert held_records
    == [handed_out("a", 1, Acked), handed_out("b", 1, Unsettled)]
  assert view(release(board, 1000, consumer: "one")) == None
  assert view(tick(board, 1100)) == None
  assert board.lease_view(board:, consumer: "two") == None
}

// --- Consuming: ack, nack, renew and release --------------------------------

pub fn ack_and_nack_mark_a_record_test() -> Nil {
  use #(command, other, mark) <- list.each([
    #(Ack, Nack, Acked),
    #(Nack, Ack, Nacked),
  ])
  let board = leased(standard)
  let id = lease_of(board, "one")
  let name = RecordName("p", "a")
  let #(board, answer) = apply(board, 1010, command("one", id, name))
  assert answer == Marked(expires_at: 1110)
  assert latest(board) == Some(1010)
  // A repeat succeeds and extends the lease, and the first mark stands.
  let #(board, answer) = apply(board, 1020, command("one", id, name))
  assert answer == Marked(expires_at: 1120)
  let assert Some(view) = board.lease_view(board:, consumer: "one")
  assert view.held_records
    == [handed_out("a", 1, mark), handed_out("b", 1, Unsettled)]
  let conflict = other("one", id, name)
  assert_refused(
    board,
    at: 1030,
    command: conflict,
    refusal: MarkConflict(name),
  )
}

pub fn ack_and_nack_refusals_in_order_test() -> Nil {
  let marked = leased(standard) |> after(1000, Pull("two", 1))
  let one = lease_of(marked, "one")
  let two = lease_of(marked, "two")
  use #(command, other) <- list.each([#(Ack, Nack), #(Nack, Ack)])
  let board = settle(marked, 1000, with: other, consumer: "one", key: "a")
  let a = RecordName("p", "a")
  let nowhere = RecordName("", "")
  let not_held = RecordName("p", "c")
  let absent = RecordName("p", "z")
  // "b" is held, but in another pocket.
  let wrong_pocket = RecordName("q", "b")
  use #(command, refusal) <- list.each([
    #(command("one", unknown_id(), a), LeaseNotActive),
    #(command("nobody", unknown_id(), nowhere), LeaseNotActive),
    #(command("nobody", two, a), LeaseNotYours),
    #(command("one", two, nowhere), LeaseNotYours),
    #(command("one", two, RecordName("q", "x")), LeaseNotYours),
    #(command("one", one, wrong_pocket), RecordNotHeld(wrong_pocket)),
    #(command("one", one, nowhere), RecordNotHeld(nowhere)),
    #(command("one", one, not_held), RecordNotHeld(not_held)),
    #(command("one", one, absent), RecordNotHeld(absent)),
    #(command("one", one, a), MarkConflict(a)),
  ])
  assert_refused(board, at: 1050, command:, refusal:)
}

pub fn renew_test() -> Nil {
  let board = leased(standard)
  let #(board, answer) =
    apply(board, 1040, Renew("one", lease_of(board, "one")))
  assert answer == Renewed(expires_at: 1140)
  assert expires_at(board, "one") == Some(1140)
  assert latest(board) == Some(1040)
}

pub fn renew_and_release_refusals_in_order_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  use command <- list.each([Renew, Release])
  let unknown = command("one", unknown_id())
  assert_refused(board, at: 1040, command: unknown, refusal: LeaseNotActive)
  let stolen = command("two", id)
  assert_refused(board, at: 1040, command: stolen, refusal: LeaseNotYours)
}

pub fn release_ends_lease_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  // With records left, the pocket goes to the back.
  let #(released, answer) = apply(board, 1040, Release("one", id))
  assert answer == Released(lease_id: id, pocket: Queued)
  assert queue(released) == [#(4, "q"), #(6, "p")]
  assert next_position(released) == 7
  assert latest(released) == Some(1040)
  assert board.snapshot(released).lease_expiries == []
  // Without any it goes idle, and uses no number.
  let board = after(two_pockets(standard), 1000, Pull("zero", 1))
  let board = after(board, 1000, Pull("one", 1))
  let board = settle(board, 1000, with: Ack, consumer: "one", key: "x")
  let id = lease_of(board, "one")
  let #(released, answer) = apply(board, 1040, Release("one", id))
  assert answer == Released(lease_id: id, pocket: Idle)
  assert is_idle(released, "q")
  assert queue(released) == []
  assert next_position(released) == 6
}

pub fn actions_name_their_lease_test() -> Nil {
  let board = leased(standard)
  let old = lease_of(board, "one")
  let name = RecordName("p", "a")
  let lapsed = tick(board, 1100) |> after(1100, Pull("one", 1))
  let released = release(board, 1000, consumer: "one")
  let released = after(released, 1000, Pull("two", 1))
  let released = after(released, 1000, Pull("one", 1))
  // The same consumer holds the same pocket and record again.
  use board <- list.each([lapsed, released])
  let assert Some(view) = board.lease_view(board:, consumer: "one")
  assert view.pocket_key == "p"
  assert view.held_records == [handed_out("a", 1, Unsettled)]
  use command <- list.each([
    Ack("one", old, name),
    Nack("one", old, name),
    Renew("one", old),
    Release("one", old),
  ])
  assert_refused(board, at: 1100, command:, refusal: LeaseNotActive)
}

/// Until the tick, a lease past its time can still be extended or released.
pub fn expiry_recovers_within_ttl_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  let a = RecordName("p", "a")
  list.each(
    [Pull("one", 0), Ack("one", id, a), Nack("one", id, a), Renew("one", id)],
    fn(command) {
      let late = after(board, 1500, command)
      assert expires_at(late, "one") == Some(1600)
      assert apply(late, 1599, Tick).1 == Ticked(TickReport([], 0, 0))
      assert apply(late, 1600, Tick).1 == Ticked(TickReport([id], 0, 0))
    },
  )
  assert release(board, 1500, consumer: "one") |> queue
    == [#(4, "q"), #(6, "p")]
  // After the tick, what was held can be pulled again at once.
  let lapsed = tick(board, 1100)
  let #(_, records) = pulled(lapsed, at: 1100, consumer: "two", limit: 9)
  assert records == ["a1", "b1", "c1"]
}

// --- Timekeeping ------------------------------------------------------------

pub fn lease_lapses_at_its_expiry_and_not_before_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  assert apply(board, 1099, Tick).1 == Ticked(TickReport([], 0, 0))
  let #(lapsed, answer) = apply(board, 1100, Tick)
  assert answer == Ticked(TickReport([id], 0, 0))
  let Snapshot(leases:, consumers:, lease_expiries:, ..) =
    board.snapshot(lapsed)
  assert #(leases, consumers, lease_expiries) == #(dict.new(), dict.new(), [])
}

pub fn lease_expiry_keeps_place_test() -> Nil {
  let board = leased(standard) |> tick(1100)
  assert queue(board) == [#(0, "p"), #(4, "q")]
  assert next_position(board) == 6
  assert lapses(board) == [#("p", 1)]
  // A claim moves the count to the lease, and a renew and a pull leave it.
  let board = after(board, 1100, Pull("one", 1)) |> after(1100, Pull("one", 1))
  let board = after(board, 1100, Renew("one", lease_of(board, "one")))
  assert lapses(board) == []
  assert expiries(board, "one") == 1
  assert lapses(tick(board, 1200)) == [#("p", 2)]
  // A release leaves no count.
  let released = release(board, 1100, consumer: "one")
  assert lapses(released) == []
  // An empty pocket goes idle, and its count is gone.
  let board = after(released, 1100, Pull("one", 1))
  let board = settle(board, 1100, with: Ack, consumer: "one", key: "x")
  let board = tick(board, 1200)
  assert is_idle(board, "q")
  assert lapses(board) == []
}

/// `MarkedPocketHasNoExpiries`: an ack and a nack are progress.
pub fn a_mark_sets_the_lapses_to_zero_test() -> Nil {
  let board =
    leased(standard) |> tick(1100) |> after(1100, Pull("one", 2)) |> tick(1200)
  assert lapses(board) == [#("p", 2)]
  let board = after(board, 1200, Pull("one", 2))
  assert expiries(board, "one") == 2
  use command <- list.each([Ack, Nack])
  let marked = settle(board, 1200, with: command, consumer: "one", key: "a")
  assert expiries(marked, "one") == 0
  assert lapses(tick(marked, 1300)) == [#("p", 1)]
}

pub fn lease_expiry_parks_pocket_test() -> Nil {
  let lapse = fn(board, now_ms) {
    after(board, now_ms, Pull("one", 2)) |> tick(now_ms + 100)
  }
  let twice = two_pockets(standard) |> lapse(1000) |> lapse(1100)
  assert queue(twice) == [#(0, "p"), #(4, "q")]
  let parked = lapse(twice, 1200)
  assert is_parked(parked, "p")
  assert queue(parked) == [#(4, "q")]
  assert position(parked, "p") == None
  assert lapses(parked) == []
  assert next_position(parked) == 6
  // Time alone leaves it parked.
  assert is_parked(tick(parked, 9_000_000), "p")
}

/// With a limit of 1 a pocket parks on its first lapse, also without records,
/// and its nacked records still become dead letters.
pub fn lease_expiry_parks_an_empty_pocket_test() -> Nil {
  let board =
    start(Config(..standard, max_consecutive_expiries: 1))
    |> publish(1000, [#("p", "a", 1)])
    |> after(1000, Pull("one", 1))
    |> settle(1000, with: Nack, consumer: "one", key: "a")
    |> tick(1100)
  assert is_parked(board, "p")
  assert dead_letters(board)
    == [dead_letter("a", 1, nacked_at: 1000, ended_at: 1100)]
  let board = publish(board, 1100, [#("p", "a", 2)])
  assert queue(board) == [#(4, "p")]
}

pub fn tick_moves_time_on_test() -> Nil {
  let #(board, answer) = apply(start(standard), 1000, Tick)
  assert answer == Ticked(TickReport([], 0, 0))
  assert latest(board) == Some(1000)
}

pub fn time_never_decreases_test() -> Nil {
  let board = leased(standard) |> tick(1050)
  let id = lease_of(board, "one")
  let a = RecordName("p", "a")
  // A reading behind the latest time is held at it, and so is a repeated one.
  use now_ms <- list.each([900, 1050])
  list.each(
    [
      Pull("one", 1),
      Ack("one", id, a),
      Nack("one", id, a),
      Renew("one", id),
    ],
    fn(command) {
      let board = after(board, now_ms, command)
      assert latest(board) == Some(1050)
      assert expires_at(board, "one") == Some(1150)
    },
  )
  assert latest(tick(board, now_ms)) == Some(1050)
  assert latest(release(board, now_ms, consumer: "one")) == Some(1050)
  let shed = publish(board, now_ms, [#("p", "c", 2)])
  assert discards(shed) == [discard("c", 1, ShedSuperseded, at: 1050)]
}

pub fn discard_decays_test() -> Nil {
  let board = two_pockets(standard) |> publish(1000, [#("p", "a", 2)])
  assert apply(board, 1499, Tick).1 == Ticked(TickReport([], 0, 0))
  let #(decayed, answer) = apply(board, 1500, Tick)
  assert answer == Ticked(TickReport([], discards: 1, dead_letters: 0))
  assert discards(decayed) == []
}

pub fn dead_letter_decays_test() -> Nil {
  let board =
    leased(standard)
    |> settle(1000, with: Nack, consumer: "one", key: "a")
    |> release(1050, consumer: "one")
  // From the end of the lease, and not from the nack.
  assert apply(board, 1749, Tick).1 == Ticked(TickReport([], 0, 0))
  let #(decayed, answer) = apply(board, 1750, Tick)
  assert answer == Ticked(TickReport([], discards: 0, dead_letters: 1))
  assert dead_letters(decayed) == []
}

/// What a lapse sheds with a lifetime of 0 decays in the same tick.
pub fn tick_drains_test() -> Nil {
  let config = Config(..standard, discard_ttl_ms: 0, dead_letter_ttl_ms: 0)
  let board =
    leased(config)
    |> publish(1000, [#("p", "b", 2)])
    |> settle(1000, with: Nack, consumer: "one", key: "a")
  let #(board, answer) = apply(board, 1100, Tick)
  let assert Ticked(TickReport(lapsed: [_], discards: 1, dead_letters: 1)) =
    answer
  assert #(discards(board), dead_letters(board)) == #([], [])
  assert apply(board, 1100, Tick) == #(board, Ticked(TickReport([], 0, 0)))
}

/// With a lifetime of 0, a lease is due at the time it was granted.
pub fn a_lease_without_a_lifetime_lapses_at_once_test() -> Nil {
  let board = leased(Config(..standard, lease_ttl_ms: 0))
  let id = lease_of(board, "one")
  let board = settle(board, 1000, with: Ack, consumer: "one", key: "a")
  assert apply(board, 0, Tick).1 == Ticked(TickReport([id], 0, 0))
}

/// The example of docs/explanation/tick-order.md: A is granted before B, and
/// renewed after it to the same time. A third lease has an earlier time.
pub fn tick_applies_in_order_test() -> Nil {
  let board =
    start(standard)
    |> publish(1000, [#("p", "a", 1), #("q", "b", 1), #("r", "c", 1)])
    |> after(1000, Pull("A", 1))
    |> after(1000, Pull("B", 1))
    |> after(1000, Pull("C", 1))
  let a = lease_of(board, "A")
  let b = lease_of(board, "B")
  let c = lease_of(board, "C")
  let board =
    board
    |> after(1020, Renew("B", b))
    |> after(1020, Renew("A", a))
    |> after(1010, Renew("C", c))
  assert apply(board, 1200, Tick).1 == Ticked(TickReport([a, b, c], 0, 0))
  let board = after(board, 1030, Renew("A", a))
  assert apply(board, 1200, Tick).1 == Ticked(TickReport([b, c, a], 0, 0))
}

/// The shed entries of an earlier lapse are created before those of a later one.
pub fn lapses_shed_in_their_order_test() -> Nil {
  let board =
    start(standard)
    |> publish(1000, [#("q", "b", 1), #("p", "a", 1)])
    |> after(1000, Pull("A", 1))
    |> after(1000, Pull("B", 1))
    |> publish(1000, [#("p", "a", 2), #("q", "b", 2)])
  // B, which holds "p", now lapses first.
  let board = after(board, 1010, Renew("A", lease_of(board, "A")))
  let shed = discards(tick(board, 1200))
  assert list.map(shed, fn(entry) { entry.pocket_key }) == ["p", "q"]
}

pub fn a_shed_queue_decays_in_order_test() -> Nil {
  let add = fn(queue, entry, expires_at) {
    shed_queue.add(queue:, entry:, expires_at:)
  }
  let queue =
    shed_queue.new()
    |> add("late", 30)
    |> add("first at 20", 20)
    |> add("early", 10)
    |> add("second at 20", 20)
    |> add("third at 20", 20)
  let #(due, rest) = shed_queue.decay(queue:, now: 9)
  assert #(due, rest) == #([], queue)
  let #(due, rest) = shed_queue.decay(queue:, now: 20)
  assert due == ["early", "first at 20", "second at 20", "third at 20"]
  // The count goes on after a decay, so the order does too.
  let rest = rest |> add("second at 30", 30)
  assert shed_queue.entries(rest) == ["late", "second at 30"]
}

pub fn an_ordered_index_follows_numbers_and_then_bytes_test() -> Nil {
  let places = [
    #(lowest, "z"),
    #(-1, "z"),
    #(0, "a"),
    #(0, "aa"),
    #(0, "b"),
    #(0, "é"),
    #(0, "\u{ffff}"),
    #(0, "😀"),
    #(9, "a"),
    #(10, "a"),
    #(last, "a"),
    #(last + 1, "a"),
  ]
  let index =
    list.fold(list.reverse(places), ordered_index.new(), fn(index, at) {
      ordered_index.insert(index:, at:, entry: at.1)
    })
  assert list.map(ordered_index.to_list(index), fn(entry) { entry.0 }) == places
  assert ordered_index.first(index) == Ok("z")
  let #(due, rest) = ordered_index.take_due(index:, now: 9)
  assert due == ["z", "z", "a", "aa", "b", "é", "\u{ffff}", "😀", "a"]
  let rest = ordered_index.delete(index: rest, at: #(10, "a"))
  assert list.length(ordered_index.to_list(rest)) == 2
  let #(_, none) = ordered_index.take_due(index:, now: last + 1)
  assert ordered_index.first(none) == Error(Nil)
}

// --- The boundary with the pockets ------------------------------------------

pub fn kept_places_keep_the_order_test() -> Nil {
  let board = leased(standard) |> after(1000, Pull("two", 1))
  let renew = fn(board, consumer) {
    after(board, 1050, Renew(consumer, lease_of(board, consumer)))
  }
  use first_to_stay <- list.each(["one", "two"])
  let half = renew(board, first_to_stay) |> tick(1100)
  assert list.length(queue(half)) == 1
  assert queue(tick(half, 1150)) == [#(0, "p"), #(4, "q")]
}

/// The note of the first nack is the board's time, not the reading.
pub fn held_nack_not_after_latest_test() -> Nil {
  let board =
    leased(standard)
    |> tick(1050)
    |> settle(900, with: Nack, consumer: "one", key: "a")
    |> settle(1060, with: Nack, consumer: "one", key: "a")
    |> release(1070, consumer: "one")
  assert dead_letters(board)
    == [dead_letter("a", 1, nacked_at: 1050, ended_at: 1070)]
}

/// The layout of a board inside `pachinko/board`, for putting one into a state
/// that it takes too long to reach, or cannot reach.
const next_position_field = 3

const pockets_field = 6

@external(erlang, "erlang", "setelement")
fn set_field(field: Int, board: Board, value: a) -> Board

/// `NumbersRise` holds while the next number is at most 2^63 - 3 before a publish
/// or a release. Beyond that the board stops rather than use a wrong number.
pub fn numbers_rise_up_to_the_limit_test() -> Nil {
  let limit = last - 2
  let at_limit = set_field(next_position_field, leased(standard), limit)
  let #(board, answer) = apply(at_limit, 1000, Publish(row("r", "z", 1)))
  assert answer == Published(Created)
  assert position(board, "r") == Some(limit)
  assert next_position(board) == last
  let released = release(at_limit, 1000, consumer: "one")
  assert position(released, "p") == Some(limit)
  assert next_position(released) == limit + 1
  // Both of the last two numbers, for a pocket that a new key revives.
  let idle =
    after(at_limit, 1000, Pull("two", 1))
    |> settle(1000, with: Ack, consumer: "two", key: "x")
    |> release(1000, consumer: "two")
  assert next_position(idle) == limit
  let revived = publish(idle, 1000, [#("q", "y", 1)])
  assert position(revived, "q") == Some(limit + 1)
  assert_unchanged(
    board,
    at: 1000,
    command: Publish(row("s", "z", 1)),
    answer: Failed(PocketRefused(pocket.NumberOutOfRange)),
  )
}

/// Not reachable, so the board is broken from outside. No part of a command that
/// fails is kept, also in a tick and in a batch.
pub fn a_broken_board_fails_and_changes_nothing_test() -> Nil {
  let board = leased(standard)
  let id = lease_of(board, "one")
  let name = RecordName("p", "a")
  let broken = set_field(pockets_field, board, dict.new())
  let answer = Failed(PocketMissing("p"))
  list.each(
    [
      Pull("one", 1),
      Ack("one", id, name),
      Nack("one", id, name),
      Release("one", id),
      Tick,
    ],
    fn(command) { assert_unchanged(broken, at: 1100, command:, answer:) },
  )
  let command = Pull("two", 1)
  let answer = Failed(PocketMissing("q"))
  assert_unchanged(broken, at: 1100, command:, answer:)
  let full = set_field(next_position_field, board, last - 1)
  let command = PublishBatch([row("r", "z", 1), row("s", "z", 1)])
  let answer = Failed(PocketRefused(pocket.NumberOutOfRange))
  assert_unchanged(full, at: 1100, command:, answer:)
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

/// How many of each there are that the measured calls do not touch.
type Size {
  Size(
    leases: Int,
    pockets: Int,
    records: Int,
    discards: Int,
    dead_letters: Int,
  )
}

/// One lease, one discard and one dead letter are due at 5000, and everything
/// else later. Consumer "one" holds "a" and "b" of pocket "p", and consumer
/// "none" has acked the one record of pocket "q". Pocket "front" is the first in
/// line, and has as many records as "p".
fn large(size: Size) -> Board {
  let many = fn(board, count, command) {
    use board, number <- int.range(0, count, board)
    after(board, 5000, command(int.to_string(number)))
  }
  let nack = fn(name) { RecordName("nacked", name) }
  let board =
    start(Config(..standard, max_pull_batch: 1_000_000))
    |> publish(1000, [#("due", "a", 1), #("due", "b", 1), #("due", "b", 0)])
    |> after(1000, Pull("due", 1))
    |> settle(1000, with: Nack, consumer: "due", key: "a")
    |> release(1000, consumer: "due")
    |> after(1000, Pull("due", 1))
    |> many(size.leases, fn(name) { Publish(row("leased" <> name, "a", 1)) })
    |> many(size.leases, fn(name) { Pull("consumer" <> name, 1) })
    |> many(size.dead_letters, fn(name) { Publish(row("nacked", name, 1)) })
    |> after(5000, Pull("nacks", size.dead_letters))
  let id = lease_of(board, "nacks")
  board
  |> many(size.dead_letters, fn(name) { Nack("nacks", id, nack(name)) })
  |> after(5000, Release("nacks", id))
  |> publish(5000, [#("p", "a", 1), #("p", "b", 1)])
  |> many(size.records, fn(name) { Publish(row("p", "more" <> name, 1)) })
  |> after(5000, Pull("one", 2))
  |> publish(5000, [#("q", "a", 1)])
  |> after(5000, Pull("none", 1))
  |> settle(5000, with: Ack, consumer: "none", key: "a")
  |> many(size.records, fn(name) { Publish(row("front", "more" <> name, 1)) })
  |> publish(5000, [#("stale", "a", 1)])
  |> many(size.discards, fn(_) { Publish(row("stale", "a", 0)) })
  |> many(size.pockets, fn(name) { Publish(row("pocket" <> name, "a", 1)) })
}

/// The calls that touch few entries of each kind, whatever the board has.
fn costs(board: Board) -> List(#(String, Int)) {
  let id = lease_of(board, "one")
  let a = RecordName("p", "a")
  let nacked = settle(board, 5000, with: Nack, consumer: "one", key: "a")
  let apply = fn(board, command) { cost(fn() { apply(board, 5000, command) }) }
  let batch = [row("new", "a", 1), row("front", "new", 1)]
  [
    #("publish created", apply(board, Publish(row("new", "a", 1)))),
    #("publish new_key", apply(board, Publish(row("front", "new", 1)))),
    #("publish superseded", apply(board, Publish(row("front", "more1", 2)))),
    #("publish stale", apply(board, Publish(row("front", "more1", 0)))),
    #("publish deferred", apply(board, Publish(row("p", "a", 2)))),
    #("publish equal", apply(board, Publish(row("p", "a", 1)))),
    #("publish revives", apply(board, Publish(row("nacked", "new", 1)))),
    #("publish batch", apply(board, PublishBatch(batch))),
    #("pull front", apply(board, Pull("new", 5))),
    #("pull within", apply(board, Pull("one", 5))),
    #("ack", apply(board, Ack("one", id, a))),
    #("nack", apply(board, Nack("one", id, a))),
    #("renew", apply(board, Renew("one", id))),
    #("release", apply(nacked, Release("one", id))),
    #("release idle", apply(board, Release("none", lease_of(board, "none")))),
    #("tick", apply(board, Tick)),
    #("lease_view", cost(fn() { board.lease_view(board:, consumer: "one") })),
    #("last_lease_id", cost(fn() { board.last_lease_id(board) })),
  ]
}

/// Forty times as many of one kind, and less than double the work of each call
/// that does not touch them. A walk would be forty times the work, and the last
/// line shows that this would be seen.
pub fn cost_does_not_follow_what_a_call_does_not_touch_test() -> Nil {
  let size = Size(250, 250, 250, 250, 250)
  let small = large(size)
  let assert Ticked(TickReport(lapsed: [_], discards: 1, dead_letters: 1)) =
    apply(small, 5000, Tick).1
  let many = 10_000
  let many_leases = large(Size(..size, leases: many))
  let costs_of_small = costs(small)
  list.each(
    [
      many_leases,
      large(Size(..size, pockets: many)),
      large(Size(..size, records: many)),
      large(Size(..size, discards: many)),
      large(Size(..size, dead_letters: many)),
    ],
    fn(board) {
      use #(#(name, before), #(_, after)) <- list.each(list.zip(
        costs_of_small,
        costs(board),
      ))
      assert #(name, after < 2 * before) == #(name, True)
    },
  )
  let walk = fn(board) { cost(fn() { apply(board, 5100, Tick) }) }
  assert walk(many_leases) > 20 * walk(small)
}
