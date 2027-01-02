"""The pocket."""

from dataclasses import dataclass
from typing import NoReturn

from libpachinko._native import _NativePocket
from libpachinko._types import (
    HeldView,
    HoldEnded,
    Mark,
    Outcome,
    Place,
    PocketFate,
    PocketPublished,
    RankMemory,
    Shed,
    ShedReason,
)


@dataclass(frozen=True)
class PocketCreated[T]:
    """The answer to an accepted create."""

    pocket: Pocket[T]
    used: int
    """How many numbers were used, starting with the one offered. It is 2: the pocket takes the
    first and its record the second."""


class Pocket[T]:
    """One pocket: a key, a place in line, and records with payloads of type `T`.

    It is queued, held, idle or parked. It has a position while it is queued or held.

    The caller keeps the count: each number it gives comes from one counter, and is above every
    number used before. It may offer one again that was not used. A pocket cannot check this.

    `Pocket.create` is the only way to make one, and it cannot be copied. `len(pocket)` counts the
    keys that have a record, held ones included, so `if pocket:` asks whether there is any record.

    An exception such as `RecursionError` can interrupt a call and take its answer. The call has
    then happened as a whole or not at all, and the properties show the pocket as it is. Go on from
    `next_number` + 2 after a create or a publish, and from `position` + 1 after a move.
    """

    _native: _NativePocket[T]

    def __init__(self) -> NoReturn:
        raise TypeError("use Pocket.create to make a pocket")

    @staticmethod
    def create[U](
        key: str,
        *,
        next_number: int,
        record_key: str,
        rank: int,
        payload: U,
        rank_memory: RankMemory | None = None,
    ) -> PocketCreated[U]:
        """Create a pocket at `next_number`, with a first record at the number after it.

        `rank_memory` says which ranks the pocket remembers of the keys that leave it, and `None`
        stands for `RankMemory.EVERY_KEY`.

        Raises, in this order: `UnicodeEncodeError` if `key` or `record_key` has a lone surrogate,
        `RankOutOfRange`, and `NumberOutOfRange`, also if `next_number` is `2**63 - 1`.
        """
        if rank_memory is not None and type(rank_memory) is not RankMemory:
            raise TypeError("rank_memory must be a RankMemory or None")
        memory = None if rank_memory is None else rank_memory.value
        native, used = _NativePocket.create(key, next_number, (record_key, rank, payload), memory)
        pocket: Pocket[U] = Pocket.__new__(Pocket)
        pocket._native = native
        return PocketCreated(pocket, used)

    def publish(
        self, record_key: str, *, rank: int, next_number: int, payload: T
    ) -> PocketPublished[T]:
        """Publish a version of a record, which also revives an idle or a parked pocket.

        The version replaces the newest one of the record if its rank is higher, and is shed as
        stale if it is lower. Behind a held version it waits. If the key has no record, its rank is
        compared with the one at which the key last left.

        The record takes `next_number` if it is new, or if this is the first version to wait behind
        a held one. A pocket out of line takes the number after that, or `next_number` if the record
        took none. A stale version revives nothing, and a pocket in line keeps its position.

        Raises, in this order: `UnicodeEncodeError` if `record_key` has a lone surrogate,
        `RankOutOfRange`, `NumberOutOfRange`, also if `next_number` is `2**63 - 1` and the pocket is
        idle or parked, and `EqualRank`.
        """
        outcome, shed, revived, used = self._native.publish(
            (record_key, rank, payload), next_number
        )
        return PocketPublished(Outcome(outcome), _shed(shed) if shed else None, revived, used)

    def pull(self, limit: int) -> list[HeldView[T]]:
        """Hand out up to `limit` more queued records, oldest first.

        The first record handed out opens the hold. A limit below 1 hands out none. Raises
        `PocketNotClaimable` if the pocket is idle or parked, whatever the limit.
        """
        return [_held_view(row) for row in self._native.pull(limit)]

    def ack(self, record_key: str) -> None:
        """Ack a held record: the end of the hold consumes its held version.

        A repeated ack changes nothing. Raises, in this order: `NotHeld` if no hold is open,
        `RecordNotHeld`, and `MarkConflict` if the record is nacked.
        """
        self._native.ack(record_key)

    def nack(self, record_key: str, *, note: object = None) -> None:
        """Nack a held record: the end of the hold sheds its held version, with `note`.

        A repeated nack changes nothing, so the first note stands, and so does the lack of one.
        Raises, in this order: `NotHeld` if no hold is open, `RecordNotHeld`, and `MarkConflict` if
        the record is acked.
        """
        self._native.nack(record_key, note)

    def end_hold(self, place: Place, *, position: int | None = None) -> HoldEnded[T]:
        """End the hold and place the pocket. `position` comes with `Place.MOVE`, and only with it.

        An acked version is consumed and a nacked one is shed. An unmarked one is queued again where
        it was, unless a newer version waits behind it: then it is shed. Every version that waited
        is queued.

        A pocket with no records left is idle, and does not use `position`. `Place.PARK` parks it
        either way.

        Raises, in this order: `TypeError` if `position` is missing or does not belong,
        `NumberOutOfRange`, and `NotHeld` if no hold is open.
        """
        if type(place) is not Place:
            raise TypeError("place must be a Place")
        fate, shed = self._native.end_hold(place.value, position)
        return HoldEnded(PocketFate(fate), tuple(_shed(row) for row in shed))

    @property
    def key(self) -> str:
        """The key of the pocket."""
        return self._native.key

    @property
    def position(self) -> int | None:
        """The pocket's place in line, smallest first, or `None` if it is idle or parked."""
        return self._native.position

    @property
    def parked(self) -> bool:
        """Whether the pocket is parked."""
        return self._native.parked

    @property
    def is_queued(self) -> bool:
        """Whether the pocket stands in line with no open hold."""
        return self._native.is_queued

    @property
    def is_held(self) -> bool:
        """Whether the pocket has an open hold."""
        return self._native.is_held

    @property
    def is_idle(self) -> bool:
        """Whether the pocket has no records and is not parked."""
        return self._native.is_idle

    @property
    def remembered_key_count(self) -> int:
        """How many keys the pocket remembers a rank for, with a record now or not."""
        return self._native.remembered_key_count

    @property
    def held_records(self) -> tuple[HeldView[T], ...]:
        """Every held record, oldest first."""
        return tuple(_held_view(row) for row in self._native.held_records)

    def __len__(self) -> int:
        return len(self._native)

    def __contains__(self, record_key: object) -> bool:
        return record_key in self._native

    def __reduce__(self) -> NoReturn:
        raise TypeError("a Pocket cannot be copied or pickled")


def _held_view[T](row: tuple[str, int, T, str]) -> HeldView[T]:
    key, rank, payload, mark = row
    return HeldView(key, rank, payload, Mark(mark))


def _shed[T](row: tuple[str, int, T, str, object]) -> Shed[T]:
    key, rank, payload, reason, note = row
    return Shed(key, rank, payload, ShedReason(reason), note)
