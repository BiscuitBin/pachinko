"""The Pull section: the claim of the front pocket, pulls within a lease, the
batch's size and order, `NoPocketAvailable`, the held set, and a consumer id's
first use.

Each scenario test drives `Queue`'s trigger methods. The batch is the pull's
answer, so it and its `expires_at` are read from `Queue.pull`'s return value;
the lease, its `granted_at` and `expires_at`, and each handed record's held
fields are checked through the snapshot as well.

The guard tests at the end ask the registered tables' guards and the batch's
`oldest` directly, on hand-built snapshots whose tuple order, key order and
position order disagree, which no state the scenarios reach can show.
"""

import inspect
import unittest

from pachinko_double.config import Config
from pachinko_double.effects import (
    MAX_COUNTER_74,
    MAX_TS_48,
    FakeClock,
    compose_v7,
    is_uuid_v7,
    next_uuid_v7,
)
from pachinko_double.inspection import ConfigValues, Snapshot, View
from pachinko_double.invariants import check
from pachinko_double.model import (
    MINUTE,
    Lease,
    LeaseStatus,
    Mark,
    PocketFate,
    PocketStatus,
    Record,
    RecordStatus,
    Timestamp,
)
from pachinko_double.pull import HANDED, PULL, Batch, Handed, NoPocketAvailable, NothingClaimed, Pull, oldest
from pachinko_double.queue import Queue
from pachinko_double.refusals import LeaseNotActive, PullRefused
from pachinko_double.rules import Defect, Registry, dispatch

from .fixtures import (
    DEFAULT_CONFIG,
    LEASE_TTL,
    T0,
    batch,
    config,
    held,
    keys,
    lease,
    new_queue,
    pocket,
    queued,
    refused,
    scenario_setting,
    snapshot,
    two_pockets,
    v7,
)


def publish(queue: Queue, pocket_key: str, record_key: str, rank: int = 1, payload: bytes | None = None) -> None:
    queue.publish(pocket_key, record_key, rank, record_key.encode() if payload is None else payload)


def pocket_of(count: int, **config_fields: int):
    """The scenarios' setting with records r0, r1, ... published into pocket pk."""
    queue, clock, lease_ids = scenario_setting(**config_fields)
    for index in range(count):
        publish(queue, "pk", f"r{index}")
    return queue, clock, lease_ids


def record(state: Snapshot, pocket_key: str, record_key: str) -> Record:
    found = state.record(pocket_key, record_key)
    assert found is not None, f"no record {pocket_key!r}/{record_key!r}"
    return found


def active_lease(state: Snapshot, consumer: str) -> Lease | None:
    """The consumer's active lease, by OneActiveLeasePerConsumer at most one."""
    found = state.active_leases_by_consumer.get(consumer, ())
    assert len(found) <= 1, found
    return found[0] if found else None


def held_keys(state: Snapshot, pocket_key: str) -> list[str]:
    """The pocket's held set, smallest position first."""
    return [r.key for r in sorted(state.held_by_pocket[pocket_key], key=lambda r: r.position)]


class FirstUseTest(unittest.TestCase):
    """`ConsumerIdAcceptedOnFirstUse`: a consumer id is the caller's, and
    nothing registers one (spec note N18)."""

    # scenario: S094
    def test_a_pull_by_an_id_never_seen_before_claims_a_pocket(self) -> None:
        queue, _, lease_ids = pocket_of(1)
        answer = batch(queue, "stranger", 10)
        state = queue.snapshot()
        (lease,) = state.leases
        self.assertEqual(lease_ids.drawn, 1)
        self.assertEqual((answer.consumer, answer.lease, answer.pocket), ("stranger", lease.id, "pk"))
        self.assertEqual([(r.key, r.rank, r.payload) for r in answer.records], [("r0", 1, b"r0")])
        self.assertEqual((lease.consumer, lease.pocket), ("stranger", "pk"))
        self.assertEqual((lease.status, lease.granted_at, lease.expires_at), (LeaseStatus.ACTIVE, T0, T0 + LEASE_TTL))
        (pocket,) = state.pockets_keyed("pk")
        self.assertEqual(pocket.status, PocketStatus.LEASED)
        self.assertEqual(active_lease(state, "stranger"), lease)
        self.assertEqual(check(state), ())

    # The double cannot tell two callers apart, which is the point: the two
    # callers are two calls that send one id.
    # scenario: S095
    def test_two_callers_with_one_id_share_one_lease(self) -> None:
        queue, clock = two_pockets()
        first = batch(queue, "shared", 1)
        self.assertEqual((first.pocket, keys(first)), ("a", ["a1"]))
        clock.advance(400)
        second = batch(queue, "shared", 1)
        self.assertEqual(
            (second.lease, second.pocket, keys(second)),
            (first.lease, "a", ["a2"]),
            "the second caller is handed its batch under the first's lease",
        )
        state = queue.snapshot()
        (lease,) = state.leases
        self.assertEqual((lease.id, lease.expires_at), (first.lease, T0 + 400 + LEASE_TTL), "and extends it")
        queued_pockets = [p.key for p in state.pockets if p.status is PocketStatus.QUEUED]
        self.assertEqual(queued_pockets, ["b"], "the second caller claimed nothing")
        self.assertEqual(check(state), ())
        self.assertEqual(
            queue.ack("shared", first.lease, "a", "a1"),
            T0 + 400 + LEASE_TTL,
            "either caller acks what the other was handed",
        )
        self.assertEqual(record(queue.snapshot(), "a", "a1").mark, Mark.ACKED)
        released = queue.release("shared", first.lease)
        self.assertIs(released[0], PocketFate.QUEUED)
        self.assertEqual(released, (PocketFate.QUEUED, first.lease))
        after = queue.snapshot()
        (ended,) = after.leases
        self.assertEqual((ended.id, ended.status), (first.lease, LeaseStatus.RELEASED))
        self.assertEqual(after.pockets_keyed("a")[0].status, PocketStatus.QUEUED)
        self.assertIsNone(queue.lease_view("shared"), "a release by one ends the lease for both")
        ended_refusal = refused(self, queue, LeaseNotActive, lambda: queue.renew("shared", first.lease))
        self.assertEqual(
            (ended_refusal.action, ended_refusal.consumer_id, ended_refusal.lease_id),
            ("Renew", "shared", first.lease),
        )
        self.assertEqual(check(queue.snapshot()), ())


