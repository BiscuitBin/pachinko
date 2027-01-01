"""PROTOTYPE, throwaway. The ten scenarios of the pocket sketch. Exits 0 only if all ten pass.

They run on the board as the maintainer ruled it. Scenario 10 also runs on the two other places for
remembered ranks (question 9). The expected numbers were worked out by hand from the rules of
`docs/specs/pachinko.allium` that each scenario names. `k@2` means key k at rank 2, and a comment such
as `A 0, k 1` gives the number that the counter gave to pocket A and to record k.
"""

import sys
from collections.abc import Callable

from board import Board, Discard
from compared import AsksForRanks, LendsRanks
from records import Refused


def check(board: Board) -> None:
    """What must hold after every call."""
    for pocket in board.pockets.values():
        # Question 2: a pocket is leased exactly while its hold is open, so it need not be told.
        leased = any(lease.pocket_key == pocket.key for lease in board.leases.active.values())
        assert leased == (pocket.state == "held"), pocket.key
        assert (pocket.position is None) == (pocket.state in ("idle", "parked")), pocket.key
        held = [r.held for r in pocket.records.records.values() if r.held]
        if any(version.mark != "unsettled" for version in held):
            assert expiries(board, pocket.key) == 0, pocket.key
    # Question 1: between leases, only a pocket that waits in line after a lapse has a count.
    for key, count in board.leases.waiting.items():
        assert board.pockets[key].state == "queued", key
        assert 1 <= count < board.max_consecutive_expiries, key
    # Question 4: the index is what the positions on the pockets say, and nothing more.
    queued = [(p.position, p.key) for p in board.pockets.values() if p.state == "queued"]
    assert sorted(board.pocket_queue.heap) == sorted(queued)
    # One counter: no two pockets or records ever share a number.
    used = [p.position for p in board.pockets.values() if p.position is not None]
    for record in (r for p in board.pockets.values() for r in p.records.records.values()):
        used.append(record.position)
        if record.held and record.held.deferred_position is not None:
            used.append(record.held.deferred_position)
    assert len(used) == len(set(used)) and all(n < board.next_position for n in used), used


class Checked:
    """A board that is checked after every call, refused calls included."""

    def __init__(self, kind: type[Board] = Board, **settings) -> None:
        self.board = kind(**settings)

    def __getattr__(self, name: str):
        found = getattr(self.board, name)
        if not callable(found):
            return found

        def call(*args, **kwargs):
            try:
                return found(*args, **kwargs)
            finally:
                check(self.board)

        return call


def refused(call: Callable, *args) -> str:
    try:
        answer = call(*args)
    except Refused as error:
        return error.args[0]
    raise AssertionError(f"not refused: {answer}")


def expiries(board: Board, key: str) -> int:
    """In a row, for a pocket by its key. On its lease, or else among those that wait."""
    leased = [lease.expiries for lease in board.leases.active.values() if lease.pocket_key == key]
    return leased[0] if leased else board.leases.waiting.get(key, 0)


def pocket_at(board: Board, key: str) -> tuple[str, int | None]:
    return board.pockets[key].state, board.pockets[key].position


def record_at(board: Board, pocket_key: str, key: str) -> tuple[int, int]:
    """Its newest rank and its position."""
    record = board.pockets[pocket_key].records.records[key]
    return record.rank, record.position


def consume(board: Board, pocket_key: str, limit: int) -> str:
    """Claim the front pocket, ack up to `limit` records and release it. Returns its fate."""
    batch = board.pull("c1", limit, now=0)
    assert batch.pocket_key == pocket_key
    for key, _, _ in batch.records:
        board.ack("c1", batch.lease_id, pocket_key, key, now=0)
    return board.release("c1", batch.lease_id, now=0)


