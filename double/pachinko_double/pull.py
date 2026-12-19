"""The specification's Pull section: the Pull and Handed tables.

A pull is one outcome. Its rule computes the batch from the state before the
pull, emits `Handed` for each record of the batch, and answers `Batch` (or
`NoPocketAvailable`, or `NothingClaimed`) through `Outcome.answer`. `HoldRecord`
answers each `Handed` and moves that record to held. The checker runs once,
after every `Handed` has been answered (queue.py).

The batch is `oldest(pocket.queued_records, r => r.position,
min(limit, config.max_pull_batch))`: the queued records with the smallest
position, in that order, all of them when the size exceeds their count and
none when it is not positive. Only `PullWithinLease` reaches `oldest` with a
limit below 1; a consumer with no active lease and `limit < 1` is answered
`NothingClaimed` by `PullClaimsNothing` and claims no pocket.

The four Pull rules have disjoint guards. In a state that holds the
invariants one of them always holds, so the Pull table's refusal,
`PullRefused`, is unreachable through `Queue` (spec note N14). `Handed` with
no guard holding is a defect.

A lease id is drawn only by `PullClaimsFrontPocket`'s effect, which runs only
once its guard holds, so a refused pull, a pull within a lease, a pull that
finds no pocket and a pull that claims nothing draw none (spec note N15).
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .inspection import View
from .model import Lease, LeaseStatus, Mark, Pocket, PocketStatus, Record, RecordStatus, Timestamp
from .refusals import PullRefused
from .rules import SPECIFICATION, NoGuardHolds, Rule, Table

if TYPE_CHECKING:
    from .queue import Outcome


@dataclass(frozen=True)
class Pull:
    """The trigger `Pull(consumer, limit)`; `consumer` is the consumer id the caller sent."""

    consumer: str
    limit: int


@dataclass(frozen=True)
class Handed:
    """The event `Handed(pocket, record_key)`; `pocket` is the pocket's key."""

    pocket: str
    record_key: str


@dataclass(frozen=True)
class Batch:
    """What a pull hands back: `Batch(consumer, lease, pocket, expires_at, records)`.

    `consumer` is the consumer's id, `lease` the lease's id (spec note N05),
    `pocket` the pocket's key, `expires_at` the lease's expiry as the pull left
    it, and `records` the batch's records, oldest first, as they stood before
    the pull: the records `HoldRecord` then moves to held. Their key, rank and
    payload are what the consumer was handed; their status is the one they had
    before the pull (spec note N13).
    """

    consumer: str
    lease: int
    pocket: str
    expires_at: Timestamp
    records: tuple[Record, ...]


@dataclass(frozen=True)
class NoPocketAvailable:
    """The answer `NoPocketAvailable(consumer)`: an answer, not a refusal."""

    consumer: str


@dataclass(frozen=True)
class NothingClaimed:
    """The answer `NothingClaimed(consumer)`: an answer, not a refusal."""

    consumer: str


def oldest(records: Iterable[Record], n: int) -> tuple[Record, ...]:
    """`oldest(records, r => r.position, n)`: the n with the smallest position, in order."""
    if n <= 0:
        return ()
    return tuple(sorted(records, key=lambda record: record.position)[:n])


def _queued_pockets(view: View) -> tuple[Pocket, ...]:
    """`Pockets where status = queued`."""
    return tuple(pocket for pocket in view.state.pockets if pocket.status is PocketStatus.QUEUED)


def _has_active_lease(view: View, consumer: str) -> bool:
    """`exists Lease{consumer: consumer, status: active}`."""
    return bool(view.state.active_leases_by_consumer.get(consumer, ()))


def _batch(view: View, pocket: Pocket, limit: int) -> tuple[Record, ...]:
    """`oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))`."""
    return oldest(view.state.queued_by_pocket[pocket.key], min(limit, view.config.max_pull_batch))


def _hand(outcome: "Outcome", pocket: Pocket, records: tuple[Record, ...]) -> None:
    # ensures: for record in batch: Handed(pocket: pocket, record_key: record.key)
    for record in records:
        outcome.emit(Handed(pocket.key, record.key))


# rule PullWithinLease -----------------------------------------------------


def _lease_and_pocket(view: View, consumer: str) -> tuple[Lease, Pocket] | None:
    # let lease = Lease{consumer: consumer, status: active}
    # requires: exists lease
    # let pocket = lease.pocket
    leases = view.state.active_leases_by_consumer.get(consumer, ())
    if not leases:
        return None
    lease = leases[0]
    (pocket,) = view.state.pockets_keyed(lease.pocket)
    return lease, pocket


def _pull_within_lease_guard(view: View, trigger: Pull) -> bool:
    found = _lease_and_pocket(view, trigger.consumer)
    # requires: pocket.status = leased
    return found is not None and found[1].status is PocketStatus.LEASED


def _pull_within_lease(view: View, outcome: "Outcome", trigger: Pull) -> None:
    found = _lease_and_pocket(view, trigger.consumer)
    assert found is not None
    lease, pocket = found
    # let at = max(now, queue.latest)
    # let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
    records = _batch(view, pocket, trigger.limit)
    # ensures: lease.expires_at = at + config.lease_ttl
    # ensures: queue.latest = at
    expires_at = view.now + view.config.lease_ttl
    outcome.replace(replace(lease, expires_at=expires_at))
    _hand(outcome, pocket, records)
    # ensures: Batch(consumer: consumer, lease: lease, pocket: pocket,
    #     expires_at: at + config.lease_ttl, records: batch)
    outcome.answer(Batch(trigger.consumer, lease.id, pocket.key, expires_at, records))


