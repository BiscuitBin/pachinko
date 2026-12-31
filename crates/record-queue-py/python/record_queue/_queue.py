"""The record queue, its held sets and the records in them."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import suppress
from types import TracebackType
from typing import Self

from record_queue._exceptions import (
    AlreadyHeld,
    EqualRank,
    HeldSetEnded,
    HeldSetOpen,
    MarkConflict,
    OnShedFailed,
    RankOutOfRange,
    RecordNotHeld,
)
from record_queue._native import _NativeQueue, _NativeRefusal
from record_queue._types import Ended, Mark, Outcome, Published, Shed, ShedReason

_REFUSALS = {
    "already_held": AlreadyHeld,
    "equal_rank": EqualRank,
    "mark_conflict": MarkConflict,
    "rank_out_of_range": RankOutOfRange,
    "record_not_held": RecordNotHeld,
}


def _shed[T](key: str, rank: int, payload: T, reason: str, note: object) -> Shed[T]:
    return Shed(key, rank, payload, ShedReason(reason), note)


def _note_stop(stop: BaseException, count: int) -> None:
    # A stop that refuses a note (for example a frozen dataclass) must still propagate.
    with suppress(Exception):
        BaseException.add_note(stop, f"on_shed failed for {count} shed version(s)")


def _deliver[T](on_shed: Callable[[Shed[T]], None], shed: Iterable[Shed[T]], wrap: bool) -> int:
    failures: list[tuple[Shed[T], Exception]] = []
    try:
        for version in shed:
            try:
                on_shed(version)
            except Exception as error:
                failures.append((version, error))
            except BaseException as stop:
                if failures:
                    _note_stop(stop, len(failures))
                raise
        if failures and wrap:
            raise OnShedFailed(failures)
        return len(failures)
    finally:
        # `failures` holds errors whose tracebacks point back to this frame.
        del failures


class _Hold[T]:
    """What a held set shares with its records, so that they need not keep an ended set alive."""

    def __init__(self, queue: RecordQueue[T] | None) -> None:
        # The queue while the set is open.
        self.queue = queue
        # The mark of each key that has one. A finalizer can mark a key that `pull` has held, but
        # has not built a record for yet.
        self.marks: dict[str, Mark] = {}

    def mark(self, key: str, mark: Mark, note: object = None) -> None:
        # A plain copy, because a subclass of `str` can hash differently. It is made first, because
        # it refuses any other type, and because a finalizer that runs in it can end the set.
        key = str.__str__(key)
        queue = self.queue
        if queue is None:
            raise HeldSetEnded(key)
        try:
            if mark is Mark.ACKED:
                queue._native.ack(key)
            else:
                queue._native.nack(key, note)
        except UnicodeEncodeError:
            # No record has a key that holds a lone surrogate.
            raise RecordNotHeld(key) from None
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]](key) from None
        self.marks[key] = mark


class HeldRecord[T]:
    """One held record, at the rank and payload it was handed out with.

    It stays readable, with its last mark, after its held set ends.
    """

    def __init__(self, held_set: HeldSet[T], key: str, rank: int, payload: T) -> None:
        self._hold = held_set._hold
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
        return self._hold.marks.get(self._key, Mark.UNSETTLED)

    def ack(self) -> None:
        """Ack this record, as `HeldSet.ack` does."""
        self._hold.mark(self._key, Mark.ACKED)

    def nack(self, *, note: object = None) -> None:
        """Nack this record, as `HeldSet.nack` does."""
        self._hold.mark(self._key, Mark.NACKED, note)


class HeldSet[T]:
    """The records its pulls handed out, oldest first, until the set ends.

    `len(held)` is the number of records, and a loop over it gives each `HeldRecord`. An ended
    set has none. If a queue's pull holds nothing, the set it returns has already ended. A `with`
    block over the set releases it on exit.
    """

    def __init__(self, queue: RecordQueue[T], rows: list[tuple[str, int, T]]) -> None:
        self._hold = _Hold(queue if rows else None)
        self._records = [HeldRecord(self, *row) for row in rows]
        # The rows that the end shed, until `ended` is first read, and then the result.
        self._result: list[tuple[str, int, T, str, object]] | Ended[T] = Ended((), ())

    def pull(self, limit: int | None = None) -> list[HeldRecord[T]]:
        """Hold up to `limit` more queued records, or all of them, oldest first; return only those.

        If that is no record, the list is empty and the set stays open. Raises `HeldSetEnded` if
        the set has ended.
        """
        queue = self._hold.queue
        if queue is None:
            raise HeldSetEnded
        # Arrivals only rise, so the new records go after those held now. A finalizer that runs
        # while they are built can pull later ones, or release the set, which replaces `_records`.
        current = self._records
        index = len(current)
        records = [HeldRecord(self, *row) for row in queue._native.pull_more(limit)]
        current[index:index] = records
        return records

    def ack(self, key: str) -> None:
        """Ack the held record of `key`, so that its version is consumed when the set ends.

        Acking it again changes nothing. Raises `HeldSetEnded` if the set has ended, `RecordNotHeld`
        if it does not hold `key`, and `MarkConflict` if the record is nacked.
        """
        self._hold.mark(key, Mark.ACKED)

    def nack(self, key: str, *, note: object = None) -> None:
        """Nack the held record of `key`, so that its version is shed when the set ends.

        The shed version carries `note`. Nacking the record again changes nothing: the first note
        stands, even if it was `None`. Raises `HeldSetEnded` if the set has ended, `RecordNotHeld`
        if it does not hold `key`, and `MarkConflict` if the record is acked.
        """
        self._hold.mark(key, Mark.NACKED, note)

    def release(self) -> Ended[T]:
        """End the set, and return the versions this sheds.

        An acked version is consumed and a nacked one is shed. An unsettled one is queued again at
        its old place, or shed if a newer version waits behind it. The newer version is queued: at
        the old place behind an unsettled one, and behind a marked one where the first to wait
        arrived.
        Releasing an ended set changes nothing, and returns the same result again without calling
        `on_shed`.

        `on_shed` runs after the queue change commits. Raises `OnShedFailed` if it raises an
        `Exception`. Do not retry after that or a stop: `ended` has the result.
        """
        self._end()
        return self.ended

    def _end(self, *, wrap: bool = True) -> int:
        """End the set, and return how many `on_shed` calls failed, unless `wrap` raises that."""
        queue = self._hold.queue
        if queue is not None:
            # A finalizer can look at this set as soon as the native call returns, or when a record
            # is freed. So the set ends first, the native call stores the result in it, and
            # `records` keeps each record and its payload until then.
            rows: list[tuple[str, int, T, str, object]] = []
            records, self._records, self._result = self._records, [], rows
            self._hold.queue = queue._held = None
            queue._native.end(rows)
            del records
            if queue._on_shed is not None:
                return _deliver(queue._on_shed, (_shed(*row) for row in rows), wrap)
        return 0

    @property
    def ended(self) -> Ended[T]:
        """What `release` returned. Raises `HeldSetOpen` if the set is still open."""
        if self._hold.queue is not None:
            raise HeldSetOpen
        rows = self._result
        if isinstance(rows, Ended):
            return rows
        shed = [_shed(*row) for row in rows]
        ended = Ended(
            tuple(version for version in shed if version.reason is ShedReason.NACKED),
            tuple(version for version in shed if version.reason is ShedReason.SUPERSEDED),
        )
        # A finalizer that ran meanwhile may have read the result, and that one stands.
        if self._result is rows:
            self._result = ended
        return self.ended

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[HeldRecord[T]]:
        """Loop over the records held now, whatever is pulled during the loop."""
        return iter(self._records.copy())

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release the set. If `on_shed` failed, raise `OnShedFailed` from the block's error, or
        add a note to the block's stop.
        """
        try:
            # `isinstance` reads `exc.__class__`, which can raise before the set ends.
            if exc is None or issubclass(type(exc), Exception):
                self.release()
            elif failed := self._end(wrap=False):
                _note_stop(exc, failed)
        except OnShedFailed as error:
            if exc is None:
                raise
            raise error from exc
        finally:
            # If `on_shed` re-raises `exc`, its traceback points back to this frame.
            del exc