class ClaimTest(unittest.TestCase):
    # scenario: S027
    def test_a_pull_claims_the_front_pocket_leases_it_and_holds_the_batch(self) -> None:
        queue, clock, lease_ids = pocket_of(2)
        clock.advance(5)
        answer = batch(queue, "c1", 10)
        now = T0 + 5
        state = queue.snapshot()
        (lease,) = state.leases
        self.assertEqual(lease_ids.drawn, 1)
        self.assertTrue(is_uuid_v7(answer.lease))
        self.assertEqual(answer.lease >> 80, now)
        self.assertEqual(state.last_lease_id, answer.lease)
        self.assertEqual((answer.consumer, answer.lease, answer.pocket), ("c1", lease.id, "pk"))
        self.assertEqual(answer.expires_at, now + LEASE_TTL)
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(view.lease_id, answer.lease)
        self.assertEqual(keys(answer), ["r0", "r1"])
        self.assertEqual([(r.rank, r.payload) for r in answer.records], [(1, b"r0"), (1, b"r1")])
        self.assertEqual((lease.consumer, lease.pocket), ("c1", "pk"))
        self.assertEqual((lease.status, lease.granted_at, lease.expires_at), (LeaseStatus.ACTIVE, now, now + LEASE_TTL))
        self.assertIsNone(lease.ended_at)
        (pocket,) = state.pockets_keyed("pk")
        self.assertEqual(pocket.status, PocketStatus.LEASED)
        self.assertEqual([p.key for p in state.pockets if p.status is PocketStatus.QUEUED], [])
        for key in ("r0", "r1"):
            held = record(state, "pk", key)
            self.assertEqual(held.status, RecordStatus.HELD)
            self.assertEqual((held.held_rank, held.held_payload), (1, key.encode()))
            self.assertEqual((held.mark, held.nacked_at, held.deferred_position), (Mark.UNSETTLED, None, None))
        self.assertEqual(held_keys(state, "pk"), ["r0", "r1"])
        self.assertEqual(active_lease(state, "c1"), lease)


class NoPocketTest(unittest.TestCase):
    # scenario: S033
    def test_a_pull_with_no_queued_pocket_returns_no_pocket_available_not_an_error(self) -> None:
        queue, _, lease_ids = scenario_setting()
        before = queue.snapshot()
        self.assertEqual(queue.pull("c1", 10), NoPocketAvailable("c1"))
        self.assertEqual(queue.snapshot(), before)
        self.assertEqual(queue.snapshot().leases, ())
        publish(queue, "pk", "a")
        batch(queue, "c1", 10)
        before, drawn = queue.snapshot(), lease_ids.drawn
        self.assertEqual(queue.pull("c2", 10), NoPocketAvailable("c2"))
        self.assertEqual(queue.snapshot(), before)
        self.assertIsNone(active_lease(queue.snapshot(), "c2"))
        self.assertEqual(lease_ids.drawn, drawn)


class WithinLeaseTest(unittest.TestCase):
    # scenario: S036
    def test_a_pull_under_a_lease_extends_the_lease(self) -> None:
        queue, clock, lease_ids = pocket_of(3)
        self.assertIsNone(active_lease(queue.snapshot(), "c1"))
        self.assertIsNone(queue.lease_view("c1"))
        first = batch(queue, "c1", 1)
        self.assertEqual(first.expires_at, T0 + LEASE_TTL)
        state = queue.snapshot()
        before = active_lease(state, "c1")
        assert before is not None
        self.assertEqual((before.pocket, before.expires_at), ("pk", T0 + LEASE_TTL))
        self.assertEqual(held_keys(state, "pk"), ["r0"])
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual((view.lease_id, view.pocket, view.expires_at), (first.lease, "pk", T0 + LEASE_TTL))
        self.assertEqual([held.key for held in view.records], ["r0"])
        clock.advance(400)
        second = batch(queue, "c1", 1)
        extended = T0 + 400 + LEASE_TTL
        self.assertEqual(second.expires_at, extended)
        state = queue.snapshot()
        after = active_lease(state, "c1")
        assert after is not None
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(
            (view.lease_id, view.pocket, view.expires_at),
            (first.lease, "pk", extended),
            "the consumer reads the extended expiry",
        )
        self.assertEqual([held.key for held in view.records], ["r0", "r1"])
        self.assertEqual(second.lease, first.lease)
        self.assertEqual(after.id, first.lease)
        self.assertEqual((after.granted_at, after.expires_at), (T0, extended))
        self.assertEqual(keys(second), ["r1"])
        self.assertEqual(held_keys(state, "pk"), ["r0", "r1"])
        self.assertEqual(len(state.leases), 1)
        self.assertEqual(lease_ids.drawn, 1)


