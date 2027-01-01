"""PROTOTYPE, throwaway. The layer above the pockets: `Queue`, and the leases that it checks first.

Run `just prototype-scenarios`. The rules are those of `docs/specs/pachinko.allium`.

Left out, because no scenario needs it: record names, the range of a rank, the largest batch, renew,
the decay of shed versions, and refusing a bad configuration.
"""

from dataclasses import dataclass

from pocket import CountingPocket, Pocket, PocketQueue
from ranks import NoRanks, OwnRanks, RankStore, View
from records import Published, Refused, Shed


@dataclass
class Lease:
    id: int
    consumer: str
    pocket_key: str
    expires_at: int


class Leases:
    """Who holds which pocket, and until when. Time comes in as a plain number."""

    def __init__(self) -> None:
        self.active: dict[int, Lease] = {}
        self.last_lease_id = 0
        self.expiries: dict[str, int] = {}
        """Question 1: lease expiries in a row, by pocket key. Outlives each lease."""

    def grant(self, consumer: str, pocket_key: str, expires_at: int) -> Lease:
        self.last_lease_id += 1
        lease = Lease(self.last_lease_id, consumer, pocket_key, expires_at)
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

    def count_expiry(self, pocket_key: str) -> int:
        self.expiries[pocket_key] = self.expiries.get(pocket_key, 0) + 1
        return self.expiries[pocket_key]

    def reset_expiries(self, pocket_key: str) -> None:
        self.expiries.pop(pocket_key, None)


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


class Queue:
    """The deployment's queue. Only this part calls the others, and only it reads the time."""

    pocket_kind = Pocket  # `questions.py` tries others

    def __init__(
        self,
        *,
        lease_ttl: int = 30,
        max_consecutive_expiries: int = 3,
        count_on: str = "leases",  # question 1: or "pocket"
        ranks: str = "a",  # question 9: or "b" or "c"
    ) -> None:
        self.lease_ttl = lease_ttl
        self.max_consecutive_expiries = max_consecutive_expiries
        self.count_on = count_on
        self.ranks = ranks
        self.rank_store = RankStore()  # layouts b and c
        self.pockets: dict[str, Pocket] = {}
        self.pocket_queue = PocketQueue()
        self.leases = Leases()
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
            self._reset_expiries(pocket)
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
        self._end_lease(lease, lapsed=False)
        return self.pockets[lease.pocket_key].state

    def tick(self, now: int) -> list[int]:
        """Lapse every lease that is due. Returns their ids, in order."""
        self.latest = max(now, self.latest)
        due = self.leases.due(self.latest)
        for lease in due:
            self._end_lease(lease, lapsed=True)
        return [lease.id for lease in due]

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> None:
        """Question 3. One call ends the hold and says where the pocket stands afterwards."""
        pocket = self.pockets[lease.pocket_key]
        held = pocket.records.held()  # only layout b needs it
        lent = self._lent_ranks(pocket.key)
        if isinstance(pocket, CountingPocket):
            # The pocket compares its count with the limit, which it has to be given.
            if lapsed:
                shed = pocket.lapse(self.max_consecutive_expiries, lent)
            else:
                shed = pocket.release(self.next_position, lent)
        else:
            # This queue compares the count with the limit. The pocket only hears where to stand.
            if not lapsed:
                self.leases.reset_expiries(pocket.key)
                position = self.next_position
            elif self.leases.count_expiry(pocket.key) < self.max_consecutive_expiries:
                position = pocket.position
            else:
                position = None
            shed = pocket.end_hold(position, lent)
        if pocket.position == self.next_position:
            self._take_position()  # a release that left records
        if pocket.position is not None:
            self.pocket_queue.add(pocket)
        del self.leases.active[lease.id]
        for version in shed:
            self._keep_shed(pocket.key, version, self.latest, lease.consumer)
        if self.ranks == "b":  # `end` does not say which acked keys left, so compare
            for key, version in held.items():
                if key not in pocket.records.records:
                    self.rank_store.view(pocket.key).remember(key, version.rank)

    def _publish_record(self, pocket: Pocket, key: str, rank: int) -> Published:
        if self.ranks == "b" and key not in pocket.records.records:
            # Layout b: this queue judges a key that left, by the record queue's own rule.
            last = self.rank_store.view(pocket.key).last_rank(key)
            if last is not None and rank == last:
                raise Refused("equal_rank")
            if last is not None and rank < last:
                return Published("stale", Shed(key, rank, None, "stale"))
        lent = self._lent_ranks(pocket.key)
        return pocket.publish(key, rank, self.next_position, None, lent)

    def _lent_ranks(self, pocket_key: str) -> View | None:
        """Layout c: made for one call, and dropped after it."""
        return self.rank_store.view(pocket_key) if self.ranks == "c" else None

    def _new_pocket(self, key: str, position: int) -> Pocket:
        memory = OwnRanks() if self.ranks == "a" else NoRanks()
        kind = CountingPocket if self.count_on == "pocket" else self.pocket_kind
        pocket = self.pockets[key] = kind(key, position, memory)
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
        self._reset_expiries(self.pockets[lease.pocket_key])

    def _reset_expiries(self, pocket: Pocket) -> None:
        if self.count_on == "leases":
            self.leases.reset_expiries(pocket.key)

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
