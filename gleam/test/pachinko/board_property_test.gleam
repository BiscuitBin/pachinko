//// Random commands on a board, each compared with the reference model of
//// `pachinko/board_model`. After each step the answers, the lease views and the
//// whole state are the same, and every invariant of docs/specs/pachinko.allium
//// holds.

import gleam/bool
import gleam/dict.{type Dict}
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/result
import gleam/string
import pachinko/board.{type Board}
import pachinko/board/inspect.{type Lease, type Snapshot, Lease, Snapshot}
import pachinko/board/shed_queue.{DeadLetter, Discard}
import pachinko/board_model.{
  type Model, type Record, type Step, LeaseView, Record, Row,
} as model
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{type Payload, Payload, TraceContext}
import pachinko/pocket.{type Pocket}
import pachinko/rank
import pachinko/record_name.{RecordName}
import qcheck

const lowest = -9_223_372_036_854_775_808

const last = 9_223_372_036_854_775_807

const seed = 0xfedcba9876543210

const consumers = ["one", "two", "three"]

const pocket_keys = ["p", "q", "r/s"]

const record_keys = ["a", "aa", "😀"]

// --- From the words of the board to those of the model ----------------------

fn to_board_config(config: model.Config) -> board.Config {
  board.Config(
    lease_ttl_ms: config.lease_ttl,
    max_consecutive_expiries: config.max_consecutive_expiries,
    max_pull_batch: config.max_pull_batch,
    discard_ttl_ms: config.discard_ttl,
    dead_letter_ttl_ms: config.dead_letter_ttl,
  )
}

fn to_board_command(command: model.Command) -> board.Command {
  let to_row = fn(row: model.Row) {
    board.Row(name: row.name, rank: row.rank, payload: row.payload)
  }
  case command {
    model.Publish(row:) -> board.Publish(to_row(row))
    model.PublishBatch(rows:) -> board.PublishBatch(list.map(rows, to_row))
    model.Pull(consumer:, limit:) -> board.Pull(consumer:, limit:)
    model.Settle(model.Acked, consumer:, lease_id:, name:) ->
      board.Ack(consumer:, lease_id:, name:)
    model.Settle(_, consumer:, lease_id:, name:) ->
      board.Nack(consumer:, lease_id:, name:)
    model.Renew(consumer:, lease_id:) -> board.Renew(consumer:, lease_id:)
    model.Release(consumer:, lease_id:) -> board.Release(consumer:, lease_id:)
    model.Tick -> board.Tick
  }
}

/// A defect has no answer in the model, and no run may reach one.
fn to_model_answer(answer: board.Answer) -> Result(model.Answer, board.Defect) {
  case answer {
    board.Published(outcome:) -> Ok(model.Published(to_model_outcome(outcome)))
    board.BatchPublished(rows:) -> {
      let outcomes = {
        use row <- list.map(rows)
        case row {
          board.RowPublished(outcome:) -> to_model_outcome(outcome)
          board.RowEqualRank -> model.RowEqualRank
        }
      }
      Ok(model.BatchPublished(outcomes))
    }
    board.Batch(lease_id:, pocket_key:, expires_at:, records:) -> {
      let records = list.map(records, to_model_record)
      Ok(model.Batch(LeaseView(lease_id:, pocket_key:, expires_at:, records:)))
    }
    board.NoPocketAvailable -> Ok(model.NoPocketAvailable)
    board.NothingClaimed -> Ok(model.NothingClaimed)
    board.Marked(expires_at:) -> Ok(model.Marked(expires_at:))
    board.Renewed(expires_at:) -> Ok(model.Renewed(expires_at:))
    board.Released(lease_id:, pocket: fate) -> {
      let pocket = case fate {
        pocket.Queued -> model.Queued
        pocket.Idle -> model.Idle
        pocket.Parked -> model.Parked
      }
      Ok(model.Released(lease_id:, pocket:))
    }
    board.Ticked(board.TickReport(lapsed:, discards:, dead_letters:)) ->
      Ok(model.Ticked(lapsed:, discards:, dead_letters:))
    board.Refused(refusal:) -> Ok(model.Refused(to_model_refusal(refusal)))
    board.Failed(defect:) -> Error(defect)
  }
}

fn to_model_outcome(outcome: board.PublishOutcome) -> model.RowAnswer {
  case outcome {
    board.Created -> model.Created
    board.NewKey -> model.NewKey
    board.Superseded -> model.Superseded
    board.Stale -> model.Stale
  }
}

fn to_model_refusal(refusal: board.Refusal) -> model.Refusal {
  case refusal {
    board.RankOutOfRange(name:) -> model.RankOutOfRange(name:)
    board.InvalidRecordName(name:) -> model.InvalidRecordName(name:)
    board.EqualRank(name:) -> model.EqualRank(name:)
    board.LeaseNotActive -> model.LeaseNotActive
    board.LeaseNotYours -> model.LeaseNotYours
    board.RecordNotHeld(name:) -> model.RecordNotHeld(name:)
    board.MarkConflict(name:) -> model.MarkConflict(name:)
  }
}

