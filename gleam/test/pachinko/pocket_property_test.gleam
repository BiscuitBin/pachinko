//// Random calls on a pocket, each compared with a model.
////
//// The model keeps its records in a list and is written from the `requires`
//// and `ensures` clauses of `crates/pocket/specs/pocket.allium` and
//// `crates/record-queue/specs/record-queue.allium`. It uses nothing of
//// `pachinko/pocket` but the types of the answers.

import gleam/bool
import gleam/dict.{type Dict}
import gleam/int
import gleam/list
import gleam/option.{type Option, None, Some}
import gleam/order
import gleam/pair
import gleam/result
import gleam/string
import pachinko/pocket.{
  type BatchRecord, type EndHoldAnswer, type HeldRecord, type Mark, type Place,
  type Pocket, type PublishAnswer, type Refusal, Acked, BatchRecord,
  CreateAnswer, EndHoldAnswer, EqualRank, HeldRecord, Idle, Keep, MarkConflict,
  Move, Nacked, NewKey, NotHeld, NumberOutOfRange, Park, Parked,
  PocketNotClaimable, PublishAnswer, Queued, RankOutOfRange, RecordNotHeld,
  ShedNacked, ShedStale, ShedSuperseded, ShedVersion, Stale, Superseded,
  Unsettled,
}
import qcheck

const lowest = -9_223_372_036_854_775_808

const last = 9_223_372_036_854_775_807

// --- The model --------------------------------------------------------------

