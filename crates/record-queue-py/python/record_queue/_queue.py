"""The record queue, its held sets and the records in them."""

from collections.abc import Iterator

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


class HeldSet[T]:
    """The records its pulls handed out, oldest first, until the set ends.

    `len(held)` is the number of records, and a loop over it gives each `HeldRecord`. An ended
    set has none. If a queue's pull holds nothing, the set it returns has already ended.
    """

    def __init__(self, queue: RecordQueue[T], rows: list[tuple[str, int, T]]) -> None:
        self._records = [HeldRecord(*row) for row in rows]
        # The queue while the set is open.
        self._queue: RecordQueue[T] | None = queue if rows else None
        # What the end shed, in order, and the result that `ended` builds from it.
        self._shed: list[tuple[str, int, T, str, object]] = []
        self._ended: Ended[T] | None = None

    def pull(self, limit: int | None = None) -> list[HeldRecord[T]]:
        """Hold up to `limit` more queued records, or all of them, oldest first; return only those.

        If that is no record, the list is empty and the set stays open. Raises `HeldSetEnded` if
        the set has ended.
        """
        queue = self._queue
        if queue is None:
            raise HeldSetEnded
        # Arrivals only rise, so the new records go after those held now. A finalizer that runs
        # while they are built can pull later ones, or release the set, which replaces `_records`.
        current = self._records
        index = len(current)
        records = [HeldRecord(*row) for row in queue._native.pull_more(limit)]
        current[index:index] = records
        return records

    def release(self) -> Ended[T]:
        """End the set, queue its records again, and return the versions it shed.

        A held version with a newer one waiting behind it is shed, and the newer one is queued.
        Releasing an ended set changes nothing and returns the same result again.
        """
        queue = self._queue
        if queue is not None:
            # A finalizer can look at this set as soon as the native call returns, or when a record
            # is freed. So the set ends first, the native call stores the result in it, and
            # `records` keeps each payload until then.
            records, self._records = self._records, []
            self._queue = queue._held = None
            queue._native.end(self._shed)
            del records
        return self.ended

    @property
    def ended(self) -> Ended[T]:
        """What `release` returned. Raises `HeldSetOpen` if the set is still open."""
        if self._queue is not None:
            raise HeldSetOpen
        if self._ended is None:
            ended = Ended((), tuple(_shed(*row) for row in self._shed))
            # A finalizer that ran meanwhile may have read it, and that one stands.
            self._ended = self._ended or ended
        return self._ended

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[HeldRecord[T]]:
        """Loop over the records held now, whatever is pulled during the loop."""
        return iter(self._records.copy())


class RecordQueue[T]:
    """One pocket's records, at most one for each key.

    `len(queue)` is the number of keys that have a record.
    """

    def __init__(self) -> None:
        self._native: _NativeQueue[T] = _NativeQueue()
        self._held: HeldSet[T] | None = None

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
        try:
            rows = self._native.pull(limit)
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]] from None
        held = HeldSet(self, rows)
        if held:
            self._held = held
        return held

    @property
    def held(self) -> HeldSet[T] | None:
        """The open held set that `pull` returned, if there is one."""
        return self._held

    def __len__(self) -> int:
        return len(self._native)

    def __contains__(self, key: str) -> bool:
        """Return whether `key` has a record. A key that cannot be stored has none."""
        return key in self._native
