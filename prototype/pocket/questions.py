"""PROTOTYPE, throwaway. Small tries for the open questions. They decide nothing.

Each try asserts what it prints. The ten scenarios are in `scenarios.py`, and do not need this file.
"""

import random
from collections import Counter
from collections.abc import Callable

from outer_queue import DeadLetter, Lease, Queue
from pocket import Pocket, PocketQueue
from records import Refused, Shed
from scenarios import MIXES, Checked, check, consume, expiries, pocket_at, record_at, refused


def every_mix(**settings) -> list[Queue]:
    return [Checked(**mix, **settings) for mix in MIXES]


def pocket_state(q: Queue) -> dict[str, tuple[str, int | None]]:
    return {key: pocket_at(q, key) for key in q.pockets}


def whole(q: Queue) -> tuple:
    pockets = {key: (pocket_at(q, key), expiries(q, key)) for key in q.pockets}
    records = {key: p.records.records for key, p in q.pockets.items()}
    return pockets, records, q.discards, q.dead_letters, q.next_position, q.latest


def lease_ends_that_no_scenario_covers() -> None:
    """Lease ends outside the ten scenarios, in all six mixes"""
    # LeaseExpiryIdlesEmptyPocket: all records acked, then a lapse below the limit.
    # LeaseExpiryParksPocket: the same with a limit of 1, so the pocket parks with no records.
    for limit, state, count in [(3, "idle", 1), (1, "parked", 1)]:
        for q in every_mix(max_consecutive_expiries=limit):
            q.publish("A", "k", 1)  # A 0, k 1
            lease_id = q.pull("c1", 10, now=0).lease_id
            q.ack("c1", lease_id, "A", "k", now=0)
            q.tick(30)
            assert (pocket_at(q, "A"), expiries(q, "A")) == ((state, None), count)
            assert q.pockets["A"].records.records == {}
            assert q.next_position == 2
            assert q.publish("A", "k", 2) == "new_key"  # both revive in the same way
            assert pocket_at(q, "A") == ("queued", 3)
    print("   a lapse idles a pocket with no records left, and parks it if the limit is 1")


def nacks() -> None:
    """A nack: who did it and when, in all six mixes"""
    for q in every_mix():
        q.publish("A", "k", 1)  # A 0, k 1
        q.publish("A", "j", 1)  # j 2
        lease_id = q.pull("c1", 10, now=0).lease_id
        q.nack("c1", lease_id, "A", "k", now=7)
        q.nack("c1", lease_id, "A", "k", now=9)  # the first nack stands
        assert refused(q.ack, "c1", lease_id, "A", "k", 9) == "mark_conflict"
        q.publish("A", "k", 2)  # arrives at 3
        q.publish("A", "j", 2)  # arrives at 4
        q.publish("A", "j", 3)  # sheds j@2, which waited, and takes its place
        q.release("c1", lease_id, now=10)
        assert q.dead_letters == [DeadLetter("A", "k", 1, nacked_by="c1", nacked_at=7)]
        assert [(d.key, d.rank) for d in q.discards] == [("j", 2), ("j", 1)]
        assert record_at(q, "A", "k") == (2, 3)  # behind a nacked version: where it arrived
        assert record_at(q, "A", "j") == (3, 2)  # behind an unmarked one: the old place
        assert pocket_at(q, "A") == ("queued", 5)
    print("   nacked_at comes back as the pocket's note; nacked_by is added from the lease")


def question_1_when_to_clear_the_count() -> None:
    """Question 1: with the leases, a revival need not clear the count"""

    class ClearsEarly(Queue):
        """Forgets the count as soon as the pocket leaves the order, and not at a revival."""

        def _end_lease(self, lease, *, lapsed):
            super()._end_lease(lease, lapsed=lapsed)
            if self.pockets[lease.pocket_key].position is None:
                self.leases.reset_expiries(lease.pocket_key)

        def _reset_expiries(self, pocket):
            if pocket.state == "held":  # an ack or a nack, never a revival
                super()._reset_expiries(pocket)

    parked = 0
    for seed in range(200):
        late, early = Queue(max_consecutive_expiries=2), ClearsEarly(max_consecutive_expiries=2)
        for answers in walk(seed, [late, early]):
            assert answers[0] == answers[1]
            assert pocket_state(late) == pocket_state(early)
            for key, state in pocket_state(early).items():
                assert state[1] is not None or expiries(early, key) == 0
                parked += state[0] == "parked"
    assert parked > 50
    print("   the same answers, and the leases then keep nothing for an idle or parked pocket")


