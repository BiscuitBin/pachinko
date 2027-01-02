"""The exceptions of this package. The native module raises the refusals by their names."""


class LibpachinkoError(Exception):
    """The base class of every exception here."""


class Refusal(LibpachinkoError):
    """A pocket refused a call, and changed nothing."""


class RankOutOfRange(Refusal):
    """The rank does not fit in a signed 64-bit integer."""


class NumberOutOfRange(Refusal):
    """The number, or the one after it that the call could need, does not fit in a signed 64-bit
    integer."""


class EqualRank(Refusal):
    """The rank equals the newest one of the record or, if the key has no record, the rank at which
    it last left."""


class PocketNotClaimable(Refusal):
    """The pocket is idle or parked, so it hands out no records."""


class NotHeld(Refusal):
    """The pocket has no open hold."""


class RecordNotHeld(Refusal):
    """The pocket has an open hold, but does not hold this record."""


class MarkConflict(Refusal):
    """The held record already has the other mark."""
