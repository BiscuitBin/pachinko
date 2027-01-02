//// One deployment's board: its pockets, the order of the queued ones, the
//// leases, the shed queues and the time. docs/specs/pachinko.allium says what it
//// does.
////
//// A board is an immutable value without effects. Every change goes through
//// `apply`, which takes the time and the random bits as arguments. So whoever
//// owns the board can store a change before anybody sees it.
////
//// Times are milliseconds since the Unix epoch.

import gleam/bool
import gleam/dict.{type Dict}
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/pair
import gleam/result
import pachinko/board/inspect.{type Lease, type Snapshot, Lease, Snapshot}
import pachinko/board/ordered_index.{type OrderedIndex}
import pachinko/board/shed_queue.{
  type DeadLetter, type Discard, type ShedQueue, DeadLetter, Discard,
}
import pachinko/config.{
  type ConfigBound, DeadLetterTtlNonNegative, DiscardTtlNonNegative,
  ExpiryLimitPositive, LeaseTtlNonNegative, PullBatchPositive,
}
import pachinko/lease_id.{type LeaseId, LastIdInvalid, TimestampOutOfRange}
import pachinko/payload.{type Payload}
import pachinko/pocket.{
  type BatchRecord, type Place, type Pocket, type PocketFate, type ShedVersion,
  BatchRecord, Keep, Move, Park, Queued, ShedNacked, ShedStale, ShedSuperseded,
}
import pachinko/rank.{type Rank}
import pachinko/record_name.{type RecordName, RecordName}

/// The `config` of the specification. A lifetime may be 0.
pub type Config {
  Config(
    lease_ttl_ms: Int,
    max_consecutive_expiries: Int,
    max_pull_batch: Int,
    discard_ttl_ms: Int,
    dead_letter_ttl_ms: Int,
  )
}

pub opaque type Board {
  Board(
    config: Config,
    /// The next number of the one counter that numbers pockets and records.
    next_position: Int,
    /// The latest time that a rule used, and `None` before the first.
    latest: Option(Int),
    last_lease_id: Int,
    pockets: Dict(String, BoardPocket),
    /// The queued pockets, by position. Only `put_pocket` changes it.
    pocket_queue: PocketQueue,
    /// The active leases three times: by id, by consumer, and by `expires_at`
    /// and then in the order they were granted, which is that of their ids. Only
    /// `extend` and `forget_lease` change them.
    leases: Dict(LeaseId, Lease),
    consumers: Dict(String, LeaseId),
    lease_expiries: OrderedIndex(Int, Lease),
    /// How many leases in a row have lapsed on a pocket that is queued after a
    /// lapse. A claim moves the count to the lease.
    lapsed_pockets: Dict(String, Int),
    discards: ShedQueue(Discard),
    dead_letters: ShedQueue(DeadLetter),
  )
}

/// The note of a nack is its time.
type BoardPocket =
  Pocket(Payload, Int)

// --- Commands ---------------------------------------------------------------

pub type Command {
  Publish(row: Row)
  /// All rows, in order, with nothing between them.
  PublishBatch(rows: List(Row))
  Pull(consumer: String, limit: Int)
  Ack(consumer: String, lease_id: LeaseId, name: RecordName)
  Nack(consumer: String, lease_id: LeaseId, name: RecordName)
  Renew(consumer: String, lease_id: LeaseId)
  Release(consumer: String, lease_id: LeaseId)
  /// Lapses the leases that are due, and then removes the shed entries that are.
  Tick
}

/// What a publisher sent, unchecked: the board judges the name and the rank.
pub type Row {
  Row(name: RecordName, rank: Rank, payload: Payload)
}

// --- Answers ----------------------------------------------------------------

