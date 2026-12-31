"""Held sets and the records in them."""

from collections.abc import Iterator
from typing import TYPE_CHECKING

from record_queue._exceptions import HeldSetOpen
from record_queue._types import Ended, Mark

if TYPE_CHECKING:
    from record_queue._queue import RecordQueue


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
    """The records a pull handed out, oldest first, until the set ends.

    `len(held)` is the number of records, and a loop over it gives each `HeldRecord`. An ended
    set has none. A pull that held nothing returns a set that has already ended.
    """

    def __init__(self, queue: RecordQueue[T], records: list[HeldRecord[T]]) -> None:
        self._queue = queue
        self._records = records
        self._ended: Ended[T] | None = None if records else Ended((), ())

    def release(self) -> Ended[T]:
        """End the set, queue its records again, and return the versions it shed.

        A held version with a newer one waiting behind it is shed, and the newer one is queued.
        Releasing an ended set changes nothing and returns the same result again.
        """
        if self._ended is None:
            self._ended = self._queue._end()
            self._records = []
        return self._ended

    @property
    def ended(self) -> Ended[T]:
        """What `release` returned. Raises `HeldSetOpen` if the set is still open."""
        if self._ended is None:
            raise HeldSetOpen
        return self._ended

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[HeldRecord[T]]:
        """Loop over the records held now, whatever is pulled during the loop."""
        return iter(self._records.copy())
