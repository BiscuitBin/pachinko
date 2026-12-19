"""The refusals: one exception class per kind, under one base class.

A refusal is the answer to a trigger no rule accepts. It changes nothing: the
apply step raises it before it commits any part of the outcome. A refusal is
never a defect. Defects, which say the double or the specification is wrong,
are `rules.GuardOverlap`, `rules.Defect` and `invariants.InvariantsBroken`.
"""

from .model import rank_text, value_text


class Refusal(Exception):
    """A trigger the specification's rules do not accept; nothing changed."""


class ConfigRefused(Refusal):
    """A start whose config breaks one or more bounds (`StartRefusals`); no queue is made.

    `invariants` names every broken bound, in the specification's declared order.
    `not_whole` gives each field whose value is not a whole number, with that
    value, in the same order: the message names them after the bounds, and
    nothing else keeps them (spec note N09).
    """

    def __init__(self, invariants: tuple[str, ...], not_whole: tuple[tuple[str, object], ...] = ()) -> None:
        detail = "; ".join(f"{field} is {value_text(value)}, not a whole number" for field, value in not_whole)
        super().__init__(f"the config breaks {', '.join(invariants)}" + (f" ({detail})" if detail else ""))
        self.invariants = invariants


class RankOutOfRange(Refusal):
    """A publish whose rank is outside the signed 64-bit range (`PublishRefusals`)."""

    def __init__(self, pocket_key: str, record_key: str, rank: int) -> None:
        super().__init__(f"{pocket_key!r}/{record_key!r}: rank {rank_text(rank)} is outside signed 64-bit range")
        self.pocket_key = pocket_key
        self.record_key = record_key
        self.rank = rank


class InvalidRecordName(Refusal):
    """A publish whose `(pocket_key, record_key)` breaks `valid_record_name` (`PublishRefusals`, decision 0030)."""

    def __init__(self, pocket_key: str, record_key: str) -> None:
        super().__init__(f"invalid record name (pocket {pocket_key!r}, record {record_key!r})")
        self.pocket_key = pocket_key
        self.record_key = record_key


class EqualRank(Refusal):
    """A publish at the stored rank of its key (`PublishRefusals`, decision 0025; N11)."""

    def __init__(self, pocket_key: str, record_key: str, rank: int) -> None:
        super().__init__(f"{pocket_key!r}/{record_key!r} already stores rank {rank}")
        self.pocket_key = pocket_key
        self.record_key = record_key
        self.rank = rank


class PullRefused(Refusal):
    """A pull no Pull rule answers (spec note N14).

    The four Pull rules leave no gap in any state that holds the invariants,
    so `Queue` never raises this; it is the Pull table's answer when no guard
    holds, as shared rule 4 asks of every action's table.
    """

    def __init__(self, consumer_id: str) -> None:
        super().__init__(f"no Pull rule answers a pull by {consumer_id!r}")
        self.consumer_id = consumer_id


class LeaseNotActive(Refusal):
    """An action naming a lease id no active lease holds (`LeaseActionRefusals`, decision 0025; N20).

    `action` names the trigger, such as "Renew". An ended lease and an id
    never issued share this refusal; nothing in the contract distinguishes
    them.
    """

    def __init__(self, action: str, consumer_id: str, lease_id: int) -> None:
        super().__init__(f"{action} by {consumer_id!r}: lease {lease_id!r} is not active")
        self.action = action
        self.consumer_id = consumer_id
        self.lease_id = lease_id


class LeaseNotYours(Refusal):
    """An action naming an active lease held by another consumer (`LeaseActionRefusals`, decision 0025; N20).

    `action` names the trigger, such as "Renew". Checked after
    `LeaseNotActive`: an ended lease of another consumer meets
    `LeaseNotActive`, not `LeaseNotYours`.
    """

    def __init__(self, action: str, consumer_id: str, lease_id: int) -> None:
        super().__init__(f"{action} by {consumer_id!r}: lease {lease_id!r} is not theirs")
        self.action = action
        self.consumer_id = consumer_id
        self.lease_id = lease_id


class RecordNotHeld(Refusal):
    """A mark naming a `(pocket_key, record_key)` pair its lease does not hold (`LeaseActionRefusals`, decisions 0025 and 0030; N21).

    The lease is active and the consumer's, but either `pocket_key` is not the
    lease's pocket or `Record{pocket: lease.pocket, key: record_key}` does not
    exist or is queued, so no Ack or Nack rule answers.
    """

    def __init__(self, action: str, consumer_id: str, lease_id: int, pocket_key: str, record_key: str) -> None:
        super().__init__(
            f"{action} by {consumer_id!r} under lease {lease_id!r}: "
            f"record {record_key!r} in pocket {pocket_key!r} is not held"
        )
        self.action = action
        self.consumer_id = consumer_id
        self.lease_id = lease_id
        self.pocket_key = pocket_key
        self.record_key = record_key


class MarkConflict(Refusal):
    """An ack of a nacked record or a nack of an acked one (`LeaseActionRefusals`, decisions 0025 and 0030; N21).

    Under the caller's own active lease, the first mark stands and no rule
    covers the other of the two, so the action is refused. Carries only
    what the caller sent, never the standing mark.
    """

    def __init__(self, action: str, consumer_id: str, lease_id: int, pocket_key: str, record_key: str) -> None:
        super().__init__(
            f"{action} by {consumer_id!r} under lease {lease_id!r}: "
            f"record {record_key!r} in pocket {pocket_key!r} is already marked the other way"
        )
        self.action = action
        self.consumer_id = consumer_id
        self.lease_id = lease_id
        self.pocket_key = pocket_key
        self.record_key = record_key


class ReleaseRefused(Refusal):
    """A release of an active lease of the consumer's that no Release rule answers (N26).

    Both release rules also require the lease's pocket to be leased, which
    `UnleasedHasNoActiveLease` makes true of every active lease, so `Queue`
    never raises this; it is the Release table's answer once the lease is
    not fenced, as `PullRefused` is the Pull table's.
    """

    def __init__(self, consumer_id: str, lease_id: int) -> None:
        super().__init__(f"no Release rule answers a release of {lease_id!r} by {consumer_id!r}")
        self.consumer_id = consumer_id
        self.lease_id = lease_id