/// The specification's answers also repeat the command. Here the caller still has
/// it, so an answer repeats only the id of a released lease (decision 0025), and
/// the name of a refused record.
pub type Answer {
  Published(outcome: PublishOutcome)
  /// One outcome for each row, in the order of the rows.
  BatchPublished(rows: List(RowOutcome))
  Batch(
    lease_id: LeaseId,
    pocket_key: String,
    expires_at: Int,
    records: List(BatchRecord(Payload)),
  )
  /// No pocket is queued.
  NoPocketAvailable
  /// The consumer holds no lease, and its limit was below 1.
  NothingClaimed
  /// The ack or the nack stands, and the lease now ends at this time.
  Marked(expires_at: Int)
  Renewed(expires_at: Int)
  /// The pocket is `Queued` or `Idle`. A release never parks one.
  Released(lease_id: LeaseId, pocket: PocketFate)
  Ticked(report: TickReport)
  /// The board is unchanged.
  Refused(refusal: Refusal)
  /// The board is unchanged, and cannot do what the specification says. This is
  /// no refusal: see `Defect`.
  Failed(defect: Defect)
}

pub type PublishOutcome {
  Created
  NewKey
  Superseded
  Stale
}

/// What a row of a batch came to. An equal rank refuses only its own row.
pub type RowOutcome {
  RowPublished(outcome: PublishOutcome)
  RowEqualRank
}

pub type TickReport {
  TickReport(
    /// The leases that lapsed, in that order.
    lapsed: List(LeaseId),
    /// How many discards and how many dead letters decayed.
    discards: Int,
    dead_letters: Int,
  )
}

/// In the order of the checks. A batch has more than one name, so a refusal
/// about a record says which one.
pub type Refusal {
  RankOutOfRange(name: RecordName)
  InvalidRecordName(name: RecordName)
  EqualRank(name: RecordName)
  LeaseNotActive
  LeaseNotYours
  RecordNotHeld(name: RecordName)
  MarkConflict(name: RecordName)
}

/// Something that the specification rules out. The service stops for it.
pub type Defect {
  /// No lease id can be made, so no pocket can be claimed.
  LeaseIdSourceFailed(cause: lease_id.SourceFailure)
  /// The board broke a promise to a pocket. Only the counter can bring this
  /// about, when it is past the limit that the specification gives it.
  PocketRefused(cause: pocket.Refusal)
  /// A lease names a pocket that is not there.
  PocketMissing(pocket_key: String)
}

/// What a consumer sees of its lease. The held records are in order of position,
/// oldest first, each with its mark.
pub type LeaseView {
  LeaseView(
    lease_id: LeaseId,
    pocket_key: String,
    expires_at: Int,
    held_records: List(BatchRecord(Payload)),
  )
}

/// Why no board starts above a last lease id.
pub type StartRefusal {
  /// Every bound that the configuration breaks, as `start` gives them.
  ConfigRefused(broken_bounds: List(ConfigBound))
  /// The id is neither 0 nor one that the source of the lease ids gives, so no
  /// pocket could ever be claimed (ruling O59).
  LastLeaseIdRefused
}

// --- Calls ------------------------------------------------------------------

/// Starts an empty board, or gives every bound that the configuration breaks, in
/// the order of the specification.
pub fn start(config: Config) -> Result(Board, List(ConfigBound)) {
  empty_board(config:, last_lease_id: 0)
}

/// Starts an empty board whose lease ids are all above `last_lease_id`, which is
/// what `last_lease_id` gave of an earlier board, or 0.
pub fn start_with_last_lease_id(
  config config: Config,
  last_lease_id last_lease_id: Int,
) -> Result(Board, StartRefusal) {
  use board <- result.try(
    empty_board(config:, last_lease_id:) |> result.map_error(ConfigRefused),
  )
  // The source judges the id at any time, and the id it may give is not used.
  case lease_id.next(at_ms: 0, seed: 0, last_id: last_lease_id) {
    Error(LastIdInvalid) -> Error(LastLeaseIdRefused)
    Error(TimestampOutOfRange) | Ok(_) -> Ok(board)
  }
}

