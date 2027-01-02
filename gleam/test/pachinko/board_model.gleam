//// A second board to compare the first with, written from
//// docs/specs/pachinko.allium alone. It keeps plain lists and walks them, and
//// uses nothing of `pachinko/board` or `pachinko/pocket`. Only the checks of a
//// name and a rank, and the source of the lease ids, are the service's own,
//// because the specification takes them as given.
////
//// Each step says which rules of the specification fired.

import gleam/bool
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/result
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{type Payload}
import pachinko/rank
import pachinko/record_name.{type RecordName, RecordName}

pub type Config {
  Config(
    lease_ttl: Int,
    max_consecutive_expiries: Int,
    max_pull_batch: Int,
    discard_ttl: Int,
    dead_letter_ttl: Int,
  )
}

/// `Board` and `LeaseFacility`, with a list for each other entity. The leases,
/// which are the active ones, stand in the order they were granted, and the
/// shed entries in the order they were created.
pub type Model {
  Model(
    config: Config,
    next_position: Int,
    latest: Option(Int),
    last_lease_id: Int,
    pockets: List(Pocket),
    leases: List(Lease),
    lapsed_pockets: List(#(String, Int)),
    discards: List(Discard),
    dead_letters: List(DeadLetter),
  )
}

pub type State {
  Queued
  Held
  Idle
  Parked
}

/// `waiting` has every version that is not held, so also one that is deferred
/// behind a held version of its key. `highest` is the highest rank ever accepted
/// for each key.
pub type Pocket {
  Pocket(
    key: String,
    state: State,
    position: Option(Int),
    held: List(HeldVersion),
    waiting: List(Waiting),
    highest: List(#(String, Int)),
  )
}

/// `position` is the place in the record queue, or the number of the arrival.
pub type Waiting {
  Waiting(key: String, rank: Int, payload: Payload, position: Int)
}

pub type HeldVersion {
  HeldVersion(version: Waiting, mark: Mark, nacked_at: Option(Int))
}

pub type Mark {
  Unsettled
  Acked
  Nacked
}

pub type Lease {
  Lease(
    id: LeaseId,
    pocket_key: String,
    consumer: String,
    granted_at: Int,
    expires_at: Int,
    consecutive_expiries: Int,
  )
}

pub type Reason {
  BySupersede
  ByStaleRank
}

pub type Discard {
  Discard(
    pocket_key: String,
    key: String,
    rank: Int,
    payload: Payload,
    reason: Reason,
    shed_at: Int,
    expires_at: Int,
  )
}

pub type DeadLetter {
  DeadLetter(
    pocket_key: String,
    key: String,
    rank: Int,
    payload: Payload,
    nacked_by: String,
    nacked_at: Int,
    expires_at: Int,
  )
}

pub type Command {
  Publish(row: Row)
  PublishBatch(rows: List(Row))
  Pull(consumer: String, limit: Int)
  Settle(mark: Mark, consumer: String, lease_id: LeaseId, name: RecordName)
  Renew(consumer: String, lease_id: LeaseId)
  Release(consumer: String, lease_id: LeaseId)
  Tick
}

pub type Row {
  Row(name: RecordName, rank: Int, payload: Payload)
}

pub type Answer {
  Published(RowAnswer)
  BatchPublished(List(RowAnswer))
  Batch(LeaseView)
  NoPocketAvailable
  NothingClaimed
  Marked(expires_at: Int)
  Renewed(expires_at: Int)
  Released(lease_id: LeaseId, pocket: State)
  Ticked(lapsed: List(LeaseId), discards: Int, dead_letters: Int)
  Refused(Refusal)
}

pub type RowAnswer {
  Created
  NewKey
  Superseded
  Stale
  /// Only in a batch. Alone, an equal rank is refused.
  RowEqualRank
}

pub type Refusal {
  RankOutOfRange(name: RecordName)
  InvalidRecordName(name: RecordName)
  EqualRank(name: RecordName)
  LeaseNotActive
  LeaseNotYours
  RecordNotHeld(name: RecordName)
  MarkConflict(name: RecordName)
}

/// The records of a batch, or all that are held.
pub type LeaseView {
  LeaseView(
    lease_id: LeaseId,
    pocket_key: String,
    expires_at: Int,
    records: List(Record),
  )
}

pub type Record {
  Record(key: String, rank: Int, payload: Payload, mark: Mark)
}

pub type Step {
  Step(model: Model, answer: Answer, rules: List(String))
}

/// `StartDeployment` and `StartLeaseFacility`.
pub fn start(config config: Config, last_lease_id last_lease_id: Int) -> Model {
  Model(
    config:,
    next_position: 0,
    latest: None,
    last_lease_id:,
    pockets: [],
    leases: [],
    lapsed_pockets: [],
    discards: [],
    dead_letters: [],
  )
}

pub fn step(
  model model: Model,
  command command: Command,
  now now: Int,
  seed seed: Int,
) -> Step {
  case command {
    Publish(row:) -> publish_alone(model:, row:, now:)
    PublishBatch(rows:) -> publish_batch(model:, rows:, now:)
    Pull(consumer:, limit:) -> pull(model:, consumer:, limit:, now:, seed:)
    Settle(mark:, consumer:, lease_id:, name:) ->
      settle(model:, mark:, consumer:, lease_id:, name:, now:)
    Renew(consumer:, lease_id:) -> renew(model:, consumer:, lease_id:, now:)
    Release(consumer:, lease_id:) -> release(model:, consumer:, lease_id:, now:)
    Tick -> tick(model:, now:)
  }
}

/// `at = max(now, board.latest)`.
fn held_time(model model: Model, now now: Int) -> Int {
  int.max(now, option.unwrap(model.latest, now))
}

fn refused(
  model model: Model,
  refusal refusal: Refusal,
  rule rule: String,
) -> Step {
  Step(model:, answer: Refused(refusal), rules: [rule])
}

// --- Publish ----------------------------------------------------------------

fn publish_alone(model model: Model, row row: Row, now now: Int) -> Step {
  case check_rows([row]) {
    Error(#(refusal, rule)) -> refused(model:, refusal:, rule:)
    Ok(Nil) -> {
      let #(model, answer, rule) = publish(model:, row:, now:)
      case answer {
        RowEqualRank -> refused(model:, refusal: EqualRank(row.name), rule:)
        _ -> Step(model:, answer: Published(answer), rules: [rule])
      }
    }
  }
}

/// Ruling O30: the ranks of all rows, then the names of all rows, and then each
/// row as a publish of its own.
fn publish_batch(
  model model: Model,
  rows rows: List(Row),
  now now: Int,
) -> Step {
  case check_rows(rows) {
    Error(#(refusal, rule)) -> refused(model:, refusal:, rule:)
    Ok(Nil) -> {
      let #(model, answers, rules) =
        list.fold(rows, #(model, [], []), fn(done, row) {
          let #(model, answers, rules) = done
          let #(model, answer, rule) = publish(model:, row:, now:)
          #(model, list.append(answers, [answer]), [rule, ..rules])
        })
      Step(model:, answer: BatchPublished(answers), rules:)
    }
  }
}

fn check_rows(rows: List(Row)) -> Result(Nil, #(Refusal, String)) {
  let bad_rank = list.find(rows, fn(row) { !rank.valid_rank(row.rank) })
  let bad_name = list.find(rows, fn(row) { !is_valid(row.name) })
  case bad_rank, bad_name {
    Ok(row), _ ->
      Error(#(RankOutOfRange(row.name), "RefusePublishRankOutOfRange"))
    Error(Nil), Ok(row) ->
      Error(#(InvalidRecordName(row.name), "RefusePublishInvalidRecordName"))
    Error(Nil), Error(Nil) -> Ok(Nil)
  }
}

fn is_valid(name: RecordName) -> Bool {
  let RecordName(pocket_key:, record_key:) = name
  result.is_ok(record_name.valid_record_name(pocket_key:, record_key:))
}

fn publish(
  model model: Model,
  row row: Row,
  now now: Int,
) -> #(Model, RowAnswer, String) {
  let Row(name: RecordName(pocket_key:, record_key: key), rank:, payload:) = row
  let offered = model.next_position
  let found = find_pocket(model:, key: pocket_key)
  let highest = case found {
    Ok(pocket) -> list.key_find(pocket.highest, key)
    Error(Nil) -> Error(Nil)
  }
  let shed = fn(version: Waiting, reason) {
    let at = held_time(model:, now:)
    add_discard(model:, pocket_key:, version:, reason:, at:)
  }
  case found, highest {
    Error(Nil), _ -> {
      let pocket =
        Pocket(
          key: pocket_key,
          state: Queued,
          position: Some(offered),
          held: [],
          waiting: [Waiting(key:, rank:, payload:, position: offered + 1)],
          highest: [#(key, rank)],
        )
      let pockets = [pocket, ..model.pockets]
      let model = Model(..model, pockets:, next_position: offered + 2)
      #(model, Created, "PublishIntoNewPocket")
    }
    Ok(_), Ok(highest) if rank == highest -> #(
      model,
      RowEqualRank,
      "RefusePublishEqualRank",
    )
    Ok(_), Ok(highest) if rank < highest -> {
      let incoming = Waiting(key:, rank:, payload:, position: offered)
      #(shed(incoming, ByStaleRank), Stale, "PublishShedsVersion")
    }
    Ok(pocket), _ -> {
      let pocket =
        Pocket(..pocket, highest: list.key_set(pocket.highest, key, rank))
      let is_same = fn(version: Waiting) { version.key == key }
      case list.partition(pocket.waiting, is_same) {
        #([old], others) -> {
          let new = Waiting(..old, rank:, payload:)
          let pocket = Pocket(..pocket, waiting: [new, ..others])
          let model = shed(old, BySupersede) |> accept(pocket:, used: 0)
          #(model, Superseded, "PublishShedsVersion")
        }
        #(_, others) -> {
          let new = Waiting(key:, rank:, payload:, position: offered)
          let pocket = Pocket(..pocket, waiting: [new, ..others])
          let model = accept(model:, pocket:, used: 1)
          #(model, new_or_deferred(pocket:, key:), "PublishShedsNothing")
        }
      }
    }
  }
}

/// A version behind a held one counts as superseding it.
fn new_or_deferred(pocket pocket: Pocket, key key: String) -> RowAnswer {
  use <- bool.guard(when: is_holding(pocket:, key:), return: Superseded)
  NewKey
}

/// Stores the pocket after a publish whose record used so many numbers. One that
/// was idle or parked comes back in line, at the number after those.
fn accept(model model: Model, pocket pocket: Pocket, used used: Int) -> Model {
  let offered = model.next_position
  case pocket.state {
    Queued | Held ->
      put_pocket(Model(..model, next_position: offered + used), pocket)
    Idle | Parked -> {
      let position = Some(offered + used)
      let model = Model(..model, next_position: offered + used + 1)
      put_pocket(model, Pocket(..pocket, state: Queued, position:))
    }
  }
}

fn find_pocket(model model: Model, key key: String) -> Result(Pocket, Nil) {
  list.find(model.pockets, fn(pocket) { pocket.key == key })
}

fn put_pocket(model: Model, pocket: Pocket) -> Model {
  let others = list.filter(model.pockets, fn(other) { other.key != pocket.key })
  Model(..model, pockets: [pocket, ..others])
}

fn is_holding(pocket pocket: Pocket, key key: String) -> Bool {
  list.any(pocket.held, fn(held) { held.version.key == key })
}

fn add_discard(
  model model: Model,
  pocket_key pocket_key: String,
  version version: Waiting,
  reason reason: Reason,
  at at: Int,
) -> Model {
  let discard =
    Discard(
      pocket_key:,
      key: version.key,
      rank: version.rank,
      payload: version.payload,
      reason:,
      shed_at: at,
      expires_at: at + model.config.discard_ttl,
    )
  let discards = list.append(model.discards, [discard])
  Model(..model, discards:, latest: Some(at))
}

// --- Pull -------------------------------------------------------------------

fn pull(
  model model: Model,
  consumer consumer: String,
  limit limit: Int,
  now now: Int,
  seed seed: Int,
) -> Step {
  let at = held_time(model:, now:)
  let capped = int.min(limit, model.config.max_pull_batch)
  let front =
    model.pockets
    |> list.filter(fn(pocket) { pocket.state == Queued })
    |> list.sort(fn(one, other) {
      int.compare(place(one.position), place(other.position))
    })
    |> list.first
  case lease_of(model:, consumer:), front {
    Ok(lease), _ -> {
      let assert Ok(pocket) = find_pocket(model:, key: lease.pocket_key)
      let #(pocket, records) = hand_out(pocket:, limit: capped)
      let #(model, lease) =
        extend(model: put_pocket(model, pocket), lease:, at:)
      let view = view_of(lease:, records:)
      Step(model:, answer: Batch(view), rules: ["PullWithinLease"])
    }
    Error(Nil), _ if limit < 1 ->
      Step(model:, answer: NothingClaimed, rules: ["PullClaimsNothing"])
    Error(Nil), Error(Nil) ->
      Step(model:, answer: NoPocketAvailable, rules: ["PullFindsNoPocket"])
    Error(Nil), Ok(pocket) -> {
      let assert Ok(id) =
        lease_id.next(at_ms: at, seed:, last_id: model.last_lease_id)
      assert lease_id.to_int(id) > model.last_lease_id
      let #(lapses, lapsed_pockets) = case
        list.key_pop(model.lapsed_pockets, pocket.key)
      {
        Ok(popped) -> popped
        Error(Nil) -> #(0, model.lapsed_pockets)
      }
      let lease =
        Lease(
          id:,
          pocket_key: pocket.key,
          consumer:,
          granted_at: at,
          expires_at: at + model.config.lease_ttl,
          consecutive_expiries: lapses,
        )
      let #(pocket, records) = hand_out(pocket:, limit: capped)
      let model =
        Model(
          ..put_pocket(model, Pocket(..pocket, state: Held)),
          latest: Some(at),
          last_lease_id: lease_id.to_int(id),
          leases: list.append(model.leases, [lease]),
          lapsed_pockets:,
        )
      let view = view_of(lease:, records:)
      Step(model:, answer: Batch(view), rules: ["PullClaimsFrontPocket"])
    }
  }
}

fn place(position: Option(Int)) -> Int {
  let assert Some(position) = position
  position
}

/// `PullResult`: the oldest versions whose key is not held.
fn hand_out(
  pocket pocket: Pocket,
  limit limit: Int,
) -> #(Pocket, List(Record)) {
  let batch =
    pocket.waiting
    |> list.filter(fn(version) { !is_holding(pocket:, key: version.key) })
    |> by_position
    |> list.take(int.max(limit, 0))
  let waiting =
    list.filter(pocket.waiting, fn(version) { !list.contains(batch, version) })
  let added =
    list.map(batch, fn(version) {
      HeldVersion(version:, mark: Unsettled, nacked_at: None)
    })
  let held = list.append(pocket.held, added)
  #(Pocket(..pocket, waiting:, held:), list.map(added, to_record))
}

fn by_position(versions: List(Waiting)) -> List(Waiting) {
  list.sort(versions, fn(one, other) {
    int.compare(one.position, other.position)
  })
}

/// The held versions in the order of their positions.
pub fn held_in_order(pocket: Pocket) -> List(HeldVersion) {
  list.sort(pocket.held, fn(one, other) {
    int.compare(one.version.position, other.version.position)
  })
}

fn to_record(held: HeldVersion) -> Record {
  let Waiting(key:, rank:, payload:, ..) = held.version
  Record(key:, rank:, payload:, mark: held.mark)
}

// --- Leases -----------------------------------------------------------------

fn lease_of(
  model model: Model,
  consumer consumer: String,
) -> Result(Lease, Nil) {
  list.find(model.leases, fn(lease) { lease.consumer == consumer })
}

fn view_of(lease lease: Lease, records records: List(Record)) -> LeaseView {
  let Lease(id:, pocket_key:, expires_at:, ..) = lease
  LeaseView(lease_id: id, pocket_key:, expires_at:, records:)
}

/// What `Consuming` exposes.
pub fn lease_view(
  model model: Model,
  consumer consumer: String,
) -> Option(LeaseView) {
  case lease_of(model:, consumer:) {
    Error(Nil) -> None
    Ok(lease) -> {
      let assert Ok(pocket) = find_pocket(model:, key: lease.pocket_key)
      let records = list.map(held_in_order(pocket), to_record)
      Some(view_of(lease:, records:))
    }
  }
}

fn extend(
  model model: Model,
  lease lease: Lease,
  at at: Int,
) -> #(Model, Lease) {
  let lease = Lease(..lease, expires_at: at + model.config.lease_ttl)
  // In its old place, because the list is in grant order.
  let leases =
    list.map(model.leases, fn(other) {
      case other.id == lease.id {
        True -> lease
        False -> other
      }
    })
  #(Model(..model, leases:, latest: Some(at)), lease)
}

