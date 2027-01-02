//// One deployment's board: its pockets, the order of the queued ones, the
//// leases, the shed queues and the time. docs/specs/pachinko.allium says what it
//// does.
////
//// A board is an immutable value without effects. Every change goes through
//// `apply`, which takes the time and the random bits as arguments. So whoever
//// owns the board can store a change before anybody sees it.
////
//// Times are milliseconds since the Unix epoch.

import gleam/option.{type Option}
import pachinko/board/inspect.{type Snapshot}
import pachinko/config.{type ConfigBound}
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{type Payload}
import pachinko/pocket.{type BatchRecord, type PocketFate}
import pachinko/rank.{type Rank}
import pachinko/record_name.{type RecordName}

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
  Board(config: Config)
}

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

/// An answer leaves out what the caller put into the command.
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

// --- Calls ------------------------------------------------------------------

/// Starts an empty board, or gives every bound that the configuration breaks, in
/// the order of the specification.
pub fn start(config: Config) -> Result(Board, List(ConfigBound)) {
  start_with_last_lease_id(config:, last_lease_id: 0)
}

/// Starts an empty board whose lease ids are all above `last_lease_id`, which is
/// what `last_lease_id` gave of an earlier board, or 0.
pub fn start_with_last_lease_id(
  config config: Config,
  last_lease_id last_lease_id: Int,
) -> Result(Board, List(ConfigBound)) {
  todo
}

/// Applies one command at the time `now_ms`. `seed` is the 64 random bits that
/// the service draws once when it starts.
pub fn apply(
  board board: Board,
  command command: Command,
  now_ms now_ms: Int,
  seed seed: Int,
) -> #(Board, Answer) {
  todo
}

/// The lease that the consumer holds, if any.
pub fn lease_view(
  board board: Board,
  consumer consumer: String,
) -> Option(LeaseView) {
  todo
}

/// The id of the lease granted last, as a number, or what the board started
/// with.
pub fn last_lease_id(board: Board) -> Int {
  todo
}

/// Everything in the board, for tests.
@internal
pub fn snapshot(board: Board) -> Snapshot {
  todo
}