fn to_model_record(record: pocket.BatchRecord(Payload)) -> Record {
  let pocket.BatchRecord(key:, rank:, payload:, mark:) = record
  Record(key:, rank:, payload:, mark: to_model_mark(mark))
}

fn to_model_mark(mark: pocket.Mark) -> model.Mark {
  case mark {
    pocket.Unsettled -> model.Unsettled
    pocket.Acked -> model.Acked
    pocket.Nacked -> model.Nacked
  }
}

fn to_model_lease(lease: Lease) -> model.Lease {
  let Lease(
    id:,
    pocket_key:,
    consumer:,
    granted_at:,
    expires_at:,
    consecutive_expiries:,
  ) = lease
  model.Lease(
    id:,
    pocket_key:,
    consumer:,
    granted_at:,
    expires_at:,
    consecutive_expiries:,
  )
}

fn to_model_discard(discard: shed_queue.Discard) -> model.Discard {
  let Discard(
    pocket_key:,
    record_key: key,
    rank:,
    payload:,
    reason:,
    shed_at:,
    expires_at:,
  ) = discard
  assert reason != pocket.ShedNacked
  let reason = case reason {
    pocket.ShedStale -> model.ByStaleRank
    _ -> model.BySupersede
  }
  model.Discard(
    pocket_key:,
    key:,
    rank:,
    payload:,
    reason:,
    shed_at:,
    expires_at:,
  )
}

fn to_model_dead_letter(letter: shed_queue.DeadLetter) -> model.DeadLetter {
  let DeadLetter(
    pocket_key:,
    record_key: key,
    rank:,
    payload:,
    nacked_by:,
    nacked_at:,
    expires_at:,
  ) = letter
  model.DeadLetter(
    pocket_key:,
    key:,
    rank:,
    payload:,
    nacked_by:,
    nacked_at:,
    expires_at:,
  )
}

// --- The board beside the model ---------------------------------------------

