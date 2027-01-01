"""PROTOTYPE, throwaway. The board: the layer above the pockets, with the leases that it checks first.

Run `just prototype-scenarios`. The rules are those of `docs/specs/pachinko.allium`.

Left out, because no scenario needs it: record names, the range of a rank, the largest batch, renew,
the decay of shed versions, and refusing a bad configuration.
"""

from dataclasses import dataclass

from pocket import KEEP, PARK, Pocket, PocketQueue
from ranks import RankStore
from records import Published, Refused, Shed


@dataclass
class Lease:
    id: int
    consumer: str
    pocket_key: str
    expires_at: int
    expiries: int = 0
    """Lease expiries in a row before this lease. An ack or a nack sets it to 0."""


class Leases:
    """Who holds which pocket, and until when. Time comes in as a plain number.

    The count of expiries in a row is on the lease while the pocket is leased. Between two leases it is
    in `waiting`, which holds only pockets that wait in line after a lapse. A pocket that is released,
    idles or parks leaves nothing here, so a revival has nothing to clear.
    """

    def __init__(self) -> None:
        self.active: dict[int, Lease] = {}
        self.last_lease_id = 0
        self.waiting: dict[str, int] = {}

    def grant(self, consumer: str, pocket_key: str, expires_at: int) -> Lease:
        self.last_lease_id += 1
        expiries = self.waiting.pop(pocket_key, 0)
        lease = Lease(self.last_lease_id, consumer, pocket_key, expires_at, expiries)
        self.active[lease.id] = lease
        return lease

    def of(self, consumer: str) -> Lease | None:
        return next((e for e in self.active.values() if e.consumer == consumer), None)

    def check(self, lease_id: int, consumer: str) -> Lease:
        lease = self.active.get(lease_id)
        if lease is None:
            raise Refused("lease_not_active")
        if lease.consumer != consumer:
            raise Refused("lease_not_yours")
        return lease

    def due(self, at: int) -> list[Lease]:
        """Earliest `expires_at` first, then in the order they were granted."""
        found = [lease for lease in self.active.values() if lease.expires_at <= at]
        return sorted(found, key=lambda lease: (lease.expires_at, lease.id))

    def end(self, lease: Lease, *, waits_after_lapse: bool) -> None:
        del self.active[lease.id]
        if waits_after_lapse:
            self.waiting[lease.pocket_key] = lease.expiries + 1


@dataclass(frozen=True)
class Batch:
    lease_id: int
    pocket_key: str
    expires_at: int
    records: list[tuple[str, int, object]]


@dataclass(frozen=True)
class DeadLetter:
    pocket_key: str
    key: str
    rank: int
    nacked_by: str  # only the lease knows
    nacked_at: int  # came back as the note of the nack


@dataclass(frozen=True)
class Discard:
    pocket_key: str
    key: str
    rank: int
    reason: str
    shed_at: int