# rule PullClaimsFrontPocket -----------------------------------------------


def _position(pocket: Pocket) -> int:
    """A queued pocket's position, which the entity's shape says it has."""
    assert pocket.position is not None
    return pocket.position


def _front_pocket(view: View) -> Pocket | None:
    # let free = Pockets where status = queued
    # let pocket = min_by(free, p => p.position)
    free = _queued_pockets(view)
    return min(free, key=_position) if free else None


def _pull_claims_front_pocket_guard(view: View, trigger: Pull) -> bool:
    # requires: not exists Lease{consumer: consumer, status: active}
    if _has_active_lease(view, trigger.consumer):
        return False
    # requires: limit >= 1
    if trigger.limit < 1:
        return False
    # requires: free.count > 0
    pocket = _front_pocket(view)
    # requires: pocket.status = queued
    return pocket is not None and pocket.status is PocketStatus.QUEUED


def _pull_claims_front_pocket(view: View, outcome: "Outcome", trigger: Pull) -> None:
    pocket = _front_pocket(view)
    assert pocket is not None
    # let at = max(now, queue.latest)
    # let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
    records = _batch(view, pocket, trigger.limit)
    # let lease_id = new_lease_id(at, queue.last_lease_id)
    # requires: lease_id > queue.last_lease_id
    # ensures: queue.last_lease_id = lease_id
    # ensures: queue.latest = at
    # ensures: Lease.created(id: lease_id, pocket: pocket, consumer: consumer,
    #     status: active, granted_at: at, expires_at: at + config.lease_ttl)
    # Only PullClaimsFrontPocket draws a lease id (spec note N15).
    at = view.now
    lease_id = outcome.draw_lease_id(at)
    expires_at = at + view.config.lease_ttl
    lease = Lease(
        id=lease_id,
        pocket=pocket.key,
        consumer=trigger.consumer,
        status=LeaseStatus.ACTIVE,
        granted_at=at,
        expires_at=expires_at,
    )
    outcome.create(lease)
    # ensures: pocket.status = leased
    outcome.replace(replace(pocket, status=PocketStatus.LEASED))
    _hand(outcome, pocket, records)
    # ensures: Batch(consumer, lease: Lease{id: lease_id}, pocket, expires_at: at + config.lease_ttl, records: batch)
    outcome.answer(Batch(trigger.consumer, lease.id, pocket.key, expires_at, records))


# rule HoldRecord ----------------------------------------------------------


def _hold_record_guard(view: View, event: Handed) -> bool:
    # let record = Record{pocket: pocket, key: record_key}
    # requires: exists record
    # requires: record.status = queued
    record = view.state.record(event.pocket, event.record_key)
    return record is not None and record.status is RecordStatus.QUEUED


def _hold_record(view: View, outcome: "Outcome", event: Handed) -> None:
    record = view.state.record(event.pocket, event.record_key)
    assert record is not None
    # ensures: record.status = held
    # ensures: record.held_rank = record.rank
    # ensures: record.held_payload = record.payload
    # ensures: record.mark = unsettled
    # ensures: record.nacked_at = null
    # ensures: record.deferred_position = null
    outcome.replace(
        replace(
            record,
            status=RecordStatus.HELD,
            held_rank=record.rank,
            held_payload=record.payload,
            held_trace_context=record.trace_context,
            mark=Mark.UNSETTLED,
            nacked_at=None,
            deferred_position=None,
        )
    )


# rule PullFindsNoPocket ---------------------------------------------------


def _pull_finds_no_pocket_guard(view: View, trigger: Pull) -> bool:
    # requires: not exists Lease{consumer: consumer, status: active}
    # requires: limit >= 1
    # let free = Pockets where status = queued
    # requires: free.count = 0
    return (
        not _has_active_lease(view, trigger.consumer)
        and trigger.limit >= 1
        and not _queued_pockets(view)
    )


def _pull_finds_no_pocket(view: View, outcome: "Outcome", trigger: Pull) -> None:
    # ensures: NoPocketAvailable(consumer: consumer)
    outcome.answer(NoPocketAvailable(trigger.consumer))


# rule PullClaimsNothing ---------------------------------------------------


def _pull_claims_nothing_guard(view: View, trigger: Pull) -> bool:
    # requires: not exists Lease{consumer: consumer, status: active}
    # requires: limit < 1
    return not _has_active_lease(view, trigger.consumer) and trigger.limit < 1


def _pull_claims_nothing(view: View, outcome: "Outcome", trigger: Pull) -> None:
    # ensures: NothingClaimed(consumer: consumer)
    outcome.answer(NothingClaimed(trigger.consumer))


PULL = SPECIFICATION.register(
    Table(
        "Pull",
        (
            Rule("PullWithinLease", _pull_within_lease_guard, _pull_within_lease),
            Rule("PullClaimsFrontPocket", _pull_claims_front_pocket_guard, _pull_claims_front_pocket),
            Rule("PullFindsNoPocket", _pull_finds_no_pocket_guard, _pull_finds_no_pocket),
            Rule("PullClaimsNothing", _pull_claims_nothing_guard, _pull_claims_nothing),
        ),
        NoGuardHolds.REFUSAL,
        lambda view, trigger: PullRefused(trigger.consumer),
    )
)

HANDED = SPECIFICATION.register(
    Table("Handed", (Rule("HoldRecord", _hold_record_guard, _hold_record),), NoGuardHolds.DEFECT)
)
