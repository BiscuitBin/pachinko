"""The record queue, its held sets and the records in them."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import suppress
from types import TracebackType
from typing import NoReturn, Self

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
from record_queue._types import Ended, Mark, Outcome, Published, RankMemory, Shed, ShedReason

_REFUSALS = {
    "already_held": AlreadyHeld,
    "equal_rank": EqualRank,
    "held_set_ended": HeldSetEnded,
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
    failed = 0
    try:
        for version in shed:
            try:
                on_shed(version)
            except Exception as error:
                failed += 1
                if wrap:
                    failures.append((version, error))
            except BaseException as stop:
                if failed:
                    _note_stop(stop, failed)
                raise
        if failures:
            raise OnShedFailed(failures)
        return failed
    finally:
        # `failures` holds errors whose tracebacks point back to this frame.
        del failures


class _Hold[T]:
    """What a held set shares with its records, so that they need not keep an ended set alive."""

    def __init__(self, queue: RecordQueue[T]) -> None:
        # The queue until the set ends.
        self.queue: RecordQueue[T] | None = queue
        # The tag of each marked key. The native queue adds it as it marks the record, which may not
        # have a `HeldRecord` yet.
        self.marks: dict[str, str] = {}

    def mark(self, key: str, mark: Mark, note: object = None) -> None:
        # First, because this refuses a key of any other type, whether the set has ended or not.
        key = str.__str__(key)
        queue = self.queue
        if queue is None or (held_set := queue.held) is None or held_set._hold is not self:
            raise HeldSetEnded(key)
        try:
            if mark is Mark.ACKED:
                queue._native.ack(key, held_set, self.marks)
            else:
                queue._native.nack(key, note, held_set, self.marks)
        except UnicodeEncodeError:
            # No record has a key that holds a lone surrogate.
            raise RecordNotHeld(key) from None
        except _NativeRefusal as refusal:
            raise _REFUSALS[refusal.args[0]](key) from None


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
        return Mark(self._hold.marks.get(self._key, Mark.UNSETTLED))

    def ack(self) -> None:
        """Ack this record, as `HeldSet.ack` does."""
        self._hold.mark(self._key, Mark.ACKED)

    def nack(self, *, note: object = None) -> None:
        """Nack this record, as `HeldSet.nack` does."""
        self._hold.mark(self._key, Mark.NACKED, note)

    def __reduce__(self) -> NoReturn:
        raise TypeError("a HeldRecord cannot be copied or pickled")


class HeldSet[T]:
    """The records its pulls handed out, oldest first, until the set ends.

    `len(held)` is the number of records, and a loop over it gives each `HeldRecord`. An ended
    set has none. If a queue's pull holds nothing, the set it returns has already ended. A `with`
    block over the set releases it on exit.
    """

    # The queue alone knows whether a set is open. Its answers go into lists that the set owns, and
    # the objects are built from those when they are first needed, so a failure on the way loses
    # nothing. A signal handler or a finalizer can use the set during any call here, so an object
    # is stored only if no other has been.

    def __init__(self, queue: RecordQueue[T]) -> None:
        self._hold = _Hold(queue)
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
        queue = self._hold.queue
        # Read before the call, because a release during it gives the ended set an empty one.
        records = self._records
        rows = None if queue is None else queue._native.pull_more(limit, self, self._rows)
        if rows is None:
            raise HeldSetEnded
        return self._held_records(records, rows)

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

        `on_shed` runs after the queue change commits. Raises `OnShedFailed` if every call was
        made and at least one raised an `Exception`; any other `BaseException` skips the rest
        and propagates instead. Do not retry after either: `ended` has the result.
        """
        self._end()
        return self.ended

    def _end(self, *, wrap: bool = True) -> int:
        """End the set, and return how many `on_shed` calls failed, unless `wrap` raises that."""
        queue = self._hold.queue
        if queue is not None:
            # Read before the call, because code that reads `ended` during it replaces `_shed`.
            rows = self._shed
            ended_here = queue._native.end(self, rows)
            # Before the result is built, because that can fail. The queue goes last, so that a
            # repeated release finishes this if it was interrupted.
            self._rows = []
            self._records = {}
            self._hold.queue = None
            # Only the release that ended the set delivers, if others run during it.
            if ended_here and queue._on_shed is not None:
                return _deliver(queue._on_shed, (_shed(*row) for row in rows), wrap)
        return 0

    @property
    def ended(self) -> Ended[T]:
        """What `release` returned. Raises `HeldSetOpen` if the set is still open."""
        if self._is_open():
            raise HeldSetOpen
        if self._ended is None:
            shed = [_shed(*row) for row in self._shed]
            ended = Ended(
                tuple(version for version in shed if version.reason is ShedReason.NACKED),
                tuple(version for version in shed if version.reason is ShedReason.SUPERSEDED),
            )
            if self._ended is None:
                self._ended = ended
                self._shed = []
        return self._ended

    def _is_open(self) -> bool:
        queue = self._hold.queue
        return queue is not None and queue.held is self

    def _held_records(
        self, records: dict[str, HeldRecord[T]], rows: list[tuple[str, int, T]]
    ) -> list[HeldRecord[T]]:
        """Return the record of each row, and add those not built before to `records`."""
        return [
            records.get(row[0]) or records.setdefault(row[0], HeldRecord(self, *row))
            for row in rows
        ]

    def __reduce__(self) -> NoReturn:
        raise TypeError("a HeldSet cannot be copied or pickled")

    def __len__(self) -> int:
        return len(self._rows) if self._is_open() else 0

    def __iter__(self) -> Iterator[HeldRecord[T]]:
        """Loop over the records held now, whatever is pulled during the loop."""
        # As in `pull`, `_records` is read first. The rows are copied, because a finalizer can
        # pull more while the records are built.
        records = self._records
        rows = self._rows.copy() if self._is_open() else []
        return iter(self._held_records(records, rows))

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release the set. If `on_shed` failed, raise `OnShedFailed` from the block's error, or
        add a note to the block's stop. An exception that interrupts the exit can replace that
        outcome and skip `on_shed`, leaving the set either open or ended.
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

    `len(queue)` is the number of keys that have a record. A key that has left the queue comes back
    only at a rank above the remembered one, which is the rank it last left at.
    """

    def __init__(
        self,
        *,
        on_shed: Callable[[Shed[T]], None] | None = None,
        rank_memory: RankMemory | None = None,
    ) -> None:
        """Create an empty queue.

        If `on_shed` is given, it is normally called once for each shed version after the queue
        change commits. That is not guaranteed: if an exception interrupts `publish`, `release`, or
        a `with` exit, `on_shed` may not be called for a version, while the queue itself stays
        correct.
        An `Exception` from `on_shed` does not stop the later calls, and any other `BaseException`
        does. When a stop ends a block or a loop, a failure of `on_shed` can go unnoticed, so a
        callback should record its own failures.
        Calling back into the queue from it is neither prevented nor supported, and nothing is
        promised.

        `rank_memory` says which ranks the queue remembers of the keys that leave it. `None` means
        `RankMemory.EVERY_KEY`.

        Raises `TypeError` if `on_shed` is neither `None` nor callable, or if `rank_memory` is
        neither `None` nor a `RankMemory`.
        """
        if on_shed is not None and not callable(on_shed):
            raise TypeError("on_shed must be callable or None")
        if rank_memory is not None and not isinstance(rank_memory, RankMemory):
            raise TypeError("rank_memory must be a RankMemory or None")
        self._native: _NativeQueue[T] = _NativeQueue(
            None if rank_memory is None else rank_memory.value
        )
        self._on_shed = on_shed

    def publish(self, key: str, *, rank: int, payload: T) -> Published[T]:
        """Publish a version of `key`, which replaces the stored one only if its rank is higher.

        A stored version that is held stays held, and the new version waits behind it.

        Raises `UnicodeEncodeError` if `key` holds a lone surrogate, `RankOutOfRange` if `rank`
        does not fit in a signed 64-bit integer, and `EqualRank` if it equals the newest stored
        rank or, when `key` has no record, the remembered rank.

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

    @property
    def remembered_key_count(self) -> int:
        """The number of keys whose rank is remembered, whether or not they have a record now."""
        return self._native.remembered_key_count

    def __reduce__(self) -> NoReturn:
        raise TypeError("a RecordQueue cannot be copied or pickled")

    def __len__(self) -> int:
        return len(self._native)

    def __contains__(self, key: str) -> bool:
        """Return whether `key` has a record. A key that cannot be stored has none."""
        return key in self._native