/// The first two refusals of ack, nack, renew and release.
fn with_lease(
  model model: Model,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  action action: String,
  run run: fn(Lease) -> Step,
) -> Step {
  case list.find(model.leases, fn(lease) { lease.id == lease_id }) {
    Error(Nil) -> {
      let rule = "Refuse" <> action <> "LeaseNotActive"
      refused(model:, refusal: LeaseNotActive, rule:)
    }
    Ok(lease) if lease.consumer != consumer -> {
      let rule = "Refuse" <> action <> "LeaseNotYours"
      refused(model:, refusal: LeaseNotYours, rule:)
    }
    Ok(lease) -> run(lease)
  }
}

/// An ack or a nack.
fn settle(
  model model: Model,
  mark mark: Mark,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  name name: RecordName,
  now now: Int,
) -> Step {
  let action = case mark {
    Acked -> "Ack"
    _ -> "Nack"
  }
  use lease <- with_lease(model:, consumer:, lease_id:, action:)
  use <- bool.lazy_guard(
    when: lease.pocket_key != name.pocket_key,
    return: fn() {
      let rule = "Refuse" <> action <> "WrongPocket"
      refused(model:, refusal: RecordNotHeld(name), rule:)
    },
  )
  let assert Ok(pocket) = find_pocket(model:, key: lease.pocket_key)
  let at = held_time(model:, now:)
  let is_named = fn(held: HeldVersion) { held.version.key == name.record_key }
  case list.partition(pocket.held, is_named) {
    #([], _) -> {
      let rule = "Refuse" <> action <> "NotHeld"
      refused(model:, refusal: RecordNotHeld(name), rule:)
    }
    #([held, ..], _) if held.mark != Unsettled && held.mark != mark -> {
      let rule = "Refuse" <> action <> "MarkConflict"
      refused(model:, refusal: MarkConflict(name), rule:)
    }
    #([held, ..], others) -> {
      let nacked_at = case mark, held.nacked_at {
        Nacked, None -> Some(at)
        _, first -> first
      }
      let held = HeldVersion(..held, mark:, nacked_at:)
      let model = put_pocket(model, Pocket(..pocket, held: [held, ..others]))
      let lease = Lease(..lease, consecutive_expiries: 0)
      let #(model, lease) = extend(model:, lease:, at:)
      let rules = [action <> "MarksRecord"]
      Step(model:, answer: Marked(lease.expires_at), rules:)
    }
  }
}

