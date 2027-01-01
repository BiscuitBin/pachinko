"""PROTOTYPE, throwaway. The pocket and the pocket queue.

Neither knows a lease, a consumer or a clock. Every number they are given comes from the board's one
counter.
"""

from heapq import heappop, heappush

from ranks import Ranks
from records import Published, RecordQueue, Shed

KEEP, PARK = "keep", "park"


class Pocket:
    """A key, a place in the pocket order, and a record queue.

    `publish` and `end_hold` are lent the pocket's remembered ranks. The pocket passes them on to its
    record queue, and keeps nothing of them.
    """

    def __init__(self, key: str, position: int) -> None:
        self.key = key
        self.position: int | None = position  # None while idle or parked
        self.parked = False  # stored, because a pocket that parks with no records looks idle
        self.records = RecordQueue()

    @property
    def state(self) -> str:
        """Worked out, except for `parked`."""
        if self.parked:
            return "parked"
        if self.records.held():
            return "held"
        return "queued" if self.records.records else "idle"

    def publish(self, key: str, rank: int, arrival: int, payload: object, ranks: Ranks) -> Published:
        return self.records.publish(key, rank, arrival, payload, ranks)

    def revive(self, position: int) -> None:
        """Join the pocket order again. Separate from `publish`: the record's number comes first."""
        self.position, self.parked = position, False

    def pull(self, limit: int) -> list[tuple[str, int, object]]:
        return self.records.pull(limit)

    def ack(self, key: str) -> None:
        self.records.mark(key, "acked")

    def nack(self, key: str, note: object) -> None:
        self.records.mark(key, "nacked", note)

    def end_hold(self, place: int | str, ranks: Ranks) -> tuple[str, list[Shed]]:
        """End the hold, then `KEEP` the place in the order, move to the number given, or `PARK`.

        Answers what became of the pocket, and the shed versions. With no records left the pocket
        idles instead of keeping or moving. It parks whether records are left or not.
        """
        shed = self.records.end(ranks)
        self.parked = place == PARK
        if self.parked or not self.records.records:
            self.position = None
        elif place != KEEP:
            self.position = place
        return self.state, shed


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