class Board:
    """The top of the deployment. Only this part calls the others, and only it reads the time."""

    pocket_kind = Pocket  # `compared.py` and `questions.py` try others

    def __init__(self, *, lease_ttl: int = 30, max_consecutive_expiries: int = 3) -> None:
        self.lease_ttl = lease_ttl
        self.max_consecutive_expiries = max_consecutive_expiries
        self.pockets: dict[str, Pocket] = {}
        self.pocket_queue = PocketQueue()
        self.leases = Leases()
        self.ranks = RankStore()
        self.next_position = 0  # the one counter, for pockets and records
        self.latest = 0
        self.discards: list[Discard] = []
        self.dead_letters: list[DeadLetter] = []

    def publish(self, pocket_key: str, key: str, rank: int, now: int = 0) -> str:
        pocket = self.pockets.get(pocket_key)
        created = pocket is None
        if pocket is None:
            pocket = self._new_pocket(pocket_key, self._take_position())  # before its first record
        answer = self._publish_record(pocket, key, rank)  # offered the next number
        if answer.used_arrival:
            self._take_position()
        if answer.outcome != "stale" and pocket.position is None:  # idle or parked
            pocket.revive(self._take_position())  # after its record
            self.pocket_queue.add(pocket)
        if answer.shed:
            self.latest = max(now, self.latest)
            self._keep_shed(pocket_key, answer.shed, self.latest)
        return "created" if created else answer.outcome

    def pull(self, consumer: str, limit: int, now: int) -> Batch | None:
        """More of the pocket that `consumer` has, or else the front pocket. `None` if neither."""
        at = max(now, self.latest)
        lease = self.leases.of(consumer)
        if lease is None:
            pocket_key = self.pocket_queue.take_front() if limit >= 1 else None
            if pocket_key is None:
                return None
            lease = self.leases.grant(consumer, pocket_key, at)
        self._extend(lease, at)
        records = self.pockets[lease.pocket_key].pull(limit)
        return Batch(lease.id, lease.pocket_key, lease.expires_at, records)

    def ack(self, consumer: str, lease_id: int, pocket_key: str, key: str, now: int) -> None:
        lease = self._check(consumer, lease_id, pocket_key)
        self.pockets[pocket_key].ack(key)
        self._marked(lease, now)

    def nack(self, consumer: str, lease_id: int, pocket_key: str, key: str, now: int) -> None:
        lease = self._check(consumer, lease_id, pocket_key)
        self.pockets[pocket_key].nack(key, note=max(now, self.latest))
        self._marked(lease, now)

    def release(self, consumer: str, lease_id: int, now: int) -> str:
        """Returns what became of the pocket: queued or idle."""
        lease = self.leases.check(lease_id, consumer)
        self.latest = max(now, self.latest)
        return self._end_lease(lease, lapsed=False)

    def tick(self, now: int) -> list[int]:
        """Lapse every lease that is due. Returns their ids, in order."""
        self.latest = max(now, self.latest)
        due = self.leases.due(self.latest)
        for lease in due:
            self._end_lease(lease, lapsed=True)
        return [lease.id for lease in due]

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> str:
        """One call ends the hold and places the pocket. Its answer decides what happens here."""
        pocket = self.pockets[lease.pocket_key]
        if not lapsed:
            place = self.next_position
        else:
            place = PARK if self._parks(lease) else KEEP
        fate, shed = pocket.end_hold(place, self.ranks.of(pocket.key))
        self.leases.end(lease, waits_after_lapse=lapsed and fate == "queued")
        if fate == "queued":
            self.pocket_queue.add(pocket)
            if not lapsed:
                self._take_position()  # the pocket moved to the number that it was offered
        for version in shed:
            self._keep_shed(pocket.key, version, self.latest, lease.consumer)
        return fate

    def _parks(self, lease: Lease) -> bool:
        """Whether the lapse of this lease reaches the limit."""
        return lease.expiries + 1 >= self.max_consecutive_expiries

    def _publish_record(self, pocket: Pocket, key: str, rank: int) -> Published:
        return pocket.publish(key, rank, self.next_position, None, self.ranks.of(pocket.key))

    def _new_pocket(self, key: str, position: int) -> Pocket:
        pocket = self.pockets[key] = self.pocket_kind(key, position)
        self.pocket_queue.add(pocket)
        return pocket

    def _check(self, consumer: str, lease_id: int, pocket_key: str) -> Lease:
        """Every refusal that needs no pocket."""
        lease = self.leases.check(lease_id, consumer)
        if lease.pocket_key != pocket_key:
            raise Refused("record_not_held")
        return lease

    def _marked(self, lease: Lease, now: int) -> None:
        self._extend(lease, max(now, self.latest))
        lease.expiries = 0

    def _extend(self, lease: Lease, at: int) -> None:
        self.latest, lease.expires_at = at, at + self.lease_ttl

    def _take_position(self) -> int:
        self.next_position += 1
        return self.next_position - 1

    def _keep_shed(self, pocket_key: str, shed: Shed, at: int, consumer: str = "") -> None:
        if shed.reason == "nacked":
            letter = DeadLetter(pocket_key, shed.key, shed.rank, consumer, shed.note)
            self.dead_letters.append(letter)
        else:
            self.discards.append(Discard(pocket_key, shed.key, shed.rank, shed.reason, at))
