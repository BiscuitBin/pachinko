"""The record queue."""

from record_queue._exceptions import EqualRank, RankOutOfRange
from record_queue._native import _NativeQueue, _NativeRefusal
from record_queue._types import Outcome, Published, Shed, ShedReason

_REFUSALS = {"equal_rank": EqualRank, "rank_out_of_range": RankOutOfRange}


class RecordQueue[T]:
    """One pocket's records, at most one for each key.

    `len(queue)` is the number of keys that have a record.
    """

    def __init__(self) -> None:
        self._native: _NativeQueue[T] = _NativeQueue()

    def publish(self, key: str, *, rank: int, payload: T) -> Published[T]:
        """Publish a version of `key`, which replaces the stored one only if its rank is higher.

        Raises `UnicodeEncodeError` if `key` holds a lone surrogate, `RankOutOfRange` if `rank`
        does not fit in a signed 64-bit integer, and `EqualRank` if it equals the stored rank.
        """
        try:
            outcome, row = self._native.publish(key, rank, payload)
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]](key) from None
        if row is None:
            return Published(Outcome(outcome), None)
        shed_key, shed_rank, shed_payload, reason, note = row
        shed = Shed(shed_key, shed_rank, shed_payload, ShedReason(reason), note)
        return Published(Outcome(outcome), shed)

    def __len__(self) -> int:
        return len(self._native)

    def __contains__(self, key: str) -> bool:
        """Return whether `key` has a record. A key that cannot be stored has none."""
        return key in self._native
