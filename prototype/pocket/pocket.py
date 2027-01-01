"""PROTOTYPE, throwaway. The pocket and the pocket queue.

Neither knows a lease, a consumer or a clock. Every number they are given comes from the outer
queue's one counter.
"""

from heapq import heappop, heappush

from records import Published, RecordQueue, Shed


class Pocket:
    """A key, a place in the pocket order, and a record queue.

    Question 9, layout c: `publish` and the end of a hold are also `lent` a view of the remembered
    ranks. The pocket only passes it on, and keeps none. In layouts a and b it is `None`.
    """

    def __init__(self, key: str, position: int, memory) -> None:
        self.key = key
        self.position: int | None = position  # None while idle or parked
        self.parked = False  # stored, because a pocket that parks with no records looks idle
        self.records = RecordQueue(memory)

    @property
    def state(self) -> str:
        """Worked out, not stored. `held` is what the specification calls `leased` today."""
        if self.parked:
            return "parked"
        if self.records.held():
            return "held"
        return "queued" if self.records.records else "idle"

    def publish(self, key: str, rank: int, arrival: int, payload: object, lent=None) -> Published:
        return self.records.publish(key, rank, arrival, payload, lent)

    def revive(self, position: int) -> None:
        """Join the pocket order again. Separate from `publish`: the record's number comes first."""
        self.position, self.parked = position, False

    def pull(self, limit: int) -> list[tuple[str, int, object]]:
        return self.records.pull(limit)

    def ack(self, key: str) -> None:
        self.records.mark(key, "acked")

    def nack(self, key: str, note: object) -> None:
        self.records.mark(key, "nacked", note)

    def end_hold(self, position: int | None, lent=None) -> list[Shed]:
        """End the hold, then stand at `position` if records are left.

        With none left the pocket idles. With `None` it parks, whether records are left or not.
        """
        shed = self.records.end(lent)
        self.parked = position is None
        self.position = position if self.records.records else None
        return shed


class CountingPocket(Pocket):
    """Question 1, the other answer: the pocket counts the lease expiries in a row itself.

    It resets the count by itself, but `end_hold` no longer says enough: the pocket has to be told
    how its hold ended. So a lease idea, the lapse, comes back into the pocket.
    """

    consecutive_expiries = 0

    def revive(self, position: int) -> None:
        super().revive(position)
        self.consecutive_expiries = 0

    def ack(self, key: str) -> None:
        super().ack(key)
        self.consecutive_expiries = 0

    def nack(self, key: str, note: object) -> None:
        super().nack(key, note)
        self.consecutive_expiries = 0

    def release(self, position: int, lent=None) -> list[Shed]:
        self.consecutive_expiries = 0
        return self.end_hold(position, lent)

    def lapse(self, max_consecutive_expiries: int, lent=None) -> list[Shed]:
        self.consecutive_expiries += 1
        parks = self.consecutive_expiries >= max_consecutive_expiries
        return self.end_hold(None if parks else self.position, lent)


class PocketQueue:
    """The order of the pockets that can be claimed now, smallest position first.

    `Pocket.position` is the truth, and this is only an index of it. A claim takes the pocket out, so
    a held pocket is never skipped over: it is not here. A lapse puts it back at the position that it
    kept. A pocket leaves only from the front, so a heap does, at O(log N) for each step.
    """

    def __init__(self) -> None:
        self.heap: list[tuple[int, str]] = []

    def add(self, pocket: Pocket) -> None:
        heappush(self.heap, (pocket.position, pocket.key))

    def take_front(self) -> str | None:
        """The key of the first pocket, which leaves the order."""
        return heappop(self.heap)[1] if self.heap else None
