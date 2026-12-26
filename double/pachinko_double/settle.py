"""The specification's Ack and nack, and Renew and release, sections: the
actions a consumer takes on its lease.

Each action names its lease by id (spec note N05), and each table's rows
look the lease up (`let lease = Lease{id: lease_id}`) and require
`exists lease`, `lease.status = active` and `lease.consumer = consumer`.
When no row holds, the action is refused in `LeaseActionRefusals` order
(decision 0025; spec notes N20 and N21): `LeaseNotActive` when no active
lease has the id (whether ended or never issued), then `LeaseNotYours`
when another consumer holds it, and for a mark `RecordNotHeld` then
`MarkConflict`. An action naming an ended lease is refused even when the
same consumer holds the same pocket again under a new lease (S068): leases
are compared by id.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from . import lease_end
from .inspection import View
from .model import Lease, LeaseStatus, Mark, Pocket, PocketFate, PocketStatus, Record, RecordStatus, Timestamp
from .refusals import LeaseNotActive, LeaseNotYours, MarkConflict, RecordNotHeld, Refusal, ReleaseRefused
from .rules import SPECIFICATION, NoGuardHolds, RefusalFor, Rule, Table

if TYPE_CHECKING:
    from .queue import Outcome


@dataclass(frozen=True)
class Ack:
    """The trigger `Ack(queue, consumer, lease_id, pocket_key, record_key)`."""

    consumer: str
    lease: int
    pocket_key: str
    record_key: str


@dataclass(frozen=True)
class Nack:
    """The trigger `Nack(queue, consumer, lease_id, pocket_key, record_key)`."""

    consumer: str
    lease: int
    pocket_key: str
    record_key: str


type Marking = Ack | Nack


@dataclass(frozen=True)
class Renew:
    """The trigger `Renew(queue, consumer, lease_id)`: the consumer id the caller sent and a lease id."""

    consumer: str
    lease: int


@dataclass(frozen=True)
class Release:
    """The trigger `Release(queue, consumer, lease_id)`: the consumer id the caller sent and a lease id."""

    consumer: str
    lease: int


def _lease(view: View, lease_id: int) -> Lease | None:
    """The lease with this id, or None when no lease has it."""
    for lease in view.state.leases:
        if lease.id == lease_id:
            return lease
    return None


def _acting_lease(view: View, consumer: str, lease_id: int) -> Lease | None:
    """The lease an action names, when it exists, is active and is the consumer's."""
    # let lease = Lease{id: lease_id}
    lease = _lease(view, lease_id)
    # requires: exists lease
    # requires: lease.status = active
    # requires: lease.consumer = consumer
    if lease is None or lease.status is not LeaseStatus.ACTIVE or lease.consumer != consumer:
        return None
    return lease


def _lease_refusal(action: str, view: View, consumer: str, lease_id: int) -> Refusal | None:
    """The lease refusal in `LeaseActionRefusals` order, or None when the lease passes.

    `LeaseNotActive` covers an id never issued and an ended lease alike;
    nothing here distinguishes them. `LeaseNotYours` follows only when an
    active lease with the id is held by another consumer.
    """
    lease = _lease(view, lease_id)
    if lease is None or lease.status is not LeaseStatus.ACTIVE:
        return LeaseNotActive(action, consumer, lease_id)
    if lease.consumer != consumer:
        return LeaseNotYours(action, consumer, lease_id)
    return None


def _held_record(view: View, trigger: Marking) -> tuple[Lease, Pocket, Record] | None:
    """The lease, its pocket and the held record a mark names, or None.

    The shared head of the four mark rules: the lease exists, is active and is
    the consumer's, `lease.pocket.key = pocket_key`, and
    `Record{pocket: lease.pocket, key: record_key}` exists and is held.
    """
    lease = _acting_lease(view, trigger.consumer, trigger.lease)
    if lease is None:
        return None
    # let pocket = lease.pocket
    (pocket,) = view.state.pockets_keyed(lease.pocket)
    # requires: pocket.key = pocket_key
    if pocket.key != trigger.pocket_key:
        return None
    # let record = Record{pocket: pocket, key: record_key}
    # requires: exists record
    # requires: record.status = held
    record = view.state.record(pocket.key, trigger.record_key)
    if record is None or record.status is not RecordStatus.HELD:
        return None
    return lease, pocket, record


def _marked(view: View, trigger: Marking, mark: Mark) -> tuple[Lease, Pocket, Record] | None:
    """`_held_record`, when the record's mark is `mark`."""
    found = _held_record(view, trigger)
    # requires: record.mark = <mark>
    return found if found is not None and found[2].mark is mark else None


