"""The Publish section: the five Publish rules and the publish refusals
(`RankOutOfRange`, `InvalidRecordName` and `EqualRank`).

Each test drives `Queue.publish`, checks the `PublishOutcome` value it answers,
and reads the resulting state through the snapshot, except PublishGuardsTest,
which asks the registered Publish table's guards directly whether the
specification's disjoint-guards claim holds.
"""

import random
import unittest

from pachinko_double.effects import FakeClock
from pachinko_double.inspection import Snapshot, View
from pachinko_double.model import (
    MAX_RECORD_NAME_BYTES,
    PocketStatus,
    PublishOutcome,
    Record,
    RecordStatus,
    ShedReason,
    SupersededRecord,
    valid_pocket_key,
    valid_record_name,
)
from pachinko_double.publish import PUBLISH, Publish
from pachinko_double.queue import Queue
from pachinko_double.refusals import EqualRank, InvalidRecordName, RankOutOfRange

from .fixtures import (
    SUPERSEDED_TTL,
    T0,
    batch,
    keys,
    new_queue,
    refused,
    scenario_queue,
    two_pockets,
)


def publish(queue: Queue, pocket_key: str, record_key: str, rank: int, payload: bytes) -> None:
    queue.publish(pocket_key, record_key, rank, payload)


def record(state: Snapshot, pocket_key: str, record_key: str) -> Record:
    found = state.record(pocket_key, record_key)
    assert found is not None, f"no record {pocket_key!r}/{record_key!r}"
    return found


def pocket_order(state: Snapshot) -> list[str]:
    """The queued pockets' keys, smallest position first: the pocket order."""
    queued = sorted((p for p in state.pockets if p.status is PocketStatus.QUEUED), key=lambda p: p.position)
    return [p.key for p in queued]


class NewPocketTest(unittest.TestCase):
    # scenario: S011
    def test_a_publish_into_a_new_pocket_creates_a_queued_pocket_and_record(self) -> None:
        queue, _ = scenario_queue()
        self.assertEqual(queue.snapshot().next_position, 0)
        self.assertIs(queue.publish("pk", "a", 3, b"x"), PublishOutcome.CREATED)
        state = queue.snapshot()
        (pocket,) = state.pockets_keyed("pk")
        self.assertEqual((pocket.status, pocket.position, pocket.consecutive_expiries), (PocketStatus.QUEUED, 0, 0))
        created = record(state, "pk", "a")
        self.assertEqual((created.position, created.status), (1, RecordStatus.QUEUED))
        self.assertEqual((created.rank, created.payload), (3, b"x"))
        self.assertEqual(state.next_position, 2)
        self.assertEqual(pocket_order(state), ["pk"])

    # scenario: S013
    def test_the_same_record_key_in_two_pockets_is_two_records(self) -> None:
        queue, _ = scenario_queue()
        self.assertIs(queue.publish("one", "k", 1, b"x"), PublishOutcome.CREATED)
        self.assertIs(queue.publish("two", "k", 1, b"y"), PublishOutcome.CREATED)
        state = queue.snapshot()
        one, two = record(state, "one", "k"), record(state, "two", "k")
        self.assertEqual((one.rank, one.payload), (1, b"x"))
        self.assertEqual((two.rank, two.payload), (1, b"y"))
        self.assertNotEqual(one.position, two.position)
        self.assertEqual(state.superseded, ())


