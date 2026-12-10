"""The specification's Lease expiry and Timekeeping sections: the tick, the lapse and the three expiry rules.

`TickMovesTimeOn` answers `Tick()`. `LeaseLapses` waits on a clock trigger,
`lease: Lease.expires_at <= max(now, queue.latest)`, so its table is keyed by
that trigger, `Lease.expires_at`. The double has no background time:
`Queue.tick()` reads `now` once, holds `at = max(now, queue.latest)`, dispatches
`Tick()`, asks `due_lapses` for every active lease whose `expires_at <= at`,
and offers each one to `LEASE_EXPIRES_AT` as `LeaseExpiresAt`, one outcome per
lease. The trigger's `<= at` is that filter; the row's guard is the rule's
`requires: lease.status = active`, and when it fails nothing happens.

The row emits `LeaseLapsed(lease, at)`, which the three expiry rules answer in
the same outcome, with disjoint guards:

- `LeaseExpiryParksPocket`: `consecutive_expiries + 1 >= max_consecutive_expiries`,
  whether or not records remain;
- `LeaseExpiryKeepsPocketAtFront`: below the threshold, with a record that
  outlasts the lease; the pocket is queued at its old position, the front;
- `LeaseExpiryIdlesEmptyPocket`: below the threshold, with none.

Each one ends the lease through the lease-end module, `lease_end.end_lease`,
which writes `expired` and `ended_at = at` and sends every held record `Freed`;
the `Freed` table answers each one. Then the row writes the pocket's own
fields: the count raised by one, and its status. No expiry row allots a position.

Each expiry rule restates `lease.status = active` and `lease.expires_at <= at`.
Both restate `LeaseLapses` (spec note N37): because `LeaseLapses` and its expiry
rule are one outcome at one time `at`, the `LeaseLapsed` table's answer when no
guard holds is reached only by a hand-built dispatch.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from . import lease_end
from .inspection import Snapshot, View
from .model import Lease, LeaseStatus, Pocket, PocketStatus, Timestamp
from .rules import SPECIFICATION, NoGuardHolds, Rule, Table

if TYPE_CHECKING:
    from .queue import Outcome


@dataclass(frozen=True)
class Tick:
    """The `Tick()` trigger."""


@dataclass(frozen=True)
class LeaseExpiresAt:
    """The clock trigger `lease: Lease.expires_at <= max(now, queue.latest)`, for the lease with this id (N05)."""

    lease: str


@dataclass(frozen=True)
class LeaseLapsed:
    """The event `LeaseLapsed(lease, at)`; `lease` is the lease's id (N05)."""

    lease: str
    at: Timestamp


def due_lapses(state: Snapshot, at: Timestamp) -> tuple[Lease, ...]:
    """Every active lease whose `expires_at <= at`, the order one tick lapses them in.

    Smallest `expires_at` first, and among equals in the order the leases
    were granted, the snapshot's order (`TickAppliesInOrder`).
    """
    due = (lease for lease in state.leases if lease.status is LeaseStatus.ACTIVE and lease.expires_at <= at)
    return tuple(sorted(due, key=lambda lease: lease.expires_at))


def _lease(view: View, lease_id: str) -> Lease | None:
    for lease in view.state.leases:
        if lease.id == lease_id:
            return lease
    return None


# rule TickMovesTimeOn -----------------------------------------------------


def _tick_moves_time_on_guard(view: View, trigger: Tick) -> bool:
    return True


def _tick_moves_time_on(view: View, outcome: "Outcome", trigger: Tick) -> None:
    # let at = max(now, queue.latest)
    # ensures: queue.latest = at
    _ = view.now


# rule LeaseLapses ---------------------------------------------------------


def _lease_lapses_guard(view: View, trigger: LeaseExpiresAt) -> bool:
    lease = _lease(view, trigger.lease)
    # requires: lease.status = active
    return lease is not None and lease.status is LeaseStatus.ACTIVE


def _lease_lapses(view: View, outcome: "Outcome", trigger: LeaseExpiresAt) -> None:
    # let at = max(now, queue.latest)
    # ensures: LeaseLapsed(lease: lease, at: at)
    # ensures: queue.latest = at
    outcome.emit(LeaseLapsed(trigger.lease, view.now))


# The three expiry rules ---------------------------------------------------


def _lapsing(view: View, event: LeaseLapsed) -> tuple[Lease, Pocket] | None:
    """The shared head of the three expiry rules: the lease, due, and its leased pocket."""
    lease = _lease(view, event.lease)
    # requires: lease.status = active
    # requires: lease.expires_at <= at
    if lease is None or lease.status is not LeaseStatus.ACTIVE or not lease.expires_at <= event.at:
        return None
    # let pocket = lease.pocket
    (pocket,) = view.state.pockets_keyed(lease.pocket)
    # requires: pocket.status = leased
    return (lease, pocket) if pocket.status is PocketStatus.LEASED else None


