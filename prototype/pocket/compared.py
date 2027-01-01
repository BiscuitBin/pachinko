"""PROTOTYPE, throwaway. Answers that were not chosen, kept to compare the board with.

- Question 1: `CountsByPocketKey` counts as `docs/specs/pachinko.allium` does today.
- Question 9: `OwnRanks` is layout a, and `AsksForRanks` is layout b. The board itself is layout c.
"""

from board import Board, Lease
from pocket import Pocket
from ranks import Ranks, RankStore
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


class OwnRanksPocket(Pocket):
    """Keeps its ranks itself, and ignores those that it is lent."""

    def __init__(self, key: str, position: int) -> None:
        super().__init__(key, position)
        self.own = RankStore().of(key)

    def publish(self, key: str, rank: int, arrival: int, payload: object, ranks: Ranks) -> Published:
        return super().publish(key, rank, arrival, payload, self.own)

    def end_hold(self, place: int | str, ranks: Ranks) -> tuple[str, list[Shed]]:
        return super().end_hold(place, self.own)


class OwnRanks(Board):
    """Layout a: each record queue has a rank memory of its own, as in the crate today."""

    pocket_kind = OwnRanksPocket


class NoRanksPocket(Pocket):
    """Gives its record queue an empty memory for each call, so that only the board remembers."""

    def publish(self, key: str, rank: int, arrival: int, payload: object, ranks: Ranks) -> Published:
        return super().publish(key, rank, arrival, payload, RankStore().of(self.key))

    def end_hold(self, place: int | str, ranks: Ranks) -> tuple[str, list[Shed]]:
        return super().end_hold(place, RankStore().of(self.key))


class AsksForRanks(Board):
    """Layout b: the board asks the store itself. So it repeats two rules of the record queue."""

    pocket_kind = NoRanksPocket

    def _publish_record(self, pocket: Pocket, key: str, rank: int) -> Published:
        if key not in pocket.records.records:
            last = self.ranks.of(pocket.key).last_rank(key)
            if last is not None and rank == last:
                raise Refused("equal_rank")
            if last is not None and rank < last:
                return Published("stale", Shed(key, rank, None, "stale"))
        return super()._publish_record(pocket, key, rank)

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> str:
        pocket = self.pockets[lease.pocket_key]
        held = pocket.records.held()
        fate = super()._end_lease(lease, lapsed=lapsed)
        for key, version in held.items():  # the answer does not say which acked keys left
            if key not in pocket.records.records:
                self.ranks.of(pocket.key).remember(key, version.rank)
        return fate