fn empty_board(
  config config: Config,
  last_lease_id last_lease_id: Int,
) -> Result(Board, List(ConfigBound)) {
  use <- bool.guard(
    when: broken_bounds(config) != [],
    return: Error(broken_bounds(config)),
  )
  Ok(Board(
    config:,
    next_position: 0,
    latest: None,
    last_lease_id:,
    pockets: dict.new(),
    pocket_queue: ordered_index.new(),
    leases: dict.new(),
    consumers: dict.new(),
    lease_expiries: ordered_index.new(),
    lapsed_pockets: dict.new(),
    discards: shed_queue.new(),
    dead_letters: shed_queue.new(),
  ))
}

fn broken_bounds(config: Config) -> List(ConfigBound) {
  [
    #(ExpiryLimitPositive, config.max_consecutive_expiries >= 1),
    #(PullBatchPositive, config.max_pull_batch >= 1),
    #(LeaseTtlNonNegative, config.lease_ttl_ms >= 0),
    #(DiscardTtlNonNegative, config.discard_ttl_ms >= 0),
    #(DeadLetterTtlNonNegative, config.dead_letter_ttl_ms >= 0),
  ]
  |> list.filter(fn(bound) { !bound.1 })
  |> list.map(pair.first)
}

/// Applies one command at the time `now_ms`. `seed` is the 64 random bits that
/// the service draws once when it starts.
pub fn apply(
  board board: Board,
  command command: Command,
  now_ms now_ms: Int,
  seed seed: Int,
) -> #(Board, Answer) {
  let at = int.max(now_ms, option.unwrap(board.latest, now_ms))
  let applied = case command {
    Publish(row:) -> publish_one(board:, row:, at:)
    PublishBatch(rows:) -> publish_batch(board:, rows:, at:)
    Pull(consumer:, limit:) -> pull(board:, consumer:, limit:, at:, seed:)
    Ack(consumer:, lease_id:, name:) ->
      mark(board:, consumer:, lease_id:, name:, at:, with: pocket.ack)
    Nack(consumer:, lease_id:, name:) -> {
      let nack = fn(pocket, record_key) {
        pocket.nack(pocket:, record_key:, note: Some(at))
      }
      mark(board:, consumer:, lease_id:, name:, at:, with: nack)
    }
    Renew(consumer:, lease_id:) -> renew(board:, consumer:, lease_id:, at:)
    Release(consumer:, lease_id:) -> release(board:, consumer:, lease_id:, at:)
    Tick -> tick(board:, at:)
  }
  case applied {
    Ok(#(board, answer)) -> #(board, answer)
    Error(Refusal(refusal)) -> #(board, Refused(refusal))
    Error(Defect(defect)) -> #(board, Failed(defect))
  }
}

/// The lease that the consumer holds, if any.
pub fn lease_view(
  board board: Board,
  consumer consumer: String,
) -> Option(LeaseView) {
  option.from_result({
    use lease <- result.try(lease_of(board:, consumer:))
    use pocket <- result.map(dict.get(board.pockets, lease.pocket_key))
    let held_records = {
      use held <- list.map(pocket.held_records(pocket))
      let pocket.HeldRecord(key:, rank:, payload:, mark:, ..) = held
      BatchRecord(key:, rank:, payload:, mark:)
    }
    let Lease(id:, pocket_key:, expires_at:, ..) = lease
    LeaseView(lease_id: id, pocket_key:, expires_at:, held_records:)
  })
}

/// The id of the lease granted last, as a number, or what the board started
/// with.
pub fn last_lease_id(board: Board) -> Int {
  board.last_lease_id
}

