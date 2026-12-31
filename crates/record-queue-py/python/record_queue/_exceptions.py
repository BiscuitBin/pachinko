"""The exceptions this package defines."""


class RecordQueueError(Exception):
    """The base of every exception this package defines."""


class Refusal(RecordQueueError):
    """A refused call, which changed nothing.

    A refused publish carries its key as the only argument.
    """


class RankOutOfRange(Refusal):
    """The rank does not fit in a signed 64-bit integer."""


class EqualRank(Refusal):
    """The rank equals the stored rank of the key."""
