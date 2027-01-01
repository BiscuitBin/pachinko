"""PROTOTYPE, throwaway. Small tries for the open questions. They decide nothing.

Each try asserts what it prints. The ten scenarios are in `scenarios.py`, and do not need this file.
"""

import random
from collections import Counter
from collections.abc import Callable

from board import Board, DeadLetter
from compared import AsksForRanks, CountsByPocketKey, OwnRanks
from pocket import KEEP, Pocket, PocketQueue
from records import Refused, Shed
from scenarios import Checked, check, consume, expiries, pocket_at, record_at, refused


def pocket_state(board: Board) -> dict[str, tuple[str, int | None]]:
    return {key: pocket_at(board, key) for key in board.pockets}


def whole(board: Board) -> tuple:
    records = {key: p.records.records for key, p in board.pockets.items()}
    kept = board.discards, board.dead_letters, board.next_position, board.latest
    return pocket_state(board), records, kept


def lease_ends_that_no_scenario_covers() -> None:
    """Lease ends outside the ten scenarios"""
    # LeaseExpiryIdlesEmptyPocket: all records acked, then a lapse below the limit.
    # LeaseExpiryParksPocket: the same with a limit of 1, so the pocket parks with no records.
    for limit, state in [(3, "idle"), (1, "parked")]:
        board = Checked(max_consecutive_expiries=limit)
        board.publish("A", "k", 1)  # A 0, k 1
        lease_id = board.pull("c1", 10, now=0).lease_id
        board.ack("c1", lease_id, "A", "k", now=0)
        board.tick(30)
        assert pocket_at(board, "A") == (state, None)
        assert board.pockets["A"].records.records == {}
        assert board.next_position == 2
        assert board.publish("A", "k", 2) == "new_key"  # both revive in the same way
        assert pocket_at(board, "A") == ("queued", 3)
    print("   a lapse idles a pocket with no records left, and parks it if the limit is 1")


def nacks() -> None:
    """A nack: who did it and when"""
    board = Checked()
    board.publish("A", "k", 1)  # A 0, k 1
    board.publish("A", "j", 1)  # j 2
    lease_id = board.pull("c1", 10, now=0).lease_id
    board.nack("c1", lease_id, "A", "k", now=7)
    board.nack("c1", lease_id, "A", "k", now=9)  # the first nack stands
    assert refused(board.ack, "c1", lease_id, "A", "k", 9) == "mark_conflict"
    board.publish("A", "k", 2)  # arrives at 3
    board.publish("A", "j", 2)  # arrives at 4
    board.publish("A", "j", 3)  # sheds j@2, which waited, and takes its place
    board.release("c1", lease_id, now=10)
    assert board.dead_letters == [DeadLetter("A", "k", 1, nacked_by="c1", nacked_at=7)]
    assert [(d.key, d.rank) for d in board.discards] == [("j", 2), ("j", 1)]
    assert record_at(board, "A", "k") == (2, 3)  # behind a nacked version: where it arrived
    assert record_at(board, "A", "j") == (3, 2)  # behind an unmarked one: the old place
    assert pocket_at(board, "A") == ("queued", 5)
    print("   nacked_at comes back as the pocket's note; nacked_by is added from the lease")


def question_1_the_count_on_the_lease() -> None:
    """Question 1: does the count on the lease say the same as a count by pocket key?"""
    seen = Counter()
    for seed in range(400):
        limit = 1 + seed % 4
        board = Board(max_consecutive_expiries=limit)
        by_key = CountsByPocketKey(max_consecutive_expiries=limit)
        for answers in walk(seed, [board, by_key]):
            assert answers[0] == answers[1]
            assert whole(board) == whole(by_key)
            check(board)  # among others: nothing waits for an idle or parked pocket
            for key, (state, _) in pocket_state(board).items():
                count = by_key.counts.get(key, 0)
                if state in ("queued", "held"):
                    assert expiries(board, key) == count
                else:
                    assert expiries(board, key) == 0
                seen[state, min(count, 2)] += 1
    wanted = [("queued", 1), ("queued", 2), ("held", 1), ("held", 2), ("parked", 2), ("idle", 1)]
    assert all(seen[case] > 50 for case in wanted), seen
    print("   yes, in 400 random runs, for every pocket that is queued or held")
    print("   an idle or parked pocket leaves no count, where the count by key stays until a revival")


