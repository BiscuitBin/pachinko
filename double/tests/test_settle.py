"""The Renew and release section: renew, release and fencing.

Renew answers the lease's new `expires_at` and release answers the pocket's
fate and the ended lease's id; a test checks that answer alongside the state in
the snapshot. A release's `Freed` rows are the lease-end module's (test_lease_end.py for its
rows on hand-built states). Every refusal compares the complete snapshot
before and after: lease actions naming a lease id never issued (S115), a second
release, and fencing, an action on an ended lease or another consumer's (S052,
S057, S068, S070).
"""

import unittest
from collections.abc import Callable

from pachinko_double.effects import FakeClock
from pachinko_double.inspection import Snapshot, View
from pachinko_double.model import Lease, LeaseStatus, Mark, Pocket, PocketFate, PocketStatus, Record, RecordStatus
from pachinko_double.pull import NoPocketAvailable
from pachinko_double.queue import Queue
from pachinko_double.refusals import LeaseNotActive, LeaseNotYours, RecordNotHeld
from pachinko_double.rules import Registry, Table, dispatch
from pachinko_double.settle import ACK, NACK, RELEASE, RENEW, Ack, Nack, Release, Renew

from .fixtures import (
    LEASE_TTL,
    T0,
    batch,
    config,
    held,
    lease,
    pocket,
    queued,
    refused,
    scenario_queue,
    scenario_setting,
    snapshot,
    two_pockets,
    v7,
)
from .test_publish import pocket_order
from .test_pull import RecordingOutcome


def short_lease() -> tuple[Queue, FakeClock, int]:
    """A 10 ms lease_ttl and one record held under c1's lease, pulled at T0."""
    queue, clock, _ = scenario_setting(lease_ttl=10)
    queue.publish("pk", "k", 1, b"v")
    return queue, clock, batch(queue, "c1", 10).lease


class RenewTest(unittest.TestCase):
    # scenario: S050
    def test_a_renew_extends_the_lease_to_now_plus_lease_ttl(self) -> None:
        queue, clock, lease_id = short_lease()
        clock.advance(6)
        self.assertEqual(queue.renew("c1", lease_id), T0 + 16)
        (lease,) = queue.snapshot().leases
        self.assertEqual((lease.id, lease.status), (lease_id, LeaseStatus.ACTIVE))
        self.assertEqual(lease.expires_at, T0 + 16)
        self.assertEqual(lease.granted_at, T0, "a renew is not a new grant")


class RenewGuardTest(unittest.TestCase):
    """Renew's guard is the specification's in full: the lease is active and
    the consumer's. It is asked directly, on a hand-built state with an
    ended lease, which no PD02 trigger reaches; the refusal itself is PD03's
    to test."""

    def test_it_holds_only_for_the_consumers_own_active_lease(self) -> None:
        state = snapshot(
            pockets=(pocket("p", PocketStatus.LEASED, position=0), pocket("q", PocketStatus.IDLE, position=None)),
            records=(held("p", "k", position=1),),
            leases=(
                lease(v7(0, 1), "p", "c1"),
                lease(v7(0, 0), "q", "c1", LeaseStatus.RELEASED, granted_at=0, expires_at=10, ended_at=5),
            ),
        )
        view = View(state, T0)
        (row,) = RENEW.rows
        cases = {
            ("c1", v7(0, 1)): True,
            ("c2", v7(0, 1)): False,
            ("c1", v7(0, 0)): False,
            ("c1", v7(0, 999)): False,
        }
        self.assertEqual({case: row.guard(view, Renew(*case)) for case in cases}, cases)


class NeverIssuedLeaseIdTest(unittest.TestCase):
    # scenario: S115
    def test_a_lease_action_naming_an_id_never_issued_is_refused_as_not_active_and_changes_nothing(self) -> None:
        queue, clock, own = short_lease()
        clock.advance(3)
        never = v7(0, 999)
        cases: tuple[tuple[str, str, Callable[[], object]], ...] = (
            ("Ack", "held", lambda: queue.ack("c1", never, "pk", "k")),
            ("Ack", "unheld", lambda: queue.ack("c1", never, "pk", "absent")),
            ("Nack", "held", lambda: queue.nack("c1", never, "pk", "k")),
            ("Nack", "unheld", lambda: queue.nack("c1", never, "pk", "absent")),
            ("Renew", "lease", lambda: queue.renew("c1", never)),
            ("Release", "lease", lambda: queue.release("c1", never)),
        )
        for action, case, call in cases:
            with self.subTest(action=action, case=case):
                err = refused(self, queue, LeaseNotActive, call)
                self.assertEqual((err.action, err.consumer_id, err.lease_id), (action, "c1", never))
        self.assertEqual([lease.id for lease in queue.snapshot().leases], [own])


