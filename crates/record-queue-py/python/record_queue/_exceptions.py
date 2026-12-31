"""The exceptions this package defines."""


class RecordQueueError(Exception):
    """Base class for public record queue errors."""


class Refusal(RecordQueueError):
    """A refused call, which changed nothing."""


class RankOutOfRange(Refusal):
    """The rank does not fit in a signed 64-bit integer."""


class EqualRank(Refusal):
    """The rank equals the stored rank of the key."""