fn renew(
  model model: Model,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  now now: Int,
) -> Step {
  use lease <- with_lease(model:, consumer:, lease_id:, action: "Renew")
  let #(model, lease) = extend(model:, lease:, at: held_time(model:, now:))
  Step(model:, answer: Renewed(lease.expires_at), rules: ["Renew"])
}

fn release(
  model model: Model,
  consumer consumer: String,
  lease_id lease_id: LeaseId,
  now now: Int,
) -> Step {
  use lease <- with_lease(model:, consumer:, lease_id:, action: "Release")
  let at = held_time(model:, now:)
  let #(model, pocket) = end_lease(model:, lease:, at:)
  let #(state, position, used) = case pocket.waiting {
    [] -> #(Idle, None, 0)
    _ -> #(Queued, Some(model.next_position), 1)
  }
  let model =
    Model(..model, next_position: model.next_position + used)
    |> put_pocket(Pocket(..pocket, state:, position:))
  let rules = ["ReleaseEndsLease", "KeepShedVersions"]
  Step(model:, answer: Released(lease_id:, pocket: state), rules:)
}

/// Ends the lease and settles its held versions (`EndHoldResult`), and keeps
/// what the pocket sheds (`KeepShedVersions`). The caller places the pocket.
fn end_lease(
  model model: Model,
  lease lease: Lease,
  at at: Int,
) -> #(Model, Pocket) {
  let assert Ok(pocket) = find_pocket(model:, key: lease.pocket_key)
  let leases = list.filter(model.leases, fn(other) { other.id != lease.id })
  let model = Model(..model, leases:, latest: Some(at))
  use #(model, pocket), held <- list.fold(held_in_order(pocket), #(
    model,
    Pocket(..pocket, held: []),
  ))
  let HeldVersion(version:, mark:, nacked_at:) = held
  let #(newer, others) =
    list.partition(pocket.waiting, fn(other) { other.key == version.key })
  let in_place_of_held = fn(version: Waiting) {
    let version = Waiting(..version, position: held.version.position)
    Pocket(..pocket, waiting: [version, ..others])
  }
  case mark, newer {
    Unsettled, [] -> #(model, in_place_of_held(version))
    Unsettled, [newer, ..] -> {
      let pocket_key = pocket.key
      let reason = BySupersede
      let model = add_discard(model:, pocket_key:, version:, reason:, at:)
      #(model, in_place_of_held(newer))
    }
    Acked, _ -> #(model, pocket)
    Nacked, _ -> {
      let assert Some(nacked_at) = nacked_at
      let letter =
        DeadLetter(
          pocket_key: pocket.key,
          key: version.key,
          rank: version.rank,
          payload: version.payload,
          nacked_by: lease.consumer,
          nacked_at:,
          expires_at: at + model.config.dead_letter_ttl,
        )
      let dead_letters = list.append(model.dead_letters, [letter])
      #(Model(..model, dead_letters:), pocket)
    }
  }
}

