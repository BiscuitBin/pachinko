"""The exceptions of this package. The native module raises most refusals by their names."""

from libpachinko._types import ConfigBound


class LibpachinkoError(Exception):
    """The base class of every exception here."""


class Refusal(LibpachinkoError):
    """A pocket or a board refused a call, and changed nothing."""


class RankOutOfRange(Refusal):
    """The rank does not fit in a signed 64-bit integer."""


class NumberOutOfRange(Refusal):
    """The number, or the one after it that the call could need, does not fit in a signed 64-bit
    integer."""


class EqualRank(Refusal):
    """The rank equals the newest one of the record or, if the key has no record, the rank at which
    it last left the pocket."""


class PocketNotClaimable(Refusal):
    """The pocket is idle or parked, so it hands out no records."""


class NotHeld(Refusal):
    """The pocket has no open hold."""


class RecordNotHeld(Refusal):
    """The pocket has an open hold, but does not hold this record."""


class MarkConflict(Refusal):
    """The held record already has the other mark."""


class InvalidRecordName(Refusal):
    """The pocket key and the record key name no record. The text says which rule they break."""


class ConfigRefused(Refusal):
    """The settings of a board break a bound."""

    broken_bounds: tuple[ConfigBound, ...]
    """Every bound that they break, in the order of `ConfigBound`."""

    def __init__(self, broken_bounds: tuple[ConfigBound, ...]) -> None:
        super().__init__(broken_bounds)
        self.broken_bounds = broken_bounds

    def __str__(self) -> str:
        return f"the settings break {', '.join(bound.name for bound in self.broken_bounds)}"