class ExistingKeyTest(unittest.TestCase):
    # scenario: S014
    def test_a_supersede_replaces_rank_and_payload_in_place_and_sheds_the_loser(self) -> None:
        queue, clock = scenario_queue()
        publish(queue, "pk", "a", 1, b"old")
        publish(queue, "pk", "b", 1, b"b")
        clock.advance(7)
        self.assertIs(queue.publish("pk", "a", 2, b"new"), PublishOutcome.SUPERSEDED)
        state = queue.snapshot()
        kept = record(state, "pk", "a")
        self.assertEqual((kept.position, kept.status), (1, RecordStatus.QUEUED))
        self.assertEqual((kept.rank, kept.payload), (2, b"new"))
        self.assertEqual(state.next_position, 3)
        now = T0 + 7
        self.assertEqual(
            state.superseded,
            (
                SupersededRecord(
                    "pk", "a", 1, b"old", ShedReason.SUPERSEDED, now, now + SUPERSEDED_TTL, trace_context=None
                ),
            ),
        )

    # scenario: S016
    def test_a_stale_publish_is_shed_not_applied_and_not_an_error(self) -> None:
        queue, clock = scenario_queue()
        publish(queue, "pk", "a", 5, b"kept")
        clock.advance(3)
        pocket_before = queue.snapshot().pockets
        self.assertIs(queue.publish("pk", "a", 4, b"late"), PublishOutcome.STALE)
        state = queue.snapshot()
        kept = record(state, "pk", "a")
        self.assertEqual((kept.rank, kept.payload), (5, b"kept"))
        self.assertEqual(state.next_position, 2)
        self.assertEqual(state.pockets, pocket_before)
        now = T0 + 3
        self.assertEqual(
            state.superseded,
            (SupersededRecord("pk", "a", 4, b"late", ShedReason.STALE, now, now + SUPERSEDED_TTL, trace_context=None),),
        )

    # scenario: S017
    def test_an_equal_rank_publish_is_rejected(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", 2, b"first")
        before = queue.snapshot()
        with self.assertRaises(EqualRank) as raised:
            publish(queue, "pk", "a", 2, b"second")
        refused = raised.exception
        self.assertEqual((refused.pocket_key, refused.record_key, refused.rank), ("pk", "a", 2))
        self.assertEqual(queue.snapshot(), before)

    # scenario: S018
    def test_negative_and_zero_ranks_order_like_integers(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", -5, b"m5")
        self.assertIs(queue.publish("pk", "a", -1, b"m1"), PublishOutcome.SUPERSEDED)
        self.assertIs(queue.publish("pk", "a", 0, b"z"), PublishOutcome.SUPERSEDED)
        self.assertIs(queue.publish("pk", "a", -2, b"m2"), PublishOutcome.STALE)
        state = queue.snapshot()
        kept = record(state, "pk", "a")
        self.assertEqual((kept.rank, kept.payload), (0, b"z"))
        self.assertEqual(
            [(shed.rank, shed.reason) for shed in state.superseded],
            [(-5, ShedReason.SUPERSEDED), (-1, ShedReason.SUPERSEDED), (-2, ShedReason.STALE)],
        )


class PublishThenPullTest(unittest.TestCase):
    """Publish rows whose Rust tests finish with a pull: what was published is
    what the pull hands out."""

    # scenario: S012
    def test_a_publish_of_a_new_key_appends_to_an_existing_pocket(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", 1, b"x")
        self.assertIs(queue.publish("pk", "b", 7, b"y"), PublishOutcome.NEW_KEY)
        state = queue.snapshot()
        self.assertEqual(len(state.pockets), 1)
        self.assertEqual(state.pockets_keyed("pk")[0].position, 0)
        appended = record(state, "pk", "b")
        self.assertEqual((appended.position, appended.status), (2, RecordStatus.QUEUED))
        self.assertEqual(state.next_position, 3)
        self.assertEqual(keys(batch(queue, "c1", 10)), ["a", "b"])

    # scenario: S015
    def test_repeated_supersede_keeps_the_first_slot_and_sheds_every_loser(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", 1, b"v1")
        publish(queue, "pk", "b", 1, b"b")
        for rank, payload in ((2, b"v2"), (3, b"v3"), (4, b"v4")):
            self.assertIs(queue.publish("pk", "a", rank, payload), PublishOutcome.SUPERSEDED)
        state = queue.snapshot()
        kept = record(state, "pk", "a")
        self.assertEqual((kept.position, kept.rank, kept.payload), (1, 4, b"v4"))
        self.assertEqual(
            [(shed.rank, shed.payload, shed.reason) for shed in state.superseded],
            [(1, b"v1", ShedReason.SUPERSEDED), (2, b"v2", ShedReason.SUPERSEDED), (3, b"v3", ShedReason.SUPERSEDED)],
        )
        answer = batch(queue, "c1", 10)
        self.assertEqual(keys(answer), ["a", "b"])
        self.assertEqual((answer.records[0].rank, answer.records[0].payload), (4, b"v4"))

    # scenario: S019
    def test_large_ranks_keep_full_precision_across_supersede_and_stale(self) -> None:
        low, high = -(2**63), 2**63 - 1
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", low, b"min")
        for rank, payload in ((low + 1, b"min+1"), (high - 1, b"max-1"), (high, b"max")):
            self.assertIs(queue.publish("pk", "a", rank, payload), PublishOutcome.SUPERSEDED)
        self.assertIs(queue.publish("pk", "a", high - 1, b"late"), PublishOutcome.STALE)
        state = queue.snapshot()
        kept = record(state, "pk", "a")
        self.assertEqual((kept.rank, kept.payload), (high, b"max"))
        self.assertEqual(
            [(shed.rank, shed.reason) for shed in state.superseded],
            [
                (low, ShedReason.SUPERSEDED),
                (low + 1, ShedReason.SUPERSEDED),
                (high - 1, ShedReason.SUPERSEDED),
                (high - 1, ShedReason.STALE),
            ],
        )
        answer = batch(queue, "c1", 1)
        self.assertEqual(answer.records[0].rank, high)
        self.assertEqual(record(queue.snapshot(), "pk", "a").held_rank, high)

    def test_a_rank_with_more_digits_than_str_allows_is_refused_too(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", 5, b"a5")
        before = queue.snapshot()
        for bad in (10**4300, -(10**4300)):
            for key in ("a", "b"):
                with self.subTest(key=key, sign=bad > 0):
                    err = refused(self, queue, RankOutOfRange, lambda bad=bad, key=key: queue.publish("pk", key, bad, b"x"))
                    self.assertTrue(err.rank == bad, "the refusal does not carry the rank sent")
                    self.assertTrue(queue.snapshot() == before, "a refused publish changed the queue")

    def test_a_rank_that_is_not_an_int_is_refused_as_out_of_range(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "pk", "a", 5, b"a5")
        before = queue.snapshot()
        for bad in (1.5, 5.0, "5", None):
            with self.subTest(rank=bad):
                err = refused(self, queue, RankOutOfRange, lambda bad=bad: queue.publish("pk", "a", bad, b"x"))
                self.assertEqual(err.rank, bad)
                self.assertEqual(queue.snapshot(), before)

    # scenario: S112
    def test_a_rank_outside_signed_64_bit_range_is_refused_and_changes_nothing(self) -> None:
        out_of_range = (-(2**63) - 1, 2**63)

        def assert_refused(queue: Queue, clock: FakeClock, pocket_key: str, record_key: str) -> None:
            before = queue.snapshot()
            latest_before = before.latest
            clock.set(T0 + 500)
            reads = clock.reads
            for bad in out_of_range:
                with self.subTest(pocket=pocket_key, key=record_key, rank=bad):
                    err = refused(
                        self,
                        queue,
                        RankOutOfRange,
                        lambda bad=bad: queue.publish(pocket_key, record_key, bad, b"ignored"),
                    )
                    self.assertEqual((err.pocket_key, err.record_key, err.rank), (pocket_key, record_key, bad))
                    self.assertEqual(clock.reads, reads)
                    self.assertEqual(queue.snapshot().latest, latest_before)
                    self.assertEqual(queue.snapshot(), before)

        # Fresh pocket.
        fresh, fresh_clock = scenario_queue()
        assert_refused(fresh, fresh_clock, "pk", "a")

        # Existing pocket: fresh key, queued key, held unsettled key, held deferred key.
        queue, clock = scenario_queue()
        publish(queue, "pk", "a", 5, b"a5")
        assert_refused(queue, clock, "pk", "b")
        assert_refused(queue, clock, "pk", "a")

        clock.set(T0 + 10)
        lease_id = batch(queue, "c1", 10).lease
        assert_refused(queue, clock, "pk", "a")
        publish(queue, "pk", "a", 6, b"a6")
        assert_refused(queue, clock, "pk", "a")
        queue.release("c1", lease_id)

        # Parked pocket stays parked with its expiry count intact.
        parked, parked_clock = scenario_queue(max_consecutive_expiries=1, lease_ttl=10)
        publish(parked, "pk", "a", 1, b"v1")
        batch(parked, "c1", 1)
        parked_clock.set(T0 + 10)
        parked.tick()
        (pk,) = parked.snapshot().pockets_keyed("pk")
        self.assertEqual((pk.status, pk.consecutive_expiries), (PocketStatus.PARKED, 1))
        assert_refused(parked, parked_clock, "pk", "a")
        assert_refused(parked, parked_clock, "pk", "b")

    # Payloads are bytes (spec note N02) and keys are str, compared exactly.
    # scenario: S020
    def test_payload_bytes_and_keys_round_trip_unchanged(self) -> None:
        every_byte = bytes(range(256))
        pocket_key, record_key = "my-bucket/2026/\u00fcn\u00efcode \U0001f600", "key \u03b1\u03b2 1"
        queue, _ = scenario_queue()
        publish(queue, pocket_key, record_key, 1, every_byte)
        answer = batch(queue, "c1", 1)
        self.assertEqual(answer.pocket, pocket_key)
        self.assertEqual(answer.records[0].key, record_key)
        self.assertEqual(answer.records[0].payload, every_byte)
        held = record(queue.snapshot(), pocket_key, record_key)
        self.assertEqual((held.key, held.held_payload, held.payload), (record_key, every_byte, every_byte))
        # No normalisation: case, whitespace, backslash and Unicode forms stay distinct.
        self.assertIs(queue.publish("A/b", "k", 1, b"u"), PublishOutcome.CREATED)
        self.assertIs(queue.publish("a/b", "k", 1, b"l"), PublishOutcome.CREATED)
        self.assertIs(queue.publish(" a /b", "k", 1, b"s"), PublishOutcome.CREATED)
        self.assertIs(queue.publish("a\\b", "k", 1, b"bs"), PublishOutcome.CREATED)
        self.assertIs(queue.publish("a/caf\u00e9", "k", 1, b"nfc"), PublishOutcome.CREATED)
        self.assertIs(queue.publish("a/cafe\u0301", "k", 1, b"nfd"), PublishOutcome.CREATED)

    # scenario: S116
    def test_invalid_record_names_are_refused_without_changing_state_or_reading_the_clock(self) -> None:
        queue, clock = scenario_queue()
        # Valid boundaries: exact 1,024 UTF-8 bytes, dot-prefixed names, literal "%2F".
        self.assertIs(queue.publish("p" * 1022, "k", 1, b"v"), PublishOutcome.CREATED)
        self.assertIs(queue.publish(".hidden/sub", "receipt.v1.pdf", 1, b"v"), PublishOutcome.CREATED)
        self.assertIs(queue.publish("a", "x%2Fy", 1, b"v"), PublishOutcome.CREATED)
        # "ab" is a valid record key, so the pair below is refused for its length alone.
        self.assertIs(queue.publish("x", "ab", 1, b"v"), PublishOutcome.CREATED)

        invalid = [
            ("", "k"),
            ("a", ""),
            ("/a", "k"),
            ("a/", "k"),
            ("a//b", "k"),
            ("a", "b/c"),
            (".", "k"),
            ("..", "k"),
            ("a/./b", "k"),
            ("a/../b", "k"),
            ("a", "."),
            ("a", ".."),
            ("a\0b", "k"),
            ("a\rb", "k"),
            ("a\nb", "k"),
            ("a", "k\0"),
            ("a", "k\r"),
            ("a", "k\n"),
            ("p" * 1023, "k"),
            # Two keys each valid in another name, too long only together.
            ("p" * 1022, "ab"),
            # An empty record key, where the bytes would fit exactly.
            ("p" * 1023, ""),
            ("/".join(["a"] * 100_000), "k"),
            ("a/" + "\U0001f600" * 256, "k"),
            ("\ud800", "k"),
            ("a", "\udfff"),
        ]
        clock.set(T0 + 500)
        before = queue.snapshot()
        reads_before = clock.reads
        for pocket_key, record_key in invalid:
            with self.subTest(pocket_key=repr(pocket_key), record_key=repr(record_key)):
                err = refused(self, queue, InvalidRecordName, lambda p=pocket_key, r=record_key: queue.publish(p, r, 1, b"v"))
                self.assertEqual((err.pocket_key, err.record_key), (pocket_key, record_key))
                self.assertEqual(queue.snapshot(), before)
                self.assertEqual(clock.reads, reads_before)
        # RankOutOfRange beats InvalidRecordName when both fail, also reading no clock.
        rank_err = refused(self, queue, RankOutOfRange, lambda: queue.publish("", "b/c", 2**63, b"v"))
        self.assertEqual((rank_err.pocket_key, rank_err.record_key, rank_err.rank), ("", "b/c", 2**63))
        self.assertEqual(clock.reads, reads_before)
        # C04: ("a/b", "c") and ("a", "b/c") do not print alike.
        e1 = InvalidRecordName("a/b", "c")
        e2 = InvalidRecordName("a", "b/c")
        self.assertNotEqual(str(e1), str(e2))

    def test_valid_record_name_implies_valid_with_x_property(self) -> None:
        """Property test for the assumption PocketKeyValid rests on: whenever
        valid_record_name(p, k) holds, valid_record_name(p, "x") and
        valid_pocket_key(p) also hold, including for long and multi-byte keys."""
        rng = random.Random(20261215)
        all_chars = ["a", "x", "0", "-", "_", ".", "/", "\0", "\r", "\n", " ", "é", "中", "\U0001f600", "\ud800"]
        safe_chars = ["a", "b", "x", "0", "-", "_", ".", " ", "é", "中", "\U0001f600"]
        near_units = ["a", "b/", "x", ".h", "é", "中", "\U0001f600"]
        key_units = ["a", "x", ".k", "é", "中", "\U0001f600"]

        def safe_seg() -> str:
            seg = "".join(rng.choices(safe_chars, k=rng.randint(1, 16)))
            return f"{seg}a" if seg in (".", "..") else seg

        valid = long_valid = multibyte_valid = invalid = 0
        for case in range(900):
            kind = case % 3
            if kind == 0:
                p = "".join(rng.choices(all_chars, k=rng.randint(0, 40)))
                k = "".join(rng.choices(all_chars, k=rng.randint(0, 20)))
            elif kind == 1:
                p = "/".join(safe_seg() for _ in range(rng.randint(1, 8)))
                k = safe_seg()
            else:
                target = MAX_RECORD_NAME_BYTES - rng.randint(0, 140)
                parts: list[str] = []
                total = 0
                while total < target:
                    piece = rng.choice(near_units)
                    piece_len = len(piece.encode("utf-8"))
                    if total + piece_len > target:
                        break
                    parts.append(piece)
                    total += piece_len
                p = "".join(parts).rstrip("/")
                k = "".join(rng.choices(key_units, k=rng.randint(1, 10)))

            if valid_record_name(p, k):
                valid += 1
                p_bytes = len(p.encode("utf-8"))
                k_bytes = len(k.encode("utf-8"))
                if p_bytes + 1 + k_bytes >= 900:
                    long_valid += 1
                if p_bytes > len(p) or k_bytes > len(k):
                    multibyte_valid += 1
                self.assertTrue(valid_record_name(p, "x"), f"({p!r}, {k!r})")
                self.assertTrue(valid_pocket_key(p), f"({p!r}, {k!r})")
            else:
                invalid += 1

        self.assertGreaterEqual(valid, 200)
        self.assertGreaterEqual(long_valid, 50)
        self.assertGreaterEqual(multibyte_valid, 100)
        self.assertGreaterEqual(invalid, 100)

    # scenario: S022
    def test_publishing_into_a_queued_pocket_does_not_move_it_in_the_pocket_order(self) -> None:
        queue, _ = scenario_queue()
        publish(queue, "first", "a", 1, b"a")
        publish(queue, "second", "a", 1, b"a")
        publish(queue, "first", "b", 1, b"b")
        publish(queue, "first", "a", 2, b"a2")
        publish(queue, "first", "a", 0, b"a0")
        state = queue.snapshot()
        (first,) = state.pockets_keyed("first")
        self.assertEqual((first.position, first.status), (0, PocketStatus.QUEUED))
        self.assertEqual(pocket_order(state), ["first", "second"])
        self.assertEqual(batch(queue, "c1", 1).pocket, "first")


class RevivalTest(unittest.TestCase):
    # scenario: S023
    def test_a_publish_revives_an_idle_pocket_at_the_back(self) -> None:
        queue, _ = two_pockets()
        lease_id = batch(queue, "c1", 10).lease
        queue.ack("c1", lease_id, "a", "a1")
        queue.ack("c1", lease_id, "a", "a2")
        queue.release("c1", lease_id)
        (a,) = queue.snapshot().pockets_keyed("a")
        self.assertEqual((a.status, a.position), (PocketStatus.IDLE, None))
        publish(queue, "c", "c1", 1, b"c")
        next_position = queue.snapshot().next_position
        self.assertIs(queue.publish("a", "a3", 1, b"a3"), PublishOutcome.NEW_KEY)
        state = queue.snapshot()
        (a,) = state.pockets_keyed("a")
        self.assertEqual(a.status, PocketStatus.QUEUED)
        self.assertEqual(record(state, "a", "a3").position, next_position, "PublishNewKey takes its position first")
        self.assertEqual(a.position, next_position + 1, "then the revive: the back")
        self.assertEqual(a.consecutive_expiries, 0)
        self.assertEqual(state.next_position, next_position + 2)
        self.assertEqual(pocket_order(state), ["b", "c", "a"])
        publish(queue, "a", "a4", 1, b"a4")
        (a,) = queue.snapshot().pockets_keyed("a")
        self.assertEqual(a.position, next_position + 1, "a queued pocket stays put")

    # Revive corner 1: publishing a key an idle pocket held and lost answers new_key and revives it.
    # scenario: S109
    def test_a_publish_of_a_lost_key_into_an_idle_pocket_answers_new_key_and_revives_it(self) -> None:
        queue, _ = two_pockets()
        a_lease = batch(queue, "c1", 10).lease
        queue.ack("c1", a_lease, "a", "a1")
        queue.ack("c1", a_lease, "a", "a2")
        queue.release("c1", a_lease)
        self.assertEqual(queue.snapshot().pockets_keyed("a")[0].status, PocketStatus.IDLE)
        self.assertIs(queue.publish("a", "a1", 1, b"a1"), PublishOutcome.NEW_KEY)
        self.assertEqual(queue.snapshot().pockets_keyed("a")[0].status, PocketStatus.QUEUED)
        self.assertEqual(pocket_order(queue.snapshot()), ["b", "a"])

    # scenario: S108
    def test_a_publish_into_a_parked_pocket_with_no_records_revives_it(self) -> None:
        queue, clock = scenario_queue(lease_ttl=10, max_consecutive_expiries=1)
        publish(queue, "p", "k1", 1, b"v1")
        publish(queue, "other", "o1", 1, b"o1")
        lease_id = batch(queue, "c1", 10).lease
        queue.ack("c1", lease_id, "p", "k1")
        clock.advance(10)
        queue.tick()
        (parked,) = queue.snapshot().pockets_keyed("p")
        self.assertEqual((parked.status, parked.position, parked.consecutive_expiries), (PocketStatus.PARKED, None, 1))
        self.assertEqual(queue.snapshot().records_by_pocket["p"], ())
        next_position = queue.snapshot().next_position
        self.assertIs(
            queue.publish("p", "k1", 1, b"v1"),
            PublishOutcome.NEW_KEY,
            "a publish into a parked pocket with no records answers new_key and revives it",
        )
        state = queue.snapshot()
        (revived,) = state.pockets_keyed("p")
        self.assertEqual(
            (revived.status, revived.position, revived.consecutive_expiries),
            (PocketStatus.QUEUED, next_position + 1, 0),
        )
        self.assertEqual(pocket_order(state), ["other", "p"])


class PublishGuardsTest(unittest.TestCase):
    """The specification's claim that the Publish guards are disjoint, over
    every state Publish can meet: no pocket, a pocket without the key, a queued
    record, a held record with nothing deferred and one with a deferred version,
    for both in-range and out-of-range ranks."""

    def holding(self, queue: Queue, rank: int, pocket_key: str = "pk", record_key: str = "a") -> list[str]:
        view = View(queue.snapshot(), T0)
        trigger = Publish(pocket_key, record_key, rank, b"v")
        return [row.name for row in PUBLISH.rows if row.guard(view, trigger)]

    def test_at_most_one_guard_holds_and_it_is_the_expected_rule(self) -> None:
        empty, _ = scenario_queue()
        self.assertEqual(self.holding(empty, 1), ["PublishIntoNewPocket"])
        self.assertEqual(self.holding(empty, -(2**63)), ["PublishIntoNewPocket"])
        self.assertEqual(self.holding(empty, 2**63 - 1), ["PublishIntoNewPocket"])
        self.assertEqual(self.holding(empty, -(2**63) - 1), [])
        self.assertEqual(self.holding(empty, 2**63), [])

        other_key, _ = scenario_queue()
        publish(other_key, "pk", "b", 1, b"v")
        self.assertEqual(self.holding(other_key, 1), ["PublishNewKey"])
        self.assertEqual(self.holding(other_key, -(2**63) - 1), [])
        self.assertEqual(self.holding(other_key, 2**63), [])

        stored, _ = scenario_queue()
        publish(stored, "pk", "a", 5, b"v")
        self.assertEqual(self.holding(stored, 6), ["Supersede"])
        self.assertEqual(self.holding(stored, 4), ["DropStalePublish"])
        self.assertEqual(self.holding(stored, 5), [])
        self.assertEqual(self.holding(stored, -(2**63) - 1), [])
        self.assertEqual(self.holding(stored, 2**63), [])

        held_only, _ = scenario_queue()
        publish(held_only, "pk", "a", 5, b"v")
        batch(held_only, "c1", 1)
        self.assertEqual(self.holding(held_only, 6), ["DeferBehindHeldVersion"])
        self.assertEqual(self.holding(held_only, 4), ["DropStalePublish"])
        self.assertEqual(self.holding(held_only, 5), [])
        self.assertEqual(self.holding(held_only, -(2**63) - 1), [])
        self.assertEqual(self.holding(held_only, 2**63), [])
        for bad_pocket, bad_record in (("", "a"), ("pk", "b/c"), ("a//b", "a"), ("p" * 1023, "a"), ("pk", "\ud800")):
            for state in (empty, other_key, stored, held_only):
                self.assertEqual(self.holding(state, 1, bad_pocket, bad_record), [])

        publish(held_only, "pk", "a", 6, b"v2")
        self.assertEqual(self.holding(held_only, 7), ["Supersede"])
        self.assertEqual(self.holding(held_only, 5), ["DropStalePublish"])
        self.assertEqual(self.holding(held_only, 6), [])
        self.assertEqual(self.holding(held_only, -(2**63) - 1), [])
        self.assertEqual(self.holding(held_only, 2**63), [])
        for bad_pocket, bad_record in (("", "a"), ("pk", "b/c"), ("a//b", "a"), ("p" * 1023, "a"), ("pk", "\ud800")):
            for state in (empty, other_key, stored, held_only):
                self.assertEqual(self.holding(state, 1, bad_pocket, bad_record), [])


class LatestTimeTest(unittest.TestCase):
    # scenario: S098
    def test_an_equal_rank_publish_leaves_the_latest_time_alone(self) -> None:
        queue, clock = scenario_queue()
        publish(queue, "pk", "q", 2, b"q1")
        clock.set(T0 + 10)
        publish(queue, "pk", "mark", 2, b"m")
        publish(queue, "pk", "mark", 1, b"stale")
        self.assertEqual(queue.snapshot().latest, T0 + 10)

        clock.set(T0 + 500)
        before = queue.snapshot()
        reads = clock.reads
        err = refused(self, queue, EqualRank, lambda: queue.publish("pk", "q", 2, b"q2"))
        self.assertEqual((err.pocket_key, err.record_key, err.rank), ("pk", "q", 2))
        self.assertEqual(clock.reads, reads)
        self.assertEqual(queue.snapshot().latest, T0 + 10)
        self.assertEqual(queue.snapshot(), before)

        clock.set(T0 + 20)
        lease_id = batch(queue, "c1", 10).lease
        self.assertEqual(queue.snapshot().latest, T0 + 20)
        clock.set(T0 + 500)
        before = queue.snapshot()
        reads = clock.reads
        refused(self, queue, EqualRank, lambda: queue.publish("pk", "q", 2, b"other-bytes"))
        self.assertEqual(clock.reads, reads)
        self.assertEqual(queue.snapshot().latest, T0 + 20)
        self.assertEqual(queue.snapshot(), before)

        clock.set(T0 + 30)
        publish(queue, "pk", "q", 5, b"v5")
        self.assertEqual(queue.snapshot().latest, T0 + 20)
        clock.set(T0 + 500)
        before = queue.snapshot()
        reads = clock.reads
        refused(self, queue, EqualRank, lambda: queue.publish("pk", "q", 5, b"v5-other"))
        self.assertEqual(clock.reads, reads)
        self.assertEqual(queue.snapshot().latest, T0 + 20)
        self.assertEqual(queue.snapshot(), before)
        queue.release("c1", lease_id)

    # scenario: S099
    def test_only_supersede_and_drop_stale_publish_advance_the_latest_time(self) -> None:
        # Initial latest is None (below any integer clock reading), so a fresh
        # queue neither reads the clock at construction nor holds back a
        # negative first reading.
        queue, clock, _ = new_queue(now=-50)
        self.assertIsNone(queue.snapshot().latest)
        self.assertEqual(clock.reads, 0)

        self.assertIs(queue.publish("pk", "a", 2, b"a1"), PublishOutcome.CREATED)
        self.assertIsNone(queue.snapshot().latest)
        self.assertEqual(clock.reads, 0, "PublishIntoNewPocket reads no clock")

        clock.set(10)
        self.assertIs(queue.publish("pk", "b", 2, b"b1"), PublishOutcome.NEW_KEY)
        self.assertIsNone(queue.snapshot().latest)
        self.assertEqual(clock.reads, 0, "PublishNewKey reads no clock")

        clock.set(-50)
        self.assertIs(queue.publish("pk", "a", 1, b"a-stale"), PublishOutcome.STALE)
        self.assertEqual(clock.reads, 1)
        self.assertEqual(queue.snapshot().latest, -50, "DropStalePublish stamps the negative reading")
        self.assertEqual(queue.snapshot().superseded[0].shed_at, -50)

        clock.set(-100)
        self.assertIs(queue.publish("pk", "b", 1, b"b-stale"), PublishOutcome.STALE)
        self.assertEqual(queue.snapshot().latest, -50, "a reading behind latest holds at latest")
        self.assertEqual(queue.snapshot().superseded[-1].shed_at, -50)

        # A claim needs a timestamp in the 48-bit UUIDv7 range (at >= 0).
        clock.set(20)
        lease_id = batch(queue, "c1", 10).lease
        self.assertEqual(queue.snapshot().latest, 20)
        (active,) = queue.snapshot().leases
        self.assertEqual(active.granted_at, 20)

        clock.set(40)
        reads = clock.reads
        self.assertIs(queue.publish("pk", "a", 4, b"a4"), PublishOutcome.SUPERSEDED)
        self.assertEqual(clock.reads, reads, "DeferBehindHeldVersion reads no clock")
        self.assertEqual(queue.snapshot().latest, 20)

        clock.set(60)
        self.assertIs(queue.publish("pk", "a", 5, b"a5"), PublishOutcome.SUPERSEDED)
        self.assertEqual(queue.snapshot().latest, 60, "Supersede advances latest")
        self.assertEqual(queue.snapshot().superseded[-1].shed_at, 60)
        queue.release("c1", lease_id)


class TraceContextPublishTest(unittest.TestCase):
    # scenario: S119
    def test_queued_supersede_replaces_trace_context_and_retains_losers_context(self) -> None:
        from pachinko_double.model import TraceContext

        ctx_old = TraceContext("00-11111111111111111111111111111111-1111111111111111-01", "old=1")
        ctx_new = TraceContext("00-22222222222222222222222222222222-2222222222222222-01", "new=2")
        queue, clock = scenario_queue()
        queue.publish("pk", "k", 1, b"v1", trace_context=ctx_old)
        clock.advance(5)
        self.assertIs(queue.publish("pk", "k", 2, b"v2", trace_context=ctx_new), PublishOutcome.SUPERSEDED)
        state = queue.snapshot()
        self.assertEqual(record(state, "pk", "k").trace_context, ctx_new)
        (shed,) = state.superseded
        self.assertEqual((shed.rank, shed.payload, shed.trace_context, shed.reason), (1, b"v1", ctx_old, ShedReason.SUPERSEDED))
        pulled = batch(queue, "c1", 10)
        self.assertEqual(pulled.records[0].trace_context, ctx_new)

    # scenario: S122
    def test_untraced_winner_clears_trace_context_without_inheriting(self) -> None:
        from pachinko_double.model import TraceContext

        ctx_a = TraceContext("00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01", "a=1")
        ctx_b = TraceContext("00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01", "b=2")

        # (a) Queued replacement with None clears context.
        queue, _ = scenario_queue()
        queue.publish("pk", "k", 1, b"v1", trace_context=ctx_a)
        self.assertIs(queue.publish("pk", "k", 2, b"v2", trace_context=None), PublishOutcome.SUPERSEDED)
        self.assertIsNone(record(queue.snapshot(), "pk", "k").trace_context)
        self.assertEqual(queue.snapshot().superseded[0].trace_context, ctx_a)
        self.assertIsNone(batch(queue, "c1", 10).records[0].trace_context)

        # (b) Deferred replacement with None behind traced held A promotes None.
        queue, _ = scenario_queue()
        queue.publish("pk", "k", 1, b"v1", trace_context=ctx_a)
        lease_id = batch(queue, "c1", 10).lease
        self.assertIs(queue.publish("pk", "k", 2, b"v2", trace_context=ctx_b), PublishOutcome.SUPERSEDED)
        self.assertIs(queue.publish("pk", "k", 3, b"v3", trace_context=None), PublishOutcome.SUPERSEDED)
        held_rec = record(queue.snapshot(), "pk", "k")
        self.assertEqual((held_rec.held_trace_context, held_rec.trace_context), (ctx_a, None))
        self.assertEqual(queue.snapshot().superseded[0].trace_context, ctx_b)
        queue.ack("c1", lease_id, "pk", "k")
        queue.release("c1", lease_id)
        self.assertIsNone(record(queue.snapshot(), "pk", "k").trace_context)
        self.assertIsNone(batch(queue, "c2", 10).records[0].trace_context)

        # (c) First deferral with None behind traced held A keeps A and promotes None.
        queue, _ = scenario_queue()
        queue.publish("pk", "k", 1, b"v1", trace_context=ctx_a)
        lease_id = batch(queue, "c1", 10).lease
        self.assertIs(queue.publish("pk", "k", 2, b"v2", trace_context=None), PublishOutcome.SUPERSEDED)
        held_rec = record(queue.snapshot(), "pk", "k")
        self.assertEqual((held_rec.held_trace_context, held_rec.trace_context), (ctx_a, None))
        queue.ack("c1", lease_id, "pk", "k")
        queue.release("c1", lease_id)
        self.assertIsNone(record(queue.snapshot(), "pk", "k").trace_context)
        self.assertIsNone(batch(queue, "c2", 10).records[0].trace_context)

    # scenario: S123
    def test_stale_publish_leaves_stored_trace_context_unchanged_and_sheds_its_own(self) -> None:
        from pachinko_double.model import TraceContext

        ctx_a = TraceContext("00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01", "a=1")
        ctx_b = TraceContext("00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01", "b=2")
        ctx_s1 = TraceContext("00-11111111111111111111111111111111-9999999999999991-01", "s=1")
        ctx_s2 = TraceContext("00-22222222222222222222222222222222-9999999999999992-01", "s=2")
        queue, _ = scenario_queue()
        queue.publish("pk", "k", 2, b"v2", trace_context=ctx_a)
        self.assertIs(queue.publish("pk", "k", 1, b"stale1", trace_context=ctx_s1), PublishOutcome.STALE)
        self.assertEqual(record(queue.snapshot(), "pk", "k").trace_context, ctx_a)
        self.assertEqual(queue.snapshot().superseded[0].trace_context, ctx_s1)

        batch(queue, "c1", 10)
        self.assertIs(queue.publish("pk", "k", 4, b"v4", trace_context=ctx_b), PublishOutcome.SUPERSEDED)
        self.assertIs(queue.publish("pk", "k", 2, b"stale2", trace_context=ctx_s2), PublishOutcome.STALE)
        held_rec = record(queue.snapshot(), "pk", "k")
        self.assertEqual((held_rec.held_trace_context, held_rec.trace_context), (ctx_a, ctx_b))
        self.assertEqual(
            [(s.rank, s.trace_context, s.reason) for s in queue.snapshot().superseded],
            [(1, ctx_s1, ShedReason.STALE), (2, ctx_s2, ShedReason.STALE)],
        )

    # scenario: S124
    def test_equal_rank_refusal_discards_incoming_trace_context_and_leaves_stored_unchanged(self) -> None:
        from pachinko_double.model import TraceContext

        ctx_a = TraceContext("00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01", "a=1")
        ctx_b = TraceContext("00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01", "b=2")
        ctx_tie = TraceContext("00-cccccccccccccccccccccccccccccccc-3333333333333333-01", "tie=1")
        queue, _ = scenario_queue()
        queue.publish("pk", "k", 2, b"v2", trace_context=ctx_a)
        refused(self, queue, EqualRank, lambda: queue.publish("pk", "k", 2, b"other", trace_context=ctx_tie))
        self.assertEqual(record(queue.snapshot(), "pk", "k").trace_context, ctx_a)

        batch(queue, "c1", 10)
        queue.publish("pk", "k", 5, b"v5", trace_context=ctx_b)
        refused(self, queue, EqualRank, lambda: queue.publish("pk", "k", 5, b"other", trace_context=ctx_tie))
        held_rec = record(queue.snapshot(), "pk", "k")
        self.assertEqual((held_rec.held_trace_context, held_rec.trace_context), (ctx_a, ctx_b))
        self.assertEqual(queue.snapshot().superseded, ())