def _at_threshold(view: View, pocket: Pocket) -> bool:
    """`pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries`."""
    return pocket.consecutive_expiries + 1 >= view.config.max_consecutive_expiries


def _expire(
    view: View,
    outcome: "Outcome",
    lease: Lease,
    pocket: Pocket,
    status: PocketStatus,
    position: int | None,
    *,
    at: Timestamp,
) -> None:
    """The writes every expiry rule shares, then the pocket's status and position."""
    # ensures: lease.status = expired
    # ensures: lease.ended_at = at
    # ensures: for record in pocket.held_records: Freed(lease: lease, record_key: record.key, ended_at: at)
    lease_end.end_lease(view, outcome, lease, LeaseStatus.EXPIRED, at)
    # ensures: pocket.consecutive_expiries = pocket.consecutive_expiries + 1
    # ensures: pocket.status = <status>
    # pocket.position is the calling rule's.
    expiries = pocket.consecutive_expiries + 1
    outcome.replace(replace(pocket, status=status, position=position, consecutive_expiries=expiries))


# rule LeaseExpiryParksPocket ----------------------------------------------


def _lease_expiry_parks_pocket_guard(view: View, event: LeaseLapsed) -> bool:
    found = _lapsing(view, event)
    # requires: pocket.consecutive_expiries + 1 >= config.max_consecutive_expiries
    return found is not None and _at_threshold(view, found[1])


def _lease_expiry_parks_pocket(view: View, outcome: "Outcome", event: LeaseLapsed) -> None:
    found = _lapsing(view, event)
    assert found is not None
    # ensures: pocket.position = null
    _expire(view, outcome, *found, PocketStatus.PARKED, position=None, at=event.at)


# rule LeaseExpiryKeepsPocketAtFront ---------------------------------------


def _lease_expiry_keeps_pocket_at_front_guard(view: View, event: LeaseLapsed) -> bool:
    found = _lapsing(view, event)
    # requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
    # requires: pocket.records.count > pocket.ending_records.count
    return (
        found is not None
        and not _at_threshold(view, found[1])
        and lease_end.a_record_outlasts_the_lease(view.state, found[1].key)
    )


def _lease_expiry_keeps_pocket_at_front(view: View, outcome: "Outcome", event: LeaseLapsed) -> None:
    found = _lapsing(view, event)
    assert found is not None
    # The pocket's position is untouched, so it keeps its place at the front.
    _expire(view, outcome, *found, PocketStatus.QUEUED, position=found[1].position, at=event.at)


# rule LeaseExpiryIdlesEmptyPocket -----------------------------------------


def _lease_expiry_idles_empty_pocket_guard(view: View, event: LeaseLapsed) -> bool:
    found = _lapsing(view, event)
    # requires: pocket.consecutive_expiries + 1 < config.max_consecutive_expiries
    # requires: pocket.records.count = pocket.ending_records.count
    return (
        found is not None
        and not _at_threshold(view, found[1])
        and lease_end.no_record_outlasts_the_lease(view.state, found[1].key)
    )


def _lease_expiry_idles_empty_pocket(view: View, outcome: "Outcome", event: LeaseLapsed) -> None:
    found = _lapsing(view, event)
    assert found is not None
    # ensures: pocket.position = null
    _expire(view, outcome, *found, PocketStatus.IDLE, position=None, at=event.at)


TICK = SPECIFICATION.register(
    Table(
        "Tick",
        (Rule("TickMovesTimeOn", _tick_moves_time_on_guard, _tick_moves_time_on),),
        NoGuardHolds.NOTHING,
    )
)

LEASE_EXPIRES_AT = SPECIFICATION.register(
    Table(
        "Lease.expires_at",
        (Rule("LeaseLapses", _lease_lapses_guard, _lease_lapses),),
        NoGuardHolds.NOTHING,
    )
)

LEASE_LAPSED = SPECIFICATION.register(
    Table(
        "LeaseLapsed",
        (
            Rule("LeaseExpiryParksPocket", _lease_expiry_parks_pocket_guard, _lease_expiry_parks_pocket),
            Rule(
                "LeaseExpiryKeepsPocketAtFront",
                _lease_expiry_keeps_pocket_at_front_guard,
                _lease_expiry_keeps_pocket_at_front,
            ),
            Rule(
                "LeaseExpiryIdlesEmptyPocket",
                _lease_expiry_idles_empty_pocket_guard,
                _lease_expiry_idles_empty_pocket,
            ),
        ),
        NoGuardHolds.NOTHING,
    )
)
