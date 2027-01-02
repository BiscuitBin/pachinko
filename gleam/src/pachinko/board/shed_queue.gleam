//// A shed queue: the board's discards, or its dead letters, until they decay.
//// Entries leave earliest `expires_at` first, and those that share one in the
//// order they were added (`TickAppliesInOrder` in docs/specs/pachinko.allium).

import gleam/list
import pachinko/board/ordered_index.{type OrderedIndex}
import pachinko/payload.{type Payload}
import pachinko/pocket.{type ShedReason}
import pachinko/rank.{type Rank}

/// A version that was superseded, or stale. Times are in milliseconds.
pub type Discard {
  Discard(
    pocket_key: String,
    record_key: String,
    rank: Rank,
    payload: Payload,
    reason: ShedReason,
    shed_at: Int,
    expires_at: Int,
  )
}

/// A version that was nacked. Times are in milliseconds.
pub type DeadLetter {
  DeadLetter(
    pocket_key: String,
    record_key: String,
    rank: Rank,
    payload: Payload,
    nacked_by: String,
    nacked_at: Int,
    expires_at: Int,
  )
}

/// `added` counts every entry that was ever added, and orders them.
pub opaque type ShedQueue(entry) {
  ShedQueue(entries: OrderedIndex(Int, entry), added: Int)
}

pub fn new() -> ShedQueue(entry) {
  ShedQueue(entries: ordered_index.new(), added: 0)
}

pub fn add(
  queue queue: ShedQueue(entry),
  entry entry: entry,
  expires_at expires_at: Int,
) -> ShedQueue(entry) {
  let ShedQueue(entries:, added:) = queue
  let at = #(expires_at, added)
  ShedQueue(
    entries: ordered_index.insert(index: entries, at:, entry:),
    added: added + 1,
  )
}

/// Takes the entries that are due, in the order they decay.
pub fn decay(
  queue queue: ShedQueue(entry),
  now now: Int,
) -> #(List(entry), ShedQueue(entry)) {
  let #(due, entries) = ordered_index.take_due(index: queue.entries, now:)
  #(due, ShedQueue(..queue, entries:))
}

/// All entries, in the order they will decay.
pub fn entries(queue: ShedQueue(entry)) -> List(entry) {
  list.map(ordered_index.to_list(queue.entries), fn(entry) { entry.1 })
}
