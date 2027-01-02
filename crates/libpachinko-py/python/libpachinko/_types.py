"""The values that a pocket and a board take and answer with."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class RankMemory(Enum):
    """Which ranks a pocket remembers of the keys that leave it."""

    EVERY_KEY = "every_key"
    """The rank at which each key last left, for as long as the pocket exists. No limit bounds how
    many."""


class Outcome(Enum):
    """What an accepted publish did to the record, in a pocket or on a board."""

    CREATED = "created"
    """It made the pocket, with this record in it. Only a board answers this."""
    NEW_KEY = "new_key"
    """It made the record, because the key had none."""
    SUPERSEDED = "superseded"
    """It raised the record: the version replaced a lower one, or waits behind the held one."""
    STALE = "stale"
    """Nothing. The version was shed, because its rank was too low."""


class ShedReason(Enum):
    """Why a pocket or a board shed a version that nobody acked."""

    SUPERSEDED = "superseded"
    """A version with a higher rank took over."""
    STALE = "stale"
    """It was published at a rank below the newest one of the record or, if the key had no record,
    below the one at which it last left."""
    NACKED = "nacked"
    """It was nacked when its hold ended. No `Discard` has this."""


class Mark(Enum):
    """What was said of a held record."""

    UNSETTLED = "unsettled"
    """Nothing yet."""
    ACKED = "acked"
    """The end of the hold consumes its held version."""
    NACKED = "nacked"
    """The end of the hold sheds its held version."""


class Place(Enum):
    """Where a pocket goes when its hold ends."""

    KEEP = "keep"
    """It stays at its position."""
    MOVE = "move"
    """It moves to the position given with the call."""
    PARK = "park"
    """It parks: it leaves the line until a publish revives it."""


class PocketFate(Enum):
    """What became of a pocket when its hold ended."""

    QUEUED = "queued"
    """It has records left, and stands in line."""
    IDLE = "idle"
    """It has no records left, and no position."""
    PARKED = "parked"
    """It is parked, whether it has records or not."""


@dataclass(frozen=True)
class Shed[T]:
    """A version that the pocket let go of without an ack. The pocket keeps no copy."""

    key: str
    rank: int
    payload: T
    reason: ShedReason
    note: object
    """The note of the nack, if there was one."""


@dataclass(frozen=True)
class HeldView[T]:
    """A held record, with the rank and the payload that were handed out."""

    key: str
    rank: int
    payload: T
    mark: Mark


@dataclass(frozen=True)
class PocketPublished[T]:
    """The answer to an accepted publish."""

    outcome: Outcome
    shed: Shed[T] | None
    revived: bool
    """Whether it put an idle or a parked pocket back in line."""
    used: int
    """How many numbers were used, starting with the one offered: 0, 1 or 2. The record takes the
    first, if it takes one, and a revived pocket the next."""


@dataclass(frozen=True)
class HoldEnded[T]:
    """The answer to an accepted end of a hold."""

    fate: PocketFate
    shed: tuple[Shed[T], ...]
    """Oldest record first."""


class ConfigBound(Enum):
    """A bound that the settings of a board have to keep."""

    EXPIRY_LIMIT_POSITIVE = "expiry_limit_positive"
    """`max_consecutive_expiries` is at least 1."""
    PULL_BATCH_POSITIVE = "pull_batch_positive"
    """`max_pull_batch` is at least 1."""
    LEASE_TTL_NON_NEGATIVE = "lease_ttl_non_negative"
    """`lease_ttl` is not negative."""
    DISCARD_TTL_NON_NEGATIVE = "discard_ttl_non_negative"
    """`discard_ttl` is not negative."""
    DEAD_LETTER_TTL_NON_NEGATIVE = "dead_letter_ttl_non_negative"
    """`dead_letter_ttl` is not negative."""


@dataclass(frozen=True)
class TraceContext:
    """A trace context to send with a payload. It is carried as it is, and nothing checks it.

    A lone surrogate is a `UnicodeEncodeError`, because the text is carried as UTF-8.
    """

    traceparent: str
    tracestate: str | None = None

    def __post_init__(self) -> None:
        state = "" if self.tracestate is None else self.tracestate
        if not (isinstance(self.traceparent, str) and isinstance(state, str)):
            raise TypeError("traceparent must be a str, and tracestate a str or None")
        str.encode(self.traceparent)
        str.encode(state)


@dataclass(frozen=True)
class Discard:
    """A version that lost on rank, as a board keeps it."""

    pocket_key: str
    record_key: str
    rank: int
    payload: bytes
    trace_context: TraceContext | None
    reason: ShedReason
    shed_at: datetime
    """When it was shed, by the board's time."""
    expires_at: datetime
    """`shed_at` and the board's `discard_ttl`. One after the year 9999 reads as `datetime.max`."""
