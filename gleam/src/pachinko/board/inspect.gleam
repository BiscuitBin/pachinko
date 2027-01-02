//// What a test can see of a board, and no caller of the service can. The values
//// are copies, so nothing here changes a board.

import gleam/dict.{type Dict}
import gleam/option.{type Option}
import pachinko/board/shed_queue.{type DeadLetter, type Discard}
import pachinko/lease_id.{type LeaseId}
import pachinko/payload.{type Payload}
import pachinko/pocket.{type Pocket}

/// An active lease. Times are in milliseconds.
pub type Lease {
  Lease(
    id: LeaseId,
    pocket_key: String,
    consumer: String,
    granted_at: Int,
    expires_at: Int,
    /// How many leases in a row had lapsed on the pocket before this one. An
    /// ack or a nack sets it to 0.
    consecutive_expiries: Int,
  )
}

pub type Snapshot {
  Snapshot(
    next_position: Int,
    /// `None` until a rule reads the clock.
    latest: Option(Int),
    last_lease_id: Int,
    pockets: Dict(String, Pocket(Payload, Int)),
    /// The index of the queued pockets: position and pocket key, in order.
    pocket_queue: List(#(Int, String)),
    leases: Dict(LeaseId, Lease),
    consumers: Dict(String, LeaseId),
    /// The index of the leases by `expires_at`, in the order they lapse.
    lease_expiries: List(#(Int, Lease)),
    /// For each pocket that waits after a lapse, how many leases in a row
    /// have lapsed.
    lapsed_pockets: Dict(String, Int),
    /// Both in the order they decay.
    discards: List(Discard),
    dead_letters: List(DeadLetter),
  )
}
