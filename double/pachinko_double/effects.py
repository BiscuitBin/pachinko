"""The effects the double reaches through seams: the clock and lease ids.

The double ships no real clock and no random source. A test, or a reader,
drives time by setting a `FakeClock`, and lease ids come from a
`SequentialLeaseIds`, so every run is the same run.
"""

from typing import Protocol

from .model import Duration, Timestamp
from .rules import Defect

MAX_TS_48: int = (1 << 48) - 1
MAX_COUNTER_74: int = (1 << 74) - 1
_RAND_A_MASK: int = 0xFFF
_RAND_B_MASK: int = (1 << 62) - 1


def is_uuid_v7(value: int) -> bool:
    """Whether `value` is a 128-bit RFC 9562 version 7 (`ver = 0b0111`), variant `0b10` UUID."""
    return 0 <= value < (1 << 128) and ((value >> 76) & 0xF) == 7 and ((value >> 62) & 0x3) == 2


def compose_v7(ts_ms: int, counter: int) -> int:
    """Pack a 48-bit millisecond timestamp and 74-bit counter into a version 7 UUID integer."""
    rand_a = (counter >> 62) & _RAND_A_MASK
    rand_b = counter & _RAND_B_MASK
    return (ts_ms << 80) | (7 << 76) | (rand_a << 64) | (2 << 62) | rand_b


def _smallest_v7_above_at(ts_ms: int, last: int) -> int | None:
    """Smallest version 7 UUID stamped `ts_ms` strictly above `last`, if one exists."""
    ver = (last >> 76) & 0xF
    if ver < 7:
        return compose_v7(ts_ms, 0)
    if ver > 7:
        return None
    rand_a = (last >> 64) & _RAND_A_MASK
    var = (last >> 62) & 0x3
    rand_b = last & _RAND_B_MASK
    if var in (0, 1):
        return compose_v7(ts_ms, rand_a << 62)
    if var == 2:
        counter = (rand_a << 62) | rand_b
        return compose_v7(ts_ms, counter + 1) if counter < MAX_COUNTER_74 else None
    return compose_v7(ts_ms, (rand_a + 1) << 62) if rand_a < _RAND_A_MASK else None


def next_uuid_v7(at: Timestamp, last: int, seed: int = 0) -> int:
    """Next strictly rising version 7 UUID for claim time `at` after `last`.

    `Queue` hands the claim's held time `at = max(now, queue.latest)`, which
    is the lease's `granted_at`. Follows T50's layout L4 (`r = 64, z = 9`):
    one 74-bit `+1` counter over `rand_a || rand_b` reset at each new encoded
    timestamp to `seed << 9` (`0` in the fake). Raises `Defect` when `at` is
    outside the 48-bit millisecond range or no version 7 UUID exists strictly
    above `last`.
    """
    if at < 0 or at > MAX_TS_48:
        raise Defect(f"claim timestamp {at} is outside the 48-bit UUIDv7 range")
    seed_74 = (seed & ((1 << 64) - 1)) << 9
    fresh = compose_v7(at, seed_74)
    if fresh > last:
        return fresh
    last_ts = last >> 80
    if last_ts > MAX_TS_48:
        raise Defect("no version 7 UUID exists above last_lease_id")
    candidate = _smallest_v7_above_at(last_ts, last)
    if candidate is not None:
        return candidate
    if last_ts < MAX_TS_48:
        return compose_v7(last_ts + 1, seed_74)
    raise Defect("no version 7 UUID exists above last_lease_id")


class Clock(Protocol):
    def now(self) -> Timestamp: ...


class LeaseIds(Protocol):
    """Source of strictly rising version 7 UUID lease ids.

    `Queue` hands `next_id` the claim's held time `at = max(now, queue.latest)`
    (which is the lease's `granted_at`) and `queue.last_lease_id`.
    """

    def next_id(self, at: Timestamp, last: int) -> int: ...


class FakeClock:
    """A clock whose time a test sets, and which counts its reads."""

    def __init__(self, now: Timestamp = 0) -> None:
        self._now = now
        self.reads = 0

    def now(self) -> Timestamp:
        self.reads += 1
        return self._now

    def set(self, now: Timestamp) -> None:
        """Set the time, earlier than the current one included, unlike `advance`.

        It accepts an earlier time on purpose: a rule that reads the clock
        holds a reading below `queue.latest` at `queue.latest`, and S085 sets
        the clock forward before a refused mark and back before a renew,
        showing that the refusal left `latest` below that renew.
        """
        self._now = now

    def advance(self, by: Duration) -> None:
        if by < 0:
            raise ValueError(f"a clock advances by a non-negative duration, not {by}")
        self._now += by


class SequentialLeaseIds:
    """Zero-seeded version 7 UUID lease ids, counting every draw.

    `Queue` hands `next_id` the claim's held time `at = max(now, queue.latest)`,
    which is the lease's `granted_at`.
    """

    def __init__(self) -> None:
        self.drawn = 0

    def next_id(self, at: Timestamp, last: int) -> int:
        self.drawn += 1
        return next_uuid_v7(at, last, 0)
