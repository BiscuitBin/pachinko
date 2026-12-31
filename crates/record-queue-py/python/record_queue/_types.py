"""The values a queue answers with."""

from dataclasses import dataclass
from enum import Enum


class Outcome(Enum):
    """What an accepted publish did."""

    NEW_KEY = "new_key"
    """The key had no record, so the version made one."""
    SUPERSEDED = "superseded"
    """The rank was higher than the stored one, so the version replaced it."""
    STALE = "stale"
    """The rank was lower than the stored one, so the version was shed."""


class ShedReason(Enum):
    """Why a version was shed."""

    SUPERSEDED = "superseded"
    """A version with a higher rank replaced it."""
    STALE = "stale"
    """It arrived with a rank below the stored one."""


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
class Published[T]:
    """The answer to an accepted publish."""

    outcome: Outcome
    shed: Shed[T] | None
    """The version the publish shed, if any. The queue keeps no copy."""