def _mark_refusal(action: str) -> RefusalFor:
    """The refusal of an Ack or a Nack no row answers, in `LeaseActionRefusals` order.

    `LeaseNotActive` first, then `LeaseNotYours`, then `RecordNotHeld`, then
    `MarkConflict` (decisions 0025 and 0030; spec notes N20 and N21). The lease
    is checked before the record (S070), and `MarkConflict` carries only what
    the caller sent.
    """

    def refusal(view: View, trigger: Marking) -> Refusal:
        lease_refusal = _lease_refusal(action, view, trigger.consumer, trigger.lease)
        if lease_refusal is not None:
            return lease_refusal
        if _held_record(view, trigger) is None:
            return RecordNotHeld(action, trigger.consumer, trigger.lease, trigger.pocket_key, trigger.record_key)
        # The record is held under the caller's own active lease, so its mark
        # is the other one: the first mark stands, and no rule covers changing it.
        return MarkConflict(action, trigger.consumer, trigger.lease, trigger.pocket_key, trigger.record_key)

    return refusal


def _extend(view: View, outcome: "Outcome", lease: Lease) -> Timestamp:
    # ensures: lease.expires_at = now + config.lease_ttl
    expires_at = view.now + view.config.lease_ttl
    outcome.replace(replace(lease, expires_at=expires_at))
    return expires_at


# rule AckMarksRecord ------------------------------------------------------


def _ack_marks_record_guard(view: View, trigger: Ack) -> bool:
    return _marked(view, trigger, Mark.UNSETTLED) is not None


def _ack_marks_record(view: View, outcome: "Outcome", trigger: Ack) -> None:
    found = _marked(view, trigger, Mark.UNSETTLED)
    assert found is not None
    lease, pocket, record = found
    expires_at = _extend(view, outcome, lease)
    # ensures: pocket.consecutive_expiries = 0
    outcome.replace(replace(pocket, consecutive_expiries=0))
    # ensures: record.mark = acked
    outcome.replace(replace(record, mark=Mark.ACKED))
    # ensures: Marked(consumer, lease, record_key, expires_at)
    outcome.answer(expires_at)


# rule AckRepeats ----------------------------------------------------------


def _ack_repeats_guard(view: View, trigger: Ack) -> bool:
    return _marked(view, trigger, Mark.ACKED) is not None


def _ack_repeats(view: View, outcome: "Outcome", trigger: Ack) -> None:
    found = _marked(view, trigger, Mark.ACKED)
    assert found is not None
    # The first mark stands: the repeat changes nothing but the lease's expiry.
    # ensures: Marked(consumer, lease, record_key, expires_at)
    outcome.answer(_extend(view, outcome, found[0]))


# rule NackMarksRecord -----------------------------------------------------


def _nack_marks_record_guard(view: View, trigger: Nack) -> bool:
    return _marked(view, trigger, Mark.UNSETTLED) is not None


def _nack_marks_record(view: View, outcome: "Outcome", trigger: Nack) -> None:
    found = _marked(view, trigger, Mark.UNSETTLED)
    assert found is not None
    lease, pocket, record = found
    expires_at = _extend(view, outcome, lease)
    # ensures: pocket.consecutive_expiries = 0
    outcome.replace(replace(pocket, consecutive_expiries=0))
    # ensures: record.mark = nacked
    # ensures: record.nacked_at = now
    outcome.replace(replace(record, mark=Mark.NACKED, nacked_at=view.now))
    # ensures: Marked(consumer, lease, record_key, expires_at)
    outcome.answer(expires_at)


# rule NackRepeats ---------------------------------------------------------


def _nack_repeats_guard(view: View, trigger: Nack) -> bool:
    return _marked(view, trigger, Mark.NACKED) is not None


def _nack_repeats(view: View, outcome: "Outcome", trigger: Nack) -> None:
    found = _marked(view, trigger, Mark.NACKED)
    assert found is not None
    # The first mark stands, its nacked_at with it (S086): only the expiry moves.
    # ensures: Marked(consumer, lease, record_key, expires_at)
    outcome.answer(_extend(view, outcome, found[0]))


# The release rules ---------------------------------------------------------


def _releasing(view: View, trigger: Release) -> tuple[Lease, Pocket] | None:
    """The shared head of the two release rules: the lease and its leased pocket."""
    lease = _acting_lease(view, trigger.consumer, trigger.lease)
    if lease is None:
        return None
    # let pocket = lease.pocket
    (pocket,) = view.state.pockets_keyed(lease.pocket)
    # requires: pocket.status = leased
    return (lease, pocket) if pocket.status is PocketStatus.LEASED else None


def _release_refusal(view: View, trigger: Release) -> Refusal:
    """`LeaseNotActive` then `LeaseNotYours` (`LeaseActionRefusals`, decision 0025).

    Otherwise the pocket is not leased, which no state that holds the
    invariants allows (`UnleasedHasNoActiveLease`), so `Queue` never raises
    `ReleaseRefused` (spec note N26).
    """
    lease_refusal = _lease_refusal("Release", view, trigger.consumer, trigger.lease)
    if lease_refusal is not None:
        return lease_refusal
    return ReleaseRefused(trigger.consumer, trigger.lease)


