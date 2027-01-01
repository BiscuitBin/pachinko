"""The values a queue answers with."""

from dataclasses import dataclass
from enum import Enum


class RankMemory(Enum):
    """Which ranks a queue remembers of the keys that left it."""

    EVERY_KEY = "every_key"
    """The last rank of every key, for as long as the queue exists. Its size has no limit."""


class Outcome(Enum):
    """What an accepted publish did."""

    NEW_KEY = "new_key"
    """The key had no record, so the version made one. The queue may remember a lower rank of the
    key from before."""
    SUPERSEDED = "superseded"
    """The rank was higher than the newest stored one. The version replaced that one, or waits
    behind it if it is held."""
    STALE = "stale"
    """The rank was lower than the stored one or, when the key had no record, the remembered one.
    The version was shed."""


class ShedReason(Enum):
    """Why a version was shed."""

    SUPERSEDED = "superseded"
    """A version with a higher rank replaced it."""
    STALE = "stale"
    """It arrived with a rank below the stored one or, when its key had no record, the remembered
    one."""
    NACKED = "nacked"
    """It was nacked, and its held set ended."""


class Mark(Enum):
    """What has been said of a held record."""

    UNSETTLED = "unsettled"
    """Nothing yet."""
    ACKED = "acked"
    """Its held version is consumed when the held set ends."""
    NACKED = "nacked"
    """Its held version is shed when the held set ends."""


@dataclass(frozen=True)
class Shed[T]:
    """A stale version, or a stored version removed without being acked."""

    key: str
    rank: int
    payload: T
    reason: ShedReason
    note: object
    """The note given with a nack. `None` for every other reason."""


@dataclass(frozen=True)
class Ended[T]:
    """The versions a held set shed when it ended, oldest record first."""

    dead_letters: tuple[Shed[T], ...]
    """The nacked versions."""
    superseded: tuple[Shed[T], ...]
    """The unsettled versions that a newer one was waiting behind."""


@dataclass(frozen=True)
class Published[T]:
    """The answer to an accepted publish."""

    outcome: Outcome
    shed: Shed[T] | None
    """The version the publish shed, if any. The queue keeps no copy."""
