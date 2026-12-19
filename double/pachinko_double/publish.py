"""The specification's Publish section: the Publish and PocketTouched tables.

The rules that share the `Publish` trigger have disjoint guards. Each answers a
`PublishOutcome` (`created`, `new_key`, `superseded` or `stale`). Every Publish
rule requires `valid_rank(rank)` (`-2^63 <= rank <= 2^63 - 1`), then
`valid_record_name(pocket_key, record_key)` (decision 0030), and no rule covers
a rank equal to the stored rank, so any refused publish reaches the table's
answer when no guard holds: `RankOutOfRange` is checked first (`PublishRefusals`,
decisions 0025 and 0030), then `InvalidRecordName`, then `EqualRank` (spec note
N11). The stored rank is `record.rank` whatever the record's state: on a held
record it is the newest version's, not the held one's.

A higher rank onto a held record splits on what is deferred. With nothing
deferred, `DeferBehindHeldVersion` defers it behind the held version, at the
arrival position it allots then. With a version already deferred,
`Supersede`'s held branch sheds that version at once, and the newer one
inherits the arrival position. Neither sheds the held version, and both answer
`PublishOutcome.SUPERSEDED`.

`ReviveIdlePocket` answers `PocketTouched` on an idle pocket, queueing it at
a fresh position at the back, and `ReviveParkedPocket` answers it on a parked
one the same way, with its count reset; neither answers the publisher, so the
`PublishOutcome` stands. A stale publish and a refused publish emit no
`PocketTouched`, so a parked pocket stays parked with its count (S025, S092).
Nothing but a publish revives a parked pocket (spec note N36). A touched pocket
that is queued or leased is left as it is, which is the table's answer when no
guard holds.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .inspection import View
from .model import (
    Pocket,
    PocketStatus,
    PublishOutcome,
    Record,
    RecordStatus,
    ShedReason,
    SupersededRecord,
    TraceContext,
    valid_rank,
    valid_record_name,
)
from .refusals import EqualRank, InvalidRecordName, RankOutOfRange, Refusal
from .rules import SPECIFICATION, NoGuardHolds, Rule, Table

if TYPE_CHECKING:
    from .queue import Outcome


@dataclass(frozen=True)
class Publish:
    """The trigger `Publish(pocket_key, record_key, rank, payload)` with optional trace context."""

    pocket_key: str
    record_key: str
    rank: int
    payload: bytes
    trace_context: TraceContext | None = None


@dataclass(frozen=True)
class PocketTouched:
    """The event `PocketTouched(pocket_key)`."""

    pocket_key: str


def _pocket(view: View, pocket_key: str) -> Pocket | None:
    """`Pocket{key: pocket_key}`, or None when no such pocket exists."""
    found = view.state.pockets_keyed(pocket_key)
    return found[0] if found else None


# rule PublishIntoNewPocket ------------------------------------------------


def _publish_into_new_pocket_guard(view: View, trigger: Publish) -> bool:
    # requires: valid_rank(rank)
    # requires: valid_record_name(pocket_key, record_key)
    # requires: not exists Pocket{key: pocket_key}
    return (
        valid_rank(trigger.rank)
        and valid_record_name(trigger.pocket_key, trigger.record_key)
        and _pocket(view, trigger.pocket_key) is None
    )


def _publish_into_new_pocket(view: View, outcome: "Outcome", trigger: Publish) -> None:
    # let pocket_position = queue.next_position
    # let record_position = queue.next_position + 1
    # ensures: queue.next_position = record_position + 1
    pocket_position = outcome.allot_position()
    record_position = outcome.allot_position()
    # ensures: Pocket.created(key, status: queued, position: pocket_position, consecutive_expiries: 0)
    outcome.create(Pocket(trigger.pocket_key, PocketStatus.QUEUED, pocket_position, 0))
    # ensures: Record.created(pocket, key, rank, payload, position: record_position, status: queued)
    outcome.create(
        Record(
            pocket=trigger.pocket_key,
            key=trigger.record_key,
            rank=trigger.rank,
            payload=trigger.payload,
            position=record_position,
            status=RecordStatus.QUEUED,
            trace_context=trigger.trace_context,
            held_trace_context=None,
        )
    )
    # ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.created)
    outcome.answer(PublishOutcome.CREATED)


# rule PublishNewKey -------------------------------------------------------


def _publish_new_key_guard(view: View, trigger: Publish) -> bool:
    # requires: valid_rank(rank)
    # requires: valid_record_name(pocket_key, record_key)
    # let pocket = Pocket{key: pocket_key}
    # requires: exists pocket
    # requires: not exists Record{pocket: pocket, key: record_key}
    return (
        valid_rank(trigger.rank)
        and valid_record_name(trigger.pocket_key, trigger.record_key)
        and _pocket(view, trigger.pocket_key) is not None
        and view.state.record(trigger.pocket_key, trigger.record_key) is None
    )


def _publish_new_key(view: View, outcome: "Outcome", trigger: Publish) -> None:
    # let position = queue.next_position
    # ensures: queue.next_position = position + 1
    position = outcome.allot_position()
    # ensures: Record.created(pocket, key, rank, payload, position, status: queued)
    outcome.create(
        Record(
            pocket=trigger.pocket_key,
            key=trigger.record_key,
            rank=trigger.rank,
            payload=trigger.payload,
            position=position,
            status=RecordStatus.QUEUED,
            trace_context=trigger.trace_context,
            held_trace_context=None,
        )
    )
    # ensures: PocketTouched(pocket_key: pocket_key)
    outcome.emit(PocketTouched(trigger.pocket_key))
    # ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.new_key)
    outcome.answer(PublishOutcome.NEW_KEY)


# rule Supersede -----------------------------------------------------------


def _supersede_guard(view: View, trigger: Publish) -> bool:
    # requires: valid_rank(rank)
    # requires: valid_record_name(pocket_key, record_key)
    if not valid_rank(trigger.rank) or not valid_record_name(trigger.pocket_key, trigger.record_key):
        return False
    # let pocket = Pocket{key: pocket_key}
    # requires: exists pocket
    if _pocket(view, trigger.pocket_key) is None:
        return False
    # let record = Record{pocket: pocket, key: record_key}
    # requires: exists record
    record = view.state.record(trigger.pocket_key, trigger.record_key)
    if record is None:
        return False
    # requires: rank > record.rank
    # requires: record.status = queued or (record.status = held and record.deferred_position != null)
    return trigger.rank > record.rank and (
        record.status is RecordStatus.QUEUED
        or (record.status is RecordStatus.HELD and record.deferred_position is not None)
    )


def _supersede(view: View, outcome: "Outcome", trigger: Publish) -> None:
    record = view.state.record(trigger.pocket_key, trigger.record_key)
    assert record is not None
    # let old_rank = record.rank
    # let old_payload = record.payload
    # ensures: SupersededRecord.created(pocket, key, rank: old_rank, payload: old_payload,
    #     reason: superseded, shed_at: now, expires_at: now + config.superseded_ttl)
    outcome.create(
        SupersededRecord(
            pocket=trigger.pocket_key,
            key=trigger.record_key,
            rank=record.rank,
            payload=record.payload,
            reason=ShedReason.SUPERSEDED,
            shed_at=view.now,
            expires_at=view.now + view.config.superseded_ttl,
            trace_context=record.trace_context,
        )
    )
    # ensures: record.rank = rank
    # ensures: record.payload = payload
    outcome.replace(
        replace(
            record,
            rank=trigger.rank,
            payload=trigger.payload,
            trace_context=trigger.trace_context,
        )
    )
    # ensures: PocketTouched(pocket_key: pocket_key)
    outcome.emit(PocketTouched(trigger.pocket_key))
    # ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.superseded)
    outcome.answer(PublishOutcome.SUPERSEDED)


# rule DeferBehindHeldVersion ----------------------------------------------


def _defer_behind_held_version_guard(view: View, trigger: Publish) -> bool:
    # requires: valid_rank(rank)
    # requires: valid_record_name(pocket_key, record_key)
    if not valid_rank(trigger.rank) or not valid_record_name(trigger.pocket_key, trigger.record_key):
        return False
    # let pocket = Pocket{key: pocket_key}
    # requires: exists pocket
    if _pocket(view, trigger.pocket_key) is None:
        return False
    # let record = Record{pocket: pocket, key: record_key}
    # requires: exists record
    record = view.state.record(trigger.pocket_key, trigger.record_key)
    # requires: rank > record.rank
    # requires: record.status = held
    # requires: record.deferred_position = null
    return (
        record is not None
        and trigger.rank > record.rank
        and record.status is RecordStatus.HELD
        and record.deferred_position is None
    )


def _defer_behind_held_version(view: View, outcome: "Outcome", trigger: Publish) -> None:
    record = view.state.record(trigger.pocket_key, trigger.record_key)
    assert record is not None
    # let position = queue.next_position
    # ensures: queue.next_position = position + 1
    position = outcome.allot_position()
    # ensures: record.rank = rank
    # ensures: record.payload = payload
    # ensures: record.deferred_position = position
    # The held version, held_rank, held_payload and held_trace_context, and its mark do not change.
    outcome.replace(
        replace(
            record,
            rank=trigger.rank,
            payload=trigger.payload,
            trace_context=trigger.trace_context,
            deferred_position=position,
        )
    )
    # ensures: PocketTouched(pocket_key: pocket_key)
    outcome.emit(PocketTouched(trigger.pocket_key))
    # ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.superseded)
    outcome.answer(PublishOutcome.SUPERSEDED)


# rule DropStalePublish ----------------------------------------------------


def _drop_stale_publish_guard(view: View, trigger: Publish) -> bool:
    # requires: valid_rank(rank)
    # requires: valid_record_name(pocket_key, record_key)
    if not valid_rank(trigger.rank) or not valid_record_name(trigger.pocket_key, trigger.record_key):
        return False
    # let pocket = Pocket{key: pocket_key}
    # requires: exists pocket
    if _pocket(view, trigger.pocket_key) is None:
        return False
    # let record = Record{pocket: pocket, key: record_key}
    # requires: exists record
    record = view.state.record(trigger.pocket_key, trigger.record_key)
    # requires: rank < record.rank
    return record is not None and trigger.rank < record.rank


def _drop_stale_publish(view: View, outcome: "Outcome", trigger: Publish) -> None:
    # ensures: SupersededRecord.created(pocket, key, rank, payload, reason: stale,
    #     shed_at: now, expires_at: now + config.superseded_ttl)
    # The record is left as it is, and no PocketTouched is emitted.
    outcome.create(
        SupersededRecord(
            pocket=trigger.pocket_key,
            key=trigger.record_key,
            rank=trigger.rank,
            payload=trigger.payload,
            reason=ShedReason.STALE,
            shed_at=view.now,
            expires_at=view.now + view.config.superseded_ttl,
            trace_context=trigger.trace_context,
        )
    )
    # ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.stale)
    outcome.answer(PublishOutcome.STALE)


# rule ReviveIdlePocket ----------------------------------------------------


def _revive_idle_pocket_guard(view: View, event: PocketTouched) -> bool:
    # let pocket = Pocket{key: pocket_key}
    # requires: exists pocket
    # requires: pocket.status = idle
    pocket = _pocket(view, event.pocket_key)
    return pocket is not None and pocket.status is PocketStatus.IDLE


def _revive_idle_pocket(view: View, outcome: "Outcome", event: PocketTouched) -> None:
    pocket = _pocket(view, event.pocket_key)
    assert pocket is not None
    # let position = queue.next_position
    # ensures: queue.next_position = position + 1
    position = outcome.allot_position()
    # ensures: pocket.status = queued
    # ensures: pocket.position = position
    # ensures: pocket.consecutive_expiries = 0
    outcome.replace(replace(pocket, status=PocketStatus.QUEUED, position=position, consecutive_expiries=0))


# rule ReviveParkedPocket --------------------------------------------------


def _revive_parked_pocket_guard(view: View, event: PocketTouched) -> bool:
    # let pocket = Pocket{key: pocket_key}
    # requires: exists pocket
    # requires: pocket.status = parked
    pocket = _pocket(view, event.pocket_key)
    return pocket is not None and pocket.status is PocketStatus.PARKED


def _revive_parked_pocket(view: View, outcome: "Outcome", event: PocketTouched) -> None:
    pocket = _pocket(view, event.pocket_key)
    assert pocket is not None
    # let position = queue.next_position
    # ensures: queue.next_position = position + 1
    position = outcome.allot_position()
    # ensures: pocket.status = queued
    # ensures: pocket.position = position
    # ensures: pocket.consecutive_expiries = 0
    outcome.replace(replace(pocket, status=PocketStatus.QUEUED, position=position, consecutive_expiries=0))


def _publish_refusal(view: View, trigger: Publish) -> Refusal:
    """`RankOutOfRange`, then `InvalidRecordName`, then `EqualRank` (`PublishRefusals`, decisions 0025 and 0030; N11)."""
    if not valid_rank(trigger.rank):
        return RankOutOfRange(trigger.pocket_key, trigger.record_key, trigger.rank)
    if not valid_record_name(trigger.pocket_key, trigger.record_key):
        return InvalidRecordName(trigger.pocket_key, trigger.record_key)
    return EqualRank(trigger.pocket_key, trigger.record_key, trigger.rank)


PUBLISH = SPECIFICATION.register(
    Table(
        "Publish",
        (
            Rule("PublishIntoNewPocket", _publish_into_new_pocket_guard, _publish_into_new_pocket),
            Rule("PublishNewKey", _publish_new_key_guard, _publish_new_key),
            Rule("Supersede", _supersede_guard, _supersede),
            Rule("DeferBehindHeldVersion", _defer_behind_held_version_guard, _defer_behind_held_version),
            Rule("DropStalePublish", _drop_stale_publish_guard, _drop_stale_publish),
        ),
        NoGuardHolds.REFUSAL,
        _publish_refusal,
    )
)

POCKET_TOUCHED = SPECIFICATION.register(
    Table(
        "PocketTouched",
        (
            Rule("ReviveIdlePocket", _revive_idle_pocket_guard, _revive_idle_pocket),
            Rule("ReviveParkedPocket", _revive_parked_pocket_guard, _revive_parked_pocket),
        ),
        NoGuardHolds.NOTHING,
    )
)