def records_of(state: Snapshot, pocket_key: str) -> dict[str, Record]:
    """Pocket `pocket_key`'s records, by key."""
    return {record.key: record for record in state.records_by_pocket[pocket_key]}


def ended_lease(state: Snapshot, lease_id: int) -> Lease:
    """The lease with this id; an ended lease stays in the state (spec note N24)."""
    (found,) = (lease for lease in state.leases if lease.id == lease_id)
    return found


class ReleaseTest(unittest.TestCase):
    # scenario: S053
    def test_a_release_requeues_the_pocket_at_the_back_and_its_held_records_in_place(self) -> None:
        queue, clock = two_pockets()
        a2 = records_of(queue.snapshot(), "a")["a2"]
        lease_id = batch(queue, "c1", 10).lease
        queue.ack("c1", lease_id, "a", "a1")
        a1 = records_of(queue.snapshot(), "a")["a1"]
        self.assertEqual(
            (a1.status, a1.mark), (RecordStatus.HELD, Mark.ACKED), "an acked record stays until the lease ends"
        )
        clock.advance(7)
        next_position = queue.snapshot().next_position
        released = queue.release("c1", lease_id)
        self.assertIs(released[0], PocketFate.QUEUED)
        self.assertEqual(released, (PocketFate.QUEUED, lease_id))
        state = queue.snapshot()
        ended = ended_lease(state, lease_id)
        self.assertEqual(
            (ended.consumer, ended.status, ended.granted_at, ended.ended_at),
            ("c1", LeaseStatus.RELEASED, T0, T0 + 7),
        )
        (a,) = state.pockets_keyed("a")
        self.assertEqual((a.status, a.position, a.consecutive_expiries), (PocketStatus.QUEUED, next_position, 0))
        self.assertEqual(state.next_position, next_position + 1)
        self.assertEqual(records_of(state, "a"), {"a2": a2}, "a2 is queued in place, the acked a1 is consumed")
        self.assertEqual(pocket_order(state), ["b", "a"])
        self.assertEqual((state.active_leases_by_consumer.get("c1", ()), queue.lease_view("c1")), ((), None))
        self.assertEqual((state.superseded, state.dead_letters), ((), ()))
        self.assertEqual(batch(queue, "c1", 10).pocket, "b")

    # scenario: S055
    def test_a_release_idles_an_empty_pocket(self) -> None:
        queue, _ = two_pockets()
        lease_id = batch(queue, "c1", 10).lease
        for key in ("a1", "a2"):
            queue.ack("c1", lease_id, "a", key)
        before = queue.snapshot()
        (leased,) = before.pockets_keyed("a")
        self.assertEqual(leased.status, PocketStatus.LEASED)
        self.assertIsNotNone(leased.position, "a leased pocket has a position")
        released = queue.release("c1", lease_id)
        self.assertIs(released[0], PocketFate.IDLE)
        self.assertEqual(released, (PocketFate.IDLE, lease_id))
        state = queue.snapshot()
        ended = ended_lease(state, lease_id)
        self.assertEqual((ended.status, ended.ended_at), (LeaseStatus.RELEASED, T0))
        (idle,) = state.pockets_keyed("a")
        self.assertEqual(
            (idle.status, idle.consecutive_expiries, idle.position),
            (PocketStatus.IDLE, 0, None),
            "an idle pocket has no position (spec note N27)",
        )
        self.assertEqual(records_of(state, "a"), {}, "IdleHasNoRecords")
        self.assertEqual(state.next_position, before.next_position, "an idle pocket takes no position")
        self.assertEqual(pocket_order(state), ["b"])
        self.assertEqual(batch(queue, "c1", 10).pocket, "b")
        self.assertEqual(queue.pull("c2", 10), NoPocketAvailable("c2"))

    # scenario: S057
    def test_a_second_release_is_rejected_and_a_release_at_the_grant_instant_is_legal(self) -> None:
        queue, _, lease_id = short_lease()
        released = queue.release("c1", lease_id)
        self.assertIs(released[0], PocketFate.QUEUED)
        self.assertEqual(released, (PocketFate.QUEUED, lease_id))
        ended = ended_lease(queue.snapshot(), lease_id)
        self.assertEqual((ended.granted_at, ended.status, ended.ended_at), (T0, LeaseStatus.RELEASED, T0))
        self.assertGreaterEqual(ended.ended_at, ended.granted_at, "EndedAfterGrant")
        again = refused(self, queue, LeaseNotActive, lambda: queue.release("c1", lease_id))
        self.assertEqual((again.action, again.consumer_id, again.lease_id), ("Release", "c1", lease_id))

    # scenario: S035
    def test_a_consumer_with_a_lease_never_gets_no_pocket_available_or_another_pocket(self) -> None:
        queue, _ = two_pockets()
        lease_id = batch(queue, "c1", 1).lease
        again = batch(queue, "c1", 1)
        self.assertEqual((again.lease, again.pocket), (lease_id, "a"))
        theirs = batch(queue, "c2", 10).lease
        self.assertEqual(pocket_order(queue.snapshot()), [], "no pocket is queued")
        empty = batch(queue, "c1", 10)
        self.assertEqual((empty.lease, empty.pocket, empty.records), (lease_id, "a", ()))
        queue.release("c2", theirs)
        still = batch(queue, "c1", 10)
        self.assertEqual((still.lease, still.pocket), (lease_id, "a"))
        queue.release("c1", lease_id)
        other = batch(queue, "c1", 10)
        self.assertNotEqual(other.lease, lease_id)
        self.assertEqual(other.pocket, "b")


