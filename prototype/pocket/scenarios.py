"""PROTOTYPE, throwaway. The ten scenarios of the pocket sketch. Exits 0 only if all ten pass.

Each runs six times: the expiry count with the leases or on the pocket (question 1), by the three
places for remembered ranks (question 9). The expected numbers were worked out by hand from the rules
of `docs/specs/pachinko.allium` that each scenario names. `k@2` means key k at rank 2, and a comment
such as `A 0, k 1` gives the number that the counter gave to pocket A and to record k.
"""

import sys
from collections.abc import Callable
from itertools import product

from outer_queue import Discard, Queue
from records import Refused

MIXES = [{"count_on": c, "ranks": r} for c, r in product(("leases", "pocket"), "abc")]


def check(q: Queue) -> None:
    """What must hold after every call."""
    for pocket in q.pockets.values():
        # Question 2: a pocket is leased exactly while its hold is open, so it need not be told.
        leased = any(lease.pocket_key == pocket.key for lease in q.leases.active.values())
        assert leased == (pocket.state == "held"), pocket.key
        assert (pocket.position is None) == (pocket.state in ("idle", "parked")), pocket.key
    # Question 4: the index is what the positions on the pockets say, and nothing more.
    queued = [(p.position, p.key) for p in q.pockets.values() if p.state == "queued"]
    assert sorted(q.pocket_queue.heap) == sorted(queued)
    # One counter: no two pockets or records ever share a number.
    used = [p.position for p in q.pockets.values() if p.position is not None]
    for record in (r for p in q.pockets.values() for r in p.records.records.values()):
        used.append(record.position)
        if record.held and record.held.deferred_position is not None:
            used.append(record.held.deferred_position)
    assert len(used) == len(set(used)) and all(n < q.next_position for n in used), used


class Checked:
    """A queue that is checked after every call, refused calls included."""

    def __init__(self, **settings) -> None:
        self.queue = Queue(**settings)

    def __getattr__(self, name: str):
        found = getattr(self.queue, name)
        if not callable(found):
            return found

        def call(*args, **kwargs):
            try:
                return found(*args, **kwargs)
            finally:
                check(self.queue)

        return call


def refused(call: Callable, *args) -> str:
    try:
        answer = call(*args)
    except Refused as error:
        return error.args[0]
    raise AssertionError(f"not refused: {answer}")


def expiries(q: Queue, key: str) -> int:
    on_pocket = q.count_on == "pocket"
    return q.pockets[key].consecutive_expiries if on_pocket else q.leases.expiries.get(key, 0)


def pocket_at(q: Queue, key: str) -> tuple[str, int | None]:
    return q.pockets[key].state, q.pockets[key].position


def record_at(q: Queue, pocket_key: str, key: str) -> tuple[int, int]:
    """Its newest rank and its position."""
    record = q.pockets[pocket_key].records.records[key]
    return record.rank, record.position


def consume(q: Queue, pocket_key: str, limit: int) -> str:
    """Claim the front pocket, ack up to `limit` records and release it. Returns its fate."""
    batch = q.pull("c1", limit, now=0)
    assert batch.pocket_key == pocket_key
    for key, _, _ in batch.records:
        q.ack("c1", batch.lease_id, pocket_key, key, now=0)
    return q.release("c1", batch.lease_id, now=0)


def publish_into_a_new_pocket(q: Queue) -> None:
    """Publish into a new pocket"""
    assert q.publish("A", "k", 1) == "created"
    assert pocket_at(q, "A") == ("queued", 0)  # the pocket takes its number first
    assert record_at(q, "A", "k") == (1, 1)  # then its record
    assert q.next_position == 2
    assert expiries(q, "A") == 0
    assert q.publish("A", "j", 1) == "new_key"  # the pocket exists now, so one number
    assert record_at(q, "A", "j") == (1, 2)
    assert q.next_position == 3


def claim_behind_a_leased_pocket(q: Queue) -> None:
    """Claim the front pocket while an earlier one is leased"""
    q.publish("A", "k", 1)  # A 0, k 1
    q.publish("B", "k", 1)  # B 2, k 3
    assert q.pull("c1", 10, now=0).pocket_key == "A"
    batch = q.pull("c2", 10, now=0)
    assert (batch.pocket_key, batch.records) == ("B", [("k", 1, None)])
    assert pocket_at(q, "A") == ("held", 0)  # keeps its place in line, and is not claimable
    assert pocket_at(q, "B") == ("held", 2)
    assert q.pull("c3", 10, now=0) is None
    assert q.next_position == 4  # a claim takes no number


