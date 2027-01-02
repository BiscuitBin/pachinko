"""The clock that a caller holds, and the times of this package."""

from datetime import UTC, datetime, timedelta
from typing import NoReturn

from libpachinko._native import _NativeFakeClock

_FIRST = datetime(1970, 1, 1, tzinfo=UTC)
_LAST = datetime.max.replace(tzinfo=UTC)
_MILLISECOND = timedelta(milliseconds=1)
_LAST_MILLIS = (_LAST - _FIRST) // _MILLISECOND


def as_millis(length: timedelta) -> int:
    """Return the whole milliseconds in a length of time that is not negative."""
    return length // _MILLISECOND


def as_datetime(millis: int) -> datetime:
    """Return a time of the native module, or the last one that a `datetime` can have."""
    return _LAST if millis > _LAST_MILLIS else _FIRST + millis * _MILLISECOND


class FakeClock:
    """A clock that stands at 1970-01-01 00:00 UTC until you move it.

    It counts whole milliseconds. Each call drops its part of one, so two steps of 500 microseconds
    move nothing. Several boards can share one clock. It cannot be copied.
    """

    _native: _NativeFakeClock

    def __init__(self) -> None:
        self._native = _NativeFakeClock()

    def now(self) -> datetime:
        """Return the time in UTC. One after the year 9999 reads as `datetime.max`."""
        return as_datetime(self._native.now())

    def advance(self, by: timedelta) -> None:
        """Move the clock forward, as far as its largest time. A negative step is a `ValueError`."""
        if not isinstance(by, timedelta):
            raise TypeError("by must be a timedelta")
        if by < timedelta(0):
            raise ValueError("by must not be negative: use set to go back")
        self._native.advance(as_millis(by))

    def set(self, moment: datetime) -> None:
        """Move the clock to `moment`, forward or back.

        Any time zone will do, but none is a `TypeError`. An instant before 1970 in UTC is a
        `ValueError`.
        """
        if not isinstance(moment, datetime) or moment.utcoffset() is None:
            raise TypeError("moment must be a datetime with a time zone")
        since_first = moment - _FIRST
        if since_first < timedelta(0):
            raise ValueError("moment must not be before 1970-01-01 00:00 UTC")
        self._native.set(as_millis(since_first))

    def __reduce__(self) -> NoReturn:
        raise TypeError("a FakeClock cannot be copied or pickled")