class FencingTest(unittest.TestCase):
    """Ack, nack, renew and release each require their lease to exist, be
    active and be the consumer's; the refusal is `LeaseNotActive` when no
    active lease has the id and `LeaseNotYours` when another consumer holds
    it, and each changes nothing."""

    # guarantee: ConsumerIdAcceptedOnFirstUse (spec notes N18 and N22): no rule
    # asks whether an id was sent before, so each action is judged by the
    # lease it names (`LeaseActionRefusals`: `LeaseNotActive` then `LeaseNotYours`).
    # scenario: S097
    def test_each_lease_action_by_an_id_never_seen_before_is_answered_by_the_lease_refusal(self) -> None:
        queue, clock, theirs = short_lease()
        clock.set(T0 + 500)
        reads = clock.reads
        actions: dict[str, Callable[[int], None]] = {
            "Ack": lambda lease_id: queue.ack("stranger", lease_id, "pk", "k"),
            "Nack": lambda lease_id: queue.nack("stranger", lease_id, "pk", "k"),
            "Renew": lambda lease_id: queue.renew("stranger", lease_id),
            "Release": lambda lease_id: queue.release("stranger", lease_id),
        }
        for lease_id, expected in ((v7(0, 999), LeaseNotActive), (theirs, LeaseNotYours)):
            for action, act in actions.items():
                with self.subTest(lease=lease_id, action=action):
                    err = refused(self, queue, expected, lambda: act(lease_id))
                    self.assertEqual((err.action, err.consumer_id, err.lease_id), (action, "stranger", lease_id))
        self.assertEqual(clock.reads, reads, "no refusal read the clock")
        self.assertEqual(queue.snapshot().latest, T0, "no refusal moved latest")

    # scenario: S100
    def test_every_remaining_lease_action_refusal_leaves_the_latest_time_alone(self) -> None:
        queue, clock, lease_id = short_lease()
        queue.publish("pk", "queued", 1, b"q")
        clock.set(T0 + 100)
        queue.renew("c1", lease_id)
        self.assertEqual(queue.snapshot().latest, T0 + 100)
        clock.set(T0 + 500)
        reads = clock.reads

        for action, key in ((queue.ack, "missing"), (queue.nack, "missing"), (queue.ack, "queued"), (queue.nack, "queued")):
            with self.subTest(key=key):
                err = refused(self, queue, RecordNotHeld, lambda: action("c1", lease_id, "pk", key))
                self.assertEqual((err.lease_id, err.pocket_key, err.record_key), (lease_id, "pk", key))
                self.assertEqual(queue.snapshot().latest, T0 + 100)

        for action, refusal_cls, target_lease in (
            (lambda: queue.ack("c2", lease_id, "pk", "k"), LeaseNotYours, lease_id),
            (lambda: queue.nack("c2", lease_id, "pk", "k"), LeaseNotYours, lease_id),
            (lambda: queue.renew("c2", lease_id), LeaseNotYours, lease_id),
            (lambda: queue.release("c2", lease_id), LeaseNotYours, lease_id),
            (lambda: queue.renew("c1", v7(0, 999)), LeaseNotActive, v7(0, 999)),
        ):
            err = refused(self, queue, refusal_cls, action)
            self.assertEqual(err.lease_id, target_lease)
            self.assertEqual(queue.snapshot().latest, T0 + 100)

        self.assertIsInstance(queue.pull("c3", 10), NoPocketAvailable)
        self.assertEqual(queue.snapshot().latest, T0 + 100)
        self.assertEqual(clock.reads, reads)

        queue.release("c1", lease_id)
        self.assertEqual(queue.snapshot().latest, T0 + 500)
        clock.set(T0 + 900)
        ended_reads = clock.reads
        for action in (
            lambda: queue.ack("c1", lease_id, "pk", "k"),
            lambda: queue.nack("c1", lease_id, "pk", "k"),
            lambda: queue.renew("c1", lease_id),
            lambda: queue.release("c1", lease_id),
        ):
            refused(self, queue, LeaseNotActive, action)
            self.assertEqual(queue.snapshot().latest, T0 + 500)
        self.assertEqual((reads, ended_reads), (clock.reads - 1, clock.reads))

    # scenario: S051
    def test_renewals_do_not_stack(self) -> None:
        queue, clock, lease_id = short_lease()
        clock.advance(4)
        queue.ack("c1", lease_id, "pk", "k")
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(view.expires_at, T0 + 14)
        clock.advance(2)
        queue.renew("c1", lease_id)
        first = only_lease(queue).expires_at
        queue.renew("c1", lease_id)
        second = only_lease(queue).expires_at
        self.assertEqual((first, second), (T0 + 16, T0 + 16))
        self.assertEqual(len(queue.snapshot().leases), 1)

    # scenario: S052
    def test_a_renew_of_an_ended_lease_is_rejected_and_moves_nothing(self) -> None:
        queue, clock, lease_id = short_lease()
        queue.release("c1", lease_id)
        clock.advance(3)
        ended = refused(self, queue, LeaseNotActive, lambda: queue.renew("c1", lease_id))
        self.assertEqual((ended.action, ended.lease_id), ("Renew", lease_id))
        batch(queue, "c1", 10)
        refused(self, queue, LeaseNotActive, lambda: queue.renew("c1", lease_id))

    # scenario: S068
    def test_a_consumer_that_re_claims_the_same_pocket_cannot_use_its_old_lease(self) -> None:
        queue, clock = scenario_queue()
        queue.publish("pk", "k", 1, b"v1")
        old = batch(queue, "c1", 10).lease
        queue.release("c1", old)
        queue.publish("pk", "k", 2, b"v2")
        new = batch(queue, "c1", 10)
        self.assertNotEqual(new.lease, old)
        self.assertEqual((new.pocket, [r.rank for r in new.records]), ("pk", [2]))
        clock.advance(5)
        actions = {
            "Renew": lambda: queue.renew("c1", old),
            "Ack": lambda: queue.ack("c1", old, "pk", "k"),
            "Nack": lambda: queue.nack("c1", old, "pk", "k"),
            "Release": lambda: queue.release("c1", old),
        }
        for name, action in actions.items():
            with self.subTest(action=name):
                ended = refused(self, queue, LeaseNotActive, action)
                self.assertEqual((ended.action, ended.consumer_id, ended.lease_id), (name, "c1", old))
        self.assertEqual(queue.ack("c1", new.lease, "pk", "k"), T0 + 5 + LEASE_TTL)

    # scenario: S070
    def test_a_consumer_cannot_act_on_another_consumers_lease(self) -> None:
        queue, _ = two_pockets()
        mine = batch(queue, "c1", 10).lease
        batch(queue, "c2", 10)

        def others(lease_id: int) -> dict[str, Callable[[], None]]:
            return {
                "Ack": lambda: queue.ack("c2", lease_id, "a", "a1"),
                "Nack": lambda: queue.nack("c2", lease_id, "a", "a1"),
                "Renew": lambda: queue.renew("c2", lease_id),
                "Release": lambda: queue.release("c2", lease_id),
            }

        for name, consumer_id, action in [
            *((name, "c2", act) for name, act in others(mine).items()),
            ("Ack", "c3", lambda: queue.ack("c3", mine, "a", "absent")),
            ("Nack", "c3", lambda: queue.nack("c3", mine, "a", "absent")),
        ]:
            with self.subTest(active=name, consumer=consumer_id):
                not_yours = refused(self, queue, LeaseNotYours, action)
                self.assertEqual((not_yours.action, not_yours.consumer_id, not_yours.lease_id), (name, consumer_id, mine))
        queue.release("c1", mine)
        for name, action in others(mine).items():
            with self.subTest(ended=name):
                ended = refused(self, queue, LeaseNotActive, action)
                self.assertEqual((ended.action, ended.consumer_id, ended.lease_id), (name, "c2", mine))