class EmptyPullWithinLeaseTest(unittest.TestCase):
    """PullWithinLease sets `lease.expires_at = now + config.lease_ttl` whatever
    the batch holds, so a pull under a lease that hands nothing still extends
    it. No catalog row covers the empty batch; S036's pull hands a record."""

    def assert_extended(self, queue: Queue, lease_id: int, now: int) -> None:
        state = queue.snapshot()
        (lease,) = state.leases
        self.assertEqual((lease.id, lease.consumer, lease.status), (lease_id, "c1", LeaseStatus.ACTIVE))
        self.assertEqual((lease.granted_at, lease.expires_at), (T0, now + LEASE_TTL))

    def test_a_pull_on_a_drained_pocket_extends_the_lease(self) -> None:
        queue, clock, lease_ids = pocket_of(2)
        claim = batch(queue, "c1", 10)
        self.assertEqual(keys(claim), ["r0", "r1"])
        records = queue.snapshot().records
        clock.advance(400)
        answer = batch(queue, "c1", 10)
        self.assertEqual((answer.lease, answer.pocket, answer.records), (claim.lease, "pk", ()))
        self.assert_extended(queue, claim.lease, T0 + 400)
        self.assertEqual(queue.snapshot().records, records)
        self.assertEqual(lease_ids.drawn, 1)

    # scenario: S111
    def test_a_pull_with_limit_below_one_inside_a_held_lease_extends_the_lease_with_an_empty_batch(self) -> None:
        queue, clock, lease_ids = pocket_of(3)
        claim = batch(queue, "c1", 1)
        self.assertEqual(keys(claim), ["r0"])
        records, now = queue.snapshot().records, T0
        for advance, limit in ((300, 0), (200, -1), (100, -(2**63))):
            with self.subTest(limit=limit):
                clock.advance(advance)
                now += advance
                answer = batch(queue, "c1", limit)
                self.assertEqual((answer.lease, answer.pocket, answer.records), (claim.lease, "pk", ()))
                self.assert_extended(queue, claim.lease, now)
                self.assertEqual(queue.snapshot().records, records)
        self.assertEqual(lease_ids.drawn, 1)
        self.assertEqual(keys(batch(queue, "c1", 10)), ["r1", "r2"])


