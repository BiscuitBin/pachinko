//// Answers the requests of docs/reference/http-api.md. This module ties the
//// others together and holds no rule of the queue:
////
//// 1. `pachinko/router` finds the route: 404 or 405.
//// 2. `pachinko/board_owner` says whether there is a board: 503.
//// 3. `pachinko/listener` reads the body, which is check 1.
//// 4. `pachinko/wire` runs the checks 2 to 7.
//// 5. The board runs the command, which is check 8.
//// 6. `pachinko/wire` writes the reply.

import gleam/http/response.{Response}
import gleam/list
import gleam/option.{None, Some}
import gleam/result
import gleam/string_tree
import pachinko/board.{type Command, type LeaseView}
import pachinko/board_owner.{type Handle, type Service}
import pachinko/config.{type Config}
import pachinko/listener.{type Answer, type Request, HangUp, Reply}
import pachinko/payload.{type Payload}
import pachinko/pocket.{type BatchRecord, BatchRecord}
import pachinko/router.{type BodyRoute}
import pachinko/warden
import pachinko/wire.{type Refusal}

/// Answers one request. It has to run in the process that the listener made for
/// the request: that one dies when the client goes, which withdraws a pull that
/// waits (docs/reference/http-api.md, "Timeout and lost pull replies").
pub fn handle(
  request request: Request,
  service service: Service,
  config config: Config,
) -> Answer {
  let deadline_ms = board_owner.now_ms(service) + config.request_timeout_ms
  case router.find(method: request.method, path: request.path) {
    Error(router.UnknownPath) ->
      empty(status: 404, headers: []) |> close_unread(of: request)
    Error(router.WrongMethod(allowed:)) ->
      empty(status: 405, headers: [#("allow", allowed)])
      |> close_unread(of: request)
    Ok(router.Health) -> healthy() |> close_unread(of: request)
    Ok(router.Ready) ->
      case board_owner.readiness(service) {
        Ok(Nil) -> empty(status: 204, headers: [])
        Error(reason) -> refuse(not_ready(reason))
      }
      |> close_unread(of: request)
    Ok(router.ReadLease(raw_consumer_id:)) ->
      {
        use handle <- with_board(request:, service:)
        case wire.decode_consumer_id(raw_consumer_id) {
          Ok(consumer) -> read_lease(handle:, consumer:, deadline_ms:)
          Error(refusal) -> refuse(refusal)
        }
      }
      |> close_unread(of: request)
    Ok(router.WithBody(route:)) -> {
      use handle <- with_board(request:, service:)
      let within_ms = deadline_ms - board_owner.now_ms(service)
      use body <- with_body(request:, config:, within_ms:)
      case decode(route:, headers: request.headers, body:, config:) {
        Ok(command) -> run(handle:, command:, deadline_ms:)
        Error(refusal) -> refuse(refusal)
      }
    }
  }
}

// ------------------------------------------- before the board is reached ---

/// Reads the way to the board once. A request never goes on to a later board
/// (ruling O5).
fn with_board(
  request request: Request,
  service service: Service,
  next next: fn(Handle) -> Answer,
) -> Answer {
  case board_owner.handle(service) {
    Ok(handle) -> next(handle)
    Error(reason) -> refuse(not_ready(reason)) |> close_unread(of: request)
  }
}

/// Check 1, within the time that the request has left.
fn with_body(
  request request: Request,
  config config: Config,
  within_ms within_ms: Int,
  next next: fn(BitArray) -> Answer,
) -> Answer {
  let max_bytes = config.max_body_bytes
  case listener.read_body(body: request.body, max_bytes:, within_ms:) {
    Ok(body) -> next(body)
    Error(listener.TooLarge) ->
      refuse(wire.BodyTooLarge(max_body_bytes: max_bytes))
      |> close_unread(of: request)
    Error(listener.TooSlow) ->
      refuse(wire.RequestTimeout) |> close_unread(of: request)
  }
}

/// For an answer that does not wait for the end of the body. The connection is of
/// no use after that, and the client has to know.
fn close_unread(answer: Answer, of request: Request) -> Answer {
  case answer, listener.has_body(request.body) {
    Reply(response:), True ->
      Reply(response.set_header(response, "connection", "close"))
    _, _ -> answer
  }
}

/// The checks 2 to 7, and the command of a request that passes them.
fn decode(
  route route: BodyRoute,
  headers headers: wire.Headers,
  body body: BitArray,
  config config: Config,
) -> Result(Command, Refusal) {
  let config.Config(max_batch_rows:, max_payload_bytes:, ..) = config
  case route {
    router.Publish(raw_name:) -> {
      use publish <- result.map(wire.decode_publish(
        raw_name:,
        headers:,
        body:,
        max_payload_bytes:,
      ))
      board.Publish(to_row(publish))
    }
    router.PublishBatch -> {
      use rows <- result.map(wire.decode_publish_batch(
        headers:,
        body:,
        max_batch_rows:,
        max_payload_bytes:,
      ))
      board.PublishBatch(list.map(rows, to_row))
    }
    router.Pull(raw_consumer_id:) -> {
      use pull <- result.map(wire.decode_pull(raw_consumer_id:, headers:, body:))
      board.Pull(consumer: pull.consumer_id, limit: pull.limit)
    }
    router.Ack(raw_lease_id:) -> {
      use ack <- result.map(wire.decode_settlement(
        raw_lease_id:,
        headers:,
        body:,
      ))
      board.Ack(
        consumer: ack.consumer_id,
        lease_id: ack.lease_id,
        name: ack.name,
      )
    }
    router.Nack(raw_lease_id:) -> {
      use nack <- result.map(wire.decode_settlement(
        raw_lease_id:,
        headers:,
        body:,
      ))
      board.Nack(
        consumer: nack.consumer_id,
        lease_id: nack.lease_id,
        name: nack.name,
      )
    }
    router.Renew(raw_lease_id:) -> {
      use renew <- result.map(wire.decode_lease_action(
        raw_lease_id:,
        headers:,
        body:,
      ))
      board.Renew(consumer: renew.consumer_id, lease_id: renew.lease_id)
    }
    router.Release(raw_lease_id:) -> {
      use release <- result.map(wire.decode_lease_action(
        raw_lease_id:,
        headers:,
        body:,
      ))
      board.Release(consumer: release.consumer_id, lease_id: release.lease_id)
    }
  }
}

fn to_row(publish: wire.Publish) -> board.Row {
  let wire.Publish(name:, rank:, payload:) = publish
  board.Row(name:, rank:, payload:)
}

// ------------------------------------------------------------- the board ---

fn run(
  handle handle: Handle,
  command command: Command,
  deadline_ms deadline_ms: Int,
) -> Answer {
  case board_owner.run(handle:, command:, deadline_ms:) {
    // The service stops (ruling O32).
    board_owner.Answered(board.Failed(board.LeaseIdSourceFailed(..))) -> HangUp
    board_owner.Answered(answer) -> to_answer(answer:, command:)
    other -> unanswered(other)
  }
}

fn read_lease(
  handle handle: Handle,
  consumer consumer: String,
  deadline_ms deadline_ms: Int,
) -> Answer {
  case board_owner.read_lease(handle:, consumer:, deadline_ms:) {
    board_owner.LeaseRead(lease: Some(lease)) -> json(lease_reply(lease))
    board_owner.LeaseRead(lease: None) -> empty(status: 204, headers: [])
    other -> unanswered(other)
  }
}

/// The board gave no answer.
fn unanswered(reply: board_owner.Reply) -> Answer {
  case reply {
    board_owner.TimedOutUnsent | board_owner.TimedOutPerhapsApplied ->
      refuse(wire.RequestTimeout)
    board_owner.NotReady(reason:) -> refuse(not_ready(reason))
    // The warden has logged why.
    board_owner.BoardFailed -> refuse(wire.NotReady(wire.OutcomeUnknown))
    board_owner.Answered(..) | board_owner.LeaseRead(..) ->
      panic as "the board gave the answer to another question"
  }
}

/// What the board says to a command. What it cannot say to a checked request
/// answers 503 `not_ready` and is logged as an error, as docs/reference/http-api.md,
/// "Error codes", asks for an unknown refusal. A crash does just that.
fn to_answer(answer answer: board.Answer, command command: Command) -> Answer {
  case answer, command {
    board.Published(outcome:), _ ->
      json(wire.publish_reply(to_outcome(outcome)))
    board.BatchPublished(rows:), _ ->
      json(wire.publish_batch_reply(list.map(rows, to_row_outcome)))
    board.Batch(lease_id:, pocket_key:, expires_at:, records:), _ ->
      json(
        wire.pull_reply(wire.Batch(
          lease_id:,
          pocket_key:,
          expires_at:,
          records: list.map(records, to_reply_record),
        )),
      )
    board.NoPocketAvailable, _ -> json(wire.pull_reply(wire.NoPocket))
    board.NothingClaimed, _ -> json(wire.pull_reply(wire.NothingClaimed))
    board.Marked(expires_at:), _ | board.Renewed(expires_at:), _ ->
      json(wire.expires_at_reply(expires_at))
    board.Released(lease_id:, pocket: pocket.Queued), _ ->
      json(wire.release_reply(lease_id:, pocket: wire.Queued))
    board.Released(lease_id:, pocket: pocket.Idle), _ ->
      json(wire.release_reply(lease_id:, pocket: wire.Idle))
    board.Refused(board.EqualRank(name:)), board.Publish(row:) ->
      refuse(wire.EqualRank(name:, rank: row.rank))
    board.Refused(board.LeaseNotActive), _ -> refuse(wire.LeaseNotActive)
    board.Refused(board.LeaseNotYours), _ -> refuse(wire.LeaseNotYours)
    board.Refused(board.RecordNotHeld(name:)), _ ->
      refuse(wire.RecordNotHeld(name:))
    board.Refused(board.MarkConflict(name:)), _ ->
      refuse(wire.MarkConflict(name:))
    // `Failed` never comes here. `run` takes the failed lease-id source, and
    // `board_process` ends the board at any other defect.
    board.Refused(board.RankOutOfRange(..)), _
    | board.Refused(board.InvalidRecordName(..)), _
    | board.Refused(board.EqualRank(..)), _
    | board.Released(pocket: pocket.Parked, ..), _
    | board.Ticked(..), _
    | board.Failed(..), _
    -> panic as "the board cannot say this to a checked request"
  }
}

fn to_outcome(outcome: board.PublishOutcome) -> wire.PublishOutcome {
  case outcome {
    board.Created -> wire.Created
    board.NewKey -> wire.NewKey
    board.Superseded -> wire.Superseded
    board.Stale -> wire.Stale
  }
}

fn to_row_outcome(row: board.RowOutcome) -> wire.RowOutcome {
  case row {
    board.RowPublished(outcome:) -> wire.RowPublished(to_outcome(outcome))
    board.RowEqualRank -> wire.RowEqualRank
  }
}

fn to_reply_record(record: BatchRecord(Payload)) -> wire.ReplyRecord {
  let BatchRecord(key: record_key, rank:, payload:, ..) = record
  wire.ReplyRecord(record_key:, rank:, payload:)
}

fn lease_reply(lease: LeaseView) -> wire.Reply {
  let board.LeaseView(lease_id:, pocket_key:, expires_at:, held_records:) =
    lease
  let records =
    list.map(held_records, fn(record) {
      let mark = case record.mark {
        pocket.Unsettled -> wire.Unsettled
        pocket.Acked -> wire.Acked
        pocket.Nacked -> wire.Nacked
      }
      #(to_reply_record(record), mark)
    })
  wire.lease_reply(lease_id:, pocket_key:, expires_at:, records:)
}

// -------------------------------------------------------------- answers ---

fn not_ready(reason: warden.NotReady) -> Refusal {
  wire.NotReady(case reason {
    warden.Starting -> wire.Starting
    warden.Restarting -> wire.Restarting
    warden.Stopping -> wire.Stopping
  })
}

fn refuse(refusal: Refusal) -> Answer {
  json(wire.refusal_reply(refusal))
}

fn json(reply: wire.Reply) -> Answer {
  let wire.Reply(status:, content_type:, body:) = reply
  Reply(Response(status:, headers: [#("content-type", content_type)], body:))
}

/// Ruling O21 sets this content type, and that an empty answer has none.
fn healthy() -> Answer {
  let headers = [#("content-type", "text/plain; charset=utf-8")]
  Reply(Response(status: 200, headers:, body: string_tree.from_string("ok")))
}

fn empty(
  status status: Int,
  headers headers: List(#(String, String)),
) -> Answer {
  Reply(Response(status:, headers:, body: string_tree.new()))
}
