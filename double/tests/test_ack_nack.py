"""The Ack and nack section: marks, repeats, mark conflicts and their
refusals, the dead letter a nack becomes when its lease ends, and the lease
view of the `Consuming` surface, which shows the marks.

Ack and nack answer the lease's new `expires_at`; a test checks that answer
alongside the mark and everything else through the snapshot or the lease view.
Every refusal compares the complete snapshot before and after.
"""

import unittest
from dataclasses import replace

from pachinko_double.consuming import HeldRecordView
from pachinko_double.effects import FakeClock
from pachinko_double.model import DeadLetter, Lease, LeaseStatus, Mark, RecordStatus
from pachinko_double.queue import Queue
from pachinko_double.refusals import LeaseNotActive, LeaseNotYours, MarkConflict, RecordNotHeld

from .fixtures import DEAD_LETTER_TTL, LEASE_TTL, T0, batch, refused, scenario_queue, v7


def held_k() -> tuple[Queue, FakeClock, int]:
    """Pocket pk holds k at rank 1, payload v1, pulled by c1 at T0.

    pk stands at 0 and k at 1, so the next position is 2.
    """
    queue, clock = scenario_queue()
    queue.publish("pk", "k", 1, b"v1")
    return queue, clock, batch(queue, "c1", 10).lease


def record_keys(queue: Queue, pocket_key: str) -> list[str]:
    """The keys of every record pocket `pocket_key` has, by key."""
    return sorted(record.key for record in queue.snapshot().records_by_pocket[pocket_key])


def only_lease(queue: Queue, consumer_id: str = "c1") -> Lease:
    """The consumer's one active lease, read from the snapshot."""
    (lease,) = queue.snapshot().active_leases_by_consumer[consumer_id]
    assert lease.status is LeaseStatus.ACTIVE
    return lease


class AckTest(unittest.TestCase):
    # scenario: S040
    def test_an_ack_marks_a_held_record_and_removes_nothing(self) -> None:
        queue, _, lease_id = held_k()
        queue.publish("pk", "other", 1, b"o")
        before = queue.snapshot().record("pk", "k")
        assert before is not None
        expires_at = queue.ack("c1", lease_id, "pk", "k")
        self.assertEqual(expires_at, T0 + LEASE_TTL)
        state = queue.snapshot()
        record = state.record("pk", "k")
        assert record is not None
        self.assertEqual(
            (record.status, record.held_rank, record.held_payload, record.mark, record.nacked_at),
            (RecordStatus.HELD, 1, b"v1", Mark.ACKED, None),
        )
        self.assertIsNone(record.deferred_position)
        # The Rust asserts position 1, which rests on the first position being 0
        # (N04); the double asserts what the specification states: unchanged.
        self.assertEqual(record.position, before.position)
        self.assertEqual(record_keys(queue, "pk"), ["k", "other"], "nothing is removed")
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(expires_at, view.expires_at)
        self.assertEqual(view.records, (HeldRecordView("k", 1, b"v1", Mark.ACKED, held_trace_context=None),))
        self.assertEqual((state.superseded, state.dead_letters), ((), ()))

    # scenario: S041
    def test_an_ack_extends_the_lease(self) -> None:
        queue, clock = scenario_queue(lease_ttl=10)
        queue.publish("pk", "k", 1, b"v")
        lease_id = batch(queue, "c1", 10).lease
        self.assertEqual(only_lease(queue).expires_at, T0 + 10)
        clock.advance(4)
        self.assertEqual(queue.ack("c1", lease_id, "pk", "k"), T0 + 14)
        self.assertEqual(only_lease(queue).expires_at, T0 + 14)
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(view.expires_at, T0 + 14)

    # scenario: S042
    def test_rejected_acks_change_nothing_not_even_the_leases_expiry(self) -> None:
        queue, clock = scenario_queue()
        queue.publish("pk", "k", 1, b"v")
        queue.publish("pk", "queued", 1, b"q")
        queue.publish("other", "x", 1, b"x")
        mine = batch(queue, "c1", 1).lease
        theirs = batch(queue, "c2", 1).lease
        # Mark x in `other` with the opposing mark so `c1` acking x under `mine`
        # (and under `theirs`) pins `RecordNotHeld` (and `LeaseNotYours`) before `MarkConflict`.
        queue.nack("c2", theirs, "other", "x")
        clock.advance(500)
        # An id never seen before is judged by the lease it names, and `mine`
        # is c1's (`ConsumerIdAcceptedOnFirstUse`, spec note N22).
        strangers = refused(self, queue, LeaseNotYours, lambda: queue.ack("nobody", mine, "pk", "k"))
        self.assertEqual((strangers.action, strangers.consumer_id, strangers.lease_id), ("Ack", "nobody", mine))
        never = v7(0, 999)
        not_active = refused(self, queue, LeaseNotActive, lambda: queue.ack("c1", never, "pk", "k"))
        self.assertEqual((not_active.action, not_active.consumer_id, not_active.lease_id), ("Ack", "c1", never))
        not_yours = refused(self, queue, LeaseNotYours, lambda: queue.ack("c1", theirs, "other", "x"))
        self.assertEqual((not_yours.action, not_yours.consumer_id, not_yours.lease_id), ("Ack", "c1", theirs))
        # Absent, queued in the lease's pocket, and held (nacked) in another pocket.
        for key in ("absent", "queued", "x"):
            with self.subTest(key=key):
                not_held = refused(self, queue, RecordNotHeld, lambda: queue.ack("c1", mine, "pk", key))
                self.assertEqual((not_held.action, not_held.lease_id, not_held.pocket_key, not_held.record_key), ("Ack", mine, "pk", key))
        self.assertEqual(only_lease(queue, "c1").expires_at, T0 + LEASE_TTL, "no refusal moved the expiry")
        first = queue.ack("c1", mine, "pk", "k")
        self.assertEqual(first, T0 + 500 + LEASE_TTL)
        self.assertEqual(first, only_lease(queue, "c1").expires_at)
        self.assertEqual(queue.ack("c1", mine, "pk", "k"), first, "a repeat is not a refusal")