class BatchSizeTest(unittest.TestCase):
    """OldestFirst: the batch is the oldest queued records, at most
    min(limit, max_pull_batch) of them; inside a held lease a limit below 1
    yields an empty batch, and without one it yields NothingClaimed."""

    # scenario: S001
    def test_the_default_lease_ttl_and_pull_batch_apply(self) -> None:
        queue, _, _ = new_queue(Config(), now=T0)
        self.assertEqual((queue.snapshot().config.lease_ttl, queue.snapshot().config.max_pull_batch), (5 * MINUTE, 100))
        for index in range(101):
            publish(queue, "pk", f"r{index:03}")
        answer = batch(queue, "c1", 1_000)
        self.assertEqual(keys(answer), [f"r{index:03}" for index in range(100)])
        lease = active_lease(queue.snapshot(), "c1")
        assert lease is not None
        self.assertEqual(lease.expires_at, T0 + 5 * MINUTE)

    # scenario: S008
    def test_a_pull_batch_of_one_caps_every_pull_at_one_record(self) -> None:
        queue, _, _ = scenario_setting(max_pull_batch=1)
        for key in ("a", "b", "c"):
            publish(queue, "pk", key)
        self.assertEqual(keys(batch(queue, "c1", 100)), ["a"])
        self.assertEqual(keys(batch(queue, "c1", 2)), ["b"])
        self.assertEqual(keys(batch(queue, "c1", 1)), ["c"])

    # scenario: S028
    def test_a_positive_limit_returns_at_most_that_many_oldest_first_and_later_pulls_continue(self) -> None:
        queue, _, _ = pocket_of(5)
        first = batch(queue, "c1", 2)
        second = batch(queue, "c1", 2)
        third = batch(queue, "c1", 2)
        self.assertTrue(is_uuid_v7(first.lease))
        self.assertEqual((second.lease, third.lease), (first.lease, first.lease))
        self.assertEqual((keys(first), keys(second), keys(third)), (["r0", "r1"], ["r2", "r3"], ["r4"]))

    # scenario: S029
    def test_a_limit_above_max_pull_batch_is_capped(self) -> None:
        queue, _, _ = pocket_of(5, max_pull_batch=3)
        self.assertEqual(keys(batch(queue, "c1", 1_000)), ["r0", "r1", "r2"])

    # scenario: S030
    def test_a_limit_above_the_queued_count_returns_every_queued_record(self) -> None:
        queue, _, _ = pocket_of(3)
        self.assertEqual(keys(batch(queue, "c1", 50)), ["r0", "r1", "r2"])
        self.assertEqual(keys(batch(queue, "c1", 50)), [])

    # scenario: S031
    def test_a_pull_with_limit_zero_and_no_lease_answers_nothing_claimed_and_leaves_the_pocket_queued(self) -> None:
        queue, clock, lease_ids = pocket_of(2)
        queue.tick()
        clock.advance(50)
        before = queue.snapshot()
        assert before.latest is not None
        self.assertEqual(before.latest, T0)
        self.assertLess(before.latest, clock.now())
        reads = clock.reads
        self.assertEqual(queue.pull("c1", 0), NothingClaimed("c1"))
        self.assertEqual(queue.snapshot(), before)
        self.assertEqual(lease_ids.drawn, 0)
        self.assertEqual(clock.reads, reads)
        self.assertIsNone(queue.lease_view("c1"))
        claimed = batch(queue, "c2", 2)
        self.assertEqual((claimed.pocket, keys(claimed)), ("pk", ["r0", "r1"]))
        self.assertEqual(lease_ids.drawn, 1)

    # scenario: S032
    def test_a_pull_with_a_negative_limit_and_no_lease_answers_nothing_claimed(self) -> None:
        for limit in (-1, -(2**63)):
            with self.subTest(limit=limit):
                queue, clock, lease_ids = pocket_of(2)
                queue.tick()
                clock.advance(50)
                before = queue.snapshot()
                assert before.latest is not None
                self.assertEqual(before.latest, T0)
                self.assertLess(before.latest, clock.now())
                reads = clock.reads
                self.assertEqual(queue.pull("c1", limit), NothingClaimed("c1"))
                self.assertEqual(queue.snapshot(), before)
                self.assertEqual(lease_ids.drawn, 0)
                self.assertEqual(clock.reads, reads)
                self.assertIsNone(queue.lease_view("c1"))
                claimed = batch(queue, "c2", 10)
                self.assertEqual((claimed.pocket, keys(claimed)), ("pk", ["r0", "r1"]))

    # scenario: S110
    def test_a_pull_with_a_limit_below_one_and_no_lease_answers_nothing_claimed_with_no_pocket_queued(self) -> None:
        queue, clock, lease_ids = scenario_setting()
        queue.tick()
        clock.advance(50)
        for limit in (0, -1, -(2**63)):
            with self.subTest(queued=False, limit=limit):
                before = queue.snapshot()
                assert before.latest is not None
                self.assertEqual(before.latest, T0)
                self.assertLess(before.latest, clock.now())
                reads = clock.reads
                self.assertEqual(queue.pull("c1", limit), NothingClaimed("c1"))
                self.assertEqual(queue.snapshot(), before)
                self.assertEqual(clock.reads, reads)
                self.assertEqual(lease_ids.drawn, 0)
        publish(queue, "pk", "r0")
        batch(queue, "c1", 1)
        clock.advance(50)
        for limit in (0, -1, -(2**63)):
            with self.subTest(leased=True, limit=limit):
                before = queue.snapshot()
                assert before.latest is not None
                self.assertEqual(before.latest, T0 + 50)
                self.assertLess(before.latest, clock.now())
                reads = clock.reads
                self.assertEqual(queue.pull("c2", limit), NothingClaimed("c2"))
                self.assertEqual(queue.snapshot(), before)
                self.assertEqual(clock.reads, reads)
                self.assertEqual(lease_ids.drawn, 1)


class PocketOrderTest(unittest.TestCase):
    # scenario: S038
    def test_pockets_are_claimed_in_the_order_they_entered(self) -> None:
        queue, _, _ = scenario_setting()
        for pocket in ("b", "c", "a"):
            publish(queue, pocket, "k")
        self.assertEqual(batch(queue, "c1", 1).pocket, "b")
        self.assertEqual(batch(queue, "c2", 1).pocket, "c")
        self.assertEqual(batch(queue, "c3", 1).pocket, "a")

    # scenario: S039
    def test_a_second_consumer_never_receives_records_from_a_leased_pocket(self) -> None:
        queue, _, _ = pocket_of(3)
        publish(queue, "other", "o")
        self.assertEqual(batch(queue, "c1", 1).pocket, "pk")
        second = batch(queue, "c2", 10)
        self.assertEqual((second.pocket, keys(second)), ("other", ["o"]))
        self.assertEqual(queue.pull("c3", 10), NoPocketAvailable("c3"))
        self.assertEqual(keys(batch(queue, "c2", 10)), [])
        self.assertEqual(keys(batch(queue, "c1", 10)), ["r1", "r2"])
        state = queue.snapshot()
        self.assertEqual(held_keys(state, "pk"), ["r0", "r1", "r2"])
        self.assertEqual(held_keys(state, "other"), ["o"])