def publish_into_a_new_pocket(board: Board) -> None:
    """Publish into a new pocket"""
    assert board.publish("A", "k", 1) == "created"
    assert pocket_at(board, "A") == ("queued", 0)  # the pocket takes its number first
    assert record_at(board, "A", "k") == (1, 1)  # then its record
    assert board.next_position == 2
    assert expiries(board, "A") == 0
    assert board.publish("A", "j", 1) == "new_key"  # the pocket exists now, so one number
    assert record_at(board, "A", "j") == (1, 2)
    assert board.next_position == 3


def claim_behind_a_leased_pocket(board: Board) -> None:
    """Claim the front pocket while an earlier one is leased"""
    board.publish("A", "k", 1)  # A 0, k 1
    board.publish("B", "k", 1)  # B 2, k 3
    assert board.pull("c1", 10, now=0).pocket_key == "A"
    batch = board.pull("c2", 10, now=0)
    assert (batch.pocket_key, batch.records) == ("B", [("k", 1, None)])
    assert pocket_at(board, "A") == ("held", 0)  # keeps its place in line, and is not claimable
    assert pocket_at(board, "B") == ("held", 2)
    assert board.pull("c3", 10, now=0) is None
    assert board.next_position == 4  # a claim takes no number


def lapses_keep_the_order(new: Callable[[], Board]) -> None:
    """Two lapses in either order keep the pocket order"""
    for first in "AB":
        board = new()
        board.publish("A", "k", 1)  # A 0, k 1
        board.publish("B", "k", 1)  # B 2, k 3
        a = board.pull("c1", 10, now=0)  # due at 30
        b = board.pull("c2", 10, now=5)  # due at 35
        if first == "B":
            assert board.pull("c1", 10, now=10).records == []  # now A is due at 40
        for now, batch in [(30, a), (35, b)] if first == "A" else [(35, b), (40, a)]:
            assert board.tick(now - 1) == []
            assert board.tick(now) == [batch.lease_id]
            assert expiries(board, batch.pocket_key) == 1
        assert (pocket_at(board, "A"), pocket_at(board, "B")) == (("queued", 0), ("queued", 2))
        assert board.next_position == 4  # a lapse takes no number
        assert board.pull("c3", 10, now=50).pocket_key == "A"
        assert board.pull("c4", 10, now=50).pocket_key == "B"


def release_moves_to_the_back(board: Board) -> None:
    """A release with records left moves the pocket to the back"""
    board.publish("A", "k", 1)  # A 0, k 1
    board.publish("A", "j", 1)  # j 2
    board.publish("B", "k", 1)  # B 3, k 4
    board.pull("c1", 10, now=0)
    board.tick(30)
    assert (pocket_at(board, "A"), expiries(board, "A")) == (("queued", 0), 1)
    lease_id = board.pull("c1", 10, now=30).lease_id  # A again, because a lapse keeps its place
    assert expiries(board, "A") == 1  # the new lease took the count over
    assert board.release("c1", lease_id, now=30) == "queued"  # nothing was acked
    assert (pocket_at(board, "A"), expiries(board, "A")) == (("queued", 5), 0)  # a release is progress
    assert record_at(board, "A", "k") == (1, 1)  # a record keeps its place inside the pocket
    assert record_at(board, "A", "j") == (1, 2)
    assert board.next_position == 6
    assert board.pull("c1", 10, now=30).pocket_key == "B"
    assert board.pull("c2", 10, now=30).pocket_key == "A"


def idle_then_revive(new: Callable[[], Board]) -> None:
    """Idle an empty pocket, then revive it"""
    # An idle pocket has no stored record, so a rank "higher than stored" cannot happen here.
    for key, rank in [("j", 1), ("k", 6)]:  # a new key, then k above its remembered rank
        board = new()
        board.publish("A", "k", 5)  # A 0, k 1
        assert consume(board, "A", limit=10) == "idle"
        assert pocket_at(board, "A") == ("idle", None)
        assert board.next_position == 2  # going idle takes no number
        assert board.pull("c1", 10, now=0) is None
        assert board.publish("A", key, rank) == "new_key"
        assert record_at(board, "A", key) == (rank, 2)  # here the record takes its number first
        assert pocket_at(board, "A") == ("queued", 3)  # then the pocket
        assert board.next_position == 4
        assert board.pull("c1", 10, now=0).records == [(key, rank, None)]


