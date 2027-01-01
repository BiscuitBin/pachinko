"""PROTOTYPE, throwaway. The ranks of keys that left a pocket: one store for the deployment.

The board owns the store. It lends a pocket the pocket's own part, for one call at a time. Nothing
below the board keeps that part, and the store never calls a pocket.
"""


class RankStore:
    def __init__(self) -> None:
        self.pockets: dict[str, dict[str, int]] = {}

    def of(self, pocket_key: str) -> Ranks:
        """One pocket's part, to lend for one call."""
        return Ranks(self, pocket_key)

    def count(self, pocket_key: str) -> int:
        """How many keys are remembered for a pocket. For information: nothing is decided from it."""
        return len(self.pockets.get(pocket_key, {}))


class Ranks:
    """What a record queue is lent. It reaches one pocket's ranks, and no other's."""

    def __init__(self, store: RankStore, pocket_key: str) -> None:
        self.store, self.pocket_key = store, pocket_key

    def last_rank(self, key: str) -> int | None:
        return self.store.pockets.get(self.pocket_key, {}).get(key)

    def remember(self, key: str, rank: int) -> None:
        # Always higher than before: a key comes back only above its remembered rank.
        self.store.pockets.setdefault(self.pocket_key, {})[key] = rank