def lapses_keep_the_order(new: Callable[[], Queue]) -> None:
    """Two lapses in either order keep the pocket order"""
    for first in "AB":
        q = new()
        q.publish("A", "k", 1)  # A 0, k 1
        q.publish("B", "k", 1)  # B 2, k 3
        a = q.pull("c1", 10, now=0)  # due at 30
        b = q.pull("c2", 10, now=5)  # due at 35
        if first == "B":
            assert q.pull("c1", 10, now=10).records == []  # now A is due at 40
        for now, batch in [(30, a), (35, b)] if first == "A" else [(35, b), (40, a)]:
            assert q.tick(now - 1) == []
            assert q.tick(now) == [batch.lease_id]
            assert expiries(q, batch.pocket_key) == 1
        assert (pocket_at(q, "A"), pocket_at(q, "B")) == (("queued", 0), ("queued", 2))
        assert q.next_position == 4  # a lapse takes no number
        assert q.pull("c3", 10, now=50).pocket_key == "A"
        assert q.pull("c4", 10, now=50).pocket_key == "B"


def release_moves_to_the_back(q: Queue) -> None:
    """A release with records left moves the pocket to the back"""
    q.publish("A", "k", 1)  # A 0, k 1
    q.publish("A", "j", 1)  # j 2
    q.publish("B", "k", 1)  # B 3, k 4
    q.pull("c1", 10, now=0)
    q.tick(30)
    assert (pocket_at(q, "A"), expiries(q, "A")) == (("queued", 0), 1)
    lease_id = q.pull("c1", 10, now=30).lease_id  # A again, because a lapse keeps its place
    assert q.release("c1", lease_id, now=30) == "queued"  # nothing was acked
    assert (pocket_at(q, "A"), expiries(q, "A")) == (("queued", 5), 0)  # a release is progress
    assert record_at(q, "A", "k") == (1, 1)  # a record keeps its place inside the pocket
    assert record_at(q, "A", "j") == (1, 2)
    assert q.next_position == 6
    assert q.pull("c1", 10, now=30).pocket_key == "B"
    assert q.pull("c2", 10, now=30).pocket_key == "A"


def idle_then_revive(new: Callable[[], Queue]) -> None:
    """Idle an empty pocket, then revive it"""
    # An idle pocket has no stored record, so a rank "higher than stored" cannot happen here.
    for key, rank in [("j", 1), ("k", 6)]:  # a new key, then k above its remembered rank
        q = new()
        q.publish("A", "k", 5)  # A 0, k 1
        assert consume(q, "A", limit=10) == "idle"
        assert pocket_at(q, "A") == ("idle", None)
        assert q.next_position == 2  # going idle takes no number
        assert q.pull("c1", 10, now=0) is None
        assert q.publish("A", key, rank) == "new_key"
        assert record_at(q, "A", key) == (rank, 2)  # here the record takes its number first
        assert pocket_at(q, "A") == ("queued", 3)  # then the pocket
        assert q.next_position == 4
        assert q.pull("c1", 10, now=0).records == [(key, rank, None)]


def park_then_revive(new: Callable[[], Queue]) -> None:
    """Park a pocket at the expiry limit, then revive it"""
    for key, rank, outcome, record_position, pocket_position in [
        ("new", 1, "new_key", 4, 5),  # a new key takes two numbers: record, then pocket
        ("j", 6, "new_key", 4, 5),  # above its remembered rank, 5: the same
        ("k", 2, "superseded", 2, 4),  # above its stored rank, 1: the record keeps its number
    ]:
        q = new()
        q.publish("A", "j", 5)  # A 0, j 1
        q.publish("A", "k", 1)  # k 2
        assert consume(q, "A", limit=1) == "queued"  # j is gone, k is left, and A is at 3
        for lapse, state in [(1, ("queued", 3)), (2, ("queued", 3)), (3, ("parked", None))]:
            q.pull("c1", 10, now=100 * lapse)
            q.tick(100 * lapse + 30)
            assert (pocket_at(q, "A"), expiries(q, "A")) == (state, lapse)
        assert q.next_position == 4  # parking takes no number
        assert q.pull("c1", 10, now=400) is None

        # A publish that adds or raises nothing leaves it parked.
        for old_key, old_rank in [("j", 5), ("k", 1)]:
            assert refused(q.publish, "A", old_key, old_rank) == "equal_rank"
            assert expiries(q, "A") == 3
            assert q.publish("A", old_key, old_rank - 1) == "stale"
            assert expiries(q, "A") == 3
        assert pocket_at(q, "A") == ("parked", None)
        assert q.next_position == 4

        assert q.publish("A", key, rank) == outcome
        assert record_at(q, "A", key) == (rank, record_position)
        assert pocket_at(q, "A") == ("queued", pocket_position)
        assert q.next_position == pocket_position + 1
        assert expiries(q, "A") == 0
        assert q.pull("c1", 10, now=500).pocket_key == "A"