# rule ReleaseRequeuesPocket -----------------------------------------------


def _release_requeues_pocket_guard(view: View, trigger: Release) -> bool:
    found = _releasing(view, trigger)
    # requires: pocket.records.count > pocket.ending_records.count
    return found is not None and lease_end.a_record_outlasts_the_lease(view.state, found[1].key)


def _release_requeues_pocket(view: View, outcome: "Outcome", trigger: Release) -> None:
    found = _releasing(view, trigger)
    assert found is not None
    lease, pocket = found
    # let position = queue.next_position
    # ensures: queue.next_position = position + 1
    position = outcome.allot_position()
    lease_end.end_lease(view, outcome, lease, LeaseStatus.RELEASED, view.now)
    # ensures: pocket.status = queued
    # ensures: pocket.position = position
    # ensures: pocket.consecutive_expiries = 0
    outcome.replace(replace(pocket, status=PocketStatus.QUEUED, position=position, consecutive_expiries=0))
    # ensures: Released(consumer, lease, pocket: PocketFate.queued)
    outcome.answer((PocketFate.QUEUED, lease.id))


# rule ReleaseIdlesEmptyPocket ---------------------------------------------


def _release_idles_empty_pocket_guard(view: View, trigger: Release) -> bool:
    found = _releasing(view, trigger)
    # requires: pocket.records.count = pocket.ending_records.count
    return found is not None and lease_end.no_record_outlasts_the_lease(view.state, found[1].key)


def _release_idles_empty_pocket(view: View, outcome: "Outcome", trigger: Release) -> None:
    found = _releasing(view, trigger)
    assert found is not None
    lease, pocket = found
    lease_end.end_lease(view, outcome, lease, LeaseStatus.RELEASED, view.now)
    # ensures: pocket.status = idle
    # ensures: pocket.position = null
    # ensures: pocket.consecutive_expiries = 0
    outcome.replace(replace(pocket, status=PocketStatus.IDLE, position=None, consecutive_expiries=0))
    # ensures: Released(consumer, lease, pocket: PocketFate.idle)
    outcome.answer((PocketFate.IDLE, lease.id))


# rule Renew ---------------------------------------------------------------


def _renew_guard(view: View, trigger: Renew) -> bool:
    # let lease = Lease{id: lease_id}
    lease = _lease(view, trigger.lease)
    # requires: exists lease
    # requires: lease.status = active
    # requires: lease.consumer = consumer
    return lease is not None and lease.status is LeaseStatus.ACTIVE and lease.consumer == trigger.consumer


def _renew(view: View, outcome: "Outcome", trigger: Renew) -> None:
    lease = _lease(view, trigger.lease)
    assert lease is not None
    # ensures: lease.expires_at = now + config.lease_ttl
    # ensures: Renewed(consumer, lease, expires_at)
    outcome.answer(_extend(view, outcome, lease))


def _renew_refusal(view: View, trigger: Renew) -> Refusal:
    """`LeaseNotActive` then `LeaseNotYours` (`LeaseActionRefusals`, decision 0025)."""
    lease_refusal = _lease_refusal("Renew", view, trigger.consumer, trigger.lease)
    assert lease_refusal is not None
    return lease_refusal


ACK = SPECIFICATION.register(
    Table(
        "Ack",
        (
            Rule("AckMarksRecord", _ack_marks_record_guard, _ack_marks_record),
            Rule("AckRepeats", _ack_repeats_guard, _ack_repeats),
        ),
        NoGuardHolds.REFUSAL,
        _mark_refusal("Ack"),
    )
)

RENEW = SPECIFICATION.register(
    Table(
        "Renew",
        (Rule("Renew", _renew_guard, _renew),),
        NoGuardHolds.REFUSAL,
        _renew_refusal,
    )
)

NACK = SPECIFICATION.register(
    Table(
        "Nack",
        (
            Rule("NackMarksRecord", _nack_marks_record_guard, _nack_marks_record),
            Rule("NackRepeats", _nack_repeats_guard, _nack_repeats),
        ),
        NoGuardHolds.REFUSAL,
        _mark_refusal("Nack"),
    )
)

RELEASE = SPECIFICATION.register(
    Table(
        "Release",
        (
            Rule("ReleaseRequeuesPocket", _release_requeues_pocket_guard, _release_requeues_pocket),
            Rule("ReleaseIdlesEmptyPocket", _release_idles_empty_pocket_guard, _release_idles_empty_pocket),
        ),
        NoGuardHolds.REFUSAL,
        _release_refusal,
    )
)