class NackTest(unittest.TestCase):
    # scenario: S049
    def test_rejected_nacks_change_nothing_and_create_no_dead_letter(self) -> None:
        queue, clock = scenario_queue()
        queue.publish("pk", "k", 1, b"v")
        queue.publish("pk", "queued", 1, b"q")
        queue.publish("other", "x", 1, b"x")
        mine = batch(queue, "c1", 1).lease
        theirs = batch(queue, "c2", 1).lease
        # Mark x in `other` with the opposing mark so `c1` nacking x under `mine`
        # (and under `theirs`) pins `RecordNotHeld` (and `LeaseNotYours`) before `MarkConflict`.
        queue.ack("c2", theirs, "other", "x")
        clock.advance(500)
        # An id never seen before is judged by the lease it names, and `mine`
        # is c1's (`ConsumerIdAcceptedOnFirstUse`, spec note N22).
        strangers = refused(self, queue, LeaseNotYours, lambda: queue.nack("nobody", mine, "pk", "k"))
        self.assertEqual((strangers.action, strangers.consumer_id, strangers.lease_id), ("Nack", "nobody", mine))
        never = v7(0, 999)
        not_active = refused(self, queue, LeaseNotActive, lambda: queue.nack("c1", never, "pk", "k"))
        self.assertEqual((not_active.action, not_active.consumer_id, not_active.lease_id), ("Nack", "c1", never))
        not_yours = refused(self, queue, LeaseNotYours, lambda: queue.nack("c1", theirs, "other", "x"))
        self.assertEqual((not_yours.action, not_yours.consumer_id, not_yours.lease_id), ("Nack", "c1", theirs))
        for key in ("absent", "queued", "x"):
            with self.subTest(key=key):
                not_held = refused(self, queue, RecordNotHeld, lambda: queue.nack("c1", mine, "pk", key))
                self.assertEqual((not_held.action, not_held.lease_id, not_held.pocket_key, not_held.record_key), ("Nack", mine, "pk", key))
        self.assertEqual(queue.snapshot().dead_letters, ())
        self.assertEqual(only_lease(queue, "c1").expires_at, T0 + LEASE_TTL)

    def test_a_nack_marks_the_held_record_with_its_time_and_extends_the_lease(self) -> None:
        # S047's first half, before the lease ends (its whole test is below).
        queue, clock, lease_id = held_k()
        clock.set(T0 + 20)
        self.assertEqual(queue.nack("c1", lease_id, "pk", "k"), T0 + 20 + LEASE_TTL)
        record = queue.snapshot().record("pk", "k")
        assert record is not None
        self.assertEqual(
            (record.status, record.held_rank, record.held_payload, record.mark, record.nacked_at),
            (RecordStatus.HELD, 1, b"v1", Mark.NACKED, T0 + 20),
        )
        self.assertEqual(only_lease(queue).expires_at, T0 + 20 + LEASE_TTL)
        self.assertEqual(queue.snapshot().dead_letters, (), "not before the lease ends")

    # scenario: S047
    def test_a_nack_marks_the_held_version_without_redelivery_and_dead_letters_it_at_the_lease_end(self) -> None:
        queue, clock, lease_id = held_k()
        clock.set(T0 + 20)
        expires_at = queue.nack("c1", lease_id, "pk", "k")
        self.assertEqual(expires_at, T0 + 20 + LEASE_TTL)
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(view.expires_at, T0 + 20 + LEASE_TTL, "the nack extended it")
        self.assertEqual(expires_at, view.expires_at)
        self.assertEqual(view.records, (HeldRecordView("k", 1, b"v1", Mark.NACKED, held_trace_context=None),))
        record = queue.snapshot().record("pk", "k")
        assert record is not None
        self.assertEqual(
            (record.status, record.nacked_at, record.deferred_position), (RecordStatus.HELD, T0 + 20, None)
        )
        self.assertEqual(queue.snapshot().dead_letters, (), "not before the end")
        again = batch(queue, "c1", 10)
        self.assertEqual((again.lease, again.records), (lease_id, ()), "no redelivery")
        self.assertEqual(only_lease(queue).expires_at, T0 + 20 + LEASE_TTL, "the pull within the lease extends it")
        clock.set(T0 + 30)
        queue.release("c1", lease_id)
        state = queue.snapshot()
        letter = DeadLetter("pk", "k", 1, b"v1", "c1", T0 + 20, T0 + 30 + DEAD_LETTER_TTL, trace_context=None)
        self.assertEqual(state.dead_letters, (letter,))
        self.assertEqual(state.records_by_pocket["pk"], ())
        self.assertLessEqual(state.dead_letters[0].nacked_at, state.dead_letters[0].expires_at, "NackedBeforeExpiry")

    # scenario: S086
    def test_a_repeat_nack_keeps_the_first_nacks_time(self) -> None:
        queue, clock, lease_id = held_k()
        clock.set(T0 + 10)
        self.assertEqual(queue.nack("c1", lease_id, "pk", "k"), T0 + 10 + LEASE_TTL)
        clock.set(T0 + 30)
        expires_at = queue.nack("c1", lease_id, "pk", "k")
        self.assertEqual(expires_at, T0 + 30 + LEASE_TTL)
        self.assertEqual(expires_at, only_lease(queue).expires_at)
        clock.set(T0 + 40)
        queue.release("c1", lease_id)
        self.assertEqual(
            queue.snapshot().dead_letters,
            (DeadLetter("pk", "k", 1, b"v1", "c1", T0 + 10, T0 + 40 + DEAD_LETTER_TTL, trace_context=None),),
        )