def question_2_what_is_stored() -> None:
    """Question 2: can `parked` be worked out too, as `records but no position`?"""

    def worked_out(pocket: Pocket) -> str:
        if pocket.position is None:
            return "parked" if pocket.records.records else "idle"
        return "held" if pocket.records.held() else "queued"

    differs = Counter()
    for seed in range(200):
        q = Queue(max_consecutive_expiries=1 + seed % 3)
        for _ in walk(seed, [q]):
            for pocket in q.pockets.values():
                if worked_out(pocket) != pocket.state:
                    differs[q.max_consecutive_expiries, pocket.state, worked_out(pocket)] += 1
    assert set(differs) == {(1, "parked", "idle")}
    print("   only if the limit is 1: a pocket that parked with no records then looks idle")


def question_3_two_calls() -> None:
    """Question 3: end the hold and place the pocket in two calls instead of one"""
    q = Queue()
    q.publish("A", "k", 1)
    lease_id = q.pull("c1", 10, now=0).lease_id
    q.ack("c1", lease_id, "A", "k", now=0)
    pocket = q.pockets["A"]
    pocket.records.end()  # first call
    assert pocket_at(q, "A") == ("idle", 0)  # idle, and it still has a position
    pocket.position = None  # second call
    assert pocket_at(q, "A") == ("idle", None)
    print("   it works, but between the calls the pocket breaks the rule that idle has no position")


KEEP, PARK = "keep", "park"


class ToldPocket(Pocket):
    """Is told to keep its place, to move to a number, or to park. Answers what became of it."""

    def end_hold(self, place: int | str, lent=None) -> tuple[str, list[Shed]]:
        position = {KEEP: self.position, PARK: None}.get(place, place)
        shed = super().end_hold(position, lent)
        return self.state, shed


class TellingQueue(Queue):
    """Never reads or compares `pocket.position` when a lease ends."""

    pocket_kind = ToldPocket

    def _end_lease(self, lease: Lease, *, lapsed: bool) -> None:
        pocket = self.pockets[lease.pocket_key]
        if not lapsed:
            self.leases.reset_expiries(pocket.key)
            place = self.next_position
        else:
            parks = self.leases.count_expiry(pocket.key) >= self.max_consecutive_expiries
            place = PARK if parks else KEEP
        fate, shed = pocket.end_hold(place)
        if fate == "queued":
            self.pocket_queue.add(pocket)
            if not lapsed:
                self._take_position()
        del self.leases.active[lease.id]
        for version in shed:
            self._keep_shed(pocket.key, version, self.latest, lease.consumer)


def question_3_say_keep_move_or_park() -> None:
    """Question 3: say keep, move or park, and answer what became of the pocket"""
    for seed in range(200):
        limit = 1 + seed % 3
        queues = [kind(max_consecutive_expiries=limit) for kind in (Queue, TellingQueue)]
        for answers in walk(seed, queues):
            assert answers[0] == answers[1]
            assert whole(queues[0]) == whole(queues[1])
            check(queues[1])
    print("   the same answers in 200 random runs, and the lease end reads no position")


def question_5_see_a_parked_pocket() -> None:
    """Question 5: see a parked pocket without changing it"""

    def look(q: Queue, key: str) -> dict:
        p = q.pockets[key]
        return {"state": p.state, "position": p.position, "records": len(p.records.records)}

    q = Queue(max_consecutive_expiries=1)
    for key in "AB":
        q.publish(key, "k", 1)
    q.pull("c1", 10, now=0)
    leased = {lease.id: lease.pocket_key for lease in q.leases.active.values()}
    lapsed = q.tick(30)
    # One way: the tick's report also names the pockets that it parked.
    assert [leased[i] for i in lapsed if q.pockets[leased[i]].state == "parked"] == ["A"]
    # Another: a read that changes nothing, for one pocket or for all.
    before = (q.next_position, q.latest, list(q.pocket_queue.heap))
    assert look(q, "A") == {"state": "parked", "position": None, "records": 1}
    assert [key for key in q.pockets if look(q, key)["state"] == "parked"] == ["A"]
    assert (q.next_position, q.latest, q.pocket_queue.heap) == before
    assert pocket_at(q, "A") == ("parked", None)
    print("   both ways work. Listing all parked pockets looks at every pocket, or needs an index")


class FirstServicePocket(Pocket):
    goes_first = True  # only a pocket that a publish has just created

    def revive(self, position: int) -> None:
        super().revive(position)
        self.goes_first = False

    def end_hold(self, position: int | None, lent=None) -> list[Shed]:
        lapsed = position is not None and position == self.position  # worked out from the number
        shed = super().end_hold(position, lent)
        self.goes_first = self.goes_first and lapsed and self.state == "queued"
        return shed