// --- Tick -------------------------------------------------------------------

fn tick(model model: Model, now now: Int) -> Step {
  let at = held_time(model:, now:)
  let due =
    earliest_first(model.leases, by: fn(lease) { lease.expires_at })
    |> list.filter(fn(lease) { lease.expires_at <= at })
  let #(model, rules) =
    list.fold(due, #(Model(..model, latest: Some(at)), []), fn(done, lease) {
      let #(model, rule) = lapse(model: done.0, lease:, at:)
      #(model, ["LeaseLapses", "KeepShedVersions", rule, ..done.1])
    })
  // From the state that the lapses left.
  let #(due_discards, discards) =
    list.partition(model.discards, fn(entry) { entry.expires_at <= at })
  let #(due_letters, dead_letters) =
    list.partition(model.dead_letters, fn(entry) { entry.expires_at <= at })
  let rules =
    list.flatten([
      ["TickMovesTimeOn"],
      list.map(due_discards, fn(_) { "DiscardDecays" }),
      list.map(due_letters, fn(_) { "DeadLetterDecays" }),
      rules,
    ])
  let answer =
    Ticked(
      lapsed: list.map(due, fn(lease) { lease.id }),
      discards: list.length(due_discards),
      dead_letters: list.length(due_letters),
    )
  Step(model: Model(..model, discards:, dead_letters:), answer:, rules:)
}