def marked_both_ways() -> tuple[Queue, FakeClock, str]:
    """pk with k1 and k2, both held by c1 from T0, then k1 nacked and k2 acked at T0 + 10."""
    queue, clock = scenario_queue()
    queue.publish("pk", "k1", 1, b"k1")
    queue.publish("pk", "k2", 1, b"k2")
    lease_id = batch(queue, "c1", 10).lease
    clock.set(T0 + 10)
    queue.nack("c1", lease_id, "pk", "k1")
    queue.ack("c1", lease_id, "pk", "k2")
    return queue, clock, lease_id


class RepeatAndConflictTest(unittest.TestCase):
    # scenario: S084
    def test_a_repeat_ack_or_nack_answers_like_the_first_extends_the_lease_and_changes_nothing_else(self) -> None:
        queue, clock = scenario_queue()
        queue.publish("pk", "k1", 1, b"k1")
        queue.publish("pk", "k2", 1, b"k2")
        lease_id = batch(queue, "c1", 10).lease
        clock.set(T0 + 10)
        self.assertEqual(queue.nack("c1", lease_id, "pk", "k1"), T0 + 10 + LEASE_TTL)
        self.assertEqual(queue.ack("c1", lease_id, "pk", "k2"), T0 + 10 + LEASE_TTL)
        self.assertEqual(only_lease(queue).expires_at, T0 + 10 + LEASE_TTL)
        clock.set(T0 + 30)
        before = queue.snapshot()
        (lease,) = before.leases
        expected = replace(before, latest=T0 + 30, leases=(replace(lease, expires_at=T0 + 30 + LEASE_TTL),))
        self.assertEqual(queue.ack("c1", lease_id, "pk", "k2"), T0 + 30 + LEASE_TTL)
        self.assertEqual(queue.nack("c1", lease_id, "pk", "k1"), T0 + 30 + LEASE_TTL)
        self.assertEqual(only_lease(queue).expires_at, T0 + 30 + LEASE_TTL)
        self.assertEqual(queue.snapshot(), expected, "a repeat moves the lease's expiry and latest, and nothing else")
        k1 = queue.snapshot().record("pk", "k1")
        assert k1 is not None
        self.assertEqual((k1.mark, k1.nacked_at), (Mark.NACKED, T0 + 10), "the first nack's time stands")

    # S084 runs both repeats at one time and compares once, so either could
    # miss its extension and the other would supply it. Here each repeat runs
    # alone, at its own time, and its snapshot is compared at once.
    def test_each_repeat_on_its_own_extends_the_lease_from_its_own_time(self) -> None:
        queue, clock, lease_id = marked_both_ways()
        for action, key, at in ((queue.ack, "k2", T0 + 30), (queue.nack, "k1", T0 + 50)):
            with self.subTest(key=key):
                clock.set(at)
                before = queue.snapshot()
                (lease,) = before.leases
                expected = replace(before, latest=at, leases=(replace(lease, expires_at=at + LEASE_TTL),))
                self.assertEqual(action("c1", lease_id, "pk", key), at + LEASE_TTL)
                self.assertEqual(queue.snapshot(), expected, "this repeat alone moves the expiry and latest, and nothing else")

    # scenario: S085
    def test_a_changed_mark_is_refused_as_a_mark_conflict_and_changes_nothing(self) -> None:
        queue, clock, lease_id = marked_both_ways()
        clock.set(T0 + 500)
        reads = clock.reads
        for name, action, key in (("Ack", queue.ack, "k1"), ("Nack", queue.nack, "k2")):
            with self.subTest(key=key):
                conflict = refused(self, queue, MarkConflict, lambda: action("c1", lease_id, "pk", key))
                self.assertEqual(
                    (conflict.action, conflict.consumer_id, conflict.lease_id, conflict.pocket_key, conflict.record_key),
                    (name, "c1", lease_id, "pk", key),
                )
                self.assertFalse(hasattr(conflict, "mark"), "MarkConflict carries no mark")
                text = str(conflict).lower()
                self.assertNotIn("acked", text)
                self.assertNotIn("nacked", text)
        self.assertEqual(clock.reads, reads, "a refused mark reads no clock (double's own check, spec note N28)")
        self.assertEqual(queue.snapshot().latest, T0 + 10, "a refused mark leaves latest alone")
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(
            view.records,
            (
                HeldRecordView("k1", 1, b"k1", Mark.NACKED, held_trace_context=None),
                HeldRecordView("k2", 1, b"k2", Mark.ACKED, held_trace_context=None),
            ),
            "the first marks stand",
        )
        self.assertEqual(view.expires_at, T0 + 10 + LEASE_TTL, "not even the lease's expiry moved")
        # The Rust's own proof, kept: T0 + 100 is still after latest (T0 + 10), so
        # setting back from T0 + 500 lets the renew extend from T0 + 100.
        clock.set(T0 + 100)
        queue.renew("c1", lease_id)
        self.assertEqual(only_lease(queue).expires_at, T0 + 100 + LEASE_TTL)

    # scenario: S117
    def test_ack_and_nack_check_pocket_key_after_lease_checks(self) -> None:
        queue, clock = scenario_queue()
        queue.publish("a/b", "k1", 1, b"v1")
        queue.publish("a/b", "k2", 1, b"v2")
        queue.publish("other", "k1", 1, b"v3")
        mine = batch(queue, "c1", 10).lease
        theirs = batch(queue, "c2", 10).lease
        clock.set(T0 + 500)
        # Wrong well-formed pocket_key on unmarked held record -> RecordNotHeld; state, mark, expiry and latest unchanged.
        for name, action in (("Ack", queue.ack), ("Nack", queue.nack)):
            with self.subTest(phase="unmarked", action=name):
                err = refused(self, queue, RecordNotHeld, lambda a=action: a("c1", mine, "other", "k1"))
                self.assertEqual((err.action, err.consumer_id, err.lease_id, err.pocket_key, err.record_key), (name, "c1", mine, "other", "k1"))
                self.assertEqual(queue.snapshot().latest, T0)
                self.assertEqual(only_lease(queue, "c1").expires_at, T0 + LEASE_TTL)
        # Own pocket_key marks k1 (acked) and k2 (nacked); wrong pocket_key on either -> RecordNotHeld, unchanged.
        marked_exp = queue.ack("c1", mine, "a/b", "k1")
        self.assertEqual(marked_exp, T0 + 500 + LEASE_TTL)
        self.assertEqual(queue.nack("c1", mine, "a/b", "k2"), marked_exp)
        clock.set(T0 + 600)
        for key, expected_mark in (("k1", Mark.ACKED), ("k2", Mark.NACKED)):
            for name, action in (("Ack", queue.ack), ("Nack", queue.nack)):
                with self.subTest(phase="marked", key=key, action=name):
                    err = refused(self, queue, RecordNotHeld, lambda a=action, k=key: a("c1", mine, "other", k))
                    self.assertEqual((err.pocket_key, err.record_key), ("other", key))
                    self.assertEqual(queue.snapshot().latest, T0 + 500)
                    self.assertEqual(only_lease(queue, "c1").expires_at, marked_exp)
                    rec = queue.snapshot().record("a/b", key)
                    assert rec is not None
                    self.assertIs(rec.mark, expected_mark)
        # Malformed pocket_key / record_key still follow LeaseNotActive -> LeaseNotYours -> RecordNotHeld.
        never = v7(0, 999)
        for name, action in (("Ack", queue.ack), ("Nack", queue.nack)):
            refused(self, queue, LeaseNotActive, lambda a=action: a("c1", never, "a//b", "bad/key"))
            refused(self, queue, LeaseNotYours, lambda a=action: a("c1", theirs, "a//b", "bad/key"))
            refused(self, queue, RecordNotHeld, lambda a=action: a("c1", mine, "a//b", "bad/key"))
        # C04: ("a/b", "c") vs ("a", "b/c") never print alike.
        e1 = RecordNotHeld("Ack", "c1", mine, "a/b", "c")
        e2 = RecordNotHeld("Ack", "c1", mine, "a", "b/c")
        self.assertNotEqual(str(e1), str(e2))


