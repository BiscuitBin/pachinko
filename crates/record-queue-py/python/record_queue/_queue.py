"""The record queue."""

from typing import NoReturn

from record_queue._exceptions import AlreadyHeld, EqualRank, RankOutOfRange
from record_queue._held import HeldRecord, HeldSet
from record_queue._native import _NativeQueue, _NativeRefusal
from record_queue._types import Outcome, Published, Shed, ShedReason

_REFUSALS = {
    "already_held": AlreadyHeld,
    "equal_rank": EqualRank,
    "rank_out_of_range": RankOutOfRange,
}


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
        if row is None:
            return Published(Outcome(outcome), None)
        shed_key, shed_rank, shed_payload, reason, note = row
        shed = Shed(shed_key, shed_rank, shed_payload, ShedReason(reason), note)
        return Published(Outcome(outcome), shed)

    def pull(self, limit: int | None = None) -> HeldSet[T]:
        """Hold up to `limit` queued records, or all of them, oldest first.

        If that is no record, the held set is empty and the queue has no open one. Raises
        `AlreadyHeld` if a held set is open.
        """
        try:
            opened = self._native.pull(limit)
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]] from None
        return (opened and self.held) or HeldSet([])

    @property
    def held(self) -> HeldSet[T] | None:
        """The open held set, if there is one, even if the `pull` that opened it raised."""
        if self._held is None and (rows := self._native.held()):
            held = HeldSet([HeldRecord(*row) for row in rows])
            # Checked again, because a signal handler or finalizer can read `held` during the build.
            if self._held is None:
                self._held = held
        return self._held

    def __reduce__(self) -> NoReturn:
        raise TypeError("a RecordQueue cannot be copied or pickled")

    def __len__(self) -> int:
        return len(self._native)

    def __contains__(self, key: str) -> bool:
        """Return whether `key` has a record. A key that cannot be stored has none."""
        return key in self._native
