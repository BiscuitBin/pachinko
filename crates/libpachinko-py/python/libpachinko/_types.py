"""The values that a pocket takes and answers with."""

from dataclasses import dataclass
from enum import Enum


class RankMemory(Enum):
    """Which ranks a pocket remembers of the keys that leave it."""

    EVERY_KEY = "every_key"
    """The rank at which each key last left, for as long as the pocket exists. No limit bounds how
    many."""


class Outcome(Enum):
    """What an accepted publish did to the record."""

    NEW_KEY = "new_key"
    """It made the record, because the key had none."""
    SUPERSEDED = "superseded"
    """It raised the record: the version replaced a lower one, or waits behind the held one."""
    STALE = "stale"
    """Nothing. The version was shed, because its rank was too low."""


class ShedReason(Enum):
    """Why a pocket let go of a version that nobody acked."""

    SUPERSEDED = "superseded"
    """A version with a higher rank took over."""
    STALE = "stale"
    """It was published at a rank below the newest one of the record or, if the key had no record,
    below the one at which it last left."""
    NACKED = "nacked"
    """It was nacked when its hold ended."""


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