def question_2_what_is_stored() -> None:
    """Question 2: can `parked` be worked out too, as `records but no position`?"""

    def worked_out(pocket: Pocket) -> str:
        if pocket.position is None:
            return "parked" if pocket.records.records else "idle"
        return "held" if pocket.records.held() else "queued"

    differs = Counter()
    for seed in range(200):
        board = Board(max_consecutive_expiries=1 + seed % 3)
        for _ in walk(seed, [board]):
            for pocket in board.pockets.values():
                if worked_out(pocket) != pocket.state:
                    differs[board.max_consecutive_expiries, pocket.state, worked_out(pocket)] += 1
    assert set(differs) == {(1, "parked", "idle")}
    print("   only if the limit is 1: a pocket that parked with no records then looks idle")


def question_3_two_calls() -> None:
    """Question 3: end the hold and place the pocket in two calls instead of one"""
    board = Board()
    board.publish("A", "k", 1)
    lease_id = board.pull("c1", 10, now=0).lease_id
    board.ack("c1", lease_id, "A", "k", now=0)
    pocket = board.pockets["A"]
    pocket.records.end(board.ranks.of("A"))  # first call
    assert pocket_at(board, "A") == ("idle", 0)  # idle, and it still has a position
    pocket.position = None  # second call
    assert pocket_at(board, "A") == ("idle", None)
    print("   it works, but between the calls the pocket breaks the rule that idle has no position")


def question_5_see_a_parked_pocket() -> None:
    """Question 5: see a parked pocket without changing it"""

    def look(board: Board, key: str) -> dict:
        p = board.pockets[key]
        return {"state": p.state, "position": p.position, "records": len(p.records.records)}

    board = Board(max_consecutive_expiries=1)
    for key in "AB":
        board.publish(key, "k", 1)
    board.pull("c1", 10, now=0)
    leased = {lease.id: lease.pocket_key for lease in board.leases.active.values()}
    lapsed = board.tick(30)
    # One way: the tick's report also names the pockets that it parked.
    assert [leased[i] for i in lapsed if board.pockets[leased[i]].state == "parked"] == ["A"]
    # Another: a read that changes nothing, for one pocket or for all.
    before = (board.next_position, board.latest, list(board.pocket_queue.heap))
    assert look(board, "A") == {"state": "parked", "position": None, "records": 1}
    assert [key for key in board.pockets if look(board, key)["state"] == "parked"] == ["A"]
    assert (board.next_position, board.latest, board.pocket_queue.heap) == before
    assert pocket_at(board, "A") == ("parked", None)
    print("   both ways work. Listing all parked pockets looks at every pocket, or needs an index")


class FirstServicePocket(Pocket):
    goes_first = True  # only a pocket that a publish has just created

    def revive(self, position: int) -> None:
        super().revive(position)
        self.goes_first = False

    def end_hold(self, place, ranks) -> tuple[str, list[Shed]]:
        fate, shed = super().end_hold(place, ranks)
        self.goes_first = self.goes_first and place == KEEP and fate == "queued"
        return fate, shed


class FirstServiceOrder(PocketQueue):
    def add(self, pocket: Pocket) -> None:
        self.heap.append((not pocket.goes_first, pocket.position, pocket.key))
        self.heap.sort()

    def take_front(self) -> str | None:
        return self.heap.pop(0)[-1] if self.heap else None


def question_6_new_pocket_first() -> None:
    """Question 6: is there room for `new_pocket_first` (decision 0038)?"""
    board = Board()
    board.pocket_kind, board.pocket_queue = FirstServicePocket, FirstServiceOrder()
    for key in "ABCD":
        board.publish(key, "k", 1)
    # A is released and goes to the back. B idles and is revived. C and D stay new.
    board.release("c1", board.pull("c1", 10, now=0).lease_id, now=0)
    assert consume(board, "B", limit=10) == "idle"
    board.publish("B", "k", 2)
    assert board.pull("c1", 10, now=0).pocket_key == "C"
    board.tick(30)  # a lapse keeps first service
    board.publish("E", "k", 1)  # the newest position, and a new pocket
    order = [board.pull(f"c{n}", 10, now=40).pocket_key for n in range(5)]
    assert order == ["C", "D", "E", "A", "B"]
    print("   yes: a flag on the pocket and one more field in the index")