/// What both show of a pocket. `shown` is every record it would hand out if its
/// lease ended now, which shows the deferred versions and the order.
type PocketSeen {
  PocketSeen(
    key: String,
    state: model.State,
    position: Option(Int),
    held: List(#(Record, Option(Int))),
    shown: List(Record),
  )
}

fn see_pocket(key: String, pocket: Pocket(Payload, Int)) -> PocketSeen {
  let held = {
    use held <- list.map(pocket.held_records(pocket))
    let pocket.HeldRecord(key:, rank:, payload:, mark:, note:) = held
    #(Record(key:, rank:, payload:, mark: to_model_mark(mark)), note)
  }
  let position = pocket.position(pocket)
  let shown = show(pocket)
  PocketSeen(key:, state: state(pocket), position:, held:, shown:)
}

fn state(pocket: Pocket(Payload, Int)) -> model.State {
  let states = [
    #(pocket.is_queued(pocket), model.Queued),
    #(pocket.is_held(pocket), model.Held),
    #(pocket.is_idle(pocket), model.Idle),
    #(pocket.is_parked(pocket), model.Parked),
  ]
  let assert [#(True, state)] = list.filter(states, fn(state) { state.0 })
  state
}

/// Ends the hold of a copy, puts it in line with one more record, and pulls all.
fn show(pocket: Pocket(Payload, Int)) -> List(Record) {
  let free = case pocket.end_hold(pocket:, place: pocket.Keep) {
    Ok(#(free, _)) -> free
    Error(refusal) -> {
      assert refusal == pocket.NotHeld
      pocket
    }
  }
  let assert Ok(#(in_line, _)) =
    pocket.publish(
      pocket: free,
      record_key: "probe",
      rank: 1,
      next_number: last - 1,
      payload: numbered(0),
    )
  let count = pocket.record_count(in_line)
  let assert Ok(#(_, records)) = pocket.pull(pocket: in_line, limit: count)
  records |> list.take(count - 1) |> list.map(to_model_record)
}

fn see_model_pocket(model: Model, pocket: model.Pocket) -> PocketSeen {
  let held = {
    use held <- list.map(model.held_in_order(pocket))
    let model.HeldVersion(version:, mark:, nacked_at:) = held
    let model.Waiting(key:, rank:, payload:, ..) = version
    #(Record(key:, rank:, payload:, mark:), nacked_at)
  }
  let model.Pocket(key:, state:, position:, ..) = pocket
  PocketSeen(
    key:,
    state:,
    position:,
    held:,
    shown: model.shown(model:, pocket:),
  )
}

fn by_key(entries: List(entry), key: fn(entry) -> String) -> List(entry) {
  list.sort(entries, fn(one, other) { string.compare(key(one), key(other)) })
}

fn assert_same(board: Board, model: Model) -> Nil {
  let seen = board.snapshot(board)
  assert seen.next_position == model.next_position
  assert seen.latest == model.latest
  assert seen.last_lease_id == model.last_lease_id
  assert board.last_lease_id(board) == model.last_lease_id
  let pockets =
    list.map(dict.to_list(seen.pockets), fn(entry) {
      see_pocket(entry.0, entry.1)
    })
  assert by_key(pockets, fn(pocket) { pocket.key })
    == model.pockets
    |> list.map(see_model_pocket(model, _))
    |> by_key(fn(pocket) { pocket.key })
  assert by_key(dict.to_list(seen.lapsed_pockets), fn(entry) { entry.0 })
    == by_key(model.lapsed_pockets, fn(entry) { entry.0 })
  // The next three in the order in which a tick takes them.
  assert list.map(seen.lease_expiries, fn(at) { to_model_lease(at.1) })
    == model.earliest_first(model.leases, by: fn(lease) { lease.expires_at })
  assert list.map(seen.discards, to_model_discard)
    == model.earliest_first(model.discards, by: fn(entry) { entry.expires_at })
  assert list.map(seen.dead_letters, to_model_dead_letter)
    == model.earliest_first(model.dead_letters, by: fn(entry) {
      entry.expires_at
    })
  use consumer <- list.each(["nobody", ..consumers])
  let view = {
    use view <- option.map(board.lease_view(board:, consumer:))
    let board.LeaseView(lease_id:, pocket_key:, expires_at:, held_records:) =
      view
    let records = list.map(held_records, to_model_record)
    LeaseView(lease_id:, pocket_key:, expires_at:, records:)
  }
  assert view == model.lease_view(model:, consumer:)
}

// --- The invariants ---------------------------------------------------------

/// The names of the invariants of the specification that a board breaks, and of
/// its guarantee `IndexMatchesPositions`.
///
/// Three need no check of their own. A board forgets a lease as it ends, so
/// `EndedAfterGrant` and `EndedNotAfterLatest` speak of no lease that is kept. A
/// dictionary has one value for a key, which is `OneCountPerLapsedPocket`.
fn broken_invariants(
  config config: board.Config,
  snapshot snapshot: Snapshot,
) -> List(String) {
  [
    of_config(config),
    of_board(snapshot),
    list.flat_map(dict.values(snapshot.pockets), of_pocket(snapshot, _)),
    list.flat_map(dict.values(snapshot.leases), of_lease(
      config:,
      snapshot:,
      lease: _,
    )),
    list.flat_map(dict.to_list(snapshot.lapsed_pockets), fn(lapsed) {
      let #(key, expiries) = lapsed
      let is_below = expiries < config.max_consecutive_expiries
      [
        #("LapsedPocketIsQueued", is(snapshot, key, pocket.is_queued)),
        #("LapsedBelowLimit", expiries >= 1 && is_below),
      ]
    }),
    list.flat_map(snapshot.discards, of_discard(snapshot, _)),
    list.flat_map(snapshot.dead_letters, of_dead_letter(snapshot, _)),
  ]
  |> list.flatten
  |> list.filter(fn(check) { !check.1 })
  |> list.map(fn(check) { check.0 })
  |> list.unique
}

type Checks =
  List(#(String, Bool))

fn of_config(config: board.Config) -> Checks {
  [
    #("ExpiryLimitPositive", config.max_consecutive_expiries >= 1),
    #("PullBatchPositive", config.max_pull_batch >= 1),
    #("LeaseTtlNonNegative", config.lease_ttl_ms >= 0),
    #("DiscardTtlNonNegative", config.discard_ttl_ms >= 0),
    #("DeadLetterTtlNonNegative", config.dead_letter_ttl_ms >= 0),
  ]
}

fn of_board(snapshot: Snapshot) -> Checks {
  let pockets = dict.to_list(snapshot.pockets)
  let leases = dict.values(snapshot.leases)
  let positions =
    list.filter_map(pockets, fn(entry) {
      option.to_result(pocket.position(entry.1), Nil)
    })
  let queued =
    pockets
    |> list.filter(fn(entry) { pocket.is_queued(entry.1) })
    |> list.map(fn(entry) { #(pocket.position(entry.1), entry.0) })
  let index = list.map(snapshot.pocket_queue, fn(at) { #(Some(at.0), at.1) })
  let places = list.map(snapshot.pocket_queue, fn(at) { at.0 })
  let in_index = list.map(snapshot.lease_expiries, fn(at) { at.1 })
  [
    #(
      "OnePocketPerKey",
      list.all(pockets, fn(entry) { pocket.key(entry.1) == entry.0 }),
    ),
    #("UniquePocketPosition", are_unique(positions)),
    #(
      "PocketPositionsBelowNext",
      list.all(positions, fn(position) { position < snapshot.next_position }),
    ),
    #(
      "IndexMatchesPositions",
      are_same(index, queued) && list.sort(places, int.compare) == places,
    ),
    #("UniqueLeaseId", are_unique(list.map(leases, fn(lease) { lease.id }))),
    #(
      "OneActiveLeasePerPocket",
      are_unique(list.map(leases, fn(lease) { lease.pocket_key })),
    ),
    #(
      "OneActiveLeasePerConsumer",
      are_unique(list.map(leases, fn(lease) { lease.consumer })),
    ),
    #(
      "the index of the consumers",
      are_same(
        dict.to_list(snapshot.consumers),
        list.map(leases, fn(lease) { #(lease.consumer, lease.id) }),
      ),
    ),
    #(
      "the index of the lease expiries",
      are_same(in_index, leases)
        && list.all(snapshot.lease_expiries, fn(at) {
        at.0 == { at.1 }.expires_at
      }),
    ),
  ]
}

fn of_pocket(snapshot: Snapshot, pocket: Pocket(Payload, Int)) -> Checks {
  let held = pocket.held_records(pocket)
  let key = pocket.key(pocket)
  let has_position = pocket.position(pocket) != None
  let in_line = pocket.is_queued(pocket) || pocket.is_held(pocket)
  let is_leased =
    list.any(dict.values(snapshot.leases), fn(lease) { lease.pocket_key == key })
  [
    #("InLineHasPosition", has_position || !in_line),
    #("OnlyInLineHasPosition", in_line || !has_position),
    #("HeldOnlyHasHeldRecords", pocket.is_held(pocket) == { held != [] }),
    #(
      "OneHeldEntryPerKey",
      are_unique(list.map(held, fn(record) { record.key })),
    ),
    #("PocketKeyValid", result.is_ok(record_name.valid_pocket_key(key))),
    #(
      "HeldRecordNameValid",
      list.all(held, fn(record) { is_valid_name(key, record.key) }),
    ),
    #(
      "HeldRecordRankInRange",
      list.all(held, fn(record) { rank.valid_rank(record.rank) }),
    ),
    #("OutstandingOnlyWhileLeased", is_leased || !pocket.is_held(pocket)),
    #(
      "HeldNackNotAfterLatest",
      list.all(held, fn(record) {
        record.mark != pocket.Nacked
        || option.map(record.note, not_after_latest(snapshot, _)) == Some(True)
      }),
    ),
    #("the pocket's own", pocket.broken_invariant(pocket) == None),
  ]
}

fn of_lease(
  config config: board.Config,
  snapshot snapshot: Snapshot,
  lease lease: Lease,
) -> Checks {
  let expiries = lease.consecutive_expiries
  let has_no_mark = fn(pocket) {
    list.all(pocket.held_records(pocket), fn(record) {
      record.mark == pocket.Unsettled
    })
  }
  [
    #("LeaseIdsBelowLast", lease_id.to_int(lease.id) <= snapshot.last_lease_id),
    #("LeasedPocketIsHeld", is(snapshot, lease.pocket_key, pocket.is_held)),
    #(
      "ExpiriesWithinLimit",
      expiries >= 0 && expiries < config.max_consecutive_expiries,
    ),
    #("GrantedBeforeExpiry", lease.granted_at <= lease.expires_at),
    #("GrantedNotAfterLatest", not_after_latest(snapshot, lease.granted_at)),
    #(
      "MarkedPocketHasNoExpiries",
      expiries == 0 || is(snapshot, lease.pocket_key, has_no_mark),
    ),
  ]
}