def park_then_revive(new: Callable[[], Board]) -> None:
    """Park a pocket at the expiry limit, then revive it"""
    for key, rank, outcome, record_position, pocket_position in [
        ("new", 1, "new_key", 4, 5),  # a new key takes two numbers: record, then pocket
        ("j", 6, "new_key", 4, 5),  # above its remembered rank, 5: the same
        ("k", 2, "superseded", 2, 4),  # above its stored rank, 1: the record keeps its number
    ]:
        board = new()
        board.publish("A", "j", 5)  # A 0, j 1
        board.publish("A", "k", 1)  # k 2
        assert consume(board, "A", limit=1) == "queued"  # j is gone, k is left, and A is at 3
        for lapse, state, count in [
            (1, ("queued", 3), 1),
            (2, ("queued", 3), 2),
            (3, ("parked", None), 0),  # parking clears the count
        ]:
            board.pull("c1", 10, now=100 * lapse)
            board.tick(100 * lapse + 30)
            assert (pocket_at(board, "A"), expiries(board, "A")) == (state, count)
        assert board.next_position == 4  # parking takes no number
        assert board.pull("c1", 10, now=400) is None

        # A publish that adds or raises nothing leaves it parked.
        for old_key, old_rank in [("j", 5), ("k", 1)]:
            assert refused(board.publish, "A", old_key, old_rank) == "equal_rank"
            assert board.publish("A", old_key, old_rank - 1) == "stale"
        assert pocket_at(board, "A") == ("parked", None)
        assert board.next_position == 4

        assert board.publish("A", key, rank) == outcome
        assert record_at(board, "A", key) == (rank, record_position)
        assert pocket_at(board, "A") == ("queued", pocket_position)
        assert board.next_position == pocket_position + 1
        assert expiries(board, "A") == 0
        assert board.pull("c1", 10, now=500).pocket_key == "A"


def acked_record_stays_held(board: Board) -> None:
    """An acked record stays held through a pull and a newer publish, then the lease lapses"""
    board.publish("A", "k", 1)  # A 0, k 1
    board.publish("A", "j", 1)  # j 2
    board.pull("c1", 1, now=0)
    board.tick(30)
    assert expiries(board, "A") == 1
    lease_id = board.pull("c1", 1, now=40).lease_id
    board.ack("c1", lease_id, "A", "k", now=40)
    assert expiries(board, "A") == 0  # an ack is progress
    assert board.pull("c1", 10, now=40).records == [("j", 1, None)]  # k is not handed out again
    assert board.publish("A", "k", 2) == "superseded"  # k@2 waits behind k@1, and arrives at 3
    assert board.next_position == 4
    assert board.pull("c1", 10, now=40).records == []  # nor is k@2 while k@1 is held
    held = board.pockets["A"].records.held()
    assert [(key, h.rank, h.mark) for key, h in held.items()] == [
        ("k", 1, "acked"),
        ("j", 1, "unsettled"),
    ]
    assert board.tick(70) == [lease_id]
    assert (pocket_at(board, "A"), expiries(board, "A")) == (("queued", 0), 1)
    assert record_at(board, "A", "k") == (2, 3)  # behind an acked version, a newer one is an arrival
    assert record_at(board, "A", "j") == (1, 2)  # not marked, so it kept its place
    assert (board.discards, board.dead_letters) == ([], [])  # k@1 was consumed
    assert board.next_position == 4
    assert board.pull("c1", 10, now=80).records == [("j", 1, None), ("k", 2, None)]


class Spy:
    """Stands in for a pocket, and logs each call on it or, through it, on its record queue."""

    def __init__(self, real, name: str, log: list[str]) -> None:
        self.real, self.name, self.log = real, name, log

    def __getattr__(self, name: str):
        found, full_name = getattr(self.real, name), f"{self.name}.{name}"
        if name == "records" and not isinstance(found, dict):
            return Spy(found, full_name, self.log)
        if callable(found):
            self.log.append(full_name)
        return found


