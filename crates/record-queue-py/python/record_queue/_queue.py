"""The record queue, its held sets and the records in them."""

from collections.abc import Iterator
from typing import NoReturn

from record_queue._exceptions import (
    AlreadyHeld,
    EqualRank,
    HeldSetEnded,
    HeldSetOpen,
    RankOutOfRange,
)
from record_queue._native import _NativeQueue, _NativeRefusal
from record_queue._types import Ended, Mark, Outcome, Published, Shed, ShedReason

_REFUSALS = {
    "already_held": AlreadyHeld,
    "equal_rank": EqualRank,
    "rank_out_of_range": RankOutOfRange,
}


def _shed[T](key: str, rank: int, payload: T, reason: str, note: object) -> Shed[T]:
    return Shed(key, rank, payload, ShedReason(reason), note)


class HeldRecord[T]:
    """One held record, at the rank and payload it was handed out with."""

    def __init__(self, key: str, rank: int, payload: T) -> None:
        self._key = key
        self._rank = rank
        self._payload = payload

    @property
    def key(self) -> str:
        return self._key

    @property
    def rank(self) -> int:
        return self._rank

    @property
    def payload(self) -> T:
        return self._payload

    @property
    def mark(self) -> Mark:
        return Mark.UNSETTLED


def _held_records[T](
    records: dict[str, HeldRecord[T]], rows: list[tuple[str, int, T]]
) -> list[HeldRecord[T]]:
    """Return the record of each row, and add those not built before to `records`."""
    return [records.get(row[0]) or records.setdefault(row[0], HeldRecord(*row)) for row in rows]


class HeldSet[T]:
    """The records its pulls handed out, oldest first, until the set ends.

    `len(held)` is the number of records, and a loop over it gives each `HeldRecord`. An ended
    set has none. If a queue's pull holds nothing, the set it returns has already ended.
    """

    # The queue alone knows whether a set is open. Its answers go into lists that the set owns, and
    # the objects are built from those when they are first needed, so a failure on the way loses
    # nothing. A signal handler or a finalizer can use the set during any call here, so an object
    # is stored only if no other has been.

    def __init__(self, queue: RecordQueue[T]) -> None:
        # The queue until the set ends.
        self._queue: RecordQueue[T] | None = queue
        # Arrivals only rise, so a later pull's records come after those held already.
        self._rows: list[tuple[str, int, T]] = []
        self._records: dict[str, HeldRecord[T]] = {}
        self._shed: list[tuple[str, int, T, str, object]] = []
        self._ended: Ended[T] | None = None

    def pull(self, limit: int | None = None) -> list[HeldRecord[T]]:
        """Hold up to `limit` more queued records, or all of them, oldest first; return only those.

        If that is no record, the list is empty and the set stays open. Raises `HeldSetEnded` if
        the set has ended.
        """
        queue = self._queue
        # Read before the call, because a release during it gives the ended set an empty one.
        records = self._records
        rows = None if queue is None else queue._native.pull_more(limit, self, self._rows)
        if rows is None:
            raise HeldSetEnded
        return _held_records(records, rows)

    def release(self) -> Ended[T]:
        """End the set, queue its records again, and return the versions it shed.

        A held version with a newer one waiting behind it is shed, and the newer one is queued.
        Releasing an ended set changes nothing and returns the same result again.
        """
        queue = self._queue
        if queue is not None:
            queue._native.end(self, self._shed)
            # Before the result is built, because that can fail. The queue goes last, so that a
            # repeated release finishes this if it was interrupted.
            self._rows = []
            self._records = {}
            self._queue = None
        return self.ended

    @property
    def ended(self) -> Ended[T]:
        """What `release` returned. Raises `HeldSetOpen` if the set is still open."""
        if self._is_open():
            raise HeldSetOpen
        if self._ended is None:
            ended = Ended((), tuple(_shed(*row) for row in self._shed))
            if self._ended is None:
                self._ended = ended
                self._shed = []
        return self._ended

    def _is_open(self) -> bool:
        queue = self._queue
        return queue is not None and queue.held is self

    def __reduce__(self) -> NoReturn:
        raise TypeError("a HeldSet cannot be copied or pickled")

    def __len__(self) -> int:
        return len(self._rows) if self._is_open() else 0

    def __iter__(self) -> Iterator[HeldRecord[T]]:
        """Loop over the records held now, whatever is pulled during the loop."""
        # As in `pull`, `_records` is read first. The rows are copied, because a finalizer can
        # pull more while the records are built.
        return iter(_held_records(self._records, self._rows.copy() if self._is_open() else []))


class RecordQueue[T]:
    """One pocket's records, at most one for each key.

    `len(queue)` is the number of keys that have a record.
    """

    def __init__(self) -> None:
        self._native: _NativeQueue[T] = _NativeQueue()

    def publish(self, key: str, *, rank: int, payload: T) -> Published[T]:
        """Publish a version of `key`, which replaces the stored one only if its rank is higher.

        A stored version that is held stays held, and the new version waits behind it.

        Raises `UnicodeEncodeError` if `key` holds a lone surrogate, `RankOutOfRange` if `rank`
        does not fit in a signed 64-bit integer, and `EqualRank` if it equals the newest
        stored rank.
        """
        try:
            outcome, row = self._native.publish(key, rank, payload)
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]](key) from None
        return Published(Outcome(outcome), _shed(*row) if row is not None else None)

    def pull(self, limit: int | None = None) -> HeldSet[T]:
        """Hold up to `limit` queued records, or all of them, oldest first.

        If that is no record, the held set is empty and the queue has no open one. Raises
        `AlreadyHeld` if a held set is open.
        """
        held = HeldSet(self)
        try:
            self._native.pull(limit, held, held._rows)
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]] from None
        if not held:
            held.release()  # An ended set does not keep its queue.
        return held

    @property
    def held(self) -> HeldSet[T] | None:
        """The open held set, if there is one, even if the `pull` that opened it raised."""
        return self._native.open_set()

    def __reduce__(self) -> NoReturn:
        raise TypeError("a RecordQueue cannot be copied or pickled")

    def __len__(self) -> int:
        return len(self._native)

    def __contains__(self, key: str) -> bool:
        """Return whether `key` has a record. A key that cannot be stored has none."""
        return key in self._native