fn of_discard(snapshot: Snapshot, entry: shed_queue.Discard) -> Checks {
  let Discard(pocket_key:, record_key:, rank:, shed_at:, ..) = entry
  [
    #("DiscardNeverNacked", entry.reason != pocket.ShedNacked),
    #("DiscardRecordNameValid", is_valid_name(pocket_key, record_key)),
    #("DiscardRankInRange", rank.valid_rank(rank)),
    #("ShedBeforeExpiry", shed_at <= entry.expires_at),
    #("ShedNotAfterLatest", not_after_latest(snapshot, shed_at)),
  ]
}

fn of_dead_letter(snapshot: Snapshot, entry: shed_queue.DeadLetter) -> Checks {
  let DeadLetter(pocket_key:, record_key:, rank:, nacked_at:, ..) = entry
  [
    #("DeadLetterRecordNameValid", is_valid_name(pocket_key, record_key)),
    #("DeadLetterRankInRange", rank.valid_rank(rank)),
    #("NackedBeforeExpiry", nacked_at <= entry.expires_at),
    #("DeadLetterNackNotAfterLatest", not_after_latest(snapshot, nacked_at)),
  ]
}

fn is(
  snapshot: Snapshot,
  key: String,
  state: fn(Pocket(Payload, Int)) -> Bool,
) -> Bool {
  dict.get(snapshot.pockets, key) |> result.map(state) == Ok(True)
}

fn not_after_latest(snapshot: Snapshot, time: Int) -> Bool {
  option.map(snapshot.latest, fn(latest) { time <= latest }) == Some(True)
}

fn are_unique(entries: List(entry)) -> Bool {
  list.unique(entries) == entries
}

/// Whether both have the same entries, in any order.
fn are_same(one: List(entry), other: List(entry)) -> Bool {
  list.length(one) == list.length(other)
  && list.all(one, list.contains(other, _))
  && list.all(other, list.contains(one, _))
}

fn is_valid_name(pocket_key: String, record_key: String) -> Bool {
  result.is_ok(record_name.valid_record_name(pocket_key:, record_key:))
}

// --- Random runs ------------------------------------------------------------

