"""PROTOTYPE, throwaway. Answers that were not chosen, kept to compare the board with.

- Question 1: `CountsByPocketKey` counts as `docs/specs/pachinko.allium` does today.
- Question 9: `AsksForRanks` is layout b, and `LendsRanks` is layout c. The board itself is layout a.
"""

from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager

from board import Board, Lease
from pocket import Pocket
from records import Published, Refused, Shed


class CountsByPocketKey(Board):
    """One count for each pocket key, written wherever the specification writes the count.

    It decides by this count alone. An idle or parked pocket keeps its count until a revival.
    """

    def __init__(self, **settings) -> None:
        super().__init__(**settings)
        self.counts: dict[str, int] = {}

    def publish(self, pocket_key: str, key: str, rank: int, now: int = 0) -> str:
        waited = pocket_key not in self.pockets or self.pockets[pocket_key].position is not None
        answer = super().publish(pocket_key, key, rank, now)
        if not waited and self.pockets[pocket_key].position is not None:  # revived
            self.counts[pocket_key] = 0
        return answer

    def _marked(self, lease: Lease, now: int) -> None:
        super()._marked(lease, now)
        self.counts[lease.pocket_key] = 0

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> str:
        self.counts[lease.pocket_key] = self.counts.get(lease.pocket_key, 0) + 1 if lapsed else 0
        return super()._end_lease(lease, lapsed=lapsed)

    def _parks(self, lease: Lease) -> bool:
        return self.counts[lease.pocket_key] >= self.max_consecutive_expiries


class OneStore(Board):
    """Layouts b and c: one store remembers the ranks of every pocket, and the board owns it."""

    def __init__(self, **settings) -> None:
        super().__init__(**settings)
        self.ranks: defaultdict[str, dict[str, int]] = defaultdict(dict)


class AsksForRanks(OneStore):
    """Layout b: the board asks the store itself. So it repeats two rules of the record queue."""

    def _publish_record(self, pocket: Pocket, key: str, rank: int) -> Published:
        if key not in pocket.records.records:
            last = self.ranks[pocket.key].get(key)
            if last is not None and rank == last:
                raise Refused("equal_rank")
            if last is not None and rank < last:
                return Published("stale", Shed(key, rank, None, "stale"))
        return super()._publish_record(pocket, key, rank)

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> str:
        pocket = self.pockets[lease.pocket_key]
        held = pocket.records.held()
        fate = super()._end_lease(lease, lapsed=lapsed)
        pocket.records.ranks.clear()  # so that only the board remembers
        for key, version in held.items():  # the answer does not say which acked keys left
            if key not in pocket.records.records:
                self.ranks[pocket.key][key] = version.rank
        return fate


class LendsRanks(OneStore):
    """Layout c: the board lends a pocket its own ranks for each publish and each hold end."""

    def _new_pocket(self, key: str, position: int) -> Pocket:
        pocket = super()._new_pocket(key, position)
        pocket.records.ranks = None  # so a call that is lent nothing fails
        return pocket

    @contextmanager
    def _lent(self, pocket: Pocket) -> Iterator[None]:
        pocket.records.ranks = self.ranks[pocket.key]
        try:
            yield
        finally:
            pocket.records.ranks = None

    def _publish_record(self, pocket: Pocket, key: str, rank: int) -> Published:
        with self._lent(pocket):
            return super()._publish_record(pocket, key, rank)

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> str:
        with self._lent(self.pockets[lease.pocket_key]):
            return super()._end_lease(lease, lapsed=lapsed)
