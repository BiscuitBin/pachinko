"""The board."""

from datetime import datetime, timedelta
from typing import NoReturn

from libpachinko._clock import FakeClock, as_datetime, as_millis
from libpachinko._exceptions import ConfigRefused
from libpachinko._native import _NativeBoard
from libpachinko._types import ConfigBound, Discard, Outcome, ShedReason, TraceContext


class Board:
    """One deployment: pockets of records, and the versions that lost on rank.

    `Board.start` is the only way to make one, and it cannot be copied. A board makes a pocket when
    it is first published to, and keeps count of the numbers itself.

    An exception such as `RecursionError` can interrupt a publish and take its outcome. The publish
    has then happened as a whole or not at all, and a version that it shed is in `discards`.
    """

    _native: _NativeBoard

    def __init__(self) -> NoReturn:
        raise TypeError("use Board.start to make a board")

    @staticmethod
    def start(
        *,
        clock: FakeClock,
        lease_ttl: timedelta | None = None,
        max_consecutive_expiries: int | None = None,
        max_pull_batch: int | None = None,
        discard_ttl: timedelta | None = None,
        dead_letter_ttl: timedelta | None = None,
    ) -> Board:
        """Start a board that reads `clock`. `None` stands for the default of a setting.

        `discard_ttl` sets when a discard expires, 12 hours after it was shed by default. Nothing
        reads the other four yet. Both limits can be of any size.

        Raises `ConfigRefused`, with every bound that is broken, if a limit is below 1 or a length
        of time is negative.
        """
        if not isinstance(clock, FakeClock):
            raise TypeError("clock must be a FakeClock")
        limits = max_consecutive_expiries, max_pull_batch
        ttls = lease_ttl, discard_ttl, dead_letter_ttl
        if not all(isinstance(limit, int | None) for limit in limits):
            raise TypeError("a limit must be an int or None")
        if not all(isinstance(ttl, timedelta | None) for ttl in ttls):
            raise TypeError("a length of time must be a timedelta or None")
        # `int` itself compares, because a subclass can have a `<` of its own.
        broken = [limit is not None and int.__lt__(limit, 1) for limit in limits]
        broken += [ttl is not None and ttl < timedelta(0) for ttl in ttls]
        # The bounds are declared in this order.
        bounds = zip(ConfigBound, broken, strict=True)
        broken_bounds = tuple(bound for bound, is_broken in bounds if is_broken)
        if broken_bounds:
            raise ConfigRefused(broken_bounds)
        board = Board.__new__(Board)
        lengths = [None if ttl is None else as_millis(ttl) for ttl in ttls]
        board._native = _NativeBoard.start(clock._native, limits, lengths)
        return board

    def publish(
        self,
        pocket_key: str,
        record_key: str,
        *,
        rank: int,
        payload: bytes,
        trace_context: TraceContext | None = None,
    ) -> Outcome:
        """Publish a version of a record, and make its pocket if there is none.

        The version replaces the record's if its rank is higher, and is shed as stale if it is
        lower. The one that loses becomes a discard.

        Raises, in this order: `RankOutOfRange`, `InvalidRecordName`, also if a key has a lone
        surrogate, and `EqualRank`.
        """
        if not isinstance(trace_context, TraceContext | None):
            raise TypeError("trace_context must be a TraceContext or None")
        trace = None
        if trace_context is not None:
            trace = trace_context.traceparent, trace_context.tracestate
        return Outcome(self._native.publish((pocket_key, record_key), rank, (payload, trace)))

    @property
    def latest(self) -> datetime:
        """The board's time in UTC, which never goes back.

        It is 1970-01-01 00:00 until a publish sheds a version, and only such a publish moves it.
        """
        return as_datetime(self._native.latest)

    @property
    def discards(self) -> tuple[Discard, ...]:
        """The versions that lost on rank, on the whole board, in the order they were shed.

        Each read copies all of them. Nothing removes a discard yet, so one stays after its
        `expires_at`.
        """
        return tuple(_discard(row) for row in self._native.discards)

    def __reduce__(self) -> NoReturn:
        raise TypeError("a Board cannot be copied or pickled")


def _discard(
    row: tuple[str, str, int, bytes, tuple[str, str | None] | None, str, int, int],
) -> Discard:
    pocket_key, record_key, rank, payload, trace, reason, shed_at, expires_at = row
    return Discard(
        pocket_key,
        record_key,
        rank,
        payload,
        None if trace is None else TraceContext(*trace),
        ShedReason(reason),
        as_datetime(shed_at),
        as_datetime(expires_at),
    )