class RecordingOutcome:
    """Stands in for the apply step's `Outcome` when a test runs one row
    on a hand-built snapshot: it records what the row writes and answers."""

    def __init__(self) -> None:
        self.writes: list[tuple[str, object]] = []
        self.answers: list[object] = []
        self.drawn = 0
        self.allotted = 0

    def draw_lease_id(self, now: Timestamp) -> int:
        self.drawn += 1
        return v7(now, self.drawn)

    def allot_position(self) -> int:
        self.allotted += 1
        return 1_000 + self.allotted

    def create(self, entity: object) -> None:
        self.writes.append(("create", entity))

    def replace(self, entity: object) -> None:
        self.writes.append(("replace", entity))

    def remove(self, entity: object) -> None:
        self.writes.append(("remove", entity))

    def emit(self, event: object) -> None:
        self.writes.append(("emit", event))

    def answer(self, value: object) -> None:
        self.answers.append(value)


def run_pull(state: Snapshot, consumer: str, limit: int) -> RecordingOutcome:
    """Dispatch one Pull through the registered Pull table on a hand-built
    state, against a private registry so the fired record is untouched."""
    outcome = RecordingOutcome()
    dispatch(PULL, View(state, T0), outcome, Pull(consumer, limit), registry=Registry())
    return outcome


class OldestTest(unittest.TestCase):
    """`oldest` orders by position alone: here tuple order, key order and
    position order all disagree."""

    RECORDS = (queued(key="a", position=5), queued(key="b", position=2), queued(key="c", position=9), queued(key="d", position=1))

    def test_it_takes_the_n_smallest_positions_in_position_order(self) -> None:
        self.assertEqual([r.key for r in oldest(self.RECORDS, 2)], ["d", "b"])

    def test_it_takes_every_record_when_n_exceeds_their_count(self) -> None:
        self.assertEqual([r.key for r in oldest(self.RECORDS, 10)], ["d", "b", "a", "c"])

    def test_it_takes_none_when_n_is_not_positive(self) -> None:
        self.assertEqual((oldest(self.RECORDS, 0), oldest(self.RECORDS, -1)), ((), ()))


class PullRowsOnHandBuiltStatesTest(unittest.TestCase):
    """The Pull rows on states the scenarios cannot reach yet: pockets and
    records whose tuple order is not their position order."""

    def scrambled(self, config_values: ConfigValues = DEFAULT_CONFIG) -> Snapshot:
        # x and z are queued, x first in the tuple but z at the smaller
        # position; y is leased by c2 at the smallest position of all.
        return snapshot(
            config=config_values,
            pockets=(
                pocket("x", position=7),
                pocket("y", PocketStatus.LEASED, position=1),
                pocket("z", position=3),
            ),
            records=(
                queued("x", "x1", position=8),
                held("y", "y1", position=2),
                queued("z", "z3", position=40),
                queued("z", "z1", position=10),
                queued("z", "z2", position=20),
            ),
            leases=(lease(v7(0, 9), "y", "c2"),),
        )

    def test_the_claim_takes_the_queued_pocket_with_the_smallest_position(self) -> None:
        outcome = run_pull(self.scrambled(), "c1", 10)
        (answer,) = outcome.answers
        assert isinstance(answer, Batch)
        self.assertEqual((answer.pocket, answer.lease), ("z", v7(T0, 1)))
        self.assertEqual(keys(answer), ["z1", "z2", "z3"])
        handed = [event for kind, event in outcome.writes if kind == "emit"]
        self.assertEqual(handed, [Handed("z", "z1"), Handed("z", "z2"), Handed("z", "z3")])

    def test_the_claim_caps_the_batch_at_max_pull_batch(self) -> None:
        outcome = run_pull(self.scrambled(config(max_pull_batch=2)), "c1", 10)
        (answer,) = outcome.answers
        assert isinstance(answer, Batch)
        self.assertEqual(keys(answer), ["z1", "z2"])

    def test_the_claim_caps_the_batch_at_a_positive_limit(self) -> None:
        outcome = run_pull(self.scrambled(), "c1", 1)
        (answer,) = outcome.answers
        assert isinstance(answer, Batch)
        self.assertEqual(keys(answer), ["z1"])

    def test_a_pull_within_a_lease_hands_only_its_own_pockets_queued_records(self) -> None:
        state = snapshot(
            pockets=(pocket("y", PocketStatus.LEASED, position=1),),
            records=(held("y", "y1", position=2), queued("y", "y3", position=6), queued("y", "y2", position=4)),
            leases=(lease(v7(0, 9), "y", "c2"),),
        )
        outcome = run_pull(state, "c2", 10)
        (answer,) = outcome.answers
        assert isinstance(answer, Batch)
        self.assertEqual((answer.pocket, answer.lease, keys(answer)), ("y", v7(0, 9), ["y2", "y3"]))
        self.assertEqual(outcome.drawn, 0)

    # impl-choice (spec note N14): this state breaks UnleasedHasNoActiveLease, so
    # Queue never reaches it; it shows the Pull table's refusal is the only gap.
    def test_no_pull_rule_answers_an_active_lease_on_a_pocket_that_is_not_leased(self) -> None:
        state = snapshot(
            pockets=(pocket("y", PocketStatus.QUEUED, position=1),),
            records=(queued("y", "y1", position=2),),
            leases=(lease(v7(0, 9), "y", "c1"),),
        )
        view, trigger = View(state, T0), Pull("c1", 10)
        self.assertEqual([row.name for row in PULL.rows if row.guard(view, trigger)], [])
        outcome = RecordingOutcome()
        with self.assertRaises(PullRefused) as raised:
            dispatch(PULL, view, outcome, trigger, registry=Registry())
        self.assertEqual(raised.exception.consumer_id, "c1")
        self.assertEqual((outcome.writes, outcome.answers, outcome.drawn), ([], [], 0))


