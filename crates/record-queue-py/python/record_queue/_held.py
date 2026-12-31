"""Held sets and the records in them."""

from collections.abc import Iterator

from record_queue._types import Mark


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
    """The records a pull handed out, in the order the queue received their keys.

    `len(held)` is the number of records, and a loop over it gives each `HeldRecord`.
    """

    def __init__(self, records: list[HeldRecord[T]]) -> None:
        self._records = records

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[HeldRecord[T]]:
        """Loop over the records held now, whatever is pulled during the loop."""
        return iter(self._records.copy())
