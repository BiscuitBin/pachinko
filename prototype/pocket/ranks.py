"""PROTOTYPE, throwaway. Question 9: where the ranks of keys that left a pocket are remembered.

- Layout a: each record queue owns an `OwnRanks`. The crate does this today.
- Layout b: the outer queue asks one `RankStore`, and each record queue is given `NoRanks`. The crate
  has no such memory, so with today's crate each record queue would keep the ranks a second time.
- Layout c: one `RankStore`, and each record queue is given a `View` of its own part. Python lets
  several views share a store. The Rust check shows what that costs there.
"""


class OwnRanks:
    def __init__(self) -> None:
        self.ranks: dict[str, int] = {}

    def last_rank(self, key: str) -> int | None:
        return self.ranks.get(key)

    def remember(self, key: str, rank: int) -> None:
        self.ranks[key] = rank  # always higher: a key comes back only above its remembered rank


class NoRanks:
    def last_rank(self, key: str) -> None:
        return None

    def remember(self, key: str, rank: int) -> None:
        pass


class RankStore:
    """The ranks of the whole deployment, by pocket. Two pockets never share a rank."""

    def __init__(self) -> None:
        self.pockets: dict[str, OwnRanks] = {}

    def view(self, pocket_key: str) -> View:
        return View(self, pocket_key)


class View:
    def __init__(self, store: RankStore, pocket_key: str) -> None:
        self.store, self.pocket_key = store, pocket_key

    def last_rank(self, key: str) -> int | None:
        ranks = self.store.pockets.get(self.pocket_key)
        return ranks.last_rank(key) if ranks else None

    def remember(self, key: str, rank: int) -> None:
        self.store.pockets.setdefault(self.pocket_key, OwnRanks()).remember(key, rank)