class PullGuardsTest(unittest.TestCase):
    """The four Pull guards are disjoint over the states the double reaches, and
    one of them always holds there."""

    def holding(self, queue: Queue, consumer: str, limit: int = 10) -> list[str]:
        view, trigger = View(queue.snapshot(), T0), Pull(consumer, limit)
        return [row.name for row in PULL.rows if row.guard(view, trigger)]

    def test_exactly_one_guard_holds_and_it_is_the_expected_rule(self) -> None:
        queue, _, _ = scenario_setting()
        self.assertEqual(self.holding(queue, "c1", 10), ["PullFindsNoPocket"])
        self.assertEqual(self.holding(queue, "c1", 0), ["PullClaimsNothing"])
        publish(queue, "pk", "a")
        self.assertEqual(self.holding(queue, "c1", 10), ["PullClaimsFrontPocket"])
        self.assertEqual(self.holding(queue, "c1", 0), ["PullClaimsNothing"])
        self.assertEqual(self.holding(queue, "c1", -1), ["PullClaimsNothing"])
        batch(queue, "c1", 1)
        self.assertEqual(self.holding(queue, "c1", 10), ["PullWithinLease"])
        self.assertEqual(self.holding(queue, "c1", 0), ["PullWithinLease"])
        self.assertEqual(self.holding(queue, "c2", 10), ["PullFindsNoPocket"])
        self.assertEqual(self.holding(queue, "c2", 0), ["PullClaimsNothing"])
        publish(queue, "other", "o")
        self.assertEqual(self.holding(queue, "c2", 10), ["PullClaimsFrontPocket"])
        self.assertEqual(self.holding(queue, "c2", 0), ["PullClaimsNothing"])
        self.assertEqual(self.holding(queue, "c1", 10), ["PullWithinLease"])


class HoldRecordGuardTest(unittest.TestCase):
    """HoldRecord's guard needs a record of that key that is queued; with none,
    the Handed table answers a defect."""

    def test_it_holds_for_a_queued_record_only(self) -> None:
        state = snapshot(
            pockets=(pocket("p", PocketStatus.LEASED, position=0),),
            records=(queued("p", "q", position=1), held("p", "h", position=2)),
            leases=(lease(v7(0, 1), "p", "c"),),
        )
        view = View(state, T0)
        guard = HANDED.rows[0].guard
        self.assertEqual(
            [guard(view, Handed("p", key)) for key in ("q", "h", "missing")],
            [True, False, False],
        )
        with self.assertRaises(Defect):
            dispatch(HANDED, view, RecordingOutcome(), Handed("p", "h"), registry=Registry())


class BatchShapeTest(unittest.TestCase):
    # The batch is computed before HoldRecord moves its records (spec note N13):
    # its records are the entities the pull read, as they stood before it.
    def test_the_batch_holds_the_records_as_they_stood_before_the_pull(self) -> None:
        queue, _, _ = pocket_of(3)
        before = queue.snapshot()
        answer = batch(queue, "c1", 2)
        self.assertEqual(answer.records, (record(before, "pk", "r0"), record(before, "pk", "r1")))
        after = queue.snapshot()
        self.assertEqual([record(after, "pk", key).held_payload for key in ("r0", "r1")], [b"r0", b"r1"])


class PullSignatureTest(unittest.TestCase):
    # Queue.pull's return annotation once named the pull module from inside the
    # class, where `pull` is the method, so evaluating it raised.
    def test_queue_pulls_annotations_name_its_three_answers(self) -> None:
        self.assertEqual(
            inspect.get_annotations(Queue.pull)["return"],
            Batch | NoPocketAvailable | NothingClaimed,
        )


class _ScriptedLeaseIds:
    """Hands back scripted ids first, then falls back to `next_uuid_v7`."""

    def __init__(self, script: list[int]) -> None:
        self._script = list(script)
        self.seen: list[tuple[Timestamp, int]] = []

    def next_id(self, at: Timestamp, last: int) -> int:
        self.seen.append((at, last))
        if self._script:
            return self._script.pop(0)
        return next_uuid_v7(at, last, 0)


class _SteppingClock:
    """Advances by 1 ms on every read and counts reads."""

    def __init__(self, start: Timestamp) -> None:
        self._next = start
        self.reads = 0

    def now(self) -> Timestamp:
        self.reads += 1
        value = self._next
        self._next += 1
        return value