fn lapse(
  model model: Model,
  lease lease: Lease,
  at at: Int,
) -> #(Model, String) {
  let #(model, pocket) = end_lease(model:, lease:, at:)
  let expiries = lease.consecutive_expiries + 1
  let parks = expiries >= model.config.max_consecutive_expiries
  case parks, pocket.waiting {
    True, _ -> #(
      put_pocket(model, Pocket(..pocket, state: Parked, position: None)),
      "LeaseExpiryParksPocket",
    )
    False, [] -> #(
      put_pocket(model, Pocket(..pocket, state: Idle, position: None)),
      "LeaseExpiryKeepsPlace",
    )
    False, _ -> {
      let lapsed_pockets = [#(pocket.key, expiries), ..model.lapsed_pockets]
      #(
        Model(..model, lapsed_pockets:)
          |> put_pocket(Pocket(..pocket, state: Queued)),
        "LeaseExpiryKeepsPlace",
      )
    }
  }
}

/// Puts a list that is in the order of creation into the order of a tick, where
/// that order settles ties.
pub fn earliest_first(
  entries: List(entry),
  by expires_at: fn(entry) -> Int,
) -> List(entry) {
  entries
  |> list.map(expires_at)
  |> list.unique
  |> list.sort(int.compare)
  |> list.flat_map(fn(time) {
    list.filter(entries, fn(entry) { expires_at(entry) == time })
  })
}

/// What a pull of everything would hand out if the lease of the pocket ended now
/// and no rule moved it: each key and payload, oldest first. This shows the
/// deferred versions and the places of the records.
pub fn shown(model model: Model, pocket pocket: Pocket) -> List(Record) {
  let lease =
    list.find(model.leases, fn(lease) { lease.pocket_key == pocket.key })
  let pocket = case lease {
    Ok(lease) -> end_lease(model:, lease:, at: 0).1
    Error(Nil) -> pocket
  }
  let count = list.length(pocket.waiting)
  hand_out(pocket:, limit: count).1
}