def only_lease(queue: Queue, consumer_id: str = "c1") -> Lease:
    """The consumer's one active lease, read from the snapshot."""
    (found,) = queue.snapshot().active_leases_by_consumer[consumer_id]
    return found


class ResetsOnHandBuiltStatesTest(unittest.TestCase):
    """A mark and a release reset the pocket's consecutive_expiries, and a
    repeat leaves it. These rows run on a hand-built pocket whose count is
    2, a count a lapse leaves before the pocket is claimed again; through
    `Queue`, S056, S064 and S077 in test_expiry.py show the same."""

    def view(self, mark: Mark, *more: Record) -> View:
        state = snapshot(
            config=config(max_consecutive_expiries=5),
            pockets=(pocket("p", PocketStatus.LEASED, position=0, consecutive_expiries=2),),
            records=(held("p", "k", position=1, mark=mark, nacked_at=T0 if mark is Mark.NACKED else None), *more),
            leases=(lease(v7(0, 1), "p", "c1", granted_at=T0, expires_at=T0 + 1_000),),
        )
        return View(state, T0 + 7)

    def pockets_written(self, table: Table, view: View, trigger: object) -> list[tuple[int, PocketStatus]]:
        outcome = RecordingOutcome()
        dispatch(table, view, outcome, trigger, registry=Registry())
        return [(e.consecutive_expiries, e.status) for kind, e in outcome.writes if isinstance(e, Pocket)]

    def test_a_first_mark_resets_the_count(self) -> None:
        for table, trigger in ((ACK, Ack("c1", v7(0, 1), "p", "k")), (NACK, Nack("c1", v7(0, 1), "p", "k"))):
            with self.subTest(table=table.trigger):
                written = self.pockets_written(table, self.view(Mark.UNSETTLED), trigger)
                self.assertEqual(written, [(0, PocketStatus.LEASED)])

    def test_a_repeat_leaves_the_pocket(self) -> None:
        cases = ((ACK, Mark.ACKED, Ack("c1", v7(0, 1), "p", "k")), (NACK, Mark.NACKED, Nack("c1", v7(0, 1), "p", "k")))
        for table, mark, trigger in cases:
            with self.subTest(table=table.trigger):
                self.assertEqual(self.pockets_written(table, self.view(mark), trigger), [])

    def test_a_release_resets_the_count_whichever_way_the_pocket_goes(self) -> None:
        requeue = self.view(Mark.ACKED, queued("p", "q", position=3))
        idle = self.view(Mark.ACKED)
        release = Release("c1", v7(0, 1))
        self.assertEqual(self.pockets_written(RELEASE, requeue, release), [(0, PocketStatus.QUEUED)])
        self.assertEqual(self.pockets_written(RELEASE, idle, release), [(0, PocketStatus.IDLE)])
