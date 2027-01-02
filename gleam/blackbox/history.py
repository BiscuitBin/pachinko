"""The record of a run with several consumers, and the rules that it must obey.

Time is the client's monotonic clock, in seconds. A lease counts as live from the moment
that its first pull was answered until the first release of it was sent: before and after
that, the client cannot know. Leases are ordered by their id, not by the arrival of
replies.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise

Key = tuple[str, str]  # pocket key, record key


@dataclass(frozen=True)
class Pull:
    """One answered pull: the lease, and the records that this pull handed out."""

    lease: str
    pocket: str
    consumer: str
    sent: float
    answered: float
    records: tuple[tuple[str, int, str], ...]  # record key, rank, payload


@dataclass(frozen=True)
class Settle:
    """An accepted ack or nack."""

    lease: str
    pocket: str
    key: str


@dataclass(frozen=True)
class Release:
    """An accepted release."""

    lease: str
    sent: float


@dataclass(frozen=True)
class Publish:
    """An answered publish. `outcome` is the service's word for it."""

    pocket: str
    key: str
    rank: int
    payload: str
    outcome: str


@dataclass(frozen=True)
class Lease:
    id: str
    pocket: str
    consumer: str
    first_sent: float
    live_from: float
    live_until: float


STORED = frozenset({"created", "new_key", "superseded"})


def faults(
    pulls: list[Pull], settles: list[Settle], releases: list[Release], publishes: list[Publish]
) -> list[str]:
    """Every broken rule that the record shows, in words. Empty for a good run."""
    leases, found = _leases(pulls, releases)
    found += _overlaps(leases)
    found += _falling_ids(leases)
    found += _bad_ranks(pulls, settles)
    found += _bad_publishes(publishes)
    found += _unknown_records(pulls, publishes)
    found += _lost_records(pulls, settles, publishes)
    return found


def _leases(pulls: list[Pull], releases: list[Release]) -> tuple[list[Lease], list[str]]:
    """The leases in the order of their ids. One id names one pocket and one consumer."""
    by_id: dict[str, list[Pull]] = defaultdict(list)
    for pull in pulls:
        by_id[pull.lease].append(pull)
    ends = {release.lease: release.sent for release in releases}
    found = []
    if len(ends) != len(releases):
        found.append("a lease was released twice")
    leases = []
    for lease_id, its_pulls in sorted(by_id.items()):
        owners = {(pull.pocket, pull.consumer) for pull in its_pulls}
        if len(owners) != 1:
            found.append(f"lease {lease_id} names more than one owner: {sorted(owners)}")
        pocket, consumer = min(owners)
        leases.append(
            Lease(
                lease_id,
                pocket,
                consumer,
                min(pull.sent for pull in its_pulls),
                min(pull.answered for pull in its_pulls),
                ends.get(lease_id, float("inf")),
            )
        )
    return leases, found


def _overlaps(leases: list[Lease]) -> list[str]:
    """OneActiveLeasePerPocket and OneActiveLeasePerConsumer."""
    found = []
    for what in ("pocket", "consumer"):
        groups: dict[str, list[Lease]] = defaultdict(list)
        for lease in leases:
            if lease.live_from < lease.live_until:
                groups[getattr(lease, what)].append(lease)
        for name, group in groups.items():
            group.sort(key=lambda lease: lease.live_from)
            latest = group[0]
            for lease in group[1:]:
                if lease.live_from < latest.live_until:
                    found.append(f"{what} {name} has two live leases: {latest.id}, {lease.id}")
                latest = max(latest, lease, key=lambda lease: lease.live_until)
    return found


def _falling_ids(leases: list[Lease]) -> list[str]:
    """LeaseIdsNeverReused: a lease whose first pull was sent after another's was
    answered was granted later, so its id is higher."""
    found = []
    highest_later_start = float("-inf")
    for lease in leases:  # In the order of their ids.
        if lease.live_from < highest_later_start:
            found.append(f"lease {lease.id} was granted before one with a lower id")
        highest_later_start = max(highest_later_start, lease.first_sent)
    return found


def _bad_ranks(pulls: list[Pull], settles: list[Settle]) -> list[str]:
    """StrictlyIncreasingKeyRanks and OneVisitPerKeyPerLease. The same version may go out
    again only after a lease that ended without an ack or a nack for it."""
    settled = {(settle.lease, settle.pocket, settle.key) for settle in settles}
    handed: dict[Key, list[tuple[str, int, str]]] = defaultdict(list)
    for pull in pulls:
        for key, rank, payload in pull.records:
            handed[pull.pocket, key].append((pull.lease, rank, payload))
    found = []
    for (pocket, key), versions in handed.items():
        versions.sort()
        for (lease, rank, payload), (next_lease, next_rank, next_payload) in pairwise(versions):
            name = f"{pocket}/{key}"
            if lease == next_lease:
                found.append(f"{name} was handed out twice under lease {lease}")
            elif next_rank < rank:
                found.append(f"{name} went out at rank {next_rank} after {rank}")
            elif next_rank == rank and (lease, pocket, key) in settled:
                found.append(f"{name} went out again at rank {rank} after it was settled")
            elif next_rank == rank and payload != next_payload:
                found.append(f"{name} went out at rank {rank} with two payloads")
    return found


def _bad_publishes(publishes: list[Publish]) -> list[str]:
    """One publish creates a pocket, and one publish stores a rank of a key."""
    found = []
    created: dict[str, int] = defaultdict(int)
    stored: dict[tuple[str, str, int], int] = defaultdict(int)
    for publish in publishes:
        created[publish.pocket] += publish.outcome == "created"
        if publish.outcome in STORED:
            stored[publish.pocket, publish.key, publish.rank] += 1
    found += [
        f"{pocket} was created {count} times" for pocket, count in created.items() if count != 1
    ]
    found += [
        f"{version} was stored {count} times" for version, count in stored.items() if count > 1
    ]
    return found


def _unknown_records(pulls: list[Pull], publishes: list[Publish]) -> list[str]:
    """What goes out is a version that was stored, with its own payload."""
    stored = {
        (publish.pocket, publish.key, publish.rank, publish.payload)
        for publish in publishes
        if publish.outcome in STORED
    }
    return [
        f"{pull.pocket}/{key} went out at rank {rank} with a payload that was not stored"
        for pull in pulls
        for key, rank, payload in pull.records
        if (pull.pocket, key, rank, payload) not in stored
    ]


def _lost_records(pulls: list[Pull], settles: list[Settle], publishes: list[Publish]) -> list[str]:
    """NothingLostWhileHeld, for a run that went on until no pocket was in line: the
    highest rank of every key went out, and was settled."""
    highest: dict[Key, int] = {}
    for publish in publishes:
        key = publish.pocket, publish.key
        highest[key] = max(publish.rank, highest.get(key, publish.rank))
    settled = {(settle.lease, settle.pocket, settle.key) for settle in settles}
    finished = {
        (pull.pocket, key, rank)
        for pull in pulls
        for key, rank, _ in pull.records
        if (pull.lease, pull.pocket, key) in settled
    }
    return [
        f"{pocket}/{key}: rank {rank} was published and never settled"
        for (pocket, key), rank in highest.items()
        if (pocket, key, rank) not in finished
    ]