class LeaseViewTest(unittest.TestCase):
    # guarantee: HeldRecordsOldestFirst (spec note N23): the held records are
    # listed smallest position first.
    # scenario: S090
    def test_the_lease_read_shows_every_held_record_with_its_mark_smallest_position_first(self) -> None:
        queue, _ = scenario_queue()
        for key in ("z", "a", "m"):
            queue.publish("pk", key, 1, key.encode())
        lease_id = batch(queue, "c1", 10).lease
        queue.ack("c1", lease_id, "pk", "a")
        queue.nack("c1", lease_id, "pk", "m")
        view = queue.lease_view("c1")
        assert view is not None
        self.assertEqual(
            view.records,
            (
                HeldRecordView("z", 1, b"z", Mark.UNSETTLED, held_trace_context=None),
                HeldRecordView("a", 1, b"a", Mark.ACKED, held_trace_context=None),
                HeldRecordView("m", 1, b"m", Mark.NACKED, held_trace_context=None),
            ),
        )
        self.assertEqual((view.lease_id, view.pocket, view.expires_at), (lease_id, "pk", T0 + LEASE_TTL))

    def test_a_consumer_with_no_active_lease_sees_none(self) -> None:
        queue, _ = scenario_queue()
        self.assertIsNone(queue.lease_view("c1"))

    def test_it_shows_only_the_consumers_own_lease(self) -> None:
        queue, _ = scenario_queue()
        queue.publish("a", "a1", 1, b"a1")
        queue.publish("b", "b1", 1, b"b1")
        batch(queue, "c1", 10)
        batch(queue, "c2", 10)
        views = (queue.lease_view("c1"), queue.lease_view("c2"), queue.lease_view("c3"))
        shown = [None if v is None else (v.pocket, [r.key for r in v.records]) for v in views]
        self.assertEqual(shown, [("a", ["a1"]), ("b", ["b1"]), None])

    # guarantee: ConsumerIdAcceptedOnFirstUse (spec note N22): an id that holds
    # no active lease is shown no lease, whether or not it was ever sent before.
    # scenario: S096
    def test_the_lease_read_by_an_id_never_seen_before_answers_no_lease(self) -> None:
        queue, clock, _ = held_k()
        before, reads = queue.snapshot(), clock.reads
        self.assertIsNone(queue.lease_view("stranger"))
        self.assertEqual((queue.snapshot(), clock.reads), (before, reads))

    def test_reading_the_lease_view_changes_nothing_and_reads_no_clock(self) -> None:
        queue, clock, _ = held_k()
        before, reads = queue.snapshot(), clock.reads
        queue.lease_view("c1")
        self.assertEqual((queue.snapshot(), clock.reads), (before, reads))