class LeaseIdsTest(unittest.TestCase):
    """Lease-id scenarios S104 to S107 (decision 0025)."""

    # scenario: S104
    def test_lease_ids_only_rise_and_a_stepped_id_does_not_move_the_queues_time(self) -> None:
        clock = FakeClock(T0)
        source = _ScriptedLeaseIds([])
        queue = Queue(Config(lease_ttl=LEASE_TTL), clock=clock, lease_ids=source)
        for p in ("a", "b", "c", "d"):
            publish(queue, p, "r0")
        first = batch(queue, "c1", 1).lease
        second = batch(queue, "c2", 1).lease
        self.assertGreater(second, first)
        self.assertEqual((first >> 80, second >> 80), (T0, T0))

        clock.set(T0 + 100)
        third = batch(queue, "c3", 1).lease
        self.assertEqual(third >> 80, T0 + 100)

        # Clock set back below queue.latest: Queue hands held time at = T0 + 100,
        # so both the id's timestamp and granted_at stay T0 + 100 while the id rises.
        clock.set(T0 + 50)
        fourth = batch(queue, "c4", 1).lease
        self.assertGreater(fourth, third)
        self.assertEqual(fourth >> 80, T0 + 100)
        self.assertEqual(source.seen[3][0], T0 + 100, "Queue hands source the held time at")
        fourth_lease = active_lease(queue.snapshot(), "c4")
        assert fourth_lease is not None
        self.assertEqual((fourth_lease.granted_at, fourth_lease.expires_at), (T0 + 100, T0 + 100 + LEASE_TTL))

        # Rollover at max_v7_at(T0) steps id to T0 + 1 while granted_at and latest stay T0.
        rollover = _ScriptedLeaseIds([compose_v7(T0, MAX_COUNTER_74)])
        q2 = Queue(Config(lease_ttl=LEASE_TTL), clock=FakeClock(T0), lease_ids=rollover)
        for p in ("p1", "p2", "p3"):
            publish(q2, p, "r0")
        full = batch(q2, "c1", 1).lease
        stepped = batch(q2, "c2", 1).lease
        self.assertGreater(stepped, full)
        self.assertEqual(stepped >> 80, T0 + 1)
        self.assertEqual(q2.snapshot().latest, T0, "a stepped id leaves queue.latest alone")
        stepped_lease = active_lease(q2.snapshot(), "c2")
        assert stepped_lease is not None
        self.assertEqual((stepped_lease.granted_at, stepped_lease.expires_at), (T0, T0 + LEASE_TTL))

        after_step = batch(q2, "c3", 1).lease
        self.assertGreater(after_step, stepped)
        self.assertEqual(after_step >> 80, T0 + 1)
        self.assertEqual(q2.snapshot().latest, T0)
        after_lease = active_lease(q2.snapshot(), "c3")
        assert after_lease is not None
        self.assertEqual((after_lease.granted_at, after_lease.expires_at), (T0, T0 + LEASE_TTL))

    # scenario: S105
    def test_a_claim_reads_the_clock_once_and_a_non_rising_lease_id_fails_without_changing_state(self) -> None:
        stepping = _SteppingClock(T0)
        q_step = Queue(Config(lease_ttl=LEASE_TTL), clock=stepping, lease_ids=_ScriptedLeaseIds([]))
        publish(q_step, "p", "r0")
        reads_before = stepping.reads
        ans = batch(q_step, "c1", 1)
        self.assertEqual(stepping.reads - reads_before, 1)
        claimed = active_lease(q_step.snapshot(), "c1")
        assert claimed is not None
        self.assertEqual(ans.lease >> 80, claimed.granted_at)

        # 0 on first claim, active repeat, lower id, and ended-lease repeat each fail with Defect.
        clock = FakeClock(T0)
        q_zero = Queue(Config(lease_ttl=LEASE_TTL), clock=clock, lease_ids=_ScriptedLeaseIds([0]))
        publish(q_zero, "a", "r0")
        before = q_zero.snapshot()
        rb = clock.reads
        with self.assertRaisesRegex(Defect, "is not above last_lease_id"):
            q_zero.pull("c1", 1)
        self.assertEqual((clock.reads - rb, q_zero.snapshot()), (1, before))

        first = v7(T0, 5)
        lower = v7(T0, 4)
        clock = FakeClock(T0)
        q = Queue(Config(lease_ttl=LEASE_TTL), clock=clock, lease_ids=_ScriptedLeaseIds([first, first, lower, first]))
        for p in ("a", "b"):
            publish(q, p, "r0")
        self.assertEqual(batch(q, "c1", 1).lease, first)
        for label in ("active repeat", "lower id"):
            before = q.snapshot()
            rb = clock.reads
            with self.subTest(case=label), self.assertRaisesRegex(Defect, "is not above last_lease_id"):
                q.pull("c2", 1)
            self.assertEqual((clock.reads - rb, q.snapshot()), (1, before))
        q.release("c1", first)
        before = q.snapshot()
        rb = clock.reads
        with self.assertRaisesRegex(Defect, "is not above last_lease_id"):
            q.pull("c2", 1)
        self.assertEqual((clock.reads - rb, q.snapshot()), (1, before))

    # scenario: S106
    def test_a_claim_fails_on_non_v7_out_of_range_or_exhausted_id_without_changing_state(self) -> None:
        wrong_ver = ((T0 + 200) << 80) | (4 << 76) | (2 << 62) | 1
        wrong_var = ((T0 + 200) << 80) | (7 << 76) | (3 << 62) | 1
        for bad in (wrong_ver, wrong_var):
            clock = FakeClock(T0)
            q = Queue(Config(lease_ttl=LEASE_TTL), clock=clock, lease_ids=_ScriptedLeaseIds([v7(T0, 0), bad]))
            publish(q, "a", "r0")
            publish(q, "b", "r0")
            batch(q, "c1", 1)
            before, rb = q.snapshot(), clock.reads
            with self.subTest(bad=hex(bad)), self.assertRaises(Defect):
                q.pull("c2", 1)
            self.assertEqual((clock.reads - rb, q.snapshot()), (1, before))

        # at >= 2^48 raises Defect and changes nothing.
        clock = FakeClock(MAX_TS_48 + 1)
        q_over = Queue(Config(lease_ttl=LEASE_TTL), clock=clock, lease_ids=_ScriptedLeaseIds([]))
        publish(q_over, "a", "r0")
        before, rb = q_over.snapshot(), clock.reads
        with self.assertRaises(Defect):
            q_over.pull("c1", 1)
        self.assertEqual((clock.reads - rb, q_over.snapshot()), (1, before))

        # Exhausted at MAX_UUIDV7 raises Defect and changes nothing.
        clock = FakeClock(T0)
        q_max = Queue(
            Config(lease_ttl=LEASE_TTL), clock=clock, lease_ids=_ScriptedLeaseIds([compose_v7(MAX_TS_48, MAX_COUNTER_74)])
        )
        publish(q_max, "a", "r0")
        publish(q_max, "b", "r0")
        batch(q_max, "c1", 1)
        before, rb = q_max.snapshot(), clock.reads
        with self.assertRaises(Defect):
            q_max.pull("c2", 1)
        self.assertEqual((clock.reads - rb, q_max.snapshot()), (1, before))

    # scenario: S107
    def test_every_lease_has_a_unique_id_at_or_below_the_last_granted(self) -> None:
        queue, _ = two_pockets()
        first = batch(queue, "c1", 1).lease
        second = batch(queue, "c2", 1).lease
        state = queue.snapshot()
        self.assertEqual(len(state.leases), 2)
        self.assertLess(first, second)
        self.assertEqual(state.last_lease_id, second)
        self.assertEqual(check(state), ())