/// A command before the run has given it a lease id, a rank near the highest one
/// of the key, and a payload.
type Action {
  Publish(RowPlan)
  PublishBatch(List(RowPlan))
  Pull(consumer: String, limit: Int)
  Settle(
    mark: model.Mark,
    consumer: String,
    lease: LeasePlan,
    /// Without one, the pocket of the lease.
    pocket_key: Option(String),
    key: String,
  )
  Renew(consumer: String, lease: LeasePlan)
  Release(consumer: String, lease: LeasePlan)
  Tick
}

type RowPlan {
  Near(pocket_key: String, key: String, distance: Int)
  At(pocket_key: String, key: String, rank: Int)
}

type LeasePlan {
  Own
  /// The lease of another consumer.
  Other
  /// An id that was granted and is no longer active, or one that never was.
  Ended
}

type Run {
  Run(
    board: Board,
    model: Model,
    /// The last reading of the clock.
    now: Int,
    /// The payload of the next row.
    payload: Int,
    /// Every id that was granted, newest first.
    granted: List(LeaseId),
    /// The version of each record that was handed out last.
    handed_out: Dict(#(String, String), Record),
    rules: List(String),
  )
}

fn one_of(choices: List(a)) -> qcheck.Generator(a) {
  let assert [first, ..rest] = list.map(choices, qcheck.return)
  qcheck.from_generators(first, rest)
}

fn row_plan() -> qcheck.Generator(RowPlan) {
  let pocket_key = one_of(pocket_keys)
  let key = one_of(record_keys)
  let near = fn(low, high) {
    qcheck.map3(pocket_key, key, qcheck.bounded_int(low, high), Near)
  }
  let extreme = one_of([lowest - 1, lowest, last, last + 1])
  let bad_pocket_key = one_of(["p", "", "p/"])
  let bad_key = one_of(["", "a/b", ".."])
  let bad_rank = one_of([1, last + 1])
  qcheck.from_weighted_generators(#(16, near(1, 2)), [
    #(3, near(0, 0)),
    #(3, near(-2, -1)),
    #(1, qcheck.map3(pocket_key, key, extreme, At)),
    #(1, qcheck.map3(bad_pocket_key, bad_key, bad_rank, At)),
  ])
}

fn action() -> qcheck.Generator(Action) {
  let consumer = one_of(consumers)
  let lease = one_of([Own, Own, Own, Own, Own, Own, Other, Ended])
  let mark = one_of([model.Acked, model.Acked, model.Nacked])
  let pocket_key = one_of([None, None, None, None, None, None, Some("q")])
  let key = one_of(record_keys)
  let rows = qcheck.generic_list(row_plan(), qcheck.bounded_int(0, 4))
  qcheck.from_weighted_generators(#(8, qcheck.map(row_plan(), Publish)), [
    #(2, qcheck.map(rows, PublishBatch)),
    #(8, qcheck.map2(consumer, qcheck.bounded_int(-1, 4), Pull)),
    #(9, qcheck.map5(mark, consumer, lease, pocket_key, key, Settle)),
    #(2, qcheck.map2(consumer, lease, Renew)),
    #(2, qcheck.map2(consumer, lease, Release)),
    #(4, qcheck.return(Tick)),
  ])
}

