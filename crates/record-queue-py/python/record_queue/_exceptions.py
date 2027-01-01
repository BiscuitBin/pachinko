"""The exceptions this package defines."""

import traceback
from collections.abc import Iterable
from typing import Any

from record_queue._types import Shed


class RecordQueueError(Exception):
    """Base class for public record queue errors."""


class Refusal(RecordQueueError):
    """A refused call, which changed nothing."""


class RankOutOfRange(Refusal):
    """The rank does not fit in a signed 64-bit integer."""


class EqualRank(Refusal):
    """The rank equals the newest stored rank of the key or, when the key has no record, its
    remembered rank."""


class AlreadyHeld(Refusal):
    """The queue already has an open held set."""


class HeldSetEnded(Refusal):
    """The held set has ended."""


class RecordNotHeld(Refusal):
    """The held set does not hold the key."""


class MarkConflict(Refusal):
    """The held record already has the other mark."""


class HeldSetOpen(Refusal):
    """The held set is still open, so it has no result yet."""


class OnShedFailed(RecordQueueError):
    """One or more `on_shed` calls raised an `Exception`. The queue change stands."""

    def __init__(self, failures: Iterable[tuple[Shed[Any], Exception]]) -> None:
        self.failures: tuple[tuple[Shed[Any], Exception], ...] = tuple(failures)
        super().__init__(f"on_shed failed for {len(self.failures)} shed version(s)")
        for shed, error in self.failures:
            detail = "".join(traceback.format_exception_only(error)).rstrip()
            self.add_note(f"{shed.key!r}@{shed.rank}: {detail}")

    def __reduce__(self) -> tuple[object, ...]:
        return type(self), (self.failures,), self.__dict__