/// Everything in the board, for tests. It walks every entry.
@internal
pub fn snapshot(board: Board) -> Snapshot {
  Snapshot(
    next_position: board.next_position,
    latest: board.latest,
    last_lease_id: board.last_lease_id,
    pockets: board.pockets,
    pocket_queue: list.map(
      ordered_index.to_list(board.pocket_queue),
      pair.first,
    ),
    leases: board.leases,
    consumers: board.consumers,
    lease_expiries: list.map(
      ordered_index.to_list(board.lease_expiries),
      fn(entry) { #(entry.0.0, entry.1) },
    ),
    lapsed_pockets: board.lapsed_pockets,
    discards: shed_queue.entries(board.discards),
    dead_letters: shed_queue.entries(board.dead_letters),
  )
}

/// Why a command changes nothing. Whatever it had done to the board by then is
/// dropped.
type Stop {
  Refusal(Refusal)
  Defect(Defect)
}

/// In each function below, `at` is the time of the command: the reading, or the
/// latest time if that is later. A board takes it as its latest time only where
/// the specification says so.
type Applied =
  Result(#(Board, Answer), Stop)

// --- Publish ----------------------------------------------------------------

fn publish_one(board board: Board, row row: Row, at at: Int) -> Applied {
  use Nil <- result.try(check_rows([row]))
  use #(board, outcome) <- result.map(publish(board:, row:, at:))
  #(board, Published(outcome))
}

fn publish_batch(
  board board: Board,
  rows rows: List(Row),
  at at: Int,
) -> Applied {
  use Nil <- result.try(check_rows(rows))
  let applied =
    list.try_fold(rows, #(board, []), fn(done, row) {
      let #(board, outcomes) = done
      case publish(board:, row:, at:) {
        Ok(#(board, outcome)) ->
          Ok(#(board, [RowPublished(outcome), ..outcomes]))
        Error(Refusal(EqualRank(_))) -> Ok(#(board, [RowEqualRank, ..outcomes]))
        Error(stop) -> Error(stop)
      }
    })
  use #(board, outcomes) <- result.map(applied)
  #(board, BatchPublished(list.reverse(outcomes)))
}

/// The ranks of all rows come before the names of all rows, as in the order of
/// checks of a request (ruling O30).
fn check_rows(rows: List(Row)) -> Result(Nil, Stop) {
  use Nil <- result.try(
    list.try_each(rows, fn(row) {
      use <- bool.guard(when: rank.valid_rank(row.rank), return: Ok(Nil))
      Error(Refusal(RankOutOfRange(row.name)))
    }),
  )
  list.try_each(rows, fn(row) {
    let RecordName(pocket_key:, record_key:) = row.name
    record_name.valid_record_name(pocket_key:, record_key:)
    |> result.replace_error(Refusal(InvalidRecordName(row.name)))
  })
}

/// Publishes a row with a valid rank and a valid name.
fn publish(
  board board: Board,
  row row: Row,
  at at: Int,
) -> Result(#(Board, PublishOutcome), Stop) {
  let Row(name:, rank:, payload:) = row
  let RecordName(pocket_key:, record_key:) = name
  let next_number = board.next_position
  case dict.get(board.pockets, pocket_key) {
    Error(Nil) -> {
      let created =
        pocket.create(
          key: pocket_key,
          next_number:,
          record_key:,
          rank:,
          payload:,
        )
      use #(pocket, answer) <- result.map(stop_if_refused(created, name:))
      let board = use_numbers(board, answer.used)
      #(put_pocket(board:, before: None, after: pocket), Created)
    }
    Ok(before) -> {
      let published =
        pocket.publish(
          pocket: before,
          record_key:,
          rank:,
          next_number:,
          payload:,
        )
      use #(after, answer) <- result.map(stop_if_refused(published, name:))
      let board =
        use_numbers(board, answer.used)
        |> put_pocket(before: Some(before), after:)
      let board = case answer.shed {
        Some(version) ->
          Board(..board, latest: Some(at))
          |> keep_discard(pocket_key:, version:, at:)
        None -> board
      }
      let outcome = case answer.outcome {
        pocket.NewKey -> NewKey
        pocket.Superseded -> Superseded
        pocket.Stale -> Stale
      }
      #(board, outcome)
    }
  }
}

fn use_numbers(board: Board, used: Int) -> Board {
  Board(..board, next_position: board.next_position + used)
}

// --- Pull -------------------------------------------------------------------

fn pull(
  board board: Board,
  consumer consumer: String,
  limit limit: Int,
  at at: Int,
  seed seed: Int,
) -> Applied {
  case lease_of(board:, consumer:) {
    Ok(lease) -> hand_out(board:, lease:, limit:, at:)
    Error(Nil) if limit < 1 -> Ok(#(board, NothingClaimed))
    Error(Nil) -> claim(board:, consumer:, limit:, at:, seed:)
  }
}

/// Grants a lease on the front pocket of the queue.
fn claim(
  board board: Board,
  consumer consumer: String,
  limit limit: Int,
  at at: Int,
  seed seed: Int,
) -> Applied {
  case ordered_index.first(board.pocket_queue) {
    Error(Nil) -> Ok(#(board, NoPocketAvailable))
    Ok(pocket_key) -> {
      let source = lease_id.next(at_ms: at, seed:, last_id: board.last_lease_id)
      use id <- result.try(
        result.map_error(source, fn(cause) {
          Defect(LeaseIdSourceFailed(cause:))
        }),
      )
      let lapses = result.unwrap(dict.get(board.lapsed_pockets, pocket_key), 0)
      let lease =
        Lease(
          id:,
          pocket_key:,
          consumer:,
          granted_at: at,
          expires_at: at,
          consecutive_expiries: lapses,
        )
      Board(
        ..board,
        last_lease_id: lease_id.to_int(id),
        lapsed_pockets: dict.delete(board.lapsed_pockets, pocket_key),
      )
      |> hand_out(lease:, limit:, at:)
    }
  }
}

/// Hands out records under a lease, which may be a new one.
fn hand_out(
  board board: Board,
  lease lease: Lease,
  limit limit: Int,
  at at: Int,
) -> Applied {
  let limit = int.min(limit, board.config.max_pull_batch)
  use before <- result.try(pocket_of(board:, lease:))
  let pulled = pocket.pull(pocket: before, limit:)
  use #(after, records) <- result.map(stop_if_broken(pulled))
  let #(board, expires_at) =
    put_pocket(board:, before: Some(before), after:) |> extend(lease:, at:)
  let Lease(id:, pocket_key:, ..) = lease
  #(board, Batch(lease_id: id, pocket_key:, expires_at:, records:))
}

// --- Ack, nack, renew and release -------------------------------------------

/// Ack and nack differ only in the call of the pocket.
fn mark(
  board board: Board,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  name name: RecordName,
  at at: Int,
  with mark_record: fn(BoardPocket, String) ->
    Result(BoardPocket, pocket.Refusal),
) -> Applied {
  use lease <- result.try(active_lease(board:, consumer:, lease_id:))
  use <- bool.guard(
    when: lease.pocket_key != name.pocket_key,
    return: Error(Refusal(RecordNotHeld(name))),
  )
  use before <- result.try(pocket_of(board:, lease:))
  let marked = mark_record(before, name.record_key)
  use after <- result.map(stop_if_refused(marked, name:))
  let lease = Lease(..lease, consecutive_expiries: 0)
  let #(board, expires_at) =
    put_pocket(board:, before: Some(before), after:) |> extend(lease:, at:)
  #(board, Marked(expires_at:))
}

fn renew(
  board board: Board,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  at at: Int,
) -> Applied {
  use lease <- result.map(active_lease(board:, consumer:, lease_id:))
  let #(board, expires_at) = extend(board:, lease:, at:)
  #(board, Renewed(expires_at:))
}

fn release(
  board board: Board,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  at at: Int,
) -> Applied {
  use lease <- result.try(active_lease(board:, consumer:, lease_id:))
  let place = Move(board.next_position)
  use #(board, fate) <- result.map(end_lease(board:, lease:, place:, at:))
  let board = case fate {
    Queued -> use_numbers(board, 1)
    pocket.Idle | pocket.Parked -> board
  }
  #(board, Released(lease_id:, pocket: fate))
}

// --- Tick -------------------------------------------------------------------

/// First the lapses and then the decays, which so include what the lapses shed.
fn tick(board board: Board, at at: Int) -> Applied {
  let #(due, _) = ordered_index.take_due(index: board.lease_expiries, now: at)
  let board = Board(..board, latest: Some(at))
  let lapsed =
    list.try_fold(due, board, fn(board, lease) { lapse(board:, lease:, at:) })
  use board <- result.map(lapsed)
  let #(decayed, discards) = shed_queue.decay(queue: board.discards, now: at)
  let #(decayed_letters, dead_letters) =
    shed_queue.decay(queue: board.dead_letters, now: at)
  let report =
    TickReport(
      lapsed: list.map(due, fn(lease) { lease.id }),
      discards: list.length(decayed),
      dead_letters: list.length(decayed_letters),
    )
  #(Board(..board, discards:, dead_letters:), Ticked(report))
}

fn lapse(
  board board: Board,
  lease lease: Lease,
  at at: Int,
) -> Result(Board, Stop) {
  let expiries = lease.consecutive_expiries + 1
  let place = case expiries < board.config.max_consecutive_expiries {
    True -> Keep
    False -> Park
  }
  use #(board, fate) <- result.map(end_lease(board:, lease:, place:, at:))
  case fate {
    Queued -> {
      let lapsed_pockets =
        dict.insert(board.lapsed_pockets, lease.pocket_key, expiries)
      Board(..board, lapsed_pockets:)
    }
    pocket.Idle | pocket.Parked -> board
  }
}

// --- Leases -----------------------------------------------------------------

fn lease_of(
  board board: Board,
  consumer consumer: String,
) -> Result(Lease, Nil) {
  dict.get(board.consumers, consumer) |> result.try(dict.get(board.leases, _))
}

/// The two checks that every action under a lease begins with.
fn active_lease(
  board board: Board,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
) -> Result(Lease, Stop) {
  case dict.get(board.leases, lease_id) {
    Error(Nil) -> Error(Refusal(LeaseNotActive))
    Ok(lease) if lease.consumer != consumer -> Error(Refusal(LeaseNotYours))
    Ok(lease) -> Ok(lease)
  }
}

/// Stores a lease, which may be new, with its time counted from `at`. Gives the
/// new `expires_at` beside the board.
fn extend(board board: Board, lease lease: Lease, at at: Int) -> #(Board, Int) {
  let expires_at = at + board.config.lease_ttl_ms
  let lease = Lease(..lease, expires_at:)
  let board = forget_lease(board, lease.id)
  let board =
    Board(
      ..board,
      latest: Some(at),
      leases: dict.insert(board.leases, lease.id, lease),
      consumers: dict.insert(board.consumers, lease.consumer, lease.id),
      lease_expiries: ordered_index.insert(
        index: board.lease_expiries,
        at: place_of(lease),
        entry: lease,
      ),
    )
  #(board, expires_at)
}

fn forget_lease(board: Board, id: LeaseId) -> Board {
  case dict.get(board.leases, id) {
    Error(Nil) -> board
    Ok(lease) ->
      Board(
        ..board,
        leases: dict.delete(board.leases, id),
        consumers: dict.delete(board.consumers, lease.consumer),
        lease_expiries: ordered_index.delete(
          index: board.lease_expiries,
          at: place_of(lease),
        ),
      )
  }
}

fn place_of(lease: Lease) -> #(Int, Int) {
  #(lease.expires_at, lease_id.to_int(lease.id))
}

/// Ends a lease and the hold of its pocket, and keeps what the pocket sheds.
fn end_lease(
  board board: Board,
  lease lease: Lease,
  place place: Place,
  at at: Int,
) -> Result(#(Board, PocketFate), Stop) {
  use before <- result.try(pocket_of(board:, lease:))
  let ended = pocket.end_hold(pocket: before, place:)
  use #(after, answer) <- result.map(stop_if_broken(ended))
  let board =
    Board(..board, latest: Some(at))
    |> forget_lease(lease.id)
    |> put_pocket(before: Some(before), after:)
  let board =
    list.fold(answer.shed, board, fn(board, version) {
      keep_shed_version(board:, lease:, version:, at:)
    })
  #(board, answer.fate)
}

// --- Shed versions ----------------------------------------------------------

/// A nacked version becomes a dead letter, and any other a discard.
fn keep_shed_version(
  board board: Board,
  lease lease: Lease,
  version version: ShedVersion(Payload, Int),
  at at: Int,
) -> Board {
  let Lease(pocket_key:, consumer:, ..) = lease
  case version.reason {
    ShedSuperseded | ShedStale ->
      keep_discard(board:, pocket_key:, version:, at:)
    ShedNacked -> {
      // `mark` gives every nack a time.
      let nacked_at = option.unwrap(version.note, at)
      let expires_at = at + board.config.dead_letter_ttl_ms
      let entry =
        DeadLetter(
          pocket_key:,
          record_key: version.key,
          rank: version.rank,
          payload: version.payload,
          nacked_by: consumer,
          nacked_at:,
          expires_at:,
        )
      let dead_letters =
        shed_queue.add(queue: board.dead_letters, entry:, expires_at:)
      Board(..board, dead_letters:)
    }
  }
}

fn keep_discard(
  board board: Board,
  pocket_key pocket_key: String,
  version version: ShedVersion(Payload, Int),
  at at: Int,
) -> Board {
  let expires_at = at + board.config.discard_ttl_ms
  let entry =
    Discard(
      pocket_key:,
      record_key: version.key,
      rank: version.rank,
      payload: version.payload,
      reason: version.reason,
      shed_at: at,
      expires_at:,
    )
  let discards = shed_queue.add(queue: board.discards, entry:, expires_at:)
  Board(..board, discards:)
}

// --- Pockets ----------------------------------------------------------------

fn pocket_of(
  board board: Board,
  lease lease: Lease,
) -> Result(BoardPocket, Stop) {
  dict.get(board.pockets, lease.pocket_key)
  |> result.replace_error(Defect(PocketMissing(lease.pocket_key)))
}

/// Stores a pocket after a call, and keeps the pocket queue in step with it.
/// `before` is the pocket as the board has it, if it has one.
fn put_pocket(
  board board: Board,
  before before: Option(BoardPocket),
  after after: BoardPocket,
) -> Board {
  let old_place = option.then(before, queue_place)
  let new_place = queue_place(after)
  let pocket_queue = case old_place == new_place {
    True -> board.pocket_queue
    False ->
      board.pocket_queue |> leave_queue(old_place) |> join_queue(new_place)
  }
  let pockets = dict.insert(board.pockets, pocket.key(after), after)
  Board(..board, pockets:, pocket_queue:)
}

type PocketQueue =
  OrderedIndex(String, String)

fn leave_queue(
  queue: PocketQueue,
  place: Option(#(Int, String)),
) -> PocketQueue {
  case place {
    Some(at) -> ordered_index.delete(index: queue, at:)
    None -> queue
  }
}

fn join_queue(
  queue: PocketQueue,
  place: Option(#(Int, String)),
) -> PocketQueue {
  case place {
    Some(at) -> ordered_index.insert(index: queue, at:, entry: at.1)
    None -> queue
  }
}

/// Where a pocket stands in the pocket queue. Only a queued pocket is in it: a
/// held one has a position too.
fn queue_place(pocket: BoardPocket) -> Option(#(Int, String)) {
  use <- bool.guard(when: !pocket.is_queued(pocket), return: None)
  use position <- option.map(pocket.position(pocket))
  #(position, pocket.key(pocket))
}

/// What a refusal of a pocket means for a command about one record.
fn stop_if_refused(
  answer: Result(answer, pocket.Refusal),
  name name: RecordName,
) -> Result(answer, Stop) {
  use refusal <- result.map_error(answer)
  case refusal {
    pocket.EqualRank -> Refusal(EqualRank(name))
    pocket.RecordNotHeld -> Refusal(RecordNotHeld(name))
    pocket.MarkConflict -> Refusal(MarkConflict(name))
    pocket.RankOutOfRange
    | pocket.NumberOutOfRange
    | pocket.PocketNotClaimable
    | pocket.NotHeld -> Defect(PocketRefused(refusal))
  }
}

/// For a call that a pocket refuses only if the board is at fault.
fn stop_if_broken(
  answer: Result(answer, pocket.Refusal),
) -> Result(answer, Stop) {
  result.map_error(answer, fn(cause) { Defect(PocketRefused(cause:)) })
}