type Scenario {
  Scenario(config: model.Config, steps: List(#(Int, Action)))
}

/// Each step has how far the clock goes before it. The clock may stand still or
/// go back.
fn scenario() -> qcheck.Generator(Scenario) {
  let ttl = one_of([0, 10, 10, 40])
  let expiries = one_of([1, 2, 3])
  let batch = one_of([1, 2, 100])
  let config = qcheck.map5(ttl, expiries, batch, ttl, ttl, model.Config)
  let delta =
    qcheck.from_weighted_generators(#(3, qcheck.return(0)), [
      #(4, qcheck.bounded_int(1, 9)),
      #(1, qcheck.bounded_int(10, 60)),
      #(1, qcheck.bounded_int(-30, -1)),
    ])
  let step = qcheck.tuple2(delta, action())
  let steps = qcheck.generic_list(step, qcheck.bounded_int(0, 80))
  qcheck.map2(config, steps, Scenario)
}

/// Runs the steps, checks each, and gives back the rules that fired.
fn run(scenario: Scenario) -> List(String) {
  let Scenario(config:, steps:) = scenario
  let assert Ok(board) = board.start(to_board_config(config))
  let model = model.start(config:, last_lease_id: 0)
  assert_same(board, model)
  let run =
    Run(
      board:,
      model:,
      now: 1_000_000,
      payload: 0,
      granted: [],
      handed_out: dict.new(),
      rules: [],
    )
  list.fold(steps, run, step).rules
}

fn step(run: Run, step: #(Int, Action)) -> Run {
  let now = run.now + step.0
  let #(command, rows) = to_command(run, step.1)
  let expected = model.step(model: run.model, command:, now:, seed:)
  let #(board, answer) =
    board.apply(
      board: run.board,
      command: to_board_command(command),
      now_ms: now,
      seed:,
    )
  assert to_model_answer(answer) == Ok(expected.answer)
  assert_same(board, expected.model)
  let config = to_board_config(run.model.config)
  assert broken_invariants(config:, snapshot: board.snapshot(board)) == []
  assert_only_rises(before: run.board, after: board)
  Run(
    board:,
    model: expected.model,
    now:,
    payload: run.payload + rows,
    granted: grant(run.granted, expected),
    handed_out: hand_out(run.handed_out, expected.answer),
    rules: list.append(expected.rules, run.rules),
  )
}

/// `TimeNeverDecreases`, `LeaseIdsNeverReused` and `NumbersRise`.
fn assert_only_rises(before before: Board, after after: Board) -> Nil {
  let before = board.snapshot(before)
  let after = board.snapshot(after)
  assert before.next_position <= after.next_position
  assert before.last_lease_id <= after.last_lease_id
  let time = fn(snapshot: Snapshot) { option.unwrap(snapshot.latest, 0) }
  assert time(before) <= time(after)
}

fn grant(granted: List(LeaseId), step: Step) -> List(LeaseId) {
  case step.answer {
    model.Batch(LeaseView(lease_id:, ..)) -> {
      use <- bool.guard(when: list.contains(granted, lease_id), return: granted)
      let number = lease_id.to_int(lease_id)
      assert list.all(granted, fn(old) { number > lease_id.to_int(old) })
      [lease_id, ..granted]
    }
    _ -> granted
  }
}

/// `StrictlyIncreasingKeyRanks`: each version handed out is the last one of its
/// record again, or ranks above it.
fn hand_out(
  handed_out: Dict(#(String, String), Record),
  answer: model.Answer,
) -> Dict(#(String, String), Record) {
  case answer {
    model.Batch(LeaseView(pocket_key:, records:, ..)) -> {
      use handed_out, record <- list.fold(records, handed_out)
      let name = #(pocket_key, record.key)
      case dict.get(handed_out, name) {
        Ok(earlier) -> {
          assert record == earlier || record.rank > earlier.rank
          Nil
        }
        Error(Nil) -> Nil
      }
      dict.insert(handed_out, name, record)
    }
    _ -> handed_out
  }
}

/// The command, and how many rows it has.
fn to_command(run: Run, action: Action) -> #(model.Command, Int) {
  let Run(model:, payload:, ..) = run
  case action {
    Publish(plan) -> #(model.Publish(to_row(model:, plan:, payload:)), 1)
    PublishBatch(plans) -> {
      let rows =
        list.index_map(plans, fn(plan, index) {
          to_row(model:, plan:, payload: payload + index)
        })
      #(model.PublishBatch(rows), list.length(rows))
    }
    Pull(consumer:, limit:) -> #(model.Pull(consumer:, limit:), 0)
    Settle(mark:, consumer:, lease:, pocket_key:, key: record_key) -> {
      let lease_id = to_lease_id(run:, plan: lease, consumer:)
      let own =
        list.find(model.leases, fn(lease) { lease.id == lease_id })
        |> result.map(fn(lease) { lease.pocket_key })
        |> result.unwrap("p")
      let pocket_key = option.unwrap(pocket_key, own)
      let name = RecordName(pocket_key:, record_key:)
      #(model.Settle(mark:, consumer:, lease_id:, name:), 0)
    }
    Renew(consumer:, lease:) -> {
      let lease_id = to_lease_id(run:, plan: lease, consumer:)
      #(model.Renew(consumer:, lease_id:), 0)
    }
    Release(consumer:, lease:) -> {
      let lease_id = to_lease_id(run:, plan: lease, consumer:)
      #(model.Release(consumer:, lease_id:), 0)
    }
    Tick -> #(model.Tick, 0)
  }
}

fn to_row(
  model model: Model,
  plan plan: RowPlan,
  payload payload: Int,
) -> model.Row {
  let payload = numbered(payload)
  case plan {
    At(pocket_key:, key: record_key, rank:) ->
      Row(name: RecordName(pocket_key:, record_key:), rank:, payload:)
    Near(pocket_key:, key: record_key, distance:) -> {
      let highest =
        list.find(model.pockets, fn(pocket) { pocket.key == pocket_key })
        |> result.try(fn(pocket) { list.key_find(pocket.highest, record_key) })
        |> result.unwrap(0)
      let name = RecordName(pocket_key:, record_key:)
      Row(name:, rank: highest + distance, payload:)
    }
  }
}

/// Each payload of a run is used once, so that it names a version. Every other one
/// has a trace context, which must go wherever the bytes go.
fn numbered(number: Int) -> Payload {
  let trace_context = case int.is_odd(number) {
    True -> Some(TraceContext("00-" <> int.to_string(number), Some("a=1")))
    False -> None
  }
  Payload(bytes: <<number:32>>, trace_context:)
}

fn to_lease_id(
  run run: Run,
  plan plan: LeasePlan,
  consumer consumer: String,
) -> LeaseId {
  let active = run.model.leases
  let id_of = result.map(_, fn(lease: model.Lease) { lease.id })
  let found = case plan {
    Own -> list.find(active, fn(lease) { lease.consumer == consumer }) |> id_of
    Other ->
      list.find(active, fn(lease) { lease.consumer != consumer }) |> id_of
    Ended -> Error(Nil)
  }
  let is_ended = fn(id) { !list.any(active, fn(lease) { lease.id == id }) }
  let assert Ok(never) = lease_id.from_int(run.model.last_lease_id + 1)
  found
  |> result.lazy_or(fn() { list.find(run.granted, is_ended) })
  |> result.unwrap(never)
}

pub fn any_commands_follow_the_specification_test() -> Nil {
  let config =
    qcheck.default_config()
    |> qcheck.with_test_count(1000)
    |> qcheck.with_seed(qcheck.seed(20_270_102))
  use scenario <- qcheck.run(config, scenario())
  let _rules = run(scenario)
  Nil
}

/// The runs would prove little if they never reached a rule. These are the 38
/// rules of the specification but for the three of the start.
pub fn random_runs_reach_every_rule_test() -> Nil {
  let #(scenarios, _) =
    qcheck.generate(scenario(), 300, qcheck.seed(20_270_102))
  let reached =
    scenarios
    |> list.flat_map(run)
    |> list.unique
    |> list.sort(string.compare)
  assert reached
    == [
      "AckMarksRecord", "DeadLetterDecays", "DiscardDecays", "KeepShedVersions",
      "LeaseExpiryKeepsPlace", "LeaseExpiryParksPocket", "LeaseLapses",
      "NackMarksRecord", "PublishIntoNewPocket", "PublishShedsNothing",
      "PublishShedsVersion", "PullClaimsFrontPocket", "PullClaimsNothing",
      "PullFindsNoPocket", "PullWithinLease", "RefuseAckLeaseNotActive",
      "RefuseAckLeaseNotYours", "RefuseAckMarkConflict", "RefuseAckNotHeld",
      "RefuseAckWrongPocket", "RefuseNackLeaseNotActive",
      "RefuseNackLeaseNotYours", "RefuseNackMarkConflict", "RefuseNackNotHeld",
      "RefuseNackWrongPocket", "RefusePublishEqualRank",
      "RefusePublishInvalidRecordName", "RefusePublishRankOutOfRange",
      "RefuseReleaseLeaseNotActive", "RefuseReleaseLeaseNotYours",
      "RefuseRenewLeaseNotActive", "RefuseRenewLeaseNotYours",
      "ReleaseEndsLease", "Renew", "TickMovesTimeOn",
    ]
}

/// A board with something of every kind: pocket "h" is held by "one" with its
/// record nacked, "n" by "two", "d" is idle and has left a dead letter, "p" is
/// queued after a lapse, and "q" is queued and has left a discard.
fn busy(config: board.Config) -> Snapshot {
  let assert Ok(board) = board.start(config)
  let apply = fn(board: Board, now_ms, command) {
    board.apply(board:, command:, now_ms:, seed:).0
  }
  let publish = fn(board, pocket_key, rank) {
    let name = RecordName(pocket_key:, record_key: "a")
    let row = board.Row(name:, rank:, payload: numbered(rank))
    apply(board, 1000, board.Publish(row))
  }
  let under = fn(board, now_ms, consumer, command) {
    let assert Some(lease) = board.lease_view(board:, consumer:)
    apply(board, now_ms, command(consumer, lease.lease_id))
  }
  let nack = fn(pocket_key) {
    fn(consumer, lease_id) {
      let name = RecordName(pocket_key:, record_key: "a")
      board.Nack(consumer:, lease_id:, name:)
    }
  }
  let board =
    list.fold(["h", "n", "d", "p", "q"], board, fn(board, key) {
      publish(board, key, 1)
    })
  list.fold(["one", "two", "three", "four"], board, fn(board, consumer) {
    apply(board, 1000, board.Pull(consumer:, limit: 1))
  })
  |> under(1005, "one", nack("h"))
  |> under(1005, "two", board.Renew)
  |> under(1005, "three", nack("d"))
  |> under(1005, "three", board.Release)
  |> apply(1010, board.Tick)
  |> publish("q", 2)
  |> board.snapshot
}

/// A check that can never fail proves nothing, and no command breaks a board. So
/// each snapshot here is broken by hand. What a pocket checks itself is broken in
/// its own tests.
pub fn broken_invariants_names_what_is_broken_test() -> Nil {
  let config = board.Config(10, 2, 9, 10, 10)
  let good = busy(config)
  assert broken_invariants(config:, snapshot: good) == []

  let assert Ok(one) = dict.get(good.consumers, "one")
  let assert Ok(one) = dict.get(good.leases, one)
  let assert Ok(two) = dict.get(good.consumers, "two")
  let assert Ok(two) = dict.get(good.leases, two)
  let assert Ok(queued) = dict.get(good.pockets, "q")
  let assert [discard] = good.discards
  let assert [letter] = good.dead_letters
  let with_pocket = fn(key, pocket) {
    Snapshot(..good, pockets: dict.insert(good.pockets, key, pocket))
  }
  let with_lease = fn(lease: Lease) {
    Snapshot(..good, leases: dict.insert(good.leases, lease.id, lease))
  }
  let with_lapses = fn(key, expiries) {
    Snapshot(..good, lapsed_pockets: dict.from_list([#(key, expiries)]))
  }
  let with_discard = fn(entry) { Snapshot(..good, discards: [entry]) }
  let with_letter = fn(entry) { Snapshot(..good, dead_letters: [entry]) }
  let holding = fn(key, record_key) {
    let payload = numbered(0)
    let assert Ok(#(pocket, _)) =
      pocket.create(key:, next_number: 90, record_key:, rank: 1, payload:)
    let assert Ok(#(pocket, _)) = pocket.pull(pocket:, limit: 1)
    pocket
  }

  list.each(
    [
      #("OnePocketPerKey", with_pocket("z", queued)),
      #("UniquePocketPosition", with_pocket("z", queued)),
      #("PocketKeyValid", with_pocket("z/", holding("z/", "a"))),
      #("HeldRecordNameValid", with_pocket("z", holding("z", "a/b"))),
      #("OutstandingOnlyWhileLeased", with_pocket("z", holding("z", "a"))),
      #("PocketPositionsBelowNext", Snapshot(..good, next_position: 8)),
      #("IndexMatchesPositions", Snapshot(..good, pocket_queue: [])),
      #(
        "IndexMatchesPositions",
        Snapshot(..good, pocket_queue: list.reverse(good.pocket_queue)),
      ),
      #(
        "IndexMatchesPositions",
        Snapshot(..good, pocket_queue: [#(0, "h"), ..good.pocket_queue]),
      ),
      #("IndexMatchesPositions", with_pocket("h", queued)),
      #(
        "UniqueLeaseId",
        Snapshot(..good, leases: dict.insert(good.leases, two.id, one)),
      ),
      #("OneActiveLeasePerPocket", with_lease(Lease(..two, pocket_key: "h"))),
      #("OneActiveLeasePerConsumer", with_lease(Lease(..two, consumer: "one"))),
      #(
        "the index of the consumers",
        Snapshot(..good, consumers: dict.delete(good.consumers, "one")),
      ),
      #(
        "the index of the lease expiries",
        Snapshot(..good, lease_expiries: list.drop(good.lease_expiries, 1)),
      ),
      #(
        "the index of the lease expiries",
        Snapshot(..good, lease_expiries: [
          #(one.expires_at + 1, one),
          #(two.expires_at, two),
        ]),
      ),
      #("LeaseIdsBelowLast", Snapshot(..good, last_lease_id: 0)),
      #("LeasedPocketIsHeld", with_lease(Lease(..one, pocket_key: "q"))),
      #(
        "ExpiriesWithinLimit",
        with_lease(Lease(..two, consecutive_expiries: -1)),
      ),
      #(
        "ExpiriesWithinLimit",
        with_lease(Lease(..two, consecutive_expiries: 2)),
      ),
      #("GrantedBeforeExpiry", with_lease(Lease(..two, expires_at: 999))),
      #("GrantedNotAfterLatest", Snapshot(..good, latest: Some(999))),
      #(
        "MarkedPocketHasNoExpiries",
        with_lease(Lease(..one, consecutive_expiries: 1)),
      ),
      #("HeldNackNotAfterLatest", Snapshot(..good, latest: Some(1004))),
      #("LapsedPocketIsQueued", with_lapses("h", 1)),
      #("LapsedBelowLimit", with_lapses("p", 0)),
      #("LapsedBelowLimit", with_lapses("p", 2)),
      #(
        "DiscardNeverNacked",
        with_discard(Discard(..discard, reason: pocket.ShedNacked)),
      ),
      #(
        "DiscardRecordNameValid",
        with_discard(Discard(..discard, record_key: "")),
      ),
      #("DiscardRankInRange", with_discard(Discard(..discard, rank: last + 1))),
      #("ShedBeforeExpiry", with_discard(Discard(..discard, expires_at: 1009))),
      #("ShedNotAfterLatest", with_discard(Discard(..discard, shed_at: 1011))),
      #(
        "DeadLetterRecordNameValid",
        with_letter(DeadLetter(..letter, pocket_key: "d/")),
      ),
      #(
        "DeadLetterRankInRange",
        with_letter(DeadLetter(..letter, rank: lowest - 1)),
      ),
      #(
        "NackedBeforeExpiry",
        with_letter(DeadLetter(..letter, expires_at: 1004)),
      ),
      #(
        "DeadLetterNackNotAfterLatest",
        with_letter(DeadLetter(..letter, nacked_at: 1011)),
      ),
    ],
    fn(entry) {
      let #(name, snapshot) = entry
      let broken = broken_invariants(config:, snapshot:)
      assert #(name, list.contains(broken, name)) == #(name, True)
    },
  )

  use #(name, config) <- list.each([
    #(
      "ExpiryLimitPositive",
      board.Config(..config, max_consecutive_expiries: 0),
    ),
    #("PullBatchPositive", board.Config(..config, max_pull_batch: 0)),
    #("LeaseTtlNonNegative", board.Config(..config, lease_ttl_ms: -1)),
    #("DiscardTtlNonNegative", board.Config(..config, discard_ttl_ms: -1)),
    #(
      "DeadLetterTtlNonNegative",
      board.Config(..config, dead_letter_ttl_ms: -1),
    ),
  ])
  assert list.contains(broken_invariants(config:, snapshot: good), name)
}