class RecordQueue[T]:
    """One pocket's records, at most one for each key.

    `len(queue)` is the number of keys that have a record.
    """

    def __init__(self, *, on_shed: Callable[[Shed[T]], None] | None = None) -> None:
        """Create an empty queue.

        If `on_shed` is given, it is called with each shed version after the queue change commits.
        An `Exception` from it does not stop the later calls, and any other `BaseException` does.
        Calling back into the queue from it is neither prevented nor supported, and nothing is
        promised.
        Raises `TypeError` if `on_shed` is neither `None` nor callable.
        """
        if on_shed is not None and not callable(on_shed):
            raise TypeError("on_shed must be callable or None")
        self._native: _NativeQueue[T] = _NativeQueue()
        self._held: HeldSet[T] | None = None
        self._on_shed = on_shed

    def publish(self, key: str, *, rank: int, payload: T) -> Published[T]:
        """Publish a version of `key`, which replaces the stored one only if its rank is higher.

        A stored version that is held stays held, and the new version waits behind it.

        Raises `UnicodeEncodeError` if `key` holds a lone surrogate, `RankOutOfRange` if `rank`
        does not fit in a signed 64-bit integer, and `EqualRank` if it equals the newest
        stored rank.

        `on_shed` runs after the queue change commits. Raises `OnShedFailed` if it raises an
        `Exception`. Do not retry after that or a stop.
        """
        try:
            outcome, row = self._native.publish(key, rank, payload)
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]](key) from None
        shed = _shed(*row) if row is not None else None
        if shed is not None and self._on_shed is not None:
            _deliver(self._on_shed, (shed,), wrap=True)
        return Published(Outcome(outcome), shed)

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