/// The fields are those of the entities `Pocket` and `RecordQueue`. Payloads
/// are numbers, each used once, so that a payload names a version.
type Model {
  Model(
    position: Option(Int),
    parked: Bool,
    records: List(ModelRecord),
    remembered: List(#(String, Int)),
  )
}

/// `rank` and `payload` are the newest version, held or not.
type ModelRecord {
  ModelRecord(
    key: String,
    rank: Int,
    payload: Int,
    position: Int,
    hold: Option(ModelHold),
  )
}

type ModelHold {
  ModelHold(
    rank: Int,
    payload: Int,
    mark: Mark,
    note: Option(Int),
    deferred_position: Option(Int),
  )
}

type Answer {
  Published(PublishAnswer(Int, Int))
  Pulled(List(BatchRecord(Int)))
  Marked
  Ended(EndHoldAnswer(Int, Int))
}

type Call {
  Publish(key: String, rank: Int, next_number: Int, payload: Int)
  Pull(limit: Int)
  Ack(key: String)
  Nack(key: String, note: Option(Int))
  EndHold(place: Place)
}

/// What a call does to the model, and the rules of the specifications that
/// said so.
type Step {
  Step(result: Result(#(Model, Answer), Refusal), rules: List(String))
}

fn refused(refusal refusal: Refusal, rule rule: String) -> Step {
  Step(result: Error(refusal), rules: [rule])
}

fn model_call(model model: Model, call call: Call) -> Step {
  case call {
    Publish(..) -> model_publish(model:, call:)
    Pull(limit:) -> model_pull(model:, limit:)
    Ack(key:) -> model_mark(model:, key:, mark: Acked, note: None)
    Nack(key:, note:) -> model_mark(model:, key:, mark: Nacked, note:)
    EndHold(place:) -> model_end_hold(model:, place:)
  }
}

fn in_range(number: Int) -> Bool {
  lowest <= number && number <= last
}

fn find(model model: Model, key key: String) -> Result(ModelRecord, Nil) {
  list.find(model.records, fn(record) { record.key == key })
}

fn replace(model model: Model, record record: ModelRecord) -> Model {
  let others = list.filter(model.records, fn(other) { other.key != record.key })
  Model(..model, records: [record, ..others])
}

/// The records with a hold, or those without, by (position, key).
fn in_order(model model: Model, held held: Bool) -> List(ModelRecord) {
  model.records
  |> list.filter(fn(record) { option.is_some(record.hold) == held })
  |> list.sort(fn(one, other) {
    order.break_tie(
      in: int.compare(one.position, other.position),
      with: string.compare(one.key, other.key),
    )
  })
}

fn model_is_held(model: Model) -> Bool {
  in_order(model:, held: True) != []
}

/// The rank of the newest version or, without a record, the remembered one.
fn highest_rank(model model: Model, key key: String) -> Result(Int, Nil) {
  case find(model:, key:) {
    Ok(record) -> Ok(record.rank)
    Error(Nil) -> list.key_find(model.remembered, key)
  }
}

fn model_publish(model model: Model, call call: Call) -> Step {
  let assert Publish(key:, rank:, next_number:, payload:) = call
  let highest = highest_rank(model:, key:)
  let in_line = option.is_some(model.position)
  let can_store = in_range(rank) && in_range(next_number)
  case highest {
    _ if !can_store ->
      case in_range(rank) {
        False -> refused(refusal: RankOutOfRange, rule: "RankBeyond64Bits")
        True -> refused(refusal: NumberOutOfRange, rule: "NumberBeyond64Bits")
      }
    _ if !in_line && next_number == last ->
      refused(refusal: NumberOutOfRange, rule: "RefusePublishNumberOutOfRange")
    Ok(highest) if rank == highest ->
      refused(refusal: EqualRank, rule: "RefusePublishEqualRank")
    Ok(highest) if rank < highest -> {
      let shed =
        Some(ShedVersion(key:, rank:, payload:, reason: ShedStale, note: None))
      let answer = PublishAnswer(outcome: Stale, shed:, revived: False, used: 0)
      Step(result: Ok(#(model, Published(answer))), rules: [
        "DropStalePublish",
        "PublishKeepsPlace",
      ])
    }
    _ -> model_accept(model:, key:, rank:, next_number:, payload:)
  }
}

/// `PublishNewKey`, `Supersede` and `DeferBehindHeldVersion`, and then the
/// place of the pocket.
fn model_accept(
  model model: Model,
  key key: String,
  rank rank: Int,
  next_number next_number: Int,
  payload payload: Int,
) -> Step {
  let #(record, outcome, shed, rule) = case find(model:, key:) {
    Error(Nil) -> #(
      ModelRecord(key:, rank:, payload:, position: next_number, hold: None),
      NewKey,
      None,
      "PublishNewKey",
    )
    Ok(
      ModelRecord(
        hold: Some(ModelHold(deferred_position: None, ..) as hold),
        ..,
      ) as old,
    ) -> {
      let hold = Some(ModelHold(..hold, deferred_position: Some(next_number)))
      let record = ModelRecord(..old, rank:, payload:, hold:)
      #(record, Superseded, None, "DeferBehindHeldVersion")
    }
    Ok(old) -> {
      let shed =
        ShedVersion(
          key:,
          rank: old.rank,
          payload: old.payload,
          reason: ShedSuperseded,
          note: None,
        )
      let record = ModelRecord(..old, rank:, payload:)
      #(record, Superseded, Some(shed), "Supersede")
    }
  }
  let model = replace(model:, record:)
  let record_used = case shed {
    None -> 1
    Some(_) -> 0
  }
  case model.position {
    Some(_) -> {
      let answer =
        PublishAnswer(outcome:, shed:, revived: False, used: record_used)
      let rules = [rule, "PublishKeepsPlace"]
      Step(result: Ok(#(model, Published(answer))), rules:)
    }
    None -> {
      let position = Some(next_number + record_used)
      let model = Model(..model, position:, parked: False)
      let answer =
        PublishAnswer(outcome:, shed:, revived: True, used: record_used + 1)
      let rules = [rule, "PublishRevivesPocket"]
      Step(result: Ok(#(model, Published(answer))), rules:)
    }
  }
}

fn model_pull(model model: Model, limit limit: Int) -> Step {
  let batch = model |> in_order(held: False) |> list.take(int.max(limit, 0))
  let pulled =
    list.fold(batch, model, fn(model, record) {
      let hold =
        Some(ModelHold(
          rank: record.rank,
          payload: record.payload,
          mark: Unsettled,
          note: None,
          deferred_position: None,
        ))
      replace(model:, record: ModelRecord(..record, hold:))
    })
  let records =
    list.map(batch, fn(record) {
      let ModelRecord(key:, rank:, payload:, ..) = record
      BatchRecord(key:, rank:, payload:, mark: Unsettled)
    })
  let accepted = fn(rules) {
    Step(result: Ok(#(pulled, Pulled(records))), rules:)
  }
  case model.position, model_is_held(model) {
    None, _ ->
      refused(refusal: PocketNotClaimable, rule: "RefusePullNotClaimable")
    Some(_), True if records == [] -> accepted(["PullAddsNothingToHold"])
    Some(_), True -> accepted(["PullAddsToHold", "PullIntoHeldSet"])
    Some(_), False if limit < 1 -> accepted(["PullFindsNothing"])
    Some(_), False -> accepted(["PullOpensHold", "PullOpensHeldSet"])
  }
}

fn model_mark(
  model model: Model,
  key key: String,
  mark mark: Mark,
  note note: Option(Int),
) -> Step {
  let name = case mark {
    Acked -> "Ack"
    _ -> "Nack"
  }
  case model_is_held(model), find(model:, key:) {
    False, _ ->
      refused(refusal: NotHeld, rule: "Refuse" <> name <> "WithoutHold")
    True, Ok(ModelRecord(hold: Some(hold), ..) as record) ->
      case hold.mark {
        Unsettled -> {
          let hold = Some(ModelHold(..hold, mark:, note:))
          let model = replace(model:, record: ModelRecord(..record, hold:))
          Step(result: Ok(#(model, Marked)), rules: [name <> "MarksRecord"])
        }
        old if old == mark ->
          Step(result: Ok(#(model, Marked)), rules: [name <> "Repeats"])
        _ ->
          refused(
            refusal: MarkConflict,
            rule: "Refuse" <> name <> "MarkConflict",
          )
      }
    True, _ ->
      refused(refusal: RecordNotHeld, rule: "Refuse" <> name <> "NotHeld")
  }
}

fn model_end_hold(model model: Model, place place: Place) -> Step {
  let can_move = case place {
    Move(position) -> in_range(position)
    Keep | Park -> True
  }
  case model_is_held(model) {
    _ if !can_move ->
      refused(refusal: NumberOutOfRange, rule: "NumberBeyond64Bits")
    False -> refused(refusal: NotHeld, rule: "RefuseEndHoldWithoutHold")
    True -> {
      let #(model, shed, rules) =
        list.fold(in_order(model:, held: True), #(model, [], []), model_freed)
      let #(model, fate, rule) = model_place(model:, place:)
      let answer = EndHoldAnswer(fate:, shed: list.reverse(shed))
      let rules = [rule, "EndHeldSet", ..rules]
      Step(result: Ok(#(model, Ended(answer))), rules:)
    }
  }
}

fn model_place(
  model model: Model,
  place place: Place,
) -> #(Model, pocket.PocketFate, String) {
  case place, model.records {
    Park, _ -> #(
      Model(..model, parked: True, position: None),
      Parked,
      "EndHoldParksPocket",
    )
    _, [] -> #(Model(..model, position: None), Idle, "EndHoldIdlesEmptyPocket")
    Keep, _ -> #(model, Queued, "EndHoldKeepsPlace")
    Move(position), _ -> #(
      Model(..model, position: Some(position)),
      Queued,
      "EndHoldMovesPocket",
    )
  }
}

type Freed =
  #(Model, List(pocket.ShedVersion(Int, Int)), List(String))

/// The six `Freed` rules, for one held record.
fn model_freed(freed: Freed, record: ModelRecord) -> Freed {
  let #(model, shed, rules) = freed
  let assert Some(hold) = record.hold
  let shed_as = fn(reason) {
    let ModelHold(rank:, payload:, note:, ..) = hold
    [ShedVersion(key: record.key, rank:, payload:, reason:, note:), ..shed]
  }
  let requeued = ModelRecord(..record, hold: None)
  case hold.mark, hold.deferred_position {
    Unsettled, None -> #(replace(model:, record: requeued), shed, [
      "RequeueUnsettledRecord",
      ..rules
    ])
    Unsettled, Some(_) -> #(
      replace(model:, record: requeued),
      shed_as(ShedSuperseded),
      ["SupersedeUnsettledHeldVersion", ..rules],
    )
    Acked, None -> {
      let #(model, rule) = model_key_left(model:, record:)
      #(model, shed, ["ConsumeAckedRecord", rule, ..rules])
    }
    Acked, Some(position) -> #(
      replace(model:, record: ModelRecord(..requeued, position:)),
      shed,
      ["ConsumeAckedVersionQueueDeferred", ..rules],
    )
    Nacked, None -> {
      let #(model, rule) = model_key_left(model:, record:)
      let rules = ["DeadLetterNackedRecord", rule, ..rules]
      #(model, shed_as(ShedNacked), rules)
    }
    Nacked, Some(position) -> #(
      replace(model:, record: ModelRecord(..requeued, position:)),
      shed_as(ShedNacked),
      ["DeadLetterNackedVersionQueueDeferred", ..rules],
    )
  }
}

fn model_key_left(
  model model: Model,
  record record: ModelRecord,
) -> #(Model, String) {
  let ModelRecord(key:, rank:, ..) = record
  let records = list.filter(model.records, fn(other) { other.key != key })
  let rule = case list.key_find(model.remembered, key) {
    Ok(_) -> "RaiseRememberedRank"
    Error(Nil) -> "RememberLeavingKey"
  }
  let remembered = list.key_set(model.remembered, key, rank)
  #(Model(..model, records:, remembered:), rule)
}

// --- The pocket beside the model --------------------------------------------

fn pocket_call(
  pocket pocket: Pocket(Int, Int),
  call call: Call,
) -> Result(#(Pocket(Int, Int), Answer), Refusal) {
  let marked = result.map(_, fn(pocket) { #(pocket, Marked) })
  case call {
    Publish(key:, rank:, next_number:, payload:) ->
      pocket.publish(pocket:, record_key: key, rank:, next_number:, payload:)
      |> result.map(pair.map_second(_, Published))
    Pull(limit:) ->
      pocket.pull(pocket:, limit:) |> result.map(pair.map_second(_, Pulled))
    Ack(key:) -> pocket.ack(pocket:, record_key: key) |> marked
    Nack(key:, note:) -> pocket.nack(pocket:, record_key: key, note:) |> marked
    EndHold(place:) ->
      pocket.end_hold(pocket:, place:) |> result.map(pair.map_second(_, Ended))
  }
}

type Pair {
  Pair(pocket: Pocket(Int, Int), model: Model)
}

/// Makes one call on both, and compares the answers, every view and the
/// invariants. Gives no answer back for a refused call.
fn both(
  pair pair: Pair,
  call call: Call,
) -> #(Pair, Option(Answer), List(String)) {
  let Step(result: expected, rules:) = model_call(model: pair.model, call:)
  let actual = pocket_call(pocket: pair.pocket, call:)
  assert result.map(actual, pair.second) == result.map(expected, pair.second)
  case actual, expected {
    Ok(#(pocket, answer)), Ok(#(model, _)) -> {
      let pair = Pair(pocket:, model:)
      assert_same(pair)
      #(pair, Some(answer), rules)
    }
    _, _ -> #(pair, None, rules)
  }
}

fn assert_same(pair: Pair) -> Nil {
  let Pair(pocket:, model:) = pair
  let held = model_is_held(model)
  let records = list.length(model.records)
  assert pocket.key(pocket) == "p"
  assert pocket.position(pocket) == model.position
  assert pocket.is_parked(pocket) == model.parked
  assert pocket.is_held(pocket) == held
  assert pocket.is_queued(pocket) == { !model.parked && !held && records > 0 }
  assert pocket.is_idle(pocket) == { !model.parked && records == 0 }
  assert pocket.record_count(pocket) == records
  assert pocket.remembered_rank_count(pocket) == list.length(model.remembered)
  assert pocket.held_records(pocket) == model_held_records(model)
  assert pocket.broken_invariant(pocket) == None
}

fn model_held_records(model: Model) -> List(HeldRecord(Int, Int)) {
  use record <- list.map(in_order(model:, held: True))
  let assert Some(ModelHold(rank:, payload:, mark:, note:, ..)) = record.hold
  HeldRecord(key: record.key, rank:, payload:, mark:, note:)
}

/// Ends the hold, puts the pocket back in line and pulls every record, and
/// then publishes each key at and below its highest rank. That shows the
/// deferred versions, the order of the records and the remembered ranks,
/// which no view does. The run goes on from before the probe.
///
/// The numbers are the next free ones. Only where the counter has come to its
/// end are they the last ones in range instead, used or not, because a refusal
/// would show nothing.
fn probe(run: Run) -> Nil {
  let publish = fn(key, rank, next_number) {
    Publish(key:, rank:, next_number:, payload: -1)
  }
  let revive = publish("probe", 0, int.min(run.next_number, last - 1))
  let shown = list.fold([EndHold(Keep), revive, Pull(100)], run.pair, go_on)
  use key <- list.each(keys)
  let highest = result.unwrap(highest_rank(model: shown.model, key:), 0)
  // The publish before used two numbers at most.
  let next_number = int.min(run.next_number + 2, last)
  go_on(shown, publish(key, highest, next_number))
  go_on(shown, publish(key, highest - 1, next_number))
  Nil
}

fn go_on(pair: Pair, call: Call) -> Pair {
  both(pair:, call:).0
}

// --- Random runs ------------------------------------------------------------

/// A call before the run has given it a number, and a rank if that is to be
/// near the highest one of the key.
type Command {
  PublishNear(key: String, distance: Int)
  PublishAt(key: String, rank: Int)
  Other(Call)
  EndHoldAtTheBack
}

const keys = ["a", "aa", "😀"]

/// `next_number` is the board's counter: it starts at any number, and goes up
/// by what each answer says was used (`BoardPromises.NumbersRise`).
type Run {
  Run(
    pair: Pair,
    next_number: Int,
    /// The payload of the next publish.
    payload: Int,
    /// The payloads of the accepted versions that have not left.
    inside: List(Int),
    /// The version of each key that was handed out last.
    handed_out: Dict(String, #(Int, Int)),
    rules: List(String),
  )
}

fn command() -> qcheck.Generator(Command) {
  let key = one_of(first: "a", rest: list.drop(keys, 1))
  let near = fn(low, high) {
    qcheck.map2(key, qcheck.bounded_int(low, high), PublishNear)
  }
  let extreme =
    one_of(first: lowest - 1, rest: [lowest, 0, last - 1, last, last + 1])
  let note = qcheck.option_from(qcheck.bounded_int(0, 99))
  qcheck.from_weighted_generators(#(6, near(1, 3)), [
    #(1, near(0, 0)),
    #(1, near(-3, -1)),
    #(1, qcheck.map2(key, extreme, PublishAt)),
    #(
      6,
      qcheck.map(qcheck.bounded_int(-1, 4), fn(limit) { Other(Pull(limit)) }),
    ),
    #(7, qcheck.map(key, fn(key) { Other(Ack(key)) })),
    #(4, qcheck.map2(key, note, fn(key, note) { Other(Nack(key, note)) })),
    #(2, qcheck.return(Other(EndHold(Keep)))),
    #(2, qcheck.return(EndHoldAtTheBack)),
    #(1, qcheck.return(Other(EndHold(Park)))),
  ])
}

fn one_of(first first: a, rest rest: List(a)) -> qcheck.Generator(a) {
  qcheck.from_generators(qcheck.return(first), list.map(rest, qcheck.return))
}

/// The first number and the calls. One run in four comes near the last number.
fn scenario() -> qcheck.Generator(#(Int, List(Command))) {
  let start =
    qcheck.from_weighted_generators(#(3, qcheck.return(0)), [
      #(1, qcheck.map(qcheck.bounded_int(0, 12), fn(left) { last - left })),
    ])
  let commands = qcheck.generic_list(command(), qcheck.bounded_int(0, 80))
  qcheck.tuple2(start, commands)
}

/// Runs the commands, checks each step, and gives back the rules that it met.
fn run(scenario: #(Int, List(Command))) -> List(String) {
  let #(start, commands) = scenario
  let created =
    pocket.create(
      key: "p",
      next_number: start,
      record_key: "a",
      rank: 1,
      payload: 0,
    )
  case created {
    Error(refusal) -> {
      assert refusal == NumberOutOfRange && start == last
      ["RefuseCreatePocketNumberOutOfRange"]
    }
    Ok(#(pocket, answer)) -> {
      assert answer == CreateAnswer(used: 2) && start < last
      list.fold(commands, first_run(pocket:, start:), step).rules
    }
  }
}

/// What `CreatePocket` says of a pocket that was offered `start`.
fn first_run(pocket pocket: Pocket(Int, Int), start start: Int) -> Run {
  let position = start + 1
  let record = ModelRecord(key: "a", rank: 1, payload: 0, position:, hold: None)
  let model =
    Model(
      position: Some(start),
      parked: False,
      records: [record],
      remembered: [],
    )
  let pair = Pair(pocket:, model:)
  assert_same(pair)
  Run(
    pair:,
    next_number: start + 2,
    payload: 1,
    inside: [0],
    handed_out: dict.new(),
    rules: ["CreatePocket"],
  )
}

fn step(run: Run, command: Command) -> Run {
  let call = to_call(run:, command:)
  let #(pair, answer, rules) = both(pair: run.pair, call:)
  let before = run.pair.pocket
  let rules = list.append(rules, run.rules)
  let run = Run(..run, pair:, payload: run.payload + 1, rules:)
  let run = case call, answer {
    Publish(payload:, ..), Some(Published(answer)) -> {
      let sheds = list.map(option.values([answer.shed]), shed_payload)
      let inside = leave(inside: [payload, ..run.inside], leaving: sheds)
      allot(run: Run(..run, inside:), before:, used: answer.used)
    }
    Pull(_), Some(Pulled(records)) ->
      allot(run: hand_out(run:, records:), before:, used: 0)
    EndHold(place), Some(Ended(answer)) -> {
      let inside =
        run.inside
        |> leave(leaving: list.map(answer.shed, shed_payload))
        |> leave(leaving: acked_payloads(before))
      let used = case place, answer.fate {
        Move(_), Queued -> 1
        _, _ -> 0
      }
      allot(run: Run(..run, inside:), before:, used:)
    }
    _, _ -> allot(run:, before:, used: 0)
  }
  case call {
    EndHold(_) -> Nil
    _ -> assert_held_view_stable(before:, after: pair.pocket)
  }
  assert_nothing_lost(run)
  probe(run)
  run
}

fn to_call(run run: Run, command command: Command) -> Call {
  let Run(next_number:, payload:, ..) = run
  case command {
    Other(call) -> call
    EndHoldAtTheBack -> EndHold(Move(next_number))
    PublishAt(key:, rank:) -> Publish(key:, rank:, next_number:, payload:)
    PublishNear(key:, distance:) -> {
      let highest = result.unwrap(highest_rank(model: run.pair.model, key:), 0)
      Publish(key:, rank: highest + distance, next_number:, payload:)
    }
  }
}

fn shed_payload(version: pocket.ShedVersion(Int, Int)) -> Int {
  version.payload
}

fn acked_payloads(pocket: Pocket(Int, Int)) -> List(Int) {
  pocket.held_records(pocket)
  |> list.filter(fn(record) { record.mark == Acked })
  |> list.map(fn(record) { record.payload })
}

/// `NoSilentDropOnNormalReturn` and `EveryShedVersionReturned`, one half: what
/// leaves was inside, so it cannot leave twice.
fn leave(inside inside: List(Int), leaving leaving: List(Int)) -> List(Int) {
  use inside, payload <- list.fold(leaving, inside)
  assert list.contains(inside, payload)
  list.filter(inside, fn(other) { other != payload })
}

/// The other half: what has not left is still there. Seen only between holds
/// and in line, when a pull shows every version.
fn assert_nothing_lost(run: Run) -> Nil {
  let pocket = run.pair.pocket
  use <- bool.guard(when: !pocket.is_queued(pocket), return: Nil)
  let assert Ok(#(_, records)) = pocket.pull(pocket:, limit: 100)
  let found = list.map(records, fn(record) { record.payload })
  assert list.sort(found, int.compare) == list.sort(run.inside, int.compare)
}

/// `ContiguousPrefixAllocation`: a pocket that got a new place took one of the
/// numbers that were used.
fn allot(run run: Run, before before: Pocket(Int, Int), used used: Int) -> Run {
  let next_number = run.next_number + used
  case pocket.position(run.pair.pocket) {
    Some(position) -> {
      assert Some(position) == pocket.position(before)
        || { run.next_number <= position && position < next_number }
      Nil
    }
    None -> Nil
  }
  Run(..run, next_number:)
}

/// `MonotonicKeyRanks`: each version handed out is the last one of its key
/// again, or ranks above it.
fn hand_out(run run: Run, records records: List(BatchRecord(Int))) -> Run {
  let handed_out =
    list.fold(records, run.handed_out, fn(handed_out, record) {
      let version = #(record.rank, record.payload)
      case dict.get(handed_out, record.key) {
        Ok(earlier) -> {
          assert version == earlier || record.rank > earlier.0
          Nil
        }
        Error(Nil) -> Nil
      }
      dict.insert(handed_out, record.key, version)
    })
  Run(..run, handed_out:)
}

/// `HeldViewStability`: outside the end of a hold, each held record stays as it
/// was, but for its first mark.
fn assert_held_view_stable(
  before before: Pocket(Int, Int),
  after after: Pocket(Int, Int),
) -> Nil {
  let now = pocket.held_records(after)
  use old <- list.each(pocket.held_records(before))
  let assert Ok(new) = list.find(now, fn(new) { new.key == old.key })
  case old.mark {
    Unsettled -> {
      assert HeldRecord(..new, mark: Unsettled, note: None) == old
      Nil
    }
    Acked | Nacked -> {
      assert new == old
      Nil
    }
  }
}

pub fn any_calls_follow_the_specifications_test() -> Nil {
  let config =
    qcheck.default_config()
    |> qcheck.with_test_count(1000)
    |> qcheck.with_seed(qcheck.seed(20_270_102))
  use scenario <- qcheck.run(config, scenario())
  let _rules = run(scenario)
  Nil
}

/// The runs would prove little if they never reached a rule. This names each
/// rule that the model can follow, and finds all of them in 1,000 more runs,
/// from another seed.
pub fn random_runs_reach_every_rule_test() -> Nil {
  let #(scenarios, _) =
    qcheck.generate(scenario(), 1000, qcheck.seed(20_270_103))
  let reached =
    scenarios
    |> list.flat_map(run)
    |> list.unique
    |> list.sort(string.compare)
  assert reached
    == [
      "AckMarksRecord", "AckRepeats", "ConsumeAckedRecord",
      "ConsumeAckedVersionQueueDeferred", "CreatePocket",
      "DeadLetterNackedRecord", "DeadLetterNackedVersionQueueDeferred",
      "DeferBehindHeldVersion", "DropStalePublish", "EndHeldSet",
      "EndHoldIdlesEmptyPocket", "EndHoldKeepsPlace", "EndHoldMovesPocket",
      "EndHoldParksPocket", "NackMarksRecord", "NackRepeats",
      "NumberBeyond64Bits", "PublishKeepsPlace", "PublishNewKey",
      "PublishRevivesPocket", "PullAddsNothingToHold", "PullAddsToHold",
      "PullFindsNothing", "PullIntoHeldSet", "PullOpensHeldSet", "PullOpensHold",
      "RaiseRememberedRank", "RankBeyond64Bits", "RefuseAckMarkConflict",
      "RefuseAckNotHeld", "RefuseAckWithoutHold",
      "RefuseCreatePocketNumberOutOfRange", "RefuseEndHoldWithoutHold",
      "RefuseNackMarkConflict", "RefuseNackNotHeld", "RefuseNackWithoutHold",
      "RefusePublishEqualRank", "RefusePublishNumberOutOfRange",
      "RefusePullNotClaimable", "RememberLeavingKey", "RequeueUnsettledRecord",
      "Supersede", "SupersedeUnsettledHeldVersion",
    ]
}
