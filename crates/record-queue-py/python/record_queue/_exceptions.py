"""The exceptions this package defines."""


class RecordQueueError(Exception):
    """Base class for public record queue errors."""


class Refusal(RecordQueueError):
    """A refused call, which changed nothing."""


class RankOutOfRange(Refusal):
    """The rank does not fit in a signed 64-bit integer."""


class EqualRank(Refusal):
    """The rank equals the newest stored rank of the key."""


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