def ack_for_the_wrong_pocket(board: Board) -> None:
    """An ack that names the wrong pocket is refused before any pocket is called"""
    board.publish("A", "k", 1)
    board.publish("B", "k", 1)
    a = board.pull("c1", 10, now=0)
    b = board.pull("c2", 10, now=0)  # B holds a record k too
    calls: list[str] = []
    real = dict(board.pockets)
    for key, pocket in real.items():
        board.pockets[key] = Spy(pocket, key, calls)

    def marks() -> list[str]:
        return [pocket.records.held()["k"].mark for pocket in real.values()]

    for consumer, lease_id, pocket_key, reason in [
        ("c1", a.lease_id, "B", "record_not_held"),
        ("c1", b.lease_id, "B", "lease_not_yours"),
        ("c1", 99, "A", "lease_not_active"),
    ]:
        assert refused(board.ack, consumer, lease_id, pocket_key, "k", 10) == reason
        assert marks() == ["unsettled", "unsettled"]
        assert calls == []
        assert [lease.expires_at for lease in board.leases.active.values()] == [30, 30]
        assert board.latest == 0
    board.ack("c1", a.lease_id, "A", "k", now=10)  # the right name does reach the pocket
    assert calls == ["A.ack"]
    assert marks() == ["acked", "unsettled"]
    assert [lease.expires_at for lease in board.leases.active.values()] == [40, 30]


def supersede_spends_no_number(board: Board) -> None:
    """A supersede of a queued record spends no counter value"""
    board.publish("A", "k", 1)  # A 0, k 1
    assert board.publish("A", "k", 2, now=7) == "superseded"
    assert record_at(board, "A", "k") == (2, 1)
    assert pocket_at(board, "A") == ("queued", 0)
    assert board.next_position == 2
    assert board.discards == [Discard("A", "k", 1, "superseded", shed_at=7)]
    board.publish("A", "j", 1)
    assert record_at(board, "A", "j") == (1, 2)  # the number that the supersede was offered


def a_key_that_left_is_remembered(board: Board) -> None:
    """A key that left is judged by its remembered rank, and revives nothing unless it is higher"""
    board.publish("A", "k", 5)  # A 0, k 1
    assert consume(board, "A", limit=10) == "idle"
    assert board.publish("A", "k", 4, now=7) == "stale"
    assert board.discards == [Discard("A", "k", 4, "stale", shed_at=7)]
    assert refused(board.publish, "A", "k", 5) == "equal_rank"
    assert pocket_at(board, "A") == ("idle", None)
    assert board.pockets["A"].records.records == {}
    assert board.next_position == 2
    assert board.pull("c1", 10, now=7) is None
    assert board.publish("B", "k", 1) == "created"  # k in another pocket has its own rank


SCENARIOS = [
    publish_into_a_new_pocket,
    claim_behind_a_leased_pocket,
    lapses_keep_the_order,
    release_moves_to_the_back,
    idle_then_revive,
    park_then_revive,
    acked_record_stays_held,
    ack_for_the_wrong_pocket,
    supersede_spends_no_number,
    a_key_that_left_is_remembered,
]
SEVERAL_BOARDS = {lapses_keep_the_order, idle_then_revive, park_then_revive}


KINDS = {a_key_that_left_is_remembered: (Board, AsksForRanks, LendsRanks)}


def main() -> int:
    for number, scenario in enumerate(SCENARIOS, start=1):
        kinds = KINDS.get(scenario, (Board,))
        for kind in kinds:
            scenario(Checked if scenario in SEVERAL_BOARDS else Checked(kind))
        where = ", on " + ", ".join(kind.__name__ for kind in kinds) if len(kinds) > 1 else ""
        print(f"{number:2} passed: {scenario.__doc__}{where}")
    print(f"{len(SCENARIOS)} of 10 scenarios passed")
    return 0 if len(SCENARIOS) == 10 else 1


if __name__ == "__main__":
    sys.exit(main())