class FirstServiceToldPocket(ToldPocket):
    goes_first = True

    def revive(self, position: int) -> None:
        super().revive(position)
        self.goes_first = False

    def end_hold(self, place: int | str, lent=None) -> tuple[str, list[Shed]]:
        fate, shed = super().end_hold(place, lent)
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
    for q, kind in [(Queue(), FirstServicePocket), (TellingQueue(), FirstServiceToldPocket)]:
        q.pocket_kind, q.pocket_queue = kind, FirstServiceOrder()
        for key in "ABCD":
            q.publish(key, "k", 1)
        # A is released and goes to the back. B idles and is revived. C and D stay new.
        q.release("c1", q.pull("c1", 10, now=0).lease_id, now=0)
        assert consume(q, "B", limit=10) == "idle"
        q.publish("B", "k", 2)
        assert q.pull("c1", 10, now=0).pocket_key == "C"
        q.tick(30)  # a lapse keeps first service
        q.publish("E", "k", 1)  # the newest position, and a new pocket
        order = [q.pull(f"c{n}", 10, now=40).pocket_key for n in range(5)]
        assert order == ["C", "D", "E", "A", "B"]
    print("   yes, in both forms of question 3: a flag on the pocket and one more field in the index.")
    print("   Told keep, move or park, the pocket need not work out from a number that it lapsed")


def question_9_if_a_pocket_were_deleted() -> None:
    """Question 9: not a proposal. Whether ranks outlast a deleted pocket is open"""
    for ranks, forget in [("a", True), ("b", True), ("b", False), ("c", True), ("c", False)]:
        q = Queue(ranks=ranks)
        q.publish("A", "k", 5)
        assert consume(q, "A", limit=10) == "idle"
        del q.pockets["A"]  # by hand: no class can do this
        if forget:
            q.rank_store.pockets.pop("A", None)  # layout a has nothing here
            assert q.publish("A", "k", 4) == "created"
            check(q)
            print(f"   layout {ranks}, ranks gone with the pocket: k@4 is accepted, as if never seen")
            continue
        # PublishIntoNewPocket makes the pocket first, because it expects no remembered rank.
        assert refused(q.publish, "A", "k", 5) == "equal_rank"
        assert pocket_at(q, "A") == ("idle", 2)
        try:
            check(q)
        except AssertionError:
            print(f"   layout {ranks}, ranks kept: k@5 is refused, but an empty pocket is left behind")
        else:
            raise AssertionError("the empty pocket was not noticed")


def walk(seed: int, queues: list[Queue], steps: int = 120):
    """Do the same random calls on each queue. Yields every queue's answer to each call."""
    rng = random.Random(seed)
    now = 0
    for _ in range(steps):
        now += rng.choice([0, 0, 5, 40])
        call = rng.choice(["publish"] * 3 + ["pull", "pull", "mark", "mark", "end", "tick"])
        pocket_key, key, rank = rng.choice("AB"), rng.choice("kj"), rng.randint(0, 30)
        consumer, limit = rng.choice(["c1", "c2"]), rng.randint(0, 2)
        mark = rng.choice(["ack", "nack"])

        def one(q: Queue) -> object:
            lease = q.leases.of(consumer)
            try:
                if call == "publish":
                    return q.publish(pocket_key, key, rank, now)
                if call == "pull":
                    return q.pull(consumer, limit, now)
                if call == "tick":
                    return q.tick(now)
                if lease is None:
                    return None
                if call == "mark":
                    return getattr(q, mark)(consumer, lease.id, lease.pocket_key, key, now) or mark
                return q.release(consumer, lease.id, now)
            except Refused as error:
                return error.args[0]

        yield [one(q) for q in queues]


def the_six_mixes_agree() -> None:
    """Do the six mixes give the same answers? This compares them with each other only"""
    seen = Counter()

    for seed in range(300):
        queues = every_mix(max_consecutive_expiries=1 + seed % 3)
        for answers in walk(seed, queues):
            assert all(answer == answers[0] for answer in answers), answers
            assert all(whole(q) == whole(queues[0]) for q in queues)
            seen[answers[0] if isinstance(answers[0], str) else type(answers[0]).__name__] += 1
    wanted = "created new_key superseded stale equal_rank queued idle ack nack mark_conflict Batch"
    assert all(seen[name] > 50 for name in wanted.split()), seen
    print("   yes, in 300 runs of 120 random calls. It does not show that they follow the specification")


TRIES: list[Callable[[], None]] = [
    lease_ends_that_no_scenario_covers,
    nacks,
    question_1_when_to_clear_the_count,
    question_2_what_is_stored,
    question_3_two_calls,
    question_3_say_keep_move_or_park,
    question_5_see_a_parked_pocket,
    question_6_new_pocket_first,
    question_9_if_a_pocket_were_deleted,
    the_six_mixes_agree,
]

if __name__ == "__main__":
    for attempt in TRIES:
        print(attempt.__doc__)
        attempt()