def question_9_keys_are_counted() -> None:
    """Question 9: the store counts the keys that it remembers for each pocket"""
    board = Checked()
    for key in "kj":
        board.publish("A", key, 1)
    board.publish("B", "k", 1)
    assert [board.ranks.count(key) for key in "ABC"] == [0, 0, 0]  # nothing has left yet
    assert consume(board, "A", limit=10) == "idle"
    assert [board.ranks.count(key) for key in "ABC"] == [2, 0, 0]
    board.publish("A", "k", 2)  # back, and still remembered at 1
    assert board.ranks.count("A") == 2
    assert consume(board, "B", limit=10) == "idle"
    assert consume(board, "A", limit=10) == "idle"  # leaves again: a higher rank, not another key
    assert [board.ranks.count(key) for key in "ABC"] == [2, 1, 0]
    print("   a key counts once, whether or not it has a record now")


def question_9_if_a_pocket_were_deleted() -> None:
    """Question 9: not a proposal. Whether ranks outlast a deleted pocket is open"""
    for layout, kind, forget in [
        ("a", OwnRanks, True),
        ("b", AsksForRanks, True),
        ("b", AsksForRanks, False),
        ("c", Board, True),
        ("c", Board, False),
    ]:
        board = kind()
        board.publish("A", "k", 5)
        assert consume(board, "A", limit=10) == "idle"
        del board.pockets["A"]  # by hand: no class can do this
        if forget:
            board.ranks.pockets.pop("A", None)  # layout a has nothing here
            assert board.publish("A", "k", 4) == "created"
            check(board)
            print(f"   layout {layout}, ranks gone with the pocket: k@4 is accepted, as if never seen")
            continue
        # PublishIntoNewPocket makes the pocket first, because it expects no remembered rank.
        assert refused(board.publish, "A", "k", 5) == "equal_rank"
        assert pocket_at(board, "A") == ("idle", 2)
        try:
            check(board)
        except AssertionError:
            print(f"   layout {layout}, ranks kept: k@5 is refused, but an empty pocket is left behind")
        else:
            raise AssertionError("the empty pocket was not noticed")


def walk(seed: int, boards: list[Board], steps: int = 120):
    """Do the same random calls on each board. Yields every board's answer to each call."""
    rng = random.Random(seed)
    now = 0
    for _ in range(steps):
        now += rng.choice([0, 0, 5, 40])
        call = rng.choice(["publish"] * 3 + ["pull", "pull", "mark", "mark", "end", "tick"])
        pocket_key, key, rank = rng.choice("AB"), rng.choice("kj"), rng.randint(0, 30)
        consumer, limit = rng.choice(["c1", "c2"]), rng.randint(0, 2)
        mark = rng.choice(["ack", "nack"])

        def one(board: Board) -> object:
            lease = board.leases.of(consumer)
            try:
                if call == "publish":
                    return board.publish(pocket_key, key, rank, now)
                if call == "pull":
                    return board.pull(consumer, limit, now)
                if call == "tick":
                    return board.tick(now)
                if lease is None:
                    return None
                if call == "mark":
                    return getattr(board, mark)(consumer, lease.id, lease.pocket_key, key, now) or mark
                return board.release(consumer, lease.id, now)
            except Refused as error:
                return error.args[0]

        yield [one(board) for board in boards]


def the_three_layouts_agree() -> None:
    """Question 9: do the three layouts give the same answers? Compared with each other only"""
    seen = Counter()
    for seed in range(300):
        boards = [
            Checked(kind, max_consecutive_expiries=1 + seed % 3)
            for kind in (Board, OwnRanks, AsksForRanks)
        ]
        for answers in walk(seed, boards):
            assert all(answer == answers[0] for answer in answers), answers
            assert all(whole(board) == whole(boards[0]) for board in boards)
            seen[answers[0] if isinstance(answers[0], str) else type(answers[0]).__name__] += 1
    wanted = "created new_key superseded stale equal_rank queued idle ack nack mark_conflict Batch"
    assert all(seen[name] > 50 for name in wanted.split()), seen
    print("   yes, in 300 runs of 120 random calls. It does not show that they follow the specification")


TRIES: list[Callable[[], None]] = [
    lease_ends_that_no_scenario_covers,
    nacks,
    question_1_the_count_on_the_lease,
    question_2_what_is_stored,
    question_3_two_calls,
    question_5_see_a_parked_pocket,
    question_6_new_pocket_first,
    question_9_keys_are_counted,
    question_9_if_a_pocket_were_deleted,
    the_three_layouts_agree,
]

if __name__ == "__main__":
    for attempt in TRIES:
        print(attempt.__doc__)
        attempt()