def acked_record_stays_held(q: Queue) -> None:
    """An acked record stays held through a pull and a newer publish, then the lease lapses"""
    q.publish("A", "k", 1)  # A 0, k 1
    q.publish("A", "j", 1)  # j 2
    q.pull("c1", 1, now=0)
    q.tick(30)
    assert expiries(q, "A") == 1
    lease_id = q.pull("c1", 1, now=40).lease_id
    q.ack("c1", lease_id, "A", "k", now=40)
    assert expiries(q, "A") == 0  # an ack is progress
    assert q.pull("c1", 10, now=40).records == [("j", 1, None)]  # k is not handed out again
    assert q.publish("A", "k", 2) == "superseded"  # k@2 waits behind k@1, and arrives at 3
    assert q.next_position == 4
    assert q.pull("c1", 10, now=40).records == []  # nor is k@2 while k@1 is held
    held = q.pockets["A"].records.held()
    assert [(key, h.rank, h.mark) for key, h in held.items()] == [
        ("k", 1, "acked"),
        ("j", 1, "unsettled"),
    ]
    assert q.tick(70) == [lease_id]
    assert (pocket_at(q, "A"), expiries(q, "A")) == (("queued", 0), 1)
    assert record_at(q, "A", "k") == (2, 3)  # behind an acked version, a newer one is an arrival
    assert record_at(q, "A", "j") == (1, 2)  # not marked, so it kept its place
    assert (q.discards, q.dead_letters) == ([], [])  # k@1 was consumed
    assert q.next_position == 4
    assert q.pull("c1", 10, now=80).records == [("j", 1, None), ("k", 2, None)]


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


def ack_for_the_wrong_pocket(q: Queue) -> None:
    """An ack that names the wrong pocket is refused before any pocket is called"""
    q.publish("A", "k", 1)
    q.publish("B", "k", 1)
    a = q.pull("c1", 10, now=0)
    b = q.pull("c2", 10, now=0)  # B holds a record k too
    calls: list[str] = []
    real = dict(q.pockets)
    for key, pocket in real.items():
        q.pockets[key] = Spy(pocket, key, calls)

    def marks() -> list[str]:
        return [pocket.records.held()["k"].mark for pocket in real.values()]

    for consumer, lease_id, pocket_key, reason in [
        ("c1", a.lease_id, "B", "record_not_held"),
        ("c1", b.lease_id, "B", "lease_not_yours"),
        ("c1", 99, "A", "lease_not_active"),
    ]:
        assert refused(q.ack, consumer, lease_id, pocket_key, "k", 10) == reason
        assert marks() == ["unsettled", "unsettled"]
        assert calls == []
        assert [lease.expires_at for lease in q.leases.active.values()] == [30, 30]
        assert q.latest == 0
    q.ack("c1", a.lease_id, "A", "k", now=10)  # the right name does reach the pocket
    assert calls == ["A.ack"]
    assert marks() == ["acked", "unsettled"]
    assert [lease.expires_at for lease in q.leases.active.values()] == [40, 30]


def supersede_spends_no_number(q: Queue) -> None:
    """A supersede of a queued record spends no counter value"""
    q.publish("A", "k", 1)  # A 0, k 1
    assert q.publish("A", "k", 2, now=7) == "superseded"
    assert record_at(q, "A", "k") == (2, 1)
    assert pocket_at(q, "A") == ("queued", 0)
    assert q.next_position == 2
    assert q.discards == [Discard("A", "k", 1, "superseded", shed_at=7)]
    q.publish("A", "j", 1)
    assert record_at(q, "A", "j") == (1, 2)  # the number that the supersede was offered


def a_key_that_left_is_remembered(q: Queue) -> None:
    """A key that left is judged by its remembered rank, and revives nothing unless it is higher"""
    q.publish("A", "k", 5)  # A 0, k 1
    assert consume(q, "A", limit=10) == "idle"
    assert q.publish("A", "k", 4, now=7) == "stale"
    assert q.discards == [Discard("A", "k", 4, "stale", shed_at=7)]
    assert refused(q.publish, "A", "k", 5) == "equal_rank"
    assert pocket_at(q, "A") == ("idle", None)
    assert q.pockets["A"].records.records == {}
    assert q.next_position == 2
    assert q.pull("c1", 10, now=7) is None
    assert q.publish("B", "k", 1) == "created"  # k in another pocket has its own rank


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
SEVERAL_QUEUES = {lapses_keep_the_order, idle_then_revive, park_then_revive}


def main() -> int:
    for number, scenario in enumerate(SCENARIOS, start=1):
        for mix in MIXES:
            if scenario in SEVERAL_QUEUES:
                scenario(lambda mix=mix: Checked(**mix))
            else:
                scenario(Checked(**mix))
        print(f"{number:2} passed in all {len(MIXES)} mixes: {scenario.__doc__}")
    print(f"{len(SCENARIOS)} of 10 scenarios passed")
    return 0 if len(SCENARIOS) == 10 else 1


if __name__ == "__main__":
    sys.exit(main())
