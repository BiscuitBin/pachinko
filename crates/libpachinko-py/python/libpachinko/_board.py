"""The board."""

from datetime import datetime, timedelta
from typing import Any, NoReturn

from libpachinko._exceptions import ConfigRefused
from libpachinko._native import FakeClock, _NativeBoard
from libpachinko._types import ConfigBound, Discard, Outcome, ShedReason, TraceContext


class Board:
    """The board of one deployment: pockets of records, and the versions that lost on rank.

    `Board.start` is the only way to make one, and it cannot be copied or pickled. A publish makes
    the pocket that it names if there is none.

    An exception such as `RecursionError` can interrupt a publish and take its outcome. The publish
    has then happened as a whole or not at all. A version that it shed is in `discards`.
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

        A discard expires `discard_ttl` after it was shed, and the default is 12 hours. Nothing
        reads the other four settings yet. A limit can be of any size.

        Raises `ConfigRefused` if a limit is below 1 or a length of time is negative. It lists every
        bound that is broken.
        """
        if not issubclass(type(clock), FakeClock):
            raise TypeError("clock must be a FakeClock")
        zero = timedelta(0)
        settings: dict[ConfigBound, tuple[str, Any, Any]] = {
            ConfigBound.EXPIRY_LIMIT_POSITIVE: (
                "max_consecutive_expiries",
                max_consecutive_expiries,
                1,
            ),
            ConfigBound.PULL_BATCH_POSITIVE: ("max_pull_batch", max_pull_batch, 1),
            ConfigBound.LEASE_TTL_NON_NEGATIVE: ("lease_ttl", lease_ttl, zero),
            ConfigBound.DISCARD_TTL_NON_NEGATIVE: ("discard_ttl", discard_ttl, zero),
            ConfigBound.DEAD_LETTER_TTL_NON_NEGATIVE: ("dead_letter_ttl", dead_letter_ttl, zero),
        }
        broken_bounds = []
        for bound in ConfigBound:
            name, value, least = settings[bound]
            if value is None:
                continue
            kind = type(least)
            if not isinstance(value, kind):
                raise TypeError(f"{name} must be {kind.__name__} or None")
            # The built-in type compares, because a subclass can have a `<` of its own.
            if kind.__lt__(value, least):
                broken_bounds.append(bound)
        if broken_bounds:
            raise ConfigRefused(tuple(broken_bounds))
        limits = max_consecutive_expiries, max_pull_batch
        ttls = lease_ttl, discard_ttl, dead_letter_ttl
        board = Board.__new__(Board)
        board._native = _NativeBoard.start(clock, limits, ttls)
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

        A higher rank takes the place of the record's version, and a lower one is stale. The version
        that loses becomes a discard.

        Raises, in this order: `RankOutOfRange`; `InvalidRecordName`, also if a key has a lone
        surrogate; and `EqualRank`.
        """
        trace = None
        if trace_context is not None:
            # A discard gives back a `TraceContext`, which no object of a subclass is equal to.
            if type(trace_context) is not TraceContext:
                raise TypeError("trace_context must be None or a TraceContext, not of a subclass")
            trace = trace_context.traceparent, trace_context.tracestate
        return Outcome(self._native.publish(pocket_key, record_key, rank, (payload, trace)))

    @property
    def latest(self) -> datetime:
        """The board's time in UTC. It never goes back.

        It is 1970-01-01 00:00 until a publish sheds a version. Only such a publish moves it.
        """
        return self._native.latest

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
    row: tuple[str, str, int, bytes, tuple[str, str | None] | None, str, datetime, datetime],
) -> Discard:
    pocket_key, record_key, rank, payload, trace, reason, shed_at, expires_at = row
    trace_context = None if trace is None else TraceContext(*trace)
    version = pocket_key, record_key, rank, payload, trace_context
    return Discard(*version, ShedReason(reason), shed_at, expires_at)