class DuplicateLeaseIdTest(unittest.TestCase):
    def test_a_claim_with_an_existing_lease_id_raises_defect_and_leaves_latest_alone(self) -> None:
        dup = v7(100, 0)

        class DuplicateLeaseIds:
            def __init__(self) -> None:
                self.drawn = 0

            def next_id(self, at: Timestamp, last: int) -> int:
                self.drawn += 1
                return dup

        clock = FakeClock(100)
        lease_ids = DuplicateLeaseIds()
        queue = Queue(clock=clock, lease_ids=lease_ids)
        publish(queue, "p1", "k1")
        publish(queue, "p2", "k2")

        first = batch(queue, "c1", 10)
        self.assertEqual((first.lease, first.pocket), (dup, "p1"))
        self.assertEqual(queue.snapshot().latest, 100)

        clock.set(500)
        before = queue.snapshot()
        with self.assertRaisesRegex(Defect, "is not above last_lease_id"):
            queue.pull("c2", 10)
        self.assertEqual(lease_ids.drawn, 2)
        self.assertEqual(queue.snapshot(), before)
        self.assertEqual(queue.snapshot().latest, 100)


class TraceContextPullTest(unittest.TestCase):
    # scenario: S118
    def test_both_pull_rules_project_trace_context_identically_and_ack_consumes_it(self) -> None:
        from pachinko_double.model import TraceContext

        ctx_full = TraceContext("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01", "vendor=1\tk=v")
        ctx_no_state = TraceContext("not-a-w3c-traceparent", None)
        queue, _, _ = scenario_setting()
        queue.publish("pk", "r0", 1, b"v0", trace_context=ctx_full)
        queue.publish("pk", "r1", 2, b"v1", trace_context=ctx_no_state)
        queue.publish("pk", "r2", 3, b"v2", trace_context=None)
        queue.publish("pk", "r3", 4, b"v3", trace_context=ctx_full)

        first = batch(queue, "c1", 1)
        self.assertEqual([(r.key, r.trace_context) for r in first.records], [("r0", ctx_full)])
        second = batch(queue, "c1", 10)
        self.assertEqual(second.lease, first.lease)
        self.assertEqual(
            [(r.key, r.trace_context) for r in second.records],
            [("r1", ctx_no_state), ("r2", None), ("r3", ctx_full)],
        )
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(
            [(r.key, r.held_trace_context) for r in view.records],
            [("r0", ctx_full), ("r1", ctx_no_state), ("r2", None), ("r3", ctx_full)],
        )
        for key in ("r0", "r1", "r2", "r3"):
            queue.ack("c1", first.lease, "pk", key)
        queue.release("c1", first.lease)
        after = queue.snapshot()
        self.assertEqual(after.records, ())
        self.assertEqual(after.superseded, ())
        self.assertEqual(after.dead_letters, ())
        self.assertEqual(check(after), ())
